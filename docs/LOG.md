# Project log
- Baseline: pytest -m "not online" -> 14 passed, 975 deselected, 0 failed
- Python 3.14.4, Sherlock 0.16.2, confirmed requests-futures in use
- Researcher verdict: two engines (aiohttp + httpx) feasible behind one interface. Decision: option A, build both.
- Review check: git status after researcher showed only docs/SPEC.md as new (claim verified).
- Unconfirmed in spec: thread-pool class inside requests-futures, requests behavior with json=None, shared cookie jar race.
- Start time: (write it here)
- Solo estimate: (write it here)
