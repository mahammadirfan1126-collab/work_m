from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable


@dataclass
class DiagnosticResult:
    title: str
    category: str
    severity: str
    summary: str
    details: list[str] = field(default_factory=list)
    suggestions: list[str] = field(default_factory=list)
    fix_available: bool = False
    fix_id: str | None = None
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class IssueDefinition:
    name: str
    description: str
    detect: Callable[[], DiagnosticResult]


@dataclass
class RepairResult:
    success: bool
    title: str
    message: str
    details: list[str] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.now)
