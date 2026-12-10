import copy
import unittest
from release_metadata import REPO, SETUP, MANIFEST, select_release, validate_manifest, version_tuple


def release(v="8.0.2"):
    return {"tag_name": "crownlab-preview-v" + v, "draft": False, "prerelease": True,
            "assets": [{"id": 123, "name": SETUP, "size": 500, "state": "uploaded", "url": "https://bad.invalid"},
                       {"id": 456, "name": MANIFEST, "size": 150, "state": "uploaded"}]}


def manifest():
    return {"schema": 1, "repository": REPO, "channel": "preview", "version": "8.0.2",
            "file": SETUP, "size": 500, "commit": "a" * 40, "sha256": "b" * 64}


class ReleaseMetadataTest(unittest.TestCase):
    def test_numeric_version_order(self):
        self.assertEqual(select_release([release("8.0.2"), release("8.0.10")], "8.0.1").version, "8.0.10")

    def test_reject_legacy_or_malformed_installed_version(self):
        for v in ("8.0.0-dev", "8.00.0", "8.0", "v8.0.0", None):
            with self.subTest(v=v), self.assertRaises(ValueError):
                version_tuple(v)

    def test_no_downgrade_or_reinstall(self):
        self.assertIsNone(select_release([release("8.0.2"), release("8.0.1")], "8.0.2"))

    def test_ignore_drafts_stable_and_other_tags(self):
        a, b, c = release("9.0.0"), release("10.0.0"), release("11.0.0")
        a["draft"], b["prerelease"], c["tag_name"] = True, False, "other-v11.0.0"
        self.assertEqual(select_release([a, b, c, release()], "8.0.1").version, "8.0.2")

    def test_ambiguous_release_rejected(self):
        with self.assertRaises(ValueError):
            select_release([release(), release()], "8.0.1")

    def test_newest_incomplete_release_fails_closed(self):
        newest = release("8.0.3")
        newest["assets"].pop()
        with self.assertRaises(ValueError):
            select_release([release(), newest], "8.0.1")

    def test_duplicate_or_invalid_asset_rejected(self):
        for key, value in (("id", True), ("size", 0), ("size", 9 * 1024**3), ("state", "new")):
            item = release()
            item["assets"][0][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                select_release([item], "8.0.1")
        item = release()
        item["assets"].append(copy.deepcopy(item["assets"][0]))
        with self.assertRaises(ValueError):
            select_release([item], "8.0.1")

    def test_construct_fixed_repository_asset_url(self):
        candidate = select_release([release()], "8.0.1")
        self.assertEqual(candidate.setup.api_url, f"https://api.github.com/repos/{REPO}/releases/assets/123")

    def test_valid_manifest(self):
        self.assertEqual(validate_manifest(select_release([release()], "8.0.1"), manifest()), "b" * 64)

    def test_manifest_mismatch_rejected(self):
        candidate = select_release([release()], "8.0.1")
        for key, value in (("schema", True), ("repository", "other/repo"), ("channel", "stable"), ("version", "9.0.0"),
                           ("file", "other.exe"), ("size", 501), ("commit", "x" * 40), ("sha256", "bad")):
            data = manifest()
            data[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_manifest(candidate, data)


if __name__ == "__main__":
    unittest.main()
