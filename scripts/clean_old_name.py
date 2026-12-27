"""
Finds the old page name (before 27 Dec 2026) in the texts of everything the Facebook Page has published: posts, reels, videos, photos, and the Page's own comments.
usage: clean_old_name.py            only lists what it would change (changes nothing)
       clean_old_name.py --apply    changes the texts; every old text stays in the job log, so it can be put back
Never prints the token. Writes out/clean_result.txt. Pictures and spoken words inside old videos cannot be changed.
"""
import json, os, re, sys, urllib.error, urllib.parse, urllib.request
GRAPH = "https://graph.facebook.com/v26.0"
page, token = os.environ["FB_PAGE_ID"].strip(), os.environ["FB_PAGE_TOKEN"].strip(); APPLY = "--apply" in sys.argv
NEW = "Dadi Ki Kahani"
TAG = re.compile(r"[#＃](?:roz[ _]?ek[ _]?kahani|रोज़?एककहानी|रोज़एककहानी)(?:studio|official)?", re.I)
NAME = re.compile(r"roz[\s_-]*ek[\s_-]*kahani", re.I); HINDI = re.compile("(?:रोज़|रोज़|रोज)[ _]*एक[ _]*कहानी")


def clean(text):
    "the old text with the new name; everything else stays letter for letter"
    t = TAG.sub("#DadiKiKahani", text)
    first = True
    def once(m):
        nonlocal first
        keep, first = first, False
        return m.group(0) if keep else ""
    if t != text:                                            # the new tag only once
        t = re.sub(r"#DadiKiKahani\b ?", once, t); t = re.sub(r"[ \t]+(?=\n|$)", "", t)
    return HINDI.sub("दादी की कहानी", NAME.sub(NEW, t))


def call(method, path, **p):
    p["access_token"] = token; q = urllib.parse.urlencode(p)
    url = path if path.startswith("https://") else f"{GRAPH}/{path}"
    if method == "GET" and not path.startswith("https://"): url += "?" + q
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=q.encode() if method == "POST" else None, method=method), timeout=90) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try: m = json.loads(e.read())["error"]["message"]
        except (ValueError, KeyError): m = "?"
        return {"error": f"{e.code}: {m[:200]}"}


def everything(path, **p):
    d = call("GET", path, limit=50, **p)
    for _ in range(40):
        if "error" in d:
            print(f"cannot read {path}: {d['error']}"); PROBLEMS.append(path.split("/")[-1]); return
        yield from d.get("data", [])
        nxt = (d.get("paging") or {}).get("next")
        if not nxt: return
        d = call("GET", nxt)


PROBLEMS = []
if __name__ == "__main__":
    os.makedirs("out", exist_ok=True); found, seen, looked = [], set(), 0
    info = call("GET", page, fields="name,about,description,bio,general_info,mission,company_overview,personal_info")
    for k, v in info.items():
        if isinstance(v, str) and clean(v) != v and k != "error": found.append((page, k, v, "page info"))
    # videos first: a reel is also a post, and its text is changed through the video
    for kind, path, field in (("reel", "video_reels", "description"), ("video", "videos", "description"), ("video title", "videos", "title"), ("post", "published_posts", "message"), ("photo", "photos", "name")):
        extra = {"type": "uploaded"} if kind == "photo" else {}
        for x in everything(f"{page}/{path}", fields=f"id,{field}", **extra):
            looked += 1; t = x.get(field) or ""
            if t and clean(t) != t and (x["id"], field) not in seen and not (kind == "post" and any(clean(t) == clean(o) for _, _, o, k in found if k in ("reel", "video"))):
                seen.add((x["id"], field)); found.append((x["id"], field, t, kind))
    for p in everything(f"{page}/published_posts", fields="id,comments.limit(50){id,message,from}"):
        for c in (p.get("comments") or {}).get("data", []):
            if (c.get("from") or {}).get("id") == page and clean(c.get("message") or "") != (c.get("message") or ""): found.append((c["id"], "message", c["message"], "own comment"))
    done, bad = 0, []
    for i, (oid, field, old, kind) in enumerate(found, 1):
        print(f"\n[{i}] {kind} {oid}\n--- old:\n{old}\n--- new:\n{clean(old)}")
        if APPLY:
            r = call("POST", oid, **{field: clean(old)}); ok = "error" not in r
            if ok:                                           # look again: only a read-back counts as done
                back = call("GET", oid, fields=field).get(field) or ""; ok = clean(back) == back
            done += ok; print("CHANGED" if ok else f"NOT CHANGED {r.get('error', '(the old text is still there)')}")
            if not ok: bad.append(f"{kind} {oid}")
    text = f"🔎 Old page name on Facebook: looked at {looked} items, found it in {len(found)}." + (f"\n✅ Changed and checked: {done}." if APPLY else "\nNothing was changed (only a list).")
    if bad: text += "\n❌ Not changed: " + ", ".join(bad)
    if PROBLEMS: text += "\n⚠️ Could not read: " + ", ".join(sorted(set(PROBLEMS)))
    open("out/clean_result.txt", "w", encoding="utf-8").write(text); print("\n" + text); sys.exit(1 if bad else 0)
