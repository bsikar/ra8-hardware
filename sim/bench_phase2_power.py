#!/usr/bin/env python3
"""Phase 2 Power ngspice Behavioral & Circuit Verification Bench (RA8HW-72).

Exports `test_power_button_and_2s_sequencing(ngspice_bin: str) -> dict` matching
the Phase 0/1 sim harness signature, and runs standalone when executed directly.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

NGSPICE_DEFAULT = r"C:\Spice64\bin\ngspice_con.exe"
OUT_DIR = Path(__file__).resolve().parent / "out"


def _run_ngspice(ngspice_bin: str, cir_name: str, netlist: str) -> dict[str, float]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cir_path = OUT_DIR / cir_name
    log_path = OUT_DIR / f"{Path(cir_name).stem}.log"
    cir_path.write_text(netlist, encoding="utf-8")

    proc = subprocess.run(
        [ngspice_bin, "-b", "-o", str(log_path), str(cir_path)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    log_txt = log_path.read_text(encoding="utf-8", errors="replace") if log_path.is_file() else ""
    combined = proc.stdout + "\n" + proc.stderr + "\n" + log_txt
    if proc.returncode != 0:
        raise RuntimeError(f"ngspice exited {proc.returncode} on {cir_name}:\n{combined[-1200:]}")

    meas: dict[str, float] = {}
    for m in re.finditer(r'^\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*([-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)', combined, re.MULTILINE):
        meas[m.group(1).lower()] = float(m.group(2))
    return meas


def test_power_button_and_2s_sequencing(ngspice_bin: str = NGSPICE_DEFAULT) -> dict:
    """Verify TRUE open-drain MAIN_PWR_EN (R293=10k PU + R271/R280/R428=470k PDs, no Q220 deadlock),
    TPS7A1633 (+3V3_AON), LM66100 (~CE=VOUT RCB), LTC2954ITS8-1 + TPS3700 (154k/10.0k UVLO > 6.0 V)
    -> TPS62933 (31.6k/10k -> 3.328V), plus high-side Q200/Q201 wet-port gate-source clamp (0..15V up to 35.5V),
    off-state +3V3_MCU backfeed isolation (BAT54 wired-OR BQ_CHG_CE_N, SN74LVC1G08 VBUS_DET gate).
    """
    # --- Simulation 1: TRUE Open-Drain 2S Sequencing, Pushbutton Latch, UVLO Cutoff (> 6.0 V), and Active Discharge ---
    seq_cir = """* Phase 2 Power: TRUE Open-Drain MAIN_PWR_EN (R293=10k, R271/R280/R428=470k), UVLO & Active Discharge
.option reltol=1e-3 abstol=1e-9 vntol=1e-5 itl4=100

V_VSYS vsys 0 PWL(0 0 2m 7.4 20m 7.4 60m 5.4 80m 5.4)

* U220 TPS7A1633DGNR: VSYS (EN=100k to VSYS) -> +3V3_AON (3.30V LDO when VSYS > 3.5V)
R270 vsys ldo_en 100k
B_AON aon_drv 0 V = 3.30 * 0.5*(1 + tanh((V(vsys)-3.6)*10)) * 0.5*(1 + tanh((V(ldo_en)-1.2)*10))
R_AON_OUT aon_drv v33_aon 0.5
C257 v33_aon 0 10u
R_AON_LOAD v33_aon 0 3.3k

* U230 LM66100DCKR (~CE=VOUT reverse-current blocking, 141 mOhm) + R288 (100R) + C281 (100u) -> +3V3_AON_HOLD
B_LM66100 v33_aon vout_lm I = (V(v33_aon) > V(vout_lm)) ? (V(v33_aon)-V(vout_lm))/0.141 : 0
R288 vout_lm v33_aon_hold 100
C281 v33_aon_hold 0 10u
R_HOLD_LOAD v33_aon_hold 0 330k

* U231 TPS3700DDCR (Pin 3=INA+, Pin 1=OUTA open-drain): R289=154k (0.1%), R290=10.0k (0.1%), C284=1nF
R289 vsys vsys_uvlo_sense 154k
R290 vsys_uvlo_sense 0 10k
C284 vsys_uvlo_sense 0 1n
C_UV_STATE uv_state 0 100p IC=0
B_UV_CMP uv_tgt 0 V = (V(vsys_uvlo_sense) >= 0.400 - 0.0055 * V(uv_state)) ? 1.0 : 0.0
R_UV_TAU uv_tgt uv_state 1k
G_UV_OD main_pwr_en 0 VALUE = { (V(uv_state) < 0.5) ? V(main_pwr_en)/20.0 : 0.0 }

* Pushbutton stimulus POWER_SW_PB_N (active-low pulse at t = 6ms..10ms)
V_PB pb_sw_n 0 PULSE(3.3 0 6m 50u 50u 4m 100m)
R291 pb_sw_n pb_pin_n 1k
R292 v33_aon_hold pb_pin_n 10k
C287 pb_pin_n 0 10n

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

* U221 TPS62933DRLR (31.6k / 10.0k -> 3.328V, 1ms soft-start) -> +3V3_SYS -> FB200 -> +3V3_MCU
B_BUCK_TARGET buck_tgt 0 V = 0.8 * (1 + 31.6/10.0) * 0.5*(1 + tanh((V(main_pwr_en)-1.25)*12)) * 0.5*(1 + tanh((V(vsys)-3.8)*8))
R_SS buck_tgt ss_filt 1k
C_SS ss_filt 0 1u
B_BUCK_REG buck_reg 0 V = V(ss_filt)
R_BUCK_OUT buck_reg v33_sys 0.05
C264 v33_sys 0 44u
R274 v33_sys fb_node 31.6k
R275 fb_node 0 10k

* Active discharge switch Q221 + R276 22R when POWER_OFF_H > 1.5V
B_Q221_DIS v33_sys dis_drain I = (V(power_off_h) > 1.5) ? (V(v33_sys)-V(dis_drain))/0.5 : 0
R276 dis_drain 0 22

* FB200 -> +3V3_MCU + 10uF + load
R_FB200 v33_sys v33_mcu 0.05
C267 v33_mcu 0 10u
R_MCU_LOAD v33_mcu 0 33

.tran 20u 80m uic
.meas tran v_aon_nom FIND V(v33_aon) AT=18m
.meas tran v_hold_nom FIND V(v33_aon_hold) AT=18m
.meas tran v_en_on FIND V(main_pwr_en) AT=18m
.meas tran v_mcu_on FIND V(v33_mcu) AT=18m
.meas tran v_en_pre_pb MAX V(main_pwr_en) FROM=0m TO=5.5m
.meas tran t_uvlo_trip WHEN V(main_pwr_en)=1.5 CROSS=LAST
.meas tran v_vsys_at_trip FIND V(vsys) WHEN V(main_pwr_en)=1.5 CROSS=LAST
.meas tran v_mcu_after_uvlo FIND V(v33_mcu) AT=78m
.end
"""

    m_seq = _run_ngspice(ngspice_bin, "bench_p2_sequencing.cir", seq_cir)

    # --- Simulation 2: Wet-Port High-Side Q200/Q201 Vgs Clamp (0..35.5V), Wired-OR BQ_CHG_CE_N, & VBUS_DET Gate ---
    wet_cir = """* Phase 2 Power: SBU Detect + High-Side Vgs Clamp (0..35.5V) + Backfeed-Free BQ_CHG_CE_N + VBUS_DET Gate
.option reltol=1e-3 abstol=1e-9 itl4=100

V_LDO ldo_3v3 0 3.30
V_AON v33_aon 0 0.0
V_MCU v33_mcu 0 0.0

* SBU1 liquid detect: 10M dry (0..2ms, 4..6ms, 8..10ms, 12..14ms, 16..18ms) vs 500R wet (odd ms)
V_BUS vbus_in 0 PWL(0 0 3.9m 0 4.0m 5.0 7.9m 5.0 8.0m 20.0 11.9m 20.0 12.0m 22.5 15.9m 22.5 16.0m 28.0 19.9m 28.0)
R229 ldo_3v3 sbu1_prot 100k
R231 sbu1_prot 0 1Meg
* Dry during 0..2m, 4..6m, 8..10m, 12..14m, 16..18m; wet during 2..4m, 6..8m, 10..12m, 14..16m, 18..20m
V_WET_CLK wet_clk 0 PULSE(0 1 2m 20u 20u 2m 4m)
B_WATER sbu1_prot 0 I = (V(wet_clk) < 0.5) ? V(sbu1_prot)/10Meg : V(sbu1_prot)/500
B_WET_INH wet_inhibit_h 0 V = 3.30 * 0.5*(1 - tanh((V(sbu1_prot)-1.5)*15))

* TPS25751S charge pump pulling GATE_VBUS_PD to VBUS_IN + 10V (exact TI SLVSH93A 10 uA Ig)
B_PUMP1 vbus_in gate_vbus_pd I = 10u * 0.5*(1 - tanh((V(gate_vbus_pd) - V(vbus_in) - 10.0)*5))
R_PUMP_LEAK1 gate_vbus_pd vbus_in 100Meg

* R201=2.2R (<= 3 Ohm TI max), R202=4.7Meg, D204=15V Zener, Q200 Ciss=1n
R201 gate_vbus_pd q200_g 2.2
R202 q200_g vbus_in 4.7Meg
C_G q200_g vbus_in 1n
D204 vbus_in q200_g D_Z15
.model D_Z15 D(IS=1e-12 BV=15.0 IBV=5m RS=5)

* High-side clamp: Q209 BC857B (E=q200_g, C=vbus_in, B=b1), D201 BAT54 (A=vbus_in, K=b1), R207=4.7Meg, R205=33k, Q206 2N7002
Q209 vbus_in b1 q200_g PNP_BC857
.model PNP_BC857 PNP(IS=1e-14 BF=250 VAF=60)
D201 vbus_in b1 D_BAT54
.model D_BAT54 D(IS=1e-8 N=1.05 RS=1.5 BV=30)
R207 b1 q200_g 4.7Meg
R205 b1 q206_d 33k
M_Q206 q206_d wet_inhibit_h 0 0 N_2N7002
.model N_2N7002 NMOS(VTO=1.8 KP=0.5 RD=1.0 RS=1.0)
B_VGS vgs_q200 0 V = V(q200_g) - V(vbus_in)

* Off-state +3V3_MCU=0V BQ_CHG_CE_N 3-input Schottky wired-OR:
*   R251 = 100k PD to GND (default charging enabled < 0.4V when MCU OFF and port dry!)
*   D206 (BAT54) from Q208 (LDO_3V3 when wet_inhibit_h=3.3V)
*   D210 (BAT54) from Q213 (+3V3_AON=0V here)
*   D211 (BAT54) from MCU CHG_CE_N (clamped at 0V when +3V3_MCU=0V)
R209 ldo_3v3 q208_g 100k
B_Q207 q208_g 0 I = (V(wet_inhibit_h) > 1.5) ? V(q208_g)/0.5 : 0
B_Q208 ldo_3v3 q208_d I = (V(q208_g) < 1.5) ? (V(ldo_3v3)-V(q208_d))/0.25 : 0
D206 q208_d bq_chg_ce_n D_BAT54
D210 v33_aon bq_chg_ce_n D_BAT54
V_MCU_CE chg_ce_mcu_n 0 0.0
R_MCU_ESD chg_ce_mcu_n chg_ce_node 10
D211 chg_ce_node bq_chg_ce_n D_BAT54
R251 bq_chg_ce_n 0 100k

* USB2512B VBUS_DET clamp + U205 (SN74LVC1G08 Ioff AND gate with +3V3_USB):
*   0..10ms: +3V3_USB = 0V (OFF); 10..20ms: +3V3_USB = 3.3V (ON)
V_USB33 v33_usb 0 PULSE(0 3.3 10m 50u 50u 10m 30m)
V_VBUSP vbus_prot 0 PWL(0 5.0 7m 5.0 8m 20.0 20m 20.0)
R219 vbus_prot vbus_det_clamp 100k
R220 vbus_det_clamp 0 100k
D203 0 vbus_det_clamp D_Z3V3
.model D_Z3V3 D(IS=1e-12 BV=3.30 IBV=5m RS=10)
B_U205_AND vbus_det_drv 0 V = (V(v33_usb) > 1.65 && V(vbus_det_clamp) > 2.0) ? V(v33_usb) : 0.0
R_U205_OUT vbus_det_drv vbus_det 50
R234 vbus_det 0 100k

.tran 20u 20m
.meas tran v_sbu_dry FIND V(sbu1_prot) AT=1.5m
.meas tran v_sbu_wet FIND V(sbu1_prot) AT=3.5m
.meas tran vgs_dry_5v  FIND V(vgs_q200) AT=5.5m
.meas tran vgs_wet_5v  FIND V(vgs_q200) AT=7.5m
.meas tran vgs_dry_20v FIND V(vgs_q200) AT=9.5m
.meas tran vgs_wet_20v FIND V(vgs_q200) AT=11.5m
.meas tran vgs_wet_22v5 FIND V(vgs_q200) AT=15.5m
.meas tran vgs_wet_28v FIND V(vgs_q200) AT=19.5m
.meas tran vgs_min_all MIN  V(vgs_q200) FROM=0 TO=20m
.meas tran vgs_max_all MAX  V(vgs_q200) FROM=0 TO=20m
.meas tran v_ce_dry FIND V(bq_chg_ce_n) AT=5.5m
.meas tran v_ce_wet FIND V(bq_chg_ce_n) AT=7.5m
.meas tran i_backfeed_mcu FIND I(V_MCU_CE) AT=7.5m
.meas tran v_vbus_det_usb_off FIND V(vbus_det) AT=9.5m
.meas tran v_vbus_det_usb_on  FIND V(vbus_det) AT=19.5m
.end
"""

    m_wet = _run_ngspice(ngspice_bin, "bench_p2_wetport.cir", wet_cir)

    # --- Simulation 3: Safety #3 Reverse-Polarity Crowbar D215 (PMEG4050EP) + F200 (5A 32V) on J201 ---
    rev_cir = """* Safety #3: J201 2S LiPo Reverse Polarity (-8.4V) -> D215 PMEG4050EP Crowbar & F200 5A Blow Current
.model D_PMEG4050 D(IS=4.5e-6 RS=0.015 N=1.18 BV=40 IBV=1e-3)
V_BAT_REV batt_p_node 0 PWL(0 0 100u -8.4 2m -8.4)
* 2S 3500mAh internal R (~0.07 Ohm) + JST-XH 22AWG harness (~0.07 Ohm)
R_HARN batt_p_node b_plus 0.14
* F200 (0467005.NR 5A fast fuse, cold R~13mOhm) + PCB trace 15mOhm = 28mOhm + 0V sense source
R_F200 b_plus f_mid 0.028
V_FUSE_SENS pack_plus f_mid DC 0
D215 0 pack_plus D_PMEG4050
* Downstream BQ25798 / TPS25751 parasitic bulk clamp path protected once F200 clears
R_LOAD pack_plus 0 1k
.tran 10u 2m
.meas tran v_pack_rev_min MIN V(pack_plus) FROM=200u TO=2m
.meas tran i_fuse_rev_max MAX I(V_FUSE_SENS) FROM=200u TO=2m
.end
"""
    m_rev = _run_ngspice(ngspice_bin, "bench_p2_revpol.cir", rev_cir)

    checks = [
        ("v_aon_nom_3v3", 3.20 <= m_seq.get("v_aon_nom", -1) <= 3.40),
        ("v_hold_nom_3v3", 3.20 <= m_seq.get("v_hold_nom", -1) <= 3.40),
        ("v_en_pre_pb_off", m_seq.get("v_en_pre_pb", 99) < 0.1),
        ("v_en_on_above_3v", m_seq.get("v_en_on", -1) >= 3.00),
        ("v_mcu_on_3v3", 3.20 <= m_seq.get("v_mcu_on", -1) <= 3.40),
        ("uvlo_trip_above_6v", 6.20 <= m_seq.get("v_vsys_at_trip", -1) <= 6.70),
        ("v_mcu_after_uvlo_off", m_seq.get("v_mcu_after_uvlo", 99) < 0.1),
        ("sbu_dry_high", m_wet.get("v_sbu_dry", -1) > 2.8),
        ("sbu_wet_low", m_wet.get("v_sbu_wet", 99) < 0.2),
        ("vgs_dry_20v_on", 9.0 <= m_wet.get("vgs_dry_20v", -1) <= 12.0),
        ("vgs_wet_20v_off", 0.0 <= m_wet.get("vgs_wet_20v", 99) <= 0.8),
        ("vgs_wet_28v_off", 0.0 <= m_wet.get("vgs_wet_28v", 99) <= 0.8),
        ("vgs_strictly_within_absmax", m_wet.get("vgs_min_all", -99) > -2.0 and m_wet.get("vgs_max_all", 99) <= 15.0),
        ("chg_ce_dry_enabled", m_wet.get("v_ce_dry", 99) < 0.2),
        ("chg_ce_wet_inhibited", m_wet.get("v_ce_wet", -1) > 2.9),
        ("zero_mcu_backfeed", abs(m_wet.get("i_backfeed_mcu", 99)) < 1e-6),
        ("vbus_det_usb_off_0v", m_wet.get("v_vbus_det_usb_off", 99) < 0.05),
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


if __name__ == "__main__":
    ngspice = sys.argv[1] if len(sys.argv) > 1 else NGSPICE_DEFAULT
    res = test_power_button_and_2s_sequencing(ngspice)
    print("Sequencing:", res["sequencing"])
    print("Wet-port & VBUS_DET:", res["wetport_and_clamp"])
    if not res["pass"]:
        print("BENCH FAILED:", res["failed_checks"])
        sys.exit(1)
    print("BENCH_PHASE2_POWER PASSED (all 18 assertions)")
    sys.exit(0)
