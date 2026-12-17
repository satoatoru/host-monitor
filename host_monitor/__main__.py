import asyncio
import logging
import sys

import aiohttp
from dotenv import load_dotenv

from .config import load_settings
from .hosts import HostsError, load_hosts
from .monitor import Monitor
from .notifier import make_notifier
from .state import StateStore


async def run() -> None:
    settings = load_settings()
    handlers = [logging.StreamHandler(sys.stdout)]
    if settings.log_file:
        handlers.append(logging.FileHandler(settings.log_file, encoding="utf-8"))
    logging.basicConfig(level=logging.INFO, handlers=handlers,
                        format="%(asctime)s [%(levelname)s] %(message)s")
    try:
        hosts = load_hosts(settings.hosts_file)
    except HostsError as exc:
        raise SystemExit(str(exc))

    async with aiohttp.ClientSession() as session:
        notifier = make_notifier(session, settings.bot_token, settings.chat_id)
        monitor = Monitor(settings, hosts, StateStore(settings.state_file), notifier.send)
        await monitor.run_forever()


def main() -> None:
    load_dotenv()
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
