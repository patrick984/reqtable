from __future__ import annotations

import unittest

from reqtable.findings import trace_findings

HEADERS = [
    "ID",
    "Type",
    "Name",
    "Definition",
    "Field",
    "Multiple",
    "Values from",
    "Plan ref",
]
SYSTEM = {"ID": "SYS", "Type": "System"}
PLANS = [
    {"ID": "TP-1", "Type": "Test plan", "Name": "Alpha"},
    {"ID": "TP-2", "Type": "Test plan", "Name": "Shared"},
    {"ID": "TP-3", "Type": "Test plan", "Name": "Shared"},
]


def field(multiple: str = "", source: str = "Test plan") -> dict:
    return {
        "ID": "F1",
        "Type": "Field",
        "Name": "Plan ref",
        "Definition": "The plan.",
        "Multiple": multiple,
        "Values from": source,
    }


def messages(rows: list[dict]) -> list[str]:
    found = trace_findings([SYSTEM, *rows], HEADERS, "ID")
    return [f"{f.id}|{f.field}|{f.message}" for f in found]


def cell(text: str) -> dict:
    return {"ID": "R1", "Plan ref": text}


class RecordSourcedColumnTests(unittest.TestCase):
    def test_id_or_name_is_accepted(self):
        self.assertEqual(messages([field(), *PLANS, cell("TP-1")]), [])
        self.assertEqual(messages([field(), *PLANS, cell("Alpha")]), [])
        self.assertEqual(
            messages([field("Yes"), *PLANS, cell("TP-1; Alpha; TP-2")]), []
        )

    def test_unknown_token(self):
        self.assertEqual(
            messages([field(), *PLANS, cell("Nowhere")]),
            ["R1|Plan ref|“Nowhere” is not a Test plan ID or name."],
        )

    def test_case_mismatch_suggests_the_exact_spelling(self):
        self.assertEqual(
            messages([field(), *PLANS, cell("tp-1")]),
            [
                "R1|Plan ref|“tp-1” is spelled differently from a Test plan ID or name; use “TP-1”."
            ],
        )
        self.assertEqual(
            messages([field(), *PLANS, cell("alpha")]),
            [
                "R1|Plan ref|“alpha” is spelled differently from a Test plan ID or name; use “Alpha”."
            ],
        )

    def test_shared_name_is_ambiguous_and_names_the_ids(self):
        self.assertEqual(
            messages([field(), *PLANS, cell("Shared")]),
            [
                "R1|Plan ref|“Shared” is the name of more than one Test plan: TP-2, TP-3. Use an ID."
            ],
        )
        self.assertEqual(messages([field(), *PLANS, cell("TP-2")]), [])

    def test_duplicates_in_a_multiple_cell(self):
        self.assertEqual(
            messages([field("Yes"), *PLANS, cell("TP-1; TP-1")]),
            ["R1|Plan ref|“TP-1” is listed more than once."],
        )

    def test_too_many_in_a_single_cell(self):
        self.assertEqual(
            messages([field(), *PLANS, cell("TP-1; TP-2")]),
            [
                "R1|Plan ref|“TP-1; TP-2” is not a Test plan ID or name. Plan ref allows one value."
            ],
        )

    def test_only_records_of_the_source_type_count(self):
        rows = [field(), *PLANS, {"ID": "OTHER", "Type": "Need", "Name": "Alpha"}]
        self.assertEqual(
            messages([*rows, cell("OTHER")]),
            ["R1|Plan ref|“OTHER” is not a Test plan ID or name."],
        )


class FieldRecordTests(unittest.TestCase):
    def test_unknown_record_type(self):
        self.assertEqual(
            messages([field(source="Test plans"), *PLANS, cell("anything")]),
            ["F1|Values from|Unknown record type “Test plans”."],
        )

    def test_value_and_field_cannot_be_sources(self):
        for source in ("Value", "Field"):
            with self.subTest(source):
                self.assertEqual(
                    messages([field(source=source)]),
                    [
                        f"F1|Values from|“{source}” records cannot be a source of values. Define Value records instead."
                    ],
                )

    def test_both_sources_report_once_and_values_win(self):
        value = {
            "ID": "V1",
            "Type": "Value",
            "Field": "Plan ref",
            "Name": "Beta",
            "Definition": "Defined.",
        }
        self.assertEqual(
            messages([field(), value, *PLANS, cell("Beta")]),
            [
                "F1|Values from|“Plan ref” has Value records, so it cannot also take its values from Test plan records. Use one."
            ],
        )

    def test_reserved_column_is_refused_as_before(self):
        reserved = {**field(), "Name": "Values from"}
        self.assertEqual(
            messages([reserved]),
            [
                "F1|Name|“Values from” is a reserved column and cannot have defined values."
            ],
        )


if __name__ == "__main__":
    unittest.main()
