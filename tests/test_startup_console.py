# Identity Theft - GNU GPL v3; see LICENSE and NOTICE.
"""The Windows executable's startup console never shows machine-specific paths."""
import io
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = (ROOT / "scripts" / "build_windows.bat").read_text("utf-8")
sys.path.insert(0, str(ROOT / "engine"))
import startup_console  # noqa: E402


class Terminal(io.StringIO):
    def isatty(self):
        return True


class StartupConsoleTests(unittest.TestCase):
    def test_splash_has_branding_and_generic_startup_statuses(self):
        output = Terminal()
        screen = startup_console.StartupConsole(output)

        self.assertTrue(screen.start(ROOT, enabled=True))
        text = output.getvalue()
        for expected in ("IDENTITY", "THEFT", "new face, who dis?", "GTA VI story saves",
                         "Editor engine", "Xbox keys", "Desktop window", "Keep this window open"):
            self.assertIn(expected, text)
        self.assertRegex(text, r"v\d+\.\d+\.\d+")
        self.assertNotIn("127.0.0.1", text)
        self.assertNotIn(str(Path.home()), text)

    def test_status_updates_replace_the_known_row_and_validate_input(self):
        output = Terminal()
        screen = startup_console.StartupConsole(output)
        screen.start(ROOT, enabled=True)

        screen.status("service", "READY", "Editor engine is ready")
        screen.status("keys", "OPTIONAL", "Not configured; Xbox imports stay optional")

        text = output.getvalue()
        self.assertIn("READY    │ Editor engine", text)
        self.assertIn("Editor engine is ready", text)
        self.assertIn("OPTIONAL │ Xbox keys", text)
        with self.assertRaises(KeyError):
            screen.status("path", "READY", "not shown")
        with self.assertRaises(ValueError):
            screen.status("window", "UNKNOWN", "not shown")

    def test_non_interactive_output_does_not_get_a_splash(self):
        output = io.StringIO()
        screen = startup_console.StartupConsole(output)

        self.assertFalse(screen.start(ROOT, enabled=True))
        screen.status("service", "READY", "Save service is ready")
        self.assertEqual(output.getvalue(), "")

    def test_windows_builds_keep_the_console_window(self):
        self.assertNotIn("--noconsole", BUILD)
        self.assertIn('"%ROOT%\\engine\\desktop.py"', BUILD)
        self.assertIn("--onedir", BUILD)
        self.assertIn("--onefile", BUILD)


if __name__ == "__main__":
    unittest.main()
