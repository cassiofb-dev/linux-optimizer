"""
Inotify Optimization Module
Optimizes kernel file watch limits for IDEs, bundlers, and Docker containers.
"""

from typing import Dict
from linux_optimizer.core.base import (
    BaseTweaker,
    Category,
    CheckResult,
    CheckStatus,
    OptimizationResult,
    RiskLevel,
    TweakItem,
)


class InotifyTweaker(BaseTweaker):
    """Audits and tunes fs.inotify sysctl parameters."""

    RECOMMENDED: Dict[str, int] = {
        "fs.inotify.max_user_watches": 524288,
        "fs.inotify.max_user_instances": 8192,
        "fs.inotify.max_queued_events": 16384,
    }

    DESCRIPTIONS: Dict[str, str] = {
        "fs.inotify.max_user_watches": "Maximum file paths watched simultaneously by IDEs, bundlers & containers.",
        "fs.inotify.max_user_instances": "Maximum number of inotify instances created per user ID.",
        "fs.inotify.max_queued_events": "Maximum event queue depth before dropping file system change events.",
    }

    @property
    def name(self) -> str:
        return "Inotify File Watching"

    @property
    def category(self) -> Category:
        return Category.INOTIFY

    @property
    def description(self) -> str:
        return "Increases inotify user watches & instances to prevent ENOSPC file watcher crashes in IDEs & Docker."

    @property
    def requires_root(self) -> bool:
        return True

    def check(self) -> CheckResult:
        items = []

        for key, rec_val in self.RECOMMENDED.items():
            curr_str = self.executor.read_sysctl(key)
            if curr_str is None:
                status = CheckStatus.UNKNOWN
                curr_val_display = "Not set / Not found"
            else:
                try:
                    curr_val = int(curr_str)
                    curr_val_display = str(curr_val)
                    if curr_val >= rec_val:
                        status = CheckStatus.PASS
                    elif curr_val >= (rec_val // 4):
                        status = CheckStatus.WARN
                    else:
                        status = CheckStatus.FAIL
                except ValueError:
                    status = CheckStatus.UNKNOWN
                    curr_val_display = curr_str

            items.append(
                TweakItem(
                    key=key,
                    current_value=curr_val_display,
                    recommended_value=str(rec_val),
                    description=self.DESCRIPTIONS[key],
                    status=status,
                    risk_level=RiskLevel.LOW,
                    requires_root=True,
                )
            )

        return CheckResult(
            module_name=self.name,
            category=self.category,
            items=items,
            requires_root=True,
        )

    def apply(self, dry_run: bool = False) -> OptimizationResult:
        sysctl_settings = {k: str(v) for k, v in self.RECOMMENDED.items()}
        conf_filename = "99-dev-inotify.conf"

        success, msg, backup_file = self.executor.write_sysctl_conf(
            conf_filename, sysctl_settings
        )

        applied = list(sysctl_settings.keys()) if success else []
        failed = [] if success else list(sysctl_settings.keys())

        return OptimizationResult(
            module_name=self.name,
            success=success,
            message=msg,
            applied_items=applied,
            failed_items=failed,
            backup_file=backup_file,
            commands_executed=self.executor.proposed_actions if dry_run else [],
        )
