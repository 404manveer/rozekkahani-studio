# Step 4 - the V2 switch (DRAFT, not applied anywhere)

Status: **written, not active.** The daily flow (`.github/workflows/make-video.yml`) is NOT changed. AGENTS.md says it changes only after the owner approves a corrected sample, so this stays here until you have looked at the A/B test and said yes.

## What it does when switched on
After the normal engine video (and closing card) is made, the same story is also built with V2. Then:

| V2 result | What goes to Telegram |
|---|---|
| every shot PASS or UNVERIFIED and no shot fell back | the V2 video, with the current video attached as "A" for comparison |
| any shot FAILED at every light level, or the V2 step crashed | the **current engine video only**, with a line "V2 failed its own QA, current engine used" (never an unchecked V2 video) |

In the first phase a V2 video is always added to `out/needs_review.txt`, so **it is never auto-posted**: the 5-minute auto-post only runs when that file is empty, and you must tap Post yourself. When you trust it, remove that one line.

## How to switch it on / off (after approval)
GitHub -> repo Settings -> Secrets and variables -> Actions -> **Variables** -> New variable `USE_V2` = `true`.
Off again: delete the variable (or set it to anything else). Default = unset = OFF.

## The steps to paste into `make-video.yml` (after "Add the permanent closing card", before "Make a small preview")
```yaml
      - name: V2 (experiment, only when variable USE_V2 = true)
        id: v2
        if: vars.USE_V2 == 'true' && hashFiles('out/final.mp4') != ''
        continue-on-error: true
        env:
          GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
        run: |
          git fetch -q origin experiment/animation-v2 && git worktree add -q v2src FETCH_HEAD
          sudo apt-get install -y -qq libxi6 libxxf86vm1 libxfixes3 libxrender1 libxkbcommon0 libsm6 libgomp1
          python3 -m venv v2env && v2env/bin/pip install -q -r v2src/animation-v2/requirements.txt
          mkdir -p out/v2
          SRC=out/story_only.mp4; [ -f "$SRC" ] || SRC=out/final.mp4
          v2env/bin/python v2src/animation-v2/engine/v2_assemble.py out/final.mp4.report.json out "$SRC" out/v2
          python3 components/magical-night-outro/append_outro.py out/v2/v2_story.mp4 out/outro.mp4 out/v2/v2_final.mp4
          # the V2 report decides
          [ "$(jq -r .overall out/v2/v2_report.json)" = "FAIL" ] && { echo "V2 failed its own QA" ; exit 1; }
          [ "$(jq '[.shots[]|select(.mode!="v2")]|length' out/v2/v2_report.json)" != "0" ] && { echo "a shot fell back"; exit 1; }
          cp out/final.mp4 out/final_current.mp4 && cp out/v2/v2_final.mp4 out/final.mp4
          echo "V2 video used (owner must tap Post): not auto-posted" >> out/needs_review.txt

      - name: V2 note
        if: vars.USE_V2 == 'true' && steps.v2.outcome == 'failure'
        run: echo "V2 failed its own QA or crashed: the current engine video is used" >> out/needs_review.txt
```
Notes for whoever applies it:
- `out/final.mp4` is replaced by the V2 video only when V2 passed; otherwise it is untouched, so the rest of the flow (preview, Post button, auto-post rule) keeps working exactly as today.
- The steps run V2 for every shot (about 2 minutes per shot on the 2-core runner, estimate from tests), so a story adds roughly 30 minutes. Check GitHub free minutes first.
- Rollback = delete the variable. Nothing else to undo.
