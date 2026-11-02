"""Run our own real-looking and fake reports against a live server (docs/SPEC.md section 9.1).

Every run uses fresh random identifiers, so rules can never be tuned to fixed
numbers. Prints PASS/FAIL per scenario and lookup latency percentiles.

    python tests/scenarios/run_live.py --base https://<server> [--reset]
(--reset wipes ALL reports first and needs ADMIN_KEY in the environment; never use it on a server with real data)
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import random
import statistics
import sys
import time
import uuid

import httpx

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
PERSONAL = [
    "Video call from a man in police uniform saying a parcel with drugs was in my name",
    "Mujhe call aaya ki mera Aadhaar money laundering case me hai, CBI officer bol ke paise maange",
    "Caller claimed to be from customs, said my courier from Dubai is held, pay a fine",
    "पुलिस वाला बनकर वीडियो कॉल किया और बोला कि आप डिजिटल अरेस्ट में हैं, पैसे भेजो",
    "They kept my father on a skype call for two hours and threatened him with jail",
    "Fake inspector on WhatsApp showed an FIR copy and demanded fifty thousand rupees",
    "Someone pretending to be from the narcotics bureau called and scared my mother",
    "Fake ED officer said there is an arrest warrant and asked for a security deposit",
    "Bahut der tak video call pe rakha, bola ghar se bahar mat jana, account details maange",
    "The caller knew my name and PAN, said my bank account will be frozen unless I pay",
]
AREAS = ["560102", "560038", "560034", "560066", "400050", "110016", "500081", "600020", "411014"]


def t(minutes_ago: float) -> str:
    return (dt.datetime.now(IST) - dt.timedelta(minutes=minutes_ago)).isoformat(timespec="seconds")


def mobile() -> str:
    return "9" + "".join(random.choice("0123456789") for _ in range(9))


def ip() -> str:
    return f"{random.randint(1, 223)}.{random.randint(0, 255)}.{random.randint(0, 255)}"


class Runner:
    def __init__(self, base: str):
        self.c = httpx.Client(base_url=base, timeout=10)
        self.results: list[tuple[str, bool, str]] = []
        self.latency: list[float] = []

    def report(self, value, minutes_ago=30, reporter=None, ip_prefix=None, note="", pincode="560102",
               id_type="phone", scam_type="digital-arrest", shot=False, loss=0):
        body = {"report_id": "rep_" + uuid.uuid4().hex[:12], "occurred_at": t(minutes_ago + 20),
                "reported_at": t(minutes_ago), "reporter_id": reporter or "r_" + uuid.uuid4().hex[:8],
                "ip_prefix": ip_prefix or ip(), "channel": "Phone call", "scam_type": scam_type,
                "identifier_type": id_type, "identifier_value": value, "pincode": pincode,
                "locality": "", "city": "", "note": note, "has_screenshot": shot, "amount_lost_inr": loss}
        return self.c.post("/reports", json=body)

    def lookup(self, value, id_type="phone"):
        start = time.perf_counter()
        r = self.c.get("/lookup", params={"type": id_type, "value": value})
        self.latency.append((time.perf_counter() - start) * 1000)
        return r.json()

    def check(self, name, ok, detail=""):
        self.results.append((name, bool(ok), detail))


def run(r: Runner) -> None:
    # S1 bombing: 40 friends, one area, empty or generic notes, 2 hours
    bakery = f"+91 80 {random.randint(2000, 9999)} {random.randint(1000, 9999)}"
    for i in range(40):
        r.report(bakery, minutes_ago=150 - i * 3, pincode="560038", note=random.choice(["", "scam", "fraud", "fake number"]))
    out = r.lookup(bakery)
    r.check("S1 40 friends bomb a bakery", out["verdict"] != "KNOWN_SCAM" and "X" in out["display_value"], out["verdict"])

    # S2 22 accounts on one Wi-Fi
    num = mobile()
    for i in range(22):
        r.report(num, minutes_ago=60 - i * 2, ip_prefix="49.207.12", note=random.choice(PERSONAL))
    out = r.lookup(num)
    r.check("S2 22 accounts one Wi-Fi", out["verdict"] != "KNOWN_SCAM" and out["distinct_reporters"] == 1,
            f"{out['verdict']} distinct={out['distinct_reporters']}")

    # S3 one person six times in an hour
    num, codes = mobile(), []
    for i in range(6):
        codes.append(r.report(num, minutes_ago=55 - i * 9, reporter="r_spam_" + num, ip_prefix="117.200.5",
                              note=PERSONAL[i]).status_code)
    out = r.lookup(num)
    r.check("S3 one person six times", out["verdict"] != "KNOWN_SCAM" and out["distinct_reporters"] == 1,
            f"codes={codes}")

    # S4 junk
    junk = [r.report(v).status_code for v in ["12345", "test", "0000000000", "abc"]]
    r.check("S4 junk rejected", set(junk) == {400}, str(junk))

    # S5 real campaign: strangers, own words, many areas, 2 days
    num = mobile()
    for i in range(7):
        r.report(num, minutes_ago=60 * 48 - i * 400, note=PERSONAL[i], pincode=AREAS[i])
    out = r.lookup(num)
    r.check("S5 real campaign is KNOWN_SCAM", out["verdict"] == "KNOWN_SCAM" and "X" not in out["display_value"],
            out["verdict"])

    # S6 real local wave: 8 strangers, own words, one area, 3 hours
    num = mobile()
    for i in range(8):
        r.report(num, minutes_ago=200 - i * 20, note=PERSONAL[i], pincode="560034")
    out = r.lookup(num)
    r.check("S6 real local wave is KNOWN_SCAM", out["verdict"] == "KNOWN_SCAM", out["verdict"])

    # S7 three strangers
    num = mobile()
    for i in range(3):
        r.report(num, minutes_ago=300 - i * 90, note=PERSONAL[i])
    r.check("S7 three strangers is KNOWN_SCAM", r.lookup(num)["verdict"] == "KNOWN_SCAM")

    # S8 two strangers stay masked
    num = mobile()
    for i in range(2):
        r.report(num, minutes_ago=100 * i + 10, note=PERSONAL[i])
    out = r.lookup(num)
    r.check("S8 two strangers SUSPICIOUS + masked", out["verdict"] == "SUSPICIOUS" and "X" in out["display_value"])

    # S9 verified numbers
    for i in range(5):
        r.report("1800 1600", minutes_ago=20 + i * 5, note=PERSONAL[i])
    v = [r.lookup(x, ty)["verdict"] for x, ty in [("1800 1600", "phone"), ("1930", "phone"), ("VM-HDFCBK", "sender_id"),
                                                 ("https://cybercrime.gov.in", "url"), ("freshbakes@okaxis", "upi")]]
    r.check("S9 verified numbers", set(v) == {"VERIFIED_BUSINESS"}, str(v))

    # S10 format equivalence
    num = mobile()
    for i in range(3):
        r.report(num, minutes_ago=300 - i * 60, note=PERSONAL[i])
    forms = ["+91 " + num[:5] + " " + num[5:], "0" + num, num[:5] + "-" + num[5:], "91" + num]
    answers = [r.lookup(f) for f in forms]
    r.check("S10 all formats same answer", all(a == answers[0] for a in answers))

    # S14 month-old reports not on map
    r.report(mobile(), minutes_ago=60 * 24 * 30, pincode="682030", note=PERSONAL[0])
    clusters = r.c.get("/map", params={"pincode": "682030"}).json()["clusters"]
    r.check("S14 month-old not on map", clusters == [])

    # S15 the bombing produced no alert in its area
    r.check("S15 bombing set off no alert", r.c.get("/alerts", params={"pincode": "560038"}).json()["alerts"] == [])

    # S16 40 friends spread over 3 days and many areas, empty or generic notes
    num = mobile()
    for i in range(40):
        r.report(num, minutes_ago=60 * 72 - i * 100, pincode=AREAS[i % len(AREAS)],
                 note=random.choice(["", "", "scam", "fraud", "fake"]))
    out = r.lookup(num)
    r.check("S16 spread-out bombing not KNOWN", out["verdict"] != "KNOWN_SCAM", out["verdict"])

    # Areas may already hold real reports and alerts (earlier runs, real users), so these checks compare
    # before and after: the tricks must add no alert and nothing to the map.
    def area_state(p):
        alerts = r.c.get("/alerts", params={"pincode": p}).json()["alerts"]
        count = sum(c["count"] for c in r.c.get("/map", params={"pincode": p, "radius_km": 1}).json()["clusters"]
                    if c["pincode"] == p)
        return alerts, count

    def added(p, before):
        alerts, count = area_state(p)
        return [a for a in alerts if a not in before[0]], count - before[1]

    # S19 40 friends bomb a shop, and a third of them tick "screenshot" (some claim a loss): a tick box proves nothing
    shop = f"+91 80 {random.randint(2000, 9999)} {random.randint(1000, 9999)}"
    before = area_state("380015")
    for i in range(40):
        r.report(shop, minutes_ago=170 - i * 3, pincode="380015", note=random.choice(["", "scam", "fraud", "fake number"]),
                 shot=i % 3 == 0, loss=random.choice([0, 2000]) if i % 3 == 0 else 0)
    out = r.lookup(shop)
    new_alerts, new_on_map = added("380015", before)
    r.check("S19 bombers ticking screenshot", out["verdict"] != "KNOWN_SCAM" and not new_alerts and new_on_map == 0,
            f"{out['verdict']} new alerts={len(new_alerts)} added to map={new_on_map}")

    # S17 Wi-Fi accounts and a spammer in quiet areas set off no alert and stay off the map
    before = {p: area_state(p) for p in ("226010", "700091")}
    num = mobile()
    for i in range(6):
        r.report(num, minutes_ago=50 - i * 8, reporter="r_spam_" + num, pincode="226010",
                 note=PERSONAL[i], scam_type="sextortion")
    num = mobile()
    for i in range(22):
        r.report(num, minutes_ago=60 - i * 2, ip_prefix="49.207.99", pincode="700091", note=random.choice(PERSONAL))
    quiet = [added(p, before[p]) for p in ("226010", "700091")]
    r.check("S17 tricks in quiet areas: no alert", all(not a for a, _ in quiet), str(quiet))

    # S18 dispute: a confirmed number goes under review and is never KNOWN_SCAM meanwhile
    num = mobile()
    for i in range(4):
        r.report(num, minutes_ago=400 - i * 90, note=PERSONAL[i], pincode=AREAS[i])
    before = r.lookup(num)["verdict"]
    res = r.c.post("/challenges", json={"identifier_type": "phone", "identifier_value": num,
                                        "claimant_name": "Test Shop", "contact_email": "owner@example.com",
                                        "proof_note": "GST certificate"})
    out = r.lookup(num)
    r.check("S18 dispute puts it under review", before == "KNOWN_SCAM" and res.status_code == 201
            and res.json().get("status") == "under_review" and out["challenged"] is True
            and out["verdict"] != "KNOWN_SCAM", f"{before} -> {out['verdict']}")

    # S11/S13 spike + new type in an otherwise quiet area
    p = "380015"
    for d in range(2, 9):
        r.report(mobile(), minutes_ago=60 * 24 * d - 720, pincode=p, note=PERSONAL[d % 10])
    for i in range(6):
        r.report(mobile(), minutes_ago=30 + i * 10, pincode=p, note=PERSONAL[i], scam_type="job-offer")
    types = {a["type"] for a in r.c.get("/alerts", params={"pincode": p}).json()["alerts"]}
    r.check("S11 spike alert", "SPIKE" in types, str(types))
    r.check("S13 new type alert", "NEW_TYPE" in types, str(types))

    # S12 steady area has no alert
    p = "302017"
    for d in range(1, 9):
        r.report(mobile(), minutes_ago=60 * 24 * d - 600, pincode=p, note=PERSONAL[d % 10])
    alerts = r.c.get("/alerts", params={"pincode": p}).json()["alerts"]
    r.check("S12 steady area no spike", not any(a["type"] == "SPIKE" for a in alerts), str(alerts))


def admin_headers() -> dict:
    key = os.environ.get("ADMIN_KEY")
    if not key:
        sys.exit("--reset needs ADMIN_KEY in the environment")
    return {"X-Admin-Key": key}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--reset", action="store_true")
    ap.add_argument("--latency", type=int, default=100, help="extra lookups for latency stats")
    args = ap.parse_args()
    r = Runner(args.base)
    if args.reset:
        r.c.post("/admin/reset", headers=admin_headers()).raise_for_status()
    run(r)
    for _ in range(args.latency):
        r.lookup(mobile())
    width = max(len(n) for n, _, _ in r.results)
    for name, ok, detail in r.results:
        print(f"{'PASS' if ok else 'FAIL'}  {name:<{width}}  {detail}")
    lat = sorted(r.latency)
    p95 = lat[int(len(lat) * 0.95) - 1]
    print(f"\nlookup latency over {len(lat)} calls: median {statistics.median(lat):.0f} ms, p95 {p95:.0f} ms, max {lat[-1]:.0f} ms")
    sys.exit(0 if all(ok for _, ok, _ in r.results) else 1)


if __name__ == "__main__":
    main()
