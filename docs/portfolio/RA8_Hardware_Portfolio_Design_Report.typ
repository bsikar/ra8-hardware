// ============================================================================
// RA8 Hardware Engineering Portfolio Design Report
// Data-driven Typst master document (consumes portfolio_data.json)
// Regenerate via: python docs/portfolio/build_portfolio_report.py
// ============================================================================

#import "portfolio_template.typ": *

#let data = json("portfolio_data.json")
#let s = data.summary
#let dap = data.dap
#let esp = data.espresso

#let fmt-usd(v) = {
  let cents = calc.round(float(v) * 100)
  let whole = calc.quo(cents, 100)
  let frac = calc.rem(cents, 100)
  let frac-str = if frac < 10 { "0" + str(frac) } else { str(frac) }
  "$" + str(whole) + "." + frac-str
}

#let fmt-num(v, digits: 2) = {
  if v == none { "—" } else {
    let scale = calc.pow(10, digits)
    let scaled = calc.round(float(v) * scale)
    let neg = scaled < 0
    let abs-s = calc.abs(scaled)
    let whole = calc.quo(abs-s, scale)
    let frac = calc.rem(abs-s, scale)
    let frac-str = str(frac)
    while frac-str.len() < digits { frac-str = "0" + frac-str }
    (if neg { "-" } else { "" }) + str(whole) + (if digits > 0 { "." + frac-str } else { "" })
  }
}

#show: portfolio-doc.with(
  title: "RA8 Hardware Engineering Portfolio",
  subtitle: "Mixed-Signal Audio, E-Ink & IEC 60335 Mains Control Architecture",
  doc-id: "RA8-PORTFOLIO-REV1",
  author: data.author,
  generated-at: data.generated_at,
  purchasing-authorized: data.purchasing_authorized,
)

// ============================================================================
// COVER PAGE — SINGLE-PAGE EXECUTIVE PORTFOLIO SHEET
// ============================================================================
#block(width: 100%, {
  line(length: 100%, stroke: 2.0pt + col-navy)
  v(5pt)
  grid(
    columns: (1fr, auto),
    align: (left + horizon, right + horizon),
    text(size: 8.0pt, weight: "bold", fill: col-slate, tracking: 0.10em)[HARDWARE ENGINEERING DESIGN & VERIFICATION PORTFOLIO],
    badge(data.report_stage),
  )
  v(3pt)
  text(size: 20.0pt, weight: "bold", fill: col-navy)[RA8 Dual-Platform Hardware Portfolio]
  v(2pt)
  text(size: 9.8pt, fill: col-muted)[
    System Architecture, 16-Layer Mixed-Signal PCB & IEC 60335-2-15 Mains Control, #mono[ngspice] Verification, and Build123d Mechanical DFM
  ]
  v(5pt)
  grid(
    columns: (1.25fr, 1.05fr, 0.90fr, 1.15fr),
    column-gutter: 8pt,
    [
      #text(size: 6.7pt, weight: "bold", fill: col-muted, tracking: 0.05em)[REPOSITORY]\
      #mono-sm[#data.repo]
    ],
    [
      #text(size: 6.7pt, weight: "bold", fill: col-muted, tracking: 0.05em)[ENGINEER]\
      #text(size: 7.8pt)[#data.author]
    ],
    [
      #text(size: 6.7pt, weight: "bold", fill: col-muted, tracking: 0.05em)[LIVE SNAPSHOT]\
      #mono-sm[#data.generated_at]
    ],
    [
      #text(size: 6.7pt, weight: "bold", fill: col-muted, tracking: 0.05em)[PROCUREMENT GATE]\
      #badge(if data.purchasing_authorized { "AUTHORIZED: TRUE" } else { "purchasing_authorized: false" })
    ],
  )
  v(4pt)
  line(length: 100%, stroke: 0.6pt + col-rule)
})

#v(3pt)

// Dual-Flagship Hero Visual Pair
#figure-pair(
  dap.renders.hero_rear_showcase,
  "PROJECT 1 · RA8-DAP-EREADER (V3.7 NO-CAM FLUSH GLASS BACK)",
  "RA8P1 16L ENIG POFV PCBA, 6061-T6 CNC chassis, crystal-clear AR glass, dual USB-C, 3.5 mm + 4.4 mm balanced jacks",
  esp.renders.hero_mech_kit,
  "PROJECT 2 · RA8-ESPRESSO-CONTROLLER (REV 3 ZERO-DRILL KIT)",
  "Gaggia Classic E24 5.0\" 1,000-nit IPS display head, Hammond 1591DBK HV cradle, 6061-T6 Al Omron SSR spreader",
  max-h: 2.02in,
)

#v(3pt)

// Portfolio KPI Strip
#kpi-strip((
  (label: "Flagship Systems", value: str(s.platforms) + " Platforms", sub: str(s.custom_pcbs) + " Custom KiCad 10 PCBs"),
  (label: "Schematic ERC", value: str(s.erc_total_errors) + " Err / " + str(s.erc_total_warnings) + " Warn", sub: str(s.total_schematic_sheets) + " Hierarchical Sheets"),
  (label: "Pure-Python CI", value: str(s.ci_passed) + "/" + str(s.ci_total) + " PASS", sub: "Pinmux, Power, Safety, BOM"),
  (label: "ngspice Benches", value: str(s.spice_passed) + "/" + str(s.spice_total) + " PASS", sub: str(dap.sim_total) + " DAP + " + str(esp.sim_total) + " Espresso"),
  (label: "STEP DFM Audits", value: str(s.step_passed) + "/" + str(s.step_total) + " PASS", sub: "gemcad_check_step B-Rep"),
))

#v(3pt)

#callout(
  title: "Procurement Hold & Engineering Scope Governance",
  kind: if data.purchasing_authorized { "pass" } else { "hold" },
)[
  Both flagship hardware programs enforce *`purchasing_authorized: false`* across machine-checked JSON specifications, bring-up plans, and GitHub Actions CI gates. Zero fabrication orders, PCBA runs, or off-board modules may be purchased until final DRC/SI/PI closure (Phases B–D) reaches `0` errors / `0` warnings and explicit owner release is granted. All metrics, tables, and renders in this report are compiled live from repository artifacts.
]

#v(2pt)

// Compact 2-Column Contents Box (guaranteed 1-page cover fit)
#block(
  width: 100%,
  fill: col-bg,
  stroke: 0.45pt + col-rule,
  radius: 2pt,
  inset: (x: 9pt, y: 6pt),
  {
    text(size: 7.4pt, weight: "bold", fill: col-slate, tracking: 0.06em)[REPORT CONTENTS]
    v(3pt)
    set text(size: 7.5pt)
    set par(leading: 0.40em)
    columns(2, gutter: 14pt, outline(title: none, depth: 2, indent: 0.8em))
  },
)

// ============================================================================
// SECTION 1: CROSS-PLATFORM ARCHITECTURE & VERIFICATION EXECUTIVE MATRIX
// ============================================================================
#section-opener(
  1,
  "Portfolio Architecture & Verification",
  "Cross-Platform Summary & Live CI Pass Matrix",
  summary: [
    Two independent embedded hardware platforms built on the Renesas RA8 dual-core Arm Cortex-M85 (#mono[1 GHz]) + Cortex-M33 (#mono[250 MHz]) architecture, sharing a unified KiCad 10 symbol, footprint, and STEP library (#mono[libs/]) while maintaining strict domain isolation between battery-powered mixed-signal audio (#mono[ra8-dap-ereader]) and line-powered IEC 60335-2-15 mains appliance control (#mono[ra8-espresso-controller]).
  ],
)

== Platform Architectural Comparison

#eng-table(
  columns: (1.20fr, 2.08fr, 2.08fr),
  inset: (x: 4.0pt, y: 2.1pt),
  text-size: 7.2pt,
  caption: [Architectural specifications across both flagship Renesas RA8 hardware platforms.],
  [Parameter], [Project 1: #mono[ra8-dap-ereader]], [Project 2: #mono[ra8-espresso-controller]],
  [Primary MCU],
  [`R7KA8P1KFLCAC#UC0` (289-LFBGA, 0.65 mm pitch; #dap.pinmux.active_port_balls active + #dap.pinmux.spare_port_balls spare + #dap.pinmux.dedicated_balls dedicated balls)],
  [#mono[R7KA8D2KFLCAC] (289-LFBGA, 0.65 mm pitch; #esp.pinmux.active_port_balls active + #esp.pinmux.spare_port_balls spare + #esp.pinmux.dedicated_balls dedicated balls)],
  [Memory & Storage],
  [64 MiB (#mono[32M×16]) SDRAM (#mono[IS42S16320F-6BLI]), 64 MiB Octal NOR (#mono[IS25LX512M-JHLE]), 8 GB SD NAND (#mono[ZDSD64GLGEAG-R]), microSD],
  [2 MB on-chip SRAM + 1 MB MRAM A/B OTA (*zero external SDRAM pins*); CR2032 #mono[VBATT] hardware RTC (#mono[ABS07])],
  [Display Subsystem],
  [6.0" E-Ink Carta 1300 (#mono[ED060KHE]) direct-drive 8-bit parallel + #mono[TPS651851] HV PMIC + #mono[TT21100] touch + dual-temp frontlight],
  [5.0" #mono[1,000-nit] non-touch IPS (#mono[CFAF800480E3-050SN], 800×480 RGB24 via #mono[GLCDC], integrated #mono[ST7262] bias + #mono[TPS61169] CC BL)],
  [Wireless Co-Processors],
  [#mono[ESP32-C6-WROOM-1-N8] (Wi-Fi 6 / BLE via 4-bit SDIO + UART) + #mono[FSC-BT1058] (QCC5181 LDAC / aptX Lossless / LE Audio)],
  [`ESP32-C6-WROOM-1-N8` (Wi-Fi 6 / BLE 5.3 via SPI + `HANDSHAKE`/`DATA_READY` + UART recovery header `J6`)],
  [Domain-Specific Front End],
  [Hi-Fi Audio: #mono[XU316-1024] + #mono[ES9039Q2M] + 2× #mono[OPA1612] + 2× #mono[OPA1622] IEM / 2× #mono[OPA1656] + 8× #mono[BUF634A] balanced Class-AB + #mono[TLV320ADC5120] + #mono[MK400]],
  [120 VAC / 60 Hz / 1,350 W Mains: #mono[Omron G3NA-220B] SSR + #mono[G2RL-1A-E] 16 A safety relay + #mono[BTA16]/#mono[BTA08] triacs + #mono[H11AA1] ZCD + #mono[MAX31865] PT1000],
  [PCB Partitioning & Stackup],
  [Single 16L #mono[JLC16161H-3313] ENIG POFV (#mono[112.0 × 154.0 × 1.6028 mm]), 0 blind/buried vias, #mono[50 Ω] SE / #mono[90 Ω] USB diff],
  [Two-board split: HV 2L 2 oz (#mono[130 × 68 mm], 4 kVAC barrier) + UI 4L SELV (#mono[105 × 70 mm]), joined via 34P Molex Milli-Grid],
  [Power Architecture],
  [Dual symmetric USB-C PD 3.1 (2× #mono[TPS25751S] + wet-port inhibit) + #mono[BQ25798] 2S1P 3500 mAh (25.9 Wh) NVDC + #mono[LT8582] ±8.5/±12 V],
  [#mono[RECOM RAC15-05SK] (15 W, 4 kVAC, 2× derated to 7.5 W @ 75 °C), #mono[TPS563201] 3.3 V buck, < 0.50 W Standby (0.294 W est.)],
  [Mechanical Enclosure],
  [No-Cam V3.7 CNC 6061-T6 Al unibody + flush crystal-clear AR glass back (#mono[Z=+0.05 mm]) + PPS/LCP RF crown (#dap.step_passed/#dap.step_total STEP PASS)],
  [Rev 3 zero-drill Gaggia E24 kit: 45° 5.0" clamshell (+#fmt-num(esp.mech_metrics.cabinet_margin_mm, digits: 2) mm US cabinet margin) + #mono[Hammond 1591DBK] cradle + Al SSR spreader (#esp.step_passed/#esp.step_total PASS)],
  [Procurement Status],
  [#badge("purchasing_authorized: false")],
  [#badge("purchasing_authorized: false")],
)

== Live Verification & CI Pass Matrix

All headless pure-Python verification gates run in GitHub Actions (`ci.yml` and `espresso-ci.yml`) and are executed live in parallel during report generation.

#eng-table(
  columns: (1.02fr, 1.55fr, 1.28fr, 0.52fr, 0.52fr, 2.05fr),
  align: (left, left, left, right, center, left),
  inset: (x: 3.8pt, y: 2.1pt),
  text-size: 7.1pt,
  caption: [Live pure-Python CI verification matrix (#s.ci_passed/#s.ci_total PASS) executed directly from repository scripts.],
  [Project], [Verification Gate], [Script], [Time], [Status], [Live Output Summary],
  ..data.ci_matrix.map(c => (
    mono-sm[#soft-wrap(c.project)],
    [#c.check],
    mono-sm[#soft-wrap(c.script)],
    [#fmt-num(c.duration_s, digits: 2)s],
    badge(c.status),
    text(size: 6.9pt, fill: col-muted)[#soft-wrap(c.summary)],
  )).flatten(),
)

// ============================================================================
// SECTION 2: PROJECT 1 — RA8-DAP-EREADER
// ============================================================================
#section-opener(
  2,
  "Project 1 · Portable Mixed-Signal DAP & E-Ink E-Reader",
  "ra8-dap-ereader (Dual-Core RA8P1 16-Layer Rev 1.0)",
  summary: [
    Pocket 6.0" E-Ink Carta 1300 reader and reference balanced headphone amplifier built on a single #mono[#dap.board_mm mm] 16-layer JLCPCB #mono[JLC16161H-3313] ENIG POFV PCB inside a No-Cam V3.7 CNC 6061-T6 aluminum chassis with a flush crystal-clear dual-AR rear glass showcase window. All rear camera, flash, and #mono[SW305] shutter hardware are eliminated in Rev 1.0 while retaining the bottom-port #mono[MK400] MEMS microphone and #mono[TLV320ADC5120] ADC.
  ],
)

== System Architecture & Subsystem Allocation

The architecture partitions high-speed digital logic, 2S battery/USB-PD power conversion, and ultra-low-noise bipolar analog audio into isolated copper and mechanical zones across #dap.erc.sheets hierarchical KiCad 10 sheets (#dap.erc.errors ERC errors, #dap.erc.warnings warnings):

- *Compute & Memory Core (`U1`, `U100`, `U101`, `U108`, `J100`):* Dual-core Renesas `R7KA8P1KFLCAC#UC0` (`1 GHz` CM85 + `250 MHz` CM33, 289-LFBGA, #dap.pinmux.active_port_balls active port balls verified with 0 conflicts) paired with *64 MiB (`32M × 16-bit`) 166 MHz SDRAM (`IS42S16320F-6BLI`, `U100`)*, *64 MiB Octal xSPI NOR (`IS25LX512M-JHLE`, `U101`)*, *8 GB LGA-8 SD NAND (`ZDSD64GLGEAG-R`, `U108` on `B.Cu`, `SCI7_C`)*, and a switchable-power microSD slot (`DM3AT-SF-PEJM5`, `J100`, `TPS22950` + `TPS3808G30`).
- *Direct-Drive E-Ink & Wireless Crown (`U300`, `U309`, `U405`):* Direct 8-bit parallel drive to `ED060KHE` Carta 1300 (+15 V / −15 V / +22 V / −20 V / VCOM via `TPS651851RSLR` with `VGH − VGL = 42.2 V < 45 V` abs max), dual `TPS61165` warm/cool frontlight boost converters, `TT21100` capacitive touch over 0 V-offset `PCA9306` isolated I2C, `ESP32-C6-WROOM-1-N8` (Wi-Fi 6 / BLE via 4-bit SDIO + 4-wire UART), and `FSC-BT1058` (Qualcomm QCC5181 LDAC / aptX Lossless / LE Audio). Both RF modules occupy an all-layer copper-free keepout backed by a dielectric PPS/LCP crown (`0.0000 mm³` metal overlap).
- *Reference Audio Chain (`U400`, `U415`, `U416–U437`, `U450`, `MK400`, `K400–K405`):* `XU316-1024-QF60B-C24` 16-core USB audio processor with dual integer-multiple oscillators (`45.1584 / 49.152 MHz`) feeding `ES9039Q2M` stereo DAC (±5 V via `LT3045`/`LT3094` + `LT3042` AVCC), dual `OPA1612` I/V & LPF (`f_-3dB = 83.6 kHz`), and a dual-tier output stage:
  - _Portable IEM Stage (3.5 mm TRS/TRRS `J401`):_ 2× `OPA1622IDRCR` on quiet ±5.0 V rails (< 1.0 µVrms floor).
  - _Balanced High-Swing Class-AB Stage (4.4 mm Pentaconn `J402`):_ 2× `OPA1656IDR` + 8× `BUF634AIDDAR` (ballast-shared, BW floating low-power bias) driven by `LT8582` stepped bipolar rails (±8.5 V low-Z / ±12.0 V high-Z; 1.5 W/ch @ 32 Ω, 400 mW/ch @ 300 Ω).
  - _Relay Isolation & Recording:_ 6× Omron `G6K-2F-Y` DPDT relays provide anti-pop muting (`K400–K403`) and mutually exclusive 3.5 mm / 4.4 mm jack lockout (`K404–K405`). `TLV320ADC5120` (120 dB DNR, 768 kHz) captures both the bottom-port `MK400` (`IM73A135V01`) MEMS mic and inline TRRS headset mic.
- *Dual Symmetric USB-C PD 3.1 & 10 Hardware Safeguards:* Independent `TPS25751SRSMR` + `CAT24C512` controllers on Port A (`J200`) and Port B (`J200B`) with `TPD6S300A` port protection, back-to-back `SiS412DN` VBUS FETs, hardware SBU liquid-detection inhibit (`V_BUS < 12 mV` when wet), `USB2513B`/`TS3USB221` hub crossbar, and `BQ25798` 2S NVDC charger (#dap.battery.topology #dap.battery.capacity_mah mAh / #dap.battery.nominal_wh Wh) protected by `S-8252AAG` primary OCD/OV/UV, `BQ29209` secondary OV/balancer, `MAX17261` EZ fuel gauge, `TPS3700` UVLO (6.47 V), `INA180A2`/`LM393` >2.5 A OC latch, `LM339` DC-offset relay trip (< 19 ms), and `TMP1075` hardware thermal foldback.

== Power Tree, Operating Modes & Thermal Envelope

#eng-table(
  columns: (1.52fr, 0.96fr, 0.68fr, 0.86fr, 2.55fr),
  align: (left, left, right, right, left),
  breakable: false,
  caption: [Live operating mode power & runtime budget from `ra8-dap-ereader/specs/power_budget.json` (#dap.battery.topology #dap.battery.capacity_mah mAh, #dap.battery.usable_wh Wh usable, R#sub[θCA] = 4.8 K/W).],
  [Operating Mode], [Source], [P#sub[batt] (W)], [Est / Spec (h)], [Thermal & Load Profile],
  ..dap.power_modes.map(m => (
    mono-sm[#soft-wrap(m.name)],
    text(size: 7.1pt)[#soft-wrap(m.source)],
    [#if m.power_w != none [#fmt-num(m.power_w, digits: 3)] else [PD/Batt]],
    [#if m.est_runtime_h != none [#fmt-num(m.est_runtime_h, digits: 1) / #m.min_runtime_h] else [Thermal]],
    text(size: 7.1pt)[#m.notes],
  )).flatten(),
)

== 16-Layer #mono[JLC16161H-3313] ENIG POFV PCB Implementation

The board (#mono[#dap.board_mm mm]) uses the JLCPCB 16-layer #mono[JLC16161H-3313] stackup with 100% through-hole POFV (via-in-pad) — *zero blind or buried vias* — providing five unbroken internal #mono[GND] planes (#mono[In1], #mono[In4], #mono[In8], #mono[In11], #mono[In14]) shielding high-speed SDRAM/Octal NOR/USB layers (#mono[In2/In3]) from quiet analog audio routing (#mono[In9/In10]).

#figure-pair(
  dap.renders.pcb_3d_iso_front,
  "3D POPULATED PCB — FRONT ISOMETRIC (F.CU)",
  "16L ENIG POFV assembly: RA8P1 BGA289, 6× Omron G6K relays, 8× BUF634A, dual USB-C, 3.5 mm + 4.4 mm jacks",
  dap.renders.pcb_3d_bare_front,
  "BARE SILKSCREEN & ENIG PAD TOPOLOGY (F.CU)",
  "Unpopulated copper/mask/silkscreen view verifying RF keepouts (top-left/top-right), BGA fanout, and relay matrix",
  caption: [Populated 3D and bare-board silkscreen views of `ra8-dap-ereader_rev1.kicad_pcb` (#mono[#dap.board_mm mm]).],
  max-h: 2.25in,
)

#figure-pair(
  dap.renders.pcb_3d_back,
  "3D POPULATED PCB — REAR FACE (B.CU)",
  "Rear B.Cu decoupling array, U108 8 GB SD NAND LGA-8, U216 USB crossbar, and board revision silkscreen",
  dap.renders.pcb_composite,
  "ALL-SIGNALS COMPOSITE COPPER ROUTING",
  "16-layer signal overlay across F.Cu/B.Cu and internal routing pairs (In2/3, In6/7, In9/10, In12/13)",
  caption: [Rear-face `B.Cu` population and composite 16-layer copper routing density of `ra8-dap-ereader_rev1.kicad_pcb`.],
  max-h: 2.20in,
)

#callout(
  title: "Live 16L DRC Audit Breakdown (" + dap.drc.status + ")",
  kind: if dap.drc.warnings == 0 and dap.drc.errors == 0 { "pass" } else if dap.drc.errors == 0 { "warn" } else { "fail" },
)[
  Live `ra8-dap-ereader_rev1_drc.json` (timestamp #mono[#dap.drc.date]): *#mono[#dap.drc.errors] DRC errors*, *#mono[#dap.drc.unconnected] unconnected items*, *#mono[#dap.drc.shorts] shorts*, *#mono[#dap.drc.courtyards] courtyard overlaps*, *#mono[#dap.drc.isolated_copper] isolated copper islands*, and *#mono[#dap.drc.real_parity] real schematic parity issues*.
  #if dap.drc.warnings > 0 [
    Remaining *#mono[#dap.drc.warnings]* warnings queued for Phase D surgical cleanup: #dap.drc.top_warnings.map(w => [#mono-sm[#w.type] (#w.count)]).join(", "). Production fab requires JLCPCB Impedance Control (90 Ω ± 10% USB differential, 50 Ω ± 10% SE).
  ] else [
    Zero DRC warnings remain; board is ready for Phase E final Gerber sign-off.
  ]
]

== Analog, Power & Protection `ngspice` Verification (#dap.sim_passed/#dap.sim_total PASS)

#eng-table(
  columns: (1.92fr, 0.50fr, 4.18fr),
  align: (left, center, left),
  inset: (x: 4.2pt, y: 2.5pt),
  text-size: 7.3pt,
  caption: [Live `ngspice` batch simulation suite results loaded from `ra8-dap-ereader/sim/out/results.json` (#dap.sim_passed/#dap.sim_total PASS).],
  [Simulation Bench], [Result], [Measured Key Verification Metrics],
  ..dap.sim_rows.map(r => (
    mono-sm[#soft-wrap(r.bench)],
    badge(r.status),
    text(size: 7.2pt)[#r.key_metrics],
  )).flatten(),
)

== No-Cam V3.7 CNC Mechanical Enclosure & `gemcad_check_step` DFM Audit

The authoritative Build123d release (`schema_version: 3.7.0`, `126.0 × 168.8 × 23.0 mm` outer envelope) supersedes all legacy camera-era Fusion exports. A single monolithic dual-AR tempered aluminosilicate glass rear plate (`151.68 × 105.88 mm`, `Z_out = +0.05 mm` dead flush) sits inside a continuous 1.50 mm CNC rebate spanning both the dark-graphite anodized 6061-T6 aluminum chassis and the color-matched PPS/LCP top RF crown. Zero metal overlaps `U309` or `U405`, a dedicated `B.Cu` relief pocket clears `U108` (1.02 mm verified clearance with 1.06 mm solid aluminum roof), and 0.35 mm recessed corner silicone feet prevent glass abrasion with 0.000 mm desk wobble.

#figure-quad(
  dap.renders.hero_front_34,
  "V3.7 FRONT 3/4 — 6.0\" E-INK & BOTTOM I/O",
  "Flush front cover glass, dual USB-C, 3.5 mm + 4.4 mm jacks, MK400 pinhole",
  dap.renders.hero_rear_showcase,
  "V3.7 REAR 3/4 — FLUSH CRYSTAL-CLEAR GLASS",
  "Monolithic AR glass back; zero camera bump, flash hole, or SW305 slot",
  dap.renders.enclosure_cutaway,
  "INTERNAL CUTAWAY — STACKUP & BATTERY BAY",
  "16L PCBA, 2S LiPo armor, Kapton/Poron barrier, copper BUF634A spreader",
  dap.renders.enclosure_exploded,
  "EXPLODED ASSEMBLY — 68-SOLID B-REP STACK",
  "Al-6061 chassis, PPS/LCP RF crown, Viton O-rings, Torx T6/PEEK fasteners",
  caption: [Blender Cycles studio renders of the V3.7 No-Cam #mono[ra8-dap-ereader] mechanical assembly (#dap.step_passed/#dap.step_total STEP PASS).],
  max-h: 1.78in,
)

#eng-table(
  columns: (1.78fr, 0.44fr, 0.46fr, 0.48fr, 1.35fr, 0.68fr, 0.54fr),
  align: (left, right, right, right, left, right, center),
  inset: (x: 4.0pt, y: 2.5pt),
  text-size: 7.2pt,
  breakable: false,
  caption: [Live `gemcad_check_step` OpenCASCADE B-Rep audit from `ra8-dap-ereader/mechanical/exports/step_dfm_audit.json` (#dap.step_passed/#dap.step_total STEP files PASS, #dap.dfm_checks_passed/#dap.dfm_checks_total V3.7 dimensional DFM checks PASS).],
  [STEP File (`mechanical/exports/`)], [Solids], [Invalid], [Overlaps], [B-Rep Envelope (mm)], [Vol (cm³)], [Audit],
  ..dap.step_rows.map(r => (
    mono-sm[#soft-wrap(r.file)],
    [#r.solids],
    [#r.invalid],
    [#r.overlaps],
    mono-sm[#r.envelope_mm],
    [#fmt-num(r.volume_mm3 / 1000.0, digits: 2)],
    badge(r.status),
  )).flatten(),
)

*Verified V3.7 DFM Dimensional Clearances (#dap.dfm_checks_passed/#dap.dfm_checks_total PASS):*
#text(size: 7.6pt)[#dap.dfm_checks.map(c => [#c.name: #mono-sm[#c.value]]).join(" · ").]

== BOM Cost Reconciliation, Sourcing Provenance & Procurement Hold

#callout(title: "Procurement Hold — ra8-dap-ereader (purchasing_authorized: false)", kind: "hold")[
  Live canonical BOM (`ra8-dap-ereader_rev1_bom.csv`) contains *#mono[#dap.bom_csv.row_count] rows (#mono[#dap.bom_csv.unique_mpns] unique MPNs)* and mechanical BOM (`mechanical_bom.csv`) tracks *#mono[#dap.mech_bom.line_items] line items (#mono[#dap.mech_bom.total_parts] hardware pieces)*. Pricing below is drawn from `specs/bom_cost_and_sourcing.json` (#mono[#dap.cost.snapshot_placements] populated PCB placements / #mono[#dap.cost.snapshot_unique_mpns] unique MPNs; note `mech_and_fab` retains the prior 8L PCB fab estimate — 16L JLCPCB Gerber quote refresh is pending Phase D closure). *Do not order until `purchasing_authorized: true`.*
]

#grid(
  columns: (1.05fr, 1.15fr),
  column-gutter: 8pt,
  align: top,
  [
    #eng-table(
      columns: (1.62fr, 0.50fr, 0.50fr, 0.72fr),
      align: (left, right, right, right),
      inset: (x: 3.8pt, y: 2.6pt),
      text-size: 7.2pt,
      breakable: false,
      caption: [On-board electronics & unit cost summary (qty-1 USD).],
      [Cost Category], [MPNs], [Qty], [Ext USD],
      ..dap.cost.subsystems.map(x => (
        [#x.subsystem], [#x.unique_mpns], [#x.qty], [#fmt-usd(x.ext_usd)],
      )).flatten(),
      [R/C Passives (cut tape)], [134], [776], [#fmt-usd(dap.cost.onboard_passives_usd)],
      [*Total On-Board PCB BOM*], [*#dap.cost.snapshot_unique_mpns*], [*#dap.cost.snapshot_placements*], [*#fmt-usd(dap.cost.onboard_total_usd)*],
      [Off-Board (6" EPD + 2S LiPo)], [2], [2], [#fmt-usd(dap.cost.offboard_active_usd)],
      [Fab / PCBA / CNC (Amort.)], [—], [1], [#fmt-usd(dap.cost.fab_mech_amortized_usd)],
      [*Unit Total (No-Cam Amort.)*], [—], [—], [*#fmt-usd(dap.cost.unit_amortized_nocam_usd)*],
      [*First-Proto Cash (incl. MOQ)*], [—], [—], [*#fmt-usd(dap.cost.first_proto_cash_nocam_usd)*],
    )
  ],
  [
    #eng-table(
      columns: (1.32fr, 0.36fr, 0.60fr, 0.66fr, 0.88fr),
      align: (left, right, right, right, left),
      inset: (x: 3.8pt, y: 2.6pt),
      text-size: 7.2pt,
      breakable: false,
      caption: [Top 10 on-board BOM cost drivers (live qty-1 pricing).],
      [MPN], [Qty], [Unit], [Ext], [Subsystem],
      ..dap.cost.top_drivers.map(d => (
        mono-sm[#soft-wrap(d.mpn)],
        [#d.qty],
        [#fmt-usd(d.unit_price_usd)],
        [#fmt-usd(d.ext_price_usd)],
        text(size: 6.8pt)[#d.subsystem],
      )).flatten(),
    )
  ],
)

*Sourcing Risk & Specialty Channel Flags (#dap.cost.risk_flags.len() items tracked):*
#text(size: 7.8pt)[#mono-sm[NBA1-24-001] (4.4 mm Pentaconn, JDM specialty channel), #mono-sm[XGL4020-{471,222,682}MEC] (Coilcraft direct molded inductors), #mono-sm[FSC-BT1058] (Feasycom direct QCC5181 module), and DigiKey backorder alternates logged for #mono-sm[BAT54JFILM] (#mono-sm[BAT54WS-7-F]), #mono-sm[BAV99,215] (#mono-sm[BAV99-7-F]), and #mono-sm[BAT54S-7-F] (#mono-sm[BAT54S,215]).]

// ============================================================================
// SECTION 3: PROJECT 2 — RA8-ESPRESSO-CONTROLLER
// ============================================================================
#section-opener(
  3,
  "Project 2 · IEC 60335-2-15 Mains & Display Controller",
  "ra8-espresso-controller (Gaggia Classic E24 SIN035R)",
  summary: [
    Two-board retrofit controller for the Gaggia Classic E24 (#mono[120 VAC / 60 Hz / 1,350 W]) separating lethal mains switching onto a reinforced 4 kVAC 2-layer HV board (#mono[130 × 68 mm], 2 oz Cu, housed inside a UL 94 V-0 #mono[Hammond 1591DBK]) from a low-voltage 4-layer SELV UI carrier (#mono[105 × 70 mm]) driving a 5.0" #mono[1,000-nit] non-touch IPS panel (#mono[CFAF800480E3-050SN]), knurled #mono[EC11] rotary encoder, dedicated #mono[Action]/#mono[Back] tactile switches, and #mono[ESP32-C6] radio inside a zero-drill Rev 3 mechanical kit.
  ],
)

== Two-Board Architecture & IEC 60335-2-15 PD3 Safety Interlocks

- *HV Mains & Sensor Board (`espresso_hv.kicad_pcb`, `130.0 × 68.0 mm`, 2L 2 oz Cu, #esp.hv_erc.sheets sheets, #esp.hv_erc.errors ERC):*
  - _Single Reinforced Isolation Barrier (#mono[#esp.isolation.standard]):_ Enforces *≥ #esp.isolation.min_creepage_mm mm creepage*, *≥ #esp.isolation.min_clearance_mm mm clearance*, and *≥ #esp.isolation.min_milled_slot_mm mm milled isolation slots* (2.4 mm routed) under `U200` (`H11AA1TVM`), `U201` (`MOC3052TVM`), `U202` (`MOC3063TVM`), and `K200` (`Omron G2RL-1A-E DC5`), qualified to *#esp.isolation.isolation_test_kvac kVAC*.
  - _Mains Loads & Protection:_ 15 A 250 VAC 3AB HRC ceramic main fuse (`0326015.MXP`) + dedicated 3.15 A T PSU fuse (`02183.15MXP`), 3× `V150LA20AP` MOVs, genuine chassis-mounted `Omron G3NA-220B` boiler SSR (1,350 W / 11.25 A full-cycle Bresenham) in series with a 16 A mechanical safety relay (`K200`, physically OPEN in Standby), `BTA16-600BW` + `MOC3052TVM` + 47 Ω / 100 nF X2 snubber for ULKA EX5 pump PSM, and `BTA08-600SW` + `MOC3063TVM` for the 3-way solenoid.
  - _Hardware Watchdog Interlock (< 200 ms Cutoff):_ `TPS3823-33DBVR` external supervisor + `SN74LVC1G74DCUR` fault latch + `Si2305CDS` P-MOSFET switch gate `+5V0_HV_EN`; any MCU hang or brownout drops `K200` and all optotriac LEDs in *< 1.4 ms* independently of firmware.
  - _Boiler & Pressure Sensing:_ `MAX31865ATP+` PT1000 RTD ADC (`R_REF = 4.02 kΩ` 0.1% 25 ppm), 10 kΩ / 15 kΩ 0.1% pressure divider + `BAV99` clamp + 10 kHz LPF (−32.9 dB), and `TH200` internal enclosure ambient NTC.
  - _CI-Enforced Forbidden-Parts List (#esp.forbidden_parts.len() banned patterns):_ Zero `MOC3021/3022/3023` (400 V insufficient), zero `HX711`, and zero counterfeit Fotek / `SSR-25DA` / `SSR-40DA` modules.
- *UI Display Carrier (`espresso_ui_rev1.kicad_pcb`, `105.0 × 70.0 mm`, 4L SELV, #esp.ui_erc.sheets sheets, #esp.ui_erc.errors ERC):*
  - _Zero-SDRAM `RA8D2` Compute Core:_ `R7KA8D2KFLCAC` (2 MB internal SRAM + 1 MB MRAM A/B OTA, zero SDRAM balls allocated across all 289 BGA balls), `TPS563201DDCR` 5 V → 3.3 V 3 A buck, `CR2032` `VBATT` RTC (`ABS07-32.768KHZ-1-T`), 10-pin ARM SWD (`J4`), and USB-C DFU (`J3`).
  - _5.0" 1,000-nit Non-Touch IPS (`CFAF800480E3-050SN`):_ 40-pin 0.5 mm bottom-contact FPC (`Hirose FH12-40S-0.5SH(55)`, `J1`) carrying 24-bit RGB `GLCDC` bus (±2.0 mm length match to `LCD_CLK`), integrated `ST7262` panel bias on `+3V3_MCU` (eliminating external AVDD/VGH/VGL PMIC), and `TPS61169DCKR` PWM CC LED backlight boost (`R38 = 1.47 Ω → 138.8 mA @ 12.0 V`; drop-in DigiKey alt `NHD-5.0-800480AF-ASXP` requires only `R38 = 3.40 Ω`).
  - _Ergonomic Controls & Unified Harness:_ Right-wall coaxial cluster combining knurled `EC11` push-encoder (`SW1`, `Y = +13 mm`) + right-angle `C&K PTS645VM58-2 LFS` tactile buttons (`SW5 Action` at `Y = -7 mm`, `SW4 Back` at `Y = -21 mm`, RC debounced + `PESD3V3S1BA` ESD TVS), `ESP32-C6-WROOM-1-N8` aligned to the removable ASA/PETG rear RF cap, and a single keyed 34-pin `Molex Milli-Grid` shielded harness (`J5 ↔ J209`).

== Mains, SELV Power Budget & Thermal Derating

#eng-table(
  columns: (1.30fr, 0.78fr, 0.62fr, 0.88fr, 0.90fr, 1.65fr),
  align: (left, center, center, right, right, left),
  breakable: false,
  caption: [Live SELV power budget from `ra8-espresso-controller/specs/power_budget.json` (`RECOM RAC15-05SK` 15 W PSU 2× derated to 7.50 W continuous at 75 °C internal rear ambient).],
  [Operating Mode], [Safety Relay], [5.0" LCD], [SELV Load], [75 °C Margin], [Mains / Compliance Note],
  ..esp.power_modes.map(m => (
    mono-sm[#soft-wrap(m.name)],
    badge(if m.relay_closed == "OPEN" { "OPEN" } else { "CLOSED" }),
    [#m.lcd_on],
    [#fmt-num(m.selv_w, digits: 2) W],
    [+#fmt-num(m.margin_w, digits: 2) W],
    [#if m.mains_w != none [Est. #mono-sm[#fmt-num(m.mains_w, digits: 3) W] mains (< 0.50 W IEC limit)] else [≤ 12.0 A branch derating (11.25 A boiler)]],
  )).flatten(),
)

== HV Mains & UI Carrier PCB Implementation

#figure-pair(
  esp.renders.hv_pcb_3d_iso,
  "HV MAINS BOARD — 3D POPULATED ISOMETRIC",
  "130 × 68 mm 2L 2 oz Cu: RAC15-05SK, G2RL-1A-E relay, dual HRC/PSU fuses, MOVs, BTA16/BTA08, 34P Milli-Grid",
  esp.renders.hv_pcb_bare_front,
  "HV MAINS BOARD — BARE SILKSCREEN & MILLED SLOTS",
  "2.4 mm routed slots across 4 kVAC reinforced barrier under H11AA1, MOC3052/3063, and K200 (>= 8.0 mm creepage)",
  caption: [Populated 3D and bare-silkscreen/slot views of `ra8-espresso-controller/hv/espresso_hv.kicad_pcb` (#esp.hv_drc.status).],
  max-h: 2.02in,
)

#figure-pair(
  esp.renders.ui_pcb_3d_iso,
  if esp.renders.ui_has_pcb_renders { "UI CARRIER — 3D POPULATED ISOMETRIC (4L SELV)" } else { "UI CARRIER — ROOT ARCHITECTURE (SCHEMATIC PREVIEW)" },
  if esp.renders.ui_has_pcb_renders { "105 × 70 mm 4L SELV: RA8D2 BGA289, ESP32-C6 keepout, FH12-40S FPC, EC11 + SW4/SW5" } else { "Live auto-fallback: switches automatically to UI 3D PCB render once Phase C exports pages/" },
  esp.renders.ui_pcb_bare_front,
  if esp.renders.ui_has_pcb_renders { "UI CARRIER — BARE SILKSCREEN & COPPER" } else { "UI CARRIER — 5.0\" IPS TFT & BACKLIGHT SHEET" },
  if esp.renders.ui_has_pcb_renders { "40-pin RGB bus length matching, TPS61169 tight loop, RF keepout & ch03 markings" } else { "CFAF800480E3-050SN J1 FPC + TPS61169 (138.8 mA @ 12 V); Phase C DRC export pending" },
  caption: [Espresso UI carrier (`espresso_ui_rev1`, #esp.ui_erc.errors ERC errors / #esp.ui_erc.warnings warnings; auto-loads Phase C 3D/bare PCB renders on regeneration).],
  max-h: 1.98in,
)

== Mains, Interlock, Sensor & Display `ngspice` Verification (#esp.sim_passed/#esp.sim_total PASS)

#eng-table(
  columns: (1.22fr, 0.58fr, 0.52fr, 4.28fr),
  align: (left, center, center, left),
  breakable: false,
  caption: [Live `ngspice` verification results loaded from `ra8-espresso-controller/sim/out/results.json` (#esp.sim_checks_passed/#esp.sim_checks_total parametric checks PASS).],
  [Simulation Bench], [Checks], [Status], [Measured Waveform & Parametric Margins],
  ..esp.sim_rows.map(r => (
    mono-sm[#soft-wrap(r.bench)],
    [#r.passed_checks/#r.checks],
    badge(r.status),
    text(size: 7.2pt)[#r.key_metrics],
  )).flatten(),
)

== Rev 3 Zero-Drill Mechanical Kit & `gemcad_check_step` DFM Audit (#esp.step_passed/#esp.step_total PASS)

All three mechanical assemblies mount onto the Gaggia Classic E24 (#mono[SIN035R]) with *zero holes drilled into the 304 stainless steel chassis*. Shrinking the symmetric clamshell to #mono[148.0 × 92.0 × 34.0 mm] at a #mono[#fmt-num(esp.mech_metrics.display_tilt_deg, digits: 1)°] viewing angle drops peak height above the #mono[#fmt-num(esp.mech_metrics.e24_deck_mm, digits: 1) mm] E24 cup-warmer deck to *+#fmt-num(esp.mech_metrics.peak_above_deck_mm, digits: 2) mm*, yielding a total installed height of *#fmt-num(esp.mech_metrics.total_installed_mm, digits: 2) mm (16.80")* and *+#fmt-num(esp.mech_metrics.cabinet_margin_mm, digits: 2) mm (+1.20")* clearance under standard #mono[#fmt-num(esp.mech_metrics.us_cabinet_mm, digits: 1) mm] (18.0") US upper kitchen cabinets. All FDM parts strictly specify *ASA or PETG (never PLA)* for 55–70 °C deck temperatures, with an RF-transparent rear ASA/PETG cap behind #mono[ESP32-C6] and a 6.5 mm CNC 6061-T6 aluminum spreader under #mono[Omron G3NA-220B].

#figure-pair(
  esp.renders.assembly1_multiview,
  "ASSEMBLY 1 — 5.0\" IPS DISPLAY HEAD & FUNNEL MOUNT",
  "45° symmetric clamshell, active-area aperture masking COG IC, PC lens rabbet, right-side EC11 + Action/Back bores",
  esp.renders.assembly1_quarter_section,
  "ASSEMBLY 1 — QUARTER-SECTION CUTAWAY",
  "2.0 mm optical PC lens + 0.4 mm anti-Newton ledge, 51.0 × 3.5 mm FPC relief slot, tucked twin arms, lateral cable trough",
  caption: [Build123d orthographic multi-view and quarter-section cutaway of Rev 3 Assembly 1 (0 overlaps, 1 connected component).],
  max-h: 2.02in,
)

#figure-pair(
  esp.renders.assembly2_hv_bracket,
  "ASSEMBLY 2 — HAMMOND 1591DBK EXTERNAL CRADLE",
  "Zero-drill ASA/PETG cradle (204.8 × 87.8 × 25.5 mm), external PE ear, split-grommet U-notches (0.01% overhang)",
  esp.renders.assembly3_ssr_spreader,
  "ASSEMBLY 3 — 6061-T6 AL SSR HEAT SPREADER",
  "CNC 98.0 × 70.0 × 6.5 mm plate, 0.5 mm Omron G3NA-220B datum pocket, tapped M4 @ 47.6 mm pitch",
  caption: [Build123d multi-view renders of Assembly 2 (#mono[Hammond 1591DBK] cradle) and Assembly 3 (#mono[6061-T6 Al] SSR spreader).],
  max-h: 1.92in,
)

#eng-table(
  columns: (1.58fr, 1.05fr, 0.42fr, 0.44fr, 1.25fr, 0.62fr, 0.60fr, 0.52fr),
  align: (left, left, right, right, left, right, right, center),
  inset: (x: 3.8pt, y: 2.5pt),
  text-size: 7.1pt,
  breakable: false,
  caption: [Live `gemcad_check_step` OpenCASCADE B-Rep + process DFM audit from `ra8-espresso-controller/mechanical/exports/step_audit_report.json` (#esp.step_passed/#esp.step_total PASS).],
  [STEP File (`exports/`)], [Process & Mat.], [Solids], [Ovlp], [Envelope (mm)], [Min Wall], [Ovhg], [Audit],
  ..esp.step_rows.map(r => (
    mono-sm[#soft-wrap(r.file)],
    text(size: 6.8pt)[#r.process_mat],
    [#r.solids],
    [#r.overlaps],
    mono-sm[#r.envelope_mm],
    [#r.min_wall_mm],
    [#r.overhang_pct],
    badge(r.status),
  )).flatten(),
)

== Safety-Critical BOM, Mechanical Hardware & Procurement Hold

#callout(title: "Procurement Hold — ra8-espresso-controller (purchasing_authorized: false)", kind: "hold")[
  Live schematics export *#mono[#esp.hv_bom.row_count] HV BOM rows (#mono[#esp.hv_bom.unique_mpns] unique MPNs)* and *#mono[#esp.ui_bom.row_count] UI BOM rows (#mono[#esp.ui_bom.unique_mpns] unique MPNs)* with zero blank fields and zero forbidden parts; `mechanical_bom.csv` tracks *#mono[#esp.mech_bom.line_items] line items (#mono[#esp.mech_bom.total_parts] hardware pieces)*. Physical caliper verification on the target Gaggia Classic E24 (`SIN035R`) rear cavity and top lip is mandatory before authorizing any prints or part orders. *`purchasing_authorized: false` remains enforced.*
]

#eng-table(
  columns: (0.82fr, 1.40fr, 1.02fr, 0.34fr, 1.48fr, 1.38fr),
  align: (left, left, left, right, left, left),
  inset: (x: 3.8pt, y: 2.3pt),
  text-size: 7.0pt,
  caption: [Complete locked safety-critical & primary active component registry from `ra8-espresso-controller/specs/bom_sourcing.json` (#esp.key_bom.len() entries, `purchasing_authorized: false`).],
  [Ref], [MPN], [Manufacturer], [Qty], [Subsystem], [Certification / Domain],
  ..esp.key_bom.map(c => (
    mono-sm[#soft-wrap(c.ref)],
    mono-sm[#soft-wrap(c.mpn)],
    text(size: 6.8pt)[#c.mfr],
    [#c.qty],
    text(size: 6.8pt)[#c.subsystem],
    text(size: 6.7pt)[#c.cert #if c.dnp [(DNP)]],
  )).flatten(),
)

// ============================================================================
// SECTION 4: PHASE CLOSURE STATUS & REPRODUCIBLE REGENERATION
// ============================================================================
#section-opener(
  4,
  "Program Closure & Reproducibility",
  "Phase B–E Sign-Off Matrix & Regeneration Pipeline",
  summary: [
    Live closure tracker automatically derived from repository ERC, DRC, SPICE, STEP, and render exports. Once Phases B–D resolve remaining board-level DRC warnings and export Phase C UI 3D renders, executing the single build script below regenerates this full publication-grade PDF in < 15 s with zero manual edits.
  ],
)

== Board-Level ERC, DRC & Hardware Audit Snapshot

#eng-table(
  columns: (1.18fr, 0.56fr, 0.66fr, 0.64fr, 0.64fr, 0.64fr, 0.80fr, 1.38fr),
  align: (left, center, center, center, center, center, center, center),
  inset: (x: 3.8pt, y: 2.5pt),
  text-size: 7.3pt,
  breakable: false,
  caption: [Live KiCad 10 ERC, DRC, BOM, SPICE, and STEP DFM audit counts across all three PCBs.],
  [Board / Assembly], [Sheets], [ERC E/W], [DRC Err], [Unconn], [Parity], [DRC Warn], [BOM · SPICE · STEP],
  [DAP Main (`16L`)],
  [#dap.erc.sheets],
  [#dap.erc.errors / #dap.erc.warnings],
  [#dap.drc.errors],
  [#dap.drc.unconnected],
  [#dap.drc.real_parity],
  [#dap.drc.warnings],
  [#dap.bom_csv.row_count rows · #dap.sim_passed/#dap.sim_total · #dap.step_passed/#dap.step_total],
  [Espresso HV (`2L`)],
  [#esp.hv_erc.sheets],
  [#esp.hv_erc.errors / #esp.hv_erc.warnings],
  [#esp.hv_drc.errors],
  [#esp.hv_drc.unconnected],
  [#esp.hv_drc.real_parity],
  [#esp.hv_drc.warnings],
  [#esp.hv_bom.row_count rows · #esp.sim_passed/#esp.sim_total · #esp.step_passed/#esp.step_total],
  [Espresso UI (`4L`)],
  [#esp.ui_erc.sheets],
  [#esp.ui_erc.errors / #esp.ui_erc.warnings],
  [#if esp.ui_drc.present [#esp.ui_drc.errors] else [—]],
  [#if esp.ui_drc.present [#esp.ui_drc.unconnected] else [—]],
  [#if esp.ui_drc.present [#esp.ui_drc.real_parity] else [—]],
  [#if esp.ui_drc.present [#esp.ui_drc.warnings] else [Phase C]],
  [#esp.ui_bom.row_count rows · shared · shared],
)

== Live Program Phase Closure Matrix

#eng-table(
  columns: (1.50fr, 2.35fr, 1.75fr, 0.85fr),
  align: (left, left, left, center),
  inset: (x: 3.8pt, y: 2.5pt),
  text-size: 7.2pt,
  breakable: false,
  caption: [Live multi-phase verification and sign-off status (auto-flips to PASS as Phases B–D land 0-issue exports).],
  [Program Phase], [Engineering Deliverable & Exit Criteria], [Live Auto-Loaded Telemetry], [Status],
  ..data.phase_closure.map(p => (
    strong(text(size: 7.4pt)[#p.phase]),
    text(size: 7.2pt)[#p.scope],
    mono-sm[#soft-wrap(p.live_state)],
    badge(p.status),
  )).flatten(),
)

== Deterministic < 15 s Phase E Report Regeneration

The portfolio pipeline owns strictly #mono[docs/portfolio/] and reads all project telemetry read-only:

```powershell
# Full live build (runs all 11 CI scripts in parallel + aggregates JSON/CSV/STEP/DRC + compiles Typst PDF in < 15 s)
C:\Users\sikar\AppData\Local\Programs\Python\Python312\python.exe docs/portfolio/build_portfolio_report.py

# Fast layout preview (< 2 s, reuses cached CI matrix in portfolio_data.json)
C:\Users\sikar\AppData\Local\Programs\Python\Python312\python.exe docs/portfolio/build_portfolio_report.py --skip-ci -o preview.pdf
```

#eng-table(
  columns: (2.05fr, 2.35fr, 2.10fr),
  breakable: false,
  caption: [Modular files owned by the portfolio report pipeline (`docs/portfolio/`).],
  [File Path], [Role], [Dynamic Data Sources Consumed],
  [#mono-sm[#soft-wrap("docs/portfolio/build_portfolio_report.py")]],
  [Parallel CI runner, live JSON/CSV/ERC/DRC/SPICE/STEP aggregator, render auto-discovery, and Typst CLI driver],
  [`specs/*.json`, `exports/*_{erc,drc}.json`, `exports/*_bom.csv`, `sim/out/results.json`, `mechanical/exports/*.json`],
  [#mono-sm[#soft-wrap("docs/portfolio/portfolio_template.typ")]],
  [Print-safe IEEE/MIT Press Typst 0.15+ design system (booktabs tables, KPI cards, semantic badges, figure grids)],
  [Shared typography matching `docs/pcb_placement_plan/template.typ` (`New Computer Modern` + `DejaVu Sans Mono`)],
  [#mono-sm[#soft-wrap("docs/portfolio/RA8_Hardware_Portfolio_Design_Report.typ")]],
  [Data-driven master Typst report rendering both flagship projects with zero hardcoded mutable counts],
  [Consumes `docs/portfolio/portfolio_data.json` + live PNG renders via `--root <repo_root>`],
)
