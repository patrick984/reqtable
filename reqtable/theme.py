"""The look shared by the HTML reports and the point-and-click GUI.

TOKENS defines the palette, light and dark. BASE styles the page, form controls and
focus ring from those tokens. DIALOG and DIALOG_JS size dialogs and let people resize them. Pages add their own layout on top.
"""

TOKENS = r"""
:root{color-scheme:light dark;--bg:#f7f8fa;--panel:#fff;--text:#202124;--muted:#5f6368;--placeholder:#9aa0a6;--line:#d9dde3;--border:#858c96;--head:#2f3542;--headText:#fff;--accent:#0969da;--accentText:#fff;--comment:#cf222e;--selected:#dbeafe;--add:#dafbe1;--addStrong:#aceebb;--remove:#ffebe9;--removeStrong:#ffcecb;--changed:#fff8c5;--shadow:0 4px 18px #0002;--ok:#1a7f37;--danger:#a62327;--warn:#b54708}
@media(prefers-color-scheme:dark){:root{--bg:#16181d;--panel:#22252b;--text:#e6e8eb;--muted:#a8adb7;--placeholder:#7d8590;--line:#454a53;--border:#6b727d;--head:#303640;--headText:#fff;--accent:#6da9ff;--accentText:#0d1117;--comment:#ff7b72;--selected:#263b5c;--add:#173c25;--addStrong:#285c38;--remove:#4a2022;--removeStrong:#6b3033;--changed:#453f18;--shadow:0 5px 22px #0008;--ok:#56d364;--danger:#ff7b72;--warn:#f0883e}}
"""

BASE = r"""
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:14px/1.45 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}button,input,select,textarea{font:inherit;color:var(--text);background:var(--panel)}button{cursor:pointer}.control,button,input,select,textarea{border:1px solid var(--border);border-radius:5px;padding:5px 8px}button:hover{border-color:var(--accent)}button:disabled{opacity:.5;cursor:not-allowed}button:focus-visible,summary:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible{outline:3px solid color-mix(in srgb,var(--accent),transparent 55%);outline-offset:-1px}.primary{background:var(--accent);color:var(--accentText);border-color:var(--accent)}kbd{border:1px solid var(--line);border-bottom-width:2px;border-radius:4px;padding:1px 5px;background:var(--bg)}
select{appearance:none;-webkit-appearance:none;padding-right:28px;background-image:linear-gradient(45deg,transparent 50%,var(--muted) 50%),linear-gradient(135deg,var(--muted) 50%,transparent 50%);background-position:calc(100% - 15px) 50%,calc(100% - 10px) 50%;background-size:5px 5px;background-repeat:no-repeat}
svg.icon{display:block;flex:none;width:10px;height:10px;margin-block:calc((1lh - 10px)/2);fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round;pointer-events:none}button:has(>svg.icon):not([hidden]){display:inline-flex;align-items:center;justify-content:center}
"""

ICONS = {
    "__ICON_X__": "M3 3l6 6M9 3l-6 6",
    "__ICON_PLUS__": "M6 2.5v7M2.5 6h7",
    "__ICON_CHECK__": "M2.5 6.5l2.5 2.5 4.5-5",
    "__ICON_UP__": "M6 9.5v-7M3 5.5l3-3 3 3",
    "__ICON_DOWN__": "M6 2.5v7M3 6.5l3 3 3-3",
    "__ICON_BACK__": "M9.5 6h-7M5.5 3l-3 3 3 3",
    "__ICON_EXPANDED__": "M3 4.5l3 3 3-3",
    "__ICON_COLLAPSED__": "M4.5 3l3 3-3 3",
    "__ICON_MORE__": "M2.5 6h.01M6 6h.01M9.5 6h.01",
}


def with_icons(text: str) -> str:
    """Replace each icon placeholder with its SVG, drawn in the button's text color and centered whatever the font."""
    for name, path in ICONS.items():
        svg = f"<svg class='icon' viewBox='0 0 12 12' aria-hidden='true' focusable='false'><path d='{path}'/></svg>"
        text = text.replace(name, svg)
    return text


DIALOG = r"""
dialog.sized{width:var(--dialog-width,min(720px,calc(100vw - 24px)));height:var(--dialog-height,fit-content);min-width:min(320px,calc(100vw - 24px));min-height:min(120px,calc(100vh - 24px));max-width:calc(100vw - 24px);max-height:calc(100vh - 24px);padding:0;overflow:hidden;resize:both}
dialog.sized[open]{display:flex;flex-direction:column}
dialog.sized>form,dialog.sized>.dlg{display:flex;flex-direction:column;flex:1;min-height:0}
dialog.sized .help-body:has(.grow){display:flex;flex-direction:column}
dialog.sized .help-body:has(.grow)>button{align-self:flex-start}
dialog.sized .help-body>:has(>.grow),dialog.sized .grow{flex:1 0 auto}
"""

# A centred dialog grows both ways, so its corner would run from the pointer. Pin it where it is first.
# The marked text box and the dialog share the height: dragging either one resizes both.
DIALOG_JS = r"""
for(const dialog of document.querySelectorAll("dialog.sized")){
  const pin=box=>Object.assign(dialog.style,{margin:"0",left:`${box.left}px`,top:`${box.top}px`,
    maxWidth:`${innerWidth-box.left-8}px`,maxHeight:`${innerHeight-box.top-8}px`});
  dialog.addEventListener("pointerdown",event=>{
    const box=dialog.getBoundingClientRect();
    if(event.target.matches(".grow")){
      pin(box);
      event.target.style.height=getComputedStyle(event.target).height;
      dialog.style.removeProperty("height");
      return;
    }
    if(event.target!==dialog)return;
    if(event.clientX>box.right||event.clientY>box.bottom||event.clientX<box.left||event.clientY<box.top)return;
    pin(box);
    dialog.style.height=`${box.height}px`;
    for(const area of dialog.querySelectorAll(".grow"))area.style.removeProperty("height");
  });
  dialog.addEventListener("close",()=>dialog.removeAttribute("style"));
  addEventListener("resize",()=>dialog.removeAttribute("style"));
}
"""
