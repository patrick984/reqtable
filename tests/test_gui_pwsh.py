from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from reqtable.gui import ScriptStep, powershell_command, script

PWSH = shutil.which("pwsh")

# A value with a double quote takes the --% form, which Linux and macOS do not read the way Windows does, so it is
# covered by the model tests in test_gui.py. The first four are the single-quote characters PowerShell reads besides the ASCII one.
VALUES = [
    "plain",
    "it's $HOME",
    "Bob\u2019s spec.xlsx",
    "\u2018a\u2019 \u201ab\u201b",
    "x\u2019; Write-Output PWNED1; \u2019",
    "x'; Write-Output PWNED2; '",
    "$(Write-Output PWNED3)",
    "a|b %PATH% 50%",
    "C:\\My Docs\\a.csv",
]

# Values that take the --% form. Linux reads that form differently from Windows, so only the absence of anything but
# the one python run is checked.
VERBATIM = [
    'a"b & Write-Output PWNED1',
    'a"b; Write-Output PWNED2',
    '"$(Write-Output PWNED3)"',
    'a"b > pwned.txt',
    'a"b # c',
    "\u201cx\u201d \u201ey\u201d",
    "\u201c&\u201d&Write-Output PWNED4",
]


@unittest.skipUnless(PWSH, "pwsh is not installed")
class RealPowerShellTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        fake = self.root / "bin" / "python"
        fake.parent.mkdir()
        fake.write_text(
            f"#!{sys.executable}\n"
            "import json, sys\n"
            "print('ARGV', json.dumps(sys.argv[2:], ensure_ascii=False))\n",
            encoding="utf-8",
        )
        fake.chmod(0o755)
        self.env = {
            **os.environ,
            "PATH": f"{fake.parent}{os.pathsep}{os.environ['PATH']}",
        }

    def run_script(self, text: str) -> list[str]:
        path = self.root / "run.ps1"
        path.write_text(text, encoding="utf-8-sig")
        done = subprocess.run(
            [str(PWSH), "-NoProfile", "-File", str(path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=self.env,
            check=False,
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stderr, "")
        return done.stdout.splitlines()

    def assert_received(self, value: str, text: str) -> None:
        lines = self.run_script(text)
        self.assertEqual(
            lines,
            ["ARGV " + json.dumps(["a.csv", "--title", value], ensure_ascii=False)],
        )

    def test_a_generated_script_passes_every_value_unchanged_and_runs_nothing_else(
        self,
    ) -> None:
        for value in VALUES:
            with self.subTest(value=value):
                steps = [ScriptStep("t", ["a.csv", "--title", value])]
                self.assert_received(value, script(steps, "powershell", self.root))

    def test_a_generated_command_passes_every_value_unchanged_and_runs_nothing_else(
        self,
    ) -> None:
        for value in VALUES:
            with self.subTest(value=value):
                self.assert_received(
                    value, powershell_command(["a.csv", "--title", value])
                )

    def test_a_verbatim_command_runs_python_once_and_nothing_else(self) -> None:
        for value in VERBATIM:
            with self.subTest(value=value):
                text = powershell_command(
                    ["a.csv", "--title", value, "--reviewer-initials", 'x"y']
                )
                self.assertIn("--%", text)
                lines = self.run_script(text)
                self.assertEqual(len(lines), 1, lines)
                self.assertTrue(lines[0].startswith("ARGV "), lines)
                self.assertNotIn("PWNED", lines[0].split('"--title"')[0])
                self.assertFalse((self.root / "pwned.txt").exists())


if __name__ == "__main__":
    unittest.main()
