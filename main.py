#!/usr/bin/env python3
"""
Linux Optimizer CLI launcher script.
Run: python3 main.py
"""

import sys
from pathlib import Path

# Add project root directory to sys.path
sys.path.insert(0, str(Path(__file__).parent))

from linux_optimizer.cli import main

if __name__ == "__main__":
    main()
