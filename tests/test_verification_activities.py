from __future__ import annotations

import unittest

from reqtable.findings import trace_findings

HEADERS = [
    "ID",
    "Type",
    "Name",
    "Definition",
    "Aliases",
    "Field",
    "Multiple",
    "Values from",
    "Verification Level",
    "Verification Activity",
    "Second Activity",
]
SYSTEM = {"ID": "SYS", "Type": "System"}


def level_field(multiple: str = "") -> dict:
    return {
        "ID": "FL",
        "Type": "Field",
        "Name": "Verification Level",
        "Definition": "Where on the V.",
        "Multiple": multiple,
    }


def levels(*names: str) -> list[dict]:
    return [
        {
            "ID": f"LV-{name}",
            "Type": "Value",
            "Field": "Verification Level",
            "Name": name,
            "Aliases": "UAT" if name == "Acceptance" else "",
            "Definition": "A level.",
        }
        for name in names
    ]


def activity_field(name: str = "Verification Activity") -> dict:
    return {
        "ID": f"F-{name}",
        "Type": "Field",
        "Name": name,
        "Definition": "The activity.",
        "Values from": "Verification activity",
    }


def activity(id: str, name: str, level: str = "") -> dict:
    return {
        "ID": id,
        "Type": "Verification activity",
        "Name": name,
        "Verification Level": level,
    }


def test(id: str, level: str = "", act: str = "", **extra: str) -> dict:
    return {
        "ID": id,
        "Type": "Test",
        "Verification Level": level,
        "Verification Activity": act,
        **extra,
    }


def messages(rows: list[dict]) -> list[str]:
    found = trace_findings([SYSTEM, *rows], HEADERS, "ID")
    return [f"{f.id}|{f.field}|{f.message}" for f in found]


BASE = [
    level_field("Yes"),
    *levels("Unit", "Integration", "System", "Acceptance"),
    activity_field(),
    activity("ACT-U", "CI unit tests", "Unit; Integration"),
    activity("ACT-A", "UAT session", "Acceptance"),
]
CHOOSE = "Choose the verification activity this test belongs to."


class TestActivityTests(unittest.TestCase):
    def test_matching_levels_and_activities_have_no_findings(self):
        rows = [
            *BASE,
            test("T1", "Unit", "ACT-U"),
            test("T2", "Acceptance", "UAT session"),
            test("T4", "Unit; Acceptance", "ACT-A"),
        ]
        self.assertEqual(messages(rows), [])

    def test_an_alias_counts_as_its_value(self):
        self.assertEqual(
            messages([*BASE, test("T1", "UAT", "ACT-A")]),
            ["T1|Verification Level|“UAT” is a replaced spelling; use “Acceptance”."],
        )

    def test_empty_activity_cell(self):
        self.assertEqual(
            messages([*BASE, test("T1", "Unit")]),
            [f"T1|Verification Activity|{CHOOSE}"],
        )

    def test_no_empty_cell_finding_without_activity_records(self):
        rows = [level_field(), *levels("Unit"), activity_field(), test("T1", "Unit")]
        self.assertEqual(messages(rows), [])

    def test_no_empty_cell_finding_without_an_activity_column(self):
        rows = [*BASE[:-3], activity("ACT-U", "CI unit tests"), test("T1", "Unit")]
        self.assertEqual(messages(rows), [])

    def test_only_tests_are_asked_for_an_activity(self):
        rows = [*BASE, {"ID": "R1", "Verification Level": "Unit"}]
        self.assertEqual(messages(rows), [])

    def test_level_mismatch(self):
        self.assertEqual(
            messages([*BASE, test("T1", "Unit", "ACT-A")]),
            [
                "T1|Verification Level|T1 is at “Unit”, but its activity ACT-A is at “Acceptance”."
            ],
        )

    def test_level_sets_are_listed(self):
        rows = [*BASE, test("T1", "System; Acceptance", "ACT-U")]
        self.assertEqual(
            messages(rows),
            [
                "T1|Verification Level|T1 is at “System”, “Acceptance”, but its activity ACT-U is at “Unit”, “Integration”."
            ],
        )

    def test_mismatch_names_the_activity_by_id_when_chosen_by_name(self):
        self.assertEqual(
            messages([*BASE, test("T1", "Unit", "UAT session")]),
            [
                "T1|Verification Level|T1 is at “Unit”, but its activity ACT-A is at “Acceptance”."
            ],
        )

    def test_a_missing_level_on_either_side_is_not_compared(self):
        rows = [
            *BASE,
            activity("ACT-N", "Unplaced"),
            test("T1", "", "ACT-A"),
            test("T2", "Unit", "ACT-N"),
        ]
        self.assertEqual(messages(rows), [])

    def test_every_activity_column_is_checked(self):
        rows = [
            *BASE,
            activity_field("Second Activity"),
            test("T1", "Unit", "ACT-U", **{"Second Activity": "ACT-A"}),
            test("T2", "Unit", "", **{"Second Activity": "ACT-U"}),
        ]
        self.assertEqual(
            messages(rows),
            [
                "T1|Verification Level|T1 is at “Unit”, but its activity ACT-A is at “Acceptance”.",
                f"T2|Verification Activity|{CHOOSE}",
            ],
        )


if __name__ == "__main__":
    unittest.main()
