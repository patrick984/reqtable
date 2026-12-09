from __future__ import annotations

import contextlib
import io
import itertools
import tempfile
import unittest
from pathlib import Path

from reqtable.cli import main
from reqtable.core import (
    ConfigError,
    OutputError,
    build_report_data,
    load_config,
    prepare_trace_table,
    read_csv_table,
)
from reqtable.findings import trace_findings
from reqtable.starter import (
    PARTS,
    clean_prefix,
    reserved_prefixes,
    starter_table,
    value_id,
    write_starter,
)


def combinations() -> list[tuple]:
    return [
        chosen
        for size in range(len(PARTS) + 1)
        for chosen in itertools.combinations(PARTS, size)
    ]


def read_back(path: Path):
    config = load_config(None, {"id_column": "ID", "traceability": True})
    table = read_csv_table(str(path), config)
    return config, table


class StarterTableTests(unittest.TestCase):
    def test_every_combination_of_parts_reads_back_with_only_the_untested_findings(
        self,
    ) -> None:
        self.assertEqual(len(combinations()), 16)
        with tempfile.TemporaryDirectory() as directory:
            for chosen in combinations():
                name = "+".join(part.id for part in chosen) or "core"
                with self.subTest(name):
                    path = Path(directory) / f"{name}.csv"
                    count = write_starter(str(path), "REQ", chosen)
                    config, table = read_back(path)
                    table, _ = prepare_trace_table(table, config)
                    self.assertEqual(len(table.rows), count)
                    self.assertEqual(len(set(table.ids)), len(table.ids))
                    untested = {
                        (finding.id, finding.field)
                        for finding in trace_findings(table.rows, table.headers, "ID")
                    }
                    names = {part.id for part in chosen}
                    self.assertEqual(
                        untested,
                        {("REQ-001", "Verified by"), ("REQ-002", "Verified by")}
                        if names >= {"values"} and "tests" not in names
                        else set(),
                    )
                    build_report_data(read_back(path)[1], config, path.name)

    def test_the_findings_check_is_able_to_fail_on_these_tables(self) -> None:
        header, rows = starter_table("REQ", PARTS)
        rows[0]["Verified by"] = "TEST-404"
        rows[0]["Priority"] = "Shoud"
        found = {finding.message for finding in trace_findings(rows, header, "ID")}
        self.assertEqual(len(found), 2, found)

    def test_columns_are_stable_and_hold_only_what_the_parts_need(self) -> None:
        core, _ = starter_table("REQ", [])
        self.assertEqual(
            core,
            [
                "ID",
                "Type",
                "Name",
                "Requirement",
                "Rationale",
                "Priority",
                "Verification Method",
            ],
        )
        everything, _ = starter_table("REQ", PARTS)
        self.assertEqual(everything[: len(core)], core)
        self.assertEqual(len(set(everything)), len(everything))
        for part in PARTS:
            header, _ = starter_table("REQ", [part])
            self.assertEqual(
                header, [*core, *[c for c in part.columns if c not in core]]
            )
        self.assertEqual(starter_table("REQ", PARTS[::-1]), starter_table("REQ", PARTS))

    def test_the_core_has_three_requirements_and_one_top_system(self) -> None:
        _, rows = starter_table("PRJ", [])
        self.assertEqual(
            [row["ID"] for row in rows], ["PRJ-001", "PRJ-002", "PRJ-003", "SYS-001"]
        )
        for row in rows[:3]:
            self.assertEqual(row["Type"], "")
            self.assertTrue(row["Requirement"].startswith("The system shall "))
            self.assertTrue(row["Rationale"])

    def test_value_records_follow_the_add_value_id_rule(self) -> None:
        _, rows = starter_table("REQ", PARTS)
        ids = {row["ID"] for row in rows}
        self.assertIn("VAL-PRIORITY-MUST", ids)
        self.assertIn("VAL-VERIFICATION-METHOD-DEMONSTRATION", ids)
        self.assertEqual(value_id("Priority", "Won't"), "VAL-PRIORITY-WON-T")
        method = next(row for row in rows if row["ID"] == "FIELD-VERIFICATION-METHOD")
        self.assertEqual(method["Multiple"], "Yes")

    def test_a_glossary_term_appears_in_an_example_requirement(self) -> None:
        _, rows = starter_table("REQ", PARTS)
        alias = next(row["Aliases"] for row in rows if row["Type"] == "Term")
        self.assertTrue(any(alias in row["Requirement"] for row in rows[:3]))


class PrefixTests(unittest.TestCase):
    def test_a_prefix_is_trimmed_and_checked(self) -> None:
        self.assertEqual(clean_prefix(" PRJ- "), "PRJ")
        self.assertEqual(clean_prefix("a_b-1"), "a_b-1")
        for bad in ("", "-", "1ABC", "A B", "A.B", "é"):
            with self.subTest(bad), self.assertRaises(ConfigError):
                clean_prefix(bad)

    def test_a_prefix_cannot_collide_with_the_example_records(self) -> None:
        for taken in ("SYS", "sys", "TEST", "TP", "TERM", "FIELD", "VAL"):
            with self.subTest(taken), self.assertRaises(ConfigError):
                clean_prefix(taken)

    def test_ids_use_the_prefix(self) -> None:
        _, rows = starter_table("PRJ", PARTS)
        self.assertEqual(rows[0]["ID"], "PRJ-001")
        self.assertEqual(rows[0]["Verified by"], "TEST-001; TEST-002")


class WriteStarterTests(unittest.TestCase):
    def test_the_file_is_utf8_with_a_bom_and_crlf_like_the_report_saves(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "requirements.csv"
            write_starter(str(path), "REQ", PARTS)
            data = path.read_bytes()
            self.assertTrue(data.startswith(b"\xef\xbb\xbfID,Type,"))
            self.assertEqual(data.count(b"\n"), data.count(b"\r\n"))

    def test_an_existing_file_is_never_replaced(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mine.csv"
            path.write_text("precious", encoding="utf-8")
            with self.assertRaises(OutputError):
                write_starter(str(path), "REQ", PARTS)
            self.assertEqual(path.read_text(encoding="utf-8"), "precious")

    def test_the_name_must_end_in_csv(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            for name in ("a.txt", "a.xlsx", "a"):
                with self.assertRaises(ConfigError):
                    write_starter(str(Path(directory) / name), "REQ", [])
                self.assertEqual(list(Path(directory).iterdir()), [])
            write_starter(str(Path(directory) / "A.CSV"), "REQ", [])


class DocsTests(unittest.TestCase):
    def test_the_docs_name_every_flag_and_prefix(self) -> None:
        root = Path(__file__).resolve().parent.parent
        text = (root / "docs" / "traceability.md").read_text(encoding="utf-8")
        for flag in ("--new-document", "--id-prefix", *(p.flag for p in PARTS)):
            self.assertIn(flag, text)
        for prefix in reserved_prefixes():
            self.assertIn(f"`{prefix}`", text)


def run_cli(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class NewDocumentCliTests(unittest.TestCase):
    def test_it_writes_the_chosen_parts_and_says_what_it_wrote(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "r.csv")
            code, out, err = run_cli(
                "--new-document", path, "--id-prefix", "PRJ", "--with-tests"
            )
            self.assertEqual((code, err), (0, ""))
            self.assertEqual(out, f"Wrote {path} with 9 records\n")
            _, table = read_back(Path(path))
            self.assertEqual(table.ids[0], "PRJ-001")
            self.assertIn("Verified by", table.headers)
            self.assertIn("Verification Activity", table.headers)
            self.assertNotIn("Allocated to", table.headers)

    def test_it_refuses_an_existing_file_with_a_non_zero_exit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "r.csv"
            path.write_text("x", encoding="utf-8")
            code, _, err = run_cli("--new-document", str(path))
            self.assertEqual(code, 4)
            self.assertIn("already exists", err)
            self.assertEqual(path.read_text(encoding="utf-8"), "x")

    def test_it_cannot_be_combined_with_other_modes_or_options(self) -> None:
        for argv in (
            ["x.csv", "--new-document", "y.csv"],
            ["--new-document", "y.csv", "-o", "o.html"],
            ["--new-document", "y.csv", "--create-baseline", "G"],
            ["--new-document", "y.csv", "--old", "a.csv", "--new", "b.csv"],
            ["--new-document", "y.csv", "--list-tables", "w.xlsx"],
            ["--new-document", "y.csv", "--print-default-config"],
            ["--new-document", "y.csv", "--traceability"],
            ["--new-document", "y.csv", "--gui"],
        ):
            with self.subTest(argv):
                code, _, err = run_cli(*argv)
                self.assertEqual(code, 2)
                self.assertIn("--new-document", err)
                self.assertFalse(Path("y.csv").exists())

    def test_the_new_document_options_need_new_document(self) -> None:
        for argv in (
            ["--id-prefix", "X", "a.csv", "-o", "o.html"],
            ["--with-glossary", "a.csv", "-o", "o.html"],
            ["--with-systems"],
        ):
            with self.subTest(argv):
                code, _, err = run_cli(*argv)
                self.assertEqual(code, 2)
                self.assertIn("apply only to --new-document", err)

    def test_every_part_has_a_flag(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            for part in PARTS:
                path = Path(directory) / f"{part.id}.csv"
                code, _, _ = run_cli("--new-document", str(path), part.flag)
                self.assertEqual(code, 0, part.flag)
                header = path.read_text(encoding="utf-8-sig").splitlines()[0]
                for column in part.columns:
                    self.assertIn(column, header.split(","))


if __name__ == "__main__":
    unittest.main()
