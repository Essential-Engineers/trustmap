"""End-to-end against the brief's Appendix A contract (in-process client, fake clock)."""
import datetime as dt
import random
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
    """Bonus: fake reports never set off an alert, even where every scam type is new."""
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
    assert client.post("/admin/reset").status_code == 200
    assert lookup(client, num)["verdict"] == "NO_REPORTS"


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
