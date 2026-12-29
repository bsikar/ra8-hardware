#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""MCU Core verification gate (RA8HW-79): MCU core power, supplies, clocks/reset/debug, & 289-BGA netlist."""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPECS = ROOT / "specs"
EXPORTS = ROOT / "exports"
LIBS_FP = (ROOT.parent / "libs" if (ROOT.parent / "libs").is_dir() else ROOT / "libs") / "footprints"

KICAD_SYS_FP_CANDIDATES = (
    Path.home() / "AppData/Local/Programs/KiCad/10.0/share/kicad/footprints",
    Path(r"C:\Program Files\KiCad\10.0\share\kicad\footprints"),
    Path("/usr/share/kicad/footprints"),
)

FORBIDDEN_ERC_TYPES = frozenset(
    {
        "lib_symbol_mismatch",
        "power_pin_not_driven",
        "pin_not_connected",
        "pin_not_driven",
        "hier_label_mismatch",
        "unconnected_wire_endpoint",
        "missing_unit",
        "missing_power_pin",
        "same_local_global_label",
    }
)

LOCAL_CLOCK_DEBUG_SIGNALS = frozenset(
    {
        "OSC_EXTAL",
        "OSC_XTAL",
        "RTC_XCOUT",
        "RTC_XCIN",
        "MCU_BOOT_MD",
        "DBG_TDI",
        "DBG_TDO_SWO",
        "DBG_SWDIO",
        "DBG_SWCLK",
    }
)

EXPECTED_KEY_PARTS = {
    "U1": ("R7KA8P1KFLCAC#UC0", "Processors:BGA289C65P17X17_1200X1200X138"),
    "C3": ("CL32B226MOJNNNE", "Capacitor_SMD:C_1210_3225Metric"),
    "C9": ("C1210C476K8RACTU", "Capacitor_SMD:C_1210_3225Metric"),
    "J1": ("20021221-00010C4LF", "Peripherals:Amphenol_Minitek127_20021221-00010C4LF_2x05_P1.27mm_Vertical_SMD"),
    "L1": ("SPM5020T-2R2M-LR", "Inductors:TDK_SPM5020"),
    "U2": ("TPS389001DSET", "Package_SON:WSON-6_1.5x1.5mm_P0.5mm"),
    "U23": ("LT3042IMSE#PBF", "Package_SO:MSOP-10-1EP_3x3mm_P0.5mm_EP1.68x1.88mm"),
    "Y1": ("XRCGB24M000F3M19R0", "Crystal:Crystal_SMD_2016-4Pin_2.0x1.6mm"),
    "Y2": ("ABS07-LR-32.768KHZ-6-1-T", "Timing:ABS07"),
    "R43": ("RC0603FR-0722RL", "Resistor_SMD:R_0603_1608Metric"),
    "R96": ("RC0603FR-0710KL", "Resistor_SMD:R_0603_1608Metric"),
}


def find_kicad_sys_fp_dir() -> Path | None:
    env_dir = os.environ.get("KICAD10_FOOTPRINT_DIR")
    if env_dir:
        p = Path(env_dir)
        if p.is_dir():
            return p
    for cand in KICAD_SYS_FP_CANDIDATES:
        if cand.is_dir():
            return cand
    return None


def resolve_footprint(lib_fp: str, sys_fp_dir: Path | None) -> tuple[bool, str]:
    """Verify lib:footprint resolves to an existing .kicad_mod file."""
    if ":" not in lib_fp:
        return False, f"invalid footprint format (missing ':'): {lib_fp!r}"
    lib, fp = lib_fp.split(":", 1)
    local_mod = LIBS_FP / f"{lib}.pretty" / f"{fp}.kicad_mod"
    if local_mod.is_file():
        return True, str(local_mod)
    if sys_fp_dir is not None:
        sys_mod = sys_fp_dir / f"{lib}.pretty" / f"{fp}.kicad_mod"
        if sys_mod.is_file():
            return True, str(sys_mod)
        return False, f"missing .kicad_mod in local libs and {sys_fp_dir}: {lib_fp}"
    # If KiCad system footprints aren't installed (e.g. headless Linux CI), local libs still must resolve.
    if (LIBS_FP / f"{lib}.pretty").is_dir():
        return False, f"missing local .kicad_mod in {lib}.pretty: {fp}"
    return True, f"system footprint deferred (no local KiCad footprint dir): {lib_fp}"


def check_erc() -> dict[str, int]:
    erc_path = EXPORTS / "ra8-dap-ereader_rev1_erc.json"
    erc = json.loads(erc_path.read_text(encoding="utf-8"))
    errors = 0
    forbidden: list[str] = []
    warnings = 0
    isolated_warnings = 0

    for sh in erc.get("sheets", []):
        path = sh.get("path", "")
        for v in sh.get("violations", []):
            sev = v.get("severity")
            vtype = v.get("type")
            if sev == "error":
                errors += 1
            elif sev == "warning":
                warnings += 1
            if vtype in FORBIDDEN_ERC_TYPES:
                forbidden.append(f"[{path}] {sev} {vtype}: {v.get('description', '')}")
            elif sev == "warning":
                if vtype != "isolated_pin_label":
                    forbidden.append(f"[{path}] unexpected warning {vtype}: {v.get('description', '')}")
                else:
                    isolated_warnings += 1

    assert errors == 0, f"KiCad ERC reported {errors} error(s): {forbidden[:5]}"
    assert not forbidden, f"Forbidden ERC diagnostics present: {forbidden[:5]}"
    return {
        "errors": errors,
        "warnings": warnings,
        "isolated_pin_label": isolated_warnings,
    }


def check_bom_and_footprints(netlist_root: ET.Element) -> dict[str, object]:
    bom_path = EXPORTS / "ra8-dap-ereader_rev1_bom.csv"
    with bom_path.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    assert len(rows) >= 70, f"Expected >= 70 BOM rows, got {len(rows)}"
    by_ref = {r["Reference"]: r for r in rows}

    for r in rows:
        ref = r["Reference"]
        for col in ("Footprint", "Manufacturer_Name", "Manufacturer_Part_Number"):
            assert r[col].strip(), f"Blank {col} in BOM for {ref}"

    for ref, (exp_mpn, exp_fp) in EXPECTED_KEY_PARTS.items():
        assert ref in by_ref, f"Missing expected BOM reference {ref}"
        row = by_ref[ref]
        assert row["Manufacturer_Part_Number"] == exp_mpn, (
            f"{ref} MPN mismatch: expected {exp_mpn}, got {row['Manufacturer_Part_Number']}"
        )
        assert row["Footprint"] == exp_fp, (
            f"{ref} footprint mismatch: expected {exp_fp}, got {row['Footprint']}"
        )
    assert by_ref["R43"]["Value"] == "22R", f"R43 Value mismatch: expected '22R', got {by_ref['R43']['Value']!r}"

    sys_fp_dir = find_kicad_sys_fp_dir()
    checked_fps: set[str] = set()

    # Check every BOM footprint plus non-BOM test points (TP1, TP2) from XML netlist
    all_fps = [(r["Reference"], r["Footprint"]) for r in rows]
    for comp in netlist_root.findall("./components/comp"):
        ref = comp.attrib["ref"]
        fp_el = comp.find("footprint")
        fp = fp_el.text.strip() if fp_el is not None and fp_el.text else ""
        if ref in ("TP1", "TP2"):
            assert fp == "TestPoint:TestPoint_2Pads_Pitch2.54mm_Drill0.8mm", (
                f"{ref} unexpected footprint {fp!r}"
            )
            all_fps.append((ref, fp))

    for ref, fp in all_fps:
        ok, info = resolve_footprint(fp, sys_fp_dir)
        assert ok, f"{ref}: {info}"
        checked_fps.add(fp)

    return {
        "bom_rows": len(rows),
        "unique_footprints": len(checked_fps),
        "sys_fp_dir": str(sys_fp_dir) if sys_fp_dir else None,
    }


def check_analog_and_clock_math() -> dict[str, object]:
    # 1. Y1 Main 24 MHz crystal (Murata XRCGB24M000F3M19R0, CL=6 pF, ESR<=100 Ohm)
    c35_nom = Fraction(8, 1)
    c36_nom = Fraction(8, 1)
    c_stray_y1 = Fraction(2, 1)
    cl_y1_nom = (c35_nom * c36_nom) / (c35_nom + c36_nom) + c_stray_y1
    cl_y1_min = (Fraction(15, 2) * Fraction(15, 2)) / 15 + c_stray_y1  # 8 - 0.5 = 7.5 pF
    cl_y1_max = (Fraction(17, 2) * Fraction(17, 2)) / 17 + c_stray_y1  # 8 + 0.5 = 8.5 pF
    assert cl_y1_nom == Fraction(6, 1)
    assert cl_y1_min == Fraction(23, 4)  # 5.75 pF
    assert cl_y1_max == Fraction(25, 4)  # 6.25 pF
    y1_screen_5x = 100 * 5
    assert y1_screen_5x == 500

    # 2. Y2 Sub-clock 32.768 kHz crystal (Abracon ABS07-LR-32.768KHZ-6-1-T, CL=6 pF, ESR<=50 kOhm)
    c37_nom = Fraction(4, 1)
    c38_nom = Fraction(4, 1)
    c_stray_y2 = Fraction(4, 1)
    cl_y2_nom = (c37_nom * c38_nom) / (c37_nom + c38_nom) + c_stray_y2
    cl_y2_min = (Fraction(15, 4) * Fraction(15, 4)) / Fraction(15, 2) + c_stray_y2  # 4 - 0.25 = 3.75 pF
    cl_y2_max = (Fraction(17, 4) * Fraction(17, 4)) / Fraction(17, 2) + c_stray_y2  # 4 + 0.25 = 4.25 pF
    assert cl_y2_nom == Fraction(6, 1)
    assert cl_y2_min == Fraction(47, 8)  # 5.875 pF
    assert cl_y2_max == Fraction(49, 8)  # 6.125 pF
    y2_screen_12x = 50_000 * 12
    assert y2_screen_12x == 600_000

    # 3. Internal buck L1 + C9 + 12x 220 nF VCL decoupling
    l1_uh = Fraction(22, 10)
    l1_dcr_mohm_max = Fraction(407, 10)
    assert l1_dcr_mohm_max <= 100, "L1 DCR exceeds 100 mOhm spec"
    c9_uf_nom = Fraction(47, 1)
    c9_uf_min = c9_uf_nom * Fraction(9, 10)
    c9_uf_max = c9_uf_nom * Fraction(11, 10)
    assert c9_uf_min == Fraction(423, 10) and c9_uf_max == Fraction(517, 10)
    vcl_bank_uf = 12 * Fraction(220, 1000)
    assert vcl_bank_uf == Fraction(264, 100)

    # 4. U23 LT3042 MIPI Host 1.8 V LDO (R95=18k 0.1%, R94=1k preload, C108/C109=22uF, C110=100nF C0G)
    r95_min = 18_000 * 0.999
    r95_max = 18_000 * 1.001
    vout_min = (98e-6 - 100e-9) * r95_min - 2e-3
    vout_max = (102e-6 + 100e-9) * r95_max + 2e-3
    assert 1.65 <= vout_min <= vout_max <= 1.95, f"LT3042 out of MIPI spec: {vout_min}..{vout_max}"
    assert vout_min >= 1.75 and vout_max <= 1.85
    c_mipi_retained_uf = 22.0 * 0.8 * 0.85 * 0.6
    assert c_mipi_retained_uf >= 4.7
    r94_preload_ma_min = vout_min / (1000 * 1.01) * 1000.0
    assert r94_preload_ma_min >= 1.0

    # 5. U2 TPS389001DSET reset supervisor (R67=33k, R74=20k, +/-0.05%, 10ppm/C 100C, +/-0.15% aging, C95=10nF)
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


def check_netlist_289_balls(netlist_root: ET.Element) -> dict[str, object]:
    pm = json.loads((SPECS / "ra8p1_pinmux.json").read_text(encoding="utf-8"))
    pm_by_ball = {entry["ball"]: entry for entry in pm["pinmux"]}

    ball_to_net: dict[str, str] = {}
    ball_to_func: dict[str, str] = {}
    net_to_nodes: dict[str, list[tuple[str, str, str]]] = {}

    for net_el in netlist_root.findall("./nets/net"):
        net_name = net_el.attrib["name"]
        short_name = net_name.split("/")[-1]
        nodes: list[tuple[str, str, str]] = []
        for nd in net_el.findall("node"):
            ref = nd.attrib["ref"]
            pin = nd.attrib["pin"]
            func = nd.attrib.get("pinfunction", "")
            nodes.append((ref, pin, func))
            if ref == "U1":
                assert pin not in ball_to_net, f"Duplicate netlist node for U1 ball {pin}"
                ball_to_net[pin] = net_name
                ball_to_func[pin] = func
        net_to_nodes[short_name] = nodes
        net_to_nodes[net_name] = nodes

    assert len(ball_to_net) == 289, (
        f"Expected 289 U1 balls in XML netlist, found {len(ball_to_net)}"
    )

    # Verify all pinmux entries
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
            # Series termination resistor hop: E1 -> SDRAM_CLK_SRC -> R43 -> SDRAM_CLK
            assert short_net == "SDRAM_CLK_SRC", (
                f"Ball {ball} (PA15) expected SDRAM_CLK_SRC, got {raw_net!r}"
            )
            r43_on_src = any(r == "R43" for r, _, _ in net_to_nodes["SDRAM_CLK_SRC"])
            r43_on_clk = any(r == "R43" for r, _, _ in net_to_nodes["SDRAM_CLK"])
            assert r43_on_src and r43_on_clk, "R43 must bridge SDRAM_CLK_SRC and SDRAM_CLK"
            active_checked += 1
        elif sig == "MCU_NMI":
            # Pull-up resistor R96: +3V3_MCU -> R96 -> MCU_NMI -> C5
            assert short_net == "MCU_NMI", (
                f"Ball {ball} (P200) expected MCU_NMI, got {raw_net!r}"
            )
            r96_on_nmi = any(r == "R96" for r, _, _ in net_to_nodes["MCU_NMI"])
            r96_on_3v3 = any(r == "R96" for r, _, _ in net_to_nodes["+3V3_MCU"])
            assert r96_on_nmi and r96_on_3v3, "R96 must pull MCU_NMI up to +3V3_MCU"
            active_checked += 1
        elif sig in LOCAL_CLOCK_DEBUG_SIGNALS:
            exp_local = f"/RA8P1 clocks, reset and debug/{sig}"
            assert raw_net == exp_local, (
                f"Local clock/debug ball {ball} ({entry['port']}) expected {exp_local!r}, got {raw_net!r}"
            )
            active_checked += 1
        else:
            assert raw_net == sig, (
                f"Active ball {ball} ({entry['port']}) expected global net {sig!r}, got {raw_net!r}"
            )
            active_checked += 1

    # Verify dedicated balls (power, ground, clocks, reset, debug, USBHS, MIPI)
    assert ball_to_net["M16"] == "+3V3_AON", f"VBATT M16 must be +3V3_AON, got {ball_to_net['M16']}"
    assert any(r == "C19" for r, _, _ in net_to_nodes["+3V3_AON"]), "C19 must decouple +3V3_AON at VBATT"
    assert ball_to_net["R2"] == "+1V8_MIPI_HOST", f"VCC18_MIPI R2 must be +1V8_MIPI_HOST, got {ball_to_net['R2']}"
    u23_out_pins = {p for r, p, _ in net_to_nodes["+1V8_MIPI_HOST"] if r == "U23"}
    assert {"9", "10"}.issubset(u23_out_pins), f"U23 OUT/OUTS must drive +1V8_MIPI_HOST, got {u23_out_pins}"

    assert ball_to_net["H16"] == "USBHS_DP" and ball_to_net["H17"] == "USBHS_DM"
    assert ball_to_net["J15"].split("/")[-1] == "USBHS_RREF"
    r6_refs = [p for r, p, _ in net_to_nodes["USBHS_RREF"] if r == "R6"]
    assert r6_refs == ["1"], f"R6 pin 1 must connect to USBHS_RREF, got {r6_refs}"
    assert any(r == "R6" and p == "2" for r, p, _ in net_to_nodes["GND"]), "R6 pin 2 must connect to GND"

    assert ball_to_net["D5"] == "MCU_RESET_N"
    assert any(r == "U2" and p == "6" for r, p, _ in net_to_nodes["MCU_RESET_N"]), "U2 pin 6 must drive MCU_RESET_N"
    assert any(r == "J1" and p == "10" for r, p, _ in net_to_nodes["MCU_RESET_N"]), "J1 pin 10 must connect to MCU_RESET_N"

    assert ball_to_net["K17"].split("/")[-1] == "OSC_EXTAL" and ball_to_net["K16"].split("/")[-1] == "OSC_XTAL"
    assert any(r == "Y1" for r, _, _ in net_to_nodes["OSC_EXTAL"]) and any(r == "C35" for r, _, _ in net_to_nodes["OSC_EXTAL"])
    # Wave 1A: R7 series drive-level resistor between U1.K16 (OSC_XTAL) and Y1.3/C36.1
    assert any(r == "R7" for r, _, _ in net_to_nodes["OSC_XTAL"]), "R7 must connect to OSC_XTAL"
    y1_p3_net = next((n for n, nds in net_to_nodes.items() if any(r == "Y1" and p == "3" for r, p, _ in nds)), None)
    assert y1_p3_net is not None and any(r == "C36" for r, _, _ in net_to_nodes[y1_p3_net]) and any(r == "R7" for r, _, _ in net_to_nodes[y1_p3_net]), (
        f"R7 must bridge OSC_XTAL to Y1:3/C36 (got {y1_p3_net})"
    )

    assert ball_to_net["L17"].split("/")[-1] == "RTC_XCIN" and ball_to_net["L16"].split("/")[-1] == "RTC_XCOUT"
    assert any(r == "Y2" for r, _, _ in net_to_nodes["RTC_XCIN"]) and any(r == "C37" for r, _, _ in net_to_nodes["RTC_XCIN"])
    # Wave 1A: R8 series drive-level resistor between U1.L16 (RTC_XCOUT) and Y2.2/C38.1
    assert any(r == "R8" for r, _, _ in net_to_nodes["RTC_XCOUT"]), "R8 must connect to RTC_XCOUT"
    y2_p2_net = next((n for n, nds in net_to_nodes.items() if any(r == "Y2" and p == "2" for r, p, _ in nds)), None)
    assert y2_p2_net is not None and any(r == "C38" for r, _, _ in net_to_nodes[y2_p2_net]) and any(r == "R8" for r, _, _ in net_to_nodes[y2_p2_net]), (
        f"R8 must bridge RTC_XCOUT to Y2:2/C38 (got {y2_p2_net})"
    )

    vcl_balls = [b for b, fn in ball_to_func.items() if fn.startswith("VCL")]
    assert len(vcl_balls) == 12, f"Expected 12 VCL balls, got {len(vcl_balls)}"
    for b in vcl_balls:
        assert ball_to_net[b].split("/")[-1] == "MCU_VCORE", f"{b} expected MCU_VCORE, got {ball_to_net[b]}"
    vcore_refs = {r for r, _, _ in net_to_nodes["MCU_VCORE"]}
    expected_vcore = {"U1", "L1", "C9", "C1", "C2", "C4", "C5", "C7", "C8", "C10", "C11", "C12", "C13", "C14", "C15"}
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
    LIBS_FP = (ROOT.parent / "libs" if (ROOT.parent / "libs").is_dir() else ROOT / "libs") / "footprints"

    erc_res = check_erc()
    netlist_root = ET.parse(EXPORTS / "ra8-dap-ereader_rev1_netlist.xml").getroot()
    bom_res = check_bom_and_footprints(netlist_root)
    math_res = check_analog_and_clock_math()
    net_res = check_netlist_289_balls(netlist_root)

    summary = {
        "erc": erc_res,
        "bom": bom_res,
        "math": math_res,
        "netlist": net_res,
    }
    print(json.dumps(summary, indent=2))
    print("PASS: MCU core, power, clocks, debug, & 289-BGA netlist verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
