"""Per-model token buckets that keep us under the free-tier per-minute limits (spec §2.4).

Each model has its own bucket for tokens/minute and requests/minute. The router asks every
candidate model how long it would have to wait and spills over to the one that is free soonest.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime


@dataclass
class _Bucket:
    capacity: float
    rate: float  # units per second
    level: float = field(default=-1.0)
    updated: float = field(default_factory=time.monotonic)
    paused_until: float = 0.0

    def __post_init__(self) -> None:
        if self.level < 0:
            self.level = self.capacity

    def _refill(self, now: float) -> None:
        self.level = min(self.capacity, self.level + (now - self.updated) * self.rate)
        self.updated = now

    def wait_for(self, amount: float, now: float) -> float:
        self._refill(now)
        amount = min(amount, self.capacity)
        wait = 0.0 if self.level >= amount else (amount - self.level) / self.rate
        return max(wait, self.paused_until - now, 0.0)


class ModelLimiter:
    def __init__(
        self,
        tokens_per_minute: int,
        requests_per_minute: int,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        overrides: dict[str, tuple[int, int]] | None = None,
        output_caps: dict[str, int] | None = None,
    ) -> None:
        self._tpm = tokens_per_minute
        self._rpm = requests_per_minute
        self._overrides = overrides or {}
        # Some models also have an output-tokens-per-minute limit (Groq counts max_tokens against it, and
        # rejects any request whose max_tokens exceeds it). Models not listed have no separate output cap.
        self._output_caps = output_caps or {}
        self._outputs: dict[str, _Bucket] = {}
        self._clock = clock
        self._sleep = sleep
        self._lock = threading.Lock()
        self._tokens: dict[str, _Bucket] = {}
        self._requests: dict[str, _Bucket] = {}
        self._exhausted: dict[str, str] = {}  # model -> UTC day it ran out of daily quota

    def _buckets(self, model: str) -> tuple[_Bucket, _Bucket]:
        if model not in self._tokens:
            now = self._clock()
            tpm, rpm = self._overrides.get(model, (self._tpm, self._rpm))
            self._tokens[model] = _Bucket(tpm, tpm / 60.0, updated=now)
            self._requests[model] = _Bucket(rpm, rpm / 60.0, updated=now)
            if model in self._output_caps:
                cap = self._output_caps[model]
                self._outputs[model] = _Bucket(cap, cap / 60.0, updated=now)
        return self._tokens[model], self._requests[model]

    def can_serve(self, model: str, max_output: int) -> bool:
        """False when the model's output cap is below max_tokens: the provider would reject the request."""
        cap = self._output_caps.get(model)
        return cap is None or max_output <= cap

    def _wait(self, model: str, tokens: int, output: int, now: float) -> float:
        tb, rb = self._buckets(model)
        wait = max(tb.wait_for(min(tokens, tb.capacity), now), rb.wait_for(1, now))
        ob = self._outputs.get(model)
        if ob is not None and output:
            wait = max(wait, ob.wait_for(output, now))
        return wait

    def estimate_wait(self, model: str, tokens: int, output: int = 0) -> float:
        with self._lock:
            return self._wait(model, tokens, output, self._clock())

    def acquire(self, model: str, tokens: int, output: int = 0) -> float:
        """Block until `tokens` (and `output` tokens, for capped models) are available for `model`, then take
        them. Returns seconds waited."""
        waited = 0.0
        while True:
            with self._lock:
                wait = self._wait(model, tokens, output, self._clock())
                if wait <= 0:
                    tb, rb = self._buckets(model)
                    tb.level -= min(tokens, tb.capacity)
                    rb.level -= 1
                    ob = self._outputs.get(model)
                    if ob is not None and output:
                        ob.level -= min(output, ob.capacity)
                    return waited
            step = min(wait, 5.0)
            self._sleep(step)
            waited += step

    def settle(self, model: str, reserved: int, actual: int) -> None:
        """After a call, correct the bucket with the real token count (refund or charge). The output bucket
        is not refunded: the provider charges the requested max_tokens against it."""
        with self._lock:
            tb, _ = self._buckets(model)
            tb.level = min(tb.capacity, tb.level + (min(reserved, tb.capacity) - actual))

    def pause(self, model: str, seconds: float) -> None:
        """Provider said 429: stop using this model for `seconds`."""
        with self._lock:
            tb, _ = self._buckets(model)
            tb.paused_until = max(tb.paused_until, self._clock() + seconds)

    def mark_exhausted(self, model: str) -> None:
        with self._lock:
            self._exhausted[model] = datetime.now(UTC).date().isoformat()

    def is_exhausted(self, model: str) -> bool:
        with self._lock:
            day = self._exhausted.get(model)
            if day is None:
                return False
            if day != datetime.now(UTC).date().isoformat():  # Groq daily limits reset at 00:00 UTC
                del self._exhausted[model]
                return False
            return True
