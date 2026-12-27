#!/usr/bin/env python3
"""Build a V2 version of a story the current engine already made (same pictures, same narration, same timing). EXPERIMENT: never posts.
usage: python3 v2_assemble.py <engine_report.json> <story_dir> <narration_source.mp4> <outdir> [--boxes-dir DIR] [--max-shots N]
  engine_report.json : out/final.mp4.report.json of the current engine (per shot: image + span [t0,t1])
  story_dir          : folder the report's image paths are relative to (out/)
  narration_source   : the story WITHOUT the closing card (out/story_only.mp4); only its audio is used
Per shot: picture -> 720x1280 -> character mask (rembg) -> boxes (Gemini find_boxes.py, or --boxes-dir/<name>.json, or none) -> run_auto.py (SAM regions, Blender key frames, QA, retry).
A shot whose V2 result FAILED at every light level falls back to the plain camera-move clip (marked PLAIN in the report), never to an unchecked V2 clip; up to a quarter of the shots may be plain.
Writes <outdir>/v2_story.mp4 (no closing card yet) and <outdir>/v2_report.json."""
import sys, os, json, subprocess, shutil, argparse
import cv2, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); TR = 0.9
ap = argparse.ArgumentParser(); ap.add_argument("report"); ap.add_argument("story_dir"); ap.add_argument("audio_src"); ap.add_argument("outdir")
ap.add_argument("--boxes-dir"); ap.add_argument("--max-shots", type=int, default=0); A = ap.parse_args()
os.makedirs(A.outdir, exist_ok=True); rep = json.load(open(A.report)); shots = rep["shots"][:A.max_shots or None]
from rembg import new_session, remove
from PIL import Image
sess = new_session("u2net"); records = []; clips = []

def to_portrait(path, out):
    im = cv2.imread(path); h, w = im.shape[:2]; want = 720 / 1280
    if abs(w / h - want) > 0.01:                                       # centre-crop to 9:16
        if w / h > want: nw = int(h * want); x0 = (w - nw) // 2; im = im[:, x0:x0 + nw]
        else: nh = int(w / want); y0 = (h - nh) // 2; im = im[y0:y0 + nh]
    cv2.imwrite(out, cv2.resize(im, (720, 1280), interpolation=cv2.INTER_AREA if im.shape[1] > 720 else cv2.INTER_CUBIC)); return out

for i, s in enumerate(shots):
    t0, t1 = s["span"]; dur = round(t1 - t0, 3); d = os.path.join(A.outdir, f"shot{i:02d}"); os.makedirs(d, exist_ok=True)
    rec = dict(shot=i, image=s["image"], seconds=dur, mode="?", verdict="?", boxes="none"); print(f"== shot {i}: {s['image']} {dur}s", flush=True)
    try:
        pic = to_portrait(os.path.join(A.story_dir, s["image"]), os.path.join(d, "pic.png"))
        m = np.array(remove(Image.open(pic).convert("RGB"), session=sess, only_mask=True)); cv2.imwrite(os.path.join(d, "mask.png"), m)
        bj = os.path.join(d, "boxes.json"); stem = os.path.splitext(os.path.basename(s["image"]))[0]
        if A.boxes_dir and os.path.exists(os.path.join(A.boxes_dir, stem + ".json")): shutil.copy(os.path.join(A.boxes_dir, stem + ".json"), bj); rec["boxes"] = "file"
        elif os.environ.get("GEMINI_API_KEY"):
            r = subprocess.run([sys.executable, os.path.join(HERE, "find_boxes.py"), pic, bj], capture_output=True, text=True)
            rec["boxes"] = "gemini" if r.returncode == 0 else "gemini FAILED -> none"
            if r.returncode != 0: print(r.stderr[-400:], flush=True)
        if not os.path.exists(bj): json.dump(dict(characters=[], cloths={}, window=None, from_vision=False), open(bj, "w"))
        r = subprocess.run([sys.executable, os.path.join(HERE, "run_auto.py"), pic, os.path.join(d, "mask.png"), bj, str(dur), os.path.join(d, "v2")], capture_output=True, text=True)
        print(r.stdout[-700:], flush=True)
        res = os.path.join(d, "v2", "RESULT_needs_owner_review.mp4"); rj = os.path.join(d, "v2", "report.json")
        if os.path.exists(res): clip, rec["mode"] = res, "v2"; rec["verdict"] = json.load(open(rj))["verdict"]; rec["level"] = json.load(open(rj))["level"]
        else: clip, rec["mode"], rec["verdict"] = os.path.join(d, "v2", "baseline.mp4"), "camera-only", "PLAIN"
        if not os.path.exists(clip): raise RuntimeError("no clip produced")
    except Exception as e:                                           # one broken shot must not lose the whole video
        print("shot failed:", e, flush=True); rec["mode"], rec["verdict"] = f"slideshow-style fallback ({type(e).__name__})", "FAIL"
        clip = os.path.join(d, "fallback.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-t", str(dur), "-i", os.path.join(A.story_dir, s["image"]), "-vf",
                        "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,format=yuv420p", "-r", "30", clip], check=True)
    clips.append((clip, t0, dur)); records.append(rec)

# ---- crossfade the clips exactly like the current engine's slideshow does, narration from the current engine
inputs, filt = [], []
for i, (c, t0, dur) in enumerate(clips):
    inputs += ["-i", c]; filt.append(f"[{i}:v]scale=1080:1920,fps=30,setsar=1,trim=duration={dur:.3f},setpts=PTS-STARTPTS[v{i}]")
cur = "v0"
for i in range(1, len(clips)):
    filt.append(f"[{cur}][v{i}]xfade=transition=fade:duration={TR}:offset={clips[i][1]:.3f}[x{i}]"); cur = f"x{i}"
total = clips[-1][1] + clips[-1][2]; out = os.path.join(A.outdir, "v2_story.mp4"); n = len(clips)
cmd = ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-i", A.audio_src, "-filter_complex", ";".join(filt), "-map", f"[{cur}]", "-map", f"{n}:a?", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
       "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-t", f"{total:.3f}", out]
subprocess.run(cmd, check=True)
# One shot without V2 light is no reason to throw away the other fifteen: a plain camera move of the approved picture is a safe clip. Too many of them, or a broken shot, still fails the whole video.
plain = sum(r["verdict"] == "PLAIN" for r in records); too_many = plain > max(1, len(records) // 4)
worst = "FAIL" if too_many or any(r["verdict"] == "FAIL" for r in records) else ("UNVERIFIED" if any(r["verdict"] == "UNVERIFIED" for r in records) else "PASS")
json.dump(dict(overall=worst, plain_shots=plain, seconds=round(total, 2), shots=records, note="V2 never publishes. The owner reviews every render. No mouth movement in V2 yet."), open(os.path.join(A.outdir, "v2_report.json"), "w"), indent=1, ensure_ascii=False)
print("V2 story:", out, "overall", worst); [print(" ", r) for r in records]
