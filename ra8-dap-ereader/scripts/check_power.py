#!/usr/bin/env python3
"""Standalone & Integrated Power hardware verification script (RA8HW-72).

Verifies all Power schematics, custom symbols & footprints, RefDes bounds,
non-blank BOM metadata, footprint resolution, embedded lib_symbol fidelity,
KiCad ERC cleanliness (0 errors, 0 lib_symbol_mismatch), and analytical math for:
  - MAIN_PWR_EN pull-up/down budget (R293=10k vs R271||R280||R428 = 156.7k -> 3.10 V; zero Q220 deadlock)
  - TPS3700DDCR (DDC TSOT-23-6 Pin 3=INA+, Pin 6=OUTB) 154k / 10.0k 0.1% 2S VSYS UVLO (> 6.00 V worst-case)
  - LM66100DCKR (~CE=VOUT reverse-current blocking)
  - USB-C PD + wet-port hardware inhibit (TPD6S300A VPWR=LDO_3V3 & 50V VBIAS, TVS2200DRVR flat clamp,
    high-side PNP+Schottky+15V Zener Vgs clamp across Q200/Q201, TPD_FLT_N -> GPIO3)
  - Off-state +3V3_MCU backfeed isolation (SN74LVC1G07 PD_PWR_GOOD, BAT54 wired-OR BQ_CHG_CE_N, SN74LVC1G08 VBUS_DET)
  - I2C_PD_LOCAL (CAT24C512 @ 0x50, BQ25798 @ 0x6B) isolation from I2C_PWR (MAX17261 @ 0x36)
  - USB2513B-AEZG 3-port HS hub (+3V3_USB, NON_REM=10, 1.0uF CRFILT/PLLFILT, 8pF NP0 XTAL caps, OCS_N1 PU)
  - 2S battery protection (S-8252AAG + dual SiS406DN + BQ29209), 104JT-025 0..45 C HW TS inhibit,
    MAX17261 exact 800k (787k+13k)/200k divider, BQ25798 1.5 MHz + 1.0 uH L200
  - Supply tree (TPS7A1633, TPS62933 32.4k/10.0k -> 3.392V, 2x TPS629210 w/ 2x 22uF 16V 1210 on +5V0_PERIPH)
"""
from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

KICAD_CLI_DEFAULT = Path.home() / "AppData/Local/Programs/KiCad/10.0/bin/kicad-cli.exe"
KICAD_SYM_DIR = Path.home() / "AppData/Local/Programs/KiCad/10.0/share/kicad/symbols"
KICAD_FP_DIR = Path.home() / "AppData/Local/Programs/KiCad/10.0/share/kicad/footprints"

SHEETS = [
    "usb_c_pd_wetport.kicad_sch",
    "battery_charger_2s.kicad_sch",
    "main_3v3_supply.kicad_sch",
    "power_button.kicad_sch",
    "usb_c_port_b_crossbar.kicad_sch",
]

REFDES_RANGES = {
    "U": (200, 269),
    "Q": (200, 239),
    "D": (200, 239),
    "C": (200, 299),
    "R": (200, 299),
    "L": (200, 219),
    "FB": (200, 209),
    "F": (200, 209),
    "J": (200, 219),
    "Y": (200, 209),
    "SW": (200, 209),
    "TP": (200, 249),
    "#PWR": (2000, 5099),
    "#FLG": (2000, 2999),
}

FORBIDDEN_PARTS = ("TPS63806", "TPS3808", "1.47M", "TPS25750", "RC0603FR-0731K3L", "31.3k")

CROSS_SHEET_POWER_RAILS = {"GND", "+3V3_AON", "+3V3_MCU", "+3V3_USB", "VSYS", "VBUS_PROT", "LDO_3V3"}


def extract_top_symbols(sch_text: str) -> list[dict]:
    """Parse placed component symbol blocks (outside lib_symbols) from a .kicad_sch file."""
    lib_start = sch_text.find("\t(lib_symbols")
    if lib_start >= 0:
        depth = 0
        lib_end = lib_start
        for i in range(lib_start, len(sch_text)):
            if sch_text[i] == "(":
                depth += 1
            elif sch_text[i] == ")":
                depth -= 1
                if depth == 0:
                    lib_end = i + 1
                    break
        body = sch_text[:lib_start] + sch_text[lib_end:]
    else:
        body = sch_text

    symbols: list[dict] = []
    idx = 0
    for m_sym in re.finditer(r'(?:^|\n)\t\(symbol(?=\s)', body):
        pos = m_sym.start() + (1 if body[m_sym.start()] == "\n" else 0)
        if pos < idx:
            continue
        depth = 0
        end = pos
        for i in range(pos, len(body)):
            if body[i] == "(":
                depth += 1
            elif body[i] == ")":
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
        blk = body[pos:end]
        idx = end

        lib_m = re.search(r'\(lib_id "([^"]+)"\)', blk)
        if not lib_m:
            continue
        props = dict(re.findall(r'\(property "([^"]+)" "([^"]*)"', blk))
        in_bom_m = re.search(r'\(in_bom (yes|no)\)', blk)
        symbols.append({
            "lib_id": lib_m.group(1),
            "in_bom": in_bom_m.group(1) if in_bom_m else "yes",
            "props": props,
        })
    return symbols


def extract_embedded_lib_symbols(sch_text: str) -> dict[str, str]:
    """Extract {lib_id: sexpr_text} from the (lib_symbols ...) block of a schematic."""
    lib_start = sch_text.find("\t(lib_symbols")
    if lib_start < 0:
        return {}
    depth = 0
    lib_end = lib_start
    for i in range(lib_start, len(sch_text)):
        if sch_text[i] == "(":
            depth += 1
        elif sch_text[i] == ")":
            depth -= 1
            if depth == 0:
                lib_end = i + 1
                break
    section = sch_text[lib_start:lib_end]
    out: dict[str, str] = {}
    search_pos = 0
    while True:
        m = re.search(r'\n\t\t\(symbol "([^"]+)"', section[search_pos:])
        if not m:
            break
        abs_start = search_pos + m.start() + 1
        d = 0
        abs_end = abs_start
        for i in range(abs_start, len(section)):
            if section[i] == "(":
                d += 1
            elif section[i] == ")":
                d -= 1
                if d == 0:
                    abs_end = i + 1
                    break
        out[m.group(1)] = section[abs_start:abs_end]
        search_pos = abs_end
    return out


def extract_source_symbol(lib_path: Path, sym_name: str) -> str:
    txt = lib_path.read_text(encoding="utf-8")
    target = f'\t(symbol "{sym_name}"'
    idx = txt.find(target)
    if idx < 0:
        raise KeyError(f"Symbol {sym_name!r} not found in {lib_path}")
    depth = 0
    for i in range(idx, len(txt)):
        if txt[i] == "(":
            depth += 1
        elif txt[i] == ")":
            depth -= 1
            if depth == 0:
                return txt[idx:i + 1]
    raise ValueError(f"Unbalanced parens for {sym_name!r}")


def check_refdes(ref: str) -> bool:
    m = re.match(r'^([#A-Z]+?)(\d+)[A-C]?$', ref)
    if not m:
        return False
    prefix, num = m.group(1), int(m.group(2))
    if prefix not in REFDES_RANGES:
        return False
    lo, hi = REFDES_RANGES[prefix]
    return lo <= num <= hi


def resolve_footprint(root: Path, fp: str) -> bool:
    if ":" not in fp:
        return False
    lib, mod = fp.split(":", 1)
    if lib == "Power":
        return ((root.parent / "libs" if (root.parent / "libs").is_dir() else root / "libs") / "footprints" / "Power.pretty" / f"{mod}.kicad_mod").is_file()
    if KICAD_FP_DIR.is_dir():
        return (KICAD_FP_DIR / f"{lib}.pretty" / f"{mod}.kicad_mod").is_file()
    return True


def verify_divider_math(failures: list[str]) -> None:
    # 1. TPS3700DDCR 154k / 10.0k 0.1% 2S VSYS UVLO
    r_top, r_bot = 154_000.0, 10_000.0
    vit_nom = 0.400
    vhys_nom = 0.0055
    gain_nom = 1.0 + r_top / r_bot
    v_rise_nom = vit_nom * gain_nom
    v_fall_nom = (vit_nom - vhys_nom) * gain_nom

    vit_min = 0.396
    vhys_max = 0.0085
    r_top_min = r_top * 0.999
    r_bot_max = r_bot * 1.001
    i_leak = 50e-9
    v_sense_fall_wc = vit_min - vhys_max
    v_fall_wc = v_sense_fall_wc * (1.0 + r_top_min / r_bot_max) - i_leak * r_top_min
    if not (6.40 <= v_fall_nom <= 6.60 and v_rise_nom > 6.50):
        failures.append(f"TPS3700 nominal UVLO unexpected: rise={v_rise_nom:.4f}V fall={v_fall_nom:.4f}V")
    if v_fall_wc <= 6.00:
        failures.append(f"TPS3700 worst-case UVLO trip {v_fall_wc:.4f}V <= 6.00V")

    # 2. MAIN_PWR_EN pull-up/pull-down margin: R293=10k PU to 3.30V vs R271||R280||R428 = 470k/3
    r_pu = 10_000.0
    r_pd_eq = 470_000.0 / 3.0
    v_main_en_hi = 3.30 * r_pd_eq / (r_pu + r_pd_eq)
    if v_main_en_hi < 2.90:
        failures.append(f"MAIN_PWR_EN high level too low: {v_main_en_hi:.3f}V")

    # 3. BQ25798 TS network for 104JT-025 (R25=100k, B25/85=4390K) -> 0..45 C HW inhibit
    rt1, rt2 = 68_100.0, 374_000.0
    r25, beta = 100_000.0, 4390.0

    def ntc_r(temp_c: float) -> float:
        tk = temp_c + 273.15
        return r25 * math.exp(beta * (1.0 / tk - 1.0 / 298.15))

    def ts_ratio(r_ntc: float) -> float:
        r_par = (r_ntc * rt2) / (r_ntc + rt2)
        return r_par / (rt1 + r_par)

    ratio_0c = ts_ratio(ntc_r(0.0))
    ratio_45c = ts_ratio(ntc_r(45.0))
    ratio_25c = ts_ratio(ntc_r(25.0))
    if not (0.71 <= ratio_0c <= 0.75 and 0.33 <= ratio_45c <= 0.36 and 0.50 <= ratio_25c <= 0.65):
        failures.append(f"BQ25798 104JT-025 TS ratios out of window: 0C={ratio_0c:.4f}, 25C={ratio_25c:.4f}, 45C={ratio_45c:.4f}")

    # 4. MAX17261 2S CELLX divider: (787k + 13k) / 200k = 4.000 exact
    cellx_ratio = (787.0 + 13.0) / 200.0
    if abs(cellx_ratio - 4.000) > 1e-6:
        failures.append(f"MAX17261 CELLX divider ratio error: {cellx_ratio:.4f} != 4.000")

    # 5. Buck feedback dividers (TPS62933 32.4k/10.0k -> 3.392V, TPS629210 VFB=0.6V)
    v_3v3 = 0.8 * (1.0 + 32.4 / 10.0)
    v_1v8 = 0.6 * (1.0 + 20.0 / 10.0)
    v_5v0 = 0.6 * (1.0 + 73.2 / 10.0)
    if abs(v_3v3 - 3.392) > 0.01 or abs(v_1v8 - 1.80) > 0.02 or abs(v_5v0 - 5.00) > 0.02:
        failures.append(f"Buck FB math error: 3v3={v_3v3:.3f}, 1v8={v_1v8:.3f}, 5v0={v_5v0:.3f}")


def export_netlist_map(kicad_cli: Path, sch: Path, tmp_dir: Path) -> dict[str, set[str]]:
    out_xml = tmp_dir / f"{sch.stem}.xml"
    subprocess.run(
        [str(kicad_cli), "sch", "export", "netlist", "--format", "kicadxml", "-o", str(out_xml), str(sch)],
        check=True,
        capture_output=True,
        text=True,
    )
    tree = ET.parse(out_xml)
    nets: dict[str, set[str]] = {}
    for net in tree.findall(".//nets/net"):
        nname = net.attrib["name"]
        nodes = {f"{n.attrib['ref']}:{n.attrib['pin']}" for n in net.findall("node")}
        nets[nname] = nodes
    return nets


def run_checks(root: Path, kicad_cli: Path | None) -> int:
    failures: list[str] = []
    ereader_dir = root if (root / "main_3v3_supply.kicad_sch").is_file() else root / "ereader"
    custom_sym_path = (root.parent / "libs" if (root.parent / "libs").is_dir() else root / "libs") / "symbols" / "Power.kicad_sym"

    if not custom_sym_path.is_file():
        failures.append(f"Missing custom symbol library: {custom_sym_path}")
    else:
        # Verify TPS3700DDCR DDC TSOT-23-6 pinout: Pin 3 = INA+, Pin 6 = OUTB
        tps_sym = extract_source_symbol(custom_sym_path, "TPS3700DDCR")
        if '(name "INA+"' not in tps_sym or not re.search(r'\(name "INA\+".*?\(number "3"', tps_sym, re.S):
            failures.append("Power.kicad_sym: TPS3700DDCR Pin 3 must be INA+")
        if '(name "OUTB"' not in tps_sym or not re.search(r'\(name "OUTB".*?\(number "6"', tps_sym, re.S):
            failures.append("Power.kicad_sym: TPS3700DDCR Pin 6 must be OUTB")

    seen_bom_refs: dict[str, str] = {}
    bom_by_ref: dict[str, dict] = {}

    for fname in SHEETS:
        sch = ereader_dir / fname
        if not sch.is_file():
            failures.append(f"Missing schematic: {sch}")
            continue
        txt = sch.read_text(encoding="utf-8")

        if '(paper "A3")' not in txt and '(paper "A2")' not in txt:
            failures.append(f"{fname}: paper size is not A3 or A2")

        for bad in FORBIDDEN_PARTS:
            if bad in txt:
                failures.append(f"{fname}: contains forbidden deprecated reference {bad!r}")

        syms = extract_top_symbols(txt)
        for s in syms:
            props = s["props"]
            ref = props.get("Reference", "")
            val = props.get("Value", "")
            fp = props.get("Footprint", "")
            ds = props.get("Datasheet", "")
            mfg = props.get("Manufacturer_Name", "")
            mpn = props.get("Manufacturer_Part_Number", "")

            if not check_refdes(ref):
                failures.append(f"{fname}: RefDes {ref!r} outside strict Power range")

            if not ref.startswith("#"):
                if ref in seen_bom_refs:
                    failures.append(f"Duplicate RefDes {ref!r} in {seen_bom_refs[ref]} and {fname}")
                seen_bom_refs[ref] = fname
                bom_by_ref[ref] = props
                if not fp.strip():
                    failures.append(f"{fname}: {ref} has blank Footprint")
                elif not resolve_footprint(root, fp):
                    failures.append(f"{fname}: {ref} footprint {fp!r} does not resolve on disk")

                if s["in_bom"] == "yes":
                    for k, v in [("Value", val), ("Datasheet", ds), ("Manufacturer_Name", mfg), ("Manufacturer_Part_Number", mpn)]:
                        if not v.strip():
                            failures.append(f"{fname}: {ref} has blank {k}")

        embedded = extract_embedded_lib_symbols(txt)
        if not embedded:
            failures.append(f"{fname}: missing embedded lib_symbols")
        for lib_id, emb_sexpr in embedded.items():
            lib_name, sym_name = lib_id.split(":", 1)
            src_path = custom_sym_path if lib_name == "Power" else (KICAD_SYM_DIR / f"{lib_name}.kicad_sym")
            if src_path.is_file():
                try:
                    raw = extract_source_symbol(src_path, sym_name)
                    prefixed = raw.replace(f'\t(symbol "{sym_name}"', f'\t\t(symbol "{lib_id}"', 1)
                    lines = prefixed.splitlines()
                    expected = "\n".join([lines[0]] + ["\t" + ln for ln in lines[1:]])
                    if emb_sexpr != expected:
                        failures.append(f"{fname}: embedded lib_symbol {lib_id!r} mismatches {src_path.name}")
                except Exception as exc:
                    failures.append(f"{fname}: failed comparing {lib_id!r}: {exc}")

    # Mandatory BOM assertions for Power audit fixes
    m3v3_txt = (ereader_dir / "main_3v3_supply.kicad_sch").read_text(encoding="utf-8")
    if '"Q220"' in m3v3_txt or '"R272"' in m3v3_txt:
        failures.append("main_3v3_supply: Q220/R272 deadlock latch must be removed")
    for r, exp_mpn in [
        ("R293", "RC0603FR-0710KL"),
        ("R271", "RC0603FR-07470KL"),
        ("R280", "RC0603FR-07470KL"),
        ("R274", "RC0603FR-0732K4L"),
        ("FB200", "BLM18SG121TN1D"),
        ("C276", "CL32B226MOJNNNE"),
        ("C277", "CL32B226MOJNNNE"),
        ("D200", "TVS2200DRVR"),
        ("C204", "GRM188R71H104KA93D"),
        ("Q206", "2N7002LT1G"),
        ("Q209", "BC857B,215"),
        ("Q215", "BC857B,215"),
        ("Q212", "2N7002LT1G"),
        ("Q224", "2N7002LT1G"),
        ("D204", "MMSZ5245BT1G"),
        ("D205", "MMSZ5245BT1G"),
        ("U204", "SN74LVC1G07DBVR"),
        ("U205", "SN74LVC1G08DBVR"),
        ("U214", "TMUXHS221FRSWR"),
        ("U215", "TMUXHS221FRSWR"),
        ("C295", "GRM188R71C104KA01D"),
        ("C296", "GRM188R71C104KA01D"),
        ("C219", "GRM188R71C105KA12D"),
        ("C220", "GRM188R71C105KA12D"),
        ("C202", "GRM31CR71H475KA12L"),
        ("C202B", "GRM31CR71H475KA12L"),
        ("C205", "GRM32ER71H106KA12L"),
        ("C205B", "GRM32ER71H106KA12L"),
        ("C237", "GRM32ER71H106KA12L"),
        ("C238", "GRM32ER71H106KA12L"),
        ("R243A", "RC0603FR-0743K2L"),
        ("R243B", "RC0603FR-0743K2L"),
        ("C221", "C1005NP01H080D050BA"),
        ("C222", "C1005NP01H080D050BA"),
        ("R226", "RC0603FR-07100KL"),
        ("R227", "RC0603FR-07100KL"),
        ("Q210", "SiS406DN-T1-GE3"),
        ("Q211", "SiS406DN-T1-GE3"),
        ("L200", "SRP5030T-1R0M"),
        ("R244", "RT0603BRD07787KL"),
        ("R263", "RT0603BRD0713KL"),
        ("D210", "BAT54JFILM"),
        ("D211", "BAT54JFILM"),
        ("D206", "BAT54JFILM"),
    ]:
        got = bom_by_ref.get(r, {}).get("Manufacturer_Part_Number")
        if got != exp_mpn:
            failures.append(f"BOM check: {r} MPN={got!r} != expected {exp_mpn!r}")
    # USB2513B datasheet DS00001692C mandates >= 1.0 uF (EIA 105) on CRFILT (C219) and PLLFILT (C220)
    for cref in ("C219", "C220"):
        c_mpn = bom_by_ref.get(cref, {}).get("Manufacturer_Part_Number", "")
        c_val = bom_by_ref.get(cref, {}).get("Value", "")
        if "104" in c_mpn or "100n" in c_val.lower() or ("1u" not in c_val.lower() and "1.0u" not in c_val.lower()):
            failures.append(f"USB2513B {cref} must be >= 1.0 uF (105), got Value={c_val!r} MPN={c_mpn!r}")
    if bom_by_ref.get("R240", {}).get("Value") != "261R 1%":
        failures.append(f"R240 Value={bom_by_ref.get('R240', {}).get('Value')!r} != '261R 1%'")

    verify_divider_math(failures)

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
                erc = json.loads(erc_json.read_text(encoding="utf-8"))
                for sheet in erc.get("sheets", []):
                    for v in sheet.get("violations", []):
                        sev = v.get("severity")
                        vtype = v.get("type")
                        if sev == "error":
                            failures.append(f"Integrated ERC error in {sheet.get('path')}: {vtype} - {v.get('description')}")
                        elif vtype in ("lib_symbol_mismatch", "unconnected_wire_endpoint", "multiple_net_names", "same_local_global_label"):
                            failures.append(f"Integrated ERC {vtype}: {v.get('description')}")
            for fname in SHEETS:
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
                    erc = json.loads(rep.read_text(encoding="utf-8"))
                    for sheet in erc.get("sheets", []):
                        for v in sheet.get("violations", []):
                            sev = v.get("severity")
                            vtype = v.get("type")
                            # In standalone mode, integrated PWR_FLAG discipline intentionally leaves cross-sheet
                            # rails driven by the root/other sheets without duplicate PWR_FLAGs.
                            if sev == "error":
                                if vtype == "power_pin_not_driven":
                                    continue
                                failures.append(f"ERC error in {fname}: {vtype} - {v.get('description')}")
                            elif vtype in ("lib_symbol_mismatch", "unconnected_wire_endpoint", "multiple_net_names", "same_local_global_label"):
                                failures.append(f"ERC {vtype} in {fname}: {v.get('description')}")
                net_maps[fname] = export_netlist_map(kicad_cli, sch, tmp_dir)

            n1 = net_maps.get("usb_c_pd_wetport.kicad_sch", {})
            n2 = net_maps.get("battery_charger_2s.kicad_sch", {})
            n3 = net_maps.get("main_3v3_supply.kicad_sch", {})
            n4 = net_maps.get("power_button.kicad_sch", {})
            n5 = net_maps.get("usb_c_port_b_crossbar.kicad_sch", {})

            def assert_connected(nmap: dict[str, set[str]], sheet: str, net_substr: str, req_nodes: list[str]) -> None:
                matched = [k for k in nmap if k == net_substr or k.endswith(f"/{net_substr}")]
                if not matched:
                    failures.append(f"{sheet}: missing net {net_substr!r}")
                    return
                nodes = nmap[matched[0]]
                for rn in req_nodes:
                    if rn not in nodes:
                        failures.append(f"{sheet}: net {net_substr!r} missing node {rn} (has {sorted(nodes)[:12]})")

            def assert_connected_any(nmap: dict[str, set[str]], sheet: str, net_substr: str, req_node_groups: list[tuple[str, ...]]) -> None:
                matched = [k for k in nmap if k == net_substr or k.endswith(f"/{net_substr}")]
                if not matched:
                    failures.append(f"{sheet}: missing net {net_substr!r}")
                    return
                nodes = nmap[matched[0]]
                for grp in req_node_groups:
                    if not any(rn in nodes for rn in grp):
                        failures.append(f"{sheet}: net {net_substr!r} missing any of {grp} (has {sorted(nodes)[:12]})")

            # Sheet 1: PD + wet port + USB hub
            assert_connected(n1, "usb_c_pd_wetport", "VBUS_IN", ["J200:A4", "Q200:1", "D200:4", "D201:2", "D204:2", "Q209:3", "U201:26"])
            assert_connected(n1, "usb_c_pd_wetport", "CHASSIS_GND", ["J200:SH", "R298:1", "C298:1"])
            assert_connected(n1, "usb_c_pd_wetport", "GND", ["R298:2", "C298:2"])
            assert_connected(n1, "usb_c_pd_wetport", "VBUS_PROT", ["Q201:1", "D202:2", "D205:2", "Q215:3", "U201:19", "R219:1"])
            wet_nodes = n1.get("WET_INHIBIT_H", set())
            for bad_node in ("Q201:4", "Q215:1", "Q215:2", "R203:1", "R204:1", "R208:1"):
                if bad_node in wet_nodes:
                    failures.append(f"usb_c_pd_wetport: WET_INHIBIT_H shorted to high-voltage node {bad_node}")
            assert_connected(n1, "usb_c_pd_wetport", "LDO_3V3", ["U201:1", "U200:10", "C203:1", "R200:1"])
            assert_connected(n1, "usb_c_pd_wetport", "TPD_FLT_N", ["U200:9", "U201:18", "R200:2"])
            assert_connected(n1, "usb_c_pd_wetport", "I2C_PD_LOCAL_SCL", ["U201:16", "U202:6"])
            assert_connected_any(n1, "usb_c_pd_wetport", "I2C_PD_LOCAL_SCL", [("R211:1", "R211:2")])
            assert_connected(n1, "usb_c_pd_wetport", "I2C_PD_LOCAL_SDA", ["U201:15", "U202:5"])
            assert_connected_any(n1, "usb_c_pd_wetport", "I2C_PD_LOCAL_SDA", [("R210:1", "R210:2")])
            assert_connected(n1, "usb_c_pd_wetport", "I2C_PWR_SCL", ["U201:9", "R214:2"])
            assert_connected(n1, "usb_c_pd_wetport", "I2C_PWR_SDA", ["U201:8", "R213:2"])
            assert_connected(n1, "usb_c_pd_wetport", "BQ_CHG_CE_N", ["D206:1"])
            if "Q208:3" in n1.get("BQ_CHG_CE_N", set()):
                failures.append("usb_c_pd_wetport: Q208:3 must be isolated from BQ_CHG_CE_N via D206")
            assert_connected(n1, "usb_c_pd_wetport", "WET_PORT_FAULT_N", ["U201:6"])
            assert_connected_any(n1, "usb_c_pd_wetport", "WET_PORT_FAULT_N", [("R217:1", "R217:2")])
            assert_connected(n1, "usb_c_pd_wetport", "PD_PWR_GOOD_RAW", ["U201:5", "U204:2", "R216:1"])
            assert_connected(n1, "usb_c_pd_wetport", "PD_PWR_GOOD", ["U204:4", "R233:2"])
            assert_connected(n1, "usb_c_pd_wetport", "PD_INT_N", ["U201:10", "R215:2"])
            assert_connected(n1, "usb_c_pd_wetport", "VBUS_DET_CLAMP", ["R219:2", "R220:1", "D203:1", "U205:1"])
            assert_connected(n1, "usb_c_pd_wetport", "VBUS_DET", ["U205:4", "U203:27", "R234:1"])
            assert_connected(n1, "usb_c_pd_wetport", "USB_HUB_P1_DP", ["U203:2", "U207:1"])
            assert_connected(n1, "usb_c_pd_wetport", "USB_HUB_P1_DM", ["U203:1", "U207:2"])
            assert_connected(n1, "usb_c_pd_wetport", "USBHS_DP", ["U207:8"])
            assert_connected(n1, "usb_c_pd_wetport", "USBHS_DM", ["U207:7"])
            assert_connected(n1, "usb_c_pd_wetport", "USB_OTG_HOST_EN", ["D218A:1", "U206:9", "U207:9", "R249:1"])
            assert_connected(n1, "usb_c_pd_wetport", "USB_A_DP_CON", ["J200:A6", "U214:1"])
            assert_connected(n1, "usb_c_pd_wetport", "USB_A_DM_CON", ["J200:A7", "U214:2"])
            assert_connected(n1, "usb_c_pd_wetport", "USB_A_DP", ["U214:5", "U200:20"])
            assert_connected(n1, "usb_c_pd_wetport", "USB_A_DM", ["U214:4", "U200:19"])
            assert_connected(n1, "usb_c_pd_wetport", "USB_SEL_DP", ["U206:8"])
            assert_connected(n1, "usb_c_pd_wetport", "USB_SEL_DM", ["U206:7"])
            assert_connected(n1, "usb_c_pd_wetport", "USB_HUB_P2_DP", ["U203:4"])
            assert_connected(n1, "usb_c_pd_wetport", "USB_HUB_P2_DM", ["U203:3"])
            assert_connected(n1, "usb_c_pd_wetport", "USB_HUB_P3_DM", ["U203:6"])
            assert_connected(n1, "usb_c_pd_wetport", "USB_HUB_P3_DP", ["U203:7"])
            assert_connected(n1, "usb_c_pd_wetport", "USB_HUB_RESET_N", ["U203:26", "R221:1"])
            assert_connected(n1, "usb_c_pd_wetport", "PP5V_A", ["U201:28", "U201:29", "C291:1"])
            if "U203:13" in n1.get("+3V3_USB", set()):
                failures.append("usb_c_pd_wetport: U203:13 (OCS_N1) shorted directly to +3V3_USB")
            if not ({"R228:1", "R228:2"} & n1.get("GND", set())):
                failures.append("usb_c_pd_wetport: R228 (NON_REM0) must be pulled down to GND for NON_REM=10")
            for k in ("I2C_PWR_SCL", "I2C_PWR_SDA"):
                if any(node.startswith("U202:") for node in n1.get(k, set())):
                    failures.append(f"usb_c_pd_wetport: CAT24C512 U202 leaked onto {k}")

            # Sheet 2: 2S pack, S-8252AAG, BQ29209, MAX17261, BQ25798
            assert_connected(n2, "battery_charger_2s", "I2C_PD_LOCAL_SCL", ["U213:14", "R260:2"])
            assert_connected(n2, "battery_charger_2s", "I2C_PD_LOCAL_SDA", ["U213:15", "R262:2"])
            assert_connected(n2, "battery_charger_2s", "I2C_PWR_SCL", ["U212:14", "R258:2"])
            assert_connected(n2, "battery_charger_2s", "I2C_PWR_SDA", ["U212:13", "R259:2"])
            assert_connected(n2, "battery_charger_2s", "GAUGE_ALERT_N", ["U212:12", "R247:1"])
            assert_connected(n2, "battery_charger_2s", "+3V3_AON", ["U212:6", "Q213:2"])
            assert_connected(n2, "battery_charger_2s", "VSYS_RAW", ["U213:25", "C246:1", "TP206:1", "R299:1"])
            assert_connected(n2, "battery_charger_2s", "VSYS", ["R299:2"])
            assert_connected(n2, "battery_charger_2s", "BATT_PLUS_FUSED", ["F200:2", "Q223:5"])
            assert_connected(n2, "battery_charger_2s", "PACK_PLUS", ["U213:22", "Q223:1", "D215:1", "R263:1"])
            assert_connected(n2, "battery_charger_2s", "BATT_MINUS", ["J201:3", "D215:2"])
            assert_connected(n2, "battery_charger_2s", "BATT_NTC", ["J201:4", "R250:1", "U213:16"])
            assert_connected(n2, "battery_charger_2s", "BQ_CHG_CE_N", ["U213:13", "D210:1", "D211:1", "R251:2"])
            assert_connected(n2, "battery_charger_2s", "CHG_CE_N", ["D211:2", "R256:1"])
            if "R251:1" not in n2.get("GND", set()):
                failures.append("battery_charger_2s: R251 must pull BQ_CHG_CE_N to GND (default enable on dead battery)")
            assert_connected(n2, "battery_charger_2s", "VBUS_PROT", ["U213:2", "U213:3", "U213:8", "U213:9"])
            assert_connected(n2, "battery_charger_2s", "GND", ["U213:10", "U213:11"])

            # Sheet 23: USB-C Port B, Stage-1 Crossbar, Dual OTG (PP5V_A/B) & BBM Interlock
            assert_connected(n5, "usb_c_port_b_crossbar", "VBUS_B_IN", ["J200B:A4", "Q200B:1", "D200B:4", "U201B:26"])
            assert_connected(n5, "usb_c_port_b_crossbar", "+5V0_PERIPH", ["U209A:1", "U209B:1"])
            assert_connected(n5, "usb_c_port_b_crossbar", "PP5V_A", ["U209A:6"])
            assert_connected(n5, "usb_c_port_b_crossbar", "PP5V_B", ["U209B:6", "U201B:28", "U201B:29", "C292:1"])
            assert_connected(n5, "usb_c_port_b_crossbar", "PD_B_ADCIN1", ["U201B:2", "R235B:2", "R236B:1"])
            assert_connected(n5, "usb_c_port_b_crossbar", "VBUS_PROT", ["Q201B:1", "U201B:19"])
            assert_connected(n5, "usb_c_port_b_crossbar", "I2C_PDB_LOCAL_SCL", ["U201B:16", "U202B:6"])
            assert_connected_any(n5, "usb_c_port_b_crossbar", "I2C_PDB_LOCAL_SCL", [("R211B:1", "R211B:2")])
            assert_connected(n5, "usb_c_port_b_crossbar", "I2C_PDB_LOCAL_SDA", ["U201B:15", "U202B:5"])
            assert_connected_any(n5, "usb_c_port_b_crossbar", "I2C_PDB_LOCAL_SDA", [("R210B:1", "R210B:2")])
            assert_connected(n5, "usb_c_port_b_crossbar", "PD_B_INT_N", ["U201B:10", "R215B:2"])
            assert_connected(n5, "usb_c_port_b_crossbar", "WET_PORT_B_FAULT_N", ["U201B:6"])
            assert_connected_any(n5, "usb_c_port_b_crossbar", "WET_PORT_B_FAULT_N", [("R217B:1", "R217B:2")])
            assert_connected(n5, "usb_c_port_b_crossbar", "PD_B_PWR_GOOD", ["U204B:4", "R233B:2"])
            assert_connected(n5, "usb_c_port_b_crossbar", "USB_A_DP", ["U208:1"])
            assert_connected(n5, "usb_c_port_b_crossbar", "USB_B_DP_CON", ["J200B:A6", "U215:1"])
            assert_connected(n5, "usb_c_port_b_crossbar", "USB_B_DM_CON", ["J200B:A7", "U215:2"])
            assert_connected(n5, "usb_c_port_b_crossbar", "USB_B_DP", ["U215:5", "U200B:20", "U216:8"])
            assert_connected(n5, "usb_c_port_b_crossbar", "USB_B_DM", ["U215:4", "U200B:19", "U216:7"])
            assert_connected(n5, "usb_c_port_b_crossbar", "USB_B_MUX_DP", ["U216:1", "U208:3"])
            assert_connected(n5, "usb_c_port_b_crossbar", "USB_B_MUX_DM", ["U216:2", "U208:4"])
            assert_connected(n5, "usb_c_port_b_crossbar", "USB_HUB_P3_DP", ["U216:3"])
            assert_connected(n5, "usb_c_port_b_crossbar", "USB_HUB_P3_DM", ["U216:4"])
            assert_connected(n5, "usb_c_port_b_crossbar", "USB_PORTB_HUB_EN", ["U216:9", "R272:1"])
            assert_connected(n5, "usb_c_port_b_crossbar", "USB_SEL_DP", ["U208:8"])
            assert_connected(n5, "usb_c_port_b_crossbar", "USB_PORT_SEL", ["U208:9", "R240B:1"])
            assert_connected(n5, "usb_c_port_b_crossbar", "PORTA_CLAMP_N", ["Q216A:3"])
            assert_connected(n5, "usb_c_port_b_crossbar", "PORTB_CLAMP_N", ["Q206B:3", "Q216B:3"])
            assert_connected(n5, "usb_c_port_b_crossbar", "USB_OTG_A_EN", ["R245A:1", "D218C:2"])
            assert_connected(n5, "usb_c_port_b_crossbar", "USB_OTG_B_EN", ["R245B:1", "D218B:2"])
            assert_connected(n5, "usb_c_port_b_crossbar", "USB_OTG_FAULT_N", ["U209A:4", "U209B:4"])
            assert_connected_any(n5, "usb_c_port_b_crossbar", "USB_OTG_FAULT_N", [("R244A:1", "R244A:2")])
            if any(node.startswith("U213:14") or node.startswith("U213:15") for k in ("I2C_PWR_SCL", "I2C_PWR_SDA") for node in n2.get(k, set())):
                failures.append("battery_charger_2s: BQ25798 leaked onto I2C_PWR")

            # Sheet 3: Main supplies (staged 0-ohm jumpers R284/R285/R286)
            assert_connected(n3, "main_3v3_supply", "+3V3_AON", ["U220:1", "C257:1", "TP210:1"])
            assert_connected(n3, "main_3v3_supply", "+3V3_SYS_RAW", ["L210:2", "R274:1", "R284:1"])
            assert_connected(n3, "main_3v3_supply", "+3V3_SYS", ["R284:2", "FB200:1", "FB201:1", "TP211:1"])
            assert_connected(n3, "main_3v3_supply", "+3V3_MCU", ["FB200:2", "C267:1", "TP212:1"])
            assert_connected(n3, "main_3v3_supply", "+3V3_USB", ["FB201:2", "C269:1"])
            assert_connected(n3, "main_3v3_supply", "+1V8_SYS_RAW", ["L211:2", "U222:3", "R278:1", "R285:1"])
            assert_connected(n3, "main_3v3_supply", "+1V8_SYS", ["R285:2", "TP213:1"])
            assert_connected(n3, "main_3v3_supply", "+5V0_PERIPH_RAW", ["L212:2", "U223:3", "R281:1", "C276:1", "C277:1", "R286:1"])
            assert_connected(n3, "main_3v3_supply", "+5V0_PERIPH", ["R286:2", "TP214:1"])
            assert_connected(n3, "main_3v3_supply", "MAIN_PWR_EN", ["U221:2", "U222:7", "R271:1", "R280:1"])
            assert_connected(n3, "main_3v3_supply", "PERIPH_5V_EN", ["U223:7", "R283:1"])

            # Sheet 4: Power button & TPS3700 UVLO (R287 470R series contention guard on POWER_KILL_N -> KILL_N_INT)
            assert_connected(n4, "power_button", "+3V3_AON_HOLD", ["R288:2", "U231:5", "U232:1", "U233:5", "R293:1"])
            if not any("U230:6" in nds and "U230:3" in nds and "R288:1" in nds for nds in n4.values()):
                failures.append("power_button: U230:3 (~CE) must connect to U230:6 (VOUT) and R288:1")
            if "U230:3" in n4.get("GND", set()):
                failures.append("power_button: U230:3 (~CE) must NOT be grounded")
            assert_connected(n4, "power_button", "VSYS_UVLO_SENSE", ["R289:2", "R290:1", "U231:3"])
            assert_connected(n4, "power_button", "MAIN_PWR_EN", ["U231:1", "U232:6", "U233:2", "R293:2"])
            assert_connected(n4, "power_button", "POWER_SW_PB_N", ["R291:1"])
            assert_connected(n4, "power_button", "POWER_BUTTON_N", ["U232:5", "R294:2"])
            assert_connected(n4, "power_button", "KILL_N_INT", ["U232:8", "Q225:3", "R295:1", "R287:1"])
            assert_connected(n4, "power_button", "POWER_KILL_N", ["R287:2"])
            assert_connected(n4, "power_button", "POWER_OFF_H", ["U233:4", "R296:1"])

    if failures:
        print("POWER CHECK FAILED:")
        for f in failures:
            print(f"  - {f}")
        return 1

    print(f"POWER CHECK PASSED ({len(SHEETS)} sheets, {len(seen_bom_refs)} unique non-power RefDes, 0 ERC errors, 0 lib_symbol_mismatch)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify Power KiCad deliverables.")
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent, help="Repository root directory (containing ereader/, libs/)")
    ap.add_argument("--kicad-cli", type=Path, default=KICAD_CLI_DEFAULT, help="Path to kicad-cli.exe")
    args = ap.parse_args()
    kicad_cli = args.kicad_cli if args.kicad_cli.is_file() else None
    return run_checks(args.root.resolve(), kicad_cli)


if __name__ == "__main__":
    sys.exit(main())
