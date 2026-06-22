from __future__ import annotations

import subprocess
from typing import Iterable


def run_command(command: list[str], timeout: int = 20) -> tuple[bool, str]:
    """Run a Windows command and return success plus combined output."""
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
        )
        output = (completed.stdout or "") + (completed.stderr or "")
        return completed.returncode == 0, output.strip()
    except Exception as exc:
        return False, str(exc)


def run_powershell(script: str, timeout: int = 30) -> tuple[bool, str]:
    return run_command(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
        timeout=timeout,
    )


def severity_from_score(score: int) -> str:
    if score >= 80:
        return "Critical"
    if score >= 55:
        return "High"
    if score >= 30:
        return "Medium"
    return "Low"


def truncate_lines(text: str, max_lines: int = 12) -> list[str]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) > max_lines:
        return lines[:max_lines] + [f"... {len(lines) - max_lines} more lines"]
    return lines


def safe_join(items: Iterable[str], fallback: str = "No details available.") -> str:
    values = [item for item in items if item]
    return "\n".join(values) if values else fallback
