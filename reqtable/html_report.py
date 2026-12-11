from __future__ import annotations

import html
import json
import re
from typing import Any

from .quality import QUALITY_JS
from .theme import BASE, DIALOG, DIALOG_JS, TOKENS, with_icons
from .glossary import GLOSSARY_CSS, GLOSSARY_HTML
from .drafts import DRAFTS_CSS, DRAFTS_HTML, DRAFTS_JS
from .bulk_links import (
    BULK_LINKS_CSS,
    BULK_LINKS_HTML,
    BULK_LINKS_MODEL_JS,
    BULK_LINKS_UI_JS,
)
from .checks import CHECKS_JS
from .columns import COLUMN_MODEL_JS, COLUMN_UI_JS
from .comparison import COMPARISON_JS
from .gate_checks import GATE_CHECKS_JS
from .package import PACKAGE_CSS, PACKAGE_HTML, PACKAGE_JS
from .values import VALUE_EDIT_JS
from .traceability import (
    TRACE_CSS,
    TRACE_HELP,
    TRACE_HTML,
    TRACE_MENU,
    TRACE_MODEL_JS,
    TRACE_SYSTEMS,
    TRACE_UI_JS,
    TRACE_WORKSPACE,
)


CSS = (
    TOKENS
    + BASE
    + DIALOG
    + r"""
.page{padding:14px 18px}.meta{color:var(--muted)}.summary{display:flex;gap:6px;flex-wrap:wrap;margin-top:5px}.summary:empty{display:none}.badge{border:1px solid var(--line);border-radius:99px;padding:2px 8px;background:var(--panel)}.badge.added{background:var(--add)}.badge.removed{background:var(--remove)}.badge.changed{background:var(--changed)}.toolbar{position:sticky;top:0;z-index:10;display:flex;gap:3px;align-items:center;flex-wrap:wrap;padding:2px 5px;border:1px solid var(--line);border-radius:7px 7px 0 0;background:var(--panel);box-shadow:0 1px 4px #0001}.toolbar .spacer{flex:1}#result-count{padding-inline-end:7px}button[aria-pressed="true"]{background:var(--selected);border-color:var(--accent)}[data-grid-cell]:focus{outline:0}@media(forced-colors:active){[data-grid-cell].selected-cell{outline:2px solid Highlight;outline-offset:-2px}}details{position:relative}details>summary{list-style:none;cursor:pointer;border:1px solid var(--border);border-radius:5px;padding:5px 8px}.popover{position:absolute;top:calc(100% + 5px);left:0;z-index:30;min-width:230px;max-height:80vh;overflow:auto;background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:6px;padding:10px;box-shadow:var(--shadow)}.popover label:not([hidden]){display:block;padding:4px}.table-wrap{overflow:auto;border:1px solid var(--line);border-top:0;background:var(--panel)}table{border-collapse:separate;border-spacing:0;table-layout:fixed;min-width:100%}caption{position:absolute;clip:rect(0 0 0 0)}th,td{border-right:1px solid var(--line);border-bottom:1px solid var(--line);padding:8px 10px;vertical-align:top;min-width:0;white-space:normal;overflow-wrap:anywhere}thead th{position:sticky;top:0;z-index:5;background:var(--head);color:var(--headText);text-align:left;height:37px}.heading-cell{position:sticky;padding-right:10px}.filter-row th{top:var(--heading-height,37px);height:29px;padding:2px 4px;background:var(--panel);color:var(--text)}.filter-control{position:relative}.filter-row input{display:block;width:100%;height:24px;min-width:0;padding:2px 6px;color:var(--text);background:var(--panel);caret-color:var(--text)}.filter-row input::placeholder{color:var(--placeholder);opacity:1}.clear-filter{position:absolute;right:1px;top:50%;transform:translateY(-50%);width:21px;height:21px;padding:0;border:0;background:transparent;color:var(--muted);font-weight:700}.clear-filter[hidden]{display:none}.filter-control:has(>.clear-filter:not([hidden]))>input{padding-right:27px}.sort-button{background:transparent;border:0;color:inherit;font-weight:700;padding:0;width:calc(100% - 7px);height:100%;text-align:left}.resize-handle{position:absolute;top:0;right:-4px;width:9px;height:100%;z-index:8;cursor:col-resize;touch-action:none}.resize-handle::after{content:"";position:absolute;right:3px;top:5px;bottom:5px;width:1px;background:#fff6}.resize-handle:hover::after,.resize-handle.dragging::after{width:3px;background:var(--accent)}.status-cell{position:sticky;left:0;z-index:2;background:var(--panel)}.row-added .status-cell{border-left:5px solid #1a7f37}.row-removed .status-cell{border-left:5px solid #cf222e}.row-changed .status-cell{border-left:5px solid #bf8700}[data-grid-cell].selected-cell{background:var(--selected)!important;box-shadow:inset 0 0 0 2px var(--accent)}.cell-wrap{position:relative;min-height:24px}.comment-button:not(.has-comments){opacity:0;pointer-events:none}.selected-cell .comment-button:not(.has-comments),[data-grid-cell]:hover .comment-button:not(.has-comments){opacity:1;pointer-events:auto}.comment-button.has-comments{color:var(--comment);border:1px solid var(--comment);border-radius:99px;background:var(--panel)}.markdown p{margin:0 0 .65em}.markdown p:last-child{margin-bottom:0}.markdown ul,.markdown ol{margin:.3em 0;padding-left:1.5em}.markdown pre{white-space:pre-wrap;background:#8882;padding:7px;border-radius:4px}.markdown blockquote{border-left:3px solid var(--line);margin:.4em 0;padding-left:8px;color:var(--muted)}.empty-value{color:var(--muted);font-style:italic;opacity:.5}.diff-line{white-space:pre-wrap;min-height:1.35em;margin:0 -4px;padding:1px 4px}.pane .diff-line{margin:0}.removed-line{background:var(--remove)}.added-line{background:var(--add)}.removed-word{background:var(--removeStrong);font-style:italic}.added-word{background:var(--addStrong);text-decoration:underline}.split{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(12rem,100%),1fr));gap:4px}.pane{min-width:0;border:1px solid var(--line);border-radius:4px;overflow:hidden}.pane-label{display:block;padding:2px 5px;background:#8882;color:var(--muted);font-size:.78rem;font-weight:700}.missing{padding:5px;color:var(--muted);font-style:italic}.review-panel{position:fixed;right:0;top:0;bottom:0;z-index:50;width:min(400px,100vw);min-width:min(300px,100vw);max-width:90vw;background:var(--panel);border-left:1px solid var(--line);box-shadow:var(--shadow);display:flex;flex-direction:column}.review-panel[hidden]{display:none}.sidebar-resize{position:absolute;left:-5px;top:0;bottom:0;width:10px;cursor:col-resize;touch-action:none}.sidebar-resize:hover,.sidebar-resize.dragging{background:color-mix(in srgb,var(--accent),transparent 75%)}.review-head{display:flex;align-items:center;gap:8px;padding:12px;border-bottom:1px solid var(--line)}.review-head h2{font-size:1.1rem;margin:0;flex:1}.review-body{padding:12px;overflow:auto;flex:1}.comment-search{width:100%;margin-bottom:10px}.comment-card{border:1px solid var(--line);border-left:5px solid var(--reviewer-color,var(--line));border-radius:6px;padding:10px;margin-bottom:9px}.reviewer-chip{display:inline-block;border:1px solid var(--reviewer-color,var(--line));border-radius:99px;padding:0 5px;color:var(--text)}.comment-meta{color:var(--muted);font-size:.82rem;margin-bottom:6px}.comment-actions{display:flex;gap:6px;margin-top:8px;flex-wrap:wrap}.comment-editor textarea,.inline-comment-editor textarea{width:100%;min-height:100px;margin:7px 0;resize:vertical}.comment-editor-actions{display:flex;gap:7px}.floating-popover{position:fixed;z-index:70;width:min(380px,calc(100vw - 20px));max-height:min(520px,calc(100vh - 20px));overflow:auto;background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:7px;padding:11px;box-shadow:var(--shadow)}.floating-popover[hidden]{display:none}.floating-popover h3{margin:0 0 7px;font-size:1rem}.floating-popover textarea{width:100%;min-height:90px;resize:vertical;margin:6px 0}.quick-previous{margin-bottom:9px}.quick-previous .comment-card{margin:5px 0}.comment-tooltip{pointer-events:none;max-width:360px}.comment-tooltip .comment-card{margin:6px 0 0}.value-filter{width:min(300px,calc(100vw - 20px));max-height:300px}.value-filter label{display:block;padding:4px}.value-filter .meta{margin-bottom:5px}.value-filter .empty-option{font-style:italic}.help-dialog{background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:8px;box-shadow:var(--shadow);padding:0}.help-dialog::backdrop{background:#0008}.help-head{display:flex;align-items:center;padding:14px;border-bottom:1px solid var(--line)}.help-head h2{margin:0;flex:1;font-size:1.2rem}.help-body{padding:14px;overflow:auto}.shortcut-table{width:100%;border-collapse:collapse}.shortcut-table th,.shortcut-table td{min-width:0;padding:4px 0;border:0;border-bottom:1px solid var(--line);vertical-align:top}.shortcut-table th{width:42%;padding-inline-end:12px;text-align:left;font-weight:400}#keyboard-help{--dialog-width:min(1200px,calc(100vw - 24px))}
.help-body{flex:1;min-height:0}.help-body textarea{width:100%}.help-sections{columns:26rem 3;column-gap:28px}.help-sections section{break-inside:avoid}.help-sections h3{font-size:1rem;margin:0 0 4px}.help-sections section{padding-bottom:14px}.help-note{color:var(--muted);font-size:.9em;margin:6px 0 0}.shortcut-table kbd{white-space:nowrap;overflow-wrap:normal}.notice{padding:9px;border-radius:5px;background:var(--changed);margin-bottom:10px}.empty-state{color:var(--muted);padding:20px 0}.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}@media(max-width:700px){.page{padding:7px}.split{grid-template-columns:1fr}.table-wrap{max-height:none}.toolbar{position:static}.review-panel{max-width:100vw}}@media print{.toolbar,.save-area,.comment-button,.review-panel,.floating-popover,.help-dialog{display:none!important}.page{padding:0}.table-wrap{max-height:none;overflow:visible;border:0}thead th,.status-cell{position:static}table{width:100%!important;table-layout:auto}.filter-row,.resize-handle,.clear-filter{display:none!important}.sort-button span{display:none}.sort-button{cursor:auto}[data-grid-cell].selected-cell,[data-grid-cell].picked-row,[data-grid-cell].range-selected{background:transparent!important;box-shadow:none!important;outline:0}th,td{font-size:9pt;overflow-wrap:normal;word-break:normal}}
.mode-badge{font-weight:700}.mode-badge.develop{color:var(--ok);border-color:var(--ok)}.mode-badge.review{color:var(--comment);border-color:var(--comment)}.cell-editor{display:grid;gap:6px}.cell-editor textarea{width:100%;min-height:92px;resize:vertical}
.bool-cell{display:inline-flex;vertical-align:middle}
.bool-cell:not([aria-readonly]){cursor:pointer}
.bool-cell[aria-readonly]{opacity:.75}
.bool-box{position:relative;display:inline-block;width:15px;height:15px;border:1.5px solid var(--muted);border-radius:3px;background:var(--panel)}
.bool-cell[aria-checked="true"] .bool-box{background:var(--accent);border-color:var(--accent)}
.bool-cell[aria-checked="true"] .bool-box::after{content:"";position:absolute;left:4px;top:0;width:4px;height:9px;border:solid #fff;border-width:0 2px 2px 0;transform:rotate(45deg)}
@media print{.bool-cell[aria-checked="true"] .bool-box{background:none;border-color:#000}.bool-cell[aria-checked="true"] .bool-box::after{border-color:#000}}
.cell-editor-compact textarea{min-height:0;resize:none;overflow:hidden}.cell-editor-actions{display:flex;gap:6px}.progress-note{display:block;color:var(--muted);font-size:.85em}.cell-suggestions{display:grid;grid-template-columns:minmax(0,1fr);gap:0;max-height:12rem;overflow:auto;border:1px solid var(--line);border-radius:6px;padding:3px 0;background:var(--panel)}.cell-suggestions[hidden]{display:none}.cell-suggestions button{text-align:left;overflow-wrap:anywhere;border:0;border-radius:0;background:transparent;padding:4px 10px 4px 12px;box-shadow:inset 3px 0 0 transparent}.cell-suggestions button:hover{background:var(--selected)}.cell-suggestions button:focus,.cell-suggestions button:focus-visible{outline:0;background:var(--selected);box-shadow:inset 3px 0 0 var(--accent)}.cell-suggestions .suggestion-detail{display:block;color:var(--muted);font-size:.85em;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.edited-cell{position:relative}.edited-cell::before{content:"";position:absolute;left:-6px;inset-block:0;width:3px;background:#bf8700;pointer-events:none}.cell-editor-actions button{padding:0 6px;line-height:1.35;font-weight:bold}.apply-edit{color:var(--ok)}.cancel-edit{color:var(--danger)}
.toolbar{border-inline-width:0;border-radius:0}
.toolbar .popup-menu>summary,.toolbar>button{padding:2px 7px}
.toolbar .popup-menu>summary{border-color:transparent}
#command-query{width:100%}
#command-results{display:grid;gap:2px;margin-top:8px}
#command-results button{display:flex;justify-content:space-between;align-items:center;gap:12px;text-align:left}
#command-results small{color:var(--muted)}
#command-results kbd{white-space:nowrap;font:inherit;font-size:.85em}
.toolbar .popup-menu>summary:hover,.toolbar .popup-menu[open]>summary{background:var(--selected)}
.toolbar .popover{top:100%;padding:5px 0;min-width:min(17rem,calc(100vw - 20px));max-width:calc(100vw - 20px)}
.toolbar .popover button:not([hidden]){display:flex;align-items:center;justify-content:space-between;gap:18px;position:relative;width:100%;padding:6px 12px 6px 30px;text-align:left;border:0;border-radius:0;background:transparent}
.toolbar .popover button:not([hidden]){white-space:nowrap}
@media(max-width:600px){.toolbar .popover button:not([hidden]){white-space:normal}}
.toolbar .popover button:enabled:hover,.toolbar .popover button:focus-visible,.toolbar .popover label:focus-within,.toolbar .popover label:hover{background:var(--selected)}
.toolbar .popover button[aria-pressed="true"]::before{content:"";position:absolute;left:13px;top:50%;width:5px;height:9px;border:solid currentColor;border-width:0 2px 2px 0;transform:translateY(-62%) rotate(45deg)}
.toolbar .popover label:not([hidden]){padding:5px 12px;cursor:pointer}
.toolbar .popover kbd{font:inherit;font-size:.8em;color:var(--muted);white-space:nowrap;border:0;padding:0;background:none}
.toolbar .popover .menu-label{padding:3px 12px;color:var(--muted);font-size:.85em}
.toolbar .popover .compare-group{border-bottom:1px solid var(--line);margin-bottom:4px;padding-bottom:4px}
.comparison-line{color:var(--muted);padding-inline-end:7px}.comparison-line .warning{color:var(--comment);font-weight:600}
.toolbar .popover .menu-section{border-top:1px solid var(--line);margin-top:4px;padding-top:4px}
.toolbar .popover #hidden-filter-warning:not(:empty){padding:5px 12px}
.toolbar.has-active-filters {
  background:color-mix(in srgb,var(--selected) 55%,var(--panel));
}
#active-filters {margin-inline-start:auto}
#active-filters>summary {display:flex; align-items:center; color:var(--accent)}
#active-filters[hidden] {display:none}
#active-filters .popover {
  left:auto; right:0; width:max-content; min-width:0;
  max-width:min(28rem,calc(100vw - 36px)); padding:8px 12px; overflow-wrap:anywhere;
}
#active-filter-list {display:grid; gap:4px; margin:4px 0 0; padding:0; list-style:none}
#active-filter-list li {display:flex; align-items:center; justify-content:space-between; gap:8px}
#active-filter-list .remove-filter {
  display:flex; align-items:center; justify-content:center; flex:none;
  width:22px; height:22px; padding:0; border:1px solid var(--border);
  border-radius:4px; font-size:16px; line-height:1;
}
#table-context-menu{position:fixed;top:auto;left:auto;z-index:80;padding:4px;min-width:180px;max-width:calc(100vw - 16px);max-height:calc(100vh - 16px)}
#table-context-menu[hidden]{display:none}
#table-context-menu button{display:block;width:100%;text-align:left;border:0}
#table-context-menu .menu-group-end{border-bottom:1px solid var(--line);border-radius:0;margin-bottom:4px;padding-bottom:8px}
#table-context-menu .menu-choice::before{content:"";display:inline-block;width:1.4em}
#table-context-menu .menu-choice[aria-pressed="true"]::before{content:"✓"}
#table-context-menu button:hover,#table-context-menu button:focus-visible{background:var(--selected)}
.table-wrap{overflow-anchor:none;outline:none}
.window-spacer>td{padding:0;border:0}
.row-id{position:relative;font-size:.85em;font-weight:600;font-variant-numeric:tabular-nums}
.row-id .cell-wrap{min-height:0}
@media screen {
  [data-grid-cell]:has(> .comment-button) {position:relative;padding-bottom:22px}
}
.comment-button {
  position:absolute;right:4px;bottom:2px;min-width:20px;height:20px;
  padding:0 3px;border:0;background:transparent;color:var(--accent);font-weight:700;line-height:1;
}
.comment-button:not(.has-comments)::before{content:"";display:block;width:10px;height:10px;margin:auto;background:linear-gradient(currentColor,currentColor) center/10px 1.8px no-repeat,linear-gradient(currentColor,currentColor) center/1.8px 10px no-repeat}@media(forced-colors:active){.comment-button:not(.has-comments)::before{forced-color-adjust:none;color:ButtonText}}
.row-with-grip{padding-inline-start:25px}
.row-grip{position:absolute;inset-inline-start:7px;top:8px;color:var(--muted);cursor:grab;user-select:none;touch-action:none}
.row-grip[aria-disabled="true"]{cursor:not-allowed;opacity:.55;touch-action:auto}
.compact-row-ids .row-with-grip{padding:4px 6px 8px}
.compact-row-ids .row-grip{position:static;display:block;width:20px;margin:0 auto 3px;line-height:16px;text-align:center}
.moving-column .sort-button{cursor:grabbing}.heading-cell.drop-before{box-shadow:inset 3px 0 0 var(--accent)}.heading-cell.drop-after{box-shadow:inset -3px 0 0 var(--accent)}
[data-grid-cell].picked-row:not(.selected-cell),[data-grid-cell].range-selected:not(.selected-cell){background:var(--selected)}
table.selecting{user-select:none;-webkit-user-select:none}
[data-grid-cell].whole-row-selected:not(.selected-cell){box-shadow:inset 0 -2px var(--accent)}
#row-drag-preview{position:fixed;z-index:85;pointer-events:none;width:max-content;max-width:min(280px,calc(100vw - 16px));padding:6px 10px;background:var(--panel);color:var(--text);border:1px solid var(--accent);border-radius:6px;box-shadow:var(--shadow);opacity:.88;overflow-wrap:anywhere}
#row-drag-preview span{display:block;font-size:.85em;color:var(--muted)}
tr.row-drag-source>td,tr.row-drag-source>th{background:var(--selected)}
tr.drop-before>td,tr.drop-before>th{box-shadow:inset 0 3px var(--accent)}
.order-change{display:block}.entry-row{color:var(--muted)}.filtered-empty td{padding:18px 12px;text-align:left;color:var(--muted)}.filtered-empty strong{color:var(--text,inherit)}.entry-add{padding:0 6px;line-height:1.4}.entry-hint{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cell-editor-expanded {position:fixed;z-index:65;padding:10px;background:var(--panel);border:1px solid var(--accent);border-radius:6px;box-shadow:var(--shadow);max-height:calc(100vh - 16px);overflow:auto}
.cell-editor-expanded textarea {resize:none}
.cell-editor-label {font-weight:600;overflow-wrap:anywhere}
#quality-panel {width:min(360px,100vw)}
#quality-panel .review-body > .comment-actions {margin-bottom:5px}
#quality-count {margin:8px 0}
.quality-dismissed-toggle {display:block; margin-top:5px}
.quality-issue {padding:6px 0; border-top:1px solid var(--line)}
.quality-issue:last-child {padding-bottom:0}
.quality-dismissed {opacity:.8}
#quality-settings-form label {display:block; margin-bottom:8px}
#quality-settings-form fieldset {border:1px solid var(--line); margin-bottom:12px}
#quality-dismiss-reason {display:block; width:100%; margin:6px 0}
.quality-card h3,.quality-dismissed h3 {font-size:1em; margin:0}
.quality-card,.quality-dismissed {cursor:pointer;padding-block-start:6px}
.quality-card-jump {background:transparent;border:0;padding:0;font-weight:700;color:var(--accent);text-align:start}
.quality-card-jump:hover {text-decoration:underline}
.quality-card p {margin:6px 0 10px}
.quality-card.quality-active {border-color:var(--accent); background:var(--selected)}
.quality-phrase {text-decoration:underline wavy var(--quality); text-underline-offset:3px}
.cell-wrap:has(.quality-marker) {padding-right:24px}
.quality-marker {
  position:absolute; top:-4px; right:0; width:22px; height:24px;
  border:0; padding:0; background:transparent; color:var(--quality); font-weight:700;
}
:root {--quality:#945400}
@media(prefers-color-scheme:dark) {:root {--quality:#ffc66b}}
@media screen and (min-width:901px) {
  body:has(#quality-panel:not([hidden])) .page {margin-right:360px}
}
@media print {.quality-marker {display:none}}
.popover-head {display:flex;align-items:start;justify-content:space-between;gap:8px;margin-bottom:6px}
.popover-head h3 {margin:0}
.popover-close {padding:0 6px;line-height:1.2}
#finding-popover-list {margin:0;padding:0;list-style:none}
#finding-popover-list li {padding:6px 0;border-top:1px solid var(--line)}
.report-header {
  display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap;
  position:relative; gap:4px 12px; margin-bottom:14px;
}
@media screen {
  .page {padding-inline:0; padding-bottom:0}
  .report-header,.draft-banner {margin-inline:18px}
  .toolbar {border-radius:0}
}
.report-identity,.save-area {display:flex; align-items:center; gap:6px; min-width:0}
.report-identity {max-width:100%}
.report-identity .report-info {margin-inline-start:12px}
.save-area {margin-inline-start:auto}
.report-identity h1 {margin:0; font-size:1.3rem; overflow:hidden; text-overflow:ellipsis; white-space:nowrap}
.report-identity .mode-badge,.report-identity .report-info>summary {
  flex:none; padding:1px 6px; font-size:.85em; white-space:nowrap;
}
.header-disclosure {flex:none}
.report-info,.dirty {position:static}
.header-disclosure>summary {padding:2px 6px}
.report-info>summary {
  border-radius:99px; min-width:22px; text-align:center; font-weight:700;
  color:var(--accent); border-color:var(--accent); background:var(--panel);
}
.header-disclosure>summary:hover,.header-disclosure[open]>summary {background:var(--selected)}
.header-disclosure .popover {
  z-index:35; width:max-content; min-width:0; max-width:min(34rem,calc(100vw - 36px));
  overflow-wrap:anywhere;
}
.save-area .popover {left:auto; right:0}
#reviewer-initials {display:block; width:10rem; margin-top:4px}
#reviewer-label {display:inline-block; max-width:9rem; overflow:hidden; text-overflow:ellipsis; vertical-align:bottom; white-space:nowrap}
.dirty>summary {color:var(--warn); font-weight:700}
.status-bar {display:flex; align-items:center; gap:4px; order:1; flex-basis:100%; min-width:0}
@media screen {
  .page {container-type:inline-size}
  @container (min-width:701px) {
    .report-header {flex-wrap:nowrap}
    .report-identity {flex-shrink:10000; min-width:10rem}
    .status-bar {order:0; flex:1 1 auto; min-width:8rem}
  }
}
#save-status {min-width:0; overflow-wrap:anywhere}
#dismiss-status {flex:none; padding:0 6px; line-height:1.2; border:0; background:transparent; color:inherit}
#dismiss-status:hover {background:var(--selected)}
.status-bar:has(#save-status:empty),.print-details {display:none}
@media screen and (min-width:701px) {
  .page {height:100vh; display:flex; flex-direction:column}
  .report-header,.toolbar,.draft-banner {flex:none}
  .table-wrap {min-height:0}
}
@media screen and (max-width:700px) {
  .report-header,.draft-banner {margin-inline:7px}
  .report-header {margin-bottom:7px}
  .report-identity .report-info {margin-inline-start:1px}
}
@media print {
  .report-header .header-disclosure,.status-bar {display:none}
  .report-identity h1 {white-space:normal; overflow:visible}
  .print-details {display:block; flex-basis:100%}
}

"""
)


COMMENT_SEARCH_JS = r"""
function commentInstant(c){const t=Date.parse(c.created);return Number.isNaN(t)?-Infinity:t;}function byInstant(a,b){const x=commentInstant(a),y=commentInstant(b);return x<y?-1:x>y?1:0;}function displayTimestamp(value){const d=new Date(value);if(Number.isNaN(d.getTime()))return value;const pad=n=>String(n).padStart(2,"0");return `${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;}
function commentSearchText(c){return `${c.text}\n${c.initials}\n${c.requirementId}\n${c.column}\n${c.created}\n${c.modified||''}\n${displayTimestamp(c.modified||c.created)}`;}
"""

JS = (
    r"""
"use strict";
const data=JSON.parse(document.getElementById("reqtable-data").textContent);
function configuredPixels(column,fallback=column.estimatedWidth||160){const raw=column.width;if(!raw)return fallback;const n=parseFloat(raw);if(raw.endsWith("rem")||raw.endsWith("em"))return n*16;if(raw.endsWith("ch"))return n*8;if(raw.endsWith("%"))return Math.max(70,document.documentElement.clientWidth*n/100);return n;}
const cloneValue=value=>JSON.parse(JSON.stringify(value));
const columnOrders=new Map(Object.entries(data.options.columnOrders??{}));
const state={hidden:new Set(data.columns.filter(c=>c.hidden).map(c=>c.name)),filters:new Map(),valueFilters:new Map(),statuses:new Set(["added","removed","changed","unchanged"]),commentsOnly:false,idFilter:null,view:data.options.initialView,sort:null,comments:cloneValue(data.comments),savedComments:cloneValue(data.comments),currentRows:cloneValue(data.source.new.rows),savedRows:cloneValue(data.source.new.rows),dirty:false,requirementsDirty:false,commentsDirty:false,compareWith:data.meta.mode==="diff"?"old":null,undo:[],redo:[],editingCell:null,commentContext:null,editingId:null,widths:new Map(data.columns.map(c=>[c.name,configuredPixels(c)])),focus:{row:0,column:0}};
// Comparison points never move on their own. state.savedRows does: it is what the file holds, autosaves included.
function comparisonPoint(label,since,rows,comments){return {label,since,rows,comments};}
state.points={
  opened:comparisonPoint("When opened","the report was opened",state.savedRows,state.savedComments),
  saved:comparisonPoint("Last save","last save",state.savedRows,state.savedComments),
};
state.qualityReview=cloneValue(data.qualityReview??{settings:data.options.quality??{},dismissals:[]});
state.decisions=cloneValue(data.decisions??[]);state.savedDecisions=cloneValue(state.decisions);
{const key=data.options.initialCompareWith;if(key&&key!==state.compareWith&&(key==="old"?data.source.old:baselineByKey(key)))setCompareWith(key);if(data.package)state.statuses=new Set(["added","removed","changed","unchanged"]);}
state.savedQualityReview=cloneValue(state.qualityReview);
if(data.meta.mode==="diff"&&data.options.initialChangesOnly)state.statuses.delete("unchanged");
const grid={display:[],start:0,end:0,heights:new Map(),offsets:new Float64Array(1),columns:0,canDrag:false,comments:new Map(),layouts:new Map(),layoutKey:"",stale:false,printing:false,frame:0,filteredEmpty:false};
const $=s=>document.querySelector(s),table=$("#requirements-table"),tableBody=$("#requirements-body"),headRow=$("#heading-row"),filterRow=$("#filter-row"),resultCount=$("#result-count"),quick=$("#quick-comment"),hover=$("#comment-hover"),valuePopover=$("#value-filter-popover"),review=$("#review-panel"),help=$("#keyboard-help");
const findingPopover=createFindingPopover();
if(window.ResizeObserver)new ResizeObserver(()=>table.style.setProperty("--heading-height",`${headRow.getBoundingClientRect().height}px`)).observe(headRow);
function rowElement(index){return tableBody.querySelector(`tr[data-row-index="${index}"]`);}
function cellElement(row,column){return rowElement(row)?.querySelector(`[data-column-index="${column}"]`)??null;}
function cellPosition(cell){return {row:+cell.dataset.rowIndex,column:+cell.dataset.columnIndex};}
function displayIndex(id){return grid.display.findIndex(row=>row.id===id);}
function localTimestamp(){const d=new Date(),off=-d.getTimezoneOffset(),sign=off>=0?"+":"-",pad=n=>String(Math.abs(n)).padStart(2,"0");return `${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}${sign}${pad(Math.trunc(Math.abs(off)/60))}:${pad(Math.abs(off)%60)}`;}
function filenameTimestamp(){const d=new Date(),pad=n=>String(n).padStart(2,"0");return `${d.getFullYear()}${pad(d.getMonth()+1)}${pad(d.getDate())}-${pad(d.getHours())}${pad(d.getMinutes())}${pad(d.getSeconds())}`;}
function reviewerColor(initials){let hash=0;for(const ch of initials.toLocaleUpperCase())hash=(hash*31+ch.codePointAt(0))>>>0;return `hsl(${hash%360} 68% 48%)`;}
const labelledColumns=new Map();
function viewLabelled(column){
  const label=trace?.columnLabel(column.name,column.label)??column.label;
  if(label===column.label)return column;
  const key=JSON.stringify([column.name,label]);
  if(!labelledColumns.has(key))labelledColumns.set(key,{...column,label});
  return labelledColumns.get(key);
}
function availableColumns(){
  const columns=trace?data.columns.filter(c=>trace.columnAvailable(c.name)).sort((a,b)=>trace.columnRank(a.name)-trace.columnRank(b.name)):data.columns;
  const order=columnOrders.get(columnViewKey()),shown=columns.map(viewLabelled);
  if(!order)return shown;
  const byName=new Map(shown.map(column=>[column.name,column]));
  return orderColumnNames([...byName.keys()],order).map(name=>byName.get(name));
}
function columnLabel(name){const column=data.columns.find(column=>column.name===name);return column?viewLabelled(column).label:name;}
function visibleColumns(){return availableColumns().filter(c=>!state.hidden.has(c.name));}
function defaultHiddenColumns(){return trace?.defaultHidden()??new Set(data.columns.filter(c=>c.hidden).map(c=>c.name));}
function valueFor(row,col){const cell=row.cells[col];return(cell.new===null?cell.old:cell.new)??"";}function commentsFor(rid,column){return state.comments.filter(c=>c.requirementId===rid&&c.column===column);}
function commentKey(rid,column){return `${rid}\u0000${column}`;}
function indexComments(){grid.comments=new Map();for(const c of state.comments){const key=commentKey(c.requirementId,c.column);grid.comments.set(key,(grid.comments.get(key)??0)+1);}}

function sortedRows(){const rows=data.rows.filter(matches);if(!state.sort)return rows.sort((a,b)=>a.sourceOrder-b.sourceOrder);const{column,direction}=state.sort;return rows.sort((a,b)=>compareRows(valueFor(a,column),valueFor(b,column),direction,a.sourceOrder,b.sourceOrder));}
function commentCard(c,actions=""){const stamp=displayTimestamp(c.modified||c.created);return `<article class="comment-card" style="--reviewer-color:${reviewerColor(c.initials)}"><div class="comment-meta"><strong class="reviewer-chip">${escapeHtml(c.initials)}</strong> · ${escapeHtml(stamp)}${c.modified?' (edited)':''}<br>${escapeHtml(c.requirementId)} · ${escapeHtml(c.column)}</div><div class="markdown">${renderCommentMarkdown(c.text)}</div>${actions}</article>`;}

function dataCell(row,column,ri,ci,{canDrag,focus,bounds,wholeRows,firstColumn}){
  const isId=column.name===data.meta.idColumn,tag=isId?"th":"td";
  const grip=isId&&row.id&&developMode();
  const focused=focus.row===ri&&focus.column===ci,picked=row.id!==""&&pickedRows.has(row.id);
  const ranged=!!bounds&&ri>=bounds.top&&ri<=bounds.bottom&&ci>=bounds.left&&ci<=bounds.right;
  const classes=[isId&&row.id&&"row-id",grip&&"row-with-grip",focused&&"selected-cell",ranged&&"range-selected",ranged&&wholeRows&&"whole-row-selected",picked&&"picked-row"].filter(Boolean).join(" ");
  const attributes=(isId?' scope="row" role="rowheader"':' role="gridcell"')+(classes?` class="${classes}"`:"")
    +` aria-colindex="${firstColumn+ci}" aria-selected="${focused||ranged||picked}"`;
  const marker=isId?trace?.rowMarker(row.id)??"":"";
  return `<${tag}${attributes} tabindex="${focused?0:-1}" data-grid-cell data-row-index="${ri}" data-column-index="${ci}" data-column="${escapeHtml(column.name)}">${grip?rowGrip(canDrag):""}${renderCell(row,column)}${marker}</${tag}>`;
}

function rowGrip(enabled){
  const title=enabled?"Drag to reorder requirement":"Reordering needs the normal view in source order with no filters";
  return `<span class="row-grip" aria-disabled="${!enabled}" title="${title}" aria-hidden="true">⠿</span>`;
}
function canDragRows(){
  return developMode()&&!diffActive()&&!state.sort&&!state.commentsOnly&&!state.idFilter
    &&!quality.only&&!trace?.scoped()&&state.statuses.has("unchanged")&&!data.columns.some(column=>filterActive(column.name));
}
function renderHead(){const cols=visibleColumns();headRow.innerHTML=statusHead()+cols.map((c,i)=>`<th scope="col" role="columnheader" aria-colindex="${firstDataColumn()+i}" class="heading-cell" data-header-column="${escapeHtml(c.name)}"><button class="sort-button" data-sort="${escapeHtml(c.name)}">${escapeHtml(c.label)} <span aria-hidden="true">${state.sort&&state.sort.column===c.name?(state.sort.direction===1?'▲':'▼'):''}</span></button><span class="resize-handle" data-resize="${escapeHtml(c.name)}" role="separator" aria-orientation="vertical" aria-label="Resize ${escapeHtml(c.label)} column" title="Drag to resize; double-click to auto-size"></span></th>`).join("");filterRow.innerHTML=statusFilterHead()+cols.map((c,i)=>{const value=state.filters.get(c.name)||'',selected=state.valueFilters.get(c.name),active=value||selected?.size;return `<th role="gridcell" aria-colindex="${firstDataColumn()+i}"><label class="sr-only" for="filter-${escapeHtml(c.name)}">Filter ${escapeHtml(c.label)}</label><div class="filter-control"><input id="filter-${escapeHtml(c.name)}" data-filter="${escapeHtml(c.name)}" value="${escapeHtml(value)}" placeholder="${selected?.size?plural(selected.size,"value"):'Filter…'}"><button class="clear-filter" data-clear-filter="${escapeHtml(c.name)}" aria-label="Clear ${escapeHtml(c.label)} filter" ${active?'':'hidden'}>__ICON_X__</button></div></th>`;}).join("");}
let rangeSelection=null;
// Rows picked one at a time. A range and picked rows never exist together.
const pickedRows=new Set();
function clearPickedRows(){
  if(!pickedRows.size)return;
  pickedRows.clear();
  for(const cell of tableBody.querySelectorAll(".picked-row")){cell.classList.remove("picked-row");syncAriaSelected(cell);}
}
function selectedRowIds(){
  const current=byId(state.currentRows);
  const {top,bottom}=selectionBounds();
  return (pickedRows.size?grid.display.filter(row=>pickedRows.has(row.id)):grid.display.slice(top,bottom+1))
    .map(row=>row.id).filter(id=>current.has(id));
}
function togglePickedRow(id){
  if(!pickedRows.size&&rangeSelection?.wholeRows)for(const picked of selectedRowIds())pickedRows.add(picked);
  rangeSelection=null;
  if(!pickedRows.delete(id))pickedRows.add(id);
  paintSelection();
  paintPickedRows();
}
function paintPickedRows(){
  for(const row of tableBody.querySelectorAll("tr[data-row-id]")){
    for(const cell of row.querySelectorAll("[data-grid-cell]")){
      cell.classList.toggle("picked-row",pickedRows.has(row.dataset.rowId));
      syncAriaSelected(cell);
    }
  }
}
function selectionBounds(){
  const {anchor,extent,wholeRows}=rangeSelection??{anchor:state.focus,extent:state.focus,wholeRows:false};
  return {
    top:Math.min(anchor.row,extent.row),bottom:Math.max(anchor.row,extent.row),
    left:wholeRows?0:Math.min(anchor.column,extent.column),
    right:wholeRows?visibleColumns().length-1:Math.max(anchor.column,extent.column)
  };
}
let paintedRange=null,selectedCell=null;
function currentRange(){return rangeSelection?{...selectionBounds(),wholeRows:rangeSelection.wholeRows}:null;}
function paintRange(range,on){
  for(let row=Math.max(range.top,grid.start);row<=Math.min(range.bottom,grid.end-1);row++){
    for(const cell of rowElement(row)?.querySelectorAll("[data-grid-cell]")??[]){
      const column=+cell.dataset.columnIndex;
      if(column<range.left||column>range.right)continue;
      cell.classList.toggle("range-selected",on);
      cell.classList.toggle("whole-row-selected",on&&range.wholeRows);
      syncAriaSelected(cell);
    }
  }
}
function syncAriaSelected(cell){
  cell.setAttribute("aria-selected",["selected-cell","range-selected","picked-row"].some(name=>cell.classList.contains(name)));
}
function paintSelection(){
  if(paintedRange)paintRange(paintedRange,false);
  paintedRange=currentRange();
  if(paintedRange)paintRange(paintedRange,true);
}
function extendSelection(position){
  clearPickedRows();
  rangeSelection={anchor:rangeSelection?.anchor??{...state.focus},
    extent:{...position},
    wholeRows:rangeSelection?.wholeRows??false};
  focusGridCell(rangeSelection.extent.row,rangeSelection.extent.column,true);
}
function setRovingFocus(){
  const previous=selectedCell?.isConnected?selectedCell:tableBody.querySelector(".selected-cell");
  if(previous){previous.tabIndex=-1;previous.classList.remove("selected-cell");syncAriaSelected(previous);}
  selectedCell=null;
  const shown=grid.display.length>0;
  if(shown){
    state.focus={row:Math.max(0,Math.min(state.focus.row,grid.display.length-1)),column:Math.max(0,Math.min(state.focus.column,visibleColumns().length-1))};
    selectedCell=cellElement(state.focus.row,state.focus.column);
    if(selectedCell){selectedCell.tabIndex=0;selectedCell.classList.add("selected-cell");syncAriaSelected(selectedCell);}
  }
  const focused=shown?grid.display[state.focus.row]:null,row=focused?.id?focused:undefined;
  const column=shown?visibleColumns()[state.focus.column]?.name:undefined;
  $("#revert-selected-cell").disabled=!!state.editingCell||!canRevertCell(column,row?.cells[column]);
  const current=row?.id&&row.status!=="removed";
  $("#delete-record-label").textContent=`Delete ${recordKind(current?row.cells.Type?.new:null)}`;
  $("#delete-requirement").disabled=!current||!!state.editingCell||!!trace?.pageView();
  $("#restore-deleted-requirement").textContent=`Restore deleted ${recordKind(row?.cells.Type?.old)}`;
  paintSelection();
  trace?.syncSelection(row?.id??null);
  $("#restore-deleted-requirement").disabled=!!state.editingCell||!developMode()||row?.status!=="removed";
}


function showIdFilter(label,ids){state.idFilter={label,ids:new Set(ids)};}function filterActive(column){return Boolean(state.filters.get(column)||state.valueFilters.get(column)?.size);}function renderColumnChooser(){const box=$("#column-list");box.innerHTML=availableColumns().map(c=>`<label><input type="checkbox" data-column-toggle="${escapeHtml(c.name)}" ${state.hidden.has(c.name)?'':'checked'}> ${escapeHtml(c.label)}</label>`).join("");const hiddenFiltered=data.columns.filter(c=>state.hidden.has(c.name)&&filterActive(c.name)).length;$("#hidden-filter-warning").textContent=hiddenFiltered?`${hiddenFiltered} hidden column filter${hiddenFiltered===1?' is':'s are'} active`:"";}function renderStatusControls(){document.querySelectorAll("[data-status]").forEach(el=>el.checked=state.statuses.has(el.dataset.status));}function cycleSort(column){if(!state.sort||state.sort.column!==column)state.sort={column,direction:1};else if(state.sort.direction===1)state.sort.direction=-1;else state.sort=null;render();}
function renderActiveFilters(){
  const details=$("#active-filters"),summary=details.querySelector("summary");
  const filters=trace?.filters()??[];
  for(const column of data.columns){
    if(!filterActive(column.name))continue;
    const label=columnLabel(column.name)+(state.hidden.has(column.name)?" (hidden column)":"");
    const query=state.filters.get(column.name),values=state.valueFilters.get(column.name);
    if(query)filters.push([`${label} contains “${query}”`,()=>state.filters.delete(column.name)]);
    if(values?.size)filters.push([
      `${label} is ${[...values].map(valueFilterLabel).join(" or ")}`,
      ()=>state.valueFilters.delete(column.name)
    ]);
  }
  if(quality.only)filters.push(["Rows with quality findings",()=>{quality.only=false;}]);
  if(state.commentsOnly)filters.push(["Rows with comments only",()=>{state.commentsOnly=false;}]);
  if(state.idFilter)filters.push([state.idFilter.label,()=>{state.idFilter=null;}]);
  if(diffActive()){
    const statuses=["added","removed","changed","unchanged"];
    const available=statuses.filter(status=>status!=="unchanged"||state.compareWith!=="old"||data.options.includeUnchanged);
    const shown=available.filter(status=>state.statuses.has(status));
    if(shown.length<available.length){
      filters.push([shown.length?`Status: ${shown.join(", ")}`:"Status: no statuses selected",
        ()=>{state.statuses=new Set(statuses);}]);
    }
    if(available.length<statuses.length)filters.push([quality.revealId===null?"This report excludes unchanged rows":"Unchanged rows are excluded except for the revealed requirement"]);
  }
  const active=filters.length>0&&!trace?.pageView();
  details.closest(".toolbar").classList.toggle("has-active-filters",active);
  details.hidden=!active;
  if(!active)details.open=false;
  summary.title=filters.map(([description])=>description).join("\n");
  summary.setAttribute("aria-label",`Active filters (${filters.length})`);
  const list=$("#active-filter-list");
  list.replaceChildren(...filters.map(([description,remove],index)=>{
    const item=document.createElement("li");
    const label=document.createElement("span");
    label.textContent=description;
    item.append(label);
    if(remove){
      const button=document.createElement("button");
      button.type="button";
      button.className="remove-filter";
      button.innerHTML="__ICON_X__";
      button.setAttribute("aria-label",`Remove filter: ${description}`);
      button.addEventListener("click",event=>{
        event.stopPropagation();
        remove();
        render();
        const next=list.children[index]?.querySelector("button")??list.querySelector("button");
        (next??(details.hidden?$("#clear-filters").closest("details").querySelector("summary"):summary)).focus();
      });
      item.append(button);
    }
    return item;
  }));
  return active?filters.filter(([,remove])=>remove).length:0;
}
function clearAllFilters(){
  state.filters.clear();state.valueFilters.clear();state.commentsOnly=false;state.idFilter=null;quality.only=false;
  state.statuses=new Set(["added","removed","changed","unchanged"]);trace?.reset();
}
function closeHeaderPopups(except=null){document.querySelectorAll("details.popup-menu[open]").forEach(d=>{if(d!==except)d.removeAttribute("open");});}function closeQuick(){quick.hidden=true;quick.innerHTML="";state.editingId=null;}function sameReviewer(c){return c&&c.initials.toLocaleUpperCase()===reviewerInitials().toLocaleUpperCase()&&Boolean(reviewerInitials());}
function openQuick(button){hover.hidden=true;closeHeaderPopups();const cell=button.closest("[data-grid-cell]");if(cell){state.focus={row:+cell.dataset.rowIndex,column:+cell.dataset.columnIndex};setRovingFocus();}const rid=button.dataset.commentRow,column=button.dataset.commentColumn,existing=commentsFor(rid,column).sort(byInstant),previous=existing[existing.length-1];state.commentContext={rid,column};state.editingId=null;const previousHtml=previous?`<div class="quick-previous"><div class="meta">Previous comment${existing.length>1?` · ${existing.length-1} earlier`:''}</div>${commentCard(previous,sameReviewer(previous)?`<div class="comment-actions"><button type="button" data-quick-edit-comment="${escapeHtml(previous.id)}">Edit</button></div>`:"")}</div>`:"";quick.innerHTML=`<h3>${escapeHtml(rid)} / ${escapeHtml(column)}</h3>${previousHtml}<form id="quick-comment-form"><label for="quick-comment-text">New comment</label><textarea id="quick-comment-text" required></textarea><div class="comment-actions"><button class="primary" id="quick-comment-save" type="submit">Add comment</button><button type="button" id="open-comment-sidebar">Show sidebar</button><button type="button" id="close-quick-comment">Cancel</button></div></form>`;positionPopover(quick,button);$("#quick-comment-form").addEventListener("submit",saveQuickComment);$("#open-comment-sidebar").addEventListener("click",()=>{closeQuick();openComments(rid,column,true);});$("#close-quick-comment").addEventListener("click",()=>{closeQuick();restoreSelectedCell();});$("#quick-comment-text").focus();}
function addComment(text,rid,column){if(column===data.meta.idColumn){alert("Comments cannot be attached to the ID column.");return false;}const initials=reviewerInitials();if(!validInitials(initials)){alert("Enter 1–16 reviewer initials without control characters.");focusReviewerInitials();return false;}persistReviewerInitials();if(developMode())remember();state.comments.push({id:(globalThis.crypto&&crypto.randomUUID?crypto.randomUUID():`${Date.now()}-${Math.random()}`),requirementId:rid,column,initials,created:localTimestamp(),modified:null,text});setDirty(true);return true;}
function saveQuickComment(e){e.preventDefault();const text=$("#quick-comment-text").value.trim();if(!text)return;if(state.editingId){const c=state.comments.find(x=>x.id===state.editingId);if(!sameReviewer(c)){alert("Only the same reviewer can edit this comment from the quick view.");return;}if(developMode())remember();c.text=text;c.modified=localTimestamp();setDirty(true);}else if(!addComment(text,state.commentContext.rid,state.commentContext.column))return;closeQuick();render();restoreSelectedCell();}
function showCommentHover(button){if(!button.classList.contains("has-comments")||!quick.hidden)return;const list=commentsFor(button.dataset.commentRow,button.dataset.commentColumn);hover.innerHTML=`<strong>${escapeHtml(button.dataset.commentRow)} / ${escapeHtml(button.dataset.commentColumn)}</strong>`+list.map(c=>commentCard(c)).join("");positionPopover(hover,button);}function hideCommentHover(){hover.hidden=true;hover.innerHTML="";}
const VALUE_LIST_MAX=100;function showValueFilter(input){const column=input.dataset.filter,selected=state.valueFilters.get(column)||new Set(),{blank,listed:values}=valueFilterOptions(data.rows.map(r=>valueFor(r,column))),empty=blank||selected.has(EMPTY_FILTER);const options=values.length+(empty?1:0);if(options<2||options>VALUE_LIST_MAX){valuePopover.hidden=true;return;}const box=(value,label,cls)=>`<label${cls}><input type="checkbox" data-value-filter="${escapeHtml(column)}" value="${escapeHtml(value)}" ${selected.has(value)?'checked':''}> ${label}</label>`;valuePopover.innerHTML=`<div class="meta">Select ${escapeHtml(column)} values</div>`+(empty?box(EMPTY_FILTER,"(Empty)",' class="empty-option"'):"")+values.map(v=>box(v,escapeHtml(v),"")).join("");positionPopover(valuePopover,input);}function closeValueFilter(){valuePopover.hidden=true;valuePopover.innerHTML="";}
let resize=null,sidebarResize=null;document.addEventListener("pointerdown",e=>{const sidebar=e.target.closest("[data-sidebar-resize]");if(sidebar){e.preventDefault();sidebarResize={handle:sidebar};sidebar.classList.add("dragging");sidebar.setPointerCapture?.(e.pointerId);return;}const handle=e.target.closest("[data-resize]");if(!handle)return;e.preventDefault();freezeColumnWidths();resize={column:handle.dataset.resize,startX:e.clientX,startWidth:handle.parentElement.getBoundingClientRect().width,handle};handle.classList.add("dragging");handle.setPointerCapture?.(e.pointerId);});document.addEventListener("pointermove",e=>{if(sidebarResize){review.style.width=`${Math.max(300,Math.min(innerWidth*.9,innerWidth-e.clientX))}px`;return;}if(!resize)return;setColumnWidth(resize.column,Math.max(70,Math.min(Math.max(900,resize.startWidth),resize.startWidth+e.clientX-resize.startX)));renderLayout();});document.addEventListener("pointerup",()=>{if(resize)resize.handle.classList.remove("dragging");if(sidebarResize)sidebarResize.handle.classList.remove("dragging");resize=null;sidebarResize=null;});document.addEventListener("dblclick",e=>{const handle=e.target.closest("[data-resize]");if(handle){e.preventDefault();e.stopPropagation();autoSizeColumn(handle.dataset.resize);}});
document.addEventListener("click",e=>{const quickEdit=e.target.closest("[data-quick-edit-comment]");if(quickEdit){const c=state.comments.find(x=>x.id===quickEdit.dataset.quickEditComment);if(c&&sameReviewer(c)){state.editingId=c.id;$("#quick-comment-text").value=c.text;$("#quick-comment-form label").textContent="Edit previous comment";$("#quick-comment-save").textContent="Save changes";$("#quick-comment-text").focus();}return;}const handle=e.target.closest("[data-resize],[data-sidebar-resize]");if(handle){e.preventDefault();return;}const clear=e.target.closest("[data-clear-filter]");if(clear){const column=clear.dataset.clearFilter;state.filters.delete(column);state.valueFilters.delete(column);closeValueFilter();renderHead();renderBodyOnly();requestAnimationFrame(()=>{const input=[...document.querySelectorAll("[data-filter]")].find(x=>x.dataset.filter===column);if(input){input.focus();showValueFilter(input);}});return;}const sort=e.target.closest("[data-sort]");if(sort){cycleSort(sort.dataset.sort);return;}const comment=e.target.closest("[data-comment-row]");if(comment){openQuick(comment);return;}const edit=e.target.closest("[data-edit-comment]");if(edit){const c=state.comments.find(x=>x.id===edit.dataset.editComment);if(c&&sameReviewer(c)){state.editingId=c.id;renderReviewPanel(true);}return;}const del=e.target.closest("[data-delete-comment]");if(del){deleteComment(del.dataset.deleteComment);return;}const nav=e.target.closest("[data-go-comment]");if(nav){const c=state.comments.find(x=>x.id===nav.dataset.goComment);if(c)goToComment(c);return;}const cell=e.target.closest("[data-grid-cell]");if(cell){state.focus={row:+cell.dataset.rowIndex,column:+cell.dataset.columnIndex};setRovingFocus();}if(!e.target.closest("#quick-comment"))closeQuick();if(!e.target.closest("#value-filter-popover")&&!e.target.matches("[data-filter]"))closeValueFilter();});
document.addEventListener("mouseover",e=>{const button=e.target.closest(".comment-button.has-comments");if(button)showCommentHover(button);});document.addEventListener("mouseout",e=>{const button=e.target.closest(".comment-button.has-comments");if(button&&!button.contains(e.relatedTarget))hideCommentHover();});document.addEventListener("focusin",e=>{const cell=e.target.closest("[data-grid-cell]");if(cell){state.focus={row:+cell.dataset.rowIndex,column:+cell.dataset.columnIndex};setRovingFocus();}const button=e.target.closest(".comment-button.has-comments");if(button)showCommentHover(button);if(e.target.matches("[data-filter]"))showValueFilter(e.target);});document.addEventListener("focusout",e=>{const button=e.target.closest(".comment-button.has-comments");if(button)hideCommentHover();});
let filterTimer=null;document.addEventListener("input",e=>{if(e.target.matches("[data-cell-editor] textarea")&&state.editingCell){
  state.editingCell.draft=e.target.value;
  updateCellSuggestions(e.target.form);
}if(e.target.matches("[data-filter]")){const column=e.target.dataset.filter;state.valueFilters.delete(column);state.filters.set(column,e.target.value.toLocaleLowerCase());const clear=e.target.parentElement.querySelector("[data-clear-filter]");if(clear)clear.hidden=!e.target.value;clearTimeout(filterTimer);filterTimer=setTimeout(renderBodyOnly,100);showValueFilter(e.target);}if(e.target.id==="comment-search")renderReviewPanel();if(e.target.id==="reviewer-initials"){persistReviewerInitials();syncReviewerLabel();refreshSidebarAuthor();}});
document.addEventListener("change",e=>{if(e.target.matches("[data-column-toggle]")){
  const column=e.target.dataset.columnToggle,hadFocus=e.target===document.activeElement;
  e.target.checked?state.hidden.delete(column):state.hidden.add(column);
  render();
  if(hadFocus){
    [...document.querySelectorAll("[data-column-toggle]")].find(input=>input.dataset.columnToggle===column)?.focus();
  }
}if(e.target.matches("[data-status]")){e.target.checked?state.statuses.add(e.target.dataset.status):state.statuses.delete(e.target.dataset.status);render();}if(e.target.matches("[data-value-filter]")){const column=e.target.dataset.valueFilter,chosen=new Set([...valuePopover.querySelectorAll("[data-value-filter]")].filter(x=>x.checked).map(x=>x.value));if(chosen.size)state.valueFilters.set(column,chosen);else state.valueFilters.delete(column);state.filters.delete(column);renderHead();renderBodyOnly();requestAnimationFrame(()=>{const input=[...document.querySelectorAll("[data-filter]")].find(x=>x.dataset.filter===column);if(input)showValueFilter(input);});}});
$("#view-toggle").addEventListener("click",()=>{state.view=state.view==="unified"?"side-by-side":"unified";render();});$("#changes-only").addEventListener("click",()=>{state.statuses=new Set(["added","removed","changed"]);render();});$("#comments-only-rows").addEventListener("click",()=>{state.commentsOnly=!state.commentsOnly;renderBodyOnly();});$("#clear-filters").addEventListener("click",()=>{clearAllFilters();render();});tableBody.addEventListener("click",e=>{if(e.target.closest("[data-clear-filters]")){clearAllFilters();render();}});$("#reset-view").addEventListener("click",()=>{state.hidden=defaultHiddenColumns();state.filters.clear();state.valueFilters.clear();state.commentsOnly=false;state.idFilter=null;state.statuses=new Set(["added","removed","changed","unchanged"]);quality.only=false;quality.revealId=null;trace?.reset();state.view=data.options.initialView;state.sort=null;columnOrders.delete(columnViewKey());resetColumnWidths();render();});$("#show-all-columns").addEventListener("click",()=>{state.hidden.clear();closeHeaderPopups();render();});$("#default-columns").addEventListener("click",()=>{state.hidden=defaultHiddenColumns();columnOrders.delete(columnViewKey());closeHeaderPopups();render();});document.querySelectorAll("details.popup-menu").forEach(details=>details.addEventListener("toggle",()=>{if(details.open)closeHeaderPopups(details);}));
$("#browse-comments").addEventListener("click",()=>{if(!review.hidden){closeReview();return;}showAllComments(true);});$("#close-review").addEventListener("click",closeReview);$("#back-comments").addEventListener("click",()=>showAllComments(true));function closeReview(){review.hidden=true;$("#browse-comments").setAttribute("aria-expanded","false");}function resetReviewFilters(){$("#reviewer-filter").value="";$("#comment-column-filter").value="";$("#comment-status-filter").value="";populateReviewFilters();}
function populateReviewFilters(){const setOptions=(el,values,label)=>{const current=el.value;el.innerHTML=`<option value="">${label}</option>`+[...values].sort().map(v=>`<option value="${escapeHtml(v)}">${escapeHtml(v)}</option>`).join("");el.value=current;};setOptions($("#reviewer-filter"),new Set(state.comments.map(c=>c.initials)),"All reviewers");setOptions($("#comment-column-filter"),new Set(data.columns.filter(c=>c.name!==data.meta.idColumn).map(c=>c.name)),"All columns");}
function showAllComments(focusSearch=false){trace?.close();closeQuality();state.commentContext=null;state.editingId=null;review.hidden=false;$("#browse-comments").setAttribute("aria-expanded","true");renderReviewPanel();if(focusSearch)requestAnimationFrame(()=>$("#comment-search").focus());}function openComments(rid,column,focusEditor=false){if(column===data.meta.idColumn)return;trace?.close();closeQuality();state.commentContext={rid,column};state.editingId=null;$("#comment-search").value="";resetReviewFilters();review.hidden=false;$("#browse-comments").setAttribute("aria-expanded","true");renderReviewPanel(focusEditor);}
function plural(count,word){return `${count} ${word}${count===1?"":"s"}`;}function renderReviewPanel(focusEditor=false){populateReviewFilters();const reviewBody=$(".review-body"),previousScroll=reviewBody.scrollTop,context=state.commentContext,q=($("#comment-search").value||"").toLocaleLowerCase(),reviewer=$("#reviewer-filter").value,column=$("#comment-column-filter").value,status=$("#comment-status-filter").value,statusMap=new Map(data.rows.map(r=>[r.id,r.status]));let list=state.comments.filter(c=>!context||(c.requirementId===context.rid&&c.column===context.column));list=list.filter(c=>(!reviewer||c.initials===reviewer)&&(!column||c.column===column)&&(!status||statusMap.get(c.requirementId)===status)&&commentSearchText(c).toLocaleLowerCase().includes(q)).sort(byInstant);const cellCount=new Set(state.comments.map(c=>`${c.requirementId}\u0000${c.column}`)).size;$("#review-title").textContent=context?`Comments: ${context.rid} / ${context.column}`:"All comments";$("#back-comments").hidden=!context;$("#comment-counts").textContent=`${plural(state.comments.length,"comment")} across ${plural(cellCount,"cell")} · ${list.length} shown`;let body=list.map(c=>c.id===state.editingId?`<article class="comment-card" style="--reviewer-color:${reviewerColor(c.initials)}"><div class="comment-meta"><strong class="reviewer-chip">${escapeHtml(c.initials)}</strong> · ${escapeHtml(displayTimestamp(c.modified||c.created))}${c.modified?' (edited)':''}<br>${escapeHtml(c.requirementId)} · ${escapeHtml(c.column)}</div><form class="inline-comment-editor" data-inline-comment-id="${escapeHtml(c.id)}"><label class="sr-only" for="inline-comment-text-${escapeHtml(c.id)}">Edit comment</label><textarea id="inline-comment-text-${escapeHtml(c.id)}" required>${escapeHtml(c.text)}</textarea><div class="comment-editor-actions"><button class="primary" type="submit">Save changes</button><button type="button" data-cancel-inline-edit>Cancel</button></div></form></article>`:commentCard(c,sidebarActions(c))).join("");if(!list.length)body=`<div class="empty-state">${state.comments.length?"No comments match.":"No comments yet."}</div>`;const editor=context&&!state.editingId?`<form id="comment-form" class="comment-editor"><label for="comment-text">New comment</label><textarea id="comment-text" required></textarea><div class="comment-editor-actions"><button class="primary" type="submit">Add comment</button></div></form>`:"";$("#comment-list").innerHTML=body+editor;reviewBody.scrollTop=previousScroll;const form=$("#comment-form");if(form)form.addEventListener("submit",saveComment);document.querySelectorAll(".inline-comment-editor").forEach(el=>el.addEventListener("submit",saveInlineComment));document.querySelectorAll("[data-cancel-inline-edit]").forEach(el=>el.addEventListener("click",cancelInlineEdit));if(focusEditor)requestAnimationFrame(()=>$(".inline-comment-editor textarea,#comment-text")?.focus());}
function refreshSidebarAuthor(){if(review.hidden)return;const editing=state.comments.find(x=>x.id===state.editingId);if(editing&&!sameReviewer(editing))state.editingId=null;renderReviewPanel();}function reviewerInitials(){return $("#reviewer-initials").value.trim();}function validInitials(s){return s.length>=1&&s.length<=16&&![...s].some(c=>c.charCodeAt(0)<32||c.charCodeAt(0)===127);}function loadReviewerInitials(){try{return localStorage.getItem("reqtable-reviewer-initials")||"";}catch{return "";}}function persistReviewerInitials(){const initials=reviewerInitials();if(!validInitials(initials))return;try{localStorage.setItem("reqtable-reviewer-initials",initials);}catch{}}
function restoreSidebarFocus(id){requestAnimationFrame(()=>{const button=[...document.querySelectorAll("[data-edit-comment]")].find(x=>x.dataset.editComment===id);(button||$("#comment-search"))?.focus();});}function cancelInlineEdit(){const id=state.editingId;state.editingId=null;renderReviewPanel();restoreSidebarFocus(id);}function sidebarActions(c){return `<div class="comment-actions"><button data-go-comment="${escapeHtml(c.id)}">Go to cell</button>${sameReviewer(c)?`<button data-edit-comment="${escapeHtml(c.id)}">Edit</button>`:""}<button data-delete-comment="${escapeHtml(c.id)}">Delete</button></div>`;}function saveInlineComment(e){e.preventDefault();const id=e.currentTarget.dataset.inlineCommentId,c=state.comments.find(x=>x.id===id),text=e.currentTarget.querySelector("textarea").value.trim();if(!c||!text||!sameReviewer(c))return;if(developMode())remember();c.text=text;c.modified=localTimestamp();state.editingId=null;setDirty(true);render();renderReviewPanel();restoreSidebarFocus(id);}function saveComment(e){e.preventDefault();const text=$("#comment-text").value.trim();if(!text||!state.commentContext)return;if(!addComment(text,state.commentContext.rid,state.commentContext.column))return;render();renderReviewPanel();restoreSelectedCell();}function deleteComment(id){if(!confirm("Delete this comment?"))return;if(developMode())remember();state.comments=state.comments.filter(c=>c.id!==id);setDirty(true);render();renderReviewPanel();restoreSelectedCell();}
function goToComment(c){if(state.compareWith===null&&data.source.old&&!findCurrentRow(c.requirementId))setCompareWith("old");trace?.reveal(c.requirementId,c.column);state.hidden.delete(c.column);state.filters.clear();state.valueFilters.clear();state.commentsOnly=false;state.idFilter=null;state.statuses=new Set(["added","removed","changed","unchanged"]);render();requestAnimationFrame(()=>{const row=displayIndex(c.requirementId),column=visibleColumns().findIndex(x=>x.name===c.column);if(row>=0&&column>=0)focusGridCell(row,column);});}
function safeJson(value){return JSON.stringify(value).replace(/</g,"\\u003c").replace(/>/g,"\\u003e").replace(/&/g,"\\u0026").replace(/\u2028/g,"\\u2028").replace(/\u2029/g,"\\u2029");}function filenameInitials(s){return s.replace(/[^A-Za-z0-9_-]+/g,"-").replace(/^[-_]+|[-_]+$/g,"")||"reviewer";}
function downloadBlob(blob,filename){const url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download=filename;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}
function showHelp(){closeHeaderPopups();closeQuick();if(typeof help.showModal==="function")help.showModal();else help.setAttribute("open","");}$("#show-help").addEventListener("click",showHelp);$("#close-help").addEventListener("click",()=>help.close());

function focusGridCell(row,column,keepRange=false){if(!keepRange){rangeSelection=null;clearPickedRows();}if(!grid.display.length)return;row=Math.max(0,Math.min(grid.display.length-1,row));column=Math.max(0,Math.min(visibleColumns().length-1,column));revealRow(row);const cell=cellElement(row,column);if(cell){state.focus={row,column};setRovingFocus();cell.focus({preventScroll:true});ensureCellVisible(cell);}}function restoreSelectedCell(){requestAnimationFrame(()=>focusGridCell(state.focus.row,state.focus.column));}function focusSelectedFilter(){const column=visibleColumns()[state.focus.column],input=column&&[...document.querySelectorAll("[data-filter]")].find(x=>x.dataset.filter===column.name);if(input){input.focus();input.select();}}function enterTableFromFilter(input){const column=visibleColumns().findIndex(c=>c.name===input.dataset.filter);clearTimeout(filterTimer);closeValueFilter();renderBodyOnly();requestAnimationFrame(()=>focusGridCell(0,Math.max(0,column)));}
const arrowSteps={
  ArrowLeft:[0,-1],ArrowRight:[0,1],ArrowUp:[-1,0],ArrowDown:[1,0]
};
const keyboardMode=$("#keyboard-mode");
function vimKeys(){return !developMode()||keyboardMode.value==="vim";}
const appleKeyboard=/Mac|iPhone|iPad|iPod/.test(navigator.platform);
function syncKeyboardShortcuts(){
  const glyphs={Mod:appleKeyboard?"⌘":"Ctrl+",Ctrl:appleKeyboard?"⌃":"Ctrl+",Alt:appleKeyboard?"⌥":"Alt+",Shift:appleKeyboard?"⇧":"Shift+",Backspace:"⌫",Delete:"⌦"};
  document.querySelectorAll("[data-shortcut]").forEach(hint=>{
    const keys=vimKeys()&&hint.hasAttribute("data-vim-shortcut")?hint.dataset.vimShortcut:hint.dataset.shortcut;
    hint.hidden=!keys;
    hint.textContent=keys.split(" ").map(key=>glyphs[key]??key).join("");
  });
}
keyboardMode.addEventListener("change",()=>{
  pendingG=null;
  syncKeyboardShortcuts();
});
syncKeyboardShortcuts();
function tabNeighbor({row,column},backward){
  const last=visibleColumns().length-1;
  column+=backward?-1:1;
  if(column<0){row--;column=last;}
  else if(column>last){row++;column=0;}
  return row>=0&&row<grid.display.length?{row,column}:null;
}
let pendingG=null;
function jumpGridRegion(row,column,dr,dc){
  const rows=grid.display,columns=visibleColumns();
  const inGrid=(r,c)=>r>=0&&r<rows.length&&c>=0&&c<columns.length;
  const filled=(r,c)=>Boolean(rows[r]&&valueFor(rows[r],columns[c].name).trim());
  if(!inGrid(row+dr,column+dc))return;
  const followRun=filled(row,column)&&filled(row+dr,column+dc);
  while(inGrid(row+dr,column+dc)){
    const nextFilled=filled(row+dr,column+dc);
    if(followRun&&!nextFilled)break;
    row+=dr;
    column+=dc;
    if(!followRun&&nextFilled)break;
  }
  focusGridCell(row,column);
}
document.addEventListener("focusout",e=>{
  if(e.target===pendingG)pendingG=null;
});
document.addEventListener("keydown",e=>{
  const previousG=pendingG;
  pendingG=null;
  if(e.defaultPrevented||e.isComposing)return;
  if(e.key==="Escape"){
    closeHeaderPopups();closeQuick();closeValueFilter();hideCommentHover();closeReview();closeQuality();trace?.close();restoreSelectedCell();
    return;
  }
  if(e.target.matches("[data-filter]")&&(e.key==="ArrowDown"||e.key==="Enter")){
    e.preventDefault();
    enterTableFromFilter(e.target);
    return;
  }
  if(e.target.matches("input,textarea,select")||e.target.isContentEditable)return;
  const modified=e.ctrlKey||e.metaKey;
  if(!modified&&!e.altKey&&e.key==="?"){e.preventDefault();showHelp();return;}
  if(!modified&&!e.altKey&&e.key==="/"){
    e.preventDefault();
    if(!review.hidden&&!state.commentContext){$("#comment-search").focus();$("#comment-search").select();}
    else focusSelectedFilter();
    return;
  }
  const cell=e.target.closest("[data-grid-cell]");
  if(!cell)return;
  let row=+cell.dataset.rowIndex,column=+cell.dataset.columnIndex;
  const develop=developMode(),vim=vimKeys(),key=e.key.toLowerCase(),step=Object.hasOwn(arrowSteps,e.key)&&arrowSteps[e.key];
  const lastColumn=visibleColumns().length-1;
  if(e.ctrlKey&&e.key===" "&&e.target===cell&&!state.editingCell){e.preventDefault();selectColumn();return;}
  if(develop&&!vim&&e.target===cell&&!state.editingCell&&handleSpreadsheetRowShortcut(e))return;
  if(!state.editingCell&&e.target===cell&&e.shiftKey&&!modified&&!e.altKey&&step){
    e.preventDefault();
    const target={row:row+step[0],column:column+step[1]};
    if(target.row>=0&&target.row<grid.display.length&&target.column>=0&&target.column<=lastColumn)extendSelection(target);
    return;
  }
  if(e.altKey)return;
  if(modified){
    if(e.shiftKey)return;
    if(develop&&step&&e.target===cell){
      e.preventDefault();
      jumpGridRegion(row,column,...step);
      return;
    }
    if(e.key!=="Home"&&e.key!=="End")return;
    if(!develop&&!e.ctrlKey)return;
    row=e.key==="Home"?0:develop?grid.display.findLastIndex(item=>item.id!==""):Number.MAX_SAFE_INTEGER;
    column=e.key==="Home"?0:lastColumn;
  }else if(develop&&e.key==="Tab"&&e.target===cell){
    const next=tabNeighbor({row,column},e.shiftKey);
    if(!next)return;
    ({row,column}=next);
  }else if(step){
    row+=step[0];
    column+=step[1];
  }else if(vim&&key==="h")column--;
  else if(vim&&key==="l")column++;
  else if(vim&&key==="k")row--;
  else if(vim&&key==="j")row++;
  else if(e.key==="Home"||(vim&&e.key==="0"))column=0;
  else if(e.key==="End"||(vim&&e.key==="$"))column=lastColumn;
  else if(e.key==="PageUp")row-=10;
  else if(e.key==="PageDown")row+=10;
  else if(vim&&key==="g"){
    if(develop&&!e.shiftKey){
      e.preventDefault();
      if(e.repeat||previousG!==cell){pendingG=cell;return;}
    }
    row=e.shiftKey?Number.MAX_SAFE_INTEGER:0;
  }else if(develop&&(vim&&key==="i")&&e.target===cell){
    e.preventDefault();
    startCellEdit(cell);
    return;
  }else if(develop&&(vim&&key==="o")&&e.target===cell&&!state.editingCell){
    e.preventDefault();
    if(!e.repeat)addRequirement(e.shiftKey?"above":"below");
    return;
  }else if((e.key==="Enter"||(vim&&key==="c"))&&data.options.commentsEnabled&&cell.dataset.column!==data.meta.idColumn){
    if(e.key==="Enter"&&e.target!==cell)return;
    e.preventDefault();
    cell.querySelector(".comment-button")?.click();
    return;
  }else if(develop&&!vim&&e.target===cell&&[...e.key].length===1){
    if(startCellEdit(cell,{initialText:e.key}))e.preventDefault();
    return;
  }else return;
  e.preventDefault();
  focusGridCell(row,column);
});
$("#dismiss-status").addEventListener("click",()=>{$("#save-status").textContent="";document.querySelector('[data-grid-cell][tabindex="0"]')?.focus({preventScroll:true});});document.querySelectorAll("#reviewer-filter,#comment-column-filter,#comment-status-filter").forEach(el=>el.addEventListener("change",renderReviewPanel));if(data.meta.mode!=="diff")document.querySelectorAll(".diff-only").forEach(el=>el.hidden=true);if(!data.options.commentsEnabled)document.querySelectorAll(".comments-only").forEach(el=>el.hidden=true);const storedInitials=loadReviewerInitials();if(storedInitials)$("#reviewer-initials").value=storedInitials;syncReviewerLabel();populateReviewFilters();

/* Develop-mode editing and browser-side persistence. */
function developMode(){return data.meta.documentMode==="develop";}function diffActive(){return state.compareWith!==null;}function rowId(row){return String(row[data.meta.idColumn]??"").trim();}function byId(rows){return new Map(rows.map(row=>[rowId(row),row]));}
function renderRequirementValue(value,column){value=String(value??"");if(!value)return'<span class="empty-value">Empty</span>';return column.markdown?renderCommentMarkdown(value):escapeHtml(value).replace(/\n/g,"<br>");}function comparisonValue(value,name){if(name===data.meta.idColumn)value=value.trim();return data.options.ignoreTrailingWhitespace?value.split("\n").map(line=>line.trimEnd()).join("\n"):value;}
function runtimeCell(column,oldValue,newValue,source){
  const oldText=oldValue??"",newText=newValue??"";
  const changed=Boolean(source)&&!source.ignoredColumns.has(column.name)&&comparisonValue(oldText,column.name)!==comparisonValue(newText,column.name);
  const progress=!changed&&!!source?.progressColumns?.has(column.name)&&oldValue!==null&&newValue!==null&&comparisonValue(oldText,column.name)!==comparisonValue(newText,column.name);
  return {column:column.name,old:oldValue,new:newValue,changed,progress,search:`${oldText}\n${newText}`.toLocaleLowerCase(),html:null};
}
function cellHtml(cell,column,part){
  cell.html??={};
  if(cell.html[part]!==undefined)return cell.html[part];
  const oldText=cell.old??"",newText=cell.new??"";
  if(cell.changed)Object.assign(cell.html,column.markdown?markdownDiff(oldText,newText):browserDiff(oldText,newText));
  else if(part==="oldHtml")cell.html.oldHtml=renderRequirementValue(oldText,column);
  else if(part==="newHtml")cell.html.newHtml=renderRequirementValue(newText,column);
  else{
    const rendered=renderRequirementValue(cell.new===null?oldText:newText,column);
    cell.html.unifiedHtml=cell.progress?`${rendered}<small class="progress-note">was ${escapeHtml(oldText||"empty")}</small>`:rendered;
  }
  return cell.html[part];
}
function requirementStatus(oldRow,newRow,ignored){
  return rowStatus(oldRow,newRow,data.columns.map(({name})=>name),ignored,comparisonValue);
}
function comparisonSource(key=state.compareWith){
  const ignoredColumns=new Set(data.meta.ignoredColumns);
  const point=state.points[key];
  if(point)return{kind:"point",...point,inScope:()=>true,ignoredColumns,moves:true};
  if(key==="old")return{kind:"old",label:data.meta.oldFilename??"Old version",rows:data.source.old.rows,inScope:()=>true,ignoredColumns,moves:Boolean(data.options.reviewComparison)};
  const baseline=baselineByKey(key);
  const source=baseline?baselineSource(baseline,state.currentRows,data.meta.idColumn,ignoredColumns):null;
  if(source&&!baseline.capturesStatus)source.progressColumns=new Set(baseline.statusColumns);
  return source;
}
function baselineByKey(key){return(data.baselines??[]).find(baseline=>"baseline:"+baseline.name===key);}
function setCompareWith(next){
  const live=key=>key!==null&&key!=="old",was=live(state.compareWith),now=live(next);
  if(now&&!was){state.previousStatuses=state.statuses;state.statuses=new Set(["added","removed","changed"]);}
  else if(was&&!now)state.statuses=state.previousStatuses;
  state.compareWith=next;
}
function movedRowIds(oldRows,newRows){
  const position=new Map([...oldRows.keys()].filter(id=>newRows.has(id)).map((id,i)=>[id,i]));
  const current=[...newRows.keys()].filter(id=>position.has(id)),tails=[],prev=[];
  current.forEach((id,i)=>{
    const value=position.get(id);let lo=0,hi=tails.length;
    while(lo<hi){const mid=(lo+hi)>>1;if(position.get(current[tails[mid]])<value)lo=mid+1;else hi=mid;}
    prev[i]=lo?tails[lo-1]:-1;tails[lo]=i;
  });
  const stay=new Set();
  for(let i=tails.length?tails[tails.length-1]:-1;i>=0;i=prev[i])stay.add(current[i]);
  return new Set(current.filter(id=>!stay.has(id)));
}
function diffStatuses(source,{includeMoves=false,includeUnchanged=true}={}){
  const moved=includeMoves?movedRowIds(byId(source.rows),byId(state.currentRows)):new Set();
  const statuses=Object.create(null);
  for(const{id,oldRow,newRow}of comparisonPairs(state.currentRows,source,data.meta.idColumn)){
    const status=moved.has(id)?"changed":requirementStatus(oldRow,newRow,source.ignoredColumns);
    if(status!=="unchanged"||includeUnchanged)statuses[id]=status;
  }
  return statuses;
}
let savedRowIndex,rowModels=new Map(),rowModelSource=null,rowModelKey=null;
function rebuildRows(){
  const key=[dataVersion,state.compareWith,state.savedRows,state.points];
  if(rowModelKey?.every((part,i)=>part===key[i]))return;
  rowModelKey=key;
  savedRowIndex=byId(state.savedRows);
  const source=comparisonSource(),moved=source?.moves?movedRowIds(byId(source.rows),byId(state.currentRows)):new Set();
  if((source?.rows??null)!==rowModelSource){rowModels=new Map();rowModelSource=source?.rows??null;}
  data.rows=comparisonPairs(state.currentRows,source,data.meta.idColumn).map(({id,oldRow,newRow},index)=>{
    const previous=rowModels.get(id),isMoved=moved.has(id);
    if(previous&&previous.moved===isMoved&&data.columns.every(({name})=>
      previous.cells[name].old===cellValue(oldRow,name)&&previous.cells[name].new===cellValue(newRow,name))){
      previous.sourceOrder=index;
      return previous;
    }
    return rowModel(id,oldRow,newRow,index,source,isMoved);
  });
  rowModels=new Map(data.rows.map(row=>[row.id,row]));
}
function cellValue(row,name){return row&&Object.hasOwn(row,name)?String(row[name]??""):null;}
function rowModel(id,oldRow,newRow,sourceOrder,source,moved){
  const status=!source?"unchanged":moved?"changed":requirementStatus(oldRow,newRow,source.ignoredColumns);
  const cells=Object.create(null);
  for(const column of data.columns)cells[column.name]=runtimeCell(column,cellValue(oldRow,column.name),cellValue(newRow,column.name),source);
  return{id,status,moved,sourceOrder,cells};
}
// After an edit that changed values in place, rebuilds only the changed rows' models and redraws them where shown.
// Anything another row, a filter, the sort, a comparison or the trace index could read renders in full instead.
function renderChanges(changes){
  const since=dataVersion-1,modelsCurrent=rowModelKey?.[0]===since&&rowModelKey[1]===state.compareWith&&rowModelKey[2]===state.savedRows&&rowModelKey[3]===state.points;
  // The trace index reads N/A in every column, so an edit to or from it is not confined.
  if(changes?.some(({index,id,columns})=>{
    const checks=trace?.checks(),row=state.currentRows[index],before=rowModels.get(id);
    return checks&&[...columns].some(name=>checks.isWord(row[name])||checks.isWord(before?.cells[name]?.new));
  }))return render();
  if(!changes||!modelsCurrent||!confinedToRows(changes,{comparing:diffActive(),qualityOnly:quality.only,ranged:!!rangeSelection,
    idColumn:data.meta.idColumn,sortColumn:state.sort?.column??null,filtered:filterActive,traceColumns:trace?trace.indexColumns(since):new Set()}))return render();
  rowModelKey=[dataVersion,state.compareWith,state.savedRows,state.points];
  const positions=[];
  for(const {index,id} of changes){
    const previous=rowModels.get(id),model=rowModel(id,null,state.currentRows[index],previous.sourceOrder,null,false);
    data.rows[previous.sourceOrder]=model;
    rowModels.set(id,model);
    const position=grid.display.indexOf(previous);
    if(position<0)continue;
    grid.display[position]=model;
    positions.push(position);
  }
  trace?.keepIndex(since);
  trace?.refresh();
  scanQuality();
  redrawRows(positions);
  setRovingFocus();
  trace?.syncSelection(selectedRequirementId(),true);
  trace?.paintStrip();
  renderQualityPanel();
  positionCellEditor();
  syncModeUi();
  renderPackage?.();
}
function canRevertCell(column,cell){
  return developMode()&&diffActive()&&column!==data.meta.idColumn
    &&cell?.changed&&cell.old!==null&&cell.new!==null;
}
function revertSelectedCell(){
  if(state.editingCell)return;
  const row=grid.display[state.focus.row],id=row?.id,column=visibleColumns()[state.focus.column]?.name;
  const cell=row?.cells[column];
  if(!canRevertCell(column,cell))return;
  const current=findCurrentRow(id);
  if(!current)return;
  remember();
  current[column]=cell.old;
  updateDirty();
  render();
  if(!focusRequirement(id,column))restoreSelectedCell();
}
function insertAtBaselinePosition(items,baseline,index,item,identify){
  const positions=new Map(items.map((value,i)=>[identify(value),i]));
  const next=baseline.slice(index+1).find(value=>positions.has(identify(value)));
  items.splice(next?positions.get(identify(next)):items.length,0,item);
}
function restoreDeletedRequirement(){
  if(!developMode()||!diffActive()||state.editingCell)return;
  const id=selectedRequirementId();
  const source=comparisonSource(),baseline=source.rows;
  const index=baseline.findIndex(row=>rowId(row)===id);
  if(index<0||findCurrentRow(id))return;
  const column=visibleColumns()[state.focus.column]?.name;
  const restored=Object.fromEntries(data.source.new.headers.map(name=>[name,baseline[index][name]??""]));
  remember();
  insertAtBaselinePosition(state.currentRows,baseline,index,restored,rowId);
  if(source.kind==="point"){
    const existingIds=new Set(state.comments.map(comment=>comment.id));
    source.comments.forEach((comment,i)=>{
      if(comment.requirementId===id&&!existingIds.has(comment.id)){
        insertAtBaselinePosition(state.comments,source.comments,i,cloneValue(comment),value=>value.id);
      }
    });
  }
  updateDirty();
  render();
  if(!focusRequirement(id,column))restoreSelectedCell();
}
function renderCellEditor(id,column,value,expanded,compact){
  const heading=expanded?`<div class="cell-editor-label">${escapeHtml(column.label)} · ${escapeHtml(id||"New requirement")}</div>`:"";
  return `<form class="cell-editor${expanded?" cell-editor-expanded":""}${compact?" cell-editor-compact":""}" data-cell-editor data-row-id="${escapeHtml(id)}" data-column="${escapeHtml(column.name)}">${heading}<textarea${compact?' rows="1"':""} aria-label="Edit ${escapeHtml(column.label)}">
${escapeHtml(value)}</textarea><div class="cell-suggestions" role="group" aria-label="Suggested values" hidden></div><div class="cell-editor-actions"><button class="apply-edit" type="submit" aria-label="Apply" title="Apply">__ICON_CHECK__</button><button class="cancel-edit" type="button" data-cancel-cell-edit aria-label="Cancel" title="Cancel">__ICON_X__</button></div></form>`;
}
function renderBooleanCell(row,column){
  const on=booleanOn(valueFor(row,column.name));
  return `<span class="bool-cell" role="checkbox" aria-checked="${on}"${developMode()?"":' aria-readonly="true"'} aria-label="${escapeHtml(column.label)} for ${escapeHtml(row.id)}" data-bool-toggle><span class="bool-box" aria-hidden="true"></span></span>`;
}
function toggleBooleanCell(cell){
  const rid=cell.closest("tr")?.dataset.rowId,column=cell.dataset.column,row=findCurrentRow(rid);
  if(!developMode()||state.editingCell||!row||!data.source.new.headers.includes(column)||!booleanApplies(column,trace?.recordType(rid)))return false;
  remember();
  row[column]=booleanToggle(row[column]);
  updateDirty();
  render();
  focusRequirement(rid,column);
  return true;
}
function renderCell(row,column){
  const cell=row.cells[column.name],count=grid.comments.get(commentKey(row.id,column.name))??0;
  const edit=state.editingCell;
  const editor=edit?.rid===row.id&&edit.column===column.name
    ?renderCellEditor(row.id,column,edit.draft??valueFor(row,column.name),edit.expanded,edit.source.defined):"";
  if(editor&&!edit.expanded)return editor;
  let content;if(row.id!==""&&diffActive()&&state.view==="side-by-side"&&(cell.changed||cell.old===null||cell.new===null)){content=`<div class="split"><div class="pane"><span class="pane-label">Old</span>${cell.old===null?'<div class="missing">Not present</div>':cellHtml(cell,column,"oldHtml")}</div><div class="pane"><span class="pane-label">New</span>${cell.new===null?'<div class="missing">Not present</div>':cellHtml(cell,column,"newHtml")}</div></div>`;}else if(row.id===""){
  if(column.name===data.meta.idColumn)content=`<button type="button" class="entry-add" tabindex="-1" data-add-entry aria-label="Add requirement…" title="Add requirement…">__ICON_PLUS__</button>`;
  else if(column.name===requirementColumn){
    content='<span class="entry-hint">Type to add a requirement…</span>';
  }else content="";
}else content=(booleanApplies(column.name,trace?.recordType(row.id))&&renderBooleanCell(row,column))||(!cell.changed&&trace?.cellDisplay(row.id,column.name))||cellHtml(cell,column,"unifiedHtml");const allowed=row.id!==""&&data.options.commentsEnabled&&column.name!==data.meta.idColumn,button=allowed?`<button class="comment-button ${count?'has-comments':''}" data-comment-row="${escapeHtml(row.id)}" data-comment-column="${escapeHtml(column.name)}" aria-label="${count?plural(count,"comment"):'Add comment'} for ${escapeHtml(row.id)}, ${escapeHtml(column.label)}">${count||""}</button>`:"",saved=savedRowIndex.get(row.id),edited=developMode()&&cell.new!==null&&String(saved?.[column.name]??"")!==cell.new;
return `<div class="cell-wrap markdown ${edited?'edited-cell':''}">${content}</div>${button}${editor}`;}
function firstDataColumn(){return diffActive()?2:1;}function statusHead(){return diffActive()?'<th scope="col" role="columnheader" aria-colindex="1" class="heading-cell">Status</th>':"";}function statusFilterHead(){return diffActive()?'<th role="gridcell" aria-colindex="1"><span class="sr-only">Status filters</span></th>':"";}function statusCell(row){return diffActive()?(row.id===""?'<td role="gridcell" aria-colindex="1" class="status-cell"></td>':`<td role="gridcell" aria-colindex="1" class="status-cell"><span class="badge ${row.status}">${row.status}</span>${row.moved?'<small class="order-change">Order changed</small>':""}</td>`):"";}
const resizedColumns=new Set();
function setColumnWidth(column,width){
  const widths=trace?.columnLayout()?.overrides??state.widths;
  widths.set(column,width);
  if(!trace?.columnLayout())resizedColumns.add(column);
}
// Fix every column at its drawn width, so that no other column takes up the slack of the one being resized.
function freezeColumnWidths(){
  for(const cell of headRow.querySelectorAll("th[data-header-column]"))setColumnWidth(cell.dataset.headerColumn,cell.getBoundingClientRect().width);
}
function resetColumnWidths(){
  const layout=trace?.columnLayout();
  resizedColumns.clear();
  if(layout)layout.overrides.clear();
  else state.widths=new Map(data.columns.map(c=>[c.name,configuredPixels(c)]));
}
function renderLayout(){
  const columns=visibleColumns(),status=diffActive()?118:0,layout=trace?.columnLayout();
  const widths=columns.map(column=>layout
    ?layout.overrides.get(column.name)??configuredPixels(column,layout.defaults.get(column.name))
    :state.widths.get(column.name));
  const natural=status+widths.reduce((sum,width)=>sum+width,0);
  const available=$(".table-wrap").clientWidth;
  let target=Math.max(available,natural);
  if(layout){
    const flexible=columns.flatMap(({name,width},i)=>
      layout.flexible.has(name)&&!width&&!layout.overrides.has(name)?[i]:[]);
    if(flexible.length){
      for(const index of flexible)widths[index]+=(target-natural)/flexible.length;
    }else target=natural;
  }else if(target>natural){
    const free=widths.map((width,i)=>resizedColumns.has(columns[i].name)?-1:width);
    const widest=free.indexOf(Math.max(...free));
    if(free[widest]>=0)widths[widest]+=target-natural;
    else target=natural;
  }
  $("#column-widths").innerHTML=(status?'<col style="width:118px">':"")+columns.map((column,i)=>
    `<col data-col-width="${escapeHtml(column.name)}" style="width:${layout?widths[i]:Math.round(widths[i])}px">`).join("");
  table.style.width=`${target}px`;
  table.style.minWidth="0";
  const idWidth=widths[columns.findIndex(column=>column.name===data.meta.idColumn)];
  table.classList.toggle("compact-row-ids",idWidth<=110);
  useLayoutHeights([state.view,status,trace?.viewKey()??"",...columns.map((column,i)=>`${column.name}:${Math.round(widths[i])}`)].join("\u0000"));
  positionCellEditor();
}
function renderBody(){trace?.refresh();scanQuality();const activeFilters=renderActiveFilters();if(!cellDrag){rangeSelection=null;pickedRows.clear();}const rows=sortedRows(),cols=visibleColumns();grid.filteredEmpty=filteredToEmpty(activeFilters,rows.length,data.rows.length);grid.canDrag=canDragRows();grid.display=developMode()&&(!trace||trace.entry())?[...rows,{id:"",status:"unchanged",cells:Object.fromEntries(data.columns.map(c=>[c.name,{old:null,new:""}]))}]:rows;indexComments();drawRows();resultCount.textContent=trace?.gridSummary(rows.length)??`${cols.length} of ${data.columns.length} columns · ${rows.length} of ${data.rows.length} requirements`;$("#comments-only-rows").setAttribute("aria-pressed",String(state.commentsOnly));setRovingFocus();trace?.syncSelection(selectedRequirementId(),true);trace?.paintStrip();renderQualityPanel();positionCellEditor();}
const tableWrap=$(".table-wrap");
tableWrap.tabIndex=-1;
function windowed(){return !grid.printing&&grid.display.length>WINDOW_THRESHOLD;}
function tableScroller(){return tableWrap.scrollHeight>tableWrap.clientHeight+1?tableWrap:document.scrollingElement;}
function viewportBand(){
  const body=tableBody.getBoundingClientRect(),wrap=tableWrap.getBoundingClientRect();
  const top=Math.max(wrap.top,0),bottom=Math.min(wrap.bottom,innerHeight);
  return {top:top-body.top,height:Math.max(0,bottom-top)};
}
function cellContext(range){
  return {canDrag:grid.canDrag,focus:state.focus,bounds:range,wholeRows:!!range?.wholeRows,firstColumn:firstDataColumn()};
}
function rowsHtml(from,to,cols,context){
  let html="";
  for(let index=from;index<to;index++){
    const row=grid.display[index];
    const drag=rowDrag?.shown&&rowDrag.ids.includes(row.id)?" row-drag-source":"",drop=rowDrag?.target===index?" drop-before":"";
    html+=`<tr class="${row.id===""?"entry-row":`row-${row.status}`}${drag}${drop}" data-row-id="${escapeHtml(row.id)}" data-row-index="${index}" aria-rowindex="${ariaRowIndex(index,+grid.filteredEmpty)}">${statusCell(row)}${cols.map((c,ci)=>dataCell(row,c,index,ci,context)).join("")}</tr>`;
  }
  return html;
}
function filteredEmptyRow(){
  if(!grid.filteredEmpty)return "";
  const noun=trace&&trace.recordNoun?trace.recordNoun():"requirements";
  return `<tr class="filtered-empty" aria-rowindex="${GRID_HEAD_ROWS+1}"><td role="gridcell" aria-colindex="1" colspan="${grid.columns}"><strong>No ${noun} match the current filters.</strong> <button type="button" data-clear-filters>Clear filters</button></td></tr>`;
}
function spacerRow(height){return `<tr class="window-spacer" role="presentation" aria-hidden="true"><td colspan="${grid.columns}" style="height:${height}px"></td></tr>`;}
function renderedRows(){return tableBody.querySelectorAll("tr[data-row-index]");}
function decorateRows(rows){paintQualityMarkers(rows);trace?.paintMarkers(rows);trace?.linkGlossary(rows);}
function useLayoutHeights(key){
  if(key===grid.layoutKey)return;
  grid.layoutKey=key;
  grid.heights=grid.layouts.get(key)??new Map();
  grid.layouts.delete(key);
  grid.layouts.set(key,grid.heights);
  while(grid.layouts.size>8)grid.layouts.delete(grid.layouts.keys().next().value);
  grid.stale=true;
  scheduleWindow();
}
function measureRows(){
  let changed=false;
  for(const row of renderedRows()){
    const id=grid.display[+row.dataset.rowIndex].id,height=row.getBoundingClientRect().height;
    if(grid.heights.get(id)!==height){grid.heights.set(id,height);changed=true;}
  }
  if(changed)grid.offsets=rowOffsets(grid.display.map(row=>row.id),grid.heights);
  tableBody.firstElementChild.firstElementChild.style.height=`${grid.offsets[grid.start]}px`;
  tableBody.lastElementChild.firstElementChild.style.height=`${grid.offsets.at(-1)-grid.offsets[grid.end]}px`;
}
function anchorRow(band){return rowElement(windowRange(grid.offsets,band.top,0,0,-1).start);}
function keepInPlace(anchor,before){
  if(!anchor?.isConnected)return;
  const shift=anchor.getBoundingClientRect().top-before;
  if(Math.abs(shift)>.5)tableScroller().scrollTop+=shift;
}
function parkFocus(active){
  if(active&&active!==document.body&&!active.isConnected)tableWrap.focus({preventScroll:true});
}
function redrawRows(positions){
  const cols=visibleColumns(),context=cellContext(currentRange()),active=document.activeElement,drawn=[];
  for(const position of positions){
    const old=rowElement(position);
    if(!old)continue;
    old.insertAdjacentHTML("afterend",rowsHtml(position,position+1,cols,context));
    drawn.push(old.nextElementSibling);
    old.remove();
  }
  decorateRows(drawn);
  if(windowed()&&drawn.length){
    const anchor=anchorRow(viewportBand()),before=anchor?.getBoundingClientRect().top;
    measureRows();
    keepInPlace(anchor,before);
  }
  parkFocus(active);
}
function drawRows(){
  paintedRange=currentRange();
  const cols=visibleColumns(),count=grid.display.length,context=cellContext(paintedRange),active=document.activeElement;
  grid.columns=cols.length+(diffActive()?1:0);
  table.setAttribute("aria-rowcount",ariaRowIndex(count-1,+grid.filteredEmpty));
  table.setAttribute("aria-colcount",grid.columns);
  if(!windowed()){
    grid.start=0;
    grid.end=count;
    tableBody.innerHTML=filteredEmptyRow()+rowsHtml(0,count,cols,context);
    decorateRows(tableBody.rows);
    return;
  }
  grid.offsets=rowOffsets(grid.display.map(row=>row.id),grid.heights);
  const band=viewportBand(),range=windowRange(grid.offsets,band.top,band.height);
  grid.start=range.start;
  grid.end=range.end;
  tableBody.innerHTML=spacerRow(range.top)+rowsHtml(range.start,range.end,cols,context)+spacerRow(range.bottom);
  decorateRows(renderedRows());
  const anchor=anchorRow(band),before=anchor?.getBoundingClientRect().top;
  measureRows();
  keepInPlace(anchor,before);
  parkFocus(active);
}
function scheduleWindow(){if(!grid.frame)grid.frame=requestAnimationFrame(updateWindow);}
function updateWindow(){
  grid.frame=0;
  if(!windowed()||!tableBody.firstElementChild)return;
  if(grid.stale){
    grid.stale=false;
    const anchor=anchorRow(viewportBand()),before=anchor?.getBoundingClientRect().top;
    measureRows();
    keepInPlace(anchor,before);
  }
  const band=viewportBand(),near=windowRange(grid.offsets,band.top,band.height,5,-1);
  if(near.start>=grid.start&&near.end<=grid.end)return;
  const {start,end}=windowRange(grid.offsets,band.top,band.height,WINDOW_OVERSCAN,-1);
  const keptStart=Math.max(start,grid.start),keptEnd=Math.min(end,grid.end);
  if(keptStart>=keptEnd){drawRows();return;}
  const active=document.activeElement,cols=visibleColumns(),context=cellContext(paintedRange);
  const anchor=rowElement(keptStart),before=anchor.getBoundingClientRect().top;
  for(const row of renderedRows()){
    const index=+row.dataset.rowIndex;
    if(index<start||index>=end)row.remove();
  }
  anchor.insertAdjacentHTML("beforebegin",rowsHtml(start,keptStart,cols,context));
  rowElement(keptEnd-1).insertAdjacentHTML("afterend",rowsHtml(keptEnd,end,cols,context));
  grid.start=start;
  grid.end=end;
  decorateRows([...renderedRows()].filter(row=>+row.dataset.rowIndex<keptStart||+row.dataset.rowIndex>=keptEnd));
  measureRows();
  keepInPlace(anchor,before);
  parkFocus(active);
}
function revealRow(index){
  if(!windowed()||(index>=grid.start&&index<grid.end))return;
  const band=viewportBand();
  tableScroller().scrollTop+=grid.offsets[index]-band.top-band.height/3;
  updateWindow();
}
tableWrap.addEventListener("scroll",scheduleWindow,{passive:true});
window.addEventListener("scroll",scheduleWindow,{passive:true});
window.addEventListener("resize",scheduleWindow);
window.addEventListener("beforeprint",()=>{
  if(tableWrap.hidden||!windowed())return;
  grid.printing={focused:tableBody.contains(document.activeElement)};
  drawRows();
});
window.addEventListener("afterprint",()=>{
  if(!grid.printing)return;
  const {focused}=grid.printing;
  grid.printing=false;
  drawRows();
  if(focused)cellElement(state.focus.row,state.focus.column)?.focus({preventScroll:true});
});
function renderCompareMenu(){
  const baselines=data.baselines??[],hasOld=data.meta.mode==="diff"&&Boolean(data.source.old),box=$("#compare-baselines"),old=$("#compare-old");
  $("#compare-menu").hidden=!developMode()&&!hasOld&&!baselines.length;
  old.hidden=!hasOld;
  const point=$("#compare-point");
  point.hidden=!state.points.point;
  point.textContent=state.points.point?.label??"";
  if(hasOld)old.textContent=data.meta.oldFilename??"Old version";
  if(!box.childElementCount)for(const baseline of baselines){
    const button=document.createElement("button");
    button.type="button";
    button.dataset.compare="baseline:"+baseline.name;
    button.textContent=`${baseline.name} · ${baseline.created.slice(0,10)}`;
    box.append(button);
  }
  for(const button of $("#compare-menu").querySelectorAll("[data-compare]"))button.setAttribute("aria-pressed",String(button.dataset.compare===(state.compareWith??"none")));
  const active=baselineByKey(state.compareWith),line=$("#comparison-line");
  line.hidden=!active;
  line.replaceChildren();
  if(!active)return;
  line.append(`Comparing with ${active.name} (${active.produces}, ${active.created.slice(0,10)}) · ${active.hash.slice(0,"sha256:".length+12)}`);
  if(!active.hashOk){
    const warning=document.createElement("span");
    warning.className="warning";
    warning.textContent=" · content does not match its recorded hash";
    line.append(warning);
  }
}
function syncModeUi(){
  const comparison=$("#review-comparison");
  comparison.hidden=!data.options.reviewComparison;
  comparison.textContent=state.compareWith===null?`Show changes since ${data.meta.comparedSince??"last save"}`:"Show current requirements";
  if(trace){
    for(const id of ["add-end","add-above","add-below"])$("#"+id).disabled=!trace.entry();
    for(const id of ["move-up","move-down"])$("#"+id).disabled=trace.scoped();
    $("#rename-requirement").disabled=trace.pageView();
  }
  document.querySelectorAll(".develop-only").forEach(el=>el.hidden=!developMode());document.querySelectorAll(".diff-only").forEach(el=>el.hidden=!diffActive());if(!data.options.commentsEnabled)document.querySelectorAll(".comments-only").forEach(el=>el.hidden=true);renderCompareMenu();$("#undo-edit").disabled=!state.undo.length;$("#redo-edit").disabled=!state.redo.length;}function render(){rebuildRows();renderLayout();renderHead();renderBody();$("#view-toggle").textContent=state.view==="unified"?"Side-by-side view":"Unified view";renderColumnChooser();renderStatusControls();syncModeUi();renderPackage?.();}function renderBodyOnly(){renderBody();renderColumnChooser();}
// Rows and comments are flat records of primitive values, so a per-record spread is a full copy that shares the strings.
function cloneRecords(records){return records.map(record=>({...record}));}
function sameRecord(x,y){
  if(x===y)return true;
  let count=0;
  for(const key in x){const value=x[key];if(value!==y[key]||(value===undefined&&!Object.hasOwn(y,key)))return false;count++;}
  for(const key in y)count--;
  return !count;
}
function sameRecords(a,b){
  if(a.length!==b.length)return false;
  for(let i=0;i<a.length;i++)if(!sameRecord(a[i],b[i]))return false;
  return true;
}
// Each record whose values differ, with its position and the columns that differ, or null when the lists do not
// hold the same ids in the same order.
function changedRecords(before,after,idOf){
  if(before.length!==after.length)return null;
  const changes=[];
  for(let index=0;index<before.length;index++){
    const x=before[index],y=after[index];
    if(sameRecord(x,y))continue;
    const id=idOf(y);
    if(idOf(x)!==id)return null;
    const columns=new Set();
    for(const key in x)if(x[key]!==y[key]||!Object.hasOwn(y,key))columns.add(key);
    for(const key in y)if(!Object.hasOwn(x,key))columns.add(key);
    changes.push({index,id,columns});
  }
  return changes;
}
// Whether redrawing the changed rows alone shows the same table as a full render: no changed column may decide row
// order, row membership, a comparison status or the trace index (traceColumns null means it reads every column).
function confinedToRows(changes,{comparing,qualityOnly,ranged,idColumn,sortColumn,filtered,traceColumns}){
  if(comparing||qualityOnly||ranged||!traceColumns)return false;
  for(const {columns} of changes){
    for(const column of columns){
      if(column===idColumn||column===sortColumn||filtered(column)||traceColumns.has(column))return false;
    }
  }
  return true;
}
// Every edit to rows, comments, quality review or decisions reports here, so caches of derived data key off this counter.
let dataVersion=0;
function updateDirty(){
  dataVersion++;
  state.requirementsDirty=!sameRecords(state.currentRows,state.savedRows);
  state.commentsDirty=!sameRecords(state.comments,state.savedComments);
  state.qualityDirty=JSON.stringify(state.qualityReview)!==JSON.stringify(state.savedQualityReview);
  state.decisionsDirty=JSON.stringify(state.decisions)!==JSON.stringify(state.savedDecisions);
  state.dirty=state.requirementsDirty||state.commentsDirty||state.qualityDirty||state.decisionsDirty;
  const changed=[];
  if(state.requirementsDirty)changed.push("requirements");
  if(state.commentsDirty)changed.push("comments");
  if(state.decisionsDirty)changed.push("decisions");
  if(state.qualityDirty)changed.push("quality settings and dismissals (save a report copy)");
  const label=changed.length?"Unsaved "+changed.join(" and "):"";
  $("#dirty-details").textContent=label;
  const announcement=$("#dirty-announcement"),indicator=$("#dirty-indicator");
  if(announcement.textContent!==label)announcement.textContent=label;
  indicator.hidden=!state.dirty;
  if(!state.dirty)indicator.open=false;
  scheduleAutosave();
  draftChanged();
}
window.addEventListener("beforeunload",event=>{if(!state.dirty)return;event.preventDefault();event.returnValue="";});
function setDirty(value){if(!value){state.savedComments=cloneValue(state.comments);state.savedDecisions=cloneValue(state.decisions);}updateDirty();}
function historySnapshot(){return {rows:cloneRecords(state.currentRows),comments:cloneRecords(state.comments)};}
function remember(){state.undo.push(historySnapshot());if(state.undo.length>100)state.undo.shift();state.redo=[];}
// Takes ownership of the snapshot's arrays; callers pass records nothing else holds.
// A snapshot may carry the quality review. It changes markers the row render does not repaint, so a change to it repaints in full.
function restoreHistory(snapshot){
  const reviewChanged=snapshot.qualityReview!==undefined&&JSON.stringify(snapshot.qualityReview)!==JSON.stringify(state.qualityReview);
  const changes=!state.editingCell&&!reviewChanged&&sameRecords(state.comments,snapshot.comments)?changedRecords(state.currentRows,snapshot.rows,rowId):null;
  if(changes){
    // Restore values into the live records so records keep their identity, which the trace index relies on.
    for(const {index} of changes){
      const live=state.currentRows[index],restored=snapshot.rows[index];
      for(const key in live)if(!Object.hasOwn(restored,key))delete live[key];
      Object.assign(live,restored);
    }
  }else{
    state.currentRows=snapshot.rows;
    state.comments=snapshot.comments;
  }
  if(reviewChanged)state.qualityReview=snapshot.qualityReview;
  state.editingCell=null;
  updateDirty();
  renderChanges(changes);
}
function undoEdit(){if(!state.undo.length)return;state.redo.push(historySnapshot());restoreHistory(state.undo.pop());}
function redoEdit(){if(!state.redo.length)return;state.undo.push(historySnapshot());restoreHistory(state.redo.pop());}
function selectedRequirementId(){return grid.display[state.focus.row]?.id||null;}function findCurrentRow(id){return state.currentRows.find(row=>rowId(row)===id);}function validateNewId(value,current=null){const id=String(value??"").trim();if(!id){alert("The ID cannot be empty.");return null;}if(trace&&id.includes(";")){alert("A traceable ID cannot contain a semicolon.");return null;}if(state.currentRows.some(row=>rowId(row)===id&&rowId(row)!==current)){alert(`ID ${id} already exists.`);return null;}return id;}
function nextRecordId(preferredPrefix=null){
  const rows=[...state.currentRows,...state.savedRows,...(data.source.old?.rows??[])];
  const families=new Map();
  for(const row of rows){
    const match=rowId(row).match(/^(.*?)([0-9]+)$/);
    if(!match)continue;
    const [,prefix,digits]=match;
    if(trace&&prefix.includes(";"))continue;
    const family=families.get(prefix)??{count:0,max:0n,width:0};
    if(!trace||traceType(row)!=="Term")family.count++;
    const number=BigInt(digits);
    if(number>family.max)family.max=number;
    family.width=Math.max(family.width,digits.length);
    families.set(prefix,family);
  }
  const prefix=preferredPrefix??[...families].filter(([,family])=>family.count)
    .sort((a,b)=>b[1].count-a[1].count)[0]?.[0]??"REQ-";
  const family=families.get(prefix)??{max:0n,width:3};
  return prefix+String(family.max+1n).padStart(family.width,"0");
}
function newRequirement(id){
  return Object.fromEntries(data.source.new.headers.map(header=>[header,header===data.meta.idColumn?id:""]));
}
function focusRequirement(id,column,keepSelection=false){
  const row=displayIndex(id),columns=visibleColumns();
  if(row<0||!columns.length)return null;
  let index=columns.findIndex(c=>c.name===column);
  if(index<0)index=Math.max(0,columns.findIndex(c=>c.name!==data.meta.idColumn));
  focusGridCell(row,index,keepSelection);
  return cellElement(row,index);
}
function addRequirement(position){
  if(state.editingCell||(trace&&!trace.entry()))return;
  const selected=state.currentRows.findIndex(row=>rowId(row)===selectedRequirementId());
  if(selected<0&&position!=="end"){alert("Select a current record first.");return;}
  const proposed=prompt(`New requirement ID (${data.meta.idColumn}):`,nextRecordId());
  if(proposed===null)return;
  const id=validateNewId(proposed);
  if(!id)return;
  const index=position==="end"?state.currentRows.length:selected+(position==="below"?1:0);
  remember();
  const row=newRequirement(id);
  trace?.allocate(row);
  state.currentRows.splice(index,0,row);
  state.sort=null;
  updateDirty();
  render();
  let cell=focusRequirement(id,trace?"Requirement":undefined);
  if(!cell){
    state.filters.clear();
    state.valueFilters.clear();
    state.commentsOnly=false;
    state.idFilter=null;
    state.statuses.add(state.compareWith!==null?"added":"unchanged");
    render();
    cell=focusRequirement(id,trace?"Requirement":undefined);
  }
  if(cell)startCellEdit(cell,{selection:"all"});
}
function handleSpreadsheetRowShortcut(event){
  const command=event.ctrlKey||event.metaKey;
  const direction=event.key==="ArrowUp"?-1:event.key==="ArrowDown"?1:0;
  if(event.shiftKey&&direction&&event.altKey&&!command){
    event.preventDefault();
    moveRequirement(direction,event.repeat);
    return true;
  }
  let action;
  if(event.shiftKey&&direction&&command&&!event.altKey){
    action=direction<0?"add-above":"add-below";
  }else if(command&&!event.shiftKey&&!event.altKey&&["Backspace","Delete"].includes(event.key)){
    action="delete-requirement";
  }else if(!command&&!event.shiftKey&&!event.altKey&&["Backspace","Delete"].includes(event.key)){
    event.preventDefault();
    if(!event.repeat)clearSelectedCells();
    return true;
  }
  if(!action)return false;
  event.preventDefault();
  if(!event.repeat)$(`#${action}`).click();
  return true;
}
function moveRequirement(delta,repeat=false){
  if(!developMode()||state.editingCell)return;
  if(trace?.scoped()){
    if(!repeat)alert("Use All requirements or All fields and clear the system filter before reordering.");
    return;
  }
  const {top,bottom}=selectionBounds();
  if(top===bottom){
    const id=selectedRequirementId();
    const index=(trace?.rowOrderIds()??state.currentRows.map(rowId)).indexOf(id);
    reorderRequirement(index,index+delta,1,null,true);
    return;
  }
  if(!canDragRows()){
    if(!repeat)alert("To move several rows, use the normal view in source order with no filters.");
    return;
  }
  const movePosition=position=>({...position,row:position.row+delta});
  const selection={...rangeSelection,anchor:movePosition(rangeSelection.anchor),
    extent:movePosition(rangeSelection.extent)};
  reorderRequirement(top,top+delta,bottom-top+1,selection,true);
}
function reorderRequirement(index,target,count=1,selection=null,keepGrid=false){
  const order=trace?.rowOrderIds();
  const length=order?.length??state.currentRows.length;
  if(index<0||index+count>length||target<0||target>length-count||index===target)return;
  const id=order?.[index]??rowId(state.currentRows[index]);
  const column=visibleColumns()[state.focus.column]?.name;
  const moveInPlace=keepGrid&&Math.abs(target-index)===1&&canDragRows();
  const ids=order&&new Set(order);
  remember();
  moveRowsInOrder(state.currentRows,rowId,ids,index,target,count);
  state.sort=null;
  if(moveInPlace){
    moveRenderedRows(index,target,count,selection,ids);
    updateDirty();
    syncModeUi();
    return;
  }
  updateDirty();
  render();
  if(selection){
    rangeSelection=selection;
    focusGridCell(selection.extent.row,selection.extent.column,true);
  }else focusRequirement(id,column);
}
function moveRowsInOrder(rows,identify,ids,index,target,count){
  if(!ids){
    rows.splice(target,0,...rows.splice(index,count));
    return;
  }
  const slots=[];
  rows.forEach((row,i)=>{if(ids.has(identify(row)))slots.push(i);});
  const ordered=slots.map(slot=>rows[slot]);
  ordered.splice(target,0,...ordered.splice(index,count));
  slots.forEach((slot,i)=>{rows[slot]=ordered[i];});
}
function moveRenderedRows(index,target,count,selection,ids){
  const delta=target-index;
  const first=Math.min(index,target);
  const last=Math.max(index,target)+count-1;
  const elements=[];
  for(let row=first;row<=last;row++)elements.push(rowElement(row));
  const drawn=elements.every(Boolean);
  if(drawn){
    // Move the neighboring row around the block so the focused cell stays attached.
    if(delta<0)tableBody.insertBefore(elements[0],elements.at(-1).nextSibling);
    else tableBody.insertBefore(elements.at(-1),elements[0]);
    elements.splice(target-first,0,...elements.splice(index-first,count));
  }
  moveRowsInOrder(data.rows,row=>row.id,ids,index,target,count);
  moveRowsInOrder(grid.display,row=>row.id,null,index,target,count);
  if(ids)data.rows.forEach((row,index)=>{row.sourceOrder=index;});
  for(let row=first;row<=last;row++){
    if(!ids)data.rows[row].sourceOrder=row;
    if(!drawn)continue;
    const element=elements[row-first];
    element.dataset.rowIndex=row;
    for(const cell of element.cells)cell.dataset.rowIndex=row;
  }
  if(windowed())grid.offsets=rowOffsets(grid.display.map(row=>row.id),grid.heights);
  if(selection)rangeSelection=selection;
  else if(rangeSelection){
    rangeSelection.anchor.row+=delta;
    rangeSelection.extent.row+=delta;
  }
  if(paintedRange){paintedRange.top+=delta;paintedRange.bottom+=delta;}
  state.focus.row+=delta;
  if(!drawn){
    drawRows();
    focusGridCell(state.focus.row,state.focus.column,true);
    return;
  }
  const cell=cellElement(state.focus.row,state.focus.column);
  if(document.activeElement!==cell)cell.focus({preventScroll:true});
  ensureCellVisible(cell);
}
function renameRequirement(){
  if(!developMode()||state.editingCell)return;
  const oldId=selectedRequirementId(),row=oldId&&findCurrentRow(oldId);
  const kind=trace?"record":"requirement";
  if(!row){alert(`Select a current ${kind} before renaming it.`);return;}
  const proposed=prompt(`Rename ${kind} ${oldId}:`,oldId);
  if(proposed===null)return;
  const id=validateNewId(proposed,oldId);
  if(!id||id===oldId)return;
  const links=trace?.incomingChanges(oldId,id)??[];
  remember();
  for(const change of links)change.row[change.field]=change.value;
  row[data.meta.idColumn]=id;
  for(const comment of state.comments)if(comment.requirementId===oldId)comment.requirementId=id;
  if(state.commentContext?.rid===oldId)state.commentContext.rid=id;
  trace?.rename(oldId,id);
  const column=visibleColumns()[state.focus.column]?.name;
  updateDirty();
  render();
  focusRequirement(id,column);
}
function recordKind(type){
  if(!trace)return "requirement";
  const value=type?.trim();
  if(value==="")return "requirement";
  return ["Requirement","System","Need","Source","Term","Test","Test plan","Verification activity"].includes(value)?value.toLowerCase():"record";
}
function deleteSelectedRecord(){
  if(!developMode()||state.editingCell)return;
  const id=selectedRequirementId(),row=id&&findCurrentRow(id);
  if(!row)return;
  const kind=recordKind(row.Type);
  if(kind==="system"){
    trace.openDeletion(id);
    return;
  }
  const name=kind==="requirement"?id:row.Name?.trim()||id;
  const commentCount=state.comments.filter(c=>c.requirementId===id).length;
  const links=(trace?.incomingChanges(id,null)??[]).filter(change=>rowId(change.row)!==id);
  const comments=commentCount?` and its ${commentCount} attached comment${commentCount===1?"":"s"}`:"";
  const affected=links.length
    ?`\n\nThe following records reference ${id}. Confirm to remove these links as part of the deletion.\n`
      +links.map(({row,field})=>`${rowId(row)} · ${field}`).join("\n")
    :"";
  if(!confirm(`Delete ${kind} ${name}${comments}?${affected}`))return;
  deleteRecord(id,links);
}
function deleteRecord(id,links){
  const index=state.currentRows.findIndex(row=>rowId(row)===id);
  if(index<0)return;
  remember();
  for(const change of links)change.row[change.field]=change.value;
  state.currentRows.splice(index,1);
  state.comments=state.comments.filter(c=>c.requirementId!==id);
  updateDirty();
  render();
}
function fitCompactEditor(){
  const textarea=tableBody.querySelector(".cell-editor-compact textarea");
  if(!textarea)return;
  textarea.style.height="auto";
  textarea.style.height=`${textarea.scrollHeight+2}px`;
}
function positionCellEditor(){
  if(!state.editingCell?.expanded){fitCompactEditor();return;}
  const form=tableBody.querySelector(".cell-editor-expanded");
  if(!form)return;
  const cell=form.closest("[data-grid-cell]").getBoundingClientRect();
  const bounds=$(".table-wrap").getBoundingClientRect(),margin=8;
  const leftEdge=Math.max(margin,bounds.left+margin);
  const rightEdge=Math.min(document.documentElement.clientWidth,bounds.right)-margin;
  const width=Math.max(0,Math.min(360,rightEdge-leftEdge));
  form.style.width=`${width}px`;
  fitCompactEditor();
  form.style.left=`${Math.max(leftEdge,Math.min(cell.left,rightEdge-width))}px`;
  form.style.top=`${Math.max(margin,Math.min(cell.top+margin,innerHeight-form.offsetHeight-margin))}px`;
}
window.addEventListener("resize",()=>{if(trace?.columnLayout())renderLayout();else positionCellEditor();});
window.addEventListener("scroll",positionCellEditor);
$(".table-wrap").addEventListener("scroll",positionCellEditor);
for(const type of ["click","keyup"])document.addEventListener(type,event=>{
  if(state.editingCell?.source.multiple&&event.target.matches("[data-cell-editor] textarea"))updateCellSuggestions(event.target.form);
});
function updateCellSuggestions(form){
  const list=form.querySelector(".cell-suggestions");
  const textarea=form.querySelector("textarea");
  const {source}=state.editingCell;
  const matches=matchSuggestions(source,textarea.value,textarea.selectionStart);
  list.replaceChildren(...matches.map(({value,detail})=>{
    const button=document.createElement("button");
    button.type="button";
    button.tabIndex=-1;
    const name=document.createElement("span");
    name.textContent=value;
    button.append(name);
    if(detail){
      const note=document.createElement("small");
      note.className="suggestion-detail";
      note.textContent=detail;
      button.append(note);
      button.title=detail;
      button.setAttribute("aria-description",detail);
    }
    button.addEventListener("click",()=>{
      const chosen=chooseSuggestion(source,textarea.value,textarea.selectionStart,value);
      textarea.value=chosen.text;
      if(chosen.commit)return applyCellEdit(form);
      state.editingCell.draft=chosen.text;
      textarea.setSelectionRange(chosen.caret,chosen.caret);
      textarea.focus();
      updateCellSuggestions(form);
    });
    return button;
  }));
  list.hidden=!matches.length;
  positionCellEditor();
}
function startCellEdit(cell,{selection="start",initialText}={}){
  const rid=cell?.closest("tr")?.dataset.rowId,column=cell?.dataset.column;
  if(!developMode()||state.editingCell||column===data.meta.idColumn||!data.source.new.headers.includes(column)||(rid!==""&&!findCurrentRow(rid)))return;
  if(booleanApplies(column,trace?.recordType(rid)))return (initialText===undefined||initialText===" ")&&toggleBooleanCell(cell);
  rangeSelection=null;
  paintSelection();
  const expanded=cell.getBoundingClientRect().width<220;
  const source=suggestionSource(trace?.valueRule(column),state.currentRows,column);
  state.editingCell={rid,column,expanded,source};
  const editor=renderCellEditor(rid,visibleColumns()[+cell.dataset.columnIndex],findCurrentRow(rid)?.[column]??"",expanded,source.defined);
  if(expanded)cell.insertAdjacentHTML("beforeend",editor);
  else cell.innerHTML=editor;
  ensureCellVisible(cell);
  positionCellEditor();
  const textarea=cell.querySelector("textarea");
  textarea.focus({preventScroll:true});
  if(initialText!==undefined){
    textarea.value=initialText;
    state.editingCell.draft=initialText;
  }else{
    if(selection==="auto"){
      const name=column.trim().toLowerCase();
      const categorical=["category","priority","verification method","type"].includes(name);
      const narrative=["requirement","requirement text","acceptance criteria","rationale"].includes(name)
        ||column===state.qualityReview.settings.requirement_column;
      selection=!narrative&&(categorical||(expanded&&source.items.length))?"all":"end";
    }
    if(selection==="all")textarea.select();
    else if(selection==="end"){
      const end=textarea.value.length;
      textarea.setSelectionRange(end,end);
    }
  }
  updateCellSuggestions(textarea.form);
  return true;
}
function cancelCellEdit(){
  const {rid,column}=state.editingCell;
  state.editingCell=null;
  render();
  focusRequirement(rid,column);
}
// Text a user typed or pasted becomes a value without trailing whitespace, but a value the user left as it was stays byte for byte.
function committedValue(text,stored){
  const value=text.replace(/\r\n?/g,"\n"),before=String(stored??"");
  return value===before.replace(/\r\n?/g,"\n")?before:value.trimEnd();
}
function applyCellEdit(form,next,continueAtEntry=false){
  const sameRow=next?.row===cellPosition(form.closest("[data-grid-cell]")).row;
  const nextId=next&&grid.display[next.row]?.id;
  const nextColumn=next&&visibleColumns()[next.column]?.name;
  let id=form.dataset.rowId;
  const column=form.dataset.column,row=findCurrentRow(id);
  const value=committedValue(form.querySelector("textarea").value,row?.[column]);
  let changes=null;
  if(id===""&&value){
    remember();
    id=nextRecordId();
    const added=newRequirement(id);
    trace?.allocate(added);
    added[column]=value;
    state.currentRows.push(added);
  }else if(row&&String(row[column]??"")!==value){
    const before=String(row[column]??"");
    remember();
    row[column]=value;
    trace?.followValueRename(row,column,before);
    changes=changedRecords(state.undo.at(-1).rows,state.currentRows,rowId);
  }else if(row){
    changes=[];
  }
  if(form.dataset.rowId==="")changes=null;
  // The edited row always redraws to close its editor.
  else if(changes&&!changes.some(change=>change.id===id))changes.push({index:state.currentRows.indexOf(row),id,columns:new Set()});
  state.editingCell=null;
  updateDirty();
  renderChanges(changes);
  if(next&&focusRequirement(sameRow?id:nextId,nextColumn))return;
  if(continueAtEntry&&form.dataset.rowId===""&&id!==""&&focusRequirement("",column))return;
  if(!focusRequirement(id,column))restoreSelectedCell();
}
function exportedComments(id,comments){return comments.filter(c=>c.requirementId===id).sort(byInstant).map(c=>({column:c.column,initials:c.initials,created:c.created,modified:c.modified||null,text:c.text}));}function commentsText(list){return list.map(c=>`[${c.modified||c.created}] [${c.initials}] [${c.column}]\n${c.text}`).join("\n\n---\n\n");}function makeCsv(snapshot){const headers=[...data.source.new.headers],commentColumn=data.options.commentsColumn||"Comments";if(data.options.commentsEnabled&&headers.includes(commentColumn)){alert(`Cannot export comments because the CSV already has a ${commentColumn} column.`);return null;}if(data.options.commentsEnabled)headers.push(commentColumn);const rows=snapshot.rows.map(source=>{const row={...source};if(data.options.commentsEnabled){const list=exportedComments(rowId(source),snapshot.comments);row[commentColumn]=data.options.commentsFormat==="text"?commentsText(list):JSON.stringify(list);}return row;});return csvText(headers,rows,data.options.csvDelimiter||",");}
function currentSnapshot(){
  return {rows:cloneValue(state.currentRows),comments:cloneValue(state.comments),decisions:cloneValue(state.decisions),qualityReview:cloneValue(state.qualityReview)};
}
let csvHandle=null,writingCsv=false,autosaveTimer=null;
function scheduleAutosave(){
  clearTimeout(autosaveTimer);
  if(!developMode()||!$("#autosave").checked)return;
  if(csvHandle&&(state.requirementsDirty||state.commentsDirty)&&!writingCsv){
    autosaveTimer=setTimeout(()=>{if(!state.editingCell)saveCsv(false,true);},1200);
  }
}
function setComparisonPoint(){
  if(state.editingCell){
    $("#save-status").textContent="Apply or cancel the cell edit before setting a comparison point";
    return;
  }
  const {rows,comments}=currentSnapshot(),time=new Date().toLocaleTimeString();
  state.points={...state.points,point:comparisonPoint(`Comparison point at ${time}`,`the comparison point at ${time}`,rows,comments)};
  render();
  $("#save-status").textContent=`Comparison point set at ${time}`;
}
function markSaved(snapshot,message,automatic=false){
  state.savedRows=snapshot.rows;
  state.savedComments=snapshot.comments;
  state.savedDecisions=snapshot.decisions;
  updateDirty();
  if(!automatic)state.points={...state.points,saved:comparisonPoint("Last save","last save",snapshot.rows,snapshot.comments)};
  if(state.points[state.compareWith]&&!state.editingCell)render();
  $("#save-status").textContent=message;
}
async function saveCsv(saveAs=false,automatic=false){
  if(writingCsv||!developMode())return;
  if(state.editingCell){
    if(!automatic)$("#save-status").textContent="Apply or cancel the cell edit before saving";
    return;
  }
  clearTimeout(autosaveTimer);
  writingCsv=true;
  let writer,succeeded=false;
  try{
    const filename=data.meta.newFilename||`${data.meta.baseFilename}.csv`;
    let handle=saveAs?null:csvHandle;
    if(!handle&&typeof window.showSaveFilePicker==="function"){
      try{
        handle=await window.showSaveFilePicker({suggestedName:filename,types:[{description:"CSV file",accept:{"text/csv":[".csv"]}}]});
      }catch(error){
        if(error.name==="AbortError")return;
        if(!["SecurityError","NotAllowedError"].includes(error.name))throw error;
      }
    }
    const snapshot=currentSnapshot(),source=makeCsv(snapshot);
    if(source===null)return;
    const blob=new Blob([source],{type:"text/csv;charset=utf-8"});
    if(handle){
      writer=await handle.createWritable();
      await writer.write(blob);
      await writer.close();
      csvHandle=handle;
      succeeded=true;
      markSaved(snapshot,`${automatic?"CSV autosaved":"CSV saved"} at ${new Date().toLocaleTimeString()}`,automatic);
    }else{
      downloadBlob(blob,filename);
      markSaved(snapshot,"CSV download initiated");
    }
  }catch(error){
    try{await writer?.abort();}catch{}
    if(automatic)csvHandle=null;
    $("#save-status").textContent=`CSV save failed: ${error.message}`;
  }finally{
    writingCsv=false;
    if(state.dirty&&csvHandle&&$("#autosave").checked&&!state.editingCell&&succeeded)scheduleAutosave();
  }
}
$("#autosave").addEventListener("change",()=>{scheduleAutosave();draftChanged();});
function prepareReviewCopy(clone,embedded,withChanges){
  const rows=byId(embedded.source.new.rows);
  const counts={added:0,removed:0,changed:0,unchanged:0};
  embedded.meta={...embedded.meta,documentMode:"review",mode:"snapshot",
    generated:localTimestamp(),oldFilename:null,counts};
  embedded.options={...embedded.options,reviewerInitials:""};
  embedded.columns=embedded.columns.filter(column=>!column.oldOnly)
    .map(column=>({...column,newOnly:false}));
  embedded.comments=embedded.comments.filter(comment=>rows.has(comment.requirementId));
  embedded.qualityReview.dismissals=embedded.qualityReview.dismissals.filter(({id,column,value})=>
    rows.get(id)?.[column]===value);

  if(withChanges){
    embedded.meta.mode="diff";
    const key=state.points[state.compareWith]?state.compareWith:"saved",point=state.points[key];
    embedded.meta.oldFilename=key==="saved"?"Last saved version":point.label;
    embedded.meta.comparedSince=point.since;
    Object.assign(embedded.options,{reviewComparison:true,initialChangesOnly:true,
      includeUnchanged:true,initialView:state.view});
    embedded.source.old={headers:embedded.source.new.headers,rows:point.rows};
    embedded.diffStatus=diffStatuses(comparisonSource(key),{includeMoves:true});
    for(const status of Object.values(embedded.diffStatus))counts[status]++;
    const retained=new Set(embedded.comments.map(comment=>comment.id));
    for(const comment of point.comments){
      if(embedded.diffStatus[comment.requirementId]==="removed"&&!retained.has(comment.id)){
        embedded.comments.push(comment);
      }
    }
  }else{
    counts.unchanged=rows.size;
    embedded.meta.ignoredColumns=[];
    embedded.source.old=null;
    delete embedded.diffStatus;
  }
  const badge=clone.querySelector("#document-mode");
  badge.classList.replace("develop","review");
  badge.textContent="Review mode";
  const comparison=withChanges?` · Changes since ${embedded.meta.comparedSince}`:"";
  const description=`Source: ${embedded.meta.newFilename}${comparison} · Generated ${embedded.meta.generated}`;
  clone.querySelector("#metadata").textContent=description;
  clone.querySelector(".report-info summary").title=description;
  clone.querySelector(".print-details").textContent=description;
  clone.querySelector(".report-info .summary").replaceChildren();
  clone.querySelector("#reviewer-label").textContent="Set initials";
  clone.querySelector("#reviewer-details summary").setAttribute("aria-label","Set reviewer initials");
  clone.querySelectorAll(".develop-only,.diff-only").forEach(element=>element.hidden=true);
}
function saveReportCopy({forReview=false,withChanges=false}={}){
  if(writingCsv||(forReview&&!developMode()))return;
  if(state.editingCell){
    $("#save-status").textContent="Apply or cancel the cell edit before saving";
    return;
  }
  const initials=forReview?"":reviewerInitials();
  let token="";
  if(!forReview&&data.options.commentsEnabled){
    if(!validInitials(initials)){
      alert("Enter 1–16 reviewer initials before saving.");
      focusReviewerInitials();
      return;
    }
    token=filenameInitials(initials);
    persistReviewerInitials();
    data.options.reviewerInitials=initials;
  }

  const clone=document.documentElement.cloneNode(true),snapshot=currentSnapshot();
  const embedded={...data,comments:snapshot.comments,...(data.package&&{decisions:snapshot.decisions}),qualityReview:snapshot.qualityReview,
    source:{...data.source,new:{...data.source.new,rows:snapshot.rows}}};
  embedded.options={...data.options,columnOrders:Object.fromEntries(columnOrders)};
  delete embedded.rows;
  if(forReview)prepareReviewCopy(clone,embedded,withChanges);
  else if(data.meta.mode==="diff")embedded.diffStatus=diffStatuses(comparisonSource("old"),{
    includeMoves:data.options.reviewComparison,includeUnchanged:data.options.includeUnchanged});
  clone.querySelector("#reqtable-data").textContent=safeJson(embedded);

  for(const id of ["requirements-body","heading-row","filter-row","column-widths","column-list",
    "active-filter-list","table-context-menu","row-drag-preview","comment-list","quality-findings",
    "quality-count","quality-dismiss-description","quick-comment","comment-hover","value-filter-popover",
    "finding-popover-title","finding-popover-list","finding-popover-actions",
    "compare-point","dirty-details","dirty-announcement","save-status","draft-message"]){
    clone.querySelector("#"+id).replaceChildren();
  }
  for(const id of ["table-context-menu","row-drag-preview","quality-panel","quick-comment","comment-hover",
    "value-filter-popover","finding-popover","review-panel","dirty-indicator","draft-banner"]){
    clone.querySelector("#"+id).hidden=true;
  }
  trace?.clearCopy(clone);
  if(data.package)packageClearCopy(clone);
  clone.querySelectorAll("details[open],dialog[open]").forEach(element=>element.removeAttribute("open"));
  clone.querySelector("#quality-dismiss-reason").replaceChildren();
  clone.querySelector("#reviewer-initials").setAttribute("value",initials);
  for(const option of clone.querySelector("#keyboard-mode").options){
    option.toggleAttribute("selected",option.value===keyboardMode.value);
  }

  const kind=forReview?(withChanges?"changes-for-review":"for-review"):developMode()?"developed":"reviewed";
  const suffix=token?`-${token}`:"";
  const filename=`${data.meta.baseFilename}-${kind}${suffix}-${filenameTimestamp()}.html`;
  downloadBlob(new Blob(['<!doctype html>\n'+clone.outerHTML],{type:"text/html;charset=utf-8"}),filename);
  if(forReview){
    $("#save-status").textContent="Review copy download initiated";
  }else{
    state.savedQualityReview=snapshot.qualityReview;
    markSaved(snapshot,`Report download initiated at ${new Date().toLocaleTimeString()}`);
  }
}
$("#revert-selected-cell").addEventListener("click",revertSelectedCell);
$("#restore-deleted-requirement").addEventListener("click",restoreDeletedRequirement);
$("#review-comparison").addEventListener("click",()=>{
  setCompareWith(state.compareWith===null?"old":null);
  render();
});
const tableContextMenu=$("#table-context-menu");
let contextCell=null;
function closeTableContext(restoreFocus=false){
  tableContextMenu.hidden=true;
  if(restoreFocus&&contextCell?.isConnected)contextCell.focus({preventScroll:true});
  contextCell=null;
}
function openTableContext(cell,x,y){
  closeHeaderPopups();
  closeQuick();
  closeValueFilter();
  const inside=selectedRowIds().includes(cell.parentElement.dataset.rowId)&&(pickedRows.size||rangeSelection);
  focusGridCell(+cell.dataset.rowIndex,+cell.dataset.columnIndex,inside);
  const index=state.currentRows.findIndex(row=>rowId(row)===selectedRequirementId());
  const actions=[],extra=[];
  if(index>=0){
    if(trace){
      const ids=selectedRowIds();
      extra.push(...trace.contextActions(cell.parentElement.dataset.rowId,cell.dataset.column,ids.length?ids:[cell.parentElement.dataset.rowId]));
    }
    if(trace){syncBulkLinks();actions.push("trace-selected-links","set-links");}
    actions.push("add-above","add-below");
    if(index>0)actions.push("move-up");
    if(index<state.currentRows.length-1)actions.push("move-down");
    actions.push("delete-requirement");
  }else if(cell.parentElement.dataset.rowId===""){
    actions.push("add-end");
  }
  actions.push("revert-selected-cell","restore-deleted-requirement");
  tableContextMenu.replaceChildren();
  const add=(label,run)=>{
    const button=document.createElement("button");
    button.type="button";
    button.textContent=label;
    button.addEventListener("click",()=>{
      closeTableContext(true);
      run();
    });
    tableContextMenu.append(button);
    return button;
  };
  for(const {label,checked,run} of extra){
    const button=add(label,run);
    if(checked!==undefined){
      button.classList.add("menu-choice");
      button.setAttribute("aria-pressed",String(checked));
    }
  }
  if(extra.length)tableContextMenu.lastElementChild.classList.add("menu-group-end");
  for(const id of actions){
    const action=document.getElementById(id);
    if(action.disabled||action.closest("[hidden]"))continue;
    add([...action.childNodes].filter(node=>!node.matches?.("kbd"))
      .map(node=>node.textContent).join("").trim(),()=>action.click());
  }
  if(!tableContextMenu.childElementCount)return;
  contextCell=cell;
  tableContextMenu.hidden=false;
  const {width,height}=tableContextMenu.getBoundingClientRect();
  tableContextMenu.style.left=`${Math.max(8,Math.min(x,innerWidth-width-8))}px`;
  tableContextMenu.style.top=`${Math.max(8,Math.min(y,innerHeight-height-8))}px`;
  tableContextMenu.firstElementChild.focus({preventScroll:true});
}
tableBody.addEventListener("contextmenu",event=>{
  const cell=event.target.closest("[data-grid-cell]");
  if(!developMode()||!cell||state.editingCell||event.target.closest("a"))return;
  event.preventDefault();
  openTableContext(cell,event.clientX,event.clientY);
});
tableBody.addEventListener("keydown",event=>{
  if(!developMode()||state.editingCell||!event.target.matches("[data-grid-cell]"))return;
  if(event.key!=="ContextMenu"&&!(event.shiftKey&&event.key==="F10"))return;
  event.preventDefault();
  const bounds=event.target.getBoundingClientRect();
  openTableContext(event.target,bounds.left,bounds.bottom);
});
tableContextMenu.addEventListener("keydown",event=>{
  const items=[...tableContextMenu.children],index=items.indexOf(event.target);
  if(event.key==="Escape")closeTableContext(true);
  else if(event.key==="ArrowDown")items[(index+1)%items.length].focus();
  else if(event.key==="ArrowUp")items[(index+items.length-1)%items.length].focus();
  else return;
  event.preventDefault();
  event.stopPropagation();
});
document.addEventListener("pointerdown",event=>{
  if(!tableContextMenu.hidden&&!tableContextMenu.contains(event.target))closeTableContext();
});
document.addEventListener("focusin",event=>{
  if(!tableContextMenu.hidden&&!tableContextMenu.contains(event.target))closeTableContext();
});
$(".table-wrap").addEventListener("scroll",()=>closeTableContext());

let cellDrag=null,suppressClick=false;
const DRAG_IGNORED="textarea,form,a,button:not(.glossary-link),.row-grip,[data-resize],.trace-marker,.quality-marker,[data-bool-toggle]";
function scrollEdges(){
  const box=tableScroller()===tableWrap?tableWrap.getBoundingClientRect():{top:0,bottom:innerHeight};
  return {top:Math.max(0,box.top,table.tHead.getBoundingClientRect().bottom),bottom:Math.min(innerHeight,box.bottom)};
}
function pointCell({x,y}){
  const {top,bottom}=scrollEdges(),box=tableWrap.getBoundingClientRect();
  const hit=document.elementFromPoint(Math.max(box.left+1,Math.min(box.right-2,x)),Math.max(top+1,Math.min(bottom-2,y)));
  const cell=hit?.closest("[data-grid-cell]");
  if(cell&&tableBody.contains(cell))return cellPosition(cell);
  const row=hit?.closest("tr[data-row-index]");
  return row&&tableBody.contains(row)?{row:+row.dataset.rowIndex,column:rangeSelection?.extent.column??cellDrag.anchor.column}:null;
}
function dragSelectTo(){
  const to=pointCell(cellDrag),from=rangeSelection?.extent;
  if(to&&!(from&&from.row===to.row&&from.column===to.column))extendSelection(to);
}
function dragTick(){
  if(!cellDrag)return;
  const {top,bottom}=scrollEdges(),speed=edgeScrollSpeed(cellDrag.y,top,bottom);
  if(speed){tableScroller().scrollTop+=speed;updateWindow();dragSelectTo();}
  cellDrag.frame=requestAnimationFrame(dragTick);
}
tableBody.addEventListener("pointerdown",event=>{
  const cell=event.target.closest("[data-grid-cell]");
  if(!cell||event.button!==0||event.pointerType==="touch"||state.editingCell||event.target.closest(DRAG_IGNORED))return;
  if(event.shiftKey&&!event.target.closest("button"))event.preventDefault();
  cellDrag={pointerId:event.pointerId,anchor:cellPosition(cell),shift:event.shiftKey,x:event.clientX,y:event.clientY,moved:false,frame:0};
});
tableBody.addEventListener("pointermove",event=>{
  if(cellDrag?.pointerId!==event.pointerId)return;
  cellDrag.x=event.clientX;
  cellDrag.y=event.clientY;
  if(!cellDrag.moved){
    const at=pointCell(cellDrag);
    if(!at||(at.row===cellDrag.anchor.row&&at.column===cellDrag.anchor.column))return;
    cellDrag.moved=true;
    table.classList.add("selecting");
    getSelection().removeAllRanges();
    tableBody.setPointerCapture(event.pointerId);
    if(!cellDrag.shift)rangeSelection={anchor:cellDrag.anchor,extent:cellDrag.anchor,wholeRows:false};
    cellDrag.frame=requestAnimationFrame(dragTick);
  }
  dragSelectTo();
});
function finishCellDrag(event){
  if(cellDrag?.pointerId!==event.pointerId)return;
  const {moved,frame}=cellDrag;
  cancelAnimationFrame(frame);
  cellDrag=null;
  table.classList.remove("selecting");
  if(tableBody.hasPointerCapture(event.pointerId))tableBody.releasePointerCapture(event.pointerId);
  if(moved){suppressClick=true;setTimeout(()=>{suppressClick=false;});}
}
for(const type of ["pointerup","pointercancel","lostpointercapture"])tableBody.addEventListener(type,finishCellDrag);
document.addEventListener("click",event=>{
  if(!suppressClick)return;
  suppressClick=false;
  event.preventDefault();
  event.stopImmediatePropagation();
},true);
function gridClipboardEvent(){
  // Chromium can target a paragraph inside the focused cell after a mouse click.
  // Check focus instead so text editors and other controls keep native clipboard behavior.
  const cell=document.activeElement;
  return !state.editingCell&&cell?.matches("[data-grid-cell]")&&tableBody.contains(cell);
}
function selectionText(){
  const {top,bottom,left,right}=selectionBounds();
  const columns=visibleColumns().slice(left,right+1);
  const rows=grid.display.slice(top,bottom+1).filter(row=>row.id!=="");
  if(!rows.length||!columns.length)return null;
  return rows.map(row=>columns.map(column=>csvField(valueFor(row,column.name),"\t")).join("\t")).join("\r\n");
}
function copySelection(event){
  if(!gridClipboardEvent()||!event.clipboardData)return;
  const text=selectionText();
  if(text===null)return;
  event.preventDefault();
  event.clipboardData.setData("text/plain",text);
}
function parseClipboardBlock(text){
  const rows=[];
  let row=[],value="",quoted=false,closedQuote=false;
  for(let i=0;i<text.length;i++){
    const char=text[i];
    if(quoted){
      if(char==='"'&&text[i+1]==='"'){value+='"';i++;}
      else if(char==='"'){quoted=false;closedQuote=true;}
      else value+=char;
    }else if(char==="\t"||char==="\n"||char==="\r"){
      row.push(value);
      value="";
      closedQuote=false;
      if(char!=="\t"){
        rows.push(row);
        row=[];
        if(char==="\r"&&text[i+1]==="\n")i++;
      }
    }else if(closedQuote){
      throw new Error("Unexpected text after a quoted clipboard value.");
    }else if(char==='"'&&value===""){
      quoted=true;
    }else value+=char;
  }
  if(quoted)throw new Error("A quoted clipboard value is incomplete.");
  if(row.length||value||closedQuote||!rows.length)rows.push([...row,value]);
  return rows;
}
function pasteSelection(event){
  if(!developMode()||!gridClipboardEvent()||!event.clipboardData?.types.includes("text/plain"))return;
  event.preventDefault();
  applyPasteText(event.clipboardData.getData("text/plain"));
}
function applyPasteText(text){
  let block;
  try{block=parseClipboardBlock(text);}
  catch(error){alert(error.message);return;}
  const single=block.length===1&&block[0].length===1,target=rangeSelection&&single?selectionBounds():null;
  if(target)block=Array.from({length:target.bottom-target.top+1},()=>Array(target.right-target.left+1).fill(block[0][0]));
  const startRow=target?.top??state.focus.row,startColumn=target?.left??state.focus.column,selection=rangeSelection;
  const columns=visibleColumns(),rows=grid.display,current=byId(state.currentRows);
  const changes=[];
  for(const [r,values] of block.entries()){
    const row=current.get(rows[startRow+r]?.id);
    if(!row){alert(`Cannot paste into display row ${startRow+r+1}. Select an existing record.`);return;}
    for(const [c,text] of values.entries()){
      const column=columns[startColumn+c]?.name;
      if(!column||column===data.meta.idColumn||!data.source.new.headers.includes(column)){
        alert(`Cannot paste into ${column??"a column beyond the table"}. Select editable columns.`);
        return;
      }
      const value=committedValue(text,row[column]);
      if(row[column]!==value)changes.push({row,column,value});
    }
  }
  if(!changes.length)return;
  const id=rows[startRow].id,column=columns[startColumn].name;
  remember();
  const focus={...state.focus},shown=rows.map(row=>row.id).join("\0");
  for(const change of changes)change.row[change.column]=change.value;
  updateDirty();
  render();
  if(target&&grid.display.map(row=>row.id).join("\0")===shown){
    rangeSelection=selection;
    focusGridCell(focus.row,focus.column,true);
  }else if(!focusRequirement(id,column))restoreSelectedCell();
}
function clearSelectedCells(){
  if(!developMode()||state.editingCell)return;
  const {top,bottom,left,right}=selectionBounds();
  const columns=visibleColumns().slice(left,right+1),rows=grid.display.slice(top,bottom+1),current=byId(state.currentRows);
  const editable=columns.map(column=>column.name).filter(name=>name!==data.meta.idColumn&&data.source.new.headers.includes(name));
  const changes=[];
  for(const source of rows){
    const row=current.get(source.id);
    if(!row)continue;
    for(const name of editable)if(String(row[name]??"")!=="")changes.push({row,name});
  }
  if(!changes.length)return;
  remember();
  for(const {row,name} of changes)row[name]="";
  updateDirty();
  render();
  requestAnimationFrame(()=>focusGridCell(state.focus.row,state.focus.column,true));
}
function syncClipboardActions(){
  const disabled=!!state.editingCell||!grid.display.length;
  $("#copy-cells").disabled=disabled;
  for(const id of ["paste-cells","clear-cells"])$("#"+id).disabled=disabled||!developMode();
}
$("#copy-cells").addEventListener("click",async()=>{
  if(state.editingCell)return;
  const text=selectionText();
  focusGridCell(state.focus.row,state.focus.column,true);
  if(text===null)return;
  try{await navigator.clipboard.writeText(text);return;}catch{}
  const scratch=document.createElement("textarea");
  scratch.value=text;
  scratch.style.cssText="position:fixed;opacity:0;pointer-events:none";
  document.body.append(scratch);
  scratch.select();
  const copied=document.execCommand("copy");
  scratch.remove();
  focusGridCell(state.focus.row,state.focus.column,true);
  if(!copied)$("#save-status").textContent="Copy from the menu needs clipboard permission; use Cmd/Ctrl+C";
});
$("#paste-cells").addEventListener("click",async()=>{
  if(state.editingCell)return;
  let text;
  try{text=await navigator.clipboard.readText();}
  catch{$("#save-status").textContent="Paste from the menu needs clipboard permission; use Cmd/Ctrl+V";return;}
  $("#save-status").textContent="";
  applyPasteText(text);
});
$("#clear-cells").addEventListener("click",clearSelectedCells);
$("#edit-menu").addEventListener("toggle",syncClipboardActions);
tableBody.addEventListener("copy",copySelection);
tableBody.addEventListener("paste",pasteSelection);

const rowDragPreview=$("#row-drag-preview");
let rowDrag=null;
function startRowDragPreview(){
  const row=findCurrentRow(rowDrag.id);
  const columns=data.source.new.headers.filter(name=>name!==data.meta.idColumn);
  const preferred=columns.find(name=>name.toLowerCase()==="requirement");
  const fallback=columns.find(name=>String(row?.[name]??"").trim());
  const summary=String(row?.[preferred]||row?.[fallback]||"").replace(/\s+/g," ").trim();
  const id=document.createElement("strong"),excerpt=document.createElement("span");
  id.textContent=rowDrag.ids.length>1?`${rowDrag.ids.length} requirements`:rowDrag.id;
  excerpt.textContent=rowDrag.ids.length>1
    ?`${rowDrag.ids[0]}–${rowDrag.ids.at(-1)}`
    :summary.length>100?summary.slice(0,99)+"…":summary;
  rowDragPreview.replaceChildren(id,excerpt);
  rowDragPreview.hidden=false;
  rowDrag.shown=true;
  for(const row of tableBody.querySelectorAll("tr[data-row-id]"))if(rowDrag.ids.includes(row.dataset.rowId))row.classList.add("row-drag-source");
}
function showRowDrop(index){
  if(rowDrag.target===index)return;
  tableBody.querySelector(".drop-before")?.classList.remove("drop-before");
  rowDrag.target=index;
  if(index!==null)rowElement(index)?.classList.add("drop-before");
}
tableBody.addEventListener("pointerdown",event=>{
  const grip=event.target.closest(".row-grip");
  if(!grip||event.button!==0||rowDrag||!canDragRows()||state.editingCell)return;
  event.preventDefault();
  grip.setPointerCapture(event.pointerId);
  const source=grip.closest("tr");
  const {top,bottom}=selectionBounds();
  const index=+source.dataset.rowIndex;
  const ids=rangeSelection?.wholeRows&&index>=top&&index<=bottom
    ?grid.display.slice(top,bottom+1).map(row=>row.id).filter(Boolean)
    :[source.dataset.rowId];
  rowDrag={pointerId:event.pointerId,id:source.dataset.rowId,ids,shown:false,
    x:event.clientX,y:event.clientY,target:null};
});
tableBody.addEventListener("pointermove",event=>{
  if(rowDrag?.pointerId!==event.pointerId)return;
  if(rowDragPreview.hidden){
    if(Math.hypot(event.clientX-rowDrag.x,event.clientY-rowDrag.y)<4)return;
    startRowDragPreview();
  }
  rowDragPreview.style.left=`${Math.max(8,Math.min(event.clientX+16,innerWidth-rowDragPreview.offsetWidth-8))}px`;
  rowDragPreview.style.top=`${Math.max(8,Math.min(event.clientY+16,innerHeight-rowDragPreview.offsetHeight-8))}px`;
  const viewport=tableWrap.getBoundingClientRect(),{top,bottom}=scrollEdges();
  if(event.clientX>=viewport.left&&event.clientX<=viewport.right)tableScroller().scrollTop+=edgeScrollSpeed(event.clientY,top,bottom);
  const row=document.elementFromPoint(event.clientX,event.clientY)?.closest("tr[data-row-id]");
  if(!row||!tableBody.contains(row)){showRowDrop(null);return;}
  const target=+row.dataset.rowIndex,bounds=row.getBoundingClientRect();
  // The space after a requirement is the same boundary as the top of the next row.
  const belowMidpoint=!!row.dataset.rowId&&event.clientY>bounds.top+bounds.height/2;
  showRowDrop(!belowMidpoint?target:target+1<grid.display.length?target+1:null);
});
function finishRowDrag(event){
  if(rowDrag?.pointerId!==event.pointerId)return;
  const {target,ids:sources}=rowDrag;
  showRowDrop(null);
  for(const row of tableBody.querySelectorAll(".row-drag-source"))row.classList.remove("row-drag-source");
  rowDragPreview.hidden=true;
  rowDrag=null;
  const targetId=target===null?undefined:grid.display[target]?.id;
  if(event.type!=="pointerup"||targetId===undefined||!canDragRows()||state.editingCell)return;
  const ids=trace?.rowOrderIds()??state.currentRows.map(rowId);
  const source=ids.indexOf(sources[0]);
  const insertion=targetId===""?ids.length:ids.indexOf(targetId);
  const count=sources.length;
  if(insertion>=source&&insertion<=source+count)return;
  reorderRequirement(source,insertion-(source<insertion?count:0),count);
}
for(const event of ["pointerup","pointercancel","lostpointercapture"]){
  tableBody.addEventListener(event,finishRowDrag);
}
tableBody.addEventListener("click",event=>{
  if(event.target.closest("[data-add-entry]")&&!state.editingCell)addRequirement("end");
  if(!state.editingCell&&!event.target.closest("button,a,form,.row-grip")){
    const cell=event.target.closest("[data-grid-cell]");
    if(!cell)return;
    if(event.shiftKey){
      event.stopPropagation();
      extendSelection(cellPosition(cell));
      return;
    }
    const isRow=cell.dataset.column===data.meta.idColumn&&cell.parentElement.dataset.rowId;
    if(isRow&&(event.ctrlKey||event.metaKey)){
      event.stopPropagation();
      togglePickedRow(cell.parentElement.dataset.rowId);
      return;
    }
    clearPickedRows();
    const position=cellPosition(cell);
    rangeSelection=cell.dataset.column===data.meta.idColumn&&cell.parentElement.dataset.rowId
      ?{anchor:position,extent:position,wholeRows:true}:null;
  }
  if(vimKeys()||!state.editingCell||event.target.closest("button,a,form"))return;
  const cell=event.target.closest("[data-grid-cell]");
  const editor=tableBody.querySelector("[data-cell-editor]");
  if(cell&&editor&&cell!==editor.closest("[data-grid-cell]")){
    event.stopPropagation();
    applyCellEdit(editor,cellPosition(cell));
  }
});
for(const position of ["above","below","end"])$("#add-"+position).addEventListener("click",()=>addRequirement(position));$("#move-up").addEventListener("click",()=>moveRequirement(-1));$("#move-down").addEventListener("click",()=>moveRequirement(1));$("#rename-requirement").addEventListener("click",renameRequirement);$("#delete-requirement").addEventListener("click",deleteSelectedRecord);$("#undo-edit").addEventListener("click",undoEdit);$("#redo-edit").addEventListener("click",redoEdit);$("#compare-menu").addEventListener("click",event=>{const button=event.target.closest("[data-compare]");if(!button)return;setCompareWith(button.dataset.compare==="none"?null:button.dataset.compare);render();});$("#set-compare-point").addEventListener("click",setComparisonPoint);$("#save-csv").addEventListener("click",()=>saveCsv());$("#save-as").addEventListener("click",()=>saveCsv(true));$("#save-copy").addEventListener("click",()=>saveReportCopy());$("#export-review").addEventListener("click",()=>saveReportCopy({forReview:true}));$("#export-review-changes").addEventListener("click",()=>saveReportCopy({forReview:true,withChanges:true}));
document.addEventListener("click",event=>{const cell=event.target.closest("[data-bool-toggle]")?.closest("[data-grid-cell]");if(cell)toggleBooleanCell(cell);});
document.addEventListener("submit",event=>{const form=event.target.closest("[data-cell-editor]");if(form){event.preventDefault();event.stopImmediatePropagation();applyCellEdit(form);}},true);document.addEventListener("dblclick",event=>{
  const cell=event.target.closest("[data-grid-cell]");
  if(cell&&developMode()&&!event.target.closest("form,button,a,[data-bool-toggle]")){
    if(startCellEdit(cell,{selection:"auto"}))event.preventDefault();
  }
},true);document.addEventListener("click",event=>{if(event.detail===3&&event.target.matches("[data-cell-editor] textarea")){event.preventDefault();event.target.select();}if(event.target.closest("[data-cancel-cell-edit]")){event.preventDefault();event.stopImmediatePropagation();cancelCellEdit();}},true);document.addEventListener("keydown",event=>{const editor=event.target.closest("[data-cell-editor]");if(editor){
  event.stopImmediatePropagation();
  if(event.isComposing)return;
  const suggestions=editor.querySelector(".cell-suggestions");
  const suggestion=event.target.closest(".cell-suggestions button");
  if(!event.altKey&&!event.ctrlKey&&!event.metaKey&&!event.shiftKey){
    let next;
    if(event.key==="ArrowDown"&&!suggestions.hidden){
      next=suggestion?suggestion.nextElementSibling:event.target.matches("textarea")?suggestions.firstElementChild:null;
    }else if(event.key==="ArrowUp"&&suggestion){
      next=suggestion.previousElementSibling||editor.querySelector("textarea");
    }
    if(next){
      event.preventDefault();
      next.focus();
      return;
    }
  }
  if((event.target.matches("textarea")||suggestion)&&event.key==="Tab"&&!event.ctrlKey&&!event.metaKey&&!event.altKey){
    event.preventDefault();
    applyCellEdit(editor,tabNeighbor(cellPosition(editor.closest("[data-grid-cell]")),event.shiftKey));
    return;
  }
  if(!vimKeys()&&event.target.matches("textarea")&&event.key==="Enter"&&!event.ctrlKey&&!event.metaKey){
    event.preventDefault();
    if(event.altKey){
      const textarea=event.target;
      textarea.setRangeText("\n",textarea.selectionStart,textarea.selectionEnd,"end");
      textarea.dispatchEvent(new Event("input",{bubbles:true}));
    }else{
      const position=cellPosition(editor.closest("[data-grid-cell]")),row=position.row+(event.shiftKey?-1:1);
      const next=row>=0&&row<grid.display.length?{row,column:position.column}:null;
      applyCellEdit(editor,next,!event.shiftKey&&!next);
    }
    return;
  }
  if(event.key==="Escape"){event.preventDefault();event.stopImmediatePropagation();cancelCellEdit();}else if(event.key==="Enter"&&(event.ctrlKey||event.metaKey)){event.preventDefault();event.stopImmediatePropagation();applyCellEdit(editor);}return;}if(state.editingCell&&event.key==="Escape"){event.preventDefault();event.stopImmediatePropagation();cancelCellEdit();return;}if(developMode()&&(event.ctrlKey||event.metaKey)&&event.key.toLocaleLowerCase()==="z"&&!event.target.matches("input,textarea,select")){event.preventDefault();event.stopImmediatePropagation();event.shiftKey?redoEdit():undoEdit();if(event.target.matches("[data-grid-cell]"))focusGridCell(state.focus.row,state.focus.column);return;}if(developMode()&&(event.ctrlKey||event.metaKey)&&event.key.toLocaleLowerCase()==="y"&&!event.target.matches("input,textarea,select")){event.preventDefault();event.stopImmediatePropagation();redoEdit();if(event.target.matches("[data-grid-cell]"))focusGridCell(state.focus.row,state.focus.column);return;}const cell=event.target.closest("[data-grid-cell]");if(developMode()&&cell&&!event.target.closest("button,a")&&(event.key==="Enter"||event.key==="F2")){event.preventDefault();event.stopImmediatePropagation();
  const addButton=event.key==="Enter"&&cell.querySelector("[data-add-entry]");
  if(addButton){
    if(!event.repeat)addButton.click();
  }else startCellEdit(cell,{selection:event.key==="F2"?"auto":"all"});
}},true);
function matches(row){if(trace?.revealed(row.id))return true;if(trace&&!trace.matches(row))return false;if(quality.only&&!quality.findings.has(row.id))return false;if(state.compareWith==="old"&&!data.options.includeUnchanged&&row.status==="unchanged"&&row.id!==quality.revealId)return false;if(state.compareWith!==null&&!state.statuses.has(row.status))return false;if(state.commentsOnly&&!state.comments.some(c=>c.requirementId===row.id))return false;if(state.idFilter&&!state.idFilter.ids.has(row.id))return false;for(const[column,query]of state.filters){if(query&&!row.cells[column].search.includes(query.toLocaleLowerCase()))return false;}for(const[column,values]of state.valueFilters){if(values.size&&!valueFilterMatches(values,valueFor(row,column)))return false;}return true;}function ensureCellVisible(cell){if(cellDrag?.moved)return;const wrap=$(".table-wrap"),wr=wrap.getBoundingClientRect(),cr=cell.getBoundingClientRect(),statusWidth=diffActive()?118:0,safeLeft=wr.left+statusWidth+2,scroller=tableScroller(),pageScrolls=scroller!==wrap,safeTop=pageScrolls?Math.max(0,$(".toolbar").getBoundingClientRect().bottom):wr.top+68,safeBottom=pageScrolls?document.documentElement.clientHeight-2:wr.top+wrap.clientHeight-2,panelLeft=Math.min(review.hidden?Infinity:review.getBoundingClientRect().left,trace&&!trace.panel.hidden?trace.panel.getBoundingClientRect().left:Infinity),safeRight=Math.min(wr.left+wrap.clientWidth-2,panelLeft-2);if(cr.left<safeLeft)wrap.scrollLeft+=cr.left-safeLeft;else if(cr.right>safeRight)wrap.scrollLeft+=cr.right-safeRight;if(cr.top<safeTop)scroller.scrollTop+=cr.top-safeTop;else if(cr.bottom>safeBottom)scroller.scrollTop+=cr.bottom-safeBottom;}
function syncReviewerLabel(){
  const initials=reviewerInitials();
  $("#reviewer-label").textContent=initials||"Set initials";
  $("#reviewer-details summary").setAttribute("aria-label",initials
    ?`Reviewer initials: ${initials}`:"Set reviewer initials");
}
function focusReviewerInitials(){
  $("#reviewer-details").open=true;
  $("#reviewer-initials").focus();
}
const reviewerDetails=$("#reviewer-details");
reviewerDetails.addEventListener("toggle",()=>{
  if(reviewerDetails.open)focusReviewerInitials();
});
document.addEventListener("click",event=>{
  for(const disclosure of document.querySelectorAll(".header-disclosure[open]")){
    if(!event.composedPath().includes(disclosure))disclosure.open=false;
  }
});
document.addEventListener("keydown",event=>{
  const disclosure=event.target.closest(".header-disclosure[open]");
  if(!disclosure||event.key!=="Escape")return;
  event.preventDefault();
  disclosure.open=false;
  disclosure.querySelector("summary").focus();
},true);
const menus=[...document.querySelectorAll(".toolbar details.popup-menu")];
for(const menu of menus){
  const summary=menu.querySelector("summary");
  summary.addEventListener("pointerenter",event=>{
    if(event.pointerType!=="mouse"||menu.open||menu.hidden)return;
    const openMenu=menus.find(item=>item.open);
    if(!openMenu)return;
    const hadFocus=openMenu.contains(document.activeElement);
    closeHeaderPopups(menu);
    menu.open=true;
    if(hadFocus)summary.focus({preventScroll:true});
  });
}
document.addEventListener("focusin",event=>{
  closeHeaderPopups(event.target.closest(".toolbar .popup-menu"));
});
const settings=$("#settings-dialog"),commandSearch=$("#command-search");
const commandQuery=$("#command-query"),commandResults=$("#command-results");
$("#open-settings").addEventListener("click",()=>{
  closeHeaderPopups();
  settings.showModal();
  keyboardMode.focus();
});
$("#close-settings").addEventListener("click",()=>settings.close());
settings.addEventListener("close",()=>restoreSelectedCell());
function renderCommandResults(){
  const terms=commandQuery.value.toLocaleLowerCase().trim().split(/\s+/);
  commandResults.replaceChildren();
  for(const menu of menus){
    if(menu.id==="active-filters")continue;
    const group=menu.querySelector("summary").textContent;
    for(const item of menu.querySelectorAll(".popover button,.popover input[type=checkbox]")){
      if(item.id==="search-menus"||item.disabled||item.closest("[hidden]"))continue;
      const hint=item.querySelector("kbd:not([hidden])");
      const labelNode=item.labels?.[0]??item;
      const label=[...labelNode.childNodes].filter(node=>!node.matches?.("kbd"))
        .map(node=>node.textContent).join("").trim();
      if(!terms.every(term=>`${group} ${label} ${item.getAttribute("aria-label")??""}`.toLocaleLowerCase().includes(term)))continue;
      const result=document.createElement("button");
      const name=document.createElement("span");
      const context=document.createElement("small");
      context.textContent=group;
      name.append(context,document.createElement("br"),label);
      result.append(name);
      if(hint)result.append(hint.cloneNode(true));
      result.addEventListener("click",()=>{
        commandSearch.close();
        item.click();
      });
      commandResults.append(result);
    }
  }
  $("#command-empty").hidden=commandResults.childElementCount>0;
}
function openCommandSearch(){
  if(document.querySelector("dialog[open]"))return;
  closeHeaderPopups();
  commandQuery.value="";
  renderCommandResults();
  commandSearch.showModal();
  commandQuery.focus();
}
$("#search-menus").addEventListener("click",event=>{
  event.currentTarget.closest(".popup-menu").querySelector("summary").focus();
  openCommandSearch();
});
$("#close-command-search").addEventListener("click",()=>commandSearch.close());
commandQuery.addEventListener("input",renderCommandResults);
commandSearch.addEventListener("keydown",event=>{
  if(event.isComposing)return;
  const active=event.target,results=[...commandResults.children];
  if(event.key==="ArrowDown"||event.key==="ArrowUp"){
    const index=results.indexOf(active);
    const next=event.key==="ArrowDown"?results[index+1]:results[index-1]||commandQuery;
    next?.focus();
  }else if(event.key==="Enter"&&active===commandQuery){
    results[0]?.click();
  }else return;
  event.preventDefault();
});
for(const dialog of [settings,commandSearch]){
  dialog.addEventListener("keydown",event=>{
    if(event.key==="Escape")event.stopPropagation();
  });
}
document.addEventListener("keydown",event=>{
  if(event.altKey&&!event.ctrlKey&&!event.metaKey&&!event.shiftKey&&!event.isComposing
      &&(event.code==="Slash"||event.key==="/")){
    event.preventDefault();
    openCommandSearch();
  }
});
function menuItems(menu){
  return [...menu.querySelectorAll("button,input")].filter(item=>!item.disabled&&item.getClientRects().length);
}
document.addEventListener("click",event=>{
  const menu=event.composedPath().find(node=>node instanceof Element&&node.matches(".toolbar details.popup-menu"));
  if(!menu){closeHeaderPopups();return;}
  const summary=menu.querySelector("summary");
  if(event.target.closest("summary"))closeHeaderPopups(menu);
  else if(event.target.closest("button")){
    menu.open=false;
    if(menu.contains(document.activeElement)||document.activeElement===document.body)summary.focus();
  }
});
document.addEventListener("keydown",event=>{
  const menu=event.target.closest(".toolbar details.popup-menu");
  if(!menu||event.altKey||event.ctrlKey||event.metaKey||event.isComposing)return;
  const summary=menu.querySelector("summary");
  if(event.key==="Escape"&&menu.open){
    menu.open=false;
    summary.focus();
  }else if(event.target===summary&&["Enter"," "].includes(event.key)){
    if(menu.id==="active-filters")return;
    closeHeaderPopups(menu);
    menu.open=true;
    menuItems(menu)[0]?.focus();
  }else if(event.key==="Enter"&&event.target.matches('input[type="checkbox"]')){
    event.target.click();
  }else if(["ArrowLeft","ArrowRight"].includes(event.key)){
    const visible=menus.filter(item=>!item.hidden),offset=event.key==="ArrowRight"?1:-1;
    const next=visible[(visible.indexOf(menu)+offset+visible.length)%visible.length];
    const wasOpen=menu.open;
    closeHeaderPopups();
    next.open=wasOpen;
    const target=wasOpen&&event.target!==summary?menuItems(next)[0]:null;
    (target||next.querySelector("summary")).focus();
  }else if(["ArrowDown","ArrowUp","Home","End"].includes(event.key)){
    closeHeaderPopups(menu);
    menu.open=true;
    const items=menuItems(menu),index=items.indexOf(event.target);
    const target=event.key==="Home"?0:event.key==="End"?items.length-1:event.key==="ArrowDown"?(index+1)%items.length:(index<=0?items.length-1:index-1);
    items[target]?.focus();
  }else return;
  event.preventDefault();
  event.stopImmediatePropagation();
},true);
"""
    + COMMENT_SEARCH_JS
    + QUALITY_JS
)

WORD_DIFF_JS = r"""
// Indexes of the tokens only in a (removed) and only in b (added), from a longest common subsequence.
function wordChanges(a,b){
  const removed=new Set(),added=new Set();
  if(!a.length||!b.length)return [removed,added];
  let start=0,endA=a.length,endB=b.length;
  while(start<endA&&start<endB&&a[start]===b[start])start++;
  while(endA>start&&endB>start&&a[endA-1]===b[endB-1]){endA--;endB--;}
  const n=endA-start,m=endB-start;
  if(n*m>1000000){
    for(let i=start;i<endA;i++)removed.add(i);
    for(let j=start;j<endB;j++)added.add(j);
    return [removed,added];
  }
  const dp=Array.from({length:n+1},()=>new Uint32Array(m+1));
  for(let i=n-1;i>=0;i--)for(let j=m-1;j>=0;j--){
    dp[i][j]=a[start+i]===b[start+j]?dp[i+1][j+1]+1:Math.max(dp[i+1][j],dp[i][j+1]);
  }
  let i=0,j=0;
  while(i<n||j<m){
    if(i<n&&j<m&&a[start+i]===b[start+j]){i++;j++;}
    else if(j>=m||(i<n&&dp[i+1][j]>=dp[i][j+1]))removed.add(start+i++);
    else added.add(start+j++);
  }
  return [removed,added];
}
const diffTokens=/\s+|[\p{L}\p{N}_]+|[^\p{L}\p{N}_\s]/gu;
"""

RENDER_JS = r"""
function escapeHtml(s){return String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
function commentInline(text){
  const pattern=/`([^`\n]+)`|!\[[^\]\n]*\]\((?:[^()\n]|\([^()\n]*\))+\)|\[((?:!\[[^\]\n]*\]\((?:[^()\n]|\([^()\n]*\))+\)|[^\]\n])+)\]\(((?:[^()\n]|\([^()\n]*\))+)\)|(?<!\*)\*\*(?!\s)([^*\n]*[^\s*])\*\*(?!\*)|(?<![\p{L}\p{N}_])__([^_\n]+)__(?![\p{L}\p{N}_])|(?<!\*)\*(?![\s*])([^*\n]*[^\s*])\*(?!\*)|(?<![\p{L}\p{N}_])_([^_\n]+)_(?![\p{L}\p{N}_])/gu;
  let result="",end=0;
  for(const match of text.matchAll(pattern)){
    const [source,code,label,target,strong,underline,em,italic]=match;
    result+=escapeHtml(text.slice(end,match.index));
    if(code!==undefined)result+=`<code>${escapeHtml(code)}</code>`;
    else if(source.startsWith("!["))result+=escapeHtml(source);
    else if(label!==undefined){
      const url=target.trim();
      result+=/^(?:https?:\/\/|mailto:)/i.test(url)?`<a href="${escapeHtml(url)}">${escapeHtml(label)}</a>`:`${escapeHtml(label)} (${escapeHtml(url)})`;
    }else if(strong!==undefined||underline!==undefined)result+=`<strong>${escapeHtml(strong??underline)}</strong>`;
    else result+=`<em>${escapeHtml(em??italic)}</em>`;
    end=match.index+source.length;
  }
  return result+escapeHtml(text.slice(end));
}
function renderCommentMarkdown(s){const lines=String(s).split("\n"),out=[];let para=[],list=null,quote=[],code=null;const flushPara=()=>{if(para.length){out.push(`<p>${para.map(commentInline).join("<br>")}</p>`);para=[];}},closeList=()=>{if(list){out.push(`</${list}>`);list=null;}},flushQuote=()=>{if(quote.length){out.push(`<blockquote>${quote.map(commentInline).join("<br>")}</blockquote>`);quote=[];}};for(const line of lines){if(code){if(line.startsWith("```")){out.push(`<pre><code>${escapeHtml(code.join("\n"))}</code></pre>`);code=null;}else code.push(line);continue;}if(line.startsWith("```")){flushPara();closeList();flushQuote();code=[];continue;}const h=line.match(/^(#{1,6})\s+(.+)$/);if(h){flushPara();closeList();flushQuote();const level=Math.min(6,h[1].length+2);out.push(`<h${level}>${commentInline(h[2])}</h${level}>`);continue;}const item=line.match(/^\s*[-+*]\s+(.+)$/),ordered=line.match(/^\s*(\d+)[.)]\s+(.+)$/);if(item||ordered){flushPara();flushQuote();const wanted=item?"ul":"ol";if(list!==wanted){closeList();out.push(wanted==="ol"&&Number(ordered[1])!==1?`<ol start="${Number(ordered[1])}">`:`<${wanted}>`);list=wanted;}out.push(`<li>${commentInline(item?item[1]:ordered[2])}</li>`);continue;}if(/^>(?: |$)/.test(line)){flushPara();closeList();quote.push(line.slice(1).trimStart());continue;}if(!line.trim()){flushPara();closeList();flushQuote();}else{closeList();flushQuote();para.push(line);}}if(code)out.push(`<pre><code>${escapeHtml(code.join("\n"))}</code></pre>`);flushPara();closeList();flushQuote();return out.join("");}
function highlightToken(token,changed,kind){
  const text=escapeHtml(token);
  return changed&&token.trim()?`<span class="diff-word ${kind}-word">${text}</span>`:text;
}
function diffLine(kind,html){
  const label={removed:"Old: ",added:"New: "}[kind];
  return `<div class="diff-line ${kind}-line">${label?`<span class="sr-only">${label}</span>`:""}${html}</div>`;
}
function diffWords(oldText,newText){
  const left=oldText.match(diffTokens)??[],right=newText.match(diffTokens)??[];
  const [removed,added]=wordChanges(left,right);
  return [left.map((token,i)=>highlightToken(token,removed.has(i),"removed")).join(""),
          right.map((token,i)=>highlightToken(token,added.has(i),"added")).join("")];
}
function markdownDiff(oldText,newText){
  function parse(text){
    const template=document.createElement("template");
    template.innerHTML=renderCommentMarkdown(text);
    const walker=document.createTreeWalker(template.content,NodeFilter.SHOW_TEXT);
    const tokens=[],nodes=[];
    for(let node=walker.nextNode();node;node=walker.nextNode()){
      const words=node.data.match(diffTokens)??[];
      nodes.push({node,start:tokens.length,words});
      for(const word of words)tokens.push(word);
    }
    return {template,tokens,nodes};
  }
  function highlight(side,changed,kind){
    if(!side.template.innerHTML)return "";
    const fragment=document.createElement("template");
    for(const {node,start,words} of side.nodes){
      if(!words.some((_,i)=>changed.has(start+i)))continue;
      fragment.innerHTML=words.map((token,i)=>highlightToken(token,changed.has(start+i),kind)).join("");
      node.replaceWith(fragment.content);
    }
    return diffLine(kind,side.template.innerHTML);
  }
  const left=parse(oldText),right=parse(newText);
  const [removed,added]=wordChanges(left.tokens,right.tokens);
  const oldHtml=highlight(left,removed,"removed"),newHtml=highlight(right,added,"added");
  return {oldHtml,newHtml,unifiedHtml:oldHtml+newHtml};
}
function browserDiff(oldText,newText){
  oldText=String(oldText);newText=String(newText);
  const line=(kind,html)=>diffLine(kind,html||"&nbsp;");
  const plain=(kind,text)=>line(kind,escapeHtml(text));
  if(!oldText&&newText){const h=newText.split("\n").map(x=>plain("added",x)).join("");return{oldHtml:"",newHtml:h,unifiedHtml:h};}
  if(oldText&&!newText){const h=oldText.split("\n").map(x=>plain("removed",x)).join("");return{oldHtml:h,newHtml:"",unifiedHtml:h};}
  const a=oldText.split("\n"),b=newText.split("\n"),[removed,added]=wordChanges(a,b);
  const oldParts=[],newParts=[],unified=[];
  let i=0,j=0;
  while(i<a.length||j<b.length){
    let endA=i,endB=j;
    while(removed.has(endA))endA++;
    while(added.has(endB))endB++;
    if(endA===i&&endB===j){
      const h=plain("context",a[i++]);j++;
      oldParts.push(h);newParts.push(h);unified.push(h);
      continue;
    }
    for(let k=0;i+k<endA||j+k<endB;k++){
      if(i+k<endA&&j+k<endB){
        const [left,right]=diffWords(a[i+k],b[j+k]),oh=line("removed",left),nh=line("added",right);
        oldParts.push(oh);newParts.push(nh);unified.push(oh,nh);
      }else if(i+k<endA){const h=plain("removed",a[i+k]);oldParts.push(h);unified.push(h);}
      else{const h=plain("added",b[j+k]);newParts.push(h);unified.push(h);}
    }
    i=endA;j=endB;
  }
  return{oldHtml:oldParts.join(""),newHtml:newParts.join(""),unifiedHtml:unified.join("")};
}
"""

FILTER_JS = r"""
const naturalCompare=new Intl.Collator(undefined,{numeric:true,sensitivity:"base"}).compare;
// Listed options are never blank, so "" cannot collide with a real value.
const EMPTY_FILTER="";
function isBlankValue(value){return String(value??"").trim()==="";}
function valueFilterMatches(selected,value){return selected.has(value)||(selected.has(EMPTY_FILTER)&&isBlankValue(value));}
function compareRows(av,bv,direction,aOrder,bOrder){const aBlank=isBlankValue(av),bBlank=isBlankValue(bv);if(aBlank&&bBlank)return aOrder-bOrder;if(aBlank)return 1;if(bBlank)return-1;return naturalCompare(av,bv)*direction||aOrder-bOrder;}
function filteredToEmpty(activeFilters,shown,total){return activeFilters>0&&shown===0&&total>0;}
function valueFilterLabel(value){return value===EMPTY_FILTER?"Empty":`“${value}”`;}
function valueFilterOptions(values){
  const blank=values.some(isBlankValue);
  const listed=[...new Set(values.filter(value=>!isBlankValue(value)))]
    .sort(naturalCompare);
  return {blank,listed};
}
"""

POPOVER_JS = r"""
let activePopover=null;
function popoverPlacement(anchor,size,viewport,margin=8,gap=5){
  const below=viewport.height-margin-gap-anchor.bottom,above=anchor.top-gap-margin;
  const under=size.height<=below||(size.height>above&&below>=above);
  const height=Math.min(size.height,Math.max(under?below:above,Math.min(120,viewport.height-2*margin)));
  const top=under?anchor.bottom+gap:anchor.top-gap-height;
  return {
    left:Math.max(margin,Math.min(anchor.left,viewport.width-size.width-margin)),
    top:Math.max(margin,Math.min(top,viewport.height-height-margin)),
    maxHeight:height<size.height?height:null
  };
}
function positionPopover(element,anchor){
  element.hidden=false;
  element.style.maxHeight="";
  const {left,top,maxHeight}=popoverPlacement(anchor.getBoundingClientRect(),
    {width:element.offsetWidth,height:element.offsetHeight},{width:innerWidth,height:innerHeight});
  element.style.left=`${left}px`;
  element.style.top=`${top}px`;
  if(maxHeight!==null)element.style.maxHeight=`${maxHeight}px`;
}
function anchoredPopover(popup){
  let anchor=null;
  const popover={
    close(restoreFocus=false){
      if(!anchor)return;
      const previous=anchor,focused=popup.contains(document.activeElement);
      anchor=null;
      if(activePopover===popover)activePopover=null;
      popup.hidden=true;
      previous.setAttribute("aria-expanded","false");
      if(!restoreFocus&&!focused)return;
      if(previous.isConnected)previous.focus({preventScroll:true});
      else restoreSelectedCell();
    },
    open(button,fill){
      if(anchor===button){popover.close(true);return;}
      activePopover?.close();
      const focus=fill();
      anchor=button;
      activePopover=popover;
      button.setAttribute("aria-expanded","true");
      positionPopover(popup,button);
      focus.focus({preventScroll:true});
    }
  };
  document.addEventListener("click",event=>{
    if(!anchor||popup.contains(event.target)||anchor.contains(event.target))return;
    popover.close(!document.activeElement||document.activeElement===document.body);
  });
  document.addEventListener("keydown",event=>{
    if(event.key!=="Escape"||!anchor)return;
    event.preventDefault();
    event.stopImmediatePropagation();
    popover.close(true);
  },true);
  document.addEventListener("scroll",event=>{
    if(anchor&&!popup.contains(event.target))popover.close();
  },true);
  window.addEventListener("resize",()=>popover.close());
  return popover;
}
function findingMarker(className,symbol,label,open){
  const marker=document.createElement("button");
  marker.type="button";
  marker.className=className;
  marker.textContent=symbol;
  marker.title=label;
  marker.setAttribute("aria-label",label);
  marker.setAttribute("aria-haspopup","dialog");
  marker.setAttribute("aria-controls","finding-popover");
  marker.setAttribute("aria-expanded","false");
  marker.addEventListener("click",()=>open(marker));
  return marker;
}
function createFindingPopover(){
  const popup=$("#finding-popover"),title=$("#finding-popover-title");
  const list=$("#finding-popover-list"),footer=$("#finding-popover-actions");
  const popover=anchoredPopover(popup);
  $("#finding-popover-close").addEventListener("click",()=>popover.close(true));
  const buttons=actions=>actions.map(({label,run})=>{
    const button=document.createElement("button");
    button.type="button";
    button.textContent=label;
    button.addEventListener("click",()=>{popover.close();run();});
    return button;
  });
  return {close:popover.close,open(marker,{heading,findings,actions}){
    popover.open(marker,()=>{
      title.textContent=heading;
      list.replaceChildren(...findings.map(finding=>{
        const item=document.createElement("li");
        if(finding.name){
          const name=document.createElement("strong");
          name.textContent=finding.name;
          item.append(name,document.createElement("br"));
        }
        item.append(finding.detail);
        if(finding.actions){
          const row=document.createElement("div");
          row.className="comment-actions";
          row.append(...buttons(finding.actions));
          item.append(row);
        }
        return item;
      }));
      footer.replaceChildren(...buttons(actions));
      return title;
    });
  }};
}
"""

WINDOW_JS = r"""
const WINDOW_THRESHOLD=300,WINDOW_OVERSCAN=15,ROW_HEIGHT_GUESS=60,GRID_HEAD_ROWS=2;
function ariaRowIndex(index,leadingRows=0){return GRID_HEAD_ROWS+leadingRows+index+1;}
function rowOffsets(ids,heights,guess=ROW_HEIGHT_GUESS){
  let sum=0;
  for(const height of heights.values())sum+=height;
  const fallback=heights.size?sum/heights.size:guess,offsets=new Float64Array(ids.length+1);
  ids.forEach((id,i)=>{offsets[i+1]=offsets[i]+(heights.get(id)??fallback);});
  return offsets;
}
function windowRange(offsets,top,height,overscan=WINDOW_OVERSCAN,threshold=WINDOW_THRESHOLD){
  const count=offsets.length-1;
  if(count<=threshold||count<=0)return {start:0,end:Math.max(0,count),top:0,bottom:0};
  const rowAt=y=>{
    let low=0,high=count-1;
    while(low<high){const mid=(low+high+1)>>1;if(offsets[mid]<=y)low=mid;else high=mid-1;}
    return low;
  };
  const start=Math.max(0,rowAt(Math.max(0,top))-overscan),end=Math.min(count,rowAt(Math.max(0,top+height))+1+overscan);
  return {start,end,top:offsets[start],bottom:offsets[count]-offsets[end]};
}
function edgeScrollSpeed(y,top,bottom,zone=40,max=28){
  const toward=y<top+zone?(y-top-zone)/zone:y>bottom-zone?(y-bottom+zone)/zone:0;
  return Math.max(-1,Math.min(1,toward))*max;
}
"""

INITIAL_RENDER_JS = """
updateDirty();
render();
draftsStart();
"""


TEMPLATE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; form-action 'none'"><title>__TITLE__</title><style>__CSS__</style></head>
<body><main class="page">
<header class="report-header">
  <div class="report-identity">
    <h1 title="__TITLE__">__TITLE__</h1>
    <details class="header-disclosure report-info">
      <summary aria-label="Report information" title="__META__">i</summary>
      <div class="popover"><div id="metadata">__META__</div><div class="summary">__SUMMARY__</div></div>
    </details>
    <span id="document-mode" class="badge mode-badge __DOCUMENT_MODE__">__DOCUMENT_MODE_LABEL__</span>
  </div>
  <div class="status-bar meta"><span id="save-status" role="status"></span><button id="dismiss-status" type="button" aria-label="Dismiss status message" title="Dismiss">__ICON_X__</button></div>
  <div class="save-area">
    <details id="dirty-indicator" class="header-disclosure dirty" hidden>
      <summary>Unsaved changes</summary>
      <div id="dirty-details" class="popover"></div>
    </details>
    <details id="reviewer-details" class="header-disclosure comments-only">
      <summary aria-label="Reviewer initials"><span id="reviewer-label">Set initials</span> ▾</summary>
      <div class="popover"><label for="reviewer-initials">Reviewer initials</label>
        <input id="reviewer-initials" maxlength="16" value="__INITIALS__"></div>
    </details>
  </div>
  <div id="dirty-announcement" class="sr-only" role="status"></div>
  <div class="print-details meta">__META__<div class="summary">__SUMMARY__</div></div>
</header>
__DRAFTS_HTML__
__PACKAGE_HTML__
<section class="toolbar" aria-label="Table controls">
<details class="popup-menu"><summary>File</summary><div class="popover"><button id="save-csv" class="develop-only">Save CSV</button><button id="save-as" class="develop-only">Save CSV as…</button><button id="save-copy">Save report copy</button><button id="export-review" class="develop-only">Export for review</button><button id="export-review-changes" class="develop-only">Export changes for review</button><label class="develop-only"><input id="autosave" type="checkbox" checked> Autosave</label></div></details>
<details id="edit-menu" class="popup-menu develop-only"><summary>Edit</summary><div class="popover"><button id="undo-edit" disabled>Undo <kbd data-shortcut="Mod Z"></kbd></button><button id="redo-edit" disabled>Redo <kbd data-shortcut="Mod Shift Z"></kbd></button><div class="menu-section"><button id="copy-cells" disabled>Copy <kbd data-shortcut="Mod C"></kbd></button><button id="paste-cells" disabled>Paste <kbd data-shortcut="Mod V"></kbd></button><button id="clear-cells" disabled>Clear cells <kbd data-shortcut="Delete" data-vim-shortcut=""></kbd></button><button id="select-column">Select column <kbd data-shortcut="Ctrl Space"></kbd></button></div><div class="menu-section"><button id="add-end">Add requirement…</button><button id="add-above">Add above… <kbd data-shortcut="Mod Shift ↑" data-vim-shortcut="O"></kbd></button><button id="add-below">Add below… <kbd data-shortcut="Mod Shift ↓" data-vim-shortcut="o"></kbd></button><button id="move-up">Move up <kbd data-shortcut="Alt Shift ↑" data-vim-shortcut=""></kbd></button><button id="move-down">Move down <kbd data-shortcut="Alt Shift ↓" data-vim-shortcut=""></kbd></button>__BULK_LINKS_BUTTON__<button id="rename-requirement">Rename ID…</button><button id="delete-requirement"><span id="delete-record-label">Delete requirement</span> <kbd data-shortcut="Mod Backspace" data-vim-shortcut=""></kbd></button></div><div class="menu-section diff-only"><button id="revert-selected-cell" disabled>Revert selected cell</button><button id="restore-deleted-requirement" disabled>Restore deleted requirement</button></div></div></details>
<details class="popup-menu"><summary>View</summary><div class="popover"><div id="compare-menu" class="compare-group" role="group" aria-labelledby="compare-label" hidden><div id="compare-label" class="menu-label">Compare with</div><button id="compare-nothing" data-compare="none">Nothing</button><button id="compare-opened" class="develop-only" data-compare="opened">When opened</button><button id="unsaved-diff" class="develop-only" data-compare="saved">Last save</button><button id="compare-point" data-compare="point" hidden></button><button id="compare-old" data-compare="old" hidden></button><div id="compare-baselines"></div></div><button id="set-compare-point" class="develop-only">Set comparison point now</button><button id="review-comparison" hidden>Show current requirements</button><button id="view-toggle" class="diff-only">Diff view</button><button id="reset-view">Reset view</button><button id="browse-comments" class="comments-only" aria-expanded="false" aria-controls="review-panel">Browse comments</button>__TRACE_MENU__<button id="check-quality" class="develop-only">Check requirement quality</button><button id="open-settings" class="develop-only">Settings…</button></div></details>
<details id="filter-menu" class="popup-menu"><summary>Filter</summary><div class="popover"><button id="comments-only-rows" class="comments-only" aria-pressed="false">Comments only</button><button id="clear-filters">Clear filters</button><div class="diff-only menu-section"><button id="changes-only">Changes only</button><label><input type="checkbox" data-status="added"> Added</label><label><input type="checkbox" data-status="removed"> Removed</label><label><input type="checkbox" data-status="changed"> Changed</label><label><input type="checkbox" data-status="unchanged"> Unchanged</label></div></div></details>
<details id="columns-menu" class="popup-menu"><summary>Columns</summary><div class="popover"><div id="column-list"></div><div class="menu-section"><button id="auto-fit-columns">Auto-fit columns</button><button id="show-all-columns">Show all</button><button id="default-columns">Show defaults</button></div><div id="hidden-filter-warning" class="meta"></div></div></details>
<details class="popup-menu"><summary>Help</summary><div class="popover"><button id="show-help">Keyboard help <kbd data-shortcut="?"></kbd></button><button id="search-menus">Search menus… <kbd data-shortcut="Alt /"></kbd></button></div></details><span class="spacer"></span><span id="comparison-line" class="comparison-line" hidden></span><strong id="result-count" aria-live="polite"></strong>
<details id="active-filters" class="popup-menu" hidden>
  <summary aria-label="Active filters">
    <svg aria-hidden="true" width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"><path d="M2 3h12L9.5 8v4l-3 1V8z"/></svg>
  </summary>
  <div class="popover"><strong>Active filters</strong><ul id="active-filter-list"></ul></div>
</details></section>
__TRACE_WORKSPACE__
__TRACE_SYSTEMS__
<div class="table-wrap"><table id="requirements-table" role="grid" aria-multiselectable="true"><caption>Requirements report</caption><colgroup id="column-widths"></colgroup><thead><tr id="heading-row" aria-rowindex="1"></tr><tr id="filter-row" class="filter-row" aria-rowindex="2"></tr></thead><tbody id="requirements-body"></tbody></table></div></main>
<div id="row-drag-preview" aria-hidden="true" hidden></div>
<div id="table-context-menu" class="popover" role="group" aria-label="Record actions" hidden></div>
<div id="comment-hover" class="floating-popover comment-tooltip" role="tooltip" hidden></div><div id="quick-comment" class="floating-popover" role="dialog" aria-label="Add comment" hidden></div><div id="value-filter-popover" class="floating-popover value-filter" role="group" aria-label="Filter values" hidden></div>
<section id="finding-popover" class="floating-popover" role="dialog" aria-labelledby="finding-popover-title" hidden><div class="popover-head"><h3 id="finding-popover-title" tabindex="-1"></h3><button type="button" class="popover-close" id="finding-popover-close" aria-label="Close findings">__ICON_X__</button></div><ul id="finding-popover-list"></ul><div id="finding-popover-actions" class="comment-actions"></div></section>
<aside id="review-panel" class="review-panel" hidden aria-label="Comments"><div class="sidebar-resize" data-sidebar-resize role="separator" aria-orientation="vertical" aria-label="Resize comments sidebar"></div><div class="review-head"><button id="back-comments" hidden aria-label="Back to all comments">Back</button><h2 id="review-title">Comments</h2><button id="close-review" aria-label="Close comments">Close</button></div><div class="review-body"><label class="sr-only" for="comment-search">Search comments</label><input id="comment-search" class="comment-search" placeholder="Search comments…"><div class="comment-actions"><label class="sr-only" for="reviewer-filter">Reviewer</label><select id="reviewer-filter"><option value="">All reviewers</option></select><label class="sr-only" for="comment-column-filter">Column</label><select id="comment-column-filter"><option value="">All columns</option></select><label class="sr-only" for="comment-status-filter">Status</label><select id="comment-status-filter"><option value="">All statuses</option><option value="added">Added</option><option value="removed">Removed</option><option value="changed">Changed</option><option value="unchanged">Unchanged</option></select></div><div id="comment-counts" class="meta"></div><div id="comment-list"></div></div></aside>
__TRACE_HTML__
<aside id="quality-panel" class="review-panel" hidden aria-labelledby="quality-title">
  <div class="review-head"><h2 id="quality-title" tabindex="-1">Requirement quality</h2><button id="close-quality">Close</button></div>
  <div class="review-body">
    <div class="comment-actions"><button id="quality-settings">Quality settings…</button></div>
    <label><input type="checkbox" id="quality-only"> Show rows with findings</label>
    <label class="quality-dismissed-toggle"><input type="checkbox" id="quality-show-dismissed"> Show dismissed findings</label>
    <div id="quality-count" class="meta" role="status"></div>
    <div id="quality-findings"></div>
    <p class="meta">Writing guidance from <a href="https://www.nasa.gov/reference/appendix-c-how-to-write-a-good-requirement/" target="_blank" rel="noopener">NASA Appendix C</a>
      and the <a href="https://www.incose.org/wp-content/uploads/legacy/working-groups/requirements-wg/guidetowritingrequirements/incose_rwg_gtwr_v4_summary_sheet.pdf?sfvrsn=73644bc7_2" target="_blank" rel="noopener">INCOSE Guide to Writing Requirements summary</a>.</p>
  </div>
</aside>
<dialog id="quality-settings-dialog" class="help-dialog sized" aria-labelledby="quality-settings-title">
  <form id="quality-settings-form"><div class="help-head"><h2 id="quality-settings-title">Quality settings</h2><button type="button" id="quality-settings-cancel">Cancel</button></div>
    <div class="help-body"><label>Requirement column <select id="quality-column"></select></label>
      <label>Obligation keyword <input id="quality-obligation" placeholder="Leave blank to disable" maxlength="80"></label>
      <fieldset><legend>Required fields</legend><div id="quality-required-columns"></div></fieldset>
      <fieldset><legend>Enabled checks</legend><div id="quality-enabled-rules"></div></fieldset>
      <button type="submit" class="primary">Apply settings</button>
    </div>
  </form>
</dialog>
<dialog id="quality-dismiss-dialog" class="help-dialog sized" aria-labelledby="quality-dismiss-title">
  <form id="quality-dismiss-form"><div class="help-head"><h2 id="quality-dismiss-title">Dismiss finding</h2><button type="button" id="quality-dismiss-cancel">Cancel</button></div>
    <div class="help-body"><p id="quality-dismiss-description"></p>
      <label for="quality-dismiss-reason">Reason for accepting this wording</label>
      <textarea id="quality-dismiss-reason" class="grow" required rows="3"></textarea>
      <p class="meta">This exception applies to this cell content and rule. Editing the content triggers a fresh review. Save a report copy to retain it.</p>
      <button type="submit" class="primary">Dismiss finding</button>
    </div>
  </form>
</dialog>
<dialog id="settings-dialog" class="help-dialog sized" aria-labelledby="settings-title"><div class="help-head"><h2 id="settings-title">Settings</h2><button id="close-settings">Done</button></div><div class="help-body"><label>Keyboard mode <select id="keyboard-mode"><option value="spreadsheet">Spreadsheet</option><option value="vim">Vim</option></select></label></div></dialog>
<dialog id="command-search" class="help-dialog sized" aria-labelledby="command-title"><div class="help-head"><h2 id="command-title">Search menus</h2><button id="close-command-search">Close</button></div><div class="help-body"><label class="sr-only" for="command-query">Search menu items</label><input type="search" id="command-query" placeholder="Search menu items…"><div id="command-results"></div><p id="command-empty" hidden>No matching commands.</p></div></dialog>
<dialog id="keyboard-help" class="help-dialog sized" aria-labelledby="keyboard-help-title"><div class="help-head"><h2 id="keyboard-help-title">Keyboard shortcuts</h2><button id="close-help">Close</button></div><div class="help-body"><div class="help-sections"><section><h3>Move around the table</h3><table class="shortcut-table"><tbody><tr><th><kbd>Arrow keys</kbd></th><td>Move one cell</td></tr><tr><th><kbd>H</kbd><kbd>J</kbd><kbd>K</kbd><kbd>L</kbd></th><td>Move left / down / up / right (Review and Vim mode)</td></tr><tr><th><kbd>Home</kbd> / <kbd>End</kbd></th><td>First / last visible column</td></tr><tr><th><kbd>0</kbd> / <kbd>$</kbd></th><td>First / last visible column (Review and Vim mode)</td></tr><tr><th><kbd>Ctrl</kbd>+<kbd>Home</kbd> / <kbd>Ctrl</kbd>+<kbd>End</kbd></th><td>First / last corner. In Develop, Cmd also works and End skips the blank entry row.</td></tr><tr><th><kbd>g</kbd> / <kbd>G</kbd></th><td>First / last row (Review and Vim mode). In Develop, press g twice for the first row.</td></tr><tr><th><kbd>Page Up</kbd> / <kbd>Page Down</kbd></th><td>Move ten rows</td></tr><tr class="develop-only"><th><kbd>Tab</kbd> / <kbd>Shift</kbd>+<kbd>Tab</kbd></th><td>Next / previous cell, wrapping across rows</td></tr><tr class="develop-only"><th><kbd>Ctrl/Cmd</kbd>+<kbd>Arrow</kbd></th><td>Jump to the edge of a block of filled cells</td></tr></tbody></table><p class="help-note">Press <kbd>Tab</kbd> to put focus in the table first.</p></section><section><h3>Select and copy</h3><table class="shortcut-table"><tbody><tr><th><kbd>Shift</kbd>+<kbd>Arrow</kbd></th><td>Extend the selection from the active cell</td></tr><tr><th><kbd>Ctrl</kbd>+<kbd>Space</kbd></th><td>Select the active column in every row shown</td></tr><tr><th><kbd>Ctrl/Cmd</kbd>+<kbd>C</kbd></th><td>Copy the selected cells as tab-separated text</td></tr><tr class="develop-only"><th><kbd>Ctrl/Cmd</kbd>+<kbd>V</kbd></th><td>Paste at the active cell. Copy one cell to fill a selected range.</td></tr></tbody></table></section><section class="develop-only"><h3>Edit (Develop mode)</h3><table class="shortcut-table"><tbody><tr><th><kbd>Enter</kbd>, <kbd>F2</kbd> or <kbd>i</kbd></th><td>Edit the cell. F2 puts the caret at the end; i is for Vim mode.</td></tr><tr><th>Type a character</th><td>Replace the cell’s value (Spreadsheet mode)</td></tr><tr><th><kbd>Enter</kbd> / <kbd>Shift</kbd>+<kbd>Enter</kbd></th><td>Apply and move down / up (Spreadsheet mode). In Vim mode Enter adds a line.</td></tr><tr><th><kbd>Alt/Option</kbd>+<kbd>Enter</kbd></th><td>Add a line (Spreadsheet mode)</td></tr><tr><th><kbd>Ctrl/Cmd</kbd>+<kbd>Enter</kbd></th><td>Apply and stay on the cell</td></tr><tr><th><kbd>Tab</kbd> / <kbd>Shift</kbd>+<kbd>Tab</kbd> while editing</th><td>Apply and move to the next / previous cell</td></tr><tr><th><kbd>o</kbd> / <kbd>Shift</kbd>+<kbd>o</kbd></th><td>Insert a requirement below / above (Vim mode)</td></tr><tr><th><kbd>Ctrl/Cmd</kbd>+<kbd>Shift</kbd>+<kbd>Up</kbd> / <kbd>Ctrl/Cmd</kbd>+<kbd>Shift</kbd>+<kbd>Down</kbd></th><td>Add a requirement above / below (Spreadsheet mode)</td></tr><tr><th><kbd>Alt/Option</kbd>+<kbd>Shift</kbd>+<kbd>Up</kbd> / <kbd>Alt/Option</kbd>+<kbd>Shift</kbd>+<kbd>Down</kbd></th><td>Move the selected requirement or rows up / down (Spreadsheet mode)</td></tr><tr><th><kbd>Delete</kbd> or <kbd>Backspace</kbd></th><td>Clear the selected cells (Spreadsheet mode)</td></tr><tr><th><kbd>Ctrl/Cmd</kbd>+<kbd>Backspace</kbd> or <kbd>Ctrl/Cmd</kbd>+<kbd>Delete</kbd></th><td>Delete the requirement after confirming (Spreadsheet mode)</td></tr><tr><th><kbd>Ctrl/Cmd</kbd>+<kbd>Z</kbd> / <kbd>Ctrl/Cmd</kbd>+<kbd>Y</kbd></th><td>Undo / redo. Ctrl/Cmd+Shift+Z also redoes.</td></tr><tr><th><kbd>Shift</kbd>+<kbd>F10</kbd>, the <kbd>Menu</kbd> key or right-click</th><td>Open the cell’s actions</td></tr></tbody></table><p class="help-note">Clicking another cell also applies an edit. Switch between Spreadsheet and Vim keys in View → Settings.</p></section><section><h3>Comments and filters</h3><table class="shortcut-table"><tbody><tr><th><kbd>Enter</kbd></th><td>Open comments for the cell in Review. In Develop, Enter edits the cell.</td></tr><tr><th><kbd>C</kbd></th><td>Open comments for the cell in Review and in Develop Vim mode. In Develop Spreadsheet mode C starts editing the cell, so use the cell’s comment button.</td></tr><tr><th><kbd>/</kbd></th><td>Focus the column’s filter, or comment search while browsing comments</td></tr><tr><th><kbd>Down Arrow</kbd> or <kbd>Enter</kbd> in a filter</th><td>Go to the first matching row</td></tr></tbody></table></section><section><h3>Menus and columns</h3><table class="shortcut-table"><tbody><tr><th><kbd>Alt/Option</kbd>+<kbd>/</kbd></th><td>Search menus</td></tr><tr><th><kbd>Left</kbd> / <kbd>Right</kbd></th><td>Switch menus (or hover once a menu is open)</td></tr><tr><th><kbd>Up</kbd> / <kbd>Down</kbd></th><td>Move through items</td></tr><tr><th><kbd>Enter</kbd> / <kbd>Space</kbd></th><td>Choose an item / toggle a checkbox</td></tr><tr><th>Drag a column divider</th><td>Resize the column. Double-click it to fit the content.</td></tr><tr><th>On a column heading, <kbd>Shift</kbd>+<kbd>Left</kbd> / <kbd>Shift</kbd>+<kbd>Right</kbd></th><td>Narrow / widen the column</td></tr><tr><th>On a column heading, <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>Left</kbd> / <kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>Right</kbd></th><td>Move the column left / right</td></tr><tr><th><kbd>?</kbd></th><td>Open this help</td></tr><tr><th><kbd>Escape</kbd></th><td>Cancel an edit, or close a menu, popup or the comments sidebar</td></tr></tbody></table></section>__TRACE_HELP__</div></div></dialog>
<script id="reqtable-data" type="application/json">__DATA__</script><script>__JS__</script></body></html>"""


def fill_template(template: str, values: dict[str, str]) -> str:
    """Fill every placeholder in one pass, so inserted text is never scanned again."""
    pattern = re.compile(
        "|".join(map(re.escape, sorted(values, key=len, reverse=True)))
    )
    return pattern.sub(lambda match: values[match.group(0)], template)


def _safe_json(data: dict[str, Any]) -> str:
    return (
        json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        .replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def render_report(data: dict[str, Any]) -> str:
    meta = data["meta"]
    title = html.escape(meta["title"])
    document_mode = meta.get("documentMode", "review")
    description = (
        f"Diff: {html.escape(meta['oldFilename'])} → {html.escape(meta['newFilename'])} · Generated {html.escape(meta['generated'])}"
        if meta["mode"] == "diff"
        else f"Source: {html.escape(meta['newFilename'])} · Generated {html.escape(meta['generated'])}"
    )
    summary = ""
    if meta["mode"] == "diff":
        summary = "".join(
            f'<span class="badge {name}">{name.title()}: {meta["counts"][name]}</span>'
            for name in ("added", "removed", "changed", "unchanged")
        )
    if meta["ignoredColumns"]:
        summary += (
            '<span class="badge">Ignored for change detection: '
            + html.escape(", ".join(meta["ignoredColumns"]))
            + "</span>"
        )
    embedded = {key: value for key, value in data.items() if key != "rows"}
    embedded["formatVersion"] = 2
    if meta["mode"] == "diff":
        embedded["diffStatus"] = {row["id"]: row["status"] for row in data["rows"]}
    traceability = data["options"].get("traceability", False)
    has_package = bool(data.get("package"))
    trace_js = (
        TRACE_MODEL_JS + TRACE_UI_JS + BULK_LINKS_MODEL_JS + BULK_LINKS_UI_JS
        if traceability
        else CHECKS_JS + "const trace=null;\n"
    )
    static = {
        "__TRACE_MENU__": TRACE_MENU if traceability else "",
        "__TRACE_HTML__": (
            TRACE_HTML + GLOSSARY_HTML + BULK_LINKS_HTML if traceability else ""
        ),
        "__BULK_LINKS_BUTTON__": (
            '<button id="set-links">Set links…</button>' if traceability else ""
        ),
        "__TRACE_WORKSPACE__": TRACE_WORKSPACE if traceability else "",
        "__TRACE_SYSTEMS__": TRACE_SYSTEMS if traceability else "",
        "__TRACE_HELP__": TRACE_HELP if traceability else "",
        "__DRAFTS_HTML__": DRAFTS_HTML,
        "__PACKAGE_HTML__": PACKAGE_HTML if has_package else "",
        "__DOCUMENT_MODE_LABEL__": (
            "Develop mode" if document_mode == "develop" else "Review mode"
        ),
        "__DOCUMENT_MODE__": document_mode,
        "__CSS__": CSS
        + DRAFTS_CSS
        + (PACKAGE_CSS if has_package else "")
        + (TRACE_CSS + GLOSSARY_CSS + BULK_LINKS_CSS if traceability else ""),
        "__JS__": COMPARISON_JS
        + GATE_CHECKS_JS
        + POPOVER_JS
        + COLUMN_MODEL_JS
        + WORD_DIFF_JS
        + RENDER_JS
        + JS
        + FILTER_JS
        + WINDOW_JS
        + COLUMN_UI_JS
        + VALUE_EDIT_JS
        + trace_js
        + (PACKAGE_JS if has_package else "const renderPackage=null;\n")
        + DRAFTS_JS
        + DIALOG_JS
        + INITIAL_RENDER_JS,
    }
    values = {name: with_icons(text) for name, text in static.items()} | {
        "__TITLE__": title,
        "__META__": description,
        "__SUMMARY__": summary,
        "__INITIALS__": html.escape(data["options"]["reviewerInitials"], quote=True),
        "__DATA__": _safe_json(embedded),
    }
    return fill_template(with_icons(TEMPLATE), values)
