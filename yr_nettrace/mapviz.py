"""
Route visualization: renders geolocated traceroute hops as an
interactive world map (Folium/Leaflet) and as GeoJSON/KML for use
in other GIS tools.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import List

from .models import TraceHop


def _geo_hops(hops: List[TraceHop]) -> List[TraceHop]:
    return [h for h in hops if h.lat is not None and h.lon is not None]


def build_folium_map(hops: List[TraceHop], target: str = "") -> "folium.Map":
    import folium

    geo_hops = _geo_hops(hops)
    if not geo_hops:
        # Default to a world view if nothing could be geolocated
        fmap = folium.Map(location=[20, 0], zoom_start=2, tiles="CartoDB positron")
        return fmap

    center = [geo_hops[len(geo_hops) // 2].lat, geo_hops[len(geo_hops) // 2].lon]
    fmap = folium.Map(location=center, zoom_start=3, tiles="CartoDB positron")

    coords = []
    for h in geo_hops:
        coords.append((h.lat, h.lon))
        popup = (
            f"<b>Hop {h.hop}</b><br>"
            f"IP: {h.ip}<br>"
            f"City: {h.city or 'n/a'}<br>"
            f"Country: {h.country or 'n/a'}<br>"
            f"ISP: {h.isp or 'n/a'}<br>"
            f"RTT: {h.rtt_ms if h.rtt_ms is not None else 'n/a'} ms"
        )
        folium.CircleMarker(
            location=(h.lat, h.lon),
            radius=6,
            popup=folium.Popup(popup, max_width=250),
            tooltip=f"Hop {h.hop}: {h.ip}",
            color="#2b6cb0",
            fill=True,
            fill_color="#3182ce",
            fill_opacity=0.9,
        ).add_to(fmap)

    if len(coords) > 1:
        folium.PolyLine(coords, color="#e53e3e", weight=2.5, opacity=0.8, dash_array="6,6").add_to(fmap)

    title_html = f"""
    <div style="position: fixed; top: 10px; left: 50px; z-index: 9999;
                background: white; padding: 8px 14px; border-radius: 6px;
                box-shadow: 0 1px 4px rgba(0,0,0,.3); font-family: sans-serif;">
        <b>YR NetTrace</b> — route to {target or 'target'}
    </div>
    """
    fmap.get_root().html.add_child(folium.Element(title_html))
    return fmap


def save_map_html(hops: List[TraceHop], out_path: str, target: str = "") -> Path:
    fmap = build_folium_map(hops, target=target)
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fmap.save(str(path))
    return path


def hops_to_geojson(hops: List[TraceHop], target: str = "") -> dict:
    geo_hops = _geo_hops(hops)
    features = []

    for h in geo_hops:
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [h.lon, h.lat]},
                "properties": {
                    "hop": h.hop,
                    "ip": h.ip,
                    "hostname": h.hostname,
                    "rtt_ms": h.rtt_ms,
                    "city": h.city,
                    "country": h.country,
                    "isp": h.isp,
                },
            }
        )

    if len(geo_hops) > 1:
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[h.lon, h.lat] for h in geo_hops],
                },
                "properties": {"name": f"route-to-{target}"},
            }
        )

    return {"type": "FeatureCollection", "features": features}


def save_geojson(hops: List[TraceHop], out_path: str, target: str = "") -> Path:
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(hops_to_geojson(hops, target=target), indent=2))
    return path


def hops_to_kml(hops: List[TraceHop], target: str = "") -> str:
    geo_hops = _geo_hops(hops)
    placemarks = []

    for h in geo_hops:
        placemarks.append(
            f"""    <Placemark>
      <name>Hop {h.hop}: {h.ip}</name>
      <description>{h.city or ''}, {h.country or ''} | {h.isp or ''} | {h.rtt_ms or ''} ms</description>
      <Point><coordinates>{h.lon},{h.lat},0</coordinates></Point>
    </Placemark>"""
        )

    line_coords = " ".join(f"{h.lon},{h.lat},0" for h in geo_hops)
    line = (
        f"""    <Placemark>
      <name>Route to {target}</name>
      <LineString><coordinates>{line_coords}</coordinates></LineString>
    </Placemark>"""
        if len(geo_hops) > 1
        else ""
    )

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Document>
    <name>YR NetTrace route to {target}</name>
{chr(10).join(placemarks)}
{line}
  </Document>
</kml>"""


def save_kml(hops: List[TraceHop], out_path: str, target: str = "") -> Path:
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(hops_to_kml(hops, target=target))
    return path
