"""Offline traceability model and report controls for opted-in CSVs."""

from .checks import CHECKS_JS
from .glossary import GLOSSARY_COLUMNS, GLOSSARY_MODEL_JS, GLOSSARY_UI_JS
from .trace_graph import (
    GRAPH_CONTROLS,
    GRAPH_CSS,
    GRAPH_HELP,
    GRAPH_HTML,
    GRAPH_MODEL_JS,
    GRAPH_UI_JS,
)
from .values import VALUE_COLUMNS, VALUE_MODEL_JS

# What a test records beyond its links and constrained columns. Other records may use these names too.
TEST_COLUMNS = (
    "Pass Criteria",
    "Configuration Tested",
    "Result Date",
    "Evidence",
    "Responsible",
)

TRACE_COLUMNS = (
    "Type",
    "Name",
    "Requirement",
    "Part of",
    "Allocated to",
    "Derived from",
    "Source refs",
    "Verified by",
    "Test plan",
    "Affects",
    "Change status",
    "Reference",
    "Origin",
    "Rationale",
    *TEST_COLUMNS,
    *GLOSSARY_COLUMNS,
    *VALUE_COLUMNS,
)

TRACE_MODEL_JS = (
    GLOSSARY_MODEL_JS
    + VALUE_MODEL_JS
    + CHECKS_JS
    + r"""
const traceFields={
  "Part of": {from:["System"],to:["System"],single:true},
  "Allocated to": {from:["Requirement"],to:["System"]},
  "Derived from": {from:["Requirement"],to:["Requirement"]},
  "Source refs": {from:["Requirement","Need","Term"],to:["Need","Source"]},
  "Verified by": {from:["Requirement"],to:["Test"]},
  "Test plan": {from:["Test"],to:["Test plan"],single:true},
  "Affects": {from:["Change request"],to:["Requirement","System","Need","Source","Term","Value","Field","Test","Test plan","Verification activity"]}
};
const recordTypes=["System","Requirement","Need","Source","Term","Value","Field","Test","Test plan","Verification activity","Change request"];
const traceLinkLabels={
  "Part of":["Parent system","Move to…"],
  "Allocated to":["Allocated to","Allocate to…"],
  "Derived from":["Parent requirements","Link parent requirement…"],
  "Source refs":["Needs and sources","Link need or source…"],
  "Verified by":["Verified by","Link test…"],
  "Test plan":["Test plan","Set test plan…"],
  "Affects":["Affects","Link affected record…"],
};
function traceType(row){
  const value=String(row.Type??"").trim();
  return value||"Requirement";
}
function traceIds(value){
  return String(value??"").split(";").map(id=>id.trim()).filter(Boolean);
}
function traceTargetTypes(field,type){
  return field==="Source refs"&&type!=="Requirement"?["Source"]:traceFields[field].to;
}
function definedValues(rule,cell){
  const text=String(cell??"").trim();
  return [...new Set((rule.multiple?traceIds(text):text?[text]:[])
    .map(part=>rule.source?(rule.ids.get(part)??rule.names.get(part)?.[0])?.id??part
      :rule.values.has(part)?part:rule.aliases.get(part)?.row.Name.trim()??part))];
}
const verificationStates={
  Compliance: {appliesTo:"Requirement",plural:"requirements",states:["Not verified","Compliant","Partially compliant","Non-compliant","Waived"]},
  Result: {appliesTo:"Test",plural:"tests",states:["Not run","Passed","Failed","Blocked"]},
  "Change status": {appliesTo:"Change request",plural:"change requests",states:["Proposed","Approved","Rejected","Implemented"]}
};
const approvedChangeStates=["Approved","Implemented"];
function verificationState(values,column,cell){
  const rule=values.get(column),text=String(cell??"").trim();
  return rule?definedValues(rule,text)[0]??"":text;
}
// Choosing a value sets it on every row, or takes it off when the column holds several and every row has it.
function valueChoiceChanges(rule,rows,field,name,isWord){
  const all=rows.every(row=>definedValues(rule,row[field]).includes(name));
  if(!rule.multiple&&all)return [];
  return rows.flatMap(row=>{
    const current=definedValues(rule,row[field]),rest=current.filter(value=>value!==name&&!isWord(value));
    if(rule.multiple&&!all&&current.includes(name))return [];
    const value=!rule.multiple?name:all?rest.join("; "):(isWord(name)?[name]:[...rest,name]).join("; ");
    return value===String(row[field]??"")?[]:[{row,value}];
  });
}
// The columns of a new test that its requirements and the checks on tests go by.
function newTestColumns(values){
  return [...values].filter(([name,rule])=>name==="Verification Method"||name==="Verification Level"||rule.source===activityType)
    .map(([name,rule])=>({name,multiple:rule.multiple,
      options:rule.source?rule.records.map(record=>({value:record.id,label:record.row.Name?.trim()||record.id})):[...rule.values.keys()].map(value=>({value,label:value}))}));
}
// What every requirement agrees on is a fair first guess for the test that verifies them.
function sharedValue(rule,rows,field,isWord){
  const found=new Set(rows.flatMap(row=>definedValues(rule,row[field]).filter(name=>!isWord(name))));
  return found.size===1?[...found][0]:"";
}
function testIdPrefix(records){
  const counts=new Map();
  for(const {id,type} of records){
    const prefix=type==="Test"?id.match(/^(.*?)[0-9]+$/)?.[1]:undefined;
    if(prefix!==undefined)counts.set(prefix,(counts.get(prefix)??0)+1);
  }
  return [...counts].sort((a,b)=>b[1]-a[1])[0]?.[0]??"TEST-";
}
// A chosen target replaces N/A, and N/A words that are not records are not links.
function chosenLinks(ids,records,isWord){
  const links=ids.filter(id=>records.has(id)||!isWord(id));
  return links.length?links:ids;
}
function verificationMethodMarks(rule,cell){
  const present=new Set(definedValues(rule,cell));
  return [...rule.values.keys()].map(name=>({name,letter:name.trim().charAt(0).toUpperCase(),filled:present.has(name)}));
}
function buildVerificationMatrix(records,values,idColumn){
  const names=column=>[...(values.get(column)?.values.keys()??[])];
  const methods=names("Verification Method"),levels=names("Verification Level");
  const split=(record,column,known)=>{
    const rule=values.get(column),cell=record.row[column];
    const parts=rule?definedValues(rule,cell):traceIds(cell);
    return [parts.filter(part=>known.includes(part)),parts.filter(part=>!known.includes(part))];
  };
  const totals={methods:Object.fromEntries(methods.map(name=>[name,0])),levels:Object.fromEntries(levels.map(name=>[name,0])),compliance:{}};
  const rows=[...records].map(record=>{
    const [rowMethods,extraMethods]=split(record,"Verification Method",methods);
    const [rowLevels,extraLevels]=split(record,"Verification Level",levels);
    const compliance=verificationState(values,"Compliance",record.row.Compliance);
    const tests=(record.outgoing.get("Verified by")??[]).filter(test=>test.type==="Test")
      .map(test=>({id:test.id,name:test.row.Name?.trim()||test.id,result:verificationState(values,"Result",test.row.Result)}));
    for(const name of rowMethods)totals.methods[name]++;
    for(const name of rowLevels)totals.levels[name]++;
    const key=compliance||"No compliance";
    totals.compliance[key]=(totals.compliance[key]??0)+1;
    return {id:record.id??record.row[idColumn],requirement:record.row.Name?.trim()||record.row.Requirement?.trim()||"",
      methods:rowMethods,levels:rowLevels,tests,compliance,extraMethods,extraLevels};
  });
  return {methods,levels,rows,totals};
}
function verificationMatrixMarks(row,kind,names){
  const extra=kind==="methods"?row.extraMethods:row.extraLevels;
  return names.map((name,i)=>[row[kind].includes(name)?"X":"",i===names.length-1?extra.join("; "):""]);
}
function verificationMatrixLabels(names){
  const upper=names.map(name=>name.trim().toUpperCase());
  return upper.map(name=>{
    for(let length=1;length<name.length;length++){
      const label=name.slice(0,length);
      if(!label.endsWith(" ")&&upper.every(other=>other===name||!other.startsWith(label)))return label;
    }
    return name;
  });
}
function verificationMatrixTest(test){return `${test.id} (${test.result||"No result"})`;}
function verificationMatrixCsvRows(matrix){
  const marks=(row,kind,names)=>verificationMatrixMarks(row,kind,names).map(parts=>parts.filter(Boolean).join("; "));
  return [["ID","Requirement",...matrix.methods,...matrix.levels,"Tests","Compliance"],
    ...matrix.rows.map(row=>[row.id,row.requirement,...marks(row,"methods",matrix.methods),...marks(row,"levels",matrix.levels),
      row.tests.map(verificationMatrixTest).join("; "),row.compliance])];
}
function verificationCounts(records,values,checks,hasCompliance){
  const count=test=>records.filter(test).length;
  const compliance=record=>verificationState(values,"Compliance",record.row.Compliance);
  const open=record=>!checks.isAdvisory(record.row);
  const missing=column=>record=>open(record)&&checks.unanswered(record.row,column);
  const methods=values.get("Verification Method"),advisory=records.length-count(open);
  const named=record=>methods?definedValues(methods,record.row["Verification Method"]):[];
  return [
    ["Method",[...(methods?.values.keys()??[])].map(name=>[name,count(record=>named(record).includes(name))])
      .concat([["No method",count(missing("Verification Method"))]])],
    ["Compliance",(hasCompliance?verificationStates.Compliance.states:[])
      .map(name=>[name,count(record=>compliance(record)===name)]).concat([["No compliance",count(missing("Compliance"))]])],
    ["Tests",[["No linked tests",count(record=>open(record)&&!(record.outgoing.get("Verified by")??[]).length)]]],
    ["Advice",advisory?[["Advisory",advisory]]:[]]
  ].filter(([,items])=>items.length);
}
function checkVerification(records,values,checks,issue){
  const state=(record,column)=>verificationState(values,column,record.row[column]);
  const sentence=parts=>parts.length>1?`${parts.slice(0,-1).join(", ")} and ${parts.at(-1)}`:parts[0];
  for(const record of records.values()){
    for(const [column,{appliesTo,plural}] of Object.entries(verificationStates)){
      if(record.type!==appliesTo&&String(record.row[column]??"").trim())issue(record.id,column,`${column} applies to ${plural}.`);
    }
    if(record.type!=="Requirement"||checks.isAdvisory(record.row)||state(record,"Compliance")!=="Compliant")continue;
    const unmet=(record.outgoing.get("Verified by")??[]).map(test=>[test.id,state(test,"Result")]).filter(([,result])=>result!=="Passed");
    if(unmet.length){
      issue(record.id,"Compliance",`Compliant, but ${sentence(unmet.map(([id,result])=>result?`${id} is “${result}”`:`${id} has no result`))}.`);
    }
  }
}
function checkTestCoverage(records,values,checks,issue){
  const answers=(rule,row,field)=>definedValues(rule,row[field]).filter(name=>!checks.isWord(name));
  const quote=names=>names.map(name=>`“${name}”`).join(", ");
  const methods=values.get("Verification Method");
  const tracksTests=[...records.values()].some(record=>String(record.row["Verified by"]??"").trim());
  for(const record of records.values()){
    if(checks.isAdvisory(record.row))continue;
    const tests=record.outgoing.get("Verified by")??[];
    if(!tests.length&&tracksTests&&record.type==="Requirement"&&!String(record.row["Verified by"]??"").trim()&&methods&&definedValues(methods,record.row["Verification Method"]).includes("Test")
      &&verificationState(values,"Compliance",record.row.Compliance)!=="Waived"){
      issue(record.id,"Verified by","Verification Method includes “Test”, but Verified by lists no test.");
    }
    for(const [field,rule] of tests.length?values:[]){
      const planned=answers(rule,record.row,field);
      const covered=new Set(tests.flatMap(test=>answers(rule,test.row,field)));
      const missing=planned.filter(name=>!covered.has(name));
      if(covered.size&&missing.length){
        issue(record.id,field,`No test in Verified by covers ${quote(missing)}. Its tests have ${quote([...covered])}.`);
      }
    }
  }
}
// Link columns and columns with defined values report N/A where they read it.
function checkNotApplicable(records,values,headers,checks,issue){
  const columns=headers.filter(name=>!traceFields[name]&&!values.has(name));
  for(const {id,row} of records.values())for(const column of columns){
    if(checks.saysNotApplicable(row,column)&&!checks.accepts(row,column,row[column])){
      issue(id,column,checks.unansweredMessage(String(row[column]).trim()));
    }
  }
}
const activityType="Verification activity";
function testActivities(values,test){
  const names=[];
  for(const [field,rule] of values){
    if(rule.source!==activityType)continue;
    for(const id of definedValues(rule,test.row[field])){
      const found=rule.ids.get(id);
      if(found)names.push(found.row.Name?.trim()||found.id);
    }
  }
  return [...new Set(names)];
}
function checkTestActivities(records,values,issue){
  const columns=[...values].filter(([,rule])=>rule.source===activityType);
  if(!columns.length||![...records.values()].some(record=>record.type===activityType))return;
  const levels=values.get("Verification Level"),quote=names=>names.map(name=>`“${name}”`).join(", ");
  const levelsOf=cell=>levels?definedValues(levels,cell).filter(name=>levels.values.has(name)):[];
  for(const record of records.values()){
    if(record.type!=="Test")continue;
    const own=levelsOf(record.row["Verification Level"]),reported=new Set();
    for(const [field,rule] of columns){
      const ids=definedValues(rule,record.row[field]);
      if(!ids.length)issue(record.id,field,"Choose the verification activity this test belongs to.");
      for(const id of own.length?ids:[]){
        const theirs=rule.ids.has(id)?levelsOf(rule.ids.get(id).row["Verification Level"]):[];
        const message=`${record.id} is at ${quote(own)}, but its activity ${id} is at ${quote(theirs)}.`;
        if(theirs.length&&!theirs.some(level=>own.includes(level))&&!reported.has(message)){
          reported.add(message);
          issue(record.id,"Verification Level",message);
        }
      }
    }
  }
}
function checkChanges(rows,identify,records,values,headers,schema,issue){
  const {baselines,records:controlled}=schema.controls,idColumn=schema.idColumn??"ID";
  const authorised=new Set();
  for(const record of records.values()){
    if(record.type==="Change request"&&approvedChangeStates.includes(verificationState(values,"Change status",record.row["Change status"]))){
      for(const target of traceIds(record.row.Affects))authorised.add(target);
    }
  }
  const scopes=baselines.map(baseline=>baselineScopeIds(rows,idColumn,baseline.system,baseline.includes));
  const text=value=>String(value??"");
  for(const row of rows){
    const id=identify(row);
    if(authorised.has(id))continue;
    if(Object.hasOwn(controlled,id)){
      const {baseline:name,row:old}=controlled[id],baseline=baselines.find(item=>item.name===name);
      const ignored=baseline.capturesStatus?[]:baseline.statusColumns;
      const changed=[...new Set([...headers,...Object.keys(old),...Object.keys(row)])]
        .filter(column=>!ignored.includes(column)&&text(old[column])!==text(row[column]));
      if(changed.length)issue(id,changed[0],`Changed since ${name} (${changed.join(", ")}) without an approved change request.`);
      continue;
    }
    let latest=null;
    baselines.forEach((baseline,position)=>{
      if(scopes[position].has(id)&&(!latest||baseline.created>latest.created))latest=baseline;
    });
    if(latest)issue(id,idColumn,`Added since ${latest.name} without an approved change request.`);
  }
  const present=new Set(rows.map(identify));
  for(const [id,{baseline}] of Object.entries(controlled)){
    if(!present.has(id)&&!authorised.has(id))issue(id,idColumn,`Removed since ${baseline} without an approved change request.`);
  }
}
function buildTraceIndex(rows,identify,schema={}){
  const headers=schema.headers??[...new Set(rows.flatMap(row=>Object.keys(row)))];
  const records=new Map(rows.map(row=>{
    const id=identify(row);
    return [id,{id,row,type:traceType(row),outgoing:new Map(),incoming:[],linkedFrom:new Map()}];
  }));
  const checks=buildChecks(schema.checks,rows,schema.idColumn);
  const issues=[];
  const issue=(id,field,message)=>issues.push({id,field,message});
  const systems=[];
  for(const record of records.values()){
    const {id,row,type}=record;
    if(id.includes(";"))issue(id,"ID","A traceable ID cannot contain a semicolon.");
    if(type==="System")systems.push(record);
    if(!recordTypes.includes(type))issue(id,"Type",`Unknown record type “${type}”.`);
    if(type==="Requirement"&&row.Origin?.trim()==="Self-derived"&&!row.Rationale?.trim()){
      issue(id,"Rationale","Explain why this self-derived requirement is needed.");
    }
    for(const [field,rule] of Object.entries(traceFields)){
      let ids=traceIds(row[field]);
      if(!ids.length)continue;
      if(!rule.from.includes(type)){
        issue(id,field,`${field} does not apply to ${type} records.`);
        continue;
      }
      const links=ids.filter(target=>records.has(target)||!checks.isWord(target));
      if(links.length<ids.length){
        const word=ids.find(target=>!links.includes(target));
        if(ids.length>1)issue(id,field,checks.mixedMessage(word));
        else if(!checks.accepts(row,field,word))issue(id,field,checks.unansweredMessage(word));
        ids=links;
      }
      if(rule.single&&ids.length>1)issue(id,field,"Select at most one target.");
      const seen=new Set(),targets=[];
      for(const targetId of ids){
        if(seen.has(targetId)){
          issue(id,field,`Duplicate reference to ${targetId}.`);
          continue;
        }
        seen.add(targetId);
        const target=records.get(targetId);
        if(targetId===id)issue(id,field,"A record cannot link to itself.");
        else if(!target){
          if(!(field==="Affects"&&schema.controls&&Object.hasOwn(schema.controls.records,targetId)))issue(id,field,`Target ${targetId} is missing.`);
        }
        else if(!traceTargetTypes(field,type).includes(target.type)){
          issue(id,field,`Target ${targetId} has type ${target.type}. Expected ${traceTargetTypes(field,type).join(" or ")}.`);
        }else{
          targets.push(target);
          if(!target.linkedFrom.has(field))target.linkedFrom.set(field,[]);
          target.linkedFrom.get(field).push(record);
          if(!rule.single||ids.length===1)target.incoming.push({field,record});
        }
      }
      record.outgoing.set(field,targets);
    }
  }
  const roots=systems.filter(({row})=>traceIds(row["Part of"]).every(id=>checks.isWord(id)&&!records.has(id)));
  if(roots.length!==1)issue(null,"Part of",`Expected one top-level system. Found ${roots.length}.`);

  for(const field of ["Part of","Derived from"]){
    const done=new Set(),active=new Set();
    for(const start of records.values()){
      if(done.has(start))continue;
      const stack=[{record:start,targets:(start.outgoing.get(field)??[]).values()}];
      active.add(start.id);
      while(stack.length){
        const frame=stack.at(-1),{value:target,done:exhausted}=frame.targets.next();
        if(exhausted){
          active.delete(frame.record.id);
          done.add(frame.record.id);
          stack.pop();
        }else if(active.has(target.id)){
          const cycle=stack.slice(stack.findIndex(item=>item.record===target)).map(item=>item.record.id);
          issue(frame.record.id,field,`Cycle: ${[...cycle,target.id].join(" → ")}.`);
        }else if(!done.has(target.id)){
          active.add(target.id);
          stack.push({record:target,targets:(target.outgoing.get(field)??[]).values()});
        }
      }
    }
  }
  const glossary=buildGlossary(records.values(),issue);
  const values=buildValueRules(records.values(),headers,schema.idColumn,checks,issue);
  checkNotApplicable(records,values,headers,checks,issue);
  checkTestCoverage(records,values,checks,issue);
  checkTestActivities(records,values,issue);
  checkVerification(records,values,checks,issue);
  if(schema.controls)checkChanges(rows,identify,records,values,headers,schema,issue);
  return {records,systems,roots,issues,glossary,values,checks};
}
// The columns buildTraceIndex reads, or null when it reads every column (change controls compare whole rows).
// N/A words are looked for in every column; renderChanges handles edits to and from them.
// Any other edit confined to other columns leaves the index's links, findings, glossary and value rules as they were.
function traceIndexColumns(values,idColumn,controlled,advisoryColumns=[]){
  if(controlled)return null;
  return new Set([idColumn,"Type","Name","Category","Origin","Rationale","Definition","Aliases","Auto Link","Field","Multiple","Values from",
    ...Object.keys(traceFields),...Object.keys(verificationStates),...values.keys(),...advisoryColumns]);
}
function groupFindingsByCell(issues){
  const cells=new Map();
  for(const finding of issues){
    if(!finding.id)continue;
    const columns=cells.get(finding.id)??new Map();
    columns.set(finding.field,[...(columns.get(finding.field)??[]),finding]);
    cells.set(finding.id,columns);
  }
  return cells;
}
// The records that already lead to record through field, record included: linking record to any of them closes a loop.
// Walks linkedFrom rather than incoming so a malformed single-parent field still counts.
function traceLoopTargets(record,field){
  const loops=new Set();
  if(field!=="Part of"&&field!=="Derived from")return loops;
  const pending=[record];
  while(pending.length){
    const next=pending.pop();
    if(loops.has(next))continue;
    loops.add(next);
    pending.push(...(next.linkedFrom.get(field)??[]));
  }
  return loops;
}
function traceCanLink(record,field,target,loops=traceLoopTargets(record,field)){
  const rule=traceFields[field];
  if(record===target||record.id.includes(";")||target.id.includes(";")||!rule.from.includes(record.type)
      ||!traceTargetTypes(field,record.type).includes(target.type)
      ||traceIds(record.row[field]).includes(target.id))return false;
  return !loops.has(target);
}
function traceIncomingChanges(rows,oldId,newId){
  const changes=[];
  for(const row of rows){
    for(const field of Object.keys(traceFields)){
      const value=row[field]??"";
      const parts=value.split(";");
      if(!parts.some(part=>part.trim()===oldId))continue;
      const updated=newId
        ?parts.map(part=>part.trim()===oldId?part.replace(oldId,()=>newId):part)
        :parts.filter(part=>part.trim()!==oldId);
      const first=newId?updated.findIndex(part=>part.trim()===newId):-1;
      const valueAfter=updated.filter((part,i)=>part.trim()!==newId||i===first).join(";").trim();
      changes.push({row,field,value:valueAfter});
    }
  }
  return changes;
}
function traceLocationHash(place){
  const params=new URLSearchParams();
  const put=(key,value,fallback)=>{if(value!==fallback)params.set(key,value);};
  put("view",place.view,"requirements");
  if(place.view==="glossary")put("kind",place.kind,"terms");
  put("mode",place.mode??"","");
  put("system",place.system??"","");
  put("unallocated",place.unallocated?"1":"0","0");
  put("descendants",place.descendants===false?"0":"1","1");
  put("record",place.record??"","");
  const text=params.toString();
  return text?"#"+text:"";
}
function parseTraceLocation(hash){
  const params=new URLSearchParams(String(hash??"").replace(/^#/,""));
  const text=key=>params.get(key)??"";
  const flag=(key,fallback)=>{const value=params.get(key);return value==="1"?true:value==="0"?false:fallback;};
  return {view:text("view")||"requirements",kind:text("kind")==="values"?"values":"terms",mode:text("mode"),system:text("system"),
    unallocated:flag("unallocated",false),descendants:flag("descendants",true),record:text("record")};
}
const describedViews=new Set(["tests","test-plans","activities"]);
// These views store descriptions in the Requirement column, so a label for requirement text does not fit.
function viewColumnLabel(view,name,label){
  return name==="Requirement"&&describedViews.has(view)?"Description":label;
}
const listViewTypes={sources:["Need","Source"],tests:["Test"],"test-plans":["Test plan"],activities:["Verification activity"],verification:["Requirement"],
  changes:["Change request"],gates:[]};
const listViewForType=type=>Object.keys(listViewTypes).find(name=>listViewTypes[name].includes(type));
// The ID always leads. Columns listed as optional start hidden; unlisted columns are not offered.
function configuredViewColumns(config,idColumn){
  if(!config)return null;
  const listed=key=>(config[key]??[]).filter(name=>name!==idColumn);
  return {order:[...new Set([idColumn,...listed("order"),...listed("visible"),...listed("optional")])],
    hidden:new Set(listed("optional")),
    showsId:(config.visible??[]).includes(idColumn)};
}
const workspaceAddActions={requirements:"trace-view-add",sources:"trace-source-actions",tests:"trace-test-add","test-plans":"trace-test-plan-add",activities:"trace-activity-add",
  changes:"trace-change-actions",glossary:{terms:"trace-term-add",values:"trace-value-add"}};
const workspaceControlIds=["trace-scope","trace-descendants","trace-glossary-kind","trace-view-mode",
  "trace-view-add","trace-term-add","trace-value-add","trace-source-actions","trace-test-add","trace-test-plan-add","trace-activity-add","trace-change-actions","trace-map-filters","trace-selected-links"];
function workspaceControls({view,develop,systemScope,modes,matrix,system,glossaryKind}){
  const shown=[];
  if(systemScope&&view!=="gates")shown.push("trace-scope",...system?["trace-descendants"]:[]);
  if(view==="glossary")shown.push("trace-glossary-kind");
  if(modes)shown.push("trace-view-mode");
  const add=workspaceAddActions[view];
  if(develop&&add)shown.push(typeof add==="string"?add:add[glossaryKind]);
  if(view==="map")shown.push("trace-map-filters");
  if(view!=="systems"&&view!=="gates"&&!matrix)shown.push("trace-selected-links");
  return shown;
}
"""
    + GRAPH_MODEL_JS
)

# Where the links panel docks beside the table; on a narrower screen it covers the table.
PANEL_DOCKS = "screen and (min-width:901px)"

TRACE_UI_JS = (
    GLOSSARY_UI_JS
    + GRAPH_UI_JS
    + f"const tracePanelDocks={PANEL_DOCKS!r};\n"
    + r"""
const trace=(()=>{
  const panel=$("#trace-panel"),detail=$("#trace-record"),tree=$("#trace-tree");
  const editor=$("#trace-editor"),picker=$("#trace-picker"),deletion=$("#trace-delete");
  const viewBar=$("#trace-views"),systemSelect=$("#trace-system"),status=$("#trace-status");
  const wrap=$(".table-wrap"),systemsPage=$("#trace-systems"),matrixPage=$("#trace-matrix"),modeBar=$("#trace-view-mode");
  const selectedLinks=$("#trace-selected-links"),gatesPage=$("#trace-gates"),gatesList=$("#trace-gates-list"),gatesSystem=$("#trace-gates-system");
  const mapPage=$("#trace-map");
  const gates=data.gates??[];
  let gateEvaluations=[];
  const requirementsDefaults=new Set([
    data.meta.idColumn,"Category","Requirement","Priority","Acceptance Criteria","Verification Method"
  ]);
  const sourceColumns=new Set([data.meta.idColumn,"Type","Name","Requirement","Reference"]);
  const sourceLayout={
    defaults:new Map([[data.meta.idColumn,100],["Type",84],["Name",168],["Requirement",240],["Reference",260]]),
    flexible:new Set(["Requirement","Reference"]),
    overrides:new Map(),
  };
  const constrainedByIndex=new WeakMap();
  const constrainedColumns=types=>{
    const current=syncIndex(),cache=constrainedByIndex.get(current)??new Map(),key=types.join("\u0000");
    constrainedByIndex.set(current,cache);
    if(!cache.has(key)){
      const records=[...current.records.values()].filter(record=>types.includes(record.type));
      cache.set(key,[...current.values.keys()].filter(name=>records.some(record=>record.row[name]?.trim())));
    }
    return cache.get(key);
  };
  const testColumnOrder=()=>[...new Set([data.meta.idColumn,"Name","Test plan","Requirement","Pass Criteria",...constrainedColumns(["Test"]).filter(name=>name!=="Result"),
    "Result","Result Date","Configuration Tested","Evidence","Responsible","Reference"])];
  const testLayout={
    defaults:new Map([[data.meta.idColumn,110],["Name",168],["Test plan",110],["Reference",220],["Requirement",260],["Pass Criteria",220],["Result Date",110],
      ["Configuration Tested",140],["Evidence",200],["Responsible",120]]),
    flexible:new Set(["Requirement","Pass Criteria","Evidence","Reference"]),
    overrides:new Map(),
  };
  const testPlanColumnOrder=()=>[data.meta.idColumn,"Name",...constrainedColumns(["Test plan"]),"Reference","Requirement"];
  const testPlanLayout={
    defaults:new Map([[data.meta.idColumn,110],["Name",168],["Reference",220],["Requirement",260]]),
    flexible:new Set(["Requirement","Reference"]),
    overrides:new Map(),
  };
  const activityColumnOrder=()=>[data.meta.idColumn,"Name","Verification Level",
    ...constrainedColumns([activityType]).filter(name=>name!=="Verification Level"),"Reference","Requirement"];
  const activityLayout={
    defaults:new Map([[data.meta.idColumn,110],["Name",168],["Verification Level",140],["Reference",220],["Requirement",260]]),
    flexible:new Set(["Requirement","Reference"]),
    overrides:new Map(),
  };
  const verificationColumns=()=>[data.meta.idColumn,"Requirement","Acceptance Criteria","Verification Method","Verification Level","Verified by","Compliance"];
  const verificationLayout={
    defaults:new Map([[data.meta.idColumn,110],["Requirement",280],["Acceptance Criteria",240],["Verification Method",120],["Verification Level",120],["Verified by",240],["Compliance",130]]),
    flexible:new Set(["Requirement","Acceptance Criteria"]),
    overrides:new Map(),
  };
  const changesColumns=()=>[data.meta.idColumn,"Name","Change status","Affects","Requirement","Reference"];
  const changesLayout={
    defaults:new Map([[data.meta.idColumn,110],["Name",200],["Change status",120],["Affects",200],["Requirement",280],["Reference",220]]),
    flexible:new Set(["Requirement","Reference"]),
    overrides:new Map(),
  };
  const listViews={
    sources:{types:listViewTypes.sources,columns:sourceColumns,layout:sourceLayout,summary:count=>`${count} needs and sources`},
    tests:{types:listViewTypes.tests,get columns(){return new Set(testColumnOrder());},layout:testLayout,order:testColumnOrder,
      summary:count=>`${count} ${count===1?"test":"tests"}`},
    "test-plans":{types:listViewTypes["test-plans"],get columns(){return new Set(testPlanColumnOrder());},layout:testPlanLayout,order:testPlanColumnOrder,
      summary:count=>`${count} test ${count===1?"plan":"plans"}`},
    activities:{types:listViewTypes.activities,get columns(){return new Set(activityColumnOrder());},layout:activityLayout,order:activityColumnOrder,
      summary:count=>`${count} ${count===1?"activity":"activities"}`},
    verification:{types:listViewTypes.verification,systemScope:true,get columns(){return new Set(verificationColumns());},order:verificationColumns,
      layout:verificationLayout,summary:count=>`${count} requirements`,modes:{grid:"Grid",matrix:"Matrix"},
      cells:{"Verification Method":methodCell,"Verified by":verifiedByCell},strip:verificationStrip},
    changes:{types:listViewTypes.changes,get columns(){return new Set(changesColumns());},layout:changesLayout,order:changesColumns,
      summary:count=>`${count} change ${count===1?"request":"requests"}`},
    gates:{types:listViewTypes.gates,systemScope:true,columns:new Set([data.meta.idColumn]),summary:()=>`${gates.length} ${gates.length===1?"gate":"gates"}`},
  };
  const glossaryFields=["Definition","Aliases","Auto Link"];
  const testColumns=new Set(["Pass Criteria","Configuration Tested","Result Date","Evidence","Responsible"]);
  const traceMetadata=new Set([...Object.keys(traceFields),"Type","Name","Reference","Origin","Field","Multiple","Values from","Change status",...glossaryFields]);
  const glossaryKinds={
    terms:{types:["Term"],columns:new Set([data.meta.idColumn,"Name",...glossaryFields]),
      summary:count=>`${count} glossary ${count===1?"term":"terms"}`},
    values:{types:["Value","Field"],
      columns:new Set([data.meta.idColumn,"Type","Field","Name","Definition","Multiple","Values from","Aliases","Reference"]),
      summary:count=>`${count} value ${count===1?"record":"records"}`},
  };
  const glossaryPopover=createGlossaryPopover(id=>navigate(id));
  const removedSince=id=>data.controls&&Object.hasOwn(data.controls.records,id)?data.controls.records[id].baseline:null;
  let index,indexVersion=null,view="requirements",glossaryKind="terms",system="",unallocated=false,descendants=true;
  const syncIndex=()=>{
    if(indexVersion!==dataVersion){
      index=buildTraceIndex(state.currentRows,rowId,{headers:data.source.new.headers,idColumn:data.meta.idColumn,controls:data.controls,checks:data.options.checks});
      indexVersion=dataVersion;
    }
    return index;
  };
  let selected=null,selectedSystem=null,revealed=null,pending=null;
  let scope=new Set(),recordEdit=null,linkEdit=null,deleteEdit=null;

  const label=record=>record.row.Name?.trim()||record.id;
  const caption=record=>label(record)===record.id?record.id:`${label(record)} (${record.id})`;
  const writable=()=>developMode()&&!state.editingCell;
  const visible=id=>displayIndex(id)>=0;
  const children=record=>record.incoming.filter(edge=>edge.field==="Part of").map(edge=>edge.record);
  const link=(id,text)=>`<button type="button" class="trace-link" data-trace-jump="${escapeHtml(id)}">${escapeHtml(text)}</button>`;
  const focusControl=(container,attribute,value)=>{
    [...container.querySelectorAll(`[${attribute}]`)].find(button=>button.getAttribute(attribute)===value)?.focus();
  };

  const usesScope=()=>view==="requirements"||view==="map"||!!listViews[view]?.systemScope;
  // Systems and the trace map show records on their own page, so the grid's reveal rules do not apply there.
  const ownPage=()=>view==="systems"||view==="map";
  let mapView=null,mapSelected=null;
  const map=()=>mapView??=createTraceMap(mapPage,{
    index:syncIndex,
    selected:()=>selected,
    select:id=>{mapSelected=id;syncSelection(id);},
    openLinks:id=>{mapSelected=id;openPanel(id);},
    showInGrid:id=>navigate(id,homeView(index.records.get(id)?.type)),
    step:(change,id)=>{if(canNavigate())step(change,id);},
    save:saveHistory,
    render,
    scope:()=>({systems:system?scope:null,unallocated,key:`${system}\t${descendants}\t${unallocated}`}),
    writable,
    editLink,
    addChild:id=>editRecord("Requirement",{parent:id}),
    scopeTo:id=>{if(canNavigate())changeScope(id);},
    caption,
  });
  const viewModes=new Map();
  const viewMode=()=>{const modes=listViews[view]?.modes;return modes?viewModes.get(view)??Object.keys(modes)[0]:"";};
  const matrixShown=()=>viewMode()==="matrix";
  let matrixRecords=[];
  function methodCell(record){
    const rule=index.values.get("Verification Method");
    if(!rule)return null;
    const cell=record.row["Verification Method"]??"";
    const marks=verificationMethodMarks(rule,cell);
    const extra=(rule.multiple?traceIds(cell):[cell.trim()]).filter(part=>part&&!rule.values.has(part)&&!rule.aliases.has(part));
    const listed=[...marks.filter(mark=>mark.filled).map(mark=>mark.name),...extra];
    const slots=marks.map(mark=>`<span class="vcrm-slot${mark.filled?" on":""}" aria-hidden="true">${escapeHtml(mark.letter)}</span>`).join("");
    return `<span class="vcrm-methods" role="img" aria-label="Methods: ${escapeHtml(listed.join(", ")||"none")}">${slots}</span>`
      +extra.map(part=>` <span class="vcrm-extra">${escapeHtml(part)}</span>`).join("");
  }
  function verifiedByCell(record){
    const ids=[...new Set(traceIds(record.row["Verified by"]))];
    if(!ids.length)return null;
    return ids.map(id=>{
      const test=index.records.get(id);
      if(test?.type!=="Test")return `<span class="vcrm-test">${escapeHtml(id)}</span>`;
      const result=verificationState(index.values,"Result",test.row.Result);
      const tone=result?"vcrm-result-"+result.toLowerCase().replace(/[^a-z0-9]+/g,"-"):"vcrm-result-none";
      const activities=testActivities(index.values,test).join(", ");
      const activity=activities?`<span class="vcrm-activity">· ${escapeHtml(activities)} ·</span> `:"";
      return `<span class="vcrm-test">${escapeHtml(label(test))} ${activity}<span class="vcrm-result ${tone}">${escapeHtml(result||"No result")}</span></span>`;
    }).join("");
  }
  function verificationStrip(records){
    return verificationCounts(records,index.values,index.checks,data.source.new.headers.includes("Compliance"));
  }
  function paintMatrix(){
    const matrix=buildVerificationMatrix(matrixRecords,index.values,data.meta.idColumn);
    const cols=(names,group)=>names.length?`<th scope="colgroup" colspan="${names.length}">${group}</th>`:"";
    const marks=(row,kind,names)=>verificationMatrixMarks(row,kind,names)
      .map(([mark,extra])=>`<td class="vcrm-mark">${mark}${extra?` <span class="vcrm-extra">${escapeHtml(extra)}</span>`:""}</td>`).join("");
    const count=(totals,names)=>names.map(name=>`<td class="vcrm-mark">${totals[name]}</td>`).join("");
    const head=names=>{
      const labels=verificationMatrixLabels(names);
      return names.map((name,i)=>`<th scope="col" class="vcrm-mark"><abbr title="${escapeHtml(name)}">${escapeHtml(labels[i])}</abbr></th>`).join("");
    };
    const legend=(names,group)=>{
      const labels=verificationMatrixLabels(names);
      return names.length?`<span>${group}: ${names.map((name,i)=>`<b>${escapeHtml(labels[i])}</b> ${escapeHtml(name)}`).join(", ")}</span>`:"";
    };
    const scopeText=filters().map(([text])=>text).join(" · ");
    $("#trace-matrix-table").innerHTML=`<caption>${matrix.rows.length} ${matrix.rows.length===1?"requirement":"requirements"}${scopeText?" · "+escapeHtml(scopeText):""}<span class="vcrm-legend">${legend(matrix.methods,"Method")}${legend(matrix.levels,"Level")}</span></caption>
<thead><tr><th scope="col" rowspan="2">ID</th><th scope="col" rowspan="2">Requirement</th>${cols(matrix.methods,"Method")}${cols(matrix.levels,"Level")}<th scope="col" rowspan="2">Tests</th><th scope="col" rowspan="2">Compliance</th></tr>
<tr>${head(matrix.methods)}${head(matrix.levels)}</tr></thead>
<tbody>${matrix.rows.map(row=>`<tr><th scope="row">${escapeHtml(row.id)}</th><td>${escapeHtml(row.requirement)}</td>${marks(row,"methods",matrix.methods)}${marks(row,"levels",matrix.levels)}<td>${row.tests.map(test=>`<span class="vcrm-test"><span class="vcrm-nowrap">${escapeHtml(test.id)}</span> <span class="vcrm-nowrap">(${escapeHtml(test.result||"No result")})</span></span>`).join("")}</td><td>${escapeHtml(row.compliance)}</td></tr>`).join("")}</tbody>
<tfoot><tr><th scope="row" colspan="2">Totals</th>${count(matrix.totals.methods,matrix.methods)}${count(matrix.totals.levels,matrix.levels)}<td></td><td>${escapeHtml(Object.entries(matrix.totals.compliance).map(([name,total])=>`${name} ${total}`).join(" · "))}</td></tr></tfoot>`;
  }
  function downloadMatrix(){
    const delimiter=data.options.csvDelimiter||",";
    const lines=verificationMatrixCsvRows(buildVerificationMatrix(matrixRecords,index.values,data.meta.idColumn))
      .map(row=>row.map(field=>csvField(field,delimiter)).join(delimiter));
    downloadBlob(new Blob(["\ufeff"+lines.join("\r\n")+"\r\n"],{type:"text/csv;charset=utf-8"}),`${data.meta.baseFilename}-vcrm.csv`);
  }
  function paintStrip(){
    const records=grid.display.map(row=>index.records.get(row.id)).filter(Boolean);
    const box=$("#trace-verification-summary"),items=listViews[view]?.strip?.(records);
    matrixRecords=records;
    if(matrixShown())paintMatrix();
    box.hidden=!items;
    box.replaceChildren(...(items??[]).map(([group,counts])=>{
      const line=document.createElement("span"),label=document.createElement("b");
      line.className="summary-group";
      label.textContent=group;
      line.append(label,...counts.map(([name,count])=>{
        const item=document.createElement("span");
        item.textContent=`${name} ${count}`;
        return item;
      }));
      return line;
    }));
  }

  const viewColumns=(at=view,kind=glossaryKind)=>configuredViewColumns(data.options.columnViews?.[at==="glossary"?kind:at],data.meta.idColumn);
  // A test's own columns are offered for requirements only where the table already fills them there.
  // Keyed on the data, since an edit to these columns can leave the index as it was.
  let used=new Map(),usedVersion=null;
  function usedByRequirements(name){
    if(usedVersion!==dataVersion){used=new Map();usedVersion=dataVersion;}
    if(!used.has(name))used.set(name,[...syncIndex().records.values()].some(({type,row})=>type==="Requirement"&&row[name]?.trim()));
    return used.get(name);
  }
  function columnAvailable(name,at=view,kind=glossaryKind){
    const configured=viewColumns(at,kind);
    if(configured)return configured.order.includes(name);
    if(at==="requirements")return !traceMetadata.has(name)&&(!testColumns.has(name)||usedByRequirements(name));
    if(listViews[at])return listViews[at].columns.has(name);
    if(at==="glossary")return glossaryKinds[kind].columns.has(name);
    return true;
  }
  function defaultHidden(){
    const configured=viewColumns();
    if(configured)return new Set([...configured.hidden,...(view==="glossary"&&!configured.showsId?[data.meta.idColumn]:[])]);
    const shown=new Set([...requirementsDefaults,...constrainedColumns(["Requirement"])]);
    return new Set(data.columns.filter(({name,hidden})=>name===data.meta.idColumn
      ?view==="glossary":hidden||(view==="requirements"&&!shown.has(name))).map(({name})=>name));
  }
  const viewStates=new Map();
  const collapsed=new Set();
  const stateKey=(name,kind)=>name==="glossary"?`glossary:${kind}`:name;
  const kindOf=id=>glossaryKinds.values.types.includes(index.records.get(id)?.type)?"values":"terms";
  function switchView(next,reveal=null,kind=glossaryKind){
    if(view===next&&(next!=="glossary"||kind===glossaryKind))return false;
    viewStates.set(stateKey(view,glossaryKind),{hidden:state.hidden,filters:state.filters,valueFilters:state.valueFilters,
      sort:state.sort,focus:state.focus,scroll:[wrap.scrollLeft,wrap.scrollTop],
      commentsOnly:state.commentsOnly,idFilter:state.idFilter,qualityOnly:quality.only});
    view=next;
    if(next==="glossary")glossaryKind=kind;
    const saved=viewStates.get(stateKey(next,glossaryKind));
    state.hidden=saved?.hidden??defaultHidden();
    state.filters=saved?.filters??new Map();
    state.valueFilters=saved?.valueFilters??new Map();
    state.sort=saved?.sort??null;
    state.focus=saved?.focus??{row:0,column:0};
    state.commentsOnly=saved?.commentsOnly??false;
    state.idFilter=saved?.idFilter??null;
    quality.only=saved?.qualityOnly??false;
    revealed=reveal;
    pending=null;
    closeValueFilter();
    wrap.hidden=view==="systems";
    render();
    [wrap.scrollLeft,wrap.scrollTop]=saved?.scroll??[0,0];
    return true;
  }
  function canNavigate(){
    if(!state.editingCell){
      status.textContent="";
      return true;
    }
    status.textContent="Apply or cancel the cell edit before changing views or editing links.";
    return false;
  }
  function selectView(next){
    if(view===next||!canNavigate())return;
    closeOverlay();
    const carry=next==="map"&&mapLanes[index.records.get(selected)?.type]?selected:"";
    step(()=>{switchView(next);if(carry)focusRecord(carry);},carry);
  }
  function matches(row){
    if(view==="all")return true;
    if(ownPage())return false;
    const record=index.records.get(row.id);
    const type=record?.type||(row.cells.Type?.old?.trim()||"Requirement");
    if(view==="glossary")return glossaryKinds[glossaryKind].types.includes(type);
    if(!(listViews[view]?.types??["Requirement"]).includes(type))return false;
    if(listViews[view]&&!listViews[view].systemScope)return true;
    if(!system&&!unallocated)return true;
    const allocated=record?(record.outgoing.get("Allocated to")??[]).map(target=>target.id)
      :traceIds(row.cells["Allocated to"]?.old);
    return unallocated?!allocated.length:allocated.some(id=>scope.has(id));
  }
  function refresh(){
    glossaryPopover.close();
    syncIndex();
    if(index.records.get(system)?.type!=="System")system="";
    if(revealed&&!index.records.has(revealed)&&!data.rows.some(row=>row.id===revealed))revealed=null;
    scope=new Set();
    const queue=system?[index.records.get(system)]:[];
    for(let i=0;i<queue.length;i++){
      const record=queue[i];
      if(scope.has(record.id))continue;
      scope.add(record.id);
      if(descendants)queue.push(...children(record));
    }
    renderWorkspace();
    if(!panel.hidden)renderIssues();
  }
  function filters(){
    const result=[];
    if(usesScope()){
      if(system)result.push([`System: ${caption(index.records.get(system))}${descendants?" and subsystems":""}`,
        ()=>{system="";}]);
      if(unallocated)result.push(["Unallocated requirements",()=>{unallocated=false;}]);
    }
    if(revealed)result.push([`Revealed record: ${revealed}`,()=>{revealed=null;}]);
    if(view==="map"&&mapView)result.push(...mapView.filters());
    return result;
  }
  function reset(){system="";unallocated=false;revealed=null;pending=null;}
  function systemEntries(respectCollapse=false){
    const visited=new Set(),entries=[];
    const starts=[...index.roots,...index.systems.filter(record=>!record.outgoing.get("Part of")?.length),...index.systems];
    for(const root of starts){
      const stack=[[root,0]];
      while(stack.length){
        const [record,depth]=stack.pop();
        if(visited.has(record.id))continue;
        visited.add(record.id);
        entries.push([record,depth]);
        for(const child of children(record).reverse())stack.push([child,depth+1]);
      }
    }
    if(!respectCollapse)return entries;
    let collapsedDepth=Infinity;
    return entries.filter(([record,depth])=>{
      if(depth>collapsedDepth)return false;
      collapsedDepth=collapsed.has(record.id)?depth:Infinity;
      return true;
    });
  }
  function renderWorkspace(){
    for(const button of viewBar.querySelectorAll("[data-trace-view]")){
      button.setAttribute("aria-pressed",String(button.dataset.traceView===view));
    }
    const inSystems=view==="systems",inGates=view==="gates",inMap=view==="map",inPage=inSystems||inGates||inMap;
    const inMatrix=matrixShown();
    wrap.hidden=inPage||inMatrix;
    systemsPage.hidden=!inSystems;
    gatesPage.hidden=!inGates;
    mapPage.hidden=!inMap;
    matrixPage.hidden=!inMatrix;
    for(const button of modeBar.querySelectorAll("[data-view-mode]")){
      button.setAttribute("aria-pressed",String(button.dataset.viewMode===viewMode()));
    }
    $("#columns-menu").hidden=inPage||inMatrix;
    $("#filter-menu").hidden=inPage;
    const shown=workspaceControls({view,develop:developMode(),systemScope:usesScope(),modes:!!listViews[view]?.modes,
      matrix:inMatrix,system,glossaryKind});
    for(const id of workspaceControlIds){
      const control=$("#"+id);
      (id==="trace-descendants"?control.closest("label"):control).hidden=!shown.includes(id);
    }
    $("#trace-controls").hidden=!shown.length;
    for(const button of $("#trace-glossary-kind").querySelectorAll("[data-glossary-kind]")){
      button.setAttribute("aria-pressed",String(button.dataset.glossaryKind===glossaryKind));
    }
    $("#trace-system-add").hidden=!developMode()||!!index.systems.length;
    if(usesScope()){
      const options=inGates?[new Option("No system chosen","all")]:[new Option("All requirements","all"),new Option("Unallocated requirements","unallocated")];
      for(const [record,depth] of systemEntries())options.push(new Option("  ".repeat(Math.min(depth,8))+caption(record),"system:"+record.id));
      const value=unallocated&&!inGates?"unallocated":system?"system:"+system:"all";
      for(const select of [systemSelect,gatesSystem]){
        select.replaceChildren(...options.map(option=>option.cloneNode(true)));
        select.value=value;
      }
      $("#trace-descendants").checked=descendants;
    }
    if(inSystems)renderTree();
    if(inGates)renderGates();
    if(inMap)map().show();
    else mapView?.hide();
  }
  function renderGates(){
    const headers=data.source.new.headers;
    gateEvaluations=gates.map(gate=>gate.scope==="system"&&!system?null
      :gate.checks.map(check=>evaluateGateCheck(check,state.currentRows,data.meta.idColumn,headers,gate.scope==="system"?system:null,index.issues,data.controls??null,index.checks)));
    gatesList.innerHTML=gates.length?gates.map((gate,gateIndex)=>{
      const results=gateEvaluations[gateIndex];
      const badge=results?(({tone,mark})=>`<span class="gate-badge ${tone}">${mark}</span>`)(gateBadgeLabel(results)):"";
      const scopeText=gate.scope==="system"&&system?` · Scope: ${escapeHtml(caption(index.records.get(system)))}`:"";
      const body=results?`<ul class="gate-checks">${results.map((result,checkIndex)=>gateCheckItem(result,gateIndex,checkIndex)).join("")}</ul>`
        :'<p class="meta">Choose a system in the System selector to check this gate.</p>';
      return `<section class="gate" data-gate="${escapeHtml(gate.id)}" aria-labelledby="gate-title-${gateIndex}">
<header><h2 id="gate-title-${gateIndex}">${escapeHtml(gate.name||gate.id)} <span class="meta">(${escapeHtml(gate.id)})</span></h2>${badge}</header>
<p class="meta">Produces: ${escapeHtml(gate.produces||"nothing recorded")}${scopeText}</p>${body}</section>`;
    }).join(""):"<p>No gates are configured.</p>";
  }
  function gateCheckItem(result,gateIndex,checkIndex){
    const {tone,mark}=gateCheckLabel(result);
    const records=result.error?[]:result.failing.filter(Boolean);
    const count=result.error?escapeHtml(result.error):`${result.failing.length} of ${result.total} failing`+(result.excused.length?` · ${result.excused.length} passed as N/A, advice or waived`:"");
    const show=records.length?` <button type="button" data-gate-show="${gateIndex}:${checkIndex}">Show records</button>`:"";
    const table=result.global?.length?`<ul class="gate-table-findings"><li><strong>Table-level findings</strong> (${result.global.length}): ${result.global.map(escapeHtml).join(" ")}</li></ul>`:"";
    return `<li data-check="${escapeHtml(result.id)}"><span class="gate-mark ${tone}">${mark}</span> ${escapeHtml(result.description||result.id)} <span class="meta">${count}</span>${show}${table}</li>`;
  }
  function gateDestination(ids){
    const views=new Set(ids.map(id=>{
      const type=index.records.get(id)?.type;
      return type==="Requirement"?"requirements":viewForType(type);
    }));
    const [only]=views;
    return views.size===1&&["requirements","tests","test-plans","activities","sources"].includes(only)?only:"all";
  }
  function showGateRecords(gate,check){
    const result={...check,failing:check.failing.filter(Boolean)};
    if(!canNavigate())return;
    closeOverlay();
    step(()=>{
      if(gate.scope==="system")descendants=true;
      else{system="";unallocated=false;}
      revealed=null;
      switchView(gateDestination(result.failing));
      showIdFilter(`Gate check ${result.id}: ${result.failing.length} ${result.failing.length===1?"record":"records"}`,result.failing);
      render();
    });
  }
  function renderTree(){
    const entries=systemEntries(true);
    if(!entries.some(([record])=>record.id===selectedSystem))selectedSystem=entries[0]?.[0].id??null;
    tree.innerHTML=entries.length?entries.map(([record,depth])=>{
      const count=record.incoming.filter(edge=>edge.field==="Allocated to").length;
      const expanded=!collapsed.has(record.id);
      const toggle=children(record).length?`<button type="button" data-trace-collapse="${escapeHtml(record.id)}"
        aria-label="${expanded?"Collapse":"Expand"} ${escapeHtml(label(record))}" aria-expanded="${expanded}">${expanded?"__ICON_EXPANDED__":"__ICON_COLLAPSED__"}</button>`:'<span class="trace-tree-leaf"></span>';
      return `<li style="--trace-depth:${Math.min(depth,8)}">
        <div class="trace-tree-node">
          ${toggle}
          <button type="button" data-trace-system="${escapeHtml(record.id)}" aria-pressed="${selectedSystem===record.id}">${escapeHtml(caption(record))}</button>
        </div>
        <span class="meta">${count} allocated</span></li>`;
    }).join(""):"<li>No systems yet.</li>";
    const record=index.records.get(selectedSystem),actions=$("#trace-system-actions");
    actions.hidden=!record;
    $("#trace-system-name").textContent=record?caption(record):"";
    const parent=record?.outgoing.get("Part of")?.[0];
    $("#trace-system-parent").textContent=record?(parent?`Parent system: ${caption(parent)}`:"Top-level system"):"";
    $("#trace-system-edit").hidden=!developMode();
  }
  function renderIssues(){
    const own=index.issues.filter(({id})=>id!=null&&id===selected),others=index.issues.filter(({id})=>id==null||id!==selected);
    const item=({id,field,message},named)=>`<li data-finding-id="${escapeHtml(id??"")}" data-finding-field="${escapeHtml(field)}">`
      +`<div class="trace-card-row trace-finding-head">${named&&id?(index.records.has(id)?link(id,id):escapeHtml(id)):""}<strong>${escapeHtml(field)}</strong></div>${escapeHtml(message)}</li>`;
    const card=(heading,issues,named,none)=>`<section class="trace-card"><h4><span>${heading}</span><span class="trace-count">${issues.length}</span></h4>`
      +(issues.length?`<ul>${issues.map(issue=>item(issue,named)).join("")}</ul>`:`<p class="meta">${none}</p>`)+"</section>";
    const total=index.issues.length;
    $("#trace-tab-findings").textContent=`Findings (${total})`;
    $("#trace-tab-findings").setAttribute("aria-label",`Trace findings, ${own.length} for this record, ${total} in all`);
    $("#trace-tab-findings").classList.toggle("has-findings",own.length>0);
    $("#trace-issues").innerHTML=(index.records.has(selected)?card(escapeHtml(selected),own,false,"No findings for this record."):"")
      +card(index.records.has(selected)?"Other records":"All records",others,true,"No findings.");
  }
  function showTab(name){
    for(const tab of panel.querySelectorAll("[role=tab]")){
      const on=tab.dataset.traceTab===name;
      tab.setAttribute("aria-selected",String(on));
      tab.tabIndex=on?0:-1;
      $("#"+tab.getAttribute("aria-controls")).hidden=!on;
    }
  }
  function showFindings(id,column){
    openPanel(id);
    showTab("findings");
    $("#trace-tab-findings").focus({preventScroll:true});
    let first=null;
    for(const item of $("#trace-issues").querySelectorAll("li")){
      const match=item.dataset.findingId===id&&item.dataset.findingField===column;
      item.classList.toggle("trace-finding-active",match);
      first??=match?item:null;
    }
    first?.scrollIntoView({block:"nearest"});
  }
  function paintMarkers(rows){
    const cells=groupFindingsByCell(index.issues);
    for(const row of rows){
      const columns=cells.get(row.dataset.rowId);
      if(!columns)continue;
      for(const cell of row.querySelectorAll("[data-grid-cell]")){
        const column=cell.dataset.column,issues=columns.get(column);
        const wrapper=cell.querySelector(".cell-wrap");
        if(!issues||!wrapper||wrapper.querySelector(".trace-marker"))continue;
        const id=row.dataset.rowId;
        const label=`${issues.length} trace ${issues.length===1?"finding":"findings"} for ${id}, ${column}`;
        wrapper.append(findingMarker("trace-marker","⚑",label,marker=>findingPopover.open(marker,{
          heading:`${id} · ${columnLabel(column)}`,
          findings:issues.map(issue=>({detail:issue.message})),
          actions:[{label:"Show all findings",run:()=>showFindings(id,column)}]
        })));
      }
    }
  }
  function renderDetail(){
    if(panel.hidden)return;
    const record=index.records.get(selected);
    const reveal=pending?`<div class="trace-reveal">${escapeHtml(pending)} is outside the current filters.
      <button type="button" id="trace-reveal">Reveal in grid</button></div>`:"";
    paintBack();
    if(!record){
      detail.innerHTML=reveal+"<p>Select a current record to see its links.</p>";
      return;
    }
    const {id,row,type}=record;
    const incomingLabels={"Part of":"Subsystems","Allocated to":"Allocated requirements",
      "Derived from":"Child requirements","Source refs":"Referenced by","Verified by":"Verifies","Test plan":"Tests","Affects":"Change requests"};
    const outgoing=[],incoming=[];
    const card=(heading,items,action)=>`<section class="trace-card"><h4><span>${heading}${items.length>1?` <span class="trace-count">${items.length}</span>`:""}</span>${action}</h4>`
      +(items.length?`<ul>${items.map(item=>`<li>${item}</li>`).join("")}</ul>`:'<p class="meta">None</p>')+"</section>";
    for(const [field,rule] of Object.entries(traceFields)){
      const ids=[...new Set(traceIds(row[field]))];
      if(!rule.from.includes(type)&&!ids.length)continue;
      const [heading,action]=field==="Source refs"&&type==="Term"?["Sources","Link source…"]:traceLinkLabels[field];
      const targets=ids.map(targetId=>{
        const target=index.records.get(targetId);
        const remove=writable()? ` <button type="button" class="trace-remove" data-trace-remove="${escapeHtml(field)}"
          data-trace-target="${escapeHtml(targetId)}" aria-label="Remove ${escapeHtml(heading)} link to ${escapeHtml(targetId)}">__ICON_X__</button>`:"";
        const gone=removedSince(targetId);
        const absent=gone?` (removed since ${escapeHtml(gone)})`:index.checks.isWord(targetId)?"":" (missing)";
        return `<div class="trace-card-row">${target?link(targetId,caption(target)):`<span>${escapeHtml(targetId)}${absent}</span>`}${remove}</div>`;
      });
      const edit=writable()&&rule.from.includes(type)?` <button type="button" data-trace-pick="${escapeHtml(field)}">${action}</button>`:"";
      const create=field==="Verified by"&&edit?'<button type="button" id="trace-new-test">New test…</button>':"";
      outgoing.push(card(heading,targets,create?`<span class="trace-card-actions">${create}${edit}</span>`:edit));
    }
    for(const [field,heading] of Object.entries(incomingLabels)){
      const links=record.incoming.filter(edge=>edge.field===field);
      const addChild=field==="Derived from"&&type==="Requirement"&&writable()
        ?'<button type="button" id="trace-add-child">Add child requirement…</button>':"";
      if(links.length||addChild||(field==="Derived from"&&type==="Requirement")){
        incoming.push(card(heading,links.map(({record:source})=>link(source.id,caption(source))),addChild));
      }
    }
    const origin=row.Origin?.trim()||(traceIds(row["Source refs"]).length||traceIds(row["Derived from"]).length?"":"No origin recorded");
    const notes=[row.Requirement,row.Definition,row.Reference,type==="Requirement"?origin:"",row.Rationale].filter(Boolean);
    const onMap=mapLanes[type]?`<button type="button" data-trace-map="${escapeHtml(id)}">Show on trace map</button>`:"";
    const group=(heading,cards)=>cards.length?`<h3 class="trace-group">${heading}</h3>${cards.join("")}`:"";
    detail.innerHTML=reveal+`<div class="trace-summary"><div class="trace-card-row"><h3 tabindex="-1">${escapeHtml(caption(record))}</h3><span class="badge">${escapeHtml(type)}</span></div>`
      +notes.map(note=>`<p class="trace-note">${escapeHtml(note)}</p>`).join("")+`${onMap}</div>`
      +group("Links from this record",outgoing)+group("Linked from other records",incoming);
  }
  function syncSelection(id,force=false){
    if(view==="systems")id=selectedSystem;
    else if(view==="map")id=mapSelected;
    if(id===selected&&!force)return;
    selected=id;
    if(ready&&!guard&&!force&&id&&id!==recordId&&view!=="map"){recordId=id;writeHistory(false);}
    selectedLinks.disabled=!index.records.has(id);
    selectedLinks.title=selectedLinks.disabled?"Select a current record to see its links":`Links and trace findings for ${id}`;
    selectedLinks.setAttribute("aria-label",selectedLinks.disabled?"Links and trace findings":`Links and trace findings for ${id}`);
    pending=null;
    renderDetail();
    if(!panel.hidden)renderIssues();
  }
  function viewForType(type){return view==="map"&&mapLanes[type]?"map":homeView(type);}
  function homeView(type){
    if(type==="System")return "systems";
    if(type==="Term"||type==="Value"||type==="Field")return "glossary";
    if(type==="Requirement")return listViews[view]?.systemScope?view:"requirements";
    return listViewForType(type)??"all";
  }
  const recordView=id=>viewForType(index.records.get(id)?.type);
  const linksTarget=()=>view==="systems"?selectedSystem:view==="map"?mapSelected:view==="gates"||matrixShown()?null:selectedRequirementId();
  function openPanel(id){
    closeReview();
    closeQuality();
    panel.hidden=false;
    $("#open-trace").setAttribute("aria-expanded","true");
    selectedLinks.setAttribute("aria-expanded","true");
    showTab("links");
    syncSelection(id,true);
    renderLayout();
    (detail.querySelector("h3")??$("#trace-title")).focus({preventScroll:true});
  }
  const closeOverlay=()=>{if(!matchMedia(tracePanelDocks).matches)close();};
  function close(){
    if(panel.hidden)return;
    panel.hidden=true;
    $("#open-trace").setAttribute("aria-expanded","false");
    selectedLinks.setAttribute("aria-expanded","false");
    renderLayout();
  }
  function focusRecord(id){
    if(view==="systems"){
      const seen=new Set([id]);
      let parent=index.records.get(id)?.outgoing.get("Part of")?.[0];
      while(parent&&!seen.has(parent.id)){
        seen.add(parent.id);
        collapsed.delete(parent.id);
        parent=parent.outgoing.get("Part of")?.[0];
      }
      selectedSystem=id;
      renderTree();
    }else if(view==="map"){
      mapSelected=id;
      map().focus(id);
      if(!guard)writeHistory(false);
    }else focusRequirement(id,data.meta.idColumn);
    syncSelection(id,true);
    if(view==="map"&&panel.hidden)map().focusNode();
    else (detail.querySelector("h3")??$("#trace-title")).focus({preventScroll:true});
  }
  function navigate(id,destination=recordView(id)){
    if(!canNavigate())return;
    if(destination===view&&!visible(id)&&!ownPage()){
      pending=id;
      renderDetail();
      $("#trace-reveal").focus();
      return;
    }
    step(()=>{
      switchView(destination,null,kindOf(id));
      if(!ownPage()&&!visible(id)){revealed=id;render();}
      focusRecord(id);
    },id);
  }
  const historyOn=window.top===window&&!!history.pushState;
  let guard=false,ready=false,histIndex=0,histHash="",recordId="";
  const paintBack=()=>{$("#trace-back").hidden=!(histIndex>0);};
  function place(){
    const modes=listViews[view]?.modes,mode=viewMode();
    return {view,kind:glossaryKind,mode:modes&&mode!==Object.keys(modes)[0]?mode:"",system,unallocated,descendants,
      record:view==="map"&&mapView?mapView.place().focus??"":recordId,map:view==="map"&&mapView?mapView.place():null};
  }
  // Map expansions and filters change the place without changing the address, so they rewrite the current entry.
  function saveHistory(){
    if(!ready||guard)return;
    try{history.replaceState({reqtable:true,index:histIndex,place:place()},"",location.href);}catch{}
  }
  function writeHistory(push){
    if(!ready)return;
    const hash=traceLocationHash(place());
    if(hash===histHash)return;
    const next=histIndex+(push?1:0);
    try{history[push?"pushState":"replaceState"]({reqtable:true,index:next,place:place()},"",hash||location.href.split("#")[0]);}
    catch{return;}
    histIndex=next;
    histHash=hash;
    paintBack();
  }
  function step(change,id=""){
    guard=true;
    try{change();}finally{guard=false;}
    recordId=id;
    writeHistory(true);
  }
  function applyPlace(target){
    guard=true;
    try{
      const views=[...viewBar.querySelectorAll("[data-trace-view]")].map(button=>button.dataset.traceView);
      const next=views.includes(target.view)?target.view:"requirements";
      system=index.records.get(target.system)?.type==="System"?target.system:"";
      unallocated=!system&&target.unallocated;
      descendants=target.descendants;
      const modes=listViews[next]?.modes;
      if(modes)viewModes.set(next,target.mode in modes?target.mode:Object.keys(modes)[0]);
      if(next==="map")map().apply(target.map);
      if(!switchView(next,null,target.kind))render();
      recordId=index.records.has(target.record)?target.record:"";
      if(recordId){
        if(!ownPage()&&!visible(recordId)){revealed=recordId;render();}
        focusRecord(recordId);
      }
    }finally{guard=false;}
  }
  function goBack(){
    if(canNavigate())history.back();
  }
  function restoreHistory(){
    if(!historyOn)return;
    const target=parseTraceLocation(location.hash);
    if(traceLocationHash(target))applyPlace(target);
    histIndex=history.state?.reqtable===true?history.state.index:0;
    ready=true;
    histHash="\0";
    writeHistory(false);
  }
  function popHistory(event){
    if(!ready)return;
    const ours=event.state?.reqtable===true,known=ours?event.state.index:histIndex;
    if(!canNavigate()){
      history.pushState({reqtable:true,index:known+1,place:place()},"",traceLocationHash(place())||location.href.split("#")[0]);
      histIndex=known+1;
      paintBack();
      return;
    }
    applyPlace(ours?event.state.place:parseTraceLocation(location.hash));
    histIndex=ours?known:known+1;
    histHash="\0";
    writeHistory(false);
  }
  function restoreGridSelection(id,column){
    const row=id?displayIndex(id):-1;
    state.focus.row=row>=0&&visibleColumns().some(item=>item.name===column)?row:0;
    setRovingFocus();
  }
  function changeScope(id,onlyUnallocated=false){
    const current=selectedRequirementId(),column=visibleColumns()[state.focus.column]?.name;
    step(()=>{
      system=id;
      unallocated=onlyUnallocated;
      revealed=null;
      if(!switchView(usesScope()?view:"requirements"))render();
    });
    restoreGridSelection(current,column);
  }
  function restoreCell(id,column){
    if(!focusRequirement(id,column))restoreSelectedCell();
  }
  function updateLink(record,field,value,column=null){
    if(!writable()||!record||record.row[field]===value)return;
    remember();
    record.row[field]=value;
    updateDirty();
    render();
    if(view==="systems")focusRecord(record.id);
    else syncSelection(record.id,true);
    if(column!==null){restoreCell(record.id,column);return;}
    if(!panel.hidden)focusControl(detail,"data-trace-pick",field);
    else if(view==="systems")focusControl(tree,"data-trace-system",record.id);
  }
  function newTestAction(records,column){
    if(!records.length||records.some(({type})=>type!=="Requirement"))return [];
    return [{label:records.length>1?`New test for ${records.length} requirements…`:"New test…",
      run:()=>newTest(records.map(({id})=>id),column)}];
  }
  // Links replaces what the single requirement links to, such as ticks not yet applied in the picker.
  function newTest(ids,column=null,links=null){
    editRecord("Test",{link:{ids,column,links}});
  }
  function fillTestFields(link){
    const rows=(link?.ids??[]).map(id=>index.records.get(id).row),requirementOf=row=>String(row.Requirement??"").trim();
    const about=$("#trace-test-about");
    about.hidden=!rows.length;
    about.innerHTML=rows.length?`<h3>Verifies</h3>`+rows.map(row=>`<p><strong>${escapeHtml(rowId(row))}</strong> ${escapeHtml(requirementOf(row))}</p>`
      +(rows.length===1&&row["Acceptance Criteria"]?.trim()?`<p class="meta">Acceptance criteria: ${escapeHtml(row["Acceptance Criteria"].trim())}</p>`:"")).join(""):"";
    $("#trace-test-fields").innerHTML=newTestColumns(index.values).map(({name,multiple,options})=>{
      const guess=rows.length?sharedValue(index.values.get(name),rows,name,index.checks.isWord):"",attribute=`data-test-column="${escapeHtml(name)}"`;
      return multiple?`<fieldset ${attribute}><legend>${escapeHtml(columnLabel(name))}</legend>${options.map(({value,label})=>
          `<label><input type="checkbox" value="${escapeHtml(value)}" ${value===guess?"checked":""}> ${escapeHtml(label)}</label>`).join("")}</fieldset>`
        :`<label>${escapeHtml(columnLabel(name))} <select ${attribute}><option value=""></option>${options.map(({value,label})=>
          `<option value="${escapeHtml(value)}" ${value===guess?"selected":""}>${escapeHtml(label)}</option>`).join("")}</select></label>`;
    }).join("");
  }
  function readTestFields(row){
    for(const control of $("#trace-test-fields").querySelectorAll("[data-test-column]")){
      row[control.dataset.testColumn]=control.matches("select")?control.value
        :[...control.querySelectorAll("input:checked")].map(input=>input.value).join("; ");
    }
  }
  function linkNewTest(id,{ids,column,links}){
    for(const requirement of ids){
      const row=index.records.get(requirement).row;
      row["Verified by"]=chosenLinks([...(links??traceIds(row["Verified by"])),id],
        {has:other=>other===id||index.records.has(other)},index.checks.isWord).join("; ");
    }
    updateDirty();
    render();
    const [first]=ids;
    if(column!==null)restoreCell(first,column);
    else{
      syncSelection(first,true);
      if(!panel.hidden)focusControl(detail,"data-trace-pick","Verified by");
    }
    $("#save-status").textContent=`Created ${id} and linked it to ${ids.length===1?first:`${ids.length} requirements`}`;
  }
  const menuLimit=8;
  function linkActions(record,field){
    const ids=[...new Set(traceIds(record.row[field]))].filter(id=>index.records.has(id)||!index.checks.isWord(id));
    const few=ids.length<=3?ids:[],name=id=>index.records.has(id)?caption(index.records.get(id)):id;
    const action=field==="Source refs"&&record.type==="Term"?"Link source…":traceLinkLabels[field][1];
    return [{label:action,run:()=>editLink(field,record.id,field)},
      ...few.filter(id=>index.records.has(id)).map(id=>({label:`Go to ${name(id)}`,run:()=>navigate(id)})),
      ...few.map(id=>({label:`Unlink ${name(id)}`,
        run:()=>updateLink(record,field,traceIds(record.row[field]).filter(other=>other!==id).join("; "),field)}))];
  }
  function valueActions(records,field,rule){
    const applies=verificationStates[field]?.appliesTo;
    if(rule.source||rule.values.size>menuLimit||records.some(({type})=>type==="Value"||type==="Field"||(applies&&type!==applies)))return [];
    const rows=records.map(({row})=>row),column=columnLabel(field);
    return [...rule.values.keys()].map(name=>{
      const on=rows.every(row=>definedValues(rule,row[field]).includes(name));
      return {label:`${column}: ${name}`,checked:on,run:()=>{
        const changes=valueChoiceChanges(rule,rows,field,name,index.checks.isWord);
        if(!writable()||!changes.length)return;
        remember();
        for(const {row,value} of changes)row[field]=value;
        updateDirty();
        render();
        restoreCell(records[0].id,field);
      }};
    });
  }
  function contextActions(id,column,ids){
    const record=index.records.get(id);
    if(!writable()||!record)return [];
    const records=ids.map(other=>index.records.get(other)).filter(Boolean),rule=index.values.get(column);
    if(rule)return valueActions(records,column,rule);
    const tests=newTestAction(records,column);
    if(records.length>1)return column==="Verified by"||column===data.meta.idColumn?tests:[];
    if(traceFields[column]?.from.includes(record.type))return [...linkActions(record,column).slice(0,1),...column==="Verified by"?tests:[],...linkActions(record,column).slice(1)];
    if(column!==data.meta.idColumn)return [];
    return [...tests,...record.type==="Requirement"?[{label:"Add child requirement…",run:()=>editRecord("Requirement",{parent:id})}]:[],
      ...mapLanes[record.type]?[{label:"Show on trace map",run:()=>{if(canNavigate())step(()=>{switchView("map");focusRecord(id);},id);}}]:[]];
  }
  function showCandidates(){
    const {id,field,checked}=linkEdit,record=index.records.get(id);
    const query=$("#trace-query").value.trim().toLocaleLowerCase();
    const matches=text=>text.toLocaleLowerCase().includes(query);
    const detailOf=target=>String(target.row.Requirement||target.row.Definition||"").replace(/\s+/g," ").trim();
    const loops=traceLoopTargets(record,field);
    const targets=[...index.records.values()].filter(target=>(matches(caption(target))||matches(detailOf(target)))
      &&(checked?.has(target.id)||traceCanLink(record,field,target,loops)));
    const names=new Map(targets.map(target=>[target.id,caption(target)]));
    const details=new Map(targets.map(target=>[target.id,detailOf(target)]));
    const body=(id,name)=>{
      const detail=details.get(id)??"";
      return `<span class="trace-candidate-name">${escapeHtml(name)}</span>`
        +(detail?`<span class="trace-candidate-detail" title="${escapeHtml(detail)}">${escapeHtml(detail)}</span>`:"");
    };
    if(field==="Affects"){
      for(const removedId of Object.keys(data.controls?.records??{})){
        const label=`${removedId} (removed since ${removedSince(removedId)})`;
        if(!index.records.has(removedId)&&!traceIds(record.row.Affects).includes(removedId)&&matches(label))names.set(removedId,label);
      }
    }
    if(checked){
      for(const id of checked){
        const target=index.records.get(id);
        if(!target&&!names.has(id)&&matches(id))names.set(id,index.checks.isWord(id)?id:`${id} (missing)`);
      }
    }
    const linked=linkEdit.linked,order=[...names].sort(([a],[b])=>linked.has(b)-linked.has(a));
    $("#trace-candidates").innerHTML=names.size?order.map(([id,name])=>checked
      ?`<li><label><input type="checkbox" data-trace-target="${escapeHtml(id)}" ${checked.has(id)?"checked":""}> ${body(id,name)}</label></li>`
      :`<li><button type="button" data-trace-target="${escapeHtml(id)}">${body(id,name)}</button></li>`
    ).join(""):"<li>No eligible targets match.</li>";
  }
  function editLink(field,id=selected,column=null){
    if(!writable()||!index.records.has(id))return;
    const linked=new Set(traceIds(index.records.get(id).row[field])),checked=traceFields[field].single?null:new Set(linked);
    linkEdit={id,field,checked,linked,column};
    $("#trace-picker-title").textContent=field==="Source refs"&&index.records.get(id).type==="Term"
      ?`Sources of ${id}`:`${traceLinkLabels[field][0]}: ${id}`;
    $("#trace-query").value="";
    $("#trace-picker-apply").hidden=!checked;
    $("#trace-picker-new").hidden=field!=="Verified by";
    showCandidates();
    picker.showModal();
    $("#trace-query").focus();
  }
  function editRecord(type,{record=null,parent=null,link=null}={}){
    if(!writable())return;
    recordEdit={type,record,parent,link};
    $("#trace-editor-title").textContent=record?"Rename system":link?"New test":parent?(type==="System"?"Add subsystem":"Add child requirement"):`Add ${type.toLowerCase()}`;
    const idInput=$("#trace-record-id");
    const generatedId=type==="Term"||type==="Value";
    $("#trace-record-id-field").hidden=idInput.disabled=generatedId;
    $("#trace-value-field-label").hidden=type!=="Value";
    $("#trace-value-aliases-label").hidden=type!=="Value";
    $("#trace-value-aliases").value="";
    if(type==="Value")fillValueFields();
    idInput.value=record?.id??(type==="Requirement"?nextRecordId():link?nextRecordId(testIdPrefix(index.records.values())):"");
    idInput.readOnly=!!record;
    $("#trace-record-name").value=record?.row.Name??"";
    $("#trace-record-name").required=type!=="Requirement";
    $("#trace-record-name-field").hidden=type==="Requirement";
    $("#trace-record-content").value="";
    $("#trace-record-content").required=type==="Requirement"||type==="Term"||type==="Value";
    $("#trace-test-plan-label").hidden=type!=="Test";
    $("#trace-test-about").hidden=true;
    $("#trace-test-fields").replaceChildren();
    if(type==="Test")fillTestFields(link);
    if(type==="Test")optionList($("#trace-test-plan"),[...index.records.values()].filter(({type})=>type==="Test plan"),"No test plan");
    $("#trace-record-content-field").hidden=type==="System";
    $("#trace-record-content-label").textContent=type==="Term"||type==="Value"?"Definition":type==="Source"?"Citation":type==="Need"?"Need statement":type==="Test"||type==="Test plan"||type==="Verification activity"||type==="Change request"?"Description":"Requirement statement";
    $("#trace-term-options").hidden=type!=="Term";
    $("#trace-term-aliases").value="";
    $("#trace-term-single-word").checked=false;
    editor.showModal();
    if(link)$("#trace-record-name").focus();
    else if(type==="Value")$("#trace-value-field").focus();
    else if(!$("#trace-record-id").disabled&&!$("#trace-record-id-field").hidden)$("#trace-record-id").focus();
    else $("#trace-record-name").focus();
  }
  function fillValueFields(){
    const names=valueFieldNames(data.source.new.headers,data.meta.idColumn);
    const open=data.source.new.headers.filter(name=>!traceMetadata.has(name)&&!valueColumnProblem(name,names));
    const defined=open.filter(name=>index.values.has(name)&&!index.values.get(name).source);
    $("#trace-value-field").replaceChildren(...[...defined,...open.filter(name=>!defined.includes(name))]
      .map(name=>new Option(name,name)));
  }
  function takenIds(){
    return new Set([...state.currentRows,...state.savedRows,...(data.source.old?.rows??[])].map(rowId));
  }
  function optionList(select,choices,empty){
    select.replaceChildren(new Option(empty,""),...choices.map(record=>new Option(caption(record),record.id)));
  }
  function openDeletion(id){
    if(!writable())return;
    const record=index.records.get(id);
    if(record?.type!=="System")return;
    const changes=traceIncomingChanges(state.currentRows,id,null).filter(change=>change.row!==record.row);
    const fields=["Part of","Allocated to"];
    deleteEdit={id,changes};
    $("#trace-delete-title").textContent=`Delete system ${caption(record)}?`;
    const comments=state.comments.filter(comment=>comment.requirementId===id).length;
    $("#trace-delete-impact").textContent=`This affects ${changes.length} incoming links and deletes ${comments} attached comments.`;
    let described=0;
    for(const [i,field] of fields.entries()){
      const group=$("#trace-delete-group-"+i),select=group.querySelector("select");
      const related=changes.filter(change=>change.field===field&&traceFields[field].from.includes(traceType(change.row)));
      described+=related.length;
      const eligible=index.systems.filter(target=>target!==record&&(
        field!=="Part of"||related.every(change=>traceCanLink(index.records.get(rowId(change.row)),field,target))));
      group.hidden=!related.length;
      group.querySelector("span").textContent=`${related.length} ${["direct subsystems","requirement allocations"][i]}`;
      optionList(select,eligible,["Make top-level","Remove this allocation"][i]);
      if(field==="Part of"){
        const parent=record.outgoing.get(field)?.[0];
        if(eligible.includes(parent))select.value=parent.id;
      }
    }
    $("#trace-delete-other").textContent=described<changes.length?"Other invalid references to this system will also be cleared.":"";
    deletion.showModal();
  }
  function clearCopy(clone){
    clone.querySelector("#glossary-definition").hidden=true;
    for(const id of ["glossary-definition-title","glossary-definition-content","glossary-definition-sources"]){
      clone.querySelector("#"+id).replaceChildren();
    }
    clone.querySelector("#trace-panel").hidden=true;
    clone.querySelector("#trace-links").hidden=false;
    clone.querySelector("#trace-findings").hidden=true;
    for(const name of ["links","findings"])clone.querySelector("#trace-tab-"+name).setAttribute("aria-selected",String(name==="links"));
    clone.querySelector("#trace-tab-findings").textContent="Findings";
    clone.querySelector("#trace-tab-findings").classList.remove("has-findings");
    clone.querySelector("#trace-back").hidden=true;
    clone.querySelector(".table-wrap").hidden=false;
    clone.querySelector("#trace-systems").hidden=true;
    clone.querySelector("#trace-gates").hidden=true;
    clone.querySelector("#trace-matrix").hidden=true;
    clone.querySelector("#trace-map").hidden=true;
    clone.querySelector("#trace-map .map-menu").hidden=true;
    clone.querySelector("#trace-map .map-world").removeAttribute("style");
    for(const end of clone.querySelectorAll("#trace-map .map-end"))end.hidden=true;
    for(const part of clone.querySelectorAll("#trace-map .map-trail,#trace-map .map-status,#trace-map .map-head-labels,#trace-map .map-edges,#trace-map .map-labels,#trace-map .map-cards,#trace-map .map-empty,#trace-map .map-menu,#trace-map-category,#trace-map-layers,#trace-map-highlight")){
      part.replaceChildren();
    }
    clone.querySelector("#trace-matrix-table").replaceChildren();
    clone.querySelector("#open-trace").setAttribute("aria-expanded","false");
    clone.querySelector("#trace-selected-links").setAttribute("aria-expanded","false");
    for(const id of ["trace-tree","trace-record","trace-issues","trace-test-about","trace-test-fields","trace-candidates","trace-status","trace-system","trace-gates-list","trace-gates-system",
      "trace-system-name","trace-system-parent","trace-verification-summary","trace-delete-impact","trace-delete-other"]){
      clone.querySelector("#"+id).replaceChildren();
    }
    clone.querySelector("#trace-delete-title").textContent="Delete system?";
    clone.querySelectorAll("#trace-delete-form select").forEach(select=>select.replaceChildren());
    for(const id of ["trace-editor","trace-picker","trace-delete"]){
      clone.querySelector("#"+id).removeAttribute("open");
    }
  }

  if(!gates.length)viewBar.querySelector('[data-trace-view="gates"]').remove();
  gatesPage.addEventListener("click",event=>{
    const [gateIndex,checkIndex]=(event.target.closest("[data-gate-show]")?.dataset.gateShow??"").split(":").map(Number);
    if(gateIndex>=0)showGateRecords(gates[gateIndex],gateEvaluations[gateIndex][checkIndex]);
  });
  syncIndex();
  if(!data.controls&&!data.source.new.headers.some(name=>name==="Change status"||name==="Affects")
      &&![...index.records.values()].some(record=>record.type==="Change request")){
    viewBar.querySelector('[data-trace-view="changes"]').remove();
  }
  state.hidden=defaultHidden();
  wrap.hidden=false;
  viewBar.addEventListener("click",event=>{
    const button=event.target.closest("[data-trace-view]");
    if(button)selectView(button.dataset.traceView);
  });
  for(const select of [systemSelect,gatesSystem]){
    select.addEventListener("change",()=>{
      if(!canNavigate()){renderWorkspace();return;}
      const value=select.value;
      changeScope(value.startsWith("system:")?value.slice(7):"",value==="unallocated");
    });
  }
  $("#trace-descendants").addEventListener("change",event=>{
    if(!canNavigate()){event.target.checked=descendants;return;}
    descendants=event.target.checked;
    changeScope(system);
  });
  $("#trace-view-add").addEventListener("click",()=>{if(canNavigate())addRequirement("end");});
  $("#trace-need-add").addEventListener("click",()=>editRecord("Need"));
  $("#trace-source-add").addEventListener("click",()=>editRecord("Source"));
  $("#trace-test-plan-add").addEventListener("click",()=>editRecord("Test plan"));
  $("#trace-activity-add").addEventListener("click",()=>editRecord(activityType));
  $("#trace-test-add").addEventListener("click",()=>editRecord("Test"));
  $("#trace-change-add").addEventListener("click",()=>editRecord("Change request"));
  $("#trace-term-add").addEventListener("click",()=>editRecord("Term"));
  $("#trace-value-add").addEventListener("click",()=>editRecord("Value"));
  $("#trace-glossary-kind").addEventListener("click",event=>{
    const kind=event.target.closest("[data-glossary-kind]")?.dataset.glossaryKind;
    if(!kind||kind===glossaryKind||!canNavigate())return;
    closeOverlay();
    step(()=>switchView("glossary",null,kind));
  });
  modeBar.addEventListener("click",event=>{
    const mode=event.target.closest("[data-view-mode]")?.dataset.viewMode;
    if(!mode||mode===viewMode()||!canNavigate())return;
    step(()=>{
      viewModes.set(view,mode);
      renderWorkspace();
      paintStrip();
    });
  });
  $("#trace-matrix-print").addEventListener("click",()=>window.print());
  $("#trace-matrix-csv").addEventListener("click",downloadMatrix);
  $("#trace-system-add").addEventListener("click",()=>editRecord("System"));
  $("#trace-subsystem-add").addEventListener("click",()=>editRecord("System",{parent:selectedSystem}));
  $("#trace-system-rename").addEventListener("click",()=>editRecord("System",{record:index.records.get(selectedSystem)}));
  $("#trace-system-move").addEventListener("click",()=>editLink("Part of",selectedSystem));
  $("#trace-system-delete").addEventListener("click",()=>openDeletion(selectedSystem));
  $("#trace-system-requirements").addEventListener("click",()=>{
    if(!canNavigate())return;
    closeOverlay();
    changeScope(selectedSystem);
    systemSelect.focus();
  });
  $("#trace-system-links").addEventListener("click",()=>openPanel(selectedSystem));
  tree.addEventListener("click",event=>{
    const toggle=event.target.closest("[data-trace-collapse]");
    if(toggle){
      const id=toggle.dataset.traceCollapse;
      if(collapsed.has(id))collapsed.delete(id);
      else collapsed.add(id);
      renderTree();
      syncSelection(selectedSystem);
      focusControl(tree,"data-trace-collapse",id);
      return;
    }
    const button=event.target.closest("[data-trace-system]");
    if(!button)return;
    selectedSystem=button.dataset.traceSystem;
    renderTree();
    syncSelection(selectedSystem);
    focusControl(tree,"data-trace-system",selectedSystem);
  });
  $("#open-trace").addEventListener("click",()=>{
    if(!canNavigate())return;
    if(panel.hidden)openPanel(linksTarget());
    else {close();restoreSelectedCell();}
  });
  selectedLinks.addEventListener("click",()=>{
    if(!canNavigate())return;
    openPanel(linksTarget());
  });
  for(const dialog of [editor,picker,deletion])dialog.addEventListener("keydown",event=>event.stopPropagation());
  $("#close-trace").addEventListener("click",()=>{
    close();
    if(view==="systems")focusControl(tree,"data-trace-system",selectedSystem);
    else restoreSelectedCell();
  });
  $("#trace-back").addEventListener("click",goBack);
  panel.addEventListener("click",event=>{
    const button=event.target.closest("button");
    if(!button)return;
    const {traceJump,tracePick,traceRemove,traceTarget,traceMap}=button.dataset;
    const record=index.records.get(selected);
    if(traceJump!==undefined)navigate(traceJump);
    else if(traceMap&&canNavigate())step(()=>{switchView("map");focusRecord(traceMap);},traceMap);
    else if(tracePick)editLink(tracePick);
    else if(traceRemove&&record)updateLink(record,traceRemove,traceIds(record.row[traceRemove])
      .filter(id=>id!==traceTarget).join("; "));
    else if(button.id==="trace-new-test")newTest([selected]);
    else if(button.id==="trace-add-child")editRecord("Requirement",{parent:selected});
    else if(button.id==="trace-reveal"&&pending&&canNavigate()){
      const id=pending;
      step(()=>{
        revealed=id;
        render();
        focusRecord(id);
      },id);
    }
  });
  panel.querySelector("[role=tablist]").addEventListener("click",event=>{
    const tab=event.target.closest("[role=tab]");
    if(tab)showTab(tab.dataset.traceTab);
  });
  panel.querySelector("[role=tablist]").addEventListener("keydown",event=>{
    if(event.key!=="ArrowLeft"&&event.key!=="ArrowRight")return;
    event.preventDefault();
    event.stopPropagation();
    const other=panel.querySelector('[role=tab][aria-selected="false"]');
    showTab(other.dataset.traceTab);
    other.focus();
  });
  $("#trace-query").addEventListener("input",showCandidates);
  picker.addEventListener("keydown",event=>{
    if(event.key!=="ArrowDown"&&event.key!=="ArrowUp")return;
    const query=$("#trace-query"),options=[...$("#trace-candidates").querySelectorAll("[data-trace-target]")];
    const at=options.indexOf(document.activeElement);
    if(document.activeElement!==query&&at<0)return;
    event.preventDefault();
    const next=document.activeElement===query?(event.key==="ArrowDown"?0:-1):at+(event.key==="ArrowDown"?1:-1);
    if(next<0)query.focus();
    else options[Math.min(next,options.length-1)]?.focus();
  });
  $("#trace-picker-cancel").addEventListener("click",()=>picker.close());
  $("#trace-picker-new").addEventListener("click",()=>{
    const {id,checked,column}=linkEdit;
    picker.close();
    newTest([id],column,[...checked]);
  });
  $("#trace-picker-apply").addEventListener("click",()=>{
    const {id,field,checked,column}=linkEdit;
    picker.close();
    updateLink(index.records.get(id),field,chosenLinks([...checked],index.records,index.checks.isWord).join("; "),column);
  });
  $("#trace-candidates").addEventListener("change",event=>{
    const input=event.target.closest("input[data-trace-target]");
    if(!input||!linkEdit?.checked)return;
    if(input.checked)linkEdit.checked.add(input.dataset.traceTarget);
    else linkEdit.checked.delete(input.dataset.traceTarget);
  });
  $("#trace-candidates").addEventListener("click",event=>{
    const targetId=event.target.closest("button[data-trace-target]")?.dataset.traceTarget;
    if(!targetId||!linkEdit)return;
    const {id,field,column}=linkEdit,record=index.records.get(id),target=index.records.get(targetId);
    const removed=field==="Affects"&&!target&&removedSince(targetId)!==null&&!traceIds(record?.row.Affects).includes(targetId);
    if(!writable()||!record||!(removed||(target&&traceCanLink(record,field,target))))return;
    picker.close();
    updateLink(record,field,targetId,column);
  });
  $("#trace-editor-cancel").addEventListener("click",()=>editor.close());
  $("#trace-record-form").addEventListener("submit",event=>{
    event.preventDefault();
    if(!writable())return;
    const {type,record,parent,link}=recordEdit;
    const name=$("#trace-record-name").value.trim(),content=$("#trace-record-content").value.trim();
    const valueField=$("#trace-value-field").value;
    if(type==="Value"&&!valueField){
      $("#trace-value-field").focus();
      return;
    }
    const id=record?.id??(type==="Term"?nextRecordId("TERM-"):type==="Value"?valueRecordId(valueField,name,takenIds())
      :validateNewId($("#trace-record-id").value));
    if(!id)return;
    if((type==="Requirement"||type==="Term"||type==="Value")&&!content){
      $("#trace-record-content").focus();
      return;
    }
    if(type!=="Requirement"&&!name){
      $("#trace-record-name").focus();
      return;
    }
    editor.close();
    if(record?.row.Name===name)return;
    remember();
    if(record)record.row.Name=name;
    else{
      const row={...newRequirement(id),Type:type,Name:name};
      if(type==="System"&&parent)row["Part of"]=parent;
      if(type==="Requirement"){
        row["Derived from"]=parent;
        if(system)row["Allocated to"]=system;
      }
      if(type!=="System")row[{Term:"Definition",Value:"Definition",Source:"Reference"}[type]??"Requirement"]=content;
      if(type==="Test"){
        row["Test plan"]=$("#trace-test-plan").value;
        readTestFields(row);
      }
      if(type==="Change request"&&"Change status" in row)row["Change status"]="Proposed";
      if(type==="Value"){
        row.Field=valueField;
        row.Aliases=$("#trace-value-aliases").value.trim();
      }
      if(type==="Term"){
        row.Aliases=$("#trace-term-aliases").value.trim();
        row["Auto Link"]=$("#trace-term-single-word").checked?"Yes":"";
      }
      state.currentRows.push(row);
    }
    if(link){linkNewTest(id,link);return;}
    updateDirty();
    const destination=viewForType(type);
    if(type==="System")selectedSystem=id;
    if(!switchView(destination,null,type==="Value"?"values":"terms"))render();
    if(!ownPage()&&!visible(id)){revealed=id;render();}
    focusRecord(id);
    if(panel.hidden&&view==="systems")focusControl(tree,"data-trace-system",id);
  });
  $("#trace-delete-cancel").addEventListener("click",()=>deletion.close());
  $("#trace-delete-form").addEventListener("submit",event=>{
    event.preventDefault();
    if(!writable())return;
    const {id,changes}=deleteEdit;
    const targets=Object.fromEntries(["Part of","Allocated to"].map((field,i)=>
      [field,$("#trace-delete-group-"+i+" select").value]));
    const updated=changes.map(change=>{
      const {row,field,value}=change,target=targets[field];
      if(!target||!traceFields[field].from.includes(traceType(row)))return change;
      const ids=traceFields[field].single?[target]:[...new Set([...traceIds(value),target])];
      return {...change,value:ids.join("; ")};
    });
    deletion.close();
    deleteRecord(id,updated);
    if(view==="systems")focusControl(tree,"data-trace-system",selectedSystem);
  });

  function followValueRename(row,column,before){
    if(column!=="Name"||traceType(row)!=="Value")return;
    const field=row.Field?.trim(),rule=index.values.get(field),old=before.trim(),name=row.Name.trim();
    if(!rule||!old||!name||old===name||rule.values.get(old)?.row!==row)return;
    const changes=renameValueUses(state.currentRows,field,rule.multiple,old,name);
    if(!changes.length)return;
    const n=changes.length;
    if(!confirm(`Rename “${old}” to “${name}” in ${n} ${n===1?"row that uses":"rows that use"} it?`))return;
    for(const change of changes)change.row[field]=change.value;
  }

  if(historyOn){
    window.addEventListener("popstate",popHistory);
    queueMicrotask(restoreHistory);
  }

  return {recordType:id=>index.records.get(id)?.type,refresh,followValueRename,paintMarkers,valueRule:column=>index.values.get(column),matches,filters,reset,syncSelection,close,clearCopy,columnAvailable,defaultHidden,openDeletion,
    // Null (every column) unless the index was built from the data as of `since`.
    indexColumns:since=>indexVersion===since?traceIndexColumns(index.values,data.meta.idColumn,Boolean(data.controls),index.checks.columns):null,
    // Records keep their identity through edits and undo, so an index current at `since` stays current after
    // a change confined to columns outside indexColumns(since).
    keepIndex:since=>{if(indexVersion===since)indexVersion=dataVersion;},
    contextActions,
    records:()=>index.records,
    checks:()=>index.checks,
    caption,
    columnView:()=>view==="glossary"?glossaryKind:view,
    columnLayout:()=>listViews[view]?.layout??null,
    columnLabel:(name,label)=>viewColumnLabel(view,name,label),
    columnRank:name=>viewColumns()?.order.indexOf(name)??(view==="glossary"&&glossaryKind==="values"?[...glossaryKinds.values.columns].indexOf(name)
      :listViews[view]?.order?.().indexOf(name)??0),
    linkGlossary:rows=>glossaryPopover.decorate(index.glossary,rows),
    viewKey:()=>[view,glossaryKind,viewMode()].join(":"),
    cellDisplay:(id,column)=>{
      const record=index.records.get(id);
      return record&&listViews[view]?.cells?.[column]?.(record)||null;
    },
    paintStrip,
    revealed:id=>!ownPage()&&id===revealed,
    scoped:()=>ownPage()||view==="glossary"||!!listViews[view]||(view==="requirements"&&(!!system||unallocated))||!!revealed,
    rowOrderIds:()=>view==="requirements"?state.currentRows.filter(row=>traceType(row)==="Requirement").map(rowId):null,
    entry:()=>view==="requirements"||view==="all",
    pageView:()=>view==="systems"||view==="gates",
    recordNoun:()=>view==="requirements"?"requirements":view==="all"?"records":view==="changes"?"change requests":"records",
    gridSummary:count=>{
      if(view==="systems")return `${index.systems.length} systems`;
      if(view==="map")return map().summary();
      if(listViews[view])return listViews[view].summary(count);
      if(view==="glossary")return glossaryKinds[glossaryKind].summary(count);
      if(view==="all")return `${count} of ${data.rows.length} records`;
      return `${count} requirements`;
    },
    rowMarker:id=>{
      const record=index.records.get(id);
      if(!record||(!record.incoming.length&&!Object.keys(traceFields).some(field=>traceIds(record.row[field]).length)))return "";
      return '<span class="trace-row-marker" role="img" aria-label="Has links" title="Has links"></span>';
    },
    rename:(oldId,newId)=>{
      if(system===oldId)system=newId;
      if(selectedSystem===oldId)selectedSystem=newId;
      if(collapsed.delete(oldId))collapsed.add(newId);
      if(revealed===oldId)revealed=newId;
      if(recordId===oldId)recordId=newId;
    },
    incomingChanges:(oldId,newId)=>[...traceIncomingChanges(state.currentRows,oldId,newId),
      ...(newId?renameRecordUses(state.currentRows,index.values,index.records.get(oldId)?.type,oldId,newId):[])],
    isRequirement:row=>traceType(row)==="Requirement",
    allocate:row=>{if(view==="requirements"&&system)row["Allocated to"]=system;},
    // Stay in the current grid when it can show the cell, else take the first view that can, in menu order.
    reveal:(id,column)=>{
      const type=index.records.get(id)?.type??(data.rows.find(row=>row.id===id)?.cells.Type?.old?.trim()||"Requirement");
      const kind=glossaryKinds.values.types.includes(type)?"values":"terms";
      const shows=(at,kind)=>{
        const listed=at==="all"||(at==="glossary"?glossaryKinds[kind].types:at==="requirements"?["Requirement"]:listViews[at]?.types??[]).includes(type);
        const modes=Object.keys(listViews[at]?.modes??{});
        return listed&&(!modes.length||(viewModes.get(at)??modes[0])===modes[0])&&(!column||columnAvailable(column,at,kind));
      };
      if(!shows(view,glossaryKind)){
        const views=[...viewBar.querySelectorAll("[data-trace-view]")].map(button=>button.dataset.traceView);
        switchView(views.find(at=>shows(at,kind))??"all",null,kind);
      }
      revealed=id;
    },
    panel};
})();
"""
)

TRACE_HELP = GRAPH_HELP

TRACE_MENU = '<button id="open-trace" aria-expanded="false" aria-controls="trace-panel" aria-label="Links and trace findings">Links</button>'

TRACE_WORKSPACE = (
    """
<section id="trace-workspace" aria-label="Traceability workspace">
  <nav id="trace-views" aria-label="Record views">
    <div role="group" aria-label="Define">
      <button type="button" data-trace-view="sources" aria-pressed="false">Needs &amp; sources</button>
      <button type="button" data-trace-view="requirements" aria-pressed="true">Requirements</button>
      <button type="button" data-trace-view="systems" aria-pressed="false">Systems</button>
    </div>
    <div role="group" aria-label="Verify">
      <button type="button" data-trace-view="tests" aria-pressed="false">Tests</button>
      <button type="button" data-trace-view="test-plans" aria-pressed="false">Test plans</button>
      <button type="button" data-trace-view="activities" aria-pressed="false">Activities</button>
      <button type="button" data-trace-view="verification" aria-pressed="false">Verification</button>
      <button type="button" data-trace-view="gates" aria-pressed="false">Gates</button>
      <button type="button" data-trace-view="changes" aria-pressed="false">Change requests</button>
    </div>
    <div role="group" aria-label="Reference">
      <button type="button" data-trace-view="map" aria-pressed="false">Trace map</button>
      <button type="button" data-trace-view="glossary" aria-pressed="false">Glossary</button>
      <button type="button" data-trace-view="all" aria-pressed="false">All fields</button>
    </div>
  </nav>
  <div id="trace-controls">
  <div id="trace-scope">
    <label>System <select id="trace-system"><option>All requirements</option></select></label>
    <label><input type="checkbox" id="trace-descendants" checked> Include subsystems</label>
  </div>
  <button id="trace-view-add" type="button" hidden>Add requirement…</button>
  <span id="trace-glossary-kind" role="group" aria-label="Glossary content" hidden>
    <button type="button" data-glossary-kind="terms" aria-pressed="true">Terms</button>
    <button type="button" data-glossary-kind="values" aria-pressed="false">Values</button>
  </span>
  <span id="trace-view-mode" role="group" aria-label="Layout" hidden>
    <button type="button" data-view-mode="grid" aria-pressed="true">Grid</button>
    <button type="button" data-view-mode="matrix" aria-pressed="false">Matrix</button>
  </span>
  <button id="trace-term-add" type="button" hidden>Add term…</button>
  <button id="trace-value-add" type="button" hidden>Add value…</button>
  <span id="trace-source-actions" hidden>
    <button id="trace-need-add" type="button">Add need…</button>
    <button id="trace-source-add" type="button">Add source…</button>
  </span>
  <button id="trace-test-add" type="button" hidden>Add test…</button>
  <button id="trace-test-plan-add" type="button" hidden>Add test plan…</button>
  <button id="trace-activity-add" type="button" hidden>Add activity…</button>
  <span id="trace-change-actions" hidden>
    <button id="trace-change-add" type="button">Add change request…</button>
  </span>
"""
    + GRAPH_CONTROLS
    + """
  <button id="trace-selected-links" type="button" aria-controls="trace-panel" aria-expanded="false" disabled>Links</button>
  </div>
  <p id="trace-status" class="meta" role="status"></p>
  <p id="trace-verification-summary" class="meta" hidden></p>
</section>
"""
)

TRACE_SYSTEMS = (
    GRAPH_HTML
    + """
<section id="trace-matrix" aria-label="Verification cross-reference matrix" hidden>
  <div class="trace-matrix-actions">
    <button type="button" id="trace-matrix-print">Print…</button>
    <button type="button" id="trace-matrix-csv">Download CSV</button>
  </div>
  <div class="trace-matrix-scroll"><table id="trace-matrix-table"></table></div>
</section>
<section id="trace-gates" aria-label="Gate readiness" hidden>
  <div id="trace-gates-scope"><label>System <select id="trace-gates-system"></select></label></div>
  <div id="trace-gates-list"></div>
</section>
<section id="trace-systems" aria-label="System hierarchy" hidden>
  <div>
    <h2>System hierarchy</h2>
    <button type="button" id="trace-system-add" hidden>Add system…</button>
    <ul id="trace-tree" aria-label="Systems"></ul>
  </div>
  <div id="trace-system-actions" hidden>
    <h2 id="trace-system-name" tabindex="-1"></h2>
    <p class="meta" id="trace-system-parent"></p>
    <div class="trace-actions">
      <button type="button" id="trace-system-requirements">Allocated requirements</button>
      <button type="button" id="trace-system-links" aria-controls="trace-panel">Links</button>
    </div>
    <div class="trace-actions" id="trace-system-edit" hidden>
      <button type="button" id="trace-subsystem-add">Add subsystem…</button>
      <button type="button" id="trace-system-rename">Rename…</button>
      <button type="button" id="trace-system-move">Move to…</button>
      <button type="button" id="trace-system-delete">Delete system…</button>
    </div>
  </div>
</section>
"""
)

TRACE_HTML = """
<aside id="trace-panel" class="review-panel" hidden aria-labelledby="trace-title">
  <div class="review-head"><h2 id="trace-title" tabindex="-1">Links</h2><button id="close-trace">Close</button></div>
  <div class="trace-tabs" role="tablist" aria-label="Links panel">
    <button type="button" role="tab" id="trace-tab-links" data-trace-tab="links" aria-controls="trace-links" aria-selected="true">Links</button>
    <button type="button" role="tab" id="trace-tab-findings" data-trace-tab="findings" aria-controls="trace-findings" aria-selected="false" tabindex="-1">Findings</button>
  </div>
  <div class="review-body" id="trace-links" role="tabpanel" aria-labelledby="trace-tab-links">
    <button type="button" id="trace-back" hidden>Back to previous record</button>
    <div id="trace-record"></div>
  </div>
  <div class="review-body" id="trace-findings" role="tabpanel" aria-labelledby="trace-tab-findings" hidden>
    <div id="trace-issues"></div>
  </div>
</aside>
<dialog id="trace-picker" class="help-dialog sized" aria-labelledby="trace-picker-title">
  <div class="help-head"><h2 id="trace-picker-title">Choose target</h2><button type="button" id="trace-picker-new" hidden>New test…</button><button type="button" id="trace-picker-apply" class="primary" hidden>Apply</button><button type="button" id="trace-picker-cancel">Cancel</button></div>
  <div class="help-body"><label for="trace-query">Search by ID, name or text</label>
    <input type="search" id="trace-query" autofocus><ul id="trace-candidates" aria-label="Eligible targets"></ul>
  </div>
</dialog>
<dialog id="trace-editor" class="help-dialog sized" aria-labelledby="trace-editor-title">
  <form id="trace-record-form">
    <div class="help-head"><h2 id="trace-editor-title">Add record</h2><button type="button" id="trace-editor-cancel">Cancel</button></div>
    <div class="help-body">
      <div id="trace-test-about" hidden></div>
      <label id="trace-value-field-label" hidden>Field <select id="trace-value-field"></select></label>
      <label id="trace-record-id-field">ID <input id="trace-record-id" required></label>
      <label id="trace-record-name-field">Name <input id="trace-record-name"></label>
      <label id="trace-record-content-field"><span id="trace-record-content-label"></span>
        <textarea id="trace-record-content" class="grow" rows="3"></textarea></label>
      <label id="trace-test-plan-label" hidden>Test plan <select id="trace-test-plan"></select></label>
      <div id="trace-test-fields"></div>
      <label id="trace-value-aliases-label" hidden>Aliases (separated by semicolons) <input id="trace-value-aliases"></label>
      <div id="trace-term-options" hidden>
        <label>Aliases (separated by semicolons) <input id="trace-term-aliases"></label>
        <label><input type="checkbox" id="trace-term-single-word"> Also link single-word Title Case spellings</label>
      </div>
      <button type="submit" class="primary">Apply</button>
    </div>
  </form>
</dialog>
<dialog id="trace-delete" class="help-dialog sized" aria-labelledby="trace-delete-title">
  <form id="trace-delete-form">
    <div class="help-head"><h2 id="trace-delete-title">Delete system?</h2><button type="button" id="trace-delete-cancel">Cancel</button></div>
    <div class="help-body">
      <p id="trace-delete-impact"></p>
      <label id="trace-delete-group-0"><span></span><select></select></label>
      <label id="trace-delete-group-1"><span></span><select></select></label>
      <p class="meta" id="trace-delete-other"></p>
      <button type="submit" class="primary">Delete system</button>
    </div>
  </form>
</dialog>
"""

TRACE_CSS = (
    """
#trace-workspace {display:flex;align-items:center;flex-wrap:wrap;gap:6px 12px;padding:5px 12px;background:var(--panel);border-bottom:1px solid var(--line);flex:none}
#trace-views,#trace-scope,#trace-glossary-kind,#trace-view-mode,.trace-actions {display:flex;flex-wrap:wrap;align-items:center;gap:5px}
#trace-views button[aria-pressed="true"],#trace-glossary-kind button[aria-pressed="true"],#trace-view-mode button[aria-pressed="true"],#trace-tree button[aria-pressed="true"] {background:var(--selected);border-color:var(--accent)}
#trace-views [role="group"] {display:flex;flex-wrap:wrap;align-items:center;gap:5px}
#trace-views {gap:5px 12px}
#trace-controls {display:flex;flex-wrap:wrap;align-items:center;justify-content:flex-end;gap:6px 12px;margin-inline-start:auto}
#trace-views [role="group"]+[role="group"] {padding-inline-start:12px;border-inline-start:1px solid var(--line)}
#trace-system {max-width:min(24ch,60vw)}
#trace-status {flex-basis:100%;margin:0}
#trace-status:empty {display:none}
#trace-systems {display:grid;grid-template-columns:minmax(14rem,1fr) minmax(16rem,1fr);gap:16px;padding:14px 18px;overflow:auto}
#trace-systems h2 {font-size:1.08em;margin:0 0 8px}
#trace-gates {display:grid;gap:14px;align-content:start;padding:14px 18px;overflow:auto}
#trace-gates-list {display:grid;gap:14px}
#trace-gates-system {max-width:min(24ch,60vw)}
.gate {border:1px solid var(--line);border-radius:6px;padding:12px;background:var(--panel)}
.gate header {display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:6px 12px}
.gate h2 {font-size:1.08em;margin:0}
.gate-checks,.gate-table-findings {list-style:none;padding:0;margin:8px 0 0}
.gate-checks>li {padding:6px 0;border-top:1px solid var(--line)}
.gate-table-findings {margin-inline-start:1.5rem}
.gate-badge,.gate-mark {display:inline-block;padding:0 8px;border:1px solid var(--line);border-radius:9px;font-size:.88em;font-weight:600;white-space:nowrap;color:var(--text)}
.gate-pass {background:var(--add);border-color:var(--addStrong)}
.gate-fail {background:var(--remove);border-color:var(--removeStrong)}
.gate-error,.gate-advisory {background:var(--changed)}
#trace-system-actions {align-self:start;border:1px solid var(--line);border-radius:6px;padding:12px;background:var(--panel)}
.trace-actions+.trace-actions {margin-top:8px}
#trace-tree,#trace-record ul,#trace-candidates {list-style:none;padding:0;margin:4px 0 8px}
#trace-tree {display:grid;grid-template-columns:minmax(0,1fr) max-content;gap:4px 6px}
#trace-tree li {display:grid;grid-column:1/-1;grid-template-columns:subgrid;align-items:center}
.trace-tree-node {
  display:flex;align-items:center;gap:6px;min-width:0;
  padding-inline-start:calc(var(--trace-depth,0) * .8rem);
}
#trace-tree [data-trace-system] {flex:1;min-width:0;text-align:start;overflow-wrap:anywhere}
#trace-tree [data-trace-collapse],.trace-tree-leaf {width:26px;flex:none}
#trace-tree .meta {white-space:nowrap;text-align:end;font-variant-numeric:tabular-nums}
#trace-verification-summary {display:flex;flex-wrap:wrap;gap:2px 28px;flex-basis:100%;margin:0}
.summary-group {display:flex;flex-wrap:wrap;gap:2px 14px}
#trace-verification-summary[hidden] {display:none}
.vcrm-methods {display:inline-flex;gap:3px;vertical-align:middle}
.vcrm-slot {display:inline-grid;place-items:center;width:20px;height:20px;border:1px dashed var(--line);border-radius:4px;color:var(--muted);font-size:.8em;font-weight:700}
.vcrm-slot.on {border:1px solid var(--accent);background:var(--accent);color:var(--panel)}
.vcrm-test {display:block;margin-bottom:3px}
.vcrm-activity {color:var(--muted)}
.vcrm-result {display:inline-block;padding:0 6px;border:1px solid var(--line);border-radius:9px;font-size:.85em;background:var(--panel);color:var(--text)}
.vcrm-result-passed {background:var(--add);border-color:var(--addStrong)}
.vcrm-result-failed {background:var(--remove);border-color:var(--removeStrong)}
.vcrm-result-blocked {background:var(--changed)}
.vcrm-result-none {border-style:dashed;color:var(--muted)}
.trace-row-marker {position:absolute;inset-block-start:5px;inset-inline-end:4px;width:5px;height:5px;border-radius:50%;background:var(--accent)}
#trace-panel {width:min(380px,100vw)}
#trace-panel h3 {font-size:1.05em;margin:8px 0 4px}
#trace-record {margin:8px 0;overflow-wrap:anywhere}
.trace-tabs {display:flex;gap:4px;padding:0 12px;border-bottom:1px solid var(--line);flex:none}
.trace-tabs button {border:0;border-bottom:3px solid transparent;border-radius:0;background:none;padding:8px 10px}
.trace-tabs button[aria-selected="true"] {border-bottom-color:var(--accent);font-weight:700}
.trace-tabs .has-findings {color:var(--trace-finding)}
#trace-links[hidden],#trace-findings[hidden] {display:none}
.trace-summary {border-inline-start:4px solid var(--accent);padding:2px 0 4px 10px}
.trace-summary h3 {margin:0!important}
.trace-group {color:var(--muted);font-size:.82em!important;text-transform:uppercase;letter-spacing:.05em;margin:18px 0 6px!important}
.trace-card {border:1px solid var(--line);border-radius:7px;margin-bottom:10px;overflow:hidden}
.trace-card h4 {display:flex;align-items:center;justify-content:space-between;gap:8px;min-height:34px;font-size:inherit;margin:0;padding:3px 6px 3px 10px;background:var(--bg);border-bottom:1px solid var(--line)}
.trace-card h4 button {font-weight:400;padding:2px 8px;flex:none}
.trace-card ul {list-style:none;padding:0!important;margin:0!important}
.trace-card li,.trace-card>p {padding:5px 10px;margin:0!important}
.trace-card li+li {border-top:1px solid var(--line)}
.trace-card-row {display:flex;align-items:baseline;justify-content:space-between;gap:8px}
.trace-card .trace-link {border:0;background:none;padding:0}
.trace-card .trace-link:hover {text-decoration:underline}
.trace-finding-head {justify-content:flex-start}
.trace-count {color:var(--muted);font-weight:400}
#trace-record p {margin:4px 0}
.trace-link {text-align:start;color:var(--accent);overflow-wrap:anywhere}
.trace-note {white-space:pre-wrap}
.trace-remove {min-width:24px;padding:0 6px;flex:none}
.trace-reveal {background:var(--selected);padding:6px;border-radius:4px}
#trace-issues {overflow-wrap:anywhere}
#trace-issues li.trace-finding-active {background:var(--selected);box-shadow:inset 4px 0 var(--accent)}
:root {--trace-finding:#b42318}
@media(prefers-color-scheme:dark) {:root {--trace-finding:#ff9a8f}}
.cell-wrap:has(.trace-marker) {padding-right:24px}
.cell-wrap:has(.quality-marker):has(.trace-marker) {padding-right:46px}
.trace-marker {
  position:absolute; top:-4px; right:0; width:22px; height:24px;
  border:0; padding:0; background:transparent; color:var(--trace-finding); font-weight:700;
}
.quality-marker~.trace-marker {right:22px}
#trace-picker .help-head {gap:8px}
.trace-card-actions {display:flex;flex-wrap:wrap;justify-content:flex-end;gap:4px}
#trace-test-about {border-inline-start:4px solid var(--accent);padding-inline-start:10px;margin-bottom:12px;max-height:30vh;overflow:auto}
#trace-test-about h3 {font-size:inherit;margin:0}
#trace-test-about p {margin:4px 0;white-space:pre-wrap}
#trace-test-fields fieldset {display:flex;flex-wrap:wrap;gap:4px 16px;border:1px solid var(--line);border-radius:6px;margin:0 0 10px}
#trace-test-fields fieldset label {display:block;margin:0}
#trace-query {display:block;width:100%}
#trace-picker {--dialog-width:min(1000px,calc(100vw - 24px))}
#trace-candidates button,#trace-candidates label {display:flex;align-items:baseline;gap:12px;width:100%;text-align:start;margin-top:4px}
.trace-candidate-name {flex:none;max-width:60%;overflow-wrap:anywhere}
.trace-candidate-detail {flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--muted)}
#trace-record-form label,#trace-delete-form label {display:grid;gap:3px;margin-bottom:10px}
#trace-record-form label:has(>.grow) {display:flex;flex-direction:column}
#trace-matrix {padding:14px 18px;background:var(--panel)}
.trace-matrix-actions {display:flex;gap:6px;margin-bottom:10px}
.trace-matrix-scroll {overflow:auto}
#trace-matrix-table {table-layout:auto;border-collapse:collapse;min-width:0;width:100%;border:1px solid var(--line)}
#trace-matrix-table caption {position:static;clip:auto;text-align:left;font-weight:700;padding:0 0 6px}
#trace-matrix-table th,#trace-matrix-table td {border:1px solid var(--line);padding:4px 8px}
#trace-matrix-table thead th {position:static;height:auto;text-align:center}
#trace-matrix-table thead th[rowspan] {text-align:left}
#trace-matrix-table tbody th,#trace-matrix-table tfoot th {text-align:left;background:var(--panel);color:var(--text);font-weight:600}
#trace-matrix-table tfoot {font-weight:600;background:var(--bg)}
#trace-matrix-table .vcrm-mark {text-align:center;font-weight:700}
#trace-matrix-table .vcrm-extra {font-weight:400;color:var(--muted);font-size:.85em}
#trace-matrix-table th,#trace-matrix-table td:last-child {overflow-wrap:normal;white-space:nowrap}
#trace-matrix-table .vcrm-mark {width:2.4em;min-width:2.4em;padding-inline:2px}
#trace-matrix-table abbr {text-decoration:none;cursor:help}
#trace-matrix-table .vcrm-nowrap {white-space:nowrap}
.vcrm-legend {display:flex;flex-wrap:wrap;gap:2px 18px;font-weight:400;color:var(--muted);margin-top:3px}
#trace-matrix-table tbody td:nth-child(2) {min-width:12rem;width:100%}
#trace-matrix[hidden],#trace-controls[hidden],#trace-view-mode[hidden],#trace-systems[hidden],#trace-gates[hidden],#trace-scope[hidden],#trace-glossary-kind[hidden],.trace-actions[hidden],#trace-record-form label[hidden],#trace-delete-form label[hidden] {display:none}
"""
    + f"@media {PANEL_DOCKS} {{body:has(#trace-panel:not([hidden])) .page {{margin-right:380px}}}}\n"
    + """@media screen and (max-width:650px) {#trace-systems {grid-template-columns:1fr}}
@page matrix {size:landscape}
@media print {
  body:has(#trace-matrix:not([hidden])) {page:matrix}
  body:has(#trace-matrix:not([hidden])),body:has(#trace-matrix:not([hidden])) .page {background:#fff}
  body:has(#trace-matrix:not([hidden])) .print-details,body:has(#trace-matrix:not([hidden])) .mode-badge,.trace-matrix-actions {display:none}
  body:has(#trace-matrix:not([hidden])) .report-identity h1 {color:#000}
  #trace-matrix {padding:0;background:none}
  .trace-matrix-scroll {overflow:visible}
  #trace-matrix-table {color:#000;width:100%}
  #trace-matrix-table caption,.vcrm-legend {color:#000}
  #trace-matrix-table th,#trace-matrix-table td {border:1px solid #000;font-size:8.5pt;padding:2px 4px}
  #trace-matrix-table thead th,#trace-matrix-table tbody th,#trace-matrix-table tfoot th {background:none;color:#000}
  #trace-matrix-table td:last-child {white-space:normal}
  #trace-matrix-table tbody td:nth-child(2) {min-width:0}
  #trace-matrix-table thead {display:table-header-group}
  #trace-matrix-table tfoot {display:table-row-group}
  #trace-matrix-table tr {break-inside:avoid}
}
@media print {#trace-workspace,#trace-panel,.trace-row-marker,.trace-marker,#trace-system-edit,#trace-system-add,.trace-actions {display:none}}
"""
    + GRAPH_CSS
)
