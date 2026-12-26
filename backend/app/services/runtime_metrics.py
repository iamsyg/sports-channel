from threading import Lock


class RuntimeMetrics:
    """Small process-local metrics snapshot for the single-process deployment."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._live_connections = 0
        self._broadcast_count = 0
        self._broadcast_last_ms = 0.0
        self._broadcast_max_ms = 0.0
        self._replay_count = 0
        self._replay_events_total = 0
        self._replay_last_size = 0
        self._simulator_lag_last_ms = 0.0
        self._simulator_lag_max_ms = 0.0
        self._ai_call_count = 0
        self._ai_latency_last_ms = 0.0
        self._ai_latency_max_ms = 0.0

    def set_live_connections(self, count: int) -> None:
        with self._lock:
            self._live_connections = count

    def record_broadcast(self, latency_ms: float) -> None:
        with self._lock:
            self._broadcast_count += 1
            self._broadcast_last_ms = latency_ms
            self._broadcast_max_ms = max(self._broadcast_max_ms, latency_ms)

    def record_replay(self, event_count: int) -> None:
        with self._lock:
            self._replay_count += 1
            self._replay_events_total += event_count
            self._replay_last_size = event_count

    def record_simulator_lag(self, lag_ms: float) -> None:
        with self._lock:
            self._simulator_lag_last_ms = lag_ms
            self._simulator_lag_max_ms = max(self._simulator_lag_max_ms, lag_ms)

    def record_ai_call(self, latency_ms: float) -> None:
        with self._lock:
            self._ai_call_count += 1
            self._ai_latency_last_ms = latency_ms
            self._ai_latency_max_ms = max(self._ai_latency_max_ms, latency_ms)

    def snapshot(self) -> dict[str, int | float]:
        with self._lock:
            return {
                "live_connections": self._live_connections,
                "broadcast_count": self._broadcast_count,
                "broadcast_last_ms": round(self._broadcast_last_ms, 2),
                "broadcast_max_ms": round(self._broadcast_max_ms, 2),
                "replay_count": self._replay_count,
                "replay_events_total": self._replay_events_total,
                "replay_last_size": self._replay_last_size,
                "simulator_lag_last_ms": round(self._simulator_lag_last_ms, 2),
                "simulator_lag_max_ms": round(self._simulator_lag_max_ms, 2),
                "ai_call_count": self._ai_call_count,
                "ai_latency_last_ms": round(self._ai_latency_last_ms, 2),
                "ai_latency_max_ms": round(self._ai_latency_max_ms, 2),
            }


runtime_metrics = RuntimeMetrics()
