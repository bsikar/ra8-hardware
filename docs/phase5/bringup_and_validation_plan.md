# Phase 5 Bring-Up & Validation Plan (`RA8HW-98`)

- **Project:** RA8P1 Direct-Drive E-Reader & Portable/Desktop DAC/Amp (`ereader_rev1`)
- **Epic / Task:** `RA8HW-75` / `RA8HW-98`
- **Procurement Gate:** **`purchasing_authorized: false`** — *Zero parts, PCBs, or specialty modules may be purchased until all Phase 5 sign-off gates (`check_full_board.py`, DRC `0` shorts/courtyard overlaps, and explicit user authorization) are complete.*

---

## 1. Pre-Power Visual, X-Ray & Impedance Inspection (Assembled PCBA)

1. **Purchasing & DFM Hold Release:** Confirm `purchasing_authorized` is explicitly set to `true` by the project owner before releasing Gerbers, drill files, CPL, or BOM to fab/PCBA.
2. **8-Layer Stackup & Impedance Coupons:** Verify fab TDR coupon measurements against the 8-layer controlled-impedance stackup (`F.Cu`–`In1.Cu`–`In2.Cu`–`In3.Cu`–`In4.Cu`–`In5.Cu`–`In6.Cu`–`B.Cu`, `1.6 mm` nominal, ENIG):
   - Single-ended `50 Ω ± 10%` (SDRAM, Octal NOR, SDIO, EPD parallel bus)
   - Differential `90 Ω ± 10%` (USB 2.0 HS `USB_DP`/`USB_DM`, `USBHS_DP`/`USBHS_DM`, `USB_HUB_P2_DP`/`DM`)
   - Differential `100 Ω ± 10%` (MIPI CSI-2 `LANE0/1`, `MIPI_CLK`)
3. **RF Antenna Keepouts:** Visually verify zero copper, soldermask-covered traces, or ground pours under:
   - `U309` (`ESP32-C6-WROOM-1-N8`) top-left antenna keepout
   - `U405` (`FSC-BT1058`) top-right `13.0 × 10.1 mm` all-layer antenna keepout
4. **BGA289 & Fine-Pitch X-Ray Inspection:** Confirm zero solder bridges or head-in-pillow defects on `U1` (`R7KA8P1KFLCAC#UC0` `0.65 mm` BGA289), `U101` (`S28HL01GTFPBHI030` BGA-24), `U400` (`XU316-1024-QF60B-C24`), `U300` (`TPS651851RSLR`), and `U415` (`ES9039Q2M`).
5. **Cold-Resistance Continuity Screen (Unpowered):** Measure resistance to `GND` on every primary and secondary rail test point (`TP200..TP218`) before applying power. Any rail `< 10 Ω` to `GND` (except uncharged large bulk caps settling) halts bring-up for rework.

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
  - [ ] Verify `AT+I2SCFG` clock master/slave behavior and MCLK/BCLK/LRCLK phase alignment with `U400` (`XU316`) and `U408`/`U409` (`SN74CB3Q3253PWR`) I2S mux.
  - [ ] Confirm `BT_SYS_CTRL` (`100 kΩ` PD) and `0 Ω` DNP bypass footprint option if `FSC-BT1058` is omitted during initial audio bring-up.

### 2.3 Rear CSI-2 Camera (`Digilent Pcam 5C`, `410-358`, `J304`)
- [ ] **Optical & Mechanical:** Inspect `OV5640` module, M12 lens (`SJ2718-650`), and 15-pin `1.0 mm` pitch FFC cable (`Wurth 686715100001`).
- [ ] **FPC Contact Orientation:** Confirm bottom-mounted `1-1734248-5` (`J304`) contact side matches the exposed contacts on the Pcam 5C FFC before powering `CAM_3V3`.
- [ ] **Onboard Clock & SCCB Check:** Confirm `12.000 MHz` onboard XVCLK PLL configuration (not `24 MHz`) and `0x3C` I2C ACK on `IIC1` (`1.5 kΩ` pull-ups to `3.3 V`).

---

## 3. Staged Bench Bring-Up Sequence (Current-Limited PSU First)

> **Rule:** Never attach the live 2S LiPo pack (`J201`) until Stages 1–4 pass on a bench power supply set to **`7.40 V`, `I_limit = 150 mA`**!

### Stage 1 — Always-On Rail (`+3V3_AON`) & Hold-Up (`+3V3_AON_HOLD`)
1. Apply **`7.40 V` (`150 mA` limit)** to `VSYS` test point `TP206` (with `J201` disconnected and `J200` unplugged).
2. Measure `TP210` (`+3V3_AON` from `U220` `TPS7A1633DGNR`): expect **`3.30 V ± 0.10 V`**, quiescent draw `< 2 mA`.
3. Measure `TP215` (`+3V3_AON_HOLD` via `U230` `LM66100DCKR`): expect **`3.30 V ± 0.10 V`**.

### Stage 2 — `TPS3700` Hardware UVLO & Pushbutton Latch (`U231` / `U232`)
1. Probe `TP216` (`VSYS_UVLO_SENSE`, `154 kΩ / 10.0 kΩ` `0.1%` divider): expect **`0.451 V`** at `VSYS = 7.40 V`.
2. Sweep bench supply down slowly from `7.40 V` -> `6.00 V`:
   - Confirm `TPS3700DDCR` (`U231`) trips cleanly at **`~6.47 V`** (and strictly `> 6.26 V` across corners), pulling `MAIN_PWR_EN` (`TP217`) LOW.
3. Restore bench supply to `7.40 V` (`I_limit = 300 mA`). Confirm `TP217` (`MAIN_PWR_EN`) remains **`0.0 V`** before pressing `SW304` (`POWER_SW_PB_N`), then press `SW304` and verify `LTC2954ITS8-1` (`U232`) asserts `POWER_BUTTON_N` / `MAIN_PWR_EN` HIGH (`~3.3 V`).

### Stage 3 — Main Digital Rails (`+3V3_SYS` -> `+3V3_MCU` / `+1V8_SYS` / `+5V0_PERIPH`)
1. With `MAIN_PWR_EN` HIGH, verify `TP211` (`+3V3_SYS`, `U221` `TPS62933DRLR`): **`3.30 V ± 0.10 V`**.
2. Verify `TP212` (`+3V3_MCU` post-`FB200`): **`3.30 V ± 0.10 V`**, and `TP213` (`+1V8_SYS`, `U222` `TPS629210DRLR`): **`1.80 V ± 0.09 V`**.
3. Hold `SW304` (`~6.5 s` PDT) or assert `POWER_KILL_N` (`TP218` `POWER_OFF_H`) to verify `MAIN_PWR_EN` latches OFF and `22 Ω` active discharge bleeds `+3V3_SYS` cleanly.

### Stage 4 — `RA8P1` Core Regulator (`MCU_VCORE`), Reset & SWD Attach
1. Verify `U1` (`RA8P1`) internal buck (`L1`, `MCU_VCORE`) settles cleanly (`~1.0–1.1 V`), `U2` (`TPS389001DSET`) releases `MCU_RESET_N` HIGH, and `Y1` (`24 MHz`) / `Y2` (`32.768 kHz`) oscillate cleanly.
2. Attach J-Link / SWD probe to `J1` (`20021121-00010T4LF`, 10-pin Cortex debug); verify `RA8P1` SWD IDCODE readback, `AS4C16M32SC-7TIN` (`U100`) SDRAM memory test, and `S28HL01GTFPBHI030` (`U101`) Octal NOR ID read (`0x34`).

### Stage 5 — USB-C PD 3.1, Wet-Port & 2S Charger (`J200` / `U201` / `U213` / `J201`)
1. Connect USB-C (`J200`) with bench supply removed: verify `LDO_3V3` (`TP202`) boots `U201` (`TPS25751SRSMR`) from `CAT24C512WI-GT3` (`U202` `0x50`) over private `I2C_PD_LOCAL`.
2. **Wet-Port HW Inhibit Test (Dry vs Simulated Wet SBU):** Verify `SBU1_PROT` (`TP204`) idles high (`~2.97 V` dry) and `VBUS_PROT` (`TP201`) passes; apply `10 kΩ` shunt from `SBU1` to `GND` and verify `TPS25751` clamps `GATE_VBUS`/`GATE_VSYS` OFF (`< 0.5 V`), pulls `CHG_CE_N` HIGH, and asserts `WET_PORT_FAULT_N` independently of `RA8P1`.
3. Verify `USB2512B-AEZG` (`U203`, `+3V3_USB`) enumerates both Port 1 (`RA8P1` USBHS) and Port 2 (`XU316` UAC2) simultaneously.
4. Connect 2S pack (`J201` + `Semitec 104JT-025` NTC `R250`) only after verifying `S-8252AAG` (`U210`), `BQ29209` (`U211`), `MAX17261` (`U212` `0x36`), and `BQ25798` (`U213` `0x6B`) telemetry and NTC `0–45 °C` charge inhibit.

### Stage 6 — Peripheral Rails (`+5V0_PERIPH`, EPD, Touch, Frontlight, Camera, Wi-Fi)
1. Enable `PERIPH_5V_EN` and verify `TP214` (`+5V0_PERIPH`): **`5.00 V ± 0.15 V`**.
2. Enable `EPD` (`U300` `TPS651851` `0x68` with panel disconnected first): confirm monotonic turn-on order `VNEG (-15 V)` -> `VEE (-20 V)` -> `VPOS (+15 V)` -> `VDDH (+22 V)` and discharge `< 0.5 V` before plugging `ED060KHE`.
3. Bring up `TT21100` (`0x24` via `PCA9306`), `ESP32-C6` (`U309` SDIO/UART), `microSD` (`J100`), `Pcam 5C` (`0x3C` CSI-2), and `TPS61052` (`0x33`, verifying POR shutdown `0.3 µA` before strobe).

### Stage 7 — Audio Digital, Quiet `±5V0_AUDIO` Rails & Headphone DC-Fault Guard
1. Enable `AUDIO_DIG_EN` & `XU_CORE_EN` (`+0V9_XU316` `0.90 V` + `+3V3_AUDIO_DIG` `3.30 V`); verify `Y401` (`45.1584 MHz`) / `Y402` (`49.152 MHz`) clock switching and `ES9039Q2M` (`0x48`) register readback.
2. **Pre-DAC/Amp Rail Verification (`±5V5_AUDIO_PRE` / `±5V0_AUDIO`):**
   - Check `U418` (`+5V5_AUDIO_PRE`) and `U419` (`TPS63710DRRR` `-5V5_AUDIO_PRE`) **under load** before enabling `U420`/`U421` (`LT3042`/`LT3094`); note the Phase 4 ECO audit item (`TPS63710` `D_max = 70%` duty margin at `VIN = +5.5 V` -> `-5.5 V` — verify `-5V5_AUDIO_PRE` dropout margin under `140 mA` load and confirm `-5V0_AUDIO` stays `-5.00 V ± 0.05 V`).
3. **4-Leg DC Fault Guard (`U441`/`U442` `LM339` & `K400..K403` `G6K-2F-Y`):**
   - With no headphones plugged in, inject `+1.5 V` / `-1.5 V` test fault at amp output node and confirm `AUDIO_FAULT_N` trips `< 10 ms` and opens `K400..K403` relays before connecting `3.5 mm` (`J401`) or `4.4 mm` (`J402`) loads.
4. **Desktop Balanced Mode (`±8.5 V / ±12.0 V` via `LT8582`):** Verify `AUDIO_DESK_EN` is interlocked with `PD_PWR_GOOD` (`>= 9 V / 15 V` PD profile).

---

## 4. Thermal & DC-Fault Bench Validation Procedure

| Test Case | Stimulus / Load | Pass Criteria (per `specs/power_budget.json` & `audit_power_and_thermal.md`) |
| --- | --- | --- |
| **12 dB Crest Music (`32 Ω`, `±8.5 V`)** | `1.5 W/ch` peak BTL (`6.93 Vrms` diff), both channels, `25 °C` & `35 °C` chamber | Steady `T_case <= 45 °C` (`25 °C` amb) / `<= 55 °C` (`35 °C` amb); zero `BUF634A` thermal shutdown |
| **Sustained `0 dBFS` Sine Thermal Foldback** | Continuous `1 kHz 0 dBFS` sine into `32 Ω` BTL (`±8.5 V`) | Firmware thermal monitor triggers step-down to `±5.0 V` at `T_board >= 50 °C`, clamping steady `T_case <= 52 °C` |
| **High-Z Desktop (`300 Ω`, `±12.0 V`)** | Continuous `400–500 mW/ch` (`10.95–12.25 Vrms` diff), both channels | Continuous-safe without foldback: `T_case <= 52.6 °C` at `35 °C` ambient |
| **DC Offset Fault Injection** | Inject `+4.5 V` / `-2.5 V` fault on each BTL leg (`L+, L-, R+, R-`) | `LM339` window trips `< 6 ms`, `K400..K403` open immediately, `AUDIO_FAULT_N` latches LOW |
| **Wet-Port / VBUS OVP** | `10 kΩ` SBU1/2 leak + `24 V` VBUS surge | Hardware `SiS412DN` gate clamp cuts `VBUS_PROT` `< 1 ms`; `BQ25798` `CHG_CE_N` inhibited |
