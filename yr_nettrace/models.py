"""Typed data structures shared across YR NetTrace CLI modules."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Optional


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Connection:
    """A single active network connection/socket on the host."""

    fd: Optional[int]
    family: str            # "IPv4" / "IPv6"
    type: str              # "TCP" / "UDP"
    laddr_ip: str
    laddr_port: Optional[int]
    raddr_ip: Optional[str]
    raddr_port: Optional[int]
    status: str             # ESTABLISHED, LISTEN, TIME_WAIT, ...
    pid: Optional[int]
    process_name: Optional[str]
    process_exe: Optional[str]
    bytes_sent: int = 0
    bytes_recv: int = 0
    first_seen: str = field(default_factory=_now_iso)
    last_seen: str = field(default_factory=_now_iso)

    def key(self) -> str:
        return f"{self.laddr_ip}:{self.laddr_port}-{self.raddr_ip}:{self.raddr_port}-{self.type}"

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class TraceHop:
    """A single hop returned by a traceroute."""

    hop: int
    ip: Optional[str]
    hostname: Optional[str]
    rtt_ms: Optional[float]
    lat: Optional[float] = None
    lon: Optional[float] = None
    city: Optional[str] = None
    country: Optional[str] = None
    isp: Optional[str] = None
    is_private: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class TrafficSample:
    """A point-in-time snapshot of interface throughput."""

    timestamp: str
    bytes_sent: int
    bytes_recv: int
    send_rate_bps: float
    recv_rate_bps: float

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ProcessUsage:
    """Aggregate traffic attributed to a single process."""

    pid: int
    name: str
    connection_count: int
    bytes_sent: int
    bytes_recv: int

    def to_dict(self) -> dict:
        return asdict(self)
