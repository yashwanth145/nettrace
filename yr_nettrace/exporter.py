"""
Export captured traffic / traceroute data to common interchange
formats: JSON, CSV, GeoJSON, KML, standalone HTML report, and (when
scapy is available) PCAP.
"""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Sequence

from .models import Connection, TraceHop
from . import mapviz


def export_json(items: Sequence, out_path: str) -> Path:
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = [i.to_dict() if hasattr(i, "to_dict") else i for i in items]
    path.write_text(json.dumps(data, indent=2, default=str))
    return path


def export_csv(items: Sequence, out_path: str) -> Path:
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [i.to_dict() if hasattr(i, "to_dict") else i for i in items]
    if not rows:
        path.write_text("")
        return path
    fieldnames = list(rows[0].keys())
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return path


def export_geojson(hops: List[TraceHop], out_path: str, target: str = "") -> Path:
    return mapviz.save_geojson(hops, out_path, target=target)


def export_kml(hops: List[TraceHop], out_path: str, target: str = "") -> Path:
    return mapviz.save_kml(hops, out_path, target=target)


def export_route_map_html(hops: List[TraceHop], out_path: str, target: str = "") -> Path:
    return mapviz.save_map_html(hops, out_path, target=target)


def export_connections_html(connections: List[Connection], out_path: str) -> Path:
    """A lightweight standalone HTML report (no external assets)."""
    rows = "\n".join(
        f"<tr><td>{c.type}</td><td>{c.laddr_ip}:{c.laddr_port}</td>"
        f"<td>{c.raddr_ip or ''}:{c.raddr_port or ''}</td>"
        f"<td>{c.status}</td><td>{c.process_name or ''}</td><td>{c.pid or ''}</td></tr>"
        for c in connections
    )
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>YR NetTrace CLI — Connection Report</title>
<style>
  body {{ font-family: -apple-system, Segoe UI, sans-serif; margin: 2rem; color: #1a202c; }}
  h1 {{ margin-bottom: 0.2rem; }}
  .meta {{ color: #718096; margin-bottom: 1.5rem; }}
  table {{ border-collapse: collapse; width: 100%; }}
  th, td {{ text-align: left; padding: 8px 12px; border-bottom: 1px solid #e2e8f0; font-size: 14px; }}
  th {{ background: #2d3748; color: white; position: sticky; top: 0; }}
  tr:hover {{ background: #f7fafc; }}
</style>
</head>
<body>
  <h1>YR NetTrace CLI</h1>
  <div class="meta">Connection report generated {datetime.now(timezone.utc).isoformat()} &middot; {len(connections)} connections</div>
  <table>
    <thead>
      <tr><th>Type</th><th>Local</th><th>Remote</th><th>Status</th><th>Process</th><th>PID</th></tr>
    </thead>
    <tbody>
      {rows}
    </tbody>
  </table>
</body>
</html>"""
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html)
    return path


def export_pcap(packets, out_path: str) -> Path:
    """Write captured packets to a PCAP file. Requires scapy and a list
    of scapy packet objects (e.g. collected via `scapy.sniff`)."""
    try:
        from scapy.utils import wrpcap  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "PCAP export requires scapy. Install it with `pip install scapy` "
            "and capture packets with the scapy-backed sniffer first."
        ) from exc

    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    wrpcap(str(path), packets)
    return path
