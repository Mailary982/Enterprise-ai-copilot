import threading
import time
from dataclasses import dataclass


@dataclass
class RateLimitEntry:
    count: int
    window_start: float


class InMemoryRateLimiter:
    """
    Simple fixed-window in-memory rate limiter.

    This implementation is intended for a single-process
    development/deployment environment.

    For multi-instance production deployment, replace the
    storage implementation with Redis or another shared
    datastore.
    """

    def __init__(
        self,
        max_requests: int,
        window_seconds: int,
    ) -> None:

        if max_requests <= 0:
            raise ValueError(
                "max_requests must be greater than zero."
            )

        if window_seconds <= 0:
            raise ValueError(
                "window_seconds must be greater than zero."
            )

        self.max_requests = max_requests
        self.window_seconds = window_seconds

        self._entries: dict[
            str,
            RateLimitEntry,
        ] = {}

        self._lock = threading.Lock()

    def check(
        self,
        key: str,
    ) -> tuple[bool, int]:

        now = time.monotonic()

        with self._lock:

            entry = self._entries.get(
                key
            )

            if entry is None:
                self._entries[key] = (
                    RateLimitEntry(
                        count=1,
                        window_start=now,
                    )
                )

                return True, self.window_seconds

            elapsed = (
                now
                - entry.window_start
            )

            if elapsed >= self.window_seconds:

                entry.count = 1
                entry.window_start = now

                return True, self.window_seconds

            if (
                entry.count
                >= self.max_requests
            ):

                retry_after = max(
                    1,
                    int(
                        self.window_seconds
                        - elapsed
                    ),
                )

                return False, retry_after

            entry.count += 1

            retry_after = max(
                1,
                int(
                    self.window_seconds
                    - elapsed
                ),
            )

            return True, retry_after

    def reset(self) -> None:

        with self._lock:
            self._entries.clear()