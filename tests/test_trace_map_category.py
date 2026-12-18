from __future__ import annotations

import shutil
import subprocess
import unittest
from pathlib import Path

from tests.generator_support import CliCase

NODE = shutil.which("node")
WORKSPACE_DOM = Path(__file__).with_name("workspace_dom.js")
CSV = (
    "ID,Type,Name,Category,Derived from,Requirement\n"
    "REQ-1,Requirement,,Safety,,First.\n"
    "REQ-2,Requirement,,Safety,REQ-1,Second.\n"
    "REQ-3,Requirement,,Other,REQ-1,Third.\n"
)

PROBE_HEAD = r"""
const category=__get("#trace-map-category");
const options=()=>[...category.innerHTML.matchAll(/<option value="([^"]*)"/g)].map(m=>m[1]);
const edit=(id,value)=>{
  const cell=new El("cell");
  cell.dataset.rowIndex="0";cell.dataset.columnIndex="0";
  const form=new El("form");
  form.dataset.rowId=id;form.dataset.column="Category";
  const textarea=new El("textarea");textarea.value=value;
  form.querySelector=selector=>selector==="textarea"?textarea:null;
  form.closest=()=>cell;
  state.editingCell={rid:id,column:"Category"};
  applyCellEdit(form);
};
const heads=__get("#trace-map .map-head-labels"),headEls=[];
Object.defineProperty(heads,"children",{set(){},get:()=>new Proxy([],{get:(_,i)=>headEls[i]??=new El("head")})});
const cards=()=>__get("#trace-map .map-cards").children.map(card=>card.dataset.node).sort();
const choose=value=>{category.value=value;category.dispatch("change");};
const tab=new El("button");
tab.dataset.traceView="map";
tab.closest=()=>tab;
trace.syncSelection("REQ-1");
__get("#trace-views").dispatch("click",{target:tab});
"""


@unittest.skipUnless(NODE, "Node is needed to exercise the report's JavaScript")
class TraceMapCategoryTests(CliCase):
    def run_probe(self, probe: str) -> None:
        source = self.write("a.csv", CSV)
        result = self.generate(source, "--id-column", "ID", "--traceability")
        self.assertEqual(result.code, 0, result.stderr)
        script = self.write("probe.js", PROBE_HEAD + probe)
        completed = subprocess.run(
            [NODE, str(WORKSPACE_DOM), str(self.root / "out.html"), str(script)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_an_edited_category_replaces_its_old_name_in_the_filter(self) -> None:
        self.run_probe(r"""
edit("REQ-3","Brand New");
assert.deepEqual(options(),["","Brand New","Safety"]);
""")

    def test_an_edited_category_moves_the_row_in_and_out_of_the_filter(self) -> None:
        self.run_probe(r"""
choose("Safety");
assert.deepEqual(cards(),["REQ-1","REQ-2"]);
edit("REQ-3","Safety");
assert.deepEqual(cards(),["REQ-1","REQ-2","REQ-3"]);
edit("REQ-2","Other");
assert.deepEqual(cards(),["REQ-1","REQ-3"]);
""")

    def test_a_selected_category_that_no_longer_exists_clears_the_filter(self) -> None:
        self.run_probe(r"""
choose("Safety");
edit("REQ-1","Brand New");
edit("REQ-2","Brand New");
assert.deepEqual(options(),["","Brand New","Other"]);
assert.equal(category.value,"");
assert.deepEqual(cards(),["REQ-1","REQ-2","REQ-3"]);
""")
