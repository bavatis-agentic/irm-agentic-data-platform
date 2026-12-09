"""Backend runtime paths and IRM package configuration."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SYS_PACKAGE = ROOT / "sys"
if str(SYS_PACKAGE) not in sys.path:
    sys.path.insert(0, str(SYS_PACKAGE))

from irm import config  # noqa: E402
