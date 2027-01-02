#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Validate specs/ra8p1_pinmux.json against Renesas Table 1.17 and architecture specs."""

from __future__ import annotations

import re
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from libs.hwcheck import load_json_spec, parse_netlist_xml  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
REF_PATH = ROOT / "docs" / "reference" / "ra8p1_bga289_mipi.txt"
PINMUX_PATH = ROOT / "specs" / "ra8p1_pinmux.json"
SPECIALTY_PATH = ROOT / "specs" / "specialty_modules.json"
POWER_PATH = ROOT / "specs" / "power_budget.json"

GPIO_GENERIC_FUNCTIONS = frozenset({"GPIO_OUT", "GPIO_IN", "GPIO_OD", "GPIO_SPARE", "ANALOG/SPARE"})

MANDATORY_DS_WAKE = (
    "POWER_BUTTON_N",
    "PAGE_PREV_N",
    "PAGE_NEXT_N",
    "VOL_DOWN_N",
    "VOL_UP_N",
    "COVER_INT_N",
)

FORBIDDEN_SIGNAL_PATTERNS = (
    r"\bCEU_",
    r"\bNAND_",
    r"\bSCI4_C\b",
    r"\bW25N02",
    r"\bIT8951\b",
    r"\bTPS63806\b",
    r"\bSPEAKER\b",
    r"\bLM3644\b",
    r"\bTS3USB221\b",
    r"\bUSB_MUX_SEL\b",
    r"\bFLASH_HWEN\b",
    r"\bFLASH_TORCH_EN\b",
)


def parse_bga289_authority(path: Path) -> tuple[dict[str, dict], dict[str, str]]:
    """Parse Section 1, Section 2 (Table 1.17), and Section 3 from ra8p1_bga289_mipi.txt."""
    text = path.read_text(encoding="utf-8")

    sec1 = text.split("1. Ball grid (top view)")[1].split("2. Alternate functions per ball")[0]
    grid_ports: dict[str, str] = {}
    for line in sec1.splitlines():
        parts = line.split()
        if len(parts) == 18 and parts[0] in "ABCDEFGHJKLMNPRTU":
            row = parts[0]
            for col_idx, cell in enumerate(parts[1:], 1):
                grid_ports[f"{row}{col_idx}"] = cell
    if len(grid_ports) != 289:
        raise ValueError(f"Section 1 grid parsed {len(grid_ports)} balls, expected 289")

    sec2 = text.split("2. Alternate functions per ball")[1].split("3. I/O port pin index")[0]
    lines = sec2.splitlines()
    hdr_idx = next(i for i, line in enumerate(lines) if line.startswith("BALL "))
    hdr = lines[hdr_idx]
    cols = ["BALL", "PORT", "POWER", "EXBUS", "IRQ", "COMMS", "TIMER", "ANALOG", "VIDEO"]
    starts = [hdr.index(c) for c in cols]
    bounds = [(starts[i], starts[i + 1] if i + 1 < len(starts) else 220) for i in range(len(cols))]

    balls: dict[str, dict] = {}
    p2b: dict[str, str] = {}
    cur_ball: str | None = None

    for line in lines[hdr_idx + 2 :]:
        if not line.strip() or line.startswith("---"):
            cur_ball = None
            continue
        b_cell = line[bounds[0][0] : bounds[0][1]].strip()
        if b_cell and re.fullmatch(r"[A-U][0-9]{1,2}", b_cell):
            cur_ball = b_cell
            p_cell = line[bounds[1][0] : bounds[1][1]].strip()
            balls[cur_ball] = {"port": p_cell, "cols": {c: [] for c in cols[2:]}}
            if p_cell != "-":
                p2b[p_cell] = cur_ball
        if cur_ball:
            for idx, c in enumerate(cols[2:], 2):
                val = line[bounds[idx][0] : bounds[idx][1]].strip()
                if val and val != "-":
                    balls[cur_ball]["cols"][c].append(val)

    for info in balls.values():
        tokens: list[str] = []
        for c in cols[2:]:
            for tok in "".join(info["cols"][c]).split("/"):
                tok = tok.strip()
                if tok:
                    tokens.append(tok)
        info["tokens"] = tokens

    sec3 = text.split("3. I/O port pin index")[1]
    sec3_map = dict(re.findall(r"\b(P[0-9A-D][0-9]{2})\s+([A-U][0-9]{1,2})\b", sec3))
    if len(sec3_map) != 199:
        raise ValueError(f"Section 3 parsed {len(sec3_map)} ports, expected 199")
    if sec3_map != p2b:
        raise ValueError("Mismatch between Section 2 and Section 3 port-to-ball maps")

    for b, cell in grid_ports.items():
        if b not in balls:
            raise ValueError(f"Ball {b} missing from Section 2")
        sec2_port = balls[b]["port"]
        if sec2_port != "-":
            if cell != sec2_port:
                raise ValueError(f"Ball {b}: Section 1 has {cell}, Section 2 has {sec2_port}")
        elif cell not in balls[b]["tokens"]:
            raise ValueError(f"Ball {b}: Section 1 has {cell}, Section 2 tokens {balls[b]['tokens']}")

    return balls, p2b


def norm_hex(addr: str) -> str:
    return f"0x{int(addr, 16):02X}"


def check_bga_ball_coverage(
    balls: dict[str, dict],
    p2b: dict[str, str],
    port_entries: list[dict],
    ded_entries: list[dict],
    errors: list[str],
) -> tuple[dict[str, dict], dict[str, str]]:
    """Verify exact 289-ball & 199-port coverage, Table 1.17 token parity, and unique GTIOCs."""
    seen_balls: list[str] = []
    seen_ports: list[str] = []
    signal_map: dict[str, dict] = {}
    gtioc_owners: dict[str, str] = {}

    for entry in port_entries:
        b, p, sig, func, irq = entry["ball"], entry["port"], entry["signal"], entry["function"], entry.get("irq")
        seen_balls.append(b)
        seen_ports.append(p)
        if sig in signal_map:
            errors.append(f"Duplicate signal name '{sig}' on {b}/{p}")
        signal_map[sig] = entry

        if p not in p2b:
            errors.append(f"Unknown port '{p}' on ball '{b}' for signal '{sig}'")
            continue
        if p2b[p] != b:
            errors.append(f"Port-to-ball mismatch for '{sig}': {p} is ball {p2b[p]} in Table 1.17, got {b}")

        auth_tokens = balls[b]["tokens"]
        valid_tokens = set(auth_tokens)
        if "table_1_17_tokens" in entry and entry["table_1_17_tokens"] != auth_tokens:
            errors.append(f"Cached table_1_17_tokens mismatch on {sig} ({p}/{b})")
        if func not in GPIO_GENERIC_FUNCTIONS and func not in valid_tokens:
            errors.append(f"Function '{func}' for {sig} ({p}/{b}) NOT in Table 1.17 tokens {sorted(valid_tokens)}")
        if irq is not None and irq not in valid_tokens:
            errors.append(f"IRQ '{irq}' for {sig} ({p}/{b}) NOT in Table 1.17 tokens {sorted(valid_tokens)}")
        if func.startswith("GTIOC"):
            if func in gtioc_owners:
                errors.append(f"Duplicate GPT channel '{func}' on '{gtioc_owners[func]}' and '{sig}'")
            gtioc_owners[func] = sig

    for entry in ded_entries:
        b, fn = entry["ball"], entry["function"]
        seen_balls.append(b)
        if b not in balls:
            errors.append(f"Unknown dedicated ball '{b}'")
            continue
        if balls[b]["port"] != "-":
            errors.append(f"Ball '{b}' is a port ball ({balls[b]['port']}), listed under dedicated balls")
        if fn not in balls[b]["tokens"]:
            errors.append(f"Dedicated ball {b} function '{fn}' NOT in Table 1.17 {balls[b]['tokens']}")

    dup_balls = sorted({b for b in seen_balls if seen_balls.count(b) > 1})
    if dup_balls:
        errors.append(f"Duplicate balls found: {dup_balls}")
    dup_ports = sorted({p for p in seen_ports if seen_ports.count(p) > 1})
    if dup_ports:
        errors.append(f"Duplicate ports found: {dup_ports}")
    missing_balls = sorted(set(balls) - set(seen_balls))
    extra_balls = sorted(set(seen_balls) - set(balls))
    if missing_balls or extra_balls:
        errors.append(f"Ball coverage mismatch: missing={missing_balls}, extra={extra_balls}")
    missing_ports = sorted(set(p2b) - set(seen_ports))
    if missing_ports:
        errors.append(f"Missing port balls: {missing_ports}")

    return signal_map, gtioc_owners


def check_irq_and_wake_pins(
    balls: dict[str, dict],
    port_entries: list[dict],
    signal_map: dict[str, dict],
    errors: list[str],
) -> dict[int, str]:
    """Verify unique IRQ channel numbers and mandatory -DS deep-standby wake capabilities."""
    irq_owners: dict[int, str] = {}
    for entry in port_entries:
        irq = entry.get("irq")
        if irq is None:
            continue
        m = re.fullmatch(r"IRQ([0-9]+)(-DS)?", irq)
        if not m:
            errors.append(f"Malformed IRQ token '{irq}' on {entry['signal']}")
            continue
        irq_num = int(m.group(1))
        if irq_num in irq_owners:
            errors.append(f"Duplicate IRQ{irq_num} between '{irq_owners[irq_num]}' and '{entry['signal']}'")
        irq_owners[irq_num] = entry["signal"]

    for sig in MANDATORY_DS_WAKE:
        if sig not in signal_map:
            errors.append(f"Missing mandatory deep-standby wake signal '{sig}'")
            continue
        entry = signal_map[sig]
        irq = entry.get("irq") or ""
        if not irq.endswith("-DS") or irq not in balls[entry["ball"]]["tokens"]:
            errors.append(f"Signal '{sig}' on {entry['port']}/{entry['ball']} lacks verified IRQ*-DS in Table 1.17")
    return irq_owners


def check_i2c_bus_parity(
    balls: dict[str, dict],
    p2b: dict[str, str],
    i2c_buses: dict[str, dict],
    signal_map: dict[str, dict],
    errors: list[str],
) -> dict[tuple[str, str], dict]:
    """Enforce zero multi-master collisions, private I2C_PD_LOCAL, and power-gated target isolation."""
    lookup: dict[tuple[str, str], dict] = {}
    if "I2C_PD_LOCAL" not in i2c_buses:
        errors.append("Missing private 'I2C_PD_LOCAL' bus for TPS25751 I2Cc <-> CAT24C512 + BQ25798")

    for bus_name, bus_info in i2c_buses.items():
        if bus_info.get("multi_master") is not False:
            errors.append(f"I2C bus '{bus_name}' must explicitly enforce multi_master=false")

        bus_type = bus_info.get("bus_type")
        if bus_type == "mcu_hardware_iic":
            for role in ("scl", "sda"):
                pin = bus_info[role]
                b, p, fn = pin["ball"], pin["port"], pin["function"]
                if p2b.get(p) != b:
                    errors.append(f"I2C {bus_name} {role}: port {p} != ball {b}")
                if fn not in balls[b]["tokens"]:
                    errors.append(f"I2C {bus_name} {role}: {fn} not in Table 1.17 for {p}/{b}")
        elif bus_type == "private_controller_local":
            if bus_info.get("mcu_peripheral") is not None:
                errors.append(f"Private local bus '{bus_name}' must not attach to an MCU peripheral")
        else:
            errors.append(f"I2C bus '{bus_name}' missing valid bus_type")

        used_addrs: dict[int, str] = {}
        for dev in bus_info.get("devices", []):
            primary_addr = int(dev["address_7bit"], 16)
            if not (0x08 <= primary_addr <= 0x77):
                errors.append(f"Invalid 7-bit I2C address {dev['address_7bit']} for {dev['device']}")
            if primary_addr in used_addrs:
                errors.append(f"I2C address collision on {bus_name}: {dev['address_7bit']} ({used_addrs[primary_addr]} vs {dev['device']})")
            used_addrs[primary_addr] = dev["device"]
            lookup[(bus_name, norm_hex(dev["address_7bit"]))] = dev

            for alt in dev.get("alt_addresses_7bit", []):
                alt_val = int(alt, 16)
                if alt_val in used_addrs:
                    errors.append(f"I2C alt address collision on {bus_name}: {alt} ({used_addrs[alt_val]} vs {dev['device']})")
                used_addrs[alt_val] = f"{dev['device']} (alt)"

            vcm_res = dev.get("reserved_optional_vcm_7bit")
            if vcm_res:
                vcm_val = int(vcm_res, 16)
                if vcm_val in used_addrs:
                    errors.append(f"I2C reserved VCM address collision on {bus_name}: {vcm_res}")
                used_addrs[vcm_val] = f"{dev['device']} (reserved VCM)"

            if "power_domain" not in dev or not isinstance(dev.get("power_gated"), bool):
                errors.append(f"I2C device {dev['device']} on {bus_name} must declare 'power_domain' and boolean 'power_gated'")
            elif dev["power_gated"]:
                iso = dev.get("isolator")
                en_sig = dev.get("enable_signal")
                if not iso or str(iso).strip().lower() in ("none", "null"):
                    errors.append(f"Power-gated I2C device {dev['device']} ({dev['address_7bit']}) on {bus_name} lacks isolator")
                if not en_sig or en_sig not in signal_map:
                    errors.append(f"Power-gated I2C device {dev['device']} ({dev['address_7bit']}) on {bus_name} enable_signal '{en_sig}' missing")

    if ("I2C_PD_LOCAL", "0x50") not in lookup or ("I2C_PD_LOCAL", "0x6B") not in lookup:
        errors.append("I2C_PD_LOCAL must host both CAT24C512 (0x50) and BQ25798 (0x6B)")
    if ("I2C_PWR", "0x6B") in lookup or ("I2C_PWR", "0x50") in lookup:
        errors.append("BQ25798 (0x6B) / EEPROM (0x50) must NOT sit on RA8P1 I2C_PWR")

    for key in (("I2C_SENS", "0x24"), ("I2C_SENS", "0x42"), ("I2C_SENS", "0x48"), ("I2C_PWR", "0x68")):
        dev = lookup.get(key)
        if not dev or not dev.get("power_gated") or not dev.get("isolator"):
            errors.append(f"Switched-domain I2C device {key} must be marked power_gated=true with isolator")

    return lookup


def check_retired_signals(port_entries: list[dict], errors: list[str]) -> None:
    """Reject any retired Rev 1 dropped interfaces in active pinmux entries."""
    for entry in port_entries:
        if entry["subsystem"] == "spare":
            continue
        blob = f"{entry['signal']} {entry['function']} {entry['subsystem']}"
        for pat in FORBIDDEN_SIGNAL_PATTERNS:
            if re.search(pat, blob, re.IGNORECASE):
                errors.append(f"Dead/retired Rev 1 signal or part matched '{pat}' in {entry['signal']}")


def check_power_budget_alignment(
    power_doc: dict,
    port_entries: list[dict],
    signal_map: dict[str, dict],
    pinmux_i2c_lookup: dict[tuple[str, str], dict],
    errors: list[str],
) -> list[dict]:
    """Verify bidirectional GPIO and I2C parity with specs/power_budget.json."""
    pb_gpios = power_doc["control_and_i2c_contract"]["gpio_signals"]
    pb_gpio_names = {g["signal"] for g in pb_gpios}
    for g in pb_gpios:
        sig = g["signal"]
        if sig not in signal_map:
            errors.append(f"power_budget.json GPIO '{sig}' missing from specs/ra8p1_pinmux.json")
        else:
            if abs(g["domain_v"] - 3.3) > 0.01:
                errors.append(f"power_budget.json GPIO '{sig}' domain_v={g['domain_v']} != 3.3V")
            if g["direction"] == "output_pwm" and not signal_map[sig]["function"].startswith("GTIOC"):
                errors.append(f"PWM signal '{sig}' must map to GTIOC*, got {signal_map[sig]['function']}")

    power_ctrl_sigs = {
        "FLASH_STROBE", "CAM_PWR_EN", "TP_PWR_EN", "SD_PWR_EN", "WIFI_PWR_EN",
        "BT_PWR_EN", "XU_CORE_EN", "AUDIO_DIG_EN", "AUDIO_AUX_EN",
        "AUDIO_DESK_EN", "AUDIO_HP_RAIL_SEL",
        "EPD_WAKEUP", "EPD_PWRUP", "EPD_PWRGOOD", "EPD_INT_N", "EPD_VCOM_CTRL",
    }
    pm_power_sigs = {
        e["signal"]
        for e in port_entries
        if e["subsystem"] in ("power_2s", "frontlight") or e["signal"] in power_ctrl_sigs
    }
    missing_in_pb = sorted(pm_power_sigs - pb_gpio_names)
    if missing_in_pb:
        errors.append(f"Power/control pinmux GPIOs missing from power_budget.json: {missing_in_pb}")

    pb_i2c_lookup: dict[tuple[str, str], dict] = {}
    for dev in power_doc["control_and_i2c_contract"]["i2c_devices"]:
        key = (dev["bus"], norm_hex(dev["i2c_address_7bit"]))
        if key in pb_i2c_lookup:
            errors.append(f"Duplicate I2C entry {key} in power_budget.json")
        pb_i2c_lookup[key] = dev
        if key not in pinmux_i2c_lookup:
            errors.append(f"power_budget.json I2C device {dev['device']} {key} missing from ra8p1_pinmux.json")
        elif abs(pinmux_i2c_lookup[key]["voltage_v"] - dev["voltage_v"]) > 0.01:
            errors.append(f"I2C voltage mismatch for {key}: power_budget={dev['voltage_v']}V vs pinmux={pinmux_i2c_lookup[key]['voltage_v']}V")

    for key, pm_dev in sorted(pinmux_i2c_lookup.items()):
        if key not in pb_i2c_lookup:
            errors.append(f"ra8p1_pinmux.json I2C device {pm_dev['device']} {key} missing from power_budget.json")

    return pb_gpios


def check_specialty_module_alignment(
    balls: dict[str, dict],
    specialty_doc: dict,
    ded_entries: list[dict],
    signal_map: dict[str, dict],
    pinmux_i2c_lookup: dict[tuple[str, str], dict],
    errors: list[str],
) -> None:
    """Verify EPD, touch, frontlight, BT, MIPI, USB hub, amp, and I2C summary parity."""
    mods = specialty_doc["modules"]
    epd_panel = mods["display_epd_touch_frontlight"]["display_panel"]
    epd_expected = [f"EPD_D{i}" for i in range(8)] + [
        "EPD_CKH", "EPD_LEH", "EPD_OEH", "EPD_SPH", "EPD_CKV", "EPD_SPV", "EPD_OEV", "EPD_XON", "EPD_BORDER"
    ]
    if len(epd_expected) != epd_panel["host_signal_counts"]["total_mcu_epd_signals"]:
        errors.append("EPD signal count mismatch against specialty_modules.json")
    for sig in epd_expected:
        if sig not in signal_map:
            errors.append(f"Missing EPD signal '{sig}' required by ED060KHE")
        elif signal_map[sig]["port"] in ("P200", "P214", "P215"):
            errors.append(f"EPD signal '{sig}' mapped to input-only port {signal_map[sig]['port']}")
    d_ports = {signal_map[f"EPD_D{idx}"]["port"][:2] for idx in range(8) if f"EPD_D{idx}" in signal_map}
    if d_ports != {"P9"}:
        errors.append(f"EPD_D0..D7 must reside on Port 9, got {d_ports}")
    for idx in range(8):
        if signal_map[f"EPD_D{idx}"]["function"] != f"LCD_DATA{idx}_B":
            errors.append(f"EPD_D{idx} expected LCD_DATA{idx}_B, got {signal_map[f'EPD_D{idx}']['function']}")
    if "GTIOC13A" not in balls[signal_map["EPD_CKH"]["ball"]]["tokens"]:
        errors.append("EPD_CKH ball must support GTIOC13A")
    if signal_map["EPD_CKV"]["function"] != "GTIOC8A":
        errors.append(f"EPD_CKV must use GTIOC8A, got {signal_map['EPD_CKV']['function']}")
    if signal_map["EPD_LEH"]["function"] != "GTIOC9B":
        errors.append(f"EPD_LEH must use GTIOC9B, got {signal_map['EPD_LEH']['function']}")
    if not signal_map["EPD_SPH"]["port"].startswith("P9"):
        errors.append(f"EPD_SPH must reside on Port 9, got {signal_map['EPD_SPH']['port']}")

    tps_addr = norm_hex(epd_panel["host_pmic"]["i2c_address_7bit"])
    if ("I2C_PWR", tps_addr) not in pinmux_i2c_lookup:
        errors.append(f"TPS651851 ({tps_addr}) missing on I2C_PWR")

    tp = mods["display_epd_touch_frontlight"]["touch_panel"]
    tp_addr = norm_hex(tp["i2c_address_7bit"])
    if ("I2C_SENS", tp_addr) not in pinmux_i2c_lookup:
        errors.append(f"Touch TT21100 ({tp_addr}) missing on I2C_SENS")
    if tp["level_translation_required_for_3v3_host"]:
        for tp_sig in ("TP_INT_N", "TP_XRES_N"):
            if signal_map.get(tp_sig, {}).get("external_domain") != "1.8V_translated":
                errors.append(f"Touch signal '{tp_sig}' must record '1.8V_translated' external_domain")

    fl_ch = mods["display_epd_touch_frontlight"]["frontlight"]["provisional_driver_budget"]["pwm_control_channels"]
    pwm_sigs = [s for s in signal_map.values() if s["subsystem"] == "frontlight" and s["direction"] == "output_pwm"]
    if len(pwm_sigs) != fl_ch:
        errors.append(f"Frontlight PWM channel count {len(pwm_sigs)} != {fl_ch}")

    for sig in ("BT_UART_TX", "BT_UART_RX", "BT_UART_CTS", "BT_UART_RTS", "BT_RESET_N", "BT_SYS_CTRL", "BT_PWR_EN", "AUDIO_DIG_EN"):
        if sig not in signal_map:
            errors.append(f"FSC-BT1058 required signal '{sig}' missing")

    ded_fns = {d["function"]: d["domain"] for d in ded_entries}
    for mipi_fn in ("MIPI_DL0_P", "MIPI_DL0_N", "MIPI_DL1_P", "MIPI_DL1_N", "MIPI_CL_P", "MIPI_CL_N"):
        if mipi_fn not in ded_fns:
            errors.append(f"Missing dedicated MIPI ball '{mipi_fn}'")
    if ded_fns.get("VCC18_MIPI") != "+1V8_MIPI_HOST":
        errors.append(f"VCC18_MIPI must be +1V8_MIPI_HOST, got {ded_fns.get('VCC18_MIPI')}")

    if "usb_c_hs_hub" in mods:
        for hub_sig in mods["usb_c_hs_hub"].get("control_signals", {}):
            if hub_sig not in signal_map:
                errors.append(f"USB2512B hub signal '{hub_sig}' missing from pinmux")
    if "headphone_amplifier_stage" in mods:
        for amp_sig in ("AUDIO_DESK_EN", "AUDIO_HP_RAIL_SEL", "AUDIO_GAIN_SEL", "AUDIO_MUTE_RELAY_N", "AUDIO_FAULT_N"):
            if amp_sig not in signal_map:
                errors.append(f"Headphone amp control signal '{amp_sig}' missing from pinmux")

    sm_i2c_addrs = {norm_hex(d["i2c_address_7bit"]): d for d in specialty_doc.get("i2c_devices_summary", [])}
    pm_all_addrs = {addr: dev for (_, addr), dev in pinmux_i2c_lookup.items()}
    for addr, sm_dev in sm_i2c_addrs.items():
        if addr not in pm_all_addrs:
            errors.append(f"specialty_modules.json i2c_devices_summary {addr} missing from ra8p1_pinmux.json")
        elif abs(pm_all_addrs[addr]["voltage_v"] - sm_dev["bus_voltage_v"]) > 0.01:
            errors.append(f"specialty_modules.json voltage mismatch on {addr}")


def _parse_ohms(val_str: str) -> int | None:
    m_r = re.match(r"^([0-9]+(?:\.[0-9]+)?)\s*([kKmM])?", val_str.strip())
    if not m_r:
        return None
    num = float(m_r.group(1))
    unit = (m_r.group(2) or "").lower()
    if unit == "k":
        num *= 1000.0
    elif unit == "m":
        num *= 1_000_000.0
    return int(round(num))


def check_netlist_cross_check(netlist_path: Path, i2c_buses: dict[str, dict], errors: list[str]) -> None:
    """Verify I2C isolator MPNs, zero TCA9617B B-to-B chaining, and active pullup values in XML netlist."""
    if not netlist_path.is_file():
        return
    nl = parse_netlist_xml(netlist_path)
    nl_parts = {ref: (comp.value, comp.mpn) for ref, comp in nl.components.items()}

    iso_part_pat = re.compile(r"(PCA9306DCUR|TCA9617BDCUR)")
    ref_pat = re.compile(r"\b(U\d+)\b")
    for bus_name, bus_info in i2c_buses.items():
        for dev in bus_info.get("devices", []):
            iso_str = dev.get("isolator")
            if not iso_str:
                continue
            declared_parts = iso_part_pat.findall(iso_str)
            refs = ref_pat.findall(iso_str)
            if not refs:
                errors.append(f"I2C isolator for {dev['device']} on {bus_name} missing U* RefDes: {iso_str!r}")
                continue
            for idx_r, ref in enumerate(refs):
                if ref not in nl_parts:
                    errors.append(f"I2C isolator {ref} for {dev['device']} ({bus_name}) absent from netlist")
                    continue
                nl_val, nl_mpn = nl_parts[ref]
                expected_part = declared_parts[idx_r] if idx_r < len(declared_parts) else (declared_parts[-1] if declared_parts else "")
                if expected_part and expected_part not in (nl_val, nl_mpn):
                    errors.append(
                        f"I2C isolator part drift on {ref} ({dev['device']}): spec={expected_part!r} vs netlist={(nl_val, nl_mpn)!r}"
                    )

    net_resistors: dict[str, list[tuple[str, str]]] = {}
    for nname, nodes in nl.net_to_nodes.items():
        b_side_tca = []
        rlist = []
        for nd in nodes:
            if nd.ref in nl_parts:
                val, mpn = nl_parts[nd.ref]
                if "TCA9617B" in f"{val} {mpn}" and nd.pin in ("6", "7"):
                    b_side_tca.append(f"{nd.ref}.{nd.pin}")
                if nd.ref.startswith("R") and "DNP" not in val.upper():
                    rlist.append((nd.ref, val))
        if len(b_side_tca) > 1:
            errors.append(f"Illegal TCA9617B B-to-B chaining on net {nname!r}: {b_side_tca}")
        if rlist:
            net_resistors[nname] = rlist

    for bus_name, bus_info in i2c_buses.items():
        spec_ohm = bus_info.get("pullup_ohm")
        if not isinstance(spec_ohm, int):
            continue
        for suffix in ("_SCL", "_SDA"):
            net_key = f"{bus_name}{suffix}"
            if net_key not in net_resistors:
                continue
            ohms_found = [_parse_ohms(v) for _, v in net_resistors[net_key]]
            if spec_ohm not in ohms_found:
                errors.append(f"I2C pullup drift on {net_key}: spec={spec_ohm} ohm vs netlist={net_resistors[net_key]}")


def check_pinmux() -> int:
    errors: list[str] = []

    balls, p2b = parse_bga289_authority(REF_PATH)
    pinmux_doc = load_json_spec(PINMUX_PATH)
    specialty_doc = load_json_spec(SPECIALTY_PATH)
    power_doc = load_json_spec(POWER_PATH)

    port_entries = pinmux_doc.get("pinmux", [])
    ded_entries = pinmux_doc.get("power_and_dedicated_balls", [])
    i2c_buses = pinmux_doc.get("i2c_buses", {})

    signal_map, gtioc_owners = check_bga_ball_coverage(balls, p2b, port_entries, ded_entries, errors)
    irq_owners = check_irq_and_wake_pins(balls, port_entries, signal_map, errors)
    pinmux_i2c_lookup = check_i2c_bus_parity(balls, p2b, i2c_buses, signal_map, errors)
    check_retired_signals(port_entries, errors)
    pb_gpios = check_power_budget_alignment(power_doc, port_entries, signal_map, pinmux_i2c_lookup, errors)
    check_specialty_module_alignment(balls, specialty_doc, ded_entries, signal_map, pinmux_i2c_lookup, errors)
    check_netlist_cross_check(ROOT / "exports" / "ra8-dap-ereader_rev1_netlist.xml", i2c_buses, errors)

    if errors:
        print(f"PINMUX VALIDATION FAILED ({len(errors)} errors):")
        for e in errors:
            print(f"  - {e}")
        return 1

    active_ports = sum(1 for e in port_entries if e["subsystem"] != "spare")
    spare_ports = sum(1 for e in port_entries if e["subsystem"] == "spare")
    total_i2c_devs = sum(len(b["devices"]) for b in i2c_buses.values())
    isolated_cnt = sum(1 for b in i2c_buses.values() for d in b.get("devices", []) if d.get("power_gated"))
    print(
        "PINMUX VALIDATION PASS: "
        f"289/289 balls verified ({active_ports} active + {spare_ports} spare ports + {len(ded_entries)} dedicated), "
        f"{len(irq_owners)} unique IRQs ({len(MANDATORY_DS_WAKE)} -DS wake), "
        f"{len(gtioc_owners)} unique GTIOCs, "
        f"{len(i2c_buses)} I2C buses / {total_i2c_devs} devices (0 multi-master, 0 collisions, {isolated_cnt} power-gated isolated), "
        f"{len(pb_gpios)}/{len(pb_gpios)} power_budget GPIOs covered, "
        "100% specialty_modules.json, power_budget.json & Table 1.17 match."
    )
    return 0


if __name__ == "__main__":
    sys.exit(check_pinmux())
