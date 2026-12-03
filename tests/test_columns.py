import shutil
import subprocess
import unittest

from reqtable.columns import COLUMN_MODEL_JS


@unittest.skipUnless(
    shutil.which("node"), "Node is needed to exercise the report's JavaScript"
)
class ColumnModelTests(unittest.TestCase):
    def run_js(self, assertions):
        subprocess.run(
            ["node"],
            input='const assert=require("node:assert/strict");\n'
            + COLUMN_MODEL_JS
            + assertions,
            text=True,
            check=True,
        )

    def test_short_columns_keep_their_width_and_long_ones_share_the_rest(self):
        self.run_js(r"""
const round=widths=>widths.map(Math.round);
assert.deepEqual(round(fitWidths([{min:70,ideal:90},{min:100,ideal:2000},{min:100,ideal:1500}],1000)),[90,455,455]);
assert.deepEqual(round(fitWidths([{min:70,ideal:90},{min:100,ideal:200}],1000)),[90,200]);
assert.deepEqual(round(fitWidths([{min:300,ideal:400},{min:300,ideal:900}],500)),[300,300]);
assert.deepEqual(fitWidths([],500),[]);
""")

    def test_a_saved_order_keeps_columns_it_does_not_name(self):
        self.run_js(r"""
assert.deepEqual(orderColumnNames(["ID","A","B","C"],["ID","C","Gone","A"]),["ID","C","A","B"]);
assert.deepEqual(orderColumnNames(["ID","A"],undefined),["ID","A"]);
""")

    def test_the_first_column_stays_first(self):
        self.run_js(r"""
const names=["ID","A","B","C"];
assert.deepEqual(moveColumnName(names,"C","A",false,"ID"),["ID","C","A","B"]);
assert.deepEqual(moveColumnName(names,"A","C",true,"ID"),["ID","B","C","A"]);
assert.deepEqual(moveColumnName(names,"B","ID",false,"ID"),["ID","B","A","C"]);
assert.deepEqual(moveColumnName(names,"ID","C",true,"ID"),names);
""")
