"""
Interactive dashboard: the arrow-key menu shown when the CLI is run
with no subcommand, plus the Rich live-updating tables used by the
"live traffic" and "bandwidth statistics" actions.
"""
from __future__ import annotations

import asyncio

import questionary
from questionary import Style
from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from . import netinfo
from .live_monitor import TrafficMonitor, human_bytes_per_sec

console = Console()

BANNER = r"""
╔══════════════════════════════════════════════════════╗
║                  YR NETTRACE CLI                      ║
║     Network Traffic Monitor & Route Visualizer        ║
╚══════════════════════════════════════════════════════╝
"""

_MENU_STYLE = Style(
    [
        ("qmark", "fg:#3182ce bold"),
        ("question", "bold"),
        ("pointer", "fg:#3182ce bold"),
        ("highlighted", "fg:#3182ce bold"),
        ("selected", "fg:#2b6cb0"),
    ]
)

MENU_CHOICES = [
    "Live incoming traffic",
    "Live outgoing traffic",
    "Active connections",
    "Inspect packet flows",
    "Trace selected connection",
    "Generate world route map",
    "View bandwidth statistics",
    "Export captured traffic",
    "Quit",
]


def show_banner() -> None:
    console.print(Text(BANNER, style="bold cyan"))


def main_menu() -> str:
    show_banner()
    choice = questionary.select(
        "Select an action:",
        choices=MENU_CHOICES,
        style=_MENU_STYLE,
    ).ask()
    return choice or "Quit"


def connections_table(direction: str = "all") -> Table:
    conns = netinfo.list_connections()
    if direction == "incoming":
        conns = [c for c in conns if c.status == "ESTABLISHED" and c.laddr_port]
    elif direction == "outgoing":
        conns = [c for c in conns if c.raddr_ip]

    table = Table(title=f"Connections ({direction})", expand=True)
    table.add_column("Proto", style="cyan", width=6)
    table.add_column("Local", style="white")
    table.add_column("Remote", style="white")
    table.add_column("Status", style="yellow")
    table.add_column("PID", justify="right")
    table.add_column("Process", style="green")

    for c in conns[:200]:
        table.add_row(
            c.type,
            f"{c.laddr_ip}:{c.laddr_port or ''}",
            f"{c.raddr_ip}:{c.raddr_port}" if c.raddr_ip else "-",
            c.status,
            str(c.pid or "-"),
            c.process_name or "-",
        )
    return table


def show_active_connections() -> None:
    console.print(connections_table("all"))


def select_connection():
    """Let the user arrow-key select one active remote connection to trace."""
    conns = netinfo.active_remote_connections()
    if not conns:
        console.print("[yellow]No active remote connections found.[/yellow]")
        return None

    choices = [
        questionary.Choice(
            title=f"{c.type}  {c.laddr_ip}:{c.laddr_port} -> {c.raddr_ip}:{c.raddr_port}  "
                  f"[{c.process_name or 'unknown'}]",
            value=c,
        )
        for c in conns
    ]
    return questionary.select("Select a connection to trace:", choices=choices, style=_MENU_STYLE).ask()


async def _live_traffic_loop(direction_label: str) -> None:
    monitor = TrafficMonitor(interval=1.0)

    def render(sample) -> Panel:
        body = Text()
        body.append(f"⬇ Download: {human_bytes_per_sec(sample.recv_rate_bps)}\n", style="bold green")
        body.append(f"⬆ Upload:   {human_bytes_per_sec(sample.send_rate_bps)}\n", style="bold cyan")
        body.append(f"\nTotal received: {sample.bytes_recv / 1e6:.1f} MB\n")
        body.append(f"Total sent:     {sample.bytes_sent / 1e6:.1f} MB\n")
        return Panel(body, title=f"Live {direction_label} traffic  (Ctrl+C to stop)", border_style="blue")

    with Live(console=console, refresh_per_second=4) as live:
        async for sample in monitor.stream():
            live.update(render(sample))


def run_live_traffic(direction_label: str) -> None:
    try:
        asyncio.run(_live_traffic_loop(direction_label))
    except KeyboardInterrupt:
        console.print("\n[dim]Stopped.[/dim]")
