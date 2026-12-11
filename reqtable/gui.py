"""Registry of the GUI's workflows and the pure functions that turn form values into commands.

The registry is the single source of truth: the server, the page and the tests all read WORKFLOWS.
Nothing here touches the disk or the network.
"""

from __future__ import annotations

import os
import re
import shlex
import shutil
import sys
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal, Mapping, Sequence

from .signoff import DECISIONS
from .starter import DEFAULT_PREFIX, PARTS

FieldKind = Literal[
    "open",
    "save",
    "choice",
    "radio",
    "text",
    "number",
    "flag",
    "column",
    "table",
    "sheet",
    "gate",
    "baseline",
    "baselines",
    "role",
    "system",
    "waivers",
]
Panel = Literal["form", "mapping"]
Shell = Literal["sh", "powershell"]


@dataclass(frozen=True)
class Field:
    name: str
    label: str
    kind: FieldKind
    flag: str | None
    help: str
    required: bool = False
    choices: tuple[tuple[str, str], ...] = ()
    default: str = ""
    extensions: tuple[str, ...] = ()
    advanced: bool = False
    xlsx_only: bool = False
    requires: str = ""
    pair_flag: str | None = None


@dataclass(frozen=True)
class Workflow:
    """One task card. `fixed` argv is always emitted. `outcomes` give exit codes a plain label, and a code other than 0
    answers the question rather than failing. `table` names the tab-separated columns of stdout, and `recorded` says what
    permanent record a successful run leaves behind; such a run is never added to a workflow by itself, because running
    the script again would record it again. `never_replaces` marks a task whose command refuses a file name that is taken."""

    id: str
    title: str
    summary: str
    fields: tuple[Field, ...]
    group: str = ""
    fixed: tuple[str, ...] = ()
    panel: Panel = "form"
    outcomes: tuple[tuple[int, str], ...] = ()
    table: tuple[str, ...] = ()
    recorded: str = ""
    never_replaces: bool = False

    @property
    def records(self) -> bool:
        return bool(self.recorded)


class GuiError(Exception):
    """The form is not ready to become a command; the message is for the user."""


class BadRequest(GuiError):
    """The caller sent a workflow, field or value this registry does not have."""


TABLE_EXTENSIONS = (".csv", ".xlsx")
ANY_FILE = ("*",)
ON_OFF = (("", "Automatic"), ("on", "Yes"), ("off", "No"))
YES = (("", "No"), ("on", "Yes"))
MAKE, COMPARE, EXCEL, GATES = (
    "Make reports",
    "Compare and review",
    "Excel workbooks",
    "Gates and sign-off",
)
GROUPS = (MAKE, COMPARE, EXCEL, GATES)


def _toggle(
    name: str, label: str, flag: str, help: str, *, both: bool = False
) -> Field:
    return Field(
        name, label, "flag", flag, help, choices=ON_OFF if both else YES, advanced=True
    )


CONFIG = Field(
    "config",
    "Settings file",
    "open",
    "--config",
    "A JSON file of saved reqtable settings. Leave empty to use the defaults.",
    extensions=(".json",),
    advanced=True,
)
GATE_CONFIG = replace(
    CONFIG,
    advanced=False,
    help="A JSON file of saved reqtable settings. It can list your own review gates and choose where baselines are stored. Leave empty to use the defaults.",
)
ENCODING = Field(
    "encoding",
    "Text encoding",
    "text",
    "--encoding",
    "Only change this if accented letters look wrong. The default handles most files, including ones saved by Excel.",
    advanced=True,
)
DELIMITER = Field(
    "delimiter",
    "Column separator",
    "text",
    "--delimiter",
    "The character between columns in a CSV file. The default is a comma.",
    advanced=True,
)
ID_COLUMN = Field(
    "id_column",
    "ID column",
    "column",
    "--id-column",
    "The column that holds each requirement's unique ID. Required unless your settings file names one.",
)
TITLE = Field(
    "title",
    "Report title",
    "text",
    "--title",
    "Shown at the top of the report. Leave empty for the default.",
    advanced=True,
)
TRACEABILITY = _toggle(
    "traceability",
    "Systems and traceability document",
    "--traceability",
    "Treat the file as a systems and traceability document. Automatic lets reqtable decide.",
    both=True,
)
TABLE = Field(
    "table",
    "Excel table",
    "table",
    "--table",
    "Which table in the workbook to read. A workbook with exactly one table needs no choice.",
    xlsx_only=True,
)
SHEET = Field(
    "sheet",
    "Excel sheet",
    "sheet",
    "--sheet",
    "Read a whole sheet instead of a table. Use this when the workbook has no tables.",
    xlsx_only=True,
)
HEADER_ROW = Field(
    "header_row",
    "Header row number",
    "number",
    "--header-row",
    "The row of the sheet that holds the column names. The default is the first non-empty row.",
    xlsx_only=True,
    requires="sheet",
)
WHICH_BLOCK = (TABLE, SHEET, HEADER_ROW, ID_COLUMN)
# A mapping from the import task names the tables, so this sits before the table choices and replaces them.
MAPPED_CONFIG = replace(
    CONFIG,
    label="Mapping or settings file",
    advanced=False,
    help="A mapping saved by the import task picks the tables and columns, and other saved settings apply too.",
)
READ_BLOCK = (MAPPED_CONFIG, *WHICH_BLOCK)
DOCUMENT_MODE = Field(
    "document_mode",
    "What is the report for?",
    "radio",
    "--document-mode",
    "Review reports are for collecting comments. Develop reports let you edit the requirements themselves.",
    choices=(
        ("review", "Review: read it and leave comments"),
        ("develop", "Develop: edit the requirements"),
    ),
    default="review",
)
BASELINES = Field(
    "baselines",
    "Compare against baselines",
    "baselines",
    "--baselines",
    "Embed frozen gate baselines so the report can show what changed since each one. Needs baselines to exist already.",
    advanced=True,
)


def _source(name: str, label: str, flag: str | None, help: str) -> Field:
    return Field(
        name, label, "open", flag, help, required=True, extensions=TABLE_EXTENSIONS
    )


def _html_output(name: str, help: str) -> Field:
    return Field(
        "output",
        "Save the report as",
        "save",
        "-o",
        help,
        required=True,
        extensions=(".html",),
        default=name,
    )


def _report_fields(*, mode: bool) -> tuple[Field, ...]:
    return (
        _source("input", "Spreadsheet to read", None, "A CSV or Excel (.xlsx) file."),
        *READ_BLOCK,
        _html_output(
            "requirements-report.html",
            "Where the finished report goes. It is one self-contained file you can email.",
        ),
        *((DOCUMENT_MODE,) if mode else ()),
        TITLE,
        TRACEABILITY,
        Field(
            "reviewer_initials",
            "Reviewer initials",
            "text",
            "--reviewer-initials",
            "Initials stamped on comments made in the report.",
            advanced=True,
        ),
        BASELINES,
        ENCODING,
        DELIMITER,
    )


def _table_input(help: str) -> Field:
    return _source("input", "Requirements file", None, help)


def _gate(flag: str, help: str) -> Field:
    return Field("gate", "Review gate", "gate", flag, help, required=True)


def _baseline(flag: str, help: str) -> Field:
    return Field("baseline", "Baseline", "baseline", flag, help, required=True)


SYSTEM = Field(
    "system",
    "System",
    "system",
    "--system",
    "Which system the gate covers. Only gates that cover one system and its subsystems ask for this.",
)
USER = Field(
    "user",
    "Who is doing this",
    "text",
    "--user",
    "Recorded with the entry. Leave empty to use your git user name or your login name.",
)
GATE_TAIL = (TRACEABILITY, ENCODING, DELIMITER)

WORKFLOWS: tuple[Workflow, ...] = (
    Workflow(
        "new_document",
        "Start a new requirements document",
        "Write a starter CSV with example requirements that show the format, ready to edit.",
        (
            Field(
                "output",
                "Save the document as",
                "save",
                "--new-document",
                "Where the new CSV file goes. The name must end in .csv, and it must not be a file that already exists.",
                required=True,
                extensions=(".csv",),
                default="requirements.csv",
            ),
            Field(
                "id_prefix",
                "ID prefix",
                "text",
                "--id-prefix",
                "Each requirement gets an ID such as REQ-001. Letters, digits, hyphens and underscores, starting with a letter.",
                default=DEFAULT_PREFIX,
            ),
            *(
                Field(
                    part.dest,
                    part.label,
                    "flag",
                    part.flag,
                    part.help,
                    choices=YES,
                    default="on",
                )
                for part in PARTS
            ),
        ),
        group=MAKE,
        never_replaces=True,
    ),
    Workflow(
        "report",
        "Make a report from a spreadsheet",
        "Turn a CSV or Excel file into a report you can open in any browser.",
        _report_fields(mode=True),
        group=MAKE,
    ),
    Workflow(
        "develop",
        "Edit requirements (Develop report)",
        "Turn a CSV or Excel file into a Develop report, where you add, edit and delete requirements right in the browser.",
        _report_fields(mode=False),
        group=MAKE,
        fixed=("--document-mode", "develop"),
    ),
    Workflow(
        "diff",
        "Compare two versions",
        "Show what was added, removed or changed between an older and a newer file.",
        (
            _source("old", "Older version", "--old", "The file to compare against."),
            _source(
                "new", "Newer version", "--new", "The file with the latest changes."
            ),
            *READ_BLOCK,
            _html_output("requirements-diff.html", "Where the comparison report goes."),
            DOCUMENT_MODE,
            Field(
                "initial_diff_view",
                "How to show changes",
                "choice",
                "--initial-diff-view",
                "Unified shows changes in one column. Side by side shows old and new next to each other.",
                choices=(("unified", "Unified"), ("side-by-side", "Side by side")),
                advanced=True,
            ),
            _toggle(
                "changes_only",
                "Start with changed rows only",
                "--changes-only",
                "Hide rows that did not change when the report opens.",
            ),
            _toggle(
                "include_unchanged",
                "Include unchanged rows",
                "--include-unchanged",
                "Keep rows that did not change in the report. Automatic uses your settings.",
                both=True,
            ),
            TITLE,
            TRACEABILITY,
            BASELINES,
            ENCODING,
            DELIMITER,
        ),
        group=COMPARE,
    ),
    Workflow(
        "explain_record",
        "Why is a record marked changed?",
        "Show each cell of one record that differs between two versions, with hidden characters such as no-break "
        "spaces and line breaks named, for when the comparison marks a change you cannot see.",
        (
            _source("old", "Older version", "--old", "The file to compare against."),
            _source(
                "new", "Newer version", "--new", "The file with the latest changes."
            ),
            *READ_BLOCK,
            Field(
                "record",
                "Record ID",
                "text",
                "--explain-record",
                "The ID of the record the comparison marks changed, such as TERM-CSV.",
                required=True,
            ),
            TRACEABILITY,
            ENCODING,
            DELIMITER,
        ),
        group=COMPARE,
        outcomes=(
            (0, "These cells differ"),
            (1, "The record is the same in both files"),
        ),
        table=("Column", "Older version", "Newer version"),
    ),
    Workflow(
        "comments",
        "Collect review comments from a reviewed report",
        "Pull the comments reviewers made in a report back out into a CSV file.",
        (
            Field(
                "report",
                "Reviewed report",
                "open",
                "--extract-comments",
                "The report file a reviewer saved, with their comments in it.",
                required=True,
                extensions=(".html",),
            ),
            Field(
                "output",
                "Save the comments as",
                "save",
                "-o",
                "Where the CSV file of comments goes.",
                required=True,
                extensions=(".csv",),
                default="review-comments.csv",
            ),
            Field(
                "csv_base",
                "Which rows to include",
                "choice",
                "--csv-base",
                "For a comparison report. New keeps rows in the newer version, old the older one, union both.",
                choices=(
                    ("new", "Rows in the newer version"),
                    ("old", "Rows in the older version"),
                    ("union", "Rows from both versions"),
                ),
                default="new",
                advanced=True,
            ),
            Field(
                "comments_format",
                "Comment format in the CSV",
                "choice",
                "--comments-format",
                "Text is easiest to read in a spreadsheet. JSON keeps every detail of each comment.",
                choices=(("text", "Plain text"), ("json", "JSON")),
                advanced=True,
            ),
            Field(
                "comments_column",
                "Comments column name",
                "text",
                "--comments-column",
                "The CSV column that receives the comments.",
                advanced=True,
            ),
            _toggle(
                "allow_comment_loss",
                "Allow losing some comments",
                "--allow-comment-loss",
                "Carry on even if some comments cannot be placed on a row. Without this, reqtable stops and tells you.",
            ),
            CONFIG,
            DELIMITER,
        ),
        group=COMPARE,
    ),
    Workflow(
        "list_tables",
        "See what's inside an Excel workbook",
        "List the sheets and tables in a workbook, with their column names.",
        (
            Field(
                "workbook",
                "Excel workbook",
                "open",
                "--list-tables",
                "The .xlsx file to look inside.",
                required=True,
                extensions=(".xlsx",),
            ),
        ),
        group=EXCEL,
    ),
    Workflow(
        "to_csv",
        "Convert an Excel table to CSV",
        "Save one table or sheet of a workbook as a CSV file.",
        (
            Field(
                "input",
                "Excel workbook",
                "open",
                None,
                "The .xlsx file to read.",
                required=True,
                extensions=(".xlsx",),
            ),
            *READ_BLOCK,
            Field(
                "output",
                "Save the CSV as",
                "save",
                "-o",
                "Where the CSV file goes. The name must end in .csv.",
                required=True,
                extensions=(".csv",),
                default="workbook-table.csv",
            ),
            DELIMITER,
        ),
        group=EXCEL,
    ),
    Workflow(
        "mapping",
        "Import several tables from one workbook",
        "Choose which tables of a workbook are requirements, glossary terms, allowed values, tests or test plans, or turn heading rows into categories, and save the mapping.",
        (
            Field(
                "input",
                "Excel workbook",
                "open",
                None,
                "The .xlsx file that holds the tables.",
                required=True,
                extensions=(".xlsx",),
            ),
        ),
        group=EXCEL,
        panel="mapping",
    ),
    Workflow(
        "check_gate",
        "Check whether a gate is ready",
        "See which of a review gate's readiness checks your requirements pass, without changing anything.",
        (
            _table_input("The CSV or Excel (.xlsx) file to check."),
            *WHICH_BLOCK,
            GATE_CONFIG,
            _gate("--check-gate", "The review gate to check, such as SRR or PDR."),
            SYSTEM,
            *GATE_TAIL,
        ),
        group=GATES,
        outcomes=((0, "This gate is ready"), (1, "Not ready yet")),
    ),
    Workflow(
        "create_baseline",
        "Freeze a baseline at a gate",
        "Freeze the requirements as approved at a review gate, so later reports can compare against them.",
        (
            _table_input("The CSV or Excel (.xlsx) file to freeze."),
            *WHICH_BLOCK,
            GATE_CONFIG,
            _gate("--create-baseline", "The review gate you are holding."),
            SYSTEM,
            Field(
                "waivers",
                "Waive a failing check",
                "waivers",
                "--waive",
                "A strict gate refuses to freeze while a required check fails. Waive a check with a reason, and the waiver is recorded in the baseline.",
                pair_flag="--reason",
            ),
            replace(USER, advanced=True),
            *GATE_TAIL,
        ),
        group=GATES,
        outcomes=((1, "Blocked by a required check"),),
        recorded="A permanent baseline was recorded where the result below says. Freezing this gate again makes a new numbered baseline and never changes this one.",
    ),
    Workflow(
        "list_baselines",
        "List baselines",
        "See every baseline that was frozen for this requirements file.",
        (
            _table_input("The CSV or Excel (.xlsx) file whose baselines to list."),
            *WHICH_BLOCK,
            GATE_CONFIG,
            *GATE_TAIL,
        ),
        group=GATES,
        fixed=("--list-baselines",),
        table=("Baseline", "Gate", "System", "Frozen", "By", "Hash"),
    ),
    Workflow(
        "sign_off",
        "Record a sign-off",
        "Record a reviewer's decision on a frozen baseline.",
        (
            _table_input("The CSV or Excel (.xlsx) file the baseline was frozen from."),
            *WHICH_BLOCK,
            GATE_CONFIG,
            _baseline("--sign-off", "The baseline the decision is about."),
            Field(
                "role",
                "Role",
                "role",
                "--role",
                "The sign-off role the decision is made in. The roles come from the baseline's gate.",
                required=True,
            ),
            Field(
                "decision",
                "Decision",
                "choice",
                "--decision",
                "What was decided.",
                required=True,
                choices=tuple((d, d) for d in DECISIONS),
            ),
            USER,
            Field(
                "note",
                "Note",
                "text",
                "--note",
                "Anything worth keeping with the decision, such as the board meeting.",
                advanced=True,
            ),
            Field(
                "evidence",
                "Evidence file",
                "open",
                "--evidence",
                "A file that backs the decision, such as a signed PDF.",
                extensions=ANY_FILE,
                advanced=True,
            ),
            *GATE_TAIL,
        ),
        group=GATES,
        recorded="Your decision was recorded where the result below says. Use Verify a baseline to see where the sign-offs stand.",
    ),
    Workflow(
        "verify_baseline",
        "Verify a baseline",
        "Recheck that a baseline's content is unchanged and see whether it has the sign-offs it needs.",
        (
            _table_input("The CSV or Excel (.xlsx) file the baseline was frozen from."),
            *WHICH_BLOCK,
            GATE_CONFIG,
            _baseline("--verify-baseline", "The baseline to check."),
            *GATE_TAIL,
        ),
        group=GATES,
        outcomes=(
            (0, "Approved and unchanged"),
            (1, "Not approved yet, or the content changed"),
        ),
    ),
    Workflow(
        "gate_package",
        "Make a gate review package",
        "Write the report reviewers receive for a baseline, with a cover for recording their decisions.",
        (
            _table_input("The CSV or Excel (.xlsx) file the baseline was frozen from."),
            *WHICH_BLOCK,
            GATE_CONFIG,
            _baseline("--gate-package", "The baseline reviewers will look at."),
            Field(
                "output",
                "Save the package as",
                "save",
                "-o",
                "Where the package goes. It is one self-contained file you can email.",
                required=True,
                extensions=(".html",),
                default="gate-package.html",
            ),
            *GATE_TAIL,
        ),
        group=GATES,
    ),
    Workflow(
        "import_decisions",
        "Import decisions from a returned package",
        "Record the decisions reviewers saved in their copy of a gate package as sign-offs.",
        (
            _table_input("The CSV or Excel (.xlsx) file the package was made from."),
            *WHICH_BLOCK,
            GATE_CONFIG,
            Field(
                "package",
                "Returned package",
                "open",
                "--import-decisions",
                "The package file a reviewer saved, with their decision in it.",
                required=True,
                extensions=(".html",),
            ),
            *GATE_TAIL,
        ),
        group=GATES,
        recorded="Each decision in the package was recorded as a sign-off, as the result below says.",
    ),
)

WORKFLOWS_BY_ID = {workflow.id: workflow for workflow in WORKFLOWS}


def workflow_named(workflow_id: str) -> Workflow:
    try:
        return WORKFLOWS_BY_ID[workflow_id]
    except KeyError:
        raise BadRequest(f"unknown workflow {workflow_id!r}") from None


def column_source(workflow: Workflow) -> Field | None:
    """The field whose file supplies the ID-column choices."""
    return next(
        (f for f in workflow.fields if f.kind == "open" and ".csv" in f.extensions),
        None,
    ) or next(
        (f for f in workflow.fields if f.kind == "open" and ".xlsx" in f.extensions),
        None,
    )


def table_inputs(workflow: Workflow) -> list[Field]:
    """The open fields that take a table. Only these decide whether the Excel fields apply; an evidence file does not."""
    return [f for f in workflow.fields if f.kind == "open" and ".xlsx" in f.extensions]


def is_workbook_path(path: str) -> bool:
    return path.lower().endswith(".xlsx")


def _shown_path(value: str, workdir: Path | None) -> str:
    path = Path(value)
    if workdir is not None and path.is_absolute():
        try:
            return path.relative_to(workdir).as_posix()
        except ValueError:
            pass
    return value


def lookup_source(workflow: Workflow) -> Field | None:
    """The field whose file the gate, baseline and system lists are read from: the table being worked on."""
    return next(
        (f for f in workflow.fields if f.name in ("input", "new") and f.kind == "open"),
        None,
    )


def guess_id_column(columns: Sequence[str]) -> str:
    """The header that most likely holds each record's ID, or an empty string when none looks like one."""
    names = [c for c in columns if c.strip()]
    exact = next((c for c in names if c.strip().casefold() == "id"), None)
    if exact is not None:
        return exact
    return next(
        (
            c
            for c in names
            if c.strip().casefold().endswith((" id", "_id")) or c.strip().endswith("Id")
        ),
        "",
    )


def blocked_checks(stderr: str) -> list[str]:
    """The check IDs a blocked --create-baseline suggests waiving, in the order the CLI names them."""
    found = re.search(r"--waive (\S+) --reason", stderr)
    return [part for part in found.group(1).split(",") if part] if found else []


def _waiver_args(field: Field, rows: object) -> list[str]:
    if rows in (None, "", []):
        return []
    if not isinstance(rows, list) or not all(isinstance(row, Mapping) for row in rows):
        raise BadRequest(f"{field.name!r} must be a list of {{check, reason}} rows")
    assert field.flag is not None and field.pair_flag is not None
    argv: list[str] = []
    for row in rows:
        check, reason = (str(row.get(key) or "").strip() for key in ("check", "reason"))
        if not check and not reason:
            continue
        if not check or not reason:
            raise GuiError("Each waiver needs both the check and the reason")
        if "\0" in check + reason:
            raise GuiError(f"{field.label}: a value cannot contain a NUL character")
        if "," in check or check.startswith("-"):
            raise GuiError(f"{check!r} is not a check ID")
        argv += [
            field.flag,
            check,
            f"{field.pair_flag}={reason}"
            if reason.startswith("-")
            else field.pair_flag,
        ]
        if not reason.startswith("-"):
            argv.append(reason)
    return argv


def build_argv(
    workflow: Workflow, values: Mapping[str, object], workdir: Path | None = None
) -> list[str]:
    """Registry-order command line (positional first) for the submitted form values.

    Only checks the form is complete and well formed; the CLI itself validates what the values mean.
    """
    if workflow.panel != "form":
        raise BadRequest(f"{workflow.id!r} builds a mapping file, not a command")
    known = {f.name for f in workflow.fields}
    unknown = sorted(set(values) - known)
    if unknown:
        raise BadRequest(f"unknown field {unknown[0]!r} for workflow {workflow.id!r}")
    waivers = {f.name for f in workflow.fields if f.kind == "waivers"}
    given = {
        name: value
        if name in waivers
        else ("" if value is None else str(value)).strip()
        for name, value in values.items()
    }
    has_workbook = any(
        is_workbook_path(str(given.get(f.name, ""))) for f in table_inputs(workflow)
    )
    ordered = sorted(workflow.fields, key=lambda f: f.flag is not None)
    argv: list[str] = []
    missing: list[str] = []
    for field in ordered:
        if field.kind == "waivers":
            argv += _waiver_args(field, given.get(field.name))
            continue
        value = str(given.get(field.name, ""))
        if field.xlsx_only and not has_workbook:
            continue
        if field.requires and not given.get(field.requires):
            continue
        if "\0" in value:
            raise GuiError(f"{field.label}: a value cannot contain a NUL character")
        if not value:
            if field.required:
                missing.append(field.label)
            continue
        if field.kind in ("choice", "radio", "flag") and value not in dict(
            field.choices
        ):
            raise BadRequest(f"{value!r} is not a choice for {field.name!r}")
        if field.kind in ("open", "save"):
            if value.startswith("-"):
                raise GuiError(f"{field.label}: a file name cannot start with '-'")
            value = _shown_path(value, workdir)
        if field.kind == "flag":
            assert field.flag is not None
            argv.append(field.flag if value == "on" else "--no-" + field.flag[2:])
        elif field.flag is None:
            argv.append(value)
        elif value.startswith("-"):
            argv.append(f"{field.flag}={value}")
        else:
            argv += [field.flag, value]
    if missing:
        raise GuiError("Please fill in: " + ", ".join(missing))
    return [*argv, *workflow.fixed]


PS_BARE = re.compile(r"[A-Za-z0-9_./\\:=+-]+")
# PowerShell reads these four typographic quotes as single quotes too, and doubles them like the ASCII one.
PS_SINGLE_QUOTE = re.compile("['\u2018\u2019\u201a\u201b]")
# After --% a pipe, && or a line break ends the command, and %NAME% is replaced by an environment variable. PowerShell
# tracks quotes there by its own rules, so these are refused wherever they stand.
PS_VERBATIM_UNSAFE = re.compile(r"[|\r\n]|&&|%[^%]+%")


def quote_powershell(token: str) -> str:
    if PS_BARE.fullmatch(token):
        return token
    return "'" + PS_SINGLE_QUOTE.sub(r"\g<0>\g<0>", token) + "'"


def quote_windows(token: str) -> str:
    """The token quoted so the Windows C runtime reads it back unchanged from a command line (CommandLineToArgvW rules)."""
    if token and not re.search(r'[\s"]', token):
        return token
    quoted, backslashes = '"', 0
    for char in token:
        if char == "\\":
            backslashes += 1
            continue
        quoted += "\\" * (backslashes * 2 + 1 if char == '"' else backslashes) + char
        backslashes = 0
    return quoted + "\\" * (backslashes * 2) + '"'


def _needs_verbatim(token: str) -> bool:
    """Windows PowerShell 5.1 and PowerShell 7 pass these differently to a native program, or drop them."""
    return (
        not token
        or '"' in token
        or (token.endswith("\\") and bool(re.search(r"\s", token)))
    )


_SHELLS = {
    "sh": ("python3", shlex.quote, " \\"),
    "powershell": ("python", quote_powershell, " `"),
}
WIDTH = 78


def _is_flag(token: str) -> bool:
    return token.startswith("-") and len(token) > 1


@dataclass(frozen=True)
class Program:
    """What starts reqtable on a command line. A console script runs on its own, anything else is run by Python."""

    tokens: tuple[str, ...] = ("reqtable.pyz",)
    via_python: bool = True


def _command(argv: Sequence[str], program: Program, shell: Shell) -> str:
    interpreter, quote, continuation = _SHELLS[shell]
    prefix = [interpreter] if program.via_python else []
    if shell == "powershell" and any(_needs_verbatim(t) for t in argv):
        # After --% every PowerShell passes the rest of the line unchanged, so it can carry C runtime quoting.
        # It has no escape for what PowerShell still reads there, so such a value is refused.
        if any(PS_VERBATIM_UNSAFE.search(t) for t in argv):
            raise GuiError(
                "PowerShell cannot pass this command: one value needs a double quote, and a value has a pipe (|), "
                "&&, a line break or a %name% pair. Use the macOS / Linux (sh) command, or change the value."
            )
        return " ".join(
            [
                *prefix,
                *(quote(t) for t in program.tokens),
                "--%",
                *(quote_windows(t) for t in argv),
            ]
        )
    tokens = [quote(t) for t in argv]
    start = next((i for i, t in enumerate(argv) if _is_flag(t)), len(argv))
    head = " ".join([*prefix, *(quote(t) for t in program.tokens), *tokens[:start]])
    groups: list[list[str]] = []
    for original, token in zip(argv[start:], tokens[start:]):
        if _is_flag(original) or not groups:
            groups.append([token])
        else:
            groups[-1].append(token)
    flat = " ".join([head, *(" ".join(g) for g in groups)])
    if len(flat) <= WIDTH:
        return flat
    return (continuation + "\n").join([head, *("  " + " ".join(g) for g in groups)])


def posix_command(argv: Sequence[str], program: Program = Program()) -> str:
    return _command(argv, program, "sh")


def powershell_command(argv: Sequence[str], program: Program = Program()) -> str:
    return _command(argv, program, "powershell")


@dataclass(frozen=True)
class ScriptStep:
    title: str
    argv: Sequence[str]
    records: bool = False


RECORDS_AGAIN = "# This step records a new entry each time the script runs."


def script(
    steps: Sequence[ScriptStep],
    shell: Shell,
    workdir: Path,
    program: Program = Program(),
) -> str:
    """A runnable script. Titles become comments, and a step that records something says so above its command."""
    if shell == "sh":
        lines = ["#!/bin/sh", "set -e", f"cd {shlex.quote(str(workdir))}"]
        after: list[str] = []
    else:
        lines = [
            "$ErrorActionPreference = 'Stop'",
            f"Set-Location -LiteralPath {quote_powershell(str(workdir))}",
        ]
        # Native commands do not throw on failure, so stop on a non-zero exit code.
        after = ["if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }"]
    for step in steps:
        lines += [
            "",
            "# " + " ".join(step.title.split()),
            *([RECORDS_AGAIN] if step.records else []),
            _command(step.argv, program, shell),
            *after,
        ]
    return "\n".join(lines) + "\n"


@dataclass(frozen=True)
class Launcher:
    """How to start reqtable: the argv to run, its environment, and the command to show a user."""

    run: tuple[str, ...]
    shown: Program
    env: Mapping[str, str]


def _is_console_script(argv0: str) -> bool:
    path = Path(argv0)
    return path.stem.lower() == "reqtable" and path.suffix.lower() in ("", ".exe")


def _on_path(argv0: str) -> bool:
    found = shutil.which("reqtable")
    try:
        return found is not None and os.path.samefile(found, argv0)
    except OSError:
        return False


def launcher(
    workdir: Path, module_file: str | None = None, argv0: str | None = None
) -> Launcher:
    here = Path(module_file or __file__).resolve()
    archive = next((p for p in here.parents if p.is_file()), None)
    if archive is not None:
        return Launcher(
            (sys.executable, str(archive)),
            Program((_shown_path(str(archive), workdir),)),
            {},
        )
    argv0 = sys.argv[0] if argv0 is None else argv0
    program = Program(("-m", "reqtable"))
    if _is_console_script(argv0):
        shown = "reqtable" if _on_path(argv0) else _shown_path(argv0, workdir)
        program = Program((shown,), via_python=False)
    return Launcher(
        (sys.executable, "-m", "reqtable"),
        program,
        {"PYTHONPATH": str(here.parent.parent)},
    )
