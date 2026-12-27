import json
import threading
from collections import deque
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

from .guard import Review
from .policy import Policy

_START = "0" * 64


class AuditLog:
    """Append-only JSON lines. Each line holds the hash of the one before, so edits show up.

    Message text is never written, only which rules fired and how many values were masked.
    """

    # shortcut: one writer process per file, move to a database table to run several workers

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        lines = self.path.read_text(encoding="utf-8").splitlines() if self.path.exists() else []
        self._last = sha256(lines[-1].encode()).hexdigest() if lines else _START
        self.count = len(lines)
        self._notable = deque(filter(_notable, map(json.loads, lines)), maxlen=100)

    def notable(self) -> list[dict]:
        """The newest lines where Kavach or a person did something."""
        return list(self._notable)[::-1]

    def write(self, request_id: str, policy: Policy, review: Review, guard_ms: float) -> None:
        entry = {
            "time": datetime.now(UTC).isoformat(timespec="milliseconds"),
            "request_id": request_id,
            "policy": f"{policy.name}@{policy.version}",
            "agent": "app",
            "model": review.body["model"],
            "action": review.action,
            "rules": [{"id": r.id, "clauses": r.clauses} for r in review.fired],
            "tools": [
                {"name": t.name, "decision": t.decision, "reason": t.reason} for t in review.tools
            ],
            "masked": review.vault.counts(),
            "reply_masked": review.reply_masked,
            "guard_ms": round(guard_ms, 2),
        }
        self.append(entry)

    def append(self, entry: dict) -> None:
        with self._lock:
            entry = {**entry, "previous": self._last}
            line = json.dumps(entry, ensure_ascii=False)
            with self.path.open("a", encoding="utf-8") as file:
                file.write(line + "\n")
            self._last = sha256(line.encode()).hexdigest()
            if _notable(entry):
                self._notable.append(entry)
            self.count += 1


def _notable(entry: dict) -> bool:
    return entry["action"] != "allow" or any(t.get("by_you") for t in entry.get("tools", []))


def verify(path: str | Path) -> int | None:
    """Return the number of the first line that breaks the chain, or None if it is intact."""
    expected = _START
    for number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if json.loads(line)["previous"] != expected:
            return number
        expected = sha256(line.encode()).hexdigest()
    return None
