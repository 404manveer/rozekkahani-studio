"""Writes evening mystery serials with free Gemini models. Every draft goes through all rules; a failed draft goes back with the exact problems.
A series is planned once (premise, cast, 4-5 parts), then each part is written with the memory of the earlier parts."""
import json, os, re, time, urllib.request, urllib.error
from check import problems, correction
import validate_scene as VS
HERE=os.path.dirname(os.path.abspath(__file__)); API="https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"
MODELS=[m for m in [os.environ.get("GEMINI_MODEL"),"gemini-3.8-flash","gemini-3.5-flash","gemini-2.5-flash","gemini-3.5-flash-lite","gemini-flash-lite-latest"] if m]
BUDGET=float(os.environ.get("GEMINI_BUDGET_S","900")); SPENT=[0.0]; DEAD=set()
class Busy(Exception): pass
def ask(prompt,temp=.9):
    "first model that answers with JSON; one total time budget for the whole job, so a busy Gemini can never hold it up"
    body=json.dumps({"contents":[{"parts":[{"text":prompt}]}],"generationConfig":{"temperature":temp,"responseMimeType":"application/json","maxOutputTokens":32768}}).encode(); last="no model"
    for rnd in range(3):
        for m in MODELS:
            if m in DEAD: continue
            if SPENT[0]>BUDGET: raise Busy(f"Gemini time budget used up ({last})")
            t=time.time()
            try:
                req=urllib.request.Request(API.format(m=m),data=body,headers={"Content-Type":"application/json","x-goog-api-key":os.environ["GEMINI_API_KEY"]})
                with urllib.request.urlopen(req,timeout=180) as r: d=json.load(r)
                x="".join(p.get("text","") for p in d["candidates"][0]["content"]["parts"]); x=re.sub(r"^```(json)?|```$","",x.strip(),flags=re.M).strip(); j=json.loads(x); print("[writer] answered by",m); return j[0] if isinstance(j,list) and j else j
            except urllib.error.HTTPError as e:
                last=f"{m}: HTTP {e.code}"; print("[writer]",last)
                if e.code in(400,404,429): DEAD.add(m)
            except Exception as e: last=f"{m}: {type(e).__name__}"; print("[writer]",last)
            finally: SPENT[0]+=time.time()-t
        if all(m in DEAD for m in MODELS): break
        time.sleep(20*(rnd+1)); SPENT[0]+=20*(rnd+1)
    raise Busy(f"no Gemini model answered ({last})")
def example():
    "the shape of a finished part, as JSON. Only the format: the repo holds no story text (owner, 2026-12-30)"
    beat={"shot":"<shot number>","what":"<what happens there>"}
    shot={"n":1,"purpose":"<purpose>","new":"<information|decision|reaction|obstacle|consequence|visual_change>","what_is_new":"<Hindi>",
          "narration":"<the texts of voices joined by one space>","voices":[{"who":"narrator","text":"<spoken Hindi line>"}],"action":"<what a character does>",
          "scene":{"set":"<place>","actors":[{"name":"<cast name>","x":0.5,"do":"<do>","mood":"<mood>","to":0.6,"hold":"<prop, only if held>"}],"fx":["<fx>"]},
          "camera":{"view":"<wide|medium|close>","move":"<push|pull|pan|snap|still>"}}
    return json.dumps({"title":"<Hindi>","series_title":"<Hindi>","caption":"<Hindi>","cast":{"<latin_name>":{"type":"<type>","color":"<colour>"}},
        "series":{"id":"<id>","part":1,"of":1,"parts":[{"part":1,"title":"<Hindi>","reveal":"<Hindi>","cliffhanger":"<Hindi question, not on the last part>"}]},
        "beats":{k:beat for k in ("hook","first_reveal","contrast","urgency","proof_action","final_reveal","rule","rule_broken")},
        "turning_points":[beat],"clues":[{"shot":"<shot number>","evidence":"<exact words spoken in that shot>","why":"<why it matters>"}],
        "shots":[shot]},ensure_ascii=False,separators=(",",":"))
TOOLBOX=f"""The film engine can ONLY draw these things. Use exactly these words:
- places ("set"): front (outside an old haveli, one upstairs window), court (haveli courtyard: well at x 0.07, big door at x 0.79), lane (village lane with huts), pit (bottom of a dry well), room (old haveli room: chest at x 0.40, mirror at 0.66, door at 0.89), corridor (long corridor of closed doors), forest (dark forest with old stones)
- cast "type": {", ".join(VS.TYPES)}. white_lady = a silent woman in white with hair over her face (never speaks; can only stand, point, glide, lunge, or "reveal" a kind human face). ghost_child = pale ghost child who may speak. Optional "color": red blue green yellow purple brown white pink orange grey teal; "moustache": true; "turban": a color
- actor: {{"name","x" (0 left to 1 right),"do","mood", optional "to" (0-1, needed when moving), "face" left|right, "hold", "look_back": true}}
- "do": {", ".join(VS.DO)}
- "mood": {", ".join(VS.MOOD)}
- "hold" and close-up "insert": {{"prop"}}: {", ".join(VS.PROPS)} (a photo also needs "of": a cast name)
- "fx": {", ".join(VS.FX)} (window_lit only in front; door_open only in court; day = morning; memory = old memory look; eyes = two eyes open in the dark)
- "thought": a cast name (a memory bubble); there is NO full-screen ghost face, never write "scare"
- "camera": {{"view": wide|medium|close, "on": [names], "move": push|pull|pan|snap|still}} (snap = sudden zoom for shocks)
If the story needs something that is not in the list, change the story. Two people in one shot stand at least 0.10 apart in x; people who talk or touch stand 0.10 to 0.18 apart."""
RULES="""STORY RULES (a program checks them; a story that breaks one is rejected)
1. Shot 1 is the hook: something impossible or wrong that is seen or heard, at most 11 words. No greeting, no introduction, no "once upon a time".
2. The hero tells the story as "I". The narrator IS the hero: narrator lines use मैं, मुझे, मेरा with grammar matching the hero. Use them in the first three shots and often after.
3. One clear rule or risk is told early ("beats.rule") and gets broken later ("beats.rule_broken"), and breaking it has a cost.
4. "clues": 2 or 3 things the viewer can SEE or HEAR, in different earlier shots, each with the exact words said or done there. Each one pays off later.
5. Every event happens BECAUSE of an earlier one, and every person has a clear reason. No sudden rescue, no magic cure.
6. No lesson, no moral, no advice.
7. For HORROR only: the ghost or monster is real. It is never "only a person", a dream or a trick. The cast has a white_lady or a ghost_child. Other genres need no ghost.
8. "beats" names the shot of: hook, rule, rule_broken, first_reveal (in the first 40%), contrast, urgency (a clock, dying light, rising water...), proof_action (the hero DOES something that proves the truth), final_reveal (after the proof).
9. "turning_points": at least 3, one near the middle, never two side by side. At each one the hero's situation flips. The "new" of a turning-point shot is information, decision, obstacle, consequence or reaction, never visual_change.
10. No two neighbouring shots have the same "purpose" (or the second one has "escalates": {"kind": emotion|information|urgency, "how"}). Every shot brings something new ("new": information|decision|reaction|obstacle|consequence|visual_change, plus "what_is_new" in Hindi).
11. 16 to 18 shots, 120 to 155 spoken Hindi words in total, 5 to 13 words per shot. Short, spoken, everyday Hindi in Devanagari, correct grammar and gender. Commas where a storyteller would pause.
12. Scary, but no blood, wounds, weapons used on people, suicide, abuse, gore, religion, caste or real people. Fear comes from sound, dark, faces and what is NOT shown. Children also watch.
13. The lines and the picture of a shot show the same moment. "narration" is exactly the texts of "voices" joined with one space.
14. End with a meaningful new discovery or reversal that pays off earlier evidence; in horror, end with a new chill. Never add a full-screen scare effect.
15. "caption": 2 short Hindi lines, one a question that invites guesses, "Part X/Y", then 3-4 hashtags starting with #DadiKiKahani. Never ask to like, share or tag.
16. Whatever the narrator names must be ON SCREEN in that shot: the place, the object, the person. A well exists only in the set "court" (or "pit", inside it): say कुआँ only there."""
def used_words(history,n=4):
    "title words of the last serials, so the next one does not feel like the same story again"
    return {w for h in history[-n:] for w in re.findall(r"[\u0900-\u097F]+",h.split(":")[0]) if len(w)>3}
def plan_series(history):
    p=f"""You are the head writer of short Hindi horror-mystery serials for Instagram and Facebook Reels. Think of ONE new, original story, complete with its ending. Then plan it in as few parts as it really needs (about one minute each, one part a day): one strong incident is 1 part, a mystery with several clues 2 to 4, only a rich story more, never more than 6. Never stretch it.
It must be clearly different from everything already told:
{chr(10).join('- '+h for h in history[-40:]) or '- (nothing yet)'}
The title must not use these words again: {', '.join(sorted(used_words(history))) or '-'}. The main place must also be a new one (a forest path, a village lane, a dry well, an old rest house...), not the place of the last serial.

What makes people come back: a mystery that can be told in one sentence; every part answers one question and opens a bigger one; each part has its own surprising reveal; the last part answers the mystery, feels fair because the clues were there, and then hits with one new shock. The ghost or monster is real and has a clear rule: what it wants and what you must never do. The hero is a grown man who tells it as "I".
{TOOLBOX}
{RULES}

Return ONLY JSON:
{{"id":"short-latin-slug","series_title":"Hindi title","premise":"one English sentence","secret":"the full truth, 3-5 English sentences","cast":{{"latin_name":{{"type":"...","color":"..."}}}} (3 to 5 people, names in latin letters, simple Indian names),"parts":[{{"part":1,"title":"Hindi","reveal":"Hindi","cliffhanger":"Hindi line: the new shock that ends this part","what_happens":"3-4 English sentences"}}, ...]}}
The last part has no "cliffhanger"."""
    err=""
    for _ in range(4):
        d=ask(p+err,1.0); F=[]
        if not isinstance(d,dict): continue
        c=d.get("cast") or {}; ps=d.get("parts") or []
        if not 1<=len(ps)<=6: F.append("1 to 6 parts are possible")
        if not 2<=len(c)<=6 or any(v.get("type") not in VS.TYPES for v in c.values()) or "narrator" in c: F.append("cast must be 2 to 6 people with allowed types")
        for x in ps[:-1]:
            if not x.get("cliffhanger"): F.append(f"part {x.get('part')} needs a cliffhanger")
        if any(not x.get("reveal") for x in ps): F.append("every part needs a reveal")
        if any(re.sub(r"\W","",str(d.get("series_title",""))) in re.sub(r"\W","",h) for h in history) or not d.get("series_title"): F.append("the title was already used or is missing")
        same=used_words(history)&set(re.findall(r"[\u0900-\u097F]+",str(d.get("series_title",""))))
        if same: F.append("the title repeats a word of a recent serial: "+", ".join(sorted(same))+"; choose a new title and a new main place")
        if not {"white_lady","ghost_child"}&{v.get("type") for v in c.values() if isinstance(v,dict)}: F.append("the ghost is real: the cast needs a white_lady or a ghost_child")
        txt=json.dumps(d,ensure_ascii=False); F+=[f"remove '{w}'" for w in VS.UNSAFE if re.search(r"[\u0900-\u097F]",w) and w in txt]
        if not F:
            for i,x in enumerate(ps,1): x["part"]=i
            ps[-1].pop("cliffhanger",None); d["id"]=re.sub(r"[^a-z0-9-]","",str(d.get("id","series")).lower())[:30] or "series"; return d
        err="\n\nYour last plan was rejected: "+"; ".join(F)+". Send a corrected plan."
    raise Busy("the series plan kept failing the rules")
def write_part(plan,part,told):
    ps=plan["parts"]; of=len(ps); x=ps[part-1]; last=part==of
    head=f"""You are the best Hindi horror-mystery Reel writer. Write PART {part} of {of} of the serial "{plan['series_title']}".
Secret truth (viewers do not know it yet; only reveal what this part should reveal): {plan['secret']}
Cast (use these names; you may leave some out, never add new ones): {json.dumps(plan['cast'],ensure_ascii=False)}
Whole plan: {json.dumps(ps,ensure_ascii=False)}
Already told: {told or '(this is the first part)'}
This part: {json.dumps(x,ensure_ascii=False)}
{"This is the COMPLETE story in one reel: leave out 'Part X/Y' in the caption and end it; the last shot has purpose 'end'." if of==1 else "This is the LAST part: answer the mystery, then end on one new shock; the last shot has purpose 'end'." if last else "The LAST shot has purpose 'cliffhanger', is a new shock. Do not explain it."}
{"" if part==1 else "New viewers arrive every day: within the first three shots, remind them in a few words who is who and what is at stake, without a boring recap."}

{TOOLBOX}

{RULES}
"purpose" is one of: {", ".join(VS.PURPOSES)}.

FORMAT of a finished part (every <...> is a placeholder to fill with your own content; lists show one item):
{example()}

Return ONLY the JSON object of the new part, with the same keys as the format."""
    st=ask(head); F=[]
    for rnd in range(6):
        if isinstance(st,dict):
            st["series"]=dict(id=plan["id"],part=part,of=of,parts=[{k:v for k,v in q.items() if k!="what_happens"} for q in ps]); st["cast"]=plan["cast"]; st["series_title"]=plan["series_title"]; st.pop("custom",None)
            cl=st.get("clues"); st["clue"]=cl[0] if isinstance(cl,list) and cl and isinstance(cl[0],dict) else {}
            for i,s in enumerate(st.get("shots") or [],1):
                if isinstance(s,dict): s["n"]=i; s["narration"]=" ".join(str(v.get("text","")).strip() for v in s.get("voices") or [] if isinstance(v,dict))
            st["genre"]="horror"; F=problems(st)
        else: F=[("FORMAT","the answer was not one JSON object")]
        print(f"[writer] part {part}, draft {rnd+1}: {len(F)} problem(s)"); print("    rules:",", ".join(sorted({q[0] for q in F})) or "-")
        if not F: return polish(st,plan)
        if rnd==5: break
        st=ask(head+"\n\nYOUR LAST DRAFT:\n"+json.dumps(st,ensure_ascii=False,separators=(",",":"))+"\n\n"+correction(F[:14])+"\nKeep everything that was good. Return the whole corrected JSON.",.6)
    raise Busy("the story kept failing the rules: "+", ".join(sorted({a for a,_ in F})))
def polish(st,plan):
    "a second pair of eyes for the language and the logic; its version is used only if it still passes every rule"
    try:
        d=ask(f"""You are a strict Hindi editor and mystery critic. Improve this Reel script WITHOUT changing its structure, number of shots, names or keys.
Fix: wrong Hindi grammar or gender, stiff or translated-sounding lines, lines that do not match the picture, effects without a cause, weak hook, weak last line. Make lines shorter and scarier, never longer. If words quoted in "clues" change in a line, change the evidence too. Keep the hero speaking as "I", add no moral line.
Secret truth: {plan['secret']}
{json.dumps(st,ensure_ascii=False,separators=(",",":"))}
Return ONLY the whole JSON.""",.4)
        for k in("series","cast","series_title","genre"): d[k]=st[k]
        for i,s in enumerate(d["shots"],1): s["n"]=i; s["narration"]=" ".join(v["text"].strip() for v in s["voices"])
        if len(d["shots"])==len(st["shots"]) and not problems(d): print("[writer] editor version used"); return d
        print("[writer] editor version broke a rule; first version kept")
    except Exception as e: print("[writer] no editor pass:",type(e).__name__)
    return st
def summary(st): return " ".join(s["narration"] for s in st["shots"])

