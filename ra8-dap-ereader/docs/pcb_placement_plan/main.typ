// ============================================================================
// RA8 Dual-Domain E-Reader & Digital Audio Player (Rev 1.0)
// Datasheet-Backed PCB Placement & Floorplan Guide — Master Build Driver
// Compile: typst compile --root . docs/pcb_placement_plan/main.typ \
//            docs/ra8-dap-ereader_rev1_pcb_placement_guide.pdf
// ============================================================================

#import "template.typ": (
  col-navy, col-slate, col-muted, col-rule, col-bg,
  project-doc, eng_table, verdict_badge,
)

#show: project-doc.with(
  title: "RA8 Dual-Domain E-Reader & Digital Audio Player",
  subtitle: "Datasheet-Backed PCB Placement & Floorplan Guide",
  rev: "Rev 1.0",
  author: "bsikar <bsikar@tuta.io>",
)

// ============================================================================
// COVER PAGE
// ============================================================================
#page(header: none, footer: none)[
  #v(0.45in)
  #line(length: 100%, stroke: 2.0pt + col-navy)
  #v(14pt)

  #text(size: 9.2pt, weight: "bold", fill: col-slate, tracking: 0.12em)[
    DATASHEET-BACKED PCB PLACEMENT & FLOORPLAN GUIDE · REVISION 1.0
  ]
  #v(8pt)

  #text(size: 23.0pt, weight: "bold", fill: col-navy)[
    RA8 Rev 1.0 — Datasheet-Backed\
    PCB Placement & Floorplan Guide
  ]
  #v(8pt)

  #text(size: 11.8pt, fill: col-slate, style: "italic")[
    8-Layer `JLC08161H-3313` ENIG POFV Stackup, Enclosure V2.5 Mechanical Envelope,\
    Vendor Layout Compliance, Non-GND Thermal Pad Isolation & Anti-Drift Verification
  ]
  #v(14pt)
  #line(length: 100%, stroke: 0.75pt + col-rule)

  #v(0.28in)

  #block(
    width: 100%,
    fill: col-bg,
    stroke: (left: 2pt + col-slate),
    inset: (left: 13pt, right: 13pt, top: 11pt, bottom: 11pt),
    {
      set text(size: 9.3pt, fill: col-navy)
      [
        *Abstract.* This engineering monograph establishes the authoritative physical floorplan and
        component placement specification for the RA8 Revision 1.0 Dual-Domain E-Reader and Balanced
        Digital Audio Player (`ereader_rev1`). Anchored to the verified 23-sheet KiCad 10
        netlist (`1,330` components, `996` nets, `98` unique footprints, `0` ERC violations) and
        locked Enclosure V2.5 mechanical constraints (`47` datum-locked items), every subsystem
        across Zones `0`–`6` is placed from official semiconductor datasheet layout rules, rendered
        with 240-DPI vendor layout excerpts, and verified with `0` courtyard overlaps, `0` cross-side
        THT/NPTH/via hits, `0` cross-side POFV thermal-EP `B.Cu` hits (`22` EP ICs), `0` RF antenna
        keepout violations, `0` display-side height violations (`B.Cu <= 1.1 mm`; `U322` `1.12 mm`
        outboard of display), `34/34` proximity checks passing, and `173/173` bench test points
        exposed on `F.Cu`. All `7` legacy autorouter scripts have been permanently removed;
        subsequent copper routing is strictly manual in KiCad PCB Editor.
      ]
    },
  )

  #v(0.24in)

  #eng_table(
    columns: (28%, 72%),
    align: (left, left),
    [*Document Attribute*], [*Specification*],
    [Platform Designation], [RA8 Hardware Revision 1.0 (`ra8-dap-ereader_rev1`)],
    [Board Outline & Stackup], [`112.0 × 154.0 × 1.60 mm` (`R2.0 mm` corners), 8-Layer `JLC08161H-3313` ENIG POFV],
    [Component Population], [`1,330 / 1,330` Placed (`F.Cu = 995`, `B.Cu = 335`, `173/173` TPs on `F.Cu`, `0` Overlaps, `0` THT/POFV Hits)],
    [Courtyard Utilization], [`13,961.4 mm²` Total (`80.9%` of `17,248.0 mm²`; `F.Cu = 72.15%`, `B.Cu = 8.80%`)],
    [Critical Safety Registries], [`14` Non-GND Exposed Pad / Isolated-Return Parts · `2` All-8-Layer RF Keepouts · `0.40 mm` `EPD_HV`],
    [Height Envelopes], [`B.Cu <= 1.1 mm` (Display) · `F.Cu <= 3.0 mm` (`4.22 mm` net V3.6 Battery Bay) · `<= 6.5 mm` (Rear Window)],
    [Routing Policy], [*NO-AUTOROUTER* (All `7` Legacy Scripts Deleted — Future Copper Routing Strictly Manual)],
    [Source Artifacts], [`placement_spec.json` (`v2.0.0`) · `mechanical_constraints.json` (`v2.7.0`) · `ereader_rev1.kicad_dru`],
    [Author & Maintainer], [`bsikar <bsikar@tuta.io>`],
  )

  #v(1fr)
  #line(length: 100%, stroke: 0.6pt + col-rule)
  #v(6pt)
  #grid(
    columns: (1fr, auto),
    align: (left, right),
    text(size: 8.3pt, fill: col-muted)[RA8 Hardware Physical Placement Reference · Rev 1.0],
    text(size: 8.3pt, fill: col-muted)[Typeset in New Computer Modern · IEEE Monograph Standard],
  )
]

// ============================================================================
// FRONT MATTER: CHAPTER COVERAGE MATRIX
// ============================================================================
#heading(level: 1, numbering: none, outlined: false)[Guide Organization & Zone Coverage Matrix]
#v(0.2em)

#eng_table(
  columns: (0.48fr, 1.65fr, 0.88fr, 0.72fr, 1.77fr),
  align: (center, left, center, center, left),
  text-size: 7.9pt,
  caption: [Seven-chapter physical placement architecture mapping all 23 schematic sheets and 1,330 components across Zones 0–6.],
  [*Ch.*], [*Chapter Title*], [*PCB Zone(s)*], [*Sheets*], [*Primary Placement Scope & Invariants*],
  [`0`], [8-Layer Stackup, Mechanical Envelope & Master Floorplan], [`Z0`–`Z6`], [`P01` + All], [`JLC08161H-3313` stackup, KiCad/STEP/CAD transforms, `47` locked items, height map, `14` Non-GND EPs, RF keepouts, No-Autorouter policy],
  [`1`], [Host MCU Core, Clocks, Memory & microSD Storage], [`Z3` (+ `Z2` SD)], [`P02–P08`], [`U1` `RA8P1` 289-BGA POFV + `B.Cu` `VCL` decoupling, `L1`/`C42`, `Y1`/`Y2`, `U2`, `J1`, `U100` SDRAM, `U101` Octal NOR, `J100` microSD + `ESD441`],
  [`2`], [Dual USB-C PD 3.1, 2S Battery Charger & Main Power], [`Z4`], [`P09–P12`, `P23`], [`J200/B`, `TVS2200`, `TMUXHS221F`, `TPD6S300A`, `TPS25751S`, `TS3USB221`, `USB2512B`, `BQ25798` HotRod, `BATT_MINUS` isolation, `MAX17261` Kelvin, main bucks & `TPS7A1633`],
  [`3`], [Display PMIC, Frontlight, RF Radios, Camera & Sensors], [`Z1`, `Z2`], [`P13–P18`], [`U300` `TPS651851` (`EP = VN`), `0.40 mm` `EPD_HV`, `FH34SRJ` FPCs, `TPS61165`, `ESP32-C6` & `FSC-BT1058` RF keepouts, `J304`/`IMX708`/`TPS61052`, `OPT4001`/`DRV5032`/`EVQP7A01P`],
  [`4`], [Digital Audio Front-End, Reference DAC & Quiet Rails], [`Z5`], [`P19–P20`], [`XU316`, `W25Q64JV`, `Y401/Y402` clocks, `TPS62825`, Quiet Analog Bay divider, `U418`/`U419` north-edge EMI separation, `ES9039Q2M` star-GND, `U421` `LT3094` (`EP = -5V5`), `OPA1612` I/V–LPF],
  [`5`], [Headphone Power, Composite Amps, Guard Relays & Jacks], [`Z6`], [`P21–P22`], [`OPA1622` (`EP = -5V0`), `OPA1656`, `8× BUF634AIDDAR` (`EP = -12V0`, `13×` POFV vias, `C525–C532` rail-matched `<= 5.45 mm`), `LT8582`, `6× G6K-2F-Y` (`10.00 mm` showcase pitch), `INA180` Kelvin, `J401/J402`, passive moisture ADC],
  [`6`], [Quantitative Placement Verification & Anti-Drift Checklist], [`All`], [`All`], [`1,330/1,330` V2.1 summary telemetry, complete `34/34` proximity/separation verification matrix, anti-drift locks, and Step 5/6 measured KiCad DRC gate table],
)

// ============================================================================
// TABLE OF CONTENTS, LIST OF FIGURES, LIST OF TABLES
// ============================================================================
#pagebreak()
#outline(title: [Contents], depth: 2, indent: 1.3em)

#pagebreak()
#outline(title: [List of Figures], target: figure.where(kind: image))
#v(1.1em)
#outline(title: [List of Tables], target: figure.where(kind: table))

// ============================================================================
// CHAPTERS 0 THROUGH 6
// ============================================================================
#include "ch00_stackup_floorplan.typ"
#include "ch01_mcu_memory.typ"
#include "ch02_usbc_power_battery.typ"
#include "ch03_display_camera_rf_periph.typ"
#include "ch04_audio_digital_dac.typ"
#include "ch05_audio_hp_power_guard_jacks.typ"
#include "ch06_drift_audit_checklist.typ"
