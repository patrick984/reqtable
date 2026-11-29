"""A starter requirements document: a few example records that teach the format.

The table is built from data. `PARTS` is the registry of optional parts, and the command line, the GUI and the docs all
read it, so a new part is one entry. Only `write_starter` touches the disk.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Sequence

from .core import ConfigError, OutputError

Row = dict[str, str]

DEFAULT_PREFIX = "REQ"
CORE_COLUMNS = (
    "ID",
    "Type",
    "Name",
    "Requirement",
    "Rationale",
    "Priority",
    "Verification Method",
)
PREFIX_PATTERN = re.compile(r"[A-Za-z][A-Za-z0-9_-]*")

# Each example requirement: name, text, rationale, priority, verification methods.
REQUIREMENTS = (
    (
        "Sign in",
        "The system shall let a registered user sign in with an email address and a password.",
        "People need an account so that their saved work stays private.",
        "Must",
        "Test; Demonstration",
    ),
    (
        "Encrypted sign-in",
        "The system shall send all sign-in traffic over TLS.",
        "Passwords must not be readable by anyone on the network.",
        "Must",
        "Test",
    ),
    (
        "Lockout",
        "The system shall lock an account for 15 minutes after five failed sign-in attempts.",
        "Locking slows down anyone guessing a password.",
        "Should",
        "Demonstration",
    ),
)


def record_id(prefix: str, number: int) -> str:
    return f"{prefix}-{number:03d}"


def slug(text: str) -> str:
    """Uppercase, with anything else turned into a hyphen, as the report's Add value does."""
    return re.sub(r"[^A-Z0-9]+", "-", text.upper()).strip("-")


def value_id(field_name: str, name: str) -> str:
    return f"VAL-{slug(field_name)}-{slug(name)}"


@dataclass(frozen=True)
class Contribution:
    """What a part adds: its own records, and extra cells on the example requirements, keyed by requirement ID."""

    records: tuple[Row, ...]
    requirement_cells: dict[str, Row] = field(default_factory=dict)


@dataclass(frozen=True)
class Part:
    id: str
    label: str
    help: str
    columns: tuple[str, ...]
    contribute: Callable[[str], Contribution]

    @property
    def flag(self) -> str:
        return "--with-" + self.id

    @property
    def dest(self) -> str:
        return "with_" + self.id


def _glossary(prefix: str) -> Contribution:
    return Contribution(
        (
            {
                "ID": "TERM-001",
                "Type": "Term",
                "Name": "Transport Layer Security",
                "Definition": "The standard that encrypts traffic between a browser and a server.",
                "Aliases": "TLS",
            },
            {
                "ID": "TERM-002",
                "Type": "Term",
                "Name": "Registered User",
                "Definition": "A person who has created an account.",
                "Aliases": "Account Holder",
            },
        )
    )


PRIORITIES = (
    ("Must", "Required for the release."),
    ("Should", "Expected, but the release can go ahead without it."),
    ("Could", "Wanted if time allows."),
)
METHODS = (
    ("Inspection", "Look at the product or its documents."),
    ("Analysis", "Show it by calculation or reasoning."),
    ("Demonstration", "Operate it and watch the result."),
    ("Test", "Run it under controlled conditions and record the results."),
)


def _values(prefix: str) -> Contribution:
    def field_record(name: str, definition: str, multiple: str) -> Row:
        return {
            "ID": "FIELD-" + slug(name),
            "Type": "Field",
            "Name": name,
            "Definition": definition,
            "Multiple": multiple,
        }

    def value_records(
        field_name: str, values: tuple[tuple[str, str], ...]
    ) -> list[Row]:
        return [
            {
                "ID": value_id(field_name, name),
                "Type": "Value",
                "Name": name,
                "Field": field_name,
                "Definition": definition,
            }
            for name, definition in values
        ]

    return Contribution(
        (
            field_record(
                "Priority", "How urgently the requirement must be delivered.", ""
            ),
            *value_records("Priority", PRIORITIES),
            field_record(
                "Verification Method",
                "How the requirement is shown to be met. List several, separated by semicolons.",
                "Yes",
            ),
            *value_records("Verification Method", METHODS),
        )
    )


def _tests(prefix: str) -> Contribution:
    first, second, third = (record_id(prefix, n) for n in (1, 2, 3))
    return Contribution(
        (
            {
                "ID": "FIELD-VERIFICATION-ACTIVITY",
                "Type": "Field",
                "Name": "Verification Activity",
                "Definition": "The phase or event of verification a test belongs to. Enter the ID or Name of a Verification activity record.",
                "Values from": "Verification activity",
            },
            {
                "ID": "ACT-001",
                "Type": "Verification activity",
                "Name": "Sign-in verification session",
                "Requirement": "The session in which the sign-in tests are run and their results recorded.",
            },
            {
                "ID": "TP-001",
                "Type": "Test plan",
                "Name": "Sign-in checks",
                "Requirement": "Everything that proves sign-in works.",
            },
            {
                "ID": "TEST-001",
                "Type": "Test",
                "Name": "Sign-in and TLS test",
                "Requirement": "Sign in with a valid and an invalid password. Confirm the page loads over HTTPS only.",
                "Verification Method": "Test",
                "Test plan": "TP-001",
                "Verification Activity": "ACT-001",
            },
            {
                "ID": "TEST-002",
                "Type": "Test",
                "Name": "Sign-in walkthrough",
                "Requirement": "Walk through sign-in and five failed attempts by hand.",
                "Verification Method": "Demonstration",
                "Test plan": "TP-001",
                "Verification Activity": "ACT-001",
            },
        ),
        {
            first: {"Verified by": "TEST-001; TEST-002"},
            second: {"Verified by": "TEST-001"},
            third: {"Verified by": "TEST-002"},
        },
    )


def _systems(prefix: str) -> Contribution:
    first, second, third = (record_id(prefix, n) for n in (1, 2, 3))
    return Contribution(
        (
            {
                "ID": "SYS-002",
                "Type": "System",
                "Name": "Sign-in service",
                "Part of": "SYS-001",
            },
        ),
        {
            first: {"Allocated to": "SYS-002"},
            second: {"Allocated to": "SYS-002"},
            third: {"Allocated to": "SYS-001"},
        },
    )


PARTS: tuple[Part, ...] = (
    Part(
        "glossary",
        "Glossary",
        "Terms the requirements use, such as TLS, with their definitions.",
        ("Definition", "Aliases"),
        _glossary,
    ),
    Part(
        "values",
        "Allowed values",
        "Limits Priority and Verification Method to a short list, and defines each value.",
        ("Field", "Multiple", "Definition"),
        _values,
    ),
    Part(
        "tests",
        "Tests",
        "A test plan, a verification activity and two tests, linked to the requirements they verify.",
        (
            "Verified by",
            "Test plan",
            "Definition",
            "Values from",
            "Verification Activity",
        ),
        _tests,
    ),
    Part(
        "systems",
        "Systems",
        "A subsystem of the product, with requirements allocated to it.",
        ("Part of", "Allocated to"),
        _systems,
    ),
)
PARTS_BY_ID = {part.id: part for part in PARTS}

# The report expects exactly one top-level system, so the core always has one.
TOP_SYSTEM: Row = {
    "ID": "SYS-001",
    "Type": "System",
    "Name": "Example product",
    "Part of": "",
}


def starter_table(prefix: str, parts: Sequence[Part]) -> tuple[list[str], list[Row]]:
    chosen = [part for part in PARTS if part in parts]
    contributions = [part.contribute(prefix) for part in chosen]
    extra: dict[str, Row] = {}
    for contribution in contributions:
        for requirement, cells in contribution.requirement_cells.items():
            extra.setdefault(requirement, {}).update(cells)
    requirements = []
    for number, (name, text, rationale, priority, methods) in enumerate(
        REQUIREMENTS, 1
    ):
        identifier = record_id(prefix, number)
        requirements.append(
            {
                "ID": identifier,
                "Type": "",
                "Name": name,
                "Requirement": text,
                "Rationale": rationale,
                "Priority": priority,
                "Verification Method": methods,
                **extra.get(identifier, {}),
            }
        )
    header = list(CORE_COLUMNS)
    for part in chosen:
        header += [column for column in part.columns if column not in header]
    records = [
        *requirements,
        TOP_SYSTEM,
        *(row for contribution in contributions for row in contribution.records),
    ]
    return header, [
        {column: row.get(column, "") for column in header} for row in records
    ]


def reserved_prefixes() -> frozenset[str]:
    """The ID prefixes the example records use besides the requirements'."""
    _, rows = starter_table(DEFAULT_PREFIX, PARTS)
    return frozenset(row["ID"].split("-")[0].upper() for row in rows if row["Type"])


def clean_prefix(text: str) -> str:
    prefix = text.strip().rstrip("-")
    if not PREFIX_PATTERN.fullmatch(prefix):
        raise ConfigError(
            "--id-prefix must start with a letter and use only letters, digits, hyphens and underscores"
        )
    if prefix.upper() in reserved_prefixes():
        raise ConfigError(
            f"--id-prefix {prefix} is used by the example records. Choose another prefix"
        )
    return prefix


def write_starter(path: str, prefix: str, parts: Sequence[Part]) -> int:
    """Write the starter as UTF-8 CSV with a BOM and CRLF, as the report's Save CSV does. Returns the record count.

    The file is created exclusively, so an existing document is never replaced, even by a race."""
    destination = Path(path)
    if destination.suffix.lower() != ".csv":
        raise ConfigError(
            f"--new-document needs a file name ending in .csv, not {path}"
        )
    header, rows = starter_table(prefix, parts)
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("x", encoding="utf-8", newline="") as handle:
            handle.write("﻿")
            writer = csv.DictWriter(handle, header, lineterminator="\r\n")
            writer.writeheader()
            writer.writerows(rows)
    except FileExistsError:
        raise OutputError(
            f"{destination} already exists. A new document never replaces a file, so choose another name"
        ) from None
    except OSError as exc:
        raise OutputError(f"cannot write {destination}: {exc}") from exc
    return len(rows)
