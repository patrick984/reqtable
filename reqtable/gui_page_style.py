"""Styles for the GUI page. The palette and form controls come from theme, shared with the reports."""

from .theme import BASE, DIALOG, TOKENS

GUI_TOKENS = r"""
:root { --ok: #1a7f37; }
@media (prefers-color-scheme: dark) { :root { --ok: #56d364; } }
"""

STYLE = (
    TOKENS
    + BASE
    + DIALOG
    + GUI_TOKENS
    + r"""
a { color: var(--accent); }
.app { padding-bottom: 48px; }
header { display: flex; justify-content: space-between; align-items: center; gap: 8px 24px; flex-wrap: wrap; padding: 10px 24px; background: var(--panel); border-bottom: 1px solid var(--line); }
header h1 { margin: 0; font-size: 1.3rem; }
header h1 a { color: inherit; text-decoration: none; }
header p { margin: 0; color: var(--muted); max-width: 640px; }
main { max-width: 1100px; margin: 0 auto; padding: 16px 24px 0; }
main:focus { outline: none; }
main.wizard { max-width: 928px; }
.help, .note, .hint { max-width: 80ch; }
@media (min-width: 1200px) {
  main { max-width: min(1600px, 100%); }
  main.wizard { max-width: min(1600px, 100%); }
  .fields { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 28px; align-items: start; }
  .fields > .wide, .fields > details { grid-column: 1 / -1; }
  .runpage:has(#result:not(:empty)) { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 20px; align-items: start; }
  .runpage > .note { grid-column: 1 / -1; }
  .mpgrid { display: grid; grid-template-columns: 240px minmax(0, 1.6fr) minmax(280px, 1fr); gap: 16px; align-items: start; }
  .mpgrid > .mpside { position: sticky; top: 12px; max-height: calc(100vh - 24px); overflow: auto; }
  .savegrid { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 0 20px; align-items: start; }
  .savegrid > .span { grid-column: 1 / -1; }
}
.mplist button { display: block; width: 100%; text-align: left; margin: 0 0 4px; }
.mplist button[aria-current="true"] { border-color: var(--accent); background: var(--selected); }
.mplist .sub { display: block; color: var(--muted); font-size: 12px; }
.mplist .bad { color: var(--comment); }
h2 { font-size: 13px; text-transform: uppercase; letter-spacing: .06em; color: var(--muted); margin: 0 0 10px; }
h2.pagetitle { font-size: 20px; text-transform: none; letter-spacing: 0; color: var(--text); margin: 0 0 4px; }
h2.pagetitle:focus { outline: none; }
h2.section { margin: 26px 0 12px; }
h3 { margin: 0; font-size: 15px; }
h3.group { margin: 18px 0 8px; font-size: 12px; text-transform: uppercase; letter-spacing: .06em; color: var(--muted); }
.card, a.tile { background: var(--panel); border: 1px solid var(--line); border-radius: 7px; }
.card { padding: 18px; margin-bottom: 16px; }
.tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 12px; }
.jobs { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 12px; }
a.tile { display: block; padding: 14px 16px; color: var(--text); text-decoration: none; }
a.tile:hover { border-color: var(--accent); box-shadow: var(--shadow); }
a.tile .summary { display: block; color: var(--muted); font-size: 13px; margin-top: 4px; }
a.tile.job { background: var(--selected); }
a.tile.job:hover { border-color: var(--accent); }
a.tile.job .sum { display: block; color: var(--muted); font-size: 13px; margin: 4px 0 8px; }
a.tile.job ol { margin: 0; padding-left: 20px; font-size: 13px; }
.wizbar { display: flex; align-items: baseline; gap: 6px 16px; flex-wrap: wrap; margin: 8px 0 12px; }
.wizbar .task { font-weight: 600; }
.journeybar { background: var(--selected); border-radius: 7px; padding: 10px 14px; margin-bottom: 12px; }
.journeybar p { margin: 0; }
.journeybar ol { list-style: none; display: flex; flex-wrap: wrap; gap: 4px 14px; margin: 6px 0 0; padding: 0; font-size: 13px; color: var(--muted); }
.journeybar li[aria-current="step"] { color: var(--text); font-weight: 600; }
.journeybar li.done::before { content: "\2713\00a0"; color: var(--ok); }
.stepper { list-style: none; display: flex; flex-wrap: wrap; gap: 6px 18px; margin: 4px 0 14px; padding: 0; font-size: 14px; }
.stepper li { display: flex; align-items: center; gap: 6px; color: var(--muted); }
.stepper .num { display: inline-flex; align-items: center; justify-content: center; width: 22px; height: 22px; border-radius: 50%; border: 1px solid var(--line); font-size: 12px; background: var(--panel); }
.stepper li.done .num { background: var(--add); border-color: var(--ok); color: var(--ok); }
.stepper li.done a { display: inline-flex; align-items: center; gap: 6px; text-decoration: none; }
.stepper li.done a span:last-child { text-decoration: underline; }
.stepper [aria-current="step"] { color: var(--text); font-weight: 700; }
.stepper [aria-current="step"] .num { background: var(--accent); border-color: var(--accent); color: var(--accentText); }
.wizfoot { display: flex; align-items: center; justify-content: space-between; gap: 10px 16px; flex-wrap: wrap; margin: 4px 0 16px; }
.wizfoot .why { color: var(--muted); font-size: 13px; flex: 1; min-width: 160px; text-align: right; margin: 0; }
.wizfoot .go { display: flex; align-items: center; gap: 12px; flex: 1; justify-content: flex-end; flex-wrap: wrap; }
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 10px; }
.cards .opt { position: relative; display: block; margin: 0; padding: 12px 14px; border: 1px solid var(--line); border-radius: 7px; background: var(--panel); cursor: pointer; font-weight: 400; }
.cards .opt:hover { border-color: var(--accent); }
.cards .opt:has(input:checked) { border-color: var(--accent); background: var(--selected); box-shadow: inset 0 0 0 1px var(--accent); }
.cards .opt:has(input:focus-visible) { outline: 3px solid color-mix(in srgb, var(--accent), transparent 55%); outline-offset: 1px; }
.cards .opt input { position: absolute; opacity: 0; pointer-events: none; }
.cards .opt .opt-title { display: block; font-weight: 700; }
.cards .opt .opt-desc { display: block; color: var(--muted); font-size: 13px; margin-top: 2px; }
.cards.next a.opt { color: var(--text); text-decoration: none; }
.cards.next button.opt { width: 100%; text-align: left; font: inherit; color: var(--text); }
.preview { margin-top: 8px; font-size: 13px; overflow-x: auto; }
.preview table, table.grid { border-collapse: collapse; width: 100%; font-size: 13px; }
.preview th, .preview td, table.grid th, table.grid td { border: 1px solid var(--line); padding: 3px 8px; text-align: left; max-width: 220px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.preview th, table.grid th { background: var(--head); color: var(--headText); font-weight: 600; }
.preview .count { color: var(--muted); margin: 0 0 4px; } .preview .count strong { color: var(--text); }
.viewgrid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 420px), 1fr)); gap: 10px; align-items: start; }
.viewcols { border: 1px solid var(--line); border-radius: 7px; padding: 8px 12px; }
.viewcols summary { cursor: pointer; font-weight: 600; }
.viewcols ul { list-style: none; margin: 8px 0; padding: 0; }
.viewcols li { display: flex; gap: 6px; align-items: center; padding: 3px 0; border-top: 1px solid var(--line); }
.viewcols li .name { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.viewcols li select { width: auto; max-width: 45%; }
.advice { border: 1px solid var(--line); border-radius: 7px; margin: 8px 0; display: flex; flex-wrap: wrap; gap: 6px 16px; align-items: center; }
.advice input[type=text] { width: 14em; }
.advice .banner { flex-basis: 100%; }
#adv-add { width: auto; }
.viewcols .grip { cursor: grab; color: var(--muted); }
.xscroll { overflow-x: auto; }
.check { display: flex; gap: 8px; align-items: baseline; margin: 2px 0; font-weight: 400; }
.check input { width: auto; }
.check.toggle { font-weight: 600; align-items: center; }
.badge { display: inline-block; font-size: 11px; padding: 0 6px; border-radius: 99px; background: var(--panel); border: 1px solid var(--line); color: var(--muted); margin-left: 6px; }
.badge.strict { background: var(--changed); color: var(--text); }
.waiver { display: grid; grid-template-columns: minmax(120px, 1fr) minmax(160px, 2fr) auto; gap: 6px; margin: 0 0 6px; }
ul.plain { margin: 6px 0 0; padding-left: 18px; font-size: 13px; }
.banner.soft { background: var(--changed); }
.banner.fail { background: var(--remove); white-space: pre-wrap; }
.waiveoffer { margin-top: 10px; }
.waiveoffer .actions { margin-top: 6px; }
.srcrow { border: 1px solid var(--line); border-radius: 7px; padding: 10px 12px; margin: 0 0 10px; background: var(--panel); }
.srcrow .top { display: grid; grid-template-columns: minmax(0, 1fr) minmax(160px, 220px) 120px; gap: 10px; align-items: end; }
.srcrow .nm { font-weight: 600; word-break: break-word; } .srcrow .sub { color: var(--muted); font-size: 12px; }
.srcrow label.mini { font-size: 12px; margin: 0 0 2px; color: var(--muted); font-weight: 500; }
table.cols { width: 100%; margin-top: 10px; border-collapse: collapse; font-size: 14px; }
table.cols th { text-align: left; font-size: 12px; color: var(--muted); font-weight: 500; padding: 2px 6px; }
table.cols td { padding: 3px 6px; vertical-align: middle; border-top: 1px solid var(--line); }
table.cols td.src { font-family: ui-monospace, Menlo, Consolas, monospace; font-size: 13px; word-break: break-word; }
table.cols select, table.cols input { padding: 4px 6px; }
table.cols select { padding-right: 28px; }
pre.json { margin: 0; padding: 12px 14px; background: var(--head); color: var(--headText); border-radius: 6px; overflow: auto; max-height: 340px; font: 12px/1.45 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; user-select: all; }
.field { margin: 0 0 16px; } .field[hidden] { display: none; }
.field label { display: block; font-weight: 600; margin-bottom: 4px; }
.req { font-weight: 500; font-size: 12px; color: var(--accent); margin-left: 6px; }
.help { color: var(--muted); font-size: 13px; margin: 4px 0 0; }
.note { color: var(--muted); font-size: 13px; margin: 4px 0 0; }
input[type=text], input[type=number], select { width: 100%; }
.pathrow { display: flex; gap: 8px; } .pathrow input { flex: 1; min-width: 0; }
a.btn { cursor: pointer; border: 1px solid var(--border); border-radius: 5px; background: var(--panel); color: var(--text); padding: 5px 8px; text-decoration: none; display: inline-block; }
a.btn:hover { border-color: var(--accent); }
.btn:has(> svg.icon) { display: inline-flex; align-items: center; gap: 6px; }
button:hover:disabled { border-color: var(--border); }
button.primary:hover:not(:disabled), a.btn.primary:hover { filter: brightness(1.08); }
a.btn.primary { background: var(--accent); color: var(--accentText); border-color: var(--accent); }
button.small { padding: 3px 9px; font-size: 13px; }
details.more { margin: 8px 0 16px; border-top: 1px solid var(--line); padding-top: 12px; }
details.more > summary { cursor: pointer; font-weight: 600; color: var(--accent); margin-bottom: 12px; }
.tabs { display: inline-flex; border: 1px solid var(--line); border-radius: 5px; overflow: hidden; }
.tabs button { border: 0; border-radius: 0; padding: 4px 12px; font-size: 13px; }
.tabs button[aria-pressed="true"] { background: var(--accent); color: var(--accentText); }
.commandbar { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 8px; flex-wrap: wrap; }
pre.command, pre.output { margin: 0; padding: 12px 14px; background: var(--head); color: var(--headText); border-radius: 6px; overflow-x: auto; font: 13px/1.5 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; white-space: pre; user-select: all; }
pre.output { user-select: text; max-height: 320px; overflow: auto; }
.hint { color: var(--muted); }
.actions { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 14px; }
.result { margin-top: 14px; }
.banner { padding: 12px 14px; border-radius: 6px; margin-bottom: 10px; }
.banner.ok { background: var(--add); } .banner.bad { background: var(--remove); }
.banner strong { display: block; }
.banner .cli-error { display: block; margin-top: 6px; font: 600 14px ui-monospace, Menlo, Consolas, monospace; color: var(--comment); word-break: break-word; }
.banner.warn { background: var(--changed); font-size: 14px; }
.steps { list-style: none; margin: 0 0 12px; padding: 0; }
.step { border: 1px solid var(--line); border-radius: 7px; padding: 10px; margin-bottom: 8px; background: var(--panel); }
.step .head { display: flex; align-items: center; gap: 6px; }
.step .head .name { flex: 1; font-weight: 600; min-width: 0; }
.step pre { margin: 8px 0 0; padding: 8px 10px; background: var(--head); color: var(--headText); border-radius: 5px; font: 12px/1.45 ui-monospace, Menlo, Consolas, monospace; overflow-x: auto; }
.empty { color: var(--muted); }
dialog { border: 1px solid var(--line); border-radius: 7px; background: var(--panel); color: var(--text); padding: 0; box-shadow: var(--shadow); }
dialog::backdrop { background: rgba(0,0,0,.45); }
dialog#drawer { margin: 0 0 0 auto; height: 100vh; max-height: 100vh; width: min(460px, 100vw); border-radius: 0; border-width: 0 0 0 1px; resize: horizontal; overflow: hidden; direction: rtl; min-width: min(320px, 100vw); max-width: 100vw; }
dialog#picker { --dialog-width: min(860px, calc(100vw - 24px)); --dialog-height: min(640px, calc(100vh - 24px)); }
.drawer-inner { direction: ltr; padding: 16px; height: 100%; overflow: auto; }
.drawer-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 10px; }
.drawer-head h2 { margin: 0; }
.dlg { padding: 16px; display: flex; flex-direction: column; gap: 10px; }
.dlg .where { font: 13px ui-monospace, Menlo, Consolas, monospace; word-break: break-all; color: var(--muted); }
.dlg .places { display: flex; gap: 6px; flex-wrap: wrap; }
.dlg ul { list-style: none; margin: 0; padding: 0; overflow: auto; border: 1px solid var(--line); border-radius: 6px; min-height: 120px; flex: 1; }
.dlg li button { display: block; width: 100%; text-align: left; border: 0; border-radius: 0; background: transparent; padding: 8px 12px; }
.dlg li button:hover { background: var(--selected); }
.dlg .foot { display: flex; gap: 8px; justify-content: flex-end; flex-wrap: wrap; align-items: center; }
.dlg .foot input { flex: 1; min-width: 160px; }
.sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
@media (max-width: 760px) {
  .app { padding: 0 16px 40px; }
  .srcrow .top { grid-template-columns: minmax(0, 1fr); }
  .wizfoot .why { text-align: left; }
}
@media (max-width: 480px) {
  .waiver { grid-template-columns: minmax(0, 1fr); }
  .card { padding: 14px; }
}
"""
)
