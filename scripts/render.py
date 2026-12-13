"""
Builds the final vertical video (out/final.mp4) from:
  out/voice.wav + out/scene_01.jpg, scene_02.jpg, ... + the story script.
Each scene: square image with slow zoom, on a blurred 9:16 background.
Subtitles are burned in, timed to the narration.
"""
import glob, json, os, re, subprocess, sys

W, H, FPS = 1080, 1920, 30

payload = json.loads(os.environ.get("PAYLOAD") or "{}")
script = payload.get("script") or ""
lang = payload.get("lang", "hi")
clean = re.sub(r"[*#_]+", "", script)

def field(name):
    m = re.search(rf"^\s*{name}\s*:\s*(.+)$", clean, re.M | re.I)
    return m.group(1).strip() if m else ""

narrations = [t.strip() for t in re.findall(r"^\s*Narration\s*:\s*(.+)$", clean, re.M | re.I)]
images = sorted(glob.glob("out/scene_*.jpg"))
if not narrations or not images:
    sys.exit("Missing narration or images")
n = min(len(narrations), len(images))
images = images[:n]

# ---- 1. Timing: split the voiceover length across scenes by text length ----
audio_dur = float(subprocess.check_output([
    "ffprobe", "-v", "error", "-show_entries", "format=duration",
    "-of", "default=nw=1:nk=1", "out/voice.wav"]).decode().strip())

# Same spoken order as voice.py: HOOK, every Narration, ENDING
segments = []                      # (text, scene_index)
hook, ending = field("HOOK"), field("ENDING")
if hook:
    segments.append((hook, 0))
for k, t in enumerate(narrations):
    segments.append((t, min(k, n - 1)))
if ending:
    segments.append((ending, n - 1))

weights = [len(t) + 8 for t, _ in segments]   # +8 ≈ pause between sentences
seg_durs = [audio_dur * w / sum(weights) for w in weights]
scene_durs = [0.0] * n
for (_, si), d in zip(segments, seg_durs):
    scene_durs[si] += d
scene_durs[-1] += 0.5   # small tail so the last word is never cut
print(f"Audio {audio_dur:.1f}s, {n} scenes: " + ", ".join(f"{d:.1f}s" for d in scene_durs))

# ---- 2. Subtitles (.ass file) ----
font = "Noto Sans Devanagari" if lang == "hi" else "Noto Sans"

def ts(t):
    cs = int(round(t * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

def chunks(text, max_words=6):
    words = text.split()
    return [" ".join(words[i:i + max_words]) for i in range(0, len(words), max_words)]

events, t0 = [], 0.0
for (text, _), d in zip(segments, seg_durs):
    parts = chunks(text)
    pw = [len(p) + 2 for p in parts]
    for p, w in zip(parts, pw):
        pd = d * w / sum(pw)
        safe = p.replace("{", "(").replace("}", ")")
        events.append(f"Dialogue: 0,{ts(t0)},{ts(t0 + pd)},Default,,0,0,0,,{safe}")
        t0 += pd

with open("out/subs.ass", "w", encoding="utf-8") as f:
    f.write(f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font},64,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,4,2,2,80,80,330,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""" + "\n".join(events) + "\n")

# ---- 3. One clip per scene: blurred background + slowly zooming image ----
fg_y = (H - 1080) // 2 - 120   # image slightly above centre, room for subtitles below
clips = []
for i, (img, dur) in enumerate(zip(images, scene_durs), 1):
    frames = max(1, round(dur * FPS))
    out = f"out/clip_{i:02d}.mp4"
    fc = (
        f"[1:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
        f"boxblur=25:3,eq=brightness=-0.08,setsar=1[bg];"
        f"[0:v]scale=2160:2160,zoompan=z='min(zoom+0.0006,1.12)':d={frames}:"
        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1080:fps={FPS}[fg];"
        f"[bg][fg]overlay=0:{fg_y}:shortest=1,format=yuv420p[v]"
    )
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", img,
        "-loop", "1", "-framerate", str(FPS), "-t", f"{frames / FPS:.3f}", "-i", img,
        "-filter_complex", fc, "-map", "[v]", "-frames:v", str(frames), "-r", str(FPS),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", out,
    ], check=True)
    clips.append(out)
    print(f"Clip {i}/{n} done")

#
