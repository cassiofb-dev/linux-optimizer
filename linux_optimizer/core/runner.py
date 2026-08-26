"""
OptimizationEngine manages registration of modules, system audits, optimization execution, and report generation.
"""

import json
import time
from pathlib import Path
from typing import List, Dict, Type, Optional, Any

from .base import BaseTweaker, CheckResult, OptimizationResult, CheckStatus, Category
from .executor import SystemExecutor


class OptimizationEngine:
    """Orchestrates system audit checks and optimization workflows."""

    def __init__(self, executor: SystemExecutor):
        self.executor = executor
        self.modules: Dict[str, BaseTweaker] = {}

    def register_module(self, tweaker: BaseTweaker) -> None:
        """Registers an optimization module instance."""
        self.modules[tweaker.name] = tweaker

    def register_module_class(self, tweaker_cls: Type[BaseTweaker]) -> None:
        """Instantiates and registers an optimization module class."""
        instance = tweaker_cls(self.executor)
        self.register_module(instance)

    def get_registered_modules(self) -> List[BaseTweaker]:
        """Returns registered module instances."""
        return list(self.modules.values())

    def audit(self, module_names: Optional[List[str]] = None) -> List[CheckResult]:
        """Runs check() across all registered modules or specific listed modules."""
        results: List[CheckResult] = []
        targets = module_names if module_names else list(self.modules.keys())

        for name in targets:
            if name in self.modules:
                module = self.modules[name]
                try:
                    result = module.check()
                    results.append(result)
                except Exception as e:
                    # Catch module audit exceptions gracefully
                    from .base import TweakItem, RiskLevel
                    err_item = TweakItem(
                        key=f"{name}.audit_error",
                        current_value="Error",
                        recommended_value="N/A",
                        description=f"Failed auditing module {name}: {e}",
                        status=CheckStatus.UNKNOWN,
                        risk_level=RiskLevel.LOW
                    )
                    results.append(CheckResult(
                        module_name=name,
                        category=module.category,
                        items=[err_item]
                    ))

        return results

    def apply_optimizations(self, module_names: Optional[List[str]] = None) -> List[OptimizationResult]:
        """Applies optimizations across all registered modules or specific listed modules."""
        results: List[OptimizationResult] = []
        targets = module_names if module_names else list(self.modules.keys())

        for name in targets:
            if name in self.modules:
                module = self.modules[name]
                try:
                    res = module.apply(dry_run=self.executor.dry_run)
                    results.append(res)
                except Exception as e:
                    results.append(OptimizationResult(
                        module_name=name,
                        success=False,
                        message=f"Unhandled exception applying {name}: {e}"
                    ))

        return results

    def export_report_markdown(self, audit_results: List[CheckResult]) -> str:
        """Generates a detailed Markdown report from audit results."""
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        lines = [
            f"# Linux Optimizer System Audit Report",
            f"**Generated:** {timestamp}",
            f"**Mode:** {'Dry-Run (Simulation)' if self.executor.dry_run else 'Live System'}",
            f"**Privileges:** {'Root / Sudo' if self.executor.is_root else 'User Standard'}",
            "",
            "## Summary",
            ""
        ]

        total_checks = sum(len(r.items) for r in audit_results)
        passed_checks = sum(sum(1 for i in r.items if i.status == CheckStatus.PASS) for r in audit_results)
        warn_checks = sum(sum(1 for i in r.items if i.status == CheckStatus.WARN) for r in audit_results)
        fail_checks = sum(sum(1 for i in r.items if i.status == CheckStatus.FAIL) for r in audit_results)

        lines.append(f"- **Total System Checks:** {total_checks}")
        lines.append(f"- **Passed:** {passed_checks}")
        lines.append(f"- **Warnings:** {warn_checks}")
        lines.append(f"- **Failures / Non-optimal:** {fail_checks}")
        lines.append("")

        for res in audit_results:
            lines.append(f"### {res.module_name} ({res.category.value})")
            lines.append(f"**Overall Status:** {res.overall_status.value}")
            lines.append("")
            lines.append("| Metric / Setting | Current Value | Recommended | Status | Risk Level | Description |")
            lines.append("| --- | --- | --- | --- | --- | --- |")
            
            for item in res.items:
                status_icon = "✅ PASS" if item.status == CheckStatus.PASS else ("⚠️ WARN" if item.status == CheckStatus.WARN else "❌ FAIL")
                lines.append(f"| `{item.key}` | `{item.current_value}` | `{item.recommended_value}` | {status_icon} | {item.risk_level.value} | {item.description} |")
            lines.append("")

        return "\n".join(lines)

    def export_report_json(self, audit_results: List[CheckResult]) -> str:
        """Generates a JSON string report from audit results."""
        report_data = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "dry_run": self.executor.dry_run,
            "is_root": self.executor.is_root,
            "modules": []
        }

        for res in audit_results:
            mod_data = {
                "module_name": res.module_name,
                "category": res.category.value,
                "overall_status": res.overall_status.value,
                "items": [
                    {
                        "key": item.key,
                        "current_value": item.current_value,
                        "recommended_value": item.recommended_value,
                        "status": item.status.value,
                        "risk_level": item.risk_level.value,
                        "requires_root": item.requires_root,
                        "description": item.description
                    } for item in res.items
                ]
            }
            report_data["modules"].append(mod_data)

        return json.dumps(report_data, indent=2)
