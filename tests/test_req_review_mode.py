from __future__ import annotations

import unittest

from review_js_support import NEEDS_NODE, js_function, run_node

GUARDED = (
    "developMode",
    "diffActive",
    "startCellEdit",
    "clearSelectedCells",
    "moveRequirement",
    "renameRequirement",
    "deleteSelectedRecord",
    "toggleBooleanCell",
    "pasteSelection",
    "canRevertCell",
    "revertSelectedCell",
    "syncModeUi",
    "addComment",
    "validInitials",
    "commentKey",
    "indexComments",
)

PRELUDE = (
    "\n".join(js_function(name) for name in GUARDED)
    + r"""
const rows=()=>[{ID:"R1",Text:"One",Owner:"a"},{ID:"R2",Text:"Two",Owner:"b"}];
let data={meta:{idColumn:"ID",documentMode:"review"},options:{commentsEnabled:true},
  source:{new:{headers:["ID","Text","Owner"]}}};
const state={currentRows:rows(),comments:[],editingCell:null,compareWith:null,undo:[],redo:[],focus:{row:0,column:1}};
const grid={display:[{id:"R1",cells:{Text:{changed:true,old:"x",new:"y"}}}],comments:new Map()};
const trace=null,quality={};
const calls=[];
const spy=name=>(...args)=>{calls.push(name);return name==="prompt"?null:undefined;};
const remember=spy("remember"),render=spy("render"),updateDirty=spy("updateDirty"),alert=spy("alert"),
  prompt=spy("prompt"),setDirty=spy("setDirty"),persistReviewerInitials=spy("persist"),focusReviewerInitials=spy("focus");
const findCurrentRow=id=>state.currentRows.find(r=>r.ID===id);
const selectedRequirementId=()=>grid.display[state.focus.row]?.id||null;
const booleanApplies=()=>false;
const visibleColumns=()=>[{name:"ID"},{name:"Text"}];
const selectionBounds=()=>({top:0,bottom:0,left:1,right:1});
const byId=rows=>new Map(rows.map(r=>[r.ID,r]));
const recordKind=()=>"requirement";
const reviewerInitials=()=>initials;
let initials="PN";
const localTimestamp=()=>"2026-01-01T00:00:00+00:00";
const cellEl=(column,rid="R1")=>({dataset:{column},closest:()=>({dataset:{rowId:rid}}),querySelector:()=>null});
const unchanged=()=>{assert.deepEqual(state.currentRows,rows());assert.deepEqual(calls,[]);};
const hiddenFlags=[];
const document={querySelectorAll:selector=>selector===".develop-only"?hiddenFlags:[]};
const $=()=>({hidden:false,disabled:false,textContent:""});
const renderCompareMenu=()=>{};
"""
)


def run(code: str) -> str:
    return run_node(PRELUDE + code)


@NEEDS_NODE
class ReviewModeReadOnlyTests(unittest.TestCase):
    def test_editing_gestures_leave_records_untouched_in_review_mode(self) -> None:
        run(r"""
startCellEdit(cellEl("Text"));
clearSelectedCells();
moveRequirement(1);
renameRequirement();
deleteSelectedRecord();
assert.equal(toggleBooleanCell(cellEl("Text")),false);
pasteSelection({preventDefault(){calls.push("prevent");},clipboardData:{types:["text/plain"],getData:()=>"x"}});
revertSelectedCell();
assert.equal(canRevertCell("Text",{changed:true,old:"x",new:"y"}),false);
assert.equal(state.editingCell,null);
unchanged();
""")

    def test_the_same_gestures_are_live_in_develop_mode(self) -> None:
        run(r"""
data.meta.documentMode="develop";
renameRequirement();
assert.deepEqual(calls,["prompt"]);
state.compareWith="old";
assert.equal(canRevertCell("Text",{changed:true,old:"x",new:"y"}),true);
""")

    def test_develop_controls_are_hidden_in_review_and_shown_in_develop(self) -> None:
        run(r"""
const controls=[{hidden:false},{hidden:true}];
hiddenFlags.push(...controls);
syncModeUi();
assert.deepEqual(controls.map(c=>c.hidden),[true,true]);
data.meta.documentMode="develop";
syncModeUi();
assert.deepEqual(controls.map(c=>c.hidden),[false,false]);
""")

    def test_review_mode_still_accepts_comments_without_changing_records(self) -> None:
        run(r"""
assert.equal(addComment("Clarify this","R1","Text"),true);
assert.equal(state.comments.length,1);
assert.deepEqual(state.currentRows,rows());
assert.ok(!calls.includes("remember"),"review mode records no edit history");
assert.ok(calls.includes("setDirty"));
""")


@NEEDS_NODE
class AddCommentTests(unittest.TestCase):
    def test_comment_carries_id_initials_timestamp_and_text(self) -> None:
        run(r"""
assert.equal(addComment("Why?","R1","Text"),true);
const [comment]=state.comments;
assert.deepEqual(Object.keys(comment).sort(),["column","created","id","initials","modified","requirementId","text"]);
assert.equal(typeof comment.id,"string");assert.ok(comment.id.length>0);
assert.deepEqual([comment.requirementId,comment.column,comment.initials,comment.created,comment.modified,comment.text],
  ["R1","Text","PN","2026-01-01T00:00:00+00:00",null,"Why?"]);
""")

    def test_a_cell_holds_several_comments_keyed_by_requirement_and_column(
        self,
    ) -> None:
        run(r"""
addComment("one","R1","Text");addComment("two","R1","Text");addComment("three","R1","Owner");addComment("four","R2","Text");
assert.equal(new Set(state.comments.map(c=>c.id)).size,4);
indexComments();
assert.equal(grid.comments.get(commentKey("R1","Text")),2);
assert.equal(grid.comments.get(commentKey("R1","Owner")),1);
assert.equal(grid.comments.get(commentKey("R2","Text")),1);
assert.equal(grid.comments.get(commentKey("R2","Owner")),undefined);
""")

    def test_comments_on_the_id_column_are_refused(self) -> None:
        run(r"""
assert.equal(addComment("no","R1","ID"),false);
assert.deepEqual(state.comments,[]);
assert.deepEqual(calls,["alert"]);
""")

    def test_develop_mode_remembers_the_state_for_undo(self) -> None:
        run(r"""
data.meta.documentMode="develop";
addComment("x","R1","Text");
assert.deepEqual(calls.filter(c=>c==="remember"),["remember"]);
""")


if __name__ == "__main__":
    unittest.main()
