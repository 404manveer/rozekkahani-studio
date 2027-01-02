import unittest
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
if __name__=="__main__":unittest.main()
