# Host Monitor

A small asyncio service that pings a list of hosts on a schedule and posts a report to a Telegram
chat: how many hosts are fine, which ones lose packets, which ones are down.

## Features

- Works on **Windows, Linux and macOS** and with **any system language**. The output of `ping` is
  localised ("Reply from", "Ответ от", ...), so the monitor does not read the summary line. It counts
  the reply lines, which is the same on every system, and ignores failures such as
  "Destination host unreachable" that also begin with "Reply from" on Windows.
- Four statuses from packet loss: **ok** (0%), **warning** (up to `LOSS_WARN_PERCENT`),
  **problem** (more, but the host still answers), **down** (100%).
- Two reporting modes: a report after every check, or **only when a host changes status**
  (the last status is kept in `state.json`, so a restart does not repeat old news).
- Hosts are pinged in parallel, with a limit.
- Reports list the worst hosts first and show what a host's status used to be.
- Without a bot token it still runs and logs the results, which is handy for a first try.

## Run

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # BOT_TOKEN and CHAT_ID go here
cp hosts.example.txt hosts.txt                         # then edit it
python -m host_monitor
```

1. Create a bot with [@BotFather](https://t.me/BotFather) and put the token in `.env`.
2. Add the bot to the chat or group and put the chat id in `CHAT_ID` (group ids are negative).
3. List your hosts in `hosts.txt`, one per line, with an optional label:

```
192.0.2.10      Web server
example.org
# 192.0.2.99    switched off for now
```

Docker: `docker build -t host-monitor .` (the image installs `ping`, which the slim Python image lacks).
See the comment in the `Dockerfile` for the run command.

## Settings

All settings are environment variables, documented in `.env.example`: check interval, probes per
host and their timeout, parallelism, the warning threshold, and `NOTIFY=always|changes`.

## Layout

```
host_monitor/
  config.py     settings from the environment
  hosts.py      reads and validates the hosts file
  ping.py       runs ping, builds per-OS commands, parses replies
  status.py     loss -> status
  monitor.py    the checking cycle and loop
  report.py     message text
  notifier.py   Telegram sender (splits long messages, never logs the token)
  state.py      last statuses, written atomically
tests/          pytest suite, includes real ping output from Windows (EN, RU), Linux and macOS
```

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

## Notes

- The hosts file is validated before use: a host name may not start with `-` or contain anything
  but letters, digits, `.`, `:` and `-`, so a line cannot turn into an option of the `ping` command.
- ICMP can be blocked by a firewall on the way or on the target, in which case a healthy service
  shows up as "down". This monitor measures reachability by ping, not whether a service works.
