import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

from reqtable import html_report, trace_graph
from review_js_support import js_function

PACKAGE = Path(html_report.__file__).parent
KEY_LITERAL = re.compile(
    r"""(?:\.key|\bkey)\s*[!=]==?\s*"([^"]+)"|\.key\.toLocaleLowerCase\(\)===\"(.)\""""
)
KEY_LIST = re.compile(r"\[((?:\"[^\"]+\",?)+)\]\.includes\((?:event|e)\.key\)")
KEY_TABLE = re.compile(r"\{((?:\w+:[^,}]+,?)+)\}\[(?:event|e)\.key\]")


class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def help_text() -> str:
    start = html_report.TEMPLATE.index('<dialog id="keyboard-help"')
    end = html_report.TEMPLATE.index("</dialog>", start)
    markup = html_report.TEMPLATE[start:end].replace(
        "__TRACE_HELP__", trace_graph.GRAPH_HELP
    )
    parser = Text()
    parser.feed(markup)
    return re.sub(r"\s+", " ", "".join(parser.parts))


def between(source: str, start: str, end: str) -> str:
    first = source.index(start)
    return source[first : source.index(end, first)]


def handled_keys(source: str) -> set[str]:
    keys = {match[0] or match[1] for match in KEY_LITERAL.findall(source)}
    for found in KEY_LIST.findall(source):
        keys.update(re.findall(r'"([^"]+)"', found))
    for found in KEY_TABLE.findall(source):
        keys.update(re.findall(r"(\w+):", found))
    return keys


def read(name: str) -> str:
    return (PACKAGE / name).read_text(encoding="utf-8")


REPORT = read("html_report.py")
HANDLERS = {
    "grid keydown": (
        between(
            REPORT,
            'document.addEventListener("keydown",e=>{\n  const previousG',
            '$("#dismiss-status")',
        ),
        {
            "Escape": "Escape",
            "ArrowDown": "Down Arrow",
            "Enter": "Enter",
            "?": "Open this help",
            "/": "Focus the column’s filter",
            " ": "Ctrl+Space",
            "Home": "Home",
            "End": "End",
            "Tab": "Tab",
            "h": "H",
            "j": "J",
            "k": "K",
            "l": "L",
            "0": "0",
            "$": "$",
            "g": "First / last row",
            "i": "Edit the cell",
            "o": "Insert a requirement below",
            "c": "C starts editing the cell",
            "PageUp": "Page Up",
            "PageDown": "Page Down",
        },
    ),
    "spreadsheet row shortcuts": (
        js_function("handleSpreadsheetRowShortcut", REPORT),
        {
            "ArrowUp": "Alt/Option+Shift+Up",
            "ArrowDown": "Ctrl/Cmd+Shift+Down",
            "Backspace": "Ctrl/Cmd+Backspace",
            "Delete": "Ctrl/Cmd+Delete",
        },
    ),
    "cell editor": (
        between(
            REPORT,
            'document.addEventListener("keydown",event=>{const editor=',
            'startCellEdit(cell,{selection:event.key==="F2"',
        ),
        {
            "ArrowDown": "Down Arrow",
            "ArrowUp": "Down Arrow",
            "Tab": "Shift+Tab while editing",
            "Enter": "Ctrl/Cmd+Enter",
            "Escape": "Cancel an edit",
            "z": "Ctrl/Cmd+Z",
            "y": "Ctrl/Cmd+Y",
            "F2": "F2",
        },
    ),
    "cell actions menu": (
        between(
            REPORT,
            'tableBody.addEventListener("keydown"',
            "tableContextMenu.addEventListener",
        ),
        {"ContextMenu": "Menu key", "F10": "Shift+F10"},
    ),
    "column headings": (
        between(
            read("columns.py"), 'headRow.addEventListener("keydown"', "let headerDrag"
        ),
        {"ArrowLeft": "Ctrl+Shift+Left", "ArrowRight": "Ctrl+Shift+Right"},
    ),
    "trace map": (
        between(
            read("trace_graph.py"),
            'root.addEventListener("keydown"',
            "new ResizeObserver",
        ),
        {
            "ArrowLeft": "Arrow keys",
            "ArrowRight": "Arrow keys",
            "ArrowUp": "Arrow keys",
            "ArrowDown": "Arrow keys",
            "Enter": "Focus the map",
            " ": "Space",
            "ContextMenu": "Menu key",
            "F10": "Shift+F10",
            "+": "+",
            "=": "=",
            "-": "-",
            "0": "fit the map",
            "Escape": "Escape",
            "/": "Find on map",
        },
    ),
}
CLIPBOARD = {"copy": "Ctrl/Cmd+C", "paste": "Ctrl/Cmd+V"}
SELECTION = ("Shift+Arrow", "Ctrl+Space")
HEADING_RESIZE = ("Shift+Left", "Shift+Right")


class KeyboardHelpTests(unittest.TestCase):
    def test_every_key_a_handler_accepts_appears_in_the_help(self):
        text = help_text()
        for name, (source, documented) in HANDLERS.items():
            with self.subTest(handler=name):
                self.assertEqual(
                    handled_keys(source) - documented.keys(),
                    set(),
                    f"{name} handles a key with no help; add it to the help dialog and to HANDLERS",
                )
                self.assertEqual(
                    documented.keys() - handled_keys(source),
                    set(),
                    f"{name} no longer handles a key listed in HANDLERS",
                )
                for key, phrase in documented.items():
                    self.assertIn(phrase, text, f"help omits {key!r} ({name})")

    def test_clipboard_selection_and_heading_shortcuts_appear_in_the_help(self):
        text = help_text()
        for event, phrase in CLIPBOARD.items():
            self.assertIn(f'tableBody.addEventListener("{event}"', REPORT)
            self.assertIn(phrase, text)
        for phrase in SELECTION + HEADING_RESIZE:
            self.assertIn(phrase, text)

    def test_c_says_when_it_opens_comments(self):
        self.assertIn("Develop Spreadsheet mode C starts editing the cell", help_text())


if __name__ == "__main__":
    unittest.main()
