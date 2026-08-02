"""
Async live traffic monitor. Polls OS-level interface counters at a
fixed interval and yields rate-of-change samples, which the CLI /
dashboard layers render as live incoming/outgoing throughput.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import AsyncIterator, Optional

import psutil

from .models import TrafficSample


class TrafficMonitor:
    """Polls psutil.net_io_counters and computes bytes/sec rates."""

    def __init__(self, interval: float = 1.0, interface: Optional[str] = None):
        self.interval = interval
        self.interface = interface
        self._prev_sent: Optional[int] = None
        self._prev_recv: Optional[int] = None

    def _read_counters(self):
        if self.interface:
            stats = psutil.net_io_counters(pernic=True)
            if self.interface not in stats:
                raise ValueError(f"Unknown network interface: {self.interface}")
            io = stats[self.interface]
        else:
            io = psutil.net_io_counters()
        return io.bytes_sent, io.bytes_recv

    async def stream(self) -> AsyncIterator[TrafficSample]:
        """Yield a TrafficSample every `interval` seconds until cancelled."""
        sent, recv = self._read_counters()
        self._prev_sent, self._prev_recv = sent, recv

        while True:
            await asyncio.sleep(self.interval)
            sent, recv = self._read_counters()

            send_rate = max(0, sent - self._prev_sent) / self.interval
            recv_rate = max(0, recv - self._prev_recv) / self.interval
            self._prev_sent, self._prev_recv = sent, recv

            yield TrafficSample(
                timestamp=datetime.now(timezone.utc).isoformat(),
                bytes_sent=sent,
                bytes_recv=recv,
                send_rate_bps=send_rate,
                recv_rate_bps=recv_rate,
            )


def human_bytes_per_sec(rate: float) -> str:
    """Format a bytes/sec float as a human readable throughput string."""
    units = ["B/s", "KB/s", "MB/s", "GB/s"]
    value = float(rate)
    for unit in units:
        if value < 1024.0:
            return f"{value:.1f} {unit}"
        value /= 1024.0
    return f"{value:.1f} TB/s"
