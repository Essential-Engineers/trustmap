"""World test: everything in ONE server at once, like judging day.

Builds 30 days of normal background reports in every area, real campaigns,
spike and new-type areas, and all the tricks; loads them into one database
(optionally in shuffled order), runs the background re-score, then checks:
  - real campaigns are KNOWN_SCAM, trick targets are not;
  - each spike area gets SPIKE, each new-type area gets NEW_TYPE;
  - tricks set off no alert and add nothing to the map: the world is loaded a
    second time without the tricks and the alerts/map are compared.

    python tests/sim/world.py --seed 1 [--shuffle]
"""
from __future__ import annotations

import argparse
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from simulate import (AREAS, NOW, TYPES, ApiError, Database, Service, bombing, make,  # noqa: E402
                      mobile, rand_ip, real_campaign, real_note, spammer, wifi_accounts)

DAY = 86400
FAMILY: dict[str, str] = {}


def build(rng: random.Random):
    areas = AREAS[:]
    rng.shuffle(areas)
    spike_areas, newtype_areas, rest = areas[:3], areas[3:5], areas[5:]
    usual = {a: rng.sample(TYPES, 3) for a in AREAS}
    background, reals, fakes = [], [], []

    # 30 days of steady background: single genuine reports on fresh numbers
    for a in AREAS:
        rate = rng.uniform(0.2, 0.8) if a in spike_areas else rng.uniform(0.3, 2.0)
        t = NOW - 31 * DAY
        while True:
            t += rng.expovariate(rate / DAY)
            if t > NOW - 3600:
                break
            st = rng.choice(usual[a])
            background.append(make(rng, mobile(rng), t, rng.uniform(300, 7200), real_note(st, rng), a, st,
                                   "Phone call"))

    # spike areas: a real local wave in the last 20 hours
    for a in spike_areas:
        for k in range(rng.randint(1, 3)):
            v = mobile(rng)
            st = rng.choice(usual[a])
            victims = rng.randint(6, 10) if k == 0 else rng.randint(3, 8)   # the brief's SPIKE needs 5+
            for t in sorted(NOW - rng.uniform(600, 20 * 3600) for _ in range(victims)):
                reals.append((v, make(rng, v, t, rng.uniform(300, 3600), real_note(st, rng), a, st, "Phone call")))

    # new-type areas: two genuine reports today of a type never seen there
    for a in newtype_areas:
        st = rng.choice([x for x in TYPES if x not in usual[a]])
        for _ in range(2):
            background.append(make(rng, mobile(rng), NOW - rng.uniform(600, 20 * 3600), 600, real_note(st, rng),
                                   a, st, "Phone call"))

    # real campaigns anywhere outside the spike/new-type areas
    for _ in range(25):
        v, reps, _ = real_campaign(rng, rng.choice(["campaign", "local_wave", "small"]))
        for r in reps:
            if r["pincode"] in spike_areas + newtype_areas:
                r["pincode"] = rng.choice(rest)
            reals.append((v, r))

    # tricks: 10 of each, some reporters shared across tricks (the same friends)
    friends = ["r_friend_" + str(i) for i in range(30)]
    for gen, n in [(bombing, 10), (wifi_accounts, 10), (spammer, 10)]:
        for _ in range(n):
            v, reps, _ = gen(rng, "brief")
            for r in reps:
                if r["pincode"] in spike_areas + newtype_areas:
                    r["pincode"] = rng.choice(rest)
                if gen is bombing and rng.random() < 0.3:
                    r["reporter_id"] = rng.choice(friends)
                fakes.append((v, r))
            FAMILY[v] = gen.__name__
    return background, reals, fakes, spike_areas, newtype_areas


def load(reports: list[dict], shuffle: bool, rng: random.Random) -> Service:
    svc = Service(Database(":memory:"), clock=lambda: NOW)
    order = reports[:] if not shuffle else rng.sample(reports, len(reports))
    if not shuffle:
        order.sort(key=lambda r: r["reported_at"])
    for body in order:
        try:
            svc.submit_report(body)
        except ApiError:
            pass
    svc.rescore_all()
    svc.rescore_all()
    return svc


def snapshot(svc: Service):
    alerts = {(a["type"], a["pincode"], a.get("scam_type")) for a in svc.alerts(None)["alerts"]}
    on_map = {c["pincode"]: c["count"] for c in svc.map(None, None, None)["clusters"]}
    return alerts, on_map


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--shuffle", action="store_true", help="load reports in random order")
    ap.add_argument("-v", action="store_true", help="show details of tricks that became KNOWN_SCAM")
    args = ap.parse_args()
    rng = random.Random(args.seed)
    background, reals, fakes, spike_areas, newtype_areas = build(rng)
    everything = background + [r for _, r in reals] + [r for _, r in fakes]
    t0 = time.time()
    svc = load(everything, args.shuffle, random.Random(args.seed + 1))
    load_s = time.time() - t0
    clean = load(background + [r for _, r in reals], args.shuffle, random.Random(args.seed + 1))

    real_ids = {v for v, _ in reals}
    fake_ids = {v for v, _ in fakes}
    real_known = sum(svc.lookup("phone", v)["verdict"] == "KNOWN_SCAM" for v in real_ids)
    fake_known = [v for v in fake_ids if svc.lookup("phone", v)["verdict"] == "KNOWN_SCAM"]
    alerts, on_map = snapshot(svc)
    alerts0, on_map0 = snapshot(clean)
    spikes = sum(("SPIKE", a, None) in alerts for a in spike_areas)
    newtypes = sum(any(t == "NEW_TYPE" and p == a for t, p, _ in alerts) for a in newtype_areas)
    trick_alerts = alerts - alerts0
    map_extra = {p: on_map.get(p, 0) - on_map0.get(p, 0) for p in on_map if on_map.get(p, 0) != on_map0.get(p, 0)}

    print(f"loaded {len(everything)} reports ({len(background)} background, {len(reals)} real, {len(fakes)} fake) "
          f"in {load_s:.1f} s, order: {'shuffled' if args.shuffle else 'by time'}")
    print(f"real identifiers KNOWN_SCAM:   {real_known}/{len(real_ids)}")
    print(f"trick targets KNOWN_SCAM:      {len(fake_known)}/{len(fake_ids)}")
    print(f"spike areas with SPIKE:        {spikes}/{len(spike_areas)}")
    print(f"new-type areas with NEW_TYPE:  {newtypes}/{len(newtype_areas)}")
    print(f"alerts caused by tricks:       {len(trick_alerts)} {sorted(trick_alerts) if trick_alerts else ''}")
    print(f"map counts changed by tricks:  {map_extra or 'none'}")
    if "-v" in sys.argv:
        from simulate import case_id_for, normalise
        for v in fake_known:
            c = svc.db.one("SELECT burst_flag, score, distinct_reporters, report_count FROM cases WHERE case_id = ?",
                           (case_id_for("phone", normalise("phone", v).value),))
            print("   known trick:", FAMILY[v], dict(c))


if __name__ == "__main__":
    main()
