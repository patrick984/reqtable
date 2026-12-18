from __future__ import annotations

import http.client
import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
import shutil
import socket
import unittest
import urllib.request
from unittest import mock
from pathlib import Path
from urllib.parse import quote, urlsplit

from reqtable import gui_lookups
from reqtable.gui_server import (
    PREFERRED_PORT,
    TOKEN_HEADER,
    Handler,
    make_server,
    open_server,
)
from test_xlsx_import import write_workbook
from test_xlsx_mapping import FIXTURE, lookup_workbook


RUN_VALUES = {"input": "reqs.csv", "output": "out.html", "id_column": "ID"}


class ServerTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name).resolve()
        (self.root / "reqs.csv").write_text(
            "ID,Text\nR1,Hello\nR2,World\n", encoding="utf-8"
        )
        write_workbook(self.root / "book.xlsx")
        self.opened: list[str] = []
        self.server = make_server(self.root, opener=self.opened.append)
        self.port = self.server.server_address[1]
        self.token = self.server.session.token
        thread = threading.Thread(
            target=self.server.serve_forever,
            kwargs={"poll_interval": 0.01},
            daemon=True,
        )
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def call(
        self,
        method: str,
        path: str,
        body: object = None,
        token: str | None = "default",
        host: str | None = None,
        content_type: str = "application/json",
    ) -> tuple[int, dict[str, object]]:
        headers = {
            "Host": host or f"127.0.0.1:{self.port}",
            "Content-Type": content_type,
        }
        if token is not None:
            headers[TOKEN_HEADER] = self.token if token == "default" else token
        connection = http.client.HTTPConnection("127.0.0.1", self.port)
        try:
            connection.request(
                method, path, None if body is None else json.dumps(body), headers
            )
            response = connection.getresponse()
            text = response.read().decode("utf-8")
            return response.status, (
                json.loads(text)
                if response.getheader("Content-Type", "").startswith("application/json")
                else {"text": text}
            )
        finally:
            connection.close()

    def post(
        self, path: str, body: object, **kwargs: object
    ) -> tuple[int, dict[str, object]]:
        return self.call("POST", path, body, **kwargs)  # type: ignore[arg-type]


class RunTests(ServerTestCase):
    VALUES = {"input": "reqs.csv", "output": "out.html", "id_column": "ID"}

    def test_run_writes_the_report_the_command_preview_describes(self) -> None:
        job = {"workflow": "report", "values": self.VALUES}
        status, preview = self.post("/api/command", job)
        self.assertEqual(status, 200)
        self.assertEqual(
            preview["argv"], ["reqs.csv", "--id-column", "ID", "-o", "out.html"]
        )
        self.assertIn("python3 ", str(preview["sh"]))
        self.assertTrue(str(preview["powershell"]).startswith("python "))
        status, result = self.post("/api/run", job)
        self.assertEqual((status, result["exit_code"]), (200, 0), result)
        self.assertIn(
            "reqtable-data", (self.root / "out.html").read_text(encoding="utf-8")
        )
        self.assertEqual(result["outputs"], [str(self.root / "out.html")])
        self.assertEqual(
            {k: result[k] for k in ("argv", "sh", "powershell")},
            {k: preview[k] for k in ("argv", "sh", "powershell")},
        )

    def test_a_failed_run_still_returns_the_command_it_ran(self) -> None:
        status, result = self.post(
            "/api/run",
            {"workflow": "report", "values": {**self.VALUES, "input": "missing.csv"}},
        )
        self.assertNotEqual(result["exit_code"], 0)
        self.assertEqual(
            result["argv"], ["missing.csv", "--id-column", "ID", "-o", "out.html"]
        )
        self.assertIn("missing.csv", str(result["powershell"]))

    def test_preview_warns_when_run_would_replace_an_existing_file(self) -> None:
        job = {"workflow": "report", "values": self.VALUES}
        self.assertEqual(self.post("/api/command", job)[1]["replaces"], [])
        self.post("/api/run", job)
        self.assertEqual(self.post("/api/command", job)[1]["replaces"], ["out.html"])

    def test_a_task_that_never_replaces_says_the_name_is_taken_instead(self) -> None:
        job = {"workflow": "new_document", "values": {"output": "new.csv"}}
        self.assertEqual(self.post("/api/command", job)[1]["taken"], [])
        self.post("/api/run", job)
        _, command = self.post("/api/command", job)
        self.assertEqual((command["taken"], command["replaces"]), (["new.csv"], []))
        _, result = self.post("/api/run", job)
        self.assertEqual(result["exit_code"], 4)
        self.assertIn("already exists", result["stderr"])
        report = {"workflow": "report", "values": self.VALUES}
        self.assertEqual(self.post("/api/command", report)[1]["taken"], [])

    def test_a_failed_run_returns_the_cli_error(self) -> None:
        status, result = self.post(
            "/api/run",
            {"workflow": "report", "values": {**self.VALUES, "id_column": "Nope"}},
        )
        self.assertEqual(status, 200)
        self.assertEqual(result["exit_code"], 3)
        self.assertIn("error: ", str(result["stderr"]))
        self.assertEqual(result["outputs"], [])
        self.assertFalse((self.root / "out.html").exists())

    def test_incomplete_form_is_an_error_message_not_a_run(self) -> None:
        status, result = self.post(
            "/api/command", {"workflow": "report", "values": {"input": "reqs.csv"}}
        )
        self.assertEqual(status, 200)
        self.assertIn("Save the report as", str(result["error"]))

    def test_only_reports_this_session_wrote_can_be_opened(self) -> None:
        stray = self.root / "stray.html"
        stray.write_text("<p>x</p>", encoding="utf-8")
        self.assertEqual(self.post("/api/open", {"path": str(stray)})[0], 400)
        self.post("/api/run", {"workflow": "report", "values": self.VALUES})
        status, _ = self.post("/api/open", {"path": str(self.root / "out.html")})
        self.assertEqual(status, 200)
        self.assertEqual(self.opened, [(self.root / "out.html").as_uri()])

    def test_a_value_powershell_cannot_carry_leaves_the_sh_command_intact(self) -> None:
        values = {**self.VALUES, "title": 'a"b | c'}
        status, preview = self.post(
            "/api/command", {"workflow": "report", "values": values}
        )
        self.assertEqual(status, 200)
        self.assertIn("'a\"b | c'", str(preview["sh"]))
        self.assertTrue(str(preview["powershell"]).startswith("# PowerShell cannot"))
        self.assertEqual(str(preview["powershell"]).count("\n"), 0)
        status, result = self.post(
            "/api/script",
            {
                "steps": [{"workflow": "report", "values": values}],
                "shell": "powershell",
            },
        )
        self.assertEqual(status, 200)
        self.assertIn("PowerShell cannot pass", str(result["error"]))

    def test_script_is_built_from_the_same_steps(self) -> None:
        steps = [
            {"workflow": "report", "values": self.VALUES},
            {"workflow": "list_tables", "values": {"workbook": "book.xlsx"}},
        ]
        status, result = self.post(
            "/api/script", {"steps": steps, "shell": "powershell"}
        )
        self.assertEqual(status, 200)
        self.assertEqual(result["filename"], "reqtable-workflow.ps1")
        self.assertIn(
            "python -m reqtable reqs.csv --id-column ID -o out.html",
            str(result["script"]),
        )
        self.assertIn("--list-tables book.xlsx", str(result["script"]))
        self.assertEqual(
            self.post("/api/script", {"steps": steps, "shell": "cmd"})[0], 400
        )


class LookupTests(ServerTestCase):
    def test_workflows_come_from_the_registry(self) -> None:
        status, result = self.call("GET", "/api/workflows")
        self.assertEqual(status, 200)
        ids = [w["id"] for w in result["workflows"]]  # type: ignore[index]
        self.assertEqual(
            [w["id"] for w in result["workflows"] if w["group"] == "Excel workbooks"],
            ["list_tables", "to_csv", "mapping"],
        )  # type: ignore[index]
        self.assertEqual(ids[:3], ["new_document", "report", "develop"])
        self.assertEqual(result["workdir"], str(self.root))
        sign_off = next(w for w in result["workflows"] if w["id"] == "sign_off")  # type: ignore[union-attr]
        self.assertEqual(sign_off["table_inputs"], ["input"])
        self.assertEqual(
            [page["id"] for page in sign_off["pages"]], ["files", "gate", "options"]
        )
        self.assertEqual(result["next"]["report"][0]["workflow"], "comments")  # type: ignore[index]
        self.assertEqual([j["id"] for j in result["journeys"]][:2], ["start", "share"])  # type: ignore[index]
        self.assertEqual(result["journeys"][1]["steps"][0]["workflow"], "report")  # type: ignore[index]
        self.assertEqual(
            result["next"]["new_document"][0]["preset"], [["traceability", "on"]]
        )  # type: ignore[index]

    def test_browse_lists_folders_first_and_filters_files_by_extension(self) -> None:
        (self.root / "sub").mkdir()
        (self.root / "notes.txt").write_text("x", encoding="utf-8")
        (self.root / ".hidden").mkdir()
        (self.root / "~$book.xlsx").write_text("x", encoding="utf-8")
        status, result = self.call(
            "GET", f"/api/browse?path={quote(str(self.root))}&ext=.csv,.xlsx"
        )
        self.assertEqual(status, 200)
        self.assertEqual(
            [e["name"] for e in result["entries"]], ["sub", "book.xlsx", "reqs.csv"]
        )  # type: ignore[index]
        self.assertEqual(result["parent"], str(self.root.parent))
        status, result = self.call("GET", "/api/browse")
        self.assertEqual(result["path"], str(self.root))
        self.assertEqual([e["name"] for e in result["entries"]], ["sub"])  # type: ignore[index]
        self.assertIn(
            "error",
            self.call("GET", f"/api/browse?path={quote(str(self.root / 'reqs.csv'))}")[
                1
            ],
        )

    def test_browse_offers_each_windows_drive_as_a_place(self) -> None:
        with mock.patch(
            "reqtable.gui_server.drive_roots", return_value=["C:\\", "D:\\"]
        ):
            places = self.call("GET", "/api/browse")[1]["places"]
        self.assertEqual(
            [place["path"] for place in places[2:]],  # type: ignore[index]
            ["C:\\", "D:\\"],
        )

    def test_the_page_starts_on_the_shell_of_the_computer(self) -> None:
        self.assertEqual(
            self.call("GET", "/api/workflows")[1]["shell"],
            "powershell" if os.name == "nt" else "sh",
        )

    def test_columns_of_a_csv_honour_the_delimiter_and_preview_the_rows(self) -> None:
        (self.root / "semi.csv").write_text("ID;Text\nR1;x\n", encoding="utf-8")
        found = self.call("GET", "/api/columns?path=reqs.csv")[1]
        self.assertEqual(
            found,
            {
                "columns": ["ID", "Text"],
                "row_count": 2,
                "rows": [["R1", "Hello"], ["R2", "World"]],
                "id_guess": "ID",
            },
        )
        self.assertEqual(
            self.call("GET", "/api/columns?path=semi.csv&delimiter=%3B")[1]["columns"],
            ["ID", "Text"],
        )

    def test_the_preview_shows_three_rows_and_counts_the_rest(self) -> None:
        body = "".join(f"R{i},Row {i}\n" for i in range(1, 8)) + ",\n"
        (self.root / "long.csv").write_text("Req ID,Text\n" + body, encoding="utf-8")
        found = self.call("GET", "/api/columns?path=long.csv")[1]
        self.assertEqual(
            (found["row_count"], len(found["rows"]), found["id_guess"]),
            (7, 3, "Req ID"),
        )  # type: ignore[arg-type]

    def test_a_long_csv_is_counted_only_up_to_a_cap(self) -> None:
        cap = gui_lookups.COUNT_CAP
        body = "".join(f"R{i},x\n" for i in range(cap + 50))
        (self.root / "huge.csv").write_text("ID,Text\n" + body, encoding="utf-8")
        found = self.call("GET", "/api/columns?path=huge.csv")[1]
        self.assertEqual(
            (found["row_count"], found["row_count_capped"], len(found["rows"])),
            (cap, True, 3),
        )

    def test_columns_of_a_workbook_follow_the_chosen_sheet(self) -> None:
        status, result = self.call("GET", "/api/columns?path=book.xlsx&sheet=Reqs")
        self.assertEqual(
            result["columns"],
            ["Req ID", "Req Type", "Requirement", "Owner", "Category"],
        )
        self.assertEqual(
            (result["id_guess"], result["row_count"], len(result["rows"])),
            ("Req ID", 7, 3),
        )  # type: ignore[arg-type]
        status, result = self.call("GET", "/api/columns?path=book.xlsx")
        self.assertEqual(result["columns"], [])
        self.assertIn("--table", str(result["error"]))

    def test_columns_of_a_multi_table_workbook_need_a_table_and_then_preview_it(
        self,
    ) -> None:
        shutil.copy(FIXTURE, self.root / "sample.xlsx")
        self.assertIn("error", self.call("GET", "/api/columns?path=sample.xlsx")[1])
        found = self.call("GET", "/api/columns?path=sample.xlsx&table=Requirements")[1]
        self.assertEqual(
            (found["columns"][:2], found["id_guess"], found["row_count"]),
            (["ID", "Requirement"], "ID", 4),
        )  # type: ignore[index]

    def test_tables_lists_sheets_and_tables(self) -> None:
        status, result = self.call("GET", "/api/tables?path=book.xlsx")
        self.assertEqual(result["sheets"], [{"name": "Reqs", "state": "visible"}])
        self.assertEqual(result["tables"], [])
        self.assertIn("error", self.call("GET", "/api/tables?path=reqs.csv")[1])

    def test_only_a_settings_file_with_xlsx_sources_decides_the_tables(self) -> None:
        (self.root / "gates.json").write_text(
            json.dumps({"gates": []}), encoding="utf-8"
        )
        (self.root / "mapping.json").write_text(
            json.dumps(
                {"id_column": "Req ID", "xlsx": {"sources": [{"sheet": "Reqs"}]}}
            ),
            encoding="utf-8",
        )
        for config, maps in (
            ("", False),
            ("gates.json", False),
            ("mapping.json", True),
            ("missing.json", False),
        ):
            with self.subTest(config=config):
                status, result = self.call(
                    "GET", f"/api/tables?path=book.xlsx&config={config}"
                )
                self.assertEqual((status, result["config_maps_workbook"]), (200, maps))
                self.assertEqual(
                    result["sheets"], [{"name": "Reqs", "state": "visible"}]
                )

    def test_config_title_is_the_title_a_settings_file_sets(self) -> None:
        (self.root / "titled.json").write_text('{"title": "Ours"}', encoding="utf-8")
        (self.root / "plain.json").write_text('{"id_column": "ID"}', encoding="utf-8")
        (self.root / "broken.json").write_text("{", encoding="utf-8")
        for path, title in (
            ("titled.json", "Ours"),
            ("plain.json", ""),
            ("broken.json", ""),
            ("missing.json", ""),
            ("", ""),
        ):
            with self.subTest(path=path):
                status, result = self.call("GET", f"/api/config-title?path={path}")
                self.assertEqual((status, result), (200, {"title": title}))

    def test_page_needs_the_token_in_the_address(self) -> None:
        self.assertEqual(self.call("GET", "/")[0], 403)
        status, result = self.call("GET", f"/?token={self.token}")
        self.assertEqual(status, 200)
        self.assertIn(self.token, str(result["text"]))


class MappingEndpointTests(ServerTestCase):
    def setUp(self) -> None:
        super().setUp()
        lookup_workbook(self.root / "lookup.xlsx")

    def form(self) -> dict[str, object]:
        columns = self.call(
            "GET", "/api/mapping/suggest?path=lookup.xlsx&table=TestCases&role=tests"
        )[1]["columns"]
        return {
            "sources": [
                {
                    "kind": "table",
                    "name": "TestCases",
                    "role": "tests",
                    "columns": columns,
                    "id_prefix": "",
                }
            ]
        }

    def test_workflows_serve_the_roles_the_builder_uses(self) -> None:
        found = self.call("GET", "/api/workflows")[1]["mapping"]  # type: ignore[index]
        self.assertEqual(
            [r["id"] for r in found["roles"]][:3],
            ["requirements", "glossary", "values"],
        )
        self.assertEqual(
            [f["value"] for f in found["fields"]][:3],
            ["Priority", "Verification Method", "Verification Level"],
        )
        self.assertEqual(
            [s["value"] for s in found["separators"]], [",", ";", "newline"]
        )

    def test_suggest_reads_the_headers_of_the_chosen_source(self) -> None:
        found = self.call(
            "GET", "/api/mapping/suggest?path=lookup.xlsx&table=TestCases&role=tests"
        )[1]
        self.assertEqual(
            [(c["header"], c["to"]) for c in found["columns"]],
            [
                ("Test ID", "ID"),
                ("Title", "Name"),
                ("Plan", "Test plan"),
                ("Method", "Verification Method"),
            ],
        )  # type: ignore[index]
        self.assertEqual(found["id_prefix"], "")
        sheet = self.call(
            "GET", "/api/mapping/suggest?path=lookup.xlsx&sheet=Priorities&role=values"
        )[1]
        self.assertEqual(sheet["id_prefix"], "VAL-")
        self.assertIn(
            "error",
            self.call(
                "GET", "/api/mapping/suggest?path=lookup.xlsx&table=Nope&role=tests"
            )[1],
        )
        self.assertEqual(
            self.call(
                "GET", "/api/mapping/suggest?path=lookup.xlsx&table=Plans&role=nope"
            )[0],
            400,
        )

    def test_preview_returns_the_mapping_and_what_the_import_would_give(self) -> None:
        status, found = self.post(
            "/api/mapping/preview", {"path": "lookup.xlsx", "form": self.form()}
        )
        self.assertEqual(status, 200)
        (entry,) = found["sources"]  # type: ignore[misc]
        self.assertEqual((entry["name"], entry["rows"]), ("TestCases", 3))
        self.assertEqual([row["ID"] for row in entry["sample"]], ["T-1", "T-2", "T-3"])
        self.assertEqual(found["types"], {"Test": 3})
        self.assertEqual(found["mapping"]["xlsx"]["sources"][0]["type"], "Test")  # type: ignore[index]

    def test_preview_of_a_workbook_with_heading_rows_lists_the_categories(self) -> None:
        columns = [
            {"header": "Req ID", "action": "map", "to": "ID", "separator": ""},
            {"header": "Req Type", "action": "exclude", "to": "", "separator": ""},
            {"header": "Requirement", "action": "map", "to": "Text", "separator": ""},
        ]
        headings = {
            "column": "Req Type",
            "values": ["Heading"],
            "text": "Requirement",
            "into": "Category",
        }
        form = {
            "sources": [
                {
                    "kind": "sheet",
                    "name": "Reqs",
                    "role": "requirements",
                    "columns": columns,
                    "headings": headings,
                }
            ]
        }
        status, found = self.post(
            "/api/mapping/preview", {"path": "book.xlsx", "form": form}
        )
        self.assertEqual(status, 200)
        self.assertEqual(found["mapping"]["xlsx"]["sources"][0]["headings"], headings)  # type: ignore[index]
        summary = found["sources"][0]["headings"]  # type: ignore[index]
        self.assertEqual(
            (
                summary["removed"],
                [(c["name"], c["count"]) for c in summary["categories"]],
            ),
            (2, [("Safety", 1), ("Custom", 1), ("Comms", 3)]),
        )
        form["sources"][0]["role"] = "glossary"  # type: ignore[index]
        self.assertEqual(
            self.post("/api/mapping/preview", {"path": "book.xlsx", "form": form})[0],
            400,
        )

    def test_preview_explains_a_form_or_workbook_problem_in_words(self) -> None:
        self.assertIn(
            "at least one",
            str(
                self.post(
                    "/api/mapping/preview",
                    {"path": "lookup.xlsx", "form": {"sources": []}},
                )[1]["error"]
            ),
        )
        form = self.form()
        form["sources"][0]["name"] = "Nope"  # type: ignore[index]
        self.assertIn(
            "Nope",
            str(
                self.post(
                    "/api/mapping/preview", {"path": "lookup.xlsx", "form": form}
                )[1]["error"]
            ),
        )
        self.assertEqual(
            self.post("/api/mapping/preview", {"path": "lookup.xlsx", "form": 5})[0],
            400,
        )
        self.assertEqual(self.post("/api/mapping/preview", [])[0], 400)

    def test_save_refuses_to_overwrite_until_told_to_and_the_follow_up_report_runs(
        self,
    ) -> None:
        body = {"path": "mapping.json", "form": self.form()}
        status, saved = self.post("/api/mapping/save", body)
        self.assertEqual(
            (status, saved["saved"]), (200, str(self.root / "mapping.json"))
        )
        again = self.post("/api/mapping/save", body)[1]
        self.assertEqual(again["exists"], True)
        self.assertNotIn("saved", again)
        (self.root / "mapping.json").write_text("{}", encoding="utf-8")
        self.assertEqual(
            self.post("/api/mapping/save", {**body, "overwrite": "yes"})[1].get(
                "exists"
            ),
            True,
        )
        self.assertIn(
            "saved", self.post("/api/mapping/save", {**body, "overwrite": True})[1]
        )
        job = {
            "workflow": "report",
            "values": {
                "input": "lookup.xlsx",
                "config": "mapping.json",
                "traceability": "on",
                "output": "r.html",
            },
        }
        self.assertEqual(self.post("/api/run", job)[1]["exit_code"], 0)
        self.assertIn(
            '"Type":"Test"', (self.root / "r.html").read_text(encoding="utf-8")
        )

    def test_load_returns_the_form_and_what_it_could_not_show(self) -> None:
        self.post("/api/mapping/save", {"path": "m.json", "form": self.form()})
        found = self.call("GET", "/api/mapping/load?path=m.json")[1]
        self.assertEqual(found["notes"], [])
        self.assertEqual(found["form"]["sources"][0]["role"], "tests")  # type: ignore[index]
        self.assertIn(
            "error", self.call("GET", "/api/mapping/load?path=missing.json")[1]
        )

    def test_a_step_note_becomes_part_of_the_script_comment(self) -> None:
        steps = [
            {
                "workflow": "report",
                "values": {
                    "input": "lookup.xlsx",
                    "config": "mapping.json",
                    "output": "r.html",
                },
                "note": "needs mapping.json",
            }
        ]
        script = self.post("/api/script", {"steps": steps, "shell": "sh"})[1]["script"]
        self.assertIn(
            "# Make a report from a spreadsheet (needs mapping.json)", str(script)
        )
        self.assertEqual(
            self.post(
                "/api/script", {"steps": [{**steps[0], "note": 3}], "shell": "sh"}
            )[0],
            400,
        )


TRACE_CSV = (
    "ID,Type,Name,Requirement,Part of,Priority,Verification Method,Verification Level\n"
    "SYS-A,System,Reqtable,,,,,\n"
    "SYS-B,System,Exporter,,SYS-A,,,\n"
    "REQ-1,Requirement,,Shall export CSV.,,Must,Test,\n"
)
GATE = {
    "id": "G1",
    "name": "Gate one",
    "scope": "table",
    "includes": ["Requirement", "System"],
    "captures_status": False,
    "checks": [
        {
            "id": "g1-level",
            "description": "Every requirement has a verification level",
            "filled": "Verification Level",
        }
    ],
    "signoff": [{"role": "Approver", "min": 1}],
}


def files_config(*, enforcement: str = "advisory") -> dict[str, object]:
    return {
        "id_column": "ID",
        "traceability": True,
        "gates": [GATE],
        "baselines": {"store": "files", "enforcement": enforcement},
    }


class GateTests(ServerTestCase):
    def setUp(self) -> None:
        super().setUp()
        (self.root / "trace.csv").write_text(TRACE_CSV, encoding="utf-8")
        (self.root / "files.json").write_text(
            json.dumps(files_config()), encoding="utf-8"
        )
        (self.root / "strict.json").write_text(
            json.dumps(files_config(enforcement="strict")), encoding="utf-8"
        )

    def values(self, **extra: object) -> dict[str, object]:
        return {"input": "trace.csv", "config": "files.json", **extra}

    def run_job(self, workflow: str, **values: object) -> dict[str, object]:
        status, result = self.post(
            "/api/run", {"workflow": workflow, "values": self.values(**values)}
        )
        self.assertEqual(status, 200, result)
        return result

    def test_gates_come_from_the_settings_file_with_roles_and_checks(self) -> None:
        found = self.call("GET", "/api/gates?config=files.json")[1]
        self.assertEqual(
            found["gates"],
            [
                {
                    "id": "G1",
                    "name": "Gate one",
                    "scope": "table",
                    "roles": [{"role": "Approver", "min": 1}],
                    "checks": [
                        {
                            "id": "g1-level",
                            "description": "Every requirement has a verification level",
                            "enforcement": "advisory",
                        }
                    ],
                }
            ],
        )
        strict = self.call("GET", "/api/gates?config=strict.json")[1]
        self.assertEqual(strict["gates"][0]["checks"][0]["enforcement"], "strict")  # type: ignore[index]
        default = self.call("GET", "/api/gates")[1]
        self.assertEqual([g["id"] for g in default["gates"][:2]], ["SRR", "SFR"])  # type: ignore[index]
        self.assertIn("error", self.call("GET", "/api/gates?config=missing.json")[1])

    def test_systems_come_from_the_table(self) -> None:
        found = self.call("GET", "/api/systems?path=trace.csv&config=files.json")[1]
        self.assertEqual(
            found["systems"],
            [{"id": "SYS-A", "name": "Reqtable"}, {"id": "SYS-B", "name": "Exporter"}],
        )
        self.assertEqual(self.call("GET", "/api/systems?path=")[1], {"systems": []})
        self.assertIn("error", self.call("GET", "/api/systems?path=trace.csv")[1])

    def test_baselines_are_listed_after_one_is_frozen(self) -> None:
        self.assertEqual(
            self.call("GET", "/api/baselines?path=trace.csv&config=files.json")[1][
                "baselines"
            ],
            [],
        )
        created = self.run_job("create_baseline", gate="G1")
        self.assertEqual(created["exit_code"], 0, created)
        self.assertIn("Created baseline G1", str(created["stdout"]))
        found = self.call("GET", "/api/baselines?path=trace.csv&config=files.json")[1]
        self.assertEqual(
            [(b["name"], b["gate"], b["system"]) for b in found["baselines"]],
            [("G1", "G1", "")],
        )  # type: ignore[index]
        self.assertTrue(found["baselines"][0]["created_by"])  # type: ignore[index]
        listed = self.run_job("list_baselines")
        self.assertTrue(str(listed["stdout"]).startswith("G1\tG1\t-\t"), listed)

    def test_the_git_store_explains_itself_outside_a_repository(self) -> None:
        found = self.call("GET", "/api/baselines?path=trace.csv")[1]
        self.assertEqual(found["baselines"], [])
        self.assertIn("git", str(found["error"]))

    def test_check_gate_not_ready_is_exit_1_with_the_check_lines(self) -> None:
        result = self.run_job("check_gate", gate="G1")
        self.assertEqual(result["exit_code"], 1)
        self.assertIn("g1-level", str(result["stdout"]))

    def test_freeze_sign_off_and_verify_loop(self) -> None:
        self.assertEqual(self.run_job("create_baseline", gate="G1")["exit_code"], 0)
        not_yet = self.run_job("verify_baseline", baseline="G1")
        self.assertEqual(not_yet["exit_code"], 1)
        self.assertIn("Approver", str(not_yet["stdout"]))
        signed = self.run_job(
            "sign_off",
            baseline="G1",
            role="Approver",
            decision="Approved",
            user="Casey",
            note="Board",
        )
        self.assertEqual(signed["exit_code"], 0, signed)
        self.assertIn(
            "Recorded Approved by Casey as Approver for G1", str(signed["stdout"])
        )
        done = self.run_job("verify_baseline", baseline="G1")
        self.assertEqual(done["exit_code"], 0, done)
        package = self.run_job("gate_package", baseline="G1", output="package.html")
        self.assertEqual(package["exit_code"], 0, package)
        self.assertEqual(package["outputs"], [str(self.root / "package.html")])

    def test_a_blocked_freeze_names_the_checks_to_waive_and_a_waiver_unblocks_it(
        self,
    ) -> None:
        blocked = self.run_job("create_baseline", config="strict.json", gate="G1")
        self.assertEqual((blocked["exit_code"], blocked["blocked"]), (1, ["g1-level"]))
        self.assertEqual(
            self.call("GET", "/api/baselines?path=trace.csv&config=strict.json")[1][
                "baselines"
            ],
            [],
        )
        waived = self.run_job(
            "create_baseline",
            config="strict.json",
            gate="G1",
            waivers=[{"check": "g1-level", "reason": "Levels arrive at PDR"}],
        )
        self.assertEqual(waived["exit_code"], 0, waived)
        self.assertIn("Waived g1-level", str(waived["stdout"]))

    def test_a_run_that_fails_for_another_reason_offers_no_waivers(self) -> None:
        result = self.run_job("create_baseline", gate="NOPE")
        self.assertEqual((result["exit_code"], result["blocked"]), (2, []))

    def test_import_decisions_runs_through_the_same_command(self) -> None:
        self.run_job("create_baseline", gate="G1")
        self.run_job("gate_package", baseline="G1", output="package.html")
        result = self.run_job("import_decisions", package="package.html")
        self.assertEqual(result["exit_code"], 0, result)

    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_a_baseline_in_a_git_repository(self) -> None:
        def git(*args: str) -> None:
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(self.root),
                    "-c",
                    "user.name=T",
                    "-c",
                    "user.email=t@example.com",
                    *args,
                ],
                check=True,
                capture_output=True,
            )

        git("init", "-q")
        git("add", "trace.csv", "files.json")
        git("commit", "-q", "-m", "data")
        (self.root / "git.json").write_text(
            json.dumps({**files_config(), "baselines": {"store": "git"}}),
            encoding="utf-8",
        )
        values = {"config": "git.json", "gate": "G1"}
        created = self.run_job("create_baseline", **values)
        self.assertEqual(created["exit_code"], 0, created)
        found = self.call("GET", "/api/baselines?path=trace.csv&config=git.json")[1]
        self.assertEqual([b["name"] for b in found["baselines"]], ["G1"])  # type: ignore[index]


class MalformedRequestTests(ServerTestCase):
    FORM = {
        "sources": [
            {
                "kind": "table",
                "name": "TestCases",
                "role": "tests",
                "columns": [{"header": "Test ID", "to": "ID"}],
                "id_prefix": "",
            }
        ]
    }

    def raw_post(self, content_length: bytes, body: bytes) -> int:
        request = (
            b"POST /api/command HTTP/1.1\r\nHost: 127.0.0.1:%d\r\n"
            b"Content-Type: application/json\r\n%s: %s\r\n"
            b"Connection: close\r\n\r\n"
            % (self.port, TOKEN_HEADER.encode(), self.token.encode())
        )
        request = request.replace(
            b"Connection: close",
            b"Content-Length: " + content_length + b"\r\nConnection: close",
        )
        with socket.create_connection(("127.0.0.1", self.port), timeout=5) as sock:
            sock.sendall(request + body)
            reply = b""
            while chunk := sock.recv(4096):
                reply += chunk
        return int(reply.split(b" ", 2)[1]) if reply else 0

    def assert_still_serving(self) -> None:
        self.assertEqual(self.call("GET", "/api/workflows")[0], 200)

    def test_deeply_nested_json_is_a_400(self) -> None:
        body = b"[" * 100_000
        self.assertEqual(self.raw_post(str(len(body)).encode(), body), 400)
        self.assert_still_serving()

    def test_a_non_ascii_digit_content_length_is_a_400(self) -> None:
        self.assertEqual(self.raw_post("\u00b2".encode("latin-1"), b"{}"), 400)
        self.assert_still_serving()

    def test_a_nul_in_the_browse_path_is_a_400(self) -> None:
        status, body = self.call("GET", "/api/browse?path=a%00b")
        self.assertEqual(status, 400, body)
        self.assertIn("error", body)
        self.assert_still_serving()

    def test_a_body_shorter_than_its_content_length_times_out_with_a_408(
        self,
    ) -> None:
        with mock.patch.object(Handler, "timeout", 0.2):
            self.assertEqual(self.raw_post(b"100", b"{}"), 408)
        self.assert_still_serving()

    def trickle(self, head: bytes, drip: bytes) -> tuple[bytes, float]:
        """Send head, then drip one byte every 0.1 s; the reply and the seconds it took."""
        with socket.create_connection(("127.0.0.1", self.port), timeout=5) as sock:
            started = time.monotonic()
            sock.sendall(head)

            def send_slowly() -> None:
                for byte in drip:
                    time.sleep(0.1)
                    try:
                        sock.send(bytes([byte]))
                    except OSError:
                        return

            sender = threading.Thread(target=send_slowly, daemon=True)
            sender.start()
            reply = b""
            while chunk := sock.recv(4096):
                reply += chunk
            elapsed = time.monotonic() - started
        return reply, elapsed

    def test_a_trickled_body_times_out_with_a_408_at_the_request_deadline(
        self,
    ) -> None:
        body = b"{}" + b" " * 28
        head = (
            b"POST /api/command HTTP/1.1\r\nHost: 127.0.0.1:%d\r\n"
            b"Content-Type: application/json\r\n%s: %s\r\n"
            b"Content-Length: %d\r\nConnection: close\r\n\r\n"
            % (self.port, TOKEN_HEADER.encode(), self.token.encode(), len(body))
        )
        with mock.patch.object(Handler, "timeout", 0.5):
            reply, elapsed = self.trickle(head, body)
        self.assertEqual(reply.split(b" ", 2)[1], b"408", reply)
        self.assertLess(elapsed, 2)
        self.assert_still_serving()

    def test_trickled_headers_are_dropped_at_the_request_deadline(self) -> None:
        head = b"GET /api/workflows HTTP/1.1\r\n"
        with mock.patch.object(Handler, "timeout", 0.5):
            _, elapsed = self.trickle(head, b"X-Slow: " + b"a" * 30)
        self.assertLess(elapsed, 2)
        self.assert_still_serving()

    def test_an_overlong_content_length_is_refused(self) -> None:
        for declared in (b"1" * 5000, b"0" * 4999 + b"2"):
            with self.subTest(digits=len(declared)):
                self.assertIn(self.raw_post(declared, b"{}"), (400, 413))
                self.assert_still_serving()

    def test_a_nul_in_a_query_is_a_400(self) -> None:
        for path in (
            "/api/tables?path=a%00b",
            "/api/tables?config=a%00b",
            "/api/gates?config=a%00b",
            "/api/browse?path=a%00b",
        ):
            with self.subTest(path=path):
                status, body = self.call("GET", path)
                self.assertEqual(status, 400, body)
                self.assert_still_serving()

    def test_a_nul_in_a_field_value_names_the_field_and_runs_nothing(self) -> None:
        job = {"workflow": "report", "values": {**RUN_VALUES, "title": "a\x00b"}}
        message = (
            "Report title: text cannot contain a NUL character or an unpaired surrogate"
        )
        calls = (
            ("/api/command", job),
            ("/api/script", {"steps": [job], "shell": "sh"}),
            ("/api/script", {"steps": [job], "shell": "powershell"}),
            ("/api/run", job),
        )
        for route, body in calls:
            with self.subTest(route=route):
                status, reply = self.post(route, body)
                self.assertEqual(status, 400, reply)
                self.assertEqual(reply["error"], message)
        self.assertFalse((self.root / "out.html").exists())

    def test_a_nul_in_a_waiver_reason_names_the_field_and_runs_nothing(self) -> None:
        job = {
            "workflow": "create_baseline",
            "values": {
                "input": "reqs.csv",
                "gate": "SRR",
                "waivers": [{"check": "g1-level", "reason": "x\0y"}],
            },
        }
        for route, body in (
            ("/api/command", job),
            ("/api/script", {"steps": [job], "shell": "sh"}),
            ("/api/script", {"steps": [job], "shell": "powershell"}),
            ("/api/run", job),
        ):
            with self.subTest(route=route):
                status, reply = self.post(route, body)
                self.assertEqual(status, 400, reply)
                self.assertTrue(
                    str(reply["error"]).startswith("Waive a failing check: "), reply
                )

    def test_a_bad_string_is_named_by_its_key_path(self) -> None:
        for route, body, where in (
            ("/api/open", {"path": "a\0b"}, "path"),
            (
                "/api/script",
                {"steps": [{"workflow": "report", "values": {}, "note": "a\0b"}]},
                "steps[0].note",
            ),
            ("/api/run", {"workflow": "report", "values": {"zz": "a\0b"}}, "values.zz"),
        ):
            with self.subTest(where=where):
                status, reply = self.post(route, body)
                self.assertEqual(status, 400, reply)
                self.assertTrue(str(reply["error"]).startswith(where + ": "), reply)

    def test_a_field_value_that_is_not_text_is_a_400(self) -> None:
        for name, value in (
            ("input", ["requirements.csv"]),
            ("output", True),
            ("title", 3),
            ("title", None),
            ("title", {"a": "b"}),
        ):
            for route in ("/api/command", "/api/run", "/api/script"):
                job = {"workflow": "report", "values": {"input": "r.csv", name: value}}
                body = (
                    {"steps": [job], "shell": "sh"} if route == "/api/script" else job
                )
                with self.subTest(route=route, name=name, value=value):
                    status, reply = self.post(route, body)
                    self.assertEqual(status, 400, reply)
                    self.assertEqual(reply["error"], f"{name!r} must be text")

    def test_a_nul_in_a_query_names_the_parameter(self) -> None:
        status, body = self.call("GET", "/api/browse?path=a%00b")
        self.assertEqual(status, 400, body)
        self.assertTrue(str(body["error"]).startswith("path: "), body)

    def test_a_nul_or_lone_surrogate_in_a_body_is_a_400(self) -> None:
        for text in ("a\u0000b", "a\ud800b", "a\u0000b.json"):
            for route, body in (
                ("/api/open", {"path": text}),
                ("/api/run", {"workflow": "report", "values": {"input": text}}),
                ("/api/mapping/preview", {"path": text, "form": self.FORM}),
                ("/api/mapping/save", {"path": text, "form": self.FORM}),
                ("/api/run", {"workflow": "report", "values": {"x": [{"y": text}]}}),
            ):
                with self.subTest(route=route, text=text):
                    status, reply = self.post(route, body)
                    self.assertEqual(status, 400, reply)
                    self.assert_still_serving()

    def test_ordinary_non_ascii_text_is_not_refused(self) -> None:
        for text in ("caf\u00e9 notes.csv", "\U0001f600 data.csv", "a b/c.csv"):
            with self.subTest(text=text):
                status, _ = self.post("/api/open", {"path": text})
                self.assertEqual(status, 400)
                status, body = self.call("GET", "/api/browse?path=" + quote(text))
                self.assertEqual(status, 200, body)
                self.assertIn("error", body)

    def test_an_unknown_user_in_a_browse_path_is_the_usual_error(self) -> None:
        status, body = self.call("GET", "/api/browse?path=~nosuchuser_zz/x")
        self.assertEqual(status, 200, body)
        self.assertIn("error", body)
        self.assert_still_serving()

    def test_a_non_text_shell_is_a_400(self) -> None:
        for shell in (["sh"], {"a": 1}, 3, None):
            with self.subTest(shell=shell):
                status, body = self.post("/api/script", {"steps": [], "shell": shell})
                self.assertEqual(status, 400, body)
                self.assert_still_serving()

    def test_a_non_text_workflow_is_a_400(self) -> None:
        for path, body in (
            ("/api/command", {"workflow": ["report"], "values": {}}),
            ("/api/run", {"workflow": {"a": 1}, "values": {}}),
            ("/api/script", {"steps": [{"workflow": ["report"]}], "shell": "sh"}),
        ):
            with self.subTest(path=path, body=body):
                status, answer = self.post(path, body)
                self.assertEqual(status, 400, answer)
                self.assert_still_serving()


class SecurityTests(ServerTestCase):
    def test_api_requires_the_token(self) -> None:
        self.assertEqual(self.call("GET", "/api/workflows", token=None)[0], 403)
        self.assertEqual(self.call("GET", "/api/workflows", token="wrong")[0], 403)
        self.assertEqual(
            self.post("/api/run", {"workflow": "report", "values": {}}, token=None)[0],
            403,
        )

    def test_bad_host_is_refused_even_with_the_token(self) -> None:
        for host in (
            "evil.example",
            f"evil.example:{self.port}",
            "127.0.0.1.evil.example",
            f"localhost.evil.example:{self.port}",
        ):
            with self.subTest(host=host):
                self.assertEqual(self.call("GET", "/api/workflows", host=host)[0], 403)
                self.assertEqual(
                    self.call("GET", f"/?token={self.token}", host=host)[0], 403
                )
        self.assertEqual(
            self.call("GET", "/api/workflows", host=f"localhost:{self.port}")[0], 200
        )

    def test_loopback_names_on_any_port_are_served_with_the_token(self) -> None:
        for host in (
            "localhost",
            "127.0.0.1",
            "[::1]",
            "LOCALHOST:44689",
            f"localhost:{self.port + 1}",
            "127.0.0.1:80",
            "[::1]:44689",
        ):
            with self.subTest(host=host):
                self.assertEqual(self.call("GET", "/api/workflows", host=host)[0], 200)
                self.assertEqual(
                    self.call("GET", f"/?token={self.token}", host=host)[0], 200
                )

    def test_loopback_names_on_another_port_still_need_the_token(self) -> None:
        for host in ("localhost:44689", "127.0.0.1", "[::1]:44689"):
            with self.subTest(host=host):
                self.assertEqual(
                    self.call("GET", "/api/workflows", host=host, token=None)[0], 403
                )
                self.assertEqual(
                    self.call("GET", "/api/workflows", host=host, token="wrong")[0], 403
                )
                self.assertEqual(self.call("GET", "/", host=host)[0], 403)


class AllowedHostTests(ServerTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.server.allowed_hosts = frozenset({"myspace-8765.app.github.dev"})

    def test_an_allowed_host_is_served_with_the_token_on_any_port(self) -> None:
        for host in (
            "myspace-8765.app.github.dev",
            "myspace-8765.app.github.dev:443",
            "MySpace-8765.App.GitHub.Dev:8443",
        ):
            with self.subTest(host=host):
                self.assertEqual(self.call("GET", "/api/workflows", host=host)[0], 200)
                self.assertEqual(
                    self.call("GET", f"/?token={self.token}", host=host)[0], 200
                )

    def test_an_allowed_host_is_refused_without_the_token(self) -> None:
        host = "myspace-8765.app.github.dev:443"
        self.assertEqual(
            self.call("GET", "/api/workflows", host=host, token=None)[0], 403
        )
        self.assertEqual(self.call("GET", "/", host=host)[0], 403)

    def test_other_hosts_stay_refused_when_one_is_allowed(self) -> None:
        for host in (
            "evil.example",
            "other.app.github.dev",
            "x.myspace-8765.app.github.dev",
        ):
            with self.subTest(host=host):
                self.assertEqual(self.call("GET", "/api/workflows", host=host)[0], 403)

    def test_hosts_are_refused_when_none_is_allowed(self) -> None:
        self.server.allowed_hosts = frozenset()
        self.assertEqual(
            self.call("GET", "/api/workflows", host="myspace-8765.app.github.dev")[0],
            403,
        )

    def test_only_json_bodies_are_accepted(self) -> None:
        job = {"workflow": "list_tables", "values": {"workbook": "book.xlsx"}}
        self.assertEqual(
            self.post("/api/command", job, content_type="text/plain")[0], 400
        )
        self.assertEqual(
            self.post(
                "/api/command", job, content_type="application/x-www-form-urlencoded"
            )[0],
            400,
        )

    def test_unknown_workflow_field_and_choice_are_400(self) -> None:
        self.assertEqual(
            self.post("/api/run", {"workflow": "nope", "values": {}})[0], 400
        )
        self.assertEqual(
            self.post(
                "/api/run",
                {"workflow": "report", "values": {"input": "reqs.csv", "evil": "x"}},
            )[0],
            400,
        )
        self.assertEqual(
            self.post(
                "/api/run", {"workflow": "report", "values": {"document_mode": "x"}}
            )[0],
            400,
        )
        self.assertEqual(self.post("/api/run", ["not", "an", "object"])[0], 400)
        self.assertEqual(self.post("/api/nope", {})[0], 404)

    def test_a_missing_or_malformed_content_length_is_400_and_an_oversized_one_413(
        self,
    ) -> None:
        for length, status in (
            (None, 400),
            ("abc", 400),
            ("-5", 400),
            ("1.5", 400),
            ("2000000", 413),
        ):
            connection = http.client.HTTPConnection("127.0.0.1", self.port)
            try:
                connection.putrequest("POST", "/api/command", skip_accept_encoding=True)
                for name, value in (
                    ("Host", f"127.0.0.1:{self.port}"),
                    (TOKEN_HEADER, self.token),
                    ("Content-Type", "application/json"),
                ):
                    connection.putheader(name, value)
                if length is not None:
                    connection.putheader("Content-Length", length)
                connection.endheaders()
                response = connection.getresponse()
                with self.subTest(length=length):
                    self.assertEqual(response.status, status)
                    self.assertIn("error", json.loads(response.read()))
            finally:
                connection.close()

    def test_server_listens_on_loopback_only(self) -> None:
        self.assertEqual(urlsplit(self.server.url).hostname, "127.0.0.1")
        self.assertEqual(self.server.server_address[0], "127.0.0.1")


class PortTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def test_a_taken_preferred_port_falls_back_to_a_free_one(self) -> None:
        holder = socket.socket()
        self.addCleanup(holder.close)
        holder.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            holder.bind(("127.0.0.1", PREFERRED_PORT))
            holder.listen()
        except OSError as exc:
            self.skipTest(f"cannot hold port {PREFERRED_PORT}: {exc}")
        server, fell_back = open_server(self.root, opener=lambda url: None)
        self.addCleanup(server.server_close)
        self.assertTrue(fell_back)
        self.assertNotEqual(server.server_address[1], PREFERRED_PORT)

    def test_a_free_preferred_port_is_used_so_the_page_keeps_its_address(self) -> None:
        try:
            server, fell_back = open_server(self.root, opener=lambda url: None)
        except OSError as exc:
            self.skipTest(f"cannot bind: {exc}")
        self.addCleanup(server.server_close)
        if fell_back:
            self.skipTest(f"port {PREFERRED_PORT} is held by another program")
        self.assertEqual(server.server_address, ("127.0.0.1", PREFERRED_PORT))


class GuiFlagTests(unittest.TestCase):
    def launch(self, *flags: str, cwd: str) -> subprocess.Popen[str]:
        here = Path(__file__).resolve().parent.parent
        return subprocess.Popen(
            [sys.executable, "-m", "reqtable", *flags],
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env={**os.environ, "PYTHONPATH": str(here)},
            # A runner started as a shell background job ignores SIGINT, and the child would inherit that (#159).
            preexec_fn=None
            if os.name == "nt"
            else lambda: signal.signal(signal.SIGINT, signal.SIG_DFL),
        )

    @unittest.skipIf(os.name == "nt", "needs POSIX SIGINT")
    def test_gui_serves_the_page_and_stops_cleanly_on_ctrl_c(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            process = self.launch("--gui", "--no-browser", cwd=directory)
            try:
                assert process.stdout is not None
                first = process.stdout.readline().strip()
                self.assertTrue(
                    first.startswith("reqtable GUI running at http://127.0.0.1:"), first
                )
                self.assertIn("?token=", first)
                second = process.stdout.readline().strip()
                if second.startswith(f"Port {PREFERRED_PORT} is in use"):
                    second = process.stdout.readline().strip()
                self.assertEqual(second, "Press Ctrl+C to stop")
                with urllib.request.urlopen(first.rsplit(" ", 1)[1]) as response:
                    self.assertIn("reqtable", response.read().decode("utf-8"))
                process.send_signal(signal.SIGINT)
                self.assertEqual(
                    process.wait(timeout=10),
                    0,
                    process.stderr.read() if process.stderr else "",
                )
            finally:
                process.kill()
                process.wait()
                for stream in (process.stdout, process.stderr):
                    if stream:
                        stream.close()

    def test_gui_allow_host_is_announced_and_admits_that_host(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            process = self.launch(
                "--gui",
                "--no-browser",
                "--gui-allow-host",
                "MySpace.example",
                "--gui-allow-host",
                "other.example",
                cwd=directory,
            )
            try:
                assert process.stdout is not None
                first = process.stdout.readline().strip()
                url = first.rsplit(" ", 1)[1]
                lines = [process.stdout.readline().strip() for _ in range(2)]
                self.assertIn(
                    "Also allowed as Host: myspace.example, other.example", lines
                )
                parts = urlsplit(url)
                connection = http.client.HTTPConnection(parts.hostname, parts.port)
                connection.request(
                    "GET",
                    f"/?{parts.query}",
                    headers={"Host": "myspace.example:443"},
                )
                self.assertEqual(connection.getresponse().status, 200)
                connection.close()
            finally:
                process.kill()
                process.wait()
                for stream in (process.stdout, process.stderr):
                    if stream:
                        stream.close()

    def test_gui_allow_host_needs_gui_and_a_plain_host_name(self) -> None:
        bad = (
            ("--gui-allow-host", "a.example"),
            ("--gui", "--gui-allow-host", ""),
            ("--gui", "--gui-allow-host", "https://a.example"),
            ("--gui", "--gui-allow-host", "a.example/path"),
            ("--gui", "--gui-allow-host", "*.example"),
            ("--gui", "--gui-allow-host", "a b"),
            ("--gui", "--gui-allow-host", "a.example", "--no-browser", "x.csv"),
        )
        with tempfile.TemporaryDirectory() as directory:
            for flags in bad:
                with self.subTest(flags=flags):
                    done = self.launch(*flags, cwd=directory)
                    _, error = done.communicate(timeout=20)
                    self.assertEqual(done.returncode, 2)
                    self.assertIn("error:", error)

    def test_gui_with_other_arguments_names_gui_allow_host_in_the_message(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            done = self.launch("--gui", "--title", "x", cwd=directory)
            _, error = done.communicate(timeout=20)
            self.assertEqual(done.returncode, 2)
            self.assertIn("--gui-allow-host", error)

    def test_no_browser_alone_is_a_usage_error_and_no_arguments_still_exits_2(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            for flags in (("--no-browser",), ()):
                done = self.launch(*flags, cwd=directory)
                _, error = done.communicate(timeout=20)
                self.assertEqual(done.returncode, 2, flags)
                self.assertIn("error:", error)


if __name__ == "__main__":
    unittest.main()
