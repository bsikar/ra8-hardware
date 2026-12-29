#import "template.typ": *

#chapter_header(
  5,
  "Direct-Drive E-Ink EPD, Capacitive Touch & Dual-Temp Frontlight",
  sheets: "P13 (display_epd.kicad_sch) & P14 (display_touch_frontlight.kicad_sch)",
  summary: [
    Complete chip-by-chip electrical, analytical, Ngspice, bench-testability, and mechanical/DFM verification of the RA8 Revision 1.1 display subsystem across Sheets P13 and P14. Covers the direct-drive `6.0"` Carta 1300 `ED060KHE` (`VD1405-FOH` / Kobo Clara BW `X-N365-NTX-EPD-0`) parallel interface (`J300`), the `TPS651851RSLR` high-voltage EPD PMIC (`U300`, `D300–D303`, `TH300`, `Q306`) with `0.40 mm` `EPD_HV` creepage enforcement, zero-offset and `1.8 V ↔ 3.3 V` `PCA9306DCUR` I2C isolators (`U301`, `U304`), `I_off`-isolated `SN74AXC8T245PWR` / `SN74AXC1T45DBVR` bus shifters (`U325–U327`, `U305–U306`) incorporating the TI `SCES875C` Table 7-1 `DIR1=H, DIR2=L` fix, `0.50 A` `TPS22950CDDCR` load switches (`U323`, `U302`, `U303`), dual-CCT `TPS61165DBVR` boost frontlight drivers (`U307`, `U308`, `D304–D305`, `C334/C337`), dual-contact Hirose `FH34SRJ` ZIF connectors (`J300–J302`) with `0.25 × 0.65 mm` paste reduction and `28–29 mm` 3D enclosure wrap geometry, and all `17` `PCB Copper Pad` bench test points (`TP300–TP309`, `TP316–TP318`, `TP324–TP327`).
  ],
) <ch05-display-touch-fl>

== Subsystem Architecture & Complete P13–P14 Silicon Audit Matrix

Sheets `P13` (`display_epd.kicad_sch`) and `P14` (`display_touch_frontlight.kicad_sch`) implement a zero-external-TCON, direct-drive electrophoretic display architecture coupled with factory-laminated capacitive touch and dual-color-temperature (Cool/Warm) frontlight illumination. Rather than interposing a costly, power-hungry external timing controller (such as the legacy `IT8951`, explicitly prohibited by automated schematic rules), the `RA8P1` host MCU (`U1`, P02–P05) drives all `17` parallel source, gate, clock, and border lines directly into the `1072 × 1448` (`300 PPI`, 16-level grayscale) E Ink Carta 1300 glass (`ED060KHE` / `X-N365-NTX-EPD-0`) across dedicated `I_off` partial-power-down isolators.

Three architectural invariants govern every circuit in this chapter:
1. *Zero Back-Powering During Display Idle (`I_off` Barrier & Direct-Control FW Invariant):* Because electrophoretic glass holds static pages at `0 mW`, both `+5V0_PERIPH` and `+3V3_EPD_LOGIC` shut down between page turns (`PERIPH_5V_EN = 0`), and the touch rails (`+3V3_TP`, `VDD_TOUCH_1V8`) gate independently via `TP_PWR_EN`. All `17` EPD parallel bus lines, both touch control GPIOs, both I2C buses, and `EPD_INT_N` cross via `I_off`-rated transceivers (`U325–U327`, `U305–U306`), zero-offset pass-FET I2C switches (`U301`, `U304`), or discrete open-drain isolation FET `Q306`. The remaining four low-speed `U300` control/status lines—`EPD_WAKEUP` (`U1.A14 → U300.5`), `EPD_PWRUP` (`U1.A13 → U300.21`), `EPD_VCOM_CTRL` (`U1.A15 → U300.12`), and open-drain `EPD_PWRGOOD` (`U300.23 → U1.U7`, pulled up to `+3V3_EPD_LOGIC`)—connect directly, relying on `R311–R313` (`100 kΩ` pull-downs) and the mandatory firmware invariant: *drive `EPD_WAKEUP = EPD_PWRUP = EPD_VCOM_CTRL = 0` strictly before de-asserting `PERIPH_5V_EN = 0`*.
2. *Strict High-Voltage Containment & Derating:* The `TPS651851` generates up to `+22 V` (`VGH`) and `-20 V` (`VEE`) (`42.0 V` nominal / `<= 43.67 V` worst-case differential gate span), while the dual `TPS61165` frontlight boosts clamp at `38 V` OVP. All HV traces—including `EPD_VGH/VGL/VSH/VSL`, `±16 V` (`VB_16V/VB_SW`, `VN_N16V/VN_SW`), `VDDH_*/VEE_*`, and `FL_COOL_P/FL_WARM_P`—are governed by the expanded `EPD_HV` netclass (`>= 0.40 mm` PCB creepage in `ereader_rev1.kicad_pro`/`.kicad_dru`), and every HV diode and ceramic capacitor carries `1.58×` to `4.5×` voltage margin.
3. *Direct-Tail Zero-Extender Mechanical Integration:* All three integral panel FPCs (`34-pin` EPD, `8/10-pin` touch, `6-pin` frontlight) wrap `180°` around the PCB `+Y` edge at `R = 1.90 mm` (`28.18–29.18 mm` total path) directly into dual-contact Hirose `FH34SRJ` back-flip ZIF receptacles (`J300–J302`) with zero intermediate extender cables.

@tab-ch5-inventory summarizes all `24` active ICs, power rectifiers, sensing elements, and board-edge FPC connectors verified in Chapter 5 against the live `ereader_rev1` netlist (`134` total placed components on P13–P14: `117` BOM components + `17` `in_bom=no` `PCB Copper Pad` test points).

#eng_table(
  columns: (0.62fr, 1.38fr, 0.34fr, 1.05fr, 1.05fr, 0.66fr),
  align: (left, left, center, left, left, center),
  text-size: 7.4pt,
  inset: (x: 4.0pt, y: 3.1pt),
  caption: [Master verification audit matrix for all active ICs, key HV rectifiers, sensing/isolation discretes, and ZIF FPC connectors across Sheets P13 and P14.],
  [*RefDes*], [*Manufacturer Part Number*], [*Pg*], [*Function / Role*], [*Package / Pitch*], [*Verdict*],
  [`U300`], [`TPS651851RSLR` (TI)], [`P13`], [EPD HV PMIC (`±15/+22/-20 V`, `VCOM`, `0x68`)], [`VQFN-48-1EP` (`0.40 mm`)], verdict_badge("PASS"),
  [`D300`], [`MBR130T1G` (onsemi)], [`P13`], [`DCDC1` `+16 V` boost Schottky (`30 V/1 A`)], [`SOD-123`], verdict_badge("PASS"),
  [`D301`], [`MBR140SFT1G` (onsemi)], [`P13`], [`DCDC2` `-16 V` inv. Schottky (`40 V/1 A`)], [`D_SOD-123F` (`SOD-123FL`)], verdict_badge("PASS"),
  [`D302–303`], [`BAV99,215` (Nexperia)], [`P13`], [`CP1` `+22 V` & `CP2` `-20 V` dual diodes (`100 V`)], [`SOT-23`], verdict_badge("PASS"),
  [`TH300`], [`NCP18XH103F03RB` (Murata)], [`P13`], [`10 kΩ` NTC EPD glass thermistor (`TS` pin)], [`0603` SMD], verdict_badge("PASS"),
  [`Q306`], [`2N7002LT1G` (onsemi)], [`P13`], [`EPD_INT_N` `I_off` open-drain isolator (`60 V`)], [`SOT-23`], verdict_badge("PASS"),
  [`U301`], [`PCA9306DCUR` (TI)], [`P13`], [`I2C_PWR ↔ EPD_I2C` `0 V`-offset switch], [`VSSOP-8` (`0.50 mm`)], verdict_badge("PASS"),
  [`U323`], [`TPS22950CDDCR` (TI)], [`P13`], [`+3V3_EPD_LOGIC` `0.50 A` load switch (RCB/QOD)], [`TSOT-23-6` (`0.95 mm`)], verdict_badge("PASS"),
  [`U325–326`], [`SN74AXC8T245PWR` (TI)], [`P13`], [`2× 8-bit` `I_off` EPD bus (`DIR1=H, DIR2=L`)], [`TSSOP-24` (`0.65 mm`)], verdict_badge("PASS"),
  [`U327`], [`SN74AXC1T45DBVR` (TI)], [`P13`], [`1-bit` `I_off` shifter (`EPD_BORDER`)], [`SOT-23-6` (`0.95 mm`)], verdict_badge("PASS"),
  [`J300`], [`FH34SRJ-34S-0.5SH(50)` (HRS)], [`P13`], [`34-pin` dual-contact EPD FPC (`50 V/0.5 A`)], [`0.50 mm` ZIF (custom)], verdict_badge("PASS"),
  [`U302–303`], [`TPS22950CDDCR` (TI)], [`P14`], [`+3V3_TP` & `VDD_TOUCH_1V8` `0.50 A` load sw.], [`TSOT-23-6` (`0.95 mm`)], verdict_badge("PASS"),
  [`U304`], [`PCA9306DCUR` (TI)], [`P14`], [`I2C_SENS ↔ TP_1V8` translator (`C328=100 pF`)], [`VSSOP-8` (`0.50 mm`)], verdict_badge("PASS"),
  [`U305–306`], [`SN74AXC1T45DBVR` (TI)], [`P14`], [`3.3 V ↔ 1.8 V` `I_off` (`TP_XRES_N`, `TP_INT_N`)], [`SOT-23-6` (`0.95 mm`)], verdict_badge("PASS"),
  [`U307–308`], [`TPS61165DBVR` (TI)], [`P14`], [Cool (`7-LED`) & Warm (`6-LED`) `38 V` WLED boosts], [`SOT-23-6` (`0.95 mm`)], verdict_badge("COND PASS"),
  [`D304–305`], [`STPS0560Z` (ST)], [`P14`], [`60 V / 0.5 A` frontlight boost catch diodes], [`SOD-123`], verdict_badge("PASS"),
  [`J301`], [`FH34SRJ-10S-0.5SH(50)` (HRS)], [`P14`], [`10-pin` Touch FPC (`8-vs-10-pin` sample gate!)], [`0.50 mm` ZIF (custom)], verdict_badge("WARN / GATE"),
  [`J302`], [`FH34SRJ-6S-0.5SH(50)` (HRS)], [`P14`], [`6-pin` dual-contact Frontlight FPC (`50 V`)], [`0.50 mm` ZIF (custom)], verdict_badge("PASS"),
) <tab-ch5-inventory>

#design_rationale(title: "Transparent Sample-Receipt & NDA Boundary (ED060KHE / X-N365-NTX-EPD-0)")[
  The full E Ink `ED060KHE` electrical datasheet and batch-matched Carta 1300 `.wbf` waveform LUT are vendor NDA-restricted and therefore omitted from public PDF cropping; no synthetic panel drawings are fabricated in this manual. All pinouts (`34-pin` EPD, `8/10-pin` touch, `6-pin` frontlight) are locked against the verified `ED060KHE` Simplified Specification (`specs/specialty_modules.json`, Issue `RA8HW-76`) with four explicit `open_for_sample_receipt` hardware bring-up gates retained on `U307/U308` (`R326/R327 = 10 Ω` provisional frontlight current sense) and `J301` (`8-pin` vs. `10-pin` touch FPC width).
]

== High-Voltage EPD PMIC, Power Rectifiers, NTC & IRQ Isolation (`U300`, `D300–D303`, `TH300`, `Q306` · P13)

#chip_header(
  "U300",
  "TPS651851RSLR",
  "Single-Chip E Ink Vizplex/Carta High-Voltage EPD PMIC (±15 V, +22 V, -20 V, 9-bit VCOM, V3P3 Switch, 0x68)",
  "display_epd.kicad_sch",
  13,
  "+5V0_PERIPH (Power) · +3V3_EPD_LOGIC (Digital) · EPD_HV (+22 V / -20 V)",
  "Peripherals:TI_VQFN-48-1EP_6x6mm_P0.4mm_EP4.2x4.2mm",
  "PASS",
)

=== Purpose, Substrate Isolation Contract & System Role

`U300` (`TPS651851RSLR`, Texas Instruments `SLVSAQ8G`) synthesizes all six precision bias rails required to drive the `ED060KHE` electrophoretic backplane from a single `+5V0_PERIPH` input (`3.0–6.0 V` operating; `>= 3.6 V` required for full `200 mA` `VPOS`/`VNEG` capability—met cleanly by `+5.0 V` from `U223` on P11):
- *`DCDC1` (`+16.0 V` `VB_16V`) & `LDO1` (`+15.0 V` `EPD_VSH_VPOS`, `200 mA` max):* Positive source-driver rail using `L300` (`SRN4018-2R2M`, `2.2 µH`) and `D300` (`MBR130T1G`, `30 V / 1 A`).
- *`DCDC2` (`-16.0 V` `VN_N16V`) & `LDO2` (`-15.0 V` `EPD_VSL_VNEG`, `200 mA` max):* Inverting buck-boost negative source-driver rail using `L301` (`SRN4018-4R7M`, `4.7 µH`) and `D301` (`MBR140SFT1G`, `40 V / 1 A`), hardware-tracked within `±50 mV` of `VPOS` to prevent net DC charge accumulation on the microcapsules.
- *`CP1` (`+22.0 V` `EPD_VGH_VDDH`, `15 mA` max) & `CP2` (`-20.0 V` `EPD_VGL_VEE`, `15 mA` max):* `560 kHz` regulated gate-driver charge pumps built around dual-series `BAV99,215` diodes (`D302`, `D303`) and `1%` feedback networks (`R301/R302`, `R303/R304`).
- *9-Bit `VCOM` Amplifier (`-0.3 V` to `-5.11 V`, `10 mV/LSB`, `15 mA`):* Software-calibrated backplane common electrode stored in internal EEPROM (`<= 100` write cycles) to match each panel's factory barcode label.
- *Integrated `V3P3` Load Switch (`+3V3_EPD`, `120 mA`) & Temperature ADC (`TH300`):* Sequences panel digital `VDD` (`J300.6`) and digitizes the `10 kΩ` NTC glass thermistor (`TH300` `NCP18XH103F03RB` + `R300 = 43 kΩ`) over I2C (`0x68`) for temperature-indexed waveform lookup tables.

#design_rationale(title: "CRITICAL Silicon Contract: Pin 49 (PPAD) & Pin 22 (PBKG) Tie to VN_N16V (-16 V), NEVER GND")[
  Per TI `SLVSAQ8G` Pin Functions (pp. 5–7), the `TPS651851` silicon die substrate (`PBKG`, Pin 22) is internally bonded to the `4.10 × 4.10 mm` exposed thermal pad (`PPAD`, Pin 49) and *must* connect directly to the negative buck-boost output `VN_N16V` (`-16 V`)—never to `GND`. Connecting `PPAD` to `GND` forward-biases the internal P-substrate diode whenever `DCDC2` pulls `VN` below `-0.6 V`, causing immediate latch-up and silicon destruction. Both `ereader_rev1_netlist.xml` (`U300.22 = U300.49 = VN_N16V`) and `scripts/check_peripherals.py` enforce this connection, and the PCB layout pours an isolated `VN_N16V` thermal island around `U300` Pad 49 with `>= 0.40 mm` clearance from surrounding `GND` copper.
]

=== Inter-Chip Signal & Power Provenance (`U300`, `D300–D303`, `TH300`, `Q306`)

#chip_signal_flow(
  caption: [Complete pin-level signal and power provenance for `U300` (`TPS651851RSLR`) and its associated power rectifiers (`D300–D303`), NTC thermistor (`TH300`), and IRQ isolator (`Q306`) on Sheet P13.],
  (
    ([`10, 24` / `+5V0_PERIPH`], [IN], [`U223.VOUT` (`TPS629210`, P11) via `R286` (`0 Ω`) & `L300.1`], [`5.0 V` power; `C300/C301` `2× 10 µF/16 V` 0805]),
    ([`45` / `+3V3_EPD_LOGIC`], [IN], [`U323.5` (`TPS22950CDDCR`, P13) gated by `PERIPH_5V_EN`], [`3.3 V` logic & `V3P3` feed; `C302 = 1 µF`]),
    ([`46` / `+3V3_EPD`], [OUT], [`J300.6` (`VDD_6`, P13) + `TP305`], [Switched panel logic; `C303 = 1 µF`, `C304 = 100 nF`]),
    ([`1, 7` / `VREF`, `INT_LDO`], [PWR], [Internal `2.25 V` ref & `~3.0 V` LDO decoupling], [`C305`, `C306`: `4.7 µF/16 V` `GRM188R61C475KAAJD`]),
    ([`40, 42, 43, 37` / `VB_SW`, `VB_16V`], [PWR], [`L300` (`2.2 µH`) → `D300` (`MBR130T1G`) → `VB/VPOS_IN/VDDH_IN`], [`+16 V` boost bus; `C307/C308` `2× 4.7 µF/50 V` 1210]),
    ([`25, 26, 27, 4, 16` / `VN_SW`, `VN_N16V`], [PWR], [`L301` (`4.7 µH`) → `D301` (`MBR140SFT1G`) → `VN/VEE_IN/VNEG_IN/VCOM_PWR`], [`-16 V` inv. bus; `C309/C310/C313` `3× 4.7 µF/50 V` 1210]),
    ([`22, 49` / `PBKG`, `PPAD`], [PWR], [Tied directly to `VN_N16V` (`-16 V`) island (NOT `GND`!)], [Substrate/thermal pad per TI `SLVSAQ8G` pp. 5–7]),
    ([`44, 19` / `EPD_VSH_VPOS`], [OUT], [`J300.33` (`VSH_33`, P13) + `TP300`; `VPOS_DIS` via `R305 = 1 kΩ`], [`+15.0 V` (`EPD_HV`); `C311 = 4.7 µF/50 V` 1210]),
    ([`3, 9` / `EPD_VSL_VNEG`], [OUT], [`J300.1` (`VSL_1`, P13) + `TP301`; direct `VNEG_DIS`], [`-15.0 V` (`EPD_HV`); `C312 = 4.7 µF/50 V` 1210]),
    ([`33–36` / `EPD_VGH_VDDH`], [OUT], [`D302` (`BAV99`), `C315–C317`, `R301/R302` (`1 MΩ/47.5 kΩ`) → `J300.34`, `TP302`], [`+22.0 V` `CP1` (`EPD_HV`); `C317 = 2.2 µF/50 V` 1206]),
    ([`28–31` / `EPD_VGL_VEE`], [OUT], [`D303` (`BAV99`), `C318–C320`, `R303/R304` (`1 MΩ/52.3 kΩ`) → `J300.2`, `TP303`], [`-20.0 V` `CP2` (`EPD_HV`); `R306 = 1 kΩ` on `VEE_DIS`]),
    ([`15, 14` / `EPD_VCOM`], [OUT], [`J300.21` (`VCOM_21`, P13) + `TP304`; `VCOM_DIS` → `GND`], [`-0.3..-5.11 V`; `C314 = 4.7 µF/16 V` `GRM188R61C475KAAJD`]),
    ([`17, 18` / `EPD_I2C_SCL/SDA`], [BI], [`U301.6/5` (`PCA9306DCUR`, P13) + `TP324/TP325`], [`0x68` `400 kHz`; `R307/R308 = 4.7 kΩ` to `+3V3_EPD_LOGIC`]),
    ([`5, 21, 12` / `WAKEUP`, `PWRUP`, `VCOM_CTRL`], [IN], [`U1.A14` (`P905`), `U1.A13` (`P906`), `U1.A15` (`P907`, P02/P05)], [`3.3 V` CMOS; `R311/R312/R313 = 100 kΩ` pull-downs]),
    ([`23` / `EPD_PWRGOOD`], [OUT], [`U1.U7` (`P500`, P02/P05) + `TP326`], [Open-drain; `R310 = 10 kΩ` PU to `+3V3_EPD_LOGIC`]),
    ([`2` / `EPD_INT_N_PMIC`], [OUT], [`Q306.2` (`2N7002LT1G`, `G=+3V3_EPD_LOGIC`) → `Q306.3` `EPD_INT_N` → `U1.T13` (`P001`), `TP327`], [`R309 = 10 kΩ` (`+3V3_EPD_LOGIC`), `R389 = 100 kΩ` (`+3V3_MCU`) `I_off`]),
    ([`47` / `TS_NTC`], [IN], [`TH300.1` (`NCP18XH103F03RB` `10 kΩ` NTC to `GND`) + `R300 = 43 kΩ` to `GND`], [Panel temperature sensor for Carta 1300 LUT selection]),
    ([`6, 8, 32, 41, 48` / `GND`], [PWR], [`DGND`, `AGND1/2`, `PGND1/2` → solid PCB `GND` planes (`In1/In3`)], [Star-coupled under `U300`, kept clear of `VN_N16V` EP]),
  ),
) <tab-ch5-u300-flow>

=== Schematic vs. Official Datasheet Verification (`U300`, `D300–D303`, `Q306`)

#chip_figure_pair(
  "assets/sch_crops/sch_U300.png",
  "Live P13 schematic crop of U300 (TPS651851RSLR) showing +5V0_PERIPH/VIN3P3 inputs, VN_N16V substrate/PPAD tie, TS NTC, and HV regulator loops.",
  "assets/ds_periph/ds_tps651851_app.png",
  "Official TI SLVSAQ8G Figure 46 Typical Application Schematic confirming L300=2.2 µH, L301=4.7 µH, R301/R302=1 MΩ/47.5 kΩ, R303/R304=1 MΩ/52.3 kΩ, and PBKG/PPAD → VN.",
  caption: [Side-by-side verification of `U300` (`TPS651851RSLR`) live schematic wiring against TI `SLVSAQ8G` Figure 46.],
) <fig-ch5-u300-pair>

#chip_figure_pair(
  "assets/sch_crops/sch_D301.png",
  "Live P13 crop of DCDC2 inverting Schottky D301 (MBR140SFT1G, 40 V/1 A) and L301 (4.7 µH) generating VN_N16V (-16 V) with 3× 4.7 µF/50 V bulk caps.",
  "assets/ds_periph/ds_tps651851_land.png",
  "Official TI RSL0048G VQFN-48 land pattern (6.0×6.0 mm, 0.40 mm pitch, 4.1×4.1 mm EP) matching our custom footprint with 3×3 0.95 mm paste windowing.",
  caption: [Inverting `-16 V` rectifier stage (`D301` `MBR140SFT1G`) and TI `RSL0048G` VQFN-48 land pattern compliance.],
) <fig-ch5-d301-land-pair>

#chip_figure_pair(
  "assets/sch_crops/sch_D302.png",
  "Live P13 crop of CP1 (+22 V VDDH) charge-pump rectifier D302 (BAV99,215), flying cap C316 (10 nF/50 V), reservoir C317 (2.2 µF/50 V), and R301/R302 divider.",
  "assets/ds_periph/ds_bav99_pinout.png",
  "Official onsemi/Nexperia BAV99 SOT-23 dual-series switching diode pinout (100 V reverse rating, 200 mA continuous, 6 ns trr) verifying Pin 1–3 series orientation.",
  caption: [Charge-pump diode verification for `D302`/`D303` (`BAV99,215` SOT-23) in the `+22 V` (`CP1`) and `-20 V` (`CP2`) stages.],
) <fig-ch5-d302-pair>

=== Analytical Proofs, Component Derating & Closed-Loop Ngspice Verification

#math_proof_box("U300 Charge-Pump Setpoints, Rectifier Stress & Capacitor Derating Proofs")[
  1. *Gate-Driver Charge-Pump Feedback Equations (`TI SLVSAQ8G` p. 10: $V_"FB,CP1" = +0.998" V"$, $V_"FB,CP2" = -0.994" V"$ typ):*
     $ V_"DDH" = V_"FB,CP1" dot (1 + R_(301) / R_(302)) = +0.998" V" dot (1 + (1000" k"Omega) / (47.5" k"Omega)) = +22.009" V" $
     $ V_"EE" = V_"FB,CP2" dot (1 + R_(303) / R_(304)) = -0.994" V" dot (1 + (1000" k"Omega) / (52.3" k"Omega)) = -20.000" V" $
     Stacking full two-resistor `±1%` divider tolerance (`±2%` worst-case ratio) together with `±2%` `V_FB` tolerance yields $V_"DDH" in [21.16, 22.88]" V"$ and $V_"EE" in [-20.79, -19.23]" V"$, giving a worst-case total gate span $V_"GH" - V_"GL" <= 43.67" V" < 45.0" V"$ glass absolute maximum (`+1.33 V` worst-case margin; `42.01 V` analytical nom / `42.23 V` in Ngspice).
  2. *Rectifier Reverse-Voltage & Inductor Saturation Margins (Bourns `SRN4018` p. 1):*
     - `D300` (`MBR130T1G`, `V_RRM = 30 V`): Sees $V_"rev,pk" = V_"B" = 16.0" V" arrow.r 1.88 times$ margin. `L300` (`SRN4018-2R2M`, `I_sat = 3.0 A`, `DCR max = 44 mΩ`) handles peak boost current `< 0.95 A` at `200 mA` `VPOS` load (`3.16×` saturation margin).
     - `D301` (`MBR140SFT1G`, `V_RRM = 40 V`): In the inverting buck-boost, cathode swings to `+5.0 V` (`VIN_P`) while anode sits at `-16.0 V` (`VN_N16V`), imposing $V_"rev,pk" = 5.0 - (-16.0) = 21.0" V" arrow.r 1.90 times$ margin (explicitly upgraded from `30 V` to `40 V` for switching-ringing headroom!). `L301` (`SRN4018-4R7M`, `I_sat = 2.00 A`, `DCR max = 84 mΩ`) operates with `>= 2.0×` saturation margin.
     - `D302`/`D303` (`BAV99,215`, `V_R = 100 V`, `I_F = 200 mA`, `t_rr <= 6 ns`): Sees `<= 22 V` peak reverse stress (`4.55×` margin) at `<= 15 mA` average current (`13.3×` current margin).
  3. *`C305`/`C306`/`C314` & HV MLCC Voltage Derating Proof:*
     - `C305` (`VREF`, `2.25 V`), `C306` (`INT_LDO`, `~3.0 V`), `C314` (`EPD_VCOM`, `-0.3` to `-5.11 V`): All three use `4.7 µF / 16 V` `X5R` 0603 *`GRM188R61C475KAAJD`*, satisfying TI `SLVSAQ8G` pp. 8 & 10 `4.7 µF` nominal capacitance with `7.1×`, `5.3×`, and `>= 3.13×` DC voltage derating (at `-5.11 V` worst-case `VCOM`).
     - `C307–C313` (`VB_16V`, `VN_N16V`, `VPOS`, `VNEG`): `7×` `4.7 µF / 50 V` `X7R` 1210 *`GRM32ER71H475KA88L`* (`3.13×` derating at `±16 V`, `3.33×` at `±15 V`; large 1210 case preserves `> 75%` effective capacitance under `16 V` DC bias).
     - `C317`/`C320` (`VDDH` `+22 V`, `VEE` `-20 V`): `2×` `2.2 µF / 50 V` `X7R` 1206 *`GRM31CR71H225KA88L`* (`2.27×` and `2.50×` voltage derating); `C315/C318` (`100 nF/50 V` 0603 X7R) and `C316/C319` (`10 nF/50 V` 0603 X7R) carry `>= 2.27×` derating.
  4. *`Q306` (`2N7002LT1G`) `EPD_INT_N` Isolation Gate Margin:*
     With `G = +3V3_EPD_LOGIC = 3.30 V`, `S = EPD_INT_N_PMIC`, `D = EPD_INT_N`: when `U300` is unpowered (`+3V3_EPD_LOGIC = 0 V`), `V_GS = 0 V` holds `Q306` strictly OFF while `R389 = 100 kΩ` keeps `U1.T13` cleanly HIGH at `+3.3 V` with zero leakage into `U300.2`. When `U300` is active and asserts `nINT = 0 V`, $V_"GS" = 3.30" V" > V_"GS(th),max" = 2.50" V"$ (`+0.80 V` overdrive), pulling `EPD_INT_N` below `0.05 V` against `R389 = 100 kΩ` (`33 µA` sink).
  5. *Active Rail Discharge (`R305 = R306 = 1 kΩ`):*
     Upon `PWRUP = 0`, `U300` enables internal `1 kΩ` discharge switches on `VNEG`/`VDDH`/`VCOM` and external `R305`/`R306 = 1 kΩ` current-limiting bleed resistors on `VPOS_DIS`/`VEE_DIS`, yielding $tau_"VPOS" = 1" k"Omega times 4.7" "mu"F" = 4.7" ms"$ and $tau_"VEE" = 1" k"Omega times 2.2" "mu"F" = 2.2" ms"$ (`< 0.19 V` residual within `20 ms`, preventing ghosting and panel polarization!).
]

#chip_figure_single(
  "assets/sim_plots/sim_epd_hv_sequencing.png",
  [Live Ngspice-47 transient verification (`sim/bench_peripherals.py`) of `U300` (`TPS651851RSLR`) strict HV turn-on sequencing (`VNEG → VEE → VPOS → VDDH`), `BAV99` closed-loop charge-pump regulation (`+22.07 V / -20.16 V`), active discharge (`< 0.19 V`), and dual `TPS61165` frontlight current regulation (`2.2 µF` output caps).],
  tag: "NGSPICE-47 CLOSED-LOOP VERIFICATION · EPD HV PMIC & FRONTLIGHT",
  max_height: 3.15in,
) <fig-ch5-sim-epd>

#eng_table(
  columns: (1.0fr, 0.85fr, 0.85fr, 0.90fr, 0.85fr, 0.65fr),
  align: (left, right, right, right, right, center),
  text-size: 7.7pt,
  caption: [Verbatim Ngspice-47 transient metrics (`sim/out/epd_tps651851_seq.log`) confirming strict strobe order, `±50 mV` tracking, and complete active discharge.],
  [*HV Rail*], [*90% Ramp Time*], [*Steady-State*], [*Spec Target*], [*Discharged (`37.5 ms`)*], [*Result*],
  [`EPD_VSL_VNEG` (`LDO2`)], [`1.151 ms`], [`-14.995 V`], [`-15.0 V ± 0.2 V`], [`-0.0015 mV`], verdict_badge("PASS"),
  [`EPD_VGL_VEE` (`CP2`)], [`3.600 ms`], [`-20.156 V`], [`-20.0 V ± 0.5 V`], [`-6.09 mV`], verdict_badge("PASS"),
  [`EPD_VSH_VPOS` (`LDO1`)], [`5.151 ms`], [`+14.995 V`], [`+15.0 V ± 0.2 V`], [`+189.4 mV`], verdict_badge("PASS"),
  [`EPD_VGH_VDDH` (`CP1`)], [`7.860 ms`], [`+22.068 V`], [`+22.0 V ± 0.5 V`], [`+0.0039 mV`], verdict_badge("PASS"),
  [`|VPOS + VNEG|` Track], [—], [`0.000 mV`], [`<= 50 mV`], [—], verdict_badge("PASS"),
  [`VGH - VGL` Span], [—], [`42.225 V`], [`<= 45.0 V` abs], [—], verdict_badge("PASS"),
) <tab-ch5-epd-sim-metrics>

#testability_footprint_box(
  [
    *12 Dedicated `PCB Copper Pad` Test Points on P13 (`in_bom=no`, `TP_D1.0MM`, `Ø1.0 mm` ENIG):* `TP300` (`EPD_VSH_VPOS`, `+15.0 V`), `TP301` (`EPD_VSL_VNEG`, `-15.0 V`), `TP302` (`EPD_VGH_VDDH`, `+22.0 V`), `TP303` (`EPD_VGL_VEE`, `-20.0 V`), `TP304` (`EPD_VCOM`, `-1.5 V` typ), `TP305` (`+3V3_EPD`, `+3.30 V`), `TP316` (`+3V3_EPD_LOGIC`, `+3.30 V`), `TP317` (`GND` local spring-clip return), `TP324/TP325` (`EPD_I2C_SCL/SDA`, `3.3 V` `400 kHz`), `TP326` (`EPD_PWRGOOD`, `3.3 V` active-HIGH), `TP327` (`EPD_INT_N`, `3.3 V` open-drain). *Safety:* Probe `TP302`/`TP303` with `10×` scope probes only; never short adjacent HV pads during active refresh.
  ],
  [
    *`U300`:* Custom `Peripherals:TI_VQFN-48-1EP_6x6mm_P0.4mm_EP4.2x4.2mm` (`6.0 × 6.0 mm` body, `7.10 × 7.10 mm` courtyard, `48` perimeter roundrect pads `0.80 × 0.22 mm` at `0.40 mm` pitch, central `4.10 × 4.10 mm` Pad 49 with `3 × 3` `0.95 × 0.95 mm` windowed paste apertures = `48.3%` area coverage to eliminate solder float). Placed at PCB `(42.5, 16.5 mm)` directly behind `J300` (`38.5, 4.8 mm`). *`D300/D301`:* `Diode_SMD:D_SOD-123` / `Diode_SMD:D_SOD-123F` (`SOD-123FL`); *`D302/D303/Q306`:* `SOT-23`; *`L300/L301`:* `Bourns SRN4018` (`4.0 × 4.0 × 1.8 mm`).
  ],
  [
    *`EPD_HV` Creepage (`Safety #8`, `ereader_rev1.kicad_pro` / `.kicad_dru`):* Expanded `EPD_HV` netclass (`*EPD_VGH*`, `*EPD_VGL*`, `*EPD_VSH*`, `*EPD_VSL*`, `*VB_16V*`, `*VB_SW*`, `*VN_N16V*`, `*VN_SW*`, `*VDDH_*`, `*VEE_*`, `*FL_COOL_P*`, `*FL_WARM_P*`) enforces *`>= 0.40 mm` copper-to-copper clearance* across all layers for every `±16 V`, `+22/-20 V`, and `38 V`-OVP frontlight HV net (surpassing both IPC-2221B coated external `0.13 mm` and our schematic contract `>= 0.25 mm` internal / `>= 0.30 mm` coated external). A priority-10 package-exit exemption (`>= 0.15 mm`) applies strictly to same-component pins on `U300` (`0.40 mm` pitch) and `J300` (`0.50 mm` pitch). Pad 49 (`VN_N16V` `-16 V`) is stitched exclusively to an isolated `VN_N16V` thermal copper pour—zero `GND` vias inside the `U300` EP footprint.
  ],
)

== Zero-Offset & Mixed-Voltage I2C Bus Isolators (`U301` & `U304` `PCA9306DCUR` · P13 & P14)

#chip_header(
  "U301 / U304",
  "PCA9306DCUR",
  "Dual Bidirectional Passive Pass-FET I2C Isolator (U301: 3.3 V ↔ 3.3 V EPD_I2C) & Level Translator (U304: 1.8 V ↔ 3.3 V Touch I2C)",
  "display_epd / display_touch_frontlight",
  "P13 & P14",
  "U301: +3V3_MCU ↔ +3V3_EPD_LOGIC · U304: VDD_TOUCH_1V8 ↔ +3V3_MCU",
  "Package_SO:VSSOP-8_2.3x2mm_P0.5mm (TI DCU0008A)",
  "PASS",
)

=== Purpose & Why `PCA9306` Solved Both the `TCA9517A` `V_IL` Violation and `1.8 V` Touch Clamping

Two `PCA9306DCUR` (`TI SCPS113O`) bidirectional pass-FET I2C switches protect the host MCU I2C buses from unpowered peripheral clamping while meeting strict voltage-threshold requirements:
- *`U301` (P13 — Equal-Voltage `3.3 V ↔ 3.3 V` Switch Configuration, `SCPS113O` Fig. 8-5):* Isolates `I2C_PWR` (`+3V3_MCU`, shared with `TPS25751S` `0x20/0x21`, `MAX17261`, `TPS61052`, `TMP1075`) from `EPD_I2C` (`+3V3_EPD_LOGIC` → `U300` `TPS651851` `0x68`). Early Rev 0 designs considered an active `TCA9517A` buffer, but `TCA9517A`'s static B-side `V_OLB = 0.52–0.60 V` offset *violates* `TPS651851`'s tight `V_IL(max) = 0.40 V` specification (`SLVSAQ8G` p. 11), causing guaranteed I2C NACKs! By switching to passive pass-FET `PCA9306` (`R_on ≈ 3.5–11 Ω`, `0 V` static offset), LOWs propagate directly through the NMOS channel at `< 50 mV`, while pulling `+3V3_EPD_LOGIC` to `0 V` turns `EN` OFF and guarantees `0.00 µA` back-powering.
- *`U304` (P14 — Mixed-Voltage `1.8 V ↔ 3.3 V` Translator Configuration, `SCPS113O` Fig. 8-6):* Connects `I2C_SENS` (`+3V3_MCU`, shared with `LIS2DTW12` `0x18`, `OPT4001` `0x44`, and `TLV320ADC5120` `0x4E`) to the `1.8 V` Parade `TT21100` touch controller (`0x24`) on `J301`. `VREF1` ties to `VDD_TOUCH_1V8` (`1.8 V`), while `VREF2` (Pin 7) and `EN` (Pin 8) short together and connect to `TP_PWR_EN` through `R317 = 200 kΩ` bypassed by *`C328 = 100 pF` C0G/NP0* (`GRM1555C1H101JA01D`, `DK 490-5922-1-ND`). An identical `R378 = 200 kΩ` + *`C375 = 100 pF` C0G/NP0* bias leg governs `U301`.

=== Inter-Chip Signal Provenance (`U301` & `U304`)

#chip_signal_flow(
  caption: [Pin-level signal provenance for `U301` (P13 `I2C_PWR ↔ EPD_I2C`) and `U304` (P14 `I2C_SENS ↔ TP_1V8`).],
  (
    ([`U301.1` / `GND`], [PWR], [Solid `GND` plane], [Reference ground for pass-FET substrate]),
    ([`U301.2` / `VREF1`], [PWR], [`+3V3_MCU` (`FB200.2`, P11)], [Side-1 voltage reference (`3.3 V`)]),
    ([`U301.3, 4` / `SCL1, SDA1`], [BI], [`I2C_PWR_SCL/SDA` → `U1.P16/N12`, `U201/B`, `U212`, `U319`, `U452`], [`R214/R213 = 2.2 kΩ` PU to `+3V3_MCU` (P09)]),
    ([`U301.6, 5` / `SCL2, SDA2`], [BI], [`EPD_I2C_SCL/SDA` → `U300.17/18` (`0x68`, P13) + `TP324/TP325`], [`R307/R308 = 4.7 kΩ` PU to `+3V3_EPD_LOGIC`]),
    ([`U301.7, 8` / `VREF2==EN`], [IN], [`+3V3_EPD_LOGIC` via `R378 = 200 kΩ`; `C375 = 100 pF` C0G to `GND`], [Switch mode (`SCPS113O` Fig. 8-5); `tau = 20 µs`]),
    ([`U304.1` / `GND`], [PWR], [Solid `GND` plane], [Reference ground]),
    ([`U304.2` / `VREF1`], [PWR], [`VDD_TOUCH_1V8` (`U303.5`, P14) + `TP307` + `R318 = 10 kΩ` bleed], [`1.8 V` low-side ref; `C327 = 100 nF`]),
    ([`U304.3, 4` / `SCL1, SDA1`], [BI], [`TP_SCL_1V8` / `TP_SDA_1V8` → `J301.6/5` (`TT21100` `0x24`, P14)], [`R319/R320 = 4.7 kΩ` PU to `VDD_TOUCH_1V8`]),
    ([`U304.6, 5` / `SCL2, SDA2`], [BI], [`I2C_SENS_SCL/SDA` → `U1.K13/R16`, `U320`, `U321`, `U404` + `TP330/331`], [`R360/R361 = 4.7 kΩ` PU to `+3V3_MCU` (P18)]),
    ([`U304.7, 8` / `VREF2==EN`], [IN], [`TP_PWR_EN` (`U1.T7/P502`) via `R317 = 200 kΩ`; `C328 = 100 pF` C0G to `GND`], [Translator mode (`SCPS113O` Fig. 8-6); `τ = 20 µs`]),
  ),
) <tab-ch5-pca9306-flow>

=== Schematic vs. Official Datasheet Verification (`U301` & `U304`)

#chip_figure_pair(
  "assets/sch_crops/sch_U301.png",
  "Live P13 crop of U301 (PCA9306DCUR) configured as an equal-voltage 3.3 V ↔ 3.3 V zero-offset isolator with R378=200 kΩ and C375=100 pF C0G.",
  "assets/ds_periph/ds_pca9306_app.png",
  "Official TI SCPS113O Figure 9-1 Typical Application showing the mandatory VREF2==EN tie through a 200 kΩ bias resistor and dual-side I2C pull-ups.",
  caption: [Verification of `U301` (`PCA9306DCUR` P13) zero-offset isolation wiring against TI `SCPS113O` Figure 9-1.],
) <fig-ch5-u301-pair>

#chip_figure_pair(
  "assets/sch_crops/sch_U304.png",
  "Live P14 crop of U304 (PCA9306DCUR) translating 1.8 V touch I2C to 3.3 V I2C_SENS with R317=200 kΩ, C328=100 pF C0G/NP0, and R318=10 kΩ bleed.",
  "assets/ds_periph/ds_pca9306_pinout.png",
  "Official TI SCPS113O Figure 5-2 DCU 8-Pin VSSOP pinout verifying flow-through pin order (1=GND, 2=VREF1, 3=SCL1, 4=SDA1, 5=SDA2, 6=SCL2, 7=VREF2, 8=EN).",
  caption: [Verification of `U304` (`PCA9306DCUR` P14) mixed-voltage `1.8 V ↔ 3.3 V` topology and VSSOP-8 pinout.],
) <fig-ch5-u304-pair>

=== Analytical Proof (`C328/C375 = 100 pF` C0G, `R318` Bleed & `0 V`-Offset LOWs) & Ngspice Results

#math_proof_box("PCA9306DCUR Pass-FET Bias, C328=100 pF C0G Dynamics & TPS651851 V_IL Margin")[
  1. *Why `C328 = C375 = 100 pF` C0G/NP0 (`GRM1555C1H101JA01D`) Instead of `100 nF`:*
     TI `SCPS113O` Section 11 layout notes warn that placing a large bypass capacitor (`0.1 µF`) in series with the `200 kΩ` `VREF2/EN` bias resistor causes sluggish turn-on and turn-off transitions ($tau = 200" k"Omega times 100" nF" = 20" ms"$, requiring `~100 ms` to fully settle or isolate!). Selecting `100 pF` `C0G/NP0` (`50 V`, zero DC-bias drop) yields:
     $ tau_"EN" = R_(317) dot C_(328) = 200" k"Omega times 100" pF" = 20.0" "mu"s" quad (5 tau_"EN" = 100" "mu"s") $
     This filters high-frequency switching noise on the `VREF2==EN` gate-bias node while guaranteeing `< 0.1 ms` isolation whenever `TP_PWR_EN` or `PERIPH_5V_EN` deasserts—`1000×` faster than `100 nF`!
  2. *`U304` `VREF2` Bias Current & `R318 = 10 kΩ` Anti-Float Bleed (`SCPS113O` Fig. 8-9, Eqs. 1–4):*
     When enabled, the internal reference diode-connected NMOS clamps $V_"EN" = V_"REF1" + V_"th" approx 1.80 + 0.60 = 2.40" V"$, injecting a steady bias current from `TP_PWR_EN` (`3.30 V`) into `VDD_TOUCH_1V8`:
     $ I_"bias" = (V_"TP_PWR_EN" - V_"EN") / R_(317) = (3.30 - 2.40)" V" / (200" k"Omega) = 4.50" "mu"A" $
     Because the `TT21100` draws only `3.0 µA` in deep sleep, `I_bias` alone could pull `VDD_TOUCH_1V8` above `1.95 V` if the `U303` load switch cannot sink current. Per `SCPS113O` Eq. 4, the required pull-down is $R_"pd,max" = 0.75 times (1.80" V" / 4.50" "mu"A") = 300" k"Omega$. Our installed *`R318 = 10 kΩ`* sinks $180" "mu"A" = 40 times I_"bias"$, clamping `VDD_TOUCH_1V8` rock-solid at `1.80 V` (`1.803 V` in Ngspice!).
  3. *`U301` `I2C_PWR ↔ EPD_I2C` Sink Current & `V_IL(max)` Proof:*
     With `R214 = 2.2 kΩ` (P09) and `R307 = 4.7 kΩ` (P13), the combined worst-case pull-down current is:
     $ I_"OL,max" = (3.30" V") / (2.2" k"Omega || 4.7" k"Omega) = (3.30" V") / (1.498" k"Omega) = 2.20" mA" < 3.0" mA" ("I2C Fast-Mode spec") $
     Across `PCA9306` $R_"on,typ" = 3.5" "Omega$ (`11 Ω` max), the pass-FET drop adds only $7.7"–"24.2" mV"$. Live Ngspice (`sim/out/pca9306_epd_i2c.log`) measures *`46.2 mV`* at `U300.SCL` (*`8.7×` below `TPS651851` `V_IL(max) = 400 mV`*), *`49.8 mV`* on `I2C_PWR_SDA` ACK, *`0.000 V / 0.000 µA`* off-state leakage, and *`127.0 ns`* 30%–70% Fast-Mode rise time (`< 300 ns` max, `2.36×` margin!).
]

#chip_figure_single(
  "assets/sim_plots/sim_pca9306_epd_i2c_isolation.png",
  [Live Ngspice-47 verification (`sim/bench_peripherals.py`) of `U301` `PCA9306DCUR` zero-offset `3.3 V ↔ 3.3 V` isolation (`0.000 V` off-state, `46.2 mV` active LOW vs `400 mV` `TPS651851` limit, `127 ns` rise time) alongside `U304` `1.8 V` touch clamping (`1.803 V` idle, `6.4 mV` LOW with `R360`/`R361 = 4.7 kΩ`).],
  tag: "NGSPICE-47 VERIFICATION · U301 & U304 PCA9306 I2C ISOLATION",
  max_height: 3.05in,
) <fig-ch5-sim-pca9306>

#testability_footprint_box(
  [
    *`U301` (P13):* `TP324` (`EPD_I2C_SCL`), `TP325` (`EPD_I2C_SDA`), `TP316` (`+3V3_EPD_LOGIC`), plus upstream `TP230/TP231` (`I2C_PWR_SCL/SDA` on P09). *`U304` (P14):* `TP307` (`VDD_TOUCH_1V8`) and upstream `TP330/TP331` (`I2C_SENS_SCL/SDA` on P18). Verify `V_OL < 100 mV` at `TP324/TP325` and `V_HIGH = 1.80 ± 0.05 V` on `J301.5/6` at `400 kHz`.
  ],
  [
    Standard KiCad `Package_SO:VSSOP-8_2.3x2mm_P0.5mm` matching TI `DCU0008A` (`2.3 × 2.0 mm` body, `0.50 mm` pitch, `0.30 × 0.85 mm` pads). Flow-through pinout routes Side-1 (`SCL1/SDA1`) cleanly on the left and Side-2 (`SCL2/SDA2`) on the right with zero trace crossovers.
  ],
  [
    `R378/C375` (`U301`) and `R317/C328` (`U304`) placed `< 2.5 mm` from Pins `7–8` (`VREF2/EN`) to minimize parasitic trace capacitance on the high-impedance `200 kΩ` node. Both `VSSOP-8` packages maintain `>= 0.50 mm` courtyard clearance from adjacent passives and `>= 1.5 mm` separation from `EPD_HV` copper.
  ],
)

== `I_off` Direct-Drive EPD Bus & Touch GPIO Shifters (`U325`, `U326`, `U327`, `U305`, `U306` · P13 & P14)

#chip_header(
  "U325 / U326",
  "SN74AXC8T245PWR",
  "Dual 8-Bit Dual-Supply Bus Transceivers with Independent DIR1/DIR2 & I_off Partial-Power-Down Isolation (16 EPD Lines)",
  "display_epd.kicad_sch",
  13,
  "VCCA: +3V3_MCU (Always-On) ↔ VCCB: +3V3_EPD_LOGIC (Gated)",
  "Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm (TI PW0024A)",
  "PASS",
)

#chip_header(
  "U327 / U305 / U306",
  "SN74AXC1T45DBVR",
  "Single-Bit Dual-Supply I_off Bus Transceivers (U327: EPD_BORDER · U305: TP_XRES_N · U306: TP_INT_N)",
  "display_epd (P13) & display_touch_frontlight (P14)",
  "P13 & P14",
  "U327: +3V3_MCU → +3V3_EPD_LOGIC · U305/306: +3V3_MCU ↔ VDD_TOUCH_1V8",
  "Package_TO_SOT_SMD:SOT-23-6 (TI DBV0006A)",
  "PASS",
)

=== Purpose & Critical TI `SCES875C` Table 7-1 `DIR1 = H, DIR2 = L` Direction-Control Fix

Five Texas Instruments `AXC` dual-supply transceivers (`U325`, `U326`, `U327` on P13; `U305`, `U306` on P14) form a complete `I_off` partial-power-down firewall between the continuously powered `RA8P1` (`+3V3_MCU`) and the power-gated `ED060KHE` EPD glass (`+3V3_EPD_LOGIC`) and `1.8 V` `TT21100` touch controller (`VDD_TOUCH_1V8`):
- *`U325` (P13 — 8-Bit Parallel Pixel Data Bus):* Isolates `EPD_D0..D7` (`A1..A8` → `B1..B8`) and drives `J300.13..20` through `8×` `33 Ω` `1%` source-termination resistors (`R379–R386`, `RC0603FR-0733RL`) to eliminate reflections and EMI on the `~25 MHz` GLCDC pixel transitions.
- *`U326` (P13 — 8-Bit Source & Gate Timing Control Bus):* Isolates `EPD_CKH` (damped by `R387 = 33 Ω` → `J300.8`), `EPD_LEH`, `EPD_OEH`, `EPD_SPH`, `EPD_XON`, `EPD_OEV`, `EPD_CKV`, and `EPD_SPV` → `J300`.
- *`U327` (P13 — 17th EPD Signal):* Isolates `EPD_BORDER` (`U1.N16/P713` → `J300.31`) with `DIR = +3V3_MCU` (`A → B`).
- *`U305` & `U306` (P14 — `1.8 V ↔ 3.3 V` Touch Control):* `U305` down-shifts `TP_XRES_N` (`3.3 V → 1.8 V`, `DIR = +3V3_MCU`, `A → B`) into `J301.3` (`R316 = 10 kΩ` PU to `VDD_TOUCH_1V8`); `U306` up-shifts `TP_INT_1V8_N` (`1.8 V → 3.3 V`, `DIR = GND`, `B → A`) from `J301.4` to `U1.U13/P000` (`R322 = 10 kΩ` PU on `1.8 V` side; `R321 = 10 kΩ` PU on `3.3 V` side so `TP_INT_N` idles cleanly HIGH when `VDD_TOUCH_1V8 = 0 V` and `U306` enters `VCC`-isolation Hi-Z!).

#design_rationale(title: "MANDATORY SILICON FIX — TI SCES875C Table 7-1 (p. 20): DIR1 = H, DIR2 = L for All-8-Bit A → B")[
  Unlike older octal transceivers where two direction pins share identical active-high polarity, the `SN74AXC8T245` (`TI SCES875C`, Section 7.4, *Table 7-1 Function Table*, p. 20) uses *`DIR2` as a polarity-inversion selector relative to `DIR1` for Bits 5:8*! Specifically:
  - Setting `~OE = L`, `DIR1 = H`, and `DIR2 = H` drives Bits 1:4 *`A → B`* but reverses Bits 5:8 to *`B → A`*! Had `DIR2` been tied HIGH naively, `U325` (`EPD_D4..D7`) and `U326` (`EPD_XON/OEV/CKV/SPV`) would drive directly into the active `RA8P1` output pins, causing severe CMOS bus contention and a dead display.
  - Both *`U325`* and *`U326`* in the live Rev 1.1 schematic explicitly tie *`~OE` (Pin 22) = `GND (L)`*, *`DIR1` (Pin 2) = `+3V3_MCU (H)`*, and *`DIR2` (Pin 11) = `GND (L)`* (also regression-locked in `scripts/check_peripherals.py` L390–L394), guaranteeing all 8 bits transmit strictly *`A → B`* (`RA8P1 → J300`) as proven verbatim in @tab-ch5-sces875c!
]

#eng_table(
  columns: (0.65fr, 0.65fr, 0.65fr, 1.10fr, 1.10fr, 1.45fr),
  align: (center, center, center, center, center, left),
  text-size: 7.7pt,
  caption: [Verbatim reproduction of TI `SN74AXC8T245` (`SCES875C`, p. 20) Table 7-1 Function Table proving the mandatory `DIR1 = H, DIR2 = L` strapping on `U325` and `U326`.],
  [*`~OE` (Pin 22)*], [*`DIR1` (Pin 2)*], [*`DIR2` (Pin 11)*], [*Bits 1:4 (`A1..4`/`B1..4`)*], [*Bits 5:8 (`A5..8`/`B5..8`)*], [*RA8 Rev 1.1 Design Status*],
  [`H`], [`X`], [`X`], [Disabled (`Hi-Z`)], [Disabled (`Hi-Z`)], [Not used (`VCC` isolation handles `Hi-Z`)],
  [`L`], [`L`], [`L`], [`B → A`], [`B → A`], [Not used],
  [`L`], [`L`], [`H`], [`B → A`], [`A → B`], [Split opposite-direction mode],
  [*`L` (`GND`)*], [*`H` (`+3V3_MCU`)*], [*`L` (`GND`)*], [*`A → B` (`MCU → J300`)*], [*`A → B` (`MCU → J300`)*], [*ACTIVE ON `U325` & `U326` (Verified)*],
  [`L`], [`H`], [`H`], [`A → B`], [`B → A` (*TRAP!*)], [*AVOIDED* — would contend `D4..7` & gate pins!],
) <tab-ch5-sces875c>

=== Inter-Chip Signal Provenance (`U325`, `U326`, `U327`, `U305`, `U306`)

#chip_signal_flow(
  caption: [Complete RA8P1-to-FPC signal provenance across all five `SN74AXC` `I_off` transceivers on Sheets P13 and P14.],
  (
    ([`U325` Power/Ctrl], [CFG], [`VCCA=+3V3_MCU` (`1`), `VCCB=+3V3_EPD_LOGIC` (`23,24`), `DIR1=+3V3_MCU` (`2`), `DIR2=GND` (`11`), `~OE=GND` (`22`)], [`C369/C370 = 100 nF`; All 8 bits `A → B`]),
    ([`U325` `A1..A4 → B1..B4`], [`A→B`], [`U1`: `E5` (`D0`), `A6` (`D1`), `D9` (`D2`), `E9` (`D3`) → `R379..R382` (`33 Ω`) → `J300.13..16`], [Lower nibble `EPD_D0..D3_FPC` (`33 Ω` damped)]),
    ([`U325` `A5..A8 → B5..B8`], [`A→B`], [`U1`: `E11` (`D4`), `C12` (`D5`), `D12` (`D6`), `E12` (`D7`) → `R383..R386` (`33 Ω`) → `J300.17..20`], [Upper nibble `EPD_D4..D7_FPC` (`DIR2 = L`!)]),
    ([`U326` Power/Ctrl], [CFG], [`VCCA=+3V3_MCU` (`1`), `VCCB=+3V3_EPD_LOGIC` (`23,24`), `DIR1=+3V3_MCU` (`2`), `DIR2=GND` (`11`), `~OE=GND` (`22`)], [`C371/C372 = 100 nF`; All 8 bits `A → B`]),
    ([`U326` `A1 → B1`], [`A→B`], [`U1.P15` (`P515` `EPD_CKH`) → `R387` (`33 Ω`) → `J300.8` (`CKH`)], [Source shift clock (`33 Ω` series damped)]),
    ([`U326` `A2..A4 → B2..B4`], [`A→B`], [`U1`: `U16` (`LEH`), `R14` (`OEH`), `A16` (`SPH`) → `J300.10, 11, 12`], [Source latch/output-enable/start-pulse]),
    ([`U326` `A5..A8 → B5..B8`], [`A→B`], [`U1`: `N14` (`XON`), `T15` (`OEV`), `T16` (`CKV`), `R13` (`SPV`) → `J300.25, 27, 28, 29`], [Gate-driver controls (`DIR2 = L`!)]),
    ([`U327` `A(3) → B(4)`], [`A→B`], [`U1.N16` (`P713` `EPD_BORDER`) → `J300.31` (`BORDER`)], [`VCCA=DIR=+3V3_MCU`, `VCCB=+3V3_EPD_LOGIC`; `C373/374`]),
    ([`U305` `A(3) → B(4)`], [`A→B`], [`U1.G14` (`P703` `TP_XRES_N`) → `TP_XRES_1V8_N` → `J301.3` (`XRES`)], [`3.3 V → 1.8 V`, `DIR=+3V3_MCU`; `R316=10 kΩ` PU (`1.8 V`)]),
    ([`U306` `B(4) → A(3)`], [`B→A`], [`J301.4` (`TP_INT_1V8_N`) → `TP_INT_N` → `U1.U13` (`P000`)], [`1.8 V → 3.3 V`, `DIR=GND`; `R322=10 kΩ` (`1.8 V`), `R321=10 kΩ` (`3.3 V`)]),
  ),
) <tab-ch5-axc-flow>

=== Schematic vs. Official Datasheet Verification (`U325–U327`, `U305–U306`)

#chip_figure_pair(
  "assets/sch_crops/sch_U325.png",
  "Live P13 crop of U325 (SN74AXC8T245PWR) showing DIR1=+3V3_MCU, DIR2=GND, ~OE=GND, and 33 Ω series damping R379–R386 on EPD_D0..D7.",
  "assets/ds_periph/ds_sn74axc8t245_pinout.png",
  "Official TI SCES875C Figure 4-1 PW 24-Pin TSSOP pinout verifying Pin 2=DIR1, Pin 11=DIR2, Pin 22=~OE, Pin 1=VCCA, Pins 23–24=VCCB.",
  caption: [Side-by-side verification of `U325` (`SN74AXC8T245PWR`) `DIR1=H, DIR2=L` wiring and TSSOP-24 pin assignments.],
) <fig-ch5-u325-pair>

#chip_figure_pair(
  "assets/sch_crops/sch_U305.png",
  "Live P14 crop of U305 (SN74AXC1T45DBVR) translating TP_XRES_N (3.3 V → 1.8 V, DIR=+3V3_MCU) with R316=10 kΩ pull-up to VDD_TOUCH_1V8.",
  "assets/ds_periph/ds_sn74axc1t45_app.png",
  "Official TI SN74AXC1T45 Figure 8-1 unidirectional level-shifting application confirming VCCA/VCCB 100 nF local decoupling and DIR tied to VCCA/GND.",
  caption: [Verification of single-bit `I_off` translator `U305` (representative of `U327`, `U305`, `U306`) against TI `SN74AXC1T45` Figure 8-1.],
) <fig-ch5-u305-pair>

=== Analytical Signal-Integrity, `I_off` Leakage & Pull-Up Margin Proof

#math_proof_box("SN74AXC8T245 / 1T45 Source Termination, Timing Budget & I_off Isolation Proof")[
  1. *`33 Ω` Source-Series Impedance Matching (`R379–R387` on `EPD_D0..D7` & `EPD_CKH`):*
     At $V_"CCB" = 3.3" V"$, the `SN74AXC8T245` output driver exhibits typical source impedance $R_"out" approx 15" "Omega$ (`12–20 Ω` across PVT). Adding `R379–R387 = 33 Ω` yields:
     $ Z_"drv" = R_"out" + R_"ser" approx 15 + 33 = 48" "Omega approx Z_0 = 50" "Omega quad ("microstrip trace") $
     With `J300` load capacitance $C_"L" approx 15" pF"$ (PCB trace + `29 mm` FPC + source-driver input), the RC rise time is $t_"r,10-90" approx 2.2 times 48" "Omega times 15" pF" = 1.58" ns"$, easily supporting `25–33 MHz` pixel clocks (`T_CKH = 30–40 ns`) while suppressing ringing and `80–240 MHz` harmonic emissions into the nearby `ESP32-C6` RF bay.
  2. *Propagation Skew & Setup/Hold Margin:*
     Across `3.3 V → 3.3 V`, `SN74AXC8T245` guarantees $t_"pd" in [0.5, 4.5]" ns"$ (`SCES875C` Section 5.12) with same-package channel-to-channel skew $< 0.5" ns"$ and inter-package skew (`U325` data vs `U326` `CKH`) $< 1.5" ns"$—leaving `> 12 ns` setup/hold margin on `ED060KHE` source shift registers at `25 MHz`.
  3. *`I_off` & `VCC`-Isolation Zero-Backfeed Budget:*
     When `PERIPH_5V_EN = 0` (`+3V3_EPD_LOGIC = 0 V`), `SN74AXC8T245` / `1T45` `VCC`-isolation forces all `B1..B8` pins strictly Hi-Z with $|I_"off"| <= 10" "mu"A"$ worst-case at `+125 °C` (`< 0.5 µA` typ at `25 °C`), guaranteeing zero back-powering into `J300` even if `RA8P1` pins remain HIGH.
  4. *Internal `288 kΩ` Static Pull-Down Compatibility (`SCES875C` Section 7.3.4):*
     `SN74AXC8T245` incorporates `288 kΩ` typ weak static pull-downs on all data I/Os (requiring external pull-ups `<= 30 kΩ` if used). All `16` lines on `U325`/`U326` are actively driven push-pull by `RA8P1` (`0` contention). On `U305`/`U306` (`SN74AXC1T45`), external `10 kΩ` pull-ups (`R316`, `R321`, `R322`) comfortably override any leakage and maintain valid logic HIGHs during Hi-Z isolation.
]

#testability_footprint_box(
  [
    *Supply & Logic Hooks:* `TP316` (`+3V3_EPD_LOGIC`, P13) and `TP307` (`VDD_TOUCH_1V8`, P14) verify `VCCB` gating (`0.00 V` off / `3.30 V` or `1.80 V` active); upstream `+3V3_MCU` monitored at `TP5` (P03) / `TP212` (P11). Probe `R379–R387` pad 2 with a low-capacitance active probe to verify clean `EPD_D0..D7` and `EPD_CKH` edges.
  ],
  [
    *`U325`/`U326`:* `Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm` (TI `PW0024A`), placed rotated `90°` at `(52.5, 32.5 mm)` and `(62.5, 31.5 mm)` directly in the routing corridor between `U1` (`RA8P1`) and `J300`. *`U327`/`U305`/`U306`:* `Package_TO_SOT_SMD:SOT-23-6` (`DBV0006A`, `0.95 mm` pitch).
  ],
  [
    Every transceiver carries dedicated `100 nF` X7R 0402 decoupling on *both* `VCCA` and `VCCB` (`C369–C374` on P13; `C329–C332` on P14) within `< 2.0 mm` of supply pins. `EPD_D0..D7` and `EPD_CKH` route on `L4`/`L6` stripline length-matched within `±2.0 mm` (`< 15 ps` flight skew) and isolated `>= 0.50 mm` from `EPD_HV` traces.
  ],
)

== Gated Current-Limited Load Switches (`U323`, `U302`, `U303` `TPS22950CDDCR` · P13 & P14)

#chip_header(
  "U323 / U302 / U303",
  "TPS22950CDDCR",
  "5.5 V, 3.2 A Adjustable Current-Limit Load Switches (0.5–3.5 A ILIM) with True Reverse Current Blocking (RCB) & QOD (0.50 A ILIM)",
  "display_epd (P13) & display_touch_frontlight (P14)",
  "P13 & P14",
  "U323: +3V3_SYS → +3V3_EPD_LOGIC · U302: +3V3_SYS → +3V3_TP · U303: +1V8_SYS → VDD_TOUCH_1V8",
  "Package_TO_SOT_SMD:TSOT-23-6 (TI DDC0006A)",
  "PASS",
)

=== Purpose & Fault-Containment Architecture

Three identical TI `TPS22950CDDCR` (`SLVSFJ2B`) load switches gate and current-limit every logic and analog display/touch rail so that an accidental FPC insertion short or display module fault cannot brown out the system `+3V3_SYS` or `+1V8_SYS` rails:
- *`U323` (P13):* Switches `+3V3_SYS → +3V3_EPD_LOGIC` under `PERIPH_5V_EN` (`R314 = 100 kΩ` pull-down guarantees OFF at boot), powering `U300.VIN3P3`, `U301` Side-2, `U325–U327` `VCCB`, and `Q306` gate.
- *`U302` (P14):* Switches `+3V3_SYS → +3V3_TP` (`VDDA_TP`, `J301.8`, `18 mA` max) under `TP_PWR_EN` (`R315 = 100 kΩ` pull-down).
- *`U303` (P14):* Switches `+1V8_SYS → VDD_TOUCH_1V8` (`VDDD`, `J301.2`, `50 mA` max) under `TP_PWR_EN`, co-gating `U304` `VREF1` and `U305/U306` `VCCB`.
All three switches feature *always-on reverse current blocking (RCB)* when disabled, *Quick Output Discharge (QOD)* to actively bleed downstream caps to `0 V` (ensuring deterministic `I_off` Hi-Z assertion on `U325–U327`/`U305–U306`), and *auto-retry thermal/overcurrent protection* (`C` suffix).

=== Inter-Chip Signal Provenance (`U323`, `U302`, `U303`)

#chip_signal_flow(
  caption: [Pin-level provenance for all three `TPS22950CDDCR` load switches on Sheets P13 (`U323`) and P14 (`U302`, `U303`).],
  (
    ([`U323.1` / `ON`], [IN], [`PERIPH_5V_EN` (`U1.R8/P501`, shared w/ `U223.7` P11)], [`R314 = 100 kΩ` PD; active-HIGH]),
    ([`U323.2, 5` / `VIN → VOUT`], [PWR], [`+3V3_SYS` (`R284.2`, P11) → `+3V3_EPD_LOGIC` (`U300.45`, `U325–327`, `TP316`)], [`C363/C364 = 1 µF` 0402; `R371 = 2.21 kΩ` (`Pin 4`)]),
    ([`U302.1` / `ON`], [IN], [`TP_PWR_EN` (`U1.T7/P502`, shared w/ `U303.1`, `R317`)], [`R315 = 100 kΩ` PD; active-HIGH]),
    ([`U302.2, 5` / `VIN → VOUT`], [PWR], [`+3V3_SYS` → `+3V3_TP` (`J301.8` `VDDA_TP`, `TP306`)], [`C323/C324 = 1 µF` 0402; `R328 = 2.21 kΩ` (`Pin 4`)]),
    ([`U303.1` / `ON`], [IN], [`TP_PWR_EN` (`U1.T7/P502`, co-gated w/ `U302.1`)], [Single GPIO powers both `3.3 V` & `1.8 V` touch rails]),
    ([`U303.2, 5` / `VIN → VOUT`], [PWR], [`+1V8_SYS` (`R285.2`, P11) → `VDD_TOUCH_1V8` (`J301.2`, `U304–306`, `TP307`)], [`C325/C326 = 1 µF`; `R329 = 2.21 kΩ` (`Pin 4`); `R318 = 10 kΩ`]),
    ([`U323/302/303` `Pin 6` / `~FLT`], [NC], [Explicitly `no_connect` (thermal/RCB flag; current limit self-protects)], [Auto-retry `C`-variant clears short automatically]),
  ),
) <tab-ch5-tps22950-flow>

=== Schematic vs. Official Datasheet Verification & Quantitative `I_LIM` Proof

#chip_figure_pair(
  "assets/sch_crops/sch_U323.png",
  "Live P13 crop of U323 (TPS22950CDDCR) gating +3V3_EPD_LOGIC with R371=2.21 kΩ (0.50 A ILIM), R314=100 kΩ pull-down, and C363/C364=1 µF.",
  "assets/ds_periph/ds_tps22950_app.png",
  "Official TI SLVSFJ2B Figure 10-1 Typical Application confirming exact 1 µF CIN/CL, RILIM=2.21 kΩ → 500 mA design example (Table 10-1 & Eq. 4).",
  caption: [Verification of `U323` (`TPS22950CDDCR`, identical topology to `U302`/`U303`) against TI `SLVSFJ2B` Figure 10-1.],
) <fig-ch5-u323-pair>

#math_proof_box("TPS22950CDDCR Current Limit (R328/R329/R371 = 2.21 kΩ → 0.50 A) & Drop Proof")[
  Per TI `SLVSFJ2B` Section 10.2.2, Equation 4 (p. 16), the typical current-limit threshold as a function of $R_"ILIM"$ (in `kΩ`) is:
  $ I_"LIM,typ" = 1.18 times (R_"ILIM")^(-1.072) = 1.18 times (2.21)^(-1.072) = 0.503" A" approx 0.50" A" $
  - *Load Headroom:* Peak loads are `<= 35 mA` on `+3V3_EPD_LOGIC` (`U323`, `14.3×` headroom), `18 mA` on `+3V3_TP` (`U302`, `27.8×`), and `50 mA` on `VDD_TOUCH_1V8` (`U303`, `10.0×`), while a dead short at any FPC connector clamps safely at `0.50 A`—far below the `3.0 A` (`U221`) and `1.0 A` (`U222`) upstream buck limits!
  - *On-Resistance Drop (TI `SLVSFJ2B` p. 6):* At `3.3 V`, `TPS22950C` (`DDC`) specifies $R_"on" = 41" m"Omega$ typ (`51 mΩ` @ `25 °C` / `62 mΩ` full-temp max); at `1.8 V`, $R_"on" = 67" m"Omega$ typ (`90 mΩ` / `105 mΩ` max). Full-load IR drops are $Delta V_"U323" = 1.44" mV"$ typ (`2.17 mV` max), $Delta V_"U302" = 0.74" mV"$ typ (`1.12 mV` max), and $Delta V_"U303" = 3.35" mV"$ typ (`5.25 mV` max, `< 0.30%` of rail voltage).
]

#testability_footprint_box(
  [
    Monitor switched outputs at `TP316` (`+3V3_EPD_LOGIC`, `3.30 V`), `TP306` (`+3V3_TP`, `3.30 V`), and `TP307` (`VDD_TOUCH_1V8`, `1.80 V`) against `TP317`/`TP318` (`GND`). Verify `< 10 mV` residual within `2 ms` of deasserting `PERIPH_5V_EN` / `TP_PWR_EN` (proving active QOD discharge).
  ],
  [
    Standard `Package_TO_SOT_SMD:TSOT-23-6` matching TI `DDC0006A` (`2.9 × 1.6 mm`, `0.95 mm` pitch; Pins: `1=ON`, `2=VIN`, `3=GND`, `4=ILIM`, `5=VOUT`, `6=~FLT`).
  ],
  [
    Input/output `1 µF / 16 V` 0402 X5R capacitors (`C363/364`, `C323/324`, `C325/326`) placed `< 1.5 mm` from Pins `2` and `5`. `R371`/`R328`/`R329` (`2.21 kΩ` `1%` 0603) return directly to Pin `3` (`GND`) to prevent switching ground-bounce from perturbing the `I_LIM` comparator.
  ],
)

== Dual-Temperature Boost Frontlight Drivers (`U307`, `U308` `TPS61165DBVR` & `D304–D305` · P14)

#chip_header(
  "U307 / U308",
  "TPS61165DBVR",
  "Dual Independent 38 V, 1.2 A, 1.2 MHz Constant-Current White LED Boost Drivers (Cool 7-LED & Warm 6-LED Strings)",
  "display_touch_frontlight.kicad_sch",
  14,
  "VSYS (6.0–8.8 V Direct 2S Input) → FL_COOL_P / FL_WARM_P (18–29 V Typ, 38 V OVP Max)",
  "Package_TO_SOT_SMD:SOT-23-6 (TI DBV0006A)",
  "COND PASS",
)

=== Purpose, Direct-`VSYS` Efficiency & Dual-CCT Dimming Strategy

`U307` (Cool channel: `7` LEDs on `J302.1–2/5–6`) and `U308` (Warm channel: `6` LEDs on `J302.3/4`) are independent Texas Instruments `TPS61165DBVR` (`SLVS790E`) asynchronous step-up constant-current WLED drivers enabling smooth, stepless color-temperature blending from `~2700 K` night reading to `~6000 K` daylight fill. Both drivers draw power directly from the `2S` NVDC trunk `VSYS` (`6.0–8.8 V`)—well inside the `3.0–18.0 V` operating window (`20 V` abs max)—eliminating double-conversion losses through `+5V0_PERIPH` and minimizing boost duty cycle!

Brightness on each channel is governed by dedicated `RA8P1` GPT PWM timers (`FL_COOL_PWM` on `U1.M9/P810`; `FL_WARM_PWM` on `U1.N8/P811`) operating in the `6.5 kHz` to `100 kHz` PWM dimming band (`20 kHz` chosen FW frequency; per TI `SLVS790E` p. 2 Rev. History & p. 14 Sec. 9.2.1.2.2, `>= 6.5 kHz` prevents unintended `t_es_det = 260 µs` EasyScale mode entry at low duty cycles, while `TPS61165` internally translates PWM duty cycle into a smooth DC reference at `V_FB` for 100% flicker-free analog LED current with zero audible ceramic-cap whine!). `R323 = R324 = 100 kΩ` pull-downs guarantee `< 1 µA` shutdown during MCU reset.

*Why `COND PASS`:* Hardware is electrically verified (`0` ERC/DRC/sim errors), with final `R326`/`R327` sense-resistor lock (`10 Ω` provisional → `20 mA`) transparently gated under `open_for_sample_receipt` bench curve-tracing of the received `X-N365-NTX-EPD-0` LED strings.

=== Inter-Chip Signal & Power Provenance (`U307`, `U308`, `D304`, `D305`)

#chip_signal_flow(
  caption: [Pin-level provenance for `U307` (Cool frontlight), `U308` (Warm frontlight), and catch diodes `D304`/`D305` (`STPS0560Z`) on Sheet P14.],
  (
    ([`U307.1, U308.1` / `VIN`], [PWR], [`VSYS` (`6.0–8.8 V`, P10 `R299.2` / `TP206B`) & `L302.1`, `L303.1`], [`C333/C336 = 4.7 µF/25 V` `CL21B475KAFNNNE` (`2.84×`)]),
    ([`U307.2` / `CTRL`], [IN], [`FL_COOL_PWM` (`U1.M9/P810`, P02/P05)], [`6.5–100 kHz` PWM (`20 kHz` FW); `R323 = 100 kΩ` PD; `V_IH >= 1.2 V`]),
    ([`U308.2` / `CTRL`], [IN], [`FL_WARM_PWM` (`U1.N8/P811`, P02/P05)], [`6.5–100 kHz` PWM (`20 kHz` FW); `R324 = 100 kΩ` PD; `V_IH >= 1.2 V`]),
    ([`U307.3` → `D304` → `FL_COOL_P`], [PWR], [`L302` (`10 µH`) → `D304` (`STPS0560Z` `60 V`) → `J302.1, 2` + `TP308`], [`C334 = 2.2 µF/100 V` `GRM32ER72A225KA35L` (`2.63×` @ `38 V`)]),
    ([`U308.3` → `D305` → `FL_WARM_P`], [PWR], [`L303` (`10 µH`) → `D305` (`STPS0560Z` `60 V`) → `J302.3` + `TP309`], [`C337 = 2.2 µF/100 V` `GRM32ER72A225KA35L` (`2.63×` @ `38 V`)]),
    ([`U307.5, U308.5` / `COMP`], [ANA], [`C335`, `C338` (`220 nF / 16 V` 0402 X7R to `GND`)], [Loop compensation (`g_m = 320 µS`)]),
    ([`U307.6` / `FL_COOL_N`], [IN], [`J302.5, 6` (`COOL_1N_A/B`) + `R326 = 10 Ω` `1%` to `GND`], [`V_FB = 200 mV ± 2%` → `20.0 mA` provisional]),
    ([`U308.6` / `FL_WARM_N`], [IN], [`J302.4` (`WARM_1N`) + `R327 = 10 Ω` `1%` to `GND`], [`V_FB = 200 mV ± 2%` → `20.0 mA` provisional]),
  ),
) <tab-ch5-fl-flow>

=== Schematic vs. Official Datasheet Verification (`U307–U308`, `D304–D305`)

#chip_figure_pair(
  "assets/sch_crops/sch_U307.png",
  "Live P14 crop of U307 (TPS61165DBVR) Cool boost driver showing VSYS input (C333=4.7 µF/25 V), L302=10 µH, D304=STPS0560Z (60 V), C334=2.2 µF/100 V, R326=10 Ω.",
  "assets/ds_periph/ds_tps61165_app.png",
  "Official TI SLVS790E Figure 8 Typical Application confirming 10 µH inductor, 220 nF COMP cap, RSET current-sense return, and Schottky boost catch diode.",
  caption: [Verification of `U307` (`TPS61165DBVR`, mirrored identically on `U308`) against TI `SLVS790E` Figure 8.],
) <fig-ch5-u307-pair>

#chip_figure_pair(
  "assets/sch_crops/sch_D304.png",
  "Live P14 crop of upgraded 60 V catch diode D304 (STPS0560Z, DK 497-3787-1-ND) and 100 V 1210 X7R output cap C334 (GRM32ER72A225KA35L).",
  "assets/ds_periph/ds_stps0560z_pkg.png",
  "Official STMicroelectronics STPS0560Z SOD-123 mechanical outline & land pattern (60 V VRRM, 0.5 A IF(AV), 0.53 V typ VF) replacing 40 V MBR0540.",
  caption: [Verification of the `60 V` `STPS0560Z` Schottky upgrade (`D304`/`D305`) providing `+58%` headroom over `TPS61165` `38 V` OVP.],
) <fig-ch5-d304-pair>

=== Analytical Margin Proof, Component Derating & Live Ngspice Metrics

#math_proof_box("TPS61165DBVR Current Regulation, 60 V / 100 V OVP Derating & Inductor Proof")[
  1. *Constant-Current Regulation (`TI SLVS790E`, $V_"REF" = 200" mV" plus.minus 2%$):*
     $ I_"LED,nom" = V_"REF" / R_(326) = (0.200" V") / (10.0" "Omega) = 20.0" mA" quad ("worst-case" plus.minus 3% => [19.4, 20.6]" mA") $
     Power dissipation in `R326`/`R327` (`0603`, `0.10 W` rated) is $P_"RSET" = (0.020)^2 times 10 = 4.0" mW"$ (`25×` thermal derating!).
  2. *Boost Duty Cycle, Peak Current & `SRN4018-100M` Saturation Margin:*
     For the worst-case 7-LED Cool string ($V_"out" approx 28.9" V"$ at worst-case low battery $V_"SYS,min" = 6.0" V"$, $eta approx 85%$):
     $ D_"max" = 1 - (V_"SYS,min" dot eta) / V_"out" = 1 - (6.0 times 0.85) / 28.9 = 82.4% < D_"lim" = 90%" min" ("93% typ") $
     $ I_"L,avg" = (V_"out" dot I_"LED") / (V_"SYS,min" dot eta) = (28.9 times 0.020) / (6.0 times 0.85) = 113.3" mA" $
     With `L302 = L303 = 10 µH` (`SRN4018-100M`, `I_sat = 1.40 A`, `I_rms = 1.3 A`, `DCR max = 180 mΩ` per Bourns p. 1) at `f_sw = 1.2 MHz`:
     $ Delta I_"L" = (V_"SYS,min" dot D_"max") / (L dot f_"sw") = (6.0 times 0.824) / (10" "mu"H" times 1.2" MHz") = 412" mA" arrow.r I_"L,pk" = 113.3 + 206 = 319" mA" $
     Peak current `0.32 A` sits *`4.38×` below `I_sat = 1.40 A`* and *`3.75×` below `TPS61165` `1.20 A` switch limit*!
  3. *Open-LED `38 V` OVP Survival & Capacitor/Diode Derating (`D304/D305` & `C334/C337`):*
     If `J302` is left unplugged during bring-up, `TPS61165` trips open-LED OVP at `38 V` typ (`SW` abs max `40 V`) for 8 switching cycles before latching OFF:
     - *`D304`/`D305` (`STPS0560Z`, `V_RRM = 60 V`):* `60 V / 38 V =` *`1.58×` (`+58%`) OVP margin* (resolving the dangerously thin `1.05×` margin of a `40 V` `MBR0540` diode!).
     - *`C334`/`C337` (`GRM32ER72A225KA35L`, `2.2 µF / 100 V` `1210` X7R):* `100 V / 38 V =` *`2.63×` OVP voltage derating* (`3.46×` at `28.9 V` normal Cool operation), preserving high effective capacitance (`> 1.4 µF` at `30 V` bias) for low output voltage ripple (`< 40 mVpp`) and stable `COMP` loop phase margin.
     - *`C333`/`C336` (`CL21B475KAFNNNE`, `4.7 µF / 25 V` `0805` X7R):* `25 V / 8.8 V = 2.84×` input derating on `VSYS`.
  4. *Live Ngspice-47 Frontlight Verification (`sim/out/frontlight_tps61165.log` @ `VSYS = 7.4 V`, `C334 = C337 = 2.2 µF`):*
     - *Cool (`U307`, 7-LED model):* $V_"cool" = 28.88" V"$, $V_"FB" = 194.1" mV"$, $I_"cool" = 19.41" mA"$ (`560.5 mW`).
     - *Warm (`U308`, 6-LED model):* $V_"warm" = 24.78" V"$, $V_"FB" = 194.4" mV"$, $I_"warm" = 19.44" mA"$ (`481.7 mW`).
     - *Combined Full-Brightness Power:* $P_"total" = 1.042" W" <= 1.20" W"$ provisional power budget (`PASS`).
]

#testability_footprint_box(
  [
    `TP308` (`FL_COOL_P`, `18–29 V` active / `38 V` OVP max), `TP309` (`FL_WARM_P`, `16–25 V` active / `38 V` OVP max), and `TP318` (`GND`). *Mandatory First-Article Bring-Up Procedure:* Before populating `R326/R327 = 10 Ω`, disconnect `J302` and bench curve-trace the `X-N365-NTX-EPD-0` Cool and Warm strings on a current-limited SMU starting at `1 mA` to confirm exact series/parallel LED topology, `V_f`, and `I_f,max`.
  ],
  [
    *`U307`/`U308`:* `SOT-23-6` (`TI DBV0006A`, `0.95 mm` pitch) placed at `(63.5, 25.5 mm)` and `(69.5, 25.5 mm)` directly behind `J302` (`64.5, 4.8 mm`). *`L302`/`L303`:* `Bourns SRN4018` (`4.0 × 4.0 mm`). *`D304`/`D305`:* `SOD-123`. *`C334`/`C337`:* `1210` (`3.2 × 2.5 mm`).
  ],
  [
    Compact high-`di/dt` switching loop: `U307/308.SW` → `D304/305` → `C334/337` → `GND` kept `< 4.0 mm` total loop perimeter on Top copper to prevent `1.2 MHz` EMI coupling into `J301` capacitive touch lines (`>= 3.0 mm` lateral separation maintained between `L302/L303` and `TP_SCL_1V8/TP_SDA_1V8`).
  ],
)

== Dual-Contact Hirose ZIF FPC Connectors, Stencil DFM & 3D Enclosure Wrap (`J300`, `J301`, `J302` · P13 & P14)

#chip_header(
  "J300 / J301 / J302",
  "FH34SRJ-34S / -10S / -6S-0.5SH(50)",
  "0.50 mm Pitch, 1.0 mm Profile Dual Top/Bottom-Contact Back-Flip ZIF FPC Connectors (EPD, Touch & Frontlight)",
  "display_epd (P13) & display_touch_frontlight (P14)",
  "P13 & P14",
  "J300: EPD_HV (+22/-20 V) + 3.3 V · J301: 1.8 V/3.3 V Touch · J302: 38 V Max Frontlight",
  "Peripherals:Hirose_FH34S(RJ)-{34S,10S,6S}-0.5SH (Custom 0.25×0.65 mm Paste)",
  "WARN / GATE",
)

=== Purpose, Dual-Contact Orientation Immunity & Complete Pinout Mapping

`J300` (`34-pin` EPD), `J301` (`10-pin` Touch), and `J302` (`6-pin` Frontlight) belong to the Hirose `FH34SRJ` back-flip ZIF family (`0.50 mm` pitch, `50 V AC/DC`, `0.5 A/contact`, `0.30 ± 0.03 mm` FPC thickness). Crucially, the `SRJ` series provides *dual top-and-bottom gold contacts*, eliminating orientation-flip failures regardless of whether the `X-N365-NTX-EPD-0` integral polyimide tails present upward- or downward-facing fingers after wrapping `180°` around the PCB `+Y` edge!

#eng_table(
  columns: (0.45fr, 1.35fr, 0.55fr, 1.35fr, 0.55fr, 1.35fr),
  align: (center, left, center, left, center, left),
  text-size: 7.2pt,
  inset: (x: 3.5pt, y: 2.8pt),
  caption: [Complete verified pinout mapping of `J300` (34-pin EPD), `J301` (10-pin Touch), and `J302` (6-pin Frontlight) cross-checked against `specs/specialty_modules.json` and live XML netlist.],
  [*`J300`*], [*EPD Net (P13)*], [*`J300`*], [*EPD Net (P13)*], [*`J301` / `J302`*], [*Touch (P14) / Frontlight (P14) Net*],
  [`1`], [`EPD_VSL_VNEG` (`-15 V`)], [`18`], [`EPD_D5_FPC` (`R384`)], [`J301.1`], [`GND` (`TP318` return)],
  [`2`], [`EPD_VGL_VEE` (`-20 V`)], [`19`], [`EPD_D6_FPC` (`R385`)], [`J301.2`], [`VDD_TOUCH_1V8` (`U303.5`, `TP307`)],
  [`3`], [`GND` (`VSS`)], [`20`], [`EPD_D7_FPC` (`R386`)], [`J301.3`], [`TP_XRES_1V8_N` (`U305.4`, `R316`)],
  [`4–5`], [`NC` (`no_connect`)], [`21`], [`EPD_VCOM` (`U300.15`, `TP304`)], [`J301.4`], [`TP_INT_1V8_N` (`U306.4`, `R322`)],
  [`6`], [`+3V3_EPD` (`U300.46`, `TP305`)], [`22–24`], [`NC` (`no_connect`)], [`J301.5`], [`TP_SDA_1V8` (`U304.4`, `R320`)],
  [`7`], [`GND` (`VSS`)], [`25`], [`EPD_XON_FPC` (`U326.17`)], [`J301.6`], [`TP_SCL_1V8` (`U304.3`, `R319`)],
  [`8`], [`EPD_CKH_FPC` (`R387` `33 Ω`)], [`26`], [`GND` (`VSS`)], [`J301.7`], [`NC` (`no_connect`)],
  [`9`], [`GND` (`VSS`)], [`27`], [`EPD_OEV_FPC` (`U326.16`)], [`J301.8`], [`+3V3_TP` (`VDDA_TP`, `U302.5`, `TP306`)],
  [`10`], [`EPD_LEH_FPC` (`U326.20`)], [`28`], [`EPD_CKV_FPC` (`U326.15`)], [`J301.9–10`], [`NC` (*8-vs-10-pin gate — see warning!*)],
  [`11`], [`EPD_OEH_FPC` (`U326.19`)], [`29`], [`EPD_SPV_FPC` (`U326.14`)], [`J302.1–2`], [`FL_COOL_P` (`D304.1`, `TP308`, 7-LED `+`)],
  [`12`], [`EPD_SPH_FPC` (`U326.18`)], [`30`], [`NC` (`no_connect`)], [`J302.3`], [`FL_WARM_P` (`D305.1`, `TP309`, 6-LED `+`)],
  [`13`], [`EPD_D0_FPC` (`R379` `33 Ω`)], [`31`], [`EPD_BORDER_FPC` (`U327.4`)], [`J302.4`], [`FL_WARM_N` (`U308.6`, `R327 = 10 Ω`)],
  [`14–17`], [`EPD_D1..D4_FPC` (`R380–383`)], [`32–34`], [`32=GND`, `33=VSH (+15 V)`, `34=VGH (+22 V)`], [`J302.5–6`], [`FL_COOL_N` (`U307.6`, `R326 = 10 Ω`)],
) <tab-ch5-fpc-pinouts>

#design_rationale(title: "SAMPLE-RECEIPT WARNING (J301): 8-Pin (4.5 mm) vs. 10-Pin (5.5 mm) Touch FPC Width")[
  The `ED060KHE` simplified specification defines an 8-contact (`4.5 mm` overall width) prototype touch tail (`Pins 1–8`), whereas its recommended host connector is the 10-pin `FH34SRJ-10S-0.5SH(50)` (`5.5 mm` slot width, with `Pins 9–10 = NC`). Because an `8-pin` FPC inserted into a `10-pin` ZIF housing has `1.0 mm` of lateral play, *blindly inserting an `8-pin` tail could shift contacts by 1–2 pitches and short `VDD_TOUCH_1V8` to `GND`!* Upon receipt of the `X-N365-NTX-EPD-0` assembly:
  1. Measure the physical touch FPC width (`4.5 mm` = 8-pin vs. `5.5 mm` = 10-pin) and verify Pin 1 continuity to panel `GND` with a DMM.
  2. If `8-pin` (`4.5 mm`), either drop-in swap `J301` prior to SMT assembly to *`FH34SRJ-8S-0.5SH(50)`* (`HRS 580-1231-8 50`) or flush-align Pin 1 against the Pin-1 housing datum wall with a `1.0 mm` Kapton side shim before locking the back-flip actuator.
]

=== Schematic vs. Official Hirose Datasheet Verification (`J300–J302`)

#chip_figure_pair(
  "assets/sch_crops/sch_J300.png",
  "Live P13 crop of J300 (FH34SRJ-34S-0.5SH(50)) showing all 34 pins: HV gate/source rails on Pins 1–2 & 33–34, 33 Ω damped data/CKH, VCOM on Pin 21, and 5× VSS returns.",
  "assets/ds_periph/ds_fh34srj_land.png",
  "Official Hirose FH34SRJ p. 4 Recommended PCB Mounting Pattern & Metal Mask (Stencil) dimensions specifying reduced 0.25 × 0.65 mm paste apertures on 0.30 × 0.85 mm pads.",
  caption: [Verification of `J300` (`FH34SRJ-34S-0.5SH(50)`) pinout and Hirose p. 4 reduced-aperture stencil pattern.],
) <fig-ch5-j300-pair>

#chip_figure_pair(
  "assets/sch_crops/sch_J301.png",
  "Live P14 crop of J301 (FH34SRJ-10S-0.5SH(50)) touch ZIF showing Pins 1–8 active signals, Pins 9–10 NC, and explicit 8-vs-10-pin sample-receipt warning.",
  "assets/ds_periph/ds_fh34srj_dims.png",
  "Official Hirose FH34SRJ p. 3 Mechanical Dimensions showing 1.00 mm low-profile housing height, back-flip actuator swing envelope, and dual-contact geometry.",
  caption: [Verification of `J301` (`FH34SRJ-10S-0.5SH(50)`) touch connector and Hirose mechanical outline.],
) <fig-ch5-j301-pair>

=== Stencil Paste Reduction DFM (`0.25 × 0.65 mm`) & `28–29 mm` 3D Enclosure Wrap Proof

#math_proof_box("FH34SRJ Stencil Area-Ratio Proof & V3.6b Enclosure 3D FPC Wrap Geometry")[
  1. *Hirose p. 4 Reduced Stencil Paste Aperture (`0.25 × 0.65 mm`, All Three Custom Footprints):*
     Standard `1:1` solder paste on `0.50 mm`-pitch `FH34SRJ` leads (`0.30 × 0.85 mm` copper pads, `0.20 mm` gap) risks solder bridging and flux wicking into the rear hinge of the back-flip actuator. Every custom footprint (`Hirose_FH34S-34S`, `Hirose_FH34SRJ-10S`, `Hirose_FH34SRJ-6S` in `libs/footprints/Peripherals.pretty/`) suppresses default pad paste and defines explicit rectangular `F.Paste` apertures of *`0.25 × 0.65 mm`* shifted `-0.10 mm` toward the outer lead toe (`Y = -1.35 mm` vs. copper `Y = -1.25 mm`):
     $ "Paste Area Ratio" = (0.25 times 0.65" mm"^2) / (0.30 times 0.85" mm"^2) = (0.1625" mm"^2) / (0.2550" mm"^2) = 63.7% $
     For a `0.10 mm` (`4 mil`) laser-cut stainless stencil, the IPC-7525 transfer area ratio is:
     $ "AR" = (L dot W) / (2 dot (L + W) dot t_"stencil") = (0.65 times 0.25) / (2 times (0.65 + 0.25) times 0.10) = 0.903 >> 0.66" (IPC-7525 minimum)" $
     This delivers clean paste release (`AR = 0.90`) while leaving `0.25 mm` inter-aperture web (`+25%` wider than `0.20 mm` copper gap) and zero solder wicking into the ZIF throat!
  2. *V3.6b CNC Enclosure `28–29 mm` Direct FPC Wrap Path (`mechanical/build_enclosure.py`, Part `30_display_fpcs`):*
     All three integral `0.18 mm`-thick polyimide tails exit the front laminated display bezel through the smooth *`R = 0.55 mm`* radiused midframe pass-through slot (`X in [-15.5, +31.5] mm`, `Y in [59.5, 63.5] mm`), slope cleanly across the `20b_rf_bezel_cap` ceiling bay, execute a `180°` U-bend around the PCB `+Y` edge (`Y = +77.0 mm`) at bend radius *`R = 1.90 mm >= 1.50 mm`* (exceeding polyimide dynamic bend-radius minimum!) inside the `>= 2.8 mm` open corridor of `20a_rf_crown_rear`, and seat directly into `J300`, `J301`, and `J302` (`Y_PCB = 4.8 mm` from top edge):
     - *`J300` (`34-pin` EPD, `17.5 mm` wide):* `27.68 mm` 3D centerline arc + `1.50 mm` ZIF insertion = *`29.18 mm`*
     - *`J301` (`10-pin` Touch, `5.5 mm` wide):* `27.08 mm` 3D centerline arc + `1.50 mm` ZIF insertion = *`28.58 mm`*
     - *`J302` (`6-pin` Frontlight, `3.5 mm` wide):* `26.68 mm` 3D centerline arc + `1.50 mm` ZIF insertion = *`28.18 mm`*
     Every connector lies inside the `28–29 mm` direct wrap envelope with `0.0000 mm³` mechanical interference verified across all 81 V3.6b enclosure solids and *zero* FFC extender boards required.
]

#testability_footprint_box(
  [
    Pin-1 solid silkscreen dots (`Ø0.30 mm` at `X = +8.25 / +2.25 / +1.25 mm`, `Y = -2.15 mm`) are explicitly drawn on `F.SilkS` for visual insertion keying. All HV and power pins (`J300.1, 2, 6, 21, 33, 34`; `J301.2, 8`; `J302.1–3`) fan out immediately to `TP300–TP309`.
  ],
  [
    Custom footprints in `libs/footprints/Peripherals.pretty/`: `J300` (`20.30 × 3.80 mm` body, `21.30 × 4.70 mm` courtyard), `J301` (`8.30 × 3.80 mm` body, `9.30 × 4.70 mm` courtyard), `J302` (`6.30 × 3.80 mm` body, `7.30 × 4.70 mm` courtyard); each includes two `0.40 × 0.80 mm` mechanical hold-down tabs (`F.Cu + F.Mask + F.Paste`) and `0.25 × 0.65 mm` reduced signal paste apertures.
  ],
  [
    Placed collinearly along the PCB `+Y` edge (`Y = 4.80 mm`) at `X = 38.5 mm` (`J300`), `54.5 mm` (`J301`), and `64.5 mm` (`J302`) with `>= 1.50 mm` actuator flip-clearance keep-out directly behind each back-flip latch and `0.40 mm` `EPD_HV` clearance around `J300` Pins `1–2` and `33–34` outside the `0.15 mm` pad-exit zone.
  ],
)

== Complete P13–P14 Bench Testability & Bring-Up Verification Matrix

All `17` test points across Sheets `P13` and `P14` (`TP300–TP309`, `TP316–TP318`, `TP324–TP327`) are implemented as *`in_bom = no`* bare `Ø1.0 mm` ENIG `PCB Copper Pad` structures (`MPN = TP_D1.0MM`, footprint `TestPoint:TestPoint_Pad_D1.0mm`)—zero BOM cost, zero assembly height interference against the display bezel, and complete electrical observability with dedicated local `GND` spring-clip returns (`TP317` on P13, `TP318` on P14).

#eng_table(
  columns: (0.55fr, 0.35fr, 1.15fr, 0.95fr, 1.95fr),
  align: (left, center, left, left, left),
  text-size: 7.4pt,
  inset: (x: 4.0pt, y: 3.0pt),
  caption: [Complete inventory of all `17` `PCB Copper Pad` bench test points (`in_bom=no`, `TP_D1.0MM`) across Sheets P13 and P14 with expected waveforms and probing cautions.],
  [*TP*], [*Pg*], [*Net Name*], [*Expected (Active)*], [*Bring-Up Verification Check & Probe Safety Note*],
  [`TP300`], [`P13`], [`EPD_VSH_VPOS`], [`+15.00 V ± 0.15 V`], [Verify step #3 (`~5.1 ms`) ramp & `|VPOS + VNEG| <= 50 mV`; `0 V` when idle],
  [`TP301`], [`P13`], [`EPD_VSL_VNEG`], [`-15.00 V ± 0.15 V`], [Verify step #1 (`~1.2 ms`) ramp first in sequence; `< 0.5 V` after shutdown],
  [`TP302`], [`P13`], [`EPD_VGH_VDDH`], [`+22.0 V ± 0.5 V`], [Verify step #4 (`~7.9 ms`) `CP1` ramp last; *10× probe only, HV `42.2 V` span*],
  [`TP303`], [`P13`], [`EPD_VGL_VEE`], [`-20.0 V ± 0.5 V`], [Verify step #2 (`~3.6 ms`) `CP2` ramp; confirm `VGH - VGL <= 45 V`],
  [`TP304`], [`P13`], [`EPD_VCOM`], [`-1.50 V` typ (`-5.11..0 V`)], [Program panel barcode value via `0x68` I2C; verify `±1.5%` DC accuracy],
  [`TP305`], [`P13`], [`+3V3_EPD`], [`+3.30 V ± 0.05 V`], [Internal `U300` `V3P3` switch output feeding `J300.6`; `0 V` when `PWRUP=0`],
  [`TP316`], [`P13`], [`+3V3_EPD_LOGIC`], [`+3.30 V` (`0 V` off)], [`U323` gated rail; verify `0.00 V` when `PERIPH_5V_EN=0` (`I_off` active!)],
  [`TP317`], [`P13`], [`GND`], [`0.00 V`], [Local P13 ground-spring reference adjacent to `U300`/`J300` HV cluster],
  [`TP324`], [`P13`], [`EPD_I2C_SCL`], [`3.3 V` (`400 kHz`)], [Verify `V_OL < 100 mV` (`<< 400 mV` `TPS651851` `V_IL`!) & `t_r < 300 ns`],
  [`TP325`], [`P13`], [`EPD_I2C_SDA`], [`3.3 V` (`400 kHz`)], [Verify `0x68` ACK LOW `< 100 mV` & `0.00 V` when `PERIPH_5V_EN=0`],
  [`TP326`], [`P13`], [`EPD_PWRGOOD`], [`3.30 V` (active-HIGH)], [Asserts HIGH once all `U300` HV rails exceed `90%` PG window],
  [`TP327`], [`P13`], [`EPD_INT_N`], [`3.30 V` idle / `0 V` IRQ], [Post-`Q306` isolated IRQ; verify `3.30 V` HIGH even when `U300` is OFF],
  [`TP306`], [`P14`], [`+3V3_TP`], [`+3.30 V` (`0 V` off)], [`U302` `VDDA_TP` rail (`TP_PWR_EN=1`); verify QOD bleed `< 10 mV` off],
  [`TP307`], [`P14`], [`VDD_TOUCH_1V8`], [`+1.80 V` (`0 V` off)], [`U303` `VDDD` rail; verify `<= 1.85 V` in touch deep-sleep (`R318` bleed)],
  [`TP308`], [`P14`], [`FL_COOL_P`], [`18–29 V` (`38 V` OVP)], [Cool 7-LED anode; verify `19–20 mA` across `R326` (`194–200 mV`) after curve-trace],
  [`TP309`], [`P14`], [`FL_WARM_P`], [`16–25 V` (`38 V` OVP)], [Warm 6-LED anode; verify `19–20 mA` across `R327` (`194–200 mV`) after curve-trace],
  [`TP318`], [`P14`], [`GND`], [`0.00 V`], [Local P14 ground-spring reference for touch/frontlight ripple probing],
) <tab-ch5-tp-matrix>

=== Recommended First-Article Bring-Up Sequence (Unloaded → Loaded)

1. *Unplugged Rail & Isolation Check (Zero FPCs Inserted):* Keep `PERIPH_5V_EN = 0` and `TP_PWR_EN = 0`. Confirm `TP316 = 0.00 V`, `TP306 = 0.00 V`, `TP307 = 0.00 V`, `TP324/TP325 = 0.00 V`, and `TP327 = +3.30 V` (proving `U301`, `U304`, `U325–U327`, `U305–U306`, and `Q306` completely block MCU back-powering).
2. *EPD PMIC & I2C Bring-Up:* Assert `PERIPH_5V_EN = 1` (`TP316 = 3.30 V`), probe `U300` at I2C `0x68` via `TP324/TP325` (`V_OL < 100 mV`), read `TMST_VALUE` (`TH300` room temp `~25 °C`), then strobe `WAKEUP = 1` and `PWRUP = 1`. Capture `TP301 → TP303 → TP300 → TP302` simultaneously on a 4-channel oscilloscope to verify strict `-15 V → -20 V → +15 V → +22 V` sequencing and `TP326 = 3.30 V` (`PWR_GOOD`).
3. *Sample-Receipt Hardware Gates (`X-N365-NTX-EPD-0`):* Prior to mating `J300–J302`: (a) inspect `J301` touch FPC width (`8-pin` `4.5 mm` vs. `10-pin` `5.5 mm`); (b) record panel `VCOM` voltage from the rear barcode label; (c) curve-trace Cool (`J302.1–2/5–6`) and Warm (`J302.3/4`) LED strings from `1 mA` upward to lock final `R326`/`R327` resistance values; and (d) verify `TT21100` `0x24` ACK on `I2C_SENS` with `TP_PWR_EN = 1`.
