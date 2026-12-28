"""A small pretend world for the studio tests: clock, four providers and a private store. No network, no waiting."""
import copy
import json
from pathlib import Path

from mystery import studio_flow as flow, studio_providers as P, studio_rules as R
from mystery.studio_store import SQLite, Store

BANK = Path(__file__).resolve().parents[1] / "bank"
PART = [json.loads((BANK / f"haveli_{n}.json").read_text(encoding="utf-8")) for n in (2, 2, 3, 4)]      # part 1 of the real serial is a hand-made special
CAST = PART[1]["cast"]
WORDS = "राजू लालटेन दरवाज़ा माँ चाबी रात कुआँ आवाज़ हाथ बाहर सुबह दादी संदूक गली काग़ज़ निशान पैर दीया आँगन घंटी".split()
IDEAS = [("A postman finds his own handwriting on a letter sent forty years ago", "postman letter handwriting"),
         ("A girl hears her missing brother counting inside a locked grain store", "brother counting grain"),
         ("A night guard must open one of two gates before the bridge floods", "guard gates bridge"),
         ("A tailor measures a customer whose shadow belongs to somebody else", "tailor shadow customer"),
         ("A bus driver carries one passenger who never appears on any ticket", "bus passenger ticket"),
         ("A clockmaker repairs a watch that rings only beside a buried secret", "clock watch buried"),
         ("A schoolteacher sees tomorrow's attendance already written in chalk", "teacher chalk attendance"),
         ("A fisherman nets a wooden box carrying his daughter's lost bangle", "fisherman box bangle")]


def story(tag=0, version=0):
    lines = [f"{WORDS[tag % 20]} की चाबी किसके हाथ में थी?"]
    for i in range(56):
        said = f'"{WORDS[(i + tag) % 20]} यहाँ मत आना {WORDS[(i * 3 + version) % 20]}!"' if i % 5 == 1 else f"{WORDS[(i * 7 + tag) % 20]} ने {WORDS[(i + 2 * tag) % 20]} के पास {WORDS[(i * 5 + version) % 20]} और {WORDS[(i * 11) % 20]} को देखा।"
        lines.append(said)
    return " ".join(lines)


def draft(tag=0, version=0, **more):
    return dict(dict(title=f"कहानी {tag}", concept=IDEAS[tag % len(IDEAS)][0], secret="The friend hid the key to protect the family. The mark on the lamp proves it.", cast=copy.deepcopy(CAST), story=story(tag, version),
                     staging=[dict(moment="m", place="court", action="stand", object="")] * 5, changes=[]), **more)


def review(approved=True, total=92, issues=(), checked=()):
    share = total / 100
    return dict(approved=approved, scores={k: dict(points=round(v * share, 1), evidence="चाबी") for k, v in R.WEIGHTS.items()}, issues=[dict(i) for i in issues],
                checked=[dict(id=k, resolved=v, evidence="चाबी") for k, v in checked])


def issue(problem="The lamp mark is never shown before the ending", kind="logic", severity="major"):
    return dict(kind=kind, severity=severity, quote="चाबी", problem=problem, fix="Show the mark in the second scene")


def division(user):
    n = sum(1 for line in user.splitlines() if line[:1].isdigit())
    cut = [1, n // 4 + 1, n // 2 + 1, 3 * n // 4 + 1]
    return dict(parts=[dict(start=c, title=f"भाग {i}", hook="चाबी किसकी थी?", reveal=REVEALS[i - 1], contrast="उल्टा निकला", urgency="सुबह से पहले", proof="लालटेन", payoff="एक जवाब",
                            cliffhanger="" if i == 4 else "अंदर कौन था?", question="अगर आप उसकी जगह होते, तो क्या करते?") for i, c in enumerate(cut, 1)])


REVEALS = ["चाबी दोस्त के पास थी", "लालटेन पर माँ का निशान है", "दादी ने संदूक बदला", "असली मालिक गुड़िया निकली"]


class Clock:
    def __init__(self, now=1_798_500_000):
        self.now, self.slept = now, []

    def __call__(self):
        self.now += 1
        return self.now

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


class World:
    """plan[provider] = list or function. Items: dict (answer), exception, or a text. An empty list means: sensible default"""
    def __init__(self, monkeypatch, tmp_path, seconds=10**7, usage="ok"):
        for names in P.NEEDS.values():
            for name in names:
                monkeypatch.setenv(name, "a" * 32)
        for name in ("STUDIO_THRESHOLD", "STUDIO_BUDGETS", "STUDIO_GEMINI_MODEL", "STUDIO_D1_ID"):
            monkeypatch.delenv(name, raising=False)
        self.usage, self.calls, self.plan, self.monkeypatch = usage, [], {}, monkeypatch
        monkeypatch.setattr(P.net, "usage_state", lambda: dict(state=self.usage))
        monkeypatch.setattr(P.Providers, "_send", self.send)
        self.clock, self.path, self.seconds = Clock(), str(tmp_path / "studio.db"), seconds
        self.store, self.tag, self.version = Store(SQLite(self.path)), 0, 0
        self.fresh()

    def fresh(self):
        "a new job on another machine: only the store survives"
        self.store = Store(SQLite(self.path))
        self.ai = P.Providers(self.store, clock=self.clock, sleep=self.clock.sleep, rnd=lambda: .5, seconds=self.seconds, log=lambda *_: None)
        self.studio = flow.Studio(self.store, self.ai, clock=self.clock, log=lambda *_: None)
        return self.studio

    def send(self, provider, model, system, user, room, warmth, schema):
        stage = ("write" if "head writer" in system else "split" if "episode editor" in system else "shots" if "shot script" in system
                 else "faith" if "You compare" in system else "review")
        self.calls.append((provider, stage, system, user, model))
        todo = self.plan.get((provider, stage), self.plan.get(provider, []))
        got = todo(user) if callable(todo) else todo.pop(0) if todo else self.default(stage, user)
        if isinstance(got, Exception):
            raise got
        return (got if isinstance(got, str) else json.dumps(got, ensure_ascii=False)), model, (1000, 800)

    def default(self, stage, user):
        if stage == "write":
            if user.startswith("{"):
                self.version += 1
                return draft(self.tag - 1, self.version)
            self.tag += 1
            return draft(self.tag - 1)
        if stage == "split":
            return division(user)
        if stage == "shots":
            part = copy.deepcopy(PART[json.loads(user.split("\nYOUR LAST DRAFT")[0])["part"] - 1])
            number = json.loads(user.split("\nYOUR LAST DRAFT")[0])["part"]
            word = f"{WORDS[(self.tag * 4 + number) % 20]} {WORDS[self.tag % 20]}"          # other words, so that every episode is different
            v = part["shots"][5]["voices"][0]
            v["text"] = v["text"].rstrip("।") + " " + word + "।"
            return part
        if stage == "faith":
            return dict(faithful=True, problems=[])
        return review(checked=[(i["id"], True) for i in json.loads(user)["raised_before"]])

    def who(self, stage):
        return [c[0] for c in self.calls if c[1] == stage]

    def run(self, genre="mystery"):
        return self.studio.advance(self.studio.new(genre))
