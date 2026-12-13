"""Checks on the app files themselves: things that break users if they drift."""

import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "hobby-progress-challenge.html").read_text(encoding="utf-8")


class AppFileTests(unittest.TestCase):
    def test_launcher_keeps_crlf_line_endings(self):
        # .gitattributes forces CRLF on checkout; a LF-only .cmd can misbehave on Windows.
        data = (ROOT / "Start Tracker.cmd").read_bytes()
        self.assertIn(b"\r\n", data)
        self.assertNotRegex(data, rb"(?<!\r)\n")

    def test_data_version_in_readme_matches_the_app(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        in_readme = re.search(r'"version":\s*(\d+),\s*\n\s*"settings"', readme)
        in_app = re.search(r"return \{ version: (\d+), settings:", HTML)
        self.assertTrue(in_readme and in_app, "could not find the data version in README or app")
        self.assertEqual(in_readme.group(1), in_app.group(1))

    def test_page_has_a_single_inline_script(self):
        self.assertEqual(len(re.findall(r"<script\b", HTML)), 1)
        self.assertEqual(len(re.findall(r"</script>", HTML)), 1)

    @unittest.skipUnless(shutil.which("node"), "Node.js not installed")
    def test_inline_script_parses(self):
        script = re.search(r"<script>(.*)</script>", HTML, re.S).group(1)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "app.js"
            path.write_text(script, encoding="utf-8")
            result = subprocess.run(["node", "--check", str(path)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
