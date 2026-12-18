#!/usr/bin/env python3
"""Walk through docs/uat/UAT-CHECKLIST.md in the browser, from the working tree.

    python uat.py [--no-browser] [--resume [RUN]]

Builds the working tree into a zipapp, uses it to build every report the checklist
needs into .uat-runs/<version>-<time>/, and writes index.html there: one page that
shows the checklist a step at a time and ends with a downloadable results file.
The run folder is served on localhost, so a browser on another computer can reach
it through a port forward such as `rex open` or `ssh -L`.
"""

from __future__ import annotations

import argparse
import csv
import datetime
import functools
import html
import json
import os
import re
import shutil
import subprocess
import sys
import webbrowser
from dataclasses import dataclass
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from build import build  # noqa: E402
from reqtable import __version__  # noqa: E402

CHECKLIST = ROOT / "docs" / "uat" / "UAT-CHECKLIST.md"
RUNS = ROOT / ".uat-runs"
DOCS = ROOT / "docs"
# The page keeps its progress in browser storage, which belongs to one address, so
# every run tries the same port and a resumed run finds its progress again.
PREFERRED_PORT = 47822


@dataclass(frozen=True)
class Step:
    number: int
    text: str  # Markdown; continuation lines dedented, code blocks included


@dataclass(frozen=True)
class Section:
    title: str
    intro: str  # Markdown between the heading and step 1
    steps: tuple[Step, ...]


@dataclass(frozen=True)
class Fixture:
    label: str
    path: str  # relative to the run folder


STEP_START = re.compile(r"(\d+)\. (.*)")
FENCE = re.compile(r"\s*```")


def parse_checklist(text: str) -> tuple[Section, ...]:
    """Split the checklist into its `## ` sections of numbered steps."""
    parts: list[tuple[str, list[str]]] = []
    fenced = False
    for line in text.splitlines():
        if FENCE.match(line):
            fenced = not fenced
        if not fenced and line.startswith("## "):
            parts.append((line[3:].strip(), []))
        elif parts:
            parts[-1][1].append(line)
    return tuple(_section(title, lines) for title, lines in parts)


def _section(title: str, lines: list[str]) -> Section:
    intro: list[str] = []
    steps: list[tuple[int, list[str]]] = []
    fenced = False
    for line in lines:
        match = None if fenced or line.startswith(" ") else STEP_START.match(line)
        if FENCE.match(line):
            fenced = not fenced
        if match:
            steps.append((int(match[1]), [match[2]]))
        elif steps:
            steps[-1][1].append(line[4:] if line.startswith("    ") else line)
        else:
            intro.append(line)
    return Section(
        title,
        "\n".join(intro).strip(),
        tuple(Step(number, "\n".join(body).strip()) for number, body in steps),
    )


# Markdown renderer: only what the checklist uses. Everything is escaped.

INLINE = re.compile(
    r"(?P<tick>`+)(?P<code>.+?)(?<!`)(?P=tick)(?!`)"
    r"|\*\*(?P<bold>.+?)\*\*"
    r"|\[(?P<text>[^\]]+)\]\((?P<href>[^)\s]+)\)"
)


def render_inline(text: str) -> str:
    out: list[str] = []
    position = 0
    for match in INLINE.finditer(text):
        out.append(html.escape(text[position : match.start()]))
        position = match.end()
        if match["code"] is not None:
            out.append(f"<code>{html.escape(match['code'].strip(' '))}</code>")
        elif match["bold"] is not None:
            out.append(f"<strong>{render_inline(match['bold'])}</strong>")
        else:
            label = render_inline(match["text"])
            href = link_target(match["href"])
            out.append(
                f'<a href="{html.escape(href)}" target="_blank" rel="noopener">{label}</a>'
                if href
                else label
            )
    out.append(html.escape(text[position:]))
    return "".join(out)


def link_target(href: str) -> str:
    """Web links stay as they are, and relative links point at the run's copy of docs/."""
    if re.match(r"https?://", href):
        return href
    if re.match(r"[a-z][a-z0-9+.-]*:", href, re.IGNORECASE) or href.startswith(
        ("/", "#")
    ):
        return ""
    target = (CHECKLIST.parent / href.split("#")[0]).resolve()
    if not target.is_relative_to(DOCS):
        return ""
    return "docs/" + target.relative_to(DOCS).as_posix()


def render_markdown(text: str) -> str:
    blocks: list[str] = []
    paragraph: list[str] = []
    lines = text.splitlines()
    index = 0

    def flush() -> None:
        if paragraph:
            blocks.append(f"<p>{render_inline(' '.join(paragraph))}</p>")
            paragraph.clear()

    while index < len(lines):
        line = lines[index]
        if FENCE.match(line):
            flush()
            indent = len(line) - len(line.lstrip())
            code: list[str] = []
            index += 1
            while index < len(lines) and not FENCE.match(lines[index]):
                code.append(lines[index][indent:])
                index += 1
            blocks.append(f"<pre><code>{html.escape(chr(10).join(code))}</code></pre>")
        elif line.startswith("    "):
            flush()
            code = []
            while index < len(lines) and (
                lines[index].startswith("    ") or not lines[index].strip()
            ):
                code.append(lines[index][4:])
                index += 1
            index -= 1
            blocks.append(
                f"<pre><code>{html.escape(chr(10).join(code).strip(chr(10)))}</code></pre>"
            )
        elif line.strip():
            paragraph.append(line.strip())
        else:
            flush()
        index += 1
    flush()
    return "\n".join(blocks)


# What each section needs. This is the one place that ties checklist sections to
# files in the run folder. Sections driven from the terminal have no fixtures.

REVIEW = Fixture("Review report", "requirements-uat.html")
DEVELOP = Fixture("Develop report", "requirements-uat-develop.html")
DIFF = Fixture("Diff report", "examples/requirements-diff.html")

FIXTURES: dict[str, tuple[Fixture, ...]] = {
    "Snapshot report": (
        REVIEW,
        Fixture("Report with 5,000 rows", "big.html"),
        Fixture("Report with blank Priority cells", "priority.html"),
    ),
    "Diff report": (DIFF,),
    "Comments and saving": (DIFF, REVIEW),
    "Export for review": (
        DEVELOP,
        REVIEW,
        Fixture("Develop diff report", "examples/requirements-diff-develop.html"),
    ),
    "Develop mode": (DEVELOP, REVIEW),
    "Accessibility and print": (REVIEW, DIFF, DEVELOP),
    "Develop editor and save workflow (2.1)": (DEVELOP, REVIEW),
    "Requirement quality": (
        Fixture("Develop report with quality problems", "quality-develop.html"),
        Fixture("Develop report with quality settings", "quality-configured.html"),
    ),
    "Systems and traceability pilot": (
        DEVELOP,
        REVIEW,
        Fixture("Flat report, no traceability", "requirements-uat-flat.html"),
    ),
    "Project glossary": (DEVELOP, REVIEW),
    "Trace map": (DEVELOP, REVIEW),
    "Gates and baselines": (
        Fixture("Develop report for gates", "gates/gates-develop.html"),
        Fixture("Report compared with SRR", "gates/srr.html"),
        Fixture("PDR gate package", "gates/pdr.html"),
    ),
    "Point-and-click GUI": (),
}

# Commands a section needs that no button can run. Shown on the page, to run from
# the run folder.
COMMANDS: dict[str, tuple[str, ...]] = {
    "Requirement quality": (
        "python reqtable.pyz quality.csv -c quality-bad-id.json -o quality-bad.html",
        "python reqtable.pyz quality.csv -c quality-bad-column.json -o quality-bad.html",
    ),
    "Point-and-click GUI": (
        "python reqtable.pyz --gui",
        "python reqtable.pyz --gui --no-browser",
    ),
}


def check_registry(sections: tuple[Section, ...]) -> None:
    titles = {section.title for section in sections}
    for name, table in (("FIXTURES", FIXTURES), ("COMMANDS", COMMANDS)):
        unknown = sorted(set(table) - titles)
        if unknown:
            raise ValueError(f"{name} names no checklist section: {unknown}")
    missing = sorted(titles - set(FIXTURES))
    if missing:
        raise ValueError(f"checklist sections with no FIXTURES entry: {missing}")


# Inputs written into the run folder.

BIG_ROWS = 5000
PRIORITY_ROWS = (
    ("REQ-1", "The system shall start.", ""),
    ("REQ-2", "The system shall stop.", "   "),
    ("REQ-3", "The system shall log.", "Must"),
    ("REQ-4", "The system shall report.", "Should"),
    ("REQ-5", "The system shall export.", "Could"),
    ("REQ-6", "The system shall import.", ""),
    ("REQ-7", "The system shall print.", "Must"),
)
QUALITY_ROWS = (
    ("Q-1", "The system responds quickly.", "TBD"),
    ("Q-2", "The system shall log and/or report errors as appropriate.", "Log exists."),
    ("Q-3", "The system shall start and the system shall stop.", "Both observed."),
    ("Q-4", "TODO", ""),
    ("Q-5", "The system shall support formats including but not limited to CSV.", ""),
    ("Q-6", "The system shall export a report.", "Report opens."),
)
QUALITY_SETTINGS = {
    "requirement_column": "Requirement",
    "required_columns": ["Acceptance Criteria"],
    "obligation": "must",
}
QUALITY_HEAD = ("ID", "Requirement", "Acceptance Criteria")
GATES_CONFIG = {"baselines": {"store": "files"}}


def write_csv(path: Path, head: tuple[str, ...], rows) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(head)
        writer.writerows(rows)


def write_inputs(run: Path) -> None:
    shutil.copy(ROOT / "requirements-uat.csv", run)
    shutil.copytree(ROOT / "examples", run / "examples", dirs_exist_ok=True)
    shutil.copytree(DOCS, run / "docs")
    write_csv(
        run / "big.csv",
        ("ID", "Requirement"),
        ((f"REQ-{i:04d}", f"The system shall do item {i}.") for i in range(1, 5001)),
    )
    write_csv(run / "priority.csv", ("ID", "Requirement", "Priority"), PRIORITY_ROWS)
    write_csv(run / "quality.csv", QUALITY_HEAD, QUALITY_ROWS)
    config = {"id_column": "ID", "document_mode": "develop"}
    for name, quality in (
        ("quality-config.json", QUALITY_SETTINGS),
        ("quality-bad-id.json", {**QUALITY_SETTINGS, "requirement_column": "ID"}),
        (
            "quality-bad-column.json",
            {**QUALITY_SETTINGS, "required_columns": ["Absent"]},
        ),
    ):
        (run / name).write_text(
            json.dumps({**config, "quality": quality}, indent=2), encoding="utf-8"
        )
    gates = run / "gates"
    gates.mkdir()
    shutil.copy(ROOT / "requirements-uat.csv", gates)
    (gates / "config.json").write_text(json.dumps(GATES_CONFIG), encoding="utf-8")


TRACE = ["requirements-uat.csv", "--id-column", "ID", "--traceability"]
GATES = [
    "gates/requirements-uat.csv",
    "-c",
    "gates/config.json",
    "--id-column",
    "ID",
    "--traceability",
]
DIFF_ARGS = [
    "--old",
    "examples/requirements-old.csv",
    "--new",
    "examples/requirements-new.csv",
    "-c",
    "examples/config.json",
]

# Each command runs as `python reqtable.pyz <args>` in the run folder, in order.
BUILD_ARGS: tuple[list[str], ...] = (
    [*TRACE, "-o", "requirements-uat.html"],
    [*TRACE, "--document-mode", "develop", "-o", "requirements-uat-develop.html"],
    ["requirements-uat.csv", "--id-column", "ID", "-o", "requirements-uat-flat.html"],
    [*DIFF_ARGS, "-o", "examples/requirements-diff.html"],
    [
        *DIFF_ARGS,
        "--document-mode",
        "develop",
        "-o",
        "examples/requirements-diff-develop.html",
    ],
    ["big.csv", "--id-column", "ID", "-o", "big.html"],
    ["priority.csv", "--id-column", "ID", "-o", "priority.html"],
    [
        "quality.csv",
        "--id-column",
        "ID",
        "--document-mode",
        "develop",
        "-o",
        "quality-develop.html",
    ],
    ["quality.csv", "-c", "quality-config.json", "-o", "quality-configured.html"],
    [*GATES, "--create-baseline", "SRR"],
    [*GATES, "--create-baseline", "PDR"],
    [*GATES, "--document-mode", "develop", "-o", "gates/gates-develop.html"],
    [*GATES, "--baselines", "SRR", "-o", "gates/srr.html"],
    [*GATES, "--gate-package", "PDR", "-o", "gates/pdr.html"],
)


def run_reqtable(run: Path, args: list[str]) -> None:
    result = subprocess.run(
        [sys.executable, "reqtable.pyz", *args],
        cwd=run,
        capture_output=True,
        text=True,
    )
    if result.returncode:
        raise RuntimeError(
            f"reqtable {' '.join(args)} exited {result.returncode}:\n"
            f"{result.stdout}{result.stderr}"
        )


def git(*args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return result.stdout.strip()


def build_run(run: Path, sections: tuple[Section, ...]) -> Path:
    """Fill the run folder and return the path of its walkthrough page."""
    run.mkdir(parents=True)
    build(run / "reqtable.pyz")
    write_inputs(run)
    for args in BUILD_ARGS:
        run_reqtable(run, args)
    page = run / "index.html"
    page.write_text(render_page(run, sections), encoding="utf-8")
    return page


def first_line(text: str, limit: int = 120) -> str:
    line = text.splitlines()[0]
    return line if len(line) <= limit else line[: limit - 1].rstrip() + "…"


def page_data(run: Path, sections: tuple[Section, ...]) -> dict:
    return {
        "version": __version__,
        "commit": git("rev-parse", "--short", "HEAD") or "unknown commit",
        "dirty": bool(git("status", "--porcelain")),
        "runDir": str(run),
        "sections": [
            {
                "title": section.title,
                "introHtml": render_markdown(section.intro),
                "steps": [
                    {
                        "number": step.number,
                        "html": render_markdown(step.text),
                        "first": first_line(step.text),
                    }
                    for step in section.steps
                ],
                "fixtures": [
                    {"label": fixture.label, "path": fixture.path}
                    for fixture in FIXTURES[section.title]
                ],
                "commands": list(COMMANDS.get(section.title, ())),
            }
            for section in sections
        ],
    }


def json_for_script(value: object) -> str:
    return (
        json.dumps(value)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def render_page(run: Path, sections: tuple[Section, ...]) -> str:
    return (
        PAGE.replace("@@CSS@@", CSS)
        .replace("@@DATA@@", json_for_script(page_data(run, sections)))
        .replace("@@JS@@", JS)
    )


CSS = r"""
:root{color-scheme:light dark;--bg:#fff;--fg:#1d2329;--muted:#566370;--line:#c9d1d9;--panel:#f3f5f7;
  --accent:#0b57d0;--accent-fg:#fff;--pass:#1b6e2f;--fail:#b3261e;--skip:#6b5400;--code:#eef1f4}
@media (prefers-color-scheme:dark){:root{--bg:#14181c;--fg:#e4e8ec;--muted:#a3adb7;--line:#3a444e;--panel:#1d232a;
  --accent:#8ab4f8;--accent-fg:#0b1220;--pass:#7bd88f;--fail:#ff8a80;--skip:#e6c35c;--code:#232a32}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,sans-serif}
a{color:var(--accent)}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
header{display:flex;flex-wrap:wrap;gap:.5rem 1.5rem;align-items:center;padding:.75rem 1rem;border-bottom:1px solid var(--line)}
header h1{font-size:1.15rem;margin:0}
header .meta{color:var(--muted);font-size:.9rem;flex:1}
button,.button{font:inherit;color:var(--fg);background:var(--panel);border:1px solid var(--line);border-radius:6px;
  padding:.4rem .8rem;cursor:pointer;text-decoration:none;display:inline-block}
button:hover,.button:hover{border-color:var(--accent)}
button[aria-pressed=true]{background:var(--accent);color:var(--accent-fg);border-color:var(--accent)}
button:disabled{opacity:.5;cursor:default}
.layout{display:grid;grid-template-columns:19rem 1fr;min-height:calc(100vh - 4rem)}
nav{border-right:1px solid var(--line);padding:.5rem;background:var(--panel)}
nav button{display:flex;justify-content:space-between;gap:.5rem;width:100%;text-align:left;margin:0 0 .25rem;background:transparent;border-color:transparent}
nav button[aria-current=true]{background:var(--bg);border-color:var(--accent);font-weight:600}
nav .count{color:var(--muted);white-space:nowrap}
main{padding:1rem 1.5rem;max-width:60rem}
.where{color:var(--muted);margin:0}
h2{margin:.25rem 0 .75rem;font-size:1.4rem}
.step{border:1px solid var(--line);border-radius:8px;padding:.75rem 1rem;margin:1rem 0;background:var(--panel);font-size:1.1rem}
.step p{margin:.4rem 0}
details{margin:.75rem 0}
summary{cursor:pointer;font-weight:600}
code{background:var(--code);padding:.05rem .3rem;border-radius:4px;font:.9em ui-monospace,monospace}
pre{position:relative;background:var(--code);padding:.6rem .8rem;border-radius:6px;overflow:auto;margin:.5rem 0}
pre code{padding:0;background:none}
pre .copy{position:absolute;top:.3rem;right:.3rem;padding:.1rem .5rem;font-size:.8rem}
.row{display:flex;flex-wrap:wrap;gap:.5rem;margin:.75rem 0;align-items:center}
.row .label{color:var(--muted)}
.status button{min-width:5.5rem}
textarea{width:100%;min-height:5rem;font:inherit;color:var(--fg);background:var(--bg);border:1px solid var(--line);border-radius:6px;padding:.5rem}
.badge{font-weight:600}
.pass{color:var(--pass)}.fail{color:var(--fail)}.skip{color:var(--skip)}
.hint{color:var(--muted);font-size:.9rem}
table{border-collapse:collapse;width:100%}
td,th{border:1px solid var(--line);padding:.3rem .5rem;text-align:left;vertical-align:top}
.sr{position:absolute;left:-9999px}
@media (max-width:50rem){.layout{grid-template-columns:1fr}nav{border-right:0;border-bottom:1px solid var(--line)}}
"""

PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>reqtable UAT walkthrough</title>
<style>@@CSS@@</style>
</head>
<body>
<header>
  <h1>reqtable UAT walkthrough</h1>
  <div class="meta" id="meta"></div>
  <button id="copy-cd" type="button">Copy cd command</button>
  <button id="download" type="button">Download results</button>
</header>
<div class="layout">
  <nav id="nav" aria-label="Checklist sections"></nav>
  <main id="main" tabindex="-1"></main>
</div>
<script type="application/json" id="uat-data">@@DATA@@</script>
<script>@@JS@@</script>
</body>
</html>
"""

JS = r"""
const data=JSON.parse(document.getElementById("uat-data").textContent);
const STATUSES=["pass","fail","skip"];
const storeKey="reqtable-uat:"+data.runDir;
const keyOf=(si,i)=>data.sections[si].title+"#"+data.sections[si].steps[i].number;

function resultsMarkdown(data,results,date,agent){
  const rows=[];
  for(const section of data.sections)for(const step of section.steps){
    const found=results[section.title+"#"+step.number];
    rows.push({section:section.title,number:step.number,first:step.first,
      status:found?found.status:"",note:found?String(found.note||"").trim():""});
  }
  const count=status=>rows.filter(row=>row.status===status).length;
  const unchecked=rows.filter(row=>!row.status).length;
  const line=row=>`- ${row.section}, step ${row.number}: ${row.first}`
    +(row.note?"\n  Note: "+row.note.replace(/\n/g,"\n  "):"");
  const group=(heading,list)=>`## ${heading}\n\n`+(list.length?list.map(line).join("\n"):"None.")+"\n";
  const cell=text=>text.replace(/\|/g,"\\|").replace(/\n/g,"<br>");
  const dirty=data.dirty?" + uncommitted changes":"";
  return [
    `# UAT run: reqtable ${data.version} (${data.commit}${dirty}), ${date}`,
    agent,
    `${rows.length} steps: ${count("pass")} PASS, ${count("fail")} FAIL, ${count("skip")} SKIP, ${unchecked} not checked.`,
    group("FAIL",rows.filter(row=>row.status==="fail")),
    group("SKIP",rows.filter(row=>row.status==="skip")),
    group("Not checked",rows.filter(row=>!row.status)),
    "## All steps\n\n| Section | Step | Result | Note |\n| --- | --- | --- | --- |\n"
      +rows.map(row=>`| ${cell(row.section)} | ${row.number} | ${row.status?row.status.toUpperCase():"not checked"} | ${cell(row.note)} |`).join("\n")+"\n"
  ].join("\n\n").replace(/\n{3,}(?=## )/g,"\n\n");
}

function loadState(){
  try{
    const saved=JSON.parse(localStorage.getItem(storeKey));
    if(saved&&saved.results&&typeof saved.results==="object"){
      const at=saved.current;
      if(at==="summary")return saved;
      const section=at&&data.sections[at.section];
      if(section&&section.steps[at.step])return saved;
      saved.current={section:0,step:0};
      return saved;
    }
  }catch(error){}
  return {current:{section:0,step:0},results:{}};
}
const state=loadState();
function persist(){try{localStorage.setItem(storeKey,JSON.stringify(state));}catch(error){}}

const $=selector=>document.querySelector(selector);
function el(tag,props={},...children){
  const node=Object.assign(document.createElement(tag),props);
  for(const child of children)node.append(child);
  return node;
}
const total=section=>section.steps.length;
const done=(si)=>data.sections[si].steps.filter((s,i)=>state.results[keyOf(si,i)]).length;

function go(current){
  state.current=current;
  persist();
  render();
  $("#main").focus({preventScroll:true});
  window.scrollTo(0,0);
}
function order(){
  const list=[];
  data.sections.forEach((section,si)=>section.steps.forEach((step,i)=>list.push({section:si,step:i})));
  return list;
}
function position(){
  const at=state.current;
  return order().findIndex(item=>item.section===at.section&&item.step===at.step);
}
function move(delta){
  const list=order(),next=position()+delta;
  if(next>=list.length)go("summary");
  else if(next>=0)go(list[next]);
}
function back(){
  if(state.current==="summary")go(order().at(-1));
  else move(-1);
}
function forward(){
  if(state.current!=="summary")move(1);
}
function mark(status){
  if(state.current==="summary")return;
  const key=keyOf(state.current.section,state.current.step);
  const note=(state.results[key]||{}).note||"";
  state.results[key]={status,note};
  persist();
  if(status==="fail"){render();$("#note").focus();}
  else forward();
}

function enhanceCode(root){
  for(const pre of root.querySelectorAll("pre")){
    const button=el("button",{type:"button",className:"copy",textContent:"Copy"});
    button.setAttribute("aria-label","Copy this command");
    button.onclick=()=>copyText(pre.querySelector("code").textContent,button);
    pre.append(button);
  }
}
function copyText(text,button){
  const finish=()=>{const old=button.textContent;button.textContent="Copied";setTimeout(()=>button.textContent=old,1200);};
  if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(text).then(finish,()=>fallbackCopy(text,finish));}
  else fallbackCopy(text,finish);
}
function fallbackCopy(text,finish){
  const area=el("textarea",{value:text});
  document.body.append(area);area.select();
  try{document.execCommand("copy");finish();}catch(error){}
  area.remove();
}

function renderNav(){
  const nav=$("#nav");
  nav.replaceChildren();
  data.sections.forEach((section,si)=>{
    const first=section.steps.findIndex((s,i)=>!state.results[keyOf(si,i)]);
    const button=el("button",{type:"button"},el("span",{textContent:section.title}),
      el("span",{className:"count",textContent:`${done(si)}/${total(section)}`}));
    button.setAttribute("aria-label",`${section.title}, ${done(si)} of ${total(section)} done`);
    if(state.current!=="summary"&&state.current.section===si)button.setAttribute("aria-current","true");
    button.onclick=()=>go({section:si,step:first<0?0:first});
    nav.append(button);
  });
  const all=order().length,finished=Object.keys(state.results).length;
  const summary=el("button",{type:"button"},el("span",{textContent:"Summary and results"}),
    el("span",{className:"count",textContent:`${finished}/${all}`}));
  if(state.current==="summary")summary.setAttribute("aria-current","true");
  summary.onclick=()=>go("summary");
  nav.append(summary);
}

function renderStep(main){
  const {section:si,step:i}=state.current;
  const section=data.sections[si],step=section.steps[i],key=keyOf(si,i);
  const result=state.results[key]||{status:"",note:""};
  main.append(el("p",{className:"where",textContent:`Section ${si+1} of ${data.sections.length}, step ${i+1} of ${section.steps.length}`}));
  main.append(el("h2",{textContent:section.title}));
  if(section.introHtml){
    const intro=el("details");
    intro.open=i===0;
    intro.append(el("summary",{textContent:"Setup for this section"}));
    const body=el("div");body.innerHTML=section.introHtml;intro.append(body);
    main.append(intro);
  }
  if(section.fixtures.length){
    const row=el("div",{className:"row"},el("span",{className:"label",textContent:"Open:"}));
    for(const fixture of section.fixtures){
      row.append(el("a",{className:"button",href:fixture.path,target:"_blank",rel:"noopener",textContent:fixture.label}));
    }
    main.append(row);
  }
  if(section.commands.length){
    const box=el("div");
    box.append(el("p",{className:"hint",textContent:"Run these from the run folder:"}));
    const body=el("div");
    body.innerHTML=section.commands.map(c=>"<pre><code></code></pre>").join("");
    body.querySelectorAll("code").forEach((code,index)=>code.textContent=section.commands[index]);
    box.append(body);main.append(box);
  }
  const card=el("div",{className:"step"});
  card.innerHTML=`<strong>Step ${step.number}</strong>`+step.html;
  main.append(card);
  const status=el("div",{className:"row status",role:"group"});
  status.setAttribute("aria-label","Result for this step");
  for(const name of STATUSES){
    const button=el("button",{type:"button",textContent:name[0].toUpperCase()+name.slice(1)+` (${name[0].toUpperCase()})`});
    button.setAttribute("aria-pressed",String(result.status===name));
    button.onclick=()=>mark(name);
    status.append(button);
  }
  main.append(status);
  main.append(el("label",{htmlFor:"note",textContent:"Notes"}));
  const note=el("textarea",{id:"note",value:result.note||""});
  note.oninput=()=>{
    const current=state.results[key]||{status:""};
    state.results[key]={status:current.status,note:note.value};
    if(!state.results[key].status&&!note.value)delete state.results[key];
    persist();
  };
  note.onkeydown=event=>{if(event.key==="Escape")note.blur();};
  main.append(note);
  const nav=el("div",{className:"row"});
  const prev=el("button",{type:"button",textContent:"Back"});
  prev.disabled=position()===0;prev.onclick=back;
  const next=el("button",{type:"button",textContent:position()===order().length-1?"Summary":"Next"});
  next.onclick=forward;
  nav.append(prev,next);
  main.append(nav);
  main.append(el("p",{className:"hint",textContent:"Keys: P pass, F fail, S skip, Left or B back, Right or N next. A result of Fail keeps you here so you can write a note."}));
  enhanceCode(main);
}

function tally(){
  const counts={pass:0,fail:0,skip:0};
  for(const value of Object.values(state.results))counts[value.status]=(counts[value.status]||0)+1;
  counts.unchecked=order().length-counts.pass-counts.fail-counts.skip;
  return counts;
}
function renderSummary(main){
  const counts=tally();
  main.append(el("h2",{textContent:"Summary"}));
  main.append(el("p",{textContent:`${order().length} steps: ${counts.pass} pass, ${counts.fail} fail, ${counts.skip} skip, ${counts.unchecked} not checked.`}));
  const row=el("div",{className:"row"});
  const download=el("button",{type:"button",textContent:"Download results"});
  download.onclick=downloadResults;
  const copy=el("button",{type:"button",textContent:"Copy results"});
  copy.onclick=()=>copyText(currentResults(),copy);
  row.append(download,copy);
  main.append(row);
  const table=el("table");
  table.append(el("tr",{},...["Section","Step","Result","Note"].map(text=>el("th",{textContent:text}))));
  data.sections.forEach((section,si)=>section.steps.forEach((step,i)=>{
    const found=state.results[keyOf(si,i)];
    const status=found?found.status:"";
    const link=el("button",{type:"button",textContent:`${section.title}, step ${step.number}`});
    link.onclick=()=>go({section:si,step:i});
    table.append(el("tr",{},el("td",{},link),el("td",{textContent:String(step.number)}),
      el("td",{className:status,textContent:status?status.toUpperCase():"not checked"}),
      el("td",{textContent:found?found.note:""})));
  }));
  main.append(table);
}

function render(){
  renderNav();
  const main=$("#main");
  main.replaceChildren();
  if(state.current==="summary")renderSummary(main);else renderStep(main);
}
function currentResults(){
  const now=new Date();
  const pad=n=>String(n).padStart(2,"0");
  const date=`${now.getFullYear()}-${pad(now.getMonth()+1)}-${pad(now.getDate())}`;
  return resultsMarkdown(data,state.results,date,navigator.userAgent);
}
function downloadResults(){
  const blob=new Blob([currentResults()],{type:"text/markdown"});
  const link=el("a",{href:URL.createObjectURL(blob),download:`uat-${data.version}-results.md`});
  document.body.append(link);link.click();link.remove();
  setTimeout(()=>URL.revokeObjectURL(link.href),1000);
}

$("#meta").textContent=`reqtable ${data.version}, ${data.commit}${data.dirty?" + uncommitted changes":""}. Run folder: ${data.runDir}`;
$("#download").onclick=downloadResults;
$("#copy-cd").onclick=event=>copyText(`cd "${data.runDir}"`,event.target);
document.addEventListener("keydown",event=>{
  if(event.ctrlKey||event.metaKey||event.altKey)return;
  const tag=event.target.tagName;
  if(tag==="TEXTAREA"||tag==="INPUT")return;
  const key=event.key.toLowerCase();
  if(state.current!=="summary"&&"pfs".includes(key)&&key.length===1)mark({p:"pass",f:"fail",s:"skip"}[key]);
  else if(key==="arrowleft"||key==="b")back();
  else if(key==="arrowright"||key==="n")forward();
});
render();
"""


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass


class RunServer(ThreadingHTTPServer):
    def handle_error(self, request: object, client_address: object) -> None:
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


def open_server(run: Path) -> RunServer:
    """Serve the run folder on localhost: the preferred port, else any free one."""
    handler = functools.partial(QuietHandler, directory=str(run))
    try:
        return RunServer(("127.0.0.1", PREFERRED_PORT), handler)
    except OSError:
        print(
            f"Port {PREFERRED_PORT} is busy, so progress saved under it will not show."
        )
        return RunServer(("127.0.0.1", 0), handler)


def open_browser(url: str) -> bool:
    """Open the page where the tester sits. False when there is no usable browser.

    With no display, Python falls back to a text browser such as lynx, which cannot
    run the page. In a Rex terminal, `rex open` forwards the port and opens the page
    on the computer running the Rex app.
    """
    if os.environ.get("BROWSER"):
        return webbrowser.open(url)
    if (
        sys.platform != "linux"
        or os.environ.get("DISPLAY")
        or os.environ.get("WAYLAND_DISPLAY")
    ):
        return webbrowser.open(url)
    rex = shutil.which("rex")
    if rex and os.environ.get("REX_BLOCK"):
        return subprocess.run([rex, "open", url]).returncode == 0
    return False


def latest_run() -> Path:
    runs = sorted(
        (path for path in RUNS.glob("*") if (path / "index.html").is_file()),
        key=lambda path: path.stat().st_mtime,
    )
    if not runs:
        raise SystemExit(f"no run to resume in {RUNS}; run python uat.py first")
    return runs[-1]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Walk through the UAT checklist in the browser, from the working tree."
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="print the page address instead of opening a browser",
    )
    parser.add_argument(
        "--resume",
        nargs="?",
        const="",
        metavar="RUN",
        help="serve an earlier run folder instead of building a new one (default: the latest)",
    )
    args = parser.parse_args(argv)
    if args.resume is None:
        sections = parse_checklist(CHECKLIST.read_text(encoding="utf-8"))
        check_registry(sections)
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        run = RUNS / f"{__version__}-{stamp}"
        build_run(run, sections)
    else:
        run = Path(args.resume).resolve() if args.resume else latest_run()
        if not (run / "index.html").is_file():
            raise SystemExit(f"{run} is not a UAT run folder")
    server = open_server(run)
    port = server.server_address[1]
    url = f"http://localhost:{port}/"
    print(f"Run folder: {run}")
    print("Run the checklist's commands from there, in another terminal.")
    print(f"Walkthrough: {url}")
    if args.no_browser or not open_browser(url):
        print(
            "Open the address in a graphical browser. From another computer, forward"
            f" the port first: in a Rex terminal, `rex open {url}` does both once Remote"
            " Control is on in the Rex app's settings; over SSH, connect with"
            f" `ssh -L {port}:localhost:{port}`."
        )
    print(
        "Press Ctrl+C to stop. `python uat.py --resume` serves this run again.",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
