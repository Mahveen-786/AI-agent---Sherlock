# Engine agent rules

You implement exactly one file: `sherlock_project/engines/<name>_engine.py`.

## Do not touch
- `base.py`, `__init__.py`, `thread_engine.py`, `sherlock.py`, `bench/`, tests, `docs/`.
- If the contract seems wrong, stop and report it. Do not edit it.

## Contract
- Class `AiohttpEngine` (or `HttpxEngine`) with `name = "aiohttp"` (or `"httpx"`).
- `run(self, probes, *, proxy=None, max_workers=20) -> list[ProbeResponse]`, synchronous (use `asyncio.run`).
- Return one `ProbeResponse` per probe, in the same order as `probes`. Never let an exception escape.
- Concurrency limited by a semaphore of size `max_workers`.
- Respect `allow_redirects` (aiohttp: `allow_redirects=`, httpx: `follow_redirects=`).
- Pass `json=` only when `probe.json` is not None.
- Fill `elapsed` as a `timedelta`. Decode the body tolerantly (`errors="replace"`).
- Map errors: timeout -> `ERR_TIMEOUT`, connect failure -> `ERR_CONNECT`, proxy failure -> `ERR_PROXY`, decode failure -> `ERR_ENCODING`, anything else -> `ERR_UNKNOWN`.
- HEAD probes return an empty body, as in the thread engine.

## Verify before you finish
- Run everything with `PYTHONPATH=$PWD` from your worktree.
- Start `bench/mock_server.py` on your assigned port, run `python bench/smoke.py <engine> <port>`, and confirm the output matches `threads` line for line.
- Run `pytest -m "not online"` and confirm 14 passed.
- Commit only your engine file, then stop the mock server.
