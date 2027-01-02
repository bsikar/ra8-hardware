// ============================================================================
// RA8D2 Espresso Controller (Rev 2.0) — Gaggia Classic E24 (SIN035R)
// Datasheet-Backed PCB Placement & Floorplan Guide — Master Build Driver
// Compile:
//   typst compile --root ra8-espresso-controller \
//     ra8-espresso-controller/docs/pcb_placement_plan/main.typ \
//     ra8-espresso-controller/docs/espresso_rev2_pcb_placement_guide.pdf
// ============================================================================

#import "template.typ": (
  col-navy, col-slate, col-muted, col-rule, col-bg,
  project-doc, eng_table, verdict_badge,
)

#show: project-doc.with(
  title: "RA8D2 Espresso Controller (Gaggia Classic E24)",
  subtitle: "Datasheet-Backed PCB Placement & Floorplan Guide",
  rev: "Rev 2.0",
  author: "bsikar <bsikar@tuta.io>",
)

// ============================================================================
// COVER PAGE (keeps cover + full TOC cleanly on Page 1)
// ============================================================================
#page(header: none, footer: none)[
  #v(0.20in)
  #line(length: 100%, stroke: 2.0pt + col-navy)
  #v(10pt)

  #text(size: 8.8pt, weight: "bold", fill: col-slate, tracking: 0.12em)[
    DATASHEET-BACKED PCB PLACEMENT & FLOORPLAN GUIDE · REVISION 2.0
  ]
  #v(6pt)

  #text(size: 21.5pt, weight: "bold", fill: col-navy)[
    RA8D2 Espresso Controller —\
    PCB Placement & Floorplan Guide
  ]
  #v(6pt)

  #text(size: 10.8pt, fill: col-slate, style: "italic")[
    Dual-Board Architecture: 2-Layer 2 oz Cu HV Mains Board (`130 × 68 mm`, Hammond `1591DBK`)\
    & 4-Layer SELV UI Display Carrier (`105 × 70 mm`, `RA8D2` BGA-289 + `ESP32-C6` + `ER-TFT070-6`)
  ]
  #v(10pt)
  #line(length: 100%, stroke: 0.75pt + col-rule)
  #v(0.16in)

  #block(
    width: 100%,
    fill: col-bg,
    stroke: (left: 2pt + col-slate),
    inset: (left: 12pt, right: 12pt, top: 9pt, bottom: 9pt),
    {
      set text(size: 8.9pt, fill: col-navy)
      [
        *Abstract.* This document defines the authoritative physical floorplan, IEC 60335-2-15
        PD3 mains-isolation barrier, datasheet-backed component placement, and manual routing
        rules for both Rev 2.0 PCBs of the Gaggia Classic E24 (`SIN035R`) espresso controller:
        the *HV Mains & Sensor Board* (`espresso_hv.kicad_pcb`, `93` netlist parts: `92` on-board
        plus `1` off-board chassis SSR, `0` ERC errors/warnings) and the *UI & Display Carrier*
        (`espresso_ui_rev1.kicad_pcb`, `136` netlist parts, `0` ERC errors/warnings). Every
        coordinate is anchored to the verified Phase 2 mechanical CAD (`mechanical/build_enclosure.py`,
        `9/9` STEP checks pass, `443.64 mm` installed height `< 457.2 mm` US cabinet limit) and
        KiCad 10 `.kicad_mod` courtyard dimensions with zero overlap. All PCB layout and routing
        are executed manually in live KiCad 10 GUI — no autorouter and no script-generated `.kicad_pcb`.
      ]
    },
  )

  #v(0.14in)

  #eng_table(
    columns: (28%, 72%),
    inset: (x: 5pt, y: 3.4pt),
    text-size: 8.0pt,
    caption: "Document Control & Verified Baseline (Commit 32bae1e)",
    [Baseline Commit], [`32bae1e` (`origin/main`, Phase 2 CAD + Schematics + SPICE + CI gates)],
    [Issues / Targets], [`RA8FW-2088` (Specs/Safety), `RA8FW-2089` (HV), `RA8FW-2090` (UI), `RA8FW-2091` (CAD)],
    [Target Machine], [Gaggia Classic E24 (`SIN035R`), `120 VAC / 60 Hz / 1350 W`],
    [Procurement Status], [`purchasing_authorized: false` (held until PCB DRC & sample checks pass)],
    [Routing Method], [100% manual interactive routing in live KiCad 10 GUI (zero autorouter)],
    [Verification Status], [HV `0/0` ERC, UI `0/0` ERC, `5/5` `ngspice-47` PASS, `8/8` CI PASS, `9/9` STEP PASS],
  )

  #v(0.10in)
  #set text(size: 8.8pt)
  #outline(title: "Table of Contents", depth: 2, indent: 1.0em)
]

// Chapters
#include "ch00_overview_envelopes.typ"
#include "ch01_hv_mains_isolation_and_floorplan.typ"
#include "ch02_ui_carrier_floorplan.typ"
#include "ch03_routing_rules_and_drift_checklist.typ"
