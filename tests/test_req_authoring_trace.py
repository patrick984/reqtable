from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from reqtable.core import build_report_data, load_config, read_csv_table
from reqtable.drafts import DRAFTS_JS
from reqtable.html_report import JS
from reqtable.traceability import TRACE_MODEL_JS
from tests.generator_support import CliCase

CSV_JS = DRAFTS_JS.split("const draftStore=")[0]
EXPORT_JS = (
    JS[JS.index("function commentInstant(") : JS.index("function displayTimestamp(")]
    + JS[
        JS.index("function exportedComments(") : JS.index(
            'return csvText(headers,rows,data.options.csvDelimiter||",");}'
        )
        + len('return csvText(headers,rows,data.options.csvDelimiter||",");}')
    ]
)
RECORD_ID_JS = JS[
    JS.index("function nextRecordId(") : JS.index("function newRequirement(")
]
RENAME_JS = JS[
    JS.index("function selectedRequirementId(") : JS.index("function nextRecordId(")
]
HISTORY_JS = JS[JS.index("function cloneRecords(") :]
HISTORY_JS = HISTORY_JS[
    : HISTORY_JS.index("\n", HISTORY_JS.index("function redoEdit("))
]
RENAME_JS += JS[
    JS.index("function renameRequirement(") : JS.index("function recordKind(")
]

NODE = shutil.which("node")


def run_node(script: str, *args: str) -> str:
    result = subprocess.run(
        [NODE, "-e", 'const assert=require("node:assert/strict");' + script, *args],
        capture_output=True,
        text=True,
    )
    if result.returncode:
        raise AssertionError(result.stderr)
    return result.stdout


@unittest.skipUnless(NODE, "Node is needed to exercise the report's JavaScript")
class CommentExportOrderTests(unittest.TestCase):
    def test_csv_orders_comments_by_instant(self):
        comments = [
            {
                "id": name,
                "requirementId": "R1",
                "column": "Requirement",
                "text": name,
                "initials": "PN",
                "created": created,
                "modified": None,
            }
            for name, created in (
                ("london", "2026-01-01T01:00:00+00:00"),
                ("sydney", "2026-01-01T09:00:00+10:00"),
            )
        ]
        saved = run_node(
            CSV_JS
            + EXPORT_JS
            + r"""
const [comments]=process.argv.slice(1).map(text=>JSON.parse(text));
const data={options:{commentsEnabled:true,commentsColumn:"Comments",commentsFormat:"json",csvDelimiter:","},source:{new:{headers:["ID"]}}};
const rowId=row=>row.ID,alert=message=>{throw new Error(message);};
const rows=[{ID:"R1"}];
process.stdout.write(makeCsv({rows,comments}));
""",
            json.dumps(comments),
        )
        self.assertLess(saved.index("sydney"), saved.index("london"))


@unittest.skipUnless(NODE, "Node is needed to exercise the report's JavaScript")
class PickerEligibilityTests(unittest.TestCase):
    def test_allocation_leaves_the_list_once_applied(self):
        run_node(
            TRACE_MODEL_JS
            + r"""
const rows=[
  {ID:"SYS",Type:"System"},{ID:"A",Type:"System","Part of":"SYS"},
  {ID:"B",Type:"System","Part of":"SYS"},{ID:"C",Type:"System"},
  {ID:"R1",Type:"Requirement"},{ID:"R2",Type:"Requirement","Derived from":"R1"},
  {ID:"R3",Type:"Requirement"},{ID:"T1",Type:"Test"},{ID:"N1",Type:"Need"}];
const eligible=(id,field)=>{
  const {records}=buildTraceIndex(rows,row=>row.ID);
  return [...records.values()].filter(t=>traceCanLink(records.get(id),field,t)).map(t=>t.id);
};
assert.deepEqual(eligible("R1","Allocated to"),["SYS","A","B","C"]);
rows[4]["Allocated to"]="A";
assert.deepEqual(eligible("R1","Allocated to"),["SYS","B","C"]);
rows[4]["Allocated to"]="A; B";
assert.deepEqual(eligible("R1","Allocated to"),["SYS","C"]);
"""
        )

    def test_wrong_types_are_never_offered(self):
        run_node(
            TRACE_MODEL_JS
            + r"""
const rows=[
  {ID:"SYS",Type:"System"},{ID:"A",Type:"System","Part of":"SYS"},
  {ID:"B",Type:"System","Part of":"SYS"},{ID:"C",Type:"System"},
  {ID:"R1",Type:"Requirement"},{ID:"R2",Type:"Requirement","Derived from":"R1"},
  {ID:"R3",Type:"Requirement"},{ID:"T1",Type:"Test"},{ID:"N1",Type:"Need"}];
const eligible=(id,field)=>{
  const {records}=buildTraceIndex(rows,row=>row.ID);
  return [...records.values()].filter(t=>traceCanLink(records.get(id),field,t)).map(t=>t.id);
};
assert.deepEqual(eligible("R1","Verified by"),["T1"]);
assert.deepEqual(eligible("R1","Source refs"),["N1"]);
"""
        )

    def test_self_links_and_loops_are_unavailable(self):
        run_node(
            TRACE_MODEL_JS
            + r"""
const rows=[
  {ID:"SYS",Type:"System"},{ID:"A",Type:"System","Part of":"SYS"},
  {ID:"B",Type:"System","Part of":"SYS"},{ID:"C",Type:"System"},
  {ID:"R1",Type:"Requirement"},{ID:"R2",Type:"Requirement","Derived from":"R1"},
  {ID:"R3",Type:"Requirement"},{ID:"T1",Type:"Test"},{ID:"N1",Type:"Need"}];
const eligible=(id,field)=>{
  const {records}=buildTraceIndex(rows,row=>row.ID);
  return [...records.values()].filter(t=>traceCanLink(records.get(id),field,t)).map(t=>t.id);
};
assert.deepEqual(eligible("R1","Derived from"),["R3"]);
assert.deepEqual(eligible("R3","Derived from"),["R1","R2"]);
assert.deepEqual(eligible("SYS","Part of"),["C"]);
assert.deepEqual(eligible("A","Part of"),["B","C"]);
"""
        )

    def test_a_type_that_cannot_hold_the_field_has_no_targets(self):
        run_node(
            TRACE_MODEL_JS
            + r"""
const rows=[
  {ID:"SYS",Type:"System"},{ID:"A",Type:"System","Part of":"SYS"},
  {ID:"B",Type:"System","Part of":"SYS"},{ID:"C",Type:"System"},
  {ID:"R1",Type:"Requirement"},{ID:"R2",Type:"Requirement","Derived from":"R1"},
  {ID:"R3",Type:"Requirement"},{ID:"T1",Type:"Test"},{ID:"N1",Type:"Need"}];
const eligible=(id,field)=>{
  const {records}=buildTraceIndex(rows,row=>row.ID);
  return [...records.values()].filter(t=>traceCanLink(records.get(id),field,t)).map(t=>t.id);
};
assert.deepEqual(eligible("T1","Allocated to"),[]);
"""
        )


@unittest.skipUnless(NODE, "Node is needed to exercise the report's JavaScript")
class RenameTests(unittest.TestCase):
    def test_rename_rewrites_links_and_comments_and_one_undo_restores_them(self):
        run_node(
            TRACE_MODEL_JS
            + r"""
const elements=new Map();
const $=selector=>{if(!elements.has(selector))elements.set(selector,{textContent:"",hidden:true,open:false});return elements.get(selector);};
const window={addEventListener(){}};
const rows=()=>[
  {ID:"SYS",Type:"System","Part of":"",Requirement:""},
  {ID:"R1",Type:"Requirement","Allocated to":"SYS","Derived from":"",Requirement:"Parent"},
  {ID:"R2",Type:"Requirement","Allocated to":"SYS","Derived from":"R1; R9",Requirement:"Child"},
  {ID:"R3",Type:"Requirement","Allocated to":"SYS","Derived from":"R1",Requirement:"Other"}];
const rowId=row=>row.ID;
const cloneValue=value=>JSON.parse(JSON.stringify(value));
const state={currentRows:rows(),savedRows:rows(),
  comments:[{id:"c1",requirementId:"R1",column:"Requirement",text:"Mine"},
            {id:"c2",requirementId:"R2",column:"Requirement",text:"Not mine"}],
  savedComments:[],qualityReview:{settings:{},dismissals:[]},savedQualityReview:{settings:{},dismissals:[]},
  decisions:[],savedDecisions:[],undo:[],redo:[],editingCell:null,focus:{row:1,column:0},commentContext:null};
const data={meta:{idColumn:"ID"},source:{new:{headers:["ID","Type","Allocated to","Derived from","Requirement"]}}};
const grid={display:[{id:"SYS"},{id:"R1"},{id:"R2"},{id:"R3"}]};
let renders=0,focused=null;
const render=()=>{renders++;},scheduleAutosave=()=>{},draftChanged=()=>{},renderChanges=()=>{renders++;};
const developMode=()=>true,visibleColumns=()=>[{name:"ID"}],focusRequirement=(id)=>{focused=id;};
const alert=message=>{throw new Error(message);};
const trace={incomingChanges:(oldId,newId)=>traceIncomingChanges(state.currentRows,oldId,newId),rename(){}};
let answer="R1-RENAMED";
const prompt=()=>answer;
"""
            + HISTORY_JS
            + RENAME_JS
            + r"""
renameRequirement();
const byId=id=>state.currentRows.find(row=>row.ID===id);
assert.equal(byId("R1-RENAMED").Requirement,"Parent");
assert.equal(state.currentRows.some(row=>row.ID==="R1"),false);
assert.equal(byId("R2")["Derived from"],"R1-RENAMED; R9");
assert.equal(byId("R3")["Derived from"],"R1-RENAMED");
assert.deepEqual(state.comments.map(c=>[c.id,c.requirementId]),[["c1","R1-RENAMED"],["c2","R2"]]);
assert.equal(focused,"R1-RENAMED");
assert.equal(state.undo.length,1);
undoEdit();
assert.deepEqual(state.currentRows,rows());
assert.deepEqual(state.comments.map(c=>c.requirementId),["R1","R2"]);
assert.equal(state.undo.length,0);
"""
        )


@unittest.skipUnless(NODE, "Node is needed to exercise the report's JavaScript")
class SaveRoundTripTests(unittest.TestCase):
    SOURCE = (
        "ID,Type,Name,Requirement,Allocated to,Derived from,Comments\n"
        'SYS-A,System,Alpha,,,,"[]"\n'
        'SYS-B,System,Beta,,,,"[]"\n'
        'R1,Requirement,,"The system shall run.",SYS-A,,"[]"\n'
        'R2,Requirement,,"The system shall stop, politely.",SYS-A,R1,"[]"\n'
    )

    def test_a_changed_allocation_and_a_comment_survive_save_and_regeneration(self):
        config = load_config(None, {"id_column": "ID", "traceability": True})
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "in.csv"
            source.write_text(self.SOURCE, encoding="utf-8")
            data = build_report_data(
                read_csv_table(str(source), config), config, "r.html"
            )
            headers = data["source"]["new"]["headers"]
            rows = data["source"]["new"]["rows"]
            for row in rows:
                if row["ID"] == "R2":
                    row["Allocated to"] = "SYS-A; SYS-B"
            comment = {
                "id": "c1",
                "requirementId": "R2",
                "column": "Requirement",
                "text": 'Check, "quoted"\nsecond line',
                "initials": "PN",
                "created": "2026-12-01T10:00:00+11:00",
                "modified": None,
            }
            saved = run_node(
                CSV_JS
                + EXPORT_JS
                + r"""
const [headers,rows,comments,options]=process.argv.slice(1).map(text=>JSON.parse(text));
const data={options,source:{new:{headers}}};
const rowId=row=>row.ID,alert=message=>{throw new Error(message);};
process.stdout.write(makeCsv({rows,comments}));
""",
                json.dumps(headers),
                json.dumps(rows),
                json.dumps([comment]),
                json.dumps(
                    {
                        "commentsEnabled": True,
                        "commentsColumn": "Comments",
                        "commentsFormat": "json",
                        "csvDelimiter": ",",
                    }
                ),
            )
            self.assertTrue(saved.startswith("﻿"))
            output = Path(tmp) / "saved.csv"
            output.write_bytes(saved.encode("utf-8"))
            reopened = build_report_data(
                read_csv_table(str(output), config), config, "r.html"
            )
        self.assertEqual(reopened["source"]["new"]["rows"], rows)
        self.assertEqual(reopened["source"]["new"]["headers"], headers)
        self.assertEqual(
            [row["ID"] for row in reopened["source"]["new"]["rows"]],
            ["SYS-A", "SYS-B", "R1", "R2"],
        )
        self.assertEqual(
            reopened["source"]["new"]["rows"][3]["Allocated to"], "SYS-A; SYS-B"
        )
        self.assertEqual(len(reopened["comments"]), 1)
        self.assertEqual(
            {k: v for k, v in reopened["comments"][0].items() if k != "id"},
            {k: v for k, v in comment.items() if k != "id"},
        )


@unittest.skipUnless(NODE, "Node is needed to exercise the report's JavaScript")
class NewTermIdTests(unittest.TestCase):
    def test_add_term_assigns_a_unique_term_id_in_a_table_that_has_some(self):
        run_node(
            TRACE_MODEL_JS
            + r"""
const rows=[{ID:"REQ-001",Type:"Requirement"},{ID:"REQ-002"},
  {ID:"TERM-003",Type:"Term"},{ID:"TERM-9",Type:"Term"}];
const state={currentRows:rows,savedRows:[{ID:"TERM-020",Type:"Term"}]};
const data={source:{}};
const rowId=row=>row.ID,trace={};
"""
            + RECORD_ID_JS
            + r"""
assert.equal(nextRecordId("TERM-"),"TERM-021");
state.currentRows.push({ID:nextRecordId("TERM-"),Type:"Term"});
assert.equal(nextRecordId("TERM-"),"TERM-022");
assert.equal(new Set(state.currentRows.map(rowId)).size,state.currentRows.length);
const empty={currentRows:[{ID:"REQ-001",Type:"Requirement"}],savedRows:[]};
state.currentRows=empty.currentRows;state.savedRows=[];
assert.equal(nextRecordId("TERM-"),"TERM-001");
"""
        )


WORKSPACE_DOM = Path(__file__).with_name("workspace_dom.js")
WORKSPACE_CSV = (
    "ID,Type,Name,Part of,Allocated to,Derived from,Requirement\n"
    "SYS-GRID,System,Grid,,,,\n"
    "SYS-REVIEW,System,Review,,,,\n"
    "REQ-145,Requirement,,,,,The parent requirement.\n"
    "REQ-146,Requirement,,,,REQ-145,Another requirement.\n"
)


@unittest.skipUnless(NODE, "Node is needed to exercise the report's JavaScript")
class DevelopLinkActionTests(CliCase):
    def run_probe(self, probe: str) -> None:
        source = self.write("a.csv", WORKSPACE_CSV)
        config = self.config(document_mode="develop")
        result = self.generate(
            source, "--id-column", "ID", "--traceability", "-c", config
        )
        self.assertEqual(result.code, 0, result.stderr)
        script = self.write("probe.js", probe)
        completed = subprocess.run(
            [NODE, str(WORKSPACE_DOM), str(self.root / "out.html"), str(script)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_allocate_to_sets_several_systems_in_one_apply_and_one_undo_clears_them(
        self,
    ) -> None:
        self.run_probe(r"""
const allocated=id=>state.currentRows.find(row=>row.ID===id)["Allocated to"];
trace.syncSelection("REQ-145");
__get("#trace-selected-links").dispatch("click");
const links=__get("#trace-record").innerHTML;
assert.ok(links.includes('data-trace-pick="Allocated to">Allocate to…'));
const pick=new El("button");
pick.dataset.tracePick="Allocated to";
pick.closest=()=>pick;
__get("#trace-panel").dispatch("click",{target:pick});
const candidates=__get("#trace-candidates");
for(const id of ["SYS-GRID","SYS-REVIEW"]){
  const box=new El("input");
  box.checked=true;
  box.dataset.traceTarget=id;
  box.closest=()=>box;
  candidates.dispatch("change",{target:box});
}
assert.equal(allocated("REQ-145"),"");
__get("#trace-picker-apply").dispatch("click");
assert.equal(allocated("REQ-145"),"SYS-GRID; SYS-REVIEW");
assert.equal(allocated("REQ-146"),"");
__get("#undo-edit").dispatch("click");
assert.equal(allocated("REQ-145"),"");
""")

    def test_add_child_requirement_derives_from_the_selected_requirement(self) -> None:
        self.run_probe(r"""
trace.syncSelection("REQ-145");
__get("#trace-selected-links").dispatch("click");
const add=new El("button");
add.id="trace-add-child";
add.closest=()=>add;
__get("#trace-panel").dispatch("click",{target:add});
assert.equal(__get("#trace-editor-title").textContent,"Add child requirement");
__get("#trace-record-id").value="REQ-147";
__get("#trace-record-content").value="A child requirement.";
__get("#trace-record-form").dispatch("submit");
const child=state.currentRows.find(row=>row.ID==="REQ-147");
assert.equal(child["Derived from"],"REQ-145");
assert.equal(child.Type,"Requirement");
assert.equal(child.Requirement,"A child requirement.");
__get("#trace-selected-links").dispatch("click");
const parent=__get("#trace-record").innerHTML;
assert.ok(parent.includes('<h3 tabindex="-1">REQ-147</h3>'));
assert.ok(parent.includes('data-trace-jump="REQ-145"'));
const jump=new El("button");
jump.dataset.traceJump="REQ-145";
jump.closest=()=>jump;
__get("#trace-panel").dispatch("click",{target:jump});
const section=__get("#trace-record").innerHTML.split("<h4><span>Child requirements")[1];
assert.ok(section.includes('data-trace-jump="REQ-147"'));
assert.ok(section.includes('data-trace-jump="REQ-146"'));
""")
