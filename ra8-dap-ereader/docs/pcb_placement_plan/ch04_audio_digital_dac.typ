// ============================================================================
// RA8 Dual-Domain E-Reader & Audiophile DAP (Rev 1.1)
// Datasheet-Backed PCB Placement & Floorplan Guide
// Chapter 4: Digital Audio Front-End, Dual Clocks & Quiet DAC Bay (Zone 5)
// ============================================================================
#import "template.typ": chapter_header, eng_table, verdict_badge, col-navy, col-slate, col-muted, col-rule, col-bg, col-warn-bg, col-warn-bd, col-warn-fg, col-info-bg, col-info-bd, col-info-fg, col-fail-bg, col-fail-bd, col-fail-fg

// --- Chapter-local styling helpers (built strictly from standard Typst + imported palette) ---
#let _ch4-callout(title, fg, bg, bd, body) = block(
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

#let _ch4-crop-card(img_path, tag, subcap, max_h: 2.35in) = block(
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

#let _ch4-crop-pair(img1, tag1, sub1, img2, tag2, sub2, caption: none, max_h: 2.30in) = {
  let g = grid(
    columns: (1fr, 1fr),
    column-gutter: 8pt,
    align: top,
    _ch4-crop-card(img1, tag1, sub1, max_h: max_h),
    _ch4-crop-card(img2, tag2, sub2, max_h: max_h),
  )
  if caption != none {
    figure(kind: image, caption: caption, g)
  } else {
    block(width: 100%, breakable: false, above: 0.55em, below: 0.65em, g)
  }
}

#chapter_header(
  4,
  "Digital Audio Front-End, Reference DAC & Quiet Rails",
  sheets: "Zone 5 (Z5_AUDIO_DIG_DAC) · P19 (audio_digital.kicad_sch) & P20 (audio_dac_iv.kicad_sch)",
  summary: [
    Zone 5 (`Z5_AUDIO_DIG_DAC`) occupies the eastern half of the `112.0 × 154.0 mm` board south of the `U405` (`FSC-BT1058`) all-layer RF antenna keepout (`[81.4, 1.5, 104.6, 12.2] mm`) and north of the Zone 6 headphone amplifier bay. In V2.1 `placement_spec.json`, it integrates `210` placed components (`170` `F.Cu`, `40` `B.Cu`, and `37/37` test points accessible on `F.Cu`, `0` cross-side POFV EP hits) spanning `X ∈ [60.00, 110.50] mm`, `Y ∈ [11.00, 92.00] mm`. A strict north-to-south electromagnetic gradient transitions from high-speed digital audio (`U400` `XU316`, `U401` QSPI flash, `Y401`/`Y402` `43 fs` clocks, `U402` `2.2 MHz` HotRod core buck + `L400`, `U408`/`U409` I2S/MCLK crossbar) across a northern pre-regulator perimeter (`U418` + `L405`, `U419` + `L406` + `D404` + `C434`, all confined north of `Y = 66.5 mm`) and quiet LDO barrier (`U420`–`U422`, featuring the *critical non-GND exposed pad on `U421`*) into the Quiet Analog Bay (`U415` `ES9039Q2M` single star-join GND and mirror-symmetric `U416`/`U417` `OPA1612AIDR` I/V + LPF stages).
  ],
) <ch04-audio-digital-dac>

== Zone 5 Floorplan Architecture & Ground Partitioning

Zone 5 enforces a *unified `GND` net* across uninterrupted `In1.Cu`, `In3.Cu`, and `In5.Cu` solid reference planes—avoiding ground-plane slot cuts that form radiating loop antennas—paired with disciplined physical partitioning (`ch07_audio_digital.typ` L824; `ch08_audio_dac_iv.typ` L612). Dedicated `In6.Cu` power islands supply each domain without cross-contamination (`stackup_and_bounds.json`):

- *Digital Audio Island (`+3V3_AUDIO_DIG`):* `In6.Cu` `[83.0, 12.9, 111.0, 64.0] mm`. Contains `U400`–`U414`, `Y400`–`Y402`, and `U402` (`2.2 MHz` buck) so USB-HS, QSPI, and switching return currents close strictly north of `Y = 64.0 mm` and never pass beneath the Quiet Analog Bay.
- *Quiet Analog Positive Island (`+5V0_AUDIO`):* `In6.Cu` `[83.0, 68.1, 111.0, 87.8] mm`, fed from `U420` (`LT3045IMSE#PBF`).
- *Quiet Analog Negative Island (`-5V0_AUDIO`):* `In6.Cu` `[83.0, 88.5, 111.0, 100.3] mm`, fed from `U421` (`LT3094EMSE#TRPBF`), cleanly handing off south into Zone 6's `U425`/`U426` (`OPA1622IDRCR`).
- *Bluetooth RF Antenna Keepout (`U405_FSC_BT1058_ANT`):* All-8-layer (`*.Cu`) zero-copper exclusion `[81.4, 1.5, 104.6, 12.2] mm` immediately north of `U405` `(93.00, 20.80) mm` (`0` violations verified in `placement_spec.json`).

#figure(
  block(
    width: 100%,
    fill: white,
    stroke: 0.6pt + col-rule,
    radius: 2pt,
    inset: 4pt,
    image("assets/diagrams/zone5_audio_dig_dac.png", width: 100%, height: 2.75in, fit: "contain"),
  ),
  caption: [Zone 5 (`Z5_AUDIO_DIG_DAC`) V2 `F.Cu` placement map from `placement_spec.json`. Digital audio (`U400`, `U401`, `Y401`/`Y402`, `U402`/`L400`, `U408`/`U409`) and northern pre-regulators (`U418`/`L405` at `Y = 62.5 mm`, `U419`/`L406`/`D404` at `Y = 63.0 mm`) sit strictly north of the dashed `Y = 66.5 mm` Quiet Analog Bay divider; `U420`–`U422` form the linear barrier (`U421` amber-bordered non-GND EP); `U415` (`ES9039Q2M`, `Y = 74.5 mm`) and mirror-symmetric `U416`/`U417` (`OPA1612AIDR`, `Y = 84.5 mm`) anchor the Quiet Analog Bay.],
) <fig-zone5-map>

#_ch4-callout(
  "Non-Local Vendor PDF Disclosure (Zone 5)",
  col-info-fg, col-info-bg, col-info-bd,
  [
    Three vendor datasheet families in Zone 5 are unavailable as local PDFs due to upstream WAF/NDA gating (`notes_audio_dac.json`): `U400` (`XU316-1024-QF60B-C24`, XMOS CDN HTTP 406), `U415` (`ES9039Q2M`, ESS NDA/404), and `U420`–`U422` (`LT3045`/`LT3094`/`LT3042`, ADI Akamai CDN WAF). All layout constraints for those five devices are sourced strictly from the verified local hardware manual (`ch07_audio_digital.typ` and `ch08_audio_dac_iv.typ`) and V2 `placement_spec.json`, with zero extrapolated parameters.
  ],
)

== Digital Audio Processor (`U400`), Boot Flash (`U401`) & Dual Clocks (`Y401`/`Y402`)

=== `U400` (`XU316-1024-QF60B-C24`) & `U401` (`W25Q64JVSSIQ`)

`U400` sits centrally in the Digital Audio island at `(95.00, 42.00) mm` (`0.0°`, `F.Cu`) in its patched `Audio:QFN_F60B-C24_XMO` package (`7.0 × 7.0 mm`, `65` pads: `60` perimeter roundrect pads `0.70 × 0.21 mm` at `0.40 mm` pitch with `0.19 mm` inter-pad gap and `7.50 mm` toe-to-toe span, `4` inner `+0V9_XU316` ring pads `61–64` sized `3.6576 × 0.6604 mm` at `±2.559 mm`, and center GND pad `65` sized `3.6576 × 3.6576 mm`; `ch07_audio_digital.typ` L210–249).

- *Mandatory POFV & Backside Core Decoupling:* Resin-plugged, copper-capped POFV vias inside center pad `65` (GND) and inner ring pads `61–64` (`+0V9_XU316`, `0.1607 mm` min clearance) drop to `B.Cu` decoupling capacitors `C411` `(95.00, 38.50)` and `C412` `(95.00, 45.50)` (`2× 100 nF`) cleanly offset onto `U400`'s outer `+0V9_XU316` pin ring clear of the center GND POFV thermal via grid (`0` cross-side POFV EP hits), backed by local `C413` (`10 µF`) at `(83.00, 46.50)` `F.Cu`. Staged bring-up jumper `R568` (`0805 PMR10EZPJ000`, `0 Ω 3 A`) sits on `F.Cu` at `(89.50, 54.50)` immediately south of `L400` (`3.50 mm` c-to-c), keeping `U400`'s backside POFV escape array and display cavity completely unobstructed.
- *PLL Filtering & USB-HS Integrity:* Pin 22 (`PLL_AVDD`) filters `+0V9_XU316` through `FB400` (`BLM18PG121SN1D`, `120 Ω @ 100 MHz`) at `(108.00, 47.00)` `F.Cu` into backside `C417` (`1 µF`, `(91.50, 42.00)` `B.Cu`) `||` `C484` (`100 nF`, `(92.00, 38.50)` `B.Cu`, clear of pad 65 POFV vias), achieving `41.7 dB` ripple rejection at `U402`'s `2.2 MHz` fundamental. Route `USB_HUB_P2_DP/DM` (pins 28–29) as a `90 Ω ± 10%` differential pair over solid `In1.Cu` GND. Keep the `1.80 V` `VDDIOB18` bank (`pins 17, 26`; `RST_N` pin 21; xTAG `TP400`–`TP403`) strictly isolated from `3.3 V` traces (`V_abs,max = 2.30 V`).
- *`Y400` (`24.000 MHz` Crystal):* Placed directly south of `U400` at `(93.50, 48.00)` `90.0°` `F.Cu` (`6.18 mm` c-to-c from `U400`) with matched `8 pF` C0G load caps `C409` `(91.50, 47.50)` and `C410` `(93.00, 50.50)` both on `F.Cu` (`2.06 / 2.55 mm` from `Y400`). Enclose pins 15–16 and `Y400` inside an `F.Cu` GND guard ring with `>= 3.0 mm` clearance from `U402` `SW` and QSPI lines (`ch07_audio_digital.typ` L335).
- *`U401` (`W25Q64JVSSIQ`, 64 Mbit QSPI Boot Flash):* Placed immediately west of `U400` at `(85.50, 42.00)` `0.0°` `F.Cu` — exact `9.50 mm` center-to-center (`<= 15.0 mm` placement budget), with local `VCC` bypass `C414` (`100 nF`) pulled directly north at `(85.50, 37.50)` (`4.50 mm` c-to-c) and `/CS` pull-up `R501` (`10 kΩ`) directly beneath on `B.Cu` at `(85.50, 42.00)`. Per `W25Q64JVSSIQ.pdf` (Rev. J pp. 61–63, 67), keeping total bus capacitance well below `30 pF` (`C_IN <= 6 pF`, `C_OUT <= 8 pF`) satisfies `t_R/t_F <= 5 ns` at `104 MHz`. Length-match `XU_QSPI_CLK` and `XU_QSPI_D0`–`D3` within `±2.5 mm` over continuous `In1.Cu` GND and preserve perimeter clearance around the SOIC-8 208-mil package (`5.28 × 5.28 mm` body, `7.90 mm` span, `1.27 mm` pitch, `2.16 mm` max height) for offline recovery clip attachment.

=== `Y401`/`Y402` (`NZ2520SDA`) Dual `43 fs` Master Oscillators & `U407` Inverter

`Y401` (`45.1584 MHz`, `44.1 kHz` family) at `(104.50, 38.50)` `F.Cu` and `Y402` (`49.152 MHz`, `48 kHz` family) at `(104.50, 44.50)` `F.Cu` sit tightly east of `U400` (`10.12 mm` and `9.82 mm` c-to-c) and directly north of the `U408`/`U409` crossbar (`NSC5083D_NZ2520SDA.pdf` pp. 1–2; `ch07_audio_digital.typ` L374–451).

- *Phase-Noise & Local Bypass Discipline:* `NZ2520SDA` delivers `43 fs` typ RMS jitter (`12 kHz–20 MHz` at `49.152 MHz / 3.3 V`, `-158 dBc/Hz` @ `1 kHz`, `-172 dBc/Hz` @ `100 kHz`). Datasheet p. 1 mandates a local bypass capacitor (`C_by ≈ 0.01 µF` min; live board upgrades to `100 nF`, with `C405` pulled local at `(105.50, 35.05)` `3.59 mm` north of `Y401` and `C406` on `+3V3_AUDIO_DIG`) directly across `#4 VCC` and `#2 GND`, using the recommended `1.0 × 1.0 mm` pads at `1.65 × 1.25 mm` pitch.
- *Load Capacitance & Controlled Impedance:* Output capacitive load must stay `C_L <= 15 pF` max (`t_r/t_f <= 6 ns`, `4 ms` max startup; live `C_tot ≈ 11 pF`). Route `AUDIO_MCLK` through `22 Ω` series damping resistors `R406` `(110.50, 46.50)` and `R407` `(110.00, 49.00)` (`F.Cu`, directly between `Y402` and `U408`) as a short `50 Ω` microstrip over unbroken `In1.Cu` GND with `>= 3W` spacing from digital buses.
- *Complementary Selector (`U407`) & Fault Clamp (`R569`):* `U407` (`SN74LVC1G04DBVR`, `SOT-23-5`, `SCES214AF` p. 12 Sec. 8.4–8.5.1) sits at `(108.00, 39.00)` `90.0°` `F.Cu` (`3.54 mm` east of `Y401`) and `R569` (`10 kΩ` fault-clamp on `Y402.1`) is pulled local at `(108.20, 44.50)` `90.0°` `F.Cu` (`3.70 mm` east of `Y402`), keeping all OE control traces `< 6 mm`. Place `0.1 µF` bypass directly at `VCC` pin 5 and tie input `A` deterministically via `100 kΩ` pull-down `R426` (never floating).

#_ch4-crop-pair(
  "assets/ds_layout/audio_dac_w25q64jv_pkg_ss.png",
  "W25Q64JVSSIQ (p. 67, Sec. 10.1)",
  [U401 SOIC-8 208-mil (`5.28 × 5.28 mm` body, `7.90 mm` span, `1.27 mm` pitch) outline for recovery-clip clearance.],
  "assets/ds_layout/audio_dac_nz2520sda_land.png",
  "NDK NZ2520SDA (p. 1)",
  [Y401/Y402 `1.0 × 1.0 mm` land pattern (`1.65 × 1.25 mm` pitch) & direct `#4 VCC–#2 GND` `Cby` bypass.],
  caption: [Datasheet package and land-pattern references for Zone 5 QSPI boot flash (`U401`) and dual `43 fs` audio master oscillators (`Y401`/`Y402`).],
  max_h: 2.15in,
) <fig-ch4-flash-clk>

== Core Buck (`U402`), Live `PCA9306` Isolators (`U404`/`U424`) & I2S Crossbar (`U408`/`U409`)

=== `U402` (`TPS62825DMQR`) HotRod `0.900 V` Core Buck + `L400`

`U402` generates `+0V9_XU316` (`2.0 A`, `2.2 MHz` DCS-Control) at `(85.50, 51.00)` `0.0°` `F.Cu` — `33.53 mm` north of `U416` (`>= 20.0 mm` Quiet Analog Bay isolation check *PASS*) and `25.35 mm` from `U415`. Its exact schematic-paired inductor `L400` (`0.47 µH`, `Net-(U402-SW)` -> `+0V9_XU316_RAW`) sits directly east at `(89.50, 51.00)` (`4.00 mm <= 5.0 mm` proximity check *PASS*), flanked immediately west by input capacitor `C400` (`10 µF 1206`) at `(82.50, 51.00)` (`3.00 mm` c-to-c, tightly closing the `VIN–GND` HotRod loop!), north by `C520` (`560 pF` C0G `C_ff`, `(85.50, 49.00)` `2.00 mm`), and south-east by `C401` (`22 µF 1210`, `(94.50, 54.50)`) and `F.Cu` jumper `R568` `(89.50, 54.50)` (`TPS62825DMQR.pdf` SLVSEF9I pp. 4, 22–23, 33; `ch07_audio_digital.typ` L53–101).

- *`31 mm²` HotRod Loop & Asymmetric Pads:* Preserve exact TI drawing `4222645/E` (p. 33) for `DMQ0006A` (`1.5 × 1.5 mm` VQFN-HR-6): Pins 1–3 (`0.60 × 0.25 mm` mask opening, `0.65 mm` center) vs Pins 4–6 (`1.00 × 0.20 mm` mask opening, `0.45 mm` center), *Solder-Mask-Defined (SMD) preferred* with `0.05 mm` min copper overlap. Tie low sides of `C400`/`C401` directly to Pin 4 (`GND`) on `F.Cu` with stitching vias to `In1.Cu`.
- *Kelvin Feedback & Thermal Spreading:* Route sensitive `FB` (Pin 3) + `R401`/`R402`/`C520` strictly away from `SW` (Pin 5), tapping the upper divider directly at `C401`. Wide top-layer `VIN/GND/VOUT` pours drop `R_thetaJA` from `129.5 °C/W` (JEDEC) to `71.4 °C/W` (EVM; `R_thetaJB = 33.1 °C/W`, `psi_JT = 3.8 °C/W`, p. 4).

#_ch4-crop-pair(
  "assets/ds_layout/audio_dac_tps62825_layout.png",
  "TPS62825DMQR (SLVSEF9I p. 23, Fig. 8-49)",
  [Recommended `31 mm²` compact HotRod layout with direct `F.Cu` `VIN/GND/VOUT` pours and isolated `FB` tap.],
  "assets/ds_layout/audio_dac_tps62825_dmq_land.png",
  "TPS62825DMQR (SLVSEF9I p. 33, DMQ0006A)",
  [Asymmetric flip-chip HotRod land pattern (`4222645/E`): SMD preferred with `0.05 mm` min copper overlap.],
  caption: [TI HotRod PCB layout and asymmetric SMD land pattern for `U402` (`TPS62825DMQR`, `+0V9_XU316` core supply).],
  max_h: 2.25in,
) <fig-ch4-tps62825>

=== Live `PCA9306DCUR` I2C Isolators (`U404`, `U424`) & `SN74CB3Q3253PWR` Crossbar (`U408`, `U409`)

Audit C1 uses active FM+ repeater `TCA9617BDCUR` at `U404` `(96.50, 51.00)` (`+3V3_MCU <-> +3V3_AUDIO_DIG`, `R556=0 Ω`, `C404=100 nF`) cascading into zero-offset pass-FET `PCA9306DCUR` (`VSSOP-8` `DCU0008A`, `2.3 × 2.0 mm`, `0.50 mm` pitch) at `U424` `(84.50, 74.50)` (`+3V3_AUDIO_DIG <-> +3V3_DAC_AVCC`, `R559=200 kΩ`, `C514=100 pF` C0G, straddling the analog boundary directly west of `U415` pins 15–16). Per `PCA9306.pdf` (`SCPS113O` p. 22 Fig. 11-1), all bias and filter passives are pulled tightly local in V2:
- At `U404` `(96.50, 51.00)`: `200 kΩ` bias `R556` sits directly north at `(96.50, 48.20)` (`2.80 mm` c-to-c) and `100 pF` C0G filter `C404` at `(99.00, 48.00)` (`3.91 mm`), shielding the high-Z `VREF2/EN` node (`tau = 20 µs`).
- At `U424` `(84.50, 74.50)`: `200 kΩ` bias `R559` sits at `(84.50, 71.80)` (`2.70 mm` north), `100 pF` filter `C514` at `(84.50, 77.20)` (`2.70 mm` south), and `100 nF` `VREF1` bypass `C524` at `(81.20, 74.50)` (`3.30 mm` west). Fan out `SDA`/`SCL` away from each other with zero `90°` corners and place vias directly next to power/GND pads.

`U408` (`BCK/LRCK`) at `(104.50, 51.00)` `F.Cu` and `U409` (`DATA/MCLK`) at `(104.50, 56.80)` `F.Cu` (`SN74CB3Q3253PWR`, `TSSOP-16` `PW0016A`, `R_thetaJA = 114.3 °C/W`, `R_thetaJB = 72.2 °C/W`, `500 MHz` BW, `60 ps` delay; `SCDS145D` pp. 5, 13–14, 26) sit side-by-side at the southeast corner of the Digital Audio island directly feeding `U415`:
- *No `90°` Corners:* At a `90°` bend, trace width expands to `1.414 W`, perturbing distributed `C`/`L` and inducing clock reflections (`SCDS145D` pp. 13–14 Fig. 8-3). Route `DAC_I2S_BCK`, `LRCK`, `DATA`, and `MCLK` using `45°` miters (`>= 1W` inner, `2W` chamfer) or constant-width curved arcs, length-matched within `±3 mm` over continuous `In1.Cu` GND (`ch07_audio_digital.typ` L531).
- *Local Decoupling & Hardware Default Mute:* Place `C407`/`C408` (`0.1 µF`) directly across `VCC` (pin 16) and `GND` (pin 8); tie unused mute inputs `1B4/2B4` (pins 3, 13) and `1~OE/2~OE` (pins 1, 15) solidly to Digital Audio GND; keep `R426` `(98.50, 54.50)` pull-ups on `AUDIO_SRC_SEL0/1` close to pins 2/14 so hardware defaults to `11 = MUTE` before `P20` powers up.
- *Supporting `I_off` Translators & Switches:* `U403` (`TPS22950CDDCR`), `U406` (`TPS7A2033PDBVR`), `U411` (`TXU0304PWR` below `U405`), `U410`/`U412`/`U413`/`U414` (`SN74AXC1T45DBVR`), and `U423` (`SN74LVC1G97DBVR`, west of `U418`) complete zero-backfeed domain isolation.

#_ch4-crop-pair(
  "assets/ds_layout/audio_dac_pca9306_layout.png",
  "PCA9306DCUR (SCPS113O p. 22, Fig. 11-1)",
  [Live `U404`/`U424` layout: `100 pF` `VREF2` filter cap + `200 kΩ` bias tight to pins 7–8; fan-out SDA/SCL.],
  "assets/ds_layout/audio_dac_sn74cb3q3253_trace.png",
  "SN74CB3Q3253PWR (SCDS145D p. 14, Fig. 8-3)",
  [`U408`/`U409` trace-corner impedance guide: `90°` (`1.414W` worst) vs `45°` miter (better) vs curved arc (best).],
  caption: [Datasheet layout rules for live `PCA9306` I2C isolators (`U404`/`U424`) and `500 MHz` I2S/MCLK crossbar (`U408`/`U409`).],
  max_h: 2.05in,
) <fig-ch4-i2c-mux>

== Quiet Analog Bay Divider & Northern Pre-Regulator Edge (`U418`/`L405` & `U419`/`L406`)

To keep switching fundamentals (`2.5 MHz` on `U418`, `1.38 MHz` on `U419`) strictly out of the `128+ dB` DAC and I/V stages, both pre-regulators and their paired inductors/hot-loop passives are confined *north of the `Y = 66.5 mm` Quiet Analog Bay divider* behind a `0.40/0.20 mm` GND via stitching fence (`ch08_audio_dac_iv.typ` L612). All live-netlist switcher-to-inductor pairings (`U402`↔`L400`, `U418`↔`L405`, `U419`↔`L406`, and `U437` Ch2 Cuk↔`L409` in Zone 6) and isolation distances are verified *PASS* in V2 `placement_spec.json`:

#eng_table(
  columns: (1.55fr, 1.15fr, 0.72fr, 0.72fr, 1.30fr, 0.56fr),
  align: (left, left, right, right, left, center),
  text-size: 7.4pt,
  inset: (x: 4.0pt, y: 3.1pt),
  caption: [Measured Zone 5 switcher-to-inductor pairings and Quiet Analog Bay isolation distances (V2 `placement_spec.json`).],
  [*Component A*], [*Component B*], [*Spec Limit*], [*V2 Actual*], [*Design Basis*], [*Status*],
  [`L400` (`0.47 µH`)], [`U402` (`TPS62825`)], [`<= 5.0 mm`], [`4.00 mm`], [`TPS62825` HotRod p. 33], [#verdict_badge("PASS")],
  [`L405` (`2.2 µH`)], [`U418` (`TPS629210`)], [`<= 6.0 mm`], [`5.00 mm`], [`TPS629210` `SLVSGE0B` p. 40], [#verdict_badge("PASS")],
  [`L406` (`4.7 µH`)], [`U419` (`TPS63700`)], [`<= 7.0 mm`], [`6.00 mm`], [`TPS63700` `SLVS530D` p. 16], [#verdict_badge("PASS")],
  [`C434` (`22 µF` `-5V5`)], [`U419` (`TPS63700`)], [`<= 10.5 mm`], [`8.55 mm`], [`SLVS530D` inverting loop (`Y<=55`)], [#verdict_badge("PASS")],
  [`U402` (`TPS62825`, `2.2 MHz`)], [`U416` (`OPA1612` L)], [`>= 20.0 mm`], [`33.53 mm`], [Quiet Analog Bay isolation], [#verdict_badge("PASS")],
  [`U418` (`TPS629210`, `2.5 MHz`)], [`U416` (`OPA1612` L)], [`>= 15.0 mm`], [`22.14 mm`], [Quiet Analog Bay isolation], [#verdict_badge("PASS")],
  [`U418` (`TPS629210`, `2.5 MHz`)], [`U415` (`ES9039Q2M`)], [`>= 5.0 mm`], [`15.95 mm`], [`ch08_audio_dac_iv.typ` L165], [#verdict_badge("PASS")],
  [`U419` (`TPS63700`, `1.38 MHz`)], [`U415` (`ES9039Q2M`)], [`>= 10.0 mm`], [`11.60 mm`], [`SLVS530D` inverter EMI], [#verdict_badge("PASS")],
  [`U419` (`TPS63700`, `1.38 MHz`)], [`U416`/`U417` (`OPA1612`)], [`>= 10.0 mm`], [`23.51 / 22.46 mm`], [`ch08_audio_dac_iv.typ` L574], [#verdict_badge("PASS")],
  [`U405` (`FSC-BT1058` RF)], [`U415` / `U416` / `U417`], [`>= 15.0 mm`], [`53.74 / 63.98 / 64.48 mm`], [`2.4 GHz` RF immunity], [#verdict_badge("PASS")],
)

=== `U418` (`TPS629210DRLR`, `+5V5_AUDIO_PRE = +5.436 V`) & `L405` (`2.2 µH`)

Placed on the northern bay edge at `(84.50, 62.50)` `0.0°` `F.Cu` (`SOT-583-8` `DRL0008A`, `1.6 × 2.1 × 0.6 mm`, `0.50 mm` pitch, `R_thetaJA = 60.0 °C/W` EVM / `120.0 °C/W` JEDEC, `R_thetaJB = 25.0 °C/W`; `TPS629210DRLR.pdf` SLVSGE0B pp. 4–5, 40–41, 49):
- *Corrected Net-Matched Hot Loop North of `Y = 66.5 mm`:* `U418`'s live-netlist inductor `L405` (`2.2 µH` `XGL4020-222MEC`, `Net-(U418-SW)` -> `+5V5_AUDIO_PRE`) sits directly east at `(89.50, 62.50)` (`5.00 mm <= 6.0 mm` *PASS*; orient Coilcraft bar mark to `U418.4 SW`), with `C424` (`10 µF 35 V 1206` input cap) directly north at `(84.50, 59.00)` (`3.50 mm` c-to-c) and `C425` (`22 µF 16 V 1210` output cap) directly north of `L405` at `(89.50, 58.20)` (`4.30 mm` from `L405`). Zero `U418` hot-loop power components intrude south of `Y = 66.5 mm`.
- *Kelvin `VOS`/`FB` & Pinout:* Route `FB` (Pin 1) and `VOS` (Pin 3) strictly away from `SW`, Kelvin-tapped directly at `C425`; place `R429` (`80.6 kΩ 0.1%`) and `R430` (`10.0 kΩ 0.1%`) close to Pin 1. Pin 8 (`MODE/S-CONF`) ties to local GND for `2.5 MHz` Auto PFM/PWM with AEE (Wave-2 8/8 verified pinout: `1=FB, 2=PG, 3=VOS, 4=SW, 5=GND, 6=VIN, 7=EN, 8=MODE`). Add thermal vias on `VIN`/`GND` pours and directly adjacent to `U418`.

=== `U419` (`TPS63700DRCR`, `-5V5_AUDIO_PRE` Inverting Buck-Boost) & `L406` (`4.7 µH`)

Placed at `(96.50, 63.00)` `0.0°` `F.Cu` (`VSON-10-1EP` `DRC0010J`, `3.0 × 3.0 mm`, EP `1.65 × 2.40 mm` = `GND`, `R_thetaJA = 41.2 °C/W`, `R_thetaJC_bot = 4.1 °C/W`, `80%` EP paste coverage, NSMD preferred; `TPS63700DRCR.pdf` SLVS530D pp. 1, 3–4, 16–17, 25–26):
- *Tight Northern Hot Loop (`Y <= 65.2 mm` — Zero Quiet Bay Intrusion):* `L406` (`4.7 µH` `VLS3012HBX-4R7M`) sits directly east at `(102.50, 63.00)` (`6.00 mm <= 7.0 mm` *PASS*), catch Schottky `D404` (`MBRM140T3G`) sits adjacent at `(107.20, 63.00)`, input cap `C430` (`22 µF`) sits directly north at `(96.50, 59.00)` (`4.00 mm`), sole `-5V5_AUDIO_PRE` output cap *`C434` (`22 µF`)* sits north of the divider at `(98.75, 54.75)` `90°` `F.Cu` (`8.55 mm <= 10.5 mm` proximity check #31 *PASS*, keeping the entire `1.38 MHz` inverting return loop strictly north of `Y = 66.5 mm`!), `VREF` cap `C431` (`220 nF`) at `(93.00, 58.50)`, `C433` (`100 nF`) at `(106.50, 60.50)`, and feedback divider `R436`/`R437` directly west at `(93.20, 62.00)` / `(93.20, 65.20)` (`3.45 / 3.96 mm` from `U419.9/.10`).
- *Local Star-Ground & Quiet Control Supply:* Filter `VIN` (Pin 3) from noisy `IN` (Pin 5) via `R500` (`10 Ω`, `(96.50, 60.50)` `B.Cu`, offset `2.50 mm` north clear of `U419`'s EP POFV thermal vias) + `C433` (`100 nF`; Wave 5 ties `EN` Pin 4 to `TPS_VIN` Pin 3 so `V_EN <= V_VIN + 0.3 V`). Tie `GND` (Pin 2), `PS_GND` (Pin 7), PowerPAD (Pin 11 via `Ø0.20–0.25 mm` POFV vias), `C430`, `C433`, `C432`, `L406`, and `C434` to a single local star-ground island before joining Quiet Analog GND (Fig. 17–18, p. 17). Route `OUT` (Pin 8) sense on an isolated inner/bottom trace away from `SW`/`L406`.

#figure(
  grid(
    columns: (0.95fr, 1.00fr, 1.05fr),
    column-gutter: 6pt,
    align: top,
    _ch4-crop-card(
      "assets/ds_layout/audio_dac_tps629210_layout.png",
      "U418 TPS629210 (SLVSGE0B p. 40)",
      [Fig. 11-1: `VIN–GND` loop, `VOS/FB` Kelvin tap, GND vias.],
      max_h: 2.25in,
    ),
    _ch4-crop-card(
      "assets/ds_layout/audio_hp_tps63700_layout_top.png",
      "U419 TPS63700 (SLVS530D p. 16)",
      [Fig. 16 Top: `D404` tight to `SW`, PowerPAD vias, `R500/C433`.],
      max_h: 2.25in,
    ),
    _ch4-crop-card(
      "assets/ds_layout/audio_hp_tps63700_layout_bot_star.png",
      "U419 TPS63700 (SLVS530D p. 17)",
      [Fig. 17–18: Isolated `OUT` sense & single local star-GND.],
      max_h: 2.25in,
    ),
  ),
  caption: [TI layout recommendations for the northern Zone 5 pre-regulator perimeter: `U418` (`TPS629210DRLR` + `L405`) positive buck and `U419` (`TPS63700DRCR` + `L406`) negative inverting buck-boost.],
) <fig-ch4-preregs>

== Quiet LDO Barrier (`U420`–`U422`), `U415` (`ES9039Q2M`) & Symmetric `U416`/`U417` (`OPA1612AIDR`)

=== Quiet Analog LDO Triad (`U420`, `U421`, `U422`) — CRITICAL Non-GND EP Warning

The `0.8 µVrms` / `74–79 dB` (`@ 1 MHz`) PSRR linear regulator triad (`U422` `LT3042IMSE#PBF` at `(84.50, 67.00)` `0.0°`, `U420` `LT3045IMSE#PBF` at `(105.00, 69.50)` `0.0°`, and `U421` `LT3094EMSE#TRPBF` at `(105.00, 74.50)` `0.0°`, all `F.Cu`) forms a physical linear firewall between the `Y = 62.5–63.0 mm` switchers and the `Y = 74.5–84.5 mm` DAC/I-V core (`ch08_audio_dac_iv.typ` L232–389, L609–617).

#_ch4-callout(
  "CRITICAL NON-GND EXPOSED PAD — U421 (LT3094EMSE#TRPBF) PIN 13 -> -5V5_AUDIO_PRE",
  col-fail-fg, col-fail-bg, col-fail-bd,
  [
    *NEVER STITCH `U421` EXPOSED PAD TO GND!* On `U421` (`LT3094EMSE#TRPBF`, `MSOP-12-1EP`, `EP 1.65 × 2.85 mm`, placed at `(105.00, 74.50) mm` `F.Cu`), *Pin 13 (`EP_IN`) is internally bonded to the negative input rail `V_IN` (`-5V5_AUDIO_PRE`)*. Its `2×3` POFV thermal vias MUST terminate *exclusively* on an electrically isolated `-5V5_AUDIO_PRE` copper pour with `>= 0.30 mm` clearance from all `In1`/`In3`/`In5` GND planes (`ch08_audio_dac_iv.typ` L288–290, L388, L614). Connecting `U421` EP to GND creates a dead short across `U419`'s `-5.5 V` inverter output. By contrast, `U420` (`LT3045`, `2×3` POFV) and `U422` (`LT3042`, `2×2` POFV) exposed pads stitch normally to Quiet Analog GND.
  ],
)

- *SET-Pin Kelvin Ground & `OUTS` Sense:* All three `0.1%` SET resistors and `100 nF` SET noise-bypass caps sit tightly adjacent to their parent LDOs: `R438` (`49.9 kΩ`, `(109.25, 74.50)` `4.25 mm` east of `U421`) + `C435` `(108.50, 78.00)`, `R432` (`49.9 kΩ`, `(98.50, 70.00)` `6.52 mm` west of `U420`) + `C426` `(103.00, 66.00)`, and `R435` (`33.2 kΩ`, `(80.20, 65.80)` `4.46 mm` west of `U422`) + `C428` `(84.50, 70.00)` (`3.00 mm` south of `U422`). Route dedicated Kelvin SET ground returns straight to the `U415` Quiet Analog star-join (preserves `0.8 µVrms` noise floor and `74–79 dB` PSRR). Kelvin-connect `OUTS` sense pins (`U420.10`, `U421.3`, `U422.9`) directly at the `22 µF 16 V X7R 1210` output capacitors (`C427` `(99.00, 67.50)`, `C436` `(94.00, 69.50)`, `C429` `(95.00, 79.50)`).
- *PSRR Isolation & Bring-Up Access:* Keep pre-regulator input pours (`+5V5_AUDIO_PRE`, `-5V5_AUDIO_PRE`) physically separated from post-regulated outputs (`+5V0_AUDIO`, `-5V0_AUDIO`, `+3V3_DAC_AVCC`) so parasitic inter-trace capacitance cannot bypass the `> 70 dB` (single) / `> 110 dB` (cascaded) PSRR. Staged bring-up jumpers `R532` `(106.50, 66.00)` and `R533` `(105.00, 78.00)` (`0805 PMR10EZPJ000`) remain unobstructed on `F.Cu`.

=== `U415` (`ES9039Q2M`) Single Master Star-Join GND

`U415` (`HVQFN-32-1EP`, `5.0 × 5.0 mm`, `0.50 mm` pitch, `3.1 × 3.1 mm` EP) anchors the Quiet Analog Bay at `(95.00, 74.50)` `0.0°` `F.Cu` (`10.00 mm` west of `U421`, `10.50 mm` east of `U424`, `53.74 mm` south of `U405`; `ch08_audio_dac_iv.typ` L447–500, L609–617):
- *Master Star-Join & `3×3` POFV Array:* Establish `U415` pins 4/5 (`AGND_DAC1/2`) and pin 33 (`EPAD_GND`, `3×3` array of `0.25 mm` drill / `0.45 mm` pad POFV vias with `~65%` segmented paste) as the single master star-join converging `C439`–`C442` AVCC bypasses, `C478`/`C479` `V_CM_1V65` caps, `C446`/`C448`/`C452`/`C454` `15 nF` C0G LPF shunts, and `U420`/`U422` SET ground returns into solid `In1`/`In3`/`In5` GND.
- *Direct Backside (`B.Cu`) Decoupling (Clear of `3×3` POFV Array):* `C437` (`2.2 µF 16 V X7R` internal `1.2 V DVDD` LDO cap, never loaded externally) sits at `(95.00, 71.50)` `B.Cu` (`3.00 mm` north of `U415`'s EP center, completely clear of the `3×3` GND POFV thermal via grid), flanked by the four `1 µF 25 V X7R` analog rail bypasses `C439` `(92.00, 74.50)`, `C440` `(98.00, 74.50)`, `C441` `(92.50, 71.00)`, and `C442` `(92.50, 78.00)` all on `B.Cu` along the outer pin perimeter (`0` cross-side POFV EP collisions).
- *Strict Digital-vs-Analog Pin Flow:* Digital `I2S`/`MCLK` (pins 12–14, 32 from `U408`/`U409`) and `I2C` (pins 15–16 from `U424` at `(84.50, 74.50)`) enter strictly from the north/west; differential current outputs `ES_DAC_LP/LN` (pins 3/2) and `ES_DAC_RP/RN` (pins 7/6) exit symmetrically south/east (`< 6 mm` matched pairs) straight into `U416`/`U417`.

=== Mirror-Symmetric `U416` / `U417` (`OPA1612AIDR`) Balanced I/V & 2nd-Order LPF

`U416` (Left) at `(87.00, 84.50)` and `U417` (Right) at `(103.00, 84.50)` (both `0.0°` `F.Cu`, `SOIC-8` `D0008A`, `3.9 × 4.9 mm`, `1.27 mm` pitch, `R_thetaJA = 150 °C/W`, *no exposed thermal pad*) are placed with exact `±8.00 mm` bilateral symmetry about `U415`'s centerline (`X = 95.00 mm`), yielding an identical `12.81 mm` center-to-center distance from `U415` to both channels (`OPA1612AIDR.pdf` SBOS450C pp. 3, 6, 15, 18–20, 32; `ch08_audio_dac_iv.typ` L503–575).

- *Mirror-Symmetric Local Bypass & Filter Network (V2):* Both channels mirror every supply bypass and C0G LPF capacitor tightly around their parent op-amp: `C443`/`C444` (`(82.25, 82.80/86.20)`, `5.05 mm` west of `U416`) mirror `C449`/`C450` (`(107.75, 82.80/86.20)`, `5.05 mm` east of `U417`); `4.7 nF` I/V and `15 nF` LPF C0G caps `C445`–`C448` (`X = 79.50–87.75, Y = 80.20–88.80`) mirror `C451`–`C454` (`X = 103.00–107.50, Y = 80.20–89.00`); and `22 µF 25 V 1210` coupling caps `C474`/`C475` mirror `C476`/`C477` around `U416`/`U417`. Directly underneath on `B.Cu`, precision `200 Ω 0.1%` / `100 Ω` thin-film resistors `R445`–`R447` (`X = 87.00, Y = 82.50/84.50/86.50`, plus `R444` `F.Cu` at `(79.00, 80.50)`) mirror `R448`–`R451` (`X = 103.00/100.50, Y = 82.50/84.50/86.50`).
- *`V_CM_1V65`, Guard Ring & Output Pairs:* Share `V_CM_1V65` (`R502`/`R503` at `(84.50/89.50, 84.50)` `B.Cu` + `C478`/`C479`) symmetrically to `+IN` pins 3/5; keep sensitive inverting inputs far from `V+`/`V-` and outputs (perpendicular crossings only); consider a driven low-Z guard ring around summing nodes (p. 20). Route `DAC_L_P/N` and `DAC_R_P/N` as tightly coupled `0.15 mm / 0.15 mm` differential pairs south into Zone 6 (`U425`–`U428`).
- *Package Substitution Caution (`SBOS450C` p. 3 Note 2):* Live `OPA1612AIDR` uses `SOIC-8` (`D0008A`, zero thermal pad). If the `WSON-8` (`DRG0008A`) variant is ever substituted in a future revision, its exposed pad *MUST connect to `V-` (`-5V0_AUDIO`), NEVER GND*.

#_ch4-crop-pair(
  "assets/ds_layout/audio_dac_opa1612_iv_app.png",
  "OPA1612AIDR (SBOS450C p. 18, Fig. 35)",
  [Audio DAC post-filter topology (transimpedance I/V + LPF) matched symmetrically across `U416` (L) and `U417` (R).],
  "assets/ds_layout/audio_dac_opa1612_layout.png",
  "OPA1612AIDR (SBOS450C p. 20, Fig. 36)",
  [Board layout showing `< 1.5 mm` `V+/V-` bypass caps, tight `R_F/C_F` at pins 2/6, and input-to-supply isolation.],
  caption: [TI `OPA1612AIDR` DAC post-filter circuit and PCB layout guidelines applied symmetrically to `U416` and `U417`.],
  max_h: 2.20in,
) <fig-ch4-opa1612>

== Zone 5 Master Component Placement Summary

#eng_table(
  columns: (0.50fr, 1.30fr, 0.90fr, 0.42fr, 0.42fr, 1.96fr),
  align: (center, left, center, right, center, left),
  text-size: 7.2pt,
  inset: (x: 3.8pt, y: 2.9pt),
  caption: [Master V2 placement coordinates (`placement_spec.json`) and datasheet layout invariants for Zone 5 (`Z5_AUDIO_DIG_DAC`) key silicon.],
  [*Ref*], [*MPN / Function*], [*KiCad (X, Y) mm*], [*Rot*], [*Side*], [*Key Placement & Layout Invariant*],
  [`U400`], [`XU316-1024-QF60B-C24`], [`(95.00, 42.00)`], [`0°`], [`F.Cu`], [POFV pad 65 GND + ring pads 61–64; `C411`/`C412` on `B.Cu`; `R568` on `F.Cu`],
  [`U401`], [`W25Q64JVSSIQ` QSPI], [`(85.50, 42.00)`], [`0°`], [`F.Cu`], [`9.50 mm` to `U400` (`<= 15 mm`); `C414` `4.50 mm`; `R501` `B.Cu`; clip clear],
  [`Y400`], [`24.000 MHz` XTAL], [`(93.50, 48.00)`], [`90°`], [`F.Cu`], [`6.18 mm` to `U400`; `C410` `2.06 mm`; `F.Cu` GND guard ring],
  [`Y401`], [`NZ2520SDA` `45.1584M`], [`(104.50, 38.50)`], [`0°`], [`F.Cu`], [`43 fs` jitter; `C405` `3.59 mm`; `C_L <= 15 pF`; `50 Ω` `MCLK` `>= 3W`],
  [`Y402`], [`NZ2520SDA` `49.152M`], [`(104.50, 44.50)`], [`0°`], [`F.Cu`], [`R569` `3.70 mm` east; `U407` `(108.00, 39.00)` `< 6 mm` OE],
  [`U402`], [`TPS62825DMQR` HotRod], [`(85.50, 51.00)`], [`0°`], [`F.Cu`], [`L400` `(89.5, 51.0)` `4.00 mm`; `C400` `3.00 mm`; `33.53 mm` to `U416`],
  [`U404`], [`PCA9306DCUR` I2C], [`(96.50, 51.00)`], [`0°`], [`F.Cu`], [Live zero-offset isolator; `R556` `2.80 mm` + `C404` `100 pF` local],
  [`U408`], [`SN74CB3Q3253PWR`], [`(104.50, 51.00)`], [`0°`], [`F.Cu`], [Side-by-side w/ `U409` `(104.50, 56.80)`; no `90°` bends; `±3 mm` I2S match],
  [`U418`], [`TPS629210DRLR` `+5.5V`], [`(84.50, 62.50)`], [`0°`], [`F.Cu`], [`L405` `(89.5, 62.5)` `5.00 mm`; `C424`/`C425` `Y<=59`; `22.14 mm` to `U416`],
  [`U419`], [`TPS63700DRCR` `-5.5V`], [`(96.50, 63.00)`], [`0°`], [`F.Cu`], [`L406` `6.00 mm`; `C434` `(98.8, 54.8)` `8.55 mm` (`Y<66.5`); `11.60 mm` to `U415`],
  [`U420`], [`LT3045IMSE` `+5V0`], [`(105.00, 69.50)`], [`0°`], [`F.Cu`], [`2×3` POFV to Quiet GND; `R432` `6.52 mm`; `OUTS` at `C427`; `R532` `F.Cu`],
  [`U421`], [`LT3094EMSE` `-5V0`], [`(105.00, 74.50)`], [`0°`], [`F.Cu`], [*CRITICAL Non-GND EP -> `-5V5_AUDIO_PRE`* (`>= 0.30 mm` GND clearance)],
  [`U422`], [`LT3042IMSE` `+3V3`], [`(84.50, 67.00)`], [`0°`], [`F.Cu`], [`2×2` POFV to Quiet GND; `R435` `4.46 mm` west; `C428` `3.00 mm`],
  [`U424`], [`PCA9306DCUR` DAC I2C], [`(84.50, 74.50)`], [`0°`], [`F.Cu`], [West of `U415`; `R559`/`C514` `2.70 mm`, `C524` `3.30 mm` local],
  [`U415`], [`ES9039Q2M` DAC], [`(95.00, 74.50)`], [`0°`], [`F.Cu`], [Master star-join GND (`3×3` POFV); `C437`/`C439`–`C442` directly on `B.Cu`],
  [`U416`], [`OPA1612AIDR` L I/V], [`(87.00, 84.50)`], [`0°`], [`F.Cu`], [Mirror symmetric (`12.81 mm` to `U415`); `C443`–`C448` mirrored; `R445`–`R447` `B.Cu`],
  [`U417`], [`OPA1612AIDR` R I/V], [`(103.00, 84.50)`], [`0°`], [`F.Cu`], [Mirror symmetric (`12.81 mm` to `U415`); `C449`–`C454` mirrored; `R448`–`R451` `B.Cu`],
)
