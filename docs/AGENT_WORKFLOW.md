# Multi-Agent Engineering Workflow

## 1. Project Approach

Project Sherlock was developed using a coordinated multi-agent engineering
workflow. Rather than assigning the entire implementation to one AI agent,
the work was divided into specialized responsibilities.

The objective was to explore alternative execution engines while maintaining
a shared architecture, limiting conflicting changes, and independently
evaluating the implementations.

I acted as the Engineering Lead and orchestrated the agents.

## 2. Team Structure

| Role | Responsibility |
|---|---|
| Engineering Lead (Human) | Architecture, shared interface, task allocation, coordination, technical decisions, review and integration |
| Agent 1 — Researcher | Investigated the existing Sherlock architecture and prepared the engineering specification |
| Agent 2 — aiohttp Engineer | Implemented the asynchronous execution engine using aiohttp |
| Agent 3 — HTTPX Engineer | Independently implemented the asynchronous execution engine using HTTPX |
| Agent 4 — Testing and Review Engineer | Developed independent engine tests, benchmark infrastructure and engineering reports |

The Engineering Lead was not counted as one of the four AI agents.

## 3. Task Decomposition

The project was decomposed into distinct tasks:

### Agent 1 — Research and Specification

- Investigate the existing Sherlock execution architecture.
- Understand the existing thread-based implementation.
- Identify the requirements for an interchangeable engine interface.
- Document implementation constraints and expected behaviour.
- Establish a shared specification for the engineering agents.

### Agent 2 — aiohttp Implementation

- Inspect the shared specification and engine interface.
- Implement the aiohttp-based execution engine.
- Keep implementation changes within the assigned scope.
- Run compilation and local mock-server checks.
- Commit the implementation on its dedicated branch.

### Agent 3 — HTTPX Implementation

- Independently inspect the shared specification and engine interface.
- Implement the HTTPX-based execution engine.
- Follow the same shared contract as the aiohttp implementation.
- Run compilation and local mock-server checks.
- Commit the implementation on its dedicated branch.

### Agent 4 — Independent Testing and Review

- Develop tests for the engine implementations.
- Build mock-server infrastructure for controlled testing.
- Create benchmark execution scripts.
- Record raw benchmark results.
- Document test findings, failures and limitations.
- Produce engineering reports.

## 4. Parallel Development and Isolation

Separate Git worktrees and branches were used to isolate development.

| Worktree | Branch | Purpose |
|---|---|---|
| `sherlock` | `project-sherlock` | Main integration workspace |
| `sherlock-aiohttp` | `engine-aiohttp` | aiohttp implementation |
| `sherlock-httpx` | `engine-httpx` | HTTPX implementation |
| `sherlock-tests` | `tests-bench` | Testing and benchmarking |

This approach allowed implementation and testing work to proceed independently
without multiple agents modifying the same working directory.

The agents were assigned specific responsibilities and file ownership
boundaries to reduce overlapping changes.

## 5. Human Orchestration and Control

The Engineering Lead retained responsibility for:

- Defining the project direction and shared interface.
- Breaking the work into independently executable tasks.
- Assigning responsibilities to the agents.
- Maintaining consistency with the shared specification.
- Reviewing implementation and test outputs.
- Managing Git branches and integration.
- Resolving integration decisions and maintaining the unified branch.
- Preserving test failures and benchmark limitations in the documentation.

The agents produced implementation and supporting artifacts. Final
integration decisions and Git merges were controlled by the Engineering Lead.

## 6. Integration Strategy

The implementations were developed on separate branches and integrated
into the unified `project-sherlock` branch.

The integration preserved the development history rather than simply
copying all files into a single final snapshot.

The testing and benchmarking work was subsequently integrated alongside
the engine implementations.

This made it possible to inspect the individual implementation commits
and the integration history.

## 7. Validation and Evidence

The project includes the following engineering evidence:

| Artifact | What it demonstrates |
|---|---|
| `docs/SPEC.md` | Shared technical requirements |
| `AGENTS.md` | Agent instructions and project constraints |
| `docs/LOG.md` | Development history |
| `tests/engines/` | Independent engine tests |
| `bench/benchmark.py` | Benchmark execution |
| `bench/mock_server_ext.py` | Controlled mock-server infrastructure |
| `bench/results/` | Recorded benchmark outputs |
| `docs/TEST_REPORT.md` | Test findings |
| `docs/BENCHMARK_REPORT.md` | Benchmark methodology and results |
| Git branches and commits | Parallel implementation and integration history |

The documented test run reported 60 passed, 3 skipped and 2 failed.
The failures were retained in the engineering findings rather than
being presented as a fully passing test suite.

## 8. Engineering Lessons

This workflow explored several practical aspects of multi-agent software
engineering:

- Task decomposition into independently executable units.
- Shared interface design across independent implementations.
- Parallel development using isolated Git worktrees.
- File ownership and scope boundaries.
- Integration of independently developed code.
- Independent testing and benchmarking.
- Human review and control of agent-generated changes.
- Transparent reporting of failures and limitations.

## 9. Current Limitations

This project demonstrates a multi-agent engineering workflow, but it
does not establish that the experimental engines are production-ready.

The documented test failures remain unresolved in the recorded test run.
Benchmark findings apply to the tested environment and workloads.

The implementations should not be interpreted as a completed integration
into Sherlock's production CLI.

## 10. Summary

Project Sherlock demonstrates a human-led, multi-agent engineering
approach in which specialized AI agents handled research, alternative
implementation tasks, and independent testing.

The Engineering Lead coordinated the work through a shared specification,
isolated Git worktrees, controlled integration and documented validation.

The result is not only a set of code changes, but also a traceable
engineering workflow with implementation history, tests, benchmarks
and documented limitations.
