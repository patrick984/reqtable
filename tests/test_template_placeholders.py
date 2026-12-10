from __future__ import annotations

import re

from reqtable.core import build_report_data, load_config, read_csv_table
from reqtable.html_report import TEMPLATE, render_report
from reqtable.theme import ICONS
from tests.test_core import TempFiles

PLACEHOLDERS = sorted(set(re.findall(r"__[A-Z_]+__", TEMPLATE)) | set(ICONS))


class TemplatePlaceholderTests(TempFiles):
    def report(self, text: str) -> str:
        config = load_config(None, {"id_column": "ID", "title": f"Plan {text} v2"})
        path = self.write("input.csv", f"ID,Text\nR1,Shall print {text} literally.\n")
        table = read_csv_table(str(path), config)
        return render_report(build_report_data(table, config, "report.html"))

    def test_placeholder_names_in_user_text_stay_literal(self) -> None:
        text = " ".join(PLACEHOLDERS)
        report = self.report(text)
        self.assertIn(f"<title>Plan {text} v2</title>", report)
        self.assertIn(f"Shall print {text} literally.", report)

    def test_placeholder_names_do_not_change_report_size(self) -> None:
        text = " ".join(PLACEHOLDERS)
        neutral = text.replace("__", "..")
        self.assertEqual(len(self.report(text)), len(self.report(neutral)))

    def test_each_placeholder_alone_stays_literal(self) -> None:
        for name in PLACEHOLDERS:
            with self.subTest(name=name):
                report = self.report(name)
                self.assertIn(f"<title>Plan {name} v2</title>", report)
                self.assertIn(f"Shall print {name} literally.", report)
