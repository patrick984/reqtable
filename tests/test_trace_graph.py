from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

from reqtable.core import load_config, read_csv_table
from reqtable.traceability import TRACE_MODEL_JS

UAT_CSV = Path(__file__).resolve().parent.parent / "requirements-uat.csv"


def uat_rows():
    config = load_config(None, {"id_column": "ID", "traceability": True})
    table = read_csv_table(str(UAT_CSV), config)
    return [
        dict(zip(table.headers, row)) if isinstance(row, list) else row
        for row in table.rows
    ]


HELPERS = r"""
const build=rows=>buildTraceIndex(rows,row=>String(row.ID??"").trim(),{idColumn:"ID"});
const homesOf=atlas=>new Map([...atlas.homes].map(([id,home])=>[id,`${home.x},${home.y}`]));
const moved=(before,after)=>[...before.homes.keys()].filter(id=>after.homes.has(id)
  &&(before.homes.get(id).x!==after.homes.get(id).x||before.homes.get(id).y!==after.homes.get(id).y));
const cellMates=(atlas,ids)=>new Set(ids.flatMap(id=>atlas.homes.has(id)?atlas.cells.get(atlas.homes.get(id).cell).ids:[]));
// Records whose place follows from these: derived descendants, then the tests and plans those verify against.
const lineage=(index,ids)=>{
  const result=new Set(ids);
  for(const id of result){
    const record=index.records.get(id);
    for(const edge of record?.incoming??[])if(edge.field==="Derived from")result.add(edge.record.id);
    for(const field of ["Verified by","Test plan"])for(const target of record?.outgoing.get(field)??[])result.add(target.id);
  }
  return result;
};
const intent=(focus=null,extra={})=>({focus,hops:1,expanded:new Map(),open:new Map(),...extra});
const everything=atlas=>new Map([...atlas.homes.keys()].map(id=>[id,"match"]));
"""


@unittest.skipUnless(
    shutil.which("node"), "Node is needed to exercise the report's JavaScript"
)
class TraceMapModelTests(unittest.TestCase):
    def run_js(self, assertions, rows=None):
        prefix = f"const uat={json.dumps(rows)};\n" if rows is not None else ""
        subprocess.run(
            ["node"],
            input='const assert=require("node:assert/strict");\n'
            + prefix
            + TRACE_MODEL_JS
            + HELPERS
            + assertions,
            text=True,
            check=True,
        )

    def test_every_trace_field_is_drawn_or_places_records_in_bands(self):
        self.run_js(r"""
const classified=[...Object.keys(mapFields),...mapMembershipFields];
assert.deepEqual(Object.keys(traceFields).filter(field=>!classified.includes(field)),[]);
assert.equal(new Set(classified).size,classified.length);
for(const field of Object.keys(mapFields))assert.ok(field in traceLinkLabels,field);
""")

    def test_uat_atlas_places_records_by_stage_and_owner(self):
        self.run_js(
            r"""
const index=build(uat),atlas=layoutAtlas(index);
const home=id=>atlas.homes.get(id),column=id=>atlas.columns[home(id).column].key,band=id=>atlas.bands[home(id).band].key;
assert.equal(atlas.homes.size,[...index.records.values()].filter(r=>mapLanes[r.type]).length);
assert.ok(![...atlas.homes.values()].some(h=>["System","Term","Value","Field"].includes(h.type)));
assert.deepEqual(atlas.columns.map(c=>c.key).filter(key=>!key.startsWith("req:")),["origins","tests","plans"]);
assert.equal(atlas.bands[0].key,"origins");
assert.deepEqual(atlas.bands.filter(b=>b.kind==="system").map(b=>b.system),mapSystemOrder(index).map(([r])=>r.id));
for(const record of index.records.values()){
  if(record.type!=="Requirement")continue;
  assert.equal(band(record.id),"system:"+record.outgoing.get("Owner")[0].id,record.id);
  for(const parent of record.outgoing.get("Derived from")??[])assert.ok(home(parent.id).column<home(record.id).column,record.id);
}
const positions=[...atlas.homes.values()].map(h=>`${h.x},${h.y}`);
assert.equal(new Set(positions).size,positions.length);
for(const test of [...index.records.values()].filter(r=>r.type==="Test")){
  const verifying=test.incoming.filter(e=>e.field==="Verified by").map(e=>home(e.record.id).band);
  assert.equal(home(test.id).band,verifying.length?Math.min(...verifying):atlas.bands.findIndex(b=>b.key==="unallocated"));
}
""",
            uat_rows(),
        )

    def test_layout_is_deterministic_and_ignores_row_order_across_types(self):
        self.run_js(
            r"""
const a=layoutAtlas(build(uat)),b=layoutAtlas(build(uat.map(row=>({...row}))));
assert.deepEqual(homesOf(a),homesOf(b));
const rank=row=>row.Type==="System"?3:row.Type==="Need"||row.Type==="Source"?2:row.Type==="Test plan"?1:row.Type==="Test"?0:-1;
const regrouped=[...uat].sort((x,y)=>rank(y)-rank(x));
assert.deepEqual(homesOf(layoutAtlas(build(regrouped))),homesOf(a));
assert.deepEqual(a.order,b.order);
""",
            uat_rows(),
        )

    def test_ordinary_edits_leave_almost_every_home_in_place(self):
        self.run_js(
            r"""
const before=layoutAtlas(build(uat));
const check=(rows,edited,bounded=true)=>{
  const index=build(rows),after=layoutAtlas(index),shifted=moved(before,after);
  if(bounded)assert.ok(shifted.length<=before.homes.size*0.05,`${shifted.length} of ${before.homes.size} moved`);
  const allowed=lineage(index,[...cellMates(before,edited),...cellMates(after,edited)]);
  assert.deepEqual(shifted.filter(id=>!allowed.has(id)),[],edited.join());
};
const owner=uat.find(row=>row.ID==="REQ-001").Owner;
check([...uat,{ID:"REQ-NEW",Requirement:"The report shall also do this.",Owner:owner,"Allocated to":owner}],["REQ-NEW"]);
const test=uat.find(row=>row.Type==="Test");
const target=uat.find(row=>!row.Type&&!row["Verified by"]&&row.ID!=="REQ-001");
check(uat.map(row=>row===target?{...row,"Verified by":test.ID}:row),[test.ID]);
const parents=new Set(uat.flatMap(row=>traceIds(row["Derived from"])));
const leaves=uat.filter(row=>!row.Type&&!parents.has(row.ID));
const leaf=leaves.find(row=>!row["Verified by"]);
check(uat.filter(row=>row!==leaf),[leaf.ID]);
for(const leaf of leaves)check(uat.filter(row=>row!==leaf),[leaf.ID],false);
for(const band of before.bands.filter(band=>band.system))check([...uat,{ID:"REQ-NEW",Owner:band.system}],["REQ-NEW"],false);
""",
            uat_rows(),
        )

    def test_rederiving_a_requirement_moves_only_its_family_and_their_cells(self):
        self.run_js(
            r"""
const before=layoutAtlas(build(uat));
const child=uat.find(row=>!row.Type&&row["Derived from"]);
const root=uat.find(row=>!row.Type&&!row["Derived from"]&&row.ID!==child["Derived from"]);
const index=build(uat.map(row=>row===child?{...row,"Derived from":root.ID}:row)),after=layoutAtlas(index);
const family=lineage(index,[child.ID]);
const allowed=lineage(index,[...cellMates(before,[...family]),...cellMates(after,[...family])]);
assert.ok(moved(before,after).includes(child.ID));
assert.deepEqual(moved(before,after).filter(id=>!allowed.has(id)),[]);
""",
            uat_rows(),
        )

    def test_derivation_cycles_get_finite_depths(self):
        self.run_js(r"""
const index=build([{ID:"A","Derived from":"C"},{ID:"B","Derived from":"A"},{ID:"C","Derived from":"B"},{ID:"D","Derived from":"C"}]);
const depths=derivationDepths(index);
assert.deepEqual([...depths.keys()].sort(),["A","B","C","D"]);
for(const depth of depths.values())assert.ok(Number.isFinite(depth)&&depth>=0&&depth<4);
assert.equal(depths.get("D"),depths.get("C")+1);
const atlas=layoutAtlas(index),shown=disclose(atlas,intent("A",{hops:3}),mapNoFilter,everything(atlas));
assert.deepEqual([...shown.drawn].sort(),["A","B","C"]);
assert.equal(shown.frontier.get("C").down,1);
""")

    def test_disclosure_caps_the_drawn_set_and_counts_what_it_left_out(self):
        self.run_js(r"""
const rows=[{ID:"SYS",Type:"System"},{ID:"T",Type:"Test"}];
for(let i=0;i<1000;i++)rows.push({ID:`R${String(i).padStart(4,"0")}`,Owner:"SYS","Verified by":"T",Origin:i===900?"Self-derived":""});
rows.push({ID:"R0999-FAIL","Verified by":"T",Owner:"SYS",Compliance:"Non-compliant"},{ID:"P",Type:"Test plan"});
rows.find(row=>row.ID==="T")["Test plan"]="P";
const index=build(rows),atlas=layoutAtlas(index),visible=everything(atlas);
const shown=disclose(atlas,intent("T"),mapNoFilter,visible);
assert.equal(shown.drawn.size,mapMetrics.drawn);
assert.equal(shown.truncated,1001-(mapMetrics.drawn-2));
assert.deepEqual(shown.frontier.get("T"),{up:shown.truncated,down:0,filtered:0});
assert.ok(shown.drawn.has("P"));
const flagged=index.issues.map(issue=>issue.id).filter(id=>id?.startsWith("R"));
assert.ok(flagged.length&&flagged.every(id=>shown.drawn.has(id)));
assert.deepEqual(disclose(atlas,intent("T"),mapNoFilter,visible),shown);
assert.ok(shown.edges.every(edge=>shown.drawn.has(edge.from)&&shown.drawn.has(edge.to)));

const small=disclose(atlas,intent("R0001"),mapNoFilter,visible);
assert.deepEqual([...small.drawn],["R0001","T"]);
assert.deepEqual(small.frontier.get("T"),{up:1000,down:1,filtered:0});
const opened=disclose(atlas,intent("R0001",{expanded:new Map([["T",new Set(["down"])]])}),mapNoFilter,visible);
assert.ok(opened.drawn.has("P"));
assert.equal(opened.frontier.get("T").down,0);

const lane=mapVisibility(index,atlas,{...mapNoFilter,lanes:new Set(["plans"])},{systems:null,unallocated:false});
const laneless=disclose(atlas,intent("T"),mapNoFilter,lane,5000);
assert.ok(!laneless.drawn.has("P"));
assert.deepEqual(laneless.frontier.get("T"),{up:0,down:0,filtered:1});
const fieldless=disclose(atlas,intent("T"),{...mapNoFilter,fields:new Set(["Verified by"])},visible);
assert.deepEqual([...fieldless.drawn],["T","P"]);
assert.equal(fieldless.frontier.get("T").filtered,1001);

const cell=atlas.homes.get("R0001").cell,size=atlas.cells.get(cell).ids.length;
const paged=disclose(atlas,intent(null,{open:new Map([[cell,2]])}),mapNoFilter,visible);
assert.equal(paged.drawn.size,2*mapMetrics.page);
assert.ok(size>2*mapMetrics.page);
assert.equal(disclose(atlas,intent(),mapNoFilter,visible).drawn.size,0);
assert.equal(disclose(atlas,intent("GONE",{expanded:new Map([["GONE",new Set(["up"])]])}),mapNoFilter,visible).drawn.size,0);
""")

    def test_visibility_hides_lanes_and_dims_for_every_other_layer(self):
        self.run_js(r"""
const rows=[
  {ID:"ROOT",Type:"System"},{ID:"A",Type:"System","Part of":"ROOT"},{ID:"B",Type:"System","Part of":"ROOT"},
  {ID:"SRC",Type:"Source",Name:"Spec"},
  {ID:"R1",Name:"Alpha",Requirement:"Shall glow.",Owner:"A","Allocated to":"A; B","Verified by":"T1",Compliance:"Compliant"},
  {ID:"R2",Requirement:"Shall hum.",Owner:"B","Allocated to":"B"},
  {ID:"R3",Requirement:"Shall rest."},
  {ID:"T1",Type:"Test",Result:"Failed"},
];
const index=build(rows),atlas=layoutAtlas(index),none={systems:null,unallocated:false};
const show=(filter,scope=none)=>Object.fromEntries(mapVisibility(index,atlas,{...mapNoFilter,...filter},scope));
assert.ok(Object.values(show({})).every(state=>state==="match"));
assert.deepEqual(show({lanes:new Set(["tests"])}).T1,"hidden");
assert.deepEqual(show({tones:new Set(["failed"])}),{SRC:"dim",R1:"dim",R2:"dim",R3:"dim",T1:"match"});
assert.deepEqual(show({tones:new Set(["passed","open"])}),{SRC:"dim",R1:"match",R2:"match",R3:"match",T1:"dim"});
assert.equal(show({findings:true}).R1,"match");
assert.equal(show({findings:true}).R2,"dim");
assert.deepEqual(show({query:"  ALPHA "}),{SRC:"dim",R1:"match",R2:"dim",R3:"dim",T1:"dim"});
assert.equal(show({query:"hum"}).R2,"match");
assert.deepEqual(show({},{systems:new Set(["B"]),unallocated:false}),{SRC:"match",R1:"match",R2:"match",R3:"dim",T1:"dim"});
assert.deepEqual(show({},{systems:null,unallocated:true}),{SRC:"match",R1:"dim",R2:"dim",R3:"match",T1:"dim"});
assert.equal(show({lanes:new Set(["requirements"]),query:"alpha"}).R1,"hidden");
const summary=cellSummaries(atlas,mapVisibility(index,atlas,{...mapNoFilter,tones:new Set(["failed"])},none));
assert.deepEqual(summary.get(atlas.homes.get("T1").cell),{total:1,matching:1,passed:0,failed:1,blocked:0,open:0,none:0,findings:0});
assert.equal(summary.get(atlas.homes.get("R1").cell).findings,1);
const bundles=mapBundles(atlas,mapNoFilter,mapVisibility(index,atlas,mapNoFilter,none));
assert.deepEqual(bundles.map(b=>[b.from,b.to,b.count]),[[atlas.homes.get("R1").cell,atlas.homes.get("T1").cell,1]]);
assert.deepEqual(mapBundles(atlas,{...mapNoFilter,fields:new Set(["Verified by"])},mapVisibility(index,atlas,mapNoFilter,none)),[]);
""")

    def test_actions_follow_the_trace_fields_each_type_can_set(self):
        self.run_js(r"""
const labels=(type,develop)=>mapActions({type},develop).map(action=>action.label);
const common=["Focus here","Links","Show in grid","Expand upstream","Expand downstream"];
for(const type of Object.keys(mapLanes))assert.deepEqual(labels(type,false),common);
assert.deepEqual(labels("Requirement",true),[...common,"Allocate to…","Set owner…","Link parent requirement…",
  "Link need or source…","Link test…","Add child requirement…"]);
assert.deepEqual(labels("Test",true),[...common,"Set test plan…"]);
assert.deepEqual(labels("Need",true),[...common,"Link need or source…"]);
assert.deepEqual(labels("Change request",true),[...common,"Link affected record…"]);
assert.deepEqual(labels("Source",true),common);
for(const type of Object.keys(mapLanes)){
  for(const action of mapActions({type},true).filter(action=>action.id==="link"))assert.ok(traceFields[action.field].from.includes(type));
}
""")

    def test_snapshots_round_trip_and_drop_anything_unknown(self):
        self.run_js(
            r"""
const atlas=layoutAtlas(build(uat)),cell=atlas.homes.get("REQ-001").cell;
const disclosure={focus:"REQ-001",hops:2,expanded:new Map([["REQ-003",new Set(["up","down"])]]),open:new Map([[cell,1]])};
const filter={lanes:new Set(["plans"]),fields:new Set(["Source refs"]),tones:new Set(["failed"]),findings:true,query:"offline"};
const copy=JSON.parse(JSON.stringify(mapSnapshot(disclosure,filter)));
assert.deepEqual(parseMapSnapshot(copy,atlas),{disclosure,filter});
const empty={disclosure:{focus:null,hops:1,expanded:new Map(),open:new Map()},filter:mapNoFilter};
for(const junk of [null,undefined,"x",42,[],{focus:{},hops:"2",expanded:"no",open:{}}])assert.deepEqual(parseMapSnapshot(junk,atlas),empty);
const parsed=parseMapSnapshot({focus:"SYS-REPORT",hops:9,expanded:[["GONE",["up"]],["REQ-001",["sideways"]],["REQ-002",["down","down"]],"bad"],
  open:[["nowhere",1],[cell,"many"],[cell,3]],lanes:["plans","moon"],fields:["Part of","Affects"],tones:["failed","weird"],findings:"yes",query:7},atlas);
assert.deepEqual(parsed.disclosure,{focus:null,hops:1,expanded:new Map([["REQ-002",new Set(["down"])]]),open:new Map([[cell,1]])});
assert.deepEqual(parsed.filter,{lanes:new Set(["plans"]),fields:new Set(["Affects"]),tones:new Set(["failed"]),findings:false,query:""});
""",
            uat_rows(),
        )

    def test_geometry_helpers_cull_route_fit_and_move(self):
        self.run_js(
            r"""
const atlas=layoutAtlas(build(uat)),visible=everything(atlas);
const shown=disclose(atlas,intent("REQ-003",{hops:2}),mapNoFilter,visible);
const all=frameFor(atlas,shown,{x0:-1e9,y0:-1e9,x1:1e9,y1:1e9});
assert.equal(all.nodes.length,shown.drawn.size);
assert.equal(all.tiles.length,atlas.cells.size);
assert.deepEqual(frameFor(atlas,shown,{x0:-500,y0:-500,x1:-400,y1:-400}),{tiles:[],nodes:[],edges:[]});
for(const edge of shown.edges)assert.match(routeEdge(atlas,edge),/^M[-\d. ]+[HC]/);
const viewport={w:1200,h:700,left:150,top:26};
const camera=fitCamera(atlas,[...shown.drawn],viewport);
for(const id of shown.drawn){
  const {x,y}=atlas.homes.get(id),sx=(x-camera.x)*camera.scale,sy=(y-camera.y)*camera.scale;
  assert.ok(sx>=viewport.left&&sx<=viewport.w&&sy>=viewport.top&&sy<=viewport.h,id);
}
assert.equal(fitCamera(atlas,[...shown.drawn],viewport,camera),camera);
assert.notEqual(fitCamera(atlas,[atlas.order.at(-1)],viewport,{x:-1e5,y:-1e5,scale:1}).x,-1e5);
const points=new Map([["a",{x:0,y:0}],["b",{x:100,y:5}],["c",{x:60,y:80}],["d",{x:-50,y:0}]]);
assert.equal(nearestInDirection(points,"a","right"),"b");
assert.equal(nearestInDirection(points,"a","down"),"c");
assert.equal(nearestInDirection(points,"a","left"),"d");
assert.equal(nearestInDirection(points,"a","up"),null);
assert.deepEqual(["overview","compact","card"],[0.2,0.5,1].map(detailFor));
""",
            uat_rows(),
        )

    def test_map_view_shows_scope_map_filters_and_links(self):
        self.run_js(r"""
const bar=options=>workspaceControls({view:"map",develop:true,systemScope:true,modes:false,matrix:false,system:"",glossaryKind:"terms",...options});
assert.deepEqual(bar({}),["trace-scope","trace-map-filters","trace-selected-links"]);
assert.deepEqual(bar({system:"SYS"}),["trace-scope","trace-descendants","trace-map-filters","trace-selected-links"]);
""")

    def test_layout_of_five_thousand_rows_stays_fast(self):
        self.run_js(
            r"""
const rows=uat.filter(row=>row.Type);
const requirements=uat.filter(row=>!row.Type);
for(let copy=0;rows.length<5000;copy++){
  const rename=id=>/^(PILOT-)?REQ/.test(id)?`${id}-${copy}`:id;
  for(const row of requirements){
    rows.push({...row,ID:rename(row.ID),"Derived from":traceIds(row["Derived from"]).map(rename).join("; ")});
  }
}
const index=build(rows),times=[];
for(let run=0;run<5;run++){
  const started=performance.now();
  layoutAtlas(index);
  times.push(performance.now()-started);
}
times.sort((a,b)=>a-b);
assert.ok(index.records.size>=5000);
assert.ok(times[2]<60,`median layoutAtlas ${times[2].toFixed(1)} ms`);
console.log(`layoutAtlas 5000 rows: median ${times[2].toFixed(1)} ms`);
""",
            uat_rows(),
        )


if __name__ == "__main__":
    unittest.main()
