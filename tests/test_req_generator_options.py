from __future__ import annotations

import json

from reqtable.traceability import TRACE_COLUMNS
from tests.generator_support import CliCase
from tests.review_js_support import NEEDS_NODE, js_function, run_node

CSV = "ID,Text,Owner,Notes\nR1,a,x,n1\nR2,b,y,n2\n"


class ReportOptionTests(CliCase):
    def build(self, csv: str = CSV, *argv: object, **config: object) -> dict:
        source = self.write("a.csv", csv)
        extra = ["-c", self.config(**config)] if config else []
        result = self.generate(source, "--id-column", "ID", *extra, *argv)
        self.assertEqual(result.code, 0, result.stderr)
        return self.data()

    def names(self, data: dict) -> list[str]:
        return [column["name"] for column in data["columns"]]

    def column(self, data: dict, name: str) -> dict:
        return next(c for c in data["columns"] if c["name"] == name)

    def test_hidden_columns_and_explicit_order(self) -> None:
        data = self.build(
            columns={"hidden": ["Notes"], "order": ["Owner", "Text"]},
        )
        self.assertEqual(self.names(data), ["Owner", "Text", "ID", "Notes"])
        self.assertEqual(
            {c["name"]: c["hidden"] for c in data["columns"]},
            {"Owner": False, "Text": False, "ID": False, "Notes": True},
        )

    def test_ordering_an_unknown_column_is_a_configuration_error(self) -> None:
        source = self.write("a.csv", CSV)
        config = self.config(columns={"order": ["Nope"]})
        result = self.generate(source, "--id-column", "ID", "-c", config)
        self.assertEqual(result.code, 2)
        self.assertIn("configured ordered column(s) not found: Nope", result.stderr)

    def test_labels_change_display_not_keys(self) -> None:
        data = self.build(columns={"labels": {"Text": "Body"}})
        text = self.column(data, "Text")
        self.assertEqual((text["name"], text["label"]), ("Text", "Body"))
        self.assertEqual(
            data["source"]["new"]["rows"][0],
            {"ID": "R1", "Text": "a", "Owner": "x", "Notes": "n1"},
        )

    def test_unsafe_width_is_rejected_and_safe_width_is_kept(self) -> None:
        source = self.write("a.csv", CSV)
        bad = self.config(columns={"widths": {"Text": "10px; color:red"}})
        result = self.generate(source, "--id-column", "ID", "-c", bad)
        self.assertEqual(result.code, 2)
        self.assertIn("unsafe or invalid width for column 'Text'", result.stderr)
        data = self.build(columns={"widths": {"Text": "12rem"}})
        self.assertEqual(self.column(data, "Text")["width"], "12rem")

    def test_markdown_limited_to_named_columns(self) -> None:
        data = self.build(columns={"markdown": ["Text"]})
        flags = {c["name"]: c["markdown"] for c in data["columns"]}
        self.assertEqual(
            flags, {"ID": False, "Text": True, "Owner": False, "Notes": False}
        )

    def test_markdown_applies_to_every_column_by_default(self) -> None:
        data = self.build()
        self.assertTrue(all(c["markdown"] for c in data["columns"]))

    def test_markdown_column_missing_from_the_csv_is_an_error(self) -> None:
        source = self.write("a.csv", CSV)
        config = self.config(columns={"markdown": ["Nope"]})
        result = self.generate(source, "--id-column", "ID", "-c", config)
        self.assertEqual(result.code, 2)
        self.assertIn("configured Markdown column not found: Nope", result.stderr)

    def test_initial_diff_view_and_changes_only(self) -> None:
        defaults = self.build()["options"]
        self.assertEqual(defaults["initialView"], "unified")
        self.assertFalse(defaults["initialChangesOnly"])
        options = self.build(
            diff={"initial_view": "side-by-side", "initial_changes_only": True}
        )["options"]
        self.assertEqual(options["initialView"], "side-by-side")
        self.assertTrue(options["initialChangesOnly"])

    def test_comment_settings_reach_the_report(self) -> None:
        options = self.build(
            comments={
                "enabled": False,
                "reviewer_initials": "PN",
                "csv_column": "Review",
                "csv_format": "text",
            }
        )["options"]
        self.assertFalse(options["commentsEnabled"])
        self.assertEqual(options["reviewerInitials"], "PN")
        self.assertEqual(options["commentsColumn"], "Review")
        self.assertEqual(options["commentsFormat"], "text")

    def test_comment_defaults(self) -> None:
        options = self.build()["options"]
        self.assertTrue(options["commentsEnabled"])
        self.assertEqual(options["reviewerInitials"], "")
        self.assertEqual(options["commentsColumn"], "Comments")
        self.assertEqual(options["commentsFormat"], "json")

    def test_configured_comment_column_and_format_drive_extraction(self) -> None:
        config = self.config(comments={"csv_column": "Review", "csv_format": "text"})
        source = self.write("a.csv", CSV)
        self.assertEqual(
            self.generate(source, "--id-column", "ID", "-c", config).code, 0
        )
        result = self.run_cli(
            "--extract-comments",
            self.root / "out.html",
            "-c",
            config,
            "-o",
            self.root / "e.csv",
        )
        self.assertEqual(result.code, 0, result.stderr)
        header = (self.root / "e.csv").read_text(encoding="utf-8-sig").splitlines()[0]
        self.assertEqual(header, "ID,Text,Owner,Notes,Review")

    def test_every_data_column_is_listed_and_visible_in_both_modes(self) -> None:
        for mode in ("review", "develop"):
            with self.subTest(mode):
                data = self.build(CSV, "--document-mode", mode)
                self.assertEqual(data["meta"]["documentMode"], mode)
                self.assertIn("Owner", self.names(data))
                self.assertFalse(self.column(data, "Owner")["hidden"])

    def test_custom_column_is_kept_with_traceability(self) -> None:
        data = self.build(
            "ID,Type,Requirement,Owner\nR1,Requirement,The system shall x,me\n",
            "--traceability",
        )
        self.assertIn("Owner", self.names(data))
        self.assertFalse(self.column(data, "Owner")["hidden"])

    def test_review_is_the_default_and_the_cli_overrides_configuration(self) -> None:
        self.assertEqual(self.build()["meta"]["documentMode"], "review")
        self.assertEqual(
            self.build(document_mode="develop")["meta"]["documentMode"], "develop"
        )
        override = self.build(CSV, "--document-mode", "review", document_mode="develop")
        self.assertEqual(override["meta"]["documentMode"], "review")
        override = self.build(CSV, "--document-mode", "develop", document_mode="review")
        self.assertEqual(override["meta"]["documentMode"], "develop")

    def test_traceability_is_opt_in(self) -> None:
        trace = "ID,Type,Requirement,Owner\nR1,Requirement,The system shall x,me\n"
        off = self.build(trace)
        self.assertFalse(off["options"]["traceability"])
        self.assertEqual(self.names(off), ["ID", "Type", "Requirement", "Owner"])
        for argv, config in (
            (("--traceability",), {}),
            ((), {"traceability": True}),
        ):
            with self.subTest(argv=argv, config=config):
                on = self.build(trace, *argv, **config)
                self.assertTrue(on["options"]["traceability"])
                self.assertTrue(set(TRACE_COLUMNS) <= set(self.names(on)))
                self.assertIn("Owner", self.names(on))

    def test_no_traceability_overrides_configuration(self) -> None:
        trace = "ID,Type,Requirement\nR1,Requirement,The system shall x\n"
        data = self.build(trace, "--no-traceability", traceability=True)
        self.assertFalse(data["options"]["traceability"])
        self.assertEqual(self.names(data), ["ID", "Type", "Requirement"])

    def test_quality_settings_populate_the_report(self) -> None:
        quality = {
            "requirement_column": "Text",
            "required_columns": ["Owner"],
            "obligation": "must",
        }
        data = self.build(quality=quality)
        self.assertEqual(data["options"]["quality"], quality)

    def test_quality_defaults(self) -> None:
        self.assertEqual(
            self.build()["options"]["quality"],
            {"requirement_column": None, "required_columns": [], "obligation": "shall"},
        )

    def test_quality_column_that_is_missing_or_the_id_column_fails(self) -> None:
        source = self.write("a.csv", CSV)
        for column in ("Missing", "ID"):
            for key, value in (
                ("requirement_column", column),
                ("required_columns", [column]),
            ):
                with self.subTest(column=column, key=key):
                    config = self.config(quality={key: value})
                    result = self.generate(source, "--id-column", "ID", "-c", config)
                    self.assertEqual(result.code, 2)
                    self.assertIn(
                        f"quality columns must be non-ID columns in the current CSV: {column}",
                        result.stderr,
                    )
                    self.assertFalse((self.root / "out.html").exists())


@NEEDS_NODE
class ColumnWidthTests(CliCase):
    def test_widths_open_in_pixels_converting_rem_em_and_ch(self) -> None:
        source = self.write(
            "a.csv", "ID,Requirement,Priority,Owner,Notes\nR1,a,b,c,d\n"
        )
        widths = {
            "Requirement": "30rem",
            "Priority": "120px",
            "Owner": "10em",
            "Notes": "20ch",
        }
        config = self.config(columns={"widths": widths})
        result = self.generate(source, "--id-column", "ID", "-c", config)
        self.assertEqual(result.code, 0, result.stderr)
        columns = self.data()["columns"]
        opened = json.loads(
            run_node(
                js_function("configuredPixels")
                + f"\nconst columns={json.dumps(columns)};"
                + "console.log(JSON.stringify(Object.fromEntries("
                + "columns.map(c=>[c.name,configuredPixels(c)]))));"
            )
        )
        self.assertEqual(opened["Requirement"], 480)
        self.assertEqual(opened["Priority"], 120)
        self.assertEqual(opened["Owner"], 160)
        self.assertEqual(opened["Notes"], 160)
