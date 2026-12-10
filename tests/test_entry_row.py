from __future__ import annotations

import shutil
import subprocess
import unittest

from reqtable.html_report import JS

RENDER_CELL_JS = JS[
    JS.index("function renderCell(") : JS.index("function firstDataColumn(")
]

PRELUDE = r"""
const assert=require("node:assert/strict");
const grid={comments:new Map()},state={editingCell:null},savedRowIndex=new Map();
const commentKey=(id,column)=>`${id}\u0000${column}`,diffActive=()=>false,developMode=()=>true;
const escapeHtml=s=>String(s),plural=(n,word)=>`${n} ${word}s`;
const entry=columns=>({id:"",cells:Object.fromEntries(columns.map(name=>[name,{old:null,new:""}]))});
const hinted=(columns,name)=>renderCell(entry(columns),{name,label:name}).includes("entry-hint");
"""


@unittest.skipUnless(
    shutil.which("node"), "Node is needed to exercise the report's JavaScript"
)
class EntryRowTests(unittest.TestCase):
    def run_js(self, assertions: str) -> None:
        subprocess.run(
            ["node"],
            input=PRELUDE + RENDER_CELL_JS + "\n" + assertions,
            text=True,
            check=True,
        )

    def test_typing_hint_follows_the_quality_requirement_column(self):
        self.run_js(r"""
const data={meta:{idColumn:"ID"},source:{new:{headers:["ID","Requirement Text","Notes"]}},options:{}};
let requirementColumn="Requirement Text";
assert.equal(hinted(["ID","Requirement Text","Notes"],"Requirement Text"),true);
assert.equal(hinted(["ID","Requirement Text","Notes"],"Notes"),false);
requirementColumn="Notes";
assert.equal(hinted(["ID","Requirement Text","Notes"],"Notes"),true);
assert.equal(hinted(["ID","Requirement Text","Notes"],"Requirement Text"),false);
""")


if __name__ == "__main__":
    unittest.main()
