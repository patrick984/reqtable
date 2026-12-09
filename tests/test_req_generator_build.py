from __future__ import annotations

import csv
import html
import io
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path
from unittest import mock

import build
from reqtable import __version__
from reqtable.core import OutputError, atomic_write_text
from tests.generator_support import CliCase, report_data

REPO = Path(__file__).resolve().parent.parent
CSV = "ID,Text\nR1,a\nR2,b\n"


class ZipappTests(CliCase):
    """REQ-121 and REQ-122."""

    @classmethod
    def setUpClass(cls) -> None:
        import tempfile

        cls._dist = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._dist.cleanup)
        with mock.patch.object(build, "DIST", Path(cls._dist.name)):
            build.main()
        cls.pyz = Path(cls._dist.name) / "reqtable.pyz"

    def clean_env(self) -> dict[str, str]:
        return {
            "PATH": os.environ.get("PATH", ""),
            "SOURCE_DATE_EPOCH": "1700000000",
            "TZ": "UTC",
        }

    def run_pyz(self, *argv: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-I", str(self.pyz), *argv],
            cwd=self.root,
            env=self.clean_env(),
            capture_output=True,
            text=True,
        )

    def run_source(self, *argv: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "reqtable", *argv],
            cwd=self.root,
            env={**self.clean_env(), "PYTHONPATH": str(REPO)},
            capture_output=True,
            text=True,
        )

    def test_archive_has_main_and_is_compressed(self) -> None:
        with zipfile.ZipFile(self.pyz) as archive:
            names = set(archive.namelist())
            self.assertIn("__main__.py", names)
            self.assertIn("reqtable/cli.py", names)
            self.assertTrue(
                all(
                    info.compress_type == zipfile.ZIP_DEFLATED
                    for info in archive.infolist()
                    if not info.is_dir()
                )
            )
        self.assertFalse(any("__pycache__" in name for name in names))

    def test_version_runs_without_the_source_tree(self) -> None:
        completed = self.run_pyz("--version")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn(__version__, completed.stdout)

    def test_reports_match_the_source_run(self) -> None:
        self.write("a.csv", CSV)
        self.write("b.csv", "ID,Text\nR1,changed\nR3,new\n")
        for label, argv in (
            ("snapshot", ["a.csv", "--id-column", "ID"]),
            ("diff", ["--old", "a.csv", "--new", "b.csv", "--id-column", "ID"]),
        ):
            with self.subTest(label):
                (self.root / "pyz").mkdir(exist_ok=True)
                (self.root / "src").mkdir(exist_ok=True)
                from_pyz = self.run_pyz(*argv, "-o", f"pyz/{label}.html")
                from_source = self.run_source(*argv, "-o", f"src/{label}.html")
                self.assertEqual(from_pyz.returncode, 0, from_pyz.stderr)
                self.assertEqual(from_source.returncode, 0, from_source.stderr)
                self.assertEqual(
                    (self.root / "pyz" / f"{label}.html").read_text(encoding="utf-8"),
                    (self.root / "src" / f"{label}.html").read_text(encoding="utf-8"),
                )

    def test_exit_behaviour_matches_the_source_run(self) -> None:
        for argv in ([], ["missing.csv", "--id-column", "ID"], ["--old", "x"]):
            with self.subTest(argv=argv):
                from_pyz = self.run_pyz(*argv)
                from_source = self.run_source(*argv)
                self.assertEqual(from_pyz.returncode, from_source.returncode)
                self.assertNotEqual(from_pyz.returncode, 0)
                self.assertEqual(
                    from_pyz.stderr.splitlines()[:1],
                    from_source.stderr.splitlines()[:1],
                )


class AtomicWriteTests(CliCase):
    """REQ-119."""

    def leftovers(self) -> list[str]:
        return sorted(p.name for p in self.root.iterdir())

    def test_failed_replace_leaves_no_destination_and_no_temporary_file(self) -> None:
        destination = self.root / "out.html"
        with mock.patch("os.replace", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(OutputError, "cannot write"):
                atomic_write_text(str(destination), "new")
        self.assertEqual(self.leftovers(), [])

    def test_failed_replace_keeps_existing_content(self) -> None:
        destination = self.write("out.html", "previous")
        with mock.patch("os.replace", side_effect=OSError("disk full")):
            with self.assertRaises(OutputError):
                atomic_write_text(str(destination), "new")
        self.assertEqual(destination.read_text(encoding="utf-8"), "previous")
        self.assertEqual(self.leftovers(), ["out.html"])

    def test_failed_write_leaves_no_temporary_file(self) -> None:
        with mock.patch("os.fsync", side_effect=OSError("io error")):
            with self.assertRaises(OutputError):
                atomic_write_text(str(self.root / "out.html"), "new")
        self.assertEqual(self.leftovers(), [])

    def test_success_replaces_content(self) -> None:
        destination = self.write("out.html", "previous")
        atomic_write_text(str(destination), "new")
        self.assertEqual(destination.read_text(encoding="utf-8"), "new")
        self.assertEqual(self.leftovers(), ["out.html"])

    def test_cli_write_failure_exits_4_and_keeps_existing_report(self) -> None:
        source = self.write("a.csv", CSV)
        destination = self.write("out.html", "previous")
        with mock.patch("os.replace", side_effect=OSError("disk full")):
            result = self.run_cli(source, "--id-column", "ID", "-o", destination)
        self.assertEqual(result.code, 4)
        self.assertIn("cannot write", result.stderr)
        self.assertEqual(destination.read_text(encoding="utf-8"), "previous")
        self.assertEqual(self.leftovers(), ["a.csv", "out.html"])


class PathPrivacyTests(CliCase):
    """REQ-128: only input basenames reach the report."""

    def test_snapshot_and_diff_do_not_embed_absolute_paths(self) -> None:
        nested = self.root / "private" / "inputs"
        nested.mkdir(parents=True)
        old = nested / "old.csv"
        new = nested / "new.csv"
        old.write_text(CSV, encoding="utf-8")
        new.write_text("ID,Text\nR1,b\n", encoding="utf-8")
        for label, argv in (
            ("snapshot", [new]),
            ("diff", ["--old", old, "--new", new]),
        ):
            with self.subTest(label):
                result = self.generate(*argv, "--id-column", "ID", name=f"{label}.html")
                self.assertEqual(result.code, 0, result.stderr)
                text = (self.root / f"{label}.html").read_text(encoding="utf-8")
                self.assertNotIn(str(self.root), text)
                self.assertNotIn("private", text)
                meta = report_data(text)["meta"]
                self.assertEqual(meta["newFilename"], "new.csv")
                self.assertEqual(
                    meta["oldFilename"], "old.csv" if label == "diff" else None
                )


class InertContentTests(CliCase):
    """REQ-006 and REQ-064."""

    HOSTILE = "</script><script>alert(1)</script><img src=x onerror=alert(1)>\"'&"

    def test_hostile_csv_and_configuration_render_inert(self) -> None:
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(["ID", "Own<b>er"])
        writer.writerow(["R1<script>", self.HOSTILE])
        source = self.write("a.csv", buffer.getvalue())
        config = self.config(
            title=self.HOSTILE,
            comments={"reviewer_initials": "<b>x</b>"},
            columns={"labels": {"Own<b>er": "<i>Label</i>"}},
        )
        result = self.generate(source, "--id-column", "ID", "-c", config)
        self.assertEqual(result.code, 0, result.stderr)
        page = (self.root / "out.html").read_text(encoding="utf-8")
        self.assertEqual(page.count("<script"), page.count("</script>"))
        body = page.split('type="application/json">', 1)[1].split("</script>", 1)[0]
        self.assertNotIn("<", body)
        self.assertNotIn("<script>alert(1)", page)
        self.assertNotIn("<img src=x", page)
        self.assertNotIn("<i>Label</i>", page.replace(body, ""))
        data = report_data(page)
        self.assertEqual(data["meta"]["title"], self.HOSTILE)
        self.assertEqual(data["columns"][1]["label"], "<i>Label</i>")
        self.assertEqual(data["options"]["reviewerInitials"], "<b>x</b>")
        self.assertEqual(data["source"]["new"]["rows"][0]["Own<b>er"], self.HOSTILE)

    def test_title_element_is_escaped(self) -> None:
        source = self.write("a.csv", CSV)
        self.generate(source, "--id-column", "ID", "--title", self.HOSTILE)
        page = (self.root / "out.html").read_text(encoding="utf-8")
        head = page.split("<title>", 1)[1].split("</title>", 1)[0]
        self.assertEqual(head, html.escape(self.HOSTILE))

    def test_embedded_data_survives_separators_and_comment_openers(self) -> None:
        values = ["a b", "a b", "x & y", "<!-- c -->", "</script>", "-->"]
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(["ID", "Text"])
        writer.writerows((f"R{i}", value) for i, value in enumerate(values))
        source = self.write("a.csv", buffer.getvalue())
        self.assertEqual(self.generate(source, "--id-column", "ID").code, 0)
        page = (self.root / "out.html").read_text(encoding="utf-8")
        body = page.split('type="application/json">', 1)[1].split("</script>", 1)[0]
        for raw in (" ", " ", "<", ">", "&"):
            self.assertNotIn(raw, body)
        decoded = [row["Text"] for row in report_data(page)["source"]["new"]["rows"]]
        self.assertEqual(decoded, values)
