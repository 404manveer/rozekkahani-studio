"""Offline Hindi articulation test; identical non-story test phrase for every setting."""
import os
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

sys.path.insert(0, os.environ.get("ENGINE_DIR", str(Path(__file__).resolve().parents[1] / "engine")))
from pipeline import tts
from pronounce import say

# A pronunciation exercise, not a story or production script.
PHRASE = "पहले शहर की बहन ने पूछा, छह रुपये या पंद्रह रुपये? सही शब्द स्पष्ट बोलिए।"

def main(out):
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    for tag, voice, speed, corrected in (
        ("A", "hm_omega", 1.13, False),
        ("B", "hm_omega", 1.13, True),
        ("C", "hm_omega", .98, True),
        ("D", "hf_alpha", .98, True),
    ):
        path = folder / (tag + ".wav")
        if corrected:
            say(PHRASE, str(path), voice, speed, strict=True)
        else:
            tts.kokoro(PHRASE, str(path), voice=voice, speed=speed, lang="hi")
        clip, sr = sf.read(path)
        if sr <= 0 or not np.isfinite(clip).all() or len(clip) < sr or np.max(np.abs(clip)) < .01:
            raise RuntimeError("voice sample silent or invalid")
        peak = np.max(np.abs(clip))
        sf.write(path, clip * min(.8 / peak, 3), sr)

if __name__ == "__main__":
    main(sys.argv[1])
