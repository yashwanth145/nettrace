"""
Host network introspection: active connections, owning processes,
and bandwidth counters. Built on top of psutil so it works cross
platform (Linux / macOS / Windows) without requiring raw sockets
for the basic feature set.

Elevated privileges (root/Administrator) unlock resolution of remote
process owners on some platforms, but the tool degrades gracefully
without them.
"""
from __future__ import annotations

import socket
from typing import Dict, List, Optional

import psutil

from .models import Connection, ProcessUsage, TrafficSample

_FAMILY_MAP = {
    socket.AF_INET: "IPv4",
    getattr(socket, "AF_INET6", -1): "IPv6",
}

_TYPE_MAP = {
    socket.SOCK_STREAM: "TCP",
    socket.SOCK_DGRAM: "UDP",
}

_process_name_cache: Dict[int, str] = {}


def _process_name(pid: Optional[int]) -> Optional[str]:
    if not pid:
        return None
    if pid in _process_name_cache:
        return _process_name_cache[pid]
    try:
        name = psutil.Process(pid).name()
    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
        name = None
    if name:
        _process_name_cache[pid] = name
    return name


def _process_exe(pid: Optional[int]) -> Optional[str]:
    if not pid:
        return None
    try:
        return psutil.Process(pid).exe()
    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, FileNotFoundError):
        return None


def list_connections(kind: str = "inet") -> List[Connection]:
    """Return all current connections known to the OS via psutil.

    kind: passed straight to psutil.net_connections ("inet", "tcp", "udp", "all")
    """
    results: List[Connection] = []
    try:
        raw = psutil.net_connections(kind=kind)
    except (psutil.AccessDenied, PermissionError):
        # Fall back to per-process view, which needs no elevated rights
        # on most platforms for the caller's own processes at least.
        raw = []
        for proc in psutil.process_iter(["pid"]):
            try:
                raw.extend(proc.connections(kind=kind))
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

    for c in raw:
        laddr_ip, laddr_port = (c.laddr.ip, c.laddr.port) if c.laddr else (None, None)
        raddr_ip, raddr_port = (c.raddr.ip, c.raddr.port) if c.raddr else (None, None)
        family = _FAMILY_MAP.get(c.family, str(c.family))
        conn_type = _TYPE_MAP.get(c.type, str(c.type))
        results.append(
            Connection(
                fd=c.fd if c.fd != -1 else None,
                family=family,
                type=conn_type,
                laddr_ip=laddr_ip or "",
                laddr_port=laddr_port,
                raddr_ip=raddr_ip,
                raddr_port=raddr_port,
                status=c.status,
                pid=c.pid,
                process_name=_process_name(c.pid),
                process_exe=_process_exe(c.pid),
            )
        )
    return results


def active_remote_connections() -> List[Connection]:
    """Connections that have a remote peer (i.e. not just LISTEN sockets)."""
    return [c for c in list_connections() if c.raddr_ip]


def bandwidth_snapshot() -> TrafficSample:
    """Instantaneous cumulative counters; use TrafficMonitor for rates."""
    io = psutil.net_io_counters()
    from datetime import datetime, timezone

    return TrafficSample(
        timestamp=datetime.now(timezone.utc).isoformat(),
        bytes_sent=io.bytes_sent,
        bytes_recv=io.bytes_recv,
        send_rate_bps=0.0,
        recv_rate_bps=0.0,
    )


def top_processes_by_connections(limit: int = 10) -> List[ProcessUsage]:
    """Rank processes by number of open connections (proxy for activity
    when true per-socket byte counters aren't available on the platform).
    """
    counts: Dict[int, int] = {}
    for c in list_connections():
        if c.pid:
            counts[c.pid] = counts.get(c.pid, 0) + 1

    usage = []
    for pid, count in counts.items():
        name = _process_name(pid) or "unknown"
        usage.append(ProcessUsage(pid=pid, name=name, connection_count=count, bytes_sent=0, bytes_recv=0))

    usage.sort(key=lambda u: u.connection_count, reverse=True)
    return usage[:limit]


def resolve_hostname(ip: str) -> Optional[str]:
    try:
        return socket.gethostbyaddr(ip)[0]
    except (socket.herror, socket.gaierror, OSError):
        return None
