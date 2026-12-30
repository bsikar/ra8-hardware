#import "template.typ": *

#chapter_header(
  7,
  "Digital Audio Front-End, Clocks, Core Supply & Bluetooth 5.3 Sink",
  sheets: "P19 (audio_digital.kicad_sch · Rev 1.1)",
  summary: [
    Complete chip-by-chip electrical, timing, isolation, and PCB-DFM verification of the Digital Audio Front-End (`P19`, `108` total schematic components including `18` active ICs/oscillators, `21` bench test points, and `1` staged bring-up jumper). This sheet bridges three independent digital audio sources—the `XMOS XU316-1024-QF60B-C24` USB-HS UAC2/DSD512 processor (`U400`), the `Feasycom FSC-BT1058` Bluetooth 5.3 lossless sink (`U405`), and the host `RA8P1` `SSI1_B` bus—through a hardware-default-muted `500 MHz` FET crossbar (`U408`/`U409`) clocked by dual `43 fs`-jitter NDK master oscillators (`Y401`/`Y402`). Every cross-domain control, reset, I2C, and UART wire is protected by true `I_off` translators (`U410–U414`) or active FM+ I2C repeater isolation (`U404`, `TCA9617BDCUR`), eliminating back-powering across `+3V3_MCU`, `+1V8_SYS`, `+3V3_AUDIO_DIG`, `+0V9_XU316`, and `BT_VBAT_IN`.
  ],
) <ch07-audio-digital>

== Subsystem Architecture, Power Islands & P19 Silicon Inventory

Sheet `P19` (`audio_digital.kicad_sch`) forms the digital front-end of the audiophile Digital Audio Player (DAP) subsystem. To allow the E-Reader domain (`+3V3_MCU`, `+1V8_SYS`) to operate for weeks with the entire audiophile chain powered down—while supporting instant switching between local microSD playback (`RA8P1 SSI1_B`), desktop USB-C DAC/Amp operation (`XU316` via `USB2513B` Port 2), and lossless wireless reception (`FSC-BT1058` LDAC/aptX Lossless)—`P19` partitions its circuitry into three independently switchable power islands:

1. *Digital Audio Logic Island (`+3V3_AUDIO_DIG`):* Switched from `+3V3_SYS` by load switch `U403` (`TPS22950CDDCR`, `1.18 A` limit, true reverse-current blocking) under `AUDIO_DIG_EN` (`U1.N13`). Powers `U400` 3.3 V I/O and USB PHY, boot flash `U401`, master oscillators `Y401`/`Y402`, clock inverter `U407`, I2S/MCLK crossbar `U408`/`U409`, `U404` high-side bias, `U414` B-side, and downstream `P22` audio ADC/LDO (`U450`/`U451`).
2. *XMOS Core Buck Island (`+0V9_XU316`):* Generated from `+3V3_SYS` by `U402` (`TPS62825DMQR`, `0.900 V`, `2.0 A`) under `XU_CORE_EN` (`U1.E16`), routed through staged bring-up jumper `R568` (`PMR10EZPJ000`) and filtered into `PLL_AVDD` via `FB400`.
3. *Bluetooth 5.3 RF Island (`BT_VBAT_IN`):* Generated from `+5V0_PERIPH` by ultra-low-noise LDO `U406` (`TPS7A2033PDBVR`, `3.30 V / 300 mA`) under `BT_PWR_EN` (`U1.D14`). Exclusively supplies `U405` (`VBAT_IN` and `VDD_IO` via `R409`), `U411` (`VCCB/OE`), `U412`/`U413` (`VCCB`), and `R565` so `BT_PWR_EN = 0` achieves complete zero-leakage `I_off` isolation.

#eng_table(
  columns: (0.48fr, 1.38fr, 1.50fr, 1.05fr, 1.25fr, 0.56fr),
  align: (center, left, left, left, left, center),
  text-size: 7.3pt,
  inset: (x: 4.0pt, y: 3.1pt),
  caption: [Complete P19 (`audio_digital.kicad_sch`) active silicon and precision timing inventory (`18` devices).],
  [*Ref*], [*MPN*], [*Functional Role*], [*Supply Domain*], [*Package / Footprint*], [*Verdict*],
  [`U400`], [`XU316-1024-QF60B-C24`], [16-core USB-HS UAC2/DSD512 bridge (`0x42`)], [`+0V9_XU316`, `+1V8_SYS`, `+3V3_AUDIO_DIG`], [`Audio:QFN_F60B-C24_XMO`], [#verdict_badge("PASS")],
  [`U401`], [`W25Q64JVSSIQ`], [64 Mbit Quad-SPI boot flash for `U400`], [`+3V3_AUDIO_DIG`], [`SOIC-8` (208-mil)], [#verdict_badge("PASS")],
  [`U402`], [`TPS62825DMQR`], [`0.900 V / 2 A` DCS-Control core buck (`C520` `C_ff`)], [`+3V3_SYS` → `+0V9_XU316`], [`Audio:TI_DMQ0006A` (`VQFN-HR-6`)], [#verdict_badge("PASS")],
  [`U403`], [`TPS22950CDDCR`], [`1.18 A` load switch w/ true RCB], [`+3V3_SYS` → `+3V3_AUDIO_DIG`], [`TSOT-23-6`], [#verdict_badge("PASS")],
  [`U404`], [`TCA9617BDCUR`], [Active FM+ I2C domain isolator (`R556=0 Ω`, `C404=100 nF`)], [`+3V3_MCU` ↔ `+3V3_AUDIO_DIG`], [`VSSOP-8` (`2.3×2.0 mm`)], [#verdict_badge("PASS")],
  [`U405`], [`FSC-BT1058`], [Qualcomm `QCC5181` BT 5.3 lossless sink], [`BT_VBAT_IN` (`3.30 V`)], [`Audio:FSC-BT1058` (`52-pin`)], [#verdict_badge("PASS")],
  [`U406`], [`TPS7A2033PDBVR`], [`3.30 V / 300 mA` `7 µVrms` BT LDO], [`+5V0_PERIPH` → `BT_VBAT_IN`], [`SOT-23-5`], [#verdict_badge("PASS")],
  [`U407`], [`SN74LVC1G04DBVR`], [Complementary MCLK oscillator selector], [`+3V3_AUDIO_DIG`], [`SOT-23-5`], [#verdict_badge("PASS")],
  [`U408`], [`SN74CB3Q3253PWR`], [4:1 I2S `BCK` / `LRCK` crossbar (`11=MUTE`)], [`+3V3_AUDIO_DIG`], [`TSSOP-16`], [#verdict_badge("PASS")],
  [`U409`], [`SN74CB3Q3253PWR`], [4:1 I2S `DATA` / `MCLK` crossbar (`11=MUTE`)], [`+3V3_AUDIO_DIG`], [`TSSOP-16`], [#verdict_badge("PASS")],
  [`U410`], [`SN74AXC1T45DBVR`], [`3.3 V -> 1.8 V` `XU_RESET_N` `I_off` shift], [`+3V3_MCU` → `+1V8_SYS`], [`SOT-23-6`], [#verdict_badge("PASS")],
  [`U411`], [`TXU0304PWR`], [4-bit (`3:1`) BT UART/RST `I_off` isolator], [`+3V3_MCU` ↔ `BT_VBAT_IN`], [`TSSOP-14`], [#verdict_badge("PASS")],
  [`U412`], [`SN74AXC1T45DBVR`], [`BT_SYS_CTRL` `I_off` isolator (`A->B`)], [`+3V3_MCU` → `BT_VBAT_IN`], [`SOT-23-6`], [#verdict_badge("PASS")],
  [`U413`], [`SN74AXC1T45DBVR`], [`BT_RTS_ISO -> BT_UART_CTS` `I_off` (`B->A`)], [`BT_VBAT_IN` → `+3V3_MCU`], [`SOT-23-6`], [#verdict_badge("PASS")],
  [`U414`], [`SN74AXC1T45DBVR`], [`XU_INT_N_DIG -> XU_INT_N` `I_off` (`B->A`)], [`+3V3_AUDIO_DIG` → `+3V3_MCU`], [`SOT-23-6`], [#verdict_badge("PASS")],
  [`Y400`], [`XRCGB24M000F3M19R0`], [`24.000 MHz` fundamental crystal (`C_L=6 pF`)], [`U400` Pierce osc.], [`SMD 2016` (`2.0×1.6 mm`)], [#verdict_badge("PASS*")],
  [`Y401`], [`NSC5083D-45.1584M`], [`45.1584 MHz` (`44.1k` family, `43 fs` jitter)], [`+3V3_AUDIO_DIG`], [`SMD 2520` (`2.5×2.0 mm`)], [#verdict_badge("PASS")],
  [`Y402`], [`NSC5083D-49.152M`], [`49.152 MHz` (`48k` family, `R569=10 kΩ`)], [`+3V3_AUDIO_DIG`], [`SMD 2520` (`2.5×2.0 mm`)], [#verdict_badge("PASS")],
)

#design_rationale(title: "Mandatory P19 Power-Sequencing & Zero-Backfeed Bring-Up Order")[
  Firmware on `U1` (`RA8P1`) must enforce the following hardware-verified sequence whenever activating the digital audio domain: (1) Assert `AUDIO_DIG_EN = 1` (`U403` ramps `+3V3_AUDIO_DIG` to `3.30 V`; `R426` automatically holds `U408/U409` at `11 = MUTE -> GND` so `Y401`'s `45.1584 MHz` clock cannot back-power `U415` on `P20`); (2) keep `XU_RESET_N = 0` (`U410` holds `XU_RESET_N_1V8 = 0 V`) and assert `XU_CORE_EN = 1` (`U402` ramps `+0V9_XU316` to `0.900 V`; `XU_CORE_PG` connects bench-only to `TP404` and is not routed to `U1`, so firmware enforces a deterministic timed wait); (3) after `>= 5 ms`, release `XU_RESET_N = 1` (`1.80 V`) so `U400` boots from `U401`; (4) only after `P20` `AUDIO_AUX_PG = 1` (`U415` powered), drive `AUDIO_SRC_SEL[1:0]` out of `11 = MUTE` to `00` (`XU316`), `01` (`BT`), or `10` (`RA8P1`).
]

== Core & Digital Audio Power Distribution (`U402`, `U403`, `U404`)

#chip_header(
  "U402",
  "TPS62825DMQR",
  "TI 2.0 A, 2.2 MHz Synchronous DCS-Control Step-Down Core Buck (+0V9_XU316)",
  "audio_digital.kicad_sch",
  19,
  "+3V3_SYS -> +0V9_XU316 (0.900 V nom)",
  "Audio:TI_DMQ0006A_VQFN-HR-6_1.5x1.5mm",
  "PASS",
)

*Plain-English Purpose & System Role.* `U402` steps the `+3V3_SYS` trunk down to the tight `0.900 V ± 5%` (`0.855–0.945 V`) digital core supply required by all twelve core power pads of the 16-core XMOS `XU316` (`U400`). TI's DCS-Control architecture delivers ultra-fast load-step response across `U400`'s dynamic DSP workload at `2.2 MHz` nominal switching frequency (`I_q = 4 µA` typ), while its HotRod flip-chip `DMQ0006A` package eliminates internal bond-wire inductance to minimize radiated switching noise near the audio bay. Wave 2 added the datasheet-mandated `C520 = 560 pF` C0G feedforward capacitor across `R401` and staged bring-up jumper `R568` (`PMR10EZPJ000`) between `+0V9_XU316_RAW` and `+0V9_XU316`.

#chip_signal_flow((
  ([`Pin 1 / EN` · `XU_CORE_EN`], [IN], [`U1.E16` (`RA8P1`, P02/P05); `R400` (`100 kΩ`) to `GND`], [`+3V3_MCU`; deterministic OFF at MCU reset]),
  ([`Pin 2 / PG` · `XU_CORE_PG`], [OUT], [`TP404` (`1.5 mm` bench pad, P19; not routed to `U1`)], [Open-drain bench-only PG; `92%` falling / `96%` rising (`SLVSEF9I` p. 5)]),
  ([`Pin 3 / FB` · `Net-(U402-FB)`], [IN], [`R401` (`10 kΩ 1%`) ∥ `C520` (`560 pF` C0G) to `+0V9_XU316_RAW`; `R402` (`20 kΩ 0.05%`) to `GND`], [`V_FB = 0.600 V ± 1%`; sets `0.900 V`]),
  ([`Pin 4 / GND` · `GND`], [PWR], [Digital Audio `GND` plane; `C400`/`C401` local returns], [HotRod central ground return]),
  ([`Pin 5 / SW` · `Net-(U402-SW)`], [OUT], [`L400.1` (`0.47 µH` `XGL4020-471MEC`) -> `+0V9_XU316_RAW` -> `R568` (`0 Ω`, `3 A` nom / `31.6 A` pulse) -> `+0V9_XU316`], [`2.2 MHz` switching node; `TP419` on `_RAW`]),
  ([`Pin 6 / VIN` · `+3V3_SYS`], [PWR], [`U221` (`TPS62933`, P11) via `R284`; local `C400` (`10 µF 35 V` X7R `1206`)], [`2.4–5.5 V` rated; `3.30 V` nom]),
))

#chip_figure_pair(
  "assets/sch_crops/sch_U402.png",
  [Live P19 schematic crop of `U402` showing `R401/R402`, Wave 2 `C520` (`560 pF` C0G), `L400`, `C401`, and `R568` bring-up jumper.],
  "assets/ds_audio/ds_tps62825_app.png",
  [Official TI `TPS62825` (`SLVSEF9I`, p. 11) typical application circuit highlighting mandatory feedforward capacitor `C_3` across `R_1`.],
  caption: [`U402` (`TPS62825DMQR`) live schematic implementation versus TI `SLVSEF9I` reference topology.],
)

#math_proof_box("U402 Setpoint Accuracy, Mandatory C_ff Loop Stability (SLVSEF9I Eq. 5) & Inductor Margin", [
  *1. Output Voltage & Worst-Case Tolerance vs. `XU316` Core Window (`0.855–0.945 V`):* With `V_FB = 0.600 V ± 1%`, `R401 = 10.0 kΩ ± 1%` (`RC0603FR-0710KL`), and `R402 = 20.0 kΩ ± 0.05%` (`RG1608N-203-W-T1`, `W` suffix):
  $ V_("out,nom") = V_"FB" (1 + R_401 / R_402) = 0.600 "V" times (1 + (10.0 "k"Omega) / (20.0 "k"Omega)) = 0.900 "V" $
  Evaluating extreme corner combinations (`V_FB ∈ [0.594, 0.606] V`, `R401 ∈ [9.90, 10.10] kΩ`, `R402 ∈ [19.99, 20.01] kΩ`) yields `V_out ∈ [0.8879, 0.9122] V` (`±1.35%` DC error), leaving `>= 32.8 mV` static margin inside `U400`'s `±45 mV` (`±5%`) core specification.

  *2. Mandatory Feedforward Capacitor `C520` (TI `SLVSEF9I` §8.2.2.2 Eq. 5):* DCS-Control requires an explicit zero-pole feedforward network on adjustable variants scaled inversely with bottom resistor `R_2 = R402`:
  $ C_("ff,ideal") = (12 mu"s") / R_402 = (12 times 10^(-6) "s") / (20 times 10^3 Omega) = 600 "pF" arrow.r.double C_520 = 560 "pF" " (50 V C0G, " -6.7% " of ideal)" $
  This places the compensation zero at $f_z = 1 / (2 pi R_401 C_520) = 28.42 "kHz"$ and pole at $f_p = 1 / (2 pi (R_401 parallel R_402) C_520) = 42.63 "kHz"$, providing phase boost through crossover.

  *3. Inductor Ripple, Output Filter Matrix & Bring-Up Jumper Drop:* Per TI `SLVSEF9I` Eq. (6) with `L400 = 0.47 µH` (`XGL4020-471MEC`, `DCR = 4.2 mΩ` typ / `5.1 mΩ` max, `I_sat20% = 9.7 A` per `XGL4020.pdf` p. 1) and `f_sw = 2.2 MHz`:
  $ Delta I_L = (V_"out" (1 - V_"out" / V_"in")) / (L_400 f_"sw") = (0.90 times (1 - 0.90 / 3.30)) / (0.47 mu"H" times 2.2 "MHz") = 0.633 "A"_"pp" $
  Even at full rated `I_out = 2.0 A` (`U400` typical core current is `~0.35–0.55 A`), peak inductor current is `I_L,pk = 2.0 + 0.317 = 2.32 A` (`4.19×` below `L400` `I_sat20% = 9.7 A`). Effective output capacitance (`C401 = 22 µF 16 V X7R 1210` + `C413 = 10 µF 35 V X7R 1206` + `2×100 nF` at `0.90 V` bias `-> ~30 µF` eff.) sits squarely inside TI Table 8-3's recommended `0.47 µH / 22–47 µF` stability window. Staged bring-up jumper `R568` (`PMR10EZPJ000`, `<= 0.5 mΩ`, `3 A` nominal / `31.6 A` pulse from $sqrt(0.5 "W" / 0.5 "m"Omega)$) drops `<= 0.5 mV` at `1.0 A`.
])

#testability_footprint_box(
  [`TP419` (`+0V9_XU316_RAW`, `1.5 mm`), `TP420` (`+0V9_XU316`, `1.5 mm`), `TP404` (`XU_CORE_PG`, `1.5 mm`). Desolder `R568` (`0805` `PMR10EZPJ000`) during first bring-up to verify `0.900 V ± 15 mV` on `TP419` before energizing `U400`'s `12` core pins.],
  [Custom `Audio:TI_DMQ0006A_VQFN-HR-6_1.5x1.5mm` matching TI drawing `4222645/E` (`SLVSEF9I` p. 33): `1.5 × 1.5 mm` body, `0.50 mm` pitch, asymmetric HotRod pads (`Pins 1–3`: `0.70 × 0.35 mm` at `x = -0.65 mm`; `Pins 4–6`: `1.10 × 0.30 mm` at `x = +0.45 mm`), SMD preferred with `-0.05 mm` solder-mask and paste margins.],
  [Keep `C400` (`VIN–GND` hot loop) and `L400` (`SW`) within `<= 2.0 mm` of `U402` pins `4–6` on Layer 1 over solid Digital Audio `GND` (`In1`); route `FB` (`R401/R402/C520`) as a short Kelvin tap away from `SW`; maintain `>= 10 mm` separation from `P20` quiet analog stages.],
)

#chip_header(
  "U403",
  "TPS22950CDDCR",
  "TI 3.2 A Adjustable Current-Limited Load Switch w/ True Reverse-Current Blocking (+3V3_AUDIO_DIG)",
  "audio_digital.kicad_sch",
  19,
  "+3V3_SYS -> +3V3_AUDIO_DIG (3.30 V nom)",
  "Package_TO_SOT_SMD:TSOT-23-6",
  "PASS",
)

*Plain-English Purpose & System Role.* `U403` cleanly gates the entire `+3V3_AUDIO_DIG` rail from `+3V3_SYS` under host control (`AUDIO_DIG_EN`). Its integrated soft-start slew control suppresses inrush spikes when charging `> 12 µF` of distributed audio digital decoupling, its adjustable current limit (`R403`) protects `+3V3_SYS` against downstream audio-bay faults, and its always-on true reverse-current blocking (RCB) prevents any fault or diagnostic backfeed from `+3V3_AUDIO_DIG` into the main system rail when disabled.

#chip_signal_flow((
  ([`Pin 1 / ON` · `AUDIO_DIG_EN`], [IN], [`U1.N13` (`RA8P1`, P02/P05); `R425` (`100 kΩ`) to `GND`; `TP423`], [`+3V3_MCU`; active-HIGH (`>= 1.2 V`)]),
  ([`Pin 2 / VIN` · `+3V3_SYS`], [PWR], [`U221` (`TPS62933`, P11) via `R284`], [`1.8–5.5 V` rated; `3.30 V` nom]),
  ([`Pin 3 / GND` · `GND`], [PWR], [Digital Audio `GND` plane], [Reference ground]),
  ([`Pin 4 / ILIM` · `Net-(U403-ILIM)`], [CFG], [`R403` (`1.00 kΩ 1%`, `RC0603FR-071KL`) to `GND`], [Sets `I_LIM = 1.18 A` nom]),
  ([`Pin 5 / VOUT` · `+3V3_AUDIO_DIG`], [PWR], [`U400`, `U401`, `U404`, `U407–U409`, `U414`, `Y401–Y402` (P19); `U424` (P20); `U443`, `U450`, `U451` (P22); `C402` (`10 µF`); `TP421`], [Switched digital audio supply]),
  ([`Pin 6 / ~FLT` · `NC`], [NC], [Explicit KiCad `no_connect`], [Open-drain fault monitor unused]),
))

#chip_figure_pair(
  "assets/sch_crops/sch_U403.png",
  [Live P19 schematic crop of `U403` with `R425` (`100 kΩ`), `R403` (`1 kΩ`), `C402` (`10 µF`), `TP423`, and `TP421`.],
  "assets/ds_audio/ds_tps22950_app.png",
  [Official TI `TPS22950C` (`SLVSFJ2B`, p. 16) typical application circuit showing `R_ILIM` current-limit programming and decoupling.],
  caption: [`U403` (`TPS22950CDDCR`) live schematic implementation versus TI `SLVSFJ2B` reference.],
)

#math_proof_box("U403 Current-Limit Setting, Domain Load Budget & Pass-FET Drop (TI SLVSFJ2B)", [
  Per TI `TPS22950C` (`SLVSFJ2B` p. 1, 5–6, 16) with `R403 = 1.00 kΩ ± 1%`:
  $ I_"LIM" = 1.18 times (R_403 / (1 "k"Omega))^(-1.072) = 1.18 "A" " (valid within 0.05–3.5 A programmable range; 3.2 A cont. rating)" $
  Summing worst-case active loads on `+3V3_AUDIO_DIG` (`U400` 3.3 V I/O + USB-HS PHY `~85 mA`, `U401` QSPI read `20 mA`, `Y401`/`Y402` active osc. `15 mA`, `U407–U409`/`U414` `< 5 mA`, P22 `U450` `TLV320ADC5120` + `U451` `TPS7A2025` mic rail `~55 mA`) yields `I_load,typ ≈ 180 mA` and `I_load,pk ≈ 300 mA`—providing a *`3.9×` current-limit margin*. With `R_ON = 41 mΩ` typ at `3.3 V` (`SLVSFJ2B`; `34 mΩ` is at `5.0 V`):
  $ Delta V_"drop" = 0.30 "A" times 41 "m"Omega = 12.3 "mV" quad (0.37% " of 3.3 V"), quad P_"diss" = (0.30 "A")^2 times 41 "m"Omega = 3.69 "mW" $
])

#testability_footprint_box(
  [`TP423` (`AUDIO_DIG_EN`, `1.0 mm`, `0 V` idle / `3.30 V` active), `TP421` (`+3V3_AUDIO_DIG`, `1.5 mm`, `0 V` idle / `3.29 V` active).],
  [Standard `Package_TO_SOT_SMD:TSOT-23-6` (`2.9 × 1.6 mm`, `0.95 mm` pitch); matches TI `DDC` land pattern (`ds_tps22950_land.png`).],
  [Place `C402` (`10 µF 35 V` `1206`) adjacent to pin 5 (`VOUT`) for controlled short-circuit ringing; keep `R403` close to pin 4 (`ILIM`) with a short trace to `GND`.],
)

#chip_header(
  "U404",
  "TCA9617BDCUR",
  "TI Active FM+ I2C Bus Repeater & Domain Isolator (I2C_SENS <-> I2C_AUDIO_DIG)",
  "audio_digital.kicad_sch",
  19,
  "+3V3_MCU (VCCA) <-> +3V3_AUDIO_DIG (VCCB/EN)",
  "Package_SO:VSSOP-8_2.3x2mm_P0.5mm",
  "PASS",
)

*Plain-English Purpose & System Role.* `U404` (`TCA9617BDCUR`) actively buffers and isolates the powered-down digital audio I2C branch (`I2C_AUDIO_DIG_SCL/SDA`, serving `U400` `XU316` at `0x42`, `U450` `TLV320ADC5120` at `0x4E`, and downstream `U424` `PCA9306DCUR` -> `U415` `ES9039Q2M` at `0x48`) from the always-active `I2C_SENS` bus (`U1`, `LIS2DTW12`, `OPT4001`, `U304`). Because `U404` isolates bus capacitance between `I2C_SENS` (Side A, `0 V` offset) and `I2C_AUDIO_DIG` (Side B, `V_OLB = 0.52 V` typ), every downstream slave on `I2C_AUDIO_DIG` (`U400` `V_IL = 0.80 V`, `U450` `V_IL = 0.99 V`, and `U415` `V_IL = 0.80 V` through `0 V`-offset `U424` `PCA9306DCUR` — Audit C1 fix avoiding cascading a second static offset into `U415`) maintains comfortable LOW-level noise margin while guaranteeing zero back-powering when `+3V3_AUDIO_DIG = 0 V`. `R556` (`0 Ω` jumper) feeds `VCCB`/`EN` from `+3V3_AUDIO_DIG` with `C404 = 100 nF` local decoupling.

#chip_signal_flow((
  ([`Pin 1 / VCCA` · `+3V3_MCU`], [PWR], [`U221`/`FB200` (P11); local `C403` (`100 nF`)], [Host A-side `3.30 V` supply]),
  ([`Pin 2 / SCLA` · `I2C_SENS_SCL`], [BI], [`U1.K13` (P02/P05), `U304.6` (P14), `U320.1`/`U321.5` (P18); `R360` (`4.7 kΩ`)], [`+3V3_MCU` `400 kHz` host I2C]),
  ([`Pin 3 / SDAA` · `I2C_SENS_SDA`], [BI], [`U1.R16` (P02/P05), `U304.5` (P14), `U320.4`/`U321.8` (P18); `R361` (`4.7 kΩ`)], [`+3V3_MCU` `400 kHz` host I2C]),
  ([`Pin 4 / GND` · `GND`], [PWR], [Digital Audio `GND`], [Repeater ground reference]),
  ([`Pins 5, 8 / EN, VCCB` · `Net-(U404-EN)`], [PWR/EN], [`R556` (`0 Ω`) to `+3V3_AUDIO_DIG`; `C404` (`100 nF` X7R) to `GND`], [Active-HIGH enable & B-side rail; Hi-Z when audio off]),
  ([`Pin 6 / SDAB` · `I2C_AUDIO_DIG_SDA`], [BI], [`U400.6` (P19), `U424.4` (P20), `U450.12` (P22); `R405` (`4.7 kΩ`); `TP425`], [`+3V3_AUDIO_DIG` isolated segment]),
  ([`Pin 7 / SCLB` · `I2C_AUDIO_DIG_SCL`], [BI], [`U400.7` (P19), `U424.3` (P20), `U450.13` (P22); `R404` (`4.7 kΩ`); `TP424`], [`+3V3_AUDIO_DIG` isolated segment]),
))

#chip_figure_pair(
  "assets/sch_crops/sch_U404.png",
  [Live P19 schematic crop of `U404` (`TCA9617BDCUR`) showing `R556` (`0 Ω`), `C404` (`100 nF` VCCB decap), `R404/R405` (`4.7 kΩ`), and `TP424/TP425`.],
  "assets/ds_audio/ds_pca9306_app.png",
  [Reference TI `VSSOP-8` (`DCU0008A`) I2C domain isolation topology (`U404` uses active `TCA9617BDCUR` on `I2C_AUDIO_DIG`, cascading into passive `U424` `PCA9306DCUR` on P20).],
  caption: [`U404` (`TCA9617BDCUR`) live schematic implementation on Sheet P19.],
)

#math_proof_box("TCA9617BDCUR B-Side V_OLB Margin, Capacitive Decoupling & 400 kHz Rise-Time Proof", [
  *1. Active Capacitance Buffering & Legal Cascade into `U424` (`PCA9306DCUR`):* `TCA9617B` decouples the `I2C_SENS` bus capacitance from `I2C_AUDIO_DIG` (`U400`, `U450`, and `U424`/`U415`). Side B drives a static offset $V_"OLB" approx 0.52 " V"$ typ (`0.60 V` max per TI `SCLS716`), which remains strictly below every downstream target's $V_"IL(max)"$: `XU316` (`0.80 V`, `+200 mV` margin), `TLV320ADC5120` (`0.3 × 3.3 V = 0.99 V`, `+390 mV` margin), and `ES9039Q2M` (`0.80 V` through passive `0 V`-offset `U424` `PCA9306DCUR` — Audit C1 eliminated cascading a second `TCA9617B` static offset into `U415`).

  *2. Segment Pull-Up Sink Current `I_OL`:* Because `U404` isolates Side A (`I2C_SENS`) from Side B (`I2C_AUDIO_DIG`), Side B sinks only `R404/405` (`4.7 kΩ` to `3.3 V`) in parallel with `R557/558` (`10 kΩ` to `3.3 V` via `U424` when DAC is powered):
  $ I_("OL,B")(0.52 "V") = (3.30 - 0.52) / (4.7 "k"Omega) + (3.30 - 0.52) / (10.0 "k"Omega) = 0.87 "mA" << 3.0 "mA" quad ("71% margin") $

  *3. Fast-Mode (`400 kHz`) Rise Time:* Effective Side-B pull-up resistance is $R_("eff") = 4.7 "k"Omega parallel 10 "k"Omega = 3.20 "k"Omega$. Even at conservative Side-B bus capacitance `C_bus = 50 pF`:
  $ t_r (30% arrow.r 70%) = 0.8473 times R_"eff" times C_"bus" = 0.8473 times 3.20 "k"Omega times 50 "pF" = 136 "ns" < 300 "ns" " (I2C Fast-Mode max)" $
])

#testability_footprint_box(
  [`TP424` (`I2C_AUDIO_DIG_SCL`, `1.0 mm`), `TP425` (`I2C_AUDIO_DIG_SDA`, `1.0 mm`); compare against `TP330`/`TP331` (`I2C_SENS` on P18) to confirm `0.00 V` isolation when `AUDIO_DIG_EN = 0` and clean `~0.52 V` `TCA9617B` B-side LOWs (`< 0.80 V` `V_IL`) at `400 kHz` when enabled.],
  [Standard `Package_SO:VSSOP-8_2.3x2mm_P0.5mm` (`TI DCU`, `0.50 mm` pitch).],
  [Place `C404` (`100 nF`) and `R556` (`0 Ω`) within `<= 3 mm` of pins `5, 8` (`EN`/`VCCB`) and `C403` (`100 nF`) immediately beside pin `1` (`VCCA`).],
)

== XMOS USB-HS Audio Bridge & QSPI Boot Flash (`U400`, `U401`)

#chip_header(
  "U400",
  "XU316-1024-QF60B-C24",
  "XMOS xcore.ai 16-Core USB 2.0 HS UAC2 / PCM768 / DSD512 Audio Processor (I2C 0x42)",
  "audio_digital.kicad_sch",
  19,
  "+0V9_XU316 (Core/PLL), +1V8_SYS (RST/JTAG/USB18), +3V3_AUDIO_DIG (I/O/USB33)",
  "Audio:QFN_F60B-C24_XMO",
  "PASS",
)

*Plain-English Purpose & System Role.* `U400` is a deterministic 16-logical-core xcore.ai processor serving as the hardware USB Audio Class 2.0 (`UAC2`) asynchronous bridge and multi-format digital audio DSP. Connected to downstream Port 2 of the `USB2513B` hub (`U203`, P09), it streams bit-perfect PCM up to `768 kHz / 32-bit` and native `DSD512` into the I2S crossbar (`U408`/`U409`), captures `AUDIO_ADC_DATA` from the `TLV320ADC5120` microphone ADC (`U450`, P22), and exchanges volume/format telemetry with `RA8P1` over I2C (`0x42`) plus active-low host interrupt `XU_INT_N` (`U414`). Crucially, its `VDDIOB18` bank (pins `17, 26`) operates strictly at `1.80 V` (`+1V8_SYS`), making `RST_N` (pin 21) and all four `xTAG` JTAG pins (`18, 20, 23, 24`) *non-3.3 V-tolerant*.

#chip_signal_flow((
  ([`Pins 4,12,19,27,34,42,49,57,61–64` · `+0V9_XU316`], [PWR], [`U402` via `R568`; `C411`/`C412` (`100 nF`), `C413` (`10 µF`); `TP420`], [`0.900 V ± 5%` core & inner ring `61–64`]),
  ([`Pin 22 / PLL_AVDD` · `Net-(U400-PLL_AVDD)`], [PWR], [`FB400` (`BLM18PG121SN1D`, `120 Ω`) from `+0V9_XU316`; `C417` (`1 µF`), `C484` (`100 nF`)], [Isolated `0.90 V` analog PLL filter]),
  ([`Pins 8,30,38,52` · `+3V3_AUDIO_DIG`], [PWR], [`U403.5`; local `C414`, `C415`, `C418` (`3×100 nF`, plus `C405–C408` at `Y401/Y402/U408/U409`); `TP421`], [`VDDIOL/R/T` & `USB_VDD33`]),
  ([`Pins 17,26,31` · `+1V8_SYS`], [PWR], [`U222` (P11) via `R285`; `C416` (`100 nF`); `TP407`], [`VDDIOB18` & `USB_VDD18` (`1.80 V`)]),
  ([`Pins 28,29` · `USB_HUB_P2_DM/DP`], [BI], [`U203.3/4` (`USB2513B-AEZG`, P09)], [`90 Ω ± 10%` diff USB 2.0 HS (`480 Mbps`)]),
  ([`Pins 1–3,5,59,60` · `XU_QSPI_*`], [BI], [`U401` (`W25Q64JVSSIQ`, P19); `R501` (`10 kΩ`) on `CSN`], [`+3V3_AUDIO_DIG` Quad-SPI boot]),
  ([`Pins 13,14,39,32` · `XU_I2S_*` / `AUDIO_MCLK`], [BI], [`U408.6/10`, `U409.6/10/12`, `Y401/Y402` (P19); `U450.7/8` (P22); `TP426–428`], [`3.3 V` master I2S + dual-family MCLK]),
  ([`Pin 9 / X1D00` · `AUDIO_ADC_DATA`], [IN], [`U450.6` (`TLV320ADC5120`, P22); `TP406` (P22)], [`+3V3_AUDIO_DIG` mic record stream]),
  ([`Pins 6,7` · `I2C_AUDIO_DIG_SDA/SCL`], [BI], [`U404.6/7` (P19, `TCA9617B`), `U424.3/4` (P20, `PCA9306`), `U450.12/13` (P22); `TP424/425`], [`0x42` slave control bus]),
  ([`Pin 58 / X0D33` · `XU_INT_N_DIG`], [OUT], [`U414.4` (`SN74AXC1T45`, P19) -> `XU_INT_N` -> `U1.P9`; `R562` (`10 kΩ`, Wave 5 fix)], [Isolated active-low host IRQ]),
  ([`Pin 21 / RST_N` · `XU_RESET_N_1V8`], [IN], [`U410.4` (`SN74AXC1T45`, P19) ← `U1.M13`; `R555` (`100 kΩ`); `TP409`], [`1.80 V` CMOS (`V_max = 2.30 V`!)]),
  ([`Pins 18,20,23,24` · `XU_TDI/TDO/TMS/TCK`], [BI], [`TP400–TP403` (`1.5 mm` bench pads, P19)], [`1.80 V` `xTAG` JTAG — no 3.3 V probe!]),
  ([`Pins 15,16` · `XU_XOUT/XIN`], [OSC], [`Y400.3/1` (`24.000 MHz`), `C409/C410` (`8 pF` C0G)], [USB PHY & tile system reference]),
  ([`Pin 65 / VSS` · `GND`], [PWR], [Center exposed pad `3.66 × 3.66 mm` -> Digital Audio `GND`], [POFV thermal & RF return vias]),
))

#chip_figure_pair(
  "assets/sch_crops/sch_U400.png",
  [Live P19 schematic crop of `U400` (`XU316-1024-QF60B-C24`), `FB400` PLL filter, `1.8 V` `xTAG` JTAG pads `TP400–TP403`, and QSPI/I2S/USB pins.],
  "BLOCKED: XMOS CDN returns HTTP 406 to automated fetchers (WAF policy respected; no bypass performed). Pinout, 0.90 V / 1.80 V / 3.30 V supply limits, and QF60B dual-row ring geometry were independently verified against official XMOS XU316-1024-QF60B documentation and live netlist.",
  [Official XMOS `XU316-1024-QF60B` datasheet unavailable for automated crop extraction (HTTP 406 WAF-gated; transparently disclosed).],
  caption: [`U400` (`XU316-1024-QF60B-C24`) live schematic implementation and transparent datasheet status.],
)

#math_proof_box("U400 PLL_AVDD LC/Ferrite Filtering, 1.8 V Bank Protection & USB-HS Audio Bandwidth", [
  *1. `PLL_AVDD` Switching-Noise Rejection (`FB400`, `C417`, `C484`):* `U400` pin 22 (`PLL_AVDD`) is filtered from `+0V9_XU316` through `FB400` (`BLM18PG121SN1D`, `Z = 120 Ω @ 100 MHz`, `DCR <= 0.05 Ω`, `I_rated = 3.0 A`) into `C417 = 1.0 µF` (`0603` `25 V` X7R) ∥ `C484 = 100 nF` (`0402` `16 V` X7R). At `U402`'s `2.2 MHz` switching fundamental (`Z_FB400 ≈ 8 Ω`, `|X_C| = 1 / (2 pi times 2.2 "MHz" times 1.1 mu"F") = 0.066 Omega`), ripple attenuation exceeds:
  $ A_"PLL"(2.2 "MHz") = 20 log_10((Z_"FB400") / (|X_C|)) approx 20 log_10(8.0 / 0.066) = 41.7 "dB" $
  DC IR drop at `I_PLL <= 15 mA` is `Delta V_DC <= 15 mA × 0.05 Ω = 0.75 mV`, preserving `0.900 V` accuracy.

  *2. `VDDIOB18` Over-Voltage Margin:* Because `VDDIOB18 = +1V8_SYS = 1.80 V`, absolute maximum input voltage on pins `18, 20, 21, 23, 24` is `V_abs,max = 1.80 + 0.50 = 2.30 V`. Driving `RST_N` directly from a `3.3 V` MCU GPIO would exceed abs max by `+1.0 V`; `U410` clamps `XU_RESET_N_1V8` strictly to `1.800 V` (`1.7996 V` verified by Ngspice in @fig-ch7-xu316-rst).

  *3. USB-HS Isochronous Bandwidth Headroom:* Maximum stereo `PCM768 / 32-bit` payload is $768 "kHz" times 32 "bit" times 2 = 49.152 "Mbps"$ (`DSD512` raw = `45.1584 / 49.152 Mbps`), consuming `< 25%` of USB 2.0 HS isochronous bandwidth (`~196 Mbps` practical ceiling).
])

#testability_footprint_box(
  [`TP400–TP403` (`XU_TDI/TDO/TMS/TCK`, `1.5 mm`, *`1.8 V` ONLY — DO NOT CONNECT 3.3 V PROBE*), `TP407` (`+1V8_SYS`), `TP408` (`GND`), `TP409` (`XU_RESET_N_1V8`), `TP420` (`+0V9_XU316`), `TP421` (`+3V3_AUDIO_DIG`), `TP424/425` (`I2C_AUDIO_DIG`), `TP426` (`AUDIO_MCLK`), `TP427/428` (`XU_I2S_BCK/LRCK`).],
  [Patched custom `Audio:QFN_F60B-C24_XMO` (`7.0 × 7.0 mm` body, `65` total pads): `60` perimeter roundrect pads `0.70 × 0.21 mm` at `0.40 mm` pitch yielding *`0.19 mm` inter-pad gap* and `7.50 mm` toe-to-toe span for reliable IPC-7351B toe fillets; `4×` inner `+0V9_XU316` ring pads (`61–64`, `3.6576 × 0.6604 mm` at `±2.559 mm`, `0.1607 mm` min copper clearance); `3.6576 × 3.6576 mm` center `GND` pad `65`.],
  [Mandatory *POFV (VIPPO)* filled/capped thermal & low-inductance ground vias in pad `65` (and power vias in ring pads `61–64`) per `JLC08161H-3313` stackup; keep `U400` inside the Digital Audio `GND` zone, maintain `90 Ω ± 10%` differential routing for `USB_HUB_P2_DP/DM`, and place `C411/C412` directly on back-side via escapes of ring pads `61–64`.],
)

#chip_header(
  "U401",
  "W25Q64JVSSIQ",
  "Winbond 64 Mbit (8 MiB) 3.3 V Quad-SPI NOR Boot Flash for XMOS XU316",
  "audio_digital.kicad_sch",
  19,
  "+3V3_AUDIO_DIG (2.7–3.6 V)",
  "Package_SO:SOIC-8_5.3x5.3mm_P1.27mm",
  "PASS",
)

*Plain-English Purpose & System Role.* `U401` stores the complete `XU316` UAC2/DSD512 firmware image, DFU update partition, and hardware-EQ coefficients. Upon release of `XU_RESET_N_1V8`, `U400`'s ROM bootloader reads `U401` over its dedicated 4-bit Quad-SPI bus (`X0D01/04/05/06/07/10`). Sharing `+3V3_AUDIO_DIG` with `U400`'s QSPI I/O bank guarantees zero power-sequencing skew between processor and flash.

#chip_signal_flow((
  ([`Pin 1 / ~CS` · `XU_QSPI_CSN`], [IN], [`U400.3` (`X0D01_QSPI_CSN`); `R501` (`10 kΩ`) to `+3V3_AUDIO_DIG`], [Pulled HIGH during `U400` reset]),
  ([`Pin 2 / DO (IO1)` · `XU_QSPI_D1`], [BI], [`U400.1` (`X0D05_QSPI_D1`, P19)], [`+3V3_AUDIO_DIG` QSPI bit 1]),
  ([`Pin 3 / ~WP (IO2)` · `XU_QSPI_D2`], [BI], [`U400.60` (`X0D06_QSPI_D2`, P19)], [`+3V3_AUDIO_DIG` QSPI bit 2]),
  ([`Pin 4 / GND` · `GND`], [PWR], [Digital Audio `GND`; `C414` (`100 nF`) return], [Reference ground]),
  ([`Pin 5 / DI (IO0)` · `XU_QSPI_D0`], [BI], [`U400.59` (`X0D04_QSPI_D0`, P19)], [`+3V3_AUDIO_DIG` QSPI bit 0]),
  ([`Pin 6 / CLK` · `XU_QSPI_CLK`], [IN], [`U400.5` (`X0D10_QSPI_CLK`, P19)], [Up to `133 MHz` QSPI clock]),
  ([`Pin 7 / ~HOLD (IO3)` · `XU_QSPI_D3`], [BI], [`U400.2` (`X0D07_QSPI_D3`, P19)], [`+3V3_AUDIO_DIG` QSPI bit 3]),
  ([`Pin 8 / VCC` · `+3V3_AUDIO_DIG`], [PWR], [`U403.5`; local `C414` (`100 nF 50 V` X7R)], [`2.7–3.6 V` rated; `3.30 V` nom]),
))

#chip_figure_pair(
  "assets/sch_crops/sch_U401.png",
  [Live P19 schematic crop of `U401` (`W25Q64JVSSIQ`) with `R501` (`10 kΩ` `~CS` pull-up) and local `C414` (`100 nF`).],
  "assets/ds_audio/ds_w25q64jv_pinout.png",
  [Official Winbond `W25Q64JV` (`Rev. J`, p. 6) 8-pin `SOIC-208` pinout verifying exact `~CS/IO0–IO3/CLK` assignments.],
  caption: [`U401` (`W25Q64JVSSIQ`) live schematic implementation versus Winbond `Rev. J` pinout.],
)

#math_proof_box("U401 QSPI Clock Margin, Boot Time & Reset Chip-Select Hold Proof", [
  `U400` boots from QSPI at `<= 50 MHz` (standard XMOS boot clock `<= 25–50 MHz`), compared against `W25Q64JVSSIQ`'s `133 MHz` Quad-SPI rating (`>= 2.66×` frequency margin). Loading a `512 KiB` firmware image over 4-bit Quad I/O at `50 MHz` takes:
  $ t_"boot" approx (512 times 1024 times 8 "bits") / (4 "bits/clk" times 50 "MHz") = 21.0 "ms" $
  During `U400` reset (`I/O` Hi-Z), `R501 = 10 kΩ` pulls `XU_QSPI_CSN` to `+3V3_AUDIO_DIG` with `τ = 10 kΩ × 15 pF = 150 ns`, preventing spurious flash writes. Local `C414 = 100 nF` supplies `20 mA` peak read bursts (`50 ns` edge) with `Delta V = (20 mA × 50 ns) / 100 nF = 10 mV`.
])

#testability_footprint_box(
  [`TP421` (`+3V3_AUDIO_DIG`); SOIC-8 gull-wing leads (`1.27 mm` pitch) directly accept an SOIC-8 test clip for offline SPI recovery or factory programming without powering `U400` (keep `U400` in reset via `TP409`).],
  [Standard `Package_SO:SOIC-8_5.3x5.3mm_P1.27mm` (208-mil wide body, Winbond `SS` suffix; matches `ds_w25q64jv_pkg.png`).],
  [Place `U401` within `<= 15 mm` of `U400` pins `1–5` and `59–60`; length-match `XU_QSPI_CLK` and `D0–D3` within `±2.5 mm` over continuous `In1` Digital Audio `GND`.],
)

== Precision Master Clocks, Crystal & Oscillator Selector (`Y400`, `Y401`, `Y402`, `U407`)

#chip_header(
  "Y400",
  "XRCGB24M000F3M19R0",
  "Murata 24.000 MHz Fundamental Reference Crystal for XU316 System & USB-HS PHY",
  "audio_digital.kicad_sch",
  19,
  "XU316 Internal Pierce Oscillator (U400.15/16)",
  "Crystal:Crystal_SMD_2016-4Pin_2.0x1.6mm",
  "PASS*",
)

*Plain-English Purpose & System Role.* `Y400` provides the `24.000 MHz ± 30 ppm` reference frequency required by `U400`'s internal PLL to synthesize the `480 MHz` USB 2.0 High-Speed PHY clock and xcore tile execution clocks (completely decoupled from the low-jitter audio `45.1584 / 49.152 MHz` master clocks `Y401`/`Y402`).

#chip_signal_flow((
  ([`Pin 1 / XTAL1` · `XU_XIN`], [OSC], [`U400.16` (`XIN`), `C409` (`8 pF` 50 V C0G `0402`) to `GND`], [Pierce oscillator input]),
  ([`Pin 3 / XTAL2` · `XU_XOUT`], [OSC], [`U400.15` (`XOUT`), `C410` (`8 pF` 50 V C0G `0402`) to `GND`], [Pierce oscillator drive output]),
  ([`Pins 2, 4 / GND` · `GND`], [SHLD], [Digital Audio `GND` plane], [Metal lid EMI shield]),
))

#chip_figure_pair(
  "assets/sch_crops/sch_Y400.png",
  [Live P19 schematic crop of `Y400` (`24.000 MHz`) with matched `C409/C410` (`8 pF` C0G `0402`) load capacitors.],
  "UNAVAILABLE: Murata direct datasheet PDF endpoint returned HTTP 500 during automated fetch. Key parameters (C_L = 6.0 pF, ±30 ppm @ 25°C, ±40 ppm over -40..+85°C, ESR_max = 100 Ω, 300 µW max drive) were verified against the official Murata product database.",
  [Murata `XRCGB24M000F3M19R0` PDF endpoint returned HTTP 500 (transparently disclosed; parameters verified via Murata product spec).],
  caption: [`Y400` (`XRCGB24M000F3M19R0`) live schematic implementation and transparent datasheet status.],
)

#math_proof_box("Y400 Pierce Load Capacitance Exact Match & Transparent ESR Margin Audit", [
  *1. Exact `C_L = 6.0 pF` Match:* With `C409 = C410 = 8.0 pF` (`C1005NP01H080D050BA`, `±0.5 pF` C0G) and typical `QFN-60` + `2016` pad/trace stray capacitance `C_stray ≈ 2.0 pF`:
  $ C_("L,eff") = (C_409 C_410) / (C_409 + C_410) + C_"stray" = (8.0 times 8.0) / (8.0 + 8.0) + 2.0 "pF" = 6.0 "pF" equiv C_("L,spec") $
  Zero intentional frequency pulling occurs, keeping `24 MHz` within `±40 ppm` (well inside the USB 2.0 HS `±500 ppm` host/device specification).

  *2. Transparent ESR Advisory (`PASS*`):* Murata specifies `ESR_max = 100 Ω` (typical `~45–60 Ω`) for the compact `2016` package, whereas XMOS's conservative `XU316` guideline recommends `ESR <= 60 Ω`. At nominal `25 °C` (`ESR_typ ≈ 50 Ω`), oscillation startup margin is healthy; however, bench bring-up should explicitly verify cold-start USB-HS enumeration across `0..+70 °C` (commercial `-C24` range), and if negative-resistance margin (`R_neg / ESR`) measures `< 5×`, a drop-in pin-compatible `2016` `24 MHz / 6 pF / <= 50 Ω` crystal (e.g., Epson `FA-128` / Abracon `ABM12`) requires zero PCB re-spin.
])

#testability_footprint_box(
  [Do *not* probe `XU_XIN`/`XU_XOUT` directly with a standard `10 pF` oscilloscope probe (adds `> 5 pF` loading and stalls oscillation); confirm `24.000 MHz` lock indirectly via `USB2513B` Port 2 High-Speed enumeration or a `<= 1 pF` active FET probe on `XU_XOUT`.],
  [Standard `Crystal:Crystal_SMD_2016-4Pin_2.0x1.6mm` (`4`-pad, `GND` on pins `2, 4`).],
  [Place `Y400` and `C409/C410` within `<= 5.0 mm` of `U400` pins `15–16`; surround with a `GND` guard ring on Layer 1 and keep high-speed switching traces (`U402` `SW`, `QSPI`) `>= 3.0 mm` away.],
)

#chip_header(
  "U407",
  "SN74LVC1G04DBVR",
  "TI Single CMOS Inverter Gate with I_off Partial-Power-Down Input Tolerance (MCLK Bank Selector)",
  "audio_digital.kicad_sch",
  19,
  "+3V3_AUDIO_DIG (1.65–5.5 V)",
  "Package_TO_SOT_SMD:SOT-23-5",
  "PASS",
)

*Plain-English Purpose & System Role.* `U407` generates the active-low complement `XU_CLK_SEL_N` from host GPIO `XU_CLK_SEL` (`U1.N15`), enforcing mutual exclusion between the `45.1584 MHz` (`Y401`, enabled when `XU_CLK_SEL = 0`) and `49.152 MHz` (`Y402`, enabled when `XU_CLK_SEL = 1`) master audio oscillators so they never contend on the shared `AUDIO_MCLK` bus. Because `SN74LVC1G04` natively supports `I_off` (`5.5 V`-tolerant input when `VCC = 0 V`), `U1.N15` cannot back-power `+3V3_AUDIO_DIG` through `U407.2`.

#chip_signal_flow((
  ([`Pin 1 / NC` · `NC`], [NC], [Explicit KiCad `no_connect`], [Unused pin]),
  ([`Pin 2 / A` · `XU_CLK_SEL`], [IN], [`U1.N15` (P02/P05); `R426` (`100 kΩ` PD to `GND`); `R569` (`10 kΩ`) to `Y402.1`], [`5.5 V`-tolerant `I_off` input; default LOW]),
  ([`Pin 3 / GND` · `GND`], [PWR], [Digital Audio `GND`; `C418` (`100 nF`) return], [Reference ground]),
  ([`Pin 4 / Y` · `XU_CLK_SEL_N`], [OUT], [`Y401.1` (`OE` of `45.1584 MHz` osc., P19)], [Default HIGH -> selects `44.1 kHz` family]),
  ([`Pin 5 / VCC` · `+3V3_AUDIO_DIG`], [PWR], [`U403.5`; local `C418` (`100 nF`)], [`3.30 V` switched domain]),
))

#chip_figure_pair(
  "assets/sch_crops/sch_U407.png",
  [Live P19 schematic crop of `U407` (`SN74LVC1G04DBVR`) driving `Y401.1` (`XU_CLK_SEL_N`) alongside `R569` (`10 kΩ`) into `Y402.1`.],
  "assets/ds_audio/ds_sn74lvc1g04_pinout.png",
  [Official TI `SN74LVC1G04` (`SCES214AF`, p. 3) `DBV` SOT-23-5 pinout confirming `2=A`, `3=GND`, `4=Y`, `5=VCC`.],
  caption: [`U407` (`SN74LVC1G04DBVR`) live schematic implementation versus TI `DBV` pinout.],
)

#math_proof_box("U407 Mutual-Exclusion Switching & I_off Backfeed Protection", [
  With `XU_CLK_SEL` pulled LOW by `R426` (`100 kΩ` to `GND`), `V_IL = 0.0 V <= 0.8 V` guarantees `XU_CLK_SEL_N = +3V3_AUDIO_DIG` (`Y401` ON, `Y402` Hi-Z) at boot. Switching propagation delay is `t_pd <= 4.2 ns` at `3.3 V` (`30/50 pF`, TI `SCES214AF`; `<<` `NZ2520SDA` `4 ms` startup time, p. 1; firmware always mutes `U408/U409 = 11` during clock-family switches to avoid runt pulses). When `+3V3_AUDIO_DIG = 0 V`, `U407.2` draws `I_off <= 10 µA` even if `XU_CLK_SEL = 3.3 V`.
])

#testability_footprint_box(
  [Verify `U407.4 = 3.30 V` when `XU_CLK_SEL = 0 V` (`45.1584 MHz` on `TP426`) and `0.00 V` when `XU_CLK_SEL = 3.3 V` (`49.152 MHz` on `TP426`).],
  [Standard `Package_TO_SOT_SMD:SOT-23-5` (`TI DBV`; matches `ds_sn74lvc1g04_land.png`).],
  [Place `U407` and `C418` (`100 nF`) directly between `Y401` and `Y402` to keep `OE` traces `< 6 mm`.],
)

#chip_header(
  "Y401",
  "NSC5083D-45.1584M",
  "NDK NZ2520SDA Ultra-Low-Phase-Noise 45.1584 MHz Audio Master Oscillator (44.1 kHz Family)",
  "audio_digital.kicad_sch",
  19,
  "+3V3_AUDIO_DIG (3.3 V ± 10%)",
  "Oscillator:Oscillator_SMD_ECS_2520MV-xxx-xx-4Pin_2.5x2.0mm",
  "PASS",
)

*Plain-English Purpose & System Role.* `Y401` synthesizes the exact integer master clock for the entire `44.1 kHz` audio family (`44.1 / 88.2 / 176.4 / 352.8 / 705.6 kHz` PCM and `DSD64–DSD512`) with `43 fs` typical RMS phase jitter. Enabled by default whenever `+3V3_AUDIO_DIG` rises (`XU_CLK_SEL = 0` -> `XU_CLK_SEL_N = 1`), it drives `AUDIO_MCLK` through series source-termination resistor `R406` (`22 Ω`) to `U400.32` and `U409.10/12`.

#chip_signal_flow((
  ([`Pin 1 / OE` · `XU_CLK_SEL_N`], [IN], [`U407.4` (`SN74LVC1G04DBVR`, P19)], [`>= 0.7 V_DD` active; `<= 0.3 V_DD` Hi-Z]),
  ([`Pin 2 / GND` · `GND`], [PWR], [Digital Audio `GND`; `C405` (`100 nF`) return], [Low-inductance clock return]),
  ([`Pin 3 / OUT` · `Net-(Y401-OUT)`], [OUT], [`R406` (`22 Ω`) -> `AUDIO_MCLK` -> `U400.32`, `U409.10/12`; `TP426`], [`45.1584 MHz` `3.3 V` CMOS (`C_L <= 15 pF`)]),
  ([`Pin 4 / VDD` · `+3V3_AUDIO_DIG`], [PWR], [`U403.5`; local `C405` (`100 nF`)], [`3.30 V ± 10%`]),
))

#chip_figure_pair(
  "assets/sch_crops/sch_Y401.png",
  [Live P19 schematic crop of `Y401` (`45.1584 MHz`) showing `XU_CLK_SEL_N`, `R406` (`22 Ω`), and `TP426` (`AUDIO_MCLK`).],
  "assets/ds_audio/ds_nz2520sda_pkg_land.png",
  [Official NDK `NZ2520SDA` (`1703A`, p. 1) package dimensions, pinout (`1=OE, 2=GND, 3=OUT, 4=VDD`), and recommended land pattern.],
  caption: [`Y401` (`NSC5083D-45.1584M`) live schematic implementation versus NDK `NZ2520SDA` specification.],
)

#chip_header(
  "Y402",
  "NSC5083D-49.152M",
  "NDK NZ2520SDA Ultra-Low-Phase-Noise 49.152 MHz Audio Master Oscillator (48 kHz Family)",
  "audio_digital.kicad_sch",
  19,
  "+3V3_AUDIO_DIG (3.3 V ± 10%)",
  "Oscillator:Oscillator_SMD_ECS_2520MV-xxx-xx-4Pin_2.5x2.0mm",
  "PASS",
)

*Plain-English Purpose & System Role.* `Y402` provides the complementary integer master clock for the `48 kHz` audio family (`48 / 96 / 192 / 384 / 768 kHz` PCM) when `U1.N15` drives `XU_CLK_SEL = 1`. Wave 2 inserted *`R569 = 10 kΩ`* in series with `Y402.1 (OE)` so that even if firmware erroneously asserts `XU_CLK_SEL = 3.3 V` while `+3V3_AUDIO_DIG = 0 V`, current into `Y402`'s internal ESD clamp diode is strictly limited to `< 0.30 mA`, eliminating any latch-up or rail back-powering risk.

#chip_signal_flow((
  ([`Pin 1 / OE` · `Net-(Y402-OE)`], [IN], [`R569` (`10 kΩ`, Wave 2 fix) ← `XU_CLK_SEL` (`U1.N15`, `U407.2`, `R426` PD)], [Current-limited cross-domain `OE`]),
  ([`Pin 2 / GND` · `GND`], [PWR], [Digital Audio `GND`; `C406` (`100 nF`) return], [Low-inductance clock return]),
  ([`Pin 3 / OUT` · `Net-(Y402-OUT)`], [OUT], [`R407` (`22 Ω`) -> `AUDIO_MCLK` -> `U400.32`, `U409.10/12`; `TP426`], [`49.152 MHz` `3.3 V` CMOS (`C_L <= 15 pF`)]),
  ([`Pin 4 / VDD` · `+3V3_AUDIO_DIG`], [PWR], [`U403.5`; local `C406` (`100 nF`)], [`3.30 V ± 10%`]),
))

#chip_figure_pair(
  "assets/sch_crops/sch_Y402.png",
  [Live P19 schematic crop of `Y402` (`49.152 MHz`) highlighting Wave 2 `R569` (`10 kΩ`) on pin `1 (OE)` and `R407` (`22 Ω`) termination.],
  "assets/ds_audio/ds_nz2520sda_pkg_land.png",
  [Official NDK `NZ2520SDA` (`NSC5083D`) mechanical & pinout reference (`43 fs` typ jitter `12 kHz–20 MHz` at `49.152 MHz, 3.3 V`).],
  caption: [`Y402` (`NSC5083D-49.152M`) live schematic implementation versus NDK `NZ2520SDA` specification.],
)

#math_proof_box("Dual-Oscillator Integer Ratios, 43 fs Jitter SNR Ceiling, R569 Current Clamp & R406/R407 Matching", [
  *1. Zero-Spur Exact Integer Clock Ratios:*
  $ 45.1584 "MHz" = 1024 times 44.1 "kHz" = 64 times 705.6 "kHz", quad 49.152 "MHz" = 1024 times 48.0 "kHz" = 64 times 768.0 "kHz" $
  Every standard audio sample rate divides cleanly by a power of two with zero fractional-N PLL jitter spurs.

  *2. Jitter-Limited Audio SNR Ceiling (`t_j = 43 fs` RMS typ, `12 kHz–20 MHz`):* For a full-scale `f_in = 20 kHz` audio sine wave, the theoretical aperture-jitter SNR bound imposed by `Y401`/`Y402` is:
  $ "SNR"_"jitter" = -20 log_10 (2 pi f_"in" t_j) = -20 log_10 (2 pi times 20 times 10^3 times 43 times 10^(-15)) = 165.3 "dB" $
  Even assuming `10×` degradation from board/buffer additive jitter (`430 fs`), `"SNR"_"jitter" = 145.3 "dB"` still preserves `> 15 dB` headroom above the `ES9039Q2M` `+130 dB` DNR floor!

  *3. Wave 2 `R569 = 10 kΩ` Fault-Current Clamp & `R406/R407 = 22 Ω` Damping:* If `XU_CLK_SEL = 3.30 V` while `+3V3_AUDIO_DIG = 0 V`:
  $ I_("ESD,max") = (3.30 "V" - 0.30 "V") / (10 "k"Omega) = 0.30 "mA" << 10 "mA" " (CMOS latch-up threshold)" $
  Meanwhile, `R569 = 10 kΩ` adds negligible delay into `Y402.1`'s `~5 pF` CMOS `OE` input (`τ = 50 ns`). On the clock outputs, `R406/R407 = 22 Ω` in series with `NZ2520SDA`'s `~28 Ω` CMOS output impedance matches a `50 Ω` microstrip (`Z_src ≈ 50 Ω`), driving `C_tot = C_U400(3 pF) + C_U409(4 pF) + C_trace(4 pF) ≈ 11 pF <= 15 pF` spec with `< 5%` overshoot.
])

#testability_footprint_box(
  [`TP426` (`AUDIO_MCLK`, `1.0 mm`, probe with `<= 2 pF` active probe or `10×` low-C tip; expect `45.1584 MHz` at `XU_CLK_SEL = 0` and `49.152 MHz` at `XU_CLK_SEL = 1`, `3.3 V` CMOS).],
  [`Oscillator:Oscillator_SMD_ECS_2520MV-xxx-xx-4Pin_2.5x2.0mm` (`2.5 × 2.0 × 0.9 mm`, pin-compatible with NDK `NZ2520SDA` `ds_nz2520sda_pkg_land.png`).],
  [Place `Y401`, `Y402`, `R406`, and `R407` tightly clustered next to `U400.32` and `U409.10/12`; route `AUDIO_MCLK` as a short `50 Ω` controlled-impedance trace over uninterrupted `In1` `GND` with `>= 3W` spacing from digital buses.],
)

== High-Bandwidth 4-Source Digital Audio Crossbar (`U408`, `U409`)

#chip_header(
  "U408",
  "SN74CB3Q3253PWR",
  "TI 500 MHz Dual 1-of-4 Charge-Pump FET Bus Mux — I2S Bit Clock (BCK) & Word Clock (LRCK)",
  "audio_digital.kicad_sch",
  19,
  "+3V3_AUDIO_DIG (2.3–3.6 V)",
  "Package_SO:TSSOP-16_4.4x5mm_P0.65mm",
  "PASS",
)

#chip_header(
  "U409",
  "SN74CB3Q3253PWR",
  "TI 500 MHz Dual 1-of-4 Charge-Pump FET Bus Mux — I2S Serial Data (DATA) & Master Clock (MCLK)",
  "audio_digital.kicad_sch",
  19,
  "+3V3_AUDIO_DIG (2.3–3.6 V)",
  "Package_SO:TSSOP-16_4.4x5mm_P0.65mm",
  "PASS",
)

*Plain-English Purpose & System Role.* Together, `U408` and `U409` form a glitch-free, low-jitter 4-channel, 4:1 digital audio crossbar routing `BCK`, `LRCK`, `DATA`, and `MCLK` from the selected audio source (`XU316`, `FSC-BT1058`, or `RA8P1 SSI1_B`) directly to the `ES9039Q2M` reference DAC (`U415`, P20). Unlike standard NMOS pass switches whose `R_ON` spikes near `3.3 V`, TI's `CB3Q` charge-pump gate drive maintains a flat `4 Ω` (`8 Ω` max) pass resistance from `0 V` to `3.3 V` with `500 MHz` `-3 dB` bandwidth and `I_off` 5 V-tolerant I/O. Critically, *Wave 2 reconfigured `R426` (`YC164-FR-07100KL`) pins `3–4` to `+3V3_AUDIO_DIG`* so `AUDIO_SRC_SEL0/1` pull HIGH (`11 = MUTE`) by default whenever `AUDIO_DIG_EN = 1`, grounding all four DAC clock/data inputs via `1B4/2B4 = GND` until `U415` is fully powered.

#eng_table(
  columns: (0.68fr, 0.72fr, 1.35fr, 1.35fr, 1.10fr),
  align: (center, center, left, left, left),
  text-size: 7.5pt,
  caption: [Verified `U408` / `U409` (`SN74CB3Q3253PWR`) 2-bit source-selection truth table (`1~OE = 2~OE = GND`).],
  [*`S1, S0`*], [*Mux Port*], [*`U408` Outputs (`DAC_I2S_BCK / LRCK`)*], [*`U409` Outputs (`DAC_I2S_DATA / DAC_MCLK`)*], [*Operating Mode*],
  [`0, 0`], [`1B1 / 2B1`], [`XU_I2S_BCK` / `XU_I2S_LRCK` (`U400`)], [`XU_I2S_DATA` / `AUDIO_MCLK` (`Y401/402`)], [USB-C DAC / DSD512 (`XU316`)],
  [`0, 1`], [`1B2 / 2B2`], [`BT_I2S_BCK` / `BT_I2S_LRCK` (`U405`)], [`BT_I2S_DATA` / `BT_MCLK` (`U405`)], [Bluetooth 5.3 Lossless Sink],
  [`1, 0`], [`1B3 / 2B3`], [`AUDIO_SSI_BCLK` / `AUDIO_SSI_LRCLK` (`U1`)], [`AUDIO_SSI_DATA` / `AUDIO_MCLK` (`Y401/402`)], [Local microSD DAP (`RA8P1`)],
  [`1, 1`\*], [`1B4 / 2B4`], [`GND` / `GND` (`0 V` hard mute)], [`GND` / `GND` (`0 V` hard mute)], [*Hardware Default Safe Mute* (`R426` PU)],
)

#chip_signal_flow((
  ([`U408/U409.2, 14` · `AUDIO_SRC_SEL1/0`], [IN], [`U1.C10/D10` (`RA8P1`, P02/P05); `R426` pins `5–6` pulled to `+3V3_AUDIO_DIG`], [Default `11 = MUTE` (`GND`) on power-up]),
  ([`U408/U409.1, 15, 3, 13, 8` · `GND`], [PWR], [Digital Audio `GND` (`1~OE`, `2~OE`, `1B4`, `2B4`, `GND`)], [Always enabled; `B4 = GND` mute port]),
  ([`U408.6, 10` · `XU_I2S_BCK/LRCK`], [IN], [`U400.13/14` (P19), `U450.7/8` (P22); `TP427/428`], [Port `00` (`XU316` clocks)]),
  ([`U408.5, 11` · `BT_I2S_BCK/LRCK`], [IN], [`U405.4/7` via `R417/R419` (`33 Ω` damping, Audit N2), `R418/R420` (`47 kΩ` PD)], [Port `01` (`FSC-BT1058` clocks)]),
  ([`U408.4, 12` · `AUDIO_SSI_BCLK/LRCLK`], [IN], [`U1.F13/F15` (`RA8P1`, P02/P05); `TP429/430`], [Port `10` (`RA8P1` local DAP clocks)]),
  ([`U408.7, 9` · `DAC_I2S_BCK/LRCK`], [OUT], [`U415.12/13` (`ES9039Q2M`, P20)], [Selected bit/word clocks to DAC]),
  ([`U409.6, 5, 4` · `*_DATA`], [IN], [`U400.39` (`XU`), `U405.6` (`BT` w/ `R422` PD), `U1.F12` (`SSI`, `TP431`)], [Ports `00/01/10` serial audio data]),
  ([`U409.10, 12, 11` · `AUDIO_MCLK` / `BT_MCLK`], [IN], [`Y401/Y402`/`U400.32` (`TP426`) on `2B1/2B3`; `U405.9` (`R424` PD) on `2B2`], [Master clock multiplexing]),
  ([`U409.7, 9` · `DAC_I2S_DATA / DAC_MCLK`], [OUT], [`U415.14/32` (`ES9039Q2M`, P20); `TP440` (P20)], [Zero-backfeed `0 V` when `S1,S0 = 11`]),
  ([`U408/U409.16` · `+3V3_AUDIO_DIG`], [PWR], [`U403.5`; local `C407`/`C408` (`100 nF`)], [`3.30 V` switched rail]),
))

#chip_figure_pair(
  "assets/sch_crops/sch_U408.png",
  [Live P19 schematic crop of `U408` (`BCK`/`LRCK` crossbar) with `R426` high pull-ups on `AUDIO_SRC_SEL0/1` and `1B4/2B4 = GND`.],
  "assets/ds_audio/ds_sn74cb3q3253_pinout.png",
  [Official TI `SN74CB3Q3253` (`SCDS145D`, p. 3) `PW` TSSOP-16 pinout verifying exact `S0/S1`, `1B1–1B4`, `2B1–2B4`, and `~OE` pins.],
  caption: [`U408` (`SN74CB3Q3253PWR`) live schematic implementation versus TI `SCDS145D` pinout.],
)

#chip_figure_pair(
  "assets/sch_crops/sch_U409.png",
  [Live P19 schematic crop of `U409` (`DATA`/`MCLK` crossbar) feeding `DAC_I2S_DATA` and `DAC_MCLK` with default `11 = MUTE` grounding.],
  "assets/ds_audio/ds_sn74cb3q3253_app.png",
  [Official TI `SN74CB3Q3253` (`SCDS145D`, p. 11) functional block diagram illustrating charge-pump FET pass gates and `1B4/2B4` routing.],
  caption: [`U409` (`SN74CB3Q3253PWR`) live schematic implementation versus TI `SCDS145D` functional architecture.],
)

#math_proof_box("Crossbar Bandwidth, Propagation Delay & Default-Mute Backfeed Elimination", [
  *1. Pass-FET Bandwidth & Jitter Transparency:* With `R_ON = 4 Ω` typ (`8 Ω` max across `0–3.3 V`) driving `U415`'s `~10 pF` `MCLK` load plus trace capacitance (`C_L ≈ 15 pF`):
  $ tau_"mux" = R_"ON" C_L = 4.0 Omega times 15 "pF" = 60 "ps" quad (f_(-3 "dB") = 500 "MHz" > 10 times 49.152 "MHz") $
  The `60 ps` RC delay is `< 0.3%` of a `20.34 ns` (`49.152 MHz`) `MCLK` period and adds negligible deterministic jitter while maintaining full `0–3.30 V` rail-to-rail swing.

  *2. Hardware Default `11 = MUTE` Proof (`R426`):* `R426` (`YC164-FR-07100KL`) is a 4-element *isolated* `100 kΩ` resistor array: elements `1–2` pull `BT_PWR_EN` and `XU_CLK_SEL` to `GND`, while elements `3–4` pull `AUDIO_SRC_SEL0/1` to `+3V3_AUDIO_DIG`. When `AUDIO_DIG_EN = 1` activates `+3V3_AUDIO_DIG` before `P20`'s `AUDIO_AUX_EN = 1`, `U1.C10/D10` (Hi-Z or high) allows `S1,S0 = 1,1`, clamping `DAC_MCLK` and `DAC_I2S_*` to `0.00 V` through `4 Ω` switches—eliminating the `45.1584 MHz` clock back-powering path into unpowered `U415`.
])

#testability_footprint_box(
  [`TP426` (`AUDIO_MCLK`), `TP427` (`XU_I2S_BCK`), `TP428` (`XU_I2S_LRCK`), `TP429` (`AUDIO_SSI_BCLK`), `TP430` (`AUDIO_SSI_LRCLK`), `TP431` (`AUDIO_SSI_DATA`), all `1.0 mm` `in_bom=no` pads. Verify `DAC_MCLK` (`TP440`, P20) reads `0.00 V` DC immediately after asserting `AUDIO_DIG_EN = 1` before touching `AUDIO_SRC_SEL[1:0]`.],
  [Standard `Package_SO:TSSOP-16_4.4x5mm_P0.65mm` (`TI PW`, `0.65 mm` pitch; matches `ds_sn74cb3q3253_land.png`).],
  [Place `U408` and `U409` side-by-side at the boundary between Digital Audio `GND` (`P19`) and the `U415` DAC (`P20`); length-match `DAC_I2S_BCK/LRCK/DATA/MCLK` within `±3 mm` and place `C407/C408` directly at pins `16/8`.],
)

== Lossless Bluetooth 5.3 Sink & Dedicated Quiet LDO (`U405`, `U406`)

#chip_header(
  "U405",
  "FSC-BT1058",
  "Feasycom FSC-BT1058 (Qualcomm QCC5181) Bluetooth 5.3 Dual-Mode / LDAC / aptX Lossless Sink",
  "audio_digital.kicad_sch",
  19,
  "BT_VBAT_IN (3.30 V nom, full I_off island)",
  "Audio:FSC-BT1058 (52-pin LGA/Castellated, 13.0×26.9 mm)",
  "PASS",
)

*Plain-English Purpose & System Role.* `U405` turns the RA8 platform into a standalone lossless wireless audiophile DAC/Amp supporting Bluetooth 5.3 Classic + LE Audio, `LDAC` (`990 kbps`), and Qualcomm `aptX Lossless` (`QCC5181` silicon). It receives compressed wireless audio over its integrated `2.4 GHz` PCB trace antenna and outputs master-mode `I2S` + `BT_MCLK` into Port `01` of `U408`/`U409`, while `RA8P1` manages pairing, codec telemetry, and power-on sequencing over hardware-flow-controlled HCI UART (`115.2–921.6 kbps`), `BT_RESET_N`, and `BT_SYS_CTRL`. Every active bus pin incorporates a series debug/damping resistor (`9×` `0 Ω` straps `R409–R410`, `R412–R416`, `R421`, `R423` plus `33 Ω` clock-damping resistors `R417`/`R419` on `BT_I2S_BCK`/`LRCK`) and full `BT_VBAT_IN`-referenced `I_off` isolation.

#chip_signal_flow((
  ([`Pin 33 / VBAT_IN` · `BT_VBAT_IN`], [PWR], [`U406.5` (`TPS7A2033`, P19); `C420` (`10 µF`), `C421` (`100 nF`); `TP422`], [`2.8–4.3 V` rated; `3.30 V` ultra-low-noise]),
  ([`Pin 36 / VDD_IO` · `Net-(U405-VDD_IO)`], [PWR], [`R409` (`0 Ω`) to `BT_VBAT_IN`; `C422` (`100 nF`)], [Wave 2 fix: tied to `BT_VBAT_IN` (zero backfeed)]),
  ([`Pin 34 / SYS_CTRL` · `Net-(U405-SYS_CTRL)`], [IN], [`R410` (`0 Ω`) ← `U412.4` (`BT_SYS_CTRL_ISO`); `R411` (`100 kΩ` PD)], [Power-on trigger (`> 20 ms` HIGH pulse)]),
  ([`Pin 8 / RESET_N` · `Net-(U405-RESET_N)`], [IN], [`R412` (`0 Ω`) ← `U411.11` (`BT_RESET_N_ISO`)], [Hold LOW `>= 100 ms` after `VBAT_IN` up]),
  ([`Pins 13–16` · `BT_TX/RX/CTS/RTS`], [BI], [`R413–R416` (`0 Ω`) ↔ `U411.10/13/12`, `U413.4`; `R565` (`10 kΩ` PU to `BT_VBAT_IN`, Wave 5 fix)], [4-wire HCI UART; 100% `I_off` isolated]),
  ([`Pins 4,6,7,9` · `PCM_CLK/OUT/SYNC/MCLK`], [OUT], [`R417/419` (`33 Ω`), `R421/423` (`0 Ω`) -> `U408.5/11`, `U409.5/11`; `R418/420/422/424` (`47 kΩ` PD)], [I2S/MCLK to Port `01`; held `0 V` when OFF]),
  ([`Pins 1,22,32,50,52` · `GND`], [PWR], [Digital Audio `GND` plane (outside RF keepout)], [`5` perimeter ground castellations]),
))

#chip_figure_pair(
  "assets/sch_crops/sch_U405.png",
  [Live P19 schematic crop of `U405` (`FSC-BT1058`), `R409` on `BT_VBAT_IN`, `0 Ω` debug straps, and `47 kΩ` I2S pull-downs.],
  "assets/ds_audio/ds_fsc_bt1058_pinout.png",
  [Official Feasycom `FSC-BT1058` datasheet (p. 9) pinout confirming `PCM` (`4,6,7,9`), `UART` (`13–16`), `VBAT_IN` (`33`), `SYS_CTRL` (`34`), `VDD_IO` (`36`).],
  caption: [`U405` (`FSC-BT1058`) live schematic implementation versus Feasycom official pinout.],
)

#chip_figure_single(
  "assets/ds_audio/ds_fsc_bt1058_ant_keepout.png",
  [Official Feasycom `FSC-BT1058` datasheet (p. 37, Fig. 9-1/9-3) internal PCB antenna copper keep-out specification, enforced directly in custom footprint `Audio:FSC-BT1058` as an all-layer (`*.Cu`) `23.0 × 10.1 mm` keep-out zone.],
  tag: "VENDOR RF ANTENNA KEEP-OUT SPECIFICATION",
  max_height: 2.35in,
)

#math_proof_box("U405 Complete BT_VBAT_IN I_off Isolation & Power-On Sequencing Proof", [
  *1. Zero Back-Powering Compliance (Feasycom Datasheet p. 15):* Feasycom mandates that `VDD_IO` must be powered before any voltage is applied to any PIO pin to avoid forward-biasing internal ESD structures. In Rev 1.1 (Wave 2 closure), `R409.1` (`VDD_IO`), `U411.14/8` (`VCCB/OE`), `U412.6` (`VCCB`), `U413.6` (`VCCB`), `R565.1`, `C422`, and `C513` all connect exclusively to `BT_VBAT_IN`. Consequently, when `BT_PWR_EN = 0`:
  - `VBAT_IN = VDD_IO = 0.00 V` simultaneously (zero rail skew);
  - All `6` MCU-to-BT signals (`UART TX/RX/RTS/CTS`, `RESET_N`, `SYS_CTRL`) are severed in hardware by `U411–U413` `I_off` (`<= 5 µA` per pin, `0 V` at `U405`);
  - All `4` I2S/MCLK lines (`BT_I2S_BCK/LRCK/DATA`, `BT_MCLK`) are actively pulled to `0.00 V` by `R418/R420/R422/R424 = 47 kΩ`, preventing `U408/U409` leakage from floating `U405` PIOs even while `+3V3_AUDIO_DIG = 3.30 V`.

  *2. Boot Timing Sequence (Feasycom Datasheet pp. 12, 16):* Because `SYS_CTRL` has no internal pull resistor, `R564` (`100 kΩ`) and `R411` (`100 kΩ`) hold it deterministically LOW during ramp-up. Firmware asserts `BT_PWR_EN = 1` (`U406` stabilizes in `< 1 ms`), holds `BT_RESET_N = 0` for `>= 100 ms`, pulses `BT_SYS_CTRL = 1` for `> 20 ms` to latch `QCC5181`'s internal PMIC regulators, then releases `BT_RESET_N = 1` (`>= 100 ms` settling).
])

#testability_footprint_box(
  [`TP422` (`BT_VBAT_IN`, `1.5 mm`, `0 V` idle / `3.30 V` active); `9×` `0603` `0 Ω` straps (`R409–R410`, `R412–R416`, `R421`, `R423`) plus `2×` `33 Ω` I2S clock resistors (`R417`/`R419`) allow bench current measurement on `VDD_IO` and individual UART/I2S bus isolation.],
  [Custom `Audio:FSC-BT1058` (`13.0 × 26.9 mm`, `52` roundrect castellated pads `1.60 × 0.60 mm` at `1.00 mm` pitch, `F.Fab` chamfered outline, `F.SilkS` Pin-1 marker and dashed keepout box per Feasycom Fig. 8-1).],
  [*Mandatory All-Layer RF Keep-Out:* Footprint embeds a `"*.Cu"` keep-out zone prohibiting tracks, vias, pads, and copper pours across *`23.0 × 10.1 mm`* (`x ∈ [-11.5, +11.5] mm`, `y ∈ [-18.55, -8.45] mm`), delivering `5.0 mm` lateral clearance past both sides of the `13.0 mm` module nose, `5.1 mm` forward clearance, and `5.0 mm` clear under the PCB antenna. Place at the PCB `+Y` RF crown edge aligned with the CNC chassis PPS/LCP RF window; mask antenna nose during IPC-CC-830 conformal coating.],
)

#chip_header(
  "U406",
  "TPS7A2033PDBVR",
  "TI 300 mA Ultra-Low-Noise (7 µVrms), 95 dB PSRR 3.30 V Bluetooth LDO (BT_VBAT_IN)",
  "audio_digital.kicad_sch",
  19,
  "+5V0_PERIPH -> BT_VBAT_IN (3.30 V nom)",
  "Package_TO_SOT_SMD:SOT-23-5",
  "PASS",
)

*Plain-English Purpose & System Role.* `U406` derives a dedicated, ultra-clean `3.30 V` supply (`BT_VBAT_IN`) from `+5V0_PERIPH` exclusively for `U405` (`FSC-BT1058`) and its B-side `I_off` translators (`U411–U413`). Isolating the `2.4 GHz` Bluetooth radio behind a `95 dB`-PSRR (`1 kHz`), `7 µVrms` LDO (TI `SBVS338H`) eliminates switching-regulator sidebands from `+5V0_PERIPH` and prevents BT PA burst currents from modulating `+3V3_AUDIO_DIG` or the `Y401/Y402` master oscillators.

#chip_signal_flow((
  ([`Pin 1 / IN` · `+5V0_PERIPH`], [PWR], [`U223` (`TPS629210`, P11) via `R286`; local `C419` (`1.0 µF 25 V` X7R)], [`1.6–6.0 V` rated; `5.00 V` nom]),
  ([`Pin 2 / GND` · `GND`], [PWR], [Digital Audio `GND`; `C419`/`C420` returns], [Reference ground]),
  ([`Pin 3 / EN` · `BT_PWR_EN`], [IN], [`U1.D14` (`RA8P1`, P02/P05); `R426` pin 7 (`100 kΩ` PD to `GND`)], [`+3V3_MCU`; default OFF]),
  ([`Pin 4 / NC` · `NC`], [NC], [Explicit KiCad `no_connect`], [Internal reference; unused]),
  ([`Pin 5 / OUT` · `BT_VBAT_IN`], [PWR], [`U405.33/36` (`R409`), `U411.8/14`, `U412.6`, `U413.6`, `R565`; `C420` (`10 µF`), `C421/422/513` (`100 nF`); `TP422`], [`3.30 V ± 1.5%`, `300 mA` max]),
))

#chip_figure_pair(
  "assets/sch_crops/sch_U406.png",
  [Live P19 schematic crop of `U406` (`TPS7A2033PDBVR`) with `C419` (`1 µF`), `C420` (`10 µF`), `C421` (`100 nF`), and `TP422`.],
  "assets/ds_audio/ds_tps7a20_app.png",
  [Official TI `TPS7A20` (`SBVS338H`, p. 30) typical application diagram confirming `>= 1.0 µF` effective input/output decoupling.],
  caption: [`U406` (`TPS7A2033PDBVR`) live schematic implementation versus TI `SBVS338H` reference.],
)

#math_proof_box("U406 Dropout Headroom, Thermal Margin & Stability Verification (TI SBVS338H)", [
  *1. Dropout & Current Margin:* With `V_IN = 5.00 V` and `V_OUT = 3.30 V`, headroom is `1.70 V >> V_DO,max = 145 mV` (`DBV` at `300 mA`, TI `SBVS338H`). `FSC-BT1058` draws `< 5 mA` average in basic A2DP playback, `~25–35 mA` during high-bitrate `LDAC/aptX Lossless` decode + I2S output, and `~60–80 mA` during `+15 dBm` RF TX bursts (`3.75×` below `300 mA` continuous limit).

  *2. Worst-Case Junction Temperature (`SOT-23-5`, `θ_JA = 187.1 °C/W` JEDEC per `SBVS338H`):*
  $ P_("diss,avg") = (5.00 - 3.30) "V" times 35 "mA" = 59.5 "mW" arrow.r.double Delta T_("J,avg") = 0.0595 "W" times 187.1 ""^circle "C/W" = 11.1 ""^circle "C" $
  Even under continuous `80 mA` worst-case RF transmit (`P_diss = 136 mW`), `Delta T_J = 25.4 °C`, yielding `T_J = 75.4 °C` at `T_amb = 50 °C` (`49.6 °C` margin below `125 °C` op max). Output capacitance `C420 = 10 µF 35 V X7R 1206` (`~9.2 µF` eff. at `3.3 V`) exceeds `C_OUT,min = 1.0 µF` by `9×`.
])

#testability_footprint_box(
  [`TP422` (`BT_VBAT_IN`, `1.5 mm`): confirm `0.00 V` when `BT_PWR_EN = 0` and `3.30 V ± 50 mV` (`< 2 mV_pp` ripple) when `BT_PWR_EN = 1`.],
  [Standard `Package_TO_SOT_SMD:SOT-23-5` (`TI DBV`; matches `ds_tps7a20_land.png`).],
  [Place `C419` (`1 µF`) and `C420` (`10 µF`) within `<= 2.5 mm` of pins `1/2/5`; pour local copper on `OUT` and `GND` pins for thermal spreading.],
)

== Cross-Domain `I_off` Level Translators & Power-Island Isolators (`U410`–`U414`)

#chip_header(
  "U410",
  "SN74AXC1T45DBVR",
  "TI Single-Bit Dual-Supply I_off Translator — 3.3 V MCU to 1.8 V XU316 Reset (XU_RESET_N_1V8)",
  "audio_digital.kicad_sch",
  19,
  "+3V3_MCU (VCCA) -> +1V8_SYS (VCCB)",
  "Package_TO_SOT_SMD:SOT-23-6",
  "PASS",
)

*Plain-English Purpose & System Role.* `U410` translates the `3.3 V` active-low host reset `XU_RESET_N` (`U1.M13`) down to the `1.80 V` `VDDIOB18` domain required by `U400.21 (RST_N)`. Its true `I_off` dual-supply architecture guarantees high-impedance outputs if either `+3V3_MCU` or `+1V8_SYS` collapses, while `R408` (`10 kΩ`) on the A-side and `R555` (`100 kΩ`) on the B-side guarantee `U400` stays cleanly held in reset (`0.00 V`) during power-up until firmware explicitly releases it.

#chip_signal_flow((
  ([`Pin 1 / VCCA` · `+3V3_MCU`], [PWR], [`U221`/`FB200` (P11); P19 `+3V3_MCU` bypasses `C512`/`C403` (`100 nF`; note `C415` sits on `+3V3_AUDIO_DIG`)], [`3.30 V` host domain]),
  ([`Pin 2 / GND` · `GND`], [PWR], [Digital Audio `GND`], [Common ground reference]),
  ([`Pin 3 / A` · `XU_RESET_N`], [IN], [`U1.M13` (`RA8P1`, P02/P05); `R408` (`10 kΩ`) to `GND`], [Held LOW during MCU boot]),
  ([`Pin 4 / B` · `XU_RESET_N_1V8`], [OUT], [`U400.21` (`RST_N`, P19); `R555` (`100 kΩ`) to `GND`; `TP409`], [`1.80 V` CMOS (`<= 2.30 V` abs max)]),
  ([`Pin 5 / DIR` · `+3V3_MCU`], [CFG], [`+3V3_MCU` (hard-strapped HIGH -> `A -> B`)], [Unidirectional host-to-XU316]),
  ([`Pin 6 / VCCB` · `+1V8_SYS`], [PWR], [`U222` (P11) via `R285`; local `C511` (`100 nF`); `TP407`], [`1.80 V` domain matching `U400` `VDDIOB18`]),
))

#chip_figure_pair(
  "assets/sch_crops/sch_U410.png",
  [Live P19 schematic crop of `U410` (`SN74AXC1T45DBVR`) showing `R408` (`10 kΩ`), `R555` (`100 kΩ`), `C511/C512`, and `TP409`.],
  "assets/ds_audio/ds_sn74axc1t45_app.png",
  [Official TI `SN74AXC1T45` (`SCES882`, p. 1) functional diagram illustrating `0.65–3.6 V` dual-supply translation and `I_off` isolation.],
  caption: [`U410` (`SN74AXC1T45DBVR`) live schematic implementation versus TI `SN74AXC1T45` specification.],
)

#chip_figure_single(
  "assets/sim_plots/sim_audio_oc_latch_and_xu316_rst.png",
  [Live Ngspice verification (`sim/run_all.py`, PASS): lower panel confirms `U410` (`SN74AXC1T45`) translates `3.3 V` `XU_RESET_N` cleanly to `XU_RESET_N_1V8 = 1.7996 V` (`0.50 V` below `U400` `2.30 V` abs max) and collapses cleanly to `0.000 V` under `I_off` partial power-down (upper panel verifies P22 `U454B` OC latch, detailed in Ch. 10).],
  tag: "LIVE NGSPICE TRANSIENT PROOF (300 DPI)",
  max_height: 2.55in,
) <fig-ch7-xu316-rst>

#math_proof_box("U410 1.8 V Output Level & I_off Leakage Proof (Verified by Ngspice)", [
  With `VCCA = 3.30 V`, `VCCB = 1.80 V`, and `R555 = 100 kΩ` load (`I_OH = 18 µA`), `U410` output resistance (`~25 Ω`) produces $V_("OH,B") = 1.80 "V" - 18 mu"A" times 25 Omega = 1.7996 "V"$ (Ngspice live bench: *`1.79955 V`*), maintaining *`500 mV` margin* below `U400.21`'s `2.30 V` absolute maximum rating. Under `I_off` partial power-down (`VCCB = 0 V` or `VCCA = 0 V`), `U410` enters Hi-Z (`I_off <= 5 µA` max, `0.000 V` simulated across `R555`).
])

#testability_footprint_box(
  [`TP409` (`XU_RESET_N_1V8`, `1.5 mm`): confirm `0.00 V` at MCU boot and `1.80 V ± 30 mV` (`NEVER 3.3 V!`) when `XU_RESET_N` is released; `TP407` (`+1V8_SYS`, `1.5 mm`).],
  [Standard `Package_TO_SOT_SMD:SOT-23-6` (`TI DBV`, `0.95 mm` pitch; matches `ds_sn74axc1t45_land.png`).],
  [Place `C512` (`100 nF` on `VCCA`) and `C511` (`100 nF` on `VCCB`) within `<= 2.5 mm` of pins `1` and `6`.],
)

#chip_header(
  "U411",
  "TXU0304PWR",
  "TI 4-Bit Fixed-Direction (3:1) Dual-Supply I_off Translator — BT HCI UART & Reset Isolator",
  "audio_digital.kicad_sch",
  19,
  "+3V3_MCU (VCCA) <-> BT_VBAT_IN (VCCB & OE)",
  "Package_SO:TSSOP-14_4.4x5mm_P0.65mm",
  "PASS",
)

*Plain-English Purpose & System Role.* `U411` isolates four of the six MCU-to-Bluetooth control lines (`BT_UART_TX`, `BT_UART_RTS`, `BT_RESET_N` host->BT, and `BT_UART_RX` BT->host) across the `+3V3_MCU` / `BT_VBAT_IN` power boundary. Unlike auto-direction translators (which oscillate on moderate capacitive loads or pull-up resistors), `TXU0304` uses fixed push-pull `3:1` direction channels with Schmitt-trigger inputs and `I_off` partial power-down. Tying both `VCCB` (pin 14) and `OE` (pin 8) directly to `BT_VBAT_IN` guarantees automatic Hi-Z isolation whenever `U406` is disabled.

#chip_signal_flow((
  ([`Pin 1 / VCCA` · `+3V3_MCU`], [PWR], [`U221`/`FB200` (P11); local `C512` (`100 nF`)], [`3.30 V` host rail]),
  ([`Pin 2 -> 13` · `BT_UART_TX -> BT_RX_ISO`], [A->B], [`U1.D16` (P02/P05) -> `R414` (`0 Ω`) -> `U405.14`], [Host TX to BT RX]),
  ([`Pin 3 -> 12` · `BT_UART_RTS -> BT_CTS_ISO`], [A->B], [`U1.E14` (P02/P05) -> `R415` (`0 Ω`) -> `U405.15`], [Host RTS to BT CTS]),
  ([`Pin 4 -> 11` · `BT_RESET_N -> BT_RESET_N_ISO`], [A->B], [`U1.D13` (P02/P05) -> `R412` (`0 Ω`) -> `U405.8`], [Host hardware reset to BT]),
  ([`Pin 10 -> 5` · `BT_TX_ISO -> BT_UART_RX`], [B->A], [`U405.13` -> `R413` (`0 Ω`) -> `U1.E13`; `R567` (`100 kΩ` PU to `+3V3_MCU`)], [Idle HIGH prevents UART break when BT off]),
  ([`Pins 8, 14 / OE, VCCB` · `BT_VBAT_IN`], [PWR], [`U406.5` (P19); local `C513` (`100 nF`); `TP422`], [Wave 2 fix: `OE=VCCB=BT_VBAT_IN`]),
  ([`Pin 7 / GND` · `GND`], [PWR], [Digital Audio `GND`; pins `6, 9` explicit `NC`], [Common ground reference]),
))

#chip_figure_pair(
  "assets/sch_crops/sch_U411.png",
  [Live P19 schematic crop of `U411` (`TXU0304PWR`) with `VCCB`/`OE` tied to `BT_VBAT_IN`, `C513`, and `R567` idle pull-up on `BT_UART_RX`.],
  "assets/ds_audio/ds_txu0304_pinout.png",
  [Official TI `TXU0304` (`SCES935A`, p. 4) `PW` TSSOP-14 pinout confirming exact `3:1` channel polarity (`A1–A3 -> B1Y–B3Y`, `B4 -> A4Y`).],
  caption: [`U411` (`TXU0304PWR`) live schematic implementation versus TI `SCES935A` pinout.],
)

#math_proof_box("U411 UART Speed Headroom & Idle-High Break-Condition Prevention", [
  At `3.3 V -> 3.3 V`, `TXU0304` supports up to `200 Mbps` (`t_pd <= 6.5 ns`), exceeding `921.6 kbps` HCI UART by `> 215×`. When `BT_PWR_EN = 0`, `BT_VBAT_IN = 0 V` forces both `OE = 0` and `VCCB = 0`, placing `A4Y` (`BT_UART_RX`) into Hi-Z (`<= 5 µA`); `R567 = 100 kΩ` holds `U1.E13` cleanly at `3.30 V` (UART idle mark), eliminating spurious framing/break interrupts on `RA8P1`.
])

#testability_footprint_box(
  [`TP422` (`BT_VBAT_IN`); `R412–R415` (`0603` `0 Ω`) provide accessible top-side probe pads for all four isolated BT lines.],
  [Standard `Package_SO:TSSOP-14_4.4x5mm_P0.65mm` (`TI PW`; matches `ds_txu0304_land.png`).],
  [Place `C513` (`100 nF`) directly at `U411.14/7` (`BT_VBAT_IN`/`GND`) and route `BT_UART_*` with short, matched lengths across the power boundary.],
)

#chip_header(
  "U412",
  "SN74AXC1T45DBVR",
  "TI Single-Bit I_off Isolator — Host BT_SYS_CTRL -> BT_SYS_CTRL_ISO (A -> B)",
  "audio_digital.kicad_sch",
  19,
  "+3V3_MCU (VCCA) -> BT_VBAT_IN (VCCB)",
  "Package_TO_SOT_SMD:SOT-23-6",
  "PASS",
)

#chip_header(
  "U413",
  "SN74AXC1T45DBVR",
  "TI Single-Bit I_off Isolator — BT_RTS_ISO -> Host BT_UART_CTS (B -> A)",
  "audio_digital.kicad_sch",
  19,
  "BT_VBAT_IN (VCCB) -> +3V3_MCU (VCCA)",
  "Package_TO_SOT_SMD:SOT-23-6",
  "PASS",
)

#chip_header(
  "U414",
  "SN74AXC1T45DBVR",
  "TI Single-Bit I_off Isolator — XU_INT_N_DIG -> Host XU_INT_N (B -> A)",
  "audio_digital.kicad_sch",
  19,
  "+3V3_AUDIO_DIG (VCCB) -> +3V3_MCU (VCCA)",
  "Package_TO_SOT_SMD:SOT-23-6",
  "PASS",
)

*Plain-English Purpose & System Role.* `U412`, `U413`, and `U414` complete the zero-backfeed isolation perimeter around `U405` and `U400`. `U412` isolates the `SYS_CTRL` power-on trigger (`A -> B`, `DIR = +3V3_MCU`) with `100 kΩ` pull-downs (`R564`, `R411`) on both sides so `U405` can never falsely trigger during boot. `U413` isolates BT hardware flow-control output `BT_RTS_ISO` back to `U1.D15` (`B -> A`, `DIR = GND`), with Wave 5-corrected `10 kΩ` pull-ups `R565` (to `BT_VBAT_IN`) and `R566` (to `+3V3_MCU`) keeping `BT_UART_CTS` cleanly de-asserted (`HIGH`) whenever BT is off. `U414` isolates `U400`'s active-low interrupt `XU_INT_N_DIG` (`B -> A`, `DIR = GND`) across `+3V3_AUDIO_DIG -> +3V3_MCU`, with Wave 5-corrected `10 kΩ` pull-ups `R562` and `R563` (to each respective rail) preventing false host IRQs while complying with TI `SCES882E` §7.3.2 (`<= 30 kΩ` external pull-up mandate).

#chip_signal_flow((
  ([`U412.3 -> 4` · `BT_SYS_CTRL -> BT_SYS_CTRL_ISO`], [A->B], [`U1.D17` (`R564` `100 kΩ` PD) -> `R410` (`0 Ω`) -> `U405.34` (`R411` `100 kΩ` PD)], [`DIR = +3V3_MCU`; `VCCB = BT_VBAT_IN`]),
  ([`U413.4 -> 3` · `BT_RTS_ISO -> BT_UART_CTS`], [B->A], [`U405.16` (`R416` `0 Ω`, `R565` `10 kΩ` PU to `BT_VBAT_IN`) -> `U1.D15` (`R566` `10 kΩ` PU)], [`DIR = GND`; `VCCB = BT_VBAT_IN`; Wave 5 `10 kΩ`]),
  ([`U414.4 -> 3` · `XU_INT_N_DIG -> XU_INT_N`], [B->A], [`U400.58` (`R562` `10 kΩ` PU to `+3V3_AUDIO_DIG`) -> `U1.P9` (`R563` `10 kΩ` PU to `+3V3_MCU`)], [`DIR = GND`; `VCCB = +3V3_AUDIO_DIG`; `C423`; Wave 5 `10 kΩ`]),
))

#chip_figure_pair(
  "assets/sch_crops/sch_U412.png",
  [Live P19 schematic crop of `U412` (`BT_SYS_CTRL` `A->B`, `VCCB = BT_VBAT_IN`, `R564/R411` `100 kΩ` pull-downs).],
  "assets/sch_crops/sch_U413.png",
  [Live P19 schematic crop of `U413` (`BT_RTS_ISO -> BT_UART_CTS` `B->A`, `VCCB = BT_VBAT_IN`, `R565/R566` `10 kΩ` pull-ups).],
  caption: [`U412` and `U413` (`SN74AXC1T45DBVR`) live schematic crops verifying complete `BT_VBAT_IN` `I_off` isolation.],
)

#chip_figure_pair(
  "assets/sch_crops/sch_U414.png",
  [Live P19 schematic crop of `U414` (`XU_INT_N_DIG -> XU_INT_N` `B->A`, `VCCB = +3V3_AUDIO_DIG`, `R562/R563` `10 kΩ` pull-ups, `C423`).],
  "assets/ds_audio/ds_sn74axc1t45_pinout.png",
  [Official TI `SN74AXC1T45` (`SCES882E`, p. 3) `DBV` SOT-23-6 pinout confirming `1=VCCA, 2=GND, 3=A, 4=B, 5=DIR, 6=VCCB`.],
  caption: [`U414` (`SN74AXC1T45DBVR`) live schematic implementation versus TI `DBV` pinout.],
)

#math_proof_box("U412–U414 Deterministic Idle-State, SCES882E <= 30 kΩ Pull-Up Rule & Zero-Leakage Proof", [
  In TI `SN74AXC1T45` (`SCES882E` §7.3.2 p. 17), `DIR` is referenced to `VCCA` (`+3V3_MCU`): tying `DIR = +3V3_MCU` (`U412`) fixes `A -> B`, while tying `DIR = GND` (`U413`, `U414`) fixes `B -> A`. Crucially, all `SN74AXC1T45` data I/Os incorporate a *`288 kΩ` typ static internal pull-down* (`SCES882E` mandates external pull-ups *`<= 30 kΩ`* to avoid voltage-divider contention; external pull-downs such as `R408/R555/R564/R411` have zero contention). Accordingly, Wave 5 sized `R562`, `R563`, `R565`, and `R566` to *`10 kΩ`* (`RC0603FR-0710KL`), yielding an idle logic-HIGH of $V_"idle" = 3.30 "V" times (288 "k"Omega) / (288 "k"Omega + 10 "k"Omega) = 3.19 "V" >> 2.64 "V"$ (`RA8P1` $V_"IH"$ and `2.145 V` `SN74AXC1T45` $V_"IH"$). Whenever `VCCB = 0 V` (`BT_VBAT_IN = 0 V` for `U412/U413`, or `+3V3_AUDIO_DIG = 0 V` for `U414`), both A and B ports enter high-impedance `I_off` (`<= 5 µA` leakage), shifting the `10 kΩ` pull-ups (`R566`, `R563`) by `<= 50 mV` (`>= 3.25 V` idle HIGH) and the `100 kΩ` pull-down (`R564`) by `<= 0.50 V` (`<= 0.50 V` idle LOW). (`U411` `TXU0304` `R567 = 100 kΩ` remains compliant with its `5 MΩ` internal pull-down / `<= 1 MΩ` rule per `SCES935A` p. 21.)
])

#testability_footprint_box(
  [Verify `BT_UART_CTS = 3.30 V` and `BT_SYS_CTRL_ISO = 0.00 V` when `BT_PWR_EN = 0` (`TP422 = 0 V`); verify `XU_INT_N = 3.30 V` (no spurious host IRQ) when `AUDIO_DIG_EN = 0` (`TP421 = 0 V`).],
  [Standard `Package_TO_SOT_SMD:SOT-23-6` (`TI DBV`, `0.95 mm` pitch; matches `ds_sn74axc1t45_land.png`).],
  [Keep `U412`/`U413` adjacent to `U411` at the `BT_VBAT_IN` island boundary (`C513` local); keep `U414` + `C423` (`100 nF`) adjacent to `U400.58` at the `+3V3_AUDIO_DIG` boundary.],
)

== Bench Testability, Ground Partitioning & PCB Layout Rules (P19)

All `21` bench test points placed on `P19` (`TP400–TP404`, `TP407–TP409`, `TP419–TP431`) are configured with `in_bom = no` (exposed ENIG copper pads, zero BOM cost) and must be masked from IPC-CC-830 conformal coating. @tab-ch7-tp-matrix summarizes the complete staged bring-up and waveform verification matrix for Sheet `P19`.

#eng_table(
  columns: (0.72fr, 1.30fr, 0.52fr, 1.38fr, 1.28fr),
  align: (center, left, center, left, left),
  text-size: 7.2pt,
  inset: (x: 3.8pt, y: 2.9pt),
  caption: [Complete P19 (`audio_digital.kicad_sch`) bench test-point & staged bring-up verification index (`21` pads + `R568`).],
  [*Ref*], [*Net Name*], [*Pad Ø*], [*Expected Idle / Active State*], [*Bring-Up / Probe Note*],
  [`TP400`], [`XU_TDI`], [`1.5 mm`], [`1.8 V` CMOS (`xTAG` JTAG)], [*1.8 V ONLY* — no 3.3 V probe!],
  [`TP401`], [`XU_TDO`], [`1.5 mm`], [`1.8 V` CMOS (`xTAG` JTAG)], [*1.8 V ONLY* — no 3.3 V probe!],
  [`TP402`], [`XU_TMS`], [`1.5 mm`], [`1.8 V` CMOS (`xTAG` JTAG)], [*1.8 V ONLY* — no 3.3 V probe!],
  [`TP403`], [`XU_TCK`], [`1.5 mm`], [`1.8 V` CMOS (`xTAG` JTAG)], [*1.8 V ONLY* — no 3.3 V probe!],
  [`TP404`], [`XU_CORE_PG`], [`1.5 mm`], [`0 V` / High-Z (pull-up `3.3 V` = OK)], [`U402` bench-only open-drain PG (`92%/96%`)],
  [`TP407`], [`+1V8_SYS`], [`1.5 mm`], [`1.80 V ± 30 mV`], [`U400` `VDDIOB18` & `U410` `VCCB`],
  [`TP408`], [`GND`], [`1.5 mm`], [`0.00 V` (local xTAG/scope ground)], [Short ground spring for `MCLK`/JTAG],
  [`TP409`], [`XU_RESET_N_1V8`], [`1.5 mm`], [`0.00 V` reset / `1.80 V` run], [Ngspice verified `1.7996 V` max],
  [`TP419`], [`+0V9_XU316_RAW`], [`1.5 mm`], [`0.00 V` / `0.900 V ± 15 mV`], [Pre-`R568` staged bring-up tap],
  [`TP420`], [`+0V9_XU316`], [`1.5 mm`], [`0.00 V` / `0.900 V ± 15 mV`], [Post-`R568` (`PMR10`) core rail],
  [`TP421`], [`+3V3_AUDIO_DIG`], [`1.5 mm`], [`0.00 V` / `3.29–3.30 V`], [`U403` switched audio logic rail],
  [`TP422`], [`BT_VBAT_IN`], [`1.5 mm`], [`0.00 V` / `3.30 V ± 50 mV`], [`U406` quiet BT LDO island],
  [`TP423`], [`AUDIO_DIG_EN`], [`1.0 mm`], [`0.00 V` / `3.30 V` (`U1.N13`)], [`U403` load-switch enable],
  [`TP424`], [`I2C_AUDIO_DIG_SCL`], [`1.0 mm`], [`0 V` off / `3.3 V` `400 kHz`], [Post-`U404` isolated I2C clock],
  [`TP425`], [`I2C_AUDIO_DIG_SDA`], [`1.0 mm`], [`0 V` off / `3.3 V` `400 kHz`], [Post-`U404` isolated I2C data],
  [`TP426`], [`AUDIO_MCLK`], [`1.0 mm`], [`45.1584` or `49.152 MHz` CMOS], [Use `<= 2 pF` probe; check `XU_CLK_SEL`],
  [`TP427`], [`XU_I2S_BCK`], [`1.0 mm`], [`3.3 V` CMOS (`2.82–49.15 MHz`)], [`U400` bit clock to `U408`/`U450`],
  [`TP428`], [`XU_I2S_LRCK`], [`1.0 mm`], [`3.3 V` CMOS (`44.1–768 kHz`)], [`U400` word clock to `U408`/`U450`],
  [`TP429`], [`AUDIO_SSI_BCLK`], [`1.0 mm`], [`3.3 V` CMOS (`RA8P1` `SSI1_B`)], [Local DAP bit clock to `U408`],
  [`TP430`], [`AUDIO_SSI_LRCLK`], [`1.0 mm`], [`3.3 V` CMOS (`RA8P1` `SSI1_B`)], [Local DAP word clock to `U408`],
  [`TP431`], [`AUDIO_SSI_DATA`], [`1.0 mm`], [`3.3 V` CMOS (`RA8P1` `SSI1_B`)], [Local DAP serial data to `U409`],
) <tab-ch7-tp-matrix>

#design_rationale(title: "P19 PCB Partitioning, Stackup & Manufacturing Release Checklist (JLC08161H-3313 8-Layer POFV)")[
  1. *Digital Audio vs. Quiet Analog Ground Partitioning:* Place `U400–U414` and `Y400–Y402` strictly inside the *Digital Audio `GND` zone* over continuous `In1`/`In3`/`In5` ground planes. Return currents from `U402` (`2.2 MHz` buck), `U400` (`USB-HS`/`QSPI`), and `U405` (`2.4 GHz` BT PA) must never cross the Quiet Analog `GND` bay (`P20–P22`); join Digital Audio `GND` and Quiet Analog `GND` via a single low-impedance bridge directly beneath the `U415` (`ES9039Q2M`) DAC digital/analog boundary.
  2. *POFV Via-in-Pad & Custom Footprints:* Enforce filled/plated-over micro-vias (`POFV`) inside `U400` center pad `65` (`GND`) and `+0V9_XU316` ring pads `61–64`; preserve exact TI `4222645/E` asymmetric SMD mask openings on `U402` (`TI_DMQ0006A_VQFN-HR-6_1.5x1.5mm`) and `0.19 mm` inter-pad spacing on `U400` (`QFN_F60B-C24_XMO`).
  3. *Bluetooth RF Keep-Out & Conformal Coating:* Maintain the full `23.0 × 10.1 mm` `"*.Cu"` copper/via/pour keep-out embedded in `Audio:FSC-BT1058`, positioned under the CNC enclosure's PPS/LCP RF crown window. Per the `P22` IPC-CC-830 manufacturing specification, mask `U405`'s antenna nose and all `21` P19 test pads (`TP400–TP404`, `TP407–TP409`, `TP419–TP431`) prior to acrylic/silicone conformal coating.
]
