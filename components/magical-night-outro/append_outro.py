#!/usr/bin/env python3
"""Join the finished story video and the rendered magical-night-outro card with a soft cross-fade (no sound effect).
    python append_outro.py story.mp4 outro.mp4 final.mp4 [--overlap 0.9]
The story video is not re-edited: its picture and sound are kept as they are; only the last `overlap` seconds fade into the card."""
import argparse, json, os, subprocess, sys
def dur(p): return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True, check=True).stdout)
ap = argparse.ArgumentParser(); ap.add_argument("story"); ap.add_argument("outro"); ap.add_argument("out"); ap.add_argument("--overlap", type=float, default=0.9)
A = ap.parse_args(); d1 = dur(A.story); off = round(d1 - A.overlap, 3); ms = int(off * 1000)
fc = (f"[0:v]fps=30,scale=1080:1920,setsar=1,format=yuv420p[a];[1:v]fps=30,scale=1080:1920,setsar=1,format=yuv420p[b];"
      f"[a][b]xfade=transition=fade:duration={A.overlap}:offset={off}[v];"
      f"[0:a]aresample=48000,apad[s];[1:a]aresample=48000,adelay={ms}|{ms}[o];[s][o]amix=inputs=2:normalize=0:duration=longest[am];"
      f"[am]atrim=0:{d1 + dur(A.outro) - A.overlap:.3f}[aout]")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", A.story, "-i", A.outro, "-filter_complex", fc, "-map", "[v]", "-map", "[aout]", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
                "-pix_fmt", "yuv420p", "-r", "30", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", A.out], check=True)
side = os.path.splitext(A.outro)[0] + ".json"; meta = json.load(open(side)) if os.path.exists(side) else {}
meta.update(story_s=round(d1, 3), overlap_s=A.overlap, outro_starts_at=off, total_s=round(dur(A.out), 3)); json.dump(meta, open(os.path.splitext(A.out)[0] + ".outro.json", "w"))
print(json.dumps(meta))
