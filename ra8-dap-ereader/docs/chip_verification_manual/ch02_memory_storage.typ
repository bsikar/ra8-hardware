#import "template.typ": *

#chapter_header(
  2,
  "External Memory & Removable Storage",
  sheets: "P06–P08 (sdram, nor_flash, microsd)",
  summary: [
    Pin-level netlist provenance, vendor datasheet verification, first-principles timing/power/impedance proofs, Ngspice transient validation, bench testability (`TP100–TP106`), and 8-layer PCB DFM sign-off for the three-tier external memory and removable storage subsystem: `64 MiB` 16-bit parallel SDRAM (`U100`, `IS42S16320F-6BLI`), `64 MiB` 3.0 V Octal xSPI NOR Flash (`U101`, `IS25LX512M-JHLE` — with explicit ISSI `Rev.0C` p.6/pp.93–94 `B2=C`/`C2=S#` proof and `R163` `10 kΩ` `OM_0_DQS` pull-down), and the hardware-interlocked, back-power-proof `SDHI1` microSD subsystem (`J100`, `U102–U107`, `D100–D106`, including the Rev 1 bare-card O-ring plug vs. Rev 2 tray-eject ECO analysis).
  ],
) <ch02-memory-storage>

== Memory Hierarchy & Subsystem Architecture

The RA8 Revision 1.0 compute core (`U1`, `R7KA8P1KFLCAC#UC0`) requires three distinct external memory tiers that cannot be satisfied by on-chip `1 MiB` MRAM and `2 MiB` SRAM alone:

1. *High-Bandwidth Volatile Framebuffer & Working RAM (Sheet P06, `sdram.kicad_sch`):* A `512 Mbit` (`64 MiB`, `32M × 16`) `3.3 V` parallel SDRAM (`U100`, `IS42S16320F-6BLI`, `166 MHz CL3` silicon clocked up to `133 MHz` by the `RA8P1` external SDRAM controller) holds dual E-Ink `GLCDC` framebuffers, Ethos-U55 NPU inference tensors, and lossless FLAC/DSD decode ring buffers.
2. *Non-Volatile XIP Code, Font & Waveform Store (Sheet P07, `nor_flash.kicad_sch`):* A `512 Mbit` (`64 MiB`) `3.0 V` Octal xSPI NOR flash (`U101`, `IS25LX512M-JHLE`, `133 MHz` SDR/DDR with `DQS` capture strobe and on-chip ECC) stores XIP firmware images, E-Ink `.wbf` temperature lookup tables, typography packs, and dictionaries while running natively on `+3V3_MCU` without level shifters.
3. *User-Removable Media Library (Sheet P08, `microsd.kicad_sch`):* A board-edge push-push microSD socket (`J100`, `DM3AT-SF-PEJM5`) on `SDHI1` (`4-bit`, up to `50 MHz` High-Speed) holds up to `2 TB` of user e-books and hi-res audio. Because hot-plugged cards can latch up, demand `< 50 ms` cold power cycles (`< 0.3 V`), and suffer back-powering through ESD clamp diodes if `SDHI1` pins remain high while card `VDD = 0 V`, Sheet P08 wraps `J100` in a five-stage hardware guard chain: `U102` (`TPS22950CDDCR` `0.50 A` load switch + `R143 = 330 Ω` bleed), `U103` (`TPS3808G30DBVR` `2.79 V / 20 ms` supervisor), `U104`/`U105` (`SN74LVC1G97DBVR` glitch-free AND interlocks), `U106`/`U107` (`TMUX1511RSVR` `I_off` bus isolators), and `D100–D106` (`ESD441DPYR` `±30 kV` TVS array).

#eng_table(
  columns: (0.68fr, 1.15fr, 0.42fr, 0.72fr, 1.25fr, 0.78fr),
  align: (left, left, center, left, left, center),
  text-size: 7.5pt,
  inset: (x: 4.0pt, y: 3.2pt),
  caption: [Chapter 2 complete active silicon, connector, and protection inventory across Sheets P06–P08.],
  [*RefDes*], [*MPN (BOM Locked)*], [*Pg*], [*Rail(s)*], [*Primary Role & Verified Margin*], [*Verdict*],
  [`U100`], [`IS42S16320F-6BLI`], [`P06`], [`+3V3_MCU`], [`64 MiB` `×16` SDRAM (`166 MHz` rated vs `133 MHz` host, `+25%` clk margin)], [#verdict_badge("PASS")],
  [`U101`], [`IS25LX512M-JHLE`], [`P07`], [`+3V3_MCU`], [`64 MiB` Octal NOR (`Rev.0C` p.6 `B2=C`/`C2=S#`, `10× 30 Ω 0.1%` term + `R163` `10 kΩ` DQS PD)], [#verdict_badge("PASS")],
  [`J100`], [`DM3AT-SF-PEJM5`], [`P08`], [`+3V3_SD`], [Push-push microSD (`MP2/MP4` CD, Rev 1 O-ring plug / Rev 2 tray ECO)], [#verdict_badge("PASS (ECO)")],
  [`U102`], [`TPS22950CDDCR`], [`P08`], [`+3V3_SYS` → `+3V3_SD`], [`0.50 A` (`R142=2.21 kΩ`) slew/RCB switch + `R143=330 Ω` (`23.4 ms` disch.)], [#verdict_badge("PASS")],
  [`U103`], [`TPS3808G30DBVR`], [`P08`], [`+3V3_MCU` / `+3V3_SD`], [`2.79 V` (`±1.25%`) brownout supervisor, `CT=Open` (`19.8 ms` sim delay)], [#verdict_badge("PASS")],
  [`U104`, `U105`], [`SN74LVC1G97DBVR`], [`P08`], [`+3V3_MCU`], [Hardware AND gates (`B=GND => Y=A·C`), `0.00 mV` boot-ramp glitch], [#verdict_badge("PASS")],
  [`U106`, `U107`], [`TMUX1511RSVR`], [`P08`], [`+3V3_MCU`], [`6-ch` `2 Ω`/`3.3 pF` SPST `I_off` bus isolators (`138 MHz` RC `-3 dB` BW)], [#verdict_badge("PASS")],
  [`D100–D106`], [`ESD441DPYR`], [`P08`], [`GND` clamp], [`±30 kV` IEC 61000-4-2 TVS (`V_RWM=5.5 V`, `C_L=1.0 pF`, `8.2 V` @ `16 A` TLP)], [#verdict_badge("PASS")],
) <tab-ch02-inventory>

// ============================================================================
// 2.1 SHEET P06 — U100 SDRAM
// ============================================================================
== Sheet P06: External 64 MiB 16-Bit Parallel SDRAM (`U100`)

#chip_header(
  "U100",
  "IS42S16320F-6BLI",
  "512 Mbit (32M × 16) 3.3 V Synchronous DRAM, 166 MHz CL3, Industrial (−40 to +85 °C)",
  "sdram.kicad_sch",
  6,
  "+3V3_MCU (3.00–3.60 V, 3.30 V nom)",
  "Memory:ISSI_TFBGA-54_8x13mm_Layout9x9_P0.8mm",
  "PASS",
)

=== Purpose & System Role

`U100` provides `64 MiB` of deterministic, zero-protocol-overhead volatile memory directly mapped into the `RA8P1` external SDRAM address window. Organized as `4` internal banks `× 8192` rows `× 1024` columns `× 16` bits (`A0–A12`, `BA0–BA1`, `DQ0–DQ15`, `DQM0–DQM1`), a parallel 16-bit SDR interface was chosen over Octal PSRAM because the `RA8P1` SDRAM controller sustains concurrent `GLCDC` E-Ink DMA reads and CPU/NPU writes at up to `133 MHz` (`266 MB/s` peak) without refresh-stall variable latency. All seven supply balls (`VDD_1..3` and `VDDQ_1..4`) share `+3V3_MCU`, whose upstream regulator (`U221`, `R274 = 32.4 kΩ`, `3.392 V` nominal before `FB200`) guarantees `VCC ≥ 3.00 V` under maximum load — satisfying both the `IS42S16320F-6BLI` `3.0–3.6 V` rail window and the `RA8P1` `VCC/VCC2 ≥ 3.00 V` requirement for `133 MHz` `SDCLK` operation.

=== Inter-Chip Signal Provenance

#chip_signal_flow(
  caption: [Complete pin-level signal provenance for `U100` (`IS42S16320F-6BLI`, 54-ball TFBGA) verified against `exports/ereader_rev1_netlist.xml`.],
  (
    ([`H7, H8, J8, J7, J3, J2, H3, H2, H1, G3, H9, G2, G1`\ `SDRAM_A0..A12`], [IN], [`U1` (`RA8P1`, P02/P05): `D1 (PA04)`, `G2 (PA03)`, `F1 (PA02)`, `H4 (PA01)`, `G1 (PA00)`, `H2 (P503)`, `H1 (P504)`, `H3 (P505)`, `J1 (P506)`, `J2 (P507)`, `J3 (P508)`, `J4 (P509)`, `K3 (P510)`], [`+3V3_MCU` · 13-bit row/col address; `H9` doubles as `A10/AP` auto-precharge.]),
    ([`G7, G8`\ `SDRAM_BA0, BA1`], [IN], [`U1` (`RA8P1`, P02/P05): `K2 (P608)`, `K4 (PD00)`], [`+3V3_MCU` · 4-bank select (`BA0..BA1`).]),
    ([`A8, B9, B8, C9, C8, D9, D8, E9`\ `SDRAM_DQ0..DQ7`], [I/O], [`U1` (`RA8P1`, P02/P05): `A5 (P302)`, `C4 (P301)`, `B5 (P300)`, `A4 (P112)`, `A2 (P113)`, `B3 (P114)`, `A3 (P115)`, `A1 (P609)`], [`+3V3_MCU` · Lower data byte (`LDQ`), masked by `SDRAM_DQM0`.]),
    ([`E1, D2, D1, C2, C1, B2, B1, A2`\ `SDRAM_DQ8..DQ15`], [I/O], [`U1` (`RA8P1`, P02/P05): `B4 (PA11)`, `B2 (PA12)`, `C3 (PA13)`, `D4 (PA14)`, `D3 (P610)`, `D2 (P611)`, `E4 (P612)`, `C2 (P613)`], [`+3V3_MCU` · Upper data byte (`UDQ`), masked by `SDRAM_DQM1`.]),
    ([`F2`\ `SDRAM_CLK`], [IN], [`R43` (`22 Ω`, P05) ← `SDRAM_CLK_SRC` ← `U1.E1 (PA15, SDCLK)`], [`+3V3_MCU` · Series source-damped `≤ 133 MHz` clock (`R43` near `U1.E1`).]),
    ([`F3`\ `SDRAM_CKE`], [IN], [`U1.C1 (PA06)` + `R120` (`10 kΩ` PD to `GND`, P06)], [`+3V3_MCU` · Held LOW during reset/boot so SDRAM stays idle before init.]),
    ([`E8, F1`\ `SDRAM_DQM0, DQM1`], [IN], [`U1.E3 (P614)`, `U1.G3 (PA05)` + `R121`, `R122` (`10 kΩ` PU to `+3V3_MCU`, P06)], [`+3V3_MCU` · Held HIGH during reset to mask spurious write/read bus activity.]),
    ([`G9, F8, F7, F9`\ `SDRAM_CS_N, RAS_N, CAS_N, WE_N`], [IN], [`U1.B1 (P813)`, `U1.F2 (PA10)`, `U1.F4 (PA09)`, `U1.F3 (PA08)` + `R125–R128` (`10 kΩ` PU to `+3V3_MCU`, P06)], [`+3V3_MCU` · De-asserted HIGH in reset; `R123/R124/R129` deleted (`×16` only).]),
    ([`A9, E7, J9` (`VDD_1..3`)\ `A7, B3, C7, D3` (`VDDQ_1..4`)], [PWR], [`+3V3_MCU` trunk (P11 `U221` via `FB200`) + `C120–C131` (`12× 100 nF`) + `C132` (`10 µF`)], [`+3V3_MCU` · `4× 100 nF` core + `8× 100 nF` I/O (2/ball) + `10 µF` local bulk.]),
    ([`A1, B7, E3, J1` (`VSS_1..4`)\ `A3, C3, D7` (`VSSQ_1..3`)], [GND], [`GND` plane (`In1`) + `TP104` (`GND`, P06)], [`0 V` · Low-inductance stitched return; `E2` is intentional `NC`.]),
  ),
)

=== Schematic vs. Datasheet Verification

#chip_figure_pair(
  "assets/sch_crops/sch_U100.png",
  [Live schematic crop of `U100A/B/C` (`IS42S16320F-6BLI`), control pull-ups/down (`R120–R122`, `R125–R128`), and decoupling array (`C120–C132`) on Sheet P06 (`sdram.kicad_sch`).],
  "UNAVAILABLE: ISSI direct PDF endpoint (issi.com/WW/pdf/42-45R-S86400F_16320F.pdf) returns a 1,158-byte JS/HTML anti-bot interstitial; not bypassed per policy. Ballout and timing were independently cross-verified against the JEDEC standard 54-TFBGA ×16 SDRAM 9×9 (3-gap-3) ball matrix and locked KiCad symbol/footprint.",
  [Official `IS42S16320F-6BLI` datasheet PDF unavailable via automated fetch (anti-bot interstitial); documented transparently without fabrication.],
  caption: [`U100` (`IS42S16320F-6BLI`) live P06 schematic crop paired with transparent vendor datasheet availability record.],
) <fig-ch02-u100>

=== Quantitative Timing, Pull-Resistor & Decoupling Proofs

#math_proof_box("U100 Pull-Up Noise Margin, Idle Current, Timing Headroom & Decoupling (CMS-010)", [
  *1. Control Pull-Up Static HIGH Margin & Worst-Case Pull Current.* Six `10 kΩ ±1%` (`±100 ppm/°C`) pull-ups (`R121`, `R122`, `R125–R128`, `RC0603FR-0710KL`) hold `DQM0`, `DQM1`, `CS#`, `RAS#`, `CAS#`, and `WE#` inactive during reset, while `R120` (`10 kΩ`) pulls `CKE` LOW. Accounting for `±1%` tolerance and `ΔT = ±100 °C` temperature drift (`±1%` additional):
  $ R_"min" = 10" k"Omega times (1 - 0.01 - 0.01) approx 9801" "Omega, quad R_"max" = 10" k"Omega times (1 + 0.01 + 0.01) approx 10201" "Omega $
  With worst-case input/board leakage $I_"leak" = 5" "mu"A (SDRAM)" + 1" "mu"A (RA8P1)" + 1" "mu"A (PCB)" = 7" "mu"A"$ at $V_"MCU,min" = 3.00" V"$:
  $ V_"HIGH,min" = 3.00" V" - (7 times 10^(-6)" A")(10201" "Omega) = 2.929" V" >> V_"IH,min" = 2.00" V" quad (+0.929" V margin") $
  When all six active-low control lines are simultaneously driven LOW at $V_"MCU,max" = 3.60" V"$ (worst-case active command burst), total pull-up sink current is:
  $ I_"PU,max" = 6 times (frac(3.60" V", 9801" "Omega) + 6" "mu"A") = 2.240" mA" < 4.0" mA allocation", quad I_"CKE,HIGH" = frac(3.60" V", 9801" "Omega) = 0.367" mA" $

  *2. Clock, Bandwidth & Refresh Budget.* The `-6BLI` industrial speed grade is rated to $f_"CK,max" = 166" MHz"$ ($t_"CK,min" = 6.0" ns"$ at `CL = 3`), whereas the `RA8P1` external SDRAM controller caps `SDCLK` at $133" MHz"$ ($t_"CK" = 7.52" ns"$):
  $ "Clock Period Margin" = frac(7.52 - 6.00, 6.00) = +25.3%, quad "Peak Burst BW" = 133" MT/s" times 2" B" = 266" MB/s" $
  Refresh requires `8192` auto-refresh commands per `64 ms`, yielding a refresh interval $t_"REFI" = frac(64" ms", 8192) = 7.8125" "mu"s"$ (consuming `< 1.2%` of bus bandwidth at `t_RFC ≈ 60 ns`).

  *3. Decoupling & Voltage Derating.* Local storage comprises `C120–C123` (`4× 100 nF 50 V X7R 0603` on `VDD_1..3`), `C124–C131` (`8× 100 nF 50 V X7R 0603` on `VDDQ_1..4`, two per ball), and `C132` (`10 µF 35 V X7R 1206`, `C3216X7R1V106K160AC`), giving $C_"nom" = 12 times 0.1 + 10.0 = 11.2" "mu"F"$. Voltage derating margins are $50 / 3.3 = 15.2 times$ (`0603`) and $35 / 3.3 = 10.6 times$ (`C132`), far exceeding the `2.0×` project floor.
])

=== Bench Testability, Footprint & Keep-Out Margins

#testability_footprint_box(
  [
    - *`TP104` (`GND`, `Ø1.5 mm` pad, `in_bom=no`):* Dedicated local SDRAM `0 V` return placed adjacent to `U100` for short-spring oscilloscope probing of `133 MHz` `SDRAM_CLK` and `DQ` eye diagrams.
    - *Companion Probes:* `TP5` (P03) and `TP212` (P11) expose `+3V3_MCU`; `R43` (`22 Ω` on P05) provides an accessible `0603` tap for `SDRAM_CLK` overshoot verification; `R120–R128` expose all control lines during bring-up.
  ],
  [
    - *Custom Footprint:* `Memory:ISSI_TFBGA-54_8x13mm_Layout9x9_P0.8mm` — `54` circular SMD pads (`Ø0.40 mm`), `0.80 mm` ball pitch, `9×9` depopulated 3-column-gap-3-column matrix (`cols 1..3` and `7..9`, central `2.4 mm` via-escape corridor), `8.60 × 13.60 mm` courtyard (`F.CrtYd`).
    - *DFM Check:* `0.80 mm` pitch leaves `0.40 mm` pad-to-pad gap, comfortably exceeding JLCPCB 8-layer `0.09/0.10 mm` trace/space and solder-mask dam minimums without requiring microvias.
  ],
  [
    - *Routing & Reference Plane:* Place `U100` within `25 mm` of `U1` top-left SDRAM ball bank over unbroken `In1` (`GND`) plane. Match `DQ0..7`/`DQM0` and `DQ8..15`/`DQM1` within `±5 mm` (`±30 ps`) of `SDRAM_CLK`; route `R43` (`22 Ω`) within `3 mm` of `U1.E1 (PA15)`.
    - *Decoupling Placement:* Place `C120–C131` on the bottom side directly beneath `VDD/VDDQ` balls using short `0.20 mm` POFV vias to minimize loop inductance (`< 0.6 nH`).
  ],
)

// ============================================================================
// 2.2 SHEET P07 — U101 OCTAL NOR FLASH
// ============================================================================
== Sheet P07: External 64 MiB Octal xSPI NOR Flash (`U101`)

#chip_header(
  "U101",
  "IS25LX512M-JHLE",
  "512 Mbit (64 MiB) 3.0 V Octal xSPI NOR Flash with On-Chip ECC, 133 MHz SDR/DDR, −40 to +105 °C",
  "nor_flash.kicad_sch",
  7,
  "+3V3_MCU (2.70–3.60 V, 3.30 V nom)",
  "Package_BGA:BGA-24_6x8mm_Layout5x5_P1.0mm",
  "PASS",
)

=== Purpose & System Role

`U101` is the primary non-volatile XIP code, waveform-LUT, font, and dictionary store connected to the `RA8P1` `OSPI0` controller (`XSPI0`). Selecting the `3.0 V` `IS25LX` variant (`2.70–3.60 V`) instead of the `1.8 V` `IS25WX` eliminates an 11-channel bidirectional `133 MHz` DDR level shifter and keeps boot-time `1-bit` Extended SPI discovery (`J` ordering option) and runtime `8-bit` Octal DDR (`DQS`-strobed) transfers directly in the `+3V3_MCU` domain. On-chip single-bit-correcting ECC monitors array reads and flags uncorrectable errors via open-drain `ERR#` (`A5` -> `NOR_INT_N` -> `U1.N7`), while `RESET#` (`A4`) ties directly to `MCU_RESET_N` so a watchdog or manual reset unconditionally returns the flash from Octal DDR mode back to default 1-bit SPI state for deterministic boot recovery.

#design_rationale(title: "Official ISSI Rev.0C Pinout Proof: B2 = C (CLK) and C2 = S# (CS#) — Zero Transposition Risk", [
  A common schematic hazard across 24-ball (`5×5`) xSPI NOR families is transposing the clock (`C`) and chip-select (`S#`) balls between vendors or preliminary pinouts. Direct inspection of the official ISSI datasheet *IS25LX512M / IS25WX512M Preliminary Data Sheet, Rev.0C (07/11/2023)* proves our `U101` schematic symbol and netlist are *100% pin-accurate*:
  - *Page 6 (`Section 1: Pin Configuration — 24-ball BGA 5×5 Array, Top View, Balls Facing Down`, reproduced in @fig-ch02-u101 right):* Explicitly defines *`B2 = C` (Clock)*, *`C2 = S#` (Chip Select)*, `C3 = DQS`, `A4 = RESET#`, `A5 = ERR#`, `B4 = VCC`, `D1/E4 = VCCQ`, `B3 = VSS`, `C1/E5 = VSSQ`, and `DQ0..DQ7 = D3, D2, C4, D4, D5, E3, E2, E1`.
  - *Pages 93–94 (`Section 11: Ordering Information` — Decode Key p. 93 & Valid Part Numbers Table p. 94):* Decodes our locked BOM part `IS25LX512M-JHLE` as: `25LX` (`2.70–3.60 V`, OPI & On-Chip ECC), `512M` (`512 Mbit = 64 MiB`), `J` (Standard — default Extended SPI mode at power-up/reset, matching `RA8P1` boot sequence), `H` (`24-ball TFBGA 6×8 mm 5×5 ball array`, matching p.6 and p.92), `L` (Halogen-free, RoHS & TSCA), and `E` (`-40 °C to +105 °C` extended industrial range).
  - *Live Netlist Cross-Check:* `exports/ereader_rev1_netlist.xml` confirms `U101.B2 (C_B2) -> R138 (30 Ω) -> NOR_CK_HOST -> U1.U5 (P808 / OM_0_SCLK)` and `U101.C2 (~{S}_C2) -> NOR_CS_N -> U1.M6 (P104 / OM_0_CS1, XIP CS1 window 0x9000_0000; note OM_0_CS0 is P107/N5 = AUDIO_AUX_EN)` + `R140 (10 kΩ PU)` + `TP105`.
])

=== Inter-Chip Signal Provenance

#chip_signal_flow(
  caption: [Complete 24-ball signal provenance for `U101` (`IS25LX512M-JHLE`, 24-ball TFBGA `5×5`) verified against `exports/ereader_rev1_netlist.xml` and ISSI `Rev.0C` p.6.],
  (
    ([`B2`\ `C` (`NOR_CK`)], [IN], [`R138` (`30 Ω 0.1%`, P07) ← `NOR_CK_HOST` ← `U1.U5 (P808, OM_0_SCLK)`], [`+3V3_MCU` · Serial clock up to `133 MHz` SDR/DDR (`Rev.0C` p.6 verified `B2=C`).]),
    ([`C2`\ `S#` (`NOR_CS_N`)], [IN], [`U1.M6 (P104, OM_0_CS1)` + `R140` (`10 kΩ` PU to `+3V3_MCU`) + `TP105`], [`+3V3_MCU` · Active-LOW chip select (`OM_0_CS1` `0x9000_0000`, `Rev.0C` p.6 `C2=S#`); pulled HIGH in reset.]),
    ([`C3`\ `DQS` (`NOR_DS`)], [OUT], [`R139` (`30 Ω 0.1%`, P07) → `NOR_DS_HOST` → `U1.P6 (P801, OM_0_DQS)` + `R163` (`10 kΩ` PD to `GND`, P07)], [`+3V3_MCU` · Source-synchronous DDR strobe; `R163` PD satisfies `RA8P1` Table 2.65 Note 1.]),
    ([`D3, D2, C4, D4`\ `DQ0..DQ3` (`NOR_DQ0..3`)], [I/O], [`R130–R133` (`30 Ω 0.1%`, P07) ↔ `NOR_DQ_HOST0..3` ↔ `U1.U6 (P100)`, `P7 (P803)`, `R4 (P103)`, `R5 (P101)`], [`+3V3_MCU` · Lower Octal nibble (`C4 = DQ2/W#`); `DQ0/DQ1` carry `1-bit` boot SPI.]),
    ([`D5, E3, E2, E1`\ `DQ4..DQ7` (`NOR_DQ4..7`)], [I/O], [`R134–R137` (`30 Ω 0.1%`, P07) ↔ `NOR_DQ_HOST4..7` ↔ `U1.P5 (P102)`, `T6 (P800)`, `R6 (P802)`, `R7 (P804)`], [`+3V3_MCU` · Upper Octal nibble active in 8-bit OPI SDR/DDR mode.]),
    ([`A4`\ `RESET#` (`MCU_RESET_N`)], [IN], [`U2.6` (`TPS389001`, P04) + `U1.D5 (~{RES})` + `J1.10` + `TP8` + `U104.6`], [`+3V3_MCU` · Hard-resets flash out of OPI DDR into default 1-bit SPI on any MCU reset.]),
    ([`A5`\ `ERR#` (`NOR_INT_N`)], [OUT (OD)], [`U1.N7 (P105)` + `R141` (`47 kΩ` PU to `+3V3_MCU`, P07)], [`+3V3_MCU` · Open-drain on-chip ECC uncorrectable-error interrupt output.]),
    ([`B4` (`VCC`), `D1, E4` (`VCCQ`)], [PWR], [`+3V3_MCU` + `C133–C135` (`3× 100 nF`) + `C136` (`10 µF`)], [`+3V3_MCU` · One `100 nF` MLCC per supply ball + `10 µF` local bulk (`10.3 µF` nom).]),
    ([`B3` (`VSS`), `C1, E5` (`VSSQ`)], [GND], [`GND` plane (`In1`) + `TP106` (`GND`, P07)], [`0 V` · `A2, A3, B1 (RFU)`, `B5 (DNU)`, `C5 (VPP)` left intentionally unconnected.]),
  ),
)

=== Schematic vs. Official ISSI Datasheet Crops

#chip_figure_pair(
  "assets/sch_crops/sch_U101.png",
  [Live schematic crop of `U101A/B` (`IS25LX512M-JHLE`) on Sheet P07 (`nor_flash.kicad_sch`), showing `B2 = C (NOR_CK)`, `C2 = S# (NOR_CS_N)`, `C3 = DQS`, `A4 = RESET#`, `A5 = ERR#`.],
  "assets/ds_mcu_pwr/ds_is25lx512m_ballout.png",
  [Official ISSI `25LX-25WX512M Rev.0C` (07/11/2023) p.6, Section 1: 24-ball BGA (`5×5` Array, Top View, Balls Facing Down) confirming `B2 = C` and `C2 = S#`.],
  caption: [Direct side-by-side ballout verification of `U101` (`IS25LX512M-JHLE`) against official ISSI `Rev.0C` page 6.],
) <fig-ch02-u101>

#chip_figure_single(
  "assets/ds_mcu_pwr/ds_is25lx512m_pkg.png",
  [Official ISSI `25LX-25WX512M Rev.0C` p.92, Section 10.1: `24-Ball Thin Profile Fine Pitch BGA 6.0 × 8.0 × 1.20 mm (5×5 Ball Array, e = 1.00 mm BSC, Øb = 0.40 mm nom)` package outline matching `Package_BGA:BGA-24_6x8mm_Layout5x5_P1.0mm`.],
  tag: "VENDOR DATASHEET MECHANICAL DRAWING (ISSI REV.0C P.92)",
  max_height: 2.35in,
) <fig-ch02-u101-pkg>

=== Quantitative Termination, Timing & Power Proofs

#math_proof_box("U101 JESD251 Series Termination, Pull-Ups, 133 MHz DDR Budget & Supply Math (CMS-011)", [
  *1. JESD251 `30 Ω` Source Series Termination (`R130–R139`).* All ten high-speed xSPI signals (`DQ0–DQ7`, `NOR_CK`, `NOR_DS`) include `30 Ω ±0.1% 25 ppm/°C` thin-film resistors (`YAGEO RT0603BRD0730RL`), satisfying the JESD251 `30 Ω ±1%` specification with `10×` tolerance margin. Pairing typical CMOS driver impedance $Z_"drv" approx 20" "Omega$ with $R_s = 30.0" "Omega$ matches the `JLC08161H-3313` $Z_0 = 50" "Omega$ single-ended trace impedance:
  $ Z_"src" = Z_"drv" + R_s approx 20 + 30.0 = 50.0" "Omega quad ==> quad Gamma_"src" = frac(Z_"src" - Z_0, Z_"src" + Z_0) approx 0.00 $
  *Placement Rule:* Place `R138` (`NOR_CK`) and `R130–R137` (`DQ0–DQ7`) near the `U1` OSPI0 bank (or mid-trace on short `< 20 mm` runs), and place *`R139` (`NOR_DS`)* within `3 mm` of *`U101.C3`* because `DQS` is driven solely from the flash toward `U1` during high-speed DDR reads.

  *2. Pull-Up Margins (`R140`, `R141`) & Mandatory `OM_0_DQS` External Pull-Down (`R163`, Renesas Table 2.65 Note 1).* ISSI `Rev.0C` Table 9.1 specifies max input/output leakage $I_"LI", I_"LO" = plus.minus 4" "mu"A"$. On `NOR_CS_N` (`R140 = 10 kΩ ±1%`) and open-drain `ERR#` (`R141 = 47 kΩ ±1%`):
  $ V_"CS#,idle" >= 3.30" V" - (5" "mu"A")(10.1" k"Omega) = 3.250" V" >= 3.20" V" quad ("at " 3.00" V rail: " 2.950" V" >> 0.7 V_"CC" = 2.10" V") $
  $ I_"ERR#,sink" = frac(3.30" V", 47" k"Omega) = 70.2" "mu"A", quad V_"ERR#,idle" >= 3.30" V" - (5" "mu"A")(47.5" k"Omega) = 3.063" V" $
  On `NOR_DS_HOST` (`U1.P6` / `P801` `OM_0_DQS`), official Renesas `RA8P1` Datasheet (`R01DS0439EJ0140 Rev.1.40`, Table 2.65, pp. 176–177) mandates $t_"CSLDSL" <= 12.5" ns"$ (`CS` low to `DS` low) at $V_"CC" >= 2.70" V"$ *unless* Note 1 is satisfied: _"This restriction does not need to be met when using the JESD251 Profile 1.0 memory with an external pull-down attached to the OM_DQS pin."_ Because `U101` (`IS25LX512M-JHLE`) is a JESD251 Profile 1.0 device whose `DQS` (`C3`) remains High-Z on `S#` assertion for up to `16.75 ns` (`t_SLCH + t_CH + t_CLQSL`, ISSI `Rev.0C` Fig. 8.8/8.9 & Table 9.4) and `RA8P1` `P801` provides no internal pull-down, Wave 5 adds `R163 = 10.0 kΩ ±1%` (`RC0603FR-0710KL`, `0603`) from `NOR_DS_HOST` (host side of `R139`) to `GND`. `R163` holds `OM_0_DQS` deterministically LOW (`<= 0.05 V` at `5 µA` leakage) during idle and `S#` assertion while adding only `0.33 mA` (`1.1 mW`) load during active `DQS` pulses.

  *3. `3.0 V` AC Timing & Power Envelope (ISSI `Rev.0C` Tables 9.1 & 9.4).* At $V_"CC" in [2.70, 3.60]" V"$, the `IS25LX512M` supports $f_"C,max" = 133" MHz"$ in both Octal SDR and Octal DDR (`266 MB/s` peak read bandwidth; `54 MHz` max for legacy `03h` 1-bit read), with $t_"CH", t_"CL" in [3.375, 4.125]" ns"$, $t_"SLCH" >= 3.375" ns"$, and DDR data setup/hold $t_"DVCH", t_"DVCL" >= 0.7" ns"$, $t_"CLDX" >= 0.8" ns"$. Active read/program/erase currents are $I_"CC3" <= 60–70" mA"$, $I_"CC4" <= 40" mA"$, $I_"CC6" <= 35" mA"$, while standby and deep power-down draw only $I_"CC1" = 20" "mu"A"$ typ ($180" "mu"A"$ max @ `105 °C`) and $I_"CC2" = 15" "mu"A"$ typ ($60" "mu"A"$ max). Local decoupling (`C133–C135` `3× 100 nF 50 V` + `C136` `10 µF 35 V`) provides $C_"nom" = 10.3" "mu"F"$ (`9.27–11.33 µF` at `±10%`).
])

=== Bench Testability, Footprint & Keep-Out Margins

#testability_footprint_box(
  [
    - *`TP105` (`NOR_CS_N`, `Ø1.0 mm` pad, `in_bom=no`):* `3.30 V` idle (`R140` pull-up), active-LOW `0 V` bursts during `OSPI0` transactions — primary trigger point for logic-analyzer / scope capture.
    - *`TP106` (`GND`, `Ø1.5 mm` pad, `in_bom=no`):* Dedicated local `0 V` probe return beside `U101`.
    - *Companion Probes:* `TP8` (`MCU_RESET_N`, P04) verifies `U101.A4` reset release; `R130–R139` (`0603` pads) expose `CK`, `DQS`, and `DQ0..7` for eye-diagram inspection; `R163` (`10 kΩ` PD) exposes `NOR_DS_HOST` (`0.00 V` idle).
  ],
  [
    - *Package & Footprint:* `Package_BGA:BGA-24_6x8mm_Layout5x5_P1.0mm` matching ISSI `Rev.0C` p.92 (`6.00 × 8.00 mm ± 0.10 mm` body, `1.20 mm` max height, `1.00 mm` ball pitch, `Ø0.40 mm` nominal ball, `4.00 × 4.00 mm` array span; corner `A1` intentionally depopulated for orientation keying).
    - *DFM Check:* Coarse `1.00 mm` pitch allows straightforward dogbone or POFV escape on 8-layer `JLC08161H-3313` with wide solder-mask webs (`~0.55 mm`).
  ],
  [
    - *Length Matching & Impedance:* Route `NOR_DQ0..7`, `NOR_CK`, and `NOR_DS` as `50 Ω ±10%` single-ended traces over solid `In1` (`GND`), length-matched within `±2.0 mm` (`±12 ps`) relative to `NOR_DS` and `NOR_CK`, keeping total stub-free trace length `< 25 mm` from `U1` OSPI0 balls.
    - *No-Connect Integrity:* Leave `A2`, `A3`, `B1` (`RFU`), `B5` (`DNU`), and `C5` (`VPP`) floating with zero routing stubs.
  ],
)

// ============================================================================
// 2.3 SHEET P08 — MICROSD SUBSYSTEM OVERVIEW & NGSPICE TRANSIENT PROOF
// ============================================================================
== Sheet P08: Removable microSD Subsystem & Ngspice Verification

Sheet P08 (`microsd.kicad_sch`) isolates the user-accessible `DM3AT-SF-PEJM5` socket (`J100`) behind a deterministic power, supervisory, logic-interlock, bus-isolation, and ESD-protection pipeline (`U102–U107`, `D100–D106`). This architecture enforces four non-negotiable hardware invariants independent of firmware state:

1. *Zero Boot Glitches:* Pull-downs `R146`/`R147` (`10 kΩ`) on `SD_PWR_EN`/`SD_IO_REQ` plus `U104` gating `SD_PWR_EN` against `MCU_RESET_N` keep `SD_PWR_ON = 0 V` and `SD_IO_EN = 0 V` throughout rail ramp and MCU reset.
2. *Controlled Inrush & Short-Circuit Containment:* `U102` (`TPS22950CDDCR`, `R142 = 2.21 kΩ`) soft-starts the `32.1–40.5 µF` `+3V3_SD` island at `~243 mA` peak and clamps hard-shorted cards to `0.50 A` typ (`5 µs` response) so `+3V3_SYS` never dips.
3. *Zero Back-Powering & Brownout Isolation:* `U103` (`TPS3808G30DBVR`) holds `SD_READY = 0 V` until `+3V3_SD > 2.79 V` (`+V_HYS`) for `~20 ms`, and `U105` gates `SD_IO_EN = SD_IO_REQ AND SD_READY`. Whenever `+3V3_SD` is off or browns out, `U106`/`U107` (`TMUX1511RSVR`) force all six `SDHI1` lines into high-impedance `I_off` isolation (`≤ 100 nA`), preventing MCU I/Os from back-powering the card.
4. *Deterministic Cold-Reset Bleed:* When firmware drops `SD_IO_REQ = 0` (`≥ 1 µs` prior) and then `SD_PWR_EN = 0`, `R143 = 330 Ω` discharges `+3V3_SD` below `0.30 V` in `23.4 ms` nominal (`≤ 32.0 ms` worst-case `40.5 µF`), comfortably inside the `< 50 ms` SD specification re-power window.

#chip_figure_single(
  "assets/sim_plots/sim_microsd_power_cycle.png",
  [Live 300-DPI Ngspice transient verification (`sim/bench_memory.py::test_microsd_power_cycle`) of the complete P08 microSD power/isolation chain across rail ramp (`20 µA` GPIO leakage injection), `U102` soft-start into `32.1 µF`, `U103` `19.8 ms` `SD_READY` delay, `250 mA` write burst, `50–53 ms` `+3V3_SYS` brownout (`2.65 V`) auto-isolation, and `R143 = 330 Ω` cold discharge (`23.4 ms` to `0.30 V`).],
  tag: "LIVE NGSPICE TRANSIENT BENCH — PASS (10/10 ASSERTIONS)",
  max_height: 3.15in,
) <fig-ch02-microsd-sim>

#eng_table(
  columns: (1.55fr, 0.90fr, 0.95fr, 0.55fr),
  align: (left, right, right, center),
  text-size: 7.6pt,
  caption: [Automated Ngspice sign-off metrics for `sim/bench_memory.py` (`test_microsd_power_cycle`).],
  [*Verification Metric*], [*Simulated Value*], [*Pass Bound*], [*Status*],
  [Boot/reset glitch peak on `SD_PWR_ON` / `SD_IO_EN` (`20 µA` leak)], [`0.00 / 0.00 mV`], [`≤ 50 mV`], [#verdict_badge("PASS")],
  [`U102` peak soft-start inrush into `32.1 µF` (`C139+C140+C_card`)], [`243.0 mA`], [`≤ 550 mA`], [#verdict_badge("PASS")],
  [`+3V3_SD` `10–90%` controlled rise time], [`0.92 ms`], [`0.50–5.00 ms`], [#verdict_badge("PASS")],
  [`U103` `TPS3808G30` `SD_READY` release delay (`CT = Open`)], [`19.79 ms`], [`12.0–28.0 ms`], [#verdict_badge("PASS")],
  [`U103` brownout trip voltage (`+3V3_SYS` `3.3 → 2.65 V` @ `50 ms`)], [`2.79 V`], [`2.70–2.86 V`], [#verdict_badge("PASS")],
  [`U105` `SD_IO_EN` brownout isolation floor], [`0.00 mV`], [`≤ 50 mV`], [#verdict_badge("PASS")],
  [`R143 = 330 Ω` cold discharge time (`3.30 V → 0.30 V`, `32.1 µF`)], [`23.44 ms`], [`≤ 45.0 ms` (`< 50 ms`)], [#verdict_badge("PASS")],
) <tab-ch02-sd-sim>

// ============================================================================
// 2.4 J100 — DM3AT-SF-PEJM5
// ============================================================================
== Sheet P08: microSD Push-Push Socket (`J100`) & Rev 1 vs. Rev 2 Enclosure ECO

#chip_header(
  "J100",
  "DM3AT-SF-PEJM5",
  "Hirose Push-Push microSD Card Socket with Normally-Open Card-Detect Switch & 4-Point Shield",
  "microsd.kicad_sch",
  8,
  "+3V3_SD (Switched) · +3V3_MCU (CD Switch)",
  "Memory:DM3ATSFPEJM5",
  "PASS (REV 2 ECO)",
)

=== Purpose & System Role

`J100` provides mechanical retention, 8-contact electrical mating (`DAT0–DAT3`, `CMD`, `CLK`, `VDD`, `VSS`), RF/ESD metal-shell grounding (`MP1`, `MP3`, `MP5`, `MP6`), and mechanical card-presence detection (`MP2 = CD_B`, `MP4 = CD_A`) for standard microSD/SDHC/SDXC cards. The detect switch is *normally open* with no card inserted (allowing `R150 = 10 kΩ` to pull `SD_CD_N` HIGH to `+3V3_MCU`) and closes `MP2` to `MP4 = GND` upon card insertion, driving `SD_CD_N` LOW through series protection resistor `R151 = 1 kΩ` to `U1.F14 (P406)`. Keeping card detect on `+3V3_MCU` allows the MCU to detect card insertion/removal while `+3V3_SD` is completely powered down (`0 V`).

=== Inter-Chip Signal Provenance

#chip_signal_flow(
  caption: [Complete 14-pad netlist provenance for `J100` (`DM3AT-SF-PEJM5`) verified against `exports/ereader_rev1_netlist.xml`.],
  (
    ([`7, 8, 1, 2`\ `SD_DAT0..DAT3_CARD`], [I/O], [`U106.9, 13, 3, 6` (`TMUX1511`, P08) + `R158–R161` (`47 kΩ` PU to `+3V3_SD`) + `D100–D103` (`ESD441`)], [`+3V3_SD` · 4-bit bidirectional data; card-side pull-ups prevent back-powering when off.]),
    ([`3`\ `SD_CMD_CARD`], [I/O], [`U107.6` (`TMUX1511`, P08) + `R162` (`47 kΩ` PU to `+3V3_SD`) + `D104` (`ESD441`)], [`+3V3_SD` · Bidirectional SD command/response line with SD-spec `47 kΩ` PU.]),
    ([`5`\ `SD_CLK_CARD`], [IN], [`U107.3` (`TMUX1511`, P08) + `D105` (`ESD441`)], [`+3V3_SD` · Push-pull clock up to `50 MHz`; intentionally *no* pull-up resistor per SD spec.]),
    ([`4`\ `VDD` (`+3V3_SD`)], [PWR], [`U102.5` (`TPS22950`, P08) + `C139` (`22 µF`), `C140` (`100 nF`), `R143` (`330 Ω`), `U103.5`, `TP100`], [`+3V3_SD` · Current-limited (`0.50 A`), slew-controlled, cold-discharged card rail.]),
    ([`6`, `MP1, MP3, MP5, MP6`\ `VSS` & `SHIELD1..4`], [GND], [`GND` plane (`In1`) + `TP102` (`GND`, P08)], [`0 V` · Low-impedance 4-corner shell return for IEC 61000-4-2 ESD shunting.]),
    ([`MP2` (`CD_B`), `MP4` (`CD_A`)], [OUT], [`MP4 → GND`; `MP2 → D106.1` + `R150` (`10 kΩ` PU to `+3V3_MCU`) + `R151` (`1 kΩ`) → `SD_CD_N` → `U1.F14 (P406)`], [`+3V3_MCU` · Open = no card (`HIGH`), closed = card seated (`LOW`); FW `≥ 20 ms` debounce.]),
  ),
)

=== Schematic vs. Datasheet & Honest Rev 1 vs. Rev 2 Enclosure Tradeoff

#chip_figure_pair(
  "assets/sch_crops/sch_J100.png",
  [Live schematic crop of `J100` (`DM3AT-SF-PEJM5`) and card-detect protection network (`R150 = 10 kΩ`, `R151 = 1 kΩ`, `D106`) on Sheet P08 (`microsd.kicad_sch`).],
  "UNAVAILABLE: Hirose DM3AT-SF-PEJM5 2D mechanical drawing (EDC-325165-00-00) is not cached in the local datasheet archive. Custom KiCad footprint Memory:DM3ATSFPEJM5 (14 pads, 16.65 × 19.27 mm) was verified directly against Hirose pad geometry and enclosure CAD collision checks.",
  [Hirose `DM3AT-SF-PEJM5` drawing (`EDC-325165-00-00`) not cached locally; footprint geometry verified against CAD envelope.],
  caption: [`J100` (`DM3AT-SF-PEJM5`) live P08 schematic crop paired with transparent vendor drawing status.],
) <fig-ch02-j100>

#design_rationale(title: "Honest Hardware-Enclosure Tradeoff: Rev 1 Push-Push O-Ring Plug vs. Rev 2 Tray-Eject ECO (SD-003)", [
  Because the Revision 1.0 PCB footprint is locked to *Hirose `DM3AT-SF-PEJM5`* — a *bare-card push-push spring-eject socket* requiring `~1.0 mm` of inward over-travel and offering *no* built-in SIM-pin eject lever — a card-carrying sliding SIM sled *cannot* physically actuate `J100`. Rather than forcing an incompatible sliding tray onto Rev 1, the V3.6b unibody enclosure (`mechanical/build_enclosure.py`) and schematic note `SD-003` document an honest two-revision plan:
  - *Rev 1 Production Baseline (Waterproof Flush Plug + Outboard Eject Rocker):* The `+X` wall integrates a flush CNC `6061-T6` O-ring plug (`14_microsd_door`, `12.20 × 2.70 mm` sealing neck at `Y = +18.30 mm`, terminating at `X = 60.85 mm` — *`5.66 mm` clear of `J100`*!), sealed by a molded silicone perimeter O-ring (`27_microsd_oring` in groove `X = 61.32..61.90 mm`, *`18%` radial squeeze*). A miniature stainless SIM-pin eject rocker (`14b_microsd_eject_rocker`, `Y = +26.20 mm`, `X = 61.54..61.88 mm`) sits inside a *blind exterior pocket strictly outboard of the O-ring*, preserving zero water ingress path while popping the flush door cleanly for finger/nail push-push card insertion and removal.
  - *Rev 2 Hardware ECO (True Tray-Eject Socket):* Replace `J100` with a dedicated pin-eject tray socket (e.g., *Molex `505330` / `104168`* or *Hirose `KP15B`*, or push-pull *`DM3D-SF`* paired with an internal chassis rocker), adopt a full `15.2 × 11.2 mm` card-carrying sled, and re-verify `SD_CD_N` contact polarity (`N.O.` vs. `N.C.`) in firmware.
])

#eng_table(
  columns: (1.15fr, 1.90fr, 1.95fr),
  align: (left, left, left),
  text-size: 7.5pt,
  caption: [Transparent engineering comparison of Revision 1 locked microSD mechanics vs. Revision 2 tray-eject ECO.],
  [*Design Parameter*], [*Rev 1 Baseline (Locked PCB + Enclosure V3.6b)*], [*Rev 2 ECO Upgrade Path*],
  [PCB Socket (`J100`)], [Hirose `DM3AT-SF-PEJM5` (bare-card push-push, `~1 mm` over-travel)], [Molex `505330`/`104168` or Hirose `KP15B` (pin-eject tray)],
  [Exterior Door & Seal], [`14_microsd_door` flush CNC plug + `27_microsd_oring` (`18%` radial squeeze), `5.66 mm` clear of `J100`], [Full `15.2 × 11.2 mm` card-carrying CNC sled + perimeter radial O-ring],
  [SIM-Pin Eject Path], [`14b_microsd_eject_rocker` in blind pocket *outboard* of O-ring (`0` leak path); card actuated directly once plug is removed], [Direct pin-actuated sled ejection through dedicated sealed pin sleeve],
  [Electrical Impact], [None; `SD_CD_N` verified `N.O.` (open = absent, closed to `GND` = seated)], [PCB footprint spin + verify `N.O.` vs. `N.C.` `CD` polarity in firmware],
) <tab-ch02-sd-eco>

=== Card-Detect & Bus Pull-Up Math

#math_proof_box("J100 Card-Detect Protection & SD-Spec Bus Pull-Up Verification (SD-002)", [
  *1. Card-Detect Bias & ESD Fault Limiting.* With a card seated (`MP2` shorted to `MP4 = GND`), static pull-up current through `R150 = 10 kΩ` (`RC0603FR-0710KL`) is $I_"CD" = frac(3.30" V", 10" k"Omega) = 330" "mu"A"$ (`1.09 mW`). During a worst-case `16 A` TLP ESD strike clamped by `D106` (`ESD441DPYR`) at $V_"CLAMP" = 8.2" V"$, series resistor `R151 = 1 kΩ` limits residual injection current into the `U1.F14 (P406)` ESD clamp (`V_rail + V_f ≈ 3.6 V`) to:
  $ I_"inj,max" = frac(8.2" V" - 3.6" V", 1000" "Omega) = 4.60" mA" < 10" mA" quad ("safe within RA8P1 latch-up limit") $
  *2. SD Physical Layer Pull-Up Compliance.* `R158–R162` (`5× 47 kΩ ±1%`, `RC0603FR-0747KL`) pull `SD_DAT0..3_CARD` and `SD_CMD_CARD` to *`+3V3_SD`* (strictly *after* `U106`/`U107`), sitting squarely inside the SD Association `10–100 kΩ` pull-up specification while guaranteeing `0 µA` back-powering when `+3V3_SD = 0 V`. `SD_CLK_CARD` is left un-pulled per specification.
])

=== Bench Testability, Footprint & Keep-Out Margins

#testability_footprint_box(
  [
    - *`TP100` (`+3V3_SD`, `Ø1.5 mm`) & `TP102` (`GND`, `Ø1.5 mm`):* Direct Kelvin power-cycle and droop verification at `J100.4`.
    - *Card-Detect Probe:* `R150`/`R151` `0603` junction exposes `CD_B` (`3.30 V` empty, `< 0.05 V` seated); confirm `≥ 20 ms` firmware debounce on slow card insertion.
  ],
  [
    - *Custom Footprint:* `Memory:DM3ATSFPEJM5` (`14` rectangular SMD pads: `8` signal/power pads `0.70 × 1.20 mm` at `1.10 mm` pitch + `2` detect pads `MP2/MP4` + `4` heavy shield anchors `MP1/3/5/6`; `16.65 × 19.27 mm` courtyard/fab envelope).
  ],
  [
    - *Board-Edge & Enclosure Clearance:* Mounted flush to the `+X` PCB edge aligned with `Y = +18.30 mm` enclosure slot; `14_microsd_door` sealing neck stops at `X = 60.85 mm` leaving `5.66 mm` axial clearance to `J100` front face.
    - *Keep-Out:* Keep top-layer copper clear beneath the internal moving metal shell tab; stitch `MP1/3/5/6` to `In1 GND` with multiple `0.30 mm` vias; never apply conformal coat inside `J100` contact cavity.
  ],
)

// ============================================================================
// 2.5 U102 — TPS22950CDDCR
// ============================================================================
== Sheet P08: `+3V3_SD` Current-Limited Load Switch (`U102`)

#chip_header(
  "U102",
  "TPS22950CDDCR",
  "5.5 V, 3.2 A Adjustable Current-Limit Load Switch with Slew Control, RCB & Auto-Retry",
  "microsd.kicad_sch",
  8,
  "+3V3_SYS -> +3V3_SD (3.30 V nom)",
  "Package_TO_SOT_SMD:TSOT-23-6",
  "PASS",
)

=== Purpose & System Role

`U102` (`TPS22950CDDCR`, auto-retry `C` variant — the sole `TPS22950` on Sheet P08, distinct from logic gates `U104`/`U105`) switches `+3V3_SYS` onto the isolated `+3V3_SD` island. It fulfills four critical power-integrity duties: (1) controlled slew-rate soft-start so charging the `22.1 µF` board capacitance plus `~10 µF` microSD card capacitance never droops `+3V3_SYS`, (2) precision `0.50 A` current limiting via `R142 = 2.21 kΩ` to protect the system rail against damaged or counterfeit cards (`5 µs` hard-short response), (3) always-on reverse current blocking (`RCB`, `44 mV` activation) when disabled, and (4) paired with external bleed resistor `R143 = 330 Ω`, deterministic `< 50 ms` full discharge to `< 0.30 V` for reliable SD card cold resets.

=== Inter-Chip Signal Provenance

#chip_signal_flow(
  caption: [Complete 6-pin signal provenance for `U102` (`TPS22950CDDCR`, TI `DDC0006A` TSOT-23-6) verified against `exports/ereader_rev1_netlist.xml`.],
  (
    ([`1`\ `ON` (`SD_PWR_ON`)], [IN], [`U104.4` (`SN74LVC1G97`, P08) + `R144` (`10 kΩ` PD to `GND`, P08)], [`+3V3_MCU` · Active-HIGH enable (`V_IH ≥ 1.2 V`); held LOW in reset by `U104` + `R144`.]),
    ([`2`\ `VIN` (`+3V3_SYS`)], [PWR], [`U221` (`TPS62933`, P11) + `C137` (`10 µF 35 V`) + `C138` (`100 nF 50 V`)], [`+3V3_SYS` · Local input reservoir prevents upstream rail sag on turn-on.]),
    ([`3`\ `GND`], [GND], [`GND` plane (`In1`) + `TP102` (`GND`, P08)], [`0 V` · Direct low-inductance return for `R142` and decoupling caps.]),
    ([`4`\ `ILIM`], [BIAS], [`R142` (`2.21 kΩ ±1%`, `RC0603FR-072K21L`) to `GND`], [Analog · Sets current limit to `0.50 A` typ (`0.38–0.62 A` across `-40..+125 °C`).]),
    ([`5`\ `VOUT` (`+3V3_SD`)], [OUT], [`J100.4` + `C139` (`22 µF 16 V`) + `C140` (`100 nF`) + `R143` (`330 Ω`) + `U103.5` + `R158–R162` + `TP100`], [`+3V3_SD` · Protected, supervised, cold-discharged card supply rail.]),
    ([`6`\ `FLT#`], [NC], [Intentional no-connect (`unconnected-(U102-~{FLT}-Pad6)`)], [Open-drain fault output unused; `U103` directly monitors `+3V3_SD` collapse.]),
  ),
)

=== Schematic vs. Official TI Datasheet Crops

#chip_figure_pair(
  "assets/sch_crops/sch_U102.png",
  [Live schematic crop of `U102` (`TPS22950CDDCR`), `R142 = 2.21 kΩ`, `R143 = 330 Ω`, and input/output bulk capacitors (`C137–C139`) on Sheet P08.],
  "assets/ds_mcu_pwr/ds_tps22950_pinout.png",
  [Official TI `TPS22950` datasheet (`SLVSE10`) p.4, Figure 6-2 & Table 6-1: `SOT-6` (`DDC0006A`) pinout verifying `1=ON, 2=VIN, 3=GND, 4=ILIM, 5=VOUT, 6=FLT#`.],
  caption: [`U102` (`TPS22950CDDCR`) live P08 schematic crop paired with official TI `SOT-6` pinout table.],
) <fig-ch02-u102>

=== Quantitative Current-Limit, Voltage-Drop & Discharge Proofs

#math_proof_box("U102 Current Limit, Loaded Drop Headroom, Power Dissipation & R143 Bleed Discharge (SD-001/002)", [
  *1. Current-Limit Window (`R142 = 2.21 kΩ`).* Per TI `TPS22950` Section 7.5 (Electrical Characteristics, `VIN - VOUT = 0.5 V`, `-40 °C to +125 °C`), `R_ILIM = 2.21 kΩ` is a directly characterized datasheet set-point yielding:
  $ I_"LIM" in [0.38, 0.62]" A" quad (I_"LIM,typ" = 0.50" A") $
  Worst-case active microSD current is $I_"load,max" = 250" mA (card)" + 10" mA (R143 bleed)" + 10" mA (pull-ups/support)" = 270" mA"$, leaving $380 / 270 = 1.41 times$ minimum headroom below the lowest possible current-limit trip.

  *2. Worst-Case Pass Drop vs. `U103` Supervisor Threshold.* At `VIN = 3.3 V`, `TPS22950` specifies $R_"ON" = 41" m"Omega$ typ / $62" m"Omega$ max (`-40..+85 °C`, `68 mΩ` @ `125 °C`). Even using the ultra-conservative schematic budget (`116 mΩ` worst-case `1.8 V` `R_ON` + `100 mΩ` PCB trace = `216 mΩ`) at worst-case low rail $V_"SYS,min" = 3.15" V"$:
  $ V_"SD,min" = 3.15" V" - (0.270" A")(0.116 + 0.100" "Omega) = 3.092" V" > V_"IT+,max" ("U103") = 2.90" V" quad (+192" mV margin") $
  Steady-state switch power loss at `270 mA` is $P_"U102" = (0.270)^2 (0.062) = 4.5" mW"$ (negligible `< 1 °C` rise).

  *3. Cold-Reset Discharge Proof (`R143 = 330 Ω`).* On power-off (`SD_PWR_ON = 0`), `U102` enables internal Quick Output Discharge (`R_QOD = 150–185 Ω` at `3.3 V`) in parallel with external `R143 = 330 Ω` (`RC0603FR-07330RL`). Even ignoring internal `R_QOD` completely (conservative worst-case proof against `C_island,max = 22.1 µF board + 18.4 µF card = 40.5 µF`):
  $ t_"disch" (3.30" V" -> 0.30" V") &= R_(143) C_"island,max" ln(frac(3.30, 0.30)) \
    &= (330" "Omega)(40.5" "mu"F")(2.3979) = 32.05" ms" < 45" ms" < 50" ms" $
  Live Ngspice simulation (`32.1 µF` nominal island, @fig-ch02-microsd-sim) confirms `23.44 ms` discharge time and `243.0 mA` peak soft-start inrush. Continuous dissipation in `R143` when ON is $P_"R143" = 3.30^2 / 330 = 33.0" mW"$ (`0.33×` of `100 mW` `0603` rating). Output bulk capacitor `C139` (`CL32B226MOJNNNE`, `22 µF 16 V X7R 1210`) provides `4.85×` voltage derating.
])

=== Bench Testability, Footprint & Keep-Out Margins

#testability_footprint_box(
  [
    - *`TP100` (`+3V3_SD`, `Ø1.5 mm`) & `TP102` (`GND`, `Ø1.5 mm`):* Verify soft-start `10–90%` rise (`~0.9–1.5 ms`), `3.30 V` idle, `< 100 mV` droop during `250 mA` writes, and `< 0.30 V` within `< 35 ms` after `SD_PWR_EN = 0`.
    - *Enable Verification:* Probe `R144` pad (`SD_PWR_ON`) to verify `0 V` during reset and `3.30 V` when enabled.
  ],
  [
    - *Footprint:* `Package_TO_SOT_SMD:TSOT-23-6` matching TI `DDC0006A` (`2.90 × 1.60 mm` body, `0.95 mm` lead pitch, `1.00 mm` max height).
  ],
  [
    - *Layout & Thermal:* Place `C137/C138` within `2 mm` of Pin 2 (`VIN`) and `C139/C140` within `2 mm` of Pin 5 (`VOUT`); use `≥ 0.40 mm` copper pours on `VIN`/`VOUT` and keep `R142` (`2.21 kΩ`) short-routed directly to Pin 3 (`GND`) to prevent current-limit sensing noise.
  ],
)

// ============================================================================
// 2.6 U103 — TPS3808G30DBVR
// ============================================================================
== Sheet P08: `+3V3_SD` Precision Voltage Supervisor (`U103`)

#chip_header(
  "U103",
  "TPS3808G30DBVR",
  "Low-Iq (2.4 µA) Precision Voltage Supervisor, Fixed 2.79 V Threshold, 20 ms Open-CT Delay",
  "microsd.kicad_sch",
  8,
  "+3V3_MCU (VDD) · +3V3_SD (SENSE)",
  "Package_TO_SOT_SMD:SOT-23-6",
  "PASS",
)

=== Purpose & System Role

`U103` acts as the independent hardware power-good arbiter for the microSD domain. Powered continuously from `+3V3_MCU` (so its open-drain `RESET#` output actively holds `SD_READY` LOW even when `+3V3_SD = 0 V`), `U103` monitors `+3V3_SD` on Pin 5 (`SENSE`). Only after `+3V3_SD` rises above `2.79 V + V_HYS` and remains stable for `20 ms` typical (`CT` left open) does `U103` release `SD_READY` HIGH (pulled up by `R145 = 10 kΩ` to `+3V3_MCU`), both notifying `U1.R17 (P407)` and unlocking `U105` so `U106`/`U107` may connect the `SDHI1` bus. If a card surge or upstream dip drags `+3V3_SD` below `2.79 V` for `> 20 µs`, `U103` immediately pulls `SD_READY` LOW, hardware-isolating all six SDIO lines before card internal logic loses regulation.

=== Inter-Chip Signal Provenance

#chip_signal_flow(
  caption: [Complete 6-pin signal provenance for `U103` (`TPS3808G30DBVR`, TI `DBV0006A` SOT-23-6) verified against `exports/ereader_rev1_netlist.xml`.],
  (
    ([`1`\ `RESET#` (`SD_READY`)], [OUT (OD)], [`R145` (`10 kΩ` PU to `+3V3_MCU`) + `TP101` + `U105.6 (IN2)` + `U1.R17 (P407)`], [`+3V3_MCU` · Active-HIGH power-good (`0 V` when `+3V3_SD` off/brownout, `3.30 V` when ready).]),
    ([`2`\ `GND`], [GND], [`GND` plane (`In1`) + `TP102` (`GND`, P08)], [`0 V` · Reference for `2.79 V` internal bandgap comparator.]),
    ([`3`\ `MR#`], [IN], [`+3V3_MCU` direct tie], [`+3V3_MCU` · Manual reset permanently de-asserted (`V_IH ≥ 0.7 VDD`).]),
    ([`4`\ `CT`], [NC], [Intentional open (`unconnected-(U103-CT-Pad4)`)], [Timing · Open `CT` selects fixed `20 ms` typ (`12–28 ms`) delay per `SBVS050N` §6.6.]),
    ([`5`\ `SENSE` (`+3V3_SD`)], [IN], [`+3V3_SD` island (`U102.5`, `C139`, `C140`, `J100.4`, `TP100`)], [`+3V3_SD` · Directly senses card rail (`I_SENSE ≤ 1.7 µA`).]),
    ([`6`\ `VDD` (`+3V3_MCU`)], [PWR], [`+3V3_MCU` + `C141` (`100 nF 50 V X7R`, P08)], [`+3V3_MCU` · Continuous host power ensures valid `VOL` down to `VDD = 0.8 V` (`V_POR`).]),
  ),
)

=== Schematic vs. Official TI Datasheet Crops

#chip_figure_pair(
  "assets/sch_crops/sch_U103.png",
  [Live schematic crop of `U103` (`TPS3808G30DBVR`), `C141`, `R145 = 10 kΩ`, `TP100–TP103`, and `U105` on Sheet P08.],
  "assets/ds_mcu_pwr/ds_tps3808g30_pinout.png",
  [Official TI `TPS3808` datasheet (`SBVS050N`) p.4, Figure 5-1 & Table 5-1: `DBV` 6-pin SOT-23 pinout verifying `1=RESET#, 2=GND, 3=MR#, 4=CT, 5=SENSE, 6=VDD`.],
  caption: [`U103` (`TPS3808G30DBVR`) live P08 schematic crop paired with official TI `DBV` pinout.],
) <fig-ch02-u103>

=== Quantitative Threshold, Delay & Pull-Up Proofs

#math_proof_box("U103 Threshold Window, Hysteresis, Delay Margin & Open-Drain Sink Budget (SBVS050N)", [
  *1. Falling Brownout & Rising Release Thresholds.* Per TI `SBVS050N` Section 6.5 (`TPS3808G30`, `-40 °C to +85 °C`, `±1.25%` accuracy, `V_HYS = 1%` typ / `2.5%` max):
  $ V_"IT-" in 2.79" V" times (1 plus.minus 0.0125) = [2.755, 2.825]" V" quad (> 2.70" V" "SD min spec") $
  $ V_"IT+,max" = 2.825" V" times 1.025 = 2.896" V" < 2.90" V" quad ("leaves " +196" mV below " V_"SD,min" = 3.092" V") $
  Thus `U103` is mathematically guaranteed to trip *before* `+3V3_SD` drops below the `2.70 V` SD operating floor and to release reliably *below* the worst-case loaded `+3V3_SD` voltage.

  *2. Stabilization Delay & Fault Glitch Filter.* With Pin 4 (`CT`) unconnected (`SBVS050N` Section 6.6), $t_d in [12, 28]" ms"$ (`20 ms` typ; Ngspice verified `19.79 ms`), giving `> 12×` margin above the SD Physical Layer `1 ms` post-power-ramp clock-start requirement. Falling `SENSE`-to-`RESET#` response is `20 µs` typ, rejecting sub-microsecond switching noise while isolating brownouts well before `C139` (`22 µF`) decays.

  *3. Open-Drain Output & Quiescent Current.* Pull-up `R145 = 10 kΩ` sets low-state sink current to $I_"OL" = frac(3.30" V", 10" k"Omega) = 0.33" mA" << 1.0" mA"$ rating (`V_OL ≤ 0.4 V`, typ `~0.08 V`); high-state leakage (`≤ 300 nA`) produces `< 3 mV` drop. Quiescent current is only `2.4 µA` typ (`5 µA` max).
])

=== Bench Testability, Footprint & Keep-Out Margins

#testability_footprint_box(
  [
    - *`TP101` (`SD_READY`, `Ø1.5 mm` pad, `in_bom=no`):* `0 V` when `+3V3_SD` is off or `< 2.79 V`; transitions to `3.30 V` exactly `12–28 ms` (`~20 ms` typ) after `TP100` crosses `2.83 V`.
    - *Bring-Up Check:* Dual-channel scope capture on `TP100` (Ch1) + `TP101` (Ch2) directly validates the `19.8 ms` Ngspice waveform in @fig-ch02-microsd-sim.
  ],
  [
    - *Footprint:* `Package_TO_SOT_SMD:SOT-23-6` matching TI `DBV0006A` (`2.90 × 1.60 mm`, `0.95 mm` pitch).
  ],
  [
    - *Critical `CT` Pad Hygiene:* Leave Pin 4 (`CT`) as a bare isolated pad with *zero trace stub* and no adjacent switching plane copper (`C_par < 10 pF`) so parasitic capacitance cannot stretch the `20 ms` open-pin delay. Place `C141` (`100 nF`) within `2 mm` of Pin 6 (`VDD`).
  ],
)

// ============================================================================
// 2.7 U104 & U105 — SN74LVC1G97DBVR
// ============================================================================
== Sheet P08: Glitch-Free Hardware Interlock Gates (`U104`, `U105`)

#chip_header(
  "U104, U105",
  "SN74LVC1G97DBVR",
  "Dual Configurable Multi-Function Logic Gates Wired as 2-Input Hardware AND Interlocks (I_off)",
  "microsd.kicad_sch",
  8,
  "+3V3_MCU (1.65–5.50 V, 3.30 V nom)",
  "Package_TO_SOT_SMD:SOT-23-6",
  "PASS",
)

=== Purpose & System Role

`U104` and `U105` implement two single-gate hardware interlocks that eliminate firmware race conditions and power-up glitches:
- *`U104` (Power-Enable Interlock):* Computes $"SD_PWR_ON" = "SD_PWR_EN" and "MCU_RESET_N"$. Even if `U1.N6 (P106)` floats or experiences leakage during rail ramp or debugger reset, `MCU_RESET_N = 0` holds `U102` unconditionally OFF.
- *`U105` (Bus-Isolation Interlock):* Computes $"SD_IO_EN" = "SD_IO_REQ" and "SD_READY"$. Firmware cannot close `U106`/`U107` before `U103` confirms `+3V3_SD` is valid (`20 ms` settled), and any mid-transfer `+3V3_SD` brownout drops `SD_IO_EN` to `0 V` in hardware without waiting for an MCU interrupt.

Both devices include `I_off` partial-power-down protection and `5.5 V`-tolerant Schmitt-trigger inputs, providing clean hysteresis on slow-rising control nodes.

=== Inter-Chip Signal Provenance

#chip_signal_flow(
  caption: [Complete pin-level signal provenance for `U104` and `U105` (`SN74LVC1G97DBVR`, `DBV0006A`) verified against `exports/ereader_rev1_netlist.xml` and TI `SCES416O` Table 7-1.],
  (
    ([`U104.1` (`IN1 / B`), `U104.2` (`GND`)], [IN/GND], [`GND` plane (`In1`)], [`0 V` · Tying `B = L` configures `SN74LVC1G97` as `Y = A · C` per TI `SCES416O` Table 7-1.]),
    ([`U104.3` (`IN0 / A`)], [IN], [`SD_PWR_EN` ← `U1.N6 (P106)` + `R146` (`10 kΩ` PD to `GND`, P08)], [`+3V3_MCU` · Firmware microSD power request; `R146` guarantees LOW when MCU Hi-Z.]),
    ([`U104.6` (`IN2 / C`)], [IN], [`MCU_RESET_N` ← `U2.6` (`TPS389001`, P04) + `U1.D5`, `U101.A4`, `TP8`], [`+3V3_MCU` · Global hardware reset lockout.]),
    ([`U104.4` (`Y`), `U104.5` (`VCC`)], [OUT/PWR], [`Y → SD_PWR_ON → U102.1 (ON)` + `R144` (`10 kΩ` PD); `VCC → +3V3_MCU` + `C142` (`100 nF`)], [`+3V3_MCU` · `R144` guarantees `SD_PWR_ON = 0 V` while `VCC < 1.2 V`.]),
    ([`U105.1` (`IN1 / B`), `U105.2` (`GND`)], [IN/GND], [`GND` plane (`In1`)], [`0 V` · Configures `U105` identically as 2-input positive AND gate (`Y = A · C`).]),
    ([`U105.3` (`IN0 / A`)], [IN], [`SD_IO_REQ` ← `U1.L13 (P414)` + `R147` (`10 kΩ` PD to `GND`, P08)], [`+3V3_MCU` · Firmware SDIO bus-connect request; `R147` holds LOW in boot/reset.]),
    ([`U105.6` (`IN2 / C`)], [IN], [`SD_READY` ← `U103.1` (`TPS3808G30`, P08) + `R145` (`10 kΩ` PU) + `TP101` + `U1.R17`], [`+3V3_MCU` · Hardware power-good qualification (`+3V3_SD > 2.79 V` for `20 ms`).]),
    ([`U105.4` (`Y`), `U105.5` (`VCC`)], [OUT/PWR], [`Y → SD_IO_EN → U106.1,4,11,15` + `U107.1,4` + `R148` (`10 kΩ` PD) + `TP103`; `VCC → +3V3_MCU` + `C143` (`100 nF`)], [`+3V3_MCU` · Drives all 6 active `TMUX1511` `SEL` inputs (`18 pF` total).]),
  ),
)

=== Schematic vs. Official TI Datasheet Crops

#chip_figure_pair(
  "assets/sch_crops/sch_U104.png",
  [Live schematic crop of `U104` (`SN74LVC1G97DBVR`, `IN1=GND`, `IN0=SD_PWR_EN`, `IN2=MCU_RESET_N`, `Y=SD_PWR_ON`) with `R146`/`R144` (`10 kΩ` PDs) and `U102` on Sheet P08.],
  "assets/ds_mcu_pwr/ds_sn74lvc1g97_pinout.png",
  [Official TI `SN74LVC1G97` datasheet (`SCES416O`) p.3, Figure 4-1 (`DBV` 6-Pin SOT-23): `1=B, 2=GND, 3=A, 4=Y, 5=VCC, 6=C`. Table 7-1 (p.10) proves `B = L => Y = A · C`.],
  caption: [`U104` (`SN74LVC1G97DBVR`) live P08 schematic crop paired with official TI `DBV` pin configuration.],
) <fig-ch02-u104>

=== Quantitative Truth-Table, Glitch-Rejection & Timing Proofs

#math_proof_box("SN74LVC1G97 Truth-Table Verification, Boot-Glitch Bound & Brownout Isolation Speed (SCES416O)", [
  *1. Formal Function Table Proof (TI `SCES416O` Table 7-1, p.10).* With Pin 1 (`B`) strapped to `GND` (`L`), the four remaining input rows of Table 7-1 reduce identically to a 2-input positive AND gate:
  - `(C=L, B=L, A=L) -> Y=L`; `(C=L, B=L, A=H) -> Y=L`; `(C=H, B=L, A=L) -> Y=L`; `(C=H, B=L, A=H) -> Y=H` $quad ==> quad Y = A dot C$.
  _(Audit note: TI's own schematic graphic in Fig. 7-4 on p.11 contains a known datasheet illustration swap; Table 7-1 on p.10 is the authoritative silicon truth table and matches our `Pin 1 = GND` wiring.)_

  *2. Boot-Ramp Zero-Glitch Proof (`R146, R147, R144, R148 = 10 kΩ`).* Even under a worst-case `20 µA` MCU GPIO Hi-Z leakage pulse during rail ramp (`0..5 ms` in `sim/bench_memory.py`):
  $ V_"in,leak" = (20" "mu"A")(10" k"Omega) = 0.200" V" << V_"T-,min" approx 0.70" V" quad ("at " V_"CC" = 3.3" V") $
  And while `+3V3_MCU < 1.2 V` (output stage inactive), output pull-downs `R144`/`R148` (`10 kΩ`) clamp `SD_PWR_ON` and `SD_IO_EN` to `0.00 mV` (confirmed in @fig-ch02-microsd-sim).

  *3. Total Brownout Isolation Latency.* Combining `U103` sense delay (`20 µs`), `U105` propagation delay (`t_pd = 1.5–6.3 ns` @ `3.3 V ± 0.3 V`, `-40..+85 °C`, `SCES416O` §5.6), and `U106`/`U107` switch turn-off (`t_TRAN ≤ 55 ns`, `SCDS390B` §5.7):
  $ t_"iso,total" = 20" "mu"s" + 6.3" ns" + 55" ns" = 20.06" "mu"s" $
  Even at `250 mA` card draw, `C139 = 22 µF` drops only $Delta V = frac((0.25" A")(20.06" "mu"s"), 22" "mu"F") = 0.23" V"$ during that `20 µs` window — isolating the bus long before `+3V3_SD` collapses. Static load on `U105.4` is `0.33 mA` (`R148`) plus `6 × 3 pF = 18 pF` (`TMUX1511` `SEL`), trivially driven by the `±24 mA` LVC output stage.
])

=== Bench Testability, Footprint & Keep-Out Margins

#testability_footprint_box(
  [
    - *`TP103` (`SD_IO_EN`, `Ø1.0 mm` pad, `in_bom=no`):* Direct probe of `U105.4` (`0 V` idle/brownout, `3.30 V` active when `SD_IO_REQ = 1` and `SD_READY = 1`).
    - *Companion Hooks:* `R144` pad probes `U104.4` (`SD_PWR_ON`); `R146`/`R147` pads verify `SD_PWR_EN`/`SD_IO_REQ` firmware state.
  ],
  [
    - *Footprint:* `Package_TO_SOT_SMD:SOT-23-6` (`DBV0006A`, `2.90 × 1.60 mm`, `0.95 mm` pitch).
  ],
  [
    - *Placement:* Place `C142` (`100 nF`) beside `U104.5` and `C143` (`100 nF`) beside `U105.5` (`< 2 mm`); keep `R144`/`R148` pull-downs close to `U102.1` and `U106/U107` `SEL` bus respectively.
  ],
)

// ============================================================================
// 2.8 U106 & U107 — TMUX1511RSVR
// ============================================================================
== Sheet P08: 6-Channel `I_off` SDIO Bus Isolators (`U106`, `U107`)

#chip_header(
  "U106, U107",
  "TMUX1511RSVR",
  "Dual 4-Channel 1:1 SPST Analog/Digital Switches (2 Ω Ron, 3.3 pF Con, 3 GHz, Powered-Off Prot.)",
  "microsd.kicad_sch",
  8,
  "+3V3_MCU (1.50–5.50 V, 3.30 V nom)",
  "Package_DFN_QFN:UQFN-16_1.8x2.6mm_P0.4mm",
  "PASS",
)

=== Purpose & System Role

`U106` and `U107` provide true bidirectional, zero-direction-pin galvanic signal isolation across all six `SDHI1` lines (`DAT0–DAT3` on `U106`; `CLK` and `CMD` on `U107`, with unused channels `3` and `4` of `U107` disabled via `SEL3 = SEL4 = GND`). Unlike passive MOSFET level shifters or standard CMOS buffers, `TMUX1511` implements TI's *Powered-Off Protection* (`I_POFF ≤ 2 µA` up to `3.6 V` when `VDD = 0 V`) and ultra-low off-state leakage (`≤ 100 nA` when `SEL = 0 V`), guaranteeing zero back-powering in either direction while adding only `2.0 Ω` (`67 ps` propagation delay) in series with the `50 MHz` High-Speed SDIO bus.

=== Inter-Chip Signal Provenance

#chip_signal_flow(
  caption: [Complete 16-pin channel allocation for `U106` and `U107` (`TMUX1511RSVR`, TI `RSV0016A`) verified against `exports/ereader_rev1_netlist.xml`.],
  (
    ([`U106.10 ↔ 9`\ `S3 ↔ D3` (`DAT0`)], [I/O], [`R152` (`33 Ω`) ← `SD_DAT0` (`U1.L14, P402`) ↔ `SD_DAT0_CARD` (`J100.7`, `R158`, `D100`)], [`+3V3_MCU` / `+3V3_SD` · Controlled by `U106.11 (SEL3) = SD_IO_EN`.]),
    ([`U106.14 ↔ 13`\ `S4 ↔ D4` (`DAT1`)], [I/O], [`R153` (`33 Ω`) ← `SD_DAT1` (`U1.H13, P403`) ↔ `SD_DAT1_CARD` (`J100.8`, `R159`, `D101`)], [`+3V3_MCU` / `+3V3_SD` · Controlled by `U106.15 (SEL4) = SD_IO_EN`.]),
    ([`U106.2 ↔ 3`\ `S1 ↔ D1` (`DAT2`)], [I/O], [`R154` (`33 Ω`) ← `SD_DAT2` (`U1.J13, P404`) ↔ `SD_DAT2_CARD` (`J100.1`, `R160`, `D102`)], [`+3V3_MCU` / `+3V3_SD` · Controlled by `U106.1 (SEL1) = SD_IO_EN`.]),
    ([`U106.5 ↔ 6`\ `S2 ↔ D2` (`DAT3`)], [I/O], [`R155` (`33 Ω`) ← `SD_DAT3` (`U1.G12, P405`) ↔ `SD_DAT3_CARD` (`J100.2`, `R161`, `D103`)], [`+3V3_MCU` / `+3V3_SD` · Controlled by `U106.4 (SEL2) = SD_IO_EN`.]),
    ([`U107.2 ↔ 3`\ `S1 ↔ D1` (`CLK`)], [I/O], [`R157` (`33 Ω`) ← `SD_CLK` (`U1.P17, P400`) ↔ `SD_CLK_CARD` (`J100.5`, `D105`)], [`+3V3_MCU` / `+3V3_SD` · Controlled by `U107.1 (SEL1) = SD_IO_EN`; no card PU.]),
    ([`U107.5 ↔ 6`\ `S2 ↔ D2` (`CMD`)], [I/O], [`R156` (`33 Ω`) ← `SD_CMD` (`U1.N17, P401`) ↔ `SD_CMD_CARD` (`J100.3`, `R162`, `D104`)], [`+3V3_MCU` / `+3V3_SD` · Controlled by `U107.4 (SEL2) = SD_IO_EN`.]),
    ([`U107.11, 15` (`SEL3, 4`)\ `U107.9, 10, 13, 14`], [IN/NC], [`SEL3/SEL4 → GND` (disabled); `S3/D3/S4/D4` open NC], [`0 V` · Unused channels safely parked OFF (zero floating logic inputs).]),
    ([`U106/107.16` (`VDD`)\ `U106/107.8` (`GND`)], [PWR/GND], [`VDD → +3V3_MCU` + `C144`, `C145` (`2× 100 nF`); `GND → In1`; Pins `7, 12` are `NC`], [`+3V3_MCU` · `I_DD = 37 µA` typ (`70 µA` max) per IC.]),
  ),
)

=== Schematic vs. Official TI Datasheet Crops

#chip_figure_pair(
  "assets/sch_crops/sch_U106.png",
  [Live schematic crop of `U106A–D` and `U107B` (`TMUX1511RSVR`) bridging `R152–R156` (`33 Ω` host series damping) to `R158–R162` (`47 kΩ` `+3V3_SD` PUs) and `D100–D104`.],
  "assets/ds_mcu_pwr/ds_tmux1511_pinout.png",
  [Official TI `TMUX1511` datasheet (`SCDS390B`) p.3, Figure 4-3: `RSV` 16-pin UQFN Top View confirming `SEL1..4 = 1,4,11,15`, `S/D = 2/3, 5/6, 10/9, 14/13`, `VDD=16`, `GND=8`, `NC=7,12`.],
  caption: [`U106`/`U107` (`TMUX1511RSVR`) live P08 schematic crop paired with official TI `RSV0016A` UQFN-16 pinout.],
) <fig-ch02-u106>

=== Quantitative Signal-Integrity & Off-Isolation Proofs

#math_proof_box("TMUX1511 50 MHz SD High-Speed RC Bandwidth, Skew & Back-Power Leakage Proof (SCDS390B)", [
  *1. Series Damping & RC Edge Budget.* Combining `RA8P1` GPIO output resistance ($R_"drv" approx 15" "Omega$), host series damping `R152–R157` (`33 Ω ±1%`, `RC0603FR-0733RL`), and `TMUX1511` switch resistance ($R_"ON" = 2.0" "Omega$ typ, $4.5" "Omega$ max across `-40..+125 °C`, `SCDS390B` §5.5):
  $ R_"tot,typ" = 15 + 33 + 2.0 = 50.0" "Omega, quad R_"tot,max" = 15 + 33 + 4.5 = 52.5" "Omega quad ("matched to " 50" "Omega " trace") $
  Total worst-case card-side capacitive load sums `TMUX1511` $C_"ON,max" = 6.0" pF"$ (`3.3 pF` typ), `ESD441` $C_L = 1.0" pF"$, PCB trace $C_"pcb" approx 5.0" pF"$, and microSD card input $C_"card,max" = 10.0" pF"$ ($C_"tot,max" = 22.0" pF"$):
  $ f_(-3" dB,min") = frac(1, 2 pi R_"tot,max" C_"tot,max") = frac(1, 2 pi (52.5" "Omega)(22.0" pF")) = 137.8" MHz" quad (2.76 times "above " 50" MHz SD_CLK") $
  $ t_"rise,10-90%" approx 2.2 R_"tot,max" C_"tot,max" = 2.54" ns" < 3.0" ns" quad ("meets SD High-Speed " 50" MHz edge spec") $

  *2. Propagation Delay & Inter-Channel Skew.* TI `SCDS390B` §5.7 guarantees $t_"PD" = 67" ps"$ and inter-channel skew $t_"SK(P)" = 10" ps"$ (`0.05%` of the `20 ns` `50 MHz` period) with `3 GHz` `-3 dB` intrinsic switch bandwidth.

  *3. Zero Back-Powering Leakage Proof.* When `SD_IO_EN = 0`, `TMUX1511` off-state leakage is $I_"S(OFF)" <= 100" nA"$ (`0.03 nA` typ). Across all 6 isolated channels, maximum parasitic voltage induced across `R143 = 330 Ω` on an unpowered `+3V3_SD` island is:
  $ V_"backfeed,max" = (6 times 100" nA")(330" "Omega) = 0.198" mV" << 300" mV SD cold-reset threshold" $
  Even if `+3V3_MCU = 0 V` while a foreign voltage up to `3.6 V` appears on `J100`, `I_POFF ≤ 2 µA` (`0.01 µA` typ) blocks reverse current into `U1`.
])

=== Bench Testability, Footprint & Keep-Out Margins

#testability_footprint_box(
  [
    - *`TP103` (`SD_IO_EN`, `Ø1.0 mm`):* Confirms switch gate state (`0 V` isolated, `3.30 V` closed).
    - *In-Circuit Probing:* `R152–R157` (`0603` pads) expose host-side `SDHI1` signals, while `R158–R162` expose card-side `DAT0..3`/`CMD` for direct insertion-loss or back-powering verification.
  ],
  [
    - *Footprint:* `Package_DFN_QFN:UQFN-16_1.8x2.6mm_P0.4mm` matching TI `RSV0016A` (`1.80 × 2.60 mm`, `0.40 mm` lead pitch, no exposed center pad).
    - *DFM Check:* `0.40 mm` pitch (`~0.20 mm` pad / `0.20 mm` gap) is well inside JLCPCB 8-layer ENIG assembly rules (`≥ 0.09 mm` mask sliver).
  ],
  [
    - *Topology & Length Matching:* Place `U106`/`U107` adjacent to `J100` so high-speed `SD_*_CARD` stubs are `< 8 mm`; match `SD_CLK`, `SD_CMD`, and `SD_DAT0..3` lengths within `±5 mm` (`±30 ps`) over continuous `In1 GND`. Place `C144`/`C145` (`100 nF`) within `2 mm` of Pin 16 (`VDD`).
  ],
)

// ============================================================================
// 2.9 D100–D106 — ESD441DPYR
// ============================================================================
== Sheet P08: microSD IEC 61000-4-2 ESD Protection Array (`D100–D106`)

#chip_header(
  "D100–D106",
  "ESD441DPYR",
  "7× Single-Channel ±30 kV Unidirectional Low-Capacitance ESD Diodes (VRWM = 5.5 V, CL = 1.0 pF)",
  "microsd.kicad_sch",
  8,
  "+3V3_SD / +3V3_MCU -> GND Clamp",
  "Package_SON:Texas_DPY0002A_0.6x1mm_P0.65mm",
  "PASS",
)

=== Purpose & System Role

Seven discrete `ESD441DPYR` TVS diodes (`D100–D106`) guard every exposed user-touchable signal pin entering `J100`: `DAT0` (`D100`), `DAT1` (`D101`), `DAT2` (`D102`), `DAT3` (`D103`), `CMD` (`D104`), `CLK` (`D105`), and mechanical card-detect `CD_B` (`D106`). Discrete 2-pin `DFN1006` (`0402`-equivalent) diodes were selected over a multi-channel array so each diode can sit directly inline with its target `J100` pad with zero routing detours or cross-channel coupling, shunting `±30 kV` human-body card-insertion ESD straight into the stitched `In1 GND` plane ahead of `U106`/`U107` and `R151`.

=== Inter-Chip Signal Provenance

#chip_signal_flow(
  caption: [Complete netlist mapping for `D100–D106` (`ESD441DPYR`, `DPY0002A`) verified against `exports/ereader_rev1_netlist.xml`.],
  (
    ([`D100–D103` (`Pin 1 → Pin 2`)], [SHUNT], [`SD_DAT0..DAT3_CARD` (`J100.7, 8, 1, 2` / `U106` / `R158–R161`) → `GND`], [`+3V3_SD` · `±30 kV` contact/air IEC 61000-4-2 clamp (`Pin 1 = IO`, `Pin 2 = GND`).]),
    ([`D104, D105` (`Pin 1 → Pin 2`)], [SHUNT], [`SD_CMD_CARD` (`J100.3` / `U107.6` / `R162`), `SD_CLK_CARD` (`J100.5` / `U107.3`) → `GND`], [`+3V3_SD` · Protects `CMD` and `50 MHz` `CLK` with `1.0 pF` typ shunt load.]),
    ([`D106` (`Pin 1 → Pin 2`)], [SHUNT], [`J100.MP2 (CD_B)` / `R150` (`10 kΩ`) / `R151` (`1 kΩ` → `U1.F14`) → `GND`], [`+3V3_MCU` · Primary ESD clamp ahead of `R151` series current limiter.]),
  ),
)

=== Schematic vs. Official TI Datasheet Crops

#chip_figure_pair(
  "assets/sch_crops/sch_D100.png",
  [Live schematic crop of `D100`, `D101` (`ESD441DPYR`) and `R158–R160` (`47 kΩ`) on `SD_DAT0_CARD` / `SD_DAT1_CARD` (Sheet P08).],
  "assets/ds_mcu_pwr/ds_esd441_pinout.png",
  [Official TI `ESD441` datasheet (`SLVSH26C`) p.3, Figure 4-2 & Table 4-1: `DPY` 2-pin DFN1006 Top View verifying `Pin 1 = IO` (marked bar end), `Pin 2 = GND`.],
  caption: [`D100–D106` (`ESD441DPYR`) live P08 schematic crop paired with official TI `DPY0002A` pinout.],
) <fig-ch02-d100>

=== Quantitative ESD Clamping, Polarity & Capacitance Proofs

#math_proof_box("ESD441DPYR Standoff, TLP Clamping, Polarity Warning & Capacitance Reconciliation (SLVSH26C)", [
  *1. Standoff & Clamping Margin (`DPY` Package, TI `SLVSH26C` Section 5.6).*
  - Reverse standoff voltage $V_"RWM" = 5.5" V"$ ($1.67 times$ above `3.30 V` rail) with ultra-low leakage $I_"LEAK" = 1" nA"$ typ (`50 nA` max @ `5.5 V`), ensuring zero loading on `47 kΩ` pull-ups (`50 nA × 47 kΩ = 2.35 mV`).
  - DC breakdown $V_"BR" in [6.0, 8.0]" V"$ (`7.0 V` typ @ `1 mA`); TLP clamping voltage at `16 A` (`8 kV` IEC contact equivalent) is $V_"CLAMP" = 8.2" V"$ (`IO -> GND`) and $3.8" V"$ (`GND -> IO`) with dynamic resistance $R_"DYN" = 0.16" "Omega$; `8/20 µs` surge rating is `6 A` (`8.6 V` clamp).

  *2. Capacitance & Bandwidth Margin.* Official TI `SLVSH26C` p.6 (aligned with P08 schematic note `SD-002`) specifies $C_L = 1.0" pF"$ typ (`f = 1 MHz`, `-3 dB` bandwidth `2 GHz`, `40×` above `50 MHz` `SD_CLK`), representing `< 4.6%` of the `22 pF` total SDIO bus budget proven in Section 2.9 (`f_-3dB = 137.8 MHz`).

  *3. Assembly Polarity Constraint (Unidirectional Silicon).* Although KiCad renders `Device:D_TVS` with a generic bidirectional symbol, `ESD441DPYR` is *unidirectional* (`SLVSH26C` p.1/p.3: `Pin 1 = IO` marked with top cathode bar, `Pin 2 = GND`). Reversing a diode during SMT placement would forward-bias it at `~0.7 V` and clamp the `3.3 V` SD signal LOW; the pick-and-place polarity marker on `Package_SON:Texas_DPY0002A_0.6x1mm_P0.65mm` must be verified during First Article Inspection (FAI).
])

=== Bench Testability, Footprint & Keep-Out Margins

#testability_footprint_box(
  [
    - *Diode-Mode FAI Check:* With power OFF, DMM diode check from `J100` signal pad (`Pin 1`) to `GND` (`Pin 2`) reads `OL` (`> 2 V`) forward and `~0.6–0.7 V` with probes reversed (`GND -> IO`), instantly confirming correct unidirectional polarity on all 7 parts.
  ],
  [
    - *Footprint:* `Package_SON:Texas_DPY0002A_0.6x1mm_P0.65mm` (`1.00 × 0.60 mm` DFN1006, `0.65 mm` pad pitch, `0.40 mm` height).
  ],
  [
    - *ESD Layout Rule:* Place `D100–D106` within `2 mm` of `J100` pins *directly on the routed trace* (zero T-stub), with a dedicated `0.20 mm` ground via immediately off `Pin 2` into `In1 GND` (`< 0.5 nH` return inductance). Conformal coat over `D100–D106` (masked strictly outside `J100` contact aperture).
  ],
)

// ============================================================================
// 2.10 CHAPTER 2 TEST-POINT MAP & BENCH BRING-UP PROTOCOL
// ============================================================================
== Bench Test-Point Map (`TP100–TP106`) & Bring-Up Verification Protocol

Every Chapter 2 test point is a bare ENIG copper pad (`in_bom=no`, excluded from BOM purchase count) paired with a dedicated local `GND` reference pad on each sheet (`TP104` on P06, `TP106` on P07, `TP102` on P08) so high-speed memory and power-cycle measurements can be performed with short ground springs.

#eng_table(
  columns: (0.62fr, 0.42fr, 0.92fr, 0.62fr, 1.15fr, 1.27fr),
  align: (left, center, left, center, left, left),
  text-size: 7.4pt,
  inset: (x: 4.0pt, y: 3.1pt),
  caption: [Complete Chapter 2 bench test-point register (`TP100–TP106`, all `in_bom=no`) across Sheets P06–P08.],
  [*RefDes*], [*Pg*], [*Net*], [*Pad*], [*Expected Idle / Off*], [*Expected Active / Bring-Up Signature*],
  [`TP104`], [`P06`], [`GND`], [`Ø1.5 mm`], [`0.000 V`], [Local `133 MHz` SDRAM probe return beside `U100`],
  [`TP105`], [`P07`], [`NOR_CS_N`], [`Ø1.0 mm`], [`3.30 V` (`R140` PU)], [`0 V` active-LOW bursts during `OSPI0` read/XIP],
  [`TP106`], [`P07`], [`GND`], [`Ø1.5 mm`], [`0.000 V`], [Local `133 MHz` Octal-NOR probe return beside `U101`],
  [`TP100`], [`P08`], [`+3V3_SD`], [`Ø1.5 mm`], [`< 0.30 V` (`SD_PWR_EN=0`)], [`3.30 V` (`0.92 ms` rise; `< 35 ms` bleed to `< 0.30 V`)],
  [`TP101`], [`P08`], [`SD_READY`], [`Ø1.5 mm`], [`0.00 V` (`+3V3_SD < 2.79 V`)], [`3.30 V` exactly `12–28 ms` (`~20 ms`) after `+3V3_SD > 2.83 V`],
  [`TP102`], [`P08`], [`GND`], [`Ø1.5 mm`], [`0.000 V`], [Local microSD power-cycle / ESD return beside `U103`],
  [`TP103`], [`P08`], [`SD_IO_EN`], [`Ø1.0 mm`], [`0.00 V` (isolated)], [`3.30 V` only when `SD_IO_REQ = 1` AND `SD_READY = 1`],
) <tab-ch02-tp-map>

=== Ordered Bring-Up Verification Checklist (P06–P08)

1. *Unpowered Continuity & Diode FAI:* Confirm `> 10 kΩ` from `+3V3_MCU` and `+3V3_SD` (`TP100`) to `GND` (`TP102`/`TP104`/`TP106`); diode-check `D100–D106` polarity at `J100` pads.
2. *Static Power & Reset Lockout:* Power `+3V3_MCU` with `U1` held in reset (`TP8 = 0 V`). Confirm `TP105 (NOR_CS_N) ≈ 3.30 V`, `NOR_DS_HOST ≈ 0.00 V` (`R163` PD), `SDRAM_CKE ≈ 0 V`, `SDRAM_CS_N/RAS_N/CAS_N/WE_N/DQM0..1 ≈ 3.30 V`, and `TP100 = TP101 = TP103 = 0.00 V`.
3. *Octal NOR Flash Bring-Up (`U101`):* Issue 1-bit SPI JEDEC Read-ID (`9Fh`) over `OSPI0` while triggering on `TP105` and verify ISSI `IS25LX512M` ID bytes (`0x9D, 0x5A, 0x1A`); then switch to Octal DDR (`133 MHz` with `DQS` calibration) and run a full `64 MiB` CRC read-back.
4. *SDRAM Bring-Up (`U100`):* Initialize `RA8P1` SDRAM bus at `66 MHz` then `133 MHz` (`CL = 3`, `t_REFI = 7.81 µs`), verify clean monotonic `SDRAM_CLK` at `R43` referenced to `TP104`, and pass a full `64 MiB` March-C / walking-ones memory test.
5. *microSD Power-Cycle & Isolation Capture (`J100`, `U102–U107`):* Capture `TP100`, `TP101`, and `TP103` against `TP102` while toggling `SD_PWR_EN` and `SD_IO_REQ` with a card seated; verify `~1 ms` soft-start, `~20 ms` `SD_READY` delay, `0 V` card-side `DAT/CMD/CLK` backfeed when `SD_IO_EN = 0`, `< 35 ms` discharge to `< 0.30 V` on power-off, and sustained `50 MHz` 4-bit `SDHI1` sequential R/W.
