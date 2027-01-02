#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Standalone & integrated Peripherals schematic, BOM, pinout, net & ERC checker."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from libs.hwcheck import (  # noqa: E402
    check_refdes_range,
    find_kicad_cli,
    find_kicad_sys_fp_dir,
    find_repo_libs_dir,
    load_json_spec,
    parse_embedded_lib_symbols,
    parse_erc_json,
    parse_netlist_xml,
    parse_sch_global_labels,
    parse_sch_symbols,
    parse_sym_lib_symbols,
    resolve_footprint,
)

DEFAULT_SPECS_DIR = Path(__file__).resolve().parent.parent / "specs"


def verify_j300_ed060khe(sch_text: str, spec_mods: dict, lib_sym_txt: str, errors: list[str]) -> None:
    raw = spec_mods["modules"]["display_epd_touch_frontlight"]["display_panel"]["pinout"]
    expected = {int(k): v for k, v in raw.items()}
    assert len(expected) == 34, "Spec ED060KHE must have 34 pins"
    sym_pins = {int(m) for m in re.findall(r'\(number\s+"(\d+)"', lib_sym_txt)}
    if sym_pins != set(range(1, 35)):
        errors.append(f"FH34S-34S-0.5SH(50) symbol missing pins 1..34: {sorted(set(range(1, 35)) - sym_pins)}")

    j300 = next((s for s in parse_sch_symbols(sch_text) if s["ref"] == "J300"), None)
    if not j300:
        errors.append("display_epd.kicad_sch: missing J300 connector")
        return
    if j300["mpn"] != "FH34SRJ-34S-0.5SH(50)":
        errors.append(f"J300 MPN mismatch: {j300['mpn']}")
    jx, jy = j300["x"], j300["y"]
    pin_x = jx - 12.70
    net_map = {
        "VSL": "EPD_VSL_VNEG",
        "VGL": "EPD_VGL_VEE",
        "VDD": "+3V3_EPD",
        "CKH": "EPD_CKH_FPC",
        "LEH": "EPD_LEH_FPC",
        "OEH": "EPD_OEH_FPC",
        "SPH": "EPD_SPH_FPC",
        "D0": "EPD_D0_FPC",
        "D1": "EPD_D1_FPC",
        "D2": "EPD_D2_FPC",
        "D3": "EPD_D3_FPC",
        "D4": "EPD_D4_FPC",
        "D5": "EPD_D5_FPC",
        "D6": "EPD_D6_FPC",
        "D7": "EPD_D7_FPC",
        "VCOM": "EPD_VCOM",
        "XON": "EPD_XON_FPC",
        "OEV": "EPD_OEV_FPC",
        "CKV": "EPD_CKV_FPC",
        "SPV": "EPD_SPV_FPC",
        "Border": "EPD_BORDER_FPC",
        "VSH": "EPD_VSH_VPOS",
        "VGH": "EPD_VGH_VDDH",
    }
    for pin_num, spec_sig in expected.items():
        py = jy - (17 - (pin_num - 1)) * 2.54
        if spec_sig.startswith("NC"):
            if not re.search(rf'\(no_connect\s+\(at\s+{pin_x:.4f}\s+{py:.4f}\)', sch_text):
                errors.append(f"J300 pin {pin_num} ({spec_sig}) missing no_connect at ({pin_x:.4f}, {py:.4f})")
        elif spec_sig.startswith("VSS") or spec_sig == "GND":
            if not re.search(
                rf'\(wire\s+\(pts\s+\(xy\s+{pin_x:.4f}\s+{py:.4f}\)\s+\(xy\s+{pin_x - 5.08:.4f}\s+{py:.4f}\)',
                sch_text,
            ):
                errors.append(f"J300 pin {pin_num} (GND) wire missing at y={py:.4f}")
        else:
            exp_net = net_map.get(spec_sig)
            if not exp_net:
                errors.append(f"Unmapped ED060KHE spec signal: {spec_sig}")
                continue
            if exp_net not in sch_text:
                errors.append(f"J300 pin {pin_num}: expected net {exp_net} missing")
            if not re.search(rf'\(xy\s+{pin_x:.4f}\s+{py:.4f}\)', sch_text):
                errors.append(f"J300 pin {pin_num} ({exp_net}) missing wire connection at ({pin_x:.4f}, {py:.4f})")


def verify_netlist_contracts(
    pin_to_net: dict[tuple[str, str], str],
    net_to_pins: dict[str, set[tuple[str, str]]],
    dtf_txt: str,
    errors: list[str],
) -> None:
    """Assert Peripheral audit fix contracts against the real KiCad netlist."""

    def pnet(ref: str, pin: str) -> str:
        return pin_to_net.get((ref, pin), "<UNCONNECTED>")

    def pnet_leaf(ref: str, pin: str) -> str:
        return pnet(ref, pin).rsplit("/", 1)[-1]

    u304_vref2, u304_en = pnet("U304", "7"), pnet("U304", "8")
    if u304_vref2 != u304_en or u304_vref2 == "<UNCONNECTED>":
        errors.append(f"CRIT-1: U304.EN ({u304_en}) != U304.VREF2 ({u304_vref2})")
    if "TP_PWR_EN" in (u304_vref2, u304_en):
        errors.append("CRIT-1: U304.EN/VREF2 shorted directly to TP_PWR_EN instead of R317 200k node")
    vref2_pins = net_to_pins.get(u304_vref2, set())
    if not (
        {("U304", "7"), ("U304", "8")} <= vref2_pins
        and any(r == "R317" for r, _ in vref2_pins)
        and any(r == "C328" for r, _ in vref2_pins)
    ):
        errors.append(f"CRIT-1: U304.VREF2==EN net {u304_vref2!r} missing expected U304:7/8 + R317 + C328 pins")
    if not (
        re.search(r'\(at 228\.6000 83\.8200 0\).*?"#FLG3100"', dtf_txt, re.S)
        and "(xy 228.6000 83.8200)" in dtf_txt
        and "(xy 236.2200 104.1400)" in dtf_txt
    ):
        errors.append("PWR_FLAG #FLG3100 not wired on U304.VREF2==EN node")
    if {pnet("R317", "1"), pnet("R317", "2")} != {u304_vref2, "TP_PWR_EN"}:
        errors.append(f"CRIT-1: R317 must bridge {u304_vref2!r} <-> 'TP_PWR_EN'")

    for rref, sig in (("R345", "RADIO_UART_TX"), ("R347", "RADIO_BOOT")):
        if {pnet(rref, "1"), pnet(rref, "2")} != {sig, "+3V3_MCU"}:
            errors.append(f"CRIT-2: {rref} must pull {sig} to +3V3_MCU (not GND)")

    if pnet_leaf("U316", "1") != "C6_HANDSHAKE" or pnet("U316", "2") != "RADIO_HANDSHAKE":
        errors.append(f"MAJ-2: U316 TS5A3166 NO/COM mismatch: 1={pnet('U316','1')}, 2={pnet('U316','2')}")
    if pnet_leaf("U316", "4") != "RADIO_PG" or pnet("U316", "5") != "+3V3_MCU" or pnet("U316", "3") != "GND":
        errors.append(f"MAJ-2: U316 TS5A3166 IN/V+/GND mismatch: 4={pnet('U316','4')}, 5={pnet('U316','5')}, 3={pnet('U316','3')}")
    if {pnet_leaf("R377", "1"), pnet_leaf("R377", "2")} != {"C6_UART_CTS", "GND"}:
        errors.append("radio_esp32 R377 must pull C6_UART_CTS (IO5/MTDI) to GND")

    if pnet("U324", "2") != pnet("U312", "4") or pnet_leaf("U324", "2") == "C6_EN":
        errors.append("MAJ-3: U324.A must be driven by U312.Y without bypassing RC")
    if pnet_leaf("U324", "4") != "C6_EN" or pnet("U324", "5") != "+3V3_RADIO":
        errors.append(f"MAJ-3: U324.Y={pnet('U324','4')}, VCC={pnet('U324','5')}")

    if {pnet_leaf("R372", "1"), pnet_leaf("R372", "2")} != {pnet_leaf("U315", "13"), "C6_RXD0"} or pnet_leaf("U315", "13") == "C6_RXD0":
        errors.append("MAJ-4: R372 must isolate U315:13 from C6_RXD0")
    if {pnet_leaf("R373", "1"), pnet_leaf("R373", "2")} != {pnet_leaf("U315", "11"), "C6_IO9_BOOT"} or pnet_leaf("U315", "11") == "C6_IO9_BOOT":
        errors.append("MAJ-4: R373 must isolate U315:11 from C6_IO9_BOOT")

    if pnet("U323", "2") != "+3V3_SYS" or pnet("U323", "1") != "PERIPH_5V_EN" or pnet("U323", "5") != "+3V3_EPD_LOGIC":
        errors.append("MAJ-1: U323 gating mismatch")
    for ref, pin, label in (
        ("U300", "45", "U300.VIN3P3"),
        ("R307", "1", "R307.PU"),
        ("R308", "1", "R308.PU"),
        ("R309", "1", "R309.PU"),
        ("R310", "1", "R310.PU"),
    ):
        if pnet(ref, pin) != "+3V3_EPD_LOGIC":
            errors.append(f"MAJ-1: {label} ({ref}:{pin}) on {pnet(ref, pin)!r}, expected '+3V3_EPD_LOGIC'")

    u301_en = pnet("U301", "5")
    if pnet("U301", "4") != "GND" or pnet("U301", "1") != "+3V3_MCU" or pnet("U301", "8") != u301_en or u301_en == "<UNCONNECTED>":
        errors.append("U301 TCA9617B power/EN mismatch")
    if pnet("U301", "2") != "I2C_PWR_SCL" or pnet("U301", "3") != "I2C_PWR_SDA" or pnet_leaf("U301", "6") != "EPD_I2C_SDA" or pnet_leaf("U301", "7") != "EPD_I2C_SCL":
        errors.append("U301 TCA9617B I2C bus mismatch")
    if {pnet("R378", "1"), pnet("R378", "2")} != {u301_en, "+3V3_EPD_LOGIC"}:
        errors.append("U301 TCA9617B R378 must bridge EN <-> +3V3_EPD_LOGIC")

    for uref in ("U325", "U326"):
        if pnet(uref, "1") != "+3V3_MCU" or pnet(uref, "2") != "+3V3_MCU" or pnet(uref, "11") != "GND":
            errors.append(f"{uref} VCCA/DIR1/DIR2 mismatch")
        if pnet(uref, "22") != "GND" or pnet(uref, "23") != "+3V3_EPD_LOGIC" or pnet(uref, "24") != "+3V3_EPD_LOGIC":
            errors.append(f"{uref} ~OE/VCCB mismatch")
    for k in range(8):
        rref = f"R{379 + k}"
        if {pnet(rref, "1"), pnet_leaf(rref, "2")} != {pnet("U325", str(21 - k)), f"EPD_D{k}_FPC"}:
            errors.append(f"{rref} must damp EPD_D{k} to EPD_D{k}_FPC")
    if {pnet("R387", "1"), pnet_leaf("R387", "2")} != {pnet("U326", "21"), "EPD_CKH_FPC"}:
        errors.append("R387 must damp EPD_CKH to EPD_CKH_FPC")
    if pnet("U327", "1") != "+3V3_MCU" or pnet("U327", "5") != "+3V3_MCU" or pnet("U327", "6") != "+3V3_EPD_LOGIC":
        errors.append("U327 SN74AXC1T45DBVR EPD_BORDER isolation supply mismatch")
    if pnet("Q306", "1") != "+3V3_EPD_LOGIC" or pnet_leaf("Q306", "2") != "EPD_INT_N_PMIC" or pnet("Q306", "3") != "EPD_INT_N":
        errors.append("Q306 EPD_INT_N isolation mismatch")
    if {pnet("R389", "1"), pnet("R389", "2")} != {"+3V3_MCU", "EPD_INT_N"}:
        errors.append("R389 100k pull-up on EPD_INT_N to +3V3_MCU missing")
    if ("R359", "1") in pin_to_net or ("R359", "2") in pin_to_net:
        errors.append("user_controls: R359 must be removed to avoid cross-domain bleed on POWER_SW_PB_N")


def find_canonical_ereader(root: Path) -> Path | None:
    cand = root.parent.parent / "ra8-dap-ereader"
    return cand if (cand / "ra8-dap-ereader_rev1.kicad_sch").is_file() else None


def _check_integrated_erc(erc_json: Path, errors: list[str]) -> tuple[int, int]:
    erc = parse_erc_json(erc_json)
    bad_warns = [w for w in erc.warnings if w["type"] != "isolated_pin_label"]
    if erc.errors:
        errors.append(f"Integrated ERC errors ({len(erc.errors)}): {[e['description'] for e in erc.errors[:8]]}")
    if bad_warns:
        errors.append(f"Integrated unexpected ERC warnings ({len(bad_warns)}): {[w['type'] for w in bad_warns[:8]]}")
    return len(erc.errors), len(bad_warns)


def run_erc_and_netlist_checks(root: Path, ereader_dir: Path, sheets: list[str], errors: list[str]) -> dict[str, dict]:
    kicad_cli = find_kicad_cli()
    if kicad_cli is None:
        exports_dir = root / "exports"
        erc_json = exports_dir / "ra8-dap-ereader_rev1_erc.json"
        net_xml = exports_dir / "ra8-dap-ereader_rev1_netlist.xml"
        if (ereader_dir / "ra8-dap-ereader_rev1.kicad_sch").is_file() and erc_json.is_file() and net_xml.is_file():
            n_err, n_warn = _check_integrated_erc(erc_json, errors)
            nl = parse_netlist_xml(net_xml)
            dtf_txt = (ereader_dir / "display_touch_frontlight.kicad_sch").read_text(encoding="utf-8")
            verify_netlist_contracts(nl.pin_to_net, nl.net_to_pins_set(), dtf_txt, errors)
            return {"integrated_exported": {"errors": n_err, "unexpected_warnings": n_warn}}
        errors.append("kicad-cli not found and committed exports/ra8-dap-ereader_rev1_{erc.json,netlist.xml} unavailable")
        return {}

    root_sch = ereader_dir / "ra8-dap-ereader_rev1.kicad_sch"
    canon_ereader = find_canonical_ereader(root)
    libs_src = find_repo_libs_dir(root)

    if root_sch.is_file() or canon_ereader is not None:
        with tempfile.TemporaryDirectory() as tmpd:
            tmp = Path(tmpd)
            tmp_ereader, tmp_libs = tmp / "ereader", tmp / "libs"
            if root_sch.is_file():
                shutil.copytree(
                    ereader_dir,
                    tmp_ereader,
                    ignore=shutil.ignore_patterns(
                        ".history", "*.lck", "exports", "docs", "images", "mechanical", "scripts", "sim", "specs", "*.kicad_pcb", "__pycache__"
                    ),
                )
                shutil.copytree(libs_src, tmp_libs)
            else:
                assert canon_ereader is not None
                shutil.copytree(canon_ereader, tmp_ereader)
                shutil.copytree(canon_ereader.parent / "libs", tmp_libs)
                for f in ereader_dir.glob("*.kicad_sch"):
                    shutil.copy2(f, tmp_ereader / f.name)
                shutil.copy2(libs_src / "symbols" / "Peripherals.kicad_sym", tmp_libs / "symbols" / "Peripherals.kicad_sym")
                fp_src = libs_src / "footprints" / "Peripherals.pretty"
                if fp_src.is_dir():
                    shutil.rmtree(tmp_libs / "footprints" / "Peripherals.pretty", ignore_errors=True)
                    shutil.copytree(fp_src, tmp_libs / "footprints" / "Peripherals.pretty")

            erc_json = tmp / "ra8-dap-ereader_rev1.erc.json"
            proc = subprocess.run(
                [str(kicad_cli), "sch", "erc", "--format", "json", "--severity-all", "-o", str(erc_json), "ra8-dap-ereader_rev1.kicad_sch"],
                cwd=str(tmp_ereader),
                capture_output=True,
                text=True,
            )
            if proc.returncode != 0 or not erc_json.is_file():
                errors.append(f"kicad-cli integrated ERC failed: {proc.stderr or proc.stdout}")
                return {}
            n_err, n_warn = _check_integrated_erc(erc_json, errors)

            net_xml = tmp / "ra8-dap-ereader_rev1_netlist.xml"
            proc_net = subprocess.run(
                [str(kicad_cli), "sch", "export", "netlist", "--format", "kicadxml", "-o", str(net_xml), "ra8-dap-ereader_rev1.kicad_sch"],
                cwd=str(tmp_ereader),
                capture_output=True,
                text=True,
            )
            if proc_net.returncode != 0 or not net_xml.is_file():
                errors.append(f"kicad-cli netlist export failed: {proc_net.stderr or proc_net.stdout}")
            else:
                nl = parse_netlist_xml(net_xml)
                dtf_txt = (ereader_dir / "display_touch_frontlight.kicad_sch").read_text(encoding="utf-8")
                verify_netlist_contracts(nl.pin_to_net, nl.net_to_pins_set(), dtf_txt, errors)
            return {"integrated": {"errors": n_err, "unexpected_warnings": n_warn}}

    results: dict[str, dict] = {}
    with tempfile.TemporaryDirectory() as tmpd:
        tmp = Path(tmpd)
        tmp_ereader = tmp / "ereader"
        shutil.copytree(ereader_dir, tmp_ereader)
        shutil.copytree(libs_src, tmp / "libs")
        (tmp_ereader / "p3_check.kicad_pro").write_text('{"meta":{"filename":"p3_check.kicad_pro","version":1}}\n', encoding="utf-8")
        (tmp_ereader / "fp-lib-table").write_text(
            '(fp_lib_table\n  (version 7)\n  (lib (name "Peripherals") (type "KiCad") (uri "${KIPRJMOD}/../libs/footprints/Peripherals.pretty") (options "") (descr ""))\n)\n',
            encoding="utf-8",
        )
        for sch_name in sheets:
            pro_name = sch_name.replace(".kicad_sch", ".kicad_pro")
            (tmp_ereader / pro_name).write_text(json.dumps({"meta": {"filename": pro_name, "version": 1}}) + "\n", encoding="utf-8")
            erc_json = tmp / f"{sch_name}.erc.json"
            proc = subprocess.run(
                [str(kicad_cli), "sch", "erc", "--format", "json", "--severity-all", "-o", str(erc_json), sch_name],
                cwd=str(tmp_ereader),
                capture_output=True,
                text=True,
            )
            if proc.returncode != 0 or not erc_json.is_file():
                errors.append(f"kicad-cli ERC failed for {sch_name}: {proc.stderr or proc.stdout}")
                continue
            erc = parse_erc_json(erc_json, forbidden_types={"lib_symbol_mismatch", "lib_symbol_issues", "footprint_link_issues"})
            other_bad_warns = [w for w in erc.warnings if w["type"] != "isolated_pin_label"]
            if erc.errors:
                errors.append(f"{sch_name} ERC errors ({len(erc.errors)}): {[e['description'] for e in erc.errors]}")
            if erc.forbidden:
                errors.append(f"{sch_name} ERC lib/footprint issues: {[w['description'] for w in erc.forbidden]}")
            if other_bad_warns:
                errors.append(f"{sch_name} unexpected ERC warnings: {[w['type'] + ': ' + w['description'] for w in other_bad_warns]}")
            results[sch_name] = {
                "errors": len(erc.errors),
                "lib_or_fp_issues": len(erc.forbidden),
                "total_warnings": len(erc.warnings),
            }
    return results


def _norm_sexpr(s: str) -> str:
    return "\n".join(line.strip() for line in s.splitlines() if line.strip())


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Peripherals deliverables.")
    default_root = Path(__file__).resolve().parent.parent
    parser.add_argument("--root", type=Path, default=default_root, help="Device directory containing ra8-dap-ereader schematics and exports/")
    parser.add_argument("--specs", type=Path, default=None, help="Path to specs/ directory")
    args = parser.parse_args()

    root = args.root.resolve()
    ereader_dir = root if (root / "ra8-dap-ereader_rev1.kicad_sch").is_file() else root / "ereader"
    libs_dir = find_repo_libs_dir(root)
    sym_path = libs_dir / "symbols" / "Peripherals.kicad_sym"
    fp_root = libs_dir / "footprints"
    fp_pretty = fp_root / "Peripherals.pretty"
    specs_dir = (args.specs or (root / "specs" if (root / "specs").is_dir() else DEFAULT_SPECS_DIR)).resolve()
    sys_fp_dir = find_kicad_sys_fp_dir()

    spec = load_json_spec(specs_dir / "board_verification_spec.json")["peripherals"]
    sheets: list[str] = spec["sheets"]
    refdes_ranges = spec["refdes_ranges"]

    errors: list[str] = []
    if not sym_path.is_file():
        errors.append(f"Missing custom symbol library: {sym_path}")
    if not fp_pretty.is_dir():
        errors.append(f"Missing custom footprint library: {fp_pretty}")
    for name in sheets:
        if not (ereader_dir / name).is_file():
            errors.append(f"Missing schematic sheet: {ereader_dir / name}")

    if errors:
        print(json.dumps({"pass": False, "errors": errors}, indent=2))
        return 1

    custom_syms = parse_sym_lib_symbols(sym_path)
    spec_mods = load_json_spec(specs_dir / "specialty_modules.json")
    spec_pinmux = load_json_spec(specs_dir / "ra8p1_pinmux.json")

    all_refs: dict[str, set[str]] = defaultdict(set)
    sheet_texts: dict[str, str] = {}
    sheet_syms: dict[str, list[dict]] = {}
    all_globals: set[str] = set()
    bom_count = 0

    for name in sheets:
        txt = (ereader_dir / name).read_text(encoding="utf-8")
        sheet_texts[name] = txt
        syms = parse_sch_symbols(txt)
        sheet_syms[name] = syms
        all_globals |= parse_sch_global_labels(txt)
        embedded = parse_embedded_lib_symbols(txt)

        for lid in {s["lib_id"] for s in syms}:
            if lid not in embedded:
                errors.append(f"{name}: lib_id {lid!r} missing from embedded (lib_symbols ...)")
            elif lid.startswith("Peripherals:"):
                sname = lid.split(":", 1)[1]
                if sname not in custom_syms:
                    errors.append(f"{name}: custom symbol {sname!r} missing in Peripherals.kicad_sym")
                elif _norm_sexpr(embedded[lid]) != _norm_sexpr(
                    custom_syms[sname].replace(f'(symbol "{sname}"', f'(symbol "{lid}"', 1)
                ):
                    errors.append(f"{name}: embedded symbol {lid!r} differs from Peripherals.kicad_sym")

        seen_units: dict[str, set[int]] = defaultdict(set)
        for s in syms:
            ref = s["ref"]
            ok, msg = check_refdes_range(
                ref, refdes_ranges, pattern=r"^(#PWR|#FLG|[A-Z]+)(\d+)$", subsystem="Peripheral"
            )
            if not ok:
                errors.append(f"{name}: {msg}")
            if s["unit"] in seen_units[ref]:
                errors.append(f"{name}: duplicate RefDes+unit {ref} unit {s['unit']}")
            seen_units[ref].add(s["unit"])
            all_refs[ref].add(name)

            if s["lib_id"].startswith("power:") or ref.startswith("#"):
                continue

            bom_count += 1
            for field_name in ("fp", "mfr", "mpn"):
                if not s[field_name].strip():
                    errors.append(f"{name}: {ref} has blank {field_name}")
            if s["fp"].strip():
                ok_fp, _, fp_msg = resolve_footprint(s["fp"], fp_root, sys_fp_dir)
                if not ok_fp:
                    errors.append(f"{name}: {ref} footprint does not resolve: {fp_msg}")

    for ref, ref_sheets in all_refs.items():
        if len(ref_sheets) > 1:
            errors.append(f"Duplicate RefDes {ref} across sheets: {sorted(ref_sheets)}")
    flg_refs = {ref for ref in all_refs if ref.startswith("#FLG")}
    exp_flgs = set(spec["expected_pwr_flags"])
    if flg_refs != exp_flgs:
        errors.append(f"Integrated PWR_FLAG discipline violated: expected {sorted(exp_flgs)}, got {sorted(flg_refs)}")

    for name, txt in sheet_texts.items():
        for banned in spec["forbidden_parts"]:
            if banned in txt:
                errors.append(f"{name}: forbidden/invalid part {banned!r} present")

    # Data-driven required MPNs per sheet
    for sheet_name, req_mpns in spec["sheet_required_mpns"].items():
        mpns = {s["mpn"] for s in sheet_syms[sheet_name]}
        for req in req_mpns:
            if req not in mpns:
                errors.append(f"{sheet_name} missing required MPN {req!r}")

    # Sheet-specific structural checks
    epd_txt = sheet_texts["display_epd.kicad_sch"]
    epd_syms = {s["ref"]: s for s in sheet_syms["display_epd.kicad_sch"]}
    if epd_syms.get("L300", {}).get("mpn") != "SRN4018-2R2M":
        errors.append(f"display_epd L300 MPN must be SRN4018-2R2M, got {epd_syms.get('L300', {}).get('mpn')}")
    if epd_syms.get("D301", {}).get("mpn") != "MBR140SFT1G":
        errors.append(f"display_epd D301 MPN must be MBR140SFT1G (40V), got {epd_syms.get('D301', {}).get('mpn')}")
    for cref in ("C307", "C308", "C309", "C310", "C311", "C312", "C313"):
        if epd_syms.get(cref, {}).get("val") != "4.7uF/50V" or epd_syms.get(cref, {}).get("mpn") != "GRM32ER71H475KA88L":
            errors.append(f"display_epd {cref} must be 4.7uF/50V 1210 GRM32ER71H475KA88L")
    if not all(tok in epd_txt for tok in ("0x68", "PERIPH_5V_EN", "VN_N16V", "+3V3_EPD_LOGIC")):
        errors.append("display_epd.kicad_sch missing 0x68 / PERIPH_5V_EN / VN_N16V / +3V3_EPD_LOGIC contract")
    verify_j300_ed060khe(epd_txt, spec_mods, custom_syms.get("FH34S-34S-0.5SH(50)", ""), errors)

    dtf_txt = sheet_texts["display_touch_frontlight.kicad_sch"]
    dtf_syms = {s["ref"]: s for s in sheet_syms["display_touch_frontlight.kicad_sch"]}
    for cref in ("C333", "C336"):
        if dtf_syms.get(cref, {}).get("mpn") != "CL21B475KAFNNNE" or "25V" not in dtf_syms.get(cref, {}).get("val", ""):
            errors.append(f"display_touch_frontlight {cref} must be 4.7uF/25V 0805 X7R CL21B475KAFNNNE")
    for cref in ("C334", "C337"):
        if dtf_syms.get(cref, {}).get("mpn") != "GRM32ER72A225KA35L" or dtf_syms.get(cref, {}).get("val") != "2.2uF/100V":
            errors.append(f"display_touch_frontlight {cref} must be 2.2uF/100V 1210 X7R GRM32ER72A225KA35L")
    if "0x24" not in dtf_txt or "TP_PWR_EN" not in dtf_txt:
        errors.append("display_touch_frontlight.kicad_sch missing PCA9306 TP_PWR_EN / 0x24 contract")
    if sum(1 for s in sheet_syms["display_touch_frontlight.kicad_sch"] if s["mpn"] == "TPS61165DBVR") != 2:
        errors.append("display_touch_frontlight.kicad_sch must have 2x TPS61165DBVR")

    rad_txt = sheet_texts["radio_esp32.kicad_sch"]
    rad_syms = {s["ref"]: s for s in sheet_syms["radio_esp32.kicad_sch"]}
    if rad_syms.get("R377", {}).get("val") != "10k":
        errors.append("radio_esp32 missing 10k pull-down R377 on C6_UART_CTS")
    if rad_syms.get("U316", {}).get("mpn") != "TS5A3166DBVR":
        errors.append(f"radio_esp32 U316 must be TS5A3166DBVR, got {rad_syms.get('U316', {}).get('mpn')}")
    for rref in ("R372", "R373"):
        if rad_syms.get(rref, {}).get("mpn") != "RC0603FR-07470RL":
            errors.append(f"radio_esp32 {rref} must be 470R isolation resistor RC0603FR-07470RL")
    if "Keepout" not in rad_txt:
        errors.append("radio_esp32.kicad_sch missing PCB antenna keepout note")

    uc_syms = sheet_syms["user_controls.kicad_sch"]
    if sum(1 for s in uc_syms if s["lib_id"] == "Switch:SW_Push" and s["mpn"] == "EVQP7A01P" and s["fp"] == "Button_Switch_SMD:SW_SPST_EVQP7A") != 5:
        errors.append("user_controls.kicad_sch must have 5 side-actuated EVQP7A01P tactile switches")
    if sum(1 for s in uc_syms if s["mpn"] == "ESD441DPYR") != 5:
        errors.append("user_controls.kicad_sch must have 5 ESD441DPYR TVS diodes")
    if any(s["ref"] == "R359" for s in uc_syms):
        errors.append("user_controls.kicad_sch must NOT contain R359")
    uc_globals = parse_sch_global_labels(sheet_texts["user_controls.kicad_sch"])
    for sig in spec["user_controls_signals"]:
        if sig not in uc_globals:
            errors.append(f"user_controls.kicad_sch missing global signal {sig!r}")

    os_txt = sheet_texts["orientation_sensor.kicad_sch"]
    os_syms = sheet_syms["orientation_sensor.kicad_sch"]
    if not all(tok in os_txt for tok in ("0x18", "0x44", "COVER_INT_N")):
        errors.append("orientation_sensor.kicad_sch missing 0x18 / 0x44 / COVER_INT_N contract")
    pwr3504 = next((s for s in os_syms if s["ref"] == "#PWR3504"), None)
    pwr3505 = next((s for s in os_syms if s["ref"] == "#PWR3505"), None)
    if pwr3504 and pwr3505 and abs(pwr3504["x"] - pwr3505["x"]) < 8.0 and abs(pwr3504["y"] - pwr3505["y"]) <= 8.0:
        errors.append("orientation_sensor #PWR3504 (+3V3_MCU) too close to #PWR3505 (GND)")

    p3_subsystems = set(spec["pinmux_subsystems"])
    p3_expected_signals = {
        item["signal"]
        for item in spec_pinmux.get("pinmux", [])
        if isinstance(item, dict)
        and item.get("subsystem") in p3_subsystems
        and item.get("signal")
        and item.get("signal") != "POWER_BUTTON_N"
    }
    missing_globals = sorted(s for s in p3_expected_signals if s not in all_globals)
    if missing_globals:
        errors.append(f"Missing ra8p1_pinmux.json Peripheral global labels: {missing_globals}")

    erc_summary = run_erc_and_netlist_checks(root, ereader_dir, sheets, errors)

    summary = {
        "pass": len(errors) == 0,
        "root": str(root),
        "sheets_checked": len(sheets),
        "bom_components": bom_count,
        "unique_refdes": len(all_refs),
        "global_labels_count": len(all_globals),
        "erc": erc_summary,
        "errors": errors,
    }
    print(json.dumps(summary, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
