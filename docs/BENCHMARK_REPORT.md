# Engine Benchmark Report

## Environment

- Python: 3.14.4
- Virtual environment: `~/sherlock-project/sherlock/.venv/bin/python`
- OS: Linux 6.18.58.1-microsoft-standard-WSL2
- Distribution: Ubuntu 26.04.1 LTS
- Platform: `Linux-6.18.58.1-microsoft-standard-WSL2-x86_64-with-glibc2.43`
- Machine: x86_64
- Logical CPUs: 12
- WSL2: detected through `/proc/sys/kernel/osrelease`
- aiohttp: 3.14.5
- httpx: 0.29.0
- requests: 2.34.2
- requests-futures: 1.1.0
- PySocks: 1.7.1
- socksio: NOT_INSTALLED

## Exact Engine Source Hashes

- aiohttp: `b832e368197986b18e9d252174e99eebfef74bca`
- httpx: `3f4664c69ee9ef215373d631f549c11b57215e8c`

The snapshots came from those exact source commits and were not replaced or merged.

## Workload and Methodology

The benchmark used:

- [bench/mock_server_ext.py](/home/mahveen/sherlock-project/sherlock-tests/bench/mock_server_ext.py) as the local server.
- A separate mock-server process outside every engine measurement process.
- Fresh subprocesses for every measured repetition.
- One discarded warm-up subprocess per engine/workload pair.
- Five measured repetitions per case.
- Maximum concurrency `20`.
- Per-request timeout `5.0` seconds.
- 20 requests with 50 ms server delay.
- 40 requests with 200 ms server delay.
- 40 requests with 500 ms server delay.
- 10% deterministic HTTP 503 responses in each benchmark sequence.
- Identical ordered probe keys and identical request paths for all engines.

The benchmark process starts [bench/benchmark.py](/home/mahveen/sherlock-project/sherlock-tests/bench/benchmark.py), starts the server separately, launches a fresh worker subprocess, and then waits for it to finish. Wall time is measured inside the worker around `Engine.run(...)`. Request latency uses `ProbeResponse.elapsed`. Mean and P95 values are computed over returned probes with an elapsed value.

## Memory Measurement

Peak RSS is sampled from Linux `/proc/<pid>/status` by reading `VmHWM`. The value is reported as KiB, matching the kernel status unit, and converted to MiB as `KiB / 1024`. This uses the maximum resident-set size observed while each fresh worker subprocess runs. It does not include the separate mock-server process.

WSL2 and shared-host scheduling can affect RSS and wall-time measurements. `/proc` sampling can miss a peak between 2 ms polls, and kernel RSS accounting is platform-specific. Results should therefore be interpreted as WSL2/Linux observations, not universal engine comparisons.

## Raw Results

Raw JSON:

- [bench/results/benchmark-20261205-062233.json](/home/mahveen/sherlock-project/sherlock-tests/bench/results/benchmark-20261205-062233.json)

Every case has five samples and no recorded subprocess failures. The JSON includes warm-up status, raw samples, failures, environment, and summary fields.

## Summary

The table reports median, with spread (`max - min`) after the `±` sign.

| Engine | Requests | Delay ms | Wall median ± spread s | Throughput median ± spread rps | Mean latency median ± spread s | P95 median ± spread s | Peak RSS median | Server peak active | Successful | Errors |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| threads | 20 | 50 | 0.2276 ± 0.0239 | 87.8704 ± 8.6625 | 0.0501 ± 0.0020 | 0.0582 ± 0.0037 | 34.97 MiB (35808 KiB) | 19 | 18 | 0 |
| aiohttp | 20 | 50 | 0.2449 ± 0.0734 | 81.6589 ± 19.5103 | 0.0519 ± 0.0060 | 0.0582 ± 0.0060 | 41.75 MiB (42748 KiB) | 19 | 18 | 0 |
| httpx | 20 | 50 | 0.2694 ± 0.0305 | 74.2289 ± 8.9410 | 0.0786 ± 0.0091 | 0.0865 ± 0.0091 | 37.31 MiB (38204 KiB) | 19 | 18 | 0 |
| threads | 40 | 200 | 0.5791 ± 0.0457 | 69.0678 ± 5.2352 | 0.1863 ± 0.0056 | 0.2170 ± 0.0162 | 35.28 MiB (36128 KiB) | 20 | 36 | 0 |
| aiohttp | 40 | 200 | 0.6235 ± 0.0295 | 64.1562 ± 3.0281 | 0.2787 ± 0.0035 | 0.4097 ± 0.0040 | 41.61 MiB (42612 KiB) | 20 | 36 | 0 |
| httpx | 40 | 200 | 0.7165 ± 0.0463 | 55.8235 ± 3.5566 | 0.3300 ± 0.0130 | 0.5090 ± 0.0270 | 37.50 MiB (38400 KiB) | 20 | 36 | 0 |
| threads | 40 | 500 | 1.1827 ± 0.0195 | 33.8201 ± 0.5543 | 0.4560 ± 0.0036 | 0.5128 ± 0.0075 | 35.29 MiB (36140 KiB) | 20 | 36 | 0 |
| aiohttp | 40 | 500 | 1.2048 ± 0.0156 | 33.2013 ± 0.4328 | 0.6843 ± 0.0032 | 1.0116 ± 0.0037 | 41.69 MiB (42692 KiB) | 20 | 36 | 0 |
| httpx | 40 | 500 | 1.2614 ± 0.0374 | 31.7112 ± 0.9147 | 0.7288 ± 0.0066 | 1.0914 ± 0.0107 | 37.43 MiB (38332 KiB) | 20 | 36 | 0 |

## Comparisons

- The thread baseline had the lowest median wall time and highest median throughput in all three workload cases.
- aiohttp had lower wall time and latency than httpx in all three cases.
- aiohttp had the highest median RSS in all cases (approximately 41.6-41.8 MiB).
- httpx used approximately 37.3-37.5 MiB median RSS.
- The thread engine used approximately 34.9-35.3 MiB median RSS.
- In the 200 ms and 500 ms cases, thread mean and P95 latency were lower than both async engines.

These measurements do not establish a general production performance claim. They measure this local mock workload on WSL2.

## Correctness Observations

- Every engine preserved probe result order in every successful sample.
- Thread and async engines returned 18 successful responses for the 20-request, 50 ms case and 36 for both 40-request cases. The remaining responses were HTTP 503 responses, not transport errors.
- Body consistency matched the benchmark expectation in every successful sample.
- The raw JSON now records an ordered result fingerprint for every sample:
  key, status code, text, and error category.
- For all three workloads, repetitions were internally stable and the
  fingerprints matched across threads, aiohttp, and httpx.
- Elapsed time and all performance measurements were intentionally excluded
  from this equivalence comparison.
- No measured benchmark subprocess failed.
- The benchmark server and benchmark cases did not probe real sites.

## Concurrency and Server Bottleneck

The benchmark server now tracks active executions of the benchmark status route
and exposes the peak through reset/state endpoints. The measured server peaks
were:

| Workload | Server peak active |
|---|---:|
| 20 requests, 50 ms | 19 |
| 40 requests, 200 ms | 20 |
| 40 requests, 500 ms | 20 |

This confirms that the 200 ms and 500 ms workloads reached the configured
limit of 20 concurrent requests and that the 50 ms workload reached 19
concurrent requests. The separate aiohttp server remained responsive during
all runs and did not record a timing failure or transport error. Server CPU and
memory were not included in engine peak-RSS samples. WSL2 scheduling and the
single-process server may still affect absolute wall times, but the workload
duration patterns confirm meaningful concurrency.

## Limitations and Threats to Validity

- The server adds controlled delay and HTTP 503 responses but does not emulate real network loss, TLS, DNS, site-specific redirects, or WAF behavior.
- Five repetitions are sufficient for a compact local comparison but do not characterize long-run or statistical tails.
- Concurrency is set to 20, matching the benchmark methodology.
- RSS is sampled with `/proc` and is subject to WSL2/host kernel accounting.
- CPU contention and shared-host load may affect wall times.
- The 503 responses are treated as successful HTTP responses; transport errors are reported separately.
- The benchmark reports only observed measurements and makes no claim beyond this environment.
