#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Power ngspice Behavioral & Circuit Verification Bench (RA8HW-72).

Exports:
- `test_power_button_and_2s_sequencing(ngspice_bin)`
- `test_bq25798_and_s8252_2s_protection(ngspice_bin)`
- `test_dual_usbc_bbm_backfeed_reject(ngspice_bin)`
- `test_dual_usbc_otg_reverse_block_and_ilim(ngspice_bin)`
- `test_dual_usbc_simultaneous_20v_sink_5v_otg(ngspice_bin)`

All schematics values match ereader_rev1 live netlist:
- C281 = 100u (GRM31CR61A107ME39L) + R288 = 100R -> 10 ms RC charge + LM66100 RCB hold-up
- U231 TPS3700DDCR (R289 = 154k 0.1%, R290 = 10.0k 0.1%, C284 = 1nF): 6.560V rise / 6.470V fall
- U210 S-8252AAG + Q210/Q211 SiS406DN back-to-back body diodes + U213 BQ25798 2S NVDC/JEITA
- Dual USB-C Q200+Q201 / Q200B+Q201B SiS412DN back-to-back common-drain MOSFETs with body diodes
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

NGSPICE_DEFAULT = r"C:\Spice64\bin\ngspice_con.exe"
OUT_DIR = Path(__file__).resolve().parent / "out"


def _run_ngspice(ngspice_bin: str, cir_name: str, netlist: str, timeout: int = 90) -> dict[str, float]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cir_path = OUT_DIR / cir_name
    log_path = OUT_DIR / f"{Path(cir_name).stem}.log"
    cir_path.write_text(netlist.strip() + "\n", encoding="utf-8")

    proc = subprocess.run(
        [ngspice_bin, "-b", str(cir_path)],
        cwd=OUT_DIR.parent,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    combined = proc.stdout + ("\n" + proc.stderr if proc.stderr else "")
    log_path.write_text(combined, encoding="utf-8")
    low = combined.lower()
    if proc.returncode != 0 or "fatal" in low or "simulation interrupted" in low:
        raise RuntimeError(f"ngspice exited {proc.returncode} on {cir_name}:\n{combined[-1200:]}")

    meas: dict[str, float] = {}
    for m in re.finditer(
        r"^\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)",
        combined,
        re.MULTILINE,
    ):
        meas[m.group(1).lower()] = float(m.group(2))
    return meas


def test_power_button_and_2s_sequencing(ngspice_bin: str = NGSPICE_DEFAULT) -> dict:
    """Verify TRUE open-drain MAIN_PWR_EN (R293=10k PU + R271/R280/R428=470k PDs),
    TPS7A1633 (+3V3_AON), LM66100 (~CE=VOUT RCB) + R288=100R + C281=100u (GRM31CR61A107ME39L),
    LTC2954ITS8-1 + TPS3700 (154k/10.0k: 6.560V rise / 6.470V fall hysteresis) -> TPS62933 (3.328V),
    high-side Q200+Q201 back-to-back SiS412DN wet-port gate-source clamp (0..15V up to 28V),
    off-state +3V3_MCU backfeed isolation, and D215/F200 reverse-polarity crowbar.
    """
    # --- Simulation 1: TRUE Open-Drain 2S Sequencing, C281=100uF Hold-Up, TPS3700 Hysteresis, & Active Discharge ---
    seq_cir = """* Power: TRUE Open-Drain MAIN_PWR_EN, C281=100uF (GRM31CR61A107ME39L), TPS3700 Rise/Fall Hyst, LM66100 RCB
.option reltol=1e-3 abstol=1e-9 vntol=1e-5 itl4=100

* VSYS profile:
*   0..10 ms:  0 -> 7.4V startup ramp (crosses TPS3700 rising 6.56V around ~8.86ms)
*   10..70 ms: 7.4V steady (C281=100uF charges through R288=100R, tau=10ms -> settled by 60ms)
*   60..64 ms: Pushbutton POWER_SW_PB_N pressed -> latches MAIN_PWR_EN HIGH -> +3V3_MCU ramps to 3.32V
*   70..130ms: Brownout ramp 7.4V -> 5.4V (crosses TPS3700 falling 6.47V around ~97.9ms -> active discharge!)
*   135..140ms: VSYS collapses 5.4V -> 0V (verifies LM66100 ~CE=VOUT RCB + C281=100uF hold-up!)
V_VSYS vsys 0 PWL(0 0 10m 7.4 70m 7.4 130m 5.4 135m 5.4 140m 0.0 160m 0.0)

* U220 TPS7A1633DGNR: VSYS (EN=100k to VSYS) -> +3V3_AON (3.30V LDO when VSYS > 3.5V)
R270 vsys ldo_en 100k
B_AON aon_drv 0 V = 3.30 * 0.5*(1 + tanh((V(vsys)-3.6)*10)) * 0.5*(1 + tanh((V(ldo_en)-1.2)*10))
R_AON_OUT aon_drv v33_aon 0.5
C257 v33_aon 0 10u IC=0
R_AON_LOAD v33_aon 0 3.3k

* U230 LM66100DCKR (~CE=VOUT reverse-current blocking, 141 mOhm) + R288 (100R) + C281 (100u GRM31CR61A107ME39L) -> +3V3_AON_HOLD
B_LM66100 v33_aon vout_lm I = (V(v33_aon) > V(vout_lm)) ? (V(v33_aon)-V(vout_lm))/0.141 : 0
R288 vout_lm v33_aon_hold 100
C281 v33_aon_hold c281_esr 100u IC=0
R_C281_ESR c281_esr 0 10m
R_HOLD_LOAD v33_aon_hold 0 330k

* U231 TPS3700DDCR (Pin 3=INA+, Pin 1=OUTA open-drain): R289=154k (0.1%), R290=10.0k (0.1%), C284=1nF
* TI TPS3700 spec: V_IT+ = 400.0 mV (VSYS = 6.560V), V_HYS = 5.5 mV typ -> V_IT- = 394.5 mV (VSYS = 6.470V)
R289 vsys vsys_uvlo_sense 154k
R290 vsys_uvlo_sense 0 10k
C284 vsys_uvlo_sense 0 1n IC=0
C_UV_STATE uv_state 0 100p IC=0
B_UV_CMP uv_tgt 0 V = (V(vsys_uvlo_sense) >= 0.400 - 0.0055 * V(uv_state)) ? 1.0 : 0.0
R_UV_TAU uv_tgt uv_state 1k
G_UV_OD main_pwr_en 0 VALUE = { (V(uv_state) < 0.5) ? V(main_pwr_en)/20.0 : 0.0 }

* Pushbutton stimulus POWER_SW_PB_N (active-low pulse at t = 60ms..64ms after C281 100uF settles)
V_PB pb_sw_n 0 PULSE(3.3 0 60m 50u 50u 4m 200m)
R291 pb_sw_n pb_pin_n 1k
R292 v33_aon_hold pb_pin_n 10k
C287 pb_pin_n 0 100n IC=0

* U232 LTC2954ITS8-1 SR latch + true open-drain EN (pin 6, Ron ~ 20 Ohm when OFF)
C_PB_LATCH pb_latch 0 100p IC=0
B_PB_NEXT pb_next 0 V = (V(uv_state) < 0.5) ? 0.0 : ((V(pb_pin_n) < 1.0) ? 1.0 : V(pb_latch))
R_PB_TAU pb_next pb_latch 2k
G_LTC_OD main_pwr_en 0 VALUE = { (V(pb_latch) < 0.5) ? V(main_pwr_en)/20.0 : 0.0 }

* TRUE R293 = 10k PU to +3V3_AON_HOLD + ALL 3 real 470k PDs (R271, R280, R428) -> ~3.10 V HIGH!
R293 v33_aon_hold main_pwr_en 10k
R271 main_pwr_en 0 470k
R280 main_pwr_en 0 470k
R428 main_pwr_en 0 470k

* U233 74LVC1G14GW inverter: POWER_OFF_H = ~MAIN_PWR_EN
B_INV power_off_h 0 V = V(v33_aon_hold) * 0.5*(1 - tanh((V(main_pwr_en)-1.65)*10))

* U221 TPS62933DRLR (32.4k / 10.0k -> 3.392V, 1ms soft-start) -> +3V3_SYS -> FB200 -> +3V3_MCU
B_BUCK_TARGET buck_tgt 0 V = 0.8 * (1 + 32.4/10.0) * 0.5*(1 + tanh((V(main_pwr_en)-1.25)*12)) * 0.5*(1 + tanh((V(vsys)-3.8)*8))
R_SS buck_tgt ss_filt 1k
C_SS ss_filt 0 1u IC=0
B_BUCK_REG buck_reg 0 V = V(ss_filt)
R_BUCK_OUT buck_reg v33_sys 0.05
C264 v33_sys 0 22u IC=0
C265 v33_sys 0 22u IC=0
R274 v33_sys fb_node 32.4k
R275 fb_node 0 10k

* Active discharge switch Q221 + R276 22R when POWER_OFF_H > 1.5V
B_Q221_DIS v33_sys dis_drain I = (V(power_off_h) > 1.5) ? (V(v33_sys)-V(dis_drain))/0.5 : 0
R276 dis_drain 0 22

* FB200 -> +3V3_MCU + 10uF + load
R_FB200 v33_sys v33_mcu 0.05
C267 v33_mcu 0 10u IC=0
R_MCU_LOAD v33_mcu 0 33

.control
tran 50u 160m 0 50u uic
meas tran v_aon_nom FIND V(v33_aon) AT=70m
meas tran v_hold_nom FIND V(v33_aon_hold) AT=70m
meas tran v_en_on FIND V(main_pwr_en) AT=70m
meas tran v_mcu_on FIND V(v33_mcu) AT=70m
meas tran v_en_pre_pb MAX V(main_pwr_en) FROM=0m TO=59m
meas tran v_vsys_uvlo_rise FIND V(vsys) WHEN V(uv_state)=0.5 RISE=1
meas tran t_uvlo_trip WHEN V(main_pwr_en)=1.5 CROSS=LAST
meas tran v_vsys_at_trip FIND V(vsys) WHEN V(main_pwr_en)=1.5 CROSS=LAST
meas tran v_mcu_after_uvlo FIND V(v33_mcu) AT=132m
meas tran v_aon_after_collapse FIND V(v33_aon) AT=158m
meas tran v_hold_rcb_holdup FIND V(v33_aon_hold) AT=158m
set wr_singlescale
set wr_vecnames
wrdata out/bench_p2_sequencing.dat v(vsys) v(v33_aon) v(v33_aon_hold) v(pb_sw_n) v(main_pwr_en) v(v33_mcu) v(uv_state)
quit
.endc
.end
"""

    m_seq = _run_ngspice(ngspice_bin, "bench_p2_sequencing.cir", seq_cir)
    uvlo_hyst_v = m_seq.get("v_vsys_uvlo_rise", 0.0) - m_seq.get("v_vsys_at_trip", 0.0)
    m_seq["uvlo_hyst_v"] = round(uvlo_hyst_v, 4)

    # --- Simulation 2: Wet-Port High-Side Q200+Q201 Back-to-Back SiS412DN Vgs Clamp, Wired-OR BQ_CHG_CE_N, & VBUS_DET ---
    wet_cir = """* Power: SBU Detect + Back-to-Back Q200/Q201 SiS412DN (with Body Diodes) + High-Side Vgs Clamp + BQ_CHG_CE_N + VBUS_DET
.option reltol=1e-3 abstol=1e-9 itl4=100

* Realistic SiS412DN-T1-GE3 N-MOSFET subcircuit (30V, Rds(on) ~ 13.5 mOhm @ Vgs=10V) with explicit anti-parallel body diode
.subckt SIS412DN d g s
M1 d_int g s s N_SIS412
R_D d d_int 6m
D_BD s d D_BODY_SIS
.model N_SIS412 NMOS(VTO=2.0 KP=20.0 RD=4m RS=3.5m CBD=250p CBS=250p)
.model D_BODY_SIS D(IS=2e-9 N=1.08 RS=0.05 BV=30 IBV=1m CJO=300p)
.ends

V_LDO ldo_3v3 0 3.30
V_AON v33_aon 0 0.0
V_MCU v33_mcu 0 0.0

* SBU1 liquid detect: 10M dry (0..2ms, 4..6ms, 8..10ms, 12..14ms, 16..18ms) vs 500R wet (odd windows)
V_BUS vbus_in 0 PWL(0 0 3.9m 0 4.0m 5.0 7.9m 5.0 8.0m 20.0 11.9m 20.0 12.0m 22.5 15.9m 22.5 16.0m 28.0 19.9m 28.0)
R229 ldo_3v3 sbu1_prot 100k
R231 sbu1_prot 0 1Meg
V_WET_CLK wet_clk 0 PULSE(0 1 2m 20u 20u 2m 4m)
B_WATER sbu1_prot 0 I = (V(wet_clk) < 0.5) ? V(sbu1_prot)/10Meg : V(sbu1_prot)/500
B_WET_INH wet_inhibit_h 0 V = 3.30 * 0.5*(1 - tanh((V(sbu1_prot)-1.5)*15))

* TPS25751S independent dual charge pumps (TI SLVSH93A: Pin 21 GATE_VBUS & Pin 20 GATE_VSYS, 10 uA each)
B_PUMP_VBUS vbus_in gate_vbus_pd I = 10u * 0.5*(1 - tanh((V(gate_vbus_pd) - V(vbus_in) - 10.0)*5))
R_PUMP_LEAK1 gate_vbus_pd vbus_in 100Meg
B_PUMP_VSYS vbus_sw_out gate_vsys_pd I = 10u * 0.5*(1 - tanh((V(gate_vsys_pd) - V(vbus_sw_out) - 10.0)*5))
R_PUMP_LEAK2 gate_vsys_pd vbus_sw_out 100Meg

* Q200 (S=vbus_in, D=vbus_mid) + Q201 (D=vbus_mid, S=vbus_sw_out) back-to-back common-drain SiS412DN
R201 gate_vbus_pd q200_g 2.2
R202 q200_g vbus_in 4.7Meg
C_G q200_g vbus_in 1n
D204 vbus_in q200_g D_Z15
.model D_Z15 D(IS=1e-12 BV=15.0 IBV=5m RS=5)
X_Q200 vbus_mid q200_g vbus_in SIS412DN

* Q201 gate driven from independent Pin 20 GATE_VSYS via R203=2.2R + R204=4.7Meg + D205=15V Zener to vbus_sw_out
R203 gate_vsys_pd q201_g 2.2
R204 q201_g vbus_sw_out 4.7Meg
C_G2 q201_g vbus_sw_out 1n
D205 vbus_sw_out q201_g D_Z15
X_Q201 vbus_mid q201_g vbus_sw_out SIS412DN
C_SW_OUT vbus_sw_out 0 10u IC=0
R_SW_LOAD vbus_sw_out 0 20

* High-side clamps: Q209 BC857B (for Q200) & Q215 BC857B (for Q201), D201/D202 BAT54, R207/R208=4.7M, R205/R206=33k, Q206 2N7002
Q209 vbus_in b1 q200_g PNP_BC857
.model PNP_BC857 PNP(IS=1e-14 BF=250 VAF=60)
D201 vbus_in b1 D_BAT54
.model D_BAT54 D(IS=1e-8 N=1.05 RS=1.5 BV=30)
R207 b1 q200_g 4.7Meg
R205 b1 q206_d 33k

Q215 vbus_sw_out b2 q201_g PNP_BC857
D202 vbus_sw_out b2 D_BAT54
R208 b2 q201_g 4.7Meg
R206 b2 q206_d 33k

M_Q206 q206_d wet_inhibit_h 0 0 N_2N7002
.model N_2N7002 NMOS(VTO=1.8 KP=0.5 RD=1.0 RS=1.0)
B_VGS vgs_q200 0 V = V(q200_g) - V(vbus_in)

* Off-state +3V3_MCU=0V BQ_CHG_CE_N 3-input Schottky wired-OR:
R209 ldo_3v3 q208_g 100k
B_Q207 q208_g 0 I = (V(wet_inhibit_h) > 1.5) ? V(q208_g)/0.5 : 0
B_Q208 ldo_3v3 q208_d I = (V(q208_g) < 1.5) ? (V(ldo_3v3)-V(q208_d))/0.25 : 0
D206 q208_d bq_chg_ce_n D_BAT54
D210 v33_aon bq_chg_ce_n D_BAT54
V_MCU_CE chg_ce_mcu_n 0 0.0
R_MCU_ESD chg_ce_mcu_n chg_ce_node 10
D211 chg_ce_node bq_chg_ce_n D_BAT54
R251 bq_chg_ce_n 0 100k

* USB2513B VBUS_DET clamp + U205 (SN74LVC1G08 Ioff AND gate with +3V3_USB, 5.5V-tolerant input):
* Tests BOTH 4.75V USB 2.0 min VBUS (t=13.5m, +3V3_USB ON) and 20.0V PD max VBUS (t=9.5m OFF, t=19.5m ON)
* with a realistic soft-knee MM3Z5V1T1G Zener model (pre-breakdown knee leakage + 5.1V clamp) and
* SN74LVC1G08 worst-case V_IH(min) = 0.7 * VCC (~2.374V at 3.392V).
.subckt Z_MM3Z5V1 a k
D_FWD a k D_MM3Z_F
D_BRK k brk_m D_MM3Z_Z
R_Z   brk_m a 45
B_KNEE k a I = (V(k,a) > 0) ? (1.0e-7 * (exp(min(V(k,a), 5.5) / 0.60) - 1.0)) : 0
.model D_MM3Z_F D(IS=1e-12 N=1.05 RS=1.0)
.model D_MM3Z_Z D(IS=1e-12 BV=4.88 IBV=5m N=1.0 RS=1.0)
.ends
V_USB33 v33_usb 0 PWL(0 0 10.0m 0 10.05m 3.392 20m 3.392)
V_VBUSP vbus_prot 0 PWL(0 4.75 7.0m 4.75 7.5m 20.0 11.0m 20.0 11.5m 4.75 15.0m 4.75 15.5m 20.0 20.0m 20.0)
R219 vbus_prot vbus_det_clamp 33k
R220 vbus_det_clamp 0 100k
X_D203 0 vbus_det_clamp Z_MM3Z5V1
B_U205_AND vbus_det_drv 0 V = (V(v33_usb) > 1.65 && V(vbus_det_clamp) > 0.7 * V(v33_usb)) ? V(v33_usb) : 0.0
R_U205_OUT vbus_det_drv vbus_det 50
R234 vbus_det 0 100k

.control
tran 20u 20m 0 20u uic
meas tran v_sbu_dry FIND V(sbu1_prot) AT=1.5m
meas tran v_sbu_wet FIND V(sbu1_prot) AT=3.5m
meas tran vgs_dry_5v  FIND V(vgs_q200) AT=5.5m
meas tran vgs_wet_5v  FIND V(vgs_q200) AT=7.5m
meas tran vgs_dry_20v FIND V(vgs_q200) AT=9.5m
meas tran vgs_wet_20v FIND V(vgs_q200) AT=11.5m
meas tran vgs_wet_22v5 FIND V(vgs_q200) AT=15.5m
meas tran vgs_wet_28v FIND V(vgs_q200) AT=19.5m
meas tran vbus_sw_dry_20v FIND V(vbus_sw_out) AT=9.5m
meas tran vbus_sw_wet_20v FIND V(vbus_sw_out) AT=11.5m
meas tran vgs_min_all MIN  V(vgs_q200) FROM=0 TO=20m
meas tran vgs_max_all MAX  V(vgs_q200) FROM=0 TO=20m
meas tran v_ce_dry FIND V(bq_chg_ce_n) AT=5.5m
meas tran v_ce_wet FIND V(bq_chg_ce_n) AT=7.5m
meas tran i_backfeed_mcu FIND I(V_MCU_CE) AT=7.5m
meas tran v_vbus_det_usb_off   FIND V(vbus_det)       AT=9.5m
meas tran v_vbus_clamp_4v75    FIND V(vbus_det_clamp) AT=13.5m
meas tran v_vbus_det_4v75      FIND V(vbus_det)       AT=13.5m
meas tran v_vbus_clamp_20v     FIND V(vbus_det_clamp) AT=19.5m
meas tran v_vbus_det_usb_on    FIND V(vbus_det)       AT=19.5m
set wr_singlescale
set wr_vecnames
wrdata out/bench_p2_wetport.dat v(vbus_in) v(vbus_sw_out) v(vgs_q200) v(sbu1_prot) v(bq_chg_ce_n)
quit
.endc
.end
"""

    m_wet = _run_ngspice(ngspice_bin, "bench_p2_wetport.cir", wet_cir)

    # --- Simulation 3: Safety #3 Reverse-Polarity Crowbar D215 (PMEG4050EP) + F200 (5A 32V) on J201 ---
    rev_cir = """* Safety #3: J201 2S LiPo Reverse Polarity (-8.4V) -> D215 PMEG4050EP Crowbar & F200 5A Blow Current
.model D_PMEG4050 D(IS=4.5e-6 RS=0.015 N=1.18 BV=40 IBV=1e-3)
V_BAT_REV batt_p_node 0 PWL(0 0 100u -8.4 2m -8.4)
R_HARN batt_p_node b_plus 0.14
R_F200 b_plus f_mid 0.028
V_FUSE_SENS pack_plus f_mid DC 0
D215 0 pack_plus D_PMEG4050
R_LOAD pack_plus 0 1k
.control
tran 10u 2m 0 10u
meas tran v_pack_rev_min MIN V(pack_plus) FROM=200u TO=2m
meas tran i_fuse_rev_max MAX I(V_FUSE_SENS) FROM=200u TO=2m
quit
.endc
.end
"""
    m_rev = _run_ngspice(ngspice_bin, "bench_p2_revpol.cir", rev_cir)

    checks = [
        ("v_aon_nom_3v3", 3.20 <= m_seq.get("v_aon_nom", -1) <= 3.40),
        ("v_hold_nom_3v3_c281_100u", 3.20 <= m_seq.get("v_hold_nom", -1) <= 3.40),
        ("v_en_pre_pb_off", m_seq.get("v_en_pre_pb", 99) < 0.1),
        ("v_en_on_above_3v", m_seq.get("v_en_on", -1) >= 3.00),
        ("v_mcu_on_3v3", 3.20 <= m_seq.get("v_mcu_on", -1) <= 3.42),
        ("tps3700_uvlo_rise_6p56v", 6.50 <= m_seq.get("v_vsys_uvlo_rise", -1) <= 6.65),
        ("tps3700_uvlo_fall_above_6v", 6.35 <= m_seq.get("v_vsys_at_trip", -1) <= 6.55),
        ("tps3700_uvlo_hyst_50mv_to_140mv", 0.05 <= uvlo_hyst_v <= 0.14),
        ("v_mcu_after_uvlo_off", m_seq.get("v_mcu_after_uvlo", 99) < 0.1),
        ("lm66100_c281_100u_rcb_holdup", m_seq.get("v_aon_after_collapse", 99) < 0.2 and m_seq.get("v_hold_rcb_holdup", -1) > 2.8),
        ("sbu_dry_high", m_wet.get("v_sbu_dry", -1) > 2.8),
        ("sbu_wet_low", m_wet.get("v_sbu_wet", 99) < 0.2),
        ("vgs_dry_20v_on", 9.0 <= m_wet.get("vgs_dry_20v", -1) <= 12.0),
        ("vgs_wet_20v_off", 0.0 <= m_wet.get("vgs_wet_20v", 99) <= 0.8),
        ("vgs_wet_28v_off", 0.0 <= m_wet.get("vgs_wet_28v", 99) <= 0.8),
        ("vbus_q200_q201_dry_pass_20v", m_wet.get("vbus_sw_dry_20v", -1) >= 19.5),
        ("vbus_q200_q201_wet_blocked", m_wet.get("vbus_sw_wet_20v", 99) <= 0.2),
        ("vgs_strictly_within_absmax", m_wet.get("vgs_min_all", -99) > -2.0 and m_wet.get("vgs_max_all", 99) <= 15.0),
        ("chg_ce_dry_enabled", m_wet.get("v_ce_dry", 99) < 0.2),
        ("chg_ce_wet_inhibited", m_wet.get("v_ce_wet", -1) > 2.9),
        ("zero_mcu_backfeed", abs(m_wet.get("i_backfeed_mcu", 99)) < 1e-6),
        ("vbus_det_usb_off_0v", m_wet.get("v_vbus_det_usb_off", 99) < 0.05),
        ("vbus_det_clamp_4v75_above_vih", m_wet.get("v_vbus_clamp_4v75", -1) >= 2.60),
        ("vbus_det_4v75_high", m_wet.get("v_vbus_det_4v75", -1) > 3.1),
        ("vbus_det_clamp_20v_below_5v5", 2.60 <= m_wet.get("v_vbus_clamp_20v", -1) <= 5.40),
        ("vbus_det_usb_on_3v3", m_wet.get("v_vbus_det_usb_on", -1) > 3.1),
        ("revpol_d215_clamp_above_minus_1p4v", m_rev.get("v_pack_rev_min", -99) > -1.4),
        ("revpol_f200_blow_current_gt_25a", m_rev.get("i_fuse_rev_max", 0) > 25.0),
    ]
    failed = [name for name, ok in checks if not ok]
    return {
        "pass": len(failed) == 0,
        "failed_checks": failed,
        "sequencing": m_seq,
        "wetport_and_clamp": m_wet,
        "reverse_polarity_crowbar": m_rev,
    }


def test_bq25798_and_s8252_2s_protection(ngspice_bin: str = NGSPICE_DEFAULT) -> dict:
    """Verify U210 S-8252AAG + back-to-back Q210/Q211 (SiS406DN with explicit body diodes)
    2S LiPo discharge OCD & single-cell OV cutoffs, plus U213 BQ25798 2S NVDC buck-boost
    regulation (20V -> 8.4V) and TS JEITA 0..45 C window (R253=68.1k, R254=374k, 104JT NTC).
    """
    s8252_cir = """* P10: U210 S-8252AAG-M6T1U + Q210/Q211 SiS406DN Back-to-Back MOSFETs (with Body Diodes) + R261=10mR
.option reltol=1e-3 abstol=1e-9 vntol=1e-5 itl4=100

* Realistic SiS406DN-T1-GE3 N-MOSFET (30V, Rds(on) ~ 11 mOhm @ Vgs=7.4V) with explicit anti-parallel body diode
.subckt SIS406DN d g s
M1 d_int g s s N_SIS406
R_D d d_int 5m
D_BD s d D_BODY_406
.model N_SIS406 NMOS(VTO=1.8 KP=30.0 RD=3m RS=3m CBD=300p CBS=300p)
.model D_BODY_406 D(IS=2e-9 N=1.08 RS=0.04 BV=30 IBV=1m CJO=350p)
.ends

* 2S LiPo cells referenced to BATT_MINUS (batt_m)
* Cell 1 stays 3.70V during 0..20ms, then rises to 4.36V during 20..30ms (triggers S-8252AAG V_CU = 4.30V OV!)
* Cell 2 stays 3.70V throughout
V_CELL1 batt_mid batt_m PWL(0 3.70 20m 3.70 22m 4.36 30m 4.36)
V_CELL2 pack_plus batt_mid DC 3.70
R_CELL_INT pack_plus pack_p_int 0.04

* Back-to-back low-side protection MOSFETs:
*   Q210 (Discharge FET): S=batt_m, D=fet_mid, G=do_g (body diode A=batt_m -> K=fet_mid: blocks discharge when OFF!)
*   Q211 (Charge FET):    S=pack_m, D=fet_mid, G=co_g (body diode A=pack_m -> K=fet_mid: blocks charge when OFF!)
X_Q210 fet_mid do_g batt_m SIS406DN
X_Q211 fet_mid co_g pack_m SIS406DN

* R261 = 10 mOhm MAX17261 fuel-gauge Kelvin sense shunt between PACK_MINUS and system GND
R261 pack_m 0 10m
V_IPACK_SENS pack_p_int sys_bat_p DC 0

* U210 S-8252AAG behavioral protection controller (referenced to batt_m = VSS):
*   V_VM = V(pack_m) - V(batt_m) across Q210+Q211 (~22 mOhm -> 150 mV @ 6.8 A I_OCD)
*   V_CU = 4.30 V per-cell OV (CO -> batt_m); V_DL = 2.80 V per-cell UV (DO -> batt_m)
B_VM_RAW vm_sense 0 V = V(pack_m) - V(batt_m)
B_OCD_TRIG ocd_raw 0 V = (V(vm_sense) > 0.150) ? 1.0 : 0.0
R_OCD_FLT ocd_raw ocd_filt 1k
C_OCD_FLT ocd_filt 0 500n IC=0
C_OCD_LAT ocd_lat 0 100p IC=0
* Latch OCD until load removed (t >= 16ms recovery test pulse)
V_REC_CLK rec_clk 0 PWL(0 0 15.9m 0 16.0m 1 17.5m 1 17.6m 0 30m 0)
B_OCD_NXT ocd_nxt 0 V = (V(rec_clk) > 0.5) ? 0.0 : ((V(ocd_filt) > 0.5) ? 1.0 : V(ocd_lat))
R_OCD_TAU ocd_nxt ocd_lat 500

B_OV_TRIG ov_raw 0 V = ((V(batt_mid) - V(batt_m)) > 4.30 || (V(pack_plus) - V(batt_mid)) > 4.30) ? 1.0 : 0.0
R_OV_FLT ov_raw ov_filt 1k
C_OV_FLT ov_filt 0 300n IC=0

* DO and CO gate drives (referenced to batt_m: VDD when enabled, batt_m when tripped)
B_DO_DRV do_drv 0 V = (V(ocd_lat) < 0.5) ? V(pack_plus) : V(batt_m)
R_DO do_drv do_g 100
B_CO_DRV co_drv 0 V = (V(ov_filt) < 0.5) ? V(pack_plus) : V(batt_m)
R_CO co_drv co_g 100

* Stimulus phases on sys_bat_p to GND:
*   0..8 ms:   Normal 2.0A discharge (Rload = 3.7 Ohm)
*   8..16 ms:  8.0A discharge short/OCD fault (Rload = 0.90 Ohm -> V_VM > 150mV -> DO trips OFF!)
*   16..20 ms: Light load recovery (100k)
*   20..30 ms: External 8.40V charger forcing charge current into pack (Cell 1 hits 4.36V -> CO trips OFF!)
V_TCLK tclk 0 PWL(0 0 30m 30m)
B_DIS_LOAD sys_bat_p 0 I = (V(tclk) < 8m) ? V(sys_bat_p)/3.7 : ((V(tclk) < 16m) ? V(sys_bat_p)/0.90 : V(sys_bat_p)/100k)
V_CHG_SRC chg_src 0 DC 8.45
B_CHG_IN chg_src sys_bat_p I = (V(tclk) >= 20m) ? (V(chg_src) - V(sys_bat_p))/0.25 : 0

.control
tran 20u 30m 0 20u uic
let i_pack = i(V_IPACK_SENS)
let v_do_gs = v(do_g) - v(batt_m)
let v_co_gs = v(co_g) - v(pack_m)
let v_co_vss = v(co_g) - v(batt_m)
let v_fet_drop = v(pack_m) - v(batt_m)
meas tran i_dis_nom FIND i_pack AT=5m
meas tran v_drop_nom FIND v_fet_drop AT=5m
meas tran i_dis_ocd_blocked FIND i_pack AT=14m
meas tran v_do_ocd FIND v_do_gs AT=14m
meas tran i_chg_pre_ov FIND i_pack AT=20.5m
meas tran i_chg_ov_blocked FIND i_pack AT=28m
meas tran v_co_ov FIND v_co_vss AT=28m
meas tran v_co_gs_ov FIND v_co_gs AT=28m
set wr_singlescale
set wr_vecnames
wrdata out/bench_s8252_2s_prot.dat i_pack v_do_gs v_co_gs v(batt_mid) v(batt_m) v_fet_drop
quit
.endc
.end
"""
    m_s8252 = _run_ngspice(ngspice_bin, "bench_s8252_2s_prot.cir", s8252_cir)

    bq_cir = """* P10: U213 BQ25798RQMR 2S NVDC Buck-Boost (20V -> 8.4V, L200=1.0uH) & TS JEITA Window (R253=68.1k, R254=374k, 104JT)
.option reltol=1e-3 abstol=1e-9 itl4=100

* --- Part 1: TS JEITA NTC Network (104JT-025 100k @ 25C, B=4390K) across -5 C to +55 C ---
* Sweeps temperature via voltage V(temp_c) from -5 to +55 over 0..12ms (5 C/ms)
* BQ_REGN = 5.00V, R253 = 68.1k (PU to REGN), R254 = 374k (PD to GND || NTC)
V_REGN bq_regn 0 DC 5.00
V_TEMP temp_c 0 PWL(0 -5.0 12m 55.0)
R253 bq_regn ts_node 68.1k
R254 ts_node 0 374k
* 104JT NTC resistance R(T) = 100k * exp(4390 * (1/(T+273.15) - 1/298.15))
B_NTC ts_node 0 I = V(ts_node) / (100k * exp(4390 * (1/(V(temp_c)+273.15) - 1/298.15)))
B_TS_PCT ts_pct 0 V = 100.0 * V(ts_node) / V(bq_regn)

* BQ25798 JEITA charge-allow window: VT1 = 73.3% (0C) >= TS_PCT >= VT5 = 34.4% (45C)
B_JEITA_OK jeita_ok 0 V = 0.5*(1 + tanh((73.3 - V(ts_pct))/0.2)) * 0.5*(1 + tanh((V(ts_pct) - 34.4)/0.2))

* --- Part 2: Current-Mode 4-Switch Buck-Boost Power Stage (VBUS_PROT=20V -> VSYS_RAW=8.4V, L200=1.0uH, C246..C249=44uF) ---
V_VBUS vbus_prot 0 PWL(0 20.0 12m 20.0)
* Outer voltage loop (BQ25798 VSYSMIN/VREG = 8.40V) -> inner inductor current command (current-mode eliminates LC double pole)
B_VERR 0 vcomp I = 2m * (8.40 - V(vsys_raw))
R_COMP_Z vcomp comp_z 500
C_COMP comp_z 0 470n IC=1.2
R_COMP_CLAMP vcomp 0 1Meg
B_IL_CMD il_cmd 0 V = min(5.0, max(0.0, V(vcomp)))

* Inner average current-mode loop driving L200 (1.0 uH, 25 mOhm DCR) from VBUS_PROT=20V
B_DUTY d_buck 0 V = min(0.92, max(0.02, (V(vsys_raw) + 2.5 * (V(il_cmd) - I(V_IL200))) / max(V(vbus_prot), 5.0)))
B_SW_V sw_l 0 V = V(vbus_prot) * V(d_buck)
R_L200_DCR sw_l sw_avg 25m
L200 sw_avg l_out 1.0u IC=1.2
V_IL200 l_out vsys_raw DC 0
C_VSYS vsys_raw vsys_esr 44u IC=8.4
R_VSYS_ESR vsys_esr 0 10m

* System load on VSYS (1.2A constant) + BATFET charging path (1.5A target, gated by JEITA_OK!)
I_SYS_LOAD vsys_raw 0 DC 1.2
V_PACK_2S pack_2s 0 DC 7.60
R_PACK_ESR pack_2s pack_plus 0.08
B_BATFET vsys_raw pack_plus I = V(jeita_ok) * 1.50 * 0.5*(1 + tanh((V(vsys_raw) - V(pack_plus) - 0.1)/0.05))

.control
tran 20u 12m 0 20u uic
let i_chg = v(jeita_ok) * 1.50 * 0.5*(1 + tanh((v(vsys_raw) - v(pack_plus) - 0.1)/0.05))
meas tran ts_pct_neg5c FIND V(ts_pct) AT=0.05m
meas tran ts_pct_0c    FIND V(ts_pct) AT=1.0m
meas tran ts_pct_25c   FIND V(ts_pct) AT=6.0m
meas tran ts_pct_45c   FIND V(ts_pct) AT=10.0m
meas tran ts_pct_55c   FIND V(ts_pct) AT=11.95m
meas tran i_chg_cold_inhibit FIND i_chg AT=0.2m
meas tran i_chg_25c_active   FIND i_chg AT=6.0m
meas tran i_chg_hot_inhibit  FIND i_chg AT=11.5m
meas tran vsys_at_25c        FIND V(vsys_raw) AT=6.0m
meas tran vsys_at_hot_nvdc   FIND V(vsys_raw) AT=11.5m
set wr_singlescale
set wr_vecnames
wrdata out/bench_bq25798_charger.dat v(temp_c) v(ts_pct) i_chg v(vsys_raw) v(jeita_ok)
quit
.endc
.end
"""
    m_bq = _run_ngspice(ngspice_bin, "bench_bq25798_charger.cir", bq_cir)

    checks = [
        ("s8252_nom_dis_2a", 1.80 <= m_s8252.get("i_dis_nom", -1) <= 2.15),
        ("s8252_nom_fet_drop_lt_70mv", 0.01 <= m_s8252.get("v_drop_nom", 99) <= 0.075),
        ("s8252_ocd_blocked_lt_1ma", abs(m_s8252.get("i_dis_ocd_blocked", 99)) < 1e-3),
        ("s8252_ocd_do_off", m_s8252.get("v_do_ocd", 99) < 0.2),
        ("s8252_ov_charge_blocked_lt_1ma", abs(m_s8252.get("i_chg_ov_blocked", 99)) < 1e-3),
        ("s8252_ov_co_off", m_s8252.get("v_co_ov", 99) < 0.2),
        ("bq25798_ts_0c_near_73p6pct", 72.0 <= m_bq.get("ts_pct_0c", -1) <= 75.5),
        ("bq25798_ts_25c_near_53p7pct", 52.0 <= m_bq.get("ts_pct_25c", -1) <= 55.5),
        ("bq25798_ts_45c_near_34p5pct", 33.0 <= m_bq.get("ts_pct_45c", -1) <= 36.0),
        ("bq25798_cold_inhibit", m_bq.get("i_chg_cold_inhibit", 99) < 0.05),
        ("bq25798_25c_charge_active", 1.35 <= m_bq.get("i_chg_25c_active", -1) <= 1.65),
        ("bq25798_hot_inhibit", m_bq.get("i_chg_hot_inhibit", 99) < 0.05),
        ("bq25798_nvdc_vsys_reg_25c", 8.20 <= m_bq.get("vsys_at_25c", -1) <= 8.60),
        ("bq25798_nvdc_vsys_reg_hot", 8.20 <= m_bq.get("vsys_at_hot_nvdc", -1) <= 8.60),
    ]
    failed = [name for name, ok in checks if not ok]
    return {
        "pass": len(failed) == 0,
        "failed_checks": failed,
        "s8252aag_protection": m_s8252,
        "bq25798_charger_jeita": m_bq,
    }


def test_dual_usbc_bbm_backfeed_reject(ngspice_bin: str = NGSPICE_DEFAULT) -> dict:
    """Verify Q216A/Q216B break-before-make backfeed interlock using REAL back-to-back
    SiS412DN MOSFET pairs (Q200+Q201 for Port A, Q200B+Q201B for Port B) with explicit
    anti-parallel body diodes and real loaded VBUS_PROT node (no ideal VBUS_PROT mock!).
    """
    cir = """* Dual USB-C: Break-Before-Make Backfeed Interlock with REAL Q200+Q201 & Q200B+Q201B Back-to-Back Body Diodes
.option reltol=1e-3 abstol=1e-9 itl4=100
.model D_Z15 D(IS=1e-12 BV=15.0 IBV=5m RS=5)
.model D_BAT54 D(IS=1e-8 N=1.05 RS=1.5 BV=30)
.model PNP_BC857 PNP(IS=1e-14 BF=250 VAF=60)
.model N_2N7002 NMOS(VTO=1.8 KP=0.5 RD=1.0 RS=1.0)

* SiS412DN-T1-GE3 with explicit body diode (A=Source -> K=Drain)
.subckt SIS412DN d g s
M1 d_int g s s N_SIS412
R_D d d_int 6m
D_BD s d D_BODY_SIS
.model N_SIS412 NMOS(VTO=2.0 KP=20.0 RD=4m RS=3.5m CBD=250p CBS=250p)
.model D_BODY_SIS D(IS=2e-9 N=1.08 RS=0.05 BV=30 IBV=1m CJO=300p)
.ends

* Port A: 20V adapter present 0..7.5ms (PD_PWR_GOOD_RAW=3.3V), unplugged 7.8..16ms
* Port B: 5V adapter present 0..7.8ms (inhibited by Q216B), 20V handover 8.5..16ms (PD_B_PWR_GOOD_RAW=3.3V)
V_VA vbus_a_src 0 PWL(0 20.0 7.5m 20.0 7.8m 0.0 16m 0.0)
V_IA vbus_a_src vbus_a DC 0
V_VB vbus_b_src 0 PWL(0 5.0 7.8m 5.0 8.5m 20.0 16m 20.0)
V_IB vbus_b_src vbus_b DC 0
V_PGA pg_a 0 PWL(0 3.3 7.5m 3.3 7.7m 0.0 16m 0.0)
V_PGB pg_b 0 PWL(0 0.0 8.3m 0.0 8.5m 3.3 16m 3.3)

* --- Port A: Independent GATE_VBUS (Pin 21) & GATE_VSYS (Pin 20) + Q200+Q201 SiS412DN + Q209/Q215 + Q216A ---
B_PA_VBUS vbus_a gate_a_vbus I = 10u * 0.5*(1 - tanh((V(gate_a_vbus)-V(vbus_a)-10.0)*5)) * (V(pg_a)/3.3)
R_PA1_LK gate_a_vbus vbus_a 100Meg
B_PA_VSYS vbus_prot gate_a_vsys I = 10u * 0.5*(1 - tanh((V(gate_a_vsys)-V(vbus_prot)-10.0)*5)) * (V(pg_a)/3.3)
R_PA2_LK gate_a_vsys vbus_prot 100Meg

R201 gate_a_vbus q200_g 2.2
R202 q200_g vbus_a 4.7Meg
C_GA q200_g vbus_a 1n
D204 vbus_a q200_g D_Z15
X_Q200 mid_a_s q200_g vbus_a SIS412DN
V_IFET_A mid_a_s mid_a DC 0

R203 gate_a_vsys q201_g 2.2
R204 q201_g vbus_prot 4.7Meg
C_GA2 q201_g vbus_prot 1n
D205 vbus_prot q201_g D_Z15
X_Q201 mid_a q201_g vbus_prot SIS412DN

Q209 vbus_a ba_clamp q200_g PNP_BC857
D201 vbus_a ba_clamp D_BAT54
R207 ba_clamp q200_g 4.7Meg
R205 ba_clamp porta_clamp 33k

Q215 vbus_prot ba2_clamp q201_g PNP_BC857
D202 vbus_prot ba2_clamp D_BAT54
R208 ba2_clamp q201_g 4.7Meg
R206 ba2_clamp porta_clamp 33k

R241A pg_b g_q216a 10k
R242A g_q216a 0 100k
M_Q216A porta_clamp g_q216a 0 0 N_2N7002
B_VGSA vgs_a 0 V = V(q200_g) - V(vbus_a)

* --- Port B: Independent GATE_VBUS (Pin 21) & GATE_VSYS (Pin 20) + Q200B+Q201B SiS412DN + Q209B/Q215B + Q216B ---
B_PB_VBUS vbus_b gate_b_vbus I = 10u * 0.5*(1 - tanh((V(gate_b_vbus)-V(vbus_b)-10.0)*5)) * (V(pg_b)/3.3)
R_PB1_LK gate_b_vbus vbus_b 100Meg
B_PB_VSYS vbus_prot gate_b_vsys I = 10u * 0.5*(1 - tanh((V(gate_b_vsys)-V(vbus_prot)-10.0)*5)) * (V(pg_b)/3.3)
R_PB2_LK gate_b_vsys vbus_prot 100Meg

R201B gate_b_vbus q200b_g 2.2
R202B q200b_g vbus_b 4.7Meg
C_GB q200b_g vbus_b 1n
D204B vbus_b q200b_g D_Z15
X_Q200B mid_b_s q200b_g vbus_b SIS412DN
V_IFET_B mid_b_s mid_b DC 0

R203B gate_b_vsys q201b_g 2.2
R204B q201b_g vbus_prot 4.7Meg
C_GB2 q201b_g vbus_prot 1n
D205B vbus_prot q201b_g D_Z15
X_Q201B mid_b q201b_g vbus_prot SIS412DN

Q209B vbus_b bb_clamp q200b_g PNP_BC857
D201B vbus_b bb_clamp D_BAT54
R207B bb_clamp q200b_g 4.7Meg
R205B bb_clamp portb_clamp 33k

Q215B vbus_prot bb2_clamp q201b_g PNP_BC857
D202B vbus_prot bb2_clamp D_BAT54
R208B bb2_clamp q201b_g 4.7Meg
R206B bb2_clamp portb_clamp 33k

R241B pg_a g_q216b 10k
R242B g_q216b 0 100k
M_Q216B portb_clamp g_q216b 0 0 N_2N7002
B_VGSB vgs_b 0 V = V(q200b_g) - V(vbus_b)

* Real loaded VBUS_PROT bus (C205..C207 + C237..C239 ~ 30uF, 20 Ohm = 1A @ 20V load)
C_VBUS_PROT vbus_prot 0 30u IC=19.9
R_VBUS_LOAD vbus_prot 0 20
B_OVLP overlap 0 V = min(V(vgs_a), V(vgs_b))

.control
tran 20u 16m 0 20u uic
let i_backfeed_b = i(V_IFET_B)
let i_backfeed_a = i(V_IFET_A)
meas tran vgs_a_ph1 FIND V(vgs_a) AT=5m
meas tran vgs_b_ph1 FIND V(vgs_b) AT=5m
meas tran vbus_prot_ph1 FIND V(vbus_prot) AT=5m
meas tran v_mid_b_ph1 FIND V(mid_b) AT=5m
meas tran i_backfeed_b_ph1 FIND i_backfeed_b AT=5m
meas tran vgs_a_ph2 FIND V(vgs_a) AT=13m
meas tran vgs_b_ph2 FIND V(vgs_b) AT=13m
meas tran vbus_prot_ph2 FIND V(vbus_prot) AT=13m
meas tran v_mid_a_ph2 FIND V(mid_a) AT=13m
meas tran i_backfeed_a_ph2 FIND i_backfeed_a AT=13m
meas tran vgs_bbm_overlap MAX V(overlap) FROM=0 TO=16m
set wr_singlescale
set wr_vecnames
wrdata out/bench_dual_usbc_bbm.dat v(vbus_a) v(vbus_b) v(vbus_prot) v(vgs_a) v(vgs_b) i_backfeed_a i_backfeed_b
quit
.endc
.end
"""
    m = _run_ngspice(ngspice_bin, "bench_dual_usbc_bbm.cir", cir)
    ok = (
        9.0 <= m.get("vgs_a_ph1", -1) <= 12.0
        and m.get("vgs_b_ph1", 99) < 0.8
        and m.get("vbus_prot_ph1", -1) >= 19.7
        and abs(m.get("i_backfeed_b_ph1", 99)) < 1e-4
        and m.get("vgs_a_ph2", 99) < 0.8
        and 9.0 <= m.get("vgs_b_ph2", -1) <= 12.0
        and m.get("vbus_prot_ph2", -1) >= 19.7
        and abs(m.get("i_backfeed_a_ph2", 99)) < 1e-4
        and m.get("vgs_bbm_overlap", 99) < 0.8
    )
    return {"pass": ok, **m}


def test_dual_usbc_otg_reverse_block_and_ilim(ngspice_bin: str = NGSPICE_DEFAULT) -> dict:
    """Verify TPS2553DDBVR (20k->1.28A) + PMEG4050EP 20V reverse-blocking keeps OUT < 7V abs max."""
    cir = """* Dual USB-C: TPS2553DDBVR (20k -> 1.28A ILIM) + PMEG4050EP 40V Reverse-Blocking
.option reltol=1e-3 abstol=1e-8 vntol=1e-4 itl4=100
.model D_PMEG4050 D(IS=4.5e-6 RS=0.015 N=1.18 BV=40 IBV=1e-3)

V_5V v5v 0 5.0
* 0..4ms: OTG active normal load (10 Ohm -> ~470mA); 4..8ms: overload fault (0.5 Ohm -> 1.28A clamp);
* 8..14ms: OTG disabled + external 20V USB-PD charger plugged into VBUS_IN!
V_EN en 0 PWL(0 0.0 0.2m 3.3 7.8m 3.3 8.0m 0.0 14m 0.0)
B_TPS v5v otg_out I = (0.5*(1+tanh((V(en)-1.5)*6))) * ((V(v5v) > V(otg_out)) ? 1.28*tanh((V(v5v)-V(otg_out))/(0.085*1.28)) : 0)
C_OUT_TPS otg_out 0 1u IC=0
R_LEAK otg_out 0 1Meg
B_FLT flt_n 0 V = ((V(en) > 1.5) && ((V(v5v)-V(otg_out)) > 0.15)) ? 0.1 : 3.3

D216 otg_out vbus_in D_PMEG4050
C_BUS vbus_in 0 4.7u IC=0
V_T tclk 0 PWL(0 0 14m 14m)
B_LOAD vbus_in 0 I = (V(tclk) < 4m) ? V(vbus_in)/10.0 : ((V(tclk) < 8m) ? V(vbus_in)/0.5 : V(vbus_in)/100k)

* External 20V USB-PD sink charger hits VBUS_IN at 8.5..14ms
V_EXT20 ext20 0 PWL(0 0 8.5m 0 8.8m 20.0 14m 20.0)
B_EXT20 ext20 vbus_in I = (V(tclk) >= 8.5m) ? (V(ext20)-V(vbus_in))/0.2 : 0
B_IOUT i_otg_sense 0 V = I(D216)

.control
tran 20u 14m 0 20u uic
meas tran vbus_otg_nom FIND V(vbus_in) AT=3m
meas tran i_otg_fault FIND V(i_otg_sense) AT=6m
meas tran v_flt_fault FIND V(flt_n) AT=6m
meas tran v_u209_out_max_at_20v MAX V(otg_out) FROM=8.5m TO=14m
meas tran i_rev_at_20v MAX V(i_otg_sense) FROM=8.5m TO=14m
set wr_singlescale
set wr_vecnames
wrdata out/bench_dual_usbc_otg_ilim.dat v(vbus_in) v(otg_out) v(i_otg_sense) v(flt_n) v(en)
quit
.endc
.end
"""
    m = _run_ngspice(ngspice_bin, "bench_dual_usbc_otg_ilim.cir", cir)
    ok = (
        4.55 <= m.get("vbus_otg_nom", -1) <= 4.95
        and 1.17 <= m.get("i_otg_fault", -1) <= 1.42
        and m.get("v_flt_fault", 99) < 0.4
        and m.get("v_u209_out_max_at_20v", 99) < 5.5
    )
    return {"pass": ok, **m}


def test_dual_usbc_simultaneous_20v_sink_5v_otg(ngspice_bin: str = NGSPICE_DEFAULT) -> dict:
    """Verify simultaneous Port A = 20V sink + Port B = 5V OTG (500mA) with Q217/Q218 OTG hardware inhibit."""
    cir = """* Dual USB-C: Simultaneous Port A 20V Sink + Port B 5V OTG (500mA) + Q218A HW OTG Inhibit
.option reltol=1e-3 abstol=1e-8 vntol=1e-4 itl4=100
.model D_PMEG4050 D(IS=4.5e-6 RS=0.015 N=1.18 BV=40 IBV=1e-3)
.model N_2N7002 NMOS(VTO=1.8 KP=0.5 RD=1.0 RS=1.0)

V_5V v5v 0 5.0
V_PGA pg_a 0 3.3
V_PGB pg_b 0 0.0
* Firmware tries to turn ON BOTH OTG_A_EN and OTG_B_EN -> Q218A must hard-inhibit Port A OTG!
V_OTG_A_REQ req_a 0 3.3
V_OTG_B_REQ req_b 0 3.3

R245A req_a en_a 10k
R246A en_a 0 100k
M_Q218A en_a pg_a 0 0 N_2N7002

R245B req_b en_b 10k
R246B en_b 0 100k
M_Q218B en_b pg_b 0 0 N_2N7002

B_TPSA v5v out_a I = (0.5*(1+tanh((V(en_a)-1.5)*6))) * ((V(v5v) > V(out_a)) ? 1.28*tanh((V(v5v)-V(out_a))/(0.085*1.28)) : 0)
C_OUTA out_a 0 1u IC=0
R_LKA out_a 0 1Meg
D216A out_a vbus_a D_PMEG4050
V_20V_A vbus_a 0 20.0

B_TPSB v5v out_b I = (0.5*(1+tanh((V(en_b)-1.5)*6))) * ((V(v5v) > V(out_b)) ? 1.28*tanh((V(v5v)-V(out_b))/(0.085*1.28)) : 0)
C_OUTB out_b 0 1u IC=4.8
D216B out_b vbus_b D_PMEG4050
C_BUSB vbus_b 0 4.7u IC=4.6
R_LOAD_B vbus_b 0 9.4

.control
tran 20u 5m 0 20u uic
meas tran v_en_a_inhibited FIND V(en_a) AT=4m
meas tran v_en_b_enabled   FIND V(en_b) AT=4m
meas tran v_out_a_safe     FIND V(out_a) AT=4m
meas tran v_vbus_b_500ma   FIND V(vbus_b) AT=4m
quit
.endc
.end
"""
    m = _run_ngspice(ngspice_bin, "bench_dual_usbc_sim_20v_5v.cir", cir)
    ok = (
        m.get("v_en_a_inhibited", 99) < 0.2
        and m.get("v_en_b_enabled", -1) > 2.8
        and m.get("v_out_a_safe", 99) < 5.5
        and 4.55 <= m.get("v_vbus_b_500ma", -1) <= 4.95
    )
    return {"pass": ok, **m}


if __name__ == "__main__":
    ngspice = sys.argv[1] if len(sys.argv) > 1 else NGSPICE_DEFAULT
    all_ok = True
    for fn in (
        test_power_button_and_2s_sequencing,
        test_bq25798_and_s8252_2s_protection,
        test_dual_usbc_bbm_backfeed_reject,
        test_dual_usbc_otg_reverse_block_and_ilim,
        test_dual_usbc_simultaneous_20v_sink_5v_otg,
    ):
        res = fn(ngspice)
        print(f"{fn.__name__}: pass={res['pass']} -> {json.dumps(res)}")
        if not res["pass"]:
            all_ok = False
    if not all_ok:
        sys.exit(1)
    print("BENCH_POWER PASSED ALL CHECKS")
    sys.exit(0)
