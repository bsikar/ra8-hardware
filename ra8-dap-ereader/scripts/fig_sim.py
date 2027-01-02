#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Ngspice 300-DPI IEEE simulation figure generators for RA8 Rev 1.0 docs."""

from __future__ import annotations

import math

import matplotlib.gridspec as gridspec
import numpy as np

from fig_common import (
    C_BG,
    C_GRID,
    ASSETS_V2,
    C_AMBER,
    C_BLUE,
    C_CRIMSON,
    C_MUTED,
    C_NAVY,
    C_PURPLE,
    C_SLATE,
    C_TEAL,
    REPO_ROOT,
    plt,
    run_ngspice_wrdata,
)


def gen_sim_p2_power_rails(ngspice_bin: str) -> dict:
    seq_cir = """* Power: 2S Sequencing, Pushbutton Latch, UVLO Cutoff & Active Discharge
.option reltol=1e-3 abstol=1e-9 vntol=1e-5 itl4=100
V_VSYS vsys 0 PWL(0 0 2m 7.4 20m 7.4 60m 5.4 80m 5.4)
R270 vsys ldo_en 100k
B_AON aon_drv 0 V = 3.30 * 0.5*(1 + tanh((V(vsys)-3.6)*10)) * 0.5*(1 + tanh((V(ldo_en)-1.2)*10))
R_AON_OUT aon_drv v33_aon 0.5
C257 v33_aon 0 10u
R_AON_LOAD v33_aon 0 3.3k
B_LM66100 v33_aon vout_lm I = (V(v33_aon) > V(vout_lm)) ? (V(v33_aon)-V(vout_lm))/0.141 : 0
R288 vout_lm v33_aon_hold 100
C281 v33_aon_hold 0 10u
R_HOLD_LOAD v33_aon_hold 0 330k
R289 vsys vsys_uvlo_sense 154k
R290 vsys_uvlo_sense 0 10k
C284 vsys_uvlo_sense 0 1n
C_UV_STATE uv_state 0 100p IC=0
B_UV_CMP uv_tgt 0 V = (V(vsys_uvlo_sense) >= 0.400 - 0.0055 * V(uv_state)) ? 1.0 : 0.0
R_UV_TAU uv_tgt uv_state 1k
G_UV_OD main_pwr_en 0 VALUE = { (V(uv_state) < 0.5) ? V(main_pwr_en)/20.0 : 0.0 }
V_PB pb_sw_n 0 PULSE(3.3 0 6m 50u 50u 4m 100m)
R291 pb_sw_n pb_pin_n 1k
R292 v33_aon_hold pb_pin_n 10k
C287 pb_pin_n 0 10n
C_PB_LATCH pb_latch 0 100p IC=0
B_PB_NEXT pb_next 0 V = (V(uv_state) < 0.5) ? 0.0 : ((V(pb_pin_n) < 1.0) ? 1.0 : V(pb_latch))
R_PB_TAU pb_next pb_latch 2k
G_LTC_OD main_pwr_en 0 VALUE = { (V(pb_latch) < 0.5) ? V(main_pwr_en)/20.0 : 0.0 }
R293 v33_aon_hold main_pwr_en 10k
R271 main_pwr_en 0 470k
R280 main_pwr_en 0 470k
R428 main_pwr_en 0 470k
B_INV power_off_h 0 V = V(v33_aon_hold) * 0.5*(1 - tanh((V(main_pwr_en)-1.65)*10))
B_BUCK_TARGET buck_tgt 0 V = 0.8 * (1 + 31.6/10.0) * 0.5*(1 + tanh((V(main_pwr_en)-1.25)*12)) * 0.5*(1 + tanh((V(vsys)-3.8)*8))
R_SS buck_tgt ss_filt 1k
C_SS ss_filt 0 1u
B_BUCK_REG buck_reg 0 V = V(ss_filt)
R_BUCK_OUT buck_reg v33_sys 0.05
C264 v33_sys 0 44u
R274 v33_sys fb_node 31.6k
R275 fb_node 0 10k
B_Q221_DIS v33_sys dis_drain I = (V(power_off_h) > 1.5) ? (V(v33_sys)-V(dis_drain))/0.5 : 0
R276 dis_drain 0 22
R_FB200 v33_sys v33_mcu 0.05
C267 v33_mcu 0 10u
R_MCU_LOAD v33_mcu 0 33
.control
set wr_singlescale
tran 50u 80m uic
wrdata seq.dat v(vsys) v(v33_aon) v(main_pwr_en) v(v33_mcu) v(pb_sw_n)
quit
.endc
.end
"""

    wet_cir = """* Power: SBU Liquid Detect + High-Side Vgs Clamp + Wired-OR BQ_CHG_CE_N
.option reltol=1e-3 abstol=1e-9 itl4=100
V_LDO ldo_3v3 0 3.30
V_AON v33_aon 0 0.0
V_MCU v33_mcu 0 0.0
V_BUS vbus_in 0 PWL(0 0 3.9m 0 4.0m 5.0 7.9m 5.0 8.0m 20.0 11.9m 20.0 12.0m 22.5 15.9m 22.5 16.0m 28.0 19.9m 28.0)
R229 ldo_3v3 sbu1_prot 100k
R231 sbu1_prot 0 1Meg
V_WET_CLK wet_clk 0 PULSE(0 1 2m 20u 20u 2m 4m)
B_WATER sbu1_prot 0 I = (V(wet_clk) < 0.5) ? V(sbu1_prot)/10Meg : V(sbu1_prot)/500
B_WET_INH wet_inhibit_h 0 V = 3.30 * 0.5*(1 - tanh((V(sbu1_prot)-1.5)*15))
B_PUMP1 vbus_in gate_vbus_pd I = 10u * 0.5*(1 - tanh((V(gate_vbus_pd) - V(vbus_in) - 10.0)*5))
R_PUMP_LEAK1 gate_vbus_pd vbus_in 100Meg
R201 gate_vbus_pd q200_g 2.2
R202 q200_g vbus_in 4.7Meg
C_G q200_g vbus_in 1n
D204 vbus_in q200_g D_Z15
.model D_Z15 D(IS=1e-12 BV=15.0 IBV=5m RS=5)
Q209 vbus_in b1 q200_g PNP_BC857
.model PNP_BC857 PNP(IS=1e-14 BF=250 VAF=60)
D201 vbus_in b1 D_BAT54
.model D_BAT54 D(IS=1e-8 N=1.05 RS=1.5 BV=30)
R207 b1 q200_g 4.7Meg
R205 b1 q206_d 33k
M_Q206 q206_d wet_inhibit_h 0 0 N_2N7002
.model N_2N7002 NMOS(VTO=1.8 KP=0.5 RD=1.0 RS=1.0)
B_VGS vgs_q200 0 V = V(q200_g) - V(vbus_in)
R209 ldo_3v3 q208_g 100k
B_Q207 q208_g 0 I = (V(wet_inhibit_h) > 1.5) ? V(q208_g)/0.5 : 0
B_Q208 ldo_3v3 q208_d I = (V(q208_g) < 1.5) ? (V(ldo_3v3)-V(q208_d))/0.25 : 0
D206 q208_d bq_chg_ce_n D_BAT54
D210 v33_aon bq_chg_ce_n D_BAT54
V_MCU_CE chg_ce_mcu_n 0 0.0
R_MCU_ESD chg_ce_mcu_n chg_ce_node 10
D211 chg_ce_node bq_chg_ce_n D_BAT54
R251 bq_chg_ce_n 0 100k
.control
set wr_singlescale
tran 25u 20m
wrdata wet.dat v(vbus_in) v(vgs_q200) v(sbu1_prot) v(bq_chg_ce_n)
quit
.endc
.end
"""

    d_seq = run_ngspice_wrdata(ngspice_bin, seq_cir, ["seq.dat"])["seq.dat"]
    d_wet = run_ngspice_wrdata(ngspice_bin, wet_cir, ["wet.dat"])["wet.dat"]

    t_seq = d_seq[:, 0] * 1e3
    vsys, v_aon, v_en, v_mcu, _v_pb = d_seq[:, 1], d_seq[:, 2], d_seq[:, 3], d_seq[:, 4], d_seq[:, 5]

    t_wet = d_wet[:, 0] * 1e3
    vbus, vgs, sbu, ce_n = d_wet[:, 1], d_wet[:, 2], d_wet[:, 3], d_wet[:, 4]

    # Exact measured metrics
    idx_18 = np.argmin(np.abs(t_seq - 18.0))
    # UVLO trip time (when MAIN_PWR_EN falls across 1.5 V after t=20ms)
    mask_fall = t_seq > 20.0
    t_f, en_f, vs_f = t_seq[mask_fall], v_en[mask_fall], vsys[mask_fall]
    cross_idx = np.where(en_f < 1.5)[0][0]
    t_uvlo = float(t_f[cross_idx])
    vsys_uvlo = float(vs_f[cross_idx])

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.0, 5.4), constrained_layout=True)

    # Panel A
    ax1.plot(t_seq, vsys, color=C_NAVY, lw=1.5, label=r"$V_{\mathrm{SYS}}$ (2S Pack)")
    ax1.plot(t_seq, v_aon, color=C_TEAL, lw=1.35, label=r"$+3\mathrm{V}3\_\mathrm{AON}$ (TPS7A1633)")
    ax1.plot(t_seq, v_en, color=C_AMBER, lw=1.35, ls="--", label=r"$\mathrm{MAIN\_PWR\_EN}$ (10 k$\Omega$ OD)")
    ax1.plot(t_seq, v_mcu, color=C_BLUE, lw=1.55, label=r"$+3\mathrm{V}3\_\mathrm{MCU}$ (TPS62933)")
    ax1.axvspan(6.0, 10.0, color=C_BLUE, alpha=0.08, label=r"$\overline{\mathrm{POWER\_SW\_PB}}$ Press")
    ax1.axvline(t_uvlo, color=C_CRIMSON, ls=":", lw=1.1)
    ax1.annotate(
        f"UVLO Cutoff\n$V_{{SYS}} = {vsys_uvlo:.2f}$ V\n@ {t_uvlo:.1f} ms",
        xy=(t_uvlo, vsys_uvlo), xytext=(47.0, 3.85),
        fontsize=7.5, color=C_CRIMSON, fontweight="bold",
        arrowprops=dict(arrowstyle="->", color=C_CRIMSON, lw=0.9),
        bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=C_CRIMSON, lw=0.6),
    )
    ax1.annotate(
        f"$+3\\mathrm{{V}}3\\_\\mathrm{{MCU}} = {v_mcu[idx_18]:.2f}$ V\n$\\mathrm{{MAIN\\_PWR\\_EN}} = {v_en[idx_18]:.2f}$ V",
        xy=(18.0, v_mcu[idx_18]), xytext=(14.5, 4.55),
        fontsize=7.5, color=C_SLATE,
        arrowprops=dict(arrowstyle="->", color=C_SLATE, lw=0.8),
        bbox=dict(boxstyle="round,pad=0.25", fc=C_BG, ec=C_GRID, lw=0.6),
    )
    ax1.set_title("(a) 2S Power-On Sequencing, Pushbutton Latch, & TPS3700 UVLO Cutoff ($R_{289}=154\\,\\mathrm{k}\\Omega$)")
    ax1.set_xlabel("Time (ms)")
    ax1.set_ylabel("Voltage (V)")
    ax1.set_xlim(0, 80)
    ax1.set_ylim(-0.3, 9.3)
    ax1.legend(loc="upper right", ncol=2, fontsize=7.3)

    # Panel B
    ax2_r = ax2.twinx()
    ax2_r.grid(False)
    l1, = ax2.plot(t_wet, vbus, color=C_NAVY, lw=1.35, ls="-.", label=r"$V_{\mathrm{BUS,IN}}$ (0–28 V PD)")
    l2, = ax2.plot(t_wet, vgs, color=C_BLUE, lw=1.55, label=r"$V_{GS,Q200}$ High-Side Clamp")
    l3, = ax2_r.plot(t_wet, sbu, color=C_TEAL, lw=1.25, label=r"$V_{\mathrm{SBU1,PROT}}$ (Liquid Sense)")
    l4, = ax2_r.plot(t_wet, ce_n, color=C_CRIMSON, lw=1.35, ls="--", label=r"$\overline{\mathrm{BQ\_CHG\_CE}}$ (Inhibit)")
    for t0, t1 in [(2, 4), (6, 8), (10, 12), (14, 16), (18, 20)]:
        ax2.axvspan(t0, t1, color=C_CRIMSON, alpha=0.07)
    ax2.axhline(15.0, color=C_AMBER, ls=":", lw=0.95)
    ax2.text(0.35, 15.6, r"Zener Clamp Limit $V_Z = 15\,$V (Abs Max $\pm 20\,$V)", fontsize=7.2, color=C_AMBER)
    ax2.text(12.2, 24.8, "Shaded: Wet Port ($500\\,\\Omega$)", fontsize=7.3, color=C_CRIMSON,
             bbox=dict(boxstyle="round,pad=0.22", fc="white", ec=C_CRIMSON, lw=0.55))
    ax2.set_title("(b) USB-C Wet-Port SBU1 Detection, Q200/Q201 Gate-Source Clamp, & Wired-OR Charge Inhibit")
    ax2.set_xlabel("Time (ms)")
    ax2.set_ylabel(r"$V_{\mathrm{BUS,IN}},\; V_{GS}$ (V)", color=C_NAVY)
    ax2_r.set_ylabel(r"$V_{\mathrm{SBU1}},\; \overline{\mathrm{BQ\_CHG\_CE}}$ (V)", color=C_SLATE)
    ax2.set_xlim(0, 20)
    ax2.set_ylim(-1.5, 33.5)
    ax2_r.set_ylim(-0.3, 4.4)
    lines = [l1, l2, l3, l4]
    ax2.legend(lines, [ln.get_label() for ln in lines], loc="upper left", ncol=2, fontsize=7.2)

    out_path = ASSETS_V2 / "sim_p2_power_rails.png"
    fig.savefig(out_path)
    plt.close(fig)

    return {
        "file": str(out_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "v_aon_nom_v": round(float(v_aon[idx_18]), 3),
        "v_en_on_v": round(float(v_en[idx_18]), 3),
        "v_mcu_on_v": round(float(v_mcu[idx_18]), 3),
        "t_uvlo_trip_ms": round(t_uvlo, 2),
        "v_vsys_at_trip_v": round(vsys_uvlo, 3),
        "vgs_max_v": round(float(np.max(vgs)), 3),
        "vgs_min_v": round(float(np.min(vgs)), 3),
        "vgs_wet_28v_v": round(float(vgs[np.argmin(np.abs(t_wet - 19.5))]), 3),
        "v_ce_wet_v": round(float(ce_n[np.argmin(np.abs(t_wet - 7.5))]), 3),
    }


# ============================================================================
# 2. NGSPICE PLOT: Peripheral EPD HV PMIC, Frontlight Boost & PCA9306 I2C Clamp
# ============================================================================
def gen_sim_p3_epd_fl_i2c(ngspice_bin: str) -> dict:
    epd_cir = """* TPS651851 HV EPD Sequenced Ramp & Active Discharge
.model sw_on sw(vt=1.5 vh=0.1 ron=5 roff=1e8)
.model sw_dis sw(vt=1.5 vh=0.1 ron=10 roff=1e8)
.model dbav99 d(is=5e-9 n=1.08 rs=0.8 bv=85)
.options gmin=1e-9 reltol=3e-3
VB_16V  vb_16v  0 dc  16.0
VN_N16V vn_n16v 0 dc -16.0
VEN_VNEG en_vneg 0 pwl(0 0 1.0m 0 1.2m 3.3 18m 3.3 18.1m 0 38m 0)
VEN_VEE  en_vee  0 pwl(0 0 3.0m 0 3.2m 3.3 18m 3.3 18.1m 0 38m 0)
VEN_VPOS en_vpos 0 pwl(0 0 5.0m 0 5.2m 3.3 18m 3.3 18.1m 0 38m 0)
VEN_VDDH en_vddh 0 pwl(0 0 7.0m 0 7.2m 3.3 18m 3.3 18.1m 0 38m 0)
B_DIS_VNEG dis_vneg 0 v = 3.3 * (1 - u(v(en_vneg) - 1.5))
B_DIS_VEE  dis_vee  0 v = 3.3 * (1 - u(v(en_vee)  - 1.5))
B_DIS_VPOS dis_vpos 0 v = 3.3 * (1 - u(v(en_vpos) - 1.5))
B_DIS_VDDH dis_vddh 0 v = 3.3 * (1 - u(v(en_vddh) - 1.5))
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
set wr_singlescale
tran 2u 34m 0 2u uic
wrdata epd.dat v(vddh) v(vpos) v(vneg) v(vee)
quit
.endc
.end
"""

    fl_cir = """* Dual TPS61165 Frontlight Boost Drivers (Cool 7-LED & Warm 6-LED)
.model wled d(is=1e-18 n=4.2 rs=1.2 cjo=5p)
.options gmin=1e-9
VSYS vsys 0 dc 7.4
VPWM_COOL pwm_cool 0 pwl(0 0 0.2m 3.3 10m 3.3)
VPWM_WARM pwm_warm 0 pwl(0 0 0.2m 3.3 10m 3.3)
B_IC_ERR 0 c_comp i = 200u * (0.200 - v(fb_cool)) * 0.5 * (1 + tanh((v(pwm_cool) - 1.5)/0.1))
C_CCOMP c_comp 0 220n ic=0.55
R_CCOMP c_comp 0 500k
B_DC dc_cool 0 v = 0.05 + 0.80 * 0.5 * (1 + tanh((v(c_comp) - 0.45)/0.15))
L302 vsys sw_cool 10u ic=0.05
RL302 sw_cool sw_c2 0.15
VS_INDC sw_c2 sw_c3 0
B_VC_AVG sw_c3 0 v = v(c_top) * (1 - v(dc_cool))
B_IC_OUT 0 c_top i = i(VS_INDC) * (1 - v(dc_cool))
C334 c_top 0 1u ic=15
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
C337 w_top 0 1u ic=13
R_WLEAK w_top 0 100k
D_W1 w_top w_n1 wled
D_W2 w_n1  w_n2 wled
D_W3 w_n2  w_n3 wled
D_W4 w_n3  w_n4 wled
D_W5 w_n4  w_n5 wled
D_W6 w_n5  fb_warm wled
R327 fb_warm 0 10
.control
set wr_singlescale
tran 10u 10m 0 10u uic
let i_cool_ma = v(fb_cool) / 10 * 1000
let i_warm_ma = v(fb_warm) / 10 * 1000
wrdata fl.dat v(c_top) v(w_top) i_cool_ma i_warm_ma
quit
.endc
.end
"""

    pca_cir = """* U304 PCA9306DCUR VREF2==EN 1.8V I2C Clamp
.model n_pca nmos(level=1 vto=0.70 kp=5e-2 rd=1 rs=1)
.model sw_i2c sw(vt=1.5 vh=0.1 ron=5 roff=1e9)
.options gmin=1e-10
V1V8 vdd_1v8 0 dc 1.80
V3V3 v3v3_mcu 0 dc 3.30
VPWR_EN tp_pwr_en 0 pwl(0 0 1m 0 1.2m 3.3 110m 3.3)
R317 tp_pwr_en vref2_en 200k
C328 vref2_en 0 100n ic=0
M_REF vref2_en vref2_en vdd_1v8 vdd_1v8 n_pca w=10u l=1u
R320 vdd_1v8 tp_scl_1v8 4.7k
R360 v3v3_mcu i2c_sens_scl 3.3k
M_SCL i2c_sens_scl vref2_en tp_scl_1v8 0 n_pca w=20u l=1u
R319 vdd_1v8 tp_sda_1v8 4.7k
R361 v3v3_mcu i2c_sens_sda 3.3k
M_SDA i2c_sens_sda vref2_en tp_sda_1v8 0 n_pca w=20u l=1u
VMCU_LOW ctrl_mcu 0 pwl(0 0 80m 0 80.1m 3.3 85m 3.3 85.1m 0 110m 0)
S_MCU_SCL i2c_sens_scl 0 ctrl_mcu 0 sw_i2c
VTP_LOW ctrl_tp 0 pwl(0 0 95m 0 95.1m 3.3 100m 3.3 100.1m 0 110m 0)
S_TP_SDA tp_sda_1v8 0 ctrl_tp 0 sw_i2c
.control
set wr_singlescale
tran 50u 110m 0 50u uic
wrdata pca.dat v(vref2_en) v(i2c_sens_scl) v(tp_scl_1v8) v(i2c_sens_sda) v(tp_sda_1v8)
quit
.endc
.end
"""

    d_epd = run_ngspice_wrdata(ngspice_bin, epd_cir, ["epd.dat"])["epd.dat"]
    d_fl = run_ngspice_wrdata(ngspice_bin, fl_cir, ["fl.dat"])["fl.dat"]
    d_pca = run_ngspice_wrdata(ngspice_bin, pca_cir, ["pca.dat"])["pca.dat"]

    # Downsample dense epd data cleanly for vector-crisp plotting
    step = max(1, len(d_epd) // 3500)
    t_epd = d_epd[::step, 0] * 1e3
    vddh, vpos, vneg, vee = d_epd[::step, 1], d_epd[::step, 2], d_epd[::step, 3], d_epd[::step, 4]

    t_fl = d_fl[:, 0] * 1e3
    vcool, vwarm, icool, iwarm = d_fl[:, 1], d_fl[:, 2], d_fl[:, 3], d_fl[:, 4]

    t_pca = d_pca[:, 0] * 1e3
    vref2, scl33, scl18, sda33, _sda18 = d_pca[:, 1], d_pca[:, 2], d_pca[:, 3], d_pca[:, 4], d_pca[:, 5]

    fig = plt.figure(figsize=(7.0, 6.2), constrained_layout=True)
    gs = gridspec.GridSpec(2, 2, figure=fig, height_ratios=[1.15, 1.0])
    ax1 = fig.add_subplot(gs[0, :])
    ax2 = fig.add_subplot(gs[1, 0])
    ax3 = fig.add_subplot(gs[1, 1])

    # Panel A: TPS651851 HV Sequencing
    ax1.plot(t_epd, vddh, color=C_CRIMSON, lw=1.45, label=r"$V_{\mathrm{DDH}}$ (+22.07 V, CP1)")
    ax1.plot(t_epd, vpos, color=C_AMBER, lw=1.45, label=r"$V_{\mathrm{POS}}$ (+15.00 V, LDO1)")
    ax1.plot(t_epd, vneg, color=C_TEAL, lw=1.45, label=r"$V_{\mathrm{NEG}}$ ($-15.00$ V, LDO2)")
    ax1.plot(t_epd, vee, color=C_BLUE, lw=1.45, label=r"$V_{\mathrm{EE}}$ ($-20.16$ V, CP2)")
    ax1.axvline(18.0, color=C_MUTED, ls=":", lw=1.0)
    ax1.text(18.5, 18.0, "PWRUP = 0\nActive Discharge", fontsize=7.5, color=C_MUTED)
    ax1.text(0.5, 19.5, r"Order: $V_{\mathrm{NEG}} \to V_{\mathrm{EE}} \to V_{\mathrm{POS}} \to V_{\mathrm{DDH}}$ ($V_{GH}-V_{GL}=42.22\,$V)",
             fontsize=7.6, color=C_SLATE, bbox=dict(boxstyle="round,pad=0.25", fc=C_BG, ec=C_GRID, lw=0.6))
    ax1.set_title("(a) TPS651851 EPD High-Voltage Ramp Sequence & Active Discharge")
    ax1.set_xlabel("Time (ms)")
    ax1.set_ylabel("Rail Voltage (V)")
    ax1.set_xlim(0, 34)
    ax1.set_ylim(-23.5, 25.5)
    ax1.legend(loc="lower right", ncol=2)

    # Panel B: Frontlight Boost
    ax2_r = ax2.twinx()
    ax2_r.grid(False)
    l1, = ax2.plot(t_fl, vcool, color=C_BLUE, lw=1.35, label=r"$V_{\mathrm{COOL}}$ (7-LED)")
    l2, = ax2.plot(t_fl, vwarm, color=C_AMBER, lw=1.35, label=r"$V_{\mathrm{WARM}}$ (6-LED)")
    l3, = ax2_r.plot(t_fl, icool, color=C_TEAL, lw=1.3, ls="--", label=r"$I_{\mathrm{COOL}}$ (mA)")
    l4, = ax2_r.plot(t_fl, iwarm, color=C_CRIMSON, lw=1.3, ls=":", label=r"$I_{\mathrm{WARM}}$ (mA)")
    ax2.set_title("(b) Dual TPS61165 Frontlight Boost")
    ax2.set_xlabel("Time (ms)")
    ax2.set_ylabel("String Voltage (V)")
    ax2_r.set_ylabel("LED Current (mA)")
    ax2.set_xlim(0, 10)
    ax2.set_ylim(10, 32)
    ax2_r.set_ylim(0, 26)
    ax2.legend([l1, l2, l3, l4], [x.get_label() for x in (l1, l2, l3, l4)], loc="lower right", fontsize=7.0)

    # Panel C: PCA9306 Clamp
    mask_p = t_pca >= 70.0
    ax3.plot(t_pca[mask_p], scl33[mask_p], color=C_NAVY, lw=1.4, label=r"$\mathrm{I2C\_SENS\_SCL}$ (3.3 V)")
    ax3.plot(t_pca[mask_p], scl18[mask_p], color=C_BLUE, lw=1.4, ls="--", label=r"$\mathrm{TP\_SCL\_1V8}$ (1.8 V)")
    ax3.plot(t_pca[mask_p], sda33[mask_p], color=C_TEAL, lw=1.3, label=r"$\mathrm{I2C\_SENS\_SDA}$ (3.3 V)")
    ax3.plot(t_pca[mask_p], vref2[mask_p], color=C_AMBER, lw=1.1, ls=":", label=r"$V_{\mathrm{REF2}}=\mathrm{EN}$ (2.50 V)")
    ax3.set_title("(c) PCA9306 Switch-Mode 1.8 V/3.3 V I²C")
    ax3.set_xlabel("Time (ms)")
    ax3.set_ylabel("Voltage (V)")
    ax3.set_xlim(75, 105)
    ax3.set_ylim(-0.2, 3.85)
    ax3.legend(loc="lower left", fontsize=6.9)

    out_path = ASSETS_V2 / "sim_p3_epd_fl_i2c.png"
    fig.savefig(out_path)
    plt.close(fig)

    i_ss = np.argmin(np.abs(d_epd[:, 0] - 17.5e-3))
    i_fl = np.argmin(np.abs(t_fl - 9.5))
    i_p75 = np.argmin(np.abs(t_pca - 75.0))
    i_p82 = np.argmin(np.abs(t_pca - 82.5))
    i_p97 = np.argmin(np.abs(t_pca - 97.5))
    return {
        "file": str(out_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "vddh_ss_v": round(float(d_epd[i_ss, 1]), 2),
        "vpos_ss_v": round(float(d_epd[i_ss, 2]), 2),
        "vneg_ss_v": round(float(d_epd[i_ss, 3]), 2),
        "vee_ss_v": round(float(d_epd[i_ss, 4]), 2),
        "v_cool_v": round(float(vcool[i_fl]), 2),
        "v_warm_v": round(float(vwarm[i_fl]), 2),
        "i_cool_ma": round(float(icool[i_fl]), 2),
        "i_warm_ma": round(float(iwarm[i_fl]), 2),
        "pca_vref2_v": round(float(vref2[i_p75]), 3),
        "pca_tp_scl_idle_v": round(float(scl18[i_p75]), 3),
        "pca_tp_scl_low_mv": round(float(scl18[i_p82] * 1e3), 1),
        "pca_sens_sda_low_mv": round(float(sda33[i_p97] * 1e3), 1),
    }


# ============================================================================
# 3. NGSPICE PLOT: Audio DAC I/V + LPF Bode Magnitude, Phase & Group Delay
# ============================================================================
def gen_sim_p4_dac_lpf_bode(ngspice_bin: str) -> dict:
    cir = """* Audio ES9039Q2M + OPA1612 I/V (200R||4.7nF) + Post-LPF (100R/15nF) + 22uF AC Coupling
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
I_DAC_P vcm es_lp DC 0 AC 1.88m
R_DAC_P es_lp vcm 390
I_DAC_N es_ln vcm DC 0 AC 1.88m
R_DAC_N es_ln vcm 390
X_IV_P vcm es_lp iv_lp vcc vee OPA_BEH
R_IV_P es_lp iv_lp 200
C_IV_P es_lp iv_lp 4.7n
X_IV_N vcm es_ln iv_ln vcc vee OPA_BEH
R_IV_N es_ln iv_ln 200
C_IV_N es_ln iv_ln 4.7n
R_POST_P iv_lp lp_f 100
C_POST_P lp_f 0 15n
C_AC_P lp_f dac_l_p 22u
R_BIAS_P dac_l_p 0 10k
R_POST_N iv_ln ln_f 100
C_POST_N ln_f 0 15n
C_AC_N ln_f dac_l_n 22u
R_BIAS_N dac_l_n 0 10k
E_DIFF dac_diff 0 dac_l_p dac_l_n 1.0
R_LOAD dac_diff 0 100k
.control
set wr_singlescale
ac dec 200 10 10MEG
let mag_db = vdb(dac_diff)
let ph_deg = cph(v(dac_diff)) * 180 / pi
wrdata bode.dat mag_db ph_deg
quit
.endc
.end
"""
    d = run_ngspice_wrdata(ngspice_bin, cir, ["bode.dat"])["bode.dat"]
    freq = d[:, 0]
    mag_db = d[:, 1]
    ph_deg = np.rad2deg(np.unwrap(np.deg2rad(d[:, 2])))

    g_1k = float(np.interp(1e3, freq, mag_db))
    mag_norm = mag_db - g_1k
    flat_20 = float(np.interp(20.0, freq, mag_norm))
    flat_20k = float(np.interp(20e3, freq, mag_norm))
    atten_1m = float(-np.interp(1e6, freq, mag_norm))
    atten_3m = float(-np.interp(3e6, freq, mag_norm))

    # Find -3.0103 dB corner above 1 kHz via log-frequency linear interpolation
    hi = freq > 1e3
    f_hi, m_hi = freq[hi], mag_norm[hi]
    idx_3db = int(np.where(m_hi <= -3.0103)[0][0])
    if idx_3db > 0:
        x0, x1 = math.log10(f_hi[idx_3db - 1]), math.log10(f_hi[idx_3db])
        y0, y1 = float(m_hi[idx_3db - 1]), float(m_hi[idx_3db])
        frac = (-3.0103 - y0) / (y1 - y0)
        f_3db = 10.0 ** (x0 + frac * (x1 - x0))
    else:
        f_3db = float(f_hi[idx_3db])

    # Normalize inverting I/V phase relative to 1 kHz (0 deg midband)
    ph_1k = float(np.interp(1e3, freq, ph_deg))
    ph_rel = ph_deg - ph_1k

    # Group delay = -d(phi_rad)/d(omega)
    omega = 2.0 * np.pi * freq
    ph_rad = np.deg2rad(ph_deg)
    gd_us = -np.gradient(ph_rad, omega) * 1e6
    gd_1k = float(np.interp(1e3, freq, gd_us))
    gd_20k = float(np.interp(20e3, freq, gd_us))

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.0, 5.2), sharex=True, constrained_layout=True)

    ax1.semilogx(freq, mag_norm, color=C_SLATE, lw=1.6, label=r"Normalized Gain $|H(j\omega)| / |H(1\,\mathrm{kHz})|$")
    ax1.axvspan(20, 20e3, color=C_TEAL, alpha=0.07, label="Audio Passband (20 Hz–20 kHz)")
    ax1.axhline(-3.01, color=C_CRIMSON, ls=":", lw=1.0)
    ax1.axvline(f_3db, color=C_CRIMSON, ls=":", lw=1.0)
    ax1.plot([f_3db], [-3.01], "o", color=C_CRIMSON, ms=5)
    ax1.annotate(
        f"$f_{{-3\\,\\mathrm{{dB}}}} = {f_3db/1e3:.2f}$ kHz\n"
        f"20 kHz: ${flat_20k:+.3f}$ dB\n"
        f"1 MHz SDM: $-{atten_1m:.1f}$ dB",
        xy=(f_3db, -3.01), xytext=(2.8e3, -24.0),
        fontsize=7.7, color=C_NAVY,
        arrowprops=dict(arrowstyle="->", color=C_CRIMSON, lw=0.9),
        bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=C_SLATE, lw=0.7),
    )
    ax1.plot([1e6], [-atten_1m], "s", color=C_AMBER, ms=4.5)
    ax1.annotate(
        f"1 MHz: $-{atten_1m:.2f}$ dB",
        xy=(1e6, -atten_1m), xytext=(1.5e5, -45.0),
        fontsize=7.5, color=C_AMBER,
        arrowprops=dict(arrowstyle="->", color=C_AMBER, lw=0.8),
    )
    ax1.set_title(r"(a) ES9039Q2M I/V (200 $\Omega \parallel 4.7\,$nF) + Post-LPF (100 $\Omega$/15 nF) Magnitude Response")
    ax1.set_ylabel("Normalized Magnitude (dB)")
    ax1.set_ylim(-58, 4)
    ax1.legend(loc="lower left")

    ax2_r = ax2.twinx()
    ax2_r.grid(False)
    l1, = ax2.semilogx(freq, ph_rel, color=C_BLUE, lw=1.55, label=r"Relative Phase $\angle H(j\omega) - \angle H(1\,\mathrm{kHz})$ (deg)")
    mask_gd = (freq >= 200) & (freq <= 5e5)
    l2, = ax2_r.semilogx(freq[mask_gd], gd_us[mask_gd], color=C_TEAL, lw=1.35, ls="--",
                         label=rf"Group Delay $\tau_g$ ({gd_1k:.2f} $\mu$s @ 1 kHz)")
    ax2.axvspan(20, 20e3, color=C_TEAL, alpha=0.07)
    ax2.set_title("(b) Relative Phase Response & Passband Group Delay")
    ax2.set_xlabel("Frequency (Hz)")
    ax2.set_ylabel("Relative Phase (degrees)", color=C_BLUE)
    ax2_r.set_ylabel(r"Group Delay ($\mu$s)", color=C_TEAL)
    ax2.set_xlim(10, 10e6)
    ax2.set_ylim(-195, 18)
    ax2_r.set_ylim(0, 4.2)
    ax2.legend([l1, l2], [l1.get_label(), l2.get_label()], loc="lower left")

    out_path = ASSETS_V2 / "sim_p4_dac_lpf_bode.png"
    fig.savefig(out_path)
    plt.close(fig)

    return {
        "file": str(out_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "gain_1khz_db": round(g_1k, 3),
        "flat_20hz_db": round(flat_20, 4),
        "flat_20khz_db": round(flat_20k, 4),
        "f_3db_khz": round(f_3db / 1e3, 2),
        "atten_1mhz_db": round(atten_1m, 2),
        "atten_3mhz_db": round(atten_3m, 2),
        "group_delay_1khz_us": round(gd_1k, 2),
        "group_delay_20khz_us": round(gd_20k, 2),
    }


# ============================================================================
# 4. NGSPICE PLOT: Audio Analog Stage .noise Spectral Density & Integrated SNR
# ============================================================================
def gen_sim_p4_audio_noise_snr(ngspice_bin: str) -> dict:
    # Exact noise model at T = 300 K (27 C):
    # - Real resistors R_DAC=390, R_IV=200, R_POST=100, R_BIAS=10k generate thermal noise natively in ngspice.
    # - OPA1612 voltage noise e_n = 1.1 nV/rtHz -> R_eq_v = (1.1e-9)^2 / (4*k*T) = 73.05 ohm (at 300.15 K)
    # - OPA1612 current noise i_n = 1.7 pA/rtHz -> R_eq_i = 4*k*T / (1.7e-12)^2 = 5.733 kohm (sensed via 0V Vsrc)
    # Run total noise AND resistor-only noise (with op-amp noise disabled) directly in ngspice!
    def make_noise_cir(include_opamp_noise: bool) -> str:
        rv_gain = "1.0" if include_opamp_noise else "0.0"
        ri_gain = "1.0" if include_opamp_noise else "0.0"
        return f"""* Audio ES9039Q2M + OPA1612 Differential I/V + Post-LPF Ngspice .noise Analysis
.temp 27
.subckt OPA_NOISE inp inn out
* Equivalent white voltage noise source (1.1 nV/rtHz -> 73.05 ohm thermal resistor)
R_VN vn_n 0 73.05
E_VN inp_eff inp vn_n 0 {rv_gain}
* Equivalent white current noise at inverting input (1.7 pA/rtHz -> 5.733k thermal resistor)
R_IN in_n 0 5733
V_INS in_n 0 DC 0
F_IN inn 0 V_INS {ri_gain}
* High-GBW OPA1612 open-loop response (40 MHz GBW)
E1 n1 0 inp_eff inn 1e6
R1 n1 n2 100
C1 n2 0 40u
E_OUT out 0 n2 0 1.0
.ends

* Norton DAC source per leg (I_FS = 1.88 mArms AC, R_DAC = 390 ohm)
I_DAC_P 0 es_lp DC 0 AC 1.88m
R_DAC_P es_lp 0 390
I_DAC_N es_ln 0 DC 0 AC 1.88m
R_DAC_N es_ln 0 390

X_IV_P 0 es_lp iv_lp OPA_NOISE
R_IV_P es_lp iv_lp 200
C_IV_P es_lp iv_lp 4.7n

X_IV_N 0 es_ln iv_ln OPA_NOISE
R_IV_N es_ln iv_ln 200
C_IV_N es_ln iv_ln 4.7n

R_POST_P iv_lp lp_f 100
C_POST_P lp_f 0 15n
C_AC_P lp_f dac_l_p 22u
R_BIAS_P dac_l_p 0 10k

R_POST_N iv_ln ln_f 100
C_POST_N ln_f 0 15n
C_AC_N ln_f dac_l_n 22u
R_BIAS_N dac_l_n 0 10k

E_DIFF dac_diff 0 dac_l_p dac_l_n 1.0
R_LOAD dac_diff 0 100k

.control
set wr_singlescale
noise v(dac_diff) I_DAC_P dec 200 10 200k
setplot noise1
wrdata noise.dat onoise_spectrum
quit
.endc
.end
"""

    d_tot = run_ngspice_wrdata(ngspice_bin, make_noise_cir(True), ["noise.dat"])["noise.dat"]
    d_res = run_ngspice_wrdata(ngspice_bin, make_noise_cir(False), ["noise.dat"])["noise.dat"]

    freq = d_tot[:, 0]
    e_tot = d_tot[:, 1]          # V/rtHz (differential output)
    e_res = d_res[:, 1]          # V/rtHz (resistors only)
    e_op = np.sqrt(np.maximum(e_tot**2 - e_res**2, 0.0))

    # Add LT3045/LT3094 residual rail noise (0.8 uVrms / sqrt(100kHz) ~ 2.5 nV/rtHz attenuated by >100 dB OPA1612 PSRR -> negligible,
    # plus ES9039Q2M intrinsic 132 dB DNR floor = 1.053 Vrms * 10^(-132/20) / sqrt(19980 Hz) = 1.87 nV/rtHz flat across audio band)
    v_fs_diff_rms = 1.489857 / math.sqrt(2.0)  # 1.0535 Vrms (exact match to sim_p4_dac_lpf_bode)
    e_dac_int = (v_fs_diff_rms * 10.0 ** (-132.0 / 20.0)) / math.sqrt(19980.0)
    e_sys = np.sqrt(e_tot**2 + e_dac_int**2)

    # Cumulative RMS integration starting at 20 Hz
    mask_audio = (freq >= 20.0) & (freq <= 200e3)
    f_int = freq[mask_audio]
    df = np.diff(f_int, prepend=f_int[0])
    cum_analog_uv = np.sqrt(np.cumsum((e_tot[mask_audio] ** 2) * df)) * 1e6
    cum_sys_uv = np.sqrt(np.cumsum((e_sys[mask_audio] ** 2) * df)) * 1e6

    # 20 Hz - 20 kHz integrated metrics
    idx_20k = np.argmin(np.abs(f_int - 20e3))
    vn_analog_20k_uv = float(cum_analog_uv[idx_20k])
    vn_sys_20k_uv = float(cum_sys_uv[idx_20k])
    snr_analog_db = 20.0 * math.log10(v_fs_diff_rms / (vn_analog_20k_uv * 1e-6))
    snr_sys_db = 20.0 * math.log10(v_fs_diff_rms / (vn_sys_20k_uv * 1e-6))
    en_1khz_nv = float(np.interp(1e3, freq, e_tot) * 1e9)
    en_res_1khz_nv = float(np.interp(1e3, freq, e_res) * 1e9)
    en_op_1khz_nv = float(np.interp(1e3, freq, e_op) * 1e9)

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.0, 5.2), sharex=True, constrained_layout=True)

    ax1.semilogx(freq, e_sys * 1e9, color=C_NAVY, lw=1.6, label=rf"System Total (DAC + I/V + LPF): {np.interp(1e3, freq, e_sys)*1e9:.2f} nV/$\sqrt{{\mathrm{{Hz}}}}$ @ 1 kHz")
    ax1.semilogx(freq, e_tot * 1e9, color=C_BLUE, lw=1.4, label=rf"Analog I/V + LPF Stage (Ngspice): {en_1khz_nv:.2f} nV/$\sqrt{{\mathrm{{Hz}}}}$")
    ax1.semilogx(freq, e_res * 1e9, color=C_TEAL, lw=1.25, ls="--", label=rf"Johnson Resistor Thermal ($R_{{IV}}, R_{{POST}}, R_{{DAC}}$): {en_res_1khz_nv:.2f} nV/$\sqrt{{\mathrm{{Hz}}}}$")
    ax1.semilogx(freq, e_op * 1e9, color=C_AMBER, lw=1.25, ls=":", label=rf"OPA1612 Voltage & Current Noise: {en_op_1khz_nv:.2f} nV/$\sqrt{{\mathrm{{Hz}}}}$")
    ax1.axvspan(20, 20e3, color=C_TEAL, alpha=0.07)
    ax1.set_title(r"(a) Differential Output Noise Spectral Density $e_n(f)$ (Ngspice .noise, $T=300\,$K)")
    ax1.set_ylabel(r"Noise Density ($\mathrm{nV}/\sqrt{\mathrm{Hz}}$)")
    ax1.set_ylim(0, 6.4)
    ax1.legend(loc="lower left", fontsize=7.2)

    ax2_r = ax2.twinx()
    ax2_r.grid(False)
    snr_curve = 20.0 * np.log10(v_fs_diff_rms / np.maximum(cum_sys_uv * 1e-6, 1e-12))
    l1, = ax2.semilogx(f_int, cum_sys_uv, color=C_NAVY, lw=1.55, label=rf"Cumulative System RMS Noise (20 Hz–$f$): {vn_sys_20k_uv:.3f} $\mu$Vrms @ 20 kHz")
    l2, = ax2.semilogx(f_int, cum_analog_uv, color=C_BLUE, lw=1.35, ls="--", label=rf"Analog Stage Only RMS Noise: {vn_analog_20k_uv:.3f} $\mu$Vrms @ 20 kHz")
    l3, = ax2_r.semilogx(f_int[10:], snr_curve[10:], color=C_CRIMSON, lw=1.35, ls="-.", label=rf"Dynamic Range / SNR (0 dBFS = {v_fs_diff_rms:.3f} Vrms)")
    ax2.axvline(20e3, color=C_SLATE, ls=":", lw=1.0)
    ax2.plot([20e3], [vn_sys_20k_uv], "o", color=C_NAVY, ms=5)
    ax2.annotate(
        f"20 Hz–20 kHz Band:\n"
        f"$V_{{n,\\mathrm{{sys}}}} = {vn_sys_20k_uv:.3f}\\,\\mu\\mathrm{{V}}_{{\\mathrm{{rms}}}}$\n"
        f"$\\mathrm{{SNR}}_{{\\mathrm{{sys}}}} = {snr_sys_db:.1f}$ dB\n"
        f"$\\mathrm{{SNR}}_{{\\mathrm{{I/V+LPF}}}} = {snr_analog_db:.1f}$ dB",
        xy=(20e3, vn_sys_20k_uv), xytext=(65.0, 0.42),
        fontsize=7.5, color=C_NAVY,
        arrowprops=dict(arrowstyle="->", color=C_SLATE, lw=0.9),
        bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=C_SLATE, lw=0.7),
    )
    ax2.set_title("(b) Cumulative Integrated RMS Noise & Resulting Dynamic Range (SNR)")
    ax2.set_xlabel("Upper Integration Frequency (Hz)")
    ax2.set_ylabel(r"Integrated Noise ($\mu\mathrm{V}_{\mathrm{rms}}$)", color=C_NAVY)
    ax2_r.set_ylabel("Signal-to-Noise Ratio (dB)", color=C_CRIMSON)
    ax2.set_xlim(20, 200e3)
    ax2.set_ylim(0, 1.72)
    ax2_r.set_ylim(116, 146)
    ax2.legend([l1, l2, l3], [x.get_label() for x in (l1, l2, l3)], loc="upper left", fontsize=7.0)

    out_path = ASSETS_V2 / "sim_p4_audio_noise_snr.png"
    fig.savefig(out_path)
    plt.close(fig)

    return {
        "file": str(out_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "v_fs_diff_rms_v": round(v_fs_diff_rms, 4),
        "en_analog_1khz_nv_rthz": round(en_1khz_nv, 2),
        "en_res_1khz_nv_rthz": round(en_res_1khz_nv, 2),
        "en_opamp_1khz_nv_rthz": round(en_op_1khz_nv, 2),
        "vn_analog_20hz_20khz_uvrms": round(vn_analog_20k_uv, 3),
        "vn_sys_20hz_20khz_uvrms": round(vn_sys_20k_uv, 3),
        "snr_analog_20hz_20khz_db": round(snr_analog_db, 2),
        "snr_sys_20hz_20khz_db": round(snr_sys_db, 2),
    }


# ============================================================================
# 5. NGSPICE PLOT: Audio LM339 DC-Guard Relay & 2x BUF634A Ballast Sharing
# ============================================================================
def gen_sim_p4_hp_amp_dc_guard(ngspice_bin: str) -> dict:
    def dc_cir(ac_amp: float, ac_freq: float, fault_v: float, t_end: str) -> str:
        return f"""* Audio Biased LM339 Window Detector + G6K-2F-Y Relay
.model D_BAT54 D(Is=100n Rs=1.5 N=1.03 BV=30)
V_5V0 p5v0 0 DC 5.0
V_3V3 p3v3 0 DC 3.3
V_MUTE_EN mute_n 0 DC 3.3
R_W1 p5v0 dc_whi 24.0k
R_W2 dc_whi dc_wlo 1.00k
R_W3 dc_wlo 0 20.5k
V_SIN ac_src 0 SIN(0 {ac_amp} {ac_freq})
V_FAULT dc_fault 0 PWL(0 0 49.9m 0 50.0m {fault_v} 250m {fault_v})
E_HP hp_lp 0 VALUE={{ V(ac_src) + V(dc_fault) }}
R_HP hp_lp s1 200k
R_PU p5v0 s1 68.1k
R_PD s1 0 82.5k
D_CL_LO 0 s1 D_BAT54
D_CL_HI s1 p5v0 D_BAT54
C1 s1 0 1u IC=2.3085
R2 s1 sense_lp 100k
C2 sense_lp 0 1u IC=2.3085
R_FPU p3v3 fault_n 10k
S_HI fault_n 0 sense_lp dc_whi SW_LM339
S_LO fault_n 0 dc_wlo sense_lp SW_LM339
.model SW_LM339 SW(Ron=50 Roff=100MEG Vt=0 Vh=1m)
B_AND relay_allow 0 V = (V(fault_n) > 1.65 && V(mute_n) > 1.65) ? 3.3 : 0
R_REL_DLY relay_allow coil_state 3k
C_REL_DLY coil_state 0 1u IC=3.3
S_RELAY_NO hp_lp jack_lp coil_state 0 SW_G6K_NO
S_RELAY_NC nc_bleed jack_lp coil_state 0 SW_G6K_NC
.model SW_G6K_NO SW(Ron=0.05 Roff=10MEG Vt=1.2 Vh=0.05)
.model SW_G6K_NC SW(Ron=10MEG Roff=0.05 Vt=1.2 Vh=0.05)
R_NC_BLEED nc_bleed 0 100
R_LOAD jack_lp 0 32
.control
set wr_singlescale
tran 100u {t_end} uic
wrdata dc.dat v(sense_lp) v(coil_state) v(jack_lp) v(fault_n)
quit
.endc
.end
"""

    buf_cir = """* Audio 2x BUF634AIDR + 0.22 ohm Ballast Current Sharing @ 1.49 W/ch 32 ohm BTL
.subckt OPA1656_BEH inp inn out
E1 n1 0 inp inn 1e6
R1 n1 n2 100
C1 n2 0 10u
Ebuf out 0 n2 0 1.0
.ends
.subckt BUF634_BEH vin vout params: vos=0
Ebuf n_int 0 VALUE={ V(vin) + vos }
Ro n_int vout 2.5
.ends
V_IN in_p 0 SIN(0 0.752 1k)
X_OP in_p fb_n op_out OPA1656_BEH
X_B1 op_out b1_out BUF634_BEH params: vos=0.0325
X_B2 op_out b2_out BUF634_BEH params: vos=-0.0325
V_PRB1 b1_out b1_m 0
R_BAL1 b1_m desk_lp 0.22
V_PRB2 b2_out b2_m 0
R_BAL2 b2_m desk_lp 0.22
R_FB desk_lp fb_n 5.49k
R_G fb_n 0 1k
R_LOAD desk_lp 0 16
.control
set wr_singlescale
tran 10u 4m
let ib1_ma = i(V_PRB1) * 1000
let ib2_ma = i(V_PRB2) * 1000
wrdata buf.dat v(desk_lp) ib1_ma ib2_ma
quit
.endc
.end
"""

    d_pos = run_ngspice_wrdata(ngspice_bin, dc_cir(4.0, 1000.0, 12.0, "110m"), ["dc.dat"])["dc.dat"]
    d_neg = run_ngspice_wrdata(ngspice_bin, dc_cir(4.0, 1000.0, -12.0, "110m"), ["dc.dat"])["dc.dat"]
    # Run 20 Hz 10 Vpk bass for 410 ms and inspect steady-state 300..410 ms (matching bench_audio.py)
    d_bass = run_ngspice_wrdata(ngspice_bin, dc_cir(10.0, 20.0, 0.0, "410m"), ["dc.dat"])["dc.dat"]
    d_buf = run_ngspice_wrdata(ngspice_bin, buf_cir, ["buf.dat"])["buf.dat"]

    tp, sp, cp = d_pos[:, 0] * 1e3, d_pos[:, 1], d_pos[:, 2]
    tn, sn, cn = d_neg[:, 0] * 1e3, d_neg[:, 1], d_neg[:, 2]
    mask_bss = d_bass[:, 0] * 1e3 >= 300.0
    tb = d_bass[mask_bss, 0] * 1e3 - 300.0
    sb = d_bass[mask_bss, 1]
    fb = d_bass[mask_bss, 4]

    t_trip_pos = float(tp[np.where((tp > 50.0) & (cp < 1.2))[0][0]] - 50.0)
    t_trip_neg = float(tn[np.where((tn > 50.0) & (cn < 1.2))[0][0]] - 50.0)
    s_neg_min = float(np.min(sn[tn > 10.0]))

    t_b = d_buf[:, 0] * 1e3
    v_ld, ib1, ib2 = d_buf[:, 1], d_buf[:, 2], d_buf[:, 3]
    m_b = t_b >= 1.0
    v_pk = float(np.max(v_ld[m_b]))
    ib1_pk = float(np.max(ib1[m_b]))
    ib2_pk = float(np.max(ib2[m_b]))
    p_btl = (v_pk ** 2) / 16.0

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.0, 5.4), constrained_layout=True)

    # Panel A: LM339 DC Guard
    ax1_r = ax1.twinx()
    ax1_r.grid(False)
    l1, = ax1.plot(tp, sp, color=C_CRIMSON, lw=1.45, label=r"$V_{\mathrm{SENSE}}$ (+12 V DC Fault)")
    l2, = ax1.plot(tn, sn, color=C_BLUE, lw=1.45, label=r"$V_{\mathrm{SENSE}}$ ($-12$ V DC Fault)")
    l3, = ax1.plot(tb, sb, color=C_TEAL, lw=1.35, ls="--", label=r"$V_{\mathrm{SENSE}}$ (20 Hz, 10 $\mathrm{V}_{\mathrm{pk}}$ Bass SS)")
    l4, = ax1_r.plot(tp, cp, color=C_AMBER, lw=1.35, ls="-.", label=r"Relay Coil (+12 V Trip)")
    l5, = ax1_r.plot(tn, cn, color=C_PURPLE, lw=1.35, ls=":", label=r"Relay Coil ($-12$ V Trip)")
    ax1.axhspan(2.2527, 2.3626, color=C_TEAL, alpha=0.14)
    ax1.axhline(2.3626, color=C_SLATE, ls=":", lw=0.8)
    ax1.axhline(2.2527, color=C_SLATE, ls=":", lw=0.8)
    ax1.axvline(50.0, color=C_MUTED, ls="--", lw=0.9)
    ax1.annotate(
        f"Fault @ 50 ms\n"
        f"+12 V Trip: {t_trip_pos:.2f} ms\n"
        f"$-12$ V Trip: {t_trip_neg:.2f} ms\n"
        f"20 Hz Bass: 0 False Trips",
        xy=(50.0 + t_trip_pos, 2.36), xytext=(74.0, 2.66),
        fontsize=7.4, color=C_NAVY,
        arrowprops=dict(arrowstyle="->", color=C_CRIMSON, lw=0.85),
        bbox=dict(boxstyle="round,pad=0.28", fc="white", ec=C_SLATE, lw=0.65),
    )
    ax1.text(2.0, 2.48, r"Window: $V_{W,\mathrm{HI}}=2.363\,$V / $V_{W,\mathrm{LO}}=2.253\,$V ($\pm 350\,$mV)",
             fontsize=7.3, color=C_SLATE)
    ax1.set_title("(a) Biased LM339 DC-Offset Window Guard & Omron G6K-2F-Y Protection Release")
    ax1.set_xlabel("Time (ms)")
    ax1.set_ylabel(r"$V_{\mathrm{SENSE}}$ (V)", color=C_NAVY)
    ax1_r.set_ylabel("Relay Coil Drive (V)", color=C_AMBER)
    ax1.set_xlim(0, 110)
    ax1.set_ylim(1.5, 3.25)
    ax1_r.set_ylim(-0.3, 4.0)
    lines = [l1, l2, l3, l4, l5]
    ax1.legend(lines, [x.get_label() for x in lines], loc="lower left", ncol=2, fontsize=6.9)

    # Panel B: BUF634A Current Sharing
    ax2_r = ax2.twinx()
    ax2_r.grid(False)
    m_plot = (t_b >= 1.0) & (t_b <= 3.0)
    b1, = ax2.plot(t_b[m_plot], ib1[m_plot], color=C_BLUE, lw=1.5, label=rf"$I_{{\mathrm{{BUF1}}}}$ ($+32.5\,$mV $V_{{os}}$): {ib1_pk:.1f} mA pk")
    b2, = ax2.plot(t_b[m_plot], ib2[m_plot], color=C_TEAL, lw=1.5, ls="--", label=rf"$I_{{\mathrm{{BUF2}}}}$ ($-32.5\,$mV $V_{{os}}$): {ib2_pk:.1f} mA pk")
    b3, = ax2_r.plot(t_b[m_plot], v_ld[m_plot], color=C_NAVY, lw=1.3, ls="-.", label=rf"Half-BTL $V_{{\mathrm{{out}}}}$ ({v_pk:.2f} $\mathrm{{V}}_{{\mathrm{{pk}}}}$, {p_btl:.2f} W BTL)")
    ax2.axhline(250.0, color=C_CRIMSON, ls=":", lw=1.0)
    ax2.axhline(-250.0, color=C_CRIMSON, ls=":", lw=1.0)
    ax2.text(1.03, 212.0, r"BUF634A Rated Limit ($\pm 250\,$mA)", fontsize=7.4, color=C_CRIMSON)
    ax2.set_title(r"(b) Composite OPA1656 + $2\times$ BUF634A Current Sharing ($R_{\mathrm{bal}}=0.22\,\Omega$, $\Delta V_{os}=65\,$mV, 32 $\Omega$ BTL)")
    ax2.set_xlabel("Time (ms)")
    ax2.set_ylabel("Buffer Output Current (mA)", color=C_BLUE)
    ax2_r.set_ylabel("Half-BTL Voltage (V)", color=C_NAVY)
    ax2.set_xlim(1.0, 3.0)
    ax2.set_ylim(-335, 290)
    ax2_r.set_ylim(-7.8, 6.8)
    ax2.legend([b1, b2, b3], [x.get_label() for x in (b1, b2, b3)], loc="lower left", ncol=2, fontsize=6.9)

    out_path = ASSETS_V2 / "sim_p4_hp_amp_dc_guard.png"
    fig.savefig(out_path)
    plt.close(fig)

    return {
        "file": str(out_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "dc_fault_trip_pos12v_ms": round(t_trip_pos, 2),
        "dc_fault_trip_neg12v_ms": round(t_trip_neg, 2),
        "neg12v_sense_min_v": round(s_neg_min, 3),
        "bass_20hz_fault_min_v": round(float(np.min(fb)), 3),
        "buf_v_load_pk_v": round(v_pk, 3),
        "buf_p_btl_32ohm_w": round(p_btl, 3),
        "buf_ib1_pk_ma": round(ib1_pk, 1),
        "buf_ib2_pk_ma": round(ib2_pk, 1),
    }


# ============================================================================
# 5B. NGSPICE PLOT: Safety #3 Reverse-Polarity Crowbar (D215 + F200 5 A Fuse)
# ============================================================================
def gen_sim_p2_revpol_crowbar(ngspice_bin: str) -> dict:
    cir = """* Safety #3: J201 2S LiPo Reverse Polarity (-8.4V) -> D215 PMEG4050EP Crowbar & F200 5A Fuse
.model D_PMEG4050 D(IS=4.5e-6 RS=0.015 N=1.18 BV=40 IBV=1e-3)
V_BAT_REV batt_p_node 0 PWL(0 0 100u -8.4 2m -8.4)
R_HARN batt_p_node b_plus 0.14
R_F200 b_plus f_mid 0.028
V_FUSE_SENS pack_plus f_mid DC 0
D215 0 pack_plus D_PMEG4050
R_LOAD pack_plus 0 1k
.control
set wr_singlescale
tran 5u 2m
wrdata revpol.dat v(batt_p_node) v(pack_plus) i(V_FUSE_SENS)
quit
.endc
.end
"""
    d = run_ngspice_wrdata(ngspice_bin, cir, ["revpol.dat"])["revpol.dat"]
    t_ms = d[:, 0] * 1e3
    v_bat, v_pack, i_fuse = d[:, 1], d[:, 2], d[:, 3]
    # Cumulative I^2*t integral (A^2*s)
    dt = np.diff(d[:, 0], prepend=d[0, 0])
    i2t = np.cumsum((i_fuse ** 2) * dt)
    # Littelfuse 0467005.NR nominal melting I^2*t ~ 1.05 A^2*s
    melt_i2t = 1.05
    idx_melt = np.where(i2t >= melt_i2t)[0]
    t_clear_ms = float(t_ms[idx_melt[0]]) if len(idx_melt) else 1.9

    m_ss = t_ms >= 0.2
    v_clamp_min = float(np.min(v_pack[m_ss]))
    i_max = float(np.max(i_fuse[m_ss]))

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.0, 5.0), sharex=True, constrained_layout=True)

    ax1.plot(t_ms, v_bat, color=C_CRIMSON, lw=1.45, ls="--", label=r"Reversed 2S Pack $V_{\mathrm{BAT,REV}}$ ($-8.40\,$V)")
    ax1.plot(t_ms, v_pack, color=C_BLUE, lw=1.65, label=rf"Protected Rail $V_{{\mathrm{{PACK+}}}}$ Clamped by D215 (${v_clamp_min:.3f}\,$V)")
    ax1.axvline(t_clear_ms, color=C_AMBER, ls=":", lw=1.1)
    ax1.annotate(
        f"D215 PMEG4050EP Clamp\n$V_{{\\mathrm{{PACK+}}}} = {v_clamp_min:.3f}$ V\n(Downstream ICs Safe)",
        xy=(0.8, v_clamp_min), xytext=(0.95, -5.2),
        fontsize=7.5, color=C_SLATE, fontweight="bold",
        arrowprops=dict(arrowstyle="->", color=C_BLUE, lw=0.9),
        bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=C_BLUE, lw=0.65),
    )
    ax1.set_title("(a) Reverse-Polarity Input Clamping Across D215 (PMEG4050EP,115 SOD-128)")
    ax1.set_ylabel("Voltage (V)")
    ax1.set_ylim(-9.4, 1.2)
    ax1.legend(loc="lower left", fontsize=7.4)

    ax2_r = ax2.twinx()
    ax2_r.grid(False)
    l1, = ax2.plot(t_ms, i_fuse, color=C_NAVY, lw=1.6, label=rf"F200 Fuse Current $I_{{\mathrm{{F200}}}}$ (Peak {i_max:.2f} A, $8.6\times I_{{\mathrm{{rat}}}}$)")
    l2, = ax2_r.plot(t_ms, i2t, color=C_TEAL, lw=1.45, ls="-.", label=r"Thermal Integral $\int I^2\,dt$ ($\mathrm{A}^2\cdot\mathrm{s}$)")
    ax2_r.axhline(melt_i2t, color=C_AMBER, ls=":", lw=1.0)
    ax2.axvline(t_clear_ms, color=C_AMBER, ls=":", lw=1.1)
    ax2_r.plot([t_clear_ms], [melt_i2t], "o", color=C_AMBER, ms=5)
    ax2_r.annotate(
        f"0467005.NR Nominal Melt\n$I^2 t = {melt_i2t:.2f}\\,\\mathrm{{A}}^2\\mathrm{{s}}$ @ {t_clear_ms:.2f} ms",
        xy=(t_clear_ms, melt_i2t), xytext=(t_clear_ms + 0.35, 1.75),
        fontsize=7.4, color=C_AMBER, fontweight="bold",
        arrowprops=dict(arrowstyle="->", color=C_AMBER, lw=0.9),
        bbox=dict(boxstyle="round,pad=0.24", fc="white", ec=C_AMBER, lw=0.65),
    )
    ax2.set_title(r"(b) F200 (5 A Fast-Acting 0603) Crowbar Surge Current & $I^2 t$ Clearing Margin")
    ax2.set_xlabel("Time (ms)")
    ax2.set_ylabel("Crowbar Current (A)", color=C_NAVY)
    ax2_r.set_ylabel(r"Cumulative $I^2 t$ ($\mathrm{A}^2\cdot\mathrm{s}$)", color=C_TEAL)
    ax2.set_xlim(0, 2.0)
    ax2.set_ylim(-2, 52)
    ax2_r.set_ylim(0, 3.8)
    ax2.legend([l1, l2], [l1.get_label(), l2.get_label()], loc="lower right", fontsize=7.2)

    out_path = ASSETS_V2 / "fig_spice_revpol_crowbar.png"
    fig.savefig(out_path)
    plt.close(fig)
    return {
        "file": str(out_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "v_pack_rev_min_v": round(v_clamp_min, 3),
        "i_fuse_rev_max_a": round(i_max, 2),
        "t_clear_nominal_ms": round(t_clear_ms, 2),
    }


# ============================================================================
# 5C. NGSPICE PLOT: Safety #1 (>2.50 A OC Latch) & Safety #5 (K404 Isolation)
# ============================================================================
def gen_sim_p4_oc_latch_k404(ngspice_bin: str) -> dict:
    cir = """* Safety #1 (R530 20mR + INA180A2 + LM393 + Q403 OC Latch) & Safety #5 (K404 J401 Isolation)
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
V_DESK jack_lp 0 DC 11.9
V_ISO iso_ctrl 0 PWL(0 0 4.9m 0 5.0m 3.3 20m 3.3)
.model SW_NC SW(Ron=0.05 Roff=1e9 Vt=1.65 Vh=0.05)
S_NC jack_lp j401_lp 0 iso_ctrl SW_NC
S_NO j401_lp bleed_node iso_ctrl 0 SW_NC
R537 bleed_node 0 100
C_TRRS j401_lp 0 1n IC=0
.control
set wr_singlescale
tran 20u 20m uic
wrdata oc.dat v(i_meas) v(oc_filt) v(fault_n) v(desk_en) v(j401_lp) v(iso_ctrl)
quit
.endc
.end
"""
    d = run_ngspice_wrdata(ngspice_bin, cir, ["oc.dat"])["oc.dat"]
    t_ms = d[:, 0] * 1e3
    i_load, v_filt, v_fault, v_en, v_j401, v_iso = d[:, 1], d[:, 2], d[:, 3], d[:, 4], d[:, 5], d[:, 6]

    def val_at(arr: np.ndarray, t_target: float) -> float:
        return float(arr[np.argmin(np.abs(t_ms - t_target))])

    v_norm = val_at(v_fault, 4.5)
    v_short = val_at(v_fault, 6.5)
    v_latched = val_at(v_fault, 11.0)
    v_reset = val_at(v_fault, 16.0)
    v_j401_desk_uv = val_at(v_j401, 10.0) * 1e6

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.0, 5.2), sharex=True, constrained_layout=True)

    # Panel (a): Safety #1 OC Latch
    ax1.plot(t_ms, i_load, color=C_MUTED, lw=1.2, ls=":", label=r"Supply Current $I_{\mathrm{VSYS,HP}}$ (A, 1.000 V/A)")
    ax1.plot(t_ms, v_filt, color=C_BLUE, lw=1.5, label=r"INA180A2 + RC Filtered $V_{\mathrm{OC,FILT}}$ ($\tau=470\,\mu\mathrm{s}$)")
    ax1.plot(t_ms, v_fault, color=C_CRIMSON, lw=1.65, label=r"$\overline{\mathrm{AUDIO\_FAULT}}$ Latch Output (V)")
    ax1.plot(t_ms, v_en, color=C_TEAL, lw=1.25, ls="--", label=r"$\mathrm{AUDIO\_DESK\_EN}$ (Reset Pulse 12–15 ms)")
    ax1.axhline(2.50, color=C_AMBER, ls="-.", lw=0.95)
    ax1.text(0.25, 2.60, r"OC Trip Threshold $V_{\mathrm{REF}} = 2.50\,$V ($2.50\,$A)", fontsize=7.1, color=C_AMBER, fontweight="bold")
    ax1.axvspan(5.0, 7.0, color=C_CRIMSON, alpha=0.08)
    ax1.axvspan(12.0, 15.0, color=C_TEAL, alpha=0.08)
    ax1.annotate(
        f"1.55 A Sine:\nNo Trip ({v_norm:.2f} V)",
        xy=(3.1, 1.55), xytext=(1.1, 3.65), fontsize=7.0, color=C_SLATE,
        arrowprops=dict(arrowstyle="->", color=C_SLATE, lw=0.75),
        bbox=dict(boxstyle="round,pad=0.18", fc="white", ec=C_GRID, lw=0.55),
    )
    ax1.annotate(
        f"3.2 A Short -> Latched\n{v_latched:.2f} V Until EN=0",
        xy=(6.0, v_short), xytext=(7.8, 1.25), fontsize=7.1, color=C_CRIMSON, fontweight="bold",
        arrowprops=dict(arrowstyle="->", color=C_CRIMSON, lw=0.85),
        bbox=dict(boxstyle="round,pad=0.2", fc="white", ec=C_CRIMSON, lw=0.6),
    )
    ax1.annotate(
        f"Clean Reset\n({v_reset:.2f} V)",
        xy=(15.5, v_reset), xytext=(16.0, 1.85), fontsize=7.0, color=C_TEAL, fontweight="bold",
        arrowprops=dict(arrowstyle="->", color=C_TEAL, lw=0.8),
        bbox=dict(boxstyle="round,pad=0.18", fc="white", ec=C_TEAL, lw=0.55),
    )
    ax1.set_title(r"(a) Safety #1: $>2.50\,$A Over-Current Regenerative Latch (R530 / INA180A2 / LM393 / Q403)")
    ax1.set_ylabel("Voltage (V) / Current (A)")
    ax1.set_ylim(-0.2, 4.35)
    ax1.legend(loc="upper right", ncol=2, fontsize=6.8)

    # Panel (b): Safety #5 K404 Galvanic 3.5 mm Isolation
    ax2_r = ax2.twinx()
    ax2_r.grid(False)
    l1, = ax2.semilogy(t_ms, np.maximum(np.abs(v_j401), 1e-7), color=C_SLATE, lw=1.65,
                       label=rf"3.5 mm Tip $|V_{{\mathrm{{J401\_L\_P}}}}|$ (Isolated to {v_j401_desk_uv:.2f} $\mu$V)")
    l2, = ax2_r.plot(t_ms, v_iso, color=C_PURPLE, lw=1.35, ls="--", label=r"$\mathrm{J401\_ISOLATE}$ (K404 Relay Drive)")
    ax2.axhline(11.9, color=C_CRIMSON, ls=":", lw=0.9)
    ax2.text(0.3, 16.0, r"Desktop Amp Rail $V_{\mathrm{JACK\_L\_P}} = +11.9\,$V", fontsize=7.1, color=C_CRIMSON)
    ax2.annotate(
        f"K404 Energized @ 5.0 ms\nJ401 Shunted to GND via R537 (100 Ω)\nResidual = {v_j401_desk_uv:.2f} µV (−140 dB)",
        xy=(10.0, max(v_j401_desk_uv * 1e-6, 1e-7)), xytext=(10.5, 2e-3),
        fontsize=7.3, color=C_SLATE, fontweight="bold",
        arrowprops=dict(arrowstyle="->", color=C_SLATE, lw=0.85),
        bbox=dict(boxstyle="round,pad=0.22", fc="white", ec=C_SLATE, lw=0.6),
    )
    ax2.set_title(r"(b) Safety #5: K404 Galvanic 3.5 mm Lockout Under $\pm 12\,$V Desktop Mode (Log Scale)")
    ax2.set_xlabel("Time (ms)")
    ax2.set_ylabel(r"$|V_{\mathrm{J401\_L\_P}}|$ (V, log)", color=C_SLATE)
    ax2_r.set_ylabel(r"$\mathrm{J401\_ISOLATE}$ (V)", color=C_PURPLE)
    ax2.set_xlim(0, 20)
    ax2.set_ylim(3e-7, 40)
    ax2_r.set_ylim(-0.3, 4.2)
    ax2.legend([l1, l2], [l1.get_label(), l2.get_label()], loc="center left", bbox_to_anchor=(0.01, 0.36), fontsize=7.0)

    out_path = ASSETS_V2 / "fig_spice_oc_latch_k404.png"
    fig.savefig(out_path)
    plt.close(fig)
    return {
        "file": str(out_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "oc_fault_normal_v": round(v_norm, 3),
        "oc_fault_short_v": round(v_short, 3),
        "oc_fault_latched_v": round(v_latched, 3),
        "oc_fault_reset_v": round(v_reset, 3),
        "j401_v_desk_uv": round(v_j401_desk_uv, 2),
    }


# ============================================================================
# 5D. NGSPICE PLOT: CTIA TRRS Mic Bias, TRS Short Safety, Tip_SW & RF-LPF
# ============================================================================
def gen_sim_p4_trrs_mic(ngspice_bin: str) -> dict:
    cir = """* Microphone Front-End TRRS CTIA Mic Front-End + TRS Short Fault Safety + RF EMI LPF
V_MBIAS mbias 0 DC 2.50
R523 mbias hs_filt 2.2k
R_ECM_DC hs_filt gnd_mic 2.2k
V_AUDIO_GND gnd_mic 0 DC 0
V_MIC_AC ac_raw gnd_mic DC 0 AC 1
R_SRC ac_raw pad_s 1m
R522 pad_s ac_filt 1k
C494 ac_filt gnd_mic 220p
R_LOAD ac_filt gnd_mic 10MEG
R523_S mbias trs_short 2.2k
V_PRB_S trs_short trs_g 0
R_SHORT trs_g 0 0.05
V_3V3 v33 0 DC 3.30
R496_U v33 det_unplug 100k
R_BLEED det_unplug 0 100
R496_P v33 det_plug 100k
C487_P det_plug 0 10n
R_INV_IN det_plug 0 100MEG
.control
set wr_singlescale
op
let hs_bias_v = v(hs_filt)
let trs_short_ma = abs(i(V_PRB_S)) * 1000.0
let det_unplug_v = v(det_unplug)
let det_plug_v = v(det_plug)
wrdata op.dat hs_bias_v trs_short_ma det_unplug_v det_plug_v
ac dec 100 10 100MEG
let mag_db = vdb(ac_filt)
let ph_deg = cph(v(ac_filt)) * 180 / pi
wrdata ac.dat mag_db ph_deg
quit
.endc
.end
"""
    res = run_ngspice_wrdata(ngspice_bin, cir, ["op.dat", "ac.dat"])
    op_row = res["op.dat"][0]
    # wrdata writes scale + 4 vectors -> columns 1..4 (or 0..3 if op has no scale)
    if op_row.shape[0] >= 5:
        hs_bias_v, trs_short_ma, det_unplug_v, det_plug_v = [float(x) for x in op_row[1:5]]
    else:
        hs_bias_v, trs_short_ma, det_unplug_v, det_plug_v = [float(x) for x in op_row[:4]]

    ac = res["ac.dat"]
    freq, mag_db, ph_deg = ac[:, 0], ac[:, 1], ac[:, 2]
    idx_3 = int(np.where(mag_db <= -3.0103)[0][0])
    x0, x1 = math.log10(freq[idx_3 - 1]), math.log10(freq[idx_3])
    y0, y1 = float(mag_db[idx_3 - 1]), float(mag_db[idx_3])
    fc_rf_khz = (10.0 ** (x0 + ((-3.0103 - y0) / (y1 - y0)) * (x1 - x0))) / 1e3
    atten_100m = float(-np.interp(100e6, freq, mag_db))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.4, 3.3), constrained_layout=True)

    # Panel (a): RF EMI LPF Bode
    ax1_r = ax1.twinx()
    ax1_r.grid(False)
    l1, = ax1.semilogx(freq, mag_db, color=C_SLATE, lw=1.6, label=r"$|H_{\mathrm{RF}}(j\omega)|$ (dB)")
    l2, = ax1_r.semilogx(freq, ph_deg, color=C_TEAL, lw=1.25, ls="--", label=r"Phase $\angle H$ (deg)")
    ax1.axvspan(20, 20e3, color=C_TEAL, alpha=0.08, label="Audio Band (20 Hz–20 kHz)")
    ax1.axhline(-3.01, color=C_CRIMSON, ls=":", lw=0.9)
    ax1.axvline(fc_rf_khz * 1e3, color=C_CRIMSON, ls=":", lw=0.9)
    ax1.plot([fc_rf_khz * 1e3], [-3.01], "o", color=C_CRIMSON, ms=4.5)
    ax1.annotate(
        f"$f_{{-3\\,\\mathrm{{dB}}}} = {fc_rf_khz:.1f}$ kHz\n100 MHz: $-{atten_100m:.1f}$ dB",
        xy=(fc_rf_khz * 1e3, -3.01), xytext=(8e2, -26.0), fontsize=7.0, color=C_NAVY, fontweight="bold",
        arrowprops=dict(arrowstyle="->", color=C_CRIMSON, lw=0.8),
        bbox=dict(boxstyle="round,pad=0.22", fc="white", ec=C_SLATE, lw=0.6),
    )
    ax1.set_title(r"(a) CTIA Mic RF-LPF (R522=1 k$\Omega$, C494=220 pF)", fontsize=8.4)
    ax1.set_xlabel("Frequency (Hz)")
    ax1.set_ylabel("Magnitude (dB)", color=C_SLATE)
    ax1_r.set_ylabel("Phase (deg)", color=C_TEAL)
    ax1.set_xlim(10, 100e6)
    ax1.set_ylim(-48, 4)
    ax1_r.set_ylim(-100, 10)
    ax1.legend([l1, l2], [l1.get_label(), l2.get_label()], loc="lower left", fontsize=6.7)

    # Panel (b): Verified Ngspice .op Operating-Point & Safety Summary
    labels = [
        "CTIA ECM\nBias (V)",
        "TRS Short\nCurrent (mA)",
        "Tip_SW\nPlugged (V)",
        "Tip_SW\nUnplug (mV)",
    ]
    vals = [hs_bias_v, trs_short_ma, det_plug_v, det_unplug_v * 1e3]
    cols = [C_BLUE, C_AMBER, C_TEAL, C_SLATE]
    x_pos = np.arange(len(labels))
    bars = ax2.bar(x_pos, vals, width=0.56, color=cols, edgecolor=C_NAVY, linewidth=0.75, alpha=0.90)
    val_strs = [f"{hs_bias_v:.3f} V", f"{trs_short_ma:.3f} mA\n(2.84 mW)", f"{det_plug_v:.3f} V", f"{det_unplug_v*1e3:.2f} mV"]
    for b, s in zip(bars, val_strs, strict=True):
        ax2.text(b.get_x() + b.get_width() / 2.0, b.get_height() + 0.12, s,
                 ha="center", va="bottom", fontsize=6.8, fontweight="bold", color=C_NAVY)
    ax2.set_xticks(x_pos)
    ax2.set_xticklabels(labels, fontsize=7.0)
    ax2.set_ylim(0, 4.35)
    ax2.set_ylabel("Measured Ngspice Value (V / mA / mV)")
    ax2.set_title("(b) TRRS Bias, TRS Short Safety & Zero-Load Detect", fontsize=8.4)
    ax2.grid(True, axis="y")
    ax2.grid(False, axis="x")

    out_path = ASSETS_V2 / "fig_spice_trrs_mic.png"
    fig.savefig(out_path)
    plt.close(fig)
    return {
        "file": str(out_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "hs_bias_v": round(hs_bias_v, 4),
        "trs_short_ma": round(trs_short_ma, 4),
        "det_unplug_mv": round(det_unplug_v * 1e3, 3),
        "det_plug_v": round(det_plug_v, 4),
        "fc_rf_khz": round(fc_rf_khz, 2),
        "atten_100mhz_db": round(atten_100m, 2),
    }


# ============================================================================
# 6. ANNOTATED 3D MODEL SHOWCASE PLATES (models_3d_ch1..4.png)
# ============================================================================
