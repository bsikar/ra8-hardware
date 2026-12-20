#import "template.typ": (
  chapter_header,
  eng_table,
  verdict_badge,
  col-navy,
  col-slate,
  col-muted,
  col-rule,
  col-bg,
  col-warn-bg,
  col-warn-bd,
  col-warn-fg,
  col-info-bg,
  col-info-bd,
  col-info-fg,
  col-fail-bg,
  col-fail-bd,
  col-fail-fg,
)

// Local chapter callout & figure frame helpers built strictly on template color tokens
#let _ch1-callout(kind: "info", title: "Engineering Note", body) = {
  let (bg, bd, fg) = if kind == "fail" or kind == "crit" {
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
    inset: (left: 9pt, right: 9pt, top: 6.5pt, bottom: 6.5pt),
    radius: (right: 2pt),
    {
      block(below: 0.3em, sticky: true, text(size: 8.3pt, weight: "bold", fill: fg)[#title])
      set text(size: 8.7pt, fill: col-navy)
      set par(leading: 0.54em)
      body
    },
  )
}

#let _ch1-fig(src, cap, tag: "DATASHEET LAYOUT REFERENCE", max-h: 2.75in) = {
  figure(
    kind: image,
    caption: cap,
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
          inset: (x: 7pt, y: 3pt),
          align(left, text(size: 7.0pt, weight: "bold", fill: col-slate, tracking: 0.06em)[#tag]),
        )
        block(
          width: 100%,
          inset: 4pt,
          align(center + horizon, image(src, width: 100%, height: max-h, fit: "contain")),
        )
      },
    ),
  )
}

#let _ch1-pair(src1, tag1, sub1, src2, tag2, sub2, cap, max-h: 2.35in) = {
  let card(src, tag, sub) = block(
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
            inset: (x: 6pt, y: 2.8pt),
            align(left, text(size: 6.8pt, weight: "bold", fill: col-slate, tracking: 0.05em)[#tag]),
          )
          block(
            width: 100%,
            inset: 4pt,
            align(center + horizon, image(src, width: 100%, height: max-h, fit: "contain")),
          )
        },
      )
      v(2pt)
      align(center, text(size: 7.8pt, fill: col-muted, style: "italic")[#sub])
    },
  )
  figure(
    kind: image,
    caption: cap,
    grid(
      columns: (1fr, 1fr),
      column-gutter: 8pt,
      align: top,
      card(src1, tag1, sub1),
      card(src2, tag2, sub2),
    ),
  )
}

#chapter_header(
  1,
  "Zone 3 — Host MCU, Core Buck, High-Speed Memory & microSD Storage",
  sheets: "P02–P08 (MCU Core, Supply, Clocks/Debug, Interfaces, SDRAM, Octal NOR, microSD) · Zones Z3_MCU_MEM & Z2_LEFT_IO",
  summary: [
    Datasheet-backed PCB placement, land-pattern hygiene, mandatory `B.Cu` POFV backside `VCL0..11` decoupling, and high-speed bus topology for the RA8 Revision 1.1 digital compute core (`U1` `RA8P1` 289-BGA, `L1`/`C9`/`C42`, `Y1`/`Y2`, `U2`, `U23`, `J1`, `U100` `IS42S16320F-6BLI` SDRAM + `R43`, `U101` `IS25LX512M-JHLE` Octal NOR + `R139`/`R163`) and the West-edge microSD powered-off isolation chain (`J100`, `U102–U107`, `D100–D106`). All coordinates and clearances are taken verbatim from `placement_spec.json` (`1,330/1,330` placed, `0` overlaps) on the `112.0 × 154.0 × 1.6 mm` JLCPCB `JLC08161H-3313` 8-layer ENIG POFV stackup.
  ],
) <ch01-mcu-mem>

== Zone 3 Floorplan, Coordinate Anchor Table & Proximity Audit

Zone 3 (`Z3_MCU_MEM`) contains `125` components (`67` on `F.Cu`, `58` on `B.Cu`) spanning `X ∈ [28.50, 77.00] mm`, `Y ∈ [40.00, 87.00] mm` (KiCad origin `(0,0)` top-left, `+X` right/East, `+Y` down/South). The host MCU `U1` sits at the mechanical center of the compute bay (`49.00, 74.00 mm`, `F.Cu`), flanked symmetrically on the West by `U101` Octal NOR flash (`33.50, 70.00 mm`) and on the East by `U100` 64 MiB SDRAM (`71.50, 72.50 mm`), with its core buck inductor `L1` and bulk capacitors directly North (`Y = 52.50–64.50 mm`), crystals `Y1`/`Y2` and reset supervisor `U2` immediately South (`Y = 84.50 mm`), and the shrouded SWD debug header `J1` plus THT service jumpers `TP1`/`TP2` in the accessible northern bay (`Y = 40.00–45.00 mm`, completely outside the V3.6 `Y ∈ [55, 107] mm` battery envelope). Because `B.Cu` faces the `VD1405-FOH` E-Ink panel (`B_Cu_display_side_max_mm = 1.1 mm`), every backside component beneath `U1` and `U101` is restricted strictly to low-profile `0603`/`0402` MLCCs and resistors (`0` cross-side THT/via overlaps).

#_ch1-fig(
  "assets/diagrams/zone3_mcu_mem.png",
  [Zone 3 (`Z3_MCU_MEM`) PCB placement floorplan showing `U1` (`RA8P1` 289-BGA), `L1`/`C9`/`C42` core buck & USBHS bulk cluster, `Y1`/`Y2` crystals, `U2` reset supervisor, `U23` MIPI LDO, `J1` Minitek SWD header, `U100` SDRAM (`R43`), `U101` Octal NOR (`R139`/`R163`), and the adjacent West-edge microSD chain (`J100`, `U102–U107`, `D100–D106`).],
  tag: "ZONE 3 FLOORPLAN DIAGRAM (PLACEMENT_SPEC.JSON)",
  max-h: 3.15in,
) <fig-ch01-zone3>

#eng_table(
  columns: (0.68fr, 1.32fr, 0.85fr, 0.42fr, 0.38fr, 1.55fr),
  align: (left, left, right, right, center, left),
  text-size: 7.4pt,
  inset: (x: 4.0pt, y: 3.0pt),
  caption: [Locked and primary component coordinates for Zone 3 (`Z3_MCU_MEM`) and the microSD chain (`Z2_LEFT_IO`) from `placement_spec.json`.],
  [*Ref*], [*MPN / Function*], [*X, Y (mm)*], [*Rot*], [*Side*], [*Zone / Subcircuit & Lock Status*],
  [`U1`], [`R7KA8P1KFLCAC#UC0` (289-BGA)], [`49.00, 74.00`], [`0°`], [`F`], [`Z3_MCU_MEM` · `ra8p1_mcu` (locked)],
  [`L1`], [`SPM5020T-2R2M-LR` (`2.2 µH`)], [`47.50, 62.20`], [`0°`], [`F`], [`Z3_MCU_MEM` · `ra8p1_dcdc` (locked)],
  [`C9`], [`47 µF 10 V X7R 1210` (`MCU_VCORE`)], [`47.50, 57.50`], [`0°`], [`F`], [`Z3_MCU_MEM` · `ra8p1_dcdc`],
  [`C3`], [`22 µF 16 V` (`VCC_DCDC`)], [`42.50, 64.50`], [`90°`], [`F`], [`Z3_MCU_MEM` · `sheet_cluster`],
  [`C42`], [`47 µF 10 V` (`+3V3_MCU` bulk)], [`47.00, 52.50`], [`0°`], [`F`], [`Z3_MCU_MEM` · `ra8p1_dcdc` (locked, clear of `Y ≥ 55`)],
  [`U23`], [`LT3042IMSE#PBF` (`1.80 V` MIPI LDO)], [`58.00, 75.50`], [`90°`], [`F`], [`Z3_MCU_MEM` · `ra8p1_mcu`],
  [`Y1`], [`XRCGB24M000F3M19R0` (`24 MHz`)], [`49.50, 84.50`], [`0°`], [`F`], [`Z3_MCU_MEM` · `mcu_clocks` (`C35/36, R7` on `F`)],
  [`Y2`], [`ABS07-LR-32.768KHZ-6-1-T`], [`56.50, 84.50`], [`90°`], [`F`], [`Z3_MCU_MEM` · `mcu_clocks` (`C37/38, R8` on `F`)],
  [`U2`], [`TPS389001DSET` (`+3V3_MCU` sup.)], [`41.50, 84.50`], [`0°`], [`F`], [`Z3_MCU_MEM` · `mcu_reset` (`C44` `3.50 mm`)],
  [`J1`], [`20021221-00010C4LF` (10-pin SWD)], [`59.00, 41.00`], [`0°`], [`F`], [`Z3_MCU_MEM` · `swd_header` (locked)],
  [`TP1 / TP2`], [`RESET / BOOT` THT service pads], [`68.00, 40.00 / 45.00`], [`0°`], [`F`], [`Z3_MCU_MEM` · `swd_header` (outside bay)],
  [`U100`], [`IS42S16320F-6BLI` (64 MiB SDRAM)], [`71.50, 72.50`], [`0°`], [`F`], [`Z3_MCU_MEM` · `sdram` (locked)],
  [`R43`], [`22 Ω 1%` (`SDCLK` source damp.)], [`58.00, 70.50`], [`90°`], [`F`], [`Z3_MCU_MEM` · `sdram`],
  [`U101`], [`IS25LX512M-JHLE` (64 MiB Octal NOR)], [`33.50, 70.00`], [`0°`], [`F`], [`Z3_MCU_MEM` · `octal_nor` (locked)],
  [`R139`], [`30.0 Ω 0.1%` (`NOR_DS` series)], [`38.80, 68.50`], [`90°`], [`F`], [`Z3_MCU_MEM` · `octal_nor` (east side toward `U1`)],
  [`R163`], [`10 kΩ 1%` (`OM_0_DQS` PD)], [`38.80, 72.00`], [`90°`], [`F`], [`Z3_MCU_MEM` · `octal_nor` (east side toward `U1`)],
  [`J100`], [`DM3AT-SF-PEJM5` (microSD slot)], [`10.50, 58.00`], [`-90°`], [`F`], [`Z2_LEFT_IO` · `microsd` (locked)],
  [`U102`], [`TPS22950CDDCR` (`+3V3_SD` switch)], [`22.50, 50.50`], [`0°`], [`F`], [`Z2_LEFT_IO` · `microsd_pwr`],
  [`U103`], [`TPS3808G30DBVR` (`+3V3_SD` sup.)], [`22.50, 55.50`], [`0°`], [`F`], [`Z2_LEFT_IO` · `microsd_pwr`],
  [`U104/105`], [`SN74LVC1G97DBVR` (AND gates)], [`22.50, 60.50 / 65.50`], [`0°`], [`F`], [`Z2_LEFT_IO` · `microsd_pwr`],
  [`U106/107`], [`TMUX1511RSVR` (SDIO isolators)], [`14.50, 70.00 / 21.50, 71.00`], [`0°`], [`F`], [`Z2_LEFT_IO` · `microsd_mux`],
  [`D100–D106`], [`ESD441DPYR` (7× `±30 kV` TVS)], [`10.50–21.00, 46.50–72.00`], [`0°/90°`], [`F`], [`Z2_LEFT_IO` · `microsd` (inline at `J100`)],
) <tab-ch01-coords>

#eng_table(
  columns: (1.70fr, 0.72fr, 0.72fr, 1.30fr, 0.56fr),
  align: (left, right, right, left, center),
  text-size: 7.5pt,
  inset: (x: 4.0pt, y: 3.0pt),
  caption: [Quantitative proximity verification for Zone 3 MCU & memory pairs from V2 `placement_spec.json` (`proximity_checks`).],
  [*Placement Proximity Check*], [*Limit*], [*Actual*], [*Datasheet Citation*], [*Status*],
  [`L1` (`2.2 µH` core) to `U1` (`RA8P1 VLO`)], [`≤ 13.0 mm`], [`11.89 mm`], [`RA8P1 PLBG0289JA-A p. 45`], [#verdict_badge("PASS")],
  [`Y1` (`24 MHz`) to `U1` (`RA8P1`)], [`≤ 12.0 mm`], [`10.51 mm`], [`RA8P1 crystal routing`], [#verdict_badge("PASS")],
  [`Y2` (`32.768 kHz`) to `U1` (`RA8P1`)], [`≤ 15.0 mm`], [`12.90 mm`], [`ABS07-LR p. 3`], [#verdict_badge("PASS")],
  [`C35`/`R7` max dist to `Y1` (`F.Cu`)], [`≤ 4.0 mm`], [`3.55 mm`], [`RA8P1 crystal loop`], [#verdict_badge("PASS")],
  [`C37`/`R8` max dist to `Y2` (`F.Cu`)], [`≤ 4.0 mm`], [`3.95 mm`], [`ABS07-LR crystal loop`], [#verdict_badge("PASS")],
  [`U100` (SDRAM) to `U1` (`RA8P1`)], [`≤ 25.0 mm`], [`22.55 mm`], [`RA8P1 §2.3.6`], [#verdict_badge("PASS")],
  [`U101` (Octal NOR) to `U1` (`RA8P1`)], [`≤ 25.0 mm`], [`16.01 mm`], [`IS25LX512M Rev.0C`], [#verdict_badge("PASS")],
  [`R139`/`R163` east-side to `U101`], [`≤ 6.5 mm`], [`5.66 mm`], [`RA8P1 Table 2.65 Note 1`], [#verdict_badge("PASS")],
  [`R43` (`22 Ω SDCLK`) to `U1` (`RA8P1`)], [`≤ 10.5 mm`], [`9.66 mm`], [`RA8P1 §2.3.6`], [#verdict_badge("PASS")],
) <tab-ch01-prox>

#_ch1-callout(
  kind: "info",
  title: "BOM Reconciliation & Local Datasheet Disclosure",
  [
    In strict compliance with RA8 Rev 1.1 BOM locks (`docs/chip_verification_manual/ch02_memory_storage.typ`), `U100` is ISSI `IS42S16320F-6BLI` (64 MiB 54-TFBGA SDRAM, not `W9825G6KH`) and `U101` is ISSI `IS25LX512M-JHLE` (64 MiB 24-TFBGA 3.0 V Octal NOR, directly backed by local PDF `25LX-25WX512M.pdf` Rev.0C). Vendor PDFs for `U100` (ISSI anti-bot interstitial), `Y1` (`XRCGB24M000F3M19R0`, Murata WAF), `J1` (`20021221-00010C4LF`), `U23` (`LT3042IMSE#PBF`), and `J100` (`DM3AT-SF-PEJM5`) were unavailable locally; all placement specifications for those five parts are transparently cross-referenced from the verified RA8 Chip Verification Manual (`ch01_mcu.typ`, `ch02_memory_storage.typ`) and Renesas `R01DS0439EJ0140` with zero fabricated page citations.
  ],
)

== Host MCU (`U1` `RA8P1` 289-BGA), POFV Backside Decoupling & Core Buck (`L1`/`C42`)

=== Package Geometry, POFV Escape & Directional Ball Clustering

`U1` (`Renesas R7KA8P1KFLCAC#UC0`, `R01DS0439EJ0140` Rev. 1.40) occupies package `PLBG0289JA-A` (`P-LFBGA289-12x12-0.65`): a `12.00 × 12.00 × 1.38 mm` max body carrying a full `17 × 17` ball array (`D1 = E1 = 10.40 mm`, `0.65 mm` pitch, `0.36 mm` nominal / `0.31–0.41 mm` ball diameter, `A1 ≥ 0.20 mm`; p. 282 Fig. A2.1). Its KiCad footprint (`Processors:BGA289C65P17X17_1200X1200X138`) uses `Ø0.338 mm` NSMD circular pads providing `0.312 mm` edge-to-edge clearance (`≥ 3.47×` JLCPCB `0.09 mm` minimum) and `0.20 mm` plugged via-in-pad (POFV) on `JLC08161H-3313`. Thermal ratings are `θ_JA = 20 °C/W`, `Ψ_JT = 0.3 °C/W`, and `T_J,max = 125 °C` (p. 45 Table 2.3; p. 101 Table 2.45).

Figure 1.3 (p. 20) establishes the directional clustering that dictates Zone 3 floorplanning: `VLO`/`VCC_DCDC` (`A7–B11`) exit the North edge directly into `L1`; SDRAM balls cluster along the West/NW perimeter; `OSPI0` exits South/SE; `XTAL`/`EXTAL` (`K16–K17`), `XCIN`/`XCOUT` (`L16–L17`), and `USBHS` (`H15–K15`) sit on the East bank; `MIPI CSI-2` (`T1–U3`) exits SW; `AVCC0`/`AVSS0` (`R10–R11`) sit SE; `SWD`/`RES` (`C5–E7`) occupy NW; and all twelve core supply pairs `VCL0..11`/`VSS0..11` form a closed interior ring (`F8–M11`).

#_ch1-pair(
  "assets/ds_layout/mcu_mem_ra8p1_bga289_pinout.png",
  "RA8P1 FIG. 1.3 (P. 20) — 289-BGA BALL MAP",
  [Directional edge clustering and interior `F8–M11` `VCL0..11` core ring.],
  "assets/ds_layout/mcu_mem_ra8p1_bga289_pkg.png",
  "RA8P1 FIG. A2.1 (P. 282) — PLBG0289JA-A",
  [`12.00 × 12.00 × 1.38 mm` max body, `0.65 mm` pitch, `17 × 17` array.],
  [Renesas `RA8P1` (`R7KA8P1KFLCAC#UC0`, `R01DS0439EJ0140`) 289-LFBGA pinout and package outline driving Zone 3 POFV fanout and backside decoupling.],
  max-h: 2.55in,
) <fig-ch01-ra8p1>

=== Mandatory `B.Cu` Backside `VCL0..11` & `VCC` Decoupling Strategy

#_ch1-callout(
  kind: "crit",
  title: "MANDATORY BACKSIDE POFV DECOUPLING — U1 CORE RING (F8–M11)",
  [
    Renesas `R01DS0439EJ0140` p. 13 Table 1.16 and p. 45 Table 2.2 Note 2 mandate that every `VCL0..VCL11` core ball connect to its same-numbered `VSS0..VSS11` ball through a local smoothing capacitor placed immediately at the pin, and that `VCL` must never exceed `VCC`. Because all twelve pairs (`VCL3/VSS3 F9/F8`, `VCL4/VSS4 G9/G8`, `VCL5/VSS5 H9/H10`, `VCL7/VSS7 J8/H8`, `VCL6/VSS6 J9/J10`, `VCL2/VSS2 J11/J12`, `VCL9/VSS9 K8/K7`, `VCL8/VSS8 K9/K10`, `VCL1/VSS1 K11/K12`, `VCL10/VSS10 L10/L9`, `VCL0/VSS0 L11/L12`, `VCL11/VSS11 M11/M10` — verified verbatim against live `exports/ereader_rev1_netlist.xml`) are trapped inside the interior `17 × 17` grid, top-side bypass routing is geometrically impossible without excessive loop inductance. All `12× 220 nF` 50 V X7R 0603 core capacitors (`C1–C2, C4–C5, C7–C8, C10–C15`; `2.64 µF` bank) sit strictly inside `U1`'s `12 × 12 mm` body (`X ∈ [44.00, 51.50] mm`, `Y ∈ [69.50, 78.50] mm` on `B.Cu`, including `C4`/`C5`/`C7`/`C8` pulled directly under the interior `F9–M11` core ring), surrounded immediately on `B.Cu` by the `19× 100 nF` 0603 `VCC_01..10`/`VCC2_11..15`/`AVCC0`/`VBATT` capacitors (`C16–C34`) and `C6` (`100 nF VCC_DCDC`), dropping vertically through `0.20 mm` POFV plugged vias (`≤ 1.1 mm` `B.Cu` display-side height budget preserved). Meanwhile `U23`'s `SET`-pin capacitor `C110` is relocated out from under `U1`'s core ring (`(40.50, 74.00) mm` `B.Cu`, with `C109`/`C111` adjacent to `U23` on `F.Cu`).
  ],
)

The `VCC` rail (`+3V3_MCU`) must remain within `[3.00, 3.63] V` whenever SDRAM is active, with allowable ripple `≤ 6% VCC` at `10 MHz`, `≤ 8% VCC` at `1 MHz`, and `≤ 20% VCC` at `10 kHz`, rise gradient `S_rVCC = 0.0084–4 ms/V` (`≥ 8.4 µs/V`), and `S_fVCC2 ≥ 1.0 ms/V` when `VBATT` is enabled (pp. 44–45 Tables 2.1–2.2, p. 99 Tables 2.40–2.41). Analog supply pins `AVCC0` (`R10`), `AVSS0` (`R11`), `VREFH/VREFH0` (`U9/U10`), and `VREFL/VREFL0` (`T9/T10`) must never be left open (`AVSS0 = VSS = 0 V`, `AVCC0 = 2.70–3.63 V`; p. 19 Table 1.16, p. 232 Table 2.101).

=== Core Buck Inductor (`L1`), USBHS Bulk (`C42`) & MIPI CSI-2 LDO (`U23`)

- *Core Buck Hot Loop (`L1` + `C9` + `C3`):* `L1` (`TDK SPM5020T-2R2M-LR`, `2.2 µH ±20%`, DCR `37.0 mΩ` typ / `40.7 mΩ` max `≤ 100 mΩ` RA8P1 limit, `I_sat = 7.0 A`, `I_temp = 4.6 A`, magnetically shielded molded coil; `SPM5020T-2R2M-LR_TDK.pdf` p. 1) sits locked at `(47.50, 62.20) mm` (`F.Cu`), `11.89 mm` center-to-center (`≤ 13.0 mm` limit; `1.90 mm` courtyard gap / `≤ 3.3 mm` body edge-to-edge) off `U1`'s North `VLO` bank (`A7, A8, B7, B8`). Its mechanical outline is `5.4 ±0.2 × 5.1 ±0.2 × 2.0 mm` max with recommended land pattern `1.4 × 2.8 mm` pads separated by a `3.0 mm` inner gap (`5.8 mm` outer span; p. 3). `C9` (`47 µF 10 V X7R 1210`) sits immediately North at `(47.50, 57.50) mm` returning directly to `VSS_DCDC` (`A9, B9`), while `C3` (`22 µF 16 V`) anchors `VCC_DCDC` (`A10, A11, B10, B11`) at `(42.50, 64.50) mm`. Keep `L1` clear of screw-boss PCB flex and magnetically sensitive circuits (`Y1`, `Y2`, `U23` SET node; p. 4).
- *`+3V3_MCU` Electrolytic Bulk (`C42`) & USBHS PHY (`FB1`, `R6`):* `C42` (`47 µF 10 V` electrolytic bulk on `+3V3_MCU`, `CP_Elec_4x5.4`, `5.40 mm` height) is locked at `(47.00, 52.50) mm` (`F.Cu`) — safely North of the V3.6 `86 × 52 mm` battery envelope (`Y ∈ [55, 107] mm`, zero mechanical interference). USBHS decoupling comprises `C41` (`10 nF`, `(41.00, 72.00) mm` `F.Cu`), `FB1` (`120 Ω @ 100 MHz`, `(49.00, 66.00) mm` `F.Cu`), and `C43` (`10 µF 35 V`, `(40.50, 76.00) mm` `F.Cu`) on `AVCC_USBHS` (`K15`, `3.0–3.6 V`, rise gradient `≥ 8.4 µs/V`; p. 100 Table 2.43). Precision reference resistor `R6` (`2.20 kΩ ±1%`) sits at `(45.50, 82.00) mm` (`B.Cu`) behind `USBHS_RREF` (`J15`) and `VSS2_USBHS` (`J16`). Route `USBHS_DP`/`DM` (`H16`/`H17`) as `90 Ω` differential (`Z_HSDRV = 40.5–49.5 Ω`, `t_HSR/t_HSF ≥ 500 ps`; pp. 223–224 Table 2.91 & Fig. 2.139).
- *MIPI CSI-2 D-PHY & `U23` (`LT3042IMSE#PBF`):* `U23` (`1.800 V` ultra-low-noise LDO supplying `VCC18_MIPI` `R2`, `1.65–1.95 V`, `≥ 8.4 µs/V`; p. 100 Table 2.44) sits at `(58.00, 75.50) mm` (`rot 90°`, `F.Cu`, `9.12 mm` East of `U1`), decoupled locally on `F.Cu` by `C109` (`22 µF`, `(62.00, 75.50) mm`) and `C111` (`100 nF`, `(61.50, 72.00) mm`), with `SET` cap `C110` freed from `U1`'s core ring (`(40.50, 74.00) mm` `B.Cu`). Route `MIPI_CL/DL0/DL1_P/N` (`T1–U3`) at `100 Ω` differential (`Z_ID = 80–125 Ω`, `80–720 Mbps`, `±0.15 UI_hs` RX margin; pp. 224–226 Tables 2.93/2.96).

== Clocks (`Y1`/`Y2`), Reset Supervisor (`U2`) & SWD Debug (`J1`)

=== 24.000 MHz (`Y1`) & 32.768 kHz (`Y2`) Crystal Loops

Both oscillator crystals sit directly off `U1`'s South edge inside a quiet, stitched-GND guard-ring corridor away from `L1`'s North switching field:
- *`Y1` (`Murata XRCGB24M000F3M19R0`, `24.000 MHz`, `C_L = 6.0 pF`, `ESR ≤ 100 Ω`, `150 µW` typ / `300 µW` max, `2.0 × 1.6 × 0.7 mm` 4-pad SMD):* Placed at `(49.50, 84.50) mm` (`F.Cu`, `10.51 mm ≤ 12.0 mm` from `U1` center), tightly flanked on the *same layer (`F.Cu`)* by `C35` (`(46.50, 84.50) mm`, `3.00 mm`), `C36` (`8.0 pF` NP0 0402, `(49.50, 86.50) mm`, `2.00 mm`), and `R7` (`0 Ω` 0603 hook, `(52.20, 82.20) mm`, `3.55 mm ≤ 4.0 mm`). Tie lid-shield pins 2 and 4 directly to the stitched GND guard ring; prohibit crossing traces on `In1` beneath `Y1` (`R01DS0439EJ0140` p. 115 Table 2.50; `ch01_mcu.typ` lines 369–385).
- *`Y2` (`Abracon ABS07-LR-32.768KHZ-6-1-T`, `32.768 kHz`, `C_L = 6 pF`, `ESR ≤ 50 kΩ`, `C_0 = 1.1 pF` typ, `0.1 µW` typ / `0.5 µW` max drive, `±10 ppm` @ 25 °C; `ABS07-LR-32.768KHZ_Abracon.pdf` pp. 1–3):* Placed at `(56.50, 84.50) mm` (`rot 90°`, `F.Cu`, `12.90 mm ≤ 15.0 mm` from `U1` center), tightly flanked on *same-layer `F.Cu`* by `C37` (`(59.80, 84.50) mm`, `3.30 mm`), `C38` (`4 pF` NP0 0402, `(53.50, 84.50) mm`, `3.00 mm`), and `R8` (`0 Ω`, `(57.75, 80.75) mm`, `3.95 mm ≤ 4.0 mm`). Body is `3.2 ±0.1 × 1.5 ±0.1 × 0.9 mm` max with land pattern `1.1 × 1.9 mm` pads separated by a `1.4 mm` inner gap (`2.5 mm` center pitch, `3.6 mm` span; p. 3). Enforce strict no-clean/flux-clean assembly hygiene on this `50 kΩ` high-impedance sub-clock node and prohibit parallel digital aggressors.

#_ch1-pair(
  "assets/ds_layout/mcu_mem_spm5020t_land_pattern.png",
  "L1 — TDK SPM5020T-2R2M-LR (P. 3)",
  [`5.4 × 5.1 × 2.0 mm` max; `1.4 × 2.8 mm` pads, `3.0 mm` gap.],
  "assets/ds_layout/mcu_mem_abs07_land_pattern.png",
  "Y2 — ABRACON ABS07-LR (P. 3)",
  [`3.2 × 1.5 × 0.9 mm` max; `1.1 × 1.9 mm` pads, `1.4 mm` gap.],
  [Recommended vendor land patterns for core buck inductor `L1` (`SPM5020T-2R2M-LR`) and 32.768 kHz RTC watch crystal `Y2` (`ABS07-LR-32.768KHZ-6-1-T`).],
  max-h: 2.10in,
) <fig-ch01-l1-y2>

=== Precision Reset Supervisor (`U2` `TPS389001DSET`) & SWD Header (`J1`)

- *`U2` (`TI TPS389001DSET`, `SLVSD65A`):* WSON-6 package `DSE0006A` (`1.50 × 1.50 × 0.80 mm` max, `0.50 mm` pitch, no center thermal pad, `R_θJA = 321.3 °C/W`; p. 4 Sec. 7.4, p. 25), placed at `(41.50, 84.50) mm` (`F.Cu`, `12.90 mm` SW of `U1`). Land pattern specifies `0.25 mm` pad width, `0.70 mm` length (`0.80 mm` pin 1), `1.20 mm` row pitch, with *Pads 1–3 SMD* (`0.05 mm` min) and *Pads 4–6 NSMD* (`0.05 mm` max; p. 25). `0.1 µF` decoupling `C44` sits immediately beside `U2` at `(38.00, 84.50) mm` (`rot 90°`, `F.Cu`, `3.50 mm` to `VDD` Pin 4 / `GND` Pin 2), while `CT` timing capacitor `C95` (`10 nF` C0G, `(41.50, 82.50) mm` `F.Cu`) and divider lower leg `R74` (`20.0 kΩ 0.05%`, `(44.50, 84.50) mm` `F.Cu`) return directly to quiet local `GND` at Pin 2, guarding high-impedance `SENSE` (Pin 1) and `CT` (Pin 5) from high-$d V / d t$ nets (p. 13 Eq. 2–3, p. 17 Sec. 11.1 & Fig. 27).
- *`J1` (`Amphenol ICC 20021221-00010C4LF`, 10-pin 1.27 mm Shrouded Minitek SWD) & `TP1`/`TP2`:* Locked at `(59.00, 41.00) mm` (`F.Cu`, `8.70 × 10.50 mm` courtyard, `34.48 mm` NNE of `U1`) for unobstructed probe clearance in the upper service bay. Through-hole service test pads `TP1` (`RESET_SERVICE`, `(68.00, 40.00) mm`) and `TP2` (`BOOT_SERVICE`, `(68.00, 45.00) mm`) sit right beside `J1` on `F.Cu`, completely clear of both the V3.6 battery envelope (`Y ∈ [55, 107] mm`, guaranteeing `0` THT pins in the battery bay) and `B.Cu` crystal resistor `R7` (`0` cross-side THT hits). Per Renesas `R01DS0439EJ0140` Section 2.19 (pp. 275–276 Table 2.133), SWD operates up to `25 MHz` (`t_SWCKcyc ≥ 40.0 ns`, `t_SWDS/t_SWDH ≥ 8.0 ns`), and `RES` (`D5`) requires `t_RESWP ≥ 2.4 ms` power-on pulse width (p. 119 Table 2.52). Strapping resistors `R1` (`MCU_RESET_N` `10 kΩ` PU), `R2` (`MD` `E6` `10 kΩ` PU), `R3`/`R5` (`SWDIO`/`TDI` `10 kΩ` PU), `R4` (`SWCLK` `10 kΩ` PD), and `R96` (`NMI` `C5` `10 kΩ` PU) sit directly behind `U1` on `B.Cu`. Strictly observe p. 297 Sec. 3: never drive voltages onto unpowered `U1` pins (`P006`/`PC12` open-drain invariant).

#_ch1-pair(
  "assets/ds_layout/mcu_mem_tps389001_layout.png",
  "U2 — TI TPS389001 FIG. 27 (P. 17)",
  [Local `C_IN`, quiet `C_CT` return to Pin 2 `GND`, short `SENSE`/`MR` traces.],
  "assets/ds_layout/mcu_mem_tps389001_land.png",
  "U2 — DSE0006A LAND PATTERN (P. 25)",
  [Mixed mask definition: Pads 1–3 SMD (`0.05 mm`), Pads 4–6 NSMD.],
  [TI `TPS389001DSET` (`SLVSD65A`) recommended WSON-6 supervisor layout and `DSE0006A` land pattern.],
  max-h: 2.15in,
) <fig-ch01-u2>

== External High-Speed Memory: SDRAM (`U100`) & Octal NOR Flash (`U101`)

=== 64 MiB 16-Bit SDRAM (`U100` `IS42S16320F-6BLI` + `R43`)

`U100` (`ISSI IS42S16320F-6BLI`, `32M × 16`, `3.3 V`, `166 MHz` CL3, 54-ball TFBGA `8.0 × 13.0 mm`, `9 × 9` depopulated 3-col-gap-3-col matrix, `0.80 mm` pitch, `Ø0.40 mm` circular SMD pads with `2.4 mm` central escape corridor; `ch02_memory_storage.typ` lines 48–115) sits locked at `(71.50, 72.50) mm` (`F.Cu`, `22.55 mm ≤ 25.0 mm` East of `U1`) over the unbroken `In1` solid `GND` reference plane.

- *Timing & Impedance (`RA8P1` Condition 2, pp. 128–130 Table 2.57):* `BCLKA/SDCLK ≤ 133 MHz` (`t_SDcyc ≥ 7.52 ns`, `t_Cr/t_Cf ≤ 2.7 ns`), `VCC = 3.00–3.63 V` mandatory, characterized at `C_L = 15 pF` with High-speed high drive on `SDCLK` (`E1`/`PA15`) and High drive on address/control/`DQ` (`t_RDS2 ≥ 2.1 ns`, `t_RDH2 ≥ 1.5 ns`). Route all `39` bus signals at `50 Ω` single-ended over unbroken `In1` `GND`, matching `DQ0..7`/`DQM0` and `DQ8..15`/`DQM1` within `±5 mm` (`±30 ps`) of `SDRAM_CLK`.
- *Clock Damping (`R43`) & Test Point (`TP104`):* `R43` (`22 Ω 1%` series source damping resistor) is placed at `(58.00, 70.50) mm` (`rot 90°`, `F.Cu`, `9.66 mm ≤ 10.5 mm` from `U1` center, `1.975 mm` outside `U1`'s East courtyard edge) directly on the `SDCLK` launch path. Ground reference test point `TP104` sits beside `U100` at `(70.00, 83.00) mm` (`F.Cu`).
- *Decoupling Bank (`C120–C132`):* Four `100 nF` `VDD` capacitors (`C120–C123` for balls `A9, E7, J9`), eight `100 nF` `VDDQ` capacitors (`C124–C131`, two per ball across `A7, B3, C7, D3`), and local `10 µF 35 V` 1206 bulk `C132` (`(65.50, 73.50) mm`) ring `U100` tightly on `F.Cu` (`X ∈ [62.00, 77.00] mm`, `Y ∈ [64.50, 80.50] mm`). During manual routing, connect every capacitor with immediate dual `0.20 mm` POFV vias to `In1`/`In3` `GND` (or optionally mirror selected `0603` bypass caps onto `B.Cu` directly beneath `VDD`/`VDDQ` balls if `< 0.6 nH` loop inductance is required, staying within the `1.1 mm` `B.Cu` height limit).

=== 64 MiB Octal xSPI NOR Flash (`U101` `IS25LX512M-JHLE` + `R139`/`R163`)

`U101` (`ISSI IS25LX512M-JHLE`, `25LX-25WX512M.pdf` Rev. 0C, `3.0 V`, `133 MHz` SDR/DDR with on-chip ECC) occupies a 24-ball `6.00 × 8.00 × 1.20 mm` max TFBGA (`5 × 5` array, `1.00 mm` BSC pitch, `4.00 × 4.00 mm` span, `0.40 mm` nom ball, `A1` depopulated; p. 6, p. 92 Sec. 10.1), locked at `(33.50, 70.00) mm` (`F.Cu`, `16.01 mm ≤ 25.0 mm` West of `U1`).

- *Verified Ballout & Floating Pin Hygiene (pp. 6–7 Sec. 1–2):* `B2 = C (CLK)`, `C2 = S# (CS#)`, `C3 = DQS`, `A4 = RESET#`, `A5 = ERR#`, `B4 = VCC`, `D1/E4 = VCCQ`, `B3 = VSS`, `C1/E5 = VSSQ`. Leave `RFU` (`A2, A3, B1`), `DNU` (`B5`), and unused `V_pp` (`C5`, internally pulled up to `VCC`) strictly floating with zero copper stubs.
- *Decoupling (`C133–C136`):* Decouple core (`B4`) and I/O (`D1, E4`) locally with `3× 100 nF` (`C133` `(28.50, 71.00)`, `C134` `(28.50, 67.50)`, `C135` `(28.50, 74.50) mm` `F.Cu`) plus `10 µF 35 V` local bulk `C136` (`(33.50, 76.50) mm` `F.Cu`; p. 68 Sec. 8.19).
- *50 Ω Bus, Series Damping (`R130–R139`) & Mandatory `R163` Pull-Down:* Default output impedance is `50 Ω` (p. 81 Sec. 9.3 Note 1), characterized at `C_L ≤ 12 pF` (`t_DVW = 2 ns`, `t_DQSQ ≤ 0.6 ns`, `t_CLCH/t_CHCL ≥ 1.1 V/ns` DDR; pp. 80–85 Table 9.4). Route `NOR_DQ0..7`, `NOR_CK`, and `NOR_DS` as `50 Ω ±10%` stub-free traces `< 25 mm` over unbroken `In1` `GND`, length-matched within `±2.0 mm` (`±12 ps`). Nine `30.0 Ω ±0.1%` JESD251 series resistors (`R130–R138`) sit compactly on `B.Cu` directly underneath `U101` (`X ∈ [31.00, 36.00] mm`, `Y ∈ [66.00, 74.00] mm`). Because `DQS` is flash-driven toward `U1` (`(49.00, 74.00) mm`), both `R139` (`30.0 Ω` on `NOR_DS`, `(38.80, 68.50) mm`, `5.51 mm`) and *`R163` (`10 kΩ 1%` pull-down to `GND` on `NOR_DS_HOST`, host side of `R139`, `(38.80, 72.00) mm`, `5.66 mm ≤ 6.5 mm`)* sit inline on the *East* (`+X`, host-facing) edge of `U101` on `F.Cu` — eliminating any outbound dog-leg stub while satisfying `RA8P1` Table 2.65 Note 1 (p. 177) to relax `t_CSLDSL ≤ 12.5 ns` on JESD251 Profile 1.0 memories.

#_ch1-pair(
  "assets/ds_layout/mcu_mem_is25lx512m_ballout.png",
  "U101 — IS25LX512M BALLOUT (P. 6)",
  [`5 × 5` array (`A1` depopulated): `B2=CLK`, `C2=S#`, `C3=DQS`, floating `RFU/DNU`.],
  "assets/ds_layout/mcu_mem_is25lx512m_pkg.png",
  "U101 — 24-TFBGA OUTLINE (P. 92)",
  [`6.00 × 8.00 × 1.20 mm` max body, `1.00 mm` BSC pitch, `0.40 mm` ball.],
  [ISSI `IS25LX512M-JHLE` (`25LX-25WX512M.pdf` Rev. 0C) 24-ball BGA pin configuration and mechanical outline.],
  max-h: 2.35in,
) <fig-ch01-u101>

== microSD Storage & Powered-Off Isolation Chain (`J100`, `U102–U107`, `D100–D106`)

Although physically located along the West (`-X`) board edge in `Z2_LEFT_IO` (`J100` locked at `(10.50, 58.00) mm`, `rot -90°`, `F.Cu`, courtyard `[0.813, 49.625, 20.187, 66.375]`, port center `Z = 15.05 mm`), the microSD subsystem connects directly to `U1`'s `SDHI1` bus (`≤ 50 MHz`, `t_SDCYC ≥ 20 ns`, High-speed high drive on `SD1CLK`, same pin-group suffix mandatory; `R01DS0439EJ0140` p. 204 Table 2.76) and passes straight east through `U106`/`U107` toward `U101`/`U1`.

=== Power Switch (`U102`), Open-CT Supervisor (`U103`) & AND Interlocks (`U104–U105`)

- *`U102` (`TI TPS22950CDDCR`, `SLVSFJ2B`):* TSOT-23-6 (`DDC0006A`, `2.90 × 2.80 × 1.10 mm` max, `0.95 mm` pitch, `R_θJA = 104.8 °C/W`; p. 5, p. 29) placed at `(22.50, 50.50) mm` (`F.Cu`). Use wide flared copper pours (`≥ 0.40 mm`) on `VIN` (Pin 2), `VOUT` (Pin 5), and `GND` (Pin 3) with a direct `GND` via at Pin 3; place input caps (`C137 = 10 µF`, `C138 = 100 nF`) and output caps (`C139 = 22 µF`, `C140 = 100 nF`) short to pins and route `R_ILIM` (`R142 = 2.21 kΩ 1%` for `0.50 A` limit, `(25.50, 50.50) mm` `F.Cu`) tightly between Pin 4 and local `GND` (p. 17 Sec. 10.4.1, p. 18 Fig. 10-4).
- *`U103` (`TI TPS3808G30DBVR`, `SBVS050N`):* SOT-23-6 (`DBV0006A`, `2.90 × 1.60 mm`, `R_θJA = 180.9 °C/W`, NSMD preferred `0.07 mm` max; p. 5, p. 37) placed at `(22.50, 55.50) mm` (`F.Cu`, `5.00 mm` South of `U102`). Keep `VDD` (Pin 6) low-impedance with `0.1 µF` `C141` within `2 mm` (p. 15 Sec. 8.4.1). *CRITICAL OPEN-CT HYGIENE:* Because Pin 4 (`CT`) is left open for the fixed `20 ms` delay, leave Pin 4 as a bare isolated pad with zero trace stub and clear adjacent switching copper (`C_par < 10 pF`) so the reset delay is not stretched (p. 15 Sec. 8.4.1, p. 16 Fig. 8-3).
- *`U104`, `U105` (`TI SN74LVC1G97DBVR`, `SCES416O`):* Dual SOT-23-6 (`DBV0006A`, `R_θJA = 225.5 °C/W`; p. 5) hardware AND interlocks placed in vertical column at `(22.50, 60.50) mm` and `(22.50, 65.50) mm` (`F.Cu`). Place `0.1 µF` bypass caps (`C142`/`C143`) on the same board side (`F.Cu`) directly at `VCC` (Pin 5) with short return to Pin 2 `GND`, keep total output load `≤ 50 pF` (`18 pF` actual across `6` `TMUX1511` `SEL` pins), tie unused Pin 1 (`B`) to `GND`, avoid 90° bends, and maintain `≥ 3×` dielectric parallel spacing over unbroken `In1` `GND` (pp. 13–15 Sec. 8.2–8.4, Figs. 8-6/8-7).

#_ch1-pair(
  "assets/ds_layout/mcu_mem_tps22950_layout.png",
  "U102 — TI TPS22950 FIG. 10-4 (P. 18)",
  [Wide flared `VIN`/`VOUT` pours, local Pin 3 `GND` via, tight `R_ILIM`.],
  "assets/ds_layout/mcu_mem_tps3808_layout.png",
  "U103 — TI TPS3808 FIG. 8-3 (P. 16)",
  [Open-`CT` `20 ms` layout: zero-stub isolated Pin 4 pad (`C_par < 10 pF`).],
  [Recommended PCB layouts for `+3V3_SD` load switch `U102` (`TPS22950CDDCR`) and open-`CT` voltage supervisor `U103` (`TPS3808G30DBVR`).],
  max-h: 2.05in,
) <fig-ch01-u102-u103>

#_ch1-fig(
  "assets/ds_layout/mcu_mem_sn74lvc1g97_layout.png",
  [TI `SN74LVC1G97DBVR` (`SCES416O`, p. 15 Figs. 8-6 & 8-7) same-side SOT-23-6 bypass capacitor placement (`U104`, `U105`) and series source-damping rule.],
  tag: "U104 / U105 — TI SN74LVC1G97 FIGS. 8-6 & 8-7 (P. 15)",
  max-h: 1.95in,
) <fig-ch01-u104>

=== Powered-Off SDIO Isolators (`U106`, `U107`) & Inline ESD TVS (`D100–D106`)

- *`U106`, `U107` (`TI TMUX1511RSVR`, `SCDS390B`):* UQFN-16 (`RSV0016A`, `1.80 × 2.60 × 0.55 mm` max, `0.40 mm` pitch, no center thermal pad, `0.20 × 0.60 mm` pads / `0.70 mm` pin 16, NSMD preferred `0.05 mm` max, `R_θJA = 141.5 °C/W`; p. 4, p. 37). Placed immediately South of `J100` at `(14.50, 70.00) mm` and `(21.50, 71.00) mm` (`F.Cu`) so card-side `SD_*_CARD` stubs remain `< 8 mm`. Place `0.1 µF` low-ESL bypass capacitors (`C144`/`C145`) directly at `VDD` (Pin 16) with wide trace and dual `GND` vias at Pin 8 (p. 28 Fig. 10-3); tie unused `U107` `SEL3`/`SEL4` (Pins 11, 15) to `GND`. Route `SD_CLK`/`CMD`/`DAT0..3` predominantly on a single outer layer over continuous `In1` `GND`, matched within `±5 mm` (`±30 ps`), avoiding 90° corners (`1.414×` width impedance discontinuity — use 45° miters `≥ 1W` or curved arcs per p. 27 Fig. 10-1), minimizing vias, and keeping clear of crystals, switchers, mounting holes, and inductors (pp. 27–28 Sec. 10.1–10.2).

#_ch1-pair(
  "assets/ds_layout/mcu_mem_tmux1511_layout.png",
  "U106 / U107 — TMUX1511 FIG. 10-3 (P. 28)",
  [Direct `0.1 µF` bypass at Pin 16 `VDD` + dual `GND` vias at Pin 8.],
  "assets/ds_layout/mcu_mem_tmux1511_land.png",
  "U106 / U107 — RSV0016A LAND PATTERN (P. 37)",
  [`1.80 × 2.60 mm` UQFN-16, `0.40 mm` pitch, NSMD preferred (`0.05 mm`).],
  [TI `TMUX1511RSVR` (`SCDS390B`) example layout and `RSV0016A` UQFN-16 land pattern for SDIO powered-off bus isolation.],
  max-h: 2.15in,
) <fig-ch01-tmux1511>

#_ch1-pair(
  "assets/ds_layout/mcu_mem_tmux1511_trace_corners.png",
  "HIGH-SPEED CORNERS — TMUX1511 FIG. 10-1 (P. 27)",
  [90° worst (`1.414×` width) vs 45° miter (`≥ 1W`) vs curved arc (best).],
  "assets/ds_layout/mcu_mem_esd441_land.png",
  "D100–D106 — ESD441 DPY0002A LAND (P. 18)",
  [`1.00 × 0.60 mm` DFN1006, `0.30 × 0.50 mm` pads, SMD preferred (`0.07 mm`).],
  [High-speed trace corner geometry applied across SDRAM/OSPI/SDIO buses and `ESD441DPYR` (`SLVSH26C`) SMD land pattern.],
  max-h: 2.05in,
) <fig-ch01-corners-esd>

#_ch1-callout(
  kind: "warn",
  title: "UNIDIRECTIONAL POLARITY & INLINE ROUTING — D100–D106 (ESD441DPYR)",
  [
    All seven microSD ESD diodes `D100–D106` (`TI ESD441DPYR`, `SLVSH26C`, `DPY0002A` X1SON-2 `1.00 × 0.60 × 0.45 mm` max, `C_L = 1.0 pF` typ, `V_RWM = 5.5 V`, `V_CLAMP = 8.2 V @ 16 A` TLP, `R_DYN = 0.16 Ω`, `R_θJA = 448.9 °C/W`; pp. 1–6) are placed around `J100` (`D100` `(14.00, 67.00)`, `D101` `(15.50, 67.00)`, `D102` `(21.00, 58.00)`, `D103` `(10.50, 46.50, 90°)`, `D104` `(21.00, 53.00)`, `D105` `(19.00, 72.00)`, `D106` `(21.00, 63.00) mm`, all `F.Cu`) strictly ahead of `U106`/`U107` and `R151`. Also note at the southern edge of the adjacent West-edge ESD strip (`Z2_LEFT_IO`), DNP THT thermistor `R250` has been shifted east to `(10.50, 108.50) mm` (`rot 0°`, `F.Cu`), providing `5.86 mm` clearance from `B.Cu` button ESD diode `D311` `(5.80, 105.00) mm` (`0` cross-side THT hits). Route each signal line straight through Pin 1 with zero T-stub and drop Pin 2 directly into `In1` `GND` via a dedicated `0.20 mm` POFV via (`< 0.5 nH`). *Land pattern specifies SOLDER MASK DEFINED (SMD) pads preferred (`0.07 mm` min), with any vias under paste filled/plugged/tented (p. 18 Note 4).* *CRITICAL POLARITY:* `ESD441DPYR` is *unidirectional* — Pin 1 (cathode bar) = I/O, Pin 2 = `GND`. Reversed assembly forward-clamps `3.3 V` SDIO signals to `~0.7 V` (p. 3 Fig. 4-2 & Table 4-1).
  ],
)
