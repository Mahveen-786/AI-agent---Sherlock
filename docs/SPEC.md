# Sherlock execution spec

This note records how the current tree searches for a username, how results are represented, which tests touch the network, and what a replacement engine must keep stable. It was written by reading the tree only. Nothing here was checked by running Sherlock against live sites.

Counts of manifest fields come from `sherlock_project/resources/data.json` as it exists in this tree (481 site objects after dropping the `$schema` key). They are data, not behavior of a function.

## 1. Who sends HTTP, and how many run at once

### Probe traffic

All username probes are sent from `sherlock` in `sherlock_project/sherlock.py`.

`sherlock` builds one `requests.session()` (`underlying_session`) and wraps it:

```python
session = SherlockFuturesSession(max_workers=max_workers, session=underlying_session)
```

`SherlockFuturesSession` subclasses `FuturesSession` from `requests_futures.sessions` (import at the top of `sherlock_project/sherlock.py`). Its `request` method records `monotonic()` and installs a response hook that sets `resp.elapsed` to the elapsed seconds (a float). It then calls `FuturesSession.request`.

Worker count, in `sherlock`: if `len(site_data) >= 20` then `max_workers` is 20, otherwise it is `len(site_data)`. The comment in that function calls this a limit on workers. The repository never names `ThreadPoolExecutor` and does not vendor `requests-futures`. **Unconfirmed:** that `FuturesSession` implements `max_workers` with a `concurrent.futures` thread pool. The only in-repo evidence is the `max_workers` argument, the class comment "multi-threaded session", and the comment on the call that starts each request: "This future starts running the request in a new thread". `requests-futures` is not installed in the environment used to read this tree, so its source was not inspected.

Dispatch is two loops inside `sherlock`, both over `site_data.items()`:

1. Submit. For each site that passes `regexCheck`, the loop picks `session.get`, `session.head`, `session.post`, or `session.put` and calls it. The return value is stored on the site dict as `net_info["request_future"]`. That write mutates the caller's site record (`main` passes `site.information` from `SitesInformation`).
2. Collect. The second loop calls `get_response`, which calls `request_future.result()` with no timeout argument. Waiting is in manifest order. A site that already has `results_site["status"]` (the illegal-username path) is skipped and never waits on a future.

`get_response` (`sherlock_project/sherlock.py`) maps exceptions from `.result()`:

| Exception | `error_context` |
| --- | --- |
| `requests.exceptions.HTTPError` | `"HTTP Error"` |
| `requests.exceptions.ProxyError` | `"Proxy Error"` |
| `requests.exceptions.ConnectionError` | `"Error Connecting"` |
| `requests.exceptions.Timeout` | `"Timeout Error"` |
| `requests.exceptions.RequestException` | `"Unknown Error"` |
| `UnicodeError` (covers encode and decode) | `"Encoding Error"` |

`error_type` and `social_network` are parameters of `get_response` and are not read. `exception_text` is returned and `sherlock` ignores it. `tests/test_unicode.py` (`test_get_response_handles_unicode_decode_error`, `test_get_response_handles_unicode_encode_error`) drives this with a `concurrent.futures.Future` that has `set_exception`.

Per-request arguments set in `sherlock` before the future is created:

- URL: `urlProbe` if present, otherwise `url`. `{}` is replaced by `interpolate_string`. For the profile `url` only, spaces in the username are turned into `%20` before interpolation. `urlProbe` and `request_payload` are interpolated with the username unchanged.
- Headers: a fixed Firefox 129 `User-Agent`, then `net_info["headers"]` if that key exists.
- `timeout`: the `timeout` argument (CLI default 60, checked by `timeout_check`).
- `allow_redirects`: `False` only when `net_info["errorType"] == "response_url"` (string equality). A list value would not take this branch. The current manifest has no list `errorType` (see section 3).
- `json`: `request_payload` after interpolation, including when that value is still `None` because the key was absent. **Unconfirmed:** what `requests` does with `json=None`. The call always passes the keyword.
- Proxy: if `proxy` is not `None`, `proxies={"http": proxy, "https": proxy}`.

Method selection in `sherlock`, in order:

1. If `request_method` is `GET`, `HEAD`, `POST`, or `PUT`, that method is used.
2. Any other non-null `request_method` raises `RuntimeError`.
3. If `request_method` is absent and `errorType == "status_code"`, the method is `HEAD`.
4. Otherwise the method is `GET`.

The same string-equality test means a list `errorType` that merely contains `"status_code"` would default to `GET`. Schema allows a list (`sherlock_project/resources/data.schema.json`, property `errorType`). The manifest currently uses only strings.

Current manifest method mix, applying the rules above:

| Effective method | Sites |
| --- | --- |
| `HEAD` because `errorType` is `status_code` and `request_method` is absent | 303 |
| `GET` because `errorType` is `message` or `response_url` and `request_method` is absent | 151 |
| explicit `GET` | 24 (23 of those are `status_code` sites that force a body) |
| explicit `POST` | 3 (AniList, Duolingo, Holopin), each with a dict `request_payload` |
| explicit `HEAD` or `PUT` | 0 |

`urlProbe` is set on 52 sites. `headers` is set on 7. `regexCheck` is set on 95.

`sherlock` never calls `close` on the session and never uses it as a context manager.

### Other HTTP, not part of the probe pool

These calls are ordinary blocking `requests.get` or `urllib`, one at a time. They do not use `SherlockFuturesSession`.

| Call | File and function |
| --- | --- |
| `GET https://api.github.com/repos/sherlock-project/sherlock/releases/latest` (timeout 10). Any exception is printed. | `main` in `sherlock_project/sherlock.py`. URL constant `forge_api_latest_release` in `get_version`'s module, `sherlock_project/__init__.py`. |
| `GET` the pull-request API when `--json` is numeric, then the manifest is loaded from the PR head SHA. | `main` in `sherlock_project/sherlock.py`. |
| `GET` the manifest when `data_file_path` starts with `http` (timeout 30). Default path is `MANIFEST_URL` (`https://data.sherlockproject.xyz`) inside `SitesInformation.__init__`. | `SitesInformation.__init__` in `sherlock_project/sites.py`. |
| `GET` `EXCLUSIONS_URL` (timeout 10) when `honor_exclusions` is true. Failure prints a warning and continues. | `SitesInformation.__init__` in `sherlock_project/sites.py`. |
| `urllib.request.urlopen` of the schema on `master`. | pytest fixture `remote_schema` in `tests/conftest.py`. |

`stem` is declared in `pyproject.toml` (`[tool.poetry.dependencies]`) and is not imported by any `.py` file in this tree. **Unconfirmed:** why it is a dependency. No Tor circuit code is in the tree.

`sherlock_project/__main__.py` only checks `sys.version_info` and calls `sherlock.main`. It sends no HTTP itself.

## 2. Classes and enums that hold results

Defined in `sherlock_project/result.py`.

`QueryStatus` (`Enum`):

| Member | Value | Meaning in the docstring |
| --- | --- | --- |
| `CLAIMED` | `"Claimed"` | username detected |
| `AVAILABLE` | `"Available"` | username not detected |
| `UNKNOWN` | `"Unknown"` | error while trying |
| `ILLEGAL` | `"Illegal"` | username not allowable for this site |
| `WAF` | `"WAF"` | blocked by a WAF |

`QueryStatus.__str__` returns `self.value`.

`QueryResult` is a plain object. `QueryResult.__init__` stores `username`, `site_name`, `site_url_user`, `status`, `query_time` (default `None`), and `context` (default `None`). `QueryResult.__str__` returns `str(status)` and, when `context` is not `None`, appends ` ({context})`.

There is no other result enum in the package. Notification wrappers are separate: `QueryNotify` and `QueryNotifyPrint` in `sherlock_project/notify.py`. They hold the latest `QueryResult` on `self.result`. They are not the stored status.

`sherlock` also returns a dict the docstring types as `dict[str, dict[str, str | QueryResult]]`. Each site key maps to:

| Key | Set on the illegal-username path | Set after a probe |
| --- | --- | --- |
| `url_main` | `net_info.get("urlMain")` | same, from the first loop |
| `url_user` | `""` | probed URL (or profile URL) |
| `status` | `QueryResult` with `QueryStatus.ILLEGAL`, no `query_time`, no `context` | `QueryResult` with the decided status, `query_time`, and `context` |
| `http_status` | `""` | `r.status_code`, or `"?"` if reading it raises |
| `response_text` | `""` | `r.text.encode(r.encoding or "UTF-8")`, or `""` if that raises |

`query_time` is `r.elapsed` when that attribute exists. `SherlockFuturesSession.request` overwrites `elapsed` with a float from `monotonic()`, so callers that multiply it by 1000 are treating it as seconds. **Unconfirmed:** `requests` normally uses a `timedelta` for `elapsed` when this hook does not run. A response that skipped the hook would still be passed through.

Site metadata lives on `SiteInformation` (`sherlock_project/sites.py`): `name`, `url_home`, `url_username_format`, `username_claimed`, `username_unclaimed`, `information` (the raw manifest dict), `is_nsfw`. `username_unclaimed` is `secrets.token_urlsafe(32)` assigned in the body of `SiteInformation.__init__`. The constructor parameter of the same name is overwritten and is not what gets stored. `SitesInformation` holds `self.sites`, iterates `SiteInformation` objects, and can drop NSFW entries in `remove_nsfw_sites`.

## 3. How a username is judged

Preparation that is not detection, all in `sherlock_project/sherlock.py`:

- `check_for_parameter`: true when `"{?}"` is in the username.
- `multiple_usernames`: replaces `{?}` with each of `_`, `-`, `.` (`checksymbols`).
- `main` expands those before calling `sherlock` once per concrete username. Usernames are sequential. The site dict is reused, so `request_future` from the previous username is overwritten on the next pass.

Detection itself is only in `sherlock`, after `get_response` returns. `regexCheck` is applied earlier in the same function and does not send HTTP.

### Illegal pattern

If `regexCheck` is present and `re.search(regex_check, username)` is `None`, status is `QueryStatus.ILLEGAL`, `query_notify.update` runs immediately, and no future is stored. This is a search, not a full match. `tests/test_probes.py` `test_username_illegal_regex` uses `re.compile(...).match` on BitBucket before calling `sherlock`. Those two checks agree when the manifest pattern is anchored. **Unconfirmed:** that every `regexCheck` in the manifest is anchored; this spec did not audit all 95 patterns.

### WAF body fingerprints

If `get_response` did not set an error and `r.text` contains any string in the local list `WAFHitMsgs` inside `sherlock`, status is `QueryStatus.WAF`. The list has four substrings, commented as Cloudflare (two), Cloudfront AWS WAF, and PerimeterX. This runs before `errorType` logic. A `HEAD` response with an empty body will not match these substrings, because the test reads `r.text`.

### `errorType`

`sherlock` reads `net_info["errorType"]`. A string is wrapped into a one-element list. If any entry is outside `message`, `status_code`, and `response_url`, status stays `QueryStatus.UNKNOWN` and `context` becomes `Unknown error type '...'`.

When several known types are present, they run in this order, and a later type is skipped once status is already `AVAILABLE`:

1. `message`
2. `status_code`
3. `response_url`

The manifest has 127 `message`, 327 `status_code`, 27 `response_url`, and zero arrays. The array path is live code with no current site using it.

**Message** (`errorMsg`, string or list). Default `error_flag` true means the marker was not found. Each marker is tested with `marker in r.text`. If any marker is present, status is `AVAILABLE`. If none are present, status is `CLAIMED`. Absence of the failure text is treated as a hit. If `errorMsg` is missing, `errors` is `None` and the non-string branch iterates it, which raises `TypeError`. The schema requires `errorMsg` when `errorType` is `message`, so a valid manifest should not hit that path.

**Status code** (`errorCode`, int or list of ints). Status starts as `CLAIMED`. It becomes `AVAILABLE` when `r.status_code` is in `errorCode`, or when `r.status_code >= 300` or `r.status_code < 200`. A 2xx code that is not listed stays `CLAIMED`. `errorCode` may be omitted; only the 2xx / non-2xx rule applies then.

**Redirect / `response_url`.** The name in the manifest is the `errorType` value `"response_url"`. The probe sets `allow_redirects` false only for an exact string match on that value (section 1). The decision does not read the `errorUrl` field and does not compare `response.url` to anything. Comment in `sherlock`: redirects were disabled, so the code only checks that the status is in `200 <= status < 300` (`CLAIMED`) or not (`AVAILABLE`). `errorUrl` is still required by `data.schema.json` when `errorType` is `response_url`, and 27 sites carry it. One further site, Pinterest, has `errorUrl` with `errorType` `status_code`. Nothing in `sherlock_project/*.py` reads `errorUrl`. The schema also allows a property named `response_url`; no Python code reads that property either.

### Transport failure and unknown

If `get_response` returned an `error_context`, `sherlock` sets `QueryResult.context` to that string and leaves `query_status` at the initial `QueryStatus.UNKNOWN`. The WAF scan and `errorType` branches are skipped. `QueryNotifyPrint.update` prints that context only when `print_all` is true.

## 4. Tests

Pytest is configured in `pytest.ini`: `--strict-markers` and `-m "not validate_targets"`. Markers:

| Marker | Meaning in `pytest.ini` |
| --- | --- |
| `online` | tests that require internet |
| `validate_targets` | sweep of the manifest, many requests |
| `validate_targets_fp` | false-positive subset |
| `validate_targets_fn` | false-negative subset |

`tox.ini` `[testenv]` runs `pytest -v` with coverage (so the `pytest.ini` addopts still drop `validate_targets`, and `online` tests still run). `[testenv:offline]` runs `pytest -v -m "not online"`. `.github/workflows/regression.yml` job `tox-matrix` runs `tox`, which is the default env, not `offline`.

`SitesInformation.__init__` with the default `honor_exclusions=True` performs `GET EXCLUSIONS_URL`. Fixtures `sites_info` and `sites_obj` in `tests/conftest.py` construct `SitesInformation` on the local `data.json` and leave that default in place. Any test that uses those fixtures contacts that URL even when it never probes a social site. `pytest_generate_tests` builds `chunked_sites` with `honor_exclusions=False`, so that path does not fetch exclusions. It still loads the local JSON.

### Offline, or offline except the exclusions fetch

| Test | File | Network |
| --- | --- | --- |
| `test_get_response_handles_unicode_decode_error`, `test_get_response_handles_unicode_encode_error` | `tests/test_unicode.py` | none; in-memory `Future` |
| `test_validate_manifest_against_local_schema` | `tests/test_manifest.py` | local JSON and local schema only |
| `test_site_list_iterability` | `tests/test_manifest.py` | local manifest via `sites_info`, plus exclusions GET |
| `test_remove_nsfw`, `test_nsfw_explicit_selection` | `tests/test_ux.py` | local manifest via `sites_obj`, plus exclusions GET |
| `test_wildcard_username_expansion` | `tests/test_ux.py` | none; calls `check_for_parameter` and `multiple_usernames` |
| `test_no_usernames_provided` | `tests/test_ux.py` | none if argparse exits first. Uses `Interactives.run_cli` (`tests/sherlock_interactives.py`), which runs `sherlock` or `py -m sherlock_project` as a subprocess |
| `test_versioning` | `tests/test_version.py` | `--version` is an argparse `version` action in `main`, so `parse_args` exits before the release `GET`. Also walks `sherlock_project/` for `__version__ =` |

`test_username_illegal_regex` in `tests/test_probes.py` is not marked `online`. It uses `sites_info` (exclusions GET) and then `simple_query` → `sherlock`. The username is chosen to fail `regexCheck`, and `sherlock` does not send a probe in that case. It still constructs `SherlockFuturesSession`. It is excluded from `tox -e offline` only if a collector treats it as online, which the marker list does not.

### Live sites

`simple_query` in `tests/test_probes.py` calls `sherlock` for one site and returns `results[site]["status"].status`.

Class `TestLiveTargets` is marked `online`:

| Test | Sites named in the test | Expected status |
| --- | --- | --- |
| `test_known_positives_via_message` | GitLab `ppfeister`; AllMyLinks `blue` | `CLAIMED` |
| `test_known_positives_via_status_code` | GitHub `ppfeister`, `sherlock-project`; Docker Hub `ppfeister`, `sherlock` | `CLAIMED` |
| `test_known_positives_via_response_url` | Keybase `blue`; devRant `blue` | `CLAIMED` |
| `test_likely_negatives_via_message` | GitLab (random length 255), Codecademy (30), up to 3 tries | `AVAILABLE` |
| `test_likely_negatives_via_status_code` | GitHub (39), Docker Hub (30), up to 3 tries | `AVAILABLE` |

`tests/test_validate_targets.py` is marked `validate_targets` and `online`. Default pytest skips it. When selected (`-m validate_targets`):

- `Test_All_Targets.test_false_pos` (`false_positive_check`) calls `sherlock` up to `FALSE_POSITIVE_ATTEMPTS` (2) times per site with a username from `rstr.xeger`. It asserts `AVAILABLE` or returns early on `WAF`.
- `Test_All_Targets.test_false_neg` (`false_negative_check`) calls `sherlock` with `username_claimed` and asserts `CLAIMED`.

`chunked_sites` is one site dict per test item (`tests/conftest.py`, `pytest_generate_tests`), so each item probes one site, but the probe still goes through `sherlock` and therefore the futures session. `--chunked-sites` limits which names are parametrized.

Workflow `.github/workflows/validate_modified_targets.yml` runs the local schema test, then `pytest -m validate_targets -n 20 --chunked-sites` on sites whose manifest entries changed. `.github/workflows/exclusions.yml` runs `pytest -m validate_targets_fp -n 20` on a schedule. Both hit live sites. `pytest-xdist` is a dev dependency (`pyproject.toml`); `-n 20` is process parallelism around tests, separate from the 20 worker threads inside one `sherlock` call.

### Test that does not match the package

`tests/few_test_basic.py` defines `test_username_via_message`, which calls `sherlock_project.__main__("--version")`. `sherlock_project/__main__.py` has no function and no `__call__`. Importing the module does not run `main` either, because that call is under `if __name__ == "__main__"`. **Unconfirmed:** the failure mode under pytest, because this spec did not execute the suite. From the two files, the call is a module object used as a function.

`tests/test_manifest.py` `test_validate_manifest_against_remote_schema` is marked `online` and uses fixture `remote_schema` (GitHub raw schema). It does not probe social sites.

## 5. Risks of replacing the thread pool with an async engine

The detection rules and the CLI both assume a `requests`-shaped result and a synchronous `QueryNotify` called from the thread that runs `sherlock`. An async engine has to reproduce those effects. The risky mismatches:

1. **Response attribute shape.** `sherlock` uses `r.status_code`, `r.text`, `r.encoding`, and `r.elapsed`. `elapsed` must stay a float in seconds because `QueryNotifyPrint.update` does `query_time * 1000` when `--verbose` is set, and the CSV writer stores `query_time` as `response_time_s`. An httpx `timedelta` or an aiohttp millisecond int would change both.

2. **Exception types.** `get_response` only classifies `requests.exceptions` and `UnicodeError`. aiohttp and httpx raise their own types. Anything else escapes `get_response` and aborts the rest of the username. `tests/test_unicode.py` locks the `UnicodeError` → `"Encoding Error"` mapping for a `Future`. The comment in that test says the decode error comes from `requests` redirect handling. **Unconfirmed:** that aiohttp or httpx raise `UnicodeError` on the same inputs.

3. **HEAD versus GET.** 303 sites are `HEAD` by default. WAF detection and `message` detection read `r.text`. A client that omits HEAD bodies, rejects HEAD, or follows redirects differently will move sites between `CLAIMED`, `AVAILABLE`, and `WAF`. 23 `status_code` sites already set `request_method` to `GET` so they get a body; the other 303 do not.

4. **Redirects.** `allow_redirects=False` is required for string `errorType == "response_url"`, and the verdict is then the status class, not the final URL. A client that follows the redirect anyway, or that surfaces the 3xx only as an exception, changes those 27 sites. `status_code` sites leave redirects enabled, so a final 2xx after a 302 stays `CLAIMED` unless that code is in `errorCode`.

5. **Timeout meaning.** One number is passed as `timeout` on the `requests` call. `future.result()` has no timeout of its own. aiohttp `ClientTimeout` and httpx `Timeout` split connect, read, and total. Matching "60" without deciding which clock it is will change `Timeout Error` versus a hung collect loop.

6. **Proxy and SOCKS.** The CLI help example is `socks5://127.0.0.1:1080` (`main`). The probe sends a `requests` `proxies` dict. `PySocks` is a dependency. aiohttp does not use that dict. httpx needs its own SOCKS extra. **Unconfirmed:** that the current `requests` plus `PySocks` stack actually completes a SOCKS probe; there is no test that sets `proxy`.

7. **JSON body.** Three sites POST a dict. The code also passes `json=request_payload` when the payload is `None`. The engine must send the interpolated object for those three sites and must not send a body of `null` for the others. **Unconfirmed:** current `requests` behavior for `json=None`.

8. **Shared session.** One `requests.session()` is handed to every future. Cookies and the connection pool are therefore shared across workers. **Unconfirmed:** whether that cookie jar races today. An async client has the same product question: one `ClientSession` / `AsyncClient` per `sherlock` call keeps connections warm; a new client per site does not. `SiteInformation` does not store cookies. The engine should not invent a cookie jar the manifest never describes, and it should not drop one if the shared `requests` session was silently storing `Set-Cookie` across sites. That last effect is **unconfirmed** because no test inspects the jar.

9. **Concurrency cap.** The cap is 20 in-flight probe calls per `sherlock` invocation, and invocations are one username at a time (`main`). Removing the cap raises parallel connections from 20 to the full site list (481 before NSFW filtering). `remove_nsfw_sites` drops 19 `isNSFW` sites unless `--nsfw` or `--site` keeps them. WAF markers exist specifically because hosts already block this client.

10. **Notify thread and order.** `query_notify.update` runs on the caller of `sherlock`, once per site, in `site_data` order, after that site's future has completed. Later sites may already be finished and still wait to print. `QueryNotifyPrint.update` prints and, for `CLAIMED` with `browse` set, calls `webbrowser.open`. An `as_completed` loop would change print order and browser-open order. Tests only read the final status, so they would stay green while the CLI output moved.

11. **Cancellation.** `main` installs `handler` for `SIGINT`, and `handler` calls `sys.exit(0)`. It does not cancel futures. **Unconfirmed:** whether the `FuturesSession` worker threads are daemons, and whether `sys.exit` waits for them. An async port that cancels the task group on `SIGINT` changes that, and a port that does not cancel will leave the event loop running.

12. **Mutation of site dicts.** `request_future` is stored on the manifest dict. A second username in the same process sees the old key until it is replaced. The illegal-username path does not set the key. An engine that stashes tasks on that dict will leak tasks across usernames unless it clears them.

13. **Encoding of stored body.** `response_text` is `r.text` re-encoded with `r.encoding or "UTF-8"`. `main` never reads `response_text`. `--dump-response` prints `r.text` inside `sherlock`. A new engine can keep detection on a `str` and only needs this bytes value if something outside `main` depends on it. Tests do not read it.

14. **Blocking extras in `main`.** The release check and the manifest/exclusions downloads stay blocking `requests` calls even if probes become async. They run before `sherlock`. Moving only the probe pool does not make process startup async.

## 6. How the CLI consumes results

Entry points: console script `sherlock = sherlock_project.sherlock:main` in `pyproject.toml`, and `sherlock_project/__main__.py` calling `sherlock.main`.

`main` is the only production caller of `sherlock`. Tests call `sherlock` directly (`simple_query`, `false_positive_check`, `false_negative_check`).

### What `sherlock` must do for the CLI

Signature used by `main`:

`sherlock(username, site_data, query_notify, dump_response=..., proxy=..., timeout=...)`

`site_data` is `{site.name: site.information}`. `query_notify` is a `QueryNotifyPrint` constructed with `result=None`, `verbose=args.verbose`, `print_all=args.print_all`, `browse=args.browse`.

During the call the CLI depends on these side effects:

- `query_notify.start(username)` once, before probes. `QueryNotifyPrint.start` prints the "Checking username" banner.
- `query_notify.update(result)` once per site with a `QueryResult`. `QueryNotifyPrint.update` branches on `result.status`:
  - `CLAIMED`: prints `site_name` and `site_url_user`, and opens the browser when `browse` is set. Increments global `globvar` via `countResults`.
  - `AVAILABLE`, `UNKNOWN`, `ILLEGAL`, `WAF`: printed only when `print_all` is true. `UNKNOWN` prints `result.context`. `WAF` prints a fixed "Blocked by bot detection" line.
  - any other status: `ValueError`.
- `QueryNotifyPrint` does not read `http_status`, `response_text`, or the `print_found` flag. `--print-found` defaults to true and is only consulted later for CSV and xlsx.

`QueryNotifyPrint.finish` is called once by `main`, after every username, not by `sherlock`. It calls `countResults()` again (another increment) and prints `globvar - 1`. Across multiple usernames the counter is process-global, so the number printed on a later username includes earlier `CLAIMED` hits plus one extra increment per `finish`. A replacement that calls `finish` itself, or that updates `QueryNotify` from worker tasks concurrently with `print`, changes that output. The base class `QueryNotify` implements `start` / `update` / `finish` as no-ops aside from storing `result`. Tests pass a bare `QueryNotify`.

### What `main` reads from the returned dict

After `sherlock` returns, `main` walks `results` in dict order (the same order as `site_data`, which follows `SitesInformation` insertion, which follows the JSON object order).

| Flag | What is read | What is written |
| --- | --- | --- |
| `--txt` (`args.output_txt`) | `results[site]["status"].status`, `results[site]["url_user"]` | one URL per line for `CLAIMED`, then `Total Websites Username Detected On : N`. Path is `--output`, or `{folder}/{username}.txt`, or `{username}.txt`. |
| `--csv` | `status.status`, `url_main`, `url_user`, `http_status`, `status.query_time` | header plus rows. With `print_found` and not `print_all`, rows whose status is not `CLAIMED` are skipped. `query_time is None` is written as `""`. |
| `--xlsx` | same fields as CSV | `pandas.DataFrame` and `to_excel`. Same `CLAIMED` filter. Hyperlink formulas are built around `url_main` and `url_user`. |

`--txt` is off by default. `docs/README.md` says a username text file is written for a normal search. `main` does not do that unless `--txt` is set. `.actor/actor.sh` runs `sherlock $INPUT` and then reads `{username}.txt`. That wrapper and the README disagree with `main`. An engine that only preserves `sherlock`'s return value does not create those files; `main` does, and only under `--txt`.

The xlsx loop initializes `response_time_s = []` and then tests `if response_time_s is None`. That condition is false for the list, so the branch that appends `""` never runs. The `else` branch appends `results[site]["status"].query_time`, which may itself be `None`. This is in `main`, after the engine returns.

`response_text` is not read by `main`. `QueryResult.context` is not read by the exporters. `str(status)` is the `QueryStatus` value (`"Claimed"`, and so on), not `QueryResult.__str__`, so context is not in the CSV `exists` column.

### Plug-in boundary

A new engine can sit behind the existing function without a CLI change if it honors this contract:

- Same arguments as `sherlock`.
- Same `QueryNotify` calls: `start` once, then `update` with a real `QueryResult` per site, in site-dict order, including `ILLEGAL` sites that never hit the network.
- Same return dict keys and types listed in section 2, including `http_status` of `""` or `"?"` and `query_time` as seconds or `None`.
- Same decisions from section 3, including WAF substrings, `HEAD` by default for `status_code`, redirects disabled only for string `response_url`, and failure text in `QueryResult.context`.
- Do not call `finish`. `main` does that.
- Leave file writing, colorama, argparse, and the version check in `main`.

The smallest interface that makes two clients interchangeable is a transport that returns a normalized record per site, then one shared function that applies section 3 and builds the `QueryResult`. A practical record is: `status_code: int | None`, `text: str`, `encoding: str | None`, `elapsed_seconds: float | None`, and an error category already mapped onto the six `get_response` strings (or a success). Both aiohttp and httpx can fill that record. `sherlock` should keep the manifest walk, the regex skip, the WAF list, and the `errorType` ladder.

`FuturesSession`, response hooks, and `requests.exceptions` should stay inside the requests-based transport. Tests that call `sherlock` (`test_probes.py`, `test_validate_targets.py`) keep working if the public function still returns `QueryStatus` on `results[site]["status"]`. `test_unicode.py` calls `get_response` directly, so that function either stays requests-specific or gains a twin for non-`Future` failures. Replacing `get_response` in place would break those two tests unless they are updated with it.

## Verdict

Yes. Two async engines, one aiohttp and one httpx, can sit behind one interface.

The CLI, the exporters, and the live tests never import `FuturesSession`. They call `sherlock` and then read `QueryResult` plus a small dict. Detection is one block in `sherlock`, and it only needs a status code, a body string, an elapsed float, and an error category. That is a narrow adapter, and both clients can produce it.

What is not practical is two copies of the detection ladder, or a single interface typed as `requests.Response`. HEAD-by-default, the redirect flag, the 20-call cap, timeout, and SOCKS proxies have to be implemented in each engine on purpose. Those are transport details. They are the reason for a shared normalized result, and they are also the reason a drop-in `async def` with no adapter would change claim results.

**Unconfirmed, and not required for this verdict:** the class `requests-futures` uses for its pool, the daemon flag of those workers, `requests` behavior when `json=None`, whether the shared cookie jar races, and whether aiohttp or httpx raise `UnicodeError` on the inputs covered by `tests/test_unicode.py`.
