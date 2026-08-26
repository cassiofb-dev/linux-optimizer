"""
Terminal Interactive UI rendering class for Linux Optimizer.
Supports colorized tables, banners, menu prompts, and report summaries.
"""

import os
import sys
from typing import List, Optional
from linux_optimizer.core.base import CheckResult, CheckStatus, OptimizationResult, RiskLevel


class TerminalUI:
    """Renders formatted terminal output using ANSI codes."""

    # ANSI Color Palette
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"

    CYAN = "\033[96m"
    BLUE = "\033[94m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    MAGENTA = "\033[95m"
    WHITE = "\033[97m"

    BG_CYAN = "\033[46m\033[30m"
    BG_GREEN = "\033[42m\033[30m"

    @classmethod
    def print_banner(cls) -> None:
        """Displays ASCII banner header."""
        banner = rf"""
{cls.CYAN}{cls.BOLD}======================================================================
  ____  _             _   _ _                         
 |  _ \| |           | | (_) |                        
 | |_) | | ___  _   _| |_ _| | ___   __ _ _   _  ___  
 |  _ <| |/ _ \| | | | __| | |/ _ \ / _` | | | |/ _ \ 
 | |_) | | (_) | |_| | |_| | | (_) | (_| | |_| |  __/ 
 |____/|_|\___/ \__,_|\__|_|_|\___/ \__, |\__,_|\___| 
                                     __/ |            
                                    |___/             
  Linux Optimization CLI for Docker & Git Heavy Development
======================================================================{cls.RESET}
"""
        print(banner)


    @classmethod
    def print_section(cls, title: str) -> None:
        """Prints a styled section header."""
        print(f"\n{cls.BOLD}{cls.CYAN}--- {title} ---{cls.RESET}\n")

    @classmethod
    def print_status_summary(cls, audit_results: List[CheckResult]) -> None:
        """Prints a high-level audit summary badge bar."""
        total = sum(len(r.items) for r in audit_results)
        passed = sum(sum(1 for i in r.items if i.status == CheckStatus.PASS) for r in audit_results)
        warned = sum(sum(1 for i in r.items if i.status == CheckStatus.WARN) for r in audit_results)
        failed = sum(sum(1 for i in r.items if i.status == CheckStatus.FAIL) for r in audit_results)

        print(f"{cls.BOLD}Audit Overview:{cls.RESET} ", end="")
        print(f"{cls.GREEN}✅ {passed} Passed{cls.RESET} | ", end="")
        print(f"{cls.YELLOW}⚠️ {warned} Warnings{cls.RESET} | ", end="")
        print(f"{cls.RED}❌ {failed} Non-Optimal{cls.RESET} | ", end="")
        print(f"{cls.WHITE}Total: {total}{cls.RESET}\n")

    @classmethod
    def render_table(cls, result: CheckResult) -> None:
        """Renders a styled table for a module's audit results without truncation."""
        import shutil
        import textwrap

        print(f"{cls.BOLD}{cls.MAGENTA}▶ Module: {result.module_name}{cls.RESET} ({result.category.value})")
        
        if not result.items:
            print("  No metrics recorded.\n")
            return

        term_width = shutil.get_terminal_size((140, 24)).columns

        w_key = max(len("Key / Metric"), *(len(i.key) for i in result.items))
        w_curr = max(len("Current Value"), *(len(i.current_value) for i in result.items))
        w_rec = max(len("Recommended"), *(len(i.recommended_value) for i in result.items))
        w_status = 10

        # Remaining width for description column
        fixed_width = w_key + w_curr + w_rec + w_status + 12
        w_desc = max(40, term_width - fixed_width)

        col_widths = [w_key, w_curr, w_rec, w_status, w_desc]
        headers = ["Key / Metric", "Current Value", "Recommended", "Status", "Description"]

        header_str = " | ".join(f"{h:<{w}}" for h, w in zip(headers, col_widths))
        sep_str = "-+-".join("-" * w for w in col_widths)

        print(f"{cls.BOLD}{header_str}{cls.RESET}")
        print(f"{cls.DIM}{sep_str}{cls.RESET}")

        for item in result.items:
            st_icon = "PASS" if item.status == CheckStatus.PASS else ("WARN" if item.status == CheckStatus.WARN else "FAIL")
            st_color = item.status.color

            desc_lines = textwrap.wrap(item.description, width=w_desc) or [""]

            row_first = (
                f"{item.key:<{w_key}} | "
                f"{item.current_value:<{w_curr}} | "
                f"{item.recommended_value:<{w_rec}} | "
                f"{st_color}{st_icon:<10}{cls.RESET} | "
                f"{cls.DIM}{desc_lines[0]:<{w_desc}}{cls.RESET}"
            )
            print(row_first)

            for sub_line in desc_lines[1:]:
                row_sub = (
                    f"{'':<{w_key}} | "
                    f"{'':<{w_curr}} | "
                    f"{'':<{w_rec}} | "
                    f"{'':<10} | "
                    f"{cls.DIM}{sub_line:<{w_desc}}{cls.RESET}"
                )
                print(row_sub)
        print()

    @classmethod
    def render_optimization_results(cls, results: List[OptimizationResult], dry_run: bool = False) -> None:
        """Renders optimization execution results."""
        cls.print_section("Optimization Execution Results" + (" [DRY-RUN]" if dry_run else ""))

        for res in results:
            status_tag = f"{cls.GREEN}[SUCCESS]{cls.RESET}" if res.success else f"{cls.RED}[FAILED]{cls.RESET}"
            print(f"{status_tag} {cls.BOLD}{res.module_name}{cls.RESET}: {res.message}")

            if res.applied_items:
                print(f"  {cls.GREEN}Applied Tweaks:{cls.RESET} {', '.join(res.applied_items)}")
            if res.failed_items:
                print(f"  {cls.RED}Failed Tweaks:{cls.RESET} {', '.join(res.failed_items)}")
            if res.backup_file:
                print(f"  {cls.CYAN}Backup Saved:{cls.RESET} {res.backup_file}")
            
            if dry_run and res.commands_executed:
                print(f"  {cls.YELLOW}Proposed Operations ({len(res.commands_executed)}):{cls.RESET}")
                for cmd in res.commands_executed[:5]:
                    print(f"    - {cmd}")
                if len(res.commands_executed) > 5:
                    print(f"    ... and {len(res.commands_executed) - 5} more proposed commands")
            print()

    @classmethod
    def prompt_menu(cls) -> str:
        """Renders interactive main menu choices and returns choice string."""
        print(f"{cls.BOLD}{cls.CYAN}Select an action:{cls.RESET}")
        print(f"  {cls.BOLD}1.{cls.RESET} Run System Audit (Check current configuration)")
        print(f"  {cls.BOLD}2.{cls.RESET} Apply All Recommended Optimizations")
        print(f"  {cls.BOLD}3.{cls.RESET} Selective Optimization (Choose specific modules)")
        print(f"  {cls.BOLD}4.{cls.RESET} Run Dry-Run Simulation (Preview changes without applying)")
        print(f"  {cls.BOLD}5.{cls.RESET} Export Audit Report (Markdown / JSON)")
        print(f"  {cls.BOLD}6.{cls.RESET} Exit")
        print()
        
        try:
            choice = input(f"{cls.BOLD}{cls.YELLOW}Enter choice [1-6]: {cls.RESET}").strip()
            return choice
        except (KeyboardInterrupt, EOFError):
            return "6"
