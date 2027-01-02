#!/usr/bin/env python3
"""Dadi Ki Kahani: check the REAL rendered video (not the settings).  Every result is PASS, FAIL or UNVERIFIED.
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
def outro_dir():
    for p in (os.environ.get("OUTRO_DIR", ""), os.path.join(os.getcwd(), "components", "magical-night-outro"), os.path.join(os.path.dirname(HERE), "components", "magical-night-outro"), os.path.join(HERE, "components", "magical-night-outro")):
        if p and os.path.exists(os.path.join(p, "profile.png")): return p
    return None
def audio_mono(mp4, t0, t1, sr=16000):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{max(t0, 0):.3f}", "-t", f"{max(t1 - t0, 0.05):.3f}", "-i", mp4, "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.float32), sr
def rms(x): return float(np.sqrt(np.mean(x.astype(np.float64) ** 2))) if len(x) else 0.0
def gold_mask(img): b, g, r = [img[..., i].astype(np.int16) for i in range(3)]; return (r > 205) & (g > 165) & (b < 175) & (r - b > 70)
def closing_card_checks(mp4, dur, outdir, nshots):
    """The permanent closing card. PASS needs direct evidence from the rendered frames / audio; the spoken words themselves stay UNVERIFIED (no speech-to-text here)."""
    side = os.path.splitext(mp4)[0] + ".outro.json"; od = outro_dir()
    if not os.path.exists(side): add("closing card present", FAIL, "no closing-card record (final.outro.json) next to the video: the card was not appended"); return
    if od is None: add("closing card reference files found", UNV, "components/magical-night-outro not found next to the engine"); return
    m = json.load(open(side)); T0 = m["outro_starts_at"]; vs = m["voice_start"]; ns = m["narration_s"]; card = m["card_s"]; end = T0 + card
    late = frame(mp4, min(T0 + vs + ns * 0.5, dur - 0.1)); early = frame(mp4, T0 + 0.7)
    if late is None or early is None: add("closing card frames readable", UNV, "could not read frames of the closing card", nshots, T0); return
    cv2.imwrite(os.path.join(outdir, "closing_card.jpg"), cv2.resize(late, (540, 960)), [cv2.IMWRITE_JPEG_QUALITY, 85])
    cfg = json.load(open(os.path.join(od, "config.json"), encoding="utf-8")); P, N = cfg["profile"], cfg["page_name"]; d = P["diameter"]; px, py = (1080 - d) // 2, P["center_y"] - d // 2
    # 1. the real profile picture, not stretched
    ref = cv2.resize(cv2.imread(os.path.join(od, "profile.png")), (d, d), interpolation=cv2.INTER_AREA); yy, xx = np.mgrid[0:d, 0:d]; inside = (xx - d / 2) ** 2 + (yy - d / 2) ** 2 < (d * 0.44) ** 2
    crop = late[py:py + d, px:px + d]; dp = float(np.abs(crop.astype(np.int16) - ref.astype(np.int16)).mean(-1)[inside].mean())
    sq = cv2.resize(cv2.imread(os.path.join(od, "profile.png")), (d, int(d * 0.9)), interpolation=cv2.INTER_AREA); sq = cv2.resize(sq, (d, d))     # a 10% squashed copy: what distortion would look like
    dd = float(np.abs(crop.astype(np.int16) - sq.astype(np.int16)).mean(-1)[inside].mean())
    add("closing card shows the correct profile picture (undistorted)", PASS if dp < 6 else FAIL, f"mean difference from the real picture {dp:.1f} (needs < 6; a 10%-squashed copy would give {dd:.1f})", nshots, T0 + vs)
    # 2. the page name below it
    nw = N["width"]; nm = cv2.imread(os.path.join(od, "name.png"), cv2.IMREAD_UNCHANGED); nh = int(nm.shape[0] * nw / nm.shape[1]); nm = cv2.resize(nm, (nw, nh), interpolation=cv2.INTER_AREA)
    x0, y0 = (1080 - nw) // 2, N["top"]; txt = nm[..., 3] > 140; gl = gold_mask(late[y0:y0 + nh, x0:x0 + nw]); ge = gold_mask(early[y0:y0 + nh, x0:x0 + nw])
    cov = float((gl & txt).sum() / max(txt.sum(), 1)); cov0 = float((ge & txt).sum() / max(txt.sum(), 1))
    add("closing card shows the page name below the picture (fades in)", PASS if cov > 0.55 and cov0 < 0.25 else FAIL, f"name pixels present at the end {cov:.0%} (needs > 55%), before it appears {cov0:.0%} (needs < 25%)", nshots, T0 + vs)
    # 3. nothing else written on the card (no like/follow text, no closing subtitles, no promo)
    stray = {}
    for nmz, (ya, yb) in {"above the picture": (0, py - 20), "between picture and name": (py + d + 20, y0 - 15), "below the name": (y0 + nh + 20, 1920)}.items(): stray[nmz] = int(gold_mask(late[ya:yb]).sum())
    worst = max(stray.values()); add("closing card has no other text (no like/follow line, no subtitles)", PASS if worst < 400 else FAIL, "bright text-coloured pixels outside picture and name: " + ", ".join(f"{k} {v}" for k, v in stray.items()) + " (needs < 400 each)", nshots, T0 + vs)
    # 4. magical night background
    cs = [late[a:a + 120, b:b + 120].reshape(-1, 3).mean(0) for a, b in ((20, 20), (20, 940), (1780, 20), (1780, 940))]
    ok = all(c[0] < 130 and c[2] < 90 and c[0] >= c[2] and c[0] >= c[1] - 2 for c in cs); add("closing card background is the dark midnight blue", PASS if ok else FAIL, "corner colours (B,G,R): " + "; ".join(",".join(f"{v:.0f}" for v in c) for c in cs), nshots, T0 + vs)
    # 5. smooth change from the story into the card: a cross-fade spreads the change over many frames; a hard cut puts almost all of it in one step
    fr_ = [frame(mp4, max(T0 - 0.1, 0) + k * 0.1, (108, 192)) for k in range(13)]; fr_ = [f.astype(np.int16) for f in fr_ if f is not None]
    steps = [float(np.abs(x - y).mean()) for x, y in zip(fr_, fr_[1:])]; total = float(np.abs(fr_[-1] - fr_[0]).mean()) if len(fr_) > 1 else 0.0; worst = max(steps) if steps else 0.0
    add("smooth change from the story into the closing card", PASS if steps and worst <= 0.4 * max(total, 1.0) + 2 else FAIL, f"largest step {worst:.1f} of a total change {total:.1f} (a soft cross-fade needs the largest step <= 40% of the total; a hard cut is about 100%)", nshots, T0)
    # 6. particles/stars move slowly and naturally (some motion, never a flash)
    g1 = frame(mp4, T0 + vs + 0.5, (270, 480)); g2 = frame(mp4, T0 + vs + 1.0, (270, 480)); mv = float(np.abs(g1.astype(np.int16) - g2.astype(np.int16)).mean()) if g1 is not None and g2 is not None else -1
    add("closing card moves gently (not frozen, no flashing)", PASS if 0.02 < mv < 6 else FAIL, f"change in half a second {mv:.2f} (needs between 0.02 and 6)", nshots, T0 + vs)
    # 7. voice: present, on time, complete, nothing else audible
    a, sr = audio_mono(mp4, T0, end); sec = lambda t0, t1: a[int(max(t0, 0) * sr):int(max(t1, 0) * sr)]
    lead = rms(sec(0.9, vs - 0.15)); voice = sec(vs, vs + ns); tail = rms(sec(vs + ns + 0.2, card - cfg["timing"]["fade_out"] - 0.1))
    fr = np.array([rms(voice[i:i + sr // 10]) for i in range(0, max(len(voice) - sr // 10, 1), sr // 10)]) if len(voice) else np.zeros(1)
    live = float((fr > 0.012).mean()); onset = next((i for i in range(int(0.9 * sr), max(len(a) - sr // 20, 1), sr // 20) if rms(a[i:i + sr // 20]) > 0.015), None); onset_t = None if onset is None else onset / sr
    add("closing voice is present", PASS if live > 0.5 else FAIL, f"{live:.0%} of the voice window is audible (needs > 50%)", nshots, T0 + vs)
    add("closing voice starts on time with the card", PASS if onset_t is not None and abs(onset_t - vs) < 0.3 else FAIL, f"first sound at {onset_t if onset_t is None else round(onset_t, 2)} s of the card, expected about {vs} s", nshots, T0 + vs)
    add("closing voice is not cut off", PASS if (end - (T0 + vs + ns)) >= 1.0 and tail < 0.012 else FAIL, f"{end - (T0 + vs + ns):.2f} s of picture after the voice ends (needs >= 1.0); sound after the voice {tail:.4f} (needs < 0.012)", nshots, T0 + vs + ns)
    add("no whoosh or other sound on the closing card", PASS if lead < 0.012 and tail < 0.012 else FAIL, f"sound before the voice {lead:.4f}, after the voice {tail:.4f} (each needs < 0.012)", nshots, T0 + 1)
    add("closing narration says the required line", UNV, "no speech-to-text available here; needs a human ear or a Hindi ASR model", nshots, T0 + vs)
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
def anchored_displacement(clip, mask):
    """Track textured features from the first frame, not summed frame-to-frame noise.
    Return maximum median displacement in downscaled pixels, or None without evidence.
    Local blink motion should not move most features in a character box.
    """
    if clip is None or len(clip) < 6 or mask.shape != clip[0].shape or np.count_nonzero(mask)<144:
        return None
    p = cv2.goodFeaturesToTrack(clip[0], maxCorners=80, qualityLevel=.02, minDistance=4, mask=mask)
    if p is None or len(p) < 10:
        return None
    displacement = []
    for f in clip[1:]:
        q, status, _ = cv2.calcOpticalFlowPyrLK(clip[0], f, p, None)
        if q is None or status is None:
            continue
        valid = status.ravel().astype(bool)
        if valid.sum() < max(10, .7*len(p)):
            continue
        displacement.append(float(np.median(np.linalg.norm(q[valid,0]-p[valid,0],axis=1))))
    return max(displacement) if len(displacement) >= .7*(len(clip)-1) else None

def main():
    mp4, rep_p, work = sys.argv[1:4]; outdir = sys.argv[sys.argv.index("--outdir") + 1] if "--outdir" in sys.argv else "qa"; os.makedirs(outdir, exist_ok=True)
    rep = json.load(open(rep_p)); shots = rep["shots"]; anchored = rep.get("motion_style") == "anchored-v1"
    # ---- 1. technical
    dur, w, h, fps, has_audio = probe(mp4)
    add("resolution 1080x1920", PASS if (w, h) == (1080, 1920) else FAIL, f"{w}x{h}")
    limit = int(sys.argv[sys.argv.index("--max-seconds") + 1]) if "--max-seconds" in sys.argv else 90
    if limit not in (90, 165): raise ValueError("unsupported QA duration limit")
    add(f"duration <= {limit} s", PASS if dur <= limit + .05 else FAIL, f"{dur:.2f}s")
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
            if c["kind"] == "animal" and not anchored:
                tail = [r for r in c["rotate"] if "ellipse" not in r and r.get("period", 9) < 1]
                add("tail rig", PASS if tail else FAIL, f"{nm}: tail motion configured" if tail else f"{nm}: no tail motion configured", s["shot"] + 1, t0)
            a = cv2.imread(os.path.join(d, c["id"] + ".png"), cv2.IMREAD_UNCHANGED)[..., 3]
            core = cv2.erode((a > 128).astype(np.uint8), np.ones((15, 15), np.uint8)) > 0
            share = float((a[core] > 235).mean()) if core.any() else 0.0
            add("character solid (opaque)", PASS if share > 0.97 else FAIL, f"{nm}: {share:.1%} of the inside is fully opaque", s["shot"] + 1, t0)
        if s["mode"] != "animated" or "keys" not in s:
            if anchored:
                add("anchored character movement", UNV, "animation fallback; check the actual shot", s["shot"] + 1, t0)
            continue
        if anchored:
            # Exclude the 120 ms fades and evaluate the whole interior, not a two-second slice.
            start, end = t0 + .15, t1 - .15
            clip = gray_clip(mp4, start, end-start, 10, 360, 640) if end > start else None
            k = key_at(s["keys"], start)
            for c in meta["chars"]:
                # Track the character silhouette, not stationary background in its bounding box.
                rgba = cv2.imread(os.path.join(d,c["id"]+".png"),cv2.IMREAD_UNCHANGED)
                if rgba is None or rgba.ndim!=3 or rgba.shape[2]!=4:
                    drift = None
                else:
                    scale=k["S"]/3
                    M=np.float32([[scale,0,180-k["fx"]*scale],[0,scale,320-k["fy"]*scale]])
                    mask=cv2.warpAffine((rgba[...,3]>230).astype(np.uint8)*255,M,(360,640),flags=cv2.INTER_NEAREST)
                    mask=cv2.erode(mask,np.ones((5,5),np.uint8))
                    drift=anchored_displacement(clip,mask)
                add("anchored character stability", UNV if drift is None else PASS if drift <= 2.0 else FAIL,
                    "insufficient tracked features" if drift is None else f"{c['id']}: max median displacement {drift:.2f}px at 360px width (limit 2px)",s["shot"]+1,start)
                add("natural eye and secondary movement", UNV, "blink and local hair/clothing require visual inspection; no guessed secondary regions",s["shot"]+1,start)
            continue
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
    # ---- 4. closing card (magical-night-outro), measured on the real video
    closing_card_checks(mp4, dur, outdir, len(shots))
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
