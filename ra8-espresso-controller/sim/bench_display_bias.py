#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026-2027 Brighton Sikarskie
"""ngspice bench 5: CFAF800480E3-050SN integrated ST7262 VDD bias decoupling & TPS61169 backlight (RA8FW-2088).

Verifies:
1. CFAF800480E3-050SN integrated ST7262 bias power (+3V3_MCU VDD, 55 mA typ / 85 mA max):
   - Local decoupling (C65 = 10 uF + C66 = 100 nF) holds VDD_LCD within 3.20..3.35 V under 55-85 mA dynamic load
   - Steady-state VDD ripple < 40 mVpp
   - Pin 31 DISP (LCD_RST_N) with R49 = 100k pull-down stays < 0.1 V during reset/Standby before active-high enable
2. Constant-current LED backlight PWM driver (TPS61169 topology, 4S WLED string ~12.0 V, R38 = 1.47R 1% -> 138.8 mA):
   - String voltage = 11.2..13.2 V at 100% duty (138.8 mA nominal)
   - 100% duty nominal current = 138.8 mA (+/- 5%)
   - 50% PWM dimming average current = 69.4 mA (+/- 12%), ripple < 20 mApp
   - Standby (LCD_BLEN = 0) off-state leakage < 0.5 mA
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from spice_harness import OUT_DIR, find_ngspice, require_range, run_ngspice

_INTEGRATED_BIAS_NETLIST = """* Bench 5A: CFAF800480E3-050SN Integrated ST7262 +3V3 VDD Decoupling & DISP Sequencing
.option reltol=1e-3 abstol=1e-9 vntol=1e-5

* +3V3_MCU rail ramping over 0.5 ms feeding J1 Pin 4 VDD via PCB trace impedance
V_3V3 v3v3_src 0 PWL(0 0 0.5m 3.30 12m 3.30)
R_TRACE v3v3_src vdd_lcd 0.12
L_TRACE vdd_lcd vdd_fpc 15n

* Local decoupling at J1 Pin 4: C65 = 10 uF (ESR 20 mOhm) + C66 = 100 nF (ESR 50 mOhm)
C65 vdd_fpc c65_esr 10u IC=0
R_C65_ESR c65_esr 0 0.02
C66 vdd_fpc c66_esr 100n IC=0
R_C66_ESR c66_esr 0 0.05

* ST7262 integrated bias load: 55 mA DC + 30 mA p-p internal charge-pump ripple (100 kHz, peak 85 mA)
I_ST7262 vdd_fpc 0 PULSE(0.055 0.085 2m 1u 1u 5u 10u)

* Pin 31 DISP (LCD_RST_N): R49 = 100k pull-down keeps DISP LOW during MCU reset (0..3ms), then MCU drives HIGH
V_MCU_DISP disp_drv 0 PWL(0 0 3.0m 0 3.1m 3.30 12m 3.30)
S_MCU_HIZ disp_drv disp_pin disp_oe 0 SW_OE
V_DISP_OE disp_oe 0 PWL(0 0 2.99m 0 3.0m 1 12m 1)
.model SW_OE SW(Vt=0.5 Vh=0.05 Ron=50 Roff=10Meg)
R49 disp_pin 0 100k

.control
tran 1u 12m 0 2u uic
meas tran t_vdd_90 when v(vdd_fpc)=2.97 rise=1 td=0.1m
meas tran t_disp_90 when v(disp_pin)=2.97 rise=1 td=2.0m
meas tran vdd_avg avg v(vdd_fpc) from=8m to=12m
meas tran vdd_pp pp v(vdd_fpc) from=8m to=12m
meas tran disp_reset_v avg v(disp_pin) from=1.0m to=2.5m
meas tran disp_on_v avg v(disp_pin) from=8m to=12m
quit
.endc
.end
"""

_BACKLIGHT_NETLIST = """* Bench 5B: TPS61169 CC LED Backlight Driver (CFAF800480E3-050SN: 12.0V string, R38=1.47R -> 138.8mA)
.option reltol=1e-3 abstol=1e-9 vntol=1e-5

* Constant-current LED string: 4 series white LEDs (~12.0V @ 138.8mA, R38=1.47R 1%) with output filter
* Stage 1 (0..4ms): 100% duty (138.8mA target)
* Stage 2 (4..8ms): 50% duty @ 20 kHz PWM -> averaged current ~69.4mA
* Stage 3 (8..12ms): Standby OFF (0mA)
V_PWM pwm_50 0 PULSE(0 1 4m 1u 1u 25u 50u)
V_GATE_FULL g_full 0 PWL(0 1 3.99m 1 4.0m 0 12m 0)
V_GATE_HALF g_half 0 PWL(0 0 3.99m 0 4.0m 1 7.99m 1 8.0m 0 12m 0)
V_BL_EN bl_en 0 PWL(0 1 7.99m 1 8.0m 0 12m 0)

B_CC 0 led_src I = 0.1388 * V(g_full) + 0.1388 * V(g_half) * V(pwm_50)
R_SRC_SHUNT led_src 0 100k
L_FILT led_src led_a 1m
C_FILT led_a 0 22u IC=12.0
S_SHDN led_a led_sw bl_en 0 SW_BL_ISO
.model SW_BL_ISO SW(Vt=0.5 Vh=0.05 Ron=0.2 Roff=10Meg)
D_LED1 led_sw n1 D_WLED
D_LED2 n1 n2 D_WLED
D_LED3 n2 n3 D_WLED
D_LED4 n3 led_k D_WLED
V_ISENSE led_k 0 DC 0
.model D_WLED D(IS=1e-18 N=3.05 RS=1.1)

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
    """Execute CFAF800480E3-050SN integrated-bias VDD and TPS61169 CC LED backlight SPICE benches."""
    bin_path = ngspice_bin or find_ngspice()
    bias = run_ngspice(bin_path, "bench_display_bias_rails.cir", _INTEGRATED_BIAS_NETLIST, out_dir=out_dir)
    bl = run_ngspice(bin_path, "bench_display_backlight.cir", _BACKLIGHT_NETLIST, out_dir=out_dir)

    vdd_to_disp_ms = (bias["t_disp_90"] - bias["t_vdd_90"]) * 1000.0
    i_full_ma = bl["i_led_full_a"] * 1000.0
    i_half_ma = bl["i_led_half_a"] * 1000.0
    i_half_pp_ma = bl["i_led_half_pp"] * 1000.0
    i_off_ma = abs(bl["i_led_off_a"]) * 1000.0

    checks: list[dict[str, object]] = []
    require_range(checks, "lcd_vdd_avg_v", bias["vdd_avg"], (3.20, 3.35), "V")
    require_range(checks, "lcd_vdd_ripple_mvpp", bias["vdd_pp"] * 1000.0, (0.0, 40.0), "mVpp")
    require_range(checks, "lcd_disp_reset_v", bias["disp_reset_v"], (-0.05, 0.10), "V")
    require_range(checks, "lcd_disp_on_v", bias["disp_on_v"], (3.15, 3.35), "V")
    require_range(checks, "lcd_seq_vdd_before_disp_ms", vdd_to_disp_ms, (1.0, 5.0), "ms")
    require_range(checks, "bl_string_voltage_v", bl["v_led_full"], (11.2, 13.2), "V")
    require_range(checks, "bl_full_current_ma", i_full_ma, (130.0, 145.0), "mA")
    require_range(checks, "bl_pwm50_current_ma", i_half_ma, (62.0, 77.0), "mA")
    require_range(checks, "bl_pwm50_ripple_mapp", i_half_pp_ma, (0.0, 20.0), "mApp")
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
