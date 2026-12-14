#!/usr/bin/env python3
"""Mathematically validate the Rev 1 2S LiPo + USB-C PD power & thermal budget.

Cross-checks specs/power_budget.json against specs/specialty_modules.json and
verifies:
  1. Zero 5.5 V-max regulators on 2S VSYS (6.0-8.8 V).
  2. Every rail's converter headroom, current cap, and cascade budget.
  3. TPS3808G01 2S UVLO divider worst-case corners (> 6.0 V pack cutoff).
  4. TPS651851 EPD HV rail absolute-max span (VGH - VGL <= 45 V).
  5. Battery runtime math across all portable operating modes.
  6. Class-AB balanced desktop audio math, PD wattage margins, charge-shedding,
     and 35 C ambient enclosure thermal equilibrium.
  7. Zero 7-bit I2C address collisions per bus and globally.

Usage:
    python scripts/check_power_budget.py
"""

from __future__ import annotations

import json
import math
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POWER_JSON = ROOT / "specs" / "power_budget.json"
MODULES_JSON = ROOT / "specs" / "specialty_modules.json"


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def check_specialty_module_alignment(pb: dict, sm: dict) -> None:
    """Verify every rail in specialty_modules.json is covered in power_budget.json."""
    rails = pb["rails"]
    mods = sm["modules"]

    # Display EPD VDD + TPS651851 HV PMIC
    disp = mods["display_epd_touch_frontlight"]["display_panel"]
    epd_vdd = next(r for r in disp["rails"] if r["name"] == "EPD_VDD")
    assert rails["+3V3_EPD"]["max_current_a"] * 1000.0 >= epd_vdd["max_current_ma"]
    assert abs(rails["+3V3_EPD"]["nominal_v"] - epd_vdd["voltage_v"]) < 1e-6

    epd_hv = rails["EPD_HV_RAILS"]
    assert epd_hv["regulator_vin_min_v"] <= rails["+5V0_PERIPH"]["min_v"]
    assert epd_hv["regulator_vin_max_v"] >= rails["+5V0_PERIPH"]["max_v"]
    assert epd_hv["vgh_minus_vgl_v"] <= epd_hv["vgh_minus_vgl_abs_max_v"] - 3.0

    # Touch TT21100
    tp_rails = {r["name"]: r for r in mods["display_epd_touch_frontlight"]["touch_panel"]["rails"]}
    assert rails["+1V8_SYS"]["max_current_a"] * 1000.0 >= tp_rails["VDD_TOUCH_1V8"]["max_current_ma"]
    assert rails["+3V3_TP"]["max_current_a"] * 1000.0 >= tp_rails["VDDA_TP"]["max_current_ma"]

    # Frontlight provisional
    fl_mw = mods["display_epd_touch_frontlight"]["frontlight"]["provisional_driver_budget"]["max_power_mw_provisional"]
    assert rails["FL_LED_STRINGS"]["provisional_max_power_mw"] >= fl_mw

    # Bluetooth FSC-BT1058
    bt_rails = {r["name"]: r for r in mods["bluetooth_audio_sink"]["rails"]}
    assert rails["BT_VBAT_IN"]["max_current_a"] * 1000.0 >= bt_rails["BT_VBAT_IN"]["max_current_ma"]
    assert abs(rails["BT_VBAT_IN"]["nominal_v"] - bt_rails["BT_VBAT_IN"]["voltage_v"]) < 1e-6
    assert rails["BT_VBAT_IN"]["source"] != "VSYS", "BT_VBAT_IN must NEVER connect to 2S VSYS"
    assert rails["+3V3_AUDIO_DIG"]["max_current_a"] * 1000.0 >= bt_rails["BT_VDD_IO"]["max_current_ma"]

    # Rear Camera Pcam 5C
    cam_rails = {r["name"]: r for r in mods["rear_camera_csi2"]["rails"]}
    assert rails["CAM_3V3"]["max_current_a"] * 1000.0 >= cam_rails["CAM_3V3"]["max_current_ma"]
    assert rails["+1V8_MIPI_HOST"]["max_current_a"] * 1000.0 >= cam_rails["VCC18_MIPI_HOST"]["max_current_ma"]

    print("[PASS] Specialty module rail alignment (EPD, Touch, FL, BT, Camera)")


def check_rails_and_headroom(pb: dict) -> None:
    """Validate voltage headroom, 2S VSYS safety, and current caps on every rail."""
    rails = pb["rails"]
    vsys = rails["VSYS"]
    assert vsys["min_v"] == 6.0 and vsys["max_v"] == 8.8

    for name, rail in rails.items():
        if name == "VSYS":
            continue
        src_name = rail["source"]
        assert src_name in rails, f"Unknown source rail {src_name} for {name}"
        src = rails[src_name]

        # Enforce 2S safety: no 5.5 V-max IC directly on VSYS
        if src_name == "VSYS":
            assert rail["regulator_vin_max_v"] >= 15.0, (
                f"{name} ({rail['regulator_mpn']}) on 2S VSYS must be rated >= 15 V, "
                f"got {rail['regulator_vin_max_v']} V"
            )
            assert rail["regulator_vin_min_v"] <= vsys["min_v"], (
                f"{name} min Vin {rail['regulator_vin_min_v']} V exceeds VSYS_min {vsys['min_v']} V"
            )
        else:
            vin_lo = min(abs(src["min_v"]), abs(src["max_v"]))
            vin_hi = max(abs(src["min_v"]), abs(src["max_v"]))
            reg_lo = min(abs(rail["regulator_vin_min_v"]), abs(rail["regulator_vin_max_v"]))
            reg_hi = max(abs(rail["regulator_vin_min_v"]), abs(rail["regulator_vin_max_v"]))
            assert reg_lo <= vin_lo + 1e-6, (
                f"{name} ({rail['regulator_mpn']}) Vin_min {reg_lo} > {src_name}_min {vin_lo}"
            )
            assert reg_hi >= vin_hi - 1e-6, (
                f"{name} ({rail['regulator_mpn']}) Vin_max {reg_hi} < {src_name}_max {vin_hi}"
            )

        assert rail["allocated_peak_a"] <= rail["max_current_a"], (
            f"{name} allocated peak {rail['allocated_peak_a']} A > cap {rail['max_current_a']} A"
        )
        assert 0.30 <= rail["efficiency"] <= 1.0, f"Implausible efficiency on {name}"

    # Verify aggregate cascade current capacity on key shared rails
    # 1. +3V3_SYS peak simultaneous (MCU + SD + Radio burst + EPD logic + TP + AudioDig + XU316_0V9 input)
    xu_0v9_in_a = (
        rails["+0V9_XU316"]["nominal_v"]
        * rails["+0V9_XU316"]["allocated_peak_a"]
        / (rails["+0V9_XU316"]["efficiency"] * rails["+3V3_SYS"]["min_v"])
    )
    # Realistic worst simultaneous +3V3_SYS (without 200ms camera flash + max radio + max XU316 all at exact peak)
    sys33_typical_heavy_a = (
        rails["+3V3_MCU"]["allocated_peak_a"]
        + rails["+3V3_SD"]["allocated_peak_a"]
        + rails["+3V3_RADIO"]["allocated_peak_a"]
        + rails["+3V3_EPD"]["allocated_peak_a"]
        + rails["+3V3_TP"]["allocated_peak_a"]
        + rails["+3V3_AUDIO_DIG"]["allocated_peak_a"]
        + xu_0v9_in_a
    )
    assert sys33_typical_heavy_a < rails["+3V3_SYS"]["max_current_a"], (
        f"+3V3_SYS heavy concurrent load {sys33_typical_heavy_a:.3f} A exceeds 3.0 A buck cap"
    )

    # 2. +5V0_PERIPH covers CAM_3V3 + BT_VBAT_IN + TPS651851 HV input
    periph_5v_sum_a = (
        rails["CAM_3V3"]["allocated_peak_a"]
        + rails["BT_VBAT_IN"]["allocated_peak_a"]
        + (rails["EPD_HV_RAILS"]["nominal_v"] * rails["EPD_HV_RAILS"]["allocated_peak_a"])
        / (rails["EPD_HV_RAILS"]["efficiency"] * rails["+5V0_PERIPH"]["min_v"])
    )
    assert periph_5v_sum_a <= rails["+5V0_PERIPH"]["max_current_a"], (
        f"+5V0_PERIPH concurrent sum {periph_5v_sum_a:.3f} A > {rails['+5V0_PERIPH']['max_current_a']} A"
    )

    # 3. +5V5_AUDIO_PRE covers +5V0_AUDIO + -5V5_AUDIO_PRE input
    neg55_in_a = (
        abs(rails["-5V5_AUDIO_PRE"]["nominal_v"])
        * rails["-5V5_AUDIO_PRE"]["allocated_peak_a"]
        / (rails["-5V5_AUDIO_PRE"]["efficiency"] * rails["+5V5_AUDIO_PRE"]["min_v"])
    )
    pos55_sum_a = rails["+5V0_AUDIO"]["allocated_peak_a"] + neg55_in_a
    assert pos55_sum_a <= rails["+5V5_AUDIO_PRE"]["max_current_a"]

    print(
        f"[PASS] All {len(rails)} rails headroom & cascade caps "
        f"(+3V3_SYS heavy={sys33_typical_heavy_a:.3f} A <= 3.0 A, "
        f"+5V0_PERIPH={periph_5v_sum_a:.3f} A <= 1.0 A)"
    )


def check_2s_supervisor_corners(pb: dict) -> None:
    """Verify TPS3808G01 2S UVLO trip corners exceed 6.0 V pack cutoff."""
    sup = pb["control_and_i2c_contract"]["power_supervisor_divider"]
    r_top = sup["r_top_ohm"]
    r_bot = sup["r_bot_ohm"]
    vref = sup["vref_v"]
    vref_tol = sup["vref_tol"]
    r_corner = ((1.0 - sup["r_tol"]) * (1.0 - sup["r_tc_ppm_c"] * 1e-6 * 100.0),
                (1.0 + sup["r_tol"]) * (1.0 + sup["r_tc_ppm_c"] * 1e-6 * 100.0))

    trips = [
        vr * (1.0 + (r_top * ft) / (r_bot * fb)) + ileak * r_top * ft
        for vr, ft, fb, ileak in product(
            (vref * (1.0 - vref_tol), vref * (1.0 + vref_tol)),
            r_corner,
            r_corner,
            (-25e-9, 25e-9),
        )
    ]
    vmin, vmax = min(trips), max(trips)
    vnom = vref * (1.0 + r_top / r_bot)
    assert math.isclose(vnom, sup["nominal_trip_v"], rel_tol=1e-6)
    assert vmin > sup["pack_cutoff_v"], f"2S UVLO min {vmin:.4f} V <= pack cutoff {sup['pack_cutoff_v']} V"
    assert vmax < pb["battery_pack"]["nominal_voltage_v"] - 0.5, f"2S UVLO max {vmax:.4f} V too high"
    print(f"[PASS] TPS3808G01 2S UVLO corners: nom={vnom:.4f} V, range=[{vmin:.4f}, {vmax:.4f}] V > 6.00 V")


def check_battery_modes(pb: dict) -> None:
    """Validate battery mode power totals, runtime math, and pack discharge current."""
    pack = pb["battery_pack"]
    assert math.isclose(pack["nominal_energy_wh"], pack["nominal_voltage_v"] * pack["nominal_capacity_mah"] / 1000.0)
    usable_wh = pack["nominal_energy_wh"] * pack["usable_energy_factor"]
    assert math.isclose(usable_wh, pack["usable_energy_wh"], rel_tol=1e-6)

    print("  Battery Operating Modes:")
    for mode in pb["operating_modes"]:
        if mode["power_source"] != "battery_2s":
            continue
        load_w = sum(mode["subsystem_loads_mw"].values()) / 1000.0
        bat_w = load_w / mode["effective_conversion_eff"]
        assert math.isclose(bat_w, mode["battery_power_w"], abs_tol=1e-3), (
            f"Mode {mode['name']}: computed {bat_w:.4f} W != JSON {mode['battery_power_w']:.4f} W"
        )
        i_bat_worst_a = bat_w / pack["min_voltage_v"]
        assert i_bat_worst_a < pack["max_continuous_discharge_a"], (
            f"Mode {mode['name']} worst bat current {i_bat_worst_a:.3f} A > {pack['max_continuous_discharge_a']} A"
        )
        runtime_h = usable_wh / bat_w
        if mode["min_runtime_hours"] is not None:
            assert runtime_h >= mode["min_runtime_hours"], (
                f"Mode {mode['name']} runtime {runtime_h:.2f} h < target {mode['min_runtime_hours']} h"
            )
        print(
            f"    - {mode['name']:30s}: load={load_w:6.3f} W, bat={bat_w:6.3f} W, "
            f"Imax@6V={i_bat_worst_a:5.3f} A, runtime={runtime_h:7.2f} h"
        )
    print("[PASS] All battery operating modes, currents, and runtime targets")


def check_desktop_audio_pd_thermal(pb: dict) -> None:
    """Validate Class-AB balanced audio math, PD margins, and 35 C thermal equilibrium."""
    therm = pb["thermal_model"]
    pd_profiles = {p["name"]: p for p in pb["usb_pd_and_wetport"]["pd_profiles"]}

    print("  USB-PD Desktop Audio & Thermal Matrix (Tamb = 35 C):")
    for mode in pb["operating_modes"]:
        if mode["power_source"] != "usb_pd_15v_or_20v":
            continue
        vs = mode["rail_magnitude_v"]
        rl = mode["load_ohm"]
        p_ch = mode["pout_per_ch_w"]
        iq_leg = mode["bias_per_leg_ma"] / 1000.0
        eta_hp = mode["amp_dc_eff_conv"]
        dig_vsys_w = mode["digital_and_dac_vsys_w"]
        eta_chg = mode["charger_eff"]

        vrms_diff = math.sqrt(p_ch * rl)
        vpk_leg = vrms_diff * math.sqrt(2.0) / 2.0
        ip_load = vrms_diff * math.sqrt(2.0) / rl
        headroom = vs - vpk_leg
        assert headroom >= 2.5, f"{mode['name']} leg headroom {headroom:.2f} V < 2.5 V"

        # 4 BTL legs: Pdc_sig = 8 * Vs * Ip / pi; Pbias = 4 * 2 * Vs * Iq_leg
        p_dc_sig = 8.0 * vs * ip_load / math.pi
        p_bias = 4.0 * 2.0 * vs * iq_leg
        p_dc_amp = p_dc_sig + p_bias
        p_heat_amp = p_dc_amp - 2.0 * p_ch

        hp_vsys_w = p_dc_amp / eta_hp
        total_vsys_w = hp_vsys_w + dig_vsys_w
        pd_in_no_chg_w = total_vsys_w / eta_chg

        # Heat inside enclosure excludes 2 * p_ch delivered to external headphones
        heat_total_w = pd_in_no_chg_w - 2.0 * p_ch
        t_case_c = therm["ambient_max_c"] + heat_total_w * therm["enclosure_r_theta_ca_k_per_w"]
        assert t_case_c <= therm["max_continuous_case_temp_c"], (
            f"{mode['name']} case temp {t_case_c:.2f} C > {therm['max_continuous_case_temp_c']} C"
        )

        # Verify PD margins at 15V/3A (45W) with full charge, 20V/3A (60W), and 9V/3A (27W) shed
        p45_margin = pd_profiles["PD_15V_3A"]["max_power_w"] - (pd_in_no_chg_w + pd_profiles["PD_15V_3A"]["max_charge_w"])
        p60_margin = pd_profiles["PD_20V_3A"]["max_power_w"] - (pd_in_no_chg_w + pd_profiles["PD_20V_3A"]["max_charge_w"])
        p27_margin = pd_profiles["PD_9V_3A"]["max_power_w"] - (pd_in_no_chg_w + pd_profiles["PD_9V_3A"]["max_charge_w"])
        assert p45_margin > 3.0, f"{mode['name']} 45W PD margin too low: {p45_margin:.2f} W"
        assert p60_margin > 10.0, f"{mode['name']} 60W PD margin too low: {p60_margin:.2f} W"
        assert p27_margin > 1.0, f"{mode['name']} 27W PD shed margin too low: {p27_margin:.2f} W"

        print(
            f"    - {mode['name']:28s}: ±{vs:4.1f}V, {vrms_diff:5.2f}Vrms, "
            f"Pheat={heat_total_w:5.2f}W, Tcase={t_case_c:4.1f}C, "
            f"PD_in={pd_in_no_chg_w:5.2f}W, 45W_marg={p45_margin:4.2f}W"
        )

    assert pd_profiles["USB_5V_3A"]["desktop_hp_allowed"] is False
    print("[PASS] Desktop balanced Class-AB, PD wattage margin, and 35 C thermal checks")


def check_i2c_and_drops(pb: dict) -> None:
    """Verify zero 7-bit I2C collisions and explicit Rev 1 drop documentation."""
    devs = pb["control_and_i2c_contract"]["i2c_devices"]
    by_bus: dict[str, set[str]] = {}
    global_addrs: dict[str, str] = {}
    for d in devs:
        bus = d["bus"]
        addr = d["i2c_address_7bit"].lower()
        seen = by_bus.setdefault(bus, set())
        assert addr not in seen, f"I2C collision on {bus}: {addr}"
        seen.add(addr)
        assert addr not in global_addrs, (
            f"Global I2C address overlap {addr}: {global_addrs[addr]} vs {d['device']}"
        )
        global_addrs[addr] = d["device"]

    drops_text = " ".join(pb["rev1_drops"]).lower()
    for required_drop in ("speaker", "ceu", "nand", "it8951", "waveshare", "7.6 w", "tps63806"):
        assert required_drop in drops_text, f"Missing Rev 1 drop record for {required_drop!r}"
    assert pb["purchasing_authorized"] is False

    print(f"[PASS] I2C map ({len(devs)} devices across {len(by_bus)} buses, zero collisions) & Rev 1 drops")


def main() -> int:
    pb = load_json(POWER_JSON)
    sm = load_json(MODULES_JSON)
    check_specialty_module_alignment(pb, sm)
    check_rails_and_headroom(pb)
    check_2s_supervisor_corners(pb)
    check_battery_modes(pb)
    check_desktop_audio_pd_thermal(pb)
    check_i2c_and_drops(pb)
    print("ALL REV 1 POWER & THERMAL BUDGET CHECKS PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
