from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from reqtable.gui_page import SCRIPT, render_page


def script_of(page: str) -> str:
    found = re.search(r"<script>(.*)</script>", page, re.S)
    assert found is not None
    return found.group(1)


NODE = shutil.which("node")

RUNNER = """
const vm = require("vm");
const [script, setup, expression] = process.argv.slice(1);
const context = vm.createContext({ location: { hash: "" }, history: { state: null }, console, sessionStorage: null, localStorage: null, document: { getElementById: () => null }, setTimeout: () => 0, clearTimeout: () => {} });
const result = vm.runInContext(script + "\\n" + setup + "\\n;JSON.stringify(" + expression + ")", context);
process.stdout.write(result === undefined ? "null" : result);
"""


def evaluate(expression: str, setup: str = "") -> object:
    """Run the page script in node, without a DOM and without starting it, then `setup`, and return `expression` as JSON."""
    assert NODE is not None
    done = subprocess.run(
        [NODE, "-e", RUNNER, SCRIPT.replace("__TOKEN__", '"t"'), setup, expression],
        capture_output=True,
        text=True,
    )
    if done.returncode:
        raise AssertionError(done.stderr)
    return json.loads(done.stdout)


class PageTests(unittest.TestCase):
    def test_the_token_is_embedded_and_no_placeholder_is_left(self) -> None:
        page = render_page("abc-123")
        self.assertIn('const TOKEN = "abc-123";', page)
        self.assertNotRegex(page, r"__[A-Z]+__")

    def test_the_page_is_a_home_grid_and_a_wizard_not_three_columns(self) -> None:
        page = render_page("t")
        for gone in ('class="layout"', 'id="nav"', "renderNav", "renderIntro"):
            self.assertNotIn(gone, page)
        for route in ("#/task/", "#/journey/", "hashchange"):
            self.assertIn(route, page)

    @unittest.skipUnless(NODE, "node is not installed")
    def test_the_script_is_valid_javascript(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "page.js"
            path.write_text(script_of(render_page("t")), encoding="utf-8")
            done = subprocess.run(
                ["node", "--check", str(path)], capture_output=True, text=True
            )
        self.assertEqual(done.returncode, 0, done.stderr)


@unittest.skipUnless(NODE, "node is not installed")
class SaveScriptTests(unittest.TestCase):
    def saved(self, filename: str) -> object:
        """The text of the file the browser downloads when a script is saved."""
        setup = (
            "var saved = null; Blob = function (parts) { saved = parts.join(''); };"
            "URL = { createObjectURL: () => 'blob:x', revokeObjectURL: () => {} };"
            "document.body = { append: () => {} }; h = () => ({ click: () => {}, remove: () => {} });"
            f"saveScript({{ script: 'line\\n', filename: {json.dumps(filename)} }});"
        )
        return evaluate("saved", setup)

    def test_a_powershell_script_starts_with_a_byte_order_mark(self) -> None:
        # Windows PowerShell 5.1 reads a script without one in the ANSI code page, where part of a UTF-8 letter can
        # become a quote and end a value.
        self.assertEqual(self.saved("reqtable-workflow.ps1"), "\ufeffline\n")

    def test_an_sh_script_has_no_byte_order_mark(self) -> None:
        self.assertEqual(self.saved("reqtable-workflow.sh"), "line\n")


@unittest.skipUnless(NODE, "node is not installed")
class RouteTests(unittest.TestCase):
    def route_of(self, hash: str) -> object:
        return evaluate("parseRoute()", "location.hash = " + json.dumps(hash) + ";")

    def test_a_task_and_a_journey_step_are_read_from_the_hash(self) -> None:
        self.assertEqual(
            self.route_of("#/task/report/options"),
            {"kind": "task", "id": "report", "page": "options"},
        )
        self.assertEqual(
            self.route_of("#/journey/share/2"),
            {"kind": "journey", "jid": "share", "step": 2, "page": ""},
        )

    def test_a_malformed_escape_in_the_hash_goes_home(self) -> None:
        self.assertEqual(self.route_of("#/task/%E0%A4%A"), {"kind": "home"})
        self.assertEqual(self.route_of("#/task/100%"), {"kind": "home"})

    def back_from(self, previous: str) -> object:
        setup = (
            "const calls = []; route = () => calls.push('route');"
            "history.back = () => calls.push('back');"
            "history.replaceState = (s, t, url) => calls.push(url);"
            "history.state = { prev: " + json.dumps(previous) + " };"
            "goBack('#/task/report/files');"
        )
        return evaluate("calls", setup)

    def test_back_returns_to_the_page_before_instead_of_adding_a_history_entry(
        self,
    ) -> None:
        self.assertEqual(self.back_from("#/task/report/files"), ["back"])

    def test_back_replaces_the_entry_when_the_page_before_was_elsewhere(self) -> None:
        self.assertEqual(self.back_from("#/"), ["#/task/report/files", "route"])


STORAGE = (
    "const store = () => { const m = new Map(); return { getItem: (k) => m.has(k) ? m.get(k) : null, setItem: (k, v) => m.set(k, String(v)) }; };"
    "sessionStorage = store(); localStorage = store();"
)


@unittest.skipUnless(NODE, "node is not installed")
class ReloadTests(unittest.TestCase):
    def after_reload(self, before: str, expression: str) -> object:
        """Run `before`, save the session, start again from an empty state as a reload does, and read `expression`."""
        setup = (
            STORAGE
            + before
            + "; persistSession();"
            + "for (const k of SESSION_PARTS) state[k] = {}; restore();"
        )
        return evaluate(expression, setup)

    def test_a_guessed_id_column_is_still_known_as_a_guess_after_a_reload(
        self,
    ) -> None:
        found = self.after_reload(
            "state.values.report = { input: 'a.xlsx', id_column: 'Req ID' };"
            "state.autoId.report = 'Req ID'",
            "[state.values.report, state.autoId]",
        )
        self.assertEqual(
            found, [{"input": "a.xlsx", "id_column": "Req ID"}, {"report": "Req ID"}]
        )

    def test_a_run_result_is_still_there_after_a_reload(self) -> None:
        run = {
            "workflow": "report",
            "values": {"input": "a.csv"},
            "data": {"exit_code": 0},
            "added": True,
        }
        found = self.after_reload(
            "state.runs['task:report'] = " + json.dumps(run), "state.runs"
        )
        self.assertEqual(found, {"task:report": run})

    def test_the_mapping_builder_gets_its_roles_back_after_a_reload(self) -> None:
        found = self.after_reload(
            "mp.workbook = mp.book = 'book.xlsx';"
            "const s = newSource('table', 'Reqs', 'table on sheet A'); s.role = 'requirements';"
            "s.columns = [{ header: 'Req ID', action: 'map', to: 'ID', separator: '' }];"
            "mp.sources = [s, newSource('table', 'Notes', 'table on sheet B')]; mp.savePath = 'mine.json';"
            "keepDraft()",
            "(Object.assign(mp, { workbook: '', book: '', sources: [], savePath: '' }), openBook('book.xlsx'),"
            " [mp.sources.map((x) => [x.name, x.role, x.columns.map((c) => c.to)]), mp.savePath, mappingBlocker('tables')])",
        )
        self.assertEqual(found, [[["Reqs", "requirements", ["ID"]]], "mine.json", ""])

    def test_only_a_chosen_shell_survives_a_reload(self) -> None:
        begin = STORAGE + "state.shell = 'powershell';"
        self.assertEqual(
            evaluate(
                "state.shell",
                begin
                + "remember(); localStorage.setItem('reqtable.shell', 'sh'); restore()",
            ),
            "powershell",
        )
        self.assertEqual(
            evaluate(
                "state.shell",
                begin
                + "shellViews.length = 0; chooseShell('sh'); state.shell = 'powershell'; restore()",
            ),
            "sh",
        )

    def test_another_workbook_starts_from_a_fresh_list_of_tables(self) -> None:
        found = self.after_reload(
            "mp.workbook = mp.book = 'book.xlsx';"
            "const s = newSource('table', 'Reqs', 'table on sheet A'); s.role = 'requirements';"
            "mp.sources = [s]; keepDraft(); openBook('other.xlsx')",
            "[mp.sources, mappingBlocker('tables')]",
        )
        self.assertEqual(found, [[], "Say what at least one table holds"])


@unittest.skipUnless(NODE, "node is not installed")
class StoredRunTests(unittest.TestCase):
    def runs_after(self, change: str) -> object:
        setup = (
            "state.current = 'report';"
            "state.values = { report: { input: 'a.csv', output: 'r.html' }, compare: { old: 'a.csv' } };"
            "state.runs = {"
            " 'task:report': { workflow: 'report', values: { input: 'a.csv', output: 'r.html' }, data: {} },"
            " 'journey:share:1': { workflow: 'report', values: { input: 'a.csv', output: 'r.html' }, data: {} },"
            " 'task:compare': { workflow: 'compare', values: { old: 'x.csv' }, data: {} } };"
            + change
            + "; refreshPreview();"
        )
        return sorted(evaluate("Object.keys(state.runs)", setup))  # type: ignore[arg-type]

    def test_a_changed_option_drops_the_results_of_that_task_only(self) -> None:
        self.assertEqual(
            self.runs_after("state.values.report.output = 'other.html'"),
            ["task:compare"],
        )

    def test_a_field_that_is_merely_drawn_empty_keeps_the_result(self) -> None:
        self.assertEqual(
            self.runs_after(
                "state.values.report.waivers = []; state.values.report.title = ''"
            ),
            ["journey:share:1", "task:compare", "task:report"],
        )


@unittest.skipUnless(NODE, "node is not installed")
class AutoTitleTests(unittest.TestCase):
    SETUP = (
        "state.current = 'report';"
        "state.workflows = [{ id: 'report', table_inputs: ['input'], fields: [{ name: 'input' }, { name: 'title' }, { name: 'config' }] }];"
        "state.values = { report: {} }; state.rows = {};"
        "configTitles['titled.json'] = 'Their title'; configTitles['mapping.json'] = '';"
        "const pick = (name, value) => { state.values.report[name] = value; if (name === 'input' || name === 'config') syncAutoTitle(); };"
    )

    def title_after(self, steps: str) -> object:
        return evaluate("state.values.report.title", self.SETUP + steps)

    def test_the_title_follows_the_input_file_name(self) -> None:
        self.assertEqual(self.title_after("pick('input', 'data/Specs.xlsx');"), "Specs")
        self.assertEqual(
            self.title_after(
                "pick('input', 'data/Specs.xlsx'); pick('input', 'C:\\\\w\\\\Other.v2.csv');"
            ),
            "Other.v2",
        )

    def test_a_comparison_is_titled_older_vs_newer(self) -> None:
        setup = (
            "state.current = 'diff';"
            "state.workflows = [{ id: 'diff', table_inputs: ['old', 'new'], fields: [{ name: 'old' }, { name: 'new' }, { name: 'title' }] }];"
            "state.values = { diff: {} }; state.rows = {};"
            "const set = (name, value) => { state.values.diff[name] = value; syncAutoTitle(); };"
        )
        self.assertEqual(
            evaluate(
                "state.values.diff.title",
                setup + "set('new', 'B.xlsx');",
            ),
            "B",
        )
        self.assertEqual(
            evaluate(
                "state.values.diff.title",
                setup + "set('new', 'B.xlsx'); set('old', 'data/A.csv');",
            ),
            "A vs B",
        )

    def test_a_typed_title_is_never_replaced(self) -> None:
        self.assertEqual(
            self.title_after(
                "pick('input', 'a.csv'); state.values.report.title = 'Mine'; pick('input', 'b.csv'); pick('config', 'c.json');"
            ),
            "Mine",
        )

    def test_a_settings_file_with_its_own_title_clears_an_automatic_one(self) -> None:
        self.assertEqual(
            self.title_after("pick('input', 'a.csv'); pick('config', 'titled.json');"),
            "",
        )
        self.assertEqual(
            self.title_after("pick('config', 'titled.json'); pick('input', 'a.csv');"),
            "",
        )

    def test_a_settings_file_without_a_title_keeps_the_file_name(self) -> None:
        self.assertEqual(
            self.title_after("pick('input', 'a.csv'); pick('config', 'mapping.json');"),
            "a",
        )


@unittest.skipUnless(NODE, "node is not installed")
class ToggleTests(unittest.TestCase):
    def test_only_two_way_yes_no_options_become_checkboxes(self) -> None:
        self.assertEqual(
            evaluate(
                "[YES, ON_OFF, ODD].map((choices) => isToggle({ kind: 'flag', choices }))"
                ".concat(isToggle({ kind: 'choice', choices: YES }))",
                "const YES = [['', 'No'], ['on', 'Yes']];"
                "const ON_OFF = [['', 'Automatic'], ['on', 'Yes'], ['off', 'No']];"
                "const ODD = [['', 'No'], ['yes', 'Yes']];",
            ),
            [True, False, False, False],
        )


@unittest.skipUnless(NODE, "node is not installed")
class MappedWorkbookTests(unittest.TestCase):
    SETUP = (
        "const fields = [{ name: 'input', kind: 'open', required: true }, { name: 'config', kind: 'open' },"
        " { name: 'table', kind: 'table', xlsx_only: true }, { name: 'sheet', kind: 'sheet', xlsx_only: true },"
        " { name: 'header_row', kind: 'number', xlsx_only: true, requires: 'sheet' }, { name: 'id_column', kind: 'column' }];"
        "const w = { id: 'report', table_inputs: ['input'], fields, pages: [] };"
        "const page = { fields: fields.map((f) => f.name) };"
        "state.current = 'report'; state.workflows = [w];"
        "state.values = { report: { input: 'a.xlsx', sheet: '' } };"
        "state.lookups = freshLookups(); state.lookups.tablesLoaded = true;"
        "state.lookups.tables = [{ name: 'A', sheet: 'S' }, { name: 'B', sheet: 'S' }];"
    )

    def seen(self, setup: str = "") -> object:
        return evaluate(
            "[fields.map((f) => fieldHidden(f)), formBlocker(w, page)]",
            self.SETUP + setup,
        )

    def test_without_a_mapping_two_tables_make_the_user_choose(self) -> None:
        hidden, blocker = self.seen()
        self.assertEqual(hidden, [False, False, False, False, True, False])
        self.assertEqual(blocker, "Choose the table or sheet to read")

    def test_a_mapping_hides_the_table_choices_and_does_not_block_next(self) -> None:
        hidden, blocker = self.seen("state.lookups.configMaps = true;")
        self.assertEqual(hidden, [False, False, True, True, True, False])
        self.assertEqual(blocker, "")


@unittest.skipUnless(NODE, "node is not installed")
class NextTaskTests(unittest.TestCase):
    def test_the_next_task_starts_from_its_defaults_and_what_ran(self) -> None:
        setup = (
            "go = () => {};"
            "state.workflows = ["
            " { id: 'report', fields: [{ name: 'input' }], table_inputs: ['input'], pages: [{ id: 'files' }] },"
            " { id: 'compare', fields: [{ name: 'old' }, { name: 'new' }, { name: 'output', default: 'changes.html' }],"
            "   table_inputs: ['old', 'new'], pages: [{ id: 'files' }] } ];"
            "state.next = { report: [{ workflow: 'compare', carry: [['input', 'old']] }] };"
            "state.current = 'report';"
            "state.values = { report: { input: 'edited.csv' }, compare: { old: 'x.csv', new: 'y.csv', output: 'mine.html' } };"
            "state.autoId = { compare: 'ID' };"
            "state.runs = { 'task:report': { workflow: 'report', values: { input: 'ran.csv' }, data: {} } };"
            "startNext('compare');"
        )
        self.assertEqual(
            evaluate("[state.values.compare, state.autoId]", setup),
            [{"output": "changes.html", "old": "ran.csv"}, {}],
        )

    def test_a_preset_fills_a_field_of_the_next_task_and_skips_one_it_lacks(
        self,
    ) -> None:
        setup = (
            "go = () => {};"
            "state.workflows = ["
            " { id: 'make', fields: [{ name: 'output' }], table_inputs: [], pages: [{ id: 'options' }] },"
            " { id: 'edit', fields: [{ name: 'input' }, { name: 'traceability' }],"
            "   table_inputs: ['input'], pages: [{ id: 'files' }] } ];"
            "state.next = { make: [{ workflow: 'edit', carry: [['output', 'input']],"
            "   preset: [['traceability', 'on'], ['missing', 'x']] }] };"
            "state.current = 'make';"
            "state.values = { make: { output: 'new.csv' } };"
            "state.runs = { 'task:make': { workflow: 'make', values: { output: 'new.csv' }, data: {} } };"
            "startNext('edit');"
        )
        self.assertEqual(
            evaluate("state.values.edit", setup),
            {"input": "new.csv", "traceability": "on"},
        )


if __name__ == "__main__":
    unittest.main()


FAKE_DOM = """
class FakeNode {
  constructor(tag) { this.tag = tag; this.id = ""; this.children = []; this.attrs = {}; this.disabled = false; this.value = ""; }
  setAttribute(k, v) { this.attrs[k] = v; if (k === "id") this.id = v; }
  addEventListener() {}
  append(kid) { this.children.push(kid); }
  replaceChildren(...kids) { this.children = kids; }
  focus() {}
  contains() { return false; }
}
let root = null;
const find = (node, id) => node.id === id ? node : (node.children || []).map((k) => find(k, id)).find(Boolean) || null;
document = { getElementById: (id) => root && find(root, id), createElement: (tag) => new FakeNode(tag), activeElement: null };
"""


@unittest.skipUnless(NODE, "node is not installed")
class SaveMappingControlTests(unittest.TestCase):
    def test_redrawing_the_save_box_keeps_the_same_save_button(self) -> None:
        """A name field's change event redraws the box between mousedown and click; a replaced button never gets the click."""
        setup = (
            FAKE_DOM
            + "root = buildSaveBox(); drawSave(); const before = find(root, 'mp-savebtn');"
            "setSavePath('other.json'); const after = find(root, 'mp-savebtn');"
        )
        self.assertIs(evaluate("before !== null && before === after", setup), True)
