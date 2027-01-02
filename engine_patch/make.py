#!/usr/bin/env python3
"""Dadi Ki Kahani: one command from a story to final.mp4, with no human step.
    python make.py story.json [--out final.mp4] [--work work] [--no-gemini] [--workers 4]
Steps: narration (measured) -> timing -> per shot: cut-outs, automatic rig, background fill, animated layers ->
per-shot checks (failed shot = plain camera move) -> HyperFrames render -> hole check (re-render once if needed) ->
slideshow fallback if most shots fail. Writes <out>.report.json next to the video."""
import argparse, json, os, sys, time, hashlib, shutil, subprocess, concurrent.futures as cf
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from pipeline import tts, autorig, camera, compose, qa, sfx, anim_layer
LEAD_FIRST, LEAD, TAIL, TR = 0.35, 0.6, 1.15, 0.9        # seconds: narration starts after the scene change, ends before the next
# outro card layout: file, x, y, w, h, seconds after the shot starts, start scale, start rise (px)
OUTRO_LAYOUT = [("profile.png", 180, 150, 720, 720, 0.15, 0.85, 0), ("t1.png", 73, 960, 933, 187, 0.8, 1, 30),
                ("t2.png", 264, 1150, 552, 186, 2.0, 1, 30), ("t3.png", 86, 1285, 907, 238, 2.8, 1, 30)]
def sh(cmd, **kw): print("+", " ".join(cmd), flush=True); return subprocess.run(cmd, check=True, **kw)
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]
def _layer_job(cfg):
    t = time.time(); place, q = anim_layer.run(cfg); return cfg["out"], place, q, time.time() - t
def slideshow(story_dir, shots, spans, audio, total, out):
    """Old-style fallback: each picture with a slow zoom, crossfades, the same narration."""
    inputs, filt = [], []
    for i, (s, (t0, t1)) in enumerate(zip(shots, spans)):
        d = t1 - t0; inputs += ["-loop", "1", "-t", f"{d:.3f}", "-i", os.path.join(story_dir, s.get("static_image", s["image"]))]
        filt.append(f"[{i}:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
                    f"zoompan=z='min(1+0.0009*on,1.12)':d={int(d*30)}:s=1080x1920:fps=30,setsar=1[v{i}]")
    cur, off = "v0", spans[0][1] - spans[0][0]
    for i in range(1, len(shots)):
        off -= TR; filt.append(f"[{cur}][v{i}]xfade=transition=fade:duration={TR}:offset={off:.3f}[x{i}]"); cur = f"x{i}"; off += spans[i][1] - spans[i][0]
    n = len(shots); amix = []
    for j, a in enumerate(audio):
        inputs += ["-i", a["path"]]; amix.append(f"[{n+j}:a]adelay={int(a['start']*1000)}|{int(a['start']*1000)}[a{j}]")
    afil = (";".join(amix) + ";" + "".join(f"[a{j}]" for j in range(len(audio))) + f"amix=inputs={len(audio)}:normalize=0[aout]") if audio else ""
    cmd = ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(filt) + (";" + afil if afil else ""), "-map", f"[{cur}]"]
    if audio: cmd += ["-map", "[aout]", "-c:a", "aac", "-b:a", "160k"]
    sh(cmd + ["-t", f"{total:.3f}", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "30", out])
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("story"); ap.add_argument("--out", default=None); ap.add_argument("--work", default=None)
    ap.add_argument("--no-gemini", action="store_true"); ap.add_argument("--workers", type=int, default=os.cpu_count() or 4)
    ap.add_argument("--force-mode", choices=["camera", "slideshow"], default=None, help="testing: skip animation")
    A = ap.parse_args(); T0 = time.time(); timing = {}
    story = json.load(open(A.story)); sdir = os.path.dirname(os.path.abspath(A.story))
    anchored = story.get("motion_style") == "anchored-v1"
    safe = anchored or story.get("preview_quality") == "tight-v1"
    if safe:
        from narration_timing import LEAD_FIRST, LEAD, TAIL, TR, span_seconds, safe_keys
    else:
        LEAD_FIRST, LEAD, TAIL, TR = 0.35, 0.6, 1.15, 0.9
    out = os.path.abspath(A.out or os.path.join(sdir, "final.mp4")); work = os.path.abspath(A.work or os.path.join(sdir, "work"))
    rdir = os.path.join(work, "render"); adir = os.path.join(rdir, "assets"); os.makedirs(adir, exist_ok=True)
    shutil.copy(os.path.join(HERE, "assets", "gsap.min.js"), adir); sfx.make(adir)
    shots = story["shots"]
    if story.get("outro"):                       # fixed closing card: profile photo + text that fades in, spoken line
        od = os.path.join(HERE, "assets", "outro"); shots = shots + [dict(image=os.path.join(od, "bg.png"), static_image=os.path.join(od, "full.png"),
                                                                           text=story["outro"]["text"], outro=True)]
    maxs = float(story.get("max_seconds", 90)); fps = int(story.get("fps", 30))
    # ---- 1. narration, measured
    t = time.time(); speed = float(story.get("speed", 1.0)); engine = story.get("tts", "kokoro")
    def narrate(speed):
        lens = []
        for i, s in enumerate(shots):
            if s.get("audio"): p = os.path.join(sdir, s["audio"])
            elif s.get("text") and engine != "none":
                p = os.path.join(adir, f"nar{i:02d}_{speed:.2f}.wav")
                if not os.path.exists(p):
                    if engine == "gemini": tts.gemini(s["text"], p, voice=story.get("voice", "Kore"))
                    else: tts.kokoro(s["text"], p, voice=story.get("voice", "hf_alpha"), speed=speed, lang=story.get("lang", "hi"))
            else: p = None
            lens.append((p, tts.length(p) if p else 0.0))
        return lens
    def plan(lens):
        spans, start = [], 0.0
        for i, (s, (p, L)) in enumerate(zip(shots, lens)):
            lead = LEAD_FIRST if i == 0 else LEAD
            d = span_seconds(L,i==0) if safe else max(float(s.get("seconds") or 0), lead + L + TAIL, 3.0)
            spans.append((round(start, 3), round(start + d, 3))); start += d - TR
        return spans, round(spans[-1][1], 3)
    lens = narrate(speed); spans, total = plan(lens)
    while total > maxs and engine == "kokoro" and speed < 1.25:      # too long: speak a little faster, then re-measure
        speed = round(min(1.25, speed * total / (maxs - 1)), 2); lens = narrate(speed); spans, total = plan(lens)
    if total > maxs: sys.exit(f"story is {total:.1f}s even at speed {speed}; the limit is {maxs:.0f}s: shorten the text")
    audio = [dict(path=p, src=os.path.relpath(p, rdir) if p.startswith(rdir) else p, start=round(t0 + (LEAD_FIRST if i == 0 else LEAD), 3), dur=round(L, 3))
             for i, ((p, L), (t0, t1)) in enumerate(zip(lens, spans)) if p]
    json.dump([dict(shot=i, file=p, start=round(spans[i][0] + (LEAD_FIRST if i == 0 else LEAD), 3), words=len(sh_.get("text", "").split()))      # for the check that every line can be heard
               for i, (sh_, (p, L)) in enumerate(zip(shots, lens)) if p or (sh_.get("text") and engine != "none")], open(out + ".voices.json", "w"))
    for a in audio:
        if not a["path"].startswith(rdir): dst = os.path.join(adir, os.path.basename(a["path"])); shutil.copy(a["path"], dst); a["src"] = os.path.relpath(dst, rdir)
    timing["narration_s"] = round(time.time() - t, 1)
    # ---- 2. per-shot analysis (cut-outs, rig, background), cached by picture
    t = time.time(); metas = []
    for i, s in enumerate(shots):
        img = os.path.join(sdir, s["image"]); d = os.path.join(work, "shots", sha(img))
        if s.get("outro"): m = None
        elif os.path.exists(os.path.join(d, "rigs.json")): m = json.load(open(os.path.join(d, "rigs.json")))
        elif A.force_mode: m = None
        else:
            try: m = autorig.analyze(img, d, use_gemini=not A.no_gemini, seed=i, expect_animals=int(s.get("expect_animals", 0)))
            except Exception as e:                       # one difficult picture must never kill the whole video: that shot becomes a camera move
                print(f"[autorig] shot {i + 1} failed ({type(e).__name__}: {e}) -> camera move for this shot only"); m = None
        metas.append((d, m))
    timing["analysis_s"] = round(time.time() - t, 1)
    # ---- 3. camera keys + animated layers (in parallel)
    import cv2
    t = time.time(); jobs, plan_shots = [], []
    trans = story.get("transitions", "auto")
    for i, (s, (d, m), (t0, t1)) in enumerate(zip(shots, metas, spans)):
        img = os.path.join(sdir, s["image"]); H, W = cv2.imread(img).shape[:2]
        chars = m["chars"] if m else []; K = camera.keys(W, H, chars, t0, t1, i)
        tr = s.get("transition") or (trans[i % len(trans)] if isinstance(trans, list) else compose.TRANS[i % 4])
        if safe: K, tr = safe_keys(W,H,t0,t1), "fade"
        ps = dict(safe_framing=safe, anchored=anchored, i=i, t0=t0, t1=t1, W=W, H=H, keys=K, trans_out=tr, mode="animated" if chars else "camera", meta=m, dir=d, img=img, layers=[], fails=[])
        if s.get("outro"):
            od = os.path.join(HERE, "assets", "outro"); ps["overlays"] = [dict(src=os.path.relpath(shutil.copy(os.path.join(od, n), os.path.join(adir, "outro_" + n)), rdir), x=x, y=y, w=w, h=h, t=tt, pop=pop, rise=rise)
                for n, x, y, w, h, tt, pop, rise in OUTRO_LAYOUT]
        if chars:
            main = sorted(chars, key=lambda c: (c["kind"] != "human", -(c["box"][2] - c["box"][0]) * (c["box"][3] - c["box"][1])))[0]
            ps["focus_px"] = (main["focus"][0] * W, main["focus"][1] * H)
        for c in chars:
            outv = os.path.join(adir, f"s{i:02d}_{c['id']}.webm")
            cfg = dict(layer=os.path.join(d, c["id"] + ".png"), out=outv, seconds=round(t1 - t0, 3), fps=fps, upscale=float(story.get("upscale", 1.5)),
                       cpu_used=4, qa_heads=[c["head"]] if "head" in c else [], **compose.layer_controls(c, anchored))
            for r in cfg["rotate"]:
                if r.pop("hold_env", False): dd = t1 - t0; r["env"] = [0.25 * dd, 0.35 * dd, 0.7 * dd, 0.8 * dd]
            jobs.append((i, c, cfg))
        plan_shots.append(ps)
    if A.force_mode: jobs = []
    with cf.ProcessPoolExecutor(max_workers=A.workers) as ex:
        res = list(ex.map(_layer_job, [j[2] for j in jobs]))
    layer_times = []
    for (i, c, cfg), (outv, place, q, dt) in zip(jobs, res):
        ps = plan_shots[i]; layer_times.append(round(dt, 1))
        others = [o for o in ps["meta"]["chars"] if o is not c]; approach = 0
        if not anchored and c["kind"] != "human" and others:          # a non-human character steps toward the nearest other character (as the puppy did in 3B)
            cx = (c["box"][0] + c["box"][2]) / 2; ox = min(((o["box"][0] + o["box"][2]) / 2 for o in others), key=lambda v: abs(v - cx))
            approach = round(max(-95, min(95, 0.25 * (ox - cx))))
        ps["layers"].append(dict(src=os.path.relpath(outv, rdir), place=place, kind=c["kind"], hop=not anchored and c["kind"] != "human", approach=approach, qa=q))
    timing["layers_s"] = round(time.time() - t, 1); timing["layer_each_s"] = layer_times
    # ---- 4. checks
    for ps in plan_shots:
        if ps["mode"] == "animated":
            ps["fails"] = qa.shot_checks(ps["meta"], ps["keys"], [L["qa"] for L in ps["layers"]])
            if ps["fails"]: ps["mode"] = "camera"
        if A.force_mode: ps["mode"] = "camera"
    def finish_modes():
        for ps in plan_shots:
            ps["plate"] = os.path.relpath(shutil.copy(os.path.join(ps["dir"], "plate.png") if ps["mode"] == "animated" else ps["img"],
                                                      os.path.join(adir, f"plate{ps['i']:02d}.png")), rdir)
            if not safe and ps["mode"] == "camera" and ps["meta"] is None: ps["keys"] = camera.keys(ps["W"], ps["H"], [], ps["t0"], ps["t1"], ps["i"])
    failed = sum(1 for ps in plan_shots if ps["fails"])
    report = dict(story=A.story, motion_style="anchored-v1" if anchored else "legacy", seconds=total, tts_speed=speed, shots=[], timing=timing)
    mode = "slideshow" if (failed > len(plan_shots) / 2 or A.force_mode == "slideshow") else "3d"
    t = time.time()
    if mode == "3d":
        for attempt in range(2):
            finish_modes(); compose.build(plan_shots, total, os.path.join(rdir, "index.html"), audio, fps)
            sh(["npx", "--yes", "hyperframes", "render", rdir, "-o", out, "--quiet"], cwd=HERE)
            holes = qa.holes_in_render(out, [dict(t0=ps["t0"] + TR, t1=ps["t1"] - TR, keys=ps["keys"], img=ps["img"]) for ps in plan_shots])
            holes = [h for h in holes if plan_shots[h]["mode"] == "animated"]
            if not holes or attempt: break
            for h in holes: plan_shots[h]["mode"] = "camera"; plan_shots[h]["fails"].append("empty patch found in the render")
        if sum(1 for ps in plan_shots if ps["fails"]) > len(plan_shots) / 2: mode = "slideshow"
    if mode == "slideshow":
        if safe: sys.exit("private quality hold: excessive failed animated shots; no slideshow substitution")
        slideshow(sdir, shots, spans, audio, total, out)
    timing["render_s"] = round(time.time() - t, 1); timing["total_s"] = round(time.time() - T0, 1)
    pr = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=width,height", "-of", "json", out], capture_output=True, text=True).stdout)
    vs = [s for s in pr["streams"] if "width" in s][0]; dur = float(pr["format"]["duration"])
    report.update(mode=mode, output=out, width=vs["width"], height=vs["height"], duration=round(dur, 2),
                  ok=vs["width"] == 1080 and vs["height"] == 1920 and dur <= maxs + 0.05)
    for ps in plan_shots:
        report["shots"].append(dict(shot=ps["i"], image=shots[ps["i"]]["image"], span=[ps["t0"], ps["t1"]], mode=ps["mode"], transition=ps["trans_out"],
                                    characters=[dict(id=c["id"], kind=c["kind"], points_from=c["src"]) for c in (ps["meta"] or {}).get("chars", [])],
                                    fails=ps["fails"], log=(ps["meta"] or {}).get("log", []), keys=ps["keys"], outro=bool(shots[ps["i"]].get("outro"))))
    json.dump(report, open(out + ".report.json", "w"), indent=1, ensure_ascii=False, default=float)
    print(json.dumps({k: report[k] for k in ("mode", "duration", "width", "height", "ok", "timing")}, indent=1))
    sys.exit(0 if report["ok"] else 1)
if __name__ == "__main__":
    main()
