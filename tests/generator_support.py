from __future__ import annotations

import contextlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path
from typing import Any

from reqtable.cli import main

DATA_BLOCK = re.compile(
    r'<script\s+id="reqtable-data"\s+type="application/json">(.*?)</script>',
    re.DOTALL,
)


class Result:
    def __init__(self, code: int, stdout: str, stderr: str) -> None:
        self.code = code
        self.stdout = stdout
        self.stderr = stderr


class CliCase(unittest.TestCase):
    def setUp(self) -> None:
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.root = Path(self._directory.name)

    def write(self, name: str, content: str | bytes) -> Path:
        path = self.root / name
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding="utf-8")
        return path

    def config(self, **values: Any) -> Path:
        return self.write("config.json", json.dumps(values))

    def run_cli(self, *argv: object) -> Result:
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main([str(item) for item in argv])
        return Result(code, stdout.getvalue(), stderr.getvalue())

    def generate(self, *argv: object, name: str = "out.html") -> Result:
        output = self.root / name
        return self.run_cli(*argv, "-o", output)

    def data(self, name: str = "out.html") -> dict[str, Any]:
        return report_data((self.root / name).read_text(encoding="utf-8"))


def report_data(html: str) -> dict[str, Any]:
    match = DATA_BLOCK.search(html)
    assert match, "no embedded report data"
    return json.loads(match.group(1))


class DiffCase(CliCase):
    """Builds comparison payloads in process, with the row model the report starts from."""

    def tables(self, old: str, new: str, **config: Any) -> dict[str, Any]:
        from reqtable.core import build_report_data, load_config, read_csv_table

        configuration = load_config(
            str(self.config(**config)) if config else None, {"id_column": "ID"}
        )
        old_table = read_csv_table(str(self.write("old.csv", old)), configuration)
        new_table = read_csv_table(str(self.write("new.csv", new)), configuration)
        return build_report_data(new_table, configuration, "out.html", old_table)

    @staticmethod
    def statuses(data: dict[str, Any]) -> dict[str, str]:
        return {row["id"]: row["status"] for row in data["rows"]}

    @staticmethod
    def order(data: dict[str, Any]) -> list[str]:
        return [row["id"] for row in data["rows"]]

    @staticmethod
    def cell(data: dict[str, Any], rid: str, column: str) -> dict[str, Any]:
        row = next(row for row in data["rows"] if row["id"] == rid)
        return row["cells"][column]
