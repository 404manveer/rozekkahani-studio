"""
Builds the final vertical video (out/final.mp4) from:
  out/voice.wav + out/scene_01.jpg, scene_02.jpg, ... + the story script.
Every picture gets its own camera move (zoom in / zoom out / pan / push to the face),
and pictures are joined with short transitions (dissolve, slide, light bloom, zoom).
Portrait (9:16) pictures fill the screen; square pictures sit on a blurred background.
No subtitles.
"""
import glob, json, os, re, subprocess, sys

W, H, FPS = 1080, 1920, 30
XF = 9  # transition length in frames (0.3 s)

payload = json.loads(os.environ.get("PAYLOAD") or "{}")
script = payload.get("script") or ""
clean = re.sub(r"[*#_]+", "", script)


def field(name):
    m = re.search(rf"^\s*{name}\s*:\s*(.+)$", clean, re.M | re.I)
    return m.group(1).strip() if m else ""


def probe(args, path):
    return subprocess.check_output(["ffprobe", "-v", "error", *args, "-of", "default=nw=1:nk=1", path]).decode().strip()


narrations = [t.strip() for t in re.findall(r"^\s*Narration\s*:\s*(.+)$", clean, re.M | re.I)]
images = sorted(glob.glob("out/scene_*.jpg"))
if not narrations or not images:
    sys.exit("Missing narration or images")
n = min(len(narrations), len(images))
images = images[:n]

# ---- 1. Timing: split the voiceover length across pictures by text length ----
audio_dur = float(probe(["-show_entries", "format=duration"], "out/voice.wav"))

# Same spoken order as voice.py: HOOK, every Narration, ENDING
segments = []  # (text, picture_index)
hook, ending = field("HOOK"), field("ENDING")
if hook:
    segments.append((hook, 0))
for k, t in enumerate(narrations):
    segments.append((t, min(k, n - 1)))
if ending:
    segments.append((ending, n - 1))

weights = [len(t) + 8 for t, _ in segments]  # +8 = pause between sentences
seg_durs = [audio_dur * w / sum(weights) for w in weights]
durs = [0.0] * n
for (_, si), d in zip(segments, seg_durs):
    durs[si] += d
durs[-1] += 0.5  # small tail so the last word is never cut
frames = [max(XF + 6, round(d * FPS)) for d in durs]  # on-screen frames per picture
print(f"Audio {audio_dur:.1f}s, {n} pictures: " + ", ".join(f"{d:.1f}s" for d in durs))

# ---- 2. One clip per picture, each with its own camera move ----
def camera(kind, F):
    """zoompan expressions (z, x, y) for a move lasting F frames."""
    cx, cy = "iw/2-iw/zoom/2", "ih/2-ih/zoom/2"
    t = f"on/{F}"
    moves = [
        (f"1+0.14*{t}", cx, cy),                                  # slow push in
        (f"1.14-0.14*{t}", cx, cy),                               # slow pull out
        ("1.16", f"(iw-iw/zoom)*{t}", cy),                        # pan left to right
        ("1.16", f"(iw-iw/zoom)*(1-{t})", cy),                    # pan right to left
        (f"1+0.18*{t}", cx, f"(ih-ih/zoom)*(0.30-0.10*{t})"),     # push in toward the upper part (faces)
        ("1.15", cx, f"(ih-ih/zoom)*(1-{t})"),                    # tilt downward
    ]
    return moves[kind % len(moves)]


clips = []
for i, (img, fr) in enumerate(zip(images, frames)):
    tot = fr + (XF if i < n - 1 else 0)  # clips overlap by XF frames for the transition
    out = f"out/clip_{i + 1:02d}.mp4"
    iw, ih = [int(x) for x in probe(["-select_streams", "v:0", "-show_entries", "stream=width,height"], img).split()]
    z, x, y = camera(i, tot)
    if ih / iw > 1.3:  # portrait picture: fills the whole screen
        fc = (f"[0:v]scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},"
              f"zoompan=z='{z}':x='{x}':y='{y}':d={tot}:s={W}x{H}:fps={FPS},setsar=1,format=yuv420p[v]")
        inputs = ["-i", img]
    else:  # square picture: centred on a blurred copy of itself
        fg_y = (H - 1080) // 2
        fc = (f"[1:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
              f"boxblur=25:3,eq=brightness=-0.08,setsar=1[bg];"
              f"[0:v]scale=2160:2160,zoompan=z='{z}':x='{x}':y='{y}':d={tot}:s=1080x1080:fps={FPS}[fg];"
              f"[bg][fg]overlay=0:{fg_y}:shortest=1,setsar=1,format=yuv420p[v]")
        inputs = ["-i", img, "-loop", "1", "-framerate", str(FPS), "-t", f"{tot / FPS:.3f}", "-i", img]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", fc,
                    "-map", "[v]", "-frames:v", str(tot), "-r", str(FPS),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", out], check=True)
    clips.append(out)
    print(f"Clip {i + 1}/{n} done")

# ---- 3. Join the clips with transitions, add the voiceover ----
TRANSITIONS = ["fade", "fade", "slideleft", "fade", "fadewhite", "fade", "zoomin", "fade", "wipeleft", "fade"]
inputs = []
for c in clips:
    inputs += ["-i", c]
inputs += ["-i", "out/voice.wav"]

if n == 1:
    graph, last = "[0:v]null[vout]", "vout"
else:
    parts, prev, cum = [], "0:v", 0
    for k in range(n - 1):
        cum += frames[k]
        label = f"x{k}"
        parts.append(f"[{prev}][{k + 1}:v]xfade=transition={TRANSITIONS[k % len(TRANSITIONS)]}:"
                     f"duration={XF / FPS:.3f}:offset={cum / FPS:.3f}[{label}]")
        prev = label
    graph, last = ";".join(parts), prev


def final(crf):
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", *inputs,
        "-filter_complex", graph, "-map", f"[{last}]" if n > 1 else "[vout]", "-map", f"{n}:a",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
        "-shortest", "-use_editlist", "0", "-movflags", "+faststart", "out/final.mp4",
    ], check=True)


final(22)
size_mb = os.path.getsize("out/final.mp4") / 1e6
if size_mb > 48:  # Telegram bots can send max 50 MB
    print(f"{size_mb:.1f} MB is too big, re-encoding smaller")
    final(28)

# ---- 4. Facebook Reels must be 3-90 seconds ----
video_dur = float(probe(["-show_entries", "format=duration"], "out/final.mp4"))
print(f"Saved out/final.mp4 ({os.path.getsize('out/final.mp4') / 1e6:.1f} MB, {video_dur:.1f}s)")
if video_dur > 90:
    sys.exit(f"Video is {video_dur:.0f}s. Facebook Reels must be 90 seconds or less. "
             "Use Edit to shorten the story, then approve again.")
