"""Run separately with unittest discovery in tests/integration on Windows."""
import sys
import tempfile
import unittest
from pathlib import Path

from install import manage


@unittest.skipUnless(sys.platform == "win32", "Requires Windows Script Host")
class WindowsShortcut(unittest.TestCase):
    def test_real_startup_shortcut(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            link = root / "Startup" / "Cache Sentinel.lnk"
            options = dict(app=root / "test app", startup=link)
            manage(**options, autostart="on")
            # shortcut() also reopens the link through WScript.Shell and checks all fields.
            data = link.read_bytes()
            self.assertEqual(data[:20], bytes.fromhex("4c000000 01140200 00000000 c0000000 00000046"))
            self.assertIn("sentinel.pyz".encode("utf-16-le"), data)
            self.assertIn("watch --mode advisor".encode("utf-16-le"), data)
            manage(**options, autostart="status")
            manage(**options, uninstall=True)
            self.assertFalse(link.exists())
