from __future__ import annotations

import unittest

from reqtable.html_report import FILTER_JS, WORD_DIFF_JS
from review_js_support import NEEDS_NODE, js_function, run_node

FUNCTIONS = "\n".join(
    js_function(name)
    for name in (
        "escapeHtml",
        "commentInline",
        "renderCommentMarkdown",
        "highlightToken",
        "diffLine",
        "diffWords",
        "browserDiff",
        "renderRequirementValue",
        "cellHtml",
        "renderCell",
        "valueFor",
        "commentKey",
        "developMode",
        "diffActive",
        "sortedRows",
        "matches",
        "cycleSort",
        "plural",
    )
)

PRELUDE = (
    WORD_DIFF_JS
    + FILTER_JS
    + FUNCTIONS
    + r"""
const idColumn="ID";
let data={meta:{idColumn,documentMode:"review"},options:{commentsEnabled:true,includeUnchanged:true},rows:[]};
const state={sort:null,filters:new Map(),valueFilters:new Map(),statuses:new Set(["added","removed","changed","unchanged"]),
  compareWith:null,view:"unified",comments:[],commentsOnly:false,idFilter:null,editingCell:null};
const trace=null,quality={only:false,findings:new Map(),revealId:null};
const grid={comments:new Map()};
let requirementColumn;
const savedRowIndex=new Map();
let renders=0;const render=()=>{renders++;};
const booleanApplies=()=>false;
const cell=(oldValue,newValue,extra={})=>({old:oldValue,new:newValue,changed:oldValue!==null&&newValue!==null&&oldValue!==newValue,
  progress:false,html:null,search:`${oldValue??""}\n${newValue??""}`.toLocaleLowerCase(),...extra});
const row=(id,order,cells,status="unchanged")=>({id,sourceOrder:order,status,cells});
const column=(name,extra={})=>({name,label:name,markdown:false,...extra});
const ids=()=>sortedRows().map(r=>r.id);
"""
)


def run(code: str) -> str:
    return run_node(PRELUDE + code)


@NEEDS_NODE
class DiffCellViewTests(unittest.TestCase):
    def test_unified_view_holds_removed_and_added_fragments_in_one_cell(self) -> None:
        run(r"""
state.compareWith="old";
const c=cell("The report shall open","The report shall close");
const html=renderCell(row("R1",0,{Text:c},"changed"),column("Text"));
assert.equal((html.match(/removed-line/g)||[]).length,1);
assert.equal((html.match(/added-line/g)||[]).length,1);
assert.equal((html.match(/class="cell-wrap/g)||[]).length,1);
assert.ok(!html.includes("pane-label"));
assert.ok(html.includes('<span class="diff-word removed-word">open</span>'));
assert.ok(html.includes('<span class="diff-word added-word">close</span>'));
""")

    def test_side_by_side_view_labels_old_and_new_panes(self) -> None:
        run(r"""
state.compareWith="old";state.view="side-by-side";
const html=renderCell(row("R1",0,{Text:cell("alpha","beta")},"changed"),column("Text"));
assert.equal((html.match(/<span class="pane-label">Old<\/span>/g)||[]).length,1);
assert.equal((html.match(/<span class="pane-label">New<\/span>/g)||[]).length,1);
assert.equal((html.match(/class="pane"/g)||[]).length,2);
assert.ok(html.indexOf(">Old<")<html.indexOf(">New<"));
const same=renderCell(row("R2",1,{Text:cell("same","same")}),column("Text"));
assert.ok(!same.includes("pane-label"));
const added=renderCell(row("R3",2,{Text:cell(null,"fresh")},"added"),column("Text"));
assert.ok(added.includes('<div class="missing">Not present</div>'));
assert.ok(added.includes("fresh"));
""")

    def test_view_switch_changes_markup_from_the_same_rows(self) -> None:
        run(r"""
state.compareWith="old";
const r=row("R1",0,{Text:cell("a b","a c")},"changed");
const unified=renderCell(r,column("Text"));
state.view="side-by-side";
const split=renderCell(r,column("Text"));
assert.notEqual(unified,split);
assert.ok(split.includes("pane-label")&&!unified.includes("pane-label"));
""")

    def test_cell_markup_is_escaped(self) -> None:
        run(r"""
state.compareWith="old";
const html=renderCell(row("R1",0,{Text:cell("<b>x</b>","<script>y</script>")},"changed"),column("Text"));
assert.ok(!/<(b|script)>/.test(html),html);
""")


@NEEDS_NODE
class CommentControlTests(unittest.TestCase):
    def test_comment_control_is_absent_on_the_id_column_and_blank_entry_row(
        self,
    ) -> None:
        run(r"""
const r=row("R1",0,{ID:cell("R1","R1"),Text:cell("a","a")});
assert.ok(!renderCell(r,column("ID")).includes("comment-button"));
const text=renderCell(r,column("Text"));
assert.ok(text.includes('data-comment-row="R1"')&&text.includes('data-comment-column="Text"'));
assert.ok(text.includes("</button>")&&!text.includes("<svg")&&text.includes('aria-label="Add comment for R1, Text"'));
const entry=row("",1,{ID:cell("",""),Text:cell("","")});
assert.ok(!renderCell(entry,column("Text")).includes("comment-button"));
""")

    def test_disabled_comments_render_no_comment_controls(self) -> None:
        run(r"""
data.options.commentsEnabled=false;
const r=row("R1",0,{ID:cell("R1","R1"),Text:cell("a","a")});
for(const name of ["ID","Text"])assert.ok(!renderCell(r,column(name)).includes("comment-button"));
""")

    def test_populated_control_shows_the_comment_count(self) -> None:
        run(r"""
grid.comments.set(commentKey("R1","Text"),3);
const html=renderCell(row("R1",0,{Text:cell("a","a")}),column("Text"));
assert.ok(html.includes('class="comment-button has-comments"'));
assert.ok(html.includes(">3</button>"));
assert.ok(html.includes('aria-label="3 comments for R1, Text"'));
""")


@NEEDS_NODE
class SortAndFilterTests(unittest.TestCase):
    def test_header_click_cycles_ascending_descending_original(self) -> None:
        run(r"""
cycleSort("Text");assert.deepEqual(state.sort,{column:"Text",direction:1});
cycleSort("Text");assert.deepEqual(state.sort,{column:"Text",direction:-1});
cycleSort("Text");assert.equal(state.sort,null);
cycleSort("Text");cycleSort("Other");
assert.deepEqual(state.sort,{column:"Other",direction:1});
assert.equal(renders,5);
""")

    def sort_fixture(self) -> str:
        return r"""
data.rows=[row("R1",0,{Text:cell("b","b")}),row("R2",1,{Text:cell("","")}),
  row("R3",2,{Text:cell("A","A")}),row("R4",3,{Text:cell("a10","a10")}),
  row("R5",4,{Text:cell("a2","a2")}),row("R6",5,{Text:cell("","")})];
"""

    def test_sort_is_case_insensitive_numeric_aware_and_blank_last(self) -> None:
        run(
            self.sort_fixture()
            + r"""
state.sort={column:"Text",direction:1};
assert.deepEqual(ids(),["R3","R5","R4","R1","R2","R6"]);
state.sort={column:"Text",direction:-1};
assert.deepEqual(ids(),["R1","R4","R5","R3","R2","R6"]);
state.sort=null;
assert.deepEqual(ids(),["R1","R2","R3","R4","R5","R6"]);
"""
        )

    def test_diff_sort_uses_new_value_else_old_value(self) -> None:
        run(r"""
state.compareWith="old";
data.rows=[row("R1",0,{Text:cell("z","a")},"changed"),row("R2",1,{Text:cell("m",null)},"removed"),
  row("R3",2,{Text:cell(null,"c")},"added")];
state.sort={column:"Text",direction:1};
assert.deepEqual(ids(),["R1","R3","R2"]);
state.sort={column:"Text",direction:-1};
assert.deepEqual(ids(),["R2","R3","R1"]);
""")

    def filter_fixture(self) -> str:
        return r"""
data.rows=[row("R1",0,{Text:cell("Alpha beta","Alpha gamma"),Owner:cell("ann","ann")},"changed"),
  row("R2",1,{Text:cell("delta","delta"),Owner:cell("bob","bob")}),
  row("R3",2,{Text:cell("a.c","a.c"),Owner:cell("ann","ann")})];
"""

    def test_column_filters_are_case_insensitive_literal_and_anded(self) -> None:
        run(
            self.filter_fixture()
            + r"""
state.filters.set("Text","ALPHA");assert.deepEqual(ids(),["R1"]);
state.filters.set("Text","a.c");assert.deepEqual(ids(),["R3"]);
state.filters.set("Text","a*");assert.deepEqual(ids(),[]);
state.filters.set("Text","");state.filters.set("Owner","ann");assert.deepEqual(ids(),["R1","R3"]);
state.filters.set("Text","alpha");assert.deepEqual(ids(),["R1"]);
state.filters.set("Owner","bob");assert.deepEqual(ids(),[]);
"""
        )

    def test_diff_filter_searches_old_and_new_values(self) -> None:
        run(
            self.filter_fixture()
            + r"""
state.compareWith="old";
state.filters.set("Text","beta");assert.deepEqual(ids(),["R1"]);
state.filters.set("Text","gamma");assert.deepEqual(ids(),["R1"]);
state.filters.set("Text","delta");assert.deepEqual(ids(),["R2"]);
"""
        )

    def test_status_and_comments_only_filters(self) -> None:
        run(
            self.filter_fixture()
            + r"""
state.compareWith="old";
state.statuses=new Set(["changed"]);assert.deepEqual(ids(),["R1"]);
state.statuses=new Set(["unchanged"]);assert.deepEqual(ids(),["R2","R3"]);
state.statuses=new Set(["added","removed","changed","unchanged"]);
state.commentsOnly=true;state.comments=[{requirementId:"R3",column:"Text"}];
assert.deepEqual(ids(),["R3"]);
"""
        )

    def test_exact_value_filter_applies_after_text_filters(self) -> None:
        run(
            self.filter_fixture()
            + r"""
state.valueFilters.set("Owner",new Set(["ann"]));assert.deepEqual(ids(),["R1","R3"]);
state.filters.set("Text","alpha");assert.deepEqual(ids(),["R1"]);
"""
        )


if __name__ == "__main__":
    unittest.main()
