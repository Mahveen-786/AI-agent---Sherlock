def get_engine(name: str):
    if name == "threads":
        from .thread_engine import ThreadEngine
        return ThreadEngine()
    if name == "aiohttp":
        from .aiohttp_engine import AiohttpEngine
        return AiohttpEngine()
    if name == "httpx":
        from .httpx_engine import HttpxEngine
        return HttpxEngine()
    raise ValueError(f"unknown engine: {name}")
