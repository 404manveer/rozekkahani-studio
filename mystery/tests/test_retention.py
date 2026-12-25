import json,copy,os,sys; R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,R)
from validate_retention import check,BEATS
G=json.load(open(os.path.join(R,"bank","haveli_1.json"),encoding="utf-8")); ids=lambda s:{r for r,_ in check(s)}
def m(fn): s=copy.deepcopy(G); fn(s); return ids(s)
def test_good(): assert check(G)==[]
def test_each_beat_required():
    for b in BEATS: assert "RETENTION-001" in m(lambda s:s["beats"].pop(b)), b
def test_hook_late(): assert "RETENTION-001" in m(lambda s:s["beats"]["hook"].update(shot=3))
def test_proof_after_reveal(): assert "RETENTION-001" in m(lambda s:s["beats"]["proof_action"].update(shot=17))
def test_same_purpose(): assert "RETENTION-002" in m(lambda s:s["shots"][6].update(purpose=s["shots"][5]["purpose"]))
def test_same_purpose_escalates_ok(): assert check((lambda s:(s["shots"][6].update(purpose=s["shots"][5]["purpose"],escalates=dict(kind="emotion",how="he shakes")),s)[1])(copy.deepcopy(G)))==[]
def test_filler(): assert "RETENTION-003" in m(lambda s:[x.update(new="") for x in s["shots"][:7]])
def test_repeat(): assert "RETENTION-003" in m(lambda s:s["shots"][9].update(what_is_new=s["shots"][8]["what_is_new"]))
def test_no_clue(): assert "RETENTION-004" in m(lambda s:s.pop("clue"))
def test_fake_clue(): assert "RETENTION-004" in m(lambda s:s["clue"].update(evidence="लाल चूड़ी"))
def test_clue_too_late(): assert "RETENTION-004" in m(lambda s:s["clue"].update(shot=17))

def test_three_parts(): assert "RETENTION-005" in m(lambda s:s["series"].update(of=3))
def test_part_without_cliffhanger(): assert "RETENTION-005" in m(lambda s:s["series"]["parts"][1].pop("cliffhanger"))
def test_flat_ending(): assert "RETENTION-005" in m(lambda s:s["shots"][-1].update(purpose="lesson2"))
def test_repeated_reveal(): assert "RETENTION-005" in m(lambda s:s["series"]["parts"][2].update(reveal=s["series"]["parts"][1]["reveal"]))
def test_no_series(): assert "RETENTION-005" in m(lambda s:s.pop("series"))

def test_five_parts_ok(): assert "RETENTION-005" not in m(lambda s:(s["series"].update(of=5),s["series"]["parts"].insert(3,dict(part=4,title="x",reveal="बिल्कुल नई सच्चाई यहाँ",cliffhanger="अब क्या?"))))
def test_six_parts(): assert "RETENTION-005" in m(lambda s:s["series"].update(of=6))
def test_two_turning_points(): assert "RETENTION-006" in m(lambda s:s["turning_points"].__delitem__(slice(2,None)))
def test_no_turn_in_the_middle(): assert "RETENTION-006" in m(lambda s:s.update(turning_points=[dict(shot=2,what="a"),dict(shot=4,what="b"),dict(shot=18,what="c")]))
