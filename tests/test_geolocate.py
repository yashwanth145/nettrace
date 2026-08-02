from yr_nettrace.geolocate import geolocate_ips, enrich_hops_with_geo
from yr_nettrace.models import TraceHop


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


def test_geolocate_ips_skips_private_and_calls_api(mocker):
    fake_payload = [
        {"status": "success", "query": "1.1.1.1", "lat": -33.86, "lon": 151.2,
         "city": "Sydney", "country": "Australia", "isp": "Cloudflare"},
    ]
    post_mock = mocker.patch("yr_nettrace.geolocate.requests.post",
                              return_value=FakeResponse(fake_payload))

    result = geolocate_ips(["192.168.1.1", "1.1.1.1"])

    assert "192.168.1.1" not in result
    assert result["1.1.1.1"]["city"] == "Sydney"
    # only the public IP should have been sent upstream
    sent_batch = post_mock.call_args.kwargs["json"]
    assert sent_batch == ["1.1.1.1"]


def test_enrich_hops_with_geo_fills_fields(mocker):
    fake_payload = [
        {"status": "success", "query": "8.8.8.8", "lat": 37.4, "lon": -122.0,
         "city": "Mountain View", "country": "United States", "isp": "Google"},
    ]
    mocker.patch("yr_nettrace.geolocate.requests.post",
                 return_value=FakeResponse(fake_payload))

    hops = [
        TraceHop(hop=1, ip="192.168.1.1", hostname=None, rtt_ms=1.0, is_private=True),
        TraceHop(hop=2, ip="8.8.8.8", hostname=None, rtt_ms=10.0, is_private=False),
    ]
    enriched = enrich_hops_with_geo(hops)

    assert enriched[0].lat is None  # private hop untouched
    assert enriched[1].city == "Mountain View"
    assert enriched[1].lat == 37.4
