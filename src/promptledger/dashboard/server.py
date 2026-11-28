"""Small local HTTP server for the PromptLedger dashboard."""

from __future__ import annotations

import json
import secrets
import time
from threading import Lock, RLock
from dataclasses import asdict
from promptledger.sdk.cli import registry_for
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from promptledger import __version__
from promptledger.core import PromptLedger
from promptledger.evaluation import parse_gate_policy
from . import api

STATIC_DIR = Path(__file__).resolve().parent / "static"
ALLOWED_MARKERS = {"stable", "milestone"}
MAX_REQUEST_BYTES = 65536
REJECT_DRAIN_SECONDS = 0.5


def create_handler(ledger: PromptLedger | None = None):
    active_ledger = ledger or PromptLedger()
    token = secrets.token_urlsafe(32)
    write_lock = RLock()
    evaluation_lock = Lock()

    class DashboardHandler(BaseHTTPRequestHandler):
        server_version = f"PromptLedgerDashboard/{__version__}"

        def log_message(self, format: str, *args) -> None:  # noqa: A002
            return

        def _reject_local(self, message):
            # Discard only a small, unambiguously framed body before closing.
            # Unread request bytes can cause a TCP reset instead of a readable
            # 403 (notably on Windows). Never parse or act on rejected data.
            self.close_connection = True
            lengths = self.headers.get_all("Content-Length", [])
            if (not self.headers.get("Transfer-Encoding") and len(lengths) == 1
                and lengths[0].isascii() and lengths[0].isdigit()
                and len(lengths[0]) <= 10):
                remaining = int(lengths[0])
                if 0 < remaining <= MAX_REQUEST_BYTES:
                    old_timeout = self.connection.gettimeout()
                    deadline = time.monotonic() + REJECT_DRAIN_SECONDS
                    try:
                        while remaining:
                            timeout = deadline - time.monotonic()
                            if timeout <= 0:
                                break
                            self.connection.settimeout(timeout)
                            chunk = self.rfile.read1(min(remaining, 8192))
                            if not chunk:
                                break
                            remaining -= len(chunk)
                    except OSError:
                        pass
                    finally:
                        self.connection.settimeout(old_timeout)
            self._send_json({"error": message}, HTTPStatus.FORBIDDEN)

        def _local_request(self, write=False):
            port = self.server.server_port
            allowed = {f"127.0.0.1:{port}", f"localhost:{port}"}
            if port == 80:
                allowed.update({"localhost", "127.0.0.1"})
            host = self.headers.get("Host", "").lower()
            origin = self.headers.get("Origin")
            if (host not in allowed or (origin is not None and origin != f"http://{host}")
                or self.headers.get("Sec-Fetch-Site") == "cross-site"):
                self._reject_local("Local same-origin access required.")
                return False
            if write and not secrets.compare_digest(self.headers.get("X-PromptLedger-Token", "").encode("utf-8"), token.encode("ascii")):
                self._reject_local("Dashboard session token required.")
                return False
            return True

        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
            super().end_headers()

        def do_GET(self) -> None:
            if not self._local_request(): return
            parsed = urlparse(self.path)
            try:
                if parsed.path.startswith("/api/"):
                    self._handle_api(parsed.path, parse_qs(parsed.query))
                else:
                    self._handle_static(parsed.path)
            except RuntimeError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            except Exception as exc:  # pragma: no cover - defensive boundary
                self._send_json({"error": f"Unexpected dashboard error: {exc}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

        def do_POST(self) -> None:
            if not self._local_request(write=True): return
            path = urlparse(self.path).path
            # Model inference may take minutes. Do not hold the shared write lock
            # while waiting; the immutable prompt snapshot and SQLite transactions
            # protect evaluation records. Limit to one dashboard evaluation per server.
            if path in {"/api/evaluations/run", "/api/evaluations/models"}:
                self._handle_workspace_write()
                return
            with write_lock:
                if path in {"/api/plugins/state", "/api/plugins/validate", "/api/plugins/healthcheck", "/api/releases/promote", "/api/releases/validate-policy", "/api/prompts/save"}:
                    self._handle_workspace_write()
                else:
                    self._handle_marker_write("POST")

        def do_DELETE(self) -> None:
            if not self._local_request(write=True): return
            with write_lock:
                self._handle_marker_write("DELETE")

        def _handle_api(self, path: str, query: dict[str, list[str]]) -> None:
            parts = [unquote(part) for part in path.strip("/").split("/")]
            if path == "/api/session":
                self._send_json({"token": token})
                return
            if path == "/api/evaluations/providers":
                self._send_json(api.model_providers(registry_for(active_ledger)))
                return
            if path == "/api/plugins":
                registry = registry_for(active_ledger)
                try:
                    plugins = registry.list()
                except ValueError as exc:
                    # Discovery remains safe even when workspace preferences cannot be read.
                    plugins = [{**item, "status": "unknown" if item["status"] != "conflict" else "conflict"}
                               for item in registry.list(include_state=False)]
                    self._send_json({"plugins": plugins, "api_version": 1, "state_error": str(exc)})
                    return
                self._send_json({"plugins": plugins, "api_version": 1})
                return
            if path == "/api/releases":
                self._send_json({"labels": active_ledger.list_labels()})
                return
            if path == "/api/prompts":
                self._send_json(api.list_prompts(active_ledger))
                return
            if path == "/api/search":
                self._send_json(
                    api.search_prompts(
                        active_ledger,
                        contains=_first(query, "contains", ""),
                        collection=_first(query, "collection"),
                        role=_first(query, "role"),
                        env=_first(query, "env"),
                        tag=_first(query, "tag"),
                        marker=_first(query, "marker"),
                        label=_first(query, "label"),
                    )
                )
                return
            if path == "/api/stats":
                self._send_json(api.stats(active_ledger))
                return
            if path == "/api/evaluations":
                limit = _positive_int(_first(query, "limit", "200"), "Limit")
                self._send_json(
                    api.list_evaluations(
                        active_ledger,
                        prompt_id=_first(query, "id"),
                        ref=_first(query, "ref"),
                        suite=_first(query, "suite"),
                        model=_first(query, "model"),
                        limit=limit,
                    )
                )
                return
            if len(parts) == 3 and parts[:2] == ["api", "evaluations"]:
                run_id = _positive_int(parts[2], "Evaluation run ID")
                self._send_json_or_404(api.get_evaluation(active_ledger, run_id))
                return
            if len(parts) >= 3 and parts[0] == "api" and parts[1] == "prompts":
                prompt_id = parts[2]
                if len(parts) == 3:
                    payload = api.get_prompt(active_ledger, prompt_id)
                    self._send_json_or_404(payload)
                    return
                if len(parts) == 4 and parts[3] == "versions":
                    self._send_json(api.get_versions(active_ledger, prompt_id))
                    return
                if len(parts) == 5 and parts[3] == "versions":
                    try:
                        version = int(parts[4])
                    except ValueError:
                        self._send_json({"error": "Version must be an integer."}, HTTPStatus.BAD_REQUEST)
                        return
                    self._send_json_or_404(api.get_version(active_ledger, prompt_id, version))
                    return
                if len(parts) == 6 and parts[3] == "versions" and parts[5] == "evaluations":
                    version = _positive_int(parts[4], "Version")
                    if active_ledger.get(prompt_id, version) is None:
                        self._send_json({"error": "Prompt version not found."}, HTTPStatus.NOT_FOUND)
                        return
                    self._send_json(api.list_evaluations(
                        active_ledger, prompt_id=prompt_id, ref=version,
                        suite=_first(query, "suite"), model=_first(query, "model"),
                        limit=_positive_int(_first(query, "limit", "200"), "Limit"),
                    ))
                    return
                if len(parts) == 4 and parts[3] == "evaluation-compare":
                    from_ref = _required_query(query, "from")
                    to_ref = _required_query(query, "to")
                    self._send_json(api.compare_evaluations(
                        active_ledger, prompt_id, from_ref, to_ref,
                        suite=_first(query, "suite"), model=_first(query, "model"),
                    ))
                    return
                if len(parts) == 4 and parts[3] == "evaluation-gate":
                    from_ref = _required_query(query, "from")
                    to_ref = _required_query(query, "to")
                    raw_policy = _required_query(query, "policy")
                    try:
                        policy = json.loads(raw_policy)
                    except json.JSONDecodeError as exc:
                        raise ValueError(f"Invalid gate policy JSON: {exc}") from exc
                    self._send_json(active_ledger.evaluate_gate(
                        prompt_id, from_ref, to_ref, policy
                    ).to_dict())
                    return
                if len(parts) == 4 and parts[3] == "compare":
                    self._send_json(api.compare_versions(
                        active_ledger, prompt_id,
                        _required_query(query, "from"),
                        _required_query(query, "to"),
                    ))
                    return
            self._send_json({"error": "Not found."}, HTTPStatus.NOT_FOUND)

        def _handle_workspace_write(self):
            try:
                if self.headers.get_content_type() != "application/json":
                    raise ValueError("JSON request required.")
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= MAX_REQUEST_BYTES:
                    raise ValueError("Invalid request size.")
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict): raise ValueError("JSON object required.")
                path = urlparse(self.path).path
                if path == "/api/prompts/save":
                    self._send_json(api.save_prompt(active_ledger, data))
                    return
                if path == "/api/evaluations/models":
                    self._send_json(api.list_model_catalog(active_ledger, registry_for(active_ledger), data))
                    return
                if path == "/api/evaluations/run":
                    if not evaluation_lock.acquire(blocking=False):
                        self._send_json({"error": "An evaluation is already running on this dashboard."}, HTTPStatus.CONFLICT)
                        return
                    try:
                        result = api.run_local_evaluation(active_ledger, registry_for(active_ledger), data)
                    finally:
                        evaluation_lock.release()
                    self._send_json(result)
                    return
                if path == "/api/releases/validate-policy":
                    parse_gate_policy(data["policy"])
                    self._send_json({"valid": True})
                    return
                if path == "/api/releases/promote":
                    result = active_ledger.promote_label(data["id"], data["label"], data["baseline"], data["candidate"], data["policy"])
                    self._send_json(result, HTTPStatus.OK if result["promoted"] else HTTPStatus.CONFLICT)
                    return
                registry = registry_for(active_ledger)
                name = data["name"]
                # Refuse operations when saved preferences are unreadable.
                if registry.state is not None:
                    registry.state.read()
                if path == "/api/plugins/state":
                    if type(data.get("enabled")) is not bool: raise ValueError("Boolean enabled required.")
                    active_ledger._ensure_initialized()
                    registry.set_enabled(name, data["enabled"])
                    result = {"name": name, "enabled": data["enabled"]}
                else:
                    if data.get("confirmed") is not True: raise ValueError("Explicit trusted-code confirmation required.")
                    if path == "/api/plugins/validate":
                        result = asdict(registry.load(name).manifest)
                    else:
                        result = registry.invoke(name, "healthcheck", active_ledger, {}, True)
                self._send_json(result)
            except (ValueError, KeyError, TypeError, RuntimeError) as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            except Exception:
                self._send_json({"error": "Operation failed; inspect the provider with the CLI."}, HTTPStatus.INTERNAL_SERVER_ERROR)

        def _handle_marker_write(self, method: str) -> None:
            parsed = urlparse(self.path)
            parts = [unquote(part) for part in parsed.path.strip("/").split("/")]
            try:
                if (
                    len(parts) == 7
                    and parts[0] == "api"
                    and parts[1] == "prompts"
                    and parts[3] == "versions"
                    and parts[5] == "markers"
                ):
                    prompt_id = parts[2]
                    try:
                        version = int(parts[4])
                    except ValueError:
                        self._send_json({"error": "Version must be an integer."}, HTTPStatus.BAD_REQUEST)
                        return
                    marker_name = parts[6]
                    if marker_name not in ALLOWED_MARKERS:
                        self._send_json({"error": "Unsupported marker name."}, HTTPStatus.BAD_REQUEST)
                        return
                    if active_ledger.get(prompt_id, version) is None:
                        self._send_json({"error": "Prompt version not found."}, HTTPStatus.NOT_FOUND)
                        return
                    if method == "POST":
                        active_ledger.set_marker(prompt_id, version, marker_name)
                    elif method == "DELETE":
                        active_ledger.remove_marker(prompt_id, version, marker_name)
                    payload = api.get_version(active_ledger, prompt_id, version)
                    self._send_json({"ok": True, "version": payload})
                    return
                self._send_json({"error": "Not found."}, HTTPStatus.NOT_FOUND)
            except RuntimeError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            except Exception as exc:  # pragma: no cover - defensive boundary
                self._send_json({"error": f"Unexpected dashboard error: {exc}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

        def _handle_static(self, path: str) -> None:
            assets = {
                "/": (STATIC_DIR / "index.html", "text/html; charset=utf-8"),
                "/index.html": (STATIC_DIR / "index.html", "text/html; charset=utf-8"),
                "/app.js": (STATIC_DIR / "app.js", "text/javascript; charset=utf-8"),
                "/p1.js": (STATIC_DIR / "p1.js", "text/javascript; charset=utf-8"),
                "/workspace.js": (STATIC_DIR / "workspace.js", "text/javascript; charset=utf-8"),
                "/styles.css": (STATIC_DIR / "styles.css", "text/css; charset=utf-8"),
            }

            asset = assets.get(path)
            if asset is None:
                self._send_json({"error": "Not found."}, HTTPStatus.NOT_FOUND)
                return

            candidate, content_type = asset
            candidate = candidate.resolve()
            if not candidate.is_relative_to(STATIC_DIR.resolve()) or not candidate.is_file():
                self._send_json({"error": "Not found."}, HTTPStatus.NOT_FOUND)
                return

            body = candidate.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send_json_or_404(self, payload) -> None:
            if payload is None:
                self._send_json({"error": "Not found."}, HTTPStatus.NOT_FOUND)
                return
            self._send_json(payload)

        def _send_json(self, payload, status: HTTPStatus = HTTPStatus.OK) -> None:
            body = json.dumps(payload, sort_keys=True).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return DashboardHandler


def _first(query: dict[str, list[str]], name: str, default: str | None = None) -> str | None:
    values = query.get(name)
    if not values:
        return default
    value = values[0].strip()
    return value if value else default


def _required_query(query: dict[str, list[str]], name: str) -> str:
    value = _first(query, name)
    if value is None:
        raise ValueError(f"Query parameter '{name}' is required.")
    return value


def _positive_int(value: str | None, name: str) -> int:
    try:
        parsed = int(value or "")
    except ValueError as exc:
        raise ValueError(f"{name} must be a positive integer.") from exc
    if parsed < 1:
        raise ValueError(f"{name} must be a positive integer.")
    return parsed


def launch_dashboard(
    host: str = "127.0.0.1",
    port: int = 8765,
    open_browser: bool = True,
    ledger: PromptLedger | None = None,
) -> None:
    if host not in {"127.0.0.1", "localhost"}:
        raise ValueError("Dashboard supports loopback hosts only.")
    url = f"http://{host}:{port}/"
    server = ThreadingHTTPServer((host, port), create_handler(ledger))
    print(f"PromptLedger dashboard: {url}")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nPromptLedger dashboard stopped.")
    finally:
        server.server_close()
