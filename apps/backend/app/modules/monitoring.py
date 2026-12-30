"""Local API process/host observations, not invented infrastructure telemetry."""

import time
from datetime import UTC, datetime

import psutil

from ..core.errors import AppError


def runtime_health(identity, started_at):
    if (
        not identity["profile"].get("is_active")
        or identity["profile"]["role"] != "system_admin"
    ):
        raise AppError("Chỉ Admin hệ thống được xem số liệu vận hành.", 403)
    memory = psutil.virtual_memory()
    return {
        "measured_at": datetime.now(UTC).isoformat(),
        "host_cpu_percent": psutil.cpu_percent(interval=0.1),
        "host_memory_percent": memory.percent,
        "host_memory_available_mb": round(memory.available / 1048576, 1),
        "api_memory_mb": round(psutil.Process().memory_info().rss / 1048576, 1),
        "api_uptime_seconds": int(time.monotonic() - started_at),
    }
