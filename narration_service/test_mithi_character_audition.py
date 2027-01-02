import unittest
from unittest.mock import patch
from narration_service.mithi_character_audition import verify_sandbox

class SandboxTests(unittest.TestCase):
    def test_privileges_are_required_to_be_dropped(self):
        safe="\n".join([f"{k}:\t0000000000000000" for k in ("CapInh","CapPrm","CapEff","CapBnd","CapAmb")]+["NoNewPrivs:\t1"])
        with patch("os.getresuid",return_value=(1001,)*3),patch("os.getresgid",return_value=(1001,)*3),patch("os.getgroups",return_value=[]):
            verify_sandbox(1001,1001,safe)
            with self.assertRaisesRegex(ValueError,"CAPABILITIES_REMAIN"):
                verify_sandbox(1001,1001,safe.replace("CapEff:\t0000000000000000","CapEff:\t0000000000000080"))
            with self.assertRaisesRegex(ValueError,"NO_NEW_PRIVS_MISSING"):
                verify_sandbox(1001,1001,safe.replace("NoNewPrivs:\t1","NoNewPrivs:\t0"))
            with self.assertRaisesRegex(ValueError,"UID_GID_MISMATCH"):
                verify_sandbox(1002,1001,safe)
            with self.assertRaisesRegex(ValueError,"EXPECTED_UNPRIVILEGED_ID"):
                verify_sandbox(0,1001,safe)
    def test_supplementary_groups_fail(self):
        with patch("os.getresuid",return_value=(1001,)*3),patch("os.getresgid",return_value=(1001,)*3),patch("os.getgroups",return_value=[27]):
            with self.assertRaisesRegex(ValueError,"SUPPLEMENTARY_GROUPS"):
                verify_sandbox(1001,1001,"")
