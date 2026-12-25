"""Which part comes next, and what has been told. State lives in state.json on the branch 'evening-state'.
episode.py pick STATE OUT.json [--skip] | prewrite STATE | merge MINE LATEST | advance STATE STORY.json   (a part only counts as told after it was really posted)"""
import json, os, sys, time
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
EMPTY=dict(queue=["haveli_1","haveli_2","haveli_3","haveli_4"],plan=None,part=1,told=[],ready={},history=["हवेली की भूतनी: a mute old woman mistaken for a ghost, a lost daughter, a guilty village head, an old well"],posted=[])
def load(p): return {**json.loads(json.dumps(EMPTY)),**(json.load(open(p,encoding="utf-8")) if os.path.exists(p) else {})}
def save(p,s): json.dump(s,open(p,"w",encoding="utf-8"),ensure_ascii=False,indent=1)
key=lambda plan,part:f"{plan['id']}:{part}"
def bank(n): return json.load(open(os.path.join(HERE,"bank",n+".json"),encoding="utf-8"))
def pick(s,skip=False,W=None):
    if skip: s.update(queue=[],plan=None if not s["queue"] else s["plan"],part=1,told=[]) if (s["queue"] or s["plan"]) else None
    if s["queue"]: return bank(s["queue"][0])
    W=W or __import__("writer")
    if not s["plan"]: s.update(plan=W.plan_series(s["history"]),part=1,told=[])
    k=key(s["plan"],s["part"])
    if k not in s["ready"]: s["ready"]={k:W.write_part(s["plan"],s["part"]," ".join(s["told"]))}
    return s["ready"][k]
def prewrite(s,cur,W=None):
    "write the next needed part one day early: a busy Gemini tomorrow then cannot stop the evening reel. Returns the new story or None"
    W=W or __import__("writer")
    if s["queue"]:                                         # a finished serial is still running: prepare the first part of the next one
        if not s["plan"]: s.update(plan=W.plan_series(s["history"]),part=1,told=[])
        part,told=1,""
    else:
        if s["part"]>=len(s["plan"]["parts"]):
            nx=s.get("next_plan") or W.plan_series(s["history"]+[f"{s['plan']['series_title']}: {s['plan']['premise']}"]); s["next_plan"]=nx; k=key(nx,1)
            if k in s["ready"]: return None
            s["ready"][k]=W.write_part(nx,1,""); return s["ready"][k]
        part=s["part"]+1; told=" ".join(s["told"]+[W.summary(cur)])
    k=key(s["plan"],part)
    if k in s["ready"]: return None
    s["ready"][k]=W.write_part(s["plan"],part,told); return s["ready"][k]
def advance(s,st):
    se=st["series"]; tag=f"{se['id']}:{se['part']}"
    if tag in s["posted"]: return False
    s["posted"].append(tag)
    if s["queue"] and s["queue"][0]==f"{se['id']}_{se['part']}": s["queue"].pop(0)
    elif s["plan"] and s["plan"]["id"]==se["id"]:
        s["ready"].pop(tag,None); s["told"].append(" ".join(x["narration"] for x in st["shots"])); s["part"]=se["part"]+1
        if s["part"]>len(s["plan"]["parts"]): s["history"].append(f"{s['plan']['series_title']}: {s['plan']['premise']}"); s.update(plan=s.pop("next_plan",None),part=1,told=[])
    return True
def merge(l,m):
    "the newest saved memory l wins; only the newly written material of m is added (Post now may be tapped while the next part is being written)"
    l["ready"].update({k:v for k,v in m["ready"].items() if k not in l["posted"] and k not in l["ready"]}); done=lambda p:f"{p['id']}:{len(p['parts'])}" in l["posted"]
    if not l["plan"]: l["plan"]=m["plan"] if m["plan"] and not done(m["plan"]) else m.get("next_plan")
    elif m["plan"] and l["plan"]["id"]==m["plan"]["id"] and m.get("next_plan"): l["next_plan"]=m["next_plan"]
    return l
def readable(st):
    se=st["series"]; return f"📖 {st.get('series_title') or st['title']}\nPart {se['part']}/{se['of']}: {st['title']}\n\n"+"\n".join(f"{x['n']}. "+" ".join((f"{v['who'].title()}: " if v['who']!='narrator' else "")+v["text"] for v in (x["voices"] if isinstance(x['voices'][0],dict) else [dict(who='narrator',text=x['narration'])])) for x in st["shots"])
if __name__=="__main__":
    cmd,sp=sys.argv[1:3]; s=load(sp)
    if cmd=="pick": st=pick(s,"--skip" in sys.argv); json.dump(st,open(sys.argv[3],"w",encoding="utf-8"),ensure_ascii=False,indent=1); save(sp,s); print("today:",st["title"],st["series"]["part"],"/",st["series"]["of"])
    elif cmd=="prewrite":
        n=prewrite(s,json.load(open(sys.argv[3],encoding="utf-8"))); save(sp,s)
        if n: open(sys.argv[4],"w",encoding="utf-8").write(readable(n)); print("prepared:",n["title"])
        else: print("the next part is already prepared")
    elif cmd=="merge": save(sys.argv[3],merge(load(sys.argv[3]),s)); print("merged")
    elif cmd=="advance": print("counted" if advance(s,json.load(open(sys.argv[3],encoding="utf-8"))) else "already counted"); save(sp,s)
