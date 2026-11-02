"""FR-N5: table-driven normalisation tests. Cases include every example in docs/SPEC.md section 3."""
import csv
from pathlib import Path

import pytest

from trustmap.normalise import InvalidIdentifier, normalise

DATA = Path(__file__).resolve().parents[1] / "data"

PHONE_OK = [
    ("+91 98765 43210", "+919876543210"),
    ("09876543210", "+919876543210"),
    ("98765-43210", "+919876543210"),
    ("919876543210", "+919876543210"),
    ("+919876543210", "+919876543210"),
    ("(+91) 98765.43210", "+919876543210"),
    (" 98765 43210 ", "+919876543210"),
    ("9118001600", "+919118001600"),
    ("+91 80 4100 2233", "+918041002233"),
    ("080 4100 2233", "+918041002233"),
    ("+91 80 2553 0190", "+918025530190"),
    ("7012345678", "+917012345678"),
    ("6123456789", "+916123456789"),
    ("1800 1600", "18001600"),
    ("1800-2600", "18002600"),
    ("+91 1800 1080", "18001080"),
    ("0 1800 1234", "18001234"),
    ("1860 419 5555", "18604195555"),
    ("1860 266 2666", "18602662666"),
    ("1800 180 1111", "18001801111"),
    ("९८७६५ ४३२१०", "+919876543210"),              # Devanagari digits from a Hindi keyboard
    ("+९१ ९८७६५४३२१०", "+919876543210"),
    ("９８７６５４３２１０", "+919876543210"),             # full-width digits
    ("0091 98765 43210", "+919876543210"),
    ("+91 (0) 98765 43210", "+919876543210"),
    ("tel:+919876543210", "+919876543210"),
    ("98765–43210", "+919876543210"),                # en dash
    ("98765\u200b43210", "+919876543210"),            # zero-width space from copy-paste
    ("98765/43210", "+919876543210"),
    ("1930", "1930"),
    ("1909", "1909"),
    ("112", "112"),
    ("100", "100"),
]

PHONE_BAD = [
    "12345", "test", "", "   ", "98765", "987654321", "98765432101", "1234567890",
    "0000000000", "9999999999", "+1 415 555 0100", "+91 12345 67890", "abc9876543210",
    "9876543210x", "+91", "18", "1800", "180012345678", "19", "+1930",
    "²⁹⁸⁷⁶⁵⁴³²¹⁰", "00", "0091", "+91 (0) 12345 67890",
]

UPI_OK = [
    ("Ravi12@OKAXIS", "ravi12@okaxis"),
    ("upi://pay?pa=FreshBakes@okaxis&pn=Fresh%20Bakes&am=500", "freshbakes@okaxis"),   # pasted QR payment link
    ("UPI://pay?pn=x&pa=ravi12@ybl", "ravi12@ybl"),
    ("ravi12@okaxis", "ravi12@okaxis"),
    (" freshbakes @ okaxis ", "freshbakes@okaxis"),
    ("kyc.update@ybl", "kyc.update@ybl"),
    ("9876543210@paytm", "9876543210@paytm"),
    ("a_b-c.d@okhdfcbank", "a_b-c.d@okhdfcbank"),
]

UPI_BAD = ["ravi12", "@okaxis", "r@", "ravi@@okaxis", "ravi@1bank", "rä@okaxis", "test", "12345",
           "upi://pay?pn=nobody", "upi://pay?pa=notanid"]

URL_OK = [
    ("http://www.sbi-kyc.in/pay?utm=sms", "https://sbi-kyc.in/pay"),
    ("https://sbi-kyc.in/pay/", "https://sbi-kyc.in/pay"),
    ("sbi-kyc.in/pay", "https://sbi-kyc.in/pay"),
    ("SBI-KYC.IN", "https://sbi-kyc.in"),
    ("https://cybercrime.gov.in", "https://cybercrime.gov.in"),
    ("https://cybercrime.gov.in/", "https://cybercrime.gov.in"),
    ("http://www.sancharsaathi.gov.in", "https://sancharsaathi.gov.in"),
    ("https://pay.example.co.in/a/b#frag", "https://pay.example.co.in/a/b"),
    ("https://example.com:443/x", "https://example.com/x"),
    ("https://example.com:8443/x", "https://example.com:8443/x"),
    ("https://user:pw@evil.example.com/login", "https://evil.example.com/login"),
    ("https://bit.ly/3abcDEF", "https://bit.ly/3abcDEF"),
]

URL_BAD = ["test", "12345", "http://", "https://localhost/x", "ftp://example.com", "https://exa mple.com",
           "https://example.invalidtld", "javascript:alert(1)", "https://example.com:99999"]

SENDER_OK = [
    ("VM-HDFCBK", "HDFCBK"),
    ("AD-HDFCBK", "HDFCBK"),
    ("HDFCBK", "HDFCBK"),
    ("hdfcbk", "HDFCBK"),
    ("JD-HDFCBK-S", "HDFCBK"),
    ("HDFCBK-T", "HDFCBK"),
    ("BZ-ICICIB", "ICICIB"),
]

SENDER_BAD = ["HDFC", "VM-HDFC", "HDFCBANK", "VM-HDFCBANK", "12345", "test", "VMHDFCBK", "HD-FCBK"]


@pytest.mark.parametrize("raw,want", PHONE_OK)
def test_phone_ok(raw, want):
    assert normalise("phone", raw).value == want


@pytest.mark.parametrize("raw", PHONE_BAD)
def test_phone_bad(raw):
    with pytest.raises(InvalidIdentifier):
        normalise("phone", raw)


@pytest.mark.parametrize("raw,want", UPI_OK)
def test_upi_ok(raw, want):
    assert normalise("upi", raw).value == want


@pytest.mark.parametrize("raw", UPI_BAD)
def test_upi_bad(raw):
    with pytest.raises(InvalidIdentifier):
        normalise("upi", raw)


@pytest.mark.parametrize("raw,want", URL_OK)
def test_url_ok(raw, want):
    assert normalise("url", raw).value == want


@pytest.mark.parametrize("raw", URL_BAD)
def test_url_bad(raw):
    with pytest.raises(InvalidIdentifier):
        normalise("url", raw)


@pytest.mark.parametrize("raw,want", SENDER_OK)
def test_sender_ok(raw, want):
    assert normalise("sender_id", raw).value == want


@pytest.mark.parametrize("raw", SENDER_BAD)
def test_sender_bad(raw):
    with pytest.raises(InvalidIdentifier):
        normalise("sender_id", raw)


def test_unknown_type():
    with pytest.raises(InvalidIdentifier):
        normalise("email", "a@b.com")


def test_every_verified_entry_normalises():
    with open(DATA / "verified.csv", newline="") as fh:
        for row in csv.DictReader(fh):
            normalise(row["type"], row["value"])
