import json
import shutil
import subprocess
import unittest
from pathlib import Path

from reqtable.html_report import FILTER_JS
from tests.generator_support import CliCase


@unittest.skipUnless(
    shutil.which("node"), "Node is needed to exercise the report's JavaScript"
)
class EmptyFilterTests(unittest.TestCase):
    def run_js(self, assertions):
        subprocess.run(
            ["node"],
            input='const assert=require("node:assert/strict");\n'
            + FILTER_JS
            + assertions,
            text=True,
            check=True,
        )

    def test_empty_matches_blank_and_whitespace_only_cells(self):
        self.run_js("""
const only=new Set([EMPTY_FILTER]);
assert.equal(valueFilterMatches(only,""),true);
assert.equal(valueFilterMatches(only,"  \\n\\t"),true);
assert.equal(valueFilterMatches(only,undefined),true);
assert.equal(valueFilterMatches(only,"Must"),false);
""")

    def test_empty_combines_with_values_as_or(self):
        self.run_js("""
const both=new Set([EMPTY_FILTER,"Must"]);
assert.equal(valueFilterMatches(both,"Must"),true);
assert.equal(valueFilterMatches(both," "),true);
assert.equal(valueFilterMatches(both,"Should"),false);
const plain=new Set(["Must"]);
assert.equal(valueFilterMatches(plain,""),false);
assert.equal(valueFilterMatches(plain," "),false);
""")

    def test_options_list_blank_separately_and_label_reads_empty(self):
        self.run_js("""
const options=valueFilterOptions(["b","","a"," ","b","a10","a2"]);
assert.equal(options.blank,true);
assert.deepEqual(options.listed,["a","a2","a10","b"]);
assert.equal(valueFilterOptions(["x","y"]).blank,false);
assert.equal(valueFilterLabel(EMPTY_FILTER),"Empty");
assert.equal(valueFilterLabel("Must"),"“Must”");
""")


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(
    shutil.which("node"), "Node is needed to exercise the report's JavaScript"
)
class FilteredToEmptyTests(unittest.TestCase):
    def test_only_filters_that_hide_every_existing_row_count(self):
        subprocess.run(
            ["node"],
            input='const assert=require("node:assert/strict");\n'
            + FILTER_JS
            + """
assert.equal(filteredToEmpty(1,0,5),true);
assert.equal(filteredToEmpty(0,0,5),false);
assert.equal(filteredToEmpty(2,3,5),false);
assert.equal(filteredToEmpty(1,0,0),false);
""",
            text=True,
            check=True,
        )


@unittest.skipUnless(
    shutil.which("node"), "Node is needed to exercise the report's JavaScript"
)
class SortOrderTests(unittest.TestCase):
    def run_js(self, assertions):
        subprocess.run(
            ["node"],
            input='const assert=require("node:assert/strict");\n'
            + FILTER_JS
            + assertions,
            text=True,
            check=True,
        )

    def test_ties_keep_source_order_in_both_directions_and_empty_sorts_last(self):
        self.run_js("""
const rows=[["a","X"],["b","x"],["c","X"],["d",""]].map(([id,value],sourceOrder)=>({id,value,sourceOrder}));
const order=direction=>[...rows].sort((a,b)=>compareRows(a.value,b.value,direction,a.sourceOrder,b.sourceOrder)).map(r=>r.id).join("");
assert.equal(order(1),"abcd");
assert.equal(order(-1),"abcd");
""")

    def test_whitespace_only_values_sort_with_the_blanks(self):
        self.run_js("""
const rows=[["a",""],["b","   "],["c","b"],["d","a"],["e","\\t"]].map(([id,value],sourceOrder)=>({id,value,sourceOrder}));
const order=direction=>[...rows].sort((a,b)=>compareRows(a.value,b.value,direction,a.sourceOrder,b.sourceOrder)).map(r=>r.id).join("");
assert.equal(order(1),"dcabe");
assert.equal(order(-1),"cdabe");
""")

    def test_numbered_ids_sort_naturally(self):
        self.run_js("""
const rows=[["REQ-10",0],["REQ-2",1]].map(([value,sourceOrder])=>({value,sourceOrder}));
const sorted=[...rows].sort((a,b)=>compareRows(a.value,b.value,1,a.sourceOrder,b.sourceOrder)).map(r=>r.value);
assert.deepEqual(sorted,["REQ-2","REQ-10"]);
""")


def _value_list_csv() -> str:
    rows = ["ID,Two,Hundred,HundredOne,NinetyNineAndEmpty,HundredAndEmpty"]
    for i in range(101):
        blank = i == 100
        rows.append(
            f"R{i},{'ab'[i % 2]},h{i % 100},o{i},"
            f"{'' if blank else f'n{i % 99}'},{'' if blank else f'e{i}'}"
        )
    return "\n".join(rows) + "\n"


@unittest.skipUnless(
    shutil.which("node"), "Node is needed to exercise the report's JavaScript"
)
class ValueListLimitTests(CliCase):
    def test_the_value_list_offers_up_to_a_hundred_options_counting_empty(self):
        source = self.write("values.csv", _value_list_csv())
        result = self.generate(source, "--id-column", "ID")
        self.assertEqual(result.code, 0, result.stderr)
        probe = self.write(
            "probe.js",
            'const open=column=>{const input=new El("input");input.dataset.filter=column;'
            "showValueFilter(input);return !valuePopover.hidden;};"
            'console.log(JSON.stringify(["Two","Hundred","HundredOne",'
            '"NinetyNineAndEmpty","HundredAndEmpty"].map(open)));',
        )
        completed = subprocess.run(
            [
                shutil.which("node"),
                str(Path(__file__).with_name("workspace_dom.js")),
                str(self.root / "out.html"),
                str(probe),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(json.loads(completed.stdout), [True, True, False, True, False])
