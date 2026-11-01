"""FR-L1 to FR-L7: signature, expiry, hot swap, clock rollback. Uses a throwaway key."""
import base64
import datetime as dt

import pytest
from nacl.signing import SigningKey

from trustmap.license import InvalidLicense, LicenseManager, canonical, verify

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
KEY = SigningKey.generate()
PUB = base64.b64encode(bytes(KEY.verify_key)).decode()


def make(expires: dt.datetime, licensee="Demo Bank", issued: dt.datetime | None = None, key=KEY):
    body = {"licensee": licensee, "expires_at": expires.isoformat()}
    if issued:
        body["issued_at"] = issued.isoformat()
    body["signature"] = base64.b64encode(key.sign(canonical(body)).signature).decode()
    return body


class MemStore:
    def __init__(self):
        self.lic, self.clock = None, 0.0

    def load_license(self):
        return self.lic

    def save_license(self, body):
        self.lic = body

    def load_clock(self):
        return self.clock

    def save_clock(self, t):
        self.clock = t


class FakeClock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


NOW = dt.datetime(2026, 11, 1, 10, 0, tzinfo=IST)


def test_valid_signature():
    lic = verify(make(NOW + dt.timedelta(days=1)), PUB)
    assert lic.licensee == "Demo Bank"


def test_edited_date_fails():
    body = make(NOW + dt.timedelta(minutes=5))
    body["expires_at"] = (NOW + dt.timedelta(days=365)).isoformat()
    with pytest.raises(InvalidLicense):
        verify(body, PUB)


def test_wrong_key_fails():
    with pytest.raises(InvalidLicense):
        verify(make(NOW + dt.timedelta(days=1), key=SigningKey.generate()), PUB)


def test_missing_offset_rejected():
    body = {"licensee": "x", "expires_at": "2026-11-15T10:05:00"}
    body["signature"] = base64.b64encode(KEY.sign(canonical(body)).signature).decode()
    with pytest.raises(InvalidLicense):
        verify(body, PUB)


def test_expiry_and_hot_swap():
    clock = FakeClock(NOW.timestamp())
    m = LicenseManager(MemStore(), PUB, clock)
    assert m.status()["status"] == "none"
    m.install(make(NOW + dt.timedelta(minutes=5)))
    assert m.status()["status"] == "valid"
    clock.t += 301
    assert m.status()["status"] == "expired"
    m.install(make(NOW + dt.timedelta(days=30)))
    assert m.status()["status"] == "valid"


def test_bad_upload_keeps_previous():
    m = LicenseManager(MemStore(), PUB, FakeClock(NOW.timestamp()))
    m.install(make(NOW + dt.timedelta(days=1)))
    bad = make(NOW + dt.timedelta(days=1))
    bad["licensee"] = "Someone Else"
    with pytest.raises(InvalidLicense):
        m.install(bad)
    assert m.status()["licensee"] == "Demo Bank"


def test_clock_rollback_detected_and_cannot_extend():
    clock = FakeClock(NOW.timestamp())
    m = LicenseManager(MemStore(), PUB, clock)
    m.install(make(NOW + dt.timedelta(minutes=5)))
    clock.t += 600                      # licence expired
    assert m.status()["status"] == "expired"
    clock.t -= 365 * 86400              # someone sets the clock back a year
    assert m.status()["status"] == "clock_tamper"


def test_clock_survives_restart():
    store = MemStore()
    clock = FakeClock(NOW.timestamp())
    m = LicenseManager(store, PUB, clock)
    m.install(make(NOW + dt.timedelta(minutes=5)))
    clock.t += 600
    m.status()
    clock.t -= 86400
    m2 = LicenseManager(store, PUB, clock)   # restart with the clock rolled back
    assert m2.status()["status"] == "clock_tamper"


def test_restart_keeps_licence():
    store = MemStore()
    m = LicenseManager(store, PUB, FakeClock(NOW.timestamp()))
    m.install(make(NOW + dt.timedelta(days=1)))
    m2 = LicenseManager(store, PUB, FakeClock(NOW.timestamp()))
    assert m2.status()["status"] == "valid"
