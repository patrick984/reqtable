from __future__ import annotations

import shutil
import subprocess
import unittest
from pathlib import Path

from tests.generator_support import CliCase

NODE = shutil.which("node")
WORKSPACE_DOM = Path(__file__).with_name("workspace_dom.js")
CSV = 'ID,Name,Note\nR1,Name 1,a\nR2,"Name 2  ",b\nR3,Name 3,c\n'

PROBE_HEAD = r"""
const row=id=>state.currentRows.find(r=>r.ID===id);
const editor=(id,column,text)=>{
  const cell=new El("cell");
  cell.dataset.rowIndex="0";cell.dataset.columnIndex="1";
  const form=new El("form");
  form.dataset.rowId=id;form.dataset.column=column;
  const textarea=new El("textarea");textarea.value=text;
  form.querySelector=selector=>selector==="textarea"?textarea:null;
  form.closest=()=>cell;
  state.editingCell={rid:id,column};
  return form;
};
const columns=()=>visibleColumns().map(column=>column.name);
const paste=(text,at)=>{
  state.focus={row:at.row,column:columns().indexOf(at.column)};
  rangeSelection=null;
  applyPasteText(text);
};
const clean=()=>{
  assert.equal(state.undo.length,0,"no undo step");
  assert.equal(state.dirty,false,"report stays clean");
  assert.equal(state.requirementsDirty,false);
};
assert.equal(row("R2").Name,"Name 2  ","the fixture keeps trailing spaces");
"""

PROBES = {
    "commit_untouched": r"""
applyCellEdit(editor("R2","Name","Name 2  "));
assert.equal(row("R2").Name,"Name 2  ");
clean();
""",
    "commit_untouched_crlf": r"""
row("R2").Note="one\r\ntwo\r\n";
state.savedRows=cloneRecords(state.currentRows);
applyCellEdit(editor("R2","Note","one\ntwo\n"));
assert.equal(row("R2").Note,"one\r\ntwo\r\n");
clean();
""",
    "real_edit_still_trims": r"""
applyCellEdit(editor("R2","Name","Renamed  \n"));
assert.equal(row("R2").Name,"Renamed");
assert.equal(state.undo.length,1);
assert.equal(state.dirty,true);
undoEdit();
assert.equal(row("R2").Name,"Name 2  ");
assert.equal(state.dirty,false,"undo returns to the saved state");
""",
    "added_trailing_space_is_not_a_change": r"""
applyCellEdit(editor("R1","Name","Name 1   "));
assert.equal(row("R1").Name,"Name 1");
clean();
""",
    "paste_same_value": r"""
paste("Name 2  ",{row:1,column:"Name"});
assert.equal(row("R2").Name,"Name 2  ");
clean();
""",
    "paste_spreadsheet_cell_with_trailing_newline": r"""
paste("Name 2  \r\n",{row:1,column:"Name"});
assert.equal(row("R2").Name,"Name 2  ");
clean();
paste('"Name 9  \n"\n',{row:0,column:"Name"});
assert.equal(row("R1").Name,"Name 9");
assert.equal(state.undo.length,1);
""",
    "paste_into_several_cells": r"""
paste("Name 1\tz  \nName 2  \tb\nNew 3 \t\n",{row:0,column:"Name"});
assert.equal(row("R1").Name,"Name 1");
assert.equal(row("R1").Note,"z");
assert.equal(row("R2").Name,"Name 2  ","unchanged cell keeps its spaces");
assert.equal(row("R3").Name,"New 3");
assert.equal(row("R3").Note,"");
assert.equal(state.undo.length,1,"one undo step for the whole paste");
undoEdit();
assert.deepEqual(state.currentRows,state.savedRows);
assert.equal(state.dirty,false);
""",
}


@unittest.skipUnless(NODE, "Node is needed to exercise the report's JavaScript")
class EditNoTrimTests(CliCase):
    def run_probe(self, name: str) -> None:
        source = self.write("a.csv", CSV)
        config = self.config(document_mode="develop")
        result = self.generate(source, "--id-column", "ID", "-c", config)
        self.assertEqual(result.code, 0, result.stderr)
        script = self.write("probe.js", PROBE_HEAD + PROBES[name])
        completed = subprocess.run(
            [NODE, str(WORKSPACE_DOM), str(self.root / "out.html"), str(script)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_commit_without_typing_changes_nothing(self) -> None:
        self.run_probe("commit_untouched")

    def test_commit_without_typing_keeps_crlf_values(self) -> None:
        self.run_probe("commit_untouched_crlf")

    def test_a_real_edit_still_drops_trailing_whitespace(self) -> None:
        self.run_probe("real_edit_still_trims")

    def test_typing_only_a_trailing_space_is_not_a_change(self) -> None:
        self.run_probe("added_trailing_space_is_not_a_change")

    def test_pasting_the_same_value_changes_nothing(self) -> None:
        self.run_probe("paste_same_value")

    def test_paste_of_a_spreadsheet_cell_with_a_trailing_newline(self) -> None:
        self.run_probe("paste_spreadsheet_cell_with_trailing_newline")

    def test_paste_into_several_cells_changes_only_the_changed_ones(self) -> None:
        self.run_probe("paste_into_several_cells")


if __name__ == "__main__":
    unittest.main()
