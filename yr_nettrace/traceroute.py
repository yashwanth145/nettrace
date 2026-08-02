"""
Traceroute analysis.

Two backends are supported:

1. System backend (default, no elevated privileges beyond what the
   OS's own traceroute/tracert binary needs): shells out to the
   platform traceroute utility and parses its output.

2. Scapy backend (optional, requires the `scapy` package and usually
   root/Administrator + raw socket permissions): sends incrementing
   TTL probes itself for finer control over probe count/timeout.

Only hops that respond are geolocated later by geolocate.py. Private
/ reserved IP ranges are flagged and skipped for geolocation since
they carry no meaningful public location.
"""
from __future__ import annotations

import ipaddress
import platform
import re
import shutil
import subprocess
from typing import List, Optional

from .models import TraceHop

_IPV4_RE = re.compile(r"\b(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})\b")


def is_private_ip(ip: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip)
        return addr.is_private or addr.is_loopback or addr.is_link_local or addr.is_reserved
    except ValueError:
        return False


def _system_traceroute_cmd(target: str, max_hops: int) -> List[str]:
    system = platform.system().lower()
    if system == "windows":
        return ["tracert", "-h", str(max_hops), "-d", target]
    # Linux / macOS
    if shutil.which("traceroute"):
        return ["traceroute", "-n", "-m", str(max_hops), target]
    if shutil.which("tracepath"):
        return ["tracepath", "-m", str(max_hops), target]
    raise RuntimeError(
        "No traceroute utility found on this system. Install `traceroute` "
        "(Linux/macOS) or ensure `tracert` is available (Windows)."
    )


def run_system_traceroute(target: str, max_hops: int = 30, timeout: int = 60) -> List[TraceHop]:
    """Shell out to the OS traceroute utility and parse hop IPs + RTTs."""
    cmd = _system_traceroute_cmd(target, max_hops)
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        output = proc.stdout
    except FileNotFoundError as exc:
        raise RuntimeError(f"Traceroute command not found: {cmd[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        output = exc.stdout or ""

    return parse_traceroute_output(output)


def parse_traceroute_output(output: str) -> List[TraceHop]:
    hops: List[TraceHop] = []
    for line in output.splitlines():
        line = line.strip()
        if not line or not line[0].isdigit():
            continue
        parts = line.split()
        try:
            hop_num = int(parts[0])
        except ValueError:
            continue

        ip_match = _IPV4_RE.search(line)
        ip = ip_match.group(1) if ip_match else None

        rtt = None
        rtt_match = re.search(r"([\d.]+)\s*ms", line)
        if rtt_match:
            try:
                rtt = float(rtt_match.group(1))
            except ValueError:
                rtt = None

        timed_out = "*" in parts and ip is None

        hops.append(
            TraceHop(
                hop=hop_num,
                ip=ip,
                hostname=None,
                rtt_ms=rtt,
                is_private=is_private_ip(ip) if ip else False,
            )
        )
        if timed_out:
            continue
    return hops


def run_scapy_traceroute(target: str, max_hops: int = 30, timeout: float = 2.0) -> List[TraceHop]:
    """Optional high-control backend using scapy. Typically needs root."""
    try:
        from scapy.all import IP, ICMP, sr1  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "scapy is not installed. Run `pip install scapy` and retry, "
            "or use the system traceroute backend instead."
        ) from exc

    hops: List[TraceHop] = []
    for ttl in range(1, max_hops + 1):
        pkt = IP(dst=target, ttl=ttl) / ICMP()
        reply = sr1(pkt, verbose=0, timeout=timeout)
        if reply is None:
            hops.append(TraceHop(hop=ttl, ip=None, hostname=None, rtt_ms=None))
            continue

        rtt_ms = None
        ip_addr = reply.src
        hops.append(
            TraceHop(
                hop=ttl,
                ip=ip_addr,
                hostname=None,
                rtt_ms=rtt_ms,
                is_private=is_private_ip(ip_addr),
            )
        )
        if ip_addr == target:
            break
    return hops


def traceroute(target: str, max_hops: int = 30, backend: str = "system") -> List[TraceHop]:
    """Run a traceroute to `target` using the requested backend.

    backend: "system" (default) or "scapy"
    """
    if backend == "scapy":
        return run_scapy_traceroute(target, max_hops=max_hops)
    return run_system_traceroute(target, max_hops=max_hops)
