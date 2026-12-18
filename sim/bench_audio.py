#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Audio SPICE verification bench (RA8HW-74 / 91 / 92):
1. TPS629210 (+5.436V) + TPS63700DRCR (-5.495V) inverting buck-boost & duty margin.
2. ES9039Q2M (+1.65V CM bias, 200R||4.7nF I/V, 100R/15nF LPF, 22uF AC-coupling) + OPA1622/OPA1656 headroom.
3. Biased LM339 window detector (+/-350mV, BAT54S clamp, 2-pole LPF): 20 Hz 10Vpk bass immunity & +/-12V fault (<20ms, SENSE >= +0.3V).
4. 2x BUF634AIDR per BTL leg current sharing with 0.22 ohm ballast @ 5.49k feedback (1.49 W/ch 32 ohm).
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
quit
.endc
.end
"""
    m = run_spice(ngspice_bin, "audio_tps63700_neg", netlist)
    assert -5.70 <= m["vout_avg"] <= -5.30, f"TPS63700 Vout out of regulation (-5.495V nom): {m['vout_avg']} V"
    assert m["duty_avg"] < 0.70, f"TPS63700 duty cycle too high ({m['duty_avg']*100:.1f}% vs 87.5% max)"
    return m


def _sim_dac_iv_lpf(ngspice_bin: str) -> dict[str, float]:
    """AC + full-scale transient response of ES9039Q2M -> OPA1612 (+1.65V CM, 200R||4.7nF + 100R/15nF + 22uF AC) -> OPA1622/OPA1656."""
    netlist = """
* Audio Power & DAC ES9039Q2M + OPA1612 (+1.65V CM Bias, 200R/4.7nF, 22uF AC Coupling) + Amp Headroom
.subckt OPA_BEH inp inn out vcc vee
E1 n1 0 inp inn 3.16e6
R1 n1 n2 100
C1 n2 0 12.6u
Gout 0 out n2 0 0.02
Rout out 0 50
.ends

V_VCC vcc 0 DC 5.0
V_VEE vee 0 DC -5.0
V_CM vcm 0 DC 1.65

* ES9039Q2M Norton diff current source: 1.88mA rms (2.66mA? 3.76mApk 0dBFS) AC per leg, 390 ohm DAC Z
I_DAC_P vcm es_lp SIN(0 3.76m 1k) AC 1.88m
R_DAC_P es_lp vcm 390
I_DAC_N es_ln vcm SIN(0 3.76m 1k) AC 1.88m
R_DAC_N es_ln vcm 390

* U416A / U416B OPA1612 I/V stages biased at +1.65V (R_iv=200 || C_iv=4.7n)
X_IV_P vcm es_lp iv_lp vcc vee OPA_BEH
R_IV_P es_lp iv_lp 200
C_IV_P es_lp iv_lp 4.7n

X_IV_N vcm es_ln iv_ln vcc vee OPA_BEH
R_IV_N es_ln iv_ln 200
C_IV_N es_ln iv_ln 4.7n

* Post-I/V 2nd-order RC filter (100R / 15nF) + 22uF AC coupling (C474/C475) + 10k GND bias (R471)
R_POST_P iv_lp lp_f 100
C_POST_P lp_f 0 15n
C_AC_P lp_f dac_l_p 22u IC=1.65
R_BIAS_P dac_l_p 0 10k

R_POST_N iv_ln ln_f 100
C_POST_N ln_f 0 15n
C_AC_N ln_f dac_l_n 22u IC=1.65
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
meas ac g_20hz find vdb(dac_diff) at=20
meas ac g_1khz find vdb(dac_diff) at=1k
meas ac g_20khz find vdb(dac_diff) at=20k
meas ac g_1mhz find vdb(dac_diff) at=1MEG
let g_target = g_1khz - 3.0103
meas ac f_3db when vdb(dac_diff)=g_target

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
    assert abs(m["iv_cm_dc"] - 1.65) < 0.05, f"OPA1612 CM not biased at +1.65V: {m['iv_cm_dc']} V"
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
C1 s1 0 1u IC=2.3085
R2 s1 sense_lp 100k
C2 sense_lp 0 1u IC=2.3085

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
""" + ("""
meas tran v_fault_min min v(fault_n) from=300m to=500m
meas tran s1_min min v(s1) from=300m to=500m
meas tran s1_max max v(s1) from=300m to=500m
meas tran sense_min min v(sense_lp) from=300m to=500m
meas tran sense_max max v(sense_lp) from=300m to=500m
print v_fault_min s1_min s1_max sense_min sense_max
""" if abs(fault_v) <= 0.1 else f"""
meas tran v_fault_min min v(fault_n) from=20m to={t_end}
meas tran s1_min min v(s1) from=10m to={t_end}
meas tran s1_max max v(s1) from=10m to={t_end}
meas tran sense_min min v(sense_lp) from=10m to={t_end}
meas tran sense_max max v(sense_lp) from=10m to={t_end}
meas tran t_relay_open when v(coil_state)=1.2 cross=LAST
let t_trip_ms = (t_relay_open - 50m) * 1000.0
print v_fault_min s1_min s1_max sense_min sense_max t_trip_ms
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

* 0.22 ohm Vishay WSLP0805R2200FEA ballast resistors
R_BAL1 b1_out desk_lp 0.22
R_BAL2 b2_out desk_lp 0.22

* Composite feedback: Rf=5.49k, effective Rg/2=1k -> G=6.49 (0.752*6.49 = 4.88 Vpk)
R_FB desk_lp fb_n 5.49k
R_G fb_n 0 1k

* 16 ohm half-BTL load (32 ohm BTL = 1.5 W/ch at 9.80 Vpk diff)
R_LOAD desk_lp 0 16

.tran 20u 5m

.control
run
meas tran v_load_pk max v(desk_lp) from=1m to=5m
meas tran i_b1_pk_ma max abs(i(R_BAL1))*1000 from=1m to=5m
meas tran i_b2_pk_ma max abs(i(R_BAL2))*1000 from=1m to=5m
let p_btl_w = (v_load_pk * v_load_pk) / 16.0
let i_b1_calc = max((v(b1_out)-v(desk_lp))/0.22)*1000
let i_b2_calc = max((v(b2_out)-v(desk_lp))/0.22)*1000
print v_load_pk p_btl_w i_b1_calc i_b2_calc
quit
.endc
.end
"""
    # Measure via explicit current probes V_PRB1, V_PRB2 so ngspice meas always captures clean branch currents
    netlist_probe = netlist.replace(
        "R_BAL1 b1_out desk_lp 0.22\nR_BAL2 b2_out desk_lp 0.22",
        "V_PRB1 b1_out b1_m 0\nR_BAL1 b1_m desk_lp 0.22\nV_PRB2 b2_out b2_m 0\nR_BAL2 b2_m desk_lp 0.22",
    ).replace(
        "meas tran i_b1_pk_ma max abs(i(R_BAL1))*1000 from=1m to=5m\nmeas tran i_b2_pk_ma max abs(i(R_BAL2))*1000 from=1m to=5m\nlet p_btl_w = (v_load_pk * v_load_pk) / 16.0\nlet i_b1_calc = max((v(b1_out)-v(desk_lp))/0.22)*1000\nlet i_b2_calc = max((v(b2_out)-v(desk_lp))/0.22)*1000\nprint v_load_pk p_btl_w i_b1_calc i_b2_calc",
        "meas tran i_b1_pk_ma max i(V_PRB1) from=1m to=5m\nmeas tran i_b2_pk_ma max i(V_PRB2) from=1m to=5m\nlet p_btl_w = (v_load_pk * v_load_pk) / 16.0\nlet ib1_ma = i_b1_pk_ma * 1000.0\nlet ib2_ma = i_b2_pk_ma * 1000.0\nprint v_load_pk p_btl_w ib1_ma ib2_ma",
    )
    m = run_spice(ngspice_bin, "audio_buf634a_ballast", netlist_probe)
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
    """Safety #1 (R530 20mR + INA180A2 + LM393 + Q403 + BAT54J OC latch) & Safety #5 (K404 J401 bleed)."""
    oc_cir = """* Safety #1: R530 (20mR) + INA180A2 (50V/V -> 1.00V/A) + LM393 + Q403 Latch
.model DBAT D(IS=2e-7 RS=1.2 N=1.08)
.model QPNP PNP(IS=1e-14 BF=200 VAF=80)
.model SW_OC SW(Ron=0.15 Roff=1e9 Vt=2.5 Vh=0.01)

V5V  v5v  0 DC 5.0
V3V3 v3v3 0 DC 3.3
V_EN desk_en 0 PWL(0 0 0.9m 0 1m 3.3 11.9m 3.3 12m 0 14.9m 0 15m 3.3 20m 3.3)
R_EN desk_en 0 100k
I_LOAD 0 i_meas PWL(0 0 1m 0.7 2.5m 1.55 3.5m 1.55 3.6m 0.7 4.9m 0.7 5.0m 3.2 7.0m 3.2 7.1m 0.0 14.9m 0.0 15m 0.7 20m 0.7)
R_SENS i_meas 0 1.0
B_INA oc_raw 0 V = min(4.9, max(0.01, V(i_meas)))
R540 oc_raw oc_filt 4.7k
C506 oc_filt 0 100n IC=0
R541 v5v oc_ref 10k
R542 oc_ref 0 10k
C507 oc_ref 0 100n
B_OUTA outa_ctrl 0 V = (V(oc_filt) > V(oc_ref)) ? 5.0 : 0.0
S_U454A node_a 0 outa_ctrl 0 SW_OC
Q403 q_coll q_base v3v3 QPNP
R543 v3v3 q_base 22k
R549 q_base node_a 10k
R552 q_base outb 10k
R547 q_coll latch_h 4.7k
R548 latch_h 0 10k
D416 latch_h desk_en DBAT
R545 v3v3 ref_b 10k
R546 ref_b 0 10k
B_OUTB outb_ctrl 0 V = (V(latch_h) > V(ref_b)) ? 5.0 : 0.0
S_U454B outb 0 outb_ctrl 0 SW_OC
R495 v3v3 fault_n 10k
D415 fault_n outb DBAT
R551 v3v3 outb 100k

* Safety #5: K404 / K405 software selector switching between J401 (3.5mm) and J402 (4.4mm) + 100k bleed (R537/R538)
V_DESK jack_lp 0 DC 11.9
V_3V3  v33     0 DC 3.3
V_SEL  sel_44  0 PWL(0 0 4.9m 0 5.0m 3.3 20m 3.3)
.model SW_NC SW(Ron=0.05 Roff=1e9 Vt=1.65 Vh=0.05)
S_44_NO  jack_lp j402_lp sel_44 0 SW_NC
S_35_NC  jack_lp j401_lp v33 sel_44 SW_NC
R537 j401_lp 0 100k
R538 j402_lp 0 100k
C_TRRS j401_lp 0 1n IC=0
C_PENT j402_lp 0 1n IC=0

.control
tran 20u 20m uic
meas tran oc_fault_normal find v(fault_n) at=4.5m
meas tran oc_fault_short  find v(fault_n) at=6.5m
meas tran oc_fault_latched find v(fault_n) at=11.0m
meas tran oc_fault_reset  find v(fault_n) at=16.0m
meas tran j401_v_iem  find v(j401_lp) at=4.0m
meas tran j402_v_iem  find v(j402_lp) at=4.0m
meas tran j401_v_desk find v(j401_lp) at=10.0m
meas tran j402_v_desk find v(j402_lp) at=10.0m
print oc_fault_normal oc_fault_short oc_fault_latched oc_fault_reset j401_v_iem j402_v_iem j401_v_desk j402_v_desk
quit
.endc
.end
"""
    m = run_spice(ngspice_bin, "audio_oc_latch_k404", oc_cir)
    assert m["oc_fault_normal"] > 3.1, f"False OC trip under 1.55A sine: {m}"
    assert m["oc_fault_short"] < 0.45, f"OC did not trip during 3.2A short: {m}"
    assert m["oc_fault_latched"] < 0.45, f"OC did not stay latched after LT8582 off: {m}"
    assert m["oc_fault_reset"] > 3.1, f"OC did not reset after AUDIO_DESK_EN=0: {m}"
    assert m["j401_v_iem"] > 11.8, f"J401 not active when AUDIO_OUT_SEL=0: {m}"
    assert m["j402_v_iem"] < 0.01, f"J402 not isolated when AUDIO_OUT_SEL=0: {m}"
    assert m["j401_v_desk"] < 0.01, f"J401 not isolated when AUDIO_OUT_SEL=1: {m}"
    assert m["j402_v_desk"] > 11.8, f"J402 not active when AUDIO_OUT_SEL=1: {m}"
    return m


def test_dac_iv_lpf_and_hp_amp_dc_fault(ngspice_bin: str) -> dict:
    """Exported Audio SPICE verification entry point."""
    neg = _sim_tps63700_neg_rail(ngspice_bin)
    iv = _sim_dac_iv_lpf(ngspice_bin)
    dc = _sim_dc_fault_relay(ngspice_bin)
    buf = _sim_buf634a_sharing(ngspice_bin)
    mic = _sim_trrs_mic_bias(ngspice_bin)
    safety = _sim_oc_latch_and_k404(ngspice_bin)
    return {
        "tps63700_neg_rail": {
            "vout_avg_v": neg["vout_avg"],
            "duty_avg": neg["duty_avg"],
            "vpp_rip_v": neg["vpp_rip"],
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
    }


def main() -> int:
    ngspice_bin = find_ngspice()
    res = test_dac_iv_lpf_and_hp_amp_dc_fault(ngspice_bin)
    print(json.dumps(res, indent=2))
    print("PASS bench_audio")
    return 0


if __name__ == "__main__":
    sys.exit(main())
