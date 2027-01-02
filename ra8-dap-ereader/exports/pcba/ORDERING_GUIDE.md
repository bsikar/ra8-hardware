# ra8-dap-ereader Rev 1.0 — PCBA Ordering & Cost-Optimization Guide

Generated from `ra8-dap-ereader_rev1.kicad_pcb` (read-only; SHA256 `CCB51C24C569B7DA01D4E54C4BF5B6F89942B94CDD5AC06C3837C936DC231D8C`) with zero copper or routing changes.

## 1. Cost-Saving Consolidation Summary

| Metric | Before (Original PCB MPNs) | After (Consolidated PCBA BOM) | Delta |
| --- | ---: | ---: | ---: |
| **Populated placements** | 1162 (817 Top / 345 Bottom) | 1162 (817 Top / 345 Bottom) | `0` (exact 1:1 parity) |
| **Unique MPNs (all parts)** | 262 | 248 | **-14 unique lines** |
| **Unique R/C passive MPNs** | 138 | 124 | **-14 passive lines** |
| **JLCPCB Basic parts (`$0` feeder fee)** | 0 mapped | **25 unique lines (558 placements)** | **+25 `$0`-fee lines** |
| **Additional exact UNI-ROYAL/Samsung consolidations** | — | 63 placements | Deduplicated duplicate SKUs |
| **Estimated JLCPCB feeder-fee savings** | — | **`$58–$117`** | At `$1.50–$3.00` per extended line |

### Protected Parts (Zero Substitutions Applied)
- All `0.1%` precision thin-film resistors (`TNPW0603*`, `RG1608*`, `RT0603B*` — except `R164` 33R SD clock moved to Basic `0603WAF330JT5E` and `RT0603BRD07200KL` upgraded to `TNPW0603200KBEEA`).
- All `C0G`/`NP0` capacitors (`*5C*`, `*NP0*`, `*C0G*`, `*5GACTU*`).
- All audio signal-path & reference `X7R` capacitors: `18× C1608X7R1E105K080AB` (`1 µF 25V X7R`, including `C491/C492` `MIC_MEMS_P/N`, `C495/C496` `ADC_IN1P/M`, `C439..C442`, `C470..C473`, `C497/C498`) and `6× C2012X7R1C106K125AC` (`10 µF 16V X7R`, `C339/C340/C345/C351/C352/C358`) are kept strictly **`X7R`** (never downgraded to `X5R`).
- All `50V`/`100V` `1206`/`1210` MLCCs, `10nF 100V`, high-power/current-sense resistors (`PMR10*`, `PMR18*`, `WSLP*`, `CRCW080522R0FKEAHP`, `CSR1206*`, `ERA-6A*`), and `NCP18XH103F03RB` NTC.
- All active ICs, diodes, MOSFETs, inductors, relays, crystals, connectors, and wireless modules.
- All `6` DNP parts are excluded (`R235B`, `R250`, `R258`, `R259`, `R260`, `R262`).

## 2. Files to Upload

- **Gerbers & Drills (both fabs):** `exports/ra8-dap-ereader_rev1_gerbers.zip` (29 files incl. `FAB_NOTES.txt`)
- **For JLCPCB:**
  - BOM: `exports/pcba/ra8-dap-ereader_rev1_jlcpcb_bom.csv`
  - CPL: `exports/pcba/ra8-dap-ereader_rev1_jlcpcb_cpl.csv`
- **For PCBWay:**
  - BOM: `exports/pcba/ra8-dap-ereader_rev1_pcbway_bom.csv`
  - CPL: `exports/pcba/ra8-dap-ereader_rev1_jlcpcb_cpl.csv` (standard `Designator, Mid X, Mid Y, Layer, Rotation` format)

## 3. PCB Spec Selections (Must Match `FAB_NOTES.txt`)
- Layers: **16** (`JLC16161H-3313` or equivalent `1.6 mm` stackup, `1 oz` outer / `0.5 oz` inner)
- Dimensions: **`112.0 × 154.0 mm`**
- Surface Finish: **ENIG (`2 µin Au`)**
- Via Process: **IPC-4761 Type VII POFV** (resin-filled & copper-capped via-in-pad; free on 6–20L at JLCPCB)
- Impedance Control: **Yes** (`In2/In3`: `100 Ω` MIPI CSI-2, `90 Ω` USB HS)
- Assembly: **Double-sided Standard PCBA**, **X-ray inspection required** (`U1` BGA-289, `U100` BGA-54, `U101` BGA-24, `U310` DSBGA-6, plus 34 QFN/DFN/LGA packages)

## 4. Specialty Parts to Check Before Ordering
1. **`NBA1-24-001` (`J402`, Pentaconn 4.4 mm jack):** Not on DigiKey/Mouser. Order direct from Pentaconn shop / Sengoku and either consign or hand-solder locally.
2. **`FSC-BT1058` (`U405`, BT 5.3 / LE Audio module):** Order direct from Feasycom / BCD Atlantik and consign (or request PCBWay turnkey sourcing).
3. **`ZDSD64GLGEAG-R` (`U108`, 8 GB SD NAND LGA-8):** Not on DigiKey/Mouser; check live LCSC stock before releasing the build.
4. **Coilcraft Inductors (`XGL4020*` / `XGL4030*` on `L1`, `L300`, `L304`, `L400`, `L405`, `L407–L409`):** Order direct from Coilcraft if DigiKey/LCSC is short. Note `L407`/`L408` (`XGL4030-682MEC`) are `3.0 mm` tall (+1.0 mm Z-clearance vs `XGL4020`).

## 5. Mandatory Pre-Checkout Checks
- **JLCPCB Reel Rotation Offsets (Action Required):** `exports/pcba/ra8-dap-ereader_rev1_jlcpcb_cpl.csv` exports **raw KiCad placement angles (`0°` JLCPCB tape-and-reel offset deltas applied)**. Before checkout, inspect EVERY polarized / asymmetric part in the interactive **JLCPCB 3D placement / rotation viewer** and rotate any part whose LCSC tape-and-reel zero-angle differs from KiCad (typically `90°`, `180°`, or `270°` on `SOT-23`, `SOT-23-5/6`, `SOIC`, `VSSOP`/`MSOP`, `QFN`/`DFN`/`UQFN`/`VQFN`, `BGA`/`LGA`, diodes/LEDs, and `USB-C` receptacles).
  - Double-check pin-1 orientation on `U1` (BGA-289), `U100` (BGA-54), `U101` (BGA-24), `U310` (DSBGA-6), `U400` (XU316), `U415` (ES9039Q2M), `U213` (BQ25798), `U437` (LT8582), `U108` (SD NAND LGA-8), `U429..U436` (BUF634AIDDAR), `U459` (SOT-23-5), all diodes/LEDs, and `J200`/`J200B` USB-C receptacles.
- Confirm both `exports/ra8-dap-ereader_rev1_cpl.csv` and `exports/pcba/ra8-dap-ereader_rev1_jlcpcb_cpl.csv` show exact `1,162` rows (`0` DNP resistors, `0` `TP*` test points, `0` `MH*` mounting holes).
- Verify any blank `LCSC Part #` rows in JLCPCB's parts matcher: switch to **Basic** whenever the exact same value/rating/package is offered in Basic (especially the 10 UNI-ROYAL `0603WAF*` and 2 Samsung `CL10B103*` lines left blank here so no unverified C-number is guessed). Do **not** substitute `X5R` for the protected `X7R` audio/signal capacitors.
- For **1–5 prototype units**, PCBWay Full Turnkey is typically easiest (single invoice, human CAM team orders DigiKey/Mouser parts for you). For **lower cost**, JLCPCB + Parts Manager Global Sourcing works well if you do not mind pre-ordering out-of-library parts and waiting 9–15 business days for them to arrive at JLCPCB's warehouse.
