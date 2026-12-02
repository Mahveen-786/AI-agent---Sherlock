"""Local mock server imitating Sherlock's three detection styles."""
import argparse
import asyncio
import hashlib

from aiohttp import web


def _h(*parts) -> float:
    digest = hashlib.sha256("|".join(parts).encode()).digest()
    return int.from_bytes(digest[:8], "big") / 2**64


def _exists(site, user, seed) -> bool:
    return _h("exists", site, user, seed) < 0.5


async def _prelude(request):
    q = request.query
    delay_s = float(q.get("delay", "0")) / 1000.0
    err = float(q.get("err", "0"))
    seed = q.get("seed", "0")
    site = request.match_info["site"]
    user = request.match_info["user"]
    if delay_s:
        await asyncio.sleep(delay_s)
    if err and _h("err", site, user, seed) < err:
        raise web.HTTPServiceUnavailable(text="simulated error")
    return site, user, seed


async def status_route(request):
    site, user, seed = await _prelude(request)
    if _exists(site, user, seed):
        return web.Response(text=f"profile of {user}")
    return web.Response(status=404, text="no such user")


async def message_route(request):
    site, user, seed = await _prelude(request)
    if _exists(site, user, seed):
        return web.Response(text=f"profile of {user}")
    return web.Response(text="Sorry, user not found")


async def redirect_route(request):
    site, user, seed = await _prelude(request)
    if _exists(site, user, seed):
        return web.Response(text=f"profile of {user}")
    raise web.HTTPFound("/notfound")


async def notfound_route(request):
    return web.Response(text="not found page")


def make_app():
    app = web.Application()
    app.add_routes([
        web.get("/status/{site}/{user}", status_route),
        web.get("/message/{site}/{user}", message_route),
        web.get("/redirect/{site}/{user}", redirect_route),
        web.get("/notfound", notfound_route),
    ])
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    web.run_app(make_app(), host="127.0.0.1", port=args.port,
                access_log=None, backlog=1024)
