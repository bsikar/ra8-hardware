# RA8 Espresso Hardware (`ra8-espresso-controller/`)

Two-board hardware architecture for the **Gaggia Classic E24 (`SIN035R`, `gaggia_e24` profile — `120 VAC / 60 Hz / 1,350 W`)** built around the dual-core **Renesas RA8D2 (`R7KA8D2KFLCAC`, 289-BGA, 2 MB on-chip SRAM, ZERO external SDRAM)** + **ESP32-C6-WROOM-1-N8** + **5.0-inch `CFAF800480E3-050SN` Non-Touch Parallel RGB IPS TFT** (`EC11` rotary push-encoder + `SW4`/`SW5` buttons).

> **Multi-Device Repo Layout:** `ra8-espresso-controller/` sits side-by-side with `ra8-dap-ereader/` in `bsikar/ra8-hardware`, sharing root `libs/` while keeping all schematics, PCBs, specs, SPICE benches, and CI completely isolated.
> **Zero MATLAB & Zero Hardware Purchases:** Pure JSON specs, real batch `ngspice` simulations, and Python verification gates only. Procurement remains locked (`purchasing_authorized: false` in `ra8-espresso-controller/docs/bringup_and_validation_plan.md`).

## Directory Structure

| Path | Contents |
|---|---|
| `ra8-espresso-controller/specs/pinmux.json` | Complete 289-BGA `RA8D2` pin allocation (0 conflicts, 0 SDRAM pins; `GLCDC` 5.0" IPS + `ESP32-C6` + `MAX31865` + `ADC_B` pressure + `H11AA1` ZCD + `POEG`/HV + switches + `TPS3823` WDI + `ABS07` RTC + USB-C DFU + SWD + DNP `NAU7802` + `EC11` encoder & `SW4`/`SW5`) |
| `ra8-espresso-controller/specs/power_budget.json` | 120 V / 60 Hz / 1,350 W AC loads + IEC 60335-1 5 V / 3 A SELV PSU (`RECOM RAC15-05SK` / `Mornsun LD15-23B05R2`, 2x derated @ 75 C, `< 0.5 W` standby) + 3.3 V MCU/radio + `CFAF800480E3-050SN` integrated `ST7262` LCD bias + `12 V / 138.8 mA` CC LED backlight |
| `ra8-espresso-controller/specs/bom_sourcing.json` | Complete Phase 0 BOM with zero blank fields, IEC 60335-2-15 PD3 isolation rules (`>= 8.0 mm` creepage, `>= 6.0 mm` clearance, `>= 2.0 mm` milled slot), and hard forbidden-part list (`MOC3023`, `HX711`, Fotek SSRs) |
| `ra8-espresso-controller/sim/` | 5 real `ngspice` batch benches (`ac_zerocross`, `triac_snubber`, `safety_interlock`, `sensors`, `display_bias`) + `spice_harness.py` + `run_all.py` + committed `out/results.json` |
| `ra8-espresso-controller/scripts/` | Python automated audit gates (`check_espresso_safety.py`, `check_espresso_pinmux.py`, `check_espresso_power_budget.py`, `check_espresso_full_board.py`), each supporting `--selftest` |
| `ra8-espresso-controller/docs/bringup_and_validation_plan.md` | Staged SELV -> HV bring-up checklist and mandatory `purchasing_authorized: false` gate |

## Running Verification Locally

```powershell
# Run all 5 real ngspice benches (auto-discovers ngspice_con.exe / ngspice)
py -3 ra8-espresso-controller/sim/run_all.py

# Run all Python audit gates and negative/positive self-tests
py -3 ra8-espresso-controller/scripts/check_espresso_safety.py --selftest
py -3 ra8-espresso-controller/scripts/check_espresso_pinmux.py --selftest
py -3 ra8-espresso-controller/scripts/check_espresso_power_budget.py --selftest
py -3 ra8-espresso-controller/scripts/check_espresso_full_board.py --selftest
py -3 ra8-espresso-controller/scripts/check_espresso_full_board.py
```
