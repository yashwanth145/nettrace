from yr_nettrace.models import Connection, TraceHop, TrafficSample


def test_connection_key_is_stable_and_unique():
    c1 = Connection(
        fd=3, family="IPv4", type="TCP",
        laddr_ip="10.0.0.5", laddr_port=51000,
        raddr_ip="93.184.216.34", raddr_port=443,
        status="ESTABLISHED", pid=1234,
        process_name="curl", process_exe="/usr/bin/curl",
    )
    c2 = Connection(
        fd=4, family="IPv4", type="TCP",
        laddr_ip="10.0.0.5", laddr_port=51001,
        raddr_ip="93.184.216.34", raddr_port=443,
        status="ESTABLISHED", pid=1234,
        process_name="curl", process_exe="/usr/bin/curl",
    )
    assert c1.key() != c2.key()
    assert "10.0.0.5:51000" in c1.key()


def test_connection_to_dict_roundtrip():
    c = Connection(
        fd=None, family="IPv4", type="UDP",
        laddr_ip="0.0.0.0", laddr_port=53,
        raddr_ip=None, raddr_port=None,
        status="NONE", pid=None, process_name=None, process_exe=None,
    )
    d = c.to_dict()
    assert d["laddr_port"] == 53
    assert d["raddr_ip"] is None


def test_tracehop_defaults():
    hop = TraceHop(hop=1, ip="192.168.1.1", hostname=None, rtt_ms=1.2)
    assert hop.is_private is False
    assert hop.lat is None


def test_traffic_sample_to_dict():
    sample = TrafficSample(
        timestamp="2026-01-01T00:00:00+00:00",
        bytes_sent=100, bytes_recv=200,
        send_rate_bps=10.0, recv_rate_bps=20.0,
    )
    d = sample.to_dict()
    assert d["bytes_sent"] == 100
    assert d["recv_rate_bps"] == 20.0
