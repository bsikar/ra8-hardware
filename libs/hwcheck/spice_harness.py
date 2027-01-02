# SPDX-License-Identifier: MIT
"""Unified cross-platform ngspice discovery, batch runner, and measurement parser."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

WINDOWS_CANDIDATES = (
    Path(r"C:\Spice64\bin\ngspice_con.exe"),
    Path(r"C:\Spice64\bin\ngspice.exe"),
    Path(r"C:\Program Files\Spice64\bin\ngspice_con.exe"),
    Path(r"C:\Program Files\Spice64\bin\ngspice.exe"),
)

_MEAS_RE = re.compile(
    r"^\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)",
    re.MULTILINE,
)


def find_ngspice() -> str:
    """Locate a runnable ngspice CLI executable across POSIX and Windows."""
    env_bin = os.environ.get("NGSPICE_BIN")
    if env_bin:
        candidate = Path(env_bin)
        if candidate.is_file():
            return str(candidate)
        resolved = shutil.which(env_bin)
        if resolved:
            return resolved
        raise FileNotFoundError(f"NGSPICE_BIN={env_bin!r} does not exist")

    for name in ("ngspice_con.exe", "ngspice_con", "ngspice.exe", "ngspice"):
        resolved = shutil.which(name)
        if resolved:
            return resolved

    if os.name == "nt":
        for candidate in WINDOWS_CANDIDATES:
            if candidate.is_file():
                return str(candidate)

    raise FileNotFoundError("Could not locate ngspice on PATH; install ngspice or set NGSPICE_BIN.")


def run_ngspice(
    ngspice_bin: str,
    cir_name: str,
    netlist: str,
    *,
    out_dir: Path,
    timeout: int = 120,
    encoding: str = "utf-8",
) -> dict[str, float]:
    """Write a SPICE netlist, run ngspice in batch mode, and parse ``.meas`` scalars."""
    out_dir.mkdir(parents=True, exist_ok=True)
    if not cir_name.endswith(".cir"):
        cir_name = f"{cir_name}.cir"
    cir_path = out_dir / cir_name
    log_path = out_dir / f"{Path(cir_name).stem}.log"
    cir_path.write_text(netlist.strip() + "\n", encoding=encoding)

    proc = subprocess.run(
        [ngspice_bin, "-b", str(cir_path)],
        cwd=out_dir.parent,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    combined = proc.stdout + ("\n" + proc.stderr if proc.stderr else "")
    log_path.write_text(combined, encoding="utf-8")

    low = combined.lower()
    if proc.returncode != 0 or "fatal" in low or "simulation interrupted" in low:
        raise RuntimeError(
            f"ngspice failed on {cir_name} (rc={proc.returncode}); see {log_path}:\n"
            f"{combined[-1200:]}"
        )

    return {m.group(1).lower(): float(m.group(2)) for m in _MEAS_RE.finditer(combined)}


def run_ngspice_wrdata(
    ngspice_bin: str,
    netlist: str,
    dat_names: list[str],
    *,
    timeout: int = 180,
) -> dict[str, Any]:
    """Run ngspice on a netlist emitting ``wrdata`` files and return loaded numpy arrays."""
    import numpy as np

    with tempfile.TemporaryDirectory(prefix="ra8_spice_") as tmpd:
        tmp = Path(tmpd)
        cir = tmp / "sim.cir"
        cir.write_text(netlist.strip() + "\n", encoding="utf-8")
        res = subprocess.run(
            [ngspice_bin, "-b", str(cir)],
            cwd=str(tmp),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        if res.returncode != 0:
            raise RuntimeError(
                f"ngspice failed (rc={res.returncode}):\n{res.stdout[-1500:]}\n{res.stderr[-1500:]}"
            )
        out: dict[str, Any] = {}
        for name in dat_names:
            fpath = tmp / name
            if not fpath.is_file():
                raise FileNotFoundError(
                    f"ngspice did not emit {name}. stdout tail:\n{res.stdout[-1200:]}"
                )
            arr = np.loadtxt(fpath)
            if arr.ndim == 1:
                arr = arr.reshape(1, -1)
            out[name] = arr
        return out


def require_range(
    checks: list[dict[str, object]],
    name: str,
    value: float,
    bounds: tuple[float, float],
    unit: str,
) -> None:
    """Record a bounded scalar verification check."""
    lo, hi = bounds
    checks.append(
        {
            "name": name,
            "value": round(value, 6),
            "min": lo,
            "max": hi,
            "unit": unit,
            "passed": lo <= value <= hi,
        }
    )
