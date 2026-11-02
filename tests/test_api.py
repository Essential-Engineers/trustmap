"""End-to-end against the API contract in docs/SPEC.md section 2 (in-process client, fake clock)."""
import datetime as dt
import random
import re
import uuid

from conftest import IST, sign

PERSONAL = [
    "Video call from a man in police uniform saying a parcel with drugs was in my name",
    "Mujhe call aaya ki mera Aadhaar money laundering case me hai, CBI officer bol ke paise maange",
    "Caller claimed to be from customs, said my courier from Dubai is held, pay a fine",
    "पुलिस वाला बनकर वीडियो कॉल किया और बोला कि आप डिजिटल अरेस्ट में हैं, पैसे भेजो",
    "They kept my father on a skype call for two hours and threatened him with jail",
    "Fake inspector on WhatsApp showed an FIR copy and demanded fifty thousand rupees",
    "Someone pretending to be from the narcotics bureau called and scared my mother",
    "Fake ED officer said there is an arrest warrant and asked for a security deposit",
]


def rand_mobile():
    return "9" + "".join(random.choice("0123456789") for _ in range(9))


def ts(clock, minutes_ago=0.0):
    return dt.datetime.fromtimestamp(clock() - minutes_ago * 60, IST).isoformat(timespec="seconds")


def report(clock, value, minutes_ago=30, reporter=None, ip=None, note="", pincode="560102",
           id_type="phone", scam_type="digital-arrest", channel="Phone call"):
    return {
        "report_id": "rep_" + uuid.uuid4().hex[:10],
        "occurred_at": ts(clock, minutes_ago + 20),
        "reported_at": ts(clock, minutes_ago),
        "reporter_id": reporter or "r_" + uuid.uuid4().hex[:8],
        "ip_prefix": ip or f"{random.randint(1, 223)}.{random.randint(0, 255)}.{random.randint(0, 255)}",
        "channel": channel, "scam_type": scam_type,
        "identifier_type": id_type, "identifier_value": value,
        "pincode": pincode, "locality": "x", "city": "y",
        "note": note, "has_screenshot": False, "amount_lost_inr": 0,
    }


def lookup(client, value, id_type="phone"):
    r = client.get("/lookup", params={"type": id_type, "value": value})
    assert r.status_code == 200, r.text
    return r.json()


# --- contract basics ------------------------------------------------------------

def test_health_needs_no_licence(client):
    assert client.get("/health").json() == {"ok": True}


def test_report_reply_shape_and_merge(client, clock):
    num = rand_mobile()
    a = client.post("/reports", json=report(clock, num))
    assert a.status_code == 201 and a.json()["merged"] is False and a.json()["case_id"]
    b = client.post("/reports", json=report(clock, "+91 " + num[:5] + " " + num[5:]))
    assert b.status_code == 201 and b.json()["merged"] is True and b.json()["case_id"] == a.json()["case_id"]


def test_duplicate_report_id_is_idempotent(client, clock):
    body = report(clock, rand_mobile())
    first = client.post("/reports", json=body).json()
    again = client.post("/reports", json=body)
    assert again.status_code == 201 and again.json() == first
    assert lookup(client, body["identifier_value"])["report_count"] == 1


def test_junk_rejected(client, clock):
    for value in ["12345", "test", "0000000000", "abc"]:
        assert client.post("/reports", json=report(clock, value)).status_code == 400
    assert client.post("/reports", json=report(clock, rand_mobile(), pincode="999999")).status_code == 400
    bad_time = report(clock, rand_mobile())
    bad_time["occurred_at"] = "yesterday"
    assert client.post("/reports", json=bad_time).status_code == 400
    future = report(clock, rand_mobile(), minutes_ago=-60 * 24)
    assert client.post("/reports", json=future).status_code == 400
    assert client.post("/reports", content=b"not json").status_code == 400


def test_unknown_scam_type_and_channel_accepted(client, clock):
    body = report(clock, rand_mobile(), scam_type="brand-new-trick", channel="Carrier pigeon")
    assert client.post("/reports", json=body).status_code == 201


def test_lookup_no_reports_and_invalid(client):
    out = lookup(client, rand_mobile())
    assert out["verdict"] == "NO_REPORTS" and out["report_count"] == 0 and out["evidence"] == []
    assert client.get("/lookup", params={"type": "phone", "value": "12345"}).status_code == 400
    assert client.get("/lookup", params={"type": "email", "value": "a@b.in"}).status_code == 400


def test_all_formats_give_same_answer(client, clock):
    for i in range(3):
        client.post("/reports", json=report(clock, "+91 98765 43210", minutes_ago=200 * i, note=PERSONAL[i]))
    answers = [lookup(client, v) for v in ["+91 98765 43210", "09876543210", "98765-43210", "919876543210"]]
    assert all(a == answers[0] for a in answers) and answers[0]["verdict"] == "KNOWN_SCAM"


# --- trust tricks over HTTP -------------------------------------------------------

def test_spam_six_times_429_and_one_person(client, clock):
    num, who, ip = rand_mobile(), "r_spammer", "103.21.58"
    codes = [client.post("/reports", json=report(clock, num, minutes_ago=50 - i * 8, reporter=who, ip=ip,
                                                 note=PERSONAL[i])).status_code for i in range(6)]
    assert codes[:2] == [201, 201] and set(codes[2:]) == {429}
    out = lookup(client, num)
    assert out["verdict"] != "KNOWN_SCAM" and out["distinct_reporters"] == 1


def test_tricks_in_quiet_areas_set_off_no_alert(client, clock):
    """Fake reports never set off an alert, even where every scam type is new."""
    num, who = rand_mobile(), "r_spammer2"
    for i in range(6):                                     # one person six times
        client.post("/reports", json=report(clock, num, minutes_ago=50 - i * 8, reporter=who, note=PERSONAL[i],
                                            pincode="226010", scam_type="job-offer"))
    num = rand_mobile()
    for i in range(22):                                    # 22 accounts on one Wi-Fi
        client.post("/reports", json=report(clock, num, minutes_ago=60 - i * 2, ip="49.207.99",
                                            note=random.choice(PERSONAL), pincode="700091"))
    for p in ("226010", "700091"):
        assert client.get("/alerts", params={"pincode": p}).json() == {"alerts": []}
        assert client.get("/map", params={"pincode": p, "radius_km": 1}).json()["clusters"] == []
    assert lookup(client, num)["distinct_reporters"] == 1


def test_one_genuine_report_of_new_type_alerts(client, clock):
    client.post("/reports", json=report(clock, rand_mobile(), pincode="682030", note=PERSONAL[0],
                                        scam_type="sextortion"))
    alerts = client.get("/alerts", params={"pincode": "682030"}).json()["alerts"]
    assert [a["type"] for a in alerts] == ["NEW_TYPE"]


def test_22_accounts_one_wifi(client, clock):
    num = rand_mobile()
    for i in range(22):
        client.post("/reports", json=report(clock, num, minutes_ago=60 - i * 2, ip="49.207.12", note=random.choice(PERSONAL)))
    out = lookup(client, num)
    assert out["verdict"] != "KNOWN_SCAM" and out["distinct_reporters"] == 1
    assert "X" in out["display_value"]


def test_40_friends_bomb_bakery_no_known_no_alert(client, clock):
    bakery = "+91 80 " + str(random.randint(2000, 9999)) + " " + str(random.randint(1000, 9999))
    for i in range(40):
        client.post("/reports", json=report(clock, bakery, minutes_ago=120 - i * 3, pincode="560038",
                                            note=random.choice(["", "scam", "fraud", "fake number"])))
    out = lookup(client, bakery)
    assert out["verdict"] != "KNOWN_SCAM" and "X" in out["display_value"]
    assert client.get("/alerts", params={"pincode": "560038"}).json() == {"alerts": []}
    assert client.get("/map", params={"pincode": "560038"}).json()["clusters"] == []


def test_real_campaign_known_and_unmasked(client, clock):
    num = rand_mobile()
    areas = ["560102", "560034", "400050", "110016", "500081"]
    for i in range(5):
        client.post("/reports", json=report(clock, num, minutes_ago=60 * 24 * 2 - i * 300, note=PERSONAL[i],
                                            pincode=areas[i]))
    out = lookup(client, num)
    assert out["verdict"] == "KNOWN_SCAM" and out["distinct_reporters"] == 5
    assert out["display_value"] == "+91" + num
    assert set(out["evidence"][0]) == {"occurred_at", "channel", "scam_type", "pincode"}


def test_two_reporters_masked_suspicious(client, clock):
    num = rand_mobile()
    for i in range(2):
        client.post("/reports", json=report(clock, num, minutes_ago=100 * i, note=PERSONAL[i]))
    out = lookup(client, num)
    assert out["verdict"] == "SUSPICIOUS" and out["display_value"] == num[:2] + "XXXXX" + num[-3:]


def test_few_reporters_get_hour_rounded_times(client, clock):
    num = rand_mobile()
    client.post("/reports", json=report(clock, num, minutes_ago=37, note=PERSONAL[0]))
    out = lookup(client, num)
    assert out["last_seen"].endswith(":00:00+05:30") and out["first_seen"] == out["last_seen"]
    assert all(e["occurred_at"].endswith(":00:00+05:30") for e in out["evidence"])
    for i in range(1, 4):                  # 3+ independent people: exact times
        client.post("/reports", json=report(clock, num, minutes_ago=37 + i * 7, note=PERSONAL[i],
                                            pincode=["400050", "110016", "500081"][i - 1]))
    out = lookup(client, num)
    assert out["distinct_reporters"] >= 3 and not out["last_seen"].endswith(":00:00+05:30")


def test_upi_url_sender(client, clock):
    for i in range(3):
        client.post("/reports", json=report(clock, "Refund.Help@YBL", id_type="upi", minutes_ago=90 * i, note=PERSONAL[i]))
    assert lookup(client, "refund.help@ybl", "upi")["verdict"] == "KNOWN_SCAM"
    client.post("/reports", json=report(clock, "http://www.sbi-kyc.in/pay?utm=sms", id_type="url"))
    out = lookup(client, "https://sbi-kyc.in/pay", "url")
    assert out["verdict"] == "SUSPICIOUS" and out["display_value"] == "sbi***.in/..."
    client.post("/reports", json=report(clock, "VM-SCAMXX", id_type="sender_id"))
    assert lookup(client, "AD-SCAMXX", "sender_id")["display_value"] == "SC****"


# --- verified, challenge ----------------------------------------------------------

def test_verified_numbers(client, clock):
    for i in range(6):
        client.post("/reports", json=report(clock, "1800 1600", minutes_ago=30 * i, note=PERSONAL[i]))
    out = lookup(client, "18001600")
    assert out["verdict"] == "VERIFIED_BUSINESS" and out["display_value"] == "18001600"
    for v, t in [("1930", "phone"), ("VM-HDFCBK", "sender_id"), ("https://cybercrime.gov.in/", "url"),
                 ("FreshBakes@OKAXIS", "upi"), ("+91 80 4100 2233", "phone")]:
        assert lookup(client, v, t)["verdict"] == "VERIFIED_BUSINESS"
    assert client.get("/alerts", params={"pincode": "560102"}).json() == {"alerts": []}


def test_challenge_puts_under_review(client, clock):
    num = rand_mobile()
    for i in range(4):
        client.post("/reports", json=report(clock, num, minutes_ago=100 * i, note=PERSONAL[i]))
    assert lookup(client, num)["verdict"] == "KNOWN_SCAM"
    r = client.post("/challenges", json={"identifier_type": "phone", "identifier_value": num,
                                         "claimant_name": "Fresh Bakes", "contact_email": "o@example.com",
                                         "proof_note": "GST certificate"})
    assert r.status_code == 201 and r.json()["status"] == "under_review"
    out = lookup(client, num)
    assert out["challenged"] is True and out["verdict"] != "KNOWN_SCAM"


# --- map and alerts ---------------------------------------------------------------

def test_map_window_and_area_points(client, clock):
    num = rand_mobile()
    client.post("/reports", json=report(clock, num, minutes_ago=60 * 24 * 20, pincode="560102", note=PERSONAL[0]))
    assert client.get("/map", params={"pincode": "560102"}).json()["clusters"] == []
    client.post("/reports", json=report(clock, rand_mobile(), minutes_ago=60, pincode="560102", note=PERSONAL[1]))
    c = client.get("/map", params={"pincode": "560102"}).json()["clusters"]
    assert len(c) == 1 and c[0]["lat"] == 12.9116 and c[0]["lng"] == 77.6473 and c[0]["count"] == 1
    assert client.get("/map", params={"pincode": "000000"}).status_code == 400


def test_spike_and_new_type(client, clock):
    p = "560066"
    for d in range(2, 9):                                  # baseline: 1 report/day, days 1.5 to 7.5 ago
        client.post("/reports", json=report(clock, rand_mobile(), minutes_ago=60 * 24 * d - 60 * 12, pincode=p,
                                            note=PERSONAL[d % 8]))
    assert client.get("/alerts", params={"pincode": p}).json() == {"alerts": []}
    for i in range(6):                                     # 6 different people today
        client.post("/reports", json=report(clock, rand_mobile(), minutes_ago=30 + i * 10, pincode=p,
                                            note=PERSONAL[i], scam_type="job-offer"))
    alerts = client.get("/alerts", params={"pincode": p}).json()["alerts"]
    spike = [a for a in alerts if a["type"] == "SPIKE"][0]
    assert spike["count"] == 6 and spike["baseline_per_day"] == 1.0 and spike["window"] == "24h"
    assert any(a["type"] == "NEW_TYPE" and a["scam_type"] == "job-offer" for a in alerts)


# --- reset, licence, privacy --------------------------------------------------------

def test_reset(client, clock):
    num = rand_mobile()
    client.post("/reports", json=report(clock, num))
    assert client.post("/admin/reset").status_code == 401
    assert client.post("/admin/reset", headers={"X-Admin-Key": "wrong"}).status_code == 401
    assert lookup(client, num)["report_count"] == 1
    assert client.post("/admin/reset", headers={"X-Admin-Key": ADMIN}).status_code == 200
    assert lookup(client, num)["verdict"] == "NO_REPORTS"


def test_licence_off_by_default(tmp_path, clock):
    from fastapi.testclient import TestClient
    from conftest import PUB
    from trustmap.main import create_app
    c = TestClient(create_app(str(tmp_path / "o.db"), PUB, clock=clock, background=False))
    assert c.get("/lookup", params={"type": "phone", "value": "1930"}).status_code == 200
    assert c.get("/license").json()["required"] is False


def test_licence_expiry_and_renewal_keeps_data(client, clock):
    num = rand_mobile()
    client.post("/reports", json=report(clock, num))
    now = dt.datetime.fromtimestamp(clock(), IST)
    assert client.post("/license", json=sign(now + dt.timedelta(minutes=5))).status_code == 200
    clock.t += 301
    r = client.get("/lookup", params={"type": "phone", "value": num})
    assert r.status_code == 403 and r.json() == {"error": "LICENSE_EXPIRED"}
    assert client.post("/reports", json=report(clock, num)).status_code == 403
    assert client.get("/health").status_code == 200
    assert client.get("/license").json()["status"] == "expired"
    later = dt.datetime.fromtimestamp(clock(), IST)
    assert client.post("/license", json=sign(later + dt.timedelta(days=30))).status_code == 200
    assert lookup(client, num)["report_count"] == 1


def test_tampered_licence_rejected(client, clock):
    body = sign(dt.datetime.fromtimestamp(clock(), IST) + dt.timedelta(minutes=5))
    body["expires_at"] = "2030-01-01T00:00:00+05:30"
    assert client.post("/license", json=body).status_code == 400
    assert client.get("/license").json()["status"] == "valid"


def test_privacy_no_raw_ids_or_notes_in_db(client, clock):
    body = report(clock, rand_mobile(), reporter="r_secret_reporter", ip="203.0.113", note="my unique private note text")
    client.post("/reports", json=body)
    db = client.app_service.db
    dump = "\n".join(str(tuple(r)) for t in ("reports", "cases") for r in db.q(f"SELECT * FROM {t}"))
    for secret in ("r_secret_reporter", "203.0.113", "my unique private note"):
        assert secret not in dump


def test_why_explains_verdicts_without_reporter_data(client, clock):
    bakery = "+91 80 " + str(random.randint(2000, 9999)) + " " + str(random.randint(1000, 9999))
    for i in range(30):
        client.post("/reports", json=report(clock, bakery, minutes_ago=100 - i * 3, pincode="560038",
                                            reporter=f"r_friend_{i}", ip=f"10.1.{i}", note=random.choice(["", "scam"])))
    out = lookup(client, bakery)
    codes = [w["code"] for w in out["why"]]
    assert "COORDINATED" in codes and "NEED_MORE" in codes
    num = rand_mobile()
    for i in range(4):
        client.post("/reports", json=report(clock, num, minutes_ago=600 - i * 120, note=PERSONAL[i],
                                            pincode=["560102", "400050", "110016", "500081"][i]))
    assert lookup(client, num)["why"][-1]["code"] == "CONFIRMED"
    assert lookup(client, rand_mobile())["why"][0]["code"] == "NO_REPORTS"
    assert lookup(client, "1930")["why"][0]["code"] == "VERIFIED"
    text = str(out["why"])
    assert "r_friend" not in text and "10.1." not in text


def test_crew_reusing_accounts_on_a_second_number_folds_both(client, clock):
    crew = [(f"r_crew_{uuid.uuid4().hex[:6]}", f"10.{i}.{random.randint(0, 255)}") for i in range(4)]
    areas = ["560102", "400050", "110016", "500081"]
    first, second = rand_mobile(), rand_mobile()
    for i in range(40):                    # other people on the server, so 4 shared accounts beat chance
        client.post("/reports", json=report(clock, rand_mobile(), minutes_ago=5000 - i * 60, note=PERSONAL[i % 8]))
    for i, (who, ip) in enumerate(crew):
        client.post("/reports", json=report(clock, first, minutes_ago=3000 - i * 200, reporter=who, ip=ip,
                                            note=PERSONAL[i], pincode=areas[i]))
    assert lookup(client, first)["verdict"] == "KNOWN_SCAM"
    for i, (who, ip) in enumerate(crew):
        client.post("/reports", json=report(clock, second, minutes_ago=600 - i * 100, reporter=who, ip=ip,
                                            note=PERSONAL[i + 4], pincode=areas[i]))
    for num in (first, second):            # the earlier number is fixed at once, not on the next re-score
        out = lookup(client, num)
        assert out["verdict"] == "SUSPICIOUS" and out["distinct_reporters"] == 1
        coord = next(w for w in out["why"] if w["code"] == "COORDINATED")
        assert "CREW" in coord["signs"] and "r_crew" not in str(out["why"])


def test_victims_meeting_again_in_pairs_stay_independent(client, clock):
    shared = [(f"r_{uuid.uuid4().hex[:8]}", f"10.9.{i}") for i in range(2)]
    nums = [rand_mobile(), rand_mobile()]
    for k, num in enumerate(nums):
        people = shared + [(f"r_{uuid.uuid4().hex[:8]}", f"10.8.{10 * k + i}") for i in range(2)]
        for i, (who, ip) in enumerate(people):
            client.post("/reports", json=report(clock, num, minutes_ago=900 - 200 * k - i * 30, reporter=who, ip=ip,
                                                note=PERSONAL[(i + k) % 8], pincode=["560102", "400050"][i % 2]))
    assert [lookup(client, n)["verdict"] for n in nums] == ["KNOWN_SCAM", "KNOWN_SCAM"]


# --- dispute lifecycle ----------------------------------------------------------

from conftest import ADMIN  # noqa: E402

DAY = 86400
ADMIN_H = {"X-Admin-Key": ADMIN}


def known_number(client, clock, n=4):
    num = rand_mobile()
    for i in range(n):
        client.post("/reports", json=report(clock, num, minutes_ago=100 * i + 10, note=PERSONAL[i],
                                            pincode=["560102", "400050", "110016", "500081", "600020"][i % 5]))
    assert lookup(client, num)["verdict"] == "KNOWN_SCAM"
    return num


def dispute(client, num):
    return client.post("/challenges", json={"identifier_type": "phone", "identifier_value": num,
                                            "claimant_name": "Fresh Bakes", "contact_email": "o@example.com",
                                            "proof_note": "GST certificate"})


def test_dispute_expires_and_cannot_be_refiled(client, clock):
    num = known_number(client, clock)
    assert dispute(client, num).status_code == 201
    out = lookup(client, num)
    assert out["challenged"] is True and out["verdict"] == "SUSPICIOUS"
    assert out["dispute"]["status"] == "under_review" and out["dispute"]["review_ends"]
    assert "UNDER_REVIEW" in [w["code"] for w in out["why"]]
    assert dispute(client, num).json()["status"] == "under_review"          # same dispute again is idempotent
    clock.t += 7 * DAY + 1
    out = lookup(client, num)
    assert out["challenged"] is False and out["verdict"] == "KNOWN_SCAM" and out["dispute"]["status"] == "expired"
    assert "DISPUTE_EXPIRED" in [w["code"] for w in out["why"]]
    r = dispute(client, num)
    assert r.status_code == 409 and r.json() == {"error": "CHALLENGE_CLOSED"}


def test_admin_reject_restores_verdict(client, clock):
    num = known_number(client, clock)
    chid = dispute(client, num).json()["challenge_id"]
    r = client.post(f"/admin/challenges/{chid}", json={"decision": "reject", "note": "no GST record"}, headers=ADMIN_H)
    assert r.status_code == 200 and r.json()["status"] == "rejected"
    out = lookup(client, num)
    assert out["verdict"] == "KNOWN_SCAM" and out["challenged"] is False
    assert "DISPUTE_REJECTED" in [w["code"] for w in out["why"]]
    assert dispute(client, num).status_code == 409
    assert client.post(f"/admin/challenges/{chid}", json={"decision": "approve"}, headers=ADMIN_H).status_code == 409


def test_admin_approve_makes_it_verified_and_penalises_reporters(client, clock):
    num = known_number(client, clock)
    chid = dispute(client, num).json()["challenge_id"]
    assert client.post(f"/admin/challenges/{chid}", json={"decision": "approve"}, headers=ADMIN_H).status_code == 200
    out = lookup(client, num)
    assert out["verdict"] == "VERIFIED_BUSINESS" and out["verified_name"] == "Fresh Bakes"
    assert out["why"][0]["text"].startswith("Verified after review")
    db = client.app_service.db
    cid = db.one("SELECT case_id FROM cases WHERE value = ?", ("+91" + num,))["case_id"]
    assert all(r["on_verified"] == 1 for r in db.q("SELECT on_verified FROM reports WHERE case_id = ?", (cid,)))
    assert client.get("/map", params={"pincode": "560102", "radius_km": 1}).json()["clusters"] == []


def test_contested_when_reports_keep_coming(client, clock):
    num = known_number(client, clock)
    dispute(client, num)
    for i in range(3):
        client.post("/reports", json=report(clock, num, minutes_ago=5, note=PERSONAL[4 + i], pincode="600020"))
    out = lookup(client, num)
    assert out["verdict"] == "SUSPICIOUS" and out["dispute"]["contested"] is True
    assert "CONTESTED" in [w["code"] for w in out["why"]]
    listing = client.get("/admin/challenges", params={"status": "under_review"}, headers=ADMIN_H).json()
    item = listing["disputes"][0]
    assert item["reports"]["contested"] is True and item["reports"]["new_since_filing"] == 3
    assert item["claimant_name"] == "Fresh Bakes" and item["identifier"]["value"] == "+91" + num
    assert not re.search(r"\br_[0-9a-f]{8}\b", str(listing)) and "reporter_id" not in str(listing)


def test_admin_needs_key(client, clock, tmp_path):
    num = known_number(client, clock)
    chid = dispute(client, num).json()["challenge_id"]
    assert client.get("/admin/challenges").status_code == 401
    assert client.get("/admin/challenges", headers={"X-Admin-Key": "wrong"}).status_code == 401
    assert client.post(f"/admin/challenges/{chid}", json={"decision": "approve"}).status_code == 401
    assert client.post("/admin/challenges/chl_missing", json={"decision": "approve"}, headers=ADMIN_H).status_code == 404
    assert client.post(f"/admin/challenges/{chid}", json={"decision": "maybe"}, headers=ADMIN_H).status_code == 400


def test_admin_disabled_without_key(tmp_path, clock):
    from fastapi.testclient import TestClient
    from conftest import PUB
    from trustmap.main import create_app
    c = TestClient(create_app(str(tmp_path / "x.db"), PUB, clock=clock, background=False, admin_key=""))
    now = dt.datetime.fromtimestamp(clock(), IST)
    c.post("/license", json=sign(now + dt.timedelta(days=30)))
    assert c.get("/admin/challenges", headers={"X-Admin-Key": ""}).status_code == 503


def test_dispute_on_unreported_number_and_reset(client, clock):
    num = rand_mobile()
    assert dispute(client, num).status_code == 201
    out = lookup(client, num)
    assert out["verdict"] == "NO_REPORTS" and out["challenged"] is True
    assert [w["code"] for w in out["why"]] == ["NO_REPORTS", "UNDER_REVIEW"]
    client.post("/admin/reset", headers=ADMIN_H)
    assert "dispute" not in lookup(client, num) and dispute(client, num).status_code == 201


# --- our own app ----------------------------------------------------------------

def test_app_report_without_ip_prefix_uses_connection(client, clock):
    num = rand_mobile()
    for i in range(3):
        body = report(clock, num, minutes_ago=30 - i, note=PERSONAL[i])
        del body["ip_prefix"]
        r = client.post("/reports", json=body, headers={"X-Forwarded-For": "1.2.3.4, 49.207.12.77"})
        assert r.status_code == 201
    assert lookup(client, num)["distinct_reporters"] == 1          # same connection within 24 h


def test_connection_prefix():
    from trustmap.service import connection_prefix
    assert connection_prefix("49.207.12.77") == "49.207.12"
    assert connection_prefix("::ffff:49.207.12.77") == "49.207.12"
    assert connection_prefix("2401:4900:1c2a:abcd::1") == "2401:4900:1c2a"
    assert connection_prefix("garbage") is None


def test_areas_endpoint(client):
    areas = client.get("/areas").json()["areas"]
    assert len(areas) == 25 and {"pincode", "locality", "city", "lat", "lng"} <= set(areas[0])


def test_app_files_load_when_licence_expired(tmp_path, clock):
    from fastapi.testclient import TestClient
    from conftest import PUB
    from trustmap.main import create_app
    web = tmp_path / "web"
    (web / "assets").mkdir(parents=True)
    (web / "index.html").write_text("<html>app</html>")
    (web / "assets" / "app.js").write_text("1")
    c = TestClient(create_app(str(tmp_path / "w.db"), PUB, clock=clock, background=False, web_dir=str(web),
                              license_required=True))
    assert c.get("/").text == "<html>app</html>" and c.get("/assets/app.js").status_code == 200
    assert c.get("/lookup", params={"type": "phone", "value": "1930"}).json() == {"error": "LICENSE_EXPIRED"}
    assert c.get("/areas").status_code == 403
