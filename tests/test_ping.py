import pytest

from host_monitor.ping import PingResult, build_command, decode_output, parse_ping_output

WINDOWS_EN = """
Pinging 192.0.2.10 with 32 bytes of data:
Reply from 192.0.2.10: bytes=32 time=21ms TTL=117
Reply from 192.0.2.10: bytes=32 time=19ms TTL=117
Request timed out.
Reply from 192.0.2.10: bytes=32 time<1ms TTL=117

Ping statistics for 192.0.2.10:
    Packets: Sent = 4, Received = 3, Lost = 1 (25% loss),
Approximate round trip times in milli-seconds:
    Minimum = 1ms, Maximum = 21ms, Average = 14ms
"""

WINDOWS_RU = """
Обмен пакетами с 192.0.2.10 по с 32 байтами данных:
Ответ от 192.0.2.10: число байт=32 время=20мс TTL=117
Ответ от 192.0.2.10: число байт=32 время=22мс TTL=117
Превышен интервал ожидания для запроса.
Ответ от 192.0.2.10: число байт=32 время=18мс TTL=117

Статистика Ping для 192.0.2.10:
    Пакетов: отправлено = 4, получено = 3, потеряно = 1
    (25% потерь)
Приблизительное время приема-передачи в мс:
    Минимальное = 18мсек, Максимальное = 22мсек, Среднее = 20мсек
"""

WINDOWS_UNREACHABLE = """
Pinging 192.0.2.99 with 32 bytes of data:
Reply from 198.51.100.1: Destination host unreachable.
Reply from 198.51.100.1: Destination host unreachable.
Reply from 198.51.100.1: Destination host unreachable.
Reply from 198.51.100.1: Destination host unreachable.

Ping statistics for 192.0.2.99:
    Packets: Sent = 4, Received = 4, Lost = 0 (0% loss),
"""

LINUX = """PING 192.0.2.10 (192.0.2.10) 56(84) bytes of data.
64 bytes from 192.0.2.10: icmp_seq=1 ttl=57 time=20.1 ms
64 bytes from 192.0.2.10: icmp_seq=2 ttl=57 time=21.3 ms
64 bytes from 192.0.2.10: icmp_seq=4 ttl=57 time=19.9 ms

--- 192.0.2.10 ping statistics ---
4 packets transmitted, 3 received, 25% packet loss, time 3004ms
rtt min/avg/max/mdev = 19.9/20.4/21.3/0.6 ms
"""

MACOS = """PING 192.0.2.10 (192.0.2.10): 56 data bytes
64 bytes from 192.0.2.10: icmp_seq=0 ttl=57 time=20.123 ms
64 bytes from 192.0.2.10: icmp_seq=1 ttl=57 time=22.456 ms
Request timeout for icmp_seq 2
Request timeout for icmp_seq 3

--- 192.0.2.10 ping statistics ---
4 packets transmitted, 2 packets received, 50.0% packet loss
round-trip min/avg/max/stddev = 20.123/21.290/22.456/1.167 ms
"""

LINUX_UNREACHABLE = """PING 203.0.113.77 (203.0.113.77) 56(84) bytes of data.
From 21.4.136.211 icmp_seq=1 Destination Port Unreachable
From 21.4.136.211 icmp_seq=2 Destination Port Unreachable

--- 203.0.113.77 ping statistics ---
2 packets transmitted, 0 received, +2 errors, 100% packet loss, time 1021ms
"""

ALL_LOST = """PING 192.0.2.77 (192.0.2.77) 56(84) bytes of data.

--- 192.0.2.77 ping statistics ---
4 packets transmitted, 0 received, 100% packet loss, time 3070ms
"""


@pytest.mark.parametrize("text,received,rtt", [
    (WINDOWS_EN, 3, 13.7),
    (WINDOWS_RU, 3, 20.0),
    (LINUX, 3, 20.4),
    (MACOS, 2, 21.3),
    (WINDOWS_UNREACHABLE, 0, None),   # these 'Reply from' lines are failures, not replies
    (ALL_LOST, 0, None),
    (LINUX_UNREACHABLE, 0, None),
    ("", 0, None),
])
def test_counts_replies_in_any_language(text, received, rtt):
    result = parse_ping_output(text, sent=4)
    assert result.received == received
    assert result.rtt_ms == (pytest.approx(rtt, abs=0.1) if rtt is not None else None)


def test_loss_percent():
    assert parse_ping_output(WINDOWS_RU, 4).loss_percent == 25.0
    assert parse_ping_output(MACOS, 4).loss_percent == 50.0
    assert parse_ping_output(ALL_LOST, 4).loss_percent == 100.0
    assert PingResult(sent=0, received=0).loss_percent == 100.0


def test_never_more_replies_than_probes():
    assert parse_ping_output(LINUX * 3, sent=4).received == 4  # e.g. duplicated replies


def test_commands_per_system():
    assert build_command("h", 4, 5, "Windows") == ["ping", "-n", "4", "-w", "5000", "h"]
    assert build_command("h", 4, 5, "Linux") == ["ping", "-c", "4", "-W", "5", "h"]
    assert build_command("h", 4, 5, "Darwin") == ["ping", "-c", "4", "-W", "5000", "h"]


def test_decode_output():
    assert decode_output("Ответ".encode("utf-8")) == "Ответ"
    assert decode_output("Ответ от".encode("cp866"), system="Windows") == "Ответ от"
