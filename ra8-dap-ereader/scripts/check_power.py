#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Standalone & Integrated Power hardware verification script (RA8HW-72).

Data-driven validator reading subsystem sheets, RefDes ranges, forbidden parts,
mandatory MPNs, divider math parameters, and net contracts from
``specs/board_verification_spec.json`` and ``specs/power_budget.json``.
"""

from __future__ import annotations

import argparse
import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from libs.hwcheck import (  # noqa: E402
    check_refdes_range,
    find_kicad_cli,
    find_kicad_sys_fp_dir,
    find_kicad_sys_sym_dir,
    find_repo_libs_dir,
    load_json_spec,
    parse_embedded_lib_symbols,
    parse_erc_json,
    parse_netlist_xml,
    parse_sch_symbols,
    parse_sym_lib_symbols,
    resolve_footprint,
)

_FORBIDDEN_ERC_WARNINGS = frozenset(
    {"lib_symbol_mismatch", "unconnected_wire_endpoint", "multiple_net_names", "same_local_global_label"}
)


def _norm_sexpr(s: str) -> str:
    return "\n".join(line.strip() for line in s.splitlines() if line.strip())


def verify_divider_math(divider_spec: dict, failures: list[str]) -> None:
    # 1. TPS3700DDCR 154k / 10.0k 0.1% 2S VSYS UVLO
    uv = divider_spec["tps3700_uvlo"]
    r_top, r_bot = float(uv["r_top_ohm"]), float(uv["r_bot_ohm"])
    gain_nom = 1.0 + r_top / r_bot
    v_rise_nom = float(uv["vit_nom_v"]) * gain_nom
    v_fall_nom = (float(uv["vit_nom_v"]) - float(uv["vhys_nom_v"])) * gain_nom

    tol = float(uv["res_tol"])
    r_top_min = r_top * (1.0 - tol)
    r_bot_max = r_bot * (1.0 + tol)
    v_fall_wc = (float(uv["vit_min_v"]) - float(uv["vhys_max_v"])) * (1.0 + r_top_min / r_bot_max) - float(
        uv["i_leak_a"]
    ) * r_top_min
    lo_nom, hi_nom = uv["v_fall_nom_range_v"]
    if not (lo_nom <= v_fall_nom <= hi_nom and v_rise_nom > float(uv["v_rise_nom_min_v"])):
        failures.append(f"TPS3700 nominal UVLO unexpected: rise={v_rise_nom:.4f}V fall={v_fall_nom:.4f}V")
    if v_fall_wc <= float(uv["v_fall_wc_min_v"]):
        failures.append(f"TPS3700 worst-case UVLO trip {v_fall_wc:.4f}V <= {uv['v_fall_wc_min_v']:.2f}V")

    # 2. MAIN_PWR_EN pull-up/pull-down margin
    en = divider_spec["main_pwr_en"]
    r_pu = float(en["r_pu_ohm"])
    r_pd_eq = float(en["r_pd_each_ohm"]) / float(en["pd_count"])
    v_main_en_hi = float(en["v_pullup_v"]) * r_pd_eq / (r_pu + r_pd_eq)
    if v_main_en_hi < float(en["v_hi_min_v"]):
        failures.append(f"MAIN_PWR_EN high level too low: {v_main_en_hi:.3f}V")

    # 3. BQ25798 TS network for 104JT-025 (0..45 C HW inhibit)
    ts = divider_spec["bq25798_ts"]
    rt1, rt2 = float(ts["rt1_ohm"]), float(ts["rt2_ohm"])
    r25, beta = float(ts["r25_ohm"]), float(ts["beta_k"])

    def ts_ratio(temp_c: float) -> float:
        r_ntc = r25 * math.exp(beta * (1.0 / (temp_c + 273.15) - 1.0 / 298.15))
        r_par = (r_ntc * rt2) / (r_ntc + rt2)
        return r_par / (rt1 + r_par)

    r0, r25_val, r45 = ts_ratio(0.0), ts_ratio(25.0), ts_ratio(45.0)
    if not (
        ts["ratio_0c_range"][0] <= r0 <= ts["ratio_0c_range"][1]
        and ts["ratio_45c_range"][0] <= r45 <= ts["ratio_45c_range"][1]
        and ts["ratio_25c_range"][0] <= r25_val <= ts["ratio_25c_range"][1]
    ):
        failures.append(f"BQ25798 104JT-025 TS ratios out of window: 0C={r0:.4f}, 25C={r25_val:.4f}, 45C={r45:.4f}")

    # 4. MAX17261 2S CELLX divider
    cx = divider_spec["max17261_cellx"]
    cellx_ratio = sum(float(x) for x in cx["r_top_series_kohm"]) / float(cx["r_bot_kohm"])
    if abs(cellx_ratio - float(cx["expected_ratio"])) > 1e-6:
        failures.append(f"MAX17261 CELLX divider ratio error: {cellx_ratio:.4f} != {cx['expected_ratio']:.3f}")

    # 5. Buck feedback dividers
    for buck in divider_spec["buck_feedback"]:
        v_calc = float(buck["vfb_v"]) * (1.0 + float(buck["r_top_kohm"]) / float(buck["r_bot_kohm"]))
        if abs(v_calc - float(buck["target_v"])) > float(buck["tol_v"]):
            failures.append(f"Buck FB math error on {buck['name']}: {v_calc:.3f}V != {buck['target_v']}V")


def _export_netlist_map(kicad_cli: Path, sch: Path, tmp_dir: Path) -> dict[str, set[str]]:
    out_xml = tmp_dir / f"{sch.stem}.xml"
    subprocess.run(
        [str(kicad_cli), "sch", "export", "netlist", "--format", "kicadxml", "-o", str(out_xml), str(sch)],
        check=True,
        capture_output=True,
        text=True,
    )
    return parse_netlist_xml(out_xml).net_to_refpins_colon()


def _check_net_contracts(net_maps: dict[str, dict[str, set[str]]], spec: dict, failures: list[str]) -> None:
    def assert_connected(nmap: dict[str, set[str]], sheet: str, net_substr: str, req_nodes: list[str]) -> None:
        matched = [k for k in nmap if k == net_substr or k.endswith(f"/{net_substr}")]
        if not matched:
            failures.append(f"{sheet}: missing net {net_substr!r}")
            return
        nodes = nmap[matched[0]]
        for rn in req_nodes:
            if rn not in nodes:
                failures.append(f"{sheet}: net {net_substr!r} missing node {rn} (has {sorted(nodes)[:12]})")

    def assert_connected_any(
        nmap: dict[str, set[str]], sheet: str, net_substr: str, req_node_groups: list[tuple[str, ...]]
    ) -> None:
        matched = [k for k in nmap if k == net_substr or k.endswith(f"/{net_substr}")]
        if not matched:
            failures.append(f"{sheet}: missing net {net_substr!r}")
            return
        nodes = nmap[matched[0]]
        for grp in req_node_groups:
            if not any(rn in nodes for rn in grp):
                failures.append(f"{sheet}: net {net_substr!r} missing any of {grp} (has {sorted(nodes)[:12]})")

    for sheet_file, contracts in spec["sheet_net_contracts"].items():
        nmap = net_maps.get(sheet_file, {})
        sname = Path(sheet_file).stem
        for net_name, req_nodes in contracts.items():
            assert_connected(nmap, sname, net_name, req_nodes)

    n1 = net_maps.get("usb_c_pd_wetport.kicad_sch", {})
    n2 = net_maps.get("battery_charger_2s.kicad_sch", {})
    n4 = net_maps.get("power_button.kicad_sch", {})
    n5 = net_maps.get("usb_c_port_b_crossbar.kicad_sch", {})

    wet_nodes = n1.get("WET_INHIBIT_H", set())
    for bad_node in ("Q201:4", "Q215:1", "Q215:2", "R203:1", "R204:1", "R208:1"):
        if bad_node in wet_nodes:
            failures.append(f"usb_c_pd_wetport: WET_INHIBIT_H shorted to high-voltage node {bad_node}")
    assert_connected_any(n1, "usb_c_pd_wetport", "I2C_PD_LOCAL_SCL", [("R211:1", "R211:2")])
    assert_connected_any(n1, "usb_c_pd_wetport", "I2C_PD_LOCAL_SDA", [("R210:1", "R210:2")])
    if "Q208:3" in n1.get("BQ_CHG_CE_N", set()):
        failures.append("usb_c_pd_wetport: Q208:3 must be isolated from BQ_CHG_CE_N via D206")
    assert_connected_any(n1, "usb_c_pd_wetport", "WET_PORT_FAULT_N", [("R217:1", "R217:2")])
    if "U203:13" in n1.get("+3V3_USB", set()):
        failures.append("usb_c_pd_wetport: U203:13 (OCS_N1) shorted directly to +3V3_USB")
    if not ({"R228:1", "R228:2"} & n1.get("GND", set())):
        failures.append("usb_c_pd_wetport: R228 (NON_REM0) must be pulled down to GND for NON_REM=10")
    for k in ("I2C_PWR_SCL", "I2C_PWR_SDA"):
        if any(node.startswith("U202:") for node in n1.get(k, set())):
            failures.append(f"usb_c_pd_wetport: CAT24C512 U202 leaked onto {k}")

    if "R251:1" not in n2.get("GND", set()):
        failures.append("battery_charger_2s: R251 must pull BQ_CHG_CE_N to GND (default enable on dead battery)")
    if any(node.startswith(("U213:14", "U213:15")) for k in ("I2C_PWR_SCL", "I2C_PWR_SDA") for node in n2.get(k, set())):
        failures.append("battery_charger_2s: BQ25798 leaked onto I2C_PWR")

    assert_connected_any(n5, "usb_c_port_b_crossbar", "I2C_PDB_LOCAL_SCL", [("R211B:1", "R211B:2")])
    assert_connected_any(n5, "usb_c_port_b_crossbar", "I2C_PDB_LOCAL_SDA", [("R210B:1", "R210B:2")])
    assert_connected_any(n5, "usb_c_port_b_crossbar", "WET_PORT_B_FAULT_N", [("R217B:1", "R217B:2")])
    assert_connected_any(n5, "usb_c_port_b_crossbar", "USB_OTG_FAULT_N", [("R244A:1", "R244A:2")])

    if not any("U230:6" in nds and "U230:3" in nds and "R288:1" in nds for nds in n4.values()):
        failures.append("power_button: U230:3 (~CE) must connect to U230:6 (VOUT) and R288:1")
    if "U230:3" in n4.get("GND", set()):
        failures.append("power_button: U230:3 (~CE) must NOT be grounded")


def run_checks(root: Path, kicad_cli: Path | None) -> int:
    failures: list[str] = []
    ereader_dir = root if (root / "main_3v3_supply.kicad_sch").is_file() else root / "ereader"
    specs_dir = root / "specs"
    if not specs_dir.is_dir():
        specs_dir = Path(__file__).resolve().parent.parent / "specs"

    spec = load_json_spec(specs_dir / "board_verification_spec.json")["power"]
    power_budget = load_json_spec(specs_dir / "power_budget.json")
    sheets: list[str] = spec["sheets"]
    refdes_ranges = spec["refdes_ranges"]

    # Cross-check forbidden parts & rails against power_budget.json single source of truth
    forbidden_parts = list(spec["forbidden_parts"])
    drops_blob = " ".join(str(d) for d in power_budget.get("rev1_drops", []))
    if "TPS63806" in drops_blob and "TPS63806" not in forbidden_parts:
        forbidden_parts.append("TPS63806")
    pb_rails = set(power_budget.get("rails", {}).keys())
    for rail in ("+3V3_AON", "+3V3_MCU", "+3V3_USB", "VSYS"):
        if rail not in pb_rails:
            failures.append(f"power_budget.json missing expected rail {rail!r}")

    libs_dir = find_repo_libs_dir(root)
    libs_fp_dir = libs_dir / "footprints"
    custom_sym_path = libs_dir / "symbols" / "Power.kicad_sym"
    sys_fp_dir = find_kicad_sys_fp_dir()
    sys_sym_dir = find_kicad_sys_sym_dir()

    custom_syms: dict[str, str] = {}
    if not custom_sym_path.is_file():
        failures.append(f"Missing custom symbol library: {custom_sym_path}")
    else:
        custom_syms = parse_sym_lib_symbols(custom_sym_path)
        tps_sym = custom_syms.get("TPS3700DDCR", "")
        if '(name "INA+"' not in tps_sym or not re.search(r'\(name "INA\+".*?\(number "3"', tps_sym, re.S):
            failures.append("Power.kicad_sym: TPS3700DDCR Pin 3 must be INA+")
        if '(name "OUTB"' not in tps_sym or not re.search(r'\(name "OUTB".*?\(number "6"', tps_sym, re.S):
            failures.append("Power.kicad_sym: TPS3700DDCR Pin 6 must be OUTB")

    seen_bom_refs: dict[str, str] = {}
    bom_by_ref: dict[str, dict[str, str]] = {}
    sys_sym_cache: dict[str, dict[str, str]] = {}

    for fname in sheets:
        sch = ereader_dir / fname
        if not sch.is_file():
            failures.append(f"Missing schematic: {sch}")
            continue
        txt = sch.read_text(encoding="utf-8")

        if '(paper "A3")' not in txt and '(paper "A2")' not in txt:
            failures.append(f"{fname}: paper size is not A3 or A2")

        for bad in forbidden_parts:
            if bad in txt:
                failures.append(f"{fname}: contains forbidden deprecated reference {bad!r}")

        for s in parse_sch_symbols(txt):
            props = s["props"]
            ref = s["ref"]
            fp = s["fp"]
            ok_ref, ref_msg = check_refdes_range(
                ref, refdes_ranges, pattern=r"^([#A-Z]+?)(\d+)[A-C]?$", subsystem="Power"
            )
            if not ok_ref:
                failures.append(f"{fname}: {ref_msg}")

            if not ref.startswith("#"):
                if ref in seen_bom_refs:
                    failures.append(f"Duplicate RefDes {ref!r} in {seen_bom_refs[ref]} and {fname}")
                seen_bom_refs[ref] = fname
                bom_by_ref[ref] = props
                if not fp.strip():
                    failures.append(f"{fname}: {ref} has blank Footprint")
                else:
                    ok_fp, _, fp_msg = resolve_footprint(fp, libs_fp_dir, sys_fp_dir)
                    if not ok_fp:
                        failures.append(f"{fname}: {ref} footprint {fp!r} failed: {fp_msg}")

                if s["in_bom"] == "yes":
                    for k in ("Value", "Datasheet", "Manufacturer_Name", "Manufacturer_Part_Number"):
                        if not props.get(k, "").strip():
                            failures.append(f"{fname}: {ref} has blank {k}")

        embedded = parse_embedded_lib_symbols(txt)
        if not embedded:
            failures.append(f"{fname}: missing embedded lib_symbols")
        for lib_id, emb_sexpr in embedded.items():
            lib_name, sym_name = lib_id.split(":", 1)
            src_syms: dict[str, str] | None = None
            if lib_name == "Power":
                src_syms = custom_syms
            elif sys_sym_dir is not None:
                src_path = sys_sym_dir / f"{lib_name}.kicad_sym"
                if src_path.is_file():
                    if lib_name not in sys_sym_cache:
                        sys_sym_cache[lib_name] = parse_sym_lib_symbols(src_path)
                    src_syms = sys_sym_cache[lib_name]
            if src_syms is not None:
                raw = src_syms.get(sym_name)
                if raw is None:
                    failures.append(f"{fname}: embedded lib_symbol {lib_id!r} not found in source library")
                elif _norm_sexpr(emb_sexpr) != _norm_sexpr(
                    raw.replace(f'(symbol "{sym_name}"', f'(symbol "{lib_id}"', 1)
                ):
                    failures.append(f"{fname}: embedded lib_symbol {lib_id!r} mismatches source library")

    m3v3_txt = (ereader_dir / "main_3v3_supply.kicad_sch").read_text(encoding="utf-8")
    if '"Q220"' in m3v3_txt or '"R272"' in m3v3_txt:
        failures.append("main_3v3_supply: Q220/R272 deadlock latch must be removed")

    for r, exp_mpn in spec["expected_mpns"].items():
        got = bom_by_ref.get(r, {}).get("Manufacturer_Part_Number")
        if got != exp_mpn:
            failures.append(f"BOM check: {r} MPN={got!r} != expected {exp_mpn!r}")
    for r, exp_val in spec["expected_values"].items():
        got = bom_by_ref.get(r, {}).get("Value")
        if got != exp_val:
            failures.append(f"{r} Value={got!r} != {exp_val!r}")

    verify_divider_math(spec["divider_math"], failures)

    root_sch = ereader_dir / "ra8-dap-ereader_rev1.kicad_sch"
    is_integrated = root_sch.is_file() and "usb_c_pd_wetport.kicad_sch" in root_sch.read_text(encoding="utf-8")
    if kicad_cli and kicad_cli.is_file():
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            net_maps: dict[str, dict[str, set[str]]] = {}
            if is_integrated:
                erc_json = tmp_dir / "ra8-dap-ereader_rev1_erc.json"
                subprocess.run(
                    [str(kicad_cli), "sch", "erc", "--format", "json", "--severity-all", "-o", str(erc_json), str(root_sch)],
                    check=True,
                    capture_output=True,
                    text=True,
                )
                erc = parse_erc_json(erc_json, forbidden_types=_FORBIDDEN_ERC_WARNINGS)
                for err in erc.errors:
                    failures.append(f"Integrated ERC error in {err['sheet']}: {err['type']} - {err['description']}")
                for w in erc.forbidden:
                    if w["severity"] != "error":
                        failures.append(f"Integrated ERC {w['type']}: {w['description']}")
            for fname in sheets:
                sch = ereader_dir / fname
                if not sch.is_file():
                    continue
                if not is_integrated:
                    rep = tmp_dir / f"erc_{sch.stem}.json"
                    subprocess.run(
                        [str(kicad_cli), "sch", "erc", "--format", "json", "--severity-all", "-o", str(rep), str(sch)],
                        check=True,
                        capture_output=True,
                        text=True,
                    )
                    erc = parse_erc_json(rep, forbidden_types=_FORBIDDEN_ERC_WARNINGS)
                    for err in erc.errors:
                        if err["type"] != "power_pin_not_driven":
                            failures.append(f"ERC error in {fname}: {err['type']} - {err['description']}")
                    for w in erc.forbidden:
                        if w["severity"] != "error":
                            failures.append(f"ERC {w['type']} in {fname}: {w['description']}")
                net_maps[fname] = _export_netlist_map(kicad_cli, sch, tmp_dir)
            _check_net_contracts(net_maps, spec, failures)

    if failures:
        print("POWER CHECK FAILED:")
        for f in failures:
            print(f"  - {f}")
        return 1

    print(
        f"POWER CHECK PASSED ({len(sheets)} sheets, {len(seen_bom_refs)} unique non-power RefDes, "
        "0 ERC errors, 0 lib_symbol_mismatch)"
    )
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify Power KiCad deliverables.")
    ap.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Device root directory containing power schematics and exports/",
    )
    ap.add_argument("--kicad-cli", type=Path, default=None, help="Optional explicit path to kicad-cli")
    args = ap.parse_args()
    kicad_cli = find_kicad_cli(args.kicad_cli)
    return run_checks(args.root.resolve(), kicad_cli)


if __name__ == "__main__":
    sys.exit(main())
