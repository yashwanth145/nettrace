import socket
from types import SimpleNamespace

from yr_nettrace import netinfo


def _fake_conn(laddr, raddr, status="ESTABLISHED", pid=42, fd=3):
    return SimpleNamespace(
        fd=fd,
        family=socket.AF_INET,
        type=socket.SOCK_STREAM,
        laddr=SimpleNamespace(ip=laddr[0], port=laddr[1]) if laddr else None,
        raddr=SimpleNamespace(ip=raddr[0], port=raddr[1]) if raddr else None,
        status=status,
        pid=pid,
    )


def test_list_connections_maps_fields(mocker):
    fake = [_fake_conn(("10.0.0.5", 51000), ("93.184.216.34", 443))]
    mocker.patch("yr_nettrace.netinfo.psutil.net_connections", return_value=fake)
    mocker.patch("yr_nettrace.netinfo._process_name", return_value="curl")
    mocker.patch("yr_nettrace.netinfo._process_exe", return_value="/usr/bin/curl")

    conns = netinfo.list_connections()
    assert len(conns) == 1
    c = conns[0]
    assert c.type == "TCP"
    assert c.family == "IPv4"
    assert c.laddr_ip == "10.0.0.5"
    assert c.raddr_port == 443
    assert c.process_name == "curl"


def test_active_remote_connections_filters_listen_sockets(mocker):
    fake = [
        _fake_conn(("0.0.0.0", 22), None, status="LISTEN"),
        _fake_conn(("10.0.0.5", 51000), ("93.184.216.34", 443)),
    ]
    mocker.patch("yr_nettrace.netinfo.psutil.net_connections", return_value=fake)
    mocker.patch("yr_nettrace.netinfo._process_name", return_value=None)
    mocker.patch("yr_nettrace.netinfo._process_exe", return_value=None)

    active = netinfo.active_remote_connections()
    assert len(active) == 1
    assert active[0].raddr_ip == "93.184.216.34"


def test_top_processes_by_connections_ranks_correctly(mocker):
    fake = [
        _fake_conn(("10.0.0.5", 1), ("1.1.1.1", 443), pid=1),
        _fake_conn(("10.0.0.5", 2), ("1.1.1.1", 443), pid=1),
        _fake_conn(("10.0.0.5", 3), ("1.1.1.1", 443), pid=2),
    ]
    mocker.patch("yr_nettrace.netinfo.psutil.net_connections", return_value=fake)
    mocker.patch("yr_nettrace.netinfo._process_name", side_effect=lambda pid: f"proc{pid}")
    mocker.patch("yr_nettrace.netinfo._process_exe", return_value=None)

    top = netinfo.top_processes_by_connections(limit=5)
    assert top[0].pid == 1
    assert top[0].connection_count == 2
