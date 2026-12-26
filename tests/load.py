"""Bounded read-only smoke load against the local test tenant."""

from concurrent.futures import ThreadPoolExecutor
import time, os, json, statistics
import httpx

with httpx.Client(base_url=os.getenv("APP_URL", "http://api:8000"), timeout=30) as c:
    c.post(
        "/api/login",
        headers={"X-Navigator": "local"},
        json={"key": os.environ["OPERATOR_KEY"]},
    ).raise_for_status()

    def sample(_):
        start = time.monotonic()
        c.get("/api/runs").raise_for_status()
        return (time.monotonic() - start) * 1000

    with ThreadPoolExecutor(4) as pool:
        values = sorted(pool.map(sample, range(40)))
    print(
        json.dumps(
            dict(
                requests=len(values),
                concurrency=4,
                median_ms=statistics.median(values),
                p95_ms=values[37],
            )
        )
    )
