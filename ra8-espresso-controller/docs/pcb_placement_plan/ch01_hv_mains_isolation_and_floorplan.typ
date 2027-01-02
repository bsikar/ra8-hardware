// ============================================================================
// Chapter 1 — HV Mains & Sensor Board Floorplan (130 x 68 mm, 2L 2oz Cu)
// ============================================================================

#import "template.typ": chapter-header, eng_table, callout, verdict_badge

#chapter-header(
  1,
  "HV Mains & Sensor Board Floorplan (130 × 68 mm)",
  sheets: "hv_01..hv_05 · espresso_hv.kicad_pro/.kicad_dru · Hammond 1591DBK",
  summary: [
    Single reinforced IEC 60335-2-15 PD3 / FR-4 Group IIIa barrier separating `120 VAC / 15 A`
    mains switching (left/upper-center) from `≤ 5 V` SELV safety interlock, precision RTD/pressure
    sensing, and the 34P harness (right/bottom strip). Mathematically verified: `0` courtyard
    overlaps, `K200` oriented `270°` (HV left / SELV right), and all 13 critical HV↔SELV pad pairs
    at `8.89–32.65 mm` edge-to-edge clearance (`≥ 6.0 mm` clr / `≥ 8.0 mm` creepage).
  ],
)

== IEC 60335-2-15 PD3 Isolation Barrier & `.kicad_dru` Rules

#eng_table(
  columns: (27%, 17%, 22%, 34%),
  caption: "Mandatory Mains-to-SELV Isolation Rules (2-Layer 2 oz Cu FR-4, 4.0 kVAC Reinforced)",
  [Constraint], [Standard Min], [Rev 2.0 Target], [Enforcement in KiCad 10],
  [Creepage (HV ↔ SELV)], [`≥ 8.0 mm`], [`≥ 8.89 mm` min / `≥ 10.16 mm` optos], [Wide-lead `DIP-6_W10.16mm` + milled slots],
  [Clearance (HV ↔ SELV)], [`≥ 6.0 mm`], [`≥ 6.0 mm` custom `.kicad_dru`], [`espresso_hv.kicad_dru`: `HV_MAINS_AC` ↔ non-HV],
  [Milled Isolation Slot], [`≥ 2.0 mm`], [`2.4 mm` wide `Edge.Cuts` cutouts], [Non-plated routed slots `S1`, `S1b`, `S2`],
  [HV ↔ `PE_EARTH`], [`≥ 3.0 mm`], [`≥ 3.0 mm` custom `.kicad_dru`], [Basic insulation rule in `espresso_hv.kicad_dru`],
  [Mains L ↔ N (coated outer)], [`≥ 2.5 mm`], [`≥ 2.5 mm` rule (pad pitch excep.)], [Intra-package exception `≥ 1.2 mm` for `MKDS-3` / `TO-220` / `DIP-6`],
  [15 A Heater Copper Width], [`IPC-2152 @ 2 oz`], [`≥ 4.5 mm` on *both* `F.Cu` & `B.Cu`], [`~5.6 °C` rise stitched (`~17.5 °C` single-layer!)],
  [General `HV_MAINS_AC` Width], [`≥ 2.0 mm`], [`2.5 mm` width / `2.0 mm` intra-HV clr], [`*AC_LINE*`, `*AC_NEUTRAL*`, `*AC_HEATER*`, `*AC_PUMP*`, `*AC_SOL*`, `*ZC_LED*`, `*TRIAC_PUMP_*`, `*TRIAC_SOL_*`, `*SNUB_*`],
  [SELV Control Isolation], [Stay `Default`], [`0.25 mm` trace / `0.25 mm` clr], [`PUMP_TRIAC_CTRL`, `SOLENOID_TRIAC_CTRL`, `AC_ZEROCROSS_IRQ` verified NOT in `HV_MAINS_AC`],
)

=== Inverted-L Barrier Geometry & 5 Barrier-Crossing Components

Only *five certified barrier-crossing components* bridge the reinforced HV ↔ SELV boundary.
No copper tracks, pours, vias, silkscreen bridges, or metal mounting screws cross this boundary.
`K200` uses *`270°` CCW* rotation in KiCad 10 Y-down coords (`(x', y') = (-y, x)`), placing
HV contacts `13/14` on the LEFT (`X=68.5/73.5`) and SELV coil `A1/A2` on the RIGHT (`X=93.5`).

#eng_table(
  columns: (9%, 26%, 13%, 7%, 15%, 30%),
  caption: "Barrier-Crossing Components (Exact KiCad 10 Courtyard Centers, Zero Overlap Verified)",
  [RefDes], [Part / Footprint], [Center `(X, Y)`], [Rot], [Courtyard `(W×H)`], [HV vs. SELV Pin Orientation],
  [`PS200`], [`RAC15-05SK`\ `RECOM_RAC15-05SK`], [`(80.5, 16.0)`], [`0°`], [`53.0 × 27.9`], [AC `1/2` @ `X=57.6` (HV) · SELV `4/5` @ `X=103.4` (`45.7 mm` span)],
  [`K200`], [`G2RL-1A-E DC5`\ `Relay_SPST_Omron_`\ `G2RL-1A-E`], [`(81.0, 38.0)`], [`270°`], [`29.4 × 13.1`], [HV `13/14` left (`X=73.5/68.5`) · SELV coil `A1/A2` right (`X=93.5`, `20.0 mm` min c-c / `18.0 mm` edge)],
  [`U200`], [`H11AA1TVM`\ `DIP-6_W10.16mm`], [`(82.0, 53.0)`], [`0°`], [`12.3 × 8.1`], [AC `1/2` left (`X=76.9`) · SELV `4/5` right (`X=87.1`, `10.16 mm` pitch)],
  [`U201`], [`MOC3052TVM` (Pump)\ `DIP-6_W10.16mm`], [`(64.0, 52.0)`], [`90°`], [`8.1 × 12.3`], [HV `4/6` north (`Y=46.9`) · SELV `1/2` south (`Y=57.1`, `10.16 mm` pitch)],
  [`U202`], [`MOC3063TVM` (Sol.)\ `DIP-6_W10.16mm`], [`(53.0, 52.0)`], [`90°`], [`8.1 × 12.3`], [HV `4/6` north (`Y=46.9`) · SELV `1/2` south (`Y=57.1`, `10.16 mm` pitch)],
)

*Verified Critical HV ↔ SELV Edge-to-Edge Pad Clearances:*
- `C203.2` ↔ `U202.1`: `12.02 mm` · `RV201.1` ↔ `U202.1`: `9.24 mm` · `RV201.2` ↔ `U202.1`: `10.74 mm`
- `U200.3 (HV)` ↔ `U201.3 (SELV)`: `8.89 mm` · `U200.3 (HV)` ↔ `J209.1 (SELV)`: `10.13 mm`
- `Q200.2 (HV)` ↔ `K200.A1 (SELV)`: `31.36 mm` · `U201.4 (HV)` ↔ `U200.4 (SELV)`: `20.68 mm`

*Milled `Edge.Cuts` Isolation Slots (`2.4 mm` wide, rounded `R=1.2 mm` ends):*
- *Vertical Slot S1 (`X = 82.0 mm`):* Runs `Y = 47.5..58.5 mm` directly beneath `U200` (`H11AA1TVM`).
- *Vertical Slot S1b (`X = 82.0 mm`):* Runs `Y = 33.0..43.0 mm` directly beneath `K200`, keeping a `4.5 mm` structural FR-4 web (`Y = 43.0..47.5 mm`) and `9.5 mm` bottom margin (`Y = 58.5..68.0 mm`).
- *Horizontal Slot S2 (`Y = 52.0 mm`):* Runs `X = 49.0..69.0 mm` directly beneath `U201`/`U202`, leaving `11.8 mm` solid FR-4 bridge to `S1` (`X = 69.0..80.8 mm`) and `8.5–8.8 mm` clearance to `C203.2`/`RV201`.

== HV Zone Placement (`120 VAC` Mains Side — Zero SELV Copper)

#eng_table(
  columns: (13%, 22%, 14%, 8%, 16%, 27%),
  caption: "HV Mains Zone Major Components (Zero Overlap Verified, Inside 130 × 68 mm)",
  [RefDes], [Value / Package], [Center `(X, Y)`], [Rot], [Size `(W×H)`], [Placement & Layout Note],
  [`J200`], [`MKDS-3-3` `AC_INLET_120V`], [`(17.0, 8.0)`], [`0°`], [`16.2 × 12.2`], [Top-left mains inlet; wire-dressed to `-38 mm` `1591DBK` notch (`10 mm` X offset)],
  [`J210`], [`Keystone 1287` PE spade], [`(30.5, 6.0)`], [`0°`], [`9.0 × 5.6`], [`.250"` PE quick-fit right beside `J200.3` (`PE_EARTH`)],
  [`J211`], [`MKDS-3-3` `BOILER_SSR_TERM`], [`(44.0, 8.0)`], [`0°`], [`16.2 × 12.2`], [Carries `AC_HEATER_SAFE`, `AC_HEATER_OUT`, `AC_NEUTRAL`],
  [`F200`], [`0326015.MXP` / `122` BeCu clip], [`(24.0, 20.0)`], [`0°`], [`38.2 × 8.4`], [`15 A` 3AB HRC in `30 A` clip; `≥4.5 mm` pours on *both* `F.Cu`/`B.Cu`],
  [`F201`], [`02183.15MXP` / `3517` clip], [`(17.5, 28.5)`], [`0°`], [`26.3 × 6.9`], [`3.15 A T` dedicated PSU fuse feeding `PS200.2`],
  [`RV200`], [`V150LA20AP` D14 MOV], [`(41.0, 28.5)`], [`0°`], [`15.0 × 5.4`], [Post-`F200` line-to-neutral surge clamp],
  [`R200`, `R201`], [`33k 1W PR01` droppers], [`(11.5, 34.5)` / `39.2`], [`0°`], [`18.1 × 4.1`], [Zero-cross AC sense; `≥1.5 mm` air gap for heat],
  [`R206`, `R203`], [`390R` (Sol.) / `470R` (Pump) `PR01`], [`(31.0, 34.5)` / `39.2`], [`0°`], [`18.1 × 4.1`], [Pulse-proof gate R aligned to `Q201`/`Q200`],
  [`Q201`, `Q200`], [`BTA08-600SW` / `BTA16-600BW`], [`(49.5, 38.0)` / `(60.5, 38.0)`], [`0°`], [`10.5 × 4.9`], [Solenoid north of `U202`; Pump north of `U201` (non-crossing!)],
  [`R207`, `C204`], [`47R 1W` + `100nF X2` (Sol.)], [`(11.5, 44.0)` / `49.0`], [`0°`], [`18.1×4.1` / `18.5×5.5`], [Solenoid RC snubber (west of `U202`, `> 28 mm` clear)],
  [`R204`, `C203`], [`47R 1W` + `100nF X2` (Pump)], [`(31.5, 44.0)` / `49.0`], [`0°`], [`18.1×4.1` / `18.5×5.5`], [Pump RC snubber (`12.02 mm` to `U202.1`, `8.8 mm` to `S2`)],
  [`RV202`, `RV201`], [`V150LA20AP` load-side MOVs], [`(10.5, 59.5)` / `(39.2, 59.5)`], [`90°`], [`5.4 × 15.0`], [Exact `15.0 mm` H (`1.0 mm` bottom margin); `9.24 mm` to `U202.1`],
  [`J203`, `J202`], [`MKDS-3-2` Sol. / Pump out], [`(19.0, 60.5)` / `(30.5, 60.5)`], [`0°`], [`11.2 × 12.2`], [Solenoid left, Pump right (`1.4 mm` bottom margin)],
)

*Off-board part:* `SSR200` (`Omron G3NA-220B-UTU`, `Espresso_HV:Omron_G3NA_OffBoard_Chassis`)
mounts externally on the `6.5 mm` CNC `6061-T6` aluminum heat spreader (`assembly3_ssr_spreader`),
wired to `J201` (coil control) and `J211` (`AC_HEATER_SAFE`, `AC_HEATER_OUT`, `AC_NEUTRAL`).

== SELV Zone Placement (`≤ 5 V` Logic, Interlock, Sensors & 34P Harness)

#eng_table(
  columns: (14%, 22%, 14%, 8%, 15%, 27%),
  caption: "SELV Zone Major Components & Clustered Passives (Zero Overlap Verified)",
  [RefDes], [Value / Package], [Center `(X, Y)`], [Rot], [Size `(W×H)`], [Placement & Companion Passives],
  [`C200`, `C201`], [`100uF 16V` + `100nF 25V`], [`(112.5, 7.0)`], [`0°`], [`9.6 × 7.1`], [Right at `PS200` pins `4/5` (`+5V0_SELV` bulk/HF)],
  [`U203`, `C205`, `R211`], [`TPS3823-33DBVR` (`SOT-23-5`)], [`(112.5, 13.5)`], [`0°`], [`4.1 × 3.4`], [External WDT; `C205` within `2 mm` of `VDD`],
  [`U205`, `C215`, `R236`], [`SN74LVC1G74DCUR` (`VSSOP-8`)], [`(112.5, 17.5)`], [`0°`], [`4.6 × 2.5`], [Fault latch; dedicated `C215` right at pin 8 `VCC`],
  [`Q206`, `Q207`], [`SI2305CDS` / `SI2302CDS`], [`(112.5, 21.5)` / `25.5`], [`0°`], [`3.9 × 3.4`], [`+5V0_HV_EN` P-MOS switch + `C206`, `R209–R210`, `R217–R218`],
  [`J201`], [`PT-1.5-2` `SSR_CTRL_TERM`], [`(123.0, 15.5)`], [`90°`], [`10.0 × 11.0`], [Right edge; pair w/ `Q203`, `R213`, `R214` nearby],
  [`J204`], [`JST XH 4P` `BLDC_24V_HDR`], [`(122.0, 28.0)`], [`0°`], [`13.4 × 6.8`], [Right edge; pair w/ `Q208`, `R219`, `R220`, `R237`],
  [`Q202`, `D200`, `R212`], [`SI2302CDS` + `SS14` flyback], [`(100.5, 38.0)`], [`0°`], [`9.0 × 8.0`], [Clear of `K200` (`95.7`) & `U204` (`105.9`)!],
  [`U204`, `C207`, `C216`], [`MAX31865ATP+` (`TQFN-20`)], [`(109.0, 39.0)`], [`0°`], [`6.2 × 6.2`], [EP soldered to GND w/ 4 vias; `C207`/`C216` on `VDD`/`DVDD`; Kelvin `R221` + `C214` to `J205`],
  [`J205`], [`PT-1.5-2` `PT1000_M4_RTD`], [`(123.0, 38.5)`], [`90°`], [`10.0 × 11.0`], [Right edge beside `U204` (short symmetric RTD pair)],
  [`J206`], [`JST XH 3P` `PRESSURE_0_16BAR`], [`(122.0, 49.0)`], [`0°`], [`10.9 × 6.8`], [Pair w/ `R222–R226`, `D201` (`BAV99`), `C208–C209`, `TH200`/`R235`/`C210`],
  [`J207`], [`JST XH 4P` `E24_SWITCHES_4P`], [`(102.0, 49.0)`], [`0°`], [`13.4 × 6.8`], [`D202–D204` (`PESD3V3S1BA`) placed *first* at connector pins; `R227–R232`/`C211–C213` behind],
  [`R202`, `C202`], [`33.0k` + `1nF C0G` ZC pull-up], [`(92.0, 53.0)`], [`0°`], [`~6 × 4`], [Immediately east of `U200` pins `4/5`],
  [`Q204`, `R205`, `R215`], [`SI2302CDS` Pump LED driver], [`(64.0, 63.0)`], [`0°`], [`9.0 × 6.0`], [Directly south of `U201` SELV pins `1/2` (below slot S2)],
  [`Q205`, `R208`, `R216`], [`SI2302CDS` Sol. LED driver], [`(53.0, 63.0)`], [`0°`], [`9.0 × 6.0`], [Directly south of `U202` SELV pins `1/2` (below slot S2)],
  [`J209`], [`87832-3420` 34P Milli-Grid], [`(103.5, 62.5)`], [`0°`], [`37.7 × 8.5`], [Bottom-right (`X=84.7..122.4`, clear of `M3_BR`); aligns `+38 mm` `1591DBK` notch; Pin 34 -> GND],
)

*Thermal & Standoff Note:* Place `TH200` (`NCP18XH103F03RB`) near `J206` (`X≈115, Y≈51`) away from
`PS200`, `K200`, and `PR01` heat. Use `6.0 mm` M3 brass standoffs (bonded/mounted to internal
`1591DBK` floor — confirm physical boss spacing against `1591DBK` sample before drilling cradle).

*SELV `GND` Copper Pour (`B.Cu`):* Pour solid `GND` ONLY inside `X ≥ 85.5 mm` full height plus
`X = 48.0..85.5 mm, Y ≥ 56.5 mm` (`7.5 mm` clear of `RV201`!). Enforce `≥ 6.0 mm` clearance from
all HV copper and `≥ 3.0 mm` from slots `S1`/`S1b`/`S2`.
