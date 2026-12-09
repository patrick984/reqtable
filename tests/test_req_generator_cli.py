from __future__ import annotations

import json
import subprocess
import sys

from reqtable import __version__
from reqtable.core import DEFAULT_CONFIG
from tests.generator_support import CliCase


class ArgumentConflictTests(CliCase):
    """REQ-009, REQ-010 and REQ-012."""

    def setUp(self) -> None:
        super().setUp()
        self.csv = self.write("a.csv", "ID,Text\nR1,a\n")
        self.report = self.write("r.html", "<html></html>")

    def assert_usage_error(self, message: str, *argv: object) -> None:
        result = self.generate(*argv)
        self.assertEqual(result.code, 2, result.stderr)
        self.assertIn(message, result.stderr)
        self.assertFalse((self.root / "out.html").exists())

    def test_positional_input_with_old_or_new(self) -> None:
        for flag in ("--old", "--new"):
            with self.subTest(flag):
                self.assert_usage_error(
                    "diff mode requires --old and --new and no positional input",
                    self.csv,
                    flag,
                    self.csv,
                    "--id-column",
                    "ID",
                )

    def test_positional_input_with_both_diff_paths(self) -> None:
        self.assert_usage_error(
            "no positional input",
            self.csv,
            "--old",
            self.csv,
            "--new",
            self.csv,
            "--id-column",
            "ID",
        )

    def test_one_diff_path_alone(self) -> None:
        for flag in ("--old", "--new"):
            with self.subTest(flag):
                self.assert_usage_error(
                    "diff mode requires --old and --new",
                    flag,
                    self.csv,
                    "--id-column",
                    "ID",
                )

    def test_extraction_with_csv_inputs(self) -> None:
        for extra in (
            [self.csv],
            ["--old", self.csv],
            ["--new", self.csv],
            ["--old", self.csv, "--new", self.csv],
        ):
            with self.subTest(extra=[str(item) for item in extra]):
                self.assert_usage_error(
                    "--extract-comments cannot be combined with CSV inputs",
                    "--extract-comments",
                    self.report,
                    *extra,
                )


class InformationOptionTests(CliCase):
    """REQ-014: help, version and default configuration."""

    def run_module(self, *argv: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "reqtable", *argv], capture_output=True, text=True
        )

    def test_version(self) -> None:
        completed = self.run_module("--version")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn(__version__, completed.stdout + completed.stderr)

    def test_help(self) -> None:
        completed = self.run_module("--help")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("--extract-comments", completed.stdout)
        self.assertIn("--print-default-config", completed.stdout)

    def test_print_default_config_is_the_default_configuration(self) -> None:
        completed = self.run_module("--print-default-config")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(json.loads(completed.stdout), DEFAULT_CONFIG)


class ExitCodeTests(CliCase):
    """REQ-117: documented exit codes, with the message on standard error."""

    def test_usage_error_exits_2(self) -> None:
        result = self.run_cli()
        self.assertEqual(result.code, 2)
        self.assertTrue(result.stderr.startswith("error: "))
        self.assertEqual(result.stdout, "")

    def test_unreadable_input_exits_3(self) -> None:
        result = self.generate(self.root / "absent.csv", "--id-column", "ID")
        self.assertEqual(result.code, 3)
        self.assertIn("cannot open", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_unwritable_output_exits_4(self) -> None:
        csv = self.write("a.csv", "ID,Text\nR1,a\n")
        blocker = self.write("blocker", "a file, not a directory")
        result = self.run_cli(
            csv, "--id-column", "ID", "-o", blocker / "sub" / "out.html"
        )
        self.assertEqual(result.code, 4)
        self.assertIn("cannot write", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_internal_failure_exits_5(self) -> None:
        from unittest import mock

        csv = self.write("a.csv", "ID,Text\nR1,a\n")
        with mock.patch("reqtable.cli.render_report", side_effect=RuntimeError("boom")):
            result = self.generate(csv, "--id-column", "ID")
        self.assertEqual(result.code, 5)
        self.assertIn("unexpected internal error: boom", result.stderr)
        self.assertFalse((self.root / "out.html").exists())


class WarningTests(CliCase):
    """REQ-120: non-fatal concerns appear on standard error and generation succeeds."""

    def test_configuration_warning_on_stderr(self) -> None:
        csv = self.write("a.csv", "ID,Text\nR1,a\n")
        config = self.config(columns={"hidden": ["Missing"]})
        result = self.generate(csv, "--id-column", "ID", "-c", config)
        self.assertEqual(result.code, 0, result.stderr)
        self.assertIn(
            "warning: configured optional column(s) not found: Missing", result.stderr
        )
        self.assertTrue((self.root / "out.html").exists())

    def test_clean_run_is_silent(self) -> None:
        csv = self.write("a.csv", "ID,Text\nR1,a\n")
        result = self.generate(csv, "--id-column", "ID")
        self.assertEqual(result.code, 0)
        self.assertEqual(result.stderr, "")
