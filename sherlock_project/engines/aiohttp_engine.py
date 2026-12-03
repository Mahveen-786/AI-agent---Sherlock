from __future__ import annotations

import asyncio
import time
from datetime import timedelta
from typing import Optional, Sequence

import aiohttp

from .base import (ERR_CONNECT, ERR_ENCODING, ERR_PROXY, ERR_TIMEOUT,
                   ERR_UNKNOWN, ProbeRequest, ProbeResponse)


class AiohttpEngine:
    name = "aiohttp"

    def run(self, probes: Sequence[ProbeRequest], *,
            proxy: Optional[str] = None, max_workers: int = 20) -> list[ProbeResponse]:
        if not probes:
            return []

        async def run_all() -> list[ProbeResponse]:
            semaphore = asyncio.Semaphore(max(1, max_workers))
            timeout = aiohttp.ClientTimeout(total=None)

            async with aiohttp.ClientSession(timeout=timeout) as session:
                async def run_one(probe: ProbeRequest) -> ProbeResponse:
                    response = ProbeResponse(key=probe.key)
                    started = time.monotonic()
                    try:
                        async with semaphore:
                            kwargs = {
                                "headers": probe.headers,
                                "allow_redirects": probe.allow_redirects,
                                "timeout": probe.timeout,
                            }
                            if probe.json is not None:
                                kwargs["json"] = probe.json
                            if proxy is not None:
                                kwargs["proxy"] = proxy
                            async with session.request(
                                    probe.method, probe.url, **kwargs) as result:
                                response.status_code = result.status
                                if probe.method.upper() != "HEAD":
                                    body = await result.read()
                                    response.text = body.decode(
                                        result.charset or "utf-8",
                                        errors="replace")
                    except (aiohttp.ClientProxyConnectionError,
                            aiohttp.ClientHttpProxyError) as error:
                        response.error_context = ERR_PROXY
                        response.exception_text = str(error)
                    except asyncio.TimeoutError as error:
                        response.error_context = ERR_TIMEOUT
                        response.exception_text = str(error)
                    except aiohttp.ClientConnectionError as error:
                        response.error_context = ERR_CONNECT
                        response.exception_text = str(error)
                    except (UnicodeError, LookupError) as error:
                        response.error_context = ERR_ENCODING
                        response.exception_text = str(error)
                    except Exception as error:
                        response.error_context = ERR_UNKNOWN
                        response.exception_text = str(error)
                    finally:
                        response.elapsed = timedelta(
                            seconds=time.monotonic() - started)
                    return response

                return await asyncio.gather(*(run_one(probe) for probe in probes))

        try:
            return asyncio.run(run_all())
        except Exception as error:
            return [
                ProbeResponse(
                    key=probe.key,
                    elapsed=timedelta(0),
                    error_context=ERR_UNKNOWN,
                    exception_text=str(error),
                )
                for probe in probes
            ]
