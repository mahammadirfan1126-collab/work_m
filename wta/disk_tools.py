from __future__ import annotations

import os
from pathlib import Path

import psutil

from .models import DiagnosticResult, RepairResult
from .utils import run_command, run_powershell, severity_from_score, truncate_lines


class DiskRecoveryTools:
    tools = [
        "Auto-Deleting File Detection",
        "Data Recovery Scanner",
        "Low-Level Format Information",
        "Disk Detection",
        "Disk Health Checking",
        "Disk Scanning",
        "Disk Repair",
    ]

    def list_drives(self) -> list[str]:
        drives = []
        for part in psutil.disk_partitions(all=False):
            if os.name == "nt" and not part.device:
                continue
            usage_label = ""
            try:
                usage = psutil.disk_usage(part.mountpoint)
                usage_label = f" - {usage.percent}% used, {usage.free / (1024**3):.1f} GB free"
            except Exception:
                usage_label = " - usage unavailable"
            drives.append(f"{part.device} ({part.fstype or 'Unknown'}){usage_label}")
        return drives or ["C:\\ (default system drive)"]

    def normalize_drive(self, label: str) -> str:
        if not label:
            return os.environ.get("SystemDrive", "C:") + "\\"
        return label.split()[0]

    def run_tool(self, tool_name: str, drive_label: str) -> DiagnosticResult:
        drive = self.normalize_drive(drive_label)
        if tool_name == "Auto-Deleting File Detection":
            return self.detect_auto_delete(drive)
        if tool_name == "Data Recovery Scanner":
            return self.data_recovery_scan(drive)
        if tool_name == "Low-Level Format Information":
            return self.low_level_format_info(drive)
        if tool_name == "Disk Detection":
            return self.disk_detection(drive)
        if tool_name == "Disk Health Checking":
            return self.disk_health(drive)
        if tool_name == "Disk Scanning":
            return self.disk_scan(drive)
        if tool_name == "Disk Repair":
            return self.disk_repair_preview(drive)
        return DiagnosticResult(tool_name, "Disk & Recovery Tools", "Low", "Unknown disk tool.", suggestions=["Choose a supported tool."])

    def detect_auto_delete(self, drive: str) -> DiagnosticResult:
        suspicious = []
        recycle = Path(drive) / "$Recycle.Bin"
        if recycle.exists():
            suspicious.append("Recycle Bin exists and can be inspected with Administrator permissions.")
        ok, output = run_powershell("Get-MpPreference | Select-Object DisableRealtimeMonitoring,ExclusionPath | Format-List", timeout=15)
        return DiagnosticResult(
            "Auto-Deleting File Detection",
            "Disk & Recovery Tools",
            "Medium" if suspicious else "Low",
            "Checked common causes of files disappearing.",
            [*suspicious, *truncate_lines(output if ok else output)],
            ["Check Windows Security Protection History.", "Review OneDrive sync and Storage Sense settings.", "Scan for malware.", "Create a backup before making changes."],
        )

    def data_recovery_scan(self, drive: str) -> DiagnosticResult:
        details = []
        try:
            root = Path(drive)
            sample = list(root.glob("*"))[:30]
            details = [f"Visible root items sampled: {len(sample)}", *[item.name for item in sample[:20]]]
        except Exception as exc:
            details = [f"Unable to sample drive: {exc}"]
        return DiagnosticResult(
            "Data Recovery Scanner",
            "Disk & Recovery Tools",
            "Medium",
            "Performed a non-destructive scan. Deep deleted-file recovery requires specialized tools.",
            details,
            ["Stop writing new files to the affected drive.", "Use File History, OneDrive recycle bin, or Previous Versions.", "Try Windows File Recovery from Microsoft Store for deleted files.", "For critical data, contact a professional recovery lab."],
        )

    def low_level_format_info(self, drive: str) -> DiagnosticResult:
        return DiagnosticResult(
            "Low-Level Format Information",
            "Disk & Recovery Tools",
            "Critical",
            "Low-level formatting is destructive and is not executed by this assistant.",
            [f"Selected drive: {drive}", "Modern drives should normally be securely erased only with vendor tools."],
            ["Back up all data first.", "Use Windows Disk Management for normal formatting.", "Use manufacturer tools for secure erase.", "Do not format a drive you need to recover."],
        )

    def disk_detection(self, drive: str) -> DiagnosticResult:
        ok, output = run_powershell("Get-Disk | Select Number,FriendlyName,HealthStatus,OperationalStatus,Size | Format-Table -AutoSize", timeout=20)
        return DiagnosticResult("Disk Detection", "Disk & Recovery Tools", "Low", "Detected disks through Windows storage APIs.", truncate_lines(output if ok else output, 20), ["If a disk is missing, check cables, BIOS/UEFI, Device Manager, and Disk Management."])

    def disk_health(self, drive: str) -> DiagnosticResult:
        ok, output = run_powershell("Get-PhysicalDisk | Select FriendlyName,HealthStatus,OperationalStatus,MediaType,Size | Format-Table -AutoSize", timeout=20)
        score = 70 if "Unhealthy" in output or "Warning" in output else 20
        return DiagnosticResult("Disk Health Checking", "Disk & Recovery Tools", severity_from_score(score), "Disk health status checked.", truncate_lines(output if ok else output, 20), ["Back up important data immediately if health is Warning or Unhealthy.", "Check SMART details with the drive manufacturer's utility.", "Replace failing drives."])

    def disk_scan(self, drive: str) -> DiagnosticResult:
        volume = drive.rstrip("\\")
        ok, output = run_command(["chkdsk", volume], timeout=90)
        score = 55 if "errors" in output.lower() and "no problems" not in output.lower() else 25
        return DiagnosticResult("Disk Scanning", "Disk & Recovery Tools", severity_from_score(score), "Read-only CHKDSK scan completed.", truncate_lines(output if ok else output, 25), ["Run repair only after backing up important files.", "Close open files before repair.", "Schedule repair at restart for system drive."])

    def disk_repair_preview(self, drive: str) -> DiagnosticResult:
        return DiagnosticResult(
            "Disk Repair",
            "Disk & Recovery Tools",
            "High",
            "Repair is available but requires confirmation and may require Administrator permissions.",
            [f"Selected drive: {drive}", "Command: chkdsk <drive> /f"],
            ["Back up important files first.", "Repair can take a long time.", "System drive repairs are usually scheduled for restart."],
            True,
            f"chkdsk_fix:{drive}",
        )

    def repair_disk(self, drive: str) -> RepairResult:
        volume = drive.rstrip("\\")
        ok, output = run_command(["chkdsk", volume, "/f"], timeout=120)
        return RepairResult(ok, "CHKDSK Repair", "CHKDSK repair command finished or was scheduled.", truncate_lines(output, 30))
