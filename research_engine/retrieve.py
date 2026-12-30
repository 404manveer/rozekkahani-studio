"""Finds the few pieces of knowledge that fit a question or a new story. Plain counting, no AI, no paid service.
Matching is by words and letters. It does not understand meaning, and a low similarity is no proof of originality."""
import random

from .learn import associations, items
from mystery.studio_rules import TYPES
from .store import CONFIG
from .text import dice, grams, overlap, similar, widen, words

KINDS = {"hook": "hooks", "psychology": "techniques", "suspense": "techniques", "twist": "twists", "ending": "endings", "interaction": "interactions"}
ASKED = {"hook": ("hook",), "hooks": ("hook",), "opening": ("hook",), "twist": ("twist",), "twists": ("twist",), "plot": ("twist",), "ending": ("ending", "interaction"), "endings": ("ending", "interaction"), "question": ("interaction",), "techniques": ("psychology", "suspense", "hook")}
GENRES = tuple(TYPES)


NOISE = set("find effective technique techniques suitable involving story stories good best mechanism mechanisms previous style styles hook hooks ending endings twist twists question opening use using type".split())


class Retriever:
    "the door for a later vector search: only find() would change"
    def __init__(self, store, config=CONFIG, genre=None):
        self.s, self.c = store, config
        self.genre = genre
        self.taste, self.found = store.taste(genre), associations(store, genre=genre)
        scope = " AND genre=?" if genre else ""
        rows, _ = store.run(f"SELECT technique_id,COUNT(*) AS n FROM research_uses WHERE at>=?{scope} GROUP BY technique_id", store.now() - config["repeat_days"] * 86400, *((genre,) if genre else ()))
        self.recent = {r["technique_id"]: int(r["n"]) for r in rows}

    def scoped(self, t):
        """A global technique label is not evidence for this genre."""
        if not self.genre:
            return t
        f, e = self.found.get(t["id"], {}), self.c["evidence"]
        rating, count = self.taste.get(t["id"], (0, 0))
        status = ("proven" if f.get("verdict") == "better" else
                  "underperforming" if f.get("verdict") == "worse" else
                  "promising" if t["refs"] >= e["promising_refs"] and rating >= e["promising_score"] and count >= e["promising_refs"] else
                  "observed" if t["refs"] >= e["observed_refs"] else "experimental")
        return dict(t, status=status, uses=self.recent.get(t["id"], 0))

    def score(self, t, query="", genre="", perspective=""):
        w, parts = self.c["score"], {}
        if genre:
            parts["genre"] = w["genre"] * (1 if genre in t.get("genres", []) else -.6)
        if query:
            asked, text = widen(words(query)) - NOISE - set(GENRES), widen(t["search"].split())
            asked = asked or widen(words(query))
            parts["words"] = w["words"] * len(asked & text) / min(len(asked), 4) if asked else 0
            parts["letters"] = w["letters"] * dice(grams(query), grams(t["search"]))
        if perspective and t.get("perspective", "any") != "any":
            parts["perspective"] = w["perspective"] * (1 if t["perspective"] == perspective else -1)
        parts["status"] = w["status"] * self.c["status_value"][t["status"]]
        if t["id"] in self.taste:
            average, n = self.taste[t["id"]]
            parts["owner"] = w["owner"] * (average - 5) / 5 * n / (n + 2)               # one opinion moves it a little, many move it a lot
        if t["id"] in self.found:
            parts["results"] = w["results"] * max(-1, min(1, self.found[t["id"]]["lift"]))
        parts["evidence"] = w["evidence"] * min(t["refs"], 5) / 5
        parts["repetition"] = -w["repetition"] * min(self.recent.get(t["id"], 0), 3) / 3
        parts["engine"] = w["engine"] * self.c["engine_value"][t.get("engine", "unknown")]
        return round(sum(parts.values()), 3), {k: round(v, 2) for k, v in parts.items() if round(v, 2)}

    def find(self, query="", genre="", kinds=(), perspective="", n=5):
        words_asked = set(words(query))
        genre = genre or next((g for g in GENRES if g in widen(words_asked)), "")
        perspective = perspective or ("first" if "first-person" in query.lower() else "")
        kinds = kinds or next((ASKED[w] for w in sorted(widen(words(query))) if w in ASKED), ())
        rows = [self.scoped(t) for t in self.s.techniques(*kinds, genre=self.genre) if t["status"] != "retired" and (not self.genre or self.genre in t.get("genres", []))]
        out = []
        for t in rows:
            total, why = self.score(t, query, genre, perspective)
            if query and why.get("words", 0) + why.get("letters", 0) <= .15:
                continue                                                                  # nothing in common with the question
            out.append(dict(t, score=total, why=why))
        return sorted(out, key=lambda t: (-t["score"], t["id"]))[:n]

    def mix(self, rows, n, seed):
        """Enough own numbers: 70% proven, 20% promising, 10% experimental (config). Before that: best score, but one place for something never tried."""
        tie = random.Random(f"{seed}{n}")                  # equal scores change places from day to day, so stories do not all get the same five
        rows = [t for _, _, t in sorted(((-round(t["score"], 1), tie.random(), t) for t in rows), key=lambda x: x[:2])]
        count = (len({x["story_id"] for x in items(self.s) if x["known"] and x["about"].get("genre") == self.genre}) if self.genre else int(self.s.run("SELECT COUNT(DISTINCT item) AS n FROM research_results")[0][0]["n"]))
        rnd, pools = random.Random(seed), {"proven": [], "promising": [], "experimental": []}
        for t in rows:
            pools[t["status"] if t["status"] in pools else "experimental"].append(t)
        if count < self.c["evidence"]["mix_from_items"] or not pools["proven"]:
            if n < 2:
                return rows[:n]
            best, new = rows[:max(1, n - 1)], [t for t in rows[n - 1:n + 8] if not t["uses"]]
            return best + ([rnd.choice(new)] if new else rows[n - 1:n])
        out = []
        while len(out) < n and any(pools.values()):
            name = rnd.choices(list(pools), [self.c["mix"][k] if pools[k] else 0 for k in pools])[0]
            out.append(pools[name].pop(0))
        return out


def context(store, genre, query="", seed=None, config=CONFIG):
    "the compact briefing for a new story. Holds only our own library and approved notes, never text of other people"
    r, want, seed = Retriever(store, config, genre=genre), config["context"], store.now() // 86400 if seed is None else seed
    def pick(kinds, n):
        rows = (query and r.find(query, genre, kinds, n=100)) or r.find("", genre, kinds, n=100)
        if TYPES[genre]["slot"] == "morning":
            rows = [t for t in rows if genre in t.get("genres", []) and t["kind"] != "suspense"]
        return r.mix(rows, n, seed)
    old = store.concepts(120)
    refs = int(store.run("SELECT COUNT(*) AS n FROM research_refs WHERE status='approved' AND genre=?", genre)[0][0]["n"])
    note = lambda n, *kinds: [x["text"] for x in store.notes(*kinds, genre=genre)][:n]
    compatible = {t["id"] for t in store.techniques() if genre in t.get("genres", [])}
    found = [f"{f['name']}: {f['words']}" for f in sorted(r.found.values(), key=lambda f: -abs(f["lift"])) if f["id"] in compatible][:want["findings"]]
    chosen = dict(techniques=pick(("psychology", "suspense"), want["techniques"]), hooks=pick(("hook",), want["hooks"]), twists=pick(("twist",), want["twists"]),
                  endings=pick(("ending",), want["endings"]), interactions=pick(("interaction",), want["interactions"]))
    first = sum(t.get("perspective") == "first" for t in chosen["hooks"])
    return dict(genre=genre, chosen=chosen, likes=note(want["preferences"], "like"), dislikes=note(want["preferences"], "dislike"), mistakes=note(want["mistakes"], "mistake"),
                avoid=[f"{c['title']}: {c['data']['premise']}"[:160] for c in old if c["status"] == "chosen"][:want["avoid"]],
                worn=[t["name"] for t in store.techniques() if t["id"] in compatible and r.recent.get(t["id"], 0) >= 2][:6], findings=found, perspective="first" if first * 2 > len(chosen["hooks"]) else "third",
                evidence=f"{refs} approved references, {len(r.taste)} techniques with owner ratings, {len(r.found)} with own numbers" if refs or r.found else "no research yet: these are general techniques of our library, not findings")


def briefing(ctx, config=CONFIG):
    "context -> text for the writer, never longer than the limit"
    line = lambda t: f"[{t['id']}] {t['name']}: " + " > ".join(t["structure"]) + f". Not when: {t['avoid']}"
    c, L = ctx["chosen"], [f"RESEARCH NOTES (evidence: {ctx['evidence']}). Use what fits, invent everything else yourself. Never reuse an example or a plot."]
    for title, rows in (("Techniques", c["techniques"]), ("Openings to choose from", c["hooks"]), ("Twist mechanisms", c["twists"]), ("Ending", c["endings"]), ("Question for viewers", c["interactions"])):
        L.append(title + ":\n" + "\n".join("- " + line(t) for t in rows)) if rows else None
    L.append(f"Suggested point of view: {ctx['perspective']} person")
    for title, rows in (("The owner likes", ctx["likes"]), ("The owner dislikes", ctx["dislikes"]), ("Mistakes of earlier stories", ctx["mistakes"]), ("Used too often lately", ctx["worn"]), ("Own numbers (associations, not proof)", ctx["findings"]), ("Already told, do something different", ctx["avoid"])):
        L.append(title + ":\n" + "\n".join("- " + x for x in rows)) if rows else None
    out = ""
    for block in filter(None, L):
        if len(out) + len(block) > config["context"]["max_chars"]:
            break
        out += block + "\n"
    return out


def original(store, premise, known=(), config=CONFIG):
    """-> (ok | check | refuse, closest text). Compares with our own stories and concepts and with approved references' premises.
    'ok' only means: no word-for-word closeness was found."""
    own = [c["data"]["premise"] for c in store.concepts() if c["status"] in ("chosen", "proposed")] + list(known)
    others = [r["data"].get("structure", {}).get("premise", "") for r in store.refs("approved", "analysed")]
    best = max(((similar(premise, o), o) for o in own + others if o), default=(0, ""))
    level = "refuse" if best[0] >= config["similar"]["refuse"] else "check" if best[0] >= config["similar"]["check"] else "ok"
    return level, best[1] if level != "ok" else "", best[0]

