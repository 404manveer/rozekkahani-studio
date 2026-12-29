"""A small pretend world for the studio tests: clock, four providers and a private store. No network, no waiting."""
import copy
import json
from pathlib import Path

from mystery import studio_flow as flow, studio_providers as P, studio_rules as R
from mystery.studio_store import SQLite, Store

BANK = Path(__file__).resolve().parents[1] / "bank"
PART = [json.loads((BANK / f"haveli_{n}.json").read_text(encoding="utf-8")) for n in (2, 2, 3, 4)]      # part 1 of the real serial is a hand-made special
PART[2]["shots"][1]["camera"]["view"] = "close"                          # the live part keeps the same view for eight seconds; the studio's rule for openings is stricter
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


def story(tag=0, version=0, lines_of=56):
    lines = [f"{WORDS[tag % 20]} की चाबी किसके हाथ में थी?"]
    for i in range(lines_of):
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


def analysis(user, episodes=None):
    "what a good story analyst would answer for the pretend stories: scenes of about 60 words with a discovery in each"
    lines = [x.split(". ", 1)[1] for x in user.split("\nYour last analysis")[0].splitlines()]
    sizes, starts, size = [len(R.words(x)) for x in lines], [1], 0
    for i, n in enumerate(sizes, 1):
        if size >= 58 and sum(sizes[i - 1:]) >= 40:
            starts.append(i)
            size = 0
        size += n
    rows = []
    for i, a in enumerate(starts, 1):
        last = i == len(starts)
        first = R.words(lines[a - 1])
        rows.append(dict(start=a, title=f"दृश्य {i}", reveal=REVEALS[(i - 1) % len(REVEALS)], contrast="उल्टा निकला", urgency="सुबह से पहले", proof="लालटेन", proof_words=lines[a - 1].split()[0], emotion=["fear", "doubt", "hope"][i % 3],
                         opens=[] if last else [dict(id=f"Q{i}", text=f"सवाल {i}: अंदर कौन था?")], answers=[f"Q{n}" for n in range(1, i)] if last else [f"Q{i - 1}"] if i > 2 else [], pull=0 if last else 3, ask="अगर आप उसकी जगह होते, तो क्या करते?"))
        assert first
    return dict(central=dict(question="Q1" if len(rows) > 1 else "", clues=[" ".join(lines[0].split()[:3])]) if len(rows) > 1 else dict(question="Q1", clues=[" ".join(lines[0].split()[:3])]), scenes=rows if len(rows) > 1 else [dict(rows[0], opens=[dict(id="Q1", text="अंदर कौन था?")], answers=["Q1"])])


PREMISES = ["A postman finds his own handwriting on a letter sent forty years ago", "A girl hears her missing brother counting inside a locked grain store", "A night guard must open one of two gates before the bridge floods",
            "A tailor measures a customer whose shadow belongs to somebody else", "A bus driver carries one passenger who never appears on any ticket", "A clockmaker repairs a watch that rings only beside buried secrets",
            "A schoolteacher sees tomorrow's attendance already written in chalk", "A fisherman nets a wooden box carrying his daughter's lost bangle", "A widow receives bread every morning from a closed bakery", "Two sisters inherit a well that answers only one name",
            "A photographer develops a roll nobody remembers shooting", "A shepherd counts the same extra goat every new moon", "A cook tastes a recipe her mother burned years ago", "A clerk stamps a passport for someone drowned", "A drummer hears applause inside an empty theatre"]


def concept(n):
    return dict(title=f"विचार {n}", premise=PREMISES[n % len(PREMISES)], main_character="a careful man", motivation="protect the family", opening_hook="चाबी किसके हाथ में थी?", central_question="who?", stakes="the house", reveals=["a", "b", "c"],
                proof="a key", twist="the friend protected him", resolution="the truth is told", techniques=["HOOK_002", "PSY_014", "NOPE_999"], why="they fit a small cast", weakness="slow middle", feasibility="room, key, lamp")


REVEALS = ["चाबी दोस्त के पास थी", "लालटेन पर माँ का निशान है", "दादी ने संदूक बदला", "असली मालिक गुड़िया निकली", "चिट्ठी चाचा ने छिपाई", "घंटी पुल से बजती थी", "रस्सी पहले ही कटी मिली",
           "किताब में नक्शा छिपा था", "चौकीदार भाई का दोस्त था", "कुएँ में सीढ़ी मौजूद है", "मेहमान ने नाम बदला", "जूता पड़ोसी का निकला", "डाकिया सब जानता था", "दीया सूरज ने जलाया", "छत वाला कमरा खाली", "अँगूठी नकली साबित हुई",
           "मुखिया ने झूठ बोला", "तस्वीर उलटी टँगी थी", "घड़ी जानबूझकर रोकी", "बाबा ज़िंदा लौट आए"]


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
        stage = ("ideas" if "You invent original story ideas" in system else "judge" if "You choose the strongest idea" in system else "write" if "head writer" in system else "split" if "story analyst" in system else "shots" if "shot script" in system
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
            return analysis(user)
        if stage == "shots" and '"task":"repair"' in user:
            return dict(shots=[dict(copy.deepcopy(PART[1]["shots"][x["n"] - 1])) for x in json.loads(user)["repair_these"]])
        if stage == "shots":
            asked = json.loads(user.split("\nYOUR LAST DRAFT")[0])
            number, last = asked["part"], asked["part"] == asked["of"]
            part = copy.deepcopy(PART[3] if last else PART[1 + number % 2])
            part["caption"] = "किसने छिपाया था सच?\n#DadiKiKahani" if last else f"किसने छिपाया था सच? Part {number}/{asked['of']}\n#DadiKiKahani"
            self.repairs = getattr(self, "repairs", 0) + bool(asked["correct_this"])          # a repair really changes the words
            word = f"{WORDS[(self.tag * 4 + number) % 20]} {WORDS[(self.tag + (self.repairs if asked['correct_this'] else 0)) % 20]}"          # other words, so that every episode is different
            v = part["shots"][5]["voices"][0]
            v["text"] = v["text"].rstrip("।") + " " + word + "।"
            return part
        if stage == "ideas":
            self.idea_round = getattr(self, "idea_round", -1) + 1
            return dict(concepts=[concept(i + 5 * self.idea_round) for i in range(5)])
        if stage == "judge":
            return dict(ideas=[dict(number=i, hook=20, originality=20, logic=15, emotion=10, drawable=10 + (i == 3), reason="clear stakes") for i in range(1, user.count('"premise"') + 1)])
        if stage == "faith":
            return dict(faithful=True, problems=[])
        return review(checked=[(i["id"], True) for i in json.loads(user)["raised_before"]])

    def who(self, stage):
        return [c[0] for c in self.calls if c[1] == stage]

    def run(self, genre="mystery"):
        return self.studio.advance(self.studio.new(genre))
