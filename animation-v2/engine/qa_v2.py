"""QA gate for Animation V2 renders. Looks at the REAL rendered video, not at the code that made it.
usage: python3 qa_v2.py <video.mp4> <picture.png> <char_mask.png> [regions.json|-] [blender_pass_dir|-] [camera_only_baseline.mp4]
prints a PASS / FAIL / UNVERIFIED line per check, writes <video>.qa.json, exit code 0 = PASS, 1 = FAIL, 2 = UNVERIFIED (ask the human).
Rule: V2 never publishes by itself. FAIL or UNVERIFIED -> a human looks."""
import sys, os, json, subprocess
import cv2, numpy as np

video, pic, maskp = sys.argv[1:4]
reg = json.load(open(sys.argv[4])) if len(sys.argv) > 4 and sys.argv[4] != "-" else None
bl = sys.argv[5] if len(sys.argv) > 5 and sys.argv[5] != "-" else None
base_v = sys.argv[6] if len(sys.argv) > 6 else None                       # same picture rendered with NOFX=1 (camera only): the fair thing to compare light against
res = []                                                                  # (name, status, detail)
def add(name, status, detail): res.append((name, status, detail)); print(f"{status:10s} {name}: {detail}", flush=True)

# ---- 1. file facts
try:
    pr = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate,nb_frames,duration", "-of", "json", video]))["streams"][0]
    num, den = map(int, pr["r_frame_rate"].split("/")); fps = num / den; w, h = int(pr["width"]), int(pr["height"]); dur = float(pr["duration"])
    add("video file", "PASS" if (w, h) == (1080, 1920) and 29 <= fps <= 31 and dur > 1 else "FAIL", f"{w}x{h} @ {fps:.1f} fps, {dur:.1f} s")
except Exception as e:
    add("video file", "FAIL", f"cannot read video: {e}"); json.dump(res, open(video + ".qa.json", "w")); sys.exit(1)

im0 = cv2.imread(pic); H0, W0 = im0.shape[:2]
ch = cv2.imread(maskp, 0) > 128

# ---- 2. read the video once, small, every 2nd frame (memory: never keep full frames)
SW, SH = 270, 480
cap = cv2.VideoCapture(video); frames = []; stats = []; i = 0
while True:
    ok, f = cap.read()
    if not ok: break
    if i % 2 == 0:
        s = cv2.resize(f, (SW, SH), interpolation=cv2.INTER_AREA); frames.append(s)
        stats.append((float(f.mean()), int(f.max()), float(np.isnan(f.astype(np.float32)[::16, ::16]).any())))
    i += 1
cap.release(); n = len(frames); F = np.array(frames, np.uint8)
add("frame count", "PASS" if i >= 30 else "FAIL", f"{i} frames read")

# ---- 3. broken / black / NaN-looking frames
bad = [k for k, (mn, mx, nn) in enumerate(stats) if mx < 40 or mn < 25 or nn > 0]
add("no black or broken frames", "PASS" if not bad else "FAIL", "none" if not bad else f"{len(bad)} bad sampled frames, first at sample {bad[0]}")

# ---- 4. the picture is still the picture: first frame vs original (character region, same size as picture, camera starts neutral)
orig = cv2.resize(im0, (SW, SH), interpolation=cv2.INTER_AREA).astype(np.float32); chs = cv2.resize(ch.astype(np.uint8), (SW, SH), interpolation=cv2.INTER_NEAREST) > 0
d0 = np.abs(F[0].astype(np.float32) - orig).mean(2); core = cv2.erode(chs.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
dv = float(d0[core].mean()) if core.any() else -1
add("character unchanged at start", "PASS" if 0 <= dv < 10 else "FAIL", f"mean colour change inside the character = {dv:.1f} (limit 10)")

# ---- 5. fringe: thin bright/pink halo around the character edge compared to the same ring in the original
ring = (cv2.dilate(chs.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0) & ~core
b0 = F[0].astype(np.float32); sat = lambda a: (a.max(2) - a.min(2))
fr = float(np.abs(b0[ring].mean() - orig[ring].mean())) if ring.any() else -1
add("no halo around the character", "PASS" if 0 <= fr < 12 else "FAIL", f"edge-ring brightness differs from the original by {fr:.1f} (limit 12)")

# ---- 5b. no washed-out areas: light must not bleach parts of the picture. Compared with the camera-only render when given (fair: same camera), else with the original.
def small_frames(path, count_idx):
    c_ = cv2.VideoCapture(path); out_ = {}; k_ = 0
    while True:
        ok_, f_ = c_.read()
        if not ok_: break
        if k_ in count_idx: out_[k_] = cv2.resize(f_, (SW // 8, SH // 8), interpolation=cv2.INTER_AREA)
        k_ += 1
    return out_
idx = [2 * (n // 4), 2 * (n // 2), 2 * (3 * n // 4)]                           # video frame numbers of F[n//4], F[n//2], F[3n//4]
ref_small = small_frames(base_v, idx) if base_v else {k: cv2.resize(orig.astype(np.uint8), (SW // 8, SH // 8), interpolation=cv2.INTER_AREA) for k in idx}
cur_small = {k: cv2.resize(F[k // 2], (SW // 8, SH // 8), interpolation=cv2.INTER_AREA) for k in idx}
lum = lambda x: cv2.cvtColor(x, cv2.COLOR_BGR2GRAY).astype(np.float32); worst_gain = 0.0; mean_gain = 0.0
for k in idx:
    if k in ref_small:
        g_ = lum(cur_small[k]) - lum(ref_small[k]); worst_gain = max(worst_gain, float(np.percentile(g_, 99))); mean_gain = max(mean_gain, float(g_.mean()))
lim = 60 if base_v else 65
add("no washed-out areas", "PASS" if worst_gain < lim and mean_gain < 6 else "FAIL", f"vs {'camera-only render' if base_v else 'the original'}: brightest 1% of blocks +{worst_gain:.0f} grey levels (limit {lim}), whole-picture average +{mean_gain:.1f} (limit 6) - provisional limits")

# ---- 6. still things stay still: brightness of plain wall patches must not drift or sweep
cl = np.zeros((SH, SW), bool)
if reg:
    for c in reg["cloths"].values():
        t = np.zeros((SH, SW), np.uint8); cv2.fillPoly(t, [(np.array(c["poly"], np.float32) * [SW / W0, SH / H0]).astype(np.int32)], 1); cl |= cv2.dilate(t, np.ones((15, 15), np.uint8)) > 0
gray = cv2.cvtColor(F[0], cv2.COLOR_BGR2GRAY).astype(np.float32); gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0); gy_ = cv2.Sobel(gray, cv2.CV_32F, 0, 1); grad = cv2.GaussianBlur(np.hypot(gx, gy_), (0, 0), 3)
free = ~cl & ~(cv2.dilate(chs.astype(np.uint8), np.ones((21, 21), np.uint8)) > 0) & (grad < np.percentile(grad, 35))
free[:, :4] = free[:, -4:] = False; free[:4] = free[-4:] = False
nl, lab_ = cv2.connectedComponents(free.astype(np.uint8)); drifts = []
sizes = [(lab_ == k).sum() for k in range(1, nl)]
for k in np.argsort(sizes)[::-1][:6]:
    m = lab_ == (k + 1)
    if m.sum() < 400: continue
    ys, xs = np.where(m); cy, cx = int(ys.mean()), int(xs.mean()); box = (slice(max(0, cy - 8), cy + 8), slice(max(0, cx - 8), cx + 8))
    # camera moves slowly, so measure change of the patch average between neighbouring seconds, not absolute
    v = np.array([F[t][box].mean() for t in range(n)]); step = max(1, int(fps / 2 / 2)); dd = np.abs(v[step:] - v[:-step])
    drifts.append((float(np.percentile(dd, 95)), cx, cy))
if drifts:
    worst = max(drifts)[0]
    add("still wall light is steady", "PASS" if worst < 7.0 else "FAIL", f"{len(drifts)} plain wall patches, worst half-second brightness jump (95th pct) = {worst:.1f} grey levels (limit 7)")
else:
    add("still wall light is steady", "UNVERIFIED", "no plain wall patch large enough to measure")

# ---- 7. moving things move: each cloth must change more than the plain wall does
if reg:
    def cl_other(me):
        o = np.zeros((SH, SW), bool)
        for k2, c2 in reg["cloths"].items():
            if k2 != me:
                t2 = np.zeros((SH, SW), np.uint8); cv2.fillPoly(t2, [(np.array(c2["poly"], np.float32) * [SW / W0, SH / H0]).astype(np.int32)], 1); o |= cv2.dilate(t2, np.ones((9, 9), np.uint8)) > 0
        return o
    def stepchg(mask): return np.mean([np.abs(F[t + 1].astype(np.float32) - F[t].astype(np.float32)).mean(2)[mask].mean() for t in range(0, n - 1, 3)])
    chd = cv2.dilate(chs.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0; ratios = []
    for name, c in reg["cloths"].items():
        t_ = np.zeros((SH, SW), np.uint8); cv2.fillPoly(t_, [(np.array(c["poly"], np.float32) * [SW / W0, SH / H0]).astype(np.int32)], 1)
        inner = cv2.erode(t_, np.ones((3, 3), np.uint8)) > 0
        ringm = (cv2.dilate(t_, np.ones((25, 25), np.uint8)) > 0) & ~(cv2.dilate(t_, np.ones((9, 9), np.uint8)) > 0) & ~chd & ~cl_other(name)
        if inner.sum() < 15 or ringm.sum() < 40: add(f"cloth {name} moves", "UNVERIFIED", f"cloth or its surroundings too small to measure ({int(inner.sum())} / {int(ringm.sum())} px)"); continue
        mv, rg = stepchg(inner), stepchg(ringm)                    # the camera moves cloth and its surroundings equally; only real cloth motion beats the surroundings
        ratios.append((mv + 0.02) / (rg + 0.02))
        add(f"cloth {name} moves", "PASS" if ratios[-1] > 1.5 else "FAIL", f"change per sampled step {mv:.2f} vs surroundings {rg:.2f} = {ratios[-1]:.1f}x (frozen if < 1.5x)")
    if ratios: add("cloth motion overall", "PASS" if float(np.median(ratios)) > 3.0 else "FAIL", f"median over {len(ratios)} cloths = {np.median(ratios):.1f}x the surroundings (camera drift alone gives about 1-3x; needs > 3x)")
else:
    add("cloth motion", "UNVERIFIED", "no regions file given")

# ---- 8. automatic regions found what they should
if reg:
    if reg.get("no_window"): add("window found", "UNVERIFIED", "no window box and the colour guess found none: light shafts are OFF, scene still renders")
    else: add("window found", "PASS", f"{len(reg['window'])} outline points, light from {reg['sun_xy']}")
    add("cloths found", "PASS" if reg["cloths"] else "UNVERIFIED", f"{len(reg['cloths'])} cloth masks: {', '.join(reg['cloths'])}" if reg["cloths"] else "no cloth found: only camera and breathing motion")
    add("region source", "UNVERIFIED" if str(reg.get("source", "")).startswith("automatic") and not reg.get("boxes_from_vision") else "PASS",
        f"{reg.get('source')} ; boxes from vision model: {bool(reg.get('boxes_from_vision'))} (a human must glance at regions overlay once)")

# ---- 9. Blender light passes not blown out / empty
if bl and os.path.isdir(bl):
    fs = sorted(x for x in os.listdir(bl) if x.startswith("surf_")); vs = sorted(x for x in os.listdir(bl) if x.startswith("vol_"))
    if fs and vs:
        sm = np.mean([cv2.imread(os.path.join(bl, x), 0).mean() / 255 for x in fs]); vp = np.mean([np.percentile(cv2.imread(os.path.join(bl, x), 0), 99) / 255 for x in vs])
        add("Blender surface pass exposure", "PASS" if 0.15 < sm < 0.75 else "FAIL", f"mean {sm:.2f} (0.15-0.75 ok)")
        add("Blender fog pass has shafts", "PASS" if 0.05 < vp < 0.98 else "UNVERIFIED", f"99th percentile {vp:.2f}")
    else: add("Blender passes", "FAIL", "pass folder has no frames")

# ---- verdict
worst = "FAIL" if any(s == "FAIL" for _, s, _ in res) else ("UNVERIFIED" if any(s == "UNVERIFIED" for _, s, _ in res) else "PASS")
print("OVERALL:", worst); json.dump(dict(overall=worst, checks=[dict(name=a, status=b, detail=c) for a, b, c in res]), open(video + ".qa.json", "w"), indent=1)
sys.exit({"PASS": 0, "FAIL": 1, "UNVERIFIED": 2}[worst])
