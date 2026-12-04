import json
import shutil
import subprocess
import unittest

from reqtable.comparison import COMPARISON_JS
from reqtable.core import ConfigError, load_config
from reqtable.findings import trace_findings
from reqtable.gate_checks import GATE_CHECKS_JS
from reqtable.gates import evaluate_check, format_result
from reqtable.traceability import TRACE_MODEL_JS

HEADERS = [
    "ID",
    "Type",
    "Name",
    "Field",
    "Aliases",
    "Multiple",
    "Definition",
    "Part of",
    "Priority",
    "Requirement",
    "Verification Method",
    "Verified by",
    "Compliance",
    "Rationale",
    "Notes",
]
ADVICE = {"advisory": {"Priority": ["Advice"]}}


def record(id_, type_="Requirement", **cells):
    return {
        **dict.fromkeys(HEADERS, ""),
        "ID": id_,
        "Type": type_,
        **{key.replace("_", " "): value for key, value in cells.items()},
    }


def value(field, name, aliases=""):
    return record(
        f"V-{field}-{name}",
        "Value",
        Field=field,
        Name=name,
        Aliases=aliases,
        Definition="Defined.",
    )


ROWS = [
    record("SYS", "System", Part_of="N/A"),
    record("T1", "Test", Compliance=""),
    record(
        "F1", "Field", Name="Verification Method", Multiple="Yes", Definition="Defined."
    ),
    value("Verification Method", "Test"),
    value("Verification Method", "Analysis"),
    value("Compliance", "Compliant"),
    value("Compliance", "Not applicable", "n/a"),
    value("Rationale", "Because"),
    record("ADV", Priority="advice", Verified_by="N/A", Verification_Method="N / A"),
    record("ADV-BLANK", Priority="Advice", Compliance="Compliant"),
    record("ADV-BROKEN", Priority="Advice", Verified_by="N/A; NOPE"),
    record("ADV-BAD", Priority="Advice", Verification_Method="Bogus"),
    record("MUST-NA", Priority="Must", Verified_by="N/A", Verification_Method="NA"),
    record("MUST-TEXT", Priority="Must", Notes="not  APPLICABLE", Name="NA"),
    record("MUST-MIX", Verified_by="N/A; T1", Verification_Method="N/A; Test"),
    record("MUST-DEF", Compliance="Not applicable"),
    record("MUST-ALIAS", Compliance="n/a"),
    record("MUST-SPELL", Compliance="NA"),
    record("MUST-OK", Verified_by="T1", Verification_Method="Test", Compliance="N/A"),
]


def node(script):
    return json.loads(
        subprocess.run(
            ["node"], input=script, text=True, check=True, capture_output=True
        ).stdout
    )


PRELUDE = (
    TRACE_MODEL_JS
    + COMPARISON_JS
    + GATE_CHECKS_JS
    + f"const headers={json.dumps(HEADERS)},rows={json.dumps(ROWS)};"
)


@unittest.skipUnless(
    shutil.which("node"), "Node is needed to exercise the report's JavaScript"
)
class FindingTests(unittest.TestCase):
    def findings(self, settings, rows=ROWS):
        python = [
            [f.id, f.field, f.message]
            for f in trace_findings(rows, HEADERS, "ID", None, settings)
        ]
        report = node(
            PRELUDE
            + f"const rs={json.dumps(rows)},checks={json.dumps(settings)};"
            + 'console.log(JSON.stringify(buildTraceIndex(rs,r=>r.ID,{headers,idColumn:"ID",checks})'
            ".issues.map(({id,field,message})=>[id,field,message])))"
        )
        self.assertEqual(python, report)
        return python

    def of(self, found, id_):
        return [
            (field, message) for record_id, field, message in found if record_id == id_
        ]

    def test_advice_may_say_not_applicable_but_not_break_links(self):
        found = self.findings(ADVICE)
        self.assertEqual(self.of(found, "ADV"), [])
        self.assertEqual(self.of(found, "ADV-BLANK"), [])
        self.assertEqual(self.of(found, "SYS")[0][0], "Part of")
        self.assertEqual(
            [m for _, m in self.of(found, "ADV-BROKEN")],
            ["“N/A” cannot be combined with other values.", "Target NOPE is missing."],
        )
        self.assertIn("not a defined", self.of(found, "ADV-BAD")[0][1])

    def test_elsewhere_it_counts_as_unanswered(self):
        found = self.findings(ADVICE)
        for id_, fields in (
            ("MUST-NA", ["Verified by", "Verification Method"]),
            ("MUST-TEXT", ["Notes"]),
        ):
            issues = self.of(found, id_)
            self.assertEqual([field for field, _ in issues], fields)
            for _, message in issues:
                self.assertIn("counts as unanswered", message)
        self.assertFalse([m for _, _, m in found if "Target N/A" in m])

    def test_a_defined_value_is_an_answer(self):
        found = self.findings(ADVICE)
        self.assertEqual(self.of(found, "MUST-DEF"), [])
        self.assertIn("replaced spelling", self.of(found, "MUST-ALIAS")[0][1])
        self.assertIn("counts as unanswered", self.of(found, "MUST-SPELL")[0][1])

    def test_mixed_cells_are_reported_once_per_field(self):
        found = self.of(self.findings(ADVICE), "MUST-MIX")
        self.assertEqual(
            found,
            [
                ("Verified by", "“N/A” cannot be combined with other values."),
                ("Verification Method", "“N/A” cannot be combined with other values."),
            ],
        )

    def test_nothing_is_advice_until_configured_and_words_can_be_turned_off(self):
        self.assertTrue(self.of(self.findings(None), "ADV"))
        off = self.findings({"not_applicable": []})
        self.assertIn(("Verified by", "Target N/A is missing."), self.of(off, "ADV"))

    def test_a_record_whose_id_is_a_word_stays_a_link(self):
        rows = [
            record("SYS", "System"),
            record("NA", "Test"),
            record("R", Verified_by="NA"),
        ]
        self.assertEqual(self.findings(ADVICE, rows), [])


@unittest.skipUnless(
    shutil.which("node"), "Node is needed to exercise the report's JavaScript"
)
class GateTests(unittest.TestCase):
    def check(self, condition):
        check = {"id": "c", "description": "d", **condition}
        python = evaluate_check(check, ROWS, HEADERS, "ID", None, [], None, ADVICE)
        report = node(
            PRELUDE
            + f"const checks=buildChecks({json.dumps(ADVICE)},rows,'ID');"
            + f"console.log(JSON.stringify(evaluateGateCheck({json.dumps(check)},rows,'ID',headers,null,[],null,checks)))"
        )
        for key in ("total", "failing", "excused"):
            self.assertEqual(python[key], report[key])
        return python

    def test_filled(self):
        result = self.check({"filled": "Verification Method"})
        self.assertEqual(result["excused"], ["ADV", "ADV-BLANK", "ADV-BROKEN"])
        self.assertIn("MUST-NA", result["failing"])
        result = self.check({"filled": "Compliance"})
        self.assertIn("MUST-DEF", result["excused"])
        self.assertIn("MUST-SPELL", result["failing"])

    def test_linked(self):
        result = self.check({"linked": "Verified by"})
        self.assertEqual(
            result["excused"], ["ADV", "ADV-BLANK", "ADV-BROKEN", "ADV-BAD"]
        )
        self.assertIn("MUST-NA", result["failing"])
        self.assertNotIn("MUST-MIX", result["failing"])

    def test_in(self):
        result = self.check({"in": {"Compliance": ["Compliant"]}})
        self.assertEqual(result["excused"], ["ADV", "ADV-BROKEN", "ADV-BAD"])
        self.assertIn("MUST-DEF", result["failing"])
        result = self.check({"in": {"Verification Method": ["Test"]}})
        self.assertEqual(result["excused"], ["ADV", "ADV-BLANK", "ADV-BROKEN"])
        self.assertIn("ADV-BAD", result["failing"])

    def test_the_cli_says_how_many_were_excused(self):
        result = self.check({"linked": "Verified by"})
        gate = {
            "gate": "G",
            "name": "G",
            "system": None,
            "ready": False,
            "blocked": False,
            "checks": [result],
        }
        self.assertIn("(4 passed as N/A, advice or waived)", format_result(gate)[1])


class VerificationCountTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node is needed")
    def test_counts_by_method_leave_advice_out_of_what_is_missing(self):
        rows = [
            *ROWS[2:5],
            record("A", Verification_Method="Test; Analysis"),
            record("B", Verification_Method="Test"),
            record("C", Verification_Method="N/A"),
            record("D"),
            record("E", Priority="Advice"),
        ]
        groups = dict(
            node(
                PRELUDE
                + f"const rs={json.dumps(rows)},index=buildTraceIndex(rs,r=>r.ID,"
                + f'{{headers,idColumn:"ID",checks:{json.dumps(ADVICE)}}});'
                + 'const shown=[..."ABCDE"].map(id=>index.records.get(id));'
                + "console.log(JSON.stringify(verificationCounts(shown,index.values,index.checks,true)))"
            )
        )
        self.assertEqual(
            groups["Method"], [["Test", 2], ["Analysis", 1], ["No method", 2]]
        )
        self.assertEqual(groups["Tests"], [["No linked tests", 4]])
        self.assertEqual(groups["Advice"], [["Advisory", 1]])


class ConfigTests(unittest.TestCase):
    def test_defaults_and_errors(self):
        checks = load_config(None, {"id_column": "ID"})["checks"]
        self.assertEqual(checks["advisory"], {})
        self.assertIn("N/A", checks["not_applicable"])
        for key, bad in (
            ("checks.not_applicable", "N/A"),
            ("checks.not_applicable", [""]),
            ("checks.advisory", {"Priority": "Advice"}),
            ("checks.advisory", {"Priority": []}),
        ):
            with self.assertRaises(ConfigError):
                load_config(None, {"id_column": "ID", key: bad})


if __name__ == "__main__":
    unittest.main()
