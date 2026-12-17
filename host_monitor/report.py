"""Text of the Telegram messages (HTML parse mode)."""

from __future__ import annotations

import html
from datetime import datetime
from typing import Sequence

from .monitor import HostResult
from .status import Status


def format_report(number: int, results: Sequence[HostResult], when: datetime, interval_s: int) -> str:
    total = len(results)
    ok = sum(r.status is Status.OK for r in results)
    down = sum(r.status is Status.DOWN for r in results)
    trouble = total - ok - down

    lines = [
        f"<b>Отчёт мониторинга #{number}</b>",
        f"<i>{when:%Y-%m-%d %H:%M:%S}</i>",
        "",
        f"✅ В порядке: {ok}/{total}",
        f"⚠️ Проблемы: {trouble}/{total}",
        f"🔴 Недоступно: {down}/{total}",
        "",
    ]
    # Worst first, so the problems are at the top of a long list.
    order = {Status.DOWN: 0, Status.PROBLEM: 1, Status.WARNING: 2, Status.OK: 3}
    for r in sorted(results, key=lambda r: (order[r.status], r.host.address)):
        rtt = f", {r.ping.rtt_ms:.0f} мс" if r.ping.rtt_ms is not None else ""
        note = ""
        if r.previous is not None and r.previous is not r.status:
            note = f"  <i>(было: {r.previous.label})</i>"
        lines.append(
            f"{r.status.emoji} {html.escape(r.host.title)}: потери {r.ping.loss_percent:.0f}%{rtt}{note}"
        )
    lines += ["", f"<pre>Следующая проверка через {_minutes(interval_s)}</pre>"]
    return "\n".join(lines)


def _minutes(seconds: int) -> str:
    if seconds % 3600 == 0:
        return f"{seconds // 3600} ч"
    if seconds % 60 == 0:
        return f"{seconds // 60} мин"
    return f"{seconds} с"
