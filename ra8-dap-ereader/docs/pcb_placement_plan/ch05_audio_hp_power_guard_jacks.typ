// ============================================================================
// RA8 Dual-Domain E-Reader & Digital Audio Player (Rev 1.0)
// Datasheet-Backed PCB Placement & Floorplan Guide
// Chapter 5: Headphone Amplifiers, ±12 V Switcher, Guard Relays, ADC & Jacks (Zone 6)
// ============================================================================
#import "template.typ": chapter_header, eng_table, verdict_badge, col-navy, col-slate, col-muted, col-rule, col-bg, col-warn-bg, col-warn-bd, col-warn-fg, col-info-bg, col-info-bd, col-info-fg, col-fail-bg, col-fail-bd, col-fail-fg

// --- Chapter-local styling helpers (built strictly from standard Typst + imported palette) ---
#let _ch5-callout(title, fg, bg, bd, body) = block(
  width: 100%,
  breakable: true,
  above: 0.65em,
  below: 0.75em,
  fill: bg,
  stroke: (left: 2.2pt + fg, top: 0.5pt + bd, right: 0.5pt + bd, bottom: 0.5pt + bd),
  radius: 2pt,
  inset: (x: 9pt, y: 6.5pt),
  {
    block(below: 0.3em, sticky: true,
      text(size: 8.2pt, weight: "bold", fill: fg, tracking: 0.04em)[#upper(title)]
    )
    set text(size: 8.6pt, fill: col-navy)
    set par(leading: 0.52em)
    body
  },
)

#let _ch5-crop-card(img_path, tag, subcap, max_h: 2.25in) = block(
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
          align(left, text(size: 6.9pt, weight: "bold", fill: col-slate, tracking: 0.05em)[#tag]),
        )
        block(
          width: 100%,
          inset: 4pt,
          align(center + horizon, image(img_path, width: 100%, height: max_h, fit: "contain")),
        )
      },
    )
    v(2pt)
    align(center, text(size: 7.7pt, fill: col-muted, style: "italic", subcap))
  },
)

#let _ch5-crop-pair(img1, tag1, sub1, img2, tag2, sub2, caption: none, max_h: 2.25in) = {
  let g = grid(
    columns: (1fr, 1fr),
    column-gutter: 8pt,
    align: top,
    _ch5-crop-card(img1, tag1, sub1, max_h: max_h),
    _ch5-crop-card(img2, tag2, sub2, max_h: max_h),
  )
  if caption != none {
    figure(kind: image, caption: caption, g)
  } else {
    block(width: 100%, breakable: false, above: 0.55em, below: 0.65em, g)
  }
}

#chapter_header(
  5,
  "Headphone Power, Composite Amps, Guard Relays & Jacks",
  sheets: "Zone 6 (Z6_HP_JACKS) · P21 (audio_headphones.kicad_sch) & P22 (audio_hp_guard_jacks_adc.kicad_sch)",
  summary: [
    Zone 6 (`Z6_HP_JACKS`) occupies the southeast audio output bay (`266` placed components in V2.1: `207` `F.Cu`, `59` `B.Cu`, `25/25` test points on `F.Cu`, `0` cross-side POFV thermal-EP `B.Cu` hits), visible through the enclosure's vapor-polished clear PMMA rear showcase window (`F.Cu` height budget `<= 6.5 mm`, `B.Cu <= 1.1 mm`). It houses dual-tier balanced headphone amplification—`U425`/`U426` (`OPA1622IDRCR`, *Non-GND EP -> `-5V0_AUDIO`*) for ultra-low-noise IEM drive and `U427`/`U428` (`OPA1656IDR`) driving `8× BUF634AIDDAR` (`U429`–`U436`, *Non-GND EP -> `-12V0_HP`*, `13× Ø0.254 mm` POFV vias, insulating chassis TIM, rail-matched `C525`–`C532` corridor) for high-current desktop drive—powered by `U437` (`LT8582EDKD#TRPBF` + `L407`/`L408`/`L409`/`D400`/`D401`/`C459`/`C461`) isolated `29.83 mm` from `U415`. South of the amp bank, the `6× Omron G6K-2F-Y` showcase relay row (`K405`, `K400`–`K404`, exact `10.00 mm` pitch) feeds hard-locked bottom-edge jacks `J401` (`3.5 mm` SMT TRRS) and `J402` (`4.4 mm` thru-hole Pentaconn), protected by DC/OC guard comparators (`U441`/`U442` w/ `C537`/`C538`, `U454`), `INA180A2` Kelvin current sense (`U453`/`R530`/`C505`), `8× PESD18VF1BL` inline ESD diodes (`2.25–3.16 mm` to real jack pads), passive moisture-sense ADC channels (`D421`/`R572`/`C521`/`R573`/`C522` + local `TP460`/`TP461`), and the `U450` (`TLV320ADC5120`) + `MK400` (`IM73A135V01`) capture path.
  ],
) <ch05-audio-hp-jacks>

== Zone 6 Floorplan, Power Islands & Rear-Window Mechanical Envelope

Zone 6 flows north-to-south from `U416`/`U417`'s `DAC_L/R_P/N` differential outputs (`Y = 84.5 mm`) through the IEM and Desktop amplifiers (`Y = 90–114 mm`), across the `6× G6K-2F-Y` relay showcase row (`Y = 120.50 mm`), past the DC/OC guard comparators (`Y = 127–140 mm`), and out the bottom board edge at `Y = 154.0 mm` (`J401`, `J402`, `MK400`). Dedicated `In6.Cu` islands (`stackup_and_bounds.json`) keep high-current headphone rails isolated from low-level analog stages:
- *`+12V0_HP` Island:* `In6.Cu` `[58.2, 101.0, 111.0, 126.8] mm`.
- *`-12V0_HP` Island:* `In6.Cu` `[58.2, 127.5, 111.0, 153.0] mm` (plus isolated local `-12V0_HP` thermal copper pour beneath `U429`–`U436` with `>= 0.25 mm` clearance from GND and `+12V0_HP`).
- *Thermal Pedestals (`mechanical_constraints.json`):* Both `U433`–`U436` (Bank 2 buffers) and `U437` (`LT8582`) couple via `1.00 mm` Shore 00-30 TIM pads (`>= 3.0 W/m·K`) into CNC 6061-T6 unibody pedestals (`R_thetaCA = 4.8 K/W`, `<= 55°C` continuous case target); `U429`–`U432` (Bank 1) bridge thermally via a two-screw `C11000` copper spreader (`notes_audio_hp.json`).

#figure(
  block(
    width: 100%,
    fill: white,
    stroke: 0.6pt + col-rule,
    radius: 2pt,
    inset: 4pt,
    image("assets/diagrams/zone6_hp_jacks.png", width: 100%, height: 2.75in, fit: "contain"),
  ),
  caption: [Zone 6 (`Z6_HP_JACKS`) V2 `F.Cu` placement map from `placement_spec.json`. Amber-bordered packages mark all 10 Zone 6 *Non-GND Exposed Pads*: `U425`/`U426` (`-5V0_AUDIO`) and `U429`–`U436` (`-12V0_HP`). Eastern switcher bay (`U437` + `L407`/`L408`/`L409`/`D401`) sits `29.83 mm` from `U415`; `K405`/`K400`–`K404` form the `10.00 mm`-pitch rear-window showcase row feeding locked bottom jacks `J401` and `J402`.],
) <fig-zone6-map>

== IEM Stage (`U425`/`U426` `OPA1622`) & Desktop Gain Stage (`U427`/`U428` `OPA1656`)

=== `U425` & `U426` (`OPA1622IDRCR`) — CRITICAL Non-GND Exposed Pad

`U425` (Left) at `(67.50, 97.00)` and `U426` (Right) at `(67.50, 105.00)` (both `0.0°` `F.Cu`, `VSON-10` `DRC0010J`, `3.0 × 3.0 mm`, `R_thetaJA = 47.6 °C/W`, `R_thetaJC_bot = 4.1 °C/W`, TSD `175°C` disable / `160°C` re-enable; `OPA1622IDRCR.pdf` SBOS727B pp. 3, 14–16, 26, 35–36) provide the dedicated low-noise `±5 V` balanced IEM drive.

#_ch5-callout(
  "CRITICAL NON-GND EXPOSED PAD — U425 & U426 (OPA1622IDRCR) PIN 11 -> -5V0_AUDIO",
  col-fail-fg, col-fail-bg, col-fail-bd,
  [
    *NEVER TIE `U425`/`U426` THERMAL PAD PIN 11 TO GND!* On the `OPA1622` `DRC` VSON-10 package, Pin 11 (`1.65 × 2.40 mm` EP) is internally bonded to the silicon substrate (`VEE = V- = -5V0_AUDIO`) (`SBOS727B` p. 3, §7.3.1 p. 15, §10.1 & Fig. 60 p. 26). Stitch `Ø0.20–0.25 mm` POFV vias (`80%` paste coverage, `0.125 mm` stencil, NSMD pads preferred) *exclusively* to an isolated `-5V0_AUDIO` pour connected to the `In6.Cu` `-5V0_AUDIO` island. Independently, connect *Pin 3 (`GND`)* via a short, low-impedance trace straight to Quiet Analog GND because both internal enable logic and internal compensation capacitors reference Pin 3 for AC PSRR (`§7.1, §7.3.4`).
  ],
)

- *Compact Feedback, Decoupling & Gain Switching:* V2.1 places all four `0.1 µF` bypasses tightly along the west flank of their parent IEM amps: `C462` `(63.80, 98.75)` (`4.09 mm`) & `C463` `(63.80, 95.50)` (`3.99 mm`) at `U425`, and `C464` `(63.80, 103.50)` (`3.99 mm`) & `C465` `(63.55, 106.50)` (`4.22 mm`) at `U426`. Gain resistors `R463`–`R470` are offset completely clear of the `-5V0_AUDIO` POFV thermal via arrays (`R463` moved to `F.Cu` `(67.50, 86.00)`; `R467`–`R469` offset `>= 2.50 mm` off `U426`'s EP center on `B.Cu`), flanked west by PhotoMOS gain switches `U446` `(58.00, 92.00)` `90°` and `U449` `(56.00, 103.00)` `90°` (`AQY212GSX`) to keep feedback loop stray capacitance `< 2 pF` (`ch09_audio_headphone_amps.typ` L192, L266). Route `IEM_L/R_P/N` symmetrically (`>= 0.25 mm` from `±12 V` switching traces) straight into `K402`/`K403`.

=== `U427` & `U428` (`OPA1656IDR`) Desktop Voltage-Gain Drivers

`U427` (Left) at `(67.50, 90.00)` and `U428` (Right) at `(75.50, 90.00)` (both `0.0°` `F.Cu`, `SOIC-8` `D0008A`, `3.9 × 4.9 mm`, `1.27 mm` pitch, `R_thetaJA = 119.9 °C/W`, copper leadframe with no thermal pad; `OPA1656IDR.pdf` SBOS901C pp. 5, 17, 27–28) sit directly south of `U416`/`U417` and immediately north of the `8× BUF634A` bank:
- *High-Z FET Input Guarding & Local Bypasses:* Because `OPA1656` exhibits `10 pA` FET input bias and input pins dominate RF rectification (`§7.3.3` p. 17), keep `+IN`/`-IN` shortest and far from `V+`/`V-` and outputs (perpendicular crossings only), place `R475`/`R478`/`R485` (`U427`) and `R481`/`R484`/`R486` (`U428`) directly underneath on `B.Cu`, consider a driven low-Z guard ring around summing nodes, and bake at `85°C` for `30 min` if aqueous-washed (`§8.4.1` p. 27). V2.1 places all four `0.1 µF` bypasses locally at their parent op-amps: `C466` `(62.00, 92.45)` (`6.02 mm`) & `C467` `(62.75, 90.00)` (`4.75 mm`) west of `U427`, and `C468` `(80.25, 89.20)` (`4.82 mm`) & `C469` `(81.00, 91.75)` (`5.77 mm`) east of `U428`. Connect wide supply/output copper traces for leadframe heat spreading (`§8.4.1.1`).

#_ch5-crop-pair(
  "assets/ds_layout/audio_hp_opa1622_layout_example.png",
  "OPA1622IDRCR (SBOS727B p. 26, Fig. 60)",
  [`U425`/`U426` VSON-10: `VEE` (`-5V0_AUDIO`) thermal pad pour (NEVER GND), Pin 3 Quiet GND, tight bypasses.],
  "assets/ds_layout/audio_hp_opa1656_layout_example.png",
  "OPA1656IDR (SBOS901C p. 28, Fig. 8-13)",
  [`U427`/`U428` SOIC-8: symmetric `V+/V-` `0.1 µF` decoupling, tight `R_F/R_G` at pins 2/6, isolated inputs.],
  caption: [TI board layout guidelines for the dual-tier headphone gain stages: `U425`/`U426` (`OPA1622IDRCR`) and `U427`/`U428` (`OPA1656IDR`).],
  max_h: 2.20in,
) <fig-ch5-opa1622-1656>

== `8× BUF634AIDDAR` Desktop Buffer Bank (`U429`–`U436`), Rail-Matched `C525`–`C534` & `U452`

Eight paralleled `BUF634AIDDAR` high-current unity-gain buffers (`2` per balanced leg: `L+`, `L-`, `R+`, `R-`) form a symmetric `2 × 4` thermal matrix (`6.20 mm` X-pitch, `13.00 mm` Y-row pitch, all `90.0°` `F.Cu`):
- *Bank 1 (North Row, `Y = 97.00 mm`):* `U429` `(76.20, 97.00)`, `U430` `(82.40, 97.00)`, `U431` `(88.60, 97.00)`, `U432` `(94.80, 97.00)` — thermally bridged via the two-screw `C11000` copper spreader. At `rot = 90°`, Pin 7 (`+12V0_HP`) faces NORTH (`Y = 94.53 mm`) and Pin 4 (`-12V0_HP`) faces SOUTH (`Y = 99.47 mm`).
- *Bank 2 (South Row, `Y = 110.00 mm`):* `U433` `(76.20, 110.00)`, `U434` `(82.40, 110.00)`, `U435` `(88.60, 110.00)`, `U436` `(94.80, 110.00)` — coupled via *electrically insulating* Shore 00-30 TIM (`>= 3.0 W/m·K`, `>= 5 kV/mm` dielectric) to the `24.4 × 4.8 mm` wall-anchored CNC 6061-T6 unibody pedestal (`notes_audio_hp.json`). At `rot = 90°`, Pin 7 (`+12V0_HP`) faces NORTH (`Y = 107.53 mm`) and Pin 4 (`-12V0_HP`) faces SOUTH (`Y = 112.47 mm`).

#_ch5-callout(
  "CRITICAL NON-GND EXPOSED PAD & TIM INSULATION — U429–U436 (8× BUF634AIDDAR) PIN 9 -> -12V0_HP",
  col-fail-fg, col-fail-bg, col-fail-bd,
  [
    1. *Live Package Verification (BOM Alert):* Although the TI datasheet file is named `BUF634AIDR.pdf` (`SBOS948F`), the live BOM and PCB mandate *`8× BUF634AIDDAR` (`HSOIC-8 PowerPAD DDA0008B`, `R_thetaJA = 41.3 °C/W`, `R_thetaJC_bot = 5.3 °C/W`, TSD `180°C/160°C`)* — NEVER unpadded SOIC-8 `D` (`122.9 °C/W`, which hits `165.7°C` thermal shutdown on `16 Ω` sine; ignore legacy `BUF634AIDR` string in older mechanical snapshots).
    2. *Non-GND PowerPAD (`-12V0_HP`):* Pin 9 (`2.95 × 4.90 mm` copper / `2.71 × 3.40 mm` mask opening, `DDA0008B` p. 38) is internally shorted to `V-` (`-12V0_HP`) (`SBOS948F` p. 3 fn. 1, §11.1.2 & Fig. 11-1 p. 22). Short Pin 1 (`BW`), Pin 4 (`V-`), and Pin 9 directly to `-12V0_HP`.
    3. *`13× Ø0.254 mm` POFV Via Array:* Place `13` staggered `Ø0.254 mm` (`0.010 in`) POFV resin-plugged, copper-capped thermal vias (`0.89 mm` X / `0.732 mm` Y pitch) under *each* buffer's EP, connected *`360°` solid (NO thermal relief spokes)* exclusively into an isolated `-12V0_HP` thermal pour (`>= 0.25 mm` clearance from GND and `+12V0_HP`).
    4. *Electrically Insulating Chassis TIM:* Because the PowerPAD and backside thermal pour sit at `-12V0_HP` (not chassis GND), the `1.00 mm` Shore 00-30 TIM mating `U433`–`U436` to the grounded aluminum CNC pedestal and `C11000` spreader *MUST be electrically insulating (`>= 5 kV/mm`)* — never use bare graphite or conductive paste.
  ],
)

- *Rail-Matched `C525`–`C532` Corridor (`5.01–5.45 mm` c-to-c) & `C533`/`C534` Bulk:* V2 aligns every `100 nF / 50 V 0603` bypass capacitor directly with its matching supply pin edge so zero `±12 V` rail crossings occur across the central corridor:
  - *`-12V0_HP` Row (`C529`–`C532`):* Placed along the NORTH side of the corridor at `Y = 102.20 mm` (`C529` `(76.20, 102.20)`, `C530` `(82.40, 102.20)`, `C531` `(88.60, 102.20)`, `C532` `(94.80, 102.45)` `90°`), directly facing Bank 1 (`U429`–`U432`) Pin 4 (`-12V0_HP` at `Y = 99.47 mm`) at `5.20–5.45 mm` center-to-center (`~2.73–2.98 mm` pad-to-pad; `<= 5.5 mm` proximity check #29 *PASS*).
  - *`+12V0_HP` Row (`C525`–`C528`):* Placed along the SOUTH side of the corridor at `Y = 104.80 mm` (`C525` `(76.20, 104.80)`, `C526` `(82.40, 104.80)`, `C527` `(88.60, 104.80)`, `C528` `(94.05, 105.05)`), directly facing Bank 2 (`U433`–`U436`) Pin 7 (`+12V0_HP` at `Y = 107.53 mm`) at `5.01–5.20 mm` center-to-center (`~2.73 mm` pad-to-pad; `SBOS948F` §10 p. 20 & Fig. 11-2 p. 23).
  - *Shared Bulk (`C533`/`C534`):* Two `10 µF / 50 V 1210` X7R bulk capacitors `C533` `(84.40, 90.75)` `90°` and `C534` `(88.60, 91.50)` `0°` sit immediately north of Bank 1 downstream of `R534`/`R535` (verify mechanical clearance under the `C11000` spreader at `Y = 97.0 mm` against the V3.6 `4.22 mm` Z-budget) to supply high-slew current bursts in `210 MHz` Wide-BW mode.
- *Ballast Symmetry & Zero POFV EP Collisions (V2.1):* Paired `0.22 Ω` `WSLP0805` ballast resistors sit locally around their buffer pairs with *zero overlap* over any `13× Ø0.254 mm` `-12V0_HP` through-board POFV thermal via array (`R473` `(72.20, 94.55)`, `R474` `(75.90, 86.05)`, `R476`/`R477` `(92.10, 91.30)/(95.05, 92.05)` all on `F.Cu` for Bank 1; `R479` `(72.20, 113.20)` on `F.Cu` and `R480`/`R482`/`R483` `(79.50/85.50/98.00, 110.00)` `90°` on `B.Cu` cleanly nestled inside the inter-IC gaps `>= 2.90 mm` clear of every buffer EP center!), tapping `OPA1656` global feedback (`R475/478/481/484`) strictly *after* the ballast summing junction (`ch09` L288, L309–311). Keep `VIN` (Pin 3) traces short and perpendicular to `±12 V` supply and `VO` buses (`SBOS948F` §11.1.1 p. 21).
- *`U452` (`TMP1075DGKR`, `I2C_PWR` `0x49`) Thermal Cutoff Sensor:* Placed on the Bank-2 thermal axis at `(62.50, 109.50)` `0.0°` `F.Cu` (`13.71 mm` west of `U433`, `VSSOP-8` `DGK0008A`, `±0.25°C` typ, `R_thetaJA = 202.5 °C/W`, `R_thetaJB = 124.4 °C/W`, `16.6 mJ/°C`; `TMP1075DGKR.pdf` SBOS854F pp. 6, 26–27 Fig. 8-3, p. 47) with its `100 nF` bypass `C508` pulled directly west at `(58.20, 109.50)` (`4.30 mm` c-to-c). Extend a continuous solid copper ground thermal bridge directly beneath `U452` toward the `U429`–`U436` hot-zone and `1.00 mm` TIM spreader (keeping high-current ground returns clear of Pin 4 GND to avoid `I2C` ground offset), with `R213/R214 = 2.2 kΩ` on `I2C_PWR` and `R550 = 10 kΩ` on `ALERT`.

#figure(
  grid(
    columns: (1.05fr, 1.05fr, 0.90fr),
    column-gutter: 6pt,
    align: top,
    _ch5-crop-card(
      "assets/ds_layout/audio_hp_buf634a_dda_thermal_vias.png",
      "BUF634AIDDAR (SBOS948F p. 22)",
      [Fig. 11-1: `13× Ø0.254 mm` staggered vias, `360°` solid to `-12V0_HP`.],
      max_h: 2.05in,
    ),
    _ch5-crop-card(
      "assets/ds_layout/audio_hp_buf634a_layout_example.png",
      "BUF634AIDDAR (SBOS948F p. 23)",
      [Fig. 11-2: Close `V+/V-` bypasses & isolated `VIN` routing.],
      max_h: 2.05in,
    ),
    _ch5-crop-card(
      "assets/ds_layout/audio_dac_tmp1075_layout_dgk.png",
      "TMP1075DGKR (SBOS854F p. 27)",
      [Fig. 8-3: Solid copper GND plane thermal bridge to heat source.],
      max_h: 2.05in,
    ),
  ),
  caption: [Datasheet thermal-via, decoupling, and thermal-coupling references for the `8× BUF634AIDDAR` desktop buffer matrix (`U429`–`U436`) and `TMP1075` thermal monitor (`U452`).],
) <fig-ch5-buf634-tmp>

== `U437` (`LT8582EDKD`) `±12V0_HP` Switcher & `L407`/`L408`/`L409` (`XGL4030`/`XGL4020`)

`U437` (`LT8582EDKD#TRPBF`, `DFN-24-1EP`, `4.0 × 7.0 mm`, `0.50 mm` pitch, EP Pin 25 `2.64 × 6.44 mm` = `GND`, `2×5` `Ø0.25 mm` POFV vias into `In1/In3/In5` GND; ADI PDF Akamai WAF-blocked, rules sourced from `ch09_audio_headphone_amps.typ` L48–133, L474–478) sits at the far east edge of Zone 6 at `(102.00, 103.50)` `0.0°` `F.Cu` — *`29.83 mm` from `U415` (`ES9039Q2M`)* (`>= 25.0 mm` proximity check #17 *PASS*), mated to a dedicated `4.8 × 7.4 mm` CNC 6061-T6 pedestal (`Z = 1.95..14.23 mm`) via Shore 00-30 TIM (`>= 3.0 W/m·K`).

- *All Three Switcher Inductors Tightly Consolidated (`L407`, `L408`, `L409`):* `L407` (`XGL4030-682MEC`, `6.8 µH 3.8 A`, Ch1 boost) sits at `(107.20, 96.00)` (`9.13 mm`), `L408` (`XGL4030-682MEC`, Ch2 primary) sits directly east of `U437` at `(107.20, 103.50)` (`5.20 mm`), and `L409` (`XGL4020-682MEC`, `6.8 µH`, Ch2 Cuk/inverting secondary `Net-(D401-A)` -> `-12V0_HP_RAW`) is now tightly consolidated directly south of `L408` at `(107.20, 109.50)` (`7.94 mm <= 9.0 mm` proximity check #13 *PASS*). All three share the `4.0 × 4.0 mm` `XGL4020` pad footprint (`0.98 × 3.40 mm` pads at `2.37 mm` pitch; `XGL4020.pdf` Coilcraft Doc 1529-3 p. 3; `L407`/`L408` `3.0 mm` max Z fits under the `6.5 mm` rear window). *Orient the top bar indicator (start/short winding lead)* directly to high-`dv/dt` switching nodes (`SWA1/SWB1` on `L407`, `SWA2/SWB2` on `L408`, and `node_x/D401-A` on `L409`) so outer turns shield the inner turn for lowest radiated EMI (Doc 1529-3 p. 3).
- *Ch1/Ch2 Hot Loops & Star-Ground Fence (V2.1 Consolidated):* Both Ch1 boost and Ch2 dual-inductor inverting hot loops are completely confined inside `U437`'s eastern bay clear of the Quiet Analog Bay: Ch1 catch Schottky *`D400` (`B340A`)* sits immediately north of `U437` at `(101.25, 93.20)` `90°` `F.Cu` (`10.33 mm <= 13.0 mm` proximity check #32 *PASS*, `6.58 mm` west of `L407`), Ch1 jumper *`R534`* sits at `(100.20, 97.80)` (`5.98 mm` from `U437`; tuck `C460` from `(72.50, 103.50)` beside `D400`/`R534` during Step 5 manual routing), and Ch2 components sit directly south/east (`D401` `(101.25, 109.50)` `6.05 mm`, `C459` `(102.00, 113.20)`, `C461` `(109.45, 114.25)`, `R458` `(97.70, 103.00)`, `R535` `(97.45, 105.00)`, `C515`/`C516` `(107.0/110.5, 99.5/96.0)`). All `B.Cu` components (`R517`/`R518`) clear `U437`'s `2×5` GND POFV thermal vias (`0` EP hits). Return all Ch1/Ch2 switching currents locally to `U437` Pin 25 (`EP GND`) behind a `0.40/0.20 mm` GND via fence before star-joining Quiet Analog GND. PhotoMOS switches `U440`/`U445` straddle the digital-control / `LT_FBX` boundary; logic bypasses `C535` `(71.50, 98.50)` (`U447`) and `C536` `(108.75, 123.50)` (`U456`) sit locally beside their gates.

#figure(
  _ch5-crop-card(
    "assets/ds_layout/audio_hp_xgl4020_land_emi.png",
    "COILCRAFT XGL4020 / XGL4030 (DOC 1529-3, p. 3)",
    [`4.0 × 4.0 mm` outline, `0.98 × 3.40 mm` pads (`2.37 mm` pitch), and bar mark designating start (short) lead for high-`dv/dt` `SW` connection.],
    max_h: 2.25in,
  ),
  caption: [Coilcraft `XGL4020`/`XGL4030` shared land pattern and high-`dv/dt` start-lead EMI orientation rule applied to `L405`, `L407`, `L408`, and `L409`.],
) <fig-ch5-xgl>

== `K400`–`K405` (`6× Omron G6K-2F-Y`) Rear-Window Showcase Relay Row

All six ultra-miniature DPDT gold-clad signal relays (`G6K-2F-Y DC3`, `10.0 × 6.5 × 5.2 mm` body, `9.35 × 10.55 mm` courtyard, `<= 6.5 mm` rear window height budget) form a precision horizontal showcase row at `Y = 120.50 mm` (`CAD Y = -43.50 mm`, all `0.0°` `F.Cu`):
`K405` `(53.00, 120.50)`, `K400` `(63.00, 120.50)`, `K401` `(73.00, 120.50)`, `K402` `(83.00, 120.50)`, `K403` `(93.00, 120.50)`, and `K404` `(103.00, 120.50)`.

- *Exact `10.00 mm` Pitch (`>= 9.2 mm` IR Reflow Minimum):* Per `G6K-2F-Y.pdf` (pp. 6, 9), mounting `G6K-2F` relays side-by-side with their `10.0 mm` gull-wing long sides facing requires `>= 2.7 mm` body-to-body spacing (`>= 9.2 mm` center-to-center pitch for `6.5 mm` bodies) to prevent IR reflow solder shadowing. Our exact *`10.00 mm` center-to-center pitch* (`3.50 mm` body-to-body gap, `+0.80 mm` margin per gap, verified on both `K400`–`K401` and `K405`–`K400` in proximity checks #18–#19 *PASS*) spans `50.00 mm` center-to-center (`56.50 mm` outer body span).
- *`3.2 mm` Coil-to-Contact Isolation & Coil-Side Driver Placement:* At `rot = 0°`, coil pads `A1`/`A2` sit on the *NORTH edge (`Y = 116.70 mm`)* and audio contacts `11`–`24` sit on the *SOUTH edge (`Y = 119.90–124.30 mm`)*, separated by the `-Y` model's `3.2 mm` physical barrier (`1500 VAC` dielectric, `2500 V` `2×10 µs` impulse withstand, `2.2 mm` contact pitch; pp. 1, 3, 6). V2 places `Q400` `(53.00, 113.00)`, `Q401` `(69.50, 109.50)`, `D402` `(57.80, 112.75)`, and Wave-5 coil-step bulk cap `C542` (`10 µF / 50 V`, `(67.50, 113.00)`) strictly *north of `Y = 116.70 mm`* on the coil side (`91 Ω ± 10%` coil, `36.3 mA` each / `217.6 mA` all six at `3.3 V`; verify `+` Pin 1 / `-` Pin 8 polarity!). For the east-end driver/flybacks (`Q402` `(101.50, 128.00)`, `D403` `(104.00, 137.50)`, `D414` `(109.50, 134.00)`), route coil traces around the *east perimeter outside `K404`* (`X >= 108 mm`) up to `Y <= 116.7 mm` (or relocate `Q402`/`D403`/`D414` north of `K404` during Step 5 routing) so zero coil traces ever cross beneath the `3.2 mm` coil-to-contact barrier. Audio bleed array `R504` (`4×100 Ω`, `(79.50, 127.50)`) sits strictly on the south contact side.
- *Transparent `K405`/`K404` Balanced Differential-Pair Routing Note:* Because `K400`–`K404` are mechanically datum-locked to the Enclosure V2.5 rear showcase window (`X = 63..103 mm`), `K405` (`X = 53.00`, switching `J402_L_N`/`R_N`) and `K404` (`X = 103.00`, switching `J402_L_P`/`R_P` and `J401_L_P`/`R_P`) sit `50.00 mm` apart at opposite ends of the row. During Step 5 manual routing, route `J402_L_N`/`R_N` from `K405` cleanly across an inner quiet signal layer (`In2.Cu` or `In4.Cu`, sandwiched between uninterrupted `In1`/`In3`/`In5` GND planes and clear of `U441`/`U442` comparator inputs) to converge with `J402_L_P`/`R_P` before `J402`, length-matching `L+/L-` and `R+/R-` symmetrically—or reassign schematic relay slot indices in a future schematic ECO if co-located `K403`/`K404` pairing is desired.
- *Magnetic & Assembly Controls:* Keep the relay row clear of unshielded inductor flux (`G6K-2F-Y.pdf` p. 5 documents external magnetic sensitivity over `±400..1200 A/m`); enforce *IPC-CC-830 conformal-coating KEEP-OUT* over all six bodies and strictly ban silicone coatings/detergents (p. 9); apply `150–200 µm` stencil paste, `<= 255°C` case reflow peak, `<= 0.1 mm` pad coplanarity, and `1-week` floor life (`<= 30°C / 60% RH`).

#_ch5-crop-pair(
  "assets/ds_layout/audio_hp_g6k_2f_y_land.png",
  "OMRON G6K-2F-Y (p. 6)",
  [Land pattern (`0.8 × 1.8 mm` pads, `7.0 mm` row center), `3.2 mm` coil-to-contact barrier, and Pin `1(+)/8(-)` polarity.],
  "assets/ds_layout/audio_hp_g6k_2f_y_spacing.png",
  "OMRON G6K-2F-Y (p. 9)",
  [Side-by-side mounting precaution mandating `>= 2.7 mm` long-side gap (`>= 9.2 mm` pitch; live board uses `10.00 mm`).],
  caption: [Omron `G6K-2F-Y` mounting footprint, `3.2 mm` coil-to-contact barrier, and mandatory IR-reflow spacing rule for `K400`–`K405`.],
  max_h: 2.05in,
) <fig-ch5-relays>

== Protection & Current-Sense Guard (`U441`/`U442`, `U454`, `U453` + Kelvin `R530`)

=== `U441`/`U442` (`LM339BPWR`) DC-Offset Window Guard & `U454` (`LM393BIDR`) OC Latch

- *`U441` `(61.50, 131.50)` & `U442` `(61.50, 137.30)` (`LM339BPWR`, `TSSOP-14` `PW0014A`, `R_thetaJA = 136.6 °C/W`; `LM339PWR.pdf` SLCS006Z pp. 6, 22 Fig. 8-4):* V2 places each comparator's schematic-paired `0.1 µF` bypass directly on its west flank: *`C537` `(56.50, 131.50)` (`5.00 mm` from `U441`)* and *`C538` `(56.50, 137.80)` (`5.02 mm` from `U442`)* across `VCC` (Pin 3, `+5V0_AUDIO`) and `GND` (Pin 12); in single-supply mode, *NEVER* place a capacitor between Pin 12 and system GND. Prevent output chatter by keeping open-collector `AUDIO_FAULT_N` outputs (Pins 1, 2, 13, 14) strictly non-parallel to inverting inputs (Pins 4, 6, 8, 10) unless separated by a `VCC`/`GND` guard trace. Keep `R493` (`4×22 kΩ`), `R505`–`R516`, `C480`–`C483`, and `BAT54S-7-F` dual series clamps `D405`–`D408` (`DS11005` p. 4) tightly adjacent to protect the `53.44 kΩ` `SENSE_*` nodes inside the IPC-CC-830 conformal-coat keep-in zone (`ch10` L99).
- *`U454` `(86.00, 131.50)` (`LM393BIDR`, `SOIC-8` `D0008A`, `R_thetaJA = 148.5 °C/W`; `LM393BIDR.pdf` SLCS005AH pp. 5, 20 Fig. 7-4):* Decoupled immediately north by its schematic bypass `C539` `(86.00, 127.75)` (`3.75 mm` c-to-c) across Pin 8 (`VCC`) and Pin 4 (`GND`); tie `U454` GND cleanly to `U453` GND to preserve `2.50 A` OC trip accuracy, route `1OUT` (Pin 1) away from `1IN-` (Pin 2) ("Better" in Fig. 7-4), and guard `2OUT` (Pin 7) from `2IN-` (Pin 6). Input filter `R540` (`4.7 kΩ`, `(105.50, 130.00)` `B.Cu` under `U453`) + `C506` `(105.00, 127.00)`, `BAT54JFILM` (`DocID5505` p. 7) diodes `D415` `(89.00, 139.50)` / `D416` `(98.50, 128.00)`, and `Q403` (`BC857B`, `(95.50, 129.00)`) form the regenerative OC latch.

=== `U453` (`INA180A2IDBVR`), `C505` & 4-Wire Kelvin Shunt `R530` (`20 mΩ 1%`)

`U453` (`SOT-23-5` `DBV0005A`, Pinout A: `1=OUT, 2=GND, 3=IN+, 4=IN-, 5=VS`, `50 V/V` gain, `R_thetaJA = 197.1 °C/W`; `INA180A2IDBVR.pdf` SBOS741H pp. 7, 21, 27–28 Fig. 9-7) sits at `(105.50, 130.00)` directly *`4.80 mm` north* of shunt `R530` (`20 mΩ 1%` `CSR1206FK20L0`, `(105.50, 134.80)`, both `0.0°` `F.Cu`) — *`4.80 mm <= 8.0 mm` proximity check #21 PASS* — with its dedicated schematic bypass capacitor *`C505` (`100 nF`)* immediately east at `(108.80, 130.00)` (`3.30 mm` c-to-c) and `26.73 mm` south of `U437`'s high-`dv/dt` switching loop:
- *Strict 4-Wire Kelvin Tap:* Route `IN+` (Pin 3, `VSYS` side) and `IN-` (Pin 4, `VSYS_HP` side) as a symmetric, matched-length differential pair exiting strictly from the *inner edges* of `R530`'s `1206` pads while wide high-current `VSYS`/`VSYS_HP` pours enter strictly from the *outer edges* (`SBOS741H` §9.1.1 p. 21, §9.4.1 p. 27, Fig. 9-7 p. 28). Even `1–2 mΩ` of shared copper trace introduces `5–10%` over-current trip threshold error. Connect `C505` directly across Pin 5 (`VS`) and Pin 2 (`GND`) with an immediate GND via.

#figure(
  grid(
    columns: (1fr, 1fr, 1fr),
    column-gutter: 6pt,
    align: top,
    _ch5-crop-card(
      "assets/ds_layout/audio_hp_lm339_layout_example.png",
      "LM339BPWR (SLCS006Z p. 22)",
      [Fig. 8-4: Direct `VCC–GND` cap (`C537`/`C538`); no Pin-12 cap.],
      max_h: 1.85in,
    ),
    _ch5-crop-card(
      "assets/ds_layout/audio_hp_lm393b_layout_example.png",
      "LM393BIDR (SLCS005AH p. 20)",
      [Fig. 7-4: Route `1OUT` away from `1IN-`; guard `2OUT/2IN-`.],
      max_h: 1.85in,
    ),
    _ch5-crop-card(
      "assets/ds_layout/audio_hp_ina180_kelvin_layout.png",
      "INA180A2 (SBOS741H p. 28)",
      [Fig. 9-7: Inner-pad 4-wire Kelvin sense on `R530` (`20 mΩ`).],
      max_h: 1.85in,
    ),
  ),
  caption: [TI layout references for Zone 6 fault-protection comparators (`U441`/`U442`, `U454`) and Kelvin current-sense monitor (`U453`/`R530`).],
) <fig-ch5-guard>

#_ch5-crop-pair(
  "assets/ds_layout/audio_hp_bat54s_land.png",
  "BAT54S-7-F (DS11005 p. 4)",
  [SOT-23 dual series clamp (`D405`–`D408`, `D420`–`D421`): `C=2.0`, `X=0.8`, `Y=0.9`, `Y1=2.9 mm`; placed *after* series current limiters.],
  "assets/ds_layout/audio_hp_bat54j_land.png",
  "BAT54JFILM (DocID5505 p. 7, Fig. 14)",
  [SOD-323 latch diodes (`D415`–`D416`): `0.86 × 0.54 mm` pads, `1.28 mm` gap, `3.00 mm` span; tight to `U454`/`Q403`.],
  caption: [Schottky clamp and OC-latch diode landing patterns for the Zone 6 protection and moisture-sense networks.],
  max_h: 1.55in,
) <fig-ch5-diodes>

== Audio ADC (`U450`), MEMS Mic (`MK400`), Locked Jacks (`J401`/`J402`), `8× ESD` & Moisture ADC

=== `U450` (`TLV320ADC5120IRTER`) & `MK400` (`IM73A135V01XTSA1`)

`U450` (`120 dB` stereo audio ADC, `I2C 0x4E`, `WQFN-20-1EP` `RTE0020A`, `3.0 × 3.0 × 0.8 mm`, `1.4 × 1.4 mm` EP, `R_thetaJA = 55.9 °C/W`, `R_thetaJC_bot = 16.7 °C/W`; `TLV320ADC5120IRTER.pdf` SBASA58A pp. 4–6, 112, 119–120, 126–128) sits in the southwest capture nook at `(56.00, 145.50)` `0.0°` `F.Cu`, surrounded locally by its entire V2 decoupling and filtering ring:
- *Patched `RTE0020A` L-Shaped Corner Pads & Central Ground Island:* Short all four L-shaped corner `VSS` pads (`5, 10, 15, 20`; `0.575 mm` span, `0.175 mm` leg width, `48.5%` paste reduction, NSMD preferred) and EP Pin 21 (`4× 0.20–0.25 mm` POFV vias, `86%` paste coverage) directly to solid `In1/In3/In5` GND (`|AVSS - VSS| <= 0.2 V`).
- *CRITICAL Zero-Via `VREF`/`MICBIAS` Return (`SBASA58A` p. 120) & Local Decoupling Ring (V2):* `C497` (`1 µF` `MICBIAS`, `(52.20, 144.20)`, `4.02 mm`) and `C498` (`1 µF` `VREF`, `(52.20, 147.20)`, `4.16 mm <= 4.5 mm` proximity check #27 *PASS*) sit directly on `U450`'s west flank so their ground terminals short directly to `AVSS`/central ground on `F.Cu` *WITHOUT vias in that return trace*. Every remaining rail component sits tightly around `U450`: `FB401` (`120 Ω @ 100 MHz`, `(53.20, 150.50)`, `5.73 mm <= 6.5 mm` check #26 *PASS*), `C499`/`C500` (`AREG` `10 µF + 0.1 µF`, `(56.00, 141.80/149.20)` `3.70 mm`), `C501`/`C502` (`DREG` `10 µF + 0.1 µF`, `(59.80, 143.80/147.00)` `4.16 mm`), `C503`/`C504` (`AVDD`/`IOVDD`, `(52.50, 141.00)/(59.80, 149.80)`), `C517` (`220 pF` RF cap, `(59.80, 141.00)`), and `R524` (`33 Ω` `SDOUT` damping, `(56.00, 151.80)` `6.30 mm`, plus `R525`/`R526` `B.Cu`).
- *Analog/Digital Separation & `MK400` Acoustic Port:* Route differential mic inputs `IN1P/IN1M` (Pins 1–2 from `J401` CTIA mic) and `IN2P/IN2M` (Pins 3–4 from `MK400`) using low-voltage-coefficient `1 µF` AC-coupling caps `C491`/`C492`/`C495`/`C496` offset cleanly around `U450`'s `B.Cu` perimeter (`C491` `(56.00, 143.00)` `2.50 mm` north, clear of `U450`'s `4×` EP POFV vias!) and matched `2.4 GHz` RF filters (`R520`/`R521 = 1 kΩ` under `MK400` + `C493`/`C517 = 220 pF` C0G, `f_c = 723 kHz`), *never crossing* digital I2S/I2C lines (`Pins 6–8, 11–13`) over analog inputs (`p. 120`). `MK400` (`IM73A135V01XTSA1`) is mechanically locked at `(66.50, 151.80)` `90.0°` `F.Cu` (`CAD (-10.50, -74.80)`, pinhole `Z = 18.25 mm`) with its dedicated low-noise LDO `U451` (`TPS7A2025PDBVR`) immediately north at `(66.50, 148.00)` (`3.80 mm` c-to-c); maintain a continuous annular GND solder seal ring around the bottom-port acoustic drill hole and enforce strict IPC-CC-830 conformal-coat and wash keep-out.

#_ch5-crop-pair(
  "assets/ds_layout/audio_dac_tlv320adc5120_layout.png",
  "TLV320ADC5120 (SBASA58A p. 120, Fig. 11-1)",
  [Central GND island, *no-via* `VREF`/`MICBIAS` capacitor returns, and strict analog/digital input separation.],
  "assets/ds_layout/audio_dac_tlv320adc5120_rte_land.png",
  "TLV320ADC5120 (SBASA58A p. 127, RTE0020A)",
  [Patched L-shaped corner GND pads (`5, 10, 15, 20`) and `4× Ø0.2 mm` thermal vias in `1.4 × 1.4 mm` EP.],
  caption: [TI layout rules and `RTE0020A` corner-pad footprint for `U450` (`TLV320ADC5120IRTER`) stereo audio ADC.],
  max_h: 2.25in,
) <fig-ch5-adc>

=== Locked Headphone Jacks (`J401`, `J402`), `8× PESD18VF1BL` ESD & Passive Moisture ADC

- *`J401` (`SJ-43516-SMT-TR`, `3.5 mm` 4-Pole SMT TRRS):* Mechanically locked at KiCad `(76.00, 152.00)` `90.0°` `F.Cu` (`CAD (-20.0, -75.0)`, barrel `Z_c = 13.45 mm`, `2.55 mm` centerline offset from `F.Cu = 16.00 mm`, courtyard `X ∈ [70.72, 81.28]`, `Y ∈ [133.23, 154.77] mm`). Per `SJ-43516-SMT-TR.pdf` (Same Sky Rev. 1.06 pp. 1–3): `6× 2.0 × 3.0 mm` SMT pads (`10.0 mm` outer width, `18.5 mm` length), `2× Ø1.90 mm` NPTH locating bosses at `4.5 mm` and `11.5 mm` from edge datum (`±0.05 mm` tolerance, `>= 0.35 mm` hole-to-copper clearance to absorb `0.3–3 kg` plug insertion shear), `255–260°C` peak reflow, dry parts if tape-and-reel open `> 24 h`. Tie Pin 4 (`Ring2 GND`) solidly to Quiet Analog GND.
- *`J402` (`Nippon Dics NBA1-24-001`, `4.4 mm` JEITA `RC-8141C` Thru-Hole Pentaconn):* Mechanically locked at KiCad `(96.00, 150.40)` `180.0°` `F.Cu` (`CAD (-40.0, -73.4)`, barrel `Z_c = 12.52 mm`, exact `20.0 mm` X-pitch from `J401`, courtyard `X ∈ [90.63, 101.38]`, `Y ∈ [131.38, 154.18] mm`; distributor-restricted PDF absent locally, sourced from `ch10_guard_and_appendices.typ` L361–407 and live `Audio:NBA1-24-001.kicad_mod`). *Footprint Construction Note:* Live `Audio:NBA1-24-001` uses *`12` `thru_hole` oval slotted pads (`0.7 × 1.4 mm` drills on `*.Cu` / `*.Mask`, `7` unique nets)*—NOT surface-mount tails! Maintain full `B.Cu` solder-pin clearance underneath `J402`'s slotted pin rows (verified `0` cross-side THT pad hits in V2; `R571` sits clear of `J402`'s drills on `B.Cu`), tie `S`/`TC` solidly to AGND, and route `J402_L_P/N` and `J402_R_P/N` as symmetric `0.20 / 0.16 mm` differential pairs into `J402`'s slotted through-hole pads.

#_ch5-callout(
  "LEGACY DATASHEET WARNING — DO NOT USE SJ3-35063AG.pdf FOR J401 OR J402",
  col-warn-fg, col-warn-bg, col-warn-bd,
  [
    The repository file `datasheets/audio/SJ3-35063AG.pdf` is an unused archived Same Sky *through-hole 3.5 mm 3-pole TRS* datasheet (`notes_audio_hp.json`). It matches *neither* live Rev 1.0 `J401` (`SJ-43516-SMT-TR` SMT 4-pole TRRS) *nor* `J402` (`NBA1-24-001` 4.4 mm thru-hole Pentaconn). Always use `extra_audio/SJ-43516-SMT-TR.pdf` for `J401` and live `Audio:NBA1-24-001.kicad_mod` + `ch10_guard_and_appendices.typ` for `J402`.
  ],
)

- *`8× PESD18VF1BL` Exact Inline ESD Array (`2.25–3.16 mm` to Real Jack Pads, V2):* Every `SOD-882` ESD diode (PDF absent locally; `ch10` L326–336, L372–378) is aligned on the exact side and Y-coordinate of its real connector pad, strictly *upstream* of `K404`/`K405` and `R522`/`R571`, with direct zero-stub vias to `In1/In3/In5` GND:
  - `J401` (`3×`, all `90°` `F.Cu`): `D409` `(82.50, 151.40)` (`3.00 mm` east of Pad 1 Sleeve/Mic `(79.50, 151.40)`), `D417` `(82.50, 139.00)` (`3.00 mm` east of Pad 2 Tip `L+` `(79.50, 139.00)`), and `D418` `(69.50, 146.70)` (`3.00 mm` west of Pad 3 Ring1 `R+` `(72.50, 146.70)`).
  - `J402` (`5×`, `F.Cu`): `D410` `(89.50, 135.00)` (`0°`, `~3.16 mm` edge / `4.61 mm` c-to-c from Pad `T` `L+` `(93.60, 132.90)`), `D411` `(102.50, 140.70)` (`90°`, `3.05 mm` east of Pad `R1` `L-` `(99.45, 140.70)`), `D412` `(102.50, 143.40)` (`90°`, `3.05 mm` east of Pad `R2` `R+` `(99.45, 143.40)`), `D413` `(89.50, 146.10)` (`90°`, `3.05 mm` west of Pad `R3` `R-` `(92.55, 146.10)`), and `D419` `(89.50, 136.70)` (`90°`, `2.25 mm` west of Pad `B` `DET44_RAW` `(91.75, 136.65)`).
- *Passive Moisture-Sense ADC Channel (`D421`/`R572`/`C521`/`R573`/`C522`) & Local Detect Passives (V2.1):* Clustered cleanly inside the protected inter-jack corridor (`X ∈ [82.25, 90.75]`, `Y ∈ [129.75, 151.85] mm`, `F.Cu`): `D421` `(85.50, 140.50)` (`BAT54S` clamp on `DET35_FILT` after `10 kΩ` `R561`), `R572` `(84.50, 143.80)` + `C521` `(84.50, 146.20)` (`10 kΩ / 100 nF` low-Z SAR charge reservoir feeding `JACK35_MOIST_ADC` -> `U1.R12 AN003` + local `TP460` at `(84.50, 151.60)`), `R573` `(87.60, 144.05)` + `C522` `(87.60, 147.20)` (`10 kΩ / 100 nF` feeding `JACK44_MOIST_ADC` -> `U1.T12 AN007` + local *`TP461` at `(87.80, 151.85)`, `4.65 mm <= 8.0 mm` from `C522`, proximity check #34 PASS*!), and detect pull-ups/filters `R496` `(84.50, 148.80)`, `R497` `(87.85, 149.80)`, `C487` `(82.25, 136.00)`, and `C509` `(90.75, 129.75)` pulled directly into the inter-jack corridor alongside `D420` `(93.50, 129.00)` and `R571` (`10 kΩ` wet-jack fault limiter capping any `±12 V` wet-jack short to `<= 1.17 mA / 14.4 mW`; `ch10` L372–406). Detect buffers `U444` `(80.00, 131.00)` and `U459` `(85.00, 136.50)` sit immediately north of `J401` with local bypasses `C540` `(76.00, 128.00)` and `C541` `(76.20, 129.75)`. *IPC-CC-830 Rule:* MASK both jack barrels/interiors and `MK400` acoustic port; COAT `J401` rear SMT pads, `J402` rear thru-hole solder fillets, `D420`/`D421`, and all moisture-guard passives.

#figure(
  _ch5-crop-card(
    "assets/ds_layout/audio_hp_sj43516_pcb_layout.png",
    "SAME SKY SJ-43516-SMT-TR (REV. 1.06, p. 2)",
    [`6× 2.0 × 3.0 mm` SMT pads, `10.0 mm` outer span, `2× Ø1.90 mm` NPTH locating holes (`4.5 / 11.5 mm` from edge datum), `±0.05 mm` tol.],
    max_h: 2.25in,
  ),
  caption: [Recommended PCB footprint for locked bottom-edge `3.5 mm` SMT TRRS jack `J401` (`SJ-43516-SMT-TR`).],
) <fig-ch5-j401>

== Zone 6 Master Component Placement & Proximity Verification Summary

#eng_table(
  columns: (0.55fr, 1.30fr, 0.92fr, 0.40fr, 0.42fr, 1.91fr),
  align: (center, left, center, right, center, left),
  text-size: 7.1pt,
  inset: (x: 3.6pt, y: 2.8pt),
  caption: [Master V2 placement coordinates (`placement_spec.json`) and datasheet invariants for Zone 6 (`Z6_HP_JACKS`) key silicon, relays, and jacks.],
  [*Ref*], [*MPN / Function*], [*KiCad (X, Y) mm*], [*Rot*], [*Side*], [*Key Placement, Thermal & Isolation Invariant*],
  [`U425`/`426`], [`OPA1622IDRCR` IEM], [`(67.50, 97.0/105.0)`], [`0°`], [`F.Cu`], [*Non-GND EP Pin 11 -> `-5V0_AUDIO`*; `C462`–`C465` `<=4.22 mm`; `0` EP via hits],
  [`U427`/`428`], [`OPA1656IDR` Desk], [`(67.5/75.5, 90.00)`], [`0°`], [`F.Cu`], [No EP; copper leadframe; `C466`–`C469` local; `R475/478/481/484` `B.Cu`],
  [`U429`–`432`], [`4× BUF634AIDDAR` B1], [`(76.2..94.8, 97.00)`], [`90°`], [`F.Cu`], [*Non-GND EP -> `-12V0_HP`*, `13×` POFV; `C529`–`532` `Y=102.2`; `R474` `F.Cu`],
  [`U433`–`436`], [`4× BUF634AIDDAR` B2], [`(76.2..94.8, 110.0)`], [`90°`], [`F.Cu`], [*Non-GND EP -> `-12V0_HP`*; `C525`–`528` `Y=104.8`; `R480/482/483` clear of EP],
  [`C533`/`534`], [`2× 10 µF/50 V` bulk], [`(84.4/88.6, 90.8/91.5)`], [`90/0°`], [`F.Cu`], [Shared `±12V0_HP` bulk downstream of `R534`/`R535` for `210 MHz` BW slewing],
  [`U437`], [`LT8582EDKD` `±12V`], [`(102.00, 103.50)`], [`0°`], [`F.Cu`], [`29.83 mm` to `U415`; `D400` `10.33 mm` (*PASS*), `L407`–`409`, `D401`/`C459`/`C461`],
  [`U452`], [`TMP1075DGKR` `0x49`], [`(62.50, 109.50)`], [`0°`], [`F.Cu`], [`C508` `4.30 mm` west; solid copper GND thermal bridge to Bank 2 / TIM],
  [`K405`–`404`], [`6× G6K-2F-Y` Row], [`(53..103, 120.50)`], [`0°`], [`F.Cu`], [Exact `10.00 mm` pitch (*PASS*); `3.2 mm` barrier; `Q400`/`Q401`/`D402`/`C542` north],
  [`U441`/`442`], [`LM339BPWR` DC], [`(61.50, 131.5/137.3)`], [`0°`], [`F.Cu`], [Dedicated `C537`/`C538` (`5.00 mm` west); single-supply (no Pin-12 cap)],
  [`U454`], [`LM393BIDR` OC], [`(86.00, 131.50)`], [`0°`], [`F.Cu`], [`C539` `3.75 mm` north; GND tied to `U453`; `1OUT`/`2OUT` isolated from `IN-`],
  [`U453`/`R530`], [`INA180A2` + `20 mΩ`], [`(105.5, 130.0/134.8)`], [`0°`], [`F.Cu`], [`4.80 mm <= 8.0 mm` (*PASS*); `C505` `3.30 mm` east; inner-pad 4-wire Kelvin],
  [`U450`], [`TLV320ADC5120`], [`(56.00, 145.50)`], [`0°`], [`F.Cu`], [`FB401` `5.73 mm`, `C497`/`498` `<=4.16 mm` *zero-via* return, `R524` `6.30 mm` local],
  [`MK400`], [`IM73A135V01` Mic], [`(66.50, 151.80)`], [`90°`], [`F.Cu`], [Locked (`CAD -10.5,-74.8`); `U451` `3.80 mm` north; GND seal + wash keep-out],
  [`J401`], [`SJ-43516-SMT-TR`], [`(76.00, 152.00)`], [`90°`], [`F.Cu`], [Locked SMT (`Z_c=13.45 mm`); `2× Ø1.90 mm` NPTH; `D409/417/418` `3.00 mm` inline],
  [`J402`], [`NBA1-24-001` 4.4mm], [`(96.00, 150.40)`], [`180°`], [`F.Cu`], [Locked *12 thru-hole slotted pads* (NOT SMT, NOT `SJ3-35063AG.pdf`); `D410–413/419` inline],
  [`D421`..`C522`], [Passive Moist. ADC], [`(84.5..87.8, 140.5..151.9)`], [`0/90°`], [`F.Cu`], [`D421` + `R572`/`C521` + `R573`/`C522` + `R496`/`497` + `TP460`/`TP461` (`4.65 mm`)],
)
