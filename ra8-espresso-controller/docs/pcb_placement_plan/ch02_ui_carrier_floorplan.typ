// ============================================================================
// Chapter 2 — UI & Display Carrier Floorplan (105 x 70 mm, 4L SELV)
// ============================================================================

#import "template.typ": chapter-header, eng_table, callout, verdict_badge

#chapter-header(
  2,
  "UI & Display Carrier Floorplan (105 × 70 mm)",
  sheets: "sheet_02..sheet_06 · espresso_ui_rev1.kicad_pro · 4-Layer SELV",
  summary: [
    Zero-SDRAM 4-layer carrier housing `U1` (`R7KA8D2KFLCAC` `12×12 mm` `0.65 mm` BGA-289),
    `U2` (`ESP32-C6-WROOM-1-N8` aligned to the removable ASA/PETG `rear_rf_cap`), `ER-TFT070-6`
    50-pin RGB FPC + GT911 touch, TI `SLVS576B`-compliant `TPS65150RGER` triple bias, `TPS61169DCKR`
    CC backlight, and unified 34P `J5`. Zero overlap verified across `F.Cu` (`26` placed
    bounding entries) and `B.Cu` (`BT1` `CR2032`).
  ],
)

== 4-Layer Stackup & High-Speed / RF Routing Constraints

- *`F.Cu` (1 oz):* Primary component side, short BGA breakout, `90 Ω` USB-C diff pair (`USB_DP`/`DM`), `24-bit` RGB bus (`LCD_R/G/B`, `LCD_CLK`, `HSYNC`, `VSYNC`, `DE`), switching converter hot loops (`U9`, `U10`, `U11`).
- *`In1.Cu` (0.5 oz):* *Unbroken solid `GND` plane* everywhere except the full-stack `U2` RF antenna keepout (`X = 72..94 mm, Y = 0..8 mm`). Provides low-impedance return beneath every `LCD_*` and `USB_*` trace.
- *`In2.Cu` (0.5 oz):* Split power plane — `+3V3_MCU` island covering `U1`, `U2`, `J2`, `J4`, `J6`, `J7`; `+5V0_SELV` corridor from `J5` pins `1/2` to `U9`, `U10`, `U11`. No power plane inside the `U2` antenna keepout.
- *`B.Cu` (1 oz):* `U1` BGA decoupling array (`12× 220 nF` `VCL` + `8× 100 nF` `VCC`), `BT1` (`Keystone 1060` CR2032 holder at `(28.5, 35.0)` rotated `90°`), and orthogonal escape traces.

== BGA-289 (`0.65 mm` Pitch) Fanout & Decoupling Rules

For `U1` (`R7KA8D2KFLCAC`, `BGA289C65P17X17_1200X1200X138`, `12 × 12 mm`, `0.65 mm` ball pitch):
- Diagonal ball-to-ball pitch = `0.65 × √2 = 0.919 mm`.
- Use *`0.20 mm` drill / `0.40 mm` pad* dogbone vias via the custom `espresso_ui_rev1.kicad_dru` rule
  (`BGA289_U1_fanout` inside `U1_BGA_FANOUT` courtyard: `0.10 mm` track/clearance, `0.20/0.40 mm` via),
  matching JLCPCB 4L spec while keeping the global `Default` netclass at `0.15 mm` / `0.20/0.45 mm`.
- Alternatively, route outer 2 rows directly on `F.Cu` (`0.127 mm` track / `0.127 mm` clearance inside BGA courtyard) and drop inner balls straight through to `In1.Cu` (`GND`), `In2.Cu` (`+3V3_MCU`), and `B.Cu` decoupling caps.
- *`VLO -> L2 -> VCL` loop:* Place `L2` (`2.2 uH`, `0805`) and `C9` (`4.7 uF`) within `3.0 mm` of balls `A7/A8/B7/B8` on `F.Cu` west edge; route `MCU_SW` as a short wide copper pour (`≥ 0.5 mm`).
- *Bypass array (`B.Cu`):* Cluster `C15–C24, C101–C102` (`12× 220 nF` `MCU_VCORE`) directly beneath `VCL` balls and `C5–C7, C103–C107` (`8× 100 nF` `+3V3_MCU`) beneath `VCC` balls.

== `F.Cu` Major Component Placement (`105 × 70 mm`, Zero Overlap Verified)

#eng_table(
  columns: (14%, 23%, 14%, 9%, 15%, 25%),
  caption: "UI Carrier F.Cu Major Components (Exact KiCad 10 Courtyard Centers)",
  [RefDes], [Part / Footprint], [Center `(X, Y)`], [Rot], [Size `(W×H)`], [Datasheet Layout Rule & Companions],
  [`U1`], [`R7KA8D2KFLCAC` (`BGA-289`)], [`(52.5, 35.0)`], [`0°`], [`14.0 × 14.0`], [Centered; `B.Cu` decaps underneath; `C8` near `M16` `VBATT`; *`R8` (`2.2k 1%` `USBHS_RREF`) next to south ball `J15`*],
  [`L2`, `C9`], [`2.2uH` `0805` + `4.7uF`], [`(43.0, 32.0)`], [`0°`], [`3.5 × 1.7`], [`≤ 3 mm` from `U1` `VLO` (`A7/A8/B7/B8`)],
  [`U12`, `C27`, `C28`], [`AP2112K-1.8` (`SOT-23-5`)], [`(38.0, 26.0)`], [`0°`], [`4.1 × 3.4`], [Near `U1` `R2` (`VCC18_MIPI`); `C27/C28` tight on `VOUT`],
  [`Y2`, `C12`, `C13`], [`24 MHz 4P` (`3225`)], [`(46.0, 45.0)`], [`0°`], [`4.2 × 3.5`], [`≤ 5 mm` from `K16/K17`; `GND` guard ring, no traces beneath],
  [`Y1`, `C10`, `C11`], [`32.768 kHz` (`3215`)], [`(52.0, 45.5)`], [`0°`], [`4.0 × 2.3`], [`≤ 5 mm` from `L16/L17`; `GND` guard ring, away from `L1/L3/L4`],
  [`U2`], [`ESP32-C6-WROOM-1-N8`], [`(82.0, 13.5)`], [`0°`], [`19.5 × 26.0`], [Antenna at top `Y=0.5..7.5` (`rear_rf_cap`); *ALL 4 layers Cu-free*!],
  [`J6`, `R22`, `R23`], [`1×6` UART recovery hdr], [`(66.5, 14.0)`], [`0°`], [`3.5 × 16.2`], [Beside `U2` west edge; `R20–R21/R24/C30–C32` tucked at south edge],
  [`J5`], [`87832-3420` 34P Milli-Grid], [`(9.0, 29.0)`], [`90°`], [`8.5 × 37.7`], [Left edge aligned to `-X` trough; Pin 34 `SHIELD_DRAIN` left `NC`],
  [`L1`, `U9`], [`2.2uH` + `TPS563201DDCR`], [`(22.5, 14.0)` / `22.0`], [`0°`], [`8.4×7.8` / `4.1×3.4`], [TI `SLVSCO0`: `C2`/`C112` tight at `VIN/GND`; `C1` at `VBST`; `R1/R2` away from `SW`; `C3/C4/C26`],
  [`J3`, `D1`], [`USB4105` + `USBLC6-2SC6`], [`(5.5, 55.5)` / `(13.0, 55.5)`], [`90°`/`0°`], [`8.9×10.6` / `4.1×3.4`], [`D1 ≤ 3 mm` of `J3`; `90 Ω` diff pair to `U16/T16`; `R4–R7`, `C25` beside],
  [`J2`, `D4`], [`GT911 6P` + `USBLC6-2SC6`], [`(25.0, 64.0)` / `(25.0, 57.5)`], [`0°`], [`9.1×7.9` / `4.1×3.4`], [`D4` right behind `J2` pins; `R30–R32`, `C39` adjacent],
  [`J1`], [`ER-TFT070-6` 50P+MP FPC], [`(52.5, 64.0)`], [`0°`], [`32.1 × 8.4`], [Bottom-center; straight south `24-bit` RGB bus from `U1` (`±2 mm` match)],
  [`U10`, `L4`, `D6`], [`TPS65150RGER` (`SLVS576B`)], [`(76.5, 45.5)` / `39.0` / `(83.5, 39.0)`], [`0°`], [`5.3×5.3` / `4.6×4.5` / `7.0×3.5`], [Tight `L4–SW–D6–C40–PGND` loop; `C54` @ `SUP`; `C58` @ `VCOM`; `C59` @ `ADJ`; `C51` `FDLY→+5V0_SELV`; `D7–D9`, `C41–C42`, `C44–C50`, `C55–C57`, `R40–R47`, `R49` clustered around `U10`],
  [`U11`, `L3`, `D5`], [`TPS61169DCKR` (`172.9 mA`)], [`(76.5, 55.5)` / `(81.5, 55.5)` / `62.0`], [`0°`], [`2.9×2.2` / `4.6×4.5` / `7.0×3.5`], [Tight `L3–SW–D5–C53–GND` loop; `C52` @ `VIN`; `R38=1.18R` Kelvin to `GND`; `R39` `100k` PD],
  [`SW2`, `SW3`], [`TL3342` RESET / BOOT], [`(67.0, 35.0)` / `42.5`], [`0°`], [`8.5 × 6.0`], [East of `U1`; `R3/C14` & `R9` beside],
  [`J7`, `J4`], [`SCALE DNP` / `ARM SWD 10P`], [`(98.5, 29.0)` / `(98.0, 39.5)`], [`0°`], [`8.8×6.6` / `8.6×7.4`], [Right-middle accessible edge; `R56/R57` DNP beside `J7`],
  [`SW1`], [`EC11E15244G1` (Rev 1 DNP)], [`(95.5, 53.5)`], [`0°`], [`17.5 × 14.2`], [DNP on-board in Rev 1 clamshell (`40.5 mm` Y offset / `20 mm` height); use panel-mount lead; `R50–R55`/`C60–C62` west],
  [`TP1–TP7`], [`1.5 mm` SMD test pads], [Open `F.Cu` margins], [`0°`], [`1.2 × 0.9`], [`+5V0`, `+3V3`, `VBATT`, `GND`, `SWDIO`, `SWCLK`, `LCD_EXTCLK`],
)

*`B.Cu` Placement:* `BT1` (`Keystone 1060` CR2032, `17.0 × 32.9 mm`, rot `90°`, `5.50 mm` seated
height) centered at *`(28.5, 35.0)`* (`X = 20.0..37.0, Y = 18.55..51.45`), completely clear of
`U1` BGA decoupling courtyard (`X = 43.5..61.5`), `J5`/`J6`/`SW1` THT pins, `U2` RF keepout, and all
four M2.5 mounting holes (`In1.Cu` `GND` shields it from `F.Cu` `U9`/`U12`). *Note:* With
`UI_STANDOFF_H = 6.0 mm`, `BT1` leaves `0.50 mm` to the rear bulkhead — verify coin-cell bow on
physical sample (or bump standoff height to `7.5 mm` if needed). Place `D2` (`BAT54C`) on `F.Cu`
near `U1` `M16` or `B.Cu` beside `BT1` pad `1` (`+`).

#callout(title: "Mandatory Espressif RF Keepout — U2 (ESP32-C6-WROOM-1-N8)", kind: "critical")[
  Keep *ALL 4 copper layers (`F.Cu`, `In1.Cu`, `In2.Cu`, `B.Cu`)*, GND pours, power planes, vias,
  and traces strictly OUT of the antenna keepout rectangle `X = 72.0..94.0 mm, Y = 0.0..8.0 mm`
  (plus `≥ 2 mm` side clearance along the upper module tabs). Never place `BT1`, `L1`, `L3`, `L4`,
  or `J4` metallic headers inside or north of the PCB antenna.
]
