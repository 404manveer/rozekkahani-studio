"""Titles, descriptions, hashtags and tags for one reel, for each platform. Works with AI ideas and also completely without AI.
The AI only suggests; this program checks every suggestion (true to the story, no spoiler, no bait, right length), gives points and chooses."""
import datetime, json, os, re, time, unicodedata, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(os.path.join(HERE, "rules.json"), encoding="utf-8"))
L, G = R["limits"], R["groups"]
EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D]+")
PART = re.compile(r"\s*[|(,-]*\s*(?:part|भाग)\s*\d+(?:\s*/\s*\d+)?\s*\)?(?:\s*\(?आख़िरी भाग\)?)?", re.I)
MODELS = ["gemini-3.8-flash", "gemini-3.5-flash", "gemini-2.5-flash", "gemini-3.5-flash-lite", "gemini-flash-lite-latest"]


# ---------- small helpers ----------
def plain(s):
    "same spelling for comparing: without nukta, and chandrabindu = anusvara"
    return unicodedata.normalize("NFD", str(s)).replace("\u093c", "").replace("\u0901", "\u0902").lower()


def tidy(s):
    return re.sub(r"\s+([,.!?।…])", r"\1", re.sub(r"\s+", " ", re.sub(r"[<>]", "", str(s or "")))).strip()


def bare(s):
    "without emoji, hashtags and part number"
    return tidy(PART.sub(" ", EMOJI.sub(" ", re.sub(r"#\w+", " ", str(s or ""))))).strip(" |-–—:")


def seen(s):
    "how many letters the eye sees (Hindi vowel signs sit on their letter)"
    return sum(1 for c in EMOJI.sub("", s) if unicodedata.category(c) not in ("Mn", "Mc", "Cf"))


def units(s):
    "length as YouTube may count it (an emoji counts double)"
    return len(s.encode("utf-16-le")) // 2


SMALL = {plain(w) for w in R["small_words"]}


def content(s):
    return [w for w in re.findall(r"[\u0900-\u0963\u0966-\u097F]+|[a-z]+", plain(s)) if len(w) > 1 and w not in SMALL]


def same(a, b):
    "दरवाज़ा / दरवाज़े, हवेली / हवेलियाँ: same beginning, at most two signs different"
    n = min(len(a), len(b)); k = len(os.path.commonprefix([a, b]))
    return a == b or (k >= 3 and k >= n - 1 and max(len(a), len(b)) - k <= 3)


def known(w, words):
    return any(same(w, x) for x in words)


# ---------- the story, in one shape for morning and evening ----------
def from_evening(st):
    se = st.get("series") or {}; of, part = int(se.get("of") or 1), int(se.get("part") or 1)
    sh = st.get("shots") or []; lines = [tidy(x.get("narration")) for x in sh]
    cut = max(2, int(len(lines) * .6)); beats = st.get("beats") or {}
    try: cut = min(cut, int(beats["final_reveal"]["shot"]) - 1) if of == 1 or "final_reveal" in beats else cut
    except (KeyError, TypeError, ValueError): pass
    reveals = [p.get("reveal", "") for p in se.get("parts") or [] if int(p.get("part") or 0) >= part]
    group = str(st.get("genre") or se.get("genre") or "horror").lower()
    return dict(kind="evening", title=bare(st.get("title")), series=bare(st.get("series_title") or st.get("title")) if of > 1 else "", part=part, of=of, caption=str(st.get("caption") or ""),
                open=lines[:max(cut, 2)], end=lines[max(cut, 2):], reveals=reveals, group=group if group in G else "mystery")


def from_morning(txt, today=None):
    pick = lambda k: tidy((re.search(rf"^{k}:\s*(.+)", txt, re.M) or ["", ""])[1].replace("**", ""))
    lines = [x for x in [pick("HOOK")] + [tidy(x) for x in re.findall(r"^Narration:\s*(.+)", txt, re.M)] if x]; cut = max(2, int(len(lines) * .7))
    today = today or datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5.5)))
    cap = re.search(r"CAPTION:\s*([\s\S]+)$", txt)
    return dict(kind="morning", title=bare(pick("TITLE")), series="", part=1, of=1, caption=cap[1].replace("**", "").strip() if cap else "",
                open=lines[:cut], end=lines[cut:] + [pick("ENDING")], reveals=[], group=R["by_weekday"][today.weekday()])


# ---------- checks ----------
def problems(s, st, what="title"):
    "why this line may not be used; [] = fine"
    F = []; t = bare(s); low = plain(s)
    if not t: return ["empty"]
    F += [why for why, rx in R["banned"].items() if re.search(plain(rx), low)]
    if re.search(r"#", s): F.append("hashtag inside the line")
    if len(re.findall(r"[a-z]+", low)) and any(w not in R["latin_ok"] for w in re.findall(r"[a-z]+", low)): F.append("English or Roman words")
    if not re.search(r"[\u0900-\u097F]", t): F.append("no Hindi")
    if re.search(r"[!?]{2,}|।।", s): F.append("shouting")
    if st["of"] == 1 and PART.search(s): F.append("says 'part' in a complete story")
    mine = content(t); told = [w for x in st["open"] + [st["title"], st["series"]] for w in content(x)]
    late = {w for x in st["end"] + st["reveals"] for w in content(x)}
    names = content(st["title"] + " " + st["series"])
    given_away = [w for w in mine if known(w, late) and not known(w, told)]
    if given_away: F.append("gives away the end: " + ", ".join(given_away))
    if mine and sum(known(w, told + names) for w in mine) * 2 < len(mine): F.append("is not about this story")
    if not mine and what == "title": F.append("says nothing")
    if what == "title" and not 8 <= seen(t) <= 60: F.append("too short or too long")
    if what == "cover" and (not 1 <= len(t.split()) <= L["cover_words"] or seen(t) > L["cover_letters"] + 6): F.append("too long for the cover")
    return F


def points(s, st):
    "0-10. Our own judgement of what makes somebody stop, NOT a promise of views (seo/README.md)"
    t = bare(s); n = seen(t); p = 4.0; low = plain(t)
    p += 2 if n <= L["hook_letters"] else 1 if n <= L["hook_letters"] + 8 else -1            # the feed cuts long titles
    p += 1.5 if any(re.search(rf"(?<![\u0900-\u097F]){re.escape(plain(w))}(?![\u0900-\u097F])", low) for w in R["pull_words"]) else 0
    p += 1 if t.endswith("?") or "…" in t or "..." in t else 0
    p += 1 if len(content(t)) >= 3 else -.5                                                  # something you can picture
    p -= 1.5 * max(0, len(re.findall(r"[^।!?…]+", t)) - 2)                                   # three shouts in a row are no title
    p -= 1.5 if plain(t) == plain(st["title"]) else 0                                        # a bare name does not say why to watch
    return round(max(0, min(10, p)), 1)


# ---------- ideas ----------
def own_ideas(st):
    "without AI: the caption's first line, the first spoken lines and the open questions are already good Hindi"
    out = [bare(x) for x in st["caption"].split("\n")[:1]]
    out += [x for ln in st["open"][:3] for x in [ln] + re.findall(r"[^।!?]+[।!?]", ln)]
    out += [x for ln in st["open"] for x in re.findall(r"[^।!?]+\?", ln)] + [st["title"], st["series"]]
    return [re.sub(r"।$", "", tidy(x)) for x in dict.fromkeys(out) if x and x.strip()]


def prompt(st):
    of = f"This is part {st['part']} of {st['of']} of the serial \"{st['series']}\"." if st["of"] > 1 else "This is a complete story."
    return f"""You write titles for a Hindi animated story channel "{R['brand']}" (YouTube Shorts, Instagram and Facebook Reels). {of}
Story title: {st['title']}
What the viewer sees first (you may use this):
{chr(10).join('- ' + x for x in st['open'])}
SECRET END (never mention, hint at or use its new names and things):
{chr(10).join('- ' + x for x in st['end'] + st['reveals'])}

Return ONLY JSON:
{{"titles": [8 different Hindi titles in Devanagari, 4 to 8 words, at most 34 letters each. Each one gives ONE concrete strange or touching thing of THIS story and leaves ONE question open. Mix: 2 questions, 2 contradictions ("... फिर भी ..."), 2 moments of danger or feeling, 2 with a concrete object. Everyday spoken Hindi, correct grammar, complete thoughts. No emoji, no hashtags, no part number, no English],
"covers": [5 texts for the cover picture, 2 to 4 Hindi words each, at most 16 letters, readable in half a second, different words than the titles],
"about": "2 short Hindi sentences that tell what the story is about, using words people search for, without the end",
"question": "one short Hindi question about the story that people like to answer; not the solution",
"group": one of {json.dumps(list(G))},
"search": [8 things somebody would type to find a story like this: 4 in Devanagari, 4 in Roman Hindi; only about places, things and moods of THIS story]}}
Rules: only what really happens in the story. Never: like, share, subscribe, tag, viral, "true story", "सच्ची घटना", blood, dead bodies."""


def ask(text, budget=150, opener=None, clock=time.monotonic):
    "one answer from the free Gemini, or None. Never more than `budget` seconds: a reel must not wait for a title"
    key = os.environ.get("GEMINI_API_KEY", "").strip(); end = clock() + budget
    if not key: return None
    body = json.dumps({"contents": [{"parts": [{"text": text}]}], "generationConfig": {"temperature": .9, "responseMimeType": "application/json", "maxOutputTokens": 8192}}).encode()
    for m in MODELS:
        left = end - clock()
        if left < 5: break
        try:
            req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", data=body, headers={"Content-Type": "application/json", "x-goog-api-key": key})
            with (opener or urllib.request.urlopen)(req, timeout=min(60, left)) as r: d = json.load(r)
            x = "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"]); d = json.loads(re.sub(r"^```(json)?|```$", "", x.strip(), flags=re.M))
            if isinstance(d, dict): print("[seo] ideas from", m); return d
        except urllib.error.HTTPError as e: print("[seo]", m, "HTTP", e.code)
        except Exception as e: print("[seo]", m, type(e).__name__)
    return None


# ---------- putting it together ----------
def strings(x, n):
    return [tidy(i) for i in x if isinstance(i, str) and i.strip()][:n] if isinstance(x, list) else []


def best(cands, st, what="title"):
    good = [(points(c, st) + (.5 if ai else 0), -i, c) for i, (c, ai) in enumerate(cands) if not problems(c, st, what)]
    return sorted(good, reverse=True)


def tag_line(tags, limit):
    "YouTube counts one separator per tag and two extra signs for a tag with a space"
    out, n = [], 0
    for t in dict.fromkeys(tidy(x).strip(" ,#\"").lower() for x in tags):
        c = units(t) + (2 if " " in t else 0) + (1 if out else 0)
        if 1 < len(t) <= 60 and "," not in t and n + c <= limit: out.append(t); n += c
    return out


def topic_tags(st, limit=2):
    "one hashtag about the thing itself, so the reel is not only one of a million #HorrorStory"
    table = {"हवेली": "#Haveli", "जंगल": "#Jungle", "गांव": "#GaonKiKahani", "कुआं": "#PuranaKuan", "कुएं": "#PuranaKuan", "आईना": "#Aaina", "आइना": "#Aaina", "रेलवे": "#RailwayStation", "दीया": "#Diya", "गुड़िया": "#Gudiya", "तोता": "#Tota", "कुत्ता": "#Puppy", "पिल्ला": "#Puppy", "स्कूल": "#School", "मां": "#Maa", "दादी": "#Dadi"}
    said = [w for x in [st["title"], st["series"]] + st["open"] for w in re.findall(r"[\u0900-\u097F]+", plain(x))]
    return list(dict.fromkeys(tag for w, tag in table.items() if plain(w) in said))[:limit]


def build(st, ai=None):
    "-> the whole word pack. ai = the answer of ask() or None"
    ai = ai if isinstance(ai, dict) else {}
    group = st["group"]
    if st["kind"] == "morning" and ai.get("group") in G and ai["group"] not in ("horror", "psychological"): group = ai["group"]     # a children's story never becomes "horror"
    g = G[group]; emoji = g["emoji"][(len(st["title"]) + st["part"]) % len(g["emoji"])]
    ideas = [(re.sub(r"।$", "", bare(x)), True) for x in strings(ai.get("titles"), 12)] + [(x, False) for x in own_ideas(st)]
    ranked = best(ideas, st); hook = ranked[0][2] if ranked else st["title"] or R["brand"]; score = points(hook, st)
    # YouTube title: the hook first (the feed cuts the rest), then the serial and part, then what people search for
    where = f"{st['series']} Part {st['part']}/{st['of']}" if st["of"] > 1 else (st["title"] if plain(st["title"]) != plain(hook) else "")
    forms = [[f"{hook} {emoji}", where, s] for s in g["suffix"]] + [[f"{hook} {emoji}", where], [hook, where], [f"{hook} {emoji}", f"Part {st['part']}/{st['of']}" if st["of"] > 1 else ""]]
    title = next((t for t in (" | ".join(x for x in f if x) for f in forms) if units(t) <= L["yt_title"]), None)
    if not title:
        part = f" | Part {st['part']}/{st['of']}" if st["of"] > 1 else ""; title = hook[:L["yt_title"] - 8 - len(part)].rsplit(" ", 1)[0] + "…" + part
    # description
    about = tidy(ai.get("about")); about = about if about and len(about) < 320 and not [p for p in problems(about, st, "text")] else ""
    q = tidy(ai.get("question")); q = q if q.endswith("?") and seen(q) < 70 and not problems(q, st, "text") else ""
    if not q:
        old = [bare(x) for x in st["caption"].split("\n")[1:]]       # the writer's own question already passed the story rules
        q = next((x for x in old if "?" in x and seen(x) < 90 and not any(re.search(plain(rx), plain(x)) for rx in R["banned"].values())), "")
    serial = ""
    if st["of"] > 1:
        serial = f"📺 {st['series']}: Part {st['part']}/{st['of']}" + (" (आख़िरी भाग)" if st["part"] == st["of"] else f"\nआगे की कहानी Part {st['part'] + 1} में।")
    lead = about or (st["open"][0] if st["open"] and not problems(st["open"][0], st, "text") else "")
    lead = "" if plain(bare(lead)).strip("।!?. ") == plain(hook).strip("।!?. ") else lead
    tags3 = [g["hashtags"][0], R["brand_tag"], g["hashtags"][1]]; rest = topic_tags(st) + g["hashtags"][2:]
    hashtags = list(dict.fromkeys(tags3 + rest))
    text = lambda n, extra: "\n\n".join(x for x in ("\n".join(x for x in (f"{hook} {emoji}", lead) if x), q, serial, extra, " ".join(hashtags[:n]), R["ai_note"]) if x)
    search = [x for x in strings(ai.get("search"), 10) if not re.search("|".join(R["banned"].values()), x, re.I) and seen(x) < 40 and not given(x, st)]
    tags = tag_line([st["series"], st["title"], *g["tags"][:5], *R["brand_search"][:4], *search, *g["tags"][5:], *R["brand_search"][4:]], L["yt_tags"])
    yt = text(L["yt_hashtags"], f"{g['about']} {R['brand']}: हिंदी एनिमेटेड कहानियाँ।")
    # words on the cover: short; for a serial the part number is drawn as its own badge
    covers = best([(bare(x), True) for x in strings(ai.get("covers"), 8)], st, "cover")
    cover = covers[0][2] if covers else short_cover(st, hook)
    return dict(version=1, kind=st["kind"], group=group, hook=hook, score=score, by="AI idea" if any(h == hook and a for h, a in ideas) else "own idea", part=st["part"], of=st["of"],
                cover_text=cover, others=[c for _, _, c in ranked[1:4]],
                youtube=dict(title=title, description=yt, tags=tags), instagram=dict(caption=text(L["ig_hashtags"], "")[:L["ig_caption"]]), facebook=dict(caption=text(L["fb_hashtags"], "")))


def given(s, st):
    return [p for p in problems(s, st, "text") if p.startswith("gives away")]


def short_cover(st, hook):
    "without AI: the shortest good piece out of title, serial name and hook"
    pieces = [st["title"], st["series"]] + re.split(r"[,।!?…]", hook)
    fit = [tidy(p) for p in pieces if p and p.strip() and not problems(p, st, "cover") and seen(tidy(p)) <= L["cover_letters"]]
    return fit[0] if fit else " ".join((st["title"] or st["series"] or R["brand"]).split()[:L["cover_words"]])


def check(pack):
    "last look before anything is sent; [] = may be used"
    F = []
    try:
        y = pack["youtube"]; n = lambda s: len(re.findall(r"#\w+", s))
        if not 5 <= units(y["title"]) <= 100 or re.search(r"[<>\n]", y["title"]): F.append("YouTube title")
        if len(y["description"].encode()) > 5000 or re.search(r"[<>]", y["description"]) or n(y["description"]) > 15: F.append("YouTube description")
        if tag_line(y["tags"], 500) != y["tags"]: F.append("YouTube tags")
        for k in ("instagram", "facebook"):
            c = pack[k]["caption"]
            if not c.strip() or len(c) > 2200 or n(c) > 5: F.append(k + " caption")
        everything = json.dumps(pack, ensure_ascii=False)
        F += [why for why, rx in R["banned"].items() if re.search(plain(rx), plain(everything))]
    except (KeyError, TypeError, AttributeError) as e: F.append(f"broken pack ({type(e).__name__})")
    return F
