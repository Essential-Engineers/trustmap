"""Display masking (SRS NFR-PR3, brief privacy rule 2).

Identifiers stay hidden until at least 3 distinct people (after trust rules)
have reported them. Input values must already be normalised.
"""
from __future__ import annotations

from .normalise import _TLD

UNMASK_AT = 3


def display_value(id_type: str, value: str, distinct_reporters: int, verified: bool = False) -> str:
    if verified or distinct_reporters >= UNMASK_AT:
        return value
    return mask(id_type, value)


def mask(id_type: str, value: str) -> str:
    if id_type == "phone":
        digits = value[3:] if value.startswith("+91") else value
        if len(digits) <= 5:
            return digits[0] + "X" * (len(digits) - 1)
        return digits[:2] + "X" * (len(digits) - 5) + digits[-3:]
    if id_type == "upi":
        user, _, handle = value.partition("@")
        return f"{user[:1]}***@{handle}"
    if id_type == "url":
        rest = value.split("://", 1)[-1]
        host, slash, path = rest.partition("/")
        ext = _TLD(host.split(":", 1)[0])
        masked = f"{ext.domain[:3]}***.{ext.suffix}"
        return masked + ("/..." if path else "")
    if id_type == "sender_id":
        return value[:2] + "****"
    raise ValueError("unknown identifier type")
