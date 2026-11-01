"""The server secret (SERVER_SECRET) behind every keyed hash.

reporter_id and ip_prefix are stored as HMACs with it (service.h), and note
fingerprints are keyed with a key derived from it (trust.note_fingerprint), so
nothing stored can be reversed without it. It lives only in the server's .env.
"""
from __future__ import annotations

import hashlib
import logging
import os
import secrets

log = logging.getLogger("trustmap")


def _secret() -> bytes:
    s = os.environ.get("SERVER_SECRET")
    if not s:
        log.warning("SERVER_SECRET not set; using an ephemeral secret (dev only)")
        s = secrets.token_hex(32)
        os.environ["SERVER_SECRET"] = s
    return s.encode()


SECRET = _secret()

# A separate key for note fingerprints, so it never equals the key used for reporter and connection HMACs.
NOTE_KEY = hashlib.sha256(b"trustmap/note-shingles/v1:" + SECRET).digest()
