"""
Command Line Interface (CLI) controller and interactive loop for Linux Optimizer.
"""

import argparse
import sys
from pathlib import Path
from typing import List, Optional

from linux_optimizer.core.executor import SystemExecutor
from linux_optimizer.core.runner import OptimizationEngine
from linux_optimizer.modules.inotify import InotifyTweaker
from linux_optimizer.modules.nofile import NofileTweaker
from linux_optimizer.modules.git import GitTweaker
from linux_optimizer.modules.docker import DockerTweaker
from linux_optimizer.modules.kernel_memory import KernelMemoryTweaker
from linux_optimizer.ui import TerminalUI


class LinuxOptimizerCLI:
    """CLI orchestrator and interactive UI controller."""

    def __init__(self, dry_run: bool = False):
        self.executor = SystemExecutor(dry_run=dry_run)
        self.engine = OptimizationEngine(self.executor)
        self._register_default_modules()

    def _register_default_modules(self) -> None:
        self.engine.register_module_class(InotifyTweaker)
        self.engine.register_module_class(NofileTweaker)
        self.engine.register_module_class(GitTweaker)
        self.engine.register_module_class(DockerTweaker)
        self.engine.register_module_class(KernelMemoryTweaker)

    def run_audit(self) -> None:
        """Executes full audit and displays formatted tables."""
        TerminalUI.print_section("Auditing Linux System Configuration")
        audit_results = self.engine.audit()
        TerminalUI.print_status_summary(audit_results)

        for res in audit_results:
            TerminalUI.render_table(res)

    def apply_all(self) -> None:
        """Applies all registered module optimizations."""
        if not self.executor.is_root and not self.executor.dry_run:
            print(f"{TerminalUI.YELLOW}⚠️ Notice: You are running as non-root user. System-level tweaks (sysctl, nofile limits, docker) require root/sudo.{TerminalUI.RESET}")
            print(f"{TerminalUI.YELLOW}User-level tweaks (such as Git global config) will apply, but root tweaks may fail.{TerminalUI.RESET}\n")

        results = self.engine.apply_optimizations()
        TerminalUI.render_optimization_results(results, dry_run=self.executor.dry_run)

    def apply_selective(self) -> None:
        """Interactive selection of specific modules to optimize."""
        modules = self.engine.get_registered_modules()
        print(f"\n{TerminalUI.BOLD}Available Optimization Modules:{TerminalUI.RESET}")
        for idx, mod in enumerate(modules, 1):
            root_req = f"{TerminalUI.RED}(Requires Root/Sudo){TerminalUI.RESET}" if mod.requires_root else f"{TerminalUI.GREEN}(User Level){TerminalUI.RESET}"
            print(f"  {TerminalUI.BOLD}{idx}.{TerminalUI.RESET} {mod.name} {root_req}")
            print(f"     {TerminalUI.DIM}{mod.description}{TerminalUI.RESET}")
        print()

        try:
            user_input = input(f"{TerminalUI.YELLOW}Enter module numbers to optimize (e.g., '1 3' or '1,2,5'): {TerminalUI.RESET}").strip()
            if not user_input:
                print("No modules selected.")
                return

            raw_tokens = user_input.replace(",", " ").split()
            selected_indices = set()
            for token in raw_tokens:
                if token.isdigit():
                    idx = int(token)
                    if 1 <= idx <= len(modules):
                        selected_indices.add(idx)

            if not selected_indices:
                print("Invalid selection.")
                return

            selected_names = [modules[idx - 1].name for idx in sorted(selected_indices)]
            print(f"\nApplying optimizations for: {', '.join(selected_names)}...")
            results = self.engine.apply_optimizations(selected_names)
            TerminalUI.render_optimization_results(results, dry_run=self.executor.dry_run)

        except (KeyboardInterrupt, EOFError):
            print("\nCancelled.")

    def export_report(self, format_type: str, output_path: Optional[str] = None) -> None:
        """Exports audit report to Markdown or JSON."""
        audit_results = self.engine.audit()
        if format_type.lower() == "json":
            content = self.engine.export_report_json(audit_results)
            default_fn = "linux_optimizer_report.json"
        else:
            content = self.engine.export_report_markdown(audit_results)
            default_fn = "linux_optimizer_report.md"

        target = Path(output_path) if output_path else Path(default_fn)
        target.write_text(content)
        print(f"{TerminalUI.GREEN}✅ Report successfully exported to {target.resolve()}{TerminalUI.RESET}")

    def interactive_menu(self) -> None:
        """Main interactive CLI loop."""
        TerminalUI.print_banner()

        while True:
            choice = TerminalUI.prompt_menu()
            if choice == "1":
                self.run_audit()
            elif choice == "2":
                self.apply_all()
            elif choice == "3":
                self.apply_selective()
            elif choice == "4":
                self.executor.dry_run = True
                print(f"\n{TerminalUI.YELLOW}▶ Dry-Run Mode Enabled. No system changes will be written.{TerminalUI.RESET}\n")
                self.run_audit()
                self.apply_all()
                self.executor.dry_run = False
            elif choice == "5":
                fmt = input(f"{TerminalUI.YELLOW}Choose format (md/json) [default: md]: {TerminalUI.RESET}").strip() or "md"
                self.export_report(fmt)
            elif choice == "6" or choice.lower() in ("exit", "quit", "q"):
                print(f"\n{TerminalUI.CYAN}Thank you for using Linux Optimizer. Happy coding!{TerminalUI.RESET}\n")
                break
            else:
                print(f"\n{TerminalUI.RED}Invalid option. Please enter a number between 1 and 6.{TerminalUI.RESET}\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Interactive Linux Optimizer for Docker & Git Heavy Development"
    )
    parser.add_argument("--audit", action="store_true", help="Run system audit check and exit")
    parser.add_argument("--apply-all", action="store_true", help="Apply all recommended optimizations directly")
    parser.add_argument("--dry-run", action="store_true", help="Simulate execution without modifying files or system settings")
    parser.add_argument("--export-report", choices=["md", "json"], help="Export system audit report in markdown or json format")
    parser.add_argument("--output", type=str, help="Output filepath for exported report")

    args = parser.parse_args()
    cli = LinuxOptimizerCLI(dry_run=args.dry_run)

    if args.export_report:
        cli.export_report(args.export_report, args.output)
    elif args.audit:
        cli.run_audit()
    elif args.apply_all:
        cli.apply_all()
    else:
        cli.interactive_menu()


if __name__ == "__main__":
    main()
