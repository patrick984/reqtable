"""REQ-095 and REQ-198: the report never claims to overwrite its own file,
and the browser CSV writer round-trips values (characterisation tests)."""

from __future__ import annotations

import csv
import io
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from reqtable.cli import main as reqtable
from reqtable.drafts import DRAFTS_JS


def generate(directory: Path, *flags: str) -> str:
    source = directory / "in.csv"
    source.write_text("ID,Text\nR1,The system shall run.\n", encoding="utf-8")
    out = directory / "out.html"
    code = reqtable([str(source), "--id-column", "ID", "-o", str(out), *flags])
    assert code == 0
    return out.read_text(encoding="utf-8")


class SaveCopyWordingTests(unittest.TestCase):
    def test_reports_never_claim_to_overwrite_or_save_over_the_open_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            for flags in ([], ["--document-mode", "develop"]):
                html = generate(Path(tmp), *flags)
                self.assertNotRegex(html, r"(?i)overwrit|saved over", flags)

    def test_save_copy_status_reports_an_initiated_download(self):
        with tempfile.TemporaryDirectory() as tmp:
            html = generate(Path(tmp), "--document-mode", "develop")
        self.assertIn("`Report download initiated at ${", html)
        self.assertIn('"Review copy download initiated"', html)
        self.assertIn('"CSV download initiated"', html)
        self.assertNotRegex(html, r"(?i)report saved|file saved|saved to disk")


@unittest.skipUnless(
    shutil.which("node"), "Node is needed to exercise the report's JavaScript"
)
class CsvTextRoundTripTests(unittest.TestCase):
    def serialize(self, headers, rows, delimiter):
        script = (
            DRAFTS_JS.split("const draftStore=")[0]
            + "process.stdout.write(csvText(JSON.parse(process.argv[1]),"
            "JSON.parse(process.argv[2]),process.argv[3]));"
        )
        result = subprocess.run(
            ["node", "-e", script, json.dumps(headers), json.dumps(rows), delimiter],
            capture_output=True,
            check=True,
        )
        return result.stdout

    def parse(self, raw: bytes, delimiter: str):
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        text = raw.decode("utf-8-sig")
        return list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter))

    def test_unicode_quotes_breaks_and_column_order_parse_back(self):
        headers = ["ID", "Zeta", "Alpha", "Näme ✓"]
        rows = [
            {
                "ID": "R1",
                "Zeta": 'say "hi", then go',
                "Alpha": "line one\nline two\r\nline three",
                "Näme ✓": "Grüße 日本語 🚀",
            },
            {"ID": "R2", "Zeta": "", "Alpha": "a\rb", "Näme ✓": "plain"},
        ]
        raw = self.serialize(headers, rows, ",")
        self.assertTrue(re.search(rb"\r\n$", raw))
        parsed = self.parse(raw, ",")
        self.assertEqual(parsed[0], headers)
        for record, row in zip(parsed[1:], rows):
            self.assertEqual(record, [row[name] for name in headers])

    def test_configured_semicolon_delimiter_is_honoured_and_quoted(self):
        headers = ["ID", "Text"]
        rows = [{"ID": "R1", "Text": "a;b, c"}, {"ID": "R2", "Text": "x"}]
        raw = self.serialize(headers, rows, ";")
        self.assertIn(b'R1;"a;b, c"\r\n', raw)
        self.assertEqual(self.parse(raw, ";"), [headers, ["R1", "a;b, c"], ["R2", "x"]])
