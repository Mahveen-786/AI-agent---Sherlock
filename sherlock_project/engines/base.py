"""Shared contract for HTTP engines. Only the lead edits this file."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any, Optional, Protocol, Sequence

ERR_HTTP = "HTTP Error"
ERR_PROXY = "Proxy Error"
ERR_CONNECT = "Error Connecting"
ERR_TIMEOUT = "Timeout Error"
ERR_UNKNOWN = "Unknown Error"
ERR_ENCODING = "Encoding Error"


@dataclass(frozen=True)
class ProbeRequest:
    key: str
    method: str
    url: str
    headers: dict
    allow_redirects: bool
    timeout: float
    json: Any = None


@dataclass
class ProbeResponse:
    key: str
    status_code: Optional[int] = None
    text: str = ""
    elapsed: Optional[timedelta] = None
    error_context: Optional[str] = None
    exception_text: Optional[str] = None


class Engine(Protocol):
    name: str

    def run(
        self,
        probes: Sequence[ProbeRequest],
        *,
        proxy: Optional[str] = None,
        max_workers: int = 20,
    ) -> list[ProbeResponse]: ...
