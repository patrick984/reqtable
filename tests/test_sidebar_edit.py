from __future__ import annotations

import json
import shutil
import subprocess
import unittest

from reqtable.html_report import JS


def function_source(name: str) -> str:
    start = JS.index(f"function {name}(")
    depth = 0
    for end in range(JS.index("{", start), len(JS)):
        depth += {"{": 1, "}": -1}.get(JS[end], 0)
        if depth == 0:
            return JS[start : end + 1]
    raise AssertionError(name)


@unittest.skipUnless(
    shutil.which("node"), "Node is needed to exercise the report's JavaScript"
)
class SidebarEditAuthorTests(unittest.TestCase):
    def run_js(self, reviewer: str, names: list[str], assertions: str) -> None:
        subprocess.run(
            ["node"],
            input='const assert=require("node:assert/strict");\n'
            f"const reviewerInitials=()=>{json.dumps(reviewer)};\n"
            "const escapeHtml=s=>String(s);\n"
            + "\n".join(function_source(name) for name in names)
            + "\n"
            + assertions,
            text=True,
            check=True,
        )

    def test_edit_is_offered_only_on_the_active_reviewers_comments(self) -> None:
        self.run_js(
            "ab",
            ["sameReviewer", "sidebarActions"],
            """
const mine={id:"1",initials:"AB"},theirs={id:"2",initials:"CD"};
assert.match(sidebarActions(mine),/data-edit-comment="1"/);
assert.doesNotMatch(sidebarActions(theirs),/data-edit-comment/);
assert.match(sidebarActions(theirs),/data-go-comment="2"/);
assert.match(sidebarActions(theirs),/data-delete-comment="2"/);
""",
        )

    def test_saving_an_edit_keeps_the_original_author(self) -> None:
        self.run_js(
            "AB",
            ["sameReviewer", "saveInlineComment"],
            """
const c={id:"1",initials:"ab",text:"old",modified:null};
const state={comments:[c],editingId:"1"};
const form={dataset:{inlineCommentId:"1"},querySelector:()=>({value:" new "})};
const alert=()=>{},developMode=()=>false,localTimestamp=()=>"now",persistReviewerInitials=()=>{},
  setDirty=()=>{},render=()=>{},renderReviewPanel=()=>{},restoreSidebarFocus=()=>{},validInitials=()=>true;
saveInlineComment({preventDefault(){},currentTarget:form});
assert.deepEqual([c.text,c.initials,c.modified],["new","ab","now"]);
""",
        )

    def test_changing_initials_refreshes_the_open_sidebar(self) -> None:
        self.run_js(
            "CD",
            ["sameReviewer", "refreshSidebarAuthor"],
            """
const c={id:"1",initials:"AB"};
const state={comments:[c],editingId:"1"};
let rendered=0;
const renderReviewPanel=()=>{rendered++;};
let review={hidden:true};
refreshSidebarAuthor();
assert.equal(rendered,0);
review={hidden:false};
refreshSidebarAuthor();
assert.equal(rendered,1);
assert.equal(state.editingId,null);
""",
        )

    def test_edit_click_ignores_other_reviewers_comments(self) -> None:
        self.assertIn(
            "if(c&&sameReviewer(c)){state.editingId=c.id;renderReviewPanel(true);}return;",
            JS,
        )
