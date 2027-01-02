#import "template.typ": *

#chapter_header(
  0,
  "8-Layer Stackup, Mechanical Envelope & Master Floorplan",
  sheets: "All 23 Schematic Sheets (P01–P23) · PCB Zones Z0–Z6",
  summary: [
    System-wide physical foundation for the RA8 Revision 1.0 (`ra8-dap-ereader_rev1`) printed circuit board:
    the JLCPCB `JLC08161H-3313` 8-layer ENIG POFV stackup, KiCad/STEP/Enclosure V2.5 coordinate
    transformations, locked mechanical envelope (`47` datum items), master 6-zone floorplan across
    all `1,330` components (`F.Cu = 995`, `B.Cu = 335`, `0` overlaps, `0` cross-side THT/NPTH/via
    hits, `0` cross-side POFV thermal-EP `B.Cu` hits across `22` EP ICs), 3-tier height-budget map
    synced to Enclosure V3.6 (`86.0×52.0×6.80 mm` battery bay, `4.22 mm` net Z-clearance), the
    critical 14-part Master Non-GND Exposed Pad Warning Registry, all-8-layer RF antenna keepout
    zones, and the permanent No-Autorouter manual-routing policy.
  ],
) <ch00-stackup-floorplan>

== JLCPCB `JLC08161H-3313` 8-Layer ENIG POFV Stackup

The RA8 Revision 1.0 PCB is engineered on JLCPCB's impedance-controlled `JLC08161H-3313` 8-layer
symmetric FR-4 build (`112.0 × 154.0 mm`, `2.0 mm` corner radius, `1.60 mm` nominal thickness,
electroless nickel immersion gold (`ENIG`) surface finish, and epoxy-filled plated-over
via-in-pad (`POFV`)). Three uninterrupted internal ground reference planes (`In1.Cu`, `In3.Cu`,
`In5.Cu`) provide tightly coupled return paths for every high-speed digital bus, switching hot
loop, and low-noise analog signal, while isolating the `F.Cu` placement surface from internal
routing channels (`In2.Cu`, `In4.Cu`) and split power delivery islands (`In6.Cu`).

#eng_table(
  columns: (0.42fr, 1.05fr, 0.72fr, 0.72fr, 0.56fr, 0.52fr, 2.01fr),
  align: (center, left, center, right, center, center, left),
  text-size: 7.7pt,
  caption: [Exact JLCPCB `JLC08161H-3313` 8-layer ENIG POFV stackup extracted from `stackup_and_bounds.json` (`dielectric_constraints yes`, nominal `1.60 mm` class; raw layer sum `1.6712 mm` including solder mask).],
  [*Idx*], [*Layer*], [*Type / Mat.*], [*Thick (mm)*], [*$epsilon_r$*], [*$tan delta$*], [*Architectural Role & Routing Assignment*],
  [`M1`], [`F.Mask`], [Solder Mask], [`0.0100`], [—], [—], [Top solder mask (`ENIG` finish, SMD/NSMD pad openings)],
  [`L1`], [`F.Cu`], [Copper (`1 oz`)], [`0.0350`], [—], [—], [Primary placement (`995` parts, `173/173` TPs), hot loops, RF modules, showcase relays],
  [`D1`], [`Dielectric 1`], [Prepreg (FR4)], [`0.1000`], [`4.1`], [`0.02`], [Tight `0.100 mm` coupling from `F.Cu` to solid `In1.Cu` `GND` reference],
  [`L2`], [`In1.Cu`], [Copper (`0.5 oz`)], [`0.0152`], [—], [—], [*Solid Unified `GND` Plane* (unbroken under MCU, SDRAM, NOR, USB, clocks, Quiet Bay)],
  [`D2`], [`Dielectric 2`], [Core (FR4)], [`0.1500`], [`4.4`], [`0.02`], [Core isolation between `In1.Cu` `GND` and `In2.Cu` signal channel],
  [`L3`], [`In2.Cu`], [Copper (`0.5 oz`)], [`0.0152`], [—], [—], [Stripline High-Speed Signal Layer 1 (SDRAM, OSPI, CSI-2, SDIO, I2S — dual-GND referenced)],
  [`D3`], [`Dielectric 3`], [Prepreg (FR4)], [`0.1450`], [`4.1`], [`0.02`], [Prepreg coupling between `In2.Cu` signals and `In3.Cu` `GND`],
  [`L4`], [`In3.Cu`], [Copper (`0.5 oz`)], [`0.0152`], [—], [—], [*Solid Unified `GND` Plane* (mid-stack shield isolating upper digital from lower buses)],
  [`D4`], [`Dielectric 4`], [Core (FR4)], [`0.7000`], [`4.4`], [`0.02`], [Thick central structural FR-4 core (`0.700 mm`) providing flexural stiffness],
  [`L5`], [`In4.Cu`], [Copper (`0.5 oz`)], [`0.0152`], [—], [—], [Stripline Signal Layer 2 (orthogonal buses, control, I2C, EPD digital, audio control)],
  [`D5`], [`Dielectric 5`], [Prepreg (FR4)], [`0.1450`], [`4.1`], [`0.02`], [Prepreg coupling between `In4.Cu` signals and `In5.Cu` `GND`],
  [`L6`], [`In5.Cu`], [Copper (`0.5 oz`)], [`0.0152`], [—], [—], [*Solid Unified `GND` Plane* (shields `In6.Cu` split power islands & `B.Cu` from `In4.Cu`)],
  [`D6`], [`Dielectric 6`], [Core (FR4)], [`0.1500`], [`4.4`], [`0.02`], [Core isolation between `In5.Cu` `GND` and `In6.Cu` power islands],
  [`L7`], [`In6.Cu`], [Copper (`0.5 oz`)], [`0.0152`], [—], [—], [*Split Power Distribution Layer* (10 partitioned domain islands; zero RF overlap)],
  [`D7`], [`Dielectric 7`], [Prepreg (FR4)], [`0.1000`], [`4.1`], [`0.02`], [Tight `0.100 mm` coupling between `In6.Cu` power planes and `B.Cu`],
  [`L8`], [`B.Cu`], [Copper (`1 oz`)], [`0.0350`], [—], [—], [Display-side low-profile passives & sensors (`335` parts, `<= 1.1 mm` max height)],
  [`M2`], [`B.Mask`], [Solder Mask], [`0.0100`], [—], [—], [Bottom solder mask facing `VD1405-FOH` E-Ink panel],
) <tbl-ch0-stackup>

=== `In6.Cu` Split Power-Island Partitioning & KiCad `.kicad_dru` Rules

To prevent switching current return paths from injecting noise across voltage domains, `In6.Cu` is
partitioned into 10 non-overlapping regional power islands referenced directly against the solid
`In5.Cu` ground plane (`0.150 mm` dielectric spacing). None of the 10 islands intrude into either
RF antenna keepout rectangle.

#eng_table(
  columns: (1.20fr, 0.90fr, 0.90fr, 0.72fr, 2.28fr),
  align: (left, center, center, right, left),
  text-size: 7.7pt,
  caption: [Reference `In6.Cu` split power-island bounding boxes from `stackup_and_bounds.json` (KiCad coordinates, mm).],
  [*Power Net Island*], [*$X$ Span (mm)*], [*$Y$ Span (mm)*], [*Area ($"mm"^2$)*], [*Served Zone(s) & Isolation Role*],
  [`+3V3_SYS`], [`28.2 .. 77.0`], [`1.0 .. 38.0`], [`1,805.6`], [Zone 1 EPD/touch/camera rails (east of `U309` RF keepout)],
  [`+3V3_RADIO`], [`1.0 .. 26.0`], [`9.3 .. 42.0`], [`817.5`], [Zone 1 `ESP32-C6` & radio power (starts strictly south of `Y = 8.6` keepout)],
  [`+3V3_AUDIO_DIG`], [`83.0 .. 111.0`], [`12.9 .. 64.0`], [`1,430.8`], [Zone 5 `XU316`, `FSC-BT1058`, clocks (starts strictly south of `Y = 12.2` keepout)],
  [`+3V3_AON`], [`1.0 .. 24.0`], [`46.0 .. 102.0`], [`1,288.0`], [Zone 2 always-on buttons, Hall sensor, microSD control & UVLO],
  [`+3V3_MCU`], [`41.0 .. 57.5`], [`65.5 .. 82.5`], [`280.5`], [Zone 3 `U1` `RA8P1` core/I/O supply island directly beneath 289-BGA],
  [`+5V0_AUDIO`], [`83.0 .. 111.0`], [`68.1 .. 87.8`], [`551.6`], [Zone 5 quiet post-LDO positive analog rail (`ES9039Q2M` / `OPA1612`)],
  [`-5V0_AUDIO`], [`83.0 .. 111.0`], [`88.5 .. 100.3`], [`330.4`], [Zone 5/6 quiet post-LDO negative analog rail (`OPA1612` / `OPA1622` EP)],
  [`VSYS`], [`1.0 .. 55.0`], [`108.0 .. 153.0`], [`2,430.0`], [Zone 4 `2S` NVDC primary power trunk (`BQ25798` -> bucks / USB-C)],
  [`+12V0_HP`], [`58.2 .. 111.0`], [`101.0 .. 126.8`], [`1,362.2`], [Zone 6 positive desktop headphone amplifier rail (`OPA1656` / `BUF634A`)],
  [`-12V0_HP`], [`58.2 .. 111.0`], [`127.5 .. 153.0`], [`1,346.4`], [Zone 6 negative headphone rail (plus isolated `-12V0_HP` EP thermal pours)],
) <tbl-ch0-in6-islands>

All subsequent manual routing is bound by the custom rules encoded in `ereader/ereader_rev1.kicad_dru`:
- *JLCPCB 8-Layer POFV Minimum Geometry:* minimum trace width `0.09 mm`, minimum copper-to-copper clearance `0.10 mm`, minimum hole-to-hole spacing `0.20 mm`, and minimum hole-to-copper clearance `0.15 mm`.
- *`EPD_HV` High-Voltage Creepage (`+22 V / -20 V`, `42.2 V` peak differential):* mandatory `0.40 mm` minimum clearance across all `EPD_HV` nets, with a priority-10 `0.15 mm` package-pitch pad/pin-exit exemption restricted strictly to pads belonging to the same footprint or `U300` (`TPS651851RSLR`) and `J300` (`FH34SRJ-34S`) pin exits.

== Coordinate Systems & Enclosure V2.5 Mechanical Envelope

Every placement coordinate in `placement_spec.json` is anchored to `mechanical_constraints.json`
(`schema_version 2.7.0`) so that KiCad PCB layout, 3D STEP exports, and the CNC `Al 6061` Enclosure
V2.5 assembly share an exact, zero-drift mathematical datum.

#math_proof_box("KiCad PCB, STEP & Enclosure V2.5 CAD Coordinate Transformations", [
  Let $(X_"kicad", Y_"kicad") in [0, 112.0] times [0, 154.0] " mm"$ denote KiCad PCB coordinates
  with origin $(0, 0)$ at the top-left corner, $+X$ rightward, and $+Y$ downward.
  - *KiCad STEP 3D Frame* (origin at KiCad $(0, 0)$ on the `B.Cu` surface):
    $ X_"step" = X_"kicad" in [0, 112.0], quad Y_"step" = -Y_"kicad" in [-154.0, 0], quad Z_"step" in [0, +1.60] " mm" $
    where $Z_"step" = 0$ is `B.Cu` and $Z_"step" = +1.60 " mm"$ is `F.Cu`.
  - *Enclosure V2.5 Mechanical CAD Frame* (`Ry(180 deg)` datum; $+Z$ front E-Ink display, $-Z$ rear CNC aluminum chassis & PMMA window):
    $ X_"cad" = 56.0 - X_"kicad", quad Y_"cad" = 77.0 - Y_"kicad" $
    with `F.Cu` facing $-Z$ (rear window / battery bay) at $Z_"cad" = 16.00 " mm"$ and `B.Cu` facing $+Z$ (front E-Ink panel) at $Z_"cad" = 17.60 " mm"$.
])

#eng_table(
  columns: (1.45fr, 1.55fr, 2.00fr),
  align: (left, left, left),
  text-size: 7.8pt,
  caption: [Enclosure V2.5 mechanical envelope, subsystem geometry, and port Z-datum specifications from `mechanical_constraints.json`.],
  [*Mechanical Parameter*], [*Exact Specification*], [*Placement / Clearance Implication*],
  [PCB Outline & Corners], [`112.0 × 154.0 × 1.60 mm`, `R2.0 mm`], [`17,248.0 mm²` single-side area; `0.45 mm` edge setback],
  [Enclosure V2.5 Outer Shell], [`123.0 × 172.0 × 23.3 mm` (`Al 6061`)], [`X ∈ [-61.5, 61.5]`, `Y ∈ [-82.0, 90.0]`, `Z_split = 18.9 mm`],
  [RF Dielectric Radome Split], [`Y_cad >= 63.5 mm` (`Y_kicad <= 13.5 mm`)], [Top crown window aligns over `U309` & `U405` antennas],
  [Rear Audio Showcase Window], [Vapor-polished clear PMMA (`IOR 1.49`)], [Exposes Zone 6 `6× G6K-2F-Y` relays & gold audio bay],
  [E-Ink Display (`VD1405-FOH`)], [`101.8 × 138.4 × 1.94 mm` (`ED060KHE`)], [Active `90.584 × 122.356 mm`, CAD `(0.0, -6.2)`; bounds `B.Cu <= 1.1 mm`],
  [2S1P LiPo Battery Bay (V3.6)], [`3500 mAh`, `86.0 × 52.0 × 6.80 mm`], [CAD `(2.0, -4.0)` -> KiCad `X ∈ [11.0, 97.0]`, `Y ∈ [55.0, 107.0]`; `4.22 mm` net Z-clearance],
  [Battery Armor & Pad Stack], [`0.6 mm` Al plate + `0.8 mm` Kapton/Poron], [`0.05 mm` Kapton + `0.75 mm` Poron; `1.68 mm` swell, `3.0 mm` design cap (`4.22 mm` V3.6 net), `0` THT pins in bay (`L200`/`TP1`/`TP2` outside bay)],
  [Camera (`SC1223` / `IMX708`)], [`25.0 × 24.0 × 11.5 mm`, M2 `21.0 × 12.5`], [Lens CAD `(41.0, 42.0)`, flash `(25.5, 42.0)` (`D306` KiCad `30.5, 35.0`)],
  [Chassis Thermal Budget], [`R_θCA = 4.8 K/W`, `T_case <= 55.0 °C`], [`1.0 mm` electrically insulating TIM pad (`U429–U436`, `U437`, `U213`)],
  [Port Center Elevations ($Z_"cad"$)], [`J200/B = 14.42`, `J401 = 13.45`, `J402 = 12.52 mm`], [`J100 = 15.05`, `SW300–305 = 15.10`, `MK400 = 18.25 mm` (`0.5 mm` Shore 40A gasket)],
) <tbl-ch0-mech-env>

A total of *47 mechanical envelope items* are locked identically to `mechanical_constraints.json`
in `placement_spec.json`: `4` corner M2.5 mounting holes (`MH1–MH4` at `(4, 4)`, `(108, 4)`,
`(4, 150)`, `(108, 150)`), `6` board-edge I/O ports (`J200`, `J200B`, `J401`, `J402`, `J100`,
`MK400`), `6` left-edge tactile switches (`SW300–SW305`), `4` display/camera FPC/ZIF connectors
(`J300`, `J301`, `J302`, `J304`), `3` optical/magnetic sensors (`D306`, `U321`, `U322`), `2` RF
modules (`U309`, `U405`), `10` chassis-coupled thermal-zone ICs (`U429–U436`, `U437`, `U213`), and
`12` major anchor ICs and tall components (`U1`, `U100`, `U101`, `J201`, `J1`, `K400–K404`, `C42`,
`L1`).

== Master Floorplan Overview & Six-Zone Partitioning

Across the `17,248.0 mm²` single-side PCB footprint, the `1,330` netlist components occupy
`13,961.4 mm²` of aggregate courtyard area (`80.9%` of one side). To achieve zero courtyard
overlaps, zero cross-side THT/NPTH/via pad hits, and zero cross-side POFV thermal-EP `B.Cu` hits
(`22` EP ICs) while preserving strict routing corridors and `100%` front-side bench probing
(`173/173` test points on `F.Cu`), `995` components (`12,443.99 mm²`, `72.15%` area) reside on
`F.Cu` and `335` low-profile passives, ESD diodes, and front-bezel sensors (`1,517.38 mm²`,
`8.80%` area) reside on `B.Cu`.

#chip_figure_single(
  "assets/diagrams/floorplan_master_overview.png",
  [Master RA8 Revision 1.0 V2.1 dual-sided PCB floorplan (`F.Cu` rear/battery/showcase side with `995` components and `B.Cu` display side with `335` low-profile components), showing all six functional zones (`Z1`–`Z6`), V3.6 battery bay envelope (`86.0×52.0 mm`, KiCad `Y ∈ [55, 107]`, `4.22 mm` net Z-clearance), both all-8-layer RF antenna keepout rectangles, zero courtyard overlaps, and zero cross-side THT/POFV hits.],
  tag: "MASTER FLOORPLAN OVERVIEW · F.Cu (995 PARTS) & B.Cu (335 PARTS)",
  max_height: 4.35in,
) <fig-ch0-master-floorplan>

#eng_table(
  columns: (0.95fr, 0.50fr, 0.48fr, 0.48fr, 0.92fr, 0.92fr, 1.75fr),
  align: (left, right, right, right, center, center, left),
  text-size: 7.6pt,
  caption: [Master PCB zone allocation summary from `placement_spec.json` (`v2.0.0` V2.1: `1,330` total components across `Z0`–`Z6`, `0` unplaced, `0` courtyard overlaps, `0` cross-side THT/POFV hits).],
  [*Zone ID*], [*Total*], [*`F.Cu`*], [*`B.Cu`*], [*$X$ Span (mm)*], [*$Y$ Span (mm)*], [*Subsystem Scope & Primary Silicon*],
  [`Z0_BOARD`], [`4`], [`4`], [`0`], [`4.0 .. 108.0`], [`4.0 .. 150.0`], [Corner M2.5 mounting holes (`MH1`–`MH4`)],
  [`Z1_TOP_RF_DISP`], [`216`], [`216`], [`0`], [`3.0 .. 78.5`], [`4.8 .. 50.0`], [`ESP32-C6` (`U309`), `TPS651851` (`U300`), `J300–J302` FPCs, `2× TPS61165`, `J304` CSI-2 & `TPS61052` flash],
  [`Z2_LEFT_IO`], [`95`], [`80`], [`15`], [`2.0 .. 77.0`], [`6.0 .. 138.5`], [`J100` microSD + `ESD441`, `SW300–SW305` buttons, `LIS2DTW12`, `OPT4001` (`U321`), `DRV5032` (`U322`)],
  [`Z3_MCU_MEM`], [`125`], [`65`], [`60`], [`28.5 .. 77.0`], [`40.0 .. 87.5`], [`RA8P1` 289-BGA (`U1`) + `B.Cu` `VCL` caps, `L1`/`C42`, `Y1`/`Y2`, `U100` SDRAM, `U101` NOR, `J1` SWD, `TP1`/`TP2`],
  [`Z4_PWR_USBC`], [`414`], [`253`], [`161`], [`1.5 .. 74.0`], [`58.0 .. 152.0`], [`J200/B` USB-C PD 3.1 + `TMUXHS221F` + `TPS25751S` + `USB2512B`, `J201` + `BQ25798`/`L200` + `MAX17261`, main bucks & UVLO],
  [`Z5_AUDIO_DIG_DAC`], [`210`], [`170`], [`40`], [`60.0 .. 110.5`], [`11.0 .. 92.0`], [`FSC-BT1058` (`U405`), `XU316` (`U400`), `Y401/Y402`, `U418/U419` north-edge switchers, `ES9039Q2M`, `LT3045/3094`, `OPA1612`],
  [`Z6_HP_JACKS`], [`266`], [`207`], [`59`], [`34.0 .. 110.5`], [`52.5 .. 152.5`], [`2× OPA1622`, `2× OPA1656`, `8× BUF634AIDDAR`, `LT8582`/`L407–409`, `6× G6K-2F-Y`, guard comparators, `J401/J402`, `TLV320ADC5120`, `MK400`],
  [*Board Total*], [*`1,330`*], [*`995`*], [*`335`*], [`1.5 .. 110.5`], [`4.8 .. 152.5`], [*100% Netlist Parity · `173/173` TPs on `F.Cu` · `0` Overlaps · `0` THT/POFV Hits*],
) <tbl-ch0-zone-summary>

== Three-Tier Component Height-Budget Map

Because the PCB is sandwiched between the front glass-substrate `VD1405-FOH` E-Ink display (`+Z`)
and the rear `2S1P` LiPo battery / vapor-polished PMMA showcase window (`-Z`), component height
is enforced across three hard geometric tiers defined in `mechanical_constraints.json` and
`mechanical/build_enclosure.py` (Enclosure V3.6):

#eng_table(
  columns: (1.25fr, 0.85fr, 1.35fr, 2.55fr),
  align: (left, center, left, left),
  text-size: 7.8pt,
  caption: [Three-tier Z-height envelope governing `B.Cu` display clearance, `F.Cu` V3.6 battery bay clearance, and `F.Cu` rear showcase window clearance.],
  [*Board Region / Side*], [*Max Height*], [*Coordinate Envelope*], [*Permitted Component Classes & Verification Basis*],
  [`B.Cu` (Display Side, `+Z`)], [`<= 1.1 mm`], [Full board (excl. RF keepouts)], [`335` parts verified: `230× R_0603`, `91× C_0603`, `7× ESD441` (`DPY0002A`), `4× R_0805`, `1× C_0402`, `U321` (`OPT4001`, `0.60 mm`), `U322` (`DRV5032`, `1.12 mm` max — sits at `X = 4.50 mm`, outboard of `VD1405-FOH` `X_min = 5.10 mm` inside `1.60 mm` midframe gap). *Zero* `C_0805` caps, inductors, connectors, TPs, or POFV EP hits (`0` violations).],
  [`F.Cu` Under V3.6 Battery Bay (`-Z`)], [`<= 3.0 mm` (`4.22 mm` net)], [KiCad `X ∈ [11.0, 97.0]`, `Y ∈ [55.0, 107.0]`], [V3.6 `86.0×52.0×6.80 mm` battery at CAD `(2.0, -4.0)` provides `4.22 mm` net Z-clearance after swell (`0.8 mm` Kapton/Poron pad, `0` THT pins). `C42` (`Y = 52.5`), `L200` (`28.5, 113.5`), `TP1` (`68.0, 40.0`), and `TP2` (`68.0, 45.0`) all sit strictly *outside* the bay; `C_1210` (`<= 2.80 mm`) and `L210` (`3.00 mm`) clear `4.22 mm` with `>= 1.22 mm` margin.],
  [`F.Cu` Rear Window / Audio Bay (`-Z`)], [`<= 6.5 mm`], [Lower-right showcase bay & board perimeter], [Houses `6× Omron G6K-2F-Y` showcase relays (`Y = 120.5`), `J401` (`3.5 mm`), `J402` (`4.4 mm`), `L407/L408/L409` `XGL4030` (`3.0 mm` H), and `8× BUF634AIDDAR` thermal spreader (`1.0 mm` insulating TIM).],
) <tbl-ch0-height-map>

== Master Non-GND Exposed Pad & Isolated Return Warning Table (14 Parts)

#callout(
  title: "CRITICAL ASSEMBLY & ROUTING HAZARD — 14 NON-GND EXPOSED PADS / ISOLATED RETURNS",
  kind: "fail",
)[
  Fourteen active ICs on RA8 Revision 1.0 have exposed thermal pads (or isolated battery-pack return
  pins) that are *NOT* at system `GND` potential. Connecting any of these pads or thermal via arrays
  to the `In1.Cu`/`In3.Cu`/`In5.Cu` unified `GND` planes — or using an electrically conductive TIM
  pad against the `Al 6061` chassis — will create a direct dead short across `-16 V`, `-5.5 V`,
  `-5.0 V`, `-12.0 V`, or the `2S` LiPo pack protection FETs. Every pad below MUST connect *only* to
  its designated net island with anti-pad clearance on all `GND` planes.
]

#eng_table(
  columns: (0.62fr, 0.96fr, 0.96fr, 0.94fr, 1.32fr, 1.20fr),
  align: (left, left, left, center, left, left),
  text-size: 7.3pt,
  caption: [Master Non-GND Exposed Pad & Isolated Return Warning Registry covering all 14 parts from `placement_spec.json` (`100%` live KiCad footprints and coordinates).],
  [*RefDes*], [*MPN*], [*Mandatory EP / Return Net*], [*KiCad `(X, Y)` / Rot / Side*], [*Live Package / Thermal Via Rule*], [*Datasheet Citation & Hazard*],
  [`U300`], [`TPS651851RSLR`], [*`VN_N16V (-16 V)`*], [`(42.5, 16.5)` `0°` `F`], [`TI_VQFN-48-1EP` (`4.2×4.2 mm`); POFV vias ONLY to `VN_N16V` pour], [`SLVSAQ8G` pp. 5–7, 50–52; shorts `-16 V` rail if tied to `GND`],
  [`U421`], [`LT3094EMSE`], [*`-5V5_AUDIO_PRE`*], [`(105.0, 74.5)` `0°` `F`], [`MSOP-12-1EP`; `2×3` POFV vias to `-5V5_AUDIO_PRE` (`>= 0.30 mm` to `GND`)], [`ch08_audio_dac_iv.typ`; Pin 13 `EP_IN` is negative LDO input],
  [`U425`], [`OPA1622IDRCR`], [*`-5V0_AUDIO`*], [`(67.5, 97.0)` `0°` `F`], [`Texas_S-PVSON-N10`; `Ø0.2 mm` POFV vias to `-5V0_AUDIO` (`VEE`)], [`SBOS727B` pp. 3, 26; Pin 11 EP internally connected to `V-`],
  [`U426`], [`OPA1622IDRCR`], [*`-5V0_AUDIO`*], [`(67.5, 105.0)` `0°` `F`], [`Texas_S-PVSON-N10`; `Ø0.2 mm` POFV vias to `-5V0_AUDIO` (`VEE`)], [`SBOS727B` pp. 3, 26; Pin 11 EP internally connected to `V-`],
  [`U429`], [`BUF634AIDDAR`], [*`-12V0_HP`*], [`(76.2, 97.0)` `90°` `F`], [`SOIC-8-1EP` PowerPAD; `13× Ø0.254 mm` POFV vias solid to `-12V0_HP`], [`SBOS948F` Fig. 11-1 p. 22; insulating TIM (`> 5 kV/mm`) mandatory],
  [`U430`], [`BUF634AIDDAR`], [*`-12V0_HP`*], [`(82.4, 97.0)` `90°` `F`], [`SOIC-8-1EP` PowerPAD; `13× Ø0.254 mm` POFV vias solid to `-12V0_HP`], [`SBOS948F` Fig. 11-1 p. 22; `>= 0.25 mm` from `GND`/`+12V0_HP`],
  [`U431`], [`BUF634AIDDAR`], [*`-12V0_HP`*], [`(88.6, 97.0)` `90°` `F`], [`SOIC-8-1EP` PowerPAD; `13× Ø0.254 mm` POFV vias solid to `-12V0_HP`], [`SBOS948F` Fig. 11-1 p. 22; Pin 1=`BW`, Pin 4=`V-`, Pin 9=`EP`],
  [`U432`], [`BUF634AIDDAR`], [*`-12V0_HP`*], [`(94.8, 97.0)` `90°` `F`], [`SOIC-8-1EP` PowerPAD; `13× Ø0.254 mm` POFV vias solid to `-12V0_HP`], [`SBOS948F` Fig. 11-1 p. 22; 360° solid pour (no spokes)],
  [`U433`], [`BUF634AIDDAR`], [*`-12V0_HP`*], [`(76.2, 110.0)` `90°` `F`], [`SOIC-8-1EP` PowerPAD; `13× Ø0.254 mm` POFV vias solid to `-12V0_HP`], [`SBOS948F` Fig. 11-1 p. 22; lower-row L-channel buffer],
  [`U434`], [`BUF634AIDDAR`], [*`-12V0_HP`*], [`(82.4, 110.0)` `90°` `F`], [`SOIC-8-1EP` PowerPAD; `13× Ø0.254 mm` POFV vias solid to `-12V0_HP`], [`SBOS948F` Fig. 11-1 p. 22; lower-row L-channel buffer],
  [`U435`], [`BUF634AIDDAR`], [*`-12V0_HP`*], [`(88.6, 110.0)` `90°` `F`], [`SOIC-8-1EP` PowerPAD; `13× Ø0.254 mm` POFV vias solid to `-12V0_HP`], [`SBOS948F` Fig. 11-1 p. 22; lower-row R-channel buffer],
  [`U436`], [`BUF634AIDDAR`], [*`-12V0_HP`*], [`(94.8, 110.0)` `90°` `F`], [`SOIC-8-1EP` PowerPAD; `13× Ø0.254 mm` POFV vias solid to `-12V0_HP`], [`SBOS948F` Fig. 11-1 p. 22; lower-row R-channel buffer],
  [`U210`], [`S-8252AAG-M6T1U`], [*`BATT_MINUS (VSS)`*], [`(10.5, 103.5)` `0°` `F`], [`SOT-23-6` (no EP; isolated `BATT_MINUS` local return island only)], [`S-8252A` datasheet; tying to `GND` bypasses 2S pack protection FETs],
  [`U211`], [`BQ29209DRBR`], [*`BATT_MINUS (PWRPAD)`*], [`(15.5, 103.5)` `0°` `F`], [`Texas_DRB0008A` (SON-8-1EP); PowerPAD tied ONLY to `BATT_MINUS`], [`BQ29209` datasheet; tying to `GND` bypasses 2S OV/balance guard],
) <tbl-ch0-non-gnd-ep>

== RF All-8-Layer Antenna Keepout Rules

Both 2.4 GHz wireless modules are positioned at opposite upper corners of the board beneath the
Enclosure V2.5 dielectric radome (`Y_cad >= 63.5 mm`, corresponding to `Y_kicad <= 13.5 mm`),
achieving `75.76 mm` center-to-center RF coexistence spacing (`+25.76 mm` margin beyond the `50.0 mm`
minimum target). All eight copper layers (`F.Cu`, `In1.Cu`–`In6.Cu`, `B.Cu`), ground pours, signal
traces, vias, and components (on both `F.Cu` and `B.Cu`) are strictly excluded from the two keepout
rectangles tabulated below.

#eng_table(
  columns: (1.25fr, 0.90fr, 0.90fr, 0.85fr, 0.72fr, 1.38fr),
  align: (left, center, center, center, center, left),
  text-size: 7.8pt,
  caption: [All-8-layer RF antenna keepout rectangles from `stackup_and_bounds.json` and `placement_spec.json` (`0` placement violations).],
  [*Keepout Name*], [*$X$ Span (mm)*], [*$Y$ Span (mm)*], [*Size (mm)*], [*Layers*], [*Grounding & Shielding Rule*],
  [`U309_ESP32_C6_ANT`], [`7.5 .. 27.5`], [`1.0 .. 8.6`], [`20.0 × 7.6`], [`ALL 8`], [`>= 9` EP `GND` vias under module shield; unbroken `GND` south of `Y = 8.6`; `0` parts],
  [`U405_FSC_BT1058_ANT`], [`81.4 .. 104.6`], [`1.5 .. 12.2`], [`23.2 × 10.7`], [`ALL 8`], [`<= 3.0 mm` `GND` stitching via fence around module ground perimeter; Pin 3 `NC`; `0` parts],
) <tbl-ch0-rf-keepouts>

== Mandatory NO-AUTOROUTER Policy & Manual Routing Discipline

#callout(
  title: "PERMANENT ENGINEERING POLICY — ZERO AUTOROUTERS / STRICTLY MANUAL ROUTING",
  kind: "warn",
)[
  *All 7 legacy PCB autorouting and automated board-generation scripts and compiled artifacts have
  been permanently deleted from the RA8 repository and workspace* (including the four git-tracked
  legacy files `scripts/route_pcb.py`, `scripts/build_pcb.py`, `scripts/astar_pf_native.c`, and
  `scripts/astar_pf_native.py`). The `scripts/` directory now contains *zero* PCB placement or
  copper-routing generators — only electrical/netlist/BOM checkers (`check_*.py`) and 3D/documentation
  asset utilities.
]

Heuristic autorouters are permanently prohibited on `ereader_rev1` for five architectural reasons:
1. *14 Non-GND Exposed Pads & Isolated Returns:* automated plane/via tools routinely short negative-rail PowerPADs (`VN`, `-5V5_AUDIO_PRE`, `-5V0_AUDIO`, `-12V0_HP`) or `BATT_MINUS` islands into `In1/In3/In5` `GND`.
2. *Switching Hot Loops & Kelvin Sensing:* `BQ25798` HotRod (`U213`), `TPS651851` (`U300`), `LT8582` (`U437`), `TPS63700` (`U419`), `MAX17261` (`R261`), and `INA180A2` (`R530`) require hand-sculpted copper polygons and via-free inner-pad differential Kelvin pairs.
3. *High-Voltage `EPD_HV` Creepage & Audio Isolation:* `42.2 V` EPD rails (`0.40 mm` creepage) and the `< 1 µVrms` Quiet Analog Bay single star-ground beneath `U415` (`ES9039Q2M`) require deterministic manual return-path engineering.
4. *Controlled Impedance & Length Matching:* `133 MHz` 16-bit SDRAM, `133 MHz` Octal-DDR NOR, `100 Ω` MIPI CSI-2, `90 Ω` USB 2.0 HS, and `50 Ω` `50 MHz` SDIO (`±1.27 mm`) require clean manual differential/meander routing over unbroken `In1`/`In3` planes.
5. *Zero-Drift Traceability:* `docs/pcb_placement_plan/placement_spec.json` freezes all `1,330` component placements; *every future copper track, via, and zone pour in `ereader/ereader_rev1.kicad_pcb` MUST be authored manually in KiCad PCB Editor* and verified against Chapter 6.
