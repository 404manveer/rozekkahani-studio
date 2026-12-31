"""Merge deterministic director metadata into the already-narrated morning input.
Never replace the approved narration, audio references or measured durations.
"""
import json
from pathlib import Path
import sys
from .gacrux import validate_wav


def attach(story_file, plan_file):
    story_file = Path(story_file)
    story = json.loads(story_file.read_text(encoding="utf-8"))
    plan = json.loads(Path(plan_file).read_text(encoding="utf-8"))
    if len(story["shots"]) != len(plan["shots"]):
        raise SystemExit("Director shot count differs from approved narration")
    for i, (shot, visual) in enumerate(zip(story["shots"], plan["shots"])):
        shot["transition"] = visual["transition"]
        shot["expect_animals"] = sum(c["kind"] == "animal" for c in visual["characters"])
        if story.get("tts") == "none":
            audio = story_file.parent / shot["audio"]
            duration = validate_wav(audio.read_bytes())
            # Keep the existing schema field for director warnings; identify the source.
            visual["timing"]["est_seconds"] = round(max(float(shot.get("seconds") or 0), (.35 if i == 0 else .6) + duration + 1.15, 3.0), 3)
            if story.get("preview_quality") == "tight-v1":
                from .narration_timing import span_seconds
                visual["timing"]["est_seconds"] = round(span_seconds(duration, i == 0),3)
            visual["timing"]["audio_seconds"] = round(duration, 3)
            visual["timing"]["source"] = "measured_narration"
    plan_file = Path(plan_file)
    plan_tmp = plan_file.with_suffix(".tmp")
    plan_tmp.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    plan_tmp.replace(plan_file)
    temp = story_file.with_suffix(".tmp")
    temp.write_text(json.dumps(story, ensure_ascii=False), encoding="utf-8")
    temp.replace(story_file)


if __name__ == "__main__":
    attach(*sys.argv[1:])
