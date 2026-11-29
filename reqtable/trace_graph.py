"""Trace map: a stable, deterministic graph of traceability for opted-in reports."""

GRAPH_MODEL_JS = r"""
const mapLanes={Need:"origins",Source:"origins",Requirement:"requirements",Test:"tests","Test plan":"plans","Change request":"changes"};
const mapLaneLabels={origins:"Sources & needs",requirements:"Requirements",tests:"Tests",plans:"Test plans",changes:"Change requests"};
// Where a field's target sits relative to its source. The membership fields place records in bands instead of drawing lines.
const mapFields={"Derived from":"up","Source refs":"up","Verified by":"down","Test plan":"down","Affects":"down"};
const mapMembershipFields=["Part of","Allocated to","Owner"];
const mapStatusColumns={Requirement:"Compliance",Test:"Result","Change request":"Change status"};
const mapTones={Compliant:"passed",Passed:"passed",Approved:"passed",Implemented:"passed",
  "Non-compliant":"failed",Failed:"failed",Rejected:"failed","Partially compliant":"blocked",Blocked:"blocked"};
const mapToneLabels={passed:"Passed",failed:"Failed",blocked:"Blocked",open:"Not verified",none:"No status"};
const mapMetrics={slotW:168,slotH:30,gutter:56,bandPad:18,page:60,drawn:400};
function mapTone(values,record){
  const column=mapStatusColumns[record.type];
  return column?mapTones[verificationState(values,column,record.row[column])]??"open":"none";
}
// Longest Derived-from path to a root. A parent still on the walk is a cycle (already a trace finding) and is skipped.
function derivationDepths(index){
  const depths=new Map(),active=new Set();
  const parentsOf=record=>(record.outgoing.get("Derived from")??[]).filter(parent=>parent.type==="Requirement");
  for(const start of index.records.values()){
    if(start.type!=="Requirement"||depths.has(start.id))continue;
    const stack=[[start,0]];
    active.add(start.id);
    while(stack.length){
      const frame=stack.at(-1),parents=parentsOf(frame[0]);
      if(frame[1]<parents.length){
        const parent=parents[frame[1]++];
        if(!depths.has(parent.id)&&!active.has(parent.id)){active.add(parent.id);stack.push([parent,0]);}
        continue;
      }
      let depth=0;
      for(const parent of parents)if(depths.has(parent.id))depth=Math.max(depth,depths.get(parent.id)+1);
      depths.set(frame[0].id,depth);
      active.delete(frame[0].id);
      stack.pop();
    }
  }
  return depths;
}
function mapSystemOrder(index){
  const seen=new Set(),order=[];
  for(const root of [...index.roots,...index.systems]){
    const stack=[[root,0]];
    while(stack.length){
      const [record,depth]=stack.pop();
      if(seen.has(record.id))continue;
      seen.add(record.id);
      order.push([record,depth]);
      const children=record.incoming.filter(edge=>edge.field==="Part of").map(edge=>edge.record);
      for(const child of children.reverse())stack.push([child,depth+1]);
    }
  }
  return order;
}
const mapQuantK=n=>n<=24?1:Math.min(8,2**Math.ceil(Math.log2(n/24)));
// Band heights double in steps, so adding or deleting a record almost never pushes the bands below it.
const mapQuantRows=rows=>rows<=1?Math.max(1,rows*2):2**Math.ceil(Math.log2(rows*1.125));
function layoutAtlas(index,metrics=mapMetrics){
  const {slotW,slotH,gutter,bandPad}=metrics;
  const members=[...index.records.values()].filter(record=>mapLanes[record.type]);
  const rowOrder=new Map(members.map((record,i)=>[record.id,i]));
  const depths=derivationDepths(index),lanes=new Set(members.map(record=>mapLanes[record.type]));
  const findings=new Map();
  for(const {id} of index.issues)if(id)findings.set(id,(findings.get(id)??0)+1);

  const systems=mapSystemOrder(index),systemRank=new Map(systems.map(([record],i)=>[record.id,i]));
  const bandKey=new Map(),systemKey=id=>"system:"+id;
  const firstSystem=record=>[...record.outgoing.get("Owner")??[],...record.outgoing.get("Allocated to")??[]]
    .find(target=>systemRank.has(target.id));
  const rankOf=key=>key.startsWith("system:")?systemRank.get(key.slice(7)):Infinity;
  const lowest=keys=>keys.reduce((best,key)=>rankOf(key)<rankOf(best)?key:best,"unallocated");
  for(const record of members){
    const lane=mapLanes[record.type];
    if(lane==="origins"||lane==="changes")bandKey.set(record.id,lane);
    else if(lane==="requirements"){const system=firstSystem(record);bandKey.set(record.id,system?systemKey(system.id):"unallocated");}
  }
  for(const [type,field] of [["Test","Verified by"],["Test plan","Test plan"]]){
    for(const record of members){
      if(record.type!==type)continue;
      bandKey.set(record.id,lowest(record.incoming.filter(edge=>edge.field===field&&bandKey.has(edge.record.id))
        .map(edge=>bandKey.get(edge.record.id))));
    }
  }
  const used=new Set(bandKey.values()),bands=[];
  if(used.has("origins"))bands.push({key:"origins",kind:"origins",label:mapLaneLabels.origins,system:null,depth:0});
  for(const [record,depth] of systems)bands.push({key:systemKey(record.id),kind:"system",label:record.row.Name?.trim()||record.id,system:record.id,depth});
  if(used.has("unallocated"))bands.push({key:"unallocated",kind:"unallocated",label:"Unallocated",system:null,depth:0});
  if(used.has("changes"))bands.push({key:"changes",kind:"changes",label:mapLaneLabels.changes,system:null,depth:0});
  const bandIndex=new Map(bands.map((band,i)=>[band.key,i]));

  const maxDepth=Math.max(-1,...[...depths.values()]);
  const columns=[];
  const addColumn=(key,lane,depth,label)=>columns.push({key,lane,depth,label});
  if(lanes.has("origins"))addColumn("origins","origins",0,mapLaneLabels.origins);
  for(let depth=0;depth<=maxDepth;depth++)addColumn("req:"+depth,"requirements",depth,`Requirements L${depth}`);
  for(const lane of ["tests","plans","changes"])if(lanes.has(lane))addColumn(lane,lane,0,mapLaneLabels[lane]);
  const columnKey=record=>record.type==="Requirement"?"req:"+depths.get(record.id):mapLanes[record.type];

  const cells=new Map(),homes=new Map();
  const cellKey=(band,column)=>band+"\t"+column;
  for(const record of members){
    const key=cellKey(bandKey.get(record.id),columnKey(record));
    if(!cells.has(key))cells.set(key,{key,band:bandKey.get(record.id),column:columnKey(record),ids:[]});
    cells.get(key).ids.push(record.id);
  }
  // Records sort beside what they hang from (a parent, a verified requirement, a test), so most lines run short and level.
  const anchor=new Map();
  const position=id=>anchor.get(id)??Infinity;
  const nearest=(record,field)=>Math.min(...record.incoming
    .filter(edge=>edge.field===field&&bandKey.get(edge.record.id)===bandKey.get(record.id)).map(edge=>position(edge.record.id)));
  const anchorOf=record=>{
    if(record.type==="Requirement")return depths.get(record.id)?position((record.outgoing.get("Derived from")??[]).find(parent=>anchor.has(parent.id))?.id):-Infinity;
    if(record.type==="Test")return nearest(record,"Verified by");
    if(record.type==="Test plan")return nearest(record,"Test plan");
    return -Infinity;
  };
  columns.forEach((column,c)=>{
    const columnCells=[...cells.values()].filter(cell=>cell.column===column.key);
    column.k=mapQuantK(Math.max(0,...columnCells.map(cell=>cell.ids.length)));
    for(const cell of columnCells){
      cell.ids=cell.ids.map(id=>({id,at:anchorOf(index.records.get(id)),row:rowOrder.get(id)}))
        .sort((a,b)=>(a.at===b.at?0:a.at<b.at?-1:1)||a.row-b.row).map(item=>item.id);
      const band=bandIndex.get(cell.band);
      cell.ids.forEach((id,slot)=>{
        anchor.set(id,band*1e7+Math.floor(slot/column.k)*16+slot%column.k);
        homes.set(id,{id,type:index.records.get(id).type,lane:column.lane,cell:cell.key,band,column:c,slot,
          tone:mapTone(index.values,index.records.get(id)),findings:findings.get(id)??0});
      });
    }
  });

  let x=0,y=0;
  for(const column of columns){column.x=x;column.width=column.k*slotW+gutter;x+=column.width;}
  for(const band of bands){
    const rows=Math.max(0,...[...cells.values()].filter(cell=>cell.band===band.key)
      .map(cell=>Math.ceil(cell.ids.length/columns.find(column=>column.key===cell.column).k)));
    band.y=y;
    band.height=mapQuantRows(rows)*slotH+2*bandPad;
    y+=band.height;
  }
  const columnIndex=new Map(columns.map((column,i)=>[column.key,i]));
  for(const cell of cells.values()){
    const column=columns[columnIndex.get(cell.column)],band=bands[bandIndex.get(cell.band)];
    Object.assign(cell,{x:column.x+gutter/2,y:band.y+bandPad,w:column.k*slotW,h:band.height-2*bandPad,
      label:`${band.label} · ${column.label}`});
  }
  for(const home of homes.values()){
    const cell=cells.get(home.cell),k=columns[home.column].k;
    home.x=cell.x+(home.slot%k)*slotW+slotW/2;
    home.y=cell.y+Math.floor(home.slot/k)*slotH+slotH/2;
  }
  const order=[...homes.values()].sort((a,b)=>a.band-b.band||a.column-b.column||a.slot-b.slot).map(home=>home.id);
  order.forEach((id,rank)=>{homes.get(id).rank=rank;});

  const links=new Map(members.map(record=>[record.id,{up:[],down:[]}])),edges=[],fields=Object.entries(mapFields);
  for(const record of members){
    for(const [field,direction] of fields){
      for(const target of record.outgoing.get(field)??[]){
        if(!links.has(target.id)||target===record)continue;
        edges.push({key:`${record.id}\t${field}\t${target.id}`,from:record.id,to:target.id,field});
        links.get(record.id)[direction].push({id:target.id,field});
        links.get(target.id)[direction==="up"?"down":"up"].push({id:record.id,field});
      }
    }
  }
  const weight=new Map([...homes.values()].map(home=>[home.id,((home.findings?0:2)+(home.tone==="failed"?0:1))*homes.size+home.rank]));
  const byPriority=(a,b)=>weight.get(a.id)-weight.get(b.id);
  for(const sides of links.values()){sides.up.sort(byPriority);sides.down.sort(byPriority);}
  return {columns,bands,cells,homes,links,edges,order,width:x,height:y,metrics};
}
const mapAtlasCache=new WeakMap();
function mapAtlas(index){
  if(!mapAtlasCache.has(index))mapAtlasCache.set(index,layoutAtlas(index));
  return mapAtlasCache.get(index);
}
const mapNoFilter={lanes:new Set(),fields:new Set(),tones:new Set(),findings:false,query:""};
// Lanes switched off hide records; every other filter only dims, so nothing on the map moves.
function mapVisibility(index,atlas,filter,scope){
  const query=filter.query.trim().toLocaleLowerCase(),visibility=new Map();
  const scoped=!!scope.systems||scope.unallocated;
  const inScope=(record,home)=>{
    if(!scoped)return true;
    if(record.type==="Requirement"){
      const allocated=(record.outgoing.get("Allocated to")??[]).map(target=>target.id);
      if(scope.unallocated)return !allocated.length;
      return [...allocated,...(record.outgoing.get("Owner")??[]).map(target=>target.id)].some(id=>scope.systems.has(id));
    }
    const band=atlas.bands[home.band];
    if(band.kind==="system")return !scope.unallocated&&scope.systems.has(band.system);
    return band.kind==="unallocated"?scope.unallocated:true;
  };
  for(const home of atlas.homes.values()){
    if(filter.lanes.has(home.lane)){visibility.set(home.id,"hidden");continue;}
    const record=index.records.get(home.id);
    const hit=(!filter.tones.size||filter.tones.has(home.tone))&&(!filter.findings||home.findings>0)
      &&(!query||[record.id,record.row.Name,record.row.Requirement].some(text=>String(text??"").toLocaleLowerCase().includes(query)))
      &&inScope(record,home);
    visibility.set(home.id,hit?"match":"dim");
  }
  return visibility;
}
function cellSummaries(atlas,visibility){
  const summaries=new Map();
  for(const cell of atlas.cells.values()){
    const summary={total:0,matching:0,passed:0,failed:0,blocked:0,open:0,none:0,findings:0};
    for(const id of cell.ids){
      const state=visibility.get(id);
      if(state==="hidden")continue;
      const home=atlas.homes.get(id);
      summary.total++;
      summary[home.tone]++;
      if(state==="match")summary.matching++;
      if(home.findings)summary.findings++;
    }
    summaries.set(cell.key,summary);
  }
  return summaries;
}
// One counted bundle per pair of cells, oriented left to right, for the overview.
function mapBundles(atlas,filter,visibility){
  const bundles=new Map();
  for(const edge of atlas.edges){
    if(filter.fields.has(edge.field)||visibility.get(edge.from)==="hidden"||visibility.get(edge.to)==="hidden")continue;
    let a=atlas.homes.get(edge.from),b=atlas.homes.get(edge.to);
    if(a.cell===b.cell)continue;
    if(a.column>b.column||(a.column===b.column&&a.band>b.band))[a,b]=[b,a];
    const key=a.cell+"\n"+b.cell,bundle=bundles.get(key)??{key,from:a.cell,to:b.cell,count:0};
    bundle.count++;
    bundles.set(key,bundle);
  }
  return [...bundles.values()];
}
// The drawn set is derived from intent every time, so a deleted or filtered record can never linger on the map.
function disclose(atlas,disclosure,filter,visibility,limit=mapMetrics.drawn){
  const drawn=new Set(),skipped=new Set();
  const usable=link=>!filter.fields.has(link.field)&&visibility.get(link.id)!=="hidden";
  const add=id=>{
    if(drawn.has(id))return false;
    if(drawn.size>=limit){skipped.add(id);return false;}
    drawn.add(id);
    return true;
  };
  if(atlas.homes.has(disclosure.focus)){
    add(disclosure.focus);
    let level=[[disclosure.focus,"up"],[disclosure.focus,"down"]];
    for(let hop=0;hop<disclosure.hops&&level.length;hop++){
      // Round-robin across every side being walked, so one crowded side cannot starve the others under the cap.
      const next=[],sides=level.map(([id,direction])=>[direction,atlas.links.get(id)[direction].filter(usable)]);
      const longest=Math.max(0,...sides.map(([,links])=>links.length));
      for(let i=0;i<longest;i++){
        for(const [direction,links] of sides)if(i<links.length&&add(links[i].id))next.push([links[i].id,direction]);
      }
      level=next;
    }
  }
  const pending=[...disclosure.expanded];
  for(let progress=true;progress;){
    progress=false;
    for(let i=0;i<pending.length;i++){
      const [id,sides]=pending[i];
      if(!drawn.has(id))continue;
      pending.splice(i--,1);
      progress=true;
      for(const direction of ["up","down"]){
        if(sides.has(direction))for(const link of atlas.links.get(id)[direction])if(usable(link))add(link.id);
      }
    }
  }
  for(const [key,pages] of disclosure.open){
    for(const id of atlas.cells.get(key)?.ids.slice(0,pages*mapMetrics.page)??[])if(visibility.get(id)!=="hidden")add(id);
  }
  const frontier=new Map();
  for(const id of drawn){
    const counts={up:0,down:0,filtered:0},sides=atlas.links.get(id);
    for(const direction of ["up","down"]){
      for(const link of sides[direction])if(!drawn.has(link.id))counts[usable(link)?direction:"filtered"]++;
    }
    frontier.set(id,counts);
  }
  const edges=atlas.edges.filter(edge=>drawn.has(edge.from)&&drawn.has(edge.to)&&!filter.fields.has(edge.field));
  return {drawn,edges,frontier,truncated:[...skipped].filter(id=>!drawn.has(id)).length};
}
function detailFor(scale){return scale<0.35?"overview":scale<0.8?"compact":"card";}
// The atlas is already a grid sorted on both axes, so culling is two binary searches.
function frameFor(atlas,disclosed,rect){
  const first=(list,test)=>{
    let low=0,high=list.length;
    while(low<high){const mid=(low+high)>>1;if(test(list[mid]))high=mid;else low=mid+1;}
    return low;
  };
  const c0=first(atlas.columns,column=>column.x+column.width>=rect.x0),c1=first(atlas.columns,column=>column.x>rect.x1);
  const b0=first(atlas.bands,band=>band.y+band.height>=rect.y0),b1=first(atlas.bands,band=>band.y>rect.y1);
  const tiles=[];
  for(let b=b0;b<b1;b++)for(let c=c0;c<c1;c++){
    const cell=atlas.cells.get(atlas.bands[b].key+"\t"+atlas.columns[c].key);
    if(cell)tiles.push(cell);
  }
  const {slotW,slotH}=atlas.metrics;
  const nodes=[...disclosed.drawn].filter(id=>{
    const {x,y}=atlas.homes.get(id);
    return x>=rect.x0-slotW&&x<=rect.x1+slotW&&y>=rect.y0-slotH&&y<=rect.y1+slotH;
  });
  const edges=disclosed.edges.filter(edge=>{
    const a=atlas.homes.get(edge.from),b=atlas.homes.get(edge.to);
    return Math.max(a.x,b.x)>=rect.x0&&Math.min(a.x,b.x)<=rect.x1&&Math.max(a.y,b.y)>=rect.y0&&Math.min(a.y,b.y)<=rect.y1;
  });
  return {tiles,nodes,edges};
}
// Orthogonal route through the gutter left of the right-hand column. Lines sharing a gutter overlap and read as a bundle.
function routeEdge(atlas,edge){
  const a=atlas.homes.get(edge.from),b=atlas.homes.get(edge.to),half=atlas.metrics.slotW/2-8;
  if(a.column===b.column){
    const x=Math.max(a.x,b.x)+half;
    return `M${a.x+half} ${a.y}C${x+36} ${a.y} ${x+36} ${b.y} ${b.x+half} ${b.y}`;
  }
  const [left,right]=a.x<b.x?[a,b]:[b,a],gap=atlas.columns[right.column].x+atlas.metrics.gutter/4;
  const dy=right.y-left.y,sign=Math.sign(dy),radius=Math.min(6,Math.abs(dy)/2);
  if(!dy)return `M${left.x+half} ${left.y}H${right.x-half}`;
  return `M${left.x+half} ${left.y}H${gap-radius}Q${gap} ${left.y} ${gap} ${left.y+sign*radius}`
    +`V${right.y-sign*radius}Q${gap} ${right.y} ${gap+radius} ${right.y}H${right.x-half}`;
}
// Viewport is {w,h,left,top}, where left and top are covered by the pinned rulers.
function fitCamera(atlas,ids,viewport,current=null,maxScale=1.2){
  const {slotW,slotH}=atlas.metrics,homes=ids.map(id=>atlas.homes.get(id)).filter(Boolean);
  const box=homes.length?{x0:Math.min(...homes.map(h=>h.x))-slotW/2,x1:Math.max(...homes.map(h=>h.x))+slotW/2,
    y0:Math.min(...homes.map(h=>h.y))-slotH,y1:Math.max(...homes.map(h=>h.y))+slotH}
    :{x0:0,x1:atlas.width,y0:0,y1:atlas.height};
  const w=viewport.w-viewport.left,h=viewport.h-viewport.top;
  const scale=Math.min(maxScale,(w*0.8)/Math.max(1,box.x1-box.x0),(h*0.8)/Math.max(1,box.y1-box.y0));
  // Keep a camera that already shows the records readably, so expanding never causes needless motion.
  if(current&&homes.length&&current.scale>=Math.min(scale,0.8)){
    const x0=current.x+(viewport.left+w*0.05)/current.scale,x1=current.x+(viewport.left+w*0.95)/current.scale;
    const y0=current.y+(viewport.top+h*0.05)/current.scale,y1=current.y+(viewport.top+h*0.95)/current.scale;
    if(box.x0>=x0&&box.x1<=x1&&box.y0>=y0&&box.y1<=y1)return current;
  }
  return {scale,x:(box.x0+box.x1)/2-(viewport.left+w/2)/scale,y:(box.y0+box.y1)/2-(viewport.top+h/2)/scale};
}
// Nearest point in a direction, scored by distance along it plus twice the drift across it.
function nearestInDirection(points,from,direction){
  const origin=points.get(from),[ax,ay]={left:[-1,0],right:[1,0],up:[0,-1],down:[0,1]}[direction];
  let best=null,score=Infinity;
  if(!origin)return null;
  for(const [key,point] of points){
    const along=(point.x-origin.x)*ax+(point.y-origin.y)*ay,across=Math.abs((point.x-origin.x)*ay+(point.y-origin.y)*ax);
    if(key===from||along<=0)continue;
    if(along+2*across<score){score=along+2*across;best=key;}
  }
  return best;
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
function mapSnapshot(disclosure,filter){
  return {focus:disclosure.focus,hops:disclosure.hops,expanded:[...disclosure.expanded].map(([id,sides])=>[id,[...sides]]),
    open:[...disclosure.open],lanes:[...filter.lanes],fields:[...filter.fields],tones:[...filter.tones],
    findings:filter.findings,query:filter.query};
}
// history.state may come from an older report or another edit of this one, so trust nothing in it.
function parseMapSnapshot(value,atlas){
  const source=value&&typeof value==="object"?value:{};
  const list=item=>Array.isArray(item)?item:[];
  const pick=(item,allowed)=>new Set(list(item).filter(entry=>allowed.includes(entry)));
  const expanded=new Map(),open=new Map();
  for(const entry of list(source.expanded)){
    const [id,sides]=list(entry),valid=pick(sides,["up","down"]);
    if(atlas.homes.has(id)&&valid.size&&!expanded.has(id))expanded.set(id,valid);
  }
  for(const entry of list(source.open)){
    const [key,pages]=list(entry),cell=typeof key==="string"?atlas.cells.get(key):null;
    if(cell&&!open.has(key))open.set(key,Math.min(Math.ceil(cell.ids.length/mapMetrics.page),Math.max(1,Math.floor(pages)||1)));
  }
  return {
    disclosure:{focus:atlas.homes.has(source.focus)?source.focus:null,hops:[1,2,3].includes(source.hops)?source.hops:1,expanded,open},
    filter:{lanes:pick(source.lanes,Object.keys(mapLaneLabels)),fields:pick(source.fields,Object.keys(mapFields)),
      tones:pick(source.tones,Object.keys(mapToneLabels)),findings:source.findings===true,
      query:typeof source.query==="string"?source.query.slice(0,200):""},
  };
}
"""

GRAPH_UI_JS = r"""
function createTraceMap(root,host){
  const viewport=root.querySelector(".map-viewport"),world=root.querySelector(".map-world");
  const [gridLayer,tilesLayer,bundlesLayer,edgesLayer,nodesLayer]=["grid","tiles","bundles","edges","nodes"].map(name=>root.querySelector(".map-"+name));
  const columnRuler=root.querySelector(".map-columns .map-ruler"),bandRuler=root.querySelector(".map-bands .map-ruler");
  const chips=root.querySelector(".map-chips"),menu=root.querySelector(".map-menu"),status=root.querySelector(".map-status");
  const controls={hops:$("#trace-map-hops"),layers:$("#trace-map-layers"),highlight:$("#trace-map-highlight"),query:$("#trace-map-query")};
  const motion=matchMedia("(prefers-reduced-motion: reduce)"),inset={left:156,top:28};
  const svg=(name,attributes)=>{
    const element=document.createElementNS("http://www.w3.org/2000/svg",name);
    for(const [key,value] of Object.entries(attributes))element.setAttribute(key,value);
    return element;
  };
  const clip=(text,length)=>text.length>length?text.slice(0,Math.max(0,length-1))+"…":text;
  let shown=false,index=null,atlas=null,visibility=null,summaries=null,bundles=[],disclosed=null,memo={};
  let disclosure={focus:null,hops:1,expanded:new Map(),open:new Map()},filter=mapNoFilter,restore;
  let camera=null,size={w:0,h:0},minScale=0.02,painted=null,rulerKey="",rulerAtlas=null,chipsMarkup="",frame=0,flight=0;
  let pendingReveal=null,menuFor=null,roving=null,drag=null,pinch=null;
  const pointers=new Map(),nodeEls=new Map(),tileEls=new Map();

  const box=()=>({w:size.w,h:size.h,...inset});
  // The overview fits the width and starts at the top; the map is usually far taller than wide, so it scrolls down.
  const frameAll=()=>{
    const scale=Math.min(1,Math.max(fitCamera(atlas,[],box()).scale,(size.w-inset.left)*0.95/Math.max(1,atlas.width)));
    return {scale,x:atlas.width/2-(inset.left+size.w)/2/scale,y:-inset.top/scale-8/scale};
  };
  const fitDrawn=current=>disclosed.drawn.size?fitCamera(atlas,[...disclosed.drawn],box(),current,1):frameAll();
  const worldRect=margin=>{
    const w=size.w/camera.scale,h=size.h/camera.scale;
    return {x0:camera.x-w*margin,y0:camera.y-h*margin,x1:camera.x+w*(1+margin),y1:camera.y+h*(1+margin)};
  };
  const screen=home=>[(home.x-camera.x)*camera.scale,(home.y-camera.y)*camera.scale];
  const inside=(x,y)=>x>=inset.left&&x<=size.w&&y>=inset.top&&y<=size.h;
  const centreOn=(home,scale=camera.scale)=>({scale,x:home.x-(inset.left+size.w)/2/scale,y:home.y-(inset.top+size.h)/2/scale});
  const scopeOut=band=>{
    const {systems,unallocated}=host.scope();
    if(band.kind==="system")return unallocated||!!systems&&!systems.has(band.system);
    return band.kind==="unallocated"&&!!systems;
  };

  function derive(){
    const scope=host.scope();
    if(memo.atlas!==atlas||memo.filter!==filter||memo.scope!==scope.key){
      visibility=mapVisibility(index,atlas,filter,scope);
      summaries=cellSummaries(atlas,visibility);
      bundles=mapBundles(atlas,filter,visibility);
      memo={atlas,filter,scope:scope.key};
    }
    disclosed=disclose(atlas,disclosure,filter,visibility);
  }
  function sync(){
    if(!shown)return;
    const next=host.index();
    let revealed=null;
    if(next!==index){
      const anchor=host.selected(),before=atlas?.homes.get(anchor);
      index=next;
      atlas=mapAtlas(index);
      minScale=Math.min(0.5,fitCamera(atlas,[],box()).scale*0.5);
      if(disclosure.focus&&!atlas.homes.has(disclosure.focus))disclosure={...disclosure,focus:null};
      if(pendingReveal&&pendingReveal.index!==index){
        const {id,direction}=pendingReveal;
        pendingReveal=null;
        if(direction&&atlas.homes.has(id)){
          const expanded=new Map(disclosure.expanded);
          expanded.set(id,new Set([...expanded.get(id)??[],direction]));
          disclosure={...disclosure,expanded};
          revealed={id,before:new Set(disclosed?.drawn)};
        }
      }
      const after=atlas.homes.get(anchor);
      if(camera&&before&&after)camera={...camera,x:camera.x+after.x-before.x,y:camera.y+after.y-before.y};
      gridLayer.innerHTML=atlas.bands.map((band,i)=>`<rect class="map-band${i%2?" alt":""}" x="0" y="${band.y}" width="${atlas.width}" height="${band.height}"/>`).join("")
        +atlas.columns.map(column=>`<line class="map-column" x1="${column.x}" y1="0" x2="${column.x}" y2="${atlas.height}"/>`).join("");
      buildControls();
      painted=null;
    }
    const restoring=restore!==undefined;
    if(restoring){
      ({disclosure,filter}=parseMapSnapshot(restore,atlas));
      restore=undefined;
    }
    derive();
    camera??=fitDrawn(null);
    syncControls();
    paint();
    if(restoring)flyTo(fitDrawn(camera));
    if(revealed){
      host.save();
      reveal([revealed.id,...[...disclosed.drawn].filter(id=>!revealed.before.has(id))]);
    }
  }

  function paint(){
    if(!shown||!camera||!size.w)return;
    const detail=detailFor(camera.scale),rect=worldRect(0.5),view=frameFor(atlas,disclosed,rect),overview=!disclosed.drawn.size;
    painted={detail,rect,scale:camera.scale};
    paintTiles(view.tiles,detail,overview);
    bundlesLayer.innerHTML=overview?bundles.map(bundleMarkup).join(""):"";
    const selected=host.selected();
    edgesLayer.innerHTML=view.edges.map(edge=>`<path class="map-edge${edge.from===selected||edge.to===selected?" hot":""}" data-field="${edge.field}" d="${routeEdge(atlas,edge)}"/>`).join("");
    nodesLayer.style.setProperty("--dot",Math.min(60,4/camera.scale)+"px");
    paintNodes(view.nodes,detail);
    paintStatus();
    applyCamera();
  }
  function applyCamera(){
    const {x,y,scale}=camera;
    world.setAttribute("transform",`translate(${-x*scale} ${-y*scale}) scale(${scale})`);
    columnRuler.style.transform=`translateX(${-x*scale}px)`;
    bandRuler.style.transform=`translateY(${-y*scale}px)`;
    paintRulers();
    paintChips();
  }
  // Pans and zooms only move the camera; the drawing is rebuilt once the view leaves its overscan or changes detail.
  function onFrame(){
    frame=0;
    const rect=worldRect(0);
    if(!painted||painted.detail!==detailFor(camera.scale)||Math.abs(Math.log(camera.scale/painted.scale))>0.3
      ||rect.x0<painted.rect.x0||rect.y0<painted.rect.y0||rect.x1>painted.rect.x1||rect.y1>painted.rect.y1)paint();
    else applyCamera();
  }
  const schedule=()=>{if(!frame)frame=requestAnimationFrame(onFrame);};
  const stopFlight=()=>{cancelAnimationFrame(flight);flight=0;};
  function flyTo(target){
    stopFlight();
    if(!camera||motion.matches||!shown){camera=target;schedule();return;}
    if(target===camera)return;
    const from=camera,started=performance.now(),cx=(inset.left+size.w)/2,cy=(inset.top+size.h)/2;
    const fx=from.x+cx/from.scale,fy=from.y+cy/from.scale,tx=target.x+cx/target.scale,ty=target.y+cy/target.scale;
    const tick=now=>{
      const t=Math.min(1,(now-started)/200),eased=t*(2-t);
      const scale=Math.exp(Math.log(from.scale)*(1-eased)+Math.log(target.scale)*eased);
      camera={scale,x:fx+(tx-fx)*eased-cx/scale,y:fy+(ty-fy)*eased-cy/scale};
      onFrame();
      flight=t<1?requestAnimationFrame(tick):0;
    };
    flight=requestAnimationFrame(tick);
  }
  function zoomTo(scale,at){
    const next=Math.min(2,Math.max(minScale,scale));
    stopFlight();
    camera={scale:next,x:camera.x+at.x/camera.scale-at.x/next,y:camera.y+at.y/camera.scale-at.y/next};
    schedule();
  }
  const zoomBy=factor=>zoomTo(camera.scale*factor,{x:(inset.left+size.w)/2,y:(inset.top+size.h)/2});
  function ensureVisible(point){
    const [x,y]=screen(point);
    if(x>=inset.left+40&&x<=size.w-40&&y>=inset.top+20&&y<=size.h-20)return;
    stopFlight();
    camera=centreOn(point);
    onFrame();
  }

  function paintTiles(cells,detail,overview){
    const {systems,unallocated}=host.scope(),seen=new Set(),scale=camera.scale;
    const highlight=filter.tones.size||filter.findings||filter.query.trim()||systems||unallocated;
    for(const cell of cells){
      const summary=summaries.get(cell.key),pages=disclosure.open.get(cell.key)??0;
      const more=pages&&cell.ids.length>pages*mapMetrics.page?Math.min(mapMetrics.page,cell.ids.length-pages*mapMetrics.page):0;
      const classes=["map-tile",overview?"":"ghost",pages?"open":"",summary.total?"":"empty",highlight&&!summary.matching?"dim":""].filter(Boolean).join(" ");
      const signature=[classes,detail,overview?Math.round(Math.log(scale)*4):0,more,...Object.values(summary)].join();
      seen.add(cell.key);
      let element=tileEls.get(cell.key);
      if(!element){
        element=svg("g",{"data-cell":cell.key,role:"button",tabindex:"-1"});
        tilesLayer.append(element);
        tileEls.set(cell.key,element);
      }
      if(element.dataset.signature===signature)continue;
      element.dataset.signature=signature;
      element.setAttribute("class",classes);
      const failed=summary.failed?`, ${summary.failed} failed`:"",flagged=summary.findings?`, ${summary.findings} with findings`:"";
      element.setAttribute("aria-label",`${cell.label}: ${summary.total} ${summary.total===1?"record":"records"}${failed}${flagged}. ${pages?"Open":"Press Enter to open"}.`);
      element.innerHTML=tileMarkup(cell,summary,overview,more);
    }
    for(const [key,element] of tileEls)if(!seen.has(key)){element.remove();tileEls.delete(key);}
  }
  function tileMarkup(cell,summary,overview,more){
    const {x,y,w,h}=cell,scale=camera.scale,bar=overview?Math.min(h/3,6/scale):4;
    const total=summary.passed+summary.failed+summary.blocked+summary.open;
    let offset=x;
    const segments=total?["passed","failed","blocked","open"].filter(tone=>summary[tone]).map(tone=>{
      const width=w*summary[tone]/total,part=`<rect class="map-bar tone-${tone}" x="${offset}" y="${y+h-bar}" width="${width}" height="${bar}"/>`;
      offset+=width;
      return part;
    }).join(""):"";
    const flag=summary.findings?` ⚑${summary.findings}`:"";
    const label=overview
      ?`<text class="map-count" x="${x+w/2}" y="${y+h/2}" font-size="${Math.min(h*0.5,14/scale)}">${summary.total}${flag}</text>`
      :`<text class="map-tile-label" x="${x+2}" y="${y-5}">${summary.total} ${summary.total===1?"record":"records"}${flag}</text>`;
    const page=more?`<text class="map-page" data-page="${escapeHtml(cell.key)}" x="${x+w-2}" y="${y-5}">Show ${more} more</text>`:"";
    return `<title>${escapeHtml(cell.label)}</title><rect class="map-cell" x="${x}" y="${y}" width="${w}" height="${h}" rx="6"/>${segments}${label}${page}`;
  }
  function bundleMarkup(bundle){
    const a=atlas.cells.get(bundle.from),b=atlas.cells.get(bundle.to),scale=camera.scale;
    const x1=a.x+a.w,y1=a.y+a.h/2,x2=b.x,y2=b.y+b.h/2,mid=(x1+x2)/2;
    const d=x2>x1?`M${x1} ${y1}C${mid} ${y1} ${mid} ${y2} ${x2} ${y2}`:`M${x1} ${y1}C${x1+80} ${y1} ${x1+80} ${y2} ${b.x+b.w} ${y2}`;
    return `<path class="map-bundle" d="${d}" style="stroke-width:${Math.min(9,1+Math.log2(bundle.count))}px"/>`
      +((x2-x1)*scale>48?`<text class="map-bundle-count" x="${mid}" y="${(y1+y2)/2}" font-size="${11/scale}">${bundle.count}</text>`:"");
  }
  function paintNodes(ids,detail){
    const selected=host.selected(),query=filter.query.trim(),seen=new Set();
    if(disclosed.drawn.size&&!disclosed.drawn.has(roving))roving=disclosed.drawn.has(selected)?selected:ids[0]??roving;
    for(const id of ids){
      const home=atlas.homes.get(id),record=index.records.get(id),counts=disclosed.frontier.get(id),sides=disclosure.expanded.get(id);
      const classes=["map-node",detail,"tone-"+home.tone,id===selected?"selected":"",id===disclosure.focus?"focus":"",
        visibility.get(id)==="dim"?"dim":"",query&&visibility.get(id)==="match"?"hit":""].filter(Boolean).join(" ");
      const signature=[classes,detail,home.x,home.y,counts.up,counts.down,counts.filtered,[...sides??[]].join()].join();
      seen.add(id);
      let element=nodeEls.get(id);
      if(!element){
        element=svg("g",{"data-node":id,role:"button"});
        nodesLayer.append(element);
        nodeEls.set(id,element);
      }
      if(element.tabIndex!==(id===roving?0:-1))element.setAttribute("tabindex",id===roving?"0":"-1");
      if(element.dataset.signature===signature)continue;
      element.dataset.signature=signature;
      element.setAttribute("class",classes);
      element.setAttribute("transform",`translate(${home.x} ${home.y})`);
      const more=[counts.up?`${counts.up} more upstream`:"",counts.down?`${counts.down} more downstream`:"",
        counts.filtered?`${counts.filtered} hidden by filters`:""].filter(Boolean).join(", ");
      element.setAttribute("aria-label",`${host.caption(record)}, ${record.type}, ${mapToneLabels[home.tone]}`
        +(home.findings?`, ${home.findings} ${home.findings===1?"finding":"findings"}`:"")+(more?`, ${more}`:""));
      element.innerHTML=nodeMarkup(record,home,detail,counts,sides);
    }
    for(const [id,element] of nodeEls)if(!seen.has(id)){element.remove();nodeEls.delete(id);}
    if(!disclosed.drawn.size){
      if(!tileEls.has(roving))roving=tileEls.keys().next().value??null;
      for(const [key,tile] of tileEls)tile.setAttribute("tabindex",key===roving?"0":"-1");
    }
    viewport.tabIndex=nodeEls.has(roving)||tileEls.has(roving)?-1:0;
  }
  function nodeMarkup(record,home,detail,counts,sides){
    const title=`<title>${escapeHtml(host.caption(record))} · ${escapeHtml(record.type)} · ${mapToneLabels[home.tone]}</title>`;
    if(detail==="overview")return title+`<circle class="map-dot"/>`;
    const chip=(side,x)=>{
      const text=counts[side]?`+${counts[side]}`:sides?.has(side)?"−":"";
      return text?`<g class="map-more" data-side="${side}"><rect x="${x}" y="-8" width="24" height="16" rx="8"/><text x="${x+12}" y="4">${text}</text></g>`:"";
    };
    const up=chip("up",-74),down=chip("down",50),left=up?-46:-68,right=down?46:70;
    const flag=home.findings?`<text class="map-flag" x="${right-4}" y="4">⚑</text>`:"";
    const room=Math.floor((right-left-(flag?12:0))/6.2);
    const name=detail==="card"?clip(String(record.row.Name?.trim()||record.row.Requirement?.trim()||"").replace(/\s+/g," "),room-record.id.length-1):"";
    return title+`<rect class="map-card" x="-76" y="-11" width="152" height="22" rx="5"/><rect class="map-tone" x="-76" y="-11" width="4" height="22" rx="2"/>`
      +`<text x="${left}" y="4"><tspan class="map-id">${escapeHtml(clip(record.id,room))}</tspan>${name.length>1?`<tspan class="map-name" dx="5">${escapeHtml(name)}</tspan>`:""}</text>`
      +flag+up+down;
  }
  function paintRulers(){
    const key=[camera.scale,memo.scope,[...filter.lanes].join()].join("\u0000");
    if(rulerKey===key&&rulerAtlas===atlas)return;
    rulerKey=key;
    rulerAtlas=atlas;
    const scale=camera.scale;
    columnRuler.innerHTML=atlas.columns.map(column=>{
      const off=filter.lanes.has(column.lane);
      return `<div class="${off?"off":""}" style="left:${column.x*scale}px;width:${column.width*scale}px" title="${escapeHtml(column.label)}">${escapeHtml(column.label)}${off?" (hidden)":""}</div>`;
    }).join("");
    bandRuler.innerHTML=atlas.bands.map(band=>{
      const style=`top:${band.y*scale}px;height:${band.height*scale}px;padding-inline-start:${6+Math.min(band.depth,8)*10}px`,dim=scopeOut(band)?" dim":"";
      return band.system
        ?`<button type="button" class="map-band-label${dim}" data-system="${escapeHtml(band.system)}" style="${style}" title="${escapeHtml(band.label)}: show links">${escapeHtml(band.label)}</button>`
        :`<div class="map-band-label${dim}" style="${style}">${escapeHtml(band.label)}</div>`;
    }).join("");
  }
  function paintChips(){
    const id=host.selected(),home=atlas.homes.get(id),parts=[];
    if(home&&disclosed.drawn.has(id)){
      const [x,y]=screen(home),record=index.records.get(id);
      if(detailFor(camera.scale)!=="overview"&&inside(x,y)){
        parts.push(`<button type="button" class="map-node-actions" data-actions-for="${escapeHtml(id)}" aria-haspopup="menu" aria-label="Actions for ${escapeHtml(host.caption(record))}" style="left:${x+30*camera.scale}px;top:${y-11*camera.scale}px">⋯</button>`);
      }
      const others=new Set(),placed=[];
      for(const edge of disclosed.edges){
        if(edge.from===id)others.add(edge.to);
        else if(edge.to===id)others.add(edge.from);
      }
      for(const other of others){
        const [ox,oy]=screen(atlas.homes.get(other));
        if(inside(ox,oy)||parts.length>12)continue;
        const arrow=ox<inset.left?"◂":ox>size.w?"▸":oy<inset.top?"▴":"▾",before=arrow==="◂"||arrow==="▴";
        let cx=Math.min(size.w-40,Math.max(inset.left+40,ox)),cy=Math.min(size.h-12,Math.max(inset.top+12,oy));
        while(placed.some(([px,py])=>Math.abs(px-cx)<90&&Math.abs(py-cy)<20)){
          if(arrow==="◂"||arrow==="▸")cy+=22;else cx+=95;
        }
        placed.push([cx,cy]);
        parts.push(`<button type="button" class="map-edge-chip" data-fly="${escapeHtml(other)}" style="left:${cx}px;top:${cy}px" title="${escapeHtml(host.caption(index.records.get(other)))}">${before?arrow+" ":""}${escapeHtml(other)}${before?"":" "+arrow}</button>`);
      }
    }
    const markup=parts.join("");
    if(markup!==chipsMarkup){chips.innerHTML=markup;chipsMarkup=markup;}
  }
  function paintStatus(){
    const focus=index.records.get(disclosure.focus),parts=[];
    if(!atlas.homes.size)parts.push("No needs, sources, requirements, tests or change requests to map.");
    else if(!disclosed.drawn.size)parts.push(`Overview of ${atlas.homes.size} records in ${atlas.cells.size} cells. Open a cell to see its records.`);
    else parts.push(focus?`Focus: ${host.caption(focus)}.`:"",`${disclosed.drawn.size} ${disclosed.drawn.size===1?"record":"records"} shown.`);
    if(disclosed.truncated)parts.push(`${disclosed.truncated} more are not drawn because the map shows at most ${mapMetrics.drawn} records. Collapse a side or refocus to see them.`);
    const text=parts.filter(Boolean).join(" ");
    if(status.textContent!==text)status.textContent=text;
  }

  function change(next){
    disclosure=next;
    derive();
    paint();
    host.save();
  }
  // Fit what changed, but never zoom out past readable labels: far neighbours show as chips on the border instead.
  function reveal(ids){
    const fit=fitCamera(atlas,ids,box(),camera,1);
    if(fit===camera||fit.scale>=0.6)return flyTo(fit);
    const homes=ids.map(id=>atlas.homes.get(id)),scale=Math.max(0.6,Math.min(camera.scale,1)),w=(size.w-inset.left)/scale,h=(size.h-inset.top)/scale;
    const clamp=(value,anchor,span)=>Math.min(anchor+span*0.4,Math.max(anchor-span*0.4,value));
    const mid=(key,anchor,span)=>clamp((Math.min(...homes.map(home=>home[key]))+Math.max(...homes.map(home=>home[key])))/2,anchor,span);
    flyTo(centreOn({x:mid("x",homes[0].x,w),y:mid("y",homes[0].y,h)},scale));
  }
  function select(id){
    roving=id;
    host.select(id);
    paint();
    nodeEls.get(id)?.focus({preventScroll:true});
  }
  function setSide(id,side,on){
    const before=new Set(disclosed.drawn),expanded=new Map(disclosure.expanded),sides=new Set(expanded.get(id));
    if(on)sides.add(side);else sides.delete(side);
    if(sides.size)expanded.set(id,sides);else expanded.delete(id);
    change({...disclosure,expanded});
    reveal([id,...[...disclosed.drawn].filter(other=>!before.has(other))]);
  }
  const toggleSide=(id,side)=>setSide(id,side,!!disclosed.frontier.get(id)?.[side]);
  function toggleCell(key,pages=disclosure.open.has(key)?0:1){
    const before=new Set(disclosed.drawn),open=new Map(disclosure.open);
    if(pages)open.set(key,pages);else open.delete(key);
    roving=key;
    change({...disclosure,open});
    const added=[...disclosed.drawn].filter(id=>!before.has(id));
    if(added.length)reveal(added);
  }
  function setFocus(id){
    disclosure={focus:id,hops:disclosure.hops,expanded:new Map(),open:new Map()};
    pendingReveal=null;
    closeMenu();
    if(id){roving=id;host.select(id);}
    derive();
    paint();
    if(id)reveal([id,...disclosed.drawn]);
    else flyTo(frameAll());
  }
  const focusOn=id=>host.step(()=>setFocus(id),id??"");
  function move(item,direction){
    const tiles=!item.dataset.node,from=item.dataset.node??item.dataset.cell;
    const points=tiles?new Map([...atlas.cells.values()].map(cell=>[cell.key,{x:cell.x+cell.w/2,y:cell.y+cell.h/2}]))
      :new Map([...disclosed.drawn].map(id=>[id,atlas.homes.get(id)]));
    const next=nearestInDirection(points,from,direction);
    if(!next)return;
    roving=next;
    ensureVisible(points.get(next));
    if(!tiles)host.select(next);
    paint();
    (nodeEls.get(next)??tileEls.get(next))?.focus({preventScroll:true});
  }

  function openMenu(id){
    const record=index.records.get(id);
    if(!record)return;
    roving=id;
    host.select(id);
    paint();
    const counts=disclosed.frontier.get(id),actions=mapActions(record,host.writable());
    menuFor={id,actions};
    menu.innerHTML=actions.map((action,i)=>{
      const count=action.id==="expand"?counts?.[action.direction]??0:null;
      return `<button type="button" role="menuitem" data-action="${i}"${count===0?" disabled":""}>${escapeHtml(action.label)}${count?` (${count})`:""}</button>`;
    }).join("");
    menu.hidden=false;
    const [x,y]=screen(atlas.homes.get(id));
    menu.style.left=Math.max(4,Math.min(size.w-menu.offsetWidth-4,x+80*camera.scale))+"px";
    menu.style.top=Math.max(4,Math.min(size.h-menu.offsetHeight-4,y-11))+"px";
    menu.querySelector("button:enabled")?.focus();
  }
  function closeMenu(restoreFocus=false){
    if(menu.hidden)return;
    const id=menuFor?.id;
    menu.hidden=true;
    menuFor=null;
    if(restoreFocus)nodeEls.get(id)?.focus({preventScroll:true});
  }
  function run(action,id){
    closeMenu(action.id==="expand");
    if(action.id==="focus")focusOn(id);
    else if(action.id==="links")host.openLinks(id);
    else if(action.id==="grid")host.showInGrid(id);
    else if(action.id==="expand")setSide(id,action.direction,true);
    else if(action.id==="link"){pendingReveal={id,direction:mapFields[action.field]??null,index};host.editLink(action.field,id);}
    else if(action.id==="child")host.addChild(id);
  }

  function buildControls(){
    const lanes=[...new Set(atlas.columns.map(column=>column.lane))];
    controls.layers.innerHTML=`<div class="menu-label">Records</div>`
      +lanes.map(lane=>`<label><input type="checkbox" data-lane="${lane}"> ${escapeHtml(mapLaneLabels[lane])}</label>`).join("")
      +`<div class="menu-label">Links</div>`
      +Object.keys(mapFields).map(field=>`<label><input type="checkbox" data-field="${escapeHtml(field)}"> ${escapeHtml(field)}</label>`).join("");
    controls.highlight.innerHTML=`<div class="menu-label">Status</div>`
      +Object.entries(mapToneLabels).map(([tone,text])=>`<label><input type="checkbox" data-tone="${tone}"> ${escapeHtml(text)}</label>`).join("")
      +`<label><input type="checkbox" data-findings> Has findings</label>`;
  }
  function syncControls(){
    controls.hops.value=String(disclosure.hops);
    for(const input of controls.layers.querySelectorAll("input")){
      input.checked=input.dataset.lane?!filter.lanes.has(input.dataset.lane):!filter.fields.has(input.dataset.field);
    }
    for(const input of controls.highlight.querySelectorAll("input")){
      input.checked=input.dataset.tone?filter.tones.has(input.dataset.tone):filter.findings;
    }
    if(controls.query.value!==filter.query&&document.activeElement!==controls.query)controls.query.value=filter.query;
  }
  const toggled=(set,item,on)=>{const next=new Set(set);if(on)next.add(item);else next.delete(item);return next;};
  function setFilter(next){
    filter={...filter,...next};
    host.save();
    host.render();
  }
  controls.hops.addEventListener("change",()=>{if(atlas)change({...disclosure,hops:Number(controls.hops.value)});});
  controls.layers.addEventListener("change",event=>{
    const {lane,field}=event.target.dataset;
    if(lane)setFilter({lanes:toggled(filter.lanes,lane,!event.target.checked)});
    else if(field)setFilter({fields:toggled(filter.fields,field,!event.target.checked)});
  });
  controls.highlight.addEventListener("change",event=>{
    const {tone}=event.target.dataset;
    if(tone)setFilter({tones:toggled(filter.tones,tone,event.target.checked)});
    else setFilter({findings:event.target.checked});
  });
  controls.query.addEventListener("input",()=>setFilter({query:controls.query.value}));
  controls.query.addEventListener("keydown",event=>{
    if(event.key!=="Enter"||!atlas)return;
    event.preventDefault();
    const query=controls.query.value.trim().toLocaleLowerCase();
    const found=query&&atlas.order.find(id=>{
      const record=index.records.get(id);
      return [id,record.row.Name,record.row.Requirement].some(text=>String(text??"").toLocaleLowerCase().includes(query));
    });
    if(found)focusOn(found);
    else if(query)status.textContent=`No record on the map matches “${controls.query.value.trim()}”.`;
  });
  document.addEventListener("pointerdown",event=>{
    for(const details of document.querySelectorAll(".trace-map-menu[open]"))if(!details.contains(event.target))details.open=false;
    if(!menu.hidden&&!menu.contains(event.target))closeMenu();
  });
  $("#trace-map-filters").addEventListener("keydown",event=>{
    const details=event.target.closest(".trace-map-menu[open]");
    if(event.key!=="Escape"||!details)return;
    event.preventDefault();
    details.open=false;
    details.querySelector("summary").focus();
  });

  viewport.addEventListener("wheel",event=>{
    if(!camera)return;
    event.preventDefault();
    const unit=event.deltaMode===1?16:event.deltaMode===2?size.h:1,bounds=viewport.getBoundingClientRect();
    if(event.ctrlKey||event.metaKey)zoomTo(camera.scale*Math.exp(-event.deltaY*unit*0.002),{x:event.clientX-bounds.left,y:event.clientY-bounds.top});
    else{
      stopFlight();
      camera={...camera,x:camera.x+event.deltaX*unit/camera.scale,y:camera.y+event.deltaY*unit/camera.scale};
      schedule();
    }
  },{passive:false});
  viewport.addEventListener("pointerdown",event=>{
    if(!camera||event.target.closest("button,.map-menu"))return;
    pointers.set(event.pointerId,{x:event.clientX,y:event.clientY});
    if(pointers.size===2){
      const [a,b]=[...pointers.values()];
      pinch={distance:Math.hypot(a.x-b.x,a.y-b.y)||1,scale:camera.scale};
      drag=null;
    }else if(event.button===0)drag={id:event.pointerId,x:event.clientX,y:event.clientY,from:camera,moved:false,target:event.target};
  });
  viewport.addEventListener("pointermove",event=>{
    if(!pointers.has(event.pointerId))return;
    pointers.set(event.pointerId,{x:event.clientX,y:event.clientY});
    if(pinch&&pointers.size===2){
      const [a,b]=[...pointers.values()],bounds=viewport.getBoundingClientRect();
      zoomTo(pinch.scale*Math.hypot(a.x-b.x,a.y-b.y)/pinch.distance,{x:(a.x+b.x)/2-bounds.left,y:(a.y+b.y)/2-bounds.top});
      return;
    }
    if(drag?.id!==event.pointerId)return;
    const dx=event.clientX-drag.x,dy=event.clientY-drag.y;
    if(!drag.moved&&Math.hypot(dx,dy)<4)return;
    if(!drag.moved){
      drag.moved=true;
      viewport.setPointerCapture(event.pointerId);
      viewport.classList.add("panning");
      stopFlight();
    }
    camera={...camera,x:drag.from.x-dx/camera.scale,y:drag.from.y-dy/camera.scale};
    schedule();
  });
  const release=event=>{
    pointers.delete(event.pointerId);
    if(pointers.size<2)pinch=null;
    if(drag?.id!==event.pointerId)return;
    const {moved,target}=drag;
    drag=null;
    viewport.classList.remove("panning");
    if(moved||event.type!=="pointerup")return;
    const node=target.closest("[data-node]"),side=target.closest("[data-side]")?.dataset.side;
    const page=target.closest("[data-page]")?.dataset.page,cell=target.closest("[data-cell]")?.dataset.cell;
    if(node&&side)toggleSide(node.dataset.node,side);
    else if(node)select(node.dataset.node);
    else if(page)toggleCell(page,disclosure.open.get(page)+1);
    else if(cell)toggleCell(cell);
  };
  viewport.addEventListener("pointerup",release);
  viewport.addEventListener("pointercancel",release);
  viewport.addEventListener("dblclick",event=>{
    const id=event.target.closest("[data-node]")?.dataset.node;
    if(id&&!event.target.closest("[data-side]"))focusOn(id);
  });
  viewport.addEventListener("contextmenu",event=>{
    const id=event.target.closest("[data-node]")?.dataset.node;
    if(!id)return;
    event.preventDefault();
    openMenu(id);
  });
  chips.addEventListener("click",event=>{
    const button=event.target.closest("button");
    if(button?.dataset.actionsFor)return openMenu(button.dataset.actionsFor);
    const home=atlas.homes.get(button?.dataset.fly);
    if(!home)return;
    roving=home.id;
    host.select(home.id);
    paint();
    flyTo(centreOn(home));
  });
  bandRuler.addEventListener("click",event=>{
    const system=event.target.closest("[data-system]")?.dataset.system;
    if(system)host.openLinks(system);
  });
  menu.addEventListener("click",event=>{
    const button=event.target.closest("[data-action]");
    if(button&&menuFor)run(menuFor.actions[Number(button.dataset.action)],menuFor.id);
  });
  menu.addEventListener("keydown",event=>{
    const items=[...menu.querySelectorAll("button:enabled")],at=items.indexOf(document.activeElement);
    if(event.key==="Escape")closeMenu(true);
    else if(event.key==="Tab")closeMenu();
    else if(event.key==="ArrowDown")items[(at+1)%items.length]?.focus();
    else if(event.key==="ArrowUp")items[(at-1+items.length)%items.length]?.focus();
    else if(event.key==="Home")items[0]?.focus();
    else if(event.key==="End")items.at(-1)?.focus();
    else return;
    if(event.key!=="Tab")event.preventDefault();
    event.stopPropagation();
  });
  root.addEventListener("keydown",event=>{
    if(event.defaultPrevented||event.isComposing||!atlas||event.target.closest("input,select,textarea,button,.map-menu"))return;
    const item=event.target.closest("[data-node],[data-cell]"),id=item?.dataset.node,cell=item?.dataset.cell;
    const plain=!event.ctrlKey&&!event.metaKey&&!event.altKey;
    const direction={ArrowLeft:"left",ArrowRight:"right",ArrowUp:"up",ArrowDown:"down"}[event.key];
    if(direction&&item&&plain&&!event.shiftKey)move(item,direction);
    else if(event.key==="Enter"&&id)focusOn(id);
    else if(event.key===" "&&id)select(id);
    else if((event.key==="Enter"||event.key===" ")&&cell)toggleCell(cell);
    else if((event.key==="["||event.key==="]")&&id)toggleSide(id,event.key==="["?"up":"down");
    else if((event.key==="ContextMenu"||event.shiftKey&&event.key==="F10")&&id)openMenu(id);
    else if((event.key==="+"||event.key==="=")&&plain)zoomBy(1.25);
    else if(event.key==="-"&&plain)zoomBy(0.8);
    else if(event.key==="0"&&plain)flyTo(fitDrawn(null));
    else if(event.key==="Escape"&&(disclosure.focus||disclosure.open.size))focusOn(null);
    else if(event.key==="/"&&plain){controls.query.focus();controls.query.select();}
    else return;
    event.preventDefault();
    event.stopPropagation();
  });
  new ResizeObserver(()=>{
    const before=size;
    size={w:viewport.clientWidth,h:viewport.clientHeight};
    painted=null;
    if(!camera||!before.w||!size.w)return;
    camera={...camera,x:camera.x+(before.w-size.w)/2/camera.scale,y:camera.y+(before.h-size.h)/2/camera.scale};
    schedule();
  }).observe(viewport);

  return {
    show(){
      if(!shown){shown=true;size={w:viewport.clientWidth,h:viewport.clientHeight};}
      sync();
    },
    hide(){
      shown=false;
      closeMenu();
      stopFlight();
      cancelAnimationFrame(frame);
      frame=0;
    },
    focus(id){
      if(!atlas?.homes.has(id))return;
      if(id!==disclosure.focus)return setFocus(id);
      roving=id;
      host.select(id);
      paint();
      reveal([id]);
    },
    focusNode:()=>nodeEls.get(roving)?.focus({preventScroll:true}),
    apply(snapshot){restore=snapshot??null;},
    place:()=>mapSnapshot(disclosure,filter),
    summary:()=>`${atlas?.homes.size??0} records on the trace map`,
    filters(){
      const result=[],clear=next=>()=>{filter={...filter,...next};host.save();};
      for(const lane of filter.lanes)result.push([`Trace map hides ${mapLaneLabels[lane].toLowerCase()}`,clear({lanes:toggled(filter.lanes,lane,false)})]);
      for(const field of filter.fields)result.push([`Trace map hides ${field} links`,clear({fields:toggled(filter.fields,field,false)})]);
      if(filter.tones.size)result.push([`Trace map status: ${[...filter.tones].map(tone=>mapToneLabels[tone]).join(" or ")}`,clear({tones:new Set()})]);
      if(filter.findings)result.push(["Trace map records with findings",clear({findings:false})]);
      if(filter.query.trim())result.push([`Trace map matches “${filter.query.trim()}”`,clear({query:""})]);
      return result;
    },
  };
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
<section id="trace-map" aria-label="Trace map" hidden>
  <div class="map-viewport" tabindex="-1">
    <svg class="map-svg" role="group" aria-label="Trace map records">
      <g class="map-world"><g class="map-grid"></g><g class="map-tiles"></g><g class="map-bundles"></g><g class="map-edges"></g><g class="map-nodes"></g></g>
    </svg>
    <div class="map-columns" aria-hidden="true"><div class="map-ruler"></div></div>
    <div class="map-bands" role="group" aria-label="Systems"><div class="map-ruler"></div></div>
    <div class="map-chips"></div>
    <div class="map-menu" role="menu" aria-label="Record actions" hidden></div>
  </div>
  <p class="map-status meta" role="status"></p>
</section>
"""

GRAPH_CSS = """
:root {--map-passed:#1a7f37;--map-failed:#cf222e;--map-blocked:#9a6700;--map-open:#8c959f}
@media(prefers-color-scheme:dark) {:root {--map-passed:#3fb950;--map-failed:#f85149;--map-blocked:#d29922;--map-open:#6e7681}}
#trace-map {display:flex;flex-direction:column;flex:1 1 auto;min-height:min(460px,75vh)}
#trace-map[hidden],#trace-map-filters[hidden] {display:none}
#trace-map-filters {display:flex;flex-wrap:wrap;align-items:center;gap:6px}
#trace-map-query {width:12rem}
.trace-map-menu {position:relative}
.trace-map-menu>summary {cursor:pointer;padding:2px 7px;border:1px solid var(--line);border-radius:4px;background:var(--panel)}
.trace-map-menu>.popover {left:auto;right:0;padding:6px 4px}
.trace-map-menu .menu-label {padding:3px 6px;color:var(--muted);font-size:.85em}
.map-viewport {position:relative;flex:1;min-height:0;overflow:hidden;background:var(--bg);touch-action:none;overscroll-behavior:contain;cursor:grab;outline:none}
.map-viewport.panning {cursor:grabbing}
.map-viewport:focus-visible {box-shadow:inset 0 0 0 2px var(--accent)}
.map-svg {position:absolute;inset:0;width:100%;height:100%;display:block;font-size:11px;user-select:none}
.map-band {fill:var(--panel)}
.map-band.alt {fill:var(--bg)}
.map-column {stroke:var(--line);vector-effect:non-scaling-stroke}
.map-tile {cursor:pointer}
.map-cell {fill:var(--panel);stroke:var(--line);vector-effect:non-scaling-stroke}
.map-tile.open .map-cell {stroke:var(--accent);stroke-dasharray:4 3}
.map-tile.ghost {opacity:.45}
.map-tile.ghost.open {opacity:1}
.map-tile.dim,.map-tile.empty {opacity:.25}
.map-tile:focus,.map-node:focus {outline:none}
.map-tile:focus-visible .map-cell,.map-node:focus-visible .map-card {stroke:var(--accent);stroke-width:3px}
.map-count {fill:var(--text);font-weight:700;text-anchor:middle;dominant-baseline:central}
.map-tile-label {fill:var(--muted)}
.map-page {fill:var(--accent);text-anchor:end;text-decoration:underline}
.map-bar.tone-passed,.map-node.tone-passed .map-tone {fill:var(--map-passed)}
.map-bar.tone-failed,.map-node.tone-failed .map-tone {fill:var(--map-failed)}
.map-bar.tone-blocked,.map-node.tone-blocked .map-tone {fill:var(--map-blocked)}
.map-bar.tone-open,.map-node.tone-open .map-tone {fill:var(--map-open)}
.map-node.tone-none .map-tone {fill:transparent}
.map-bundle,.map-bundle-count,.map-edge {pointer-events:none}
.map-bundle {fill:none;stroke:var(--accent);opacity:.35;vector-effect:non-scaling-stroke}
.map-bundle-count {fill:var(--muted);text-anchor:middle;dominant-baseline:central}
.map-edge {fill:none;stroke:var(--muted);stroke-width:1.2px;opacity:.7;vector-effect:non-scaling-stroke}
.map-edge[data-field="Verified by"],.map-edge[data-field="Test plan"] {stroke-dasharray:5 3}
.map-edge[data-field="Affects"] {stroke:var(--map-blocked)}
.map-edge.hot {stroke:var(--accent);stroke-width:2px;opacity:1}
.map-node {cursor:pointer}
.map-card {fill:var(--panel);stroke:var(--line);vector-effect:non-scaling-stroke}
.map-node.selected .map-card {fill:var(--selected);stroke:var(--accent)}
.map-node.focus .map-card {stroke:var(--accent);stroke-width:2.5px}
.map-node.hit .map-card {stroke:var(--accent);stroke-dasharray:3 2}
.map-node.dim {opacity:.3}
.map-dot {fill:var(--accent);r:var(--dot)}
.map-node.tone-failed .map-dot {fill:var(--map-failed)}
.map-id {font-weight:700;fill:var(--text)}
.map-node.compact .map-id {font-size:15px}
.map-name {fill:var(--muted)}
.map-flag {fill:var(--trace-finding);text-anchor:end;font-weight:700}
.map-more rect {fill:var(--bg);stroke:var(--accent);vector-effect:non-scaling-stroke}
.map-more text {fill:var(--accent);font-size:9.5px;font-weight:700;text-anchor:middle}
.map-columns {position:absolute;top:0;left:0;right:0;height:26px;overflow:hidden;background:var(--panel);border-bottom:1px solid var(--line);z-index:2;pointer-events:none}
.map-columns .map-ruler>div {position:absolute;top:0;height:26px;line-height:26px;padding:0 8px;box-sizing:border-box;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;border-inline-start:1px solid var(--line)}
.map-columns .map-ruler>.off {color:var(--muted);font-weight:400}
.map-bands {position:absolute;top:0;left:0;bottom:0;width:150px;overflow:hidden;background:var(--panel);border-inline-end:1px solid var(--line);z-index:3}
.map-band-label {position:absolute;left:0;width:150px;box-sizing:border-box;margin:0;padding:4px 6px;border:0;border-top:1px solid var(--line);border-radius:0;background:none;font-size:12px;font-weight:600;line-height:1.25;text-align:start;overflow:hidden;color:var(--text)}
button.map-band-label:hover,button.map-band-label:focus-visible {background:var(--selected)}
.map-band-label.dim {color:var(--muted);font-weight:400}
.map-chips {position:absolute;inset:0;pointer-events:none;z-index:4}
.map-chips button {position:absolute;pointer-events:auto;transform:translate(-50%,-50%);width:auto;height:auto;padding:1px 7px;font-size:11px;font-weight:600;white-space:nowrap;border:1px solid var(--accent);border-radius:10px;background:var(--panel);color:var(--accent)}
.map-chips .map-node-actions {transform:translate(0,-50%);padding:0 6px;line-height:16px}
.map-menu {position:absolute;z-index:6;display:grid;min-width:13rem;padding:4px;background:var(--panel);border:1px solid var(--line);border-radius:6px;box-shadow:var(--shadow)}
.map-menu[hidden] {display:none}
.map-menu button {width:100%;height:auto;padding:5px 9px;border:0;border-radius:4px;background:none;font-weight:400;text-align:start}
.map-menu button:enabled:hover,.map-menu button:focus-visible {background:var(--selected)}
.map-menu button:disabled {color:var(--muted);cursor:default}
.map-status {margin:0;padding:3px 12px;border-top:1px solid var(--line);background:var(--panel)}
.map-status:empty {display:none}
@media print {#trace-map {display:none}}
"""
