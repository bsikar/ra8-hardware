#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Brighton Sikarskie
"""Composite full-board verification gate for ra8-espresso-controller/ (RA8FW-2088).

Verifies:
1. All Phase 0 specs, BOM, isolation rules, purchasing_authorized: false, and optional
   ra8-espresso-controller/hv/exports/ + ra8-espresso-controller/ui/exports/ via check_espresso_safety
2. Committed real ngspice simulation report ra8-espresso-controller/sim/out/results.json passes 5/5 benches
   (ac_zerocross, triac_snubber, safety_interlock, sensors, display_bias) with 0 failed checks
3. Zero MATLAB files anywhere under ra8-espresso-controller/
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
ESPRESSO_ROOT = SCRIPTS_DIR.parent
DEFAULT_SPECS = ESPRESSO_ROOT / "specs"
DEFAULT_SIM_RESULTS = ESPRESSO_ROOT / "sim" / "out" / "results.json"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from check_espresso_safety import run_gate as run_safety_gate  # noqa: E402

REQUIRED_BENCHES = (
    "ac_zerocross",
    "triac_snubber",
    "safety_interlock",
    "sensors",
    "display_bias",
)


def check_sim_results(results_path: Path) -> list[str]:
    """Validate that all 5 real ngspice benches passed in results.json."""
    if not results_path.is_file():
        return [f"Missing ngspice simulation results: {results_path}"]
    data = json.loads(results_path.read_text(encoding="utf-8"))
    errors: list[str] = []
    if data.get("all_passed") is not True:
        errors.append("sim results.json reports all_passed != true")

    results = data.get("results", [])
    if not isinstance(results, list):
        return ["Malformed results list in sim results.json"]

    by_name = {str(item.get("bench", "")): item for item in results if isinstance(item, dict)}
    for req in REQUIRED_BENCHES:
        if req not in by_name:
            errors.append(f"Missing required ngspice bench {req!r} in results.json")
            continue
        bench = by_name[req]
        if bench.get("passed") is not True:
            errors.append(f"ngspice bench {req!r} did not pass")
        checks = bench.get("checks", [])
        if not isinstance(checks, list) or not checks:
            errors.append(f"ngspice bench {req!r} has zero checks")
            continue
        for chk in checks:
            if not isinstance(chk, dict) or chk.get("passed") is not True:
                errors.append(f"ngspice bench {req!r} failed check: {chk}")
    return errors


def check_no_matlab(root: Path) -> list[str]:
    """Enforce zero MATLAB files anywhere under ra8-espresso-controller/."""
    errors: list[str] = []
    if not root.is_dir():
        return errors
    for path in sorted(root.rglob("*")):
        if path.is_file() and (
            path.suffix.lower() in (".m", ".matlab", ".mlx", ".slx")
            or "matlab" in path.parts
        ):
            errors.append(f"Forbidden MATLAB artifact present: {path}")
    return errors


def run_full_board(
    specs_dir: Path = DEFAULT_SPECS,
    sim_results: Path = DEFAULT_SIM_RESULTS,
    espresso_root: Path = ESPRESSO_ROOT,
) -> list[str]:
    """Run all espresso full-board verification checks."""
    errors: list[str] = []
    errors.extend(run_safety_gate(specs_dir))
    errors.extend(check_sim_results(sim_results))
    errors.extend(check_no_matlab(espresso_root))
    return errors


def run_selftest() -> int:
    """Prove full-board gate passes on live artifacts and catches missing/failed sim or MATLAB."""
    failures: list[str] = []
    live_errors = run_full_board()
    if live_errors:
        failures.append(f"Live full-board gate failed: {live_errors}")

    with tempfile.TemporaryDirectory(prefix="espresso-full-selftest-") as raw:
        tmp = Path(raw)
        # Negative 1: Missing 5th bench in results.json
        incomplete = tmp / "incomplete_results.json"
        incomplete.write_text(
            json.dumps(
                {
                    "all_passed": True,
                    "results": [
                        {"bench": b, "passed": True, "checks": [{"name": "ok", "passed": True}]}
                        for b in REQUIRED_BENCHES[:-1]
                    ],
                }
            ),
            encoding="utf-8",
        )
        if not check_sim_results(incomplete):
            failures.append("Missing 5th ngspice bench failed to trip gate")

        # Negative 2: Failed check inside a bench
        failed_sim = tmp / "failed_results.json"
        failed_sim.write_text(
            json.dumps(
                {
                    "all_passed": False,
                    "results": [
                        {"bench": b, "passed": True, "checks": [{"name": "ok", "passed": True}]}
                        for b in REQUIRED_BENCHES[:-1]
                    ]
                    + [
                        {
                            "bench": REQUIRED_BENCHES[-1],
                            "passed": False,
                            "checks": [{"name": "bad", "passed": False}],
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        if not check_sim_results(failed_sim):
            failures.append("Failed ngspice check failed to trip gate")

        # Negative 3: Stray MATLAB file
        mat_dir = tmp / "matlab_check"
        mat_dir.mkdir()
        (mat_dir / "plant.m").write_text("% forbidden\n", encoding="utf-8")
        if not check_no_matlab(mat_dir):
            failures.append("Forbidden MATLAB file failed to trip gate")

    if failures:
        for msg in failures:
            print(f"SELFTEST FAIL: {msg}", file=sys.stderr)
        return 1

    print(
        "PASS check_espresso_full_board --selftest: live specs + 5/5 ngspice results + "
        "zero-MATLAB + negative fixtures verified."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for the composite espresso full-board verification gate."""
    parser = argparse.ArgumentParser(description="Espresso composite full-board gate.")
    parser.add_argument("--specs-dir", type=Path, default=DEFAULT_SPECS)
    parser.add_argument("--sim-results", type=Path, default=DEFAULT_SIM_RESULTS)
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)

    if args.selftest:
        return run_selftest()

    errors = run_full_board(args.specs_dir, args.sim_results)
    if errors:
        for err in errors:
            print(f"FAIL full_board: {err}", file=sys.stderr)
        return 1

    print(
        "PASS check_espresso_full_board: 0 errors "
        "(specs locked, safety gate PASS, 5/5 ngspice benches PASS, 0 MATLAB files)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
