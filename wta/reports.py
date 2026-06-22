from __future__ import annotations

from datetime import datetime
from pathlib import Path

from .models import DiagnosticResult, RepairResult
from .system_info import SystemInfoCollector


class ReportManager:
    def __init__(self) -> None:
        self.system_info = SystemInfoCollector()
        self.results: list[DiagnosticResult] = []
        self.repairs: list[RepairResult] = []

    def add_result(self, result: DiagnosticResult) -> None:
        self.results.append(result)

    def add_results(self, results: list[DiagnosticResult]) -> None:
        self.results.extend(results)

    def add_repair(self, repair: RepairResult) -> None:
        self.repairs.append(repair)

    def clear(self) -> None:
        self.results.clear()
        self.repairs.clear()

    def generate_text(self) -> str:
        lines = [
            "Windows Troubleshooting Assistant Report",
            "=" * 45,
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            "Device Information",
            "-" * 18,
        ]
        for key, value in self.system_info.get_basic_info().items():
            lines.append(f"{key}: {value}")

        lines.extend(["", "Detected Problems", "-" * 17])
        if not self.results:
            lines.append("No diagnostics have been run yet.")
        for item in self.results:
            lines.extend(
                [
                    "",
                    f"[{item.severity}] {item.title}",
                    f"Category: {item.category}",
                    f"Time: {item.timestamp.strftime('%Y-%m-%d %H:%M:%S')}",
                    f"Summary: {item.summary}",
                    "Details:",
                    *[f"  - {detail}" for detail in item.details],
                    "Recommended Fixes:",
                    *[f"  - {suggestion}" for suggestion in item.suggestions],
                ]
            )

        lines.extend(["", "Repair Status", "-" * 13])
        if not self.repairs:
            lines.append("No repair actions have been run.")
        for repair in self.repairs:
            status = "Success" if repair.success else "Needs attention"
            lines.extend(
                [
                    "",
                    f"{repair.title}: {status}",
                    f"Time: {repair.timestamp.strftime('%Y-%m-%d %H:%M:%S')}",
                    repair.message,
                    *[f"  - {detail}" for detail in repair.details if detail],
                ]
            )
        return "\n".join(lines)

    def export_txt(self, path: str | Path) -> Path:
        target = Path(path)
        target.write_text(self.generate_text(), encoding="utf-8")
        return target
