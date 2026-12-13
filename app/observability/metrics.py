from __future__ import annotations

import threading
from collections import Counter, deque
from typing import Any

from app.config.settings import get_settings


def _percentile(samples: list[float], pct: float) -> float:
    if not samples:
        return 0.0
    ordered = sorted(samples)
    idx = min(len(ordered) - 1, max(0, int(round((pct / 100.0) * (len(ordered) - 1)))))
    return round(ordered[idx], 2)


class MetricsRegistry:
    """In-process operational metrics registry for latency, reliability, tools, and cost."""

    def __init__(self, max_samples: int = 1000) -> None:
        self._lock = threading.Lock()
        self._max_samples = max_samples
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self.requests_total: int = 0
            self.errors_total: int = 0
            self.retries_total: int = 0
            self.requests_by_status: Counter[str] = Counter()
            self.route_counts: Counter[str] = Counter()
            self.tool_calls: Counter[str] = Counter()
            self.tool_failures: Counter[str] = Counter()
            self.request_latencies_ms: deque[float] = deque(maxlen=self._max_samples)
            self.retrieval_latencies_ms: deque[float] = deque(maxlen=self._max_samples)
            self.llm_latencies_ms: deque[float] = deque(maxlen=self._max_samples)
            self.prompt_tokens: int = 0
            self.completion_tokens: int = 0
            self.estimated_cost_usd: float = 0.0

    def record_http_request(self, status_code: int, duration_ms: float) -> None:
        with self._lock:
            self.requests_total += 1
            self.requests_by_status[str(status_code)] += 1
            if status_code >= 500:
                self.errors_total += 1
            self.request_latencies_ms.append(float(duration_ms))

    def record_error(self) -> None:
        with self._lock:
            self.errors_total += 1

    def record_retry(self) -> None:
        with self._lock:
            self.retries_total += 1

    def record_route(self, route: str) -> None:
        with self._lock:
            self.route_counts[route] += 1

    def record_retrieval_latency(self, duration_ms: float) -> None:
        with self._lock:
            self.retrieval_latencies_ms.append(float(duration_ms))

    def record_llm_usage(
        self,
        latency_ms: float,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
    ) -> float:
        settings = get_settings()
        cost = (
            (prompt_tokens / 1_000_000.0) * settings.gemini_input_cost_per_1m
            + (completion_tokens / 1_000_000.0) * settings.gemini_output_cost_per_1m
        )
        with self._lock:
            self.llm_latencies_ms.append(float(latency_ms))
            self.prompt_tokens += max(0, int(prompt_tokens))
            self.completion_tokens += max(0, int(completion_tokens))
            self.estimated_cost_usd += cost
        return cost

    def record_tool_call(self, tool_name: str, status: str) -> None:
        with self._lock:
            self.tool_calls[f"{tool_name}:{status}"] += 1
            if status in {"failed", "denied"}:
                self.tool_failures[tool_name] += 1

    def snapshot(self, cache_stats: dict[str, Any] | None = None) -> dict[str, Any]:
        with self._lock:
            req_samples = list(self.request_latencies_ms)
            ret_samples = list(self.retrieval_latencies_ms)
            llm_samples = list(self.llm_latencies_ms)
            total_tools = sum(self.tool_calls.values())
            failed_tools = sum(self.tool_failures.values())
            error_rate = (
                round(self.errors_total / self.requests_total, 4)
                if self.requests_total > 0
                else 0.0
            )
            tool_failure_rate = (
                round(failed_tools / total_tools, 4) if total_tools > 0 else 0.0
            )

            return {
                "requests": {
                    "total": self.requests_total,
                    "errors_total": self.errors_total,
                    "error_rate": error_rate,
                    "retries_total": self.retries_total,
                    "by_status": dict(self.requests_by_status),
                },
                "latency_ms": {
                    "api_p50": _percentile(req_samples, 50),
                    "api_p95": _percentile(req_samples, 95),
                    "retrieval_p50": _percentile(ret_samples, 50),
                    "retrieval_p95": _percentile(ret_samples, 95),
                    "llm_p50": _percentile(llm_samples, 50),
                    "llm_p95": _percentile(llm_samples, 95),
                },
                "agent": {
                    "routes": dict(self.route_counts),
                    "tool_calls": dict(self.tool_calls),
                    "tool_failures": dict(self.tool_failures),
                    "tool_failure_rate": tool_failure_rate,
                },
                "tokens_and_cost": {
                    "prompt_tokens": self.prompt_tokens,
                    "completion_tokens": self.completion_tokens,
                    "total_tokens": self.prompt_tokens + self.completion_tokens,
                    "estimated_cost_usd": round(self.estimated_cost_usd, 6),
                },
                "cache": cache_stats or {},
            }

    def to_prometheus(self) -> str:
        snap = self.snapshot()
        lines = [
            "# HELP copilot_requests_total Total HTTP requests handled.",
            "# TYPE copilot_requests_total counter",
            f"copilot_requests_total {snap['requests']['total']}",
            "# HELP copilot_errors_total Total 5xx/unhandled errors.",
            "# TYPE copilot_errors_total counter",
            f"copilot_errors_total {snap['requests']['errors_total']}",
            "# HELP copilot_api_latency_p95_ms P95 API latency in ms.",
            "# TYPE copilot_api_latency_p95_ms gauge",
            f"copilot_api_latency_p95_ms {snap['latency_ms']['api_p95']}",
            "# HELP copilot_retrieval_latency_p95_ms P95 retrieval latency in ms.",
            "# TYPE copilot_retrieval_latency_p95_ms gauge",
            f"copilot_retrieval_latency_p95_ms {snap['latency_ms']['retrieval_p95']}",
            "# HELP copilot_llm_latency_p95_ms P95 LLM latency in ms.",
            "# TYPE copilot_llm_latency_p95_ms gauge",
            f"copilot_llm_latency_p95_ms {snap['latency_ms']['llm_p95']}",
            "# HELP copilot_tokens_total Total LLM tokens processed.",
            "# TYPE copilot_tokens_total counter",
            f"copilot_tokens_total {snap['tokens_and_cost']['total_tokens']}",
            "# HELP copilot_estimated_cost_usd Cumulative estimated LLM cost in USD.",
            "# TYPE copilot_estimated_cost_usd counter",
            f"copilot_estimated_cost_usd {snap['tokens_and_cost']['estimated_cost_usd']}",
        ]
        return "\n".join(lines) + "\n"


_metrics_registry = MetricsRegistry()


def get_metrics_registry() -> MetricsRegistry:
    return _metrics_registry
