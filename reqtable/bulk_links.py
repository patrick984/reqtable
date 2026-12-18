"""Setting one kind of link on several selected records at once."""

BULK_LINKS_MODEL_JS = r"""
function bulkLinkFields(records){
  return Object.keys(traceFields).filter(field=>records.length&&records.every(record=>traceFields[field].from.includes(record.type)));
}
function bulkLinkTargets(records,field,mode,all){
  if(mode==="remove"){
    const used=new Set(records.flatMap(record=>traceIds(record.row[field])));
    return [...used].map(id=>({id,record:all.get(id)??null}));
  }
  // A target one selected record already leads to is left out for all of them: two links that are safe alone can form a loop together.
  const selected=new Set(records),loops=new Set(records.flatMap(record=>[...traceLoopTargets(record,field)]));
  return [...all.values()].filter(target=>!target.id.includes(";")
      &&records.every(record=>traceTargetTypes(field,record.type).includes(target.type))
      &&!selected.has(target)
      &&!loops.has(target))
    .map(record=>({id:record.id,record}));
}
function bulkLinkChanges(records,field,mode,ids,all,isWord){
  const changes=[];
  for(const record of records){
    const current=traceIds(record.row[field]);
    const next=mode==="replace"?ids
      :mode==="remove"?current.filter(id=>!ids.includes(id))
      :chosenLinks([...current,...ids.filter(id=>!current.includes(id))],all,isWord);
    if(next.join("; ")!==current.join("; "))changes.push({row:record.row,value:next.join("; ")});
  }
  return changes;
}
"""

KEEP_SELECTION_JS = r"""
function renderKeepingSelection(){
  const ids=selectedRowIds(),range=rangeSelection,picked=pickedRows.size>0;
  render();
  if(range){
    rangeSelection=range;
    // A sort or filter on the edited column can move rows out of the range.
    const now=selectedRowIds();
    if(now.length===ids.length&&now.every((id,index)=>id===ids[index]))return;
    rangeSelection=null;
  }
  if(!range&&!picked)return;
  const shown=new Set(grid.display.map(row=>row.id));
  for(const id of ids)if(shown.has(id))pickedRows.add(id);
}
"""

BULK_LINKS_UI_JS = (
    KEEP_SELECTION_JS
    + r"""
const bulkDialog=$("#bulk-links"),bulkButton=$("#set-links");
let bulk=null;
function syncBulkLinks(){
  bulkButton.disabled=!developMode()||!!state.editingCell||!bulkLinkFields(selectedRecords()).length;
}
function selectedRecords(){
  const records=trace.records();
  return selectedRowIds().map(id=>records.get(id)).filter(Boolean);
}
function openBulkLinks(){
  const records=selectedRecords(),fields=bulkLinkFields(records);
  if(!developMode()||state.editingCell||!fields.length)return;
  bulk={records,chosen:new Set()};
  $("#bulk-links-title").textContent=`Set links of ${records.length} ${records.length===1?"record":"records"}`;
  $("#bulk-links-field").replaceChildren(...fields.map(field=>new Option(traceLinkLabels[field][0]===field?field:`${traceLinkLabels[field][0]} (${field})`,field)));
  const column=visibleColumns()[state.focus.column]?.name;
  if(fields.includes(column))$("#bulk-links-field").value=column;
  else if(fields.includes("Allocated to"))$("#bulk-links-field").value="Allocated to";
  $("#bulk-links-query").value="";
  paintBulkField();
  bulkDialog.showModal();
}
const bulkField=()=>$("#bulk-links-field").value;
const bulkMode=()=>bulkDialog.querySelector('[name="bulk-mode"]:checked').value;
const bulkSingle=()=>bulkMode()!=="remove"&&!!traceFields[bulkField()].single;
function paintBulkField(){
  const add=bulkDialog.querySelector('[value="add"]'),single=!!traceFields[bulkField()].single;
  add.disabled=single;
  if(single&&add.checked)bulkDialog.querySelector('[value="replace"]').checked=true;
  bulk.chosen.clear();
  paintBulkTargets();
}
function paintBulkTargets(){
  const query=$("#bulk-links-query").value.trim().toLocaleLowerCase();
  const label=({id,record})=>record?trace.caption(record):`${id} (missing)`;
  const targets=bulkLinkTargets(bulk.records,bulkField(),bulkMode(),trace.records())
    .filter(target=>bulk.chosen.has(target.id)||label(target).toLocaleLowerCase().includes(query));
  $("#bulk-links-targets").innerHTML=targets.map(target=>`<li><label><input type="${bulkSingle()?"radio":"checkbox"}" name="bulk-target" value="${escapeHtml(target.id)}" ${bulk.chosen.has(target.id)?"checked":""}> ${escapeHtml(label(target))}</label></li>`).join("")
    ||`<li>${bulkMode()==="remove"?"The selected records have no such links.":"No eligible targets match."}</li>`;
  paintBulkSummary();
}
function pendingBulkChanges(){
  return bulk.chosen.size?bulkLinkChanges(bulk.records,bulkField(),bulkMode(),[...bulk.chosen],trace.records(),trace.checks().isWord):[];
}
function paintBulkSummary(){
  const count=pendingBulkChanges().length;
  $("#bulk-links-summary").textContent=bulk.chosen.size?`${count} of ${bulk.records.length} records will change.`:"Choose at least one record to link.";
  $("#bulk-links-apply").disabled=!count;
}
$("#bulk-links-field").addEventListener("change",paintBulkField);
$("#bulk-links-query").addEventListener("input",paintBulkTargets);
bulkDialog.addEventListener("change",event=>{
  if(event.target.name==="bulk-mode")paintBulkField();
  if(event.target.name!=="bulk-target")return;
  if(event.target.type==="radio")bulk.chosen.clear();
  if(event.target.checked)bulk.chosen.add(event.target.value);
  else bulk.chosen.delete(event.target.value);
  paintBulkSummary();
});
bulkDialog.addEventListener("keydown",event=>event.stopPropagation());
$("#bulk-links-cancel").addEventListener("click",()=>bulkDialog.close());
bulkDialog.addEventListener("close",()=>{bulk=null;$("#bulk-links-targets").replaceChildren();});
$("#bulk-links-form").addEventListener("submit",event=>{
  event.preventDefault();
  const changes=pendingBulkChanges(),field=bulkField(),id=grid.display[state.focus.row]?.id,column=visibleColumns()[state.focus.column]?.name;
  bulkDialog.close();
  if(!changes.length||!developMode()||state.editingCell)return;
  remember();
  for(const {row,value} of changes)row[field]=value;
  updateDirty();
  renderKeepingSelection();
  if(!focusRequirement(id,column,true))focusGridCell(state.focus.row,state.focus.column,true);
  paintSelection();
  paintPickedRows();
  $("#save-status").textContent=`Changed ${field} of ${changes.length} ${changes.length===1?"record":"records"}`;
});
bulkButton.addEventListener("click",openBulkLinks);
$("#edit-menu").addEventListener("toggle",syncBulkLinks);
"""
)

BULK_LINKS_HTML = """
<dialog id="bulk-links" class="help-dialog sized" aria-labelledby="bulk-links-title">
  <form id="bulk-links-form">
    <div class="help-head"><h2 id="bulk-links-title">Set links</h2><button type="button" id="bulk-links-cancel">Cancel</button></div>
    <div class="help-body">
      <label>Link <select id="bulk-links-field"></select></label>
      <div class="bulk-modes" role="radiogroup" aria-label="Change">
        <label><input type="radio" name="bulk-mode" value="add" checked> Add</label>
        <label><input type="radio" name="bulk-mode" value="replace"> Replace all</label>
        <label><input type="radio" name="bulk-mode" value="remove"> Remove</label>
      </div>
      <label>Search by ID, name or text <input type="search" id="bulk-links-query"></label>
      <ul id="bulk-links-targets" aria-label="Records to link"></ul>
    </div>
    <div class="bulk-foot"><span id="bulk-links-summary" role="status"></span><button type="submit" id="bulk-links-apply" class="primary">Apply</button></div>
  </form>
</dialog>
"""

BULK_LINKS_CSS = """
.bulk-modes{display:flex;gap:16px;margin:10px 0}
#bulk-links-query{display:block;width:100%}
#bulk-links-targets{list-style:none;padding:0;margin:8px 0 0}
#bulk-links-targets label{display:block;padding:3px 0}
.bulk-foot{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 14px;border-top:1px solid var(--line)}
"""
