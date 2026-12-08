#!/usr/bin/env python3
"""Run freequota-agent straight from a checkout, without installing it.

Usage:
    python fqa.py chat "用一句话解释什么是向量数据库"
    python fqa.py weather 北京
    python fqa.py providers
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from freequota.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
