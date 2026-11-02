"""Load test: bulk-load reports from many simulated people, then time lookups (NFR-P1).

Loads --reports reports over many identifiers with --workers parallel senders,
then runs lookups for --seconds (long enough to overlap the 30 s background
re-score) and prints latency percentiles.

    python tests/load/load_test.py --base http://127.0.0.1:8765 [--reset] [--pool 300]
(--reset wipes ALL reports first and needs ADMIN_KEY in the environment)
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import os
import random
import statistics
import sys
import threading
import time
import uuid
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scenarios"))
from run_live import AREAS, PERSONAL, ip, mobile  # noqa: E402

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
local = threading.local()


def client(base: str) -> httpx.Client:
    if not hasattr(local, "c"):
        local.c = httpx.Client(base_url=base, timeout=30)
    return local.c


PEOPLE: list[tuple[str, str]] = []      # --pool: a fixed set of people, like a tester reusing ids


def body(value: str, minutes_ago: float, note: str, pincode: str) -> dict:
    now = dt.datetime.now(IST)
    who, conn = random.choice(PEOPLE) if PEOPLE else ("r_" + uuid.uuid4().hex[:8], ip())
    return {"report_id": "rep_" + uuid.uuid4().hex[:12],
            "occurred_at": (now - dt.timedelta(minutes=minutes_ago + 10)).isoformat(timespec="seconds"),
            "reported_at": (now - dt.timedelta(minutes=minutes_ago)).isoformat(timespec="seconds"),
            "reporter_id": who, "ip_prefix": conn, "channel": "Phone call",
            "scam_type": random.choice(["digital-arrest", "job-offer", "fake-kyc-link", "otp-call"]),
            "identifier_type": "phone", "identifier_value": value, "pincode": pincode,
            "note": note, "has_screenshot": False, "amount_lost_inr": 0}


def plan(n_reports: int) -> list[dict]:
    """Mix: many cases with 1-8 genuine reports, plus some 40-report bombings."""
    out: list[dict] = []
    while len(out) < n_reports:
        if random.random() < 0.05:
            num, p = mobile(), random.choice(AREAS)
            out += [body(num, 120 - i * 3, random.choice(["", "scam", "fraud"]), p) for i in range(40)]
        else:
            num = mobile()
            k = random.randint(1, 8)
            out += [body(num, random.uniform(0, 60 * 24 * 6), random.choice(PERSONAL), random.choice(AREAS))
                    for _ in range(k)]
    random.shuffle(out)
    return out[:n_reports]


def pct(xs: list[float], p: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(len(xs) * p))]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--reset", action="store_true")
    ap.add_argument("--reports", type=int, default=5000)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--seconds", type=int, default=45)
    ap.add_argument("--pool", type=int, default=0, help="draw reporters from this many people (0 = fresh each)")
    args = ap.parse_args()
    PEOPLE.extend(("r_" + uuid.uuid4().hex[:8], ip()) for _ in range(args.pool))

    if args.reset:
        key = os.environ.get("ADMIN_KEY") or sys.exit("--reset needs ADMIN_KEY in the environment")
        httpx.post(args.base + "/admin/reset", headers={"X-Admin-Key": key}, timeout=30).raise_for_status()
    reports = plan(args.reports)
    numbers = list({r["identifier_value"] for r in reports})

    codes: dict[int, int] = {}
    post_ms: list[float] = []

    def send(b):
        t0 = time.perf_counter()
        code = client(args.base).post("/reports", json=b).status_code
        return code, (time.perf_counter() - t0) * 1000

    t0 = time.perf_counter()
    with cf.ThreadPoolExecutor(args.workers) as ex:
        for code, ms in ex.map(send, reports):
            codes[code] = codes.get(code, 0) + 1
            post_ms.append(ms)
    load_s = time.perf_counter() - t0
    print(f"loaded {len(reports)} reports on {len(numbers)} identifiers in {load_s:.1f} s "
          f"({len(reports) / load_s:.0f}/s), codes {codes}")
    print(f"POST /reports: median {statistics.median(post_ms):.0f} ms, p95 {pct(post_ms, 0.95):.0f} ms, "
          f"max {max(post_ms):.0f} ms")

    look_ms: list[float] = []
    stop = time.time() + args.seconds

    def look(_):
        out = []
        while time.time() < stop:
            v = random.choice(numbers) if random.random() < 0.8 else mobile()
            t = time.perf_counter()
            r = client(args.base).get("/lookup", params={"type": "phone", "value": v})
            out.append(((time.perf_counter() - t) * 1000, r.status_code))
        return out

    with cf.ThreadPoolExecutor(args.workers) as ex:
        for res in ex.map(look, range(args.workers)):
            look_ms += [ms for ms, code in res if code == 200]
    slow = sum(ms > 500 for ms in look_ms)
    print(f"GET /lookup over {args.seconds} s with {args.workers} parallel clients: {len(look_ms)} calls, "
          f"median {statistics.median(look_ms):.0f} ms, p95 {pct(look_ms, 0.95):.0f} ms, "
          f"p99 {pct(look_ms, 0.99):.0f} ms, max {max(look_ms):.0f} ms, over 500 ms: {slow}")


if __name__ == "__main__":
    main()
