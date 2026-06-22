from __future__ import annotations

import os
import shutil
from pathlib import Path

import psutil

from .models import DiagnosticResult, IssueDefinition, RepairResult
from .system_info import SystemInfoCollector
from .utils import run_command, run_powershell, severity_from_score, truncate_lines


class SystemTroubleshooter:
    def __init__(self) -> None:
        self.info = SystemInfoCollector()
        self.issues: list[IssueDefinition] = [
            IssueDefinition("Blue Screen (BSOD)", "Checks event logs and dump files.", self.detect_bsod),
            IssueDefinition("Startup/Autostart Problems", "Reviews startup folders and common autostart entries.", self.detect_startup),
            IssueDefinition("WiFi - No Internet Access", "Tests DNS reachability and adapter details.", self.detect_wifi_no_internet),
            IssueDefinition("WiFi - Slow Internet Connection", "Checks latency and network pressure.", self.detect_slow_internet),
            IssueDefinition("Headset/AirPods Connection Problems", "Checks Bluetooth service and audio devices.", self.detect_headset),
            IssueDefinition("Keyboard/Keystroke Errors", "Checks keyboard devices and accessibility toggles.", self.detect_keyboard),
            IssueDefinition("Screen Flickering", "Checks display driver events and refresh settings.", self.detect_screen_flicker),
            IssueDefinition("RAM Overuse / High Memory Usage", "Finds high memory use and top processes.", self.detect_ram),
            IssueDefinition("File Not Responding", "Finds unresponsive or high-resource processes.", self.detect_not_responding),
            IssueDefinition("Windows Update Failure", "Checks Windows Update services and recent errors.", self.detect_windows_update),
            IssueDefinition("System Overheating", "Reads available temperature sensors and CPU pressure.", self.detect_overheating),
            IssueDefinition("Battery Draining Quickly", "Checks battery status and power settings.", self.detect_battery),
            IssueDefinition("System Freezing/Hanging", "Checks disk, memory, and system error signals.", self.detect_freezing),
            IssueDefinition("Slow Performance", "Checks CPU, RAM, disk pressure, and startup load.", self.detect_slow_performance),
            IssueDefinition("Camera Not Detected", "Checks camera devices and privacy service.", self.detect_camera),
            IssueDefinition("Fingerprint Scanner Not Detected", "Checks biometric service and devices.", self.detect_fingerprint),
            IssueDefinition("Ghost Touch / Automatic Screen Touch", "Checks HID touch devices and recommends calibration.", self.detect_ghost_touch),
        ]

    def list_issue_names(self) -> list[str]:
        return [issue.name for issue in self.issues]

    def diagnose(self, issue_name: str) -> DiagnosticResult:
        for issue in self.issues:
            if issue.name == issue_name:
                return issue.detect()
        return DiagnosticResult(
            title=issue_name,
            category="System Troubleshooting",
            severity="Low",
            summary="Issue definition not found.",
            suggestions=["Choose a known issue from the list."],
        )

    def quick_scan(self) -> list[DiagnosticResult]:
        checks = [
            self.detect_wifi_no_internet,
            self.detect_ram,
            self.detect_windows_update,
            self.detect_slow_performance,
            self.detect_battery,
        ]
        return [check() for check in checks]

    def deep_scan(self) -> list[DiagnosticResult]:
        return [issue.detect() for issue in self.issues]

    def repair(self, fix_id: str | None) -> RepairResult:
        if fix_id == "flush_dns":
            ok1, out1 = run_command(["ipconfig", "/flushdns"], timeout=15)
            ok2, out2 = run_command(["netsh", "winsock", "reset"], timeout=20)
            return RepairResult(ok1 and ok2, "Network Reset", "DNS cache flushed. Restart Windows after Winsock reset.", [out1, out2])
        if fix_id == "start_update_services":
            services = ["wuauserv", "bits", "cryptsvc"]
            details = []
            success = True
            for service in services:
                ok, output = run_command(["sc", "start", service], timeout=15)
                success = success and (ok or "already been started" in output.lower())
                details.append(output)
            return RepairResult(success, "Windows Update Services", "Requested update services to start.", details)
        if fix_id == "clear_temp":
            temp_dir = Path(os.environ.get("TEMP", ""))
            deleted = 0
            errors = 0
            if temp_dir.exists():
                for child in temp_dir.iterdir():
                    try:
                        if child.is_dir():
                            shutil.rmtree(child, ignore_errors=True)
                        else:
                            child.unlink(missing_ok=True)
                        deleted += 1
                    except Exception:
                        errors += 1
            return RepairResult(True, "Temporary Files", f"Cleaned {deleted} temporary items. {errors} items were locked.", [])
        if fix_id == "restart_bluetooth":
            ok, output = run_command(["sc", "start", "bthserv"], timeout=15)
            return RepairResult(ok or "already" in output.lower(), "Bluetooth Service", "Requested Bluetooth service start.", [output])
        if fix_id == "open_powercfg":
            ok, output = run_command(["powercfg", "/energy", "/duration", "30"], timeout=45)
            return RepairResult(ok, "Power Efficiency Report", "Generated a Windows power efficiency report if permissions allowed.", [output])
        return RepairResult(False, "Repair unavailable", "No automatic repair is available for this item.", [])

    def detect_bsod(self) -> DiagnosticResult:
        dump_dir = Path(os.environ.get("SystemRoot", "C:\\Windows")) / "Minidump"
        dumps = list(dump_dir.glob("*.dmp")) if dump_dir.exists() else []
        ok, output = run_powershell(
            "Get-WinEvent -FilterHashtable @{LogName='System'; Level=1,2; Id=41,1001} -MaxEvents 8 | "
            "Select-Object TimeCreated,Id,ProviderName,Message | Format-List",
            timeout=25,
        )
        score = 80 if dumps or "BugCheck" in output else 25
        return DiagnosticResult(
            "Blue Screen (BSOD)",
            "System Troubleshooting",
            severity_from_score(score),
            "Crash indicators were found." if score >= 55 else "No strong recent BSOD indicators found.",
            [f"Crash dumps found: {len(dumps)}", *truncate_lines(output if ok else "Event log query failed: " + output)],
            ["Update display/storage drivers.", "Run Windows Memory Diagnostic.", "Check recent hardware or driver changes.", "Review minidump files with WinDbg Preview."],
            False,
        )

    def detect_startup(self) -> DiagnosticResult:
        startup_paths = [
            Path(os.environ.get("APPDATA", "")) / "Microsoft\\Windows\\Start Menu\\Programs\\Startup",
            Path(os.environ.get("ProgramData", "C:\\ProgramData")) / "Microsoft\\Windows\\Start Menu\\Programs\\Startup",
        ]
        startup_items = []
        for path in startup_paths:
            if path.exists():
                startup_items.extend([item.name for item in path.iterdir()])
        ok, output = run_powershell("Get-CimInstance Win32_StartupCommand | Select-Object Name,Command,Location | Format-Table -Wrap", timeout=20)
        score = 55 if len(startup_items) > 8 else 25
        return DiagnosticResult("Startup/Autostart Problems", "System Troubleshooting", severity_from_score(score), f"Found {len(startup_items)} startup-folder items.", startup_items[:20] + truncate_lines(output if ok else output, 10), ["Disable unnecessary startup apps in Task Manager.", "Remove unknown entries after verifying publisher.", "Scan suspicious startup commands with Windows Security."])

    def detect_wifi_no_internet(self) -> DiagnosticResult:
        online = self.info.has_internet()
        ping_ok, ping_output = self.info.ping_google_dns()
        score = 10 if online or ping_ok else 70
        return DiagnosticResult("WiFi - No Internet Access", "System Troubleshooting", severity_from_score(score), "Internet connectivity test passed." if score < 30 else "Internet connectivity test failed.", truncate_lines(ping_output) + self.info.get_network_adapters()[:12], ["Restart router and PC.", "Forget and reconnect to the WiFi network.", "Update wireless adapter driver.", "Run network reset if DNS or Winsock is corrupted."], True, "flush_dns")

    def detect_slow_internet(self) -> DiagnosticResult:
        ok, output = run_command(["ping", "-n", "5", "8.8.8.8"], timeout=15)
        score = 35
        if "Average" in output:
            try:
                average = int(output.split("Average =")[-1].split("ms")[0].strip())
                score = 65 if average > 180 else 30 if average > 80 else 15
            except Exception:
                score = 35
        counters = psutil.net_io_counters()
        return DiagnosticResult("WiFi - Slow Internet Connection", "System Troubleshooting", severity_from_score(score), "Latency check completed.", [*truncate_lines(output if ok else output), f"Bytes sent: {counters.bytes_sent:,}", f"Bytes received: {counters.bytes_recv:,}"], ["Move closer to router.", "Pause large downloads and cloud sync.", "Try 5 GHz WiFi if available.", "Update adapter drivers."])

    def detect_headset(self) -> DiagnosticResult:
        services = self.info.get_windows_services(["bthserv", "Audiosrv"])
        ok, output = run_powershell("Get-PnpDevice -Class Bluetooth,AudioEndpoint -ErrorAction SilentlyContinue | Select Status,Class,FriendlyName | Format-Table -Wrap", timeout=20)
        score = 60 if services.get("bthserv") not in ("Running", None) else 25
        return DiagnosticResult("Headset/AirPods Connection Problems", "System Troubleshooting", severity_from_score(score), "Bluetooth and audio devices checked.", [str(services), *truncate_lines(output if ok else output)], ["Remove and pair the device again.", "Start Bluetooth Support Service.", "Set headset as default output/input.", "Disable hands-free telephony if audio quality is poor."], True, "restart_bluetooth")

    def detect_keyboard(self) -> DiagnosticResult:
        ok, output = run_powershell("Get-PnpDevice -Class Keyboard -ErrorAction SilentlyContinue | Select Status,FriendlyName | Format-Table", timeout=15)
        sticky_ok, sticky_out = run_command(["reg", "query", r"HKCU\Control Panel\Accessibility\StickyKeys"], timeout=10)
        return DiagnosticResult("Keyboard/Keystroke Errors", "System Troubleshooting", "Medium" if "Error" in output else "Low", "Keyboard device and accessibility settings checked.", truncate_lines(output if ok else output) + truncate_lines(sticky_out if sticky_ok else sticky_out, 5), ["Test another keyboard.", "Turn off Sticky Keys, Filter Keys, and Toggle Keys.", "Update or reinstall keyboard driver.", "Check keyboard layout language."])

    def detect_screen_flicker(self) -> DiagnosticResult:
        ok, output = run_powershell("Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='Display'} -MaxEvents 8 | Select TimeCreated,Id,Message | Format-List", timeout=20)
        return DiagnosticResult("Screen Flickering", "System Troubleshooting", "Medium" if output else "Low", "Display events checked.", truncate_lines(output if ok else output), ["Update or roll back graphics driver.", "Test with external monitor.", "Change refresh rate in Display settings.", "Disable problematic overlay apps."])

    def detect_ram(self) -> DiagnosticResult:
        mem = psutil.virtual_memory()
        processes = sorted(psutil.process_iter(["name", "memory_percent"]), key=lambda p: p.info.get("memory_percent") or 0, reverse=True)[:8]
        details = [f"RAM usage: {mem.percent}% ({mem.used / (1024**3):.2f} GB of {mem.total / (1024**3):.2f} GB)"]
        details.extend([f"{p.info.get('name')}: {p.info.get('memory_percent') or 0:.1f}%" for p in processes])
        return DiagnosticResult("RAM Overuse / High Memory Usage", "System Troubleshooting", severity_from_score(int(mem.percent)), "Memory usage is high." if mem.percent > 80 else "Memory usage is within a normal range.", details, ["Close unused apps and browser tabs.", "Disable unnecessary startup apps.", "Scan for malware if unknown processes use high RAM.", "Consider adding RAM for heavy workloads."], True, "clear_temp")

    def detect_not_responding(self) -> DiagnosticResult:
        busy = []
        for proc in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent", "status"]):
            try:
                if proc.info.get("status") == psutil.STATUS_STOPPED or (proc.info.get("cpu_percent") or 0) > 50:
                    busy.append(f"{proc.info['name']} (PID {proc.info['pid']}) status={proc.info.get('status')}")
            except Exception:
                continue
        return DiagnosticResult("File Not Responding", "System Troubleshooting", "Medium" if busy else "Low", "Process responsiveness indicators checked.", busy[:15] or ["No obvious stuck processes found."], ["Wait before force-closing if saving a large file.", "Use Task Manager to end only the affected app.", "Check disk health if files freeze often."])

    def detect_windows_update(self) -> DiagnosticResult:
        services = self.info.get_windows_services(["wuauserv", "bits", "cryptsvc"])
        ok, output = run_powershell("Get-WinEvent -LogName System -MaxEvents 150 | Where-Object {$_.ProviderName -like '*WindowsUpdate*' -or $_.Message -like '*Windows Update*'} | Select -First 8 TimeCreated,Id,Message | Format-List", timeout=25)
        stopped = [name for name, status in services.items() if status != "Running"]
        score = 65 if stopped or "error" in output.lower() else 25
        return DiagnosticResult("Windows Update Failure", "System Troubleshooting", severity_from_score(score), "Windows Update services checked.", [str(services), *truncate_lines(output if ok else output)], ["Start Windows Update, BITS, and Cryptographic Services.", "Run Windows Update troubleshooter.", "Free disk space and retry updates.", "Use DISM and SFC for component store corruption."], True, "start_update_services")

    def detect_overheating(self) -> DiagnosticResult:
        temps = {}
        try:
            temps = psutil.sensors_temperatures()
        except Exception:
            temps = {}
        cpu = psutil.cpu_percent(interval=0.5)
        details = [f"CPU usage: {cpu}%"]
        for name, readings in temps.items():
            for reading in readings[:4]:
                details.append(f"{name}: {reading.current} C")
        score = 60 if cpu > 85 else 20
        return DiagnosticResult("System Overheating", "System Troubleshooting", severity_from_score(score), "Temperature sensors are often unavailable on Windows; CPU pressure was checked.", details, ["Clean vents and fans.", "Use a hard flat surface.", "Close heavy processes.", "Update BIOS/chipset utilities from the device maker."])

    def detect_battery(self) -> DiagnosticResult:
        battery = psutil.sensors_battery()
        if not battery:
            return DiagnosticResult("Battery Draining Quickly", "System Troubleshooting", "Low", "No battery detected.", ["Desktop systems usually do not expose battery status."], ["No action needed."])
        score = 65 if not battery.power_plugged and battery.percent < 30 else 25
        return DiagnosticResult("Battery Draining Quickly", "System Troubleshooting", severity_from_score(score), self.info.format_battery(battery), ["Battery report can be generated by repair action."], ["Lower screen brightness.", "Switch to Best power efficiency.", "Review startup/background apps.", "Generate a power efficiency report."], True, "open_powercfg")

    def detect_freezing(self) -> DiagnosticResult:
        disk = psutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\")
        mem = psutil.virtual_memory()
        ok, output = run_powershell("Get-WinEvent -FilterHashtable @{LogName='System'; Level=2} -MaxEvents 8 | Select TimeCreated,ProviderName,Id,Message | Format-List", timeout=20)
        score = max(int(mem.percent), int(disk.percent)) if (mem.percent > 80 or disk.percent > 90) else 35
        return DiagnosticResult("System Freezing/Hanging", "System Troubleshooting", severity_from_score(score), "Freeze indicators checked.", [f"RAM: {mem.percent}%", f"System disk: {disk.percent}%", *truncate_lines(output if ok else output)], ["Check disk health.", "Update graphics/storage drivers.", "Run SFC /scannow as Administrator.", "Reduce startup apps."])

    def detect_slow_performance(self) -> DiagnosticResult:
        cpu = psutil.cpu_percent(interval=0.5)
        mem = psutil.virtual_memory().percent
        disk = psutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\").percent
        score = int(max(cpu, mem, disk))
        return DiagnosticResult("Slow Performance", "System Troubleshooting", severity_from_score(score), "Performance pressure checked.", [f"CPU: {cpu}%", f"RAM: {mem}%", f"Disk: {disk}%"], ["Restart if uptime is very long.", "Disable unnecessary startup apps.", "Free disk space.", "Check for malware and driver updates."], True, "clear_temp")

    def detect_camera(self) -> DiagnosticResult:
        ok, output = run_powershell("Get-PnpDevice -Class Camera,Image -ErrorAction SilentlyContinue | Select Status,Class,FriendlyName | Format-Table -Wrap", timeout=15)
        score = 60 if not output.strip() else 25
        return DiagnosticResult("Camera Not Detected", "System Troubleshooting", severity_from_score(score), "Camera devices checked.", truncate_lines(output if ok else output), ["Check privacy permissions.", "Use keyboard camera privacy switch if present.", "Reinstall camera driver.", "Try another app such as Camera."])

    def detect_fingerprint(self) -> DiagnosticResult:
        services = self.info.get_windows_services(["WbioSrvc"])
        ok, output = run_powershell("Get-PnpDevice -Class Biometric -ErrorAction SilentlyContinue | Select Status,FriendlyName | Format-Table", timeout=15)
        score = 60 if services.get("WbioSrvc") not in ("Running", None) else 25
        return DiagnosticResult("Fingerprint Scanner Not Detected", "System Troubleshooting", severity_from_score(score), "Biometric service and devices checked.", [str(services), *truncate_lines(output if ok else output)], ["Start Windows Biometric Service.", "Remove and re-add fingerprint in Sign-in options.", "Install OEM fingerprint driver.", "Check BIOS setting for biometric device."])

    def detect_ghost_touch(self) -> DiagnosticResult:
        ok, output = run_powershell("Get-PnpDevice -Class HIDClass -ErrorAction SilentlyContinue | Where-Object {$_.FriendlyName -like '*touch*' -or $_.FriendlyName -like '*HID-compliant touch screen*'} | Select Status,FriendlyName | Format-Table -Wrap", timeout=15)
        score = 45 if output.strip() else 20
        return DiagnosticResult("Ghost Touch / Automatic Screen Touch", "System Troubleshooting", severity_from_score(score), "Touch HID devices checked.", truncate_lines(output if ok else output), ["Clean screen and remove moisture.", "Disable HID-compliant touch screen temporarily in Device Manager.", "Update touch firmware/display driver.", "Run Windows touch calibration."])
