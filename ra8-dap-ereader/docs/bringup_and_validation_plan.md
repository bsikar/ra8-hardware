# Rev 1 Bring-Up & Validation Plan (`RA8HW-98`)

- **Project:** RA8P1 Direct-Drive E-Reader & Portable/Desktop DAC/Amp (`ereader_rev1`)
- **Tracked Work:** `RA8HW-75` / `RA8HW-98`
- **Procurement Gate:** **`purchasing_authorized: false`** — *Zero parts, PCBs, or specialty modules may be purchased until all Rev 1 sign-off gates (`check_full_board.py`, DRC `0` shorts/courtyard overlaps, and explicit user authorization) are complete.*

---

## 1. Pre-Power Visual, X-Ray & Impedance Inspection (Assembled PCBA)

1. **Purchasing & DFM Hold Release:** Confirm `purchasing_authorized` is explicitly set to `true` by the project owner before releasing Gerbers, drill files, CPL, or BOM to fab/PCBA.
2. **16-Layer Stackup & Impedance Coupons:** Verify fab TDR coupon measurements against the 16-layer controlled-impedance stackup (`JLC16161H-3313`: `F.Cu`–`In1.Cu`..`In14.Cu`–`B.Cu`, `1.6028 mm` nominal, ENIG POFV):
   - Single-ended `50 Ω ± 10%` (SDRAM, Octal NOR, SDIO, EPD parallel bus)
   - Differential `90 Ω ± 10%` (USB 2.0 HS `USB_DP`/`USB_DM`, `USBHS_DP`/`USBHS_DM`, `USB_HUB_P2_DP`/`DM`)
   - *(MIPI CSI-2 camera, rear flash `TPS61052`, and `SW305` shutter removed in Rev 1.0 scope update.)*
3. **RF Antenna Keepouts:** Visually verify zero copper, soldermask-covered traces, or ground pours under:
   - `U309` (`ESP32-C6-WROOM-1-N8`) top-left antenna keepout
   - `U405` (`FSC-BT1058`) top-right `13.0 × 10.1 mm` all-layer antenna keepout
4. **BGA289 & Fine-Pitch X-Ray Inspection:** Confirm zero solder bridges or head-in-pillow defects on `U1` (`R7KA8P1KFLCAC#UC0` `0.65 mm` BGA289), `U100` (`IS42S16320F-6BLI` `16-bit` `64 MiB` SDRAM, 54-TFBGA), `U101` (`IS25LX512M-JHLE` `64 MiB` Octal NOR, 24-ball 5×5 BGA), `U400` (`XU316-1024-QF60B-C24`), `U300` (`TPS651851RSLR`), and `U415` (`ES9039Q2M`).
5. **Cold-Resistance Continuity Screen (Unpowered):** Measure resistance to `GND` on every primary and secondary rail test point (`TP3`–`TP6`, `TP200`–`TP218`, `TP200B`–`TP204B`, `TP300`–`TP316`, `TP407`, `TP414`–`TP416`) before applying power. Any rail `< 10 Ω` to `GND` (except uncharged large bulk caps settling) halts bring-up for rework.

---

## 2. Incoming Inspection Checklists (Specialty Modules, `purchasing_authorized: false`)

### 2.1 E Ink Display Assembly (`ED060KHE` / `X-N365-NTX-EPD-0`, `IF200-010-2`)
- [ ] **Visual & Mechanical:** Inspect Carta 1300 glass (`101.8 × 138.4 × 1.94 mm`) for micro-cracks, polarizer scratches, or delamination; verify 3 separate FPC tails (34-pin EPD, 10-pin touch, 6-pin frontlight).
- [ ] **Waterproof Gel & ZIF Cleanliness:** Inspect FPC gold fingers for conformal/waterproof gel residue from donor/service assembly; clean contacts gently with IPA before inserting into `J300` (`FH34S-34S-0.5SH`), `J301` (`FH34SRJ-10S-0.5SH`), and `J302` (`FH34SRJ-6S-0.5SH`).
- [ ] **Open-for-Sample-Receipt Verification (`RA8HW-76`):**
  - [ ] Measure exact pinout orientation and continuity of 34-pin EPD, 10-pin `TT21100` touch, and 6-pin cool/warm frontlight FPCs against `ereader/display_epd.kicad_sch` and `ereader/display_touch_frontlight.kicad_sch`.
  - [ ] Record factory `VCOM` voltage printed on the EPD barcode label (`0 to -5.11 V` range; program into `TPS651851` `0x68` before panel drive).
  - [ ] Measure frontlight LED string `Vf` and current limit at `5–10 mA` bench-limited current (`2x TPS61165DBVR`).

### 2.2 Bluetooth Audio Module (`Feasycom FSC-BT1058`, `U405`)
- [ ] **Package & Pin-1 Orientation:** Verify `52-pin` `13.0 × 26.9 mm` stamp module flatness and shield integrity.
- [ ] **Firmware & License Verification (on breakout/initial power):**
  - [ ] Query `AT+VER` and `AT+A2DPCFG` via UART to verify firmware build and preloaded Qualcomm aptX Adaptive / aptX Lossless keys.
  - [ ] Verify `AT+I2SCFG` clock controller/peripheral behavior and MCLK/BCLK/LRCLK phase alignment with `U400` (`XU316`) and `U408`/`U409` (`SN74CB3Q3253PWR`) I2S mux.
  - [ ] Confirm `BT_SYS_CTRL` (`100 kΩ` PD) and `0 Ω` DNP bypass footprint option if `FSC-BT1058` is omitted during initial audio bring-up.

### 2.3 Rear CSI-2 Camera (`Raspberry Pi Camera Module 3`, `SC1223`, `Sony IMX708`, `J304`)
- [ ] **Optical & Mechanical:** Inspect `Raspberry Pi Camera Module 3` (`SC1223`, `Sony IMX708` 12 MP PDAF sensor + `Dongwoon DW9807` VCM autofocus lens) and 15-pin `1.0 mm` pitch FFC cable (`Wurth 686715100001`).
- [ ] **FPC Contact Orientation:** Confirm bottom-mounted `1-1734248-5` (`J304`) contact side matches the exposed contacts on the RPi Camera Module 3 FFC before powering `CAM_3V3`.
- [ ] **Onboard Clock & I2C Isolation Check:** Confirm `24.000 MHz` onboard XVCLK PLL configuration for `IMX708` (`450 MHz` MIPI DDR clock, 2-lane CSI-2) and I2C ACKs at **`0x1A` (`IMX708`)** and **`0x0C` (`DW9807` VCM AF)** on `IIC1_CAM` across `U328` (`TCA9617BDCUR`, `R366/R367 = 3.3 kΩ` to `+3V3_MCU`, `R391/R392 = 3.3 kΩ` to `CAM_3V3`, `VCCB=EN` to `CAM_3V3` for zero back-power when `CAM_PWR_EN=0`, `ICFER.FMPE=1`).

---

## 3. Staged Bench Bring-Up Sequence (Current-Limited PSU First)

> **Rule:** Never attach the live 2S LiPo pack (`J201`) until Stages 1–4 pass on a bench power supply set to **`7.40 V`, `I_limit = 150 mA`**!

### Staged Bring-Up Isolation Bridges (`0 Ω` Jumpers & OC Shunt)

For first-article bring-up, keep the downstream `0 Ω` / shunt isolation bridges unpopulated (open) until each upstream regulator has been verified unloaded, then populate sequentially:

| Ref | Value / Rating | Net Bridge (`Upstream -> Downstream`) | Bring-Up Role |
| --- | --- | --- | --- |
| **`R299`** | `0 Ω`, `5 A` | `VSYS_RAW` (`TP206`) -> `VSYS` | Isolates `BQ25798` / `VSYS_RAW` from downstream `VSYS` loads during Stage 1/5 bring-up |
| **`R284`** | `0 Ω`, `3 A` | `+3V3_SYS_RAW` -> `+3V3_SYS` (`TP211`) | Verifies `U221` (`TPS62933DRLR`) `3.30 V` regulation unloaded before powering `+3V3_MCU` & digital rails (Stage 3) |
| **`R532`** | `0 Ω`, `3 A` | `+5V0_AUDIO_RAW` -> `+5V0_AUDIO` (`TP414`) | Verifies `U420` (`LT3045IMSE#PBF`) `+5.00 V` unloaded before energizing `ES9039Q2M`/`OPA1612`/`OPA1622` (Stage 7) |
| **`R533`** | `0 Ω`, `3 A` | `-5V0_AUDIO_RAW` -> `-5V0_AUDIO` (`TP415`) | Verifies `U421` (`LT3094EMSE#TRPBF`) `-5.00 V` unloaded before energizing analog audio stages (Stage 7) |
| **`R530`** | `0.020 Ω`, `1%` | `VSYS` -> `VSYS_HP` | Dual-role `LT8582` input isolation bridge & `U453` (`INA180A2`) `>2.5 A` hardware over-current shunt (leave open to isolate entire `LT8582` stage until Stage 7.4) |
| **`R534`** | `0 Ω`, `3 A` | `+12V0_HP_RAW` -> `+12V0_HP` | Verifies `LT8582` Ch1 (`+8.5 V / +12.0 V`) unloaded before powering `OPA1656`/`8× BUF634A` (Stage 7.4) |
| **`R535`** | `0 Ω`, `3 A` | `-12V0_HP_RAW` -> `-12V0_HP` | Verifies `LT8582` Ch2 (`-8.5 V / -12.0 V`) unloaded before powering `OPA1656`/`8× BUF634A` (Stage 7.4) |

### Stage 1 — Always-On Rail (`+3V3_AON`) & Hold-Up (`+3V3_AON_HOLD`)
1. With `R284`, `R530`, `R532`–`R535` open and `R299` populated (after passing `VSYS` cold-resistance check), apply **`7.40 V` (`150 mA` limit)** to `VSYS_RAW` test point `TP206` (with `J201` disconnected and `J200`/`J200B` unplugged).
2. Measure `TP210` (`+3V3_AON` from `U220` `TPS7A1633DGNR`): expect **`3.30 V ± 0.10 V`**, quiescent draw `< 2 mA`.
3. Measure `TP215` (`+3V3_AON_HOLD` via `U230` `LM66100DCKR`): expect **`3.30 V ± 0.10 V`**.

### Stage 2 — `TPS3700` Hardware UVLO & Pushbutton Latch (`U231` / `U232` / `U233`)
1. Probe `TP216` (`VSYS_UVLO_SENSE`, `154 kΩ / 10.0 kΩ` `0.1%` divider): expect **`0.451 V`** at `VSYS = 7.40 V`.
2. Sweep bench supply down slowly from `7.40 V` -> `6.00 V`:
   - Confirm `TPS3700DDCR` (`U231`) trips cleanly at **`~6.47 V`** (and strictly `> 6.26 V` across corners), pulling `MAIN_PWR_EN` (`TP217`) LOW.
3. Restore bench supply to `7.40 V` (`I_limit = 300 mA`). Confirm `TP217` (`MAIN_PWR_EN`, `U232.6` `EN`) remains **`0.0 V`** before pressing `SW304` (`POWER_SW_PB_N`), while `TP218` (`POWER_OFF_H`) reads `~3.3 V`. Press `SW304` and verify `LTC2954ITS8-1` (`U232`) latches **`MAIN_PWR_EN` (`TP217`) HIGH (`~3.3 V`)** and drives **`POWER_OFF_H` (`TP218`) LOW (`0.0 V`)**.
   - **Signal Distinction (`POWER_BUTTON_N` vs `MAIN_PWR_EN`):** `MAIN_PWR_EN` (`U232.6`, `TP217`) is the active-high system rail enable; `POWER_BUTTON_N` (`U232.5` `~INT`, open-drain with `R294` `10 kΩ` pull-up to `+3V3_AON_HOLD`, wired to `RA8P1` `P303/B6` `IRQ4-DS`) is an **active-low** interrupt/wake signal pulsed LOW when `SW304` is pressed and does **not** drive the buck enables.

### Stage 3 — Main Digital Rails (`+3V3_SYS` -> `+3V3_MCU` / `+1V8_SYS` / `+5V0_PERIPH`)
1. With `MAIN_PWR_EN` HIGH and `R284` initially open, verify `U221` (`TPS62933DRLR`) `+3V3_SYS_RAW` regulates cleanly at **`3.30 V ± 0.10 V`**, then bridge **`R284`** (`0 Ω, 3 A`) and verify `TP211` (`+3V3_SYS`): **`3.30 V ± 0.10 V`**.
2. Verify `TP212` / `TP5` (`+3V3_MCU` post-`FB200`): **`3.30 V ± 0.10 V`**, and `TP213` (`+1V8_SYS`, `U222` `TPS629210DRLR`): **`1.80 V ± 0.09 V`**.
3. Hold `SW304` (`~6.5 s` PDT) or assert `POWER_KILL_N` LOW (`U232.8` `~KILL`, open-drain via `RA8P1` `P207/A17` or `Q225`) to verify `MAIN_PWR_EN` (`TP217`) latches OFF, `TP218` (`POWER_OFF_H`) returns HIGH (`~3.3 V`), and `22 Ω` (`R276`) active discharge bleeds `+3V3_SYS` cleanly.
   - **CRITICAL WARNING — `TP218` (`POWER_OFF_H`) IS OBSERVATION-ONLY:** `TP218` is **actively push-pull driven by `U233.4`** (`74LVC1G14GW,125` Schmitt inverter). **NEVER drive or short `TP218` externally** — external forcing contends directly with `U233.4`'s CMOS output stage and risks permanent IC damage. To force power-off on the bench, hold `SW304` or pull `POWER_KILL_N` (`U232.8`) LOW.

### Stage 4 — `RA8P1` Core Regulator (`MCU_VCORE`), Reset, SWD Attach & USB-C DFU
1. Verify `U1` (`RA8P1`) internal buck (`L1`, `TP3` `MCU_VCORE` / `TP4` `GND`) settles cleanly (`~1.0–1.1 V`), `U2` (`TPS389001DSET`) releases `MCU_RESET_N` (`TP8` / `TP9` `GND`) HIGH, and `Y1` (`24 MHz`) / `Y2` (`32.768 kHz`) oscillate cleanly.
2. Attach an SWD probe (`ra8_probe --target ra8p1` via CMSIS-DAP / J-Link OB, or SEGGER J-Link) to `J1` (`20021221-00010C4LF`, 10-pin 1.27 mm Cortex debug); verify:
   - `RA8P1` SWD IDCODE readback.
   - **`IS42S16320F-6BLI` (`U100`, `16-bit` SDRAM, `DQ0..15`, `DQM0..1`, `64 MiB`)** full address/data walking-bit memory test.
   - **`IS25LX512M-JHLE` (`U101`, `64 MiB` Octal NOR)** JEDEC ID readback (**ISSI Manufacturer ID `0x9D`**; verified 24-ball 5×5 BGA pinout: `B2=CLK (C)`, `C2=CS# (S#)`, `C3=DQS`, `A4=RESET#`, `A5=ERR#` open-drain ECC interrupt).
3. **USB-C ROM Boot / DFU (Port A `J200` ONLY):** To enter `RA8P1` SCI/USB ROM boot mode, short `TP2` (`BOOT_SERVICE`, `MCU_BOOT_MD` to `GND`) while pulsing `TP1` (`RESET_SERVICE`). **Connect the host USB cable ONLY to USB-C Port A (`J200`)** — before firmware configures GPIOs, `USB_PORT_SEL` (`PC10/M5`) is pulled **LOW** by `R240B` (`100 kΩ`), locking the Stage-1 USB 2.0 crossbar `U208` (`TS3USB221ARSER`, `S=0`) exclusively to **Port A (`J200`)**. Port B (`J200B`) is only routable after firmware boots and drives `USB_PORT_SEL` HIGH.

### Stage 5 — Dual USB-C PD 3.1 (`J200` / `J200B`), Wet-Port & 2S Charger (`U201`/`U201B` / `U213` / `J201`)
1. **Port A (`J200` / `U201` `0x20` / `U202` `0x50`):** Connect USB-C to Port A (`J200`) with bench supply removed: verify `VBUS_IN` (`TP200`), `LDO_3V3` (`TP202`), and `PD_CC1` (`TP203`) boot `U201` (`TPS25751SRSMR`) from `CAT24C512WI-GT3` (`U202` `0x50`) over private `I2C_PD_LOCAL`.
2. **Port B (`J200B` / `U201B` `0x21` / `U202B` `0x50`):** Repeat on USB-C Port B (`J200B`), probing **`TP200B` (`VBUS_B_IN`)**, **`TP201B` (`VBUS_PROT`)**, **`TP202B` (`LDO_3V3_B`)**, **`TP203B` (`PD_CC1`)**, **`TP204B` (`SBU1_PROT`)**, and **`TP219C` (`GND`)** to confirm `U201B` boots cleanly from `U202B` (`0x50`) over private `I2C_PDB_LOCAL` and negotiates PD independently.
3. **Wet-Port HW Inhibit Test (Dry vs Simulated Wet SBU on Both Ports):** Verify `SBU1_PROT` (`TP204` on Port A, `TP204B` on Port B) idles high (`~2.97 V` dry) and `VBUS_PROT` (`TP201` / `TP201B`) passes; apply `10 kΩ` shunt from `SBU1` to `GND` and verify `TPS25751` clamps `GATE_VBUS`/`GATE_VSYS` OFF (`< 0.5 V`), pulls `CHG_CE_N` HIGH, and asserts `WET_PORT_FAULT_N` (Port A) / `WET_PORT_B_FAULT_N` (Port B) independently of `RA8P1`.
4. Verify `USB2512B-AEZG` (`U203`, `+3V3_USB`) enumerates both Port 1 (`RA8P1` USBHS) and Port 2 (`XU316` UAC2) simultaneously on Port A (`J200`, default `USB_PORT_SEL=0`), and verify software switching to Port B (`J200B`) when firmware drives `USB_PORT_SEL=1`.
5. Connect 2S pack (`J201` + `Semitec 104JT-025` NTC `R250`, probing `TP205`–`TP209`) only after verifying `S-8252AAG` (`U210`), `BQ29209` (`U211`), `MAX17261` (`U212` `0x36`), and `BQ25798` (`U213` `0x6B`) telemetry and NTC `0–45 °C` charge inhibit.

### Stage 6 — Peripheral Rails (`+5V0_PERIPH`, EPD, Touch, Frontlight, Camera, Wi-Fi)
1. Enable `PERIPH_5V_EN` and verify `TP214` (`+5V0_PERIPH`): **`5.00 V ± 0.15 V`**, and `TP316` (`+3V3_EPD_LOGIC`): **`3.30 V ± 0.10 V`**.
2. Enable `EPD` (`U300` `TPS651851` `0x68` via `U301` `TCA9617BDCUR` I2C bus repeater (`0 Ω` `R378`), with panel disconnected first): confirm monotonic turn-on order `VNEG (-15 V, TP301)` -> `VEE (-20 V, TP303)` -> `VPOS (+15 V, TP300)` -> `VDDH (+22 V, TP302)` and `VCOM` (`TP304`), plus discharge `< 0.5 V` before plugging `ED060KHE`.
3. Bring up `TT21100` (`0x24` via `U304` `PCA9306DCUR`), `ESP32-C6` (`U309` SDIO/UART, `TP310`–`TP312`), `microSD` (`J100`), `RPi Camera Module 3` (`IMX708` `0x1A` + `DW9807` VCM `0x0C` via `U328` `TCA9617BDCUR`, `24 MHz` onboard osc, `TP313` `CAM_3V3`, `TP6` `+1V8_MIPI_HOST`, `TP314` `CAM_PWUP`, 2-lane CSI-2), and `TPS61052` (`0x33`, verifying POR shutdown `0.3 µA` before strobe).

### Stage 7 — Audio Digital (`1.8 V` xTAG), Quiet `±5V0_AUDIO` Rails & Headphone DC-Fault Guard
1. Enable `AUDIO_DIG_EN` & `XU_CORE_EN` (`+0V9_XU316` `0.90 V`, `TP404` `XU_CORE_PG` + `+3V3_AUDIO_DIG` `3.30 V`); verify `Y401` (`45.1584 MHz`) / `Y402` (`49.152 MHz`) clock switching and I2C readback of `XU316` (`0x42`) & `TLV320ADC5120` (`0x4E`) via `U404` (`TCA9617BDCUR`, `0 Ω` `R556`) and `ES9039Q2M` (`0x48`) via B-to-A chained `U404` + `U424` (`TCA9617BDCUR`, `0 Ω` `R559`, enabled once `+3V3_DAC_AVCC` is up).
   - **`XU316` `1.8 V` xTAG JTAG Bench Probe Pads (`VDDIOB18` — DO NOT CONNECT A `3.3 V` PROBE!):** For initial `XU316` QSPI boot-flash programming/debug, use a **`1.8 V`-referenced** xTAG probe across **`TP400` (`XU_TDI`), `TP401` (`XU_TDO`), `TP402` (`XU_TMS`), `TP403` (`XU_TCK`), `TP409` (`XU_RESET_N_1V8`)**, with **`1.8 V` VTref on `TP407` (`+1V8_SYS`)** and **`GND` return on `TP408`**.
2. **Pre-DAC/Amp Quiet Rail Verification (`±5V5_AUDIO_PRE` / `±5V0_AUDIO` / `+3V3_DAC_AVCC`):**
   - With `R532` and `R533` (`0 Ω, 3 A`) initially open, enable `AUDIO_AUX_EN` and verify `U418` (`TPS629210DRLR`, `+5V5_AUDIO_PRE` = `+5.436 V` nom) and `U419` (`TPS63700DRCR`, `-5V5_AUDIO_PRE` = `-5.495 V` nom, replacing `TPS63710` for full inverting duty headroom at `VIN = +5.44 V`) stay solidly in regulation under `140–150 mA` load.
   - Verify `U420` (`LT3045IMSE#PBF`, `+5V0_AUDIO_RAW` = `+5.00 V ± 0.05 V`, `500 mA` rated) and `U421` (`LT3094EMSE#TRPBF`, `-5V0_AUDIO_RAW` = `-5.00 V ± 0.05 V`) unloaded, then populate **`R532`** / **`R533`** and verify `TP414` (`+5V0_AUDIO`), `TP415` (`-5V0_AUDIO`), and `U422` (`LT3042IMSE#PBF`, `TP416` `+3V3_DAC_AVCC` = `3.30 V ± 0.05 V`, `GND` at `TP417`).
3. **4-Leg DC Fault Guard (`U441`/`U442` `LM339` & `K400..K403` `G6K-2F-Y`):**
   - With no headphones plugged in, inject `+1.5 V` / `-1.5 V` test fault at amp output node and confirm `AUDIO_FAULT_N` trips `< 10 ms` and opens `K400..K403` relays before connecting `3.5 mm` (`J401`) or `4.4 mm` (`J402`) loads.
4. **Desktop Balanced Mode (`±8.5 V / ±12.0 V` via `LT8582`):**
   - Populate **`R530`** (`0.020 Ω, 1%` OC shunt / isolation bridge) with `R534` and `R535` (`0 Ω, 3 A`) initially open.
   - Verify `AUDIO_DESK_EN` is **allowed on 2S Battery, 5 V USB, and USB-PD** (not restricted to `PD_PWR_GOOD`) and is hardware-gated via `U458` by **`AUDIO_OUT_SEL = HIGH` (`4.4 mm` `J402` selected via `K404`/`K405`), `AUDIO_FAULT_N = HIGH` (DC-offset + `>2.5 A` OC latch via `R530` / `U453 INA180A2` / `U454 LM393`), `AUDIO_THERM_ALERT_N = HIGH` (`TMP1075 0x49`), and `MAIN_PWR_EN = HIGH`**.
   - Confirm `LT8582` Ch1/Ch2 output `±8.5 V` (`AUDIO_HP_RAIL_SEL=0`) and `±12.0 V` (`AUDIO_HP_RAIL_SEL=1`) cleanly unloaded, then populate **`R534`** and **`R535`** to energize the `2× OPA1656 + 8× BUF634A` desktop balanced stage.

---

## 4. Thermal & DC-Fault Bench Validation Procedure

| Test Case | Stimulus / Load | Pass Criteria (per `specs/power_budget.json` & `audit_power_and_thermal.md`) |
| --- | --- | --- |
| **12 dB Crest Music (`32 Ω`, `±8.5 V`)** | `1.5 W/ch` peak BTL (`6.93 Vrms` diff), both channels, `25 °C` & `35 °C` chamber | Steady `T_case <= 45 °C` (`25 °C` amb) / `<= 55 °C` (`35 °C` amb); zero `BUF634A` thermal shutdown |
| **Sustained `0 dBFS` Sine Thermal Foldback** | Continuous `1 kHz 0 dBFS` sine into `32 Ω` BTL (`±8.5 V`) | Firmware thermal monitor triggers step-down to `±5.0 V` at `T_board >= 50 °C`, clamping steady `T_case <= 52 °C` |
| **High-Z Desktop (`300 Ω`, `±12.0 V`)** | Continuous `400–500 mW/ch` (`10.95–12.25 Vrms` diff), both channels | Continuous-safe without foldback: `T_case <= 52.6 °C` at `35 °C` ambient |
| **DC Offset Fault Injection** | Inject `+4.5 V` / `-2.5 V` fault on each BTL leg (`L+, L-, R+, R-`) | `LM339` window trips `< 6 ms`, `K400..K403` open immediately, `AUDIO_FAULT_N` latches LOW |
| **Wet-Port / VBUS OVP** | `10 kΩ` SBU1/2 leak + `24 V` VBUS surge | Hardware `SiS412DN` gate clamp cuts `VBUS_PROT` `< 1 ms`; `BQ25798` `CHG_CE_N` inhibited |
