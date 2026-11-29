"""Trace map: a stable, deterministic graph of traceability for opted-in reports."""

GRAPH_MODEL_JS = r"""
const mapLanes={Need:"origins",Source:"origins",Requirement:"requirements",Test:"tests","Test plan":"plans","Change request":"changes"};
const mapLaneLabels={origins:"Sources & needs",requirements:"Requirements",tests:"Tests",plans:"Test plans",changes:"Change requests"};
const mapFields={"Derived from":"up","Source refs":"up","Verified by":"down","Test plan":"down","Affects":"down"};
const mapMembershipFields=["Part of","Allocated to","Owner"];
const mapStatusColumns={Requirement:"Compliance",Test:"Result","Change request":"Change status"};
const mapTones={Compliant:"passed",Passed:"passed",Approved:"passed",Implemented:"passed",
  "Non-compliant":"failed",Failed:"failed",Rejected:"failed","Partially compliant":"blocked",Blocked:"blocked"};
const mapToneLabels={passed:"Passed",failed:"Failed",blocked:"Blocked",open:"Not verified",none:"No status"};
function mapTone(values,record){
  const column=mapStatusColumns[record.type];
  return column?mapTones[verificationState(values,column,record.row[column])]??"open":"none";
}
function mapActions(record,develop){
  const actions=[{id:"focus",label:"Focus here"},{id:"links",label:"Links"},{id:"grid",label:"Show in grid"},
    {id:"expand",direction:"up",label:"Expand upstream"},{id:"expand",direction:"down",label:"Expand downstream"}];
  if(!develop)return actions;
  for(const [field,rule] of Object.entries(traceFields)){
    if(rule.from.includes(record.type))actions.push({id:"link",field,label:traceLinkLabels[field][1]});
  }
  if(record.type==="Requirement")actions.push({id:"child",label:"Add child requirement…"});
  return actions;
}
"""

GRAPH_UI_JS = r"""
function createTraceMap(root,host){
  return {show(){},hide(){},focus(){},focusNode(){},apply(){},place:()=>({focus:null}),summary:()=>"",filters:()=>[]};
}
"""

GRAPH_CONTROLS = """
  <span id="trace-map-filters" hidden>
    <label>Depth <select id="trace-map-hops"><option value="1">1 link</option><option value="2">2 links</option><option value="3">3 links</option></select></label>
    <details class="trace-map-menu"><summary>Layers</summary><div class="popover" id="trace-map-layers"></div></details>
    <details class="trace-map-menu"><summary>Highlight</summary><div class="popover" id="trace-map-highlight"></div></details>
    <input type="search" id="trace-map-query" placeholder="Find on map" aria-label="Find on the trace map">
  </span>"""

GRAPH_HTML = """
<section id="trace-map" aria-label="Trace map" hidden></section>
"""

GRAPH_CSS = """
#trace-map[hidden],#trace-map-filters[hidden] {display:none}
@media print {#trace-map {display:none}}
"""
