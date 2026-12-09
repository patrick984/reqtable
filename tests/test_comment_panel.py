from __future__ import annotations

import shutil
import subprocess
import unittest

from reqtable.html_report import COMMENT_SEARCH_JS, JS

PANEL_JS = next(
    line for line in JS.splitlines() if "function renderReviewPanel(" in line
)

PRELUDE = r"""
const assert=require("node:assert/strict");
const elements=new Map();
const $=selector=>{if(!elements.has(selector))elements.set(selector,{value:"",textContent:"",innerHTML:"",hidden:false,scrollTop:0});return elements.get(selector);};
const document={querySelectorAll:()=>[]};
const populateReviewFilters=()=>{},reviewerColor=()=>"";
const sidebarActions=()=>"";
const saveComment=()=>{},saveInlineComment=()=>{},cancelInlineEdit=()=>{};
$("#comment-form").addEventListener=()=>{};
const escapeHtml=s=>String(s);
const commentCard=c=>`<article>${c.text}</article>`;
const data={rows:[{id:"R1",status:"unchanged"},{id:"R2",status:"unchanged"}]};
const comment=(id,requirementId,text)=>({id,requirementId,column:"Requirement",initials:"PN",created:"2026-01-01T00:00:00+00:00",modified:null,text});
const state={comments:[],commentContext:null,editingId:null};
"""


@unittest.skipUnless(
    shutil.which("node"), "Node is needed to exercise the report's JavaScript"
)
class CommentPanelTests(unittest.TestCase):
    def run_js(self, assertions: str) -> None:
        subprocess.run(
            ["node"],
            input=PRELUDE + COMMENT_SEARCH_JS + PANEL_JS + "\n" + assertions,
            text=True,
            check=True,
        )

    def test_counts_use_the_singular_for_one(self):
        self.run_js(r"""
state.comments=[comment("a","R1","One")];
renderReviewPanel();
assert.equal($("#comment-counts").textContent,"1 comment across 1 cell · 1 shown");
state.comments.push(comment("b","R2","Two"));
renderReviewPanel();
assert.equal($("#comment-counts").textContent,"2 comments across 2 cells · 2 shown");
""")

    def test_a_report_without_comments_says_so_instead_of_no_match(self):
        self.run_js(r"""
renderReviewPanel();
assert.match($("#comment-list").innerHTML,/No comments yet/);
state.comments=[comment("a","R1","One")];
$("#comment-search").value="absent";
renderReviewPanel();
assert.match($("#comment-list").innerHTML,/No comments match/);
""")


if __name__ == "__main__":
    unittest.main()
