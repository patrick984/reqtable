from __future__ import annotations

import csv
import json
import os
import re
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from reqtable.core import (
    ConfigError,
    InputError,
    build_report_data,
    extract_comments_csv,
    extract_report_json,
    load_config,
    read_csv_table,
)
from reqtable.html_report import render_report


class TempFiles(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def write(self, name: str, value: str) -> Path:
        path = self.root / name
        path.write_text(value, encoding="utf-8", newline="")
        return path


class ConfigTests(TempFiles):
    def test_cli_override_wins(self) -> None:
        path = self.write(
            "config.json", json.dumps({"id_column": "Old", "title": "Configured"})
        )
        config = load_config(str(path), {"id_column": "ID", "title": "CLI"})
        self.assertEqual(config["id_column"], "ID")
        self.assertEqual(config["title"], "CLI")

    def test_unknown_key_fails(self) -> None:
        path = self.write("config.json", '{"titel":"bad"}')
        with self.assertRaisesRegex(ConfigError, "unknown configuration key"):
            load_config(str(path))

    def test_unsafe_width_fails(self) -> None:
        path = self.write(
            "config.json", '{"columns":{"widths":{"ID":"1rem; color:red"}}}'
        )
        with self.assertRaisesRegex(ConfigError, "unsafe"):
            load_config(str(path))

    def test_fractional_and_zero_widths(self) -> None:
        for good in ("0.5rem", "0.75em", "0.1px", "10px", "1.5rem", "100%"):
            path = self.write(
                "config.json", json.dumps({"columns": {"widths": {"ID": good}}})
            )
            self.assertEqual(load_config(str(path))["columns"]["widths"]["ID"], good)
        for bad in (
            "0px",
            "0rem",
            "0.0em",
            "-1px",
            "-0.5rem",
            ".5rem",
            "00.5rem",
            "0.rem",
        ):
            path = self.write(
                "config.json", json.dumps({"columns": {"widths": {"ID": bad}}})
            )
            with self.assertRaisesRegex(ConfigError, "unsafe or invalid width"):
                load_config(str(path))

    def test_document_mode_validation(self) -> None:
        self.assertEqual(
            load_config(None, {"document_mode": "develop"})["document_mode"], "develop"
        )
        with self.assertRaisesRegex(ConfigError, "document_mode"):
            load_config(None, {"document_mode": "edit"})


class CsvTests(TempFiles):
    def config(self):
        return load_config(None, {"id_column": "ID"})

    def test_multiline_and_bom(self) -> None:
        path = self.write("input.csv", '\ufeffID,Text\nR1,"first\nsecond"\n')
        table = read_csv_table(str(path), self.config())
        self.assertEqual(table.rows[0]["Text"], "first\nsecond")

    def test_duplicate_header(self) -> None:
        path = self.write("input.csv", "ID,ID\nR1,x\n")
        with self.assertRaisesRegex(InputError, "duplicate column"):
            read_csv_table(str(path), self.config())

    def test_empty_header_names_the_column(self) -> None:
        path = self.write("input.csv", "ID,Text,,Owner,\nR1,a,b,c,d\n")
        with self.assertRaisesRegex(
            InputError, r"empty column name in header at column 3, 5$"
        ):
            read_csv_table(str(path), self.config())

    def test_duplicate_id_reports_records(self) -> None:
        path = self.write("input.csv", "ID,Text\n R1 ,a\nR1,b\n")
        with self.assertRaisesRegex(InputError, "records 2 and 3"):
            read_csv_table(str(path), self.config())

    def test_wrong_field_count(self) -> None:
        path = self.write("input.csv", "ID,Text\nR1,a,extra\n")
        with self.assertRaisesRegex(InputError, "3 fields; expected 2"):
            read_csv_table(str(path), self.config())

    def test_non_strict_extra_fields_warn_once_per_file(self) -> None:
        path = self.write("input.csv", "ID,Text\nR1,a\nR2,b,,\nR3,c,x,y\nR4,d,z\n")
        config = load_config(None, {"id_column": "ID", "csv.strict_columns": False})
        table = read_csv_table(str(path), config)
        self.assertEqual(table.rows[2], {"ID": "R3", "Text": "c"})
        self.assertEqual(
            table.warnings,
            (f"{path}: dropped extra fields from 2 records (first: record 4, ID R3)",),
        )

    def test_non_strict_empty_extra_fields_do_not_warn(self) -> None:
        path = self.write("input.csv", "ID,Text\nR1,a,,\nR2,b\n")
        config = load_config(None, {"id_column": "ID", "csv.strict_columns": False})
        self.assertEqual(read_csv_table(str(path), config).warnings, ())

    def test_blank_physical_line_is_ignored(self) -> None:
        path = self.write("input.csv", "ID,Text\n\nR1,a\n")
        table = read_csv_table(str(path), self.config())
        self.assertEqual(table.ids, ["R1"])


class ReportTests(TempFiles):
    def config(self):
        return load_config(None, {"id_column": "ID", "title": "Test report"})

    def tables(self):
        old = self.write(
            "old.csv",
            "ID,Requirement,Status\nR1,Old wording,Draft\nR2,Removed item,Draft\nR4,Same,Final\n",
        )
        new = self.write(
            "new.csv",
            "ID,Requirement,Status,Owner\nR1,New wording,Final,PN\nR3,Added item,Draft,AB\nR4,Same,Final,PN\n",
        )
        return read_csv_table(str(old), self.config()), read_csv_table(
            str(new), self.config()
        )

    def test_diff_status_and_schema_union(self) -> None:
        old, new = self.tables()
        data = build_report_data(new, self.config(), "report.html", old)
        statuses = {row["id"]: row["status"] for row in data["rows"]}
        self.assertEqual(
            statuses, {"R1": "changed", "R2": "removed", "R3": "added", "R4": "changed"}
        )
        self.assertEqual(
            [c["name"] for c in data["columns"]],
            ["ID", "Requirement", "Status", "Owner"],
        )

    def test_id_cell_is_compared_trimmed_like_row_matching(self) -> None:
        old_path = self.write("old-id.csv", "ID,Text\n R1 ,Same\nR2,b\n")
        new_path = self.write("new-id.csv", "ID,Text\nR1,Same\nR2,b\n")
        old = read_csv_table(str(old_path), self.config())
        new = read_csv_table(str(new_path), self.config())
        data = build_report_data(new, self.config(), "report.html", old)
        self.assertEqual(data["meta"]["counts"]["changed"], 0)
        self.assertEqual(data["rows"][0]["status"], "unchanged")
        self.assertFalse(data["rows"][0]["cells"]["ID"]["changed"])

    def test_absent_empty_column_does_not_create_cell_diff(self) -> None:
        old_path = self.write("old-empty.csv", "ID,Text\nR1,Same\n")
        new_path = self.write("new-empty.csv", "ID,Text,New Column\nR1,Same,\n")
        old = read_csv_table(str(old_path), self.config())
        new = read_csv_table(str(new_path), self.config())
        data = build_report_data(new, self.config(), "report.html", old)
        self.assertEqual(data["rows"][0]["status"], "unchanged")
        self.assertFalse(data["rows"][0]["cells"]["New Column"]["changed"])

    def test_report_is_self_contained_and_escaped(self) -> None:
        path = self.write(
            "input.csv", 'ID,Text\nR1,"</script><script>alert(1)</script>"\n'
        )
        table = read_csv_table(str(path), self.config())
        report = render_report(build_report_data(table, self.config(), "report.html"))
        self.assertIn('id="reqtable-data"', report)
        self.assertNotIn("</script><script>alert(1)</script>", report)
        self.assertNotRegex(report, r"<(?:link|script)[^>]+src=")
        self.assertNotIn("https://cdn", report)

    def test_one_long_value_does_not_widen_the_initial_column(self) -> None:
        def text_width(values: list[str]) -> int:
            rows = "".join(f"R{n},{value}\n" for n, value in enumerate(values))
            path = self.write("widths.csv", "ID,Text\n" + rows)
            data = build_report_data(
                read_csv_table(str(path), self.config()), self.config(), "r.html"
            )
            return next(c for c in data["columns"] if c["name"] == "Text")[
                "estimatedWidth"
            ]

        usual = ["Short value"] * 19
        self.assertEqual(text_width(usual + ["x" * 400]), text_width(usual * 2))
        self.assertGreater(text_width(["x" * 400] * 20), text_width(usual * 2))

    def test_report_includes_interactive_uat_controls(self) -> None:
        path = self.write("input.csv", "ID,Text\nR1,Hello world\n")
        table = read_csv_table(str(path), self.config())
        data = build_report_data(table, self.config(), "report.html")
        report = render_report(data)
        self.assertGreaterEqual(data["columns"][0]["estimatedWidth"], 82)
        self.assertIn('class="resize-handle"', report)
        self.assertIn('id="quick-comment"', report)
        self.assertIn('id="keyboard-help"', report)
        self.assertIn('class="clear-filter"', report)
        self.assertIn("selected-cell", report)
        self.assertIn("Show sidebar", report)
        self.assertIn('key==="h"', report)
        self.assertIn("ensureCellVisible", report)
        self.assertIn("Previous comment", report)
        self.assertIn("caret-color:var(--text)", report)
        self.assertIn('id="comments-only-rows"', report)
        self.assertIn('id="value-filter-popover"', report)
        self.assertIn('id="back-comments"', report)
        self.assertIn("reqtable-reviewer-initials", report)
        self.assertIn("displayTimestamp", report)
        self.assertIn("filenameTimestamp", report)
        self.assertIn("data-sidebar-resize", report)
        self.assertIn("column.name!==data.meta.idColumn", report)
        self.assertIn("--comment:#cf222e", report)
        self.assertIn("wrap.clientHeight", report)
        self.assertIn("safeLeft=wr.left+statusWidth", report)
        self.assertIn('"#dirty-indicator"', report)
        self.assertIn("data-inline-comment-id=", report)
        self.assertIn("saveInlineComment", report)
        self.assertIn("restoreSidebarFocus", report)
        self.assertIn(">Comments only</button>", report)
        self.assertIn("values.length>50", report)
        self.assertIn("renderHead();renderBodyOnly()", report)
        self.assertNotIn("Edit my comment", report)
        self.assertNotIn("Requirements: 1", report)

    def test_develop_report_includes_editing_and_csv_controls(self) -> None:
        path = self.write("input.csv", "ID,Text\nR1,Hello\n")
        config = load_config(None, {"id_column": "ID", "document_mode": "develop"})
        data = build_report_data(
            read_csv_table(str(path), config), config, "report.html"
        )
        report = render_report(data)
        self.assertEqual(data["meta"]["documentMode"], "develop")
        self.assertIn(">Develop mode<", report)
        self.assertIn('id="add-end"', report)
        self.assertIn('id="rename-requirement"', report)
        self.assertIn('id="delete-requirement"', report)
        self.assertIn('id="unsaved-diff"', report)
        self.assertIn('id="save-csv"', report)
        self.assertIn("showSaveFilePicker", report)
        self.assertIn("data-cell-editor", report)
        self.assertIn("commentsColumn", report)

    def test_source_date_epoch(self) -> None:
        path = self.write("input.csv", "ID,Text\nR1,Hello\n")
        self.addCleanup(time.tzset)
        reports = []
        for tz in ("UTC", "America/New_York", "Asia/Kolkata"):
            with mock.patch.dict(os.environ, {"SOURCE_DATE_EPOCH": "0", "TZ": tz}):
                time.tzset()
                table = read_csv_table(str(path), self.config())
                data = build_report_data(table, self.config(), "report.html")
                self.assertEqual(data["meta"]["generated"], "1970-01-01T00:00:00+00:00")
                reports.append(render_report(data))
        self.assertEqual(reports[0], reports[1])
        self.assertEqual(reports[0], reports[2])

    def test_comment_round_trip(self) -> None:
        path = self.write("input.csv", "ID,Text\nR1,Hello\nR2,World\n")
        table = read_csv_table(str(path), self.config())
        data = build_report_data(table, self.config(), "report.html")
        data["comments"] = [
            {
                "id": "c1",
                "requirementId": "R1",
                "column": "Text",
                "initials": "PN",
                "created": "2026-09-13T15:42:18+10:00",
                "modified": None,
                "text": "Clarify this.",
            }
        ]
        report_path = self.write("reviewed.html", render_report(data))
        csv_path = self.root / "reviewed.csv"
        extract_comments_csv(
            str(report_path), str(csv_path), "Comments", "json", "new", False
        )
        with csv_path.open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        comments = json.loads(rows[0]["Comments"])
        self.assertEqual(comments[0]["column"], "Text")
        self.assertEqual(comments[0]["text"], "Clarify this.")
        self.assertEqual(rows[1]["Comments"], "[]")

    def test_diff_export_refuses_comment_loss(self) -> None:
        old, new = self.tables()
        data = build_report_data(new, self.config(), "report.html", old)
        data["comments"] = [
            {
                "id": "c1",
                "requirementId": "R2",
                "column": "Requirement",
                "initials": "PN",
                "created": "2026-09-13T15:42:18+10:00",
                "modified": None,
                "text": "Why removed?",
            }
        ]
        report_path = self.write("diff-reviewed.html", render_report(data))
        embedded = extract_report_json(report_path)
        self.assertEqual(embedded["formatVersion"], 2)
        self.assertNotIn("rows", embedded)
        with self.assertRaisesRegex(InputError, "would omit comments"):
            extract_comments_csv(
                str(report_path),
                str(self.root / "out.csv"),
                "Comments",
                "json",
                "new",
                False,
            )
        extract_comments_csv(
            str(report_path),
            str(self.root / "union.csv"),
            "Comments",
            "json",
            "union",
            False,
        )
        with (self.root / "union.csv").open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        removed = next(row for row in rows if row["ID"] == "R2")
        self.assertEqual(removed["_Diff Status"], "removed")

        legacy = self.write(
            "legacy.html",
            '<script id="reqtable-data" type="application/json">'
            + json.dumps(data)
            + "</script>",
        )
        legacy_csv = self.root / "legacy.csv"
        extract_comments_csv(
            str(legacy), str(legacy_csv), "Comments", "json", "union", False
        )
        self.assertEqual(
            legacy_csv.read_bytes(), (self.root / "union.csv").read_bytes()
        )

    def snapshot_with_comment_on(self, requirement_id: str) -> Path:
        path = self.write("input.csv", "ID,Text\nR1,Hello\n")
        data = build_report_data(
            read_csv_table(str(path), self.config()), self.config(), "report.html"
        )
        data["comments"] = [
            {
                "id": "c1",
                "requirementId": requirement_id,
                "column": "Text",
                "initials": "PN",
                "created": "2026-09-13T15:42:18+10:00",
                "modified": None,
                "text": "Where did this go?",
            }
        ]
        return self.write("snapshot-reviewed.html", render_report(data))

    def test_snapshot_comment_loss_error_names_only_the_flag_that_helps(self) -> None:
        report_path = self.snapshot_with_comment_on("R9")
        with self.assertRaises(InputError) as raised:
            extract_comments_csv(
                str(report_path),
                str(self.root / "out.csv"),
                "Comments",
                "json",
                "new",
                False,
            )
        self.assertIn("R9", str(raised.exception))
        self.assertIn("--allow-comment-loss", str(raised.exception))
        self.assertNotIn("--csv-base", str(raised.exception))

    def test_snapshot_extraction_rejects_a_csv_base_other_than_new(self) -> None:
        report_path = self.snapshot_with_comment_on("R1")
        for base in ("old", "union"):
            with self.assertRaisesRegex(ConfigError, "--csv-base .*diff report"):
                extract_comments_csv(
                    str(report_path),
                    str(self.root / "out.csv"),
                    "Comments",
                    "json",
                    base,
                    False,
                )
        self.assertFalse((self.root / "out.csv").exists())


if __name__ == "__main__":
    unittest.main()
