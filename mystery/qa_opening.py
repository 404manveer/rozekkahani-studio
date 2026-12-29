"""Measures the first ten seconds of the FINISHED film, where most viewers leave. usage: qa_opening.py film.mp4 [timeline.json] -> JSON, exit 0 good, 1 weak

It measures what a viewer gets, not whether he likes it: light on the first picture, how often the picture really changes, how long
it stands still, and when the first word is heard."""
import json
import os
import subprocess
import sys

import cv2
import numpy as np

try:
    import qa_sound
except ImportError:
    from mystery import qa_sound

GOOD = {"first_picture_light": 14, "pictures": 4, "longest_picture": 4.0, "still": 1.0, "first_word": .5}


def measure(film, seconds=10.0, timeline=None):
    video = cv2.VideoCapture(film)
    fps, last, light, cuts, still, longest = video.get(cv2.CAP_PROP_FPS) or 30, None, None, [0.0], 0.0, 0.0
    for n in range(int(seconds * fps)):
        ok, frame = video.read()
        if not ok:
            break
        small = cv2.cvtColor(cv2.resize(frame, (54, 96), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.float32)
        light = float(small.mean()) if n == 0 else light
        if last is not None:
            change = float(np.abs(small - last).mean())
            if change > 9 and n / fps - cuts[-1] > .5:      # a new picture, not a movement inside it
                cuts.append(round(n / fps, 2))
            still = 0.0 if change > .12 else still + 1 / fps
            longest = max(longest, still)
        last = small
    if timeline:                                            # the first line that can really be heard, not the first one that was planned
        folder = os.path.dirname(os.path.abspath(timeline))
        sound = qa_sound.sound_of(film)
        clips = sorted((c for s in json.load(open(timeline)) for c in s["clips"] if c["t"] < seconds), key=lambda c: c["t"])
        word = next((c["t"] for c in clips if os.path.exists(os.path.join(folder, c["f"])) and len(sound) and qa_sound.likeness(sound, qa_sound.clip(os.path.join(folder, c["f"])), c["t"]) >= qa_sound.HEARD), seconds)
    else:                                                   # only an estimate from loudness: it cannot tell a voice from other sounds
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", film, "-t", str(seconds), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True).stdout
        x = np.frombuffer(raw, np.int16).astype(np.float32)
        level = np.sqrt((x[:len(x) // 800 * 800].reshape(-1, 800) ** 2).mean(1)) if len(x) >= 800 else np.zeros(1)
        word = round(float(np.argmax(level > .35 * level.max())) * .05, 2) if level.max() > 330 else seconds      # below -40 dB nobody hears anything
    ends = cuts[1:] + [min(seconds, n / fps)]
    got = dict(first_picture_light=round(light or 0, 1), pictures=len(cuts), cuts=cuts, longest_picture=round(max(b - a for a, b in zip(cuts, ends)), 2), still=round(longest, 2), first_word=round(word, 2))
    weak = [k for k, most in GOOD.items() if (got[k] < most if k in ("first_picture_light", "pictures") else got[k] > most)]
    return dict(got, weak=weak)


if __name__ == "__main__":
    result = measure(sys.argv[1], timeline=sys.argv[2] if len(sys.argv) > 2 else None)
    print(json.dumps(result))
    sys.exit(bool(result["weak"]))
