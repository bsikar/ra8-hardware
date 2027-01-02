# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Brighton Sikarskie
"""Espresso ngspice harness wrapper backed by shared ``libs/hwcheck/spice_harness.py``."""

from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from libs.hwcheck.spice_harness import (  # noqa: E402
    WINDOWS_CANDIDATES,
    find_ngspice,
    require_range,
)
from libs.hwcheck.spice_harness import run_ngspice as _run_ngspice  # noqa: E402

OUT_DIR = Path(__file__).resolve().parent / "out"


def run_ngspice(
    ngspice_bin: str,
    cir_name: str,
    netlist: str,
    *,
    out_dir: Path = OUT_DIR,
    timeout: int = 90,
) -> dict[str, float]:
    """Write a SPICE netlist, run ngspice in batch mode, and parse ``.meas`` scalars."""
    return _run_ngspice(
        ngspice_bin,
        cir_name,
        netlist,
        out_dir=out_dir,
        timeout=timeout,
        encoding="ascii",
    )


__all__ = ["OUT_DIR", "WINDOWS_CANDIDATES", "find_ngspice", "require_range", "run_ngspice"]
