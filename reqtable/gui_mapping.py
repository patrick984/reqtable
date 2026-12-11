"""The GUI's workbook mapping builder: what each kind of table can fill in, and the pure code that turns a form into
the ``xlsx.sources`` mapping documented in docs/excel.md. Only ``preview_mapping`` and ``save_mapping`` touch the disk."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

from .baselines import baseline_folder_holding
from .checks import DEFAULT_CHECKS
from .core import (
    ConfigError,
    ReqtableError,
    atomic_write_text,
    validate_checks,
    validate_column_views,
    validate_headings,
    validate_xlsx_records,
    validate_xlsx_sources,
)
from .findings import TRACE_FIELDS, trace_ids
from .gui import BadRequest, GuiError, guess_id_column
from .traceability import TRACE_COLUMNS
from .xlsx import SourceStats, XlsxSelection, import_workbook

ID_COLUMN = "ID"
FIELD_COLUMN = "Field"
SEPARATORS = ((",", "Comma"), (";", "Semicolon"), ("newline", "New line"))
LIST_SEPARATOR = ","
DEFAULT_CATEGORY = "Category"
SAMPLE_ROWS = 5
MAX_CHOICES = 30
MAX_CHOICE_LENGTH = 60
KEEP, MAP, EXCLUDE = "keep", "map", "exclude"
FIELD_CHOICES = (
    ("Priority", "Priority"),
    ("Verification Method", "Verification Method"),
    ("Verification Level", "Verification Level (verification stages)"),
    ("Execution", "Execution (manual or automated)"),
    ("Compliance", "Compliance"),
    ("Result", "Result"),
)


@dataclass(frozen=True)
class Target:
    """An output column a role offers. `hints` are other header names that should be matched to it automatically."""

    column: str
    label: str
    list_separator: bool = False
    hints: tuple[str, ...] = ()


@dataclass(frozen=True)
class Role:
    id: str
    label: str
    help: str
    type: str | None
    targets: tuple[Target, ...]
    id_prefix: str = ""
    needs_field: bool = False
    merge: bool = False
    headings: bool = False


def _id(label: str = "ID") -> Target:
    return Target(ID_COLUMN, label, hints=("id",))


NAME = Target("Name", "Name", hints=("title",))
REFERENCE = Target("Reference", "Link or citation", hints=("url", "link"))
METHOD = Target("Verification Method", "Verification Method", True, ("method",))
LEVEL = Target(
    "Verification Level",
    "Verification Level (verification stages)",
    True,
    ("level", "stage"),
)

ACTIVITY_TYPE = "Verification activity"
ACTIVITY_COLUMN = "Verification Activity"


def activity_rule(id_column: str) -> dict[str, str]:
    """The Field record that makes a test's activity cell hold a Verification activity."""
    return {
        id_column: "FIELD-VERIFICATION-ACTIVITY",
        "Type": "Field",
        "Name": ACTIVITY_COLUMN,
        "Values from": ACTIVITY_TYPE,
        "Definition": "The phase or event of verification a test belongs to.",
    }


ROLES: tuple[Role, ...] = (
    Role(
        "requirements",
        "Requirements",
        "The requirements themselves. Each row keeps its own Type.",
        None,
        (
            _id("ID"),
            Target("Name", "Short title", hints=("title",)),
            Target(
                "Requirement",
                "Requirement text",
                hints=("text", "description", "shall"),
            ),
            Target("Priority", "Priority"),
            METHOD,
            LEVEL,
            Target("Verified by", "Tests that verify it", True, ("tests",)),
            Target("Allocated to", "Systems it is allocated to", True),
            Target("Derived from", "Parent requirements", True, ("parent",)),
            Target("Source refs", "Needs and sources", True, ("sources",)),
            Target("Rationale", "Rationale"),
            Target("Compliance", "Compliance (is it met?)"),
            Target("Type", "Record type", hints=("kind",)),
        ),
        headings=True,
    ),
    Role(
        "glossary",
        "Glossary terms",
        "Words and abbreviations the project defines. Each row becomes a Term.",
        "Term",
        (
            _id("ID"),
            Target("Name", "Term", hints=("name", "word")),
            Target("Definition", "Meaning", hints=("meaning", "description")),
            Target(
                "Aliases",
                "Other spellings",
                True,
                ("abbreviation", "synonyms", "alias"),
            ),
            Target("Auto Link", "Link automatically in text", hints=("autolink",)),
            REFERENCE,
        ),
        id_prefix="TERM-",
    ),
    Role(
        "values",
        "Allowed values",
        "The values a column may hold, such as Must and Should for Priority, or Unit and System for Verification Level.",
        "Value",
        (
            _id("ID"),
            Target(FIELD_COLUMN, "Column the value belongs to", hints=("column",)),
            Target("Name", "Allowed value", hints=("value",)),
            Target("Definition", "Meaning", hints=("meaning", "description")),
            Target("Aliases", "Old spellings", True, ("synonyms", "alias")),
            REFERENCE,
        ),
        id_prefix="VAL-",
        needs_field=True,
    ),
    Role(
        "tests",
        "Tests",
        "Tests, scripts or checklists that verify requirements. The description lands in the Requirement column.",
        "Test",
        (
            _id("ID"),
            Target("Name", "Test title", hints=("title", "name")),
            Target(
                "Requirement", "Description", hints=("description", "text", "steps")
            ),
            Target("Test plan", "Test plan", hints=("plan",)),
            Target(
                ACTIVITY_COLUMN,
                "Verification activity (phase)",
                hints=(
                    "activity",
                    "event",
                    "verification event",
                    "phase",
                    "verification phase",
                    "test phase",
                ),
            ),
            METHOD,
            LEVEL,
            Target("Execution", "How it is run (Manual or Automated)"),
            Target(
                "Pass Criteria",
                "Pass criteria",
                hints=("expected result", "success criteria"),
            ),
            Target("Result", "Result", hints=("status",)),
            Target("Result Date", "Result date", hints=("date", "test date")),
            Target(
                "Configuration Tested",
                "Configuration tested (version or serial number)",
                hints=("configuration", "version", "serial number"),
            ),
            Target(
                "Evidence",
                "Evidence (link to the report)",
                hints=("test report", "report"),
            ),
            Target(
                "Responsible",
                "Responsible person or organisation",
                hints=("tester", "assignee"),
            ),
            Target("Reference", "Link to the test", hints=("url", "link")),
        ),
        id_prefix="TEST-",
    ),
    Role(
        "plans",
        "Test plans",
        "Groups of tests. The description lands in the Requirement column.",
        "Test plan",
        (
            _id("ID"),
            Target("Name", "Plan title", hints=("title",)),
            Target("Requirement", "Description", hints=("description", "text")),
            REFERENCE,
        ),
        id_prefix="PLAN-",
    ),
    Role(
        "activities",
        "Verification activities",
        "Phases or events of verification, such as factory acceptance. The description lands in the Requirement column.",
        ACTIVITY_TYPE,
        (
            _id("ID"),
            Target(
                "Name", "Activity name", hints=("title", "activity", "event", "phase")
            ),
            Target("Requirement", "Description", hints=("description", "text")),
            LEVEL,
            REFERENCE,
        ),
        id_prefix="ACT-",
    ),
    Role(
        "fields",
        "Column rules",
        "Rules for columns: whether a cell may hold several values, and which records its values come from.",
        "Field",
        (
            _id("ID"),
            Target("Name", "Column the rule is for", hints=("column", "field")),
            Target("Definition", "Meaning", hints=("meaning", "description")),
            Target("Multiple", "Several values allowed (Yes or No)"),
            Target("Values from", "Record type the values come from"),
        ),
        id_prefix="FIELD-",
    ),
    Role(
        "systems",
        "Systems",
        "The systems and subsystems the requirements are allocated to.",
        "System",
        (
            _id("ID"),
            NAME,
            Target("Part of", "Parent system", hints=("parent",)),
            REFERENCE,
        ),
        id_prefix="SYS-",
    ),
    Role(
        "needs",
        "Needs",
        "Stakeholder needs that requirements trace back to. The description lands in the Requirement column.",
        "Need",
        (
            _id("ID"),
            NAME,
            Target("Requirement", "Description", hints=("description", "text")),
            Target("Source refs", "Sources", True, ("sources",)),
            REFERENCE,
        ),
        id_prefix="NEED-",
    ),
    Role(
        "sources",
        "Sources",
        "Documents, standards or people that needs and requirements cite.",
        "Source",
        (_id("ID"), NAME, REFERENCE),
        id_prefix="SRC-",
    ),
)
ROLES += (
    Role(
        "merge",
        "Details for existing requirements (matched by ID)",
        "Fills in cells of requirements that are already imported, matching each row by ID. Use it for a verification "
        "matrix sheet, or add a tests table a second time here to link its tests to the requirements they verify.",
        None,
        (
            Target(
                ID_COLUMN,
                "Requirement ID (which requirement this row is about)",
                True,
                (
                    "requirement",
                    "requirements",
                    "requirement id",
                    "req",
                    "req id",
                    "verifies",
                ),
            ),
            LEVEL,
            METHOD,
            Target(
                "Verified by",
                "Tests that verify it",
                True,
                ("test", "tests", "test id"),
            ),
            Target("Priority", "Priority"),
            Target("Rationale", "Rationale"),
        ),
        merge=True,
    ),
)
ROLES_BY_ID = {role.id: role for role in ROLES}


@dataclass(frozen=True)
class ColumnView:
    """A report view whose columns the import can choose. `starts_with` is what the choice starts from."""

    id: str
    label: str
    types: tuple[str, ...]
    starts_with: tuple[str, ...]


VIEWS = (
    ColumnView(
        "requirements",
        "Requirements",
        ("Requirement",),
        (
            "Category",
            "Requirement",
            "Priority",
            "Acceptance Criteria",
            "Verification Method",
            "Verification Level",
        ),
    ),
    ColumnView(
        "verification",
        "Verification",
        ("Requirement",),
        (
            "Requirement",
            "Acceptance Criteria",
            "Verification Method",
            "Verification Level",
            "Verified by",
            "Compliance",
        ),
    ),
    ColumnView(
        "tests",
        "Tests",
        ("Test",),
        (
            "Name",
            "Test plan",
            "Requirement",
            "Pass Criteria",
            "Verification Method",
            "Verification Level",
            ACTIVITY_COLUMN,
            "Execution",
            "Result",
            "Result Date",
            "Configuration Tested",
            "Evidence",
            "Responsible",
            "Reference",
        ),
    ),
    ColumnView(
        "test-plans", "Test plans", ("Test plan",), ("Name", "Reference", "Requirement")
    ),
    ColumnView(
        "activities",
        "Activities",
        (ACTIVITY_TYPE,),
        ("Name", "Verification Level", "Reference", "Requirement"),
    ),
    ColumnView(
        "sources",
        "Needs and sources",
        ("Need", "Source"),
        ("Type", "Name", "Requirement", "Reference"),
    ),
    ColumnView(
        "terms",
        "Glossary terms",
        ("Term",),
        ("Name", "Definition", "Aliases", "Auto Link"),
    ),
    ColumnView(
        "values",
        "Glossary values",
        ("Value", "Field"),
        (
            "Type",
            "Field",
            "Name",
            "Definition",
            "Multiple",
            "Values from",
            "Aliases",
            "Reference",
        ),
    ),
    ColumnView("all", "All fields", (), ()),
)


def role_named(role_id: str) -> Role:
    try:
        return ROLES_BY_ID[role_id]
    except KeyError:
        raise BadRequest(f"unknown role {role_id!r}") from None


def role_for_type(record_type: str | None) -> Role | None:
    return next((role for role in ROLES if role.type == record_type), None)


def mapping_json() -> dict[str, Any]:
    return {
        "roles": [asdict(role) for role in ROLES],
        "separators": [{"value": value, "label": label} for value, label in SEPARATORS],
        "fields": [{"value": value, "label": label} for value, label in FIELD_CHOICES],
        "id_column": ID_COLUMN,
        "views": [asdict(view) for view in VIEWS],
        "not_applicable": DEFAULT_CHECKS["not_applicable"],
    }


def suggest_columns(role: Role, headers: list[str]) -> dict[str, Any]:
    """Prefill: each header goes to the role target it is named after. Any other header is kept as it is, except in a
    merge source, where a kept column would be added to every requirement."""
    guessed_id = guess_id_column(headers)
    taken: set[str] = set()
    columns = []
    for header in headers:
        name = header.strip().casefold()
        target = None
        for candidate in role.targets:
            if candidate.column in taken:
                continue
            if candidate.column == ID_COLUMN and not role.merge:
                hit = header == guessed_id and bool(guessed_id)
            else:
                hit = name in {
                    candidate.column.casefold(),
                    candidate.label.casefold(),
                    *candidate.hints,
                }
            if hit:
                target = candidate
                break
        if target is None:
            columns.append(
                {
                    "header": header,
                    "action": EXCLUDE if role.merge else KEEP,
                    "to": "",
                    "separator": "",
                }
            )
            continue
        taken.add(target.column)
        columns.append(
            {
                "header": header,
                "action": MAP,
                "to": target.column,
                "separator": LIST_SEPARATOR if target.list_separator else "",
            }
        )
    if role.merge and ID_COLUMN not in taken and guessed_id:
        # A merge key is the requirement a row points to; a header that only looks like an ID is the fallback.
        fallback = next(c for c in columns if c["header"] == guessed_id)
        if fallback["action"] != MAP:
            fallback.update(action=MAP, to=ID_COLUMN, separator=LIST_SEPARATOR)
            taken.add(ID_COLUMN)
    has_id = ID_COLUMN in taken
    return {
        "columns": columns,
        "id_prefix": "" if has_id or role.merge else role.id_prefix,
    }


@dataclass(frozen=True)
class ColumnDraft:
    header: str
    action: str
    to: str
    separator: str

    @property
    def output(self) -> str:
        return self.to if self.action == MAP else self.header


@dataclass(frozen=True)
class HeadingRows:
    """Rows whose `column` cell holds one of `values` are category names; the requirements below one get its text in `into`."""

    column: str
    values: tuple[str, ...]
    text: str
    into: str = DEFAULT_CATEGORY

    def to_json(self) -> dict[str, Any]:
        return {
            "column": self.column,
            "values": list(self.values),
            **({"text": self.text} if self.text else {}),
            "into": self.into,
        }

    @classmethod
    def from_json(cls, headings: Mapping[str, Any]) -> HeadingRows:
        return cls(
            headings["column"],
            tuple(headings["values"]),
            headings.get("text", ""),
            headings["into"],
        )


@dataclass(frozen=True)
class SourceDraft:
    kind: str
    name: str
    header_row: int | None
    role: Role | None
    field: str
    id_prefix: str
    columns: tuple[ColumnDraft, ...]
    extra: Mapping[str, Any]
    raw: Mapping[str, Any] | None = None
    headings: HeadingRows | None = None

    @property
    def where(self) -> str:
        return f"{self.kind} {self.name!r}"


def _text(value: object, where: str) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise BadRequest(f"{where} must be text")
    return value.strip()


def _parse_column(item: object, where: str) -> ColumnDraft:
    if not isinstance(item, Mapping):
        raise BadRequest(f"{where} must be an object")
    action = _text(item.get("action", KEEP), f"{where}.action")
    if action not in (KEEP, MAP, EXCLUDE):
        raise BadRequest(f"{where}.action must be keep, map or exclude")
    return ColumnDraft(
        _text(item.get("header"), f"{where}.header"),
        action,
        _text(item.get("to"), f"{where}.to"),
        _text(item.get("separator"), f"{where}.separator"),
    )


def _parse_headings(item: object, where: str) -> HeadingRows | None:
    if item is None:
        return None
    if not isinstance(item, Mapping):
        raise BadRequest(f"{where} must be an object")
    values = item.get("values", [])
    if not isinstance(values, list):
        raise BadRequest(f"{where}.values must be a list")
    return HeadingRows(
        _text(item.get("column"), f"{where}.column"),
        tuple(v for v in (_text(v, f"{where}.values") for v in values) if v),
        _text(item.get("text"), f"{where}.text"),
        _text(item.get("into"), f"{where}.into"),
    )


def _parse_source(item: object, index: int) -> SourceDraft:
    where = f"sources[{index}]"
    if not isinstance(item, Mapping):
        raise BadRequest(f"{where} must be an object")
    kind = _text(item.get("kind"), f"{where}.kind")
    if kind not in ("table", "sheet"):
        raise BadRequest(f"{where}.kind must be table or sheet")
    name = _text(item.get("name"), f"{where}.name")
    if not name:
        raise BadRequest(f"{where}.name is required")
    if isinstance(item.get("raw"), Mapping):
        return SourceDraft(kind, name, None, None, "", "", (), {}, item["raw"])
    row = item.get("header_row")
    header_row = None if row in (None, "") else row
    if header_row is not None and (
        isinstance(header_row, bool) or not isinstance(header_row, int)
    ):
        try:
            header_row = int(str(header_row))
        except ValueError:
            raise BadRequest(f"{where}.header_row must be a number") from None
    role_id = _text(item.get("role"), f"{where}.role")
    columns = item.get("columns", [])
    extra = item.get("extra", {})
    if not isinstance(columns, list) or not isinstance(extra, Mapping):
        raise BadRequest(f"{where} has columns or extra of the wrong shape")
    return SourceDraft(
        kind,
        name,
        header_row,
        role_named(role_id) if role_id else None,
        _text(item.get("field"), f"{where}.field"),
        _text(item.get("id_prefix"), f"{where}.id_prefix"),
        tuple(
            _parse_column(column, f"{where}.columns[{i}]")
            for i, column in enumerate(columns)
        ),
        extra,
        headings=_parse_headings(item.get("headings"), f"{where}.headings"),
    )


def _build_headings(draft: SourceDraft) -> dict[str, Any]:
    headings = draft.headings
    assert headings is not None
    if not headings.column:
        raise GuiError(f"{draft.where}: choose which column marks a heading row")
    if not headings.values:
        raise GuiError(
            f"{draft.where}: say which value in {headings.column!r} marks a heading row, such as Heading"
        )
    if not headings.into:
        raise GuiError(f"{draft.where}: say which column receives the category")
    return headings.to_json()


def build_source(draft: SourceDraft, id_column: str) -> dict[str, Any]:
    if draft.raw is not None:
        return dict(draft.raw)
    assert draft.role is not None
    role = draft.role
    if draft.headings and not role.headings:
        raise BadRequest(f"{draft.where}: {role.label} cannot have heading rows")
    source: dict[str, Any] = {draft.kind: draft.name}
    if draft.kind == "sheet" and draft.header_row is not None:
        source["header_row"] = draft.header_row
    if role.type:
        source["type"] = role.type
    if role.merge:
        source["merge"] = True
        if not any(c.action == MAP and c.to == ID_COLUMN for c in draft.columns):
            raise GuiError(
                f"{draft.where}: choose which column holds the requirement ID, so each row finds its requirement"
            )
    empty = [c.header for c in draft.columns if c.action == MAP and not c.to]
    if empty:
        raise GuiError(
            f"{draft.where}: choose where {empty[0]!r} goes, keep it as it is, or leave it out"
        )
    columns = {
        c.header: out
        for c in draft.columns
        if c.action == MAP
        and (out := id_column if c.to == ID_COLUMN else c.to) != c.header
    }
    outputs = [c.output for c in draft.columns if c.action != EXCLUDE]
    for output, count in Counter(outputs).items():
        if count > 1:
            raise GuiError(f"{draft.where}: more than one column goes to {output!r}")
    if columns:
        source["columns"] = columns
    exclude = [c.header for c in draft.columns if c.action == EXCLUDE]
    if exclude:
        source["exclude"] = exclude
    lists = {
        (id_column if c.output == ID_COLUMN else c.output): c.separator
        for c in draft.columns
        if c.action != EXCLUDE and c.separator
    }
    if lists:
        source["lists"] = lists
    constants = dict(draft.extra.get("set", {}))
    if role.needs_field and FIELD_COLUMN not in outputs:
        if not draft.field:
            raise GuiError(
                f"{draft.where}: say which column these values are for, or map a column to {FIELD_COLUMN!r}"
            )
        constants[FIELD_COLUMN] = draft.field
    if constants:
        source["set"] = constants
    if draft.id_prefix and not role.merge:
        source["id_prefix"] = draft.id_prefix
    if draft.headings:
        source["headings"] = _build_headings(draft)
    return {
        **source,
        **{k: v for k, v in draft.extra.items() if k not in source and k != "set"},
    }


def links_activities(drafts: Sequence[SourceDraft]) -> bool:
    """Whether the drafts import both activities and the tests that name them."""
    roles = {draft.role.id for draft in drafts if draft.role}
    return "activities" in roles and any(
        draft.role
        and draft.role.id == "tests"
        and any(
            c.action != EXCLUDE and c.output == ACTIVITY_COLUMN for c in draft.columns
        )
        for draft in drafts
    )


def _parse_checks(checks: object) -> dict[str, Any]:
    if not isinstance(checks, Mapping) or set(checks) - set(DEFAULT_CHECKS):
        raise GuiError("checks must hold only 'advisory' and 'not_applicable'.")
    if not isinstance(checks.get("advisory", {}), Mapping):
        raise GuiError("checks.advisory must be an object.")
    try:
        validate_checks({**DEFAULT_CHECKS, **checks})
    except ConfigError as exc:
        raise GuiError(str(exc)) from exc
    return dict(checks)


def build_mapping(form: Mapping[str, Any]) -> dict[str, Any]:
    """The JSON configuration a form describes, validated the way the importer validates it."""
    if not isinstance(form, Mapping) or not isinstance(form.get("sources"), list):
        raise BadRequest("expected {sources: [...]}")
    id_column = _text(form.get("id_column"), "id_column") or ID_COLUMN
    extra = form.get("extra", {})
    xlsx_extra = form.get("xlsx_extra", {})
    if not isinstance(extra, Mapping) or not isinstance(xlsx_extra, Mapping):
        raise BadRequest("extra must be an object")
    drafts = [_parse_source(item, i) for i, item in enumerate(form["sources"])]
    chosen = [d for d in drafts if d.raw is not None or d.role is not None]
    if not chosen:
        raise GuiError(
            "Choose at least one table or sheet to import, and say what it holds."
        )
    sources = [build_source(draft, id_column) for draft in chosen]
    views = form.get("views") or {}
    checks = _parse_checks(form.get("checks") or {})
    columns = extra.get("columns", {})
    if not isinstance(columns, Mapping):
        raise BadRequest("columns must be an object")
    records = list(xlsx_extra.get("records", []))
    if form.get("activity_rule") and links_activities(drafts):
        records.append(activity_rule(id_column))
    mapping = {
        "id_column": id_column,
        "traceability": True,
        **{
            k: v
            for k, v in extra.items()
            if k not in ("id_column", "traceability", "xlsx")
        },
        **({"columns": {**columns, "views": views}} if views else {}),
        **({"checks": checks} if checks else {}),
        "xlsx": {
            **{k: v for k, v in xlsx_extra.items() if k != "sources"},
            "sources": sources,
            **({"records": records} if records else {}),
        },
    }
    try:
        validate_column_views(views)
        validate_xlsx_sources(sources)
        validate_xlsx_records(records)
    except ConfigError as exc:
        raise GuiError(str(exc)) from exc
    return mapping


def form_from_mapping(mapping: object) -> tuple[dict[str, Any], list[str]]:
    """Best effort inverse of build_mapping. Anything the form cannot show is kept untouched and listed in the notes."""
    if not isinstance(mapping, Mapping):
        raise GuiError(
            "That file is not a reqtable settings file: its top level must be a JSON object."
        )
    xlsx = mapping.get("xlsx")
    sources = xlsx.get("sources") if isinstance(xlsx, Mapping) else None
    if not isinstance(sources, list) or not sources:
        raise GuiError(
            "That settings file has no xlsx.sources, so there is no workbook mapping to edit."
        )
    notes: list[str] = []
    extra = {
        k: v
        for k, v in mapping.items()
        if k not in ("id_column", "traceability", "xlsx")
    }
    id_column = mapping.get("id_column") or ID_COLUMN
    xlsx_extra = {k: v for k, v in xlsx.items() if k != "sources"}  # type: ignore[union-attr]
    views: Any = {}
    columns = extra.get("columns")
    if isinstance(columns, Mapping) and "views" in columns:
        try:
            validate_column_views(columns["views"])
        except ConfigError as exc:
            raise GuiError(str(exc)) from exc
        views = columns["views"]
        extra["columns"] = {k: v for k, v in columns.items() if k != "views"}
        if not extra["columns"]:
            del extra["columns"]
    checks = _parse_checks(extra.pop("checks", {}))
    records = xlsx_extra.get("records")
    has_rule = isinstance(records, list) and activity_rule(id_column) in records
    if has_rule:
        others = [r for r in records if r != activity_rule(id_column)]  # type: ignore[union-attr]
        xlsx_extra = {k: v for k, v in xlsx_extra.items() if k != "records"}
        if others:
            xlsx_extra["records"] = others
    for key in extra:
        notes.append(f"Kept as it is, not editable here: {key}")
    for key in xlsx_extra:
        notes.append(f"Kept as it is, not editable here: xlsx.{key}")
    if mapping.get("traceability") is False:
        notes.append(
            "The file turns traceability off. Sources with a record type need it, so it is switched on."
        )
    form_sources = [
        _source_form(source, index, notes, id_column)
        for index, source in enumerate(sources)
    ]
    return {
        "id_column": mapping.get("id_column") or ID_COLUMN,
        "sources": form_sources,
        "views": views,
        "checks": checks,
        "activity_rule": has_rule
        or not {"activities", "tests"} <= {s.get("role") for s in form_sources},
        "extra": extra,
        "xlsx_extra": xlsx_extra,
    }, notes


def _loadable_headings(headings: object) -> HeadingRows | None:
    try:
        validate_headings(headings, "headings")
    except ConfigError:
        return None
    return HeadingRows.from_json(headings)  # type: ignore[arg-type]


def _source_form(
    source: object, index: int, notes: list[str], id_column: str
) -> dict[str, Any]:
    if not isinstance(source, Mapping) or ("table" in source) == ("sheet" in source):
        raise GuiError(
            f"xlsx.sources[{index}] needs exactly one of 'table' or 'sheet'."
        )
    kind = "table" if "table" in source else "sheet"
    name = str(source[kind])
    constants = (
        dict(source.get("set", {})) if isinstance(source.get("set"), Mapping) else {}
    )
    type_name = source.get("type") or constants.get("Type")
    role = (
        role_for_type(type_name)
        if type_name != "Requirement"
        else ROLES_BY_ID["requirements"]
    )
    if source.get("merge") is True:
        role = ROLES_BY_ID["merge"] if not type_name else None
    if role is None or ("type" in source and "Type" in constants):
        notes.append(
            f"{kind.capitalize()} {name!r} has a record type this form cannot edit, so it is kept exactly as it is."
        )
        return {"kind": kind, "name": name, "raw": dict(source)}
    headings = _loadable_headings(source.get("headings")) if role.headings else None
    handled = {
        kind,
        "header_row",
        "columns",
        "exclude",
        "lists",
        "id_prefix",
        "set",
        "type",
        "merge",
        *(("headings",) if headings else ()),
    }
    extra = {k: v for k, v in source.items() if k not in handled}
    if type_name == "Requirement":
        extra["type"] = "Requirement"
    constants.pop("Type", None)
    field = constants.pop(FIELD_COLUMN, "") if role.needs_field else ""
    if constants:
        extra["set"] = {**extra.get("set", {}), **constants}
    for key in extra:
        notes.append(
            f"{kind.capitalize()} {name!r}: kept as it is, not editable here: {key}"
        )
    columns: dict[str, dict[str, Any]] = {}
    for header, to in (source.get("columns") or {}).items():
        columns[header] = {
            "header": header,
            "action": MAP,
            "to": ID_COLUMN if to == id_column else to,
            "separator": "",
        }
    for header in source.get("exclude") or []:
        columns[header] = {
            "header": header,
            "action": EXCLUDE,
            "to": "",
            "separator": "",
        }
    for output, separator in (
        (ID_COLUMN if k == id_column else k, v)
        for k, v in (source.get("lists") or {}).items()
    ):
        match = next(
            (c for c in columns.values() if c["action"] == MAP and c["to"] == output),
            None,
        ) or columns.setdefault(
            output, {"header": output, "action": KEEP, "to": "", "separator": ""}
        )
        match["separator"] = separator
    if (
        role.needs_field
        and not field
        and FIELD_COLUMN
        not in {
            c["to"] if c["action"] == MAP else c["header"] for c in columns.values()
        }
    ):
        columns[FIELD_COLUMN] = {
            "header": FIELD_COLUMN,
            "action": KEEP,
            "to": "",
            "separator": "",
        }
    return {
        "kind": kind,
        "name": name,
        "header_row": source.get("header_row"),
        "role": role.id,
        "field": field,
        "id_prefix": source.get("id_prefix", ""),
        "columns": list(columns.values()),
        "extra": extra,
        "headings": headings.to_json() if headings else None,
    }


def _heading_summary(headings: Mapping[str, Any], stats: SourceStats) -> dict[str, Any]:
    found = Counter(stats.categories)
    return {
        "removed": stats.headings_removed,
        "categories": [
            {"name": name, "count": count} for name, count in found.items() if name
        ],
        "uncategorised": found.get("", 0),
        "warning": None
        if stats.headings_removed
        else f"No row in {headings['column']!r} says {' or '.join(headings['values'])}.",
    }


def _choices(
    headers: Sequence[str], rows: Sequence[Sequence[str]], id_column: str
) -> dict[str, dict[str, list[str]]]:
    """Per column that holds a short list of values: the values requirements use and the values defined for it."""
    records = [dict(zip(headers, row)) for row in rows]
    used: dict[str, dict[str, None]] = {}
    defined: dict[str, dict[str, None]] = {}
    long: set[str] = set()
    skipped = {id_column, "Type", *TRACE_FIELDS}
    for record in records:
        kind = record.get("Type", "").strip() or "Requirement"
        if kind == "Value" and record.get(FIELD_COLUMN, "").strip():
            names = defined.setdefault(record[FIELD_COLUMN].strip(), {})
            name = record.get("Name", "").strip()
            names.update({name: None} if name else {})
        if kind != "Requirement":
            continue
        for column, cell in record.items():
            if column in skipped or not cell.strip():
                continue
            values = used.setdefault(column, {})
            if len(cell) > MAX_CHOICE_LENGTH or len(values) > MAX_CHOICES:
                long.add(column)
            else:
                values.update(dict.fromkeys(trace_ids(cell)))
    return {
        column: {
            "used": list(used.get(column, {})),
            "defined": list(defined.get(column, {})),
        }
        for column in headers
        if column in defined
        or (column in used and column not in long and len(used[column]) <= MAX_CHOICES)
    }


def preview_mapping(workbook: Path, mapping: Mapping[str, Any]) -> dict[str, Any]:
    """Run the importer on the draft once: rows per source, record types and warnings, or the error the CLI would give."""
    sources = mapping["xlsx"]["sources"]
    try:
        imported = import_workbook(
            workbook,
            XlsxSelection(),
            sources,
            mapping["id_column"],
            True,
            False,
            mapping["xlsx"].get("records", []),
        )
    except (ReqtableError, OSError) as exc:
        return {"error": str(exc)}
    counts = []
    headers, *records = imported.block.rows
    start = 0
    for source, stats in zip(sources, imported.sources):
        entry: dict[str, Any] = {"name": stats.name, "rows": stats.rows}
        if stats.rows is not None:
            end = start + stats.rows
            entry["sample"] = [
                dict(zip(headers, row))
                for row in records[start : min(end, start + SAMPLE_ROWS)]
            ]
            start = end
        if "headings" in source:
            entry["headings"] = _heading_summary(source["headings"], stats)
        counts.append(entry)
    rows = imported.block.rows
    type_at = rows[0].index("Type") if "Type" in rows[0] else None
    types = Counter(
        (row[type_at].strip() if type_at is not None else "") or "Requirement"
        for row in rows[1:]
    )
    return {
        "sources": counts,
        "types": dict(types),
        "total": len(rows) - 1,
        "headers": rows[0],
        # A report with traceability adds the columns it needs that the workbook lacks.
        "columns": [*rows[0], *(c for c in TRACE_COLUMNS if c not in rows[0])],
        "choices": _choices(rows[0], rows[1:], mapping["id_column"]),
        "warnings": list(imported.warnings),
    }


def save_mapping(
    workdir: Path, path: str, mapping: Mapping[str, Any], overwrite: bool
) -> dict[str, Any]:
    if not path.strip():
        raise GuiError("Choose where to save the mapping.")
    target = workdir / path
    if target.suffix.lower() != ".json":
        raise GuiError("The mapping file name must end in .json.")
    folder = baseline_folder_holding(target)
    if folder:
        raise GuiError(
            f"{path} is inside the baseline folder {folder}. Choose another place to save the mapping."
        )
    if target.exists() and not overwrite:
        return {"exists": True, "path": str(target)}
    atomic_write_text(str(target), json.dumps(mapping, indent=2) + "\n")
    return {"saved": str(target)}


def load_mapping(workdir: Path, path: str) -> dict[str, Any]:
    if not path.strip():
        raise GuiError("Choose a mapping file to load.")
    try:
        mapping = json.loads((workdir / path).read_text(encoding="utf-8"))
    except OSError as exc:
        raise GuiError(f"Cannot read {path}: {exc.strerror or exc}") from exc
    except ValueError as exc:
        raise GuiError(f"{path} is not valid JSON: {exc}") from exc
    form, notes = form_from_mapping(mapping)
    return {"form": form, "notes": notes}
