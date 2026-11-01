"""Malformed input never causes a server error: every endpoint answers 4xx, never 500 (all scoring rows)."""
import random

from fastapi.testclient import TestClient

from conftest import ADMIN

GOOD = {
    "report_id": "rep_fuzz0001", "occurred_at": "2026-11-01T11:00:00+05:30", "reported_at": "2026-11-01T11:20:00+05:30",
    "reporter_id": "r_fuzz0001", "ip_prefix": "103.21.58", "channel": "Phone call", "scam_type": "digital-arrest",
    "identifier_type": "phone", "identifier_value": "+91 98765 43210", "pincode": "560102", "locality": "x",
    "city": "y", "note": "a police officer on video call", "has_screenshot": False, "amount_lost_inr": 0,
}
WEIRD = [None, True, False, 0, -1, 1.5, 1e308, 10 ** 30, "", " ", "x" * 100_000, "null", "NaN", "\u0000",
         "😡" * 50, "९८७६५४३२१०", "'; DROP TABLE reports; --", "<script>", [], [1, 2], {}, {"a": 1}]
BODIES = [b"", b"not json", b"[", b"[]", b"null", b"123", b'"text"', b"{" * 5000, b"\xff\xfe", b'{"a":' * 3000,
          b'{"amount_lost_inr": Infinity}', b'{"amount_lost_inr": NaN}', b'{"amount_lost_inr": -Infinity}']


def test_reports_survive_non_finite_numbers(client):
    c = raw(client)
    import json
    for i, token in enumerate(["Infinity", "-Infinity", "NaN", "1e999"]):
        for key in ("amount_lost_inr", "has_screenshot", "pincode", "identifier_value", "occurred_at"):
            text = json.dumps(dict(GOOD, report_id=f"rep_nf{i}{key}", **{key: "@@"})).replace('"@@"', token)
            r = c.post("/reports", content=text.encode(), headers={"Content-Type": "application/json"})
            assert r.status_code < 500, (key, token, r.text)


def raw(client):
    return TestClient(client.app, raise_server_exceptions=False)


def test_reports_survive_bad_fields(client):
    c, rng = raw(client), random.Random(7)
    seen = set()
    for i in range(400):
        body = dict(GOOD, report_id=f"rep_fuzz{i:05d}", reporter_id=f"r_fuzz{i:05d}")
        for key in rng.sample(list(GOOD), rng.randint(1, 4)):
            if rng.random() < 0.2:
                body.pop(key)
            else:
                body[key] = rng.choice(WEIRD)
        r = c.post("/reports", json=body)
        seen.add(r.status_code)
        assert r.status_code < 500, (body, r.text)
    assert seen - {201, 400, 429} == set(), seen


def test_bad_bodies_on_every_post(client):
    c = raw(client)
    for path in ("/reports", "/challenges", "/license", "/admin/challenges/chl_x"):
        for body in BODIES:
            r = c.post(path, content=body, headers={"Content-Type": "application/json", "X-Admin-Key": ADMIN})
            assert r.status_code < 500, (path, body[:20], r.text)
        for value in WEIRD:
            r = c.post(path, json=value, headers={"X-Admin-Key": ADMIN})
            assert r.status_code < 500, (path, value, r.text)


def test_bad_query_strings(client):
    c = raw(client)
    for value in WEIRD + ["+91", "0", "1" * 500, "%", "upi://pay?pa=", "http://", "@", "HDFC BK"]:
        v = value if isinstance(value, str) else str(value)
        for id_type in ("phone", "upi", "url", "sender", "PHONE", "", "email", "x" * 300):
            r = c.get("/lookup", params={"type": id_type, "value": v[:5000]})
            assert r.status_code in (200, 400), (id_type, v[:40], r.text)
        for params in ({"pincode": v[:500]}, {"days": v[:500]}, {"radius_km": v[:500]},
                       {"pincode": "560102", "days": v[:500], "radius_km": v[:500]}):
            assert c.get("/map", params=params).status_code < 500, params
        assert c.get("/alerts", params={"pincode": v[:500]}).status_code < 500
    for path in ("/lookup", "/map", "/alerts", "/areas", "/health", "/license", "/admin/challenges"):
        assert c.get(path).status_code < 500, path


def test_challenge_and_admin_fields(client):
    c, rng = raw(client), random.Random(3)
    good = {"identifier_type": "phone", "identifier_value": "+91 98765 43210", "claimant_name": "Shop",
            "contact_email": "a@b.in", "proof_note": "GST bill"}
    for _ in range(150):
        body = dict(good)
        for key in rng.sample(list(good), rng.randint(1, 3)):
            body[key] = rng.choice(WEIRD)
        assert c.post("/challenges", json=body).status_code < 500, body
    for status in WEIRD + ["approved", "rejected", "under_review"]:
        r = c.post("/admin/challenges/chl_nope", json={"decision": status, "note": status},
                   headers={"X-Admin-Key": ADMIN})
        assert r.status_code < 500, (status, r.text)
    r = c.get("/admin/challenges", params={"status": "x" * 1000}, headers={"X-Admin-Key": ADMIN})
    assert r.status_code < 500
