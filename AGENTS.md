# AGENTS.md — Roz Ek Kahani production rules (read this first)

This repo makes a daily Hindi kids' cartoon Reel. The owner approves every post on Telegram. Free-tier only; never add paid services without approval.

## Before you touch scripts, prompts, animation or QA
1. Read `skills/video-director/SKILL.md` and the rule file for your area (`skills/video-director/rules/`).
2. Presets and schemas are code inputs: `skills/video-director/presets/*.json`, `schemas/*.json`, `director/lexicon.json`. Change them, do not bypass them.
3. Run `python -m pytest tests -q`. Every confirmed production mistake gets a general rule + a test (not a one-story patch).

## Pipeline and who enforces what
- Worker (`deploy/worker-next.js`, Cloudflare): writes the story, Telegram approval, starts GitHub Actions.
- Gate 1 `python -m director.plan` + `python -m director.validate_plan` — stops before any picture if the plan is wrong.
- Pictures `scripts/images.py` (Cloudflare Workers AI) then Gate 2 `python -m director.image_loop` (vision check, redraw failed only, hard limits).
- Engine (`engine2.zip` + `engine_patch/`): animation and HyperFrames render. Objects are never animated.
- Gate 4 `qa_video.py` inspects the REAL rendered frames. PASS / FAIL / UNVERIFIED only.

## Hard rules
- Never publish when a mandatory check FAILs. Critical UNVERIFIED = ask the human.
- Never claim a feature works unless it was run and the output was inspected.
- No sound effects on scene changes. The ending is the permanent `magical-night-outro` (components/magical-night-outro, see skills/video-director/rules/branding.md): rendered separately and cross-faded after the story. Only the page name is on screen; the closing line is audio only; no whoosh; never drawn by Gemini; do not change it without the owner's approval. `qa_video.py` checks it on the real video.
- Secrets (BOT_TOKEN, GEMINI_API_KEY, CF_API_TOKEN, GITHUB_TOKEN) never go in logs, files or reports.
- Daily production flow (`.github/workflows/make-video.yml`) changes only after the owner approves a corrected sample. Keep the rollback (previous workflow file) in git history.

## Character library (added 2026-12-23)
- Read `skills/character-asset-manager/SKILL.md` before choosing, creating or saving any character or reusable asset.
- `python -m assetlib.cli validate` must PASS (runs in CI). Registry: `library/registry.json`. Never mark an asset approved by hand; use `assetlib.grow.add_asset`.
- Seed characters Rohan (BOY_BASE_001) and Chhotu (DOG_BASE_001) are `candidate` until their approved reference images are added and verified.


## Mistakes log (mandatory, added 2026-12-25)
- Before making, changing or reviewing any video, read MISTAKES_AND_FIXES.md (repo root) and run its pre-render check.
- - Whenever a mistake is found (in a render, a post, a workflow, a rule or a process), add one row to MISTAKES_AND_FIXES.md in the same change as the fix: what went wrong, why, the fix, and how to check it next time.
  - - A mistake is closed only after the fix was checked on a real rendered frame or a real post, never just because the code ran. Where possible also add the general rule + test required above.
    - 
