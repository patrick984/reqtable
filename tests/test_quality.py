import shutil
import subprocess
import unittest

from reqtable.checks import CHECKS_JS
from reqtable.quality import QUALITY_JS


@unittest.skipUnless(
    shutil.which("node"), "Node is needed to exercise the report's JavaScript"
)
class QualityTests(unittest.TestCase):
    def test_source_offsets_and_content_bound_dismissals(self):
        script = """
const assert=require("node:assert/strict");
const $=()=>null;
const data={meta:{idColumn:"ID"},options:{},source:{new:{headers:["ID","Requirement","Verification"]}}};
const rowId=row=>row.ID;
const row={ID:"R1",Requirement:"The system shall ignore `quickly` and respond quickly, then retry quickly."};
const state={currentRows:[row],qualityReview:{settings:{},dismissals:[]}};
let dataVersion=0;
const updateDirty=()=>{dataVersion++;};
"""
        script += CHECKS_JS + QUALITY_JS.split("function underlineQualityPhrases", 1)[0]
        script += """
quality.checked=true;
scanQuality();
const findings=()=>quality.findings.get("R1")?.get("Requirement")??[];
const [first,second]=findings();
assert.equal(findings().length,2);
assert.equal(first.start,row.Requirement.indexOf("quickly,"));
assert.equal(second.start,row.Requirement.lastIndexOf("quickly"));
state.qualityReview.dismissals.push({id:"R1",column:"Requirement",value:row.Requirement,
    ...first,obligation:null,reason:"Accepted"});
updateDirty();
scanQuality();
assert.deepEqual(findings(),[second]);
assert.equal(quality.dismissed[0].reason,"Accepted");
row.Requirement+=" After startup.";
updateDirty();
scanQuality();
assert.equal(findings().length,2);
assert.equal(quality.dismissed.length,0);
state.qualityReview.settings={required_columns:["Verification"],obligation:null,
    disabled_rules:["ambiguous-timing"]};
updateDirty();
scanQuality();
assert.deepEqual(findings(),[]);
assert.equal(quality.findings.get("R1").get("Verification")[0].rule,"missing-content");
state.qualityReview.settings={required_columns:["Verification"]};
data.options={checks:{advisory:{Priority:["Advice"]}}};
row.Requirement="The operator may retry quickly.";
const rules=()=>[...quality.findings.get("R1")??[]].flatMap(([column,issues])=>issues.map(issue=>column+":"+issue.rule));
updateDirty();
scanQuality();
assert.deepEqual(rules(),["Requirement:ambiguous-timing","Requirement:missing-obligation","Verification:missing-content"]);
row.Verification="N/A";
updateDirty();
scanQuality();
assert.ok(rules().includes("Verification:missing-content"));
row.Priority="advice";
updateDirty();
scanQuality();
assert.deepEqual(rules(),["Requirement:ambiguous-timing"]);
"""
        subprocess.run(["node"], input=script, text=True, check=True)
