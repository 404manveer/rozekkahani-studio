# Dadi Ki Kahani studio

Daily Hindi stories for Dadi Ki Kahani Potli. Start here for project context, then read [AGENTS.md](AGENTS.md) for production rules and [the director guide](skills/video-director/SKILL.md) before changing scripts, animation or QA.

**Branch status — 28 Dec 2026.** The evening Story Studio is an offline prototype on `experiment/evening-story-studio`. It has no live AI clients, scheduled jobs, publishing permissions or connection to the production queue. The two existing pipelines still run independently.

## Why we are changing evenings

The owner reports viewers often leave within ten seconds. Test stronger openings, earlier visual evidence and natural Hindi. Keep added spending at ₹0, preserve Claude capacity for coding and build reusable animation in code. Judge changes against actual retention at 10 seconds, completion, comments and return viewers. An AI review cannot predict these metrics reliably.

## Production map

| Stage | Where to look | What happens |
| --- | --- | --- |
| Scheduling and controls | [Cloudflare Worker](deploy/worker-next.js) | Telegram controls, scheduling and Actions dispatch. Evening commands include /evening on, off, now and skip. |
| Morning cartoon | [Morning workflow](.github/workflows/make-video.yml), director/, scripts/ | Story and shot planning, images and character assets, rendering, video QA and publishing gates. Keep the morning magical-night ending separate. |
| Evening writing | [Writer](mystery/writer.py), [queue](mystery/episode.py) | Gemini plans a four or five part series and writes parts using prior events. Existing reserve targets five evenings, up to two parts written per day. |
| Evening checks | [Story checks](mystery/check.py) | Validate retention, scenes, scare and safety before rendering. No blood, wounds, gore, suicide or abuse. |
| Evening video | [Render job](.github/workflows/evening-reel.yml), mystery/engine.py, mystery/rig.py | Hindi speech and timing drive code-drawn scenes, acting, lighting and camera. Render with FFmpeg, run mystery/qa_evening.py and provide Telegram preview. Scheduled for 5:30 pm India time. |
| Publishing | [Evening post job](.github/workflows/post-evening.yml) | Scheduled for 7 pm India time. Respect QA, owner controls and platform switches. Only confirmed posts advance state.json on evening-state. |

## Experimental evening review flow

[Controller](mystery/story_studio.py) · [Offline tests](mystery/tests/test_story_studio.py)

1. Pass the last **completed** genre into the controller. Rotate horror → mystery → suspense → horror. Keep all episodes of one series together. Retries must not advance the genre.
2. The writer supplies the complete Hindi story including its ending. The intended writer is Gemini. No episode boundaries yet.
3. One independent critic reviews the draft. Prefer Claude, then Groq, then Cloudflare. Skip Claude if usage data is absent or weekly usage is at least 80% or five-hour usage is at least 70%. These are adjustable project buffers. A usage callback must supply fresh percentages. No automatic quota reader exists yet.
4. A rejection sends the feedback to the writer. Allow at most three revisions after the initial draft. Never ask another model to overturn a rejection. Only an explicit Unavailable signal allows fallback after a request. A failed provider stays out for the remainder of that run. Later reviewers receive prior decisions.
5. Approval lets the episode editor split the approved text. Retain four or five parts for compatibility. Require distinct, nonempty reveal text. A plan still needs editorial and production checks.
6. Pause if the critic chain is exhausted, the revision limit is reached or a response is invalid. Never send an unapproved draft to rendering.

| Interface | Contract |
| --- | --- |
| develop(write, reviewers, split, last_completed=..., usage=...) | Inject clients. No network activity is built into the controller. |
| write(genre, previous, feedback) | Return a new full draft as text. The first call receives empty previous text and feedback. |
| reviewers[name](rubric, draft, history) | Return Decision(boolean, nonempty feedback). Use claude, groq or cloudflare as keys. Raise Unavailable for a quota or temporary outage. |
| usage() | Return Usage(weekly, session) in percentage points. Omit the callback when unknown. |
| split(approved_text) | Return four or five dictionaries containing reveal. Plan metadata and shot validation remain downstream work. |
| Result | plan_ready, revision_limit or review_unavailable. Hold signals invalid data. The caller must stop on exceptions. Results only exist in memory. |

## Editorial rules for the next integration

- Make the first ten seconds understandable to someone joining mid-series. Open on a concrete event. Give an early clue before adding backstory.
- For each part identify a new reveal, contrast, urgency with a consequence, and visible proof. Show the evidence on screen. A deadline without a consequence needs revision.
- Use natural spoken Hindi. For mysteries, give viewers enough evidence to make a choice. An occasional question such as “अगर आप रघु की जगह होते, तो किसकी बात मानते और क्यों?” invites discussion. Predictions leave the approved ending intact.
- Resolve a question in each episode. End intermediate parts on the next meaningful uncertainty. Pay off the central mystery in the finale.
- Separately compare raw and normalized Hindi narration on the same lines before changing TTS. The cause of pronunciation errors is still unconfirmed.

## Remaining work before production

1. Add a test-only Gemini full-story adapter and independent reviewer adapters. Verify free quotas, account controls and permitted authentication first. Use only the supported Claude Code subscription integration for Claude Pro. No paid API fallback. Keep credentials in secrets and out of logs.
2. Persist approved text, revision history and genre state separately from live publishing. Add resume, duplicate prevention, Telegram holds and a seven-day reserve target. Keep existing queued stories intact.
3. Connect approved plans to the existing episode writer, preserve evidence and ending across parts, and run the existing story checks. Test whether animated actions match narration.
4. Compare a private sample with the old version. Review the actual video and get owner approval before changing production. Leaving this module disconnected keeps the current workflow intact.

## Verification and handoff

Run from the repository root. The first command uses fakes and needs no AI keys.

```sh
python -m pytest mystery/tests/test_story_studio.py -q
python -m pytest mystery/tests -q
node tests/test_worker_evening.mjs
python -m pytest tests -q
python -m assetlib.cli validate
```

For video work also follow [MISTAKES_AND_FIXES.md](MISTAKES_AND_FIXES.md). Update this README with each architecture change. Record what runs in production, what remains experimental, the test evidence and the next unresolved dependency. Never copy secrets or unpublished scripts into this document.
