// ============================================================================
// Chapter 0 — System Overview, Stackups & Mechanical Envelopes
// ============================================================================

#import "template.typ": chapter-header, eng_table, callout, verdict_badge

#chapter-header(
  0,
  "System Overview, Stackups & Mechanical Envelopes",
  sheets: "mechanical/build_enclosure.py · specs/*.json · J5 ↔ J209 (34P)",
  summary: [
    Two physically separated PCBs connected by one keyed, shielded 34-pin Molex Milli-Grid
    harness (`87832-3420` ↔ `51110-3451`): a `130.0 × 68.0 mm` 2-layer 2 oz Cu HV mains board
    inside a UL 94 V-0 Hammond `1591DBK` cradle, and a `105.0 × 70.0 mm` 4-layer SELV UI carrier
    inside the 2-piece bolted `ER-TFT070-6` clamshell display head.
  ],
)

== Dual-Board Mechanical Envelopes & Verified Baselines

Both boards derive their outlines, mounting holes, connector exit edges, and keepout zones
directly from `mechanical/build_enclosure.py` (`mechanical/exports/build_metrics.json`,
`9/9` `gemcad_check_step` PASS, zero interference, `443.64 mm` installed height providing
`+13.56 mm` margin beneath standard `457.2 mm` US upper cabinets).

#eng_table(
  columns: (22%, 39%, 39%),
  caption: "Authoritative Board Stackups, Outlines & Mechanical Datums",
  [Parameter], [HV Mains & Sensor Board (`espresso_hv`)], [UI & Display Carrier (`espresso_ui_rev1`)],
  [Board Size], [`130.0 × 68.0 mm`, corner radius `3.0 mm`], [`105.0 × 70.0 mm`, corner radius `3.0 mm`],
  [Layer Count & Cu], [2-layer, *2 oz Cu (`70 µm`)* outer, `1.6 mm` FR-4 TG150/170], [4-layer (`JLC04161H-3313` or equiv.), `1 oz` outer / `0.5 oz` inner, `1.6 mm` FR-4],
  [Stackup Roles], [`F.Cu`: HV AC + SELV routing/components; `B.Cu`: HV power pours + isolated SELV `GND` pour], [`F.Cu`: Sig/Comp; `In1.Cu`: Solid `GND`; `In2.Cu`: `+3V3_MCU`/`+5V0_SELV`; `B.Cu`: Sig/BGA decaps/`BT1`],
  [Enclosure], [Hammond `1591DBK` (`UL 94 V-0` FRABS, `143.61 × 73.61 × 46.10 mm` int.)], [2-piece ASA/PETG clamshell (`38.0 mm` depth, `ER-TFT070-6` pocket `165.6 × 100.7 mm`)],
  [Mounting Holes], [4× M3 NPTH (`Ø3.2 mm` drill, `6.5 mm` keepout) at `(4, 4)`, `(126, 4)`, `(4, 64)`, `(126, 64)` (`122 × 60 mm` pitch)], [4× M2.5 NPTH (`Ø2.7 mm` drill, `6.0 mm` keepout) at `(4, 4)`, `(101, 4)`, `(4, 66)`, `(101, 66)` (`97 × 62 mm` pitch)],
  [Netlist Parts], [`93` total (`92` on-board + `1` off-board `SSR200`), `56` BOM lines], [`136` total (`133` fitted + `3` DNP: `J7`, `R56`, `R57`; `SW1` assembly DNP in Rev 1 clamshell), `74` BOM lines],
  [ERC & Pad Parity], [`0` errors, `0` warnings (`single_global_label` active), `100%` pad match], [`0` errors, `0` warnings, `0` exclusions, `100%` pad match],
  [Inter-Board Mate], [`J209` (`87832-3420` 34P, Pin 34 `SHIELD_DRAIN` = `GND`)], [`J5` (`87832-3420` 34P, Pin 34 `SHIELD_DRAIN` = `NC`)],
)

#callout(title: "Mechanical Offset Note — UI Carrier vs. Rear Clamshell Side Walls", kind: "warn")[
  The UI PCB (`105.0 mm` wide) sits centered inside the `182.0 mm` wide rear cover electronics
  cavity, leaving *`38.5 mm`* between each PCB side edge and the enclosure inner wall:
  - *USB-C DFU (`J3`)* sits at the PCB left edge (`X = 5.5 mm`, `Y = 55.5 mm`) and routes to the
    left-side stepped shroud (`X_local = -94 mm`, `Y_local = -14 mm`) via a short internal USB-C
    service pigtail (or bench-access panel opening with rear cover removed).
  - *EC11 Rotary Encoder (`SW1`)* sits at `(95.5, 53.5)` (`Y_local = -18.5 mm`), which is
    `40.5 mm` below the right side-wall `Ø7.2 mm` bore (`Y_local = +22.0 mm`, `Z_w = +25 mm`),
    and the `20.0 mm` vertical shaft exceeds the `18.8 mm` LCD clearance. For the Rev 1 clamshell,
    leave on-board `SW1` *DNP* and wire a panel-mount `EC11E15244G1` via a short 5-wire twisted lead.
  - *ESP32-C6 Antenna (`U2`)* sits at upper-right (`X = 82.0 mm`, `Y = 13.5 mm`) aligning directly
    behind the removable ASA/PETG `rear_rf_cap` window (`38 × 22 mm` aperture at `X_local = +26.0`,
    `Y_local = +26.5 mm` in the upper-right quadrant of `display_rear_cover`).
]

== Cross-Board Harness Contract (`J5` ↔ `J209`, 34/34 Verified)

All 34 pins of the keyed, shielded `2.0 mm` Molex Milli-Grid interconnect (`87832-3420` header,
mating `51110-3451` crimp housing + braided drain sleeve) carry strictly *SELV signals (`≤ 5 V`)*
with dedicated ground returns flanking high-`di/dt` actuator and analog ADC groups. Zero mains
voltages enter the harness. Pin 34 (`SHIELD_DRAIN`) terminates to SELV `GND` *at the HV board end
(`J209`) only* to avoid ground-loop currents along the braided shield; pins 32–33 are spare NC.

#eng_table(
  columns: (12%, 22%, 26%, 12%, 28%),
  caption: "Key Functional Groups in the 34P Inter-Board Harness (J5 ↔ J209)",
  [Pins], [Group], [Signals], [Shield/Ret], [Layout Rule],
  [1–2, 3–4], [`+5V0_SELV` Power], [`+5V0_SELV` (×2), `GND` (×2)], [Paired], [Wide `0.8 mm` HV / `0.5 mm` UI entry traces to `C200`/`C2`],
  [5–6], [`+3V3_MCU` Return], [`+3V3_MCU`, `GND` (return for `3V3`)], [Paired], [Logic reference for `U203`/`U204`/`U205` & switches],
  [7–10], [Safety Interlock], [`POEG_HV_FAULT_N`, `WDT_HEARTBEAT_OUT`, `HV_EN_SENSE_IN`], [Pin 9 `GND`], [Keep away from `SW_BREW` & relay coil transients],
  [11–18], [AC Sync & Actuators], [`AC_ZEROCROSS_IRQ`, `BOILER_SSR_CTRL`, `SAFETY_RELAY_EN`, `PUMP_TRIAC_CTRL`, `SOLENOID_TRIAC_CTRL`, `BLDC_PWM_OUT`, `BLDC_TACH_IN`], [Pin 16 `GND`], [Low-side `3.3 V` logic only (`Default` netclass!)],
  [19–22], [Analog Sensors], [`VREF_5V_DIV_ADC`, `PRESSURE_ADC_IN`, `BOARD_NTC_ADC`], [Pin 19 `GND`], [Guard away from `BLDC_PWM` & SPI clock edges],
  [23–28], [PT1000 SPI], [`RTD_SPI_MISO`, `RTD_SPI_SCK`, `RTD_SPI_MOSI`, `RTD_SPI_CS_N`, `RTD_DRDY_N`], [Pin 23 `GND`], [Route bundled; short direct return on `In1.Cu`],
  [29–34], [Switches / Shield], [`SW_BREW_N`, `SW_STEAM_N`, `SW_POWER_N`, `SPARE_1/2` (NC), `SHIELD_DRAIN`], [Pin 34 @ HV], [Pin 34 tied to `GND` at `J209` only; `NC` at `J5`],
)

== Coordinate Convention

Both PCB placement tables use *top-down KiCad 10 PCB Editor coordinates* in millimeters with
origin `(0.0, 0.0)` at the *top-left corner* of the board outline (`+X` right, `+Y` down).
All component centers `(CX, CY)` and courtyard dimensions `(W, H)` are verified directly against
KiCad 10 `.kicad_mod` library definitions with zero out-of-bounds parts and zero overlaps.
