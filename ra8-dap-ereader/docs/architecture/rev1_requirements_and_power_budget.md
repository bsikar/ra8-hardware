# Rev 1 System Requirements, 2S Power/Thermal Budget & Verification Standard (`RA8HW-77`)

- **Document ID / Issue:** `RA8HW-77` (Design Freeze)
- **Date:** 2026-12-15
- **Status:** Authoritative Rev 1 Electrical Contract (Post-Adversarial Audit Upgrade; Design Only — **NO PURCHASING**, **NO KiCad EDITS**)
- **Supersedes:** YouTrack KB `RA8HW-A-47` (prior e-reader requirements), `RA8HW-A-29` (7.6 W/ch @ 16 ohm / 63 W audio contract), and `RA8HW-A-64` (1S / `TPS63806` system-power basis).
- **Machine-Readable Contract:** [`specs/power_budget.json`](../../specs/power_budget.json) and [`specs/specialty_modules.json`](../../specs/specialty_modules.json).
- **Audit Report:** [`docs/architecture/audit_power_and_thermal.md`](audit_power_and_thermal.md).
- **Automated Verification:** [`scripts/check_power_budget.py`](../../scripts/check_power_budget.py) and [`sim/run_all.py`](../../sim/run_all.py).

---

## 1. Rev 1 System Scope & Explicit Drops

Rev 1 delivers a standalone **Renesas RA8P1 (`R7KA8P1KFLCAC#UC0`, 289-BGA)** e-reader and portable/desktop digital audio player (DAP) powered by a **2S LiPo/Li-Ion pack (`6.0–8.4 V`, `7.4 V` nominal)** and **USB-C PD (`5/9/15/20 V` SPR)**.

### 1.1 Retained & Upgraded Core Subsystems
- **Host & Memory:** `R7KA8P1KFLCAC#UC0` (`289-BGA`), `64 MiB` 16-bit SDRAM (`IS42S16320F-6BLI`), `64 MiB` Octal NOR (`IS25LX512M-JHLE`), `4-bit` microSD (`SDHI1_B`, `DM3AT-SF-PEJM5`), and `8 GB` SD NAND (`ZDSD64GLGEAG-R`).
- **Direct-Drive Display, Touch & Frontlight (`RA8HW-76`):** E Ink `VD1405-FOH (ED060KHE)` 6.0" Carta 1300 (`1072x1448`) driven directly over RA8P1 8-bit parallel interface + `TPS651851RSLR` HV PMIC; laminated Parade `TT21100-56LQI44` capacitive touch (`1.8 V` I2C `0x24`, level-translated); dual-channel Cool (7 LED) / Warm (6 LED) frontlight (`2x TPS61165DBVR` boost drivers, `<= 1.2 W` provisional budget).
- **Wireless:** `ESP32-C6-WROOM-1-N8` Wi-Fi (`SDIO0` + UART) for home-server streaming and sync; `Feasycom FSC-BT1058` (`QCC5181`) Bluetooth 5.3 lossless audio sink (`3.3 V` LDO, clean 0-ohm DNP bypass fallback).
- **Rear Camera & Illumination:** Single rear `Digilent Pcam 5C` (`410-358`, `OV5640`, 15-pin 1.0 mm FFC `TE 1-1734248-5`, 2-lane MIPI CSI-2 `VIN0`, I2C `0x3C`) + `TPS61052DRCT` (`10-VSON 3x3 mm`, `0x33`, POR default shutdown; replaces 0.4 mm DSBGA `LM3644YFFR`) rear flash/torch.
- **USB-C Data Sharing:** `Microchip USB2512B-AEZG` 2-port USB 2.0 HS hub (`+3V3_USB`, `70 mA max`) letting `RA8P1 USBHS` and `XMOS XU316` operate simultaneously over one USB-C cable (replaces `TS3USB221` mux).
- **Audio Signal Chain:** `XMOS XU316-1024-QF60B-C24` UAC2 bridge (PCM768 / native DSD512), `ES9039Q2M` stereo DAC (`0x48`), `OPA1612` I/V & LPF on `±5 V` quiet rails, hybrid dual-stage headphone amplifier:
  - **Portable / IEM Mode (`±5.0 V`):** `2x OPA1622IDRCR` (`Iq = 10.4 mA` total, `< 1.0 uVrms` noise floor, `5 uA/ch` shutdown in desk mode) on `3.5 mm SE` + `4.4 mm balanced`.
  - **USB-PD Desktop Balanced Mode (`±8.5 V / ±12.0 V` adaptive):** `2x OPA1656IDR + 8x BUF634AIDR` (`2x` paralleled/leg w/ `0.22 ohm` ballast, `BW` floating, `Iq = 27.6 mA` total = `6.9 mA/leg`), delivering **`1.5 W/ch` peak music @ `32 ohm`** (`6.93 Vrms` diff, `±8.5 V`, thermal foldback to `±5 V` on sustained `0 dBFS` sine) and **`400–500 mW/ch` @ `300 ohm`** (`10.95–12.25 Vrms` diff, `±12.0 V`, continuous-sine safe) with `G6K-2F-Y` relay (`K1`) DC/rail/thermal disconnect.
- **Controls & Sensors:** 6 physical tactile switches (`Power`, `Page Prev`, `Page Next`, `Vol Down`, `Vol Up`, `Photo Shutter`), `LIS2DTW12TR` (`0x18`), `OPT4001DTSR` (`0x44`), `DRV5032FADBZR` Hall cover sensor.

### 1.2 Explicit Rev 1 Drops (Do Not Re-Add)
1. **Built-in stereo speakers and speaker amplifiers** — dropped.
2. **Front-facing CEU camera and selfie illumination** — dropped (CEU pins reclaimed in `RA8HW-78`).
3. **256 MiB SPI NAND flash (`W25N02KVZEIR` + `74AUP1T34` / `SCI4_C`)** — dropped (`nand_flash.kicad_sch` retired).
4. **Bare external `IT8951` timing controller IC** — dropped (replaced by RA8P1 direct-drive 8-bit parallel EPD + `TPS651851`).
5. **Waveshare 6-inch IT8951 HAT harvesting** — dropped.
6. **`7.6 W/ch @ 16 ohm` (`63 W`) desktop target** — dropped (superseded by `~1.5–2.0 W/ch @ 32 ohm` and `~300–500 mW/ch @ 300 ohm`).
7. **`5.5 V-max TPS63806YFFR` main regulator on battery/`VSYS`** — dropped (replaced by 30 V-rated `TPS62933DRLR` synchronous buck).

---

## 2. Procurement & Qty-1 Sourcing Rule

- **Mandatory Policy:** 100% of PCB ICs, passives, and connectors MUST be **Active** and **in-stock qty-1** on **DigiKey or Mouser** before Rev 1 (`RA8HW-98`).
- **Rev 1 design Freeze:** **NO PURCHASING** during Rev 1 design design and schematic capture.

| Subsystem / Role | Selected Exact MPN | Key Rating / Spec | DigiKey / Mouser Qty-1 Status (2026-12-14) |
| --- | --- | --- | --- |
| USB-PD + Wet-Port Controller | `TPS25751SRSMR` | 32-VQFN, `0x20` (`I2Ct`), `PP_EXT` + SBU liquid detect | In Stock (DK ~4,526; Mouser ~4,717; `$2.66`) |
| USB-PD Patch EEPROM (Mandatory) | `CAT24C512WI-GT3` | 512 Kbit I2C EEPROM, `0x50` on private `I2C_PD_LOCAL` | In Stock (DK; `~$0.86`) |
| USB 2.0 HS 2-Port Hub | `USB2512B-AEZG` | 36-VQFN, `3.3 V / 70 mA max`, `RA8P1` + `XU316` | In Stock (DK ~9.4k; Mouser ~26.8k; `$1.76–$1.89`) |
| USB-C Port ESD/OVP | `TPD6S300ARUKR` | CC1/CC2/SBU1/SBU2/D+/D- OVP & ESD | In Stock (DK ~28,988) |
| VBUS OVP / Wet-Inhibit FETs | `SiS412DN-T1-GE3` (x2) | 30 V N-FET, `24 mOhm @ 10V / 30 mOhm @ 4.5V` (`48–60 mOhm` back-to-back) | In Stock (DK ~49,000+) |
| 2S Buck-Boost PD Charger | `BQ25798RQMR` | 3.6–24 V in, 1–4S (`2S` PROG), `0x6B` on `I2C_PD_LOCAL` | In Stock (DK ~14,400+; Mouser in stock) |
| 2S Fuel Gauge (Zero-Prog Primary) | `MAX17261METD+T` | 14-TDFN, ModelGauge m5 EZ, `0x36` (no EV2400) | In Stock (DK ~5,080; Mouser ~1,000–5,000+; `$5.85`) |
| 2S Primary Protector (Zero-Prog) | `S-8252AAG-M6T1U` + `SiS406DN-T1-GE3` (x2) | SOT-23-6 + dual `11/14.5 mOhm` N-FETs (`~5.2–6.8 A` OCD) | In Stock (DK; `$2.36`) |
| 2S Secondary OV + Cell Balancer | `BQ29209DRBR` | 8-VSON, 4.30 V secondary OV + 15 mA auto balance | In Stock (DK ~3,116; Mouser ~14,000+; `$1.07`) |
| Alt. 2S Gauge+Protector (Prod) | `BQ28Z610DRZR-R1` | `0x55` Impedance Track (needs EV2400 + bqStudio) | In Stock (DK ~1,633; Mouser ~4,967; `$4.56`) |
| Always-On 3.3 V LDO (`+3V3_AON`) | `TPS7A1633DGNR` | 3.0–60 V in, 3.3 V / 100 mA, `5 uA` Iq | In Stock (DK ~3,068) |
| Hold-Up / Pushbutton / UVLO | `LM66100DCKR` + `LTC2954ITS8-1#TRPBF` + `TPS3700DDCR` | `TPS3700` (`39.3k` DK, `$2.52`) w/ `154k/10k` divider | In Stock (DK) |
| Main 2S 3.3 V Buck (`+3V3_SYS`) | `TPS62933DRLR` | 3.8–30 V in, 3.3 V / 3.0 A, `12 uA` Iq | In Stock (DK thousands; Mouser in stock) |
| 1.8 V / 5.0 V / 5.5 V 2S Bucks | `TPS629210DRLR` (x3) | 3.0–17 V in, 1.0 A, `4 uA` Iq | In Stock (DK ~12,940) |
| `0.9 V` XU316 Core Buck | `TPS62825DMQR` | 2.4–5.5 V in (from `+3V3_SYS`), 2.0 A | In Stock (DK ~18,963) |
| Camera / BT Ultra-Low-Noise LDO | `TPS7A2033PDBVR` | 3.6–6.0 V in (`+5V0_PERIPH`), 300 mA | In Stock (DK thousands) |
| EPD HV PMIC | `TPS651851RSLR` | 3.0–6.0 V in (`+5V0_PERIPH`), `±15/+22/-20 V`, `0x68` | In Stock (DK ~4,891; Mouser ~1,275) |
| Frontlight LED Boost Drivers | `TPS61165DBVR` (x2) | 3.0–18 V in (`VSYS`), up to 38 V OVP, PWM | In Stock (DK ~390) |
| Rear Flash/Torch LED Driver | `TPS61052DRCT` | 10-VSON 3x3 mm, `2.5–6.0 V` in, `0x33`, 1.2 A max | In Stock (DK ~313; Mouser ~106; `$2.08`) |
| Quiet Audio `±5 V` Rails | `TPS63700DRCR` + `LT3042IMSE#PBF` + `LT3094EMSE#TRPBF` | `+5.436V / -5.495V` inv + `±5.0 V` ultralow-noise LDOs | In Stock (DK `296-31989-1-ND` ~18.7k+) |
| Desktop Balanced `±8.5..12 V` | `LT8582EDKD#TRPBF` | Dual 2.5–22 V in, 3 A Boost + Inverting (`$12.94`) | In Stock (DK ~3,080) |

---

## 3. 2S LiPo + USB-C PD Rail Tree Architecture

### 3.1 Input Protection, Wet-Port Inhibit & 2S Power Path
1. **External USB-C Port (`VBUS_RAW`):** Supports USB 2.0 HS data via `USB2512B-AEZG` 2-port HS hub (simultaneous `RA8P1 USBHS` + `XU316`) and USB-PD 3.x SPR Sink (`5 V / 3 A`, `9 V / 3 A`, `15 V / 3 A`, `20 V / 3 A`, up to `60 W`).
2. **Wet-Port Moisture & OVP/Inhibit (`VBUS_RAW -> VBUS_PROT`):**
   - `TPD6S300ARUKR` protects `CC1/CC2/SBU1/SBU2/D+/D-` against 20 V shorts and ESD.
   - `TPS25751SRSMR` monitors `SBU1/SBU2` via `GPIO4/LD1` & `GPIO5/LD2` (TRM `SLVUCR8` reg `0x98`, liquid detection & corrosion mitigation **enabled** via external `100 kOhm / 1 MOhm` biasing network and FET switches).
   - Mandatory **`CAT24C512WI-GT3` (`0x50`)** patch EEPROM on private **`I2C_PD_LOCAL`** (`TPS25751 I2Cc`, pulled up to `LDO_3V3`) enables autonomous dead-battery/MCU-off boot, wet-port inhibit, and `BQ25798` control (`0x6B`) without multi-controller collision.
   - Back-to-back `SiS412DN-T1-GE3` N-FETs driven by `TPS25751S` `PP_EXT` (`GATE_VBUS`/`GATE_VSYS`) and hardware wet-fault latch **physically block VBUS** into `BQ25798` whenever moisture or OVP (`> 22.5 V`) is present, **even when `RA8P1` is completely unpowered**.
3. **2S Charger & NVDC System Bus (`BQ25798RQMR`):**
   - `PROG` resistor strapped for **2S** (`1.5 MHz`). `VBUS_PROT` (`3.6–24 V`) -> `VSYS` (`6.0–8.8 V`) + `VBAT_PROT` (`6.0–8.4 V`). Controlled autonomously by `TPS25751 I2Cc` over private `I2C_PD_LOCAL`; `RA8P1` queries/overrides via `TPS25751 I2Ct` (`0x20`) `I2Cr`/`I2Cw` 4CC proxy commands.
   - **2S Pack Basis:** `2S1P 3500 mAh` (`7.4 V` nom, `25.9 Wh` nameplate, `80%` usable = `20.72 Wh`), `3.5 A` continuous discharge allocation (`5.0–6.0 A` protector OCP), `2.0 A` max charge (`0–45 C` via cell-contact `104JT-025` NTC with hardware open/short charge inhibit).
   - **Pack Gauge, Protector & Balancer (`MAX17261METD+T` `0x36` + `S-8252AAG-M6T1U` + `BQ29209DRBR`):** Zero-programmer prototype architecture (`MAX17261` ModelGauge m5 EZ configured by `RA8P1` via I2C; `S-8252AAG` provides hardware 2S OV/UV/OCD/SCD FET protection; `BQ29209DRBR` adds 4.30 V secondary OV + 15 mA passive cell balancing). Production alternative: `BQ28Z610DRZR-R1` (`0x55`, requires EV2400 + bqStudio).
   - **Desktop Full-Battery Isolation Policy:** When `USB-PD` (`>= 15 V`) is attached and `VBAT >= 8.35 V`, charging terminates (`IBAT = 0 mA`, recharge hysteresis `< 8.10 V`) while `BQ25798` supplies 100% of `VSYS` directly from `VBUS_PROT`, preventing battery micro-cycling. Power shedding priority: **(1) throttle/shed battery charging -> (2) step down desktop headphone rails**.

### 3.2 Complete 2S Rail Tree (Zero 5.5 V-Max ICs on `VSYS`)
- **`VSYS` (`6.0–8.8 V`)** feeds ONLY converters rated `>= 17 V`:
  - **`+3V3_AON`** (`TPS7A1633DGNR`, 3–60 V in, 100 mA, `5 uA` Iq) -> `LM66100DCKR` -> `AON_HOLD` -> `LTC2954ITS8-1`, `TPS3700DDCR` (`1.8–18 V` window supervisor monitoring `VSYS` via `154 kOhm / 10.0 kOhm` 0.1% divider: `I_div = 39.4 uA > 1500x` `±25 nA` bias, `V_fall_nom = 6.4698 V`, worst-case corner `[6.2670, 6.6236] V > 6.00 V` pack cutoff), `74LVC1G14GW,125`, and `TPS25751` `VIN_3V3`.
  - **`+3V3_SYS`** (`TPS62933DRLR`, 3.8–30 V in, `3.0 A` continuous, `91%` eff, `12 uA` Iq, enabled by `MAIN_PWR_EN`) -> replaces `5.5 V-max TPS63806`:
    - `+3V3_MCU` (`0.72 A` peak: `RA8P1`, `IS42S16320F-6BLI`, `IS25LX512M-JHLE`, sensors/buttons)
    - `+3V3_USB` (`70 mA` max -> `USB2512B-AEZG` 2-port USB 2.0 HS hub)
    - `+3V3_SD` (`TPS22950CDDCR`, `0.25 A` peak -> microSD)
    - `+3V3_RADIO` (`TPS22964CYZPT`, `0.50 A` TX peak -> `ESP32-C6-WROOM-1-N8`)
    - `+3V3_EPD` (`TPS651851` `V3P3` switch, `25 mA` -> `ED060KHE` `VDD`)
    - `+3V3_TP` (`TPS22950CDDCR`, `18 mA` max -> `TT21100` `VDDA_TP`)
    - `+3V3_AUDIO_DIG` (`TPS22950CDDCR`, `50 mA` max -> `ES9039Q2M` `DVDD`, `45.1584/49.152 MHz` XOs, `FSC-BT1058` `BT_VDD_IO` `10 mA`)
    - `+0V9_XU316` (`TPS62825DMQR`, `0.9 V / 2.0 A` buck from `+3V3_SYS`, `1.0 A` max `XU316` core)
    - `+3V3_FLASH` (`TPS61052DRCT` `10-VSON 3x3 mm` fed from `+3V3_SYS`, `0x33`, `100 mA` torch / `500 mA` 200 ms flash)
    - `+1V8_MIPI_HOST` (`LT3042IMSE#PBF` from `+3V3_MCU`, `30 mA` max -> `RA8P1` `VCC18_MIPI`)
  - **`+1V8_SYS`** (`TPS629210DRLR`, 3–17 V in, `1.0 A`, `88%` eff) -> `TT21100` `VDD_TOUCH_1V8` (`50 mA` max) + `XU316` `VDDIO_1V8` (`150 mA` alloc).
  - **`+5V0_PERIPH`** (`TPS629210DRLR`, 3–17 V in, `1.0 A`, `92%` eff) -> `TPS651851RSLR` `VIN` (5.0 V unlocks full `200 mA` `VPOS`/`VNEG` rating; `VGH - VGL = 42 V <= 45 V` abs max), `CAM_3V3` (`TPS7A2033PDBVR`, `200 mA` max -> `Pcam 5C`), and `BT_VBAT_IN` (`TPS7A2033PDBVR`, `150 mA` max, `<= 20 us` transient -> `FSC-BT1058`).
  - **`FL_LED_STRINGS`** (`2x TPS61165DBVR`, 3–18 V in from `VSYS`, up to 38 V OVP, `<= 1.2 W` provisional budget).
  - **`±5V0_AUDIO`** (`TPS629210DRLR` `+5.436V` `80.6k/10k` + `TPS63700DRCR` `-5.495V` -> `LT3042IMSE#PBF` `+5V0_AUDIO` + `LT3094EMSE#TRPBF` `-5V0_AUDIO`, `140 mA` peak) -> `ES9039Q2M` analog, `OPA1612` I/V & LPF, and quiet IEM `OPA1622`.
  - **`±8.5 V / ±12.0 V` (`±12V0_HP`)** (`LT8582EDKD#TRPBF` dual boost + inverting from `VSYS`, enabled ONLY when `AUDIO_DESK_EN` AND `PD_PWR_GOOD` confirm `>= 9 V/15 V` PD contract; `AUDIO_HP_RAIL_SEL` selects `±8.5 V` for `16–32 ohm` low-Z and `±12.0 V` for `>= 100 ohm` high-Z).

---

## 4. Operating Modes, Runtime Math & 35 C Thermal Equilibrium

*(All figures below are verified by `python scripts/check_power_budget.py` against `20.72 Wh` usable 2S pack energy.)*

### 4.1 Battery Operating Modes (`2S 3500 mAh / 20.72 Wh` Usable)

| Operating Mode | Total Load (W) | Eff. | Battery Draw (W) | Max I_bat @ 6.0 V (A) | Expected Runtime (h) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Deep Sleep (standby, RAM/RTC retained) | 0.010 | 82% | 0.012 | 0.002 | 1760.7 |
| E-Ink Reading (FL off, 20 s page turn avg) | 0.405 | 88% | 0.461 | 0.077 | 45.0 |
| E-Ink Reading (50% indoor FL, ~300 mW LED) | 0.705 | 87% | 0.811 | 0.135 | 25.6 |
| Wi-Fi Sync (`ESP32-C6` + microSD write) | 0.993 | 89% | 1.116 | 0.186 | 18.6 |
| Portable IEM + Reading (local microSD, FL off) | 0.928 | 86% | 1.079 | 0.180 | 19.2 |
| Portable IEM + Wi-Fi Streaming (own server) | 1.250 | 86% | 1.454 | 0.242 | 14.3 |
| Portable IEM + BT Lossless (`FSC-BT1058`) | 0.840 | 85% | 0.989 | 0.165 | 21.0 |
| Rear Camera (`Pcam 5C`) + 100 mA Torch | 2.275 | 85% | 2.677 | 0.446 | 7.7 |
| Rear Camera + 500 mA Flash Peak (200 ms) | 3.665 | 84% | 4.364 | 0.727 | *(pulsed)* |

### 4.2 USB-PD Desktop Balanced Audio, Class-AB Heat & Realistic 4.8 K/W Thermal Budget
For stereo BTL Class-AB (`2x OPA1656IDR + 8x BUF634AIDR`, `4` driven legs, `6.9 mA/leg` = `27.6 mA` total quiescent allocation, `87%` `LT8582` efficiency, `1.55 W` digital/USB-hub/DAC `VSYS`, `93%` `BQ25798` efficiency, realistic handheld **`R_theta_ca = 4.8 K/W`** at **`T_amb = 35.0 C`** max / **`25.0 C`** nominal):

| Desktop Load Point | Rails | Vrms (diff) | Music (12 dB CF) Heat / T_case @ 35 C | Cont. 0 dBFS Sine Heat / T_case @ 35 C | PD Input (Sine) | 45 W (15V/3A) Margin w/ 18.1 W Chg |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `32 ohm @ 1.5 W/ch` (both ch) | `±8.5 V` | 6.93 V | 4.15 W / **54.9 C** (`44.9 C @ 25 C`) | 7.44 W / **70.7 C** *(foldback -> ±5 V)* | 10.44 W | **+16.46 W** |
| `300 ohm @ 400 mW/ch` (both ch) | `±12.0 V` | 10.95 V | 2.93 W / **49.1 C** (`39.1 C @ 25 C`) | 3.64 W / **52.5 C** *(cont-safe)* | 4.44 W | **+22.46 W** |
| `300 ohm @ 500 mW/ch` (both ch) | `±12.0 V` | 12.25 V | 2.97 W / **49.2 C** (`39.2 C @ 25 C`) | 3.67 W / **52.6 C** *(cont-safe)* | 4.67 W | **+22.23 W** |

- **Thermal Guardrails:**
  1. **Adaptive Rail Step (`±8.5 V` low-Z / `±12.0 V` high-Z):** Essential to keep `32 ohm` peak music dissipation `<= 55 C` (`3.60 V` headroom).
  2. **Continuous Sine Thermal Foldback:** At realistic `R_theta_ca = 4.8 K/W` (`4.5–6.0 K/W`), sustained `0 dBFS` sine at `32 ohm` (`7.44 W` total heat -> `70.7 C`) exceeds the `55 C` case limit. Firmware monitors board NTC (`>= 50 C`) and sustained high RMS (`> 5 s`), stepping back to `±5.0 V` portable rails (`T_case <= 49.9 C` verified in `sim/run_all.py`). High-Z `300 ohm @ 400–500 mW/ch` stays `<= 52.6 C` even continuously.
- **PD Profile Rules:** `20 V / 3 A (60 W)` and `15 V / 3 A (45 W)` run full desktop audio + `18–25 W` fast charging; `9 V / 3 A (27 W)` throttles charging to `<= 6.0 W`; `5 V / 3 A (15 W)` inhibits `±8.5/±12 V` rails and restricts audio to portable `±5 V` mode.

---

## 5. Power, Charger, PD, Wet-Port, Gauge & Button Interface Contract (for `@pinmux`)

### 5.1 7-Bit I2C Address Map (Zero Collisions)

| Bus | Domain | 7-bit Addr | Device | Notes |
| --- | --- | --- | --- | --- |
| `I2C_PD_LOCAL` | 3.3 V (`LDO_3V3`) | `0x50` | `CAT24C512WI-GT3` | Mandatory `TPS25751` dead-battery/wet-port boot EEPROM |
| `I2C_PD_LOCAL` | 3.3 V (`LDO_3V3`) | `0x6B` | `BQ25798RQMR` | 2S Charger on private `I2Cc` (RA8P1 accesses via `I2Cr`/`I2Cw`) |
| `I2C_PWR` | 3.3 V | `0x20` | `TPS25751SRSMR` (`I2Ct`) | Target addr strapped via `ADCIN1/2`; proxies `BQ25798` |
| `I2C_PWR` | 3.3 V | `0x33` | `TPS61052DRCT` | Rear Flash/Torch (`10-VSON`; replaces `LM3644` `0x63`) |
| `I2C_PWR` | 3.3 V | `0x36` | `MAX17261METD+T` | 2S ModelGauge m5 EZ (prod alt `BQ28Z610` uses `0x55`) |
| `I2C_PWR` | 3.3 V (isolated) | `0x68` | `TPS651851RSLR` | EPD HV PMIC behind `U301` `TCA9617BDCUR` (`EN=+3V3_EPD_LOGIC`) |
| `I2C_SENS` | 3.3 V | `0x18` | `LIS2DTW12TR` | 3-axis Accelerometer (`SA0=GND`) |
| `I2C_SENS` | 1.8 V (isolated) | `0x24` | `TT21100-56LQI44` | Behind `U304` `PCA9306DCUR` (`EN=TP_PWR_EN`) |
| `I2C_SENS` | 3.3 V (isolated) | `0x42` | `XU316-1024-QF60B-C24` | Behind `U404` `TCA9617BDCUR` (`EN=AUDIO_DIG_EN`) |
| `I2C_SENS` | 3.3 V | `0x44` | `OPT4001DTSR` | Ambient Light Sensor (`ADDR=GND`) |
| `I2C_SENS` | 3.3 V (isolated) | `0x48` | `ES9039Q2M` | Behind B-to-A chained `U404` + `U424` `TCA9617BDCUR` (`EN=AUDIO_DIG_EN`/`AUDIO_AUX_EN`) |
| `IIC1_CAM` | 3.3 V | `0x3C` | `OV5640` (`Pcam 5C`) | Dedicated `IIC1` w/ `ICFER.FMPE=1` (`1.5k` pull-ups; `0x0C` AF VCM reserved) |

### 5.2 Power & Control GPIO Signals (3.3 V MCU Domain)
- **Button / Sequencing:** `POWER_BUTTON_N` (`IRQ*-DS` wake input from `LTC2954 INT#`), `POWER_KILL_N` (open-drain output to `LTC2954 KILL#`).
- **USB-PD / Wet-Port / Charger / Gauge:** `PD_INT_N` (`IRQ` input), `WET_PORT_FAULT_N` (input, low = wet/inhibited), `PD_PWR_GOOD` (input, high when `>= 9 V/15 V` PD contract active), `CHG_INT_N` (`IRQ` input), `CHG_CE_N` (output, HW pulled-up/wet-inhibited; MCU pulls low to permit charge), `CHG_STAT` (input), `GAUGE_ALERT_N` (`IRQ` input from `MAX17261 ALRT#`).
- **Rail Enables & PWM:** `PERIPH_5V_EN`, `SD_PWR_EN`, `WIFI_PWR_EN`, `TP_PWR_EN`, `CAM_PWR_EN`, `BT_PWR_EN`, `XU_CORE_EN`, `AUDIO_DIG_EN`, `AUDIO_AUX_EN`, `AUDIO_DESK_EN` (HW AND-gated w/ `PD_PWR_GOOD`), `AUDIO_HP_RAIL_SEL`, `FL_COOL_PWM` (`GTIOC*`), `FL_WARM_PWM` (`GTIOC*`), `EPD_WAKEUP`, `EPD_PWRUP`, `EPD_PWRGOOD`, `EPD_INT_N`, `EPD_VCOM_CTRL`, `FLASH_STROBE` (`TPS61052 FLASH_SYNC` w/ 100k PD; `FLASH_HWEN`/`FLASH_TORCH_EN` retired to spare).

---

## 6. Math (`scripts/`) & SPICE (`sim/`) Verification Standard

All subsystem schematic sheets (`RA8HW-79` through `RA8HW-94`) inherit these mandatory gates:
1. **`scripts/check_*.py` Standard:** Every subsystem sheet must have a self-contained Python 3 check script reading machine-readable parameters (`specs/*.json` or exported KiCad XML netlist), checking worst-case resistor/voltage/temperature corners (`assert` on every margin), printing exact numerical results, and exiting `0`.
2. **`sim/run_all.py` SPICE Standard:** Every analog, power-sequencing, wet-port, EPD HV, and audio stability/protection study must register a deterministic batch `ngspice` test function in `sim/run_all.py`, write `.cir`/`.log` artifacts into `sim/out/`, enforce explicit numerical assertions (`meas` / `print`), and exit `0` across Windows (`C:\Spice64\bin\ngspice_con.exe`) and POSIX (`ngspice`).
