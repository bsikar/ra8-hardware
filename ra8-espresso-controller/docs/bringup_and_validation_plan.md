# Espresso Controller — Bring-Up & Validation Plan (`RA8FW-2088`)

```yaml
purchasing_authorized: false
target_machine: gaggia_e24 (Gaggia Classic E24 SIN035R, 120 VAC / 60 Hz / 1,350 W)
hardware_revision: rev0_phase0_spec_locked
safety_standard: IEC 60335-2-15 PD3 / FR-4 Material Group IIIa
```

> **PROCUREMENT HOLD:** `purchasing_authorized: false` MUST remain locked until all
> Phase 0 specs, all 5 `ngspice` analog/mains/display benches, KiCad HV + UI schematics,
> 0-error/0-warning ERC, 0-error DRC (`>= 8.0 mm` creepage, `>= 6.0 mm` clearance,
> `>= 2.0 mm` milled isolation slot), and human review sign-off are complete.

## 1. Safety & Isolation Pre-Checks (Mandatory Before Power-On)

1. **Reinforced Isolation Barrier Verification:**
   - Confirm `>= 8.0 mm` creepage and `>= 6.0 mm` clearance across the HV mains / SELV
     boundary on both copper layers with `>= 2.0 mm` routed/milled isolation slots under
     `U3` (`MOC3052M`), `U4` (`MOC3063M`), `U5` (`H11AA1M`), and `K1` (`Omron G2RL-1A-E DC5`).
   - Confirm zero forbidden components anywhere on BOM or PCB: **NO `MOC3023`/`MOC3021`/`MOC3022`**,
     **NO `HX711`**, **NO counterfeit Fotek / `SSR-25DA` / `SSR-40DA`**.
   - Perform Hi-Pot / insulation resistance check (`>= 100 MOhm` @ 500 VDC, qualified to 4.0 kVAC).
2. **External Watchdog & Fail-Safe Interlock:**
   - Power SELV logic only via bench 5.0 V current-limited supply (500 mA limit, mains disconnected).
   - Verify `TPS3823-33DBVR` holds `HV_EN` LOW until MCU toggles `WDT_HEARTBEAT_OUT`.
   - Halt MCU via SWD debugger (`ra8_probe --target ra8d2` via CMSIS-DAP / J-Link OB, or SEGGER J-Link on `J4`) and verify `HV_EN` drops `< 0.3 V` within `< 200 ms`, opening
     the 16 A safety relay `K1` and de-energizing all optotriac LEDs and BLDC enable.
3. **Zero-Cross & Sensor Conditioning (SELV Only):**
   - Verify `MAX31865` SPI readback with precision `1000 Ohm` and `1358 Ohm` test resistors
     (`R_REF = 4.02 kOhm` 0.1%) and verify open/short RTD fault flags latch safely.
   - Inject `0.5 V`, `2.75 V`, and `4.5 V` into pressure divider (`10k/20k`) and verify
     `ADC_B` counts and `BAT54S` clamping under simulated `12 V` fault.
   - Verify dry-contact `SW_BREW_N` / `SW_STEAM_N` / `SW_POWER_N` debounce and IEC 60335-1
     power-on `OFF -> ON` edge-arming (latched Brew switch on boot MUST be rejected).
4. **Display Head (`RA8D2` + `CFAF800480E3-050SN` + `ESP32-C6`):**
   - Verify `RA8D2` 2 MB internal SRAM boot (ZERO SDRAM), `ABS07-32.768KHZ-1-T` `VBATT` RTC
     retention across power cycles, and `USB-C` DFU + 10-pin SWD (`J4`, `ra8_probe --target ra8d2`) connectivity.
   - Verify `CFAF800480E3-050SN` (`ST7262` integrated bias) `DISP` pull-down (`R49`) and `TPS61169` CC LED
     backlight PWM dimming (`138.8 mA @ 12.0 V` max via `R38 = 1.47 Ω`, `0 mA` in Standby), plus `EC11` rotary
     encoder (`SW1`) and `SW4`/`SW5` buttons.
5. **Mains Energization (Isolation Transformer + Variac + Current Probe):**
   - Energize `120 VAC / 60 Hz` through an isolation transformer and 15 A HRC fuse (`0216015.MXP`).
   - Confirm Standby mains draw `< 0.50 W` with `K1` physically OPEN and LCD disabled.
   - Confirm `H11AA1` zero-cross pulse width (`0.3..2.2 ms`) and `2x 33k 1W` resistor thermal rise
     (`< 0.25 W` each, `>= 4x` derated).
   - Confirm `BTA16-600BW` + `MOC3052M` + `47R/100nF X2` snubber + `V150LA20AP` MOV commutation
     on ULKA EX5 pump and `BTA08-600BW` + `MOC3063M` on 3-way solenoid stay well below `400 Vpk`.
   - Confirm `Omron G3NA-220B` boiler SSR full-cycle Bresenham modulation with Shades 155 C
     series thermostat and 184 C TCO intact.

## 2. Automated Verification Gates

All gates run in pure Python via `.github/workflows/espresso-ci.yml`:
- `ra8-espresso-controller/scripts/check_espresso_safety.py` (and `--selftest`)
- `ra8-espresso-controller/scripts/check_espresso_pinmux.py` (and `--selftest`)
- `ra8-espresso-controller/scripts/check_espresso_power_budget.py` (and `--selftest`)
- `ra8-espresso-controller/scripts/check_espresso_full_board.py` (and `--selftest`)
- `ra8-espresso-controller/sim/run_all.py` (`5/5` real `ngspice` benches committed in `ra8-espresso-controller/sim/out/results.json`)
