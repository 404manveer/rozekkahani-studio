import unittest
from pathlib import Path
from narration_service.morning_review import image_status, video_status

class ReviewTests(unittest.TestCase):
    def test_unknown_not_pass_or_failure(self):
        self.assertEqual(image_status({"results":[{"shot":1,"status":"UNVERIFIED"}]},1),"UNVERIFIED")
        self.assertEqual(image_status({"results":[{"shot":1,"status":"FAIL"}]},1),"FAIL")
        with self.assertRaises(ValueError): image_status({"results":[]},1)
    def test_private_video_review(self):
        report={"results":[{"critical":True,"status":"UNVERIFIED"}]}
        visual={"status":"PASS","shots":[{"shot":1,"status":"PASS"}]}
        self.assertEqual(video_status(report,visual,1),"UNVERIFIED")
        report["results"][0]["status"]="FAIL"
        self.assertEqual(video_status(report,visual,1),"FAIL")
        visual["shots"]=[]
        with self.assertRaises(ValueError): video_status(report,visual,1)
    def test_voice_and_renderer_python_versions_are_separate(self):
        workflow=(Path(__file__).resolve().parents[1]/".github/workflows/private-morning-dialogue.yml").read_text()
        self.assertLess(workflow.index("python-version: '3.11'"),workflow.index("id: synthesis"))
        self.assertLess(workflow.index("id: synthesis"),workflow.index("python-version: '3.13'"))
        self.assertLess(workflow.index("python-version: '3.13'"),workflow.index("id: engine_install"))
if __name__=="__main__":unittest.main()
