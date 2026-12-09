from __future__ import annotations

import unittest

from reqtable.glossary import GLOSSARY_MODEL_JS, GLOSSARY_UI_JS
from review_js_support import NEEDS_NODE, js_function, run_node

PRELUDE = (
    GLOSSARY_MODEL_JS
    + js_function("createGlossaryPopover", GLOSSARY_UI_JS)
    + r"""
const traceIds=value=>String(value??"").split(/[,;\s]+/).filter(Boolean);
const NodeFilter={SHOW_TEXT:4,FILTER_ACCEPT:1,FILTER_REJECT:2};
const element=(tag,props={})=>({tag,children:[],listeners:{},attrs:{},
  addEventListener(name,fn){this.listeners[name]=fn;},setAttribute(k,v){this.attrs[k]=v;},append(...a){this.children.push(...a);},
  replaceChildren(){this.children=[];},...props});
const $=()=>element("x",{id:"popup"});
const anchoredPopover=()=>({open(){},close(){}});
const textNode=(data,ancestors=[])=>{const node={data,replacedWith:null,
  parentElement:{closest:selector=>ancestors.some(a=>selector.split(",").includes(a))?{}:null},
  replaceWith(fragment){this.replacedWith=fragment;}};return node;};
const document={createElement:tag=>element(tag),createDocumentFragment:()=>element("fragment"),
  createTreeWalker:(root,show,filter)=>{const nodes=root.texts.filter(n=>filter.acceptNode(n)===NodeFilter.FILTER_ACCEPT);let i=-1;
    return {get currentNode(){return nodes[i];},nextNode(){i++;return i<nodes.length;}};}};
const cellOf=(column,texts)=>({dataset:{column},querySelector:selector=>selector===".cell-wrap"?{texts}:null});
const rowOf=cells=>({querySelectorAll:()=>cells});
const term=(id,name,definition,extra={})=>({id,type:"Term",row:{Name:name,Definition:definition,Aliases:"",...extra},outgoing:new Map()});
const glossary=buildGlossary([term("T1","Safe Markdown","A subset."),term("T2","SRS","Spec.")],()=>{});
const popover=createGlossaryPopover(()=>{});
const buttons=node=>node.replacedWith?.children.filter(c=>c.tag==="button")??[];
"""
)


def run(code: str) -> str:
    return run_node(PRELUDE + code)


@NEEDS_NODE
class GlossaryDecorationTests(unittest.TestCase):
    def test_registered_spellings_in_requirement_prose_become_buttons(self) -> None:
        run(r"""
const prose=textNode("The Safe Markdown subset and SRS apply.");
popover.decorate(glossary,[rowOf([cellOf("Requirement",[prose])])]);
const found=buttons(prose);
assert.deepEqual(found.map(b=>b.textContent),["Safe Markdown","SRS"]);
assert.equal(found[0].className,"glossary-link");
assert.equal(found[0].attrs["aria-haspopup"],"dialog");
assert.deepEqual(prose.replacedWith.children.filter(c=>typeof c==="string"),["The "," subset and "," apply."]);
""")

    def test_only_prose_columns_are_decorated(self) -> None:
        run(r"""
const nodes=["Requirement","Acceptance Criteria","Rationale","Priority","Name"].map(()=>textNode("SRS"));
popover.decorate(glossary,[rowOf(["Requirement","Acceptance Criteria","Rationale","Priority","Name"].map((c,i)=>cellOf(c,[nodes[i]])))]);
assert.deepEqual(nodes.map(n=>n.replacedWith!==null),[true,true,true,false,false]);
""")

    def test_links_code_and_other_controls_are_excluded(self) -> None:
        run(r"""
const excluded=["a","code","pre","button",".empty-value",".missing",".pane-label"].map(c=>textNode("SRS",[c]));
const plain=textNode("SRS");
popover.decorate(glossary,[rowOf([cellOf("Requirement",[...excluded,plain])])]);
assert.deepEqual(excluded.map(n=>n.replacedWith),excluded.map(()=>null));
assert.equal(buttons(plain).length,1);
""")

    def test_urls_and_email_addresses_are_not_matched(self) -> None:
        run(r"""
for(const text of ["https://example.test/SRS/page","www.SRS.example","mailto:SRS@x.test","SRS@example.test","write to SRS@example.test"]){
  assert.deepEqual(glossary.matches(text).map(m=>m.text),[],text);
}
assert.deepEqual(glossary.matches("see https://x.test/a and SRS").map(m=>m.text),["SRS"]);
assert.deepEqual(glossary.matches("SRSs xSRS SRS-1 (SRS)").map(m=>m.start),[10,17]);
""")

    def test_decoration_is_skipped_when_no_term_is_eligible(self) -> None:
        run(r"""
const none=buildGlossary([],()=>{});
const prose=textNode("SRS");
popover.decorate(none,[rowOf([cellOf("Requirement",[prose])])]);
assert.equal(none.enabled,false);
assert.equal(prose.replacedWith,null);
""")


if __name__ == "__main__":
    unittest.main()
