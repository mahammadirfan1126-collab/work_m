from __future__ import annotations

import os
import platform
import socket
from datetime import datetime

import psutil

from .utils import run_command, run_powershell


class SystemInfoCollector:
    def get_basic_info(self) -> dict[str, str]:
        return {
            "Computer Name": socket.gethostname(),
            "User": os.environ.get("USERNAME", "Unknown"),
            "OS": f"{platform.system()} {platform.release()} {platform.version()}",
            "Architecture": platform.machine(),
            "Processor": platform.processor() or "Unknown",
            "Python": platform.python_version(),
            "Boot Time": datetime.fromtimestamp(psutil.boot_time()).strftime("%Y-%m-%d %H:%M:%S"),
        }

    def get_dashboard_metrics(self) -> dict[str, str | float | int | bool]:
        cpu = psutil.cpu_percent(interval=0.3)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\")
        battery = psutil.sensors_battery()
        network_online = self.has_internet()

        health_score = 100
        health_score -= max(0, int(cpu - 70))
        health_score -= max(0, int(memory.percent - 70))
        health_score -= max(0, int(disk.percent - 80))
        if battery and not battery.power_plugged and battery.percent < 25:
            health_score -= 12
        if not network_online:
            health_score -= 15
        health_score = max(0, min(100, health_score))

        return {
            "health_score": health_score,
            "cpu_percent": cpu,
            "ram_percent": memory.percent,
            "ram_used_gb": round(memory.used / (1024**3), 2),
            "ram_total_gb": round(memory.total / (1024**3), 2),
            "disk_percent": disk.percent,
            "disk_free_gb": round(disk.free / (1024**3), 2),
            "battery_status": self.format_battery(battery),
            "network_status": "Online" if network_online else "Offline or blocked",
        }

    def format_battery(self, battery: psutil._common.sbattery | None) -> str:
        if not battery:
            return "No battery detected"
        plugged = "Plugged in" if battery.power_plugged else "On battery"
        minutes = battery.secsleft // 60 if battery.secsleft and battery.secsleft > 0 else None
        estimate = f", approx. {minutes} min left" if minutes else ""
        return f"{battery.percent}% - {plugged}{estimate}"

    def has_internet(self) -> bool:
        try:
            socket.create_connection(("8.8.8.8", 53), timeout=2).close()
            return True
        except OSError:
            return False

    def ping_google_dns(self) -> tuple[bool, str]:
        return run_command(["ping", "-n", "2", "8.8.8.8"], timeout=10)

    def get_network_adapters(self) -> list[str]:
        ok, output = run_command(["ipconfig", "/all"], timeout=12)
        if ok and output:
            return [line.strip() for line in output.splitlines() if line.strip()][:80]
        return ["Adapter details unavailable.", output]

    def get_windows_services(self, names: list[str]) -> dict[str, str]:
        quoted = ",".join(f"'{name}'" for name in names)
        script = f"Get-Service -Name {quoted} -ErrorAction SilentlyContinue | Select-Object Name,Status | Format-Table -HideTableHeaders"
        ok, output = run_powershell(script, timeout=15)
        services: dict[str, str] = {}
        if ok:
            for line in output.splitlines():
                parts = line.split()
                if len(parts) >= 2:
                    services[parts[0]] = parts[1]
        return services
