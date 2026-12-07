# Project Sherlock — Multi-Agent Engineering Experiment

An experimental engineering extension to the Sherlock open-source project, exploring alternative execution engines for username searches.

## Project Overview

This project explores three execution approaches:

- Thread-based execution — original baseline.
- Asynchronous execution using aiohttp.
- Asynchronous execution using HTTPX.

It includes independent engine tests, mock HTTP server infrastructure, benchmark scripts, raw benchmark results, and engineering reports.

> This is an experimental extension based on the Sherlock open-source project. It is not an official Sherlock release.

## Objectives

- Understand the existing execution architecture.
- Define a shared interface for interchangeable execution engines.
- Implement and explore asynchronous HTTP execution.
- Evaluate correctness and error handling.
- Benchmark execution under controlled workloads.
- Document engineering decisions, failures, and limitations.

## Multi-Agent Workflow

| Agent role | Responsibility |
|---|---|
| Researcher | Investigated architecture and documented requirements |
| aiohttp engineer | Implemented the aiohttp engine |
| HTTPX engineer | Implemented the HTTPX engine |
| Testing and benchmarking agent | Developed independent tests and benchmark infrastructure |

The implementations were developed in separate Git branches and integrated into the unified `project-sherlock` branch.

## Architecture

| Component | Location |
|---|---|
| Shared engine interface | `sherlock_project/engines/base.py` |
| Thread engine | `sherlock_project/engines/thread_engine.py` |
| aiohttp engine | `sherlock_project/engines/aiohttp_engine.py` |
| HTTPX engine | `sherlock_project/engines/httpx_engine.py` |
| Benchmark runner | `bench/benchmark.py` |
| Extended mock server | `bench/mock_server_ext.py` |
| Engine tests | `tests/engines/` |

## Testing and Benchmarking

The benchmark infrastructure uses a local mock HTTP server and includes separate measurement processes, warm-up runs, repeated measurements, controlled request workloads, concurrency, and simulated HTTP errors.

The documented test run reported:

- 60 passed
- 3 skipped
- 2 failed

The failures are retained and documented transparently.

See `docs/TEST_REPORT.md` and `docs/BENCHMARK_REPORT.md` for details. Raw benchmark results are in `bench/results/`.

## Documentation

- `docs/SPEC.md` — engineering specification.
- `docs/LOG.md` — development log.
- `AGENTS.md` — agent development instructions.
- `docs/TEST_REPORT.md` — test findings.
- `docs/BENCHMARK_REPORT.md` — benchmark methodology and results.

## Limitations

This is an experimental engineering project. The presence of an engine implementation does not imply integration into Sherlock's production CLI.

The documented test failures should be investigated before production use. Benchmark results are specific to the recorded environment and workloads.

## Attribution

This work builds on the Sherlock open-source project:

https://github.com/sherlock-project/sherlock

The original project license and attribution are retained in this repository. See `LICENSE`.

## Development History

The Git history preserves the implementation branches, testing work, and integration commits.

**Current integration branch:** `project-sherlock`

**Status:** Experimental engineering and benchmarking project.

## Multi-Agent Workflow

This project was developed through a human-led, multi-agent engineering
workflow involving four specialized AI agents.

The workflow covered research, parallel implementation, independent
testing, benchmarking and controlled Git integration.

See **[Multi-Agent Engineering Workflow](docs/AGENT_WORKFLOW.md)**
for the agent responsibilities, task decomposition, Git worktree
strategy, orchestration process and engineering evidence.
