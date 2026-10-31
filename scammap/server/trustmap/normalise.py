"""Identifier normalisation (SRS FR-N1 to FR-N4).

One standard form per identifier, shared by /reports, /lookup and /challenges.
Pure functions: no I/O, no network (the public suffix list is the snapshot
bundled with tldextract).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlsplit

import tldextract

TYPES = ("phone", "upi", "url", "sender_id")

# Offline: bundled suffix snapshot, no cache dir, no HTTP fetch.
_TLD = tldextract.TLDExtract(cache_dir=None, suffix_list_urls=())

_PHONE_STRIP = re.compile(r"[\s\-.()]")
_UPI_RE = re.compile(r"^[a-z0-9._-]{2,256}@[a-z][a-z0-9.]{1,63}$")
_SENDER_PREFIX = re.compile(r"^[A-Z]{2}-(.+)$")
_SENDER_SUFFIX = re.compile(r"-[PSTG]$")
_SENDER_RE = re.compile(r"^[A-Z0-9]{6}$")
_HOST_RE = re.compile(r"^(?=.{1,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9-]{2,63}$")


class InvalidIdentifier(ValueError):
    pass


@dataclass(frozen=True)
class Identifier:
    type: str
    value: str


def normalise(id_type: str, raw: str) -> Identifier:
    if id_type not in TYPES:
        raise InvalidIdentifier("unknown identifier type")
    if not isinstance(raw, str) or not raw.strip():
        raise InvalidIdentifier("empty identifier")
    fn = {"phone": phone, "upi": upi, "url": url, "sender_id": sender_id}[id_type]
    return Identifier(id_type, fn(raw))


# FR-N1 ----------------------------------------------------------------------

def phone(raw: str) -> str:
    s = _PHONE_STRIP.sub("", raw.strip())
    has_plus = s.startswith("+")
    digits = s[1:] if has_plus else s
    if not digits.isdigit():
        raise InvalidIdentifier("phone must contain digits only")

    # Toll-free 1800 / 1860, optionally written as +91 1800... or 0 1800...
    # A bare "91..." is not stripped: 9118001600 is a valid 10-digit mobile.
    tf = digits
    for prefix in (("91",) if has_plus else ()) + ("0",):
        if tf.startswith(prefix) and tf[len(prefix):].startswith(("1800", "1860")):
            tf = tf[len(prefix):]
            break
    if tf.startswith(("1800", "1860")) and 8 <= len(tf) <= 11:
        return tf

    # Short helplines such as 1930, 1909, 100, 112.
    if (not has_plus and 3 <= len(digits) <= 4 and digits.startswith("1")
            and not digits.startswith(("1800", "1860"))):
        return digits

    if len(digits) == 12 and digits.startswith("91"):
        national = digits[2:]
    elif len(digits) == 11 and digits.startswith("0") and not has_plus:
        national = digits[1:]
    elif len(digits) == 10 and not has_plus:
        national = digits
    else:
        raise InvalidIdentifier("not a valid Indian phone number")

    if national[0] not in "23456789" or len(set(national)) == 1:
        raise InvalidIdentifier("not a valid Indian phone number")
    return "+91" + national


# FR-N2 ----------------------------------------------------------------------

def upi(raw: str) -> str:
    s = re.sub(r"\s+", "", raw).lower()
    if not _UPI_RE.match(s):
        raise InvalidIdentifier("not a valid UPI ID")
    return s


# FR-N3 ----------------------------------------------------------------------

def url(raw: str) -> str:
    s = raw.strip()
    if "://" not in s:
        s = "https://" + s
    try:
        parts = urlsplit(s)
        port = parts.port
    except ValueError as exc:
        raise InvalidIdentifier("not a valid link") from exc
    if parts.scheme.lower() not in ("http", "https"):
        raise InvalidIdentifier("not a valid link")

    host = (parts.hostname or "").rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise InvalidIdentifier("not a valid link") from exc
    if not _HOST_RE.match(host):
        raise InvalidIdentifier("not a valid link")
    ext = _TLD(host)
    if not ext.domain or not ext.suffix or "." not in host:
        raise InvalidIdentifier("not a valid link")

    netloc = host if port in (None, 80, 443) else f"{host}:{port}"
    path = parts.path.rstrip("/")
    return f"https://{netloc}{path}"


# FR-N4 ----------------------------------------------------------------------

def sender_id(raw: str) -> str:
    s = re.sub(r"\s+", "", raw).upper()
    m = _SENDER_PREFIX.match(s)
    if m:
        s = m.group(1)
    s = _SENDER_SUFFIX.sub("", s)
    if not _SENDER_RE.match(s):
        raise InvalidIdentifier("not a valid SMS sender")
    return s
