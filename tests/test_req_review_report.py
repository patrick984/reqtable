from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

from reqtable.core import _estimated_column_width, build_report_data, load_config
from reqtable.core import read_csv_table
from reqtable.html_report import CSS, JS, render_report
from review_js_support import NEEDS_NODE, js_function, run_node


class ReportBuilder(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def table(self, name: str, text: str, config):
        path = self.root / name
        path.write_text(text, encoding="utf-8", newline="")
        return read_csv_table(str(path), config)

    def snapshot(self, overrides=None, text="ID,Text\nR1,One\n") -> str:
        config = load_config(None, {"id_column": "ID", **(overrides or {})})
        data = build_report_data(self.table("new.csv", text, config), config, "r.html")
        return render_report(data)

    def diff(self, overrides=None) -> str:
        config = load_config(None, {"id_column": "ID", **(overrides or {})})
        old = self.table("old.csv", "ID,Text,Owner\nR1,One,a\nR2,Two,b\n", config)
        new = self.table("new.csv", "ID,Text,Owner\nR1,One!,z\nR3,Three,c\n", config)
        return render_report(build_report_data(new, config, "r.html", old=old))

    def embedded(self, report: str) -> dict:
        match = re.search(
            r'<script id="reqtable-data" type="application/json">(.*?)</script>',
            report,
            re.S,
        )
        return json.loads(match.group(1))


class ModeAndHeaderTests(ReportBuilder):
    def test_report_names_its_mode_and_defaults_to_review(self) -> None:
        for overrides, label, css in (
            (None, "Review mode", "review"),
            ({"document_mode": "review"}, "Review mode", "review"),
            ({"document_mode": "develop"}, "Develop mode", "develop"),
        ):
            with self.subTest(overrides=overrides):
                report = self.snapshot(overrides)
                self.assertIn(
                    f'<span id="document-mode" class="badge mode-badge {css}">{label}</span>',
                    report,
                )
                self.assertEqual(self.embedded(report)["meta"]["documentMode"], css)

    def test_header_shows_escaped_title_and_snapshot_metadata(self) -> None:
        report = self.snapshot({"title": "<i>Spec</i> & more"})
        self.assertIn('<h1 title="&lt;i&gt;Spec&lt;/i&gt; &amp; more">', report)
        self.assertNotIn('<h1 title="<i>', report)
        match = re.search(r'<div id="metadata">(.*?)</div>', report)
        self.assertRegex(match.group(1), r"^Source: new\.csv · Generated \d{4}-")
        self.assertIn('aria-label="Report information"', report)

    def test_diff_header_lists_sources_counts_and_ignored_columns(self) -> None:
        report = self.diff({"diff.ignore_columns": ["Owner"]})
        match = re.search(r'<div id="metadata">(.*?)</div>', report)
        self.assertRegex(match.group(1), r"^Diff: old\.csv → new\.csv · Generated ")
        summary = re.search(r'<div class="summary">(.*?)</div>', report).group(1)
        for badge in (
            '<span class="badge added">Added: 1</span>',
            '<span class="badge removed">Removed: 1</span>',
            '<span class="badge changed">Changed: 1</span>',
            '<span class="badge unchanged">Unchanged: 0</span>',
            '<span class="badge">Ignored for change detection: Owner</span>',
        ):
            self.assertIn(badge, summary)

    def test_snapshot_header_has_no_diff_counts(self) -> None:
        summary = re.search(r'<div class="summary">(.*?)</div>', self.snapshot()).group(
            1
        )
        self.assertEqual(summary, "")


class CommentSettingTests(ReportBuilder):
    def test_comments_are_on_by_default_and_configurable_off(self) -> None:
        self.assertTrue(self.embedded(self.snapshot())["options"]["commentsEnabled"])
        off = self.snapshot({"comments.enabled": False})
        self.assertFalse(self.embedded(off)["options"]["commentsEnabled"])

    def test_reviewer_initials_control_is_a_comments_only_control(self) -> None:
        report = self.snapshot({"comments.reviewer_initials": 'A"B'})
        self.assertIn(
            'id="reviewer-details" class="header-disclosure comments-only"', report
        )
        self.assertIn('value="A&quot;B"', report)


class ColumnWidthTests(unittest.TestCase):
    def rows(self, name, values):
        return [{"cells": {name: {"old": v, "new": v}}} for v in values]

    def test_a_single_outlier_does_not_dominate_the_width(self) -> None:
        values = ["short text"] * 99 + ["x" * 5000]
        self.assertEqual(
            _estimated_column_width("Text", self.rows("Text", values)),
            _estimated_column_width("Text", self.rows("Text", ["short text"] * 100)),
        )

    def test_width_is_bounded_and_short_categorical_columns_stay_narrow(self) -> None:
        narrow = _estimated_column_width(
            "Priority", self.rows("Priority", ["Must", "Should"] * 50)
        )
        narrative = _estimated_column_width(
            "Text", self.rows("Text", ["w" * 400] * 100)
        )
        self.assertGreaterEqual(narrow, 82)
        self.assertLess(narrow, 160)
        self.assertEqual(narrative, 30 + 44 * 7)
        self.assertLess(narrow, narrative)

    def test_header_text_sets_the_floor(self) -> None:
        width = _estimated_column_width(
            "Verification Method", self.rows("Verification Method", ["T"] * 10)
        )
        self.assertGreaterEqual(width, 30 + len("Verification Method") * 7)


class PresentationTests(ReportBuilder):
    def test_table_uses_semantic_markup_with_scoped_headers(self) -> None:
        report = self.snapshot()
        self.assertIn('<table id="requirements-table"', report)
        self.assertIn("<thead", report)
        self.assertIn('scope="col" role="columnheader"', JS)
        self.assertIn('scope="row" role="rowheader"', JS)

    def test_header_stays_visible_and_content_scrolls_and_wraps(self) -> None:
        self.assertRegex(CSS, r"thead th\{position:sticky;top:0")
        self.assertRegex(CSS, r"\.table-wrap\{overflow:auto")

    def test_side_by_side_panes_stack_on_narrow_screens(self) -> None:
        self.assertRegex(
            CSS, r"@media\(max-width:700px\)\{[^@]*\.split\{grid-template-columns:1fr\}"
        )

    def test_side_by_side_panes_never_demand_more_than_their_cell(self) -> None:
        rule = re.search(r"\.split\{([^}]*)\}", CSS).group(1)
        self.assertNotRegex(rule, r"minmax\(12rem")
        self.assertRegex(rule, r"minmax\(min\(12rem,100%\),1fr\)")

    def test_print_layout_hides_controls_and_unpins_the_header(self) -> None:
        print_rules = re.search(r"@media print\{\.toolbar.*?\}\}", CSS).group(0)
        for hidden in (".toolbar", ".save-area", ".comment-button", ".review-panel"):
            self.assertIn(hidden, print_rules)
        self.assertIn("display:none!important", print_rules)
        self.assertIn("thead th,.status-cell{position:static}", print_rules)

    def test_print_layout_drops_filters_selection_and_mid_word_breaks(self) -> None:
        print_rules = re.search(r"@media print\{\.toolbar.*?\}\}", CSS).group(0)
        self.assertRegex(print_rules, r"\.filter-row[^{]*\{display:none!important\}")
        self.assertRegex(print_rules, r"\.resize-handle[^{]*\{display:none!important\}")
        self.assertRegex(print_rules, r"\.sort-button span[^{]*\{display:none")
        selected = re.search(r"([^}]*selected-cell[^{]*)\{([^}]*)\}", print_rules)
        self.assertIsNotNone(selected)
        self.assertIn("background:transparent!important", selected.group(2))
        self.assertIn("box-shadow:none!important", selected.group(2))
        self.assertIn("outline:0", selected.group(2))
        self.assertRegex(print_rules, r"th,td\{[^}]*overflow-wrap:normal")
        self.assertRegex(print_rules, r"th,td\{[^}]*word-break:normal")

    def test_dark_mode_follows_the_browser_preference(self) -> None:
        self.assertIn("@media(prefers-color-scheme:dark){:root{--bg:", CSS)
        self.assertRegex(CSS, r":root\{[^}]*--bg:#[0-9a-f]{3,6}")


@NEEDS_NODE
class StatusTextTests(unittest.TestCase):
    def test_row_status_is_written_as_text_in_the_status_cell(self) -> None:
        run_node(
            js_function("statusCell")
            + r"""
const diffActive=()=>true;
for(const status of ["added","removed","changed","unchanged"]){
  const html=statusCell({id:"R1",status});
  assert.ok(html.includes(`<span class="badge ${status}">${status}</span>`),html);
}
assert.ok(statusCell({id:"R1",status:"changed",moved:true}).includes("Order changed"));
assert.ok(!statusCell({id:"",status:"added"}).includes("badge"));
"""
        )


@NEEDS_NODE
class UnloadWarningTests(unittest.TestCase):
    def test_unsaved_changes_trigger_a_beforeunload_warning(self) -> None:
        start = JS.index('window.addEventListener("beforeunload"')
        handler = JS[start : JS.index("\n", start)]
        run_node(
            r"""
let handlers={};const window={addEventListener:(name,fn)=>{handlers[name]=fn;}};
const state={dirty:false};
"""
            + handler
            + r"""
const fire=()=>{const event={prevented:false,returnValue:undefined,preventDefault(){this.prevented=true;}};handlers.beforeunload(event);return event;};
let clean=fire();
assert.equal(clean.prevented,false);assert.equal(clean.returnValue,undefined);
state.dirty=true;
let dirty=fire();
assert.equal(dirty.prevented,true);assert.equal(dirty.returnValue,"");
"""
        )


if __name__ == "__main__":
    unittest.main()
