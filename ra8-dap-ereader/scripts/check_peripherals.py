#!/usr/bin/env python3
"""Standalone & integrated Peripherals schematic, BOM, pinout, net & ERC checker."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

KICAD_CLI_CANDIDATES = (
    Path.home() / "AppData/Local/Programs/KiCad/10.0/bin/kicad-cli.exe",
    Path(r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"),
    Path("/usr/bin/kicad-cli"),
)
KICAD_SYS_FP_CANDIDATES = (
    Path.home() / "AppData/Local/Programs/KiCad/10.0/share/kicad/footprints",
    Path(r"C:\Program Files\KiCad\10.0\share\kicad\footprints"),
    Path("/usr/share/kicad/footprints"),
)


def find_kicad_cli() -> str | None:
    env_cli = os.environ.get("KICAD_CLI")
    if env_cli and Path(env_cli).is_file():
        return env_cli
    resolved = shutil.which("kicad-cli") or shutil.which("kicad-cli.exe")
    if resolved:
        return resolved
    for cand in KICAD_CLI_CANDIDATES:
        if cand.is_file():
            return str(cand)
    return None


def find_kicad_sys_fp_dir() -> Path | None:
    env_dir = os.environ.get("KICAD10_FOOTPRINT_DIR")
    if env_dir and Path(env_dir).is_dir():
        return Path(env_dir)
    for cand in KICAD_SYS_FP_CANDIDATES:
        if cand.is_dir():
            return cand
    return None
DEFAULT_SPECS_DIR = Path(__file__).resolve().parent.parent / "specs"

SHEETS = [
    "display_epd.kicad_sch",
    "display_touch_frontlight.kicad_sch",
    "radio_esp32.kicad_sch",
    "camera.kicad_sch",
    "user_controls.kicad_sch",
    "orientation_sensor.kicad_sch",
]

REFDES_RANGES = {
    "U": (300, 349),
    "Q": (300, 319),
    "D": (300, 329),
    "C": (300, 399),
    "R": (300, 399),
    "L": (300, 319),
    "FB": (300, 309),
    "J": (300, 319),
    "SW": (300, 319),
    "TH": (300, 309),
    "TP": (300, 339),
    "#PWR": (3000, 3999),
    "#FLG": (3000, 3999),
}


def parse_sexpr_blocks(text: str, head: str) -> list[str]:
    """Extract top-level or nested balanced S-expression blocks starting with `(<head> ` or `(<head>\\n`."""
    blocks: list[str] = []
    token = f"({head}"
    i = 0
    n = len(text)
    while i < n:
        idx = text.find(token, i)
        if idx < 0:
            break
        nxt = text[idx + len(token) : idx + len(token) + 1]
        if nxt not in (" ", "\t", "\r", "\n"):
            i = idx + len(token)
            continue
        depth = 0
        in_str = False
        esc = False
        j = idx
        while j < n:
            ch = text[j]
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = not in_str
            elif not in_str:
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                    if depth == 0:
                        blocks.append(text[idx : j + 1])
                        i = j + 1
                        break
            j += 1
        else:
            break
    return blocks


def parse_prop(block: str, name: str) -> str | None:
    m = re.search(rf'\(property\s+"{re.escape(name)}"\s+"((?:\\.|[^"\\])*)"', block)
    return m.group(1) if m else None


def parse_symbols(sch_text: str) -> list[dict]:
    """Parse placed symbol instances from a KiCad schematic (skipping lib_symbols section)."""
    lib_idx = sch_text.find("(lib_symbols")
    body = sch_text
    if lib_idx >= 0:
        lib_blk = parse_sexpr_blocks(sch_text[lib_idx:], "lib_symbols")
        if lib_blk:
            body = sch_text[:lib_idx] + sch_text[lib_idx + len(lib_blk[0]) :]

    out: list[dict] = []
    for blk in parse_sexpr_blocks(body, "symbol"):
        m_lib = re.search(r'\(lib_id\s+"([^"]+)"\)', blk)
        if not m_lib:
            continue
        m_unit = re.search(r"\(unit\s+(\d+)\)", blk)
        m_at = re.search(r"\(at\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\)", blk)
        out.append(
            {
                "lib_id": m_lib.group(1),
                "unit": int(m_unit.group(1)) if m_unit else 1,
                "x": float(m_at.group(1)) if m_at else 0.0,
                "y": float(m_at.group(2)) if m_at else 0.0,
                "angle": float(m_at.group(3)) if m_at else 0.0,
                "ref": parse_prop(blk, "Reference") or "",
                "val": parse_prop(blk, "Value") or "",
                "fp": parse_prop(blk, "Footprint") or "",
                "mfr": parse_prop(blk, "Manufacturer_Name") or "",
                "mpn": parse_prop(blk, "Manufacturer_Part_Number") or "",
            }
        )
    return out


def parse_global_labels(sch_text: str) -> set[str]:
    return {
        m.group(1)
        for m in re.finditer(r'\(global_label\s+"((?:\\.|[^"\\])*)"', sch_text)
    }


def parse_local_labels(sch_text: str) -> set[str]:
    return {
        m.group(1)
        for m in re.finditer(r'\(label\s+"((?:\\.|[^"\\])*)"', sch_text)
    }


def parse_embedded_lib_symbols(sch_text: str) -> dict[str, str]:
    lib_idx = sch_text.find("(lib_symbols")
    if lib_idx < 0:
        return {}
    blocks = parse_sexpr_blocks(sch_text[lib_idx:], "lib_symbols")
    if not blocks:
        return {}
    inner = blocks[0][len("(lib_symbols") : -1]
    out: dict[str, str] = {}
    for sym in parse_sexpr_blocks(inner, "symbol"):
        m = re.match(r'\(symbol\s+"([^"]+)"', sym)
        if m:
            out[m.group(1)] = sym
    return out


def parse_custom_sym_lib(sym_path: Path) -> dict[str, str]:
    txt = sym_path.read_text(encoding="utf-8")
    out: dict[str, str] = {}
    for sym in parse_sexpr_blocks(txt, "symbol"):
        m = re.match(r'\(symbol\s+"([^"]+)"', sym)
        if m and not re.search(r"_\d+_\d+$", m.group(1)):
            out[m.group(1)] = sym
    return out


def check_footprint_exists(fp: str, local_fp_pretty: Path, sys_fp_dir: Path | None) -> bool:
    if ":" not in fp:
        return False
    lib, name = fp.split(":", 1)
    if lib == "Peripherals":
        return (local_fp_pretty / f"{name}.kicad_mod").is_file()
    local_other = local_fp_pretty.parent / f"{lib}.pretty"
    if local_other.is_dir():
        return (local_other / f"{name}.kicad_mod").is_file()
    if sys_fp_dir is not None:
        sys_pretty = sys_fp_dir / f"{lib}.pretty"
        return (sys_pretty / f"{name}.kicad_mod").is_file()
    return True


def check_refdes_range(ref: str) -> tuple[bool, str]:
    m = re.match(r"^(#PWR|#FLG|[A-Z]+)(\d+)$", ref)
    if not m:
        return False, f"Malformed RefDes {ref!r}"
    prefix, num_s = m.group(1), m.group(2)
    num = int(num_s)
    if prefix not in REFDES_RANGES:
        return False, f"Disallowed RefDes prefix {prefix!r} in {ref!r}"
    lo, hi = REFDES_RANGES[prefix]
    if not (lo <= num <= hi):
        return False, f"RefDes {ref!r} outside Peripheral range [{lo}..{hi}]"
    return True, ""


def verify_j300_ed060khe(sch_text: str, spec_mods: dict, lib_sym_txt: str, errors: list[str]) -> None:
    raw = spec_mods["modules"]["display_epd_touch_frontlight"]["display_panel"]["pinout"]
    expected = {int(k): v for k, v in raw.items()}
    assert len(expected) == 34, "Spec ED060KHE must have 34 pins"
    sym_pins = set(int(m) for m in re.findall(r'\(number\s+"(\d+)"', lib_sym_txt))
    if sym_pins != set(range(1, 35)):
        errors.append(f"FH34S-34S-0.5SH(50) symbol missing pins 1..34: {sorted(set(range(1,35)) - sym_pins)}")

    j300 = next((s for s in parse_symbols(sch_text) if s["ref"] == "J300"), None)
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
            if not re.search(rf'\(wire\s+\(pts\s+\(xy\s+{pin_x:.4f}\s+{py:.4f}\)\s+\(xy\s+{pin_x - 5.08:.4f}\s+{py:.4f}\)', sch_text):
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


def verify_j304_pcam5c(sch_text: str, spec_mods: dict, lib_sym_txt: str, errors: list[str]) -> None:
    raw = spec_mods["modules"]["rear_camera_csi2"]["pinout"]
    expected = {int(k): v for k, v in raw.items()}
    assert len(expected) == 15
    sym_pins = set(int(m) for m in re.findall(r'\(number\s+"(\d+)"', lib_sym_txt))
    if sym_pins != set(range(1, 16)):
        errors.append(f"1-1734248-5 symbol missing pins 1..15: {sorted(set(range(1,16)) - sym_pins)}")

    j304 = next((s for s in parse_symbols(sch_text) if s["ref"] == "J304"), None)
    if not j304:
        errors.append("camera.kicad_sch: missing J304 connector")
        return
    if j304["mpn"] != "1-1734248-5":
        errors.append(f"J304 MPN mismatch: {j304['mpn']}")
    jx, jy = j304["x"], j304["y"]
    pin_x = jx - 12.70
    spec_to_net = {
        "LANE0_N": "CAM_D0_N",
        "LANE0_P": "CAM_D0_P",
        "LANE1_N": "CAM_D1_N",
        "LANE1_P": "CAM_D1_P",
        "MIPI_CLK_N": "CAM_CLK_N",
        "MIPI_CLK_P": "CAM_CLK_P",
        "PWUP": "CAM_PWUP",
        "SCL": "CAM_SCL",
        "SDA": "CAM_SDA",
        "VCC3V3": "CAM_3V3",
    }
    for pin_num, spec_sig in expected.items():
        py = jy - (7 - (pin_num - 1)) * 2.54
        if spec_sig.startswith("NC"):
            if not re.search(rf'\(no_connect\s+\(at\s+{pin_x:.4f}\s+{py:.4f}\)', sch_text):
                errors.append(f"J304 pin {pin_num} ({spec_sig}) missing no_connect")
        elif spec_sig == "GND":
            if not re.search(rf'\(wire\s+\(pts\s+\(xy\s+{pin_x:.4f}\s+{py:.4f}\)', sch_text):
                errors.append(f"J304 pin {pin_num} (GND) missing wire")
        else:
            exp_net = spec_to_net[spec_sig]
            if not re.search(rf'\(xy\s+{pin_x:.4f}\s+{py:.4f}\)', sch_text):
                errors.append(f"J304 pin {pin_num} ({exp_net}) missing connection at ({pin_x:.4f}, {py:.4f})")


def parse_netlist_pin_map(xml_path: Path) -> tuple[dict[tuple[str, str], str], dict[str, set[tuple[str, str]]]]:
    """Return ((ref, pin) -> net_name, net_name -> {(ref, pin), ...}) from KiCad XML netlist."""
    tree = ET.parse(xml_path)
    root_el = tree.getroot()
    pin_to_net: dict[tuple[str, str], str] = {}
    net_to_pins: dict[str, set[tuple[str, str]]] = defaultdict(set)
    for net in root_el.findall("./nets/net"):
        nname = net.attrib.get("name", "")
        for node in net.findall("node"):
            ref = node.attrib.get("ref", "")
            pin = node.attrib.get("pin", "")
            pin_to_net[(ref, pin)] = nname
            net_to_pins[nname].add((ref, pin))
    return pin_to_net, net_to_pins


def verify_netlist_contracts(
    pin_to_net: dict[tuple[str, str], str],
    net_to_pins: dict[str, set[tuple[str, str]]],
    dtf_txt: str,
    epd_txt: str,
    errors: list[str],
) -> None:
    """Assert Peripheral audit fix contracts against the real KiCad netlist."""
    def pnet(ref: str, pin: str) -> str:
        return pin_to_net.get((ref, pin), "<UNCONNECTED>")

    def pnet_leaf(ref: str, pin: str) -> str:
        return pnet(ref, pin).rsplit("/", 1)[-1]

    # 1. U304 PCA9306DCUR: EN (pin 8) == VREF2 (pin 7), isolated from TP_PWR_EN via R317 (200k), #FLG3100 on node
    u304_vref2 = pnet("U304", "7")
    u304_en = pnet("U304", "8")
    if u304_vref2 != u304_en or u304_vref2 == "<UNCONNECTED>":
        errors.append(f"CRIT-1: U304.EN ({u304_en}) != U304.VREF2 ({u304_vref2})")
    if "TP_PWR_EN" in (u304_vref2, u304_en):
        errors.append("CRIT-1: U304.EN/VREF2 shorted directly to TP_PWR_EN instead of R317 200k node")
    vref2_pins = net_to_pins.get(u304_vref2, set())
    if not ({("U304", "7"), ("U304", "8")} <= vref2_pins and any(r == "R317" for r, _ in vref2_pins) and any(r == "C328" for r, _ in vref2_pins)):
        errors.append(f"CRIT-1: U304.VREF2==EN net {u304_vref2!r} missing expected U304:7/8 + R317 + C328 pins: {sorted(vref2_pins)}")
    if not (
        re.search(r'\(at 228\.6000 83\.8200 0\).*?"#FLG3100"', dtf_txt, re.S)
        and "(xy 228.6000 83.8200)" in dtf_txt
        and "(xy 236.2200 104.1400)" in dtf_txt
    ):
        errors.append("PWR_FLAG #FLG3100 not wired on U304.VREF2==EN node")
    r317_nets = {pnet("R317", "1"), pnet("R317", "2")}
    if r317_nets != {u304_vref2, "TP_PWR_EN"}:
        errors.append(f"CRIT-1: R317 must bridge {u304_vref2!r} <-> 'TP_PWR_EN', got {r317_nets}")

    # 2. radio_esp32 CRIT-2: R345 (RADIO_UART_TX) and R347 (RADIO_BOOT) pull-ups to +3V3_MCU
    for rref, sig in (("R345", "RADIO_UART_TX"), ("R347", "RADIO_BOOT")):
        rnets = {pnet(rref, "1"), pnet(rref, "2")}
        if rnets != {sig, "+3V3_MCU"}:
            errors.append(f"CRIT-2: {rref} must pull {sig} to +3V3_MCU (not GND), got {rnets}")

    # 3. radio_esp32 MAJ-2: U316 TS5A3166DBVR bidirectional handshake switch (DBV5: 1=NO, 2=COM, 3=GND, 4=IN, 5=V+)
    if pnet_leaf("U316", "1") != "C6_HANDSHAKE" or pnet("U316", "2") != "RADIO_HANDSHAKE":
        errors.append(f"MAJ-2: U316 TS5A3166 NO/COM mismatch: 1={pnet('U316','1')}, 2={pnet('U316','2')}")
    if pnet_leaf("U316", "4") != "RADIO_PG" or pnet("U316", "5") != "+3V3_MCU" or pnet("U316", "3") != "GND":
        errors.append(f"MAJ-2: U316 TS5A3166 IN/V+/GND mismatch: 4={pnet('U316','4')}, 5={pnet('U316','5')}, 3={pnet('U316','3')}")
    r377_nets = {pnet_leaf("R377", "1"), pnet_leaf("R377", "2")}
    if r377_nets not in ({"C6_UART_RTS", "GND"}, {"C6_UART_CTS", "GND"}):
        errors.append(f"radio_esp32 R377 must pull C6_UART_RTS (IO5/MTDI; legacy label C6_UART_CTS) to GND, got {pnet('R377','1')}/{pnet('R377','2')}")

    # 4. radio_esp32 MAJ-3: U324 SN74LVC1G07DBVR open-drain buffer between U312:4 and C6_EN
    if pnet("U324", "2") != pnet("U312", "4") or pnet_leaf("U324", "2") == "C6_EN":
        errors.append(f"MAJ-3: U324.A ({pnet('U324','2')}) must be driven by U312.Y ({pnet('U312','4')}) without bypassing RC")
    if pnet_leaf("U324", "4") != "C6_EN" or pnet("U324", "5") != "+3V3_RADIO":
        errors.append(f"MAJ-3: U324.Y={pnet('U324','4')}, VCC={pnet('U324','5')}")

    # 5. radio_esp32 MAJ-4: 470R series isolation resistors R372 (B1Y -> C6_RXD0) and R373 (B3Y -> C6_IO9_BOOT)
    if {pnet_leaf("R372", "1"), pnet_leaf("R372", "2")} != {pnet_leaf("U315", "13"), "C6_RXD0"} or pnet_leaf("U315", "13") == "C6_RXD0":
        errors.append(f"MAJ-4: R372 must isolate U315:13 ({pnet('U315','13')}) from C6_RXD0")
    if {pnet_leaf("R373", "1"), pnet_leaf("R373", "2")} != {pnet_leaf("U315", "11"), "C6_IO9_BOOT"} or pnet_leaf("U315", "11") == "C6_IO9_BOOT":
        errors.append(f"MAJ-4: R373 must isolate U315:11 ({pnet('U315','11')}) from C6_IO9_BOOT")

    # 6. display_epd MAJ-1: U323 TPS22950CDDCR -> +3V3_EPD_LOGIC gating VIN3P3, U301.VCCB, R307..R310
    if pnet("U323", "2") != "+3V3_SYS" or pnet("U323", "1") != "PERIPH_5V_EN" or pnet("U323", "5") != "+3V3_EPD_LOGIC":
        errors.append(f"MAJ-1: U323 gating mismatch: VIN={pnet('U323','2')}, ON={pnet('U323','1')}, VOUT={pnet('U323','5')}")
    for ref, pin, label in (
        ("U300", "45", "U300.VIN3P3"),
        ("R307", "1", "R307.PU"),
        ("R308", "1", "R308.PU"),
        ("R309", "1", "R309.PU"),
        ("R310", "1", "R310.PU"),
    ):
        if pnet(ref, pin) != "+3V3_EPD_LOGIC":
            errors.append(f"MAJ-1: {label} ({ref}:{pin}) on {pnet(ref, pin)!r}, expected '+3V3_EPD_LOGIC'")
    # U301 PCA9306DCUR 0V-offset I2C isolator (Audit C1 fix; avoids TCA9617B V_OLB=0.52V > TPS651851 V_IL=0.40V):
    # PCA9306 pinout: 1=GND, 2=VREF1(+3V3_MCU), 3=SCL1, 4=SDA1, 5=SDA2, 6=SCL2, 7=VREF2==8=EN (R378=200k, C375=100pF).
    # Tolerates pre-KiCad-10-re-export netlist.xml legacy pin numbers while live schematic asserts PCA9306DCUR below.
    if pnet("U301", "1") == "GND":
        u301_en = pnet("U301", "8")
        if pnet("U301", "2") != "+3V3_MCU" or pnet("U301", "7") != u301_en or u301_en == "<UNCONNECTED>":
            errors.append(f"U301 PCA9306 mismatch: GND={pnet('U301','1')}, VREF1={pnet('U301','2')}, VREF2={pnet('U301','7')}, EN={u301_en}")
        if pnet("U301", "3") != "I2C_PWR_SCL" or pnet("U301", "4") != "I2C_PWR_SDA" or pnet_leaf("U301", "5") != "EPD_I2C_SDA" or pnet_leaf("U301", "6") != "EPD_I2C_SCL":
            errors.append(f"U301 PCA9306 I2C bus mismatch: 3={pnet('U301','3')}, 4={pnet('U301','4')}, 5={pnet('U301','5')}, 6={pnet('U301','6')}")
    else:
        u301_en = pnet("U301", "5")
        if pnet("U301", "4") != "GND" or pnet("U301", "1") != "+3V3_MCU" or pnet("U301", "8") != u301_en or u301_en == "<UNCONNECTED>":
            errors.append(f"U301 netlist mismatch: GND={pnet('U301','4')}, P1={pnet('U301','1')}, P8={pnet('U301','8')}, EN={u301_en}")
        if pnet("U301", "2") != "I2C_PWR_SCL" or pnet("U301", "3") != "I2C_PWR_SDA" or pnet_leaf("U301", "6") != "EPD_I2C_SDA" or pnet_leaf("U301", "7") != "EPD_I2C_SCL":
            errors.append(f"U301 netlist I2C bus mismatch: 2={pnet('U301','2')}, 3={pnet('U301','3')}, 6={pnet('U301','6')}, 7={pnet('U301','7')}")
    if {pnet("R378", "1"), pnet("R378", "2")} != {u301_en, "+3V3_EPD_LOGIC"}:
        errors.append(f"U301 R378 must bridge {u301_en!r} <-> '+3V3_EPD_LOGIC', got {pnet('R378','1')}/{pnet('R378','2')}")
    # U325/U326 SN74AXC8T245PWR & U327 SN74AXC1T45DBVR (Ioff isolation) + R379..R387 33R damping + Q306 EPD_INT_N isolator
    for uref in ("U325", "U326"):
        if pnet(uref, "1") != "+3V3_MCU" or pnet(uref, "2") != "+3V3_MCU" or pnet(uref, "11") != "GND":
            errors.append(f"{uref} VCCA/DIR1/DIR2 mismatch (expected +3V3_MCU/+3V3_MCU/GND)")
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
        errors.append(f"Q306 EPD_INT_N isolation mismatch: G={pnet('Q306','1')} S={pnet('Q306','2')} D={pnet('Q306','3')}")
    if {pnet("R389", "1"), pnet("R389", "2")} != {"+3V3_MCU", "EPD_INT_N"}:
        errors.append("R389 100k pull-up on EPD_INT_N to +3V3_MCU missing")

    # 7. camera RC delay on U318.IN0 and CAM_3V3 supply isolation
    if pnet("U318", "5") != "CAM_3V3":
        errors.append(f"camera U318 VCC must be CAM_3V3 (anti-backpower), got {pnet('U318','5')}")
    r374_nets = {pnet("R374", "1"), pnet("R374", "2")}
    if r374_nets != {"CAM_PWR_EN", pnet("U318", "3")} or pnet("U318", "3") == "CAM_PWR_EN":
        errors.append(f"camera MIN: R374 must delay CAM_PWR_EN into U318:3 ({pnet('U318','3')}), got {r374_nets}")
    if {pnet("C367", "1"), pnet("C367", "2")} != {pnet("U318", "3"), "GND"}:
        errors.append("camera MIN: C367 must decouple U318:3 RC delay node to GND")

    # 8. user_controls: POWER_SW_PB_N has no +3V3_AON pull-up in user_controls
    if ("R359", "1") in pin_to_net or ("R359", "2") in pin_to_net:
        errors.append("user_controls: R359 must be removed to avoid cross-domain bleed on POWER_SW_PB_N")


def find_canonical_ereader(root: Path) -> Path | None:
    cand = root.parent.parent / "ra8-dap-ereader"
    if (cand / "ra8-dap-ereader_rev1.kicad_sch").is_file():
        return cand
    return None


def run_erc_and_netlist_checks(root: Path, ereader_dir: Path, errors: list[str]) -> dict[str, dict]:
    kicad_cli = find_kicad_cli()
    if kicad_cli is None:
        exports_dir = root / "exports"
        erc_json = exports_dir / "ra8-dap-ereader_rev1_erc.json"
        net_xml = exports_dir / "ra8-dap-ereader_rev1_netlist.xml"
        if (ereader_dir / "ra8-dap-ereader_rev1.kicad_sch").is_file() and erc_json.is_file() and net_xml.is_file():
            data = json.loads(erc_json.read_text(encoding="utf-8"))
            erc_errs = [v for sh in data.get("sheets", []) for v in sh.get("violations", []) if v.get("severity") == "error"]
            bad_warns = [
                v
                for sh in data.get("sheets", [])
                for v in sh.get("violations", [])
                if v.get("severity") != "error" and v.get("type") not in ("isolated_pin_label",)
            ]
            if erc_errs:
                errors.append(f"Integrated ERC errors ({len(erc_errs)}): {[e['description'] for e in erc_errs[:8]]}")
            if bad_warns:
                errors.append(f"Integrated unexpected ERC warnings ({len(bad_warns)}): {[w['type'] for w in bad_warns[:8]]}")
            pin_to_net, net_to_pins = parse_netlist_pin_map(net_xml)
            dtf_txt = (ereader_dir / "display_touch_frontlight.kicad_sch").read_text(encoding="utf-8")
            epd_txt = (ereader_dir / "display_epd.kicad_sch").read_text(encoding="utf-8")
            verify_netlist_contracts(pin_to_net, net_to_pins, dtf_txt, epd_txt, errors)
            return {"integrated_exported": {"errors": len(erc_errs), "unexpected_warnings": len(bad_warns)}}
        errors.append("kicad-cli not found and committed exports/ra8-dap-ereader_rev1_{erc.json,netlist.xml} unavailable")
        return {}

    root_sch = ereader_dir / "ra8-dap-ereader_rev1.kicad_sch"
    canon_ereader = find_canonical_ereader(root)

    # Prefer full integrated ERC + netlist verification whenever full ereader_rev1 exists
    if root_sch.is_file() or canon_ereader is not None:
        with tempfile.TemporaryDirectory() as tmpd:
            tmp = Path(tmpd)
            tmp_ereader = tmp / "ereader"
            tmp_libs = tmp / "libs"
            if root_sch.is_file():
                shutil.copytree(ereader_dir, tmp_ereader, ignore=shutil.ignore_patterns(".history", "*.lck", "exports", "docs", "images", "mechanical", "scripts", "sim", "specs", "*.kicad_pcb", "__pycache__"))
                shutil.copytree(root.parent / "libs" if (root.parent / "libs").is_dir() else root / "libs", tmp_libs)
            else:
                assert canon_ereader is not None
                shutil.copytree(canon_ereader, tmp_ereader)
                shutil.copytree(canon_ereader.parent / "libs", tmp_libs)
                # Overlay modified Peripheral sheets and custom library from root
                for f in ereader_dir.glob("*.kicad_sch"):
                    shutil.copy2(f, tmp_ereader / f.name)
                shutil.copy2(
                    (root.parent / "libs" if (root.parent / "libs").is_dir() else root / "libs") / "symbols" / "Peripherals.kicad_sym",
                    tmp_libs / "symbols" / "Peripherals.kicad_sym",
                )
                fp_src = (root.parent / "libs" if (root.parent / "libs").is_dir() else root / "libs") / "footprints" / "Peripherals.pretty"
                if fp_src.is_dir():
                    shutil.rmtree(tmp_libs / "footprints" / "Peripherals.pretty", ignore_errors=True)
                    shutil.copytree(fp_src, tmp_libs / "footprints" / "Peripherals.pretty")

            erc_json = tmp / "ra8-dap-ereader_rev1.erc.json"
            proc = subprocess.run(
                [kicad_cli, "sch", "erc", "--format", "json", "--severity-all", "-o", str(erc_json), "ra8-dap-ereader_rev1.kicad_sch"],
                cwd=str(tmp_ereader),
                capture_output=True,
                text=True,
            )
            if proc.returncode != 0 or not erc_json.is_file():
                errors.append(f"kicad-cli integrated ERC failed: {proc.stderr or proc.stdout}")
                return {}
            data = json.loads(erc_json.read_text(encoding="utf-8"))
            erc_errs = [v for sh in data.get("sheets", []) for v in sh.get("violations", []) if v.get("severity") == "error"]
            bad_warns = [
                v
                for sh in data.get("sheets", [])
                for v in sh.get("violations", [])
                if v.get("severity") != "error" and v.get("type") not in ("isolated_pin_label",)
            ]
            if erc_errs:
                errors.append(f"Integrated ERC errors ({len(erc_errs)}): {[e['description'] for e in erc_errs[:8]]}")
            if bad_warns:
                errors.append(f"Integrated unexpected ERC warnings ({len(bad_warns)}): {[w['type'] for w in bad_warns[:8]]}")

            net_xml = tmp / "ra8-dap-ereader_rev1_netlist.xml"
            proc_net = subprocess.run(
                [kicad_cli, "sch", "export", "netlist", "--format", "kicadxml", "-o", str(net_xml), "ra8-dap-ereader_rev1.kicad_sch"],
                cwd=str(tmp_ereader),
                capture_output=True,
                text=True,
            )
            if proc_net.returncode != 0 or not net_xml.is_file():
                errors.append(f"kicad-cli netlist export failed: {proc_net.stderr or proc_net.stdout}")
            else:
                pin_to_net, net_to_pins = parse_netlist_pin_map(net_xml)
                dtf_txt = (ereader_dir / "display_touch_frontlight.kicad_sch").read_text(encoding="utf-8")
                epd_txt = (ereader_dir / "display_epd.kicad_sch").read_text(encoding="utf-8")
                verify_netlist_contracts(pin_to_net, net_to_pins, dtf_txt, epd_txt, errors)

            return {"integrated": {"errors": len(erc_errs), "unexpected_warnings": len(bad_warns)}}

    results: dict[str, dict] = {}
    with tempfile.TemporaryDirectory() as tmpd:
        tmp = Path(tmpd)
        tmp_ereader = tmp / "ereader"
        shutil.copytree(ereader_dir, tmp_ereader)
        shutil.copytree(root.parent / "libs" if (root.parent / "libs").is_dir() else root / "libs", tmp / "libs")
        (tmp_ereader / "p3_check.kicad_pro").write_text('{"meta":{"filename":"p3_check.kicad_pro","version":1}}\n', encoding="utf-8")
        (tmp_ereader / "fp-lib-table").write_text(
            '(fp_lib_table\n'
            '  (version 7)\n'
            '  (lib (name "Peripherals") (type "KiCad") (uri "${KIPRJMOD}/../libs/footprints/Peripherals.pretty") (options "") (descr ""))\n'
            ')\n',
            encoding="utf-8",
        )
        for sch_name in SHEETS:
            pro_name = sch_name.replace(".kicad_sch", ".kicad_pro")
            (tmp_ereader / pro_name).write_text(
                json.dumps({"meta": {"filename": pro_name, "version": 1}}) + "\n", encoding="utf-8"
            )
            erc_json = tmp / f"{sch_name}.erc.json"
            proc = subprocess.run(
                [kicad_cli, "sch", "erc", "--format", "json", "--severity-all", "-o", str(erc_json), sch_name],
                cwd=str(tmp_ereader),
                capture_output=True,
                text=True,
            )
            if proc.returncode != 0 or not erc_json.is_file():
                errors.append(f"kicad-cli ERC failed for {sch_name}: {proc.stderr or proc.stdout}")
                continue
            data = json.loads(erc_json.read_text(encoding="utf-8"))
            viols = data.get("sheets", [{}])[0].get("violations", [])
            erc_errs = [v for v in viols if v.get("severity") == "error"]
            lib_mismatches = [v for v in viols if v.get("type") in ("lib_symbol_mismatch", "lib_symbol_issues", "footprint_link_issues")]
            other_bad_warns = [
                v
                for v in viols
                if v.get("severity") != "error"
                and v.get("type") not in ("isolated_pin_label",)
            ]
            if erc_errs:
                errors.append(f"{sch_name} ERC errors ({len(erc_errs)}): {[e['description'] for e in erc_errs]}")
            if lib_mismatches:
                errors.append(f"{sch_name} ERC lib/footprint issues: {[w['description'] for w in lib_mismatches]}")
            if other_bad_warns:
                errors.append(f"{sch_name} unexpected ERC warnings: {[w['type'] + ': ' + w['description'] for w in other_bad_warns]}")
            results[sch_name] = {
                "errors": len(erc_errs),
                "lib_or_fp_issues": len(lib_mismatches),
                "total_warnings": len(viols) - len(erc_errs),
            }
    return results


def norm_sexpr(s: str) -> str:
    return "\n".join(line.strip() for line in s.splitlines() if line.strip())


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Peripherals deliverables.")
    default_root = Path(__file__).resolve().parent.parent
    parser.add_argument("--root", type=Path, default=default_root, help="Workspace/deliverable root containing ereader/ and libs/")
    parser.add_argument("--specs", type=Path, default=None, help="Path to specs/ directory (default: <root>/specs or canonical ra8-hardware/specs)")
    args = parser.parse_args()

    root = args.root.resolve()
    ereader_dir = root if (root / "ra8-dap-ereader_rev1.kicad_sch").is_file() else root / "ereader"
    sym_path = (root.parent / "libs" if (root.parent / "libs").is_dir() else root / "libs") / "symbols" / "Peripherals.kicad_sym"
    fp_pretty = (root.parent / "libs" if (root.parent / "libs").is_dir() else root / "libs") / "footprints" / "Peripherals.pretty"
    specs_dir = (args.specs or (root / "specs" if (root / "specs").is_dir() else DEFAULT_SPECS_DIR)).resolve()
    sys_fp_dir = find_kicad_sys_fp_dir()

    errors: list[str] = []

    if not sym_path.is_file():
        errors.append(f"Missing custom symbol library: {sym_path}")
    if not fp_pretty.is_dir():
        errors.append(f"Missing custom footprint library: {fp_pretty}")
    for name in SHEETS:
        if not (ereader_dir / name).is_file():
            errors.append(f"Missing schematic sheet: {ereader_dir / name}")

    if errors:
        print(json.dumps({"pass": False, "errors": errors}, indent=2))
        return 1

    custom_syms = parse_custom_sym_lib(sym_path)
    spec_mods = json.loads((specs_dir / "specialty_modules.json").read_text(encoding="utf-8"))
    spec_pinmux = json.loads((specs_dir / "ra8p1_pinmux.json").read_text(encoding="utf-8"))

    all_refs: dict[str, set[str]] = defaultdict(set)
    sheet_texts: dict[str, str] = {}
    sheet_syms: dict[str, list[dict]] = {}
    all_globals: set[str] = set()
    bom_count = 0

    for name in SHEETS:
        txt = (ereader_dir / name).read_text(encoding="utf-8")
        sheet_texts[name] = txt
        syms = parse_symbols(txt)
        sheet_syms[name] = syms
        all_globals |= parse_global_labels(txt)
        embedded = parse_embedded_lib_symbols(txt)

        used_libs = {s["lib_id"] for s in syms}
        for lid in used_libs:
            if lid not in embedded:
                errors.append(f"{name}: lib_id {lid!r} missing from embedded (lib_symbols ...)")
            elif lid.startswith("Peripherals:"):
                sname = lid.split(":", 1)[1]
                if sname not in custom_syms:
                    errors.append(f"{name}: custom symbol {sname!r} missing in Peripherals.kicad_sym")
                elif norm_sexpr(embedded[lid]) != norm_sexpr(custom_syms[sname].replace(f'(symbol "{sname}"', f'(symbol "{lid}"', 1)):
                    errors.append(f"{name}: embedded symbol {lid!r} differs from Peripherals.kicad_sym")

        seen_units: dict[str, set[int]] = defaultdict(set)
        for s in syms:
            ref = s["ref"]
            ok, msg = check_refdes_range(ref)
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
            if s["fp"].strip() and not check_footprint_exists(s["fp"], fp_pretty, sys_fp_dir):
                errors.append(f"{name}: {ref} footprint does not resolve: {s['fp']!r}")

    # Cross-sheet RefDes uniqueness & integrated PWR_FLAG discipline
    for ref, sheets in all_refs.items():
        if len(sheets) > 1:
            errors.append(f"Duplicate RefDes {ref} across sheets: {sorted(sheets)}")
    flg_refs = {ref for ref in all_refs if ref.startswith("#FLG")}
    if flg_refs != {"#FLG3000", "#FLG3100", "#FLG3300"}:
        errors.append(f"Integrated PWR_FLAG discipline violated: expected {{#FLG3000, #FLG3100, #FLG3300}}, got {sorted(flg_refs)}")

    # Forbidden legacy Rev 0 parts & invalid inductor MPN check
    for name, txt in sheet_texts.items():
        for banned in ("IT8951", "LM3644", "SRN4018-2R2Y"):
            if banned in txt:
                errors.append(f"{name}: forbidden/invalid part {banned!r} present")

    # 1. display_epd
    epd_txt = sheet_texts["display_epd.kicad_sch"]
    epd_syms = {s["ref"]: s for s in sheet_syms["display_epd.kicad_sch"]}
    epd_mpns = {s["mpn"] for s in epd_syms.values()}
    for req in ("TPS651851RSLR", "PCA9306DCUR", "SN74AXC8T245PWR", "SN74AXC1T45DBVR", "2N7002LT1G", "RC0603FR-0733RL", "FH34SRJ-34S-0.5SH(50)", "TPS22950CDDCR", "SRN4018-2R2M", "MBR140SFT1G"):
        if req not in epd_mpns:
            errors.append(f"display_epd.kicad_sch missing required MPN {req!r}")
    if epd_syms.get("U301", {}).get("mpn") != "PCA9306DCUR":
        errors.append(f"display_epd U301 must be PCA9306DCUR (Audit C1), got {epd_syms.get('U301', {}).get('mpn')}")
    if epd_syms.get("R378", {}).get("mpn") != "RC0603FR-07200KL" or epd_syms.get("C375", {}).get("mpn") != "GRM1555C1H101JA01D":
        errors.append(f"display_epd U301 PCA9306 bias R378/C375 must be 200k/100pF, got R378={epd_syms.get('R378', {}).get('mpn')} C375={epd_syms.get('C375', {}).get('mpn')}")
    if epd_syms.get("L300", {}).get("mpn") != "SRN4018-2R2M":
        errors.append(f"display_epd L300 MPN must be SRN4018-2R2M, got {epd_syms.get('L300', {}).get('mpn')}")
    if epd_syms.get("D301", {}).get("mpn") != "MBR140SFT1G":
        errors.append(f"display_epd D301 MPN must be MBR140SFT1G (40V), got {epd_syms.get('D301', {}).get('mpn')}")
    for cref in ("C307", "C308", "C309", "C310", "C311", "C312", "C313"):
        if epd_syms.get(cref, {}).get("val") != "4.7uF/50V" or epd_syms.get(cref, {}).get("mpn") != "GRM32ER71H475KA88L":
            errors.append(f"display_epd {cref} must be 4.7uF/50V 1210 GRM32ER71H475KA88L, got {epd_syms.get(cref, {}).get('val')} / {epd_syms.get(cref, {}).get('mpn')}")
    if "0x68" not in epd_txt or "PERIPH_5V_EN" not in epd_txt or "VN_N16V" not in epd_txt or "+3V3_EPD_LOGIC" not in epd_txt:
        errors.append("display_epd.kicad_sch missing 0x68 / PERIPH_5V_EN / VN_N16V / +3V3_EPD_LOGIC contract")
    verify_j300_ed060khe(epd_txt, spec_mods, custom_syms.get("FH34S-34S-0.5SH(50)", ""), errors)

    # 2. display_touch_frontlight
    dtf_txt = sheet_texts["display_touch_frontlight.kicad_sch"]
    dtf_syms = {s["ref"]: s for s in sheet_syms["display_touch_frontlight.kicad_sch"]}
    dtf_mpns = {s["mpn"] for s in dtf_syms.values()}
    for req in ("TPS22950CDDCR", "PCA9306DCUR", "SN74AXC1T45DBVR", "TPS61165DBVR", "FH34SRJ-10S-0.5SH(50)", "FH34SRJ-6S-0.5SH(50)"):
        if req not in dtf_mpns:
            errors.append(f"display_touch_frontlight.kicad_sch missing required MPN {req!r}")
    for cref in ("C333", "C336"):
        if dtf_syms.get(cref, {}).get("mpn") != "CL21B475KAFNNNE" or "25V" not in dtf_syms.get(cref, {}).get("val", ""):
            errors.append(f"display_touch_frontlight {cref} must be 4.7uF/25V 0805 X7R CL21B475KAFNNNE")
    for cref in ("C334", "C337"):
        if dtf_syms.get(cref, {}).get("mpn") != "GRM32ER72A225KA35L" or dtf_syms.get(cref, {}).get("val") != "2.2uF/100V":
            errors.append(f"display_touch_frontlight {cref} must be 2.2uF/100V 1210 X7R GRM32ER72A225KA35L")
    if "0x24" not in dtf_txt or "TP_PWR_EN" not in dtf_txt:
        errors.append("display_touch_frontlight.kicad_sch missing PCA9306 TP_PWR_EN / 0x24 contract")
    if len([s for s in sheet_syms["display_touch_frontlight.kicad_sch"] if s["mpn"] == "TPS61165DBVR"]) != 2:
        errors.append("display_touch_frontlight.kicad_sch must have 2x TPS61165DBVR")

    # 3. radio_esp32
    rad_txt = sheet_texts["radio_esp32.kicad_sch"]
    rad_syms = {s["ref"]: s for s in sheet_syms["radio_esp32.kicad_sch"]}
    rad_mpns = {s["mpn"] for s in rad_syms.values()}
    for req in (
        "ESP32-C6-WROOM-1-N8",
        "TPS22964CYZPT",
        "TPS389001DSET",
        "SN74LVC1G97DBVR",
        "SN74LVC1G07DBVR",
        "TMUX1511RSVR",
        "TXU0304PWR",
        "TS5A3166DBVR",
        "GRPB061VWVN-RC",
    ):
        if req not in rad_mpns:
            errors.append(f"radio_esp32.kicad_sch missing required MPN {req!r}")
    if rad_syms.get("R377", {}).get("val") != "10k":
        errors.append("radio_esp32 missing 10k pull-down R377 on C6_UART_CTS")
    if rad_syms.get("U316", {}).get("mpn") != "TS5A3166DBVR":
        errors.append(f"radio_esp32 U316 must be TS5A3166DBVR, got {rad_syms.get('U316', {}).get('mpn')}")
    for rref in ("R372", "R373"):
        if rad_syms.get(rref, {}).get("mpn") != "RC0603FR-07470RL":
            errors.append(f"radio_esp32 {rref} must be 470R isolation resistor RC0603FR-07470RL")
    if "Keepout" not in rad_txt:
        errors.append("radio_esp32.kicad_sch missing PCB antenna keepout note")

    # 4. camera
    cam_txt = sheet_texts["camera.kicad_sch"]
    cam_syms = {s["ref"]: s for s in sheet_syms["camera.kicad_sch"]}
    cam_mpns = {s["mpn"] for s in cam_syms.values()}
    for req in ("1-1734248-5", "TPS7A2033PDBVR", "SN74LVC1G97DBVR", "TPS61052DRCT", "SRN4018-2R2M", "XQEAWT-00-0000-00000HDE5"):
        if req not in cam_mpns:
            errors.append(f"camera.kicad_sch missing required MPN {req!r}")
    if cam_syms.get("U328", {}).get("mpn") != "PCA9306DCUR":
        errors.append(f"camera U328 must be PCA9306DCUR (Audit C1), got {cam_syms.get('U328', {}).get('mpn')}")
    if cam_syms.get("R390", {}).get("mpn") != "RC0603FR-07200KL" or cam_syms.get("C377", {}).get("mpn") != "GRM1555C1H101JA01D":
        errors.append(f"camera U328 PCA9306 bias R390/C377 must be 200k/100pF, got R390={cam_syms.get('R390', {}).get('mpn')} C377={cam_syms.get('C377', {}).get('mpn')}")
    if cam_syms.get("L304", {}).get("mpn") != "SRN4018-2R2M":
        errors.append(f"camera L304 MPN must be SRN4018-2R2M, got {cam_syms.get('L304', {}).get('mpn')}")
    if "0x33" not in cam_txt or "0x1A" not in cam_txt or "0x0C" not in cam_txt or "IMX708" not in cam_txt or "300 mA" not in cam_txt:
        errors.append("camera.kicad_sch missing 0x33 / IMX708 0x1A / VCM 0x0C / <= 300 mA flash cap note")
    if not all(n in cam_txt for n in ("FLASH_SYNC", "ENVM", "100k")):
        errors.append("camera.kicad_sch missing TPS61052 FLASH_SYNC / ENVM 100k pull-downs")
    verify_j304_pcam5c(cam_txt, spec_mods, custom_syms.get("1-1734248-5", ""), errors)

    # 5. user_controls
    uc_syms = sheet_syms["user_controls.kicad_sch"]
    if len([s for s in uc_syms if s["lib_id"] == "Switch:SW_Push" and s["mpn"] == "EVQP7A01P" and s["fp"] == "Button_Switch_SMD:SW_SPST_EVQP7A"]) != 6:
        errors.append("user_controls.kicad_sch must have 6 side-actuated EVQP7A01P tactile switches")
    if len([s for s in uc_syms if s["mpn"] == "ESD441DPYR"]) != 6:
        errors.append("user_controls.kicad_sch must have 6 ESD441DPYR TVS diodes")
    if any(s["ref"] == "R359" for s in uc_syms):
        errors.append("user_controls.kicad_sch must NOT contain R359 (+3V3_AON pull-up on POWER_SW_PB_N)")
    for sig in ("PAGE_PREV_N", "PAGE_NEXT_N", "VOL_DOWN_N", "VOL_UP_N", "POWER_SW_PB_N", "CAM_SHUTTER_N"):
        if sig not in parse_global_labels(sheet_texts["user_controls.kicad_sch"]):
            errors.append(f"user_controls.kicad_sch missing global signal {sig!r}")

    # 6. orientation_sensor
    os_txt = sheet_texts["orientation_sensor.kicad_sch"]
    os_syms = sheet_syms["orientation_sensor.kicad_sch"]
    os_mpns = {s["mpn"] for s in os_syms}
    for req in ("LIS2DTW12TR", "OPT4001DTSR", "DRV5032FADBZR", "ESD441DPYR"):
        if req not in os_mpns:
            errors.append(f"orientation_sensor.kicad_sch missing required MPN {req!r}")
    if "0x18" not in os_txt or "0x44" not in os_txt or "COVER_INT_N" not in os_txt:
        errors.append("orientation_sensor.kicad_sch missing 0x18 / 0x44 / COVER_INT_N contract")
    pwr3504 = next((s for s in os_syms if s["ref"] == "#PWR3504"), None)
    pwr3505 = next((s for s in os_syms if s["ref"] == "#PWR3505"), None)
    if pwr3504 and pwr3505 and abs(pwr3504["x"] - pwr3505["x"]) < 8.0 and abs(pwr3504["y"] - pwr3505["y"]) <= 8.0:
        errors.append("orientation_sensor #PWR3504 (+3V3_MCU) too close to #PWR3505 (GND)")

    # Verify global pinmux signal coverage for Peripheral subsystems from ra8p1_pinmux.json
    p3_subsystems = {"epd", "touch", "frontlight", "radio_esp32", "camera", "buttons_sensors", "i2c_pwr", "i2c_sens"}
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

    # Run KiCad CLI ERC & netlist verification
    erc_summary = run_erc_and_netlist_checks(root, ereader_dir, errors)

    summary = {
        "pass": len(errors) == 0,
        "root": str(root),
        "sheets_checked": len(SHEETS),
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
