"""
Unit test suite for Linux Optimizer CLI package.
"""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from linux_optimizer.core.base import CheckResult, CheckStatus, OptimizationResult, RiskLevel, Category
from linux_optimizer.core.executor import SystemExecutor
from linux_optimizer.core.runner import OptimizationEngine
from linux_optimizer.modules.inotify import InotifyTweaker
from linux_optimizer.modules.nofile import NofileTweaker
from linux_optimizer.modules.git import GitTweaker
from linux_optimizer.modules.docker import DockerTweaker
from linux_optimizer.modules.kernel_memory import KernelMemoryTweaker


class TestSystemExecutor(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.executor = SystemExecutor(dry_run=True, backup_dir=self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_dry_run_command(self):
        code, out, err = self.executor.run_cmd(["echo", "hello"])
        self.assertEqual(code, 0)
        self.assertIn("[DRY-RUN]", out)
        self.assertTrue(len(self.executor.proposed_actions) > 0)

    def test_json_read_write(self):
        json_path = Path(self.temp_dir.name) / "test.json"
        data = {"key": "value", "number": 42}
        
        # Test dry-run write
        ok, msg, bak = self.executor.write_json(json_path, data)
        self.assertTrue(ok)
        self.assertIn("Would write", msg)

        # Test live write
        live_executor = SystemExecutor(dry_run=False, backup_dir=self.temp_dir.name)
        ok, msg, bak = live_executor.write_json(json_path, data)
        self.assertTrue(ok)
        self.assertTrue(json_path.exists())

        read_data = live_executor.read_json(json_path)
        self.assertEqual(read_data, data)


class TestModules(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.executor = SystemExecutor(dry_run=True, backup_dir=self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_inotify_tweaker(self):
        tweaker = InotifyTweaker(self.executor)
        self.assertEqual(tweaker.name, "Inotify File Watching")
        self.assertEqual(tweaker.category, Category.INOTIFY)
        
        result = tweaker.check()
        self.assertIsInstance(result, CheckResult)
        self.assertEqual(len(result.items), 3)

        opt_result = tweaker.apply(dry_run=True)
        self.assertTrue(opt_result.success)
        self.assertEqual(len(opt_result.applied_items), 3)

    def test_nofile_tweaker(self):
        tweaker = NofileTweaker(self.executor)
        result = tweaker.check()
        self.assertEqual(len(result.items), 7)
        
        opt_result = tweaker.apply(dry_run=True)
        self.assertTrue(opt_result.success)
        self.assertEqual(len(opt_result.applied_items), 7)

    def test_nofile_systemd_limits_use_live_values(self):
        """systemd DefaultLimit* items are graded from `systemctl show`, soft limit first."""
        tweaker = NofileTweaker(self.executor)
        live = {
            "DefaultLimitNOFILE": "524288",
            "DefaultLimitNOFILESoft": "1024",
            "DefaultLimitNPROC": "infinity",
            "DefaultLimitNPROCSoft": "infinity",
            "DefaultLimitMEMLOCK": "8388608",
            "DefaultLimitMEMLOCKSoft": "8388608",
        }
        self.executor.read_systemd_property = lambda prop, user=False: live.get(prop)
        self.executor.read_file = lambda path: None

        items = {item.key: item for item in tweaker.check().items}

        # Hard limit is high but the soft limit is the stock 1024 -> still pending.
        self.assertEqual(items["systemd.DefaultLimitNOFILE"].status, CheckStatus.WARN)
        self.assertEqual(items["systemd.DefaultLimitNOFILE"].current_value, "1024 soft / 524288 hard")
        self.assertEqual(items["systemd.DefaultLimitNPROC"].status, CheckStatus.PASS)
        # MEMLOCK must be infinity, a large byte count is not enough.
        self.assertEqual(items["systemd.DefaultLimitMEMLOCK"].status, CheckStatus.WARN)

    def test_nofile_systemd_limits_unknown_without_systemd(self):
        """Without a queryable systemd manager the items report UNKNOWN, not a failure."""
        tweaker = NofileTweaker(self.executor)
        self.executor.read_systemd_property = lambda prop, user=False: None

        for item in tweaker.check().items:
            if item.key.startswith("systemd."):
                self.assertEqual(item.status, CheckStatus.UNKNOWN)

    def test_nofile_systemd_dropin_pending_reexec(self):
        """A drop-in that the running manager has not loaded yet is called out."""
        tweaker = NofileTweaker(self.executor)
        self.executor.read_systemd_property = lambda prop, user=False: "1024"
        self.executor.read_file = lambda path: "[Manager]\nDefaultLimitNOFILE=1048576\n"

        items = {item.key: item for item in tweaker.check().items}
        self.assertIn("daemon-reexec", items["systemd.DefaultLimitNOFILE"].current_value)
        self.assertNotIn("daemon-reexec", items["systemd.DefaultLimitNPROC"].current_value)

    def test_git_tweaker(self):
        tweaker = GitTweaker(self.executor)
        self.assertFalse(tweaker.requires_root)
        result = tweaker.check()
        self.assertEqual(len(result.items), 9)

        opt_result = tweaker.apply(dry_run=True)
        self.assertTrue(opt_result.success)
        self.assertEqual(len(opt_result.applied_items), 9)

    def test_docker_tweaker(self):
        tweaker = DockerTweaker(self.executor)
        result = tweaker.check()
        self.assertEqual(len(result.items), 3)

        opt_result = tweaker.apply(dry_run=True)
        self.assertTrue(opt_result.success)

    def test_kernel_memory_tweaker(self):
        tweaker = KernelMemoryTweaker(self.executor)
        result = tweaker.check()
        self.assertEqual(len(result.items), 4)

        opt_result = tweaker.apply(dry_run=True)
        self.assertTrue(opt_result.success)


class TestOptimizationEngine(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.executor = SystemExecutor(dry_run=True, backup_dir=self.temp_dir.name)
        self.engine = OptimizationEngine(self.executor)
        self.engine.register_module_class(InotifyTweaker)
        self.engine.register_module_class(GitTweaker)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_registered_modules(self):
        mods = self.engine.get_registered_modules()
        self.assertEqual(len(mods), 2)

    def test_audit(self):
        results = self.engine.audit()
        self.assertEqual(len(results), 2)

    def test_report_generation(self):
        results = self.engine.audit()
        md_report = self.engine.export_report_markdown(results)
        self.assertIn("# Linux Optimizer System Audit Report", md_report)
        self.assertIn("Inotify File Watching", md_report)

        json_report = self.engine.export_report_json(results)
        parsed = json.loads(json_report)
        self.assertIn("timestamp", parsed)
        self.assertEqual(len(parsed["modules"]), 2)


if __name__ == "__main__":
    unittest.main()
