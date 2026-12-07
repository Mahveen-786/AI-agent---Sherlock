# Engine Test Report

## Environment

- Python: 3.14.4
- Virtual environment: `~/sherlock-project/sherlock/.venv/bin/python`
- OS: Linux 6.18.58.1-microsoft-standard-WSL2
- Distribution: Ubuntu 26.04.1 LTS
- Machine: x86_64, 12 logical CPUs
- aiohttp: 3.14.5
- httpx: 0.29.0
- requests: 2.34.2
- requests-futures: 1.1.0
- PySocks: 1.7.1
- socksio: NOT_INSTALLED

## Exact Engine Source Hashes

- aiohttp: `b832e368197986b18e9d252174e99eebfef74bca`
- httpx: `3f4664c69ee9ef215373d631f549c11b57215e8c`
- The thread engine has no separate snapshot commit because it is the existing baseline in this worktree.

The copied engine files were not modified or replaced.

## Tests Executed

The complete relevant offline suite was run with `PYTHONPATH=$PWD` and the shared virtual environment on `PATH`:

```text
60 passed, 3 skipped, 2 failed, 975 deselected
```

The engine module separately produced:

```text
46 passed, 3 skipped, 2 failed
```

The existing offline suite passed aside from the two engine defects below. The cancellation cases are skipped because the current synchronous `run(...)` interface has no cancellation handle.

## Exact Failure Traces

### Thread timeout elapsed

Test: `tests/engines/test_engines.py::test_timeout_error[threads]`

```text
assert result.elapsed is not None
E assert None is not None
E + where None = ProbeResponse(
    key='timeout',
    status_code=None,
    text='',
    elapsed=None,
    error_context='Timeout Error',
    exception_text="HTTPConnectionPool(host='127.0.0.1', port=...):
    Read timed out. (read timeout=0.05)"
)
```

The same assertion failed on repeated runs. The first assertion,
`result.error_context == "Timeout Error"`, passed.

Classification: **genuine pre-existing thread-engine limitation**. This is
not caused by the aiohttp/httpx snapshots or their test setup. It is the
existing baseline behavior that timeout exceptions do not carry a response
object from which `_collect` can set `elapsed`.

### httpx SOCKS dependency

Test: `tests/engines/test_engines.py::test_socks_proxy_isolated[httpx]`

```text
assert result.error_context in (ERR_PROXY, ERR_CONNECT)
E assert 'Unknown Error' in ('Proxy Error', 'Error Connecting')
E + where 'Unknown Error' = ProbeResponse(
    key='socks',
    status_code=None,
    text='',
    elapsed=datetime.timedelta(0),
    error_context='Unknown Error',
    exception_text="Using SOCKS proxy, but the 'socksio' package is not
    installed. Make sure to install httpx using `pip install httpx[socks]`."
)
```

Classification: **environment/dependency limitation plus a genuine mapping
gap**. In this environment, httpx explicitly requires the optional `socks`
extra and reports that `socksio` is absent. The test expectation is valid
for the interface contract because an inaccessible proxy should map to
`ERR_PROXY` or `ERR_CONNECT`, not `ERR_UNKNOWN`. However, a real SOCKS route
cannot be tested until `httpx[socks]`/`socksio` is available and a SOCKS
server is running.

## Behaviour Comparison

| Behaviour | Thread engine | aiohttp engine | httpx engine | Severity/finding |
|---|---|---|---|---|
| HEAD handling | Returns an empty body; status preserved | Empty body for HEAD, status preserved | Empty body for HEAD, status preserved | Low; consistent |
| GET handling | Status and decoded text preserved | Status and decoded text preserved | Status and decoded text preserved | Pass |
| POST handling | Sends `json=` even when `None`; payload works when provided | Passes `json=` only when non-`None` | Passes `json=` only when non-`None` | Low; thread implementation differs in keyword behavior |
| PUT handling | Requests supports PUT | aiohttp supports PUT | httpx supports PUT | Pass |
| Redirect followed | Requests follows when `allow_redirects=True` | aiohttp follows with `allow_redirects=True` | httpx follows with `follow_redirects=True` | Pass |
| Redirect not followed | Requests returns redirect status | aiohttp returns redirect status | httpx returns redirect status | Pass |
| Missing username/404 | HTTP 404 and body returned without transport error | HTTP 404 and body returned without transport error | HTTP 404 and body returned without transport error | Pass |
| Timeout | Maps `requests.Timeout` to `ERR_TIMEOUT`, but `elapsed` remains `None` on the tested timeout | Maps `asyncio.TimeoutError` to `ERR_TIMEOUT`; elapsed is set | Maps `httpx.TimeoutException` to `ERR_TIMEOUT`; elapsed is set | Medium; thread elapsed bug |
| Connection failure | Maps `ConnectionError` to `ERR_CONNECT` | Maps `ClientConnectionError` to `ERR_CONNECT` | Maps `httpx.ConnectError` to `ERR_CONNECT` | Pass |
| Proxy failure | Maps `ProxyError` to `ERR_PROXY` | Maps aiohttp proxy exceptions to `ERR_PROXY` | Maps `httpx.ProxyError` to `ERR_PROXY` | Pass for HTTP proxy tests |
| SOCKS proxy support | PySocks is installed and requests can support a SOCKS proxy | aiohttp has no established SOCKS proxy support through this interface | httpx in this environment reports missing `socksio`, so the case becomes `ERR_UNKNOWN` | Medium; not fully testable end-to-end without a SOCKS server; httpx dependency/configuration failure |
| Response status | Preserved on success/error responses | Preserved on success/error responses | Preserved on success/error responses | Pass |
| Response body | Requests text is returned | Body read and tolerant decode with `errors="replace"` | Body read and tolerant decode with `errors="replace"` | Pass through local tests |
| Decode/encoding failure | Requests text behavior | LookupError/UnicodeError map to `ERR_ENCODING` | LookupError/UnicodeError map to `ERR_ENCODING` | Medium; no isolated replacement-codec probe was available |
| Error category consistency | Timeout/connection categories pass; timeout elapsed fails | Timeout/connection categories pass | Timeout/connection categories pass; SOCKS maps incorrectly in this environment | Medium |
| Elapsed time | Success and normal exceptions may use Requests elapsed; timeout exception leaves `elapsed=None` | Monotonic wall time converted to `timedelta` | Monotonic wall time converted to `timedelta` | Medium; thread timeout inconsistency |
| Concurrency limit | `FuturesSession(max_workers=min(max_workers, len(probes)))`; default 20 is effective | Semaphore uses `max(1, max_workers)`; no additional hard cap of 20 | Semaphore uses `max(1, max_workers)`; no additional hard cap of 20 | Medium; default is 20, but caller may request above 20 |
| Maximum concurrency test | 12 requests with limit 3 passed | 12 requests with limit 3 passed | 12 requests with limit 3 passed | Pass |
| Cancellation | No cancellation API or handle | Internal `asyncio.run`/tasks have no external cancellation handle | Internal `asyncio.run`/tasks have no external cancellation handle | "Not testable through the current interface." |
| Resource cleanup | Session is closed after collecting futures | ClientSession and AsyncClient context managers close resources | AsyncClient context manager closes resources | Low; repeated-run checks passed |
| Session lifecycle | A fresh session per `run()` call; closed explicitly | Fresh session per `run()` call; closed by context manager | Fresh client per `run()` call; closed by context manager | Pass |
| WAF handling | Engine preserves status 403 and body; WAF classification is outside the engine interface | Engine preserves status 403 and body; WAF classification is outside the engine interface | Engine preserves status 403 and body; WAF classification is outside the engine interface | "Not testable through the current interface." |
| Exception escape | `_collect` catches Requests exception categories and generic exceptions | Per-probe catches generic exceptions; outer `run_all` failure is mapped per probe | Per-probe catches generic exceptions; outer `run_all` failure is mapped per probe | Low; no escape in tested cases |

## Bugs and Severity

### Medium: Thread timeout response has no elapsed time

- Reproduction: local server delay 250 ms, thread engine timeout 50 ms.
- Observed: `error_context="Timeout Error"` but `elapsed=None`.
- The aiohttp and httpx implementations set elapsed for timeout responses.
- Root cause: `_collect` assigns `out.elapsed` only in the `else` branch after
  `future.result()` succeeds. A timeout raises before that branch, and no
  elapsed measurement is stored in `ProbeResponse`.
- This is a pre-existing thread-engine limitation, not a new async-snapshot
  regression. It remains a failing interface expectation for the thread
  baseline.
- No production files were changed.

### Medium: httpx SOCKS configuration maps to `ERR_UNKNOWN`

- Reproduction: `proxy="socks5://127.0.0.1:1"`.
- Observed: `ERR_UNKNOWN`, exception text says `httpx[socks]`/`socksio` is not installed.
- httpx 0.29.0 declares `socksio==1.*` only as an optional `socks` extra.
- The project declares `PySocks ^1.7.0`, but PySocks does not provide the
  `socksio` package required by this httpx installation.
- Neither the project dependencies nor any optional extra declares
  `httpx[socks]` or `socksio`; the project does not currently install aiohttp
  or httpx in `pyproject.toml`.
- This environment has PySocks, but it does not satisfy httpx's SOCKS extra.
- The contract expects proxy failures to map to `ERR_PROXY`.
- No dependency was installed.

## Untestable Behaviours

- Cancellation: “Not testable through the current interface.”
- WAF classification: “Not testable through the current interface.”
- End-to-end SOCKS routing: “Not testable through the current interface.” The environment also has no SOCKS server; only proxy parsing/dependency behavior was testable.
- Decode failure for a non-UTF body: no isolated codec outcome was tested, so it is not claimed working.

## Known Limitations

- Tests use loopback traffic only.
- The original mock server was not modified.
- The HTTP proxy test used an unavailable local proxy, not a conforming proxy server.
- The thread timeout elapsed bug is likely a baseline defect, not a failure of the async implementations.

