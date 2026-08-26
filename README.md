# Linux Optimizer CLI for Docker & Git Development

An interactive, modular, object-oriented Python CLI application designed to audit and optimize Linux system configurations for heavy development workloads involving Docker containers and large Git repositories.

---

## Features

- 🔍 **Comprehensive System Audit**: Evaluates current Linux settings against high-performance dev environment benchmarks.
- ⚡ **Inotify Optimization**: Increases `fs.inotify.max_user_watches` (524,288) and `fs.inotify.max_user_instances` (8,192) to eliminate IDE/watcher crashes (`ENOSPC`).
- 📁 **File Descriptors & Process Limits (`ulimit`)**: Boosts `fs.file-max` (2,097,152), `nofile` open files (1,048,576), `nproc` max processes/threads (524,288), `memlock` locked memory (`unlimited`), and systemd default limits (`DefaultLimitNOFILE`, `DefaultLimitNPROC`, `DefaultLimitMEMLOCK`).
- 🐙 **Git Development Tuning**: Configures `core.preloadindex`, `core.fscache`, `gc.auto`, `feature.manyFiles`, `index.version=4`, `pack.threads`, and auto-pruning.
- 🐳 **Docker Engine & Container Tweaks**: Sets up `/etc/docker/daemon.json` for container log rotation (`max-size: 100m`, `max-file: 5`), container `nofile` ulimits, and 10x concurrent downloads.
- 🧠 **Kernel Memory & Swap**: Sets `vm.max_map_count` (524,288 for Elasticsearch/Node/Kafka), `vm.swappiness` (10), `vm.vfs_cache_pressure` (50), and `net.core.somaxconn` (4,096).
- 🛡️ **Safe & Reversible**: Includes `--dry-run` simulation mode and creates timestamped configuration backups before making changes.
- 📊 **Report Generation**: Exports audit reports in Markdown (`.md`) or JSON (`.json`) formats.

---

## Quick Start

Run directly using Python 3 (no external dependencies required):

```bash
# Run interactive CLI menu
python3 main.py

# Run non-interactive system audit check
python3 main.py --audit

# Perform dry-run simulation of all recommended tweaks
python3 main.py --dry-run --apply-all

# Apply system optimizations (requires sudo for system-level tweaks)
sudo python3 main.py --apply-all

# Export audit report to Markdown
python3 main.py --export-report md --output audit_report.md
```

---

## Architecture & Module Design

```
linux_optimizer/
├── __init__.py
├── __main__.py
├── cli.py                 # CLI controller and interactive terminal loop
├── ui.py                  # ANSI terminal formatter, tables, banners
├── core/
│   ├── base.py            # BaseTweaker abstract class, CheckResult, TweakItem
│   ├── executor.py        # SystemExecutor for subprocesses, files, sysctl, backups
│   └── runner.py          # OptimizationEngine orchestrator & report exporter
└── modules/
    ├── inotify.py         # Inotify file watching module
    ├── nofile.py          # Open file descriptors (nofile) module
    ├── git.py             # Git global configuration module
    ├── docker.py          # Docker daemon configuration module
    └── kernel_memory.py   # Kernel memory, swap, and network socket module
```

---

## Running Unit Tests

Run the automated unit test suite using standard Python `unittest`:

```bash
python3 -m unittest discover -s tests -v
```

---

## License

MIT License.
