"""Isolated configuration and read-only detection contract; no real emulator."""
import unittest
from unittest.mock import patch
from royale.display_profile import REQUIRED_DISPLAY, display_matches
from royale import setup_check as S

class RequiredDisplayContract(unittest.TestCase):
    def test_exact_reference_profile(self):
        self.assertEqual(REQUIRED_DISPLAY, (1080, 1920, 270))
        self.assertTrue(display_matches(1080, 1920, 270))
        for values in ((1920, 1080, 270), (1080, 1920, 240), (720, 1280, 270), (1080, 1920, None)):
            self.assertFalse(display_matches(*values))

    def test_foreground_status_is_not_guessed(self):
        self.assertIsNone(S.game_focused(lambda _: ""))
        self.assertIsNone(S.game_focused(lambda _: "mCurrentFocus=null"))
        self.assertFalse(S.game_focused(lambda _: "mCurrentFocus=Window{1 u0 com.android.launcher/Launcher}"))
        self.assertTrue(S.game_focused(lambda _: "mCurrentFocus=Window{1 u0 com.supercell.clashroyale/GameActivity}"))

    def test_probe_uses_override_and_exact_package(self):
        def answer(cmd, timeout=10, binary=False):
            if binary:
                return b""
            return {
                "wm size": "Physical size: 720x1280\nOverride size: 1080x1920\n",
                "wm density": "Physical density: 240\nOverride density: 270\n",
                "pm list packages": "package:com.supercell.clashroyale\n",
                "dumpsys package com.supercell.clashroyale": "versionName=1.2.3\nversionCode=123\n",
                "pidof com.supercell.clashroyale": "42\n",
                "dumpsys window": "mCurrentFocus=Window{1 u0 com.supercell.clashroyale/GameActivity}",
            }.get(cmd[-1], "")
        with patch.object(S, "_out", side_effect=answer):
            row = S.probe("adb", "fixture")
        self.assertEqual(row["size"], [1080, 1920])
        self.assertEqual(row["dpi"], 270)
        self.assertEqual(row["game_package_status"], "installed")
        self.assertTrue(row["game_open"])
        self.assertTrue(row["game_foreground"])
        self.assertEqual(row["game_version_code"], 123)
