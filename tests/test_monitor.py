import asyncio
from datetime import datetime

import pytest

from host_monitor.hosts import Host
from host_monitor.monitor import Monitor, check_hosts, should_notify
from host_monitor.notifier import split_message
from host_monitor.ping import PingResult
from host_monitor.report import format_report
from host_monitor.state import StateStore
from host_monitor.status import Status

HOSTS = [Host("192.0.2.1", "web"), Host("192.0.2.2", "db <x>"), Host("192.0.2.3")]
LOSS = {"192.0.2.1": 0, "192.0.2.2": 2, "192.0.2.3": 4}  # replies out of 4


def make_ping(replies=None):
    replies = dict(replies or {k: 4 - v for k, v in LOSS.items()})
    calls = []

    async def ping(host, count, timeout):
        calls.append(host)
        return PingResult(count, replies[host], rtt_ms=20.0 if replies[host] else None)

    ping.calls, ping.replies = calls, replies
    return ping


def run(coro):
    return asyncio.run(coro)


def test_statuses(settings):
    results = run(check_hosts(HOSTS, settings, {}, make_ping({"192.0.2.1": 4, "192.0.2.2": 2, "192.0.2.3": 0})))
    assert [r.status for r in results] == [Status.OK, Status.PROBLEM, Status.DOWN]
    assert all(r.previous is None and r.changed for r in results)


def test_parallelism_is_limited(settings):
    running = peak = 0

    async def slow(host, count, timeout):
        nonlocal running, peak
        running += 1
        peak = max(peak, running)
        await asyncio.sleep(0.01)
        running -= 1
        return PingResult(count, count)

    many = [Host(f"192.0.2.{i}") for i in range(1, 10)]
    run(check_hosts(many, settings, {}, slow))
    assert peak == settings.max_parallel == 3


def test_cycle_sends_report_and_saves_state(settings, tmp_path):
    sent = []

    async def send(text):
        sent.append(text)
        return True

    store = StateStore(tmp_path / "s.json")
    monitor = Monitor(settings, HOSTS, store, send, make_ping())
    run(monitor.run_cycle())
    assert len(sent) == 1 and "Отчёт мониторинга #1" in sent[0]
    assert store.load()["192.0.2.3"]["status"] == "down"


def test_changes_mode_is_quiet_until_something_changes(settings, tmp_path):
    from dataclasses import replace
    sent = []

    async def send(text):
        sent.append(text)
        return True

    ping = make_ping()
    monitor = Monitor(replace(settings, notify="changes"), HOSTS, StateStore(tmp_path / "s.json"), send, ping)
    run(monitor.run_cycle())   # first sight of every host: report
    run(monitor.run_cycle())   # nothing changed: silence
    assert len(sent) == 1
    ping.replies["192.0.2.3"] = 4  # the host comes back
    run(monitor.run_cycle())
    assert len(sent) == 2 and "было: недоступен" in sent[1]


def test_restart_does_not_repeat_the_first_report(settings, tmp_path):
    from dataclasses import replace
    sent = []

    async def send(text):
        sent.append(text)
        return True

    cfg = replace(settings, notify="changes")
    for _ in range(2):  # two separate Monitor objects share only the state file
        run(Monitor(cfg, HOSTS, StateStore(tmp_path / "s.json"), send, make_ping()).run_cycle())
    assert len(sent) == 1


def test_report_content_and_escaping(settings):
    results = run(check_hosts(HOSTS, settings, {}, make_ping()))
    text = format_report(7, results, datetime(2026, 1, 2, 3, 4, 5), 3600)
    assert "#7" in text and "2026-01-02 03:04:05" in text
    assert "&lt;x&gt;" in text and "<x>" not in text       # labels are escaped for HTML mode
    assert "В порядке: 1/3" in text and "Недоступно: 1/3" in text
    assert text.index("192.0.2.3") < text.index("192.0.2.2") < text.index("192.0.2.1")  # worst first
    assert "через 1 ч" in text


def test_should_notify(settings):
    results = run(check_hosts(HOSTS, settings, {"192.0.2.1": {"status": "ok"}, "192.0.2.2": {"status": "problem"},
                                                "192.0.2.3": {"status": "down"}}, make_ping()))
    assert not any(r.changed for r in results)
    assert should_notify(results, "always") and not should_notify(results, "changes")


def test_cancel_announces_stop(settings, tmp_path):
    sent = []

    async def send(text):
        sent.append(text)
        return True

    async def scenario():
        monitor = Monitor(settings, HOSTS, StateStore(tmp_path / "s.json"), send, make_ping())
        task = asyncio.create_task(monitor.run_forever())
        await asyncio.sleep(0.05)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    run(scenario())
    assert "Мониторинг остановлен" in sent[-1]


def test_split_message():
    text = "\n".join(f"line {i:03d} " + "x" * 90 for i in range(200))
    parts = split_message(text, limit=1000)
    assert all(len(p) <= 1000 for p in parts) and "\n".join(parts) == text
    assert split_message("short") == ["short"]
    assert all(len(p) <= 100 for p in split_message("y" * 350, limit=100))
