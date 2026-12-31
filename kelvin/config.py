"""Process configuration. The CLI and ASGI factory share the same defaults."""

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = ROOT / "sample.json"
DEFAULT_OUTPUT = ROOT / "output"


@dataclass(frozen=True, slots=True)
class Settings:
    input_path: Path = DEFAULT_INPUT
    docs_enabled: bool = True

    @classmethod
    def from_env(cls) -> "Settings":
        docs = os.getenv("KELVIN_DOCS", "true").strip().lower()
        if docs not in {"true", "false"}:
            raise ValueError("KELVIN_DOCS must be true or false.")
        path = os.getenv("KELVIN_INPUT")
        return cls(
            input_path=Path(path).expanduser() if path else DEFAULT_INPUT,
            docs_enabled=docs == "true",
        )
