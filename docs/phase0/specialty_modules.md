# Phase 0 Specialty Modules, USB-C Hub & Headphone Amp Interface Lock (`RA8HW-76` Audited)

**Status:** Audited Phase 0 paper verification & electrical interface lock (NO purchasing executed; ordering deferred to Phase 5 / `RA8HW-98`).
**Audit Trade Study:** [`docs/phase0/audit_modules_and_audio.md`](./audit_modules_and_audio.md)
**Machine-Readable Spec:** [`specs/specialty_modules.json`](../../specs/specialty_modules.json)
**Date:** 2026-12-14  

---

## Executive Summary Table

| Subsystem | Locked Qty-1 Module / IC | Qty-1 Buy Channel & Price | Interface & Pin Count | Logic I/O | Rails & Max Current | 7-bit I2C Addr |
|---|---|---|---|---|---|---|
| **Display (EPD)** | **E Ink `VD1405-FOH (ED060KHE)`** (6.0" Carta 1300, `1072×1448`, 16-gray) | [iFixit `X-N365-NTX-EPD-0`](https://www.ifixit.com/products/kobo-clara-bw-n365-screen-assembly-genuine) (`IF200-010-2`, **$104.99**, in stock) | 8-bit parallel EPD (`34`-pin 0.5 mm `FH34S-34S-0.5SH(50)`), 17 MCU signals + HV PMIC (`TPS651851`) | **3.3 V** | `VDD`: 3.3 V (25 mA alloc); `VSH`/`VSL`: ±15 V (200 mA PMIC cap); `VGH`/`VEE`: +22 V / -20 V (15 mA PMIC cap); `VCOM`: 0 to -5.11 V | `0x68` (`TPS651851`) |
| **Touch (Laminated)** | **Parade `TT21100-56LQI44`** (factory-laminated on `ED060KHE`) | Included in `X-N365-NTX-EPD-0` | I2C + `INT` + `XRES` (`8`-contact flex / `10`-pin 0.5 mm `FH34SRJ-10S-0.5SH(50)`) | **1.8 V** *(`PCA9306DCUR` + 2× `SN74AXC1T45`)* | `VDD_TOUCH_1V8`: 1.8 V (20 mA typ / **50 mA max**); `VDDA_TP`: 3.3 V (15 mA typ / **18 mA max**) | **`0x24`** |
| **Frontlight (Laminated)** | Dual-channel Warm + Cool LED guide (factory-laminated on `ED060KHE`) | Included in `X-N365-NTX-EPD-0` | `6`-pin 0.5 mm FPC (Cool: 7 LEDs; Warm: 6 LEDs) | Analog / Boost LED driver (`2× TPS61165` PWM) | Topology & exact `Vf`/`If` **`open_for_sample_receipt`** (provisional **≤1.2 W** boost budget, up to 25–30 V string compliance) | N/A |
| **Lossless BT Sink** | **Feasycom `FSC-BT1058`** (`QCC5181`, BT 5.3 + LE Audio) *(alt: `FSC-BT1038A`)* | [Feasystore `FSC-BT1058`](https://www.feasystore.com/product/fsc-bt1058/) (**$13.90**, in stock) | `52`-pin stamp (`I2S/PCM` 4+1 pins, `UART` 4-wire + `RESET#` + `SYS_CTRL`) | **3.3 V** (`VDD_IO` = 3.3 V) | `VBAT_IN`: **3.3 V** (`2.8–4.3 V`, **NEVER 2S VSYS**); `<5 mA` avg datasheet, **150 mA** LDO design peak alloc | None (UART AT control) |
| **Rear Camera** | **Digilent `Pcam 5C` (`410-358`)** (`OV5640`, 5 MP onboard ISP, 12 MHz osc) | [DigiKey `1286-1191-ND`](https://www.digikey.com/en/products/detail/digilent-inc/410-358/8111762) (**~$55.00**, in stock) | `15`-pin 1.0 mm FFC (`J3`: TE `1-1734248-5`, RPi 15-pin aligned), 2-lane MIPI CSI-2 (`VIN0`) + SCCB + `PWUP` | **3.3 V** (`GTL2002` + `LP5907` onboard) | `CAM_3V3`: **3.3 V** (**200 mA max**); Host `VCC18_MIPI`: **1.8 V** (~30 mA); Host `AVCC_MIPI`: **3.3 V** | **`0x3C`** (`0x0C` reserved VCM) |
| **USB-C 2-Port HS Hub** | **Microchip `USB2512B-AEZG`** (`36-VQFN`, 2-port USB 2.0 HS Hub) | DigiKey `USB2512B-AEZG-ND` (**$1.76–$1.89**, ~9.4k DK / ~26.8k Mouser) | Upstream USB-C ↔ Port 1 `RA8P1 USBHS` + Port 2 `XU316` simultaneously; `24 MHz` XTAL; `RESET_N` (`PD07`) | **3.3 V** (`CFG_SEL[1:0]=00` internal defaults) | `+3V3_SYS`: **3.3 V** (**70 mA max** active, `<1 mA` suspend; internal 1.2 V reg) | None (internal ROM defaults) |
| **Headphone Amp Stage** | **Portable:** `2× OPA1622IDRCR`; **Desktop:** `2× OPA1656IDR + 8× BUF634AIDR` | DigiKey & Mouser qty-1 in stock (`OPA1622` `$7.43`, `OPA1656` `$2.99`, `BUF634AIDR` `$4.63`) | 4-leg BTL + `3.5 mm SE` / `4.4 mm BAL` + `G6K-2F-Y` mute relay | **3.3 V** control GPIOs | **IEM (`±5.0 V`):** `10.4 mA` `Iq` (`<1.0 µVrms`); **Desktop (`±8.5/±12 V`):** `27.6 mA` `Iq` (`1.5 W/ch @ 32 Ω`, `400–500 mW/ch @ 300 Ω`) | None (GPIO gain/rail/mute) |

---

## 1. 6" Parallel E-Ink Display + Capacitive Touch + Frontlight

### 1.1 Market, Teardown & Waveform Verification (`X-N365-NTX-EPD-0` / `ED060KHE`)
- **Good Display 6" Parallel Status (2026 Live Catalog Check):**
  - Inspection of Good Display's live portal (`good-display.com`) and official storefronts (`buy-lcd.com`, `buyepaper.com`) confirms that **Good Display has EOL'd / removed its legacy 6" parallel FL+TP SKUs** (`GDE060BAFL-T` at `800×600`, `GDE060F3-FT01` at `1024×758`) from self-serve qty-1 retail.
  - Pervasive Displays offers no 6" qty-1 touch+frontlight parallel bundle; Waveshare's 6" HD raw panel (`1448×1072`) has **no capacitive touch and no frontlight**.
- **Locked Primary Qty-1 Assembly: E Ink `VD1405-FOH (ED060KHE)`**
  - **Primary Specification:** [`E-Ink_ED060KHE_Display_Simplified_Specification.pdf`](../../../ra8p1-ereader-kicad-archive/resources/datasheets/E-Ink_ED060KHE_Display_Simplified_Specification.pdf) (also tracked in YouTrack `RA8HW-A-67`).
  - **Qty-1 Buyable OEM Assembly:** **iFixit Genuine Kobo Clara BW (`N365`) Screen Assembly** (`X-N365-NTX-EPD-0` / `IF200-010-2`), **$104.99 USD**, verified in stock at `https://www.ifixit.com/products/kobo-clara-bw-n365-screen-assembly-genuine` (`N365B` and `P365` variants also in stock).
  - **Teardown Audit Finding:** Public iFixit Kobo Clara BW repair guides explicitly confirm a 6" 300 PPI Carta 1300 panel with **3 separate FPC ribbons ("display, digitizer, and backlight cables")** in ZIF connectors, matching the 3-FPC split in `ED060KHE` Simplified Spec. However, public teardown text does **not** publish exact FPC pin counts, `VCOM`, or frontlight string wiring — those remain strictly gated under `open_for_sample_receipt`.
  - **Resolution & Mechanics:** `1072 (H) × 1448 (V)` (6.0", 3:4, Carta 1300, 16 gray levels, `0.0845 × 0.0845 mm` pitch, `90.584 × 122.356 mm` active area, `101.8 × 138.4 × 1.94 mm` outline, `47.9 ± 2 g`).
- **3-Tier `.wbf` Waveform Strategy:**
  1. **Bring-up:** `epdiy` open-source 4-bit grayscale LUT pipeline (`waveform_hdrgen.py` from 300 PPI Carta profiles) compiled into RA8P1 flash.
  2. **Empirical Calibration:** Tune per-panel `VCOM`, `±15 V` pulse counts, and temperature bands on the received `X-N365-NTX-EPD-0`.
  3. **Vendor Inquiry:** Request full `ED060KHE` electrical datasheet and batch `.wbf` from E Ink / Netronix.

### 1.2 Parallel EPD Interface (34-Pin, `FH34S-34S-0.5SH(50)`)
Per `ED060KHE` Simplified Spec Section 5.1 (p. 4):
- **Connector:** 34-pin, 0.5 mm pitch (`FH34S-34S-0.5SH(50)`).
- **Pinout:** `1`: `VSL`, `2`: `VGL`, `3, 7, 9, 26, 32`: `VSS`, `4, 5, 22, 23, 24, 30`: `NC`, `6`: `VDD` (`3.3 V`), `8`: `CKH`, `10`: `LEH`, `11`: `OEH`, `12`: `SPH`, `13–20`: `D0`..`D7`, `21`: `VCOM`, `25`: `XON`, `27`: `OEV`, `28`: `CKV`, `29`: `SPV`, `31`: `Border`, `33`: `VSH`, `34`: `VGH`.
- **TPS651851 Compatibility:** TI **`TPS651851`** (`0x68` 7-bit I2C; `VIN = 3.0–6.0 V`, fed from `+5V0_PERIPH` for full `200 mA` `VPOS`/`VNEG` rating; `VGH - VGL = 42 V <= 45 V` abs max) generates `VPOS` (+15 V, 200 mA), `VNEG` (-15 V, 200 mA), `VDDH` (+22 V, 15 mA), `VEE` (-20 V, 15 mA), and `VCOM` (0 to -5.11 V, 9-bit DAC).

### 1.3 Factory-Laminated Capacitive Touch (`Parade TT21100-56LQI44`)
- **Controller IC:** **Parade `TT21100-56LQI44`**, **7-bit I2C `0x24`** (`<= 400 kHz`), `FH34SRJ-10S-0.5SH(50)` (`8` contacts: `1: GND`, `2: VDD_TOUCH_1V8`, `3: XRES`, `4: INT`, `5: SDA`, `6: SCL`, `7: NC`, `8: VDDA_TP`).
- **Voltage Domain & Currents:** `VDD_TOUCH_1V8` (`1.8 V`, `20 mA` typ / **`50 mA` max**), `VDDA_TP` (`3.3 V`, `15 mA` typ / **`18 mA` max**).
- **Bus Isolation & Translation (`@audit-pinmux`):** `SDA/SCL/INT/XRES` are **`1.8 V` I/O**. Connect `I2C_SENS` via `PCA9306DCUR` (`EN = TP_PWR_EN`, preventing unpowered backfeed) + `2× SN74AXC1T45DBVR` (`Ioff`-rated) for `TP_INT_N` and `TP_XRES_N`.

### 1.4 Factory-Laminated Dual-Channel Frontlight (`6`-Pin FPC)
- **Connector:** **6-pin**, 0.5 mm pitch FPC (`1, 2`: `Cool 1+` **7 LEDs**; `3`: `Warm 1+` **6 LEDs**; `4`: `Warm 1-`; `5, 6`: `Cool 1-`).
- **`open_for_sample_receipt`:** Exact series/parallel LED topology and `Vf`/`If_max` are unpublished; allocate provisional **`1.2 W` peak** across `2× TPS61165DBVR` boost LED drivers (`GTIOC10A`/`GTIOC10B` PWM) and bench curve-trace from 1 mA upward upon sample receipt.

### 1.5 `open_for_sample_receipt` (Display)
1. Confirm physically on `X-N365-NTX-EPD-0` that the 3 ZIF ribbons terminate in the exact 34-pin EPD, 8/10-pin Touch, and 6-pin Frontlight FPCs from `ED060KHE` Simplified Spec.
2. Record per-panel `VCOM` calibration value from the barcode label.
3. Bench curve-trace Cool (7-LED) and Warm (6-LED) frontlight strings from 1 mA compliance to lock `Vf`, topology, `If_max`, `Rsense`, and OVP.
4. Confirm `TT21100` `0x24` ACK and whether `VDD_TOUCH_1V8` needs external 1.8 V or internal LDO.
5. Acquire full `ED060KHE` datasheet / `.wbf` (or complete Tier 2 optical LUT calibration).

---

## 2. Feasycom `FSC-BT1058` (`QCC5181`) vs. `FSC-BT1038A/B` (Bluetooth Lossless Sink)

- **Selected Primary Module:** Feasycom **`FSC-BT1058`** (`Qualcomm QCC5181`, BT 5.3 + LE Audio, `52`-pin `13.0 × 26.9 × 2.2 mm`, **$13.90** in stock at [Feasystore](https://www.feasystore.com/product/fsc-bt1058/)).
- **Pin-Compatible Evaluation Alternate:** Feasycom **`FSC-BT1038A`** (`Qualcomm QCC3083`, BT 5.4, same `52`-pin `13.0 × 26.9 mm` footprint, **$10.90** at Feasystore) advertises both **`LDAC` and `aptX Lossless`** (`FSC-BT1038B` `QCC3084` omits `LDAC`). Kept secondary because `QCC5181` offers flagship dual 240 MHz Kalimba DSP headroom, Class 1 `+15 dBm` RF, wider `VBAT_IN` (`2.8–4.3 V`) and `VDD_IO` (`1.7–3.6 V`) margins, and both modules require Qualcomm license keys for `aptX Lossless` firmware builds.
- **Supply Rails & Limits:** `VBAT_IN` (Pin 33): **`3.3 V`** (`2.8–4.30 V`, LDO transient `<= 20 µs`, **NEVER 2S `VSYS`**), **`150 mA`** peak LDO allocation (`<5 mA` datasheet play avg, peak `+15 dBm` TX `open_for_sample_receipt`); `VDD_IO` (Pin 36): **`3.3 V`** (`10 mA` alloc).
- **Key Pinout:** I2S/PCM (`PCM_CLK/IN/OUT/SYNC/MCLK_OUT` pins 4, 5, 6, 7, 9; up to 384 kHz, set `AT+A2DPRES=0`), UART (`BT_TX/RX/CTS/RTS` pins 13–16), `RESET#` (pin 8), `SYS_CTRL` (pin 34, external `100 kΩ` pull-down, assert `>= 100 ms` after rails), `13.0 × 10.1 mm` all-layer antenna keepout.
- **Clean Hardware DNP / Bypass Fallback:** Mark `FSC-BT1058`, its `3.3 V` LDO, and passives `DNP`; isolate `I2S` (`10 kΩ–100 kΩ` PDs on mux inputs) and `UART`/`RESET#`/`SYS_CTRL` via `0 Ω DNP` series resistors so `XMOS XU316` + `RA8P1 SSI1_B` + `ESP32-C6` operate cleanly on strict DigiKey/Mouser-only BOMs.

---

## 3. Rear Camera (`Digilent Pcam 5C` / `OV5640` & `RA8P1 VIN0` ISP Audit)

- **Selected Module:** **Digilent `Pcam 5C` (`410-358`)** (`OV5640`, 5 MP, onboard ISP, `12.000 MHz` osc, M12 `2.78 mm f/2.0` lens).
- **Qty-1 Buy Channels:** [DigiKey `1286-1191-ND`](https://www.digikey.com/en/products/detail/digilent-inc/410-358/8111762) (**~$55.00**, in stock) / Mouser `410-358`.
- **RA8P1 `VIN0` ISP Finding:** RA8P1 `VIN0` (`r_vin`) supports pre-clipping, 2×/3× scaling, YCbCr-422 ↔ RGB CSC, RGB → ARGB, and RAW8 passthrough, with **NO hardware Bayer ISP**. Raw Bayer sensors (`IMX219`, RPi Cam 3 `IMX708`) require CPU software demosaicing/AWB/AE ("Simple ISP") and undocumented PDAF/Sony register calibration, locking **`OV5640` (onboard ISP)** as the clean Rev 1 architecture.
- **15-Pin Connector (`J3`: TE `1-1734248-5`) & Corrected Compatibility Note:**
  - `1, 4, 7, 10`: `GND`; `2/3`: `LANE0_N/P`; `5/6`: `LANE1_N/P`; `8/9`: `MIPI_CLK_N/P`; `11`: `PWUP` (`SN74LVC1G97DBVR`); `12`: `NC` *(optional `0 Ω DNP` `XCLK` pad for future 15-pin AF `OV5640`)*; `13/14`: `SCL/SDA` (`3.3 V`, `0x3C`, dedicated `IIC1` w/ `ICFER.FMPE=1`, `1.5 kΩ` pull-ups); `15`: `VCC3V3` (`3.3 V`, **`200 mA max`**).
  - **Audit Correction:** This 15-pin 1.0 mm layout **IS pin-for-pin aligned with standard Raspberry Pi 15-pin CSI-2** (not incompatible). Reserve `0x0C` on `IIC1_CAM` for optional VCM (`DW9714`) if a 15-pin AF `OV5640` module is later evaluated; note `Pcam 5C` M12 lens (`50 cm` M.O.D.) can be manually adjusted/swapped for closer focus, whereas `LI-OV5640-MIPI-AF` (`24`-pin, no LDOs/osc) is rejected to avoid 3 extra rails + 24-pin incompatibility.
- **Host Rails:** `CAM_3V3` (`3.3 V`, **`200 mA` max** via `TPS7A2033`), Host `VCC18_MIPI` (`1.8 V`, `30 mA`), Host `AVCC_MIPI` (`3.3 V`).

---

## 4. USB-C 2-Port HS Hub (`USB2512B-AEZG`) & Headphone Amplifier Stage

### 4.1 2-Port USB 2.0 HS Hub (`Microchip USB2512B-AEZG`)
- **Replaces `TS3USB221` 1:2 HS Mux:** Enables **simultaneous** `RA8P1 USBHS` (Port 1: MSC/CDC/debug) and `XMOS XU316` (Port 2: UAC2 PCM768/DSD512) over a single USB-C cable.
- **Qty-1 Sourcing:** DigiKey `USB2512B-AEZG-ND` / `-TR-ND` (**$1.76–$1.89**, ~9,400+ in stock) / Mouser `$1.76` (~26,843 in stock).
- **Electrical & Pinmux Spec:** `36-VQFN`, single **`+3V3_SYS` (`3.3 V`, `70 mA max` active, `<1 mA` suspend, internal `1.2 V` reg)**, `24.000 MHz` crystal, `CFG_SEL[1:0] = 00` (internal self-powered defaults, no EEPROM/I2C), `VBUS_DET` via `100 kΩ / 100 kΩ` divider from `VBUS_PROT`, and `RESET_N` driven by RA8P1 `USB_HUB_RESET_N` (`PD07/E15`).

### 4.2 Hybrid Dual-Stage Headphone Amplifier
- **Portable / IEM Stage (`±5.0 V` quiet `LT3042`/`LT3094` rails):**
  - **`2× TI OPA1622IDRCR`** (`VSON-10`, DigiKey/Mouser `$7.43–$8.76`, >2,000 in stock).
  - `Iq = 2.6 mA/ch` (**`10.4 mA` total = `0.104 W` idle**; `5 µA/ch` hardware shutdown when `AUDIO_DESK_EN = 1`).
  - Integrated noise floor (`20 Hz–20 kHz`, `G=1`): **`0.40 µVrms` SE / `0.56 µVrms` BTL** (`2.8 nV/√Hz`, well below `< 2.0 µVrms`).
  - Output: up to `142 mW @ 32 Ω` SE / `270 mW @ 32 Ω` BTL (`+145 / -130 mA` peak).
- **Desktop Balanced Stage (`±8.5 V` low-Z / `±12.0 V` high-Z via `LT8582`, `AUDIO_DESK_EN = 1 AND PD_PWR_GOOD = 1`):**
  - **`2× TI OPA1656IDR`** (`8-SOIC`, DigiKey `$2.99`, `4,044` in stock) + **`8× TI BUF634AIDR`** (`8-SOIC`, DigiKey `$4.63`, `7,769` in stock; **2× paralleled per BTL leg** inside own-output `OPA1656` unity-gain loops with `0.22 Ω` ballast resistors; `BW` pin floating = `35 MHz` / `1.5 mA/buf`).
  - Total `Iq`: `4 × 3.9 mA + 8 × 1.5 mA` = **`27.6 mA` (`6.9 mA/leg` → `0.47 W` idle @ `±8.5 V`, `0.66 W` @ `±12.0 V`)**.
  - Continuous drive: **`500 mA` peak/leg**, `0.44 Ω` BTL output impedance (damping factor `> 72` @ `32 Ω`).
  - **Rated Outputs (Thermal-Safe for `R_theta_ca = 4.5–5.0 K/W` handheld @ `35 °C`):** **`1.5 W/ch @ 32 Ω`** peak/music (`6.93 Vrms` diff, `306 mApk` total = `153 mApk/buf` @ `±8.5 V`, `T_j <= 95 °C` on `8-SOIC`, `T_case <= 54 °C` on `10 dB` crest music; thermal foldback on sustained `0 dBFS` sine) and **`400–500 mW/ch @ 300 Ω`** (`10.95–12.25 Vrms` @ `±12.0 V`).
