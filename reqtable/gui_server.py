"""Local web server for the GUI: a thin, token-guarded shell over reqtable.gui."""

from __future__ import annotations

import hmac
import io
import json
import os
import re
import secrets
import socket
import string
import subprocess
import threading
import time
import webbrowser
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlsplit

from . import gui_lookups
from .gui_mapping import (
    build_mapping,
    load_mapping,
    mapping_json,
    preview_mapping,
    role_named,
    save_mapping,
    suggest_columns,
)
from .gui import (
    WORKFLOWS,
    WORKFLOWS_BY_ID,
    BadRequest,
    GuiError,
    Launcher,
    Workflow,
    blocked_checks,
    build_argv,
    column_source,
    launcher,
    lookup_source,
    ScriptStep,
    posix_command,
    powershell_command,
    script,
    table_inputs,
    workflow_named,
)
from .gui_page import render_page
from .gui_wizard import JOURNEYS, NEXT, wizard_pages

TOKEN_HEADER = "X-Reqtable-Token"
RUN_TIMEOUT_SECONDS = 300
MAX_BODY_BYTES = 1_000_000
REQUEST_TIMEOUT_SECONDS = 10
# The page keeps the saved workflow in browser storage, which belongs to one address, so every launch tries the same port.
PREFERRED_PORT = 47821
LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "[::1]"})
OFFICE_LOCK_PREFIX = "~$"
SCRIPT_NAMES = {"sh": "reqtable-workflow.sh", "powershell": "reqtable-workflow.ps1"}


def drive_roots() -> list[str]:
    """The roots of the drives Windows has mounted, such as C:\\. Empty elsewhere."""
    if os.name != "nt":
        return []
    import ctypes

    mounted = ctypes.windll.kernel32.GetLogicalDrives()  # type: ignore[attr-defined]
    return [
        f"{letter}:\\"
        for bit, letter in enumerate(string.ascii_uppercase)
        if mounted >> bit & 1
    ]


class Session:
    """State shared by every request of one GUI process."""

    def __init__(self, workdir: Path, opener: Callable[[str], object]) -> None:
        self.workdir = workdir
        self.token = secrets.token_urlsafe(24)
        self.launcher: Launcher = launcher(workdir)
        self.opener = opener
        self.openable: set[Path] = set()
        self.lock = threading.Lock()

    def commands(self, argv: list[str]) -> dict[str, Any]:
        try:
            powershell = powershell_command(argv, self.launcher.shown)
        except GuiError as exc:
            powershell = f"# {exc}"
        return {
            "argv": argv,
            "sh": posix_command(argv, self.launcher.shown),
            "powershell": powershell,
        }

    def command(self, workflow: Workflow, values: dict[str, Any]) -> dict[str, Any]:
        existing = [
            str(value)
            for value in self.saved_values(workflow, values)
            if (self.workdir / value).exists()
        ]
        return {
            **self.commands(build_argv(workflow, values, self.workdir)),
            "replaces": [] if workflow.never_replaces else existing,
            "taken": existing if workflow.never_replaces else [],
        }

    @staticmethod
    def saved_values(workflow: Workflow, values: dict[str, Any]) -> list[str]:
        return [
            value
            for field in workflow.fields
            if field.kind == "save"
            and (value := str(values.get(field.name, "")).strip())
        ]

    def run(self, workflow: Workflow, values: dict[str, Any]) -> dict[str, Any]:
        argv = build_argv(workflow, values, self.workdir)
        env = {**os.environ, **self.launcher.env, "PYTHONIOENCODING": "utf-8"}
        try:
            done = subprocess.run(
                [*self.launcher.run, *argv],
                cwd=self.workdir,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                stdin=subprocess.DEVNULL,
                timeout=RUN_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired:
            return {
                **self.commands(argv),
                "exit_code": None,
                "stdout": "",
                "stderr": f"error: stopped after {RUN_TIMEOUT_SECONDS} seconds",
                "outputs": [],
                "blocked": [],
            }
        written = [
            self.workdir / value
            for value in self.saved_values(workflow, values)
            if done.returncode == 0 and (self.workdir / value).is_file()
        ]
        with self.lock:
            self.openable.update(
                path.resolve() for path in written if path.suffix.lower() == ".html"
            )
        return {
            **self.commands(argv),
            "exit_code": done.returncode,
            "stdout": done.stdout,
            "stderr": done.stderr,
            "outputs": [str(p) for p in written],
            "blocked": blocked_checks(done.stderr) if done.returncode == 1 else [],
        }

    def open_report(self, path: str) -> None:
        target = Path(path).resolve()
        with self.lock:
            allowed = target in self.openable
        if not allowed or not target.is_file():
            raise BadRequest("that file was not produced by this session")
        self.opener(target.as_uri())

    def browse(self, path: str, extensions: tuple[str, ...]) -> dict[str, Any]:
        try:
            folder = (
                (self.workdir / Path(path).expanduser()).resolve()
                if path
                else self.workdir
            )
        except RuntimeError as exc:
            raise GuiError(f"cannot open folder {path}: {exc}") from exc
        try:
            children = sorted(folder.iterdir(), key=lambda p: p.name.lower())
        except (OSError, NotADirectoryError) as exc:
            raise GuiError(
                f"cannot open folder {folder}: {exc.strerror or exc}"
            ) from exc
        entries = []
        for child in children:
            if child.name.startswith((".", OFFICE_LOCK_PREFIX)):
                continue
            try:
                is_dir = child.is_dir()
            except OSError:
                continue
            if (
                is_dir
                or "*" in extensions
                or (extensions and child.suffix.lower() in extensions)
            ):
                entries.append({"name": child.name, "path": str(child), "dir": is_dir})
        entries.sort(key=lambda e: not e["dir"])
        parent = folder.parent
        return {
            "path": str(folder),
            "parent": str(parent) if parent != folder else None,
            "entries": entries,
            "places": [
                {"name": "Working folder", "path": str(self.workdir)},
                {"name": "Home", "path": str(Path.home())},
                *({"name": root, "path": root} for root in drive_roots()),
            ],
        }

    def mapping_preview(self, body: dict[str, Any]) -> dict[str, Any]:
        mapping = build_mapping(body.get("form"))  # type: ignore[arg-type]
        return {
            "mapping": mapping,
            **preview_mapping(self.workdir / str(body.get("path", "")), mapping),
        }

    def mapping_save(self, body: dict[str, Any]) -> dict[str, Any]:
        mapping = build_mapping(body.get("form"))  # type: ignore[arg-type]
        return {
            "mapping": mapping,
            **save_mapping(
                self.workdir,
                str(body.get("path", "")),
                mapping,
                body.get("overwrite") is True,
            ),
        }

    def mapping_suggest(self, query: dict[str, str]) -> dict[str, Any]:
        found = gui_lookups.columns(self.workdir, query)
        if "error" in found:
            return {"columns": [], "id_prefix": "", "error": found["error"]}
        return suggest_columns(role_named(query.get("role", "")), found["columns"])

    def script(self, steps: object, shell: object) -> dict[str, Any]:
        if not isinstance(shell, str) or shell not in SCRIPT_NAMES:
            raise BadRequest("shell must be 'sh' or 'powershell'")
        if not isinstance(steps, list):
            raise BadRequest("steps must be a list")
        built = []
        for step in steps:
            workflow, values = parse_job(step)
            note = step.get("note", "") if isinstance(step, dict) else ""
            if not isinstance(note, str):
                raise BadRequest("note must be text")
            title = f"{workflow.title} ({note})" if note else workflow.title
            built.append(
                ScriptStep(
                    title, build_argv(workflow, values, self.workdir), workflow.records
                )
            )
        return {
            "script": script(built, shell, self.workdir, self.launcher.shown),
            "filename": SCRIPT_NAMES[shell],
        }


UNUSABLE_TEXT = re.compile("[\0\ud800-\udfff]")


def refuse_unusable_text(value: object) -> None:
    """Refuse NUL and lone surrogates in any string of a query or JSON body.

    No file system call or encoder accepts them, so every path-like field would
    otherwise need its own check. The error names the string by its workflow
    field label when it is a form value, else by its key path.
    """
    # Each entry: the item, its key path, its field label, and the labels of
    # its own keys when it is a workflow's values.
    pending: list[tuple[object, str, str, dict[str, str]]] = [(value, "", "", {})]
    while pending:
        item, where, label, labels = pending.pop()
        if isinstance(item, str):
            if UNUSABLE_TEXT.search(item):
                raise BadRequest(
                    f"{label or where or 'the request'}: text cannot contain a NUL "
                    "character or an unpaired surrogate"
                )
        elif isinstance(item, dict):
            name = item.get("workflow")
            workflow = WORKFLOWS_BY_ID.get(name) if isinstance(name, str) else None
            own = {f.name: f.label for f in workflow.fields} if workflow else {}
            for key, child in reversed(item.items()):
                here = f"{where}.{key}" if where else key
                pending.append(
                    (
                        child,
                        here,
                        label or labels.get(key, ""),
                        own if key == "values" else {},
                    )
                )
                pending.append((key, f"a key in {where or 'the request'}", "", {}))
        elif isinstance(item, list):
            for index, child in reversed(list(enumerate(item))):
                pending.append((child, f"{where}[{index}]", label, {}))


def parse_job(body: object) -> tuple[Workflow, dict[str, Any]]:
    if (
        not isinstance(body, dict)
        or not isinstance(body.get("workflow"), str)
        or not isinstance(body.get("values", {}), dict)
    ):
        raise BadRequest("expected {workflow, values}")
    workflow = workflow_named(body["workflow"])
    values = body.get("values", {})
    lists = {f.name for f in workflow.fields if f.kind == "waivers"}
    for name, value in values.items():
        if name not in lists and not isinstance(value, str):
            raise BadRequest(f"{name!r} must be text")
    return workflow, values


class RequestReader(io.RawIOBase):
    """Socket reads that raise TimeoutError once the current request's deadline passes.

    The socket timeout alone bounds each read, so a client sending a byte at a
    time could hold the connection for as long as it liked.
    """

    def __init__(self, sock: socket.socket, budget: float) -> None:
        self.sock = sock
        self.budget = budget
        self.deadline: float | None = None

    def readable(self) -> bool:
        return True

    def readinto(self, buffer: Any) -> int:
        if self.deadline is None:
            return self.sock.recv_into(buffer)
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("the request took too long")
        self.sock.settimeout(min(remaining, self.budget))
        try:
            return self.sock.recv_into(buffer)
        finally:
            self.sock.settimeout(self.budget)


class Handler(BaseHTTPRequestHandler):
    server: "GuiServer"
    timeout = REQUEST_TIMEOUT_SECONDS

    def setup(self) -> None:
        super().setup()
        self.rfile.close()
        self.reader = RequestReader(self.connection, self.timeout)
        self.rfile = io.BufferedReader(self.reader)

    def handle_one_request(self) -> None:
        """Count the deadline from the request's first byte, not from the idle wait before it."""
        self.reader.deadline = None
        try:
            started = bool(self.rfile.peek(1))
        except TimeoutError:
            started = False
        if not started:
            self.close_connection = True
            return
        self.reader.deadline = time.monotonic() + self.timeout
        super().handle_one_request()

    def log_message(self, format: str, *args: object) -> None:
        pass

    @property
    def session(self) -> Session:
        return self.server.session

    def send_json(self, status: int, payload: dict[str, Any]) -> None:
        self.send_bytes(status, json.dumps(payload).encode("utf-8"), "application/json")

    def send_bytes(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(body)

    def host_allowed(self) -> bool:
        name = re.sub(r":\d+$", "", self.headers.get("Host", "")).lower()
        return name in LOOPBACK_HOSTS or name in self.server.allowed_hosts

    def token_ok(self, supplied: str | None) -> bool:
        return supplied is not None and hmac.compare_digest(
            supplied.encode(), self.session.token.encode()
        )

    def refuse(self, status: HTTPStatus, message: str) -> None:
        self.send_json(status, {"error": message})

    def do_GET(self) -> None:
        if not self.host_allowed():
            return self.refuse(HTTPStatus.FORBIDDEN, "unexpected Host header")
        url = urlsplit(self.path)
        query = {
            key: values[0]
            for key, values in parse_qs(url.query, keep_blank_values=True).items()
        }
        if url.path == "/":
            if not self.token_ok(query.get("token")):
                return self.send_bytes(
                    HTTPStatus.FORBIDDEN,
                    b"Open the address that reqtable --gui printed, including ?token=...",
                    "text/plain",
                )
            return self.send_bytes(
                HTTPStatus.OK,
                render_page(self.session.token).encode("utf-8"),
                "text/html",
            )
        if not url.path.startswith("/api/"):
            return self.refuse(HTTPStatus.NOT_FOUND, "not found")
        if not self.token_ok(self.headers.get(TOKEN_HEADER)):
            return self.refuse(HTTPStatus.FORBIDDEN, "missing or wrong token")
        try:
            refuse_unusable_text(query)
        except BadRequest as exc:
            return self.refuse(HTTPStatus.BAD_REQUEST, str(exc))
        routes: dict[str, Callable[[], dict[str, Any]]] = {
            "/api/workflows": lambda: {
                "workflows": workflows_json(),
                "workdir": str(self.session.workdir),
                "shell": "powershell" if os.name == "nt" else "sh",
                "mapping": mapping_json(),
                "next": {
                    id: [asdict(step) for step in steps] for id, steps in NEXT.items()
                },
                "journeys": [asdict(journey) for journey in JOURNEYS],
            },
            "/api/browse": lambda: self.session.browse(
                query.get("path", ""),
                tuple(e for e in query.get("ext", "").lower().split(",") if e),
            ),
            "/api/columns": lambda: gui_lookups.columns(self.session.workdir, query),
            "/api/tables": lambda: gui_lookups.tables(self.session.workdir, query),
            "/api/config-title": lambda: gui_lookups.config_title(
                self.session.workdir, query
            ),
            "/api/gates": lambda: gui_lookups.gates(self.session.workdir, query),
            "/api/baselines": lambda: gui_lookups.baselines(
                self.session.workdir, query
            ),
            "/api/systems": lambda: gui_lookups.systems(self.session.workdir, query),
            "/api/mapping/suggest": lambda: self.session.mapping_suggest(query),
            "/api/mapping/load": lambda: load_mapping(
                self.session.workdir, query.get("path", "")
            ),
        }
        self.dispatch(routes.get(url.path))

    def do_POST(self) -> None:
        if not self.host_allowed():
            return self.refuse(HTTPStatus.FORBIDDEN, "unexpected Host header")
        path = urlsplit(self.path).path
        if not path.startswith("/api/"):
            return self.refuse(HTTPStatus.NOT_FOUND, "not found")
        if not self.token_ok(self.headers.get(TOKEN_HEADER)):
            return self.refuse(HTTPStatus.FORBIDDEN, "missing or wrong token")
        if (self.headers.get("Content-Type") or "").split(";")[
            0
        ].strip() != "application/json":
            return self.refuse(
                HTTPStatus.BAD_REQUEST, "send JSON with Content-Type: application/json"
            )
        declared = (self.headers.get("Content-Length") or "").strip()
        if not (
            declared.isascii()
            and declared.isdigit()
            and len(declared) <= len(str(MAX_BODY_BYTES))
        ):
            return self.refuse(
                HTTPStatus.BAD_REQUEST,
                "send a Content-Length header with the size of the body",
            )
        length = int(declared)
        if length > MAX_BODY_BYTES:
            return self.refuse(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "request too large")
        try:
            raw = self.rfile.read(length)
        except TimeoutError:
            return self.refuse(
                HTTPStatus.REQUEST_TIMEOUT,
                "the body did not arrive in time; check its Content-Length",
            )
        try:
            body = json.loads(raw or b"null")
        except (ValueError, UnicodeError, RecursionError):
            return self.refuse(HTTPStatus.BAD_REQUEST, "body is not valid JSON")
        try:
            refuse_unusable_text(body)
        except BadRequest as exc:
            return self.refuse(HTTPStatus.BAD_REQUEST, str(exc))
        session = self.session

        def command() -> dict[str, Any]:
            return session.command(*parse_job(body))

        def run() -> dict[str, Any]:
            return session.run(*parse_job(body))

        def open_file() -> dict[str, Any]:
            if not isinstance(body, dict) or not isinstance(body.get("path"), str):
                raise BadRequest("expected {path}")
            session.open_report(body["path"])
            return {"ok": True}

        def make_script() -> dict[str, Any]:
            if not isinstance(body, dict):
                raise BadRequest("expected {steps, shell}")
            return session.script(body.get("steps"), body.get("shell"))

        def mapping(
            action: Callable[[dict[str, Any]], dict[str, Any]],
        ) -> Callable[[], dict[str, Any]]:
            def handler() -> dict[str, Any]:
                if not isinstance(body, dict):
                    raise BadRequest("expected {path, form}")
                return action(body)

            return handler

        routes = {
            "/api/command": command,
            "/api/run": run,
            "/api/open": open_file,
            "/api/script": make_script,
            "/api/mapping/preview": mapping(session.mapping_preview),
            "/api/mapping/save": mapping(session.mapping_save),
        }
        self.dispatch(routes.get(path))

    def dispatch(self, route: Callable[[], dict[str, Any]] | None) -> None:
        if route is None:
            return self.refuse(HTTPStatus.NOT_FOUND, "not found")
        try:
            self.send_json(HTTPStatus.OK, route())
        except BadRequest as exc:
            self.refuse(HTTPStatus.BAD_REQUEST, str(exc))
        except GuiError as exc:
            self.send_json(HTTPStatus.OK, {"error": str(exc)})
        except Exception as exc:
            self.refuse(HTTPStatus.INTERNAL_SERVER_ERROR, f"unexpected error: {exc}")


class GuiServer(ThreadingHTTPServer):
    daemon_threads = True
    # On Windows this flag lets a second server take a port that is in use, so the fallback would never happen.
    allow_reuse_address = os.name != "nt"

    def __init__(
        self, session: Session, port: int, allowed_hosts: frozenset[str] = frozenset()
    ) -> None:
        super().__init__(("127.0.0.1", port), Handler)
        self.session = session
        self.allowed_hosts = allowed_hosts

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_address[1]}/?token={self.session.token}"


def workflows_json() -> list[dict[str, Any]]:
    result = []
    for workflow in WORKFLOWS:
        source = column_source(workflow)
        lookup = lookup_source(workflow)
        result.append(
            {
                **asdict(workflow),
                "column_source": source.name if source else "",
                "lookup_input": lookup.name if lookup else "",
                "table_inputs": [f.name for f in table_inputs(workflow)],
                "records": workflow.records,
                "pages": [asdict(page) for page in wizard_pages(workflow)],
            }
        )
    return result


def make_server(
    workdir: Path,
    port: int = 0,
    opener: Callable[[str], object] = webbrowser.open,
    allowed_hosts: frozenset[str] = frozenset(),
) -> GuiServer:
    return GuiServer(Session(Path(workdir).resolve(), opener), port, allowed_hosts)


def open_server(
    workdir: Path,
    opener: Callable[[str], object] = webbrowser.open,
    allowed_hosts: frozenset[str] = frozenset(),
) -> tuple[GuiServer, bool]:
    """A server on the preferred port, or on any free port when that one is taken; the flag says it fell back."""
    try:
        return make_server(workdir, PREFERRED_PORT, opener, allowed_hosts), False
    except OSError:
        return make_server(workdir, 0, opener, allowed_hosts), True


def serve(
    workdir: Path, open_browser: bool, allowed_hosts: frozenset[str] = frozenset()
) -> int:
    server, fell_back = open_server(workdir, allowed_hosts=allowed_hosts)
    print(f"reqtable GUI running at {server.url}", flush=True)
    if allowed_hosts:
        print(f"Also allowed as Host: {', '.join(sorted(allowed_hosts))}", flush=True)
    if fell_back:
        print(
            f"Port {PREFERRED_PORT} is in use, so this window starts with an empty workflow; "
            "a workflow saved in another reqtable window stays in that window.",
            flush=True,
        )
    print("Press Ctrl+C to stop", flush=True)
    if open_browser:
        threading.Thread(
            target=webbrowser.open, args=(server.url,), daemon=True
        ).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
    return 0
