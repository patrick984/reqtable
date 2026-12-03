"""Allowed values for table columns, defined by Value and Field records."""

VALUE_COLUMNS = ("Field", "Multiple", "Values from")

VALUE_MODEL_JS = r"""
function valueFieldNames(headers,idColumn){
  return {headers:new Set(headers),reserved:new Set([...Object.keys(traceFields),"Type","Field","Multiple","Values from",idColumn])};
}
function valueColumnProblem(name,names){
  if(!name)return null;
  if(names.reserved.has(name))return `“${name}” is a reserved column and cannot have defined values.`;
  if(!names.headers.has(name))return `There is no “${name}” column.`;
  return null;
}
function valueGroups(records,key){
  const groups=new Map();
  for(const record of records){
    const name=key(record);
    if(!name)continue;
    const group=groups.get(name)??[];
    group.push(record);
    groups.set(name,group);
  }
  return groups;
}
function valueSourceProblem(type){
  if(type==="Value"||type==="Field")return `“${type}” records cannot be a source of values. Define Value records instead.`;
  return recordTypes.includes(type)?null:`Unknown record type “${type}”.`;
}
function sourceMembers(all,source){
  const records=all.filter(record=>record.type===source),ids=new Map(records.map(record=>[record.id,record])),names=new Map();
  for(const record of records){
    const name=record.row.Name?.trim()??"";
    if(name)names.set(name,[...(names.get(name)??[]),record]);
  }
  return {records,ids,names};
}
function sourceProblem(rule,field,part){
  const {source}=rule;
  if(rule.ids.has(part))return null;
  const named=rule.names.get(part);
  if(named?.length>1)return `“${part}” is the name of more than one ${source}: ${named.map(record=>record.id).join(", ")}. Use an ID.`;
  if(named)return null;
  const key=part.toLowerCase();
  const exact=[...rule.ids.keys()].find(id=>id.toLowerCase()===key)??[...rule.names.keys()].find(name=>name.toLowerCase()===key);
  if(exact)return `“${part}” is spelled differently from a ${source} ID or name; use “${exact}”.`;
  return `“${part}” is not a ${source} ID or name.`+(!rule.multiple&&part.includes(";")?` ${field} allows one value.`:"");
}
function definedProblem(rule,field,part){
  if(rule.values.has(part))return null;
  const key=part.toLowerCase();
  const replaced=rule.aliases.get(part)??[...rule.aliases].find(([alias])=>alias.toLowerCase()===key)?.[1];
  const canonical=replaced??[...rule.values.values()].find(value=>value.row.Name.trim().toLowerCase()===key);
  if(canonical){
    const spelling=replaced?"a replaced spelling":"spelled differently from the defined value";
    return `“${part}” is ${spelling}; use “${canonical.row.Name.trim()}”.`;
  }
  return `“${part}” is not a defined ${field} value.`+(!rule.multiple&&part.includes(";")?` ${field} allows one value.`:"");
}
function buildValueRules(records,headers,idColumn,checks,issue){
  const names=valueFieldNames(headers,idColumn),rules=new Map();
  const all=[...records],fieldRecords=all.filter(record=>record.type==="Field");
  const column=record=>record.row.Field?.trim()??"";
  const target=record=>record.row.Name?.trim()??"";
  for(const [name,group] of valueGroups(fieldRecords,target)){
    const problem=valueColumnProblem(name,names);
    if(problem){
      for(const {id} of group)issue(id,"Name",problem);
      continue;
    }
    if(group.length>1)for(const {id} of group)issue(id,"Name",`Another Field record describes ${name}.`);
    const multiple=group[0].row.Multiple?.trim().toLowerCase()==="yes";
    const from=group[0].row["Values from"]?.trim()??"";
    rules.set(name,{field:group[0],multiple,source:from&&!valueSourceProblem(from)?from:null,
      records:[],ids:new Map(),names:new Map(),values:new Map(),aliases:new Map()});
  }
  for(const record of fieldRecords){
    const {id,row}=record,multiple=row.Multiple?.trim()??"";
    if(!target(record))issue(id,"Name","Enter the column this record describes.");
    if(!row.Definition?.trim())issue(id,"Definition","Describe this column.");
    if(multiple&&!/^(?:yes|no)$/i.test(multiple))issue(id,"Multiple","Enter Yes or No.");
    const from=row["Values from"]?.trim()??"",problem=from&&valueSourceProblem(from);
    if(problem)issue(id,"Values from",problem);
  }
  const valueRecords=all.filter(record=>record.type==="Value");
  for(const record of valueRecords){
    const {id,row}=record,name=target(record),field=column(record);
    if(!field)issue(id,"Field","Enter the column this value belongs to.");
    else{
      const problem=valueColumnProblem(field,names);
      if(problem)issue(id,"Field",problem);
    }
    if(!name)issue(id,"Name","Enter the allowed value.");
    if(!row.Definition?.trim())issue(id,"Definition","Explain what this value means.");
  }
  for(const [field,group] of valueGroups(valueRecords,column)){
    if(valueColumnProblem(field,names))continue;
    const rule=rules.get(field)??{field:null,multiple:false,source:null,records:[],ids:new Map(),names:new Map(),values:new Map(),aliases:new Map()};
    rules.set(field,rule);
    const claims=new Map();
    for(const record of group){
      const name=target(record);
      if(!name)continue;
      const key=name.toLowerCase(),owner=claims.get(key);
      if(owner&&owner!==record){
        issue(record.id,"Name",`Another ${field} value is named “${name}”.`);
        continue;
      }
      claims.set(key,record);
      rule.values.set(name,record);
    }
    for(const record of group){
      if(!target(record))continue;
      for(const alias of traceIds(record.row.Aliases)){
        const key=alias.toLowerCase(),owner=claims.get(key);
        if(owner&&owner!==record){
          issue(record.id,"Aliases",`“${alias}” is already a ${field} value name or alias.`);
          continue;
        }
        if(!owner){
          claims.set(key,record);
          rule.aliases.set(alias,record);
        }
      }
    }
  }
  for(const [field,rule] of rules){
    if(rule.source&&rule.values.size){
      issue(rule.field.id,"Values from",`“${field}” has Value records, so it cannot also take its values from ${rule.source} records. Use one.`);
      rule.source=null;
    }
    if(rule.source)Object.assign(rule,sourceMembers(all,rule.source));
    else if(!rule.values.size)rules.delete(field);
  }
  for(const record of all){
    if(record.type==="Value"||record.type==="Field")continue;
    for(const [field,rule] of rules){
      const cell=record.row[field]?.trim()??"";
      if(!cell)continue;
      const parts=rule.multiple?traceIds(cell):[cell],seen=new Set();
      for(const part of parts){
        const key=part.toLowerCase();
        if(seen.has(key))issue(record.id,field,`“${part}” is listed more than once.`);
        seen.add(key);
        let problem=rule.source?sourceProblem(rule,field,part):definedProblem(rule,field,part);
        if(checks.isWord(part)){
          if(parts.length>1)problem=checks.mixedMessage(part);
          else if(checks.accepts(record.row,field,part)){if(checks.isAdvisory(record.row))problem=null;}
          else if(problem)problem=checks.unansweredMessage(part);
        }
        if(problem)issue(record.id,field,problem);
      }
    }
  }
  return rules;
}
"""

VALUE_EDIT_JS = r"""
const BOOLEAN_COLUMNS=new Map([["Auto Link","Term"],["Multiple","Field"]]);
function booleanApplies(column,type){return type!==undefined&&BOOLEAN_COLUMNS.get(column)===type;}
function booleanOn(value){return String(value??"").trim().toLowerCase()==="yes";}
function booleanToggle(value){return booleanOn(value)?"":"Yes";}
function observedSuggestions(rows,column){
  const values=new Set();
  for(const row of rows){
    const value=String(row[column]??"").trimEnd();
    if(!value)continue;
    if(value.length>60||value.includes("\n"))return [];
    values.add(value);
    if(values.size>50)return [];
  }
  return [...values].sort((a,b)=>a.localeCompare(b)).map(value=>({value,detail:""}));
}
function suggestionSource(rule,rows,column){
  if(!rule){
    return {items:observedSuggestions(rows,column),defined:false,multiple:false};
  }
  const items=rule.source
    ?rule.records.map(record=>{
      const name=String(record.row.Name??"").trim();
      return {value:record.id,detail:name,name};
    })
    :[...rule.values].map(([value,record])=>({value,detail:String(record.row.Definition??"").trim()}));
  return {items,defined:true,multiple:rule.multiple};
}
function valueSegments(text){
  return text.split(";").map(piece=>({text:piece.trim()}));
}
function segmentIndex(text,caret){
  return text.slice(0,caret).split(";").length-1;
}
function matchSuggestions(source,text,caret){
  let query=text,taken=new Set();
  if(source.multiple){
    const segments=valueSegments(text),at=segmentIndex(text,caret);
    query=segments[at].text;
    taken=new Set(segments.filter((_,i)=>i!==at).map(segment=>segment.text.toLocaleLowerCase()).filter(Boolean));
  }
  const needle=query.toLocaleLowerCase();
  const spellings=item=>[item.value,item.name].filter(Boolean).map(text=>text.toLocaleLowerCase());
  const open=source.items.filter(item=>item.value!==query&&!spellings(item).some(text=>taken.has(text)));
  const prefix=open.filter(item=>spellings(item).some(text=>text.startsWith(needle)));
  if(!source.defined)return prefix;
  return [...prefix,...open.filter(item=>!prefix.includes(item)&&spellings(item).some(text=>text.includes(needle)))];
}
function chooseSuggestion(source,text,caret,value){
  if(!source.multiple)return {text:value,caret:value.length,commit:true};
  const parts=text.split(";").map(part=>part.trim());
  parts[segmentIndex(text,caret)]=value;
  const next=parts.filter(Boolean).join("; ");
  return {text:next,caret:next.length,commit:false};
}
"""

VALUE_RENAME_JS = r"""
function valueSlug(text){
  return text.toUpperCase().replace(/[^A-Z0-9]+/g,"-").replace(/^-+|-+$/g,"");
}
function valueRecordId(field,name,taken){
  const base=`VAL-${valueSlug(field)||"FIELD"}-${valueSlug(name)||"VALUE"}`;
  let id=base;
  for(let n=2;taken.has(id);n++)id=`${base}-${n}`;
  return id;
}
function renameValueUses(rows,column,multiple,oldName,newName){
  const changes=[];
  for(const row of rows){
    const type=String(row.Type??"").trim();
    if(type==="Value"||type==="Field")continue;
    const cell=String(row[column]??"");
    const parts=multiple?cell.split(";").map(part=>part.trim()):[cell.trim()];
    if(!parts.includes(oldName))continue;
    changes.push({row,value:parts.map(part=>part===oldName?newName:part).filter(Boolean).join("; ")});
  }
  return changes;
}
function renameRecordUses(rows,rules,type,oldId,newId){
  const changes=[];
  for(const [column,rule] of rules){
    if(rule.source!==type)continue;
    for(const row of rows){
      const rowType=String(row.Type??"").trim();
      if(rowType==="Value"||rowType==="Field")continue;
      const parts=(rule.multiple?String(row[column]??"").split(";"):[String(row[column]??"")]);
      if(!parts.some(part=>part.trim()===oldId))continue;
      const renamed=parts.map(part=>part.trim()===oldId?part.replace(oldId,()=>newId):part);
      const first=renamed.findIndex(part=>part.trim()===newId);
      changes.push({row,field:column,value:renamed.filter((part,i)=>part.trim()!==newId||i===first).join(";").trim()});
    }
  }
  return changes;
}
"""

VALUE_EDIT_JS += VALUE_RENAME_JS
