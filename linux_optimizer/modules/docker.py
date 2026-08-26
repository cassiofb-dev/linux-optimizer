"""
Docker Engine & Container Optimization Module
Optimizes /etc/docker/daemon.json for dev log limits, container ulimits, and concurrent pulls.
"""

from pathlib import Path
from typing import Dict, Any
from linux_optimizer.core.base import (
    BaseTweaker,
    Category,
    CheckResult,
    CheckStatus,
    OptimizationResult,
    RiskLevel,
    TweakItem,
)


class DockerTweaker(BaseTweaker):
    """Audits and configures Docker daemon settings in /etc/docker/daemon.json."""

    DAEMON_CONF = Path("/etc/docker/daemon.json")

    @property
    def name(self) -> str:
        return "Docker Engine & Logs"

    @property
    def category(self) -> Category:
        return Category.DOCKER

    @property
    def description(self) -> str:
        return "Configures log rotation, container open file limits, and concurrent download settings in Docker."

    @property
    def requires_root(self) -> bool:
        return True

    def check(self) -> CheckResult:
        items = []
        daemon_data = self.executor.read_json(self.DAEMON_CONF) or {}

        # 1. Log Driver & Rotation
        log_driver = daemon_data.get("log-driver", "default")
        log_opts = daemon_data.get("log-opts", {})
        has_log_limit = "max-size" in log_opts and "max-file" in log_opts

        items.append(
            TweakItem(
                key="docker.daemon.log_rotation",
                current_value=f"{log_driver} (max-size: {log_opts.get('max-size', 'unlimited')})",
                recommended_value="json-file (max-size: 100m, max-file: 5)",
                description="Limits log file size per container to prevent disk bloat.",
                status=CheckStatus.PASS if has_log_limit else CheckStatus.WARN,
                risk_level=RiskLevel.LOW,
                requires_root=True,
            )
        )

        # 2. Default ulimits (nofile inside containers)
        ulimits = daemon_data.get("default-ulimits", {})
        nofile_limit = ulimits.get("nofile", {})
        has_container_nofile = (
            isinstance(nofile_limit, dict)
            and nofile_limit.get("Soft", 0) >= 1048576
        )

        items.append(
            TweakItem(
                key="docker.daemon.default_ulimits.nofile",
                current_value=f"Soft: {nofile_limit.get('Soft', 'Default')}, Hard: {nofile_limit.get('Hard', 'Default')}",
                recommended_value="Soft: 1048576, Hard: 1048576",
                description="Default file descriptor limits inside spawned Docker containers.",
                status=CheckStatus.PASS if has_container_nofile else CheckStatus.WARN,
                risk_level=RiskLevel.LOW,
                requires_root=True,
            )
        )

        # 3. Max Concurrent Downloads
        max_downloads = daemon_data.get("max-concurrent-downloads", 3)
        items.append(
            TweakItem(
                key="docker.daemon.max_concurrent_downloads",
                current_value=str(max_downloads),
                recommended_value="10",
                description="Parallel layer downloads for faster image pulls during build/dev.",
                status=CheckStatus.PASS if max_downloads >= 10 else CheckStatus.WARN,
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
        current_data = self.executor.read_json(self.DAEMON_CONF) or {}
        
        # Merge recommendations safely
        current_data["log-driver"] = "json-file"
        log_opts = current_data.get("log-opts", {})
        log_opts["max-size"] = "100m"
        log_opts["max-file"] = "5"
        current_data["log-opts"] = log_opts

        ulimits = current_data.get("default-ulimits", {})
        ulimits["nofile"] = {
            "Name": "nofile",
            "Hard": 1048576,
            "Soft": 1048576
        }
        current_data["default-ulimits"] = ulimits
        current_data["max-concurrent-downloads"] = 10

        success, message, backup_file = self.executor.write_json(self.DAEMON_CONF, current_data)

        # If live and success, attempt systemctl reload docker
        if success and not dry_run and self.executor.is_root:
            code, out, err = self.executor.run_cmd(["systemctl", "reload", "docker"])
            if code != 0:
                message += " (Note: Docker daemon was updated, but systemctl reload docker requires active docker service)."

        applied = [
            "docker.daemon.log_rotation",
            "docker.daemon.default_ulimits.nofile",
            "docker.daemon.max_concurrent_downloads",
        ] if success else []

        return OptimizationResult(
            module_name=self.name,
            success=success,
            message=message,
            applied_items=applied,
            failed_items=[] if success else applied,
            backup_file=backup_file,
            commands_executed=self.executor.proposed_actions if dry_run else [],
        )
