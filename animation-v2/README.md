# Animation V2 (experiment branch `experiment/animation-v2`)

Goal: make the Reels feel alive and cinematic, for ₹0, without breaking the working daily flow.
**Production uses this folder only when the repo variable `USE_V2` is `true`, and only the exact commit written as `V2_COMMIT` in `make-video.yml`.** New work here never reaches live videos by itself.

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

## Step 2 - automatic version (experiment branch only, nothing is published)

One command per picture: `python3 engine/run_auto.py <picture.png> <character_mask.png> <boxes.json> <seconds> <outdir>`

| Step | What happens | Where it stands |
|---|---|---|
| Boxes | `engine/find_boxes.py` asks Gemini (free key already used by the story writer) for rough boxes of characters, hanging cloth and the window. `examples/` has hand-written stand-ins. | **UNVERIFIED**: never run against the real API (no key in the sandbox) |
| Masks | `engine/auto_regions.py`: SAM cuts each box to real pixels, then window, light direction, glass and depth are derived | Tested on 2 pictures with hand-written boxes |
| Light | Blender renders only **2 key frames** per shot (about 22 s); the engine loops and blends them | Shop picture: 2 keys looked close to the 80-frame version, with weaker wall sun patches |
| Baseline | Same picture, camera only (`NOFX=1`), for fair comparison | works |
| QA | `engine/qa_v2.py` checks the real rendered video: broken frames, character unchanged, halo, washed-out light, steady wall light, cloth motion vs surroundings, window and cloth found, Blender passes | Shop approved v7 = PASS, camera-only = FAIL, black frames = FAIL |
| Retry | If the QA says FAIL the light is lowered (3 levels) and rendered again | Picture 2 (bright window): level 1 and 2 FAIL, level 3 passed the light check |
| Result | `RESULT_needs_owner_review.mp4` + `report.json`. If every level fails, nothing is produced and a human decides | never publishes |

Honest limits: tested on two pictures only; picture 2 was a video frame with blurred bars, not a production picture; depth is a simple plane model (cloths slightly in front of the wall, floor ramp, characters), not a trained depth model; QA limits are provisional (calibrated on 4 videos); wall sun patches are weaker than in the hand-tuned version; windows on the top or bottom edge are not supported; time for one picture is about 2 minutes on 2 CPU cores, so a story of about 15 shots is roughly 30-35 minutes (estimate, not measured).

## Step 3 - A/B test and Step 4 - the switch

- `engine/v2_assemble.py` takes the story the CURRENT engine already made (same pictures, same narration and timing from its report) and rebuilds it shot by shot with V2, crossfaded like the current engine. A shot whose V2 failed QA at every level becomes a plain camera-move clip and is marked, never an unchecked V2 clip.
- `workflows-draft/v2-test.yml` = manual workflow "V2 test (A/B)": runs the current engine (A) and V2 (B) on one story and sends BOTH previews, a per-shot verdict and a picture of the detected regions to the owner's Telegram only. Read-only permissions; no Worker, Facebook or Instagram. It must sit on `main` to get a Run button, the V2 code is taken from this branch. Use `pictures = examples` for a test that costs no Cloudflare image quota.
- `workflows-draft/make-video-v2-switch.md` = how the OFF-by-default switch in the daily flow works (variable `USE_V2`). V2 results are never auto-posted in the first phase.

