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
      const keys=new Map(cell.ids.map(id=>[id,anchorOf(index.records.get(id))]));
      cell.ids.sort((a,b)=>keys.get(a)-keys.get(b)||rowOrder.get(a)-rowOrder.get(b));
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

  const links=new Map(members.map(record=>[record.id,{up:[],down:[]}])),edges=[];
  for(const record of members){
    for(const [field,direction] of Object.entries(mapFields)){
      for(const target of record.outgoing.get(field)??[]){
        if(!links.has(target.id)||target===record)continue;
        edges.push({key:`${record.id}\t${field}\t${target.id}`,from:record.id,to:target.id,field});
        links.get(record.id)[direction].push({id:target.id,field});
        links.get(target.id)[direction==="up"?"down":"up"].push({id:record.id,field});
      }
    }
  }
  const priority=link=>{const home=homes.get(link.id);return [home.findings?0:1,home.tone==="failed"?0:1,home.rank];};
  const byPriority=(a,b)=>{const p=priority(a),q=priority(b);return p[0]-q[0]||p[1]-q[1]||p[2]-q[2];};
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
    const key=a.cell+"\n"+b.cell,bundle=bundles.get(key)??{key,from:a.cell,to:b.cell,count:0,fields:{}};
    bundle.count++;
    bundle.fields[edge.field]=(bundle.fields[edge.field]??0)+1;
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
  if(current&&homes.length){
    const x0=current.x+(viewport.left+w*0.05)/current.scale,x1=current.x+(viewport.left+w*0.95)/current.scale;
    const y0=current.y+(viewport.top+h*0.05)/current.scale,y1=current.y+(viewport.top+h*0.95)/current.scale;
    if(box.x0>=x0&&box.x1<=x1&&box.y0>=y0&&box.y1<=y1)return current;
  }
  const scale=Math.min(maxScale,(w*0.8)/Math.max(1,box.x1-box.x0),(h*0.8)/Math.max(1,box.y1-box.y0));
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
