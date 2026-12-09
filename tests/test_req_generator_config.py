from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from reqtable.core import DEFAULT_CONFIG, ConfigError, load_config
from tests.generator_support import CliCase

CSV = "ID,Text,Owner\nR1,a,x\nR2,b,y\n"
REPO = Path(__file__).resolve().parent.parent


class ConfigLoadingTests(CliCase):
    def test_cli_value_replaces_json_and_unrelated_json_survives(self) -> None:
        """REQ-013."""
        config = self.config(title="Configured", document_mode="develop")
        path = self.write("a.csv", CSV)
        result = self.generate(
            path, "--id-column", "ID", "-c", config, "--title", "From CLI"
        )
        self.assertEqual(result.code, 0, result.stderr)
        meta = self.data()["meta"]
        self.assertEqual(meta["title"], "From CLI")
        self.assertEqual(meta["documentMode"], "develop")

    def test_defaults_json_and_cli_resolve_per_setting(self) -> None:
        """REQ-015 characterised through the loader (the CLI path is #41's)."""
        config = self.config(title="JSON", document_mode="develop")
        loaded = load_config(str(config), {"title": "CLI"})
        self.assertEqual(loaded["title"], "CLI")
        self.assertEqual(loaded["document_mode"], "develop")
        self.assertEqual(loaded["traceability"], DEFAULT_CONFIG["traceability"])

    def test_config_beside_the_csv_is_not_discovered(self) -> None:
        """REQ-016."""
        self.write("reqtable.json", '{"title":"Implicit"}')
        self.write("config.json", '{"title":"Implicit"}')
        self.write("a.csv", CSV)
        output = self.root / "out.html"
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "reqtable",
                "a.csv",
                "--id-column",
                "ID",
                "-o",
                str(output),
            ],
            cwd=self.root,
            env={**os.environ, "PYTHONPATH": str(REPO)},
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(self.data()["meta"]["title"], "Requirements")

    def test_load_config_without_a_path_is_the_default(self) -> None:
        previous = os.getcwd()
        self.write("reqtable.json", '{"title":"Implicit"}')
        os.chdir(self.root)
        try:
            self.assertEqual(load_config(None)["title"], DEFAULT_CONFIG["title"])
        finally:
            os.chdir(previous)

    def test_bad_configuration_exits_2(self) -> None:
        """REQ-017."""
        path = self.write("a.csv", CSV)
        cases = {
            "array root": (b"[1]", "configuration root must be a JSON object"),
            "string root": (b'"x"', "configuration root must be a JSON object"),
            "malformed": (b"{bad", "invalid JSON configuration"),
            "undecodable": (b'{"title":"\xff"}', "configuration"),
        }
        for label, (content, message) in cases.items():
            with self.subTest(label):
                self.write("bad.json", content)
                result = self.generate(
                    path, "--id-column", "ID", "-c", self.root / "bad.json"
                )
                self.assertEqual(result.code, 2, result.stderr)
                self.assertIn(message, result.stderr)
                self.assertFalse((self.root / "out.html").exists())

    def test_unreadable_configuration_exits_2(self) -> None:
        path = self.write("a.csv", CSV)
        result = self.generate(
            path, "--id-column", "ID", "-c", self.root / "missing.json"
        )
        self.assertEqual(result.code, 2)
        self.assertIn("cannot read configuration", result.stderr)

    def test_configuration_with_a_byte_order_mark_is_rejected(self) -> None:
        """REQ-017: the root must be UTF-8 JSON; a BOM is currently an error."""
        path = self.write("a.csv", CSV)
        self.write("bom.json", b"\xef\xbb\xbf{}")
        result = self.generate(path, "--id-column", "ID", "-c", self.root / "bom.json")
        self.assertEqual(result.code, 2)
        self.assertIn("Unexpected UTF-8 BOM", result.stderr)

    def test_unknown_key_is_rejected(self) -> None:
        with self.assertRaises(ConfigError):
            load_config(str(self.config(titel="x")))


class CsvSettingTests(CliCase):
    """REQ-019, REQ-031."""

    def rows(self) -> list[dict[str, str]]:
        return self.data()["source"]["new"]["rows"]

    def test_default_encoding_is_utf_8_sig(self) -> None:
        self.assertEqual(DEFAULT_CONFIG["csv"]["encoding"], "utf-8-sig")

    def test_files_with_and_without_a_bom_load_the_same(self) -> None:
        plain = self.write("plain.csv", "ID,Text\nR1,é\n".encode())
        bom = self.write("bom.csv", b"\xef\xbb\xbf" + "ID,Text\nR1,é\n".encode())
        for path in (plain, bom):
            with self.subTest(path.name):
                result = self.generate(path, "--id-column", "ID")
                self.assertEqual(result.code, 0, result.stderr)
                self.assertEqual(
                    self.data()["source"]["new"]["headers"], ["ID", "Text"]
                )
                self.assertEqual(self.rows(), [{"ID": "R1", "Text": "é"}])

    def test_encoding_option(self) -> None:
        path = self.write("latin.csv", "ID,Text\nR1,é\n".encode("latin-1"))
        result = self.generate(path, "--id-column", "ID", "--encoding", "latin-1")
        self.assertEqual(result.code, 0, result.stderr)
        self.assertEqual(self.rows(), [{"ID": "R1", "Text": "é"}])

    def test_encoding_from_configuration(self) -> None:
        path = self.write("latin.csv", "ID,Text\nR1,é\n".encode("latin-1"))
        config = self.config(csv={"encoding": "latin-1"})
        result = self.generate(path, "--id-column", "ID", "-c", config)
        self.assertEqual(result.code, 0, result.stderr)
        self.assertEqual(self.rows(), [{"ID": "R1", "Text": "é"}])

    def test_unknown_encoding_exits_3(self) -> None:
        """Input failure code, although REQ-117 lists configuration errors as 2."""
        path = self.write("a.csv", CSV)
        result = self.generate(path, "--id-column", "ID", "--encoding", "nope")
        self.assertEqual(result.code, 3)
        self.assertIn("unknown encoding: nope", result.stderr)

    def test_delimiter_option_and_configuration(self) -> None:
        path = self.write("semi.csv", "ID;Text\nR1;a,b\n")
        for extra in (
            ["--delimiter", ";"],
            ["-c", self.config(csv={"delimiter": ";"})],
        ):
            with self.subTest(extra=[str(e) for e in extra]):
                result = self.generate(path, "--id-column", "ID", *extra)
                self.assertEqual(result.code, 0, result.stderr)
                self.assertEqual(self.rows(), [{"ID": "R1", "Text": "a,b"}])
                self.assertEqual(self.data()["options"]["csvDelimiter"], ";")

    def test_strict_columns_rejects_uneven_records(self) -> None:
        path = self.write("uneven.csv", "ID,Text\nR1\n")
        result = self.generate(path, "--id-column", "ID")
        self.assertEqual(result.code, 3)
        self.assertIn("record 2 has 1 fields; expected 2", result.stderr)

    def test_non_strict_pads_short_and_truncates_long_records_silently(self) -> None:
        path = self.write("uneven.csv", "ID,Text\nR1\nR2,b,extra\n")
        config = self.config(csv={"strict_columns": False})
        result = self.generate(path, "--id-column", "ID", "-c", config)
        self.assertEqual(result.code, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(
            self.rows(), [{"ID": "R1", "Text": ""}, {"ID": "R2", "Text": "b"}]
        )


class CsvParsingTests(CliCase):
    """REQ-029, 030, 034, 035, 036."""

    def test_quoting_escaped_quotes_delimiters_and_line_breaks(self) -> None:
        path = self.write(
            "q.csv",
            'ID,Text\nR1,"say ""hi"", ok"\nR2,"line1\r\nline2"\nR3,"a;b"\n',
        )
        self.assertEqual(self.generate(path, "--id-column", "ID").code, 0)
        self.assertEqual(
            self.data()["source"]["new"]["rows"],
            [
                {"ID": "R1", "Text": 'say "hi", ok'},
                {"ID": "R2", "Text": "line1\nline2"},
                {"ID": "R3", "Text": "a;b"},
            ],
        )

    def test_first_record_defines_the_headers(self) -> None:
        path = self.write("h.csv", "ID,Alpha,Beta\nR1,1,2\n")
        self.assertEqual(self.generate(path, "--id-column", "ID").code, 0)
        source = self.data()["source"]["new"]
        self.assertEqual(source["headers"], ["ID", "Alpha", "Beta"])
        self.assertEqual(source["rows"], [{"ID": "R1", "Alpha": "1", "Beta": "2"}])

    def test_header_only_csv_gives_zero_requirements(self) -> None:
        path = self.write("h.csv", "ID,Text\n")
        result = self.generate(path, "--id-column", "ID")
        self.assertEqual(result.code, 0, result.stderr)
        data = self.data()
        self.assertEqual(data["source"]["new"]["rows"], [])
        self.assertEqual(sum(data["meta"]["counts"].values()), 0)

    def test_id_column_must_exist_with_exact_case(self) -> None:
        path = self.write("a.csv", CSV)
        for name in ("id", "Id", "Missing"):
            with self.subTest(name):
                result = self.generate(path, "--id-column", name)
                self.assertEqual(result.code, 3)
                self.assertIn(f"ID column '{name}' is not present", result.stderr)

    def test_id_column_is_required(self) -> None:
        path = self.write("a.csv", CSV)
        result = self.generate(path)
        self.assertNotEqual(result.code, 0)

    def test_blank_ids_are_rejected_after_trimming(self) -> None:
        for label, value in (("empty", ""), ("spaces", "   "), ("tab", "\t")):
            with self.subTest(label):
                path = self.write("b.csv", f'ID,Text\nR1,a\n"{value}",b\n')
                result = self.generate(path, "--id-column", "ID")
                self.assertEqual(result.code, 3)
                self.assertIn("record 3 has an empty ID in 'ID'", result.stderr)

    def test_ids_are_trimmed(self) -> None:
        path = self.write("a.csv", "ID,Text\n  R1  ,a\n")
        self.assertEqual(self.generate(path, "--id-column", "ID").code, 0)
        counts = self.data()["meta"]["counts"]
        self.assertEqual(sum(counts.values()), 1)
