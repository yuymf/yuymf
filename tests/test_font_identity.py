#!/usr/bin/env python3
"""Identity tests for the cover sans fonts (stdlib unittest, existing PIL only)."""
from __future__ import annotations

import hashlib
import importlib.util
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "scripts" / "generate_cover.py"


def load_gen():
    spec = importlib.util.spec_from_file_location("generate_cover", GEN)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FontIdentityTest(unittest.TestCase):
    def setUp(self):
        self.gen = load_gen()
        self.tmp = Path(tempfile.mkdtemp(prefix="cover-font-id-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def _wrong_dir(self):
        # Four same-named files that are valid TTFs but not the original sans fonts.
        src = ROOT / "assets" / "fonts" / "EBGaramond-Bold.ttf"
        d = self.tmp / "wrong"
        d.mkdir()
        for name in self.gen.SANS_FONT_NAMES:
            shutil.copy2(src, d / name)
        return d

    def test_wrong_same_named_fonts_are_rejected(self):
        with self.assertRaises(SystemExit) as ctx:
            self.gen.resolve_sans_dir(self._wrong_dir())
        self.assertIn("identity", str(ctx.exception).lower())

    def test_cli_rejects_wrong_fonts_without_touching_cover(self):
        copy = self.tmp / "repo"
        shutil.copytree(ROOT / "assets", copy / "assets")
        shutil.copytree(ROOT / "scripts", copy / "scripts")
        cover = copy / "assets" / "cover.png"
        before = hashlib.sha256(cover.read_bytes()).hexdigest()
        r = subprocess.run(
            [sys.executable, "-B", str(copy / "scripts" / "generate_cover.py"),
             "--font-dir", str(self._wrong_dir())],
            capture_output=True, text=True,
        )
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("identity", (r.stdout + r.stderr).lower())
        self.assertEqual(hashlib.sha256(cover.read_bytes()).hexdigest(), before)

    def test_missing_fonts_still_reported_explicitly(self):
        empty = self.tmp / "empty"
        empty.mkdir()
        with self.assertRaises(SystemExit) as ctx:
            self.gen.resolve_sans_dir(empty)
        msg = str(ctx.exception)
        for name in self.gen.SANS_FONT_NAMES:
            self.assertIn(name, msg)


if __name__ == "__main__":
    unittest.main()
