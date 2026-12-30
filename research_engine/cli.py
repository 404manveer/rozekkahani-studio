"""Commands of the research engine. Private data stays in the private database; nothing is written into the repository.

  start "objective" [--genre horror]     begin today's session          end                       close it
  add LINK|own:NAME|file:NAME [--focus hook]   remember a reference      pending                   what still waits
  template                               empty research record           import FILE.json [--transcript FILE]
  study ID --transcript FILE             let a free AI read a transcript show ID | approve ID | reject ID
  feedback ID interest=8 hook=9 next_episode=yes favourite="..."         note like|dislike|mistake|rule_idea "text" [--genre horror]
  find "question" [--kind hook] [--genre horror] [-n 5]                  context GENRE             briefing for a new story
  result ITEM PLATFORM METRIC VALUE --source "Meta Insights" [--day 2027-01-02] [--story ID --part 2]   (ITEM = STORY:2 fills both in)
  report daily|weekly|monthly [--day 2026-12-29]                         learn [--apply]           proposed status changes
  jobs                                   work on wishes from Telegram    status | backup FILE | restore FILE | expire [--really]"""
import argparse
import json
import os
from pathlib import Path
import sys
import time

from mystery.story_studio import Hold, Unavailable
from mystery.studio_store import scrub

from . import reports, retrieve
from .learn import apply, proposals
from .store import SCORES, YESNO, Problem, connect, day
from .urls import BadLink

TEMPLATE = {"schema": 1, "reference": {"url": "https://...", "language": "hindi", "genre": "horror", "method": "watched_in_browser", "permission": "public_viewing", "duration": 45},
            "available": {"video": True, "audio": True, "transcript": False, "screenshots": False, "watched_from": 0, "watched_to": 45},
            "structure": {"premise": "abstract, no names", "perspective": "third", "hook_mechanism": "", "central_question": "", "first_reveal": "", "boring_parts": [], "interesting_because": []},
            "observations": [{"area": "hook", "origin": "fact", "text": "what is really visible or audible, in your own words", "evidence": "video", "confidence": "high"}],
            "timeline": [{"start": 0, "end": 2, "purpose": "stop scrolling", "event": "", "question_opened": "", "curiosity": 1, "evidence": "video"}],
            "techniques": [{"id": "HOOK_001", "note": "", "confidence": "medium"}], "metrics": [], "owner": {}}


def inside_repo(path):
    root = Path(__file__).resolve().parents[1]
    return root in Path(path).resolve().parents


def answers(pairs):
    out = {}
    for pair in pairs:
        name, _, value = pair.partition("=")
        low = value.strip().lower()
        if name in YESNO:
            if low not in ("yes", "no", "true", "false", "1", "0", "हाँ", "नहीं"):
                raise Problem(f"{name} needs yes or no")
            out[name] = low in ("yes", "true", "1", "हाँ")
        elif name in SCORES:
            try:
                out[name] = float(value)
            except ValueError:
                raise Problem(f"{name} needs a number from 0 to 10") from None
        else:
            out[name] = value
    return out


def work(store, ai=None, most=6):
    "wishes that the Telegram bot stored: records, observations, story ideas. Each is done once; trouble is retried at most three times"
    from . import ideas
    store.seen()
    done = []
    for _ in range(most):
        j = store.next_job()
        if not j:
            break
        again = False
        try:
            if j["kind"] == "import":
                rid = store.save_record(json.loads(j["payload"]))
                answer = f"Saved as {rid}. Approve it with /researchpending"
            elif j["kind"] == "observe":
                ref = store.ref(j["ref_id"])
                if not ref:
                    raise Problem("this reference is not known")
                store.feedback(ref["id"], {"notes": j["payload"]})
                answer = "Your observation is saved"
            elif j["kind"] == "transcript":
                if ai is None:
                    raise Unavailable("no AI provider in this run")
                ideas.study(store, ai, j["ref_id"], j["payload"])
                answer = f"{j['ref_id']} was analysed from its transcript. Please check and approve it"
            elif j["kind"] == "result":
                x = json.loads(j["payload"])
                store.result(str(x["item"]), str(x["platform"]), str(x["metric"]), float(x["value"]), str(x["day"]), "typed by the owner in Telegram", str(x.get("story") or ""), part=int(x.get("part") or 0))
                answer = f"Saved: {x['item']} {x['platform']} {x['metric']} {x['value']}"
            elif j["kind"] == "report":
                answer = "Report ready" if reports.build(store, j["ref_id"])[1] else "Report ready, but there is little data"
            else:
                answer = "Unknown wish"
        except (Problem, BadLink, ValueError, KeyError, TypeError) as exc:
            answer = "Not possible: " + str(exc)[:500]
        except (Unavailable, Hold) as exc:
            answer, again = "Waiting: " + str(exc)[:200], True
        done.append((j["kind"], store.job_done(j, answer, again), answer))
    return done


def main(argv=None, store=None, out=print):
    p = argparse.ArgumentParser(prog="python -m research_engine", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices="start end add pending template import study show approve reject feedback note find context result report learn jobs status backup restore expire".split())
    p.add_argument("args", nargs="*")
    for name in ("--genre", "--focus", "--transcript", "--kind", "--source", "--day", "--story"):
        p.add_argument(name, default="")
    p.add_argument("-n", type=int, default=5)
    p.add_argument("--part", type=int, default=0)
    p.add_argument("--apply", action="store_true")
    p.add_argument("--really", action="store_true")
    a = p.parse_intermixed_args(argv)
    if a.command == "template":
        return out(json.dumps(TEMPLATE, ensure_ascii=False, indent=1))
    s = store or connect(time.time)
    need = lambda n: a.args if len(a.args) >= n else p.error(f"{a.command} needs {n} value(s)")
    read = lambda name: Path(name).read_text(encoding="utf-8")
    if a.command == "start":
        sid = s.start(need(1)[0], a.genre)
        ctx = retrieve.context(s, a.genre) if a.genre in retrieve.GENRES else None
        out(f"Session {sid}. Known so far: {len(s.refs('approved'))} approved references, {len(s.refs('submitted', 'blocked', 'analysed'))} waiting.")
        for title, rows in (("You like", s.notes("like")), ("You dislike", s.notes("dislike")), ("Earlier mistakes", s.notes("mistake"))):
            out(title + ": " + ("; ".join(r["text"] for r in rows[:5]) or "nothing noted"))
        if ctx:
            out("Worth looking for: " + ", ".join(t["name"] for t in ctx["chosen"]["hooks"]))
    elif a.command == "end":
        out("Closed" if s.end() else "No session was open")
    elif a.command == "add":
        for x in need(1):
            rid, new = s.submit(own_item=x, focus=a.focus or "everything") if x.startswith(("own:", "file:")) else s.submit(x, focus=a.focus or "everything")
            out(f"{rid} {'saved' if new else 'was already there'}")
    elif a.command == "pending":
        for r in s.refs("submitted", "blocked", "analysed"):
            out(f"{r['id']} {r['status']:9} {r['url'] or r['ref_key']}")
    elif a.command == "import":
        rid = s.save_record(json.loads(read(need(1)[0])), read(a.transcript) if a.transcript else "")
        out(f"{rid} saved with status {s.ref(rid)['status']}. Look at it, then: approve {rid}")
    elif a.command == "study":
        from mystery.studio_providers import Providers
        from mystery.studio_store import Store
        from .ideas import study
        if not a.transcript:
            p.error("study needs --transcript FILE (or read it yourself and use import)")
        study(s, Providers(Store(s.db)), need(1)[0], read(a.transcript))
        out("Analysed from the transcript only. Look at it, then approve")
    elif a.command == "show":
        out(json.dumps(s.details(need(1)[0]), ensure_ascii=False, indent=1))
    elif a.command in ("approve", "reject"):
        out("Done" if s.decide(need(1)[0], a.command == "approve") else "Not possible: it must be analysed first")
    elif a.command == "feedback":
        s.feedback(need(2)[0], answers(a.args[1:]))
        out("Saved")
    elif a.command == "note":
        s.note(need(2)[0], " ".join(a.args[1:]), a.genre)
        out("Saved")
    elif a.command == "find":
        rows = retrieve.Retriever(s, genre=a.genre if a.genre in retrieve.GENRES else None).find(need(1)[0], a.genre, (a.kind,) if a.kind else (), n=a.n)
        for t in rows:
            out(f"{t['id']} {t['name']} [{t['status']}] score {t['score']}: " + " > ".join(t["structure"]))
        if not rows:
            out("Nothing fits. Try other words.")
    elif a.command == "context":
        if need(1)[0] not in retrieve.GENRES:
            p.error("genre: " + ", ".join(retrieve.GENRES))
        out(retrieve.briefing(retrieve.context(s, a.args[0])))
    elif a.command == "result":
        item, platform, metric, value = need(4)[:4]
        s.result(item, platform, metric, float(value), a.day or day(s.now()), a.source, a.story, part=a.part)
        out("Saved")
    elif a.command == "report":
        out(reports.build(s, need(1)[0], a.day or None)[0])
    elif a.command == "learn":
        rows = proposals(s)
        for tid, old, new, why in rows:
            out(f"{tid}: {old} → {new}. {why}")
        out(f"{apply(s, rows)} changed" if a.apply else f"{len(rows)} proposal(s); nothing changed without --apply")
    elif a.command == "jobs":
        ai = None
        if any(os.getenv(k) for k in ("GROQ_API_KEY", "GEMINI_API_KEY")):
            from mystery.studio_providers import Providers
            from mystery.studio_store import Store
            ai = Providers(Store(s.db))
        for kind, state, _ in work(s, ai):
            out(f"{kind}: {state}")
    elif a.command == "status":
        out(json.dumps(s.counts()))
    elif a.command == "backup":
        if inside_repo(need(1)[0]):
            raise Problem("a backup must not lie inside the public repository")
        with os.fdopen(os.open(a.args[0], os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            json.dump(s.backup(), f, ensure_ascii=False)
        out("Saved")
    elif a.command == "restore":
        s.restore(json.loads(read(need(1)[0])))
        out("Restored")
    else:
        out(("Removed " if a.really else "Would remove ") + json.dumps(s.expire(a.really)))


def run():
    try:
        main()
        return 0
    except (Problem, BadLink, Hold, Unavailable, OSError, ValueError) as exc:
        print("Stopped: " + scrub(str(exc)), file=sys.stderr)
        return 1

