from __future__ import annotations

import shutil
import subprocess
import unittest
from pathlib import Path

from tests.generator_support import CliCase

NODE = shutil.which("node")
WORKSPACE_DOM = Path(__file__).with_name("workspace_dom.js")
CSV = "ID,Requirement\nREQ-1,One.\nREQ-2,Two.\n"

PROBE = r"""
const wrap=__get(".table-wrap");
Object.assign(wrap,{clientHeight:700,scrollHeight:700});
wrap.getBoundingClientRect=()=>({left:0,top:300,right:700,bottom:1000});
const toolbar=__get(".toolbar");
toolbar.getBoundingClientRect=()=>({left:0,top:0,right:700,bottom:40});
const page=document.scrollingElement;
page.scrollTop=0;
document.documentElement.clientHeight=800;
const cellAt=(top,bottom)=>{
  const cell=new El("cell");
  cell.getBoundingClientRect=()=>({left:10,right:90,top:top+300-page.scrollTop,bottom:bottom+300-page.scrollTop});
  return cell;
};
wrap.scrollHeight=2000;
ensureCellVisible(cellAt(100,150));
assert.equal(wrap.scrollTop,0,"a scrolling wrapper is left alone for a visible cell");
wrap.scrollHeight=700;
ensureCellVisible(cellAt(1200,1300));
assert.equal(wrap.scrollTop,0);
assert.equal(page.scrollTop,1300+300-(800-2));
const hidden=new El("cell");
hidden.getBoundingClientRect=()=>({left:10,right:90,top:10-(page.scrollTop-802),bottom:50-(page.scrollTop-802)});
ensureCellVisible(hidden);
assert.equal(page.scrollTop,802-30,"a cell under the sticky toolbar scrolls the page back up");
"""

STATIC_TOOLBAR_PROBE = r"""
const wrap=__get(".table-wrap");
Object.assign(wrap,{clientHeight:700,scrollHeight:700});
const page=document.scrollingElement;
document.documentElement.clientHeight=800;
wrap.getBoundingClientRect=()=>({left:0,top:300-page.scrollTop,right:700,bottom:1000-page.scrollTop});
const toolbar=__get(".toolbar");
toolbar.getBoundingClientRect=()=>({left:0,top:0-page.scrollTop,right:700,bottom:40-page.scrollTop});
const cell=new El("cell");
cell.getBoundingClientRect=()=>({left:10,right:90,top:1200-page.scrollTop,bottom:1250-page.scrollTop});
page.scrollTop=2000;
ensureCellVisible(cell);
const rect=cell.getBoundingClientRect();
assert.ok(rect.top>=0&&rect.bottom<=800,`cell is off screen: top ${rect.top}`);
"""


@unittest.skipUnless(NODE, "Node is needed to exercise the report's JavaScript")
class KeyboardScrollTests(CliCase):
    def test_selection_scrolls_the_page_when_the_table_wrapper_does_not(self) -> None:
        source = self.write("a.csv", CSV)
        result = self.generate(source, "--id-column", "ID")
        self.assertEqual(result.code, 0, result.stderr)
        probe = self.write("probe.js", PROBE)
        completed = subprocess.run(
            [NODE, str(WORKSPACE_DOM), str(self.root / "out.html"), str(probe)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_selection_above_the_viewport_scrolls_back_when_the_toolbar_is_static(
        self,
    ) -> None:
        source = self.write("a.csv", CSV)
        result = self.generate(source, "--id-column", "ID")
        self.assertEqual(result.code, 0, result.stderr)
        probe = self.write("probe.js", STATIC_TOOLBAR_PROBE)
        completed = subprocess.run(
            [NODE, str(WORKSPACE_DOM), str(self.root / "out.html"), str(probe)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)


if __name__ == "__main__":
    unittest.main()
