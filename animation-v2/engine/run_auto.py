"""Animation V2 automatic run for ONE picture (experiment; never publishes anything).
usage: python3 run_auto.py <picture.png> <char_mask.png> <boxes.json> <seconds> <outdir>
boxes.json = {"characters":[[x0,y0,x1,y1],..], "cloths":{name:[x0,y0,x1,y1]}, "window":[x0,y0,x1,y1]|null, "from_vision": bool}  (from find_boxes.py, or hand-written for tests)
steps: SAM regions -> Blender key-frame light (2 frames) -> camera-only baseline -> render -> QA gate; if the QA says FAIL, retry at lower light strength (4 levels).
exit code: 0 PASS, 2 UNVERIFIED (human must look), 1 FAIL at every level (human must look; nothing is published)."""
import sys, os, json, subprocess, shutil
import cv2, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); BL = os.path.join(HERE, "..", "blender")
pic, maskp, boxp, sec, outd = sys.argv[1:6]; os.makedirs(outd, exist_ok=True)
bx = json.load(open(boxp)); ch = cv2.imread(maskp, 0) > 128
sys.path.insert(0, HERE)
from auto_regions import build_regions
cloth_boxes = {k: tuple(v) for k, v in bx.get("cloths", {}).items()}
rj = os.path.join(outd, "regions.json"); cmask = os.path.join(outd, "char_mask.png")
reg = build_regions(pic, ch, cloth_boxes, tuple(bx["window"]) if bx.get("window") else None, rj, os.path.join(outd, "overlay"), char_boxes=[tuple(b) for b in bx.get("characters", [])] or None, char_mask_out=cmask)
if not bx.get("characters"): shutil.copy(maskp, cmask)
d = json.load(open(rj)); d["boxes_from_vision"] = bool(bx.get("from_vision")); json.dump(d, open(rj, "w"), indent=1)
env = dict(os.environ, REGIONS_JSON=os.path.abspath(rj))
def run(cmd, **e):
    r = subprocess.run(cmd, env=dict(env, **e), capture_output=True, text=True)
    if r.returncode not in (0,): print(r.stdout[-1500:], r.stderr[-1500:]); 
    return r
assets, passes = os.path.join(outd, "assets"), os.path.join(outd, "passes")
for p in (assets, passes): shutil.rmtree(p, ignore_errors=True)
print("1/4 assets", flush=True); run([sys.executable, os.path.join(BL, "export_assets.py"), pic, cmask, assets])
print("2/4 blender light (2 key frames)", flush=True); run([sys.executable, os.path.join(BL, "light_pass.py"), assets, passes, sec, "10"], KEYS="2")
print("3/4 camera-only baseline", flush=True); base = os.path.join(outd, "baseline.mp4"); run([sys.executable, os.path.join(HERE, "render_step1.py"), pic, cmask, base, sec], NOFX="1")
LEVELS = [(0.45, 0.55, 1.0), (0.20, 0.25, 0.4), (0.08, 0.08, 0.15), (0.03, 0.03, 0.04)]; verdict = None
for li, (k, v, e) in enumerate(LEVELS):
    out = os.path.join(outd, f"render_L{li + 1}.mp4"); print(f"4/4 render + QA, light strength level {li + 1} (K={k} V={v} glow={e})", flush=True)
    run([sys.executable, os.path.join(HERE, "render_step1.py"), pic, cmask, out, sec], BL_DIR=passes, BL_K=str(k), BL_V=str(v), EM_SCALE=str(e), AUTO_EXPO="1")
    q = subprocess.run([sys.executable, os.path.join(HERE, "qa_v2.py"), out, pic, cmask, rj, passes, base], capture_output=True, text=True); print(q.stdout)
    verdict = ("PASS", "FAIL", "UNVERIFIED")[[0, 1, 2].index(q.returncode)] if q.returncode in (0, 1, 2) else "FAIL"
    if verdict != "FAIL": shutil.copy(out, os.path.join(outd, "RESULT_needs_owner_review.mp4")); break
json.dump(dict(verdict=verdict, level=li + 1, strengths=LEVELS[li], regions=reg.get("source"), note="V2 never publishes. The owner reviews every render."), open(os.path.join(outd, "report.json"), "w"), indent=1)
print("FINAL:", verdict, "at level", li + 1); sys.exit({"PASS": 0, "FAIL": 1, "UNVERIFIED": 2}[verdict])
