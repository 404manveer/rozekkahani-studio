# Dadi Ki Kahani studio

Daily Hindi stories for Dadi Ki Kahani Potli. Start here for project context, then read [AGENTS.md](AGENTS.md) for production rules and [the director guide](skills/video-director/SKILL.md) before changing scripts, animation or QA.

**Branch status — 28 Dec 2026.** The experimental Story Studio has provider adapters and a private branch integration check. Both daily pipelines remain unchanged. No new connection to publishing or the live episode queue.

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
3. Every eligible reviewer reads the first draft independently. Claude leads on stakes and payoff, Groq checks motives and clues, and Cloudflare checks spoken Hindi and the first ten seconds. Skip Claude if usage data is absent or weekly usage is at least 80% or five-hour usage is at least 70%. These are adjustable project buffers. A usage callback must supply fresh percentages. See the optional usage sync helper below.
4. Any initial rejection requires a rewrite. Gemini receives all objections together. The first eligible lead then verifies revisions with the earlier reviews in context. Allow at most three revisions after the initial draft. Never ask another model to overturn a rejection. Only an explicit Unavailable signal allows fallback after a request. A failed provider stays out for the remainder of that run. Later reviewers receive prior decisions.
5. Approval lets the episode editor split the approved text. Retain four or five parts for compatibility. Require distinct, nonempty reveal text. A plan still needs editorial and production checks.
6. Pause if the critic chain is exhausted, the revision limit is reached or a response is invalid. Never send an unapproved draft to rendering.

| Interface | Contract |
| --- | --- |
| develop(write, reviewers, split, last_completed=..., usage=..., panel=True) | Inject clients. No network activity is built into the controller. |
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

## Private integration check

[Runner](mystery/studio_run.py) · [Provider tests](mystery/tests/test_studio_run.py) · [Branch workflow](.github/workflows/story-studio-check.yml)

Gemini writes the full draft, applies feedback and proposes episode boundaries only after approval. The runner cuts the exact approved text at unique start markers. It rejects incomplete beats, missing cliffhangers, a cliffhanger on the finale or reordered boundaries. This produces an editorial plan, not renderable shot JSON.

Reviewer order is **Claude Code Sonnet → Groq GPT-OSS 120B → Cloudflare Llama 3.3 70B**. The private runner enables panel=True on the initial draft. Revisions use the first eligible reviewer only, limiting the total to six successful reviews per story. Missing credentials skip that provider. Temporary outages and rate limits trigger fallback. A rejection goes back to Gemini. Invalid responses and authentication failures pause for investigation.

- Use only free-tier projects with billing disabled. STUDIO_FREE_ONLY_CONFIRMED is an operator assertion, not a billing API. The runner cannot inspect paid settings. Do not enable extra usage.
- GitHub secrets used by the experiment are GEMINI_API_KEY, CF_ACCOUNT_ID and CF_API_TOKEN. GROQ_API_KEY is optional. Store secrets only in Actions settings. Never put credentials in prompts, issues or Git.
- For Claude, use the official Claude Code CLI with a subscription token from `claude setup-token`. Save it as the CLAUDE_CODE_OAUTH_TOKEN secret. Set the repository variable STUDIO_CLAUDE_ENABLED to yes after disabling paid extra usage. The child process receives a temporary home, no tools, one turn and no Anthropic API key.
- Supply fresh Claude Code status-line data. Locally, set STUDIO_USAGE_FILE to a private absolute path and pipe status-line JSON to `python -m mystery.studio_run --capture-usage` from the repo root. This stores weekly and session percentages, collection time and earliest reset only. For Actions, sync only that small JSON to STUDIO_USAGE_JSON (repository variable). Use the optional local helper below to sync automatically. Missing, expired or older-than-15-minute readings skip Claude. This protects coding capacity but can leave fallback reviewers handling unattended jobs.
- A push changing this workflow on the experiment branch runs offline tests followed by one private mystery trial. No posting or scheduled trigger. The output is deleted on exit and only stages, reviewer names, counts and sanitized status appear in the logs. Manual dispatch depends on workflow availability on the default branch.
- Local command after setting the free-only credentials and STUDIO_FREE_ONLY_CONFIRMED=yes is `python -m mystery.studio_run --last-completed horror --output /tmp/evening.private.json`. Choose a new private path outside Git. The runner refuses overwrite. Exit 0 means plan ready, 2 means a held result, 1 means a provider or validation failure. Keep unpublished drafts private.


### Test evidence on 28 December 2026

- [Live private trial](https://github.com/404manveer/rozekkahani-studio/actions/runs/52155373073) passed 32 isolated tests. The first Gemini model returned HTTP 503. A second Gemini model wrote the story, Cloudflare reviewed it, and the planner returned four parts. No story text was retained for human review. This verifies the integration, not the quality of the story or audience retention.
- [Rejection trial](https://github.com/404manveer/rozekkahani-studio/actions/runs/52155088733) stopped after four Cloudflare rejections. The nonzero exit prevented downstream rendering. No reviewer shopping.
- Claude completed four live reviews in the December 29 rerun. [Three-provider check](https://github.com/404manveer/rozekkahani-studio/actions/runs/52370538829) returned three valid decisions on a fixed Hindi story. Install groq==1.7.0 locally for Groq. The isolated reviewer check can also be triggered by changing .github/reviewers-check.request on this branch. Keep the reviewer order even when those credentials are absent.
- [Full regression run](https://github.com/404manveer/rozekkahani-studio/actions/runs/52155452309) passed 73 evening tests (including the 32 isolated tests), 120 general tests, Worker checks and asset validation.
- [Offline regression workflow](.github/workflows/story-studio-regression.yml) runs the full evening and general test suites, Worker checks and asset validation without provider credentials. It stages the same QA script the production engine uses.

### Optional automatic usage sync on the coding computer

Run from this experiment branch with Python 3.10+ and GitHub CLI installed. Use the same Claude Pro account as the repository token. Check that gh is signed into the correct account with permission to set Actions variables.

```sh
gh auth status
python mystery/usage_sync.py --install
```

Restart Claude Code and use it normally. Its first response may supply both usage windows. Look for “Studio synced”. The global status-line helper runs across projects, including work sessions. It sends only the five-hour and weekly percentages, capture time and earliest reset to STUDIO_USAGE_JSON on 404manveer/rozekkahani-studio. Repository variables are not private secrets. Unchanged readings are throttled for five minutes. Inactive Claude sessions do not refresh. Actions reads the latest variable at run start. Stale data skips Claude. Sync does not trigger a review.

The installer backs up existing settings and refuses to replace a custom status line. If already customized, pipe a copy of the status-line JSON into the helper with no arguments alongside your existing command. To uninstall, run `python mystery/usage_sync.py --remove` with the same Python interpreter and restart Claude Code. Delete the GitHub variable separately or let the snapshot expire.

Run `python -m pytest mystery/tests/test_usage_sync.py -q` to test with simulated GitHub CLI responses. Local installation and live subscription calls still require owner verification.

### Enabling Claude as first reviewer

1. With paid extra usage disabled, run `claude setup-token` on your own machine. Store its output as a GitHub Actions secret named `CLAUDE_CODE_OAUTH_TOKEN`. Never send the token in chat. No Anthropic API key is required.
2. Set the Actions variable `STUDIO_CLAUDE_ENABLED` to `yes`. Feed the CLI status-line snapshot described above into `STUDIO_USAGE_JSON`. The expected fields are weekly and session (percentages), at (capture time in Unix seconds) and expires (earliest reset in Unix seconds). Use actual readings only. The token alone does not enable unmetered calls.
3. To include Groq in the first round, add the `GROQ_API_KEY` secret for plot review and fallback. Cloudflare is already available as the third choice.
4. Run the private check from the experiment branch and confirm the reviewer shown in the log. Compare Claude usage before and after. No production queue changes are required.

## Remaining work before production

1. Verify reviewer quality and account limits with real credentials for each provider. Validate the usage sync on the owner’s coding machine before relying on unattended Claude reviews.
2. Persist approved text, revision history and genre state separately from live publishing. Add resume, duplicate prevention, Telegram holds and a seven-day reserve target. Keep existing queued stories intact.
3. Connect approved plans to the existing episode writer, preserve evidence and ending across parts, and run the existing story checks. Test whether animated actions match narration.
4. Compare a private sample with the old version. Review the actual video and get owner approval before changing production. Leaving this module disconnected keeps the current workflow intact.

## Verification and handoff

Run from the repository root. The first command uses fakes and needs no AI keys.

```sh
python -m pytest mystery/tests/test_story_studio.py mystery/tests/test_studio_run.py -q
python -m pytest mystery/tests -q
node tests/test_worker_evening.mjs
python -m pytest tests -q
python -m assetlib.cli validate
```

For video work also follow [MISTAKES_AND_FIXES.md](MISTAKES_AND_FIXES.md). Update this README with each architecture change. Record what runs in production, what remains experimental, the test evidence and the next unresolved dependency. Never copy secrets or unpublished scripts into this document.
