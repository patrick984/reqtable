from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

from reqtable.core import load_config, read_csv_table
from reqtable.trace_graph import GRAPH_UI_JS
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

    def test_every_trace_field_is_drawn_or_shown_as_an_allocation(self):
        self.run_js(r"""
const classified=[...Object.keys(mapFields),...mapMembershipFields];
assert.deepEqual(Object.keys(traceFields).filter(field=>!classified.includes(field)),[]);
assert.equal(new Set(classified).size,classified.length);
for(const field of Object.keys(mapFields))assert.ok(field in traceLinkLabels,field);
""")

    def test_actions_follow_the_trace_fields_each_type_can_set(self):
        self.run_js(r"""
const labels=(type,develop)=>mapActions({type},develop).map(action=>action.label);
const common=["Focus here","Links","Show in grid"];
for(const type of Object.keys(mapLanes))assert.deepEqual(labels(type,false),common);
assert.deepEqual(labels("Requirement",true),[...common,"Allocate to…","Link parent requirement…",
  "Link need or source…","Link test…","Add child requirement…"]);
assert.deepEqual(labels("Test",true),[...common,"Set test plan…"]);
assert.deepEqual(labels("Need",true),[...common,"Link need or source…"]);
assert.deepEqual(labels("Change request",true),[...common,"Link affected record…"]);
assert.deepEqual(labels("Source",true),common);
for(const type of Object.keys(mapLanes)){
  for(const action of mapActions({type},true).filter(action=>action.id==="link"))assert.ok(traceFields[action.field].from.includes(type));
}
""")

    def test_map_view_shows_scope_map_filters_and_links(self):
        self.run_js(r"""
const bar=options=>workspaceControls({view:"map",develop:true,systemScope:true,modes:false,matrix:false,system:"",glossaryKind:"terms",...options});
assert.deepEqual(bar({}),["trace-scope","trace-map-filters","trace-selected-links"]);
assert.deepEqual(bar({system:"SYS"}),["trace-scope","trace-descendants","trace-map-filters","trace-selected-links"]);
""")

    def test_neighbourhood_places_records_by_signed_distance(self):
        self.run_js(r"""
const rows=[
  {ID:"SYS",Type:"System"},{ID:"OTHER",Type:"System"},{ID:"SRC",Type:"Source"},{ID:"NEED",Type:"Need"},
  {ID:"P",Requirement:"Parent.","Source refs":"SRC",Category:"A","Allocated to":"SYS"},
  {ID:"Y",Requirement:"Loops back.","Derived from":"F",Category:"A","Allocated to":"SYS"},
  {ID:"F",Requirement:"Focus.","Derived from":"P; Y","Source refs":"NEED","Verified by":"T1",Category:"B","Allocated to":"OTHER"},
  {ID:"C1","Derived from":"F","Verified by":"T2",Category:"A","Allocated to":"SYS"},
  {ID:"C2","Derived from":"F","Source refs":"SRC",Category:"B","Allocated to":"OTHER"},
  {ID:"G","Derived from":"C1",Category:"A"},
  {ID:"T1",Type:"Test","Test plan":"TP"},{ID:"T2",Type:"Test"},{ID:"TP",Type:"Test plan"},
  {ID:"CR",Type:"Change request",Affects:"F; SYS"},
];
const index=build(rows),none={systems:null,unallocated:false},all=()=>100;
const hood=(depth,filter={},scope=none)=>neighbourhood(index,{focus:"F",depth,pages:new Map(),selected:null},{...mapNoFilter,...filter},scope,all);
const ids=result=>Object.fromEntries(result.columns.map(column=>[column.column,column.entries.map(entry=>entry.id)]));
assert.deepEqual(ids(hood(1)),{"-1":["NEED","P","Y","CR"],0:["F"],1:["C1","C2","T1"]});
const deep=hood(3);
assert.deepEqual(ids(deep),{"-2":["SRC"],"-1":["NEED","P","Y","CR"],0:["F"],1:["C1","C2","T1"],2:["G","T2","TP"]});
assert.deepEqual(deep.columns.find(column=>column.column===2).entries.find(entry=>entry.id==="G"),{id:"G",column:2,lane:"requirements",via:["C1"]});
assert.deepEqual(hood(1).more,{up:true,down:true});
assert.deepEqual(deep.more,{up:false,down:false});
const column=Object.fromEntries(deep.columns.flatMap(c=>c.entries.map(entry=>[entry.id,c.column])));
assert.equal(deep.edges.length,11);
for(const edge of deep.edges)assert.equal(column[edge.to]-column[edge.from],1,`${edge.from}→${edge.to}`);
assert.ok(deep.edges.some(edge=>edge.from==="Y"&&edge.to==="F"));
assert.deepEqual(Object.fromEntries(deep.skips),{C2:["SRC"],SRC:["C2"]});

const category=hood(2,{category:"A"});
assert.deepEqual(ids(category)[1],["C1","T1"]);
assert.equal(category.columns.find(c=>c.column===1).filtered,1);
assert.deepEqual(ids(category)[0],["F"]);
const scoped=hood(2,{},{systems:new Set(["SYS"]),unallocated:false});
assert.deepEqual(ids(scoped),{"-2":["SRC"],"-1":["NEED","P","Y","CR"],0:["F"],1:["C1","T1"],2:["T2","TP"]});
assert.deepEqual(scoped.columns.map(c=>c.filtered),[0,0,0,1,1]);
const laneless=hood(1,{lanes:new Set(["tests"])});
assert.deepEqual(ids(laneless)[1],["C1","C2"]);
assert.equal(laneless.columns.find(c=>c.column===1).filtered,1);
assert.deepEqual(ids(hood(1,{fields:new Set(["Verified by"])}))[1],["C1","C2"]);
assert.deepEqual(ids(hood(3,{tones:new Set(["failed"]),findings:true,query:"nothing"})),ids(deep));
assert.equal(neighbourhood(index,{focus:"SYS",depth:1,pages:new Map(),selected:null},mapNoFilter,none,all),null);
assert.equal(neighbourhood(index,{focus:"GONE",depth:1,pages:new Map(),selected:null},mapNoFilter,none,all),null);
""")

    def test_neighbourhood_pages_a_crowded_column(self):
        self.run_js(r"""
const rows=[{ID:"HUB",Type:"Source"}];
for(let i=0;i<30;i++)rows.push({ID:`R${String(i).padStart(2,"0")}`,"Source refs":"HUB"});
rows.find(row=>row.ID==="R07")["Derived from"]="MISSING";
const index=build(rows),none={systems:null,unallocated:false};
assert.ok(mapFindings(index).has("R07"));
const page=pages=>neighbourhood(index,{focus:"HUB",depth:1,pages,selected:"R22"},mapNoFilter,none,()=>5).columns.find(c=>c.column===1);
const first=page(new Map());
assert.deepEqual(first.entries.map(entry=>entry.id),["R00","R01","R02","R07","R22"]);
assert.equal(first.hidden,25);
const second=page(new Map([[1,2]]));
assert.equal(second.entries.length,10);
assert.equal(second.hidden,20);
assert.ok(second.entries.some(entry=>entry.id==="R22"));
""")

    def test_layout_fits_the_viewport_and_keeps_lines_in_gutters(self):
        self.run_js(
            r"""
const index=build(uat),none={systems:null,unallocated:false};
const hood=neighbourhood(index,{focus:"SRC-BASELINE",depth:3,pages:new Map(),selected:null},mapNoFilter,none,()=>100);
assert.ok(hood.columns.length>=3);
for(const w of [500,800,1200,2400]){
  const layout=layoutHood(hood,new Map([["REQ-001",160]]),{w,h:600}),n=layout.columnsShown.length;
  assert.ok(n===1||n*mapMetrics.minW+(n-1)*mapMetrics.gutter<=w-2*mapMetrics.pad,`${n} columns in ${w}px`);
  assert.ok(layout.width>=mapMetrics.minW&&layout.width<=mapMetrics.maxW);
  assert.equal(n+layout.moreLeft+layout.moreRight,hood.columns.length);
  assert.ok(layout.columnsShown.some(column=>column.column===0));
  const boxes=[...layout.cards.values()];
  assert.ok(layout.edges.length||n===1);
  for(const edge of layout.edges){
    const a=layout.cards.get(edge.from),b=layout.cards.get(edge.to);
    assert.equal(b.column-a.column,1);
    assert.deepEqual([edge.x1,edge.x2],[a.x+a.w,b.x]);
    assert.ok(!boxes.some(box=>box.x<edge.x2&&box.x+box.w>edge.x1),`${edge.from}→${edge.to} crosses a card`);
  }
  for(const a of boxes)for(const b of boxes)if(a!==b&&a.column===b.column)assert.ok(a.y+a.h<=b.y||b.y+b.h<=a.y);
  for(const box of boxes){
    assert.ok(box.x>=layout.bounds.x0&&box.x+box.w<=layout.bounds.x1&&box.y>=layout.bounds.y0&&box.y+box.h<=layout.bounds.y1);
  }
}
assert.deepEqual(layoutHood(hood,new Map(),{w:800,h:600}),layoutHood(hood,new Map(),{w:800,h:600}));
const again=neighbourhood(build(uat.map(row=>({...row}))),{focus:"SRC-BASELINE",depth:3,pages:new Map(),selected:null},mapNoFilter,none,()=>100);
assert.deepEqual(again,hood);
const focus=layoutHood(hood,new Map(),{w:1200,h:600}).cards.get("SRC-BASELINE");
assert.equal(focus.y+focus.h/2,0);
""",
            uat_rows(),
        )

    def test_barycentre_order_crosses_no_more_lines_than_id_order(self):
        self.run_js(
            r"""
const index=build(uat),none={systems:null,unallocated:false};
const crossings=layout=>{
  const lines=layout.edges.map(edge=>[layout.cards.get(edge.from),layout.cards.get(edge.to)]);
  let count=0;
  for(let i=0;i<lines.length;i++)for(let j=i+1;j<lines.length;j++){
    const [a1,a2]=lines[i],[b1,b2]=lines[j];
    if(a1.column===b1.column&&(a1.y-b1.y)*(a2.y-b2.y)<0)count++;
  }
  return count;
};
for(const focus of ["SRC-BASELINE","TP-UNIT"]){
  const hood=neighbourhood(index,{focus,depth:2,pages:new Map(),selected:null},mapNoFilter,none,()=>1000);
  const byId={...hood,columns:hood.columns.map(column=>({...column,
    entries:[...column.entries].sort((a,b)=>mapLaneRank[a.lane]-mapLaneRank[b.lane]||mapOrder(a.id,b.id))}))};
  const viewport={w:4000,h:800},ours=crossings(layoutHood(hood,new Map(),viewport)),plain=crossings(layoutHood(byId,new Map(),viewport));
  assert.ok(ours<=plain,`${focus}: ${ours} crossings against ${plain} in id order`);
  console.log(`${focus}: ${ours} crossings, ${plain} in id order`);
}
""",
            uat_rows(),
        )

    def test_camera_never_loses_the_content(self):
        self.run_js(r"""
const viewport={w:800,h:400},small={x0:0,y0:-50,x1:300,y1:50};
const fixed=clampCamera({x:5,y:5,scale:1},small,viewport);
for(const camera of [{x:-1e4,y:1e4,scale:1},{x:0,y:0,scale:1}])assert.deepEqual(clampCamera(camera,small,viewport),fixed);
assert.equal((150-fixed.x)*fixed.scale,viewport.w/2);
assert.equal((0-fixed.y)*fixed.scale,viewport.h/2);
const big={x0:0,y0:-1000,x1:2000,y1:1000};
for(const scale of [0.6,1,1.5])for(const x of [-1e5,0,1e5])for(const y of [-1e5,0,1e5]){
  const camera=clampCamera({x,y,scale},big,viewport),edge=value=>(value-camera.x)*scale,row=value=>(value-camera.y)*scale;
  assert.ok(edge(big.x0)<=40+1e-9&&edge(big.x1)>=viewport.w-40-1e-9,`x ${x} at ${scale}`);
  assert.ok(row(big.y0)<=40+1e-9&&row(big.y1)>=viewport.h-40-1e-9,`y ${y} at ${scale}`);
}
assert.deepEqual(clampCamera({x:100,y:-300,scale:1},big,viewport),{x:100,y:-300,scale:1});
""")

    def test_card_text_limits_and_fallbacks(self):
        self.run_js(r"""
const card=(row,expanded=true)=>cardText({row},expanded);
assert.deepEqual(card({Requirement:"x".repeat(700)}),{text:"x".repeat(599)+"…",truncated:true});
assert.deepEqual(card({Requirement:"x".repeat(600)}),{text:"x".repeat(600),truncated:false});
assert.equal(card({Requirement:"x".repeat(700)},false).text.length,mapMetrics.clampLimit);
assert.equal(card({Requirement:" Shall glow. ",Name:"Glow"}).text,"Shall glow.");
assert.equal(card({Name:"Spec",Definition:"D",Reference:"R"}).text,"Spec");
assert.equal(card({Definition:"D",Reference:"R"}).text,"D");
assert.equal(card({Reference:" docs/spec.md "}).text,"docs/spec.md");
assert.deepEqual(card({}),{text:"",truncated:false});
assert.deepEqual(mapTrail(["A","B","C"],"B"),["A","B"]);
assert.deepEqual(mapTrail(["A"],"B"),["A","B"]);
assert.deepEqual(mapTrail(["A","B","C","D","E","F"],"G"),["B","C","D","E","F","G"]);
""")

    def test_snapshots_round_trip_and_drop_anything_unknown(self):
        self.run_js(
            r"""
const index=build(uat);
const intent={focus:"REQ-122",depth:2,pages:new Map([[1,3],[-2,2]])};
const filter={lanes:new Set(["plans"]),fields:new Set(["Source refs"]),tones:new Set(["failed"]),findings:true,query:"zipapp",category:"Packaging"};
const copy=JSON.parse(JSON.stringify(mapSnapshot(intent,filter,["REQ-001","REQ-122"])));
assert.deepEqual(parseMapSnapshot(copy,index),{intent,trail:["REQ-001","REQ-122"],filter});
const empty={intent:{focus:null,depth:1,pages:new Map()},trail:[],filter:mapNoFilter};
for(const junk of [null,undefined,"x",42,[],{focus:{},depth:"2",pages:"no",trail:{}}])assert.deepEqual(parseMapSnapshot(junk,index),empty);
assert.deepEqual(parseMapSnapshot({focus:"SYS-GENERATOR",pages:[[1,2]]},index).intent,empty.intent);
const parsed=parseMapSnapshot({focus:"REQ-122",depth:9,pages:[[0,2],[5,2],[1,"x"],[1,1],[-1,2],[-1,3],"bad"],
  trail:["GONE","REQ-001","SYS-GENERATOR","REQ-001"],lanes:["plans","moon"],fields:["Part of","Affects"],tones:["failed","weird"],
  findings:"yes",query:7,category:"Moon"},index);
assert.deepEqual(parsed,{intent:{focus:"REQ-122",depth:1,pages:new Map([[-1,2]])},trail:["REQ-001"],
  filter:{lanes:new Set(["plans"]),fields:new Set(["Affects"]),tones:new Set(["failed"]),findings:false,query:"",category:""}});
""",
            uat_rows(),
        )

    def test_focus_layout_of_five_thousand_rows_stays_fast(self):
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
const index=build(rows),none={systems:null,unallocated:false};
assert.ok(index.records.size>=5000);
for(const [focus,depth] of [["SRC-BASELINE",1],["SRC-BASELINE",3],["REQ-121-7",3],["TP-UNIT",2]]){
  const times=[];
  for(let run=0;run<7;run++){
    const started=performance.now();
    const hood=neighbourhood(index,{focus,depth,pages:new Map(),selected:null},mapNoFilter,none,()=>5);
    layoutHood(hood,new Map(),{w:1200,h:700});
    times.push(performance.now()-started);
  }
  times.sort((a,b)=>a-b);
  assert.ok(times[3]<50,`${focus} depth ${depth}: median ${times[3].toFixed(1)} ms`);
  console.log(`${focus} depth ${depth}: median ${times[3].toFixed(2)} ms`);
}
""",
            uat_rows(),
        )


FAKE_DOM = r"""
class FakeElement{
  constructor(tag="div",parent=null){
    this.tag=tag;this.parent=parent;this.children=[];this.dataset={};this.attributes={};this.style={};
    this.listeners={};this.hidden=false;this.value="";this.options=[];this.textContent="";
    this.offsetHeight=60;this.offsetWidth=180;this.clientWidth=1200;this.clientHeight=700;this.focused=false;
    this.classes=new Set();
    this.classList={add:c=>this.classes.add(c),remove:c=>this.classes.delete(c),toggle:(c,on)=>{on?this.classes.add(c):this.classes.delete(c);},contains:c=>this.classes.has(c)};
    this._html="";
  }
  get innerHTML(){return this._html}
  set innerHTML(value){this._html=value;this.children=[...value.matchAll(/<(div|path)\b/g)].map(()=>new FakeElement());}
  set className(value){this.classes=new Set(String(value).split(/\s+/).filter(Boolean));}
  get className(){return [...this.classes].join(" ")}
  get parentElement(){return this.parent}
  setAttribute(name,value){this.attributes[name]=value}
  append(child){child.parent=this;this.children.push(child)}
  remove(){if(this.parent)this.parent.children=this.parent.children.filter(c=>c!==this);this.parent=null}
  addEventListener(type,handler){(this.listeners[type]??=[]).push(handler)}
  querySelector(selector){return this.registry?.get(selector)??null}
  querySelectorAll(){return []}
  closest(selector){
    for(let node=this;node;node=node.parent){
      if(selector==="[data-node]"&&node.dataset.node!==undefined)return node;
      if(selector.split(",").some(part=>part.trim()===node.tag))return node;
    }
    return null;
  }
  focus(){this.focused=true;document.activeElement=this}
  getBoundingClientRect(){return {left:0,top:0,right:180,bottom:60,width:180,height:60}}
  animate(){}
  setPointerCapture(){}
  observe(){}
}
const registry=new Map();
const fake=selector=>{
  if(!registry.has(selector)){const element=new FakeElement(selector);element.registry=registry;registry.set(selector,element);}
  return registry.get(selector);
};
const document={
  activeElement:null,
  createElement:tag=>new FakeElement(tag),
  querySelector:fake,
  querySelectorAll:()=>[],
  addEventListener(){},
};
const $=fake;
const matchMedia=()=>({matches:true});
class ResizeObserver{constructor(callback){this.callback=callback}observe(){}}
const escapeHtml=value=>String(value).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const root=fake("root");
for(const selector of [".map-viewport",".map-world",".map-edges",".map-labels",".map-cards",".map-head-labels",
  ".map-trail",".map-status",".map-empty",".map-menu",".map-end.up",".map-end.down"]){
  const element=fake(selector);
  registry.set(selector,element);
}
registry.get(".map-head-labels").parent=fake("heads-parent");
const press=(key,extra={})=>{
  const target=registry.get(".map-cards").children.find(card=>card.dataset.node===selected);
  const event={key,target,defaultPrevented:false,isComposing:false,ctrlKey:false,metaKey:false,altKey:false,shiftKey:false,
    preventDefault(){this.defaultPrevented=true},stopPropagation(){},...extra};
  for(const handler of root.listeners.keydown??[])handler(event);
  return event;
};
"""


KEYBOARD_SETUP = r"""
const rows=[
  {ID:"SRC-1",Type:"Source",Name:"Source"},
  {ID:"REQ-0",Type:"Requirement",Requirement:"Parent","Source refs":"SRC-1"},
  {ID:"REQ-1",Type:"Requirement",Requirement:"First","Derived from":"REQ-0"},
  {ID:"REQ-2",Type:"Requirement",Requirement:"Second","Derived from":"REQ-0"},
  {ID:"REQ-3",Type:"Requirement",Requirement:"Third","Derived from":"REQ-0"},
];
const built=build(rows);
let selected=null;
const map=createTraceMap(root,{
  index:()=>built,selected:()=>selected,select:id=>{selected=id},openLinks(){},showInGrid(){},
  step:change=>change(),save(){},render(){},scope:()=>({systems:null,unallocated:false,key:""}),
  writable:()=>true,editLink(){},addChild(){},scopeTo(){},caption:item=>item.id,
});
map.show();
map.focus("REQ-0");
"""


@unittest.skipUnless(
    shutil.which("node"), "Node is needed to exercise the report's JavaScript"
)
class TraceMapKeyboardTests(unittest.TestCase):
    def run_js(self, assertions):
        result = subprocess.run(
            ["node"],
            input='const assert=require("node:assert/strict");\n'
            + FAKE_DOM
            + TRACE_MODEL_JS
            + GRAPH_UI_JS
            + HELPERS
            + KEYBOARD_SETUP
            + assertions,
            text=True,
            capture_output=True,
        )
        if result.returncode:
            raise AssertionError(result.stderr or result.stdout)
        return result.stdout

    def test_up_and_down_select_the_next_record_in_the_column(self):
        self.run_js(r"""
assert.equal(selected,"REQ-0");
press("ArrowRight");
assert.equal(selected,"REQ-2");
press("ArrowDown");
assert.equal(selected,"REQ-3");
press("ArrowDown");
assert.equal(selected,"REQ-3");
press("ArrowUp");press("ArrowUp");
assert.equal(selected,"REQ-1");
press("ArrowUp");
assert.equal(selected,"REQ-1");
""")

    def test_left_and_right_select_the_nearest_record_in_the_next_column(self):
        self.run_js(r"""
press("ArrowLeft");
assert.equal(selected,"SRC-1");
press("ArrowLeft");
assert.equal(selected,"SRC-1");
press("ArrowRight");
assert.equal(selected,"REQ-0");
press("ArrowRight");
assert.equal(selected,"REQ-2");
press("ArrowLeft");
assert.equal(selected,"REQ-0");
""")

    def test_enter_focuses_the_selection_and_shift_f10_opens_its_actions(self):
        self.run_js(r"""
press("ArrowRight");
assert.equal(selected,"REQ-2");
const menu=registry.get(".map-menu");
menu.hidden=true;
const opened=press("F10",{shiftKey:true});
assert.ok(opened.defaultPrevented);
assert.equal(menu.hidden,false);
assert.ok(menu.innerHTML.includes("Focus here"));
press("Enter");
assert.equal(map.place().focus,"REQ-2");
""")


if __name__ == "__main__":
    unittest.main()
