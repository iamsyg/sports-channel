"""Evaluate live replay and fan-out with concurrent read-only WebSocket clients.

Example: python scripts/evaluate_live_50.py --base-url https://example.test --match-id UUID
"""

import argparse
import asyncio
import json
import statistics
import time
from collections import defaultdict
from urllib.parse import urlencode, urlparse, urlunparse

import httpx
import websockets


def websocket_url(base_url: str, match_id: str, since: int) -> str:
    parsed = urlparse(base_url)
    scheme = "wss" if parsed.scheme == "https" else "ws"
    return urlunparse(
        (scheme, parsed.netloc, "/ws", "", urlencode({"matchId": match_id, "since": since}), "")
    )


async def run(
    base_url: str, match_id: str, clients: int, duration: float, replay_count: int
) -> int:
    async with httpx.AsyncClient(base_url=base_url, timeout=10) as http:
        response = await http.get(f"/api/matches/{match_id}/balls", params={"since": 0})
        response.raise_for_status()
        stored = response.json()["balls"]
    latest_seq = max((ball["seq"] for ball in stored), default=0)
    since = max(0, latest_seq - replay_count)
    expected_replay = set(range(since + 1, latest_seq + 1))
    url = websocket_url(base_url, match_id, since)
    observed: list[set[int]] = [set() for _ in range(clients)]
    replay_seen: list[set[int]] = [set() for _ in range(clients)]
    arrivals: dict[int, list[float]] = defaultdict(list)
    connected = asyncio.Event()
    ready = 0
    failures: list[str] = []
    started = time.perf_counter()

    async def consume(index: int) -> None:
        nonlocal ready
        try:
            async with websockets.connect(url, open_timeout=10, max_queue=1024) as socket:
                ready += 1
                if ready == clients:
                    connected.set()
                async for raw in socket:
                    event = json.loads(raw)
                    if event.get("type") != "ball" or not isinstance(event.get("seq"), int):
                        continue
                    seq = event["seq"]
                    observed[index].add(seq)
                    if seq in expected_replay:
                        replay_seen[index].add(seq)
                    else:
                        arrivals[seq].append(time.perf_counter())
        except Exception as exc:  # report connection and protocol failures per client
            failures.append(f"client {index + 1}: {type(exc).__name__}: {exc}")

    tasks = [asyncio.create_task(consume(index)) for index in range(clients)]
    try:
        await asyncio.wait_for(connected.wait(), timeout=15)
        # Wait for the bounded replay to arrive before beginning the live observation window.
        replay_deadline = time.perf_counter() + 10
        while time.perf_counter() < replay_deadline and any(
            received != expected_replay for received in replay_seen
        ):
            await asyncio.sleep(0.05)
        await asyncio.sleep(duration)
    except TimeoutError:
        failures.append("not all clients connected within 15 seconds")
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async with httpx.AsyncClient(base_url=base_url, timeout=10) as http:
        final_response = await http.get(
            f"/api/matches/{match_id}/balls", params={"since": latest_seq}
        )
        final_response.raise_for_status()
        expected_live = {ball["seq"] for ball in final_response.json()["balls"]}
    missing_replay = sum(received != expected_replay for received in replay_seen)
    delivery_sets = [seqs - expected_replay for seqs in observed]
    missing_deliveries = sum(len(expected_live - seqs) for seqs in delivery_sets)
    fanout_ms = [
        (max(times) - min(times)) * 1000
        for seq, times in arrivals.items()
        if seq in expected_live and len(times) > 1
    ]
    print(f"clients requested/connected: {clients}/{ready}")
    print(f"latest persisted sequence: {latest_seq}; replay cursor: {since}")
    print(f"clients with incomplete replay: {missing_replay}")
    print(
        f"persisted live sequences: {len(expected_live)}; "
        f"missing client deliveries: {missing_deliveries}"
    )
    print(
        "per-ball fan-out spread ms: "
        + (
            f"median={statistics.median(fanout_ms):.2f}, max={max(fanout_ms):.2f}"
            if fanout_ms
            else "no live balls observed"
        )
    )
    print(f"evaluation duration seconds: {time.perf_counter() - started:.2f}")
    for failure in failures[:10]:
        print(f"failure: {failure}")
    return 1 if ready != clients or missing_replay or missing_deliveries or failures else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True, help="Deployed HTTP(S) origin")
    parser.add_argument("--match-id", required=True)
    parser.add_argument("--clients", type=int, default=50)
    parser.add_argument("--duration", type=float, default=30)
    parser.add_argument("--replay-count", type=int, default=5)
    args = parser.parse_args()
    if args.clients < 1 or args.duration <= 0 or args.replay_count < 0:
        parser.error("clients and duration must be positive; replay-count cannot be negative")
    return asyncio.run(
        run(
            args.base_url.rstrip("/"), args.match_id, args.clients, args.duration, args.replay_count
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
