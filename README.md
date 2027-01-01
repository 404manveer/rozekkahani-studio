# Dadi Ki Kahani studio

Daily Hindi stories for Dadi Ki Kahani Potli. Start here for project context, then read [AGENTS.md](AGENTS.md) for production rules and [the director guide](skills/video-director/SKILL.md) before changing scripts, animation or QA.

**Read "Where we are now" first. It is updated with every change.**

## Where we are now (1 Jan 2027)

**Owner-approved New Year poetry render:** owner confirmed the private Actions input `STUDIO_OWNER_POETRY` is configured. The private workflow now loads exact approved words (75 spoken words, six groups in local validation), skips all creative rewriting, requires independent review and uses the existing Dadi B rendering, cover, SEO and Telegram delivery. Previous rejected poem remains private and unchanged. Telegram requests have bounded transient retry. 21 focused tests passed and YAML/shell syntax checked; live render pending. Motivation preparation run 53080443037 succeeded and its private narration step was running. No public posting or production changes.

**Approved seasonal words and reporting fix:** motivation run 53079703759 passed single-episode planning (all 173 words), then the summary renderer raised NameError because it used the Markdown helper in the wrong function. Fix summary and keep exact diagnostics in the private Markdown report; resume the saved record. For owner-selected poetry add a private text importer (title plus blank-line-separated stanzas), separate private D1 record, exact normalized words, one independent review and zero writer calls. It requires a private Actions secret supplied by the owner; no script text is in Git and the workflow has not been enabled for this input yet. 21 focused tests passed. Real videos and owner QA pending; no publishing.

**Motivational clip-boundary recovery:** owner-authorized private report run 53079518792 delivered successfully; the existing motivation draft contains 173 words, 17 clips and an estimated 87.2 seconds. Greedy punctuation splitting exceeded the 16-clip cap despite fitting the estimated time. Code now rebalances only an over-cap split when exact words can fit, with the same 12-word maximum per clip, preserving punctuation and source wording. One retry is allowed for the exact preflight hold that consumed no AI call. 19 focused tests passed; actual narration, planning, and real rendered video QA remain pending. Poetry still needs human review of the private draft. No publishing.

**Owner-authorized private draft recovery:** after both seasonal render attempts stopped before narration, the owner explicitly approved retrieving both existing seasonal drafts and their exact blockers and sending them to the configured private Telegram chat. Read-only report with bounded delivery retry; no AI calls, public outputs or publication changes. Only aggregate word, clip and estimated duration metrics appear in CI. Live delivery pending.

**CI dependency fix:** offline regression 53053235589 failed because its runner did not have the Hindi Noto font. Install `fonts-noto-core` in the test runner; this has no publishing, story generation or private data access. Full CI rerun pending. The two seasonal renders remain blocked before narration.

**Final two-reel recovery:** owner wants two finished private New Year reels. Poetry's last reviewer only objected to its opening; a final explicit repair is limited to stanza 1, same independent editor, no approval bypass. For the already owner-approved motivation draft, the episode planner now distinguishes missing scene annotations from duration/clip limits and stores actual analysis and reasons privately. Explicit single-reel campaign chooses the one-part grouping when valid; a final scoped retry annotates existing text only and does not call a model if the unchanged draft cannot fit. Successful exact plan resolves only an earlier planner-only pacing objection; visual and faith gates unchanged. All public publication remains disabled. 17 focused tests, both Worker checks and YAML/shell checking passed. Full pytest unavailable locally; live rendering and owner listening/visual approval remain pending.

**Owner-directed poetry wording repair:** run 53035684113 was rejected after its automatic repair. Owner supplied the editor's specific diagnosis, identifying unnatural spoken Hindi in stanzas 1 and 3. This explicit seasonal recovery permits one additional scoped writer call and independent review (same reviewer), requires both affected stanzas and no others to change, records prior draft and feedback privately, and never repeats after consumption. No creative lines are in Git, no approval override, no publish. Nine poetry contract tests and five seasonal campaign tests passed; live result pending.

**Private poetry failure recovery:** run 53034906243 stopped in editorial preparation; only generic Hold was logged, so the exact cause cannot be established from that run. The retry records allowlisted failure codes in Telegram, saves returned drafts in private D1 before validation, fixes whitespace and highlight metadata without changing spoken words, and uses at most one format repair and one scoped editorial repair (at most two stanzas), followed by the same independent editor. Older rejections without saved feedback request diagnosis only from the original reviewer before patching. Rejection remains blocking. Caption font can scale within a readable range without shortening speech. Seven focused tests and YAML/shell parsing passed; live retry and real Dadi/render QA pending. The separate motivational replan 53035180351 held again at episode fit; its approved words remain intact. No production or posting changes.

**Owner-requested seasonal replan:** run 53033711178 reached independent editorial approval but failed the episode plan twice. Owner asked to make the reel from the good story, so an explicit one-time request names that existing seasonal record. Existing owner approval gate checks critical issues and deterministic story rules before accepting; previous drafts and planner feedback remain; replan is locked to the original words and will hold rather than ask for another creative rewrite. Story, episode, visual, faith and render gates still apply. No publishing or other stories touched. Five campaign contract tests and three poetry tests passed; Python and workflow shell syntax checked. Full pytest suite unavailable locally; CI pending. Live result pending.

**Second format for New Year (1 Jan):** private poetry requested as reel 1, motivational animated story as reel 2. A dedicated one-off workflow `private-new-year-poetry.yml` uses the same quota-aware free writer/independent editor, Claude first when eligible, no override of rejection, original Hindi verse saved only to private D1 metadata. It uses the approved Dadi B reference with existing noise cleanup and measured per-stanza timings; code-generated original sunrise landscape and shaped Hindi lettering, no AI images or music, permanent morning closing card, private cover and SEO, owner Telegram delivery only. Poetry is not a plotted story and does not undergo the story-specific cast/clue gates. Private workflow shares the existing studio concurrency lane, so its render may run after the motivational story even though the owner wants poetry published first. Three focused offline contract tests, synthetic real video decode, rendered glyph inspection and both Worker checks passed; local pytest is unavailable. Actual poem, narration, closing card and delivery still require live verification and owner review. No live publishing or production switches changed.



**New Year special private preview (1 Jan):** explicit seasonal campaign request `motivation:new-year-2027` starts or resumes only its own private D1 story; never publishes, replaces an unrelated draft or reuses a non-seasonal reserve. Research-informed brief focuses on a realistic old setback, a fresh perspective and a visible small action, with a poetic but earned hopeful ending. Web research and two visually sampled New Year poetry and cartoon references are written as attributed unproven motivation notes to private D1 (no invented retention, no transcript, not approved reel evidence). The standard concept, independent review, technical repair, exact-part, staging and faith gates remain; hold if the finished special needs more than one episode. The private morning renderer explicitly tries the owner's approved Dadi B reference using the local CPU model, no D1 voice caching, no fallback to a different speaker, and existing cleanup, timing, source/real-frame QA, SEO and Telegram flow. This renderer still uses per-shot audio; natural continuous Dadi rendering + alignment is not yet implemented. Dadi B-plus full audio run 53031087312 and its offline CI succeeded, but B-plus has not been owner-approved. 36 focused local tests plus Worker checks and YAML/shell parsing passed. Live story/render/owner approval pending; no production workflow or posting switch changes.


**Dadi B noise cleanup and optional B-plus performance (1 Jan):** full private narration run 53025686329 delivered the B voice. Owner approved delivery except background and ending noise; a privately cleaned copy (mild FFT denoise, gentle pause attenuation, manually reviewed end trim) was accepted. Automatic local FFmpeg/Python cleanup now runs on private morning/evening narrator render copies (independent or Gacrux) before measured timing, and on Dadi connected beats before joining and ASR. Raw D1 checkpoints remain unchanged; no AI requests for cleanup; unexpected filter/duration/level failures hold rather than switch voices. Never automatically cut an uncertain audible ending: fade sustained near-silent tail only with a breath guard, retain sample count, flag ambiguous endings for listening. Manual end trimming on the accepted sample is not automatically generalized. B remains selectable, and B-plus is an isolated private audio-only audition with the same authorized reference, exact prose, mild punctuation-based expression (exaggeration .62–.67, CFG .33–.35, tempo .84–.86x), no arbitrary extra pauses or new story. This is a performance experiment, not verified emotional acting. The push changes just the private full narration workflow to request one B-plus audition; later manual runs can choose B. 39 focused offline tests plus both Worker checks passed; full CI and real B-plus listening pending. No production workflow, publishing switch or evening voice casting changes. Connected Dadi narration is still a pilot, not the renderer's default voice.


**Dadi B selected for full narration trial (1 Jan 2027):** replacement reference audition 53023861644 completed and the owner said B is OK. B is provisional, not production approval. Private full-episode workflow uses identical B parameters (exaggeration .60, CFG .35, 0.86x tempo) and new authorized voice reference. It reads exactly one approved lesson episode, groups the unchanged words into punctuation-preferred <=160-character chunks, conditions the CPU model once, joins with existing short gaps and checks each chunk with offline Hindi ASR. Advisory coverage flags mark empty recognition, high word differences or short recognized text; no automatic rewrite, retry or publishing. At most 16 segments, 150 seconds joined audio, existing D1 quota/lease, no reference or generated voice cached in D1, no artifacts. 30 local focused tests passed; actual full audio and owner review pending. Production, visuals, voice selection for evening and posting switches unchanged.

**Dadi audition recovery (1 Jan 2027):** run 53020804479 passed dependency install and had a masked reference secret, but held before audio with an unspecified ValueError. The prepared 10.8s reference independently decodes successfully; the precise live defect is not yet known. Add cheap reference-format/duration/level preflight before CPU model install, accept bounded Windows CRLF/BOM and certutil Base64 wrapping while rejecting wrong format/oversized input, clean failed working copies and send only allow-listed failure IDs to owner. 26 focused local tests passed. A single private recovery requested, production unchanged.

**1 Jan 2027 — private Dadi voice reference audition:** Owner supplied and confirmed Dadi's voice. Prepared a short, private Ogg reference suitable for a bounded encrypted Actions secret; do not commit reference/binary/voice embedding or print it. New owner-triggered audition decodes and validates the private secret, conditions the pinned CPU Chatterbox model once, and renders the same approved lesson excerpt in three slower performance profiles. The existing private D1 lease and UTC allowance are used only for budgeting; reference and generated voice are not cached in D1 or uploaded as artifacts. Local ASR is advisory; owner Telegram receives samples/report, then runner files are removed. 24 focused tests passed including codec/storage limits, profile settings and existing narration/cache checks. Actual conditioning and voice identity still unverified pending owner secret and private run; no production changes or new story. To revoke, remove DADI_VOICE_REFERENCE in Actions secrets; previously delivered audio must be deleted separately if requested.

**Narrator performance audition (next private experiment):** Owner rejected the 30.08-second connected audio as rushed and emotionally flat and requested an elderly Dadi narrator. This run compares four bounded performances of exactly the same approved lesson excerpt using the existing stock Hindi voice (A calm, B gentle, C expressive, D suspenseful). Tempo 0.83–0.88x, controlled model exaggeration/CFG, same seed, isolated D1 cache keys and daily allowance; no new story, voice cloning, paid inference, image generation or production change. The stock voice has no reliable age control; final Dadi casting requires an authorized reference or licensed synthetic voice that the owner approves. Independent Hindi ASR provides word discrepancies and intended WPM (not proof of speech quality). 21 focused offline tests passed, actual listening and full CI pending. Owner-only Telegram WAVs/report.

**Connected Hindi narration audio-only pilot (31 Dec):** after the rejected per-shot narration, the isolated private workflow selects exactly one independently cleared morning lesson (otherwise holds), preserves all approved words and combines visual-shot narration into punctuation-preferred groups of at most 220 characters for the approved warm Chatterbox voice. It reuses the bounded D1 checkpoint/lease and trims only near-silent outer edges, joining groups with 80 ms of silence. No story creation, image generation, Gacrux fallback, publisher or production changes. The separate CPU faster-whisper 1.2.1 verifier uses a pinned multilingual small model to report possible word substitutions, omissions and additions for owner listening; ASR is advisory, not a pronunciation guarantee, and a verifier failure is explicitly UNVERIFIED. Private WAV and report only to owner Telegram; no public logs/artifacts. Five focused contract tests and 14 existing local narrator/cache tests passed; actual voice quality and delivery pending. Full connected narration with independently timed shots remains future work.

**Rejected morning preview — quality repair phase 1:** Run 52992832648's owner-only 83.84s lesson had 13 individually synthesized clips, audible gaps/unclear Hindi (owner), extra arm around 47–49s and cut-off heads/hair around 23s and 58–62s (visually confirmed). Private morning preview now uses a tight timing profile (ordinary programmed gap 0.18s rather than 0.85s), conservative outer-edge silence trimming on render copies, fit-to-frame composition without 3D zoom/rotation, short fades and no slideshow substitution. The photo prompt and source vision gate check anatomy/headroom; failed or unverified source shots stop before animation. Three real frames per shot receive bounded vision checks; known failed/missing mandatory QA or non-PASS sampled visual check holds video delivery. Model judgement is fallible, sampled frames are not exhaustive, and uncertain checks require human review. This is a transitional per-shot timing fix, not yet connected-paragraph TTS, forced alignment or Hindi ASR; full natural narration and pronunciation verification are still open. Evening renderer unchanged; production unchanged. 28 focused tests passed; real video verification pending. No new story or render automatically requested.

**Independent narration integration (31 Dec):** Pilot 52990360181 successfully delivered warm and suspense WAVs. Owner approved both voices, with slower suspense requested. Shared private morning and evening previews now prefer local Chatterbox 0.1.7 CPU, pinned multilingual model snapshot, and tested dependency constraints in an isolated Python 3.11 environment; warm 1.00x, horror 0.90x, suspense/psychological 0.92x, mystery/interactive 0.95x via pitch-preserving atempo. The existing D1 clips, lease, safe validation, provider quotas and approval gates are reused. Local segment limit 32 per preview, 64 per UTC day, 35-minute soft compute budget. Whole-narrator-track Gacrux fallback only on local installation/inference failure; storage, input, duration or lease failures hold. Evening dialogue retains existing Kokoro character voices; private captions identify actual narrator provider. No re-writing the story, no production changes or posting. 22 focused local tests, Worker checks and YAML/shell syntax passed; full CI and actual complete preview still pending. See [independent narration](narration_service/README.md).

- **No posting until the new story and script setup works** (owner). The owner turns the two Telegram switches off (`/autopilot off`, `/evening off`); the code does not do this by itself.
- **The repository holds code and rules only.** No stories, scripts or story data. Stories and saved characters live in the private database (Cloudflare D1).
- **Story style approved** for all story types: [docs/STORY_STYLE.md](docs/STORY_STYLE.md). The evening writer and its checks follow it (`mystery/validate_style.py`); first test reel judged: voice and story not good enough, both still open. The end ghost face is removed and a named well must be shown. Studio prompts and the morning story are unchanged.

| Part | State |
| --- | --- |
| Private database | Set up and checked. One approved story is saved there. No pipeline reads it yet |
| Saved characters | In the database; reuse checked with the job `Character library check`. The daily morning video does not use them yet |
| Evening reel | Still writes with Gemini and keeps its memory on the branch `evening-state`, not in the database |
| Test jobs `Test engine`, `Morning cast test` | Need a story; they stop with a message until they can read one from the database |
| Branches | `main`, `evening-state`, `story-style`, and the shared studio integration branch |

### Shared Story Studio integration (review branch)

- **Narration-first recovery (31 Dec)**: run 52957390155 reached the morning renderer, prepared the pictures and then held on Gacrux HTTP 429. Private morning preparation now builds speech input from the approved text, generates or restores Gacrux clips and checks measured duration before director/image work. The deterministic director uses measured span timing for its existing pacing warning; renderer still uses per-shot speech, not independently editable visual cuts. The evening code-drawn renderer already voices before frames and now shares the same private checkpoint/allowance. Neither changes the production schedule or selected voice. No AI-image-free “Code Animation” redesign in this release.
- **Private speech checkpoints:** numbered D1 migration (0005), exact scope/voice/model/style/text fingerprint, validated WAV integrity, staged chunks and manifest-last writes; capped at 64 MiB encoded storage, expires after 3 days, stored only in private D1 (never Actions artifacts/cache/Git), one lease across morning and evening. Each successful clip is checkpointed before the next request. Default internal allowance 16 requests per UTC day and per preview (configurable 1–24 via STUDIO_GACRUX_DAILY_CALLS and STUDIO_GACRUX_MAX_CALLS); not a provider quota guarantee. On HTTP 429 record a conservative cooldown of at least 1 hour or a longer Retry-After (bounded at 7 days); 503 holds for 15 minutes. No wait loops, paid fallback or automatic voice changes. Cache hits use no speech requests. No automatic scheduler added: private recovery selects an independently cleared ready lesson (or the single resumable lesson), honors the shared allowance/cooldown and picks up missing audio instead of rewriting the story. Expiry, corrupted data, storage or lease failures stop safely. Audio already lost in earlier runs cannot be restored.
- First narration checkpoint regression 52971644026: 433 story/research tests passed, one skipped, one failed due to an accidental exact-genre variable reference in the read-only diagnostic. General tests and asset registry passed. Removed the unintended diagnostic reference; rerun before a live preview.
- Telegram now distinguishes a narration hold from a rendering failure. Offline tests cover partial resume, isolation, corruption, expiration, shared allowance, duration and measured visual metadata. Remote D1 migration and actual video delivery still need verification; no production changes before the owner's review.



- **31 Dec — narration is not visual pacing.** The owner's complaint was about a still image staying too long, not sentence length. The shared writer/review rules no longer have a hard opening, maximum or average sentence word count; counts are private advisory statistics. The old length-only punctuation repair is disabled. Grammar, meaning, timeline, motive, evidence and emotional payoff remain editorial checks; safety, original-story, dialogue, staging and independent approval gates remain active. Technical repair cannot shorten prose to meet a visual target. Morning visual spans prefer clause/sentence boundaries and round-trip every approved word; timing/clip incompatibility holds after the bounded planner retries, not a new story rewrite.
- **Preview flow:** genre research → complete original story → validation/targeted repair → independent story review → exact episode division → shot and voice planning → render/narration → real-frame QA and visual motion advisory → SEO and cover → private Telegram review → owner approval → separate production publisher. SEO already existed in legacy morning/evening production; shared private previews now reuse the existing SEO rules, platform-specific metadata and cover selection after rendering. No additional AI calls. The actual saved genre and episode numbering are used (including morning serials), no weekday guess or duplicate hook. The owner receives the metadata JSON and cover where available. Missing SEO is a private preview warning, never a publish action.
- **Visual pacing boundary:** current renderers still have per-clip audio and shot limits, and the evening legacy compiler may paraphrase approved dialogue within the existing independent faith gate. The new shared prompt tells it not to shorten narration for visual timing. Fully continuous narration with independent multi-shot timing and an exact-word evening compiler require a subsequent renderer migration, not a claim of this change. The rendered-story motion report samples frames and identifies possible low-motion holds; it does not prove meaningful character acting or audience retention. Longer justified emotional holds can pass human review.
- Checks run locally: Python compile, all eight genre long-sentence fixtures, exact visual-span round-trip, zero-AI SEO metadata and genre/episode mapping, static-vs-motion sample, Worker morning/evening and research checks. First regression 52947340762: 425 story/research and 118 general tests passed, one old sentence-length assertion failed, one skipped; the obsolete assertion is replaced by a test proving the count remains advisory while bookish language is still rejected. Full rerun and real private render/cover verification are still required. Existing held drafts are not automatically resumed and no repair quotas are reset. Production dispatchers and publish switches are unchanged.


- Full-story writing, independent review and dynamic episode planning now use the same code for both slots. The morning compiler keeps the approved spoken text and builds the existing Director format with fixed character descriptions; the evening compiler validates its genre and the approved style centrally.
- Research is enabled for private preparation. One research engine and shared D1 tables, indexed by genre, with separate reference counts, owner ratings, notes, repeat penalties and checked retention evidence per genre. Morning genres are emotional, lesson and motivation; evening genres are horror, mystery, suspense, psychological and interactive. The shared technique library has explicit genre tags. No other genre’s popularity or proven status is treated as evidence. Story duplication checks remain global. Genre rotation for the evening reserve ignores morning entries; morning previews select a genre explicitly. The D1 reserve is separated by slot when taking an episode.
- Private render path: run **Shared Story Studio private preparation** with a genre, then give the resulting ready story ID and part to **Test engine** (morning) or **Evening reel**, using `studio:ID:PART` for evening. Both are preview-only and send to the owner without public artifacts. The production daily dispatchers still use the old writers. Do not resume posting until both samples are judged.
- The private state migration workflow copies the legacy evening index into D1 once, without overwriting a newer private copy. The actual production reader, publisher and removal of the old branch are a later cutover after sample approval; the migration has not run yet.
- Regression tests now run on main, the integration branch and pull requests to main. New focused tests exercise slot routing, exact morning narration, visual identity, central style, genre-isolated research and versioned state writes. Local story and research suite: 302 passed, 2 skipped, plus both Worker regression scripts passed. The full GitHub regression run 52816018543 passed, including general tests and character registry. Real private renders remain pending. No actual stories are checked into Git.
- Private preparation now invokes the matching private renderer only after an independently checked ready episode. An optional parallel offline voice comparison sends four labelled Kokoro variants to the owner (raw baseline, pronunciation-corrected baseline, slower corrected male and slower corrected female); no public posting or usage of other speech providers. The live voice comparison succeeded (run 52819065388); its four samples were accepted by Telegram. Horror and morning lesson private trials are requested in sequence. Owner preferred female sample D but says it still sounds synthetic. A second private trial compares D2 (same voice at steady speed), E (offline phrase timing), F (Gemini warm narrator), and G (Gemini mature suspense narrator). Same articulation/emotion exercise; at most two Gemini requests on the existing confirmed free-tier key; no public artifacts, no retries, no production switch. Owner must judge the samples before production cutover. Real rendered QA, production queue activation and audience retention feedback remain open. Existing pronunciation tools and fixed morning closing card stay unchanged.

- **Owner selected sample G (Gacrux)** as the preferred narrator on 31 Dec. New shared private previews request it for morning and evening; morning direction is warm and family-friendly, evening retains the approved mature suspense direction. Individual clips follow the existing measured timing; evening character dialogue and the fixed closing card are unchanged. Existing in-flight runs retain their original settings. The private narrator refuses missing free-tier confirmation, invalid speech, or a request count above the per-preview cap (default 16, configurable 1–24); no retry or silent paid/offline substitution. This cap is not a provider quota guarantee. A quota or service failure holds the preview. Production remains on the original voice until owner approves a complete trial reel and cutover is authorized.

- Gacrux regression run 52821552985 passed all jobs. The first horror preparation was rejected at its editorial gate; it did not publish or render. The earlier morning lesson preparation is still in progress at this update. The new **Private Gacrux full reel validation** workflow runs morning then evening, reuses a currently validated ready episode in the correct slot before generating new material, and stops before the second reel if the first fails (protects the free provider allowance). No editorial checks are bypassed. Both owner-only videos and their QA must be checked before production deployment.

- The two earlier private preparation runs did not render a reel: horror was rejected, morning paused, and the next morning attempt stopped. Full regression 52823612095 passed. Private morning recovery now reports only allow-listed state, stage, provider availability and cooldown metadata; it never logs an unpublished script or raw provider response. It first reuses an independently cleared ready episode; otherwise it resumes the existing story only when its cooldown has elapsed, without making a new story or overriding any hold. The recovery workflow requests only a private morning validation with Gacrux; deployment waits for the owner to assess a complete corrected video.

- Morning recovery 52906351657 resumed the saved story but paused at shots because all three eligible visual-plan providers returned unusable outputs; Claude usage was stale. Regression 52906351546 passed. A separate no-model diagnosis job now classifies existing compiler errors with fixed identifiers rather than exposing private story text or raw provider output. Fix the confirmed visual-plan defect before another recovery; production is unchanged.

- The read-only diagnosis (run 52915899097) confirmed the actual morning errors: repeated framing (Gemini), mismatched cast keys (Groq), and wrong shot count (Cloudflare). The compiler now deterministically varies consecutive repeated camera framings without changing the approved words, action, or cast; prompts provide exact required keys and count, and a rejected visual response receives a bounded, fixed correction on its existing retry. The recovery is restricted to exactly one saved resumable lesson story, not a different ready story. The independent review and actual-render gates remain unchanged. No production deployment.
- Recovery 52916168543 still stopped before rendering: the approved morning episode exceeded the renderer duration/clip limit (MORNING-007). Morning planning now uses full narration, actual transition timing, a conservative Gacrux speech estimate, and the 90-second/16-clip caps. A one-time, planner-only recovery preserves the approved draft, cast, reviews, provider cooldowns and budget; if the unchanged text cannot be grouped naturally it holds for an owner decision. The first independently cleared episode is sent privately for review; actual audio duration still gates rendering. No posting or production deployment.
- Recovery 52920705137 successfully grouped the unchanged approved text into two renderer-compatible episodes, but all sampled visual plans failed the Director gate (MORNING-008); regression 52920705229 passed. The old generic error lost the actual gate cause. Morning visual requests now include the Director lexicon requirements for each line, rejected plans report fixed shot/rule codes and precise retry instructions, and the legacy Director receives an explicit per-shot cast instead of inferring it from generic words. Telegram now labels the correct story slot and states retry eligibility, not an automatic-resume promise. Actual failed visual responses were not retained; the exact previous subrule remains unverified. Do not reset the saved cooldown or provider allowances. Render, delivery and owner approval remain pending.
- The fresh emotional run (52925385237) was rejected by the **code gate** before review/render: narration sentence count/average and staging shape failed after full-story rewrites. The Intelligent Story Repair Engine (`mystery/studio_repair.py`) now runs before editorial review for every story genre. It preserves the existing validators; records precise rule codes, measured counts, exact private sentence IDs/offsets and staging rows; attempts a word-preserving punctuation split only when unambiguous; then batches bounded corrective patches. Only named sentence IDs and staging rows can change; a missing/invalid-length staging list may be rebuilt without changing narration. Patches are bound to a draft fingerprint, with immutable cast/title/concept/secret, no overlapping/duplicate/out-of-scope edits, and no new or worsened code findings. Failed patches roll back. Every accepted draft still passes independent full-story review, episode and Director gates.
- Repair budgets are separate and persisted in D1 alongside draft history: 2 deterministic, 2 technical local, 2 anchored editorial local and 2 connected attempts per story, all within existing global provider/story allowances. Strongly anchored editorial feedback can repair a sentence or adjacent scenes; ambiguous/global/critical feedback follows the existing structural revision route. Scope caps prevent disguised global rewrites; code never claims semantic equivalence. Provider calls and reserved/actual usage are recorded; no paid provider or quota increase. Legacy `repairs` remains readable. Whole-story code failures now consume the existing editorial revision allowance directly rather than extra blind rewrites. Owner approval cannot bypass any code check.
- Private technical recovery can reopen exactly one old **code-only** rejection without prior editorial veto, safety refusal, owner override or a competing active draft; it preserves the existing revision count, versions, usage and provider holds. Run only after regression passes. New morning/emotional or other genres are not generated as substitutes. No production rollout; real Gacrux preview and owner approval remain outstanding.
- Regression 52932442416 passed (530 Python tests, one skipped, Worker and asset checks). Live recovery 52932950299 reopened the code-only rejection, accepted a deterministic correction at the unchanged revision, then rolled back a rejected Groq patch and held before review/render. Fixed-only diagnostic codes now expose the repair failure class without sending text or triggering a provider. Live reel still open.
- Read-only diagnosis 52933176104 identified REPAIR_BASE: the model failed to echo the long cryptographic fingerprint. Code now binds the request to the exact original draft and maps short S1/T1 aliases to internal IDs; the model never echoes a digest, and stale/foreign edits still fail. A held protocol-only rollback can use its one remaining existing local attempt, only once, with no counter reset, no new story and no safety/editorial bypass. 


### What we did

- **29–30 Dec 2026:** set up the private database and its GitHub secret; saved the approved story and the characters there; removed old branches.
- **30 Dec 2026:** removed all story files, cached files and the public QA pictures; the video jobs no longer publish pictures to a branch; the evening writer gets the format instead of an old story.
- **Test cost of that:** 296 automated checks needed the old stories and were removed (453 remain, plus the video QA tests that need the engine files). Weakest now: the studio pipeline from shot scripts to the private reserve, and the retention rules (no direct tests). They should come back with stand-ins that are not stories, if the owner agrees.

### Next, one step at a time

1. One test reel to the owner's Telegram only (test runs keep no downloadable files and log no story text).
2. The owner judges it; fix what is wrong.
3. Connect the evening reel and the Telegram bot to the database, then remove `evening-state`.
4. Choose a better Hindi voice from short samples.

## Why we are changing evenings

The owner reports viewers often leave within ten seconds. Test stronger openings, earlier visual evidence and natural Hindi. Keep added spending at ₹0, preserve Claude capacity for coding and build reusable animation in code. Judge changes against actual retention at 10 seconds, completion, comments and return viewers. An AI review cannot predict these metrics reliably.

## Production map

| Stage | Where to look | What happens |
| --- | --- | --- |
| Scheduling and controls | [Cloudflare Worker](deploy/worker-next.js) | Telegram controls, scheduling and Actions dispatch. Evening commands include /evening on, off, now and skip. |
| Morning cartoon | [Morning workflow](.github/workflows/make-video.yml), director/, scripts/ | Story and shot planning, images and character assets, rendering, video QA and publishing gates. Keep the morning magical-night ending separate. |
| Evening writing | [Writer](mystery/writer.py), [queue](mystery/episode.py) | Gemini plans a series and writes parts using prior events. Existing reserve targets five evenings, up to two parts written per day. |
| Evening checks | [Story checks](mystery/check.py) | Validate retention, scenes, scare and safety before rendering. No blood, wounds, gore, suicide or abuse. |
| Evening video | [Render job](.github/workflows/evening-reel.yml), mystery/engine.py, mystery/rig.py | Hindi speech and timing drive code-drawn scenes, acting, lighting and camera. Render with FFmpeg, run mystery/qa_evening.py and provide Telegram preview. Scheduled for 5:30 pm India time. |
| Publishing | [Evening post job](.github/workflows/post-evening.yml) | Scheduled for 7 pm India time. Respect QA, owner controls and platform switches. Only confirmed posts advance state.json on evening-state. |

## Story Research Engine (experiment)

Learns techniques from reels the owner likes, his ratings and our own numbers, and briefs the writers with them. Off by default (`research: on` in .github/studio.request, or STORY_RESEARCH=on). Everything about it: [research_engine/README.md](research_engine/README.md), daily work: [DAILY_GUIDE.md](research_engine/DAILY_GUIDE.md), for agents: [skills/story-researcher](skills/story-researcher/SKILL.md). It shares the private database with the studio and cannot publish anything.

## Evening Story Studio V2 (experiment)

```text
write (Gemini → Groq → Cloudflare) → code check → independent reviews → rewrite, at most 3 → approval of the WHOLE story
→ as many episodes as the story needs (1 to 8), text unchanged → shot scripts (live scene rules) → faithfulness check → private reserve
```

| File | Job |
| --- | --- |
| [studio_rules.json](mystery/studio_rules.json), [studio_rules.py](mystery/studio_rules.py) | One place for the permanent rules, scoring, story types and limits. Loaded by writers, reviewers and code checks |
| [studio_providers.py](mystery/studio_providers.py) | One door to all providers: retries, pauses, cooldowns, own daily allowance, refusals |
| [studio_flow.py](mystery/studio_flow.py) | The story's steps. Saves after every step and continues at the failed one |
| [studio_policy.py](mystery/studio_policy.py), [studio_answers.py](mystery/studio_answers.py) | What blocks a story (one rule for every gate) and the strict readers for AI answers |
| [studio_opening.py](mystery/studio_opening.py), [qa_opening.py](mystery/qa_opening.py) | The first ten seconds: checked in the script, measured in the finished film |
| [pronounce.py](mystery/pronounce.py), [pronounce.json](mystery/pronounce.json) | What the Hindi voice really says: numbers, times, money, corrected sounds. Add wrong words to the list |
| [studio_episodes.py](mystery/studio_episodes.py) | Decides the number of episodes from the finished story |
| [studio_store.py](mystery/studio_store.py), [studio_schema.sql](mystery/studio_schema.sql), [studio_migrations](mystery/studio_migrations) | Private archive and reserve. Cloudflare D1, or a local SQLite file with the same SQL |
| [studio_report.py](mystery/studio_report.py) | Telegram summary, Markdown and JSON report, comparison of versions |
| [studio.py](mystery/studio.py) | Commands: refill, deliver, report, health, queue, requests, ask, status, cleanup |
| [worker-next.js](deploy/worker-next.js) | /story… commands. Off until the bot has the D1 binding STUDIO_DB |
| [story_studio.py](mystery/story_studio.py), [studio_run.py](mystery/studio_run.py) | First version. Its error types and network calls are still used; its own trial runner stays for comparison |

### Who does what

| Provider | Writes | Reviews | Own daily cap of the studio |
| --- | --- | --- | --- |
| Gemini Flash | first choice | never | 40 calls |
| Groq GPT-OSS 120B | second | logic and mystery | 60 calls, 120,000 tokens (free limit 200,000) |
| Cloudflare Llama 3.3 70B | third | Hindi audience | 2,500 neurons (10,000 free; the morning pictures need the rest) |
| Claude Sonnet, subscription only | never | lead editor | 8 calls, only below 80% week / 70% five hours with a reading not older than 15 minutes |

- A provider or model family that wrote **any** version of a story never reviews that story. No independent reviewer: the story waits and the owner is told.
- The first reviewed draft goes to every eligible reviewer; none sees another's opinion. After a rewrite one independent lead checks every open point by its number. "Yes" without checking them is invalid. "No" always counts, even in bad form; nobody else is asked instead.
- Approval needs: every reviewer's yes, at least 85/100 (`approval_threshold` or STUDIO_THRESHOLD), no critical problem (safety, plot hole, misleading hook, unsupported ending), no open major point, and a clean code check. Scores are editorial estimates and do not predict retention.
- When wishes contradict each other the order is safety, logic, lead editor, language.
- Temporary trouble (429, 5xx, timeout, no connection, broken JSON): at most 3 tries with growing random pauses, then a cooldown and the next writer. Login or setup errors: no retry. A safety refusal stops the story; it is never sent to another writer.
- `ANTHROPIC_API_KEY` is not used anywhere in the studio.

### Story types

Evening rotation, one step after each finished story (not after each episode): **Horror → Mystery → Suspense → Psychological twist → Interactive** (`story_types` in studio_rules.json, slot evening). Interactive stories hide fair clues and ask viewers to predict or judge in every episode; the story is always finished before, so no text may claim that comments control it. **Emotional** stories (relationships, sacrifice, regret, unexpected kindness) belong to the morning: Sunday, Monday and Wednesday in `GENRES` of worker-next.js, on this branch only until the bot is deployed.

### Dynamic episodes (29 Dec 2026)

The writer never hears about episodes. After approval ONE AI answer marks the natural scenes: where they start, what is new, which questions open and close, what proves it. Python does the rest ([studio_episodes.py](mystery/studio_episodes.py)):

- It tries every possible cut and takes the cheapest: each episode costs 10 points, an ending without curiosity, a very uneven length, an episode that answers nothing and a series longer than five cost extra. So few, strong episodes win, and the report says what a smaller number would have lost.
- An episode is only allowed with its own new reveal, contrast, urgency and proof, 95 to 235 story words (205 is comfortable) and, unless it is the last, an open question. The proof must be found word for word in the text. A repeated reveal does not count.
- Weak scenes are merged into strong ones. If no cut is good, the story goes back to the writer with the reason (for example "only 2 new reveals for 690 words") and is reviewed again. Nothing is ever filled up.
- The analyst names the central question. It must be answered, and a clue for the answer must be visible before (optional only for emotional stories). Horror and psychological stories may leave one small extra question open (`open_ending`).
- One episode means a complete story: no "Part", no "next episode". The last episode never has a cliffhanger.
- Safeguards in `episodes` of studio_rules.json: at most 8 episodes, story 110 to 1,100 words. Seconds are estimates (2.9 words a second plus 0.55 s per shot, measured with the real voice, one reel speaks at most about 165 words); a measured value can be stored as `words_per_second` in the table meta.
- No new table: plan and checks are saved in the story record. Stories with four or five parts made earlier work unchanged. The live writer, the live queue, the checks and the evening workflow on this branch also accept 1 to 6 or 8 parts.
- Ghost shots are now only demanded in horror (`scares` of the story type); scripts without that field keep the old rule.

**A new story type** is one entry in `story_types`: brief, slot (evening or morning), hook, emotional_goal, pacing, reveals, ending, boundary, ask, scares, open_ending, safety. Rotation, prompts and checks read it from there.

### Life of a story

working → paused (continues by itself) or held (needs a person) or rejected (revision limit; the owner may still approve if nothing critical is open) → ready → published. An episode counts for the reserve only when its story is approved **and** its shot script passes `check.problems`. Target: 7 evenings; new work starts only below that. One job at a time (lease), every save checks the version, ideas and episode texts are unique. `take` reserves the next episode, `confirm` marks it published only for the job that took it. If a job dies in between, the episode becomes "unclear" and the owner must say whether it was posted.

### Telegram

/storyreview [ID] · /storydraft · /storyfinal · /storycompare · /storyqueue · /storyhealth · /storyretry · /storyapprove · /storyreject [ID] wish · /storyregenerate · /storyusage. Owner only. Each decision is stored once and carried out by the next studio run. Sending back or dropping asks first. The bot and the studio job both refuse to approve past a critical problem.

### Private database

Cloudflare D1 `dadi-story-intelligence` (free plan). GitHub has the secret STUDIO_D1_TOKEN and the variable STUDIO_D1_ID. Check it with the job `.github/workflows/db-check.yml`; characters with `Character library check`. The bot has no binding to it yet; adding one means deploying the live bot and needs approval. Old texts: rejected 45 days, paused 30, published 180 (`retention_days`), removed only by `cleanup --really`. Recovery: D1 Time Travel (7 days on the free plan).

### Running it

No trigger is connected to the studio now: its job was started by a push on a branch that no longer exists. It does not work from 4:15 to 7:15 AM and 5:15 to 7:15 PM India time unless `--anyway` is given.

### Live test evidence, 29 Dec 2026

[Run 1](https://github.com/404manveer/rozekkahani-studio/actions/runs/52377676667) (mystery, before dynamic episodes): Gemini wrote, Groq gave 19/100 and Cloudflare 88/100; after two rewrites Cloudflare approved with 88 (Groq's two answers were unusable, Claude was skipped by the usage protection). The first scene script went from 23 to 21 to 1 rule problem and was then **held**, so no episode reached the reserve. Gemini timed out eight times, answered 503 four times and reached its daily limit once. Fixed afterwards: mistakes 57, 58, 60.

### Going live

Not connected: schedule, publishing from the reserve and the bot binding. Before that: the owner's approval and a private sample video.

## Editorial rules for the next integration

- Make the first ten seconds understandable to someone joining mid-series. Open on a concrete event. Give an early clue before adding backstory.
- For each part identify a new reveal, contrast, urgency with a consequence, and visible proof. Show the evidence on screen. A deadline without a consequence needs revision.
- Use natural spoken Hindi. For mysteries, give viewers enough evidence to make a choice. An occasional question such as “अगर आप रघु की जगह होते, तो किसकी बात मानते और क्यों?” invites discussion. Predictions leave the approved ending intact.
- Resolve a question in each episode. End intermediate parts on the next meaningful uncertainty. Pay off the central mystery in the finale.
- Separately compare raw and normalized Hindi narration on the same lines before changing TTS. Found on 29 Dec 2026: numbers, times, money and abbreviations were read wrongly, and pehle, shehar, behan sounded like pahale, shahar, bahan. pronounce.py corrects them; the owner still has to confirm by ear.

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

## Verification and handoff

Run from the repository root. The first command uses fakes and needs no AI keys.

```sh
python -m pytest mystery/tests/test_studio_flow.py mystery/tests/test_studio_episodes.py mystery/tests/test_story_studio.py mystery/tests/test_studio_run.py -q
python -m pytest mystery/tests -q
node tests/test_worker_evening.mjs
python -m pytest research_engine/tests -q
node --no-warnings tests/test_worker_research.mjs   # Node 22
python -m pytest tests -q
python -m assetlib.cli validate
```

For video work also follow [MISTAKES_AND_FIXES.md](MISTAKES_AND_FIXES.md). Update this README with every change (see AGENTS.md). Record what runs in production, what remains experimental, the test evidence and the next unresolved dependency. Never copy secrets or unpublished scripts into this document.

