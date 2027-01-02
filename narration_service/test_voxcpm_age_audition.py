import unittest
from narration_service.voxcpm_age_audition import select,PROFILES

class AgeCastingTests(unittest.TestCase):
    def fixture(self):
        return dict(cast={"a":{"name":"Meera","description":"8-year-old Indian girl"},"b":{"name":"Maa","description":"adult mother"}},
                    turns=[{"who":"narrator","text":"परीक्षण"},{"who":"a","text":"परीक्षण के शब्द।"},{"who":"b","text":"यह परीक्षण है।"}])
    def test_exact_words_and_distinct_roles(self):
        source=self.fixture()
        self.assertEqual(select(source),[{"role":"child","text":source["turns"][1]["text"]},{"role":"mother","text":source["turns"][2]["text"]}])
        self.assertNotEqual(PROFILES["child"],PROFILES["mother"])
    def test_unconfirmed_age_holds(self):
        source=self.fixture()
        source["cast"]["a"]["description"]="Adult woman"
        with self.assertRaisesRegex(ValueError,"AGE_CAST_UNCONFIRMED"): select(source)
    def test_nonadjacent_turns_hold(self):
        source=self.fixture()
        source["turns"].insert(2,{"who":"narrator","text":"परीक्षण"})
        with self.assertRaisesRegex(ValueError,"AGE_NO_ADJACENT_DIALOGUE"): select(source)
