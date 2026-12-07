"""Extended local-only mock server for engine tests and benchmarks."""
import argparse
import asyncio

from aiohttp import web


async def _delay(request):
    delay = float(request.query.get("delay", "0")) / 1000.0
    if delay:
        await asyncio.sleep(delay)


async def echo(request):
    await _delay(request)
    body = ""
    if request.method != "HEAD":
        try:
            body = await request.text()
        except Exception:
            body = ""
    return web.Response(status=200, text=body or "ok")


async def missing(request):
    await _delay(request)
    return web.Response(status=404, text="no such user")


async def redirect(request):
    await _delay(request)
    raise web.HTTPFound("/extended/final")


async def final(request):
    await _delay(request)
    return web.Response(status=200, text="redirected")


async def waf(request):
    await _delay(request)
    return web.Response(status=403, text="Attention Required! Cloudflare")


async def timeout(request):
    await asyncio.sleep(float(request.query.get("delay", "250")) / 1000.0)
    return web.Response(status=200, text="too slow")


ACTIVE = 0
ACTIVE_MAX = 0


BENCH_ACTIVE = 0
BENCH_ACTIVE_MAX = 0


async def concurrent(request):
    global ACTIVE, ACTIVE_MAX
    ACTIVE += 1
    ACTIVE_MAX = max(ACTIVE_MAX, ACTIVE)
    try:
        await asyncio.sleep(float(request.query.get("delay", "50")) / 1000.0)
        return web.Response(status=200, text="concurrent")
    finally:
        ACTIVE -= 1


async def concurrent_state(request):
    return web.json_response({"active": ACTIVE, "max": ACTIVE_MAX})


async def status(request):
    global BENCH_ACTIVE, BENCH_ACTIVE_MAX
    BENCH_ACTIVE += 1
    BENCH_ACTIVE_MAX = max(BENCH_ACTIVE_MAX, BENCH_ACTIVE)
    try:
        await _delay(request)
        code = int(request.match_info["code"])
        return web.Response(status=code, text=request.query.get("body", "status-body"))
    finally:
        BENCH_ACTIVE -= 1


async def benchmark_state(request):
    return web.json_response({"active": BENCH_ACTIVE, "max": BENCH_ACTIVE_MAX})


async def benchmark_reset(request):
    global BENCH_ACTIVE, BENCH_ACTIVE_MAX
    BENCH_ACTIVE = 0
    BENCH_ACTIVE_MAX = 0
    return web.json_response({"active": BENCH_ACTIVE, "max": BENCH_ACTIVE_MAX})


def make_app():
    app = web.Application()
    app.add_routes([
        web.get("/extended/status/{code}", status),
        web.get("/extended/benchmark-state", benchmark_state),
        web.post("/extended/benchmark-reset", benchmark_reset),
        web.get("/extended/missing", missing),
        web.get("/extended/redirect", redirect),
        web.get("/extended/final", final),
        web.get("/extended/waf", waf),
        web.get("/extended/timeout", timeout),
        web.get("/extended/concurrent", concurrent),
        web.get("/extended/concurrent-state", concurrent_state),
        web.route("*", "/extended/{tail:.*}", echo),
    ])
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    web.run_app(make_app(), host="127.0.0.1", port=args.port,
                access_log=None, backlog=1024)
