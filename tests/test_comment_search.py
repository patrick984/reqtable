from __future__ import annotations

import os
import shutil
import subprocess
import unittest

from reqtable.html_report import COMMENT_SEARCH_JS

PRELUDE = r"""
const assert=require("node:assert/strict");
const matches=(c,q)=>commentSearchText(c).toLocaleLowerCase().includes(q.toLocaleLowerCase());
const comment=(extra={})=>({text:"Looks fine",initials:"AB",requirementId:"REQ-1",column:"Status",
  created:"2026-01-02T03:04:05+00:00",modified:null,...extra});
"""


@unittest.skipUnless(
    shutil.which("node"), "Node is needed to exercise the report's JavaScript"
)
class CommentSearchTests(unittest.TestCase):
    def run_js(self, assertions):
        subprocess.run(
            ["node"],
            input=PRELUDE + COMMENT_SEARCH_JS + assertions,
            text=True,
            check=True,
            env={**os.environ, "TZ": "America/New_York"},
        )

    def test_search_finds_the_displayed_time(self):
        self.run_js(
            r"""
assert.equal(displayTimestamp("2026-01-02T03:04:05+00:00"),"2026-01-01 22:04:05");
assert.ok(matches(comment(),"2026-01-01 22:04"));
"""
        )

    def test_search_still_finds_the_stored_iso_text(self):
        self.run_js(
            r"""
assert.ok(matches(comment(),"2026-01-02T03:04"));
assert.ok(matches(comment({modified:"2026-02-03T04:05:06+00:00"}),"2026-02-03t04:05"));
"""
        )

    def test_search_finds_the_displayed_edit_time(self):
        self.run_js(
            r"""
assert.ok(matches(comment({modified:"2026-02-03T04:05:06+00:00"}),"2026-02-02 23:05"));
assert.ok(!matches(comment(),"2026-02-02 23:05"));
"""
        )
