# Phase 0 Specialty Modules Sourcing & Interface Lock (RA8HW-76)

**Status:** Paper-only verification & electrical interface lock (NO purchasing executed; ordering deferred to Phase 5 / `RA8HW-98`).  
**Machine-readable spec:** [`specs/specialty_modules.json`](../../specs/specialty_modules.json)  
**Date:** 2026-12-14  

---

## Executive Summary Table

| Subsystem | Locked Qty-1 Module | Qty-1 Buy Channel & Price | Interface & Pin Count | Logic I/O | Rails & Max Current | 7-bit I2C Addr |
|---|---|---|---|---|---|---|
| **Display (EPD)** | **E Ink `VD1405-FOH (ED060KHE)`** (6.0" Carta 1300, `1072×1448`, 16-gray) | [iFixit `X-N365-NTX-EPD-0`](https://www.ifixit.com/products/kobo-clara-bw-n365-screen-assembly-genuine) (`IF200-010-2`, **$104.99**, in stock) | 8-bit parallel EPD (`34`-pin 0.5 mm `FH34S-34S-0.5SH(50)`), 17 MCU signals + HV PMIC (`TPS651851`) | **3.3 V** | `VDD`: 3.3 V (25 mA alloc); `VSH`/`VSL`: ±15 V (200 mA PMIC cap); `VGH`/`VEE`: +22 V / -20 V (15 mA PMIC cap); `VCOM`: 0 to -5.11 V | `0x68` (`TPS651851`) |
| **Touch (Laminated)** | **Parade `TT21100-56LQI44`** (factory-laminated on `ED060KHE`) | Included in `X-N365-NTX-EPD-0` | I2C + `INT` + `XRES` (`8`-contact flex / `10`-pin 0.5 mm `FH34SRJ-10S-0.5SH(50)`) | **1.8 V** *(needs translator to 3.3 V MCU)* | `VDD_TOUCH_1V8`: 1.8 V (20 mA typ / **50 mA max**); `VDDA_TP`: 3.3 V (15 mA typ / **18 mA max**) | **`0x24`** |
| **Frontlight (Laminated)** | Dual-channel Warm + Cool LED guide (factory-laminated on `ED060KHE`) | Included in `X-N365-NTX-EPD-0` | `6`-pin 0.5 mm FPC (Cool: 7 LEDs; Warm: 6 LEDs) | Analog / Boost LED driver (2× PWM or I2C) | Topology & exact `Vf`/`If` **`open_for_sample_receipt`** (provisional **≤1.2 W** boost budget, up to 25–30 V string compliance) | N/A (unless I2C LED driver chosen) |
| **Lossless BT Sink** | **Feasycom `FSC-BT1058`** (`Qualcomm QCC5181`, BT 5.3 + LE Audio) | [Feasystore `FSC-BT1058`](https://www.feasystore.com/product/fsc-bt1058/) (**$13.90**, in stock) | `52`-pin stamp (`I2S/PCM` 4+1 pins, `UART` 4-wire + `RESET#` + `SYS_CTRL`) | **3.3 V** (`VDD_IO` = 3.3 V) | `VBAT_IN`: **3.3 V** (`2.8–4.3 V`, **NEVER 2S VSYS**); `<5 mA` avg datasheet, **150 mA** LDO design peak alloc | None (UART AT control) |
| **Rear Camera** | **Digilent `Pcam 5C` (`410-358`)** (`OV5640`, 5 MP, 12 MHz onboard osc) | [DigiKey `1286-1191-ND`](https://www.digikey.com/en/products/detail/digilent-inc/410-358/8111762) (**~$55.00**, in stock) | `15`-pin 1.0 mm FFC (`J3`: TE `1-1734248-5`), 2-lane MIPI CSI-2 (`VIN0`) + SCCB + `PWUP` | **3.3 V** (`GTL2002` + `LP5907` onboard) | `CAM_3V3`: **3.3 V** (**200 mA max**); Host `VCC18_MIPI`: **1.8 V** (~30 mA); Host `AVCC_MIPI`: **3.3 V** | **`0x3C`** (8-bit `0x78`) |

---

## 1. 6" Parallel E-Ink Display + Capacitive Touch + Frontlight

### 1.1 Market Verification: Good Display vs. E Ink `ED060KHE`
- **Good Display 6" Parallel Status (2026 Live Catalog Check):**
  - Direct inspection of Good Display's live product portal (`good-display.com/product/143/` *With Touch+Front-light*, `good-display.com/product/147/` *TTL Development Board*, `good-display.com/product/6/` *Black & White ePaper*) and official retail storefronts (`buy-lcd.com`, `buyepaper.com`) confirms that **Good Display has EOL'd / removed its legacy 6" parallel FL+TP SKUs** (`GDE060BAFL-T` at `800×600` with `HX8705-B`, and `GDE060F3-FT01` at `1024×758`) from self-serve qty-1 retail. All currently stocked Touch+Frontlight retail bundles on `buy-lcd.com` are SPI panels up to `4.26"` (`GDEY0426T82-FT01C`).
  - Requesting `GDE060BAFL-T` or `GDE060F3-FT01` directly requires a B2B custom/deadstock inquiry (`sales@good-display.com` / `buyepaper@good-display.com`).
- **Locked Primary Qty-1 Assembly: E Ink `VD1405-FOH (ED060KHE)`**
  - **Primary Specification:** [`E-Ink_ED060KHE_Display_Simplified_Specification.pdf`](../../../ra8p1-ereader-kicad-archive/resources/datasheets/E-Ink_ED060KHE_Display_Simplified_Specification.pdf) (also tracked in YouTrack `RA8HW-A-67`).
  - **Qty-1 Buyable OEM Assembly:** **iFixit Genuine Kobo Clara BW (`N365`) Screen Assembly** (`X-N365-NTX-EPD-0` / `IF200-010-2`), **$104.99 USD**, verified in stock at `https://www.ifixit.com/products/kobo-clara-bw-n365-screen-assembly-genuine` (with `N365B` and `P365` variants also in stock).
  - **Resolution & Mechanics:** `1072 (H) × 1448 (V)` (6.0", 3:4, Carta 1300, 16 gray levels, `0.0845 × 0.0845 mm` pitch, `90.584 × 122.356 mm` active area, `101.8 × 138.4 × 1.94 mm` outline, `47.9 ± 2 g`).

### 1.2 Parallel EPD Interface (34-Pin, `FH34S-34S-0.5SH(50)`)
Per `ED060KHE` Simplified Spec Section 5.1 (p. 4):
- **Connector:** 34-pin, 0.5 mm pitch (`FH34S-34S-0.5SH(50)`).
- **Pinout:**
  - `1`: `VSL` (Source driver negative HV)
  - `2`: `VGL` (Gate driver negative HV)
  - `3, 7, 9, 26, 32`: `VSS` (GND)
  - `4, 5, 22, 23, 24, 30`: `NC`
  - `6`: `VDD` (`3.3 V` digital driver supply)
  - `8`: `CKH` (Source clock), `10`: `LEH` (Source latch enable), `11`: `OEH` (Source output enable), `12`: `SPH` (Source start pulse)
  - `13–20`: `D0`..`D7` (8-bit parallel source data, LSB=`D0`, MSB=`D7`; Table 5.3 maps `S1..S4` to `D7..D0`)
  - `21`: `VCOM` (Common electrode bias)
  - `25`: `XON` (Eclipse mode control, default pull high)
  - `27`: `OEV` (Gate output mode), `28`: `CKV` (Gate clock), `29`: `SPV` (Gate start pulse)
  - `31`: `Border` (Border connection)
  - `33`: `VSH` (Source driver positive HV)
  - `34`: `VGH` (Gate driver positive HV)
- **TPS651851 Compatibility:**
  - TI **`TPS651851`** (`0x68` 7-bit I2C; `VIN = 3.0–6.0 V`, full `200 mA` source current guaranteed for `VIN >= 3.6 V`) generates the matching rail set: `VPOS` (+15 V, 200 mA) → `VSH`, `VNEG` (-15 V, 200 mA) → `VSL`, `VDDH` (+22 V, 15 mA) → `VGH`, `VEE` (-20 V, 15 mA) → `VGL`, and `VCOM` (0 to -5.11 V, 9-bit I2C DAC).

### 1.3 Factory-Laminated Capacitive Touch (`Parade TT21100-56LQI44`)
Per `ED060KHE` Simplified Spec Sections 5.6–5.8 (pp. 6–9):
- **Controller IC:** **Parade `TT21100-56LQI44`** (2-finger glass touch, 65 Hz report rate).
- **7-bit I2C Address:** **`0x24`** (Fast Mode up to `400 kHz`, PIP protocol shown on p. 9).
- **Connector & Pinout:** Recommended connector `FH34SRJ-10S-0.5SH(50)` (10-pin, 0.5 mm pitch); Detail C / Section 5.7 tabulates **8** contacts (`1: GND`, `2: VDD_TOUCH_1V8`, `3: XRES`, `4: INT`, `5: SDA`, `6: SCL`, `7: NC`, `8: VDDA_TP`).
- **Voltage Domain & Currents:**
  - **`VDD_TOUCH_1V8` (`VDDD`):** **`1.8 V`** (`1.71–1.95 V`), `20 mA` typ / **`50 mA` max** active (`3 µA` deep sleep, `5 µA` reset).
  - **`VDDA_TP` (`VDDA`):** **`3.3 V`** (`2.7–3.5 V` panel spec; IC accepts `2.65–4.7 V`), `15 mA` typ / **`18 mA` max** active (`2 µA` deep sleep, `25 µA` reset).
  - **CRITICAL HOST CONSTRAINT (`@pinmux` / `@power`):** `SDA`, `SCL`, `INT`, and `XRES` are **`1.8 V` digital I/O**, with host pull-ups to `1.8 V` (`4.7 kΩ` on `SCL`/`SDA`, `10 kΩ` on `XRES`, pre-layout pull-up pad on `INT`). A bidirectional `1.8 V ↔ 3.3 V` level translator (e.g., `PCA9306` / `TXS0102` + `1.8 V` GPIO translation) is mandatory if connected to `+3V3_MCU` RA8P1 banks.

### 1.4 Factory-Laminated Dual-Channel Frontlight (`6`-Pin FPC)
Per `ED060KHE` Simplified Spec Section 5.5 (p. 5) & Detail B (p. 3):
- **Connector:** **6-pin**, 0.5 mm pitch FPC (`W = 3.5 ± 0.05 mm`).
- **Pinout:** `1, 2`: `Cool 1+` (**7 LEDs**); `3`: `Warm 1+` (**6 LEDs**); `4`: `Warm 1-`; `5, 6`: `Cool 1-`.
- **Open Electrical Specs (`open_for_sample_receipt`):** The simplified spec does **not** publish whether the 7 Cool / 6 Warm LEDs are wired all-series or series-parallel, nor their exact `Vf` / `If_max`. **Do not lock final LED driver `Rsense` or OVP** until the received assembly is bench curve-traced from 1 mA upward. For Phase 0 power budgeting (`@power`), allocate a provisional **`1.2 W` peak** dual-channel constant-current boost LED driver budget (2× `GTIOC*` PWM or I2C dimming, capable of up to 25–30 V string compliance).

### 1.5 `open_for_sample_receipt` (Display)
1. Confirm physically on `X-N365-NTX-EPD-0` that the retail Netronix assembly terminates in the exact 34-pin EPD, 8/10-pin Touch, and 6-pin Frontlight FPCs from `ED060KHE` Simplified Spec.
2. Record per-panel `VCOM` calibration value printed on the sample FPC/barcode label.
3. Bench curve-trace Cool (7-LED) and Warm (6-LED) frontlight strings to lock `Vf`, topology, and `If_max`.
4. Confirm Parade `TT21100` I2C `0x24` ACK and whether `VDD_TOUCH_1V8` must be driven externally at `1.8 V` or has an internal LDO enabled from `VDDA_TP`.
5. Acquire full `ED060KHE` electrical datasheet and Carta 1300 `.wbf` waveform file (and verify `XON` Eclipse mode strap).

---

## 2. Feasycom `FSC-BT1058` (QCC5181 Lossless Bluetooth Sink)

- **Selected Module:** Feasycom **`FSC-BT1058`** (`Qualcomm QCC5181`, Bluetooth 5.3 Dual Mode + LE Audio, `52`-pin castellated stamp, `13.0 × 26.9 × 2.2 mm`, 1.0 mm pitch, MSL 3).
- **Qty-1 Buy Channels:**
  - **Primary:** [Feasystore `FSC-BT1058`](https://www.feasystore.com/product/fsc-bt1058/) — **$13.90 USD**, verified **In Stock** qty-1.
  - **Secondary:** [Feasycom Official AliExpress Store](https://www.aliexpress.com/store/5145059) / [Product Page](https://www.feasycom.com/product/fsc-bt1058/) / `FSC-DB200` eval kit. *(Not stocked at DigiKey/Mouser.)*
- **Official Documentation:**
  - [FSC-BT1058 Datasheet V1.0](https://document.feasycom.com/docs/datasheet/BT1058/FSC-BT1058_Datasheet_EN.pdf)
  - [FSC-BT1058 AT Command Set V1.0.1](https://document.feasycom.com/docs/audio/BT1058_EN/latest/_downloads/7180088450bb78ac84f71b268c5e9d52/FSC-BT1058_AT_Command_Set.pdf)
  - [FSC-BT1058 User Guide](https://document.feasycom.com/docs/fsc-audio/EN/latest/bt1058/index.html)

### 2.1 Supply Rails & Current Limits
- **`VBAT_IN` (Pin 33):** **`3.3 V`** nominal (`2.8–4.30 V` recommended, `4.8 V` abs max). Datasheet Section 4.1.1 requires external regulator transient response **`≤ 20 µs`**. **NEVER connect to 2S `VSYS` (6.0–8.8 V).**
- **`VDD_IO` (Pin 36):** **`3.3 V`** (`1.7–3.6 V` recommended; tie to `3.3 V` for native 3.3 V CMOS UART/I2S compatibility with RA8P1 and XU316).
- **Current Draw:** Datasheet Table 2-1 specifies `<5 mA` avg Play (`0 dB 1 kHz`, `10 kΩ` analog load), `<5 mA` avg Pairing, `<100 µA` OFF, but does **not** tabulate peak `+15 dBm` Class 1 RF TX + dual 240 MHz Kalimba DSP + MPLL current. Allocate **`150 mA`** peak on the `3.3 V` LDO rail (`open_for_sample_receipt` measurement required).

### 2.2 Key Pinout (52-Pin Module, Datasheet Table 3-1)
- **I2S/PCM Interface:** Pin 4 `PCM_CLK/PIO16` (BCLK), Pin 5 `PCM_IN/PIO19` (`PCM_DIN[0]`), Pin 6 `PCM_OUT/PIO18` (`PCM_DOUT[0]`), Pin 7 `PCM_SYNC/PIO17` (LRCLK/WS), Pin 9 `PCM_MCLK_OUT/PIO15` (`MCLK_OUT`). Optional `PCM_DOUT[1..2]` on pins 27, 28. Supports 8–384 kHz, 16/24-bit (`AT+I2SCFG`), master or slave.
- **UART & Control:** Pin 13 `BT_TX/PIO5`, Pin 14 `BT_RX/PIO4`, Pin 15 `BT_CTS/PIO3`, Pin 16 `BT_RTS/PIO2` (hardware flow control strongly recommended per Section 4.8.1; default `115200 8N1`, up to `4 Mbps`), Pin 8 `RESET` (active-low, internal strong pull-up to `VDD_IO`, pulse `≥ 120 µs`), Pin 34 `SYS_CTRL` (active-high enable, VBAT-tolerant `4.25 V` rec / `4.8 V` abs max, **no internal pull-down** — external `100 kΩ` pull-down required; assert `>100 ms` after `VBAT_IN`/`VDD_IO` rise).
- **SPI Debug (Test Pads Only):** Pin 10 `PIO6/TBR_MOSI[0]`, Pin 11 `PIO7/TBR_MISO[0]`, Pin 12 `PIO8/TBR_CLK`.
- **Antenna & Keepout (Section 9.2, Fig. 8-1 & 9-1):** On-module meander PCB antenna (or Pin 51 `RF_OUT` external 50 Ω via 0 Ω resistor swap). Requires **`13.0 × 10.1 mm`** no-copper/no-plane/no-component keepout across all layers (`5.1 mm` overhang / `5.0 mm` side clearance) and perimeter GND via stitching (`≤ 3 mm` spacing), placed clear of `ESP32-C6` antenna.

### 2.3 Firmware & Codec Status
- **Sink Mode (`AT+MODCFG=0`) Default-Supported Codecs:** `SBC`, `AAC`, `aptX`, `aptX-HD`, **`LDAC`**.
- **License-Key Dependent Codecs:** **`aptX Adaptive` (`aptX-AD`)** and **`aptX Lossless`** require Qualcomm license keys on `QCC5181`. Furthermore, Feasycom AT Command Set V1.0.1 (`AT+A2DPCFG`) exposes `AAC`, `APTX`, `APTX-LL`, `APTX-HD`, `APTX-AD`, and `LDAC` bits, but does **not** yet list an `aptX Lossless` toggle bit. Confirm exact licensed firmware image with Feasycom before Phase 4/5.
- **Resampling Note:** `AT+A2DPRES` defaults to `1` (resampling to fixed `44.1/48 kHz`); set `AT+A2DPRES=0` for native rate I2S output.

### 2.4 Clean Hardware DNP / Bypass Fallback Spec
If `FSC-BT1058` is omitted (e.g., strict DigiKey-only BOM or lead-time fallback):
1. Mark `FSC-BT1058`, its dedicated `3.3 V` LDO (if separate), and support passives **`DNP`** on `audio_digital.kicad_sch`.
2. Isolate `I2S_OUT`, `I2S_CLK`, and `I2S_WS` to the digital audio mux / `XMOS XU316` with `0 Ω` `DNP` series resistors and `10 kΩ–100 kΩ` pull-downs on mux inputs so no CMOS nodes float.
3. Isolate RA8P1 `UART` (`TX/RX/CTS/RTS`), `RESET#`, and `SYS_CTRL` via `0 Ω` `DNP` series resistors.
4. System operates with `XMOS XU316` (USB-HS UAC2) + `RA8P1 SSI1_B` (local playback), while `ESP32-C6-WROOM-1-N8` provides Wi-Fi streaming and BLE control only (no Classic BT A2DP).

---

## 3. 15-Pin MIPI CSI-2 Rear Camera Module

- **Selected Module:** **Digilent `Pcam 5C` (`410-358`)** (OmniVision `OV5640`, 5 MP, 2-lane MIPI CSI-2, onboard `12.000 MHz` oscillator).
- **Qty-1 Buy Channels:**
  - **Primary:** [DigiKey `1286-1191-ND`](https://www.digikey.com/en/products/detail/digilent-inc/410-358/8111762) — Active, **~$55.00 USD** qty-1, stocked.
  - **Secondary:** [Mouser `410-358`](https://www.mouser.com/ProductDetail/Digilent/410-358) / [Digilent Product Page](https://digilent.com/shop/pcam-5c-5-mp-fixed-focus-color-camera-module/).
- **Official Documentation:** [Pcam 5C Reference Manual](https://media.digikey.com/pdf/Data%20Sheets/Digilent%20PDFs/Pcam_5C_RefManual_Web.pdf), [Pcam 5C Schematic](https://digilent.com/reference/_media/reference/add-ons/pcam-5c/pcam_5c_sch.pdf), and YouTrack `RA8HW-A-40` (`CMS-014`/`CMS-015`).

### 3.1 Host Connector (`J3`) & Exact 15-Pin Pinout
- **Host Connector (`J3`):** **TE Connectivity `1-1734248-5`** (15-pin, 1.0 mm pitch, vertical single-sided, `0.30 ± 0.05 mm` flex; DigiKey `A101418CT-ND`, `$1.49` qty-1).
- **Cable:** **Wurth `686715100001`** (100 mm, 15-pin, 1.0 mm pitch, Type 2 opposite exposed ends; module also ships with a 10 cm FFC).
- **Exact Pinout (Pcam 5C Manual p. 4, matching archived `ereader/camera.kicad_sch` `J3`):**
  - `1, 4, 7, 10`: `GND`
  - `2 / 3`: `LANE0_N` / `LANE0_P` → RA8P1 `MIPI_DL0_N` (`U1`) / `MIPI_DL0_P` (`T1`)
  - `5 / 6`: `LANE1_N` / `LANE1_P` → RA8P1 `MIPI_DL1_N` (`U3`) / `MIPI_DL1_P` (`T3`)
  - `8 / 9`: `MIPI_CLK_N` / `MIPI_CLK_P` → RA8P1 `MIPI_CL_N` (`U2`) / `MIPI_CL_P` (`T2`)
  - `11`: `PWUP` (`3.3 V` enable; host `SN74LVC1G97DBVR` AND gate `CAM_PWR_REQ AND MCU_RESET_N`; low `≥ 100 ms`, high `≥ 50 ms` before SCCB)
  - `12`: `NC`
  - `13 / 14`: `SCL` / `SDA` (`3.3 V` SCCB, max `400 kHz`, `1.5 kΩ` host pull-ups to `+3V3` required)
  - `15`: `VCC3V3` (`3.0–3.6 V`, **`200 mA` max**)
- **Compatibility Warning:** Standard **Raspberry Pi Camera Module v2 (`IMX219`)** and Arducam RPi 15-pin modules use a **different pinout** (clock/lane positions and pins 11–14) and are **NOT** drop-in compatible with `J3`.

### 3.2 Electrical & Clock Constraints
- **Supply Rails:** `CAM_3V3` (`3.0–3.6 V`, **`200 mA` max**; module onboard `LP5907` LDOs generate `1.8 V` and `2.8 V` for `OV5640`; recommend dedicated ultra-low-noise LDO e.g. `TPS7A2033` on host). Host MCU RA8P1 MIPI PHY additionally requires `VCC18_MIPI` (`1.8 V`, ball `R2`) and `AVCC_MIPI` (`3.3 V`, ball `T4`).
- **MCLK:** Onboard `12.000 MHz` crystal/oscillator (`IC2`) on Pcam 5C; host `XCLK` (`P501/R8`) is **not** connected to `J3`.
- **7-bit I2C Address:** **`0x3C`** (8-bit write `0x78` in manual p. 5; max `400 kHz`). Because Pcam 5C includes `1.5 kΩ` pull-ups to `1.8 V` across its `GTL2002` translator, combined sink current with `1.5 kΩ` host pull-ups reaches `~3.01 mA @ 0.4 V`, requiring a dedicated RA8P1 IIC (`IIC1`) with `ICFER.FMPE=1` (`15 mA` sink mode).
