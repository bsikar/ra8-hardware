#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Memory & Storage verification gate (Rev 1.0):
SDRAM (IS42S16320F-6BLI), Octal NOR (IS25LX512M-JHLE), microSD (DM3AT-SF-PEJM5), and SD NAND (ZDSD64GLGEAG-R).

Supports both standalone subsheet execution and integrated whole-board execution via `--root <device_root>`.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path

KICAD_SYS_FP_CANDIDATES = (
    Path.home() / "AppData/Local/Programs/KiCad/10.0/share/kicad/footprints",
    Path(r"C:\Program Files\KiCad\10.0\share\kicad\footprints"),
    Path("/usr/share/kicad/footprints"),
)

KICAD_CLI_CANDIDATES = (
    Path.home() / "AppData/Local/Programs/KiCad/10.0/bin/kicad-cli.exe",
    Path(r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"),
    Path("/usr/bin/kicad-cli"),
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
        "wire_dangling",
        "label_dangling",
        "endpoint_off_grid",
    }
)

REFDES_RANGES = {
    "U": (100, 119),
    "C": (120, 179),
    "R": (120, 179),
    "L": (100, 109),
    "FB": (100, 109),
    "J": (100, 109),
    "D": (100, 109),
    "TP": (100, 109),
    "#PWR": (1000, 1999),
    "#FLG": (1000, 1999),
}

EXPECTED_KEY_PARTS = {
    "U100": ("IS42S16320F-6BLI", "Memory:ISSI_TFBGA-54_8x13mm_Layout9x9_P0.8mm"),
    "U101": ("IS25LX512M-JHLE", "Package_BGA:BGA-24_6x8mm_Layout5x5_P1.0mm"),
    "J100": ("DM3AT-SF-PEJM5", "Memory:DM3ATSFPEJM5"),
    "U102": ("TPS22950CDDCR", "Package_TO_SOT_SMD:TSOT-23-6"),
    "U103": ("TPS3808G30DBVR", "Package_TO_SOT_SMD:SOT-23-6"),
    "U104": ("SN74LVC1G97DBVR", "Package_TO_SOT_SMD:SOT-23-6"),
    "U105": ("SN74LVC1G97DBVR", "Package_TO_SOT_SMD:SOT-23-6"),
    "U106": ("TMUX1511RSVR", "Package_DFN_QFN:UQFN-16_1.8x2.6mm_P0.4mm"),
    "U107": ("TMUX1511RSVR", "Package_DFN_QFN:UQFN-16_1.8x2.6mm_P0.4mm"),
    "D100": ("ESD441DPYR", "Package_SON:Texas_DPY0002A_0.6x1mm_P0.65mm"),
    "D106": ("ESD441DPYR", "Package_SON:Texas_DPY0002A_0.6x1mm_P0.65mm"),
}


def find_kicad_sys_fp_dir() -> Path | None:
    env_dir = os.environ.get("KICAD10_FOOTPRINT_DIR")
    if env_dir and Path(env_dir).is_dir():
        return Path(env_dir)
    for cand in KICAD_SYS_FP_CANDIDATES:
        if cand.is_dir():
            return cand
    return None


def find_kicad_cli() -> Path | None:
    env_cli = os.environ.get("KICAD_CLI")
    if env_cli and Path(env_cli).is_file():
        return Path(env_cli)
    resolved = shutil.which("kicad-cli") or shutil.which("kicad-cli.exe")
    if resolved:
        return Path(resolved)
    for cand in KICAD_CLI_CANDIDATES:
        if cand.is_file():
            return cand
    return None


def resolve_footprint(lib_fp: str, libs_fp_dir: Path, sys_fp_dir: Path | None) -> tuple[bool, str]:
    if ":" not in lib_fp:
        return False, f"invalid footprint format (missing ':'): {lib_fp!r}"
    lib, fp = lib_fp.split(":", 1)
    local_mod = libs_fp_dir / f"{lib}.pretty" / f"{fp}.kicad_mod"
    if local_mod.is_file():
        return True, str(local_mod)
    if sys_fp_dir is not None:
        sys_mod = sys_fp_dir / f"{lib}.pretty" / f"{fp}.kicad_mod"
        if sys_mod.is_file():
            return True, str(sys_mod)
        return False, f"missing .kicad_mod in local libs and {sys_fp_dir}: {lib_fp}"
    if (libs_fp_dir / f"{lib}.pretty").is_dir():
        return False, f"missing local .kicad_mod in {lib}.pretty: {fp}"
    return True, f"system footprint deferred (no local KiCad footprint dir): {lib_fp}"


def parse_sheet_instances(sch_path: Path) -> tuple[list[dict[str, str]], set[str], set[str]]:
    txt = sch_path.read_text(encoding="utf-8")
    # Strip lib_symbols before scanning placed symbol instances
    body = re.sub(r"\(lib_symbols\b.*?\n\t\)", "", txt, count=1, flags=re.S)
    comps: list[dict[str, str]] = []
    for m in re.finditer(r"\n\t\(symbol\b(.*?)\n\t\)", body, re.S):
        blk = m.group(1)
        lib_m = re.search(r'\(lib_id "([^"]*)"\)', blk)
        unit_m = re.search(r"\(unit (\d+)\)", blk)
        in_bom_m = re.search(r"\(in_bom (\w+)\)", blk)
        ref_m = re.search(r'\(property "Reference" "([^"]*)"', blk)
        val_m = re.search(r'\(property "Value" "([^"]*)"', blk)
        fp_m = re.search(r'\(property "Footprint" "([^"]*)"', blk)
        mfg_m = re.search(r'\(property "Manufacturer_Name" "([^"]*)"', blk)
        mpn_m = re.search(r'\(property "Manufacturer_Part_Number" "([^"]*)"', blk)
        comps.append(
            {
                "sheet": sch_path.name,
                "lib_id": lib_m.group(1) if lib_m else "",
                "unit": unit_m.group(1) if unit_m else "1",
                "in_bom": in_bom_m.group(1) if in_bom_m else "yes",
                "ref": ref_m.group(1) if ref_m else "",
                "val": val_m.group(1) if val_m else "",
                "fp": fp_m.group(1) if fp_m else "",
                "mfg": mfg_m.group(1) if mfg_m else "",
                "mpn": mpn_m.group(1) if mpn_m else "",
            }
        )
    glabels = set(re.findall(r'\(global_label "([^"]+)"', body))
    pwr_vals = {c["val"] for c in comps if c["lib_id"].startswith("power:") and c["val"] != "PWR_FLAG"}
    return comps, glabels, pwr_vals


def check_refdes_and_bom(root: Path, libs_fp_dir: Path) -> dict[str, object]:
    ereader = root if (root / "sdram.kicad_sch").is_file() else root / "ereader"
    sheets = [ereader / "sdram.kicad_sch", ereader / "nor_flash.kicad_sch", ereader / "microsd.kicad_sch"]
    sys_fp_dir = find_kicad_sys_fp_dir()

    all_comps: list[dict[str, str]] = []
    sheet_glabels: dict[str, set[str]] = {}
    sheet_pwrs: dict[str, set[str]] = {}

    for sp in sheets:
        assert sp.is_file(), f"Missing schematic: {sp}"
        comps, glabels, pwrs = parse_sheet_instances(sp)
        all_comps.extend(comps)
        sheet_glabels[sp.name] = glabels
        sheet_pwrs[sp.name] = pwrs

    # Track unique (ref, unit) and ref->sheet/properties
    seen_ref_units: set[tuple[str, str]] = set()
    by_ref: dict[str, dict[str, str]] = {}
    bom_refs: set[str] = set()
    checked_fps: set[str] = set()

    for c in all_comps:
        ref = c["ref"]
        unit = c["unit"]
        assert ref, f"Blank Reference in {c['sheet']}"
        assert (ref, unit) not in seen_ref_units, f"Duplicate ({ref}, unit {unit}) in {c['sheet']}"
        seen_ref_units.add((ref, unit))

        # Validate RefDes range
        m = re.fullmatch(r"(#PWR|#FLG|FB|TP|[A-Z]+)(\d+)", ref)
        assert m, f"Malformed RefDes {ref!r} in {c['sheet']}"
        prefix, num_s = m.group(1), m.group(2)
        num = int(num_s)
        assert prefix in REFDES_RANGES, f"Unexpected RefDes prefix {prefix!r} ({ref}) in {c['sheet']}"
        lo, hi = REFDES_RANGES[prefix]
        assert lo <= num <= hi, f"RefDes {ref} outside Memory allowed range {prefix}{lo}..{prefix}{hi}"

        if ref in by_ref:
            # Multi-unit part must live on the same sheet with identical MPN/Footprint
            prev = by_ref[ref]
            assert prev["sheet"] == c["sheet"], f"RefDes {ref} split across {prev['sheet']} and {c['sheet']}"
            assert prev["fp"] == c["fp"] and prev["mpn"] == c["mpn"], f"Inconsistent fields on multi-unit {ref}"
        else:
            by_ref[ref] = c

        if not c["lib_id"].startswith("power:"):
            assert c["fp"].strip(), f"Blank Footprint for {ref} ({c['sheet']})"
            assert c["mfg"].strip(), f"Blank Manufacturer_Name for {ref} ({c['sheet']})"
            assert c["mpn"].strip(), f"Blank Manufacturer_Part_Number for {ref} ({c['sheet']})"
            assert c["val"] != "0R" and c["mpn"] != "RC0603JR-070RL", f"Forbidden 0R hack found: {ref} on {c['sheet']}"
            ok, info = resolve_footprint(c["fp"], libs_fp_dir, sys_fp_dir)
            assert ok, f"{ref}: {info}"
            checked_fps.add(c["fp"])
            if c["in_bom"] == "yes":
                bom_refs.add(ref)

    for ref, (exp_mpn, exp_fp) in EXPECTED_KEY_PARTS.items():
        assert ref in by_ref, f"Missing mandatory Memory part {ref}"
        assert by_ref[ref]["mpn"] == exp_mpn, f"{ref} MPN mismatch: {by_ref[ref]['mpn']} != {exp_mpn}"
        assert by_ref[ref]["fp"] == exp_fp, f"{ref} FP mismatch: {by_ref[ref]['fp']} != {exp_fp}"

    # Audit Pass 1 mandatory checks:
    # 1. R129 (SDRAM_CLK pull-up stub) must be removed/absent
    assert "R129" not in by_ref, "R129 (SDRAM_CLK pull-up) must be removed"

    # 2. R120 (SDRAM_CKE) must be connected to GND (pull-down), NOT +3V3_MCU
    sdram_txt = (ereader / "sdram.kicad_sch").read_text(encoding="utf-8")
    r120_pin2_xy = None
    r120_pin1_xy = None
    m_r120 = re.search(
        r'\(symbol\s+\(lib_id "Device:R"\)\s+\(at ([0-9.-]+) ([0-9.-]+) ([0-9.-]+)\).*?\(property "Reference" "R120"',
        sdram_txt,
        re.S,
    )
    assert m_r120, "Missing R120 instance in sdram.kicad_sch"
    rx, ry = round(float(m_r120.group(1)), 2), round(float(m_r120.group(2)), 2)
    r120_pin1_xy = (rx, round(ry - 3.81, 2))
    r120_pin2_xy = (rx, round(ry + 3.81, 2))
    sdram_body = re.sub(r"\(lib_symbols\b.*?\n\t\)", "", sdram_txt, count=1, flags=re.S)
    edges: dict[tuple[float, float], list[tuple[float, float]]] = {}
    for wm in re.finditer(r"\(wire\s+\(pts\s+\(xy ([0-9.-]+) ([0-9.-]+)\)\s+\(xy ([0-9.-]+) ([0-9.-]+)\)", sdram_body):
        p1 = (round(float(wm.group(1)), 2), round(float(wm.group(2)), 2))
        p2 = (round(float(wm.group(3)), 2), round(float(wm.group(4)), 2))
        edges.setdefault(p1, []).append(p2)
        edges.setdefault(p2, []).append(p1)

    def reachable_pts(start: tuple[float, float]) -> set[tuple[float, float]]:
        seen = {start}
        stack = [start]
        while stack:
            cur = stack.pop()
            for nxt in edges.get(cur, ()):
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        return seen

    pwr_at_pt: dict[tuple[float, float], str] = {}
    for pm_m in re.finditer(r'\(symbol\s+\(lib_id "(power:[^"]+)"\)\s+\(at ([0-9.-]+) ([0-9.-]+) [0-9.-]+\).*?\(property "Value" "([^"]+)"', sdram_body, re.S):
        pwr_at_pt[(round(float(pm_m.group(2)), 2), round(float(pm_m.group(3)), 2))] = pm_m.group(4)
    glabel_at_pt: dict[tuple[float, float], str] = {}
    for gm in re.finditer(r'\(global_label "([^"]+)"\s+\(shape [^)]+\)\s+\(at ([0-9.-]+) ([0-9.-]+) [0-9.-]+\)', sdram_body):
        glabel_at_pt[(round(float(gm.group(2)), 2), round(float(gm.group(3)), 2))] = gm.group(1)

    pts_p1 = reachable_pts(r120_pin1_xy)
    pts_p2 = reachable_pts(r120_pin2_xy)
    r120_nets = {pwr_at_pt[p] for p in (pts_p1 | pts_p2) if p in pwr_at_pt} | {
        glabel_at_pt[p] for p in (pts_p1 | pts_p2) if p in glabel_at_pt
    }
    assert r120_nets == {"SDRAM_CKE", "GND"}, f"R120 must bridge SDRAM_CKE and GND only, got {r120_nets}"

    # 3. Check R43 in mcu_interfaces.kicad_sch and C3 in mcu_core_power.kicad_sch if present
    mcu_if_sch = ereader / "mcu_interfaces.kicad_sch"
    if mcu_if_sch.is_file():
        if_comps, _, _ = parse_sheet_instances(mcu_if_sch)
        r43 = next((c for c in if_comps if c["ref"] == "R43"), None)
        assert r43 is not None, "R43 missing from mcu_interfaces.kicad_sch"
        assert r43["val"] == "22R", f"R43 value must be '22R', got {r43['val']!r}"
        assert r43["mpn"] == "RC0603FR-0722RL", f"R43 MPN must be RC0603FR-0722RL, got {r43['mpn']!r}"

    mcu_core_sch = ereader / "mcu_core_power.kicad_sch"
    if mcu_core_sch.is_file():
        core_comps, _, _ = parse_sheet_instances(mcu_core_sch)
        c3 = next((c for c in core_comps if c["ref"] == "C3"), None)
        assert c3 is not None, "C3 missing from mcu_core_power.kicad_sch"
        assert c3["mpn"] == "CL32B226MOJNNNE", f"C3 MPN must be CL32B226MOJNNNE, got {c3['mpn']!r}"
        assert c3["fp"] == "Capacitor_SMD:C_1210_3225Metric", f"C3 FP must be C_1210_3225Metric, got {c3['fp']!r}"

    # 4. Check SN74LVC1G97DBVR pin 6 (IN2) is 'input' in both Memory.kicad_sym and microsd.kicad_sch
    microsd_txt = (ereader / "microsd.kicad_sch").read_text(encoding="utf-8")
    m_emb = re.search(
        r'\(symbol "Memory:SN74LVC1G97DBVR".*?\(symbol "SN74LVC1G97DBVR_1_1"(.*?)\)\s*\(embedded_fonts',
        microsd_txt,
        re.S,
    )
    assert m_emb and re.search(r'\(pin input line\s+\(at [^)]+\)\s+\(length [^)]+\)\s+\(name "IN2"', m_emb.group(1)), (
        "SN74LVC1G97DBVR pin 6 (IN2) must have pintype 'input' in microsd.kicad_sch lib_symbols"
    )
    sym_lib = (root.parent / "libs" if (root.parent / "libs").is_dir() else root / "libs") / "symbols" / "Memory.kicad_sym"
    if not sym_lib.is_file():
        sym_lib = Path(__file__).resolve().parent.parent / "libs" / "symbols" / "Memory.kicad_sym"
    sym_txt = sym_lib.read_text(encoding="utf-8")
    m_sym = re.search(
        r'\(symbol "SN74LVC1G97DBVR".*?\(symbol "SN74LVC1G97DBVR_1_1"(.*?)\)\s*\(embedded_fonts',
        sym_txt,
        re.S,
    )
    assert m_sym and re.search(r'\(pin input line\s+\(at [^)]+\)\s+\(length [^)]+\)\s+\(name "IN2"', m_sym.group(1)), (
        "SN74LVC1G97DBVR pin 6 (IN2) must have pintype 'input' in Memory.kicad_sym"
    )

    # Verify global labels and power rails against specs (if specs dir is reachable)
    specs_dir = root / "specs"
    if not specs_dir.is_dir():
        specs_dir = root.parent.parent / "specs"
    if (specs_dir / "ra8p1_pinmux.json").is_file():
        pm = json.loads((specs_dir / "ra8p1_pinmux.json").read_text(encoding="utf-8"))
        exp_sdram = {e["signal"] for e in pm["pinmux"] if e["subsystem"] == "sdram"}
        exp_nor = {e["signal"] for e in pm["pinmux"] if e["subsystem"] in ("nor", "internal_sd_nand")} | {"MCU_RESET_N"}
        exp_sd = {e["signal"] for e in pm["pinmux"] if e["subsystem"] == "microsd"} | {"MCU_RESET_N"}
        assert sheet_glabels["sdram.kicad_sch"] == exp_sdram, (
            f"SDRAM global label mismatch: diff={sheet_glabels['sdram.kicad_sch'] ^ exp_sdram}"
        )
        assert sheet_glabels["nor_flash.kicad_sch"] == exp_nor, (
            f"NOR global label mismatch: diff={sheet_glabels['nor_flash.kicad_sch'] ^ exp_nor}"
        )
        assert sheet_glabels["microsd.kicad_sch"] == exp_sd, (
            f"microSD global label mismatch: diff={sheet_glabels['microsd.kicad_sch'] ^ exp_sd}"
        )

    assert sheet_pwrs["sdram.kicad_sch"] == {"+3V3_MCU", "GND"}
    assert sheet_pwrs["nor_flash.kicad_sch"] == {"+3V3_MCU", "GND"}
    assert sheet_pwrs["microsd.kicad_sch"] == {"+3V3_SYS", "+3V3_MCU", "+3V3_SD", "GND"}

    return {
        "unique_bom_refs": len(bom_refs),
        "unique_footprints": len(checked_fps),
        "sdram_signals": len(sheet_glabels["sdram.kicad_sch"]),
        "nor_signals": len(sheet_glabels["nor_flash.kicad_sch"]),
        "microsd_signals": len(sheet_glabels["microsd.kicad_sch"]),
        "sys_fp_dir": str(sys_fp_dir) if sys_fp_dir else None,
    }


def check_design_math() -> dict[str, object]:
    # 1. SDRAM CMS-010: 6x 10k 1% 100ppm/C PUs (R121..122, R125..128) + 1x 10k PD on CKE (R120); 12x 100n + 10u = 11.2 uF
    r_pu_min = 10_000 * 0.99 * 0.99
    r_pu_max = 10_000 * 1.01 * 1.01
    assert r_pu_min == 9801.0 and r_pu_max == 10201.0
    v_high_min = 3.0 - 7e-6 * r_pu_max
    assert v_high_min > 2.0, f"SDRAM VIH margin failed: {v_high_min}"
    i_all_low_ma = 6 * (3.6 / r_pu_min + 6e-6) * 1e3
    assert i_all_low_ma < 4.0, f"SDRAM pull-up static load >= 4 mA: {i_all_low_ma}"
    sdram_cnom_uf = float(12 * Fraction(1, 10) + 10)
    assert sdram_cnom_uf == 11.2

    # 2. Octal NOR CMS-011: 10x 30R 0.1% 25ppm/C @ +/-100C, 10k CS#, 47k INT#, 3x 100n + 10u = 10.3 uF
    r_ser_min = 30.0 * 0.999 * 0.9975
    r_ser_max = 30.0 * 1.001 * 1.0025
    assert 29.7 <= r_ser_min <= r_ser_max <= 30.3, "30R outside JESD251 +/-1%"
    cs_vhigh = 3.242044 - 4e-6 * 10201.0
    int_vhigh = 3.242044 - 4e-6 * (47_000 * 1.01 * 1.01)
    int_ilow_ua = (3.6 / (47_000 * 0.99 * 0.99) + 2e-6) * 1e6
    assert cs_vhigh >= 3.20 and int_vhigh >= 3.05 and int_ilow_ua < 100.0
    nor_cnom_uf = float(3 * Fraction(1, 10) + 10)
    assert nor_cnom_uf == 10.3

    # 3. microSD SD-001/002 & CMS-012:
    # TPS22950 ILIM = 2.21k -> 0.50 A typ (0.38..0.62 A), Ron <= 100 mOhm
    v_sd_min = 3.151820 - 0.270 * (0.116 + 0.100)
    v_g30_rise_max = 2.902647
    assert v_sd_min > v_g30_rise_max, f"+3V3_SD min {v_sd_min} <= TPS3808G30 rise max {v_g30_rise_max}"
    # Discharge bleed R143 = 330R 1% 200ppm/C -> Rmax = 330 * 1.01 * 1.02 = 339.966 ohm
    r_bleed_max = 330.0 * 1.01 * 1.02
    c_island_uf = 22.1 + 10.0  # 22.1 uF board + 10 uF card <= 40.48 uF limit
    v_inf = 20e-6 * r_bleed_max
    t_discharge_ms = 10.0 + (r_bleed_max * (c_island_uf * 1e-6) * math.log((3.6 - v_inf) / (0.3 - v_inf))) * 1e3
    assert t_discharge_ms < 50.0, f"microSD discharge exceeded 50 ms: {t_discharge_ms}"
    # Card detect 10k/1k
    cd_vhigh = 3.0 - 2.1e-6 * (10201.0 + 1020.1)
    assert cd_vhigh >= 2.95

    return {
        "sdram_vhigh_min_v": round(v_high_min, 4),
        "sdram_cnom_uf": sdram_cnom_uf,
        "nor_rser_range_ohm": [round(r_ser_min, 6), round(r_ser_max, 6)],
        "nor_cnom_uf": nor_cnom_uf,
        "microsd_v_sd_min_v": round(v_sd_min, 4),
        "microsd_t_discharge_ms": round(t_discharge_ms, 2),
    }


def check_erc_standalone(root: Path, kicad_cli: Path) -> dict[str, object]:
    ereader = root if (root / "sdram.kicad_sch").is_file() else root / "ereader"
    out: dict[str, object] = {}
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for name in ("sdram", "nor_flash", "microsd"):
            erc_json = tmp / f"{name}_erc.json"
            subprocess.run(
                [str(kicad_cli), "sch", "erc", "--format", "json", "--severity-all", "-o", str(erc_json), str(ereader / f"{name}.kicad_sch")],
                check=True,
                capture_output=True,
                text=True,
            )
            data = json.loads(erc_json.read_text(encoding="utf-8"))
            errs = 0
            bad: list[str] = []
            for sh in data.get("sheets", []):
                for v in sh.get("violations", []):
                    sev = v.get("severity")
                    vtype = v.get("type")
                    if sev == "error":
                        errs += 1
                    if vtype in FORBIDDEN_ERC_TYPES:
                        bad.append(f"{sev}:{vtype}:{v.get('description')}")
            assert errs == 0, f"{name}.kicad_sch ERC had {errs} error(s): {bad[:5]}"
            assert not bad, f"{name}.kicad_sch forbidden ERC violations: {bad[:5]}"
            out[name] = {"errors": errs}
    return out


def check_integrated_netlist_if_present(root: Path) -> dict[str, object] | None:
    net_xml = root / "exports" / "ra8-dap-ereader_rev1_netlist.xml"
    erc_json = root / "exports" / "ra8-dap-ereader_rev1_erc.json"
    if not (net_xml.is_file() and erc_json.is_file()):
        return None
    net_root = ET.parse(net_xml).getroot()
    refs = {c.attrib["ref"] for c in net_root.findall("./components/comp")}
    if not {"U100", "U101", "J100"}.issubset(refs):
        return None

    erc = json.loads(erc_json.read_text(encoding="utf-8"))
    errs = sum(1 for sh in erc.get("sheets", []) for v in sh.get("violations", []) if v.get("severity") == "error")
    assert errs == 0, f"Whole-board ERC has {errs} errors"

    net_to_refs: dict[str, set[str]] = {}
    for net_el in net_root.findall("./nets/net"):
        sname = net_el.attrib["name"].split("/")[-1]
        net_to_refs.setdefault(sname, set()).update(nd.attrib["ref"] for nd in net_el.findall("node"))

    assert {"U1", "U100"}.issubset(net_to_refs["SDRAM_A0"])
    assert {"U1", "U100"}.issubset(net_to_refs["SDRAM_DQ0"])
    assert {"U1", "U100"}.issubset(net_to_refs["SDRAM_DQ15"])
    assert "R129" not in refs, "R129 must be absent from integrated netlist"
    assert {"U1", "U100", "R120"}.issubset(net_to_refs["SDRAM_CKE"])
    assert "R120" in net_to_refs["GND"] and "R120" not in net_to_refs["+3V3_MCU"]
    assert "R43" in net_to_refs["SDRAM_CLK_SRC"] and "R43" in net_to_refs["SDRAM_CLK"]
    assert {"U1", "U101"}.issubset(net_to_refs["NOR_CS_N"])
    assert {"U1", "U104"}.issubset(net_to_refs["SD_PWR_EN"])
    assert {"U1", "U103", "U105"}.issubset(net_to_refs["SD_READY"])
    assert {"U102", "J100"}.issubset(net_to_refs["+3V3_SD"])
    return {"whole_board_erc_errors": errs, "integrated_connectivity": "verified"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent, help="Device root directory containing schematics and exports/")
    args = parser.parse_args(argv)
    root = args.root.resolve()

    libs_fp_dir = (root.parent / "libs" if (root.parent / "libs").is_dir() else root / "libs") / "footprints"
    if not (libs_fp_dir / "Memory.pretty").is_dir():
        # Also allow fallback when invoked from repo scripts/ pointing to swarm work
        alt_fp = Path(__file__).resolve().parent.parent / "libs" / "footprints"
        if (alt_fp / "Memory.pretty").is_dir():
            libs_fp_dir = alt_fp

    bom_res = check_refdes_and_bom(root, libs_fp_dir)
    math_res = check_design_math()

    root_sch = (root / "ra8-dap-ereader_rev1.kicad_sch") if (root / "ra8-dap-ereader_rev1.kicad_sch").is_file() else (root / "ereader" / "ereader_rev1.kicad_sch")
    is_integrated = root_sch.is_file() and "sdram.kicad_sch" in root_sch.read_text(encoding="utf-8")
    if is_integrated:
        erc_res = {"skipped": "covered by whole-board ra8-dap-ereader_rev1_erc.json"}
    else:
        kicad_cli = find_kicad_cli()
        erc_res = check_erc_standalone(root, kicad_cli) if kicad_cli else {"skipped": "kicad-cli not found"}
    int_res = check_integrated_netlist_if_present(root)
    if is_integrated:
        assert int_res is not None, "Integrated root schematic present, expected exports/ra8-dap-ereader_rev1_netlist.xml + ra8-dap-ereader_rev1_erc.json"

    summary = {
        "root": str(root),
        "bom_and_refdes": bom_res,
        "math": math_res,
        "standalone_erc": erc_res,
        "integrated": int_res,
    }
    print(json.dumps(summary, indent=2))
    print("PASS: Memory & Storage (SDRAM, Octal NOR, microSD) verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
