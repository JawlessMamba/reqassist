"""Versioned prompt files (spec §5.5). Prompt text lives only in this folder as <name>.v<N>.md."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

PROMPT_DIR = Path(__file__).resolve().parent
_FILE_RE = re.compile(r"^(?P<name>[a-z_]+)\.v(?P<ver>\d+)\.md$")

# Pin a version here to roll back; otherwise the highest version on disk is used.
PINNED: dict[str, int] = {}


@dataclass(frozen=True)
class Prompt:
    name: str
    version: str  # e.g. "extract.v1"
    text: str

    def render(self, **values: str) -> str:
        out = self.text
        for key, value in values.items():
            out = out.replace("{{" + key + "}}", value)
        missing = re.findall(r"\{\{(\w+)\}\}", out)
        if missing:
            raise KeyError(f"prompt {self.version} is missing values for: {sorted(set(missing))}")
        return out


@lru_cache
def load_prompt(name: str) -> Prompt:
    versions: dict[int, Path] = {}
    for f in PROMPT_DIR.glob(f"{name}.v*.md"):
        m = _FILE_RE.match(f.name)
        if m and m.group("name") == name:
            versions[int(m.group("ver"))] = f
    if not versions:
        raise FileNotFoundError(f"no prompt file for {name!r} in {PROMPT_DIR}")
    ver = PINNED.get(name, max(versions))
    return Prompt(name=name, version=f"{name}.v{ver}", text=versions[ver].read_text(encoding="utf-8").strip())
