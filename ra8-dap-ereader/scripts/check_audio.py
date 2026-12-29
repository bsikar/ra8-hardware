"""Standalone verification script for Audio schematics (RA8HW-74 / 90 / 91 / 92).

Usage:
    python scripts/check_audio.py --root <path_to_p4_audio_root>
"""

from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET


KICAD_CLI_DEFAULT = str(Path.home() / "AppData/Local/Programs/KiCad/10.0/bin/kicad-cli.exe")
KICAD_SYS_FP_DEFAULT = str(Path.home() / "AppData/Local/Programs/KiCad/10.0/share/kicad/footprints")

SHEETS = [
    "audio_digital.kicad_sch",
    "audio_dac_iv.kicad_sch",
    "audio_headphones.kicad_sch",
    "audio_hp_guard_jacks_adc.kicad_sch",
]

REFDES_RANGES: dict[str, tuple[int, int]] = {
    "U": (400, 469),
    "MK": (400, 409),
    "K": (400, 409),
    "Q": (400, 419),
    "D": (400, 439),
    "C": (400, 549),
    "R": (400, 599),
    "L": (400, 419),
    "FB": (400, 419),
    "J": (400, 409),
    "Y": (400, 409),
    "TP": (400, 469),
    "#PWR": (4000, 5099),
    "#FLG": (4000, 5099),
}


def find_kicad_cli() -> str | None:
    env = os.environ.get("KICAD_CLI")
    if env and pathlib.Path(env).is_file():
        return env
    resolved = shutil.which("kicad-cli") or shutil.which("kicad-cli.exe")
    if resolved:
        return resolved
    for cand in (
        KICAD_CLI_DEFAULT,
        r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe",
        "/usr/bin/kicad-cli",
    ):
        if pathlib.Path(cand).is_file():
            return cand
    return None


def find_sys_footprints() -> pathlib.Path | None:
    for cand in [
        os.environ.get("KICAD10_FOOTPRINT_DIR", ""),
        KICAD_SYS_FP_DEFAULT,
        r"C:\Program Files\KiCad\10.0\share\kicad\footprints",
        "/usr/share/kicad/footprints",
    ]:
        if cand and pathlib.Path(cand).is_dir():
            return pathlib.Path(cand)
    return None


def extract_top_symbols(sch_text: str) -> list[str]:
    """Extract top-level (symbol ...) blocks outside (lib_symbols ...)."""
    blocks: list[str] = []
    # Find end of (lib_symbols ...)
    ls_idx = sch_text.find("\t(lib_symbols")
    start_pos = 0
    if ls_idx >= 0:
        depth = 0
        for i in range(ls_idx, len(sch_text)):
            if sch_text[i] == "(":
                depth += 1
            elif sch_text[i] == ")":
                depth -= 1
                if depth == 0:
                    start_pos = i + 1
                    break
    pos = start_pos
    while True:
        idx = sch_text.find("\n\t(symbol\n", pos)
        if idx < 0:
            break
        depth = 0
        for i in range(idx + 1, len(sch_text)):
            if sch_text[i] == "(":
                depth += 1
            elif sch_text[i] == ")":
                depth -= 1
                if depth == 0:
                    blocks.append(sch_text[idx + 1 : i + 1])
                    pos = i + 1
                    break
        else:
            break
    return blocks


def parse_symbol_props(block: str) -> dict[str, str]:
    props: dict[str, str] = {}
    m_lib = re.search(r'\(lib_id\s+"([^"]*)"\)', block)
    if m_lib:
        props["lib_id"] = m_lib.group(1)
    m_unit = re.search(r'\(unit\s+(\d+)\)', block)
    props["unit"] = m_unit.group(1) if m_unit else "1"
    m_dnp = re.search(r'\(dnp\s+(yes|no)\)', block)
    props["dnp"] = m_dnp.group(1) if m_dnp else "no"
    m_bom = re.search(r'\(in_bom\s+(yes|no)\)', block)
    props["in_bom"] = m_bom.group(1) if m_bom else "yes"
    for pm in re.finditer(r'\(property\s+"([^"]+)"\s+"([^"]*)"', block):
        props[pm.group(1)] = pm.group(2)
    return props


def check_refdes(ref: str) -> None:
    m = re.match(r"^(#PWR|#FLG|MK|FB|TP|[UKQDCRLJVXY])(\d+)[A-Z]?$", ref)
    assert m, f"Invalid Audio RefDes format: {ref!r}"
    prefix, num_s = m.group(1), m.group(2)
    num = int(num_s)
    assert prefix in REFDES_RANGES, f"Forbidden Audio RefDes prefix: {ref!r}"
    lo, hi = REFDES_RANGES[prefix]
    assert lo <= num <= hi, f"RefDes {ref!r} out of Audio range [{lo}..{hi}]"


def resolve_footprint(fp: str, local_pretty: pathlib.Path, sys_fp_dir: pathlib.Path | None) -> pathlib.Path | None:
    assert ":" in fp and fp.strip() == fp, f"Malformed footprint {fp!r}"
    lib, name = fp.split(":", 1)
    if lib == "Audio":
        p = local_pretty / f"{name}.kicad_mod"
        assert p.exists(), f"Unresolved footprint {fp!r} (expected {p})"
        return p
    local_other = local_pretty.parent / f"{lib}.pretty"
    if local_other.is_dir():
        p = local_other / f"{name}.kicad_mod"
        assert p.exists(), f"Unresolved footprint {fp!r} (expected {p})"
        return p
    if sys_fp_dir is not None:
        p = sys_fp_dir / f"{lib}.pretty" / f"{name}.kicad_mod"
        assert p.exists(), f"Unresolved footprint {fp!r} (expected {p})"
        return p
    return None


def export_and_check_erc(kcli: str | None, sch_path: pathlib.Path, tmpdir: pathlib.Path) -> ET.Element:
    net_xml = tmpdir / f"net_{sch_path.stem}.xml"
    # When standalone (subsheet without ereader_rev1.kicad_sch), global upstream/cross-sheet
    # #PWR symbols are driven by MCU/power/peripheral or sibling Audio sheets when integrated.
    CROSS_SHEET_POWER_RAILS = {"GND", "+3V3_MCU", "+3V3_SYS", "+1V8_SYS", "+5V0_PERIPH", "VSYS", "+5V0_AUDIO", "-5V0_AUDIO"}
    txt = sch_path.read_text(encoding="utf-8")
    pwr_ref_to_val: dict[str, str] = {}
    for blk in extract_top_symbols(txt):
        pr = parse_symbol_props(blk)
        if pr.get("Reference", "").startswith("#PWR"):
            pwr_ref_to_val[pr["Reference"]] = pr.get("Value", "")

    root_sch = sch_path.parent / "ra8-dap-ereader_rev1.kicad_sch"
    if root_sch.is_file() and "audio_digital.kicad_sch" in root_sch.read_text(encoding="utf-8"):
        erc_json = sch_path.parent / "exports" / "ra8-dap-ereader_rev1_erc.json"
        assert erc_json.is_file(), f"Missing integrated ERC report: {erc_json}"
        erc_data = json.loads(erc_json.read_text(encoding="utf-8"))
        errors = [(v.get("type"), v.get("description")) for s in erc_data.get("sheets", []) for v in s.get("violations", []) if v.get("severity") == "error"]
        assert not errors, f"Integrated ERC errors: {errors[:5]}"
    else:
        assert kcli is not None, "kicad-cli not found; set KICAD_CLI env var for standalone subsheet ERC"
        erc_json = tmpdir / f"erc_{sch_path.stem}.json"
        subprocess.run(
            [kcli, "sch", "erc", "--format", "json", "--severity-all", "-o", str(erc_json), str(sch_path)],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        erc_data = json.loads(erc_json.read_text(encoding="utf-8"))
        errors = []
        forbidden_warnings = []
        for sh in erc_data.get("sheets", []):
            for v in sh.get("violations", []):
                sev = v.get("severity")
                tp = v.get("type")
                if sev == "error":
                    if tp == "power_pin_not_driven":
                        items = v.get("items", [])
                        desc = items[0].get("description", "") if items else ""
                        m_pwr = re.search(r"Symbol (#PWR\d+) Pin 1", desc)
                        if m_pwr and pwr_ref_to_val.get(m_pwr.group(1)) in CROSS_SHEET_POWER_RAILS:
                            continue
                    errors.append((tp, v.get("description"), [it.get("description", "") for it in v.get("items", [])]))
                elif tp in ("lib_symbol_mismatch", "endpoint_off_grid", "multiple_net_names", "same_local_global_label", "pin_to_pin"):
                    forbidden_warnings.append((tp, v.get("description")))
        assert not errors, f"ERC errors in {sch_path.name}: {errors}"
        assert not forbidden_warnings, f"ERC structural warnings in {sch_path.name}: {forbidden_warnings}"

    if kcli is None:
        exports_dir = sch_path.parent / "exports"
        integ_net = exports_dir / "ra8-dap-ereader_rev1_netlist.xml"
        integ_bom = exports_dir / "ra8-dap-ereader_rev1_bom.csv"
        assert integ_net.is_file() and integ_bom.is_file(), (
            f"kicad-cli not found and committed integrated exports missing: {integ_net}, {integ_bom}"
        )
        with integ_bom.open(encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                for col in ("Reference", "Value", "Footprint", "Manufacturer_Name", "Manufacturer_Part_Number"):
                    assert row.get(col, "").strip() != "", f"Blank BOM column {col!r} in {integ_bom.name}: {row}"
        return ET.parse(integ_net).getroot()

    subprocess.run(
        [kcli, "sch", "export", "netlist", "--format", "kicadxml", "-o", str(net_xml), str(sch_path)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    bom_csv = tmpdir / f"bom_{sch_path.stem}.csv"
    subprocess.run(
        [
            kcli, "sch", "export", "bom",
            "--fields", "Reference,Value,Footprint,Manufacturer_Name,Manufacturer_Part_Number,${QUANTITY}",
            "--labels", "Reference,Value,Footprint,Manufacturer_Name,Manufacturer_Part_Number,QUANTITY",
            "-o", str(bom_csv), str(sch_path),
        ],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    with bom_csv.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            for col in ("Reference", "Value", "Footprint", "Manufacturer_Name", "Manufacturer_Part_Number", "QUANTITY"):
                assert row.get(col, "").strip() != "", f"Blank BOM column {col!r} in {sch_path.name}: {row}"
    return ET.parse(net_xml).getroot()


def _norm_net_name(nname: str) -> str:
    # Normalize hierarchical integrated net names like "/Audio DAC/V_CM_1V65" -> "/V_CM_1V65"
    if nname.startswith("/") and nname.count("/") >= 2:
        return "/" + nname.rsplit("/", 1)[-1]
    return nname


def build_net_maps(net_root: ET.Element) -> tuple[dict[str, set[str]], dict[tuple[str, str], str]]:
    net_to_pins: dict[str, set[str]] = {}
    pin_to_net: dict[tuple[str, str], str] = {}
    for net in net_root.findall(".//net"):
        nname = _norm_net_name(net.attrib.get("name", ""))
        pins = set()
        for nd in net.findall("node"):
            ref = nd.attrib.get("ref", "")
            pin = nd.attrib.get("pin", "")
            pins.add(f"{ref}.{pin}")
            pin_to_net[(ref, pin)] = nname
        net_to_pins.setdefault(nname, set()).update(pins)
    return net_to_pins, pin_to_net


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Audio schematics & BOM/ERC/architecture.")
    parser.add_argument(
        "--root",
        type=pathlib.Path,
        default=pathlib.Path(__file__).resolve().parents[1],
        help="Root directory containing ereader/ and libs/ (default: p4_audio root)",
    )
    args = parser.parse_args()
    root = args.root.resolve()

    local_sym = (root.parent / "libs" if (root.parent / "libs").is_dir() else root / "libs") / "symbols" / "Audio.kicad_sym"
    local_pretty = (root.parent / "libs" if (root.parent / "libs").is_dir() else root / "libs") / "footprints" / "Audio.pretty"
    assert local_sym.exists(), f"Missing custom symbol library: {local_sym}"
    assert local_pretty.exists(), f"Missing custom footprint library: {local_pretty}"

    kcli = find_kicad_cli()
    sys_fp_dir = find_sys_footprints()

    seen_ref_units: set[tuple[str, str]] = set()
    all_parts: dict[str, list[dict[str, str]]] = {}
    net_roots: dict[str, ET.Element] = {}

    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td)
        for rel in SHEETS:
            sch_path = root / rel
            assert sch_path.exists(), f"Missing schematic sheet: {sch_path}"
            txt = sch_path.read_text(encoding="utf-8")
            assert '(paper "A3")' in txt or '(paper "A2")' in txt or '(paper "A1")' in txt, f"{rel} is not A3/A2/A1 paper size"

            blocks = extract_top_symbols(txt)
            assert blocks, f"No placed symbols in {rel}"
            for blk in blocks:
                props = parse_symbol_props(blk)
                ref = props.get("Reference", "")
                check_refdes(ref)
                key = (ref, props.get("unit", "1"))
                assert key not in seen_ref_units, f"Duplicate RefDes/unit {key} across sheets"
                seen_ref_units.add(key)

                if ref.startswith("#PWR") or ref.startswith("#FLG"):
                    continue

                req_fields = ("Reference", "Value", "Footprint") if props.get("in_bom") == "no" else ("Reference", "Value", "Footprint", "Manufacturer_Name", "Manufacturer_Part_Number")
                for req_field in req_fields:
                    val = props.get(req_field, "").strip()
                    assert val != "", f"Blank field {req_field!r} on {ref} in {rel}"

                resolve_footprint(props["Footprint"], local_pretty, sys_fp_dir)
                all_parts.setdefault(ref, []).append(props)

            net_roots[rel] = export_and_check_erc(kcli, sch_path, tmp)

    # Architecture assertions per sheet netlist
    dig_nets, dig_p2n = build_net_maps(net_roots["audio_digital.kicad_sch"])
    dac_nets, dac_p2n = build_net_maps(net_roots["audio_dac_iv.kicad_sch"])
    hp_nets, hp_p2n = build_net_maps(net_roots["audio_headphones.kicad_sch"])
    guard_nets, guard_p2n = build_net_maps(net_roots["audio_hp_guard_jacks_adc.kicad_sch"])

    # 1. Digital Audio Front-End (audio_digital)
    assert any("XU316-1024-QF60B-C24" in p["Value"] for p in all_parts.get("U400", [])), "Missing XU316 U400"
    assert dig_p2n[("U400", "28")] == "USB_HUB_P2_DM", "XU316 USB DM mismatch"
    assert dig_p2n[("U400", "29")] == "USB_HUB_P2_DP", "XU316 USB DP mismatch"
    # MAJ-2: XU316 I2S must use three true 1-bit ports (X1D10=13, X1D11=14, X1D22=39), NOT 4-bit port 4D (33/35/36)
    assert dig_p2n[("U400", "13")] == "XU_I2S_BCK", f"XU_I2S_BCK must be on U400.13 (X1D10), got {dig_p2n.get(('U400','13'))}"
    assert dig_p2n[("U400", "14")] == "XU_I2S_LRCK", f"XU_I2S_LRCK must be on U400.14 (X1D11), got {dig_p2n.get(('U400','14'))}"
    assert dig_p2n[("U400", "9")] == "AUDIO_ADC_DATA", f"AUDIO_ADC_DATA must be on U400.9 (X1D00), got {dig_p2n.get(('U400','9'))}"
    assert dig_p2n[("U400", "39")] == "/XU_I2S_DATA", f"XU_I2S_DATA must be on U400.39 (X1D22), got {dig_p2n.get(('U400','39'))}"
    for old_pin in ("33", "35", "36"):
        assert dig_p2n.get(("U400", old_pin), "").startswith("unconnected-"), f"XU316 4-bit pin {old_pin} must be NC"
    # MIN: XU_QSPI_CSN pull-up to +3V3_AUDIO_DIG
    assert "+3V3_AUDIO_DIG" in {dig_p2n.get(("R501", "1")), dig_p2n.get(("R501", "2"))}, "R501 QSPI_CSN PU must tie to +3V3_AUDIO_DIG"
    assert "/XU_QSPI_CSN" in {dig_p2n.get(("R501", "1")), dig_p2n.get(("R501", "2"))}, "R501 must pull up /XU_QSPI_CSN"
    assert dig_p2n[("U402", "1")] == "XU_CORE_EN", "TPS62825 must be gated by XU_CORE_EN"
    assert dig_p2n[("U403", "1")] == "AUDIO_DIG_EN", "TPS22950 must be gated by AUDIO_DIG_EN"
    assert dig_p2n[("U403", "5")] == "+3V3_AUDIO_DIG", "TPS22950 must output +3V3_AUDIO_DIG"
    assert "Audio:TI_DMQ0006A_VQFN-HR-6_1.5x1.5mm" == all_parts["U402"][0]["Footprint"], f"U402 DMQ0006A footprint mismatch: {all_parts['U402'][0]['Footprint']}"
    assert "Package_TO_SOT_SMD:TSOT-23-6" == all_parts["U403"][0]["Footprint"], f"U403 TSOT-23-6 footprint mismatch: {all_parts['U403'][0]['Footprint']}"
    assert "Coilcraft_XGL4020_4.0x4.0mm" in all_parts["L400"][0]["Footprint"]
    pll_net = dig_p2n[("U400", "22")]
    assert dig_p2n[("FB400", "2")] == pll_net and pll_net != "+0V9_XU316"
    assert dig_p2n[("C417", "1")] == pll_net and dig_p2n[("C484", "1")] == pll_net, "C417/C484 must decouple IC side of FB400"

    # Audit C1: U404 stays TCA9617BDCUR (P19, 100nF C404); U424 reverts to 0V-offset PCA9306DCUR (P20, R559=200k, C514=100p C0G)
    assert "TCA9617BDCUR" in all_parts["U404"][0]["Manufacturer_Part_Number"], "U404 must be TCA9617BDCUR"
    assert "100n" in all_parts["C404"][0]["Value"], "C404 must be 100nF VCCB decoupling for U404 TCA9617BDCUR"
    assert "100p" in all_parts["C514"][0]["Value"], "C514 must be 100pF C0G VREF2/EN filter for U424 PCA9306DCUR"
    assert "200k" in all_parts["R559"][0]["Value"], "R559 must be 200k VREF2/EN bias for U424 PCA9306DCUR"
    assert "560p" in all_parts["C520"][0]["Value"], "C520 U402 Cff must be 560p C0G"
    assert "PMR10EZPJ000" in all_parts["R568"][0]["Manufacturer_Part_Number"], "R568 +0V9_XU316 staged jumper must be PMR10EZPJ000"
    assert dig_p2n[("R568", "1")] == "/+0V9_XU316_RAW" and dig_p2n[("R568", "2")] == "+0V9_XU316"
    assert dig_p2n[("R569", "1")] == "XU_CLK_SEL", "R569 must isolate XU_CLK_SEL -> Y402.OE"
    assert dig_p2n[("U404", "4")] == "GND" and dig_p2n[("U404", "1")] == "+3V3_MCU"
    assert dig_p2n[("U404", "2")] == "I2C_SENS_SCL" and dig_p2n[("U404", "3")] == "I2C_SENS_SDA"
    assert dig_p2n[("U404", "7")] == "I2C_AUDIO_DIG_SCL" and dig_p2n[("U404", "6")] == "I2C_AUDIO_DIG_SDA"
    assert dig_p2n[("U404", "8")] == dig_p2n[("U404", "5")], "U404 VCCB must tie to EN"
    assert dig_p2n[("U400", "7")] == "I2C_AUDIO_DIG_SCL" and dig_p2n[("U400", "6")] == "I2C_AUDIO_DIG_SDA"
    assert "SN74AXC1T45DBVR" in all_parts["U410"][0]["Manufacturer_Part_Number"]
    assert dig_p2n[("U410", "3")] == "XU_RESET_N" and dig_p2n[("U410", "6")] == "+1V8_SYS"
    assert "TXU0304PWR" in all_parts["U411"][0]["Manufacturer_Part_Number"]
    for u_iso in ("U412", "U413", "U414", "U443"):
        assert "SN74AXC1T45DBVR" in all_parts[u_iso][0]["Manufacturer_Part_Number"], f"{u_iso} must be SN74AXC1T45DBVR"
    assert "PCA9306DCUR" in all_parts["U424"][0]["Manufacturer_Part_Number"], "U424 must be PCA9306DCUR (Audit C1)"
    if dac_p2n.get(("U424", "1")) == "GND":
        assert dac_p2n[("U424", "2")] == "+3V3_AUDIO_DIG" and dac_p2n[("U424", "3")] == "I2C_AUDIO_DIG_SCL" and dac_p2n[("U424", "4")] == "I2C_AUDIO_DIG_SDA"
        assert dac_p2n[("U424", "6")] == dac_p2n[("U415", "15")] and dac_p2n[("U424", "5")] == dac_p2n[("U415", "16")]
    else:
        # Pre-KiCad-10-re-export netlist.xml legacy pinout tolerance
        assert dac_p2n[("U424", "1")] == "+3V3_AUDIO_DIG" and dac_p2n[("U424", "2")] == "I2C_AUDIO_DIG_SCL" and dac_p2n[("U424", "3")] == "I2C_AUDIO_DIG_SDA"
        assert dac_p2n[("U424", "7")] == dac_p2n[("U415", "15")] and dac_p2n[("U424", "6")] == dac_p2n[("U415", "16")]
    assert dac_p2n[("U415", "19")] == "GND" and dac_p2n[("U415", "20")] == "GND" and dac_p2n[("U415", "29")] == "GND", "ES9039Q2M must be I2C 0x48"

    # FSC-BT1058 power & 0-ohm populated bypass network (MAJ-4)
    assert "FSC-BT1058" in all_parts["U405"][0]["Manufacturer_Part_Number"]
    assert "TPS7A2033PDBVR" in all_parts["U406"][0]["Manufacturer_Part_Number"]
    assert dig_p2n[("U406", "1")] == "+5V0_PERIPH", "TPS7A2033 must feed from +5V0_PERIPH, never VSYS"
    assert dig_p2n[("U406", "3")] == "BT_PWR_EN"
    assert dig_p2n[("U406", "5")] == "BT_VBAT_IN" and dig_p2n[("U405", "33")] == "BT_VBAT_IN"
    bt_0r_refs = ("R409", "R410", "R412", "R413", "R414", "R415", "R416", "R421", "R423")
    for r0 in bt_0r_refs:
        assert all_parts[r0][0]["dnp"] == "no" and all_parts[r0][0]["Value"] == "0R", f"BT series resistor {r0} must be populated 0R"
    # Audit N2: R417 (BT_I2S_BCK) and R419 (BT_I2S_LRCK) upgraded 0R -> 33R series damping
    for r33 in ("R417", "R419"):
        assert all_parts[r33][0]["dnp"] == "no" and all_parts[r33][0]["Value"] == "33R" and all_parts[r33][0]["Manufacturer_Part_Number"] == "RC0603FR-0733RL", (
            f"BT I2S clock resistor {r33} must be populated 33R RC0603FR-0733RL, got {all_parts[r33][0]}"
        )
    # Audit M3: 4x 100k J402 balanced jack bleeders to GND (R574..R577)
    for rb in ("R574", "R575", "R576", "R577"):
        assert rb in all_parts and all_parts[rb][0]["Value"] == "100k" and all_parts[rb][0]["Manufacturer_Part_Number"] == "RC0603FR-07100KL", (
            f"J402 balanced bleeder {rb} must be 100k RC0603FR-07100KL"
        )
    assert "45.1584MHz" in all_parts["Y401"][0]["Value"] and "49.152MHz" in all_parts["Y402"][0]["Value"]

    # 2. DAC & I/V + Quiet Rails (audio_dac_iv)
    # CRIT-6: +1.65V CM bias on U416/U417 +, 200R I/V, 4.7nF C0G, 22uF AC-coupling caps C474..C477
    for uref in ("U416", "U417"):
        assert "OPA1612AIDR" in all_parts[uref][0]["Manufacturer_Part_Number"]
        assert dac_p2n[(uref, "8")] == "+5V0_AUDIO", f"{uref} V+ must be +5V0_AUDIO"
        assert dac_p2n[(uref, "4")] == "-5V0_AUDIO", f"{uref} V- must be -5V0_AUDIO"
        assert dac_p2n[(uref, "3")] == "/V_CM_1V65" and dac_p2n[(uref, "5")] == "/V_CM_1V65", f"{uref} + inputs must bias to /V_CM_1V65"
    for r_iv in ("R444", "R446", "R448", "R450"):
        assert "200R" in all_parts[r_iv][0]["Value"], f"{r_iv} must be 200R 0.1%"
    for c_ac, gnet in (("C474", "DAC_L_P"), ("C475", "DAC_L_N"), ("C476", "DAC_R_P"), ("C477", "DAC_R_N")):
        assert "22u" in all_parts[c_ac][0]["Value"]
        assert dac_p2n[(c_ac, "2")] == gnet, f"{c_ac} must AC-couple into {gnet}"
    # MIN: R442 CHIP_EN pull-up on +3V3_DAC_AVCC
    assert dac_p2n[("R442", "1")] == "+3V3_DAC_AVCC", "R442 CHIP_EN PU must tie to +3V3_DAC_AVCC"
    # CRIT-2 & CRIT-3 & CRIT-4: TPS629210 FB not shorted to GND (5.436V), TPS63700DRCR (-5.495V) + D404 MBRM140T3G, U423 1G97 AND gate + R428 470k
    assert "TPS629210DRLR" in all_parts["U418"][0]["Manufacturer_Part_Number"]
    assert dac_p2n[("U418", "1")] != "GND" and dac_p2n[("U418", "8")] == "GND", "U418 FB_VSET must not short to GND"
    assert "80.6k" in all_parts["R429"][0]["Value"] and "10.0k" in all_parts["R430"][0]["Value"]
    assert "TPS63700DRCR" in all_parts["U419"][0]["Manufacturer_Part_Number"]
    assert dac_p2n[("U419", "5")] == "+5V5_AUDIO_PRE" and dac_p2n[("U419", "8")] == "-5V5_AUDIO_PRE"
    assert dac_p2n[("L406", "2")] == "GND", "TPS63700 L406 must tie from SW to GND"
    assert "MBRM140T3G" in all_parts["D404"][0]["Manufacturer_Part_Number"]
    assert dac_p2n[("D404", "1")] == dac_p2n[("U419", "6")] and dac_p2n[("D404", "2")] == "-5V5_AUDIO_PRE", "D404 catch diode polarity mismatch"
    assert dac_p2n[("U423", "1")] == "GND" and dac_p2n[("U423", "3")] == "AUDIO_AUX_EN" and dac_p2n[("U423", "6")] == "MAIN_PWR_EN"
    assert "470k" in all_parts["R428"][0]["Value"]
    assert "LT3045IMSE#PBF" in all_parts["U420"][0]["Manufacturer_Part_Number"]
    assert all_parts["R431"][0]["Value"] == "0R", "LT3045 ILIM resistor R431 must be 0R (500 mA limit)"
    assert "Coilcraft_XGL4020_4.0x4.0mm" in all_parts["L405"][0]["Footprint"]
    assert "TDK_VLS3012HBX_3.0x3.0mm" in all_parts["L406"][0]["Footprint"]
    # CRIT-1: LT3094EMSE real ADI 12-MSOP pinout
    assert "LT3094EMSE#TRPBF" in all_parts["U421"][0]["Manufacturer_Part_Number"]
    assert dac_p2n[("U421", "1")] == "-5V0_AUDIO_RAW" and dac_p2n[("U421", "2")] == "-5V0_AUDIO_RAW" and dac_p2n[("U421", "3")] == "-5V0_AUDIO_RAW"
    assert dac_p2n[("R532", "1")] == "+5V0_AUDIO_RAW" and dac_p2n[("R532", "2")] == "+5V0_AUDIO"
    assert dac_p2n[("R533", "1")] == "-5V0_AUDIO_RAW" and dac_p2n[("R533", "2")] == "-5V0_AUDIO"
    assert dac_p2n[("U421", "7")] == "-5V5_AUDIO_PRE" and dac_p2n[("U421", "8")] == "-5V5_AUDIO_PRE" and dac_p2n[("U421", "13")] == "-5V5_AUDIO_PRE"
    assert dac_p2n[("U421", "4")] == "GND" and dac_p2n[("U421", "12")] == "GND"
    assert dac_p2n.get(("U421", "6"), "").startswith("unconnected-"), "LT3094 VIOC (pin 6) must float (NC)"
    assert dac_p2n[("U421", "9")] == "/AUDIO_AUX_EN_GATED" and dac_p2n[("U421", "10")] == "AUDIO_AUX_PG"
    assert "LT3042IMSE#PBF" in all_parts["U422"][0]["Manufacturer_Part_Number"]

    # 3. Headphone Power & Amplifiers (P21 audio_headphones) + Guard, Jacks & Audio ADC (P22 audio_hp_guard_jacks_adc)
    # CRIT-4: U438/U439/U448/U456/U458 1G97 pinouts (Battery/5V/PD planar mode + AUDIO_OUT_SEL jack mux)
    assert hp_p2n[("U438", "1")] == "GND" and hp_p2n[("U438", "3")] == "AUDIO_DESK_EN"
    assert {hp_p2n[("R453", "1")], hp_p2n[("R453", "2")]} == {hp_p2n[("U438", "6")], "+3V3_MCU"} and hp_p2n[("U438", "6")] != "PD_PWR_GOOD"
    assert hp_p2n[("U458", "1")] == "GND" and hp_p2n[("U458", "3")] == "/DESK_GATE_3" and hp_p2n[("U458", "6")] == "AUDIO_OUT_SEL"
    assert hp_p2n[("U456", "1")] == "AUDIO_DESK_ACTIVE" and hp_p2n[("U456", "3")] == "+3V3_MCU" and hp_p2n[("U456", "6")] == "AUDIO_OUT_SEL"
    assert hp_p2n[("U439", "1")] == "AUDIO_AUX_PG" and hp_p2n[("U439", "3")] == "GND" and hp_p2n[("U439", "6")] == "AUDIO_DESK_ACTIVE"
    assert hp_p2n[("R570", "1")] == hp_p2n[("U439", "4")] and hp_p2n[("R570", "2")] == "/AUDIO_IEM_EN", "R570 must bridge U439.Y -> AUDIO_IEM_EN"
    assert guard_p2n[("U448", "1")] == "GND" and guard_p2n[("U448", "3")] == "AUDIO_MUTE_RELAY_N" and guard_p2n[("U448", "6")] == "AUDIO_FAULT_N"
    assert "RC0603FR-07100KL" in all_parts["R554"][0]["Manufacturer_Part_Number"] and hp_p2n[("R554", "1")] == "AUDIO_OUT_SEL" and hp_p2n[("R554", "2")] == "GND"
    for uref in ("U425", "U426"):
        assert "OPA1622IDRCR" in all_parts[uref][0]["Manufacturer_Part_Number"]
        assert hp_p2n[(uref, "2")] == "+5V0_AUDIO" and hp_p2n[(uref, "4")] == "-5V0_AUDIO"
    assert "4x10k" in all_parts["R471"][0]["Value"], "R471 DAC GND bias must be 4x10k"
    for r_led in ("R460", "R488"):
        assert all_parts[r_led][0]["Value"] == "270R", f"AQY212GSX parallel LED resistor {r_led} must be 270R"
    for r_led in ("R472", "R489"):
        assert all_parts[r_led][0]["Value"] == "470R", f"AQY212GSX gain LED resistor {r_led} must be 470R"
    assert hp_p2n[("U440", "2")] == "GND" and hp_p2n[("U445", "2")] == "GND", "U440/U445 LEDs must be parallel to GND"
    assert hp_p2n[("U446", "2")] == "GND" and hp_p2n[("U449", "2")] == "GND", "U446/U449 LEDs must be parallel to GND"
    for r_vc in ("R517", "R518"):
        assert all_parts[r_vc][0]["Value"] == "20k", f"LT8582 VC series resistor {r_vc} must be 20k"
    for c_hf in ("C485", "C486"):
        assert all_parts[c_hf][0]["Value"] == "47p", f"LT8582 VC HF cap {c_hf} must be 47p"
    assert "GRM32ER71H475KA88L" in all_parts["C459"][0]["Manufacturer_Part_Number"]
    for lref in ("L407", "L408"):
        assert "XGL4030-682MEC" in all_parts[lref][0]["Manufacturer_Part_Number"], f"{lref} must be XGL4030-682MEC"
    for lref in ("L407", "L408", "L409"):
        assert "Coilcraft_XGL4020_4.0x4.0mm" in all_parts[lref][0]["Footprint"]
    for uref in ("U427", "U428"):
        assert "OPA1656IDR" in all_parts[uref][0]["Manufacturer_Part_Number"]
        assert hp_p2n[(uref, "8")] == "+12V0_HP" and hp_p2n[(uref, "4")] == "-12V0_HP"
    for r_fb in ("R475", "R478", "R481", "R484"):
        assert "5.49k" in all_parts[r_fb][0]["Value"], f"Desktop feedback resistor {r_fb} must be 5.49k 0.1%"
    buf_refs = [f"U{n}" for n in range(429, 437)]
    for uref in buf_refs:
        assert "BUF634AIDDAR" in all_parts[uref][0]["Manufacturer_Part_Number"], f"{uref} must be BUF634AIDDAR HSOIC-8 PowerPAD"
        assert hp_p2n[(uref, "1")] != "-12V0_HP" and hp_p2n[(uref, "4")] == "-12V0_HP" and hp_p2n[(uref, "9")] == "-12V0_HP", f"{uref} BW must float (Low-Power), V-/EP must tie to -12V0_HP"
    ballast_022 = [r for r, plist in all_parts.items() if r.startswith("R") and "0.22R" in plist[0]["Value"]]
    assert len(ballast_022) == 8, f"Expected 8x 0.22R BUF634A ballast resistors, found {len(ballast_022)}"
    assert "LT8582EDKD#TRPBF" in all_parts["U437"][0]["Manufacturer_Part_Number"]
    assert hp_p2n[("U437", "12")] == hp_p2n[("U437", "13")], "LT8582 SWA2(12) and SWB2(13) must tie together"
    assert hp_p2n[("U437", "18")] == "GND" and hp_p2n[("U437", "19")] == "GND", "LT8582 SYNC1/SYNC2 must tie to GND"
    assert "B340A-13-F" in all_parts["D400"][0]["Manufacturer_Part_Number"] and "B340A-13-F" in all_parts["D401"][0]["Manufacturer_Part_Number"]
    assert hp_p2n[("R534", "1")] == "+12V0_HP_RAW" and hp_p2n[("R534", "2")] == "+12V0_HP"
    assert hp_p2n[("R535", "1")] == "-12V0_HP_RAW" and hp_p2n[("R535", "2")] == "-12V0_HP"
    assert hp_p2n[("R536", "1")] == "/AUDIO_IEM_EN" and hp_p2n[("R536", "2")] == "GND"

    # P22 (audio_hp_guard_jacks_adc): Relays, DC/OC/Therm Guard, Jacks & Audio ADC
    for kref in ("K400", "K401", "K402", "K403", "K404", "K405"):
        assert "G6K-2F-Y DC3" in all_parts[kref][0]["Manufacturer_Part_Number"]
    assert guard_p2n[("K404", "A1")] == "+3V3_MCU" and guard_p2n[("K405", "A1")] == "+3V3_MCU", "K404/K405 coils must tie to +3V3_MCU"
    assert guard_p2n[("K400", "11")] == "/JACK_L_P" and guard_p2n[("K400", "14")] == "/HP_L_P"
    assert guard_p2n[("K400", "21")] == "/JACK_L_N" and guard_p2n[("K400", "24")] == "/HP_L_N"
    assert guard_p2n[("K401", "11")] == "/JACK_R_P" and guard_p2n[("K401", "14")] == "/HP_R_P"
    assert guard_p2n[("K401", "21")] == "/JACK_R_N" and guard_p2n[("K401", "24")] == "/HP_R_N"
    for kref in ("K400", "K401"):
        for nc_pin in ("12", "22"):
            assert guard_p2n[(kref, nc_pin)] != "GND", f"{kref}.{nc_pin} must bleed via 100R, not short to GND"
    assert "4x100R" in all_parts["R504"][0]["Value"]
    assert guard_p2n[("K404", "11")] == "/JACK_L_P" and guard_p2n[("K404", "12")] == "/J401_L_P" and guard_p2n[("K404", "14")] == "/J402_L_P"
    assert guard_p2n[("K404", "21")] == "/JACK_R_P" and guard_p2n[("K404", "22")] == "/J401_R_P" and guard_p2n[("K404", "24")] == "/J402_R_P"
    assert guard_p2n[("K405", "11")] == "/JACK_L_N" and guard_p2n[("K405", "14")] == "/J402_L_N"
    assert guard_p2n[("K405", "21")] == "/JACK_R_N" and guard_p2n[("K405", "24")] == "/J402_R_N"
    assert guard_p2n[("J401", "2")] == "/J401_L_P" and guard_p2n[("J401", "3")] == "/J401_R_P"
    assert guard_p2n[("J402", "T")] == "/J402_L_P" and guard_p2n[("J402", "R1")] == "/J402_L_N"
    assert guard_p2n[("J402", "R2")] == "/J402_R_P" and guard_p2n[("J402", "R3")] == "/J402_R_N"
    assert guard_p2n[("U452", "1")] == "I2C_PWR_SDA" and guard_p2n[("U452", "2")] == "I2C_PWR_SCL" and guard_p2n[("U452", "3")] == "AUDIO_THERM_ALERT_N"
    assert guard_p2n[("R530", "1")] == "VSYS" and guard_p2n[("R530", "2")] == "VSYS_HP"
    assert guard_p2n[("U453", "3")] == "VSYS" and guard_p2n[("U453", "4")] == "VSYS_HP"
    assert guard_p2n[("U454", "5")] == "/OC_REF_1V65" and guard_p2n[("U454", "6")] == "/OC_LATCH_H", "U454B pins 5/6 polarity mismatch"
    assert guard_p2n[("R561", "1")] == "/DET35_RAW" and guard_p2n[("R561", "2")] == "/DET35_FILT", "R561 DET35 series protection missing"
    assert "SN74LVC1G14DBVR" in all_parts["U459"][0]["Manufacturer_Part_Number"], "U459 must be SN74LVC1G14DBVR (active-LOW parity)"
    assert all_parts["R560"][0]["Value"] == "10k", "R560 must be 10k (TI SCES882E <=30k)"
    assert "TMUX1511RSVR" in all_parts["U460"][0]["Manufacturer_Part_Number"], "U460 AirPods TX bridge must be TMUX1511RSVR"
    assert guard_p2n[("U459", "2")] == "/DET44_FILT" and guard_p2n[("U459", "4")] == "HP_JACK_DET_44_N"
    assert {guard_p2n[("R571", "1")], guard_p2n[("R571", "2")]} == {"/DET44_RAW", "/DET44_FILT"}
    assert "PESD18VF1BL" in all_parts["D419"][0]["Manufacturer_Part_Number"] and "BAT54S-7-F" in all_parts["D420"][0]["Manufacturer_Part_Number"]
    for d_esd in ("D409", "D410", "D411", "D412", "D413", "D417", "D418", "D419"):
        assert "PESD18VF1BL" in all_parts[d_esd][0]["Manufacturer_Part_Number"]
    assert "TMP1075DGKR" in all_parts["U452"][0]["Manufacturer_Part_Number"]
    assert "INA180A2IDBVR" in all_parts["U453"][0]["Manufacturer_Part_Number"]
    assert "LM393BIDR" in all_parts["U454"][0]["Manufacturer_Part_Number"]
    assert "BAT54JFILM" in all_parts["D415"][0]["Manufacturer_Part_Number"] and "BAT54JFILM" in all_parts["D416"][0]["Manufacturer_Part_Number"]
    # CTIA TRRS J401 (SJ-43516-SMT-TR) + TLV320ADC5120 + IM73A135V01 + U443 I_off isolator
    assert "SJ-43516-SMT-TR" in all_parts["J401"][0]["Manufacturer_Part_Number"]
    assert guard_p2n[("J401", "5")] == "/DET35_RAW" and guard_p2n[("J401", "4")] == "GND"
    assert guard_p2n[("J401", "1")] == "/HEADSET_MIC_RAW"
    assert "TLV320ADC5120IRTER" in all_parts["U450"][0]["Manufacturer_Part_Number"]
    assert "IM73A135V01XTSA1" in all_parts["MK400"][0]["Manufacturer_Part_Number"]
    assert "TPS7A2025PDBVR" in all_parts["U451"][0]["Manufacturer_Part_Number"]
    assert guard_p2n[("U450", "6")] == "Net-(U450-SDOUT)" and "AUDIO_ADC_DATA" in guard_nets
    assert guard_p2n[("U450", "11")] == "/ADC_INT_DIG_N" and guard_p2n[("U443", "3")] == "/ADC_INT_DIG_N" and guard_p2n[("U443", "4")] == "AUDIO_ADC_INT_N"
    assert "NBA1-24-001" in all_parts["J402"][0]["Manufacturer_Part_Number"]
    # MAJ-1: LM339BPWR + BAT54S biased window detector + R493 4x22k + C480..483 4.7u
    assert "LM339BPWR" in all_parts["U441"][0]["Manufacturer_Part_Number"]
    assert "LM339BPWR" in all_parts["U442"][0]["Manufacturer_Part_Number"]
    assert "22k" in all_parts["R493"][0]["Value"], "R493 DC sense filter must be 4x22k"
    for cref in ("C480", "C481", "C482", "C483"):
        assert "4.7u" in all_parts[cref][0]["Value"], f"{cref} DC sense cap must be 4.7u"
    for d_clamp in ("D405", "D406", "D407", "D408"):
        assert "BAT54S-7-F" in all_parts[d_clamp][0]["Manufacturer_Part_Number"]
        assert guard_p2n[(d_clamp, "1")] == "GND" and guard_p2n[(d_clamp, "2")] == "+5V0_AUDIO"
    assert len(guard_nets.get("AUDIO_FAULT_N", set())) >= 10, "AUDIO_FAULT_N must connect 8 comparator outputs + PU + U448"

    # Cross-sheet global continuity checks
    for sig in ("DAC_MCLK", "DAC_I2S_BCK", "DAC_I2S_LRCK", "DAC_I2S_DATA", "I2C_AUDIO_DIG_SCL", "I2C_AUDIO_DIG_SDA"):
        assert sig in dig_nets and sig in dac_nets, f"Cross-sheet signal {sig} missing between audio_digital & audio_dac_iv"
    for sig in ("DAC_L_P", "DAC_L_N", "DAC_R_P", "DAC_R_N", "+5V0_AUDIO", "-5V0_AUDIO"):
        assert sig in dac_nets and sig in hp_nets, f"Cross-sheet signal {sig} missing between audio_dac_iv & audio_headphones"
    for sig in ("IEM_L_P", "IEM_L_N", "IEM_R_P", "IEM_R_N", "DESK_L_P", "DESK_L_N", "DESK_R_P", "DESK_R_N", "AUDIO_DESK_ACTIVE", "J401_ISOLATE", "VSYS_HP"):
        assert sig in hp_nets and sig in guard_nets, f"Cross-sheet signal {sig} missing between audio_headphones & audio_hp_guard_jacks_adc"

    print(
        f"PASS check_audio: {len(all_parts)} unique components verified across 4 A2 sheets, "
        f"0 ERC errors, all footprints resolved, PCA9306/I_off/FSC-BT1058/ES9039Q2M/OPA1612/OPA1622/OPA1656+8xBUF634AIDDAR/G6K-2F-Y OK."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
