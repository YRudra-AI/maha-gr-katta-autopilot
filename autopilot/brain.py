"""The channel brain: what has been covered, what was published, and how it performed.

Stored as brain/state.json and committed back to the repo after every run,
so each day's run remembers every earlier one.
"""
import json
from datetime import datetime, timezone
from typing import List

from .config import BRAIN_DIR

STATE_PATH = BRAIN_DIR / "state.json"

EMPTY = {"seen_gr_ids": [], "skipped": [], "videos": [], "runs": []}


def load() -> dict:
    if STATE_PATH.exists():
        with open(STATE_PATH, encoding="utf-8") as f:
            state = json.load(f)
        for key, value in EMPTY.items():
            state.setdefault(key, list(value))
        return state
    return json.loads(json.dumps(EMPTY))


def save(state: dict) -> None:
    BRAIN_DIR.mkdir(parents=True, exist_ok=True)
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
        f.write("\n")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def past_titles(state: dict, limit: int = 60) -> List[str]:
    return [v["title"] for v in state["videos"][-limit:]]


def performance_notes(state: dict, limit: int = 10) -> str:
    """Best and worst videos by views, as plain lines for Claude to learn from."""
    scored = [v for v in state["videos"] if v.get("views") is not None]
    if not scored:
        return "No performance data yet."
    scored.sort(key=lambda v: v["views"], reverse=True)
    best = scored[:limit // 2]
    worst = scored[-(limit // 2):] if len(scored) > limit // 2 else []
    lines = ["Best performing videos:"]
    lines += [f"- {v['views']} views: {v['title']}" for v in best]
    if worst:
        lines.append("Weakest videos:")
        lines += [f"- {v['views']} views: {v['title']}" for v in worst]
    return "\n".join(lines)
