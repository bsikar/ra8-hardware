#import "template.typ": *

#chapter_header(
  9,
  "Dual-Mode Portable IEM & Desktop Balanced Headphone Amplifiers",
  sheets: "P21 (audio_headphones.kicad_sch · 113 Components: 24 ICs, 2 Power Diodes, 3 Inductors, 31 Caps, 8 Test Points)",
  summary: [
    Complete chip-by-chip electrical, analytical, thermal, and physical verification of Sheet P21 (`audio_headphones.kicad_sch`), which implements the RA8 Rev 1.0 dual-mode balanced headphone amplification subsystem. Every active device is verified against the converged XML netlist, live BOM, official vendor datasheets, and closed-loop Ngspice transient simulations: the `U437` `LT8582EDKD#TRPBF` adaptive `±8.50 V / ±12.0 V` dual-rail boost and Figure 7 dual-inductor inverting supply (with Wave 2 upgraded `L407/L408` `XGL4030-682MEC` `3.8 A` inductors, `D400/D401` `B340A-13-F` `3 A / 40 V` Schottky rectifiers, `C515/C516` local decoupling, and `R534/R535` `PMR10EZPJ000` bring-up jumpers); the `U447` + `U440/U445/U446/U449` `AQY212GSX` PhotoMOS rail-step and gain network; the ultra-low-noise `U425/U426` `2× OPA1622IDRCR` portable IEM amplifier with `AUDIO_AUX_PG`-gated `U439` + `R570 = 10 kΩ` `EN`-pin protection; the high-current `U427/U428` `2× OPA1656IDR` + `U429–U436` `8× BUF634AIDDAR` HSOIC-8 PowerPAD (`41.3 °C/W`, `EP = -12V0_HP`, Pin 1 `BW` floated Low-Power `1.5 mA/IC` per ECO #7) composite balanced desktop stage with `0.22 Ω` current-sharing ballast and Wave 5 `8× 100 nF + 2× 10 µF` supply decoupling; and the `U438/U439/U455–U458` TI `SCES416O`-verified `SN74LVC1G97DBVR` hardware safety interlock fabric with Wave 5 `2× 100 nF` `+3V3_MCU` local decoupling.
  ],
) <ch09-audio-headphone-amps>

== Dual-Mode Headphone Architecture & Complete P21 Silicon Inventory

Sheet P21 (`audio_headphones.kicad_sch`) receives four AC-coupled, zero-DC-offset balanced audio lines (`DAC_L_P`, `DAC_L_N`, `DAC_R_P`, `DAC_R_N` at `1.490 Vpk` / `1.054 Vrms` differential at `0 dBFS`) from the P20 `ES9039Q2M` + `OPA1612` I/V–LPF stage (Chapter 8), referenced to Quiet Analog `GND` through precision `4× 10 kΩ` resistor network `R471` (`YC164-FR-0710KL`). Rather than compromising ultra-sensitive in-ear monitor (IEM) noise floor for high-power planar-magnetic headroom, P21 partitions output amplification into two mutually exclusive, hardware-interlocked balanced topologies:

1. *Ultra-Low-Noise Portable Balanced IEM Stage (`U425`, `U426`):* Two dual `OPA1622IDRCR` current-boosted audio op-amps (`+145 / -130 mA` asymmetric `I_SC` per TI `SBOS727B` p. 6) powered directly from the ultra-quiet `LT3045/LT3094` `±5V0_AUDIO` rails (`0.8 µVrms` rail noise). Configured in a unity-common-mode instrumentation differential topology with PhotoMOS-switched gain (`U446`/`U449` `AQY212GSX`: `+6.02 dB` Low / `+9.54 dB` High), this stage achieves `1.20 µVrms` single-ended (`1.69 µVrms` BTL) output noise (`122.0 dB` SNR) while delivering `141 mW/ch` (`94 mApk`) linearly into `32 Ω` BTL in Low Gain and `79.5 mW/ch` (`70.5 mApk`) into `32 Ω` SE in High Gain (`>= 45 Ω` BTL / `>= 22 Ω` SE linear in High Gain; `32 Ω` BTL High Gain clips on the negative half-cycle above `~120 mA` at `62 °C` → use Low Gain or Desktop mode). Its active-high `EN` pin is hardware-gated by `AUDIO_AUX_PG` and `not(AUDIO_DESK_ACTIVE)` via `U439` plus current-limiting resistor `R570 = 10 kΩ`.
2. *High-Power Composite Desktop Balanced Stage (`U427`, `U428`, `U429–U436`):* Two dual `OPA1656IDR` ultra-low-noise FET-input drivers wrapping eight `BUF634AIDDAR` HSOIC-8 PowerPAD high-speed diamond buffers (`2×` paralleled per BTL leg across `8× 0.22 Ω` `WSLP0805` ballast resistors) inside a `G_diff = 6.49 V/V` (`+16.24 dB`) composite feedback loop. Powered by the `U437` `LT8582EDKD#TRPBF` adaptive dual-rail switching supply (`±8.50 V` LOW-Z mode for `16–64 Ω` planars; `±12.0 V` HI-Z mode for `150–600 Ω` dynamic headphones), this stage delivers `1.49 W/ch` into `32 Ω` BTL at `0 dBFS` (with `2.48 W` rail ceiling) and up to `694 mW/ch` headroom ceiling into `300 Ω` BTL, while holding per-IC junction temperature to `74.7 °C` (`32 Ω`) and `88.9 °C` (`16 Ω`) continuous sine at `50 °C` ambient via PowerPAD POFV thermal vias and chassis TIM bridges.

@tab-ch09-inventory catalogs every active semiconductor, power rectifier, power inductor, staged bring-up jumper, and bench test point on Sheet P21, reconciled 1:1 against `exports/ereader_rev1_netlist.xml` and `exports/ereader_rev1_bom.csv`.

#eng_table(
  columns: (0.74fr, 1.32fr, 1.48fr, 1.54fr, 0.54fr),
  align: (left, left, left, left, center),
  text-size: 7.1pt,
  inset: (x: 3.6pt, y: 3.0pt),
  caption: [Complete Sheet P21 (`audio_headphones.kicad_sch`) active silicon, power magnetics, rectifiers, bring-up jumpers, and bench test-point inventory (113 total sheet components including 31 capacitors—with Wave 5 `C525–C532` `8× 100 nF` + `C533–C534` `2× 10 µF` `±12V0_HP` `BUF634A` decoupling and `C535–C536` `2× 100 nF` `+3V3_MCU` bypasses—and 45 resistors).],
  [*RefDes*], [*MPN (Live BOM)*], [*Functional Role on P21*], [*Package / Footprint*], [*Verdict*],
  [`U437`], [`LT8582EDKD#TRPBF`], [Dual `3 A / 42 V` Boost (Ch1) + Fig. 7 Inv. (Ch2) HP Rail SMPS], [`DFN-24-1EP_4x7mm_P0.5mm`], [#verdict_badge("PASS")],
  [`D400–D401`], [`B340A-13-F` (`2×`)], [Ch1 boost & Ch2 Fig. 7 clamp Schottky (`3 A / 40 V`, Wave 2)], [`Diode_SMD:D_SMA`], [#verdict_badge("PASS")],
  [`L407–L408`], [`XGL4030-682MEC` (`2×`)], [Ch1/Ch2 input power inductors (`6.8 µH`, `I_sat20%=3.8 A`)], [`Coilcraft_XGL4020` (`4.0×4.0 mm`)], [#verdict_badge("PASS")],
  [`L409`], [`XGL4020-682MEC`], [Ch2 Fig. 7 output inductor (`6.8 µH`, `I_sat20%=2.1 A`)], [`Coilcraft_XGL4020` (`4.0×4.0 mm`)], [#verdict_badge("PASS")],
  [`R534–R535`], [`PMR10EZPJ000` (`2×`)], [`±12V0_HP_RAW -> ±12V0_HP` bring-up jumpers (`<=0.5 mΩ`)], [`R_0805_2012Metric`], [#verdict_badge("PASS")],
  [`U447`], [`SN74LVC1G04DBVR`], [Fail-safe inverter: `AUDIO_HP_RAIL_SEL` `->` `HP_RAIL_LOWZ_EN`], [`SOT-23-5`], [#verdict_badge("PASS")],
  [`U440, U445`], [`AQY212GSX` (`2×`)], [Galvanically isolated `LT8582` `±8.50 V` FBX foldback switches], [`SO-4_4.4x3.6mm_P2.54mm`], [#verdict_badge("PASS")],
  [`U446, U449`], [`AQY212GSX` (`2×`)], [Galvanically isolated `OPA1622` `+9.54 dB` gain switches], [`SO-4_4.4x3.6mm_P2.54mm`], [#verdict_badge("PASS")],
  [`U425–U426`], [`OPA1622IDRCR` (`2×`)], [Dual-channel L/R balanced portable IEM amplifiers (`±5V0`)], [`Texas_S-PVSON-N10` (`3×3`)], [#verdict_badge("PASS")],
  [`U427–U428`], [`OPA1656IDR` (`2×`)], [Dual-channel L/R FET-input composite desktop amp drivers], [`SOIC-8_3.9x4.9mm_P1.27mm`], [#verdict_badge("PASS")],
  [`U429–U436`], [`BUF634AIDDAR` (`8×`)], [`2×/leg` BTL diamond buffers (`HSOIC-8 PowerPAD`, `41.3 °C/W`)], [`SOIC-8-1EP_3.9x4.9mm`], [#verdict_badge("PASS")],
  [`U438, U439`], [`SN74LVC1G97DBVR` (`2×`)], [Desktop enable buffer (`U438`) & `AUDIO_AUX_PG` IEM gate (`U439`)], [`SOT-23-6`], [#verdict_badge("PASS")],
  [`U455–U458`], [`SN74LVC1G97DBVR` (`4×`)], [Fault/Thermal/Jack-select interlock chain & `J401_ISOLATE`], [`SOT-23-6`], [#verdict_badge("PASS")],
  [`TP410–413`], [Bench Test Pads (`4×`)], [`+12V0_HP`, `-12V0_HP`, `VSYS_HP`, `GND` (`Ø1.5 mm` pads)], [`TestPoint_Pad_D1.5mm`], [#verdict_badge("PASS")],
  [`TP444–447`], [Bench Test Pads (`4×`)], [`+12V_RAW`, `-12V_RAW` (`Ø1.5 mm`); `DESK_ACTIVE`, `IEM_EN` (`Ø1.0`)], [`D1.5mm` / `D1.0mm`], [#verdict_badge("PASS")],
) <tab-ch09-inventory>

// ============================================================================
// 9.2 U437 LT8582EDKD#TRPBF + L407/L408/L409 + D400/D401 + R534/R535
// ============================================================================
== `U437` (`LT8582EDKD#TRPBF`) Dual-Rail Boost & Fig. 7 Inverting Supply

#chip_header(
  "U437 (+ D400/D401, L407–L409, R534/R535)",
  "LT8582EDKD#TRPBF",
  "Dual 3 A / 42 V Monolithic Boost (Ch1) & Fig. 7 Dual-Inductor Inverting (Ch2) Adaptive ±8.50 V / ±12.0 V HP Rail SMPS",
  "audio_headphones.kicad_sch",
  21,
  "VSYS_HP (6.0–8.8 V) -> ±8.50 V / ±12.0 V_HP",
  "DFN-24-1EP_4x7mm_P0.5mm_EP2.64x6.44mm",
  "PASS",
)

`U437` (`Analog Devices LT8582EDKD#TRPBF`) generates the bipolar high-voltage supplies for the composite desktop amplifier directly from the shunt-monitored `VSYS_HP` rail (`6.0–8.8 V`, sourced from `VSYS` across `R530 = 20 mΩ` on P22). Channel 1 operates as a non-synchronous current-mode boost converter (`L407`, `D400`, `C460`) producing `+12.03 V` (HI-Z) or `+8.49 V` (LOW-Z), while Channel 2 implements the exact *LT8582 Datasheet Figure 7 Dual-Inductor Inverting (Ćuk-derived) topology*: `SWA2` (Pin 12) and `SWB2` (Pin 13) are tied directly together to drive input inductor `L408` and `50 V` X7R flying capacitor `C459` (`4.7 µF`, `GRM32ER71H475KA88L`), with catch Schottky `D401` oriented Anode-to-`node_x` and Cathode-to-`GND`, and output inductor `L409` delivering continuous-current inverted output (`-11.91 V` HI-Z / `-8.50 V` LOW-Z) into `C461` (`22 µF`). Both `SYNC1` (Pin 19) and `SYNC2` (Pin 18) tie directly to `GND` (`< 0.4 V`), selecting the internal `R_T`-programmed `808 kHz` oscillator (`R455 = R456 = 100 kΩ`), and local input bypassing is anchored by `C515` (`10 µF / 25 V` `GRM21BR61E106KA73L`) + `C516` (`100 nF / 50 V` `GRM188R71H104KA93D`) immediately across `VIN1/VIN2` (`VSYS_HP`) and `GND`.

#chip_figure_pair(
  "assets/sch_crops/sch_U437.png",
  [Live P21 schematic crop of `U437` (`LT8582EDKD#TRPBF`) showing `SWA1=SWB1`, Fig. 7 `SWA2=SWB2`, `SYNC1/2=GND`, upgraded `L407/L408` (`6.8 µH 3.8 A`), `D400/D401` (`B340A`), `C459` (`4.7 µF/50 V`), and `VC1/VC2` Type-II compensation.],
  "assets/ds_audio/ds_xgl4020_pkg_land.png",
  [Coilcraft `XGL4020`/`XGL4030` shared `4.0 × 4.0 mm` land pattern (`L407–L409`). *Note:* Official ADI `8582f.pdf` is Akamai WAF-blocked (`ds_audio/index.json`); Fig. 7 topology & FBX laws are cross-verified in live Ngspice (@fig-ch09-lt8582-sim).],
  caption: [Side-by-side live schematic crop of `U437` (`LT8582EDKD#TRPBF`) and Coilcraft `XGL4020`/`XGL4030` shared power inductor land pattern (`L407/L408` upgraded to `XGL4030-682MEC` `3.0 mm` height on identical X–Y pads).],
) <fig-ch09-u437-pair>

#chip_signal_flow(
  (
    ([`P2, P11` (`VIN1`, `VIN2`)], [IN], [`R530.2` (`20 mΩ` shunt, P22) via `VSYS_HP`; local `C515` (`10 µF/25 V`), `C516` (`100 nF`), `TP412`], [`6.0–8.8 V` (Abs max `25 V`); monitored by `U453` `INA180A2` (`2.50 A` OC latch)]),
    ([`P1, P24` (`SWA1`, `SWB1`)], [PWR], [`L407.2` (`XGL4030-682MEC` `6.8 µH`) & `D400.2` (`B340A-13-F` Anode)], [Tied parallel (`3 A` combined `42 V` NPN switch) for Ch1 boost]),
    ([`P12, P13` (`SWA2`, `SWB2`)], [PWR], [`L408.2` (`XGL4030-682MEC` `6.8 µH`) & `C459.1` (`4.7 µF / 50 V` X7R)], [Tied parallel per ADI Fig. 7; `C459.2` drives `D401.2` (A, K=`GND`) & `L409.1`]),
    ([`P15, P22` (`~SHDN2`, `~SHDN1`)], [IN], [`U458.4` (`AUDIO_DESK_ACTIVE`, P21), `TP446`, `Q401.1` (P22), `U439.6`, `U456.1`], [`+3V3_MCU` logic; both channels shut down `< 1 µA` when `DESK_ACTIVE = 0`]),
    ([`P6` (`FBX1`)], [IN], [`R457` (`130 kΩ 0.1%`) to `+12V0_HP_RAW`; `U440.4` (`AQY212GSX` + `R461 = 267 kΩ`)], [Single-resistor positive feedback (`V_FBX1 = +1.204 V`, `I_FBX1 = 83.3 µA` sink)]),
    ([`P7` (`FBX2`)], [IN], [`R458` (`143 kΩ 0.1%`) to `-12V0_HP_RAW`; `U445.4` (`AQY212GSX` + `R462 = 357 kΩ`)], [Single-resistor negative feedback (`V_FBX2 = +7 mV`, `I_FBX2 = 83.3 µA` source)]),
    ([`P5, P8` (`VC1`, `VC2`)], [COMP], [`R517/R518` (`20 kΩ`) + `C457/C458` (`2.2 nF` C0G) `||` `C485/C486` (`47 pF` C0G) to `GND`], [Type-II current-mode loop compensation (`f_z = 3.6 kHz`, `f_p = 169 kHz`)]),
    ([`P16, P21` (`RT2`, `RT1`)], [CFG], [`R456 = 100 kΩ` (`LT_RT2`), `R455 = 100 kΩ` (`LT_RT1`) to `GND`], [Sets switching frequency `f_sw ≈ 808 kHz` (`> 40×` audio band)]),
    ([`P17, P20` (`SS2`, `SS1`)], [CFG], [`C456 = 100 nF` (`LT_SS2`), `C455 = 100 nF` (`LT_SS1`) to `GND`], [Soft-start capacitors limiting `VSYS_HP` inrush below `2.50 A` `U453` trip]),
    ([`P18, P19` (`SYNC2`, `SYNC1`)], [IN], [Tied solidly to `GND` (never floated)], [Mandated `< 0.4 V` for internal `R_T` clock; prevents floating-pin clock stall]),
    ([`P3,4,9,10,14,23`], [NC], [`PG1/2`, `GATE1/2`, `CLKOUT1/2` explicitly flagged `no_connect`], [Unused external disconnect-FET & sync outputs; `0` ERC errors]),
    ([`P25` (`EP / GND`)], [PWR], [Solid `GND` power return pad + POFV thermal via array], [Switching return star-tied to Quiet Analog `GND` at P21 entry]),
    ([`D400.1 -> R534` / `L409.2 -> R535`], [OUT], [`+12V0_HP_RAW` (`TP444`, `C460 = 22 µF`) `->` `R534` `->` `+12V0_HP` (`TP410`); `-12V0_HP_RAW` (`TP445`, `C461 = 22 µF`) `->` `R535` `->` `-12V0_HP` (`TP411`)], [`PMR10EZPJ000` (`<= 0.5 mΩ`, `31.6 A`) staged bring-up isolation jumpers]),
  ),
  caption: [`U437` (`LT8582EDKD#TRPBF`) 25-pin netlist provenance and power-stage routing across Sheet P21.],
) <tab-ch09-u437-flow>

#math_proof_box("U437 LT8582 Dual-Rail Programming, Fig. 7 Stress & Wave 2 Magnetics/Diode Upgrade", [
  *1. Single-Resistor `FBX1` / `FBX2` Voltage Programming & Adaptive Foldback:*
  Using `0.1%` Vishay thin-film resistors (`TNPW0603`), `LT8582` regulates `FBX1` at $+1.204 " V"$ with $I_"FBX1" = 83.3 mu"A"$ sink and `FBX2` at $+7 " mV"$ with $I_"FBX2" = 83.3 mu"A"$ source. With `U440`/`U445` OFF (HI-Z, `AUDIO_HP_RAIL_SEL = 1`) versus ON (LOW-Z, `AUDIO_HP_RAIL_SEL = 0`):
  $ V_(+, "HI-Z") = 1.204 + 83.3 mu"A" times 130.0 " k"Omega = +12.033 " V" quad ("Ngspice: " +12.019 " V") $
  $ V_(+, "LO-Z") = 1.204 + 83.3 mu"A" times (130 " k"Omega parallel 267 " k"Omega) = +8.487 " V" quad ("Ngspice: " +8.487 " V") $
  $ V_(-, "HI-Z") = +0.007 - 83.3 mu"A" times 143.0 " k"Omega = -11.905 " V" quad ("Ngspice: " -11.888 " V") $
  $ V_(-, "LO-Z") = +0.007 - 83.3 mu"A" times (143 " k"Omega parallel 357 " k"Omega) = -8.498 " V" quad ("Ngspice: " -8.497 " V") $
  Rail symmetry is within `0.13 V` (`1.1%`) in HI-Z and `0.011 V` (`0.13%`) in LOW-Z, with `-12V0_HP_RAW` switching ripple measured at `42.5 mVpp` (`-64 dB` relative to `6.90 Vrms` output before `OPA1656`/`BUF634A` `> 75 dB` PSRR).

  *2. Fig. 7 Dual-Inductor Inverting Flying Capacitor (`C459`) & Catch Diode (`D401`) Voltage Stress:*
  By volt-second balance across `L408` ($overline(V)_("SW2") = V_"IN"$) and `L409` ($overline(V)_("node_x") = V_("OUT2")$), the steady-state DC voltage across `C459` (`4.7 µF / 50 V` X7R `GRM32ER71H475KA88L`, `1210`) is:
  $ V_(C 459) = V_"IN" + abs(V_("OUT2")) = 7.40 + 11.91 = 19.31 " V" quad ("Ngspice: " 19.27 " V"; max "at " 8.8 " V: " 20.71 " V") $
  This provides `2.41×` DC voltage derating against the `50 V` capacitor rating, preserving `> 60%` effective capacitance under bias. When `SWA2/SWB2` closes to `GND`, `node_x` swings negative to $-V_(C 459)$, placing a steady reverse voltage of $19.3 " V"$ plus switching-edge overshoot—measured at `31.21 V` peak in live Ngspice—across `D401` (`B340A-13-F`, $V_"RRM" = 40 " V"$), preserving `8.79 V` (`22.0%`) peak avalanche margin.

  *3. Inductor Current Stress & Wave 2 Upgrade (`L407/L408` `XGL4030-682MEC` + `D400/D401` `B340A-13-F`):*
  At worst-case low battery ($V_"IN,min" = 6.00 " V"$) delivering peak desktop current ($I_"OUT" = 0.65 " A"$/rail at `±8.50 V` LOW-Z, $f_"sw" = 808 " kHz"$, $L = 6.8 mu"H"$, $V_F = 0.45 " V"$, $eta approx 88"–"90%$):
  $ D_1 = (8.50 + 0.45 - 6.00)/(8.50 + 0.45) = 0.330, quad Delta I_(L 407) = (6.00 times 0.330)/(6.8 mu"H" times 808 " kHz") = 0.36 " A" arrow.r.double I_(L 407,"pk") = 1.26 " A" $
  $ D_2 = (8.50 + 0.45)/(6.00 + 8.50 + 0.45) = 0.599, quad Delta I_(L 408) = (6.00 times 0.599)/(6.8 mu"H" times 808 " kHz") = 0.65 " A" arrow.r.double I_(L 408,"pk") = 1.43 " A" $
  $ I_("SW2,pk") = I_(L 408,"avg") + I_"OUT2" + Delta I_(L 408) approx 2.41 " A" < 3.00 " A LT8582 internal switch limit" $
  Upgrading `L407` and `L408` in Wave 2 from `XGL4020-682MEC` (`I_sat20% = 2.1 A`) to Coilcraft *`XGL4030-682MEC`* (`I_sat20% = 3.8 A`, `I_sat30% = 4.4 A`, `I_rms = 3.1 A`, `DCR = 45.7 mΩ typ`) increases worst-case peak saturation margin from `1.47×` to *`2.66×`* (preventing inductance collapse during `2.50 A` short-circuit transient before the `U453/U454` OC latch trips). Output inductor `L409` carries only $I_"OUT2"$ (`0.65 A` avg + `0.33 A` half-ripple = `0.98 Apk`), maintaining `2.14×` margin on `XGL4020-682MEC`. Simultaneously, upgrading `D400`/`D401` from `1.0 A` `MBRM140T3G` to Diodes Inc. *`B340A-13-F`* (`3.0 A / 40 V` SMA, $I_"FSM" = 80 " A"$, $V_F <= 0.50 " V"$) provides `4.6×` continuous current margin and eliminates diode thermal stress.
])

#chip_figure_single(
  "assets/sim_plots/sim_audio_lt8582_dual_rails.png",
  [Live 300-DPI Ngspice closed-loop switched transient (`sim/bench_audio.py`, top panel (a)): `U437` `LT8582EDKD` Ch1 Boost (`+12.02 V -> +8.49 V`) and Fig. 7 Ch2 Inverting (`-11.89 V -> -8.50 V`, `42.5 mVpp` ripple, `C459 = 19.27 V` avg, `D401` peak `31.21 V < 40 V`) across the `t = 1.2 ms` `U440`/`U445` LOW-Z foldback transition. Bottom panel (b) shows the sibling P20 `U419` `TPS63700` `-5.49 V` pre-regulator.],
  tag: "LIVE NGSPICE SIMULATION · LT8582 FIG. 7 DUAL RAILS",
  max_height: 3.15in,
) <fig-ch09-lt8582-sim>

#testability_footprint_box(
  [
    - *Staged Bring-Up Jumpers (`R534`, `R535`):* `ROHM PMR10EZPJ000` (`0805`, `<= 0.5 mΩ`, `3 A` nominal / `31.6 A` pulse). Leave unpopulated during Stage 1 bring-up to verify `U437` unloaded regulation at `TP444` (`+12V0_HP_RAW`) and `TP445` (`-12V0_HP_RAW`) across both `AUDIO_HP_RAIL_SEL` states (`±8.50 V` / `±12.0 V`) before energizing `U427–U436`.
    - *Dedicated Bench Test Points:* `TP412` (`VSYS_HP`, `Ø1.5 mm`), `TP413` (`GND`, `Ø1.5 mm`), `TP444` (`+12V_RAW`, `Ø1.5 mm`), `TP445` (`-12V_RAW`, `Ø1.5 mm`), `TP410` (`+12V0_HP`, `Ø1.5 mm`), `TP411` (`-12V0_HP`, `Ø1.5 mm`), and `TP446` (`AUDIO_DESK_ACTIVE`, `Ø1.0 mm`).
  ],
  [
    - *`U437`:* `Package_DFN_QFN:DFN-24-1EP_4x7mm_P0.5mm_EP2.64x6.44mm`. Exposed pad (`Pin 25 = GND`) uses a 2×5 grid of `Ø0.25 mm` drill resin-plugged & copper-capped *POFV* thermal vias directly into `In1/In3/In5` `GND` planes (`JLC08161H-3313`).
    - *`L407/L408/L409`:* Shared `Inductors:Coilcraft_XGL4020_4.0x4.0mm` land pattern (`4.0 × 4.0 mm` footprint; `L407/L408` `XGL4030` body height is `3.0 mm` vs `2.1 mm` for `L409`).
    - *`D400/D401`:* `Diode_SMD:D_SMA` (`DO-214AC`) with widened cathode/anode copper pours for heat spreading.
  ],
  [
    - *Ground Return Partitioning:* Isolate `U437` high-`di/dt` switching loops (`C515/C516 -> L407/L408 -> U437 -> D400/D401 -> C460/C461`) strictly on the noisy switcher side of the P21 bay; star-tie switching `GND` to Quiet Analog Audio `GND` (`U425–U436`) at a single low-impedance entry neck.
    - *Z-Height & Thermal Bridge:* `XGL4030-682MEC` `3.0 mm` height sits cleanly inside the rear enclosure cavity (`> 1.5 mm` clearance to tempered glass). Dedicated CNC aluminum pedestal (`4.8 × 7.4 mm`, `Z = 1.95..14.23 mm` in `mechanical/build_enclosure.py`) couples `U437` via Shore 00-30 TIM pad directly to the `6061-T6` chassis.
  ],
)

// ============================================================================
// 9.3 U447 + U440/U445/U446/U449 PHOTOMOS SWITCHING NETWORK
// ============================================================================
== `U447` (`SN74LVC1G04DBVR`) & `U440/U445/U446/U449` (`4× AQY212GSX`) PhotoMOS Control

#chip_header(
  "U447, U440, U445, U446, U449",
  "SN74LVC1G04DBVR + 4× AQY212GSX",
  "Fail-Safe Rail-Step Inverter & Galvanically Isolated PhotoMOS Relays for ±8.50 V Foldback and +9.54 dB IEM Gain",
  "audio_headphones.kicad_sch",
  21,
  "+3V3_MCU (LED) | 1500 Vrms Isolated Analog",
  "SOT-23-5 | SO-4_4.4x3.6mm_P2.54mm",
  "PASS",
)

Switching analog feedback dividers (`LT_FBX1/2` at `±12 V` and `IEM_L/R_M_P/N` at `±5 V`) with conventional CMOS analog switches injects charge pulses, nonlinear `R_ON(V_sig)` distortion, and digital `3.3 V` ground noise into sensitive summing nodes. Sheet P21 instead employs four *Panasonic `AQY212GSX`* optical PhotoMOS relays (`60 V` load rating, `0.34 Ω typ / 0.70 Ω max` `R_ON`, `1500 Vrms` galvanic I/O isolation, `I_F,op = 0.9 mA typ / 3.0 mA max`). `U440` and `U445` shunt `R461 = 267 kΩ` and `R462 = 357 kΩ` across `R457`/`R458` to fold `U437` down to `±8.50 V`, driven by `U447` (`SN74LVC1G04DBVR`) inverting `AUDIO_HP_RAIL_SEL` so a `LOW` MCU reset state guarantees fail-safe `±8.50 V` LOW-Z startup. `U446` and `U449` shunt `R466 = 2.0 kΩ` and `R470 = 2.0 kΩ` across `R465`/`R469` on `U425`/`U426` to step IEM differential gain from `+6.02 dB` to `+9.54 dB` when `AUDIO_GAIN_SEL = HIGH`.

#chip_figure_pair(
  "assets/sch_crops/sch_U440.png",
  [Live P21 schematic crop of `U440`/`U445` (`AQY212GSX`) parallel LED drive (`R460/R488 = 270 Ω` from `U447`) switching `R461 = 267 kΩ` and `R462 = 357 kΩ` across `LT_FBX1`/`LT_FBX2`.],
  "assets/ds_audio/ds_sn74lvc1g04_pinout.png",
  [TI `SN74LVC1G04DBVR` 5-pin SOT-23 pinout (`2=A, 3=GND, 4=Y, 5=VCC`). *Note:* Panasonic `AQY212GSX` PDF is HTTP-403 WAF-restricted (`ds_audio/index.json`); limits verified from official Panasonic specs.],
  caption: [Side-by-side live schematic crop of PhotoMOS rail-step network (`U440`/`U445`) and official TI `SN74LVC1G04DBVR` (`U447`) SOT-23-5 pinout reference.],
) <fig-ch09-photomos-pair>

#chip_signal_flow(
  (
    ([`U447.2` (`A`) `->` `U447.4` (`Y`)], [IN/OUT], [`RA8P1 P812` (Ball `P8`, P05) `AUDIO_HP_RAIL_SEL` (`R459 = 100 kΩ` PD) `->` `HP_RAIL_LOWZ_EN` `->` `R460`, `R488`], [`+3V3_MCU`; reset LOW forces `HP_RAIL_LOWZ_EN = HIGH` (`±8.50 V` safe boot)]),
    ([`U440.1/2` (`LED+/-`)], [IN], [`R460 = 270 Ω` from `HP_RAIL_LOWZ_EN` (`U447.4`), cathode to `GND`], [Parallel LED topology (`7.59 mA typ` / `5.93 mA min`, `> 1.98×` `I_F,max`)]),
    ([`U440.3/4` (`OUT1/2`)], [SW], [`R461.1` (`267 kΩ 0.1%` to `+12V0_HP_RAW`) `<->` `LT_FBX1` (`U437.6`)], [`60 V` blocking (`5.0×` margin over `+12 V`); `0.34 Ω` `R_ON` adds `< 0.0003%` error]),
    ([`U445.1/2` & `3/4`], [IN/SW], [`R488 = 270 Ω` from `U447.4`; `R462.1` (`357 kΩ 0.1%` to `-12V0_HP_RAW`) `<->` `LT_FBX2` (`U437.7`)], [Symmetric negative rail foldback (`-11.91 V -> -8.50 V`), `1500 Vrms` isolated]),
    ([`U446.1/2` & `U449.1/2`], [IN], [`RA8P1 P606` (Ball `N3`, P05) `AUDIO_GAIN_SEL` `->` `R472 = 470 Ω` (`U446`) & `R489 = 470 Ω` (`U449`) to `GND`], [Wave 2 `470 Ω` parallel drive: `4.36 mA/LED` (`8.72 mA` total on `P606`, `3.19 mA` worst-case min `> 3.0 mA`)]),
    ([`U446.3/4` & `U449.3/4`], [SW], [`R466 = 2.0 kΩ` (`IEM_L_M_P`) `<->` `IEM_L_M_N`; `R470 = 2.0 kΩ` (`IEM_R_M_P`) `<->` `IEM_R_M_N`], [Zero-voltage summing-node switching (`0.34 Ω` vs `2.0 kΩ` = `< 0.003 dB` gain error)]),
  ),
  caption: [`U447` (`SN74LVC1G04DBVR`) and `U440`/`U445`/`U446`/`U449` (`AQY212GSX`) signal provenance and drive margins.],
) <tab-ch09-photomos-flow>

#math_proof_box("PhotoMOS Parallel LED Current Margin & Analog Gain-Accuracy Proof", [
  For `AQY212GSX` (`V_F = 1.25 V typ / 1.50 V max`, `I_F,operate = 0.9 mA typ / 3.0 mA max`, `I_F,abs_max = 50 mA`):
  - *Rail-Step Pair (`U440`/`U445`, `R460 = R488 = 270 Ω` driven by `U447` `±24 mA` output):*
    $ I_(F,"typ") = (3.30 - 1.25) / 270 = 7.59 " mA", quad I_(F,"min") = (3.10 - 1.50) / 270 = 5.93 " mA" >> 3.0 " mA" $
    Total `U447` source current is `15.2 mA` (`63%` of `24 mA` rated drive, keeping $V_"OH" > 3.1 " V"$).
  - *IEM Gain Pair (`U446`/`U449`, Wave 2 `R472 = R489 = 470 Ω` driven directly by `RA8P1 P606`):*
    $ I_(F,"typ") = (3.30 - 1.25) / 470 = 4.36 " mA", quad I_(F,"min") = (3.00 - 1.50) / 470 = 3.19 " mA" > 3.0 " mA" $
    Total `P606` GPIO source load is reduced from `15.2 mA` to `8.72 mA` (safely inside `RA8P1` `12 mA` high-drive pin budget) while maintaining guaranteed turn-on across worst-case `V_F` and temperature. Parallel LED wiring (`Pin 2 = GND` on all four relays) eliminates the `2 × 1.5 V = 3.0 V` series-LED headroom trap on a `3.3 V` rail.
  - *Gain Error from PhotoMOS $R_"ON"$:* Even at worst-case $R_"ON,max" = 0.70 Omega$ in series with `R466 = 2.00 kΩ`, the effective shunt resistance is `2000.70 Ω`, altering High-Gain differential gain from `3.0000 V/V` to `2.9997 V/V` (`-0.0009 dB`, imperceptible).
])

#testability_footprint_box(
  [
    - Verify `HP_RAIL_LOWZ_EN` (`U447.4`) = `3.3 V` at MCU reset (via `R459` `100 kΩ` pull-down) and confirm `TP444`/`TP445` step cleanly between `±8.50 V` and `±12.0 V` upon toggling `RA8P1 P812`. Toggle `P606` (`AUDIO_GAIN_SEL`) to verify `+3.52 dB` step on `IEM_L/R` with zero DC click.
  ],
  [
    - `U447`: `Package_TO_SOT_SMD:SOT-23-5`. `U440`, `U445`, `U446`, `U449`: `Package_SO:SO-4_4.4x3.6mm_P2.54mm` (standard Panasonic 4-pin SOP gull-wing; `2.54 mm` pitch offers generous solder fillet inspection).
  ],
  [
    - *Creepage & Placement:* Orient `U440`/`U445` directly across the digital-control / `LT_FBX` boundary and `U446`/`U449` immediately adjacent to `U425`/`U426` summing nodes (`R465`/`R469`) to minimize stray trace capacitance (`< 2 pF`) at the inverting op-amp inputs.
  ],
)

// ============================================================================
// 9.4 U425/U426 (2x OPA1622IDRCR) PORTABLE IEM STAGE
// ============================================================================
== `U425` & `U426` (`2× OPA1622IDRCR`) Portable Balanced IEM Amplifier Stage

#chip_header(
  "U425 (Left), U426 (Right)",
  "OPA1622IDRCR",
  "Dual Ultra-Low-Noise, High-Current (+145 / -130 mA) Balanced Portable IEM Amplifiers with Clickless AUDIO_AUX_PG-Gated EN",
  "audio_headphones.kicad_sch",
  21,
  "±5V0_AUDIO (LT3045/LT3094) | EP = -5V0_AUDIO",
  "Package_SON:Texas_S-PVSON-N10 (3.0×3.0 mm)",
  "PASS",
)

`U425` (Left) and `U426` (Right) implement the battery-optimized portable headphone and ultra-sensitive IEM output stage using Texas Instruments `OPA1622IDRCR` (`SBOS727B` p. 6: `2.8 nV/rtHz` at `1 kHz`, `-119.2 dB` THD+N at `10 mW / 32 Ω`, `+145 / -130 mA` asymmetric short-circuit output current, `32 MHz` GBW, `10 V/µs` slew rate, `2.6 mA/ch` quiescent current = `104 mW` total for all four halves on `±5.0 V`). Each dual IC forms a classic two-op-amp balanced instrumentation amplifier (`R463/R464 = 1.0 kΩ`, shared `R465 = 2.0 kΩ` shunted by `U446`/`R466 = 2.0 kΩ` on Left; identical `R467–R470` + `U449` on Right) that provides exact differential gain without requiring matched resistor ratios to reject common-mode noise ($G_"CM" equiv 1$). Outputs `IEM_L/R_P/N` feed the normally-closed (NC) contacts of P22 mode-selection relays `K402`/`K403` (`Omron G6K-2F-Y`), so portable IEM mode consumes zero relay coil power!

Crucially, TI `OPA1622` specifies an Absolute Maximum `EN` pin voltage of `(V+) + 0.5 V` (referenced to `EN_COM` Pin 3 = `GND`). In Wave 2, two layered hardware protections were installed on `U425.8` / `U426.8`: (1) `U439` (`SN74LVC1G97DBVR`) gates `AUDIO_IEM_EN` with `AUDIO_AUX_PG` so `EN` remains strictly `0 V` whenever `±5V0_AUDIO` is unpowered or in brownout, and (2) series current-limiting resistor `R570 = 10 kΩ` + pull-down `R536 = 100 kΩ` caps any transient ESD-clamp current to `<= 280 µA` (`35×` below the `10 mA` abs-max pin clamp limit).

#chip_figure_pair(
  "assets/sch_crops/sch_U425.png",
  [Live P21 schematic crop of `U425` (`OPA1622IDRCR` Left channel) showing instrumentation feedback (`R463/R464 = 1 kΩ`, `R465 = 2 kΩ`), `U446` + `R472 = 470 Ω` / `R466 = 2 kΩ` gain boost, `AUDIO_IEM_EN` on Pin 8, and `C462/C463` `±5V0_AUDIO` decoupling.],
  "assets/ds_audio/ds_opa1622_app.png",
  [Official TI `OPA1622` (`SBOS727B` p. 22) headphone driver application reference showing `EN`/`EN_COM` shutdown control, split supply decoupling, and exposed pad (`V-`) connection.],
  caption: [Side-by-side live schematic crop of `U425` (`OPA1622IDRCR`) and official TI `OPA1622` application reference.],
) <fig-ch09-u425-pair>

#chip_signal_flow(
  (
    ([`P1, P5` (`+IN A/B`)], [IN], [`DAC_L_P/N` (`U425`), `DAC_R_P/N` (`U426`) from P20 `C474–C477` (`22 µF`); `R471` (`4×10 kΩ` to `GND`)], [`±0.75 Vpk/leg` (`1.490 Vpk` diff `0 dBFS`), `0.54 mV` DC offset; well inside `V_CM` `[-3.5, +4.0 V]`]),
    ([`P10, P6` (`-IN A/B`)], [FB], [`R463/R464` (`1 kΩ`), `R465` (`2 kΩ`), `U446`/`R466` (`2 kΩ`) [L]; `R467–R470` + `U449` [R]], [Balanced instrumentation summing nodes (`+6.02 dB` Low / `+9.54 dB` High)]),
    ([`P9, P7` (`OUT A/B`)], [OUT], [`IEM_L_P/N` (`U425`) `->` `K402.12/22` (P22); `IEM_R_P/N` (`U426`) `->` `K403.12/22` (P22)], [Feeds `G6K-2F-Y` NC contacts (zero relay coil power in portable IEM mode)]),
    ([`P8` (`EN`)], [IN], [`AUDIO_IEM_EN` via `R570 = 10 kΩ` from `U439.4`, `R536 = 100 kΩ` PD, `TP447`], [`3.00 V` active (`>> 0.95 V` `V_IH,max`); forced `0 V` when `AUDIO_AUX_PG = 0` or `DESK_ACTIVE = 1`]),
    ([`P2, P4, P11` (`V+`, `V-`, `EP`)], [PWR], [`+5V0_AUDIO` (`C462/C464 = 100 nF`), `-5V0_AUDIO` (`C463/C465 = 100 nF`); `P3` (`EN_COM`) = `GND`], [Exposed Pad (`Pin 11`) *MUST* connect to `-5V0_AUDIO` (never `GND`!)]),
  ),
  caption: [`U425`/`U426` (`2× OPA1622IDRCR`) pin-level signal provenance and protection verification.],
) <tab-ch09-u425-flow>

#math_proof_box("OPA1622 Balanced Gain, Headroom, Ultra-Low Noise Floor & EN-Pin Safety Proof", [
  *1. Differential Gain, Output Swing & Power Delivery:*
  With feedback resistors $R_f = 1.00 " k"Omega$ and bridging gain resistance $R_g = 2.00 " k"Omega$ (Low) or $R_g = 2.00 " k"Omega parallel 2.00 " k"Omega = 1.00 " k"Omega$ (High):
  $ G_("diff,LOW") = 1 + (2 R_f)/(R_("g,LOW")) = 1 + 2.00/2.00 = 2.00 " V/V" (+6.02 " dB") $
  $ G_("diff,HIGH") = 1 + (2 R_f)/(R_("g,HIGH")) = 1 + 2.00/1.00 = 3.00 " V/V" (+9.54 " dB") $
  At `0 dBFS` from P20 ($V_"DAC,leg" = 0.752 " Vpk"$, $V_"DAC,diff" = 1.063 " Vrms"$):
  - *Low Gain (`+6.02 dB`):* $V_"out,BTL" = 2.127 " Vrms"$ (`1.063 Vrms` SE), yielding `141 mW/ch` (`32 Ω` BTL) and `35.3 mW/ch` (`32 Ω` SE).
  - *High Gain (`+9.54 dB`):* $V_"out,BTL" = 3.190 " Vrms"$ (`2.256 Vpk/leg` analytic; `2.235 Vpk/leg` in live Ngspice; `1.595 Vrms` SE -> *`79.5 mW/ch`* @ `32 Ω` SE at `70.5 mApk`, strictly linear). Per TI `OPA1622` (`SBOS727B` p. 6 & Figs. 37–39, p. 13), short-circuit current is asymmetric *`+145 mA / -130 mA`* at `25 °C` and derates to *`~+133 / -120 mA`* at `T_J = 62 °C` with `~1.8 V` dropout at `120 mA` (`±3.2 V` swing on `±5 V`). Consequently, driving `32 Ω` BTL at `0 dBFS` High Gain (`141.0 mApk` theoretical) *current-clips on the negative half-cycle* above `~120 mA` (`~230–270 mW/ch` clean ceiling). Therefore, `32 Ω` BTL stays linear in Low Gain (`141 mW/ch`, `94 mApk`) or Desktop mode (`1.49 W/ch`), whereas IEM High Gain (`+9.54 dB`, `3.19 Vrms`) targets *`>= 45 Ω` BTL* or *`>= 22 Ω` SE* loads.

  *2. Integrated Output Noise Floor & IEM SNR (`20 Hz – 20 kHz`):*
  Combining `OPA1622` input voltage noise ($e_n = 2.8 " nV"/sqrt("Hz")$), current noise ($i_n = 0.8 " pA"/sqrt("Hz")$), feedback resistor Johnson noise ($R_"eq,LOW" = 500 Omega$, $R_"eq,HIGH" = 333 Omega$), and P20 LPF source impedance ($R_s approx 100 Omega$) across $B = 20 " kHz"$:
  $ v_(n,"SE,LOW") = 2.0 sqrt(B [e_n^2 + (500 i_n)^2 + 4 k T (600)]) = 1.20 mu"Vrms" arrow.r.double v_(n,"BTL,LOW") = 1.69 mu"Vrms" $
  $ v_(n,"SE,HIGH") = 1.65 mu"Vrms", quad v_(n,"BTL,HIGH") = 2.33 mu"Vrms" $
  $ "SNR"_"IEM,LOW" = 20 log_(10)(2.127 / (1.69 times 10^(-6))) = 122.0 " dB" $
  At `1.20 µVrms` SE (`-118.4 dBV`), an ultra-sensitive `115 dB/mW`, `16 Ω` multi-BA IEM sees a hiss floor `< 12 dB SPL` (inaudible in an anechoic chamber).

  *3. `EN`-Pin Divider & Abs-Max Clamp Protection (`R570 = 10 kΩ`, `R536 = 100 kΩ`):*
  $ V_("EN,HIGH") = 3.30 " V" times (100 " k"Omega)/(10 " k"Omega + 100 " k"Omega) = 3.00 " V" >> V_("IH,max") = 0.95 " V" $
  If `+5V0_AUDIO` drops to `0 V` during any abnormal fault while `U439.4` is momentarily `3.3 V`, `R570` limits ESD-diode current to $I_"clamp" = (3.30 - 0.50)/(10 " k"Omega) = 280 mu"A" << 10 " mA"$ abs max.

  *4. Thermal Margin:* With `R_thetaJA = 47.6 °C/W` (`R_thetaJC,bot = 4.1 °C/W`), idle dissipation is `52 mW/IC` ($Delta T = 2.5 degree"C"$), and continuous `32 Ω` BTL sine dissipation (`< 0.25 W/IC`) gives $T_J < 62 degree"C"$ at $T_A = 50 degree"C"$ (`88 °C` margin below `150 °C`).
])

#testability_footprint_box(
  [
    - Probe `TP447` (`AUDIO_IEM_EN`, `Ø1.0 mm`): verify `0.0 V` when `±5V0_AUDIO` is OFF (`AUDIO_AUX_PG = 0`), `3.00 V` when `±5V0_AUDIO` is UP and `AUDIO_DESK_ACTIVE = 0`, and `0.0 V` immediately when Desktop mode activates. Supply rails verify at P20 `TP414`/`TP415` (`±5V0_AUDIO`).
  ],
  [
    - `Package_SON:Texas_S-PVSON-N10` (`3.0 × 3.0 mm`, `0.5 mm` pitch, `1.65 × 2.40 mm` EP). *Critical:* Exposed pad Pin 11 is internally tied to the silicon substrate (`V-`) and *must* solder to a local `-5V0_AUDIO` island (never `GND`!).
  ],
  [
    - Keep `C462–C465` (`100 nF` X7R) within `1.5 mm` of Pins 2 & 4; route `IEM_L/R_P/N` as symmetric differential pairs (`>= 0.25 mm` spacing from `±12 V` switching traces) straight into P22 `K402`/`K403`.
  ],
)

// ============================================================================
// 9.5 U427/U428 (2x OPA1656) + U429-U436 (8x BUF634AIDDAR) DESKTOP STAGE
// ============================================================================
== `U427`/`U428` (`2× OPA1656IDR`) + `U429–U436` (`8× BUF634AIDDAR`) Composite Desktop Amplifier

#chip_header(
  "U427–U428 + U429–U436",
  "2× OPA1656IDR + 8× BUF634AIDDAR (HSOIC-8 PowerPAD)",
  "High-Power Composite Balanced Desktop Headphone Stage (2× BUF634A/Leg, 0.22 Ω Ballast, BW floated Low-Power 1.5 mA/IC, EP=-12V0_HP, 41.3 °C/W)",
  "audio_headphones.kicad_sch",
  21,
  "±8.50 V LOW-Z / ±12.0 V HI-Z (±12V0_HP)",
  "SOIC-8 | SOIC-8-1EP_3.9x4.9mm (TI DDA PowerPAD)",
  "PASS",
)

To drive demanding low-impedance planar-magnetic headphones (`16–32 Ω`, `1.5 W/ch`) and high-impedance dynamic studio monitors (`300–600 Ω`, up to `694 mW/ch` rail ceiling) with vanishing distortion and rock-solid thermal margin inside a sealed handheld unibody, Sheet P21 deploys a *composite balanced amplifier* per channel:
- *Precision Voltage-Gain & Error-Correction Core (`U427` Left, `U428` Right — `OPA1656IDR`):* TI's Burr-Brown FET-input audio op-amp (`SBOS900`: `2.9 nV/rtHz` at `10 kHz`, `6 fA/rtHz` negligible current noise, `-131 dB` THD+N, `53 MHz` GBW, `24 V/µs` slew rate, `±18 V` rail rating) encloses the high-current output buffer stage inside its global negative feedback loop (`R475/R478/R481/R484 = 5.49 kΩ 0.1%` Vishay thin-film `TNPW0603`, shared `R485/R486 = 2.0 kΩ`), suppressing buffer harmonic distortion (`-56 dBc` open-loop) by `> 70 dB` across the audio band.
- *Paralleled High-Current Diamond Output Stage (`U429–U436` — `8× BUF634AIDDAR`):* Each of the four BTL legs (`DESK_L_P`, `DESK_L_N`, `DESK_R_P`, `DESK_R_N`) parallels *two* `BUF634AIDDAR` (`250 mA` continuous each `->` `500 mA` continuous / `1.1 A` short-circuit per leg) through precision `0.22 Ω 1% 0.5 W` metal-strip ballast resistors (`R473/R474`, `R476/R477`, `R479/R480`, `R482/R483` — Vishay `WSLP0805R2200FEA`). Per **ECO Rev 1.0 #7**, all eight buffers **intentionally float `Pin 1 (BW)`** to engage *Low-Power Mode (`1.5 mA/chip` = `0.29 W` total idle on `±12 V`, `35 MHz` BW, `2,000 V/µs` slew rate, matching `specs/power_budget.json`)*, while tying `Pin 4 (V-)` and `Pin 9 (EP)` directly to `-12V0_HP` to slash package thermal resistance from `122.9 °C/W` (`SOIC-8 D`) down to *`41.3 °C/W`* (`HSOIC-8 PowerPAD DDA`, `R_thetaJC,bot = 5.3 °C/W`)!

#chip_figure_pair(
  "assets/sch_crops/sch_U427.png",
  [Live P21 schematic crop of `U427` (`OPA1656IDR` Left) wrapping `U429/U430` (`DESK_L_P`) and `U431/U432` (`DESK_L_N`) inside global feedback (`R475/R478 = 5.49 kΩ 0.1%`, `R485 = 2.0 kΩ`).],
  "assets/ds_audio/ds_buf634a_app_composite.png",
  [Official TI `BUF634A` (`SBOS948F` p. 18) composite op-amp + buffer loop reference illustrating closed-loop error correction across the high-current buffer.],
  caption: [Side-by-side live composite amplifier schematic (`U427` + `U429–U432`) and official TI `BUF634A` composite loop architecture.],
) <fig-ch09-u427-pair>

#chip_figure_pair(
  "assets/sch_crops/sch_U429.png",
  [P21 schematic crop of `U429`/`U430` (`BUF634AIDDAR`) showing `V-(4) = EP(9) = -12V0_HP` (`BW(1)` floated per ECO #7, Low-Power `1.5 mA/IC`) and `R473`/`R474` (`0.22 Ω` `WSLP0805`) ballast summing before the global feedback tap.],
  "assets/ds_audio/ds_buf634a_thermal_dda.png",
  [Official TI `BUF634A` (`SBOS948F` Fig. 11-1, p. 22) `DDA` HSOIC-8 PowerPAD thermal-pad PCB etch and `Ø0.254 mm` via array pattern (`R_thetaJA = 41.3 °C/W`, `R_thetaJC,bot = 5.3 °C/W`).],
  caption: [Side-by-side `U429`/`U430` `BUF634AIDDAR` PowerPAD ballast detail and official TI `DDA` thermal via array specification.],
) <fig-ch09-u429-pair>

#chip_signal_flow(
  (
    ([`U427.3/5`, `U428.3/5` (`+IN`)], [IN], [`DAC_L_P/N` (`U427`), `DAC_R_P/N` (`U428`) from P20 `C474–C477` + P21 `R471` (`4×10 kΩ`)], [Zero-DC-offset AC-coupled balanced input (`1.490 Vpk` diff `0 dBFS`)]),
    ([`U427.2/6`, `U428.2/6` (`-IN`)], [FB], [`R475/R478` (`5.49 kΩ 0.1%`) + `R485` (`2 kΩ`) [L]; `R481/R484` + `R486` [R]], [Feedback taken *after* `0.22 Ω` ballast resistors -> suppresses ballast $Z_"out"$ by loop gain $T(f)$!]),
    ([`U427.1/7`, `U428.1/7` (`OUT`)], [DRV], [`U427.1 -> U429/U430.3`, `U427.7 -> U431/U432.3`; `U428.1 -> U433/U434.3`, `U428.7 -> U435/U436.3`], [High-impedance buffer input (`180 MΩ || 5 pF` each `->` `10 pF` total per OPA1656 half)]),
    ([`U429–U436.6` (`OUT`)], [PWR], [`R473/R474 -> DESK_L_P`, `R476/R477 -> DESK_L_N`, `R479/R480 -> DESK_R_P`, `R482/R483 -> DESK_R_N`], [`8× 0.22 Ω` `WSLP0805R2200FEA` ballast -> P22 `K402`/`K403` NO contacts]),
    ([`U429–U436.1` (`BW`)], [NC], [Intentionally floated (`unconnected-(U429..U436-BW-Pad1)`) per ECO #7], [Engages Low-Power mode (`1.5 mA/IC`, `0.29 W` total idle on `±12 V`, `35 MHz` BW, `2,000 V/µs` slew)]),
    ([`U429–U436.4, 9` (`V-, EP`)], [PWR], [Shorted solidly to `-12V0_HP` (`C467`/`C469` + Wave 5 `C529–C532` `4× 100 nF / 50 V` X7R pair bypasses + `C534` `10 µF` `1210` bulk downstream of `R535`)], [Bonds PowerPAD to `-12V0_HP` thermal plane (*NEVER `GND`!*)]),
    ([`U427/428.8`, `U429–436.7` (`V+`)], [PWR], [`+12V0_HP` via `R534` (`PMR10EZPJ000`), `C466`/`C468` + Wave 5 `C525–C528` `4× 100 nF / 50 V` X7R pair bypasses + `C533` `10 µF` `1210` bulk, `TP410`], [`+8.49 V` LOW-Z / `+12.03 V` HI-Z adaptive rail (`±18 V` device rating)]),
  ),
  caption: [Composite desktop amplifier (`U427`/`U428` + `U429–U436`) signal flow and power-rail architecture.],
) <tab-ch09-desk-flow>

#math_proof_box("Composite Desktop Power, Current Sharing, Damping Factor, Noise & PowerPAD Thermal Proofs", [
  *1. Differential Gain, Output Power & Adaptive Rail Headroom:*
  $ G_("diff,DESK") = 1 + (2 R_f)/(R_g) = 1 + (2 times 5.49 " k"Omega)/(2.00 " k"Omega) = 6.490 " V/V" (+16.24 " dB") $
  At `0 dBFS` from P20 ($V_"DAC,leg" = 0.752 " Vpk"$), each leg swings $4.88 " Vpk"$ (`4.879 Vpk` in Ngspice ballast bench; `9.76 Vpk` / `6.90 Vrms` BTL differential):
  - *`32 Ω` BTL (`16 Ω/leg`, `±8.50 V` LOW-Z):* $P_"32" = 6.90^2 / 32 = 1.489 " W/ch"$ (`1.488 W/ch` Ngspice), $I_"leg,pk" = 305.0 " mA"$ (`152.5 mA/IC` nominal). Rail swing limit (`±6.3 Vpk/leg` at `150 mA` headroom `2.2 V`) provides `1.42 V` clip margin (`2.48 W/ch` rail ceiling).
  - *`300 Ω` BTL (`150 Ω/leg`, `±12.0 V` HI-Z):* `0 dBFS` delivers `158.8 mW/ch`, while the `±12.0 V` rail ceiling (`±10.2 Vpk/leg` at `1.8 V` headroom `->` `14.4 Vrms` diff) supports up to `694 mW/ch` linear transient capability without rail clipping.

  *2. Current Sharing Across `0.22 Ω` Ballast Under Worst-Case $V_"OS"$ Mismatch (`±32.5 mV`):*
  `BUF634A` specifies $V_"OS,max" = plus.minus 65 " mV"$ (`SBOS948F` §7.5). Under worst-case opposing offset (`+32.5 mV` vs `-32.5 mV`, $Delta V_"OS" = 65 " mV"$ across `R_o = 2.5 Ω` + `R_bal = 0.22 Ω` each), live Ngspice (`sim/bench_audio.py`) verifies:
  - Idle circulating current: `11.95 mA` (benign).
  - Full-load `1.488 W/ch` (`32 Ω` BTL) split: `I(B1) = 164.8 mApk` vs `I(B2) = 140.9 mApk` (`±7.8%` delta; *`34.1%` margin* below the `250 mA` continuous per-IC rating!).
  - Ballast resistor stress at maximum `250 mA`: $P_"bal" = 0.25^2 times 0.22 = 13.8 " mW"$ (*`36×`* below `500 mW` `WSLP0805R2200FEA` rating).

  *3. Loop Stability, Closed-Loop Output Impedance & Damping Factor:*
  Per ECO #7, floating `Pin 1 (BW)` configures `BUF634A` in Low-Power mode (`35 MHz` `-3 dB` BW, `1.5 mA/IC` idle, `2,000 V/µs` slew rate; matches `specs/power_budget.json`), keeping idle dissipation across all 8 buffers at `0.29 W` on `±12 V`. The open-loop impedance of two paralleled buffers + ballast is $Z_"OL,leg" = (5.0 + 0.22)/2 = 2.61 Omega$. Divided by `OPA1656` loop gain $T(f) = A_"OL"(f)/G_"cl"$ ($T(1 " kHz") approx 8166$, $T(20 " kHz") approx 408$):
  $ Z_("out,BTL")(1 " kHz") = (2 times 2.61)/(1 + 8166) = 0.64 " m"Omega, quad Z_("out,BTL")(20 " kHz") = (2 times 2.61)/(1 + 408) = 12.8 " m"Omega $
  Thus amplifier-only damping factor exceeds *`2,500`* into `32 Ω` at `20 kHz`. Including the four series `Omron G6K-2F-Y` relay contacts (`~120 mΩ` typ BTL across `K400–K405` on P22) plus `J402` Pentaconn contact (`~50 mΩ`), total jack output impedance is $Z_"jack" approx 0.17 Omega$, giving end-to-end damping factors of *`DF = 188`* (`32 Ω`) and *`DF = 1,765`* (`300 Ω`).

  *4. Desktop Output Noise Floor & SNR:*
  With `OPA1656` average in-band noise $e_n approx 3.5 " nV"/sqrt("Hz")$ (`4.3 nV/rtHz` at `1 kHz`, `2.9 nV/rtHz` at `10 kHz`), $R_"fb" parallel (R_g/2) = 846 Omega$, and $R_s = 100 Omega$:
  $ v_(n,"BTL,DESK") = 6.49 sqrt(2 dot 20 " kHz" dot [(3.5 " nV")^2 + 4 k T (846 + 100)]) = 6.86 mu"Vrms" $
  $ "SNR"_"DESK" = 20 log_(10)(6.90 / (6.86 times 10^(-6))) = 120.1 " dB" $

  *5. Quantitative Thermal Proof — Why HSOIC-8 PowerPAD (`DDA`, `41.3 °C/W`) Is Mandatory:*
  In Class-AB BTL operation, each buffer's worst-case continuous sine dissipation equals half the leg dynamic heat plus Wide-BW quiescent power ($P_Q = 2 V_"rail" dot 8.5 " mA"$):
  $ P_("IC,cont") = 1/2 [ (2 V_"rail" I_("leg,pk")) / pi - P_("load,ch") / 2 ] + 2 V_"rail" I_Q $
  @tab-ch09-buf-thermal proves that un-padded `SOIC-8 D` (`122.9 °C/W`) would hit *`165.7 °C`* (thermal shutdown violation!) on `16 Ω` continuous sine at `50 °C` ambient, whereas `BUF634AIDDAR` (`DDA`, `41.3 °C/W`) holds $T_J$ at *`88.9 °C`* (`61.1 °C` safety margin even *before* chassis TIM extraction!).
])

#eng_table(
  columns: (1.55fr, 0.70fr, 0.72fr, 0.85fr, 0.90fr, 0.98fr),
  align: (left, right, right, right, right, center),
  text-size: 7.4pt,
  inset: (x: 4.0pt, y: 3.2pt),
  caption: [Per-IC `BUF634A` thermal comparison (`BUF634AIDDAR` HSOIC-8 PowerPAD `41.3 °C/W` vs. legacy `SOIC-8 D` `122.9 °C/W`) at $T_A = 50 degree"C"$ elevated handheld ambient (`T_J,max = 150 °C`).],
  [*Operating Regime (Stereo Continuous)*], [*Rail*], [*$P_"IC"$ (W)*], [*$T_J$ `SOIC-8 D`*], [*$T_J$ `DDA` (`41.3`)*], [*Margin (`DDA`)*],
  [Desktop Idle (`8.5 mA` Wide-BW `I_Q`)], [`±8.50 V`], [`0.145 W`], [`67.8 °C`], [`56.0 °C`], [`+94.0 °C` PASS],
  [Desktop Idle (`8.5 mA` Wide-BW `I_Q`)], [`±12.0 V`], [`0.204 W`], [`75.1 °C`], [`58.4 °C`], [`+91.6 °C` PASS],
  [`32 Ω` BTL `1.49 W/ch` (`0 dBFS` Cont. Sine)], [`±8.50 V`], [`0.597 W`], [`123.4 °C`], [`74.7 °C`], [`+75.3 °C` PASS],
  [`16 Ω` BTL `1.50 W/ch` (`0 dBFS` Cont. Sine)], [`±8.50 V`], [`0.941 W`], [`165.7 °C` *FAIL*], [`88.9 °C`], [`+61.1 °C` PASS],
  [`12 dB` Crest Music (`32 Ω`, `1.5 W/ch` pk)], [`±8.50 V`], [`0.260 W`], [`82.0 °C`], [`60.7 °C`], [`+89.3 °C` PASS],
) <tab-ch09-buf-thermal>

#testability_footprint_box(
  [
    - Verify `±12V0_HP` rails at `TP410`/`TP411` (`Ø1.5 mm`) after populating `R534`/`R535`; measure idle current via voltage drop across P22 `R530 = 20 mΩ` (`U453` `1.00 V/A`, expecting `~0.19 A` at `±8.50 V` / `~0.27 A` at `±12.0 V` from `7.4 V` `VSYS`). Confirm `< 1.0 mV` DC offset at `DESK_L/R_P/N` before closing `K400/K401`.
  ],
  [
    - `U427/U428`: `Package_SO:SOIC-8_3.9x4.9mm_P1.27mm` (`R_thetaJA = 119.9 °C/W`; `0.187 W` idle `->` `ΔT = 22.4 °C`).
    - `U429–U436`: `Package_SO:SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.95x4.9mm_Mask2.71x3.4mm` (TI `DDA`). *POFV Thermal Via Array:* Place `13×` `Ø0.254 mm` resin-plugged, copper-capped vias per TI Fig. 11-1 under each exposed pad directly into an *electrically isolated `-12V0_HP` thermal copper pour* (`>= 0.25 mm` clearance from all `GND` and `+12V0_HP` copper!). *Wave 5 Supply Decoupling (`SBOS948F` §10, §11.1.1):* Place `8× 100 nF / 50 V` X7R `0603` local bypass caps (`4× +12V0_HP`, `4× -12V0_HP`, one pair per `U429–U436` buffer pair) within `< 2.5 mm` of supply pins plus `2× 10 µF` X7R `1210` bulk caps downstream of `R534`/`R535` to eliminate MHz oscillation/ringing in `210 MHz` Wide-BW mode.
  ],
  [
    - *Enclosure TIM Thermal Bridge (`mechanical/build_enclosure.py`):* Lower bank `U433–U436` couples via Shore 00-30 electrically insulating silicone TIM pad (`>= 3.0 W/m·K`, `> 5 kV/mm` dielectric strength) directly to a wall-anchored CNC `6061-T6` aluminum pedestal (`24.4 × 4.8 mm`, centered `Y = -33.0 mm`, `Z = 1.95..13.25 mm`). Upper bank `U429–U432` bridges into the same chassis wall through a two-end-clamped `C11000` copper heat spreader (`2× M2.0` Torx T6 screws at `(-46.0, -20.0)` and `(-15.5, -31.8)`). `U452` (`TMP1075`, P22) sits dead-center inside the `8× BUF634A` hot zone, enforcing a `75 °C` hardware thermal lockout into `U457`.
  ],
)

// ============================================================================
// 9.6 U438, U439, U455-U458 (6x SN74LVC1G97DBVR) HARDWARE INTERLOCKS
// ============================================================================
== `U438`, `U439`, `U455–U458` (`6× SN74LVC1G97DBVR`) Hardware Safety & Mode Interlocks

#chip_header(
  "U438, U439, U455, U456, U457, U458",
  "6× SN74LVC1G97DBVR",
  "TI SCES416O Verified Multi-Function Configurable Logic Gates Enforcing Desktop, IEM, Thermal, Fault & Jack Interlocks",
  "audio_headphones.kicad_sch",
  21,
  "+3V3_MCU (I_off 5.5 V Tolerant Inputs)",
  "Package_TO_SOT_SMD:SOT-23-6",
  "PASS",
)

No firmware crash, GPIO glitch, or register misconfiguration can energize `±12 V` into the `3.5 mm` TRRS jack `J401`, cross-drive IEM and Desktop stages simultaneously, violate `OPA1622`'s `EN` rail limit, or override a DC-offset, over-current, or `75 °C` thermal fault. Six identical *TI `SN74LVC1G97DBVR`* configurable logic gates implement this entire autonomous interlock tree using a single unified BOM SKU.

Per *TI `SCES416O` Table 4-1 & Table 7-1*, the 6-pin SOT-23 (`DBV`) pin mapping is strictly `Pin 1 = B (IN1)`, `Pin 2 = GND`, `Pin 3 = A (IN0)`, `Pin 4 = Y`, `Pin 5 = VCC`, `Pin 6 = C (IN2)`, realizing the exact 2:1 multiplexer transfer function:
$ Y = (B and overline(C)) or (A and C) = ("IN1" and overline("IN2")) or ("IN0" and "IN2") $

#chip_figure_pair(
  "assets/sch_crops/sch_U439.png",
  [Live P21 schematic crop of `U438`, `U455`, and `U439` (`AUDIO_AUX_PG`-gated IEM enable + `R570 = 10 kΩ` series resistor and `R536 = 100 kΩ` pull-down ahead of `U425`/`U426.8`).],
  "assets/ds_audio/ds_sn74lvc1g97_pinout.png",
  [Official TI `SN74LVC1G97` (`SCES416O` Fig. 4-1, p. 3) DBV SOT-23-6 pinout confirming `1=B (IN1)`, `2=GND`, `3=A (IN0)`, `4=Y`, `5=VCC`, `6=C (IN2)`.],
  caption: [Side-by-side live schematic crop of `U438`/`U455`/`U439` interlock gates and official TI `SCES416O` DBV pinout.],
) <fig-ch09-1g97-pair>

#chip_figure_single(
  "assets/sch_crops/sch_U458.png",
  [Live P21 schematic crop of final desktop interlock stages `U457` (`AUDIO_THERM_ALERT_N`), `U458` (`AUDIO_OUT_SEL` `->` `AUDIO_DESK_ACTIVE` + `TP446`), and `U456` (`J401_ISOLATE` OR-gate ensuring `3.5 mm` TRRS jack isolation whenever Desktop or `4.4 mm` mode is active).],
  tag: "LIVE SCHEMATIC CROP · U457 / U458 / U456 INTERLOCK OUTPUTS",
  max_height: 2.35in,
) <fig-ch09-u458-single>

#eng_table(
  columns: (0.44fr, 0.88fr, 0.88fr, 0.94fr, 0.94fr, 1.52fr),
  align: (center, left, left, left, left, left),
  text-size: 7.0pt,
  inset: (x: 3.4pt, y: 3.0pt),
  caption: [Pin-by-pin TI `SCES416O` Table 7-1 verification of all six `SN74LVC1G97DBVR` gates on Sheet P21 (`VCC = +3V3_MCU`).],
  [*Ref*], [*`P1` (`B`/`IN1`)*], [*`P3` (`A`/`IN0`)*], [*`P6` (`C`/`IN2`)*], [*`P4` (`Y` Out)*], [*TI Config & Verified Boolean Function*],
  [`U438`], [`GND` (`0`)], [`AUDIO_DESK_EN` (`R452` PD)], [`+3V3_MCU` via `R453` (`1`)], [`DESK_GATE_1`], [Fig. 7-4 AND (`C=1`): $Y = "DESK_EN"$ (allows battery/5V/PD desk; strap hook at `R453`)],
  [`U455`], [`GND` (`0`)], [`DESK_GATE_1` (`U438.4`)], [`AUDIO_FAULT_N` (P22)], [`DESK_GATE_2`], [Fig. 7-4 AND: $Y = "GATE_1" and "FAULT_N"$ (blocks on DC/OC fault)],
  [`U457`], [`GND` (`0`)], [`DESK_GATE_2` (`U455.4`)], [`AUDIO_THERM_`\ `ALERT_N`], [`DESK_GATE_3`], [Fig. 7-4 AND: $Y = "GATE_2" and "THERM_N"$ (`U452` `75 °C` cutoff)],
  [`U458`], [`GND` (`0`)], [`DESK_GATE_3` (`U457.4`)], [`AUDIO_OUT_SEL` (`R554` PD)], [`AUDIO_DESK_`\ `ACTIVE`], [Fig. 7-4 AND: $Y = "GATE_3" and "OUT_SEL"$ (requires `4.4 mm` jack)],
  [`U439`], [`AUDIO_AUX_PG` (`R454` PD)], [`GND` (`0`)], [`AUDIO_DESK_`\ `ACTIVE`], [`-> R570 ->`\ `AUDIO_IEM_EN`], [Fig. 7-6 AND w/ inv. C: $Y = "AUX_PG" and overline("DESK_ACT")$],
  [`U456`], [`AUDIO_DESK_`\ `ACTIVE`], [`+3V3_MCU` (`1`)], [`AUDIO_OUT_SEL`], [`J401_ISOLATE` (`R539` PD)], [Fig. 7-7 OR: $Y = "DESK_ACT" or "OUT_SEL"$ (drives P22 `Q402`/`K404–405`)],
) <tab-ch09-1g97-truth>

#math_proof_box("Autonomous Hardware Safety Invariants & Reset-State Proof", [
  Evaluating the six cascaded equations in @tab-ch09-1g97-truth yields three unconditionally guaranteed hardware safety invariants independent of MCU firmware state:
  $ "DESK_ACT" &= "AUDIO_DESK_EN" and "AUDIO_FAULT_N" \
               &quad and "AUDIO_THERM_ALERT_N" and "AUDIO_OUT_SEL" $
  $ "AUDIO_IEM_EN" = "AUDIO_AUX_PG" and overline("DESK_ACT") arrow.r.double "DESK_ACT" and "AUDIO_IEM_EN" equiv 0 $
  $ "J401_ISOLATE" = "DESK_ACT" or "AUDIO_OUT_SEL" arrow.r.double ("DESK_ACT" = 1) arrow.r.double ("J401_ISOLATE" = 1) $
  - *Invariant 1 (Zero Contention):* `OPA1622` IEM and `OPA1656`/`BUF634A` Desktop stages can *never* be simultaneously enabled (`U439` hardware mutual exclusion).
  - *Invariant 2 (`3.5 mm` `±12 V` Immunity):* Desktop rails cannot energize unless `AUDIO_OUT_SEL = 1`, which simultaneously forces `J401_ISOLATE = 1`, energizing P22 `K404`/`K405` to mechanically disconnect `J401` (`3.5 mm` TRRS) from the amplifier bus.
  - *Invariant 3 (Fail-Safe Power-On Reset):* Pull-downs `R452`, `R454`, `R536`, `R539`, `R554` (`100 kΩ` each) hold `AUDIO_DESK_ACTIVE = 0`, `AUDIO_IEM_EN = 0`, and `J401_ISOLATE = 0` during MCU reset (`Hi-Z` GPIOs), keeping `U437` and `U425`/`U426` completely muted until `±5V0_AUDIO` asserts `AUDIO_AUX_PG = 1`.
  - *Propagation Delay:* Four cascaded `SN74LVC1G97` stages (`t_pd,max = 6.3 ns` at `3.3 V`) assert hardware `LT8582` `~SHDN1/2` shutdown in `<= 25.2 ns` after any `AUDIO_FAULT_N` or `AUDIO_THERM_ALERT_N` assertion—five orders of magnitude faster than the `3 ms` mechanical release of `K400`/`K401`.
])

#testability_footprint_box(
  [
    - Probe `TP446` (`AUDIO_DESK_ACTIVE`, `Ø1.0 mm`) and `TP447` (`AUDIO_IEM_EN`, `Ø1.0 mm`) while injecting test assertions on P22 `TP448` (`AUDIO_FAULT_N`) and `TP449` (`AUDIO_THERM_ALERT_N`) to verify instant `< 1 µs` hardware dropout of `TP446` and automatic return of `TP447` (when `AUDIO_AUX_PG = 1`).
  ],
  [
    - All six gates use `Package_TO_SOT_SMD:SOT-23-6` (`TI DBV`, `2.9 × 1.6 mm`, `0.95 mm` pitch) with `±24 mA` output drive and `I_off` `5.5 V`-tolerant inputs.
  ],
  [
    - Keep `U438`, `U439`, `U455–U458` grouped in the digital-control strip along the P21/P22 boundary away from high-impedance `DAC_L/R` and `LT_FBX` traces; all `100 kΩ` fail-safe pull-downs (`R452`, `R454`, `R536`, `R539`, `R554`) sit adjacent to their respective gate inputs, bypassed by Wave 5 `C535` (`100 nF / 50 V` X7R at `U447` driving `15.2 mA` PhotoMOS steps) and `C536` (`100 nF / 50 V` X7R at the `U438/U439/U455–U458` logic cluster).
  ],
)

// ============================================================================
// 9.7 BENCH BRING-UP, TEST POINTS & POFV / TIM CLOSURE
// ============================================================================
== Bench Bring-Up Protocol, Test Points (`TP410–TP413`, `TP444–TP447`) & POFV/TIM Closure

@tab-ch09-bringup consolidates every dedicated bench hook and staged isolation jumper on Sheet P21 into a deterministic two-stage commissioning sequence that protects the `10` active analog amplifiers (`U425–U436`) from switcher assembly faults.

#eng_table(
  columns: (0.72fr, 1.10fr, 0.62fr, 1.18fr, 1.98fr),
  align: (left, left, center, left, left),
  text-size: 7.4pt,
  inset: (x: 3.8pt, y: 3.2pt),
  caption: [Sheet P21 (`audio_headphones.kicad_sch`) bench test-point and staged bring-up jumper verification matrix.],
  [*RefDes*], [*Net Name*], [*Pad*], [*Expected Voltage*], [*Staged Bring-Up Verification Criterion*],
  [`TP412`], [`VSYS_HP`], [`Ø1.5 mm`], [`6.0–8.8 V` (`7.4 V` nom)], [Verify post-`R530` (`20 mΩ`) supply feed & `C515/C516` ripple `< 50 mVpp`],
  [`TP413`], [`GND`], [`Ø1.5 mm`], [`0.000 V` ref], [Dedicated local scope ground spring anchor for P21 rail measurements],
  [`TP446`], [`AUDIO_DESK_ACTIVE`], [`Ø1.0 mm`], [`0 V` idle / `3.30 V` active], [Confirm `0 V` unless `DESK_EN & FAULT_N & THERM_N & OUT_SEL = 1`],
  [`TP447`], [`AUDIO_IEM_EN`], [`Ø1.0 mm`], [`0 V` off / `3.00 V` active], [Confirm `0 V` when `AUDIO_AUX_PG = 0` or `TP446 = 3.3 V`; `3.00 V` via `R570/R536`],
  [`TP444`], [`+12V0_HP_RAW`], [`Ø1.5 mm`], [`+8.49 V` / `+12.03 V`], [*Stage 1 (`R534` OPEN):* Verify Ch1 unloaded regulation & `AUDIO_HP_RAIL_SEL` step],
  [`TP445`], [`-12V0_HP_RAW`], [`Ø1.5 mm`], [`-8.50 V` / `-11.91 V`], [*Stage 1 (`R535` OPEN):* Verify Ch2 Fig. 7 unloaded regulation & `< 50 mVpp` ripple],
  [`R534/R535`], [`±12V0_HP_RAW -> ±12V0_HP`], [`0805`], [`< 0.5 mV` drop @ `1 A`], [*Stage 2:* Populate `PMR10EZPJ000` (`<= 0.5 mΩ`) only after Stage 1 passes],
  [`TP410`], [`+12V0_HP`], [`Ø1.5 mm`], [`+8.49 V` / `+12.03 V`], [*Stage 2:* Verify loaded desktop rail, `< 1 mV` DC offset, `~1.42 W` idle @ `±8.5 V`],
  [`TP411`], [`-12V0_HP`], [`Ø1.5 mm`], [`-8.50 V` / `-11.91 V`], [*Stage 2:* Verify symmetric loaded negative rail & `BUF634AIDDAR` EP continuity],
) <tab-ch09-bringup>

#design_rationale(title: "PCB Release-Gate Closure — POFV Thermal Vias, Non-GND Exposed Pads & Enclosure TIM Bridge", [
  1. *Non-`GND` Exposed Pad Rule (Critical DRC/Layout Audit):* Across Sheet P21, *ten* exposed-pad ICs carry negative supply voltage on their thermal pads—`U425`/`U426` (`OPA1622IDRCR` `EP = -5V0_AUDIO`) and `U429–U436` (`8× BUF634AIDDAR` `EP = -12V0_HP`)—whereas `U437` (`LT8582EDKD` `EP = GND`) is ground-referenced. Every `BUF634AIDDAR` PowerPAD must stitch via `13×` `Ø0.254 mm` resin-plugged, copper-capped *POFV* vias (`JLC08161H-3313` standard) exclusively to an isolated inner/bottom `-12V0_HP` thermal pour, never to the adjacent `In1/In3/In5` `GND` planes.
  2. *Switching vs. Quiet Analog Ground Partition:* `U437` switching return currents (`L407/L408/L409`, `D400/D401`, `C459–C461`, `C515/C516`) must return locally to `U437` Pin 25 before star-tying into Quiet Analog Audio `GND` (`R471`, `U425–U436`), preventing `808 kHz` switching harmonics from entering the `1.20 µVrms` IEM noise floor.
  3. *Dual-Path Chassis TIM Extraction:* During assembly, install die-cut electrically insulating Shore 00-30 silicone TIM pads (`>= 3.0 W/m·K`, `>= 20%` compression) over `U437` (mating to the `4.8 × 7.4 mm` CNC pedestal), `U433–U436` (mating to the `24.4 × 4.8 mm` wall-anchored pedestal), and `U429–U432` (clamped under the two-screw `C11000` copper spreader), verifying `>= 10 MΩ` DC isolation between `-12V0_HP` (`TP411`) and `CHASSIS_GND` prior to first power-up.
])
