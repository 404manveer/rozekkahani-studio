# Reliability audit of 29 December 2026: what was wrong and what guards it now

Baseline: commit e249e8b. Every row had a failing check before the change. Tests: `mystery/tests/test_studio_reliability.py` (steps 1 and 2),
`mystery/tests/test_studio_story.py` (step 4), `mystery/tests/test_studio_chaos.py` (random bad days), `research_engine/tests/test_research.py` (step 3).

| ID | Was | Now | Where |
| --- | --- | --- | --- |
| P0-01 | A critical point called "minor" was approved | One rule for every gate: critical kinds always block, unknown kinds are at least major | studio_policy.py, `_gate` |
| P0-02 | A "no" was lost when the second question failed | The no is stored before the second question and belongs to exactly that text | `ask_reviewer`, `refusals` |
| P0-03 | Broken faithfulness answers released a story | Strict reader; any named problem is a no; unreadable is asked once more, then somebody else | studio_answers.py |
| P0-04 | Cleanup could delete a story that had just been approved | Deleting only happens for a story that really is `cleaned`; interrupted cleanups are completed | `_sweep` |
| P0-05 | One reject could run twice; old decisions hit new texts | Decision, effects, done mark and answer in one group; the version the owner saw must still be there | `store.decide` |
| P0-06 | An interrupted confirmation was never completed | One group; asking again with the same token succeeds and repairs | `store.confirm` |
| P0-07 | A finished story was lost when Telegram failed | Delivery list `outbox`; a job without delivery fails visibly before anything is deleted | `deliver`, workflow |
| P0-08 | Only 12 issues were read | All are read, critical ones first; other forms are read too | studio_answers.py |
| N-1 | A faithfulness no was forgotten when the repair failed | Open repairs are saved and come before the next question | `faith_open` |
| N-2 | One odd answer crashed the job and blocked every story | Unreadable forms are retried; a surprise holds only that story | `advance`, BROKEN |
| N-3 | Retry could turn a no into a yes without a change | Retry repairs first; an unchanged text is not a repair | `owner`, FAITH-001 |
| P1-01, N-4 | Groq could never write scenes or long rewrites | Three forms: full, short, and only the broken shots; long rewrites by passages; a question that cannot fit is not sent | `ask_writer`, `_few_shots`, `_passages` |
| P1-02 | Budget guessed too low, failures not counted, summer time wrong | The maximum is booked before the question in one conditional write and settled afterwards; Google's own day | `reserve`, `settle`, `usage_day` |
| P1-03 | No limit per story | `story_budget` in studio_rules.json; then held with a clear way on | `Spent` |
| P1-04 | Blocked evenings counted as stock | Separate numbers: can be shown now, blocked, unconfirmed, being published | `coverage`, bot |
| P1-05 | Half-done reject and regenerate; no lock renewal; no versions | Groups; lock renewed before every question; `studio_migrations` | studio_store.py |
| P3-02 | "Smallest number" was not true | Every number of episodes is compared; the reason names what the smaller one would lose | `options`, `reason` |
| P3-03 | A story without a central question passed | The question is named by the analyst, must be answered, and needs a visible clue before | `central` |
| P3-04 | Failed checks had no effect | Mandatory, review or information (`LEVEL`); open remarks go to the scene writer and the report | studio_episodes.py |
| P3-05 | "कुछ" counted as reveal, contrast and urgency | Empty phrases do not count; reviewers judge the chain of the four principles | `generic`, reviewer rules |
| P3-06 | Only the first line was checked | Six opening rules for the script, and a measurement of the finished film | studio_opening.py, qa_opening.py |
| P3-07 | Length guessed, shortening hidden, numbers read wrongly | Measured speed (within 3% on three parts), words to shorten are shown, pronunciation list | `seconds`, pronounce.py |
| P3-08 | Genre and way of telling were one thing | `forms` take turns inside every genre; the interactive type stays | studio_rules.json |
| P3-09 | An old plot in new words was not recognised | Seven building blocks in fixed words; six equal ones are refused | `building_blocks` |
| P4-01 | Numbers belonged to the whole story | Per episode; planned and really found techniques are separate; stories are counted, not reels | 0002_episodes.sql |
| P4-02 | The first platform decided | One result per platform and measure; disagreement is "mixed" and proves nothing | learn.py |

Not done on purpose: moving code into many small files (P2-01, P2-02). It would have hidden mistakes in this change. The live writer stays as it is (P2-05).

Open: D1 itself, all AI steps with real providers after this change, and whether viewers stay longer. Only real numbers can show the last one.

## Owner decisions and publication attempts (migration 0004)

- P0-09. Dependent writes require the exact decision marker on the updated story. A concurrent save reaching the same version no longer authorizes deletion, a replacement, a completion receipt or a success message.
- P0-10. A replacement ID conflict leaves the original and the pending request intact. Regeneration uses a strict insert inside the batch so an insertion error rolls back the withdrawal.
- P0-11. Each publication attempt gets a new public identifier separate from the job token. The queue, callback, request and final database write check that same attempt. An expired decision cannot settle a later attempt.

Upgrade the studio database with the new Python code before enabling the corresponding Worker. Keep the old publisher and consumers stopped during the upgrade. Existing publishing and unclear attempts get handles once. Old publication buttons and pending timestamp-only answers expire intentionally. Check the actual post and use a fresh /storyqueue message to answer again. Do not retry a post just because an old button expired.

Verify with mystery/tests/test_studio_decisions.py and tests/test_worker_studio.mjs. These exercise local SQLite. Verify migration and batch rollback on an isolated D1 database before enabling live publishing.
