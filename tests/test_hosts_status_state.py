import pytest

from host_monitor.hosts import Host, HostsError, load_hosts, parse_hosts
from host_monitor.state import StateStore
from host_monitor.status import Status, classify


def test_parse_hosts():
    hosts = parse_hosts("""
        # comment
        192.0.2.10   Main server   # trailing comment
        example.org
        192.0.2.10   duplicate
        2001:db8::1  v6
    """)
    assert hosts == [Host("192.0.2.10", "Main server"), Host("example.org"), Host("2001:db8::1", "v6")]
    assert hosts[0].title == "192.0.2.10 (Main server)" and hosts[1].title == "example.org"


@pytest.mark.parametrize("bad", ["-c 1000", "host;rm", "$(id)", "a/b", "-f", "x`id`"])
def test_rejects_anything_that_could_be_an_option_or_shell_text(bad):
    with pytest.raises(HostsError):
        parse_hosts(bad)


def test_load_hosts_errors(tmp_path):
    with pytest.raises(HostsError, match="not found"):
        load_hosts(tmp_path / "none.txt")
    empty = tmp_path / "h.txt"
    empty.write_text("# nothing\n")
    with pytest.raises(HostsError, match="no hosts"):
        load_hosts(empty)


def test_example_file_is_valid():
    from pathlib import Path
    assert len(load_hosts(Path(__file__).resolve().parents[1] / "hosts.example.txt")) == 7


@pytest.mark.parametrize("loss,status", [
    (0, Status.OK), (0.1, Status.WARNING), (10, Status.WARNING), (10.1, Status.PROBLEM),
    (75, Status.PROBLEM), (99.9, Status.PROBLEM), (100, Status.DOWN),
])
def test_classify(loss, status):
    assert classify(loss, 10.0) is status


def test_state_roundtrip_and_corruption(tmp_path):
    store = StateStore(tmp_path / "sub" / "state.json")
    assert store.load() == {}
    store.save({"h": {"status": "ok"}})
    assert store.load() == {"h": {"status": "ok"}}
    store.path.write_text("{broken")
    assert store.load() == {}


def test_label_is_free_text_but_never_part_of_the_address():
    host, = parse_hosts("192.0.2.1  name;rm -rf $(id)")
    assert host.address == "192.0.2.1" and host.label == "name;rm -rf $(id)"
