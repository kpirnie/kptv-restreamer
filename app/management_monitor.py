#!/usr/bin/env python3
"""
Management Monitoring Module

Tracks process metrics and a bounded view of application events.

@package KPTV_Restreamer
@author Kevin Pirnie <me@kpirnie.com>
@copyright Copyright (c) 2026
"""

# setup the imports
import logging
import os
import time
from collections import deque
from pathlib import Path


class OperationalLogs(logging.Handler):

    """Retain known event descriptions without copying request or upstream values."""

    descriptions = {
        "Cannot refresh ": "Source refresh blocked by its connection limit",
        "No streams returned from ": "Source returned no streams; previous list retained",
        "Refreshed ": "Source channel list refreshed",
        "Timeout fetching streams from ": "Source refresh timed out",
        "Failed to refresh streams from ": "Source refresh failed",
        "Grouped ": "Channel groups rebuilt",
        "Serving stream ": "Client connected to a cached stream",
        "Error in consumer ": "Downstream client stream failed",
        "Error in refresh loop: ": "Scheduled refresh failed",
        "Source ": "Stream source event",
    }

    def __init__(self):

        super().__init__()
        self.events: deque[dict] = deque(maxlen=250)

    def emit(self, record: logging.LogRecord) -> None:

        if not record.name.startswith("app."):
            return
        # dynamic log messages in legacy modules can contain credential-bearing URLs
        template = str(record.msg)
        message = next((text for prefix, text in self.descriptions.items()
                        if template.startswith(prefix)), None)
        if message is None:
            if record.levelno < logging.WARNING:
                return
            message = "Application warning" if record.levelno < logging.ERROR else "Application error"
        self.events.append({"time": record.created, "level": record.levelname,
                            "component": record.name, "message": message})

    def snapshot(self) -> list[dict]:

        self.acquire()
        try:
            return list(reversed(self.events))
        finally:
            self.release()


class ProcessMetrics:

    """Sample downstream payload throughput, process CPU and Linux resident memory."""

    def __init__(self):

        self.previous = (time.monotonic(), time.process_time(), 0)
        self.last = {"cpu_percent": None, "bytes_per_second": None, "memory_bytes": None}

    def sample(self, bytes_sent: int) -> dict:

        now, cpu = time.monotonic(), time.process_time()
        before, before_cpu, before_bytes = self.previous
        elapsed = now - before
        if elapsed >= 1:
            self.last["cpu_percent"] = round(100 * (cpu - before_cpu) / elapsed, 1)
            self.last["bytes_per_second"] = max(0, bytes_sent - before_bytes) / elapsed
            self.previous = (now, cpu, bytes_sent)
            try:
                statm = Path("/proc/self/statm").read_text().split()
                self.last["memory_bytes"] = int(statm[1]) * os.sysconf("SC_PAGE_SIZE")
            except (OSError, ValueError, IndexError, AttributeError):
                self.last["memory_bytes"] = None
        return self.last.copy()


class AccessLogFilter(logging.Filter):

    """Remove credentials and opaque identifiers from Uvicorn request targets."""

    def filter(self, record: logging.LogRecord) -> bool:

        if not isinstance(record.args, tuple) or len(record.args) != 5:
            return True
        peer, method, target, version, status = record.args
        path = str(target).partition("?")[0]
        for prefix in ("/live/", "/movie/", "/series/", "/stream/", "/manage/api/clients/"):
            position = path.find(prefix)
            if position >= 0:
                path = path[:position] + prefix + "[redacted]"
                break
        record.args = (peer, method, path, version, status)
        return True
