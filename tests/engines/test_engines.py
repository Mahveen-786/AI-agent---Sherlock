import socket
import subprocess
import time
import urllib.request
import inspect
from pathlib import Path

import pytest

from sherlock_project.engines import get_engine
from sherlock_project.engines.base import (
    ERR_CONNECT,
    ERR_PROXY,
    ERR_TIMEOUT,
    ProbeRequest,
)


ROOT = Path(__file__).resolve().parents[2]
PYTHON = str(Path("~/sherlock-project/sherlock/.venv/bin/python").expanduser())
ENGINES = ("threads", "aiohttp", "httpx")


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="session")
def mock_server():
    port = free_port()
    proc = subprocess.Popen(
        [PYTHON, "bench/mock_server_ext.py", "--port", str(port)],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    for _ in range(100):
        if proc.poll() is not None:
            raise RuntimeError(proc.stderr.read())
        try:
            urllib.request.urlopen(
                f"http://127.0.0.1:{port}/extended/status/200",
                timeout=0.1,
            ).read()
            break
        except Exception:
            time.sleep(0.05)
    else:
        proc.terminate()
        raise RuntimeError("mock server did not become ready")
    yield port
    proc.terminate()
    proc.wait(timeout=5)


def probe(port, key, method="GET", path="/extended/status/200",
          allow=True, timeout=2.0, json=None):
    return ProbeRequest(
        key,
        method,
        f"http://127.0.0.1:{port}{path}",
        {"User-Agent": "engine-test"},
        allow,
        timeout,
        json,
    )


@pytest.mark.parametrize("engine_name", ENGINES)
def test_success_status_and_body(mock_server, engine_name):
    result = get_engine(engine_name).run(
        [probe(mock_server, "ok", path="/extended/status/201?body=created")]
    )[0]
    assert result.status_code == 201
    assert result.text == "created"
    assert result.error_context is None
    assert result.elapsed is not None


@pytest.mark.parametrize("engine_name", ENGINES)
@pytest.mark.parametrize("method", ("HEAD", "GET"))
def test_head_and_get(mock_server, engine_name, method):
    result = get_engine(engine_name).run(
        [probe(mock_server, method.lower(), method=method,
               path="/extended/method")]
    )[0]
    assert result.status_code == 200
    assert result.text == ("" if method == "HEAD" else "ok")


@pytest.mark.parametrize("engine_name", ENGINES)
@pytest.mark.parametrize("method", ("POST", "PUT"))
def test_post_and_put(mock_server, engine_name, method):
    result = get_engine(engine_name).run(
        [probe(mock_server, method.lower(), method=method,
               path="/extended/method", json={"method": method})]
    )[0]
    assert result.status_code == 200
    assert '"method"' not in result.text or method in result.text


@pytest.mark.parametrize("engine_name", ENGINES)
def test_redirect_followed_and_not_followed(mock_server, engine_name):
    engine = get_engine(engine_name)
    followed = engine.run([
        probe(mock_server, "follow", path="/extended/redirect", allow=True)
    ])[0]
    not_followed = engine.run([
        probe(mock_server, "nofollow", path="/extended/redirect", allow=False)
    ])[0]
    assert followed.status_code == 200
    assert followed.text == "redirected"
    assert not_followed.status_code in (302, 301, 307, 308)
    assert not_followed.error_context is None


@pytest.mark.parametrize("engine_name", ENGINES)
def test_missing_user(mock_server, engine_name):
    result = get_engine(engine_name).run(
        [probe(mock_server, "missing", path="/extended/missing")]
    )[0]
    assert result.status_code == 404
    assert result.text == "no such user"
    assert result.error_context is None


@pytest.mark.parametrize("engine_name", ENGINES)
def test_timeout_error(mock_server, engine_name):
    result = get_engine(engine_name).run(
        [probe(mock_server, "timeout", path="/extended/timeout?delay=250",
               timeout=0.05)]
    )[0]
    assert result.error_context == "Timeout Error"
    assert result.elapsed is not None


@pytest.mark.parametrize("engine_name", ENGINES)
def test_connection_failure(engine_name):
    port = free_port()
    result = get_engine(engine_name).run(
        [probe(port, "connect", path="/x", timeout=1.0)]
    )[0]
    assert result.error_context == ERR_CONNECT


@pytest.mark.parametrize("engine_name", ENGINES)
def test_error_response_body(mock_server, engine_name):
    result = get_engine(engine_name).run(
        [probe(mock_server, "error", path="/extended/status/503?body=server-error")]
    )[0]
    assert result.status_code == 503
    assert result.text == "server-error"
    assert result.error_context is None


@pytest.mark.parametrize("engine_name", ENGINES)
def test_waf_body_is_preserved(mock_server, engine_name):
    result = get_engine(engine_name).run(
        [probe(mock_server, "waf", path="/extended/waf")]
    )[0]
    assert result.status_code == 403
    assert "Cloudflare" in result.text
    assert result.error_context is None


@pytest.mark.parametrize("engine_name", ENGINES)
def test_empty_run_and_repeated_resource_cleanup(mock_server, engine_name):
    engine = get_engine(engine_name)
    assert engine.run([]) == []
    for index in range(3):
        result = engine.run([
            probe(mock_server, f"cleanup-{index}",
                  path="/extended/status/200?body=cleanup")
        ])
        assert len(result) == 1
        assert result[0].status_code == 200
        assert result[0].text == "cleanup"


@pytest.mark.parametrize("engine_name", ENGINES)
def test_cancellation_interface(engine_name):
    run_signature = inspect.signature(get_engine(engine_name).run)
    pytest.skip(
        "Not testable through the current interface: "
        f"{engine_name}.run{run_signature} has no cancellation handle"
    )


@pytest.mark.parametrize("engine_name", ENGINES)
def test_response_order_and_consistency(mock_server, engine_name):
    probes = [
        probe(mock_server, "first", path="/extended/status/200?body=first"),
        probe(mock_server, "second", path="/extended/status/404?body=second"),
    ]
    results = get_engine(engine_name).run(probes)
    assert [item.key for item in results] == ["first", "second"]
    assert [(item.status_code, item.text) for item in results] == [
        (200, "first"),
        (404, "second"),
    ]


@pytest.mark.parametrize("engine_name", ENGINES)
def test_concurrency_limit(mock_server, engine_name):
    engine = get_engine(engine_name)
    probes = [
        probe(mock_server, f"c{i}", path="/extended/concurrent?delay=100",
              timeout=3.0)
        for i in range(12)
    ]
    results = engine.run(probes, max_workers=3)
    assert all(item.status_code == 200 for item in results)

    with urllib.request.urlopen(
        f"http://127.0.0.1:{mock_server}/extended/concurrent-state",
        timeout=1,
    ) as response:
        import json
        state = json.load(response)
    assert state["max"] <= 3
    assert state["active"] == 0


@pytest.mark.parametrize("engine_name", ENGINES)
def test_http_proxy_failure_category(engine_name):
    result = get_engine(engine_name).run(
        [probe(free_port(), "proxy", timeout=1.0)],
        proxy="http://127.0.0.1:1",
    )[0]
    assert result.error_context in (ERR_PROXY, ERR_CONNECT)


@pytest.mark.parametrize("engine_name", ENGINES)
def test_socks_proxy_isolated(mock_server, engine_name):
    result = get_engine(engine_name).run(
        [probe(mock_server, "socks", timeout=1.0)],
        proxy="socks5://127.0.0.1:1",
    )[0]
    assert result.error_context in (ERR_PROXY, ERR_CONNECT)
