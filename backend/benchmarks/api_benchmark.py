"""Measures API response times under steady concurrent load.

Sends GET requests to a few read endpoints from several concurrent workers for a fixed time
and reports requests per second and latency percentiles. It only reads, so it is safe to run
against the live demo. The load generator shares the machine's CPU with the server, so the
numbers are conservative.

Run inside the backend container:
    docker compose exec -T backend python - --concurrency 20 --seconds 15 < backend/benchmarks/api_benchmark.py
"""
import argparse
import asyncio
import statistics
import time

import httpx

PASSWORD = "seed_password_123"

# label, account, path
ENDPOINTS = [
    ("GET /doctors", "patient2@mediq.dev", "/doctors"),
    ("GET /queue/today", "patient2@mediq.dev", "/queue/today"),
    ("GET /doctors/me/appointments", "dr.sharma@mediq.dev", "/doctors/me/appointments?today=true"),
]


async def run_load(client: httpx.AsyncClient, headers: dict, concurrency: int, seconds: float) -> dict:
    results = {label: [] for label, _, _ in ENDPOINTS}
    deadline = time.perf_counter() + seconds

    async def worker(offset: int) -> None:
        index = offset
        while time.perf_counter() < deadline:
            label, account, path = ENDPOINTS[index % len(ENDPOINTS)]
            index += 1
            start = time.perf_counter()
            response = await client.get(path, headers=headers[account])
            results[label].append(((time.perf_counter() - start) * 1000, response.status_code))

    await asyncio.gather(*(worker(n) for n in range(concurrency)))
    return results


def percentile(ordered: list[float], fraction: float) -> float:
    return ordered[round(fraction * (len(ordered) - 1))]


def report(label: str, samples: list, seconds: float) -> None:
    times = sorted(ms for ms, _ in samples)
    failures = sum(1 for _, status in samples if status != 200)
    print(
        f"{label}: {len(samples) / seconds:.0f} req/s, median {statistics.median(times):.1f} ms, "
        f"p95 {percentile(times, 0.95):.1f} ms, p99 {percentile(times, 0.99):.1f} ms, {failures} non-200"
    )


async def main(base_url: str, concurrency: int, seconds: int) -> None:
    limits = httpx.Limits(max_connections=concurrency)
    async with httpx.AsyncClient(base_url=base_url, timeout=30, limits=limits) as client:
        headers = {}
        for account in {account for _, account, _ in ENDPOINTS}:
            response = await client.post("/auth/login", json={"email": account, "password": PASSWORD})
            response.raise_for_status()
            headers[account] = {"Authorization": f"Bearer {response.json()['access_token']}"}

        await run_load(client, headers, concurrency, 2)  # warm-up, discarded
        results = await run_load(client, headers, concurrency, seconds)

    print(f"{concurrency} concurrent clients, {seconds} seconds")
    everything = []
    for label, samples in results.items():
        report(label, samples, seconds)
        everything.extend(samples)
    report("all endpoints", everything, seconds)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--concurrency", type=int, default=20)
    parser.add_argument("--seconds", type=int, default=15)
    args = parser.parse_args()
    asyncio.run(main(args.base_url, args.concurrency, args.seconds))