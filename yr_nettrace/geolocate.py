"""
Geolocation of public IP addresses for traceroute hops.

Uses the free ip-api.com batch endpoint (no API key required for
non-commercial use, rate-limited to 45 req/min). Private/reserved
hops are skipped automatically since they have no public location.

This is intentionally a thin, swappable client -- point `API_URL`
at any compatible provider (e.g. ipinfo.io, ipapi.co) if you have a
key and prefer a different service.
"""
from __future__ import annotations

from typing import List

import requests

from .models import TraceHop
from .traceroute import is_private_ip

API_URL = "http://ip-api.com/batch?fields=status,message,query,lat,lon,city,country,isp"
_BATCH_LIMIT = 100


def geolocate_ips(ips: List[str], timeout: float = 10.0) -> dict:
    """Look up a batch of public IPs. Returns {ip: {lat, lon, city, country, isp}}."""
    public_ips = [ip for ip in dict.fromkeys(ips) if ip and not is_private_ip(ip)]
    results: dict = {}

    for start in range(0, len(public_ips), _BATCH_LIMIT):
        batch = public_ips[start : start + _BATCH_LIMIT]
        try:
            resp = requests.post(API_URL, json=batch, timeout=timeout)
            resp.raise_for_status()
            data = resp.json()
        except (requests.RequestException, ValueError):
            continue

        for entry in data:
            if entry.get("status") != "success":
                continue
            results[entry["query"]] = {
                "lat": entry.get("lat"),
                "lon": entry.get("lon"),
                "city": entry.get("city"),
                "country": entry.get("country"),
                "isp": entry.get("isp"),
            }
    return results


def enrich_hops_with_geo(hops: List[TraceHop], timeout: float = 10.0) -> List[TraceHop]:
    """Mutates and returns `hops`, filling in lat/lon/city/country/isp."""
    target_ips = [h.ip for h in hops if h.ip and not h.is_private]
    geo = geolocate_ips(target_ips, timeout=timeout)

    for hop in hops:
        if hop.ip and hop.ip in geo:
            info = geo[hop.ip]
            hop.lat = info["lat"]
            hop.lon = info["lon"]
            hop.city = info["city"]
            hop.country = info["country"]
            hop.isp = info["isp"]
    return hops
