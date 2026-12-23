"""Step 2: structured JSON traces for every model and tool call."""
from __future__ import annotations

import json
import re
import time
import uuid
from pathlib import Path
from typing import Any

SECRET = re.compile(r"AIza[0-9A-Za-z_\-]{20,}|AQ\.[0-9A-Za-z_\-]{20,}")


def redact(text: str) -> str:
    """Remove anything that looks like a Google API key."""
    return SECRET.sub("[REDACTED]", text)


class Tracer:
    """Collects events and rewrites one JSON file per run."""

    def __init__(self, task: str, mode: str = "live",
                 directory: Path | str = "traces", echo: bool = True) -> None:
        self.task, self.mode, self.echo = task, mode, echo
        self.run_id = uuid.uuid4().hex[:8]
        self.path = Path(directory) / f"{task}-{mode}-{self.run_id}.json"
        self.events: list[dict[str, Any]] = []

    def log(self, event: str, **fields: Any) -> None:
        record = {"ts": round(time.time(), 3), "event": event, **fields}
        clean = json.loads(redact(json.dumps(record, default=str)))
        self.events.append(clean)
        if self.echo:
            detail = " ".join(f"{k}={v}" for k, v in clean.items()
                              if k not in ("ts", "event"))
            print(f"[{self.mode}] {event} {detail}")
        self._flush()

    def _flush(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        body = {"run_id": self.run_id, "task": self.task,
                "mode": self.mode, "events": self.events}
        self.path.write_text(json.dumps(body, indent=2), encoding="utf-8")
