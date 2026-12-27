"""Kavach keys. Each developer or product gets one, so the log can say whose agent did what."""

import json
import os
import secrets
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

PREFIX = "kv_"
# A host's settings page is the only place to put a key where the disk is wiped at each start.
GIVEN = "KAVACH_SERVER_KEY"


class Keys:
    """Only a hash is stored, so the file can't be used to get in."""

    def __init__(self, path: str | Path = "data/keys.json"):
        self.path = Path(path)

    def all(self) -> dict[str, dict]:
        # Read each time, so a removed key stops working at once.
        return json.loads(self.path.read_text("utf-8")) if self.path.exists() else {}

    def add(self, name: str) -> str:
        keys = self.all()
        if any(k["name"] == name for k in keys.values()):
            raise ValueError(f"There is already a key called {name}.")
        key = PREFIX + secrets.token_urlsafe(24)
        now = datetime.now(UTC).isoformat(timespec="seconds")
        self._save({**keys, _hash(key): {"name": name, "created": now}})
        return key

    def remove(self, name: str) -> bool:
        keys = self.all()
        kept = {h: k for h, k in keys.items() if k["name"] != name}
        self._save(kept)
        return len(kept) < len(keys)

    def needed(self) -> bool:
        return bool(os.environ.get(GIVEN) or self.all())

    @staticmethod
    def is_one(key: str) -> bool:
        """Whether this is a key for Kavach, and not one for a provider."""
        given = os.environ.get(GIVEN, "")
        same = bool(given) and secrets.compare_digest(key.encode(), given.encode())
        return same or key.startswith(PREFIX)

    def owner(self, key: str) -> str | None:
        given = os.environ.get(GIVEN, "")
        if given and secrets.compare_digest(key.encode(), given.encode()):
            return "server"
        return self.all().get(_hash(key), {}).get("name")

    def _save(self, keys: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(keys, indent=1) + "\n", encoding="utf-8")


def _hash(key: str) -> str:
    return sha256(key.encode()).hexdigest()
