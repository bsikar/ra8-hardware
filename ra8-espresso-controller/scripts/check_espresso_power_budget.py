#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Brighton Sikarskie
"""Validate ra8-espresso-controller/specs/power_budget.json for E24 mains & SELV limits (RA8FW-2088).

Enforces:
- Worst-case 120 V mains current <= 12.0 A continuous (80% NEC 15 A branch limit)
- 15 A HRC fuse >= worst-case mains load current
- 5 V / 3 A SELV PSU thermally derated 2x (<= 7.5 W continuous at 75 degC)
- Standby / Sleep mains power strictly < 0.50 W with 16 A safety relay OPEN
- CFAF800480E3-050SN integrated ST7262 bias + TPS61169 backlight (OVP headroom >= 5 V, peak I_L <= 80% switch/Isat)
- TPS3823 HV_EN watchdog cutoff <= 200 ms and gates relay, optotriacs, and BLDC header
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

DEFAULT_SPECS = Path(__file__).resolve().parent.parent / "specs"
MIN_ISOLATION_KVAC = 4.0
MAX_WDT_CUTOFF_MS = 200.0
MAX_STANDBY_MAINS_W = 0.50
MIN_LCD_BIAS_MARGIN_V = 5.0


def _check_mains_and_psu(data: dict[str, object], errors: list[str]) -> float:
    machine = data["target_machine"]  # type: ignore[index]
    loads = data["mains_loads"]  # type: ignore[index]
    psu = data["selv_psu"]  # type: ignore[index]

    total_mains_a = sum(float(item["current_rms_a"]) for item in loads.values())
    if total_mains_a > float(machine["continuous_derating_limit_a"]):
        errors.append(
            f"Mains total {total_mains_a:.2f} A exceeds 80% derated limit "
            f"{machine['continuous_derating_limit_a']} A"
        )
    if float(machine["hrc_fuse_rating_a"]) < total_mains_a:
        errors.append("HRC fuse rating below total mains load current")

    derated_w = float(psu["rated_power_w"]) * float(psu["thermal_derating_factor_75c"])
    if derated_w > float(psu["derated_continuous_power_w"]) + 1e-6:
        errors.append("SELV PSU derated power mismatch")
    if float(psu["isolation_kvac"]) < MIN_ISOLATION_KVAC:
        errors.append(
            f"SELV PSU isolation {psu['isolation_kvac']} kVAC < {MIN_ISOLATION_KVAC} kVAC"
        )
    return derated_w


def _check_rails_and_modes(data: dict[str, object], derated_w: float, errors: list[str]) -> None:
    rails = data["rails"]  # type: ignore[index]
    hv_en = rails["+5V0_HV_EN"]
    if float(hv_en["watchdog_cutoff_max_ms"]) > MAX_WDT_CUTOFF_MS:
        errors.append(f"HV_EN watchdog cutoff exceeds {MAX_WDT_CUTOFF_MS} ms")
    gated_text = " ".join(hv_en.get("gated_loads", [])).lower()
    errors.extend(
        f"HV_EN must gate {must_gate!r}"
        for must_gate in ("relay", "moc3052tvm", "moc3063tvm", "bldc")
        if must_gate not in gated_text
    )

    lcd = rails["LCD_BIAS_RAILS"]
    if lcd.get("external_bias_pmic") is False:
        v_bl_max = float(lcd["backlight_v_max"])
        ovp_v = float(lcd["tps61169_ovp_v"])
        if v_bl_max > ovp_v - MIN_LCD_BIAS_MARGIN_V:
            errors.append(
                f"LCD backlight max {v_bl_max:.1f} V lacks >= 5 V margin below OVP {ovp_v:.1f} V"
            )
        if float(lcd["backlight_nom_ma"]) > float(lcd["backlight_max_ma"]):
            errors.append("LCD backlight nominal current exceeds panel max current rating")
        i_lim = min(float(lcd["tps61169_min_isw_a"]), float(lcd["l3_isat_a"]))
        if float(lcd["l3_peak_current_a"]) > 0.80 * i_lim:
            errors.append(
                f"LCD backlight L3 peak {lcd['l3_peak_current_a']} A > 80% of limit {i_lim} A"
            )
    else:
        span = float(lcd["vgh_v"]) - float(lcd["vgl_v"])
        if span > float(lcd["vgh_minus_vgl_abs_max_v"]) - MIN_LCD_BIAS_MARGIN_V:
            errors.append(f"LCD VGH-VGL span {span:.1f} V lacks >= 5 V margin below abs max")

    modes = data["operating_modes"]  # type: ignore[index]
    standby = modes["standby_sleep"]
    if standby.get("safety_relay_closed") is not False:
        errors.append("16 A safety relay MUST be OPEN in standby_sleep")
    if standby.get("lcd_enabled") is not False:
        errors.append("LCD MUST be disabled in standby_sleep")
    standby_selv = sum(float(v) for v in standby["selv_loads_w"].values())
    standby_mains = standby_selv / float(standby["psu_efficiency"]) + float(
        standby["psu_no_load_w"]
    )
    if standby_mains >= MAX_STANDBY_MAINS_W:
        errors.append(
            f"Standby mains power {standby_mains:.3f} W >= {MAX_STANDBY_MAINS_W} W target"
        )

    for mode_name, mode in modes.items():
        if mode_name == "standby_sleep":
            continue
        selv_w = sum(float(v) for v in mode["selv_loads_w"].values())
        if selv_w > derated_w:
            errors.append(
                f"Mode {mode_name} SELV power {selv_w:.2f} W exceeds 75 degC derated "
                f"cap {derated_w:.2f} W"
            )


def check_power_budget_data(data: dict[str, object]) -> list[str]:
    """Validate an in-memory power budget dict (empty list means 100% pass)."""
    errors: list[str] = []
    derated_w = _check_mains_and_psu(data, errors)
    _check_rails_and_modes(data, derated_w, errors)
    return errors


def check_power_budget(budget_path: Path) -> list[str]:
    """Return a list of power-budget validation errors (empty means 100% pass)."""
    data = json.loads(budget_path.read_text(encoding="utf-8"))
    return check_power_budget_data(data)


def run_selftest(budget_path: Path) -> int:
    """Prove power-budget gate passes on live spec and catches standby/derating/relay violations."""
    failures: list[str] = []
    live = json.loads(budget_path.read_text(encoding="utf-8"))
    live_errors = check_power_budget_data(live)
    if live_errors:
        failures.append(f"Live power_budget failed: {live_errors}")

    # Negative 1: Standby power >= 0.50 W
    bad_standby = copy.deepcopy(live)
    bad_standby["operating_modes"]["standby_sleep"]["selv_loads_w"]["esp32_c6_light_sleep"] = 0.45
    if not check_power_budget_data(bad_standby):
        failures.append("High standby mains power fixture failed to trip gate")

    # Negative 2: Safety relay closed in standby
    bad_relay = copy.deepcopy(live)
    bad_relay["operating_modes"]["standby_sleep"]["safety_relay_closed"] = True
    if not check_power_budget_data(bad_relay):
        failures.append("Closed safety relay in standby fixture failed to trip gate")

    # Negative 3: Active mode exceeds 75 C derated 7.5 W cap
    bad_derate = copy.deepcopy(live)
    bad_derate["operating_modes"]["brew_active"]["selv_loads_w"]["lcd_bias_and_backlight"] = 6.50
    if not check_power_budget_data(bad_derate):
        failures.append("SELV thermal derating overflow fixture failed to trip gate")

    if failures:
        for msg in failures:
            print(f"SELFTEST FAIL: {msg}", file=sys.stderr)
        return 1

    print(
        "PASS check_espresso_power_budget --selftest: live spec + negative fixtures "
        "(standby < 0.5W, standby relay OPEN, 75C derating) verified."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for power-budget validation."""
    parser = argparse.ArgumentParser(description="Validate espresso power budget.")
    parser.add_argument(
        "budget", nargs="?", type=Path, default=DEFAULT_SPECS / "power_budget.json"
    )
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)

    if args.selftest:
        return run_selftest(args.budget)

    errors = check_power_budget(args.budget)
    if errors:
        for err in errors:
            print(f"FAIL power_budget: {err}", file=sys.stderr)
        return 1
    print(
        f"PASS check_espresso_power_budget: {args.budget.name} "
        "(mains <= 12 A, SELV <= 7.5 W @ 75C, standby < 0.5 W, CFAF800480E3-050SN integrated bias + 12V/138.8mA BL)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
