// ============================================================================
// RA8 Dual-Domain E-Reader & Audiophile DAP (Rev 1.1)
// Chip-by-Chip Hardware Verification Manual — Master Build Driver
// Compile: typst compile --root . docs/chip_verification_manual/main.typ \
//            docs/ereader_rev1_chip_verification_manual.pdf
// ============================================================================

#import "template.typ": (
  col-navy, col-slate, col-muted, col-rule, col-bg,
  project-doc, eng_table, verdict_badge,
)

#show: project-doc.with(
  title: "RA8 Dual-Domain E-Reader & Audiophile DAP",
  subtitle: "Chip-by-Chip Hardware Verification Manual",
  rev: "Rev 1.1",
  author: "bsikar <bsikar@tuta.io>",
)

// ============================================================================
// COVER PAGE
// ============================================================================
#page(header: none, footer: none)[
  #v(0.50in)
  #line(length: 100%, stroke: 2.0pt + col-navy)
  #v(14pt)

  #text(size: 9.2pt, weight: "bold", fill: col-slate, tracking: 0.12em)[
    CHIP-BY-CHIP HARDWARE VERIFICATION MANUAL · REVISION 1.1
  ]
  #v(8pt)

  #text(size: 23.5pt, weight: "bold", fill: col-navy)[
    RA8 Dual-Domain E-Reader &\
    Audiophile Digital Audio Player
  ]
  #v(8pt)

  #text(size: 12.0pt, fill: col-slate, style: "italic")[
    Pin-Level Netlist Provenance, Datasheet Compliance, Mathematical Margin Proofs,\
    Bench Testability & 8-Layer PCB DFM Verification Across Sheets P01–P23
  ]
  #v(14pt)
  #line(length: 100%, stroke: 0.75pt + col-rule)

  #v(0.30in)

  #block(
    width: 100%,
    fill: col-bg,
    stroke: (left: 2pt + col-slate),
    inset: (left: 13pt, right: 13pt, top: 11pt, bottom: 11pt),
    {
      set text(size: 9.4pt, fill: col-navy)
      [
        *Abstract.* This verification manual provides a complete, chip-by-chip electrical and
        physical design audit of the RA8 Revision 1.1 Dual-Domain E-Reader and Balanced
        Audiophile Digital Audio Player (`ereader_rev1`). Spanning all 23 hierarchical KiCad 10
        schematic sheets (`P01` through `P23`), every active IC, wireless/camera module,
        mechanical relay, precision oscillator, and board-edge interface connector is verified
        against its live XML netlist, official vendor datasheet specifications, first-principles
        analytical derivations, Ngspice transient/AC benches, bench test-point accessibility,
        and `JLC08161H-3313` 8-layer ENIG POFV PCB fabrication margins.
      ]
    },
  )

  #v(0.28in)

  #eng_table(
    columns: (28%, 72%),
    align: (left, left),
    [*Document Attribute*], [*Specification*],
    [Platform Designation], [RA8 Hardware Revision 1.1 (`ereader_rev1`)],
    [Schematic Hierarchy], [23 Hierarchical KiCad 10 Sheets (`P01`–`P23`, `1,330` Netlist Comps / `1,147` BOM / `173` TPs)],
    [Verification Scope], [100% Active ICs, RF/Camera Modules, Relays, Oscillators & Key Connectors (`25` Custom / `98` Unique FPs)],
    [PCB Stackup & DFM Rules], [8-Layer `1.60 mm` `JLC08161H-3313` ENIG POFV (`0.09/0.10 mm` T/S, `0.40 mm` `EPD_HV`)],
    [Primary Compute & Audio], [Renesas `RA8P1` (`1 GHz` M85/M33/NPU) · `XU316` · `ES9039Q2M` · `OPA1612/1622/1656` + `8× BUF634AIDDAR`],
    [Author & Maintainer], [`bsikar <bsikar@tuta.io>`],
    [Release Status], [Revision 1.1 — Pre-Fabrication Engineering Sign-Off (`0` ERC, `0/391` Audit, `7/7` Checks, `14/14` SPICE)],
  )

  #v(1fr)
  #line(length: 100%, stroke: 0.6pt + col-rule)
  #v(6pt)
  #grid(
    columns: (1fr, auto),
    align: (left, right),
    text(size: 8.3pt, fill: col-muted)[Open-Source Hardware Verification Reference · Rev 1.1],
    text(size: 8.3pt, fill: col-muted)[Typeset in New Computer Modern · IEEE Monograph Standard],
  )
]

// ============================================================================
// FRONT MATTER: CHAPTER COVERAGE MATRIX
// ============================================================================
#heading(level: 1, numbering: none, outlined: false)[Manual Organization & Chapter Coverage]
#v(0.2em)

#eng_table(
  columns: (0.52fr, 1.55fr, 0.85fr, 2.08fr),
  align: (center, left, center, left),
  text-size: 7.9pt,
  caption: [Ten-chapter verification structure mapping all 23 schematic sheets to active silicon audits.],
  [*Ch.*], [*Chapter Title*], [*Sheets*], [*Primary Silicon & Audit Scope*],
  [`0`], [System Architecture, Power Tree & Methodology], [`P01`], [Dual-domain architecture, 5-rail power tree, signal highways, 5-bus I2C, 6-pillar rubric],
  [`1`], [Host MCU Core, Clocks, Reset & Debug], [`P02–P05`], [`RA8P1` (`U1`), `LT3042` (`U23`), `TPS389001` (`U2`), `Y1/Y2`, `J1` SWD],
  [`2`], [External Memory & Removable Storage], [`P06–P08`], [`IS42S16320F-6BLI` SDRAM, `IS25LX512M-JHLE` Octal NOR, `DM3AT` microSD + `TPS22950`/`TMUX1511`],
  [`3`], [Dual USB-C PD 3.1, Wet-Port, OTG & Crossbar], [`P09, P23`], [`J200/J200B`, `2× TPS25751S`, `2× TMUXHS221FRSWR`, `CAT24C512`, `TPD6S300A`, `USB2512B`, `TS3USB221`, `2× TPS2553`],
  [`4`], [2S LiPo Protection, Charger, Main Rails & UVLO], [`P10–P12`], [`S-8252AAG`, `BQ29209`, `MAX17261`, `BQ25798`, `TPS7A1633`, `TPS62933`, `TPS629210`, `LM66100`, `LTC2954-1`, `TPS3700`],
  [`5`], [Direct-Drive E-Ink EPD, Touch & Frontlight], [`P13–P14`], [`TPS651851`, `PCA9306`, `SN74AXC8T245/1T45`, `3× TPS22950` (`U323`, `U302/303`), `2× TPS61165`, `J300–J302`],
  [`6`], [Wi-Fi 6 Radio, CSI-2 Camera, Controls & Sensors], [`P15–P18`], [`ESP32-C6-WROOM-1`, `TPS22964C`, `TMUX1511`, `TXU0304`, `IMX708`/`J304`, `TPS7A2033`, `TPS61052`, `LIS2DTW12`, `OPT4001`, `DRV5032`, `EVQP7A01P`],
  [`7`], [Digital Audio Front-End, Clocks & BT Sink], [`P19`], [`XU316-1024-QF60B`, `W25Q64JV`, `TPS62825`, `TPS22950`, `PCA9306`, `FSC-BT1058`, `SN74CB3Q3253`, `Y400–Y402`],
  [`8`], [Reference DAC, Quiet Rails & Balanced I/V–LPF], [`P20`], [`ES9039Q2M`, `2× OPA1612`, `TPS629210`, `TPS63700`, `LT3045`, `LT3094`, `LT3042`],
  [`9`], [Dual-Mode IEM & Desktop Balanced Headphone Amps], [`P21`], [`LT8582` (`XGL4030-682MEC`, `B340A-13-F`), `2× OPA1622`, `2× OPA1656`, `8× BUF634AIDDAR`, `SN74LVC1G97`],
  [`10`], [Output Guards, Relays, Jacks, ADC & Appendices], [`P22` + All], [`6× G6K-2F-Y`, `4× AQY212GSX`, `LM339BPWR`, `INA180A2/LM393`, `TMP1075`, `TLV320ADC5120`, `U459`, `MK400`, `J401/J402` + Global DFM/I2C/TP Appendices],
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
// CHAPTERS 0 THROUGH 10
// ============================================================================
#include "ch00_overview.typ"
#include "ch01_mcu.typ"
#include "ch02_memory_storage.typ"
#include "ch03_usbc_pd_crossbar.typ"
#include "ch04_battery_power.typ"
#include "ch05_display_touch_fl.typ"
#include "ch06_radio_camera_sensors.typ"
#include "ch07_audio_digital.typ"
#include "ch08_audio_dac_iv.typ"
#include "ch09_audio_headphone_amps.typ"
#include "ch10_guard_and_appendices.typ"
