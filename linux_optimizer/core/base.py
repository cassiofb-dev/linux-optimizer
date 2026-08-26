"""
Base classes, data models, and interface definitions for Linux Optimizer.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Dict, Any, Optional


class CheckStatus(Enum):
    PASS = "PASS"
    WARN = "WARN"
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"

    @property
    def color(self) -> str:
        if self == CheckStatus.PASS:
            return "\033[92m"  # Green
        elif self == CheckStatus.WARN:
            return "\033[93m"  # Yellow
        elif self == CheckStatus.FAIL:
            return "\033[91m"  # Red
        return "\033[90m"      # Gray


class RiskLevel(Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"

    @property
    def color(self) -> str:
        if self == RiskLevel.LOW:
            return "\033[92m"  # Green
        elif self == RiskLevel.MEDIUM:
            return "\033[93m"  # Yellow
        return "\033[91m"      # Red


class Category(Enum):
    INOTIFY = "Inotify / File Watching"
    NOFILE = "File Descriptors (nofile)"
    GIT = "Git Development Settings"
    DOCKER = "Docker Engine & Logs"
    KERNEL = "Kernel Memory & Network"


@dataclass
class TweakItem:
    """Represents an individual configuration metric or setting."""
    key: str
    current_value: str
    recommended_value: str
    description: str
    status: CheckStatus
    risk_level: RiskLevel = RiskLevel.LOW
    requires_root: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CheckResult:
    """Aggregated check result for a module."""
    module_name: str
    category: Category
    items: List[TweakItem]
    requires_root: bool = False

    @property
    def overall_status(self) -> CheckStatus:
        if not self.items:
            return CheckStatus.PASS
        if any(item.status == CheckStatus.FAIL for item in self.items):
            return CheckStatus.FAIL
        if any(item.status == CheckStatus.WARN for item in self.items):
            return CheckStatus.WARN
        return CheckStatus.PASS

    @property
    def pending_count(self) -> int:
        return sum(1 for item in self.items if item.status in (CheckStatus.FAIL, CheckStatus.WARN))


@dataclass
class OptimizationResult:
    """Result after executing an optimization operation."""
    module_name: str
    success: bool
    message: str
    applied_items: List[str] = field(default_factory=list)
    failed_items: List[str] = field(default_factory=list)
    backup_file: Optional[str] = None
    commands_executed: List[str] = field(default_factory=list)


class BaseTweaker(ABC):
    """Abstract Base Class for all Linux Optimizer modules."""

    def __init__(self, executor: Any):
        self.executor = executor

    @property
    @abstractmethod
    def name(self) -> str:
        """Module display name."""
        pass

    @property
    @abstractmethod
    def category(self) -> Category:
        """Module functional category."""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Module detailed description."""
        pass

    @property
    def requires_root(self) -> bool:
        """Whether applying this module requires root/sudo privileges."""
        return True

    @abstractmethod
    def check(self) -> CheckResult:
        """Audits current system configuration against recommendations."""
        pass

    @abstractmethod
    def apply(self, dry_run: bool = False) -> OptimizationResult:
        """Applies recommended optimizations to system."""
        pass

    def rollback(self, backup_file: str, dry_run: bool = False) -> OptimizationResult:
        """Restores module configuration from backup if supported."""
        return OptimizationResult(
            module_name=self.name,
            success=False,
            message="Rollback not implemented for this module."
        )
