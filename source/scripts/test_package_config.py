import tempfile
import unittest
from pathlib import Path

from package_config import write_distribution_config


class DistributionConfigTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.app = Path(self.tmp.name)
        self.src = self.app / "src"
        self.src.mkdir()
        self.template = self.src / "configs.template.py"
        self.target = self.src / "configs.py"

    def test_clean_template_disables_emulator_autostart(self):
        self.template.write_text('TOKEN = ""\nAUTO_START_EMULATOR = True # default\n', encoding="utf-8")
        write_distribution_config(self.app)
        self.assertEqual(self.target.read_text(encoding="utf-8"), 'TOKEN = ""\nAUTO_START_EMULATOR = False\n')
        self.assertIn("True", self.template.read_text(encoding="utf-8"))

    def test_existing_config_is_never_overwritten(self):
        self.target.write_text("LOCAL = 1\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            write_distribution_config(self.app)
        self.assertEqual(self.target.read_text(encoding="utf-8"), "LOCAL = 1\n")

    def test_missing_or_duplicate_setting_is_rejected(self):
        for content in ('TOKEN = ""\n', 'AUTO_START_EMULATOR = True\nAUTO_START_EMULATOR = True\n'):
            with self.subTest(content=content):
                self.template.write_text(content, encoding="utf-8")
                with self.assertRaises(ValueError):
                    write_distribution_config(self.app)
                self.assertFalse(self.target.exists())

    def test_invalid_python_is_rejected(self):
        self.template.write_text("AUTO_START_EMULATOR = True\nbad = (\n", encoding="utf-8")
        with self.assertRaises(SyntaxError):
            write_distribution_config(self.app)
        self.assertFalse(self.target.exists())

    def test_missing_template_is_rejected(self):
        with self.assertRaises(FileNotFoundError):
            write_distribution_config(self.app)
        self.assertFalse(self.target.exists())


if __name__ == "__main__":
    unittest.main()
