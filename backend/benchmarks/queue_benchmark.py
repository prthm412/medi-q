"""Measures how fast a patient's check-in reaches doctors' WebSockets.

Each run resets the demo data, checks in patient2, and records when the message arrives at
every open doctor socket. With --clients 1 this is the plain update latency. With more
clients it shows how delivery to many open connections behaves.

Needs DEMO_MODE=true. It resets the demo data many times, so do not run it while people use the demo.

Run inside the backend container:
    docker compose exec -T backend python - --runs 30 --clients 1 < backend/benchmarks/queue_benchmark.py
"""
import argparse
import asyncio
import statistics
import time

import httpx
import websockets

PASSWORD = "seed_password_123"
BATCH = 20  # sockets opened at once, so the database connection pool is not flooded


def login(client: httpx.Client, email: str) -> dict:
    response = client.post("/auth/login", json={"email": email, "password": PASSWORD})
    response.raise_for_status()
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def receive_first(socket) -> float:
    await socket.recv()
    return time.perf_counter()


async def drain(socket) -> None:
    try:
        while True:
            await asyncio.wait_for(socket.recv(), timeout=0.3)
    except asyncio.TimeoutError:
        pass


def summarize(label: str, values: list[float]) -> None:
    ordered = sorted(values)
    p95 = ordered[round(0.95 * (len(ordered) - 1))]
    print(f"{label}: median {statistics.median(ordered):.1f} ms, p95 {p95:.1f} ms, max {ordered[-1]:.1f} ms")


async def run(base_url: str, runs: int, clients: int, hold: int) -> None:
    ws_url = base_url.replace("http", "ws", 1)
    with httpx.Client(base_url=base_url, timeout=60) as http:
        admin = login(http, "admin@mediq.dev")
        doctor = login(http, "dr.sharma@mediq.dev")
        patient = login(http, "patient2@mediq.dev")

        http.post("/demo/reset", headers=admin).raise_for_status()
        doctor_id = http.get("/queue/today", headers=patient).json()["doctor_id"]
        token = doctor["Authorization"].split(" ")[1]
        url = f"{ws_url}/ws/queue/{doctor_id}?token={token}"

        sockets = []
        while len(sockets) < clients:
            size = min(BATCH, clients - len(sockets))
            sockets.extend(await asyncio.gather(*(websockets.connect(url) for _ in range(size))))
        print(f"{len(sockets)} doctor sockets open")
        if hold:
            print(f"Holding {hold} seconds: sample memory and database connections now")
            await asyncio.sleep(hold)

        request, first, last = [], [], []
        for number in range(runs + 1):  # run 0 is a warm-up and is not counted
            http.post("/demo/reset", headers=admin).raise_for_status()
            visit = http.get("/queue/today", headers=patient).json()
            await asyncio.gather(*(drain(s) for s in sockets))

            receivers = [asyncio.create_task(receive_first(s)) for s in sockets]
            start = time.perf_counter()
            response = await asyncio.to_thread(
                http.post, "/queue/checkin", json={"appointment_id": visit["appointment_id"]}, headers=patient
            )
            responded = time.perf_counter()
            response.raise_for_status()
            arrivals = await asyncio.wait_for(asyncio.gather(*receivers), timeout=10)
            if number == 0:
                continue
            request.append((responded - start) * 1000)
            first.append((min(arrivals) - start) * 1000)
            last.append((max(arrivals) - start) * 1000)

        await asyncio.gather(*(s.close() for s in sockets))

    print(f"{runs} runs, {clients} sockets")
    summarize("check-in request answered", request)
    summarize("first socket received", first)
    summarize("last socket received", last)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--runs", type=int, default=30)
    parser.add_argument("--clients", type=int, default=1)
    parser.add_argument("--hold", type=int, default=0, help="seconds to keep the sockets open before measuring")
    args = parser.parse_args()
    asyncio.run(run(args.base_url, args.runs, args.clients, args.hold))