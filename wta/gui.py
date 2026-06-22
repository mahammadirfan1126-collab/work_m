from __future__ import annotations

import threading
from pathlib import Path
from tkinter import filedialog, messagebox

try:
    import customtkinter as ctk
except Exception as exc:  # pragma: no cover - import-time user guidance
    raise SystemExit("CustomTkinter is required. Install with: pip install -r requirements.txt") from exc

from .disk_tools import DiskRecoveryTools
from .reports import ReportManager
from .system_info import SystemInfoCollector
from .troubleshooters import SystemTroubleshooter


class WindowsTroubleshootingAssistantApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Windows Troubleshooting Assistant")
        self.geometry("1160x740")
        self.minsize(980, 640)

        ctk.set_appearance_mode("System")
        ctk.set_default_color_theme("blue")

        self.info = SystemInfoCollector()
        self.troubleshooter = SystemTroubleshooter()
        self.disk_tools = DiskRecoveryTools()
        self.reports = ReportManager()
        self.current_result = None

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.sidebar = ctk.CTkFrame(self, width=230, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_rowconfigure(7, weight=1)

        self.content = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        self.content.grid(row=0, column=1, sticky="nsew", padx=18, pady=18)
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(1, weight=1)

        self._build_sidebar()
        self.show_dashboard()

    def _build_sidebar(self) -> None:
        ctk.CTkLabel(self.sidebar, text="Windows\nTroubleshooting\nAssistant", font=ctk.CTkFont(size=21, weight="bold"), justify="left").grid(row=0, column=0, padx=22, pady=(24, 28), sticky="w")
        nav_items = [
            ("Dashboard", self.show_dashboard),
            ("System Troubleshooting", self.show_system_page),
            ("Disk & Recovery Tools", self.show_disk_page),
            ("Reports", self.show_reports_page),
            ("Settings", self.show_settings_page),
        ]
        for index, (label, command) in enumerate(nav_items, start=1):
            ctk.CTkButton(self.sidebar, text=label, anchor="w", height=42, command=command).grid(row=index, column=0, padx=18, pady=6, sticky="ew")

        ctk.CTkButton(self.sidebar, text="Quick Scan", height=40, command=self.run_quick_scan).grid(row=8, column=0, padx=18, pady=(12, 6), sticky="ew")
        ctk.CTkButton(self.sidebar, text="Deep Scan", height=40, fg_color="#555B66", hover_color="#424751", command=self.run_deep_scan).grid(row=9, column=0, padx=18, pady=(0, 22), sticky="ew")

    def clear_content(self) -> None:
        for child in self.content.winfo_children():
            child.destroy()

    def page_title(self, title: str, subtitle: str) -> None:
        header = ctk.CTkFrame(self.content, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(header, text=title, font=ctk.CTkFont(size=28, weight="bold")).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(header, text=subtitle, text_color=("gray35", "gray70")).grid(row=1, column=0, sticky="w", pady=(4, 0))

    def show_dashboard(self) -> None:
        self.clear_content()
        self.page_title("Dashboard", "Live system overview and one-click diagnostic scans.")

        body = ctk.CTkFrame(self.content)
        body.grid(row=1, column=0, sticky="nsew")
        body.grid_columnconfigure((0, 1, 2), weight=1)
        body.grid_rowconfigure(2, weight=1)

        self.dashboard_cards: dict[str, ctk.CTkLabel] = {}
        metrics = self.info.get_dashboard_metrics()
        cards = [
            ("System Health Score", f"{metrics['health_score']} / 100"),
            ("CPU Usage", f"{metrics['cpu_percent']}%"),
            ("RAM Usage", f"{metrics['ram_percent']}% ({metrics['ram_used_gb']} / {metrics['ram_total_gb']} GB)"),
            ("Disk Usage", f"{metrics['disk_percent']}% ({metrics['disk_free_gb']} GB free)"),
            ("Battery Status", str(metrics["battery_status"])),
            ("Network Status", str(metrics["network_status"])),
        ]
        for index, (title, value) in enumerate(cards):
            card = ctk.CTkFrame(body)
            card.grid(row=index // 3, column=index % 3, padx=12, pady=12, sticky="nsew")
            ctk.CTkLabel(card, text=title, text_color=("gray35", "gray70")).pack(anchor="w", padx=16, pady=(16, 6))
            ctk.CTkLabel(card, text=value, font=ctk.CTkFont(size=22, weight="bold"), wraplength=260, justify="left").pack(anchor="w", padx=16, pady=(0, 16))

        actions = ctk.CTkFrame(body)
        actions.grid(row=2, column=0, columnspan=3, padx=12, pady=12, sticky="nsew")
        actions.grid_columnconfigure((0, 1, 2, 3), weight=1)
        ctk.CTkButton(actions, text="Quick Scan", height=46, command=self.run_quick_scan).grid(row=0, column=0, padx=10, pady=18, sticky="ew")
        ctk.CTkButton(actions, text="Deep Scan", height=46, command=self.run_deep_scan).grid(row=0, column=1, padx=10, pady=18, sticky="ew")
        ctk.CTkButton(actions, text="Generate Report", height=46, command=self.show_reports_page).grid(row=0, column=2, padx=10, pady=18, sticky="ew")
        ctk.CTkButton(actions, text="Export Report", height=46, command=self.export_report).grid(row=0, column=3, padx=10, pady=18, sticky="ew")

    def show_system_page(self) -> None:
        self.clear_content()
        self.page_title("System Troubleshooting", "Choose a problem, run detection, then apply safe fixes where available.")
        body = self._two_column_body()

        left, right = body
        ctk.CTkLabel(left, text="Common Windows Problems", font=ctk.CTkFont(size=17, weight="bold")).pack(anchor="w", padx=14, pady=(14, 8))
        self.issue_list = ctk.CTkScrollableFrame(left)
        self.issue_list.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        for name in self.troubleshooter.list_issue_names():
            ctk.CTkButton(self.issue_list, text=name, anchor="w", command=lambda n=name: self.run_issue_scan(n)).pack(fill="x", pady=4)

        self.result_box = self._result_panel(right)

    def show_disk_page(self) -> None:
        self.clear_content()
        self.page_title("Disk & Recovery Tools", "Non-destructive scans first. Repair actions ask for confirmation.")
        body = self._two_column_body()
        left, right = body

        ctk.CTkLabel(left, text="Drive", font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=14, pady=(14, 6))
        drives = self.disk_tools.list_drives()
        self.drive_menu = ctk.CTkOptionMenu(left, values=drives)
        self.drive_menu.pack(fill="x", padx=14, pady=(0, 14))

        ctk.CTkLabel(left, text="Tools", font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=14, pady=(6, 8))
        for name in self.disk_tools.tools:
            ctk.CTkButton(left, text=name, anchor="w", command=lambda n=name: self.run_disk_tool(n)).pack(fill="x", padx=14, pady=5)

        self.result_box = self._result_panel(right)

    def show_reports_page(self) -> None:
        self.clear_content()
        self.page_title("Reports", "Review diagnostic history and export it as a text file.")
        frame = ctk.CTkFrame(self.content)
        frame.grid(row=1, column=0, sticky="nsew")
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(0, weight=1)
        text = ctk.CTkTextbox(frame, wrap="word")
        text.grid(row=0, column=0, sticky="nsew", padx=14, pady=14)
        text.insert("1.0", self.reports.generate_text())
        buttons = ctk.CTkFrame(frame, fg_color="transparent")
        buttons.grid(row=1, column=0, sticky="ew", padx=14, pady=(0, 14))
        ctk.CTkButton(buttons, text="Export Report", command=self.export_report).pack(side="left", padx=(0, 8))
        ctk.CTkButton(buttons, text="Clear Report History", fg_color="#9A3412", hover_color="#7C2D12", command=self.clear_reports).pack(side="left")

    def show_settings_page(self) -> None:
        self.clear_content()
        self.page_title("Settings", "Appearance and safety preferences.")
        frame = ctk.CTkFrame(self.content)
        frame.grid(row=1, column=0, sticky="nsew")
        ctk.CTkLabel(frame, text="Appearance Mode").pack(anchor="w", padx=18, pady=(18, 6))
        ctk.CTkOptionMenu(frame, values=["System", "Light", "Dark"], command=ctk.set_appearance_mode).pack(anchor="w", padx=18)
        ctk.CTkLabel(frame, text="Safety", font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=18, pady=(24, 6))
        ctk.CTkLabel(frame, text="Disk repair and destructive operations always require confirmation. Low-level formatting is informational only.", wraplength=700, justify="left").pack(anchor="w", padx=18)

    def _two_column_body(self) -> tuple[ctk.CTkFrame, ctk.CTkFrame]:
        frame = ctk.CTkFrame(self.content, fg_color="transparent")
        frame.grid(row=1, column=0, sticky="nsew")
        frame.grid_columnconfigure(0, weight=0, minsize=340)
        frame.grid_columnconfigure(1, weight=1)
        frame.grid_rowconfigure(0, weight=1)
        left = ctk.CTkFrame(frame)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        right = ctk.CTkFrame(frame)
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(1, weight=1)
        return left, right

    def _result_panel(self, parent: ctk.CTkFrame) -> ctk.CTkTextbox:
        top = ctk.CTkFrame(parent, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=14, pady=(14, 8))
        top.grid_columnconfigure(0, weight=1)
        self.progress = ctk.CTkProgressBar(top)
        self.progress.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        self.progress.set(0)
        ctk.CTkButton(top, text="Repair Selected Issue", command=self.repair_selected).grid(row=0, column=1)

        box = ctk.CTkTextbox(parent, wrap="word", font=ctk.CTkFont(size=13))
        box.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 14))
        box.insert("1.0", "Select an item on the left to begin.")
        return box

    def run_in_thread(self, task, on_success) -> None:
        self.set_progress(0.15)

        def worker() -> None:
            try:
                result = task()
                self.after(0, lambda: on_success(result))
            except Exception as exc:
                self.after(0, lambda: messagebox.showerror("Error", str(exc)))
            finally:
                self.after(0, lambda: self.set_progress(1.0))

        threading.Thread(target=worker, daemon=True).start()

    def set_progress(self, value: float) -> None:
        if hasattr(self, "progress") and self.progress.winfo_exists():
            self.progress.set(value)

    def run_issue_scan(self, issue_name: str) -> None:
        self.run_in_thread(lambda: self.troubleshooter.diagnose(issue_name), self.display_result)

    def run_disk_tool(self, tool_name: str) -> None:
        drive = self.drive_menu.get()
        self.run_in_thread(lambda: self.disk_tools.run_tool(tool_name, drive), self.display_result)

    def run_quick_scan(self) -> None:
        self.show_reports_page()
        self.run_in_thread(self.troubleshooter.quick_scan, self.display_scan_results)

    def run_deep_scan(self) -> None:
        self.show_reports_page()
        self.run_in_thread(self.troubleshooter.deep_scan, self.display_scan_results)

    def display_scan_results(self, results) -> None:
        self.reports.add_results(results)
        self.show_reports_page()

    def display_result(self, result) -> None:
        self.current_result = result
        self.reports.add_result(result)
        text = [
            f"{result.title}",
            "=" * len(result.title),
            f"Category: {result.category}",
            f"Severity: {result.severity}",
            "",
            result.summary,
            "",
            "Details:",
            *[f"- {detail}" for detail in result.details],
            "",
            "Troubleshooting Suggestions:",
            *[f"- {suggestion}" for suggestion in result.suggestions],
            "",
            f"Automatic Fix: {'Available' if result.fix_available else 'Not available'}",
        ]
        self.result_box.delete("1.0", "end")
        self.result_box.insert("1.0", "\n".join(text))

    def repair_selected(self) -> None:
        result = self.current_result
        if not result or not result.fix_available:
            messagebox.showinfo("Repair", "No automatic repair is available for the selected result.")
            return
        if result.fix_id and result.fix_id.startswith("chkdsk_fix:"):
            drive = result.fix_id.split(":", 1)[1]
            confirmed = messagebox.askyesno("Confirm Disk Repair", f"Run CHKDSK repair on {drive}?\n\nBack up important files first. This may require Administrator permissions and can take a long time.")
            if not confirmed:
                return
            self.run_in_thread(lambda: self.disk_tools.repair_disk(drive), self.display_repair)
            return
        confirmed = messagebox.askyesno("Confirm Repair", f"Run automatic repair for {result.title}?")
        if confirmed:
            self.run_in_thread(lambda: self.troubleshooter.repair(result.fix_id), self.display_repair)

    def display_repair(self, repair) -> None:
        self.reports.add_repair(repair)
        messagebox.showinfo(repair.title, repair.message)
        if hasattr(self, "result_box"):
            self.result_box.insert("end", "\n\nRepair Status:\n")
            self.result_box.insert("end", f"{'Success' if repair.success else 'Needs attention'} - {repair.message}\n")
            for detail in repair.details:
                if detail:
                    self.result_box.insert("end", f"- {detail}\n")

    def export_report(self) -> None:
        default = Path.home() / "Desktop" / "windows_troubleshooting_report.txt"
        path = filedialog.asksaveasfilename(
            title="Export Report",
            defaultextension=".txt",
            initialfile=default.name,
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if not path:
            return
        self.reports.export_txt(path)
        messagebox.showinfo("Report Exported", f"Report saved to:\n{path}")

    def clear_reports(self) -> None:
        if messagebox.askyesno("Clear Reports", "Clear all diagnostic and repair history from this session?"):
            self.reports.clear()
            self.show_reports_page()
