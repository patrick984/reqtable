import shutil
import subprocess
import unittest

from reqtable.html_report import WORD_DIFF_JS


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
