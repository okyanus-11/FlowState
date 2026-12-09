"""Lightweight local system telemetry for the FlowState status panel."""
from __future__ import annotations

import os


def system_snapshot() -> dict[str, str]:
    snapshot = {"cpu_percent": "n/a", "memory_percent": "n/a",
                "memory_used_gib": "n/a", "memory_total_gib": "n/a"}
    try:
        import psutil
        memory = psutil.virtual_memory()
        snapshot.update({
            "cpu_percent": f"{psutil.cpu_percent(interval=None):.0f}%",
            "memory_percent": f"{memory.percent:.0f}%",
            "memory_used_gib": f"{memory.used / (1024 ** 3):.1f}",
            "memory_total_gib": f"{memory.total / (1024 ** 3):.1f}",
        })
    except ImportError:
        pass
    try:
        from flowstate.runtime import nvidia_smi_summary
        gpu = nvidia_smi_summary()
        if gpu:
            snapshot["gpu"] = (
                f"{gpu['name']} · {gpu['utilization_percent']}% · "
                f"{gpu['memory_used_mib']}/{gpu['memory_total_mib']} MiB"
            )
        else:
            snapshot["gpu"] = "GPU telemetry unavailable"
    except (OSError, KeyError, TypeError):
        snapshot["gpu"] = "GPU telemetry unavailable"
    return snapshot
