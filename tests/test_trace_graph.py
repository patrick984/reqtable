from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

from reqtable.core import load_config, read_csv_table
from reqtable.traceability import TRACE_MODEL_JS

UAT_CSV = Path(__file__).resolve().parent.parent / "requirements-uat.csv"


def uat_rows():
    config = load_config(None, {"id_column": "ID", "traceability": True})
    table = read_csv_table(str(UAT_CSV), config)
    return [
        dict(zip(table.headers, row)) if isinstance(row, list) else row
        for row in table.rows
    ]


HELPERS = r"""
const build=rows=>buildTraceIndex(rows,row=>String(row.ID??"").trim(),{idColumn:"ID"});
"""


@unittest.skipUnless(
    shutil.which("node"), "Node is needed to exercise the report's JavaScript"
)
class TraceMapModelTests(unittest.TestCase):
    def run_js(self, assertions, rows=None):
        prefix = f"const uat={json.dumps(rows)};\n" if rows is not None else ""
        subprocess.run(
            ["node"],
            input='const assert=require("node:assert/strict");\n'
            + prefix
            + TRACE_MODEL_JS
            + HELPERS
            + assertions,
            text=True,
            check=True,
        )

    def test_every_trace_field_is_drawn_or_places_records_in_bands(self):
        self.run_js(r"""
const classified=[...Object.keys(mapFields),...mapMembershipFields];
assert.deepEqual(Object.keys(traceFields).filter(field=>!classified.includes(field)),[]);
assert.equal(new Set(classified).size,classified.length);
for(const field of Object.keys(mapFields))assert.ok(field in traceLinkLabels,field);
""")

    def test_actions_follow_the_trace_fields_each_type_can_set(self):
        self.run_js(r"""
const labels=(type,develop)=>mapActions({type},develop).map(action=>action.label);
const common=["Focus here","Links","Show in grid","Expand upstream","Expand downstream"];
for(const type of Object.keys(mapLanes))assert.deepEqual(labels(type,false),common);
assert.deepEqual(labels("Requirement",true),[...common,"Allocate to…","Set owner…","Link parent requirement…",
  "Link need or source…","Link test…","Add child requirement…"]);
assert.deepEqual(labels("Test",true),[...common,"Set test plan…"]);
assert.deepEqual(labels("Need",true),[...common,"Link need or source…"]);
assert.deepEqual(labels("Change request",true),[...common,"Link affected record…"]);
assert.deepEqual(labels("Source",true),common);
for(const type of Object.keys(mapLanes)){
  for(const action of mapActions({type},true).filter(action=>action.id==="link"))assert.ok(traceFields[action.field].from.includes(type));
}
""")

    def test_map_view_shows_scope_map_filters_and_links(self):
        self.run_js(r"""
const bar=options=>workspaceControls({view:"map",develop:true,systemScope:true,modes:false,matrix:false,system:"",glossaryKind:"terms",...options});
assert.deepEqual(bar({}),["trace-scope","trace-map-filters","trace-selected-links"]);
assert.deepEqual(bar({system:"SYS"}),["trace-scope","trace-descendants","trace-map-filters","trace-selected-links"]);
""")


if __name__ == "__main__":
    unittest.main()
