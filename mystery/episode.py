"""Which part comes next, and what has been told. State lives in state.json on the branch 'evening-state'.
episode.py pick STATE OUT.json [--skip] | ahead STATE STORY.json|- OUTDIR | merge MINE LATEST | advance STATE STORY.json   (a part only counts as told after it was really posted)"""
import json, os, sys, time
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
EMPTY=dict(queue=["haveli_1","haveli_2","haveli_3","haveli_4"],plan=None,part=1,told=[],ready={},history=["हवेली की भूतनी: a mute old woman mistaken for a ghost, a lost daughter, a guilty village head, an old well"],posted=[])
def load(p): return {**json.loads(json.dumps(EMPTY)),**(json.load(open(p,encoding="utf-8")) if os.path.exists(p) else {})}
def save(p,s): json.dump(s,open(p,"w",encoding="utf-8"),ensure_ascii=False,indent=1)
key=lambda plan,part:f"{plan['id']}:{part}"
def bank(n): return json.load(open(os.path.join(HERE,"bank",n+".json"),encoding="utf-8"))
def brand(st):
    "stories written before the page was renamed (27 Dec 2026) still carry the old hashtag"
    if isinstance(st.get("caption"),str): st["caption"]=st["caption"].replace("#RozEkKahani","#DadiKiKahani")
    return st
AHEAD=5; PER_RUN=2          # evenings that should be ready in advance, and how many parts one evening may write
def told_text(s): return f"{s['series_title']}: {s['premise']} Truth behind it: {s.get('secret','')[:260]}"
def fresh_plan(s,W,extra=()):
    "a new serial whose id was never used: a repeated id would look like 'already posted' and stop the serial"
    d=W.plan_series(s["history"]+list(extra)); used={t.rsplit(":",1)[0] for t in s["posted"]}|{x["id"] for x in(s["plan"],s.get("next_plan")) if x}|{"haveli"}; base,n=d["id"],2
    while d["id"] in used: d["id"]=f"{base}-{n}"; n+=1
    return d
def pick(s,skip=False,W=None):
    if skip and (s["queue"] or s["plan"]):                 # drop the serial that is running now; one that is already prepared takes its place
        if s["queue"]: s.update(queue=[])
        else: s["history"].append(told_text(s["plan"])); s.update(plan=s.pop("next_plan",None),part=1,told=[])
        keep={x["id"] for x in(s["plan"],s.get("next_plan")) if x}; s["ready"]={k:v for k,v in s["ready"].items() if k.rsplit(":",1)[0] in keep}
    if s["queue"]: return bank(s["queue"][0])
    W=W or __import__("writer")
    if not s["plan"]: s.update(plan=fresh_plan(s,W),part=1,told=[])
    k=key(s["plan"],s["part"])
    if k not in s["ready"]: s["ready"][k]=W.write_part(s["plan"],s["part"]," ".join(s["told"]))
    return s["ready"][k]
def coming(s):
    "the parts after today's, in the order they will be shown: (plan, part, story or None). Parts of the hand-written serial are always there"
    out=[(None,0,q) for q in s["queue"][1:]]; first=1 if s["queue"] else s["part"]+1
    for pl,a in((s["plan"],first),(s.get("next_plan"),1)):
        if pl: out+=[(pl,n,s["ready"].get(key(pl,n))) for n in range(a,len(pl["parts"])+1)]
    return out
def stock(s):
    "how many evenings after today's are ready without a gap"
    n=0
    for _,_,st in coming(s):
        if not st: break
        n+=1
    return n
def ahead(s,cur,W=None,want=AHEAD,most=PER_RUN,saved=lambda:None):
    "write the coming parts early, so a busy Gemini has to be busy for many evenings before a reel is missing. Returns the new stories; stops quietly at the first problem"
    W=W or __import__("writer"); new=[]; why=""
    try:
        while len(new)<most and stock(s)<want:
            gap=next(((pl,n) for pl,n,st in coming(s) if not st),None)
            if not gap:
                if not s["plan"]: s.update(plan=fresh_plan(s,W),part=1,told=[])
                elif not s.get("next_plan"): s["next_plan"]=fresh_plan(s,W,[told_text(s["plan"])])
                else: break                                # two serials are planned: far enough
                saved(); continue
            pl,n=gap; told=[]
            for i in range(1,n):                           # everything the viewer will have seen by then
                st=s["ready"].get(key(pl,i))
                if st: told.append(W.summary(st))
                elif pl is s["plan"] and i<=len(s["told"]): told.append(s["told"][i-1])
                elif cur and cur["series"]["id"]==pl["id"] and cur["series"]["part"]==i: told.append(W.summary(cur))
            st=W.write_part(pl,n," ".join(told)); s["ready"][key(pl,n)]=st; new.append(st); saved()
    except Exception as e: why=f"{type(e).__name__}: {e}"; print("[ahead] stopped:",why)
    return new,why
def advance(s,st):
    se=st["series"]; tag=f"{se['id']}:{se['part']}"
    if tag in s["posted"]: return False
    s["posted"].append(tag)
    if s["queue"] and s["queue"][0]==f"{se['id']}_{se['part']}": s["queue"].pop(0)
    elif s["plan"] and s["plan"]["id"]==se["id"]:
        s["ready"].pop(tag,None); s["told"].append(" ".join(x["narration"] for x in st["shots"])); s["part"]=se["part"]+1
        if s["part"]>len(s["plan"]["parts"]): s["history"].append(told_text(s["plan"])); s.update(plan=s.pop("next_plan",None),part=1,told=[])
    return True
def merge(l,m):
    "the newest saved memory l wins; only the newly written material of m is added (Post now may be tapped while the next part is being written)"
    l["ready"].update({k:v for k,v in m["ready"].items() if k not in l["posted"] and k not in l["ready"]}); done=lambda p:f"{p['id']}:{len(p['parts'])}" in l["posted"]
    if not l["plan"]: l["plan"]=m["plan"] if m["plan"] and not done(m["plan"]) else m.get("next_plan")
    elif m["plan"] and l["plan"]["id"]==m["plan"]["id"] and m.get("next_plan"): l["next_plan"]=m["next_plan"]
    return l
def readable(st):
    se=st["series"]; return f"📖 {st.get('series_title') or st['title']}\n"+(f"Part {se['part']}/{se['of']}: " if se['of']>1 else "")+f"{st['title']}\n\n"+"\n".join(f"{x['n']}. "+" ".join((f"{v['who'].title()}: " if v['who']!='narrator' else "")+v["text"] for v in (x["voices"] if isinstance(x['voices'][0],dict) else [dict(who='narrator',text=x['narration'])])) for x in st["shots"])
if __name__=="__main__":
    cmd,sp=sys.argv[1:3]; s=load(sp)
    if cmd=="pick": st=brand(pick(s,"--skip" in sys.argv)); json.dump(st,open(sys.argv[3],"w",encoding="utf-8"),ensure_ascii=False,indent=1); save(sp,s); print("today:",st["title"],st["series"]["part"],"/",st["series"]["of"])
    elif cmd=="ahead":                                     # ahead STATE STORY.json|- OUTDIR : one text file per new part, and stock.txt
        out=sys.argv[4]; os.makedirs(out,exist_ok=True); cur=json.load(open(sys.argv[3],encoding="utf-8")) if sys.argv[3]!="-" else None
        new,why=ahead(s,cur,saved=lambda:save(sp,s)); save(sp,s)
        for i,st in enumerate(new,1): open(os.path.join(out,f"part_{i}.txt"),"w",encoding="utf-8").write(readable(st)); print("prepared:",st["title"])
        n=stock(s); open(os.path.join(out,"stock.txt"),"w",encoding="utf-8").write(f"📚 Evening stock: {n} evening(s) after today's part are ready."+(f"\n⚠️ Gemini could not write more today ({why[:160]}). It tries again tomorrow." if why else "")); print("ready evenings:",n)
    elif cmd=="merge": save(sys.argv[3],merge(load(sys.argv[3]),s)); print("merged")
    elif cmd=="advance": print("counted" if advance(s,json.load(open(sys.argv[3],encoding="utf-8"))) else "already counted"); save(sp,s)
