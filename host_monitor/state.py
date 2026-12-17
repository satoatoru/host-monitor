"""The last known status of every host, kept between runs."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

log = logging.getLogger(__name__)


class StateStore:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def load(self) -> dict[str, dict]:
        if not self.path.exists():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return dict(data.get("hosts", {}))
        except (json.JSONDecodeError, AttributeError, OSError) as exc:
            log.warning("Ignoring unreadable state file %s: %s", self.path, exc)
            return {}

    def save(self, hosts: dict[str, dict]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps({"hosts": hosts}, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)  # a crash mid-write cannot leave half a file
