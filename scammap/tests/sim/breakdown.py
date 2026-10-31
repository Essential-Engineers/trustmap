"""Break simulator failures down by scenario parameter.

    python tests/sim/breakdown.py fails.json [family-substring]
"""
import collections
import json
import sys

fails = json.load(open(sys.argv[1]))
only = sys.argv[2] if len(sys.argv) > 2 else ""
by_fam = collections.defaultdict(list)
for f in fails:
    if only in f["family"]:
        by_fam[(f["family"], f["tier"])].append(f)
for (fam, tier), fs in by_fam.items():
    print(f"\n== {fam} [{tier}]: {len(fs)} failures, verdicts {dict(collections.Counter(str(f['verdict']) for f in fs))}")
    params = fs[0]["params"].get("bomb", fs[0]["params"])
    for key in [k for k in params if k != "_debug"]:
        c = collections.Counter(str(f["params"].get("bomb", f["params"]).get(key)) for f in fs)
        print(f"  {key:<16} " + ", ".join(f"{k}: {v}" for k, v in c.most_common(8)))
    if "-v" in sys.argv:
        for f in fs[:8]:
            print("   ", f["params"].get("_debug"))
