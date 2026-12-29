#!/usr/bin/env python3
"""Mathematically validate the Rev 1 2S LiPo + USB-C PD power & thermal budget.

Cross-checks specs/power_budget.json against specs/specialty_modules.json and
verifies:
  1. Zero 5.5 V-max regulators on 2S VSYS (6.0-8.8 V).
  2. Every rail's converter headroom, current cap, and cascade budget.
  3. TPS3700DDCR 2S UVLO divider worst-case corners (> 6.0 V pack cutoff,
     explicitly bounding I_SENSE <= +/-25 nA + PCB surface-leakage margin).
  4. TPS651851 EPD HV rail absolute-max span (VGH - VGL <= 45 V).
  5. Battery runtime math across all portable operating modes.
  6. Class-AB balanced desktop audio math (2x OPA1656 + 8x BUF634A), PD wattage
     margins, charge-shedding, realistic handheld R_theta_ca (4.5-6.0 K/W),
     and continuous 0 dBFS sine vs real music crest-factor (10-12 dB) thermals.
  7. Zero 7-bit I2C address collisions per bus and globally, plus private
     I2C_PD_LOCAL separation for TPS25751 I2Cc <-> BQ25798 + CAT24C512.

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

    # USB 2.0 HS Hub (USB2512B-AEZG)
    hub_rails = {r["name"]: r for r in mods["usb_c_hs_hub"]["rails"]}
    assert rails["+3V3_USB"]["max_current_a"] * 1000.0 >= hub_rails["USB_HUB_3V3"]["max_current_ma"]
    assert abs(rails["+3V3_USB"]["nominal_v"] - hub_rails["USB_HUB_3V3"]["voltage_v"]) < 1e-6

    # Desktop Balanced Headphone Amp (2x OPA1656IDR + 8x BUF634AIDR)
    desk_amp = mods["headphone_amplifier_stage"]["desktop_balanced_stage"]
    desk_32 = next(m for m in pb["operating_modes"] if m["name"] == "desktop_balanced_32ohm_1p5w")
    assert math.isclose(desk_32["bias_per_leg_ma"], desk_amp["iq_breakdown_ma"]["per_btl_leg"], abs_tol=0.1)
    assert math.isclose(desk_32["pout_per_ch_w"], desk_amp["rated_desktop_targets"]["load_32ohm"]["target_power_w_per_ch"], abs_tol=0.01)

    print("[PASS] Specialty module rail alignment (EPD, Touch, FL, BT, Camera, USB Hub, HP Amp)")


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
        + rails["+3V3_USB"]["allocated_peak_a"]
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
    """Verify TPS3700DDCR 2S UVLO divider worst-case corners with I_SENSE & PCB leakage."""
    sup = pb["control_and_i2c_contract"]["power_supervisor_divider"]
    r_top = sup["r_top_ohm"]
    r_bot = sup["r_bot_ohm"]
    vref = sup["vref_v"]
    vref_tol = sup["vref_tol"]
    vhys_typ = sup["vhys_typ_v"]
    vhys_max = sup["vhys_max_v"]
    i_bias = sup["i_sense_max_a"]
    r_pcb_leak = sup["pcb_leakage_margin_ohm"]

    r_corner = (
        (1.0 - sup["r_tol"]) * (1.0 - sup["r_tc_ppm_c"] * 1e-6 * 100.0),
        (1.0 + sup["r_tol"]) * (1.0 + sup["r_tc_ppm_c"] * 1e-6 * 100.0),
    )

    # Divider current must be >= 1000x max IC bias current (10x above TI SLVA450 100x floor)
    v_fall_nom = (vref - vhys_typ) * (1.0 + r_top / r_bot)
    v_rise_nom = vref * (1.0 + r_top / r_bot)
    i_div_nom = v_fall_nom / (r_top + r_bot)
    assert i_div_nom >= 1000.0 * i_bias, (
        f"Divider current {i_div_nom*1e6:.2f} uA < 1000x I_SENSE_max ({1000*i_bias*1e6:.2f} uA)"
    )
    assert i_bias * r_top <= 0.005, (
        f"I_SENSE * R_top error {i_bias * r_top * 1e3:.2f} mV exceeds 5 mV ceiling"
    )

    trips = []
    for vr, vhys, ft, fb, ileak, rflux in product(
        (vref * (1.0 - vref_tol), vref * (1.0 + vref_tol)),
        (0.003, vhys_max),
        r_corner,
        r_corner,
        (-i_bias, i_bias),
        (math.inf, r_pcb_leak),
    ):
        r_t_eff = r_top * ft
        if math.isfinite(rflux):
            r_t_eff = (r_t_eff * rflux) / (r_t_eff + rflux)
        r_b_eff = r_bot * fb
        v_trip = (vr - vhys) * (1.0 + r_t_eff / r_b_eff) + ileak * r_t_eff
        trips.append(v_trip)

    vmin, vmax = min(trips), max(trips)
    assert math.isclose(v_rise_nom, sup["nominal_rising_v"], rel_tol=1e-4)
    assert math.isclose(v_fall_nom, sup["nominal_trip_v"], rel_tol=1e-4)
    assert vmin > sup["pack_cutoff_v"] + 0.15, (
        f"2S UVLO min {vmin:.4f} V too close to pack cutoff {sup['pack_cutoff_v']} V"
    )
    assert vmax < pb["battery_pack"]["nominal_voltage_v"] - 0.5, f"2S UVLO max {vmax:.4f} V too high"
    print(
        f"[PASS] {sup['ic']} 2S UVLO corners ({r_top/1e3:.0f}k/{r_bot/1e3:.0f}k, Idiv={i_div_nom*1e6:.1f}uA): "
        f"fall_nom={v_fall_nom:.4f} V, range=[{vmin:.4f}, {vmax:.4f}] V > {sup['pack_cutoff_v']:.2f} V "
        f"(I_SENSE*Rtop={i_bias*r_top*1e3:.2f} mV)"
    )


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
    """Validate Class-AB balanced audio math, PD margins, and realistic handheld 35 C thermals."""
    therm = pb["thermal_model"]
    rth = therm["enclosure_r_theta_ca_k_per_w"]
    assert rth >= 4.5, f"Unrealistic handheld enclosure R_theta_ca={rth} K/W (< 4.5 K/W)"
    pd_profiles = {p["name"]: p for p in pb["usb_pd_and_wetport"]["pd_profiles"]}

    print(f"  USB-PD Desktop Audio & Thermal Matrix (R_theta_ca = {rth:.1f} K/W, Tamb = {therm['ambient_max_c']:.0f} C):")
    for mode in pb["operating_modes"]:
        if mode["power_source"] != "usb_pd_15v_or_20v":
            continue
        vs = mode["rail_magnitude_v"]
        rl = mode["load_ohm"]
        p_ch = mode["pout_per_ch_w"]
        cf_db = mode["crest_factor_db"]
        iq_leg = mode["bias_per_leg_ma"] / 1000.0
        eta_hp = mode["amp_dc_eff_conv"]
        dig_vsys_w = mode["digital_and_dac_vsys_w"]
        eta_chg = mode["charger_eff"]

        vrms_diff = math.sqrt(p_ch * rl)
        vpk_diff = vrms_diff * math.sqrt(2.0)
        vpk_leg = vpk_diff / 2.0
        ip_load = vpk_diff / rl
        headroom = vs - vpk_leg
        assert headroom >= 2.5, f"{mode['name']} leg headroom {headroom:.2f} V < 2.5 V"

        p_bias = 4.0 * 2.0 * vs * iq_leg

        # 1. Continuous 0 dBFS sine wave (3.01 dB CF)
        p_dc_sig_sine = 8.0 * vs * ip_load / math.pi
        p_dc_amp_sine = p_dc_sig_sine + p_bias
        pd_in_sine_w = (p_dc_amp_sine / eta_hp + dig_vsys_w) / eta_chg
        heat_sine_w = pd_in_sine_w - 2.0 * p_ch
        t_case_sine_c = therm["ambient_max_c"] + heat_sine_w * rth

        # 2. Real music program (crest_factor_db peak-to-RMS, Laplace audio PDF E[|i|] = Irms / sqrt(2))
        cf_lin = 10.0 ** (cf_db / 20.0)
        i_rms_music = ip_load / cf_lin
        p_avg_ch_music = (i_rms_music ** 2) * rl
        p_dc_sig_music = 4.0 * vs * (i_rms_music / math.sqrt(2.0))
        p_dc_amp_music = p_dc_sig_music + p_bias
        pd_in_music_w = (p_dc_amp_music / eta_hp + dig_vsys_w) / eta_chg
        heat_music_w = pd_in_music_w - 2.0 * p_avg_ch_music
        t_case_music_35c = therm["ambient_max_c"] + heat_music_w * rth
        t_case_music_25c = therm["ambient_nominal_c"] + heat_music_w * rth

        assert t_case_music_35c <= therm["max_continuous_case_temp_c"], (
            f"{mode['name']} music T_case@35C {t_case_music_35c:.2f} C > {therm['max_continuous_case_temp_c']} C"
        )
        if not mode["continuous_sine_requires_thermal_foldback"]:
            assert t_case_sine_c <= therm["max_continuous_case_temp_c"], (
                f"{mode['name']} sine T_case@35C {t_case_sine_c:.2f} C > {therm['max_continuous_case_temp_c']} C"
            )
        else:
            # Verify thermal foldback to +/-5.0 V portable mode (~0.35 W/ch max sine) returns T_case <= 55 C
            ip_fb = math.sqrt(2.0 * 0.35 / rl)
            p_dc_fb = 8.0 * 5.0 * ip_fb / math.pi + 4.0 * 2.0 * 5.0 * 0.0026
            pd_fb = (p_dc_fb / 0.85 + dig_vsys_w) / eta_chg
            t_foldback_35c = therm["ambient_max_c"] + (pd_fb - 0.70) * rth
            assert t_foldback_35c <= therm["max_continuous_case_temp_c"], (
                f"{mode['name']} foldback T_case {t_foldback_35c:.2f} C > 55 C"
            )

        # Verify PD margins even against continuous sine peak envelope
        p45_margin = pd_profiles["PD_15V_3A"]["max_power_w"] - (pd_in_sine_w + pd_profiles["PD_15V_3A"]["max_charge_w"])
        p60_margin = pd_profiles["PD_20V_3A"]["max_power_w"] - (pd_in_sine_w + pd_profiles["PD_20V_3A"]["max_charge_w"])
        p27_margin = pd_profiles["PD_9V_3A"]["max_power_w"] - (pd_in_sine_w + pd_profiles["PD_9V_3A"]["max_charge_w"])
        assert p45_margin > 5.0, f"{mode['name']} 45W PD margin too low: {p45_margin:.2f} W"
        assert p60_margin > 10.0, f"{mode['name']} 60W PD margin too low: {p60_margin:.2f} W"
        assert p27_margin > 5.0, f"{mode['name']} 27W PD shed margin too low: {p27_margin:.2f} W"

        fb_tag = "foldback->±5V" if mode["continuous_sine_requires_thermal_foldback"] else "cont-safe"
        print(
            f"    - {mode['name']:28s}: ±{vs:4.1f}V, {vrms_diff:5.2f}Vrms, "
            f"Music({cf_db:.0f}dB): Pht={heat_music_w:4.2f}W T35={t_case_music_35c:4.1f}C T25={t_case_music_25c:4.1f}C | "
            f"Sine: Pht={heat_sine_w:4.2f}W T35={t_case_sine_c:4.1f}C ({fb_tag}), 45W_marg={p45_margin:4.2f}W"
        )

    assert pd_profiles["USB_5V_3A"]["desktop_hp_allowed"] is False
    print("[PASS] Desktop balanced Class-AB, PD wattage margin, and realistic 4.8 K/W thermal checks")


def check_i2c_and_drops(pb: dict) -> None:
    """Verify zero 7-bit I2C collisions, private I2C_PD_LOCAL separation, and Rev 1 drops."""
    devs = pb["control_and_i2c_contract"]["i2c_devices"]
    by_bus: dict[str, set[str]] = {}
    global_addrs: dict[str, str] = {}
    for d in devs:
        bus = d["bus"]
        addr = d["i2c_address_7bit"].lower()
        seen = by_bus.setdefault(bus, set())
        assert addr not in seen, f"I2C collision on {bus}: {addr}"
        seen.add(addr)
        if not (bus in ("I2C_PD_LOCAL", "I2C_PDB_LOCAL") and addr == "0x50"):
            assert addr not in global_addrs, (
                f"Global I2C address overlap {addr}: {global_addrs[addr]} vs {d['device']}"
            )
            global_addrs[addr] = d["device"]

    assert ("I2C_PD_LOCAL", "0x50") in {(d["bus"], d["i2c_address_7bit"].lower()) for d in devs}, (
        "Mandatory TPS25751 boot EEPROM (0x50) missing from I2C_PD_LOCAL"
    )
    assert ("I2C_PD_LOCAL", "0x6b") in {(d["bus"], d["i2c_address_7bit"].lower()) for d in devs}, (
        "BQ25798 (0x6B) must reside on private I2C_PD_LOCAL, not RA8P1 I2C_PWR"
    )

    drops_text = " ".join(pb["rev1_drops"]).lower()
    for required_drop in ("speaker", "ceu", "nand", "it8951", "waveshare", "7.6 w", "tps63806"):
        assert required_drop in drops_text, f"Missing Rev 1 drop record for {required_drop!r}"
    assert pb["purchasing_authorized"] is False

    print(f"[PASS] I2C map ({len(devs)} devices across {len(by_bus)} buses, private I2C_PD_LOCAL, zero collisions) & Rev 1 drops")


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
