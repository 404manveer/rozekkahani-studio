"""2026-12-25, job #30: Gemini was busy; a person found by Gemini (no MediaPipe face) crashed the engine and Gate 2 waited 31 minutes."""
import ast, os, sys, types, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
def _make_rig():
    src = open(os.path.join(ROOT, "engine_patch", "autorig.py"), encoding="utf-8").read(); t = ast.parse(src); import math
    ns = {"np": np, "math": math}; exec(compile(ast.Module([n for n in t.body if isinstance(n, ast.FunctionDef) and n.name in ("make_rig", "_centroid")], []), "rig", "exec"), ns); return ns["make_rig"]
def _mask(): m = np.zeros((400, 300), np.uint8); m[60:360, 90:210] = 255; return m
def test_person_found_by_gemini_does_not_crash():
    g = dict(head_box=(110, 60, 190, 150), neck=(150, 155), eyes=[(135, 105), (165, 105)], eye_size=12, tail_base=None, tail_tip=None)
    r = _make_rig()(dict(kind="human", src="gemini", mask=_mask(), g=g), [], 300, 400, "c0", np.random.default_rng(0))
    assert r["kind"] == "human" and len(r["blink"]) == 2 and "head" in r
def test_one_bad_picture_does_not_kill_the_video():
    s = open(os.path.join(ROOT, "engine_patch", "make.py"), encoding="utf-8").read(); i = s.index("autorig.analyze("); assert "try:" in s[i-40:i] and "except Exception" in s[i:i+400]
def test_picture_check_has_a_total_time_limit(monkeypatch):
    import importlib; from director import validate_images as V; V = importlib.reload(V)
    monkeypatch.setattr(V, "SPENT", [V.TOTAL_S + 1]); monkeypatch.setattr(V, "_ask", lambda *a: (_ for _ in ()).throw(AssertionError("must not call Gemini")))
    assert V.ask("x.jpg", "q")[0] is None and V.TOTAL_S <= 600
