import json
from http.server import ThreadingHTTPServer
from threading import Thread
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

import pytest

from promptledger.cli import main
from promptledger.core import PromptLedger
from promptledger.dashboard import api
from promptledger.dashboard.server import create_handler


def _seed_dashboard_ledger(tmp_path):
    ledger = PromptLedger(db_path=tmp_path / "promptledger.db")
    ledger.init()
    ledger.add(
        "alpha",
        "System prompt one",
        reason="initial",
        tags=["core", "draft"],
        env="dev",
        collection="support-bot",
        role="system",
    )
    ledger.add(
        "alpha",
        "System prompt two with guardrails",
        reason="guardrails",
        tags=["core"],
        env="prod",
        collection="support-bot",
        role="system",
    )
    ledger.add(
        "beta",
        "Evaluation prompt",
        tags=["eval"],
        env="staging",
        collection="quality",
        role="eval",
    )
    ledger.set_label("alpha", 2, "prod")
    ledger.set_marker("alpha", 2, "stable")
    ledger.record_evaluation("alpha", 1, "support", {"accuracy": 0.8}, model="m")
    ledger.record_evaluation("alpha", 2, "support", {"accuracy": 0.9}, model="m")
    return ledger


def test_dashboard_prompt_endpoints_return_expected_shapes(tmp_path):
    ledger = _seed_dashboard_ledger(tmp_path)

    prompts = api.list_prompts(ledger)
    prompt = api.get_prompt(ledger, "alpha")
    versions = api.get_versions(ledger, "alpha")
    version = api.get_version(ledger, "alpha", 2)

    assert {item["prompt_id"] for item in prompts["prompts"]} == {"alpha", "beta"}
    assert prompts["facets"]["collections"] == ["quality", "support-bot"]
    assert prompt["latest"]["version"] == 2
    assert prompt["latest"]["updated_at"] == prompt["latest"]["created_at"]
    assert "guardrails" in prompt["latest"]["content_preview"]
    assert prompt["version_count"] == 2
    assert [item["version"] for item in versions["versions"]] == [2, 1]
    assert version["content"] == "System prompt two with guardrails"
    assert version["labels"] == ["prod"]
    assert version["markers"] == ["stable"]
    assert version["evaluation_status"] == "EVALUATED"
    assert version["evaluations"][0]["suite"] == "support"
    beta = api.get_version(ledger, "beta", 1)
    assert beta["evaluation_status"] == "NO EVAL DATA"
    assert beta["evaluations"] == []


def test_dashboard_search_filters_by_metadata_marker_and_label(tmp_path):
    ledger = _seed_dashboard_ledger(tmp_path)

    by_collection = api.search_prompts(ledger, collection="support-bot")
    by_marker = api.search_prompts(ledger, marker="stable")
    by_label = api.search_prompts(ledger, label="prod")
    by_text_and_role = api.search_prompts(ledger, contains="Evaluation", role="eval")

    assert by_collection["count"] == 2
    assert [item["version"] for item in by_marker["results"]] == [2]
    assert [item["version"] for item in by_label["results"]] == [2]
    assert by_text_and_role["count"] == 1
    assert by_text_and_role["results"][0]["prompt_id"] == "beta"


def test_dashboard_stats(tmp_path):
    ledger = _seed_dashboard_ledger(tmp_path)

    stats = api.stats(ledger)

    assert stats == {
        "prompt_ids": 2,
        "versions": 3,
        "collections": 2,
        "roles": 2,
        "marked_versions": 1,
    }


def test_dashboard_command_wiring(monkeypatch):
    calls = []

    def fake_launch_dashboard(host, port, open_browser):
        calls.append({"host": host, "port": port, "open_browser": open_browser})

    monkeypatch.setattr("promptledger.cli.launch_dashboard", fake_launch_dashboard)

    result = main(["dashboard", "--host", "127.0.0.1", "--port", "9999", "--no-open"])

    assert result == 0
    assert calls == [{"host": "127.0.0.1", "port": 9999, "open_browser": False}]


def _request_json(base_url: str, path: str, method: str = "GET"):
    headers = {}
    if method != "GET":
        headers["X-PromptLedger-Token"] = _request_json(base_url, "/api/session")["token"]
    request = Request(f"{base_url}{path}", method=method, headers=headers)
    with urlopen(request, timeout=5) as response:
        return json.loads(response.read().decode("utf-8"))


def test_dashboard_marker_post_and_delete_endpoint(tmp_path):
    ledger = _seed_dashboard_ledger(tmp_path)
    server = ThreadingHTTPServer(("127.0.0.1", 0), create_handler(ledger))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_port}"
    try:
        posted = _request_json(
            base_url,
            "/api/prompts/beta/versions/1/markers/milestone",
            method="POST",
        )
        assert posted["ok"] is True
        assert posted["version"]["markers"] == ["milestone"]
        assert api.get_version(ledger, "beta", 1)["markers"] == ["milestone"]

        deleted = _request_json(
            base_url,
            "/api/prompts/beta/versions/1/markers/milestone",
            method="DELETE",
        )
        assert deleted["ok"] is True
        assert deleted["version"]["markers"] == []
        assert api.get_version(ledger, "beta", 1)["markers"] == []
    finally:
        server.shutdown()
        server.server_close()


def test_dashboard_marker_endpoint_rejects_invalid_marker(tmp_path):
    ledger = _seed_dashboard_ledger(tmp_path)
    server = ThreadingHTTPServer(("127.0.0.1", 0), create_handler(ledger))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_port}"
    try:
        try:
            _request_json(base_url, "/api/prompts/beta/versions/1/markers/gold", method="POST")
        except HTTPError as exc:
            assert exc.code == 400
            payload = json.loads(exc.read().decode("utf-8"))
            assert "Unsupported marker" in payload["error"]
        else:
            raise AssertionError("Expected invalid marker request to fail.")
    finally:
        server.shutdown()
        server.server_close()


def test_dashboard_marker_update_reflected_in_filter(tmp_path):
    ledger = _seed_dashboard_ledger(tmp_path)
    server = ThreadingHTTPServer(("127.0.0.1", 0), create_handler(ledger))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_port}"
    try:
        before = _request_json(base_url, "/api/search?marker=milestone")
        assert before["count"] == 0

        _request_json(base_url, "/api/prompts/beta/versions/1/markers/milestone", method="POST")
        after = _request_json(base_url, "/api/search?marker=milestone")
        assert after["count"] == 1
        assert after["results"][0]["prompt_id"] == "beta"
        assert after["results"][0]["markers"] == ["milestone"]
    finally:
        server.shutdown()
        server.server_close()


def test_dashboard_evaluation_helpers_and_compare(tmp_path):
    ledger = _seed_dashboard_ledger(tmp_path)
    listed = api.list_evaluations(ledger, prompt_id="alpha")
    version_runs = api.list_evaluations(ledger, prompt_id="alpha", ref=2)
    compared = api.compare_evaluations(ledger, "alpha", 1, 2)
    combined = api.compare_versions(ledger, "alpha", 1, 2)
    assert listed["count"] == 2
    assert version_runs["count"] == 1
    assert compared["metrics"][0]["delta"] == pytest.approx(0.1)
    assert combined["evaluation"]["suite"] == "support"
    assert combined["diff"]["opcodes"][0]["type"] == "replaced"


@pytest.mark.parametrize(
    "left,right,types",
    [
        ("a\nb", "a\nx\nb", ["equal", "added", "equal"]),
        ("a\nx\nb", "a\nb", ["equal", "removed", "equal"]),
        ("a\nb", "a\nc", ["equal", "replaced"]),
        ("a\nb", "a\nb", ["equal"]),
        ("a\r\nb\r\n", "a\nb\n", ["equal"]),
    ],
)
def test_structured_sequence_diff(left, right, types):
    result = api.structured_diff(left, right)
    assert [opcode["type"] for opcode in result["opcodes"]] == types
    assert all(len(opcode["left"]) == len(opcode["right"]) for opcode in result["opcodes"])


def test_dashboard_evaluation_http_endpoints_and_validation(tmp_path):
    ledger = _seed_dashboard_ledger(tmp_path)
    server = ThreadingHTTPServer(("127.0.0.1", 0), create_handler(ledger))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_port}"
    try:
        listed = _request_json(base_url, "/api/evaluations?id=alpha")
        shown = _request_json(base_url, f"/api/evaluations/{listed['evaluations'][0]['id']}")
        version = _request_json(base_url, "/api/prompts/alpha/versions/2/evaluations")
        compared = _request_json(
            base_url, "/api/prompts/alpha/evaluation-compare?from=1&to=2"
        )
        diff = _request_json(base_url, "/api/prompts/alpha/compare?from=1&to=2")
        policy = quote(json.dumps({"suite": "support", "model": "m", "metrics": {
            "accuracy": {"direction": "higher", "max_regression": 0}
        }}))
        gated = _request_json(
            base_url, f"/api/prompts/alpha/evaluation-gate?from=1&to=2&policy={policy}"
        )
        assert listed["count"] == 2
        assert shown["prompt_id"] == "alpha"
        assert version["count"] == 1
        assert compared["common_metrics"] == ["accuracy"]
        assert diff["diff"]["opcodes"]
        assert gated["passed"] is True

        for path in [
            "/api/evaluations/invalid",
            "/api/evaluations?limit=0",
            "/api/prompts/alpha/evaluation-compare?from=1",
            "/api/prompts/alpha/evaluation-compare?from=1&to=missing",
            "/api/prompts/alpha/versions/99/evaluations",
        ]:
            with pytest.raises(HTTPError) as error:
                _request_json(base_url, path)
            assert error.value.code in {400, 404}
    finally:
        server.shutdown()
        server.server_close()


def test_dashboard_static_asset_allowlist(tmp_path):
    from http.client import HTTPConnection

    ledger = _seed_dashboard_ledger(tmp_path)
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), create_handler(ledger)
    )
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def request(path):
        connection = HTTPConnection(
            "127.0.0.1", server.server_port, timeout=5
        )
        try:
            connection.request("GET", path)
            response = connection.getresponse()
            return (
                response.status,
                dict(response.getheaders()),
                response.read(),
            )
        finally:
            connection.close()

    try:
        allowed = {
            "/": "text/html; charset=utf-8",
            "/index.html": "text/html; charset=utf-8",
            "/app.js": "text/javascript; charset=utf-8",
            "/p1.js": "text/javascript; charset=utf-8",
            "/workspace.js": "text/javascript; charset=utf-8",
            "/styles.css": "text/css; charset=utf-8",
            "/app.js?v=1": "text/javascript; charset=utf-8",
        }

        for path, content_type in allowed.items():
            status, headers, body = request(path)
            assert status == 200, path
            assert headers["Content-Type"] == content_type
            assert headers["X-Content-Type-Options"] == "nosniff"
            assert int(headers["Content-Length"]) == len(body)
            assert body

        rejected = [
            "/missing.js",
            "/server.py",
            "/../server.py",
            "/%2e%2e/server.py",
            "/%252e%252e/server.py",
            "/..%5cserver.py",
            "/app.js%0d%0aX-Test%3Avalue",
            "/.env",
        ]

        for path in rejected:
            status, headers, body = request(path)
            assert status == 404, path
            assert headers["Content-Type"] == (
                "application/json; charset=utf-8"
            )
            assert "X-Test" not in headers
            assert json.loads(body)["error"] == "Not found."

    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_dashboard_static_symlink_escape(tmp_path, monkeypatch):
    from promptledger.dashboard import server as dashboard_server

    static_dir = tmp_path / "static"
    static_dir.mkdir()

    outside = tmp_path / "private.txt"
    outside.write_text("private content", encoding="utf-8")

    try:
        (static_dir / "app.js").symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation unavailable")

    monkeypatch.setattr(dashboard_server, "STATIC_DIR", static_dir)

    ledger = _seed_dashboard_ledger(tmp_path)
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), create_handler(ledger)
    )
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        url = f"http://127.0.0.1:{server.server_port}/app.js"

        with pytest.raises(HTTPError) as error:
            urlopen(url, timeout=5)

        assert error.value.code == 404
        assert b"private content" not in error.value.read()

    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
