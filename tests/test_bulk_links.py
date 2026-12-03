import shutil
import subprocess
import unittest

from reqtable.bulk_links import BULK_LINKS_MODEL_JS
from reqtable.traceability import TRACE_MODEL_JS

ROWS = r"""
const rows=[
  {ID:"S1",Type:"System",Name:"Top"},{ID:"S2",Type:"System","Part of":"S1"},{ID:"S3",Type:"System","Part of":"S2"},
  {ID:"R1","Allocated to":"S2"},{ID:"R2","Derived from":"R1"},{ID:"R3","Allocated to":"S2; S9"},
  {ID:"T1",Type:"Test"}];
const index=buildTraceIndex(rows,row=>row.ID,{headers:["ID"],idColumn:"ID"});
const pick=(...ids)=>ids.map(id=>index.records.get(id));
const ids=targets=>targets.map(({id})=>id);
"""


@unittest.skipUnless(
    shutil.which("node"), "Node is needed to exercise the report's JavaScript"
)
class BulkLinkTests(unittest.TestCase):
    def run_js(self, assertions):
        subprocess.run(
            ["node"],
            input='const assert=require("node:assert/strict");\n'
            + TRACE_MODEL_JS
            + BULK_LINKS_MODEL_JS
            + ROWS
            + assertions,
            text=True,
            check=True,
        )

    def test_only_links_every_selected_record_can_have_are_offered(self):
        self.run_js(r"""
assert.ok(bulkLinkFields(pick("R1","R2")).includes("Allocated to"));
assert.ok(!bulkLinkFields(pick("R1","R2")).includes("Part of"));
assert.deepEqual(bulkLinkFields(pick("R1","T1")),[]);
assert.deepEqual(bulkLinkFields([]),[]);
""")

    def test_targets_that_would_form_a_loop_or_are_selected_are_left_out(self):
        self.run_js(r"""
assert.deepEqual(ids(bulkLinkTargets(pick("S2"),"Part of","replace",index.records)),["S1"]);
assert.deepEqual(ids(bulkLinkTargets(pick("S1","S2"),"Part of","replace",index.records)),[]);
assert.deepEqual(ids(bulkLinkTargets(pick("R1","R3"),"Derived from","add",index.records)),[]);
assert.deepEqual(ids(bulkLinkTargets(pick("R2","R3"),"Derived from","add",index.records)),["R1"]);
""")

    def test_remove_offers_the_links_in_use_including_missing_ones(self):
        self.run_js(r"""
const targets=bulkLinkTargets(pick("R1","R3"),"Allocated to","remove",index.records);
assert.deepEqual(targets.map(({id,record})=>[id,!!record]),[["S2",true],["S9",false]]);
""")

    def test_add_replace_and_remove_change_only_what_differs(self):
        self.run_js(r"""
const change=(mode,list)=>bulkLinkChanges(pick("R1","R2","R3"),"Allocated to",mode,list).map(({row,value})=>[row.ID,value]);
assert.deepEqual(change("add",["S2"]),[["R2","S2"]]);
assert.deepEqual(change("replace",["S2"]),[["R2","S2"],["R3","S2"]]);
assert.deepEqual(change("remove",["S9"]),[["R3","S2"]]);
""")
