#import "template.typ": *

#chapter_header(
  0,
  "System Architecture, Power Tree & Verification Methodology",
  sheets: "Sheet 1 (ereader_rev1.kicad_sch) & 23-Sheet Hierarchical Topology (P01–P23)",
  summary: [
    Authoritative system-level architecture, 5-rail primary power distribution tree, inter-sheet signal highways, 5-bus collision-free I2C fabric, and 6-pillar chip-by-chip verification methodology governing the RA8 Dual-Domain E-Reader and Balanced Audiophile Digital Audio Player (`ereader_rev1`, Revision 1.1). Every active semiconductor, module, relay, oscillator, and interface connector across Sheets P01–P23 is traced from this overview into Chapters 1–10.
  ],
) <ch00-overview>

== Platform Overview & Dual-Domain Partitioning

The RA8 Revision 1.1 hardware platform integrates two orthogonal embedded engineering domains inside a `112.0 × 154.0 mm` 8-layer (`JLC08161H-3313`, `1.60 mm` ENIG POFV) printed circuit board housed in a CNC `6061-T6` unibody chassis:

1. *Ultra-Low-Power Electrophoretic E-Reader & Compute Core:* Driven by a `1 GHz` Renesas `RA8P1` (`R7KA8P1KFLCAC#UC0`, Cortex-M85 + `250 MHz` Cortex-M33 + Ethos-U55 NPU in `289-LFBGA`) paired with `64 MiB` 16-bit parallel SDRAM (`IS42S16320F-6BLI`), `64 MiB` Octal-DDR NOR flash (`IS25LX512M-JHLE`), removable 4-bit `SDHI1` microSD storage, direct-drive 8-bit parallel `6.0"` Carta 1300 E-Ink (`ED060KHE` + `TPS651851` HV PMIC), capacitive touch (`TT21100`), dual-CCT frontlight (`2× TPS61165`), `Wi-Fi 6 / BLE` (`ESP32-C6-WROOM-1`), rear `12 MP` AF CSI-2 camera (`RPi Camera Module 3 / IMX708`), and tactile/environmental sensors (`LIS2DTW12`, `OPT4001`, `DRV5032`).
2. *Galvanically Partitioned Balanced Audiophile DAP & USB-C DAC/Amp:* Centered on an `XMOS XU316-1024-QF60B` (`PCM768` / `DSD512`) and `Feasycom FSC-BT1058` lossless Bluetooth sink feeding an `ES9039Q2M` HyperStream IV DAC clocked by dual ultra-low-phase-noise `45.1584 / 49.152 MHz` oscillators, followed by `OPA1612` differential I/V + MFB LPF stages, a `< 1.0 µVrms` `±5.0 V` portable IEM amplifier (`2× OPA1622`), and a `±8.5 V / ±12.0 V` composite balanced desktop amplifier (`2× OPA1656 + 8× BUF634AIDDAR`) guarded by hardware DC-offset (`LM339BPWR`), over-current, thermal, wet-jack (`U459`), and mechanical relay interlocks (`6× Omron G6K-2F-Y`).

// --- Helper for clean vector architecture blocks ---
#let _arch-box(title, accent, items) = block(
  width: 100%,
  radius: 2pt,
  stroke: 0.7pt + accent,
  fill: white,
  clip: true,
  {
    block(
      width: 100%,
      fill: accent,
      inset: (x: 6pt, y: 3.5pt),
      align(left, text(size: 7.4pt, weight: "bold", fill: white, tracking: 0.04em)[#title]),
    )
    block(
      width: 100%,
      inset: (x: 6pt, y: 4.5pt),
      align(left, {
        set text(size: 7.4pt, fill: col-navy)
        set par(justify: false, leading: 0.45em)
        items
      }),
    )
  },
)

#figure(
  kind: image,
  caption: [Top-level RA8 Revision 1.1 dual-domain system architecture across all 23 hierarchical schematic sheets (P01–P23), showing strict digital, power, RF/optical, and analog audio partitioning.],
  block(
    width: 100%,
    fill: col-bg,
    stroke: 0.6pt + col-rule,
    radius: 3pt,
    inset: 8pt,
    {
      grid(
        columns: (1fr, 1fr),
        column-gutter: 8pt,
        row-gutter: 8pt,
        _arch-box("DOMAIN 1 · HOST COMPUTE & MEMORY (P02–P08 · Ch. 1–2)", col-slate, [
          - *MCU Core (`U1`):* `RA8P1` `1 GHz` M85/M33/NPU, internal DCDC (`MCU_VCORE = 0.95 V`), `LT3042` (`+1V8_MIPI_HOST`), `TPS389001` POR, `24 MHz` + `32.768 kHz` XOs, `10-pin` SWD (`J1`)
          - *SDRAM (`U100`):* `IS42S16320F-6BLI` (`64 MiB` `×16`, `133 MHz`, `54-TFBGA`)
          - *Octal NOR (`U101`):* `IS25LX512M-JHLE` (`64 MiB` OSPI DDR, `133 MHz` cap, `24-BGA`)
          - *microSD (`J100`):* `SDHI1` 4-bit, `TPS22950` + `TPS3808G30` + `2× TMUX1511` `I_off`
        ]),
        _arch-box("DOMAIN 2 · DUAL USB-C PD, 2S BATTERY & POWER (P09–P12, P23 · Ch. 3–4)", rgb("#1D4ED8"), [
          - *Dual Blind-Plug USB-C (`J200`/`J200B`):* `2× TPS25751S` (`0x20`/`0x21`) + `2× TMUXHS221FRSWR` (`30 V` `D+/D-` OVP) + `CAT24C512` + `TPD6S300A` wet-port + `4× SiS412DN` BBM + `2× TPS2553` OTG
          - *HS USB Fabric:* `TS3USB221` crossbar (`U206–208`) -> `USB2512B` 2-port hub (`RA8P1` MSC + `XU316` UAC2)
          - *2S Pack (`J201`):* `BQ25798` NVDC (`VSYS 6.0–8.8 V`), `MAX17261`, `S-8252AAG`, `BQ29209`
          - *5 Primary Trunks + UVLO:* `TPS7A1633`, `TPS62933`, `2× TPS629210`, `LTC2954-1`, `TPS3700`
        ]),
        _arch-box("DOMAIN 3 · DISPLAY, RF, CAMERA & SENSORS (P13–P18 · Ch. 5–6)", rgb("#0F766E"), [
          - *Direct-Drive EPD (`J300`):* `ED060KHE` `8-bit` `GLCDC` via `SN74AXC8T245/1T45` `I_off`, `TPS651851` (`±15/+22/-20 V`, `PCA9306` I2C)
          - *Touch & Frontlight (`J301–J302`):* `TT21100` (`1.8 V`, `PCA9306`), `2× TPS61165` Cool/Warm
          - *Wi-Fi 6 / BLE (`U309`):* `ESP32-C6-WROOM-1` (`SDIO0` + UART via `TMUX1511`/`TXU0304`)
          - *Rear Camera & Sensors (`J304`):* `RPi Cam 3 (IMX708)` `2-lane` CSI-2 + `PCA9306` I2C + `TPS61052` flash; `LIS2DTW12`, `OPT4001`, `DRV5032`, `6× EVQP7A01P`
        ]),
        _arch-box("DOMAIN 4 · AUDIOPHILE DIGITAL, DAC, AMPS & GUARDS (P19–P22 · Ch. 7–10)", rgb("#6D28D9"), [
          - *Digital Front-End (P19):* `XU316-1024` + `W25Q64JV` + `FSC-BT1058` (`QCC5181`) + `SN74CB3Q3253` + dual `45.1584/49.152 MHz` XOs + `PCA9306`
          - *DAC & I/V–LPF (P20):* `ES9039Q2M` + `2× OPA1612` + `LT3045/LT3094/LT3042` (`±5V0_AUDIO`)
          - *Dual-Mode Amps (P21):* `2× OPA1622` (`±5 V` IEM) & `2× OPA1656 + 8× BUF634AIDDAR` (`LT8582` `XGL4030-682MEC`/`B340A-13-F`, `±8.5/±12 V` BTL)
          - *Guards, Relays & ADC (P22):* `6× G6K-2F-Y`, `4× AQY212GSX`, `LM339BPWR` DC, `INA180A2/LM393` OC, `TMP1075`, `J401/J402` + `8× PESD18VF1BL`/`U459` + passive `JACK35/44_MOIST_ADC`, `TLV320ADC5120` + `IM73A135V01`
        ]),
      )
      v(6pt)
      block(
        width: 100%,
        fill: col-bg-alt,
        stroke: 0.5pt + col-rule,
        radius: 2pt,
        inset: (x: 7pt, y: 4pt),
        align(center, text(size: 7.4pt, fill: col-slate, weight: "bold")[
          SHARED BACKBONE · 8-Layer `JLC08161H-3313` Stackup (`In1/In3/In5` Solid `GND`, Quiet SE Analog Bay) · 5-Bus Single-Master I2C · 10 Hardware-Enforced Safety Interlocks
        ]),
      )
    },
  ),
) <fig-ch0-sys-arch>

== Complete 23-Sheet Schematic & Manual Chapter Map

Following the Rev 1.1 schematic overhaul—which splits the dense headphone amplifier and protection sheet into two uncluttered A2 sheets (`audio_headphones.kicad_sch` on P21 and `audio_hp_guard_jacks_adc.kicad_sch` on P22) and assigns USB-C Port B & Crossbar to P23—the complete platform spans `23` hierarchical KiCad 10 sheets (`1,302` XML netlist components, `1,122` canonical BOM rows, `0` `?` unannotated references, `180` `in_bom=no` exclusions including `171` dedicated `TP*` test pads, and `25` custom / `98` unique footprints). @tab-ch0-sheet-map indexes every sheet to its primary active silicon, key global nets, and dedicated verification chapter in this manual.

#eng_table(
  columns: (0.36fr, 1.55fr, 1.65fr, 1.45fr, 0.50fr),
  align: (center, left, left, left, center),
  text-size: 7.4pt,
  inset: (x: 4.0pt, y: 3.2pt),
  caption: [23-sheet hierarchical schematic inventory mapped to Chapters 0–10 of this verification manual.],
  [*Pg*], [*Schematic File (`ereader/*.kicad_sch`)*], [*Primary Active Chips & Modules*], [*Primary Rails & Signal Highways*], [*Ch.*],
  [`P01`], [`ereader_rev1`], [Root index + `MH1..MH4` chassis pads + Master 6-part DNP guide], [Global bus & `CHASSIS_GND` fabric], [`Ch. 0`],
  [`P02`], [`mcu_core_power`], [`U1` (`RA8P1` Core/DCDC), `L1`], [`+3V3_MCU`, `MCU_SW`, `MCU_VCORE`], [`Ch. 1`],
  [`P03`], [`mcu_supply_power`], [`U1` (I/O & Analog), `U23` (`LT3042`)], [`+3V3_MCU`, `+3V3_AON`, `+1V8_MIPI_HOST`], [`Ch. 1`],
  [`P04`], [`mcu_clocks_debug`], [`U2` (`TPS389001`), `Y1–Y2`, `J1` SWD], [`MCU_RESET_N`, `BOOT_MD`, `SWD`, `24 MHz/32 kHz`], [`Ch. 1`],
  [`P05`], [`mcu_interfaces`], [`U1` (`289-LFBGA` port banks), `FB1`], [All global buses (`180` active + `19` spare, incl. `JACK35/44_MOIST_ADC`)], [`Ch. 1`],
  [`P06`], [`sdram`], [`U100` (`IS42S16320F-6BLI`, `64 MiB` `×16`)], [`SDRAM_A0..12`, `BA0..1`, `DQ0..15`, `DQM0..1`], [`Ch. 2`],
  [`P07`], [`nor_flash`], [`U101` (`IS25LX512M-JHLE`, `64 MiB` OSPI)], [`NOR_CK`, `NOR_DS`, `NOR_CS_N`, `NOR_DQ0..7`], [`Ch. 2`],
  [`P08`], [`microsd`], [`J100`, `U102` (`TPS22950`), `U103` (`TPS3808G30`), `2× 1G97`, `2× TMUX1511`], [`+3V3_SD`, `SD_CLK/CMD/DAT0..3`, `SD_READY`], [`Ch. 2`],
  [`P09`], [`usb_c_pd_wetport`], [`J200`, `U200–205` (`TPS25751S`, `CAT24C512`, `TPD6S300A`, `USB2512B`), `U214` (`TMUXHS221FRSWR`)], [`VBUS_PROT`, `I2C_PD_LOCAL`, `USBHS`, `CHASSIS_GND`], [`Ch. 3`],
  [`P10`], [`battery_charger_2s`], [`J201`, `U210–213` (`S-8252AAG`, `BQ29209`, `MAX17261`, `BQ25798`)], [`VBAT_PROT`, `VSYS`, `I2C_PD_LOCAL`, `I2C_PWR`], [`Ch. 4`],
  [`P11`], [`main_3v3_supply`], [`U220–223` (`TPS7A1633`, `TPS62933`, `2× TPS629210`)], [`+3V3_AON`, `+3V3_SYS`, `+1V8_SYS`, `+5V0_PERIPH`], [`Ch. 4`],
  [`P12`], [`power_button`], [`U230–233` (`LM66100`, `LTC2954-1`, `TPS3700`, `74LVC1G14`)], [`MAIN_PWR_EN`, `POWER_BUTTON_N`, `POWER_KILL_N`], [`Ch. 4`],
  [`P13`], [`display_epd`], [`J300`, `U300` (`TPS651851`), `U301` (`PCA9306`), `U323` (`TPS22950`), `U325–327` (`AXC8T/1T245`)], [`EPD_D0..7`, `EPD_CKH/V`, `EPD_HV` (`±15/+22/-20 V`)], [`Ch. 5`],
  [`P14`], [`display_touch_frontlight`], [`J301–302`, `U302–308` (`2× TPS61165`, `PCA9306`, `2× AXC1T45`, `2× TPS22950`)], [`+3V3_TP`, `VDD_TOUCH_1V8`, `FL_COOL/WARM`], [`Ch. 5`],
  [`P15`], [`radio_esp32`], [`U309` (`ESP32-C6`), `U310–316` (`TPS22964C`, `TPS389001`, `2× TMUX1511`, `TXU0304`)], [`+3V3_RADIO`, `RADIO_SDIO_*`, `RADIO_UART_*`], [`Ch. 6`],
  [`P16`], [`camera`], [`J304` (`IMX708`), `U317` (`TPS7A2033`), `U318` (`1G97`), `U319` (`TPS61052`), `U328` (`PCA9306`)], [`CAM_CLK/D0/D1`, `IIC1_CAM`, `CAM_3V3`, `D306`], [`Ch. 6`],
  [`P17`], [`user_controls`], [`SW300–305` (`6× EVQP7A01P`), `D307–311, D313` (`ESD441DPYR`)], [`PAGE_*`, `VOL_*`, `CAM_SHUTTER_N`, `POWER_SW_PB_N`], [`Ch. 6`],
  [`P18`], [`orientation_sensor`], [`U320` (`LIS2DTW12`), `U321` (`OPT4001`), `U322` (`DRV5032`), `D312` (`ESD441DPYR`)], [`I2C_SENS`, `SENS_INT1`, `ALS_INT_N`, `COVER_INT_N`], [`Ch. 6`],
  [`P19`], [`audio_digital`], [`U400` (`XU316`), `U401` (`W25Q64JV`), `U402–411` (`TPS62825`, `PCA9306`, `FSC-BT1058`, `CB3Q3253`)], [`+0V9_XU316`, `+3V3_AUDIO_DIG`, `I2S/DSD`, `MCLK`], [`Ch. 7`],
  [`P20`], [`audio_dac_iv`], [`U415` (`ES9039Q2M`), `2× OPA1612`, `TPS629210`, `TPS63700`, `LT3045/3094/3042`], [`±5V0_AUDIO`, `+3V3_DAC_AVCC`, `DAC_L/R_P/N`], [`Ch. 8`],
  [`P21`], [`audio_headphones`], [`U437` (`LT8582`, `XGL4030-682MEC`, `B340A-13-F`), `2× OPA1622`, `2× OPA1656`, `8× BUF634AIDDAR`, `U439/456–458`], [`VSYS_HP`, `±8.5/±12V0_HP`, `IEM_*`, `DESK_*`], [`Ch. 9`],
  [`P22`], [`audio_hp_guard_jacks_adc`], [`K400–405` (`G6K-2F-Y`), `4× AQY212GSX`, `LM339BPWR`, `INA180A2/LM393`, `TMP1075`, `TLV320ADC5120`, `U459`, `MK400`, `J401–402`], [`AUDIO_FAULT_N`, `AUDIO_OUT_SEL`, `3.5/4.4 mm`, `JACK35/44_MOIST_ADC`, `MIC`], [`Ch. 10`],
  [`P23`], [`usb_c_port_b_crossbar`], [`J200B`, `U200B–202B, U204B` (`TPS25751S`, `CAT24C512`, `TPD6S300A`), `U215` (`TMUXHS221FRSWR`), `U208` (`TS3USB221`), `U209A/B` (`TPS2553`)], [`VBUS_B_IN`, `USB_PORT_SEL`, `USB_HOST_EN_A/B`], [`Ch. 3`],
) <tab-ch0-sheet-map>

== Five-Rail Primary Power Tree & Derived Domain Matrix

The power architecture converts either a `2S1P 3500 mAh` LiPo battery pack (`6.0–8.4 V`, `7.4 V` nominal, `25.9 Wh` nameplate / `20.72 Wh` usable) or a USB-C PD 3.x SPR source (`5/9/15/20 V`, up to `60 W`) into *five primary system power trunks*—`VSYS`, `+3V3_AON`, `+3V3_SYS`, `+1V8_SYS`, and `+5V0_PERIPH`—from which twelve specialized switched, ultra-low-noise LDO, boost, and inverting rails are derived (@fig-ch0-pwr-tree).

A strict *voltage-rating invariant* is enforced across the entire tree: `VSYS` (`6.0–8.8 V`) feeds *exclusively* silicon rated `>= 17 V` (`TPS7A1633` `60 V`, `TPS62933` `30 V`, `TPS629210` `17 V`, `TPS61165` `18 V`, `LT8582` `22 V`). Zero `5.5 V`-max regulators or load switches connect directly to `VSYS`.

#let _rail-pill(name, spec, bg, bd) = box(
  width: 100%,
  fill: bg,
  stroke: 0.65pt + bd,
  radius: 2pt,
  inset: (x: 5.5pt, y: 4.5pt),
  align(left, {
    set par(justify: false, leading: 0.44em)
    text(font: "DejaVu Sans Mono", size: 7.4pt, weight: "bold", fill: col-navy)[#name]
    v(2pt)
    text(size: 7.0pt, fill: col-muted)[#spec]
  }),
)

#figure(
  kind: image,
  caption: [Five-rail primary power tree (`VSYS`, `+3V3_AON`, `+3V3_SYS`, `+1V8_SYS`, `+5V0_PERIPH`) and all derived switched, ultra-low-noise audio, and high-voltage boost/inverting domains, annotated with staged `0 Ω` bring-up jumpers.],
  block(
    width: 100%,
    fill: col-bg,
    stroke: 0.6pt + col-rule,
    radius: 3pt,
    inset: 8pt,
    {
      // Tier 0: Sources -> Trunk 1 (VSYS)
      grid(
        columns: (1.2fr, 0.25fr, 1.5fr),
        align: horizon,
        _rail-pill("SOURCES: J200 / J200B & J201", "USB-C PD 5–20 V (60 W) via SiS412DN BBM + 2S1P 3500 mAh LiPo (S-8252AAG / BQ29209 / MAX17261)", col-info-bg, col-info-bd),
        align(center, text(size: 11pt, weight: "bold", fill: col-slate)[$arrow.r$]),
        _rail-pill("TRUNK 1 · VSYS (6.0–8.8 V, 4.5 A max)", "U213 BQ25798RQMR NVDC (1.5 MHz) · Bring-up jumper R299 (0 Ω, 5 A) · Feeds ONLY >=17 V silicon", rgb("#DBEAFE"), col-slate),
      )
      v(5pt)
      align(center, text(size: 7.5pt, weight: "bold", fill: col-slate)[$arrow.b$ Primary Trunk Fan-Out from `VSYS` (All Stage-1 Converters Rated `17–60 V`) $arrow.b$])
      v(5pt)
      // Tier 1: Remaining 4 Primary Trunks + Direct VSYS HV/Audio Branches
      grid(
        columns: (1fr, 1fr, 1fr, 1fr),
        column-gutter: 6pt,
        _rail-pill("TRUNK 2 · +3V3_AON", "U220 TPS7A1633 (60 V LDO, 100 mA) · Always-On · VBATT, LM66100, LTC2954, TPS3700, TPS25751", col-pass-bg, col-pass-bd),
        _rail-pill("TRUNK 3 · +3V3_SYS", "U221 TPS62933 (30 V Buck, 3 A, 3.392 V nom) · MAIN_PWR_EN · Jumper R284 · Digital trunk", col-pass-bg, col-pass-bd),
        _rail-pill("TRUNK 4 · +1V8_SYS", "U222 TPS629210 (17 V Buck, 1 A) · MAIN_PWR_EN · Jumper R285 (0 Ω) · TT21100 & XU316 IO", col-pass-bg, col-pass-bd),
        _rail-pill("TRUNK 5 · +5V0_PERIPH", "U223 TPS629210 (17 V Buck, 1 A) · PERIPH_5V_EN · Jumper R286 (0 Ω) · EPD/Cam/BT feeder", col-pass-bg, col-pass-bd),
      )
      v(6pt)
      // Tier 2: Derived Sub-Domains
      grid(
        columns: (1.15fr, 1.0fr, 1.05fr),
        column-gutter: 6pt,
        _rail-pill("FROM +3V3_SYS (Switched & Core)", "• +3V3_MCU (FB200) -> RA8P1 Internal DCDC (0.95 V MCU_VCORE) & LT3042 (+1V8_MIPI_HOST)\n• +3V3_USB (FB201, USB2512B); U319 TPS61052 AVIN direct on +3V3_SYS\n• Load Sw: +3V3_EPD (U323 TPS22950 -> U300.VIN3P3), +3V3_SD, +3V3_RADIO (TPS22964C), +3V3_TP, +3V3_AUDIO_DIG (TPS22950)\n• +0V9_XU316 (TPS62825 2 A Buck, XU_CORE_EN)", white, col-rule),
        _rail-pill("FROM +5V0_PERIPH (Analog/HV)", "• EPD_HV (U300 TPS651851): +15 V / -15 V / +22 V / -20 V / VCOM\n• CAM_3V3 (U317 TPS7A2033, CAM_PWR_EN)\n• BT_VBAT_IN (U406 TPS7A2033, BT_PWR_EN)\n• OTG PP5V (U209A/B TPS2553)", white, col-rule),
        _rail-pill("DIRECT FROM VSYS (HV & Audio)", "• FL_LED_STRINGS (2× TPS61165, 12–30 V)\n• ±5V5_PRE (TPS629210 + TPS63700) -> LT3045/LT3094/LT3042 -> ±5V0_AUDIO & +3V3_DAC_AVCC (R532/R533)\n• VSYS_HP (R530 20 mΩ) -> U437 LT8582 -> ±8.5/±12V0_HP (R534/R535)", col-warn-bg, col-warn-bd),
      )
    },
  ),
) <fig-ch0-pwr-tree>

@tab-ch0-rails lists the complete quantitative power rail budget, enable sequencing, and staged bring-up isolation points verified across Chapters 1–10.

#eng_table(
  columns: (0.98fr, 0.72fr, 0.70fr, 1.15fr, 0.56fr, 0.92fr, 1.47fr),
  align: (left, right, left, left, right, left, left),
  text-size: 7.4pt,
  inset: (x: 4.0pt, y: 3.3pt),
  caption: [Master 17-rail Revision 1.1 power distribution, enable sequencing, and staged bring-up matrix.],
  [*Rail*], [*Nominal*], [*Source*], [*Regulator / Switch*], [*Peak*], [*Enable / Gate*], [*Consumers & Bring-Up Isolation*],
  [`VSYS`], [`7.4 V` (`6.0–8.8`)], [`VBUS` / `2S`], [`BQ25798RQMR` NVDC], [`4.50 A`], [Always-On], [All `>= 17 V` bucks, `TPS7A1633`, `TPS61165`, `LT8582` (`R299` `0 Ω`)],
  [`+3V3_AON`], [`3.30 V`], [`VSYS`], [`TPS7A1633DGNR` (`60 V` LDO)], [`0.01 A`], [Always-On], [`RA8P1 VBATT`, `LM66100`, `LTC2954-1`, `TPS3700`, `TPS25751`],
  [`+3V3_SYS`], [`3.392 V`], [`VSYS`], [`TPS62933DRLR` (`30 V` Buck)], [`2.22 A`], [`MAIN_PWR_EN`], [Primary digital trunk (`R274=32.4 kΩ`; `R284` `0 Ω` `3 A` bring-up jumper; feeds `U319` & `U323 -> +3V3_EPD`)],
  [`+3V3_MCU`], [`3.392 V`], [`+3V3_SYS`], [`FB200` (`BLM18SG121TN1D`, `3 A`) / `FB1` USBHS], [`0.72 A`], [`MAIN_PWR_EN`], [`RA8P1`, `IS42S16320F` SDRAM, `IS25LX512M` NOR, sensors, buttons],
  [`MCU_VCORE`], [`0.95 V`], [`+3V3_MCU`], [`RA8P1` Internal DCDC + `L1`], [`1.02 A`], [Internal POR], [`RA8P1` `VCL0..11` (`1 GHz` M85, `250 MHz` M33, Ethos-U55)],
  [`+3V3_USB`], [`3.392 V`], [`+3V3_SYS`], [`FB201` ferrite-filtered trunk], [`0.07 A`], [`MAIN_PWR_EN`], [`USB2512B-AEZG` 2-port HS hub & `24 MHz` XTAL],
  [`+3V3_SD`], [`3.30 V`], [`+3V3_SYS`], [`TPS22950CDDCR` Load Sw], [`0.25 A`], [`SD_PWR_EN`], [`DM3AT` microSD (`500 mA` `I_LIM`, `330 Ω` bleed, `TMUX1511` `I_off`)],
  [`+3V3_RADIO`], [`3.30 V`], [`+3V3_SYS`], [`TPS22964CYZPT` Load Sw], [`0.50 A`], [`WIFI_PWR_EN`], [`ESP32-C6-WROOM-1-N8` (`TMUX1511`/`TXU0304` `I_off` isolated)],
  [`+3V3_TP`], [`3.30 V`], [`+3V3_SYS`], [`TPS22950CDDCR` Load Sw], [`0.02 A`], [`TP_PWR_EN`], [`TT21100` analog capacitive touch `VDDA_TP`],
  [`+3V3_AUDIO_DIG`], [`3.30 V`], [`+3V3_SYS`], [`TPS22950CDDCR` Load Sw], [`0.05 A`], [`AUDIO_DIG_EN`], [`ES9039Q2M` `DVDD`, `45.1584/49.152 MHz` XOs, `FSC-BT1058` I/O],
  [`+1V8_SYS`], [`1.80 V`], [`VSYS`], [`TPS629210DRLR` (`17 V` Buck)], [`0.25 A`], [`MAIN_PWR_EN`], [`TT21100` `1.8 V`, `XU316` `VDDIOB18` (`R285` `0 Ω` bring-up jumper)],
  [`+1V8_MIPI_HOST`], [`1.80 V`], [`+3V3_MCU`], [`LT3042IMSE#PBF` ULN LDO], [`0.03 A`], [`CAM_PWR_EN`], [`RA8P1` `VCC18_MIPI` (`R2`) low-noise D-PHY supply],
  [`+0V9_XU316`], [`0.90 V`], [`+3V3_SYS`], [`TPS62825DMQR` (`2 A` Buck)], [`1.00 A`], [`XU_CORE_EN`], [`XU316` core (strictly sequenced *after* `+1V8_SYS`)],
  [`+5V0_PERIPH`], [`5.00 V`], [`VSYS`], [`TPS629210DRLR` (`17 V` Buck)], [`0.60 A`], [`PERIPH_5V_EN`], [`TPS651851` EPD PMIC, `CAM_3V3` & `BT_VBAT` LDOs, OTG `PP5V` (`R286` `0 Ω` jumper)],
  [`FL_LED_STRINGS`], [`12–30 V`], [`VSYS`], [`2× TPS61165DBVR` Boost], [`0.04 A`], [`FL_COOL/WARM`], [`ED060KHE` Cool (7-LED) & Warm (6-LED) strings (`<= 1.2 W`)],
  [`±5V0_AUDIO`], [`±5.00 V`], [`±5V5_PRE`], [`LT3045` + `LT3094` + `LT3042`], [`0.14 A`], [`AUDIO_AUX_EN`], [`ES9039Q2M` `AVCC`, `OPA1612` I/V–LPF, `2× OPA1622` IEM (`R532/R533`)],
  [`±12V0_HP`], [`±8.5 / ±12 V`], [`VSYS_HP`], [`LT8582EDKD` Boost + Inv], [`0.65 A`], [`DESK_EN` $and$ `4.4mm`], [`2× OPA1656 + 8× BUF634AIDDAR` balanced stage (`R530`, `R534/R535`)],
) <tab-ch0-rails>

== Inter-Sheet Signal Highways & Five-Bus I2C Architecture

Every inter-chip net crossing sheet boundaries belongs to one of four engineered signal highways or the five-bus single-master I2C control plane. Enforcing explicit domain boundaries, series termination, and `I_off` bus isolation at every highway crossing eliminates phantom back-powering and signal-integrity degradation.

#eng_table(
  columns: (1.05fr, 1.85fr, 1.30fr, 1.30fr),
  align: (left, left, left, left),
  text-size: 7.6pt,
  inset: (x: 4.2pt, y: 3.5pt),
  caption: [Master inter-sheet signal highway topology across Sheets P01–P23.],
  [*Highway*], [*End-to-End Chip Path & Sheets*], [*Bus Width, Speed & Impedance*], [*Isolation & Integrity Rules*],
  [*H1 · Compute & Memory*], [`RA8P1` (P05) `<->` `IS42S16320F-6BLI` (P06), `IS25LX512M-JHLE` (P07), `DM3AT` microSD (P08)], [`16-bit` SDRAM (`133 MHz`), `8-bit` OSPI DDR (`133 MHz` `IS25LX512M` cap / `266 MB/s`), `4-bit` `SDHI1` (`50 MHz`), `50 Ω` SE], [`33 Ω` / `22 Ω` / `30 Ω` series damping + `10 kΩ` `OM_0_DQS` PD; `2× TMUX1511` `I_off` + `TPS3808G30` reset gating on `+3V3_SD`],
  [*H2 · Dual USB-C & OTG*], [`J200` (P09) & `J200B` (P23) `<->` `2× TMUXHS221FRSWR` / `TPD6S300A` / `TPS25751S` `<->` `TS3USB221` (P23) `<->` `USB2512B` (P09) `<->` `RA8P1 USBHS` (P05) & `XU316` (P19)], [`480 Mbps` USB 2.0 HS (`90 Ω` diff), PD BMC on `CC1/CC2`, `5 V` OTG via `2× TPS2553`], [Back-to-back `SiS412DN` BBM FETs prevent dual-port backfeed; `30 V` `D+/D-` OVP + wet-port SBU detect inhibits `VBUS_PROT`],
  [*H3 · Display, RF & Imaging*], [`RA8P1` (P05) `->` `SN74AXC8T245/1T45` `->` `ED060KHE` (P13); `TT21100` (P14); `ESP32-C6` (P15); `IMX708` (P16); Controls/Sensors (P17–P18)], [`8-bit` parallel `GLCDC`, `4-bit` `SDIO0`, `2-lane` MIPI CSI-2 (`100 Ω` diff, `672 Mbps/lane`)], [`I_off` isolation on EPD (`AXC`), Touch (`PCA9306`), Radio (`TMUX1511`/`TXU0304`), and Camera (`PCA9306`); `>= 0.40 mm` `EPD_HV` creepage],
  [*H4 · Audiophile Signal Chain*], [`XU316` / `RA8P1 SSI1_B` / `FSC-BT1058` (P19) `->` `SN74CB3Q3253` `->` `ES9039Q2M` `->` `OPA1612` (P20) `->` `OPA1622` / `OPA1656+BUF634AIDDAR` (P21) `->` `K400–K405` Relays `->` `J401/J402` & `TLV320ADC5120` (P22)], [`PCM768` / `DSD512` I2S/DSD, `45.1584 / 49.152 MHz` XOs, balanced analog (`1.51 Vpk` DAC -> `9.76 Vpk` BTL)], [`PCA9306` `0 V`-offset I2C; `1.8 V`-safe `XU_RESET_N`; `LT8582` Fig. 7 inverting; `LM339BPWR` DC / `INA180A2` OC / `TMP1075` thermal / `U459` wet-jack + passive `JACK35/44_MOIST_ADC` (`U1.R12/T12`) / `K404–405` jack mutex],
) <tab-ch0-highways>

All control telemetry uses five strictly single-master I2C buses with zero 7-bit address collisions, `<= 300 ns` Fast-Mode (`400 kHz`) rise-time pull-ups (`2.2 kΩ` on `I2C_PD_LOCAL`, `I2C_PDB_LOCAL`, and `I2C_PWR`; `4.7 kΩ` on `I2C_SENS`; `3.3 kΩ` on `IIC1_CAM`), and `0 V`-offset `PCA9306DCUR` `I_off` bridges wherever downstream silicon specifies $V_(I L,max) = 0.4 " V"$ (`TPS651851`, `ES9039Q2M`) or crosses a power-gated domain (`TT21100`, `IMX708`, `ES9039Q2M`) (@tab-ch0-i2c).

#eng_table(
  columns: (0.95fr, 1.15fr, 0.90fr, 0.58fr, 2.62fr),
  align: (left, left, left, right, left),
  text-size: 7.7pt,
  inset: (x: 4.0pt, y: 3.4pt),
  caption: [Five-bus single-master I2C architecture (zero 7-bit collisions, `400 kHz` compliant, `0 V`-offset `PCA9306` isolation).],
  [*Bus Name*], [*Master (Pins)*], [*Pull-Up Rail / $R_p$*], [*Speed*], [*7-Bit Addresses & Power-Off Isolation*],
  [`I2C_PD_LOCAL`], [`U201` `TPS25751` `I2Cc`], [`LDO_3V3` / `2.2 kΩ`], [`400 kHz`], [`0x50` `U202` `CAT24C512` (Port A patch); `0x6B` `U213` `BQ25798` 2S charger],
  [`I2C_PDB_LOCAL`], [`U201B` `TPS25751` `I2Cc`], [`LDO_3V3_B` / `2.2 kΩ`], [`400 kHz`], [`0x50` `U202B` `CAT24C512` (Port B patch, private dead-battery bus)],
  [`I2C_PWR`], [`RA8P1` `IIC2_A` (`P709/P708`)], [`+3V3_MCU` / `2.2 kΩ`], [`400 kHz`], [`0x20` `U201` Port A; `0x21` `U201B` Port B; `0x33` `U319` `TPS61052`; `0x36` `U212` `MAX17261`; `0x49` `U452` `TMP1075`; `0x68` `U300` `TPS651851` via `U301` `PCA9306` (`EN=PERIPH_5V_EN`)],
  [`I2C_SENS`], [`RA8P1` `IIC0_A` (`P410/P409`)], [`+3V3_MCU` / `4.7 kΩ`], [`400 kHz`], [`0x18` `U320` `LIS2DTW12`; `0x44` `U321` `OPT4001`; `0x24` `TT21100` via `U304` `PCA9306` (`1.8 V`); `0x42` `XU316` & `0x4E` `TLV320ADC5120` via `U404` `PCA9306` (`+3V3_AUDIO_DIG`); `0x48` `ES9039Q2M` via cascaded `U404` + `U424` `PCA9306` (`R557/558 = 10 kΩ` on `+3V3_DAC_AVCC`)],
  [`IIC1_CAM`], [`RA8P1` `IIC1_A` (`P512/P511`)], [`+3V3_MCU` / `3.3 kΩ`], [`400 kHz`], [`0x1A` `Sony IMX708` (`SC1223`) & `0x0C` `DW9807` VCM via `U328` `PCA9306` (`+3.3 kΩ` `R391/392` on `CAM_3V3` -> `1.65 kΩ` parallel, `EN=CAM_3V3`, zero back-power)],
) <tab-ch0-i2c>

== Chip-by-Chip Verification Methodology & Verdict Rubric

To guarantee zero silent omissions between schematic capture, official vendor silicon specifications, and 8-layer PCB fabrication, Chapters 1–10 evaluate *every active chip, RF/camera module, mechanical relay, crystal/oscillator, and critical connector* through a uniform six-pillar engineering protocol:

1. *Pillar 1 — Pin-for-Pin Netlist Provenance (`#chip_signal_flow`):* Every functional pin is traced directly from the live `kicad-cli` XML netlist and `.kicad_sch` files to its exact upstream source (`Ref.Pin`, Sheet) and downstream consumer (`Ref.Pin`, Sheet), explicitly tagging voltage domains and `I_off` isolation boundaries.
2. *Pillar 2 — Live Schematic vs. Vendor Datasheet Comparison (`#chip_figure_pair`):* Each chip pairs a `240 DPI` cropped render of its live Rev 1.1 schematic block alongside the corresponding official vendor datasheet pinout, typical application circuit, or land pattern—flagging any gated/unavailable vendor PDF transparently as `TBD`.
3. *Pillar 3 — First-Principles Mathematical Proof (`#math_proof_box`):* Every regulator feedback divider, inductor ripple/saturation ratio ($I_"sat" > 1.3 times I_"pk"$), MLCC DC-bias derating, crystal load capacitance & negative-resistance margin ($S >= 5 times$), I2C rise time ($t_r = 0.8473 R_p C_"bus" <= 300 " ns"$), filter pole/phase margin, and worst-case junction temperature ($T_j = T_"amb" + P_d R_(theta,J A)$) is derived explicitly.
4. *Pillar 4 — Automated ERC, Visual Excellence & SPICE Cross-Check:* Cross-referenced against zero-error `kicad-cli sch erc --severity-all`, the automated `audit_schematic_excellence.py` suite (zero annotation mismatches, zero orphan junctions, proper power/GND orientation, zero label collisions), and Ngspice transient/AC verification benches (`sim/out/results.json`).
5. *Pillar 5 — Bench Testability & Staged Bring-Up (`#testability_footprint_box`):* Confirms accessible non-BOM test pads (`TP*`), adjacent `GND` probe points, `0 Ω` staged isolation jumpers (`R299`, `R284`, `R285` on `+1V8_SYS`, `R286` on `+5V0_PERIPH`, `R530`, `R532–R535`), and programming/debug interfaces (`J1` SWD, `J303` ESP32-C6 UART, `TP400–TP403, TP407–TP409` XU316 `1.8 V` JTAG — note `TP405`/`TP406` are P22 Audio ADC pads).
6. *Pillar 6 — Footprint Landing Pattern & JLCPCB 8-Layer DFM Audit:* Verifies `.kicad_mod` pad counts, pin-1 alignment, exposed thermal pad segmentation, and clearance against `JLC08161H-3313` 8-layer rules (`0.09/0.10 mm` trace/space, `0.20 mm` hole-to-hole, `0.15 mm` hole-to-copper, `>= 0.40 mm` `EPD_HV` creepage, and unobstructed `2.4 GHz` antenna keepouts for `ESP32-C6-WROOM-1` and `FSC-BT1058`).

#eng_table(
  columns: (1.10fr, 1.55fr, 2.35fr),
  align: (left, left, left),
  text-size: 8.0pt,
  caption: [Standard verification verdicts applied in every `#chip_header` across Chapters 1–10.],
  [*Verdict Badge*], [*Engineering Meaning*], [*Release Gate Requirement*],
  [#verdict_badge("PASS")], [Fully Verified — Production Ready], [Pinout, math margins, ERC/SPICE, testability, and `.kicad_mod` DFM all pass with zero open defects.],
  [#verdict_badge("PASS (PROVISIONAL)")], [Verified Pending Sample Receipt], [Circuit & margins verified, with minor passive tuning deferred to physical module arrival (e.g., `ED060KHE` frontlight $I_f$ resistor).],
  [#verdict_badge("WARN / MINOR")], [Minor Advisory or Watch Item], [Electrically functional with tight margin or bench-bring-up caveat; documented mitigation required during bring-up.],
  [#verdict_badge("FAIL / CRITICAL")], [Blocking Hardware Defect], [Must be resolved and re-verified before Gerber/BOM release (zero `FAIL` badges permitted in final Rev 1.1 sign-off).],
) <tab-ch0-verdicts>

#pagebreak()
== Revision 1.1 Live Verification Telemetry Snapshot

Every metric in this manual is synchronized against the final converged Wave 5 KiCad 10 database (`ereader_rev1`, Rev 1.1):

#eng_table(
  columns: (1.50fr, 1.35fr, 2.35fr),
  align: (left, left, left),
  text-size: 7.5pt,
  inset: (x: 4.0pt, y: 3.1pt),
  caption: [Revision 1.1 converged schematic, BOM, footprint, automated-check, and SPICE telemetry baseline.],
  [*Verification Metric*], [*Converged Rev 1.1 Value*], [*Scope & Key Hardened Parts*],
  [Schematic & Netlist Inventory], [`23` sheets · `1,330` netlist comps], [`1,147` canonical BOM rows (`0` `?` refs, `0` DNP), `183` `in_bom=no` (`173` `TP*` + `4` `MH` + `6` DNP)],
  [Automated Quality & SPICE Gates], [`0` ERC · `0/391` audit · `7/7` · `14/14`], [`0` ERC errors/warnings, `0/391` excellence defects, `7/7` Python check scripts `PASS`, `14/14` Ngspice sims `PASS`],
  [Footprint Library & Parity], [`25` custom / `98` unique FPs], [`1,330/1,330` exact symbol-to-footprint pin-pad parity (`JLC08161H-3313` 8-layer DFM verified)],
  [Key Rev 1.1 Silicon & Passive ECOs], [Zero open `CRIT`/`MAJ` items], [`2× TMUXHS221FRSWR`, `LM339BPWR`, `8× BUF634AIDDAR`, `U459`, `XGL4030-682MEC`, `B340A-13-F`, `R274=32.4 kΩ`, `FB200=BLM18SG121TN1D`, `R163` `OM_0_DQS` `10 kΩ` PD, `D421`/`R572–573`/`C521–522`/`TP460–461` `JACK35/44_MOIST_ADC`, `C523–C542` bypasses],
) <tab-ch0-rev11-telemetry>

#design_rationale(title: "Master 6-Part DNP Placement Guide & Passive Aux-Jack Moisture Sensing (Wave 5)")[
  *Master 6-Part DNP Placement Guide (P01 Root Sheet):* All six intentional Do-Not-Populate components carry `(dnp yes)` and `(in_bom no)` so they never pollute PCBA pick-and-place BOMs:
  - *P10 (`R250`, `104JT-025 100 kΩ` NTC):* Leave DNP when the 4-wire 2S battery pack includes an internal NTC on `J201.4`; populate *only* for 3-wire packs lacking a pack thermistor (otherwise parallel resistance halves $R_"NTC"$ to `50 kΩ` and shifts JEITA thresholds).
  - *P10 (`R258`/`R259`, `4.7 kΩ` `I2C_PWR`; `R260`/`R262`, `4.7 kΩ` `I2C_PD_LOCAL`):* Leave DNP in normal assembly because master pull-ups are already populated on P09 (`R213`/`R214` and `R210`/`R211`, `2.2 kΩ`); populate *only* for standalone P10 bench bring-up.
  - *P23 (`R235B`, `100 kΩ` `ADCIN1`):* Leave DNP to lock Port B `U201B` (`TPS25751S`) at `0x21` (`DIV = 0.0`, SafeMode `#2`); populate *only* if intentionally overriding the `ADCIN1` bootstrap divider.

  *Passive Aux-Jack Moisture ADC Sensing (`P22` -> `P05`):* Alongside the digital wet-jack latch (`U459`), `J401` (`3.5 mm`) and `J402` (`4.4 mm`) detection nodes (`DET35_FILT`/`DET44_FILT`, clamped by `D421`/`D420`) feed passive `10 kΩ` / `100 nF` RC taps (`R572`/`C521` -> `JACK35_MOIST_ADC` -> `U1.R12`/`AN003`; `R573`/`C522` -> `JACK44_MOIST_ADC` -> `U1.T12`/`AN007`) so firmware distinguishes dry empty (`~3.3 V`), conductive moisture film (`0.5–2.8 V`, blocking relays and `±12 V`), and seated dry plug (`~0 V`) with zero audio-path load.
]

#design_rationale(title: "How to Navigate Chapters 1–10")[
  Each subsequent chapter opens with a subsystem verification scorecard and then walks chip-by-chip through every active IC, module, relay, crystal, and critical connector on its assigned schematic sheets. Every chip entry follows the same scannable five-block cadence: `#chip_header` -> `#chip_signal_flow` -> `#chip_figure_pair` -> `#math_proof_box` -> `#testability_footprint_box`. Global cross-cutting audits—including the master I2C bus table, 173-pad bench test map, custom footprint DFM dossier, and BOM sign-off summary—are consolidated in Chapter 10.
]
