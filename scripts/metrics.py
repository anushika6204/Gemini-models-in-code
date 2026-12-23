"""Summarise traces/*.json into a counts, latency, token and cost table."""
import json
import os
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def summarise(directory: Path) -> list[list[str]]:
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for path in sorted(directory.glob("*.json")):
        run = json.loads(path.read_text(encoding="utf-8"))
        groups[(run["task"], run["mode"])] += run["events"]
    price_in = os.environ.get("PRICE_IN_PER_M")
    price_out = os.environ.get("PRICE_OUT_PER_M")
    rows = [["task", "mode", "calls", "tools", "retries", "avg ms", "tokens", "cost USD"]]
    for (task, mode), events in sorted(groups.items()):
        calls = [e for e in events if e["event"] == "model_call"]
        latency = sum(c["latency_ms"] for c in calls) / len(calls) if calls else 0
        cost = "n/a"
        if price_in and price_out and mode == "live":
            cost = f"{sum((c['prompt_tokens'] or 0) * float(price_in) + (c['output_tokens'] or 0) * float(price_out) for c in calls) / 1e6:.6f}"
        rows.append([task, mode, str(len(calls)),
                     str(sum(e["event"] == "tool_call" for e in events)),
                     str(sum(e["event"] == "retry" for e in events)),
                     f"{latency:.1f}", str(sum(c["total_tokens"] for c in calls)), cost])
    return rows


if __name__ == "__main__":
    for row in summarise(ROOT / "traces"):
        print(" | ".join(f"{cell:<17}" if i < 2 else f"{cell:>8}" for i, cell in enumerate(row)))
