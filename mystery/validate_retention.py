"""RETENTION rules (owner's rules, 2026-12-25): stops a boring story before anything is drawn.
usage: python3 validate_retention.py story.json   -> exit 0 = pass, 1 = back to the writer (prints the correction request)
It checks structure and evidence. It cannot measure whether people will like the story: the owner still reads it."""
import json, re, sys
BEATS = ["hook", "first_reveal", "contrast", "urgency", "proof_action", "final_reveal", "lesson"]
NEW = {"information", "decision", "reaction", "obstacle", "consequence", "visual_change"}
STOP = set("और एक यह वह वे था थी थे है हैं को का की के में से पर ने तो भी ही बस अब कि जो the a and".split())
words = lambda t: {w for w in re.findall(r"[\u0900-\u0963\u0966-\u097Fa-zA-Z]+", (t or "").lower()) if w not in STOP}
def same(a, b): A, B = words(a), words(b); return len(A & B) / max(1, min(len(A), len(B))) if A and B else 0
def check(st):
    F = []; sh = st.get("shots", []); n = len(sh); B = st.get("beats", {}); f = lambda r, m: F.append((r, m))
    if not n: return [("RETENTION-001", "the story has no shots")]
    ok = {}
    for b in BEATS:                                                                     # 001
        x = B.get(b) or {}; k = x.get("shot")
        if not k or not str(x.get("what", "")).strip(): f("RETENTION-001", f"'{b}' is missing: name the shot and say what it is")
        elif not (isinstance(k, int) and 1 <= k <= n): f("RETENTION-001", f"'{b}' points to shot {k}, which does not exist")
        else: ok[b] = k
    if ok.get("hook", 1) != 1: f("RETENTION-001", "the hook must be shot 1")
    if ok.get("first_reveal", 1) > max(2, round(n * .4)): f("RETENTION-001", f"first reveal comes too late (shot {ok['first_reveal']} of {n}; must be in the first 40%)")
    for a, b in (("urgency", "final_reveal"), ("proof_action", "final_reveal"), ("first_reveal", "final_reveal")):
        if a in ok and b in ok and ok[a] >= ok[b]: f("RETENTION-001", f"'{a}' must come before '{b}'")
    if "lesson" in ok and "final_reveal" in ok and ok["lesson"] < ok["final_reveal"]: f("RETENTION-001", "the lesson must come after the final reveal")
    if "proof_action" in ok and not str(sh[ok["proof_action"] - 1].get("action", "")).strip(): f("RETENTION-001", "the proof must be something a character DOES on screen (fill 'action')")
    for i in range(1, n):                                                               # 002
        a, b = sh[i - 1], sh[i]
        if a.get("purpose") == b.get("purpose"):
            e = b.get("escalates") or {}
            if e.get("kind") not in ("emotion", "information", "urgency") or not str(e.get("how", "")).strip(): f("RETENTION-002", f"shots {i} and {i+1} both have the purpose '{b.get('purpose')}' and shot {i+1} does not escalate")
    fresh, seen = 0, []                                                                 # 003
    for i, s in enumerate(sh, 1):
        w = str(s.get("what_is_new", "")).strip(); good = s.get("new") in NEW and bool(w)
        if good and any(same(w, p) > .8 for p in seen): good = False; f("RETENTION-003", f"shot {i} claims something new, but it repeats an earlier shot: '{w}'")
        fresh += good; seen.append(w)
    if fresh < .7 * n: f("RETENTION-003", f"only {fresh} of {n} shots ({100*fresh//n}%) bring something new; at least 70% must")
    c = st.get("clue") or {}; k = c.get("shot"); r = ok.get("final_reveal")             # 004
    if not k or not c.get("evidence"): f("RETENTION-004", "no earlier clue supports the final reveal")
    elif r and k >= r: f("RETENTION-004", f"the clue (shot {k}) must come before the final reveal (shot {r})")
    elif isinstance(k, int) and 1 <= k <= n and c["evidence"] not in sh[k-1].get("narration", "") + " " + sh[k-1].get("action", ""): f("RETENTION-004", f"the clue '{c['evidence']}' is not really said or shown in shot {k}")
    se = st.get("series") or {}; of, p = se.get("of", 0), se.get("part", 0)               # 005 (owner, 2026-12-29): the finished story decides how many parts it needs; one part is a complete story
    if not isinstance(of, int) or not 1 <= of <= 8: f("RETENTION-005", "a story has 1 to 8 parts")
    else:
        pl = se.get("parts") or []
        if len(pl) != of or any(not str(x.get("reveal", "")).strip() for x in pl): f("RETENTION-005", f"plan all {of} parts now, each with its own reveal")
        for x in pl[:-1]:
            if not str(x.get("cliffhanger", "")).strip(): f("RETENTION-005", f"part {x.get('part')} has no cliffhanger")
        for i in range(1, len(pl)):
            if same(pl[i].get("reveal", ""), pl[i-1].get("reveal", "")) > .8: f("RETENTION-005", f"part {i+1} reveals the same thing as part {i}")
        if not 1 <= p <= of: f("RETENTION-005", f"part {p} of {of} does not exist")
        elif p < of and (sh[-1].get("purpose") != "cliffhanger" or "?" not in sh[-1].get("narration", "")): f("RETENTION-005", "the last shot must be a cliffhanger that asks an open question")
        elif p == of and sh[-1].get("purpose") == "cliffhanger": f("RETENTION-005", "the last part must answer the mystery, not open a new one")
    tp = st.get("turning_points") or []; ks = sorted(x.get("shot") for x in tp if isinstance(x.get("shot"), int) and str(x.get("what", "")).strip())   # 006 (owner): the story must turn
    if len(set(ks)) < 3: f("RETENTION-006", "name at least 3 turning points (shot + what changes for the hero)")
    else:
        if any(not 1 < k <= n for k in ks): f("RETENTION-006", "a turning point must be in shots 2 to the last")
        if any(b - a < 2 for a, b in zip(ks, ks[1:])): f("RETENTION-006", "two turning points are side by side; leave at least one shot between them")
        if not any(.33 * n <= k <= .7 * n for k in ks): f("RETENTION-006", "no turning point near the middle of the story, where viewers leave")
        for k in ks:
            if 1 < k <= n and sh[k-1].get("new") not in ("information", "decision", "obstacle", "consequence", "reaction"): f("RETENTION-006", f"shot {k} is called a turning point but nothing changes there: its \"new\" is \"{sh[k-1].get('new')}\"; let something really change in that shot and set \"new\" to information, decision, obstacle, consequence or reaction, or choose another shot")
    return F
def correction(F): return "The story was rejected. Fix ONLY these points and send the whole story again:\n" + "\n".join(f"- {r}: {m}" for r, m in F)
if __name__ == "__main__":
    st = json.load(open(sys.argv[1], encoding="utf-8")); F = check(st)
    if F: print(correction(F)); sys.exit(1)
    fresh = sum(s.get("new") in NEW for s in st["shots"]); print(f"PASS  all 6 retention rules ({len(st['shots'])} shots, {100*fresh//len(st['shots'])}% bring something new)")
