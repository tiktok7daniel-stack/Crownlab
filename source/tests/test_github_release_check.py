import unittest
from unittest.mock import patch
from royale.github_release_check import select_release, status, version_tuple, list_releases

def release(n, **kwargs):
    r = {"tag_name": f"v8.0.0-dev.{n}", "draft": False, "prerelease": True,
         "assets": [{"name": "Crownlab-Setup.exe", "state": "uploaded", "size": 556000000, "digest": "sha256:" + "a"*64}]}
    r.update(kwargs)
    return r

class ReleaseCheck(unittest.TestCase):
    def test_numeric_version_order(self):
        self.assertEqual(select_release([release(3), release(10), release(9)], "v8.0.0-dev.2")["release"], "v8.0.0-dev.10")
        self.assertGreater(version_tuple("v8.2.2.11"), version_tuple("v8.2.2.9"))
        self.assertGreater(version_tuple("v8.2.2.1"), version_tuple("v8.2.2"))
    def test_ignore_draft_and_other_channel(self):
        self.assertIsNone(select_release([release(1), release(3, draft=True), release(4, prerelease=False), release(5, tag_name="ui-preview-5")], "v8.0.0-dev.2"))
    def test_reject_ambiguous(self):
        with self.assertRaises(ValueError):
            select_release([release(3), release(3)], "v8.0.0-dev.2")
    def test_bad_newest_not_silently_skipped(self):
        with self.assertRaises(ValueError):
            select_release([release(3), release(4, assets=[])], "v8.0.0-dev.2")
    def test_missing_digest_rejected(self):
        r=release(3)
        r["assets"][0].pop("digest")
        with self.assertRaises(ValueError):
            select_release([r], "v8.0.0-dev.2")
    def test_no_automatic_apply(self):
        r=status({"preview_release":"v8.0.0-dev.2"},lambda:[release(3)])
        self.assertTrue(r["remote_available"])
        self.assertFalse(r["available"])
        self.assertFalse(r["auto_apply"])
    def test_unknown_identity_no_fetch(self):
        r=status({"version":"8.0.0-dev"},lambda:self.fail("unexpected fetch"))
        self.assertEqual(r["check_state"],"identity_unknown")
    def test_missing_cli(self):
        with patch("royale.github_release_check.gh_path",return_value=None):
            with self.assertRaises(RuntimeError):
                list_releases()
    def test_network_failure(self):
        def fail():
            raise OSError("network")
        r=status({"preview_release":"v8.0.0-dev.2"},fail)
        self.assertEqual(r["check_state"],"unavailable")
    def test_current(self):
        self.assertEqual(status({"preview_release":"v8.0.0-dev.2"},lambda:[release(2)])["check_state"],"current")

if __name__=="__main__":
    unittest.main()
