from __future__ import annotations

import json
import os
import unittest

from reqtable.gui import GuiError
from reqtable.gui_mapping import save_mapping
from tests.generator_support import CliCase

CSV = "ID,Text\nR-1,The system shall start.\n"


class OutputOverwritesInputTests(CliCase):
    def refused(self, *argv: object, survivor: str) -> None:
        path = self.root / survivor
        before = path.read_bytes()
        result = self.run_cli(*argv)
        self.assertEqual(result.code, 3, result.stderr)
        self.assertIn("same file", result.stderr)
        self.assertEqual(path.read_bytes(), before)

    def test_report_refuses_input_as_output(self) -> None:
        same = self.write("same.csv", CSV)
        self.refused(same, "--id-column", "ID", "-o", same, survivor="same.csv")

    def test_same_file_through_another_spelling(self) -> None:
        same = self.write("same.csv", CSV)
        alias = self.root / "." / "same.csv"
        self.refused(same, "--id-column", "ID", "-o", alias, survivor="same.csv")

    def test_diff_refuses_old_and_new_as_output(self) -> None:
        old = self.write("old.csv", CSV)
        new = self.write("new.csv", CSV)
        for target, name in ((old, "old.csv"), (new, "new.csv")):
            with self.subTest(name):
                self.refused(
                    "--old",
                    old,
                    "--new",
                    new,
                    "--id-column",
                    "ID",
                    "-o",
                    target,
                    survivor=name,
                )

    def test_extract_comments_refuses_report_as_output(self) -> None:
        report = self.write("x.html", "<html>report</html>")
        self.refused(
            "--extract-comments",
            report,
            "--id-column",
            "ID",
            "-o",
            report,
            survivor="x.html",
        )

    def test_gate_package_refuses_input_as_output(self) -> None:
        same = self.write("same.csv", CSV)
        self.refused(
            same,
            "--gate-package",
            "SRR",
            "--id-column",
            "ID",
            "-o",
            same,
            survivor="same.csv",
        )

    def test_xlsx_to_csv_refuses_input_as_output(self) -> None:
        book = self.write("book.xlsx", b"not really a workbook")
        self.refused(book, "-o", book, survivor="book.xlsx")

    def test_symlink_and_hardlink_are_the_same_file(self) -> None:
        same = self.write("same.csv", CSV)
        for kind, make in (("symlink", os.symlink), ("hardlink", os.link)):
            with self.subTest(kind):
                alias = self.root / f"{kind}.csv"
                make(same, alias)
                self.refused(
                    same, "--id-column", "ID", "-o", alias, survivor="same.csv"
                )

    def test_config_and_decisions_refused_as_output(self) -> None:
        source = self.write("in.csv", CSV)
        config = self.write("config.json", '{"idColumn": "ID"}')
        self.refused(source, "-c", config, "-o", config, survivor="config.json")
        decisions = self.write("decisions.csv", "ID\n")
        self.refused(
            source,
            "--import-decisions",
            decisions,
            "-o",
            decisions,
            survivor="decisions.csv",
        )

    def test_file_named_like_a_git_revision_is_still_a_file(self) -> None:
        self.write("git:x.csv", CSV)
        self.write("git:c.json", '{"idColumn": "ID"}')
        self.write("in.csv", CSV)
        here = os.getcwd()
        os.chdir(self.root)
        try:
            self.refused(
                "git:x.csv",
                "--id-column",
                "ID",
                "-o",
                "git:x.csv",
                survivor="git:x.csv",
            )
            self.refused(
                "in.csv", "-c", "git:c.json", "-o", "git:c.json", survivor="git:c.json"
            )
        finally:
            os.chdir(here)

    def test_missing_output_is_not_the_same_file(self) -> None:
        source = self.write("in.csv", CSV)
        result = self.generate(source, "--id-column", "ID", name="fresh.html")
        self.assertEqual(result.code, 0, result.stderr)


class OutputOverwritesBaselineStoreTests(CliCase):
    def setUp(self) -> None:
        super().setUp()
        self.source = self.write("x.csv", CSV)
        self.config_path = self.config(id_column="ID", baselines={"store": "files"})
        made = self.run_cli(
            self.source, "-c", self.config_path, "--create-baseline", "SRR"
        )
        self.assertEqual(made.code, 0, made.stderr)
        self.folder = self.root / "baselines" / "SRR"

    def test_output_inside_the_store_is_refused(self) -> None:
        for name in ("requirements.csv", "manifest.json", "source.csv", "new.html"):
            with self.subTest(name):
                target = self.folder / name
                before = target.read_bytes() if target.exists() else None
                result = self.run_cli(self.source, "-c", self.config_path, "-o", target)
                self.assertEqual(result.code, 3, result.stderr)
                self.assertIn("baseline store", result.stderr)
                after = target.read_bytes() if target.exists() else None
                self.assertEqual(after, before)

    def test_gate_package_refuses_the_manifest_as_output(self) -> None:
        manifest = self.folder / "manifest.json"
        before = manifest.read_bytes()
        result = self.run_cli(
            self.source, "-c", self.config_path, "--gate-package", "SRR", "-o", manifest
        )
        self.assertEqual(result.code, 3, result.stderr)
        self.assertEqual(manifest.read_bytes(), before)

    def test_create_baseline_for_a_system_that_nests_is_refused(self) -> None:
        self.write(
            "sys.csv",
            "ID,Text,Type,Part of\nPWR,Power.,System,\nPWR/1,Unit.,System,PWR\n"
            "../SRR/x,Odd.,System,\n",
        )
        sys_source = self.root / "sys.csv"
        config = self.config(
            id_column="ID", traceability=True, baselines={"store": "files"}
        )
        self.assertEqual(
            self.run_cli(
                sys_source, "-c", config, "--create-baseline", "DDR", "--system", "PWR"
            ).code,
            0,
        )
        watched = self.root / "baselines"
        before = {p: p.read_bytes() for p in watched.rglob("*") if p.is_file()}
        for system in ("PWR/1", "../SRR/x"):
            with self.subTest(system):
                result = self.run_cli(
                    sys_source,
                    "-c",
                    config,
                    "--create-baseline",
                    "DDR",
                    "--system",
                    system,
                )
                self.assertEqual(result.code, 3, result.stderr)
                self.assertNotIn("Created", result.stdout)
                self.assertEqual(
                    {p: p.read_bytes() for p in watched.rglob("*") if p.is_file()},
                    before,
                )

    def test_a_baseline_older_versions_created_with_a_backslash_system_stays_guarded(
        self,
    ) -> None:
        """Older versions accepted any System ID, so a name rule must not hide an existing baseline."""
        sys_source = self.write(
            "sys.csv", "ID,Text,Type,Part of\nPWR,Power.,System,\na\\b,Back.,System,\n"
        )
        config = self.config(
            id_column="ID", traceability=True, baselines={"store": "files"}
        )
        folder = self.root / "baselines" / "DDR" / "a\\b"
        folder.mkdir(parents=True)
        made = json.loads((self.folder / "manifest.json").read_text(encoding="utf-8"))
        made.update(name="DDR/a\\b", gate="DDR", system="a\\b")
        (folder / "manifest.json").write_text(json.dumps(made), encoding="utf-8")
        watched = self.root / "baselines"
        before = {p: p.read_bytes() for p in watched.rglob("*") if p.is_file()}
        listed = self.run_cli(sys_source, "-c", config, "--list-baselines")
        self.assertEqual(listed.code, 0, listed.stderr)
        self.assertIn("DDR/a\\b", listed.stdout)
        result = self.run_cli(sys_source, "-c", config, "-o", folder / "manifest.json")
        self.assertEqual(result.code, 3, result.stderr)
        self.assertEqual(
            {p: p.read_bytes() for p in watched.rglob("*") if p.is_file()}, before
        )

    def test_output_beside_the_store_is_allowed(self) -> None:
        result = self.run_cli(
            self.source, "-c", self.config_path, "-o", self.root / "baselines.html"
        )
        self.assertEqual(result.code, 0, result.stderr)

    def test_extract_comments_refuses_a_baseline_file_as_output(self) -> None:
        report = self.root / "rep.html"
        made = self.run_cli(self.source, "-c", self.config_path, "-o", report)
        self.assertEqual(made.code, 0, made.stderr)
        for name in ("requirements.csv", "manifest.json", "source.csv"):
            with self.subTest(name):
                target = self.folder / name
                before = target.read_bytes()
                result = self.run_cli(
                    "--extract-comments", report, "-c", self.config_path, "-o", target
                )
                self.assertEqual(result.code, 3, result.stderr)
                self.assertIn("baseline", result.stderr)
                self.assertEqual(target.read_bytes(), before)

    def test_extract_comments_to_an_ordinary_folder_is_allowed(self) -> None:
        report = self.root / "rep.html"
        made = self.run_cli(self.source, "-c", self.config_path, "-o", report)
        self.assertEqual(made.code, 0, made.stderr)
        for out in (
            self.root / "comments.csv",
            self.root / "baselines" / "comments.csv",
        ):
            with self.subTest(out.name):
                result = self.run_cli(
                    "--extract-comments", report, "-c", self.config_path, "-o", out
                )
                self.assertEqual(result.code, 0, result.stderr)

    def test_saving_a_mapping_never_changes_a_baseline_file(self) -> None:
        for name in ("manifest.json", "requirements.csv.json", "extra.json"):
            with self.subTest(name):
                target = self.folder / name
                before = target.read_bytes() if target.exists() else None
                with self.assertRaises(GuiError) as raised:
                    save_mapping(self.root, f"baselines/SRR/{name}", {}, True)
                self.assertIn("baseline", str(raised.exception))
                after = target.read_bytes() if target.exists() else None
                self.assertEqual(after, before)

    def test_saving_a_mapping_beside_a_baseline_is_allowed(self) -> None:
        for path in ("mapping.json", "baselines/mapping.json"):
            with self.subTest(path):
                self.assertIn("saved", save_mapping(self.root, path, {}, True))

    def test_new_document_refuses_a_path_inside_a_baseline(self) -> None:
        target = self.folder / "extra.csv"
        result = self.run_cli("--new-document", target)
        self.assertEqual(result.code, 3, result.stderr)
        self.assertIn("baseline", result.stderr)
        self.assertFalse(target.exists())

    def test_new_document_beside_a_baseline_is_allowed(self) -> None:
        result = self.run_cli("--new-document", self.root / "baselines" / "doc.csv")
        self.assertEqual(result.code, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
