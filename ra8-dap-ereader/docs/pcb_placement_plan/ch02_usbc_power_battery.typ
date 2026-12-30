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
#let _ch2-callout(kind: "info", title: "Engineering Note", body) = {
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

#let _ch2-fig(src, cap, tag: "DATASHEET LAYOUT REFERENCE", max-h: 2.75in) = {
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

#let _ch2-pair(src1, tag1, sub1, src2, tag2, sub2, cap, max-h: 2.30in) = {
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
  2,
  "Zone 4 — Dual USB-C PD 3.1, 2S Battery Management & Main Power",
  sheets: "P09–P12, P23 (USB-C PD A/B, Wet-Port OVP, USB Hub, 2S LiPo Charger/Prot/Gauge, Main Rails, UVLO) · Zone Z4_PWR_USBC",
  summary: [
    Datasheet-backed PCB placement, high-current loop geometry, linear bottom-edge wet-port protection flow-through (`J200/B`, `D200/B`, `U214/U215`, `U200/B`, `U201/B`, `U206–U208`, `U203`, `U209A/B`), strictly isolated `BATT_MINUS` protection boundary (`J201`, `U210`/`U211`), zero-via Kelvin fuel-gauge sensing (`U212`/`R261`), HotRod no-EP charger layout (`U213`/`L200`), Wurth `74438324022` under-body keepouts (`L211`/`L212`), and same-side LDO decoupling (`U220`, `U230–U232`). Zone 4 holds `414` components (`253` `F.Cu`, `161` `B.Cu`) in the lower-left quadrant (`X ∈ [1.50, 73.00] mm`, `Y ∈ [56.00, 152.00] mm`), strictly West of the Zone 5/6 Quiet Analog Audio Bay.
  ],
) <ch02-usbc-pwr>

== Zone 4 Floorplan, Coordinate Anchor Table & Height Envelope

Zone 4 implements a strict two-tier south-to-north power and data flow:
1. *Bottom-Edge (`+Y = 148–154 mm`) Dual USB-C Entry & Crossbar (`P09`, `P23`):* `J200` (Port A, `14.00, 148.00 mm`) and `J200B` (Port B, `34.00, 148.00 mm`) march linearly northward through `D200`/`D200B` (`TVS2200`) + `U214`/`U215` (`TMUXHS221F` wet-port OVP) $arrow.r$ `U200`/`U200B` (`TPD6S300A`) $arrow.r$ `U201`/`U201B` (`TPS25751S` PD 3.1 controllers) and `U209A`/`U209B` (`TPS2553` OTG current limiters), while `U206–U208` (`TS3USB221`) and `U203` (`USB2513B` + `Y200`) cluster tightly on the East flank (`X = 42.00–47.00 mm`).
2. *Mid-South 2S Pack, NVDC Charger & Main Regulators (`P10`, `P11`, `P12`):* `J201` (2S pack header, `6.00, 113.50 mm`), `U210`/`U211` (primary/secondary protectors on isolated `BATT_MINUS`), `Q210`/`Q211`, `U212`/`R261` (`MAX17261` Kelvin gauge), and `U213`/`L200` (`BQ25798` 1.5 MHz charger) feed the stacked main buck column `U221`/`L210` (`+3V3_SYS`), `U222`/`L211` (`+1V8_SYS`), and `U223`/`L212` (`+5V0_PERIPH`), flanked East by `U220` (`TPS7A1633` `+3V3_AON`) and `U230` (`LM66100`), and capped North by `U231` (`TPS3700` UVLO) and `U232` (`LTC2954` pushbutton controller).

Every component beneath the live Enclosure V3.6 `86.0 × 52.0 × 6.80 mm` 2S1P battery pack (CAD center `(2.0, -4.0) mm` $arrow.r$ KiCad `X ∈ [11, 97] mm`, `Y ∈ [55, 107] mm`) operates within the `4.22 mm` net Z-clearance budget (`F_Cu_under_battery_max_mm = 3.0 mm` nominal spec in `mechanical_constraints.json`, with `3.02 mm` Kapton/Poron SMD pad budget and `0` through-hole pins inside the battery bay). Charger inductor `L200` (`SRP5030T-1R0M`, `3.00 mm` max height) has been relocated south out of the V3.6 battery bay to `(28.50, 113.50) mm`, while `B.Cu` remains strictly `≤ 1.1 mm` with `0` cross-side THT/thermal-via pad hits.

#_ch2-fig(
  "assets/diagrams/zone4_pwr_usbc.png",
  [Zone 4 (`Z4_PWR_USBC`) PCB placement floorplan showing the linear bottom-edge USB-C A/B protection chains (`J200/B`, `D200/B`, `U214/U215`, `U200/B`, `U201/B`, `U206–U208`, `U203`, `U209A/B`), 2S battery & isolated `BATT_MINUS` bay (`J201`, `U210/U211`, `U212`/`R261`, `U213`/`L200`), and main system regulators (`U221–U223`, `L210–L212`, `U220`, `U230–U232`).],
  tag: "ZONE 4 FLOORPLAN DIAGRAM (PLACEMENT_SPEC.JSON)",
  max-h: 3.15in,
) <fig-ch02-zone4>

#eng_table(
  columns: (0.72fr, 1.38fr, 0.90fr, 0.40fr, 0.36fr, 1.44fr),
  align: (left, left, right, right, center, left),
  text-size: 7.3pt,
  inset: (x: 3.8pt, y: 2.9pt),
  caption: [Primary Zone 4 (`Z4_PWR_USBC`) active, magnetic, and locked connector coordinates from `placement_spec.json`.],
  [*Ref*], [*MPN / Function*], [*X, Y (mm)*], [*Rot*], [*Side*], [*Subcircuit & Key Notes*],
  [`J200 / J200B`], [`12401610E4#2A` (USB-C A / B)], [`14.00 / 34.00, 148.00`], [`0°`], [`F`], [`usbc_a/b` (locked, `Z = 14.42 mm`)],
  [`D200 / D200B`], [`TVS2200DRVR` (`22 V` VBUS TVS)], [`9.00 / 29.00, 139.00`], [`0°`], [`F`], [`usbc_a/b_prot` (first on VBUS)],
  [`U214 / U215`], [`TMUXHS221FRSWR` (Wet-port OVP)], [`16.00 / 36.00, 139.00`], [`0°`], [`F`], [`usbc_a/b_ovp` (`9.22 mm ≤ 12.0 mm`)],
  [`U200 / U200B`], [`TPD6S300ARUKR` (CC/SBU/D ESD)], [`14.00 / 34.00, 134.00`], [`0°`], [`F`], [`usbc_a/b_prot` (`14.00 mm` to J200/B)],
  [`U201 / U201B`], [`TPS25751SRSMR` (PD 3.1 `0x20/21`)], [`14.00 / 34.00, 128.00`], [`0°`], [`F`], [`usbc_a/b_pd` (`3×3` POFV EP)],
  [`Q200 / Q201`], [`SiS412DN` (Port A VBUS FETs)], [`21.00 / 25.00, 131.00`], [`90°`], [`F`], [`usbc_a_pd` (paired common-drain)],
  [`Q200B / Q201B`], [`SiS412DN` (Port B VBUS FETs)], [`26.50 / 22.50, 148.00`], [`90°`], [`F`], [`usbc_b` (paired common-drain)],
  [`U206 / U207 / U208`], [`TS3USB221ARSER` (USB HS muxes)], [`47.00, 146.50 / 42.00, 142.50 / 42.00, 147.00`], [`0°`], [`F`], [`usb_mux` (`C225–C227` local `F`)],
  [`U203 / Y200`], [`USB2513B-AEZG` + `24 MHz` XO], [`46.00, 133.00 / 46.00, 138.80`], [`0°`], [`F`], [`usb_hub` (`5.80 mm`, `EP = sole VSS`)],
  [`U209A / U209B`], [`TPS2553DDBVR` (OTG `PP5V` lim.)], [`22.00 / 27.50, 126.50`], [`0°`], [`F`], [`otg_ilim` (`Pin 1 = IN, Pin 6 = OUT`)],
  [`J201 / F200`], [2S LiPo Header / Pack Fuse], [`6.00, 113.50 / 10.50, 87.50`], [`0°`], [`F`], [`battery_conn` (`J201` locked)],
  [`U210 / U211`], [`S-8252AAG` / `BQ29209DRBR`], [`10.50 / 15.50, 103.50`], [`0°`], [`F`], [`batt_prot` (*`BATT_MINUS` ISOLATED*)],
  [`Q210 / Q211`], [`SiS406DN` (2S Prot. FETs)], [`19.50 / 23.50, 103.50`], [`90°`], [`F`], [`batt_prot` (common-drain pair)],
  [`U212 / R261`], [`MAX17261` + `10 mΩ` Shunt], [`13.50, 120.50 / 19.50, 122.00`], [`0°`], [`F`], [`fuel_gauge` (`6.18 mm ≤ 8.0 mm`)],
  [`U213 / L200`], [`BQ25798RQMR` + `SRP5030T-1R0M`], [`22.50 / 28.50, 113.50`], [`0°/90°`], [`F`], [`bq25798_chg` (`L200` outside V3.6 bay)],
  [`U221 / L210`], [`TPS62933DRLR` + `SRP5030T-2R2M`], [`34.50 / 41.50, 100.50`], [`0°`], [`F`], [`main_3v3` (`+3V3_SYS`, `1.2 MHz`)],
  [`U222 / L211`], [`TPS629210DRLR` + `74438324022`], [`34.50 / 40.00, 107.50`], [`0°`], [`F`], [`main_1v8` (*no-via under `L211`*)],
  [`U223 / L212`], [`TPS629210DRLR` + `74438324022`], [`34.50 / 40.00, 113.50`], [`0°`], [`F`], [`main_5v0` (*no-via under `L212`*)],
  [`U220`], [`TPS7A1633DGNR` (`+3V3_AON`)], [`47.00, 107.50`], [`0°`], [`F`], [`aon_3v3` (*same-side `C255–C258`*)],
  [`U230`], [`LM66100DCKR` (Ideal Diode)], [`47.00, 100.50`], [`0°`], [`F`], [`pwr_btn` (`+3V3_AON_HOLD`)],
  [`U231 / U232`], [`TPS3700DDCR` / `LTC2954ITS8-1`], [`28.50, 94.00 / 36.00, 93.00`], [`0°`], [`F`], [`uvlo` / `pwr_btn` (`R289–291, C287` local)],
) <tab-ch02-coords>

#eng_table(
  columns: (1.75fr, 0.72fr, 0.72fr, 1.25fr, 0.56fr),
  align: (left, right, right, left, center),
  text-size: 7.5pt,
  inset: (x: 4.0pt, y: 3.0pt),
  caption: [Quantitative proximity verification for Zone 4 critical pairs from V2 `placement_spec.json` (`proximity_checks`).],
  [*Placement Proximity Check*], [*Limit*], [*Actual*], [*Datasheet Citation*], [*Status*],
  [`U214` (`TMUXHS221F`) to `J200` (USB-C A)], [`≤ 12.0 mm`], [`9.22 mm`], [`Wet-port OVP front-end`], [#verdict_badge("PASS")],
  [`U215` (`TMUXHS221F`) to `J200B` (USB-C B)], [`≤ 12.0 mm`], [`9.22 mm`], [`Wet-port OVP front-end`], [#verdict_badge("PASS")],
  [`Y200` (`24 MHz`) to `U203` (`USB2513B`)], [`≤ 6.5 mm`], [`5.80 mm`], [`USB2513B DS00001692C`], [#verdict_badge("PASS")],
  [`C221`/`C222` max dist to `Y200` (`F.Cu`)], [`≤ 4.0 mm`], [`3.30 mm`], [`USB2513B crystal loop`], [#verdict_badge("PASS")],
  [`R261` (`10 mΩ` shunt) to `U212` (`MAX17261`)], [`≤ 8.0 mm`], [`6.18 mm`], [`MAX17261 Kelvin p. 28`], [#verdict_badge("PASS")],
  [`L200` (`SRP5030T`) to `U213` (`BQ25798`)], [`≤ 7.0 mm`], [`6.00 mm`], [`SLUSDV2C pp. 139–140`], [#verdict_badge("PASS")],
) <tab-ch02-prox>

== Dual USB-C Entry, Wet-Port OVP, PD 3.1 Controllers & USB 2.0 Hub

=== Receptacles (`J200`/`J200B`), Surge Clamp (`D200/B`) & Wet-Port OVP (`U214`/`U215`)

- *`J200`, `J200B` (`Amphenol CS 12401610E4#2A`, vendor PDF not cached locally — verified via `ch03_usbc_pd_crossbar.typ` §3.1 and `TPS25751_ti.pdf` §9.4.2.2.2.4):* Locked along the bottom (`+Y`) edge at `(14.00, 148.00) mm` and `(34.00, 148.00) mm` (`F.Cu`, `10.83 × 11.65 mm` courtyard, `0.795 mm ≤ 0.80 mm` USB-IF plug-latch setback against the `2.50 mm` enclosure wall, port center `Z = 14.42 mm`). Use `≥ 6` vias from connector `VBUS` pins for layer transitions (`TPS25751_ti.pdf` p. 72); tie `A6 = B6` (`D+`) and `A7 = B7` (`D-`) right at the receptacle with zero stubs and leave unused SuperSpeed pins (`TX1/2`, `RX1/2`) open. Keep `CHASSIS_GND` shell copper strictly isolated from digital `GND` and audio `AGND` except via the local parallel RC bond at each port (`C298/C298B = 10 nF 100 V` `||` `R298/R298B = 1 MΩ 1%` on `B.Cu` immediately behind the shell tabs). Apply conformal-coat *KEEP-OUT* over mating tongues and `TP200–TP249`, and *KEEP-IN* over `D200/U200/U214/Q200/Q201` (+ `B`).
- *`D200`, `D200B` (`TI TVS2200DRVR`, `SLVSED5C`):* WSON-6-1EP (`DRV0006A`, `2.0 × 2.0 mm`, `0.65 mm` pitch, EP `1.0 × 1.6 mm`; pp. 18–20), placed first on VBUS entry at `(9.00, 139.00) mm` and `(29.00, 139.00) mm` (`F.Cu`). Route the protected `VBUS` trace straight through pins 4–6 (zero stubs) with large-radius rounded corners (no sharp bends) and keep unprotected traces well clear of the segment between `D200/B` and `J200/B` (p. 10 Sec. 9.2.2, pp. 11–12 Sec. 9.4.1 & Fig. 9-3). Solder exposed pad `\#7` to `GND` (pins 1–3 directly into `GND` pour) with `Ø0.2 mm` POFV vias (`1.1 mm` pitch), NSMD pads preferred, `0.125 mm` stencil `88%` EP coverage.
- *`U214`, `U215` (`TI TMUXHS221FRSWR`, vendor PDF not cached locally — verified via `ch03_usbc_pd_crossbar.typ` §3.3 citing TI `SLVSIV4A`):* UQFN-10 (`RSW0010A`, `1.4 × 1.8 mm`, `0.40 mm` pitch, no EP), placed at `(16.00, 139.00) mm` and `(36.00, 139.00) mm` (`F.Cu`, `9.22 mm ≤ 12.0 mm` center-to-center behind `J200/B`) strictly ahead of `TPD6S300A` `D1/D2` (`6.0 V` Abs Max) and `TS3USB221` (`7.0 V` Abs Max) with `< 5 mm` stub-free `90 Ω` differential entry on `USB_A/B_DP/DM_CON`. Local `100 nF` decoupling caps `C295` (`(19.20, 138.80) mm`) and `C296` (`(39.20, 138.80) mm`) sit immediately beside Pin 9 (`VCC = +3V3_USB`) on `F.Cu` (`3.21 mm`); tie Pin 3 (`GND`) and Pins 8/10 (`~OE`, `SEL`) to solid `GND`, and leave Pins 6–7 (`D2-/D2+`) floating with zero stub copper.

=== Port Protectors (`U200`/`U200B`) & Dual PD 3.1 Controllers (`U201`/`U201B`)

- *`U200`, `U200B` (`TI TPD6S300ARUKR`, `SLVSEL8`):* WQFN-20-1EP (`RUK0020B`, `3.0 × 3.0 mm`, `0.40 mm` pitch, EP `1.7 × 1.7 mm`; pp. 33–35), aligned directly inline at `(14.00, 134.00) mm` and `(34.00, 134.00) mm` (`F.Cu`). Port B `VPWR` bypass `C203B` (`(30.00, 134.00) mm` `F.Cu`, `4.00 mm`) and `VBIAS` charge-pump/ESD cap `C204B` (`100 nF 50 V ≥ 35 V`, `(38.00, 134.00) mm` `F.Cu`, `4.00 mm`) flank `U200B` directly on `F.Cu`, alongside Port A `C204` (`(14.00, 134.00) mm` `B.Cu`) and `C203` (`1 µF 10 V`) to solid `GND` (p. 27 Sec. 11.1 & Fig. 34). Route `D1/D2`, `SBU`, and `CC` straight with rounded corners — *do not stub-via up to `D1/D2` from another layer*; transition to the `D1/D2` layer first and continue flow-through on that layer (p. 27). Solder EP `\#21` to `GND` using `Ø0.2 mm` POFV vias (`0.6 mm` spacing), NSMD preferred, `0.1 mm` stencil `78%` EP coverage.

#_ch2-pair(
  "assets/ds_layout/pwr_usbc_tvs2200_layout.png",
  "D200 / D200B — TI TVS2200 FIG. 9-3 (P. 12)",
  [Straight flow-through Pins 4–6, rounded entry corners, EP `#7` to `GND`.],
  "assets/ds_layout/pwr_usbc_tpd6s300a_layout.png",
  "U200 / U200B — TI TPD6S300A FIG. 34 (P. 27)",
  [Flow-through `D1/D2`/`CC`/`SBU`, local `VPWR`/`VBIAS` caps, EP `#21` to `GND`.],
  [TI `TVS2200DRVR` (`SLVSED5C`) and `TPD6S300ARUKR` (`SLVSEL8`) datasheet layouts governing bottom-edge USB-C surge and ESD flow-through.],
  max-h: 2.15in,
) <fig-ch02-tvs-tpd>

- *`U201`, `U201B` (`TI TPS25751SRSMR`, `SLVSH93A`):* VQFN-32-1EP (`RSM0032B`, `4.0 × 4.0 mm`, `0.40 mm` pitch, EP `2.8 × 2.8 mm`, `R_θJA = 30.5 °C/W`, `R_θJC,bot = 2.0 °C/W`, `R_θJB = 9.8 °C/W`; p. 10 Sec. 6.5.2, pp. 84–86), aligned at `(14.00, 128.00) mm` and `(34.00, 128.00) mm` (`F.Cu`) with `3 × 3` filled `Ø0.2 mm` POFV thermal vias (`1.15 mm` pitch, NSMD preferred, `77%` EP coverage). Enforce TI Section 9.4.2 rules (pp. 67–72):
  - *Vias & Trace Widths (Table 9-5, p. 67):* Minimum power/`GND` via `8 mil` drill / `16 mil` pad (`~1 A/via`), tented near IC; `CC1`/`CC2` `≥ 10 mil` (`5 V / 0.6 A VCONN`); `VIN_3V3` and `LDO_3V3`/`LDO_1V5` `≥ 10 mil` (`16 mil` preferred); component `GND ≥ 16 mil`; `GPIO`/`I2C`/`ADCIN` `4–10 mil`.
  - *`PP5V`, `VBUS` & `PP_EXT` Copper Planes (pp. 71–72):* Do *not* route `PP5V` (pins 28–29) as a trace — use a copper plane sized for `3.6 A` (`3 A` source + `0.6 A VCONN`) with `≥ 4` parallel vias and local `22 µF` cap (`C291`/`C292`). Size `VBUS` and `PP_EXT` (`VBUS_PROT`) planes for `5 A` with `≥ 3` vias at `U201/B` `VBUS` pins (26–27), `≥ 6` vias on `VBUS` plane, `≥ 6` vias at `J200/B`, and `≥ 6` vias on `PP_EXT`.
  - *`VSYS` Kelvin RCP & Gate Drives (`Q200/Q201`, `Q200B/Q201B`):* Route `VSYS` (pin 19) with a `6 mil` trace directly to a via at the source of `Q201`/`Q201B` for reverse-current protection accuracy; route `GATE_VSYS` (pin 20) and `GATE_VBUS` (pin 21) at `6 mil` with *zero vias on MOSFET gate pads* (p. 72). Back-to-back `SiS412DN` PowerPAK 1212-8 FETs (`3.3 × 3.3 × 1.05 mm`, `R_θJC = 6.5–8 °C/W`; `SiS412DN_vishay.pdf` pp. 1, 8, 10) share compact yet thermally spread common-drain islands (AN822 saturation `0.2–0.3 in^2`).
  - *`CC1`/`CC2` Same-Layer No-Via Placement (`C212/C213`, `C212B/C213B`) & `VBUS` Bulk (`C209B`):* Strictly satisfying SLVSH93A §9.4.2.2.2.1 (p. 71), all four `330 pF` `CC1`/`CC2` caps sit on the *same layer (`F.Cu`)* right at pins 24–25 between `U201/U201B` and `U200/U200B`: `C212` `(18.00, 130.80)`, `C213` `(10.00, 130.80)`, `C212B` `(38.00, 130.80)`, and `C213B` `(30.00, 130.80) mm` (each `4.88 mm` from its PD controller center, zero via stubs on `CC1`/`CC2`). Port B `VBUS_B_IN` cap `C209B` sits directly North of `U201B` at `(34.00, 123.95) mm` (`F.Cu`, `4.05 mm`). Also note `R234` (`B.Cu`) has been shifted to `(25.50, 125.00) mm`, completely clearing `J200`'s left NPTH locating peg (`(10.40, 143.64) mm`).

#_ch2-pair(
  "assets/ds_layout/pwr_usbc_tps25751s_top_composite.png",
  "U201 / U201B — TPS25751S FIG. 9-35 (P. 68)",
  [Top composite showing `VBUS`/`PP5V`/`PP_EXT` copper planes & via arrays.],
  "assets/ds_layout/pwr_usbc_tps25751s_top_routing.png",
  "U201 / U201B — TPS25751S FIG. 9-37 (P. 69)",
  [Same-layer `CC1`/`CC2` flow-through, `6 mil` `VSYS` Kelvin RCP & gate drives.],
  [TI `TPS25751SRSMR` (`SLVSH93A`) top-composite and top-layer routing reference for USB-C PD 3.1 controllers `U201` and `U201B`.],
  max-h: 2.25in,
) <fig-ch02-tps25751>

=== USB 2.0 HS Crossbar (`U206–U208`), 2-Port Hub (`U203`/`Y200`) & OTG Limiters (`U209A/B`)

- *`U206`, `U207`, `U208` (`TI TS3USB221ARSER`, `SCDS220M`):* UQFN-10 (`RSE0010A`, `1.5 × 2.0 mm`, `0.50 mm` pitch, no EP) clustered at `(47.00, 146.50)`, `(42.00, 142.50)`, and `(42.00, 147.00) mm` (`F.Cu`) directly adjacent to `U203`, with local `100 nF` bypass caps `C225` `(49.80, 144.00)`, `C226` `(49.80, 147.25)`, `C227` `(44.50, 149.80)`, and `C224` `(44.50, 143.50) mm` all on `F.Cu`. Route all `D+`/`D-` pairs at `90 Ω` differential on one outer layer over continuous `In1` `GND` (`≤ 4 in` / `101.6 mm` total, `≤ ±0.5 mm` intra-pair skew per `ch03_usbc_pd_crossbar.typ` line 687), keep bypass caps near Pin 10 (`VCC`) yet clear of `D+`/`D-`, use two 45° bends or arcs, avoid through-hole test points and stubs (note TI p. 15 prints `'less than 200mm'` — a datasheet typo for `200 mil`; enforce effectively zero stubs), and keep clear of `Y200`, switchers, and mounting holes (pp. 15–16 Sec. 8.4.1 & Figs. 8-5/8-6).
- *`U203` (`Microchip USB2513B-AEZG`, `DS00001692C`) + `Y200` (`24 MHz`):* 36-SQFN-1EP (`6.0 × 6.0 mm`, `0.50 mm` pitch, EP `4.1 × 4.1 mm`, `R_θJA = 40.1 °C/W` @ 0 m/s, `R_θJC = 6.3 °C/W`; p. 43) at `(46.00, 133.00) mm` (`F.Cu`). *CRITICAL:* Exposed center pad Pin 37 (`ePad`) is the *ONLY* `VSS` ground connection and MUST tie into `In1` `GND` via a `4 × 4` filled POFV array (p. 14 Table 3-2, p. 43). `CRFILT` (Pin 14, `C219` `(41.25, 133.00) mm`, `4.75 mm`) and `PLLFILT` (Pin 34, `C220` `(41.25, 129.75) mm`, `5.76 mm`) sit tightly on `F.Cu` beside `U203` using `≥ 1.0 µF` (`1.0 µF` `0603` X7R `GRM188R71C105KA12D` per Microchip `DS00001692C` §3.1/§3.2), accompanied by local `+3V3_USB` bypass bank `C215–C218` (`X ∈ [43.75, 50.75] mm`, `Y ∈ [128.30, 136.25] mm` `F.Cu`); place `RBIAS` (`R222 = 12.0 kΩ ±1%`) close to Pin 35; leave `TEST` (Pin 11) and `NC` pins unrouted (pp. 12, 14). `Y200` (`(46.00, 138.80) mm` `F.Cu`, `5.80 mm ≤ 6.5 mm` South of `U203`) is flanked directly on `F.Cu` by `8 pF` NP0 load caps `C221` `(42.80, 138.00) mm` and `C222` `(49.20, 138.00) mm` (`3.30 mm ≤ 4.0 mm` from `Y200`) inside a `GND` guard ring with zero crossing traces because `XTALOUT` (Pin 32) is a weak `< 1 mA`, `1.2 V_pp` output (p. 13, p. 44 Note 7-1).
- *`U209A`, `U209B` (`TI TPS2553DDBVR`, `SLVS841G`):* SOT-23-6 (`DBV0006A`, `2.90 × 1.60 mm`) at `(22.00, 126.50) mm` and `(27.50, 126.50) mm` (`F.Cu`) directly feeding `U201`/`U201B` `PP5V`. *PINOUT ORIENTATION WARNING:* In the `DBV` SOT-23-6 package, *Pin 1 = `IN` (`+5V0_PERIPH`) and Pin 6 = `OUT` (`PP5V_A/B`)* — opposite of the WSON `DRV` pinout (p. 26 Fig. 9-7; `ch03_usbc_pd_crossbar.typ` §3.10). Keep `100 nF` input bypass right at Pin 1–Pin 2, `22 µF` `C291`/`C292` close to Pin 6–Pin 2, and `R_ILIM` (`R243A/B = 43.2 kΩ 1%` on `B.Cu` directly underneath) ultra-short to Pin 5 and `GND` (p. 25 Sec. 9.4.1).

#_ch2-pair(
  "assets/ds_layout/pwr_usbc_ts3usb221_layout.png",
  "U206–U208 — TI TS3USB221 FIG. 8-6 (P. 16)",
  [Matched `90 Ω` `D+`/`D-`, bypass away from diff pairs, zero stubs.],
  "assets/ds_layout/pwr_usbc_tps2553_layout.png",
  "U209A / U209B — TI TPS2553 FIG. 9-7 (P. 26)",
  [SOT-23-6 `DBV`: Pin 1 = `IN`, Pin 6 = `OUT`, tight `R_ILIM` to Pin 5.],
  [TI `TS3USB221ARSER` (`SCDS220M`) high-speed mux layout and `TPS2553DDBVR` (`SLVS841G`) OTG current-limiter layout.],
  max-h: 2.05in,
) <fig-ch02-mux-2553>

== 2S Battery Pack, Isolated `BATT_MINUS` Protection, Fuel Gauge & NVDC Charger

#_ch2-callout(
  kind: "crit",
  title: "CRITICAL ISOLATION BOUNDARY — BATT_MINUS vs. SYSTEM GND (SHEET P10)",
  [
    `BATT_MINUS` (`J201.3`, `Q210` source, `U210` Pin 6 `VSS`, *`U211` Pin 5 `GND` & Exposed `PWRPAD`*, `Q212`/`Q224`/`D215`) is the raw Cell 1 negative terminal and *FLOATS relative to system `GND` whenever protection MOSFETs `Q210`/`Q211` open*. `BATT_MINUS` copper MUST remain strictly isolated from system `GND` pours on `F.Cu`, `B.Cu`, and every internal plane (`In1`/`In3`/`In5`). Never stitch `U211`'s exposed `PWRPAD` to system `GND`! System `GND` begins strictly on the system-side pad of `R261` (`10 mΩ` Kelvin shunt) after `Q210`/`Q211` (`S-8252A` Fig. 14 p. 22; `BQ29209` §11.2 p. 15; `placement_spec.json` `non_gnd_exposed_pads`).
  ],
)

=== Pack Connector (`J201`), Protectors (`U210`/`U211`) & Kelvin Fuel Gauge (`U212` + `R261`)

- *`J201` & Protection Stack (`U210`, `U211`, `Q210`, `Q211`):* `J201` sits locked at `(6.00, 113.50) mm` (`F.Cu`, with all `B.Cu` passives `R254`/`R268`/`R258` cleared out of `J201`'s `X ∈ [4.5, 15.0], Y ∈ [112.0, 115.0] mm` THT pin keepout), paired with pack fuse `F200` `(10.50, 87.50) mm`, primary protector `U210` (`ABLIC S-8252AAG-M6T1U` SOT-23-6) at `(10.50, 103.50) mm`, secondary OV/balancer `U211` (`TI BQ29209DRBR` VSON-8-1EP) at `(15.50, 103.50) mm`, and back-to-back `SiS406DN` PowerPAK 1212-8 protection FETs (`R_θJC = 2.0–2.4 °C/W`; `SiS406DN_vishay.pdf` p. 1) `Q210` `(19.50, 103.50) mm` and `Q211` `(23.50, 103.50) mm` (`rot 90°`, `F.Cu`).
  - For `U210` (`S-8252A_ablic.pdf` Fig. 14 & Table 11, p. 22), place matched input RC filters (`R1*C1 = R2*C2`, `R1 ≥ 150 Ω` for ESD, typ `470 Ω` / `0.1 µF`) directly adjacent to `VDD`, `VC`, and `VSS` (`BATT_MINUS`) on `B.Cu` right beneath `U210` (`C231`/`C232`), and route the `VM` sense resistor cleanly to `PACK_MINUS` across `Q210`/`Q211` without stray $I R$ drops.
  - For `U211` (`BQ29209_ti.pdf` `SLUSA52C`, `DRB0008B` `3.0 × 3.0 mm`, EP `1.65 × 2.4 mm`; pp. 15, 22–24), place `VC1` (Pin 2), `VC2` (Pin 1), and `VDD` (Pin 7) RC filters tightly at the IC pins to preserve `±25 mV` OV accuracy (`VDD` cap `C233` sits on `F.Cu` at `(15.50, 100.20) mm`, `3.30 mm` North of `U211`, strictly clear of `U211`'s `4×` embedded `Ø0.20 mm` `BATT_MINUS` POFV thermal vias so `0` cross-side via shorts occur!), physically separate `OUT` (Pin 8) high-current routing from `VC1`/`VC2` sense lines, and solder the `PWRPAD` ONLY to a local `BATT_MINUS` thermal island (NSMD preferred, `81%` EP stencil) to dissipate heat during `15 mA` internal cell balancing.
- *`U212` (`ADI MAX17261METD+T`, `19-100318` Rev. 0) + `R261` (`10 mΩ` `WSLP1206R0100FEA`):* `U212` (14-TDFN-EP, `3.0 × 3.0 mm`, `0.40 mm` pitch, EP `1.78 × 2.35 mm`) sits at `(13.50, 120.50) mm` (`F.Cu`), `6.18 mm ≤ 8.0 mm` from `R261` at `(19.50, 122.00) mm` (`F.Cu`, same layer). *STRICT KELVIN SENSING (pp. 12, 28–30 & Fig. 3):* Route `CSN` (Pin 7, system side of `R261`) and `CSPL`/`GND` (Pins 9/8, `PACK_MINUS` side of `R261`) as a dedicated, zero-via same-layer differential Kelvin pair emerging strictly from the *inner faces* of `R261`'s pads — never share these traces with high-current return paths. Tie `U212` EP directly to Pin 8 (`GND`), close `C_REG` (`0.47 µF`, Pin 11) directly to Pin 8 with minimal loop area, and run *only a single `GND` trace* from Pin 8/`C_REG` to the `R261` Kelvin pad. Keep the `0.1%` `CELLX` divider (`800 kΩ / 200 kΩ`, gated by `Q214` at `(13.50, 95.50) mm`) compact and away from `U213` `SW1`/`SW2`.

#_ch2-pair(
  "assets/ds_layout/pwr_usbc_bq29209_layout.png",
  "U211 — TI BQ29209 §11.2 (P. 15)",
  [Tight `VC1`/`VC2`/`VDD` RC filters; `PWRPAD` tied ONLY to `BATT_MINUS`.],
  "assets/ds_layout/pwr_usbc_max17261_kelvin.png",
  "U212 — ADI MAX17261 FIG. 3 (P. 29)",
  [Same-layer zero-via Kelvin `CSN`/`CSPL` from `R261` inner faces + single `C_REG` star `GND`.],
  [TI `BQ29209DRBR` (`SLUSA52C`) secondary battery protector layout and ADI `MAX17261` (`19-100318`) Kelvin current-sensing layout.],
  max-h: 2.15in,
) <fig-ch02-prot-gauge>

=== 2S NVDC Buck-Boost Charger (`U213` `BQ25798RQMR` HotRod + `L200`)

`U213` (`TI BQ25798RQMR`, `SLUSDV2C`, `RQM0029A` VQFN-HR-29 HotRod, `4.0 × 4.0 mm`, `0.40 mm` pitch, *NO central exposed thermal pad*, `R_θJA = 44.2 °C/W`, `R_θJB = 9.7 °C/W`, `Ψ_JT = 0.5 °C/W`; p. 8, pp. 148–150) is locked at `(22.50, 113.50) mm` (`F.Cu`), directly paired `6.00 mm ≤ 7.0 mm` West of `L200` (`Bourns SRP5030T-1R0M`, `1.0 µH`, `14 mΩ` max DCR, `7 A I_rms`, `11 A I_sat`, `5.7 × 5.2 × 2.8 mm` / `3.00 mm` max height, recommended land pattern `6.50 mm` span / `2.50 mm` gap / `1.8 mm` width; `SRP5030T_bourns.pdf` p. 1) at `(28.50, 113.50) mm` (`rot 90°`, `F.Cu` — relocated south out of the V3.6 `Y ∈ [55, 107] mm` battery bay). Follow TI's strict 7-priority layout hierarchy (pp. 139–140 Sec. 8.4.1–8.4.2 & Figs. 8-20/8-21):

1. *Priority `\#1` — `PMID`/`SYS` HF Hot Loops (CRITICAL):* Place `0.1 µF` ceramic caps on the *same layer (`F.Cu`)* immediately across `PMID–GND` (`C240` at `(20.50, 109.25) mm`, `4.70 mm` from `U213`) and `VSYS_RAW–GND` (`C249` at `(24.70, 117.70) mm`, `4.74 mm` from `U213`), backed immediately by `10 µF` bulk caps (`C241`/`C242` `PMID`, `C_PMID,eff ≥ 4 µF`; `C246` `VSYS_RAW`, `C_SYS,eff ≥ 6 µF`; p. 8, p. 139) to close both Fig. 8-20 high-frequency switching loops.
2. *Priority `\#2` — `SW1`/`SW2` & `BTST1`/`BTST2`:* To leave `F.Cu` unobstructed for Priority `\#1` caps, drop `SW1` and `SW2` via filled POFV vias directly under the HotRod leads to an inner/bottom routing path out to `L200`, keeping `SW1`/`SW2` copper compact to curb E/H-field radiation. Place `47 nF ≥ 10 V` `BTST1`/`BTST2` caps (`C243` `(22.50, 111.50)` / `C244` `(22.50, 115.50) mm` on `B.Cu` directly underneath `U213`) with vias on both sides (Fig. 8-21).
3. *Priority `\#3` — `REGN` Decoupling:* `4.7 µF 10 V` `BQ_REGN` cap `C245` sits directly West of `U213` at `(18.50, 113.50) mm` (`F.Cu`, `4.00 mm`) at Pin 5 with `≥ 2` vias to the internal `GND` plane stitched back to IC `GND`.
4. *Priority `\#4` & `\#5` — `VBUS` & `BAT` Caps:* Place `0.1 µF` closest to `VBUS` pins (2–3) backed by `2× 10 µF` (`C_VBUS,eff ≥ 2 µF`, `≥ 2` `GND` vias), and place `BAT` / `PACK_PLUS` decoupling (`C230` at `(22.50, 113.50) mm` `B.Cu` + `2× 10 µF` bulk, `C_BAT,eff ≥ 3 µF`) close to `BAT` pins (22–23).
5. *Priority `\#6` — HotRod Thermal & Current Vias (No Central EP):* Because `RQM0029A` has no center thermal pad, all `5 A` power currents and thermal dissipation exit through the large HotRod flip-chip leads (`GND`, `PMID`, `SYS`, `SW1`, `SW2`, `VBUS`, `BAT`); place dense parallel `Ø0.20 mm` POFV vias on all power/`GND` pours (`NSMD` pads preferred, `0.1 mm` stencil; pp. 148–150).
6. *Priority `\#7` — Quiet Analog Nodes:* Route `BATP` (Pin 18, `100 Ω` series to battery `+`) and `TS` (Pin 16, NTC divider) strictly away from `SW1`/`SW2`; bypass unused `SDRV` (Pin 24) with `1 nF 50 V` to `GND` (p. 5, p. 139).

#_ch2-pair(
  "assets/ds_layout/pwr_usbc_bq25798_hotloop.png",
  "U213 — BQ25798 FIG. 8-20 (P. 139)",
  [Buck-boost HF switching loops requiring same-layer `PMID`/`SYS` `0.1 µF` caps.],
  "assets/ds_layout/pwr_usbc_bq25798_layout.png",
  "U213 — BQ25798 FIG. 8-21 (P. 140)",
  [HotRod no-EP top pours, under-IC `SW1`/`SW2` vias & `B.Cu` `BTST` caps.],
  [TI `BQ25798RQMR` (`SLUSDV2C`) high-frequency current paths and reference HotRod PCB layout.],
  max-h: 2.25in,
) <fig-ch02-bq25798>

== Main System Bucks (`U221–U223`), Always-On LDO (`U220`) & Power Control (`U230–U232`)

=== Main System Buck Column (`U221` `+3V3_SYS`, `U222` `+1V8_SYS`, `U223` `+5V0_PERIPH`)

The three `VSYS`-fed synchronous bucks stack vertically along `X = 34.50 mm` (`F.Cu`) with their shielded inductors immediately East (`X = 40.00–41.50 mm`), keeping all switching energy inside `X ≤ 45.0 mm` well clear of the Zone 5/6 audio bays:

- *`U221` (`TI TPS62933DRLR`, `SLUSEA4D`, `+3V3_SYS`, `1.2 MHz`, `3 A`) + `L210` (`Bourns SRP5030T-2R2M`, `2.2 µH`, `35 mΩ` max DCR, `5.5 A I_rms`, `9 A I_sat`):* `U221` (SOT-583-8 `DRL0008A`, `1.60 × 2.10 mm`, no EP, `R_θJA = 60.2 °C/W` EVM vs `112.2 °C/W` JEDEC; p. 6) sits at `(34.50, 100.50) mm`, `7.00 mm` West of `L210` at `(41.50, 100.50) mm` (`F.Cu`). Place `U221`, `L210`, `VIN` caps (`C260` `(41.25, 96.50)`, `C261` `(31.20, 103.50) mm`), `SS` cap `C262` `(37.00, 100.50) mm`, `BST` network (`C263` `(31.20, 99.00)` + `R273` `(31.20, 101.20) mm`), `FB` divider (`R274` `(34.50, 96.50)` / `R275` `(37.75, 96.50) mm`), and `C_OUT` (`C264–C266`, bring-up jumper `R284` `(37.00, 107.50) mm`) on the *same layer (`F.Cu`)* with a `0.1 µF` ceramic cap immediately across `VIN–GND` (most critical EMI loop; p. 40 Fig. 12-1), wide `VIN`/`GND` pours stitched with dense thermal vias to achieve the `~60 °C/W` EVM thermal path, compact `SW` copper, `> 10 mil` traces on `BST`/`FB`/`SS`/`RT`, and a quiet Kelvin `VOUT` feedback sense trace routed from `C_OUT` on a lower/inner layer away from `SW` (pp. 40–41 Figs. 12-2/12-3).
- *`U222` (`+1V8_SYS`, `34.50, 107.50 mm`) & `U223` (`+5V0_PERIPH`, `34.50, 113.50 mm`) (`TI TPS629210DRLR`, `SLVSGE0B`, `2.5 MHz`, `1 A`) + `L211` / `L212` (`Wurth WE-MAPI 74438324022`, `2.2 µH`, `141 mΩ` max DCR, `2.45 A I_RP`, `57 MHz` SRF):* Both `DRL0008A` bucks (`R_θJA = 60 °C/W` EVM vs `120 °C/W` JEDEC; p. 5) pair `5.50 mm` West of `L211` `(40.00, 107.50) mm` and `L212` `(40.00, 113.50) mm` (`F.Cu`). At `2.5 MHz`, close `VIN` caps (`C272` `(37.50, 104.50) mm` for `U222`; `C274` `(33.20, 111.00)` & `C275` `(37.25, 111.50) mm` for `U223`) tightly across `VIN–GND`, keep `SW` islands minimal, place dense thermal vias adjacent to `GND`/`VIN`/`SW` pads (no central EP), and cluster `FB/VSET` dividers (`R278`/`R279` at `(31.00, 107.00/109.00) mm` for `U222`; `R281`/`R282` at `(34.50/37.80, 117.00) mm` for `U223`), output caps (`C273` `(40.00, 110.50)`; `C276`/`C277` `(42.00, 117.00)`/`(47.50, 113.00) mm`), and bring-up jumpers (`R285` `(46.00, 116.50)`, `R286` `(43.80, 113.50) mm`) tightly on `F.Cu` tapping `VOS`/`FB` cleanly at `C_OUT` (pp. 40–41 Fig. 11-1 & Sec. 11.2.1).

#_ch2-callout(
  kind: "fail",
  title: "STRICT UNDER-BODY KEEPOUT — L211 & L212 (WURTH 74438324022)",
  [
    Wurth `74438324022` (`Rev 003.001`, p. 1) specifies a `2512` (`2.5 × 2.0 × 1.2 mm` max) molded metal-alloy body sitting flush on the PCB with land pattern `2.8 mm` outer span, `1.1 mm` inner gap, and `2.3 mm` pad height, and explicitly mandates: *"No vias and traces in restricted area"* across the `1.1 × 2.3 mm` solder-resist zone directly between the pads under `L211` and `L212`. Keep `F.Cu` beneath both inductors `100%` free of vias, dogbones, and routing traces; use `100 µm` reference solder paste (pp. 1, 6, 8).
  ],
)

#_ch2-pair(
  "assets/ds_layout/pwr_usbc_tps62933_layout_top.png",
  "U221 — TPS62933 FIG. 12-2 TOP (P. 41)",
  [Same-layer `C_IN`/`L210`/`C_OUT`, compact `SW`, wide `VIN`/`GND` thermal pours.],
  "assets/ds_layout/pwr_usbc_tps62933_layout_bot.png",
  "U221 — TPS62933 FIG. 12-3 BOTTOM (P. 41)",
  [Quiet shielded `VOUT` Kelvin feedback trace returning from `C_OUT` away from `SW`.],
  [TI `TPS62933DRLR` (`SLUSEA4D`) top and bottom reference layouts for `+3V3_SYS` synchronous buck `U221`.],
  max-h: 2.15in,
) <fig-ch02-tps62933>

#_ch2-pair(
  "assets/ds_layout/pwr_usbc_tps629210_layout.png",
  "U222 / U223 — TPS629210 FIG. 11-1 (P. 40)",
  [`2.5 MHz` hot loop, pin-conduction thermal vias & `C_OUT`-tapped `VOS`/`FB`.],
  "assets/ds_layout/pwr_usbc_74438324022_land.png",
  "L211 / L212 — WURTH 74438324022 (P. 1)",
  [`2.8 mm` span, `1.1 × 2.3 mm` STRICT no-via / no-trace restricted zone.],
  [TI `TPS629210DRLR` (`SLVSGE0B`) `2.5 MHz` buck layout and Wurth `74438324022` land pattern with mandatory under-body keepout.],
  max-h: 2.05in,
) <fig-ch02-tps629210-wurth>

#_ch2-fig(
  "assets/ds_layout/pwr_usbc_srp5030t_land.png",
  [Bourns `SRP5030T` (`L200` `1.0 µH` charger inductor & `L210` `2.2 µH` `+3V3_SYS` buck inductor, p. 1) recommended land pattern: `6.50 mm` overall span, `2.50 mm` inner gap, `1.8 mm` pad width. Keep wide thermal copper on the non-`SW` terminal and compact copper on the `SW` terminal.],
  tag: "L200 / L210 — BOURNS SRP5030T RECOMMENDED LAND (P. 1)",
  max-h: 1.75in,
) <fig-ch02-srp5030t>

=== Always-On LDO (`U220` `TPS7A1633`), Ideal Diode (`U230`) & Power-Button / UVLO (`U231`/`U232`)

- *`U220` (`TI TPS7A1633DGNR`, `SBVS171F`, `+3V3_AON`, `5 µA I_q`, `100 mA`):* HVSSOP-8 PowerPAD (`DGN0008C`, `3.0 × 3.0 mm` body, `0.65 mm` pitch, EP land `2.0 × 3.0 mm`, `R_θJA = 66.2 °C/W`; p. 6, p. 35) at `(47.00, 107.50) mm` (`F.Cu`). *STRICT SAME-SIDE CAPACITOR RULE (p. 19 Sec. 9 & 10.1):* Place `C_IN` (`C255` `(44.20, 104.50)` `4.10 mm` & `C256` `(44.20, 110.25) mm` `3.92 mm`, `VSYS`) and `C_OUT` (`C257` `(50.50, 104.70)` `4.48 mm` & `C258` `(50.50, 110.30) mm` `4.48 mm`, `+3V3_AON`; `≥ 0.1 µF` IN / `≥ 2.2 µF` OUT, `10 µF` ceramic recommended) directly flanking `IN`, `OUT`, and `GND` pins on the *same side (`F.Cu`)* — *do NOT place `C_IN`/`C_OUT` on `B.Cu`* and avoid vias or long traces in the capacitor paths. Separate local input and output `GND` return copper, star-joining at the `GND` pin/PowerPAD (pp. 19–20 Fig. 22), and stitch the PowerPAD with filled `Ø0.2 mm` POFV vias (`0.55 / 1.1 mm` pitch; p. 35) to internal `GND` planes clear of hot switching components (`T_J ≤ 125 °C`).
- *`U230` (`TI LM66100DCKR`, `SLVSEZ8A`, `+3V3_AON_HOLD` Ideal Diode):* SC-70-6 (`DCK0006A`, `2.1 × 2.0 mm`, `0.65 mm` pitch, NSMD preferred; p. 21) placed at `(47.00, 100.50) mm` (`F.Cu`, `7.00 mm` North of `U220`). Use short wide copper pours on `VIN`, `VOUT`, and `GND` (p. 14 Fig. 23) with local `≥ 1 µF` input bypass and compact routing to the `R288` (`100 Ω`, `(47.00, 100.50) mm` `B.Cu`) / `C281` (`100 µF`, `(51.50, 93.50) mm` `F.Cu`) hold-up network (p. 13 Sec. 10).
- *`U231` (`TI TPS3700DDCR`, `SBVS187G`, 2S `VSYS` UVLO Window Detector):* SOT-23-6 Thin (`DDC0006A`) at `(28.50, 94.00) mm` (`F.Cu`). Place `0.1 µF` decoupling tight to `VDD`/`GND`, with precision `0.1%` `VSYS` divider resistors `R289` (`154 kΩ`, `(24.80, 93.20) mm`, `3.79 mm`) and `R290` (`10.0 kΩ`, `(24.80, 95.20) mm`, `3.89 mm`) immediately West on `F.Cu` adjacent to `INA+`/`INB-` with short guarded traces clear of buck `SW` nodes (pp. 18–19 Sec. 10.1–10.2 & Fig. 23).
- *`U232` (`ADI LTC2954ITS8-1`, `2954fb`, Pushbutton Controller):* TSOT-23-8 (`2.90 × 1.60 mm`) at `(36.00, 93.00) mm` (`F.Cu`, `7.57 mm` East of `U231`). Although `PB` withstands `±10 kV` HBM and `-6 V..33 V` transients, its local RC filter (`C287` `(39.80, 92.20) mm`, `3.88 mm` & `R291` `(39.80, 94.20) mm`, `3.98 mm`, both `F.Cu`) sits immediately East of `PB` (p. 13 Fig. 8); keep the `PB` node flux-clean with `< 2 µA` surface leakage (p. 14 Fig. 9). Protect `KILL` from `≥ 30 µs` glitches below `0.6 V` and keep `PDT` timing cap `C288` (`1 µF` for `6.48 s` forced-off, `(28.50, 97.00) mm` `F.Cu`) and `VIN` bypass directly beside `U232` with low-leakage `GND` returns (pp. 6, 12–13).

#_ch2-pair(
  "assets/ds_layout/pwr_usbc_tps7a16_layout.png",
  "U220 — TI TPS7A16 FIG. 22 (P. 20)",
  [Same-side `F.Cu` caps ONLY, zero cap-path vias, split IN/OUT `GND` star at EP.],
  "assets/ds_layout/pwr_usbc_lm66100_layout.png",
  "U230 — TI LM66100 FIG. 23 (P. 14)",
  [Wide low-inductance `VIN`/`VOUT`/`GND` pours & local hold-up caps.],
  [TI `TPS7A1633DGNR` (`SBVS171F`) always-on LDO layout and `LM66100DCKR` (`SLVSEZ8A`) ideal-diode layout.],
  max-h: 2.05in,
) <fig-ch02-u220-u230>

#_ch2-fig(
  "assets/ds_layout/pwr_usbc_tps3700_layout.png",
  [TI `TPS3700DDCR` (`SBVS187G`, p. 19 Fig. 23) window-detector layout for `U231` showing local `VDD` bypass and tight guarded `VSYS` sense divider placement away from buck `SW` nodes.],
  tag: "U231 — TI TPS3700 FIG. 23 LAYOUT SCHEMATIC (P. 19)",
  max-h: 1.90in,
) <fig-ch02-tps3700>

== Zone 4 Pad Definition, Thermal POFV & Stencil Summary

#eng_table(
  columns: (0.85fr, 1.15fr, 0.80fr, 1.25fr, 1.15fr),
  align: (left, left, center, left, left),
  text-size: 7.4pt,
  inset: (x: 4.0pt, y: 3.0pt),
  caption: [Cross-cutting land-pattern, solder-mask definition, POFV via, and stencil rules across Zone 4 power & USB-C silicon (`notes_pwr_usbc.json`).],
  [*RefDes*], [*Package / MPN*], [*Pad Mask*], [*Exposed Pad Net & POFV*], [*Critical Stencil / Keepout*],
  [`D200/D200B`], [`DRV0006A` (`TVS2200`)], [`NSMD`], [`GND` (`Ø0.2 mm` @ `1.1 mm`)], [`0.125 mm` stencil, `88%` EP],
  [`U200/U200B`], [`RUK0020B` (`TPD6S300A`)], [`NSMD`], [`GND` (`Ø0.2 mm` @ `0.6 mm`)], [`0.1 mm` stencil, `78%` EP],
  [`U201/U201B`], [`RSM0032B` (`TPS25751S`)], [`NSMD`], [`GND` (`3×3 Ø0.2 mm` @ `1.15 mm`)], [`0.1 mm` stencil, `77%` EP],
  [`U203`], [`36-SQFN` (`USB2513B`)], [`NSMD`], [`GND` (*sole `VSS`*, `4×4` POFV)], [`4.1 × 4.1 mm` EP mandatory],
  [`U211`], [`DRB0008B` (`BQ29209`)], [`NSMD`], [*`BATT_MINUS` ONLY* (isolated!)], [`0.125 mm` stencil, `81%` EP],
  [`U212`], [`14-TDFN` (`MAX17261`)], [`NSMD`], [`Pin 8 GND` (Kelvin star)], [Zero vias on `R261` Kelvin pair],
  [`U213`], [`RQM0029A` (`BQ25798`)], [`NSMD`], [No central EP (HotRod leads)], [`0.1 mm` stencil; dense lead POFV],
  [`U221–U223`], [`DRL0008A` (`TPS62933/210`)], [`NSMD`], [No central EP (pin conduction)], [Dense `VIN`/`GND` thermal vias],
  [`L211/L212`], [`WE-MAPI 2512` (`74438324022`)], [Standard], [No EP], [*Zero vias/traces* in `1.1 × 2.3 mm`],
  [`U220`], [`DGN0008C` (`TPS7A1633`)], [`NSMD`], [`GND` (`Ø0.2 mm` @ `0.55/1.1 mm`)], [*Same-side `F.Cu` caps ONLY*],
  [`U230`], [`DCK0006A` (`LM66100`)], [`NSMD`], [No EP], [Wide `VIN`/`VOUT`/`GND` pours],
) <tab-ch02-pad-summary>
