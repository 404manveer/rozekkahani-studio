#!/usr/bin/env python3
"""Render ONLY the magical-night-outro card (with the real Kokoro closing line) to a video.
    python render_preview.py --engine engine --out out/outro.mp4
Used for the owner's approval preview. Needs the engine folder (pipeline.tts, hyperframes in node_modules)."""
import argparse, os, shutil, subprocess, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import magical_night_outro as mno
ap = argparse.ArgumentParser(); ap.add_argument("--engine", default="engine"); ap.add_argument("--out", default="out/outro.mp4"); ap.add_argument("--work", default="out/outro_work"); ap.add_argument("--blend", action="store_true", help="solid sky from frame 0 (for cross-fading after a story)")
A = ap.parse_args(); eng = os.path.abspath(A.engine); sys.path.insert(0, eng)
from pipeline import tts
cfg = mno.load_config(); rd = os.path.abspath(os.path.join(A.work, "render")); ad = os.path.join(rd, "assets"); os.makedirs(ad, exist_ok=True)
shutil.copy(os.path.join(eng, "assets", "gsap.min.js"), ad)
shutil.copy(os.path.join(HERE, cfg["profile"]["file"]), os.path.join(ad, "profile.png")); shutil.copy(os.path.join(HERE, cfg["page_name"]["file"]), os.path.join(ad, "name.png"))
wav = os.path.join(ad, "closing.wav"); tts.kokoro(mno.narration_text(), wav, voice=cfg["audio"]["voice"], speed=cfg["audio"]["speed"], lang="hi"); L = tts.length(wav)
dur = mno.duration_for(L, cfg); print(f"narration {L:.2f}s -> card {dur:.2f}s")
mno.build_html(dur, os.path.join(rd, "index.html"), cfg, blend=A.blend, audio=dict(src="assets/closing.wav", start=mno.voice_start(cfg), dur=round(L, 3)))
os.makedirs(os.path.dirname(os.path.abspath(A.out)), exist_ok=True)
subprocess.run(["npx", "--yes", "hyperframes", "render", rd, "-o", os.path.abspath(A.out), "--quiet"], cwd=eng, check=True)
json.dump(dict(narration_s=round(L, 3), card_s=dur, voice_start=mno.voice_start(cfg)), open(os.path.splitext(A.out)[0] + ".json", "w"))
print("done", A.out)
