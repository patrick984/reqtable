"""REQ-241 and REQ-245: the quality scan rules and the dismissal flow, run
under node with a stub DOM (characterisation tests; they pass on main)."""

from __future__ import annotations

import shutil
import subprocess
import unittest

from reqtable.checks import CHECKS_JS
from reqtable.quality import QUALITY_JS

STUB = r"""
const assert=require("node:assert/strict");
class El{
  constructor(tag="div"){this.tag=tag;this.children=[];this.listeners={};this.dataset={};this.value="";
    this.textContent="";this.hidden=false;this.checked=false;this.validity="";
    this.classList={toggle(){},add(){},remove(){}};this.parentElement=null;this.scrollTop=0;}
  addEventListener(type,fn){(this.listeners[type]??=[]).push(fn);}
  fire(type,event={}){for(const fn of this.listeners[type]??[])fn({preventDefault(){},target:this,...event});}
  append(...nodes){for(const n of nodes){if(n&&typeof n==="object")n.parentElement=this;this.children.push(n);}}
  replaceChildren(...nodes){this.children=[];this.append(...nodes);}
  setAttribute(){} focus(){} close(){} showModal(){}
  setCustomValidity(text){this.validity=text;} reportValidity(){return !this.validity;}
  querySelector(){return null;} querySelectorAll(){return [];}
  all(){return this.children.flatMap(c=>c instanceof El?[c,...c.all()]:[]);}
  buttons(label){return this.all().filter(e=>e.tag==="button"&&e.textContent===label);}
}
const elements=new Map();
const $=selector=>{if(!elements.has(selector)){const el=new El();el.parentElement=new El();elements.set(selector,el);}return elements.get(selector);};
const document={createElement:tag=>new El(tag)};
const data={meta:{idColumn:"ID"},options:{},source:{new:{headers:["ID","Requirement"]}}};
const rowId=row=>row.ID;
const row={ID:"R1",Requirement:"The system shall respond quickly."};
const state={currentRows:[row],editingCell:null,qualityReview:{settings:{},dismissals:[]}};
let dataVersion=0,renders=0;
const updateDirty=()=>{dataVersion++;};
const render=()=>{renders++;scanQuality();renderQualityPanel();};
const grid={display:[{id:"R1"}]};
const visibleColumns=()=>[{name:"Requirement"}];
const columnLabel=name=>name;
const findRow=id=>state.currentRows.find(r=>rowId(r)===id);
const findCurrentRow=findRow;
"""


def run(body: str, *, whole: bool = False) -> None:
    quality = (
        QUALITY_JS if whole else QUALITY_JS.split("function underlineQualityPhrases")[0]
    )
    subprocess.run(
        ["node"],
        input=STUB + CHECKS_JS + quality + body,
        text=True,
        check=True,
    )


@unittest.skipUnless(
    shutil.which("node"), "Node is needed to exercise the report's JavaScript"
)
class QualityRuleTests(unittest.TestCase):
    def test_each_rule_reports_its_name_and_source_offset(self):
        run(r"""
const lint=text=>lintRequirementField(text,true).map(i=>[i.rule,i.start]);
const only=(text,rule)=>lintRequirementField(text,true).filter(i=>i.rule===rule).map(i=>i.start);
assert.deepEqual(only("The system shall do it, TBD.","placeholder"),["The system shall do it, TBD.".indexOf("TBD")]);
assert.deepEqual(only("The system shall use A and/or B.","ambiguous-choice"),["The system shall use A and/or B.".indexOf("and/or")]);
assert.deepEqual(only("The system shall act as needed.","ambiguous-condition"),["The system shall act as needed.".indexOf("as needed")]);
assert.deepEqual(only("The system shall act promptly.","ambiguous-timing"),["The system shall act promptly.".indexOf("promptly")]);
assert.deepEqual(only("The system shall list a, b, etc.","open-ended-list"),["The system shall list a, b, etc.".indexOf("etc.")]);
assert.deepEqual(lint("The system shall do it shall."),[["multiple-obligations","The system shall do it shall.".lastIndexOf("shall")]]);
assert.deepEqual(lint("The system will do it."),[["missing-obligation",0]]);
assert.deepEqual(lint("   "),[["missing-content",0]]);
assert.deepEqual(lint("The system shall do it."),[]);
""")

    def test_scan_covers_every_current_row_and_refreshes_after_an_edit(self):
        run(r"""
state.currentRows.push({ID:"R2",Requirement:"The system shall act TBD."},
  {ID:"R3",Requirement:"The system shall act."});
quality.checked=true;
scanQuality();
assert.deepEqual([...quality.findings.keys()],["R1","R2"]);
assert.equal(quality.findings.get("R2").get("Requirement")[0].rule,"placeholder");
state.currentRows[0].Requirement="The system shall respond within 2 s.";
state.currentRows[2].Requirement="The system shall act as needed.";
updateDirty();
scanQuality();
assert.deepEqual([...quality.findings.keys()],["R2","R3"]);
""")


@unittest.skipUnless(
    shutil.which("node"), "Node is needed to exercise the report's JavaScript"
)
class QualityDismissalTests(unittest.TestCase):
    SETUP = r"""
quality.checked=true;
qualityPanel.hidden=false;
render();
const list=$("#quality-findings"),input=$("#quality-dismiss-reason");
const dismiss=()=>{list.buttons("Dismiss…")[0].fire("click");};
const submit=()=>$("#quality-dismiss-form").fire("submit");
const restore=()=>{$("#quality-show-dismissed").checked=true;$("#quality-show-dismissed").fire("change");
  list.buttons("Restore finding")[0].fire("click");};
"""

    def test_blank_reason_is_rejected_and_a_reason_dismisses_the_finding(self):
        run(
            self.SETUP
            + r"""
assert.equal(quality.findings.get("R1").get("Requirement").length,1);
dismiss();
input.value="   ";
submit();
assert.equal(state.qualityReview.dismissals.length,0);
assert.match(input.validity,/Enter a reason/);
input.value=" Agreed with the customer ";
submit();
assert.equal(state.qualityReview.dismissals.length,1);
assert.equal(state.qualityReview.dismissals[0].reason,"Agreed with the customer");
assert.equal(quality.findings.has("R1"),false);
assert.equal(quality.dismissed.length,1);
""",
            whole=True,
        )

    def test_dismissed_findings_are_listed_with_reason_and_can_be_restored(self):
        run(
            self.SETUP
            + r"""
dismiss();input.value="Accepted";submit();
$("#quality-show-dismissed").checked=true;
renderQualityPanel();
const card=list.children.find(c=>c.all().some(e=>e.textContent==="Accepted"));
assert.ok(card,"dismissed card shows the reason");
assert.equal(card.buttons("Restore finding").length,1);
card.buttons("Restore finding")[0].fire("click");
assert.deepEqual(state.qualityReview.dismissals,[]);
assert.equal(quality.findings.get("R1").get("Requirement").length,1);
assert.deepEqual(quality.dismissed,[]);
""",
            whole=True,
        )

    def test_editing_the_field_content_ends_the_earlier_dismissal(self):
        run(
            self.SETUP
            + r"""
dismiss();input.value="Accepted";submit();
assert.equal(quality.findings.has("R1"),false);
row.Requirement="The system shall respond quickly to users.";
updateDirty();
scanQuality();
assert.equal(quality.findings.get("R1").get("Requirement").length,1);
assert.deepEqual(quality.dismissed,[]);
""",
            whole=True,
        )
