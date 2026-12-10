from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WRAPPER = ROOT / "examples" / "reqtable-git-diff"


@unittest.skipUnless(shutil.which("sh"), "The difftool wrapper is a POSIX shell script")
class GitDifftoolWrapperTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        app = self.root / "app"
        app.mkdir()
        (app / "__main__.py").write_text(
            f"import sys\nsys.path.insert(0, {str(ROOT)!r})\n"
            "from reqtable.cli import main\nraise SystemExit(main())\n",
            encoding="utf-8",
        )
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        for name in ("open", "xdg-open"):
            opener = bin_dir / name
            opener.write_text(
                f'#!/bin/sh\nprintf %s "$1" > {self.root / "opened"}\n',
                encoding="utf-8",
            )
            opener.chmod(0o755)
        self.env = {
            **os.environ,
            "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
            "REQTABLE_PYZ": str(app),
            "TMPDIR": str(self.root),
        }
        self.env.pop("REQTABLE_ID_COLUMN", None)
        self.env.pop("REQTABLE_CONFIG", None)

    def csvs(self, id_column: str) -> tuple[Path, Path]:
        old = self.root / "old.csv"
        new = self.root / "new.csv"
        old.write_text(f"{id_column},Text\nR1,Old\n", encoding="utf-8")
        new.write_text(f"{id_column},Text\nR1,New\n", encoding="utf-8")
        return old, new

    def run_wrapper(self, old: Path, new: Path, **env: str) -> str:
        result = subprocess.run(
            ["sh", str(WRAPPER), str(old), str(new)],
            env={**self.env, **env},
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        report = Path((self.root / "opened").read_text(encoding="utf-8"))
        match = re.search(
            r'<script id="reqtable-data" type="application/json">(.*?)</script>',
            report.read_text(encoding="utf-8"),
            re.S,
        )
        return json.loads(match.group(1))["meta"]["idColumn"]

    def test_configured_id_column_is_not_overridden(self) -> None:
        config = self.root / "config.json"
        config.write_text(json.dumps({"id_column": "Key"}), encoding="utf-8")
        id_column = self.run_wrapper(*self.csvs("Key"), REQTABLE_CONFIG=str(config))
        self.assertEqual(id_column, "Key")

    def test_id_column_defaults_to_id_without_a_config(self) -> None:
        id_column = self.run_wrapper(*self.csvs("ID"))
        self.assertEqual(id_column, "ID")

    def test_config_without_an_id_column_falls_back_to_id(self) -> None:
        config = self.root / "config.json"
        config.write_text(json.dumps({"title": "Changes"}), encoding="utf-8")
        id_column = self.run_wrapper(*self.csvs("ID"), REQTABLE_CONFIG=str(config))
        self.assertEqual(id_column, "ID")

    def test_id_column_variable_wins_over_the_config(self) -> None:
        config = self.root / "config.json"
        config.write_text(json.dumps({"id_column": "Key"}), encoding="utf-8")
        id_column = self.run_wrapper(
            *self.csvs("Ref"), REQTABLE_CONFIG=str(config), REQTABLE_ID_COLUMN="Ref"
        )
        self.assertEqual(id_column, "Ref")


if __name__ == "__main__":
    unittest.main()
