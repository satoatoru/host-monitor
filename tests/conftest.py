import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from host_monitor.config import Settings


@pytest.fixture
def settings(tmp_path):
    return Settings(
        bot_token="", chat_id="", hosts_file=tmp_path / "hosts.txt", state_file=tmp_path / "state.json",
        log_file=None, interval_seconds=3600, ping_count=4, ping_timeout_s=5, max_parallel=3,
        loss_warn_percent=10.0, notify="always",
    )
