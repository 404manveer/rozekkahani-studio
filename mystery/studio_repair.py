"""Bounded, private story repairs. Existing check_story remains the source of truth.

Only exact, draft-bound edits are accepted. Code can prove scope and word/count
constraints, not artistic quality: every changed draft still goes to independent review.
"""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
import math
import re

from . import studio_rules as R
from .story_studio import Malformed

CFG = R.RULES["repair_engine"]
SENTENCES = re.compile(r"[^।!?\n]+[।!?]*[\"”’']*")
LOCAL_PREFIXES = {
    "written for the eye": "LANG-LENGTH",
    "nobody says these words": "LANG-STIFF",
    "worn suspense phrases": "LANG-WORN",
    "the first line has": "HOOK-LENGTH",
}
STAGE_PREFIXES = ("morning staging needs", "staging needs", "staging row ")


def fingerprint(value):
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def anchors(text):
    """Stable content IDs with occurrence ordinals; offsets are bound to this draft."""
    seen, out = Counter(), []
    for m in SENTENCES.finditer(text):
        value = m.group().strip()
        if not value:
            continue
        key = fingerprint(value)[:24]
        seen[key] += 1
        left = m.start() + len(m.group()) - len(m.group().lstrip())
        out.append(dict(id=f"S-{key}-{seen[key]}", index=len(out)+1, start=left,
                        end=left+len(value), text=value))
    return out


def stage_anchor(row, index):
    return f"T-{index+1}-{fingerprint(row)[:24]}"


def diagnose(draft, genre):
    """Every legacy gate is retained; add private locations, scope, severity and measures."""
    text, lim = str(draft.get("story") or ""), R.RULES["limits"]
    lines = anchors(text)
    counts = [len(R.words(a["text"])) for a in lines]
    average = sum(counts) / max(1, len(counts))
    stage = draft.get("staging")
    morning = bool(genre and R.TYPES[genre]["slot"] == "morning")
    out = []
    for kind, message in R.check_story(draft, genre):
        code = next((v for k,v in LOCAL_PREFIXES.items() if message.startswith(k)), None)
        loc, scope, excess, fix = [], "story", 1, "Repair the identified defect without losing the approved facts."
        if code == "LANG-LENGTH":
            loc = [dict(a, words=n, maximum=lim["sentence_words"]) for a,n in zip(lines,counts) if n>lim["sentence_words"]]
            if average > lim["average_sentence_words"]:
                loc = [dict(a, words=n, maximum=lim["sentence_words"], target_average=lim["average_sentence_words"])
                       for a,n in zip(lines,counts) if n>lim["average_sentence_words"]]
            scope = "sentence"
            excess = sum(max(0,n-lim["sentence_words"]) for n in counts)+math.ceil(100*max(0,average-lim["average_sentence_words"]))
            fix = "Split or simplify the listed sentences. Preserve meaning, facts, dialogue and clues."
        elif code in ("LANG-STIFF", "LANG-WORN", "HOOK-LENGTH"):
            if code == "HOOK-LENGTH":
                loc = lines[:1]
                excess = max(1, counts[0]-lim["opening_words"]) if counts else 1
                fix = f"Keep the hook's promise and stakes, at most {lim['opening_words']} words."
            elif code == "LANG-STIFF":
                loc = [a for a in lines if set(R.words(a["text"])) & set(R.RULES["stiff_words"])]
                excess = sum(len(set(R.words(a["text"])) & set(R.RULES["stiff_words"])) for a in loc)
                fix = "Use natural spoken Hindi for the specified stiff words."
            else:
                loc = [a for a in lines if R._found(a["text"], "worn_phrases")]
                excess = sum(len(R._found(a["text"], "worn_phrases")) for a in loc)
                fix = "Replace the worn phrase with a specific action or feeling."
            scope = "sentence"
        elif message.startswith(STAGE_PREFIXES):
            code, scope = "STAGE-ROWS", "staging"
            if not isinstance(stage,list) or not 4 <= len(stage) <= 24:
                loc = [dict(field="staging", actual=len(stage) if isinstance(stage,list) else None, minimum=4, maximum=24)]
                excess = 1 + (max(0,4-len(stage),len(stage)-24) if isinstance(stage,list) else 0)
                fix = "Return 4 to 24 actual drawable story moments, each with moment, place, action and object."
            else:
                if morning:
                    indexes=[i for i,row in enumerate(stage) if not isinstance(row,dict) or not all(str(row.get(k) or "").strip() for k in ("moment","place","action"))]
                else:
                    match=re.match(r"staging row (\d+)",message)
                    indexes=[int(match.group(1))-1] if match else []
                loc=[dict(id=stage_anchor(stage[i],i),index=i+1,fields=stage[i],
                          missing=[k for k in ("moment","place","action") if not isinstance(stage[i],dict) or not str(stage[i].get(k) or "").strip()]) for i in indexes]
                excess=max(1,len(loc))
                fix="Correct only the listed staging rows, matching the story and renderer capabilities."
        else:
            # Other gates remain structural/critical, never converted to a local edit by guesswork.
            names = (("the story is not in", "FORMAT-LANGUAGE", "story"),
                     ("the story has", "STORY-LENGTH", "story"),
                     ("the story opens", "HOOK-INTRO", "story"),
                     ("remove:", "SAFETY-WORDS", "story"),
                     ("no like", "INTERACTION-BAIT", "story"),
                     ("do not claim", "INTERACTION-CONTROL", "story"),
                     ("remove the moral", "ENDING-MORAL", "story"),
                     ("only ", "LANG-DIALOGUE", "story"),
                     ("cast must", "CAST-REGISTRY", "cast"),
                     ("morning cartoons", "CAST-MORNING", "cast"))
            match=next(((c,field) for prefix,c,field in names if message.startswith(prefix)),None)
            code,field=match or ("GATE-"+kind.upper()+"-"+fingerprint(message.split(":")[0])[:12],"story")
            loc=[dict(field=field)]
            if code=="HOOK-INTRO":
                loc=[a for a in lines if R._found(a["text"],"banned_openings")] or lines[:1]
            elif code=="SAFETY-WORDS":
                loc=[a for a in lines if any(w.lower() in a["text"].lower() for w in R.scene.UNSAFE)] or loc
            elif code in ("INTERACTION-BAIT","INTERACTION-CONTROL","ENDING-MORAL"):
                registry={"INTERACTION-BAIT":"bait","INTERACTION-CONTROL":"false_control","ENDING-MORAL":"moral_phrases"}[code]
                loc=[a for a in lines if R._found(a["text"],registry)] or loc
            elif message.startswith("'") and message.endswith("is missing"):
                field=message.split("'")[1]
                code="FORMAT-FIELD-"+field.upper()
                loc=[dict(field=field)]
        if not loc:
            scope = "story"
            loc = [dict(field="story")]
        entry=dict(code=code, kind=kind, severity="critical" if kind=="safety" else "major", scope=scope,
                   message=message, locations=loc, excess=max(1,excess), fix=fix)
        if code=="LANG-LENGTH":
            entry["metrics"]={"max_excess":max(0,max(counts,default=0)-lim["sentence_words"]),
                              "overlong_total":sum(max(0,n-lim["sentence_words"]) for n in counts),
                              "average_excess":math.ceil(100*max(0,average-lim["average_sentence_words"]))}
        out.append(entry)
    return out


def penalties(findings):
    scores=Counter()
    for f in findings:
        scores[f["code"]]+=f["excess"]
        for key,value in f.get("metrics",{}).items():
            scores[f["code"]+":"+key]+=value
    return scores


def improves(before, after):
    """No new failed rule, no worsening a failed rule, strict measured improvement."""
    a,b=penalties(before),penalties(after)
    return all(v <= a[k] for k,v in b.items()) and sum(b.values()) < sum(a.values())


def deterministic(draft, genre, before):
    """Only split at an explicit semicolon outside dialogue. Never remove words or invent staging."""
    text=draft["story"]
    locations={a["id"] for f in before if f["code"]=="LANG-LENGTH" for a in f["locations"] if "id" in a}
    if not locations:
        return None
    candidate=deepcopy(draft)
    # No guessing about quotation state across sentences.
    # Record quote state at each sentence start, including explicit paired curly quotes.
    # Unmatched or nested quotations are ambiguous: do not make a punctuation edit.
    active=None
    starts={}
    for i,ch in enumerate(text):
        starts[i]=active
        if ch=='"':
            if active is None: active='"'
            elif active=='"': active=None
            else: return None
        elif ch in ('“','‘'):
            if active is not None: return None
            active='”' if ch=='“' else '’'
        elif ch in ('”','’'):
            if active!=ch: return None
            active=None
    if active is not None:
        return None
    for a in reversed(anchors(text)):
        start,end=a["start"],a["end"]
        if a["id"] not in locations or a["index"]==1 or any(q in a["text"] for q in ('"', "“", "”", "‘", "’")) or starts.get(start):
            continue
        replacement=re.sub(r";(?=\s+\S)", "।",a["text"])
        candidate["story"]=candidate["story"][:start]+replacement+candidate["story"][end:]
    if candidate["story"]==text or R.words(candidate["story"])!=R.words(text):
        return None
    return candidate if improves(before,diagnose(candidate,genre)) else None


def local_plan(draft, findings):
    if not findings or any(f["severity"]=="critical" or f["scope"] not in ("sentence","staging") for f in findings):
        return None
    ids={a["id"] for f in findings if f["scope"]=="sentence" for a in f["locations"]}
    lines=anchors(draft["story"])
    targets=[a for a in lines if a["id"] in ids]
    # Too much of the draft is affected: use the structural path rather than disguising a rewrite.
    cap=min(CFG["max_sentence_targets"],max(1,int(len(lines)*CFG["max_target_fraction"])))
    if len(targets)>cap:
        # A global average can locate many offending sentences. Repair the worst batch,
        # not all of them at once; subsequent measured progress can permit another batch.
        targets=sorted(sorted(targets,key=lambda a:(-len(R.words(a["text"])),a["index"]))[:cap],key=lambda a:a["index"])
    stage_findings=[f for f in findings if f["scope"]=="staging"]
    replace_stage=any(any("id" not in a for a in f["locations"]) for f in stage_findings)
    stage_ids={a["id"] for f in stage_findings for a in f["locations"] if "id" in a}
    return dict(base=fingerprint([draft["story"],draft.get("staging")]), mode="local", targets=targets,
                stage_ids=sorted(stage_ids), replace_stage=replace_stage, findings=findings)


def editorial_plan(draft, issues):
    """Only exact, uniquely anchored quotes permit an editorial patch. Ambiguous/global goes to writer."""
    lines=anchors(draft["story"])
    if not issues or any(i.get("severity")=="critical" or i.get("kind") in ("safety","originality","predictable","ending","staging") for i in issues):
        return None
    picked=set()
    mode="editorial_local"
    for i in issues:
        q=str(i.get("quote") or "").strip()
        if not q or len(R.words(q))<3 or draft["story"].count(q)!=1:
            return None
        indexes=[n for n,a in enumerate(lines) if q in a["text"]]
        if len(indexes)!=1:
            return None
        n=indexes[0]
        if i["kind"]!="language":
            mode="connected"
            picked.update(range(max(0,n-1),min(len(lines),n+2)))
        else:
            picked.add(n)
    if len(picked)>CFG["max_sentence_targets"] or len(picked)>max(1,len(lines)*CFG["max_target_fraction"]):
        return None
    return dict(base=fingerprint([draft["story"],draft.get("staging")]),mode=mode,targets=[lines[n] for n in sorted(picked)],
                stage_ids=[],replace_stage=False,findings=issues)


def aliases(plan):
    return ({f"S{i+1}":a["id"] for i,a in enumerate(plan["targets"])},
            {f"T{i+1}":key for i,key in enumerate(plan["stage_ids"])})


def request(draft, plan, genre):
    lines=anchors(draft["story"])
    indexes={a["index"] for a in plan["targets"]}
    sa,ta=aliases(plan)
    short={value:key for key,value in (sa|ta).items()}
    context=[dict(id=short.get(a["id"],f"READ{a['index']}"),index=a["index"],text=a["text"],editable=a["index"] in indexes) for a in lines
             if any(abs(a["index"]-n)<=1 for n in indexes)]
    stage=bool(plan["stage_ids"] or plan["replace_stage"])
    full=stage or plan["mode"]=="connected"
    target_ids={a["id"] for a in plan["targets"]}
    findings=[]
    for f in plan["findings"]:
        row=deepcopy(f)
        if "locations" in row:
            if f.get("scope")=="sentence":
                row["locations"]=[a for a in row["locations"] if a.get("id") in target_ids]
            for loc in row["locations"]:
                if "id" in loc:
                    loc["id"]=short.get(loc["id"],"read-only")
                loc.pop("start",None);loc.pop("end",None)
        findings.append(row)
    # The model does not have to echo a cryptographic digest. The callback
    # captures the immutable plan and checks the actual draft before application.
    return dict(genre=genre,scope=plan["mode"],findings=findings,sentences=context,
                read_only_story=draft["story"] if full else "", cast=draft.get("cast"), hidden_truth=draft.get("secret"),
                staging=draft.get("staging") if stage else None, editable_staging_ids=list(ta),
                replace_entire_staging=plan["replace_stage"])


def apply_model_patch(draft, plan, data, genre, *, editorial=False):
    if not isinstance(data,dict) or set(data)-{"sentences","staging_rows","staging"}:
        raise Malformed("repair tried to change a prohibited field")
    sa,ta=aliases(plan)
    bound=deepcopy(data)
    for field,allowed in (("sentences",sa),("staging_rows",ta)):
        if field not in bound:continue
        if not isinstance(bound[field],list):
            raise Malformed("invalid sentence patch shape" if field=="sentences" else "invalid staging patch shape")
        for row in bound[field]:
            if not isinstance(row,dict) or not isinstance(row.get("id"),str) or row["id"] not in allowed:
                raise Malformed("sentence patch is outside scope or duplicated" if field=="sentences" else "staging patch is outside scope or duplicated")
            row["id"]=allowed[row["id"]]
    bound["base"]=plan["base"]
    return apply(draft,plan,bound,genre,editorial=editorial)


def apply(draft, plan, data, genre, *, editorial=False):
    if not isinstance(data,dict) or data.get("base")!=plan["base"] or plan["base"]!=fingerprint([draft["story"],draft.get("staging")]):
        raise Malformed("repair base does not match the current draft")
    if set(data)-{"base","sentences","staging_rows","staging"}:
        raise Malformed("repair tried to change a prohibited field")
    rows=data.get("sentences",[])
    if not isinstance(rows,list) or any(not isinstance(r,dict) or set(r)!={"id","text"} for r in rows):
        raise Malformed("invalid sentence patch shape")
    targets={a["id"]:a for a in plan["targets"]}
    seen=set(); edits=[]
    for r in rows:
        key, text=r["id"],r["text"]
        if not isinstance(key,str) or key not in targets or key in seen or not isinstance(text,str) or not text.strip() or len(text)>1000 or len(R.words(text))>max(24,2*len(R.words(targets[key]["text"]))):
            raise Malformed("sentence patch is outside scope or duplicated")
        seen.add(key); a=targets[key]
        if text.strip()!=a["text"]:
            edits.append((a["start"],a["end"],text.strip()))
    candidate=deepcopy(draft)
    for start,end,replacement in sorted(edits,reverse=True):
        candidate["story"]=candidate["story"][:start]+replacement+candidate["story"][end:]
    if "staging" in data:
        if not plan["replace_stage"] or "staging_rows" in data or not isinstance(data["staging"],list):
            raise Malformed("whole staging replacement is outside scope")
        if not 4<=len(data["staging"])<=24 or any(not isinstance(r,dict) or set(r)-{"moment","place","action","object"} or any(not isinstance(v,str) or len(v)>500 for v in r.values()) for r in data["staging"]):
            raise Malformed("invalid staging replacement fields")
        candidate["staging"]=data["staging"]
    if "staging_rows" in data:
        if not isinstance(data["staging_rows"],list) or not isinstance(candidate.get("staging"),list):
            raise Malformed("invalid staging patch shape")
        allowed={stage_anchor(row,i):i for i,row in enumerate(draft["staging"]) if stage_anchor(row,i) in plan["stage_ids"]}
        seen=set()
        for r in data["staging_rows"]:
            if not isinstance(r,dict) or set(r)!={"id","row"} or not isinstance(r["id"],str) or r["id"] not in allowed or r["id"] in seen or not isinstance(r["row"],dict):
                raise Malformed("staging patch is outside scope or duplicated")
            if set(r["row"])-{"moment","place","action","object"} or any(not isinstance(v,str) or len(v)>500 for v in r["row"].values()):
                raise Malformed("invalid staging row fields")
            seen.add(r["id"]); candidate["staging"][allowed[r["id"]]]=r["row"]
    if candidate==draft:
        raise Malformed("repair changed nothing")
    before,after=diagnose(draft,genre),diagnose(candidate,genre)
    if editorial:
        if any(v>penalties(before)[k] for k,v in penalties(after).items()) or candidate["story"]==draft["story"]:
            raise Malformed("editorial patch introduced or worsened a code defect")
    elif not improves(before,after):
        raise Malformed("repair did not reduce code defects without regression")
    return candidate
