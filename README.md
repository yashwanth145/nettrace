# 🚀 YR NetTrace CLI

**Real-time network traffic monitoring and route visualization tool.**

YR NetTrace CLI gives you full visibility into your system's incoming and
outgoing network traffic: live throughput, active connections and the
processes behind them, packet flow inspection, traceroute + geolocation,
and interactive world-map route visualization — all from the terminal.

> ⚠️ **Use responsibly.** This tool is intended for monitoring systems and
> networks you own or are explicitly authorized to inspect. It does not
> decrypt HTTPS, intercept credentials, modify traffic, or bypass network
> security controls.

---

## ✨ Features

- 🔹 Live incoming/outgoing traffic throughput
- 🔹 Active connection listing with source/destination IP, port, protocol, state
- 🔹 Owning-process identification per connection
- 🔹 Interactive arrow-key CLI for selecting connections to inspect/trace
- 🔹 Traceroute analysis with per-hop RTT
- 🔹 Geolocation of public hops (via ip-api.com)
- 🔹 Interactive world route map (Folium/Leaflet)
- 🔹 Bandwidth statistics and top processes by activity
- 🔹 Export to JSON, CSV, GeoJSON, KML, standalone HTML report, and PCAP (optional)
- 🔹 SQLite-backed history of connections and traceroutes

## 🖥️ Dashboard

```
╔══════════════════════════════════════════════════════╗
║                  YR NETTRACE CLI                      ║
║     Network Traffic Monitor & Route Visualizer        ║
╚══════════════════════════════════════════════════════╝

? Select an action:

 » Live incoming traffic
   Live outgoing traffic
   Active connections
   Inspect packet flows
   Trace selected connection
   Generate world route map
   View bandwidth statistics
   Export captured traffic
```

## 📦 Installation

```bash
git clone <this-repo>
cd yr_nettrace
python3 -m venv .venv && source .venv/bin/activate
pip install -e .

# Optional: raw-socket traceroute backend + PCAP export
pip install -e ".[pcap]"

# Dev / test dependencies
pip install -e ".[dev]"
```

Requires Python 3.9+. On Linux/macOS, the `traceroute` binary should
already be present (`sudo apt install traceroute` / `brew install
traceroute` if not). On Windows, `tracert` ships with the OS.

## 🚀 Usage

Launch the interactive dashboard (default when run with no arguments):

```bash
yr-nettrace
```

Or use direct subcommands, great for scripting:

```bash
# List all active connections
yr-nettrace connections

# List only connections with a remote peer
yr-nettrace connections --direction outgoing

# Live download/upload throughput
yr-nettrace live incoming

# Top processes by number of active connections
yr-nettrace stats

# Traceroute + geolocate + render a world map
yr-nettrace trace 1.1.1.1 --map out/route.html

# Trace and map in one step
yr-nettrace map 8.8.8.8 --out out/google_dns_route.html

# Export active connections
yr-nettrace export connections --format csv --out out/connections.csv
yr-nettrace export connections --format html --out out/connections.html

# Export a traceroute as GeoJSON / KML for use in GIS tools
yr-nettrace export traceroute --target 1.1.1.1 --format geojson --out out/route.geojson
yr-nettrace export traceroute --target 1.1.1.1 --format kml --out out/route.kml
```

## 🧱 Project layout

```
yr_nettrace/
├── yr_nettrace/
│   ├── cli.py            # Typer app: subcommands + dashboard wiring
│   ├── dashboard.py       # Rich/questionary interactive menu & live views
│   ├── models.py          # Connection, TraceHop, TrafficSample dataclasses
│   ├── netinfo.py         # Active connections & process attribution (psutil)
│   ├── live_monitor.py    # Async bandwidth rate sampling
│   ├── traceroute.py      # System + scapy traceroute backends
│   ├── geolocate.py       # Public IP geolocation (ip-api.com)
│   ├── mapviz.py          # Folium world map + GeoJSON/KML builders
│   ├── exporter.py        # JSON/CSV/GeoJSON/KML/HTML/PCAP export
│   └── db.py               # SQLite persistence for history
├── tests/                  # Pytest suite (mocks psutil/requests, no root needed)
├── pyproject.toml
└── requirements.txt
```

## 🧪 Testing

```bash
pytest -v
```

The test suite mocks `psutil` and `requests` so it runs without root/admin
privileges or network access.

## 🗺️ How route visualization works

A network packet doesn't carry a record of its own geographical path.
To visualize a route, YR NetTrace performs a **separate traceroute** to the
selected destination, geolocates each responding public hop via IP
geolocation, and plots the resulting points — connected in hop order — on
an interactive Leaflet map. Private/reserved-range hops (e.g. your own
router) are automatically excluded from geolocation since they don't carry
a meaningful public location.

## 🔐 Notes on privileges

- Listing connections and process names generally works without elevated
  privileges, though some fields (e.g. remote process ownership) may be
  limited without root/Administrator on certain platforms.
- The default traceroute backend shells out to your OS's own
  `traceroute`/`tracert` binary, using whatever privilege model that tool
  already uses on your platform.
- The optional `scapy` backend and PCAP export require raw sockets, which
  typically need root/Administrator and (on Windows) Npcap installed.

## 🛠️ Tech stack

Python · Typer · Rich · Questionary · psutil · Folium · SQLite · AsyncIO · Pytest

## 📄 License

MIT — see `LICENSE`.
