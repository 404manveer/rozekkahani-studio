"""Command line of the evening story studio (experimental, private). Nothing here renders, posts or touches the live queue.

python -m mystery.studio refill [--new 1] [--live-state state.json] [--anyway]   continue open stories, then fill the reserve
python -m mystery.studio report ID [--dir PRIVATE_DIR]      Markdown + JSON for one story (default: newest)
python -m mystery.studio health | queue | requests | cleanup [--really]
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
    telegram("sendMessage", {"text": "🧪 Story studio test (nothing is published)\n\n" + report.summary(s)})
    telegram("sendDocument", {"caption": "Private story report"}, (f"story_{s['id']}.md", report.markdown(s).encode()))
    if not os.getenv("STUDIO_D1_ID"):                     # no private store yet: this file is the only complete copy
        telegram("sendDocument", {"caption": "Complete data of this story (scenes included). Keep this file"},
                 (f"story_{s['id']}.json", json.dumps(report.structured(s), ensure_ascii=False, indent=1).encode()))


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
        for row in store.requests():
            if row["action"] in ("posted", "notposted"):
                story, part = row["story_id"], int(row["note"] or 0)
                token = next((x["token"] for x in store.stale(clock(), 1e6) if x["story_id"] == story and int(x["part"]) == part), None)
                good = token is not None and (store.confirm if row["action"] == "posted" else store.give_back)(story, part, token, clock())
                answer = "Noted." if good else "Nothing was waiting for that answer."
            else:
                answer = studio.owner(row)
            if store.answered(row["id"], answer):
                say(f"📖 {row['story_id']}: {answer}")
        for x in store.stale(clock(), R.RULES["reserve"]["stale_publish_hours"]):
            say(f"⚠️ Nobody knows whether “{x['title']}” (part {x['part']} of {x['story_id']}) was really posted. Please look, then answer in /storyqueue. It is not posted again by itself.")
        fresh = 0
        while True:
            open_now = [s for s in store.find("working", "paused") if s["status"] == "working" or s.get("next_try", 0) <= clock()]
            if open_now:
                s = open_now[0]
                before = (s["status"], s.get("reason"))
                studio.resume(s)
                if s["status"] in ("ready", "held", "rejected"):
                    notify(s)
                elif before != (s["status"], s.get("reason")) and s["pauses"] in (1, 4, 12):
                    say(f"⏳ Story “{s['title'] or s['id']}” is saved and waits: {s['reason'][:300]}")
                if s["status"] == "paused":
                    break                                  # the providers are busy: more work now would only burn allowance
                continue
            if store.stock() >= want or fresh >= new or store.find("paused"):
                break
            studio.new(flow.sequence(store))
            fresh += 1
        print("Reserve:", store.stock(), "of", want, "evenings")
        return 0
    finally:
        store.set("health", health(store, clock()), clock())
        store.unlease("studio", me)


def health(store, now):
    rows = [f"Reserve: {store.stock()} of {R.RULES['reserve']['evenings']} evenings", f"Next genre: {flow.sequence(store)}"]
    ai = Providers(store, clock=lambda: now)
    for name in NEEDS:
        used = store.usage(name, now)
        rows.append(f"{name}: {ai.why_not(name) or 'available'} · today {used['calls']} calls, {int(used['tokens_in']) + int(used['tokens_out'])} tokens")
    return "\n".join(rows + [f"cooling: {c['name']} – {c['reason']}" for c in store.cooldowns(now)] + [f"{s['id']}: {report.status_line(s)}" for s in store.find("working", "paused", "held", "rejected")])


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("command", choices="refill report health queue requests cleanup ask status tell".split())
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
        print("Saved" if store.request(f"cli:{story}:{action}:{int(now)}", story, action, a.note, now) else "Already there")
    else:
        rows = [store.load(a.args[0])] if a.args else sorted(store.find("ready", "held", "rejected", "paused", "working"), key=lambda s: s["created"])[-1:]
        if not rows or not rows[0]:
            raise Hold("story not found")
        if a.command == "tell":
            return tell(rows[0])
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
