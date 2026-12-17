"""The list of hosts to watch, read from a plain text file."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

# Letters, digits, dots, dashes and colons (IPv6). Must not start with '-', or it would be
# taken for an option by the ping command.
_VALID = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9.:\-]*[A-Za-z0-9])?$")


class HostsError(ValueError):
    pass


@dataclass(frozen=True)
class Host:
    address: str
    label: str = ""

    @property
    def title(self) -> str:
        return f"{self.address} ({self.label})" if self.label else self.address


def parse_hosts(text: str) -> list[Host]:
    """One host per line: `address [label]`. `#` starts a comment; duplicates are ignored.

        192.0.2.10   Main server
        example.org
        # 192.0.2.99  switched off for now
    """
    hosts: dict[str, Host] = {}
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        address, _, label = line.partition(" ")
        if not _VALID.match(address):
            raise HostsError(f"Line {number}: {address!r} is not a valid host name or address")
        hosts.setdefault(address.lower(), Host(address, label.strip()))
    return list(hosts.values())


def load_hosts(path: Path) -> list[Host]:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raise HostsError(f"Hosts file {path} not found. Copy hosts.example.txt to {path.name}.")
    hosts = parse_hosts(text)
    if not hosts:
        raise HostsError(f"Hosts file {path} has no hosts in it.")
    return hosts
