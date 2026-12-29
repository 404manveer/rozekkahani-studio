"""Regression tests. Every confirmed production mistake lives here as a general rule, not as a one-story patch.
Run:  python -m pytest tests -q      (also run by the GitHub Action 'tests')"""
import json, os, sys, copy
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from director import plan as P, validate_plan as VP
FIX = os.path.join(ROOT, "tests", "fixtures")
def plan_of(name): return P.build(open(os.path.join(FIX, name), encoding="utf-8").read())
def msgs(plan): f, w = VP.check(plan); return [m for _, m in f]
def test_object_count_extraction():
    assert P.count_in("a single brown shoe standing alone", ["shoe"]) == 1 and P.count_in("two shoes", ["shoes", "shoe"]) == 2 and P.count_in("a shoe", ["shoe"]) is None
