#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""microSD SPICE verification bench (RA8HW-81):
TPS22950CDDCR slew/inrush onto DM3AT-SF-PEJM5 microSD (+3V3_SD),
TPS3808G30DBVR SD_READY power-good delay & brownout trip,
and R143 = 330 ohm discharge transient.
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


def run_spice(ngspice_bin: str, name: str, netlist: str) -> dict[str, float]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cir_path = OUT_DIR / f"{name}.cir"
    log_path = OUT_DIR / f"{name}.log"
    cir_path.write_text(netlist.strip() + "\n", encoding="utf-8")

    proc = subprocess.run(
        [ngspice_bin, "-b", str(cir_path)],
        cwd=OUT_DIR.parent,
        capture_output=True,
        text=True,
        timeout=120,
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


def test_microsd_power_cycle(ngspice_bin: str) -> dict[str, object]:
    """Verify U104/U105 SN74LVC1G97 + R146/R147 PDs (0 glitch during rail ramp),
    TPS22950CDDCR slew/inrush onto DM3AT microSD, TPS3808G30DBVR SD_READY & brownout,
    and R143 = 330 ohm discharge transient.
    """
    netlist = """* microSD microSD Power Cycle: U104/U105 SN74LVC1G97 + R146/R147 10k PDs + TPS22950CDDCR + TPS3808G30DBVR + R143 330R
* Sequence:
*   t = 0..2 ms: +3V3_SYS and +3V3_MCU ramp 0 -> 3.3 V; MCU_RESET_N=0 (held low until t=5 ms);
*                MCU GPIOs Hi-Z with 20 uA boot leakage pulse -> R146/R147 (10k PDs) + U104/U105 keep SD_PWR_ON/SD_IO_EN = 0 V (0 glitch)
*   t = 5 ms: MCU_RESET_N rises to 3.3 V (U104 IN2=1); SD_PWR_EN=0 -> SD_PWR_ON remains 0 V
*   t = 6 ms: Firmware asserts SD_PWR_EN -> U104 drives SD_PWR_ON -> TPS22950 soft-starts +3V3_SD into 32.1 uF island
*   t = 29 ms: Firmware asserts SD_IO_REQ (after SD_READY ~27 ms) -> U105 drives SD_IO_EN = 3.3 V
*   t = 30..45 ms: 250 mA microSD active write burst
*   t = 50..53 ms: Brownout dip on +3V3_SYS (3.3 V -> 2.65 V) -> TPS3808G30 trips SD_READY low -> U105 forces SD_IO_EN = 0 V
*   t = 55..80 ms: +3V3_SYS recovers to 3.3 V -> SD_READY & SD_IO_EN re-assert after ~20 ms CT delay
*   t = 85 ms: Firmware drops SD_IO_REQ=0 then SD_PWR_EN=0 -> TPS22950 opens, R143=330R discharges +3V3_SD < 0.3 V in < 50 ms

.model m_comp sw(vt=2.80 vh=0.015 ron=1 roff=1e9)
.model m_dis sw(vt=0.5 vh=0.1 ron=20 roff=1e9)
.model m_gpio sw(vt=1.5 vh=0.05 ron=50 roff=1e9)
.model m_clamp d(is=1e-14 n=1 rs=10)

* +3V3_SYS and +3V3_MCU supplies ramping 0 -> 3.3 V over 0..2 ms (brownout dip at 50..53 ms)
VSYS_SRC v_sys_src 0 pwl(0 0 2.0m 3.3 49.9m 3.3 50.2m 2.65 53.0m 2.65 53.5m 3.3 150m 3.3)
RSYS_ESR v_sys_src v_sys 50m
C137 v_sys 0 10u ic=0
C138 v_sys 0 100n ic=0

VMCU_SRC v_mcu 0 pwl(0 0 2.0m 3.3 150m 3.3)
C142 v_mcu 0 100n ic=0
C143 v_mcu 0 100n ic=0

VONE v_one 0 dc 1.0
VCLAMP v_clamp 0 dc 1.0

* MCU_RESET_N held low until t=5 ms (TPS389001 release delay), then follows +3V3_MCU
V_RST_N mcu_reset_n 0 pwl(0 0 4.95m 0 5.0m 3.3 150m 3.3)

* Firmware GPIO request drives (Hi-Z during 0..6 ms / 0..29 ms; active 3.3V when enabled)
V_DRV_PWR drv_pwr_en 0 pwl(0 0 5.95m 0 6.0m 3.3 85.0m 3.3 85.05m 0 150m 0)
S_GPIO_PWR v_mcu sd_pwr_en drv_pwr_en 0 m_gpio
R146 sd_pwr_en 0 10k
* Inject 20 uA MCU boot leakage / capacitive coupling pulse during 0..5 ms rail ramp
I_LEAK_PWR 0 sd_pwr_en pulse(0 20u 0.5m 10u 10u 2.5m 200m)

V_DRV_IO drv_io_req 0 pwl(0 0 28.95m 0 29.0m 3.3 84.5m 3.3 84.55m 0 150m 0)
S_GPIO_IO v_mcu sd_io_req drv_io_req 0 m_gpio
R147 sd_io_req 0 10k
I_LEAK_IO 0 sd_io_req pulse(0 20u 0.5m 10u 10u 2.5m 200m)

* U104 SN74LVC1G97DBVR (IN1=GND, IN0=SD_PWR_EN, IN2=MCU_RESET_N -> Y = SD_PWR_EN AND MCU_RESET_N)
* Powered from +3V3_MCU (output inactive/tri-state for VCC < 1.2 V; R144=10k PD holds SD_PWR_ON = 0 V)
B_U104_VCC_OK u104_ok 0 v = 0.5 * (1 + tanh(20 * (v(v_mcu) - 1.2)))
B_U104_A u104_a 0 v = 0.5 * (1 + tanh(12 * (v(sd_pwr_en) - 0.5 * max(v(v_mcu), 1.65))))
B_U104_B u104_b 0 v = 0.5 * (1 + tanh(12 * (v(mcu_reset_n) - 0.5 * max(v(v_mcu), 1.65))))
B_U104_Y sd_pwr_on_int 0 v = v(v_mcu) * v(u104_ok) * v(u104_a) * v(u104_b)
R_U104_OUT sd_pwr_on_int sd_pwr_on 50
R144 sd_pwr_on 0 10k

* U105 SN74LVC1G97DBVR (IN1=GND, IN0=SD_IO_REQ, IN2=SD_READY -> Y = SD_IO_REQ AND SD_READY)
B_U105_A u105_a 0 v = 0.5 * (1 + tanh(12 * (v(sd_io_req) - 0.5 * max(v(v_mcu), 1.65))))
B_U105_B u105_b 0 v = 0.5 * (1 + tanh(12 * (v(sd_ready) - 0.5 * max(v(v_mcu), 1.65))))
B_U105_Y sd_io_en_int 0 v = v(v_mcu) * v(u104_ok) * v(u105_a) * v(u105_b)
R_U105_OUT sd_io_en_int sd_io_en 50
R148 sd_io_en 0 10k

* TPS22950CDDCR behavioral model driven by U104 Y (SD_PWR_ON):
* - Controlled slew rate (~2.7 V/ms -> ~1.2 ms 0..3.3 V)
* - Ron = 100 mOhm (worst-case spec)
* - R142 = 2.21k -> ILIM = 0.50 A typ current clamp
B_EN en_norm 0 v = 0.5 * (1 + tanh(20 * (v(sd_pwr_on) - 1.2)))
R_SS en_norm ss_ramp 1k
C_SS ss_ramp 0 420n ic=0
B_VDRV v_drv 0 v = min(v(v_sys), v(v_sys) * v(ss_ramp))

* Current-limited pass element (Ron=100 mOhm, soft current limit 0.50 A)
B_PASS v_drv v_sd i = v(en_norm) * 0.50 * tanh((v(v_drv) - v(v_sd)) / (0.50 * 0.100))

* +3V3_SD island: R143 = 330 ohm bleed + C139 (22 uF) + C140 (100 nF) + DM3AT microSD card (10 uF)
R143 v_sd 0 330
C139 v_sd c139e 22u ic=0
R139_ESR c139e 0 5m
C140 v_sd 0 100n ic=0
C_CARD v_sd ccarde 10u ic=0
R_CARD_ESR ccarde 0 20m

* microSD active 250 mA burst (30..45 ms) + 2 mA idle when powered
I_SD_BURST v_sd 0 pulse(0 250m 30m 50u 50u 15m 200m)
B_SD_IDLE v_sd 0 i = 2m * 0.5 * (1 + tanh(10 * (v(v_sd) - 1.5)))

* TPS3808G30DBVR behavioral model (Vit = 2.80 V, Vhys = 15 mV, CT open -> ~20 ms delay @ 1.12 uA / 18 nF equiv)
R_PU_COMP v_one sd_low_raw 10k
S_COMP sd_low_raw 0 v_sd 0 m_comp

B_CT_CHG 0 ct i = (1 - v(sd_low_raw)) * 1.12u
C_CT ct 0 18n ic=0
S_CT_DIS ct 0 sd_low_raw 0 m_dis
D_CLAMP ct v_clamp m_clamp

R145 v_mcu sd_ready 10k
S_RST1 sd_ready 0 sd_low_raw 0 m_dis
B_CT_LOW ct_low 0 v = 0.5 * (1 + tanh(500 * (1.23 - v(ct))))
S_RST2 sd_ready 0 ct_low 0 m_dis

.control
tran 20u 150m 0 20u uic
let i_sw = v(en_norm) * 0.50 * tanh((v(v_drv) - v(v_sd)) / 0.05)
meas tran v_pwr_on_ramp_max max v(sd_pwr_on) from=0 to=5.9m
meas tran v_io_en_ramp_max max v(sd_io_en) from=0 to=28.9m
meas tran v_io_en_brownout_min min v(sd_io_en) from=50m to=54m
meas tran i_inrush_pk max i_sw from=5.5m to=15m
meas tran t_sd_10 when v(v_sd)=0.33 rise=1
meas tran t_sd_90 when v(v_sd)=2.97 rise=1
meas tran v_sd_ss find v(v_sd) at=29m
meas tran v_sd_burst_min min v(v_sd) from=30m to=45m
meas tran t_ready_rise when v(sd_ready)=1.65 rise=1
meas tran t_sd_cross_2v81 when v(v_sd)=2.815 rise=1
meas tran t_brownout_trip when v(sd_ready)=1.65 fall=1
meas tran v_sd_at_brownout find v(v_sd) at=t_brownout_trip
meas tran t_off_0v3 when v(v_sd)=0.30 fall=1 from=84m to=150m
set wr_singlescale
set wr_vecnames
wrdata out/microsd_power_cycle.dat v(v_sys) v(v_sd) v(sd_ready) v(sd_io_en) v(sd_pwr_on) i_sw
quit
.endc
.end
"""
    vals = run_spice(ngspice_bin, "microsd_power_cycle", netlist)
    v_pwr_on_ramp_max = vals["v_pwr_on_ramp_max"]
    v_io_en_ramp_max = vals["v_io_en_ramp_max"]
    v_io_en_brownout_min = vals["v_io_en_brownout_min"]
    i_inrush_pk = vals["i_inrush_pk"]
    trise_ms = (vals["t_sd_90"] - vals["t_sd_10"]) * 1e3
    v_sd_ss = vals["v_sd_ss"]
    v_sd_burst_min = vals["v_sd_burst_min"]
    ready_delay_ms = (vals["t_ready_rise"] - vals["t_sd_cross_2v81"]) * 1e3
    v_sd_brownout = vals["v_sd_at_brownout"]
    t_discharge_ms = (vals["t_off_0v3"] - 0.085) * 1e3

    assert v_pwr_on_ramp_max <= 0.05, f"Glitch on SD_PWR_ON during rail ramp/reset: {v_pwr_on_ramp_max:.4f} V"
    assert v_io_en_ramp_max <= 0.05, f"Glitch on SD_IO_EN during rail ramp/soft-start: {v_io_en_ramp_max:.4f} V"
    assert v_io_en_brownout_min <= 0.05, f"U105 failed to isolate SD_IO_EN during brownout: {v_io_en_brownout_min:.4f} V"
    assert i_inrush_pk <= 0.55, f"TPS22950 peak inrush exceeded 0.55 A bound: {i_inrush_pk:.4f} A"
    assert 0.5 <= trise_ms <= 5.0, f"TPS22950 10-90% rise time out of range: {trise_ms:.3f} ms"
    assert v_sd_ss >= 3.25, f"+3V3_SD idle voltage too low: {v_sd_ss:.4f} V"
    assert v_sd_burst_min >= 3.10, f"+3V3_SD 250mA burst droop below 3.10 V: {v_sd_burst_min:.4f} V"
    assert 12.0 <= ready_delay_ms <= 28.0, f"TPS3808G30 SD_READY delay out of 12..28 ms spec: {ready_delay_ms:.2f} ms"
    assert 2.70 <= v_sd_brownout <= 2.86, f"TPS3808G30 brownout trip out of spec: {v_sd_brownout:.4f} V"
    assert t_discharge_ms <= 45.0, f"R143=330R discharge exceeded 45 ms (<50 ms spec): {t_discharge_ms:.2f} ms"

    return {
        "pass": True,
        "sd_pwr_on_ramp_max_v": round(v_pwr_on_ramp_max, 5),
        "sd_io_en_ramp_max_v": round(v_io_en_ramp_max, 5),
        "sd_io_en_brownout_min_v": round(v_io_en_brownout_min, 5),
        "i_inrush_peak_a": round(i_inrush_pk, 4),
        "trise_10_90_ms": round(trise_ms, 3),
        "v_sd_idle_v": round(v_sd_ss, 4),
        "v_sd_250ma_burst_min_v": round(v_sd_burst_min, 4),
        "tps3808g30_ready_delay_ms": round(ready_delay_ms, 2),
        "tps3808g30_brownout_trip_v": round(v_sd_brownout, 4),
        "r143_discharge_to_0v3_ms": round(t_discharge_ms, 2),
    }


def main() -> int:
    ngspice_bin = find_ngspice()
    res = test_microsd_power_cycle(ngspice_bin)
    print(json.dumps({"ngspice_bin": ngspice_bin, "test_microsd_power_cycle": res}, indent=2))
    print("PASS: microSD microSD power-cycle SPICE bench verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
