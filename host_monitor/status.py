"""Turning packet loss into a status."""

from __future__ import annotations

from enum import Enum


class Status(str, Enum):
    OK = "ok"            # no loss
    WARNING = "warning"  # some loss, up to the warning threshold
    PROBLEM = "problem"  # more than the threshold, but the host still answers
    DOWN = "down"        # nothing answers

    @property
    def emoji(self) -> str:
        return {"ok": "✅", "warning": "⚠️", "problem": "🔶", "down": "🔴"}[self.value]

    @property
    def label(self) -> str:
        return {"ok": "в порядке", "warning": "небольшие потери",
                "problem": "проблемы", "down": "недоступен"}[self.value]


def classify(loss_percent: float, warn_percent: float) -> Status:
    if loss_percent >= 100:
        return Status.DOWN
    if loss_percent <= 0:
        return Status.OK
    if loss_percent <= warn_percent:
        return Status.WARNING
    return Status.PROBLEM
