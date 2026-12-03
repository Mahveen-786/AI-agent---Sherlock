"""Usage: python bench/smoke.py <engine> <port>"""
import sys

from sherlock_project.engines import get_engine
from sherlock_project.engines.base import ProbeRequest

engine, port = sys.argv[1], sys.argv[2]
UA = {"User-Agent": "test"}
b = f"http://127.0.0.1:{port}"
probes = [
    ProbeRequest("head-alice", "HEAD", f"{b}/status/S/alice", UA, True, 10),
    ProbeRequest("msg-alice", "GET", f"{b}/message/S/alice", UA, True, 10),
    ProbeRequest("redir-alice", "GET", f"{b}/redirect/S/alice", UA, False, 10),
    ProbeRequest("redir-bob", "GET", f"{b}/redirect/S/bob", UA, False, 10),
    ProbeRequest("refused", "GET", "http://127.0.0.1:9/x", UA, True, 3),
]
for r in get_engine(engine).run(probes):
    print(r.key, r.status_code, r.error_context, repr(r.text[:25]))
