# Phase 0 Adversarial Audit & Trade Study: Specialty Modules, USB-C Hub & Headphone Amp (`RA8HW-76` / Audio / USB)

- **Role:** `audit-modules` (Adversarial Auditor & Upgrader — Design Only, **NO PURCHASING**, **NO KiCad EDITS**)
- **Date:** 2026-12-14
- **Updated Contracts:** [`docs/phase0/specialty_modules.md`](./specialty_modules.md) and [`specs/specialty_modules.json`](../../specs/specialty_modules.json)
- **Cross-Team Consumers:** `@audit-power` (`RA8HW-77`), `@audit-pinmux` (`RA8HW-78`), `@audit-verifier`

---

## Executive Summary of Audit Findings & Upgrades

| Area | Baseline (`RA8HW-76` / Rev 1 v1) | Adversarial Finding | Locked Audit Upgrade |
|---|---|---|---|
| **1. Display (`X-N365-NTX-EPD-0` / `ED060KHE`)** | Assumed `ED060KHE` `34/10/6`-pin FPCs & `.wbf` acquisition | Public iFixit Clara BW guides confirm **3 separate FPCs** (display, digitizer, backlight) + Carta 1300 300 PPI, **but** do not publish pin counts, `VCOM`, or LED `Vf`. E Ink `.wbf` files are NDA-gated. | Keep **`X-N365-NTX-EPD-0`** (`$104.99`, in stock) with explicit `open_for_sample_receipt` pre-PCB gate + **3-tier `.wbf` strategy** (`epdiy` open LUT bring-up → empirical tuning → E Ink/Netronix `.wbf`). |
| **2. Rear Camera (`Pcam 5C` `OV5640`)** | Fixed-focus `Pcam 5C` + claim that RPi 15-pin pinout differs | **Two corrections:** (a) RA8P1 `VIN0` (`r_vin`) has **NO hardware Bayer ISP** (rules out bare `IMX219`/`IMX708`), making `OV5640` onboard-ISP mandatory; (b) `Pcam 5C` 15-pin FFC **IS pin-for-pin aligned** with standard RPi 15-pin CSI-2! `Pcam 5C` M12 lens has 50 cm M.O.D. (manual refocusable). | Keep **`Digilent Pcam 5C` (`410-358`, DK `1286-1191-ND`, `~$55`)** as locked DK/Mouser primary (`3.3 V`, `200 mA max`, `12 MHz` osc, `0x3C`); correct RPi pinout note; **reserve `0x0C` VCM on `IIC1_CAM`** + document `J3` pin 12 optional `DNP` `XCLK` pad for future 15-pin AF `OV5640`. |
| **3. Bluetooth Lossless (`FSC-BT1058`)** | `FSC-BT1058` (`QCC5181`, `$13.90`) | Audited `FSC-BT1038A` (`QCC3083`, `$10.90`, advertises `LDAC` + `aptX Lossless`) and `FSC-BT1038B` (`QCC3084`, `$10.90`, no `LDAC`). Both share `13×26.9 mm` 52-pin stamp; `aptX Lossless` remains Qualcomm license-key dependent. | Keep **`FSC-BT1058` (`QCC5181`)** primary (flagship S5 Gen 2, native `LDAC` + `aptX-AD`, wider `VBAT`/`VDD_IO` margin, Class 1 `+15 dBm`); record **`FSC-BT1038A`** as pin-compat eval alt + keep `0 Ω` DNP bypass. |
| **4A. USB-C Data Sharing (`TS3USB221` Mux)** | `TS3USB221` 1:2 HS Mux (exclusive single device) | Mux forces disconnect/re-enumeration whenever switching between `RA8P1` and `XMOS XU316`. | **UPGRADE to `Microchip USB2512B-AEZG` 2-Port USB 2.0 HS Hub** (`36-VQFN`, `$1.76–$1.89` qty-1, ~9.4k DK / ~26.8k Mouser). **Both `RA8P1` + `XU316` run simultaneously over 1 USB-C cable** (`+3V3_SYS`, `70 mA max`, `PD07` → `USB_HUB_RESET_N`). |
| **4B. Headphone Amp Stage** | `OPA1622IDRCR` cited for IEM + `±8.5/±12 V` `2.0 W/ch @ 32 Ω` desktop | **THREE BUGS CAUGHT:** (1) `OPA1622` (`+145/-130 mA` peak) caps `32 Ω` BTL at **`0.27 W/ch`**; (2) `BUF634AIDDAR` (`HSOIC-8`) & `BUF634AIDRBR` (`VSON-8`) have **`0` stock at DigiKey**; (3) `2.0 W/ch @ 32 Ω` continuous sine overheats realistic `R_theta_ca = 4.5–5.0 K/W` handheld. | **LOCK Hybrid Dual-Stage (100% DK+Mouser in stock):** **`2× OPA1622IDRCR`** (`±5 V` IEM, `10.4 mA` `Iq`, `< 1.0 µVrms`) + **`2× OPA1656IDR` + `8× BUF634AIDR` (`2×/leg` `8-SOIC`, `BW` floating)** (`±8.5/±12 V` desktop, `27.6 mA` `Iq`, `500 mA/leg`, **`1.5 W/ch @ 32 Ω`** peak/music & `400–500 mW/ch @ 300 Ω`). |

---

## 1. Display (`X-N365-NTX-EPD-0` / `ED060KHE`) Verification, Alternatives & `.wbf` Strategy

### 1.1 Teardown & Public Evidence Audit (`X-N365-NTX-EPD-0`)
- **Verified Qty-1 Listing:** iFixit [Kobo Clara BW (N365) Screen Assembly - Genuine](https://www.ifixit.com/products/kobo-clara-bw-n365-screen-assembly-genuine) (`X-N365-NTX-EPD-0` / `IF200-010-2`), **$104.99 USD**, official Kobo/Netronix supply chain, in stock (`N365B` and `P365` variants also stocked).
- **Teardown Evidence:** Public iFixit repair guides for Kobo Clara BW (`N365`/`N365B`/`P365`) confirm a 6.0" 300 PPI **E Ink Carta 1300** (`1072×1448`) assembly with **three separate FPC ribbons ("display, digitizer, and backlight cables")** seated in ZIF connectors coated with IPX8 protective gel. This matches the 3-FPC structure in our archived [`E-Ink_ED060KHE_Display_Simplified_Specification.pdf`](../../../ra8p1-ereader-kicad-archive/resources/datasheets/E-Ink_ED060KHE_Display_Simplified_Specification.pdf) (`34`-pin EPD `FH34S-34S-0.5SH(50)`, `8`-contact/`10`-pin Touch `FH34SRJ-10S-0.5SH(50)`, `6`-pin dual-channel Frontlight).
- **Honest Verification Gap (`open_for_sample_receipt`):** Neither iFixit's teardown guides nor the product page publish the exact FPC pin counts, contact orientation (top/bottom), per-panel `VCOM` barcode value, or Cool (7-LED) / Warm (6-LED) frontlight `Vf`/`If` series-vs-parallel wiring. **Mandatory Gate:** Receive and inspect `1× X-N365-NTX-EPD-0` prior to locking final KiCad connector orientation and `TPS61165` `Rsense`/OVP values.

### 1.2 Qty-1 6" E-Paper Alternatives Comparison

| Option | Resolution / Tech | Touch & Frontlight | Qty-1 Availability (2026) | Verdict |
|---|---|---|---|---|
| **iFixit Kobo Clara BW `X-N365-NTX-EPD-0` (`ED060KHE`)** | `1072×1448`, 6.0" Carta 1300, 16-gray | Factory-laminated `TT21100` (`0x24`) + Cool/Warm FL | **$104.99** in stock at iFixit (official Kobo partner) | **LOCKED PRIMARY** — highest contrast/speed, archived `ED060KHE` spec |
| **Good Display `GDE060BAFL-T` / `GDE060F3-FT01`** | `800×600` / `1024×758`, older EPD | Laminated TP + FL | **EOL / removed** from `good-display.com`, `buy-lcd.com`, `buyepaper.com` retail; B2B inquiry only | Rejected — no qty-1 retail stock, lower resolution |
| **Pervasive Displays 6" Line** | Industrial iTC panels | No native 6" TP+FL qty-1 bundle (touch lines are `2.71"`/`3.70"` SPI) | DigiKey/Mouser smaller sizes only | Rejected — no 6" touch+frontlight parallel assembly |
| **Waveshare 6" HD Raw Panel** | `1448×1072` Carta (`ED060KC1`/`XC3`) | **None** (raw glass only, no TP, no FL) | `~$65–$80` Waveshare/Amazon | Rejected — lacks capacitive touch and dual-temp frontlight |
| **Kindle / Kobo Clara 2E Spare Parts** | `1072×1448` Carta 1200 | Varies by seller | Third-party marketplaces (no official OEM partner datasheet) | Rejected — inferior supply/documentation traceability vs `ED060KHE` |

### 1.3 Three-Tier Waveform (`.wbf`) Strategy
Because E Ink `.wbf` waveform files are NDA-controlled and not publicly distributed:
1. **Tier 1 (Bring-Up Baseline):** Generate open-source 4-bit grayscale LUTs using the `epdiy` workflow (`waveform_hdrgen.py` from existing 300 PPI Carta profiles such as `ED060XC3`/`ED060KC1`) into RA8P1 flash C tables for initial functional display & partial-refresh bring-up.
2. **Tier 2 (Empirical Optimization):** Tune `TPS651851` `VCOM` (per sample label), `±15 V` drive pulse counts, and temperature bands optically on the received `X-N365-NTX-EPD-0` (and inspect public Kobo N365 GPL/kernel display initialization notes if available).
3. **Tier 3 (Official `.wbf`):** Submit a formal engineering inquiry to E Ink / Netronix for the full `ED060KHE` electrical datasheet and batch-matched `.wbf` file.

---

## 2. Rear Camera (`Pcam 5C` vs. Autofocus & Higher-IQ Alternatives)

### 2.1 Renesas RA8P1 `VIN0` Capability Audit
- **Verified Hardware Pipeline (`r_vin` FSP & RA8P1 Hardware Spec):** The RA8P1 **Video Input Module (`VIN`)** paired with the 2-lane **MIPI CSI-2** D-PHY (`<= 720 Mbps/lane`) supports **pre-clipping/cropping, 2×/3× scaling, YCbCr-422 ↔ RGB Color Space Conversion (CSC), RGB → ARGB formatting, and RAW8 passthrough** via zero-copy DMA.
- **CRITICAL FINDING:** RA8P1 `VIN0` has **NO hardware Image Signal Processor (ISP)** — no hardware Bayer demosaicing, auto-exposure (AE), auto-white-balance (AWB), color correction matrix (CCM), or gamma pipeline.
- **Impact on Raw Bayer Sensors (`IMX219` / RPi Cam 3 `IMX708`):**
  - **RPi Camera Module 3 (`IMX708`, 12 MP PDAF, `$25` DigiKey `SC1223`)** and **RPi Camera v2 (`IMX219`, 8 MP)** output **RAW10/RAW12 Bayer** only. Running them on RA8P1 requires CPU-side software debayering/AWB/AE (Renesas "Simple ISP" on Cortex-M85), consumes major SRAM/CPU bandwidth, and lacks public bare-metal Sony `IMX708` register/PDAF-VCM calibration tables (NDA-gated). **Rejected for bare-metal/RTOS Rev 1.**

### 2.2 Onboard-ISP `OV5640` Fixed-Focus vs. Autofocus Comparison

| Module | Sensor & Focus | Interface & Power | DigiKey / Mouser Qty-1 | Pros & Cons |
|---|---|---|---|---|
| **Digilent `Pcam 5C` (`410-358`)** | `OV5640` (onboard ISP: YUV422/RGB/JPEG), **Fixed-Focus M12** (`2.78 mm`, `f/2.0`, `50 cm` M.O.D.) | `15`-pin 1.0 mm FFC, single **`3.3 V`** (`200 mA max`), onboard `12 MHz` osc + `LP5907` LDOs, `0x3C` | **DigiKey `1286-1191-ND` (`~$55.00`, in stock)** / Mouser `410-358` | **LOCKED PRIMARY:** Full open schematic, proven with RA8P1 `VIN0`, zero bare-sensor bring-up risk; M12 lens is manually focus-tunable/swappable. *Limitation:* No VCM autofocus (<50 cm close-up soft unless M12 adjusted). |
| **Leopard Imaging `LI-OV5640-MIPI-AF`** | `OV5640` (onboard ISP), **VCM Autofocus** | **`24`-pin** FPC, NO onboard LDOs or osc (**needs 4 rails:** `2.8 V AVDD`, `1.5 V DVDD`, `1.8/2.8 V DOVDD`, `2.8 V AF-VCC` + host `24 MHz XCLK`) | **DigiKey `2289-LI-OV5640-MIPI-AF-ND` (`$60.00`, in stock)** | Rejected as primary — 24-pin incompatible with `J3`, adds 3 LDOs + `24 MHz` clock routing. |
| **3rd-Party 15-pin `OV5640` AF Modules (SincereFirst / AliExpress)** | `OV5640` + VCM (`0x0C` `DW9714` or internal) | `15`-pin RPi pinout (many require `24 MHz` on pin 12 `CAM_CLK`) | Not stocked on DigiKey/Mouser | Rejected as primary — fails DigiKey/Mouser sourcing rule & lacks open schematic. |
| **RPi Camera Module 3 (`IMX708`)** | Raw Bayer `IMX708` + PDAF | `15`-pin RPi CSI-2 | DigiKey `$25–$35` | Rejected — **no ISP on `OV708`**, RA8P1 `VIN0` lacks hardware Bayer ISP. |

### 2.3 Pinout Correction & Future-Proofing (`J3`)
- **Audit Correction to v1 `specialty_modules.md`:** Comparing `Pcam 5C` `J3` (`1,4,7,10=GND`, `2/3=D0-/+`, `5/6=D1-/+`, `8/9=CLK-/+`, `11=PWUP`, `12=NC`, `13=SCL`, `14=SDA`, `15=3V3`) against standard **Raspberry Pi 15-pin CSI-2** (`1,4,7,10=GND`, `2/3=DN0/DP0`, `5/6=DN1/DP1`, `8/9=CN/CP`, `11=CAM_GPIO`, `12=CAM_CLK`, `13=SCL`, `14=SDA`, `15=3V3`) proves they are **pin-for-pin identical** (not incompatible as previously warned!).
- **Future-Proofing:** Keep `Digilent Pcam 5C` (`0x3C`) as primary, **reserve `0x0C` on `IIC1_CAM`** for optional external VCM (`DW9714`), and note `J3` pin 12 as `NC` for `Pcam 5C` (optionally routable via `0 Ω DNP` if evaluating a 15-pin `OV5640` AF module requiring external `XCLK`).

---

## 3. Bluetooth Lossless (`FSC-BT1058` vs. `FSC-BT1038A/B`) Audit

| Parameter | **`FSC-BT1058` (Locked Primary)** | **`FSC-BT1038A` (Pin-Compat Eval Alt)** | **`FSC-BT1038B`** |
|---|---|---|---|
| **Qualcomm SoC** | **`QCC5181`** (Flagship S5 Gen 2, dual 240 MHz DSP) | `QCC3083` (S3 Gen 2) | `QCC3084` (S3 Gen 2) |
| **BT Version / Class** | BT 5.3 Dual Mode + LE Audio, Class 1 (`+15 dBm`) | BT 5.4 Dual Mode + LE Audio | BT 5.4 Dual Mode + LE Audio |
| **Package** | `52`-pin stamp (`13.0 × 26.9 × 2.2 mm`) | `52`-pin stamp (`13.0 × 26.9 mm`) | `52`-pin stamp (`13.0 × 26.9 mm`) |
| **Supply Range** | **`VBAT_IN`: `2.8–4.3 V`; `VDD_IO`: `1.7–3.6 V`** | `VBAT`: `3.0–4.2 V`; `VDD_IO`: `1.8–3.3 V` | `VBAT`: `3.0–4.2 V`; `VDD_IO`: `1.8–3.3 V` |
| **Advertised Codecs** | `SBC, AAC, aptX, aptX-HD, aptX-AD, LDAC, LC3` (`aptX Lossless` w/ Qualcomm license; AT V1.0.1 lacks toggle bit) | `SBC, AAC, aptX, aptX-HD, aptX-AD, aptX Lossless, LDAC, LC3` | `SBC, AAC, aptX, aptX-HD, aptX-AD, aptX Lossless, LC3` (**no `LDAC`**) |
| **Qty-1 Price & Stock** | **`$13.90`** in stock at `feasystore.com` | **`$10.90`** in stock at `feasystore.com` | **`$10.90`** in stock at `feasystore.com` |

- **Decision:** Retain **`FSC-BT1058` (`QCC5181`)** as locked primary (stronger flagship DSP headroom, native `LDAC` + `aptX-AD`, wider `VBAT`/`VDD_IO` margin, Class 1 TX), designate **`FSC-BT1038A` (`QCC3083`)** as the **alternate evaluation SKU** if Feasycom confirms out-of-the-box `aptX Lossless + LDAC` licensed firmware and 52-pin drop-in equivalence upon sample receipt, and keep the **`0 Ω` DNP bypass fallback** for strict DigiKey/Mouser-only BOM builds.

---

## 4. USB-C Data Sharing (`USB Hub` vs. `Mux`) & Headphone Amp Stage Audit

### 4.1 USB-C Data Sharing: 2-Port HS Hub (`USB2512B-AEZG`) vs. `TUSB4020BI` vs. `TS3USB221` Mux

| Candidate | Architecture | DigiKey / Mouser Qty-1 Stock & Price | Supplies & Clock | System Verdict |
|---|---|---|---|---|
| **Microchip `USB2512B-AEZG`** | 2-Port USB 2.0 HS Hub (`36-VQFN`) | **DK: `$1.76–$1.89` (~9.4k stock); Mouser: `$1.76` (~26.8k stock)** | **Single `3.3 V` (`70 mA max` active, `<1 mA` suspend)**, internal `1.2 V` reg, `24 MHz` XTAL, `CFG_SEL[1:0]=00` (zero EEPROM/I2C) | **LOCKED UPGRADE:** Lets **`RA8P1 USBHS` AND `XU316` run simultaneously over 1 USB-C cable**! |
| **TI `TUSB4020BIPHPR`** | 2-Port USB 2.0 HS Hub (`48-HTQFP`) | DK: `$5.40–$6.24` (~1.3k); Mouser: `$5.09–$6.83` (~978) | Dual **`3.3 V` + `1.1 V`** rails, `24 MHz` XTAL + `1 MΩ` feedback R | Rejected — higher cost, extra `1.1 V` regulator, larger package |
| **TI `TS3USB221ARSER`** | 1:2 USB 2.0 HS Mux (`10-UQFN`) | DK: `$0.91` (~29.2k); Mouser: ~3.3k | `3.3 V`, `<1 mA` | **RETIRED** — forces disconnect/re-enumeration when switching between DAC and MCU |

- **Integration Contract (`@audit-power`, `@audit-pinmux`):**
  - Power from `+3V3_SYS` (`3.3 V`, `70 mA` max active allocation). `VBUS_DET` connected via `100 kΩ / 100 kΩ` divider from `VBUS_PROT` (`2.5–10 V` safe clamp / `3.3 V` Zener or `TPS25751` `VBUS_VALID` logic) so upstream `D+` pull-up asserts only when a USB host is attached.
  - `USB_MUX_SEL` (`PD07/E15`) retired → reassigned to **`USB_HUB_RESET_N`** (`GPIO_OUT`, active-low reset to `USB2512B RESET_N`).

### 4.2 Headphone Amplifier Stage Trade Study (DigiKey/Mouser Qty-1 Verified)

To deliver `P_ch` in BTL into load `R_L` (where each leg sees `R_L/2 = 16 Ω` for `32 Ω` headphones):
- `2.0 W/ch @ 32 Ω` requires `V_diff_rms = 8.00 V` (`V_leg_pk = 5.66 V`) and **`I_leg_pk = 353.5 mA`**!
- `1.5 W/ch @ 32 Ω` requires `V_diff_rms = 6.93 V` (`V_leg_pk = 4.90 V`) and **`I_leg_pk = 306.2 mA`**.
- `500 mW/ch @ 300 Ω` requires `V_diff_rms = 12.25 V` (`V_leg_pk = 8.66 V`) and **`I_leg_pk = 57.7 mA`**.

| Topology (4-Leg BTL) | `Iq` / Leg (Total BTL) | Max Linear `I_out` / Leg | Output R / Dropout | Noise (`20 Hz–20 kHz` SE/BTL @ G=1) | DigiKey / Mouser Qty-1 Stock & Price | Audit Verdict |
|---|---|---|---|---|---|---|
| **`OPA1622IDRCR` (1×/leg)** (`VSON-10`, `R_θJA=47.6 °C/W`) | `2.6 mA` (`10.4 mA`, `5 µA` SD) | **`+145 / -130 mA` peak** (**caps `32 Ω` BTL at `0.27 W/ch`!**) | `~0.1 Ω` / `~1.5 V` | `2.8 nV/√Hz` (**`0.40 / 0.56 µVrms`**) | **DK & Mouser: `$7.43–$8.76` (>2,000 in stock)** | **LOCKED FOR PORTABLE IEM (`±5.0 V`)**; fails desktop `32 Ω` power standalone |
| **`INA1620RTWR` (`WQFN-24`)** | `2.6 mA` (`10.4 mA`) | `+145 / -130 mA` peak (`0.27 W/ch` max) | `~0.1 Ω` / `~1.5 V` | `2.8 nV/√Hz` | DK: `$9.79` (~3,500+) | Rejected — same `130 mA` cap as `OPA1622` |
| **`TPA6120A2RGYR` (`VQFN-14`)** | `~15 mA` (**`~60 mA`**, `1.44 W` idle @ `±12 V`) | `700 mA` typ | **Needs `≥10 Ω` series R (`20 Ω` BTL = 38% heat loss, DF `1.6`)** | `0.9–5 µVrms`, `~13 pA/√Hz` `I_n` | DK/Mouser: `$5.45–$6.18` (>2,500) | Rejected — `10 Ω` series R ruins IEM/32 Ω damping & wastes 38% power as heat |
| **`THS6012IDWP` (`HSOIC-20`)** | `~12 mA` (`~48 mA`) | `400–500 mA` | Needs `≥10 Ω` series R / CFB loop | `1.7 nV/√Hz` + high CFB `I_n` | Hundreds in stock, **26-wk LT** | Rejected — same CFB `10 Ω` penalty + long factory lead time |
| **`LME49600TS/NOPB` (`DDPAK-5`)** | `7.3 / 13.2 mA` (`29.2–52.8 mA`) | `250 mA` typ (`1.0 W` max 1×/leg) | `~1.4–1.5 V` dropout | `~3 nV/√Hz` | DK/Mouser: **`$11.54`** (~1,400) | Rejected — `$92` BOM for 2×/leg & huge DDPAK-5 footprint |
| **`OPA1656IDR + 1× BUF634AIDDAR/leg`** | `5.4 mA` (`21.6 mA`) | `250 mA` (`1.0 W/ch` max) | `0.22 Ω` ballast | `~4.5 nV/√Hz` | **`BUF634AIDDAR`: `0` STOCK DK & Mouser!** (`AIDRBR`: `0` DK) | **REJECTED DUE TO 0 DIGIKEY STOCK** (and `8-SOIC` `1×/leg` reaches `T_j > 150 °C`!) |
| **`OPA1656IDR + 2× BUF634AIDR/leg` (`8-SOIC`, `BW` floating)** | **`6.9 mA/leg` (`27.6 mA` total: `0.47 W` @ `±8.5 V`)** | **`500 mA` continuous/leg** (`250 mA/buf`) | `0.22 Ω` ballast (`0.44 Ω` BTL, **DF `>72`**) | `~3.5–4.5 nV/√Hz` (`< 1.0 µVrms`) | **DK: `OPA1656IDR` `$2.99` (`4,044`), `BUF634AIDR` `$4.63` (`7,769`); Mouser: `3,310+`** | **LOCKED FOR DESKTOP BALANCED (`±8.5 V / ±12.0 V`)** |

#### Thermal & Package Verification (`R_theta_ca = 4.5–5.0 K/W` Handheld @ `35 °C` Ambient)
- **Why `2× BUF634AIDR` (`8-SOIC`, `R_theta_JA = 122.9 °C/W`) per leg (`8` total) solves BOTH current and thermal limits:**
  - At **`1.5 W/ch @ 32 Ω`** (`±8.5 V`, `6.93 Vrms`, `306 mApk` total = `153 mApk` per `BUF634AIDR`):
    - Continuous `0 dBFS` sine Class-AB dynamic heat = `17 V × (4 × 0.3062 / π) - 3.00 W = 3.63 W`, plus idle `0.47 W` = **`4.10 W` total amp heat** → **`0.49 W` per `BUF634AIDR`** → `T_j = 35 + 0.49 × 122.9 = 95.2 °C << 150 °C` safe margin!
    - Real **music (`10 dB` crest factor, `0.15 W/ch` avg)** amp heat = `~1.72 W` → total enclosure heat `~3.8 W` → **`T_case ≈ 52–54 °C` at `35 °C` ambient** (continuous `0 dBFS` sine invokes thermal foldback to `±5.0 V` if case temp rises).
  - At **`400–500 mW/ch @ 300 Ω`** (`±12.0 V`, `10.95–12.25 Vrms`, `29–41 mApk`):
    - Idle `0.66 W` + `~1.2–1.4 W` dynamic = `~1.9–2.1 W` amp heat (`>= 3.3 V` leg headroom) → `T_case ≈ 48–52 °C` continuous.
- **Portable / IEM Mode (`±5.0 V`):** `2× OPA1622IDRCR` drives `3.5 mm SE` + `4.4 mm` IEMs (`10.4 mA` `Iq` = `0.104 W`, `< 1.0 µVrms` noise floor, `BUF634A` desktop rails powered off via `AUDIO_DESK_EN = 0`).
