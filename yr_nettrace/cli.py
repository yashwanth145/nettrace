"""
YR NetTrace CLI — Typer application entrypoint.

Run with no arguments to launch the interactive dashboard, or use
any subcommand directly for scripting / automation, e.g.:

    yr-nettrace connections
    yr-nettrace trace 1.1.1.1 --map out/route.html
    yr-nettrace export connections --format csv --out out/conns.csv
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

from . import __version__
from . import netinfo, exporter, mapviz, db
from .dashboard import (
    main_menu,
    show_active_connections,
    connections_table,
    select_connection,
    run_live_traffic,
    console as dash_console,
)
from .traceroute import traceroute as run_traceroute
from .geolocate import enrich_hops_with_geo

app = typer.Typer(
    name="yr-nettrace",
    help="Real-time network traffic monitoring and route visualization CLI.",
    no_args_is_help=False,
    add_completion=True,
)
console = Console()


def _version_callback(value: bool):
    if value:
        console.print(f"YR NetTrace CLI v{__version__}")
        raise typer.Exit()


@app.callback(invoke_without_command=True)
def root(
    ctx: typer.Context,
    version: Optional[bool] = typer.Option(
        None, "--version", callback=_version_callback, is_eager=True, help="Show version and exit."
    ),
):
    if ctx.invoked_subcommand is None:
        dashboard()


@app.command()
def dashboard():
    """Launch the interactive arrow-key dashboard."""
    while True:
        choice = main_menu()
        if choice == "Live incoming traffic":
            run_live_traffic("incoming")
        elif choice == "Live outgoing traffic":
            run_live_traffic("outgoing")
        elif choice == "Active connections":
            show_active_connections()
        elif choice == "Inspect packet flows":
            conn = select_connection()
            if conn:
                dash_console.print_json(data=conn.to_dict())
        elif choice == "Trace selected connection":
            conn = select_connection()
            if conn and conn.raddr_ip:
                _do_trace(conn.raddr_ip, max_hops=30, geo=True, map_out=None)
        elif choice == "Generate world route map":
            target = typer.prompt("Target host or IP")
            out = typer.prompt("Output HTML path", default="nettrace_route.html")
            _do_trace(target, max_hops=30, geo=True, map_out=out)
        elif choice == "View bandwidth statistics":
            bandwidth()
        elif choice == "Export captured traffic":
            _interactive_export()
        else:
            console.print("[dim]Goodbye.[/dim]")
            break
        console.print()


@app.command()
def connections(
    direction: str = typer.Option("all", help="all | incoming | outgoing"),
):
    """List active network connections and their owning processes."""
    console.print(connections_table(direction))


@app.command()
def live(
    direction: str = typer.Argument("incoming", help="incoming | outgoing"),
):
    """Live-stream upload/download throughput to the terminal."""
    run_live_traffic(direction)


@app.command()
def stats():
    """Show a one-shot snapshot of bandwidth + top processes by connection count."""
    bandwidth()


def bandwidth():
    from rich.table import Table

    top = netinfo.top_processes_by_connections(limit=10)
    table = Table(title="Top processes by active connections")
    table.add_column("PID", justify="right")
    table.add_column("Process")
    table.add_column("Connections", justify="right")
    for u in top:
        table.add_row(str(u.pid), u.name, str(u.connection_count))
    console.print(table)


def _do_trace(target: str, max_hops: int, geo: bool, map_out: Optional[str]):
    console.print(f"[bold]Tracing route to[/bold] {target} ...")
    hops = run_traceroute(target, max_hops=max_hops)
    if geo:
        with console.status("Geolocating hops..."):
            hops = enrich_hops_with_geo(hops)

    from rich.table import Table

    table = Table(title=f"Traceroute: {target}")
    table.add_column("Hop", justify="right")
    table.add_column("IP")
    table.add_column("RTT (ms)", justify="right")
    table.add_column("City")
    table.add_column("Country")
    table.add_column("ISP")
    for h in hops:
        table.add_row(
            str(h.hop),
            h.ip or "*",
            f"{h.rtt_ms:.1f}" if h.rtt_ms is not None else "-",
            h.city or "-",
            h.country or "-",
            h.isp or "-",
        )
    console.print(table)

    db.save_traceroute(target, datetime.now(timezone.utc).isoformat(), hops)

    if map_out:
        path = mapviz.save_map_html(hops, map_out, target=target)
        console.print(f"[green]Route map saved to[/green] {path}")

    return hops


@app.command()
def trace(
    target: str = typer.Argument(..., help="Hostname or IP to trace"),
    max_hops: int = typer.Option(30, help="Maximum TTL / hop count"),
    geo: bool = typer.Option(True, help="Geolocate responding hops"),
    map: Optional[str] = typer.Option(None, "--map", help="Also save an HTML route map to this path"),
    backend: str = typer.Option("system", help="system | scapy"),
):
    """Run a traceroute to TARGET, optionally geolocating hops and rendering a map."""
    hops = run_traceroute(target, max_hops=max_hops, backend=backend)
    if geo:
        with console.status("Geolocating hops..."):
            hops = enrich_hops_with_geo(hops)

    from rich.table import Table

    table = Table(title=f"Traceroute: {target}")
    table.add_column("Hop", justify="right")
    table.add_column("IP")
    table.add_column("RTT (ms)", justify="right")
    table.add_column("City")
    table.add_column("Country")
    for h in hops:
        table.add_row(
            str(h.hop), h.ip or "*",
            f"{h.rtt_ms:.1f}" if h.rtt_ms is not None else "-",
            h.city or "-", h.country or "-",
        )
    console.print(table)
    db.save_traceroute(target, datetime.now(timezone.utc).isoformat(), hops)

    if map:
        path = mapviz.save_map_html(hops, map, target=target)
        console.print(f"[green]Route map saved to[/green] {path}")


@app.command(name="map")
def map_cmd(
    target: str = typer.Argument(..., help="Hostname or IP to trace and map"),
    out: str = typer.Option("nettrace_route.html", "--out", help="Output HTML path"),
    max_hops: int = typer.Option(30),
):
    """Trace TARGET and render the route directly to an interactive world map."""
    hops = run_traceroute(target, max_hops=max_hops)
    with console.status("Geolocating hops..."):
        hops = enrich_hops_with_geo(hops)
    path = mapviz.save_map_html(hops, out, target=target)
    console.print(f"[green]Route map saved to[/green] {path}")


@app.command()
def export(
    dataset: str = typer.Argument(..., help="connections | traceroute"),
    format: str = typer.Option("json", "--format", "-f", help="json | csv | geojson | kml | html"),
    out: str = typer.Option(..., "--out", "-o", help="Output file path"),
    target: Optional[str] = typer.Option(None, help="Required for traceroute dataset: host/IP that was traced"),
):
    """Export captured data to disk in the requested format."""
    if dataset == "connections":
        conns = netinfo.list_connections()
        path = _export_dataset(conns, format, out, conns_mode=True)
    elif dataset == "traceroute":
        if not target:
            console.print("[red]--target is required when exporting traceroute data[/red]")
            raise typer.Exit(code=1)
        hops = run_traceroute(target)
        hops = enrich_hops_with_geo(hops)
        path = _export_dataset(hops, format, out, target=target)
    else:
        console.print(f"[red]Unknown dataset: {dataset}[/red]")
        raise typer.Exit(code=1)

    console.print(f"[green]Exported to[/green] {path}")


def _export_dataset(items, format: str, out: str, target: str = "", conns_mode: bool = False):
    format = format.lower()
    if format == "json":
        return exporter.export_json(items, out)
    if format == "csv":
        return exporter.export_csv(items, out)
    if format == "geojson":
        return exporter.export_geojson(items, out, target=target)
    if format == "kml":
        return exporter.export_kml(items, out, target=target)
    if format == "html":
        if conns_mode:
            return exporter.export_connections_html(items, out)
        return exporter.export_route_map_html(items, out, target=target)
    console.print(f"[red]Unsupported format: {format}[/red]")
    raise typer.Exit(code=1)


def _interactive_export():
    import questionary

    dataset = questionary.select("Export what?", choices=["connections", "traceroute"]).ask()
    fmt = questionary.select(
        "Format?", choices=["json", "csv", "geojson", "kml", "html"]
    ).ask()
    out = typer.prompt("Output path")
    target = None
    if dataset == "traceroute":
        target = typer.prompt("Target host/IP")
    try:
        if dataset == "connections":
            path = _export_dataset(netinfo.list_connections(), fmt, out, conns_mode=True)
        else:
            hops = enrich_hops_with_geo(run_traceroute(target))
            path = _export_dataset(hops, fmt, out, target=target)
        console.print(f"[green]Exported to[/green] {path}")
    except Exception as exc:  # noqa: BLE001
        console.print(f"[red]Export failed: {exc}[/red]")


def main():
    app()


if __name__ == "__main__":
    main()
