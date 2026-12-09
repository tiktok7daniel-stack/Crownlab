import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from apply_english import translate


class LocalizationTests(unittest.TestCase):
    def test_preserves_other_lines(self):
        self.assertEqual(translate('x = "旧"\ny = 42\n', [
            {"line": 1, "before": 'x = "旧"', "after": 'x = "English"'}
        ]), 'x = "English"\ny = 42\n')

    def test_rejects_source_mismatch(self):
        with self.assertRaises(ValueError):
            translate("x = 1", [{"line": 1, "before": "x = 2", "after": "x = 3"}])

    def test_rejects_invalid_syntax(self):
        with self.assertRaises(SyntaxError):
            translate("x = 1", [{"line": 1, "before": "x = 1", "after": "x ="}])

    def test_rejects_untranslated_source(self):
        with self.assertRaises(ValueError):
            translate('x = "旧"', [])

    def test_rejects_duplicate_patch_lines(self):
        with self.assertRaises(ValueError):
            translate("x = 1", [
                {"line": 1, "before": "x = 1", "after": "x = 2"},
                {"line": 1, "before": "x = 2", "after": "x = 3"},
            ])


if __name__ == "__main__":
    unittest.main()
