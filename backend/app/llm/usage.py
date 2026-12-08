"""Thread-safe usage accumulator for one analysis run (tokens, calls, models, schema validity)."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field


@dataclass
class RunUsage:
    tokens_in: int = 0
    tokens_out: int = 0
    llm_calls: int = 0
    models: list[str] = field(default_factory=list)
    providers: list[str] = field(default_factory=list)
    prompt_versions: dict[str, str] = field(default_factory=dict)
    valid_first_try: int = 0
    repaired: int = 0
    invalid: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def record_call(self, provider: str, model: str, tokens_in: int, tokens_out: int) -> None:
        with self._lock:
            self.llm_calls += 1
            self.tokens_in += tokens_in
            self.tokens_out += tokens_out
            if model not in self.models:
                self.models.append(model)
            if provider not in self.providers:
                self.providers.append(provider)

    def record_prompt(self, name: str, version: str) -> None:
        with self._lock:
            self.prompt_versions[name] = version

    def record_validation(self, outcome: str) -> None:
        with self._lock:
            if outcome == "valid":
                self.valid_first_try += 1
            elif outcome == "repaired":
                self.repaired += 1
            else:
                self.invalid += 1
