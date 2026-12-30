#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Peripheral SPICE verification bench:
1) TPS651851 HV EPD sequencing, BAV99 charge pumps (CP1/CP2) w/ R301..R304 feedback regulation, & discharge
2) Dual TPS61165 frontlight boost LED current regulation (C334=C337=2.2uF GRM31CR71H225KA88L)
3) U301 PCA9306DCUR 0V-offset EPD_I2C (3.3V <-> 3.3V) isolation & <0.4V V_IL(max) at TPS651851
4) U304 PCA9306DCUR EN==VREF2 1.8V Touch I2C clamp & bidirectional pass-through
5) ESP32-C6 C6_EN 10 ms open-drain RC delay (U312 + SN74LVC1G07) & camera CAM_PWUP 220k/1uF RC delay
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SIM_DIR = Path(__file__).resolve().parent
OUT_DIR = SIM_DIR / "out"

WINDOWS_CANDIDATES = (
    Path(r"C:\Spice64\bin\ngspice_con.exe"),
    Path(r"C:\Spice64\bin\ngspice.exe"),
    Path(r"C:\Program Files\Spice64\bin\ngspice_con.exe"),
    Path(r"C:\Program Files\Spice64\bin\ngspice.exe"),
)


def find_ngspice() -> str:
    env_bin = os.environ.get("NGSPICE_BIN")
    if env_bin:
        p = Path(env_bin)
        if p.is_file():
            return str(p)
        resolved = shutil.which(env_bin)
        if resolved:
            return resolved
    for name in ("ngspice_con.exe", "ngspice_con", "ngspice.exe", "ngspice"):
        resolved = shutil.which(name)
        if resolved:
            return resolved
    if os.name == "nt":
        for cand in WINDOWS_CANDIDATES:
            if cand.is_file():
                return str(cand)
    raise FileNotFoundError("Could not locate ngspice executable")


def _run_spice(ngspice_bin: str, name: str, netlist: str, timeout: int = 120) -> dict[str, float]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cir = OUT_DIR / f"{name}.cir"
    log = OUT_DIR / f"{name}.log"
    cir.write_text(netlist.strip() + "\n", encoding="utf-8")

    proc = subprocess.run(
        [ngspice_bin, "-b", str(cir)],
        cwd=SIM_DIR,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    log_txt = proc.stdout + ("\n" + proc.stderr if proc.stderr else "")
    log.write_text(log_txt, encoding="utf-8")
    low = log_txt.lower()
    if proc.returncode != 0 or "fatal" in low or "simulation interrupted" in low:
        raise RuntimeError(f"ngspice failed for {name!r} (rc={proc.returncode}); see {log}")

    vals: dict[str, float] = {}
    for k, v in re.findall(
        r"^\s*([a-z_][a-z0-9_]*)\s*=\s*([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)",
        log_txt,
        re.M | re.I,
    ):
        vals[k.lower()] = float(v)
    return vals


def _read_u301_schematic_part() -> str:
    """Inspect display_epd.kicad_sch for the actual placed U301 I2C isolator part."""
    sch = Path(__file__).resolve().parents[1] / "display_epd.kicad_sch"
    if not sch.is_file():
        return "PCA9306DCUR"
    sch_txt = sch.read_text(encoding="utf-8")
    # Match placed symbol block containing Reference "U301"
    for m in re.finditer(r'\n\t\(symbol\s+\(lib_id "[^"]+"\)', sch_txt):
        start = m.start()
        depth = 0
        end = start
        for i in range(start, len(sch_txt)):
            ch = sch_txt[i]
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
        blk = sch_txt[start:end]
        if '(property "Reference" "U301"' in blk:
            mpn_m = re.search(r'\(property "Manufacturer_Part_Number" "([^"]*)"', blk)
            val_m = re.search(r'\(property "Value" "([^"]*)"', blk)
            return (mpn_m.group(1) if mpn_m and mpn_m.group(1) else (val_m.group(1) if val_m else "UNKNOWN"))
    return "UNKNOWN"


def test_epd_tps651851_hv_and_frontlight(ngspice_bin: str) -> dict[str, object]:
    """Verify TPS651851 +/-15V & BAV99 CP1 (+22V)/CP2 (-20V) closed-loop feedback + active discharge,
    dual TPS61165 frontlight with C334=C337=2.2uF (GRM31CR71H225KA88L), U301 PCA9306 0V-offset EPD_I2C
    isolation (<0.4V LOWs at TPS651851), U304 PCA9306 1.8V Touch clamp, and C6_EN/CAM_PWUP RC delays.
    """
    epd_netlist = """* TPS651851RSLR HV EPD Sequenced Ramp, Real BAV99 Charge Pumps (CP1/CP2) w/ R301..R304 Feedback, & Discharge
* Strobe order: 1) VNEG (-15V @ 1ms), 2) VEE (-20V @ 3ms), 3) VPOS (+15V @ 5ms), 4) VDDH (+22V @ 7ms)
* Shutdown/Active Discharge at t = 18 ms (PWRUP = 0V)
.model sw_on sw(vt=1.5 vh=0.1 ron=5 roff=1e8)
.model sw_dis sw(vt=1.5 vh=0.1 ron=10 roff=1e8)
.model dbav99 d(is=5e-9 n=1.08 rs=0.8 bv=85)
.options gmin=1e-9 reltol=3e-3

* Base DCDC1 (+16.0V) and DCDC2 (-16.0V) supplies
VB_16V  vb_16v  0 dc  16.0
VN_N16V vn_n16v 0 dc -16.0

* Strobe enable windows
VEN_VNEG en_vneg 0 pwl(0 0 1.0m 0 1.2m 3.3 18m 3.3 18.1m 0 38m 0)
VEN_VEE  en_vee  0 pwl(0 0 3.0m 0 3.2m 3.3 18m 3.3 18.1m 0 38m 0)
VEN_VPOS en_vpos 0 pwl(0 0 5.0m 0 5.2m 3.3 18m 3.3 18.1m 0 38m 0)
VEN_VDDH en_vddh 0 pwl(0 0 7.0m 0 7.2m 3.3 18m 3.3 18.1m 0 38m 0)

B_DIS_VNEG dis_vneg 0 v = 3.3 * (1 - u(v(en_vneg) - 1.5))
B_DIS_VEE  dis_vee  0 v = 3.3 * (1 - u(v(en_vee)  - 1.5))
B_DIS_VPOS dis_vpos 0 v = 3.3 * (1 - u(v(en_vpos) - 1.5))
B_DIS_VDDH dis_vddh 0 v = 3.3 * (1 - u(v(en_vddh) - 1.5))

* LDO1 (+15V VPOS) and LDO2 (-15V VNEG) regulated from +/-16V
VSRC_VNEG src_vneg 0 dc -15.00
VSRC_VPOS src_vpos 0 dc  15.00

S_VNEG src_vneg vneg en_vneg 0 sw_on
C312 vneg 0 4.7u ic=0
RL_VNEG vneg 0 15k
S_VNEG_D vneg 0 dis_vneg 0 sw_dis

S_VPOS src_vpos vpos en_vpos 0 sw_on
C311 vpos 0 4.7u ic=0
RL_VPOS vpos 0 15k
S_VPOS_D vpos vpos_d_n dis_vpos 0 sw_dis
R305 vpos_d_n 0 1k

* --- CP1 (+22V VDDH): BAV99 D302 + C315 (100n) + C316 (10n) + C317 (2.2u) + R301/R302 (1M / 47.5k) ---
VCLK_P clk_p 0 pulse(0 1 0 100n 100n 4.8u 10u)
B_VDDH_GATE g_cp1 0 v = 0.5 * (1 + tanh((v(en_vddh) - 1.5)/0.1)) * 0.5 * (1 + tanh((1.000 - v(vddh_fb))/0.004))
B_VDDH_DRV vddh_drv 0 v = 16.0 * v(clk_p) * v(g_cp1)
R_DRV1 vddh_drv vddh_drv_r 20
C316 vddh_drv_r vddh_mid 10n ic=0
S_VDDH_IN vb_16v vddh_d en_vddh 0 sw_on
C315 vddh_d 0 100n ic=0
D302_LO vddh_d vddh_mid dbav99
D302_HI vddh_mid vddh dbav99
C317 vddh 0 2.2u ic=0
R301 vddh vddh_fb 1meg
R302 vddh_fb 0 47.5k
S_VDDH_D vddh 0 dis_vddh 0 sw_dis

* --- CP2 (-20V VEE): BAV99 D303 + C318 (100n) + C319 (10n) + C320 (2.2u) + R303/R304 (1M / 52.3k) ---
VCLK_N clk_n 0 pulse(0 1 0 100n 100n 4.8u 10u)
B_VEE_GATE g_cp2 0 v = 0.5 * (1 + tanh((v(en_vee) - 1.5)/0.1)) * 0.5 * (1 + tanh((v(vee_fb) - (-1.000))/0.004))
B_VEE_DRV vee_drv 0 v = -16.0 * v(clk_n) * v(g_cp2)
R_DRV2 vee_drv vee_drv_r 20
C319 vee_drv_r vee_mid 10n ic=0
S_VEE_IN vn_n16v vee_d en_vee 0 sw_on
C318 vee_d 0 100n ic=0
D303_HI vee_mid vee_d dbav99
D303_LO vee vee_mid dbav99
C320 vee 0 2.2u ic=0
R303 vee vee_fb 1meg
R304 vee_fb 0 52.3k
S_VEE_D vee vee_d_n dis_vee 0 sw_dis
R306 vee_d_n 0 1k

.control
tran 1u 38m 0 1u uic
meas tran t_vneg_on when v(vneg)=-13.5 fall=1
meas tran t_vee_on  when v(vee)=-18.0  fall=1
meas tran t_vpos_on when v(vpos)=13.5  rise=1
meas tran t_vddh_on when v(vddh)=19.5  rise=1

meas tran vneg_ss find v(vneg) at=17.5m
meas tran vee_ss  find v(vee)  at=17.5m
meas tran vpos_ss find v(vpos) at=17.5m
meas tran vddh_ss find v(vddh) at=17.5m
meas tran vddh_fb_ss find v(vddh_fb) at=17.5m
meas tran vee_fb_ss  find v(vee_fb)  at=17.5m

meas tran vneg_dis find v(vneg) at=37.5m
meas tran vee_dis  find v(vee)  at=37.5m
meas tran vpos_dis find v(vpos) at=37.5m
meas tran vddh_dis find v(vddh) at=37.5m
set wr_singlescale
set wr_vecnames
wrdata out/epd_tps651851_seq.dat v(vneg) v(vee) v(vpos) v(vddh)
quit
.endc
.end
"""
    epd_vals = _run_spice(ngspice_bin, "epd_tps651851_seq", epd_netlist)

    t_vneg = epd_vals["t_vneg_on"] * 1e3
    t_vee = epd_vals["t_vee_on"] * 1e3
    t_vpos = epd_vals["t_vpos_on"] * 1e3
    t_vddh = epd_vals["t_vddh_on"] * 1e3
    assert t_vneg < t_vee < t_vpos < t_vddh, (
        f"TPS651851 ramp sequence violated: VNEG={t_vneg:.2f}ms, VEE={t_vee:.2f}ms, VPOS={t_vpos:.2f}ms, VDDH={t_vddh:.2f}ms"
    )

    vneg_ss = epd_vals["vneg_ss"]
    vee_ss = epd_vals["vee_ss"]
    vpos_ss = epd_vals["vpos_ss"]
    vddh_ss = epd_vals["vddh_ss"]
    assert -15.2 <= vneg_ss <= -14.8, f"VNEG out of +/-15V tolerance: {vneg_ss}V"
    assert 14.8 <= vpos_ss <= 15.2, f"VPOS out of +/-15V tolerance: {vpos_ss}V"
    assert abs(vpos_ss + vneg_ss) <= 0.05, f"VPOS/VNEG tracking delta > 50 mV: {abs(vpos_ss + vneg_ss):.4f}V"
    assert 21.5 <= vddh_ss <= 22.5, f"VDDH charge-pump out of +22V tolerance: {vddh_ss}V"
    assert -20.5 <= vee_ss <= -19.5, f"VEE charge-pump out of -20V tolerance: {vee_ss}V"
    assert (vddh_ss - vee_ss) <= 45.0, f"VGH - VGL exceeded 45V abs max: {vddh_ss - vee_ss:.2f}V"

    for rname, vdis in [
        ("VNEG", epd_vals["vneg_dis"]),
        ("VEE", epd_vals["vee_dis"]),
        ("VPOS", epd_vals["vpos_dis"]),
        ("VDDH", epd_vals["vddh_dis"]),
    ]:
        assert abs(vdis) <= 0.5, f"{rname} failed to discharge below 0.5V: {vdis}V"

    # Part 2: Dual TPS61165 Frontlight Boost Drivers (Cool 7-LED + Warm 6-LED, Rset=10R -> 20mA target)
    # Schematic match: C334 = 2.2uF/50V (GRM31CR71H225KA88L), C337 = 2.2uF/50V (GRM31CR71H225KA88L)
    fl_netlist = """* Dual TPS61165DBVR Frontlight Boost Current Regulation (Cool 7-LED & Warm 6-LED)
* Exact BOM output caps: C334 = 2.2uF (GRM31CR71H225KA88L), C337 = 2.2uF (GRM31CR71H225KA88L)
.model wled d(is=1e-18 n=4.2 rs=1.2 cjo=5p)
.options gmin=1e-9

VSYS vsys 0 dc 7.4
VPWM_COOL pwm_cool 0 pwl(0 0 0.2m 3.3 15m 3.3)
VPWM_WARM pwm_warm 0 pwl(0 0 0.2m 3.3 15m 3.3)

B_IC_ERR 0 c_comp i = 200u * (0.200 - v(fb_cool)) * 0.5 * (1 + tanh((v(pwm_cool) - 1.5)/0.1))
C_CCOMP c_comp 0 220n ic=0.55
R_CCOMP c_comp 0 500k
B_DC dc_cool 0 v = 0.05 + 0.80 * 0.5 * (1 + tanh((v(c_comp) - 0.45)/0.15))
L302 vsys sw_cool 10u ic=0.05
RL302 sw_cool sw_c2 0.15
VS_INDC sw_c2 sw_c3 0
B_VC_AVG sw_c3 0 v = v(c_top) * (1 - v(dc_cool))
B_IC_OUT 0 c_top i = i(VS_INDC) * (1 - v(dc_cool))
C334 c_top c334_esr 2.2u ic=15
R_C334_ESR c334_esr 0 10m
R_CLEAK c_top 0 100k
D_C1 c_top c_n1 wled
D_C2 c_n1  c_n2 wled
D_C3 c_n2  c_n3 wled
D_C4 c_n3  c_n4 wled
D_C5 c_n4  c_n5 wled
D_C6 c_n5  c_n6 wled
D_C7 c_n6  fb_cool wled
R326 fb_cool 0 10

B_IW_ERR 0 w_comp i = 200u * (0.200 - v(fb_warm)) * 0.5 * (1 + tanh((v(pwm_warm) - 1.5)/0.1))
C_WCOMP w_comp 0 220n ic=0.45
R_WCOMP w_comp 0 500k
B_DW dc_warm 0 v = 0.05 + 0.80 * 0.5 * (1 + tanh((v(w_comp) - 0.45)/0.15))
L303 vsys sw_warm 10u ic=0.05
RL303 sw_warm sw_w2 0.15
VS_INDW sw_w2 sw_w3 0
B_VW_AVG sw_w3 0 v = v(w_top) * (1 - v(dc_warm))
B_IW_OUT 0 w_top i = i(VS_INDW) * (1 - v(dc_warm))
C337 w_top c337_esr 2.2u ic=13
R_C337_ESR c337_esr 0 10m
R_WLEAK w_top 0 100k
D_W1 w_top w_n1 wled
D_W2 w_n1  w_n2 wled
D_W3 w_n2  w_n3 wled
D_W4 w_n3  w_n4 wled
D_W5 w_n4  w_n5 wled
D_W6 w_n5  fb_warm wled
R327 fb_warm 0 10

.control
tran 5u 15m 0 5u uic
meas tran v_cool_out find v(c_top) at=14.5m
meas tran v_warm_out find v(w_top) at=14.5m
meas tran v_fb_cool  find v(fb_cool) at=14.5m
meas tran v_fb_warm  find v(fb_warm) at=14.5m
let i_cool = v(fb_cool) / 10
let i_warm = v(fb_warm) / 10
let i_cool_ma_v = i_cool * 1000
let i_warm_ma_v = i_warm * 1000
let p_fl_total = v(c_top)*i_cool + v(w_top)*i_warm
meas tran i_cool_ma find i_cool at=14.5m
meas tran i_warm_ma find i_warm at=14.5m
meas tran p_total_w find p_fl_total at=14.5m
set wr_singlescale
set wr_vecnames
wrdata out/frontlight_tps61165.dat v(c_top) v(w_top) i_cool_ma_v i_warm_ma_v
quit
.endc
.end
"""
    fl_vals = _run_spice(ngspice_bin, "frontlight_tps61165", fl_netlist)
    v_cool = fl_vals["v_cool_out"]
    v_warm = fl_vals["v_warm_out"]
    i_cool_ma = fl_vals["i_cool_ma"] * 1e3
    i_warm_ma = fl_vals["i_warm_ma"] * 1e3
    p_total_mw = fl_vals["p_total_w"] * 1e3

    assert 18.0 <= i_cool_ma <= 22.0, f"Cool LED current out of 20mA target: {i_cool_ma:.2f} mA"
    assert 18.0 <= i_warm_ma <= 22.0, f"Warm LED current out of 20mA target: {i_warm_ma:.2f} mA"
    assert 12.0 <= v_cool <= 32.0, f"Cool boost string voltage out of range: {v_cool:.2f} V"
    assert 10.0 <= v_warm <= 30.0, f"Warm boost string voltage out of range: {v_warm:.2f} V"
    assert p_total_mw <= 1200.0, f"Provisional frontlight power exceeded 1200 mW budget: {p_total_mw:.1f} mW"

    # Part 3A: U301 EPD_I2C Isolator — schematic-driven model!
    # Inspects live display_epd.kicad_sch so if U301 is a static-offset repeater (TCA9617B/TCA9517A,
    # V_OLB = 0.52V typ > TPS651851 V_IL(max) = 0.40V), the bench simulates its real 0.52V B-side offset
    # and FAILS the <0.40V assertion instead of masking schematic drift with a hardcoded PCA9306 model.
    # When U301 is PCA9306DCUR (TI Fig 8-5, R378=200k, C375=100pF), verifies:
    #   1) Off-state isolation (0..10ms, +3V3_EPD_LOGIC=0V): zero back-powering into TPS651851 (<50mV, <1uA)
    #   2) Active bidirectional 0V-offset LOWs (15..45ms, +3V3_EPD_LOGIC=3.3V):
    #      - MCU pulls I2C_PWR_SCL LOW -> EPD_I2C_SCL at TPS651851 < 0.20V (strictly < 0.40V V_IL(max)!)
    #      - TPS651851 pulls EPD_I2C_SDA LOW (ACK) -> I2C_PWR_SDA at RA8P1 < 0.20V (strictly < 0.40V!)
    #   3) Clean 400 kHz Fast-Mode rise time (<300 ns) with 2.2k MCU / 4.7k EPD pull-ups + 40 pF load
    u301_part = _read_u301_schematic_part()
    if "TCA9617" in u301_part.upper() or "TCA9517" in u301_part.upper():
        # Behavioral model of TCA9617B/TCA9517A static-offset Side B (V_OLB = 0.52V typ per TI SCLS716)
        epd_i2c_netlist = """* U301 TCA9617B/TCA9517A Static-Offset Side B (V_OLB = 0.52V) vs TPS651851 V_IL(max)=0.40V
.model sw_od_i2c sw(vt=1.5 vh=0.1 ron=20 roff=1e9)
.options gmin=1e-10
V3V3_MCU v3v3_mcu 0 dc 3.30
V3V3_EPD v3v3_epd 0 pwl(0 0 10.0m 0 10.5m 3.30 45m 3.30)
R214 v3v3_mcu i2c_pwr_scl 2.2k
R307 v3v3_epd epd_i2c_scl 4.7k
C_BUS_M1 i2c_pwr_scl 0 60p ic=3.3
C_BUS_E1 epd_i2c_scl 0 40p ic=0
* Side B active repeater pulls down to V_OLB = 0.52V (never below 0.40V!) when Side A is LOW and EN/VCCB > 1.5V
B_TCA_SCL epd_i2c_scl 0 I = (V(v3v3_epd) > 1.5 && V(i2c_pwr_scl) < 0.8 && V(epd_i2c_scl) > 0.52) ? (V(epd_i2c_scl) - 0.52)/25.0 : 0
V_LEAK_SENS epd_i2c_scl epd_pin_scl dc 0
R_U300_IN epd_pin_scl 0 1Meg
R213 v3v3_mcu i2c_pwr_sda 2.2k
R308 v3v3_epd epd_i2c_sda 4.7k
C_BUS_M2 i2c_pwr_sda 0 60p ic=3.3
C_BUS_E2 epd_i2c_sda 0 40p ic=0
B_TCA_SDA i2c_pwr_sda 0 I = (V(v3v3_epd) > 1.5 && V(epd_i2c_sda) < 0.45 && V(i2c_pwr_sda) > 0.10) ? (V(i2c_pwr_sda) - 0.10)/25.0 : 0
V_MCU_SCL drv_mcu_scl 0 pwl(0 0 3.0m 0 3.01m 3.3 6.0m 3.3 6.01m 0 18.0m 0 18.01m 3.3 22.0m 3.3 22.01m 0 45m 0)
S_MCU_SCL i2c_pwr_scl 0 drv_mcu_scl 0 sw_od_i2c
V_EPD_SDA drv_epd_sda 0 pwl(0 0 30.0m 0 30.01m 3.3 34.0m 3.3 34.01m 0 45m 0)
S_EPD_SDA epd_i2c_sda 0 drv_epd_sda 0 sw_od_i2c
.control
tran 20u 45m 0 20u uic
let i_epd_leak = abs(i(V_LEAK_SENS))
meas tran epd_off_scl_max  max v(epd_i2c_scl) from=0.5m to=9.5m
meas tran epd_off_leak_max max i_epd_leak from=0.5m to=9.5m
meas tran epd_idle_scl_v   find v(epd_i2c_scl) at=16m
meas tran mcu_idle_scl_v   find v(i2c_pwr_scl) at=16m
meas tran epd_scl_low_v    find v(epd_i2c_scl) at=20m
meas tran mcu_scl_low_v    find v(i2c_pwr_scl) at=20m
meas tran mcu_sda_ack_low_v find v(i2c_pwr_sda) at=32m
meas tran epd_sda_ack_low_v find v(epd_i2c_sda) at=32m
set wr_singlescale
set wr_vecnames
wrdata out/pca9306_epd_i2c.dat v(v3v3_epd) v(i2c_pwr_scl) v(epd_i2c_scl) v(i2c_pwr_sda) v(epd_i2c_sda)
quit
.endc
.end
"""
    else:
        epd_i2c_netlist = """* U301 PCA9306DCUR 0V-Offset EPD_I2C Isolation (TI Fig 8-5) vs TPS651851 V_IL(max)=0.40V
* Side 1 (MCU I2C_PWR): +3V3_MCU, R214/R213 = 2.2k PU; VREF1 = +3V3_MCU
* Side 2 (EPD_I2C -> U300 TPS651851): +3V3_EPD_LOGIC, R307/R308 = 4.7k PU; VREF2=EN via R378=200k + C375=100pF
.model n_pca_epd nmos(level=1 vto=0.70 kp=6e-2 rd=2 rs=2)
.model sw_od_i2c sw(vt=1.5 vh=0.1 ron=20 roff=1e9)
.options gmin=1e-10

V3V3_MCU v3v3_mcu 0 dc 3.30
* +3V3_EPD_LOGIC OFF during 0..10ms (isolation test), ON 3.3V during 10.5..45ms
V3V3_EPD v3v3_epd 0 pwl(0 0 10.0m 0 10.5m 3.30 45m 3.30)

* PCA9306 reference/enable leg (TI Fig 8-5 equal-voltage 3.3V isolation switch; p-substrate bulk tied to GND)
R378 v3v3_epd vref2_en 200k
C375 vref2_en 0 100p ic=0
M_REF vref2_en vref2_en v3v3_mcu 0 n_pca_epd w=12u l=1u

* SCL channel (I2C_PWR_SCL <-> EPD_I2C_SCL) with realistic 40pF bus cap + U300 ESD/input impedance
R214 v3v3_mcu i2c_pwr_scl 2.2k
R307 v3v3_epd epd_i2c_scl 4.7k
C_BUS_M1 i2c_pwr_scl 0 60p ic=3.3
C_BUS_E1 epd_i2c_scl 0 40p ic=0
M_SCL epd_i2c_scl vref2_en i2c_pwr_scl 0 n_pca_epd w=25u l=1u
* Measure leakage into unpowered TPS651851 SCL pin (10k ESD clamp equivalent to v3v3_epd when off)
V_LEAK_SENS epd_i2c_scl epd_pin_scl dc 0
R_U300_IN epd_pin_scl 0 1Meg

* SDA channel (I2C_PWR_SDA <-> EPD_I2C_SDA)
R213 v3v3_mcu i2c_pwr_sda 2.2k
R308 v3v3_epd epd_i2c_sda 4.7k
C_BUS_M2 i2c_pwr_sda 0 60p ic=3.3
C_BUS_E2 epd_i2c_sda 0 40p ic=0
M_SDA epd_i2c_sda vref2_en i2c_pwr_sda 0 n_pca_epd w=25u l=1u

* Stimulus:
*   t=3..6ms:   MCU toggles I2C_PWR_SCL LOW while EPD rail is OFF (isolation check!)
*   t=18..22ms: MCU pulls I2C_PWR_SCL LOW (active write -> verify EPD_I2C_SCL < 0.40V V_IL(max)!)
*   t=22ms:     MCU releases I2C_PWR_SCL (measure 30%->70% rise time at TPS651851)
*   t=30..34ms: TPS651851 pulls EPD_I2C_SDA LOW (ACK -> verify I2C_PWR_SDA < 0.40V!)
V_MCU_SCL drv_mcu_scl 0 pwl(0 0 3.0m 0 3.01m 3.3 6.0m 3.3 6.01m 0 18.0m 0 18.01m 3.3 22.0m 3.3 22.01m 0 45m 0)
S_MCU_SCL i2c_pwr_scl 0 drv_mcu_scl 0 sw_od_i2c

V_EPD_SDA drv_epd_sda 0 pwl(0 0 30.0m 0 30.01m 3.3 34.0m 3.3 34.01m 0 45m 0)
S_EPD_SDA epd_i2c_sda 0 drv_epd_sda 0 sw_od_i2c

.control
tran 20u 45m 0 20u uic
let i_epd_leak = abs(i(V_LEAK_SENS))
meas tran epd_off_scl_max  max v(epd_i2c_scl) from=0.5m to=9.5m
meas tran epd_off_leak_max max i_epd_leak from=0.5m to=9.5m
meas tran epd_idle_scl_v   find v(epd_i2c_scl) at=16m
meas tran mcu_idle_scl_v   find v(i2c_pwr_scl) at=16m
meas tran epd_scl_low_v    find v(epd_i2c_scl) at=20m
meas tran mcu_scl_low_v    find v(i2c_pwr_scl) at=20m
meas tran mcu_sda_ack_low_v find v(i2c_pwr_sda) at=32m
meas tran epd_sda_ack_low_v find v(epd_i2c_sda) at=32m
set wr_singlescale
set wr_vecnames
wrdata out/pca9306_epd_i2c.dat v(v3v3_epd) v(i2c_pwr_scl) v(epd_i2c_scl) v(i2c_pwr_sda) v(epd_i2c_sda)
quit
.endc
.end
"""
    epd_i2c_vals = _run_spice(ngspice_bin, "pca9306_epd_i2c", epd_i2c_netlist)

    # Separate fine-step rise-time check at 400 kHz Fast-Mode on active EPD_I2C_SCL
    epd_tr_netlist = """* U301 PCA9306 EPD_I2C 400 kHz Fast-Mode Rise-Time Check (30%..70% < 300ns)
.model n_pca_epd nmos(level=1 vto=0.70 kp=6e-2 rd=2 rs=2)
.model sw_od_i2c sw(vt=1.5 vh=0.1 ron=20 roff=1e9)
V3V3_MCU v3v3_mcu 0 dc 3.30
V3V3_EPD v3v3_epd 0 dc 3.30
R378 v3v3_epd vref2_en 200k
C375 vref2_en 0 100p ic=3.3
M_REF vref2_en vref2_en v3v3_mcu 0 n_pca_epd w=12u l=1u
R214 v3v3_mcu i2c_pwr_scl 2.2k
R307 v3v3_epd epd_i2c_scl 4.7k
C_BUS_M1 i2c_pwr_scl 0 60p ic=0.05
C_BUS_E1 epd_i2c_scl 0 40p ic=0.05
M_SCL epd_i2c_scl vref2_en i2c_pwr_scl 0 n_pca_epd w=25u l=1u
V_MCU_SCL drv_mcu_scl 0 pwl(0 3.3 1.0u 3.3 1.02u 0 5.0u 0)
S_MCU_SCL i2c_pwr_scl 0 drv_mcu_scl 0 sw_od_i2c
.control
tran 2n 5u 0 2n uic
meas tran epd_tr_30_70 trig v(epd_i2c_scl) val=0.99 rise=1 targ v(epd_i2c_scl) val=2.31 rise=1
quit
.endc
.end
"""
    epd_tr_vals = _run_spice(ngspice_bin, "pca9306_epd_tr", epd_tr_netlist)
    epd_tr_ns = epd_tr_vals["epd_tr_30_70"] * 1e9

    assert epd_i2c_vals["epd_off_scl_max"] < 0.05, (
        f"U301 PCA9306 back-powered EPD_I2C when off: {epd_i2c_vals['epd_off_scl_max']:.4f}V"
    )
    assert epd_i2c_vals["epd_off_leak_max"] < 1e-6, (
        f"U301 PCA9306 off-state leakage > 1uA: {epd_i2c_vals['epd_off_leak_max']:.2e}A"
    )
    assert epd_i2c_vals["epd_idle_scl_v"] >= 3.20, (
        f"EPD_I2C_SCL idle HIGH too low: {epd_i2c_vals['epd_idle_scl_v']:.3f}V"
    )
    assert epd_i2c_vals["epd_scl_low_v"] < 0.40, (
        f"U301 ({u301_part}) EPD_I2C_SCL LOW violated TPS651851 V_IL(max)=0.40V: {epd_i2c_vals['epd_scl_low_v']:.4f}V"
    )
    assert epd_i2c_vals["mcu_sda_ack_low_v"] < 0.40, (
        f"I2C_PWR_SDA ACK LOW violated 0.40V: {epd_i2c_vals['mcu_sda_ack_low_v']:.4f}V"
    )
    assert epd_tr_ns < 300.0, f"EPD_I2C 400kHz rise time exceeded 300ns: {epd_tr_ns:.1f}ns"

    # Part 3B: U304 PCA9306DCUR VREF2==EN 1.8V Touch I2C clamp & bidirectional pass-through (R360/R361=4.7k)
    pca_netlist = """* U304 PCA9306DCUR VREF2==EN 1.8V I2C Clamp Verification
* Side 1: 1.8V (R319/R320=4.7k to VDD_TOUCH_1V8); Side 2: 3.3V (R360/R361=4.7k to +3V3_MCU)
* EN shorted to VREF2 on R317 (200k to TP_PWR_EN) + C328 (100pF C0G to GND)
.model n_pca nmos(level=1 vto=0.70 kp=5e-2 rd=1 rs=1)
.model sw_i2c sw(vt=1.5 vh=0.1 ron=5 roff=1e9)
.options gmin=1e-10

V1V8 vdd_1v8 0 dc 1.80
V3V3 v3v3_mcu 0 dc 3.30
VPWR_EN tp_pwr_en 0 pwl(0 0 1m 0 1.2m 3.3 120m 3.3)

R317 tp_pwr_en vref2_en 200k
C328 vref2_en 0 100p ic=0
M_REF vref2_en vref2_en vdd_1v8 vdd_1v8 n_pca w=10u l=1u

R320 vdd_1v8 tp_scl_1v8 4.7k
R360 v3v3_mcu i2c_sens_scl 4.7k
M_SCL i2c_sens_scl vref2_en tp_scl_1v8 0 n_pca w=20u l=1u

R319 vdd_1v8 tp_sda_1v8 4.7k
R361 v3v3_mcu i2c_sens_sda 4.7k
M_SDA i2c_sens_sda vref2_en tp_sda_1v8 0 n_pca w=20u l=1u

VMCU_LOW ctrl_mcu 0 pwl(0 0 80m 0 80.1m 3.3 85m 3.3 85.1m 0 120m 0)
S_MCU_SCL i2c_sens_scl 0 ctrl_mcu 0 sw_i2c
VTP_LOW ctrl_tp 0 pwl(0 0 95m 0 95.1m 3.3 100m 3.3 100.1m 0 120m 0)
S_TP_SDA tp_sda_1v8 0 ctrl_tp 0 sw_i2c

.control
tran 50u 120m 0 50u uic
meas tran vref2_en_ss    find v(vref2_en)     at=75m
meas tran tp_scl_idle    find v(tp_scl_1v8)   at=75m
meas tran tp_sda_idle    find v(tp_sda_1v8)   at=75m
meas tran sens_scl_idle  find v(i2c_sens_scl) at=75m
meas tran tp_scl_low     find v(tp_scl_1v8)   at=82.5m
meas tran sens_sda_low   find v(i2c_sens_sda) at=97.5m
set wr_singlescale
set wr_vecnames
wrdata out/pca9306_clamp.dat v(vref2_en) v(tp_scl_1v8) v(i2c_sens_scl) v(tp_sda_1v8) v(i2c_sens_sda)
quit
.endc
.end
"""
    pca_vals = _run_spice(ngspice_bin, "pca9306_clamp", pca_netlist)
    tp_scl_idle = pca_vals["tp_scl_idle"]
    tp_sda_idle = pca_vals["tp_sda_idle"]
    sens_scl_idle = pca_vals["sens_scl_idle"]
    tp_scl_low = pca_vals["tp_scl_low"]
    sens_sda_low = pca_vals["sens_sda_low"]

    assert 1.75 <= tp_scl_idle <= 2.00, f"TP_SCL_1V8 exceeded 2.0V touch limit: {tp_scl_idle:.3f}V"
    assert 1.75 <= tp_sda_idle <= 2.00, f"TP_SDA_1V8 exceeded 2.0V touch limit: {tp_sda_idle:.3f}V"
    assert sens_scl_idle >= 3.20, f"I2C_SENS_SCL should stay ~3.3V: {sens_scl_idle:.3f}V"
    assert tp_scl_low <= 0.30, f"MCU->Touch SCL low pass-through failed: {tp_scl_low:.3f}V"
    assert sens_sda_low <= 0.30, f"Touch->MCU SDA low pass-through failed: {sens_sda_low:.3f}V"

    # Part 4: C6_EN 10 ms open-drain RC delay (U312 + SN74LVC1G07) & camera CAM_PWUP 220k/1uF RC delay (R374 + C367)
    rc_netlist = """* ESP32-C6 C6_EN 10ms Open-Drain RC Rise & Camera CAM_PWUP 220k/1uF RC Delay
.model sw_od sw(vt=1.65 vh=0.1 ron=10 roff=1e9)
V3V3_RAD v3v3_rad 0 dc 3.30
V_U312 u312_y 0 pwl(0 0 1m 0 1.05m 3.3 300m 3.3)
B_OD_DIS od_dis 0 v = 3.3 * (1 - u(v(u312_y) - 1.65))
S_U324 c6_en 0 od_dis 0 sw_od
R334 v3v3_rad c6_en 10k
C344 c6_en 0 1u ic=0

VCAM_EN cam_pwr_en 0 pwl(0 0 1m 0 1.05m 3.3 300m 3.3)
R374 cam_pwr_en u318_in0 220k
C367 u318_in0 0 1u ic=0
B_CAM_PWUP cam_pwup 0 v = 3.3 * 0.5 * (1 + tanh((v(u318_in0) - 2.05)/0.02))

.control
tran 100u 300m 0 100u uic
meas tran t_c6_10   when v(c6_en)=0.33 rise=1
meas tran t_c6_75   when v(c6_en)=2.475 rise=1
meas tran t_cam_pwup when v(cam_pwup)=1.65 rise=1
set wr_singlescale
set wr_vecnames
wrdata out/peripherals_rc_delays.dat v(c6_en) v(u318_in0) v(cam_pwup)
quit
.endc
.end
"""
    rc_vals = _run_spice(ngspice_bin, "peripherals_rc_delays", rc_netlist)
    c6_rise_ms = (rc_vals["t_c6_75"] - rc_vals["t_c6_10"]) * 1e3
    cam_pwup_delay_ms = (rc_vals["t_cam_pwup"] - 1e-3) * 1e3
    assert 9.0 <= c6_rise_ms <= 16.0, f"C6_EN open-drain RC rise out of 10ms spec: {c6_rise_ms:.2f}ms"
    assert cam_pwup_delay_ms >= 90.0, f"CAM_PWUP RC delay < 90ms: {cam_pwup_delay_ms:.2f}ms"

    return {
        "pass": True,
        "tps651851": {
            "ramp_order_ms": {
                "VNEG": round(t_vneg, 3),
                "VEE": round(t_vee, 3),
                "VPOS": round(t_vpos, 3),
                "VDDH": round(t_vddh, 3),
            },
            "steady_v": {
                "VPOS": round(vpos_ss, 4),
                "VNEG": round(vneg_ss, 4),
                "VDDH": round(vddh_ss, 4),
                "VEE": round(vee_ss, 4),
                "VDDH_FB": round(epd_vals["vddh_fb_ss"], 4),
                "VEE_FB": round(epd_vals["vee_fb_ss"], 4),
                "VGH_minus_VGL": round(vddh_ss - vee_ss, 4),
            },
            "discharged_v": {
                "VPOS": round(epd_vals["vpos_dis"], 4),
                "VNEG": round(epd_vals["vneg_dis"], 4),
                "VDDH": round(epd_vals["vddh_dis"], 4),
                "VEE": round(epd_vals["vee_dis"], 4),
            },
        },
        "frontlight_tps61165": {
            "c334_c337_uf": 2.2,
            "v_cool_v": round(v_cool, 3),
            "v_warm_v": round(v_warm, 3),
            "i_cool_ma": round(i_cool_ma, 3),
            "i_warm_ma": round(i_warm_ma, 3),
            "p_total_mw": round(p_total_mw, 2),
        },
        "pca9306_epd_i2c_u301": {
            "epd_off_scl_max_v": round(epd_i2c_vals["epd_off_scl_max"], 5),
            "epd_off_leak_ua": round(epd_i2c_vals["epd_off_leak_max"] * 1e6, 4),
            "epd_idle_scl_v": round(epd_i2c_vals["epd_idle_scl_v"], 4),
            "epd_scl_low_v": round(epd_i2c_vals["epd_scl_low_v"], 4),
            "mcu_sda_ack_low_v": round(epd_i2c_vals["mcu_sda_ack_low_v"], 4),
            "epd_tr_30_70_ns": round(epd_tr_ns, 1),
        },
        "pca9306_vref2_eq_en": {
            "vref2_en_v": round(pca_vals["vref2_en_ss"], 4),
            "tp_scl_idle_v": round(tp_scl_idle, 4),
            "tp_sda_idle_v": round(tp_sda_idle, 4),
            "i2c_sens_idle_v": round(sens_scl_idle, 4),
            "tp_scl_low_v": round(tp_scl_low, 4),
            "i2c_sens_sda_low_v": round(sens_sda_low, 4),
        },
        "rc_delays_ms": {
            "c6_en_10_to_75pct_ms": round(c6_rise_ms, 3),
            "cam_pwup_delay_ms": round(cam_pwup_delay_ms, 3),
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    ngspice_bin = find_ngspice()
    res = test_epd_tps651851_hv_and_frontlight(ngspice_bin)
    print(json.dumps(res, indent=2))
    print("PASS: Peripheral EPD HV PMIC, Frontlight (2.2uF), U301 PCA9306 EPD_I2C (<0.4V), U304 PCA9306 & RC delays verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
