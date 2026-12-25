# Animation V2 (experiment branch `experiment/animation-v2`)

Goal: make the Reels feel alive and cinematic, for ₹0, without breaking the working daily flow.
**Nothing in this folder is used by production.** The daily pipeline (`make-video.yml`, `make.py`, engine2) is untouched.

**Always read `MISTAKES_AND_FIXES.md` before making a new video, and add a row there whenever something goes wrong.**

## What is here
| folder | what it does |
|---|---|
| `engine/render_step1.py` | the 2.5D engine for ONE picture: wind on cloth, soft shadows, GTAO ambient occlusion, flow-map particles, light shafts, emissive + bloom, floor reflection, procedural textures, soft alpha masks. Plain OpenCV/NumPy, runs on CPU. |
| `engine/matte.py` | soft alpha matte (guided filter) + edge colour clean-up |
| `engine/regions.py` | hand-marked cloth / window outlines for the tailor-shop benchmark picture (later: automatic) |
| `blender/export_assets.py` | cuts the picture into layers (wall, tailor, cloths) and writes a hand-made depth proxy |
| `blender/light_pass.py` | headless Blender (Cycles, CPU): builds a tiny 3D set, a sun through a window with pane openings, a thin fog; renders ONLY the light (surface pass + fog pass). The engine multiplies/adds those onto the clean cartoon colours. |
| `run_experiment.sh` | runs the three steps end to end |
| `workflows-draft/` | draft GitHub Actions file (not active) |

## Why Blender only renders light
The cartoon colours stay exactly as the image model drew them (no 3D "plastic" look). Blender is used for what it does best:
true soft shadows, sunlight through a window frame, and volumetric shafts. Cost on a 2-core CPU: about 9 seconds per frame for both passes at low resolution
(80 frames for 8 s at 10 fps, about 12 minutes); the engine blends between frames.

## Honest limits (as of this commit)
- Depth is a hand-drawn proxy for the benchmark picture. A trained depth model (Depth Anything V2 **Small**, Apache-2.0) could not be downloaded in the test workspace; the large ones are non-commercial and must not be used.
- Cloth / window outlines are hand-marked. Automatic masks are step 3.
- No mouth movement or sound yet (step 2).
- Not yet compared against the real current engine (Version A baseline).
- Tested on one picture only.
- Floor reflection is almost invisible in this composition (the picture is cropped at the feet).

## Rules
- Free tools only. No paid APIs. Blender is GPL: used as a tool, no Blender code or assets are redistributed.
- Never publish an output automatically from this experiment; the owner reviews every render.
