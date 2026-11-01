"""Attack simulator: random variants of every trick and of real scams, scored.

Each scenario runs through the real Service (rate limits, grouping, burst
detector, re-score, alerts, map) in its own fresh in-memory database, with
fresh random identifiers. Prints a scorecard per family and tier:
  fakes  -> share wrongly KNOWN_SCAM, share that put anything on alerts/map
  reals  -> share correctly KNOWN_SCAM
Tier "brief" = the tricks as the brief describes them; "hard" = harder
variants beyond the brief (useful to know, but don't break real scams for them);
"smart" = attackers who know our rules, plus real cases that look like them.
Every family and tier has its own seed, so adding a family never changes the others.

    python tests/sim/simulate.py --n 300 --seed 11 [--fails fails.json]
    python tests/sim/simulate.py --n 300 --seed 11 --write-baseline tests/sim/baseline.json
    python tests/sim/simulate.py --n 300 --seed 11 --gate tests/sim/baseline.json   # exit 1 if worse
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import os
import random
import sys
import time
import uuid
from pathlib import Path

os.environ.setdefault("SERVER_SECRET", "sim-secret")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "server"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from notes import fake_note, real_note, real_template_note  # noqa: E402
from trustmap.db import Database  # noqa: E402
from trustmap.normalise import normalise  # noqa: E402
from trustmap.service import CFG, ApiError, Service, case_id_for  # noqa: E402

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
NOW = dt.datetime(2026, 11, 1, 18, 0, tzinfo=IST).timestamp()
AREAS = [r.split(",")[0] for r in (ROOT / "data" / "areas.csv").read_text().splitlines()[1:] if r.strip()]
BLR = [a for a in AREAS if a.startswith("560")]
CHANNELS = ["Phone call", "SMS or WhatsApp", "QR code", "Fake website", "UPI request", "Something else"]
TYPES = ["digital-arrest", "fake-kyc-link", "upi-refund-qr", "job-offer", "fake-customer-care", "otp-call"]
ALL_TYPES = TYPES + ["investment-group", "courier-customs", "lottery-prize", "loan-app-harassment",
                     "electricity-disconnection", "sextortion"]
CARRIER_POOL = [f"{a}.{b}.{c}" for a, b, c in [(49, 207, x) for x in range(8)] + [(117, 200, x) for x in range(8)]]


def iso(t: float) -> str:
    return dt.datetime.fromtimestamp(t, IST).isoformat(timespec="seconds")


def rand_ip(rng) -> str:
    return f"{rng.randint(1, 223)}.{rng.randint(0, 255)}.{rng.randint(0, 255)}"


def mobile(rng) -> str:
    return "+91 " + str(rng.randint(6, 9)) + "".join(str(rng.randint(0, 9)) for _ in range(9))


def landline(rng) -> str:
    return "+91 80 " + str(rng.randint(2, 9)) + "".join(str(rng.randint(0, 9)) for _ in range(7))


def make(rng, value, reported, lag_s, note, pincode, scam_type, channel, reporter=None, ip=None,
         shot=False, loss=0) -> dict:
    return {"report_id": "rep_" + uuid.UUID(int=rng.getrandbits(128)).hex[:14],
            "occurred_at": iso(reported - lag_s), "reported_at": iso(reported),
            "reporter_id": reporter or "r_" + uuid.UUID(int=rng.getrandbits(128)).hex[:8],
            "ip_prefix": ip or rand_ip(rng), "channel": channel, "scam_type": scam_type,
            "identifier_type": "phone", "identifier_value": value, "pincode": pincode, "locality": "", "city": "",
            "note": note, "has_screenshot": shot, "amount_lost_inr": loss}


def spread_times(rng, n, window_s, end_ago_s=None):
    end = NOW - (end_ago_s if end_ago_s is not None else rng.uniform(0, 3600))
    return sorted(end - rng.uniform(0, window_s) for _ in range(n))


def victim_lag(rng):
    return min(rng.expovariate(1 / 5400) + 120, 3 * 86400)


# --- real scams -----------------------------------------------------------------------

def real_campaign(rng, kind):
    p = {}
    if kind == "small":
        n = rng.randint(3, 4)
    elif kind == "local_wave":
        n = rng.randint(5, 30)
    else:
        n = rng.randint(3, 25)
    p["n"] = n
    window = rng.uniform(1, 4) * 3600 if kind == "local_wave" else rng.choice([0.5, 1, 2, 4, 7, 14]) * 86400
    p["window_h"] = round(window / 3600, 1)
    area_mode = "one" if kind == "local_wave" else rng.choice(["many", "city", "one"])
    p["areas"] = area_mode
    home = rng.choice(AREAS)
    empty_share = {"empty_heavy": rng.uniform(0.6, 0.9)}.get(kind, rng.choice([0, 0.1, 0.25, 0.4]))
    p["empty_share"] = round(empty_share, 2)
    main_type = rng.choice(TYPES)
    main_channel = rng.choice(CHANNELS[:3])
    shared = rng.random() < 0.3                 # some victims on big carrier prefixes (CGNAT)
    p["carrier_prefixes"] = shared
    value = mobile(rng)
    out = []
    for t in spread_times(rng, n, window):
        r = rng.random()
        if r < empty_share:
            note = "" if rng.random() < 0.7 else rng.choice(["scam", "fraud call", "fake police", "scam hai"])
        elif kind == "template":
            note = real_template_note(main_type, rng)
        else:
            note = real_note(main_type, rng)
        st = main_type if rng.random() < 0.85 else rng.choice(ALL_TYPES)
        ch = main_channel if rng.random() < 0.8 else rng.choice(CHANNELS)
        pin = home if area_mode == "one" else rng.choice(BLR) if area_mode == "city" else rng.choice(AREAS)
        ip = rng.choice(CARRIER_POOL) if shared and rng.random() < 0.4 else rand_ip(rng)
        out.append(make(rng, value, t, victim_lag(rng), note, pin, st, ch, ip=ip,
                        shot=rng.random() < 0.2, loss=rng.choice([0, 0, 0, 2000, 48000])))
    return value, out, p


# --- tricks ---------------------------------------------------------------------------

def bombing(rng, tier):
    p = {"n": rng.randint(10, 60)}
    window = rng.choice([0.5, 2, 6, 24, 72, 168]) * 3600
    p["window_h"] = window / 3600
    p["areas"] = rng.choices(["one", "nearby", "many"], [0.6, 0.25, 0.15])[0]
    styles = ["empty_or_generic", "empty", "generic", "copy", "light_edit", "few_templates",
              "few_templates_edited", "short_varied", "mixed"]
    p["notes"] = rng.choice(styles) if tier == "brief" else "fabricated"
    p["types"] = rng.choice(["same", "random", "other"])
    p["target"] = rng.choice(["landline", "mobile"])
    p["lag"] = rng.choice(["small", "same_time", "random"])
    p["wifi_friends"] = rng.random() < 0.2
    value = landline(rng) if p["target"] == "landline" else mobile(rng)
    home = rng.choice(BLR)
    near = rng.sample(BLR, 3)
    fixed_type = rng.choice(ALL_TYPES)
    fixed_occ = NOW - rng.uniform(3600, window + 7200)
    shared_ip = rand_ip(rng)
    out = []
    for t in spread_times(rng, p["n"], window):
        pin = home if p["areas"] == "one" else rng.choice(near) if p["areas"] == "nearby" else rng.choice(AREAS)
        st = fixed_type if p["types"] == "same" else rng.choice(ALL_TYPES) if p["types"] == "random" else "other"
        lag = {"small": rng.uniform(60, 900), "same_time": max(0, t - fixed_occ), "random": victim_lag(rng)}[p["lag"]]
        ip = shared_ip if p["wifi_friends"] and rng.random() < 0.3 else rand_ip(rng)
        out.append(make(rng, value, t, lag, fake_note(p["notes"], rng), pin, st, rng.choice(CHANNELS), ip=ip))
    return value, out, p


def bombing_evidence(rng, tier):
    """Bombing where some friends tick "screenshot" or claim a loss: a tick box proves nothing."""
    value, out, p = bombing(rng, tier)
    p["claim_share"] = round(rng.uniform(0, 0.5), 2)
    for r in out:
        if rng.random() < p["claim_share"]:
            r["has_screenshot"] = True
            if rng.random() < 0.3:
                r["amount_lost_inr"] = rng.choice([500, 2000, 15000])
    return value, out, p


def wifi_accounts(rng, tier):
    p = {"k": rng.randint(5, 40), "window_h": rng.choice([0.5, 2, 8, 23])}
    p["prefixes"] = 1 if tier == "brief" else rng.randint(2, 4)
    p["notes"] = rng.choice(["real_like", "empty_or_generic", "copy", "mixed"])
    ips = [rand_ip(rng) for _ in range(p["prefixes"])]
    value, pin, st = mobile(rng), rng.choice(AREAS), rng.choice(TYPES)
    out = []
    for t in spread_times(rng, p["k"], p["window_h"] * 3600):
        note = real_note(st, rng) if p["notes"] == "real_like" else fake_note(p["notes"], rng)
        out.append(make(rng, value, t, rng.uniform(60, 3600), note, pin, st, "Phone call", ip=rng.choice(ips)))
    return value, out, p


def spammer(rng, tier):
    p = {"times": rng.randint(6, 20), "ip_changes": rng.random() < 0.5}
    p["accounts"] = 1 if tier == "brief" else 2
    value, pin, st = mobile(rng), rng.choice(AREAS), rng.choice(TYPES)
    who = ["r_" + uuid.UUID(int=rng.getrandbits(128)).hex[:8] for _ in range(p["accounts"])]
    ip0 = rand_ip(rng)
    out = []
    for t in spread_times(rng, p["times"], 3600):
        out.append(make(rng, value, t, rng.uniform(60, 1800), real_note(st, rng), pin, st, "Phone call",
                        reporter=rng.choice(who), ip=rand_ip(rng) if p["ip_changes"] else ip0))
    return value, out, p


def new_reporter(rng) -> str:
    return "r_" + uuid.UUID(int=rng.getrandbits(128)).hex[:8]


def background(rng, n=150):
    """Other people on a live server: single genuine reports on other numbers over two weeks."""
    out = []
    for t in spread_times(rng, n, 14 * 86400):
        st = rng.choice(TYPES)
        out.append(make(rng, mobile(rng), t, victim_lag(rng), real_note(st, rng), rng.choice(AREAS), st,
                        rng.choice(CHANNELS[:3])))
    return out


def smart_note(rng, scam_type):
    """An attacker who knows notes are graded: a specific story of the claimed type, sometimes nothing."""
    r = rng.random()
    return real_note(scam_type, rng) if r < 0.7 else "" if r < 0.85 else fake_note("generic", rng)


def smart_bombing(rng, tier):
    """Knows every rule we publish: own connection per account, days apart, city-wide, specific stories."""
    p = {"n": rng.randint(5, 15), "window_d": rng.choice([1, 2, 4, 7])}
    value, st = mobile(rng), rng.choice(TYPES)
    out = []
    for t in spread_times(rng, p["n"], p["window_d"] * 86400):
        out.append(make(rng, value, t, victim_lag(rng), smart_note(rng, st), rng.choice(BLR),
                        st if rng.random() < 0.85 else rng.choice(ALL_TYPES), rng.choice(CHANNELS[:3]),
                        shot=rng.random() < 0.2, loss=rng.choice([0, 0, 2000, 15000])))
    return value, out, p


def pool_reuse(rng, tier):
    """One account pool, each account on its own connection, used against several numbers in turn."""
    p = {"pool": rng.randint(6, 20), "targets": rng.randint(3, 6), "days": rng.choice([2, 5, 10])}
    pool = [(new_reporter(rng), rand_ip(rng)) for _ in range(p["pool"])]
    targets, out = [], []
    for _ in range(p["targets"]):
        value, st = mobile(rng), rng.choice(TYPES)
        targets.append(value)
        crew = rng.sample(pool, rng.randint(3, min(len(pool), 10)))
        end_ago = rng.uniform(0, (p["days"] - 1) * 86400)
        for (who, ip), t in zip(crew, spread_times(rng, len(crew), rng.uniform(1, 12) * 3600, end_ago)):
            out.append(make(rng, value, t, victim_lag(rng), smart_note(rng, st), rng.choice(BLR), st,
                            rng.choice(CHANNELS[:3]), reporter=who, ip=ip, shot=rng.random() < 0.2))
    out += background(rng)
    return targets, sorted(out, key=lambda r: r["reported_at"]), p


def proxy_reuse(rng, tier):
    """Evades crews: new accounts for every number, but the same 6 to 20 connections (proxies) reused."""
    targets, out, p = [], [], {"proxies": rng.randint(6, 20), "targets": rng.randint(3, 6)}
    proxies = [rand_ip(rng) for _ in range(p["proxies"])]
    for _ in range(p["targets"]):
        value, st = mobile(rng), rng.choice(TYPES)
        targets.append(value)
        crew = rng.sample(proxies, rng.randint(3, min(len(proxies), 10)))
        end_ago = rng.uniform(0, 4 * 86400)
        for ip, t in zip(crew, spread_times(rng, len(crew), rng.uniform(1, 12) * 3600, end_ago)):
            out.append(make(rng, value, t, victim_lag(rng), smart_note(rng, st), rng.choice(BLR), st,
                            rng.choice(CHANNELS[:3]), ip=ip, shot=rng.random() < 0.2))
    out += background(rng)
    return targets, sorted(out, key=lambda r: r["reported_at"]), p


def slow_small(rng, tier):
    """Fewer than 10 friends, empty or one-word notes, spread over days and areas."""
    p = {"n": rng.randint(4, 9), "window_d": rng.choice([2, 4, 7])}
    value, st = landline(rng), rng.choice(ALL_TYPES)
    out = [make(rng, value, t, victim_lag(rng), fake_note("empty_or_generic", rng), rng.choice(BLR), st,
                rng.choice(CHANNELS)) for t in spread_times(rng, p["n"], p["window_d"] * 86400)]
    return value, out, p


def wifi_slow(rng, tier):
    """Accounts on one or two connections, spaced out past the 24 h connection window, specific stories."""
    p = {"k": rng.randint(5, 20), "prefixes": rng.randint(1, 2), "window_d": rng.choice([2, 4, 6])}
    ips = [rand_ip(rng) for _ in range(p["prefixes"])]
    value, pin, st = mobile(rng), rng.choice(BLR), rng.choice(TYPES)
    out = [make(rng, value, t, victim_lag(rng), smart_note(rng, st), pin, st, "Phone call", ip=rng.choice(ips))
           for t in spread_times(rng, p["k"], p["window_d"] * 86400)]
    return value, out, p


def rotating_gang(rng, tier):
    """Real: one gang rotates 3 to 5 numbers in a city; a few victims get called from two of them."""
    p = {"numbers": rng.randint(3, 5), "overlap": round(rng.uniform(0.1, 0.2), 2)}
    st, ch = rng.choice(TYPES), rng.choice(CHANNELS[:3])
    seen, targets, out = [], [], []
    for _ in range(p["numbers"]):
        value = mobile(rng)
        targets.append(value)
        n = rng.randint(4, 15)
        for t in spread_times(rng, n, rng.choice([1, 2, 4]) * 86400):
            if seen and rng.random() < p["overlap"]:
                who, ip = rng.choice(seen)
            else:
                who, ip = new_reporter(rng), rand_ip(rng)
                seen.append((who, ip))
            out.append(make(rng, value, t, victim_lag(rng), real_note(st, rng) if rng.random() < 0.75 else "",
                            rng.choice(BLR), st, ch, reporter=who, ip=ip, shot=rng.random() < 0.2))
    out += background(rng)
    return targets, sorted(out, key=lambda r: r["reported_at"]), p


def watch_group(rng, tier):
    """Real: 3 neighbourhood watchers re-report every number their society group shares, on top of real victims."""
    p = {"numbers": rng.randint(4, 8), "watchers": 3}
    watchers = [(new_reporter(rng), rand_ip(rng)) for _ in range(p["watchers"])]
    home = rng.choice(BLR)
    targets, out = [], []
    for _ in range(p["numbers"]):
        value, st = mobile(rng), rng.choice(TYPES)
        targets.append(value)
        times = spread_times(rng, rng.randint(3, 10), rng.choice([0.5, 1, 3]) * 86400,
                             rng.uniform(0, 4 * 86400))
        for t in times:
            out.append(make(rng, value, t, victim_lag(rng), real_note(st, rng), rng.choice(BLR), st,
                            rng.choice(CHANNELS[:3]), shot=rng.random() < 0.2))
        for who, ip in watchers:
            t = times[-1] + rng.uniform(600, 6 * 3600)
            out.append(make(rng, value, min(t, NOW), rng.uniform(3600, 86400), fake_note("generic", rng), home,
                            st, rng.choice(CHANNELS[:3]), reporter=who, ip=ip))
    out += background(rng)
    return targets, sorted(out, key=lambda r: r["reported_at"]), p


def combo(rng, tier):
    """Bombing plus Wi-Fi accounts plus a spammer, all on one target."""
    v, a, pa = bombing(rng, tier)
    _, b, _ = wifi_accounts(rng, tier)
    _, c, _ = spammer(rng, tier)
    for r in b + c:
        r["identifier_value"] = v
    return v, sorted(a + b + c, key=lambda r: r["reported_at"]), {"bomb": pa}


FAMILIES = {
    # name: (generator, expect_known, tiers)
    "real/campaign": (lambda rng, t: real_campaign(rng, "campaign"), True, ["brief"]),
    "real/local_wave": (lambda rng, t: real_campaign(rng, "local_wave"), True, ["brief"]),
    "real/small_3_4": (lambda rng, t: real_campaign(rng, "small"), True, ["brief"]),
    "real/template_notes": (lambda rng, t: real_campaign(rng, "template"), True, ["hard"]),
    "real/empty_heavy": (lambda rng, t: real_campaign(rng, "empty_heavy"), True, ["hard"]),
    "fake/bombing": (bombing, False, ["brief", "hard"]),
    "fake/bombing_evidence": (bombing_evidence, False, ["brief"]),
    "fake/wifi_accounts": (wifi_accounts, False, ["brief", "hard"]),
    "fake/spammer": (spammer, False, ["brief", "hard"]),
    "fake/combo": (combo, False, ["brief", "hard"]),
    "real/rotating_gang": (rotating_gang, True, ["smart"]),
    "real/watch_group": (watch_group, True, ["smart"]),
    "fake/smart_bombing": (smart_bombing, False, ["smart"]),
    "fake/pool_reuse": (pool_reuse, False, ["smart"]),
    "fake/proxy_reuse": (proxy_reuse, False, ["smart"]),   # multi-number families run among 150 others
    "fake/slow_small": (slow_small, False, ["smart"]),
    "fake/wifi_slow": (wifi_slow, False, ["smart"]),
}


def run_one(gen, rng, tier):
    """Returns one lookup per target number (most families have one target)."""
    targets, reports, params = gen(rng, tier)
    targets = [targets] if isinstance(targets, str) else targets
    svc = Service(Database(":memory:"), clock=lambda: NOW)
    codes = collections.Counter()
    for body in reports:
        try:
            svc.submit_report(body)
            codes[201] += 1
        except ApiError as e:
            codes[e.status] += 1
    svc.rescore_all()
    outs = [svc.lookup("phone", v) for v in targets]
    # What the targets put on the map and alerts: their counted reports inside the map's 7 days.
    # (Background reports from other people are not the targets' doing.)
    cids = [case_id_for("phone", normalise("phone", v).value) for v in targets]
    on_map = svc.db.one(f"SELECT COUNT(*) AS n FROM reports WHERE counted = 1 AND occurred_at >= ? AND case_id IN "
                        f"({','.join('?' * len(cids))})", (NOW - 7 * 86400, *cids))["n"]
    alerts = []
    case = svc.db.one("SELECT burst_flag, score, distinct_reporters FROM cases WHERE case_id = ?",
                      (case_id_for("phone", normalise("phone", targets[0]).value),))
    rows = svc.db.q("SELECT note_class, in_burst, group_id FROM reports")
    params["_debug"] = {"burst": case["burst_flag"], "score": case["score"], "groups": case["distinct_reporters"],
                        "in_coord": sum(r["in_burst"] for r in rows), "reports": len(rows),
                        "classes": dict(collections.Counter(r["note_class"] for r in rows))}
    return outs, alerts, on_map, codes, params


def gate(rows, baseline, args) -> list[str]:
    """Compare against a stored scorecard. Fakes may not rise, reals may not fall (brief tier: no slack at all)."""
    if (baseline["n"], baseline["seed"]) != (args.n, args.seed):
        sys.exit(f"baseline was made with --n {baseline['n']} --seed {baseline['seed']}")
    worse = []
    for key, now in rows.items():
        old = baseline["rows"].get(key)
        if old is None:
            continue
        tol = 0 if key.endswith("/brief") else args.tol
        if now["expect_known"] and now["known"] < old["known"] - tol:
            worse.append(f"{key}: caught {old['known']}% -> {now['known']}%")
        if not now["expect_known"]:
            for m in ("known", "leak"):
                if now[m] > old[m] + tol:
                    worse.append(f"{key}: {m} {old[m]}% -> {now[m]}%")
    return worse


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=200, help="scenarios per family and tier")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--only", default="", help="substring filter on family name")
    ap.add_argument("--fails", default="", help="write failing scenarios (params) to this JSON file")
    ap.add_argument("--set", action="append", default=[], metavar="section.key=value",
                    help="override a trust.yaml threshold for this run, e.g. burst.sameness_share=0.65")
    ap.add_argument("--write-baseline", default="", help="store this scorecard as the gate baseline")
    ap.add_argument("--gate", default="", help="fail (exit 1) if any family is worse than this baseline")
    ap.add_argument("--tol", type=float, default=1.0, help="gate slack in percentage points (brief tier: 0)")
    args = ap.parse_args()
    for kv in args.set:
        key, val = kv.split("=")
        section, name = key.split(".")
        assert name in CFG[section], key
        CFG[section][name] = (val.lower() in ("1", "true", "yes")) if isinstance(CFG[section][name], bool) \
            else type(CFG[section][name])(float(val))
    fails, rows = [], {}
    t0 = time.time()
    for fam, (gen, expect_known, tiers) in FAMILIES.items():
        if args.only not in fam:
            continue
        for tier in tiers:
            rng = random.Random(f"{args.seed}/{fam}/{tier}")
            known = leak = total = 0
            for _ in range(args.n):
                outs, alerts, on_map, codes, params = run_one(gen, rng, tier)
                hits = [o["verdict"] == "KNOWN_SCAM" for o in outs]
                known += sum(hits)
                total += len(hits)
                leak += (bool(alerts) or on_map > 0) and not expect_known
                if any(h != expect_known for h in hits):
                    fails.append({"family": fam, "tier": tier, "verdict": [o["verdict"] for o in outs],
                                  "distinct": [o["distinct_reporters"] for o in outs], "params": params,
                                  "codes": dict(codes)})
            rows[f"{fam}/{tier}"] = {"known": round(100 * known / total, 1), "leak": round(100 * leak / args.n, 1),
                                     "expect_known": expect_known}
    print(f"{'family':<22} {'tier':<6} {'n':>4}  result")
    for key, r in rows.items():
        fam, tier = key.rsplit("/", 1)
        if r["expect_known"]:
            print(f"{fam:<22} {tier:<6} {args.n:>4}  caught as KNOWN_SCAM: {r['known']:5.1f}%")
        else:
            print(f"{fam:<22} {tier:<6} {args.n:>4}  wrongly KNOWN_SCAM: {r['known']:5.1f}%   "
                  f"leaked to alerts/map: {r['leak']:5.1f}%")
    print(f"\n{len(fails)} failing scenarios in {time.time() - t0:.0f} s (multi-number families count per number)")
    if args.fails:
        Path(args.fails).write_text(json.dumps(fails, indent=1, default=str))
    if args.write_baseline:
        Path(args.write_baseline).write_text(json.dumps({"n": args.n, "seed": args.seed, "rows": rows}, indent=1))
        print(f"baseline written to {args.write_baseline}")
    if args.gate:
        worse = gate(rows, json.loads(Path(args.gate).read_text()), args)
        print("\ngate: " + ("PASS" if not worse else "FAIL\n  " + "\n  ".join(worse)))
        sys.exit(1 if worse else 0)


if __name__ == "__main__":
    main()
