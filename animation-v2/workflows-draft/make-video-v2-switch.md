# Step 4 - the V2 switch

Status: the step is in `.github/workflows/make-video.yml` on main (owner approved the sample reel on 2026-12-25). It does nothing until the variable `USE_V2` is `true`. The workflow is locked to one exact commit of this branch (`V2_COMMIT`), so new experiments here never reach live videos by themselves.

## What it does when switched on
After the normal engine video (and closing card) is made, the same story is also built with V2. Then:

| V2 result | What goes to Telegram |
|---|---|
| every shot PASS or UNVERIFIED and no shot fell back | the V2 video (the current-engine video is kept 3 days in the run's `v2-report` artifact) |
| any shot FAILED at every light level, or the V2 step crashed | the **current engine video only**, with a line "V2 failed its own QA, current engine used" (never an unchecked V2 video) |

In the first phase a V2 video is always added to `out/needs_review.txt`, so **it is never auto-posted**: the 5-minute auto-post only runs when that file is empty, and you must tap Post yourself. When you trust it, remove that one line.

## How to switch it on / off (after approval)
GitHub -> repo Settings -> Secrets and variables -> Actions -> **Variables** -> New variable `USE_V2` = `true`.
Off again: delete the variable (or set it to anything else). Default = unset = OFF.

