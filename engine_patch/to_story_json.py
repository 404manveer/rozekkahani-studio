"""Convert our SHOT/Narration text story into make.py's story.json. The hook is spoken at the start of shot 1; the ending at the end of the last shot.
Usage: python3 to_story_json.py story.txt images_dir out_story.json [tts]   (images are scene_01.jpg, scene_02.jpg ...)"""
import re, json, sys, os
txt, imgdir, out = sys.argv[1:4]; tts = sys.argv[4] if len(sys.argv) > 4 else "kokoro"
t = open(txt, encoding="utf-8").read()
hook = re.search(r"^HOOK:\s*(.*)$", t, re.M).group(1).strip()
nar = [n.strip() for n in re.findall(r"^Narration:\s*(.*)$", t, re.M)]
if not re.search(r"^HOOK_IN_NARRATION:[ \t]*yes[ \t]*$", t, re.M):
    nar[0] = hook + " " + nar[0] # the written ENDING line is no longer spoken: the story video has no closing card inside it; the permanent magical-night-outro is rendered separately and appended (components/magical-night-outro)
shots = [{"image": f"{imgdir}/scene_{i+1:02d}.jpg", "text": n.replace("।", ".")} for i, n in enumerate(nar)]
# the Director's shot plan (if one was made): transition per cut chosen by the story, and how many animals each picture should hold
plan = None
if os.environ.get("PLAN") and os.path.exists(os.environ["PLAN"]): plan = json.load(open(os.environ["PLAN"], encoding="utf-8"))
if plan and len(plan["shots"]) == len(shots):
    for s, p in zip(shots, plan["shots"]):
        s["transition"] = p["transition"]; s["expect_animals"] = sum(1 for c in p["characters"] if c["kind"] == "animal")
json.dump({"title": re.search(r"^TITLE:\s*(.*)$", t, re.M).group(1).strip(), "tts": tts, "voice": "hf_alpha" if tts == "kokoro" else "Charon",
           "lang": "hi", "speed": 1.0, "max_seconds": 90, "fps": 30, "transitions": "auto", "shots": shots}, open(out, "w"), ensure_ascii=False, indent=1)
print(len(shots), "shots ->", out)

