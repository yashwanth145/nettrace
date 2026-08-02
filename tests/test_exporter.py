import json
from pathlib import Path

from yr_nettrace.exporter import export_json, export_csv, export_geojson, export_kml
from yr_nettrace.models import Connection, TraceHop


def _sample_connections():
    return [
        Connection(
            fd=3, family="IPv4", type="TCP",
            laddr_ip="10.0.0.5", laddr_port=51000,
            raddr_ip="93.184.216.34", raddr_port=443,
            status="ESTABLISHED", pid=1234,
            process_name="curl", process_exe="/usr/bin/curl",
        )
    ]


def _sample_hops():
    return [
        TraceHop(hop=1, ip="192.168.1.1", hostname=None, rtt_ms=1.0, is_private=True),
        TraceHop(hop=2, ip="1.1.1.1", hostname=None, rtt_ms=10.0,
                  lat=-33.86, lon=151.2, city="Sydney", country="Australia", isp="Cloudflare"),
    ]


def test_export_json(tmp_path):
    out = tmp_path / "conns.json"
    path = export_json(_sample_connections(), str(out))
    data = json.loads(Path(path).read_text())
    assert data[0]["process_name"] == "curl"


def test_export_csv(tmp_path):
    out = tmp_path / "conns.csv"
    path = export_csv(_sample_connections(), str(out))
    content = Path(path).read_text()
    assert "process_name" in content
    assert "curl" in content


def test_export_geojson_only_includes_geolocated_hops(tmp_path):
    out = tmp_path / "route.geojson"
    path = export_geojson(_sample_hops(), str(out), target="1.1.1.1")
    data = json.loads(Path(path).read_text())
    point_features = [f for f in data["features"] if f["geometry"]["type"] == "Point"]
    # only the geolocated public hop should appear
    assert len(point_features) == 1
    assert point_features[0]["properties"]["city"] == "Sydney"


def test_export_kml_contains_placemark(tmp_path):
    out = tmp_path / "route.kml"
    path = export_kml(_sample_hops(), str(out), target="1.1.1.1")
    content = Path(path).read_text()
    assert "<Placemark>" in content
    assert "Sydney" in content
