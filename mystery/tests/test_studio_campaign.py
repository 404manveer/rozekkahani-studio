"""Structural tests only, no sample stories."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from mystery import studio_campaign as C,studio_preview as P
from mystery.studio_store import connect
from mystery.story_studio import Hold
from research_engine.store import Research

class CampaignTests(unittest.TestCase):
    def test_seasonal_campaign_scoped_and_metadata_idempotent(self):
        db=connect(":memory:")
        rs=Research(db.db,lambda:1798761600)
        C.record_research(rs)
        C.record_research(rs)
        notes=rs.notes("rule_idea",genre="motivation")
        self.assertEqual(len(notes),len(C.RESEARCH))
        self.assertTrue(all(n["origin"]=="ai" for n in notes))
        self.assertFalse(rs.refs("approved"))
        self.assertEqual(C.brief({}),"")
        self.assertIn("NEW YEAR SPECIAL",C.brief({"campaign":C.NEW_YEAR}))
        with self.assertRaises(Hold):
            C.check(C.NEW_YEAR,"horror")
        with self.assertRaises(Hold):
            P.prepare(db,"motivation",reuse_ready=True,campaign=C.NEW_YEAR)

    def test_campaign_reuses_only_its_own_ready_record(self):
        db=Mock()
        db.lease.return_value=True
        row={"id":"mot-test","genre":"motivation","campaign":C.NEW_YEAR,
             "status":"ready","parts":[{}]}
        db.find.side_effect=lambda *states: [row,{"id":"mot-other","genre":"motivation","status":"ready"}] if "ready" in states else []
        with tempfile.TemporaryDirectory() as d,patch.object(P,"ready_script") as ready:
            out=Path(d)/"selection"
            self.assertTrue(P.prepare(db,"motivation",out,campaign=C.NEW_YEAR))
            self.assertEqual(out.read_text(),"mot-test\nmorning\n")
            ready.assert_called_once_with(db,"mot-test",1,"morning")

    def test_campaign_rejects_multi_episode_ready(self):
        db=Mock()
        db.lease.return_value=True
        db.find.side_effect=lambda *states: [{"genre":"motivation","campaign":C.NEW_YEAR,"status":"ready","parts":[{},{}]}] if "ready" in states else []
        with self.assertRaises(Hold):
            P.prepare(db,"motivation",campaign=C.NEW_YEAR)
        db.unlease.assert_called_once()

    def test_owner_replan_cannot_select_another_or_absent_draft(self):
        db=Mock()
        db.lease.return_value=True
        db.find.side_effect=lambda *states: [{"id":"mot-other","genre":"motivation","campaign":C.NEW_YEAR,"status":"ready","parts":[{}]}] if "ready" in states else []
        with patch.object(P,"ready_script") as ready:
            with self.assertRaises(Hold):
                P.prepare(db,"motivation",campaign=C.NEW_YEAR,owner_replan="mot-test")
            ready.assert_not_called()
        db.unlease.assert_called_once()

    def test_owner_replan_does_not_reopen_other_rejections(self):
        db=Mock()
        db.lease.return_value=True
        row={"id":"mot-test","genre":"motivation","campaign":C.NEW_YEAR,
             "status":"rejected","stage":"review","reason":"revision limit reached: safety"}
        db.find.side_effect=lambda *states: [row] if "rejected" in states else []
        with patch.object(P,"tell"),patch.object(P.studio_flow,"Studio") as studio:
            self.assertFalse(P.prepare(db,"motivation",campaign=C.NEW_YEAR,owner_replan="mot-test"))
            studio.assert_not_called()

    def test_missing_proof_diagnosis_instead_of_generic_rewrite(self):
        from mystery import studio_episodes as E
        # Structural glyph fixture, not a story.
        text=" ".join(["क"]*125)
        rows=[{"text":text,"words":125,"n":1,"reveal":"x","contrast":"x","urgency":"x","proof":"","notes":["the proof is not in the text"],"open_after":[]}]
        with patch.object(E,"scenes",return_value=(rows,{})),patch.object(E,"central",return_value=("","")),patch.object(E,"options",return_value={}):
            plan,reason=E.plan("fixture","motivation",text,{},single=True)
        self.assertIsNone(plan)
        self.assertIn("no proof",reason)
        self.assertIn("scene(s) 1",reason)
        self.assertIn("125 words",reason)

    def test_final_replan_requires_explicit_id(self):
        with self.assertRaises(Hold):
            P.prepare(Mock(),"motivation",campaign=C.NEW_YEAR,final_replan=True)

    def test_rebalance_without_removing_words(self):
        from mystery import studio_episodes as E
        # Structural glyph fixture: 173 tokens with punctuation every 10.
        text=" ".join("क।" if i%10==9 else "क" for i in range(173))
        spans=E.spoken_lines(text)
        self.assertLessEqual(len(spans),16)
        self.assertTrue(all(len(x.split())<=12 for x in spans))
        self.assertEqual(" ".join(spans),text)
        self.assertTrue(E.morning_fits(text))

    def test_clip_recovery_only_for_preflight_without_ai(self):
        s={"final_replan_attempted":True,"reason":"Unchanged approved story exceeds estimated single-reel duration/clip limits; no additional AI call made."}
        self.assertTrue(P.eligible_clip_recovery(s))
        self.assertFalse(P.eligible_clip_recovery(dict(s,clip_recovery_attempted=True)))
        self.assertFalse(P.eligible_clip_recovery(dict(s,reason="Other rejection")))

    def test_summary_handles_saved_planner_attempt(self):
        from mystery import studio_report as report
        s={"genre":"motivation","title":"","drafts":[],"reviews":[],"issues":[],"revision":0,"status":"working","stage":"shots","id":"fixture","split_attempts":[{"errors":[]}],"plan":{"episode_count":1,"episodes":[{"estimated_duration_seconds":87}]}}
        self.assertIn("Episode planning: passed",report.summary(s))
        self.assertIn("Episodes: 1",report.summary(s))

if __name__=="__main__":
    unittest.main()
