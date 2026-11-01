"""World test as a pooled tester would run it: every genuine report comes from a fixed pool of people.

The brief's test tool "pretends to be hundreds of people". If it reuses a pool of
reporter ids, the same people turn up on several real numbers by chance. This checks
that crews (FR-T6b) don't fold such chance overlaps, by running each world twice:
crews off and crews on.

    python tests/sim/pooled.py --pools 100 200 500 --seeds 21 22 23 24 25
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "server"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import world  # noqa: E402
from trustmap import trust  # noqa: E402


def run(pool_size: int, seed: int, crews: bool) -> tuple[int, int, int, int]:
    saved = trust.CFG["lockstep"]["enabled"]
    trust.CFG["lockstep"]["enabled"] = crews
    try:
        rng = random.Random(seed)
        background, reals, fakes, spike_areas, _ = world.build(rng)
        people = [(f"r_{i:08x}", f"{rng.randint(1, 223)}.{rng.randint(0, 255)}.{rng.randint(0, 255)}")
                  for i in range(pool_size)]
        for r in background + [r for _, r in reals]:
            r["reporter_id"], r["ip_prefix"] = rng.choice(people)
        svc = world.load(background + [r for _, r in reals] + [r for _, r in fakes], False, random.Random(seed + 1))
        real_ids = {v for v, _ in reals}
        known = sum(svc.lookup("phone", v)["verdict"] == "KNOWN_SCAM" for v in real_ids)
        alerts = {(a["type"], a["pincode"]) for a in svc.alerts(None)["alerts"]}
        spikes = sum(("SPIKE", a) in alerts for a in spike_areas)
        tricks = sum(svc.lookup("phone", v)["verdict"] == "KNOWN_SCAM" for v in {v for v, _ in fakes})
        return known, len(real_ids), spikes, tricks
    finally:
        trust.CFG["lockstep"]["enabled"] = saved


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pools", type=int, nargs="+", default=[200])
    ap.add_argument("--seeds", type=int, nargs="+", default=[21, 22])
    args = ap.parse_args()
    lost = 0
    for pool in args.pools:
        for seed in args.seeds:
            off, on = run(pool, seed, False), run(pool, seed, True)
            lost += max(0, off[0] - on[0])
            print(f"pool {pool:>4} seed {seed}: real KNOWN off {off[0]}/{off[1]}, on {on[0]}/{on[1]}   "
                  f"spikes off {off[2]}/3, on {on[2]}/3   tricks KNOWN off {off[3]}, on {on[3]}")
    print(f"\nreal numbers lost to crews: {lost}")
    sys.exit(1 if lost else 0)


if __name__ == "__main__":
    main()
