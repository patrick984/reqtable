"""Why a diff marks a record changed: each changed cell, cut to where the versions differ, with hidden characters named."""

import unicodedata
from dataclasses import dataclass
from typing import Any

from .core import CsvTable, InputError, changed_columns, effective_columns

CONTEXT = 20
NAMES = {"\t": "TAB", "\n": "LINE FEED", "\r": "CARRIAGE RETURN"}


@dataclass(frozen=True)
class CellDifference:
    column: str
    old: str
    new: str


def visible(text: str) -> str:
    """Text with each character that looks like another written out as <U+XXXX NAME>.

    Printable ASCII and letters and digits of any script stay as they are. Everything else is named, such as a
    no-break space, a curly quote, a dash, a combining accent or a line break.
    """
    return "".join(
        ch
        if " " <= ch <= "~" or unicodedata.category(ch)[0] in "LN"
        else f"<U+{ord(ch):04X} {NAMES.get(ch) or unicodedata.name(ch, 'UNNAMED')}>"
        for ch in text
    )


def differing_parts(old: str, new: str) -> tuple[str, str]:
    """Each value cut to the span that differs plus a little shared context, marked with … where cut."""
    start = 0
    while start < min(len(old), len(new)) and old[start] == new[start]:
        start += 1
    end = 0
    while end < min(len(old), len(new)) - start and old[-1 - end] == new[-1 - end]:
        end += 1
    left = max(0, start - CONTEXT)
    while left and not old[left - 1].isspace():
        left -= 1

    def cut(value: str) -> str:
        right = min(len(value), len(value) - end + CONTEXT)
        return (
            ("…" if left else "")
            + visible(value[left:right])
            + ("…" if right < len(value) else "")
        )

    return cut(old), cut(new)


def explain_record(
    old: CsvTable, new: CsvTable, record_id: str, config: dict[str, Any]
) -> list[CellDifference]:
    missing = [table.label for table in (old, new) if record_id not in table.by_id]
    if missing:
        raise InputError(f"{record_id} is not in {' or '.join(missing)}")
    old_row, new_row = old.by_id[record_id], new.by_id[record_id]
    columns = effective_columns(old, new, config)
    return [
        CellDifference(
            column, *differing_parts(old_row.get(column, ""), new_row.get(column, ""))
        )
        for column in changed_columns(old_row, new_row, columns, config)
    ]
