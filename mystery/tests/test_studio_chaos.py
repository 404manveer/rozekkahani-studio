"""Many random bad days: broken answers, busy services, stopped machines, impatient owner. The rules that must always hold are checked after every job. On 29 Dec 2026 400 such days passed; 20 of them stay in the regression."""
import json
import random
import pytest
from mystery import studio, studio_policy as policy, studio_opening as O, studio_rules as R
from mystery.story_studio import AuthFailed, BadConfig, Outage, Quota
from mystery.studio_store import Changed
from mystery.tests.studio_fakes import World, review, issue
class Dies(BaseException): pass
@pytest.mark.parametrize("seed",range(20))
def test_day(monkeypatch,tmp_path,seed):
    r=random.Random(seed); w=World(monkeypatch,tmp_path); real=w.send; hard=r.choice([.05,.15,.35])
    def send(self,provider,model,system,user,room,warmth,schema):
        x=r.random()
        if x<hard:
            t=r.choice(["out","quota","daily","auth","cfg","text","odd","die","no","maybe","slow"])
            if t=="die": w.calls.append((provider,"died","","","")); raise Dies()
            if t in("out","slow"): raise Outage("HTTP 503" if t=="out" else "connection failed or timed out")
            if t in("quota","daily"): raise Quota("HTTP 429",900 if t=="quota" else None,t=="daily")
            if t=="auth": raise AuthFailed("HTTP 401")
            if t=="cfg": raise BadConfig("HTTP 404")
            if t=="text": return "hello",model,(100,10)
            if t=="odd": return json.dumps(r.choice([{},{"approved":True},{"faithful":True,"problems":[{"part":99,"problem":"x"}]},{"scenes":[{"start":1,"opens":5}]},{"shots":[1]},{"shots":[{"voices":5}]*16},{"story":7},{"approved":False},{"issues":{"a":1},"approved":True,"scores":[]}])),model,(100,10)
            if t=="no" and "raised_before" in user: return json.dumps(review(False,60,[issue(kind=r.choice(["safety","logic","plot hole"]),severity=r.choice(["minor","major","critical"]))],[(i["id"],r.random()<.5) for i in json.loads(user)["raised_before"]])),model,(100,10)
            if t=="no" and "episodes" in user and "compare" in system: return json.dumps(dict(faithful=r.random()<.5,problems=[dict(part=r.choice([1,2,3,"2",9]),problem="clue missing")])),model,(100,10)
        return real(provider,model,system,user,room,warmth,schema)
    monkeypatch.setattr(studio.Providers,"_send",send)
    told=[]
    for job in range(14):
        w.fresh(); died=False
        try: studio.refill(w.store,w.ai,new=1,clock=w.clock,notify=lambda s:r.random()<.7 and not told.append((s["id"],s["version"])),say=lambda t:r.random()<.7)
        except Dies: died=True; w.store.db.run("DELETE FROM leases")
        except Changed as e: print("CHANGED",e); died=True
        for s in w.store.find("ready","working","paused","held","rejected"):
            n=int(w.store.db.run("SELECT COUNT(*) AS n FROM episodes WHERE story_id=?",s["id"])[0][0]["n"])
            assert not(s["status"]=="working" and not died and not w.store.find("paused")),("stuck",job,s["stage"],s["id"],[x["status"] for x in w.store.find("working","paused")])
            if s["status"]=="ready":
                last=[v for v in s["reviews"] if v["draft"]==len(s["drafts"])-1]
                assert n==len(s["parts"])==len(s["scripts"])>0
                assert s.get("owner_ok") or (last and all(v["approved"] for v in last) and not policy.open_blocking(s["issues"]))
                assert not policy.open_critical(s["issues"]) and not s["faith_open"] and s["faith_by"]["faithful"] and not any(O.check(x["script"]) for x in s["scripts"])
                assert not any(q["draft"]==len(s["drafts"])-1 for q in s["refusals"]) or s.get("owner_ok")
        for u in w.store.db.run("SELECT * FROM usage")[0]:
            cap=w.ai.budget[u["provider"]]; assert int(u["calls"])<=cap.get("calls",1e9) and float(u["neurons"])<=cap.get("neurons",1e9)+1 and int(u["tokens_in"])+int(u["tokens_out"])<=cap.get("tokens",1e12)+1
        rows=w.store.find("ready","held","rejected","paused")
        if rows and r.random()<.4:
            s=r.choice(rows); a=r.choice(["approve","retry","reject","regenerate"]); w.store.request(f"{s['id']}:{a}:{s['version']}",s["id"],a,"scarier",int(w.clock.now))
        if r.random()<.3:
            g=w.store.take(f"t{job}",w.clock.now)
            if g and r.random()<.8: assert w.store.confirm(g["story_id"],g["part"],f"t{job}",w.clock.now)
        w.clock.now+=r.choice([600,3600,9*3600,20*3600])
    assert len(told)==len(set(told))
