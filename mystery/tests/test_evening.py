import json,copy,os,sys,urllib.error,io; R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,R)
import episode as E, writer as W, validate_scene as VS; from check import problems

def test_garbage(): assert problems({"shots":[1,2]}) and problems({}) 
class FakeW:
    def plan_series(self,h): self.h=h; return dict(id=f"s{len(h)}",series_title=f"T{len(h)}",premise="p",secret="s",cast={},parts=[dict(part=i,reveal="r") for i in(1,2,3,4)])
    def write_part(self,pl,p,t): return dict(title=f"{pl['id']}-{p}",told=t,series_title=pl["series_title"],series=dict(id=pl["id"],part=p,of=4),shots=[dict(narration=f"n{p}")])
    def summary(self,s): return s["shots"][0]["narration"]
def evenings(n,s,w,race=False,busy=()):
    got=[]; stocks=[]
    for d in range(n):
        W2=Busy() if d in busy else w; st=E.pick(s,W=W2)
        if race: mine=copy.deepcopy(s); E.ahead(mine,st,W=W2); E.advance(s,st); s=E.merge(json.loads(json.dumps(s)),json.loads(json.dumps(mine)))   # "Post now" while the writer is working
        else: E.ahead(s,st,W=W2); stocks.append(E.stock(s)); E.advance(s,st); s=json.loads(json.dumps(s))
        got.append((st["series"]["id"],st["series"]["part"]))
    return got,stocks,s
class Busy:
    def plan_series(self,h): raise RuntimeError("503")
    def write_part(self,*a): raise RuntimeError("503")
    def summary(self,s): return "x"
def in_order(got): return [p for _,p in got]==([1,2,3,4]*9)[:len(got)] and len({i for i,_ in got})==-(-len(got)//4)
def test_post_now_while_parts_are_written(): assert in_order(evenings(20,E.load("none"),FakeW(),race=True)[0])
def test_gemini_busy_for_four_evenings_changes_nothing(): assert in_order(evenings(20,E.load("none"),FakeW(),busy=(8,9,10,11))[0])
def test_same_part_is_never_written_twice():
    w=FakeW(); seen=[]; o=w.write_part; w.write_part=lambda pl,p,t:(seen.append((pl["id"],p)),o(pl,p,t))[1]; evenings(16,E.load("none"),w); assert len(seen)==len(set(seen))
def test_repeated_serial_id_gets_a_new_name():
    class Same(FakeW):
        def plan_series(self,h): return dict(FakeW.plan_series(self,h),id="series")
    got,_,_=evenings(16,E.load("none"),Same()); assert in_order(got)
def test_skip_uses_the_prepared_serial():
    w=FakeW(); _,_,s=evenings(5,E.load("none"),w); a=s["plan"]["id"]; b=(s.get("next_plan") or {}).get("id"); st=E.pick(s,True,W=w); assert st["series"]["id"]!=a and (not b or st["series"]["id"]==b) and st["series"]["part"]==1
def test_skip_starts_a_new_serial(): s=E.load("none"); st=E.pick(s,True,W=FakeW()); assert st["series"]["id"]!="haveli" and st["series"]["part"]==1

def test_busy_gemini_moves_to_the_next_model(monkeypatch):
    calls=[]
    def op(req,timeout=0):
        calls.append(req.full_url)
        if len(calls)<3: raise urllib.error.HTTPError(req.full_url,(503,429)[len(calls)-1],"x",{},None)
        return io.BytesIO(json.dumps({"candidates":[{"content":{"parts":[{"text":'{"a":1}'}]}}]}).encode())
    monkeypatch.setenv("GEMINI_API_KEY","k"); monkeypatch.setattr(W.urllib.request,"urlopen",op); assert W.ask("p")=={"a":1} and len(set(calls))==3; W.DEAD.clear()
