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
import os
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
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


def _norm_net(net: str) -> str:
    n = net.strip().split("/")[-1]
    if n.startswith("unconnected-"):
        return "NC"
    return n


def _parse_ui_connector_nets(net_path: Path, ref: str) -> dict[str, str]:
    txt = net_path.read_text(encoding="utf-8")
    mapping: dict[str, str] = {}
    for m in re.finditer(r'\(net\s+\(code\s+"[^"]+"\)\s+\(name\s+"([^"]+)"\)(.*?)\n\s*\)\s*(?=\(net|\))', txt, re.S):
        net_name = _norm_net(m.group(1))
        for nm in re.finditer(rf'\(node\s+\(ref\s+"{re.escape(ref)}"\)\s+\(pin\s+"([^"]+)"\)', m.group(2)):
            mapping[nm.group(1)] = net_name
    return mapping


def _parse_hv_connector_nets(xml_path: Path, ref: str) -> dict[str, str]:
    root = ET.parse(xml_path).getroot()
    mapping: dict[str, str] = {}
    for net in root.findall("./nets/net"):
        net_name = _norm_net(net.attrib.get("name", ""))
        for node in net.findall("node"):
            if node.attrib.get("ref") == ref:
                mapping[node.attrib.get("pin", "")] = net_name
    return mapping


def check_cross_board_harness(espresso_root: Path = ESPRESSO_ROOT) -> list[str]:
    """Verify 34/34 pin-for-pin net parity between UI J5 and HV J209."""
    ui_net = espresso_root / "ui" / "exports" / "espresso_ui_netlist.net"
    hv_xml = espresso_root / "hv" / "exports" / "espresso_hv_netlist.xml"
    if not ui_net.is_file() or not hv_xml.is_file():
        return [f"Missing netlist(s) for cross-board harness parity: {ui_net.name}, {hv_xml.name}"]
    ui_pins = _parse_ui_connector_nets(ui_net, "J5")
    hv_pins = _parse_hv_connector_nets(hv_xml, "J209")
    errors: list[str] = []
    if len(ui_pins) != 34 or len(hv_pins) != 34:
        errors.append(f"Expected 34 pins on J5 ({len(ui_pins)}) and J209 ({len(hv_pins)})")
    for p in range(1, 35):
        ps = str(p)
        un, hn = ui_pins.get(ps, "MISSING"), hv_pins.get(ps, "MISSING")
        if p == 34:  # SHIELD_DRAIN: open on UI, tied to GND at HV end only
            if un != "NC" or hn != "GND":
                errors.append(f"Harness pin 34 SHIELD_DRAIN expected UI=NC/HV=GND, got UI={un}/HV={hn}")
            continue
        if un != hn:
            errors.append(f"Harness pin {ps} mismatch: UI J5={un!r} vs HV J209={hn!r}")
    return errors


def check_ic_pin_counts_and_footprints(espresso_root: Path = ESPRESSO_ROOT) -> list[str]:
    """Verify real IC pin counts, single-package U1, and critical footprints."""
    errors: list[str] = []
    ui_net = espresso_root / "ui" / "exports" / "espresso_ui_netlist.net"
    hv_xml = espresso_root / "hv" / "exports" / "espresso_hv_netlist.xml"
    if ui_net.is_file():
        ui_txt = ui_net.read_text(encoding="utf-8")
        # Single U1 check (no U301/U302!)
        for bad_ref in ('"U301"', '"U302"', '"U10"', '"J2"'):
            if f'(comp (ref {bad_ref})' in ui_txt:
                errors.append(f"Removed/duplicate component {bad_ref} found in UI netlist")
        if "BGA289C65P17X17_1200X1200X138" not in ui_txt:
            errors.append("UI U1 missing 12x12mm 0.65mm BGA289C65P17X17_1200X1200X138 footprint")
        for ref, exp_pins, fp_sub in (
            ("U2", 29, "XCVR_ESP32-C6-WROOM-1-N8"),
            ("U11", 5, "SOT-353_SC-70-5"),
            ("J1", 41, "Hirose_FH12-40S-0.5SH"),
            ("J5", 34, "Molex_8783234xx_2x17"),
            ("SW4", 2, "SW_Tactile_SPST_Angled_PTS645Vx58-2LFS"),
            ("SW5", 2, "SW_Tactile_SPST_Angled_PTS645Vx58-2LFS"),
            ("D10", 2, "D_SOD-323"),
            ("D11", 2, "D_SOD-323"),
        ):
            pins = _parse_ui_connector_nets(ui_net, ref)
            if len(pins) != exp_pins:
                errors.append(f"UI {ref} pin count {len(pins)} != expected {exp_pins}")
            if fp_sub not in ui_txt:
                errors.append(f"UI {ref} missing footprint {fp_sub!r}")
    if hv_xml.is_file():
        root = ET.parse(hv_xml).getroot()
        fp_by_ref = {c.attrib.get("ref", ""): (c.findtext("footprint") or "") for c in root.findall("./components/comp")}
        for ref, exp_pins, fp_sub in (
            ("U204", 21, "TQFN-20-1EP_5x5mm"),
            ("U200", 4, "DIP-6_W10.16mm"),
            ("U201", 4, "DIP-6_W10.16mm"),
            ("U202", 4, "DIP-6_W10.16mm"),
            ("PS200", 4, "RECOM_RAC15-05SK"),
            ("J209", 34, "Molex_8783234xx_2x17"),
        ):
            pins = _parse_hv_connector_nets(hv_xml, ref)
            if len(pins) != exp_pins:
                errors.append(f"HV {ref} pin count {len(pins)} != expected {exp_pins}")
            if fp_sub not in fp_by_ref.get(ref, ""):
                errors.append(f"HV {ref} footprint {fp_by_ref.get(ref)!r} missing {fp_sub!r}")
    return errors


def check_mechanical_gate(espresso_root: Path = ESPRESSO_ROOT) -> list[str]:
    """Verify mechanical CAD STEP audit PASS, cabinet height < 457.2 mm, and UL 94 V-0 1591DBK."""
    errors: list[str] = []
    mech = espresso_root / "mechanical"
    audit_path = mech / "exports" / "step_audit_report.json"
    metrics_path = mech / "exports" / "build_metrics.json"
    bom_path = mech / "mechanical_bom.csv"
    if not audit_path.is_file() or not metrics_path.is_file():
        return ["Missing mechanical step_audit_report.json or build_metrics.json"]
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    if audit.get("all_passed") is not True:
        errors.append("mechanical step_audit_report.json all_passed != true")
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    h_mm = float(metrics.get("total_installed_height_mm", 999.0))
    if h_mm >= 457.2:
        errors.append(f"Mechanical total installed height {h_mm} mm >= 457.2 mm US cabinet limit")
    if bom_path.is_file():
        bom_txt = bom_path.read_text(encoding="utf-8")
        if "1591DBK" not in bom_txt:
            errors.append("mechanical_bom.csv missing UL 94 V-0 Hammond 1591DBK")
        if "1591XXCSBK" in bom_txt:
            errors.append("mechanical_bom.csv still references banned UL 94 HB 1591XXCSBK")
    return errors


def _kicad_sys_fp_dirs() -> tuple[Path, ...]:
    cands: list[Path] = []
    env_dir = os.environ.get("KICAD10_FOOTPRINT_DIR")
    if env_dir:
        cands.append(Path(env_dir))
    cands.extend(
        (
            Path(r"C:\Program Files\KiCad\10.0\share\kicad\footprints"),
            Path.home() / "AppData/Local/Programs/KiCad/10.0/share/kicad/footprints",
            Path("/usr/share/kicad/footprints"),
        )
    )
    return tuple(cands)


def _find_footprint_mod(fp_str: str, espresso_root: Path) -> Path | None:
    if ":" not in fp_str:
        return None
    lib, name = fp_str.split(":", 1)
    bases = (
        *_kicad_sys_fp_dirs(),
        espresso_root.parent / "libs" / "footprints",
        espresso_root / "hv" / "local_lib",
        espresso_root / "ui" / "local_lib",
    )
    for base in bases:
        candidate = base / f"{lib}.pretty" / f"{name}.kicad_mod"
        if candidate.is_file():
            return candidate
    return None


def check_symbol_to_footprint_pads(espresso_root: Path = ESPRESSO_ROOT) -> list[str]:
    """Verify every on-board symbol pin matches a real pad in its assigned .kicad_mod footprint."""
    errors: list[str] = []
    boards: list[tuple[str, bool, Path]] = [
        ("UI", False, espresso_root / "ui" / "exports" / "espresso_ui_netlist.net"),
        ("HV", True, espresso_root / "hv" / "exports" / "espresso_hv_netlist.xml"),
    ]
    kicad_fps_available = any(p.is_dir() for p in _kicad_sys_fp_dirs())
    for label, is_xml, net_path in boards:
        if not net_path.is_file():
            continue
        fps: dict[str, str] = {}
        pins: dict[str, set[str]] = {}
        if not is_xml:
            txt = net_path.read_text(encoding="utf-8")
            for m in re.finditer(r'\(comp\s+\(ref\s+"([^"]+)"\).*?\(footprint\s+"([^"]+)"\)', txt, re.S):
                fps[m.group(1)] = m.group(2)
            for m in re.finditer(r'\(node\s+\(ref\s+"([^"]+)"\)\s+\(pin\s+"([^"]+)"\)', txt):
                pins.setdefault(m.group(1), set()).add(m.group(2))
        else:
            root = ET.parse(net_path).getroot()
            for comp in root.findall("./components/comp"):
                fp_el = comp.find("footprint")
                if fp_el is not None and fp_el.text:
                    fps[comp.attrib.get("ref", "")] = fp_el.text
            for node in root.findall("./nets/net/node"):
                pins.setdefault(node.attrib.get("ref", ""), set()).add(node.attrib.get("pin", ""))

        for ref, fp in sorted(fps.items()):
            if "OffBoard" in fp:
                continue
            mod = _find_footprint_mod(fp, espresso_root)
            if mod is None:
                if kicad_fps_available or fp.startswith(("Processors:", "Peripherals:", "Espresso_HV:")):
                    errors.append(f"{label} {ref} missing footprint file for {fp!r}")
                continue
            mod_txt = mod.read_text(encoding="utf-8", errors="ignore")
            pads = set(re.findall(r'\(pad\s+"?([^\s"]+)"?', mod_txt))
            if not pads:
                continue  # Mechanical / off-board marker footprint with 0 copper pads
            missing = sorted(pins.get(ref, set()) - pads)
            if missing:
                errors.append(
                    f"{label} {ref} ({fp}) symbol pins missing from footprint pads: {missing}"
                )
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
    errors.extend(check_cross_board_harness(espresso_root))
    errors.extend(check_ic_pin_counts_and_footprints(espresso_root))
    errors.extend(check_symbol_to_footprint_pads(espresso_root))
    errors.extend(check_mechanical_gate(espresso_root))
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
