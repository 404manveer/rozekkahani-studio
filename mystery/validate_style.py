"""The owner's approved story style (docs/STORY_STYLE.md, 30 Dec 2026), for what the evening writer makes.
It checks what code can check. Whether a story is frightening and makes sense is still judged by the owner."""
import json, re
from pathlib import Path
MORALS = json.loads((Path(__file__).parent / "studio_rules.json").read_text(encoding="utf-8"))["moral_phrases"]
I_WORDS = {"मैं", "मैंने", "मुझे", "मुझको", "मुझसे", "मेरा", "मेरी", "मेरे", "मुझमें"}
GHOSTS = {"white_lady", "ghost_child"}
WELL = re.compile(r"कु[ँं]?[आए][ँं]?")
WELL_SETS = {"court", "pit"}                       # the only places where a well is drawn


def said_by_hero(shot):
    return " ".join(v.get("text", "") for v in shot.get("voices") or [] if v.get("who") == "narrator")


def check(st):
    F = []; f = lambda r, m: F.append((r, m)); sh = st.get("shots") or []; cast = st.get("cast") or {}; beats = st.get("beats") or {}
    if not sh: return [("STYLE-001", "the story has no shots")]
    first_person = [bool(I_WORDS & set(re.findall(r"[\u0900-\u0963]+", said_by_hero(s)))) for s in sh]
    if not any(first_person[:3]) or sum(first_person) < 4:
        f("STYLE-002", "the hero tells it as \"I\": the narrator lines use मैं / मुझे / मेरा, at least once in the first three shots and four shots in all")
    where = {}
    for name in ("rule", "rule_broken"):
        x = beats.get(name) or {}; k = x.get("shot")
        if not (isinstance(k, int) and 1 <= k <= len(sh) and str(x.get("what", "")).strip()): f("STYLE-003", f"beats.{name} must name the shot and say what the rule or risk is")
        else: where[name] = k
    if len(where) == 2 and not where["rule"] < where["rule_broken"]: f("STYLE-003", "the rule is told first and broken later")
    if where.get("rule", 1) > max(2, len(sh) * .4): f("STYLE-003", "tell the rule or risk early, in the first 40% of the shots")
    end = (beats.get("final_reveal") or {}).get("shot"); good = set()
    for c in st.get("clues") or []:
        k = c.get("shot") if isinstance(c, dict) else None; words = str(c.get("evidence", "")).strip() if isinstance(c, dict) else ""
        if isinstance(k, int) and 1 <= k <= len(sh) and words and words in sh[k - 1].get("narration", "") + " " + sh[k - 1].get("action", "") and (not isinstance(end, int) or k < end): good.add(k)
    if not 2 <= len(good) <= 3: f("STYLE-004", "\"clues\" needs 2 or 3 clues in different shots, each with the exact words said or done there, all before the final reveal")
    text = " ".join(s.get("narration", "") for s in sh)
    if "lesson" in beats or any(s.get("purpose") == "lesson" for s in sh) or any(p in text for p in MORALS): f("STYLE-006", "no lesson and no moral line")
    if any((s.get("scene") or {}).get("scare") for s in sh): f("STYLE-007", "no full-screen ghost face: remove \"scare\" from every shot")
    if any(WELL.search(s.get("narration", "")) and (s.get("scene") or {}).get("set") not in WELL_SETS for s in sh): f("STYLE-009", "a shot that says कुआँ must show the well: use set \"court\" or \"pit\"")
    horror = st.get("genre", "horror") == "horror"
    if horror and not any(c.get("type") in GHOSTS for c in cast.values()): f("STYLE-008", "the ghost is real: the cast has a white_lady or a ghost_child")
    if horror and any(a.get("do") == "reveal" for s in sh for a in (s.get("scene") or {}).get("actors") or []): f("STYLE-008", "the ghost never turns out to be a kind person: do not use \"reveal\"")
    return F

