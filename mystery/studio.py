"""Command line of the evening story studio (experimental, private). Nothing here renders, posts or touches the live queue.

python -m mystery.studio refill [--new 1] [--live-state state.json] [--anyway]   continue open stories, then fill the reserve
python -m mystery.studio report ID [--dir PRIVATE_DIR]      Markdown + JSON for one story (default: newest)
python -m mystery.studio health | queue | requests | cleanup [--really]
python -m mystery.studio deliver [--tries 5]                send what the owner has not received yet (exit code 4: still waiting)
python -m mystery.studio status | tell                       status of the newest story (no story text) | send its report to the owner again
python -m mystery.studio ask ID approve|reject|regenerate|retry [--note TEXT]"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import secrets
import sys
import time
import urllib.request

from . import studio_flow as flow, studio_report as report, studio_rules as R, studio_run as net
from .story_studio import Hold, Outage, Unavailable
from . import studio_pause
from .studio_providers import NEEDS, Providers, WRITERS
from .studio_store import Changed, connect, scrub

LEASE = 45 * 60


def quiet(now):
    "the live channel works at these times with the same free keys: morning 4:15-7:15, evening 5:15-7:15 PM India time"
    t = datetime.fromtimestamp(now, timezone.utc)
    m = t.hour * 60 + t.minute
    return m >= 22 * 60 + 45 or m < 105 or 11 * 60 + 45 <= m < 13 * 60 + 45


def telegram(method, fields, document=None):
    "only ever to the owner's own chat; quiet when the keys are not there"
    token, chat = os.getenv("BOT_TOKEN"), os.getenv("OWNER_CHAT_ID")
    if not token or not chat:
        return False
    edge = secrets.token_hex(12)
    body = b"".join(f'--{edge}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in dict(fields, chat_id=chat).items())
    if document:
        name, data = document
        body += f'--{edge}\r\nContent-Disposition: form-data; name="document"; filename="{name}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode() + data + b"\r\n"
    request = urllib.request.Request(f"https://api.telegram.org/bot{token}/{method}", body + f"--{edge}--\r\n".encode(), {"Content-Type": f"multipart/form-data; boundary={edge}"})
    try:
        with urllib.request.urlopen(request, timeout=60) as answer:
            return bool(json.load(answer).get("ok"))
    except (OSError, ValueError):                         # the address contains the token: never show the error text
        print("Telegram did not accept the message")
        return False


def tell(s):
    "a finished, held or rejected story: summary, and the full report as a private file"
    good = telegram("sendMessage", {"text": "🧪 Story studio test (nothing is published)\n\n" + report.summary(s)})
    good = good and telegram("sendDocument", {"caption": "Private story report"}, (f"story_{s['id']}.md", report.markdown(s).encode()))
    if good and not os.getenv("STUDIO_D1_ID"):            # no private store yet: this file is the only complete copy
        good = telegram("sendDocument", {"caption": "Complete data of this story (scenes included). Keep this file"},
                        (f"story_{s['id']}.json", json.dumps(report.structured(s), ensure_ascii=False, indent=1).encode()))
    return good


def deliver(store, now, notify=tell, say=lambda text: telegram("sendMessage", {"text": text})):
    """Sends what is still waiting for the owner. Only an accepted message is crossed off; after a failure the rest waits.
    A message can arrive twice when Telegram accepts it and the line breaks at that moment, but it can never get lost. -> how many are left"""
    waiting = store.unsent(now)
    for n, row in enumerate(waiting):
        s = store.load(row["story_id"]) if row["story_id"] else None
        news = s and "drafts" in s and row["id"].endswith(f":{s['version']}")          # an older state of the story is no news any more
        good = say(row["body"]) if not row["story_id"] else notify(s) if news else True
        store.was_sent(row["id"], now, good is not False)
        if good is False:
            return len(waiting) - n
    return 0


def decision(store, studio, row, now):
    "-> the answer to one tap of the owner"
    if row["action"] not in ("posted", "notposted"):
        return studio.owner(row)
    part = int(row["note"]) if str(row["note"]).isdigit() else 0
    x, wish = store.episode(row["story_id"], part), "published" if row["action"] == "posted" else "ready"
    # Never infer the intended attempt from the newest job. Old, unbound
    # buttons and requests must be answered again from the current queue.
    attempt = x and x["attempt_id"]
    if not attempt or row.get("id") != f"{row['story_id']}:out:{part}:{attempt}":
        return "This publication decision is old. Please check /storyqueue again."
    if x["status"] == "unclear" or (wish == "published" and x["status"] == wish):
        apply = store.confirm if wish == "published" else store.give_back
        apply(row["story_id"], part, x["token"], now, attempt=attempt)
        x = store.episode(row["story_id"], part)
    if x and x["attempt_id"] == attempt and x["status"] == wish:
        return "Noted."
    return "Nothing was waiting for that answer."


def known_ideas(path):
    "titles and premises that the live channel already told (read only)"
    if not path or not Path(path).exists():
        return []
    live = json.loads(Path(path).read_text(encoding="utf-8"))
    return [str(h)[:300] for h in live.get("history", [])] + [f"{p['series_title']}: {p.get('premise', '')}"[:300] for p in (live.get("plan"), live.get("next_plan")) if p]


def note_state(store, now):
    seen = net.usage_state()
    store.set("claude_usage", json.dumps(seen), now)
    store.set("last_run", str(int(now)), now)


def refill(store, ai, *, new=1, known=(), clock=time.time, notify=tell, say=lambda text: telegram("sendMessage", {"text": text}), want=None, research=None):
    """Answers the owner, continues what is open, then writes new stories until the reserve is full. Only one job at a time."""
    me, now = secrets.token_hex(6), clock()
    if not store.lease("studio", me, now, LEASE):
        print("Another studio job is running")
        return 0
    want = want or R.RULES["reserve"]["evenings"]
    try:
        note_state(store, now)
        studio = flow.Studio(store, ai, clock=clock, known=known, research=research)

        def still_mine():
            "before every question: this job keeps its lock alive, or stops when another job has taken over"
            if not store.lease("studio", me, clock(), LEASE):
                raise Changed("another job has taken over")
        ai.before = still_mine
        for row in store.requests():
            try:
                answer = decision(store, studio, row, clock())
            except Changed:
                continue                                   # somebody saved the story at this moment: the request waits for the next run
            except Unavailable:
                raise
            except Exception as exc:                       # one strange request must not stop the studio
                answer = f"This could not be carried out ({type(exc).__name__})."
            store.answered(row["id"], answer, f"📖 {row['story_id']}: {answer}", clock())
        for x in store.stale(clock(), R.RULES["reserve"]["stale_publish_hours"]):
            store.post(f"stale:{x['story_id']}:{x['part']}:{x['since']}:{int(clock()) // 86400}", f"⚠️ Nobody knows whether “{x['title']}” (part {x['part']} of {x['story_id']}) was really posted. Please look, then answer in /storyqueue. It is not posted again by itself.", clock())
        deliver(store, clock(), notify, say)
        if research:
            try:
                research.catch_up(store)
            except Exception as exc:                       # research never stops the studio
                print("Research note failed", type(exc).__name__)
        fresh = 0
        while True:
            open_now = [s for s in store.find("working", "paused") if R.TYPES.get(s["genre"], {}).get("slot") == "evening" and (s["status"] == "working" or s.get("next_try", 0) <= clock())]
            if open_now:
                s = open_now[0]
                before = (s["status"], s.get("reason"))
                studio.resume(s)
                if before != (s["status"], s.get("reason")) and s["pauses"] in (1, 4, 12):
                    store.post(f"pause:{s['id']}:{s['version']}", f"⏳ Story “{s['title'] or s['id']}” is saved and waits: {s['reason'][:300]}", clock())
                deliver(store, clock(), notify, say)
                if s["status"] == "paused":
                    break                                  # the providers are busy: more work now would only burn allowance
                continue
            if store.coverage()["prepared"] >= want or fresh >= new or any(R.TYPES.get(s["genre"], {}).get("slot") == "evening" for s in store.find("paused")):
                break
            studio.new(flow.sequence(store))
            fresh += 1
        print(reserve_line(store, want))
        return 0
    finally:
        ai.before = lambda: None
        store.set("health", health(store, clock()), clock())
        store.unlease("studio", me)


def reserve_line(store, want):
    c = store.coverage()
    text = f"Reserve: {c['evenings']} of {want} evenings can be shown now, from {c['stories']} stories"
    if c["publishing"]:
        text += f" · {c['publishing']} being published"
    if c["unclear"]:                                       # more stories would not help: they would wait behind it too
        text += f" · ⚠️ {c['blocked']} more are blocked by {c['unclear']} unconfirmed episode(s): answer in /storyqueue"
    return text


def health(store, now):
    rows = [reserve_line(store, R.RULES["reserve"]["evenings"]), f"Next genre: {flow.sequence(store)}"]
    ai = Providers(store, clock=lambda: now)
    for name in NEEDS:
        used = store.usage(name, now)
        rows.append(f"{name}: {ai.why_not(name) or 'available'} · today {used['calls']} calls, {int(used['tokens_in']) + int(used['tokens_out'])} tokens")
    return "\n".join(rows + [f"cooling: {c['name']} – {c['reason']}" for c in store.cooldowns(now)] + [f"{s['id']}: {report.status_line(s)}" for s in store.find("working", "paused", "held", "rejected")])


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("command", choices="refill report health queue requests cleanup ask status tell deliver".split())
    p.add_argument("--tries", type=int, default=1, help="deliver: how often, with growing pauses")
    p.add_argument("args", nargs="*")
    p.add_argument("--new", type=int, default=R.RULES["reserve"]["max_new_stories_per_run"])
    p.add_argument("--live-state")
    p.add_argument("--after", choices=R.RULES["genres"], help="the last genre the live channel finished, for a still empty reserve")
    p.add_argument("--anyway", action="store_true", help="also work while the live channel uses the free keys")
    p.add_argument("--dir", default=".")
    p.add_argument("--note", default="")
    p.add_argument("--really", action="store_true")
    a = p.parse_args(argv)
    now = time.time()
    if a.command == "refill":
        if studio_pause.REVIEW_PAUSED:
            print(studio_pause.PAUSE_CODE)
            return 3
        if os.getenv("STUDIO_FREE_ONLY_CONFIRMED") != "yes":
            raise Hold("set STUDIO_FREE_ONLY_CONFIRMED=yes after checking that no provider account can bill you")
        if quiet(now) and not a.anyway:
            print("The live channel is working now; the studio waits for its next run")
            return 0
    store = connect()
    if a.command == "refill":
        if a.after and not store.last_genre():
            store.set("last_live_genre", a.after, now)
        research = None
        if os.getenv("STORY_RESEARCH") == "on":            # experiment, off by default
            from research_engine.ideas import Research
            from research_engine.store import connect as research_store
            research = Research(research_store(time.time))
        return refill(store, Providers(store), new=max(0, min(a.new, 2)), known=known_ideas(a.live_state), research=research)
    if a.command == "health":
        print(health(store, now))
    elif a.command == "queue":
        for q in store.queue():
            print(q["seq"], q["story_id"], "part", q["part"], q["status"])
    elif a.command == "requests":
        print(json.dumps(store.requests()))
    elif a.command == "cleanup":
        print(("Removed" if a.really else "Would remove"), store.cleanup(now, R.RULES["retention_days"], a.really))
    elif a.command == "ask":
        story, action = a.args
        seen = store.load(story)
        print("Saved" if store.request(f"cli:{story}:{action}:{seen['version'] if seen else 0}", story, action, a.note, now) else "Already there")
    elif a.command == "deliver":                          # the last step of a job: exit code 4 = something is still undelivered
        for n in range(max(1, a.tries)):
            left = deliver(store, time.time())
            if not left:
                break
            print("Not delivered yet:", left)
            if n + 1 < a.tries:
                time.sleep(min(600, 30 * 2 ** n))
        return 4 if left else 0
    else:
        rows = [store.load(a.args[0])] if a.args else sorted(store.find("ready", "held", "rejected", "paused", "working"), key=lambda s: s["created"])[-1:]
        if not rows or not rows[0]:
            raise Hold("story not found")
        if a.command == "tell":
            return 0 if tell(rows[0]) else 4
        if a.command == "status":
            s = rows[0]
            print("STATUS", s["status"], "stage", s["stage"], "revision", s["revision"], "drafts", len(s["drafts"]), "reviews", len(s["reviews"]), "parts", len(s["scripts"]))
            for r in s["reviews"]:
                print("REVIEW", r["provider"], "revision", r["revision"], "approve" if r["approved"] else "change", r["total"])
            return 3 if s["status"] == "paused" else 0
        folder = Path(a.dir)
        for name, text in ((f"story_{rows[0]['id']}.md", report.markdown(rows[0])), (f"story_{rows[0]['id']}.json", json.dumps(report.structured(rows[0]), ensure_ascii=False, indent=1))):
            with os.fdopen(os.open(folder / name, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
                f.write(text)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (Hold, Unavailable, Changed) as exc:
        sys.exit("Story studio stopped: " + scrub(str(exc))[:300])
    except Exception as exc:                              # the type is enough; the text could contain a draft
        sys.exit("Story studio stopped: " + type(exc).__name__)

