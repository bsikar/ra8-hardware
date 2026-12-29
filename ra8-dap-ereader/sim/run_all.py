#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Cross-platform ngspice regression runner & 300-DPI IEEE waveform plotter for RA8P1 e-reader Rev 1.

Discovers ngspice automatically (NGSPICE_BIN env var, PATH, or standard Windows
install paths such as C:\\Spice64\\bin\\ngspice_con.exe), executes all 14 registered
SPICE verification benches in batch mode, stores netlists/logs/waveforms under sim/out/,
validates explicit numerical pass criteria, writes sim/out/results.json, and renders
300-DPI IEEE-style waveform PNG plots into docs/chip_verification_manual/assets/sim_plots/
with index.json.

Usage:
    python sim/run_all.py              # Run all 14 registered benches + export 300-DPI plots
    python sim/run_all.py --no-plots   # Run benches only (skip PNG rendering)
    python sim/run_all.py --list           # List registered test names
    python sim/run_all.py --check-parity   # Verify SPICE R/C/L values match KiCad netlist/schematics (no ngspice needed)
    python sim/run_all.py lc_filter    # Run specific test(s)
"""

from __future__ import annotations

import argparse
import ast
import json
import math
import xml.etree.ElementTree as ET
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable

SIM = Path(__file__).resolve().parent
REPO_ROOT = SIM.parent
if str(SIM) not in sys.path:
    sys.path.insert(0, str(SIM))
from bench_memory import test_microsd_power_cycle  # noqa: E402
from bench_power import (  # noqa: E402
    test_bq25798_and_s8252_2s_protection,
    test_dual_usbc_bbm_backfeed_reject,
    test_dual_usbc_otg_reverse_block_and_ilim,
    test_dual_usbc_simultaneous_20v_sink_5v_otg,
    test_power_button_and_2s_sequencing,
)
from bench_peripherals import test_epd_tps651851_hv_and_frontlight  # noqa: E402
from bench_audio import test_dac_iv_lpf_and_hp_amp_dc_fault  # noqa: E402

OUT = SIM / "out"
PLOT_DIR = REPO_ROOT / "docs" / "chip_verification_manual" / "assets" / "sim_plots"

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
quit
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
quit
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
quit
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
quit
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
VLDO ldo3v3 0 dc 3.3
RPU_DRY ldo3v3 sbu_dry 100k
RPD_DRY sbu_dry 0 1meg
RLEAK_DRY sbu_dry 0 100meg

RPU_WET ldo3v3 sbu_wet 100k
RPD_WET sbu_wet 0 1meg
RWATER sbu_wet 0 20k

VBUS vbus_in 0 pwl(0 20.0 1m 20.0 1.01m 20.0 3m 20.0)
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
quit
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
VAMB amb 0 dc 35.0

* Case A: Uncapped continuous 0 dBFS sine @ 1.5 W/ch 32 ohm (+/-8.5V, Pheat = 7.44 W) -> exceeds 55 C!
IP_SINE 0 t_sine dc 7.44
RTH_SINE t_sine amb 4.8
CTH_SINE t_sine 0 100 ic=35.0

* Case B: Real 12 dB crest-factor music @ 1.5 W/ch peak 32 ohm (Pheat = 4.15 W) -> stays <= 55 C!
IP_MUSIC 0 t_music dc 4.15
RTH_MUSIC t_music amb 4.8
CTH_MUSIC t_music 0 100 ic=35.0

* Case C: Continuous 0 dBFS sine with thermal foldback at t=300s (7.44 W -> +/-5V 3.10 W) -> recovers < 55 C!
IP_FB 0 t_fb pwl(0 7.44 300 7.44 301 3.10 3000 3.10)
RTH_FB t_fb amb 4.8
CTH_FB t_fb 0 100 ic=35.0
.control
tran 5 3000 0 5 uic
meas tran t_sine_ss find v(t_sine) at=2990
meas tran t_music_ss find v(t_music) at=2990
meas tran t_fb_peak max v(t_fb)
meas tran t_fb_ss find v(t_fb) at=2990
set wr_singlescale
set wr_vecnames
wrdata out/handheld_thermal_rc_transient.dat v(t_sine) v(t_music) v(t_fb)
quit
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
    """MCU Core: Verify TPS389001 reset delay + brownout trip and LT3042 MIPI 1.8V startup."""
    rst_netlist = """* TPS389001DSET Reset Supervisor (U2): R67=33k, R74=20k, C95=10nF, R1=10k
.model m_comp sw(vt=1.1535 vh=0.0035 ron=1 roff=1e9)
.model m_dis sw(vt=0.5 vh=0.1 ron=20 roff=1e9)
.model m_clamp d(is=1e-14 n=1 rs=10)

V3V3 v3v3 0 pwl(0 0 2m 3.3 25m 3.3 28m 2.8 32m 2.8)
VREF1 vref1 0 dc 1.0
VCLAMP vclamp 0 dc 1.0

R67 v3v3 sense 33k
R74 sense 0 20k

R_PU vref1 comp_raw 10k
S_COMP comp_raw 0 sense 0 m_comp

B_CT_CHG 0 ct i = (1 - v(comp_raw)) * 1.12u
C95 ct 0 10n ic=0
S_CT_DIS ct 0 comp_raw 0 m_dis
D_CLAMP ct vclamp m_clamp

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
set wr_singlescale
set wr_vecnames
wrdata out/mcu_reset_supervisor.dat v(v3v3) v(mcu_reset_n) v(ct)
quit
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

B_OUT ldo_drv 0 v = v(vset) * 0.5 * (1 + tanh(20 * (v(v3v3) - 1.4)))
R_OUT ldo_drv v1v8 20m
R94 v1v8 0 1k
C109 v1v8 c109e 22u ic=0
R_ESR c109e 0 5m

I_MIPI v1v8 0 pulse(2m 20m 15m 10u 10u 3m 20m)

.control
tran 10u 25m 0 10u uic
meas tran vout_ss find v(v1v8) at=14.9m
meas tran vout_max max v(v1v8)
meas tran vout_step_min min v(v1v8) from=14.9m to=20m
meas tran trise_10_90 trig v(v1v8) val=0.18 rise=1 targ v(v1v8) val=1.62 rise=1
set wr_singlescale
set wr_vecnames
wrdata out/lt3042_mipi_startup.dat v(v3v3) v(v1v8) v(vset)
quit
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
    "bq25798_and_s8252_2s_protection": test_bq25798_and_s8252_2s_protection,
    "epd_tps651851_hv_and_frontlight": test_epd_tps651851_hv_and_frontlight,
    "dac_iv_lpf_and_hp_amp_dc_fault": test_dac_iv_lpf_and_hp_amp_dc_fault,
    "dual_usbc_bbm_backfeed_reject": test_dual_usbc_bbm_backfeed_reject,
    "dual_usbc_otg_reverse_block_and_ilim": test_dual_usbc_otg_reverse_block_and_ilim,
    "dual_usbc_simultaneous_20v_sink_5v_otg": test_dual_usbc_simultaneous_20v_sink_5v_otg,
}


# =============================================================================
# 300-DPI IEEE-Style Waveform Plotter (driven 100% by live Ngspice wrdata)
# =============================================================================
def _load_dat(name: str):
    import numpy as np

    path = OUT / f"{name}.dat"
    data = np.loadtxt(path, skiprows=1)
    if data.ndim == 1:
        data = data[None, :]
    return data


def _decimate_envelope(x, ys, max_pts: int = 3500):
    """Min-max envelope preserving decimation for dense switching waveforms."""
    import numpy as np

    n = len(x)
    if n <= max_pts:
        return x, ys
    bins = max_pts // 2
    edges = np.linspace(0, n, bins + 1, dtype=int)
    idx_list = []
    for i in range(bins):
        lo, hi = edges[i], edges[i + 1]
        if hi <= lo:
            continue
        # pick min and max of first y trace inside bin to preserve ripple peaks
        seg = ys[0][lo:hi]
        i_min = lo + int(np.argmin(seg))
        i_max = lo + int(np.argmax(seg))
        if i_min <= i_max:
            idx_list.extend([i_min, i_max])
        else:
            idx_list.extend([i_max, i_min])
    idx = np.array(idx_list, dtype=int)
    return x[idx], [y[idx] for y in ys]


def export_ieee_plots(results: dict[str, object]) -> dict[str, object]:
    """Render 11 publication-grade 300-DPI IEEE-style PNG waveform plots + index.json."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    PLOT_DIR.mkdir(parents=True, exist_ok=True)

    # Print-safe IEEE color palette aligned with docs/chip_verification_manual/template.typ
    NAVY = "#111827"
    SLATE = "#1E3A5F"
    BLUE = "#2563EB"
    EMERALD = "#059669"
    AMBER = "#D97706"
    CRIMSON = "#DC2626"
    VIOLET = "#7C3AED"
    TEAL = "#0D9488"
    MUTED = "#4B5563"
    GRID = "#CBD5E1"

    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 8.0,
            "axes.titlesize": 8.2,
            "axes.titleweight": "bold",
            "axes.labelsize": 8.0,
            "axes.edgecolor": "#94A3B8",
            "axes.linewidth": 0.75,
            "axes.labelcolor": NAVY,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "xtick.labelsize": 7.5,
            "ytick.labelsize": 7.5,
            "legend.fontsize": 7.2,
            "legend.framealpha": 0.94,
            "legend.edgecolor": GRID,
            "figure.facecolor": "#FFFFFF",
            "axes.facecolor": "#FFFFFF",
            "savefig.facecolor": "#FFFFFF",
            "savefig.dpi": 300,
        }
    )

    def _style_ax(ax, title: str, ylabel: str, xlabel: str | None = None):
        ax.set_title(title, loc="left", color=NAVY, pad=5)
        ax.set_ylabel(ylabel, color=NAVY)
        if xlabel:
            ax.set_xlabel(xlabel, color=NAVY)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(True, which="major", linestyle="--", linewidth=0.55, color=GRID, alpha=0.75)

    def _badge(ax, text: str, x: float = 0.985, y: float = 0.93, ha: str = "right", va: str = "top"):
        ax.text(
            x,
            y,
            text,
            transform=ax.transAxes,
            ha=ha,
            va=va,
            fontsize=7.0,
            color=SLATE,
            family="DejaVu Sans",
            bbox=dict(boxstyle="round,pad=0.32", facecolor="#F8FAFC", edgecolor=GRID, linewidth=0.7),
        )

    def _save(fig, plot_id: str):
        out_path = PLOT_DIR / f"{plot_id}.png"
        fig.tight_layout(rect=(0, 0, 1, 0.945), h_pad=1.05)
        fig.savefig(out_path, dpi=300)
        plt.close(fig)
        return out_path

    tests = results["tests"]  # type: ignore[index]
    manifest_plots: list[dict[str, object]] = []

    def _record(
        plot_id: str,
        bench: str,
        subsystem: str,
        components: list[str],
        title: str,
        caption: str,
        metrics: dict[str, object],
    ):
        manifest_plots.append(
            {
                "id": plot_id,
                "filename": f"{plot_id}.png",
                "file": f"assets/sim_plots/{plot_id}.png",
                "bench": bench,
                "subsystem": subsystem,
                "components": components,
                "title": title,
                "caption": caption,
                "status": "PASS",
                "dpi": 300,
                "key_metrics": metrics,
            }
        )

    # --- 1. Power Sequencing, C281=100uF Hold-Up, & TPS3700 UVLO Hysteresis ---
    d = _load_dat("bench_p2_sequencing")
    t_ms = d[:, 0] * 1e3
    vsys, vaon, vhold, vpb, ven, vmcu = d[:, 1], d[:, 2], d[:, 3], d[:, 4], d[:, 5], d[:, 6]
    m_seq = tests["power_button_and_2s_sequencing"]["sequencing"]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.2, 4.7), sharex=True)
    fig.suptitle("2S Power Sequencing, C281=100 uF LM66100 RCB Hold-Up & TPS3700 UVLO", fontsize=9.8, fontweight="bold", color=NAVY)
    ax1.plot(t_ms, vsys, color=SLATE, lw=1.45, label="VSYS (2S Pack)")
    ax1.plot(t_ms, vaon, color=BLUE, lw=1.25, label="+3V3_AON (TPS7A1633)")
    ax1.plot(t_ms, vhold, color=EMERALD, lw=1.35, ls="--", label="+3V3_AON_HOLD (C281=100uF, LM66100)")
    ax1.axhline(6.56, color=AMBER, lw=0.8, ls=":", label="TPS3700 Rise (6.56V) / Fall (6.47V)")
    ax1.axhline(6.47, color=CRIMSON, lw=0.8, ls=":")
    _style_ax(ax1, "(a) Primary VSYS Rail, Always-On Hold-Up & UVLO Window", "Voltage (V)")
    ax1.set_ylim(-0.3, 8.3)
    ax1.legend(loc="lower left", ncol=2)
    _badge(
        ax1,
        f"UVLO Rise: {m_seq['v_vsys_uvlo_rise']:.2f} V | Fall: {m_seq['v_vsys_at_trip']:.2f} V\n"
        f"Hyst: {m_seq['uvlo_hyst_v']*1e3:.0f} mV | RCB Hold @ 158ms: {m_seq['v_hold_rcb_holdup']:.2f} V",
    )

    ax2.plot(t_ms, vpb, color=MUTED, lw=1.0, ls=":", label="POWER_SW_PB_N")
    ax2.plot(t_ms, ven, color=BLUE, lw=1.4, label="MAIN_PWR_EN (Open-Drain)")
    ax2.plot(t_ms, vmcu, color=EMERALD, lw=1.45, label="+3V3_MCU (TPS62933 + Active Discharge)")
    _style_ax(ax2, "(b) Pushbutton Latch, Open-Drain Enable & Active Discharge on UVLO Trip", "Voltage (V)", "Time (ms)")
    ax2.set_ylim(-0.2, 3.85)
    ax2.legend(loc="upper right")
    _badge(
        ax2,
        f"MAIN_PWR_EN ON: {m_seq['v_en_on']:.2f} V | +3V3_MCU: {m_seq['v_mcu_on']:.2f} V\n"
        f"Pre-PB Max: {m_seq['v_en_pre_pb']*1e3:.1f} mV | Post-UVLO: {m_seq['v_mcu_after_uvlo']:.1e} V",
        x=0.015,
        y=0.93,
        ha="left",
    )
    _save(fig, "sim_power_sequencing_uvlo")
    _record(
        "sim_power_sequencing_uvlo",
        "power_button_and_2s_sequencing",
        "Power & 2S Sequencing",
        ["U220", "U230", "U231", "U232", "U233", "U221", "Q221", "C281", "R288", "R289", "R290"],
        "2S Sequencing, C281=100 uF LM66100 RCB Hold-Up & TPS3700 UVLO",
        "Live Ngspice transient verifying R288=100R/C281=100uF hold-up, TPS3700 6.57V/6.47V UVLO hysteresis, open-drain MAIN_PWR_EN, and Q221/R276 active discharge.",
        {
            "v_hold_nom_v": round(m_seq["v_hold_nom"], 3),
            "uvlo_rise_v": round(m_seq["v_vsys_uvlo_rise"], 3),
            "uvlo_fall_v": round(m_seq["v_vsys_at_trip"], 3),
            "uvlo_hyst_mv": round(m_seq["uvlo_hyst_v"] * 1e3, 1),
            "rcb_holdup_v": round(m_seq["v_hold_rcb_holdup"], 3),
        },
    )

    # --- 2. Dual USB-C Back-to-Back Body Diode BBM & Wet-Port Vgs Clamp ---
    d_bbm = _load_dat("bench_dual_usbc_bbm")
    d_wet = _load_dat("bench_p2_wetport")
    m_bbm = tests["dual_usbc_bbm_backfeed_reject"]
    m_wet = tests["power_button_and_2s_sequencing"]["wetport_and_clamp"]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.2, 4.7))
    fig.suptitle("Dual USB-C Back-to-Back SiS412DN Body-Diode BBM & Wet-Port High-Side Clamp", fontsize=9.8, fontweight="bold", color=NAVY)
    tb = d_bbm[:, 0] * 1e3
    ax1.plot(tb, d_bbm[:, 1], color=BLUE, lw=1.3, label="VBUS_A (20V -> 0V)")
    ax1.plot(tb, d_bbm[:, 2], color=AMBER, lw=1.3, label="VBUS_B (5V -> 20V)")
    ax1.plot(tb, d_bbm[:, 3], color=SLATE, lw=1.55, ls="--", label="VBUS_PROT (Loaded 20R)")
    ax1.plot(tb, d_bbm[:, 4], color=EMERALD, lw=1.1, label="Vgs Q200 (Port A)")
    ax1.plot(tb, d_bbm[:, 5], color=VIOLET, lw=1.1, label="Vgs Q200B (Port B)")
    _style_ax(ax1, "(a) Dual-Port Break-Before-Make Handover (Real Q200+Q201 / Q200B+Q201B Body Diodes)", "Voltage (V)", "Time (ms)")
    ax1.set_ylim(-1.2, 23.0)
    ax1.legend(loc="center right", ncol=2)
    _badge(
        ax1,
        f"BBM Overlap: {m_bbm['vgs_bbm_overlap']:.2f} V (<0.8V)\n"
        f"Backfeed Ph1/Ph2: {abs(m_bbm['i_backfeed_b_ph1'])*1e9:.1f} nA / {abs(m_bbm['i_backfeed_a_ph2'])*1e6:.2f} uA",
        x=0.015,
        y=0.93,
        ha="left",
    )

    tw = d_wet[:, 0] * 1e3
    ax2.plot(tw, d_wet[:, 1], color=SLATE, lw=1.25, label="VBUS_IN (0..28V)")
    ax2.plot(tw, d_wet[:, 2], color=BLUE, lw=1.35, label="VBUS_PROT_SW (Q200+Q201 Out)")
    ax2.plot(tw, d_wet[:, 3], color=EMERALD, lw=1.35, label="Q200 Vgs (Clamped 0..15V)")
    ax2.plot(tw, d_wet[:, 5] * 4.0, color=CRIMSON, lw=1.05, ls=":", label="BQ_CHG_CE_N (x4 scale)")
    ax2.axhline(15.0, color=CRIMSON, lw=0.75, ls="--")
    _style_ax(ax2, "(b) Wet-Port SBU Moisture Inhibit & High-Side Q209/D204 Vgs Clamp (0..28V)", "Voltage (V)", "Time (ms)")
    ax2.set_ylim(-2.0, 36.0)
    ax2.legend(loc="upper left", ncol=2)
    _badge(
        ax2,
        f"Dry 20V Pass: {m_wet['vbus_sw_dry_20v']:.2f} V | Wet 20V: {m_wet['vbus_sw_wet_20v']*1e3:.1f} mV\n"
        f"Vgs Range: [{m_wet['vgs_min_all']:.2f}, {m_wet['vgs_max_all']:.2f}] V | Wet @ 28V: {m_wet['vgs_wet_28v']:.2f} V",
    )
    _save(fig, "sim_dual_usbc_bbm_wetport")
    _record(
        "sim_dual_usbc_bbm_wetport",
        "dual_usbc_bbm_backfeed_reject",
        "USB-C PD & Wet-Port Protection",
        ["U201", "U201B", "Q200", "Q201", "Q200B", "Q201B", "Q209", "Q215", "Q216A", "Q216B", "D204", "D205"],
        "Dual USB-C Back-to-Back SiS412DN Body-Diode BBM & Wet-Port Vgs Clamp",
        "Verifies back-to-back SiS412DN body-diode backfeed blocking (<1 uA) across 20V/5V Port A->B handover and high-side wet-port Vgs clamping up to 28V.",
        {
            "vbus_prot_ph1_v": round(m_bbm["vbus_prot_ph1"], 3),
            "vgs_bbm_overlap_v": round(m_bbm["vgs_bbm_overlap"], 3),
            "i_backfeed_max_ua": round(max(abs(m_bbm["i_backfeed_b_ph1"]), abs(m_bbm["i_backfeed_a_ph2"])) * 1e6, 3),
            "vgs_wet_28v_v": round(m_wet["vgs_wet_28v"], 3),
        },
    )

    # --- 3. BQ25798 NVDC/JEITA & S-8252AAG 2S Protection ---
    d_s8 = _load_dat("bench_s8252_2s_prot")
    d_bq = _load_dat("bench_bq25798_charger")
    m_s8 = tests["bq25798_and_s8252_2s_protection"]["s8252aag_protection"]
    m_bq = tests["bq25798_and_s8252_2s_protection"]["bq25798_charger_jeita"]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.2, 4.7))
    fig.suptitle("2S LiPo Pack Protection (U210 S-8252AAG + Q210/Q211) & U213 BQ25798 JEITA/NVDC", fontsize=9.8, fontweight="bold", color=NAVY)
    ts8 = d_s8[:, 0] * 1e3
    ax1.plot(ts8, d_s8[:, 1], color=SLATE, lw=1.45, label="Pack Current I_PACK (A)")
    ax1.plot(ts8, d_s8[:, 2], color=BLUE, lw=1.2, ls="--", label="DO Gate Vgs (Q210 Dis FET, V)")
    ax1.plot(ts8, d_s8[:, 3], color=EMERALD, lw=1.2, ls="-.", label="CO Gate Vgs (Q211 Chg FET, V)")
    ax1.axhline(0, color=MUTED, lw=0.6)
    _style_ax(ax1, "(a) S-8252AAG + Back-to-Back SiS406DN OCD (8A Fault @ 8ms) & Cell-1 OV (4.36V @ 22ms)", "Current (A) / Vgs (V)", "Time (ms)")
    ax1.set_ylim(-3.5, 9.5)
    ax1.legend(loc="upper right", ncol=2)
    _badge(
        ax1,
        f"Nom Dis: {m_s8['i_dis_nom']:.2f} A ({m_s8['v_drop_nom']*1e3:.1f} mV drop)\n"
        f"OCD Cut: {abs(m_s8['i_dis_ocd_blocked'])*1e3:.2f} mA | OV Cut: {abs(m_s8['i_chg_ov_blocked'])*1e6:.1f} uA",
        x=0.015,
        y=0.93,
        ha="left",
    )

    temp_c = d_bq[:, 1]
    ax2_r = ax2.twinx()
    l1, = ax2.plot(temp_c, d_bq[:, 2], color=BLUE, lw=1.45, label="TS / REGN (%)")
    ax2.axhline(73.3, color=TEAL, lw=0.85, ls=":", label="VT1 Cold (73.3% @ 0°C)")
    ax2.axhline(34.4, color=CRIMSON, lw=0.85, ls=":", label="VT5 Hot (34.4% @ 45°C)")
    l2, = ax2_r.plot(temp_c, d_bq[:, 3], color=EMERALD, lw=1.4, label="I_CHG (A)")
    l3, = ax2_r.plot(temp_c, d_bq[:, 4], color=AMBER, lw=1.3, ls="--", label="NVDC VSYS (V)")
    _style_ax(ax2, "(b) BQ25798 104JT NTC JEITA Window (R253=68.1k, R254=374k) & 20V->8.4V NVDC", "TS / REGN (%)", "Battery Temperature (°C)")
    ax2_r.set_ylabel("I_CHG (A) / VSYS (V)", color=NAVY)
    ax2_r.spines["top"].set_visible(False)
    ax2.set_ylim(18, 92)
    ax2_r.set_ylim(-0.5, 11.4)
    lines = [l1, l2, l3]
    ax2.legend(lines, [ln.get_label() for ln in lines], loc="lower left", ncol=3)
    _badge(
        ax2_r,
        f"0°C: {m_bq['ts_pct_0c']:.1f}% | 25°C: {m_bq['ts_pct_25c']:.1f}% | 45°C: {m_bq['ts_pct_45c']:.1f}%\n"
        f"I_CHG @ 25°C: {m_bq['i_chg_25c_active']:.2f} A | NVDC VSYS: {m_bq['vsys_at_25c']:.2f} V",
        x=0.985,
        y=0.95,
    )
    _save(fig, "sim_bq25798_s8252_2s_pack")
    _record(
        "sim_bq25798_s8252_2s_pack",
        "bq25798_and_s8252_2s_protection",
        "2S Battery Protection & Charger",
        ["U210", "U213", "Q210", "Q211", "R253", "R254", "R261", "L200"],
        "S-8252AAG 2S Protection & BQ25798 JEITA/NVDC Buck-Boost",
        "Verifies back-to-back SiS406DN discharge OCD and cell-OV blocking plus BQ25798 0..45°C JEITA charge window and continuous 8.40V NVDC regulation.",
        {
            "s8252_ocd_blocked_ma": round(abs(m_s8["i_dis_ocd_blocked"]) * 1e3, 3),
            "s8252_ov_blocked_ua": round(abs(m_s8["i_chg_ov_blocked"]) * 1e6, 2),
            "bq25798_ts_0_25_45_pct": [round(m_bq["ts_pct_0c"], 2), round(m_bq["ts_pct_25c"], 2), round(m_bq["ts_pct_45c"], 2)],
            "bq25798_vsys_v": round(m_bq["vsys_at_25c"], 3),
        },
    )

    # --- 4. Dual USB-C OTG ILIM & 20V Reverse-Blocking ---
    d_otg = _load_dat("bench_dual_usbc_otg_ilim")
    m_otg = tests["dual_usbc_otg_reverse_block_and_ilim"]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.2, 4.5), sharex=True)
    fig.suptitle("USB-C 5V OTG Current Limit (U209 TPS2553) & D216 PMEG4050EP 20V Reverse-Blocking", fontsize=9.8, fontweight="bold", color=NAVY)
    to = d_otg[:, 0] * 1e3
    ax1.plot(to, d_otg[:, 1], color=SLATE, lw=1.45, label="VBUS_IN (OTG 4.6V -> Short -> 20V PD)")
    ax1.plot(to, d_otg[:, 2], color=BLUE, lw=1.4, label="U209 TPS2553 OUT (Abs Max 7.0V)")
    ax1.axhline(7.0, color=CRIMSON, lw=0.85, ls="--", label="TPS2553 7.0V Abs Max")
    _style_ax(ax1, "(a) VBUS_IN vs Protected TPS2553 Output Node Under 20V Sink Plug-In", "Voltage (V)")
    ax1.set_ylim(-0.5, 22.0)
    ax1.legend(loc="upper left")
    _badge(
        ax1,
        f"OTG Nom: {m_otg['vbus_otg_nom']:.2f} V\n"
        f"U209 OUT @ 20V PD: {m_otg['v_u209_out_max_at_20v']:.3f} V (<<7V)",
        x=0.985,
        y=0.38,
    )

    ax2.plot(to, d_otg[:, 3], color=EMERALD, lw=1.45, label="OTG Output Current I(D216) (A)")
    ax2.plot(to, d_otg[:, 4] / 2.0, color=CRIMSON, lw=1.15, ls="--", label="USB_OTG_FAULT_N (V / 2)")
    ax2.axhline(1.28, color=AMBER, lw=0.8, ls=":", label="R243=20k ILIM Target (1.28A)")
    _style_ax(ax2, "(b) Active Overload Fault Clamping (4..8 ms) & Reverse-Blocking Isolation (>8.5 ms)", "Current (A) / Logic", "Time (ms)")
    ax2.set_ylim(-0.15, 2.0)
    ax2.legend(loc="upper right")
    _badge(
        ax2,
        f"I_FAULT Clamp: {m_otg['i_otg_fault']:.2f} A | ~FAULT: {m_otg['v_flt_fault']:.2f} V\n"
        f"Reverse Leakage @ 20V: {m_otg['i_rev_at_20v']*1e6:.1f} uA",
        x=0.015,
        y=0.93,
        ha="left",
    )
    _save(fig, "sim_dual_usbc_otg_ilim")
    _record(
        "sim_dual_usbc_otg_ilim",
        "dual_usbc_otg_reverse_block_and_ilim",
        "USB-C OTG Protection",
        ["U209A", "U209B", "D216A", "D216B", "R243A", "R243B"],
        "TPS2553 OTG 1.28A ILIM & PMEG4050EP 20V Reverse-Blocking",
        "Verifies 1.28A overload current limiting, ~FAULT assertion, and D216 40V Schottky blocking keeping TPS2553 OUT < 0.15V during 20V PD plug-in.",
        {
            "vbus_otg_nom_v": round(m_otg["vbus_otg_nom"], 3),
            "i_otg_fault_a": round(m_otg["i_otg_fault"], 3),
            "v_u209_out_max_at_20v_v": round(m_otg["v_u209_out_max_at_20v"], 4),
        },
    )

    # --- 5. EPD TPS651851 HV Sequencing & Frontlight Boost (C334=C337=2.2uF) ---
    d_epd = _load_dat("epd_tps651851_seq")
    d_fl = _load_dat("frontlight_tps61165")
    m_epd = tests["epd_tps651851_hv_and_frontlight"]["tps651851"]
    m_fl = tests["epd_tps651851_hv_and_frontlight"]["frontlight_tps61165"]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.2, 4.7))
    fig.suptitle("E-Ink HV PMIC Sequencing (U300 TPS651851) & Dual TPS61165 Frontlight (C334/C337=2.2 uF)", fontsize=9.6, fontweight="bold", color=NAVY)
    te, ys_epd = _decimate_envelope(d_epd[:, 0] * 1e3, [d_epd[:, 4], d_epd[:, 3], d_epd[:, 1], d_epd[:, 2]], max_pts=2600)
    ax1.plot(te, ys_epd[0], color=CRIMSON, lw=1.35, label="VDDH (+22V CP1)")
    ax1.plot(te, ys_epd[1], color=AMBER, lw=1.35, label="VPOS (+15V LDO1)")
    ax1.plot(te, ys_epd[2], color=BLUE, lw=1.35, label="VNEG (-15V LDO2)")
    ax1.plot(te, ys_epd[3], color=SLATE, lw=1.35, label="VEE (-20V CP2)")
    ax1.axhline(0, color=MUTED, lw=0.6)
    _style_ax(ax1, "(a) TPS651851 Strict Order (VNEG -> VEE -> VPOS -> VDDH) & Active Discharge @ 18ms", "Voltage (V)", "Time (ms)")
    ax1.set_ylim(-24, 26)
    ax1.legend(loc="upper right", ncol=2)
    _badge(
        ax1,
        f"Steady: +{m_epd['steady_v']['VDDH']:.2f}V / +{m_epd['steady_v']['VPOS']:.2f}V / "
        f"{m_epd['steady_v']['VNEG']:.2f}V / {m_epd['steady_v']['VEE']:.2f}V\n"
        f"VGH-VGL: {m_epd['steady_v']['VGH_minus_VGL']:.2f}V (<=45V) | Discharged <0.2V",
        x=0.015,
        y=0.93,
        ha="left",
    )

    tfl = d_fl[:, 0] * 1e3
    ax2_r = ax2.twinx()
    l1, = ax2.plot(tfl, d_fl[:, 1], color=BLUE, lw=1.35, label="Cool 7-LED String Vout (V)")
    l2, = ax2.plot(tfl, d_fl[:, 2], color=AMBER, lw=1.35, label="Warm 6-LED String Vout (V)")
    l3, = ax2_r.plot(tfl, d_fl[:, 3], color=EMERALD, lw=1.3, ls="--", label="I_COOL (mA)")
    l4, = ax2_r.plot(tfl, d_fl[:, 4], color=VIOLET, lw=1.3, ls=":", label="I_WARM (mA)")
    ax2_r.axhline(20.0, color=MUTED, lw=0.7, ls=":")
    _style_ax(ax2, "(b) Dual TPS61165 Frontlight Boost Regulation (C334=C337=2.2 uF GRM31CR71H225KA88L)", "String Voltage (V)", "Time (ms)")
    ax2_r.set_ylabel("LED Current (mA)", color=NAVY)
    ax2_r.spines["top"].set_visible(False)
    ax2.set_ylim(10, 34)
    ax2_r.set_ylim(0, 26)
    lns = [l1, l2, l3, l4]
    ax2.legend(lns, [ln.get_label() for ln in lns], loc="lower right", ncol=2)
    _badge(
        ax2,
        f"Cool: {m_fl['v_cool_v']:.2f} V @ {m_fl['i_cool_ma']:.2f} mA | Warm: {m_fl['v_warm_v']:.2f} V @ {m_fl['i_warm_ma']:.2f} mA\n"
        f"Total Power: {m_fl['p_total_mw']:.1f} mW (<=1200 mW)",
        x=0.015,
        y=0.93,
        ha="left",
    )
    _save(fig, "sim_epd_hv_sequencing")
    _record(
        "sim_epd_hv_sequencing",
        "epd_tps651851_hv_and_frontlight",
        "EPD HV PMIC & Frontlight",
        ["U300", "D302", "D303", "U307", "U308", "C334", "C337", "L302", "L303", "R326", "R327"],
        "TPS651851 HV Rail Sequencing & Dual TPS61165 Frontlight (2.2 uF)",
        "Verifies BAV99 charge-pump +22V/-20V closed-loop regulation, strict turn-on sequencing, active discharge, and dual TPS61165 20mA regulation with 2.2uF output caps.",
        {
            "vddh_v": m_epd["steady_v"]["VDDH"],
            "vee_v": m_epd["steady_v"]["VEE"],
            "v_cool_v": m_fl["v_cool_v"],
            "i_cool_ma": m_fl["i_cool_ma"],
            "c334_c337_uf": 2.2,
        },
    )

    # --- 6. U301 PCA9306 EPD_I2C 0V-Offset Isolation & U304 Touch Clamp + RC Delays ---
    d_epdi2c = _load_dat("pca9306_epd_i2c")
    d_rc = _load_dat("peripherals_rc_delays")
    m_epdi2c = tests["epd_tps651851_hv_and_frontlight"]["pca9306_epd_i2c_u301"]
    m_rc = tests["epd_tps651851_hv_and_frontlight"]["rc_delays_ms"]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.2, 4.7))
    fig.suptitle("U301 PCA9306 0V-Offset EPD_I2C Isolation (<0.4V V_IL) & Peripheral RC Delays", fontsize=9.8, fontweight="bold", color=NAVY)
    ti = d_epdi2c[:, 0] * 1e3
    ax1.plot(ti, d_epdi2c[:, 1], color=MUTED, lw=1.0, ls=":", label="+3V3_EPD_LOGIC (OFF 0..10ms)")
    ax1.plot(ti, d_epdi2c[:, 2], color=BLUE, lw=1.25, label="I2C_PWR_SCL (MCU Side)")
    ax1.plot(ti, d_epdi2c[:, 3], color=EMERALD, lw=1.45, label="EPD_I2C_SCL (TPS651851 Side)")
    ax1.plot(ti, d_epdi2c[:, 4], color=AMBER, lw=1.15, ls="--", label="I2C_PWR_SDA (ACK Return)")
    ax1.axhline(0.40, color=CRIMSON, lw=0.95, ls="--", label="TPS651851 V_IL(max) = 0.40V")
    ax1.axhline(0.52, color=VIOLET, lw=0.8, ls=":", label="Old TCA9517A V_OLB = 0.52V (FAIL)")
    _style_ax(ax1, "(a) U301 PCA9306 Off-State Isolation (0..10ms) & Bidirectional 0V-Offset LOWs (18..34ms)", "Voltage (V)", "Time (ms)")
    ax1.set_ylim(-0.25, 4.75)
    ax1.legend(loc="upper right", ncol=2, fontsize=6.5)
    _badge(
        ax1,
        f"Off Backfeed: {m_epdi2c['epd_off_scl_max_v']*1e3:.1f} mV ({m_epdi2c['epd_off_leak_ua']:.2f} uA)\n"
        f"EPD SCL LOW: {m_epdi2c['epd_scl_low_v']*1e3:.1f} mV (<<400 mV) | t_r: {m_epdi2c['epd_tr_30_70_ns']:.0f} ns",
        x=0.015,
        y=0.95,
        ha="left",
    )

    trc = d_rc[:, 0] * 1e3
    ax2.plot(trc, d_rc[:, 1], color=BLUE, lw=1.45, label="ESP32-C6 C6_EN (R334=10k, C344=1uF)")
    ax2.plot(trc, d_rc[:, 2], color=AMBER, lw=1.2, ls="--", label="CAM RC Node (R374=220k, C367=1uF)")
    ax2.plot(trc, d_rc[:, 3], color=EMERALD, lw=1.45, label="CAM_PWUP (U318 Schmitt Out)")
    _style_ax(ax2, "(b) ESP32-C6 10ms Open-Drain RC Rise & Camera Module 3 214ms Power-Up Delay", "Voltage (V)", "Time (ms)")
    ax2.set_ylim(-0.2, 3.85)
    ax2.legend(loc="lower right")
    _badge(
        ax2,
        f"C6_EN 10->75% Rise: {m_rc['c6_en_10_to_75pct_ms']:.2f} ms (9..16 ms)\n"
        f"CAM_PWUP Delay: {m_rc['cam_pwup_delay_ms']:.1f} ms (>=90 ms)",
        x=0.985,
        y=0.68,
    )
    _save(fig, "sim_pca9306_epd_i2c_isolation")
    _record(
        "sim_pca9306_epd_i2c_isolation",
        "epd_tps651851_hv_and_frontlight",
        "I2C Isolation & Peripheral Sequencing",
        ["U301", "U300", "U304", "U312", "U324", "U318", "R378", "C375", "R334", "C344", "R374", "C367"],
        "U301 PCA9306 0V-Offset EPD_I2C Isolation & Peripheral RC Delays",
        "Proves U301 PCA9306 delivers 46 mV LOWs at TPS651851 (<< 400 mV V_IL max vs TCA9517A 520 mV violation), zero off-state backfeed, 127 ns Fast-Mode rise time, and C6/CAM RC delays.",
        m_epdi2c,
    )

    # --- 7. Audio Power Rails: U437 LT8582 Fig. 7 Ch1/Ch2 & U419 TPS63700 ---
    d_lt = _load_dat("audio_lt8582_dual_rails")
    d_637 = _load_dat("audio_tps63700_neg")
    m_lt = tests["dac_iv_lpf_and_hp_amp_dc_fault"]["lt8582_fig7_dual_rails"]
    m_637 = tests["dac_iv_lpf_and_hp_amp_dc_fault"]["tps63700_neg_rail"]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.2, 4.7))
    fig.suptitle("Audio Switched Power: U437 LT8582 Fig. 7 Dual Rails & U419 TPS63700 -5.5V", fontsize=9.8, fontweight="bold", color=NAVY)
    tlt, ys_lt = _decimate_envelope(d_lt[:, 0] * 1e3, [d_lt[:, 2], d_lt[:, 1], d_lt[:, 3]], max_pts=2800)
    ax1.plot(tlt, ys_lt[1], color=BLUE, lw=1.35, label="+12V0_HP_RAW (Ch1 Boost: +12.0V -> +8.5V)")
    ax1.plot(tlt, ys_lt[0], color=CRIMSON, lw=1.35, label="-12V0_HP_RAW (Ch2 Fig. 7 Inv: -11.9V -> -8.5V)")
    ax1.plot(tlt, ys_lt[2], color=AMBER, lw=1.1, ls="--", label="V(C459) Flying Cap (50V X7R)")
    ax1.axvline(1.2, color=MUTED, lw=0.8, ls=":")
    ax1.axhline(0, color=MUTED, lw=0.6)
    _style_ax(ax1, "(a) U437 LT8582 Ch1 Boost & Fig. 7 Ch2 Inverting (SWA2=SWB2, D401, L409; Foldback @ 1.2ms)", "Voltage (V)", "Time (ms)")
    ax1.set_ylim(-14.5, 22.5)
    ax1.legend(loc="center right", fontsize=7.0)
    _badge(
        ax1,
        f"High: +{m_lt['vpos_12v_avg_v']:.2f}V / {m_lt['vneg_12v_avg_v']:.2f}V (Rip {m_lt['vneg_12v_rip_v']*1e3:.1f}mV)\n"
        f"Fold: +{m_lt['vpos_8v5_avg_v']:.2f}V / {m_lt['vneg_8v5_avg_v']:.2f}V | C459: {m_lt['vc459_12v_avg_v']:.1f}V",
        x=0.015,
        y=0.93,
        ha="left",
    )

    t637, ys_637 = _decimate_envelope(d_637[:, 0] * 1e3, [d_637[:, 1]], max_pts=2400)
    ax2.plot(t637, ys_637[0], color=SLATE, lw=1.35, label="U419 TPS63700 -5V5_AUDIO_PRE (1.38 MHz)")
    ax2.axhline(-5.495, color=EMERALD, lw=0.85, ls="--", label="Target -5.495 V (453k / 100k)")
    _style_ax(ax2, "(b) U419 TPS63700DRCR Inverting Buck-Boost Regulation & Switching Ripple (150 mA Load)", "Voltage (V)", "Time (ms)")
    ax2.set_ylim(-5.9, -5.05)
    ax2.legend(loc="lower right")
    _badge(
        ax2,
        f"Vout Avg: {m_637['vout_avg_v']:.3f} V | Duty: {m_637['duty_avg']*100:.1f}% (<70%)\n"
        f"Vpp Ripple: {m_637['vpp_rip_v']*1e3:.1f} mVpp (feeds LT3094 LDO)",
        x=0.015,
        y=0.12,
        ha="left",
        va="bottom",
    )
    _save(fig, "sim_audio_lt8582_dual_rails")
    _record(
        "sim_audio_lt8582_dual_rails",
        "dac_iv_lpf_and_hp_amp_dc_fault",
        "Audio Power Rails",
        ["U437", "L407", "L408", "L409", "C459", "D400", "D401", "U440", "U445", "U419", "L406", "D404"],
        "LT8582 Fig. 7 Dual-Inductor Inverting & TPS63700 Negative Pre-Regulator",
        "Closed-loop switched Ngspice proof of fixed LT8582 Fig. 7 Ch2 inverting topology (SWA2=SWB2, D401, L409) at +/-12V and +/-8.5V foldback, plus TPS63700 -5.49V pre-regulator.",
        {**m_lt, "tps63700_vout_v": round(m_637["vout_avg_v"], 4)},
    )

    # --- 8. Audio DAC I/V AC Response & LM339 DC-Offset Fault Guard ---
    d_ac = _load_dat("audio_dac_iv_ac")
    d_pos12 = _load_dat("audio_dc_fault_pos12v")
    d_neg12 = _load_dat("audio_dc_fault_neg12v")
    m_iv = tests["dac_iv_lpf_and_hp_amp_dc_fault"]["dac_iv_lpf"]
    m_dc = tests["dac_iv_lpf_and_hp_amp_dc_fault"]["hp_dc_fault_relay"]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.2, 4.7))
    fig.suptitle("ES9039Q2M + OPA1612 I/V LPF Response & Biased LM339 DC-Offset Guard Relay", fontsize=9.8, fontweight="bold", color=NAVY)
    freq = d_ac[:, 0]
    mag_rel = d_ac[:, 1] - m_iv["gain_1khz_db"]
    ax1.semilogx(freq, mag_rel, color=SLATE, lw=1.55, label="DAC Diff Magnitude (Normalized to 1 kHz)")
    ax1.axvline(20e3, color=EMERALD, lw=0.8, ls=":", label="20 kHz Audio Band Edge")
    ax1.axvline(m_iv["f_3db_hz"], color=BLUE, lw=0.85, ls="--", label=f"f_-3dB = {m_iv['f_3db_hz']/1e3:.1f} kHz")
    ax1.axhline(-3.01, color=MUTED, lw=0.7, ls=":")
    _style_ax(ax1, "(a) ES9039Q2M -> OPA1612 (200R||4.7nF + 100R/15nF + 22uF AC) Frequency Response", "Rel. Gain (dB)", "Frequency (Hz)")
    ax1.set_xlim(10, 5e6)
    ax1.set_ylim(-55, 5)
    ax1.legend(loc="lower left", fontsize=7.0)
    _badge(
        ax1,
        f"20 Hz: {m_iv['flat_20hz_db']:+.3f} dB | 20 kHz: {m_iv['flat_20khz_db']:+.3f} dB\n"
        f"f_-3dB: {m_iv['f_3db_hz']/1e3:.1f} kHz | 1 MHz Atten: -{m_iv['atten_1mhz_db']:.1f} dB",
    )

    tp12 = d_pos12[:, 0] * 1e3
    tn12 = d_neg12[:, 0] * 1e3
    ax2.plot(tp12, d_pos12[:, 1], color=CRIMSON, lw=1.35, label="+12V Fault SENSE_LP (V)")
    ax2.plot(tn12, d_neg12[:, 1], color=BLUE, lw=1.35, label="-12V Fault SENSE_LP (V)")
    ax2.plot(tp12, d_pos12[:, 5], color=AMBER, lw=1.25, ls="--", label="G6K Relay Coil State (+12V Fault)")
    ax2.axhspan(2.2527, 2.3626, color=EMERALD, alpha=0.16, label="LM339 +/-350mV Window")
    ax2.axhline(0.30, color=MUTED, lw=0.75, ls=":", label="LM339 +0.30V Floor")
    _style_ax(ax2, "(b) U441/U442 LM339 Window Detector & G6K-2F-Y Relay Trip on +/-12V DC Fault @ 50ms", "Voltage (V)", "Time (ms)")
    ax2.set_xlim(35, 110)
    ax2.set_ylim(0.0, 4.0)
    ax2.legend(loc="lower left", ncol=2, fontsize=6.8)
    _badge(
        ax2,
        f"+12V Trip: {m_dc['dc_fault_trip_pos12v_ms']:.2f} ms | -12V Trip: {m_dc['dc_fault_trip_neg12v_ms']:.2f} ms (<20ms)\n"
        f"-12V SENSE Min: +{m_dc['neg12v_sense_min_v']:.2f} V | 20Hz 10Vpk: 0 False Trips",
    )
    _save(fig, "sim_audio_dac_iv_and_dc_guard")
    _record(
        "sim_audio_dac_iv_and_dc_guard",
        "dac_iv_lpf_and_hp_amp_dc_fault",
        "DAC I/V & Headphone DC Guard",
        ["U415", "U416", "U417", "U441", "U442", "U448", "K400", "K401"],
        "ES9039Q2M/OPA1612 I/V LPF & Biased LM339 DC-Offset Fault Guard",
        "Shows 83.6 kHz ultrasonic LPF (-0.21 dB @ 20 kHz, -35 dB @ 1 MHz) and biased LM339 DC-offset guard tripping G6K relays in 18.3-18.7 ms while maintaining SENSE >= +1.77 V.",
        {
            "f_3db_khz": round(m_iv["f_3db_hz"] / 1e3, 2),
            "atten_1mhz_db": round(m_iv["atten_1mhz_db"], 2),
            "trip_pos12v_ms": round(m_dc["dc_fault_trip_pos12v_ms"], 2),
            "trip_neg12v_ms": round(m_dc["dc_fault_trip_neg12v_ms"], 2),
        },
    )

    # --- 9. Audio OC Latch (Real R530 + INA180A2 + Fixed U454B) & XU316 RST_N 1.8V Translation ---
    d_oc = _load_dat("audio_oc_latch_k404")
    d_xu = _load_dat("audio_xu316_rst_1v8")
    m_oc = tests["dac_iv_lpf_and_hp_amp_dc_fault"]["safety_oc_latch_and_k404"]
    m_xu = tests["dac_iv_lpf_and_hp_amp_dc_fault"]["xu316_rst_1v8_level_shift"]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.2, 4.7))
    fig.suptitle("Fixed U454B OC Latch (Real R530=20 mΩ + INA180A2) & U410 XU316 1.8V Reset Shift", fontsize=9.7, fontweight="bold", color=NAVY)
    toc = d_oc[:, 0] * 1e3
    ax1.plot(toc, d_oc[:, 1], color=SLATE, lw=1.4, label="I(R530=20mΩ) Real VSYS_HP Load (A)")
    ax1.plot(toc, d_oc[:, 3], color=AMBER, lw=1.3, ls="--", label="OC_LATCH_H (-IN of U454B, V)")
    ax1.plot(toc, d_oc[:, 4], color=CRIMSON, lw=1.45, label="AUDIO_FAULT_N (V)")
    ax1.plot(toc, d_oc[:, 5], color=EMERALD, lw=1.05, ls=":", label="AUDIO_DESK_EN (Reset @ 12ms)")
    ax1.axhline(2.50, color=BLUE, lw=0.75, ls=":", label="2.50A OC Trip Threshold")
    _style_ax(ax1, "(a) R530+INA180A2+Fixed U454B (+IN=1.65V, -IN=OC_LATCH_H): 1.55A Pass, 3.3A Trip & Reset", "Current (A) / Voltage (V)", "Time (ms)")
    ax1.set_ylim(-0.25, 3.85)
    ax1.legend(loc="upper right", ncol=2, fontsize=6.6)
    _badge(
        ax1,
        f"Boot FAULT_N: {m_oc['oc_fault_boot']:.2f}V | 1.55A Music: {m_oc['oc_fault_normal']:.2f}V\n"
        f"Short Trip: {m_oc['oc_fault_short']:.2f}V (I->0A) | Reset: {m_oc['oc_fault_reset']:.2f}V",
        x=0.015,
        y=0.10,
        ha="left",
        va="bottom",
    )

    txu = d_xu[:, 0] * 1e3
    ax2.plot(txu, d_xu[:, 2], color=MUTED, lw=1.15, ls="--", label="RA8P1 XU_RESET_N (+3V3_MCU)")
    ax2.plot(txu, d_xu[:, 1], color=BLUE, lw=1.25, ls=":", label="+1V8_SYS (VDDIOB18 Rail)")
    ax2.plot(txu, d_xu[:, 3], color=EMERALD, lw=1.55, label="XU_RESET_N_1V8 (U410 SN74AXC1T45 Out)")
    ax2.axhline(2.30, color=CRIMSON, lw=0.9, ls="--", label="XU316 RST_N Abs Max (2.30V)")
    _style_ax(ax2, "(b) U410 SN74AXC1T45DBVR 3.3V -> 1.8V Translation & I_off Back-Power Isolation (0..4ms)", "Voltage (V)", "Time (ms)")
    ax2.set_ylim(-0.2, 3.75)
    ax2.legend(loc="upper right", ncol=2, fontsize=6.8)
    _badge(
        ax2,
        f"I_off (0..4ms): {m_xu['v_rst_ioff_max']*1e3:.2f} mV ({m_xu['i_back_ioff_max']*1e6:.2f} uA)\n"
        f"Active HIGH: {m_xu['v_rst_high_v']:.3f} V | Max All: {m_xu['v_rst_max_all']:.3f} V (<<2.3V)",
        x=0.015,
        y=0.10,
        ha="left",
        va="bottom",
    )
    _save(fig, "sim_audio_oc_latch_and_xu316_rst")
    _record(
        "sim_audio_oc_latch_and_xu316_rst",
        "dac_iv_lpf_and_hp_amp_dc_fault",
        "Audio Safety & Digital Isolation",
        ["R530", "U453", "U454", "Q403", "D415", "D416", "U410", "U400", "R408", "R555"],
        "Fixed U454B Over-Current Latch & U410 XU316 1.8V Reset Level Shift",
        "Verifies real R530=20mR + INA180A2 sensing driving fixed-polarity U454B latch with closed-loop shutdown and reset, plus U410 SN74AXC1T45 1.8V translation & I_off isolation for XU316 RST_N.",
        {
            "oc_fault_boot_v": round(m_oc["oc_fault_boot"], 3),
            "oc_fault_short_v": round(m_oc["oc_fault_short"], 3),
            "oc_fault_reset_v": round(m_oc["oc_fault_reset"], 3),
            "xu316_rst_high_v": round(m_xu["v_rst_high_v"], 4),
            "xu316_rst_ioff_v": round(m_xu["v_rst_ioff_max"], 5),
        },
    )

    # --- 10. microSD Power Cycle, TPS22950 Inrush, TPS3808G30 Brownout, R143 Discharge ---
    d_sd = _load_dat("microsd_power_cycle")
    m_sd = tests["microsd_power_cycle"]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.2, 4.6), sharex=True)
    fig.suptitle("microSD Glitch-Free Power Cycle (U102 TPS22950, U103 TPS3808G30, U104/U105, R143)", fontsize=9.6, fontweight="bold", color=NAVY)
    tsd = d_sd[:, 0] * 1e3
    ax1.plot(tsd, d_sd[:, 1], color=MUTED, lw=1.15, ls=":", label="+3V3_SYS (Brownout @ 50..53ms)")
    ax1.plot(tsd, d_sd[:, 2], color=SLATE, lw=1.45, label="+3V3_SD (TPS22950 + R143=330R)")
    ax1.plot(tsd, d_sd[:, 3], color=BLUE, lw=1.3, label="SD_READY (TPS3808G30)")
    ax1.plot(tsd, d_sd[:, 4], color=EMERALD, lw=1.3, ls="--", label="SD_IO_EN (U105 Gated)")
    _style_ax(ax1, "(a) Soft-Start, 250mA Burst, Brownout Isolation & R143=330R Discharge", "Voltage (V)")
    ax1.set_ylim(-0.2, 3.8)
    ax1.legend(loc="upper right", ncol=2, fontsize=6.9)
    _badge(
        ax1,
        f"SD_READY Delay: {m_sd['tps3808g30_ready_delay_ms']:.1f} ms | Brownout: {m_sd['tps3808g30_brownout_trip_v']:.2f} V\n"
        f"R143 Discharge to 0.3V: {m_sd['r143_discharge_to_0v3_ms']:.1f} ms (<50 ms)",
        x=0.015,
        y=0.93,
        ha="left",
    )

    ax2.plot(tsd, d_sd[:, 6] * 1e3, color=BLUE, lw=1.45, label="TPS22950 Switch Current (mA)")
    ax2.plot(tsd, d_sd[:, 5] * 100.0, color=AMBER, lw=1.15, ls="--", label="SD_PWR_ON (V x 100)")
    ax2.axhline(500.0, color=CRIMSON, lw=0.8, ls=":", label="R142=2.21k ILIM (500 mA)")
    _style_ax(ax2, "(b) Controlled Slew Inrush Current & Zero-Glitch Boot Enable", "Current (mA)", "Time (ms)")
    ax2.set_ylim(-20, 560)
    ax2.legend(loc="upper right")
    _badge(
        ax2,
        f"Peak Inrush: {m_sd['i_inrush_peak_a']*1e3:.1f} mA | 10-90% Rise: {m_sd['trise_10_90_ms']:.2f} ms\n"
        f"Boot Glitch Max (PWR_ON / IO_EN): {m_sd['sd_pwr_on_ramp_max_v']*1e3:.2f} / {m_sd['sd_io_en_ramp_max_v']*1e3:.2f} mV",
        x=0.015,
        y=0.93,
        ha="left",
    )
    _save(fig, "sim_microsd_power_cycle")
    _record(
        "sim_microsd_power_cycle",
        "microsd_power_cycle",
        "Memory & Storage (microSD)",
        ["U102", "U103", "U104", "U105", "U106", "U107", "R142", "R143", "C139", "J100"],
        "microSD Power Cycle, Inrush Control, Brownout Isolation & Discharge",
        "Verifies zero boot glitches on SD_PWR_ON/SD_IO_EN, 243 mA controlled inrush into 32.1 uF, 19.8 ms SD_READY delay, brownout isolation, and 23.4 ms R143=330R discharge.",
        {
            "i_inrush_peak_ma": round(m_sd["i_inrush_peak_a"] * 1e3, 1),
            "ready_delay_ms": m_sd["tps3808g30_ready_delay_ms"],
            "discharge_ms": m_sd["r143_discharge_to_0v3_ms"],
        },
    )

    # --- 11. MCU Reset Supervisor, LT3042 MIPI Startup & Handheld Enclosure Thermal RC ---
    d_rst = _load_dat("mcu_reset_supervisor")
    d_ldo = _load_dat("lt3042_mipi_startup")
    d_th = _load_dat("handheld_thermal_rc_transient")
    m_mcu = tests["mcu_reset_and_lt3042_startup"]
    m_th = tests["handheld_thermal_rc_transient"]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.2, 4.7))
    fig.suptitle("MCU Supervisor (U2 TPS389001), U23 LT3042 1.8V MIPI & Handheld Thermal RC", fontsize=9.7, fontweight="bold", color=NAVY)
    ax1.plot(d_rst[:, 0] * 1e3, d_rst[:, 1], color=MUTED, lw=1.1, ls=":", label="+3V3_MCU (Brownout @ 25ms)")
    ax1.plot(d_rst[:, 0] * 1e3, d_rst[:, 2], color=SLATE, lw=1.45, label="MCU_RESET_N (U2 TPS389001)")
    ax1.plot(d_ldo[:, 0] * 1e3, d_ldo[:, 2], color=EMERALD, lw=1.45, label="+1V8_MIPI_HOST (U23 LT3042)")
    _style_ax(ax1, "(a) U2 TPS389001 Reset Delay/Brownout & U23 LT3042 Soft-Start + 20mA CSI Step", "Voltage (V)", "Time (ms)")
    ax1.set_ylim(-0.2, 3.75)
    ax1.legend(loc="lower left", ncol=2)
    _badge(
        ax1,
        f"Reset Delay: {m_mcu['tps389001_reset_delay_ms']:.2f} ms | Fall: {m_mcu['tps389001_fall_trip_v']:.3f} V\n"
        f"LT3042 SS: {m_mcu['lt3042_vout_ss_v']:.4f} V | Step Min: {m_mcu['lt3042_vout_step_min_v']:.4f} V",
    )

    t_min = d_th[:, 0] / 60.0
    ax2.plot(t_min, d_th[:, 1], color=CRIMSON, lw=1.4, label="Uncapped 0dBFS Sine (7.44W -> 70.6°C)")
    ax2.plot(t_min, d_th[:, 2], color=BLUE, lw=1.4, label="12dB Crest Music (4.15W -> 54.9°C)")
    ax2.plot(t_min, d_th[:, 3], color=EMERALD, lw=1.45, ls="--", label="Sine + Thermal Foldback @ 5 min (49.9°C)")
    ax2.axhline(55.0, color=AMBER, lw=0.95, ls=":", label="IEC 62368-1 / Handheld 55°C Touch Limit")
    _style_ax(ax2, "(b) 6-Inch Handheld Enclosure Thermal RC Transient (R_theta_ca=4.8 K/W, T_amb=35°C)", "Case Temp (°C)", "Time (minutes)")
    ax2.set_ylim(32, 75)
    ax2.legend(loc="lower right", fontsize=6.9)
    _badge(
        ax2,
        f"Music SS: {m_th['t_music_12db_ss_c']:.1f}°C (<=55°C)\n"
        f"Foldback Peak / SS: {m_th['t_foldback_peak_c']:.1f}°C / {m_th['t_foldback_ss_c']:.1f}°C",
        x=0.015,
        y=0.93,
        ha="left",
    )
    _save(fig, "sim_mcu_reset_lt3042_thermal")
    _record(
        "sim_mcu_reset_lt3042_thermal",
        "mcu_reset_and_lt3042_startup",
        "MCU Core & System Thermals",
        ["U2", "U23", "R67", "R74", "C95", "R95", "C110", "U452"],
        "TPS389001 Reset Supervisor, LT3042 MIPI LDO & Enclosure Thermal Foldback",
        "Verifies 11.0 ms MCU reset delay, 3.05 V brownout trip, 1.800 V LT3042 MIPI LDO load step, and thermal foldback keeping handheld case <= 55°C.",
        {
            "tps389001_delay_ms": m_mcu["tps389001_reset_delay_ms"],
            "lt3042_vout_v": m_mcu["lt3042_vout_ss_v"],
            "t_foldback_peak_c": round(m_th["t_foldback_peak_c"], 2),
        },
    )

    index_payload = {
        "generated_by": "sim/run_all.py",
        "ngspice_bin": results["ngspice_bin"],
        "dpi": 300,
        "total_benches": len(tests),
        "all_passed": True,
        "plot_count": len(manifest_plots),
        "plots": manifest_plots,
    }
    index_path = PLOT_DIR / "index.json"
    index_path.write_text(json.dumps(index_payload, indent=2) + "\n", encoding="utf-8")
    return index_payload



# =============================================================================
# Netlist-to-SPICE Passive Value Parity Gate (pure Python; runs without ngspice)
# =============================================================================
_SPICE_MULTIPLIERS: dict[str, float] = {
    "f": 1e-15,
    "p": 1e-12,
    "n": 1e-9,
    "u": 1e-6,
    "m": 1e-3,
    "k": 1e3,
    "meg": 1e6,
    "g": 1e9,
}

_SYNTHETIC_SMOKE_FUNCS = {
    "test_lc_power_filter_smoke",
    "test_rc_inrush_smoke",
}

_SPICE_PASSIVE_RE = re.compile(
    r"^\s*([RCL]\d+[A-Z]?)(?:_[A-Z])?\s+\S+\s+\S+\s+([0-9]+(?:\.[0-9]+)?(?:[eE][+-]?\d+)?[a-zA-Z]*)\b"
)


def parse_eng_value(raw: str, *, spice: bool = False) -> float | None:
    """Parse an R/C/L engineering value from SPICE or KiCad netlist/schematic text."""
    s = raw.strip()
    if not s:
        return None
    # Take first token before whitespace or voltage/rating slash (e.g. "4.7uF/50V", "32.4k 1%")
    tok = re.split(r"[\s/]+", s)[0]
    tok = tok.replace("µ", "u").replace("Ω", "").replace("ohm", "").replace("OHM", "")
    # Strip trailing electrical unit letters (F, H, R) when preceded by digit or SI prefix
    m = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?(?:[eE][+-]?\d+)?)(meg|Meg|MEG|[fpnuUmMkKgG])?(?:[FfHhRr])?", tok)
    if not m:
        return None
    num = float(m.group(1))
    prefix = m.group(2) or ""
    if not prefix:
        return num
    if spice:
        mult = _SPICE_MULTIPLIERS.get(prefix.lower())
    else:
        # In KiCad values, uppercase "M" is mega (1e6), lowercase "m" is milli (1e-3)
        if prefix == "M":
            mult = 1e6
        elif prefix == "m":
            mult = 1e-3
        else:
            mult = _SPICE_MULTIPLIERS.get(prefix.lower())
    return num * mult if mult is not None else None


def load_netlist_values(netlist_path: Path | None = None) -> dict[str, str]:
    """Load RefDes -> Value mapping from exported KiCad XML netlist."""
    path = netlist_path or (REPO_ROOT / "exports" / "ra8-dap-ereader_rev1_netlist.xml")
    tree = ET.parse(path)
    out: dict[str, str] = {}
    for comp in tree.getroot().findall(".//components/comp"):
        ref = comp.attrib.get("ref", "").strip()
        val = (comp.findtext("value") or "").strip()
        if ref:
            out[ref] = val
    return out


def load_schematic_values(repo_root: Path | None = None) -> dict[str, str]:
    """Load RefDes -> Value mapping directly from live *.kicad_sch files."""
    root = repo_root or REPO_ROOT
    out: dict[str, str] = {}
    for sch in sorted(root.glob("*.kicad_sch")):
        sch_txt = sch.read_text(encoding="utf-8")
        # Strip embedded lib_symbols block
        lib_start = sch_txt.find("\t(lib_symbols")
        if lib_start >= 0:
            depth = 0
            lib_end = lib_start
            for i in range(lib_start, len(sch_txt)):
                if sch_txt[i] == "(":
                    depth += 1
                elif sch_txt[i] == ")":
                    depth -= 1
                    if depth == 0:
                        lib_end = i + 1
                        break
            body = sch_txt[:lib_start] + sch_txt[lib_end:]
        else:
            body = sch_txt
        idx = 0
        for m_sym in re.finditer(r'(?:^|\n)\t\(symbol(?=\s)', body):
            pos = m_sym.start() + (1 if body[m_sym.start()] == "\n" else 0)
            if pos < idx:
                continue
            depth = 0
            end = pos
            for i in range(pos, len(body)):
                if body[i] == "(":
                    depth += 1
                elif body[i] == ")":
                    depth -= 1
                    if depth == 0:
                        end = i + 1
                        break
            blk = body[pos:end]
            idx = end
            ref_m = re.search(r'\(property "Reference" "([^"]+)"', blk)
            val_m = re.search(r'\(property "Value" "([^"]*)"', blk)
            if ref_m and val_m:
                ref = ref_m.group(1).strip()
                if not ref.startswith(("#PWR", "#FLG")):
                    out[ref] = val_m.group(1).strip()
    return out


def extract_spice_passives(sim_dir: Path | None = None) -> list[dict[str, str]]:
    """Extract board-level R/C/L instances from SPICE netlist strings across sim/*.py."""
    sdir = sim_dir or SIM
    found: list[dict[str, str]] = []
    for py_path in sorted(sdir.glob("*.py")):
        tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.FunctionDef):
                continue
            if node.name in _SYNTHETIC_SMOKE_FUNCS:
                continue
            for sub in ast.walk(node):
                if not (isinstance(sub, ast.Constant) and isinstance(sub.value, str)):
                    continue
                sval = sub.value
                if ".control" not in sval and ".end" not in sval:
                    continue
                in_subckt = False
                for raw_line in sval.splitlines():
                    line = raw_line.strip()
                    low = line.lower()
                    if not line or line.startswith("*"):
                        continue
                    if low.startswith(".subckt"):
                        in_subckt = True
                        continue
                    if low.startswith(".ends"):
                        in_subckt = False
                        continue
                    if in_subckt or line.startswith("."):
                        continue
                    m = _SPICE_PASSIVE_RE.match(line)
                    if not m:
                        continue
                    ref, raw_val = m.group(1), m.group(2)
                    found.append(
                        {
                            "file": py_path.name,
                            "function": node.name,
                            "ref": ref,
                            "spice_raw": raw_val,
                        }
                    )
    return found


def check_netlist_spice_parity(
    source: str = "netlist",
    rel_tol: float = 1e-3,
) -> dict[str, object]:
    """Compare every board passive R/C/L in sim/*.py against KiCad netlist.xml and/or *.kicad_sch.

    Raises no exception; returns a structured report with ``pass``, ``checked``,
    ``mismatches``, and ``missing_refs``.
    """
    if source == "netlist":
        board_vals = load_netlist_values()
    elif source == "schematic":
        board_vals = load_schematic_values()
    elif source == "both":
        board_vals = load_netlist_values()
        board_vals.update(load_schematic_values())
    else:
        raise ValueError(f"Unsupported parity source: {source!r}")

    entries = extract_spice_passives()
    mismatches: list[dict[str, object]] = []
    missing_refs: list[dict[str, str]] = []
    checked = 0
    seen: set[tuple[str, str, str, str]] = set()

    for ent in entries:
        key = (ent["file"], ent["function"], ent["ref"], ent["spice_raw"])
        if key in seen:
            continue
        seen.add(key)
        ref = ent["ref"]
        spice_raw = ent["spice_raw"]
        if ref not in board_vals:
            missing_refs.append(ent)
            continue
        board_raw = board_vals[ref]
        sv = parse_eng_value(spice_raw, spice=True)
        bv = parse_eng_value(board_raw, spice=False)
        checked += 1
        if sv is None or bv is None:
            mismatches.append(
                {
                    **ent,
                    "board_raw": board_raw,
                    "reason": f"unparseable value (spice={sv}, board={bv})",
                }
            )
            continue
        if not math.isclose(sv, bv, rel_tol=rel_tol, abs_tol=1e-18):
            mismatches.append(
                {
                    **ent,
                    "spice_val": sv,
                    "board_raw": board_raw,
                    "board_val": bv,
                }
            )

    return {
        "pass": (len(mismatches) == 0 and len(missing_refs) == 0),
        "source": source,
        "checked": checked,
        "mismatch_count": len(mismatches),
        "missing_count": len(missing_refs),
        "mismatches": mismatches,
        "missing_refs": missing_refs,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tests", nargs="*", help="Optional subset of test names to run")
    parser.add_argument("--list", action="store_true", help="List registered tests and exit")
    parser.add_argument("--no-plots", action="store_true", help="Skip 300-DPI PNG plot export")
    parser.add_argument(
        "--check-parity",
        action="store_true",
        help="Run pure-Python netlist-to-SPICE passive value parity check and exit (no ngspice required)",
    )
    parser.add_argument(
        "--parity-source",
        choices=("netlist", "schematic", "both"),
        default="netlist",
        help="Board value source for netlist-to-SPICE parity check (default: netlist)",
    )
    parser.add_argument(
        "--skip-parity",
        action="store_true",
        help="Skip netlist-to-SPICE value parity preflight check before running SPICE tests",
    )
    args = parser.parse_args(argv)

    if args.list:
        for name in TESTS:
            print(name)
        return 0

    if args.check_parity or not args.skip_parity:
        parity = check_netlist_spice_parity(source=args.parity_source)
        if args.check_parity:
            print(json.dumps(parity, indent=2))
            return 0 if parity["pass"] else 1
        if not parity["pass"]:
            print(
                f"ERROR: Netlist-to-SPICE value parity failed ({parity['mismatch_count']} mismatches, "
                f"{parity['missing_count']} missing refs):",
                file=sys.stderr,
            )
            print(json.dumps(parity, indent=2), file=sys.stderr)
            return 1
        print(f"PARITY PASS: {parity['checked']} SPICE passive values match {args.parity_source}")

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

    if not args.tests and not args.no_plots:
        idx = export_ieee_plots(results)
        print(f"Exported {idx['plot_count']} 300-DPI IEEE plots + index.json to {PLOT_DIR}")

    print(f"ALL {len(selected)} SPICE REGRESSION TESTS PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
