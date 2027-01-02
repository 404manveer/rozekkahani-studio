import unittest
from unittest.mock import patch
from narration_service.mithi_character_audition import verify_sandbox,verify_temp_mounts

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

    def test_phonemizer_exec_only_on_dedicated_mount(self):
        mounts="1 0 0:1 / /tmp rw,nosuid,nodev,noexec - tmpfs tmpfs rw\n2 0 0:2 / /phonemizer-tmp rw,nosuid,nodev - tmpfs tmpfs rw"
        verify_temp_mounts(mounts,"/phonemizer-tmp")
        with self.assertRaisesRegex(ValueError,"TEMP_MOUNT_POLICY"):
            verify_temp_mounts(mounts.replace("nodev - tmpfs","nodev,noexec - tmpfs"),"/phonemizer-tmp")
        with self.assertRaisesRegex(ValueError,"TEMP_MOUNT_POLICY"):
            verify_temp_mounts(mounts.replace("/tmp rw,nosuid,nodev,noexec","/tmp rw,nosuid,nodev"),"/phonemizer-tmp")
        with self.assertRaisesRegex(ValueError,"TEMP_PATH_MISMATCH"):
            verify_temp_mounts(mounts,"/tmp")
