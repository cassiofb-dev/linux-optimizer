"""
Kernel Memory & Network Optimization Module
Optimizes virtual memory max map count, swappiness, VFS cache pressure, and network sockets.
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


class KernelMemoryTweaker(BaseTweaker):
    """Audits and tunes vm.max_map_count, swappiness, cache pressure, and socket backlog."""

    RECOMMENDED: Dict[str, int] = {
        "vm.max_map_count": 524288,
        "vm.swappiness": 10,
        "vm.vfs_cache_pressure": 50,
        "net.core.somaxconn": 4096,
    }

    DESCRIPTIONS: Dict[str, str] = {
        "vm.max_map_count": "Maximum VMA (Virtual Memory Area) count for Docker containers (Elasticsearch, V8, Kafka).",
        "vm.swappiness": "Reduces aggressive disk swap usage during heavy compilation & Docker container runs.",
        "vm.vfs_cache_pressure": "Keeps directory/inode caches in RAM to speed up file access and Git operations.",
        "net.core.somaxconn": "Increases maximum socket listen backlog for web servers and Docker bridge networking.",
    }

    @property
    def name(self) -> str:
        return "Kernel Memory & Network"

    @property
    def category(self) -> Category:
        return Category.KERNEL

    @property
    def description(self) -> str:
        return "Tunes vm.max_map_count, swappiness, VFS cache pressure, and socket backlog for dev workloads."

    @property
    def requires_root(self) -> bool:
        return True

    def check(self) -> CheckResult:
        items = []

        for key, rec_val in self.RECOMMENDED.items():
            curr_str = self.executor.read_sysctl(key)
            if curr_str is None:
                status = CheckStatus.UNKNOWN
                curr_val_display = "Not set"
            else:
                try:
                    curr_val = int(curr_str)
                    curr_val_display = str(curr_val)
                    if key == "vm.swappiness" or key == "vm.vfs_cache_pressure":
                        # Lower or equal to recommended is good
                        status = CheckStatus.PASS if curr_val <= rec_val else CheckStatus.WARN
                    else:
                        # Higher or equal to recommended is good
                        status = CheckStatus.PASS if curr_val >= rec_val else CheckStatus.FAIL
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
        conf_filename = "99-dev-kernel.conf"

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
