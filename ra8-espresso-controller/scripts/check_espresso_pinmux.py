#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Brighton Sikarskie
"""Validate ra8-espresso-controller/specs/pinmux.json against RA8D2 289-BGA invariants (RA8FW-2088).

Enforces:
- Exact 289-ball accounting (199 port balls + 90 power/dedicated balls)
- Zero duplicate BGA balls, zero duplicate port names, zero duplicate signals
- Every non-GPIO/NC alternate function appears in Table 1.17 tokens for that pin
- Zero SDRAM pins allocated (RA8D2 uses 2 MB on-chip SRAM only)
- Zero 7-bit I2C address collisions per bus
- All mandatory M33 safety, HV control, sensor, display, ESP32-C6, encoder, and SWD signals present
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
import tempfile
from pathlib import Path

DEFAULT_SPECS = Path(__file__).resolve().parent.parent / "specs"
EXPECTED_TOTAL_BALLS = 289

SDRAM_FUNC_PREFIXES = ("SDCS", "SDCLK", "SDRAS", "SDCAS", "SDWE", "SDDQM", "CKE", "DQ")

REQUIRED_SIGNALS = (
    "AC_ZEROCROSS_IRQ",
    "BOILER_SSR_CTRL",
    "PUMP_TRIAC_CTRL",
    "SOLENOID_TRIAC_CTRL",
    "SAFETY_RELAY_EN",
    "WDT_HEARTBEAT_OUT",
    "HV_EN_SENSE_IN",
    "POEG_HV_FAULT_N",
    "BLDC_PWM_OUT",
    "BLDC_TACH_IN",
    "RTD_SPI_MISO",
    "RTD_SPI_MOSI",
    "RTD_SPI_SCK",
    "RTD_SPI_CS_N",
    "PRESSURE_ADC_IN",
    "VREF_5V_DIV_ADC",
    "SW_BREW_N",
    "SW_STEAM_N",
    "SW_POWER_N",
    "ENC_A",
    "ENC_B",
    "ENC_SW_N",
    "SCALE_I2C_SDA",
    "SCALE_I2C_SCL",
    "LCD_CLK",
    "LCD_VSYNC",
    "LCD_HSYNC",
    "LCD_DE",
    "LCD_BLEN",
    "LCD_RST_N",
    "TP_I2C_SDA",
    "TP_I2C_SCL",
    "TP_INT_N",
    "C6_SPI_SCK",
    "C6_SPI_MISO",
    "C6_SPI_MOSI",
    "C6_SPI_CS_N",
    "C6_RESET_N",
    "C6_BOOT_N",
    "SWDIO",
    "SWCLK",
)


def _check_port_entries(
    ports: list[dict[str, object]],
    seen_balls: set[str],
    errors: list[str],
) -> set[str]:
    seen_ports: set[str] = set()
    seen_signals: set[str] = set()
    for entry in ports:
        ball = str(entry["ball"])
        port = str(entry["port"])
        sig = str(entry["signal"])
        fn = str(entry["function"])
        tokens = entry.get("table_1_17_tokens", [])
        if ball in seen_balls:
            errors.append(f"Ball collision on {ball} ({port} / {sig})")
        seen_balls.add(ball)
        if port in seen_ports:
            errors.append(f"Duplicate port {port}")
        seen_ports.add(port)
        if sig in seen_signals:
            errors.append(f"Duplicate signal name {sig}")
        seen_signals.add(sig)
        if fn not in ("GPIO", "NC") and isinstance(tokens, list) and fn not in tokens:
            errors.append(f"{port} ({ball}) function {fn!r} not in Table 1.17 tokens {tokens}")
        if fn != "NC":
            sig_up = sig.upper()
            fn_up = fn.upper()
            if "SDRAM" in sig_up or any(fn_up.startswith(pfx) for pfx in SDRAM_FUNC_PREFIXES):
                errors.append(f"Forbidden SDRAM pin usage on {port} ({ball}): {sig} [{fn}]")
    return seen_signals


def _check_i2c_buses(i2c_buses: dict[str, object], errors: list[str]) -> None:
    for bus_name, bus in i2c_buses.items():
        if not isinstance(bus, dict):
            continue
        addrs: set[str] = set()
        for dev in bus.get("devices", []):
            addr = str(dev["addr_7bit"]).lower()
            if addr in addrs:
                errors.append(f"I2C address collision on {bus_name}: {addr}")
            addrs.add(addr)


def check_pinmux_data(data: dict[str, object]) -> list[str]:
    """Validate an in-memory pinmux dict (empty list means 100% pass)."""
    errors: list[str] = []

    ports = data.get("pinmux", [])
    dedicated = data.get("power_and_dedicated_balls", [])
    mcu = data.get("mcu", {})
    clock_tree = data.get("clock_tree", {})

    if not isinstance(ports, list) or not isinstance(dedicated, list) or not isinstance(mcu, dict):
        return ["Malformed pinmux structure"]

    if mcu.get("part_number") != "R7KA8D2KFLCAC":
        errors.append(f"Expected R7KA8D2KFLCAC, got {mcu.get('part_number')!r}")
    if len(ports) + len(dedicated) != EXPECTED_TOTAL_BALLS:
        errors.append(
            f"Expected {EXPECTED_TOTAL_BALLS} total balls, got {len(ports) + len(dedicated)}"
        )
    if isinstance(clock_tree, dict) and clock_tree.get("sdram_enabled") is True:
        errors.append("clock_tree.sdram_enabled must be false (ZERO SDRAM architecture)")

    seen_balls: set[str] = set()
    for entry in dedicated:
        ball = str(entry["ball"])
        if ball in seen_balls:
            errors.append(f"Duplicate dedicated ball: {ball}")
        seen_balls.add(ball)

    seen_signals = _check_port_entries(ports, seen_balls, errors)
    errors.extend(
        f"Missing mandatory signal: {req}" for req in REQUIRED_SIGNALS if req not in seen_signals
    )
    if isinstance(data.get("i2c_buses"), dict):
        _check_i2c_buses(data["i2c_buses"], errors)  # type: ignore[arg-type]
    return errors


def check_pinmux(pinmux_path: Path) -> list[str]:
    """Return a list of pinmux validation errors (empty means 100% pass)."""
    data = json.loads(pinmux_path.read_text(encoding="utf-8"))
    return check_pinmux_data(data)


def run_selftest(pinmux_path: Path) -> int:
    """Prove pinmux gate passes on live spec and catches SDRAM, ball, and I2C violations."""
    failures: list[str] = []
    live = json.loads(pinmux_path.read_text(encoding="utf-8"))
    live_errors = check_pinmux_data(live)
    if live_errors:
        failures.append(f"Live pinmux failed: {live_errors}")

    # Negative 1: SDRAM pin usage must fail
    sdram_bad = copy.deepcopy(live)
    for p in sdram_bad["pinmux"]:
        if p["function"] == "NC":
            p["signal"] = "SDRAM_DQ0"
            p["function"] = "GPIO"
            break
    if not check_pinmux_data(sdram_bad):
        failures.append("SDRAM pin negative fixture failed to trip gate")

    # Negative 2: Duplicate BGA ball must fail
    dup_bad = copy.deepcopy(live)
    dup_bad["pinmux"][1]["ball"] = dup_bad["pinmux"][0]["ball"]
    if not check_pinmux_data(dup_bad):
        failures.append("Duplicate BGA ball negative fixture failed to trip gate")

    # Negative 3: I2C 7-bit address collision must fail
    i2c_bad = copy.deepcopy(live)
    i2c_bad["i2c_buses"]["IIC1_TOUCH"]["devices"].append(
        {"name": "Colliding Sensor", "addr_7bit": "0x5D"}
    )
    if not check_pinmux_data(i2c_bad):
        failures.append("I2C address collision negative fixture failed to trip gate")

    # Negative 4: File-path roundtrip check
    with tempfile.TemporaryDirectory(prefix="espresso-pinmux-selftest-") as raw:
        tmp_file = Path(raw) / "pinmux.json"
        tmp_file.write_text(json.dumps(live), encoding="utf-8")
        if check_pinmux(tmp_file):
            failures.append("Clean pinmux temp file failed")

    if failures:
        for msg in failures:
            print(f"SELFTEST FAIL: {msg}", file=sys.stderr)
        return 1

    print(
        "PASS check_espresso_pinmux --selftest: live 289-BGA spec + negative fixtures "
        "(SDRAM ban, ball collision, I2C collision) verified."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for pinmux validation."""
    parser = argparse.ArgumentParser(description="Validate espresso RA8D2 289-BGA pinmux.")
    parser.add_argument("pinmux", nargs="?", type=Path, default=DEFAULT_SPECS / "pinmux.json")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)

    if args.selftest:
        return run_selftest(args.pinmux)

    errors = check_pinmux(args.pinmux)
    if errors:
        for err in errors:
            print(f"FAIL pinmux: {err}", file=sys.stderr)
        return 1
    print(
        f"PASS check_espresso_pinmux: {args.pinmux.name} "
        "(289 balls, 0 collisions, 0 SDRAM pins, all required signals locked)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
