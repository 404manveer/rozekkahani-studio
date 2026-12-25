import json,copy,os,sys,urllib.error,io; R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,R)
import episode as E, writer as W, validate_scene as VS; from check import problems
B=lambda n:json.load(open(os.path.join(R,"bank",f"haveli_{n}.json"),encoding="utf-8")); G=B(2)
def m(fn): s=copy.deepcopy(G); fn(s); return {r for r,_ in problems(s)}
def test_bank_passes(): assert all(problems(B(n))==[] for n in(1,2,3,4))
def test_blood(): assert "SAFE-001" in m(lambda s:(s["shots"][3]["voices"][0].update(text="फ़र्श पर खून था।"),s["shots"][3].update(narration="फ़र्श पर खून था।")))
def test_unknown_action(): assert "SCENE-005" in m(lambda s:s["shots"][0]["scene"]["actors"][0].update(do="fly"))
def test_unknown_place(): assert "SCENE-004" in m(lambda s:s["shots"][0]["scene"].update(set="castle"))
def test_cliffhanger_needs_scare(): assert "SCARE-001" in m(lambda s:s["shots"][-1]["scene"].pop("scare"))
def test_garbage(): assert problems({"shots":[1,2]}) and problems({}) 
class FakeW:
    def plan_series(self,h): self.h=h; return dict(id=f"s{len(h)}",series_title=f"T{len(h)}",premise="p",secret="s",cast={},parts=[dict(part=i,reveal="r") for i in(1,2,3,4)])
    def write_part(self,pl,p,t): return dict(title=f"{pl['id']}-{p}",told=t,series_title=pl["series_title"],series=dict(id=pl["id"],part=p,of=4),shots=[dict(narration=f"n{p}")])
    def summary(self,s): return s["shots"][0]["narration"]
def test_twelve_evenings_in_order(tmp_path):
    p=str(tmp_path/"s.json"); w=FakeW(); got=[]
    for _ in range(12): s=E.load(p); st=E.pick(s,W=w); E.prewrite(s,st,W=w); assert E.prewrite(s,st,W=w) is None; E.advance(s,st); E.save(p,s); got.append((st["series"]["id"],st["series"]["part"]))
    assert got==[("haveli",i) for i in(1,2,3,4)]+[(got[4][0],i) for i in(1,2,3,4)]+[(got[8][0],i) for i in(1,2,3,4)] and got[4][0]!=got[8][0]
def test_post_now_while_next_part_is_written():
    w=FakeW(); saved=E.load("none"); got=[]
    for _ in range(12):
        st=E.pick(saved,W=w); mine=copy.deepcopy(saved); E.prewrite(mine,st,W=w); E.advance(saved,st)            # posted first ...
        saved=E.merge(saved,mine); got.append((st["series"]["id"],st["series"]["part"]))                          # ... then the writer saves
    assert [p for _,p in got]==[1,2,3,4]*3 and len({i for i,_ in got})==3
def test_rejected_part_is_not_lost(tmp_path): s=E.load("none"); a=E.pick(s); b=E.pick(s); assert a["title"]==b["title"] and s["queue"][0]=="haveli_1"
def test_posting_twice_counts_once(): s=E.load("none"); a=E.pick(s); assert E.advance(s,a) and not E.advance(s,a) and s["queue"][0]=="haveli_2"
def test_skip_starts_a_new_serial(): s=E.load("none"); st=E.pick(s,True,W=FakeW()); assert st["series"]["id"]!="haveli" and st["series"]["part"]==1
PLAN=dict(id="x",series_title="नई कहानी",premise="p",secret="s",cast=G["cast"],parts=G["series"]["parts"])
def test_writer_sends_back_bad_drafts(monkeypatch):
    bad=copy.deepcopy(G); bad["shots"]=bad["shots"][:9]; q=[bad,copy.deepcopy(G),{"x":1}]; seen=[]
    monkeypatch.setattr(W,"ask",lambda p,t=.9:(seen.append(p),q.pop(0))[1]); st=W.write_part(PLAN,2,""); assert problems(st)==[] and "SCENE-002" in seen[1]
def test_writer_gives_up_instead_of_using_a_bad_story(monkeypatch):
    monkeypatch.setattr(W,"ask",lambda p,t=.9:{"shots":[]})
    try: W.write_part(PLAN,2,""); assert False
    except W.Busy: pass
def test_busy_gemini_moves_to_the_next_model(monkeypatch):
    calls=[]
    def op(req,timeout=0):
        calls.append(req.full_url)
        if len(calls)<3: raise urllib.error.HTTPError(req.full_url,(503,429)[len(calls)-1],"x",{},None)
        return io.BytesIO(json.dumps({"candidates":[{"content":{"parts":[{"text":'{"a":1}'}]}}]}).encode())
    monkeypatch.setenv("GEMINI_API_KEY","k"); monkeypatch.setattr(W.urllib.request,"urlopen",op); assert W.ask("p")=={"a":1} and len(set(calls))==3; W.DEAD.clear()
def test_turning_point_message_names_the_field():
    s=copy.deepcopy(B(2)); s["shots"][s["turning_points"][0]["shot"]-1]["new"]="visual_change"; x=[q for a,q in problems(s) if a=="RETENTION-006"]
    assert len(x)==1 and "visual_change" in x[0] and "obstacle" in x[0]
def test_new_serial_does_not_repeat_title_words(monkeypatch):
    plan=lambda t:dict(id="x",series_title=t,premise="p",secret="s",cast=dict(raghu=dict(type=VS.TYPES[0] if not isinstance(VS.TYPES,dict) else list(VS.TYPES)[0]),meera=dict(type=list(VS.TYPES)[0])),parts=[dict(part=i,title="t",reveal=f"r{i}",cliffhanger="c?",what_happens="w") for i in range(1,5)])
    q=[plan("हवेली का साया"),plan("जंगल की आवाज़")]; seen=[]
    monkeypatch.setattr(W,"ask",lambda p,t=.9:(seen.append(p),q.pop(0))[1]); d=W.plan_series(list(E.EMPTY["history"]))
    assert d["series_title"]=="जंगल की आवाज़" and "हवेली" in seen[1].split("rejected: ")[-1]
