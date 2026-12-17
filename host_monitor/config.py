"""Settings, read from environment variables (see .env.example)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class Settings:
    bot_token: str
    chat_id: str
    hosts_file: Path
    state_file: Path
    log_file: Optional[Path]
    interval_seconds: int
    ping_count: int
    ping_timeout_s: int
    max_parallel: int
    loss_warn_percent: float
    notify: str  # "always": a report every cycle; "changes": only when some status changed

    @property
    def telegram_enabled(self) -> bool:
        return bool(self.bot_token and self.chat_id)


def _number(name: str, default: float, minimum: float, cast=int):
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = cast(raw)
    except ValueError:
        raise SystemExit(f"{name} must be a number, got {raw!r}.")
    if value < minimum:
        raise SystemExit(f"{name} must be at least {minimum}, got {value}.")
    return value


def load_settings() -> Settings:
    notify = os.environ.get("NOTIFY", "always").strip().lower()
    if notify not in ("always", "changes"):
        raise SystemExit("NOTIFY must be 'always' or 'changes'.")
    log_file = os.environ.get("LOG_FILE", "monitor.log").strip()
    return Settings(
        bot_token=os.environ.get("BOT_TOKEN", "").strip(),
        chat_id=os.environ.get("CHAT_ID", "").strip(),
        hosts_file=Path(os.environ.get("HOSTS_FILE", "hosts.txt")),
        state_file=Path(os.environ.get("STATE_FILE", "state.json")),
        log_file=Path(log_file) if log_file else None,
        interval_seconds=_number("INTERVAL_SECONDS", 3600, 10),
        ping_count=_number("PING_COUNT", 4, 1),
        ping_timeout_s=_number("PING_TIMEOUT_SECONDS", 5, 1),
        max_parallel=_number("MAX_PARALLEL", 20, 1),
        loss_warn_percent=_number("LOSS_WARN_PERCENT", 10.0, 0, cast=float),
        notify=notify,
    )
