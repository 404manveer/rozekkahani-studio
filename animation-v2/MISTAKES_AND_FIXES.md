# Mistakes and fixes (read this BEFORE every new video / render)

Rule: every time something goes wrong, add one row here in the same commit as the fix: what went wrong, why, the fix, and how to check it next time.
A row is only closed when the fix was checked on a real rendered frame or a real post, not just because the code ran.

## Before you render: 8-point check
1. Compare the result with the ORIGINAL picture side by side (zoomed crops), not only with the previous version.
2. Look for: pale fringe around the character, speckled or dirty wall, washed-out colours, lost ink outlines, cut-off objects, odd rectangles.
3. Moving things (cloth, character) must not get extra white light; still things must have steady light (no sweeping bands).
4. The camera-only baseline must be the clean original plate (no textures, no AO), otherwise every comparison number is wrong.
5. Check there are no NaN or black pixels in the video (count frames whose max pixel is near 0).
6. Run the engine in a quick 1 second test first; only then the full render.
7. Memory: never load several full videos at once. Read frame by frame and keep only region averages.
8. Never say "done" because the script finished. Say what was seen on frames, and what was NOT checked.

## Log
| # | What went wrong | Why | Fix | How to check next time |
|---|---|---|---|---|
| 1 | Instagram refused the new-ending video (error 2207076) | Facebook accepted the full file but Instagram rejected its audio track (inferred: tests without audio passed, with audio failed) | Make a 720p H.264 copy and rebuild the audio clean (WAV round-trip, trimmed to the video length, AAC 128k) before posting | After any change to the ending or audio, post a test to Instagram only. NOTE: the daily flow (`post-video.yml`) still lacks this conversion |
| 2 | Black / broken pixels in a render | A formula `exp(-(x)**2 % 1e9)`: operator precedence turned a negative number into a huge positive one, exp() overflowed to infinity, inf*0 gave NaN | Remove the `% 1e9`; write formulas with explicit brackets | Look for NumPy "invalid value" warnings; count black pixels per frame; test any new formula on a small array first |
| 3 | Moving cloths looked washed out / bleached | Light was ADDED as white on top of already-lit cloth, plus fold shading too strong | Light mostly multiplies (keeps colour); cloth gets only 20% of extra light; fold shading limited to +-5% | Crop the cloth at the same moment in the original and the new frame |
| 4 | Still objects looked like light was "flowing" over them | A drifting leaf pattern, a sweeping shimmer band and a sweeping cloud-shadow band moved across the whole room | Removed the sweeping effects; sun patches from Blender are steady; cloud band fixed in place and only breathes slowly | Measure brightness of still regions over time (std); it should be near 0 |
| 5 | Wall looked dirty / blotchy, cloths looked noisy | Grain and weave noise far too strong (1.6%, noise on cloth) | Grain 0.6%, cloth weave 1.8% sine only, no noise on cloth | Zoom at 100% against the original; the clean cartoon look must stay |
| 6 | Grainy rectangle around the orange cloth | My hand-drawn outline contained bare wall; texture then speckled that wall | Keep only pixels that really differ from the painted-out wall (`diff > 14`, close, biggest piece, fill holes) | Print outline px vs real px per cloth; look at the crop |
| 7 | Cloths lost their dark outline | Edge-colour clean-up replaced edge pixels with interior colour | For outlined cartoon objects use the original pixels; only feather the alpha | Zoom on cloth edges |
| 8 | Pink fringe around the tailor | Guided-filter matte alone keeps background colour in soft edge pixels | Matte + colour decontamination (`matte.py`); test on a light and a dark background after shifting 6 px | Composite the character over magenta / dark and look |
| 9 | Stool leg cut off (grey strip) | Early clean-up zeroed the mask for x<150 at the bottom-left, slicing the leg | Cut only x<128 | Look at every hard-coded cut line on a crop |
| 10 | Wrong depth polygon caused a hard grey stripe on the floor | Hand-drawn polygon was 40 px too wide | Shrunk polygon and blurred depth (sigma 5) | Show the AO map and look for straight edges |
| 11 | Camera-only baseline was not clean | Textures were baked into the plate used by the baseline | Keep `plate_clean` for NOFX renders | Baseline frame must equal the original plus camera move only |
| 12 | Analysis script killed (out of memory) | Loaded three full 1080x1920 videos into memory | Stream frames and keep only region means | Watch memory when the job holds whole videos |
| 13 | Blender passes blown out to white, no shaft shapes | Area light too strong and too big and too near: smears window bars; fill light also scattered in the fog | Use a SUN lamp through a window-pane opening wall; exposure per pass; hide the fill light for the fog pass; tune on ONE frame with stats (mean, p99) | Print mean/p5/p99 of each pass before rendering many frames |
| 14 | Early Cloudflare image quota maths wrong (earlier) | Multiplied steps by tiles | Cost per step is flat; confirm on the usage dashboard | Compare with the dashboard after one run |
| 15 | GitHub upload defaults to "commit directly to main" | The upload page pre-selects main | Always pick "Create a new branch" for experiments (or confirm the branch name shown before pressing commit) | Read the radio text before clicking commit |
| 16 | Typing in the "Run workflow" popup failed | Popup had not finished loading | Wait 4-5 seconds first | Take a screenshot before typing |
| 17 | Trained depth model could not be downloaded | The workspace blocks Hugging Face | Hand-made depth proxy, labelled as approximate; later run the model on GitHub Actions (Depth Anything V2 Small only: Apache-2.0; Base/Large are non-commercial) | State clearly in each render report that depth is hand-made |
| 18 | Automatic cloth masks failed (overlap 0.0-0.6 with my outline) using GrabCut, ink-bounded flood fill and colour rules | Cloth colours are close to the wall colour and the ink outlines have gaps, so every colour rule leaks | Box-prompted SAM (rembg `sam`, Apache-2.0): boxes from a vision model, SAM cuts the real pixels | Draw the contours on crops and LOOK; an overlap number against my own rough hand outline proves little |
| 19 | Process killed (out of memory) when asking SAM for each box separately | Every call re-encoded the picture (peak ~4 GB, memory not given back) | `prepare_image` once, then `predict` per box (5 boxes in 12 s) | Watch peak memory (`ru_maxrss`) when a heavy model is called in a loop |
| 20 | Many numbers belonged to ONE picture (window panes, light side, depth planes, stool cut) | They were typed straight into the engine | Moved to `engine/regions.py` (hand default) + `REGIONS_JSON` override | After any refactor render the approved picture again and diff against the approved video (0 difference over 240 frames) |
| 21 | QA said PASS on a bleached picture | No brightness check, and comparing with the original is confused by camera movement | "No washed-out areas" check against a camera-only render of the same picture | Test every new gate on a known-bad video (black frames, camera-only, bright scene) before trusting it |
| 22 | Camera-only video passed "cloth moves" | The camera also moves cloth edges | Compare each cloth with the ring around it; median over cloths must be above 3x | Keep a camera-only video as a permanent negative test |
| 23 | Puppy lit like the wall, got bleached | Only the biggest character was kept in the mask | All characters come from boxes + SAM; components of at least 20% of the biggest are kept | Look at the character mask overlay: every character must be inside it |
| 24 | Light tuned on the dim tailor shop bleached a bright window scene (girl and puppy) | Fixed light strengths | Auto-exposure + a 3-level retry (strength 1.0 / 0.4 / 0.15) driven by the QA; still a human review at the end | Always try a second, different picture before calling a method general |
