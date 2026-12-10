from __future__ import annotations

import contextlib
import csv
import io
import json
import re
import tempfile
import unittest
from pathlib import Path

from reqtable.cli import main

BLOCK = re.compile(
    r'(<script\s+id="reqtable-data"\s+type="application/json">)(.*?)(</script>)',
    re.DOTALL,
)


def comment(**overrides: object) -> dict[str, object]:
    base = {
        "id": "c1",
        "requirementId": "R1",
        "column": "Text",
        "initials": "PN",
        "created": "2026-09-13T15:42:18+10:00",
        "modified": None,
        "text": "Clarify this.",
    }
    base.update(overrides)
    return base


class ExtractionCase(unittest.TestCase):
    def setUp(self) -> None:
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.root = Path(self._directory.name)
        self.old = self.write("old.csv", "ID,Text\nR1,Old\nR2,Gone\n")
        self.new = self.write("new.csv", "ID,Text\nR1,New\nR3,Added\n")

    def write(self, name: str, content: str) -> Path:
        path = self.root / name
        path.write_text(content, encoding="utf-8")
        return path

    def run_cli(self, *argv: object) -> tuple[int, str]:
        stderr = io.StringIO()
        with (
            contextlib.redirect_stderr(stderr),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            code = main([str(item) for item in argv])
        return code, stderr.getvalue()

    def snapshot(self, comments: list[object]) -> Path:
        report = self.root / "snapshot.html"
        code, err = self.run_cli(self.new, "--id-column", "ID", "-o", report)
        self.assertEqual(code, 0, err)
        return self.with_data(report, "snapshot-reviewed.html", comments=comments)

    def diff(self, comments: list[dict[str, object]]) -> Path:
        report = self.root / "diff.html"
        code, err = self.run_cli(
            "--old", self.old, "--new", self.new, "--id-column", "ID", "-o", report
        )
        self.assertEqual(code, 0, err)
        return self.with_data(report, "diff-reviewed.html", comments=comments)

    def with_data(self, report: Path, name: str, **changes: object) -> Path:
        html = report.read_text(encoding="utf-8")

        def edit(match: re.Match[str]) -> str:
            data = json.loads(match.group(2))
            data.update(changes)
            return match.group(1) + json.dumps(data) + match.group(3)

        target = self.root / name
        target.write_text(BLOCK.sub(edit, html, count=1), encoding="utf-8")
        return target

    def replace_data(self, report: Path, name: str, raw: str) -> Path:
        html = report.read_text(encoding="utf-8")
        target = self.root / name
        target.write_text(
            BLOCK.sub(lambda m: m.group(1) + raw + m.group(3), html, count=1),
            encoding="utf-8",
        )
        return target

    def extract(
        self, report: Path, destination: Path, *extra: object
    ) -> tuple[int, str]:
        return self.run_cli("--extract-comments", report, "-o", destination, *extra)

    def read_rows(self, path: Path) -> list[dict[str, str]]:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            return list(csv.DictReader(handle))

    def sentinel(self) -> Path:
        path = self.root / "destination.csv"
        path.write_bytes(b"keep,me\n1,2\n")
        return path

    def assert_rejected(
        self, report: Path, message: str, *extra: object, code: int = 3
    ) -> None:
        destination = self.sentinel()
        status, err = self.extract(report, destination, *extra)
        self.assertEqual(status, code, err)
        self.assertIn(message, err)
        self.assertEqual(destination.read_bytes(), b"keep,me\n1,2\n")
        self.assertEqual(
            sorted(p.name for p in self.root.glob(".destination.csv.*")), []
        )


class ReportFormatRejectionTests(ExtractionCase):
    def base_data(self) -> dict[str, object]:
        report = self.root / "plain.html"
        code, err = self.run_cli(self.new, "--id-column", "ID", "-o", report)
        self.assertEqual(code, 0, err)
        match = BLOCK.search(report.read_text(encoding="utf-8"))
        assert match
        return json.loads(match.group(2))

    def rejected_with(self, name: str, data: dict[str, object], message: str) -> None:
        report = self.replace_data(self.root / "plain.html", name, json.dumps(data))
        self.assert_rejected(report, message)

    def test_missing_data_block(self) -> None:
        page = self.write("plain-page.html", "<html><body>no data</body></html>")
        self.assert_rejected(page, "reqtable data block was not found")

    def test_invalid_json(self) -> None:
        self.base_data()
        report = self.replace_data(self.root / "plain.html", "bad.html", "{not json")
        self.assert_rejected(report, "invalid embedded report data")

    def test_unreadable_report(self) -> None:
        self.assert_rejected(self.root / "absent.html", "cannot read report")

    def test_unsupported_format_version(self) -> None:
        data = self.base_data()
        data["formatVersion"] = 3
        self.rejected_with(
            "v3.html", data, "unsupported or invalid reqtable report format"
        )

    def test_wrong_format_name(self) -> None:
        data = self.base_data()
        data["format"] = "other"
        self.rejected_with(
            "other.html", data, "unsupported or invalid reqtable report format"
        )

    def test_non_object_root(self) -> None:
        self.base_data()
        report = self.replace_data(self.root / "plain.html", "list.html", "[1]")
        self.assert_rejected(report, "unsupported or invalid reqtable report format")

    def test_missing_comments_list(self) -> None:
        data = self.base_data()
        del data["comments"]
        self.rejected_with("nocomments.html", data, "malformed report data")

    def test_comments_not_a_list(self) -> None:
        data = self.base_data()
        data["comments"] = {}
        self.rejected_with("dictcomments.html", data, "malformed report data")

    def test_missing_source(self) -> None:
        data = self.base_data()
        del data["source"]
        self.rejected_with("nosource.html", data, "malformed report data")

    def test_comment_missing_required_field(self) -> None:
        for field in ("id", "requirementId", "column", "initials", "created", "text"):
            with self.subTest(field=field):
                entry = comment()
                del entry[field]
                self.assert_rejected(
                    self.snapshot([entry]), "malformed comment at index 0"
                )

    def test_comment_not_an_object(self) -> None:
        self.assert_rejected(self.snapshot(["text"]), "malformed comment at index 0")

    def test_non_string_required_fields(self) -> None:
        for field, value in (
            ("created", 5),
            ("text", None),
            ("id", 1),
            ("requirementId", 1),
            ("column", ["Text"]),
        ):
            with self.subTest(field=field):
                self.assert_rejected(
                    self.snapshot([comment(**{field: value})]),
                    "invalid field type in comment 0",
                )

    def test_modified_must_be_a_string_or_null(self) -> None:
        for value in (5, ["x"], {}, True):
            with self.subTest(value=value):
                self.assert_rejected(
                    self.snapshot([comment(modified=value)]),
                    "invalid field type in comment 0",
                )

    def test_invalid_initials(self) -> None:
        for label, value in (
            ("blank", ""),
            ("spaces", "   "),
            ("control character", "P\nN"),
            ("delete character", "P\x7fN"),
            ("seventeen characters", "A" * 17),
        ):
            with self.subTest(label):
                self.assert_rejected(
                    self.snapshot([comment(initials=value)]),
                    "invalid reviewer initials in comment 0",
                )

    def test_initials_non_string(self) -> None:
        self.assert_rejected(
            self.snapshot([comment(initials=12)]),
            "invalid reviewer initials in comment 0",
        )

    def test_comment_text_over_limit(self) -> None:
        self.assert_rejected(
            self.snapshot([comment(text="x" * 1_000_001)]),
            "comment 0 exceeds the size limit",
        )

    def test_error_names_the_failing_comment_index(self) -> None:
        self.assert_rejected(
            self.snapshot([comment(), comment(id="c2", initials="")]),
            "invalid reviewer initials in comment 1",
        )

    def test_boundary_values_are_accepted(self) -> None:
        report = self.snapshot([comment(initials="A" * 16, text="x" * 1_000_000)])
        destination = self.root / "ok.csv"
        status, err = self.extract(report, destination)
        self.assertEqual(status, 0, err)
        csv.field_size_limit(10_000_000)
        rows = self.read_rows(destination)
        self.assertEqual(len(json.loads(rows[0]["Comments"])[0]["text"]), 1_000_000)

    def test_supported_versions_extract(self) -> None:
        for build in (self.snapshot, self.diff):
            with self.subTest(build=build.__name__):
                destination = self.root / f"{build.__name__}.csv"
                status, err = self.extract(build([comment()]), destination)
                self.assertEqual(status, 0, err)


class ColumnCollisionTests(ExtractionCase):
    def test_default_name_collides_with_existing_header(self) -> None:
        self.new.write_text("ID,Text,Comments\nR1,New,keep\n", encoding="utf-8")
        report = self.snapshot([comment()])
        self.assert_rejected(report, "already exists; choose another name")

    def test_named_column_collides_with_existing_header(self) -> None:
        report = self.snapshot([comment()])
        self.assert_rejected(
            report,
            "comments column 'Text' already exists; choose another name",
            "--comments-column",
            "Text",
        )

    def test_another_name_succeeds(self) -> None:
        report = self.snapshot([comment()])
        destination = self.root / "named.csv"
        status, err = self.extract(report, destination, "--comments-column", "Review")
        self.assertEqual(status, 0, err)
        self.assertEqual(list(self.read_rows(destination)[0]), ["ID", "Text", "Review"])

    def test_union_base_rejects_existing_diff_status_header(self) -> None:
        self.old.write_text("ID,_Diff Status\nR1,x\n", encoding="utf-8")
        self.new.write_text("ID,_Diff Status\nR1,y\n", encoding="utf-8")
        report = self.diff([])
        self.assert_rejected(
            report, "'_Diff Status' already exists", "--csv-base", "union"
        )


class CsvBaseTests(ExtractionCase):
    def setUp(self) -> None:
        super().setUp()
        self.report = self.diff([comment(requirementId="R1")])

    def ids(self, base: str) -> tuple[list[dict[str, str]], list[str]]:
        destination = self.root / f"{base}.csv"
        status, err = self.extract(
            self.report, destination, "--csv-base", base, "--allow-comment-loss"
        )
        self.assertEqual(status, 0, err)
        rows = self.read_rows(destination)
        return rows, [row["ID"] for row in rows]

    def test_new_base_emits_new_rows(self) -> None:
        rows, ids = self.ids("new")
        self.assertEqual(ids, ["R1", "R3"])
        self.assertEqual(rows[0]["Text"], "New")
        self.assertNotIn("_Diff Status", rows[0])

    def test_old_base_emits_old_rows(self) -> None:
        rows, ids = self.ids("old")
        self.assertEqual(ids, ["R1", "R2"])
        self.assertEqual(rows[0]["Text"], "Old")
        self.assertNotIn("_Diff Status", rows[0])

    def test_union_base_adds_diff_status(self) -> None:
        rows, ids = self.ids("union")
        self.assertEqual(ids, ["R1", "R3", "R2"])
        self.assertEqual(
            [row["_Diff Status"] for row in rows], ["changed", "added", "removed"]
        )
        self.assertEqual(list(rows[0])[-2:], ["_Diff Status", "Comments"])

    def test_comment_on_removed_row_blocks_new_base(self) -> None:
        report = self.diff([comment(requirementId="R2")])
        self.assert_rejected(
            report, "would omit comments for requirement(s): R2", "--csv-base", "new"
        )

    def test_comment_on_removed_row_kept_by_old_and_union(self) -> None:
        report = self.diff([comment(requirementId="R2")])
        for base in ("old", "union"):
            with self.subTest(base):
                destination = self.root / f"{base}.csv"
                status, err = self.extract(report, destination, "--csv-base", base)
                self.assertEqual(status, 0, err)


class TextFormatTests(ExtractionCase):
    def test_exact_blocks(self) -> None:
        report = self.snapshot(
            [
                comment(
                    id="c2",
                    created="2026-09-14T09:00:00+10:00",
                    modified="2026-09-15T10:30:00+10:00",
                    initials="AB",
                    column="ID",
                    text="Second\nline",
                ),
                comment(),
            ]
        )
        destination = self.root / "text.csv"
        status, err = self.extract(report, destination, "--comments-format", "text")
        self.assertEqual(status, 0, err)
        rows = self.read_rows(destination)
        self.assertEqual(
            rows[0]["Comments"],
            "[2026-09-13T15:42:18+10:00] [PN] [Text]\nClarify this."
            "\n\n---\n\n"
            "[2026-09-15T10:30:00+10:00] [AB] [ID]\nSecond\nline",
        )
        self.assertEqual(rows[1]["Comments"], "")

    def test_comments_are_ordered_by_instant_across_utc_offsets(self) -> None:
        report = self.snapshot(
            [
                comment(id="a", text="london", created="2026-01-01T01:00:00+00:00"),
                comment(id="b", text="sydney", created="2026-01-01T09:00:00+10:00"),
                comment(id="c", text="tie-1", created="2026-02-01T00:00:00+00:00"),
                comment(id="d", text="tie-2", created="2026-02-01T10:00:00+10:00"),
                comment(id="e", text="bad", created="not a time"),
            ]
        )
        destination = self.root / "order.csv"
        status, err = self.extract(report, destination)
        self.assertEqual(status, 0, err)
        stored = json.loads(self.read_rows(destination)[0]["Comments"])
        self.assertEqual(
            [item["text"] for item in stored],
            ["bad", "sydney", "london", "tie-1", "tie-2"],
        )

    def test_text_format_from_configuration(self) -> None:
        config = self.write(
            "config.json", json.dumps({"comments": {"csv_format": "text"}})
        )
        destination = self.root / "configured.csv"
        status, err = self.extract(
            self.snapshot([comment()]), destination, "-c", config
        )
        self.assertEqual(status, 0, err)
        self.assertEqual(
            self.read_rows(destination)[0]["Comments"],
            "[2026-09-13T15:42:18+10:00] [PN] [Text]\nClarify this.",
        )

    def test_json_format_is_the_default(self) -> None:
        destination = self.root / "json.csv"
        status, err = self.extract(self.snapshot([comment()]), destination)
        self.assertEqual(status, 0, err)
        entries = json.loads(self.read_rows(destination)[0]["Comments"])
        self.assertEqual(entries[0]["initials"], "PN")
        self.assertEqual(entries[0]["column"], "Text")


if __name__ == "__main__":
    unittest.main()
