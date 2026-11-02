"""Create the licence keypair and sign licence files (SPEC FR-L1, FR-L2).

Only needed when the server runs with LICENSE_REQUIRED=1. The private key lives
outside the repo at ~/.trustmap/license_ed25519.key; never copy it into the project.
Give the server the printed public key as LICENSE_PUBLIC_KEY.

    python scripts/make_license.py init                      # once: create keypair, print public key
    python scripts/make_license.py sign --licensee "Demo Bank" --minutes 5 -o short.json
    python scripts/make_license.py sign --licensee "Demo Bank" --days 30  -o licence.json
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import os
import secrets
import sys
from pathlib import Path

from nacl.signing import SigningKey

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
from trustmap.license import canonical  # noqa: E402

KEY_PATH = Path.home() / ".trustmap" / "license_ed25519.key"
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def cmd_init(_args) -> None:
    if KEY_PATH.exists():
        sys.exit(f"refusing to overwrite existing key at {KEY_PATH}")
    KEY_PATH.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    key = SigningKey.generate()
    fd = os.open(KEY_PATH, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(bytes(key))
    print("private key written to", KEY_PATH)
    print("LICENSE_PUBLIC_KEY=" + base64.b64encode(bytes(key.verify_key)).decode())


def cmd_sign(args) -> None:
    key = SigningKey(KEY_PATH.read_bytes())
    now = dt.datetime.now(IST).replace(microsecond=0)
    expires = now + dt.timedelta(minutes=args.minutes, days=args.days)
    body = {
        "licensee": args.licensee,
        "license_id": "lic_" + secrets.token_hex(4),
        "issued_at": now.isoformat(),
        "expires_at": expires.isoformat(),
    }
    sig = key.sign(canonical(body)).signature
    body["signature"] = base64.b64encode(sig).decode()
    text = json.dumps(body, indent=2, ensure_ascii=False)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
        print("wrote", args.out, "expires", body["expires_at"])
    else:
        print(text)


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init").set_defaults(fn=cmd_init)
    s = sub.add_parser("sign")
    s.add_argument("--licensee", required=True)
    s.add_argument("--minutes", type=int, default=0)
    s.add_argument("--days", type=int, default=0)
    s.add_argument("-o", "--out")
    s.set_defaults(fn=cmd_sign)
    args = ap.parse_args()
    if args.cmd == "sign" and args.minutes == 0 and args.days == 0:
        ap.error("give --minutes and/or --days")
    args.fn(args)


if __name__ == "__main__":
    main()
