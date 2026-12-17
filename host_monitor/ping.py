"""Running the system `ping` and reading its output.

The summary line of `ping` is translated by the operating system ("Packets: Sent = 4",
"Пакетов: отправлено = 4", ...), so it is not used. Instead the replies themselves are counted:
a reply line carries `ttl=`/`hlim=` or `time=`/`время=` in any language, and failures such as
"Destination host unreachable" carry neither.
"""

from __future__ import annotations

import asyncio
import platform
import re
from dataclasses import dataclass
from typing import Optional

_REPLY_MARKER = re.compile(r"\b(?:ttl|hlim)\s*[=:]", re.IGNORECASE)
_TIME = re.compile(r"(?:time|время)\s*([=<])\s*(\d+(?:[.,]\d+)?)\s*(?:ms|мс)", re.IGNORECASE)


@dataclass(frozen=True)
class PingResult:
    sent: int
    received: int
    rtt_ms: Optional[float] = None
    error: Optional[str] = None

    @property
    def loss_percent(self) -> float:
        if self.sent <= 0:
            return 100.0
        return round((self.sent - min(self.received, self.sent)) / self.sent * 100, 1)


def build_command(host: str, count: int, timeout_s: int, system: str | None = None) -> list[str]:
    """Windows, macOS and Linux disagree on the flags and on the unit of the timeout."""
    system = system or platform.system()
    if system == "Windows":
        return ["ping", "-n", str(count), "-w", str(timeout_s * 1000), host]
    if system == "Darwin":
        return ["ping", "-c", str(count), "-W", str(timeout_s * 1000), host]
    return ["ping", "-c", str(count), "-W", str(timeout_s), host]


def parse_ping_output(text: str, sent: int) -> PingResult:
    received = 0
    rtts: list[float] = []
    for line in text.splitlines():
        time_match = _TIME.search(line)
        if not (_REPLY_MARKER.search(line) or time_match):
            continue
        received += 1
        if time_match:
            value = float(time_match.group(2).replace(",", "."))
            rtts.append(value)  # "time<1ms" is reported as 1
    rtt = round(sum(rtts) / len(rtts), 1) if rtts else None
    return PingResult(sent=sent, received=min(received, sent), rtt_ms=rtt)


def decode_output(data: bytes, system: str | None = None) -> str:
    """Windows prints in the console's OEM code page (cp866 on a Russian system)."""
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        codepage = "cp866" if (system or platform.system()) == "Windows" else "latin-1"
        return data.decode(codepage, errors="replace")


async def run_ping(host: str, count: int = 4, timeout_s: int = 5) -> PingResult:
    command = build_command(host, count, timeout_s)
    # Never wait longer than every probe timing out, plus a margin for starting the process.
    overall = count * (timeout_s + 1) + 5
    try:
        process = await asyncio.create_subprocess_exec(
            *command, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
    except FileNotFoundError:
        return PingResult(count, 0, error="ping command not found")
    except OSError as exc:
        return PingResult(count, 0, error=str(exc))

    try:
        stdout, _ = await asyncio.wait_for(process.communicate(), timeout=overall)
    except asyncio.TimeoutError:
        process.kill()
        await process.wait()
        return PingResult(count, 0, error="ping timed out")
    return parse_ping_output(decode_output(stdout), count)
