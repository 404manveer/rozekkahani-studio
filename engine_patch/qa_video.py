#!/usr/bin/env python3
"""Roz Ek Kahani: check the REAL rendered video (not the settings).  Every result is PASS, FAIL or UNVERIFIED.
    python qa_video.py out/final.mp4 out/final.mp4.report.json out/work --outdir out/qa
Writes: qa_report.json, qa_report.md, sheet_N.jpg (3 frames per shot: start / middle / end), closing_card.jpg.
Needs: ffmpeg, opencv, numpy.  Nothing here changes the video."""
import json, os, subprocess, sys, glob, hashlib
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__))
PASS, FAIL, UNV = "PASS", "FAIL", "UNVERIFIED"
R = []                      # results: dict(check, status, shot, t, detail, critical)
def add(check, status, detail, shot=None, t=None, critical=True): R.append(dict(check=check, status=status, shot=shot, t=t, detail=detail, critical=critical))
def frame(mp4, t, size=None):
    cmd = ["ffmpeg", "-loglevel", "error", "-ss", f"{max(t, 0):.3f}", "-i", mp4, "-frames:v", "1"]
    if size: cmd += ["-vf", f"scale={size[0]}:{size[1]}"]
    raw = subprocess.run(cmd + ["-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True).stdout
    w, h = size or (1080, 1920)
    return np.frombuffer(raw, np.uint8).reshape(h, w, 3).copy() if len(raw) == w * h * 3 else None
def gray_clip(mp4, t0, dur, fps, w, h):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{t0:.3f}", "-t", f"{dur:.3f}", "-i", mp4, "-vf", f"fps={fps},scale={w}:{h}",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    n = len(raw) // (w * h); return np.frombuffer(raw[:n * w * h], np.uint8).reshape(n, h, w) if n else None
def probe(mp4):
    j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height,r_frame_rate,avg_frame_rate", "-of", "json", mp4],
                                  capture_output=True, text=True).stdout)
    v = [s for s in j["streams"] if s["codec_type"] == "video"][0]; a = [s for s in j["streams"] if s["codec_type"] == "audio"]
    num, den = v["avg_frame_rate"].split("/"); return float(j["format"]["duration"]), v["width"], v["height"], float(num) / max(float(den), 1), bool(a)
def key_at(keys, t):
    if t <= keys[0]["t"]: return keys[0]
    for a, b in zip(keys, keys[1:]):
        if t <= b["t"]:
            u = (t - a["t"]) / max(b["t"] - a["t"], 1e-6); u = 0.5 - 0.5 * np.cos(np.pi * u)
            return {k: a[k] + (b[k] - a[k]) * u for k in ("fx", "fy", "S")}
    return keys[-1]
def to_frame(k, x, y, scale):      # picture pixel -> frame pixel (at `scale` of 1080x1920); ignores the small 3-D tilt
    return ((540 + (x - k["fx"]) * k["S"]) * scale, (960 + (y - k["fy"]) * k["S"]) * scale)
def load_rigs(work, shot):
    img = os.path.basename(shot["image"])
    for p in glob.glob(os.path.join(work, "shots", "*", "rigs.json")):
        m = json.load(open(p))
        if os.path.basename(m["image"]) == img or hashlib.sha256(open(m["image"], "rb").read()).hexdigest()[:16] == os.path.basename(os.path.dirname(p)):
            if os.path.basename(m["image"]) == img: return m, os.path.dirname(p)
    return None, None
def main():
    mp4, rep_p, work = sys.argv[1:4]; outdir = sys.argv[sys.argv.index("--outdir") + 1] if "--outdir" in sys.argv else "qa"; os.makedirs(outdir, exist_ok=True)
    rep = json.load(open(rep_p)); shots = rep["shots"]
    # ---- 1. technical
    dur, w, h, fps, has_audio = probe(mp4)
    add("resolution 1080x1920", PASS if (w, h) == (1080, 1920) else FAIL, f"{w}x{h}")
    add("duration <= 90 s", PASS if dur <= 90.05 else FAIL, f"{dur:.2f}s")
    add("frame rate ~30", PASS if abs(fps - 30) < 1 else FAIL, f"{fps:.2f}", critical=False)
    add("audio track present", PASS if has_audio else FAIL, "yes" if has_audio else "no audio stream")
    # ---- 2. contact sheets: 3 frames per shot
    rows = []
    for s in shots:
        t0, t1 = s["span"]; ts = [t0 + 0.9, (t0 + t1) / 2, t1 - 0.9]
        fr = [frame(mp4, min(t, dur - 0.05), (270, 480)) for t in ts]
        if any(f is None for f in fr): continue
        row = np.hstack(fr); cv2.putText(row, f'#{s["shot"] + 1} {s["mode"]}', (6, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2); rows.append(row)
    for i in range(0, len(rows), 4): cv2.imwrite(os.path.join(outdir, f"sheet_{i // 4 + 1}.jpg"), np.vstack(rows[i:i + 4]), [cv2.IMWRITE_JPEG_QUALITY, 80])
    # ---- 3. rig audit + measured independent motion for every animated shot
    for s in shots:
        if s["mode"] != "animated" and not s.get("characters"): continue
        meta, d = load_rigs(work, s); t0, t1 = s["span"]
        if not meta:
            add("character rig data found", UNV, "rigs.json not found", s["shot"] + 1); continue
        for c in meta["chars"]:
            nm = f'{c["id"]} ({c["kind"]}, {c["src"]})'
            if c["kind"] in ("animal", "human"):
                add("blink rig", PASS if c["blink"] else FAIL, f"{nm}: {len(c['blink'])} eye(s) configured", s["shot"] + 1, t0)
            if c["kind"] == "animal":
                tail = [r for r in c["rotate"] if "ellipse" not in r and r.get("period", 9) < 1]
                add("tail rig", PASS if tail else FAIL, f"{nm}: tail motion configured" if tail else f"{nm}: no tail motion configured", s["shot"] + 1, t0)
            a = cv2.imread(os.path.join(d, c["id"] + ".png"), cv2.IMREAD_UNCHANGED)[..., 3]
            core = cv2.erode((a > 128).astype(np.uint8), np.ones((15, 15), np.uint8)) > 0
            share = float((a[core] > 235).mean()) if core.any() else 0.0
            add("character solid (opaque)", PASS if share > 0.97 else FAIL, f"{nm}: {share:.1%} of the inside is fully opaque", s["shot"] + 1, t0)
        if s["mode"] != "animated" or "keys" not in s: continue
        # measured motion: compare movement inside the character box with the camera's movement (flow, camera fitted as one affine move)
        W0, H0, sc = 360, 640, 360 / 1080
        mid = (t0 + t1) / 2 - 1.0; clip = gray_clip(mp4, max(mid, t0 + 1.0), 2.0, 15, W0, H0)
        if clip is None or len(clip) < 6: add("character moves by itself", UNV, "could not read frames", s["shot"] + 1, mid); continue
        k = key_at(s["keys"], mid + 1.0)
        for c in meta["chars"]:
            x1, y1, x2, y2 = c["box"]; (a1, b1), (a2, b2) = to_frame(k, x1, y1, sc), to_frame(k, x2, y2, sc)
            X1, Y1, X2, Y2 = [int(max(0, min(v, lim))) for v, lim in ((a1, W0), (b1, H0), (a2, W0), (b2, H0))]
            if X2 - X1 < 12 or Y2 - Y1 < 12: add("character moves by itself", UNV, f'{c["id"]}: character not in view mid-shot', s["shot"] + 1, mid); continue
            res = []
            for i in range(0, len(clip) - 1, 1):
                fl = cv2.calcOpticalFlowFarneback(clip[i], clip[i + 1], None, 0.5, 3, 15, 3, 5, 1.2, 0)
                m = np.ones((H0, W0), bool); m[Y1:Y2, X1:X2] = False
                ys, xs = np.nonzero(m); sel = np.random.default_rng(1).choice(len(ys), min(1500, len(ys)), replace=False)
                P = np.float32(np.c_[xs[sel], ys[sel]]); Q = P + fl[ys[sel], xs[sel]]
                A, _ = cv2.estimateAffinePartial2D(P, Q, method=cv2.RANSAC, ransacReprojThreshold=0.6)
                if A is None: continue
                yy, xx = np.mgrid[Y1:Y2, X1:X2]; pred = np.stack([A[0, 0] * xx + A[0, 1] * yy + A[0, 2] - xx, A[1, 0] * xx + A[1, 1] * yy + A[1, 2] - yy], -1)
                r = np.linalg.norm(fl[Y1:Y2, X1:X2] - pred, axis=-1); res.append(float(np.percentile(r, 90)))
            mv = float(np.mean(res)) if res else 0.0
            add("character moves by itself", PASS if mv > 0.12 else FAIL, f'{c["id"]} ({c["kind"]}): motion beyond the camera {mv:.2f} px/frame (needs > 0.12)', s["shot"] + 1, mid)
        # objects that must NOT move: nothing is animated except characters (checked from the rig list)
        for c in meta["chars"]:
            if c["kind"] == "body": add("only living characters animated", FAIL, f'{c["id"]}: a plain object was animated as a character', s["shot"] + 1, t0)
    # ---- 4. closing card
    last = shots[-1]
    if last.get("outro") or last["image"].endswith("bg.png"):
        t0, t1 = last["span"]; layout = {"profile": (180, 150, 720, 720), "line 1": (73, 960, 933, 187), "line 2": (264, 1150, 552, 186), "line 3": (86, 1285, 907, 238)}
        bg = cv2.imread(os.path.join(HERE, "assets", "outro", "bg.png")) if os.path.exists(os.path.join(HERE, "assets", "outro", "bg.png")) else None
        if bg is None: bg = cv2.imread(os.path.join(os.path.dirname(HERE), "engine", "assets", "outro", "bg.png"))
        fe = frame(mp4, min(t0 + 0.5, dur - 0.05)); ff = frame(mp4, min(t1 - 0.4, dur - 0.05))      # before any text / at the end
        if ff is not None: cv2.imwrite(os.path.join(outdir, "closing_card.jpg"), cv2.resize(ff, (540, 960)), [cv2.IMWRITE_JPEG_QUALITY, 85])
        if fe is not None and ff is not None and bg is not None:
            diff = lambda A, B, r: float(np.abs(A[r[1]:r[1] + r[3], r[0]:r[0] + r[2]].astype(np.int16) - B[r[1]:r[1] + r[3], r[0]:r[0] + r[2]].astype(np.int16)).mean())
            dp = diff(ff, bg, layout["profile"]); add("closing card shows the profile photo", PASS if dp > 15 else FAIL, f"difference from the empty card {dp:.1f} (needs > 15)", len(shots), t1 - 0.4)
            for nm in ("line 1", "line 2", "line 3"):
                d = diff(ff, fe, layout[nm]); db = diff(ff, bg, layout[nm]); why = "" if d > 6 else (" - text is MISSING" if db < 6 else " - text is there from the first frame (no fade-in)")
                add(f"closing card shows {nm} (appears after the start)", PASS if d > 6 else FAIL, f"changed by {d:.1f} between start and end (needs > 6); differs from empty card by {db:.1f}{why}", len(shots), t1 - 0.4)
        else: add("closing card frames readable", UNV, "could not read frames of the closing card", len(shots), t0)
        add("closing narration says the required line", UNV, "no speech-to-text available here; needs a human ear or a Hindi ASR model", len(shots), t0)
    else: add("closing card present", FAIL, "last shot is not the closing card")
    # ---- 5. sound effects
    idx = os.path.join(work, "render", "index.html")
    if os.path.exists(idx):
        html = open(idx, encoding="utf-8").read(); bad = [n for n in ("whoosh.wav", "chime.wav") if n in html]
        add("no scene-change sound effects in the timeline", FAIL if bad else PASS, ("used: " + ", ".join(bad)) if bad else "whoosh/chime are not in the composition")
    add("no unwanted sound effect in the rendered audio", UNV, "the render mixes narration only per the timeline; no audio event detector is used", critical=False)
    # ---- 6. meaning checks that need vision/ASR
    add("picture matches narration (counts, footwear, props)", UNV, "needs a vision model; free Gemini was busy/over quota", critical=True)
    add("narration spoken matches the script", UNV, "no speech-to-text here", critical=True)
    # ---- summary
    n = {k: sum(1 for r in R if r["status"] == k) for k in (PASS, FAIL, UNV)}
    json.dump(dict(video=mp4, duration=dur, summary=n, results=R), open(os.path.join(outdir, "qa_report.json"), "w"), indent=1, ensure_ascii=False)
    md = [f"# Video QA  PASS {n[PASS]} · FAIL {n[FAIL]} · UNVERIFIED {n[UNV]}\n"]
    for r in R: md.append(f'- **{r["status"]}** {r["check"]}' + (f' (shot {r["shot"]}' + (f', {r["t"]:.1f}s' if r["t"] is not None else "") + ")" if r["shot"] else "") + f' — {r["detail"]}')
    open(os.path.join(outdir, "qa_report.md"), "w", encoding="utf-8").write("\n".join(md)); print("\n".join(md))
    sys.exit(0)
if __name__ == "__main__": main()
