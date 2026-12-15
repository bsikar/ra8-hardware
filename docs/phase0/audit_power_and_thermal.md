# Phase 0 Adversarial Audit & Trade Study: Power, Wet-Port, Gauge, Thermals & Verification (`RA8HW-77`)

- **Document ID / Issue:** `RA8HW-77` (Phase 0 Adversarial Audit)
- **Date:** 2026-12-15
- **Author:** `audit-power`
- **Status:** Complete — All findings reconciled in [`rev1_requirements_and_power_budget.md`](rev1_requirements_and_power_budget.md), [`specs/power_budget.json`](../../specs/power_budget.json), [`scripts/check_power_budget.py`](../../scripts/check_power_budget.py), and [`sim/run_all.py`](../../sim/run_all.py). (**NO PURCHASING**, **NO KiCad EDITS**.)

---

## Executive Summary of Findings & Fixes

| # | Audit Area | Defect / Risk Found | Locked Upgrade / Resolution | Verification |
| --- | --- | --- | --- | --- |
| 1 | **Handheld Thermal Model (`§4.2`)** | Assumed `R_theta_ca = 2.0 K/W` (unrealistic isothermal front+back assumption) and `2.0 W/ch @ 32 ohm` continuous sine (`> 77–83 C` at realistic `4.8 K/W`!). | Updated to **`R_theta_ca = 4.8 K/W`** (`4.5–6.0 K/W` band), `OPA1656 + BUF634A` `Iq = 6.9 mA/leg` (`27.6 mA` total), **`1.5 W/ch` peak music @ `32 ohm`** (`54.9 C` @ 12 dB CF, `35 C` amb) w/ **thermal foldback to `±5 V`** on sustained `0 dBFS` sine, and **`400–500 mW/ch` @ `300 ohm`** (`<= 52.6 C` continuous-safe). | `check_power_budget.py` + `ngspice` `handheld_thermal_rc_transient` |
| 2 | **2S UVLO Divider & Supervisor** | `TPS3808G01DBVR` showed **0 immediate shelf stock** on DK/Mouser in live checks; `1.47 MOhm / 100 kOhm` divider (`4.05 uA`) creates `±36.75 mV` `I_SENSE` shift (`-203 mV` in SPICE w/ `50 MOhm` PCB flux path -> `6.06 V`, violating `6.00 V` floor under corner tol). | Replaced with **`TPS3700DDCR`** (`~39,301` in stock DK @ `$2.52`, `1.8–18 V` `VDD`, `0.400 V ± 1.0%`) + **`154 kOhm / 10.0 kOhm`** `0.1%` divider (`39.4 uA` = `1,578x` `I_SENSE_max`, `< 23 mV` leaky shift, min corner `6.2670 V > 6.00 V`). | `check_power_budget.py` + `ngspice` `uvlo_divider_bias_audit` |
| 3 | **2S Fuel Gauge & Protector** | `BQ28Z610DRZR-R1` (`0x55`) requires TI **`EV2400` + `bqStudio` ChemID/golden-image programming** for 1–2 unit prototypes; `BQ29209DRBR` alone is secondary OV + cell balancer (no UV/OCD/SCD). | Locked zero-programmer primary trio: **`MAX17261METD+T`** (`0x36`, ModelGauge m5 EZ, `$5.85`, ~5,080 DK) + **`S-8252AAG-M6T1U`** (2S OV/UV/OCD/SCD FET protector, `$2.36`, DK in stock) + **`BQ29209DRBR`** (`4.30 V` secondary OV + 15 mA cell balance, `$1.07`, ~3,116 DK). Retained `BQ28Z610` as prod alt. | `check_power_budget.py` + `specs/power_budget.json` |
| 4 | **`TPS25751` Wet-Port, EEPROM & Private Bus** | Confirmed `I2Cc` (`I2Cm`) forbids multi-controller sharing with `RA8P1 I2C_PWR`, and an external I2C patch EEPROM is **mandatory** for dead-battery/MCU-off wet-port & charger control. | Verified SBU liquid detect (`GPIO4/LD1`, `GPIO5/LD2`, `100 kOhm / 1 MOhm` + biasing FETs, `SLVUCR8` `0x98`); locked **`CAT24C512WI-GT3` (`0x50`, `~$0.86` DK)** + `BQ25798` (`0x6B`) onto private **`I2C_PD_LOCAL`** pulled up to `TPS25751 LDO_3V3`. `RA8P1` uses `I2Ct (0x20)` + `I2Cr`/`I2Cw` proxy. | `check_power_budget.py` + `ngspice` `wetport_ovp_and_sbu_detect` |
| 5 | **`LT8582` & `LM3644` Package / BOM Audit** | `LM3644YFFR` uses an assembly-hostile **0.4 mm pitch 12-DSBGA**; `TPS65131` cannot serve desktop rails (`Vin <= 5.5 V`, `200–350 mA` max). | Replaced `LM3644YFFR` (`0x63`) with **`TPS61052DRCT`** (`10-VSON 3x3 mm` **ACTIVE**, `0x33`, `$2.08`, ~313 DK / ~106 Mouser, POR shutdown `0.3 uA`). Retained **`LT8582EDKD#TRPBF`** (`24-DFN`, `$12.94`, ~3,080 DK) over `TPS65131` (rejected) and discrete `LM5155 + LMR51420` (fallback). | `check_power_budget.py` + `specs/power_budget.json` |
| 6 | **USB Hub (`USB2512B-AEZG`) Integration** | `TS3USB221` mux forced disconnect between `RA8P1` and `XU316` (per `@audit-modules`). | Added **`+3V3_USB`** (`70 mA max` from `+3V3_SYS`) for `USB2512B-AEZG` (`$1.76–$1.89`, ~9.4k DK); updated `sys33_typical_heavy_a = 1.968 A <= 3.0 A`. | `check_power_budget.py` |

---

## 1. Handheld Thermal Model Audit (`R_theta_ca = 2.0 K/W` Bug)

### 1.1 First-Principles Enclosure Thermal Resistance
A 6-inch handheld e-reader chassis (~`112 × 154 × 8.5 mm`) has total outer surface area `A_total ≈ 0.039 m²`. In still `35 C` air (`h_rad ≈ 6.1 W/(m²·K)` for anodized/matte finish at `ε = 0.85` + natural convection `h_conv ≈ 4.5–5.5 W/(m²·K)` -> `h_eff ≈ 10.6–11.6 W/(m²·K)`):
- `2.0 K/W` would require `A_eff = 1 / (2.0 * 11.5) ≈ 0.043 m²` — meaning the **entire** front glass, edges, and backplate are 100% isothermal.
- In reality, the front E Ink glass + air gap / frontlight PMMA lightguide is thermally resistive, and when resting on a desk, bottom/rear natural convection is partially restricted. Heat spreads primarily through the internal PCB + rear aluminum plate (`A_eff ≈ 0.017–0.020 m²` with `~0.8` spreading factor), giving **`R_theta_ca = 4.5–6.0 K/W`** (**`4.8 K/W` nominal design basis**).

### 1.2 Continuous `0 dBFS` Sine vs. Real Music Program (`10–12 dB` Crest Factor)
Coordinating with `@audit-modules`, the desktop balanced stage uses **`2x OPA1656IDR` + `8x BUF634AIDR`** (`2x` paralleled buffers per BTL leg with `0.22 ohm` ballast, `BW` pin floating = `1.5 mA/buf`, total **`Iq = 27.6 mA = 6.9 mA/leg`** vs the prior `20.0 mA/leg` placeholder) and `digital_and_dac_vsys_w = 1.55 W` (`RA8P1` idle + `USB2512B` `0.23 W` + `XU316` + `ES9039Q2M` + `OPA1612` + `EPD` idle):

| Operating Point | Rails | `Vrms` (diff) | Headroom / Leg | Music (`12 dB` CF) Heat / `T_case @ 35 C` (`@ 25 C`) | Cont. `0 dBFS` Sine Heat / `T_case @ 35 C` | Verdict |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Old `32 ohm @ 2.0 W/ch` (`2.0 K/W`) | `±8.5 V` | 8.00 V | 2.84 V | *(not modeled)* | 9.56 W / `54.1 C` *(actually **`80.9 C` @ `4.8 K/W`**!)* | **FAIL** |
| **New `32 ohm @ 1.5 W/ch` peak** | `±8.5 V` | 6.93 V | **3.60 V** | **4.15 W / `54.9 C` (`44.9 C`)** | 7.44 W / **`70.7 C` uncapped** | **Safe on music; mandatory thermal foldback to `±5 V` (`49.9 C`) on sustained sine** |
| **New `300 ohm @ 400 mW/ch`** | `±12.0 V` | 10.95 V | **4.25 V** | **2.93 W / `49.1 C` (`39.1 C`)** | **3.64 W / `52.5 C`** | **PASS continuous & music** |
| **New `300 ohm @ 500 mW/ch`** | `±12.0 V` | 12.25 V | **3.34 V** | **2.97 W / `49.2 C` (`39.2 C`)** | **3.67 W / `52.6 C`** | **PASS continuous & music** |

- **Note on `10 dB` Compressed Music:** At `10 dB` CF (`32 ohm @ 1.5 W/ch` peak, Laplace PDF), total heat is `4.52 W`, yielding **`46.7 C` at `25 C` ambient** and `56.7 C` at `35 C` hot ambient (where firmware thermal foldback at `T_board >= 50 C` steps down cleanly).
- **SPICE Transient (`sim/run_all.py: handheld_thermal_rc_transient`, `C_th = 100 J/K`):** Verified uncapped `0 dBFS` sine hits `70.64 C`, `12 dB` music settles at **`54.88 C`**, and thermal foldback at `t = 300 s` caps peak temperature at **`51.61 C`** and settles at **`49.89 C`**.

---

## 2. 2S UVLO Supervisor & Divider Impedance Fix (`TPS3700DDCR`)

### 2.1 Root Cause in Prior Spec
1. **High-Z Divider Vulnerability:** `1.47 MOhm / 100 kOhm` drew only `4.05 uA` at `6.36 V` (`~162x` TI's `±25 nA` `I_SENSE` max). By KCL, `V_SYS_trip = V_IT * (1 + R_top/R_bot) + I_SENSE * R_top`. While `25 nA * 1.47 MOhm` alone is `±36.75 mV` (`±577 mV` if mistakenly multiplied by `15.7`), any realistic board/flux leakage across `1.47 MOhm` (`50 MOhm` parallel contamination + `-25 nA` `I_SENSE` out of pin) shifts `V_trip` by **`-203.2 mV`** in `ngspice` (`6.263 V -> 6.060 V`), leaving almost zero margin above the `6.00 V` pack floor before adding resistor/reference tolerance.
2. **Stock Risk on `TPS3808G01DBVR`:** Live distributor queries showed **0 immediate shelf stock** on DigiKey and Mouser for `TPS3808G01DBVR` / `DBVT` / `DRVR` (factory lead-time/backorder).

### 2.2 Selected Fix: `TPS3700DDCR` + `154 kOhm / 10.0 kOhm` (0.1%, 25 ppm/C)
- **Selected IC:** **`TPS3700DDCR`** (TI, TSOT-23-6, **~39,301 in stock DigiKey @ `$2.52` qty-1**).
  - `VDD = 1.8–18 V`, `V_IT+ = 0.400 V ± 1.0%` (`-40..125 C`), `V_HYS = 5.5 mV` typ (`V_IT- = 0.3945 V`), `I_IN_max = ±25 nA` (`±15 nA` near `0.4 V`, `±25 nA` worst-case spec).
- **Divider (`154 kOhm / 10.0 kOhm`):**
  - `I_div @ 6.47 V = 39.4 uA` (**`1,578x` `I_SENSE_max`**, >15x TI SLVA450's `100x` rule; only `0.29 mW` at `7.4 V`).
  - `I_SENSE_max * R_top = ±3.85 mV`.
  - Worst-case corner across `±1.0%` `V_IT`, `3–10 mV` `V_HYS`, `0.1%` R tol + `25 ppm/C * 100 C`, `±25 nA` `I_SENSE`, AND `50 MOhm` PCB flux leakage: **`[6.2670 V, 6.6236 V]`** (`> 6.00 V` pack cutoff!).
  - Verified in `ngspice` (`uvlo_divider_bias_audit`): leaky shift drops from **`-203.2 mV` (`1.47 MOhm`)** to **`-22.5 mV` (`154 kOhm`)**.
- **Alternative Rejected (`TPS3840DL16DBVR`):** `TPS3840` senses through its `VDD` supply pin (`Iq ~ 350 nA–1 uA` varying with `RESET#` state and temperature), creating variable loading across the divider, and `VDD_max = 10 V`. `TPS3700DDCR` keeps `VDD` on `+3V3_AON` (`3.3 V`) and `INA+` as a clean high-Z comparator input (with `INB-`/`OUTB` available for optional `VSYS` OV).

---

## 3. 2S Fuel Gauge & Protector Trade Study (`MAX17261` vs `BQ28Z610`)

| Option | Qty-1 Price & Stock | Programmer Required? | 2S Primary OV/UV/OCD/SCD? | Cell Balancing? | Prototype Verdict |
| --- | --- | --- | --- | --- | --- |
| **`MAX17261METD+T` (`0x36`) + `S-8252AAG-M6T1U` + `BQ29209DRBR`** | `$5.85` (~5,080 DK) + `$2.36` (DK in stock) + `$1.07` (~3,116 DK / ~14k Mouser) = **`$9.28`** | **NO** (ModelGauge m5 EZ initialized by `RA8P1` via I2C; hardware OTP/preset thresholds) | **YES** (`S-8252AAG`: `4.30 V` OV, `2.80 V` UV, `0.150 V` OCD across dual N-FETs `~25-30 mOhm` -> `5-6 A`, `0.500 V` SCD) | **YES** (`BQ29209`: 15 mA auto balance + `4.30 V` secondary OV) | **LOCKED PRIMARY** (zero-tool prototype bring-up) |
| `MAX17261METD+T` + `BQ29209DRBR` *(without `S-8252`)* | `$6.92` | NO | **NO** (`BQ29209` is secondary OV + balancer ONLY; lacks UV, OCD, SCD FET drive) | YES | **REJECTED** (incomplete protection) |
| `MAX17320G20+` | `$6.00–$7.50` (DK/Mouser) | Optional EVKIT (`~$140`); **7-write NVM endurance limit** | YES (integrated) | YES (integrated) | Fallback (risk of burning limited NVM writes during proto debug) |
| `BQ28Z610DRZR-R1` (`0x55`) | `$4.56` (~1,633 DK / ~4,967 Mouser) | **YES** (TI `EV2400` + `bqStudio` ChemID & golden image) | YES (high-side CHG/DSG) | YES | **Production Alt** (too high friction for 1–2 proto units) |

- **Note on `S-8252AAG-M6T1U` Low-Side FET Topology:** Unlike high-side `BQ28Z610`, `S-8252AAG` drives back-to-back low-side N-FETs (`PACK-` to `BATT-`). During overdischarge (`< 5.60 V` pack) or discharge overcurrent (`> 5–6 A`), `DOUT` turns off `VSYS` anyway; during overcharge (`COUT` off), the `CHG` FET body diode still passes discharge current, keeping `PACK-` referenced to `BATT-` so `MAX17261` (`0x36`) I2C telemetry remains uninterrupted.

---

## 4. `TPS25751SRSMR` Wet-Port, Mandatory EEPROM & Private `I2C_PD_LOCAL`

Verified against TI `TPS25751` datasheet/TRM (`SLVSH93` / `SLVSG97` / `SLVUCR8`):
1. **SBU Liquid Detection Exists:** `TPS25751SRSMR` natively supports SBU1/SBU2 liquid detection and corrosion mitigation on **`GPIO4/LD1`** (pin 26) and **`GPIO5/LD2`** (pin 27) via internal ADC (`SLVUCR8` reg `0x98`), requiring external biasing (`R_up = 100 kOhm` to `LDO_3V3`, `R_down = 1 MOhm` to `GND`, and external PMOS/NMOS switches behind `TPD6S300ARUKR`). Note BC1.2 on `GPIO4/5` cannot be enabled simultaneously with `LD1/LD2`.
2. **External Boot EEPROM Is Mandatory:** For dead-battery or MCU-off boot (`VBUS -> LDO_3V3`), `TPS25751` MUST load its configuration patch bundle from an external I2C EEPROM at **`0x50`** (`ADCIN1/2` strapped accordingly). Without it, `TPS25751` boots to generic unconfigured safe mode and neither runs liquid detection nor initializes `BQ25798`. Selected **`CAT24C512WI-GT3`** (`512 Kbit`, 8-SOIC, `0x50`, `~$0.86` DK qty-1; `CAT24C256WI-GT3` `~$0.77` as 256 Kbit alt).
3. **Private `I2C_PD_LOCAL` Bus Is Mandatory:** TI explicitly forbids multi-controller operation on `TPS25751 I2Cc` (`I2Cm`). Both `CAT24C512WI-GT3 (0x50)` and `BQ25798RQMR (0x6B)` sit exclusively on **`I2C_PD_LOCAL`** pulled up to `TPS25751 LDO_3V3`. `RA8P1 I2C_PWR` connects ONLY to `TPS25751 I2Ct (0x20)` and uses 4CC `I2Cr`/`I2Cw` proxy commands for charger telemetry/overrides.
4. **Alternatives Evaluated:**
   - `STUSB4500` (`~$2.20`): Sink NVM only; **no native SBU liquid detection**, no charger `I2Cc` state machine.
   - `TPS25730`: Fixed autonomous sink PDOs without `I2Cc` charger control or host `I2Ct` telemetry.
   - **Verdict:** Keep `TPS25751SRSMR` + `CAT24C512WI-GT3` + `I2C_PD_LOCAL`.

---

## 5. `LT8582EDKD#TRPBF` & `LM3644YFFR` Assembly / Alternative Audit

### 5.1 Desktop Dual-Rail Converter (`LT8582EDKD#TRPBF` vs. Alternatives)

| Part / Architecture | Vin Range | `±8.5..12 V` Iout Capability | Qty-1 Price & Stock | Verdict |
| --- | --- | --- | --- | --- |
| **`LT8582EDKD#TRPBF`** (24-DFN `7x4 mm`) | `2.5–22 V` (`VSYS` direct) | Dual `3 A` switches/ch (`> 1.0 A` @ `±12 V`), synced `200 kHz–2.5 MHz` | **`$12.94`** (~3,080 in stock DK) | **LOCKED PRIMARY** (single synced IC, `0.5 mm` DFN, plenty of current for `2x 32 ohm`) |
| `TPS65131RGER` (24-VQFN) | `2.7–5.5 V` (cannot run on `VSYS`) | `~200–350 mA` @ `±12 V` from `5 V` (`2 A` switch limit) | `$4.86` (~1,479 DK) | **REJECTED** (insufficient current for `306–500 mA` `32 ohm` BTL peaks; needs `5 V` pre-reg) |
| `TPS55288RPMR` + `LMR33620` / `LMR51420` | `4.5–36 V` | `> 1.5 A` / rail | `$6.26 + $1.49 = $7.75` (DK) | Viable cost-reduction alt (2 unsynced switching loops, larger area) |
| `LM5155DSST` + `LMR51420YDDCR` | `4.5–36 V` | `> 1.5 A` / rail | `$2.99 + $1.49 = $4.48` (+ ext FET) | BOM-cost fallback if `LT8582` OOS |

### 5.2 Rear Flash/Torch LED Driver (`TPS61052DRCT` Replacing `LM3644YFFR`)
- **Problem with `LM3644YFFR`:** `12-ball 0.4 mm pitch DSBGA` (`1.6 × 1.2 mm` WLCSP) introduces fragile BGA/CSP solder-joint and hand-rework risk on 1–2 unit prototypes.
- **Selected Upgrade: `TPS61052DRCT`** (TI, **ACTIVE**, **10-VSON `3.0 × 3.0 mm`** with exposed PowerPAD):
  - **Qty-1 Stock & Price:** **~313 in stock DigiKey (`$2.08`) / ~106 in stock Mouser (`$2.08`)**.
  - **Electrical Fit:** `2.5–6.0 V` `AVIN` (fed from `+3V3_SYS`), `2 MHz` synchronous boost up to **`1200 mA`** constant-current LED drive (`100 mA` torch, `500 mA` flash well within rating), **POR defaults to Shutdown (`0.3 uA` typ)**, `ENVM` (`100k PD` -> stays in LED current mode), and `FLASH_SYNC` (`100k PD` -> `FLASH_STROBE` `P206/B15`).
  - **I2C Address Change:** Moves from `0x63` (`LM3644`) to **`0x33`** on `I2C_PWR` (zero global collisions). `FLASH_HWEN` (`P908/B13`) and `FLASH_TORCH_EN` (`P909/B14`) are retired to spare.

---

## 6. Verification Summary

- `python scripts/check_power_budget.py` -> **EXIT 0** (25 rails verified, `TPS3700DDCR` `I_SENSE` + PCB leakage corners `[6.2670, 6.6236] V > 6.00 V`, `R_theta_ca = 4.8 K/W` music vs sine thermals, 12 I2C devices across 4 buses with zero collisions).
- `python sim/run_all.py` -> **EXIT 0** (`ngspice` all 5 benches pass: `lc_power_filter_smoke`, `rc_inrush_smoke`, `uvlo_divider_bias_audit`, `wetport_ovp_and_sbu_detect`, and `handheld_thermal_rc_transient`).
