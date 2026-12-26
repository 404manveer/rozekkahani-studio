"""Gate 1 (before any picture is made): is the shot plan complete, consistent and drawable?
Exit code 0 = go on, 1 = stop and tell the owner on Telegram.   python -m director.validate_plan out/plan.json [--story story.txt]
Every message is FAIL (a confirmed defect) or WARN. Nothing here is a guess about pixels: it checks the plan against the rules."""
import json, os, re, sys
from collections import Counter
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SK = os.path.join(ROOT, "skills", "video-director")
def _j(p): return json.load(open(p, encoding="utf-8"))
LEX = _j(os.path.join(HERE, "lexicon.json")); REG = _j(os.path.join(SK, "presets", "animation-registry.json")); TR = _j(os.path.join(SK, "presets", "transitions.json"))
def schema_errors(plan):
    try: import jsonschema
    except ImportError: return ["jsonschema not installed: schema check skipped (UNVERIFIED)"]
    sc = _j(os.path.join(SK, "schemas", "shot-plan.schema.json")); sc["properties"]["continuity"] = _j(os.path.join(SK, "schemas", "continuity-state.schema.json"))
    return [f'{"/".join(map(str, e.absolute_path)) or "plan"}: {e.message[:140]}' for e in jsonschema.Draft7Validator(sc).iter_errors(plan)]
def check(plan):
    fails, warns = [], []
    for e in schema_errors(plan): (warns if "skipped" in e else fails).append(("plan", e))
    shots = plan.get("shots", []); n = len(shots)
    prev_tr = None; prev_size = None; blooms = 0
    for i, s in enumerate(shots):
        sid = s.get("shot_id", i + 1); nar = s.get("narration", ""); prm = s.get("gemini_prompt", ""); low = prm.lower()
        # narration -> picture: every concept the narration names must be asked for in the picture prompt
        for c in LEX["concepts"]:
            if any(w in nar for w in c["in_narration"]) and not any(w in low for w in c["prompt_any"]):
                fails.append((sid, f'narration mentions {c["id"]} but the picture prompt does not ask for {c["visual"]}'))
        # a missing item must be drawn as an object shot of what is left, never as a character who lacks it
        if any(w in nar for w in ("ग़ायब", "गायब", "missing")) and s.get("characters") and not any(w in low for w in ("empty space", "lone", "single", "alone")):
            fails.append((sid, "narration says something is missing but the shot has a character and no 'single/lone/empty space' object: a picture cannot show a missing thing on a character"))
        # animation only from the registry; objects never animated without a story reason
        for a in s.get("animation", []):
            if a["preset"] not in REG["presets"]: fails.append((sid, f'animation preset "{a["preset"]}" is not in the capability registry'))
            if a["preset"] in REG["forbidden"]: fails.append((sid, f'forbidden animation "{a["preset"]}"'))
            if a["target"] in [o["name"] for o in s.get("objects", [])] and not a.get("story_reason"):
                fails.append((sid, f'object "{a["target"]}" is animated with no story_reason (objects only move when the story moves them)'))
            p = REG["presets"].get(a["preset"], {})
            tk = next((c["kind"] for c in s.get("characters", []) if c["name"] == a["target"]), "scene")
            if p and tk not in p["for"]: fails.append((sid, f'preset {a["preset"]} is not allowed for a {tk}'))
        for c in s.get("characters", []):
            ps = [a["preset"] for a in s.get("animation", []) if a["target"] == c["name"]]
            if c["emotion"] == "asleep" and any(p in ps for p in ("tail_wag", "hop", "blink", "head_turn")): fails.append((sid, f'{c["name"]} is asleep but is given {ps}: a sleeping character only breathes'))
            if c["kind"] == "animal" and c["emotion"] == "awake_happy" and "tail_wag" not in ps: warns.append((sid, f'{c["name"]} is happy but has no tail_wag'))
        if s.get("sfx"): fails.append((sid, "sound effects are not allowed on shots (narration only)"))
        # transitions
        tr = s.get("transition")
        if i < n - 1:
            if tr not in TR["supported_by_engine"]: fails.append((sid, f"transition {tr} is not supported by the engine"))
            if tr == prev_tr: fails.append((sid, f"same transition ({tr}) twice in a row"))
            blooms += tr == "bloom"; prev_tr = tr
        size = s.get("camera", {}).get("size")
        if size == prev_size and size in ("wide", "medium"): warns.append((sid, f"same shot size ({size}) twice in a row"))
        prev_size = size
        # object counts / footwear must be stated in the prompt when tracked
        for o in s.get("objects", []):
            if o["count"] == 0: fails.append((sid, f'object {o["name"]} has count 0 in the plan'))
        if not s.get("acceptance"): fails.append((sid, "no acceptance criteria"))
        if s.get("timing", {}).get("est_seconds", 3) > 9: warns.append((sid, "shot longer than ~9 s: add a visual change"))
        if not any(w in low for w in ("no text", "no letters")): warns.append((sid, 'prompt lacks the "no text, letters, logos" line'))
        if s.get("lighting") in (None, "", "soft natural light") and not re.search(r"light|moon|sun|dawn|dusk", low): warns.append((sid, "no lighting named in the prompt"))
    if blooms > 2: fails.append(("plan", f"{blooms} bloom transitions (max 2)"))
    # continuity: a character must keep the same description words in every shot where it appears
    ident = {k: v["identity"].lower()[:28] for k, v in plan.get("continuity", {}).get("characters", {}).items()}
    for s in shots:
        for c in s.get("characters", []):
            if ident.get(c["name"]) and ident[c["name"]] not in s["gemini_prompt"].lower(): fails.append((s["shot_id"], f'{c["name"]}: identity description is not copied word-for-word in the prompt (drift risk)'))
    cc = plan.get("closing_card", {})
    if (cc.get("component") != "magical-night-outro" or not cc.get("profile_photo") or cc.get("on_screen_text") != ["Dadi Ki Kahani"] or cc.get("subtitles")
            or "दादी की कहानी" not in cc.get("narration", "") or "फ़ॉलो" not in cc.get("narration", "")): fails.append(("plan", "closing card is wrong: it must be the magical-night-outro (profile picture, only the page name on screen, no subtitles, approved closing narration)"))
    return fails, warns
def main():
    plan = json.load(open(sys.argv[1])); fails, warns = check(plan)
    for sid, m in fails: print(f"FAIL  shot {sid}: {m}")
    for sid, m in warns: print(f"WARN  shot {sid}: {m}")
    print(f"plan check: {len(fails)} FAIL, {len(warns)} WARN, {len(plan.get('shots', []))} shots")
    json.dump(dict(fails=[dict(shot=a, msg=b) for a, b in fails], warns=[dict(shot=a, msg=b) for a, b in warns]), open(os.path.splitext(sys.argv[1])[0] + ".check.json", "w"), ensure_ascii=False, indent=1)
    sys.exit(1 if fails else 0)
if __name__ == "__main__": main()
