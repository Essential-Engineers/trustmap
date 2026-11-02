"""Licence verification and enforcement state (SPEC FR-L1 to FR-L7). Enforced only when LICENSE_REQUIRED is set.

- Ed25519 signature over the canonical JSON of every field except "signature".
- Only the public key is in code; the private key stays with whoever issues licences (scripts/make_license.py).
  LICENSE_PUBLIC_KEY overrides the built-in key, so self-hosters can issue their own.
- Checked on every request against the current time (not only at start-up).
- Clock rollback: the server remembers the latest time it has seen and never
  lets time go backwards for expiry purposes.
"""
from __future__ import annotations

import base64
import datetime as dt
import json
import threading
import time
from dataclasses import dataclass

from nacl.exceptions import BadSignatureError
from nacl.signing import VerifyKey

PUBLIC_KEY_B64 = "r/JXxhrrWfdN19Y+xtKoPJHS09UDSutlK3w9sFCDcZY="

ROLLBACK_TOLERANCE_S = 120
CLOCK_PERSIST_EVERY_S = 10


class InvalidLicense(ValueError):
    pass


def canonical(body: dict) -> bytes:
    unsigned = {k: v for k, v in body.items() if k != "signature"}
    return json.dumps(unsigned, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def parse_time(value: str) -> dt.datetime:
    try:
        t = dt.datetime.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise InvalidLicense("bad time") from exc
    if t.tzinfo is None:
        raise InvalidLicense("time needs a UTC offset")
    return t


@dataclass(frozen=True)
class License:
    licensee: str
    expires_at: str
    expires_ts: float
    issued_ts: float | None
    raw: dict


def verify(body: dict, public_key_b64: str = PUBLIC_KEY_B64) -> License:
    if not isinstance(body, dict):
        raise InvalidLicense("licence must be a JSON object")
    for field in ("licensee", "expires_at", "signature"):
        if not isinstance(body.get(field), str) or not body[field]:
            raise InvalidLicense(f"missing {field}")
    try:
        sig = base64.b64decode(body["signature"], validate=True)
        VerifyKey(base64.b64decode(public_key_b64)).verify(canonical(body), sig)
    except (BadSignatureError, ValueError, TypeError) as exc:
        raise InvalidLicense("bad signature") from exc
    expires = parse_time(body["expires_at"])
    issued = parse_time(body["issued_at"]).timestamp() if body.get("issued_at") else None
    return License(body["licensee"], body["expires_at"], expires.timestamp(), issued, dict(body))


class LicenseManager:
    """Holds the active licence in memory; persists through a small store.

    store must provide: load_license() -> dict | None, save_license(dict),
    load_clock() -> float, save_clock(float).
    """

    def __init__(self, store, public_key_b64: str = PUBLIC_KEY_B64, clock=time.time):
        self._store = store
        self._key = public_key_b64
        self._clock = clock
        self._lock = threading.Lock()
        self._max_seen = store.load_clock() or 0.0
        self._last_persist = 0.0
        self._active: License | None = None
        raw = store.load_license()
        if raw:
            try:
                self._active = verify(raw, self._key)
            except InvalidLicense:
                self._active = None

    def install(self, body: dict) -> License:
        lic = verify(body, self._key)
        with self._lock:
            self._store.save_license(lic.raw)
            self._active = lic
        return lic

    def _tick(self) -> tuple[float, bool]:
        """Return (effective_now, tampered). Time never goes backwards."""
        now = self._clock()
        with self._lock:
            tampered = now < self._max_seen - ROLLBACK_TOLERANCE_S
            if now > self._max_seen:
                self._max_seen = now
                if now - self._last_persist >= CLOCK_PERSIST_EVERY_S:
                    self._store.save_clock(now)
                    self._last_persist = now
            return max(now, self._max_seen), tampered

    def status(self) -> dict:
        effective, tampered = self._tick()
        lic = self._active
        if lic is None:
            state = "none"
        elif tampered or (lic.issued_ts and self._clock() < lic.issued_ts - ROLLBACK_TOLERANCE_S):
            state = "clock_tamper"
        elif effective >= lic.expires_ts:
            state = "expired"
        else:
            state = "valid"
        return {
            "licensee": lic.licensee if lic else None,
            "expires_at": lic.expires_at if lic else None,
            "status": state,
            "seconds_remaining": max(0, int(lic.expires_ts - effective)) if lic else 0,
            "server_time": dt.datetime.fromtimestamp(self._clock(), dt.timezone.utc)
                             .astimezone(dt.timezone(dt.timedelta(hours=5, minutes=30)))
                             .isoformat(timespec="seconds"),
        }

    def is_valid(self) -> bool:
        return self.status()["status"] == "valid"
