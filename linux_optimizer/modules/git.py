"""
Git Development Optimization Module
Optimizes global Git configuration for large repositories and fast developer workflow.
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


class GitTweaker(BaseTweaker):
    """Audits and tunes Git global configurations."""

    RECOMMENDED: Dict[str, str] = {
        "core.preloadindex": "true",
        "core.fscache": "true",
        "core.fsmonitor": "true",
        "gc.auto": "2700",
        "feature.manyFiles": "true",
        "index.version": "4",
        "pack.threads": "0",
        "fetch.prune": "true",
        "rebase.autoStash": "true",
    }

    DESCRIPTIONS: Dict[str, str] = {
        "core.preloadindex": "Preloads index in parallel threads to speed up git status/diff in large repos.",
        "core.fscache": "Caches filesystem stat calls for fast status checking.",
        "core.fsmonitor": "Enables built-in file system monitor daemon to accelerate git status on large working trees.",
        "gc.auto": "Sets garbage collection threshold to prevent unexpected auto-gc blocking.",
        "feature.manyFiles": "Enables optimizations tuned for repositories with many files.",
        "index.version": "Uses index version 4 with prefix compression to reduce index size and disk I/O.",
        "pack.threads": "Sets thread count to 0 (auto-detect all CPU cores) for git object compression.",
        "fetch.prune": "Automatically prunes deleted remote tracking branches on fetch.",
        "rebase.autoStash": "Automatically stashes and reapplies uncommitted changes during rebase.",
    }

    @property
    def name(self) -> str:
        return "Git Heavy Development Settings"

    @property
    def category(self) -> Category:
        return Category.GIT

    @property
    def description(self) -> str:
        return "Tunes Git global configuration for multi-threading, index caching, auto-prune, and fast status."

    @property
    def requires_root(self) -> bool:
        return False

    def check(self) -> CheckResult:
        items = []

        for key, rec_val in self.RECOMMENDED.items():
            curr_val = self.executor.get_git_config(key, scope="global")
            if curr_val is None:
                status = CheckStatus.WARN
                curr_val_display = "Not set (Default)"
            elif curr_val.lower() == rec_val.lower():
                status = CheckStatus.PASS
                curr_val_display = curr_val
            else:
                status = CheckStatus.WARN
                curr_val_display = curr_val

            items.append(
                TweakItem(
                    key=f"git.config.{key}",
                    current_value=curr_val_display,
                    recommended_value=rec_val,
                    description=self.DESCRIPTIONS[key],
                    status=status,
                    risk_level=RiskLevel.LOW,
                    requires_root=False,
                )
            )

        return CheckResult(
            module_name=self.name,
            category=self.category,
            items=items,
            requires_root=False,
        )

    def apply(self, dry_run: bool = False) -> OptimizationResult:
        applied = []
        failed = []

        for key, rec_val in self.RECOMMENDED.items():
            ok, msg = self.executor.set_git_config(key, rec_val, scope="global")
            if ok:
                applied.append(f"git.config.{key}")
            else:
                failed.append(f"git.config.{key}")

        success = len(failed) == 0
        message = f"Git configuration complete: {len(applied)} applied, {len(failed)} failed."

        return OptimizationResult(
            module_name=self.name,
            success=success,
            message=message,
            applied_items=applied,
            failed_items=failed,
            backup_file=None,
            commands_executed=self.executor.proposed_actions if dry_run else [],
        )
