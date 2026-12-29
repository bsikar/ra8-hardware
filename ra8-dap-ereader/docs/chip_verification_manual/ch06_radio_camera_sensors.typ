#import "template.typ": *

#chapter_header(
  6,
  "Wi-Fi 6 Radio, CSI-2 Camera, Controls & Sensors",
  sheets: "P15–P18 (radio_esp32, camera, user_controls, orientation_sensor)",
  summary: [
    Complete chip-by-chip electrical, analytical, RF/optical keep-out, and bench-testability verification of all peripheral communication, imaging, human-interface, and environmental sensing hardware across Sheets `P15` through `P18` (`130` placed components: `16` active ICs and modules, `2` board connectors, `6` tactile switches, `7` ESD protection diodes, `1` ceramic flash LED, `1` shielded power inductor, `15` dedicated `1.0 mm` bench test points, and supporting precision passives). Every active pin is verified against the live XML netlist (`ereader_rev1_netlist.xml`), canonical BOM (`ereader_rev1_bom.csv`), `ra8p1_pinmux.json`, `specialty_modules.json`, official vendor datasheets, and the V3.6b unibody enclosure envelope.
  ],
) <ch06-radio-camera-sensors>

== Subsystem Architecture & Active Silicon Inventory (`P15–P18`)

Sheets `P15` through `P18` implement the wireless, imaging, tactile-control, and environmental-awareness perimeter of the RA8 hardware platform while preserving strict power-domain isolation (`I_off` zero-back-powering on every power-gated domain) and ultra-low standby current in e-reader sleep mode:

- *Wi-Fi 6 / BLE 5.3 Co-Processor (`P15`, `radio_esp32`):* An `ESP32-C6-WROOM-1-N8` (`U309`) powered from a gated `+3V3_RADIO` island (`U310` `TPS22964CYZPT`) monitored by a precision `3.048 V` supervisor (`U311` `TPS389001DSET`). Its `RADIO_PG` output gates all twelve host-interface lines through powered-off-protected bilateral switches (`U313`, `U314` `TMUX1511RSVR`), a single-supply `RADIO_PG`-gated analog switch (`U316` `TS5A3166DBVR`), and a dual-supply `I_off` Schmitt-trigger level translator (`U315` `TXU0304PWR`), while `U312` + `U324` form a contention-free open-drain `C6_EN` reset path exposed alongside UART0 and `IO9` on `J303`.
- *Rear 12 MP CSI-2 Camera & Flash (`P16`, `camera`):* A 15-pin vertical ZIF receptacle (`J304` `TE 1-1734248-5`) mates directly to a Raspberry Pi Camera Module 3 (`SC1223`, Sony `IMX708` + `DW9807` VCM autofocus) via a developable dual-`45°` origami-folded `50–60 mm` Wurth Type 2 FFC. Imaging power (`CAM_3V3`) is regulated by a `7 µVrms` LDO (`U317` `TPS7A2033PDBVR`), `CAM_PWUP` is hardware-sequenced by `U318` (`SN74LVC1G97DBVR` + `R374`/`C367`), `IIC1_CAM` is isolated against back-powering by `U328` (`PCA9306DCUR`), and rear flash/torch illumination is driven by a `2 MHz` synchronous boost (`U319` `TPS61052DRCT` + `L304` + `D306` Cree XLamp XQ-E).
- *Physical Tactile Controls (`P17`, `user_controls`):* Six side-actuated `EVQP7A01P` switches (`SW300–SW305`) guarded by `±30 kV` `ESD441DPYR` diodes (`D307–D311`, `D313`) and hardware `1 kΩ / 100 nF` RC filters, driving deep-standby wake interrupts (`IRQ21/23/24/25/27-DS`) and the zero-bleed `POWER_SW_PB_N` input to `P12`.
- *Motion, Ambient Light & Folio Cover Sensors (`P18`, `orientation_sensor`):* An `LIS2DTW12TR` accelerometer (`U320`, `0x18`), `OPT4001DTSR` ambient light sensor (`U321`, `0x44`), and `DRV5032FADBZR` omnipolar Hall cover sensor (`U322` + `D312`) residing on `+3V3_MCU` and the shared `I2C_SENS` (`IIC0_A`) bus with `R360`/`R361 = 4.7 kΩ` pull-ups engineered for `I_OL < 2.0 mA`.

#eng_table(
  columns: (0.42fr, 0.72fr, 1.38fr, 0.85fr, 1.15fr, 0.65fr),
  align: (center, left, left, left, left, center),
  text-size: 7.4pt,
  inset: (x: 4.0pt, y: 3.1pt),
  caption: [Chapter 6 master verification matrix covering every active IC, wireless/camera module, connector, and tactile switch bank on Sheets P15–P18.],
  [*Sheet*], [*RefDes*], [*MPN / Function*], [*Power Domain*], [*Bus / Key Spec*], [*Verdict*],
  [`P15`], [`U309`], [`ESP32-C6-WROOM-1-N8` Wi-Fi 6 / BLE 5.3], [`+3V3_RADIO`], [`SDHI0` 4-bit + `SCI0` + `15 mm` RF cutout], [#verdict_badge("PASS")],
  [`P15`], [`U310`], [`TPS22964CYZPT` `3 A` `13.8 mΩ` Load Switch], [`+3V3_SYS -> RADIO`], [`WIFI_PWR_EN`, `273 Ω` QOD (`715 µs`)], [#verdict_badge("PASS")],
  [`P15`], [`U311`], [`TPS389001DSET` Precision Supervisor], [`+3V3_RADIO`], [`V_ITN = 3.048 V`, `t_d = 1.095 ms`], [#verdict_badge("PASS")],
  [`P15`], [`U312/U324`], [`SN74LVC1G97` + `SN74LVC1G07` Reset Gate], [`+3V3_RADIO`], [`C6_EN = MCU_RST · REQ` (OD)], [#verdict_badge("PASS")],
  [`P15`], [`U313/U314`], [`2× TMUX1511RSVR` 4-Ch `I_off` Switches], [`+3V3_RADIO`], [`SDIO` 6-line + `CTS`/`DRDY`, `3 GHz`], [#verdict_badge("PASS")],
  [`P15`], [`U315/U316`], [`TXU0304PWR` (`I_off`) + `TS5A3166DBVR` Switch], [`MCU / RADIO`], [`UART`/`BOOT` (`470 Ω`) + `HANDSHAKE`], [#verdict_badge("PASS")],
  [`P15`], [`J303`], [`GRPB061VWVN-RC` `1×6` Service Header], [`+3V3_RADIO`], [`GND/3V3/TX/RX/BOOT/C6_EN`], [#verdict_badge("PASS")],
  [`P16`], [`U317`], [`TPS7A2033PDBVR` `300 mA` Low-Noise LDO], [`+5V0_PERIPH -> CAM`], [`7 µVrms`, `187.1 °C/W` (bursty)], [#verdict_badge("PASS")],
  [`P16`], [`U318`], [`SN74LVC1G97DBVR` `CAM_PWUP` Gate], [`CAM_3V3`], [`R374 = 220 kΩ`, `C367 = 1 µF` (`>=100 ms`)], [#verdict_badge("PASS")],
  [`P16`], [`U328`], [`PCA9306DCUR` `IIC1_CAM` Isolator], [`MCU / CAM_3V3`], [`3.3 kΩ` PU, `C377 = 100 pF`, `I_off`], [#verdict_badge("PASS")],
  [`P16`], [`J304`], [`TE 1-1734248-5` + `SC1223` (`IMX708`)], [`CAM_3V3`], [`2-lane CSI-2`, `0x1A`/`0x0C`, origami FFC], [#verdict_badge("PASS")],
  [`P16`], [`U319/D306`], [`TPS61052DRCT` + `XQEAWT-4000K-1A`], [`+3V3_SYS`], [`I2C_PWR` `0x33`, `L304 = 2.2 µH`, `<=300 mA`], [#verdict_badge("PASS")],
  [`P17`], [`SW300–305`], [`6× EVQP7A01P` + `6× ESD441DPYR`], [`+3V3_MCU` / `AON`], [`1 kΩ/100 nF` RC, `±30 kV` IEC ESD], [#verdict_badge("PASS")],
  [`P18`], [`U320`], [`LIS2DTW12TR` 3-Axis Accel + Temp], [`+3V3_MCU`], [`I2C_SENS` `0x18`, `IRQ28-DS`, `50 nA` PD], [#verdict_badge("PASS")],
  [`P18`], [`U321`], [`OPT4001DTSR` Ambient Light Sensor], [`+3V3_MCU`], [`I2C_SENS` `0x44`, `IRQ16`, Poron seal], [#verdict_badge("PASS")],
  [`P18`], [`U322/D312`], [`DRV5032FADBZR` Hall + `ESD441DPYR`], [`+3V3_MCU`], [`COVER_INT_N` (`IRQ20-DS`), `1.6 µA` (`20 Hz`)], [#verdict_badge("PASS")],
) <tab-ch6-master-matrix>

// ============================================================================
// SECTION 6.1 — SHEET P15: WI-FI 6 / BLE 5.3 RADIO & BILATERAL ISOLATION
// ============================================================================
== Sheet P15 (`radio_esp32`): Wi-Fi 6 / BLE 5.3 Radio Subsystem

=== `U309` — ESP32-C6-WROOM-1-N8 Wi-Fi 6 & BLE 5.3 Co-Processor

#chip_header(
  "U309",
  "ESP32-C6-WROOM-1-N8",
  "IEEE 802.11ax (Wi-Fi 6), Bluetooth 5.3 LE & 802.15.4 Wireless Module with 8 MB Flash and PCB Antenna",
  "radio_esp32.kicad_sch",
  15,
  "+3V3_RADIO (3.0–3.6 V, Switched)",
  "Peripherals:XCVR_ESP32-C6-WROOM-1-N8 (18.0×25.5 mm)",
  "VERIFIED PASS",
)

*Plain-English Purpose & System Role.* `U309` serves as the dedicated wireless network co-processor for book-store synchronization, OTA firmware updates, web-radio streaming, and BLE accessory control using Espressif's `ESP-Hosted` SDIO architecture. Because an e-reader spends `>95%` of its operating life reading offline, `U309` is placed on an independently switched `+3V3_RADIO` island behind `U310` so that airplane/reading mode cuts radio quiescent draw to exact zero (`< 1 µA` switch leakage) with zero parasitic back-powering through any SDIO, UART, or control pin.

#chip_signal_flow(
  caption: [Pin-level signal provenance for `U309` (`ESP32-C6-WROOM-1-N8`, Sheet P15) traced across all isolation bridges to host `U1` (`RA8P1`, Sheet P02/P05).],
  (
    ([`2` / `+3V3_RADIO`], [`PWR`], [`U310.A1/B1` (`TPS22964C`, P15); `C340/C345` `10 µF`, `C341/C343/C346/C366` `100 nF`], [`3.3 V`, `500 mA` peak TX budget]),
    ([`1, 28, 29` / `GND`], [`GND`], [`GND` plane (`28` perimeter + `3×3` central thermal array `pad 29` w/ `12× Ø0.25 mm` vias)], [Solid `In1` RF ground return]),
    ([`3` / `C6_EN`], [`IN`], [`U324.4` (`SN74LVC1G07` OD, P15); `R334` `10 kΩ` PU, `C344` `1 µF`; `J303.6`, `TP312`], [`+3V3_RADIO`, `τ = 10 ms` RC reset]),
    ([`4` (`IO4`) / `C6_UART_RTS`], [`IN`], [`U315.12` (`TXU0304` `B2Y`, P15) `<-` `U1.N2` (`P604` `CTS_RTS0_B`, P02)], [`SDIO strap bit 0` (FW LOW `>=3 ms`!)]),
    ([`5` (`IO5`) / `C6_UART_CTS`], [`OUT`], [`U314.9` (`TMUX1511`, P15) `->` `U1.N1` (`P605` `CTS0_B`, P02); `R377` `10 kΩ` PD], [`SDIO strap bit 1` (`0` default)]),
    ([`10` (`IO8`) / `C6_IO8_STRAP`], [`I/O`], [`R335` `10 kΩ` PU to `+3V3_RADIO` (P15)], [Boot strap = HIGH (SPI/DL valid)]),
    ([`15` (`IO9`) / `C6_IO9_BOOT`], [`I/O`], [`R336` `10 kΩ` PU; `R373` `470 Ω` `<-` `U315.11` `<-` `U1.P4` (`P601`); `J303.5`], [HIGH = SPI boot, LOW = ROM DL]),
    ([`23` (`IO15`) / `C6_IO15_STRAP`], [`I/O`], [`R337` `10 kΩ` PU to `+3V3_RADIO` (P15)], [ROM log print enabled on `TXD0`]),
    ([`16` (`IO18`) / `C6_SDIO_CMD`], [`I/O`], [`R338` `47 kΩ` PU; `U313.6/5` (`TMUX1511`, P15) `<->` `U1.C14` (`PD04` `SD0CMD_C`)], [4-bit `SDHI0` command]),
    ([`17` (`IO19`) / `C6_SDIO_CLK`], [`IN`], [`U313.3/2` (`TMUX1511`, P15) `<-` `U1.C16` (`PD05` `SD0CLK_C`)], [`SDHI0` clock (up to `50 MHz`)]),
    ([`18..21` (`IO20..23`) / `D0..D3`], [`I/O`], [`R339–R342` `47 kΩ` PU; `U313`/`U314` `<->` `U1.C15/B17/B16/E8` (`PD03..01`, `P111`)], [4-bit `SDHI0` data + `D1` IRQ]),
    ([`24` (`RXD0/IO17`) / `C6_RXD0`], [`IN`], [`R372` `470 Ω` `<-` `U315.13` `<-` `U1.P1` (`P603` `TXD0_B`); `J303.4`], [Service/AT/flash UART RX]),
    ([`25` (`TXD0/IO16`) / `C6_TXD0`], [`OUT`], [`U315.10/5` `->` `U1.P2` (`P602` `RXD0_B`); `J303.3`], [Service/AT/flash UART TX]),
    ([`26` (`IO3`) / `C6_HANDSHAKE`], [`I/O`], [`U316.1/2` (`TS5A3166`, P15) `<->` `U1.F17` (`P705`, P02)], [`ESP-Hosted` flow handshake]),
    ([`27` (`IO2`) / `C6_DATA_READY`], [`OUT`], [`U314.13/14` (`TMUX1511`, P15) `->` `U1.G13` (`P704` `IRQ26`, P02)], [`ESP-Hosted` RX data-ready IRQ]),
  ),
)

#chip_figure_pair(
  "assets/sch_crops/sch_U309.png",
  [Live schematic crop of `U309` (`ESP32-C6-WROOM-1-N8`, Sheet P15) showing `EN` RC delay, `IO8/9/15` straps, `47 kΩ` SDIO pull-ups, and `IO4/IO5` UART flow pins.],
  "assets/ds_periph/ds_esp32c6_wroom1_pinout.png",
  [Official Espressif `ESP32-C6-WROOM-1` Datasheet Fig. 3-1 pin layout (top view) and `18.0 × 6.73 mm` PCB antenna keep-out boundary.],
  caption: [Pin-for-pin verification of `U309` (`ESP32-C6-WROOM-1-N8`) schematic connections against the official Espressif module pinout.],
)

#chip_figure_single(
  "assets/ds_periph/ds_esp32c6_antenna_keepout.png",
  [Official Espressif `ESP32-C6` Hardware Design Guidelines Fig. 25 mandatory `>= 15 mm` side keep-out / PCB cutout geometry enforced around `U309`'s `18.0 × 6.73 mm` PCB meander antenna (peripheral schematic Fig. 9-1 cross-checked against `R334`/`C344` and `R335–R337`).],
  tag: "VENDOR DATASHEET REFERENCE — ESPRESSIF HDG FIG. 25 RF KEEPOUT",
  max_height: 2.35in,
)

#math_proof_box("U309 Reset Timing, RF TX Transient Droop & Mandatory IO4/IO5 SDIO Strapping Proof", [
  1. *Power-On Reset RC Delay (`R334 = 10 kΩ`, `C344 = 1.0 µF` X5R):* Espressif specifies `t_EN >= 50 µs` after `3V3` reaches `3.0 V` (`V_IH(EN) = 0.75 · V_DD = 2.475 V`). Accounting for `~18%` DC-bias capacitance reduction on `GRM155R61C105KA12D` (`16 V` `0402` X5R at `2.5 V`, `C_eff ≈ 0.82 µF`):
     $ tau_"EN" = R_(334) dot C_"eff" = 10" k"Omega times 0.82" µF" = 8.20" ms", quad t_"EN" = -tau_"EN" ln(1 - 0.75) = 11.4" ms" >> 50" µs" $
     Even under worst-case `±10%` capacitance and `±1%` resistance tolerances, `t_EN >= 10.1 ms`, ensuring full rail stabilization and clean `RADIO_PG` (`1.095 ms`) de-assertion prior to chip release.
  2. *Peak RF TX Supply Droop (`802.11b/ax` TX Burst):* `ESP32-C6` datasheet peak TX draw is `382 mA` typical (`500 mA` design budget). Local bulk storage combines `C340 + C345 = 20 µF` (`16 V` `0805` X7R, `~16 µF` effective at `3.3 V`) plus five `100 nF` `0402` X7R high-frequency bypasses (`C341, C343, C346, C366, C382`). Across `U310` (`R_on = 13.8 mΩ` typ / `27 mΩ` max), DC droop at `500 mA` is $Delta V_"DC" = 0.50" A" times 13.8" m"Omega = 6.9" mV"$ typ (`13.5 mV` max). During a `2 µs` PA turn-on transient before upstream buck response:
     $ Delta V_"trans" approx (I_"TX,pk" dot Delta t) / C_"eff" = (0.50" A" times 2" µs") / (16.5" µF") = 60.6" mV" => V_"RADIO,min" >= 3.30 - 0.068 = 3.23" V" > 3.00" V" $
  3. *Boot & SDIO Timing Strapping Contract (Espressif `ESP32-C6` Datasheet Table 4-4):*
     - *Boot Mode (`IO8`, `IO9`, `IO15`):* `R335 = 10 kΩ` (`IO8 = 1`), `R336 = 10 kΩ` (`IO9 = 1` default SPI boot; `U1.P4` or `J303.5` drives `IO9 = 0` for UART ROM download), `R337 = 10 kΩ` (`IO15 = 1` ROM log enabled).
     - *SDIO Clock-Edge Strapping (`IO4/MTMS` & `IO5/MTDI` — Critical Firmware Contract):* At `C6_EN` rising edge, `ESP32-C6` latches `{MTMS (IO4), MTDI (IO5)}` to configure SDIO slave sampling/driving edges (`00` = falling-edge sample / falling-edge drive, default standard mode; `11` = rising/rising). In `ereader_rev1`, `IO5` (`C6_UART_CTS`) is pulled strictly `LOW` by `R377 = 10 kΩ` to `GND`, while `IO4` (`C6_UART_RTS`) is driven by `U315.12` (`B2Y`) from `RADIO_UART_RTS` (`U1.N2` `P604`, pulled `LOW` by `R346 = 100 kΩ` at reset). *Firmware MUST hold `RADIO_UART_RTS = LOW` (`0`) for `>= 3 ms` across the `C6_EN` rising edge* so `U309` deterministically latches `{IO4, IO5} = 00` (`fall/fall`) on every cold or warm radio wake!
])

#testability_footprint_box(
  [
    `TP310` (`+3V3_RADIO`, `3.30 V`), `TP311` (`RADIO_PG`, `3.30 V` after `1.095 ms`), `TP312` (`C6_EN`, `3.30 V` after `~11 ms`), `TP319` (`GND` reference pad), plus `J303` (`1×6` exposing `GND`, `+3V3_RADIO`, `TXD0`, `RXD0`, `IO9`, `C6_EN`). All TPs are `1.0 mm` copper pads (`exclude_from_bom`).
  ],
  [
    Custom verified `Peripherals:XCVR_ESP32-C6-WROOM-1-N8`: `18.0 × 25.5 mm` body, `19.50 × 26.00 mm` courtyard, `28` perimeter castellated pads (`1.50 × 0.90 mm` on `1.27 mm` pitch -> `0.37 mm` gap), plus `pad 29` central thermal GND (`3×3` `0.80 × 0.80 mm` pads at `1.25 mm` pitch stitched with `12× Ø0.25 mm` drill / `Ø0.45 mm` copper vias).
  ],
  [
    Embedded `"*.Cu"` keep-out polygon `18.0 × 6.73 mm` (`X ∈ [-9.0, +9.0]`, `Y ∈ [-12.75, -6.02]`) prohibits copper, traces, vias, and pours on all 8 layers under the PCB meander antenna. Per Espressif HDG Fig. 25, PCB layout enforces `>= 15 mm` side clearance / board-edge cutout along the antenna tip; V3.6b unibody enclosure places `U309` wholly inside the `100%` dielectric PPS/LCP RF crown (`Y >= +63.50 mm`, zero aluminum shielding over the antenna).
  ],
)

=== `U310` — TPS22964CYZPT Radio Domain Load Switch

#chip_header(
  "U310",
  "TPS22964CYZPT",
  "5.5 V, 3 A, 13.8 mΩ Ultra-Small Controlled-Slew-Rate Load Switch with Quick Output Discharge (QOD)",
  "radio_esp32.kicad_sch",
  15,
  "+3V3_SYS -> +3V3_RADIO (3.3 V, 3 A max)",
  "Package_BGA:Texas_DSBGA-6_0.9x1.4mm_Layout2x3_P0.5mm",
  "VERIFIED PASS",
)

*Plain-English Purpose & System Role.* `U310` acts as the solid-state main breaker between the always-active `+3V3_SYS` digital trunk and the `+3V3_RADIO` power island. When `WIFI_PWR_EN` (`U1.F16/P707`) is de-asserted (default `LOW` via `R330 = 10 kΩ`), `U310` completely disconnects `U309` and engages its internal `273 Ω` typ (`325 Ω` max, TI `SLVSBS6A`) QOD FET to bleed `+3V3_RADIO` cleanly to `0 V`, guaranteeing deterministic cold-boot resets and `0 µA` radio sleep current.

#chip_signal_flow(
  caption: [Pin-level provenance for `U310` (`TPS22964CYZPT`, Sheet P15).],
  (
    ([`A2, B2` / `+3V3_SYS`], [`IN`], [`U221` (`TPS62933` `3 A` buck, P11); `C339` `10 µF/16V` `0805` X7R input cap], [`3.30 V` trunk (`<= 5.5 V` rated)]),
    ([`A1, B1` / `+3V3_RADIO`], [`OUT`], [`U309.2`, `U311.4`, `U312.5`, `U313/U314.16`, `U315.14`, `U324.5`, `J303.2`, `TP310`], [`3.30 V` switched island (`C340` `10 µF`)]),
    ([`C2` / `WIFI_PWR_EN`], [`IN`], [`U1.F16` (`P707`, P02); `R330` `10 kΩ` PD to `GND` (P15)], [Active-HIGH (`V_IH >= 1.2 V`), OFF at reset]),
    ([`C1` / `GND`], [`GND`], [Solid `GND` reference plane (`TP319` local)], [Internal `273 Ω` typ (`325 Ω` max) QOD return]),
  ),
)

#chip_figure_pair(
  "assets/sch_crops/sch_U310.png",
  [Live schematic crop of `U310` (`TPS22964CYZPT`, Sheet P15) with `C339/C340` `10 µF` bulk caps and `R330 = 10 kΩ` pull-down on `WIFI_PWR_EN`.],
  "assets/ds_periph/ds_tps22964c_app.png",
  [Official TI `TPS22964C` Datasheet Fig. 41 typical application circuit (paired `VIN`/`VOUT` bumps and `C_IN >= C_OUT` guideline).],
  caption: [Schematic vs. TI datasheet verification of `U310` (`TPS22964CYZPT`).],
)

#math_proof_box("U310 Conduction Drop, Inrush Current & QOD Discharge Time (TI SLVSBS6A)", [
  - *Conduction Drop & Power Dissipation:* Per TI `SLVSBS6A` (p. 3–6) at `V_IN = 3.30 V`, typical `R_on = 13.8 mΩ` (`22 mΩ` max at `25 °C`; `27 mΩ` max across full temperature). At the `500 mA` Wi-Fi TX peak budget:
    $ Delta V_"on,max" = 0.50" A" times 27" m"Omega = 13.5" mV" quad (0.41%), quad P_"diss,max" = (0.50)^2 times 0.027 = 6.75" mW" $
    With $R_(theta"JA") = 132.0" °C/W"$ (DSBGA-6, `SLVSBS6A`), junction rise is $Delta T_J = 0.89" °C"$ (`6×` continuous current margin against the `3.0 A` rating).
  - *Inrush & QOD Discharge:* Controlled turn-on rise time (`t_R = 715 µs` typ at `3.3 V`) charging $C_"load,eff" approx 17" µF"$ (`C340 + C345` + `100 nF` bypasses) limits inrush to $I_"inrush" = C_"load,eff" dot Delta V / t_R approx 17" µF" times 3.3" V" / 715" µs" = 78.5" mA"$ — well inside the `3.0 A` switch rating and `U221` headroom. On disable, the internal $R_"PD(QOD)" = 273" "Omega$ typ (`325 Ω` max) discharges `+3V3_RADIO` with $tau_"QOD" = 273" "Omega times 17" µF" = 4.64" ms"$ (`< 0.1 V` in `16.2 ms` typ / `19.3 ms` max).
])

#testability_footprint_box(
  [Probe `TP211` (`+3V3_SYS`, P11) vs. `TP310` (`+3V3_RADIO`, P15) while toggling `WIFI_PWR_EN` to verify `< 14 mV` drop under TX load and `< 20 ms` QOD decay (`< 0.1 V`; `16.2 ms` typ / `19.3 ms` max) on disable.],
  [`Texas_DSBGA-6_0.9x1.4mm_Layout2x3_P0.5mm` (`0.50 mm` ball pitch, `0.25 mm` NSMD pads). Compatible with `JLC08161H-3313` `0.09/0.10 mm` trace/space and `0.20 mm` POFV micro-vias.],
  [Keep `C339` (`10 µF`) and `C340` (`10 µF`) within `<= 2.0 mm` of balls `A2/B2` and `A1/B1` using wide (`>= 0.5 mm`) copper pours to minimize inductance during `ESP32-C6` PA bursts.],
)

=== `U311` — TPS389001DSET Precision `+3V3_RADIO` Voltage Supervisor

#chip_header(
  "U311",
  "TPS389001DSET",
  [2.09 µA Precision Adjustable Voltage Supervisor (`V_ITN = 1.15 V ±1%`) Generating `RADIO_PG`],
  "radio_esp32.kicad_sch",
  15,
  "+3V3_RADIO (1.5–5.5 V rated)",
  "Package_SON:WSON-6_1.5x1.5mm_P0.5mm",
  "VERIFIED PASS",
)

*Plain-English Purpose & System Role.* `U311` guarantees that *none* of the four radio interface isolation ICs (`U313`, `U314`, `U315`, `U316`) can close until `+3V3_RADIO` has risen strictly above the `ESP32-C6` `3.00 V` minimum supply floor and settled for `> 1.0 ms`. Conversely, if `+3V3_RADIO` is shut down or browns out below `3.048 V`, `U311` instantaneously pulls `RADIO_PG` `LOW`, forcing all twelve MCU-to-radio lines into `I_off` Hi-Z isolation within microseconds.

#chip_signal_flow(
  caption: [Pin-level provenance for `U311` (`TPS389001DSET`, Sheet P15).],
  (
    ([`4` (`VDD`) & `3` (`~MR`)], [`PWR`], [`+3V3_RADIO` (`U310.A1/B1`, P15); dedicated local bypass `C378` `100 nF` at pin 4], [`~MR` tied directly to `VDD` per TI `SLVSD65A` §8.3.2]),
    ([`1` (`SENSE`)], [`IN`], [`R331` (`33 kΩ 0.1%`, `RT0603BRD0733KL`) to `+3V3_RADIO`; `R332` (`20 kΩ 0.1%`, `RT0603BRD0720KL`) to `GND`], [`V_ITN(MON) = 3.0475 V`]),
    ([`5` (`CT`)], [`IN`], [`C342` (`1.0 nF` NP0/C0G, `TDK C1005C0G1H102J050BA`) to `GND`], [`t_PD(r) = 1.095 ms` programmable delay]),
    ([`6` (`~RESET`) / `RADIO_PG`], [`OUT`], [`R333` `10 kΩ` PU to `+3V3_RADIO`; `TP311`; gates `U313/U314` `SEL`, `U315.8` `OE`, `U316.4` `IN`], [Open-drain active-HIGH power-good]),
    ([`2` (`GND`)], [`GND`], [`GND` plane], [Supervisor return]),
  ),
)

#chip_figure_pair(
  "assets/sch_crops/sch_U311.png",
  [Live schematic crop of `U311` (`TPS389001DSET`, Sheet P15) with `0.1%` sense divider `R331/R332`, `C342 = 1 nF` NP0 timer, and local `C378`.],
  "assets/ds_periph/ds_tps389001_app.png",
  [Official TI `TPS3890` (`SLVSD65A`) Fig. 25 typical adjustable-threshold application circuit.],
  caption: [Schematic vs. TI `SLVSD65A` reference verification of `U311` (`TPS389001DSET`).],
)

#math_proof_box("U311 UVLO Threshold Accuracy & Programmable Delay Derivation (TI SLVSD65A Eq. 1–2)", [
  1. *Monitored Threshold (`SLVSD65A` Eq. 2):* With $V_"ITN" = 1.150" V" plus.minus 1.0%$ (`-40..+125 °C`) and `0.1%` thin-film resistors `R331 = 33.0 kΩ`, `R332 = 20.0 kΩ` ($I_"div" = 3.30" V" / 53.0" k"Omega = 62.3" µA" >> 10" nA"$ max `SENSE` leakage):
     $ V_"ITN(MON)" = V_"ITN" (1 + R_(331) / R_(332)) = 1.150 times (1 + 33.0 / 20.0) = 1.150 times 2.65 = 3.0475" V" $
     Worst-case RSS/extreme bounds (`±1.0%` IC + `±0.12%` divider ratio): $V_"ITN(MON)" in [3.013" V", 3.082" V"]$. The lower bound (`3.013 V`) remains strictly above `ESP32-C6` $V_"DD,min" = 3.00" V"$, while the rising release threshold ($V_"ITP(MON)" approx 3.065" V"$ with `0.575%` typ hysteresis per `SLVSD65A` p. 3) retains `235 mV` headroom below `+3V3_RADIO = 3.30 V` (`167 mV` even during a peak RF TX transient).
  2. *Programmable Release Delay (`SLVSD65A` Eq. 1):* Using $C_"CT" = C_(342) = 1.0" nF"$ (`±5%` C0G/NP0, near-zero leakage), $V_"CT" = 1.23" V"$, $I_"CT" = 1.15" µA"$, and $t_"PD(r)(nom)" = 25" µs"$ (`I_DD = 2.09 µA` typ @ `3.3 V`):
     $ t_"PD(r)" = (C_"CT" dot V_"CT") / I_"CT" + t_"PD(r)(nom)" = (1.0 times 10^(-9) times 1.23) / (1.15 times 10^(-6)) + 25" µs" = 1.070" ms" + 0.025" ms" = 1.095" ms" $
     Thus `RADIO_PG` releases the isolation switches `~1.10 ms` after `+3V3_RADIO` stabilizes, and `~10 ms` *before* `C6_EN` ($t_"EN" = 11.4" ms"$) releases `U309` from reset—guaranteeing valid `IO4/IO9` strap states at boot.
])

#testability_footprint_box(
  [`TP311` (`RADIO_PG`) and `TP310` (`+3V3_RADIO`) allow direct dual-channel oscilloscope verification of the `3.065 V` rising threshold and `1.095 ms` delay (`R333 = 10 kΩ` pull-up).],
  [`WSON-6_1.5x1.5mm_P0.5mm` (`DSE0006A`, `1.5 × 1.5 mm`). Dedicated `C378 = 100 nF` bypass added in Wave 2 within `1.5 mm` of pin 4 (`VDD`).],
  [Keep the high-impedance `CT` node (`pin 5` to `C342`) short (`< 2 mm`) and guarded from switching traces to prevent parasitic capacitance or leakage skewing `t_PD(r)`.],
)

=== `U312` (`SN74LVC1G97DBVR`) & `U324` (`SN74LVC1G07DBVR`) — Composite Open-Drain `C6_EN` Reset Gate

#chip_header(
  "U312 / U324",
  "SN74LVC1G97DBVR + SN74LVC1G07DBVR",
  [Hardware Reset AND-Gate (`MCU_RESET_N · RADIO_RESET_REQ_N`) with Contention-Free Open-Drain Buffer],
  "radio_esp32.kicad_sch",
  15,
  "+3V3_RADIO (1.65–5.5 V, I_off & 5.5 V Tolerant)",
  "SOT-23-6 (U312) + SOT-23-5 (U324)",
  "VERIFIED PASS",
)

*Plain-English Purpose & System Role.* `U312` combines the global host reset (`MCU_RESET_N`) and the firmware-controlled `RADIO_RESET_REQ_N` (`U1.E17/P706`) into a single hardware-enforced AND condition so the radio can never run while the `RA8P1` is held in reset, yet firmware can independently reset `U309` without power-cycling `+3V3_RADIO`. `U324` converts `U312`'s push-pull output into a pure open-drain drive on `C6_EN`: this preserves the `R334/C344` RC power-on ramp, eliminates crowbar contention when a bench USB-UART programmer asserts `J303.6` (`C6_EN`) low, and guarantees `I_off` high-impedance when `+3V3_RADIO = 0 V`.

#chip_signal_flow(
  caption: [Pin-level provenance for `U312` (`SN74LVC1G97DBVR`) and `U324` (`SN74LVC1G07DBVR`, Sheet P15).],
  (
    ([`U312.1` (`IN1/B`)], [`IN`], [`GND` (configures `Y = IN2 · IN0` 2-input AND per TI `SCES416O`)], [Fixed `0` MUX-select input]),
    ([`U312.3` (`IN0/A`)], [`IN`], [`MCU_RESET_N` (`U2.6` P04, `U1.D5` P02, `TP8`); `R343` `100 kΩ` PU to `+3V3_MCU`], [`5.5 V`-tolerant `I_off` input]),
    ([`U312.6` (`IN2/C`)], [`IN`], [`RADIO_RESET_REQ_N` (`U1.E17` `P706`, P02); `R344` `100 kΩ` PD to `GND`], [LOW at reset -> holds `C6_EN` LOW]),
    ([`U312.4` -> `U324.2`], [`INT`], [`Net-(U312-Y)` linking `U312.4` (`Y`) directly to `U324.2` (`A`)], [`+3V3_RADIO` local logic]),
    ([`U324.4` (`Y`, OD)], [`OUT`], [`C6_EN` (`U309.3`, `R334` `10 kΩ` PU, `C344` `1 µF`, `J303.6`, `TP312`)], [Open-drain (`24 mA` sink, `I_off`)]),
    ([`U312.5` & `U324.5`], [`PWR`], [`+3V3_RADIO` (bypassed locally by `C343` / `C366` `100 nF`)], [Zero back-power when radio OFF]),
  ),
)

#chip_figure_pair(
  "assets/sch_crops/sch_U312.png",
  [Live schematic crop of `U312` (`SN74LVC1G97DBVR`, Sheet P15) wired as `IN1=GND`, `IN0=MCU_RESET_N`, `IN2=RADIO_RESET_REQ_N`.],
  "assets/ds_periph/ds_sn74lvc1g97_app.png",
  [Official TI `SN74LVC1G97` (`SCES416O`) Fig. 8-1 configurable logic application reference (`Y = C·A + !C·B`).],
  caption: [Logic configuration verification of `U312` (`SN74LVC1G97DBVR`, Sheet P15).],
)

#chip_figure_pair(
  "assets/sch_crops/sch_U324.png",
  [Live schematic crop of `U324` (`SN74LVC1G07DBVR`, Sheet P15) providing open-drain `C6_EN` output into `R334/C344` and `J303.6`.],
  "assets/ds_periph/ds_sn74lvc1g07_app.png",
  [Official TI `SN74LVC1G07` §8.2 open-drain buffer application schematic.],
  caption: [Open-drain contention-free reset stage verification of `U324` (`SN74LVC1G07DBVR`, Sheet P15).],
)

#math_proof_box("U312/U324 Boolean Verification & Open-Drain Discharge Margin", [
  Per TI `SCES416O` Table 4-1 (`Pin 1 = B`, `Pin 3 = A`, `Pin 6 = C`), the internal 2:1 multiplexer evaluates $Y = overline(C) dot B + C dot A$. With `B (Pin 1) = GND = 0`:
  $ Y_("U312") = "RADIO_RESET_REQ_N" and "MCU_RESET_N" $
  When either signal is `LOW`, `U324` sinks `C344` (`1 µF`) through its `24 mA` open-drain NFET ($R_"OL" <= 0.55" V" / 24" mA" approx 23" "Omega$), pulling `C6_EN` below `0.8 V` in `< 35 µs` while steady-state pull-up sink current is only `3.3 V / 10 kΩ = 0.33 mA` (`1.4%` of rating). Because both `U312` and `U324` are `I_off`-rated (`<= ±10 µA` at `V_CC = 0 V`, `V_I = 3.3 V`), an active `MCU_RESET_N = 3.3 V` cannot back-power `+3V3_RADIO` when `U310` is OFF.
])

#testability_footprint_box(
  [`TP312` (`C6_EN`) and `TP8` (`MCU_RESET_N`, P04) verify the composite AND interlock; shorting `J303.6` to `J303.1` (`GND`) safely resets `U309` without back-driving `U312`.],
  [Standard JEDEC `SOT-23-6` (`DBV0006A`) for `U312` and `SOT-23-5` (`DBV0005A`) for `U324` (`0.95 mm` lead pitch, ample solder-mask dam margin).],
  [Place `U312`, `U324`, `R334`, and `C344` clustered beside `U309.3` (`EN`) and `J303` to keep the high-impedance RC reset node `< 6 mm` long.],
)

=== `U313` & `U314` — Dual `TMUX1511RSVR` Bilateral `I_off` SDIO & Control Switches

#chip_header(
  "U313 / U314",
  "2× TMUX1511RSVR",
  [4-Channel 1:1 SPST Powered-Off-Protected Analog/Digital Switches (`3 GHz`, `2 Ω` typ / `4.5 Ω` max `R_on`, `3.3 pF`)],
  "radio_esp32.kicad_sch",
  15,
  "+3V3_RADIO (Powered-Off Protected to 3.6 V)",
  "Package_DFN_QFN:UQFN-16_1.8x2.6mm_P0.4mm",
  "VERIFIED PASS",
)

*Plain-English Purpose & System Role.* `U313` and `U314` provide eight bidirectional, zero-direction-pin `I_off` isolation channels across the `+3V3_MCU` <-> `+3V3_RADIO` power boundary, covering the entire 6-wire `SDHI0` 4-bit SDIO bus (`CLK`, `CMD`, `D0–D3`) plus `UART_CTS` and `DATA_READY`. Powered from `+3V3_RADIO` and gated by `RADIO_PG`, they automatically open into `> 100 MΩ` Hi-Z ($I_"POFF" <= plus.minus 2" µA/pin"$ per TI `SCDS390B` with `3.3 V` on MCU pins and `V_DD = 0 V`) whenever Wi-Fi is off, completely preventing ESD-diode back-powering of `U309`.

#chip_signal_flow(
  caption: [Complete 8-channel bidirectional provenance for `U313` and `U314` (`2× TMUX1511RSVR`, Sheet P15).],
  (
    ([`U313.2 <-> 3`], [`I/O`], [`U1.C16` (`PD05` `RADIO_SDIO_CLK`) `<->` `U309.17` (`IO19` `C6_SDIO_CLK`)], [`SDHI0` clock (no PU)]),
    ([`U313.5 <-> 6`], [`I/O`], [`U1.C14` (`PD04` `RADIO_SDIO_CMD`) `<->` `U309.16` (`IO18` `C6_SDIO_CMD`, `R338` `47 kΩ`)], [`SDHI0` command]),
    ([`U313.10 <-> 9`], [`I/O`], [`U1.C15` (`PD03` `RADIO_SDIO_D0`) `<->` `U309.18` (`IO20` `C6_SDIO_D0`, `R339` `47 kΩ`)], [`SDHI0` data bit 0]),
    ([`U313.14 <-> 13`], [`I/O`], [`U1.B17` (`PD02` `RADIO_SDIO_D1`) `<->` `U309.19` (`IO21` `C6_SDIO_D1`, `R340` `47 kΩ`)], [`SDHI0` data bit 1 / IRQ]),
    ([`U314.2 <-> 3`], [`I/O`], [`U1.B16` (`PD01` `RADIO_SDIO_D2`) `<->` `U309.20` (`IO22` `C6_SDIO_D2`, `R341` `47 kΩ`)], [`SDHI0` data bit 2]),
    ([`U314.5 <-> 6`], [`I/O`], [`U1.E8` (`P111` `RADIO_SDIO_D3`) `<->` `U309.21` (`IO23` `C6_SDIO_D3`, `R342` `47 kΩ`)], [`SDHI0` data bit 3]),
    ([`U314.10 <-> 9`], [`I/O`], [`U1.N1` (`P605` `RADIO_UART_CTS`) `<->` `U309.5` (`IO5` `C6_UART_CTS`, `R377` `10 kΩ` PD)], [UART flow / SDIO strap]),
    ([`U314.14 <-> 13`], [`I/O`], [`U1.G13` (`P704` `RADIO_DATA_READY`) `<->` `U309.27` (`IO2` `C6_DATA_READY`)], [`IRQ26` hosted RX interrupt]),
    ([`SEL (1,4,11,15)`], [`IN`], [`RADIO_PG` (`U311.6`, `TP311`, `R333` `10 kΩ` PU to `+3V3_RADIO`)], [Closes only when `V > 3.06 V`]),
    ([`VDD (16)` / `GND (8)`], [`PWR`], [`+3V3_RADIO` w/ dedicated local bypasses `C379` (`U313.16`) & `C380` (`U314.16`) `100 nF`], [Added in Wave 2 cleanup]),
  ),
)

#chip_figure_pair(
  "assets/sch_crops/sch_U313.png",
  [Live schematic crop of `U313` (`TMUX1511RSVR`, Sheet P15) isolating `SDIO_CLK/CMD/D0/D1` with `RADIO_PG` control and local `C379`. (`U314` `sch_U314.png` mirrors identical topology for `D2/D3/CTS/DRDY` with `C380`.)],
  "assets/ds_periph/ds_tmux1511_app.png",
  [Official TI `TMUX1511` Datasheet Fig. 8-1 SPI/SDIO/GPIO powered-off isolation reference.],
  caption: [Bilateral `I_off` SDIO switch verification of `U313`/`U314` (`TMUX1511RSVR`).],
)

#math_proof_box("U313/U314 High-Speed SDIO Bandwidth, RC Delay & Powered-Off Leakage Proof (TI SCDS390B)", [
  - *Signal Integrity at `50 MHz` SDIO High-Speed:* Per TI `SCDS390B` (p. 1, 6–7), each `TMUX1511` channel exhibits $R_"on" = 2.0" "Omega$ typical (`4.5 Ω` max) and $C_"on" = 3.3" pF"$ (`-3 dB` bandwidth `3 GHz`, `60×` the `50 MHz` SDIO fundamental). With a `15 pF` combined PCB + `ESP32-C6` pin load:
    $ t_"pd,sw" approx R_"on" dot (C_"on"/2 + C_"load") = 2.0" "Omega times 16.7" pF" = 33.4" ps" quad (0.17%" of a "20" ns SDIO period") $
    Channel-to-channel $Delta R_"on" <= 0.15" "Omega$ yields `< 5 ps` intra-bus skew across `CLK/CMD/D0–D3`.
  - *Powered-Off Isolation:* When `+3V3_RADIO = 0 V`, TI `TMUX1511` (`SCDS390B`) powered-off protection blocks conduction up to `3.6 V` with $I_"POFF" <= plus.minus 2" µA"$ per pin (`<= 16 µA` aggregate worst-case across 8 channels, `< 0.1 µA` typ at `25 °C`), guaranteeing `0 V` parasitic voltage on `+3V3_RADIO`.
])

#testability_footprint_box(
  [Verify `RADIO_PG` at `TP311` (`0 V` when `WIFI_PWR_EN = 0`, `3.30 V` when enabled) and confirm `+3V3_RADIO` at `TP310` remains `< 5 mV` while `RA8P1` drives `SDHI0` pins HIGH with Wi-Fi OFF.],
  [`UQFN-16_1.8x2.6mm_P0.4mm` (`RSV0016A`, `0.40 mm` pitch). Local `100 nF` `0402` decouplers `C379` (`U313.16`) and `C380` (`U314.16`) sit directly beside pin 16.],
  [Match trace lengths of `RADIO_SDIO_CLK`, `CMD`, and `D0–D3` to within `±2.5 mm` (`±16 ps`) across `U313`/`U314` over unbroken `In1` `GND`, keeping `U313`/`U314` outside the `U309` RF keep-out zone.],
)

=== `U315` (`TXU0304PWR`) & `U316` (`TS5A3166DBVR`) — UART/Boot `I_off` Translator & `RADIO_PG`-Gated Handshake Switch

#chip_header(
  "U315 / U316",
  "TXU0304PWR + TS5A3166DBVR",
  [4-Bit Fixed-Direction `I_off` Schmitt Translator (`3× A->B`, `1× B->A`) + `0.9 Ω` SPST `RADIO_PG`-Gated Switch],
  "radio_esp32.kicad_sch",
  15,
  "+3V3_MCU <-> +3V3_RADIO (U315 Dual-Supply I_off; U316 Single-Supply +3V3_MCU)",
  "TSSOP-14 (U315) + SOT-23-5 (U316)",
  "VERIFIED PASS",
)

*Plain-English Purpose & System Role.* `U315` translates and isolates the unidirectional UART/flashing control lines (`TX`, `RTS`, `BOOT` from `U1` to `U309`; `TXD0` from `U309` to `U1`) with true dual-supply `V_CC`-disconnect `I_off` isolation and Schmitt-trigger inputs. Crucially, `470 Ω` series protection resistors (`R372` on `B1Y -> C6_RXD0` and `R373` on `B3Y -> C6_IO9_BOOT`) let an external bench USB-UART tool plugged into `J303` safely overdrive `C6_RXD0` and `C6_IO9_BOOT` without fighting `U315`'s active CMOS outputs. `U316` (`TS5A3166DBVR`, TI `SCDS186E`) provides the ninth bidirectional channel for `RADIO_HANDSHAKE` (`U1.F17 <-> U309.26`) as a single-supply (`V+ = +3V3_MCU`), `RADIO_PG`-gated analog switch: because `V+` stays continuously powered while `IN = RADIO_PG = 0 V` whenever Wi-Fi is off, `U316` holds the path strictly open with `<= ±20 nA` off-leakage (reserving true dual-supply `I_off` isolation for `U315`).

#chip_signal_flow(
  caption: [Pin-level provenance for `U315` (`TXU0304PWR`) and `U316` (`TS5A3166DBVR`, Sheet P15).],
  (
    ([`U315.1` (`VCCA`)], [`PWR`], [`+3V3_MCU` w/ dedicated local bypass `C381` `100 nF` (P15)], [MCU-side supply]),
    ([`U315.14` (`VCCB`)], [`PWR`], [`+3V3_RADIO` w/ dedicated local bypass `C382` `100 nF` (P15)], [`V_CC = 0 V` forces all outputs Hi-Z]),
    ([`U315.8` (`OE`)], [`IN`], [`RADIO_PG` (`U311.6`, `TP311`, `R333` `10 kΩ` PU to `+3V3_RADIO`)], [Active-HIGH output enable]),
    ([`U315.2 -> 13` (`A1->B1Y`)], [`A->B`], [`U1.P1` (`RADIO_UART_TX`, `R345` `100 kΩ` PU) `->` `R372` `470 Ω` `->` `U309.24`/`J303.4`], [`470 Ω` prevents `J303` contention]),
    ([`U315.3 -> 12` (`A2->B2Y`)], [`A->B`], [`U1.N2` (`RADIO_UART_RTS`, `R346` `100 kΩ` PD) `->` `U309.4` (`IO4`)], [LOW at reset -> SDIO strap `0`]),
    ([`U315.4 -> 11` (`A3->B3Y`)], [`A->B`], [`U1.P4` (`RADIO_BOOT`, `R347` `100 kΩ` PU) `->` `R373` `470 Ω` `->` `U309.15`/`J303.5`], [`470 Ω` allows `J303.5` boot LOW]),
    ([`U315.10 -> 5` (`B4->A4Y`)], [`B->A`], [`U309.25` (`C6_TXD0`, `J303.3`) `->` `U1.P2` (`P602` `RADIO_UART_RX`)], [Service/AT UART return]),
    ([`U316.2 <-> 1` (`COM/NO`)], [`I/O`], [`U1.F17` (`P705` `RADIO_HANDSHAKE`) `<->` `U309.26` (`IO3` `C6_HANDSHAKE`)], [`1.5 Ω` @ `3.3 V`, `RADIO_PG`-gated (`I_OFF <= ±20 nA`)]),
    ([`U316.4` (`IN`) & `5` (`V+`)], [`PWR`], [`IN = RADIO_PG` (`TP311`); `V+ = +3V3_MCU` w/ local `C365` `100 nF`], [Open when `RADIO_PG = 0`]),
  ),
)

#chip_figure_pair(
  "assets/sch_crops/sch_U315.png",
  [Live schematic crop of `U315` (`TXU0304PWR`, Sheet P15) with `R345–R347` bias resistors, `R372/R373 = 470 Ω` overdrive resistors, and local `C381/C382`.],
  "assets/ds_periph/ds_txu0304_app.png",
  [Official TI `TXU0304` Datasheet Fig. 10-1 fixed-direction `3+1` SPI/UART translator application circuit.],
  caption: [Schematic vs. TI datasheet verification of `U315` (`TXU0304PWR`).],
)

#chip_figure_pair(
  "assets/sch_crops/sch_U316.png",
  [Live schematic crop of `U316` (`TS5A3166DBVR`, Sheet P15) isolating `RADIO_HANDSHAKE` with `C365 = 100 nF` bypass.],
  "assets/ds_periph/ds_ts5a3166_app.png",
  [Official TI `TS5A3166` Datasheet Fig. 24 SPST analog switch application reference.],
  caption: [Schematic vs. TI datasheet verification of `U316` (`TS5A3166DBVR`).],
)

#math_proof_box("U315 Bench Overdrive Current Limit & Bias-Network Verification", [
  1. *Safe `J303` Programmer Overdrive (`R372 = R373 = 470 Ω`):* If an external `esptool` adapter on `J303` pulls `C6_IO9_BOOT` or drives `C6_RXD0` to the opposite rail while `U315` is enabled (`RADIO_PG = 1`, `VCCB = 3.30 V`):
     $ I_"overdrive" = (3.30" V") / (470" "Omega + R_"out,TXU") approx (3.30" V") / (490" "Omega) = 6.73" mA" < 12" mA" quad ("TXU0304 rated " I_"O" " @ 3.3 V; abs max 50 mA") $
     Meanwhile, under normal operation, the voltage divider formed by `R373` (`470 Ω`) and `R336` (`10 kΩ` PU on `IO9`) when `U1` drives `RADIO_BOOT = 0 V` produces:
     $ V_"IO9,LOW" = 3.30" V" times (470) / (10000 + 470) = 0.148" V" << V_"IL(max)" = 0.25 dot V_"DD" = 0.825" V" $
     confirming `5.5×` noise-margin headroom for MCU-initiated ROM bootloader entry!
  2. *RC Edge Speed at `2 Mbps` UART:* With `R372 = 470 Ω` driving $C_"in" approx 15" pF"$ (`U309.24` + `J303.4` + trace), $t_r = 2.2 times 470" "Omega times 15" pF" = 15.5" ns" << 500" ns"$ (`2 Mbps` bit cell).
])

#testability_footprint_box(
  [Local `C381`/`C382` (`100 nF` on `U315.1/.14`) and `C365` (`100 nF` on `U316.5`) are all accessible on top copper; `C6_TXD0`, `C6_RXD0`, and `C6_IO9_BOOT` are directly accessible on `J303` pins 3–5.],
  [`TSSOP-14_4.4x5mm_P0.65mm` (`PW0014A`, `0.65 mm` pitch) for `U315`; `SOT-23-5` (`DBV0005A`, `0.95 mm` pitch) for `U316`.],
  [Place `C381`, `C382`, and `C365` within `<= 2.0 mm` of their respective `VCCA`/`VCCB`/`V+` pins; keep `U315`/`U316` outside the `U309` RF antenna keep-out.],
)

=== `J303` — Sullins `GRPB061VWVN-RC` ESP32-C6 UART Service & Flashing Header

#chip_header(
  "J303",
  "GRPB061VWVN-RC (DK: S9014E-06-ND)",
  [1×6 1.27 mm Pitch Vertical Service & Factory-Flashing Header Exposing `C6_EN`, `BOOT` & `UART0`],
  "radio_esp32.kicad_sch",
  15,
  "+3V3_RADIO (3.3 V)",
  "Connector_PinHeader_1.27mm:PinHeader_1x06_P1.27mm_Vertical",
  "VERIFIED PASS",
)

*Plain-English Purpose & System Role.* `J303` provides direct factory programming, RF regulatory certification (`ESP-RF-Test-Tool`), and standalone bring-up access to `U309` without needing functional `RA8P1` firmware. Upgraded in Wave 2 from a 5-pin strip to a 6-pin header exposing `C6_EN` on pin 6, `J303` supports standard zero-touch `esptool.py` RTS/DTR auto-reset flashing (`DTR -> IO9`, `RTS -> C6_EN`) while `R372`/`R373` (`470 Ω`) and open-drain `U324` prevent contention with `U1`.

#chip_signal_flow(
  caption: [Pinout and provenance of `J303` (`GRPB061VWVN-RC`, Sheet P15).],
  (
    ([`Pin 1` / `GND`], [`PWR`], [Board `GND` reference plane (`TP319`)], [Adapter ground return]),
    ([`Pin 2` / `+3V3_RADIO`], [`PWR`], [`U310.A1/B1`, `U309.2`, `TP310`], [Reference sense only (do not back-feed if `U310` OFF)]),
    ([`Pin 3` / `C6_TXD0`], [`OUT`], [`U309.25` (`TXD0/GPIO16`), `U315.10` (`B4`)], [`115200`–`2000000 bps` ROM/AT TX]),
    ([`Pin 4` / `C6_RXD0`], [`IN`], [`U309.24` (`RXD0/GPIO17`), `R372` `470 Ω` to `U315.13`], [Safe adapter overdrive (`<= 6.7 mA`)]),
    ([`Pin 5` / `C6_IO9_BOOT`], [`IN`], [`U309.15` (`IO9`), `R336` `10 kΩ` PU, `R373` `470 Ω` to `U315.11`], [Pull LOW across `C6_EN` rise for ROM DL]),
    ([`Pin 6` / `C6_EN`], [`IN`], [`U309.3` (`EN`), `U324.4` (OD), `R334` `10 kΩ`, `C344` `1 µF`, `TP312`], [Contention-free open-drain reset]),
  ),
)

#chip_figure_single(
  "assets/sch_crops/sch_J303.png",
  [Live schematic crop of `J303` (`GRPB061VWVN-RC` `1×6` `1.27 mm` vertical service header, Sheet P15) exposing `GND`, `+3V3_RADIO`, `C6_TXD0`, `C6_RXD0`, `C6_IO9_BOOT`, and `C6_EN`.],
  tag: "LIVE SCHEMATIC CROP — J303 SERVICE HEADER",
  max_height: 2.35in,
)

#testability_footprint_box(
  [Direct plug-in access for `1.27 mm` `1×6` Tag-Connect/dupont bench cable; `TP310` (`+3V3_RADIO`) and `TP312` (`C6_EN`) mirror pins 2 and 6 for oscilloscope triggering.],
  [Standard `PinHeader_1x06_P1.27mm_Vertical` (`0.65 mm` plated thru-hole drill, `0.95 mm` pad, `7.62 × 1.27 mm` span).],
  [Place `J303` outside `U309`'s `18.0 × 6.73 mm` + `15 mm` RF antenna keep-out; keep `>= 4 mm` vertical clearance above PCB inside the enclosure service pocket (or leave unpopulated in sealed production builds as plated test vias).],
)

// ============================================================================
// SECTION 6.2 — SHEET P16: REAR CSI-2 CAMERA, IIC1_CAM ISOLATOR & FLASH LED
// ============================================================================
== Sheet P16 (`camera`): Rear 12 MP CSI-2 Camera & Flash/Torch Subsystem

=== `U317` — TPS7A2033PDBVR Ultra-Low-Noise Camera Supply LDO

#chip_header(
  "U317",
  "TPS7A2033PDBVR",
  [300 mA Ultra-Low-Noise (`7 µVrms` @ `300 mA`), `95 dB` PSRR Fixed `3.3 V` LDO with Active Discharge (`P` Suffix)],
  "camera.kicad_sch",
  16,
  "+5V0_PERIPH -> CAM_3V3 (3.30 V, 300 mA max)",
  "Package_TO_SOT_SMD:SOT-23-5 (DBV0005A)",
  "VERIFIED PASS",
)

*Plain-English Purpose & System Role.* `U317` generates the quiet `CAM_3V3` imaging rail feeding the Raspberry Pi Camera Module 3 (`SC1223`) onboard `2.8 V` analog, `1.8 V` I/O, and `1.05 V` digital LDOs plus its `DW9807` VCM autofocus driver. Sourcing `U317` from `+5V0_PERIPH` (instead of `+3V3_SYS`) provides `1.70 V` of headroom so `U317` maintains its full `95 dB` PSRR (`1 kHz`) and suppresses switching ripple from the upstream buck converters, eliminating horizontal banding noise in low-light `IMX708` raw captures. The `'P'` suffix adds an internal active output discharge FET that pulls `CAM_3V3` cleanly to `0 V` when `CAM_PWR_EN` goes low.

#chip_signal_flow(
  caption: [Pin-level provenance for `U317` (`TPS7A2033PDBVR`, Sheet P16).],
  (
    ([`1` (`IN`)], [`PWR`], [`+5V0_PERIPH` (`U223` `TPS629210` `1 A` buck, P11); `C347` `1 µF/16V` `0402` input cap], [`5.00 V` input (`<= 6.0 V` rated)]),
    ([`2` (`GND`)], [`GND`], [`GND` plane (`TP320` local) with expanded thermal copper pour], [Primary SOT-23-5 heat path]),
    ([`3` (`EN`)], [`IN`], [`CAM_PWR_EN` (`U1.R15` `P415`, P02; also enables `U23` `LT3042` `+1V8_MIPI_HOST` on P03); `R364` `100 kΩ` PD; `R374` `220 kΩ` to `U318`], [OFF by default (`V_EN,HI >= 0.9 V`)]),
    ([`4` (`NC`)], [`NC`], [No connect (`unconnected-(U317-NC-Pad4)`)], [TI `SBVS338H`: float or GND]),
    ([`5` (`OUT`) / `CAM_3V3`], [`OUT`], [`J304.15`, `U318.5`, `R390` (`U328` `EN/VREF2`), `R391/R392` (`3.3 kΩ`), `TP313`, `C348` `1 µF`, `C349/C350` `100 nF`], [`3.30 V ±1.5%`, active discharge]),
  ),
)

#chip_figure_pair(
  "assets/sch_crops/sch_U317.png",
  [Live schematic crop of `U317` (`TPS7A2033PDBVR`, Sheet P16) with `C347/C348 = 1 µF`, `C349/C350 = 100 nF`, and `R364 = 100 kΩ` PD.],
  "assets/ds_periph/ds_tps7a2033_app.png",
  [Official TI `TPS7A20` (`SBVS338H`) Fig. 7-4 typical `1 µF` input/output ceramic application circuit.],
  caption: [Schematic vs. TI `SBVS338H` reference verification of `U317` (`TPS7A2033PDBVR`).],
)

#math_proof_box("U317 Dropout Margin & Mandatory Bursty-Capture Thermal Proof (TI SBVS338H)", [
  1. *Dropout & PSRR Margin:* At $I_"OUT" = 300" mA"$, TI `SBVS338H` specifies $V_"DO,max" = 145" mV"$ (`DBV` package, $V_"OUT" = 3.3" V"$). Operating from $V_"IN" = "+5V0_PERIPH" = 5.00" V"$ gives:
     $ V_"headroom" = V_"IN" - V_"OUT" = 5.00 - 3.30 = 1.70" V" quad (11.7 times V_"DO,max") $
     ensuring the pass transistor stays deep in saturation with full `7 µVrms` noise / `95 dB` PSRR performance.
  2. *SOT-23-5 Thermal Envelope ($R_(theta"JA") = 187.1" °C/W"$, $R_(theta"JB") = 54.4" °C/W"$, $T_"J,max" = 125" °C"$):* Because $V_"drop" = 1.70" V"$ is dissipated linearly in `SOT-23-5`:
     - *Nominal `SC1223` Preview / Still Capture ($I_"nom" = 180"–"200" mA"$):*
       $ P_"nom" = 1.70" V" times 0.200" A" = 0.340" W" => Delta T_"JA" = 0.340 times 187.1 = 63.6" °C" $
       At `T_A = 25 °C`, `T_J = 88.6 °C` (`36.4 °C` margin); at `T_A = 40 °C`, `T_J = 103.6 °C` (`21.4 °C` margin).
     - *Peak HDR + VCM Autofocus Burst ($I_"pk" = 250"–"300" mA"$):*
       $ P_"pk" = 1.70" V" times 0.300" A" = 0.510" W" => Delta T_"JA" = 0.510 times 187.1 = 95.4" °C" $
       At `T_A = 25 °C`, steady-state `T_J = 120.4 °C` (only `4.6 °C` below `125 °C` rated max; would hit thermal foldback at `T_A >= 30 °C` if sustained continuously!).
     - *Mandatory Engineering Mitigation:* (a) PCB layout MUST attach generous solid copper pours (`>= 50 mm²`) and stitched thermal vias to pins 1 (`+5V0_PERIPH`), 2 (`GND`), and 5 (`CAM_3V3`) to pull effective $R_(theta"JA")$ down toward `~110–130 °C/W`; (b) *firmware MUST treat document/photo capture as bursty* (`<= 30 s` continuous `250–300 mA` HDR + VCM bursts, disabling `CAM_PWR_EN` immediately after frame capture, consistent with e-reader camera duty cycles).
])

#testability_footprint_box(
  [`TP313` (`CAM_3V3`, expected `3.30 V ±1.5%` when `CAM_PWR_EN = 1`, `0.00 V` when disabled) and local `TP320` (`GND`) verify active discharge, noise floor, and thermal stability.],
  [`SOT-23-5` (`DBV0005A`, `2.9 × 1.6 mm`, `0.95 mm` pitch). `C347/C348` (`1 µF/16V` `0402`) satisfy TI's `>= 0.47 µF` effective stability minimum (`~0.8 µF` at `3.3–5.0 V`).],
  [Maximize top-layer copper fan-out on pins 1, 2, and 5 with stitched `GND` vias adjacent to pin 2 to lower `R_θJA` below JEDEC high-K `187.1 °C/W`; avoid placing `U317` under thermal insulation.],
)

=== `U318` — SN74LVC1G97DBVR Hardware `CAM_PWUP` Reset Sequencer

#chip_header(
  "U318",
  "SN74LVC1G97DBVR",
  [Schmitt-Trigger Hardware Power-Up Sequencer Enforcing `>= 100 ms` `CAM_PWUP` Hold-Off],
  "camera.kicad_sch",
  16,
  "CAM_3V3 (3.30 V, I_off & 5.5 V Tolerant)",
  "Package_TO_SOT_SMD:SOT-23-6 (DBV0006A)",
  "VERIFIED PASS",
)

*Plain-English Purpose & System Role.* `J304.11` (`CAM_PWUP`) enables the on-module regulators and releases the Sony `IMX708` sensor from hardware reset. Per `specialty_modules.json`, `CAM_PWUP` must stay `LOW` for at least `100 ms` while `CAM_3V3` and `+1V8_MIPI_HOST` (`U23`, P03) stabilize before rising HIGH, and must drop instantaneously if `MCU_RESET_N` asserts. `U318` implements `CAM_PWUP = delayed(CAM_PWR_EN) AND MCU_RESET_N` purely in hardware using an `R374 = 220 kΩ` / `C367 = 1 µF` RC timer feeding its Schmitt-trigger input (`IN0`), preventing brownout glitches without requiring an extra MCU GPIO.

#chip_signal_flow(
  caption: [Pin-level provenance for `U318` (`SN74LVC1G97DBVR`, Sheet P16).],
  (
    ([`1` (`IN1/B`)], [`IN`], [`GND` (configures `Y = IN2 · IN0` 2-input AND per TI `SCES416O`)], [Fixed `0` MUX-select]),
    ([`3` (`IN0/A`)], [`IN`], [`Net-(U318-IN0)` via `R374` (`220 kΩ`) from `CAM_PWR_EN` (`U1.R15`) + `C367` (`1 µF/16V`) to `GND`], [Schmitt-trigger RC delay input]),
    ([`6` (`IN2/C`)], [`IN`], [`MCU_RESET_N` (`U2.6` P04, `U1.D5` P02); `R370` `100 kΩ` PU to `+3V3_MCU`], [Instantaneous global reset kill]),
    ([`4` (`Y`) / `CAM_PWUP`], [`OUT`], [`J304.11` (`PWUP`), `R365` `100 kΩ` PD to `GND`, `TP314`], [`3.30 V` `>= 100 ms` after `CAM_3V3`]),
    ([`5` (`VCC`) & `2` (`GND`)], [`PWR`], [`CAM_3V3` (`U317.5`, bypassed by `C350` `100 nF`) / `GND`], [`I_off` prevents `MCU_RESET_N` back-power]),
  ),
)

#chip_figure_pair(
  "assets/sch_crops/sch_U318.png",
  [Live schematic crop of `U318` (`SN74LVC1G97DBVR`, Sheet P16) showing `R374 = 220 kΩ`, `C367 = 1 µF/16V`, `R365 = 100 kΩ` PD, and `TP314`.],
  "assets/ds_periph/ds_sn74lvc1g97_app.png",
  [Official TI `SN74LVC1G97` (`SCES416O`) Schmitt-trigger configurable AND-gate reference (slow-ramp safe).],
  caption: [Hardware `CAM_PWUP` RC sequencer verification of `U318` (`SN74LVC1G97DBVR`).],
)

#math_proof_box("U318 Hardware >= 100 ms Hold-Off Time Proof (R374 = 220 kΩ, C367 = 1 µF)", [
  When `U1.R15` asserts `CAM_PWR_EN` from `0 V` to `3.30 V`, `U317` brings up `CAM_3V3` within `~0.5 ms`, while `C367` (`GRM155R61C105KA12D`, `1.0 µF ±10%`, `16 V` X5R) charges exponentially through `R374 = 220 kΩ ±1%`. Because `U318` has true Schmitt-trigger inputs (TI `SCES416O` §5.5: at `V_CC = 3.3 V`, $V_"T+" approx 1.63"–"2.04" V"$, $Delta V_T >= 0.53" V"$), slow `220 ms` RC ramps cause zero output chatter or shoot-through oscillation.
  - *Nominal Delay ($C_"eff" approx 0.90" µF"$ at `1.8 V`, $V_"T+,typ" = 1.85" V"$):*
    $ tau_"nom" = 220" k"Omega times 0.90" µF" = 198" ms", quad t_"hold,nom" = -tau_"nom" ln(1 - 1.85 / 3.30) = 162.8" ms" > 100" ms" $
  - *Worst-Case Fast Corner (`R = 217.8 kΩ`, $C_"eff,min" = 0.80" µF"$ incl. `-10%` tol + `-11%` DC bias, $V_"T+,min" = 1.63" V"$ at `3.3 V`):*
    $ t_"hold,min" = -(217.8" k"Omega)(0.80" µF") ln(1 - 1.63 / 3.30) = 118.6" ms" >= 100" ms" $
  - *Power-Down Discharge:* When `CAM_PWR_EN` returns `LOW`, `CAM_3V3` collapses rapidly via `U317`'s active discharge (`< 1 ms`), forcing `CAM_PWUP = 0 V` immediately via `R365 = 100 kΩ` while `C367` discharges through `R374 + R364` ($t_(90%) approx 450" ms"$; firmware enforces `>= 500 ms` off-time before re-enabling camera).
])

#testability_footprint_box(
  [Dual-channel scope capture on `TP313` (`CAM_3V3`) and `TP314` (`CAM_PWUP`) directly measures the `~120–165 ms` monotonic hold-off delay (`R365 = 100 kΩ` guarantees `0.00 V` when OFF).],
  [`SOT-23-6` (`DBV0006A`, `0.95 mm` pitch). `C367` is `0402` (`16 V` rated -> `4.8×` voltage margin on `3.3 V`).],
  [Keep `R374`/`C367` trace to `U318.3` short (`< 3 mm`) and clear of high-speed MIPI CSI-2 differential pairs.],
)

=== `U328` — PCA9306DCUR Zero-Back-Power `IIC1_CAM` Isolator

#chip_header(
  "U328",
  "PCA9306DCUR",
  [Dual Bidirectional Passive Pass-FET I2C Isolator Protecting `IIC1_CAM` (`IMX708` `0x1A` + `DW9807` `0x0C`)],
  "camera.kicad_sch",
  16,
  "+3V3_MCU <-> CAM_3V3 (3.3 V / 3.3 V I_off)",
  "Package_SO:VSSOP-8_2.3x2mm_P0.5mm (DCU0008A)",
  "VERIFIED PASS",
)

*Plain-English Purpose & System Role.* The `RA8P1` controls both the Sony `IMX708` image sensor (`0x1A`) and the `DW9807` VCM autofocus driver (`0x0C`) inside `SC1223` over dedicated hardware bus `IIC1_CAM` (`P512`/`P511`). Without an isolator, host `3.3 V` pull-ups would continuously back-power the unpowered camera module through its internal I2C ESD clamp diodes whenever `CAM_PWR_EN = 0`. `U328` places ultra-low-`R_on` (`3.5 Ω`) pass-FETs in series with `SCL` and `SDA` whose gate bias (`VREF2 = EN`) is fed from `CAM_3V3` via `R390 = 200 kΩ` and `C377 = 100 pF` C0G: when `CAM_3V3 = 0 V`, the pass-FETs open completely (`0 µA` back-powering); when `CAM_3V3 = 3.30 V`, the pass-FETs conduct bidirectionally with `0 V` offset (`V_OL` intact, zero bus lockup!).

#chip_signal_flow(
  caption: [Pin-level provenance for `U328` (`PCA9306DCUR`, Sheet P16).],
  (
    ([`2` (`VREF1`)], [`PWR`], [`+3V3_MCU` (bypassed locally by `C376` `100 nF`, P16)], [Host-side pass-FET reference]),
    ([`3` (`SCL1`) / `CAM_SCL`], [`I/O`], [`U1.P13` (`P512` `SCL1_A*1`, `FMPE = 1`), `R366` `3.3 kΩ` PU to `+3V3_MCU`, `TP328`], [Dedicated `IIC1_CAM` host clock]),
    ([`4` (`SDA1`) / `CAM_SDA`], [`I/O`], [`U1.U15` (`P511` `SDA1_A*1`, `FMPE = 1`), `R367` `3.3 kΩ` PU to `+3V3_MCU`, `TP329`], [Dedicated `IIC1_CAM` host data]),
    ([`6` (`SCL2`) / `CAM_SCL_CON`], [`I/O`], [`J304.13` (`SCL`), `R391` `3.3 kΩ` PU to `CAM_3V3` (P16)], [Isolated camera-side SCL]),
    ([`5` (`SDA2`) / `CAM_SDA_CON`], [`I/O`], [`J304.14` (`SDA`), `R392` `3.3 kΩ` PU to `CAM_3V3` (P16)], [Isolated camera-side SDA]),
    ([`7, 8` (`VREF2`, `EN`)], [`IN`], [`R390` (`200 kΩ`) to `CAM_3V3` + `C377` (`100 pF` C0G, `GRM1555C1H101JA01D`) to `GND`], [TI `SCPS113O` §9.2.1 (`τ = 20 µs`)]),
    ([`1` (`GND`)], [`GND`], [`GND` plane], [Isolator ground]),
  ),
)

#chip_figure_pair(
  "assets/sch_crops/sch_U328.png",
  [Live schematic crop of `U328` (`PCA9306DCUR`, Sheet P16) with `R366/R367` & `R391/R392` (`3.3 kΩ`), `R390 = 200 kΩ`, `C377 = 100 pF`, and `TP328/TP329`.],
  "assets/ds_periph/ds_pca9306_app.png",
  [Official TI `PCA9306` (`SCPS113O`) Fig. 9-1 typical application circuit (`200 kΩ` bias + `EN`/`VREF2` tie).],
  caption: [Schematic vs. TI `SCPS113O` verification of `U328` (`PCA9306DCUR`).],
)

#math_proof_box("U328 IIC1_CAM Sink-Current Budget, Pass-FET Settling & Back-Powering Proof", [
  1. *Combined Low-Level Sink Current (`I_OL`):* `SC1223` integrates an internal `3.3 V <-> 1.8 V` level shifter with `~2.2 kΩ` pull-ups to its `1.8 V` sensor rail alongside our board pull-ups (`R366 = 3.3 kΩ` to `+3V3_MCU` and `R391 = 3.3 kΩ` to `CAM_3V3`). Pulling `SCL`/`SDA` down to `V_OL = 0.40 V`:
     $ I_"OL,total" = (3.30 - 0.40) / (3.3" k"Omega) + (3.30 - 0.40) / (3.3" k"Omega) + (1.80 - 0.40) / (2.2" k"Omega) = 0.879 + 0.879 + 0.636 = 2.39" mA" <= 2.6" mA" $
     On the `RA8P1`, `IIC1` is configured with `ICFER.FMPE = 1` (Fast-Mode Plus `15 mA` sink capability -> `6.2×` margin!), and `IMX708`/`SC1223` `3 mA` standard Fast-Mode drivers remain comfortably within spec.
  2. *`VREF2/EN` Bias Settling (`R390 = 200 kΩ`, `C377 = 100 pF` C0G):* Per TI `SCPS113O` §9.2.1 (matching Wave 2 `C404`/`C514` fixes on P19/P20), `C377` is sized to `100 pF` C0G (`GRM1555C1H101JA01D`, DK `490-5922-1-ND`) rather than `100 nF`, giving:
     $ tau_"EN" = 200" k"Omega times 100" pF" = 20.0" µs" << 100" ms" quad ("CAM_PWUP hold-off") $
     so `U328` settles instantaneously after `CAM_3V3` rises and collapses equally fast on shutdown without holding pass-FETs partially on.
  3. *Fast-Mode `400 kHz` Rise Time:* Effective parallel resistance `R_eq = 3.3 kΩ || 3.3 kΩ = 1.65 kΩ` driving $C_"bus" approx 45" pF"$ yields $t_r = 0.8473 times 1.65" k"Omega times 45" pF" = 62.9" ns" << 300" ns"$.
])

#testability_footprint_box(
  [`TP328` (`CAM_SCL`) and `TP329` (`CAM_SDA`) sit on the host side of `U328` for `400 kHz` protocol decoding (`0x1A` `IMX708` + `0x0C` `DW9807` ACK check); probe `J304.13/14` with `CAM_PWR_EN = 0` to verify `0.00 V` zero-back-power isolation.],
  [`VSSOP-8_2.3x2mm_P0.5mm` (`DCU0008A`, `0.50 mm` pitch). `C377` uses `0402` `50 V` C0G (`15×` derating).],
  [Place `U328`, `R390`, `C377`, and `R391/R392` within `8 mm` of `J304` pins 13–14 to minimize stub capacitance on `IIC1_CAM`.],
)

=== `J304` — TE `1-1734248-5` CSI-2 Receptacle, `SC1223` (`IMX708`) & Origami FFC Route

#chip_header(
  "J304",
  "1-1734248-5 (DK: A101418CT-ND) + RPi SC1223",
  [15-Position 1.0 mm Vertical CSI-2 ZIF Receptacle Mated to Raspberry Pi Camera Module 3 (`IMX708`)],
  "camera.kicad_sch",
  16,
  "CAM_3V3 (3.30 V) + MIPI CSI-2 2-Lane",
  "Peripherals:TE_1-1734248-5_1x15_P1.0mm",
  "VERIFIED PASS",
)

*Plain-English Purpose & System Role.* `J304` provides the standard Raspberry Pi 15-pin, `1.0 mm` pitch vertical ZIF interface connecting the `RA8P1` `VIN0` 2-lane MIPI CSI-2 receiver (`450 MHz` typical lane clock) to an off-the-shelf Raspberry Pi Camera Module 3 (`SC1223`, `11.9 MP` `4608×2592` back-illuminated Sony `IMX708` CMOS sensor, `66°` HFoV `f/1.8` lens, integrated `DW9807` PDAF voice-coil autofocus, and onboard `24.000 MHz` XVCLK oscillator eliminating host MCLK routing). Because `RA8P1` `VIN0` handles CSI-2 capture, clipping, scaling, and `RAW8` passthrough without a hardware Bayer ISP, software demosaic/AE/AWB executes on the `1 GHz` Cortex-M85 + Ethos-U55 pipeline.

#design_rationale(title: "Vendor Datasheet Transparency Notice — Sony IMX708 Bare Sensor", [
  The bare Sony `IMX708` CMOS image sensor electrical datasheet and proprietary PDAF calibration tables are *NDA-restricted* by Sony Semiconductor Solutions and are not publicly redistributable. No bare-die figures are fabricated in this manual: physical, mechanical, and module-level electrical verification below is grounded directly in the official *Raspberry Pi Camera Module 3 Product Brief* (`SC1223`), official *Camera Module 3 Mechanical Drawing*, official *TE Connectivity `1-1734248-5` Customer Drawing (`C-1734248 Rev E1`)*, and the open-source Linux `imx708.c` register contract (`0x1A` sensor / `0x0C` `DW9807` VCM).
])

#chip_signal_flow(
  caption: [Complete 15-pin CSI-2 provenance for `J304` (`TE 1-1734248-5`, Sheet P16) to `U1` (`RA8P1` MIPI PHY) and P16 support silicon.],
  (
    ([`1, 4, 7, 10` / `GND`], [`GND`], [Board `GND` plane (interleaved ground guards between every MIPI differential pair!)], [`100 Ω` coplanar return]),
    ([`2, 3` / `CAM_D0_N/P`], [`IN`], [`U1.U1` (`MIPI_DL0_N`) & `U1.T1` (`MIPI_DL0_P`, P02/P05)], [`100 Ω ±10%` CSI-2 Lane 0]),
    ([`5, 6` / `CAM_D1_N/P`], [`IN`], [`U1.U3` (`MIPI_DL1_N`) & `U1.T3` (`MIPI_DL1_P`, P02/P05)], [`100 Ω ±10%` CSI-2 Lane 1]),
    ([`8, 9` / `CAM_CLK_N/P`], [`IN`], [`U1.U2` (`MIPI_CL_N`) & `U1.T2` (`MIPI_CL_P`, P02/P05)], [`100 Ω ±10%` CSI-2 Clock]),
    ([`11` / `CAM_PWUP`], [`OUT`], [`U318.4` (`SN74LVC1G97` sequencer, P16), `R365` `100 kΩ` PD, `TP314`], [`3.3 V`, `>= 100 ms` hold-off]),
    ([`12` / `NC_XCLK`], [`NC`], [No connect (`SC1223` uses onboard `24.000 MHz` crystal oscillator)], [Host MCLK not required]),
    ([`13` / `CAM_SCL_CON`], [`I/O`], [`U328.6` (`PCA9306`), `R391` `3.3 kΩ` PU to `CAM_3V3` (P16)], [`400 kHz` `IIC1_CAM` (`0x1A`/`0x0C`)]),
    ([`14` / `CAM_SDA_CON`], [`I/O`], [`U328.5` (`PCA9306`), `R392` `3.3 kΩ` PU to `CAM_3V3` (P16)], [`400 kHz` `IIC1_CAM` (`0x1A`/`0x0C`)]),
    ([`15` / `CAM_3V3`], [`PWR`], [`U317.5` (`TPS7A2033`), `C348` `1 µF`, `C349/C350` `100 nF`, `TP313`], [`3.30 V`, `200 mA` nom / `300 mA` pk]),
  ),
)

#chip_figure_pair(
  "assets/sch_crops/sch_J304.png",
  [Live schematic crop of `J304` (`TE 1-1734248-5`, Sheet P16) showing GND-interleaved MIPI CSI-2 pairs, `CAM_PWUP`, isolated `IIC1_CAM`, and `CAM_3V3`.],
  "assets/ds_periph/ds_te_1734248_land.png",
  [Official TE Connectivity `1-1734248-5` customer drawing & recommended `1.0 mm` dual-row SMD PCB land pattern.],
  caption: [Receptacle schematic and land-pattern verification for `J304` (`TE 1-1734248-5`).],
)

#chip_figure_single(
  "assets/ds_periph/ds_rpi_cam3_mech.png",
  [Official Raspberry Pi Camera Module 3 (`SC1223`, Sony `IMX708`) mechanical drawing (`25.0 × 24.0 × 11.5 mm` VCM envelope, `15-pin 1.0 mm` CSI-2 interface; bare `IMX708` datasheet NDA-restricted).],
  tag: "VENDOR MECHANICAL REFERENCE — RPI CAMERA MODULE 3 (SC1223)",
  max_height: 2.40in,
)

#math_proof_box("50–60 mm Wurth Type 2 Dual-45° Origami FFC Route & MIPI CSI-2 Timing Proof", [
  1. *Developable Dual-45° Origami FFC Geometry (V3.6b Enclosure `Part 31`, `mechanical/build_enclosure.py`):* To connect PCB-mounted `J304` (`X = 30.0, Y = 33.0, Z = 8.15 mm`) to the rear-chassis `SC1223` carrier (`X = 44.0, Y = 40.2, Z = 10.60 mm`) with *zero impossible in-plane sideways twists and zero intermediate extender boards*, the `15.6 mm` wide × `0.30 mm` thick FFC executes four strictly developable planar segments:
     - *Seg 1 (`Y-Z` drop at `X = 30.0 mm`):* Straight `-Z` exit from `J304` (`Z = 8.15 -> 6.70 mm`) + `90°` cylindrical bend (`R = 2.50 mm > 8×` flex thickness) onto `Z = 4.20 mm` at `Y = 30.2 mm` (strictly north of battery $Y_"max" = 22.0" mm"$).
     - *Origami Crease 1 (`45°` fold at `(30.0, 30.2, Z = 4.20 -> 4.44 mm)`):* Turns ribbon `90°` cleanly from `-Y` to `+X` inside corridor `Y ∈ [22.4, 38.0 mm]` (clear of flash baffle $Y_"min" = 38.5" mm"$ and battery $Y_"max" = 22.0" mm"$).
     - *Seg 2 (`+X` flat bridge, `14.0 mm`) + Origami Crease 2 (`45°` fold at `(44.0, 30.2, Z = 4.44 -> 4.68 mm)`):* Turns ribbon `90°` cleanly from `+X` to `+Y` (`X ∈ [36.2, 51.8 mm]`, `7.2 mm` east of flash baffle $X_"max" = 29.0" mm"$ and `1.2 mm` above camera pupil).
     - *Seg 3 (`Y-Z` S-bend at `X = 44.0 mm`):* Flat `+Y` run to `Y = 46.2 mm` + `180°` `R = 2.50 mm` bend up to `Z = 9.68 mm` (`0.80 mm` below `SC1223` carrier at `Z = 10.60 mm`) entering the `SC1223` ZIF at `Y = 40.2 mm`.
     - *Exact Unfolded Cable Length:* Computed directly from the watertight B-Rep spine (`w1 + 14.0 + w3`):
       $ L_"spine" = 49.53" mm", quad L_"total" = L_"spine" + 3.00" mm (ZIF insertion tails)" = 52.53" mm" $
       This selects the exact standard off-the-shelf *`50–60 mm` Wurth Elektronik `686715050001` (`50 mm`) or `686715060001` (`60 mm`)* `15-pin, 1.0 mm` pitch, *Type 2 (opposite-side exposed contacts)*, `0.30 mm` thick FFC (note: two `45°` folds plus one `180°` fold preserve pin-1 polarity with opposite-side contacts; verify pin-1 continuity on first article before applying `CAM_3V3`!).
  2. *MIPI CSI-2 `100 Ω` Differential Skew Budget:* At $f_"CLK" = 450" MHz"$ (`900 Mbps/lane` DDR, `UI = 1.11 ns`), MIPI D-PHY allows `<= 0.15 UI = 166 ps` intra-pair skew. On `JLC08161H-3313` microstrip ($v_p approx 165" mm/ns"$), PCB layout holds intra-pair matching to `<= 0.5 mm` (`3.0 ps`) and inter-lane (`CLK` vs `D0/D1`) matching to `<= 2.0 mm` (`12.1 ps`, `> 13×` margin).
])

#testability_footprint_box(
  [`TP313` (`CAM_3V3`), `TP314` (`CAM_PWUP`), `TP328/TP329` (`IIC1_CAM`), and `TP320` (`GND`) verify power, sequencing, and `0x1A`/`0x0C` I2C bring-up without probing the `1.0 mm` ZIF pins. Confirm pin-1 (`GND`) to pin-15 (`CAM_3V3`) orientation on the Wurth Type 2 FFC with a DMM before first power-on!],
  [Custom verified `Peripherals:TE_1-1734248-5_1x15_P1.0mm` (`C-1734248 Rev E1`): `15` positions × `2` opposing rows (`0.60 × 1.85 mm` front pads at `Y = -1.925 mm`, `0.60 × 1.65 mm` rear pads at `Y = +1.825 mm`, `1.0 mm` pitch -> `0.40 mm` gap), `21.0 × 4.2 mm` body, `22.0 × 6.2 mm` courtyard.],
  [Route `CAM_D0/D1/CLK` as `100 Ω ±10%` differential pairs over unbroken `In1` `GND` with `>= 3×` pair-spacing separation; preserve `>= 10 mm` actuator flip & FFC bend clearance above `J304` (`Z = 8.15 mm` exit).],
)

=== `U319` (`TPS61052DRCT`), `L304` & `D306` (`Cree XLamp XQ-E`) — Rear Flash & Torch LED Driver

#chip_header(
  "U319 / D306",
  "TPS61052DRCT (0x33) + XQEAWT-4000K-1A",
  "1.2 A, 2 MHz I2C Synchronous Boost Flash/Torch Driver + 4000K High-Intensity Ceramic Flash LED",
  "camera.kicad_sch",
  16,
  "+3V3_SYS (2.5–6.0 V rated, I2C_PWR 0x33)",
  "Texas_DRC0010J (VSON-10 3×3) + LED_Cree-XQ (1.6×1.6)",
  "VERIFIED PASS",
)

*Plain-English Purpose & System Role.* `U319` provides hardware-timed rear camera flash strobe and continuous document-scanning torch illumination from `+3V3_SYS` via an integrated `2.0 MHz` synchronous boost/down-mode converter controlled over `I2C_PWR` (`0x33`) and triggered synchronously by `FLASH_STROBE` (`U1.B15/P206`). `U319` drives `D306`, a `4000K` neutral-white Cree XLamp XQ-E ceramic LED (`XQEAWT-00-0000-00000HDE5`, `1.5 A` (`1500 mA`) max DC rating per `XQEAWT_XLampXQE.pdf` p. 3). Replacing an earlier `0.4 mm`-pitch DSBGA flash driver with `VSON-10` (`0.50 mm` pitch) greatly improves assembly yield and thermal conduction, while firmware caps flash current to `<= 300 mA` to preserve thermal and `+3V3_SYS` rail headroom.

#chip_signal_flow(
  caption: [Pin-level provenance for `U319` (`TPS61052DRCT`), `L304` (`SRN4018-2R2M`), and `D306` (`XQEAWT-4000K-1A`, Sheet P16).],
  (
    ([`U319.5` (`AVIN`) & `L304.1`], [`PWR`], [`+3V3_SYS` (`U221`, P11); `C351` `10 µF/16V` `0805` X7R local input cap], [`3.30 V` (`2.5–6.0 V` spec)]),
    ([`U319.8` (`SW`)], [`SW`], [`L304.2` (`Bourns SRN4018-2R2M`, `2.2 µH`, `I_sat = 3.0 A`, `I_rms = 2.9 A`, `44 mΩ` max)], [`2.0 MHz` boost switch node]),
    ([`U319.9` (`VOUT`)], [`OUT`], [`D306.2` (`Anode`), `C352` `10 µF/16V` `0805` X7R output cap], [Regulated `V_F + V_HR ≈ 3.4 V`]),
    ([`U319.6` (`LED`)], [`IN`], [`D306.1` (`Cathode`)], [Internal current sink (`<= 300 mA` FW cap)]),
    ([`U319.1, 2` (`SDA`, `SCL`)], [`I/O`], [`I2C_PWR_SDA/SCL` (`U1.N12/P16`, `R213/R214` `2.2 kΩ` P09, `TP230/TP231`)], [7-bit addr `0x33` (POR = shutdown)]),
    ([`U319.10` (`FLASH_SYNC`)], [`IN`], [`FLASH_STROBE` (`U1.B15` `P206`, P02); `R368` `100 kΩ` PD to `GND`], [LOW = torch/off, HIGH = flash]),
    ([`U319.3` (`ENVM`)], [`IN`], [`R369` `100 kΩ` PD to `GND` (disables external voltage-mode override)], [Pure I2C + `FLASH_SYNC` control]),
    ([`U319.4, 7, 11` (`AGND/PGND/EP`)], [`GND`], [`GND` plane with stitched thermal vias under `PowerPAD` `11`], [Star-tied cleanly under EP]),
  ),
)

#chip_figure_pair(
  "assets/sch_crops/sch_U319.png",
  [Live schematic crop of `U319` (`TPS61052DRCT`, Sheet P16) with `L304 = 2.2 µH`, `C351/C352 = 10 µF`, and `R368/R369 = 100 kΩ` pull-downs.],
  "assets/ds_periph/ds_tps61052_app.png",
  [Official TI `TPS61052` (`SLUS525A`) Fig. 40 typical `2.2 µH` / `10 µF` synchronous flash/torch application schematic.],
  caption: [Schematic vs. TI `SLUS525A` reference verification of `U319` (`TPS61052DRCT`).],
)

#chip_figure_pair(
  "assets/sch_crops/sch_D306.png",
  [Live schematic crop of `D306` (`XQEAWT-4000K-1A`, Sheet P16) connected between `U319.9` (`VOUT`) and `U319.6` (`LED`).],
  "assets/ds_periph/ds_xqeawt_land.png",
  [Official Cree LED `XLamp XQ-E` (`CLD-DS83 Rev 22B` p. 116) recommended `1.6 × 1.6 mm` ceramic solder pad & stencil geometry.],
  caption: [Flash LED schematic and Cree `XLamp XQ-E` land-pattern verification for `D306`.],
)

#math_proof_box("U319 Boost Inductor Margin, +3V3_SYS Budget & D306 Thermal Proof", [
  1. *Boost Duty Cycle, Ripple & `L304` Saturation Margin:* With $V_"IN" = 3.30" V"$, `D306` $V_F approx 2.90" V"$ at `300 mA` (Cree `CLD-DS83`), and `TPS61052` current-sink headroom $V_"HR" approx 0.45" V"$, regulated $V_"OUT" approx 3.35"–"3.60" V"$. At worst-case $V_"OUT" = 3.80" V"$ ($I_"LED" = 300" mA"$ FW flash cap, $eta approx 0.88$, $f_"SW" = 2.0" MHz"$, `L304 = 2.2 µH`):
     $ D = 1 - (V_"IN" dot eta) / V_"OUT" = 1 - (3.30 times 0.88) / 3.80 = 0.236, quad I_"IN,avg" = (V_"OUT" dot I_"LED") / (V_"IN" dot eta) = (3.80 times 0.300) / (3.30 times 0.88) = 393" mA" $
     $ Delta I_L = (V_"IN" dot D) / (L dot f_"SW") = (3.30 times 0.236) / (2.2" µH" times 2.0" MHz") = 177" mA" => I_"L,pk" = 0.393 + 0.089 = 0.482" A" $
     Even if firmware were misconfigured to `1.0 A` (within `D306`'s `1.5 A` (`1500 mA`) max DC rating per `XQEAWT_XLampXQE.pdf` p. 3; $I_"IN,avg" approx 1.38" A"$, $I_"L,pk" approx 1.50" A"$), `L304` (`Bourns SRN4018-2R2M`, `DCR_max = 44 mΩ`, $I_"sat" = 3.0" A"$, $I_"rms" = 2.9" A"$ per `SRN4018.pdf` p. 1) maintains *`6.2×` saturation margin at the `300 mA` FW cap* (and `2.0×` even at `1.0 A`!).
  2. *`D306` Thermal & `+3V3_SYS` Rail Margin:* At the `300 mA` firmware flash cap ($P_"LED" = 2.90" V" times 0.300" A" = 0.87" W"$), Cree `XLamp XQ-E` $R_(theta"JS") = 3.5" °C/W"$ yields a die-to-solder rise of only $Delta T_"JS" = 0.87 times 3.5 = 3.05" °C"$ ($T_"J,max" = 150" °C"$). Supply draw on `+3V3_SYS` is `~393 mA`, leaving `> 2.0 A` headroom on `U221` (`TPS62933` `3 A` buck).
])

#testability_footprint_box(
  [Probe `I2C_PWR` (`TP230/TP231`, P09) to verify `0x33` ACK and default shutdown state (`0 mA` at POR); monitor `C352.1` (`VOUT`) and `D306.1` (`LED`) while pulsing `FLASH_STROBE` or writing torch registers.],
  [`U319`: `Texas_DRC0010J` (`VSON-10`, `3.0 × 3.0 mm`, `0.50 mm` pitch, `1.65 × 2.40 mm` EP with `4× Ø0.20 mm` POFV vias). `D306`: `LED_Cree-XQ` (`1.6 × 1.6 mm`, symmetric `0.60 × 1.50 mm` pads, `0.30 mm` gap). `L304`: `L_Bourns-SRN4018` (`4.0 × 4.0 × 1.8 mm`).],
  [Place `C351`, `C352`, and `L304` tightly adjacent to `U319` pins 5, 7, 8, and 9 to minimize `2 MHz` hot-loop area; `D306` is aligned at CAD `(X = +25.5, Y = +42.0 mm)` beneath the V3.6b frosted sapphire flash diffuser and light-tight baffle (zero optical bleed into `SC1223`).],
)

// ============================================================================
// SECTION 6.3 — SHEET P17: USER CONTROLS & ESD PROTECTION
// ============================================================================
== Sheet P17 (`user_controls`): Tactile Switches & `±30 kV` ESD Protection

=== `SW300–SW305` (`6× EVQP7A01P`) & `D307–D311, D313` (`6× ESD441DPYR`)

#chip_header(
  "SW300–SW305 / D307–D313",
  "6× EVQP7A01P + 6× ESD441DPYR",
  [Side-Actuated `2.2 N` Tactile Switches with `±30 kV` IEC 61000-4-2 ESD Clamps & Hardware RC Debounce],
  "user_controls.kicad_sch",
  17,
  "+3V3_MCU (SW300–303, 305) / +3V3_AON_HOLD (SW304)",
  "SW_SPST_EVQP7A + Texas_DPY0002A (DFN1006)",
  "VERIFIED PASS",
)

*Plain-English Purpose & System Role.* Sheet P17 implements all six physical chassis-edge buttons along the `+X` ergonomic rail: two page-turn buttons (`SW300`/`SW301`), two volume/track buttons (`SW302`/`SW303`), the flush power/wake switch (`SW304`), and a dedicated camera shutter/action button (`SW305`). Every switch is guarded directly at the board edge by a `±30 kV` `ESD441DPYR` TVS diode before passing through a `1 kΩ` series current-limiting resistor and `100 nF` (`50 V` X7R) shunt filter capacitor. Crucially, `SW304` (`POWER_SW_PB_N`) intentionally omits a local pull-up on P17—relying exclusively on the single `10 kΩ` pull-up (`R292` to `+3V3_AON_HOLD`) on Sheet P12 (`power_button`) so that `SW304` introduces *zero* `+3V3_AON` leakage path when the device is in hard shutdown.

#chip_signal_flow(
  caption: [Complete 6-channel switch, ESD, RC filter, and `RA8P1` / `LTC2954-1` wake-interrupt provenance (Sheet P17).],
  (
    ([`SW300` / `PAGE_PREV_N`], [`IN`], [`D307` -> `R350` (`1 kΩ`) + `C353` (`100 nF`) + `R351` (`10 kΩ` PU `+3V3_MCU`) -> `U1.A12` (`P309`)], [`IRQ25-DS` deep-standby wake]),
    ([`SW301` / `PAGE_NEXT_N`], [`IN`], [`D308` -> `R352` (`1 kΩ`) + `C354` (`100 nF`) + `R353` (`10 kΩ` PU `+3V3_MCU`) -> `U1.E10` (`P310`)], [`IRQ24-DS` deep-standby wake]),
    ([`SW302` / `VOL_DOWN_N`], [`IN`], [`D309` -> `R354` (`1 kΩ`) + `C355` (`100 nF`) + `R355` (`10 kΩ` PU `+3V3_MCU`) -> `U1.B12` (`P311`)], [`IRQ23-DS` deep-standby wake]),
    ([`SW303` / `VOL_UP_N`], [`IN`], [`D310` -> `R356` (`1 kΩ`) + `C356` (`100 nF`) + `R357` (`10 kΩ` PU `+3V3_MCU`) -> `U1.C11` (`P307`)], [`IRQ27-DS` deep-standby wake]),
    ([`SW304` / `POWER_SW_PB_N`], [`IN`], [`D311` -> `R358` (`1 kΩ`) + `C357` (`100 nF`) -> `P12` (`R291` `1 kΩ`, `R292` `10 kΩ` PU `+3V3_AON_HOLD`, `TP221`)], [Zero `+3V3_AON` bleed on P17!]),
    ([`SW305` / `CAM_SHUTTER_N`], [`IN`], [`D313` -> `R375` (`1 kΩ`) + `C368` (`100 nF`) + `R376` (`10 kΩ` PU `+3V3_MCU`) -> `U1.B14` (`P909`)], [`IRQ21-DS` deep-standby wake]),
  ),
)

#chip_figure_pair(
  "assets/sch_crops/sch_SW300.png",
  [Live schematic crop of `SW300` (`PAGE_PREV_N`, Sheet P17) illustrating the standard `EVQP7A01P` + `ESD441DPYR` + `1 kΩ / 10 kΩ / 100 nF` cell repeated for `SW301–SW303` and `SW305`.],
  "assets/ds_periph/ds_evqp7a01p_land.png",
  [Official Panasonic `EVQP7A01P` datasheet mechanical outline (`3.5 × 2.9 × 1.35 mm`) and `5.0 × 2.5 mm` edge-mount PWB land pattern.],
  caption: [Tactile switch cell schematic and Panasonic `EVQP7A01P` land-pattern verification.],
)

#chip_figure_pair(
  "assets/sch_crops/sch_SW304.png",
  [Live schematic crop of `SW304` (`POWER_SW_PB_N`, Sheet P17) confirming single `R358 = 1 kΩ` + `C357 = 100 nF` + `D311` and intentional omission of a P17 pull-up.],
  "assets/ds_periph/ds_esd441_pinout.png",
  [Official TI `ESD441DPYR` (`±30 kV` IEC 61000-4-2, `5.5 V` `V_RWM`, `1.0 pF`) `DFN1006` pinout.],
  caption: [Power-button zero-bleed topology (`SW304`) and `ESD441DPYR` protection reference.],
)

#math_proof_box("Switch Logic-Low Margin, Hardware RC Debounce & ±30 kV ESD Residual Current Proof", [
  1. *Pressed Logic-Low Margin & Contact Wetting:* When closed ($R_"contact" <= 0.5" "Omega$ for `EVQP7A01P`), the $R_"ser" = 1.0" k"Omega$ / $R_"PU" = 10.0" k"Omega$ divider yields:
     $ V_"OL,pressed" = 3.30" V" times (1.0" k"Omega) / (10.0" k"Omega + 1.0" k"Omega) = 0.300" V" < 0.2 dot V_"CC" = 0.660" V" quad (360" mV margin") $
     Steady-state contact wetting current is $I_"wet" = 3.30" V" / 11" k"Omega = 300" µA"$, comfortably above the `10 µA` minimum wetting rating of `EVQP7A01P` (`10 µA`–`50 mA` spec) while limiting pressed draw to `1.0 mW`. (Note: `SW304` forms a `1 kΩ + 10 kΩ` divider to `+3V3_AON_HOLD` via `R292` on P12, giving the exact same `0.300 V << 0.8 V` `LTC2954-1` $V_"IL"$!)
  2. *RC Filtering + Firmware Debounce:*
     $ tau_"press" = (R_"ser" parallel R_"PU") dot C = 0.909" k"Omega times 100" nF" = 90.9" µs", quad tau_"rel" = R_"PU" dot C = 10" k"Omega times 100" nF" = 1.00" ms" $
     Hardware RC filtering suppresses RF/EMI glitches ($f_c = 1 / (2 pi tau_"rel") = 159" Hz"$) and slows edge rates cleanly into `RA8P1` Schmitt-trigger IRQ pins, while firmware enforces a mandatory `20 ms` software debounce window (`2×` `EVQP7A01P`'s `10 ms` maximum mechanical bounce) with MCU internal pull-ups disabled.
  3. *Secondary ESD Current Limiting (`±8 kV` Contact / `±30 kV` Rated):* During an `8 kV` IEC 61000-4-2 contact strike (`16 A` peak TLP), `ESD441DPYR` (`DPY`, TI `SLVSH26C` p. 6) clamps the switch node to $V_"CL" = 8.2" V"$ typ. The `1 kΩ` series resistor and `100 nF` shunt cap limit residual peak current into the `RA8P1` GPIO ESD diode ($V_"DD" + 0.6" V" = 3.9" V"$) to:
     $ I_"GPIO,pk" approx (8.2 - 3.9" V") / (1.0" k"Omega) = 4.3" mA" << 20" mA" quad ("typical CMOS latch-up immunity") $
])

#testability_footprint_box(
  [`TP221` (`POWER_SW_PB_N`, P12) directly tests `SW304`; `SW300–SW303` and `SW305` are directly probeable on the `0603` pull-up pads (`R351/353/355/357/376`) and confirmed via `RA8P1` `IRQ21/23/24/25/27-DS` wake registers.],
  [`SW_SPST_EVQP7A` (`5.0 × 2.5 mm` land pattern, straight terminals, no boss, `1.35 mm` height) placed flush along the `+X` PCB edge; `ESD441DPYR` in `Texas_DPY0002A_0.6x1mm_P0.65mm` (`DFN1006`). `C353–C357, C368` use `50 V` `0603` X7R (`15×` voltage margin).],
  [Place each `ESD441DPYR` (`D307–D311, D313`) within `<= 2.0 mm` of its switch pad with a direct via to `In1` `GND` *ahead* of the `1 kΩ` series resistor; enclosure V3.6b seats the wall-flanged `17_button_preload_gasket` against the `EVQP7A01P` actuators for zero rattle and IP54 splash sealing.],
)

// ============================================================================
// SECTION 6.4 — SHEET P18: ORIENTATION, ALS & HALL COVER SENSORS
// ============================================================================
== Sheet P18 (`orientation_sensor`): Orientation, ALS & Hall Cover Sensors

=== Shared `I2C_SENS` (`IIC0_A`) Pull-Up Sizing & `I_OL < 2.0 mA` Proof (`R360`/`R361`)

Before examining the individual sensors on Sheet P18, we verify the shared `I2C_SENS` (`RA8P1` `IIC0_A`, `P410/K13` `SCL` and `P409/R16` `SDA`) pull-up network anchored by `R360` and `R361` (`4.7 kΩ 1%` to `+3V3_MCU`). Across the platform, `I2C_SENS` hosts two always-powered `+3V3_MCU` sensors (`U320` `0x18`, `U321` `0x44`) plus *three* `PCA9306DCUR`-isolated power-gated branches: `1.8 V` capacitive touch (`TT21100` `0x24` behind `U304`, `R319/R320 = 4.7 kΩ` to `VDD_TOUCH_1V8` on P14), `3.3 V` digital audio (`XU316` `0x42` & `TLV320ADC5120` `0x4E` behind `U404`, `R404/R405 = 4.7 kΩ` to `+3V3_AUDIO_DIG` on P19), and `3.3 V` DAC control (`ES9039Q2M` `0x48` behind `U424`, `R557/R558 = 10 kΩ` to `+3V3_DAC_AVCC` on P20).

#math_proof_box("I2C_SENS 4-Segment Worst-Case Sink Current (I_OL < 2.0 mA) & 400 kHz Rise-Time Proof", [
  1. *Worst-Case `I_OL` Across All 4 Active Segments:* Because `PCA9306` is a passive pass-FET, any device pulling `SDA` or `SCL` `LOW` must sink the sum of pull-up currents from all currently enabled segments. The tightest sink-current limit on `I2C_SENS` belongs to the `1.8 V` Parade `TT21100` touch controller ($I_"OL,max" = 2.00" mA"$ at $V_"OL" = 0.2 dot 1.8" V" = 0.36" V"$). With *all four* domains powered simultaneously:
     $ I_"OL"(0.36" V") = (3.30 - 0.36)/(4.7" k"Omega) + (1.80 - 0.36)/(4.7" k"Omega) + (3.30 - 0.36)/(4.7" k"Omega) + (3.30 - 0.36)/(10.0" k"Omega) $
     $ I_"OL"(0.36" V") = 0.626 + 0.306 + 0.626 + 0.294 = 1.852" mA" < 2.00" mA" quad ("PASS — 7.4% margin even at all-rails-ON!") $
     (Had `R360/R361` been `2.2 kΩ`, `I_OL` would have reached `2.56 mA > 2.0 mA`, violating `TT21100` `V_OL`!)
  2. *`400 kHz` Fast-Mode Rise-Time Compliance (`t_r <= 300 ns`):*
     - *All segments active:* $R_"eq,all" = (1/4.7 + 1/4.7 + 1/4.7 + 1/10)^(-1)" k"Omega = 1.354" k"Omega$. For combined bus + isolator capacitance $C_"bus" in [100, 200]" pF"$:
       $ t_r = 0.8473 dot R_"eq,all" dot C_"bus" = 114.7" ns" dots 229.4" ns" < 300" ns" $
     - *Audio & touch powered OFF (e-reader sleep/reading mode):* Only `R360/R361 = 4.7 kΩ` and local `U1`/`U320`/`U321` capacitances ($C_"bus" approx 40"–"55" pF"$) remain connected, giving $t_r = 0.8473 times 4.7" k"Omega times (40 dots 55" pF") = 159 dots 219" ns" < 300" ns"$. Both states satisfy the I2C Fast-Mode `300 ns` maximum rise time!
])

=== `U320` — LIS2DTW12TR Ultra-Low-Power 3-Axis MEMS Accelerometer & Temperature Sensor

#chip_header(
  "U320",
  "LIS2DTW12TR",
  [Ultra-Low-Power 14-Bit 3-Axis MEMS Accelerometer + Temperature Sensor (`±2/4/8/16 g`, `0x18`)],
  "orientation_sensor.kicad_sch",
  18,
  "+3V3_MCU (1.62–3.6 V, 50 nA PD)",
  "Package_LGA:LGA-12_2x2mm_P0.5mm",
  "VERIFIED PASS",
)

*Plain-English Purpose & System Role.* `U320` detects portrait/landscape screen rotation, tap/shake gestures, and free-fall events while also supplying a secondary ambient PCB temperature reading. Because its continuous low-power wake-on-motion mode consumes as little as `0.38–1.6 µA`, `U320` remains powered directly from `+3V3_MCU` and wakes the `RA8P1` from deep standby via `SENS_INT1` (`IRQ28-DS`).

#chip_signal_flow(
  caption: [Pin-level provenance for `U320` (`LIS2DTW12TR`, Sheet P18).],
  (
    ([`9` (`VDD`) & `10` (`VDDIO`)], [`PWR`], [`+3V3_MCU` (`C358` `10 µF/16V`, `C359` `100 nF` on `VDD`, `C360` `100 nF` on `VDDIO`)], [Matches ST Fig. 6 decoupling]),
    ([`2` (`~CS`)], [`IN`], [`+3V3_MCU` (hard-wired HIGH to lock I2C communication mode)], [Disables SPI interface]),
    ([`3` (`SDO/SA0`)], [`IN`], [`R363` (`0 Ω`) to `GND` (selects 7-bit I2C address `0x18`, zero conflict on `I2C_SENS`)], [Strappable to `0x19` if reworked]),
    ([`1` (`SCL/SPC`)], [`IN`], [`I2C_SENS_SCL` (`U1.K13` `P410`, `R360` `4.7 kΩ`, `TP330`, `U321.5`, `U304.6`, `U404.3`)], [`400 kHz` `IIC0_A` clock]),
    ([`4` (`SDA/SDI`)], [`I/O`], [`I2C_SENS_SDA` (`U1.R16` `P409`, `R361` `4.7 kΩ`, `TP331`, `U321.8`, `U304.5`, `U404.4`)], [`400 kHz` `IIC0_A` data]),
    ([`12` (`INT1`) / `SENS_INT1`], [`OUT`], [`U1.D11` (`P306` `IRQ28-DS`, P02), `TP322`], [Push-pull orientation/motion wake]),
    ([`6, 8` (`GND`) & `7` (`RES`)], [`GND`], [`GND` plane (ST datasheet mandates pin 7 `RES` tied to `GND`)], [Verified zero float on pin 7]),
    ([`5` (`NC`) & `11` (`INT2`)], [`NC`], [No connect (`INT2` unused; all events routed to `INT1`)], [Clean ERC `no_connect`]),
  ),
)

#chip_figure_pair(
  "assets/sch_crops/sch_U320.png",
  [Live schematic crop of `U320` (`LIS2DTW12TR`, Sheet P18) with `R363 = 0 Ω` (`SA0 = GND`), `CS = +3V3_MCU`, `RES = GND`, `C358–C360`, and `TP322`.],
  "assets/ds_periph/ds_lis2dtw12_app.png",
  [Official STMicroelectronics `LIS2DTW12` Datasheet Fig. 6 electrical connections (`10 µF + 100 nF` decoupling, `RES = GND`).],
  caption: [Schematic vs. STMicroelectronics datasheet verification of `U320` (`LIS2DTW12TR`).],
)

#math_proof_box("U320 Standby Power Budget & Decoupling Verification", [
  - *Continuous Orientation-Monitoring Power:* Operating in Low-Power Mode 1 at `12.5 Hz` ODR ($I_"DD" = 1.0" µA"$ typ at `3.3 V`) consumes $P = 3.30" V" times 1.0" µA" = 3.30" µW"$ (`< 0.01%` of e-reader sleep budget); in power-down (`50 nA`), draw is `0.17 µW`.
  - *Decoupling Compliance:* ST `LIS2DTW12` §4 requires `10 µF + 100 nF` on `VDD` and `100 nF` on `VDDIO`. `C358` (`10 µF/16V` `0805` X7R) + `C359`/`C360` (`2× 100 nF/16V` `0402` X7R) match this requirement verbatim (`4.8×` voltage derating).
])

#testability_footprint_box(
  [`TP330`/`TP331` (`I2C_SENS_SCL/SDA`) verify `WHO_AM_I` (`0x0F` -> `0x44`) at `0x18`; `TP322` (`SENS_INT1`) verifies `3.3 V` push-pull motion/orientation interrupt pulses against `TP321` (`GND`).],
  [`LGA-12_2x2mm_P0.5mm` (`2.0 × 2.0 × 0.7 mm`, `0.50 mm` pitch).],
  [Mount `U320` away from `MH1–MH4` mounting bosses and board-edge tactile switches (`SW300–SW305`) to avoid mechanical PCB-flex zero-g offset drift; avoid routing high-current traces directly underneath the MEMS die.],
)

=== `U321` — OPT4001DTSR Precision Ambient Light Sensor (ALS)

#chip_header(
  "U321",
  "OPT4001DTSR",
  [High-Speed 28-Bit Effective-Range Digital Ambient Light Sensor with Human-Eye Photopic Response (`0x44`)],
  "orientation_sensor.kicad_sch",
  18,
  "+3V3_MCU (1.6–3.6 V, 30 µA Active)",
  "Peripherals:TI_DTS0008A_SOT5X3-8_2.1x1.9mm_P0.5mm",
  "VERIFIED PASS",
)

*Plain-English Purpose & System Role.* `U321` continuously measures ambient illuminance across `9` orders of magnitude (`437.5 µlux` moonlight to `117.441 klux` direct sunlight) with a near-ideal photopic CIE curve (`< 1%` IR leakage), driving closed-loop brightness and warm/cool CCT auto-adjustment of the dual `TPS61165` frontlight drivers (`P14`). Sitting behind a clear bezel aperture surrounded by a black Poron light-seal O-ring (`Part 22` in the V3.6b enclosure), `U321` is optically isolated from internal frontlight bleed.

#chip_signal_flow(
  caption: [Pin-level provenance for `U321` (`OPT4001DTSR`, Sheet P18).],
  (
    ([`1` (`VDD`)], [`PWR`], [`+3V3_MCU` w/ dedicated local bypass `C361` `100 nF/16V` `0402` X7R], [`30 µA` active / `1.6 µA` (dark) – `2.0 µA` (FS) standby]),
    ([`2` (`ADDR`)], [`IN`], [`GND` (selects 7-bit I2C address `0x44`, zero collision on `I2C_SENS`)], [Hard-strapped `0x44`]),
    ([`4` (`GND`)], [`GND`], [`GND` plane (`TP321`)], [Sensor return]),
    ([`5` (`SCL`)], [`IN`], [`I2C_SENS_SCL` (`U1.K13`, `R360` `4.7 kΩ`, `TP330`)], [`400 kHz` `IIC0_A` clock]),
    ([`8` (`SDA`)], [`I/O`], [`I2C_SENS_SDA` (`U1.R16`, `R361` `4.7 kΩ`, `TP331`)], [`400 kHz` `IIC0_A` data]),
    ([`7` (`INT`) / `ALS_INT_N`], [`OUT`], [`U1.N10` (`P011` `IRQ16`, P02), `R362` (`10 kΩ` PU to `+3V3_MCU`), `TP323`], [Open-drain threshold alert]),
    ([`3, 6` (`NC`)], [`NC`], [No connect (`unconnected-(U321-NC-Pad3/6)`)], [Mechanical alignment pads]),
  ),
)

#chip_figure_pair(
  "assets/sch_crops/sch_U321.png",
  [Live schematic crop of `U321` (`OPT4001DTSR`, Sheet P18) showing `ADDR = GND` (`0x44`), `R362 = 10 kΩ` `INT` pull-up, `C361 = 100 nF`, and `TP323`.],
  "assets/ds_periph/ds_opt4001_app.png",
  [Official TI `OPT4001` Datasheet Fig. 9-1 typical application schematic (`100 nF` bypass, `10 kΩ` `INT` pull-up).],
  caption: [Schematic vs. TI datasheet verification of `U321` (`OPT4001DTSR`).],
)

#chip_figure_single(
  "assets/ds_periph/ds_opt4001_layout.png",
  [Official TI `OPT4001` Datasheet Figs. 9-11 through 9-13 optical aperture, field-of-view cone, and `SOT-5X3-8` board-layout guidelines enforced with the V3.6b black Poron light-seal O-ring (`Part 22`).],
  tag: "VENDOR DATASHEET REFERENCE — OPT4001 OPTICAL GEOMETRY",
  max_height: 2.35in,
)

#math_proof_box("U321 Dynamic Range, Interrupt Sink Margin & Optical Aperture Margin (TI SBOS993A)", [
  - *Dynamic Range & Resolution:* Covering `437.5 µlux` to `117.441 klux` (`117 klux`, TI `SBOS993A` p. 1, 6–7, 18) via 4-bit exponent + 20-bit mantissa (`28-bit` effective dynamic range) delivers $20 log_(10)(117441 / 0.0004375) = 168.58" dB"$, eliminating frontlight flicker even in dark reading rooms (`< 1 lux`).
  - *Interrupt Sink Current (`R362 = 10 kΩ`):* When `U321.7` (`INT` open-drain) asserts LOW, $I_"OL,INT" = 3.30" V" / 10" k"Omega = 0.33" mA" << 3.0" mA"$ max rating (`9.1×` margin, $V_"OL" < 0.05" V"$).
  - *Standby Power:* In one-shot polling (`1 Hz`, `6.5 ms` conversion at `30 µA`, standby `1.6 µA` dark / `2.0 µA` full-scale per `SBOS993A`), average draw is $I_"avg" = 1.78"–"2.18" µA"$ (`5.9–7.2 µW` at `3.3 V`).
])

#testability_footprint_box(
  [`TP330`/`TP331` (`I2C_SENS`) verify `DEVICE_ID` (`0x11` -> `0x0121`) at `0x44` and live lux readback; `TP323` (`ALS_INT_N`) verifies threshold-crossing interrupts (`3.3 V` idle, `0 V` active).],
  [Custom verified `Peripherals:TI_DTS0008A_SOT5X3-8_2.1x1.9mm_P0.5mm`: `2.1 × 1.9 mm` body, `2.90 × 2.50 mm` courtyard, `8` roundrect SMD pads (`0.72 × 0.30 mm` at `X = ±0.860 mm`, `0.50 mm` pitch -> `0.20 mm` pad-to-pad gap).],
  [Optical die faces `+Z` (front bezel); keep silkscreen, solder-mask ridges, and tall passives clear of the `2.90 × 2.50 mm` courtyard so the black Poron light-seal O-ring (`Part 22`) seats flat around `U321` beneath the bezel glass window.],
)

=== `U322` (`DRV5032FADBZR`) & `D312` (`ESD441DPYR`) — Omnipolar Hall Folio-Cover Sensor

#chip_header(
  "U322 / D312",
  "DRV5032FADBZR + ESD441DPYR",
  [1.6 µA Omnipolar Digital Hall-Effect Switch (`20 Hz`, Push-Pull Active-Low) + `±30 kV` ESD Guard],
  "orientation_sensor.kicad_sch",
  18,
  "+3V3_MCU (1.65–5.5 V, 1.6 µA typ @ 3.0 V)",
  "SOT-23-3 (DBZ0003A) + Texas_DPY0002A (DFN1006)",
  "VERIFIED PASS",
)

*Plain-English Purpose & System Role.* `U322` detects magnetic folio sleep covers regardless of magnet polarity (omnipolar North or South pole) and drives `COVER_INT_N` directly into `RA8P1` deep-standby wake interrupt `IRQ20-DS` (`U1.M12/P412`). Selecting the *`FA` push-pull variant* (instead of an open-drain Hall switch) is a deliberate ultra-low-power choice: when the magnetic cover remains closed for days or weeks in a backpack, a push-pull output drives `COVER_INT_N = 0 V` with *zero pull-up resistor bleed current*, cutting cover-closed standby draw from `~330 µA` (`10 kΩ` pull-up) down to `~1.6 µA` typ! Because `U322` sits near the chassis perimeter to sense an external cover magnet, `D312` (`ESD441DPYR`) guards `COVER_INT_N` against `±30 kV` edge-coupled electrostatic discharge.

#chip_signal_flow(
  caption: [Pin-level provenance for `U322` (`DRV5032FADBZR`) and `D312` (`ESD441DPYR`, Sheet P18).],
  (
    ([`U322.1` (`VCC`)], [`PWR`], [`+3V3_MCU` w/ dedicated local bypass `C362` `220 nF/50V` `0603` X7R (`C1608X7R1H224K080AB`)], [`15×` capacitor voltage margin]),
    ([`U322.2` (`OUT`) / `COVER_INT_N`], [`OUT`], [`U1.M12` (`P412` `IRQ20-DS`, P02), `D312.1` (`ESD441DPYR`), `TP315`], [Push-pull active-LOW (no external PU!)]),
    ([`U322.3` & `D312.2` (`GND`)], [`GND`], [`GND` plane (`TP321`)], [Hall & ESD shunt return]),
  ),
)

#chip_figure_pair(
  "assets/sch_crops/sch_U322.png",
  [Live schematic crop of `U322` (`DRV5032FADBZR`, Sheet P18) with `C362 = 220 nF`, `D312` (`ESD441DPYR`), and `TP315` (`COVER_INT_N`).],
  "assets/ds_periph/ds_drv5032_app.png",
  [Official TI `DRV5032` Datasheet Fig. 8-1 push-pull digital Hall switch application circuit (`0.1–0.22 µF` bypass, zero pull-up).],
  caption: [Schematic vs. TI datasheet verification of `U322` (`DRV5032FADBZR`).],
)

#math_proof_box("U322 Magnetic Operating Window & Zero-Bleed Cover-Closed Power Proof", [
  - *Omnipolar Magnetic Thresholds (`DRV5032FA`):* Operate point $B_"OP" = plus.minus 3.0" mT"$ typical ($plus.minus 4.8" mT"$ max), release point $B_"RP" = plus.minus 1.5" mT"$ typical ($plus.minus 0.5" mT"$ min), hysteresis $B_"HYS" = 1.5" mT"$ typ. A standard `Ø4 × 1.5 mm` N35 folio magnet ($B_r approx 1.2" T"$) separated by `~6–8 mm` (front glass + aluminum/bezel rim) produces `~6–12 mT > 4.8 mT` max $B_"OP"$ with robust chatter-free hysteresis.
  - *Latency & Standby Power (`DRV5032FA`, TI `SLVSDC7H` p. 2, 5):* Internal `20 Hz` sampling (`t_S = 50 ms` typ / `75 ms` max) yields `<= 75 ms` wake latency (imperceptible during cover opening) while drawing $I_"CC(AVG)" = 1.6" µA"$ typ / `3.5 µA` max at `3.0 V` (`1.3 µA` typ at `1.8 V`; $P_"typ" approx 5.3" µW"$ at `3.3 V`). Compared to an open-drain Hall sensor with a `10 kΩ` pull-up (`330 µA` continuous when closed), the `FA` push-pull variant saves `~328 µA` (`1.08 mW`) continuously while the cover is closed!
])

#testability_footprint_box(
  [`TP315` (`COVER_INT_N`) and `TP321` (`GND`) allow instant magnet-proximity bring-up verification (`3.30 V` with no magnet; `0.00 V` when a N or S magnet pole approaches `U322`).],
  [`SOT-23-3` (`DBZ0003A`, `2.9 × 1.3 mm`) for `U322` + `Texas_DPY0002A` (`DFN1006`) for `D312`. `C362` (`220 nF/50V` `0603` X7R) satisfies TI's `>= 100 nF` bypass requirement with `2.2×` capacitance margin.],
  [Position `U322` along the front-bezel perimeter clear of ferromagnetic fasteners (`M2.0` stainless Helicoils / Ti screws are non-magnetic) and `>= 15 mm` from high-current boost inductors (`L300–L304`) to prevent false stray-field triggers.],
)

// ============================================================================
// SECTION 6.5 — CONSOLIDATED TESTABILITY & BRING-UP INDEX (P15–P18)
// ============================================================================
== Consolidated Bench Testability & Bring-Up Verification Index (`P15–P18`)

All `15` dedicated `1.0 mm` copper test points placed across Sheets `P15–P18` (`TP310–TP315`, `TP319–TP323`, `TP328–TP331`, all `exclude_from_bom` with zero BOM inflation), supplemented by `J303` (`P15`) and `TP221` (`P12`), provide 100% single-probe visibility into every power domain, reset sequencer, interrupt, and I2C bus in Chapter 6 (@tab-ch6-tp-index).

#eng_table(
  columns: (0.42fr, 0.55fr, 1.15fr, 0.90fr, 1.98fr),
  align: (center, center, left, left, left),
  text-size: 7.4pt,
  inset: (x: 4.0pt, y: 3.1pt),
  caption: [Complete bench test-point and bring-up verification table for Sheets P15–P18 (`15` dedicated pads + `J303` and `TP221` cross-reference).],
  [*Sheet*], [*TP / J*], [*Net Name*], [*Idle / OFF*], [*Active Expected Voltage / Waveform & Verification Criteria*],
  [`P15`], [`TP310`], [`+3V3_RADIO`], [`0.00 V` (`QOD`)], [`+3.30 V ±2%` when `WIFI_PWR_EN = 1`; `< 70 mV` droop during `500 mA` TX burst],
  [`P15`], [`TP311`], [`RADIO_PG`], [`0.00 V`], [`+3.30 V` rising `1.095 ms` after `+3V3_RADIO > 3.065 V` (gates `U313–U316`)],
  [`P15`], [`TP312`], [`C6_EN`], [`0.00 V`], [`+3.30 V` monotonic `τ = 10 ms` ramp (`~11 ms` to `2.5 V`); mirrors `J303.6`],
  [`P15`], [`TP319`], [`GND`], [`0.00 V`], [Local `P15` oscilloscope ground-spring return beside `U309` / `U311`],
  [`P15`], [`J303`], [`C6_UART_SERVICE`], [`0 V` (OFF)], [`1×6` (`GND`, `+3V3_RADIO`, `TXD0`, `RXD0`, `IO9`, `C6_EN`) for `esptool` flash],
  [`P16`], [`TP313`], [`CAM_3V3`], [`0.00 V` (AD)], [`+3.30 V ±1.5%` when `CAM_PWR_EN = 1`; `< 1 mVpp` ripple (`U317` LDO)],
  [`P16`], [`TP314`], [`CAM_PWUP`], [`0.00 V`], [`+3.30 V` rising `119–163 ms` (`>= 100 ms`) after `CAM_3V3` (`U318` + `R374`/`C367`)],
  [`P16`], [`TP320`], [`GND`], [`0.00 V`], [Local `P16` oscilloscope ground-spring return beside `U317` / `U318`],
  [`P16`], [`TP328`], [`CAM_SCL`], [`+3.30 V`], [`400 kHz` `IIC1_CAM` clock (`3.3 kΩ` PU, `FMPE = 1`); `t_r ≈ 63 ns`],
  [`P16`], [`TP329`], [`CAM_SDA`], [`+3.30 V`], [`400 kHz` `IIC1_CAM` data (`0x1A` `IMX708` + `0x0C` `DW9807` ACK when ON)],
  [`P17`], [`TP221`], [`POWER_SW_PB_N`], [`+3.30 V` (`AON`)], [Cross-ref P12: drops to `0.30 V` on `SW304` press (`τ_rel = 1.0 ms`); zero P17 bleed],
  [`P18`], [`TP315`], [`COVER_INT_N`], [`+3.30 V`], [`0.00 V` push-pull LOW within `75 ms` of N/S magnet (`U322` `DRV5032FA`, `20 Hz`)],
  [`P18`], [`TP321`], [`GND`], [`0.00 V`], [Local `P18` oscilloscope ground-spring return beside `U320–U322`],
  [`P18`], [`TP322`], [`SENS_INT1`], [`0.00 V`], [`+3.30 V` push-pull motion/orientation pulse (`U320` `LIS2DTW12`, `IRQ28-DS`)],
  [`P18`], [`TP323`], [`ALS_INT_N`], [`+3.30 V`], [`0.00 V` open-drain active-LOW threshold pulse (`U321` `OPT4001`, `R362 = 10 kΩ`)],
  [`P18`], [`TP330`], [`I2C_SENS_SCL`], [`+3.30 V`], [`400 kHz` `IIC0_A` clock (`R360 = 4.7 kΩ`; `I_OL = 1.85 mA < 2.0 mA`, `t_r <= 230 ns`)],
  [`P18`], [`TP331`], [`I2C_SENS_SDA`], [`+3.30 V`], [`400 kHz` `IIC0_A` data (`0x18` `LIS2DTW12` + `0x44` `OPT4001` ACK)],
) <tab-ch6-tp-index>
