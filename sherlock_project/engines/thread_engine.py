from __future__ import annotations

from typing import Optional, Sequence

import requests
from requests_futures.sessions import FuturesSession

from .base import (ERR_CONNECT, ERR_ENCODING, ERR_HTTP, ERR_PROXY,
                   ERR_TIMEOUT, ERR_UNKNOWN, ProbeRequest, ProbeResponse)


def _collect(key, future) -> ProbeResponse:
    out = ProbeResponse(key=key)
    try:
        r = future.result()
    except requests.exceptions.HTTPError as e:
        out.error_context, out.exception_text = ERR_HTTP, str(e)
    except requests.exceptions.ProxyError as e:
        out.error_context, out.exception_text = ERR_PROXY, str(e)
    except requests.exceptions.ConnectionError as e:
        out.error_context, out.exception_text = ERR_CONNECT, str(e)
    except requests.exceptions.Timeout as e:
        out.error_context, out.exception_text = ERR_TIMEOUT, str(e)
    except requests.exceptions.RequestException as e:
        out.error_context, out.exception_text = ERR_UNKNOWN, str(e)
    except UnicodeError as e:
        out.error_context, out.exception_text = ERR_ENCODING, str(e)
    except Exception as e:
        out.error_context, out.exception_text = ERR_UNKNOWN, str(e)
    else:
        out.status_code = r.status_code
        out.elapsed = r.elapsed
        try:
            out.text = r.text
        except Exception:
            out.text = ""
    return out


class ThreadEngine:
    name = "threads"

    def run(self, probes: Sequence[ProbeRequest], *,
            proxy: Optional[str] = None, max_workers: int = 20):
        if not probes:
            return []
        workers = max(1, min(max_workers, len(probes)))
        session = FuturesSession(max_workers=workers)
        pending = []
        for p in probes:
            kwargs = dict(headers=p.headers, allow_redirects=p.allow_redirects,
                          timeout=p.timeout, json=p.json)
            if proxy is not None:
                kwargs["proxies"] = {"http": proxy, "https": proxy}
            pending.append((p.key, session.request(p.method, p.url, **kwargs)))
        results = [_collect(key, fut) for key, fut in pending]
        session.close()
        return results
