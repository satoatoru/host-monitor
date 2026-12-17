"""Sending messages to a Telegram chat."""

from __future__ import annotations

import logging
from typing import Optional

import aiohttp

log = logging.getLogger(__name__)

TELEGRAM_LIMIT = 4096
CHUNK = 3800  # leaves room for HTML tags that the splitting may duplicate


def split_message(text: str, limit: int = CHUNK) -> list[str]:
    """Cut a long text into parts on line boundaries (a single over-long line is cut hard)."""
    parts, current = [], ""
    for line in text.split("\n"):
        while len(line) > limit:
            if current:
                parts.append(current)
                current = ""
            parts.append(line[:limit])
            line = line[limit:]
        candidate = f"{current}\n{line}" if current else line
        if len(candidate) > limit:
            parts.append(current)
            current = line
        else:
            current = candidate
    if current:
        parts.append(current)
    return parts


class TelegramNotifier:
    def __init__(self, session: aiohttp.ClientSession, token: str, chat_id: str) -> None:
        self._session = session
        self._token = token
        self._chat_id = chat_id

    async def send(self, text: str) -> bool:
        ok = True
        for part in split_message(text):
            ok = await self._send_one(part) and ok
        return ok

    async def _send_one(self, text: str) -> bool:
        url = f"https://api.telegram.org/bot{self._token}/sendMessage"
        payload = {"chat_id": self._chat_id, "text": text, "parse_mode": "HTML",
                   "disable_web_page_preview": True}
        try:
            async with self._session.post(url, json=payload, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                data = await resp.json(content_type=None)
        except Exception as exc:
            # Only the exception type: its text can contain the URL, and the URL contains the token.
            log.error("Telegram request failed (%s)", type(exc).__name__)
            return False
        if not data.get("ok"):
            log.error("Telegram rejected the message: %s", data.get("description", "unknown error"))
            return False
        return True


class ConsoleNotifier:
    """Used when no token is configured: the report only goes to the log."""

    async def send(self, text: str) -> bool:
        return True


def make_notifier(session: aiohttp.ClientSession, token: str, chat_id: str) -> "TelegramNotifier | ConsoleNotifier":
    if token and chat_id:
        return TelegramNotifier(session, token, chat_id)
    log.warning("BOT_TOKEN or CHAT_ID is not set: messages are not sent, results go to the log only")
    return ConsoleNotifier()
