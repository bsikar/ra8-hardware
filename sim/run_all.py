#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Cross-platform ngspice regression runner for RA8P1 e-reader Rev 1.

Discovers ngspice automatically (NGSPICE_BIN env var, PATH, or standard Windows
install paths such as C:\\Spice64\\bin\\ngspice_con.exe), executes registered
SPICE verification benches in batch mode, stores netlists/logs under sim/out/,
validates explicit numerical pass criteria, and writes sim/out/results.json.

All downstream Phase 1-4 SPICE studies (wet-port OVP/inhibit, 2S power-button
sequencing, TPS651851 HV rail startup/discharge, microSD power cycle, DAC I/V
noise/stability, and headphone amp stability/SOA/DC-fault relay) register as
named test functions in TESTS below.

Usage:
    python sim/run_all.py              # Run all registered tests
    python sim/run_all.py --list       # List registered test names
    python sim/run_all.py lc_filter    # Run specific test(s)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable

SIM = Path(__file__).resolve().parent
OUT = SIM / "out"

WINDOWS_CANDIDATES = (
    Path(r"C:\Spice64\bin\ngspice_con.exe"),
    Path(r"C:\Spice64\bin\ngspice.exe"),
    Path(r"C:\Program Files\Spice64\bin\ngspice_con.exe"),
    Path(r"C:\Program Files\Spice64\bin\ngspice.exe"),
)


def find_ngspice() -> str:
    """Locate a runnable ngspice CLI executable across Windows and POSIX."""
    env_bin = os.environ.get("NGSPICE_BIN")
    if env_bin:
        p = Path(env_bin)
        if p.is_file():
            return str(p)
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

    raise FileNotFoundError(
        "Could not locate ngspice. Install ngspice (e.g. C:\\Spice64\\bin\\ngspice_con.exe "
        "on Windows) or set NGSPICE_BIN."
    )


def run_spice(ngspice_bin: str, name: str, netlist: str, timeout: int = 120) -> dict[str, float]:
    """Write netlist, invoke ngspice in batch mode, parse scalar measurements."""
    OUT.mkdir(parents=True, exist_ok=True)
    cir_path = OUT / f"{name}.cir"
    log_path = OUT / f"{name}.log"
    cir_path.write_text(netlist.strip() + "\n", encoding="utf-8")

    proc = subprocess.run(
        [ngspice_bin, "-b", str(cir_path)],
        cwd=SIM,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    log_text = proc.stdout + ("\n" + proc.stderr if proc.stderr else "")
    log_path.write_text(log_text, encoding="utf-8")

    lower = log_text.lower()
    if proc.returncode != 0 or "fatal" in lower or "simulation interrupted" in lower:
        raise RuntimeError(
            f"ngspice failed for {name!r} (rc={proc.returncode}); see {log_path}"
        )

    values: dict[str, float] = {}
    for key, val in re.findall(
        r"^\s*([a-z_][a-z0-9_]*)\s*=\s*([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)",
        log_text,
        re.M | re.I,
    ):
        values[key.lower()] = float(val)
    return values


def test_lc_power_filter_smoke(ngspice_bin: str) -> dict[str, object]:
    """Self-test LC power-rail filter: AC switching attenuation and damped step settling."""
    ac_netlist = """* Rev 1 LC power-filter AC smoke benchmark (3.3 V @ 1 A nominal load)
VIN in 0 dc 0 ac 1
L1 in mid 2.2u
RL1 mid filt 50m
C1 filt c1e 22u
RC1 c1e 0 5m
C2 filt c2e 47u
RC2 c2e 0 0.47
RLOAD filt 0 3.3
.control
ac dec 50 100 10meg
meas ac gain_100hz find vdb(filt) at=100
meas ac peak_db max vdb(filt)
meas ac atten_1p5mhz find vdb(filt) at=1.5meg
meas ac atten_2p2mhz find vdb(filt) at=2.2meg
.endc
.end
"""
    ac_vals = run_spice(ngspice_bin, "smoke_lc_filter_ac", ac_netlist)

    tran_netlist = """* Rev 1 LC power-filter transient soft-start step (0 -> 3.3 V in 100 us)
VIN in 0 pwl(0 0 100u 3.3 5m 3.3)
L1 in mid 2.2u
RL1 mid filt 50m
C1 filt c1e 22u
RC1 c1e 0 5m
C2 filt c2e 47u
RC2 c2e 0 0.47
RLOAD filt 0 3.3
.control
tran 2u 5m 0 2u
meas tran vout_max max v(filt)
meas tran vout_settled find v(filt) at=4.9m
.endc
.end
"""
    tran_vals = run_spice(ngspice_bin, "smoke_lc_filter_tran", tran_netlist)

    gain_100hz = ac_vals["gain_100hz"]
    peak_db = ac_vals["peak_db"]
    atten_1p5mhz = ac_vals["atten_1p5mhz"]
    atten_2p2mhz = ac_vals["atten_2p2mhz"]
    vout_max = tran_vals["vout_max"]
    vout_settled = tran_vals["vout_settled"]

    assert gain_100hz > -0.5, f"Unexpected DC passband loss: {gain_100hz} dB"
    assert peak_db < 3.0, f"LC filter resonance underdamped: {peak_db} dB"
    assert atten_1p5mhz < -30.0, f"Insufficient 1.5 MHz attenuation: {atten_1p5mhz} dB"
    assert atten_2p2mhz < -35.0, f"Insufficient 2.2 MHz attenuation: {atten_2p2mhz} dB"
    assert 3.20 <= vout_settled <= 3.35, f"Settled voltage out of range: {vout_settled} V"
    assert vout_max <= 3.50, f"Excessive step overshoot: {vout_max} V"

    return {
        "pass": True,
        "ac_gain_100hz_db": gain_100hz,
        "ac_peak_db": peak_db,
        "ac_atten_1p5mhz_db": atten_1p5mhz,
        "ac_atten_2p2mhz_db": atten_2p2mhz,
        "tran_vout_max_v": vout_max,
        "tran_vout_settled_v": vout_settled,
    }


def test_rc_inrush_smoke(ngspice_bin: str) -> dict[str, object]:
    """Self-test RC soft-charge / wet-port precharge transient at 2S max VSYS (8.4 V)."""
    netlist = """* Rev 1 RC precharge / inrush smoke check at 2S VSYS = 8.4 V
VSYS vsys 0 pwl(0 0 1u 8.4 1m 8.4)
RSER vsys vout 10
CLOAD vout 0 10u
RBLEED vout 0 10k
.control
tran 1u 1m 0 1u
let iin = -i(VSYS)
meas tran i_inrush_pk max iin
meas tran vout_900u find v(vout) at=900u
.endc
.end
"""
    vals = run_spice(ngspice_bin, "smoke_rc_inrush", netlist)
    i_pk = vals["i_inrush_pk"]
    v_end = vals["vout_900u"]

    assert 0.70 <= i_pk <= 0.86, f"Inrush peak outside expected 10 ohm bound: {i_pk} A"
    assert v_end >= 8.30, f"RC node did not settle near 8.4 V: {v_end} V"

    return {
        "pass": True,
        "vsys_v": 8.4,
        "i_inrush_peak_a": i_pk,
        "vout_900us_v": v_end,
    }


TESTS: dict[str, Callable[[str], dict[str, object]]] = {
    "lc_power_filter_smoke": test_lc_power_filter_smoke,
    "rc_inrush_smoke": test_rc_inrush_smoke,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tests", nargs="*", help="Optional subset of test names to run")
    parser.add_argument("--list", action="store_true", help="List registered tests and exit")
    args = parser.parse_args(argv)

    if args.list:
        for name in TESTS:
            print(name)
        return 0

    selected = args.tests or list(TESTS.keys())
    unknown = [t for t in selected if t not in TESTS]
    if unknown:
        print(f"ERROR: Unknown SPICE test(s): {', '.join(unknown)}", file=sys.stderr)
        print(f"Available: {', '.join(TESTS.keys())}", file=sys.stderr)
        return 2

    ngspice_bin = find_ngspice()
    print(f"Using ngspice: {ngspice_bin}")

    results: dict[str, object] = {
        "ngspice_bin": ngspice_bin,
        "tests": {},
    }
    for name in selected:
        print(f"Running SPICE test: {name} ...", flush=True)
        res = TESTS[name](ngspice_bin)
        results["tests"][name] = res
        print(f"  PASS: {json.dumps(res)}")

    OUT.mkdir(parents=True, exist_ok=True)
    out_name = "results.json" if not args.tests else f"results_{'_'.join(selected)}.json"
    out_file = OUT / out_name
    out_file.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_file}")
    print("ALL SPICE REGRESSION TESTS PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
