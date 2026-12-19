"""
Builds the final vertical video (out/final.mp4) from:
  out/voice.wav + out/scene_01.jpg, scene_02.jpg, ... + the story script.
Each scene: square image with slow zoom, on a blurred 9:16 background.
No subtitles.
"""
import glob, json, os, re, subprocess, sys

W, H, FPS = 1080, 1920, 30

payload = json.loads(os.environ.get("PAYLOAD") or "{}")
script = payload.get("script") or ""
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

# ---- 2. One clip per scene: blurred background + slowly zooming image ----
fg_y = (H - 1080) // 2   # image centred vertically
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
# ---- 3. Join clips + voiceover (audio in Facebook's format: AAC, stereo, 48 kHz) ----
with open("out/clips.txt", "w") as f:
    f.writelines(f"file '{os.path.basename(c)}'\n" for c in clips)

def final(crf):
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", "out/clips.txt",
        "-i", "out/voice.wav",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
        "-shortest", "-use_editlist", "0", "-movflags", "+faststart", "out/final.mp4",
    ], check=True)

final(22)
size_mb = os.path.getsize("out/final.mp4") / 1e6
if size_mb > 48:   # Telegram bots can send max 50 MB
    print(f"{size_mb:.1f} MB is too big, re-encoding smaller")
    final(28)

# ---- 4. Facebook Reels must be 3–90 seconds ----
video_dur = float(subprocess.check_output([
    "ffprobe", "-v", "error", "-show_entries", "format=duration",
    "-of", "default=nw=1:nk=1", "out/final.mp4"]).decode().strip())
print(f"Saved out/final.mp4 ({os.path.getsize('out/final.mp4') / 1e6:.1f} MB, {video_dur:.1f}s)")
if video_dur > 90:
    sys.exit(f"Video is {video_dur:.0f}s. Facebook Reels must be 90 seconds or less. "
             "Use Edit to shorten the story, then approve again.")
if size_mb > 48:   # Telegram bots can send max 50 MB
    print(f"{size_mb:.1f} MB is too big, re-encoding smaller")
    final(28)
print(f"Saved out/final.mp4 ({os.path.getsize('out/final.mp4') / 1e6:.1f} MB)")
