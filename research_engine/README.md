# Story Research and Intelligence Engine (experiment, version 1)

Learns how good short stories hold attention and gives that knowledge to our own writers. It never collects other people's stories. ₹0, no new service, off by default.

```text
reel you like ─► record (you + Claude or ChatGPT in the browser) ─► honesty checks ─► your rating and OK ─► private database
                                                                                                            │
own library (93 techniques) + your taste + our own numbers ─► short briefing ─► 5 concepts ─► independent choice ─► Story Studio ─► reviews as before
```

Daily work for the owner: [DAILY_GUIDE.md](DAILY_GUIDE.md). For AI agents: [the researcher skill](../skills/story-researcher/SKILL.md).

## Status, 29 December 2026

| Feature | Status |
| --- | --- |
| Library: 32 openings, 25 psychology, 10 suspense, 10 twists, 8 endings, 8 interactions, with own Hindi examples | Implemented and tested |
| Command line, records, checks, ratings, notes, retrieval, reports, learning rules, backup, expiry | Implemented and tested |
| Real demonstration with our own published reel (script only) | Done, see the skill's examples |
| Story Studio link (`STORY_RESEARCH=on`): briefing, five concepts, independent choice | Implemented and tested with pretend providers; live verification open |
| Reading a transcript with a free AI | Implemented and tested with pretend providers; live verification open |
| Telegram commands | Implemented and tested; blocked by set-up (bot binding, deployment needs approval) |
| Lasting memory in Cloudflare D1 | Implemented, REST format tested; blocked by set-up |
| Automatic numbers from Meta and YouTube | Planned; now typed in with `result` |
| Vector search | Planned; not needed below about 2,000 references |

## Files

| File | Job |
| --- | --- |
| `knowledge/*.json` | Our own techniques. Edit here; the database is updated by itself and keeps status and uses |
| `schemas/reference.schema.json`, `check.py` | Form of a record and the honesty rules |
| `urls.py`, `text.py` | One form per link; Hindi and English comparison |
| `store.py`, `migrations/` | Database. Each migration file runs once |
| `retrieve.py` | Search, briefing for writers, originality comparison |
| `learn.py`, `reports.py` | What numbers and ratings say; daily, weekly, monthly report |
| `ideas.py` | The only AI use: transcripts and concepts, through the studio's providers and limits |
| `cli.py` | Commands: `python -m research_engine --help` |
| `config.json` | Counts, weights, limits, 70/20/10 mix |

## Database

### Genre-specific research collections (31 December 2026)

One engine, one D1 schema; the genre is the collection key, and the story type registry defines its slot. Morning: emotional, lesson, motivation. Evening: horror, mystery, suspense, psychological, interactive. No tables per genre and no automatic fallbacks to unrelated genres.

- Start a session: `python -m research_engine start "opening hooks" --genre lesson`. Record each reference's actual genre during import; approve after viewing and rating.
- Request the writer briefing: `python -m research_engine context lesson` (or horror, motivation, etc.).
- Approved reference counts, owner ratings, genre-specific notes, repetition and checked episode retention evidence are scoped. Unclassified legacy results do not count as genre evidence. Explicitly global notes remain shared. Technique compatibility is tagged in the reusable library; the global status is not proof for a particular genre.
- The migration `0003_genre.sql` adds indexes without deleting existing records. New categories start without research evidence, not fake findings. Add more types via the centralized registry and compatible technique tags. Global originality checks continue to prevent duplicate plots across slots.


Decision of the owner: Cloudflare D1 now, no vector or other database. The tables start with `research_` and live in the **same** database as the Story Studio, so there is one set-up and stories, episodes, provider usage and cooldowns are not stored twice. Locally the same SQL runs in SQLite (`~/.dadi-research/research.db` or RESEARCH_DB, never inside the repository).

```mermaid
erDiagram
  research_sessions ||--o{ research_refs : contains
  research_refs ||--o{ research_observations : has
  research_refs ||--o{ research_timeline : has
  research_refs ||--o{ research_metrics : "public numbers, 30 days"
  research_refs ||--o{ research_feedback : "owner's rating"
  research_refs ||--o{ research_ref_techniques : shows
  research_techniques ||--o{ research_ref_techniques : "seen in"
  research_techniques ||--o{ research_uses : "used in"
  stories ||--o{ research_uses : ""
  stories ||--o| research_concepts : "chosen idea"
  stories ||--o{ research_results : "our own numbers"
  research_techniques ||--o{ research_experiments : tests
```

Also: research_notes (taste, mistakes, rule ideas), research_reports, research_jobs (wishes from Telegram, at most three tries), research_library (version), research_migrations.

Free limits (Cloudflare documentation, checked 29 December 2026): 5 million rows read and 100,000 written a day, 500 MB per database, 10 databases. Since September 2026 queries fail after the daily limit until midnight UTC; the studio then waits. Estimate for three months with 450 records: about 10,000 rows and 5 to 10 MB. The demonstration used 108 rows. KV is not used: a second store for cooldowns would only be another place to go wrong.

Recovery: D1 Time Travel (7 days on the free plan) and `backup FILE` / `restore FILE` outside the repository. Expiry: `expire --really` removes public numbers after 30 days and, one year after the last change, creator, link and facts about somebody else's video. Our own judgement stays.

## How retrieval decides

Points for genre, matching words (Hindi spelling variants are the same word; "सुराग" also finds "evidence"), letters, point of view, status, the owner's ratings (many count more than one), our own numbers, evidence, what the engine can draw, minus repetition in the last 21 days. It compares words, not meaning, and proves neither originality nor copying.

A briefing holds five techniques, three openings, two twists, one ending, one viewer question, taste, mistakes, worn techniques, own numbers and earlier plots to avoid, at most 5,200 characters. It never contains text from references. Without research it says so and uses the library only.

## Learning rules

experimental → observed (approved reference) → promising (rated 7 or more in three references) → proven or underperforming (own numbers).

Own numbers count like this since step 3 (29 Dec 2026):

- A number belongs to one episode on one platform: `result hor-261229-1a2b3c:2 instagram retention_10s 61 --source "Instagram Insights"`, or in Telegram `/researchresult hor-261229-1a2b3c 2 instagram retention_10s 61`.
- Planned is not used. The independent checker of the episodes names where a technique can really be recognised, with words from that episode; code compares the words. Episodes that nobody checked never count as "without it".
- Several reels of one story are one observation. Needed: five stories with and five without it, 10% better, and better in at least 70% of all single comparisons (`wins` in config.json).
- Every platform and measure keeps its own result, because each platform counts a play in its own way. When they disagree, the verdict is "mixed" and nothing changes.
- The weekly report also shows the ten-second retention by genre, form, place in the story, length and opening. These are facts with their number of stories, no conclusions.

`learn` only proposes; `learn --apply` changes. Popular foreign reels can never make a technique proven. All results are called associations. The 70/20/10 mix starts with 12 own items.

## Set-up by the owner, once

1. Cloudflare → D1 → create the database `dadi-story-intelligence`.
2. Cloudflare → API tokens → create one token with only **Account · D1 · Edit**. GitHub → Settings → Secrets → STUDIO_D1_TOKEN. Do not send it in a chat.
3. GitHub → Settings → Variables → STUDIO_D1_ID = the database ID.
4. The tables are made by the first run. Bot commands later: binding STUDIO_DB in the Worker and a deployment, after approval.

Without this everything works locally, but a GitHub run forgets its data at the end.

## Tests

```sh
python -m pytest research_engine/tests -q          # needs jsonschema and pytest
node --no-warnings tests/test_worker_research.mjs   # Node 22
```

## Safety and rollback

Public repository: no records, ratings, transcripts or story ideas belong here; the only example is our own published reel. Text of references is treated as data; records that look like instructions to an AI are refused. The engine opens no page. Switch off: leave out STORY_RESEARCH, or remove the bot binding. Remove: delete the branch; the research_ tables can stay or be dropped, no other part reads them.

