"""Trace map: a stable, deterministic graph of traceability for opted-in reports."""

GRAPH_MODEL_JS = r"""
const mapLanes={Need:"origins",Source:"origins",Requirement:"requirements",Test:"tests","Test plan":"plans","Change request":"changes"};
const mapLaneLabels={origins:"Sources & needs",requirements:"Requirements",tests:"Tests",plans:"Test plans",changes:"Change requests"};
const mapFields={"Derived from":"up","Source refs":"up","Verified by":"down","Test plan":"down","Affects":"down"};
const mapMembershipFields=["Part of","Allocated to"];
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
const mapSystems=record=>record.outgoing.get("Allocated to")??[];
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
    if(high-low<=room)return (low+high-room)/2;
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
  const viewport=root.querySelector(".map-viewport"),world=root.querySelector(".map-world"),edgesLayer=root.querySelector(".map-edges");
  const labelsLayer=root.querySelector(".map-labels"),cardsLayer=root.querySelector(".map-cards"),heads=root.querySelector(".map-head-labels");
  const trailBar=root.querySelector(".map-trail"),status=root.querySelector(".map-status"),empty=root.querySelector(".map-empty");
  const menu=root.querySelector(".map-menu"),ends={up:root.querySelector(".map-end.up"),down:root.querySelector(".map-end.down")};
  const controls={depth:$("#trace-map-depth"),category:$("#trace-map-category"),layers:$("#trace-map-layers"),
    highlight:$("#trace-map-highlight"),query:$("#trace-map-query")};
  const motion=matchMedia("(prefers-reduced-motion: reduce)"),cardEls=new Map(),zoom={min:0.6,max:1.5};
  let shown=false,index=null,intent={focus:null,depth:1,pages:new Map()},filter=mapNoFilter,trail=[],restore;
  let hood=null,layout=null,camera={x:0,y:0,scale:1},size={w:0,h:0},roving=null,menuFor=null,drag=null,dragged=false,hovered=null;
  let cardHeight=mapMetrics.card,calibrated=0;

  const record=id=>index.records.get(id);
  const onMap=id=>!!mapLanes[index?.records.get(id)?.type];
  const fits=()=>Math.max(1,Math.floor((size.h-2*mapMetrics.pad-mapMetrics.stub-mapMetrics.laneHead)/(cardHeight+mapMetrics.gap)));
  const headLabel=column=>column<0?`Upstream ${-column}`:column?`Downstream ${column}`:"Focus";

  function sync(){
    if(!shown)return;
    const next=host.index();
    if(next!==index){
      index=next;
      buildControls();
      if(!mapCategories(index).includes(filter.category))filter={...filter,category:""};
      if(intent.focus&&!onMap(intent.focus))intent={...intent,focus:null,pages:new Map()};
      trail=trail.filter(onMap);
    }
    const restoring=restore!==undefined;
    if(restoring){
      ({intent,filter,trail}=parseMapSnapshot(restore,index));
      restore=undefined;
    }
    syncControls();
    paint({centre:restoring||!layout});
  }

  function paint({centre=false,animate=false,reveal=null}={},settled=false){
    if(!shown||!index||!size.w)return;
    const selected=host.selected(),scope=host.scope();
    hood=intent.focus?neighbourhood(index,{...intent,selected},filter,scope,fits):null;
    const before=animate&&layout&&!motion.matches?{cards:layout.cards,camera}:null;
    empty.hidden=!!hood;
    world.hidden=heads.parentElement.hidden=!hood;
    if(!hood){
      layout=null;
      for(const element of cardEls.values())element.remove();
      cardEls.clear();
      paintEmpty(scope);
      paintChrome();
      return;
    }
    const frame=mapFrame(hood,size),ids=frame.shown.flatMap(column=>column.entries.map(entry=>entry.id)),onScreen=new Set(ids);
    for(const [id,element] of cardEls)if(!onScreen.has(id)){element.remove();cardEls.delete(id);}
    if(!onScreen.has(roving))roving=onScreen.has(selected)?selected:hood.focus;
    for(const id of ids)paintCard(id,selected,frame.width,onScreen,scope);
    const heights=new Map(ids.map(id=>[id,cardEls.get(id).offsetHeight]));
    // Page sizes come from the typical neighbour card at this card width, measured once so pages stay put while exploring.
    const plain=ids.filter(id=>id!==hood.focus&&id!==selected).map(id=>heights.get(id)).sort((a,b)=>a-b);
    if(!settled&&plain.length&&calibrated!==frame.width){
      calibrated=frame.width;
      const typical=plain[plain.length>>1];
      if(Math.abs(typical-cardHeight)>8){cardHeight=typical;return paint({centre,animate,reveal},true);}
    }
    layout=layoutHood(hood,heights,size);
    for(const [id,box] of layout.cards){
      const element=cardEls.get(id);
      element.style.left=box.x+"px";
      element.style.top=box.y+"px";
    }
    labelsLayer.innerHTML=layout.lanes.map(lane=>`<div class="map-lane" style="left:${lane.x}px;top:${lane.y}px;width:${lane.w}px">${escapeHtml(mapLaneLabels[lane.lane])} <span>${lane.count}</span></div>`).join("")
      +layout.stubs.map(stub=>`<div class="map-stub" style="left:${stub.x}px;top:${stub.y}px;width:${stub.w}px">`
        +(stub.hidden?`<button type="button" data-page="${stub.column}">+${stub.hidden} more</button>`:"")
        +(stub.filtered?`<span>${stub.filtered} hidden by filters</span>`:"")+`</div>`).join("");
    edgesLayer.innerHTML=layout.edges.map(edge=>`<path class="map-edge" data-from="${escapeHtml(edge.from)}" data-to="${escapeHtml(edge.to)}" data-field="${escapeHtml(edge.field)}" d="${edge.d}"/>`).join("");
    heads.innerHTML=layout.columnsShown.map(column=>`<div>${headLabel(column.column)}</div>`).join("");
    if(centre){
      const box=layout.cards.get(hood.focus);
      camera={...camera,x:box.x+box.w/2-size.w/2/camera.scale,y:box.y+box.h/2-size.h/2/camera.scale};
    }else if(reveal&&layout.cards.has(reveal))camera=revealed(layout.cards.get(reveal));
    camera=clampCamera(camera,layout.bounds,size);
    applyCamera();
    paintHot();
    paintChrome();
    if(before)flip(before);
  }
  function paintCard(id,selected,width,onScreen,scope){
    const item=record(id),open=id===hood.focus||id===selected,tone=mapTone(index.values,item),{text,truncated}=cardText(item,open);
    const state=mapVisibility(index,item,filter,scope),findings=mapFindings(index).get(id)??0;
    const skips=(hood.skips.get(id)??[]).filter(other=>onScreen.has(other)).length;
    let element=cardEls.get(id);
    if(!element){
      element=document.createElement("div");
      element.dataset.node=id;
      element.setAttribute("role","group");
      element.setAttribute("aria-roledescription","record");
      cardsLayer.append(element);
      cardEls.set(id,element);
    }
    element.className=["map-card","tone-"+tone,open?"open":"",id===hood.focus?"focus":"",id===selected?"selected":"",
      state==="dim"?"dim":"",filter.query.trim()&&state==="match"?"hit":""].filter(Boolean).join(" ");
    element.style.width=width+"px";
    element.tabIndex=id===roving?0:-1;
    const status=[id===hood.focus?item.type:"",tone==="none"?"":mapToneLabels[tone]].filter(Boolean).join(" · ");
    const name=item.row.Requirement?.trim()?item.row.Name?.trim():"";
    const systems=open?mapSystems(item):[];
    const markup=`<div class="map-card-head"><span class="map-id">${escapeHtml(id)}</span><span class="map-state">${escapeHtml(status)}</span>`
      +(findings?`<span class="map-flag" title="${findings} ${findings===1?"finding":"findings"}">⚑ ${findings}</span>`:"")
      +(open?`<button type="button" class="map-card-actions" data-actions-for="${escapeHtml(id)}" aria-haspopup="menu" aria-label="Actions for ${escapeHtml(id)}">__ICON_MORE__</button>`:"")+`</div>`
      +(name?`<div class="map-name">${escapeHtml(name)}</div>`:"")
      +(text?`<div class="map-text">${escapeHtml(text)}</div>`:"")
      +(open&&truncated?`<button type="button" class="map-more-text" data-links-for="${escapeHtml(id)}">More in Links</button>`:"")
      +(systems.length?`<div class="map-systems">${systems.map(system=>`<button type="button" data-system="${escapeHtml(system.id)}" title="Show only records in ${escapeHtml(host.caption(system))}">${escapeHtml(system.row.Name?.trim()||system.id)}</button>`).join("")}</div>`:"")
      +(skips?`<div class="map-skips">Also links to ${skips} on screen</div>`:"");
    if(element.dataset.markup!==markup){element.innerHTML=markup;element.dataset.markup=markup;}
    element.setAttribute("aria-label",`${host.caption(item)}, ${item.type}`+(status?`, ${status}`:"")
      +(findings?`, ${findings} ${findings===1?"finding":"findings"}`:"")+(id===hood.focus?", focus":""));
  }
  function revealed(box){
    const s=camera.scale,top=(box.y-camera.y)*s,bottom=(box.y+box.h-camera.y)*s,left=(box.x-camera.x)*s,right=(box.x+box.w-camera.x)*s;
    let {x,y}=camera;
    if(bottom>size.h-8)y+=(Math.min(bottom-size.h+8,top-8))/s;
    else if(top<8)y-=(8-top)/s;
    if(right>size.w-8)x+=(Math.min(right-size.w+8,left-8))/s;
    else if(left<8)x-=(8-left)/s;
    return {...camera,x,y};
  }
  function applyCamera(){
    const {x,y,scale}=camera;
    world.style.transform=`translate(${-x*scale}px,${-y*scale}px) scale(${scale})`;
    layout.columnsShown.forEach((column,i)=>{
      const head=heads.children[i];
      head.style.left=(column.x-x)*scale+"px";
      head.style.width=column.w*scale+"px";
    });
  }
  // Cards that stay animate from where they were on screen; new cards fade in.
  function flip(before){
    let added=false;
    for(const [id,element] of cardEls){
      const old=before.cards.get(id),now=layout.cards.get(id);
      if(!old){added=true;element.animate([{opacity:0},{opacity:1}],{duration:200,easing:"ease-out"});continue;}
      const dx=old.x-before.camera.x-(now.x-camera.x),dy=old.y-before.camera.y-(now.y-camera.y);
      if(Math.abs(dx)>0.5||Math.abs(dy)>0.5)element.animate([{transform:`translate(${dx}px,${dy}px)`},{transform:"none"}],{duration:200,easing:"ease-out"});
    }
    if(added)edgesLayer.animate([{opacity:0},{opacity:0,offset:0.5},{opacity:1}],{duration:260});
  }
  function paintHot(){
    const hot=cardEls.has(hovered)?hovered:host.selected(),on=cardEls.has(hot);
    world.classList.toggle("hot",on);
    for(const path of edgesLayer.children)path.classList.toggle("hot",on&&(path.dataset.from===hot||path.dataset.to===hot));
    const linked=new Set(on?hood.skips.get(hot)??[]:[]);
    for(const [id,element] of cardEls)element.classList.toggle("linked",linked.has(id));
  }
  function paintEmpty(scope){
    const records=[...index.records.values()];
    const start=records.find(item=>item.type==="Requirement"&&mapVisibility(index,item,filter,scope)!=="hidden")??records.find(item=>mapLanes[item.type]);
    empty.innerHTML=start
      ?`<p>Pick a record to see what it traces up to and down to.</p><p><button type="button" data-start="${escapeHtml(start.id)}">Start at ${escapeHtml(host.caption(start))}</button></p><p class="meta">Or type in Find on map and press Enter.</p>`
      :`<p>No needs, sources, requirements, tests or change requests to map.</p>`;
  }
  function paintChrome(){
    trailBar.innerHTML=trail.map((id,i)=>(i?`<span aria-hidden="true">›</span>`:"")
      +`<button type="button" data-crumb="${escapeHtml(id)}"${id===intent.focus?` aria-current="location"`:""} title="${escapeHtml(host.caption(record(id)))}">${escapeHtml(id)}</button>`).join("");
    let text="";
    if(hood){
      const sum=(side,size)=>hood.columns.filter(column=>Math.sign(column.column)===side).reduce((total,column)=>total+size(column),0);
      const linked=side=>sum(side,column=>column.entries.length+column.hidden),shown=side=>sum(side,column=>column.entries.length);
      const hidden=linked(-1)+linked(1)-shown(-1)-shown(1);
      text=`${linked(-1)} upstream and ${linked(1)} downstream of ${hood.focus}${hidden?`, ${shown(-1)+shown(1)} shown`:""}.`;
    }
    if(status.textContent!==text)status.textContent=text;
    for(const [side,button] of Object.entries(ends)){
      const cut=layout?side==="up"?layout.moreLeft:layout.moreRight:0,more=hood?.more[side]&&!cut;
      button.hidden=!cut&&!more;
      if(button.hidden)continue;
      const arrow=side==="up"?"◂":"▸",words=cut?`${cut} more ${cut===1?"level":"levels"}`:intent.depth<3?"Next level":`Further ${side}stream`;
      button.textContent=side==="up"?`${arrow} ${words}`:`${words} ${arrow}`;
      button.dataset.action=cut||intent.depth===3?"walk":"deeper";
      button.title=button.dataset.action==="walk"?`Focus the outermost ${side}stream record shown`:"Show one more level of links";
    }
  }

  function select(id){
    roving=id;
    if(id!==host.selected()){host.select(id);host.save();}
    paint({animate:true,reveal:id});
    cardEls.get(id)?.focus({preventScroll:true});
  }
  function setFocus(id){
    closeMenu();
    intent={focus:id,depth:intent.depth,pages:new Map()};
    if(id){trail=mapTrail(trail,id);roving=id;host.select(id);}
    paint({centre:true,animate:true});
    cardEls.get(id)?.focus({preventScroll:true});
  }
  const focusOn=id=>{if(id&&id!==intent.focus&&onMap(id))host.step(()=>setFocus(id),id);};
  function change(next){
    intent={...intent,...next};
    syncControls();
    host.save();
    paint({animate:true});
  }
  function walk(side){
    const columns=layout.columnsShown.filter(column=>Math.sign(column.column)===(side==="up"?-1:1)).map(column=>column.column);
    const outer=side==="up"?Math.min(...columns):Math.max(...columns);
    const ids=[...layout.cards.values()].filter(box=>box.column===outer).sort((a,b)=>a.y-b.y).map(box=>box.id);
    focusOn(ids.includes(host.selected())?host.selected():ids[0]);
  }
  function move(id,direction){
    const box=layout.cards.get(id),centre=item=>item.y+item.h/2;
    const boxes=[...layout.cards.values()];
    let next=null;
    if(direction==="up"||direction==="down"){
      const column=boxes.filter(item=>item.column===box.column).sort((a,b)=>a.y-b.y),at=column.indexOf(box);
      next=column[at+(direction==="up"?-1:1)];
    }else{
      const column=box.column+(direction==="left"?-1:1);
      next=boxes.filter(item=>item.column===column).sort((a,b)=>Math.abs(centre(a)-centre(box))-Math.abs(centre(b)-centre(box)))[0];
    }
    if(next)select(next.id);
  }
  function zoomTo(scale,at={x:size.w/2,y:size.h/2}){
    if(!layout)return;
    const next=Math.min(zoom.max,Math.max(zoom.min,scale));
    camera=clampCamera({scale:next,x:camera.x+at.x/camera.scale-at.x/next,y:camera.y+at.y/camera.scale-at.y/next},layout.bounds,size);
    applyCamera();
  }
  function fit(){
    if(!layout)return;
    const {x0,x1,y0,y1}=layout.bounds,margin=2*mapMetrics.margin;
    camera={...camera,scale:Math.min(1,Math.max(zoom.min,Math.min(size.w/(x1-x0+margin),size.h/(y1-y0+margin))))};
    paint({centre:true});
  }
  function pan(dx,dy){
    if(!layout)return;
    camera=clampCamera({...camera,x:camera.x+dx/camera.scale,y:camera.y+dy/camera.scale},layout.bounds,size);
    applyCamera();
  }

  function openMenu(id){
    if(!onMap(id))return;
    if(id!==host.selected())select(id);
    const actions=mapActions(record(id),host.writable());
    menuFor={id,actions};
    menu.innerHTML=actions.map((action,i)=>`<button type="button" role="menuitem" data-action="${i}">${escapeHtml(action.label)}</button>`).join("");
    menu.hidden=false;
    const card=cardEls.get(id).getBoundingClientRect(),frame=viewport.getBoundingClientRect();
    menu.style.left=Math.max(4,Math.min(size.w-menu.offsetWidth-4,card.right-frame.left-menu.offsetWidth))+"px";
    menu.style.top=Math.max(4,Math.min(size.h-menu.offsetHeight-4,card.top-frame.top+24))+"px";
    menu.querySelector("button")?.focus();
  }
  function closeMenu(restoreFocus=false){
    if(menu.hidden)return;
    const id=menuFor?.id;
    menu.hidden=true;
    menuFor=null;
    if(restoreFocus)cardEls.get(id)?.focus({preventScroll:true});
  }
  function run(action,id){
    closeMenu();
    if(action.id==="focus")focusOn(id);
    else if(action.id==="links")host.openLinks(id);
    else if(action.id==="grid")host.showInGrid(id);
    else if(action.id==="link")host.editLink(action.field,id);
    else if(action.id==="child")host.addChild(id);
  }

  function buildControls(){
    const lanes=[...new Set([...index.records.values()].map(item=>mapLanes[item.type]).filter(Boolean))].sort((a,b)=>mapLaneRank[a]-mapLaneRank[b]);
    controls.category.innerHTML=`<option value="">All categories</option>`
      +mapCategories(index).map(category=>`<option value="${escapeHtml(category)}">${escapeHtml(category)}</option>`).join("");
    controls.category.hidden=controls.category.options.length<2;
    controls.layers.innerHTML=`<div class="menu-label">Records</div>`
      +lanes.map(lane=>`<label><input type="checkbox" data-lane="${lane}"> ${escapeHtml(mapLaneLabels[lane])}</label>`).join("")
      +`<div class="menu-label">Links</div>`
      +Object.keys(mapFields).map(field=>`<label><input type="checkbox" data-field="${escapeHtml(field)}"> ${escapeHtml(field)}</label>`).join("");
    controls.highlight.innerHTML=`<div class="menu-label">Status</div>`
      +Object.entries(mapToneLabels).map(([tone,text])=>`<label><input type="checkbox" data-tone="${tone}"> ${escapeHtml(text)}</label>`).join("")
      +`<label><input type="checkbox" data-findings> Has findings</label>`;
  }
  function syncControls(){
    controls.depth.value=String(intent.depth);
    controls.category.value=filter.category;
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
  controls.depth.addEventListener("change",()=>{
    const depth=Number(controls.depth.value);
    if(index)change({depth,pages:new Map([...intent.pages].filter(([column])=>Math.abs(column)<=depth))});
  });
  controls.category.addEventListener("change",()=>setFilter({category:controls.category.value}));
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
    if(event.key!=="Enter"||!index)return;
    event.preventDefault();
    const query=controls.query.value.trim().toLocaleLowerCase(),scope=host.scope();
    const matches=item=>mapLanes[item.type]&&mapVisibility(index,item,{...mapNoFilter,query},scope)==="match";
    const screen=layout?[...layout.cards.values()].sort((a,b)=>a.column-b.column||a.y-b.y).map(box=>record(box.id)):[];
    const found=query&&(screen.find(item=>item.id!==intent.focus&&matches(item))??[...index.records.values()].find(matches));
    if(found)focusOn(found.id);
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

  trailBar.addEventListener("click",event=>focusOn(event.target.closest("[data-crumb]")?.dataset.crumb));
  for(const [side,button] of Object.entries(ends)){
    button.addEventListener("click",()=>{if(button.dataset.action==="deeper")change({depth:intent.depth+1});else walk(side);});
  }
  viewport.addEventListener("click",event=>{
    if(dragged){dragged=false;return;}
    if(event.target.closest(".map-menu"))return;
    const button=event.target.closest("button");
    if(button){
      const {actionsFor,linksFor,system,page,start}=button.dataset;
      if(actionsFor)openMenu(actionsFor);
      else if(linksFor)host.openLinks(linksFor);
      else if(system)host.scopeTo(system);
      else if(page)change({pages:new Map(intent.pages).set(Number(page),(intent.pages.get(Number(page))??1)+1)});
      else if(start)focusOn(start);
      return;
    }
    const card=event.target.closest("[data-node]");
    if(card)select(card.dataset.node);
  });
  viewport.addEventListener("dblclick",event=>{
    const id=event.target.closest("[data-node]")?.dataset.node;
    if(id&&!event.target.closest("button"))focusOn(id);
  });
  viewport.addEventListener("contextmenu",event=>{
    const id=event.target.closest("[data-node]")?.dataset.node;
    if(!id)return;
    event.preventDefault();
    openMenu(id);
  });
  viewport.addEventListener("wheel",event=>{
    if(!layout)return;
    event.preventDefault();
    const unit=event.deltaMode===1?16:event.deltaMode===2?size.h:1,frame=viewport.getBoundingClientRect();
    if(event.ctrlKey||event.metaKey)return zoomTo(camera.scale*Math.exp(-event.deltaY*unit*0.002),{x:event.clientX-frame.left,y:event.clientY-frame.top});
    const sideways=event.shiftKey&&!event.deltaX;
    pan((sideways?event.deltaY:event.deltaX)*unit,(sideways?0:event.deltaY)*unit);
  },{passive:false});
  viewport.addEventListener("pointerdown",event=>{
    if(!layout||event.button!==0||event.target.closest("button,.map-menu"))return;
    drag={id:event.pointerId,x:event.clientX,y:event.clientY,from:camera,moved:false};
  });
  viewport.addEventListener("pointermove",event=>{
    if(drag?.id!==event.pointerId)return;
    const dx=event.clientX-drag.x,dy=event.clientY-drag.y;
    if(!drag.moved&&Math.hypot(dx,dy)<4)return;
    if(!drag.moved){drag.moved=true;viewport.setPointerCapture(event.pointerId);viewport.classList.add("panning");}
    camera=clampCamera({...drag.from,x:drag.from.x-dx/camera.scale,y:drag.from.y-dy/camera.scale},layout.bounds,size);
    applyCamera();
  });
  const release=event=>{
    if(drag?.id!==event.pointerId)return;
    dragged=drag.moved;
    drag=null;
    viewport.classList.remove("panning");
  };
  viewport.addEventListener("pointerup",release);
  viewport.addEventListener("pointercancel",release);
  cardsLayer.addEventListener("mouseover",event=>{
    const id=event.target.closest("[data-node]")?.dataset.node??null;
    if(id!==hovered){hovered=id;paintHot();}
  });
  cardsLayer.addEventListener("mouseleave",()=>{hovered=null;paintHot();});
  menu.addEventListener("click",event=>{
    const button=event.target.closest("[data-action]");
    if(button&&menuFor)run(menuFor.actions[Number(button.dataset.action)],menuFor.id);
  });
  menu.addEventListener("keydown",event=>{
    const items=[...menu.querySelectorAll("button")],at=items.indexOf(document.activeElement);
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
    if(event.defaultPrevented||event.isComposing||!index||event.target.closest("input,select,textarea,button,.map-menu"))return;
    const id=event.target.closest("[data-node]")?.dataset.node,plain=!event.ctrlKey&&!event.metaKey&&!event.altKey;
    const direction={ArrowLeft:"left",ArrowRight:"right",ArrowUp:"up",ArrowDown:"down"}[event.key];
    if(direction&&id&&plain&&!event.shiftKey)move(id,direction);
    else if(event.key==="Enter"&&id)focusOn(id);
    else if(event.key===" "&&id)select(id);
    else if((event.key==="ContextMenu"||event.shiftKey&&event.key==="F10")&&id)openMenu(id);
    else if((event.key==="+"||event.key==="=")&&plain)zoomTo(camera.scale*1.25);
    else if(event.key==="-"&&plain)zoomTo(camera.scale*0.8);
    else if(event.key==="0"&&plain)fit();
    else if(event.key==="Escape"&&hood&&host.selected()!==hood.focus)select(hood.focus);
    else if(event.key==="/"&&plain){controls.query.focus();controls.query.select();}
    else return;
    event.preventDefault();
    event.stopPropagation();
  });
  new ResizeObserver(()=>{
    const next={w:viewport.clientWidth,h:viewport.clientHeight};
    if(next.w===size.w&&next.h===size.h)return;
    size=next;
    paint();
  }).observe(viewport);

  return {
    show(){
      if(!shown){shown=true;size={w:viewport.clientWidth,h:viewport.clientHeight};}
      sync();
    },
    hide(){
      shown=false;
      closeMenu();
    },
    focus(id){
      if(!onMap(id))return;
      if(id!==intent.focus)return setFocus(id);
      roving=id;
      host.select(id);
      paint({reveal:id});
    },
    focusNode:()=>cardEls.get(roving)?.focus({preventScroll:true}),
    apply(snapshot){restore=snapshot??null;},
    place:()=>mapSnapshot(intent,filter,trail),
    summary:()=>`${[...host.index().records.values()].filter(item=>mapLanes[item.type]).length} records on the trace map`,
    filters(){
      const result=[],clear=next=>()=>{filter={...filter,...next};host.save();};
      if(filter.category)result.push([`Trace map category: ${filter.category}`,clear({category:""})]);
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
    <label>Depth <select id="trace-map-depth"><option value="1">1 level</option><option value="2">2 levels</option><option value="3">3 levels</option></select></label>
    <select id="trace-map-category" aria-label="Trace map category"></select>
    <details class="trace-map-menu"><summary>Layers</summary><div class="popover" id="trace-map-layers"></div></details>
    <details class="trace-map-menu"><summary>Highlight</summary><div class="popover" id="trace-map-highlight"></div></details>
    <input type="search" id="trace-map-query" placeholder="Find on map" aria-label="Find on the trace map">
  </span>"""

GRAPH_HELP = """<section><h3>Trace map</h3><table class="shortcut-table"><tbody><tr><th><kbd>Arrow keys</kbd></th><td>Select the next record in the column, or the nearest one in the next column</td></tr><tr><th><kbd>Enter</kbd> or double-click</th><td>Focus the map on the selected record</td></tr><tr><th><kbd>Space</kbd> or click</th><td>Select a record and show its full text</td></tr><tr><th><kbd>Escape</kbd></th><td>Close the action menu, then select the focus again</td></tr><tr><th><kbd>Shift</kbd>+<kbd>F10</kbd> or the <kbd>Menu</kbd> key</th><td>Open the selected record's actions</td></tr><tr><th><kbd>+</kbd> or <kbd>=</kbd> / <kbd>-</kbd> / <kbd>0</kbd></th><td>Zoom in, zoom out, fit the map</td></tr><tr><th><kbd>/</kbd></th><td>Find on map. Enter focuses the first match.</td></tr></tbody></table></section>"""

GRAPH_HTML = """
<section id="trace-map" aria-label="Trace map" hidden>
  <div class="map-bar"><nav class="map-trail" aria-label="Focus history"></nav><p class="map-status meta" role="status"></p></div>
  <div class="map-heads"><div class="map-head-labels" aria-hidden="true"></div><button type="button" class="map-end up" hidden></button><button type="button" class="map-end down" hidden></button></div>
  <div class="map-viewport" tabindex="-1">
    <div class="map-world"><svg class="map-edges" aria-hidden="true"></svg><div class="map-labels"></div><div class="map-cards" role="group" aria-label="Trace map records"></div></div>
    <div class="map-empty" hidden></div>
    <div class="map-menu" role="menu" aria-label="Record actions" hidden></div>
  </div>
</section>
"""

GRAPH_CSS = """
:root {--map-passed:#1a7f37;--map-failed:#cf222e;--map-blocked:#9a6700;--map-open:#8c959f}
@media(prefers-color-scheme:dark) {:root {--map-passed:#3fb950;--map-failed:#f85149;--map-blocked:#d29922;--map-open:#6e7681}}
#trace-map {display:flex;flex-direction:column;flex:1 1 auto;min-height:min(320px,60vh)}
#trace-map[hidden],#trace-map-filters[hidden],#trace-map-category[hidden] {display:none}
#trace-map-filters {display:flex;flex-wrap:wrap;align-items:center;gap:6px}
#trace-map-category {max-width:12rem}
#trace-map-query {width:10rem}
.trace-map-menu {position:relative}
.trace-map-menu>summary {cursor:pointer;padding:2px 7px;border:1px solid var(--line);border-radius:4px;background:var(--panel)}
.trace-map-menu>.popover {left:auto;right:0;padding:6px 4px}
.trace-map-menu .menu-label {padding:3px 6px;color:var(--muted);font-size:.85em}
.map-bar {display:flex;align-items:center;gap:10px;min-height:24px;padding:1px 12px;background:var(--panel);border-bottom:1px solid var(--line)}
.map-trail {display:flex;flex-wrap:wrap;align-items:center;gap:2px;min-width:0;font-size:12px}
.map-trail button {padding:0 4px;border:0;background:none;color:var(--accent)}
.map-trail button[aria-current] {color:var(--text);font-weight:700}
.map-trail span {color:var(--muted)}
.map-status {margin:0 0 0 auto;font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.map-heads {position:relative;flex:none;height:22px;overflow:hidden;background:var(--panel);border-bottom:1px solid var(--line);font-size:11px;font-weight:600;color:var(--muted)}
.map-heads[hidden] {display:none}
.map-head-labels>div {position:absolute;top:0;line-height:22px;padding:0 2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;text-transform:uppercase;letter-spacing:.04em}
.map-viewport {position:relative;flex:1;min-height:0;overflow:hidden;background:var(--bg);touch-action:none;overscroll-behavior:contain;cursor:grab;outline:none}
.map-viewport.panning {cursor:grabbing}
.map-world {position:absolute;left:0;top:0;transform-origin:0 0}
.map-world[hidden] {display:none}
.map-edges {position:absolute;left:0;top:0;width:1px;height:1px;overflow:visible;pointer-events:none}
.map-edge {fill:none;stroke:var(--muted);stroke-width:1.3px;opacity:.65}
.map-edge[data-field="Verified by"],.map-edge[data-field="Test plan"] {stroke-dasharray:5 3}
.map-edge[data-field="Affects"] {stroke:var(--map-blocked)}
.map-world.hot .map-edge {opacity:.25}
.map-world.hot .map-edge.hot {stroke:var(--accent);stroke-width:2px;opacity:1}
.map-lane {position:absolute;height:22px;line-height:22px;font-size:11px;font-weight:600;color:var(--muted);white-space:nowrap;overflow:hidden}
.map-lane span {font-weight:400}
.map-stub {position:absolute;height:30px;display:flex;align-items:center;gap:8px;font-size:12px;color:var(--muted)}
.map-stub button {padding:2px 8px;font-size:12px}
.map-card {position:absolute;box-sizing:border-box;padding:5px 8px 6px 9px;border:1px solid var(--line);border-left:4px solid var(--line);border-radius:6px;background:var(--panel);font-size:12px;line-height:1.35;cursor:pointer;user-select:none;outline:none}
.map-card.tone-passed {border-left-color:var(--map-passed)}
.map-card.tone-failed {border-left-color:var(--map-failed)}
.map-card.tone-blocked {border-left-color:var(--map-blocked)}
.map-card.tone-open {border-left-color:var(--map-open)}
.map-card:hover {border-top-color:var(--accent);border-right-color:var(--accent);border-bottom-color:var(--accent)}
.map-card.selected {background:var(--selected);border-top-color:var(--accent);border-right-color:var(--accent);border-bottom-color:var(--accent)}
.map-card.focus {box-shadow:0 0 0 2px var(--accent)}
.map-card:focus-visible {box-shadow:0 0 0 3px color-mix(in srgb,var(--accent),transparent 40%)}
.map-card.linked {box-shadow:0 0 0 2px var(--map-blocked)}
.map-card.dim {opacity:.35}
.map-card.hit {outline:2px dashed var(--accent);outline-offset:1px}
.map-card-head {display:flex;align-items:baseline;gap:6px;min-width:0}
.map-id {font-weight:700;white-space:nowrap}
.map-state {color:var(--muted);font-size:11px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.map-flag {color:var(--trace-finding);font-weight:700;white-space:nowrap}
.map-card-actions {margin-left:auto;padding:0 6px;line-height:15px}
.map-name {font-weight:600}
.map-text {display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden;overflow-wrap:anywhere}
.map-card.open .map-text {display:block;white-space:pre-line}
.map-more-text {margin-top:3px;padding:1px 6px;font-size:11px}
.map-systems {display:flex;flex-wrap:wrap;gap:4px;margin-top:4px}
.map-systems button {padding:0 7px;font-size:11px;border-radius:10px}
.map-skips {margin-top:2px;color:var(--muted);font-size:11px}
.map-end {position:absolute;top:1px;z-index:1;height:20px;padding:0 8px;font-size:11px;line-height:18px;background:var(--panel);color:var(--accent)}
.map-end.up {left:4px}
.map-end.down {right:4px}
.map-end[hidden] {display:none}
.map-empty {position:absolute;inset:0;display:grid;place-content:center;padding:16px;text-align:center}
.map-empty[hidden] {display:none}
.map-empty p {margin:4px 0}
.map-menu {position:absolute;z-index:6;display:grid;min-width:13rem;padding:4px;background:var(--panel);border:1px solid var(--line);border-radius:6px;box-shadow:var(--shadow)}
.map-menu[hidden] {display:none}
.map-menu button {width:100%;height:auto;padding:5px 9px;border:0;border-radius:4px;background:none;font-weight:400;text-align:start}
.map-menu button:hover,.map-menu button:focus-visible {background:var(--selected)}
@media print {#trace-map {display:none}}
"""
