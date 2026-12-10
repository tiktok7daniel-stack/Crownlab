"""Isolated device status and read-only detection contracts; no game attachment."""
import unittest
from unittest.mock import patch
from royale import mumu_setup_service as M
from royale import setup_check as S

class SetupStatusContract(unittest.TestCase):
    def test_manager_flags(self):
        for value in (False, 0, "0", "false", "FALSE"):
            self.assertIs(M.manager_flag(value), False)
        for value in (True, 1, "1", "true"):
            self.assertIs(M.manager_flag(value), True)
        for value in (None, "", 2, "unknown"):
            self.assertIsNone(M.manager_flag(value))

    def test_instance_inventory_does_not_claim_unchecked_game_or_root(self):
        class Runtime:
            def instances(self):
                return [{"index":"8","name":"Second","is_process_started":"false"},
                        {"index":"2","name":"First","is_process_started":True,"is_android_started":True}]
        rows=M.list_rows(Runtime())
        self.assertEqual([r["index"] for r in rows], ["2","8"])
        self.assertFalse(rows[1]["running"])
        self.assertIsNone(rows[0]["root_shell"])
        self.assertEqual(rows[0]["game_package_status"],"unknown")

    def test_identity_change_stops_metadata_probe(self):
        checks=[]
        def guard():
            checks.append(True)
            if len(checks)>1:
                raise RuntimeError("Device changed")
        with patch.object(S,"_out",return_value="12") as out:
            with self.assertRaisesRegex(RuntimeError,"Device changed"):
                S.probe("adb","fixture",verify_device=guard)
            self.assertEqual(out.call_count,1)
