"""Which records are advice and where N/A is an answer. Python and the report follow the same rules."""

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any

DEFAULT_CHECKS: dict[str, Any] = {
    "advisory": {},
    "not_applicable": ["N/A", "NA", "n/a", "Not applicable"],
}
# The whitespace JavaScript's \s matches.
_WHITESPACE = frozenset("\t\n\v\f\r                  　﻿")
UNANSWERED = (
    "“{}” counts as unanswered here. Use it in advisory requirements, "
    "or define it as a value of this column."
)
MIXED = "“{}” cannot be combined with other values."


def _key(text: Any) -> str:
    value = "" if text is None else str(text)
    return "".join(c for c in value if c not in _WHITESPACE).lower()


def _parts(text: Any) -> list[str]:
    pieces = ("" if text is None else str(text)).split(";")
    return [part for part in (p.strip("".join(_WHITESPACE)) for p in pieces) if part]


class Checks:
    def __init__(
        self,
        settings: dict[str, Any] | None,
        rows: Iterable[dict[str, str]],
        id_column: str,
    ):
        settings = {**DEFAULT_CHECKS, **(settings or {})}
        self.words = {_key(word) for word in settings["not_applicable"]}
        self.advisory = {
            column: {_key(value) for value in values}
            for column, values in settings["advisory"].items()
        }
        self.answers_everywhere = {id_column, "Type", "Name"}
        self.defined = set()
        for row in rows:
            if _key(row.get("Type")) != "value":
                continue
            field = "".join(_parts(row.get("Field")))
            for spelling in (row.get("Name"), *_parts(row.get("Aliases"))):
                if _key(spelling) in self.words:
                    self.defined.add((field, _key(spelling)))

    def is_word(self, text: Any) -> bool:
        return _key(text) in self.words

    def is_advisory(self, row: dict[str, str]) -> bool:
        return _key(row.get("Type")) in ("", "requirement") and any(
            _key(part) in values
            for column, values in self.advisory.items()
            for part in _parts(row.get(column))
        )

    def says_not_applicable(self, row: dict[str, str], column: str) -> bool:
        """Whether the whole cell is an N/A word, in a column and record where that is not just text."""
        return (
            column not in self.answers_everywhere
            and _key(row.get("Type")) not in ("value", "field")
            and self.is_word(row.get(column))
        )

    def accepts(self, row: dict[str, str], column: str, text: Any) -> bool:
        return self.is_advisory(row) or (column, _key(text)) in self.defined

    def unanswered(self, row: dict[str, str], column: str) -> bool:
        return not _key(row.get(column)) or (
            self.says_not_applicable(row, column)
            and not self.accepts(row, column, row.get(column))
        )


CHECKS_JS = (
    r"""
function buildChecks(settings,rows,idColumn){
  const {advisory,not_applicable}={advisory:{},not_applicable:__NOT_APPLICABLE__,...settings};
  const key=text=>String(text??"").replace(/\s+/g,"").toLowerCase();
  const parts=text=>String(text??"").split(";").map(part=>part.trim()).filter(Boolean);
  const words=new Set(not_applicable.map(key)),plain=new Set([idColumn,"Type","Name"]),defined=new Set();
  const advice=Object.entries(advisory).map(([column,values])=>[column,new Set(values.map(key))]);
  for(const row of rows){
    if(key(row.Type)!=="value")continue;
    for(const spelling of [row.Name,...parts(row.Aliases)]){
      if(words.has(key(spelling)))defined.add(JSON.stringify([parts(row.Field).join(""),key(spelling)]));
    }
  }
  const isWord=text=>words.has(key(text));
  const isAdvisory=row=>["","requirement"].includes(key(row.Type))
    &&advice.some(([column,values])=>parts(row[column]).some(part=>values.has(key(part))));
  // Whether the whole cell is an N/A word, in a column and record where that is not just text.
  const saysNotApplicable=(row,column)=>words.size>0&&!plain.has(column)&&!["value","field"].includes(key(row.Type))&&isWord(row[column]);
  const accepts=(row,column,text)=>isAdvisory(row)||defined.has(JSON.stringify([column,key(text)]));
  const unanswered=(row,column)=>!key(row[column])||(saysNotApplicable(row,column)&&!accepts(row,column,row[column]));
  return {isWord,isAdvisory,saysNotApplicable,accepts,unanswered,columns:advice.map(([column])=>column),
    unansweredMessage:text=>__UNANSWERED__.replace("{}",()=>text),mixedMessage:text=>__MIXED__.replace("{}",()=>text)};
}
""".replace("__NOT_APPLICABLE__", json.dumps(DEFAULT_CHECKS["not_applicable"]))
    .replace("__UNANSWERED__", json.dumps(UNANSWERED))
    .replace("__MIXED__", json.dumps(MIXED))
)
