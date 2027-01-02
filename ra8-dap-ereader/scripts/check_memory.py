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
import re
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from libs.hwcheck import (  # noqa: E402
    DEFAULT_FORBIDDEN_ERC_TYPES,
    check_refdes_range,
    find_kicad_cli,
    find_kicad_sys_fp_dir,
    find_repo_libs_dir,
    load_json_spec,
    parse_erc_json,
    parse_netlist_xml,
    parse_sch_global_labels,
    parse_sch_symbols,
    resolve_footprint,
)


def parse_sheet_instances(sch_path: Path) -> tuple[list[dict[str, str]], set[str], set[str]]:
    txt = sch_path.read_text(encoding="utf-8")
    raw_syms = parse_sch_symbols(txt)
    comps: list[dict[str, str]] = [
        {
            "sheet": sch_path.name,
            "lib_id": s["lib_id"],
            "unit": s["unit_str"],
            "in_bom": s["in_bom"],
            "ref": s["ref"],
            "val": s["val"],
            "fp": s["fp"],
            "mfg": s["mfr"],
            "mpn": s["mpn"],
        }
        for s in raw_syms
    ]
    glabels = parse_sch_global_labels(txt)
    pwr_vals = {c["val"] for c in comps if c["lib_id"].startswith("power:") and c["val"] != "PWR_FLAG"}
    return comps, glabels, pwr_vals


def _load_memory_spec(root: Path) -> tuple[Path, dict]:
    specs_dir = root / "specs"
    if not specs_dir.is_dir():
        specs_dir = Path(__file__).resolve().parent.parent / "specs"
    return specs_dir, load_json_spec(specs_dir / "board_verification_spec.json")["memory"]


def check_refdes_and_bom(root: Path, libs_fp_dir: Path, specs_dir: Path, spec: dict) -> dict[str, object]:
    ereader = root if (root / "sdram.kicad_sch").is_file() else root / "ereader"
    sheets = [ereader / name for name in spec["sheets"]]
    sys_fp_dir = find_kicad_sys_fp_dir()
    refdes_ranges = spec["refdes_ranges"]

    all_comps: list[dict[str, str]] = []
    sheet_glabels: dict[str, set[str]] = {}
    sheet_pwrs: dict[str, set[str]] = {}

    for sp in sheets:
        assert sp.is_file(), f"Missing schematic: {sp}"
        comps, glabels, pwrs = parse_sheet_instances(sp)
        all_comps.extend(comps)
        sheet_glabels[sp.name] = glabels
        sheet_pwrs[sp.name] = pwrs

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

        ok_ref, ref_msg = check_refdes_range(
            ref, refdes_ranges, pattern=r"^(#PWR|#FLG|FB|TP|[A-Z]+)(\d+)$", subsystem="Memory"
        )
        assert ok_ref, f"{ref_msg} in {c['sheet']}"

        if ref in by_ref:
            prev = by_ref[ref]
            assert prev["sheet"] == c["sheet"], f"RefDes {ref} split across {prev['sheet']} and {c['sheet']}"
            assert prev["fp"] == c["fp"] and prev["mpn"] == c["mpn"], f"Inconsistent fields on multi-unit {ref}"
        else:
            by_ref[ref] = c

        if not c["lib_id"].startswith("power:"):
            assert c["fp"].strip(), f"Blank Footprint for {ref} ({c['sheet']})"
            assert c["mfg"].strip(), f"Blank Manufacturer_Name for {ref} ({c['sheet']})"
            assert c["mpn"].strip(), f"Blank Manufacturer_Part_Number for {ref} ({c['sheet']})"
            assert c["val"] != "0R" and c["mpn"] != "RC0603JR-070RL", (
                f"Forbidden 0R hack found: {ref} on {c['sheet']}"
            )
            ok, _, info = resolve_footprint(c["fp"], libs_fp_dir, sys_fp_dir)
            assert ok, f"{ref}: {info}"
            checked_fps.add(c["fp"])
            if c["in_bom"] == "yes":
                bom_refs.add(ref)

    for ref, (exp_mpn, exp_fp) in spec["expected_key_parts"].items():
        assert ref in by_ref, f"Missing mandatory Memory part {ref}"
        assert by_ref[ref]["mpn"] == exp_mpn, f"{ref} MPN mismatch: {by_ref[ref]['mpn']} != {exp_mpn}"
        assert by_ref[ref]["fp"] == exp_fp, f"{ref} FP mismatch: {by_ref[ref]['fp']} != {exp_fp}"

    assert "R129" not in by_ref, "R129 (SDRAM_CLK pull-up) must be removed"

    # R120 (SDRAM_CKE) must bridge SDRAM_CKE and GND only
    sdram_txt = (ereader / "sdram.kicad_sch").read_text(encoding="utf-8")
    r120 = next((s for s in parse_sch_symbols(sdram_txt) if s["ref"] == "R120"), None)
    assert r120 is not None, "Missing R120 instance in sdram.kicad_sch"
    rx, ry = round(r120["x"], 2), round(r120["y"], 2)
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

    pwr_at_pt = {
        (round(s["x"], 2), round(s["y"], 2)): s["val"]
        for s in parse_sch_symbols(sdram_txt)
        if s["lib_id"].startswith("power:")
    }
    glabel_at_pt = {
        (round(float(gm.group(2)), 2), round(float(gm.group(3)), 2)): gm.group(1)
        for gm in re.finditer(
            r'\(global_label "([^"]+)"\s+\(shape [^)]+\)\s+\(at ([0-9.-]+) ([0-9.-]+) [0-9.-]+\)',
            sdram_body,
        )
    }

    pts = reachable_pts(r120_pin1_xy) | reachable_pts(r120_pin2_xy)
    r120_nets = {pwr_at_pt[p] for p in pts if p in pwr_at_pt} | {
        glabel_at_pt[p] for p in pts if p in glabel_at_pt
    }
    assert r120_nets == {"SDRAM_CKE", "GND"}, f"R120 must bridge SDRAM_CKE and GND only, got {r120_nets}"

    mcu_if_sch = ereader / "mcu_interfaces.kicad_sch"
    if mcu_if_sch.is_file():
        if_comps, _, _ = parse_sheet_instances(mcu_if_sch)
        r43 = next((c for c in if_comps if c["ref"] == "R43"), None)
        assert r43 is not None, "R43 missing from mcu_interfaces.kicad_sch"
        assert r43["val"] == "22R" and r43["mpn"] == "RC0603FR-0722RL"

    mcu_core_sch = ereader / "mcu_core_power.kicad_sch"
    if mcu_core_sch.is_file():
        core_comps, _, _ = parse_sheet_instances(mcu_core_sch)
        c3 = next((c for c in core_comps if c["ref"] == "C3"), None)
        assert c3 is not None, "C3 missing from mcu_core_power.kicad_sch"
        assert c3["mpn"] == "CL32B226MOJNNNE" and c3["fp"] == "Capacitor_SMD:C_1210_3225Metric"

    microsd_txt = (ereader / "microsd.kicad_sch").read_text(encoding="utf-8")
    m_emb = re.search(
        r'\(symbol "Memory:SN74LVC1G97DBVR".*?\(symbol "SN74LVC1G97DBVR_1_1"(.*?)\)\s*\(embedded_fonts',
        microsd_txt,
        re.S,
    )
    assert m_emb and re.search(r'\(pin input line\s+\(at [^)]+\)\s+\(length [^)]+\)\s+\(name "IN2"', m_emb.group(1)), (
        "SN74LVC1G97DBVR pin 6 (IN2) must have pintype 'input' in microsd.kicad_sch lib_symbols"
    )
    sym_lib = find_repo_libs_dir(root) / "symbols" / "Memory.kicad_sym"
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

    if (specs_dir / "ra8p1_pinmux.json").is_file():
        pm = load_json_spec(specs_dir / "ra8p1_pinmux.json")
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

    for sname, expected_rails in spec["sheet_power_rails"].items():
        assert sheet_pwrs[sname] == set(expected_rails), (
            f"{sname} power rails {sheet_pwrs[sname]} != {set(expected_rails)}"
        )

    return {
        "unique_bom_refs": len(bom_refs),
        "unique_footprints": len(checked_fps),
        "sdram_signals": len(sheet_glabels["sdram.kicad_sch"]),
        "nor_signals": len(sheet_glabels["nor_flash.kicad_sch"]),
        "microsd_signals": len(sheet_glabels["microsd.kicad_sch"]),
        "sys_fp_dir": str(sys_fp_dir) if sys_fp_dir else None,
    }


def check_design_math() -> dict[str, object]:
    r_pu_min = 10_000 * 0.99 * 0.99
    r_pu_max = 10_000 * 1.01 * 1.01
    assert r_pu_min == 9801.0 and r_pu_max == 10201.0
    v_high_min = 3.0 - 7e-6 * r_pu_max
    assert v_high_min > 2.0, f"SDRAM VIH margin failed: {v_high_min}"
    assert 6 * (3.6 / r_pu_min + 6e-6) * 1e3 < 4.0
    sdram_cnom_uf = float(12 * Fraction(1, 10) + 10)
    assert sdram_cnom_uf == 11.2

    r_ser_min = 30.0 * 0.999 * 0.9975
    r_ser_max = 30.0 * 1.001 * 1.0025
    assert 29.7 <= r_ser_min <= r_ser_max <= 30.3, "30R outside JESD251 +/-1%"
    assert 3.242044 - 4e-6 * 10201.0 >= 3.20
    assert 3.242044 - 4e-6 * (47_000 * 1.01 * 1.01) >= 3.05
    assert (3.6 / (47_000 * 0.99 * 0.99) + 2e-6) * 1e6 < 100.0
    nor_cnom_uf = float(3 * Fraction(1, 10) + 10)
    assert nor_cnom_uf == 10.3

    v_sd_min = 3.151820 - 0.270 * (0.116 + 0.100)
    assert v_sd_min > 2.902647
    r_bleed_max = 330.0 * 1.01 * 1.02
    v_inf = 20e-6 * r_bleed_max
    t_discharge_ms = 10.0 + (r_bleed_max * (32.1e-6) * math.log((3.6 - v_inf) / (0.3 - v_inf))) * 1e3
    assert t_discharge_ms < 50.0, f"microSD discharge exceeded 50 ms: {t_discharge_ms}"
    assert 3.0 - 2.1e-6 * (10201.0 + 1020.1) >= 2.95

    return {
        "sdram_vhigh_min_v": round(v_high_min, 4),
        "sdram_cnom_uf": sdram_cnom_uf,
        "nor_rser_range_ohm": [round(r_ser_min, 6), round(r_ser_max, 6)],
        "nor_cnom_uf": nor_cnom_uf,
        "microsd_v_sd_min_v": round(v_sd_min, 4),
        "microsd_t_discharge_ms": round(t_discharge_ms, 2),
    }


def check_erc_standalone(root: Path, kicad_cli: Path, sheets: list[str]) -> dict[str, object]:
    ereader = root if (root / "sdram.kicad_sch").is_file() else root / "ereader"
    out: dict[str, object] = {}
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for fname in sheets:
            stem = Path(fname).stem
            erc_json = tmp / f"{stem}_erc.json"
            subprocess.run(
                [str(kicad_cli), "sch", "erc", "--format", "json", "--severity-all", "-o", str(erc_json), str(ereader / fname)],
                check=True,
                capture_output=True,
                text=True,
            )
            summary = parse_erc_json(erc_json, forbidden_types=DEFAULT_FORBIDDEN_ERC_TYPES)
            assert summary.error_count == 0, f"{fname} ERC had {summary.error_count} error(s): {summary.errors[:5]}"
            assert not summary.forbidden, f"{fname} forbidden ERC violations: {summary.forbidden[:5]}"
            out[stem] = {"errors": summary.error_count}
    return out


def check_integrated_netlist_if_present(root: Path) -> dict[str, object] | None:
    net_xml = root / "exports" / "ra8-dap-ereader_rev1_netlist.xml"
    erc_json = root / "exports" / "ra8-dap-ereader_rev1_erc.json"
    if not (net_xml.is_file() and erc_json.is_file()):
        return None
    netlist = parse_netlist_xml(net_xml)
    refs = set(netlist.components.keys())
    if not {"U100", "U101", "J100"}.issubset(refs):
        return None

    erc = parse_erc_json(erc_json)
    assert erc.error_count == 0, f"Whole-board ERC has {erc.error_count} errors"

    net_to_refs = netlist.net_to_refs(leaf=True)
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
    return {"whole_board_erc_errors": erc.error_count, "integrated_connectivity": "verified"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent, help="Device root directory containing schematics and exports/")
    args = parser.parse_args(argv)
    root = args.root.resolve()

    libs_fp_dir = find_repo_libs_dir(root) / "footprints"
    if not (libs_fp_dir / "Memory.pretty").is_dir():
        alt_fp = Path(__file__).resolve().parent.parent / "libs" / "footprints"
        if (alt_fp / "Memory.pretty").is_dir():
            libs_fp_dir = alt_fp

    specs_dir, mem_spec = _load_memory_spec(root)
    bom_res = check_refdes_and_bom(root, libs_fp_dir, specs_dir, mem_spec)
    math_res = check_design_math()

    root_sch = (
        (root / "ra8-dap-ereader_rev1.kicad_sch")
        if (root / "ra8-dap-ereader_rev1.kicad_sch").is_file()
        else (root / "ereader" / "ereader_rev1.kicad_sch")
    )
    is_integrated = root_sch.is_file() and "sdram.kicad_sch" in root_sch.read_text(encoding="utf-8")
    if is_integrated:
        erc_res: dict[str, object] = {"skipped": "covered by whole-board ra8-dap-ereader_rev1_erc.json"}
    else:
        kicad_cli = find_kicad_cli()
        erc_res = check_erc_standalone(root, kicad_cli, mem_spec["sheets"]) if kicad_cli else {"skipped": "kicad-cli not found"}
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
