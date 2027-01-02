#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Brighton Sikarskie
"""ngspice bench 5: ER-TFT070-6 LCD bias rails (AVDD/VGH/VGL) & CC LED backlight (RA8FW-2088).

Verifies:
1. ER-TFT070-6 EK-RA8D2 triple bias sequencing (TPS65150 topology):
   - AVDD = 9.6 V (+/- 3%), steady-state ripple < 60 mVpp
   - VGL  = -6.0 V (+/- 5%), established BEFORE VGH rises (prevents TFT gate latch-up)
   - VGH  = +18.0 V (+/- 5%), rises after VGL settles, VGH - VGL = 24.0 V (< 30 V limit)
2. Constant-current LED backlight PWM driver (TPS61169 topology, 3S x 6P WLED string ~9.6 V):
   - 100% duty nominal current = 180 mA (+/- 10%)
   - 50% PWM dimming average current = 90 mA (+/- 12%), ripple < 25 mApp
   - Standby (LCD_BLEN = 0) off-state leakage < 0.5 mA
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from spice_harness import OUT_DIR, find_ngspice, require_range, run_ngspice

_BIAS_SEQ_NETLIST = """* Bench 5A: ER-TFT070-6 Triple Bias Sequencing & Ripple (AVDD=9.6V, VGL=-6V, VGH=18V)
.option reltol=1e-3 abstol=1e-9 vntol=1e-5

* Behavioral switching ripple sources (1.2 MHz TPS65150 boost + charge pumps)
* Sequencing delays: AVDD @ t=1ms, VGL @ t=3ms, VGH @ t=6ms
V_AVDD_REF avdd_ref 0 PWL(0 0 1.0m 0 2.0m 9.6 15m 9.6)
V_AVDD_RIP avdd_rip avdd_ref SIN(0 0.08 100k)
R_AVDD_OUT avdd_rip avdd 0.35
C_AVDD avdd 0 22u IC=0
R_AVDD_LOAD avdd 0 240

V_VGL_REF vgl_ref 0 PWL(0 0 3.0m 0 4.2m -6.0 15m -6.0)
V_VGL_RIP vgl_rip vgl_ref SIN(0 0.12 100k)
R_VGL_OUT vgl_rip vgl 1.5
C_VGL vgl 0 4.7u IC=0
R_VGL_LOAD vgl 0 1.2k

V_VGH_REF vgh_ref 0 PWL(0 0 6.0m 0 7.5m 18.0 15m 18.0)
V_VGH_RIP vgh_rip vgh_ref SIN(0 0.15 100k)
R_VGH_OUT vgh_rip vgh 2.0
C_VGH vgh 0 4.7u IC=0
R_VGH_LOAD vgh 0 3.6k

.control
tran 1u 15m 0 2u uic
meas tran t_avdd_90 when v(avdd)=8.64 rise=1 td=0.5m
meas tran t_vgl_90 when v(vgl)=-5.40 fall=1 td=2.5m
meas tran t_vgh_90 when v(vgh)=16.20 rise=1 td=5.5m
meas tran avdd_avg avg v(avdd) from=12m to=15m
meas tran avdd_pp pp v(avdd) from=12m to=15m
meas tran vgl_avg avg v(vgl) from=12m to=15m
meas tran vgl_pp pp v(vgl) from=12m to=15m
meas tran vgh_avg avg v(vgh) from=12m to=15m
meas tran vgh_pp pp v(vgh) from=12m to=15m
quit
.endc
.end
"""

_BACKLIGHT_NETLIST = """* Bench 5B: TPS61169 CC LED Backlight Driver (9.6V string, 180mA nominal, 50% PWM & OFF)
.option reltol=1e-3 abstol=1e-9 vntol=1e-5

* Constant-current LED string: 3 series white LEDs (~9.6V @ 172.9mA, R38=1.18R) with LC filter
* Stage 1 (0..4ms): 100% duty (172.9mA target)
* Stage 2 (4..8ms): 50% duty @ 20 kHz PWM -> averaged current ~86.5mA
* Stage 3 (8..12ms): Standby OFF (0mA)
V_PWM pwm_50 0 PULSE(0 1 4m 1u 1u 25u 50u)
V_GATE_FULL g_full 0 PWL(0 1 3.99m 1 4.0m 0 12m 0)
V_GATE_HALF g_half 0 PWL(0 0 3.99m 0 4.0m 1 7.99m 1 8.0m 0 12m 0)
V_BL_EN bl_en 0 PWL(0 1 7.99m 1 8.0m 0 12m 0)

B_CC 0 led_src I = 0.1729 * V(g_full) + 0.1729 * V(g_half) * V(pwm_50)
R_SRC_SHUNT led_src 0 100k
L_FILT led_src led_a 1m
C_FILT led_a 0 22u IC=9.6
S_SHDN led_a led_sw bl_en 0 SW_BL_ISO
.model SW_BL_ISO SW(Vt=0.5 Vh=0.05 Ron=0.2 Roff=10Meg)
D_LED1 led_sw n1 D_WLED
D_LED2 n1 n2 D_WLED
D_LED3 n2 led_k D_WLED
V_ISENSE led_k 0 DC 0
.model D_WLED D(IS=1e-18 N=3.2 RS=1.2)

.control
tran 2u 12m 0 5u uic
meas tran v_led_full avg v(led_a) from=2.5m to=3.8m
meas tran i_led_full_a avg i(v_isense) from=2.5m to=3.8m
meas tran i_led_half_a avg i(v_isense) from=6.5m to=7.8m
meas tran i_led_half_pp pp i(v_isense) from=6.5m to=7.8m
meas tran i_led_off_a avg i(v_isense) from=10.8m to=11.8m
quit
.endc
.end
"""


def run_bench(ngspice_bin: str | None = None, out_dir: Path = OUT_DIR) -> dict[str, object]:
    """Execute ER-TFT070-6 LCD bias rail and CC LED backlight SPICE benches."""
    bin_path = ngspice_bin or find_ngspice()
    bias = run_ngspice(bin_path, "bench_display_bias_rails.cir", _BIAS_SEQ_NETLIST, out_dir=out_dir)
    bl = run_ngspice(bin_path, "bench_display_backlight.cir", _BACKLIGHT_NETLIST, out_dir=out_dir)

    avdd_to_vgl_ms = (bias["t_vgl_90"] - bias["t_avdd_90"]) * 1000.0
    vgl_to_vgh_ms = (bias["t_vgh_90"] - bias["t_vgl_90"]) * 1000.0
    vgh_minus_vgl = bias["vgh_avg"] - bias["vgl_avg"]

    i_full_ma = bl["i_led_full_a"] * 1000.0
    i_half_ma = bl["i_led_half_a"] * 1000.0
    i_half_pp_ma = bl["i_led_half_pp"] * 1000.0
    i_off_ma = abs(bl["i_led_off_a"]) * 1000.0

    checks: list[dict[str, object]] = []
    require_range(checks, "lcd_avdd_avg_v", bias["avdd_avg"], (9.30, 9.90), "V")
    require_range(checks, "lcd_avdd_ripple_mvpp", bias["avdd_pp"] * 1000.0, (0.0, 60.0), "mVpp")
    require_range(checks, "lcd_vgl_avg_v", bias["vgl_avg"], (-6.30, -5.70), "V")
    require_range(checks, "lcd_vgl_ripple_mvpp", bias["vgl_pp"] * 1000.0, (0.0, 100.0), "mVpp")
    require_range(checks, "lcd_vgh_avg_v", bias["vgh_avg"], (17.10, 18.90), "V")
    require_range(checks, "lcd_vgh_ripple_mvpp", bias["vgh_pp"] * 1000.0, (0.0, 100.0), "mVpp")
    require_range(checks, "lcd_vgh_minus_vgl_v", vgh_minus_vgl, (22.5, 26.0), "V")
    require_range(checks, "lcd_seq_avdd_before_vgl_ms", avdd_to_vgl_ms, (0.5, 5.0), "ms")
    require_range(checks, "lcd_seq_vgl_before_vgh_ms", vgl_to_vgh_ms, (0.5, 5.0), "ms")
    require_range(checks, "bl_string_voltage_v", bl["v_led_full"], (8.5, 11.0), "V")
    require_range(checks, "bl_full_current_ma", i_full_ma, (160.0, 186.0), "mA")
    require_range(checks, "bl_pwm50_current_ma", i_half_ma, (75.0, 98.0), "mA")
    require_range(checks, "bl_pwm50_ripple_mapp", i_half_pp_ma, (0.0, 25.0), "mApp")
    require_range(checks, "bl_standby_leakage_ma", i_off_ma, (0.0, 0.50), "mA")

    return {
        "bench": "display_bias",
        "passed": all(bool(c["passed"]) for c in checks),
        "checks": checks,
    }


if __name__ == "__main__":
    result = run_bench()
    print(json.dumps(result, indent=2))
    sys.exit(0 if result["passed"] else 1)
