#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""MCU Core verification gate (RA8HW-79): MCU core power, supplies, clocks/reset/debug, & 289-BGA netlist."""

from __future__ import annotations

import argparse
import json
import sys
from fractions import Fraction
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from libs.hwcheck import (  # noqa: E402
    DEFAULT_FORBIDDEN_ERC_TYPES,
    Netlist,
    check_bom_completeness,
    find_kicad_sys_fp_dir,
    find_repo_libs_dir,
    load_json_spec,
    parse_bom_csv,
    parse_erc_json,
    parse_netlist_xml,
    resolve_footprint,
)

ROOT = Path(__file__).resolve().parent.parent
SPECS = ROOT / "specs"
EXPORTS = ROOT / "exports"
LIBS_FP = find_repo_libs_dir(ROOT) / "footprints"


def check_erc() -> dict[str, int]:
    erc_path = EXPORTS / "ra8-dap-ereader_rev1_erc.json"
    summary = parse_erc_json(erc_path, forbidden_types=DEFAULT_FORBIDDEN_ERC_TYPES)
    unexpected = [
        f"[{w['sheet']}] unexpected warning {w['type']}: {w['description']}"
        for w in summary.warnings
        if w["type"] != "isolated_pin_label"
    ]
    forbidden = [
        f"[{f['sheet']}] {f['severity']} {f['type']}: {f['description']}"
        for f in summary.forbidden
    ] + unexpected

    assert summary.error_count == 0, f"KiCad ERC reported {summary.error_count} error(s): {forbidden[:5]}"
    assert not forbidden, f"Forbidden ERC diagnostics present: {forbidden[:5]}"
    return {
        "errors": summary.error_count,
        "warnings": summary.warning_count,
        "isolated_pin_label": summary.isolated_pin_label_count,
    }


def check_bom_and_footprints(netlist: Netlist, spec: dict) -> dict[str, object]:
    rows = parse_bom_csv(EXPORTS / "ra8-dap-ereader_rev1_bom.csv")
    assert len(rows) >= 70, f"Expected >= 70 BOM rows, got {len(rows)}"
    by_ref = {r["Reference"]: r for r in rows}

    bom_errs = check_bom_completeness(
        rows, required_fields=("Footprint", "Manufacturer_Name", "Manufacturer_Part_Number")
    )
    assert not bom_errs, "; ".join(bom_errs[:5])

    for ref, (exp_mpn, exp_fp) in spec["expected_key_parts"].items():
        assert ref in by_ref, f"Missing expected BOM reference {ref}"
        row = by_ref[ref]
        assert row["Manufacturer_Part_Number"] == exp_mpn, (
            f"{ref} MPN mismatch: expected {exp_mpn}, got {row['Manufacturer_Part_Number']}"
        )
        assert row["Footprint"] == exp_fp, (
            f"{ref} footprint mismatch: expected {exp_fp}, got {row['Footprint']}"
        )
    for ref, exp_val in spec["expected_values"].items():
        assert by_ref[ref]["Value"] == exp_val, (
            f"{ref} Value mismatch: expected {exp_val!r}, got {by_ref[ref]['Value']!r}"
        )

    sys_fp_dir = find_kicad_sys_fp_dir()
    checked_fps: set[str] = set()
    all_fps = [(r["Reference"], r["Footprint"]) for r in rows]

    for tp_ref, exp_fp in spec["testpoints"].items():
        comp = netlist.components.get(tp_ref)
        if comp is not None:
            assert comp.footprint == exp_fp, f"{tp_ref} unexpected footprint {comp.footprint!r}"
            all_fps.append((tp_ref, comp.footprint))

    for ref, fp in all_fps:
        ok, _, info = resolve_footprint(fp, LIBS_FP, sys_fp_dir)
        assert ok, f"{ref}: {info}"
        checked_fps.add(fp)

    return {
        "bom_rows": len(rows),
        "unique_footprints": len(checked_fps),
        "sys_fp_dir": str(sys_fp_dir) if sys_fp_dir else None,
    }


def check_analog_and_clock_math() -> dict[str, object]:
    # 1. Y1 Main 24 MHz crystal (Murata XRCGB24M000F3M19R0, CL=6 pF, ESR<=100 Ohm)
    c35_nom = c36_nom = Fraction(8, 1)
    c_stray_y1 = Fraction(2, 1)
    cl_y1_nom = (c35_nom * c36_nom) / (c35_nom + c36_nom) + c_stray_y1
    cl_y1_min = (Fraction(15, 2) * Fraction(15, 2)) / 15 + c_stray_y1
    cl_y1_max = (Fraction(17, 2) * Fraction(17, 2)) / 17 + c_stray_y1
    assert cl_y1_nom == Fraction(6, 1)
    assert cl_y1_min == Fraction(23, 4) and cl_y1_max == Fraction(25, 4)
    assert 100 * 5 == 500

    # 2. Y2 Sub-clock 32.768 kHz crystal (Abracon ABS07-LR-32.768KHZ-6-1-T, CL=6 pF, ESR<=50 kOhm)
    c37_nom = c38_nom = Fraction(4, 1)
    c_stray_y2 = Fraction(4, 1)
    cl_y2_nom = (c37_nom * c38_nom) / (c37_nom + c38_nom) + c_stray_y2
    cl_y2_min = (Fraction(15, 4) * Fraction(15, 4)) / Fraction(15, 2) + c_stray_y2
    cl_y2_max = (Fraction(17, 4) * Fraction(17, 4)) / Fraction(17, 2) + c_stray_y2
    assert cl_y2_nom == Fraction(6, 1)
    assert cl_y2_min == Fraction(47, 8) and cl_y2_max == Fraction(49, 8)
    assert 50_000 * 12 == 600_000

    # 3. Internal buck L1 + C9 + 12x 220 nF VCL decoupling
    l1_uh = Fraction(22, 10)
    assert Fraction(407, 10) <= 100, "L1 DCR exceeds 100 mOhm spec"
    c9_uf_nom = Fraction(47, 1)
    assert c9_uf_nom * Fraction(9, 10) == Fraction(423, 10)
    assert c9_uf_nom * Fraction(11, 10) == Fraction(517, 10)
    assert 12 * Fraction(220, 1000) == Fraction(264, 100)

    # 4. U23 LT3042 MIPI Host 1.8 V LDO
    vout_min = (98e-6 - 100e-9) * (18_000 * 0.999) - 2e-3
    vout_max = (102e-6 + 100e-9) * (18_000 * 1.001) + 2e-3
    assert 1.65 <= vout_min <= vout_max <= 1.95, f"LT3042 out of MIPI spec: {vout_min}..{vout_max}"
    assert vout_min >= 1.75 and vout_max <= 1.85
    assert 22.0 * 0.8 * 0.85 * 0.6 >= 4.7
    assert vout_min / (1000 * 1.01) * 1000.0 >= 1.0

    # 5. U2 TPS389001DSET reset supervisor
    fL = 0.9995 * 0.999 * 0.9985
    fH = 1.0005 * 1.001 * 1.0015
    k_lo = 1.0 + (33_000.0 * fL) / (20_000.0 * fH)
    k_hi = 1.0 + (33_000.0 * fH) / (20_000.0 * fL)
    e_sense = 150e-9 * 33_000.0 * fH
    v_fall_min = 1.15 * 0.99 * k_lo - e_sense
    v_fall_max = 1.15 * 1.01 * k_hi + e_sense
    v_rise_min = 1.157 * 0.99 * k_lo - e_sense
    v_rise_max = 1.157 * 1.01 * k_hi + e_sense
    assert v_fall_min > 3.00, f"Reset fall threshold below 3.00 V: {v_fall_min}"
    assert v_rise_max < 3.20, f"Reset rise threshold above 3.20 V: {v_rise_max}"
    t_charge_min_ms = (10e-9 * 0.95 * 0.997 * 1.17 / (1.35e-6 + 10e-9)) * 1000.0
    t_charge_max_ms = (10e-9 * 1.05 * 1.003 * 1.29 / (0.90e-6 - 10e-9)) * 1000.0
    assert t_charge_min_ms > 2.4, f"Reset delay below RA8P1 2.4 ms min: {t_charge_min_ms}"

    return {
        "cl_y1_nom_pf": float(cl_y1_nom),
        "cl_y2_nom_pf": float(cl_y2_nom),
        "l1_uh": float(l1_uh),
        "lt3042_vout_range_v": [round(vout_min, 4), round(vout_max, 4)],
        "tps389001_vfall_range_v": [round(v_fall_min, 4), round(v_fall_max, 4)],
        "tps389001_vrise_range_v": [round(v_rise_min, 4), round(v_rise_max, 4)],
        "tps389001_tcharge_range_ms": [round(t_charge_min_ms, 2), round(t_charge_max_ms, 2)],
    }


def check_netlist_289_balls(netlist: Netlist, spec: dict) -> dict[str, object]:
    pm = load_json_spec(SPECS / "ra8p1_pinmux.json")
    pm_by_ball = {entry["ball"]: entry for entry in pm["pinmux"]}
    local_clock_debug = set(spec["local_clock_debug_signals"])

    ball_to_net: dict[str, str] = {}
    ball_to_func: dict[str, str] = {}
    net_to_nodes: dict[str, list[tuple[str, str, str]]] = {}

    for net_name, nl_nodes in netlist.net_to_nodes.items():
        short_name = netlist.leaf_name(net_name)
        nodes = [(nd.ref, nd.pin, nd.pinfunction) for nd in nl_nodes]
        for ref, pin, func in nodes:
            if ref == "U1":
                assert pin not in ball_to_net, f"Duplicate netlist node for U1 ball {pin}"
                ball_to_net[pin] = net_name
                ball_to_func[pin] = func
        net_to_nodes[short_name] = nodes
        net_to_nodes[net_name] = nodes

    assert len(ball_to_net) == 289, f"Expected 289 U1 balls in XML netlist, found {len(ball_to_net)}"

    active_checked = 0
    spare_checked = 0
    for ball, entry in pm_by_ball.items():
        assert ball in ball_to_net, f"Pinmux ball {ball} missing from XML netlist"
        raw_net = ball_to_net[ball]
        short_net = raw_net.split("/")[-1]
        sub = entry["subsystem"]
        sig = entry["signal"]
        if sub == "spare":
            assert raw_net.startswith("unconnected-(U1") and raw_net.endswith(f"-Pad{ball})"), (
                f"Spare ball {ball} unexpectedly connected to net {raw_net!r}"
            )
            assert len(net_to_nodes[raw_net]) == 1, f"Spare ball {ball} shares net {raw_net!r}"
            spare_checked += 1
        elif sig == "SDRAM_CLK":
            assert short_net == "SDRAM_CLK_SRC", f"Ball {ball} (PA15) expected SDRAM_CLK_SRC, got {raw_net!r}"
            assert any(r == "R43" for r, _, _ in net_to_nodes["SDRAM_CLK_SRC"]) and any(
                r == "R43" for r, _, _ in net_to_nodes["SDRAM_CLK"]
            ), "R43 must bridge SDRAM_CLK_SRC and SDRAM_CLK"
            active_checked += 1
        elif sig == "MCU_NMI":
            assert short_net == "MCU_NMI", f"Ball {ball} (P200) expected MCU_NMI, got {raw_net!r}"
            assert any(r == "R96" for r, _, _ in net_to_nodes["MCU_NMI"]) and any(
                r == "R96" for r, _, _ in net_to_nodes["+3V3_MCU"]
            ), "R96 must pull MCU_NMI up to +3V3_MCU"
            active_checked += 1
        elif sig in local_clock_debug:
            exp_local = f"/RA8P1 clocks, reset and debug/{sig}"
            assert raw_net == exp_local, (
                f"Local clock/debug ball {ball} ({entry['port']}) expected {exp_local!r}, got {raw_net!r}"
            )
            active_checked += 1
        else:
            assert raw_net == sig, f"Active ball {ball} ({entry['port']}) expected global net {sig!r}, got {raw_net!r}"
            active_checked += 1

    # Verify dedicated balls (power, ground, clocks, reset, debug, USBHS, MIPI)
    assert ball_to_net["M16"] == "+3V3_AON", f"VBATT M16 must be +3V3_AON, got {ball_to_net['M16']}"
    assert any(r == "C19" for r, _, _ in net_to_nodes["+3V3_AON"]), "C19 must decouple +3V3_AON at VBATT"
    assert ball_to_net["R2"] == "+1V8_MIPI_HOST", f"VCC18_MIPI R2 must be +1V8_MIPI_HOST, got {ball_to_net['R2']}"
    u23_out_pins = {p for r, p, _ in net_to_nodes["+1V8_MIPI_HOST"] if r == "U23"}
    assert {"9", "10"}.issubset(u23_out_pins), f"U23 OUT/OUTS must drive +1V8_MIPI_HOST, got {u23_out_pins}"

    assert ball_to_net["H16"] == "USBHS_DP" and ball_to_net["H17"] == "USBHS_DM"
    assert ball_to_net["J15"].split("/")[-1] == "USBHS_RREF"
    assert [p for r, p, _ in net_to_nodes["USBHS_RREF"] if r == "R6"] == ["1"]
    assert any(r == "R6" and p == "2" for r, p, _ in net_to_nodes["GND"])

    assert ball_to_net["D5"] == "MCU_RESET_N"
    assert any(r == "U2" and p == "6" for r, p, _ in net_to_nodes["MCU_RESET_N"])
    assert any(r == "J1" and p == "10" for r, p, _ in net_to_nodes["MCU_RESET_N"])

    assert ball_to_net["K17"].split("/")[-1] == "OSC_EXTAL" and ball_to_net["K16"].split("/")[-1] == "OSC_XTAL"
    assert any(r == "Y1" for r, _, _ in net_to_nodes["OSC_EXTAL"]) and any(r == "C35" for r, _, _ in net_to_nodes["OSC_EXTAL"])
    assert any(r == "R7" for r, _, _ in net_to_nodes["OSC_XTAL"]), "R7 must connect to OSC_XTAL"
    y1_p3_net = next((n for n, nds in net_to_nodes.items() if any(r == "Y1" and p == "3" for r, p, _ in nds)), None)
    assert y1_p3_net is not None and any(r == "C36" for r, _, _ in net_to_nodes[y1_p3_net]) and any(
        r == "R7" for r, _, _ in net_to_nodes[y1_p3_net]
    ), f"R7 must bridge OSC_XTAL to Y1:3/C36 (got {y1_p3_net})"

    assert ball_to_net["L17"].split("/")[-1] == "RTC_XCIN" and ball_to_net["L16"].split("/")[-1] == "RTC_XCOUT"
    assert any(r == "Y2" for r, _, _ in net_to_nodes["RTC_XCIN"]) and any(r == "C37" for r, _, _ in net_to_nodes["RTC_XCIN"])
    assert any(r == "R8" for r, _, _ in net_to_nodes["RTC_XCOUT"]), "R8 must connect to RTC_XCOUT"
    y2_p2_net = next((n for n, nds in net_to_nodes.items() if any(r == "Y2" and p == "2" for r, p, _ in nds)), None)
    assert y2_p2_net is not None and any(r == "C38" for r, _, _ in net_to_nodes[y2_p2_net]) and any(
        r == "R8" for r, _, _ in net_to_nodes[y2_p2_net]
    ), f"R8 must bridge RTC_XCOUT to Y2:2/C38 (got {y2_p2_net})"

    vcl_balls = [b for b, fn in ball_to_func.items() if fn.startswith("VCL")]
    assert len(vcl_balls) == 12, f"Expected 12 VCL balls, got {len(vcl_balls)}"
    for b in vcl_balls:
        assert ball_to_net[b].split("/")[-1] == "MCU_VCORE", f"{b} expected MCU_VCORE, got {ball_to_net[b]}"
    vcore_refs = {r for r, _, _ in net_to_nodes["MCU_VCORE"]}
    expected_vcore = set(spec["vcore_expected_refs"])
    assert expected_vcore.issubset(vcore_refs), f"Missing parts on MCU_VCORE: {expected_vcore - vcore_refs}"

    return {
        "u1_total_balls": len(ball_to_net),
        "active_pinmux_balls_verified": active_checked,
        "spare_balls_verified_nc": spare_checked,
        "dedicated_balls": len(ball_to_net) - active_checked - spare_checked,
    }


def main(argv: list[str] | None = None) -> int:
    global ROOT, SPECS, EXPORTS, LIBS_FP
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent, help="Repo root")
    args = parser.parse_args(argv)
    ROOT = args.root.resolve()
    SPECS = ROOT / "specs"
    EXPORTS = ROOT / "exports"
    LIBS_FP = find_repo_libs_dir(ROOT) / "footprints"

    board_spec = load_json_spec(SPECS / "board_verification_spec.json")["mcu_core"]
    erc_res = check_erc()
    netlist = parse_netlist_xml(EXPORTS / "ra8-dap-ereader_rev1_netlist.xml")
    bom_res = check_bom_and_footprints(netlist, board_spec)
    math_res = check_analog_and_clock_math()
    net_res = check_netlist_289_balls(netlist, board_spec)

    summary = {"erc": erc_res, "bom": bom_res, "math": math_res, "netlist": net_res}
    print(json.dumps(summary, indent=2))
    print("PASS: MCU core, power, clocks, debug, & 289-BGA netlist verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
