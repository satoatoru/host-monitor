"""The checking loop."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Awaitable, Callable, Optional, Sequence

from .config import Settings
from .hosts import Host
from .ping import PingResult, run_ping
from .state import StateStore
from .status import Status, classify

log = logging.getLogger(__name__)

PingFn = Callable[[str, int, int], Awaitable[PingResult]]
SendFn = Callable[[str], Awaitable[bool]]


@dataclass(frozen=True)
class HostResult:
    host: Host
    ping: PingResult
    status: Status
    previous: Optional[Status]  # None: never checked before

    @property
    def changed(self) -> bool:
        return self.previous is None or self.previous is not self.status


async def check_hosts(
    hosts: Sequence[Host],
    settings: Settings,
    previous: dict[str, dict],
    ping: PingFn = run_ping,
) -> list[HostResult]:
    gate = asyncio.Semaphore(settings.max_parallel)

    async def one(host: Host) -> HostResult:
        async with gate:
            result = await ping(host.address, settings.ping_count, settings.ping_timeout_s)
        status = classify(result.loss_percent, settings.loss_warn_percent)
        old = previous.get(host.address, {}).get("status")
        return HostResult(host, result, status, Status(old) if old else None)

    return list(await asyncio.gather(*(one(h) for h in hosts)))


def should_notify(results: Sequence[HostResult], mode: str) -> bool:
    return mode == "always" or any(r.changed for r in results)


class Monitor:
    def __init__(self, settings: Settings, hosts: Sequence[Host], store: StateStore,
                 send: SendFn, ping: PingFn = run_ping) -> None:
        self.settings = settings
        self.hosts = list(hosts)
        self.store = store
        self._send = send
        self._ping = ping
        self.cycle = 0

    async def run_cycle(self) -> list[HostResult]:
        from .report import format_report  # report imports HostResult from here

        self.cycle += 1
        state = self.store.load()
        results = await check_hosts(self.hosts, self.settings, state, self._ping)

        now = datetime.now(timezone.utc)
        for r in results:
            state[r.host.address] = {
                "status": r.status.value, "loss": r.ping.loss_percent,
                "checked": now.isoformat(timespec="seconds"),
            }
            suffix = f" ({r.ping.error})" if r.ping.error else ""
            log.info("%s %s: loss %.0f%%%s", r.status.emoji, r.host.title, r.ping.loss_percent, suffix)
        self.store.save(state)

        if should_notify(results, self.settings.notify):
            await self._send(format_report(self.cycle, results, datetime.now(), self.settings.interval_seconds))
        return results

    async def run_forever(self) -> None:
        log.info("Watching %d hosts every %d s (notify: %s)", len(self.hosts),
                 self.settings.interval_seconds, self.settings.notify)
        try:
            while True:
                started = asyncio.get_running_loop().time()
                await self.run_cycle()
                # Sleep for what is left of the interval, so the checks do not drift.
                spent = asyncio.get_running_loop().time() - started
                await asyncio.sleep(max(self.settings.interval_seconds - spent, 1))
        except asyncio.CancelledError:
            await self._send("<b>Мониторинг остановлен</b>")
            raise
        except Exception as exc:
            log.exception("The monitor crashed")
            await self._send(f"<b>Мониторинг упал:</b> {type(exc).__name__}")
            raise
