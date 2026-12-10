"""Offline guarantees: no declared dependencies, no non-stdlib imports, and
generated HTML that loads nothing from the network."""

from __future__ import annotations

import ast
import re
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

from reqtable.cli import main as reqtable
from reqtable.gui_page import render_page

ROOT = Path(__file__).resolve().parent.parent
UAT = [str(ROOT / "requirements-uat.csv"), "--id-column", "ID", "--traceability"]
EXAMPLES = ROOT / "examples"
REPORTS = {
    "uat-review.html": UAT,
    "uat-develop.html": [*UAT, "--document-mode", "develop"],
    "diff.html": [
        "--old",
        str(EXAMPLES / "requirements-old.csv"),
        "--new",
        str(EXAMPLES / "requirements-new.csv"),
        "-c",
        str(EXAMPLES / "config.json"),
    ],
}

# Attributes the browser fetches without a click, and the tags they are
# restricted to (None means any tag). This covers iframe/embed (src) and
# object (data) too.
LOADING_ATTRS = {
    "src": None,
    "srcset": None,
    "poster": None,
    "data": None,
    "href": {"link"},
    "action": {"form"},
}
EXTERNAL_URL = re.compile(r"^\s*(?:https?:|wss?:|//)", re.IGNORECASE)
EXTERNAL_IN_CODE = re.compile(r"(?:https?|wss?)://", re.IGNORECASE)


class ExternalLoadScanner(HTMLParser):
    """Collects places where an HTML document would load a remote resource."""

    def __init__(self) -> None:
        super().__init__()
        self.problems: list[str] = []
        self._code_tag: str | None = None

    def _flag(self, what: str) -> None:
        self.problems.append(f"line {self.getpos()[0]}: {what}")

    def handle_starttag(self, tag, attrs):
        attrs = {name: value or "" for name, value in attrs}
        for name, tags in LOADING_ATTRS.items():
            value = attrs.get(name)
            if value is None or (tags and tag not in tags):
                continue
            candidates = value.split(",") if name == "srcset" else [value]
            if any(EXTERNAL_URL.match(c) for c in candidates):
                self._flag(f"<{tag} {name}={value!r}>")
        if tag == "meta" and attrs.get("http-equiv", "").lower() == "refresh":
            if EXTERNAL_IN_CODE.search(attrs.get("content", "")):
                self._flag(f"<meta refresh {attrs['content']!r}>")
        if EXTERNAL_IN_CODE.search(attrs.get("style", "")):
            self._flag(f"<{tag} style={attrs['style']!r}>")
        if tag == "style" or (
            tag == "script" and attrs.get("type", "").lower() != "application/json"
        ):
            self._code_tag = tag

    def handle_endtag(self, tag):
        if tag == self._code_tag:
            self._code_tag = None

    def handle_data(self, data):
        if self._code_tag:
            for match in EXTERNAL_IN_CODE.finditer(data):
                self._flag(f"<{self._code_tag}> text: {data[match.start() :][:60]!r}")


def external_loads(html: str) -> list[str]:
    scanner = ExternalLoadScanner()
    scanner.feed(html)
    scanner.close()
    return scanner.problems


class OfflineTests(unittest.TestCase):
    def test_no_declared_dependencies(self):
        project = []
        in_project = False
        for line in (ROOT / "pyproject.toml").read_text("utf-8").splitlines():
            if line.startswith("["):
                in_project = line.strip() == "[project]"
            elif in_project:
                project.append(line.strip())
        self.assertIn("dependencies = []", project)
        self.assertEqual(
            [line for line in project if re.match(r"(optional-)?dependencies\b", line)],
            ["dependencies = []"],
        )
        text = (ROOT / "pyproject.toml").read_text("utf-8")
        self.assertNotIn("[project.optional-dependencies]", text)

    def test_package_imports_only_stdlib(self):
        allowed = set(sys.stdlib_module_names) | {"reqtable"}
        offenders = []
        for path in sorted((ROOT / "reqtable").rglob("*.py")):
            for node in ast.walk(ast.parse(path.read_text("utf-8"), str(path))):
                if isinstance(node, ast.Import):
                    modules = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    modules = [node.module or ""]
                else:
                    continue
                for module in modules:
                    if module.split(".")[0] not in allowed:
                        offenders.append(
                            f"{path.relative_to(ROOT)}:{node.lineno} {module}"
                        )
        self.assertEqual(offenders, [], "non-stdlib imports")

    def test_reports_load_nothing_external(self):
        pages = {"gui page": render_page("token")}
        with tempfile.TemporaryDirectory() as tmp:
            for name, args in REPORTS.items():
                output = Path(tmp) / name
                self.assertEqual(reqtable([*args, "-o", str(output)]), 0, name)
                pages[name] = output.read_text("utf-8")
        for name, html in pages.items():
            with self.subTest(name):
                self.assertEqual(external_loads(html), [])

    def test_scanner_flags_external_loads(self):
        for html in (
            '<script src="https://cdn.example/x.js"></script>',
            '<img src="//cdn.example/x.png">',
            '<link rel="stylesheet" href="http://cdn.example/x.css">',
            '<form action="https://example.com/post"></form>',
            '<iframe src="https://example.com"></iframe>',
            '<meta http-equiv="refresh" content="0; url=https://example.com">',
            "<style>@import url(https://cdn.example/x.css);</style>",
            "<script>fetch('https://example.com/api')</script>",
            "<script>new WebSocket('wss://example.com')</script>",
        ):
            with self.subTest(html):
                self.assertTrue(external_loads(html))

    def test_scanner_allows_links_and_data_blocks(self):
        html = (
            '<a href="https://example.com">docs</a>'
            '<script type="application/json">{"u": "https://example.com"}</script>'
            '<img src="data:image/png;base64,AAAA">'
        )
        self.assertEqual(external_loads(html), [])


if __name__ == "__main__":
    unittest.main()
