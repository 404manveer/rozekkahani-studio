#!/usr/bin/env bash
# run_v2.sh REPORT.json PICTURE_DIR STORY_ONLY.mp4 OUTRO.mp4 : makes PICTURE_DIR/v2/v2_final.mp4 or fails. Used by the live job AND by the test job "V2 test", so what is tested is what runs.
set -e
R="$1"; D="$2"; S="$3"; O="$4"; HERE=$(dirname "$0"); mkdir -p "$D/v2"
test -f components/magical-night-outro/append_outro.py || { echo "project files are missing (was the workspace wiped?)"; exit 1; }      # row 42
[ "$SKIP_INSTALL" = 1 ] || { sudo apt-get install -y -qq libxi6 libxxf86vm1 libxfixes3 libxrender1 libxkbcommon0 libsm6 libgomp1 >/dev/null; python3 -m venv v2env; v2env/bin/pip install -q -r "$HERE/requirements.txt"; }
PY=v2env/bin/python; [ -x $PY ] || PY=python3
$PY "$HERE/engine/v2_assemble.py" "$R" "$D" "$S" "$D/v2"
jq -r '"V2: \(.overall), \(.shots|length) shots, \(.plain_shots) without V2 light, boxes missing in \([.shots[]|select(.boxes!="gemini")]|length)"' "$D/v2/v2_report.json" | tee "$D/v2/summary.txt"
if [ "$(jq -r .overall "$D/v2/v2_report.json")" = "FAIL" ]; then echo "V2 failed its own QA"; exit 1; fi
python3 components/magical-night-outro/append_outro.py "$D/v2/v2_story.mp4" "$O" "$D/v2/v2_final.mp4"
