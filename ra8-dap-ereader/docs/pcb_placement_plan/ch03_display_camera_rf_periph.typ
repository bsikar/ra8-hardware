#import "template.typ": chapter_header, eng_table, verdict_badge, col-navy, col-slate, col-muted, col-rule, col-bg, col-warn-bg, col-warn-bd, col-warn-fg, col-info-bg, col-info-bd, col-info-fg, col-fail-bg, col-fail-bd, col-fail-fg

// --- Chapter-Local Helpers (Standard Typst + Imported Palette Only) ---
#let _callout(title, kind: "info", body) = {
  let (bg, bd, fg) = if kind == "fail" {
    (col-fail-bg, col-fail-bd, col-fail-fg)
  } else if kind == "warn" {
    (col-warn-bg, col-warn-bd, col-warn-fg)
  } else {
    (col-info-bg, col-info-bd, col-info-fg)
  }
  block(
    width: 100%,
    breakable: true,
    above: 0.65em,
    below: 0.75em,
    fill: bg,
    stroke: (left: 2.2pt + fg, top: 0.45pt + bd, right: 0.45pt + bd, bottom: 0.45pt + bd),
    radius: (right: 2pt),
    inset: (left: 9pt, right: 9pt, top: 6.5pt, bottom: 6.5pt),
    {
      block(below: 0.30em, sticky: true,
        text(size: 8.3pt, weight: "bold", fill: fg, tracking: 0.04em)[#upper(title)]
      )
      set text(size: 8.7pt, fill: col-navy)
      set par(leading: 0.52em)
      body
    },
  )
}

#let _fig_single(path, tag, caption, max_height: 3.0in) = {
  figure(
    kind: image,
    caption: caption,
    block(
      width: 100%,
      fill: white,
      stroke: 0.55pt + col-rule,
      radius: 2pt,
      clip: true,
      {
        block(
          width: 100%,
          fill: col-bg,
          stroke: (bottom: 0.4pt + col-rule),
          inset: (x: 7pt, y: 3.5pt),
          align(left, text(size: 7.1pt, weight: "bold", fill: col-slate, tracking: 0.06em)[#upper(tag)]),
        )
        block(
          width: 100%,
          inset: 5pt,
          align(center + horizon, image(path, width: 100%, height: max_height, fit: "contain")),
        )
      },
    ),
  )
}

#let _fig_pair(path1, tag1, sub1, path2, tag2, sub2, caption, max_height: 2.25in) = {
  let card(p, t, s) = block(
    width: 100%,
    {
      block(
        width: 100%,
        fill: white,
        stroke: 0.55pt + col-rule,
        radius: 2pt,
        clip: true,
        {
          block(
            width: 100%,
            fill: col-bg,
            stroke: (bottom: 0.4pt + col-rule),
            inset: (x: 6pt, y: 3pt),
            align(left, text(size: 6.9pt, weight: "bold", fill: col-slate, tracking: 0.05em)[#upper(t)]),
          )
          block(
            width: 100%,
            inset: 4pt,
            align(center + horizon, image(p, width: 100%, height: max_height, fit: "contain")),
          )
        },
      )
      v(2.5pt)
      align(center, text(size: 7.7pt, fill: col-muted, style: "italic")[#s])
    },
  )
  figure(
    kind: image,
    caption: caption,
    grid(
      columns: (1fr, 1fr),
      column-gutter: 8pt,
      align: top,
      card(path1, tag1, sub1),
      card(path2, tag2, sub2),
    ),
  )
}

#chapter_header(
  3,
  "Display PMIC, Frontlight, RF Radios, Camera & Sensors",
  sheets: "P13 (display_epd), P14 (display_touch_frontlight), P15 (radio_esp32), P16 (camera), P17 (user_controls), P18 (orientation_sensor), plus Top-Right RF Crown (U405, P19) · Zones Z1_TOP_RF_DISP & Z2_LEFT_IO",
  summary: [
    Datasheet-backed PCB placement, copper keepouts, land patterns, thermal/creepage boundaries, and manual-routing constraints for *Zone 1* (`Z1_TOP_RF_DISP`: `216` placed components — `216` on `F.Cu`, `0` on `B.Cu`, `26/26` test points on `F.Cu`) and *Zone 2* (`Z2_LEFT_IO`: `95` placed components — `80` on `F.Cu`, `15` on `B.Cu`, `10/10` test points on `F.Cu`), alongside top-right Bluetooth RF coexistence anchor `U405` (`FSC-BT1058`, grouped under `Z5_AUDIO_DIG_DAC`). Every `(X, Y, rot, side)` coordinate is taken verbatim from V2 `placement_spec.json` (`112.0 × 154.0 × 1.60 mm`, JLCPCB `JLC08161H-3313` 8-layer ENIG POFV; `0` courtyard overlaps, `0` cross-side THT/via pad hits, `0` RF keepout violations, and `0` `B.Cu` display-side height violations).
  ],
) <ch03-display-camera-rf-periph>

== Zone 1 & Zone 2 Floorplan Architecture

The northern crown and western perimeter of the `112.0 × 154.0 mm` PCB (KiCad origin `(0, 0)` at top-left, `+X` right, `+Y` down; `F.Cu` facing `-Z` rear chassis, `B.Cu` facing `+Z` `VD1405-FOH` / `ED060KHE` E-Ink panel) concentrate the platform's most sensitive electromagnetic, high-voltage, optical, and mechanical boundaries:

- *Top-Left & Top-Right Dielectric RF Crown (`Y = 1.0–35.3 mm`):* `U309` (`ESP32-C6-WROOM-1-N8`, top-left at `(17.50, 14.50)`) and `U405` (`FSC-BT1058`, top-right at `(93.00, 20.80)`) sit at opposite ends of the V2.5/V3.6b non-metallic radome (`Y_cad >= 63.5 mm`) with `75.76 mm` center-to-center spacing (`53.90 mm` keepout-to-keepout gap) and dedicated all-8-layer copper keepouts (`U309_ESP32_C6_ANT` and `U405_FSC_BT1058_ANT`).
- *North-Center Direct-Drive EPD, Touch & Frontlight Bay (`X = 27.8–77.1 mm`, `Y = 2.4–48.7 mm`):* All three Hirose `FH34SRJ` ZIF receptacles (`J300`, `J301`, `J302`) align cleanly along `Y = 4.80 mm` so the integral display, touch, and frontlight FPCs wrap directly around the board top edge with zero extender cables. Directly behind `J300` sit `U300` (`TPS651851RSLR` EPD PMIC with its non-GND `-16 V` `VN_N16V` exposed pad), `L300`/`L301` (`SRN4018`), `I_off` shifters `U325–U327`, live `PCA9306` isolators `U301`/`U304`/`U328`, and the dual `TPS61165` frontlight boosts `U307`/`U308` + `L302`/`L303`.
- *North-West Rear Camera & Flash Bay (`X = 15.0–48.6 mm`, `Y = 32.2–47.2 mm`):* Vertical 15-pin MIPI CSI-2 receptacle `J304` (`(26.00, 44.00)`), rear flash LED `D306` (`(30.50, 35.00)` locked beneath the rear optical diffuser), synchronous flash boost `U319` + `L304`, and camera power/sequencing ICs `U317`/`U318`.
- *Western Edge I/O, Controls & Display-Side Sensors (`Zone 2`):* Side tactile switches `SW300–SW305` flush along `X = 2.25 mm` paired with inline `B.Cu` `ESD441DPYR` clamps (`D307–D311, D313` at `X = 5.80 mm`, completely clear of relocated `R250` THT pads), `U320` (`LIS2DTW12TR`) in a rigid low-stress interior pocket (`(16.00, 88.00)` `F.Cu`), `U322` (`DRV5032FADBZR` Hall cover sensor) + `D312` on `B.Cu` at `(4.50, 72.00)` outboard of the `VD1405-FOH` display outline (`X_min = 5.10 mm`) and far from all power inductors, and `U321` (`OPT4001DTSR` ambient light sensor) on `B.Cu` at `(75.00, 8.00)` facing the front bezel glass with a `> 16.7 mm` unobstructed `B.Cu` optical ring. (Zone 2 also houses the `J100` `DM3AT-SF-PEJM5` microSD socket and `U102–U107`/`D100–D106` chain at `(10.50, 58.00)`, whose dedicated placement rules are detailed in Chapter 1.)

#_fig_single(
  "assets/diagrams/zone1_top_rf_disp.png",
  "Zone 1 Floorplan — Top RF Crown, Direct-Drive EPD, Frontlight & Camera (F.Cu)",
  [Zone 1 (`Z1_TOP_RF_DISP`, `216` parts) and top-right RF anchor `U405` (`FSC-BT1058`) rendered from `placement_spec.json`. Hatched red rectangles mark the all-8-layer RF antenna keepouts (`U309_ESP32_C6_ANT` and `U405_FSC_BT1058_ANT`); gold border highlights `U300` (`TPS651851RSLR`) whose exposed thermal pad ties to `VN_N16V` (`-16 V`), never `GND`.],
  max_height: 3.10in,
) <fig-ch03-zone1>

#_fig_single(
  "assets/diagrams/zone2_left_io.png",
  "Zone 2 Floorplan — Left-Edge Tactile Switches, Sensors & microSD Corridor (F.Cu)",
  [Zone 2 (`Z2_LEFT_IO`, `95` parts) rendered from `placement_spec.json`, showing flush edge-mounted `EVQP7A01P` switches (`SW300–SW304`; `SW305` sits further south at `Y = 138.50 mm`), interior `U320` (`LIS2DTW12TR` IMU), and the adjacent `J100` microSD bay. Inline `ESD441DPYR` clamps (`D307–D313`), Hall sensor `U322` `(4.50, 72.00)`, and front-bezel ALS `U321` `(75.00, 8.00)` reside on `B.Cu` (`<= 1.10 mm` height ceiling).],
  max_height: 2.55in,
) <fig-ch03-zone2>

== Direct-Drive EPD PMIC, Level Shifters, `PCA9306` Isolators & `FH34SRJ` FPCs

=== `U300` (`TPS651851RSLR`) High-Voltage EPD PMIC

`U300` (`TPS651851RSLR`, TI `SLVSAQ8G`, `RSL0048G` 48-pin VQFN `6.0 × 6.0 × 1.0 mm` max, `0.40 mm` pitch) is placed on `F.Cu` at `(42.50, 16.50)` (`rot = 0°`), `12.36 mm` center-to-center directly south of `J300` (`(38.50, 4.80)`). It generates the `+16 V` boost (`VB_16V`), `-16 V` inverting buck-boost (`VN_N16V`), `±15 V` source rails (`EPD_VSH_VPOS`/`EPD_VSL_VNEG`), `+22 V` / `-20 V` gate charge pumps (`EPD_VGH_VDDH`/`EPD_VGL_VEE`), and calibrated `VCOM` backplane electrode.

#_callout("CRITICAL TRAP — Non-GND Exposed Thermal Pad on U300 (TPS651851RSLR)", kind: "fail")[
  *`U300` Pad 49 (Exposed Thermal Pad, `4.20 × 4.20 mm` nominal / `4.10 × 4.10 mm` board land) and Pin 22 (`PBKG`, silicon die substrate) MUST connect directly to `VN_N16V` (`-16 V`) with a short, wide copper trace — NEVER connect Pad 49 to `GND`!* Connecting the thermal pad to `GND` forward-biases the internal P-substrate diode as soon as `DCDC2` pulls `VN` below `-0.6 V`, causing immediate latch-up and silicon destruction (`TPS651851.pdf` `SLVSAQ8G` p. 5 Pin 22 `PBKG`, p. 6 Thermal Pad, p. 7 Note 3, p. 52 Sec. 11.1 #1–#2 & Fig. 51). Stitch Pad 49 exclusively to an isolated `VN_N16V` thermal copper island (via POFV thermal vias) maintaining `>= 0.40 mm` copper clearance from all surrounding `GND` planes and pours; zero `GND` vias may enter the `U300` EP courtyard.
]

Mandatory `U300` layout rules grounded in TI `SLVSAQ8G` and the project `EPD_HV` DRC contract:
1. *Zero-Via Top-Layer Switching Inductors (`SLVSAQ8G` p. 52, Sec. 11.1 #3):* Keep the switching traces for `L300` (`SRN4018-2R2M`, `2.2 µH` on `VB_SW` pin 40, placed at `(38.50, 25.00)`, `9.39 mm` from `U300`) and `L301` (`SRN4018-4R7M`, `4.7 µH` on `VN_SW` pin 25, placed at `(46.00, 25.00)`, `9.19 mm` from `U300`) strictly on `F.Cu` with *zero vias* to minimize switching loop inductance and radiated EMI. Catch Schottkys `D300` (`MBR130T1G`, `(35.00, 16.50)`, `7.50 mm` from `U300`) and `D301` (`MBR140SFT1G`, `(50.20, 24.50)`, `4.23 mm` right beside `L301` / `11.10 mm` from `U300`) stay tightly coupled into the `VB_SW`/`VN_SW` loops on `F.Cu`.
2. *High-Voltage Feedback Separation (`SLVSAQ8G` p. 52, Sec. 11.1 #4):* Route `VDDH_FB` (pin 33), `VEE_FB` (pin 31), `VB` (pin 42), and `VN` (pin 26) feedback traces strictly away from `L300`, `L301`, and the `VB_SW`/`VN_SW` copper nodes to prevent switching noise injection into the charge-pump and buck-boost regulation loops. In V2 `placement_spec.json`, all four `1 MΩ` feedback divider resistors `R301–R304` sit tightly along `U300`'s east flank at `(48.00, 12.00 / 14.00 / 16.00 / 18.00)` (`5.52–7.11 mm` from `U300`), and charge-pump capacitors `C316–C319` cluster tightly at `(37.50, 14.50)`, `(37.50, 18.50)`, `(37.50, 21.75)`, and `(46.50, 21.00)` (`5.39–7.25 mm` from `U300`).
3. *Immediate Ceramic Decoupling (`SLVSAQ8G` pp. 5–6, 50–52, Sec. 9.2.2, 10, 11.1 #5–#6):* Place low-ESR (`<= 20 mΩ`, X5R/X7R) `4.7 µF` ceramic capacitors immediately at `VPOS` (`C311`), `VNEG` (`C312`), `VB` (`C307/C308`), `VN` (`C309/C310/C313`), `VCOM` (`C314`), `VREF` (`C305`), and `INT_LDO` (`C306`), plus `100 nF` at `VDDH_D`/`VEE_D` (`C315`/`C318`). Bypass `VIN` (pin 10) and `VIN_P` (pin 24) to `GND` with `10 µF` low-ESR ceramic capacitors `C300` `(41.00, 21.50)` and `C301` `(38.50, 38.00)` (adding `10 µF` bulk if the `+5V0_PERIPH` feed exceeds a few inches).
4. *Five-Domain Ground Partition & Star-Tie (`SLVSAQ8G` p. 5, p. 49 Fig. 46):* Route `PGND1` (pin 41, `DCDC1` boost), `PGND2` (pin 32, `VDDH`/`VEE` charge pumps), `AGND1` (pin 8, analog core), `AGND2` (pin 48, `TH300` `10 kΩ` NTC + `43 kΩ` linearization return), and `DGND` (pin 6, I2C/digital) cleanly in their local copper zones before star-tying to the unbroken `In1` `GND` reference plane — strictly clear of the `VN_N16V` EP island.
5. *`EPD_HV` Creepage & Package-Exit Exemption (Project DRC):* Enforce *`>= 0.40 mm` copper-to-copper clearance* across all 8 layers for every `EPD_HV` net (`+22 V` `VDDH`/`VGH`, `-20 V` `VEE`/`VGL`, `±15 V` `VPOS`/`VNEG`, `±16 V` `VB`/`VN`, `42.2 V` peak differential), with a priority-10 *`0.15 mm` same-component pad exemption* strictly at `U300` (`0.40 mm` QFN pitch) and `J300` (`0.50 mm` FPC pitch). *Provenance note:* `0.40 mm` is a project IPC-2221 / KiCad DRC rule documented in `chip_verification_manual` Ch10 & `main.typ` (supported by `SLVSAQ8G` pp. 1, 7, 50 rail ratings), not a dimension printed inside `TPS651851.pdf`.
6. *`RSL0048G` Land Pattern, POFV Vias & Paste Windowing (`SLVSAQ8G` pp. 59–61):* TI specifies `48` NSMD perimeter pads `0.55 × 0.20 mm` at `0.40 mm` pitch (`5.75 × 5.75 mm` span, `0.05 mm` solder-mask clearance), `4.20 × 4.20 mm` EPAD on `VN_N16V` with `Ø0.20 mm` filled/plugged/tented POFV thermal vias on a `1.16 / 0.69 mm` grid, and a `0.10 mm` stencil using `3 × 3` segmented `1.18 × 1.18 mm` apertures (`71%` paste coverage; our custom board footprint uses `4.10 × 4.10 mm` EPAD with `3 × 3` `0.95 × 0.95 mm` apertures = `48.3%` coverage to further suppress QFN solder float).

#_fig_pair(
  "assets/ds_layout/periph_rf_tps651851_layout.png",
  "TI SLVSAQ8G p. 52 — Fig. 51 Layout Diagram",
  [Official `TPS651851` reference layout highlighting `PBKG`/EPAD tied to `VN` (`-16 V`), via-free top-layer `L1`/`L2` switch loops, and immediate HV cap placement.],
  "assets/ds_layout/periph_rf_tps651851_rsl48_land.png",
  "TI SLVSAQ8G p. 60 — RSL0048G Land Pattern",
  [Official `RSL0048G` (`6.0 × 6.0 mm`, `0.40 mm` pitch) NSMD land pattern and `Ø0.20 mm` POFV thermal via grid (all thermal vias connect to `VN_N16V`, NEVER `GND`).],
  [`U300` (`TPS651851RSLR`) official vendor layout diagram and `RSL0048G` land/via pattern (`TPS651851.pdf` pp. 52, 60).],
  max_height: 2.25in,
) <fig-ch03-u300-ds>

=== `I_off` Parallel Bus Shifters (`U325–U327`) & Live `PCA9306` Isolators (`U301`, `U304`, `U328`)

- *Parallel EPD `I_off` Transceivers (`U325`, `U326` `SN74AXC8T245PWR` & `U327` `SN74AXC1T45DBVR`):* `U325` `(53.00, 31.50)` and `U326` `(63.00, 31.50)` sit side-by-side on `F.Cu` rotated `90°` so their flow-through `A1..A8 → B1..B8` pinouts face south toward `U1` (`RA8P1`) and north directly into `J300`, keeping all 16 parallel EPD data/clock lines short and low-capacitance (`SN74AXC8T245.pdf` `SCES875C` p. 23 Sec. 8.4.1 & Fig. 8-3). Place `0.1 µF` bypass capacitors directly beside `VCCA` (pin 1) and `VCCB` (pins 23, 24) with direct vias to internal power and `GND` planes, tying both `GND` pins (12, 13) solidly to `In1` `GND` first (`SCES875C` pp. 21, 23). `PW0024A` (`TSSOP-24`) uses `24` NSMD pads `1.50 × 0.45 mm` at `0.65 mm` pitch (`5.80 mm` row span, `0.05 mm` mask tolerance, `0.125 mm` stencil; `SCES875C` pp. 29–31). `U327` (`(51.00, 47.00)`, `F.Cu`, `rot = 0°`, `SOT-23-6`) isolates the 17th EPD line (`EPD_BORDER`), while `U305` `(69.50, 9.50)` and `U306` `(57.00, 23.50)` isolate `TP_XRES_N` and `TP_INT_N` near `J301`.
- *Live Passive Pass-FET I2C Isolators (`U301`, `U304`, `U328` `PCA9306DCUR`):* All three Zone 1 I2C isolation bridges — `U301` (`EPD_I2C` at `(53.00, 14.50)`), `U304` (`1.8 V ↔ 3.3 V` Touch I2C at `(59.50, 14.50)`), and `U328` (`IIC1_CAM` at `(59.50, 20.00)`) — use the TI `DCU0008A` (`VSSOP-8`, `0.50 mm` pitch, `0.85 × 0.30 mm` NSMD pads, `3.10 mm` span, `0.125 mm` stencil; `PCA9306.pdf` `SCPS113O` pp. 31–33). Per `SCPS113O` pp. 18–19, 21–22 (Sec. 9.2.2.1, 9.2.2.3, 10, 11.1 & Fig. 11-1):
  1. Short `EN` (pin 8) directly to `VREF2` (pin 7), pull up to the high-side rail through `200 kΩ` (`R378`, `R317`, `R390`), and place the `100 pF` C0G filter capacitor (`C375`, `C328`, `C377`) *as close as possible to Pin 7* (larger capacitance forms a sluggish RC turn-on/turn-off delay with `200 kΩ`).
  2. Keep the low-voltage sink trace (`1.8 V` `VREF1` on `U304`) short (`<` half time-of-flight) because `PCA9306` is a passive pass-FET with zero active drive buffering; avoid `90°` bends, fan out `SCL`/`SDA` away from each other leaving the package, and place power/`GND` vias right next to SMD pads.
  3. *Rev 1.1 Architecture Note (Why Live `PCA9306` Replaces Archived `TCA9517A`):* Although `periph/TCA9517A.pdf` (`SCPS245E`) remains in the datasheet archive, *zero* `TCA9517A` parts exist in the Rev 1.1 BOM: `TCA9517A`'s `~0.5 V` static B-side offset violates `TPS651851`'s `V_IL(max) = 0.40 V` threshold and forbids connecting two B-sides together (`SCPS245E` pp. 1, 13–14). Live `PCA9306` guarantees `0 V` static offset across all five board I2C isolators (`U301`, `U304`, `U328`, plus `U404`/`U424` in Ch04).

#_fig_pair(
  "assets/ds_layout/periph_rf_sn74axc8t245_layout.png",
  "TI SCES875C p. 23 — Fig. 8-3 SN74AXC8T245",
  [Flow-through `PW0024A` (`TSSOP-24`) layout for `U325`/`U326` showing adjacent `0.1 µF` `VCCA`/`VCCB` bypasses and direct `GND` plane vias on pins 12–13.],
  "assets/ds_layout/periph_rf_pca9306_layout.png",
  "TI SCPS113O p. 22 — Fig. 11-1 PCA9306",
  [Official `PCA9306` layout for `U301`/`U304`/`U328`: direct `EN–VREF2` short, `200 kΩ` pull-up + immediate `100 pF` filter cap, and fanned-out `SCL`/`SDA` exits.],
  [Official TI layout guides for `U325`/`U326` (`SN74AXC8T245PWR`, `SCES875C` p. 23) and live `U301`/`U304`/`U328` (`PCA9306DCUR`, `SCPS113O` p. 22).],
  max_height: 2.15in,
) <fig-ch03-shifters-i2c>

=== Hirose `FH34SRJ` Back-Flip ZIF FPC Connectors (`J300`, `J301`, `J302`)

The three mechanically locked top-edge display/touch/frontlight receptacles sit in a clean north-edge row along `Y = 4.80 mm` (`F.Cu`, `rot = 0°`): `J300` (`34-pos` EPD at `(38.50, 4.80)`), `J301` (`10-pos` Touch at `(54.50, 4.80)`), and `J302` (`6-pos` Frontlight at `(64.50, 4.80)`). Per Hirose `FH34S_FH34SRJ.pdf` (pp. 1–4, 7–11):

- *Coplanarity & Flatness:* Maintain PCB warpage `<= 0.10 mm` max across each connector length (matching the `0.10 mm` max terminal coplanarity); keep away from breakaway depaneling tabs and screw-flex zones (`MH1` at `(4.0, 4.0)` and `MH2` at `(108.0, 4.0)` are `> 23 mm` clear of `J300–J302`).
- *Rear Back-Flip Actuator & Front FPC Corridor:* The `FH34SRJ` actuator rotates up to `90°` from the *rear* (opposite the north FPC entry edge): preserve unobstructed finger/tool access behind `Y = 7.33 mm` and a stress-free, component-free north entry corridor for the `0.30 ± 0.03 mm` FPC stiffeners. Conductive PCB traces *may* route directly underneath the connector body because there are no exposed bottom contacts (`FH34S_FH34SRJ.pdf` p. 1 Feature #7).
- *Land Pattern, Stencil & Electrical Ratings:* Signal pads `0.30 ± 0.05 × 0.80 ± 0.05 mm` at `0.50 mm` pitch (`3.30 mm` front-to-rear span), with a *`0.10 mm` stencil* reduced to `0.25 × 0.65 mm` apertures to prevent bridging; exact outer envelope (`A / B / E / F mm`): `J300` (`19.0 / 16.5 / 18.1 / 18.9`), `J301` (`7.0 / 4.5 / 6.1 / 6.9`), `J302` (`5.0 / 2.5 / 4.1 / 4.9`). Rated `0.5 A/pin` (`0.35 A` derated when all contacts carry current), `50 Vrms AC`, reflow peak `<= 250 °C`.

#_fig_single(
  "assets/ds_layout/periph_rf_fh34srj_land.png",
  "Hirose FH34SRJ p. 4 — Recommended PCB Mounting Pattern & 0.10 mm Metal Mask",
  [Official Hirose `FH34SRJ` (`0.50 mm` pitch, `1.0 mm` height, `3.8 mm` depth) PCB pad pattern (`0.30 × 0.80 mm`) and reduced `0.25 × 0.65 mm` stencil apertures (`t = 0.10 mm`) governing `J300`, `J301`, and `J302` (`FH34S_FH34SRJ.pdf` p. 4).],
  max_height: 2.35in,
) <fig-ch03-fh34srj>

#eng_table(
  columns: (0.58fr, 1.32fr, 0.76fr, 0.44fr, 0.36fr, 1.54fr),
  align: (left, left, right, right, center, left),
  text-size: 7.3pt,
  inset: (x: 3.8pt, y: 3.0pt),
  caption: [Exact placement coordinates (`placement_spec.json`) for Zone 1 EPD PMIC, level shifters, live `PCA9306` isolators, touch support, and Hirose `FH34SRJ` ZIF connectors.],
  [RefDes], [MPN / Role], [X, Y (mm)], [Rot], [Side], [Key Placement & Datasheet Rule],
  [`U300`], [`TPS651851RSLR` EPD PMIC], [`42.50, 16.50`], [`0°`], [`F`], [*EP & Pin 22 → `VN_N16V` (`-16 V`)*; `0.40 mm` HV creepage],
  [`L300`], [`SRN4018-2R2M` (`+16 V` boost)], [`38.50, 25.00`], [`0°`], [`F`], [`9.39 mm` to `U300`; top-layer zero vias (`SLVSAQ8G` p. 52)],
  [`L301`], [`SRN4018-4R7M` (`-16 V` inv.)], [`46.00, 25.00`], [`0°`], [`F`], [`9.19 mm` to `U300`; top-layer zero vias (`SLVSAQ8G` p. 52)],
  [`D300`], [`MBR130T1G` (`DCDC1` catch)], [`35.00, 16.50`], [`90°`], [`F`], [`7.50 mm` to `U300`; tight `VB_SW` / `VB_16V` boost loop],
  [`D301`], [`MBR140SFT1G` (`DCDC2` catch)], [`50.20, 24.50`], [`90°`], [`F`], [`4.23 mm` to `L301` (`11.10 mm` to `U300`); `40 V` `VN_SW`],
  [`D302/303`], [`BAV99,215` (`CP1/CP2` HV)], [`38.00/33.50, 29.50/30.50`], [`0°/0°`], [`F`], [`+22 V` / `-20 V` charge-pump diodes (`C316–319` `5.4–7.3 mm`)],
  [`Q306`], [`2N7002LT1G` (`EPD_INT_N`)], [`46.50, 33.00`], [`0°`], [`F`], [Open-drain `I_off` IRQ isolator south of `U300`],
  [`TH300`], [`NCP18XH103F03RB` NTC], [`67.50, 37.00`], [`90°`], [`F`], [`10 kΩ` EPD glass thermistor on `AGND2` return],
  [`U323`], [`TPS22950CDDCR` (`+3V3_EPD`)], [`53.00, 20.00`], [`0°`], [`F`], [`0.50 A` gated EPD logic load switch],
  [`U325`], [`SN74AXC8T245PWR` (8-bit)], [`53.00, 31.50`], [`90°`], [`F`], [Flow-through `A→B` north into `J300`; `0.1 µF` at pins 1/23–24],
  [`U326`], [`SN74AXC8T245PWR` (8-bit)], [`63.00, 31.50`], [`90°`], [`F`], [Paired with `U325` (`10.0 mm` X pitch); `GND` pins 12–13 direct],
  [`U327`], [`SN74AXC1T45DBVR` (1-bit)], [`51.00, 47.00`], [`0°`], [`F`], [`I_off` `EPD_BORDER` shifter south of `U325`],
  [`U301`], [`PCA9306DCUR` (`EPD_I2C`)], [`53.00, 14.50`], [`0°`], [`F`], [Live `0 V`-offset switch; polish `C375/R378` `< 2.5 mm`],
  [`U304`], [`PCA9306DCUR` (`TP_1V8` I2C)], [`59.50, 14.50`], [`0°`], [`F`], [Short `1.8 V` sink side; `C328` `(56.50, 14.50)` `3.00 mm`],
  [`U328`], [`PCA9306DCUR` (`IIC1_CAM`)], [`59.50, 20.00`], [`0°`], [`F`], [Camera I2C isolator; polish `C377/R390` `< 2.5 mm`],
  [`U302/303`], [`TPS22950CDDCR` (Touch pwr)], [`64.00/64.00, 15.50/19.50`], [`0°/0°`], [`F`], [`+3V3_TP` & `VDD_TOUCH_1V8` load switches],
  [`U305/306`], [`SN74AXC1T45DBVR` (Touch IO)], [`69.50/57.00, 9.50/23.50`], [`0°/90°`], [`F`], [`TP_XRES_N` & `TP_INT_N` `I_off` shifters near `J301`],
  [`J300`], [`FH34SRJ-34S-0.5SH(50)`], [`38.50, 4.80`], [`0°`], [`F`], [*Locked* north edge; `<= 0.10 mm` warpage; rear actuator clear],
  [`J301`], [`FH34SRJ-10S-0.5SH(50)`], [`54.50, 4.80`], [`0°`], [`F`], [*Locked* north edge; `0.25 × 0.65 mm` stencil (`t = 0.10 mm`)],
  [`J302`], [`FH34SRJ-6S-0.5SH(50)`], [`64.50, 4.80`], [`0°`], [`F`], [*Locked* north edge; `FL_COOL_P/WARM_P` `0.40 mm` creepage],
) <tab-ch03-epd-placements>

== Dual-CCT Frontlight Drivers (`U307`, `U308`) & Semi-Shielded Inductors (`L302`, `L303`)

The Cool (`U307`, `(69.50, 16.00)`) and Warm (`U308`, `(69.50, 25.00)`) frontlight channels use TI `TPS61165DBVR` (`DBV0006A` `SOT-23-6`, `2.90 × 1.60 × 1.45 mm` max, `0.95 mm` pitch — *no exposed thermal pad*) switching at `1.2 MHz` with `38 V` open-LED OVP (`TPS61165.pdf` `SLVS790E` pp. 1, 3, 11–12, 21–22, 29–30). Each driver pairs directly east with its `10 µH` semi-shielded inductor `L302` `(74.50, 16.50)` and `L303` `(74.50, 25.50)` (`5.02 mm` center-to-center each), feeding `60 V` catch diodes `D304` `(74.50, 12.50)` (`6.10 mm` from `U307`) and `D305` `(74.50, 30.50)` (`7.43 mm` from `U308`, `5.00 mm` from `L303`) (`STPS0560Z`) into `J302` `(64.50, 4.80)`:

- *Compact `SW` Node & High-`di/dt` Boost Loop (`SLVS790E` p. 21, Sec. 11.1 & Fig. 20):* Minimize the length and copper area of *every* trace touching `SW` (pin 3) to suppress fast-edge `1.2 MHz` `dV/dt` radiation, and maintain a continuous unbroken `In1` `GND` plane beneath both regulators. In V2 `placement_spec.json`, both boost hot-loops are symmetric and tight: Cool-channel `C333` (`(66.50, 12.50)`, `4.61 mm` from `U307`), `D304` (`(74.50, 12.50)`), `C334` (`(64.50, 9.50)`), `C335` (`(69.50, 20.50)`), and `R326` (`(72.00, 20.50)`, `5.15 mm`); Warm-channel `D305` (`(74.50, 30.50)`), `C337` (`(69.50, 30.50)`, `5.50 mm` from `U308`), `C338` (`(72.50, 28.50)`), and `R327` (`(69.50, 33.75)`, `8.75 mm` from `U308` and `23.25 mm` clear of `U405_ANT`). High-voltage test points `TP308` `(77.50, 21.00)` and `TP309` `(77.50, 35.00)` sit `8.29 mm` and `21.96 mm` clear of `U405_FSC_BT1058_ANT`.
- *Inductor Value, OVP Creepage & `SOT-23-6` Thermal Copper (`SLVS790E` pp. 11–12, 22, 29–30):* `10 µH` (`SRN4018-100M`) satisfies the mandatory `10–22 µH` range (values `< 10 µH` risk subharmonic slope-compensation instability); output capacitors (`C334`/`C337`) carry `>= 50 V` rating to absorb `38 V` open-LED OVP with DC-bias headroom, and `FL_COOL_P`/`FL_WARM_P` inherit the `>= 0.40 mm` `EPD_HV` creepage rule. Because `U307`/`U308` use `DBV` (`SOT-23-6`, `1.10 × 0.60 mm` NSMD pads @ `0.95 mm` pitch, `2.60 mm` span) rather than the `DRV` WSON-6 package shown with an EP in Fig. 20, maximize local `VIN` (pin 1) and `GND` (pin 4) copper pours to hold `T_J <= 125 °C`.
- *Bourns `SRN4018` Semi-Shielded Flux Hygiene (`SRN4018.pdf` pp. 1–2):* All five Zone 1 power inductors (`L300`, `L301`, `L302`, `L303`, `L304`) share the `4.0 ± 0.2 × 4.0 ± 0.2 mm` Bourns `SRN4018` package (`H_max = 1.88 mm` for `2R2M`, `1.80 mm` for `4R7M`/`100M`; pad layout `1.50 × 3.60 mm`, `4.55 mm` outer span / `1.55 mm` inner gap; `2R2M`: `2.2 µH / 44 mΩ / 2.9 A Irms / 3.0 A Isat / 60 MHz SRF`; `4R7M`: `4.7 µH / 84 mΩ / 1.9 A / 2.0 A / 35 MHz`; `100M`: `10 µH / 180 mΩ / 1.3 A / 1.4 A / 25 MHz`; `260 °C` max reflow). Because magnetic-epoxy resin over a ferrite drum core radiates higher fringing flux than a fully molded metal-alloy core, *never route sensitive feedback or analog traces directly beneath `L300–L304`*, and maintain wide spatial separation from RF antennas, crystals, audio I/V stages, and Hall sensor `U322` (@tab-ch03-inductor-sep).

#_fig_pair(
  "assets/ds_layout/periph_rf_tps61165_layout.png",
  "TI SLVS790E p. 21 — Fig. 20 TPS61165 Layout",
  [Official `TPS61165` layout minimizing `SW` node area and the `SW → Schottky → COUT → GND` high-`di/dt` loop (thermal pad shown is for `DRV` WSON-6; `U307`/`U308` use `DBV` SOT-23-6).],
  "assets/ds_layout/periph_rf_srn4018_land.png",
  "Bourns SRN4018 p. 1 — Recommended Land Pattern",
  [Official Bourns `SRN4018` pad geometry (`2× 1.50 × 3.60 mm`, `4.55 mm` outer span, `1.55 mm` inner gap) shared across `L300`, `L301`, `L302`, `L303`, and `L304`.],
  [Official layout guides for frontlight boosts `U307`/`U308` (`TPS61165.pdf` p. 21) and semi-shielded inductors `L300–L304` (`SRN4018.pdf` p. 1).],
  max_height: 2.05in,
) <fig-ch03-frontlight-ind>

#eng_table(
  columns: (0.56fr, 0.90fr, 0.72fr, 0.56fr, 0.56fr, 0.62fr, 0.62fr, 0.58fr),
  align: (left, left, right, right, right, right, right, right),
  text-size: 7.2pt,
  inset: (x: 3.5pt, y: 2.9pt),
  caption: [Measured center-to-center separation (`placement_spec.json`) from all five semi-shielded `SRN4018` power inductors in Zone 1 to RF modules, system/audio crystals, Quiet Analog Bay (`U415`/`U416`), and Hall cover sensor `U322`.],
  [RefDes], [Value / Rail], [X, Y (mm)], [→ `U309`], [→ `U405`], [→ `Y1/Y2`], [→ `Y401/402`], [→ `U415` / `U322`],
  [`L300`], [`2.2 µH` (`+16 V` EPD)], [`38.50, 25.00`], [`23.5 mm`], [`54.7 mm`], [`60.5 / 62.2`], [`67.4 / 68.8`], [`75.1 / 58.0 mm`],
  [`L301`], [`4.7 µH` (`-16 V` EPD)], [`46.00, 25.00`], [`30.4 mm`], [`47.2 mm`], [`59.6 / 60.4`], [`60.0 / 61.7`], [`69.7 / 62.7 mm`],
  [`L302`], [`10 µH` (Cool FL)], [`74.50, 16.50`], [`57.0 mm`], [`19.0 mm`], [`72.4 / 70.3`], [`37.2 / 41.0`], [`61.5 / 89.3 mm`],
  [`L303`], [`10 µH` (Warm FL)], [`74.50, 25.50`], [`58.1 mm`], [`19.1 mm`], [`64.1 / 61.7`], [`32.7 / 35.5`], [`53.1 / 84.0 mm`],
  [`L304`], [`2.2 µH` (Flash)], [`41.50, 34.50`], [`31.2 mm`], [`53.3 mm`], [`50.6 / 52.2`], [`63.1 / 63.8`], [`66.8 / 52.7 mm`],
) <tab-ch03-inductor-sep>

#_callout("Shielding Fence Note Between L302/L303 and U405_FSC_BT1058_ANT", kind: "warn")[
  Both `L302` and `L303` sit wholly outside the `U405_FSC_BT1058_ANT` all-8-layer keepout (`4.79 mm` and `11.85 mm` courtyard-to-keepout edge clearance, respectively; `19.0 mm` center-to-center from `U405`), and `> 32 mm` from `Y401`/`Y402` audio oscillators, `> 54 mm` from `U415` (`ES9039Q2M`), and `> 84 mm` from Hall sensor `U322`. During manual layout, stitch a dense `GND` via fence (`<= 3.0 mm` pitch) along `X ≈ 79.0–80.5 mm` on the unbroken `In1`/`In3` ground planes to isolate `1.2 MHz` frontlight switching harmonics from `U405`'s 2.4 GHz front-end.
]

== Dual 2.4 GHz RF Crown (`U309` `ESP32-C6` & `U405` `FSC-BT1058`) & Radio Support Chain

=== All-8-Layer Antenna Keepouts, `75.76 mm` Coexistence & `<= 3.0 mm` `GND` Stitching

Both 2.4 GHz radios are mechanically locked on `F.Cu` at opposite northern corners inside the dielectric radome (`Y_cad >= 63.5 mm`, zero aluminum enclosure overlap), achieving *`75.76 mm` module center-to-center coexistence spacing* (`>= 50.0 mm` design requirement in `placement_spec.json` `proximity_checks`, `+25.76 mm` margin) and *`53.90 mm` keepout-edge-to-keepout-edge X separation* (`X = 27.5` to `81.4 mm`; `54.20 mm` module body-to-body X gap).

#eng_table(
  columns: (0.78fr, 0.92fr, 0.72fr, 1.00fr, 0.70fr, 0.88fr),
  align: (left, left, right, left, right, left),
  text-size: 7.3pt,
  inset: (x: 3.8pt, y: 3.0pt),
  caption: [Exact all-8-layer RF antenna keepout coordinates (`placement_spec.json` & `mechanical_constraints.json`) verified against vendor datasheet minimums.],
  [Module / Keepout], [MPN / Package], [Module X, Y], [Keepout Box (All 8 Layers)], [Size (mm)], [Datasheet Basis],
  [`U309`\ `U309_ESP32_C6_ANT`], [`ESP32-C6-WROOM-1-N8`\ `18.0 × 25.5 × 3.1 mm`], [`17.50, 14.50`\ (`F.Cu`, `0°`)], [`X ∈ [7.5, 27.5]`\ `Y ∈ [1.0, 8.6]`], [`20.0 × 7.6`], [Espressif Fig. 11-1 (`6.0 mm` ant.) & HDG Fig. 23/25],
  [`U405`\ `U405_FSC_BT1058_ANT`], [`FSC-BT1058` (`QCC5181`)\ `13.0 × 26.9 × 2.2 mm`], [`93.00, 20.80`\ (`F.Cu`, `0°`)], [`X ∈ [81.4, 104.6]`\ `Y ∈ [1.5, 12.2]`], [`23.2 × 10.7`], [Exceeds Feasycom Fig. 8-1 (`23.0 × 10.1 mm`)],
) <tab-ch03-rf-keepouts>

- *`U309` (`ESP32-C6-WROOM-1-N8`) RF, EPAD, Power & SDIO Rules (`ESP32-C6-WROOM-1.pdf` pp. 11, 21, 40, 44; `ESP32-C6_Hardware_Design_Guidelines.pdf` pp. 15–16, 18, 20–24, 26–29):*
  1. *Antenna Corner & All-Layer Cutout:* Corner placement matches HDG Fig. 23 recommended Positions 3 & 4 (never board center). Remove copper, planes, traces, and vias on *all 8 layers* inside `U309_ESP32_C6_ANT` (`6.00 mm` antenna depth / `7.49 mm` to pads 1/28, `<= 2 mm` feed setback, `<= 1 mm` front recess) and preserve `>= 15 mm` non-metallic enclosure clearance around the PCB antenna (HDG Fig. 25).
  2. *Baseboard `GND` Stitching & 3×3 EPAD:* Place solid ground copper with dense `GND` stitching vias (`<= 3.0 mm` pitch) directly along the module body edge bordering the antenna feed. Connect central EPAD (pin 29: `3 × 3` array of `0.8 × 0.8 mm` pads with `0.45 mm` gaps in a `3.3 × 3.3 mm` zone) through *`>= 9` `GND` vias* (`12× Ø0.25 mm` drill in live footprint) using a square-grid stencil pattern so excess paste never lifts the 28 perimeter castellated pads (`1.27 mm` pitch).
  3. *Power Supply Width & Decoupling:* Route main `+3V3_RADIO` at *`>= 25 mil` (`0.635 mm`)* (`VDDA3P3 >= 20 mil`, other power `>= 10 mil`), surrounded by `GND` copper with `>= 2` vias per layer transition; place `10 µF` (`C340`/`C345`, or `22 µF` ref) + `0.1/1 µF` bypasses immediately at Pin 2 (`3V3`) with adjacent `GND` vias. Keep `EN` (pin 3) RC delay (`R334 = 10 kΩ`, `C344 = 1.0 µF`) tight beside the module.
  4. *`50 MHz` SDIO Bus Integrity (Pins 16–21: `IO18 CMD`, `IO19 CLK`, `IO20–23 D0–D3`):* Route at *`50 Ω ± 10%`* single-ended over an unbroken `In1` `GND` reference plane with *zero layer crossings*, length-matched within *`±50 mil (±1.27 mm)`* of `SDIO_CLK`, total trace length ideally `<= 2000 mil (50.8 mm)`. Guard `SDIO_CLK` with `GND` copper on both sides and retain the `47 kΩ` pull-ups (`R338–R342`).
  5. *`J303` Service Header & Noise Isolation:* Keep high-speed clocks, switching inductors, and `J303` (`(31.50, 11.50)`, `2.98 mm` clear of `U309_ANT` keepout) outside the RF zone; surround UART traces (`TXD0`/`RXD0`) with `GND` copper + stitching vias, keep the series damping/overdrive resistors (`R372`/`R373 = 470 Ω`, closely matching Espressif's `499 Ω` `U0TXD` EMI damping guideline) close to `U309`/`U315`, and avoid high-value capacitance on strapping pin `GPIO9` (pin 15).
- *`U405` (`FSC-BT1058`) RF Keepout, `<= 3.0 mm` Stitching & Audio Routing (`FSC-BT1058.pdf` pp. 9, 12, 36–39):*
  1. *All-Layer Keepout & Zero Shielding:* `U405_FSC_BT1058_ANT` (`23.2 × 10.7 mm`) exceeds Fig. 8-1's `23.0 × 10.1 mm` (`5.0 mm` left + `13.0 mm` module + `5.0 mm` right; `10.1 mm` depth) and Fig. 9-1's zero-copper restriction under the `5 × 13 mm` antenna + `10 mm` adjacent band. Leave *zero bare copper* under the module body except solder pads (solder-mask covered), *never* place a metal shield over `U405`, keep enclosure conductive parts out of the `20 × 18 mm` radiation zone, and leave *Pin 3 (`NC`) strictly unconnected (`NC-Do Not GND`)*.
  2. *`<= 3.0 mm` `GND` Via Fence:* Surround the keepout boundary with the largest possible solid `GND` plane and place `GND` stitching vias *`<= 3.0 mm` apart* along ground perimeters and PCB edges to suppress RF leakage and PCB cavity resonances (Fig. 9-1).
  3. *Orientation & Inner-Layer Audio Signals:* `U405` faces its digital/audio pads south directly toward `U400` (`XU316`) while its PCB antenna faces the northern radome corner (Fig. 9-2). Route delicate I2S/PCM traces on inner signal layers (`In2`/`In4`) sandwiched between continuous `GND` planes (`In1`/`In3`/`In5`, reserving `In6` for Split Power per Chapter 0 Table 0.1) with symmetric `GND` return vias adjacent to every signal layer-transition via. External antenna Pin 51 (`RF_OUT`) is unused on our internal-antenna variant (if ever used: short `50 Ω` microstrip, `45°`/curved bends, never under module, `>= 5 mm` antenna clearance per Fig. 9-3/9-4).

#_fig_pair(
  "assets/ds_layout/periph_rf_esp32c6_antenna_keepout.png",
  "Espressif HDG p. 28 — Fig. 25 Antenna Keepout",
  [Mandatory all-layer copper keepout (`6.0 mm` antenna depth, `>= 15 mm` non-feed/enclosure clearance, `<= 2 mm` feed setback, `<= 1 mm` front recess) for `U309`.],
  "assets/ds_layout/periph_rf_esp32c6_module_placement.png",
  "Espressif HDG p. 27 — Fig. 23 Board Placement",
  [Corner placement rules validating `U309`'s top-left corner position (recommended Positions 3 & 4; board-center cutouts forbidden).],
  [Official Espressif `ESP32-C6` Hardware Design Guidelines antenna keepout and board-edge placement rules (`pp. 27–28`).],
  max_height: 2.05in,
) <fig-ch03-esp32-rf>

#_fig_pair(
  "assets/ds_layout/periph_rf_esp32c6_wroom1_land.png",
  "ESP32-C6-WROOM-1 p. 44 — Fig. 11-1 Land Pattern",
  [Official `U309` land pattern (`28` castellated pads @ `1.27 mm` pitch + `3 × 3` `0.8 × 0.8 mm` EPAD #29 w/ `>= 9` `GND` vias and grid paste).],
  "assets/ds_layout/periph_rf_fsc_bt1058_footprint.png",
  "Feasycom FSC-BT1058 p. 36 — Fig. 8-1 Footprint",
  [Official `U405` footprint (`1.6 × 0.6 mm` pads @ `1.0 mm` pitch) mandating a `23.0 × 10.1 mm` keepout (exceeded by our `23.2 × 10.7 mm` polygon).],
  [Official module PCB land patterns for `U309` (`ESP32-C6-WROOM-1.pdf` p. 44) and `U405` (`FSC-BT1058.pdf` p. 36).],
  max_height: 2.15in,
) <fig-ch03-rf-lands>

#_fig_pair(
  "assets/ds_layout/periph_rf_fsc_bt1058_keepout.png",
  "Feasycom FSC-BT1058 p. 37 — Fig. 9-1 Restricted Area",
  [All-layer antenna restricted zone, `20 × 18 mm` radiation clearance, and mandatory `<= 3.0 mm` perimeter `GND` stitching via fence.],
  "assets/ds_layout/periph_rf_fsc_bt1058_placement.png",
  "Feasycom FSC-BT1058 p. 38 — Fig. 9-2 & 9-3 Placement",
  [Module corner orientation (digital/audio pins facing `XU316`, antenna on outer edge) and `>= 5 mm` RF clearance rules.],
  [Official Feasycom `FSC-BT1058` restricted-area stitching and system-board orientation diagrams (`FSC-BT1058.pdf` pp. 37–38).],
  max_height: 2.05in,
) <fig-ch03-bt-rf>

=== Radio Power-Gating, Reset & `I_off` Isolation Support Chain (`U310–U316`, `U324`, `J303`)

All nine radio support parts cluster tightly along the southern and eastern edges of `U309` strictly outside `U309_ESP32_C6_ANT`, forming a clean, minimal-length bridge between `+3V3_SYS` / `U1` (`RA8P1`) and the gated `+3V3_RADIO` island (@tab-ch03-rf-placements). Keep `C339`/`C340` (`10 µF`) within `<= 2.0 mm` of `U310` (`DSBGA-6`), keep the high-impedance `CT` timer pin on `U311` (`C342 = 1 nF` C0G right beside `U311` at `(11.00, 31.00)`, `2.00 mm` c-to-c) short and guarded, and match all six `SDHI0` lines (`CLK`, `CMD`, `D0–D3`) through `U313`/`U314` (`UQFN-16`) within `±1.27 mm`.

#eng_table(
  columns: (0.56fr, 1.32fr, 0.74fr, 0.40fr, 0.34fr, 1.64fr),
  align: (left, left, right, right, center, left),
  text-size: 7.3pt,
  inset: (x: 3.8pt, y: 3.0pt),
  caption: [Exact placement coordinates (`placement_spec.json`) for both 2.4 GHz RF modules (`U309`, `U405`), UART service header `J303`, and the complete `U310–U316`/`U324` radio isolation chain.],
  [RefDes], [MPN / Role], [X, Y (mm)], [Rot], [Side], [Key Placement & SI Constraint],
  [`U309`], [`ESP32-C6-WROOM-1-N8`], [`17.50, 14.50`], [`0°`], [`F`], [*Locked* top-left; `U309_ESP32_C6_ANT` all-8-layer keepout],
  [`U405`], [`FSC-BT1058` (BT 5.3 Audio)], [`93.00, 20.80`], [`0°`], [`F`], [*Locked* top-right (`Z5`); `75.76 mm` from `U309`; Pin 3 NC],
  [`J303`], [`GRPB061VWVN-RC` `1×6` UART], [`31.50, 11.50`], [`0°`], [`F`], [`2.98 mm` clear of `U309_ANT`; `GND`-guarded UART0/BOOT/EN],
  [`U310`], [`TPS22964CYZPT` `3 A` Load Sw.], [`7.50, 31.00`], [`0°`], [`F`], [`DSBGA-6` `+3V3_SYS → RADIO`; `>= 25 mil` trunk + local `10 µF`],
  [`U311`], [`TPS389001DSET` Supervisor], [`13.00, 31.00`], [`0°`], [`F`], [`RADIO_PG` (`3.048 V`, `1.095 ms`); short guarded `CT` (`C342`)],
  [`U312`], [`SN74LVC1G97DBVR` Reset AND], [`19.00, 31.00`], [`0°`], [`F`], [Composite `MCU_RESET_N · RADIO_RESET_REQ_N` gate],
  [`U313`], [`TMUX1511RSVR` SDIO `I_off` #1], [`7.50, 36.00`], [`0°`], [`F`], [`SDIO_CLK/CMD/D0/D1`: `50 Ω`, zero vias, `±1.27 mm` match],
  [`U314`], [`TMUX1511RSVR` SDIO `I_off` #2], [`13.00, 36.00`], [`0°`], [`F`], [`SDIO_D2/D3/CTS/DRDY`; local `C380 = 100 nF` at pin 16],
  [`U315`], [`TXU0304PWR` UART/BOOT `I_off`], [`31.50, 24.50`], [`90°`], [`F`], [Between `U309`/`J303` & `U1`; `R372/373 = 470 Ω` damping],
  [`U316`], [`TS5A3166DBVR` Handshake], [`19.00, 36.00`], [`0°`], [`F`], [`RADIO_PG`-gated `C6_HANDSHAKE` (`+3V3_MCU`, `C365`)],
  [`U324`], [`SN74LVC1G07DBVR` OD Reset], [`7.50, 41.00`], [`0°`], [`F`], [Contention-free open-drain `C6_EN` driver],
) <tab-ch03-rf-placements>

== Rear 12 MP CSI-2 Camera (`J304`, `IMX708`, `U317`, `U318`) & Flash (`U319`, `L304`, `D306`)

=== `J304` (`TE 1-1734248-5`), RPi Camera Module 3 (`IMX708`), `U317` & `U318`

`J304` (`TE 1-1734248-5`, vertical 15-pos `1.0 mm` pitch stuffer-style ZIF, `22.4 × 4.6 × 7.7 mm` envelope, `0.30 mm` FFC) is mechanically locked on `F.Cu` at `(26.00, 44.00)` (`rot = 0°`; CAD `(30.0, 33.0)`), feeding the off-board Raspberry Pi Camera Module 3 (`SC1223`, Sony `IMX708` + `DW9807` VCM) via a developable dual-`45°` origami-folded `50–60 mm` Wurth Type 2 FFC:

- *Interleaved `GND` Pinout & `100 Ω` MIPI CSI-2 D-PHY Routing:* The 15-pin RPi CSI-2 FFC interleaves `GND` pins (`1, 4, 7, 10`) around all three differential pairs: `LANE0_N/P` (`2, 3`), `LANE1_N/P` (`5, 6`), and `MIPI_CLK_N/P` (`8, 9`), followed by `PWUP` (`11`), `NC` (`12`), `SCL`/`SDA` (`13, 14`), and `CAM_3V3` (`15`) (`Pcam_5C_RefManual.pdf` pp. 3–5). Tie all four `GND` pins directly into the unbroken `In1` `GND` plane right at `J304`'s pads. *Project SI rule (`chip_verification_manual` Ch06 L646–652 & MIPI D-PHY spec, not printed in `Pcam_5C_RefManual.pdf`):* route `CAM_D0`/`D1`/`CLK` as `100 Ω ± 10%` differential pairs over unbroken `In1` `GND`, `>= 3×` pair-spacing inter-pair isolation, intra-pair skew `<= 0.15 UI` (`166 ps` @ `450 MHz` CLK / `900 Mbps/lane`), and preserve `>= 10 mm` unobstructed vertical clearance above `J304` for stuffer-latch actuation and FFC bend (`TE_1-1734248-5.pdf` pp. 1–2; `RPi_Camera_Module_3_Brief.pdf` p. 5).
- *Camera Module 3 Mechanical & Thermal Envelope (`RPi_Camera_Module_3_Mechanical.pdf` p. 1; `Brief.pdf` pp. 3–5):* The chassis-mounted `SC1223` module measures `25.0 × 23.862 × 11.5 mm` (standard lens `Ø5.75 mm`, `66° H × 41° V` FOV; `12.4 mm` H / `Ø6.95 mm` wide variant) on `4× Ø2.2 mm` M2 holes (`Ø4.75 mm` pad clearance, `21.0 × 12.5 mm` pitch) centered at CAD `(41.0, 42.0)`. Because its operating limit is `0–50 °C`, keep the camera cavity thermally isolated from `D306`/`U319` flash heat and system power switchers (`15.5 mm` lateral separation to `D306` at CAD `(25.5, 42.0)` plus light-tight rear baffle).
- *Camera Power & Sequencer Cluster (`U317`, `U318`):* Low-noise LDO `U317` (`TPS7A2033PDBVR`, `(41.00, 42.50)`, `7 µVrms`) and `CAM_PWUP` sequencer `U318` (`SN74LVC1G97DBVR`, `(46.50, 42.50)`, `C367 = 1 µF` at `(43.50, 48.50)` and `R374` at `(46.50, 45.50)` `F.Cu`) sit directly east of `J304`, keeping `CAM_3V3` and `CAM_PWUP` traces short while decoupling `CAM_3V3` locally with `C348–C350` (`(46.5–50.0, 38.0–49.0)` `F.Cu`).

#_fig_single(
  "assets/ds_layout/periph_rf_rpi_cam3_mech.png",
  "Raspberry Pi Camera Module 3 (SC1223 / IMX708) — Mechanical Drawing",
  [Official Raspberry Pi Camera Module 3 mechanical outline (`25.0 × 23.862 × 11.5 mm` std, `21.0 × 12.5 mm` `4× Ø2.2 mm` mounting pattern, `Ø5.75 mm` lens barrel) mounted in the rear chassis at CAD `(41.0, 42.0)` and mated to `J304` `(26.00, 44.00)` (`RPi_Camera_Module_3_Mechanical.pdf` p. 1).],
  max_height: 2.35in,
) <fig-ch03-cam3-mech>

=== `U319` (`TPS61052DRCT`), `L304` & `D306` (`XQEAWT` Ceramic Flash LED)

`U319` (`TPS61052DRCT`, TI `SLUS525A`, `DRC0010J` 10-pin VSON `3.0 × 3.0 × 1.0 mm` max, `0.50 mm` pitch) sits on `F.Cu` at `(36.00, 34.50)` (`rot = 0°`), flanked directly east by `L304` (`SRN4018-2R2M`, `2.2 µH` at `(41.50, 34.50)`, `5.50 mm` c-to-c) and directly west by mechanically locked flash LED `D306` (`XQEAWT-4000K-1A` at `(30.50, 35.00)`, `5.52 mm` c-to-c from `U319`, `10.06 mm` from `J304`):

- *`<= 4.7 × 4.7 mm` Boost Hot-Loop & Star-Ground (`TPS61052.pdf` `SLUS525A` pp. 1, 4, 30, 38–39, 47–49, Fig. 62):* Compact the `2 MHz / 1.2 A` boost switching loop (`C351` `10 µF` `VIN` pulled tight to `(34.50, 38.50)` at `4.27 mm` from `U319`, `C352` `10 µF` `VOUT` at `(31.50, 38.00)`, and `L304` `2.2 µH` at `(41.50, 34.50)`) into a compact `<= 4.7 × 4.7 mm` (`< 25 mm²`) routing corridor using short, wide traces on `VIN`, `SW`, `VOUT`, and `PGND`. Keep `PGND` and `AGND` on separate short traces and *join them at a single star-ground point right at one IC ground pin* to eliminate ground-shift instability during high-current flash pulses. Solder the `2.40 × 1.65 mm` exposed thermal pad (`R_θJA = 48.5 °C/W`, `R_θJC(bot) = 5.3 °C/W`, `T_J,max = 150 °C`) solidly to `GND` copper using `Ø0.20 mm` POFV vias (filled/plugged/tented per Note 5) and a `0.125 mm` stencil (`80%` paste coverage on EPAD 11).
- *`D306` (`XQEAWT`) — No Isolated Thermal Pad (`XQEAWT_XLampXQE.pdf` `CLD-DS83 Rev 22B` pp. 1, 3, 110, 116; `XQBWT_Cree_XQB_Soldering.pdf` `CLD-AP115 Rev 10B` pp. 3–6):* Unlike 3-pad power LEDs, the `1.60 × 1.60 mm` Cree XLamp XQ-E ceramic LED has *no electrically isolated thermal pad* — `100%` of thermal dissipation (`R_θJS = 3.5 °C/W`, `T_J,max = 150 °C`, `1.5 A` max / `300 mA` FW flash cap) conducts directly through the Anode (`VOUT`) and Cathode (`LED`) solder pads! Pour generous copper planes (with plugged/outside thermal vias) directly on the `VOUT` and `LED` nets linking `D306` to `U319.9`/`.6`, while maintaining thermal and optical isolation from `SC1223`. Follow the exact Cree land pattern (`2× 0.60 × 1.50 mm` pads, `0.30 mm` gap, `1.50 × 1.50 mm` overall) and stencil (`2× 0.50 × 1.20 mm`, `0.40 mm` gap, targeting `~4 mil / 102 µm` bond line). Assembly rules: reflow solder *only* (`235–245 °C` peak, J-STD-020C, no-clean SnAgCu), `95a` urethane non-metallic nozzle, `<= 600 g` shear on silicone dome, and keep the `110°` FWHM emission cone free of adjacent tall parts beneath the frosted sapphire rear diffuser.

#_fig_pair(
  "assets/ds_layout/periph_rf_tps61052_layout.png",
  "TI SLUS525A p. 38 — Fig. 62 TPS61052 Hot-Loop",
  [Official `U319` (`DRC0010J`) `<= 4.7 × 4.7 mm` `2 MHz` hot-loop showing tight `CIN`/`COUT`/`L304` placement and single-point `PGND/AGND` star-tie.],
  "assets/ds_layout/periph_rf_xqe_solder_pad.png",
  "Cree CLD-DS83 p. 116 — XQ-E Solder Pad & Stencil",
  [Official `D306` (`1.60 × 1.60 mm`) pad (`0.60 × 1.50 mm`, `0.30 mm` gap) and stencil (`0.50 × 1.20 mm`, `0.40 mm` gap); zero isolated thermal pad.],
  [Official layout guides for flash driver `U319` (`TPS61052.pdf` p. 38) and ceramic flash LED `D306` (`XQEAWT_XLampXQE.pdf` p. 116).],
  max_height: 2.05in,
) <fig-ch03-flash-ds>

#eng_table(
  columns: (0.56fr, 1.32fr, 0.74fr, 0.40fr, 0.34fr, 1.64fr),
  align: (left, left, right, right, center, left),
  text-size: 7.3pt,
  inset: (x: 3.8pt, y: 3.0pt),
  caption: [Exact placement coordinates (`placement_spec.json`) for the rear CSI-2 camera receptacle, power/sequencer ICs, and `2 MHz` flash subsystem.],
  [RefDes], [MPN / Role], [X, Y (mm)], [Rot], [Side], [Key Placement & Datasheet Rule],
  [`J304`], [`TE 1-1734248-5` 15-pos CSI-2], [`26.00, 44.00`], [`0°`], [`F`], [*Locked*; `100 Ω` diff pairs over `In1` `GND`; `>= 10 mm` Z clear],
  [`U317`], [`TPS7A2033PDBVR` `CAM_3V3` LDO], [`41.00, 42.50`], [`0°`], [`F`], [`7 µVrms` `300 mA` low-noise LDO beside `J304`],
  [`U318`], [`SN74LVC1G97DBVR` `CAM_PWUP`], [`46.50, 42.50`], [`0°`], [`F`], [`>= 100 ms` power-up delay (`C367` `43.50, 48.50`; `R374` `46.50, 45.50`)],
  [`U319`], [`TPS61052DRCT` Flash Boost], [`36.00, 34.50`], [`0°`], [`F`], [`C351` `(34.50, 38.50)` `4.27 mm`; star-tie `PGND`/`AGND`; `GND` EP],
  [`L304`], [`SRN4018-2R2M` (`2.2 µH` Flash)], [`41.50, 34.50`], [`0°`], [`F`], [`5.50 mm` c-to-c from `U319`; short wide `SW` pour],
  [`D306`], [`XQEAWT-4000K-1A` Flash LED], [`30.50, 35.00`], [`0°`], [`F`], [*Locked* CAD `(25.5, 42.0)`; no isolated EP — pour `VOUT`/`LED`],
) <tab-ch03-camera-placements>

== Environmental Sensors (`U320–U322`) & Side Controls (`SW300–SW305`, `D307–D313`)

=== `U320` (`LIS2DTW12TR` MEMS Accelerometer & Temperature Sensor)

`U320` (`LIS2DTW12TR`, ST `DS12825 Rev 4`, `LGA-12L` `2.0 ± 0.1 × 2.0 ± 0.1 × 0.70 mm` max, `0.50 mm` pitch) is placed on `F.Cu` at `(16.00, 88.00)` (`rot = 0°`), positioned inside a mechanically rigid interior PCB region away from corner mounting bosses (`MH1–MH4`), side-button actuation flex (`SW300–SW304`), and high-dissipation power switchers so neither PCB-flex strain shifts the factory-trimmed zero-g offset nor local self-heating biases the embedded `0.8 °C` temperature sensor (`LIS2DTW12.pdf` pp. 1, 18, 56; ST `TN0018` J-STD-020 reflow). Place `C358` (`10 µF`), `C359` (`100 nF` on Pin 9 `VDD`), and `C360` (`100 nF` on Pin 10 `VDD_IO`) immediately adjacent to the package, hard-tie Pin 7 (`RES`) to `GND`, and tie Pin 2 (`CS`) to `VDD_IO` (`+3V3_MCU`) for I2C mode (`LIS2DTW12.pdf` pp. 19–20, Fig. 6 & Table 12).

=== `U321` (`OPT4001DTSR` ALS on `B.Cu` with `±45°` FOV Clear Ring)

`U321` (`OPT4001DTSR`, TI `SBOS993A`, `DTS0008A` `SOT-5X3-8` `2.1 × 1.9 × 0.60 mm` max, `0.50 mm` pitch) is mechanically locked on *`B.Cu`* at `(75.00, 8.00)` (`rot = 0°`; CAD `(-19.0, 69.0)`), satisfying the `<= 1.10 mm` `B.Cu` display-side height budget (`0.60 mm` package) while pointing its top-looking `0.30 × 0.38 mm` active optical die (`0.39 mm` from package edge, Fig. 9-3) directly into the `+Z` front bezel glass aperture sealed by the V3.6b black Poron light-seal O-ring (`Part 22`).

#_callout("CRITICAL OPTICAL RULE — OPT4001 B.Cu ±45° FOV & >= 2× Neighbor-Height Keepout", kind: "info")[
  Per TI `OPT4001.pdf` (`SBOS993A` pp. 35–39, Sec. 9.2.1.1.1, 9.2.1.2.2, 9.5.1, Figs. 9-3 & 9-11), the bezel aperture must provide `>= ±35°` (*target `>= ±45°`*) unobstructed FOV without grills or light pipes, and any neighboring component on the *same PCB side (`B.Cu`)* must sit at a distance of *at least `2×` its own height* to eliminate secondary optical reflections (or place decoupling on the opposite PCB side). *Verified in V2 `placement_spec.json`:* with Zone 1 cleared to `0` `B.Cu` parts, the nearest `B.Cu` neighbor to `U321` `(75.00, 8.00)` is `R423` at `(90.50, 21.00)` — *`20.23 mm` center-to-center (`16.75 mm` courtyard gap)* — guaranteeing a completely obstacle-free `> 16.7 mm` `B.Cu` optical ring for both `±45°` FOV and flat Poron O-ring seating!
]

Additional `OPT4001` assembly & footprint rules (`SBOS993A` pp. 5, 34–35, 38–41, 48–50): place `C361` (`100 nF`) on the opposite side (`F.Cu`) directly behind `U321` during manual routing polish so `B.Cu` remains bare; shield `SDA`/`SCL` from nearby frontlight switching traces; enforce `<= 3` J-STD-020 reflow cycles, *never* expose `> 105 °C` long-term (prevents optical mold discoloration and spectral drift), discard if removed (never reattach), and thoroughly clean flux/debris from the optical face. *Datasheet pad-style transparency:* `DTS0008A` (`8` pads `0.72 × 0.30 mm` @ `0.50 mm` pitch, `1.72 mm` span, `0.125 mm` stencil) contains a minor internal discrepancy — Sec. 9.5.1 (p. 39, mainly targeting PicoStar) recommends SMD pads whereas the `DTS0008A` mechanical drawing (p. 49) specifies *NSMD (Preferred)*; follow `p. 49` NSMD for `SOT-5X3-8` under IPC-610 BTC inspection.

=== `U322` (`DRV5032FADBZR` Hall Cover Sensor on `B.Cu`)

`U322` (`DRV5032FADBZR`, TI `SLVSDC7H`, `DBZ0003A` `SOT-23-3` `2.92 × 2.37 × 1.12 mm` max, `0.95 mm` pitch; omnipolar `20 Hz` push-pull `B_OP = ±3.0 mT` typ / `±4.8 mT` max, `B_RP = ±1.5 mT` typ / `±0.5 mT` min) is mechanically locked on *`B.Cu`* at `(4.50, 72.00)` (`rot = 0°`; CAD `(51.5, 5.0)`) along the front folio-cover magnet perimeter. *Display-cavity clearance note:* although `DBZ0003A`'s `1.12 mm` maximum package height exceeds the nominal `1.10 mm` under-display ceiling by `0.02 mm`, `U322` sits strictly *outboard of the `VD1405-FOH` display outline (`X_min = 5.10 mm`)* inside the `1.60 mm` bezel midframe gap (`+0.48 mm` Z margin). Because `DRV5032` senses magnetic flux *perpendicular* to the package top (`Z`-axis, Fig. 7-1) and fields pass freely through non-ferromagnetic PCB, plastic, and aluminum, keep ferromagnetic screws/hardware and high-current inductors strictly away from `U322` (`DRV5032.pdf` pp. 6, 11–12, 21, 30–32). *Verified in V2 `placement_spec.json`:* the closest power inductor anywhere on the PCB is `L1` at *`44.10 mm`*, followed by `L210` (`46.70 mm`), `L200` (`47.94 mm`), `L211` (`50.20 mm`), `L304` (`52.68 mm`), `L300` (`58.01 mm`), `L301` (`62.70 mm`), `L303` (`84.04 mm`), and `L302` (`89.33 mm`) — providing `~3×` margin over the `>= 15 mm` stray-field clearance target! Pair `U322` with inline `B.Cu` ESD clamp `D312` (`(8.50, 71.00)`, `4.12 mm` c-to-c) and `C362` (`220 nF` `>= 0.1 µF` bypass; relocate `C362` directly behind `(4.5, 72.0)` on `F.Cu` during manual routing polish). `DBZ0003A` uses three `1.30 × 0.60 mm` NSMD pads at `0.95 mm` pitch (`2.10 mm` span).

=== `SW300–SW305` (`EVQP7A01P`) & `D307–D313` (`ESD441DPYR` Inline on `B.Cu`)

All six physical side buttons (`SW300–SW304` at `Y = 79.00, 85.50, 92.00, 98.50, 105.00 mm` on a uniform `6.50 mm` pitch, plus camera shutter `SW305` at `Y = 138.50 mm`) are mechanically locked flush along the left (`+X` CAD / KiCad `X = 2.25 mm`) board edge on `F.Cu` (`rot = -90°`):

- *Edge-Shear Retention (`EVQP7A01P.pdf` `ANCTB21E` pp. 1, 2, 4):* Because Panasonic `EVQP7A01P` (`3.5 × 2.9 × 1.35 mm`, `2.2 N` push force, `0.2 mm` travel, `30 N` 1-min push strength) uses *straight terminals with zero locating bosses*, mount every switch strictly flush to the PCB edge per the reference PWB land pattern (`5.0 ± 0.1 mm` overall span, `2.2 ± 0.1 mm` inner gap, `2.5 ± 0.1 mm` depth, `0.4 ± 0.1 mm` front setback, `1.1 ± 0.1 mm` actuator overhang) with full solder fillets on all four pads to resist lateral push-shear. Reflow peak `<= 260 °C` (`230 °C` for `40 ± 10 s`); operating range `-20` to `+70 °C` (isolated from hot power switchers).
- *Inline `B.Cu` `±30 kV` ESD Clamps (`ESD441.pdf` `SLVSH26C` pp. 1, 4, 10–11, 17–19):* `D307–D311` and `D313` (`ESD441DPYR`, `DPY0002A` `DFN1006`, `1.0 × 0.6 × 0.45 mm` max — well below the `1.10 mm` `B.Cu` limit) sit inline on *`B.Cu`* at `X = 5.80 mm` matching each switch's exact `Y` coordinate (`3.55 mm` center-to-center / `1.15 mm` courtyard gap; V2 relocates `R250` THT pads to `(10.50, 108.50)` `rot = 0°`, `5.86 mm` clear of `D311` for `0` cross-side THT pad hits), while `D312` sits on `B.Cu` at `(8.50, 71.00)` guarding `U322`. Route each switch signal via a short micro-via straight onto its `ESD441DPYR` pad *ahead* of the `1 kΩ` series RC resistor (`R350–R358`, `R375`), with a direct low-inductance via from the cathode/`GND` pad straight into `In1` `GND` (`±30 kV` IEC 61000-4-2, `6 A` `8/20 µs`, `1.0 pF` typ, `R_DYN = 0.1 Ω`, `V_CLAMP = 7.6 V @ 16 A TLP`, `2 GHz` `-3 dB` BW). *Land pattern note:* TI `SLVSH26C` pp. 17–19 specifies *Solder Mask Defined (SMD) pads preferred* (`2× 0.30 × 0.50 mm` pads, `0.65 mm` nominal lead pitch, `0.07 mm` mask overlap, `0.10 mm` stencil, plugged/filled POFV vias under paste).

#_fig_pair(
  "assets/ds_layout/periph_rf_lis2dtw12_lga12.png",
  "ST DS12825 p. 56 — Fig. 18 LIS2DTW12 LGA-12L",
  [Official `U320` (`2.0 × 2.0 × 0.70 mm`, `0.50 mm` pitch) mechanical & pad data (follow ST `TN0018` low-stress reflow).],
  "assets/ds_layout/periph_rf_drv5032_layout.png",
  "TI SLVSDC7H p. 21 — Fig. 8-7 DRV5032 Layout",
  [Official `U322` (`DBZ0003A` `SOT-23-3`) layout showing immediate `>= 0.1 µF` bypass (`C362 = 220 nF`) and Z-axis sensing face.],
  [Official package/layout references for `U320` (`LIS2DTW12.pdf` p. 56) and `U322` (`DRV5032.pdf` p. 21).],
  max_height: 2.05in,
) <fig-ch03-imu-hall>

#_fig_pair(
  "assets/ds_layout/periph_rf_opt4001_optical_pos.png",
  "TI SBOS993A p. 35 — Fig. 9-3 OPT4001 Optical Die",
  [Exact `0.30 × 0.38 mm` active optical sensor position (`0.39 mm` from package edge) for bezel aperture and Poron O-ring alignment.],
  "assets/ds_layout/periph_rf_opt4001_sot5x3_layout.png",
  "TI SBOS993A p. 40 — Fig. 9-11 SOT-5X3 Layout",
  [Official `U321` board layout (`0.50 mm` pitch, shielded I2C, opposite-side `100 nF` bypass preserving the `B.Cu` `>= 2×` reflection keepout).],
  [Official optical alignment and board-layout diagrams for `U321` (`OPT4001.pdf` pp. 35, 40).],
  max_height: 2.05in,
) <fig-ch03-opt4001>

#_fig_pair(
  "assets/ds_layout/periph_rf_evqp7a01p_land.png",
  "Panasonic ANCTB21E p. 2 — EVQP7A01P Land Pattern",
  [Official edge-mount PWB land pattern (`5.0 × 2.5 mm`, `0.4 mm` setback, `1.1 mm` knob overhang, no boss) for `SW300–SW305`.],
  "assets/ds_layout/periph_rf_esd441_dpy_land.png",
  "TI SLVSH26C p. 18 — DPY0002A SMD Land Pattern",
  [Official `ESD441DPYR` (`DFN1006`, SMD pads preferred, `0.07 mm` mask overlap, `0.10 mm` stencil) for `D307–D313` on `B.Cu`.],
  [Official land patterns for side switches `SW300–SW305` (`EVQP7A01P.pdf` p. 2) and inline ESD clamps `D307–D313` (`ESD441.pdf` p. 18).],
  max_height: 2.05in,
) <fig-ch03-sw-esd>

#eng_table(
  columns: (0.56fr, 1.30fr, 0.74fr, 0.42fr, 0.34fr, 1.64fr),
  align: (left, left, right, right, center, left),
  text-size: 7.3pt,
  inset: (x: 3.8pt, y: 3.0pt),
  caption: [Exact placement coordinates (`placement_spec.json`) for Zone 2 environmental sensors (`U320–U322`), side tactile switches (`SW300–SW305`), and inline `B.Cu` `ESD441DPYR` clamps (`D307–D313`).],
  [RefDes], [MPN / Role], [X, Y (mm)], [Rot], [Side], [Key Placement & Verification Metric],
  [`U320`], [`LIS2DTW12TR` 3-Axis IMU], [`16.00, 88.00`], [`0°`], [`F`], [Rigid low-stress interior; `RES→GND`, `CS→VDD_IO`],
  [`U321`], [`OPT4001DTSR` Ambient Light], [`75.00, 8.00`], [`0°`], [`B`], [*Locked* `0.60 mm` H; nearest `B.Cu` `R423` `20.23 mm` (`±45°` clear)],
  [`U322`], [`DRV5032FADBZR` Hall Cover], [`4.50, 72.00`], [`0°`], [`B`], [*Locked* `1.12 mm` outboard `X_min=5.10`; nearest inductor `L1` `44.10 mm`],
  [`SW300`], [`EVQP7A01P` (`PAGE_PREV_N`)], [`2.25, 79.00`], [`-90°`], [`F`], [*Locked* edge flush; full 4-pad fillets (no boss)],
  [`SW301`], [`EVQP7A01P` (`PAGE_NEXT_N`)], [`2.25, 85.50`], [`-90°`], [`F`], [*Locked* `6.50 mm` pitch; `3.55 mm` c-to-c to `D308`],
  [`SW302`], [`EVQP7A01P` (`VOL_DOWN_N`)], [`2.25, 92.00`], [`-90°`], [`F`], [*Locked* `6.50 mm` pitch; `3.55 mm` c-to-c to `D309`],
  [`SW303`], [`EVQP7A01P` (`VOL_UP_N`)], [`2.25, 98.50`], [`-90°`], [`F`], [*Locked* `6.50 mm` pitch; `3.55 mm` c-to-c to `D310`],
  [`SW304`], [`EVQP7A01P` (`POWER_SW_PB_N`)], [`2.25, 105.00`], [`-90°`], [`F`], [*Locked* zero-bleed power switch; `3.55 mm` to `D311`],
  [`SW305`], [`EVQP7A01P` (`CAM_SHUTTER_N`)], [`2.25, 138.50`], [`-90°`], [`F`], [*Locked* south action button; `3.55 mm` to `D313`],
  [`D307–311`], [`ESD441DPYR` (`SW300–304`)], [`5.80, 79–105`], [`0°`], [`B`], [Inline `1.15 mm` cy gap ahead of `1 kΩ`; `0.45 mm` H; SMD pads],
  [`D312`], [`ESD441DPYR` (`COVER_INT_N`)], [`8.50, 71.00`], [`0°`], [`B`], [Inline `4.12 mm` c-to-c (`1.37 mm` cy gap) to `U322`],
  [`D313`], [`ESD441DPYR` (`SW305` ESD)], [`5.80, 138.50`], [`0°`], [`B`], [Inline `3.55 mm` c-to-c (`1.15 mm` cy gap) to `SW305`],
) <tab-ch03-sensor-sw-placements>

== Zones 1 & 2 Pre-Routing Audit & Manual Polish Checklist

@tab-ch03-audit consolidates the quantitative V2 sign-off metrics verified directly against `placement_spec.json` alongside the targeted manual-routing polish actions to execute in KiCad Pcbnew prior to copper routing (under the project's strict manual-routing policy).

#eng_table(
  columns: (1.20fr, 1.05fr, 1.45fr, 0.56fr),
  align: (left, left, left, center),
  text-size: 7.3pt,
  inset: (x: 3.8pt, y: 3.0pt),
  caption: [Zones 1 & 2 V2 quantitative placement verification and manual-routing polish checklist.],
  [Invariant / Check], [Measured (`placement_spec` V2)], [Datasheet / Project Requirement], [Status],
  [`U300` Non-GND EPAD + `PBKG`], [`VN_N16V` (`-16 V`) island], [NEVER `GND` (`SLVSAQ8G` pp. 5–7, 52)], verdict_badge("CRITICAL"),
  [`U300` `L300`/`L301`, `D301`, `R301–304`], [`9.39/9.19`, `D301` `4.23`, `FB` `5.5–7.1 mm`], [Zero vias `F.Cu`; `>= 0.40 mm` HV (`0.15 mm` pin)], verdict_badge("PASS"),
  [`U307`/`U308` & `TP308`/`TP309`], [`D305` `7.43`, `C333` `4.61`, `TP` `8.3–22.0 mm`], [Tight `1.2 MHz` loops; clear of `U405_ANT`], verdict_badge("PASS"),
  [`U309` ↔ `U405` RF Coexistence], [`75.76 mm` c-to-c (`53.90 mm` gap)], [`>= 50.0 mm` spec; `0` RF keepout violations], verdict_badge("PASS"),
  [`U309` & `U405` All-8-Layer Keepout], [`20.0×7.6` & `23.2×10.7 mm`], [All 8 layers clear; `GND` stitch `<= 3.0 mm`], verdict_badge("PASS"),
  [`U309` SDIO & `J304` CSI-2 SI], [Unbroken `In1` `GND` corridor], [SDIO `50 Ω ±1.27 mm`; CSI-2 `100 Ω <= 0.15 UI`], verdict_badge("PASS"),
  [`U319` (`TPS61052`) Flash Loop], [`C351` `4.27`, `L304` `5.50`, `D306` `5.52 mm`], [`2 MHz` compact hot-loop + `VOUT`/`LED` pours], verdict_badge("PASS"),
  [`U321` (`OPT4001`) `B.Cu` FOV Ring], [Nearest `B.Cu` `R423` `20.23 mm`], [`±45°` FOV & `>= 2×` height (`SBOS993A` p. 39)], verdict_badge("PASS"),
  [`U322` (`DRV5032`) Margin & Z-Clear], [Nearest `L1` `44.10 mm`; `X<5.10 mm`], [`>= 15 mm` stray-field; outboard of `VD1405-FOH`], verdict_badge("PASS"),
  [`SW300–305` → `D307–311, D313`], [`3.55 mm` c-to-c; `R250` `5.86 mm` clear], [Inline `B.Cu` ahead of `1 kΩ`; `0` THT hits], verdict_badge("PASS"),
  [Zone 1 + Zone 2 Test Points], [`36 / 36` TPs on `F.Cu` (`0` on `B.Cu`)], [`100%` top-side bench probe accessibility], verdict_badge("PASS"),
  [Manual Routing Polish (3 items)], [`C361`/`C362`, `C375`/`C377`, `X=80` fence], [Pull opposite-side `F.Cu` decaps behind `U321`/`U322`, `C375/R378` & `C377/R390` `< 2.5 mm` of `U301`/`U328`, `<= 3 mm` via fence west of `U405`], verdict_badge("PENDING"),
) <tab-ch03-audit>
