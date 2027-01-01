# RA8HW-78 Adversarial Pinmux, GLCDC EPD & I2C Isolation Audit

**Issue:** `RA8HW-78` (Adversarial Audit & Alternatives Pass)  
**Date:** 2026-12-15  
**Target MCU:** Renesas `R7KA8P1KFLCAC#UC0` (`PLBG0289JA-A`, 289-LFBGA, pin-compatible with RA8D2)  
**Authority Reference:** [`docs/reference/ra8p1_bga289_mipi.txt`](../reference/ra8p1_bga289_mipi.txt) (Table 1.17), `Renesas_RA8D2_MCU_Hardware_User_Manual.pdf` (`R01UH1065EJ0130`), and `E-Ink_ED060KHE_Display_Simplified_Specification.pdf`  
**Updated Artifacts:** [`specs/ra8p1_pinmux.json`](../../specs/ra8p1_pinmux.json), [`docs/architecture/ra8p1_pinmux_and_clocks.md`](ra8p1_pinmux_and_clocks.md), [`scripts/check_pinmux.py`](../../scripts/check_pinmux.py)

---

## 1. Executive Summary & Audit Findings

| Audit Area | Original v1 State | Adversarial Finding | Resolution Implemented | Status |
| --- | --- | --- | --- | --- |
| **GLCDC EPD Timing (`EPD_CKV`)** | `EPD_CKV` (`P807/N11`) assigned `LCD_TCON2_B` | RA8P1 GLCDC TCON only has **2 horizontal** generators (`STHA`, `STHB`, + `DE = STVB & STHB`) and **2 vertical** (`STVA`, `STVB`), plus **0 ELC outputs** (`Table 19.3`). `SPH` (`STHA`) + `LEH` (`STHB`) consume both H-TCONs, so `LCD_TCON2_B` cannot generate per-line `CKV` (1,072 pulses/frame). | Reassigned `EPD_CKV` (`P807/N11`) to **`GTIOC13A`** (`GPT13A`) paired with `EPD_OEH` (`P514`, `GTIOC13B`); `EPD_D0..D7` verified on `PORT9` for atomic `PORT9.PCNTR3` DMA-to-port fallback (`P515/GTIOC13A`). | **FIXED** |
| **I2C Multi-Controller (`I2C_PWR`)** | `TPS25751 I2Cm` & `RA8P1 IIC2_A` shared `BQ25798` (`0x6B`) on `I2C_PWR` | `TPS25751` `I2Cc` (`I2Cm`) datasheet forbids multi-controller sharing and requires external patch EEPROM (`0x50`) for dead-battery / SBU liquid detection. | Isolated `CAT24C512WI-GT3` (`0x50`) + `BQ25798RQMR` (`0x6B`) onto private **`I2C_PD_LOCAL`** (`TPS25751 I2Cc`, `LDO_3V3` PU); `RA8P1 I2C_PWR` is strictly single-controller using `I2Ct (0x20)` + `I2Cr`/`I2Cw` 4CC proxy. | **FIXED** |
| **Unpowered I2C Clamping (`I2C_SENS` & `I2C_PWR`)** | `XU316` (`0x42`), `ES9039Q2M` (`0x48`), `TT21100` (`0x24`), and `TPS651851` (`0x68`) lacked enforced `Ioff` isolators | Unpowered `+3V3_AUDIO_DIG`, `VDD_TOUCH_1V8`, or `+5V0_PERIPH` (`TPS651851` abs max `3.6 V`, no unpowered fail-safe spec) clamps `SDA/SCL` to ~0.3–0.7 V via ESD diodes and hangs `LIS2DTW12`/`OPT4001`/`MAX17261`. | Enforced **`TI PCA9306DCUR`** (`EN=TP_PWR_EN`) + **`2x SN74AXC1T45DBVR`** (`Ioff`) for `TT21100`; **`TI TCA9517ADGKR`** (`EN=AUDIO_DIG_EN`, ~9.7k DK vs `0` stock on non-A) for audio; **`TI TCA9517ADGKR`** (`EN=PERIPH_5V_EN`) for `TPS651851`. | **FIXED** |
| **Cross-Team Reconciliation (`@audit-power`, `@audit-modules`)** | `BQ28Z610` (`0x55`), `LM3644YFFR` (`0x63`, DSBGA), `USB_MUX_SEL` (`TS3USB221`), `>=15 V` `PD_PWR_GOOD` | Needed reconciliation with `MAX17261` (`0x36`), QFN/VSON `TPS61052` (`0x33`), `USB2512B-AEZG` hub, `0x0C` VCM reservation, and `>= 9 V/15 V` `PD_PWR_GOOD`. | Updated `MAX17261` (`0x36`), `TPS61052DRCT` (`0x33`, `FLASH_STROBE` only; `P908` `SPARE`; `P909` `CAM_SHUTTER_N` -> 14 spares), `USB_HUB_RESET_N` (`PD07/E15`), `0x0C` VCM on `IIC1_CAM`, and `check_pinmux.py` bidirectional parity. | **FIXED** |

---

## 2. GLCDC Direct-Drive Parallel EPD Feasibility Audit

### 2.1 `ED060KHE` Timing Requirements vs. RA8P1 Hardware (`HUM R01UH1065EJ0130`)
From `E-Ink_ED060KHE_Display_Simplified_Specification.pdf` (pp. 4–5):
- **Interface (34-pin `FH34S-34S-0.5SH(50)`):** 8-bit parallel source data `D0..D7` (`S1..S1448`, 4 px/byte -> **362 `CKH` clocks per line**), `G1..G1072` gate scan lines (**1,072 lines per frame**), plus 9 timing/mode signals:
  - **Source (line rate, ~40–65 kHz):** `CKH` (pin 8, pixel shift clock), `SPH` (pin 12, start pulse), `LEH` (pin 10, latch enable), `OEH` (pin 11, output enable).
  - **Gate (line + frame rate):** `CKV` (pin 28, **1 pulse per line** = 1,072/frame), `OEV` (pin 27, gate output mode/enable), `SPV` (pin 29, **1 pulse per frame**).
  - **Static/frame mode:** `XON` (pin 25, Eclipse mode / all-gate-on), `Border` (pin 31).

Inspecting Renesas `Renesas_RA8D2_MCU_Hardware_User_Manual.pdf` Chapter 63 (GLCDC, pp. 3749–3815) and Chapter 19 (ELC, pp. 820–830):
1. **8-bit Data Output (`LCD_DATA0_B..7_B`):** In `OUT_SET.FORMAT = 00b` (Parallel RGB888, `FRQSEL = 00b`, `SWAPON = 0`, `ENDIANON = 0`, Table 63.3 p. 3750) paired with a `CLUT8` (8 bpp) framebuffer where `CLUT[x] = 0x000000xx`, `LCD_DATA07..00` output the exact raw byte `x` directly at 1 byte per `LCD_CLK` (`~20–25 MB/s` vs. `480–640 MB/s` 32-bit SDRAM peak -> `<5%` SDRAM bandwidth, zero SDRAM pin conflicts).
2. **TCON Limitation (`Section 63.1.6` p. 3754, `63.2.50–55` pp. 3802–3809):**
   - The TCON block generates only **two vertical** signals (`STVA`, `STVB`, 1 pulse per frame in lines) and **two horizontal** signals (`STHA`, `STHB`, 1 pulse per line in pixels), plus `DE = STVB & STHB` (which shares `STHB`).
   - Assigning `EPD_SPH` (`P806`, `LCD_TCON0_B`) = `STHA`, `EPD_LEH` (`P805`, `LCD_TCON1_B`) = `STHB`, and `EPD_SPV` (`P513`, `LCD_TCON3_B`) = `STVA` exhausts both independent horizontal generators (`STHA`, `STHB`).
   - **Critical Defect Found in v1 Pinmux:** `EPD_CKV` (`P807/N11`) was set to `LCD_TCON2_B`. Because `CKV` must pulse **every horizontal line** (1,072 times/frame) at a distinct phase/width from `SPH` and `LEH`, `STVB` (per-frame) cannot drive `CKV`, and `DE` (`STVB & STHB`) is phase-locked to `LEH`.
   - **Fix Applied:** Reassigned `EPD_CKV` (`P807/N11`) to **`GTIOC13A`** (verified in Table 1.17: `IRQ11 / GTIOC13A / LCD_TCON2_B`), pairing with `EPD_OEH` (`P514`, `GTIOC13B`) on `GPT13`.
3. **GLCDC + GPT Synchronization Assessment:**
   - **ELC Check (`Table 19.3`, pp. 822–830):** GLCDC has **zero** ELC output events (only ICU interrupts `GLCDC_VPOS`, `GLCDC_L1UNDF`, `GLCDC_L2UNDF`). Thus `GPT13`/`GPT12` cannot be hardware-triggered on every `HSYNC` by GLCDC.
   - **Clean Co-Clocking Strategy:** Both `LCDCLK` and `PCLKD` (GPT clock) derive from `PLL1` (24 MHz crystal). Selecting an exact integer ratio (e.g., `PCLKD = 120 MHz`, `LCDCLK = 120 MHz`, `LCD_CLK = 20 MHz` -> exact `6:1` ratio) and setting `GPT13`/`GPT12` period = `6 * H_total` eliminates cumulative line drift across all 1,072 lines. Starting GPT once in the `GLCDC_VPOS` ISR incurs `<0.5 us` initial phase jitter, well inside a `2–4 us` horizontal blanking margin around `LEH` (`STHB`).

### 2.2 `epdiy`-Style DMA-to-Port Fallback Feasibility (`DMAC -> PORT9.PCNTR3`)
Every one of the 17 EPD pins (`P914, P915, P903, P902, P910..P913, P515, P806, P805, P807, P513, P514, P715, P714, P713`) is a high-speed high-drive `VCC` (`+3V3_MCU`) I/O port pin (Table 20.2 p. 839), zero input-only pins, zero SDRAM overlaps:
- **Atomic Data Port Writes (`Section 20.2.3`, p. 842):** Although `EPD_D0..D7` span non-contiguous Port 9 bits `{14, 15, 3, 2, 10, 11, 12, 13}` and Port 9 also hosts `P904` (`AUDIO_AUX_PG`), `P905..P907` (`EPD_WAKEUP/PWRUP/VCOM_CTRL`), and `P908` (`SPARE`), `P909` (`CAM_SHUTTER_N`), **32-bit writes to `PORT9.PCNTR3` (`0x4040_0128`)** (`POSR[15:0]` set / `PORR[15:0]` reset) update ONLY the 8 EPD data bits atomically with zero disturbance to `P904..P909`! A `256 x uint32_t` (`1 KiB` DTCM) lookup table maps each source byte to its `PCNTR3` word in a single DMAC transfer per clock.
- **DMA Clock Trigger:** In DMA-to-port mode, `EPD_CKH` (`P515`) switches from `LCD_CLK_B` to **`GTIOC13A`** (verified in Table 1.17) to generate the pixel clock and trigger `DMAC0` (Chapter 17, p. 729) on every cycle, while `EPD_CKV` (`P807`) switches to `GPIO_OUT` (toggling once per line in the end-of-row ISR alongside `SPH`, `LEH`, `SPV`, `OEH`, `OEV`).

---

## 3. I2C Multi-Controller & Powered-Off Backfeed Audit

### 3.1 Private `I2C_PD_LOCAL` Separation (`TPS25751 I2Cc`)
- **Defect:** Sharing `BQ25798` (`0x6B`) between `TPS25751 I2Cc` (`I2Cm`) and `RA8P1 IIC2_A` (`I2C_PWR`) violates TI's `TPS25751` single-controller `I2Cc` architecture and creates bus contention during dead-battery / boot transitions.
- **Fix:** Moved `CAT24C512WI-GT3` (`0x50`, mandatory boot/wet-port patch EEPROM) and `BQ25798RQMR` (`0x6B`) onto dedicated private **`I2C_PD_LOCAL`** (`TPS25751 I2Cc`, `2.2k` pull-ups to `TPS25751 LDO_3V3`). `RA8P1 I2C_PWR` (`IIC2_A`) is now strictly single-controller (`multi_master: false`) and reads/writes `BQ25798` cleanly via `TPS25751 I2Ct` (`0x20`) `I2Cr`/`I2Cw` 4CC proxy commands.

### 3.2 Power-Gated Target Isolation (Eliminating Unpowered ~0.3 V Bus Clamping)
Every switched-domain I2C device now has an explicit hardware isolator checked by `scripts/check_pinmux.py`:

| Bus | Target(s) | Addr | Switched Domain | Enable Signal | Hardware Isolator & Rationale |
| --- | --- | --- | --- | --- | --- |
| `I2C_SENS` | `TT21100-56LQI44` | `0x24` | `VDD_TOUCH_1V8` | `TP_PWR_EN` | **`TI PCA9306DCUR`** (`VREF1=VDD_TOUCH_1V8`, `VREF2=+3V3_MCU`, `EN=TP_PWR_EN`; `100k+` DK stock). Plus **`2x TI SN74AXC1T45DBVR`** (`Ioff` + `VCC_isolation < 100 mV`, `30k+` DK stock) on `TP_INT_N` & `TP_XRES_N`. |
| `I2C_SENS` | `XU316` (`0x42`), `ES9039Q2M` (`0x48`) | `0x42`, `0x48` | `+3V3_AUDIO_DIG` | `AUDIO_DIG_EN` | **`TI TCA9517ADGKR`** (`VCCA=+3V3_MCU`, `VCCB=+3V3_AUDIO_DIG`, `EN=AUDIO_DIG_EN`; `Ioff` Hi-Z when `+3V3_AUDIO_DIG=0`). Avoids `PCA9306` 3.3V-to-3.3V headroom limit and avoids `TCA9517DGKR` (`0` DK/Mouser stock vs `~9,790` DK / `~3,454` Mouser on `TCA9517ADGKR`). |
| `I2C_PWR` | `TPS651851RSLR` | `0x68` | `+5V0_PERIPH` | `PERIPH_5V_EN` | **`TI TCA9517ADGKR`** (`VCCA=+3V3_MCU`, `VCCB=+3V3_SYS`, `EN=PERIPH_5V_EN`). Adversarial catch: `TPS651851` datasheet (`SLVSAQ8G`) caps `SDA/SCL` at `3.6 V` abs max with no unpowered `Ioff` fail-safe claim when `VIN` (`+5V0_PERIPH`) is `0 V` at MCU boot. |
| `IIC1_CAM` | `OV5640 / Pcam 5C` | `0x3C` (res `0x0C`) | `CAM_3V3` | `CAM_PWR_EN` | Onboard `Pcam 5C` **`GTL2002`** FET translator/isolator gated by `CAM_3V3` on dedicated `IIC1_A` (`ICFER.FMPE=1`). |

*(Always-on MCU/pack targets `LIS2DTW12` `0x18` and `OPT4001` `0x44` on `+3V3_MCU`, `TPS61052` `0x33` on `+3V3_SYS`, `TPS25751 I2Ct` `0x20` on `+3V3_AON`, and `MAX17261` `0x36` on `2S_PACK_AON` never clamp their buses when MCU is running.)*

---

## 4. Reconciled Cross-Team Updates (`@audit-power` & `@audit-modules`)

- **2S Gauge & Protector:** `MAX17261METD+T` (`0x36` on `I2C_PWR`, `GAUGE_ALERT_N` on `P005/R11`) replaces `BQ28Z610` (`0x55` retained as prod alt); `S-8252AAG-M6T1U` + `BQ29209DRBR` operate autonomously with zero extra MCU pins.
- **Rear Flash Driver:** `TPS61052DRCT` (`10-VSON 3x3 mm`, `0x33` on `I2C_PWR`) replaces 0.4 mm DSBGA `LM3644YFFR` (`0x63`). `FLASH_STROBE` (`P206/B15`) drives `FLASH_SYNC` (`100k` PD; `ENVM` `100k` PD); `FLASH_HWEN` (`P908/B13`) and `FLASH_TORCH_EN` (`P909/B14`) later allocated to `CAM_SHUTTER_N` (`IRQ21-DS`, 14 total spare port balls).
- **USB-C HS Hub:** `USB2512B-AEZG` replaces `TS3USB221` mux; `PD07/E15` repurposed from `USB_MUX_SEL` to `USB_HUB_RESET_N` (`24 MHz` XTAL dedicated to hub).
- **Camera & Audio:** Optional `0x0C` VCM AF address reserved on `IIC1_CAM`; `PD_PWR_GOOD` (`P411/M14`) aligned to `>= 9 V / 15 V` PD contract; headphone amp GPIOs (`AUDIO_DESK_EN`, `AUDIO_HP_RAIL_SEL`, `AUDIO_GAIN_SEL`, `AUDIO_MUTE_RELAY_N`, `AUDIO_FAULT_N`) verified compatible with `2x OPA1622IDRCR + 2x OPA1656IDR + 8x BUF634AIDR`.

---

## 5. Automated Verification Output

Executed with `python`:

```text
> python scripts/check_pinmux.py
PINMUX VALIDATION PASS: 289/289 balls verified (185 active + 14 spare ports + 90 dedicated), 22 unique IRQs (7 -DS wake), 7 unique GTIOCs, 4 I2C buses / 12 devices (0 multi-master, 0 collisions, 5 power-gated isolated), 28/28 power_budget GPIOs covered, 100% specialty_modules.json, power_budget.json & Table 1.17 match.
```
