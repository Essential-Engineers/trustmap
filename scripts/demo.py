"""Three-run demo for the pitch and video: fake reports stopped, a real scam confirmed, a verified number safe.

Uses fresh random numbers every run and only the public API (no reset, no admin key), so it is
safe on the live server. Prints what a viewer needs to see: verdict, people counted, masking, why.

    python scripts/demo.py --base https://trsutmap-cyberforge.centralindia.cloudapp.azure.com
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import random
import uuid
from pathlib import Path

import httpx

DATA = Path(__file__).resolve().parents[1] / "data"
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
AREAS = [r["pincode"] for r in csv.DictReader(open(DATA / "areas.csv", encoding="utf-8"))]
VERIFIED = next(r for r in csv.DictReader(open(DATA / "verified.csv", encoding="utf-8")) if r["type"] == "phone")
VICTIMS = [
    "A man in police uniform on a video call said a parcel with drugs was booked in my name",
    "Caller said he was a CBI officer, my Aadhaar was in a money laundering case, asked me to move money",
    "Mujhe video call pe 3 ghante rakha, bola ghar se bahar mat jana, safe account me paise daalo",
    "Fake customs officer said my courier from Dubai is held and I must pay a fine on UPI",
    "पुलिस वाला बनकर वीडियो कॉल किया, बोला आप डिजिटल अरेस्ट में हैं, पैसे भेजो",
    "They showed a fake FIR on WhatsApp and kept my father on the call for two hours",
    "Officer said there is an arrest warrant against me and I must pay a security deposit today",
]


def ts(minutes_ago: float) -> str:
    return (dt.datetime.now(IST) - dt.timedelta(minutes=minutes_ago)).isoformat(timespec="seconds")


def report(c: httpx.Client, value: str, minutes_ago: float, pincode: str, note: str = "",
           scam_type: str = "digital-arrest", ip: str | None = None) -> int:
    body = {"report_id": "rep_demo" + uuid.uuid4().hex[:10], "occurred_at": ts(minutes_ago + 15),
            "reported_at": ts(minutes_ago), "reporter_id": "r_" + uuid.uuid4().hex[:8],
            "ip_prefix": ip or f"{random.randint(11, 223)}.{random.randint(0, 255)}.{random.randint(0, 255)}",
            "channel": "Phone call", "scam_type": scam_type, "identifier_type": "phone", "identifier_value": value,
            "pincode": pincode, "locality": "", "city": "", "note": note, "has_screenshot": False,
            "amount_lost_inr": 0}
    return c.post("/reports", json=body).status_code


def show(c: httpx.Client, title: str, value: str, expect: str) -> bool:
    out = c.get("/lookup", params={"type": "phone", "value": value}).json()
    ok = out["verdict"] == expect
    print(f"\n{title}")
    print(f"  verdict      {out['verdict']}  ({'as expected' if ok else 'EXPECTED ' + expect})")
    n = out["distinct_reporters"]
    print(f"  reports      {out['report_count']}, counted as {n} independent {'person' if n == 1 else 'people'}")
    print(f"  shown as     {out['display_value']}")
    for w in out.get("why", []):
        print(f"  why          {w['text']}")
    return ok


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    args = ap.parse_args()
    c = httpx.Client(base_url=args.base, timeout=15)
    if c.get("/license").json().get("status") != "valid":
        raise SystemExit("licence is not valid on this server")
    results = []

    # 1. The brief's trick: 40 friends of a rival bomb a real bakery in one area, within 2 hours.
    bakery = f"+91 80 {random.randint(2000, 9999)} {random.randint(1000, 9999)}"
    alerts_in = lambda p: c.get("/alerts", params={"pincode": p}).json()["alerts"]  # noqa: E731
    quiet = [p for p in AREAS if not alerts_in(p)]                    # earlier real reports may alert elsewhere
    area = random.choice(quiet or AREAS)
    before = alerts_in(area)
    codes = [report(c, bakery, 120 - i * 3, area, random.choice(["", "", "scam", "fraud", "fake number", "dhokha"]),
                    scam_type=random.choice(["fake-customer-care", "upi-refund-qr"])) for i in range(40)]
    results.append(show(c, f"1. 40 friends report a real bakery ({codes.count(201)} reports accepted)", bakery,
                        "SUSPICIOUS"))
    new_alerts = [a for a in alerts_in(area) if a not in before]
    print(f"  alerts       {len(new_alerts)} new in that area (fake reports never set off an alert)")
    results.append(not new_alerts)

    # 2. A real scam: 7 unrelated people, different networks and areas, own words, over 2 days.
    scam = "9" + "".join(random.choice("0123456789") for _ in range(9))
    for i, note in enumerate(VICTIMS):
        report(c, scam, 60 * 48 - i * 400, random.choice(AREAS), note)
    results.append(show(c, "2. 7 unrelated victims report a digital-arrest caller", scam, "KNOWN_SCAM"))

    # 3. A verified number (from data/verified.csv) reported by 15 people still shows as verified.
    for i in range(15):
        report(c, VERIFIED["value"], 90 - i * 5, random.choice(AREAS), random.choice(["", "scam", "fraud call"]))
    results.append(show(c, f"3. 15 people report {VERIFIED['name']} ({VERIFIED['value']})", VERIFIED["value"],
                        "VERIFIED_BUSINESS"))

    print(f"\n{sum(results)}/{len(results)} checks as expected")
    raise SystemExit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
