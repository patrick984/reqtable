from __future__ import annotations

from reqtable.core import ConfigError
from tests.generator_support import DiffCase


class MatchingTests(DiffCase):
    def test_snapshots_are_embedded_in_the_report(self) -> None:
        """REQ-002: both snapshots' content is in the report data."""
        old = self.write("old.csv", "ID,Text\nR1,Old\nR2,Gone\n")
        new = self.write("new.csv", "ID,Text\nR1,New\nR3,Added\n")
        result = self.generate(
            "--old", old, "--new", new, "--id-column", "ID", name="d.html"
        )
        self.assertEqual(result.code, 0, result.stderr)
        data = self.data("d.html")
        self.assertEqual(
            data["source"]["old"],
            {
                "headers": ["ID", "Text"],
                "rows": [{"ID": "R1", "Text": "Old"}, {"ID": "R2", "Text": "Gone"}],
            },
        )
        self.assertEqual(
            data["source"]["new"],
            {
                "headers": ["ID", "Text"],
                "rows": [{"ID": "R1", "Text": "New"}, {"ID": "R3", "Text": "Added"}],
            },
        )
        self.assertEqual(
            data["diffStatus"], {"R1": "changed", "R3": "added", "R2": "removed"}
        )

    def test_changed_id_is_a_removal_and_an_addition(self) -> None:
        """REQ-039: identical fields under a new ID are not treated as a rename."""
        data = self.tables("ID,Text\nR1,Same\n", "ID,Text\nR1-X,Same\n")
        self.assertEqual(self.statuses(data), {"R1": "removed", "R1-X": "added"})
        self.assertEqual(data["meta"]["counts"]["changed"], 0)

    def test_ids_match_after_trimming_whitespace(self) -> None:
        """REQ-049."""
        data = self.tables("ID,Text\n R1 ,a\n", "ID,Text\nR1,a\n")
        self.assertEqual(self.order(data), ["R1"])
        counts = data["meta"]["counts"]
        self.assertEqual((counts["added"], counts["removed"]), (0, 0))

    def test_matching_ignores_only_outer_whitespace(self) -> None:
        data = self.tables("ID,Text\nR 1,a\n", "ID,Text\nR1,a\n")
        self.assertEqual(self.statuses(data), {"R 1": "removed", "R1": "added"})


class ComparisonTests(DiffCase):
    def changed(self, old: str, new: str, **config: object) -> str:
        data = self.tables(f"ID,Text\nR1,{old}\n", f"ID,Text\nR1,{new}\n", **config)
        return self.statuses(data)["R1"]

    def test_comparison_is_exact(self) -> None:
        """REQ-040: case and surrounding whitespace are differences."""
        for old, new in (("Shall", "shall"), (" x", "x"), ("x ", "x"), ("x", " x")):
            with self.subTest(old=old, new=new):
                self.assertEqual(self.changed(f'"{old}"', f'"{new}"'), "changed")

    def test_equal_content_is_unchanged(self) -> None:
        self.assertEqual(self.changed("same", "same"), "unchanged")

    def test_line_endings_are_normalised(self) -> None:
        """REQ-041: CRLF and lone CR compare equal to LF."""
        for label, old in (("CRLF", '"a\r\nb"'), ("CR", '"a\rb"')):
            with self.subTest(label):
                data = self.tables(f"ID,Text\nR1,{old}\n", 'ID,Text\nR1,"a\nb"\n')
                self.assertEqual(self.statuses(data), {"R1": "unchanged"})
                self.assertEqual(self.cell(data, "R1", "Text")["old"], "a\nb")

    def test_ignored_column_alone_leaves_row_unchanged(self) -> None:
        """REQ-043 and REQ-024."""
        data = self.tables(
            "ID,Text,Owner\nR1,a,x\n",
            "ID,Text,Owner\nR1,a,y\n",
            diff={"ignore_columns": ["Owner"]},
        )
        self.assertEqual(self.statuses(data), {"R1": "unchanged"})
        self.assertFalse(self.cell(data, "R1", "Owner")["changed"])
        self.assertEqual(data["meta"]["ignoredColumns"], ["Owner"])

    def test_ignored_column_is_not_highlighted_beside_a_real_change(self) -> None:
        data = self.tables(
            "ID,Text,Owner\nR1,a,x\n",
            "ID,Text,Owner\nR1,b,y\n",
            diff={"ignore_columns": ["Owner"]},
        )
        self.assertEqual(self.statuses(data), {"R1": "changed"})
        self.assertTrue(self.cell(data, "R1", "Text")["changed"])
        self.assertFalse(self.cell(data, "R1", "Owner")["changed"])

    def test_unignored_column_change_is_detected(self) -> None:
        data = self.tables("ID,Text,Owner\nR1,a,x\n", "ID,Text,Owner\nR1,a,y\n")
        self.assertEqual(self.statuses(data), {"R1": "changed"})
        self.assertTrue(self.cell(data, "R1", "Owner")["changed"])

    def test_unknown_ignored_column_is_a_configuration_error(self) -> None:
        with self.assertRaisesRegex(ConfigError, "ignored diff column"):
            self.tables(
                "ID,Text\nR1,a\n",
                "ID,Text\nR1,a\n",
                diff={"ignore_columns": ["Nope"]},
            )

    def test_trailing_whitespace_ignored_only_when_enabled(self) -> None:
        """REQ-024: normalisation covers trailing whitespace and nothing else."""
        old, new = 'ID,Text\nR1,"a \nb"\n', 'ID,Text\nR1,"a\nb"\n'
        self.assertEqual(self.statuses(self.tables(old, new)), {"R1": "changed"})
        enabled = {"diff": {"ignore_trailing_whitespace": True}}
        self.assertEqual(
            self.statuses(self.tables(old, new, **enabled)), {"R1": "unchanged"}
        )
        leading = self.tables('ID,Text\nR1," a"\n', "ID,Text\nR1,a\n", **enabled)
        self.assertEqual(self.statuses(leading), {"R1": "changed"})


class OrderTests(DiffCase):
    def test_removed_columns_follow_the_current_schema(self) -> None:
        """REQ-028: an old-only column comes after every current header."""
        data = self.tables("ID,Legacy,Text\nR1,l,a\n", "ID,Text,Owner\nR1,a,x\n")
        names = [column["name"] for column in data["columns"]]
        self.assertEqual(names, ["ID", "Text", "Owner", "Legacy"])
        flags = {c["name"]: (c["oldOnly"], c["newOnly"]) for c in data["columns"]}
        self.assertEqual(flags["Legacy"], (True, False))
        self.assertEqual(flags["Owner"], (False, True))

    def test_added_and_matched_rows_follow_new_order(self) -> None:
        """REQ-054."""
        data = self.tables(
            "ID,Text\nR1,a\nR2,b\nR3,c\n", "ID,Text\nR4,n\nR3,c\nR1,a\nR2,b\n"
        )
        self.assertEqual(self.order(data), ["R4", "R3", "R1", "R2"])

    def test_removed_row_precedes_next_surviving_baseline_row(self) -> None:
        """REQ-055 (Python engine)."""
        data = self.tables("ID,Text\nR1,a\nR2,b\nR3,c\nR4,d\n", "ID,Text\nR1,a\nR4,d\n")
        self.assertEqual(self.order(data), ["R1", "R2", "R3", "R4"])
        self.assertEqual(
            self.statuses(data),
            {"R1": "unchanged", "R2": "removed", "R3": "removed", "R4": "unchanged"},
        )

    def test_trailing_removals_go_last_in_baseline_order(self) -> None:
        data = self.tables("ID,Text\nR1,a\nR2,b\nR3,c\nR4,d\n", "ID,Text\nR1,a\nR2,b\n")
        self.assertEqual(self.order(data), ["R1", "R2", "R3", "R4"])
        self.assertEqual(self.statuses(data)["R4"], "removed")

    def test_removal_before_a_reordered_survivor(self) -> None:
        data = self.tables("ID,Text\nR1,a\nR2,b\nR3,c\n", "ID,Text\nR3,c\nR1,a\n")
        self.assertEqual(self.order(data), ["R2", "R3", "R1"])

    def test_pure_reorder_is_not_a_change(self) -> None:
        """REQ-056."""
        data = self.tables("ID,Text\nR1,a\nR2,b\nR3,c\n", "ID,Text\nR3,c\nR1,a\nR2,b\n")
        self.assertEqual(
            data["meta"]["counts"],
            {"added": 0, "removed": 0, "changed": 0, "unchanged": 3},
        )
        self.assertEqual(self.order(data), ["R3", "R1", "R2"])
