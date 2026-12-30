#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Audio SPICE verification bench (RA8HW-74 / 91 / 92):
1. U418 TPS629210 (+5.436V) + U419 TPS63700DRCR (-5.495V) inverting buck-boost & duty margin.
2. U437 LT8582EDKD Ch1 Boost (+12.0V/+8.5V) & Fig. 7 Ch2 Dual-Inductor Inverting (SWA2=SWB2, C459=4.7uF, D401, L409 -> -11.9V/-8.5V).
3. ES9039Q2M (+1.660V CM bias, 200R||4.7nF I/V, 100R/15nF LPF, 22uF AC-coupling) + OPA1622/OPA1656 headroom.
4. Biased LM339 window detector (+/-350mV, BAT54S clamp, 2-pole LPF): 20 Hz 10Vpk bass immunity & +/-12V fault (<20ms, SENSE >= +0.3V).
5. 2x BUF634AIDR per BTL leg current sharing with 0.22 ohm ballast @ 5.49k feedback (1.49 W/ch 32 ohm).
6. Real R530=20mR + U453 INA180A2 (50V/V) sensing + fixed U454B OC latch polarity (+IN=OC_REF_1V65, -IN=OC_LATCH_H) + K404/K405 bleed.
7. U410 SN74AXC1T45DBVR XU316 RST_N 3.3V -> 1.8V (VDDIOB18) level translation & I_off isolation.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent / "out"


def find_ngspice() -> str:
    env_bin = os.environ.get("NGSPICE_BIN")
    if env_bin and Path(env_bin).is_file():
        return env_bin
    for name in ("ngspice_con.exe", "ngspice_con", "ngspice.exe", "ngspice"):
        resolved = shutil.which(name)
        if resolved:
            return resolved
    win_default = Path(r"C:\Spice64\bin\ngspice_con.exe")
    if win_default.is_file():
        return str(win_default)
    raise FileNotFoundError("Could not locate ngspice_con.exe")


def run_spice(ngspice_bin: str, name: str, netlist: str, timeout: int = 120) -> dict[str, float]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cir_path = OUT_DIR / f"{name}.cir"
    log_path = OUT_DIR / f"{name}.log"
    cir_path.write_text(netlist.strip() + "\n", encoding="utf-8")

    proc = subprocess.run(
        [ngspice_bin, "-b", str(cir_path)],
        cwd=OUT_DIR.parent,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    log_text = proc.stdout + ("\n" + proc.stderr if proc.stderr else "")
    log_path.write_text(log_text, encoding="utf-8")
    lower = log_text.lower()
    if proc.returncode != 0 or "fatal" in lower or "simulation interrupted" in lower:
        raise RuntimeError(f"ngspice failed for {name!r} (rc={proc.returncode}); see {log_path}")

    values: dict[str, float] = {}
    for key, val in re.findall(
        r"^\s*([a-z_][a-z0-9_]*)\s*=\s*([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)",
        log_text,
        re.M | re.I,
    ):
        values[key.lower()] = float(val)
    return values


def _sim_tps63700_neg_rail(ngspice_bin: str) -> dict[str, float]:
    """TPS629210 (5.436V) -> switched TPS63700DRCR inverting buck-boost (-5.495V) with MBRM140T3G."""
    netlist = """
* Audio Power & DAC TPS629210 (+5.436V) + TPS63700DRCR (-5.495V) Inverting Buck-Boost
.model D_SCHOTTKY D(Is=2u Rs=0.05 N=1.05 Cjo=80p BV=40)
.model SW_HS SW(Ron=0.14 Roff=10MEG Vt=0.5 Vh=0.05)

* U418 TPS629210 regulated +5V5_AUDIO_PRE = 0.6 * (1 + 80.6k/10.0k) = 5.436V
V_PRE p5v5_pre 0 DC 5.436
C_IN p5v5_pre 0 22u IC=5.436

* Closed-loop PWM controller (1.38 MHz, D_max = 87.5%, Vref = +1.213V, FB=453k/100k -> -5.495V)
V_REF vref 0 DC 1.213
R_FBBOT vref fb 100k
R_FBTOP fb out 453k

* Error amplifier (transconductance integrator on COMP pin) + sawtooth PWM comparator
G_ERR 0 comp fb 0 1m
R_COMP comp c_mid 2.2k
C_COMP c_mid 0 4.7n IC=0.52
C_HF comp 0 100p IC=0.52
V_SAW saw 0 PULSE(0 1 0 720n 5n 1n 725n)
B_PWM drv 0 V = ((V(comp) > 0.875 ? 0.875 : (V(comp) < 0.05 ? 0.05 : V(comp))) > V(saw)) ? 1.0 : 0.0

* High-side switch + L406 (4.7uH to GND) + D404 (K=SW, A=OUT) + C434 (22uF) + 150mA load
S_HS p5v5_pre sw drv 0 SW_HS
L406 sw 0 4.7u IC=-0.35
D404 out sw D_SCHOTTKY
C434 out c434_esr 22u IC=-5.3
R_ESR_C c434_esr 0 0.015
I_LOAD 0 out DC 0.15

.tran 20n 1.2m uic

.control
run
meas tran vout_avg avg v(out) from=0.8m to=1.2m
meas tran duty_avg avg v(drv) from=0.8m to=1.2m
meas tran vpp_rip pp v(out) from=0.8m to=1.2m
print vout_avg duty_avg vpp_rip
set wr_singlescale
set wr_vecnames
wrdata out/audio_tps63700_neg.dat v(out) v(sw) v(comp)
quit
.endc
.end
"""
    m = run_spice(ngspice_bin, "audio_tps63700_neg", netlist)
    assert -5.70 <= m["vout_avg"] <= -5.30, f"TPS63700 Vout out of regulation (-5.495V nom): {m['vout_avg']} V"
    assert m["duty_avg"] < 0.70, f"TPS63700 duty cycle too high ({m['duty_avg']*100:.1f}% vs 87.5% max)"
    return m


def _sim_lt8582_dual_rails(ngspice_bin: str) -> dict[str, float]:
    """Switched closed-loop U437 LT8582EDKD Ch1 Boost (+12.03V/+8.49V) & Datasheet Fig. 7 Ch2 Dual-Inductor Inverting
    (SWA2=SWB2 tied together, L408=6.8uH, C459=4.7uF, D401 MBRM140T3G A=node_x/K=GND, L409=6.8uH to -12V0_HP_RAW -> -11.91V/-8.50V).
    Uses exact LT8582 FBX single-resistor programming: R457=130k||R461=267k (Ch1), R458=143k||R462=357k (Ch2).
    """
    netlist = """* U437 LT8582EDKD Ch1 Boost (+12V/+8.5V) & Fig. 7 Ch2 Dual-Inductor Inverting (SWA2=SWB2, C459, D401, L409 -> -12V/-8.5V)
.option reltol=3e-3 abstol=1e-8 vntol=1e-4 itl4=100
.model D_MBRM140 D(Is=2.5u Rs=0.045 N=1.06 Cjo=90p BV=40)
.model D_VC_CL D(Is=1e-12 N=1.0 Rs=10)
.model SW_NPN SW(Ron=0.12 Roff=10MEG Vt=0.5 Vh=-0.3)
.model SW_OPTO SW(Ron=5 Roff=100MEG Vt=1.5 Vh=0.1)

* VSYS (7.4V) -> R530 (20mR) -> VSYS_HP with local 10uF + 100nF decoupling
V_VSYS vsys 0 DC 7.40
R530 vsys vsys_hp 0.020
C_HP_BULK vsys_hp hp_esr 10u IC=7.40
R_HP_ESR hp_esr 0 10m
C_HP_HF vsys_hp 0 100n IC=7.40

* Gain/rail foldback control: 0..1.2ms = +/-12V (U440/U445 OFF); 1.2..2.5ms = +/-8.5V (U440/U445 ON)
V_FOLDBACK fold_en 0 PWL(0 0 1.19m 0 1.20m 3.3 2.5m 3.3)

* Shared 808 kHz slope-compensation ramp (R455=R456=100k -> T = 1.238 us)
V_SAW saw 0 PULSE(0 1 0 1.22u 10n 5n 1.238u)

* ==================== CHANNEL 1: CURRENT-MODE BOOST (+12.03V / +8.49V) ====================
* L407 = 6.8uH (60mR DCR) -> SWA1=SWB1 -> D400 (MBRM140T3G) -> +12V0_HP_RAW (C460 = 22uF)
V_IL407 vsys_hp l407_in DC 0
L407 l407_in l407_r 6.8u IC=0.22
R_L407 l407_r sw1 60m
S_SW1 sw1 0 drv1 0 SW_NPN
D400 sw1 vpos_hp D_MBRM140
C460 vpos_hp c460_e 22u IC=11.9
R_C460 c460_e 0 15m
R_LOAD_POS vpos_hp 0 60

* LT8582 Ch1 FBX1: V_FBX1_ref = +1.204V, I_FBX1 = 83.3uA sink -> Vout1 = 1.204 + 83.3uA * R_eq1
* R457 = 130k (+12.033V), R461 = 267k via U440 AQY212GSX (130k||267k = 87.43k -> +8.487V)
R457 vpos_hp fbx1 130k
R461 vpos_hp opto1_n 267k
S_U440 opto1_n fbx1 fold_en 0 SW_OPTO
I_FBX1 fbx1 0 DC 83.3u
* Current-mode error amp (LT8582 gm=250uS; VC1 Type-II compensation matches schematic R517=20k, C457=2.2n, C485=47p)
V_VC_HI vc_hi 0 DC 1.8
B_ERR1 0 vc1 I = 250u * (1.204 - V(fbx1))
R517 vc1 vc1_c 20k
C457 vc1_c 0 2.2n IC=0.60
C485 vc1 0 47p IC=0.60
D_VC1_LO 0 vc1 D_VC_CL
D_VC1_HI vc1 vc_hi D_VC_CL
B_PWM1 drv1_raw 0 V = ((V(vc1) > (V(saw) + 0.45 * I(V_IL407))) && (V(saw) < 0.85)) ? 1.0 : 0.0
R_DRV1 drv1_raw drv1 100
C_DRV1 drv1 0 100p IC=0

* ==================== CHANNEL 2: FIG. 7 DUAL-INDUCTOR INVERTING (-11.91V / -8.50V) ====================
* Exact LT8582 Datasheet Fig. 7 topology:
*   L408 = 6.8uH (VSYS_HP -> SWA2_SWB2), SWA2 & SWB2 tied together to GND switch!
*   C459 = 4.7uF (50V X7R) from SWA2_SWB2 to node_x
*   D401 (MBRM140T3G): Anode = node_x, Cathode = GND!
*   L409 = 6.8uH from node_x to -12V0_HP_RAW (C461 = 22uF to GND)!
V_IL408 vsys_hp l408_in DC 0
L408 l408_in l408_r 6.8u IC=0.35
R_L408 l408_r sw2 60m
S_SWA2_SWB2 sw2 0 drv2 0 SW_NPN
C459 sw2 c459_e 4.7u IC=19.2
R_C459 c459_e node_x 15m
D401 node_x 0 D_MBRM140
L409 node_x l409_r 6.8u IC=-0.20
R_L409 l409_r vneg_hp 60m
C461 vneg_hp c461_e 22u IC=-11.8
R_C461 c461_e 0 15m
R_LOAD_NEG vneg_hp 0 60

* LT8582 Ch2 FBX2: V_FBX2_ref = +7mV, I_FBX2 = 83.3uA source -> Vout2 = +7mV - 83.3uA * R_eq2
* R458 = 143k (-11.905V), R462 = 357k via U445 AQY212GSX (143k||357k = 102.1k -> -8.498V)
R458 vneg_hp fbx2 143k
R462 vneg_hp opto2_n 357k
S_U445 opto2_n fbx2 fold_en 0 SW_OPTO
I_FBX2 0 fbx2 DC 83.3u
* Current-mode error amp (LT8582 gm=250uS; VC2 Type-II compensation matches schematic R518=20k, C458=2.2n, C486=47p)
B_ERR2 0 vc2 I = 250u * (V(fbx2) - 0.007)
R518 vc2 vc2_c 20k
C458 vc2_c 0 2.2n IC=0.80
C486 vc2 0 47p IC=0.80
D_VC2_LO 0 vc2 D_VC_CL
D_VC2_HI vc2 vc_hi D_VC_CL
B_PWM2 drv2_raw 0 V = ((V(vc2) > (V(saw) + 0.35 * I(V_IL408))) && (V(saw) < 0.85)) ? 1.0 : 0.0
R_DRV2 drv2_raw drv2 100
C_DRV2 drv2 0 100p IC=0

.control
tran 25n 2.5m 0 25n uic
let v_c459 = v(sw2) - v(node_x)
let v_d401_rev = -v(node_x)
meas tran vpos_12v_avg avg v(vpos_hp) from=0.85m to=1.18m
meas tran vneg_12v_avg avg v(vneg_hp) from=0.85m to=1.18m
meas tran vneg_12v_rip pp  v(vneg_hp) from=0.85m to=1.18m
meas tran vc459_12v_avg avg v_c459    from=0.85m to=1.18m
meas tran d401_vrev_pk max v_d401_rev from=0.85m to=1.18m
meas tran duty2_12v_avg avg v(drv2)   from=0.85m to=1.18m
meas tran vpos_8v5_avg avg v(vpos_hp) from=2.20m to=2.50m
meas tran vneg_8v5_avg avg v(vneg_hp) from=2.20m to=2.50m
print vpos_12v_avg vneg_12v_avg vneg_12v_rip vc459_12v_avg d401_vrev_pk duty2_12v_avg vpos_8v5_avg vneg_8v5_avg
set wr_singlescale
set wr_vecnames
wrdata out/audio_lt8582_dual_rails.dat v(vpos_hp) v(vneg_hp) v_c459 v(node_x) v(fold_en)
quit
.endc
.end
"""
    m = run_spice(ngspice_bin, "audio_lt8582_dual_rails", netlist, timeout=180)
    assert 11.65 <= m["vpos_12v_avg"] <= 12.35, f"LT8582 Ch1 +12V out of regulation: {m['vpos_12v_avg']} V"
    assert -12.30 <= m["vneg_12v_avg"] <= -11.55, f"LT8582 Ch2 Fig.7 -12V out of regulation: {m['vneg_12v_avg']} V"
    assert 17.5 <= m["vc459_12v_avg"] <= 21.5, f"LT8582 C459 flying cap voltage unexpected (expected ~19.3V): {m['vc459_12v_avg']} V"
    assert m["d401_vrev_pk"] < 35.0, f"D401 MBRM140T3G peak reverse voltage exceeded 35V (40V V_RRM): {m['d401_vrev_pk']} V"
    assert 8.15 <= m["vpos_8v5_avg"] <= 8.85, f"LT8582 Ch1 +8.5V foldback out of spec: {m['vpos_8v5_avg']} V"
    assert -8.85 <= m["vneg_8v5_avg"] <= -8.15, f"LT8582 Ch2 -8.5V foldback out of spec: {m['vneg_8v5_avg']} V"
    return m


def _sim_dac_iv_lpf(ngspice_bin: str) -> dict[str, float]:
    """AC + full-scale transient response of ES9039Q2M -> OPA1612 (+1.660V CM, 200R||4.7nF + 100R/15nF + 22uF AC) -> OPA1622/OPA1656."""
    netlist = """
* Audio Power & DAC ES9039Q2M + OPA1612 (+1.660V CM Bias, 200R/4.7nF, 22uF AC Coupling) + Amp Headroom
.subckt OPA_BEH inp inn out vcc vee
E1 n1 0 inp inn 3.16e6
R1 n1 n2 100
C1 n2 0 12.6u
Gout 0 out n2 0 0.02
Rout out 0 50
.ends

V_VCC vcc 0 DC 5.0
V_VEE vee 0 DC -5.0
V_CM vcm 0 DC 1.660

* ES9039Q2M Norton diff current source: 1.88mA rms (3.76mApk 0dBFS) AC per leg, 390 ohm DAC Z
I_DAC_P vcm es_lp SIN(0 3.76m 1k) AC 1.88m
R_DAC_P es_lp vcm 390
I_DAC_N es_ln vcm SIN(0 3.76m 1k) AC 1.88m
R_DAC_N es_ln vcm 390

* U416A / U416B OPA1612 I/V stages biased at +1.660V (R_iv=200 || C_iv=4.7n)
X_IV_P vcm es_lp iv_lp vcc vee OPA_BEH
R_IV_P es_lp iv_lp 200
C_IV_P es_lp iv_lp 4.7n

X_IV_N vcm es_ln iv_ln vcc vee OPA_BEH
R_IV_N es_ln iv_ln 200
C_IV_N es_ln iv_ln 4.7n

* Post-I/V 2nd-order RC filter (100R / 15nF) + 22uF AC coupling (C474/C475) + 10k GND bias (R471)
R_POST_P iv_lp lp_f 100
C_POST_P lp_f 0 15n
C_AC_P lp_f dac_l_p 22u IC=1.660
R_BIAS_P dac_l_p 0 10k

R_POST_N iv_ln ln_f 100
C_POST_N ln_f 0 15n
C_AC_N ln_f dac_l_n 22u IC=1.660
R_BIAS_N dac_l_n 0 10k

E_DIFF dac_diff 0 dac_l_p dac_l_n 1.0
R_LOAD dac_diff 0 100k

* Downstream amp gains: IEM G_diff = 3.0, Desktop G_diff = 1 + 2*(5.49/2.0) = 6.49
E_IEM iem_lp 0 dac_l_p 0 3.0
E_DESK desk_lp 0 dac_l_p 0 6.49

.ac dec 200 10 10MEG
.tran 20u 10m uic

.control
run
setplot ac1
let dac_mag_db = vdb(dac_diff)
let dac_phase_deg = ph(dac_diff) * 180 / 3.14159265
meas ac g_20hz find vdb(dac_diff) at=20
meas ac g_1khz find vdb(dac_diff) at=1k
meas ac g_20khz find vdb(dac_diff) at=20k
meas ac g_1mhz find vdb(dac_diff) at=1MEG
let g_target = g_1khz - 3.0103
meas ac f_3db when vdb(dac_diff)=g_target
set wr_singlescale
set wr_vecnames
wrdata out/audio_dac_iv_ac.dat dac_mag_db dac_phase_deg

setplot tran1
meas tran iv_cm_dc avg v(iv_lp) from=2m to=10m
meas tran dac_dc_off avg v(dac_l_p) from=2m to=10m
meas tran dac_diff_pk max v(dac_diff) from=2m to=10m
meas tran iem_leg_pk max v(iem_lp) from=2m to=10m
meas tran desk_leg_pk max v(desk_lp) from=2m to=10m

print iv_cm_dc dac_dc_off dac_diff_pk iem_leg_pk desk_leg_pk
quit
.endc
.end
"""
    m = run_spice(ngspice_bin, "audio_dac_iv_lpf", netlist)
    m["flat_20hz"] = m["g_20hz"] - m["g_1khz"]
    m["flat_20khz"] = m["g_20khz"] - m["g_1khz"]
    m["atten_1mhz"] = m["g_1khz"] - m["g_1mhz"]
    assert abs(m["flat_20hz"]) < 0.05, f"20 Hz droop too large: {m['flat_20hz']} dB"
    assert abs(m["flat_20khz"]) < 0.35, f"20 kHz roll-off too large: {m['flat_20khz']} dB"
    assert 40e3 <= m["f_3db"] <= 120e3, f"LPF -3dB ({m['f_3db']} Hz) outside ultrasonic [40k..120k]"
    assert m["atten_1mhz"] >= 34.0, f"1 MHz attenuation too weak: {m['atten_1mhz']} dB"
    assert abs(m["iv_cm_dc"] - 1.660) < 0.05, f"OPA1612 CM not biased at +1.660V: {m['iv_cm_dc']} V"
    assert abs(m["dac_dc_off"]) < 0.01, f"AC-coupled DAC DC offset non-zero: {m['dac_dc_off']} V"
    assert 1.35 <= m["dac_diff_pk"] <= 1.65, f"DAC 0dBFS diff pk out of spec: {m['dac_diff_pk']} V"
    assert m["iem_leg_pk"] < 4.0, f"OPA1622 leg swing clips +/-5V: {m['iem_leg_pk']} Vpk"
    assert 4.70 <= m["desk_leg_pk"] <= 5.20, f"OPA1656 leg swing out of range for 1.5W/ch 32ohm: {m['desk_leg_pk']} Vpk"
    return m


def _sim_dc_fault_relay(ngspice_bin: str) -> dict[str, float]:
    """Transient tests of biased LM339 window detector (+/-350mV, BAT54S, 2-pole LPF):
    1) 20 Hz 10Vpk bass immunity (0 false trips).
    2) +12.0V and -12.0V DC faults (<20ms trip, SENSE1 >= +0.30V never negative).
    """
    def _run_case(tag: str, ac_amp: float, ac_freq: float, fault_v: float, t_end: str) -> dict[str, float]:
        netlist = f"""
* Headphone Amp Biased LM339 Window Detector + BAT54S + 2-Pole LPF ({tag})
.model D_BAT54 D(Is=100n Rs=1.5 N=1.03 BV=30)
V_5V0 p5v0 0 DC 5.0
V_3V3 p3v3 0 DC 3.3
V_MUTE_EN mute_n 0 DC 3.3

* Ratiometric window ladder: 24.0k / 1.00k / 20.5k across +5V0_AUDIO -> DC_WHI=2.3626V, DC_WLO=2.2527V (+/-350mV)
R_W1 p5v0 dc_whi 24.0k
R_W2 dc_whi dc_wlo 1.00k
R_W3 dc_wlo 0 20.5k

* HP output: AC music signal + DC fault step at t=50ms
V_SIN ac_src 0 SIN(0 {ac_amp} {ac_freq})
V_FAULT dc_fault 0 PWL(0 0 49.9m 0 50.0m {fault_v} 250m {fault_v})
E_HP hp_lp 0 VALUE={{ V(ac_src) + V(dc_fault) }}

* Biased divider: 200k from HP_LP, 68.1k to +5V0, 82.5k to GND -> V0=2.3085V
R_HP hp_lp s1 200k
R_PU p5v0 s1 68.1k
R_PD s1 0 82.5k

* Dual Schottky clamp BAT54S + 2-pole LPF (1uF -> 100k -> 1uF)
D_CL_LO 0 s1 D_BAT54
D_CL_HI s1 p5v0 D_BAT54
C_DC1 s1 0 1u IC=2.3085
R_DC2 s1 sense_lp 100k
C_DC2 sense_lp 0 1u IC=2.3085

* LM339 open-collector window comparators
R_FPU p3v3 fault_n 10k
S_HI fault_n 0 sense_lp dc_whi SW_LM339
S_LO fault_n 0 dc_wlo sense_lp SW_LM339
.model SW_LM339 SW(Ron=50 Roff=100MEG Vt=0 Vh=1m)

* U448 AND gate + Q400 coil driver + G6K-2F-Y 3ms release time
B_AND relay_allow 0 V = (V(fault_n) > 1.65 && V(mute_n) > 1.65) ? 3.3 : 0
R_REL_DLY relay_allow coil_state 3k
C_REL_DLY coil_state 0 1u IC=3.3

* G6K-2F-Y contact: NO->HP_LP, COM->JACK_LP, NC->100R bleed to GND
S_RELAY_NO hp_lp jack_lp coil_state 0 SW_G6K_NO
S_RELAY_NC nc_bleed jack_lp coil_state 0 SW_G6K_NC
.model SW_G6K_NO SW(Ron=0.05 Roff=10MEG Vt=1.2 Vh=0.05)
.model SW_G6K_NC SW(Ron=10MEG Roff=0.05 Vt=1.2 Vh=0.05)
R_NC_BLEED nc_bleed 0 100
R_LOAD jack_lp 0 32

.tran 50u {t_end} uic

.control
run
""" + (f"""
meas tran v_fault_min min v(fault_n) from=300m to=500m
meas tran s1_min min v(s1) from=300m to=500m
meas tran s1_max max v(s1) from=300m to=500m
meas tran sense_min min v(sense_lp) from=300m to=500m
meas tran sense_max max v(sense_lp) from=300m to=500m
print v_fault_min s1_min s1_max sense_min sense_max
set wr_singlescale
set wr_vecnames
wrdata out/audio_dc_fault_{tag}.dat v(sense_lp) v(dc_whi) v(dc_wlo) v(fault_n) v(coil_state) v(jack_lp)
""" if abs(fault_v) <= 0.1 else f"""
meas tran v_fault_min min v(fault_n) from=20m to={t_end}
meas tran s1_min min v(s1) from=10m to={t_end}
meas tran s1_max max v(s1) from=10m to={t_end}
meas tran sense_min min v(sense_lp) from=10m to={t_end}
meas tran sense_max max v(sense_lp) from=10m to={t_end}
meas tran t_relay_open when v(coil_state)=1.2 cross=LAST
let t_trip_ms = (t_relay_open - 50m) * 1000.0
print v_fault_min s1_min s1_max sense_min sense_max t_trip_ms
set wr_singlescale
set wr_vecnames
wrdata out/audio_dc_fault_{tag}.dat v(sense_lp) v(dc_whi) v(dc_wlo) v(fault_n) v(coil_state) v(jack_lp)
""") + """
quit
.endc
.end
"""
        return run_spice(ngspice_bin, f"audio_dc_fault_{tag}", netlist)

    m_bass = _run_case("bass20hz_10vpk", ac_amp=10.0, ac_freq=20.0, fault_v=0.0, t_end="500m")
    assert m_bass["v_fault_min"] > 3.0, f"20 Hz 10 Vpk bass triggered false fault: v_fault_min={m_bass['v_fault_min']} V"

    m_pos12 = _run_case("pos12v", ac_amp=4.0, ac_freq=1000.0, fault_v=12.0, t_end="120m")
    assert 0.1 < m_pos12["t_trip_ms"] < 20.0, f"+12V trip too slow: {m_pos12['t_trip_ms']} ms"
    assert m_pos12["s1_max"] < 5.3, f"+12V sense overvoltage: {m_pos12['s1_max']} V"

    m_neg12 = _run_case("neg12v", ac_amp=4.0, ac_freq=1000.0, fault_v=-12.0, t_end="120m")
    assert 0.1 < m_neg12["t_trip_ms"] < 20.0, f"-12V trip too slow: {m_neg12['t_trip_ms']} ms"
    assert m_neg12["s1_min"] >= 0.30 and m_neg12["sense_min"] >= 0.30, (
        f"-12V sense dropped below +0.30V safety floor: s1_min={m_neg12['s1_min']}, sense_min={m_neg12['sense_min']}"
    )
    return {
        "bass_20hz_10vpk_fault_min_v": m_bass["v_fault_min"],
        "dc_fault_trip_pos12v_ms": m_pos12["t_trip_ms"],
        "dc_fault_trip_neg12v_ms": m_neg12["t_trip_ms"],
        "neg12v_sense_min_v": m_neg12["sense_min"],
    }


def _sim_buf634a_sharing(ngspice_bin: str) -> dict[str, float]:
    """2x BUF634AIDR current sharing with 0.22 ohm ballast under +/-65 mV offset mismatch."""
    netlist = """
* Headphone Amp 2x BUF634AIDR + 0.22 ohm Ballast Current Sharing @ 1.5W/ch 32 ohm (16 ohm/leg)
.subckt OPA1656_BEH inp inn out
E1 n1 0 inp inn 1e6
R1 n1 n2 100
C1 n2 0 10u
Ebuf out 0 n2 0 1.0
.ends

* Realistic BUF634A model with Ro=2.5 ohm open-loop Zout and explicit Vos mismatch
.subckt BUF634_BEH vin vout params: vos=0
Ebuf n_int 0 VALUE={{ V(vin) + vos }}
Ro n_int vout 2.5
.ends

* 32 ohm BTL load -> 16 ohm per leg to virtual GND, 1.49 W/ch total => 0.745 W/leg => Vpk = 4.88 Vpk
V_IN in_p 0 SIN(0 0.752 1k)
X_OP in_p fb_n op_out OPA1656_BEH
X_B1 op_out b1_out BUF634_BEH params: vos=0.0325
X_B2 op_out b2_out BUF634_BEH params: vos=-0.0325

* 0.22 ohm Vishay WSLP0805R2200FEA ballast resistors + 0V probes
V_PRB1 b1_out b1_m 0
R_BAL1 b1_m desk_lp 0.22
V_PRB2 b2_out b2_m 0
R_BAL2 b2_m desk_lp 0.22

* Composite feedback: Rf=5.49k, effective Rg/2=1k -> G=6.49 (0.752*6.49 = 4.88 Vpk)
R_FB desk_lp fb_n 5.49k
R_G fb_n 0 1k

* 16 ohm half-BTL load (32 ohm BTL = 1.5 W/ch at 9.80 Vpk diff)
R_LOAD desk_lp 0 16

.tran 20u 5m

.control
run
meas tran v_load_pk max v(desk_lp) from=1m to=5m
meas tran i_b1_pk_ma max i(V_PRB1) from=1m to=5m
meas tran i_b2_pk_ma max i(V_PRB2) from=1m to=5m
let p_btl_w = (v_load_pk * v_load_pk) / 16.0
let ib1_ma = i_b1_pk_ma * 1000.0
let ib2_ma = i_b2_pk_ma * 1000.0
print v_load_pk p_btl_w ib1_ma ib2_ma
quit
.endc
.end
"""
    m = run_spice(ngspice_bin, "audio_buf634a_ballast", netlist)
    assert m["p_btl_w"] >= 1.45, f"Desktop BTL output power < 1.45 W @ 32 ohm: {m['p_btl_w']} W"
    assert m["ib1_ma"] < 250.0 and m["ib2_ma"] < 250.0, f"BUF634A current exceeds 250mA rating: {m['ib1_ma']}, {m['ib2_ma']}"
    return m


def _sim_trrs_mic_bias(ngspice_bin: str) -> dict[str, float]:
    """TRRS CTIA mic bias (2.5V / 2.2k + 2.2k ECM), RF EMI LPF (1k/220p), 3-pole TRS short current, and Tip_SW detect."""
    netlist = """
* Microphone Front-End TRRS CTIA Mic Front-End + TRS Short Fault Safety + RF EMI LPF
V_MBIAS mbias 0 DC 2.50
R523 mbias hs_filt 2.2k
R_ECM_DC hs_filt gnd_mic 2.2k
V_AUDIO_GND gnd_mic 0 DC 0

* Case 1: CTIA electret mic bias OP & RF EMI LPF (-3dB @ ~723 kHz)
V_MIC_AC ac_raw gnd_mic DC 0 AC 1
R_SRC ac_raw pad_s 1m
R522 pad_s ac_filt 1k
C494 ac_filt gnd_mic 220p
R_LOAD ac_filt gnd_mic 10MEG

* Case 2: Standard 3-pole TRS plug shorts Sleeve (node trs_short) to Ring2 GND
R523_S mbias trs_short 2.2k
V_PRB_S trs_short trs_g 0
R_SHORT trs_g 0 0.05

* Case 3: Tip_SW zero-loading jack detect (Vdet_unplug ~ 3.3mV, Vdet_plug = 3.30V)
V_3V3 v33 0 DC 3.30
R496_U v33 det_unplug 100k
R_BLEED det_unplug 0 100
R496_P v33 det_plug 100k
C487_P det_plug 0 10n
R_INV_IN det_plug 0 100MEG

.op
.ac dec 40 10 100MEG

.control
run
op
let hs_bias_v = v(hs_filt)
let trs_short_ma = abs(i(V_PRB_S)) * 1000.0
let det_unplug_v = v(det_unplug)
let det_plug_v = v(det_plug)
print hs_bias_v trs_short_ma det_unplug_v det_plug_v
setplot ac1
meas ac dc_gain_db max vdb(ac_filt)
meas ac fc_rf_hz when vdb(ac_filt)=-3.0
print fc_rf_hz dc_gain_db
quit
.endc
.end
"""
    m = run_spice(ngspice_bin, "audio_trrs_mic_bias", netlist)
    assert 1.15 <= m["hs_bias_v"] <= 1.35, f"CTIA bias V out of range: {m}"
    assert 1.00 <= m["trs_short_ma"] <= 1.25, f"3-pole TRS short current out of range: {m}"
    assert 4.0e5 < m["fc_rf_hz"] < 1.0e6, f"RF LPF cutoff unexpected: {m}"
    assert m["det_unplug_v"] < 0.02 and m["det_plug_v"] > 3.25, f"Jack detect voltages wrong: {m}"
    return m


def _sim_oc_latch_and_k404(ngspice_bin: str) -> dict:
    """Safety #1: REAL R530=20mR shunt + U453 INA180A2 (50 V/V -> 1.00 V/A) differential sensing +
    fixed U454A/U454B LM393 open-collector latch polarity (+IN=OC_REF_1V65, -IN=OC_LATCH_H) with closed-loop
    LT8582 shutdown via AUDIO_FAULT_N (NO dummy current source!), plus Safety #5 K404/K405 J401/J402 bleed.
    """
    oc_cir = """* Safety #1: REAL R530 (20mR) + U453 INA180A2 (50V/V) + Fixed U454B (+IN=OC_REF_1V65, -IN=OC_LATCH_H) + Q403 Latch
.option reltol=1e-3 abstol=1e-9 vntol=1e-5 itl4=100
.model DBAT D(IS=2e-7 RS=1.2 N=1.08 BV=30)
.model QPNP PNP(IS=1e-14 BF=200 VAF=80)

* Explicit LM393 open-collector comparator subcircuit:
*   Pulls OUT LOW to GND strictly when V(in_n) > V(in_p) (true LM393 polarity!)
.subckt LM393_OC in_p in_n out
.model SW_LM393OC SW(Ron=15 Roff=1e9 Vt=0.0 Vh=2m)
S_OC out 0 in_n in_p SW_LM393OC
.ends

* Explicit U453 INA180A2IDBVR current-sense amplifier subcircuit (G = 50 V/V, 350 kHz BW, +5V supply)
.subckt INA180A2 inp inn out vcc
B_GAIN int_v 0 V = min(V(vcc)-0.05, max(0.01, 50.0 * (V(inp) - V(inn))))
R_BW int_v out 1k
C_BW out 0 450p IC=0.01
.ends

V_VSYS vsys 0 DC 7.40
V5V  v5v  0 DC 5.0
V3V3 v3v3 0 DC 3.3

* Firmware AUDIO_DESK_EN: OFF 0..1ms, ON 1..12ms, OFF (latch reset!) 12..15ms, ON 15..20ms
V_EN desk_en 0 PWL(0 0 0.95m 0 1.0m 3.3 11.95m 3.3 12.0m 0 14.95m 0 15.0m 3.3 20m 3.3)
R_EN desk_en 0 100k

* Real R530 = 20 mOhm shunt (CSR1206FK20L0) between VSYS and VSYS_HP + local decoupling
R530 vsys vsys_hp_raw 0.020
V_IR530 vsys_hp_raw vsys_hp DC 0
C_HP_DEC vsys_hp 0 10u IC=7.40
C_HP_HF  vsys_hp 0 100n IC=7.40

* Closed-loop U458 AUDIO_DESK_ACTIVE = (AUDIO_DESK_EN > 1.65V) AND (AUDIO_FAULT_N > 1.65V)
B_DESK_ACT desk_act 0 V = 0.5*(1 + tanh((V(desk_en)-1.65)*15)) * 0.5*(1 + tanh((V(fault_n)-1.65)*15))

* Real resistive/switched load on VSYS_HP gated by desk_act (LT8582 ~SHDN1/2):
*   1.0..2.5ms:  0.70 A idle desktop (R = 10.57 Ohm)
*   2.5..3.5ms:  1.55 A 0dBFS music peak (R = 4.77 Ohm -> 31 mV across R530 -> 1.55V INA -> NO trip!)
*   3.5..5.0ms:  0.70 A normal
*   5.0..12.0ms: 3.20 A short-circuit fault (R = 2.31 Ohm -> 64 mV across R530 -> 3.20V INA -> TRIPS & SHUTS OFF!)
*   15.0..20.0ms: 0.70 A normal after latch reset
V_TCLK tclk 0 PWL(0 0 20m 20m)
B_RLOAD_G g_load 0 V = (V(tclk) < 2.5m) ? (1.0/10.57) : ((V(tclk) < 3.5m) ? (1.0/4.77) : ((V(tclk) < 5.0m) ? (1.0/10.57) : ((V(tclk) < 12.0m) ? (1.0/2.31) : (1.0/10.57))))
B_HP_LOAD vsys_hp 0 I = V(desk_act) * V(vsys_hp) * V(g_load)

* U453 INA180A2 sensing across real R530 (vsys - vsys_hp) -> R540=4.7k / C506=100nF (tau=470us) -> OC_V_FILT
X_U453 vsys vsys_hp_raw oc_raw v5v INA180A2
R540 oc_raw oc_filt 4.7k
C506 oc_filt 0 100n IC=0

* OC_V_REF = 2.50 V (R541=10k / R542=10k on +5V0_AUDIO) -> 2.50 A trip threshold
R541 v5v oc_ref 10k
R542 oc_ref 0 10k
C507 oc_ref 0 100n IC=2.5

* U454A (LM393A): +IN = OC_V_REF (2.50V), -IN = OC_V_FILT -> pulls OC_NODE_A LOW when I_HP > 2.50A!
X_U454A oc_ref oc_filt node_a LM393_OC

* Q403 (BC857B PNP) + R543/R549/R552/R547/R548 + D416 reset diode to AUDIO_DESK_EN
Q403 q_coll q_base v3v3 QPNP
R543 v3v3 q_base 22k
R549 q_base node_a 10k
R552 q_base outb 10k
R547 q_coll latch_h 4.7k
R548 latch_h 0 10k
C_LATCH_P latch_h 0 100p IC=0
D416 latch_h desk_en DBAT

* FIXED U454B (LM393B) polarity: Pin 5 (+IN) = OC_REF_1V65 (1.65V), Pin 6 (-IN) = OC_LATCH_H!
*   Normal (OC_LATCH_H = 0V < 1.65V): OC_OUTB is Hi-Z (3.3V via R551) -> AUDIO_FAULT_N = 3.3V (NO boot lockup!)
*   Tripped (OC_LATCH_H ~ 2.15V > 1.65V): OC_OUTB pulled LOW -> pulls AUDIO_FAULT_N LOW via D415 & self-latches Q403!
R545 v3v3 ref_b 10k
R546 ref_b 0 10k
X_U454B ref_b latch_h outb LM393_OC

R495 v3v3 fault_n 10k
D415 fault_n outb DBAT
R551 v3v3 outb 100k

* Safety #5: K404 / K405 software selector switching between J401 (3.5mm) and J402 (4.4mm):
*   J401_L_P / J401_R_P have R537=10k / R538=10k bleed + TIP_SW detect divider to GND;
*   J402_L_P/L_N/R_P/R_N have dedicated 4x 100k bleeders R574..R577 to GND (Audit M3).
V_DESK jack_lp 0 DC 11.9
V_3V3  v33     0 DC 3.3
V_SEL  sel_44  0 PWL(0 0 4.9m 0 5.0m 3.3 20m 3.3)
.model SW_NC SW(Ron=0.05 Roff=1e9 Vt=1.65 Vh=0.05)
S_44_NO  jack_lp j402_lp sel_44 0 SW_NC
S_35_NC  jack_lp j401_lp v33 sel_44 SW_NC
R537 j401_lp 0 10k
R538 j401_rp 0 10k
R574 j402_lp 0 100k
C_TRRS j401_lp 0 1n IC=0
C_PENT j402_lp 0 1n IC=0

.control
tran 20u 20m 0 20u uic
let i_r530 = i(V_IR530)
meas tran oc_fault_boot    find v(fault_n) at=0.5m
meas tran oc_i_music_pk    find i_r530     at=3.0m
meas tran oc_ina_music_v   find v(oc_raw)  at=3.0m
meas tran oc_fault_normal  find v(fault_n) at=4.5m
meas tran oc_i_short_pk    max  i_r530     from=5.0m to=6.5m
meas tran oc_fault_short   find v(fault_n) at=6.5m
meas tran oc_i_after_trip  find i_r530     at=6.5m
meas tran oc_latch_h_trip  find v(latch_h) at=8.0m
meas tran oc_fault_latched find v(fault_n) at=11.0m
meas tran oc_fault_reset   find v(fault_n) at=16.0m
meas tran oc_i_resumed     find i_r530     at=17.0m
meas tran j401_v_iem  find v(j401_lp) at=4.0m
meas tran j402_v_iem  find v(j402_lp) at=4.0m
meas tran j401_v_desk find v(j401_lp) at=10.0m
meas tran j402_v_desk find v(j402_lp) at=10.0m
print oc_fault_boot oc_i_music_pk oc_ina_music_v oc_fault_normal oc_i_short_pk oc_fault_short oc_i_after_trip oc_latch_h_trip oc_fault_latched oc_fault_reset oc_i_resumed
set wr_singlescale
set wr_vecnames
wrdata out/audio_oc_latch_k404.dat i_r530 v(oc_filt) v(latch_h) v(fault_n) v(desk_en) v(j401_lp) v(j402_lp)
quit
.endc
.end
"""
    m = run_spice(ngspice_bin, "audio_oc_latch_k404", oc_cir)
    assert m["oc_fault_boot"] > 3.1, f"U454B boot polarity broken (AUDIO_FAULT_N locked LOW at boot!): {m}"
    assert 1.45 <= m["oc_i_music_pk"] <= 1.65, f"Real R530 1.55A music load current off: {m}"
    assert 1.45 <= m["oc_ina_music_v"] <= 1.65, f"INA180A2 50V/V output mismatch on R530=20mR: {m}"
    assert m["oc_fault_normal"] > 3.1, f"False OC trip under 1.55A music peak: {m}"
    assert m["oc_i_short_pk"] > 2.8, f"Short-circuit fault current did not flow through R530: {m}"
    assert m["oc_fault_short"] < 0.45, f"OC did not trip during 3.2A short: {m}"
    assert m["oc_i_after_trip"] < 0.05, f"Closed-loop LT8582 shutdown failed after OC trip: {m}"
    assert m["oc_latch_h_trip"] > 1.85, f"OC_LATCH_H did not exceed 1.65V reference: {m}"
    assert m["oc_fault_latched"] < 0.45, f"OC did not stay self-latched after I_HP=0A: {m}"
    assert m["oc_fault_reset"] > 3.1, f"OC did not reset after AUDIO_DESK_EN=0: {m}"
    assert 0.60 <= m["oc_i_resumed"] <= 0.80, f"Normal 0.70A operation did not resume after reset: {m}"
    assert m["j401_v_iem"] > 11.8, f"J401 not active when AUDIO_OUT_SEL=0: {m}"
    assert m["j402_v_iem"] < 0.01, f"J402 not isolated when AUDIO_OUT_SEL=0: {m}"
    assert m["j401_v_desk"] < 0.01, f"J401 not isolated when AUDIO_OUT_SEL=1: {m}"
    assert m["j402_v_desk"] > 11.8, f"J402 not active when AUDIO_OUT_SEL=1: {m}"
    return m


def _sim_xu316_rst_level_shift(ngspice_bin: str) -> dict[str, float]:
    """P19 U410 SN74AXC1T45DBVR: XU316 RST_N 3.3V (+3V3_MCU) -> 1.8V (+1V8_SYS VDDIOB18) translation + I_off isolation.
    Verifies XU316.21 RST_N never exceeds 2.3V abs max (stays <= 1.82V) and zero back-power when +1V8_SYS=0V.
    """
    cir = """* P19 U410 SN74AXC1T45DBVR: XU_RESET_N (3.3V -> 1.8V VDDIOB18) Level Translation & I_off Isolation
.option reltol=1e-3 abstol=1e-10 vntol=1e-5

V_3V3 v3v3_mcu 0 DC 3.30
* +1V8_SYS (VDDIOB18): OFF 0..4ms (I_off isolation test!), ramps 0->1.80V at 4..4.5ms, stays 1.80V to 22ms
V_1V8 v1v8_sys 0 PWL(0 0 4.0m 0 4.5m 1.80 22m 1.80)

* RA8P1 P710 (XU_RESET_N on +3V3_MCU):
*   0..4ms:   Driven HIGH 3.3V while +1V8_SYS=0V (worst-case back-power test!)
*   4..10ms:  Held LOW 0V during +1V8_SYS startup (safe XU316 reset)
*   10..16ms: Driven HIGH 3.3V -> translates to 1.80V on XU_RESET_N_1V8
*   16..18ms: Active reset pulse LOW 0V
*   18..22ms: Released HIGH 3.3V -> 1.80V
V_MCU_RST xu_rst_3v3 0 PWL(0 3.3 3.9m 3.3 4.0m 0.0 10.0m 0.0 10.02m 3.3 16.0m 3.3 16.02m 0.0 18.0m 0.0 18.02m 3.3 22m 3.3)

* U410 SN74AXC1T45DBVR (VCCA=+3V3_MCU, VCCB=+1V8_SYS, DIR=VCCA -> A-to-B):
*   I_off partial power-down: output stage is Hi-Z (100 Meg) whenever VCCA < 0.65V or VCCB < 0.65V!
*   Active CMOS B-side driver: Ron ~ 25 Ohm to VCCB (HIGH) or GND (LOW)
B_IOFF_EN ioff_ok 0 V = 0.5*(1 + tanh((V(v3v3_mcu) - 0.65)*25)) * 0.5*(1 + tanh((V(v1v8_sys) - 0.65)*25))
B_IN_HI   in_hi   0 V = 0.5*(1 + tanh((V(xu_rst_3v3) - 0.5*V(v3v3_mcu))*12))
B_DRV_B   b_drv   0 V = V(v1v8_sys) * V(in_hi)
B_OUT_B   b_drv xu_rst_1v8 I = V(ioff_ok) * (V(b_drv) - V(xu_rst_1v8)) / 25.0 + (1 - V(ioff_ok)) * (V(b_drv) - V(xu_rst_1v8)) / 1e8

* R555 = 100k pull-down on XU_RESET_N_1V8 (B-side) + XU316 Pin 21 input capacitance (15pF) & ESD clamp to VDDIOB18
R555 xu_rst_1v8 0 100k
C_XU_PIN xu_rst_1v8 0 15p IC=0
V_IBACK xu_rst_1v8 xu_pin_int DC 0
D_ESD_HI xu_pin_int v1v8_sys D_ESD18
.model D_ESD18 D(IS=1e-13 N=1.05 RS=5)

.control
tran 10u 22m 0 10u uic
let i_back = abs(i(V_IBACK))
meas tran v_rst_ioff_max  max v(xu_rst_1v8) from=0.2m to=3.8m
meas tran i_back_ioff_max max i_back        from=0.2m to=3.8m
meas tran v_rst_low_v     find v(xu_rst_1v8) at=8.0m
meas tran v_rst_high_v    find v(xu_rst_1v8) at=13.0m
meas tran v_rst_pulse_low find v(xu_rst_1v8) at=17.0m
meas tran v_rst_max_all   max v(xu_rst_1v8)  from=0 to=22m
print v_rst_ioff_max i_back_ioff_max v_rst_low_v v_rst_high_v v_rst_pulse_low v_rst_max_all
set wr_singlescale
set wr_vecnames
wrdata out/audio_xu316_rst_1v8.dat v(v1v8_sys) v(xu_rst_3v3) v(xu_rst_1v8)
quit
.endc
.end
"""
    m = run_spice(ngspice_bin, "audio_xu316_rst_1v8", cir)
    assert m["v_rst_ioff_max"] < 0.05, f"U410 failed I_off isolation when +1V8_SYS=0V: {m['v_rst_ioff_max']} V"
    assert m["i_back_ioff_max"] < 1e-6, f"Back-power current into XU316 VDDIOB18 > 1uA: {m['i_back_ioff_max']} A"
    assert m["v_rst_low_v"] < 0.10, f"XU316 RST_N LOW too high: {m['v_rst_low_v']} V"
    assert 1.75 <= m["v_rst_high_v"] <= 1.85, f"XU316 RST_N HIGH out of 1.8V VDDIOB18 target: {m['v_rst_high_v']} V"
    assert m["v_rst_pulse_low"] < 0.10, f"XU316 RST_N active reset pulse failed: {m['v_rst_pulse_low']} V"
    assert m["v_rst_max_all"] <= 2.00, f"XU316 RST_N exceeded 2.0V (abs max 2.3V): {m['v_rst_max_all']} V"
    return m


def test_dac_iv_lpf_and_hp_amp_dc_fault(ngspice_bin: str) -> dict:
    """Exported Audio SPICE verification entry point."""
    neg = _sim_tps63700_neg_rail(ngspice_bin)
    lt8582 = _sim_lt8582_dual_rails(ngspice_bin)
    iv = _sim_dac_iv_lpf(ngspice_bin)
    dc = _sim_dc_fault_relay(ngspice_bin)
    buf = _sim_buf634a_sharing(ngspice_bin)
    mic = _sim_trrs_mic_bias(ngspice_bin)
    safety = _sim_oc_latch_and_k404(ngspice_bin)
    xu_rst = _sim_xu316_rst_level_shift(ngspice_bin)
    return {
        "pass": True,
        "tps63700_neg_rail": {
            "vout_avg_v": neg["vout_avg"],
            "duty_avg": neg["duty_avg"],
            "vpp_rip_v": neg["vpp_rip"],
        },
        "lt8582_fig7_dual_rails": {
            "vpos_12v_avg_v": round(lt8582["vpos_12v_avg"], 4),
            "vneg_12v_avg_v": round(lt8582["vneg_12v_avg"], 4),
            "vneg_12v_rip_v": round(lt8582["vneg_12v_rip"], 4),
            "vc459_12v_avg_v": round(lt8582["vc459_12v_avg"], 4),
            "d401_vrev_pk_v": round(lt8582["d401_vrev_pk"], 4),
            "duty2_12v_avg": round(lt8582["duty2_12v_avg"], 4),
            "vpos_8v5_avg_v": round(lt8582["vpos_8v5_avg"], 4),
            "vneg_8v5_avg_v": round(lt8582["vneg_8v5_avg"], 4),
        },
        "dac_iv_lpf": {
            "gain_1khz_db": iv["g_1khz"],
            "flat_20hz_db": iv["flat_20hz"],
            "flat_20khz_db": iv["flat_20khz"],
            "f_3db_hz": iv["f_3db"],
            "atten_1mhz_db": iv["atten_1mhz"],
            "iv_cm_dc_v": iv["iv_cm_dc"],
            "dac_dc_off_v": iv["dac_dc_off"],
            "dac_diff_pk_v": iv["dac_diff_pk"],
            "iem_leg_pk_v": iv["iem_leg_pk"],
            "desk_leg_pk_v": iv["desk_leg_pk"],
        },
        "hp_dc_fault_relay": dc,
        "buf634a_ballast_sharing": {
            "v_load_pk_v": buf["v_load_pk"],
            "p_btl_w_32ohm": buf["p_btl_w"],
            "ib1_pk_ma": buf["ib1_ma"],
            "ib2_pk_ma": buf["ib2_ma"],
        },
        "trrs_mic_bias_and_detect": {
            "hs_bias_v": mic["hs_bias_v"],
            "trs_short_ma": mic["trs_short_ma"],
            "fc_rf_hz": mic["fc_rf_hz"],
            "det_unplug_v": mic["det_unplug_v"],
            "det_plug_v": mic["det_plug_v"],
        },
        "safety_oc_latch_and_k404": safety,
        "xu316_rst_1v8_level_shift": xu_rst,
    }


def main() -> int:
    ngspice_bin = find_ngspice()
    res = test_dac_iv_lpf_and_hp_amp_dc_fault(ngspice_bin)
    print(json.dumps(res, indent=2))
    print("PASS bench_audio")
    return 0


if __name__ == "__main__":
    sys.exit(main())
