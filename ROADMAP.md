# Production roadmap — Dadi Ki Kahani

Updated 3 January 2027. Owner: Manveer. Two pipelines, shared services, free-only. This is the coordination record for ChatGPT and Claude Code; AGENTS.md remains mandatory.

## Objective and release order

1. Deliver a complete private morning reel using the approved voices and stable animation; owner approves before changing the production renderer.
2. Make the morning daily pipeline reliable, including research, story, SEO and delivery.
3. Complete evening horror/mystery/suspense/thriller and other supported genres using the same services; separate genre policies and visual direction.
4. Gradually add procedural code animation and retention-driven research.

No public publishing, schedule change, unpause of independent review or provider spending is authorized by this document.

## Two concurrent lanes

| Lane | Owner | Current feature | Branch | Boundaries |
|---|---|---|---|---|
| A — story and research | Claude Code (owner starts) | R1: audit/recover research engine and genre-aware metadata retrieval; verify on mock data, no live research calls yet | feature/claude-research-engine | research_engine/**, research-specific tests/docs; no narration, renderer, Worker or posting workflows |
| B — morning video | ChatGPT | V1: integrate approved three-voice audio into a private morning reel, exact word and measured timing handoff, QA and Telegram delivery | feature/chatgpt-morning-reel | narration_service/**, director/**, engine_patch/**, video-specific tests and private workflow; no research/writer/episode policy changes |

Both start from latest main, not the entire experiment branch. The experiment branch is an evidence/source reference; selectively port reviewed changes rather than bulk merge. Lane B can use an existing owner-approved private story without waiting for Lane A. Lane A must not change voice, animation or generation timing. After R1, Claude moves to story validation/repair and episode planning, one feature per PR. After V1, ChatGPT handles private morning release integration after owner approval; then evening animation. No overlapping task assignments without explicit handoff.

## Shared contracts

Agree on changes before modifying cross-lane files or schema. Current interface is a versioned private story record with story_id, slot, genre, title, approved story text, cast, ordered speaker/mood/text turns and source/revision hash. The approved words are immutable across audio and visual planning. Audio output carries speaker, exact turn ID, voice/model identity, verified PCM path, measured start/end and duration, and source hash. Visual planning consumes actual durations, does not truncate sentences for animation. The full story determines episode count; each part must have its own reveal and payoff. Research records store technique tags, genre, source link, observed vs unverified claims, date and engagement only when observed; never copy transcripts or private stories into Git.

Proposed contract fields above are an interface target, not a claim that they already exist in main. Preserve existing formats until both developers agree on a migration and compatibility tests. No new database service without demonstrated need.

## Fifteen-stage tracker

Statuses are initial audit estimates from main and known demonstrations, not runtime certification. Each developer verifies their stage and updates the lane evidence before marking done.

| # | Stage | Morning | Evening | Lead |
|---|---|---|---|---|
| 1 | Research and genre metadata | Needs audit/integration | Needs audit/integration | Claude |
| 2 | Story writers and hooks | Needs verification | Needs verification | Claude |
| 3 | Story validation and independent review | Review paused by owner | Review paused by owner | Claude |
| 4 | Targeted story repair | Experimental; port selectively | Experimental; port selectively | Claude |
| 5 | Complete story approval | Existing controls; verify | Verify | Claude |
| 6 | Dynamic episode planning | Verify after full story | Verify after full story | Claude |
| 7 | Character casting and dialogue direction | Partial | Pending | ChatGPT |
| 8 | Multi-engine voice generation | Owner-approved audio; code on main | Not approved | ChatGPT |
| 9 | Measured audio-based scene plan | Pending integration | Pending | ChatGPT |
| 10 | Image/code animation | Needs quality fix | Needs quality fix | ChatGPT |
| 11 | Real video QA | Existing checks; verify | Existing checks; verify | ChatGPT |
| 12 | SEO, title, description and cover | Existing; verify | Existing; verify | ChatGPT |
| 13 | Private Telegram approval | Existing; complete reel pending | Existing; complete reel pending | ChatGPT |
| 14 | Publishing | Existing; no change until approved | Existing; no change until approved | Owner + integration |
| 15 | Retention feedback | Pending | Pending | Claude after research |

Stage 8 evidence: private run 53337535827, owner approved; main PR #13, merge e4b0674c0f5c7f1ca37437dc0d9914d95320ae0d, 25 audio regressions passing. The daily renderer is unchanged. Kokoro hf_beta is not a documented child voice; approval applies to the tested story. Stage 8 does not certify full video delivery.

## Concurrency and merge protocol

- Before work, fetch main and check open PRs. Record feature ID, branch, exact files/modules, acceptance criteria, known risks. Use separate worktrees/checkouts; never share a local working tree.
- Branch per feature; no direct pushes to main, no force-push to another developer's branch. Keep commits small and scoped. No merge of all experimental history.
- AGENTS.md requires the README "Where we are now" update in each PR. Append a lane-specific entry; rebase before merge, preserve the other lane's updates. ROADMAP.md coordination is maintained through separate short PRs or a coordinated status update; no simultaneous broad rewrites.
- Work in parallel; merge in dependency order. If a shared file is necessary, stop and notify the other developer/owner before editing; agree on the contract. Do not change Worker schedules, secrets, D1 migrations, reviewer quotas or publishing gates without explicit coordination.
- PR includes before/after, precise tests and results, unchecked items, privacy/quota impact and rollback. Each developer reviews the other's changes when available; never certify a test not run.
- CI and offline checks first, then private Telegram output, then owner's quality approval where relevant. No automatic public posting or approval bypass. The owner approves daily flow switches.
- Retain approved assets, code, exact story words and audio. Store private story and media in D1 or the existing authorized private delivery, not Git or public artifacts. Only stock/legal voices; no voice-reference reuse.
- No arbitrary sentence-length enforcement; visual duration belongs to director. No paid API or hidden fallback. Review service remains paused until owner orders resume.

## Acceptance criteria for current features

**R1 — research (Claude):** inspect existing engine and metadata schema; document findings, tests and gap list; implement only missing genre/slot filtering and evidence validation if necessary; deterministic retrieval; no fabricated metrics, no copying protected stories; add tests using non-story records; PR with README status. Do not enable scheduled research or reviewer calls.

**V1 — morning reel (ChatGPT):** use the existing owner-approved private dialogue input and model choices, no script rewrite or extra story review; keep exact speaker/turn order, high quality native decoder and no pitch shift; generate/restore validated audio, supply measured per-turn durations to director, use stable framing and subtle blinks/secondary motion, no global character drift; verify anatomy, audio quality, narration-to-scene match and actual output; send private video, cover and SEO to Telegram; hold on mandatory failure; daily workflow remains unchanged until owner approves the full reel.

**Definition of done:** implementation + relevant automated tests + recorded actual evidence (when output-producing) + README status + reviewed PR + merge. Production activation is separate and must follow real reel approval.
