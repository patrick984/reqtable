import unittest
from pathlib import Path
import tempfile

from test_gui_server import ServerTestCase
from test_xlsx import run_cli, synthetic_workbook


class ExplainRecordCliTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, name: str, text: str) -> str:
        path = self.root / name
        path.write_text(text, encoding="utf-8", newline="")
        return str(path)

    def explain(self, old: str, new: str, record: str, *extra: str):
        return run_cli(
            "--old",
            old,
            "--new",
            new,
            "--id-column",
            "ID",
            "--explain-record",
            record,
            *extra,
        )

    def test_an_id_that_differs_only_by_padding_is_the_same_record(self):
        old = self.write("old.csv", "ID,Text\n R1 ,Same\nR2,b\n")
        new = self.write("new.csv", "ID,Text\nR1,Same\nR2,b\n")
        code, out, err = self.explain(old, new, "R1")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("R1 is the same in both files.", err)

    def test_a_workbook_cell_that_looks_the_same_names_the_hidden_character(self):
        book = self.root / "new.xlsx"
        synthetic_workbook(book, date1904=False)
        old = self.write(
            "old.csv",
            "ID,Text,When\nR1,Rich text,1900-01-01\nR2,,2023-03-15T18:00:00\n",
        )
        code, out, _ = self.explain(old, str(book), "R1", "--sheet", "Data")
        self.assertEqual(code, 0)
        self.assertEqual(out, "Text\tRich<U+00A0 NO-BREAK SPACE>text\tRich text\n")
        code, out, err = self.explain(old, str(book), "R2", "--sheet", "Data")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("R2 is the same in both files.", err)

    def test_trailing_line_breaks_are_named_and_a_long_value_is_cut_to_the_change(self):
        text = "The report reads one record per row and uses the delimiter to separate fields."
        old = self.write("old.csv", f"ID,Definition,Name\nT1,{text},CSV\n")
        new = self.write("new.csv", f'ID,Definition,Name\nT1,"{text}\n\n",CSV\n')
        code, out, _ = self.explain(old, new, "T1")
        self.assertEqual(code, 0)
        self.assertEqual(
            out,
            "Definition\t…delimiter to separate fields.\t"
            "…delimiter to separate fields.<U+000A LINE FEED><U+000A LINE FEED>\n",
        )

    def test_a_missing_record_and_an_output_file_are_errors(self):
        old = self.write("old.csv", "ID,Text\nR1,a\n")
        new = self.write("new.csv", "ID,Text\nR1,b\n")
        code, _, err = self.explain(old, new, "R9")
        self.assertEqual(code, 3)
        self.assertIn("R9 is not in", err)
        code, _, err = self.explain(old, new, "R1", "-o", str(self.root / "r.html"))
        self.assertEqual(code, 2)
        self.assertIn("--explain-record", err)


class ExplainRecordGuiTests(ServerTestCase):
    def test_the_workflow_runs_the_command_and_returns_the_changed_cells(self):
        (self.root / "new.csv").write_text(
            "ID,Text\nR1,Hello there\nR2,World\n", encoding="utf-8"
        )
        (self.root / "reqs.csv").write_text(
            "ID,Text\nR1,Hello there\nR2,World\n", encoding="utf-8"
        )
        values = {
            "old": "reqs.csv",
            "new": "new.csv",
            "id_column": "ID",
            "record": "R1",
        }
        status, result = self.post(
            "/api/run", {"workflow": "explain_record", "values": values}
        )
        self.assertEqual((status, result["exit_code"]), (200, 0), result)
        self.assertEqual(
            result["stdout"], "Text\tHello there\tHello<U+00A0 NO-BREAK SPACE>there\n"
        )
