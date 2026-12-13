from __future__ import annotations

import contextvars
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any

_trace_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("trace_id", default="")


def get_current_trace_id() -> str:
    value = _trace_id_var.get()
    return value or str(uuid.uuid4())


def set_current_trace_id(trace_id: str) -> contextvars.Token[str]:
    return _trace_id_var.set(trace_id)


def reset_current_trace_id(token: contextvars.Token[str]) -> None:
    _trace_id_var.reset(token)


@dataclass
class TraceSpan:
    name: str
    duration_ms: float
    status: str = "ok"
    attributes: dict[str, Any] = field(default_factory=dict)


class RequestTrace:
    """Lightweight per-request span tracer across API, agent, retrieval, and tools."""

    def __init__(self, trace_id: str | None = None) -> None:
        self.trace_id = trace_id or get_current_trace_id()
        self.spans: list[TraceSpan] = []

    @contextmanager
    def span(self, name: str, **attributes: Any) -> Iterator[dict[str, Any]]:
        start = time.perf_counter()
        attrs = dict(attributes)
        status = "ok"
        try:
            yield attrs
        except Exception:
            status = "error"
            raise
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
            self.spans.append(
                TraceSpan(
                    name=name,
                    duration_ms=duration_ms,
                    status=status,
                    attributes=attrs,
                )
            )

    def to_list(self) -> list[dict[str, Any]]:
        return [
            {
                "name": s.name,
                "duration_ms": s.duration_ms,
                "status": s.status,
                "attributes": s.attributes,
            }
            for s in self.spans
        ]
