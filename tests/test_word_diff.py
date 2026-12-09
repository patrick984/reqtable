import re
import shutil
import subprocess
import unittest

from reqtable.html_report import JS, WORD_DIFF_JS


@unittest.skipUnless(
    shutil.which("node"), "Node is needed to exercise the report's JavaScript"
)
class WordDiffTests(unittest.TestCase):
    def run_js(self, assertions):
        subprocess.run(
            ["node"],
            input='const assert=require("node:assert/strict");\n'
            + WORD_DIFF_JS
            + "const changes=(a,b)=>wordChanges(a.match(diffTokens),b.match(diffTokens)).map(set=>[...set]);\n"
            + "const words=(text,indexes)=>indexes.map(i=>text.match(diffTokens)[i]).filter(word=>word.trim());\n"
            + assertions,
            text=True,
            check=True,
        )

    def test_a_changed_word_is_marked_in_a_short_cell(self):
        self.run_js(r"""
const [removed,added]=changes("The system shall log events.","The system shall store events.");
assert.deepEqual(words("The system shall log events.",removed),["log"]);
assert.deepEqual(words("The system shall store events.",added),["store"]);
""")

    def test_a_changed_word_is_marked_in_a_long_cell(self):
        self.run_js(r"""
const old=Array.from({length:40},(_,i)=>`The **system** shall record event ${i} in the log.`).join(" ");
const now=old.replace("record event 20","store event 20");
const [removed,added]=changes(old,now);
assert.deepEqual(words(old,removed),["record"]);
assert.deepEqual(words(now,added),["store"]);
""")

    def test_changes_at_both_ends_of_a_long_cell_mark_only_those_words(self):
        self.run_js(r"""
const old=Array.from({length:40},(_,i)=>`The system shall record event ${i} in the log.`).join(" ");
const now="Every "+old.replace("event 39","incident 39");
const [removed,added]=changes(old,now);
assert.deepEqual(words(old,removed),["event"]);
assert.deepEqual(words(now,added),["Every","incident"]);
""")


RENDER_JS = (
    re.search(r"function escapeHtml\(s\)\{.*?\[c\]\)\);\}", JS).group(0)
    + JS[JS.index("function highlightToken") : JS.index("function markdownDiff")]
    + re.search(r"function browserDiff\(.*", JS).group(0)
)


@unittest.skipUnless(
    shutil.which("node"), "Node is needed to exercise the report's JavaScript"
)
class WordDiffBoundTests(unittest.TestCase):
    """Word diff is skipped when the tokens left after trimming the common prefix and suffix pair up to more than 1,000,000."""

    def run_js(self, assertions):
        subprocess.run(
            ["node"],
            input='const assert=require("node:assert/strict");\n'
            + WORD_DIFF_JS
            + RENDER_JS
            + r"""
// Old has 1000 tokens, new has `newTokens`; only the middle "=" is shared.
const render=newTokens=>{
  const old="(".repeat(500)+"="+"(".repeat(499);
  const now=")".repeat(newTokens-501)+"="+")".repeat(500);
  const {oldHtml,newHtml}=browserDiff(old,now);
  return {old,now,oldHtml,newHtml};
};
const plain=html=>html.replace(/<[^>]*>/g,"").replace(/&amp;/g,"&");
const marked=html=>(html.match(/class="diff-word/g)??[]).length;
"""
            + assertions,
            text=True,
            check=True,
        )

    def test_exactly_the_bound_still_gets_word_highlights(self):
        self.run_js(r"""
const {oldHtml,newHtml}=render(1000);
assert.equal(marked(oldHtml),999);
assert.equal(marked(newHtml),999);
assert.ok(!oldHtml.includes('removed-word">=')&&!newHtml.includes('added-word">='));
""")

    def test_one_token_over_the_bound_skips_word_highlights(self):
        self.run_js(r"""
const {oldHtml,newHtml}=render(1001);
assert.equal(marked(oldHtml),1000);
assert.equal(marked(newHtml),1001);
assert.ok(oldHtml.includes('removed-word">='));
assert.ok(newHtml.includes('added-word">='));
""")

    def test_old_and_new_text_render_in_full_on_both_sides_of_the_bound(self):
        self.run_js(r"""
for(const size of [1000,1001]){
  const {old,now,oldHtml,newHtml}=render(size);
  assert.equal(plain(oldHtml),old);
  assert.equal(plain(newHtml),now);
  assert.ok(oldHtml.startsWith('<div class="diff-line removed-line">'));
  assert.ok(newHtml.startsWith('<div class="diff-line added-line">'));
}
""")
