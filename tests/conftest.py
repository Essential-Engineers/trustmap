import base64
import datetime as dt
import os

os.environ.setdefault("TRUSTMAP_NO_APP", "1")          # don't build the module-level app in tests
os.environ.setdefault("SERVER_SECRET", "test-secret")

import pytest
from fastapi.testclient import TestClient
from nacl.signing import SigningKey

from trustmap.license import canonical
from trustmap.main import create_app

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
KEY = SigningKey.generate()
PUB = base64.b64encode(bytes(KEY.verify_key)).decode()
ADMIN = "test-admin-key"


class Clock:
    def __init__(self):
        self.t = dt.datetime(2026, 11, 1, 12, 0, tzinfo=IST).timestamp()

    def __call__(self):
        return self.t


def sign(expires: dt.datetime, licensee="Demo Bank"):
    body = {"licensee": licensee, "expires_at": expires.isoformat()}
    body["signature"] = base64.b64encode(KEY.sign(canonical(body)).signature).decode()
    return body


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def client(tmp_path, clock):
    app = create_app(str(tmp_path / "t.db"), PUB, clock=clock, background=False, admin_key=ADMIN,
                     license_required=True)
    c = TestClient(app)
    now = dt.datetime.fromtimestamp(clock(), IST)
    assert c.post("/license", json=sign(now + dt.timedelta(days=30))).status_code == 200
    c.app_service = app.state.service
    return c
