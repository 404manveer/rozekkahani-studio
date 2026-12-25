#!/usr/bin/env bash
# story.json workdir -> workdir/story.mp4 (no ending card yet). Needs ENGINE_DIR (for the Hindi voice) and ROZ_MODELS.
set -e
S=$(realpath "$1"); mkdir -p "$2"; W=$(realpath "$2"); cd "$(dirname "$0")"
python3 check.py "$S"
SP=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1])).get('custom',''))" "$S")
if [ -n "$SP" ]; then
  cp special/$SP/*.py "$W/"; cp "$S" "$W/story.json"; cd "$W"; python3 voice.py; python3 sound.py; python3 film.py full story.mp4
else
  python3 voices.py "$S" "$W"; python3 sound.py "$S" "$W"; python3 engine.py full "$S" "$W/timeline.json" "$W/mix.wav" "$W/story.mp4"
fi
