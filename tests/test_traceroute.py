from yr_nettrace.traceroute import is_private_ip, parse_traceroute_output


def test_is_private_ip_true_for_rfc1918():
    assert is_private_ip("192.168.1.1")
    assert is_private_ip("10.0.0.1")
    assert is_private_ip("172.16.0.1")
    assert is_private_ip("127.0.0.1")


def test_is_private_ip_false_for_public():
    assert not is_private_ip("1.1.1.1")
    assert not is_private_ip("8.8.8.8")


def test_is_private_ip_handles_garbage():
    assert not is_private_ip("not-an-ip")


LINUX_TRACEROUTE_SAMPLE = """traceroute to 1.1.1.1 (1.1.1.1), 30 hops max, 60 byte packets
 1  192.168.1.1  0.512 ms  0.480 ms  0.450 ms
 2  10.10.10.1  5.123 ms  5.001 ms  4.987 ms
 3  * * *
 4  1.1.1.1  12.345 ms  12.001 ms  11.987 ms
"""


def test_parse_traceroute_output_extracts_hops():
    hops = parse_traceroute_output(LINUX_TRACEROUTE_SAMPLE)
    assert len(hops) == 4
    assert hops[0].ip == "192.168.1.1"
    assert hops[0].is_private is True
    assert hops[0].rtt_ms == 0.512
    assert hops[2].ip is None  # timed out hop
    assert hops[3].ip == "1.1.1.1"
    assert hops[3].is_private is False
