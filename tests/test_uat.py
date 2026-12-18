"""The UAT walkthrough: every checklist section has fixtures, a built run holds
them and loads nothing external, and the results file is written correctly."""

from __future__ import annotations

import contextlib
import io
import json
import re
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path

import uat
from review_js_support import NEEDS_NODE, js_function, run_node
from test_offline import external_loads

SECTIONS = uat.parse_checklist(uat.CHECKLIST.read_text(encoding="utf-8"))


class RegistryTests(unittest.TestCase):
    def test_every_section_has_fixtures_and_every_entry_names_a_section(self):
        uat.check_registry(SECTIONS)
        self.assertEqual({section.title for section in SECTIONS}, set(uat.FIXTURES))

    def test_mismatches_are_named(self):
        with self.assertRaisesRegex(ValueError, "no FIXTURES entry.*Not a section"):
            uat.check_registry(SECTIONS + (uat.Section("Not a section", "", ()),))
        with self.assertRaisesRegex(ValueError, "names no checklist section.*Snapshot"):
            uat.check_registry(SECTIONS[1:])

    def test_steps_are_numbered_from_one_without_gaps(self):
        for section in SECTIONS:
            numbers = [step.number for step in section.steps]
            self.assertEqual(numbers, list(range(1, len(numbers) + 1)), section.title)

    def test_step_text_keeps_indented_code_blocks(self):
        extract = SECTIONS[2].steps[14]
        self.assertIn("```sh\npython reqtable.pyz --extract-comments", extract.text)


class MarkdownTests(unittest.TestCase):
    def test_escapes_html_and_renders_what_the_checklist_uses(self):
        out = uat.render_markdown(
            "Use `<b>` and **bold** with [guide](../traceability.md).\n\n"
            "```sh\necho <script>\n```"
        )
        self.assertNotIn("<script>", out)
        self.assertNotIn("<b>", out)
        self.assertIn("<code>&lt;b&gt;</code>", out)
        self.assertIn("<strong>bold</strong>", out)
        self.assertIn("<pre><code>echo &lt;script&gt;</code></pre>", out)

    def test_relative_links_point_at_the_runs_copy_of_docs(self):
        out = uat.render_markdown("[guide](../traceability.md)")
        self.assertIn('href="docs/traceability.md"', out)

    def test_unsafe_links_are_not_links(self):
        out = uat.render_markdown("[x](javascript:alert(1)) [y](../../../etc/passwd)")
        self.assertNotIn("<a ", out)

    def test_double_backtick_code_may_contain_a_backtick(self):
        self.assertIn("<code>and `ET`</code>", uat.render_markdown("``and `ET` ``"))


class RunTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.folder = Path(cls.tmp.name) / "run"
        started = time.monotonic()
        cls.page = uat.build_run(cls.folder, SECTIONS)
        cls.seconds = time.monotonic() - started
        cls.html = cls.page.read_text(encoding="utf-8")

    def test_every_fixture_exists(self):
        for title, fixtures in uat.FIXTURES.items():
            for fixture in fixtures:
                with self.subTest(title=title, fixture=fixture.label):
                    path = self.folder / fixture.path
                    self.assertTrue(path.is_file(), fixture.path)
                    self.assertGreater(path.stat().st_size, 0)

    def test_fixture_reports_hold_what_the_steps_need(self):
        text = lambda name: (self.folder / name).read_text(encoding="utf-8")
        self.assertEqual(text("big.csv").count("\n"), 5001)
        self.assertIn("Develop", text("quality-develop.html"))
        self.assertEqual(
            sorted(p.name for p in (self.folder / "gates" / "baselines").iterdir()),
            ["PDR", "SRR"],
        )

    def test_page_embeds_every_step_and_fixture(self):
        match = re.search(
            r'<script type="application/json" id="uat-data">(.*?)</script>',
            self.html,
            re.DOTALL,
        )
        data = json.loads(match[1])
        self.assertEqual(
            [s["title"] for s in data["sections"]], [s.title for s in SECTIONS]
        )
        for section, built in zip(SECTIONS, data["sections"]):
            self.assertEqual(
                [s["number"] for s in built["steps"]],
                [s.number for s in section.steps],
            )
            self.assertEqual(
                [f["path"] for f in built["fixtures"]],
                [f.path for f in uat.FIXTURES[section.title]],
            )

    def test_page_loads_nothing_external(self):
        self.assertEqual(external_loads(self.html), [])

    def test_server_serves_the_page_reports_and_doc_links_on_localhost(self):
        with contextlib.redirect_stdout(io.StringIO()):
            server = uat.open_server(self.folder)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        base = f"http://127.0.0.1:{server.server_address[1]}/"
        links = re.findall(r'href=\\"(docs/[^"\\]+)\\"', self.html)
        self.assertIn("docs/traceability.md", links)
        for path in ["", "requirements-uat.html", "gates/pdr.html", *links]:
            with self.subTest(path=path):
                with urllib.request.urlopen(base + path) as response:
                    self.assertEqual(response.status, 200)
                    self.assertTrue(response.read())

    def test_build_time_is_reasonable(self):
        self.assertLess(self.seconds, 60, f"build took {self.seconds:.1f}s")


@NEEDS_NODE
class ResultsTests(unittest.TestCase):
    DATA = {
        "version": "1.2.3",
        "commit": "abc1234",
        "dirty": True,
        "sections": [
            {
                "title": "One",
                "steps": [
                    {"number": 1, "first": "Open it"},
                    {"number": 2, "first": "Close it"},
                ],
            },
            {"title": "Two", "steps": [{"number": 1, "first": "Look"}]},
        ],
    }
    RESULTS = {
        "One#1": {"status": "pass", "note": ""},
        "One#2": {"status": "fail", "note": "Broke | badly\nsecond line"},
    }

    def markdown(self, results, dirty=True):
        code = (
            js_function("resultsMarkdown", uat.JS)
            + f"\nprocess.stdout.write(resultsMarkdown("
            f"{json.dumps({**self.DATA, 'dirty': dirty})},"
            f"{json.dumps(results)},'2026-12-18','Agent/1'));"
        )
        return run_node(code)

    def test_counts_groups_and_table(self):
        out = self.markdown(self.RESULTS)
        self.assertIn(
            "# UAT run: reqtable 1.2.3 (abc1234 + uncommitted changes), 2026-12-18", out
        )
        self.assertIn("3 steps: 1 PASS, 1 FAIL, 0 SKIP, 1 not checked.", out)
        fail = out.split("## FAIL")[1].split("## SKIP")[0]
        self.assertIn("- One, step 2: Close it", fail)
        self.assertIn("  Note: Broke | badly\n  second line", fail)
        self.assertIn("- Two, step 1: Look", out.split("## Not checked")[1])
        self.assertIn("| One | 2 | FAIL | Broke \\| badly<br>second line |", out)
        self.assertIn("| Two | 1 | not checked |  |", out)

    def test_clean_tree_and_empty_results(self):
        out = self.markdown({}, dirty=False)
        self.assertIn("(abc1234), 2026-12-18", out)
        self.assertIn("3 steps: 0 PASS, 0 FAIL, 0 SKIP, 3 not checked.", out)
        self.assertIn("## FAIL\n\nNone.", out)


if __name__ == "__main__":
    unittest.main()
