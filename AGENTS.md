# AGENTS.md — Dadi Ki Kahani production rules (read this first)

This repo makes a daily Hindi kids' cartoon Reel. The owner approves every post on Telegram. Free-tier only; never add paid services without approval.

Quality first (owner, 2 Jan 2027): choose the highest-quality feasible model/decoder, visual and speech settings within free infrastructure. Do not trade perceived quality for shorter render time or smaller weights without owner approval. If free hardware cannot support the intended quality, hold or use the owner's local GPU option; never silently downgrade.

## Repository and README (owner, 30 Dec 2026)
- The repository holds code and rules only. No stories, scripts, sample or dummy stories. Stories and characters go in the private database.
- Every change updates the README section "Where we are now" (what runs, what changed, what was tested, what is next) in the same pull request.
- Before writing or changing any story rule, read `docs/STORY_STYLE.md`.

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
- Casting rule of the owner (27 Dec 2026), code `assetlib/cast.py`: a saved character that fits is REUSED; one that almost fits gets only other clothes or another age; if nobody fits, a NEW character is drawn, checked and kept. The same faces on different days are wanted (this replaces the older "unrelated stories get different looks").
- The pictures and the registry live in the private database, never in the repository (`assetlib/sync.sh pull|push`, code `assetlib/sync.py`; check: job `Character library check`). Test job: `Morning cast test` (Telegram only). `make-video.yml` uses them only after the owner approved the test video.


## Mistakes log (mandatory, added 2026-12-25)
- Before making, changing or reviewing any video, read MISTAKES_AND_FIXES.md (repo root) and run its pre-render check.
- - Whenever a mistake is found (in a render, a post, a workflow, a rule or a process), add one row to MISTAKES_AND_FIXES.md in the same change as the fix: what went wrong, why, the fix, and how to check it next time.
  - - A mistake is closed only after the fix was checked on a real rendered frame or a real post, never just because the code ran. Where possible also add the general rule + test required above.
    - 

## Evening mystery serial (owner's rules, 2026-12-25)
- Code: `mystery/`. Jobs: `.github/workflows/evening-reel.yml` (makes it, 5:30 PM India time) and `post-evening.yml` (posts it, 7:00 PM). Bot code: `deploy/worker-next.js`, commands `/evening on | off | now | skip`.
- The finished story decides the number of parts (owner, 29 Dec 2026; before: always 4 or 5). One part is a complete story. Every part must pass `python mystery/check.py story.json`: RETENTION-001 to 006 (hook, reveals, contrast, urgency, proof, clue, cliffhanger, at least 3 turning points), SCENE, SCARE and SAFE rules. A story that fails goes back to the writer and is never drawn.
- Scary is wanted; blood, wounds, gore, suicide and abuse are never allowed.
- The evening ending is `mystery/endcard.py` (red moon, next part, tomorrow 7 PM, follow). The Magical Night card stays for the morning stories only.
- A part counts as told only after it was really posted (`evening-state` branch). A reel that fails `mystery/qa_evening.py` waits for the owner's tap.
- Stories are written up to 5 evenings ahead (at most 2 parts a day, `episode.py ahead`), so a busy free Gemini cannot stop a reel. By hand: job `Write evening parts ahead`.
- Before changing anything here run `python -m pytest mystery/tests -q` and `node tests/test_worker_evening.mjs`.

## Posting (27 Dec 2026)
- The page is "Dadi Ki Kahani" (Facebook DadiKiKahaniPotli, YouTube @dadikiKahaniPotli). Hashtag #DadiKiKahani.
- Instagram refuses good files at random: `scripts/post_instagram.py` tries again with new containers. Test without publishing: job `Instagram diagnose`.
- YouTube: our own uploader `scripts/post_youtube.py` with the official YouTube Data API (secrets YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN; setup: `docs/YOUTUBE_SETUP.md`). No Buffer or other company. It uploads only to @dadikikahanipotli and never twice. Test: job `YouTube check` (login only, or a private video). One finished reel to YouTube only: job `Post YouTube only`. Serial titles get "| Part n/m" by themselves. Morning = made for kids, evening horror = not for kids. Public posts only while the repo variable YT_LIVE is `true` (the owner's on/off switch). Without the secrets YouTube is skipped.
- Instagram cover of an evening part: `scripts/cover.py` (a ghost shot or a shot with people, never the scare), because the first frame is black.
- The old page name must not appear anywhere. Job `Clean old page name` lists (and with "apply" changes) old Facebook texts.
- Morning: the bot writes the story at 5:00 AM (retries every 10 minutes if Gemini is busy), the video is ready about 6:15 and is posted at 7:00 AM India time. `director/publish_gate.py` decides what stops it: a wrong picture, a broken video, no closing card, slideshow. Unchecked points and small motion details are only noted.
- V2 videos may post themselves since 27 Dec 2026 (the owner wants the reel at exactly 7:00). Switch V2 off with the repo variable USE_V2=false.

## Evening Story Studio V2 (experiment, 29 Dec 2026)
- Code `mystery/studio*.py`, rules in `mystery/studio_rules.json` (the only place for story rules, scores and story types). Read the README section first.
- Who wrote any version of a story never approves it. A "no" is final for that version: never ask another reviewer instead. A safety refusal is never sent to another writer.
- Claude only reviews, only by subscription, only with a fresh usage reading. Never an Anthropic API key.
- Unpublished stories never go into the repository, logs or readable artifacts. The studio has no way to publish; connecting it needs the owner's approval.
- Never plan a number of episodes before the story is finished, never fill a story up to reach one. Change limits only in `episodes`, story types only in `story_types` of studio_rules.json.

## Story research (experiment, 29 Dec 2026)
- When the owner shares a reel to learn from, asks for research, or asks what we learned: read `skills/story-researcher/SKILL.md` first and use `python -m research_engine`.
- Techniques yes, stories no. Never store transcripts, plots or private research in this public repository. Never invent observations, numbers or times; the import refuses them.
- One good reel changes no permanent rule. `proven` needs our own numbers.
