"""NFR-PR3: masking formats (docs/SPEC.md section 8.2)."""
import pytest

from trustmap.mask import display_value, mask

CASES = [
    ("phone", "+919876543210", "98XXXXX210"),
    ("phone", "+918041002233", "80XXXXX233"),
    ("phone", "18001600", "18XXX600"),
    ("phone", "18604195555", "18XXXXXX555"),
    ("phone", "1930", "1XXX"),
    ("upi", "ravi12@okaxis", "r***@okaxis"),
    ("url", "https://sbi-kyc.in/pay", "sbi***.in/..."),
    ("url", "https://sbi-kyc.in", "sbi***.in"),
    ("url", "https://pay.example.co.in/a", "exa***.co.in/..."),
    ("sender_id", "HDFCBK", "HD****"),
]


@pytest.mark.parametrize("id_type,value,want", CASES)
def test_mask(id_type, value, want):
    assert mask(id_type, value) == want


def test_hidden_below_three_reporters():
    assert display_value("phone", "+919876543210", 2) == "98XXXXX210"
    assert display_value("phone", "+919876543210", 3) == "+919876543210"


def test_verified_never_masked():
    assert display_value("phone", "18001600", 0, verified=True) == "18001600"
