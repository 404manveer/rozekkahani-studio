"""Gate 2 (after the pictures are drawn): does each picture really show what the plan and the narration need?
Uses Gemini's picture understanding (free key). It never guesses: if no model answers, every vision check is UNVERIFIED
and the video is flagged for a human look. Retry limits are fixed so it can never loop or burn the free quota.
    python -m director.validate_images out/plan.json out/        -> out/image_check.json, exit 0 always (the loop decides)
Result per shot: PASS / FAIL / UNVERIFIED with the model's note."""
import base64, json, os, re, sys, time, urllib.request, urllib.error
MODELS = [m for m in [os.environ.get("GEMINI_MODEL"), "gemini-3.8-flash", "gemini-3.5-flash", "gemini-2.5-flash", "gemini-flash-lite-latest"] if m]
API = "https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"
BUDGET_S = 150          # per picture: at most this long waiting for Gemini
TOTAL_S = 480           # whole job: after this much Gemini waiting the remaining pictures are UNVERIFIED (2026-12-25: a busy Gemini held a job for 31 minutes)
SPENT = [0.0]
DEAD = set()
def ask(jpg_path, prompt):
    if SPENT[0] > TOTAL_S: return None, "Gemini waiting budget for this job is used up"
    t = time.time()
    try: return _ask(jpg_path, prompt)
    finally: SPENT[0] += time.time() - t
def _ask(jpg_path, prompt):
    img = base64.b64encode(open(jpg_path, "rb").read()).decode()
    body = {"contents": [{"parts": [{"inline_data": {"mime_type": "image/jpeg", "data": img}}, {"text": prompt}]}], "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json"}}
    t0 = time.time(); last = "no key"
    for m in MODELS:
        if m in DEAD: continue
        for attempt in range(3):
            if time.time() - t0 > BUDGET_S: return None, "waited too long for Gemini"
            req = urllib.request.Request(API.format(m=m), data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": os.environ.get("GEMINI_API_KEY", "")})
            try:
                r = json.load(urllib.request.urlopen(req, timeout=90)); txt = "".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"])
                txt = re.sub(r"^```(json)?|```$", "", txt.strip(), flags=re.M).strip(); return json.loads(txt), m
            except urllib.error.HTTPError as e:
                last = f"{m}: HTTP {e.code}"; print("[vision]", last)
                if e.code == 429: DEAD.add(m); break
                if e.code in (500, 503): time.sleep(min(30, 6 * (attempt + 1) ** 2)); continue
                DEAD.add(m); break
            except Exception as e: last = f"{m}: {type(e).__name__}"; time.sleep(2)
    return None, last
STRICT_CHECKS = [
    dict(id="anatomy",check="Every visible person has anatomically plausible limbs, exactly two arms and hands where visible, no extra or fused hands, no duplicate limbs; hidden limbs are not required to be visible; if no people are present this check passes",critical=True,kind="vision"),
    dict(id="headroom",check="Every visible person's complete head and hair fit within the image with clear top and side margins of at least about 8 percent where heads are intended; no accidental cropping; if no people are present this check passes",critical=True,kind="vision"),
]
def question(shot):
    crit = [a for a in shot["acceptance"] if a.get("kind") == "vision"]
    if os.getenv("STUDIO_STRICT_VISUALS") == "yes":
        crit += STRICT_CHECKS
    lines = "\n".join(f'- id "{a["id"]}": {a["check"]}' for a in crit)
    return crit, f"""You are a strict quality checker for a children's cartoon picture. Look ONLY at the picture.
Story sentence this picture must illustrate: "{shot['narration']}"
It was drawn from this prompt: "{shot['gemini_prompt'][:700]}"
Answer each check with true (clearly yes), false (clearly no) or null (cannot tell). Count objects carefully; look at feet and footwear.
Checks:
{lines}
Also list any visible text/letters in the picture and any extra person or animal that should not be there.
Return ONLY JSON: {{"checks": [{{"id": "...", "pass": true|false|null, "note": "short reason"}}], "text_in_picture": true|false, "extra_characters": true|false, "summary": "one line of what you see"}}"""
def validate(plan, outdir):
    res = []
    for s in plan["shots"]:
        jpg = os.path.join(outdir, f'scene_{s["shot_id"]:02d}.jpg')
        crit, q = question(s)
        if not os.path.exists(jpg): res.append(dict(shot=s["shot_id"], status="FAIL", items=[], summary="picture file missing")); continue
        ans, who = ask(jpg, q)
        if ans is None: res.append(dict(shot=s["shot_id"], status="UNVERIFIED", items=[dict(id=a["id"], status="UNVERIFIED", critical=a["critical"], note=who) for a in crit], summary=who)); continue
        by = {c.get("id"): c for c in ans.get("checks", [])}; items = []; worst = "PASS"
        for a in crit:
            c = by.get(a["id"], {}); v = c.get("pass")
            st = "PASS" if v is True else ("FAIL" if v is False else "UNVERIFIED"); items.append(dict(id=a["id"], status=st, critical=a["critical"], note=c.get("note", "")))
            if st == "FAIL" and a["critical"]: worst = "FAIL"
            elif st == "UNVERIFIED" and a["critical"] and worst == "PASS": worst = "UNVERIFIED"
        if ans.get("text_in_picture") is True: items.append(dict(id="no-text", status="FAIL", critical=False, note="text/letters visible")); worst = "FAIL" if worst == "PASS" else worst
        if ans.get("extra_characters") is True: items.append(dict(id="no-extra-characters", status="FAIL", critical=True, note="an unplanned character is visible")); worst = "FAIL"
        res.append(dict(shot=s["shot_id"], status=worst, items=items, summary=ans.get("summary", ""), model=who))
    return res
def corrected_prompt(shot, item_results):
    bad = [i for i in item_results if i["status"] == "FAIL"]
    fix = " ".join(f'MUST FIX: {next((a["check"] for a in shot["acceptance"] + STRICT_CHECKS if a["id"] == i["id"]), i["id"])}.' for i in bad if i["id"] != "no-text")
    extra = " No text, no letters. Only the characters named in this prompt." if any(i["id"] in ("no-text", "no-extra-characters") for i in bad) else ""
    return (fix + extra + " " + shot["gemini_prompt"])[:1900] if os.getenv("STUDIO_STRICT_VISUALS") == "yes" else (shot["gemini_prompt"] + " " + fix + extra)[:1900]
if __name__ == "__main__":
    plan = json.load(open(sys.argv[1])); outdir = sys.argv[2]; r = validate(plan, outdir)
    json.dump(r, open(os.path.join(outdir, "image_check.json"), "w"), ensure_ascii=False, indent=1)
    n = {k: sum(1 for x in r if x["status"] == k) for k in ("PASS", "FAIL", "UNVERIFIED")}; print("picture check:", n)
    for x in r:
        if x["status"] != "PASS": print(f'  shot {x["shot"]}: {x["status"]} {x["summary"][:100]} ' + "; ".join(f'{i["id"]}={i["status"]}' for i in x["items"] if i["status"] != "PASS"))
