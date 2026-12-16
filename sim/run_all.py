#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Cross-platform ngspice regression runner for RA8P1 e-reader Rev 1.

Discovers ngspice automatically (NGSPICE_BIN env var, PATH, or standard Windows
install paths such as C:\\Spice64\\bin\\ngspice_con.exe), executes registered
SPICE verification benches in batch mode, stores netlists/logs under sim/out/,
validates explicit numerical pass criteria, and writes sim/out/results.json.

All downstream Phase 1-4 SPICE studies (wet-port OVP/inhibit, 2S power-button
sequencing, TPS651851 HV rail startup/discharge, microSD power cycle, DAC I/V
noise/stability, and headphone amp stability/SOA/DC-fault relay) register as
named test functions in TESTS below.

Usage:
    python sim/run_all.py              # Run all registered tests
    python sim/run_all.py --list       # List registered test names
    python sim/run_all.py lc_filter    # Run specific test(s)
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
from typing import Callable

SIM = Path(__file__).resolve().parent
if str(SIM) not in sys.path:
    sys.path.insert(0, str(SIM))
from bench_phase1_memory import test_microsd_power_cycle  # noqa: E402
from bench_phase2_power import (  # noqa: E402
    test_dual_usbc_bbm_backfeed_reject,
    test_dual_usbc_otg_reverse_block_and_ilim,
    test_dual_usbc_simultaneous_20v_sink_5v_otg,
    test_power_button_and_2s_sequencing,
)
from bench_phase3_peripherals import test_epd_tps651851_hv_and_frontlight  # noqa: E402
from bench_phase4_audio import test_dac_iv_lpf_and_hp_amp_dc_fault  # noqa: E402
OUT = SIM / "out"

WINDOWS_CANDIDATES = (
    Path(r"C:\Spice64\bin\ngspice_con.exe"),
    Path(r"C:\Spice64\bin\ngspice.exe"),
    Path(r"C:\Program Files\Spice64\bin\ngspice_con.exe"),
    Path(r"C:\Program Files\Spice64\bin\ngspice.exe"),
)


def find_ngspice() -> str:
    """Locate a runnable ngspice CLI executable across Windows and POSIX."""
    env_bin = os.environ.get("NGSPICE_BIN")
    if env_bin:
        p = Path(env_bin)
        if p.is_file():
            return str(p)
        resolved = shutil.which(env_bin)
        if resolved:
            return resolved
        raise FileNotFoundError(f"NGSPICE_BIN={env_bin!r} does not exist")

    for name in ("ngspice_con.exe", "ngspice_con", "ngspice.exe", "ngspice"):
        resolved = shutil.which(name)
        if resolved:
            return resolved

    if os.name == "nt":
        for candidate in WINDOWS_CANDIDATES:
            if candidate.is_file():
                return str(candidate)

    raise FileNotFoundError(
        "Could not locate ngspice. Install ngspice (e.g. C:\\Spice64\\bin\\ngspice_con.exe "
        "on Windows) or set NGSPICE_BIN."
    )


def run_spice(ngspice_bin: str, name: str, netlist: str, timeout: int = 120) -> dict[str, float]:
    """Write netlist, invoke ngspice in batch mode, parse scalar measurements."""
    OUT.mkdir(parents=True, exist_ok=True)
    cir_path = OUT / f"{name}.cir"
    log_path = OUT / f"{name}.log"
    cir_path.write_text(netlist.strip() + "\n", encoding="utf-8")

    proc = subprocess.run(
        [ngspice_bin, "-b", str(cir_path)],
        cwd=SIM,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    log_text = proc.stdout + ("\n" + proc.stderr if proc.stderr else "")
    log_path.write_text(log_text, encoding="utf-8")

    lower = log_text.lower()
    if proc.returncode != 0 or "fatal" in lower or "simulation interrupted" in lower:
        raise RuntimeError(
            f"ngspice failed for {name!r} (rc={proc.returncode}); see {log_path}"
        )

    values: dict[str, float] = {}
    for key, val in re.findall(
        r"^\s*([a-z_][a-z0-9_]*)\s*=\s*([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)",
        log_text,
        re.M | re.I,
    ):
        values[key.lower()] = float(val)
    return values


def test_lc_power_filter_smoke(ngspice_bin: str) -> dict[str, object]:
    """Self-test LC power-rail filter: AC switching attenuation and damped step settling."""
    ac_netlist = """* Rev 1 LC power-filter AC smoke benchmark (3.3 V @ 1 A nominal load)
VIN in 0 dc 0 ac 1
L1 in mid 2.2u
RL1 mid filt 50m
C1 filt c1e 22u
RC1 c1e 0 5m
C2 filt c2e 47u
RC2 c2e 0 0.47
RLOAD filt 0 3.3
.control
ac dec 50 100 10meg
meas ac gain_100hz find vdb(filt) at=100
meas ac peak_db max vdb(filt)
meas ac atten_1p5mhz find vdb(filt) at=1.5meg
meas ac atten_2p2mhz find vdb(filt) at=2.2meg
.endc
.end
"""
    ac_vals = run_spice(ngspice_bin, "smoke_lc_filter_ac", ac_netlist)

    tran_netlist = """* Rev 1 LC power-filter transient soft-start step (0 -> 3.3 V in 100 us)
VIN in 0 pwl(0 0 100u 3.3 5m 3.3)
L1 in mid 2.2u
RL1 mid filt 50m
C1 filt c1e 22u
RC1 c1e 0 5m
C2 filt c2e 47u
RC2 c2e 0 0.47
RLOAD filt 0 3.3
.control
tran 2u 5m 0 2u
meas tran vout_max max v(filt)
meas tran vout_settled find v(filt) at=4.9m
.endc
.end
"""
    tran_vals = run_spice(ngspice_bin, "smoke_lc_filter_tran", tran_netlist)

    gain_100hz = ac_vals["gain_100hz"]
    peak_db = ac_vals["peak_db"]
    atten_1p5mhz = ac_vals["atten_1p5mhz"]
    atten_2p2mhz = ac_vals["atten_2p2mhz"]
    vout_max = tran_vals["vout_max"]
    vout_settled = tran_vals["vout_settled"]

    assert gain_100hz > -0.5, f"Unexpected DC passband loss: {gain_100hz} dB"
    assert peak_db < 3.0, f"LC filter resonance underdamped: {peak_db} dB"
    assert atten_1p5mhz < -30.0, f"Insufficient 1.5 MHz attenuation: {atten_1p5mhz} dB"
    assert atten_2p2mhz < -35.0, f"Insufficient 2.2 MHz attenuation: {atten_2p2mhz} dB"
    assert 3.20 <= vout_settled <= 3.35, f"Settled voltage out of range: {vout_settled} V"
    assert vout_max <= 3.50, f"Excessive step overshoot: {vout_max} V"

    return {
        "pass": True,
        "ac_gain_100hz_db": gain_100hz,
        "ac_peak_db": peak_db,
        "ac_atten_1p5mhz_db": atten_1p5mhz,
        "ac_atten_2p2mhz_db": atten_2p2mhz,
        "tran_vout_max_v": vout_max,
        "tran_vout_settled_v": vout_settled,
    }


def test_rc_inrush_smoke(ngspice_bin: str) -> dict[str, object]:
    """Self-test RC soft-charge / wet-port precharge transient at 2S max VSYS (8.4 V)."""
    netlist = """* Rev 1 RC precharge / inrush smoke check at 2S VSYS = 8.4 V
VSYS vsys 0 pwl(0 0 1u 8.4 1m 8.4)
RSER vsys vout 10
CLOAD vout 0 10u
RBLEED vout 0 10k
.control
tran 1u 1m 0 1u
let iin = -i(VSYS)
meas tran i_inrush_pk max iin
meas tran vout_900u find v(vout) at=900u
.endc
.end
"""
    vals = run_spice(ngspice_bin, "smoke_rc_inrush", netlist)
    i_pk = vals["i_inrush_pk"]
    v_end = vals["vout_900u"]

    assert 0.70 <= i_pk <= 0.86, f"Inrush peak outside expected 10 ohm bound: {i_pk} A"
    assert v_end >= 8.30, f"RC node did not settle near 8.4 V: {v_end} V"

    return {
        "pass": True,
        "vsys_v": 8.4,
        "i_inrush_peak_a": i_pk,
        "vout_900us_v": v_end,
    }


def test_uvlo_divider_bias_audit(ngspice_bin: str) -> dict[str, object]:
    """Compare old 1.47 MOhm / 100 kOhm vs fixed 154 kOhm / 10 kOhm VSYS UVLO under bias + PCB leakage."""
    netlist = """* Rev 1 2S VSYS UVLO divider bias-current & PCB surface-leakage audit
* Sweeps VSYS 5.5 V -> 7.0 V to find exact trip crossing for old vs fixed dividers.
* Worst-case downward-trip shift: I_SENSE = -25 nA (out of pin) + 50 MOhm PCB flux path across R_top.
VSYS vsys 0 dc 6.0

* Old 1.47 MOhm / 100 kOhm (TPS3808G01 Vref_fall = 0.405*0.985 = 0.3989 V)
RTOP_OLD vsys sense_old 1.47meg
RBOT_OLD sense_old 0 100k
RFLUX_OLD vsys sense_old 50meg
IBIAS_OLD 0 sense_old dc 25n

* Ideal old (zero leakage)
RTOP_OLD0 vsys sense_old0 1.47meg
RBOT_OLD0 sense_old0 0 100k

* Fixed 154 kOhm / 10 kOhm (TPS3700DDCR Vref_fall_typ = 0.3945 V)
RTOP_NEW vsys sense_new 154k
RBOT_NEW sense_new 0 10k
RFLUX_NEW vsys sense_new 50meg
IBIAS_NEW 0 sense_new dc 25n

* Ideal fixed (zero leakage)
RTOP_NEW0 vsys sense_new0 154k
RBOT_NEW0 sense_new0 0 10k
.control
dc VSYS 5.5 7.0 1m
meas dc vtrip_old_ideal find v(vsys) when v(sense_old0)=0.3989
meas dc vtrip_old_leak find v(vsys) when v(sense_old)=0.3989
meas dc vtrip_new_ideal find v(vsys) when v(sense_new0)=0.3945
meas dc vtrip_new_leak find v(vsys) when v(sense_new)=0.3945
.endc
.end
"""
    vals = run_spice(ngspice_bin, "uvlo_divider_bias_audit", netlist)
    v_old0 = vals["vtrip_old_ideal"]
    v_old_leak = vals["vtrip_old_leak"]
    v_new0 = vals["vtrip_new_ideal"]
    v_new_leak = vals["vtrip_new_leak"]
    shift_old = v_old_leak - v_old0
    shift_new = v_new_leak - v_new0

    assert abs(shift_old) > 0.15, f"Expected old 1.47M divider shift >0.15 V, got {shift_old} V"
    assert abs(shift_new) < 0.03, f"Fixed 154k divider shift too large: {shift_new} V"
    assert v_new_leak > 6.20, f"Fixed 154k divider leaky trip too low: {v_new_leak} V"

    return {
        "pass": True,
        "old_1m47_ideal_trip_v": v_old0,
        "old_1m47_leaky_trip_v": v_old_leak,
        "old_1m47_shift_v": shift_old,
        "fixed_154k_ideal_trip_v": v_new0,
        "fixed_154k_leaky_trip_v": v_new_leak,
        "fixed_154k_shift_v": shift_new,
    }


def test_wetport_ovp_and_sbu_detect(ngspice_bin: str) -> dict[str, object]:
    """Verify TPS25751 SBU liquid-detection divider margin & back-to-back SiS412DN inhibit."""
    netlist = """* Rev 1 Wet-port SBU moisture divider (100k PU to 3.3V, 1M PD to GND) + SiS412DN inhibit
* Case 1: Dry port (100 Meg insulation) -> SBU ~ 3.00 V
* Case 2: Wet port (20 kohm conductive water to GND) -> SBU < 0.60 V
VLDO ldo3v3 0 dc 3.3
RPU_DRY ldo3v3 sbu_dry 100k
RPD_DRY sbu_dry 0 1meg
RLEAK_DRY sbu_dry 0 100meg

RPU_WET ldo3v3 sbu_wet 100k
RPD_WET sbu_wet 0 1meg
RWATER sbu_wet 0 20k

* Back-to-back SiS412DN VBUS path (2x 13.5 mOhm when ON, 10 Meg when inhibited)
VBUS vbus_in 0 pwl(0 20.0 1m 20.0 1.01m 20.0 3m 20.0)
* Time-controlled switch resistance: ON (27 mOhm) for t<1ms, OFF (10 Meg) for t>=1ms
S_OVP vbus_in vbus_prot ctrl 0 SW_FET
VCTRL ctrl 0 pwl(0 5 1m 5 1.01m 0 3m 0)
.model SW_FET sw(ron=27m roff=10meg vt=2.5 vh=0.2)
CBUS vbus_prot 0 10u
RLOAD vbus_prot 0 20
.control
op
let v_sbu_dry = v(sbu_dry)
let v_sbu_wet = v(sbu_wet)
print v_sbu_dry v_sbu_wet
tran 5u 3m 0 5u
meas tran vbus_on find v(vbus_prot) at=0.8m
meas tran vbus_inhibit find v(vbus_prot) at=2.8m
.endc
.end
"""
    vals = run_spice(ngspice_bin, "wetport_ovp_and_sbu_detect", netlist)
    v_sbu_dry = vals["v_sbu_dry"]
    v_sbu_wet = vals["v_sbu_wet"]
    vbus_on = vals["vbus_on"]
    vbus_inhibit = vals["vbus_inhibit"]

    assert v_sbu_dry >= 2.90, f"Dry SBU voltage too low: {v_sbu_dry} V"
    assert v_sbu_wet <= 0.60, f"Wet SBU voltage did not drop enough: {v_sbu_wet} V"
    assert vbus_on >= 19.90, f"Dry VBUS path drop excessive: {vbus_on} V"
    assert vbus_inhibit <= 0.05, f"Inhibited VBUS failed to collapse: {vbus_inhibit} V"

    return {
        "pass": True,
        "v_sbu_dry_v": v_sbu_dry,
        "v_sbu_wet_20k_v": v_sbu_wet,
        "vbus_20v_pass_v": vbus_on,
        "vbus_inhibit_v": vbus_inhibit,
    }


def test_handheld_thermal_rc_transient(ngspice_bin: str) -> dict[str, object]:
    """Verify 4.8 K/W handheld enclosure RC thermal transient: uncapped 0 dBFS sine vs music + foldback."""
    netlist = """* Rev 1 6-inch handheld enclosure thermal RC network (R_theta_ca = 4.8 K/W, C_th = 100 J/K, Tamb = 35 C)
* Thermal-electrical analogy: 1 A = 1 W heat, 1 V = 1 C temperature, R = 4.8 Ohm, C = 100 F (tau = 480 s)
VAMB amb 0 dc 35.0

* Case A: Uncapped continuous 0 dBFS sine @ 1.5 W/ch 32 ohm (±8.5V, Pheat = 7.44 W) -> exceeds 55 C!
IP_SINE 0 t_sine dc 7.44
RTH_SINE t_sine amb 4.8
CTH_SINE t_sine 0 100 ic=35.0

* Case B: Real 12 dB crest-factor music @ 1.5 W/ch peak 32 ohm (Pheat = 4.15 W) -> stays <= 55 C!
IP_MUSIC 0 t_music dc 4.15
RTH_MUSIC t_music amb 4.8
CTH_MUSIC t_music 0 100 ic=35.0

* Case C: Continuous 0 dBFS sine with thermal foldback at t=300s (7.44 W -> ±5V 3.10 W) -> recovers < 55 C!
IP_FB 0 t_fb pwl(0 7.44 300 7.44 301 3.10 3000 3.10)
RTH_FB t_fb amb 4.8
CTH_FB t_fb 0 100 ic=35.0
.control
tran 5 3000 0 5 uic
meas tran t_sine_ss find v(t_sine) at=2990
meas tran t_music_ss find v(t_music) at=2990
meas tran t_fb_peak max v(t_fb)
meas tran t_fb_ss find v(t_fb) at=2990
.endc
.end
"""
    vals = run_spice(ngspice_bin, "handheld_thermal_rc_transient", netlist)
    t_sine_ss = vals["t_sine_ss"]
    t_music_ss = vals["t_music_ss"]
    t_fb_peak = vals["t_fb_peak"]
    t_fb_ss = vals["t_fb_ss"]

    assert t_sine_ss > 65.0, f"Uncapped sine should exceed 65 C at 4.8 K/W, got {t_sine_ss} C"
    assert t_music_ss <= 55.0, f"12 dB music steady-state exceeded 55 C: {t_music_ss} C"
    assert t_fb_peak <= 55.0, f"Foldback peak exceeded 55 C: {t_fb_peak} C"
    assert t_fb_ss <= 51.0, f"Foldback steady-state too high: {t_fb_ss} C"

    return {
        "pass": True,
        "r_theta_ca_k_per_w": 4.8,
        "t_amb_c": 35.0,
        "t_sine_uncapped_ss_c": t_sine_ss,
        "t_music_12db_ss_c": t_music_ss,
        "t_foldback_peak_c": t_fb_peak,
        "t_foldback_ss_c": t_fb_ss,
    }


def test_mcu_reset_and_lt3042_startup(ngspice_bin: str) -> dict[str, object]:
    """Phase 1.1: Verify TPS389001 reset delay + brownout trip and LT3042 MIPI 1.8V startup."""
    rst_netlist = """* TPS389001DSET Reset Supervisor (U2): R67=33k, R74=20k, C95=10nF, R1=10k
.model m_comp sw(vt=1.1535 vh=0.0035 ron=1 roff=1e9)
.model m_dis sw(vt=0.5 vh=0.1 ron=20 roff=1e9)
.model m_clamp d(is=1e-14 n=1 rs=10)

V3V3 v3v3 0 pwl(0 0 2m 3.3 25m 3.3 28m 2.8 32m 2.8)
VREF1 vref1 0 dc 1.0
VCLAMP vclamp 0 dc 1.0

R67 v3v3 sense 33k
R74 sense 0 20k

* Comparator output comp_raw = 1 when V(sense) < V_IT, 0 when V(sense) > V_IT
R_PU vref1 comp_raw 10k
S_COMP comp_raw 0 sense 0 m_comp

* CT capacitor C95=10nF charged at 1.12uA when sense OK, discharged when comp_raw=1
B_CT_CHG 0 ct i = (1 - v(comp_raw)) * 1.12u
C95 ct 0 10n ic=0
S_CT_DIS ct 0 comp_raw 0 m_dis
D_CLAMP ct vclamp m_clamp

* Open-drain MCU_RESET_N with R1=10k pull-up to +3V3_MCU; low until comp_raw<0.5 and V(ct)>=1.23V
R1 v3v3 mcu_reset_n 10k
S_RST1 mcu_reset_n 0 comp_raw 0 m_dis
B_CT_LOW ct_low 0 v = 0.5 * (1 + tanh(500 * (1.23 - v(ct))))
S_RST2 mcu_reset_n 0 ct_low 0 m_dis

.control
tran 20u 32m 0 20u uic
meas tran t_v3v3_rise when v(v3v3)=3.066 rise=1
meas tran t_rst_rel when v(mcu_reset_n)=2.0 rise=1
meas tran v_rst_fall when v(mcu_reset_n)=1.65 fall=1
meas tran v3v3_at_fall find v(v3v3) at=v_rst_fall
meas tran v3v3_settled find v(v3v3) at=24m
.endc
.end
"""
    rst_vals = run_spice(ngspice_bin, "mcu_reset_supervisor", rst_netlist)
    t_delay_ms = (rst_vals["t_rst_rel"] - rst_vals["t_v3v3_rise"]) * 1e3
    v3v3_fall = rst_vals["v3v3_at_fall"]

    assert 8.0 <= t_delay_ms <= 15.0, f"TPS389001 reset delay out of range: {t_delay_ms:.3f} ms"
    assert 3.00 < v3v3_fall <= 3.12, f"TPS389001 brownout fall trip out of spec: {v3v3_fall:.4f} V"

    ldo_netlist = """* LT3042IMSE#PBF MIPI 1.8V LDO (U23): R95=18k, C110=100nF C0G, R94=1k, C109=22uF
V3V3 v3v3 0 pwl(0 0 200u 3.3 25m 3.3)
B_ISET 0 vset i = 100u * 0.5 * (1 + tanh(20 * (v(v3v3) - 1.0)))
R95 vset 0 18k
C110 vset 0 100n ic=0

* Unity-gain output buffer enabled when VIN >= 1.5V, R_out=20 mOhm
B_OUT ldo_drv 0 v = v(vset) * 0.5 * (1 + tanh(20 * (v(v3v3) - 1.4)))
R_OUT ldo_drv v1v8 20m
R94 v1v8 0 1k
C109 v1v8 c109e 22u ic=0
R_ESR c109e 0 5m

* Dynamic CSI MIPI branch load step (2 mA idle -> 20 mA active burst at 15 ms)
I_MIPI v1v8 0 pulse(2m 20m 15m 10u 10u 3m 20m)

.control
tran 10u 25m 0 10u uic
meas tran vout_ss find v(v1v8) at=14.9m
meas tran vout_max max v(v1v8)
meas tran vout_step_min min v(v1v8) from=14.9m to=20m
meas tran trise_10_90 trig v(v1v8) val=0.18 rise=1 targ v(v1v8) val=1.62 rise=1
.endc
.end
"""
    ldo_vals = run_spice(ngspice_bin, "lt3042_mipi_startup", ldo_netlist)
    vout_ss = ldo_vals["vout_ss"]
    vout_max = ldo_vals["vout_max"]
    vout_step_min = ldo_vals["vout_step_min"]
    trise_ms = ldo_vals["trise_10_90"] * 1e3

    assert 1.77 <= vout_ss <= 1.83, f"LT3042 steady Vout out of target: {vout_ss:.4f} V"
    assert vout_max <= 1.85, f"LT3042 startup overshoot exceeded 1.85 V: {vout_max:.4f} V"
    assert vout_step_min >= 1.75, f"LT3042 load-step droop below 1.75 V: {vout_step_min:.4f} V"
    assert trise_ms >= 1.0, f"LT3042 10-90% rise time too fast (< 1 ms): {trise_ms:.3f} ms"

    return {
        "pass": True,
        "tps389001_reset_delay_ms": round(t_delay_ms, 3),
        "tps389001_fall_trip_v": round(v3v3_fall, 4),
        "lt3042_vout_ss_v": round(vout_ss, 4),
        "lt3042_vout_max_v": round(vout_max, 4),
        "lt3042_vout_step_min_v": round(vout_step_min, 4),
        "lt3042_trise_10_90_ms": round(trise_ms, 3),
    }


TESTS: dict[str, Callable[[str], dict[str, object]]] = {
    "lc_power_filter_smoke": test_lc_power_filter_smoke,
    "rc_inrush_smoke": test_rc_inrush_smoke,
    "uvlo_divider_bias_audit": test_uvlo_divider_bias_audit,
    "wetport_ovp_and_sbu_detect": test_wetport_ovp_and_sbu_detect,
    "handheld_thermal_rc_transient": test_handheld_thermal_rc_transient,
    "mcu_reset_and_lt3042_startup": test_mcu_reset_and_lt3042_startup,
    "microsd_power_cycle": test_microsd_power_cycle,
    "power_button_and_2s_sequencing": test_power_button_and_2s_sequencing,
    "epd_tps651851_hv_and_frontlight": test_epd_tps651851_hv_and_frontlight,
    "dac_iv_lpf_and_hp_amp_dc_fault": test_dac_iv_lpf_and_hp_amp_dc_fault,
    "dual_usbc_bbm_backfeed_reject": test_dual_usbc_bbm_backfeed_reject,
    "dual_usbc_otg_reverse_block_and_ilim": test_dual_usbc_otg_reverse_block_and_ilim,
    "dual_usbc_simultaneous_20v_sink_5v_otg": test_dual_usbc_simultaneous_20v_sink_5v_otg,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tests", nargs="*", help="Optional subset of test names to run")
    parser.add_argument("--list", action="store_true", help="List registered tests and exit")
    args = parser.parse_args(argv)

    if args.list:
        for name in TESTS:
            print(name)
        return 0

    selected = args.tests or list(TESTS.keys())
    unknown = [t for t in selected if t not in TESTS]
    if unknown:
        print(f"ERROR: Unknown SPICE test(s): {', '.join(unknown)}", file=sys.stderr)
        print(f"Available: {', '.join(TESTS.keys())}", file=sys.stderr)
        return 2

    ngspice_bin = find_ngspice()
    print(f"Using ngspice: {ngspice_bin}")

    results: dict[str, object] = {
        "ngspice_bin": ngspice_bin,
        "tests": {},
    }
    for name in selected:
        print(f"Running SPICE test: {name} ...", flush=True)
        res = TESTS[name](ngspice_bin)
        if isinstance(res, dict) and res.get("pass") is False:
            raise RuntimeError(f"SPICE test {name!r} failed: {res.get('failed_checks', res)}")
        results["tests"][name] = res
        print(f"  PASS: {json.dumps(res)}")

    OUT.mkdir(parents=True, exist_ok=True)
    out_name = "results.json" if not args.tests else f"results_{'_'.join(selected)}.json"
    out_file = OUT / out_name
    out_file.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_file}")
    print("ALL SPICE REGRESSION TESTS PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
