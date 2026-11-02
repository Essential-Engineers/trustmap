"""Repository checks: no identifier literals in server logic (FR-T10), no accusing words in the UI (NFR-PR4)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IDENTIFIER_LITERALS = [
    re.compile(r"""["'](\+91|91|0)?[6-9]\d{9}["']"""),                   # mobile number
    re.compile(r"""["']1(800|860)\d{4,7}["']"""),                         # toll-free number
    re.compile(r"""["'][a-z0-9._-]{2,}@(ok[a-z]+|ybl|paytm|upi|ibl|axl)["']""", re.I),   # UPI ID
    re.compile(r"""["'][A-Z]{2}-[A-Z0-9]{6}["']"""),                     # SMS sender with prefix
]
ACCUSING = re.compile(r"\b(scammers?|fraud|fraudsters?)\b", re.I)


def test_no_identifier_literals_in_server_code():
    hits = [f"{p.relative_to(ROOT)}:{n}: {line.strip()}"
            for p in sorted((ROOT / "server").rglob("*.py"))
            for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
            if any(rx.search(line) for rx in IDENTIFIER_LITERALS)]
    assert hits == []


def test_ui_strings_never_accuse():
    hits = []
    for p in (ROOT / "app/src/i18n.js", ROOT / "mobile/src/lib/i18n.js"):
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if not line.lstrip().startswith("//") and ACCUSING.search(line):
                hits.append(f"{p.relative_to(ROOT)}:{n}: {line.strip()}")
    assert hits == []
