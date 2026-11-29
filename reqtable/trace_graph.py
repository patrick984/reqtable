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
const mapMetrics={gutter:48,minW:220,maxW:440,pad:16,laneHead:22,gap:8,stub:30,card:84,margin:40,textLimit:600,clampLimit:240};
const mapOrder=new Intl.Collator("en",{numeric:true}).compare;
const mapLaneRank=Object.fromEntries(Object.keys(mapLaneLabels).map((lane,i)=>[lane,i]));
const mapNoFilter={lanes:new Set(),fields:new Set(),tones:new Set(),findings:false,query:"",category:""};
const mapIdRankCache=new WeakMap(),mapFindingsCache=new WeakMap();
// Natural id order is ranked once per index, because a collator compare inside every sort costs milliseconds on wide columns.
function mapIdRank(index){
  if(!mapIdRankCache.has(index))mapIdRankCache.set(index,new Map([...index.records.keys()].sort(mapOrder).map((id,i)=>[id,i])));
  return mapIdRankCache.get(index);
}
function mapFindings(index){
  if(!mapFindingsCache.has(index)){
    const counts=new Map();
    for(const {id} of index.issues)if(id)counts.set(id,(counts.get(id)??0)+1);
    mapFindingsCache.set(index,counts);
  }
  return mapFindingsCache.get(index);
}
function mapCategories(index){
  const values=new Set();
  for(const record of index.records.values()){
    const value=String(record.row.Category??"").trim();
    if(record.type==="Requirement"&&value)values.add(value);
  }
  return [...values].sort(mapOrder);
}
const mapSystems=record=>[...new Set([...record.outgoing.get("Allocated to")??[],...record.outgoing.get("Owner")??[]])];
// Lanes, category and system scope take records off the map; status, findings and Find only dim them.
function mapVisibility(index,record,filter,scope){
  if(filter.lanes.has(mapLanes[record.type]))return "hidden";
  if(record.type==="Requirement"){
    if(filter.category&&String(record.row.Category??"").trim()!==filter.category)return "hidden";
    if(scope.unallocated&&(record.outgoing.get("Allocated to")??[]).length)return "hidden";
    if(scope.systems&&!mapSystems(record).some(system=>scope.systems.has(system.id)))return "hidden";
  }
  const query=filter.query.trim().toLocaleLowerCase();
  const hit=(!filter.tones.size||filter.tones.has(mapTone(index.values,record)))&&(!filter.findings||mapFindings(index).has(record.id))
    &&(!query||[record.id,record.row.Name,record.row.Requirement].some(text=>String(text??"").toLocaleLowerCase().includes(query)));
  return hit?"match":"dim";
}
// A link points up or down from the record that holds it, so the record at its other end sees it the other way.
function mapLinks(record,direction,fields){
  const links=[];
  for(const [field,way] of Object.entries(mapFields)){
    if(way===direction&&!fields.has(field))for(const other of record.outgoing.get(field)??[])links.push({record:other,field});
  }
  for(const edge of record.incoming){
    const way=mapFields[edge.field];
    if(way&&way!==direction&&!fields.has(edge.field))links.push({record:edge.record,field:edge.field});
  }
  return links.filter(link=>link.record!==record&&mapLanes[link.record.type]);
}
function neighbourhood(index,intent,filter,scope,fits){
  const focus=index.records.get(intent.focus);
  if(!focus||!mapLanes[focus.type])return null;
  const findings=mapFindings(index),ids=mapIdRank(index),seen=new Map([[focus.id,0]]),rank=new Map([[focus.id,0]]),states=new Map();
  const state=record=>{
    if(!states.has(record.id))states.set(record.id,mapVisibility(index,record,filter,scope));
    return states.get(record.id);
  };
  const first=(a,b)=>(b.id===intent.selected)-(a.id===intent.selected)||findings.has(b.id)-findings.has(a.id)||a.at-b.at||ids.get(a.id)-ids.get(b.id);
  const order=(a,b)=>mapLaneRank[a.lane]-mapLaneRank[b.lane]||a.at-b.at||ids.get(a.id)-ids.get(b.id);
  const columns=[{column:0,entries:[{id:focus.id,column:0,lane:mapLanes[focus.type],via:[]}],hidden:0,filtered:0}];
  const frontier={up:[focus],down:[focus]};
  // Both sides advance one hop at a time, upstream first, so a record reachable both ways lands on its nearer side, ties upstream.
  for(let hop=1;hop<=intent.depth;hop++){
    for(const [direction,sign] of [["up",-1],["down",1]]){
      const at=sign*hop,found=new Map(),filtered=new Set();
      for(const record of frontier[direction]){
        for(const {record:other} of mapLinks(record,direction,filter.fields)){
          if(seen.has(other.id))continue;
          if(state(other)==="hidden"){filtered.add(other.id);continue;}
          if(!found.has(other.id))found.set(other.id,{id:other.id,column:at,lane:mapLanes[other.type],via:[],at:0});
          const via=found.get(other.id).via;
          if(!via.includes(record.id))via.push(record.id);
        }
      }
      // Barycentre of the linked cards in the column nearer the focus keeps lines as level as possible.
      for(const entry of found.values()){
        seen.set(entry.id,at);
        entry.at=entry.via.reduce((sum,id)=>sum+rank.get(id),0)/entry.via.length;
      }
      const all=[...found.values()],limit=Math.max(1,fits(at))*(intent.pages.get(at)??1);
      const shown=(all.length>limit?all.sort(first).slice(0,limit):all).sort(order);
      shown.forEach((entry,i)=>rank.set(entry.id,i));
      frontier[direction]=shown.map(entry=>index.records.get(entry.id));
      if(shown.length||filtered.size){
        columns.push({column:at,entries:shown.map(({at,...entry})=>entry),hidden:all.length-shown.length,filtered:filtered.size});
      }
    }
  }
  const more={};
  for(const direction of ["up","down"]){
    more[direction]=frontier[direction].some(record=>mapLinks(record,direction,filter.fields)
      .some(({record:other})=>!seen.has(other.id)&&state(other)!=="hidden"));
  }
  const placed=new Map(columns.flatMap(column=>column.entries.map(entry=>[entry.id,column.column])));
  const edges=[],skips=new Map(),pairs=new Set();
  for(const [id,at] of placed){
    for(const {record:other,field} of mapLinks(index.records.get(id),"down",filter.fields)){
      const there=placed.get(other.id);
      if(there===undefined)continue;
      const key=id<other.id?id+"\t"+other.id:other.id+"\t"+id;
      if(pairs.has(key))continue;
      pairs.add(key);
      if(Math.abs(there-at)===1){
        edges.push(there>at?{from:id,to:other.id,field}:{from:other.id,to:id,field});
        continue;
      }
      for(const [a,b] of [[id,other.id],[other.id,id]]){
        if(!skips.has(a))skips.set(a,[]);
        skips.get(a).push(b);
      }
    }
  }
  return {focus:focus.id,columns:columns.sort((a,b)=>a.column-b.column),edges,skips,more};
}
// Columns spread outwards from the focus, upstream first, until the next would push a card under the minimum width.
function mapFrame(hood,viewport,metrics=mapMetrics){
  const {gutter,minW,maxW,pad}=metrics,room=viewport.w-2*pad,fit=Math.max(1,Math.floor((room+gutter)/(minW+gutter)));
  const has=new Set(hood.columns.map(column=>column.column));
  let low=0,high=0;
  while(high-low+1<fit&&(has.has(low-1)||has.has(high+1))){
    if(has.has(low-1)&&(!has.has(high+1)||-low<=high))low--;
    else high++;
  }
  const shown=hood.columns.filter(column=>column.column>=low&&column.column<=high);
  return {shown,width:Math.min(maxW,Math.max(minW,(room-gutter*(shown.length-1))/shown.length)),
    moreLeft:hood.columns.filter(column=>column.column<low).length,moreRight:hood.columns.filter(column=>column.column>high).length};
}
function layoutHood(hood,heights,viewport,metrics=mapMetrics){
  const frame=mapFrame(hood,viewport,metrics),{width}=frame,{gutter,laneHead,gap,stub}=metrics;
  const height=id=>heights.get(id)??metrics.card;
  const cards=new Map(),lanes=[],stubs=[],columnsShown=[];
  frame.shown.forEach((column,i)=>{
    const x=i*(width+gutter),items=[];
    let y=0,lane=null;
    for(const entry of column.entries){
      if(column.column&&entry.lane!==lane){
        lane=entry.lane;
        items.push(["lane",{column:column.column,lane,count:column.entries.filter(other=>other.lane===lane).length,x,y,w:width}]);
        y+=laneHead;
      }
      items.push(["card",{id:entry.id,column:column.column,x,y,w:width,h:height(entry.id)}]);
      y+=height(entry.id)+gap;
    }
    if(column.hidden||column.filtered){
      items.push(["stub",{column:column.column,hidden:column.hidden,filtered:column.filtered,x,y,w:width}]);
      y+=stub+gap;
    }
    const top=column.column?-(y-gap)/2:-height(hood.focus)/2;
    for(const [kind,item] of items){
      item.y+=top;
      if(kind==="card")cards.set(item.id,item);
      else (kind==="lane"?lanes:stubs).push(item);
    }
    columnsShown.push({column:column.column,x,w:width,y0:top,y1:top+y-gap});
  });
  const edges=hood.edges.filter(edge=>cards.has(edge.from)&&cards.has(edge.to)).map(edge=>{
    const a=cards.get(edge.from),b=cards.get(edge.to),x1=a.x+a.w,x2=b.x,mid=(x1+x2)/2;
    const y1=a.y+Math.min(a.h/2,20),y2=b.y+Math.min(b.h/2,20);
    return {...edge,x1,x2,d:`M${x1} ${y1}C${mid} ${y1} ${mid} ${y2} ${x2} ${y2}`};
  });
  const bounds={x0:0,x1:columnsShown.length*(width+gutter)-gutter,
    y0:Math.min(...columnsShown.map(column=>column.y0)),y1:Math.max(...columnsShown.map(column=>column.y1))};
  return {cards,lanes,stubs,edges,bounds,columnsShown,width,moreLeft:frame.moreLeft,moreRight:frame.moreRight};
}
// Content may sit at most a margin past any viewport edge, and content smaller than the viewport is centred and fixed.
function clampCamera(camera,bounds,viewport,margin=mapMetrics.margin){
  const axis=(at,low,high,span)=>{
    const room=span/camera.scale,pad=margin/camera.scale;
    if(high-low+2*pad<=room)return (low+high-room)/2;
    return Math.min(high+pad-room,Math.max(low-pad,at));
  };
  return {scale:camera.scale,x:axis(camera.x,bounds.x0,bounds.x1,viewport.w),y:axis(camera.y,bounds.y0,bounds.y1,viewport.h)};
}
// Neighbour cards clamp to three lines in CSS, so their text only needs to cover those lines.
function cardText(record,expanded,metrics=mapMetrics){
  const text=[record.row.Requirement,record.row.Name,record.row.Definition,record.row.Reference]
    .map(value=>String(value??"").trim()).find(Boolean)??"";
  const limit=expanded?metrics.textLimit:metrics.clampLimit;
  return text.length>limit?{text:text.slice(0,limit-1).trimEnd()+"…",truncated:true}:{text,truncated:false};
}
const mapTrail=(trail,id)=>{
  const at=trail.indexOf(id);
  return at>=0?trail.slice(0,at+1):[...trail,id].slice(-6);
};
function mapActions(record,develop){
  const actions=[{id:"focus",label:"Focus here"},{id:"links",label:"Links"},{id:"grid",label:"Show in grid"}];
  if(!develop)return actions;
  for(const [field,rule] of Object.entries(traceFields)){
    if(rule.from.includes(record.type))actions.push({id:"link",field,label:traceLinkLabels[field][1]});
  }
  if(record.type==="Requirement")actions.push({id:"child",label:"Add child requirement…"});
  return actions;
}
function mapSnapshot(intent,filter,trail){
  return {focus:intent.focus,depth:intent.depth,pages:[...intent.pages],trail,lanes:[...filter.lanes],fields:[...filter.fields],
    tones:[...filter.tones],findings:filter.findings,query:filter.query,category:filter.category};
}
// history.state may come from an older report or another edit of this one, so trust nothing in it.
function parseMapSnapshot(value,index){
  const source=value&&typeof value==="object"?value:{};
  const list=item=>Array.isArray(item)?item:[];
  const pick=(item,allowed)=>new Set(list(item).filter(entry=>allowed.includes(entry)));
  const node=id=>typeof id==="string"&&!!mapLanes[index.records.get(id)?.type];
  const focus=node(source.focus)?source.focus:null,depth=[1,2,3].includes(source.depth)?source.depth:1,pages=new Map();
  for(const entry of list(source.pages)){
    const [column,count]=list(entry);
    if(focus&&Number.isInteger(column)&&column&&Math.abs(column)<=depth&&Number.isInteger(count)&&count>1&&!pages.has(column)){
      pages.set(column,Math.min(count,100));
    }
  }
  return {
    intent:{focus,depth,pages},
    trail:[...new Set(list(source.trail).filter(node))].slice(-6),
    filter:{lanes:pick(source.lanes,Object.keys(mapLaneLabels)),fields:pick(source.fields,Object.keys(mapFields)),
      tones:pick(source.tones,Object.keys(mapToneLabels)),findings:source.findings===true,
      query:typeof source.query==="string"?source.query.slice(0,200):"",
      category:mapCategories(index).includes(source.category)?source.category:""},
  };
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
