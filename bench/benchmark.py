"""Reproducible local benchmark for the three HTTP engines."""
from __future__ import annotations

import argparse
import json
import os
import platform
import socket
import statistics
import subprocess
import sys
import time
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VENV_PYTHON = Path.home() / "sherlock-project/sherlock/.venv/bin/python"
PYTHON = str(VENV_PYTHON if VENV_PYTHON.exists() else sys.executable)
ENGINES = ("threads", "aiohttp", "httpx")


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def peak_rss_kib(pid):
    try:
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            if line.startswith("VmHWM:"):
                return int(line.split()[1])
    except (FileNotFoundError, ProcessLookupError, PermissionError):
        pass
    return None


def environment():
    wsl = None
    try:
        kernel = Path("/proc/sys/kernel/osrelease").read_text()
        wsl = "microsoft" in kernel.lower()
    except OSError:
        pass

    import importlib.metadata as metadata
    deps = {}
    for name in ("aiohttp", "httpx", "requests", "requests-futures", "PySocks", "socksio"):
        try:
            deps[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            deps[name] = "NOT_INSTALLED"

    return {
        "python": platform.python_version(),
        "python_executable": PYTHON,
        "platform": platform.platform(),
        "system": platform.system(),
        "machine": platform.machine(),
        "cpu_count": os.cpu_count(),
        "wsl2": wsl,
        "dependencies": deps,
        "engine_source_commits": {
            "aiohttp": "b832e368197986b18e9d252174e99eebfef74bca",
            "httpx": "3f4664c69ee9ef215373d631f549c11b57215e8c",
        },
        "peak_rss_method": "Linux /proc/<pid>/status VmHWM, kB (KiB)",
    }


WORKER = r'''
import json
import statistics
import sys
import time

from sherlock_project.engines import get_engine
from sherlock_project.engines.base import ProbeRequest

engine_name, port, size, delay, error_rate, max_workers = sys.argv[1:]
port = int(port)
size = int(size)
delay = int(delay)
error_rate = float(error_rate)
max_workers = int(max_workers)

probes = []
base = "http://127.0.0.1:%d" % port
for i in range(size):
    if i % 10 == 9:
        path = "/extended/status/503?body=error"
    else:
        path = "/extended/status/200?body=ok&delay=%d" % delay
    probes.append(ProbeRequest(
        "bench-%04d" % i,
        "GET",
        base + path,
        {"User-Agent": "benchmark"},
        True,
        5.0,
    ))

started = time.monotonic()
responses = get_engine(engine_name).run(probes, max_workers=max_workers)
wall = time.monotonic() - started
latencies = [r.elapsed.total_seconds() for r in responses if r.elapsed is not None]
successful = sum(r.status_code is not None and 200 <= r.status_code < 400 for r in responses)
errors = sum(r.error_context is not None for r in responses)
ordered_keys = [r.key for r in responses]
body_consistent = sum(r.text == ("ok" if r.status_code != 503 else "error") for r in responses)
latencies.sort()
def percentile(values, pct):
    if not values:
        return None
    index = (len(values) - 1) * pct
    low = int(index)
    high = min(low + 1, len(values) - 1)
    frac = index - low
    return values[low] * (1 - frac) + values[high] * frac

print(json.dumps({
    "engine": engine_name,
    "wall_seconds": wall,
    "throughput_rps": len(probes) / wall if wall else None,
    "mean_latency_seconds": statistics.fmean(latencies) if latencies else None,
    "p95_latency_seconds": percentile(latencies, 0.95),
    "successful_responses": successful,
    "errors": errors,
    "result_order_consistent": ordered_keys == ["bench-%04d" % i for i in range(size)],
    "body_consistency_count": body_consistent,
    "result_fingerprint": [
        {
            "key": r.key,
            "status_code": r.status_code,
            "text": r.text,
            "error_context": r.error_context,
        }
        for r in responses
    ],
}))
'''


def start_server(port):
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
            return proc
        except Exception:
            time.sleep(0.05)
    proc.terminate()
    raise RuntimeError("mock server did not become ready")


def run_fresh(engine, port, size, delay, repetitions, max_workers):
    def reset_server():
        request = urllib.request.Request(
            f"http://127.0.0.1:{port}/extended/benchmark-reset",
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=1) as response:
            return json.loads(response.read())

    def read_server():
        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}/extended/benchmark-state",
            timeout=1,
        ) as response:
            return json.loads(response.read())

    reset_server()
    warm = subprocess.run(
        [PYTHON, "-c", WORKER, engine, str(port), str(size),
         str(delay), "0", str(max_workers)],
        cwd=ROOT,
        env={**os.environ, "PYTHONPATH": str(ROOT)},
        text=True,
        capture_output=True,
    )
    warm_result = {"warmup_returncode": warm.returncode,
                   "warmup_stderr": warm.stderr[:1000]}

    samples = []
    failures = []
    for _ in range(repetitions):
        reset_server()
        proc = subprocess.Popen(
            [PYTHON, "-c", WORKER, engine, str(port), str(size),
             str(delay), "0", str(max_workers)],
            cwd=ROOT,
            env={**os.environ, "PYTHONPATH": str(ROOT)},
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        peak = peak_rss_kib(proc.pid)
        while proc.poll() is None:
            current = peak_rss_kib(proc.pid)
            if current is not None:
                peak = max(peak or 0, current)
            time.sleep(0.002)
        stdout, stderr = proc.communicate()
        server_state = read_server()
        if proc.returncode != 0:
            failures.append({
                "returncode": proc.returncode,
                "stderr": stderr[:2000],
            })
            continue
        try:
            sample = json.loads(stdout)
            sample["peak_rss_kib"] = peak
            sample["server_peak_active"] = server_state["max"]
            samples.append(sample)
        except json.JSONDecodeError as error:
            failures.append({"json_error": str(error), "stdout": stdout[:2000]})
    return warm_result, samples, failures


def summarize(samples):
    fields = (
        "wall_seconds", "throughput_rps", "mean_latency_seconds",
        "p95_latency_seconds", "successful_responses", "errors",
        "peak_rss_kib",
    )
    summary = {}
    for field in fields:
        values = [sample[field] for sample in samples if sample.get(field) is not None]
        if values:
            summary[field] = {
                "median": statistics.median(values),
                "min": min(values),
                "max": max(values),
                "spread": max(values) - min(values),
            }
    summary["result_order_consistent"] = all(
        sample["result_order_consistent"] for sample in samples
    )
    summary["body_consistency_count_median"] = statistics.median(
        [sample["body_consistency_count"] for sample in samples]
    ) if samples else None
    server_peaks = [sample["server_peak_active"] for sample in samples]
    summary["server_peak_active_median"] = (
        statistics.median(server_peaks) if server_peaks else None
    )
    summary["server_peak_active_max"] = max(server_peaks) if server_peaks else None
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--port", type=int)
    args = parser.parse_args()
    repetitions = args.repetitions
    port = args.port or free_port()
    server = start_server(port)

    raw = {
        "environment": environment(),
        "methodology": {
            "server": "bench/mock_server_ext.py in a separate process",
            "server_cpu_memory_separate": True,
            "warmup": "one discarded fresh subprocess per engine/case",
            "repetitions": repetitions,
            "fresh_subprocess_per_repetition": True,
            "max_workers": 20,
            "timeout_seconds": 5.0,
            "workloads": [
                {"size": 20, "delay_ms": 50},
                {"size": 40, "delay_ms": 200},
                {"size": 40, "delay_ms": 500},
            ],
            "response_error_rate": "10% HTTP 503 in benchmark sequence",
        },
        "cases": [],
    }

    try:
        for size, delay in ((20, 50), (40, 200), (40, 500)):
            for engine in ENGINES:
                warmup, samples, failures = run_fresh(
                    engine, port, size, delay, repetitions, 20
                )
                case = {
                    "engine": engine,
                    "workload_size": size,
                    "server_delay_ms": delay,
                    "warmup": warmup,
                    "samples": samples,
                    "failures": failures,
                    "summary": summarize(samples),
                }
                raw["cases"].append(case)
    finally:
        server.terminate()
        server.wait(timeout=5)

    correctness = []
    for size, delay in ((20, 50), (40, 200), (40, 500)):
        workload_cases = [
            case for case in raw["cases"]
            if case["workload_size"] == size
            and case["server_delay_ms"] == delay
        ]
        fingerprints = {}
        stable = True
        for case in workload_cases:
            sample_fingerprints = [
                sample["result_fingerprint"]
                for sample in case["samples"]
                if "result_fingerprint" in sample
            ]
            first = sample_fingerprints[0] if sample_fingerprints else None
            case_stable = bool(sample_fingerprints) and all(
                fingerprint == first for fingerprint in sample_fingerprints
            )
            stable = stable and case_stable
            fingerprints[case["engine"]] = first
        engine_fingerprints = [
            fingerprints.get(engine) for engine in ENGINES
        ]
        cross_engine_equal = (
            all(fingerprint is not None for fingerprint in engine_fingerprints)
            and all(
                fingerprint == engine_fingerprints[0]
                for fingerprint in engine_fingerprints[1:]
            )
        )
        correctness.append({
            "workload_size": size,
            "server_delay_ms": delay,
            "all_repetitions_stable": stable,
            "all_engines_equivalent": cross_engine_equal,
            "compared_fields": ["ordered keys", "status_code", "text", "error_context"],
            "excluded_fields": ["elapsed", "wall_clock", "latency", "peak_rss"],
        })
    raw["correctness"] = correctness

    outdir = ROOT / "bench/results"
    outdir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    out = outdir / f"benchmark-{stamp}.json"
    out.write_text(json.dumps(raw, indent=2) + "\n")
    print(json.dumps({"raw_result": str(out), "cases": len(raw["cases"])},
                     indent=2))


if __name__ == "__main__":
    main()
