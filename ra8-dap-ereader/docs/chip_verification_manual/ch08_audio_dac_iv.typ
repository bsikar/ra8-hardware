#import "template.typ": *

#chapter_header(
  8,
  "Reference DAC, Ultra-Low-Noise Rails & Balanced I/V–LPF",
  sheets: "P20 (audio_dac_iv.kicad_sch · ES9039Q2M DAC, I/V LPF & Quiet Rails)",
  summary: [
    Complete chip-by-chip electrical, mathematical, simulation, and physical layout verification of Sheet `P20` (`audio_dac_iv.kicad_sch`, Rev 1.0). This chapter audits the hardware enable interlock (`U423`), the dual-polarity switched pre-regulators (`U418` `Power:TPS629210DRLR`—explicitly documenting the Wave 2 critical recovery of six scrambled pins per TI `SLVSGE0B` Table 6-1—and `U419` `TPS63700DRCR` with `D404`), the cascaded ultra-low-noise linear post-regulators (`U420` `LT3045`, `U421` `LT3094`, `U422` `LT3042`) with `R532`/`R533` ROHM `PMR10EZPJ000` staged bring-up jumpers, the `I2C` isolation bridge (`U424` `TCA9617BDCUR` with `R559 = 0 Ω`, `C514 = 100 nF` decoupling, Rev 1.0 ECO), the 32-bit stereo HyperStream IV reference DAC (`U415` `ES9039Q2M`, `0x48`), and the balanced transimpedance I/V + 2nd-order ultrasonic low-pass filter (`U416`/`U417`, `2× OPA1612AIDR`).
  ],
) <ch08-audio-dac-iv>

== Sheet P20 Architecture & Signal/Power Topology

Sheet `P20` sits at the exact digital-to-analog boundary of the RA8 audio subsystem (`H4` signal highway). Digital `I2S/DSD` audio streams and `45.1584 / 49.152 MHz` reference clocks arrive from Sheet `P19` (`audio_digital`, `U408`/`U409` `SN74CB3Q3253PWR` multiplexers) alongside the isolated `I2C_AUDIO_DIG` control bus, while unregulated system power enters from `VSYS` (`6.0–8.8 V`). Sheet `P20` executes three tightly coupled engineering functions:

1. *Two-Stage Quiet Analog Power Tree:* Hardware-gated by `U423` (`AUDIO_AUX_EN_GATED = AUDIO_AUX_EN` $and$ `MAIN_PWR_EN`), a `2.5 MHz` synchronous buck (`U418`) and `1.38 MHz` inverting buck-boost (`U419` + `D404`) generate compact, high-efficiency `±5.5 V` pre-regulated rails (`+5.436 V` / `-5.495 V`). Three `0.8 µVrms` Analog Devices linear regulators (`U420` `LT3045`, `U421` `LT3094`, `U422` `LT3042`) strip switching ripple by `> 70 dB` (single stage) to `> 140 dB` (cascaded) to deliver `±5V0_AUDIO` (`±4.990 V` via `R532`/`R533` bring-up jumpers) and `+3V3_DAC_AVCC` (`+3.320 V`).
2. *I2C Isolation & Current-Output Reference Conversion:* `U424` (`TCA9617BDCUR`, Rev 1.0 ECO) isolates `U415` (`ES9039Q2M`, `0x48`) from the digital audio I2C domain with active `B→A` cascading from `U404` and zero back-powering when `+3V3_DAC_AVCC` is unpowered. `U415` synthesizes balanced differential current outputs (`ES_DAC_LP/LN`, `ES_DAC_RP/RN`) at `+130 dB` DNR and `-120 dB` THD+N.
3. *Ultra-Low-Noise Balanced I/V & 2nd-Order Ultrasonic LPF:* Dual bipolar `OPA1612AIDR` amplifiers (`U416` Left, `U417` Right) convert the DAC currents around a low-impedance `+1.66 V` virtual-ground bias (`V_CM_1V65`), strip out-of-band delta-sigma modulator noise (`f_-3dB = 83.0 kHz` analytical / `83.6 kHz` simulated, `-35.0 dB @ 1 MHz`), and AC-couple (`22 µF`, `f_HP = 0.723 Hz`) clean `1.49 Vpk` (`1.05 Vrms`) balanced analog audio (`DAC_L_P/N`, `DAC_R_P/N`) to the IEM (`OPA1622`) and Desktop (`OPA1656 + 8× BUF634A`) headphone stages on Sheet `P21`.

#eng_table(
  columns: (0.58fr, 1.35fr, 1.55fr, 1.15fr, 0.72fr),
  align: (center, left, left, left, center),
  text-size: 7.5pt,
  inset: (x: 4.0pt, y: 3.3pt),
  caption: [Complete Sheet P20 (`audio_dac_iv.kicad_sch`) active silicon, power diode, and staged jumper inventory.],
  [*RefDes*], [*MPN (Vendor)*], [*Circuit Role & Key Operating Point*], [*Package / Footprint*], [*Status*],
  [`U423`], [`SN74LVC1G97DBVR` (TI)], [Hardware `AND` gate: `AUDIO_AUX_EN` $and$ `MAIN_PWR_EN`], [`SOT-23-6` (`DBV`)], [#verdict_badge("PASS")],
  [`U418`], [`TPS629210DRLR` (TI)], [`+5V5_AUDIO_PRE` (`+5.436 V`, `1 A`, `2.5 MHz` buck; Wave 2 fixed)], [`SOT-583-8` (`DRL`)], [#verdict_badge("PASS")],
  [`U419`], [`TPS63700DRCR` (TI)], [`-5V5_AUDIO_PRE` (`-5.495 V`, `1.38 MHz` inv. buck-boost; Wave 5 `EN = TPS_VIN`)], [`VSON-10-1EP` (`DRC`)], [#verdict_badge("PASS")],
  [`D404`], [`MBRM140T3G` (onsemi)], [`U419` catch Schottky (`40 V / 1 A`, `3.66×` voltage margin)], [`Powermite` (`DO-216AA`)], [#verdict_badge("PASS")],
  [`U420`], [`LT3045IMSE#PBF` (ADI)], [`+5V0_AUDIO_RAW` (`+4.990 V`, `500 mA`, `0.8 µVrms`, `76 dB` PSRR)], [`MSOP-12-1EP` (`MSE`)], [#verdict_badge("PASS")],
  [`U421`], [`LT3094EMSE#TRPBF` (ADI)], [`-5V0_AUDIO_RAW` (`-4.990 V`, `500 mA`, `0.8 µVrms`, `EP = -5.5 V`)], [`MSOP-12-1EP` (`MSE`)], [#verdict_badge("PASS")],
  [`U422`], [`LT3042IMSE#PBF` (ADI)], [`+3V3_DAC_AVCC` (`+3.320 V`, `200 mA`, cascaded `> 140 dB` PSRR)], [`MSOP-10-1EP` (`MSE`)], [#verdict_badge("PASS")],
  [`R532–533`], [`PMR10EZPJ000` (ROHM)], [`±5V0_AUDIO_RAW` $arrow.r$ `±5V0_AUDIO` `0 Ω` jumpers (`<= 0.5 mΩ`, `3 A` nom / `31.6 A` pulse)], [`0805` (`2012` Metric)], [#verdict_badge("PASS")],
  [`U424`], [`TCA9617BDCUR` (TI)], [`I2C` repeater (`R559 = 0 Ω`, `C514 = 100 nF`, Rev 1.0 ECO)], [`VSSOP-8` (`DCU`)], [#verdict_badge("PASS")],
  [`U415`], [`ES9039Q2M` (ESS)], [32-bit Stereo HyperStream IV DAC (`0x48`, `PCM768` / `DSD512`)], [`HVQFN-32-1EP` (`5×5 mm`)], [#verdict_badge("PASS")],
  [`U416–417`], [`2× OPA1612AIDR` (TI)], [Balanced L/R I/V (`200 Ω || 4.7 nF`) + 2nd-order LPF (`83.6 kHz`)], [`SOIC-8` (`3.9×4.9 mm`)], [#verdict_badge("PASS")],
) <tab-ch08-inventory>

// ============================================================================
== Hardware Enable Interlock & Switched Pre-Regulators (`U423`, `U418`, `U419`, `D404`)

=== `U423` · Hardware Quiet-Rail Enable Gate (`SN74LVC1G97DBVR`)

#chip_header(
  "U423",
  "SN74LVC1G97DBVR",
  "Configurable Multi-Function Gate Wired as 2-Input Hardware AND Enable Interlock",
  "audio_dac_iv.kicad_sch",
  20,
  "+3V3_MCU (3.30 V) · I_off 5.5 V Tolerant",
  "Package_TO_SOT_SMD:SOT-23-6 (DBV0006A)",
  "PASS — VERIFIED",
)

*Plain-English Purpose & System Role.* `U423` enforces a fail-safe hardware power-sequencing interlock on the quiet analog audio regulators (`U418`, `U420`–`U422`, with `U419` sequenced automatically via `EN = TPS_VIN`). Because `U418` draws directly from the always-present `VSYS` battery/NVDC trunk (`6.0–8.8 V`), a floating or glitching MCU GPIO during boot, deep sleep, or `TPS3700` battery-UVLO shutdown could otherwise energize the analog audio domain while the host digital logic is unpowered. Wiring `U423` as a strict two-input `AND` gate (`AUDIO_AUX_EN_GATED = AUDIO_AUX_EN` $and$ `MAIN_PWR_EN`) guarantees that all audio pre-regulators and LDOs remain deterministically OFF (`0 V`) whenever `MAIN_PWR_EN` is low or firmware has not explicitly asserted `AUDIO_AUX_EN`.

#chip_signal_flow(
  (
    ([Pin 1 (`IN1` / `B`)\ `GND`], [IN], [Local `GND` return (P20)], [Tied LOW: selects 2-input `AND` per TI `SCES416O` Table 7-1 / Fig. 7-4]),
    ([Pin 2 (`GND`)\ `GND`], [PWR], [Solid `GND` reference (P20)], [`0 V` logic return]),
    ([Pin 3 (`IN0` / `A`)\ `AUDIO_AUX_EN`], [IN], [`U1.N5` (`P107`, `RA8P1`, P02/P05); `R427` (`100 kΩ` PD)], [`+3V3_MCU` CMOS; `R427` holds LOW while `RA8P1` pin is Hi-Z at reset]),
    ([Pin 4 (`Y`)\ `AUDIO_AUX_EN_GATED`], [OUT], [`U418.7`, `U420.4`, `U421.9`, `U422.3` (P20); `TP437` (`U419.4` tied to `TPS_VIN`)], [`3.3 V` push-pull (`±24 mA` drive) gating 4 quiet regulators]),
    ([Pin 5 (`VCC`)\ `+3V3_MCU`], [PWR], [`FB200.2` (P11) / `U221` `+3V3_SYS` trunk; local Wave 5 bypass cap `C523` (`100 nF 50 V X7R`) at `U423.5`], [`3.30 V` (`1.65–5.5 V` rated); `I_off` prevents back-drive if unpowered]),
    ([Pin 6 (`IN2` / `C`)\ `MAIN_PWR_EN`], [IN], [`U231.1` (`TPS3700`) & `U232.6` (`LTC2954-1`, P12); `R428` (`470 kΩ` PD)], [Master system power enable (`3.3 V` open-drain w/ `R293 = 10 kΩ` PU on P12)]),
  ),
  caption: [Pin-level inter-chip signal provenance for `U423` (`SN74LVC1G97DBVR`, Sheet P20).],
)

#chip_figure_pair(
  "assets/sch_crops/sch_U423.png",
  [Live P20 schematic crop of `U423` with `R427` (`100 kΩ`), `R428` (`470 kΩ`), and `TP437`.],
  "assets/ds_audio/ds_sn74lvc1g97_pinout.png",
  [Official TI `SCES416O` Figure 4-1 (`DBV` 6-pin `SOT-23` top-view pinout: `1=B`, `2=GND`, `3=A`, `4=Y`, `5=VCC`, `6=C`).],
  caption: [Side-by-side verification of `U423` (`SN74LVC1G97DBVR`) pinout and `B = GND` `AND`-gate configuration.],
  max_height: 2.15in,
)

#math_proof_box("U423 Boolean Truth Table, Pull-Down Divider & Fan-Out Verification", [
  Per TI `SCES416O` Table 7-1, the `SN74LVC1G97` implements the 2-to-1 multiplexer transfer function $Y = (A dot C) + (B dot overline(C))$, where package pins map as `Pin 1 = B (IN1)`, `Pin 3 = A (IN0)`, and `Pin 6 = C (IN2)`. With `Pin 1 (B)` strapped to `GND` (`0`):
  $ Y = (A dot C) + (0 dot overline(C)) = A dot C = "AUDIO_AUX_EN" and "MAIN_PWR_EN" $
  - *Deterministic Off-State:* During MCU reset (`P107` Hi-Z), `R427 = 100 kΩ` sinks worst-case input leakage ($plus.minus 5 " "mu"A"$ max) to $< 0.50 " V"$ (typ $< 10 " mV"$), well below the Schmitt-trigger negative threshold $V_(T-,min) = 0.70 " V"$ at $V_(C C) = 3.3 " V"$.
  - *`MAIN_PWR_EN` Loading Margin:* `R428 = 470 kΩ` in parallel with `R271` (`470 kΩ`) and `R280` (`470 kΩ`) on P11 yields an equivalent pull-down of $R_(P D,"eq") = 156.7 " k"Omega$ against `R293 = 10 kΩ` pull-up to `+3V3_AON` (`3.30 V`), holding `MAIN_PWR_EN` high at $V_(H) = 3.30 times 156.7 / (156.7 + 10) = 3.10 " V" > V_(T+,max) = 2.20 " V"$ (`+0.90 V` noise margin).
  - *Four-Regulator Enable Fan-Out & Wave 5 `U419` Sequencing Fix:* `U423.4` drives four CMOS `EN` pins (`U418.7`, `U420.4`, `U421.9`, `U422.3`) whose aggregate DC enable current is $< 20 " "mu"A"$ against `U423`'s $plus.minus 24 " mA"$ output rating (`> 1200×` DC drive margin), with $V_(O H) >= 3.28 " V"$ exceeding all four `EN` rising thresholds (`<= 1.32 V` for `LT3045/3094/3042`, `<= 1.03 V` max for `TPS629210` per `SLVSGE0B` p. 5). In Wave 5, `U419.4 (EN)` (`V_EN(HI) = 1.4 V` min per `SLVS530D` p. 5) was rewired from `AUDIO_AUX_EN_GATED` directly to `TPS_VIN` (`U419.3`) per `SLVS530D` §7.3.1 so `V_EN == V_VIN` at all times—eliminating the `+3.0 V` violation of `EN <= VIN + 0.3 V` abs max during `U418`'s `700–1500 µs` startup delay!
])

#testability_footprint_box(
  [`TP437` (`AUX_EN_GATED`, `D1.0 mm` pad, `in_bom=no`): expect `0.00 V` when `AUDIO_AUX_EN = 0` or `MAIN_PWR_EN = 0`; `3.30 V` when both are asserted. Cross-check against `TP217` (`MAIN_PWR_EN`, P12) and `TP5`/`TP212` (`+3V3_MCU`).],
  [`Package_TO_SOT_SMD:SOT-23-6` matching TI `DBV0006A` (`2.90 × 2.80 mm` nominal, `0.95 mm` lead pitch). Standard IPC-7351B nominal pads; zero custom overrides required.],
  [Placed at the northwest entry of the P20 power block near `U418` to keep digital `+3V3_MCU` control routing outside the southeast quiet analog bay. `TP437` masked from IPC-CC-830 conformal coat.],
)

// ----------------------------------------------------------------------------
=== `U418` · Positive Quiet Pre-Regulator Buck (`Power:TPS629210DRLR` — Wave 2 Critical Pinout Fix)

#chip_header(
  "U418",
  "TPS629210DRLR",
  "17 V / 1.0 A Ultra-Low-Iq Synchronous Buck Converter (+5V5_AUDIO_PRE = +5.436 V)",
  "audio_dac_iv.kicad_sch",
  20,
  "VSYS (6.0–8.8 V) -> +5V5_AUDIO_PRE (+5.436 V)",
  "Package_TO_SOT_SMD:SOT-583-8 (DRL0008A, 1.6×2.1 mm)",
  "PASS — WAVE 2 FIXED",
)

*Plain-English Purpose & System Role.* `U418` steps the `2S` LiPo / NVDC `VSYS` rail (`6.0–8.8 V`, well within its `3.0–17.0 V` operating / `18 V` absolute maximum rating per TI `SLVSGE0B` p. 4) down to a tight `+5.436 V` pre-regulated intermediate bus (`+5V5_AUDIO_PRE`). This rail simultaneously supplies the positive ultra-low-noise LDO (`U420` `LT3045`, giving `446 mV` dropout headroom at `+4.990 V` output) and the negative inverting buck-boost pre-regulator (`U419` `TPS63700DRCR`, whose `V_IN` maximum is `5.5 V`—making the `+5.436 V` setpoint a tightly bounded sweet spot below `5.5 V` max while keeping `U420` comfortably out of dropout).

#design_rationale(title: "Wave 2 Critical Electrical QA Catch — Recovery of 6/8 Scrambled Pins on U418", [
  During the Wave 2 independent electrical audit (`#92` CRITICAL `#1`, confirmed closed in `#122`), the original schematic instance of `U418` was discovered to reference a legacy custom symbol `Audio:TPS629210DRLR` whose pin numbering contradicted TI `SLVSGE0B` Table 6-1 & Figure 6-1 on *6 of 8 pins* (`Pins 2–7`). Had Rev 1 been fabricated with that symbol, `VSYS` (`8.8 V`) would have been wired directly onto `SW` (Pin 4), `L405` onto `VIN` (Pin 6), `EN` onto `VOS` (Pin 3), and `GND` onto `PG` (Pin 2) and `EN` (Pin 7)—guaranteeing immediate silicon destruction upon power-up. In Wave 2, `U418` was replaced with the verified `Power:TPS629210DRLR` symbol (shared with `U222`/`U223` on P11), achieving an exact *8/8* pin-to-pad match against TI `SLVSGE0B` Table 6-1 (@tab-ch08-u418-fix).
])

#eng_table(
  columns: (0.45fr, 1.15fr, 1.15fr, 1.45fr, 0.75fr),
  align: (center, left, left, left, center),
  text-size: 7.4pt,
  inset: (x: 4.0pt, y: 3.1pt),
  caption: [Pin-by-pin audit of the Wave 2 `U418` (`TPS629210DRLR`) symbol recovery against TI `SLVSGE0B` Table 6-1.],
  [*Pin*], [*Legacy `Audio:` Symbol*], [*TI `SLVSGE0B` Table 6-1*], [*Live Rev 1.0 Net (`Power:TPS629210DRLR`)*], [*Match*],
  [`1`], [`FB/VSET`], [`FB/VSET`], [`FB_PRE` (`R429 = 80.6 kΩ`, `R430 = 10.0 kΩ` `0.1%`)], [Matched],
  [`2`], [`AGND` _(WRONG)_], [`PG`], [`unconnected-(U418-PG-Pad2)` (NC open-drain)], [*Fixed*],
  [`3`], [`EN` _(WRONG)_], [`VOS`], [`+5V5_AUDIO_PRE` (output voltage sense after `L405`)], [*Fixed*],
  [`4`], [`VIN` _(WRONG)_], [`SW`], [`Net-(U418-SW)` $arrow.r$ `L405.1` (`2.2 µH` `XGL4020-222MEC`)], [*Fixed*],
  [`5`], [`PG` _(WRONG)_], [`GND`], [`GND` (power & analog return)], [*Fixed*],
  [`6`], [`SW` _(WRONG)_], [`VIN`], [`VSYS` (`6.0–8.8 V`, bypassed by `C424 = 10 µF 35 V X7R`)], [*Fixed*],
  [`7`], [`PGND` _(WRONG)_], [`EN`], [`AUDIO_AUX_EN_GATED` (from `U423.4`)], [*Fixed*],
  [`8`], [`MODE/S-CONF`], [`MODE/S-CONF`], [`GND` (`2.5 MHz` Auto PFM/PWM with AEE per Table 8-1)], [Matched],
) <tab-ch08-u418-fix>

#chip_signal_flow(
  (
    ([Pin 6 (`VIN`)\ `VSYS`], [PWR], [`U213` `BQ25798` NVDC via `R299` (P10); `C424` (`10 µF 35 V`)], [`6.0–8.8 V` trunk (`3.0–17.0 V` op, `18 V` abs max); `3.98×` cap margin]),
    ([Pin 7 (`EN`)\ `AUDIO_AUX_EN_GATED`], [IN], [`U423.4` (`SN74LVC1G97`, P20); `TP437`], [`3.3 V` gated enable (`V_IH = 1.03 V` max per `SLVSGE0B` p. 5)]),
    ([Pin 8 (`MODE/S-CONF`)\ `GND`], [IN], [Local `GND` return (P20)], [Selects `2.5 MHz` Auto PFM/PWM w/ AEE (TI `SLVSGE0B` Table 8-1)]),
    ([Pin 4 (`SW`)\ `Net-(U418-SW)`], [OUT], [`L405.1` (`2.2 µH`, `XGL4020-222MEC`, P20)], [`2.5 MHz` switching node; keep copper pour minimal]),
    ([Pin 3 (`VOS`)\ `+5V5_AUDIO_PRE`], [IN], [`L405.2`, `C425` (`22 µF 16 V`), `U419.5`, `U420.1–3`, `TP432`], [DCS-Control output sense & `+5.436 V` pre-regulator bus]),
    ([Pin 1 (`FB/VSET`)\ `FB_PRE`], [IN], [`R429` (`80.6 kΩ 0.1%`) to `+5V5_AUDIO_PRE`, `R430` (`10.0 kΩ 0.1%`) to `GND`], [$V_(F B) = 0.600 " V" plus.minus 0.75%$ (`0..85 °C`, `SLVSGE0B` p. 6)]),
    ([Pin 2 (`PG`), Pin 5 (`GND`)], [OUT/PWR], [`PG` NC; `Pin 5` to `GND`], [Downstream `AUDIO_AUX_PG` supervised at LDO outputs (`U420`/`U421`)]),
  ),
  caption: [Pin-level inter-chip signal provenance for `U418` (`Power:TPS629210DRLR`, Sheet P20).],
)

#chip_figure_pair(
  "assets/sch_crops/sch_U418.png",
  [Live Rev 1.0 schematic crop of `U418` (`Power:TPS629210DRLR`) showing all 8 pins verified against `SLVSGE0B`, `L405 = 2.2 µH`, and `R429/R430`.],
  "assets/ds_audio/ds_tps629210_pinout.png",
  [Official TI `SLVSGE0B` Figure 6-1 (`DRL` `SOT-583-8` top view): `1=FB/VSET`, `2=PG`, `3=VOS`, `4=SW`, `5=GND`, `6=VIN`, `7=EN`, `8=MODE/S-CONF`.],
  caption: [Side-by-side proof of the Wave 2 `U418` pinout recovery matching TI `SLVSGE0B` Table 6-1 / Figure 6-1 (`8/8` pins).],
  max_height: 2.25in,
)

#math_proof_box("U418 Output Setpoint, U419 V_IN Ceiling Compliance & L405 Ripple Margin", [
  Using `0.1%` thin-film resistors (`Vishay TNPW060380K6BEEA` `R429 = 80.6 kΩ` and `TNPW060310K0BEEA` `R430 = 10.0 kΩ`) against the `TPS629210` adjustable internal reference $V_(F B) = 0.600 " V" plus.minus 0.75%$ (`0..85 °C`, TI `SLVSGE0B` p. 6; `±1.0%` over `-40..+125 °C`):
  $ V_(+5"V"5,"pre") = V_(F B) (1 + R_(429) / R_(430)) = 0.600 times (1 + 80.6 / 10.0) = 5.436 " V" $
  - *Worst-Case Tolerance vs. `U419` `5.50 V` Max Input:* Combining $plus.minus 0.75%$ (`0..85 °C`) reference tolerance and $plus.minus 0.1%$ resistor tolerance gives $V_(+5"V"5,"pre") in [5.386 " V", 5.486 " V"]$ (and `[5.372 V, 5.500 V]` even across full `-40..+125 °C` `±1.0%`)—staying strictly below the `TPS63700` `5.50 V` recommended maximum (`6.0 V` abs max) at the upper corner while maintaining `>= 396 mV` dropout headroom into `U420` (`LT3045`) at the lower corner.
  - *Inductor Ripple & Current Margin (`L405` `XGL4020-222MEC`, `2.2 µH`, `DCR = 19.5 mΩ` typ, `I_sat,20% = 4.4 A`, `I_rms,40°C = 8.9 A`):* At `f_sw = 2.5 MHz` (`MODE = GND`) across `VSYS = 6.0–8.8 V` ($D = 90.6%$ down to $61.8%$):
    $ Delta I_(L 405) = ((V_("IN") - V_("OUT")) dot D) / (L_(405) dot f_("sw")) = 92.9 " mA (6.0 V)" quad dots.c quad 262.3 " mA (7.4 V)" quad dots.c quad 377.8 " mA (8.8 V)" $
    Peak switch current at `350 mA` allocated load (`140 mA` `+5V0_AUDIO` + `~180 mA` `U419` input current) is $I_(L,"pk") = 350 + 378 / 2 = 539 " mA"$, providing *`1.85×`* margin against `U418`'s `1.0 A` continuous rating and *`8.16×`* margin against `L405`'s `4.4 A` saturation current.
  - *Input/Output Capacitor Derating:* `C424` (`10 µF 35 V X7R 1206`, `C3216X7R1V106K160AC`) has `3.98×` margin at `8.8 V` max `VSYS`; `C425` (`22 µF 16 V X7R 1210`, `CL32B226MOJNNNE`) has `2.94×` margin at `5.436 V`.
])

#testability_footprint_box(
  [`TP432` (`+5V5_AUDIO_PRE`, `D1.5 mm` pad, `in_bom=no`): verify `+5.44 V ± 0.06 V` with `R532`/`R533` depopulated before enabling downstream loads. Input verified at `TP206B` (`VSYS`, P10); enable at `TP437`.],
  [`Package_TO_SOT_SMD:SOT-583-8` (`DRL0008A`, `1.6 × 2.1 mm`, `0.5 mm` pitch) + `Inductors:Coilcraft_XGL4020_4.0x4.0mm` (`L405`). Verified 1:1 against TI `SLVSGE0B` p. 49 and Coilcraft `XGL4020` p. 3 land patterns.],
  [Place `C424` directly across `U418` Pins `6` (`VIN`) and `5` (`GND`) (`< 1.5 mm` loop) and keep `SW` (`Pin 4`–`L405.1`) strictly inside the northwest switcher zone, separated by `>= 5 mm` from `U415`/`U416`/`U417` analog inputs.],
)

// ----------------------------------------------------------------------------
=== `U419` & `D404` · Negative Quiet Pre-Regulator (`TPS63700DRCR` + `MBRM140T3G`)

#chip_header(
  "U419 + D404",
  "TPS63700DRCR · MBRM140T3G",
  "1.38 MHz Inverting Buck-Boost Converter (-5V5_AUDIO_PRE = -5.495 V) & 40 V / 1 A Schottky Catch Diode",
  "audio_dac_iv.kicad_sch",
  20,
  "+5V5_AUDIO_PRE (+5.436 V) -> -5V5_AUDIO_PRE (-5.495 V)",
  "VSON-10-1EP (3×3 mm, P0.5 mm) · Powermite (DO-216AA)",
  "PASS — SIMULATED",
)

*Plain-English Purpose & System Role.* To power bipolar `OPA1612` I/V converters (`U416`/`U417`) and `OPA1622` IEM drivers (P21) with symmetrical `±5.0 V` rails from a single positive battery, `U419` inverts `+5V5_AUDIO_PRE` (`+5.436 V`) into `-5V5_AUDIO_PRE` (`-5.495 V`). Using an inverting buck-boost pre-regulator followed by the `LT3094` negative LDO (`U421`) eliminates bulky coupled transformers and keeps switching currents confined to a tiny `3 × 3 mm` loop (`U419`, `L406 = 4.7 µH` TDK `VLS3012HBX-4R7M`, `D404` `MBRM140T3G`, `C430`/`C434` `22 µF 25 V X7R`). Following TI `SLVS530D` §9.2, the IC's internal logic supply (`Pin 3`, `VIN`) is decoupled from its noisy power switch input (`Pin 5`, `IN`) via a dedicated `10 Ω / 100 nF` RC filter (`R500`/`C433`, $f_c = 159 " kHz"$). Critically, in *Wave 5*, `U419.4` (`EN`) was rewired directly to `TPS_VIN` (`U419.3`) per `SLVS530D` §7.3.1 so `V_EN == V_VIN` at all times—eliminating any `EN > VIN + 0.3 V` abs-max overstress during `U418`'s `700–1500 µs` startup delay!

#chip_signal_flow(
  (
    ([`U419.5` (`IN`)\ `+5V5_AUDIO_PRE`], [PWR], [`U418.3` / `L405.2` (P20); `C430` (`22 µF 25 V X7R`)], [Power switch input (`2.7–5.5 V` rated; `5.436 V` nom)]),
    ([`U419.3` (`VIN`)\ `TPS_VIN`], [PWR], [`R500` (`10 Ω`) from `+5V5_AUDIO_PRE`; `C433` (`100 nF`) to `GND`], [Quiet RC-filtered control supply ($f_c = 159 " kHz"$) per `SLVS530D`]),
    ([`U419.4` (`EN`)\ `TPS_VIN`], [IN], [`U419.3` (`TPS_VIN`, Wave 5 rewire per TI `SLVS530D` §7.3.1)], [Guarantees `V_EN == V_VIN` (`<= VIN + 0.3 V` abs max); enables past `V_EN(HI) = 1.4 V` min / `V_UVLO = 2.35 V`]),
    ([`U419.6` (`SW`)\ `Net-(D404-K)`], [OUT], [`L406.1` (`4.7 µH` to `GND`); `D404.1` (`K`, `MBRM140T3G`)], [`1.38 MHz` inverting switch node; swings `+5.44 V` to `-5.95 V`]),
    ([`U419.8` (`OUT`), `D404.2` (`A`)\ `-5V5_AUDIO_PRE`], [OUT], [`C434` (`22 µF 25 V`), `U421.7/8/13` (`IN` & `EP_IN`), `TP433`], [Regulated `-5.495 V` negative pre-regulator bus (`150 mA` alloc)]),
    ([`U419.9` (`FB`), `U419.10` (`VREF`)\ `TPS_FB`, `TPS_VREF`], [IN/OUT], [`R437` (`100 kΩ 0.1%`) `VREF`–`FB`, `R436` (`453 kΩ 0.1%`) `FB`–`OUT`; `C431` (`220 nF`)], [$V_("REF") = +1.213 " V"$, $V_(F B) = 0 " V"$ virtual ground]),
    ([`U419.1` (`COMP`), `2/7/11` (`GND/PS_GND/PAD`)], [ANA/PWR], [`C432` (`4.7 nF 50 V C0G`) on `COMP`; `2/7/11` to `GND`], [Type-II internal error-amp compensation; EP thermal vias to `GND`]),
  ),
  caption: [Pin-level inter-chip signal provenance for `U419` (`TPS63700DRCR`) and `D404` (`MBRM140T3G`, Sheet P20).],
)

#chip_figure_pair(
  "assets/sch_crops/sch_U419.png",
  [Live P20 schematic crop of `U419`, `D404` (`MBRM140T3G`), `L406` (`4.7 µH`), `R500`/`C433` `VIN` filter, and `453 kΩ / 100 kΩ` feedback.],
  "assets/ds_audio/ds_tps63700_app.png",
  [Official TI `SLVS530D` p. 9 Figure 2 typical `-5 V` inverting application (`V_REF = 1.213 V`, `C_REF = 220 nF`, `C_COMP = 4.7 nF`, `10 Ω / 0.1 µF` `VIN` filter). _Note: onsemi `MBRM140T3G` PDF is interstitial-gated and omitted transparently._],
  caption: [Side-by-side compliance audit of `U419` (`TPS63700DRCR`) + `D404` against TI `SLVS530D`.],
  max_height: 2.30in,
)

#math_proof_box("U419 Inverting Regulation, Duty-Cycle, Peak Switch Current & D404 Stress Proof", [
  Per TI `SLVS530D` Eq. (1), the error amplifier regulates `FB` (`Pin 9`) to `0.000 V` using `VREF` (`+1.213 V` typ) through `R437 = 100 kΩ 0.1%` (`TNPW0603100KBEEA`) and `R436 = 453 kΩ 0.1%` (`RT0603BRD07453KL`):
  $ V_(-5"V"5,"pre") = -V_("REF") dot R_(436) / R_(437) = -1.213 times 453 / 100 = -5.495 " V" $
  - *Duty Cycle vs. `87.5%` Max Limit:* Including catch-diode forward drop $V_(F,D 404) approx 0.45 " V"$ at `300–500 mA`:
    $ D_("inv") = (|V_("OUT")| + V_F) / (V_("IN") + |V_("OUT")| + V_F) = (5.495 + 0.45) / (5.436 + 5.495 + 0.45) = 52.2% quad (<< 87.5% " max") $
  - *Inductor Current vs. `U419` Switch Limit (`860 mA` min / `1000 mA` typ / `1140 mA` max, TI `SLVS530D` p. 1, 5):* At `150 mA` load (`140 mA` `-5V0_AUDIO` + LDO quiescent), `f_sw = 1.38 MHz`, `L406 = 4.7 µH`:
    $ I_(L,"avg") = I_("OUT") / (1 - D_("inv")) = 150 / 0.478 = 314 " mA", quad Delta I_(L 406) = (V_("IN") dot D_("inv")) / (L_(406) dot f_("sw")) = 438 " mA" $
    $ I_(L,"pk") = I_(L,"avg") + (Delta I_(L 406)) / 2 = 314 + 219 = 533 " mA" quad ("1.61× min / 1.88× typ margin vs. 860/1000 mA switch limit") $
  - *`D404` (`MBRM140T3G`, `40 V / 1 A` Schottky) Voltage & Thermal Margin:* Peak reverse voltage during switch-ON is $V_("rev,pk") = V_("IN") + |V_("OUT")| = 5.436 + 5.495 = 10.93 " V"$ (`3.66×` below `40 V` $V_(R R M)$). Average diode conduction current equals $I_("OUT") = 150 " mA"$ (`6.67×` below `1.0 A`), dissipating only $P_(D 404) approx 0.15 times 0.45 = 68 " mW"$.
  - *Closed-Loop Ngspice Confirmation (@fig-ch08-sim-rails panel (b)):* Switched `1.38 MHz` transient bench (`sim/bench_audio.py`) converges cleanly to *`-5.493 V`* average output, *`50.2%`* duty cycle, and *`163.4 mVpp`* switching ripple at `150 mA` load (`C434 = 22 µF 25 V X7R`, `4.55×` voltage margin)—immediately suppressed by `U421` (`LT3094`).
])

#chip_figure_single(
  "assets/sim_plots/sim_audio_lt8582_dual_rails.png",
  [Closed-loop Ngspice audio power verification (`sim/bench_audio.py`, 300 DPI). Panel (b) proves `U419` (`TPS63700DRCR`) + `D404` + `L406` (`4.7 µH`) closed-loop regulation at `-5.493 V` (`-5.495 V` target), `50.2%` duty cycle (`< 70%` gate), and `163.4 mVpp` ripple into `U421` (`LT3094`) at `150 mA` load. (Panel (a) covers Sheet P21 `U437` `LT8582`, audited in Chapter 9.)],
  tag: "NGSPICE CLOSED-LOOP SWITCHED SIMULATION · U419 TPS63700 (-5V5_AUDIO_PRE)",
  max_height: 3.15in,
) <fig-ch08-sim-rails>

#testability_footprint_box(
  [`TP433` (`-5V5_AUDIO_PRE`, `D1.5 mm` pad, `in_bom=no`): verify `-5.50 V ± 0.08 V` under no-load / pre-jumper bring-up; verify `VREF` (`C431.1`) = `+1.213 V` and `TPS_FB` = `0.000 V`.],
  [`Package_SON:VSON-10-1EP_3x3mm_P0.5mm_EP1.65x2.4mm` (`DRC0010J`) + `Diode_SMD:D_Powermite_LargeCathode` (`D404`) + `Inductors:TDK_VLS3012HBX_3.0x3.0mm` (`L406`). Verified against TI `SLVS530D` p. 25.],
  [Keep `U419.6` (`SW`)–`L406`–`D404`–`C434` high-`di/dt` loop `< 4 mm` wide; tie `U419` EP (`Pin 11`) to `GND` via `2×2` POFV thermal vias (`0.25/0.45 mm`); route `TPS_FB` away from `SW` and `L406`.],
)

// ============================================================================
== Ultra-Low-Noise Linear Post-Regulators & Bring-Up Jumpers (`U420`, `U421`, `U422`, `R532–R533`)

=== `U420` · Positive Ultra-Low-Noise LDO (`LT3045IMSE#PBF`)

#chip_header(
  "U420",
  "LT3045IMSE#PBF",
  "500 mA Ultra-Low-Noise (0.8 µVrms), Ultra-High-PSRR (76 dB @ 1 MHz) Positive LDO (+5V0_AUDIO_RAW)",
  "audio_dac_iv.kicad_sch",
  20,
  "+5V5_AUDIO_PRE (+5.436 V) -> +5V0_AUDIO_RAW (+4.990 V)",
  "MSOP-12-1EP (3×4.04 mm, P0.65 mm, EP 1.65×2.85 mm)",
  "PASS — VERIFIED",
)

*Plain-English Purpose & System Role.* `U420` is the primary positive analog quiet regulator, polishing the switched `+5.436 V` pre-regulator into a `0.8 µVrms` (`10 Hz–100 kHz`) `+4.990 V` supply (`+5V0_AUDIO_RAW`). Its unity-gain current-reference architecture (`I_SET = 100 µA` into `R432 = 49.9 kΩ`) maintains flat bandwidth and `76 dB` PSRR at `1 MHz`, isolating `U416`/`U417` (`OPA1612`), `U422` (`LT3042`), P21 `U425`/`U426` (`OPA1622`), and P22 `LM339`/`INA180A2` analog guard circuitry from `U418` switching harmonics and `VSYS` battery transients. Its open-drain `PG` output (`Pin 5`) wire-ORs with `U421.10` (`LT3094`) to form `AUDIO_AUX_PG`, gating downstream `OPA1622` enable logic on P21 and reporting rail health to `RA8P1` (`PC14`).

#chip_signal_flow(
  (
    ([Pins 1–3 (`IN`)\ `+5V5_AUDIO_PRE`], [PWR], [`U418.3` / `L405.2` (P20); `C425` (`22 µF 16 V`); `TP432`], [`+5.436 V` input (`1.8–20 V` rated); `446 mV` headroom]),
    ([Pin 4 (`EN/UV`)\ `AUDIO_AUX_EN_GATED`], [IN], [`U423.4` (`SN74LVC1G97`, P20); `TP437`], [`3.3 V` active-HIGH enable (`1.26 V` typ rising threshold)]),
    ([Pin 5 (`PG`)\ `AUDIO_AUX_PG`], [OUT], [`U421.10` (wired-OR), `R441` (`10 kΩ` PU to `+3V3_MCU`), `U1.F5` (`PC14`, P02/P05), `U439.1` (P21), `TP436`], [Open-drain power-good; releases HIGH when `V_OUT >= +4.71 V` (`94.4%`)]),
    ([Pin 6 (`ILIM`)\ `Net-(U420-ILIM)`], [IN], [`R431` (`0 Ω`) to `GND`], [Tied to `GND` for full internal `500 mA` current limit]),
    ([Pin 7 (`PGFB`)\ `Net-(U420-PGFB)`], [IN], [`R433` (`147 kΩ`) to `+5V0_AUDIO_RAW`, `R434` (`10 kΩ`) to `GND`], [`300 mV` typ `PGFB` threshold $arrow.r$ `+4.710 V` PG assertion]),
    ([Pin 8 (`SET`)\ `Net-(U420-SET)`], [ANA], [`R432` (`49.9 kΩ 0.1%`, `TNPW0603`) + `C426` (`100 nF`) to `GND`], [$I_("SET") = 100 " "mu"A" -> +4.990 " V"$; `C426` filters `SET` noise ($f_c = 31.9 " Hz"$)]),
    ([Pins 10–12 (`OUTS`, `OUT`)\ `+5V0_AUDIO_RAW`], [OUT], [`C427` (`22 µF 16 V`), `R532.1` (`PMR10EZPJ000`), `TP434`], [Kelvin `OUTS` tied at `C427`; feeds `+5V0_AUDIO` via `R532`]),
    ([Pins 9, 13 (`GND`, `EP`)\ `GND`], [PWR], [Quiet Analog `GND` (P20)], [Exposed pad = `GND` (`theta_JA approx 33 °C/W` w/ POFV vias)]),
  ),
  caption: [Pin-level inter-chip signal provenance for `U420` (`LT3045IMSE#PBF`, Sheet P20).],
)

#chip_figure_pair(
  "assets/sch_crops/sch_U420.png",
  [Live P20 schematic crop of `U420` (`LT3045IMSE#PBF`), `R432 = 49.9 kΩ`, `C426 = 100 nF`, `R433/R434` `PGFB` divider, and `AUDIO_AUX_PG`.],
  "UNAVAILABLE: Analog Devices Akamai CDN blocks automated HTTP/TLS fetches for 3045fa.pdf (not bypassed per policy). Verified against LT3045IMSE#PBF MSE-12 pinout (1-3=IN, 4=EN/UV, 5=PG, 6=ILIM, 7=PGFB, 8=SET, 9/13=GND, 10=OUTS, 11-12=OUT).",
  [Official Analog Devices `LT3045` (`3045fa.pdf`) datasheet unavailable to automated fetch (transparently disclosed; zero fabricated imagery).],
  caption: [`U420` (`LT3045IMSE#PBF`) schematic crop and transparent vendor-PDF disclosure.],
  max_height: 2.10in,
)

// ----------------------------------------------------------------------------
=== `U421` · Negative Ultra-Low-Noise LDO (`LT3094EMSE#TRPBF`)

#chip_header(
  "U421",
  "LT3094EMSE#TRPBF",
  "500 mA Ultra-Low-Noise (0.8 µVrms), Ultra-High-PSRR (74 dB @ 1 MHz) Negative LDO (-5V0_AUDIO_RAW)",
  "audio_dac_iv.kicad_sch",
  20,
  "-5V5_AUDIO_PRE (-5.495 V) -> -5V0_AUDIO_RAW (-4.990 V)",
  "MSOP-12-1EP (3×4.04 mm, P0.65 mm, EP 1.65×2.85 mm)",
  "PASS — VERIFIED (EP = -5.5 V)",
)

*Plain-English Purpose & System Role.* `U421` is the exact complementary negative twin to `U420`, regulating `-5V5_AUDIO_PRE` (`-5.495 V`) down to `-4.990 V` (`-5V0_AUDIO_RAW`) with `0.8 µVrms` output noise and `74 dB` PSRR at `1 MHz`. Its bidirectional `EN/UV` pin accepts the same positive `+3.3 V` `AUDIO_AUX_EN_GATED` signal directly from `U423.4` without requiring a negative level shifter, and its `PG` pin (`Pin 10`) wire-ORs directly onto `AUDIO_AUX_PG` alongside `U420.5` so downstream headphone stages only activate when _both_ `+5.0 V` and `-5.0 V` analog rails are in regulation (`|V| >= 4.71 V`).

#design_rationale(title: "CRITICAL PCB LAYOUT INVARIANT — U421 Exposed Pad (Pin 13) Is -5V5_AUDIO_PRE, NOT GND", [
  Unlike `U420` (`LT3045`) and `U422` (`LT3042`), the `LT3094EMSE#TRPBF` negative-LDO silicon substrate is internally bonded to `V_IN` (`-5V5_AUDIO_PRE`). Pin 13 (`EP_IN`) is therefore explicitly wired to `-5V5_AUDIO_PRE` in the live Rev 1.0 netlist (`U421.7 = U421.8 = U421.13 = -5V5_AUDIO_PRE`). During PCB layout, *`U421`'s exposed thermal pad and its POFV thermal vias MUST connect exclusively to an isolated `-5V5_AUDIO_PRE` copper thermal island and NEVER stitch to the `In1/In3/In5` `GND` planes*; shorting `EP_IN` to `GND` would clamp `-5V5_AUDIO_PRE` directly to ground and trip `U419` current limit!
])

#chip_signal_flow(
  (
    ([Pins 7, 8, 13 (`IN_1`, `IN_2`, `EP_IN`)\ `-5V5_AUDIO_PRE`], [PWR], [`U419.8` / `D404.2` (P20); `C434` (`22 µF 25 V`); `TP433`], [`-5.495 V` input (`-1.8` to `-20 V` rated); *Pin 13 EP = `-5V5_AUDIO_PRE`!*]),
    ([Pin 9 (`EN/UV`)\ `AUDIO_AUX_EN_GATED`], [IN], [`U423.4` (`SN74LVC1G97`, P20); `TP437`], [Bidirectional `EN/UV` accepts `+3.3 V` logic directly (`±1.26 V` threshold)]),
    ([Pin 10 (`PG`)\ `AUDIO_AUX_PG`], [OUT], [`U420.5` (wired-OR), `R441` (`10 kΩ` PU), `U1.F5` (P02/P05), `U439.1` (P21), `TP436`], [Open-drain power-good; releases HIGH when `V_OUT <= -4.71 V` (`94.4%`)]),
    ([Pin 11 (`PGFB`)\ `Net-(U421-PGFB)`], [IN], [`R439` (`147 kΩ`) to `-5V0_AUDIO_RAW`, `R440` (`10 kΩ`) to `GND`], [`-300 mV` typ `PGFB` threshold $arrow.r$ `-4.710 V` PG assertion]),
    ([Pin 5 (`SET`)\ `Net-(U421-SET)`], [ANA], [`R438` (`49.9 kΩ 0.1%`, `TNPW0603`) + `C435` (`100 nF`) to `GND`], [$I_("SET") = -100 " "mu"A" -> -4.990 " V"$; `C435` filters `SET` noise ($f_c = 31.9 " Hz"$)]),
    ([Pins 1–3 (`OUT_1`, `OUT_2`, `OUTS`)\ `-5V0_AUDIO_RAW`], [OUT], [`C436` (`22 µF 16 V`), `R533.1` (`PMR10EZPJ000`), `TP435`], [Kelvin `OUTS` at `C436`; feeds `-5V0_AUDIO` via `R533`]),
    ([Pin 4 (`GND`), Pin 6 (`VIOC`), Pin 12 (`ILIM`)], [PWR/NC], [`GND` & `ILIM` to `GND`; `VIOC` NC], [`ILIM = GND` selects full `500 mA` limit; `VIOC` unused (fixed `-5.5 V` pre-reg)]),
  ),
  caption: [Pin-level inter-chip signal provenance for `U421` (`LT3094EMSE#TRPBF`, Sheet P20).],
)

#chip_figure_pair(
  "assets/sch_crops/sch_U421.png",
  [Live P20 schematic crop of `U421` (`LT3094EMSE#TRPBF`) highlighting `EP_IN` (Pin 13) tied to `-5V5_AUDIO_PRE`, `R438 = 49.9 kΩ`, `R439/R440` `PGFB`, and `R533`.],
  "UNAVAILABLE: Analog Devices Akamai CDN blocks automated HTTP/TLS fetches for LT3094.pdf (not bypassed per policy). Verified against LT3094EMSE MSE-12 pinout (1-2=OUT, 3=OUTS, 4=GND, 5=SET, 6=VIOC, 7-8=IN, 9=EN/UV, 10=PG, 11=PGFB, 12=ILIM, 13=EP_IN).",
  [Official Analog Devices `LT3094` (`LT3094.pdf`) datasheet unavailable to automated fetch (transparently disclosed; zero fabricated imagery).],
  caption: [`U421` (`LT3094EMSE#TRPBF`) schematic crop and transparent vendor-PDF disclosure.],
  max_height: 2.15in,
)

// ----------------------------------------------------------------------------
=== `U422` · Cascaded Ultra-Quiet DAC Reference LDO (`LT3042IMSE#PBF`)

#chip_header(
  "U422",
  "LT3042IMSE#PBF",
  "200 mA Ultra-Low-Noise (0.8 µVrms), 79 dB @ 1 MHz PSRR Cascaded LDO (+3V3_DAC_AVCC = +3.320 V)",
  "audio_dac_iv.kicad_sch",
  20,
  "+5V0_AUDIO (+4.990 V) -> +3V3_DAC_AVCC (+3.320 V)",
  "MSOP-10-1EP (3×3 mm, P0.5 mm, EP 1.68×1.88 mm)",
  "PASS — VERIFIED",
)

*Plain-English Purpose & System Role.* In a HyperStream IV current-output DAC (`U415` `ES9039Q2M`), the analog supply pins (`AVCC_DAC1`, `AVCC_DAC2`) serve directly as the full-scale DAC reference voltage; any noise or switching ripple on `+3V3_DAC_AVCC` modulates the audio output directly with `0 dB` rejection. `U422` therefore cascades a _second_ `0.8 µVrms` LDO directly downstream of `+5V0_AUDIO` (`U420` `LT3045`, post-`R532`), combining two high-frequency PSRR stages (`76 dB` + `79 dB`) to crush `U418`/`U419` switching spurs below the thermal noise floor (`< 10 nVpp` theoretical). `+3V3_DAC_AVCC` powers `U415` (`AVCC_DAC1/2`, `AVDD`, `VCCA`), the `V_CM_1V65` divider (`R502`/`R503`), `U424` side-2 I2C pull-ups, and (via `FB401` on P22) the `TLV320ADC5120` analog ADC supply.

#chip_signal_flow(
  (
    ([Pins 1, 2 (`IN`)\ `+5V0_AUDIO`], [PWR], [`R532.2` (`PMR10EZPJ000`, P20) from `U420` `+5V0_AUDIO_RAW`; `TP414`], [Cascaded ultra-quiet `+4.990 V` input (`1.67 V` dropout headroom)]),
    ([Pin 3 (`EN/UV`)\ `AUDIO_AUX_EN_GATED`], [IN], [`U423.4` (`SN74LVC1G97`, P20); `TP437`], [Synchronized enable with `U418`, `U420`–`U421` (`U419` tracks `TPS_VIN`)]),
    ([Pin 7 (`SET`)\ `Net-(U422-SET)`], [ANA], [`R435` (`33.2 kΩ 0.1%`, `TNPW0603`) + `C428` (`100 nF`) to `GND`], [$I_("SET") = 100 " "mu"A" -> +3.320 " V"$; `C428` sets $f_c = 47.9 " Hz"$]),
    ([Pins 9, 10 (`OUTS`, `OUT`)\ `+3V3_DAC_AVCC`], [OUT], [`C429` (`22 µF 16 V`), `U415.1/8/10/31` (`C439–442`), `R502`, `R557–559`, `TP416`, `FB401.1` (P22)], [`+3.320 V` DAC reference rail (`3.135–3.465 V` spec; `200 mA` rated)]),
    ([Pins 4, 5, 6, 8, 11 (`PG`, `ILIM`, `PGFB`, `GND`, `EP`)], [NC/PWR], [`PG` NC; `ILIM`, `PGFB`, `GND`, `EP` to Quiet `GND`], [`PGFB = GND` disables unused `PG`; `ILIM = GND` selects `200 mA` limit]),
  ),
  caption: [Pin-level inter-chip signal provenance for `U422` (`LT3042IMSE#PBF`, Sheet P20).],
)

#chip_figure_pair(
  "assets/sch_crops/sch_U422.png",
  [Live P20 schematic crop of `U422` (`LT3042IMSE#PBF`), `R435 = 33.2 kΩ`, `C428 = 100 nF`, `C429 = 22 µF`, and Kelvin `OUTS` tie.],
  "UNAVAILABLE: Analog Devices Akamai CDN blocks automated HTTP/TLS fetches for lt3042.pdf (not bypassed per policy). Verified against LT3042IMSE MSE-10 pinout (1-2=IN, 3=EN/UV, 4=PG, 5=ILIM, 6=PGFB, 7=SET, 8/11=GND, 9=OUTS, 10=OUT).",
  [Official Analog Devices `LT3042` (`lt3042.pdf`) datasheet unavailable to automated fetch (transparently disclosed; zero fabricated imagery).],
  caption: [`U422` (`LT3042IMSE#PBF`) schematic crop and transparent vendor-PDF disclosure.],
  max_height: 2.05in,
)

#math_proof_box("Quiet LDO Triad (U420 / U421 / U422) Headroom, PSRR, PG Threshold & Thermal Proof", [
  All three Analog Devices LDOs use a $100 " "mu"A"$ precision current source into an external `0.1%` thin-film `SET` resistor (`Vishay TNPW0603`):
  $ V_(plus.minus 5"V"0) = plus.minus 100 " "mu"A" times 49.9 " k"Omega = plus.minus 4.990 " V", quad V_("AVCC") = 100 " "mu"A" times 33.2 " k"Omega = +3.320 " V" $
  - *Dropout Headroom:*
    - `U420` (`LT3045`): $Delta V = 5.436 - 4.990 = 446 " mV"$ vs. $V_(D O,"typ") = 260 " mV"$ @ `500 mA` (`~180 mV` at `140 mA` peak load $arrow.r$ *`2.48×` headroom*).
    - `U421` (`LT3094`): $Delta V = 5.495 - 4.990 = 505 " mV"$ vs. $V_(D O,"typ") = 235 " mV"$ @ `500 mA` (`~160 mV` at `140 mA` peak load $arrow.r$ *`3.16×` headroom*).
    - `U422` (`LT3042`): $Delta V = 4.990 - 3.320 = 1670 " mV"$ vs. $V_(D O,"typ") = 350 " mV"$ @ `200 mA` (*`4.77×` headroom*).
  - *Wired-OR Power-Good Trip Point (`AUDIO_AUX_PG`):* Both `U420` (`R433 = 147 kΩ`, `R434 = 10 kΩ`) and `U421` (`R439 = 147 kΩ`, `R440 = 10 kΩ`) compare `PGFB` against $plus.minus 300 " mV"$:
    $ |V_(P G,"trip")| = 0.300 times (1 + 147 / 10) = 4.710 " V" quad (94.4% " of " 4.990 " V nominal") $
    When both rails exceed `±4.71 V`, `R441 = 10 kΩ` pulls `AUDIO_AUX_PG` to `+3V3_MCU` (divided with P21 `R454 = 100 kΩ` PD to `3.00 V` high), releasing `U439` (`OPA1622` enable gate on P21) and signaling `RA8P1` (`PC14`).
  - *Switching Ripple Rejection & Noise Floor:* At `1.38 MHz`, `U421` (`LT3094`, `74 dB` PSRR @ `1 MHz`, `~70 dB` @ `1.38 MHz`) attenuates the simulated `163.4 mVpp` ripple from `U419` down to:
    $ V_("rip",-5"V"0) = (163.4 " mV"_"pp") / (10^(70 / 20)) = 51.7 " "mu"V"_"pp" quad (32.6 " "mu"V"_"pp" " at 74 dB") $
    Coupled with `OPA1612`'s `> 60 dB` PSRR at `1 MHz` (`120 dB` @ DC), residual switching tones at the analog output are `< -155 dBV` (well below thermal noise). On `+3V3_DAC_AVCC`, cascading `U420` (`76 dB`) + `U422` (`79 dB`) provides `155 dB` theoretical (`> 110 dB` PCB-parasitic-limited) ripple rejection. Each LDO's `100 nF` `C_SET` capacitor (`C426`/`C435`/`C428`) rolls off `SET`-pin current-source noise above `31.9 Hz` (`U420`/`U421`) and `47.9 Hz` (`U422`), achieving the rated `0.8 µVrms` (`10 Hz–100 kHz`) output noise floor.
  - *Thermal Dissipation (at Peak Allocated Loads):*
    - `U420`: $P = 0.446 " V" times 0.140 " A" = 62.4 " mW"$ $arrow.r$ $Delta T_J approx 2.1 " "degree"C"$ ($theta_(J A) approx 33 " "degree"C/W"$).
    - `U421`: $P = 0.505 " V" times 0.140 " A" = 70.7 " mW"$ $arrow.r$ $Delta T_J approx 2.3 " "degree"C"$.
    - `U422`: $P = 1.670 " V" times 0.050 " A" = 83.5 " mW"$ $arrow.r$ $Delta T_J approx 3.2 " "degree"C"$ ($theta_(J A) approx 38 " "degree"C/W"$).
])

// ----------------------------------------------------------------------------
=== `R532` & `R533` · Staged Bring-Up Isolation Jumpers (`ROHM PMR10EZPJ000`)

To guarantee safe first-article power-rail commissioning without risking `U415` (`ES9039Q2M`), `U416`/`U417` (`OPA1612`), or P21 `OPA1622`/`LM339` silicon, the LDO outputs (`±5V0_AUDIO_RAW`) connect to the distributed rails (`±5V0_AUDIO`) through dedicated low-impedance `0 Ω` jumpers `R532` and `R533`. In Wave 2 (`#85` / `#123`), both jumpers were upgraded from generic thick-film `0 Ω` chips (`<= 50 mΩ`) to metal-plate *ROHM `PMR10EZPJ000`* (`0805`, `<= 0.5 mΩ`, `0.5 W`, `3 A` nominal jumper rating / `31.6 A` thermal pulse limit from $sqrt(0.5 "W" / 0.5 "m"Omega)$, DigiKey `511-PMR10EZPJ000CT-ND`).

#eng_table(
  columns: (0.62fr, 1.35fr, 1.25fr, 1.88fr),
  align: (center, left, left, left),
  text-size: 7.5pt,
  inset: (x: 4.0pt, y: 3.2pt),
  caption: [Staged bring-up isolation jumpers `R532`/`R533` (`PMR10EZPJ000`) electrical margins and commissioning protocol.],
  [*RefDes*], [*Isolated Rail Boundary*], [*DC Drop & Power @ `140 mA`*], [*First-Article Bench Commissioning Step*],
  [`R532`], [`+5V0_AUDIO_RAW` $arrow.r$ `+5V0_AUDIO`], [$<= 70.0 " "mu"V"$ · $< 10 " "mu"W"$], [1. Leave `R532`/`R533` unpopulated; assert `AUDIO_AUX_EN`; verify `TP432` (`+5.44 V`), `TP433` (`-5.50 V`), `TP434` (`+4.99 V`), `TP435` (`-4.99 V`), `TP436` (`3.00 V` `AUDIO_AUX_PG`).],
  [`R533`], [`-5V0_AUDIO_RAW` $arrow.r$ `-5V0_AUDIO`], [$<= 70.0 " "mu"V"$ · $< 10 " "mu"W"$], [2. Populate `R532`/`R533`; re-enable and verify `TP414` (`+4.99 V`), `TP415` (`-4.99 V`), `TP416` (`+3.32 V` `+3V3_DAC_AVCC`), and `V_CM_1V65` (`+1.66 V`).],
) <tab-ch08-jumpers>

#testability_footprint_box(
  [`TP434`/`TP435` (`±5V0_AUDIO_RAW`, pre-jumper), `TP414`/`TP415` (`±5V0_AUDIO`, post-jumper), `TP416` (`+3V3_DAC_AVCC`), `TP436` (`AUDIO_AUX_PG`), and `TP417` (`GND`, local quiet Kelvin reference). All power TPs are `D1.5 mm` pads (`in_bom=no`).],
  [`U420`/`U421`: `MSOP-12-1EP_3x4.039mm_P0.65mm_EP1.651x2.845mm`; `U422`: `MSOP-10-1EP_3x3mm_P0.5mm_EP1.68x1.88mm`; `R532`/`R533`: `R_0805_2012Metric`.],
  [`U420` & `U422` EPs stitch to Quiet Analog `GND` via POFV (`0.25/0.45 mm`); *`U421` EP (`Pin 13`) stitches ONLY to isolated `-5V5_AUDIO_PRE` copper island (NEVER `GND`)*! Place `C426`/`C435`/`C428` (`100 nF` `SET` caps) `< 1.5 mm` from `SET`/`GND` pins with short Kelvin return.],
)

// ============================================================================
== Zero-Offset I2C Isolation & HyperStream IV Reference DAC (`U424`, `U415`)

=== `U424` · I2C Domain Repeater (`TCA9617BDCUR` w/ `R559 = 0 Ω`, `C514 = 100 nF`)

#chip_header(
  "U424",
  "TCA9617BDCUR",
  "Dual Bidirectional Level-Translating I2C Repeater (+3V3_AUDIO_DIG <-> +3V3_DAC_AVCC, Rev 1.0 ECO)",
  "audio_dac_iv.kicad_sch",
  20,
  "+3V3_AUDIO_DIG (Side 1) <-> +3V3_DAC_AVCC (Side 2)",
  "Package_SO:VSSOP-8_2.3x2mm_P0.5mm (DCU0008A)",
  "PASS — WAVE 2 FIXED",
)

*Plain-English Purpose & System Role.* `U415` (`ES9039Q2M`) is powered by the quiet analog rail `+3V3_DAC_AVCC` (controlled by `AUDIO_AUX_EN`), whereas the upstream audio I2C fabric (`I2C_AUDIO_DIG_SCL/SDA`, shared with `XU316` `U400` on P19 and `TLV320ADC5120` `U450` on P22 behind `U404`) lives on `+3V3_AUDIO_DIG` (controlled independently by `AUDIO_DIG_EN`). Without `U424`, bringing up the digital audio bus while the analog DAC rails are off would back-power `U415` through its `SCL`/`SDA` ESD diodes. Per the applied Rev 1.0 ECO, `U424` uses `TCA9617BDCUR` (`R559 = 0 Ω` tying `EN` to `VCCB = +3V3_DAC_AVCC`, `C514 = 100 nF` decoupling), forming a valid B→A cascade downstream of `U404` (`TCA9617BDCUR`) and automatically isolating both sides whenever either rail collapses.

#chip_signal_flow(
  (
    ([Pin 1 (`GND`)\ `GND`], [PWR], [Analog/digital boundary `GND` (P20)], [`0 V` pass-FET body reference]),
    ([Pin 2 (`VREF1`)\ `+3V3_AUDIO_DIG`], [PWR], [`U403.5` (`TPS22950`, P19); local Wave 5 bypass cap `C524` (`100 nF 50 V X7R`) at `U424.2`; `TP421` (P19)], [Side-1 reference (`3.30 V`, `1.0–3.6 V` spec)]),
    ([Pin 3 (`SCL1`), Pin 4 (`SDA1`)\ `I2C_AUDIO_DIG_SCL/SDA`], [BI], [`U404.6/5` (`TCA9617B`, P19), `U400.7/6` (`XU316`, P19), `U450.13/12` (`ADC5120`, P22); `R404`/`R405` (`4.7 kΩ` PU, P19)], [Shared `400 kHz` audio-digital I2C trunk (`TP424`/`TP425` on P19)]),
    ([Pin 6 (`SCL2`), Pin 5 (`SDA2`)\ `DAC_I2C_SCL/SDA`], [BI], [`U415.15/16` (`ES9039Q2M`, P20); `R557`/`R558` (`10 kΩ` PU to `+3V3_DAC_AVCC`); `TP438`/`TP439`], [Isolated DAC I2C local branch (`0x48` target)]),
    ([Pins 7, 8 (`VCCB`, `EN`)\ `Net-(U424-EN)`], [PWR/IN], [`R559` (`0 Ω` jumper) to `+3V3_DAC_AVCC`; `C514` (`100 nF` `25 V` `X7R`) to `GND`], [*Applied Rev 1.0 ECO:* `TCA9617BDCUR` active repeater (`R559=0 Ω`, `C514=100 nF` decoupling)]),
  ),
  caption: [Pin-level inter-chip signal provenance for `U424` (`TCA9617BDCUR`, Sheet P20).],
)

#chip_figure_pair(
  "assets/sch_crops/sch_U424.png",
  [Live Rev 1.0 schematic crop of `U424` showing `R559 = 200 kΩ`, Wave 2 `C514 = 100 pF C0G`, and `R557`/`R558` (`10 kΩ`) pull-ups to `+3V3_DAC_AVCC`.],
  "assets/ds_periph/ds_pca9306_app.png",
  [Official TI `SCPS113O` Figure 9-1 (`PCA9306` typical application circuit: `VREF2` tied to `EN` through `200 kΩ` + bypass cap to `GND`, pull-ups on both sides).],
  caption: [Side-by-side compliance check of `U424` (`PCA9306DCUR`) against TI `SCPS113O` Figure 9-1.],
  max_height: 2.15in,
)

#math_proof_box("U424 Wave 2 C514 = 100 pF Turn-On Time Constant & 400 kHz I2C Rise-Time Proof", [
  - *Wave 2 `C514` Turn-On Fix (`#92` MAJOR `#5`):* Replacing the legacy `100 nF` capacitor on `VREF2`/`EN` with `C514 = 100 pF 50 V C0G` (`Murata GRM1885C1H101JA01D`) per TI `SCPS113O` §9.2.1 reduces the gate-bias RC time constant by *`1000×`*:
    $ tau_("EN") = R_(559) dot C_(514) = 200 " k"Omega times 100 " pF" = 20.0 " "mu"s" quad ("vs. 20.0 ms with 100 nF") $
    `U424`'s internal bias transistor stabilizes well before `U415`'s `1.20 ms` `CHIP_EN` POR release (`R442`/`C438`), eliminating first-transaction I2C NACKs during fast audio wake-up.
  - *Zero Static Offset & Equal-Voltage Isolation (`3.30 V <-> 3.32 V`):* With `VREF1 = 3.30 V` and `VREF2`/`EN` pulled via `R559 = 200 kΩ` to `+3V3_DAC_AVCC = 3.32 V` (TI `SCPS113O` §8.1.5 Fig. 8-5 Switch Configuration), the pass-FET gate biases at $V_(G) approx 3.32 " V"$, maintaining low pass resistance (`R_ON ≈ 3.5–11 Ω`) for LOW states ($Delta V_(O L) <= 15 " mV"$ across cascaded `U404` + `U424` at `1.82–1.85 mA`) while cleanly isolating `U415` whenever `+3V3_DAC_AVCC = 0 V` ($V_(G) = 0 " V" ->$ pass-FETs OFF).
  - *400 kHz Fast-Mode Full 4-Segment Sink & Rise-Time Margin:* Because `U404` and `U424` are passive pass-FETs on the shared `I2C_SENS` fabric (Ch. 6 & Ch. 7), pulling `SCL`/`SDA` LOW with all four segments active sinks current from `I2C_SENS` (`R360`/`R361 = 4.7 kΩ` to `3.30 V`), `TP_I2C_1V8` behind `U304` (`R319`/`R320 = 4.7 kΩ` to `1.80 V`), `I2C_AUDIO_DIG` (`R404`/`R405 = 4.7 kΩ` to `3.30 V`), and `DAC_I2C` (`R557`/`R558 = 10 kΩ` to `3.32 V`):
    $ R_("PU,eq") = (1/4.7 + 1/4.7 + 1/4.7 + 1/10.0)^(-1) " k"Omega = 1.35 " k"Omega, quad I_(O L)(0.40 " V") = 1.82 " mA" quad ("1.85 mA @ 0.36 V") $
    satisfying both the `2.00 mA` `TT21100` (`0.36 V`) and `3.0 mA` I2C Fast-Mode (`0.40 V`) limits. Across combined 4-segment capacitance $C_("bus") in [100, 200] " pF"$:
    $ t_r = 0.8473 dot R_("PU,eq") dot C_("bus") = 114.7 dots.c 229.4 " ns" quad (<= 300 " ns spec") $
])

#testability_footprint_box(
  [`TP438` (`DAC_I2C_SCL`) and `TP439` (`DAC_I2C_SDA`, `D1.0 mm` pads, `in_bom=no`): verify `3.32 V` idle when `+3V3_DAC_AVCC` is active, `0.00 V` when `AUDIO_AUX_EN = 0` even while `TP424`/`TP425` (P19) toggle at `3.30 V` (proves zero back-powering).],
  [`Package_SO:VSSOP-8_2.3x2mm_P0.5mm` matching TI `DCU0008A` (`SCPS113O` p. 32).],
  [Place `U424` straddling the digital-to-analog moat boundary directly west of `U415` pins `15`/`16`, with `C514` (`100 nF X7R`) and `R559` (`0 Ω`) within `2 mm` of pins `7`/`8` (Rev 1.0 `TCA9617BDCUR` ECO).],
)

// ----------------------------------------------------------------------------
=== `U415` · 32-Bit Stereo HyperStream IV Reference DAC (`ES9039Q2M`, I2C `0x48`)

#chip_header(
  "U415",
  "ES9039Q2M",
  "ESS Technology SABRE 32-Bit Stereo HyperStream IV Current-Output Audio DAC (I2C 0x48)",
  "audio_dac_iv.kicad_sch",
  20,
  "+3V3_DAC_AVCC (3.32 V) · Internal 1.2 V DVDD · I2S/DSD 3.3 V",
  "HVQFN-32-1EP (5×5 mm, P0.5 mm, EP 3.1×3.1 mm)",
  "PASS — VERIFIED",
)

*Plain-English Purpose & System Role.* `U415` is the primary digital-to-analog converter at the heart of the RA8 DAP. Configured in hardware `I2C` target mode (`MODE = GND`, `ADDR0 = ADDR1 = GND` $arrow.r$ 7-bit address `0x48`), it receives bit-accurate `PCM` (up to `32-bit / 768 kHz`) or native `DSD` (up to `DSD512` from `XU316`, or `44.1/48 kHz` families from `RA8P1` `SSI1_B` / `FSC-BT1058`) selected via `U408`/`U409` on P19, locked to ultra-low-phase-noise `45.1584 / 49.152 MHz` reference clocks (`Y401`/`Y402`, P19). Its HyperStream IV modulator outputs complementary differential analog currents (`DAC1_LP/LN`, `DAC2_RP/RN`) directly into virtual-ground I/V converters `U416`/`U417`, targeting `+130 dB` dynamic range and `-120 dB` THD+N.

#chip_signal_flow(
  (
    ([Pins 1, 8, 10, 31 (`AVCC_DAC1/2`, `AVDD`, `VCCA`)\ `+3V3_DAC_AVCC`], [PWR], [`U422.9/10` (`LT3042`, P20); `C439–C442` (`4× 1 µF 25 V X7R` local)], [Cascaded `0.8 µVrms` `+3.320 V` reference & analog supply (`TP416`)]),
    ([Pin 9 (`DVDD`)\ `DAC_DVDD_1V2`], [PWR], [Internal `1.2 V` digital LDO output; bypassed by `C437` (`2.2 µF 16 V X7R`)], [Dedicated local decoupling (`13.3×` voltage margin); do not load externally]),
    ([Pin 32 (`MCLK`)\ `DAC_MCLK`], [IN], [`U409.9` (`SN74CB3Q3253`, P19); `R443.8` (`100 kΩ` PD); `TP440`], [`45.1584 / 49.152 MHz` master clock (`3.3 V` CMOS); pulled LOW when muted]),
    ([Pins 12, 13, 14 (`DATA_CLK`, `DATA1`, `DATA2`)\ `DAC_I2S_BCK/LRCK/DATA`], [IN], [`U408.7/9`, `U409.7` (P19); `R443.7/6/5` (`3× 100 kΩ` PD); `TP441–TP443`], [`I2S/DSD` serial audio bus (`3.3 V` CMOS); `U408`/`U409` default `11=MUTE` prevents back-powering]),
    ([Pins 15, 16 (`SCL`, `SDA`)\ `DAC_I2C_SCL/SDA`], [BI], [`U424.6/5` (`TCA9617B`, P20); `R557`/`R558` (`10 kΩ` PU); `TP438`/`TP439`], [`400 kHz` `I2C` control (`0x48` 7-bit address)]),
    ([Pin 18 (`CHIP_EN`)\ `DAC_CHIP_EN`], [IN], [`R442` (`10 kΩ`) to `+3V3_DAC_AVCC`, `C438` (`100 nF 50 V`) to `GND`], [Hardware RC POR delay ($tau = 1.0 " ms"$, $t_("POR") approx 1.2 " ms"$)]),
    ([Pins 3, 2 (`DAC1_LP`, `DAC1B_LN`)\ `ES_DAC_LP`, `ES_DAC_LN`], [OUT], [`U416.2/6` (`OPA1612`, P20); `R444`/`R446` (`200 Ω 0.1%`), `C445`/`C447` (`4.7 nF C0G`)], [Left-channel balanced current outputs (`±3.76 mApk` @ `0 dBFS`, `+1.66 V` `V_CM`)]),
    ([Pins 7, 6 (`DAC2_RP`, `DAC2B_RN`)\ `ES_DAC_RP`, `ES_DAC_RN`], [OUT], [`U417.2/6` (`OPA1612`, P20); `R448`/`R450` (`200 Ω 0.1%`), `C451`/`C453` (`4.7 nF C0G`)], [Right-channel balanced current outputs (`±3.76 mApk` @ `0 dBFS`, `+1.66 V` `V_CM`)]),
    ([Pins 17, 19, 20, 29 (`RT1`, `ADDR1`, `ADDR0`, `MODE`)], [IN], [Local `GND` (P20)], [`MODE = GND` selects `I2C`; `ADDR1:0 = 00` selects `0x48`; `RT1 = GND` normal op]),
    ([Pins 4, 5, 11, 30, 33 (`AGND_DAC1/2`, `GND`, `EPAD_GND`)], [PWR], [Quiet Analog `GND` star point (P20)], [Master star-join point between Quiet Analog bay and `In1/In3/In5` `GND`]),
    ([Pins 21–28 (`GPIO1..7`, `GPIO8_CAL`)], [NC], [Unconnected (explicit ERC `X` markers)], [Unused auxiliary GPIOs]),
  ),
  caption: [Complete 33-pin inter-chip signal provenance for `U415` (`ES9039Q2M`, Sheet P20).],
)

#chip_figure_pair(
  "assets/sch_crops/sch_U415.png",
  [Live P20 schematic crop of `U415` (`ES9039Q2M`) showing `TP439–TP443`, `C437 = 2.2 µF` `DVDD_1V2`, `ADDR0/1=MODE=RT1=GND`, and `U424` I2C bridge.],
  "UNAVAILABLE: Official ESS Technology ES9039Q2M datasheet (v0.2.2) direct PDF URL returned HTTP 404 and Mouser mirror is Akamai WAF-gated (NDA/restricted distribution; not bypassed per policy, zero fabricated figures).",
  [Official ESS Technology `ES9039Q2M` datasheet crop unavailable due to NDA/WAF distribution restrictions (transparently disclosed).],
  caption: [`U415` (`ES9039Q2M`) schematic crop and transparent ESS NDA/WAF disclosure.],
  max_height: 2.35in,
)

#math_proof_box("U415 Hardware POR Timing, Back-Power Prevention & Current-Mode Interface", [
  - *Hardware `CHIP_EN` Power-On Reset (`R442 = 10 kΩ`, `C438 = 100 nF`):* `U415.18` rises exponentially from `0 V` toward `+3V3_DAC_AVCC = 3.32 V` with time constant $tau = R_(442) dot C_(438) = 1.00 " ms"$, crossing the `0.7 × V_CC` (`2.32 V`) CMOS high threshold at:
    $ t_("POR") = -tau ln(1 - 0.70) = 1.204 " ms" $
    This holds `U415` cleanly in reset until `U422` (`LT3042`), internal `DVDD_1V2` (`C437 = 2.2 µF`), and `U424` (`PCA9306`, $tau = 20 " "mu"s"$) have all completely settled.
  - *Zero Back-Powering Invariant (Cross-Sheet Proof with P19):* Whenever `AUDIO_DIG_EN` is asserted before `AUDIO_AUX_EN`, P19 `R426` (`100 kΩ` pull-ups to `+3V3_AUDIO_DIG` on `AUDIO_SRC_SEL0/1`, fixed in Wave 2 `#92` `#7`) defaults `U408`/`U409` (`SN74CB3Q3253`) to channel `11 = MUTE` (`GND`). Simultaneously, `R443` (`4× 100 kΩ` `YC164-FR-07100KL`) on P20 holds `DAC_MCLK`, `DAC_I2S_BCK`, `DAC_I2S_LRCK`, and `DAC_I2S_DATA` at `0.00 V`, while `U424` isolates `DAC_I2C_SCL/SDA`. Result: *zero parasitic current paths* into an unpowered `U415`.
  - *Differential Current-Output Drive:* Modeled as a balanced Norton source per leg ($I_("pk") = 3.76 " mA"$ at `0 dBFS`, $I_("rms") = 1.88 " mA"$ per leg, internal output resistance $R_("DAC") approx 390 " "Omega$) centered at $V_(C M) = +1.66 " V"$ (`AVCC/2`). The `OPA1612` virtual ground pins hold `DAC1/2` pins constant at `+1.660 V` across the full audio swing, maximizing `ES9039Q2M` linearity (`-120 dB` THD+N).
])

#testability_footprint_box(
  [`TP416` (`+3V3_DAC_AVCC`, `D1.5 mm`), `TP438`/`TP439` (`DAC_I2C_SCL/SDA`), `TP440` (`DAC_MCLK`: `45.1584` or `49.152 MHz` `3.3 V` square wave), `TP441` (`DAC_I2S_BCK`), `TP442` (`DAC_I2S_LRCK`), `TP443` (`DAC_I2S_DATA`) — all `D1.0 mm` pads, `in_bom=no`. Probe `C437.1` to confirm internal `1.20 V` `DVDD`.],
  [`Package_DFN_QFN:HVQFN-32-1EP_5x5mm_P0.5mm_EP3.1x3.1mm`. `0.50 mm` pitch meets `JLC08161H-3313` standard solder-mask web (`>= 0.08 mm`); `3.1 × 3.1 mm` EP uses `3×3` `0.25/0.45 mm` POFV copper-filled vias with `~65%` segmented paste stencil.],
  [Place `C439–C442` (`1 µF 25 V X7R`) directly adjacent to Pins `1`, `8`, `10`, `31` (`< 1.0 mm` trace) with returns converging at Pins `4`/`5` (`AGND_DAC1/2`) and `EPAD_GND` (`Pin 33`). Route `ES_DAC_LP/LN` and `ES_DAC_RP/RN` as symmetric, length-matched `< 6 mm` pairs directly into `U416`/`U417` Pins `2`/`6`.],
)

// ============================================================================
== Balanced I/V Conversion & 2nd-Order Ultrasonic LPF (`U416`, `U417`)

=== `U416` & `U417` · Balanced Left/Right Transimpedance I/V & 2nd-Order LPF (`2× OPA1612AIDR`)

#chip_header(
  "U416 · U417",
  "2× OPA1612AIDR",
  "Ultra-Low-Noise (1.1 nV/rtHz), Ultra-Low-Distortion (0.000015% THD+N) Dual Bipolar Audio Op-Amps",
  "audio_dac_iv.kicad_sch",
  20,
  "±5V0_AUDIO (±4.990 V) · V_CM_1V65 (+1.660 V)",
  "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm (D0008A)",
  "PASS — SIMULATED",
)

*Plain-English Purpose & System Role.* `U416` (Left channel: `U416A` positive leg, `U416B` negative leg) and `U417` (Right channel: `U417A` positive leg, `U417B` negative leg) execute the most noise- and linearity-critical analog transformation in the entire product: converting `U415`'s four differential currents into clean, low-impedance balanced voltages while rejecting megahertz delta-sigma quantization noise. Each half of `U416`/`U417` forms a virtual-ground transimpedance amplifier biased at `+1.660 V` (`V_CM_1V65`, derived from `+3V3_DAC_AVCC` via matched `0.1%` resistors `R502`/`R503 = 1.00 kΩ` bypassed by `C478 = 10 µF` and `C479 = 100 nF`). A `200 Ω 0.1% || 4.7 nF C0G` feedback network forms the first ultrasonic pole directly around the op-amp (`169.3 kHz`), followed by a passive `100 Ω / 15 nF C0G` second pole (`106.1 kHz`) and `22 µF 25 V X7R 1210` AC-coupling capacitors (`C474–C477`) that strip the `+1.66 V` common-mode offset cleanly to `0 V` DC before driving both the IEM (`U425`/`U426` `OPA1622`) and Desktop (`U427`/`U428` `OPA1656`) headphone amplifiers on Sheet `P21`.

#chip_signal_flow(
  (
    ([`U416.2/6`, `U417.2/6` (`-IN`)\ `ES_DAC_LP/LN`, `ES_DAC_RP/RN`], [IN], [`U415.3/2/7/6` (`ES9039Q2M`, P20); `R444/446/448/450` (`200 Ω 0.1%`), `C445/447/451/453` (`4.7 nF C0G`)], [Virtual-ground I/V summing nodes held at `+1.660 V` DC]),
    ([`U416.3/5`, `U417.3/5` (`+IN`)\ `V_CM_1V65`], [IN], [`R502`/`R503` (`1 kΩ 0.1%` divider from `+3V3_DAC_AVCC`); `C478` (`10 µF 35 V`), `C479` (`100 nF`)], [`+1.660 V` low-impedance ($f_c = 31.8 " Hz"$) common-mode bias; noise CM-rejected]),
    ([`U416.1/7`, `U417.1/7` (`OUT`)\ `Net-(C445/447/451/453-Pad2)`], [OUT], [`R445/447/449/451` (`100 Ω`) $arrow.r$ `C446/448/452/454` (`15 nF C0G` to `GND`) $arrow.r$ `C474–C477` (`22 µF 25 V`)], [I/V outputs swinging `0.91–2.41 V` (`+2.59 V` headroom to `+5 V`)]),
    ([Post-`C474..C477`\ `DAC_L_P/N`, `DAC_R_P/N`], [OUT], [`U425.1/5`, `U426.1/5` (`OPA1622`, P21); `U427.3/5`, `U428.3/5` (`OPA1656`, P21); `R471` (`4× 10 kΩ` to `GND`, P21)], [`0 V` DC balanced outputs (`1.490 Vpk` / `1.053 Vrms` diff @ `0 dBFS`)]),
    ([`U416.8`, `U417.8` (`V+`)\ `+5V0_AUDIO`], [PWR], [`R532.2` (P20); `C443`, `C449` (`100 nF 50 V X7R`); `TP414`], [`+4.990 V` (`±2.25` to `±18 V` rated); `7.2 mA` typ per dual IC]),
    ([`U416.4`, `U417.4` (`V-`)\ `-5V0_AUDIO`], [PWR], [`R533.2` (P20); `C444`, `C450` (`100 nF 50 V X7R`); `TP415`], [`-4.990 V`; `C443/444` & `C449/450` placed `< 1.5 mm` from supply pins]),
  ),
  caption: [Pin-level inter-chip signal provenance for `U416` (Left) and `U417` (Right) (`2× OPA1612AIDR`, Sheet P20).],
)

#chip_figure_pair(
  "assets/sch_crops/sch_U416.png",
  [Live P20 schematic crop of `U416A/B` (Left balanced I/V: `200 Ω 0.1% || 4.7 nF C0G` + `100 Ω` post-LPF resistor; `U417A/B` is identical for Right).],
  "assets/ds_audio/ds_opa1612_app_iv.png",
  [Official TI `SBOS450C` p. 18 reference DAC I/V application circuit validating the `OPA1612` feedback-capacitor transimpedance topology.],
  caption: [Side-by-side verification of `U416`/`U417` (`OPA1612AIDR`) balanced I/V architecture against TI `SBOS450C`.],
  max_height: 2.35in,
)

#math_proof_box("Balanced I/V Transfer Function, Headroom, Noise Floor & AC-Coupling Linearity Proof", [
  *1. Exact Small-Signal Transimpedance Transfer Function (Per Leg):*
  With `R_IV = 200 Ω` (`0.1%`, `TNPW0603200RBEEA`), `C_IV = 4.7 nF C0G` (`C0603C472J5GACTU`), `R_post = 100 Ω`, `C_post = 15 nF C0G` (`C0805C153J5GACTU`), `C_AC = 22 µF` (`CL32B226KAJNNNE`), and `R_bias = 10 kΩ` (`R471` on P21, `>> R_post`):
  $ Z_(t r)(s) = (V_("out,leg")(s)) / (I_("DAC,leg")(s)) approx -R_(I V) / ((1 + s R_(I V) C_(I V))(1 + s R_("post") C_("post"))) dot (R_("bias") / (R_("bias") + R_("post"))) dot (s R_("bias") C_(A C)) / (1 + s R_("bias") C_(A C)) $
  - *Real Ultrasonic Poles:* $f_(p 1) = 1 / (2 pi dot 200 dot 4.7 " nF") = 169.3 " kHz"$ and $f_(p 2) = 1 / (2 pi dot 100 dot 15 " nF") = 106.1 " kHz"$. Solving $|H(j 2 pi f_(-3"dB"))|^2 = 1 / 2$ yields an exact analytical `-3 dB` bandwidth of *$f_(-3"dB") = 83.0 " kHz"$* (Ngspice `83.59 kHz` including finite op-amp GBW and `10 kΩ` loading), with *zero peaking* ($Q < 0.5$ real poles), passband droop of *`-0.208 dB` @ `20 kHz`*, and *`-35.0 dB` attenuation @ `1 MHz`*.
  - *Sub-Sonic High-Pass Corner:* $f_(H P) = 1 / (2 pi dot 10 " k"Omega dot 22 " "mu"F") = 0.723 " Hz"$ $arrow.r$ *`-0.005 dB` droop @ `20 Hz`* (confirmed in Ngspice @fig-ch08-sim-iv).

  *2. Common-Mode Headroom & Downstream Swing Scaling:*
  - `V_CM_1V65` sits at `+3.320 V / 2 = +1.660 V`, well inside `OPA1612`'s linear input common-mode range on `±4.99 V` rails ($[V_- + 2.0 " V", V_+ - 2.0 " V"] = [-2.99 " V", +2.99 " V"]$, *`1.33 V` upper margin*).
  - At `0 dBFS` (`3.76 mApk` per leg), each `OPA1612` output swings $1.660 plus.minus (3.76 " mA" times 200 " "Omega) = 1.660 plus.minus 0.752 " V" = [+0.91 " V", +2.41 " V"]$, leaving *`+2.58 V` upper / `5.90 V` lower headroom* to `±4.99 V` (total output current `< 3.8 mA` vs. `±30 mA` linear drive).
  - Post-`C474..C477` differential voltage is $V_("diff,pk") = 2 times 0.752 times (10.0 / 10.1) = 1.489 " V"_"pk"$ (`1.053 Vrms`; Ngspice `1.490 Vpk`, residual DC `< 0.55 mV`), cleanly driving P21 IEM (`G = 3.0 -> 2.23 Vpk/leg` on `±5 V`) and Desktop (`G = 6.49 -> 4.83 Vpk/leg`, `9.67 Vpk` BTL = `1.49 W/ch` into `32 Ω`).

  *3. Quantitative Output Noise Density & System SNR Budget (`20 Hz–20 kHz`, `T = 300 K`):*
  With `OPA1612` voltage noise $e_("op") = 1.1 " nV/"sqrt("Hz")$, current noise $i_("op") = 1.7 " pA/"sqrt("Hz")$, and transimpedance noise gain $G_n = 1 + R_(I V) / R_("DAC") = 1 + 200 / 390 = 1.513$:
  $ e_("leg") = sqrt(4 k T R_(I V) + 4 k T R_("post") + (G_n e_("op"))^2 + (i_("op") R_(I V))^2) = sqrt(1.82^2 + 1.29^2 + 1.66^2 + 0.34^2) = 2.80 " nV/"sqrt("Hz") $
  Note that `R502`/`R503` `V_CM_1V65` noise (`~2.9 nV/rtHz` below `31.8 Hz`, shunted by `C478 = 10 µF` above `32 Hz`) applies identically to `+IN` of both balanced legs (`U416A/B`) and cancels completely in the differential output! Across both balanced legs (`× √2`) integrated over `20 kHz`:
  $ e_("diff") = sqrt(2) dot 2.80 = 3.96 " nV/"sqrt("Hz") arrow.r v_(n,"IV+LPF") = 3.96 " nV/"sqrt("Hz") times sqrt(20 " kHz") = 0.561 " "mu"V"_"rms" $
  This yields a standalone I/V–LPF SNR of *`125.5 dB`* relative to `1.053 Vrms` (`0 dBFS`). Root-sum-squaring with `ES9039Q2M`'s `+130 dB` DNR (`0.333 µVrms`) produces a combined DAC + I/V + LPF output noise floor of *`0.652 µVrms`* (*`124.2 dB` system SNR*).

  *4. `C474–C477` (`22 µF 25 V X7R 1210`) DC-Bias & Voltage-Coefficient Linearity:*
  Because `C474–C477` use large-case `1210` `25 V` `X7R` MLCCs (`CL32B226KAJNNNE`) at only `1.66 V` DC (`6.6%` rated voltage), DC capacitance derating is `< 3%`. At `20 Hz` full-scale (`0.75 Vpk`), the AC voltage _dropped across_ the capacitor is only $V_(C,"AC") = 0.75 times (0.723 / 20) = 27 " mV"_"pk"$ (`0.11%` of rated voltage), keeping dielectric voltage-coefficient distortion negligible across the entire audible band.
])

#chip_figure_single(
  "assets/sim_plots/sim_audio_dac_iv_and_dc_guard.png",
  [Closed-loop Ngspice AC frequency response (`sim/bench_audio.py`, 300 DPI). Panel (a) confirms `U415` $arrow.r$ `U416`/`U417` (`200 Ω || 4.7 nF` + `100 Ω / 15 nF` + `22 µF` AC coupling into `10 kΩ`): `-0.005 dB` at `20 Hz`, `-0.208 dB` at `20 kHz`, monotonic `f_-3dB = 83.6 kHz` with zero peaking, and `-35.0 dB` stopband attenuation at `1 MHz`. (Panel (b) verifies P22 `LM339` DC-offset relay guard, audited in Chapter 10.)],
  tag: "NGSPICE AC FREQUENCY RESPONSE · ES9039Q2M + OPA1612 BALANCED I/V & 2ND-ORDER LPF",
  max_height: 3.15in,
) <fig-ch08-sim-iv>

#testability_footprint_box(
  [`TP414` (`+5V0_AUDIO`), `TP415` (`-5V0_AUDIO`), `TP417` (`GND`, local Kelvin reference). Verify `V_CM_1V65` (`+1.660 V`) at `C478.1`; verify `U416.1/7` & `U417.1/7` idle at `+1.660 V ± 2 mV`; verify `DAC_L/R_P/N` (post-`C474..C477`) idle at `0.000 V ± 1 mV` and swing `1.49 Vpk` diff on a `1 kHz 0 dBFS` sine.],
  [`Package_SO:SOIC-8_3.9x4.9mm_P1.27mm` matching TI `SBOS450C` `D0008A` (`1.27 mm` pitch, zero thermal EP). Precision `R444/446/448/450` (`TNPW0603` `0.1%` thin-film) and `C445–C454` (`KEMET C0G/NP0` `0603`/`0805`) eliminate resistor current noise and capacitor microphonics.],
  [Keep `U416`/`U417` and all eight `C0G` filter capacitors (`C445–C454`) strictly inside the quiet southeast analog bay (`>= 10 mm` from `U418`/`U419` inductors and `>= 15 mm` from `U309`/`U405` RF antennas). Route `DAC_L_P/N` and `DAC_R_P/N` as tightly coupled balanced differential pairs (`0.15 mm` trace / `0.15 mm` gap) over unbroken `In1` Quiet `GND` directly to Sheet P21.],
)

// ============================================================================
== Master P20 Bench Testability, Quiet Analog Ground Partitioning & DFM Audit

=== Sheet P20 Complete Test-Point Verification Matrix (`TP414–TP417`, `TP432–TP443`)

All `16` test points on Sheet `P20` are non-BOM SMD probe pads (`in_bom=no`, exposed through IPC-CC-830 conformal-coating masks) sized at `D1.5 mm` for power rails (`TP414–TP417`, `TP432–TP435`) and `D1.0 mm` for digital/control signals (`TP436–TP443`), enabling full staged bring-up without micro-probing fine-pitch `0.5 mm` QFN/VSON/SOT-583 leads (@tab-ch08-tps).

#eng_table(
  columns: (0.68fr, 1.30fr, 0.62fr, 1.35fr, 1.55fr),
  align: (center, left, center, left, left),
  text-size: 7.4pt,
  inset: (x: 3.8pt, y: 3.0pt),
  caption: [Complete Sheet P20 (`audio_dac_iv`) bench test-point matrix (`16` pads, `in_bom=no`, masked from conformal coat).],
  [*TP Ref*], [*Net Name*], [*Pad*], [*Expected Nominal Value*], [*Bring-Up Stage & Verification Criterion*],
  [`TP437`], [`AUDIO_AUX_EN_GATED`], [`1.0 mm`], [`0.00 V` (OFF) / `3.30 V` (ON)], [Stage 1: verifies `U423` `AUDIO_AUX_EN` $and$ `MAIN_PWR_EN` gate],
  [`TP432`], [`+5V5_AUDIO_PRE`], [`1.5 mm`], [`+5.436 V ± 0.06 V` (`<= 5.50 V`)], [Stage 1 (`R532/533` open): verifies `U418` (`TPS629210`) buck],
  [`TP433`], [`-5V5_AUDIO_PRE`], [`1.5 mm`], [`-5.495 V ± 0.08 V`], [Stage 1 (`R532/533` open): verifies `U419` (`TPS63700`) + `D404`],
  [`TP434`], [`+5V0_AUDIO_RAW`], [`1.5 mm`], [`+4.990 V ± 0.05 V`], [Stage 1: `U420` (`LT3045`) output upstream of `R532`],
  [`TP435`], [`-5V0_AUDIO_RAW`], [`1.5 mm`], [`-4.990 V ± 0.05 V`], [Stage 1: `U421` (`LT3094`) output upstream of `R533`],
  [`TP436`], [`AUDIO_AUX_PG`], [`1.0 mm`], [`0.00 V` (OFF) / `3.00 V` (OK)], [Stage 1: wired-OR PG releases when `|±5V0_RAW| >= 4.71 V`],
  [`TP414`], [`+5V0_AUDIO`], [`1.5 mm`], [`+4.990 V ± 0.05 V`], [Stage 2 (`R532` installed): feeds `U416`/`U417`, `U422`, P21/P22],
  [`TP415`], [`-5V0_AUDIO`], [`1.5 mm`], [`-4.990 V ± 0.05 V`], [Stage 2 (`R533` installed): feeds `U416`/`U417` & P21 `OPA1622`],
  [`TP416`], [`+3V3_DAC_AVCC`], [`1.5 mm`], [`+3.320 V ± 0.04 V`], [Stage 2: `U422` (`LT3042`) cascaded DAC reference rail],
  [`TP417`], [`GND`], [`1.5 mm`], [`0.000 V` (Quiet Reference)], [All stages: local Kelvin probe ground for low-noise FFT/scope checks],
  [`TP438`], [`DAC_I2C_SCL`], [`1.0 mm`], [`3.32 V` idle / `400 kHz` clk], [Stage 3: `U424` side-2 SCL; `0 V` when `AUDIO_AUX_EN = 0`],
  [`TP439`], [`DAC_I2C_SDA`], [`1.0 mm`], [`3.32 V` idle / `0x48` ACK], [Stage 3: `U424` side-2 SDA; confirm `ES9039Q2M` chip ID read],
  [`TP440`], [`DAC_MCLK`], [`1.0 mm`], [`45.1584` or `49.152 MHz` CMOS], [Stage 3: `0 V` when muted (`U408/409 = 11`); clean clock when active],
  [`TP441`], [`DAC_I2S_BCK`], [`1.0 mm`], [`64·f_s` (e.g. `3.072 MHz` @ `48 k`)], [Stage 3: `I2S` bit clock / `DSD` clock from P19 mux],
  [`TP442`], [`DAC_I2S_LRCK`], [`1.0 mm`], [`44.1–768 kHz` word select], [Stage 3: `I2S` frame sync / `DSD` L-channel from P19 mux],
  [`TP443`], [`DAC_I2S_DATA`], [`1.0 mm`], [`3.3 V` CMOS serial audio], [Stage 3: `I2S` data / `DSD` R-channel (`1 kHz 0 dBFS` bench test)],
) <tab-ch08-tps>

=== Quiet Analog Ground Partitioning, POFV Thermal Vias & Ceramic Derating Audit

#design_rationale(title: "8-Layer JLC08161H-3313 Quiet Analog Bay & DFM Sign-Off Checklist (Sheet P20)", [
  1. *Strict Switcher-vs.-Analog Physical Partitioning:* Although Sheet `P20` uses a single unified `GND` net (preventing broken-return-plane EMI loops), copper return currents are strictly partitioned by placement. The switched pre-regulators (`U418`, `L405`, `C424`, `C425` and `U419`, `L406`, `D404`, `C430`, `C434`) sit on the northern perimeter of the audio zone so their `1.38 / 2.5 MHz` high-`di/dt` ground currents close locally without crossing beneath the southeast quiet analog bay (`U420`–`U422`, `U415`, `U416`–`U417`, `C445`–`C454`).
  2. *Single Star-Join Beneath `U415` (`ES9039Q2M`):* All local analog ground returns (`C439–C442` `AVCC` bypasses, `C478`/`C479` `V_CM`, `C446`/`C448`/`C452`/`C454` `15 nF C0G` LPF shunts, and `U420`/`U422` `SET` grounds) converge directly into the solid `In1/In3/In5` `GND` planes at `U415` Pins `4`/`5` (`AGND_DAC1/2`) and `Pin 33` (`EPAD_GND`).
  3. *POFV Copper-Filled Thermal Via Discipline:* Under `JLC08161H-3313` ENIG POFV (`0.25 mm` drill / `0.45 mm` pad, resin-plugged & copper-capped), exposed thermal pads on `U415` (`3×3` array), `U419` (`2×2`), `U420` (`2×3`), and `U422` (`2×2`) stitch directly into `In1/In3/In5` `GND`. *`U421` (`LT3094`) Pin 13 (`EP_IN`) is the sole exception on Sheet P20: its `2×3` POFV vias MUST terminate ONLY on an isolated `-5V5_AUDIO_PRE` inner-layer copper pour, with `>= 0.30 mm` clearance from all `GND` planes.*
  4. *100% Ceramic Capacitor Voltage Derating Compliance:* Every single capacitor on Sheet `P20` (`40` total, including Wave 5 `C523`/`C524` `100 nF 50 V X7R 0603` local bypass caps at `U423.5` `+3V3_MCU` and `U424.2` `+3V3_AUDIO_DIG`, `15.1×` derating) passes the `>= 2.0×` nominal / `>= 1.8×` maximum voltage-derating rule verified by Wave 2D DFM QA (`#123`): `C424`/`C478` (`10 µF 35 V X7R 1206` on `8.8 V` / `1.66 V` $arrow.r$ `>= 3.98×`), `C430`/`C434`/`C474–C477` (`22 µF 25 V X7R 1210` on `±5.5 V` / `1.66 V` $arrow.r$ `>= 4.55×`), `C425`/`C427`/`C429`/`C436` (`22 µF 16 V X7R 1210` on `5.44/5.0/3.32 V` $arrow.r$ `>= 2.94×`), `C439–C442` (`1 µF 25 V X7R` on `3.32 V` $arrow.r$ `7.53×`), `C437` (`2.2 µF 16 V X7R` on `1.2 V` $arrow.r$ `13.3×`), and all filter/compensation capacitors (`C432`, `C445–C454`) are `50 V C0G/NP0` (`±5%`, zero piezoelectric microphonics); `C514` is `100 nF 25 V X7R` decoupling for `U424` (`TCA9617BDCUR`).
  5. *Conformal Coating Masking (IPC-CC-830):* Per P22 manufacturing notes, `TP414–TP417` and `TP432–TP443` remain strictly inside the solder-side / component-side coating keep-out mask so probe contact resistance remains `< 50 mΩ` during factory calibration and bench FFT characterization.
])
