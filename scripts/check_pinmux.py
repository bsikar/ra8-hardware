#!/usr/bin/env python3
"""Validate specs/ra8p1_pinmux.json against Renesas Table 1.17 and Phase 0 specs.

Parses docs/reference/ra8p1_bga289_mipi.txt directly (Sections 1, 2, and 3)
and enforces:
  1. Exact 289-ball accounting (199 port balls + 90 dedicated/power balls), zero duplicates.
  2. Exact ball <-> port mapping matching Sections 1, 2, and 3 of the authority file.
  3. Every claimed peripheral/timer/IRQ/video/exbus function token and IRQ channel
     actually exists on that ball in Table 1.17.
  4. Strictly unique IRQ channel numbers across all assigned interrupt inputs, and
     verified -DS deep-standby wake capability on Power, Page, Volume, and Hall Cover pins.
  5. Zero 7-bit I2C address collisions per bus (including documented alt addresses).
  6. Zero dead Rev 1 dropped interfaces (CEU front camera, SPI NAND / SCI4_C, IT8951,
     speakers, or 5.5 V TPS63806).
  7. 100% cross-spec consistency with specs/specialty_modules.json and
     specs/power_budget.json.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF_PATH = ROOT / "docs" / "reference" / "ra8p1_bga289_mipi.txt"
PINMUX_PATH = ROOT / "specs" / "ra8p1_pinmux.json"
SPECIALTY_PATH = ROOT / "specs" / "specialty_modules.json"
POWER_PATH = ROOT / "specs" / "power_budget.json"

GPIO_GENERIC_FUNCTIONS = {
    "GPIO_OUT",
    "GPIO_IN",
    "GPIO_OD",
    "GPIO_SPARE",
    "ANALOG/SPARE",
}


def parse_bga289_authority(path: Path) -> tuple[dict[str, dict], dict[str, str]]:
    """Parse Section 1, Section 2 (Table 1.17), and Section 3 from ra8p1_bga289_mipi.txt."""
    text = path.read_text(encoding="utf-8")

    # Section 1: 17x17 ball grid check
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

    # Section 2: Table 1.17 alternate functions per ball
    sec2 = text.split("2. Alternate functions per ball")[1].split("3. I/O port pin index")[0]
    lines = sec2.splitlines()
    hdr_idx = next(i for i, l in enumerate(lines) if l.startswith("BALL "))
    hdr = lines[hdr_idx]
    cols = ["BALL", "PORT", "POWER", "EXBUS", "IRQ", "COMMS", "TIMER", "ANALOG", "VIDEO"]
    starts = [hdr.index(c) for c in cols]
    bounds = [(starts[i], starts[i + 1] if i + 1 < len(starts) else 220) for i in range(len(cols))]

    balls: dict[str, dict] = {}
    p2b: dict[str, str] = {}
    cur_ball: str | None = None

    for line in lines[hdr_idx + 2:]:
        if not line.strip() or line.startswith("---"):
            cur_ball = None
            continue
        b_cell = line[bounds[0][0]:bounds[0][1]].strip()
        if b_cell and re.fullmatch(r"[A-U][0-9]{1,2}", b_cell):
            cur_ball = b_cell
            p_cell = line[bounds[1][0]:bounds[1][1]].strip()
            balls[cur_ball] = {"port": p_cell, "cols": {c: [] for c in cols[2:]}}
            if p_cell != "-":
                p2b[p_cell] = cur_ball
        if cur_ball:
            for idx, c in enumerate(cols[2:], 2):
                val = line[bounds[idx][0]:bounds[idx][1]].strip()
                if val and val != "-":
                    balls[cur_ball]["cols"][c].append(val)

    for b, info in balls.items():
        tokens: list[str] = []
        for c in cols[2:]:
            joined = "".join(info["cols"][c])
            for tok in joined.split("/"):
                tok = tok.strip()
                if tok:
                    tokens.append(tok)
        info["tokens"] = tokens

    # Section 3: 199-port index check
    sec3 = text.split("3. I/O port pin index")[1]
    sec3_pairs = re.findall(r"\b(P[0-9A-D][0-9]{2})\s+([A-U][0-9]{1,2})\b", sec3)
    sec3_map = dict(sec3_pairs)
    if len(sec3_map) != 199:
        raise ValueError(f"Section 3 parsed {len(sec3_map)} ports, expected 199")
    if sec3_map != p2b:
        raise ValueError("Mismatch between Section 2 and Section 3 port-to-ball maps")

    # Cross-check Section 1 grid against Section 2 port/power names
    for b, cell in grid_ports.items():
        if b not in balls:
            raise ValueError(f"Ball {b} missing from Section 2")
        sec2_port = balls[b]["port"]
        if sec2_port != "-":
            if cell != sec2_port:
                raise ValueError(f"Ball {b}: Section 1 has {cell}, Section 2 has {sec2_port}")
        else:
            if cell not in balls[b]["tokens"]:
                raise ValueError(f"Ball {b}: Section 1 has {cell}, Section 2 tokens {balls[b]['tokens']}")

    return balls, p2b


def check_pinmux() -> int:
    errors: list[str] = []

    balls, p2b = parse_bga289_authority(REF_PATH)
    pinmux_doc = json.loads(PINMUX_PATH.read_text(encoding="utf-8"))
    specialty_doc = json.loads(SPECIALTY_PATH.read_text(encoding="utf-8"))
    power_doc = json.loads(POWER_PATH.read_text(encoding="utf-8"))

    port_entries = pinmux_doc.get("pinmux", [])
    ded_entries = pinmux_doc.get("power_and_dedicated_balls", [])

    # 1. Exact ball & port coverage, zero duplicates
    seen_balls: list[str] = []
    seen_ports: list[str] = []
    signal_map: dict[str, dict] = {}

    for entry in port_entries:
        b = entry["ball"]
        p = entry["port"]
        sig = entry["signal"]
        func = entry["function"]
        irq = entry.get("irq")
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

        valid_tokens = set(balls[b]["tokens"])
        if func not in GPIO_GENERIC_FUNCTIONS and func not in valid_tokens:
            errors.append(
                f"Function '{func}' for {sig} ({p}/{b}) NOT in Table 1.17 tokens {sorted(valid_tokens)}"
            )
        if irq is not None and irq not in valid_tokens:
            errors.append(
                f"IRQ '{irq}' for {sig} ({p}/{b}) NOT in Table 1.17 tokens {sorted(valid_tokens)}"
            )

    for entry in ded_entries:
        b = entry["ball"]
        fn = entry["function"]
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

    missing_balls = sorted(set(balls.keys()) - set(seen_balls))
    extra_balls = sorted(set(seen_balls) - set(balls.keys()))
    if missing_balls or extra_balls:
        errors.append(f"Ball coverage mismatch: missing={missing_balls}, extra={extra_balls}")

    missing_ports = sorted(set(p2b.keys()) - set(seen_ports))
    if missing_ports:
        errors.append(f"Missing port balls: {missing_ports}")

    # 2. Unique IRQ channels + mandatory -DS deep-standby wake inputs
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

    mandatory_ds_wake = [
        "POWER_BUTTON_N",
        "PAGE_PREV_N",
        "PAGE_NEXT_N",
        "VOL_DOWN_N",
        "VOL_UP_N",
        "COVER_INT_N",
    ]
    for sig in mandatory_ds_wake:
        if sig not in signal_map:
            errors.append(f"Missing mandatory deep-standby wake signal '{sig}'")
            continue
        entry = signal_map[sig]
        irq = entry.get("irq") or ""
        if not irq.endswith("-DS") or irq not in balls[entry["ball"]]["tokens"]:
            errors.append(
                f"Signal '{sig}' on {entry['port']}/{entry['ball']} lacks verified IRQ*-DS in Table 1.17"
            )

    # 3. I2C bus checks: pin functions + zero 7-bit address collisions per bus
    i2c_buses = pinmux_doc.get("i2c_buses", {})
    pinmux_i2c_lookup: dict[tuple[str, str], dict] = {}
    for bus_name, bus_info in i2c_buses.items():
        for line_role in ("scl", "sda"):
            pin = bus_info[line_role]
            b = pin["ball"]
            p = pin["port"]
            fn = pin["function"]
            if p2b.get(p) != b:
                errors.append(f"I2C {bus_name} {line_role}: port {p} != ball {b}")
            if fn not in balls[b]["tokens"]:
                errors.append(f"I2C {bus_name} {line_role}: {fn} not in Table 1.17 for {p}/{b}")

        used_addrs: dict[int, str] = {}
        for dev in bus_info.get("devices", []):
            primary_addr = int(dev["address_7bit"], 16)
            if not (0x08 <= primary_addr <= 0x77):
                errors.append(f"Invalid 7-bit I2C address {dev['address_7bit']} for {dev['device']}")
            if primary_addr in used_addrs:
                errors.append(
                    f"I2C address collision on {bus_name}: {dev['address_7bit']} "
                    f"({used_addrs[primary_addr]} vs {dev['device']})"
                )
            used_addrs[primary_addr] = dev["device"]
            pinmux_i2c_lookup[(bus_name, dev["address_7bit"].upper())] = dev
            for alt in dev.get("alt_addresses_7bit", []):
                alt_val = int(alt, 16)
                if alt_val in used_addrs:
                    errors.append(
                        f"I2C alt address collision on {bus_name}: {alt} "
                        f"({used_addrs[alt_val]} vs {dev['device']})"
                    )
                used_addrs[alt_val] = f"{dev['device']} (alt)"

    # 4. Zero dead Rev 1 drops in active pinmux
    forbidden_patterns = [
        r"\bCEU_",
        r"\bNAND_",
        r"\bSCI4_C\b",
        r"\bW25N02",
        r"\bIT8951\b",
        r"\bTPS63806\b",
        r"\bSPEAKER\b",
    ]
    for entry in port_entries:
        if entry["subsystem"] == "spare":
            continue
        blob = f"{entry['signal']} {entry['function']} {entry['subsystem']}"
        for pat in forbidden_patterns:
            if re.search(pat, blob, re.IGNORECASE):
                errors.append(f"Dead Rev 1 dropped signal/part matched '{pat}' in {entry['signal']}")

    # 5. Cross-check specs/power_budget.json coverage
    pb_gpios = power_doc["control_and_i2c_contract"]["gpio_signals"]
    for g in pb_gpios:
        sig = g["signal"]
        if sig not in signal_map:
            errors.append(f"power_budget.json GPIO '{sig}' missing from specs/ra8p1_pinmux.json")
        else:
            if abs(g["domain_v"] - 3.3) > 0.01:
                errors.append(f"power_budget.json GPIO '{sig}' domain_v={g['domain_v']} != 3.3V")
            if g["direction"] == "output_pwm" and not signal_map[sig]["function"].startswith("GTIOC"):
                errors.append(f"PWM signal '{sig}' must map to GTIOC*, got {signal_map[sig]['function']}")

    pb_i2c = power_doc["control_and_i2c_contract"]["i2c_devices"]
    pb_i2c_lookup: dict[tuple[str, str], dict] = {}
    for dev in pb_i2c:
        key = (dev["bus"], dev["i2c_address_7bit"].upper())
        if key in pb_i2c_lookup:
            errors.append(f"Duplicate I2C entry {key} in power_budget.json")
        pb_i2c_lookup[key] = dev
        if key not in pinmux_i2c_lookup:
            errors.append(f"power_budget.json I2C device {dev['device']} {key} missing from ra8p1_pinmux.json")
        else:
            pm_dev = pinmux_i2c_lookup[key]
            if abs(pm_dev["voltage_v"] - dev["voltage_v"]) > 0.01:
                errors.append(
                    f"I2C voltage mismatch for {key}: power_budget={dev['voltage_v']}V vs pinmux={pm_dev['voltage_v']}V"
                )

    for key, pm_dev in sorted(pinmux_i2c_lookup.items()):
        if key not in pb_i2c_lookup:
            errors.append(
                f"ra8p1_pinmux.json I2C device {pm_dev['device']} {key} missing from power_budget.json"
            )

    # 6. Cross-check specs/specialty_modules.json coverage
    mods = specialty_doc["modules"]

    # 6a. EPD 17 signals + TPS651851
    epd_panel = mods["display_epd_touch_frontlight"]["display_panel"]
    epd_expected = (
        [f"EPD_D{i}" for i in range(8)]
        + ["EPD_CKH", "EPD_LEH", "EPD_OEH", "EPD_SPH", "EPD_CKV", "EPD_SPV", "EPD_OEV", "EPD_XON", "EPD_BORDER"]
    )
    if len(epd_expected) != epd_panel["host_signal_counts"]["total_mcu_epd_signals"]:
        errors.append("EPD signal count mismatch against specialty_modules.json")
    for sig in epd_expected:
        if sig not in signal_map:
            errors.append(f"Missing EPD signal '{sig}' required by ED060KHE")
    for idx in range(8):
        fn = signal_map[f"EPD_D{idx}"]["function"]
        if fn != f"LCD_DATA{idx}_B":
            errors.append(f"EPD_D{idx} expected LCD_DATA{idx}_B, got {fn}")

    tps_addr = epd_panel["host_pmic"]["i2c_address_7bit"].upper()
    if ("I2C_PWR", tps_addr) not in pinmux_i2c_lookup:
        errors.append(f"TPS651851 ({tps_addr}) missing on I2C_PWR")

    # 6b. Touch TT21100 (1.8V translated)
    tp = mods["display_epd_touch_frontlight"]["touch_panel"]
    tp_addr = tp["i2c_address_7bit"].upper()
    if ("I2C_SENS", tp_addr) not in pinmux_i2c_lookup:
        errors.append(f"Touch TT21100 ({tp_addr}) missing on I2C_SENS")
    if tp["level_translation_required_for_3v3_host"]:
        for tp_sig in ("TP_INT_N", "TP_XRES_N"):
            if signal_map.get(tp_sig, {}).get("external_domain") != "1.8V_translated":
                errors.append(f"Touch signal '{tp_sig}' must record '1.8V_translated' external_domain")

    # 6c. Frontlight PWM channels
    fl_ch = mods["display_epd_touch_frontlight"]["frontlight"]["provisional_driver_budget"]["pwm_control_channels"]
    pwm_sigs = [s for s in signal_map.values() if s["subsystem"] == "frontlight" and s["direction"] == "output_pwm"]
    if len(pwm_sigs) != fl_ch:
        errors.append(f"Frontlight PWM channel count {len(pwm_sigs)} != {fl_ch}")

    # 6d. Bluetooth FSC-BT1058
    bt_reqs = ["BT_UART_TX", "BT_UART_RX", "BT_UART_CTS", "BT_UART_RTS", "BT_RESET_N", "BT_SYS_CTRL", "BT_PWR_EN", "AUDIO_DIG_EN"]
    for sig in bt_reqs:
        if sig not in signal_map:
            errors.append(f"FSC-BT1058 required signal '{sig}' missing")

    # 6e. Rear Camera Pcam 5C (OV5640)
    cam = mods["rear_camera_csi2"]
    cam_addr = cam["interface"]["i2c_sccb"]["i2c_address_7bit"].upper()
    if ("IIC1_CAM", cam_addr) not in pinmux_i2c_lookup:
        errors.append(f"Rear camera ({cam_addr}) missing on IIC1_CAM")
    if not i2c_buses.get("IIC1_CAM", {}).get("icfer_fmpe"):
        errors.append("IIC1_CAM must set icfer_fmpe=true for Pcam 5C 1.5k pull-ups")
    if pinmux_doc["clock_tree"]["camera_clock"]["host_mclk_required"] != cam["interface"]["host_mclk_required"]:
        errors.append("Camera host_mclk_required mismatch with specialty_modules.json")
    ded_fns = {d["function"]: d["domain"] for d in ded_entries}
    for mipi_fn in ("MIPI_DL0_P", "MIPI_DL0_N", "MIPI_DL1_P", "MIPI_DL1_N", "MIPI_CL_P", "MIPI_CL_N"):
        if mipi_fn not in ded_fns:
            errors.append(f"Missing dedicated MIPI ball '{mipi_fn}'")
    if ded_fns.get("VCC18_MIPI") != "+1V8_MIPI_HOST":
        errors.append(f"VCC18_MIPI must be +1V8_MIPI_HOST, got {ded_fns.get('VCC18_MIPI')}")

    if errors:
        print(f"PINMUX VALIDATION FAILED ({len(errors)} errors):")
        for e in errors:
            print(f"  - {e}")
        return 1

    active_ports = sum(1 for e in port_entries if e["subsystem"] != "spare")
    spare_ports = sum(1 for e in port_entries if e["subsystem"] == "spare")
    total_i2c_devs = sum(len(b["devices"]) for b in i2c_buses.values())
    print(
        "PINMUX VALIDATION PASS: "
        f"289/289 balls verified ({active_ports} active + {spare_ports} spare ports + {len(ded_entries)} dedicated), "
        f"{len(irq_owners)} unique IRQs ({len(mandatory_ds_wake)} -DS wake), "
        f"{len(i2c_buses)} I2C buses / {total_i2c_devs} devices (0 collisions), "
        f"{len(pb_gpios)}/{len(pb_gpios)} power_budget GPIOs covered, "
        f"100% specialty_modules.json & Table 1.17 match."
    )
    return 0


if __name__ == "__main__":
    sys.exit(check_pinmux())
