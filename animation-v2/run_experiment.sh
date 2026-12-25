#!/usr/bin/env bash
# Animation V2 experiment, end to end on one picture. Nothing here touches production.
# usage: ./run_experiment.sh <picture.png> <character_mask.png> <outdir> [seconds]
set -euo pipefail
PIC="$1"; MASK="$2"; OUT="$3"; SEC="${4:-8}"; HERE="$(cd "$(dirname "$0")" && pwd)"; mkdir -p "$OUT"
python3 "$HERE/blender/export_assets.py" "$PIC" "$MASK" "$OUT/assets"                                  # 1. cut the picture into layers + depth proxy
FRAME0=0 python3 "$HERE/blender/light_pass.py" "$OUT/assets" "$OUT/passes" "$SEC" 10                    # 2. Blender: soft shadows, sun through window, fog shafts (10 fps; engine blends between frames)
BL_DIR="$OUT/passes" python3 "$HERE/engine/render_step1.py" "$PIC" "$MASK" "$OUT/final.mp4" "$SEC"      # 3. 2.5D engine: wind, particles, bloom, AO + the Blender light
