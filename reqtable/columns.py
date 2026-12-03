"""Column widths and order in the report: fitting columns to the window, and moving them."""

COLUMN_MODEL_JS = r"""
// Short columns get all they ask for. The columns that ask for more share what is left, each at least its minimum.
function fitWidths(columns,available){
  const widths=columns.map(({min})=>min),open=new Set(columns.keys());
  let spare=available-widths.reduce((sum,width)=>sum+width,0);
  while(spare>0.5&&open.size){
    const lowest=Math.min(...[...open].map(i=>widths[i])),level=[...open].filter(i=>widths[i]-lowest<0.5);
    const above=Math.min(...[...open].filter(i=>!level.includes(i)).map(i=>widths[i]),...level.map(i=>columns[i].ideal));
    const step=Math.min(Math.max(above-lowest,0),spare/level.length);
    for(const i of level){
      widths[i]+=step;
      if(widths[i]>=columns[i].ideal-0.5)open.delete(i);
    }
    spare-=step*level.length;
  }
  return widths;
}
function orderColumnNames(names,order){
  if(!order)return names;
  const listed=order.filter(name=>names.includes(name));
  return [...listed,...names.filter(name=>!listed.includes(name))];
}
// `first` stays where it is, and nothing moves in front of it.
function moveColumnName(names,name,target,after,first){
  if(name===target||name===first)return names;
  const rest=names.filter(item=>item!==name);
  let at=rest.indexOf(target)+(after?1:0);
  if(rest[0]===first)at=Math.max(1,at);
  rest.splice(at,0,name);
  return rest;
}
"""

COLUMN_UI_JS = r"""
const measureContext=document.createElement("canvas").getContext("2d");
const CELL_SLACK=24,GRIP_SLACK=24,MIN_COLUMN=70,MAX_AUTO_COLUMN=640;
function measureColumn(column){
  const cell=tableBody.querySelector("[data-grid-cell]")??table;
  const style=getComputedStyle(cell),head=getComputedStyle(headRow.querySelector("th")??table);
  const width=text=>measureContext.measureText(text).width;
  measureContext.font=`700 ${head.fontSize} ${head.fontFamily}`;
  const label=width(columnLabel(column))+42;
  measureContext.font=`${style.fontSize} ${style.fontFamily}`;
  const slack=CELL_SLACK+(column===data.meta.idColumn&&developMode()?GRIP_SLACK:0);
  const lines=[],words=[];
  for(const row of grid.display.slice(0,1000)){
    if(row.id==="")continue;
    const shown=trace?.cellDisplay(row.id,column),text=shown?shown.replace(/<[^>]*>/g," ").trim():String(valueFor(row,column));
    for(const line of text.split("\n")){
      if(!line.trim())continue;
      lines.push(width(line));
      words.push(Math.max(...line.split(/\s+/).map(word=>width(word))));
    }
  }
  const percentile=values=>values.sort((a,b)=>a-b)[Math.floor((values.length-1)*.95)]??0;
  const ideal=Math.max(MIN_COLUMN,label,percentile(lines)+slack);
  return {min:Math.min(ideal,Math.max(MIN_COLUMN,label,Math.min(260,percentile(words)+slack))),ideal};
}
function autoSizeColumn(column){
  freezeColumnWidths();
  const {ideal}=measureColumn(column);
  setColumnWidth(column,Math.ceil(Math.min(MAX_AUTO_COLUMN,ideal)));
  renderLayout();
}
function autoFitColumns(){
  const columns=visibleColumns().map(({name})=>name);
  const available=$(".table-wrap").clientWidth-(diffActive()?118:0);
  const widths=fitWidths(columns.map(measureColumn),available);
  columns.forEach((name,i)=>setColumnWidth(name,Math.floor(widths[i])));
  renderLayout();
}
$("#auto-fit-columns").addEventListener("click",()=>{closeHeaderPopups();autoFitColumns();});

function columnViewKey(){return trace?trace.columnView():"table";}
function moveColumn(name,target,after){
  if(state.editingCell)return;
  const names=availableColumns().map(column=>column.name);
  const moved=moveColumnName(names,name,target,after,data.meta.idColumn);
  if(moved.join("\0")===names.join("\0"))return;
  const focused=visibleColumns()[state.focus.column]?.name;
  columnOrders.set(columnViewKey(),moved);
  rangeSelection=null;
  state.focus.column=Math.max(0,visibleColumns().findIndex(column=>column.name===focused));
  render();
}
function headerButton(name){return [...headRow.querySelectorAll("[data-sort]")].find(button=>button.dataset.sort===name);}
headRow.addEventListener("keydown",event=>{
  const button=event.target.closest("[data-sort]"),step={ArrowLeft:-1,ArrowRight:1}[event.key];
  if(!button||!step||!event.shiftKey||event.altKey||event.metaKey)return;
  event.preventDefault();
  event.stopPropagation();
  const name=button.dataset.sort;
  if(event.ctrlKey){
    const shown=visibleColumns().map(column=>column.name),target=shown[shown.indexOf(name)+step];
    if(target)moveColumn(name,target,step>0);
    headerButton(name)?.focus();
  }else{
    freezeColumnWidths();
    const width=button.closest("th").getBoundingClientRect().width;
    setColumnWidth(name,Math.max(MIN_COLUMN,width+step*16));
    renderLayout();
  }
});
let headerDrag=null;
function headerDrop(event){
  const over=document.elementFromPoint(event.clientX,event.clientY)?.closest("th[data-header-column]");
  if(!over||!headRow.contains(over))return null;
  const box=over.getBoundingClientRect();
  return {over,after:event.clientX>box.left+box.width/2};
}
function paintHeaderDrop(drop){
  for(const cell of headRow.querySelectorAll(".drop-before,.drop-after"))cell.classList.remove("drop-before","drop-after");
  if(drop)drop.over.classList.add(drop.after?"drop-after":"drop-before");
}
headRow.addEventListener("pointerdown",event=>{
  const button=event.target.closest("[data-sort]");
  if(!button||event.button!==0||event.pointerType==="touch"||button.dataset.sort===data.meta.idColumn)return;
  headerDrag={id:event.pointerId,name:button.dataset.sort,x:event.clientX,moved:false};
});
document.addEventListener("pointermove",event=>{
  if(headerDrag?.id!==event.pointerId)return;
  if(!headerDrag.moved&&Math.abs(event.clientX-headerDrag.x)<6)return;
  headerDrag.moved=true;
  headRow.classList.add("moving-column");
  paintHeaderDrop(headerDrop(event));
});
function finishHeaderDrag(event){
  if(headerDrag?.id!==event.pointerId)return;
  const {name,moved}=headerDrag,drop=moved&&event.type==="pointerup"?headerDrop(event):null;
  headerDrag=null;
  headRow.classList.remove("moving-column");
  paintHeaderDrop(null);
  if(moved){suppressClick=true;setTimeout(()=>{suppressClick=false;});}
  if(drop)moveColumn(name,drop.over.dataset.headerColumn,drop.after);
}
for(const type of ["pointerup","pointercancel"])document.addEventListener(type,finishHeaderDrag);

function selectColumn(){
  const last=grid.display.findLastIndex(row=>row.id!=="");
  if(last<0||state.editingCell)return;
  const {column}=state.focus;
  clearPickedRows();
  rangeSelection={anchor:{row:0,column},extent:{row:last,column},wholeRows:false};
  paintSelection();
}
$("#select-column").addEventListener("click",()=>{focusGridCell(state.focus.row,state.focus.column);selectColumn();});
"""
