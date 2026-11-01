"""The simulator's regression gate: fakes may not rise, reals may not fall, the brief tier gets no slack."""
import argparse
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("simulate", Path(__file__).parent / "sim" / "simulate.py")
sim = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sim)

ARGS = argparse.Namespace(n=300, seed=11, tol=1.0)


def base(**rows):
    return {"n": 300, "seed": 11, "rows": rows}


def row(known, leak=0.0, expect_known=False):
    return {"known": known, "leak": leak, "expect_known": expect_known}


def test_gate_passes_when_nothing_is_worse():
    rows = {"real/campaign/brief": row(99.3, expect_known=True), "fake/bombing/brief": row(0.0)}
    assert sim.gate(rows, base(**rows), ARGS) == []


def test_gate_fails_on_any_brief_tier_leak():
    worse = sim.gate({"fake/bombing/brief": row(0.0, leak=0.3)}, base(**{"fake/bombing/brief": row(0.0)}), ARGS)
    assert worse == ["fake/bombing/brief: leak 0.0% -> 0.3%"]


def test_gate_allows_slack_outside_the_brief_tier():
    old = {"fake/pool_reuse/smart": row(40.0), "real/template_notes/hard": row(61.0, expect_known=True)}
    ok = {"fake/pool_reuse/smart": row(40.9), "real/template_notes/hard": row(60.1, expect_known=True)}
    bad = {"fake/pool_reuse/smart": row(41.5), "real/template_notes/hard": row(59.5, expect_known=True)}
    assert sim.gate(ok, base(**old), ARGS) == []
    assert len(sim.gate(bad, base(**old), ARGS)) == 2


def test_gate_refuses_a_baseline_from_other_settings():
    with pytest.raises(SystemExit):
        sim.gate({}, {"n": 50, "seed": 11, "rows": {}}, ARGS)
