"""Structural fixtures only. Verify scopes and quotas, not a creative plot."""
import copy
import pytest
from mystery import studio_repair as P, studio_rules as R, studio_preview as preview
from mystery.story_studio import Malformed, Hold
from mystery.tests.studio_fakes import draft, World


def invalid_length():
    d=draft()
    a=P.anchors(d["story"])[3]
    # Tokens deliberately exceed the hard count; no new story content.
    long=("शब्द "*10).strip()+"; "+("शब्द "*10).strip()+"।"
    d["story"]=d["story"][:a["start"]]+long+d["story"][a["end"]:]
    return d


@pytest.mark.parametrize("genre",list(R.TYPES))
def test_exact_sentence_location_and_staging_independent(genre):
    d=invalid_length()
    d["staging"]=[]
    before=P.diagnose(d,genre)
    length=next(f for f in before if f["code"]=="LANG-LENGTH")
    assert length["locations"][0]["index"]==4
    assert length["locations"][0]["words"]==20
    plan=P.local_plan(d,before)
    assert plan["replace_stage"]
    fix=draft()["staging"]
    fixed=P.apply(d,plan,dict(base=plan["base"],staging=fix),genre)
    assert fixed["story"]==d["story"] and fixed["cast"]==d["cast"]
    assert P.penalties(P.diagnose(fixed,genre))["STAGE-ROWS"]==0
    assert P.penalties(P.diagnose(fixed,genre))["LANG-LENGTH"]>0


def test_deterministic_split_retains_words_and_uncorrected_ranges():
    d=invalid_length()
    before=P.diagnose(d,"emotional")
    fixed=P.deterministic(d,"emotional",before)
    assert fixed and P.improves(before,P.diagnose(fixed,"emotional"))
    assert R.words(fixed["story"])==R.words(d["story"])
    assert fixed["story"]==d["story"].replace(";", "।",1)


def test_no_deterministic_split_in_quoted_dialogue():
    d=invalid_length()
    a=P.anchors(d["story"])[3]
    d["story"]=d["story"][:a["start"]]+'"'+a["text"]+'"'+d["story"][a["end"]:]
    assert P.deterministic(d,"emotional",P.diagnose(d,"emotional")) is None


def test_scoped_patch_exact_untouched_text_and_rollback():
    d=invalid_length()
    before=P.diagnose(d,"emotional");plan=P.local_plan(d,before);a=plan["targets"][0]
    result=P.apply(d,plan,dict(base=plan["base"],sentences=[dict(id=a["id"],text=a["text"].replace(";","।"))]),"emotional")
    assert result["story"]==d["story"][:a["start"]]+a["text"].replace(";","।")+d["story"][a["end"]:]
    for response in (
        dict(base="stale",sentences=[]),
        dict(base=plan["base"],sentences=[dict(id="unlisted",text="शब्द।")]),
        dict(base=plan["base"],cast={}),
        dict(base=plan["base"],sentences=[dict(id=a["id"],text=a["text"])]),
        dict(base=plan["base"],sentences=[dict(id=a["id"],text="खून।")]),
        dict(base=plan["base"],sentences=[dict(id=a["id"],text="शब्द।")]*2),
    ):
        with pytest.raises(Malformed):
            P.apply(d,plan,response,"emotional")
    assert d==invalid_length()


def test_staging_repairs_only_invalid_row_and_never_narration():
    d=draft();d["staging"]=copy.deepcopy(d["staging"])
    d["staging"][2]=dict(moment="",place="court",action="stand",object="")
    before=P.diagnose(d,"emotional");plan=P.local_plan(d,before)
    assert not plan["replace_stage"] and len(plan["stage_ids"])==1
    result=P.apply(d,plan,dict(base=plan["base"],staging_rows=[dict(id=plan["stage_ids"][0],row=draft()["staging"][2])]),"emotional")
    assert result["story"]==d["story"]
    assert result["staging"][:2]==d["staging"][:2] and result["staging"][3:]==d["staging"][3:]
    assert not R.check_story(result,"emotional")


def test_editorial_anchors_must_be_unique_and_budget_is_separate():
    d=draft()
    a=P.anchors(d["story"])[0]
    issue=dict(quote=a["text"],kind="language",severity="major")
    plan=P.editorial_plan(d,[issue])
    assert plan and plan["mode"]=="editorial_local"
    assert not P.editorial_plan(d,[dict(issue,quote="चाबी")])
    assert not P.editorial_plan(d,[dict(issue,severity="critical")])
    assert P.CFG["editorial_local_rounds"]==2


def test_recovery_only_code_rejection_never_editorial_or_safety():
    d=invalid_length()
    row=dict(genre="emotional",status="rejected",stage="review",drafts=[d],reviews=[],refusals=[],
             reason="revision limit reached: the code checks still fail: language",issues=[dict(by="code",severity="major")])
    assert preview.eligible_technical_recovery(row,"emotional")
    assert not preview.eligible_technical_recovery(dict(row,reviews=[{}]),"emotional")
    assert not preview.eligible_technical_recovery(dict(row,issues=[dict(by="code",severity="critical")]),"emotional")
    assert not preview.eligible_technical_recovery(dict(row,repair_recovery_attempted=True),"emotional")


def test_real_flow_staging_patch_does_not_consume_editorial_revision(monkeypatch,tmp_path):
    w=World(monkeypatch,tmp_path);s=w.studio.new("emotional")
    original=draft();original["staging"]=[]
    s.update(title=original["title"],concept=original["concept"],secret=original["secret"],cast=original["cast"],stage="check",
             drafts=[dict(original,revision=0,repair=0,writer=dict(provider="gemini",model="gemini-3.8-flash"),code_check=[])])
    w.ai.story(s)
    w.studio.do_check(s)
    assert s["stage"]=="repair" and s["revision"]==0 and not w.calls
    def fix(user):
        import json
        data=json.loads(user)
        assert "base" not in data
        return dict(staging=draft()["staging"])
    w.plan["gemini","repair"]=fix
    w.studio.do_repair(s)
    w.studio.do_check(s)
    assert s["stage"]=="review" and s["revision"]==0 and len(w.calls)==1
    assert s["drafts"][0]["story"]==s["drafts"][1]["story"]==original["story"]
    assert s["repair_counts"]=={"local":1} and s["repair_history"][0]["outcome"]=="accepted"
    assert s["repair_history"][0]["usage"]["calls"]>=1
    assert not w.store.stock() and not s["reviews"]


def test_bad_local_patch_stops_and_keeps_old_draft(monkeypatch,tmp_path):
    w=World(monkeypatch,tmp_path);s=w.studio.new("emotional")
    d=draft();d["staging"]=[]
    s.update(stage="check",drafts=[dict(d,revision=0,repair=0,writer=dict(provider="gemini",model="gemini-3.8-flash"),code_check=[])])
    w.ai.story(s)
    w.studio.do_check(s)
    w.plan["gemini","repair"]=[dict(base="wrong")]
    with pytest.raises(Hold):
        w.studio.do_repair(s)
    assert len(s["drafts"])==1 and s["hold_kind"]=="repair"
    assert s["repair_history"][0]["outcome"]=="rolled_back" and len(w.calls)==1

def test_repair_diagnostics_classify_only_fixed_codes():
    assert preview.safe_visual_failure("repair did not reduce code defects without regression")=="REPAIR_NO_PROGRESS"
    assert preview.safe_visual_failure("repair did not reduce code defects without regression PRIVATE")=="UNCLASSIFIED"
    assert preview.safe_visual_failure("repair base does not match the current draft")=="REPAIR_BASE"


def test_model_protocol_uses_short_ids_but_checks_current_draft():
    d=invalid_length();plan=P.local_plan(d,P.diagnose(d,"emotional"))
    req=P.request(d,plan,"emotional")
    assert "base" not in req and any(a["editable"] and a["id"]=="S1" for a in req["sentences"])
    original=plan["targets"][0]
    data=dict(sentences=[dict(id="S1",text=original["text"].replace(";","।"))])
    fixed=P.apply_model_patch(d,plan,data,"emotional")
    assert R.words(fixed["story"])==R.words(d["story"])
    with pytest.raises(Malformed,match="base"):
        P.apply_model_patch(dict(d,story=d["story"]+" शब्द।"),plan,data,"emotional")
    with pytest.raises(Malformed):
        P.apply_model_patch(d,plan,dict(sentences=[dict(id="READ1",text="शब्द।")]),"emotional")


def test_only_confirmed_base_echo_rollback_can_resume_remaining_attempt():
    d=invalid_length()
    row=dict(genre="emotional",status="held",stage="repair",hold="repair",repair_recovery_attempted=True,
             drafts=[d],reviews=[],refusals=[],repair_history=[dict(outcome="rolled_back")],repair_counts={"local":1},
             fallbacks=[dict(detail="repair base does not match the current draft")])
    assert preview.eligible_protocol_recovery(row,"emotional")
    assert not preview.eligible_protocol_recovery(dict(row,repair_counts={"local":2}),"emotional")
    assert not preview.eligible_protocol_recovery(dict(row,repair_protocol_recovery=True),"emotional")
    assert not preview.eligible_protocol_recovery(dict(row,hold="safety"),"emotional")
    assert not preview.eligible_protocol_recovery(dict(row,fallbacks=[dict(detail="repair did not reduce code defects without regression")]),"emotional")
