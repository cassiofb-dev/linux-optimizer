"""
File Descriptors & Process Limits (ulimit) Optimization Module
Optimizes open file handle limits (nofile), max process limits (nproc), and locked memory (memlock)
in sysctl, PAM security limits.conf, and systemd defaults.
"""

import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from linux_optimizer.core.base import (
    BaseTweaker,
    Category,
    CheckResult,
    CheckStatus,
    OptimizationResult,
    RiskLevel,
    TweakItem,
)


class NofileTweaker(BaseTweaker):
    """Audits and tunes system-wide and user process resource limits (ulimit)."""

    SYSCTL_RECOMMENDED: Dict[str, int] = {
        "fs.file-max": 2097152,
    }

    LIMITS_RECOMMENDED_NOFILE = 1048576
    LIMITS_RECOMMENDED_NPROC = 524288

    @property
    def name(self) -> str:
        return "File Descriptors & Process Limits (ulimit)"

    @property
    def category(self) -> Category:
        return Category.NOFILE

    @property
    def description(self) -> str:
        return "Increases system-wide, PAM limits (nofile, nproc, memlock), and systemd default ulimits for heavy dev workloads."

    @property
    def requires_root(self) -> bool:
        return True

    @staticmethod
    def _parse_systemd_limit(value: Optional[str]) -> Optional[int]:
        """Converts a systemd limit value to an int; `infinity` maps to sys.maxsize."""
        if value is None:
            return None
        if value.lower() == "infinity":
            return sys.maxsize
        try:
            return int(value)
        except ValueError:
            return None

    def _evaluate_systemd_limit(
        self,
        prop: str,
        soft_value: Optional[str],
        hard_value: Optional[str],
        recommended: Optional[int],
        dropin_content: str,
    ) -> Tuple[CheckStatus, str]:
        """Grades the live systemd DefaultLimit* soft/hard pair against the recommendation.

        `recommended` of None means the value must be `infinity`. Grading uses the soft
        limit, since that is what processes get without raising it themselves. When the
        drop-in file already carries the setting but the running manager has not picked
        it up, the result is reported as pending a `systemctl daemon-reexec`.
        """
        soft = self._parse_systemd_limit(soft_value)
        hard = self._parse_systemd_limit(hard_value)
        if soft is None and hard is None:
            return CheckStatus.UNKNOWN, "Unavailable (systemd not queryable)"

        effective = soft if soft is not None else hard
        display = f"{self._format_limit(soft)} soft / {self._format_limit(hard)} hard"

        satisfied = effective == sys.maxsize if recommended is None else effective >= recommended
        if satisfied:
            return CheckStatus.PASS, display

        if f"{prop}=" in dropin_content:
            return CheckStatus.WARN, f"{display} (drop-in set, needs `systemctl daemon-reexec`)"

        return CheckStatus.WARN, display

    @staticmethod
    def _format_limit(value: Optional[int]) -> str:
        if value is None:
            return "n/a"
        return "infinity" if value == sys.maxsize else str(value)

    def check(self) -> CheckResult:
        items = []

        # 1. Check fs.file-max sysctl
        for key, rec_val in self.SYSCTL_RECOMMENDED.items():
            curr_str = self.executor.read_sysctl(key)
            if curr_str is None:
                status = CheckStatus.UNKNOWN
                curr_val_display = "Not set"
            else:
                try:
                    curr_val = int(curr_str)
                    curr_val_display = str(curr_val)
                    status = CheckStatus.PASS if curr_val >= rec_val else CheckStatus.FAIL
                except ValueError:
                    status = CheckStatus.UNKNOWN
                    curr_val_display = curr_str

            items.append(
                TweakItem(
                    key=key,
                    current_value=curr_val_display,
                    recommended_value=str(rec_val),
                    description="Maximum system-wide open file descriptors allocation.",
                    status=status,
                    risk_level=RiskLevel.LOW,
                    requires_root=True,
                )
            )

        # 2. Check /etc/security/limits.d or /etc/security/limits.conf for PAM ulimits
        limits_file = Path("/etc/security/limits.d/99-dev-limits.conf")
        limits_content = self.executor.read_file(limits_file)
        if not limits_content and Path("/etc/security/limits.conf").exists():
            limits_content = self.executor.read_file(Path("/etc/security/limits.conf"))

        nofile_found = False
        nproc_found = False
        memlock_found = False

        if limits_content:
            for line in limits_content.splitlines():
                line = line.strip()
                if line and not line.startswith("#"):
                    parts = line.split()
                    if len(parts) >= 4:
                        item_type = parts[2]
                        val_str = parts[3]
                        if item_type == "nofile":
                            try:
                                if int(val_str) >= self.LIMITS_RECOMMENDED_NOFILE:
                                    nofile_found = True
                            except ValueError:
                                pass
                        elif item_type == "nproc":
                            try:
                                if int(val_str) >= self.LIMITS_RECOMMENDED_NPROC:
                                    nproc_found = True
                            except ValueError:
                                pass
                        elif item_type == "memlock":
                            if val_str.lower() in ("unlimited", "infinity"):
                                memlock_found = True

        items.append(
            TweakItem(
                key="pam_limits.nofile",
                current_value="Configured (>= 1048576)" if nofile_found else "Default / Low",
                recommended_value=f"soft/hard nofile {self.LIMITS_RECOMMENDED_NOFILE}",
                description="User process file descriptor limit (ulimit -n) in PAM limits.conf",
                status=CheckStatus.PASS if nofile_found else CheckStatus.FAIL,
                risk_level=RiskLevel.LOW,
                requires_root=True,
            )
        )

        items.append(
            TweakItem(
                key="pam_limits.nproc",
                current_value="Configured (>= 524288)" if nproc_found else "Default / Low",
                recommended_value=f"soft/hard nproc {self.LIMITS_RECOMMENDED_NPROC}",
                description="User process max threads/process count (ulimit -u) in PAM limits.conf",
                status=CheckStatus.PASS if nproc_found else CheckStatus.FAIL,
                risk_level=RiskLevel.LOW,
                requires_root=True,
            )
        )

        items.append(
            TweakItem(
                key="pam_limits.memlock",
                current_value="Configured (unlimited)" if memlock_found else "Default / Low",
                recommended_value="soft/hard memlock unlimited",
                description="User process locked-in-memory size (ulimit -l) for Docker/databases",
                status=CheckStatus.PASS if memlock_found else CheckStatus.WARN,
                risk_level=RiskLevel.LOW,
                requires_root=True,
            )
        )

        # 3. Check systemd DefaultLimit ulimits (live values from the running manager)
        systemd_dev_conf = Path("/etc/systemd/system.conf.d/99-dev-nofile.conf")
        dev_sys_content = self.executor.read_file(systemd_dev_conf) or ""

        for prop, rec_val, rec_display, desc in (
            (
                "DefaultLimitNOFILE",
                self.LIMITS_RECOMMENDED_NOFILE,
                str(self.LIMITS_RECOMMENDED_NOFILE),
                "Default file descriptor limit for systemd user & system services",
            ),
            (
                "DefaultLimitNPROC",
                self.LIMITS_RECOMMENDED_NPROC,
                str(self.LIMITS_RECOMMENDED_NPROC),
                "Default process/thread limit for systemd user & system services",
            ),
            (
                "DefaultLimitMEMLOCK",
                None,
                "infinity",
                "Default locked memory limit for systemd user & system services",
            ),
        ):
            hard_value = self.executor.read_systemd_property(prop)
            soft_value = self.executor.read_systemd_property(f"{prop}Soft")
            status, current_display = self._evaluate_systemd_limit(
                prop, soft_value, hard_value, rec_val, dev_sys_content
            )

            items.append(
                TweakItem(
                    key=f"systemd.{prop}",
                    current_value=current_display,
                    recommended_value=f"{prop}={rec_display}",
                    description=desc,
                    status=status,
                    risk_level=RiskLevel.LOW,
                    requires_root=True,
                    metadata={"systemd_property": prop, "soft": soft_value, "hard": hard_value},
                )
            )

        return CheckResult(
            module_name=self.name,
            category=self.category,
            items=items,
            requires_root=True,
        )

    def apply(self, dry_run: bool = False) -> OptimizationResult:
        applied = []
        failed = []

        # 1. Apply sysctl
        sysctl_settings = {k: str(v) for k, v in self.SYSCTL_RECOMMENDED.items()}
        ok1, msg1, backup1 = self.executor.write_sysctl_conf("99-dev-nofile.conf", sysctl_settings)
        if ok1:
            applied.extend(sysctl_settings.keys())
        else:
            failed.extend(sysctl_settings.keys())

        # 2. Apply PAM limits.d
        limits_conf = Path("/etc/security/limits.d/99-dev-limits.conf")
        limits_body = (
            "# Generated by Linux Optimizer CLI for Heavy Development\n"
            "# nofile: open file handles\n"
            "* soft nofile 1048576\n"
            "* hard nofile 1048576\n"
            "root soft nofile 1048576\n"
            "root hard nofile 1048576\n\n"
            "# nproc: max user process/thread count\n"
            "* soft nproc 524288\n"
            "* hard nproc 524288\n"
            "root soft nproc 524288\n"
            "root hard nproc 524288\n\n"
            "# memlock: max locked memory in RAM\n"
            "* soft memlock unlimited\n"
            "* hard memlock unlimited\n"
            "root soft memlock unlimited\n"
            "root hard memlock unlimited\n"
        )
        ok2, msg2, backup2 = self.executor.write_file(limits_conf, limits_body)
        if ok2:
            applied.extend(["pam_limits.nofile", "pam_limits.nproc", "pam_limits.memlock"])
        else:
            failed.extend(["pam_limits.nofile", "pam_limits.nproc", "pam_limits.memlock"])

        # 3. Apply Systemd default ulimits if root
        systemd_conf = Path("/etc/systemd/system.conf.d/99-dev-nofile.conf")
        systemd_body = (
            "[Manager]\n"
            "DefaultLimitNOFILE=1048576\n"
            "DefaultLimitNPROC=524288\n"
            "DefaultLimitMEMLOCK=infinity\n"
        )
        ok3, msg3, backup3 = self.executor.write_file(systemd_conf, systemd_body)
        if ok3:
            applied.extend(["systemd.DefaultLimitNOFILE", "systemd.DefaultLimitNPROC", "systemd.DefaultLimitMEMLOCK"])
        else:
            failed.extend(["systemd.DefaultLimitNOFILE", "systemd.DefaultLimitNPROC", "systemd.DefaultLimitMEMLOCK"])

        success = ok1 and ok2 and ok3
        summary_msg = f"Ulimit & process limits optimization completed: {len(applied)} applied, {len(failed)} failed."

        return OptimizationResult(
            module_name=self.name,
            success=success,
            message=summary_msg,
            applied_items=applied,
            failed_items=failed,
            backup_file=backup1 or backup2 or backup3,
            commands_executed=self.executor.proposed_actions if dry_run else [],
        )
