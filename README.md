# RA8 Open-Hardware E-Reader, Audiophile DAP & Desktop Amp (`ra8-hardware`)

[![Hardware Verification CI](https://github.com/bsikar/ra8-hardware/actions/workflows/ci.yml/badge.svg)](https://github.com/bsikar/ra8-hardware/actions/workflows/ci.yml)

An open-hardware pocket **6" E-Ink E-Reader**, **studio-grade DAC & balanced headphone amplifier**, and **12 MP autofocus point-and-shoot camera** — housed inside a bead-blasted **dark-graphite anodized 6061-T6 aluminum frame** with a **crystal-clear AR rear glass window** showcasing the gold-plated 16-layer circuit board inside.

> **Project Status (`purchasing_authorized: false`):** All **23 KiCad 10 schematic sheets (Rev 1.1)** (`0` ERC errors/warnings, `1,330` netlist components / `1,147` canonical BOM rows / `173` test points), **14/14 Ngspice analog/power/safety simulations**, the **260-page Chip-by-Chip Hardware Verification Manual**, the **PCB Placement Guide** ([`ereader_rev1_pcb_placement_guide.pdf`](docs/ereader_rev1_pcb_placement_guide.pdf)), and the **native Autodesk Fusion `RA8-ENC-V4-TOPLEFT_RevC` CNC enclosure** (`128/128` watertight solids, `0` overlaps, `0` PCBA collisions, `0.00 mm³` RF metal overlap) are verified in this repository. The **16-layer JLCPCB `JLC16161H-3313` ENIG POFV PCB** (`1.6028 mm`, `0` DRC errors, `0` schematic parity issues, `0` blind/buried vias, `24/24` filled zones) is actively undergoing its live KiCad 10 GUI manual routing pass on `main` (**Stage 5A complete**: `462/763` multi-pad nets routed, `60.6%`; remaining Stages 5B/6 in progress). The initial `0`-unconnected 16L routing checkpoint is preserved untouched on historical branch [`v1`](https://github.com/bsikar/ra8-hardware/tree/v1) (`f6a2906`). Production orders must specify **JLCPCB Impedance Control (`90 Ω` USB / `100 Ω` CSI `±10%`)**. Do not purchase parts or submit fabrication orders until final routing signoff is complete.

| Front 3/4 — CNC Al-6061 & 6" E-Ink | Rear 3/4 — Clear AR Glass, High Top-Left Camera & Real 16L PCBA |
| :---: | :---: |
| ![Front 3/4 — CNC Al-6061 & 6" E-Ink](images/fusion_enclosure/topleft_revc_front_34.png) | ![Rear 3/4 — Clear AR Glass, High Top-Left Camera & Real 16L PCBA](images/fusion_enclosure/topleft_revc_rear_34.png) |
| **Internal Cutaway — 2S LiPo, Copper Spreader, 6 Omron Relays & 16L PCBA** | **Top 16-Layer Circuit Board (`F.Cu`)** |
| ![Internal Cutaway — 2S LiPo, Copper Spreader, 6 Omron Relays & 16L PCBA](images/fusion_enclosure/topleft_revc_internal_xray.png) | ![Top 16-Layer Circuit Board (F.Cu)](exports/pages/pcb_top.png) |

---

## What's Inside — Explained Simply (No Engineering Degree Needed)

If you don't normally read datasheets or circuit specs, here is what every major part actually does in everyday use:

| Feature | What's Inside | What It Means For You |
| :--- | :--- | :--- |
| **Paper-Like Screen** | **6" E-Ink Carta 1300** display + **warm/cool LED frontlight** + capacitive touch | Reads just like real printed ink in bright sunlight with zero glare, uses almost zero power while holding a page, and smoothly fades from crisp daylight white to warm amber at night. Built with zero-leakage hardware isolation (`I_off`) so a future Rev 2 drop-in OLED upgrade is documented too. |
| **Hi-Fi Music Engine** | **ESS ES9039Q2M** flagship DAC + **XMOS XU316** USB audio processor + dual ultra-low-noise **OPA1656** I/V stages + **8× BUF634A** output buffers | **DAC** stands for Digital-to-Analog Converter — it turns digital music files (up to studio-master `768 kHz / DSD512`) into clean electrical waves your headphones play. Pairing it with a quiet, high-current headphone amplifier gives pitch-black silence for sensitive earbuds **and** plenty of muscle for hard-to-drive planar magnetic headphones. |
| **Two Headphone Jacks (Smart Relay Switch)** | **`3.5 mm`** single-ended jack + **`4.4 mm` balanced** jack switched by physical **Omron (`K404`/`K405`) relays** | You can plug into either jack and switch between them in software. Physical miniature mechanical relays isolate the unused jack completely so high voltage can never reach standard earbuds and two headphones never drag down each other's sound quality. Both built-in **MEMS mic** and inline headset mics are supported (`TLV320ADC5120`). |
| **Full Power Anywhere (Battery, Charger, or Laptop)** | **±8.5 V** (low-impedance / IEM) & **±12.0 V** (high-swing planar) bipolar rails + **`2S1P 3500 mAh` battery** | Drives big over-ear planar headphones directly off the internal battery, off a regular `5 V / 2 A` charger, *or* off a `20 V` USB-C fast charger — never locked behind needing a wall brick. |
| **Two "Plug-Anywhere" USB-C Ports** | **Dual symmetric USB-C** (`J200` & `J200B`) with smart power & data muxing (`TPS25751S`, `TS3USB221`, `USB2512B` hub) | Plug a laptop, phone, power bank, or flash drive into **either port** — no memorizing which hole does what. You can even plug a phone into one port for music while plugging a charger into the other port, drag-and-drop books/FLACs over USB without removing the SD card, or charge from two power sources safely. Includes **wet-port sensing** that blocks charging if liquid shorts a connector. |
| **Lossless Wireless** | **ESP32-C6** (Wi-Fi 6 + BLE) + **Qualcomm QCC5181** (`FSC-BT1058`: **LDAC, aptX Lossless, LE Audio**) | Fast Wi-Fi library sync without slow, bloated OS background apps, plus wireless CD/hi-res Bluetooth streaming. |
| **Main Brain** | **Renesas RA8P1** (`1 GHz` Arm Cortex-M85 + M33) + `64 MiB` SDRAM + `64 MiB` Flash | Fast microcontroller instead of a power-hungry phone processor: turns on almost instantly and stretches battery life instead of draining overnight. |
| **Point-and-Shoot Camera & Controls** | **12 MP autofocus camera** (`RPi Camera Module 3 / IMX708`) + **LED flash** + **side shutter button** + **side microSD door** | Embedded rear camera in a chamfered anodized pill on the top-left back, quick-access phone-style side microSD card tray, and crisp tactile page-turn & volume buttons. |
| **Clear-Back CNC Case** | Bead-blasted dark-graphite anodized **6061-T6 Aluminum** + **crystal-clear AR rear glass window** + **color-matched dark-graphite satin PPS top wireless crown** | Tough metal perimeter with exposed flush Torx T6 screws, clear rear AR glass window showing the routed 16-layer electronics inside, and a dielectric top wireless crown so Wi-Fi and Bluetooth signals escape without getting blocked by metal. |

---

## Built-In Hardware Safety (10 Independent Protections)

Software bugs should never blow up a \$1,000 pair of headphones or a lithium battery. Rev 1 puts **10 hardware-level safeguards** in copper and logic gates outside the CPU:

1. **Over-Current Latch (`> 2.50 A`):** Instantly trips `U437` (`LT8582`) and opens output relays if the headphone amp draws dangerous current; stays latched off until reset.
2. **Jack ESD Guards:** Transient diodes (`PESD18VF1BL`) on every pin of both the `3.5 mm` and `4.4 mm` jacks block static shocks without affecting audio clarity.
3. **Reversed-Battery Fuse (`D215` + `5 A` Fuse):** Protects the board if a battery plug is ever wired backward.
4. **Hardware Thermal Cutoff (`TMP1075` + `U457`):** Automatically drops high-swing desktop power if amplifier temperatures exceed safe limits, independent of software.
5. **Dual-Jack Relay Lockout (`K404`/`K405`):** Guarantees only one headphone jack can ever connect to the amplifier at a time.
6. **Watchdog & Fail-Safe Pull-Downs (`100 kΩ`):** If the microcontroller resets or hangs (`IWDT`), all high-voltage audio rails and relays drop safely OFF within microseconds.
7. **Anti-Pop & DC Offset Guard (`K400–K403` + `LM339`):** Mutes cleanly when plugging/unplugging headphones and cuts output in `< 20 ms` if harmful DC voltage appears.
8. **Static Drain & High-Voltage Creepage:** E-Ink high-voltage (`+22 V / −20 V`) traces maintain `≥ 0.40 mm` air/board spacing, and chassis metal bleeds static safely through `1 MΩ || 10 nF`.
9. **Battery Crush/Abrasion Armor:** Dedicated Kapton + Poron foam pad (`Part 16`) isolates the lithium battery pack inside the CNC frame.
10. **Staged Bring-Up Jumpers:** Seven isolated `0 Ω` test bridges let builders verify power rails empty first before connecting expensive chips.

---

## What It Costs to Build (Honest Prototype Reality Check)

Unlike mass-produced consumer hardware, building **one** flagship custom mixed-signal prototype at home carries real prototype tooling costs (all components are **100% off-the-shelf DigiKey / Mouser / standard modules — zero scalped devices**):

- **All On-Board Electronics (`252` unique PCB MPNs / `1,074` populated placements in the Rev 1.0 cost snapshot; `1,147` canonical BOM rows in Rev 1.1 `exports/ereader_rev1_bom.csv`):** **`$593.54`** (`specs/bom_cost_and_sourcing.json`)
- **Off-Board Modules (6" E-Ink assembly `$104.99` + RPi Camera Module 3 `$25.00` + 2S LiPo `$24.00`):** **`$153.99`**
- **16-Layer PCB Fabrication, Double-Sided Assembly Setup & CNC Metal/Glass Case:** **`$264.50`** amortized (`$495.00` first-proto MOQ outlay — *prior 8-layer estimate; 16-layer fab quote refresh pending*)
- **Total:** **`$1,012.03`** amortized unit cost (**`$1,242.53`** first prototype cash outlay)

Every engineering justification, component comparison, SPICE derivation, thermal analysis, 173-pad test-point map (`TP1–TP461`), and staged bring-up guide lives in the Rev 1.1 [`ereader_rev1_chip_verification_manual.pdf`](docs/ereader_rev1_chip_verification_manual.pdf) Chip-by-Chip Hardware Verification Manual, the [`ereader_rev1_design_doc.pdf`](docs/ereader_rev1_design_doc.pdf) Engineering Reference Manual, and the [`ereader_rev1_engineering_primer.pdf`](docs/ereader_rev1_engineering_primer.pdf) Engineering Primer.

---

## For Engineers: Quick Architecture, Flashing & Repository Guide

### Core Specifications
- **Schematic:** `23` pages in KiCad 10 (`ereader/ereader_rev1.kicad_sch`, **Rev 1.1**), `1,330` netlist components (`1,147` canonical BOM rows, `173` test points, `6` documented DNP parts, `0` `?` refs), `0` ERC errors / `0` warnings.
- **PCB:** `112.0 × 154.0 × 1.6028 mm`, **16-layer JLCPCB `JLC16161H-3313` ENIG** with **100% standard through-hole POFV (Via-in-Pad)** — **zero blind or buried vias**, `0` DRC errors, `0` schematic parity issues, `24/24` filled zones (`0.15/0.25 mm` & `0.20/0.35 mm` vias; `0.50 mm` edge clearance; `0.40 mm` `EPD_HV` creepage; `main` at Stage 5A live GUI routing with `462/763` multi-pad nets routed, historical `v1` @ `f6a2906` frozen at `0` unconnected; order with JLCPCB Impedance Control `90 Ω` USB / `100 Ω` CSI `±10%`).
- **Control Buses:** `5` I2C domains (`17` target devices across `I2C_PD_LOCAL`, `I2C_PDB_LOCAL`, `I2C_PWR`, `I2C_SENS`, `IIC1_CAM`); `ESP32-C6` bridges to `RA8P1` via isolated **4-bit SDIO (`ESP-Hosted-MCU`)** + **4-wire flow-controlled UART**.

### Flashing & Fuel Gauge (Bench Bring-Up)
- **Renesas `RA8P1` (`U1`):** Standard 10-pin ARM Cortex SWD header **`J1`** (plugs straight into **SEGGER J-Link**, or **Renesas E2 Lite** with a `14→10` SWD adapter — no proprietary 14-pin RX72N header needed), plus **`TP1`** (`RESET`) & **`TP2`** (`BOOT_MD`) for USB-DFU recovery (`rfp-cli`) over **USB-C Port A (`J200`)** (hardware default `USB_PORT_SEL=0` before firmware boots).
- **Espressif `ESP32-C6` (`U309`):** **`J303`** `1×5` `1.27 mm` UART/Boot header (`TX/RX/IO9/3V3/GND`) + **`TP310–TP312`** (`+3V3_RADIO`, `RADIO_PG`, `C6_EN`), or in-system recovery directly from `RA8P1`.
- **Fuel Gauge (`U212` `MAX17261METD+T`):** Uses **ModelGauge m5 EZ** (`+3V3_AON`, `I2C_PWR @ 0x36`). **No flashing required** — `RA8P1` initializes 4 volatile I2C configuration registers on cold pack insertion.
- **XMOS `XU316` (`U400`/`U401`):** Initial QSPI flash via `U401` SOIC-8 Pomona clip (`TP400–TP403` `xTAG`), then USB-C `dfu-util`.

### Repository Map
- `ereader/` — KiCad 10 project, `23`-sheet Rev 1.1 schematic, and 16-layer PCB (`ereader_rev1.kicad_pcb`, `ereader_rev1.kicad_dru`, Stage 5A live GUI manual routing in progress on `main`; initial `0`-unconnected snapshot preserved on branch `v1`).
- `docs/` — Chip-by-Chip Hardware Verification Manual ([`ereader_rev1_chip_verification_manual.pdf`](docs/ereader_rev1_chip_verification_manual.pdf), Rev 1.1), Engineering Reference Manual ([`ereader_rev1_design_doc.pdf`](docs/ereader_rev1_design_doc.pdf)), First-Principles Engineering Primer ([`ereader_rev1_engineering_primer.pdf`](docs/ereader_rev1_engineering_primer.pdf)), PCB Placement Guide ([`ereader_rev1_pcb_placement_guide.pdf`](docs/ereader_rev1_pcb_placement_guide.pdf) & `docs/pcb_placement_plan/`), architecture & trade studies (`docs/architecture/`), bring-up plan ([`bringup_and_validation_plan.md`](docs/bringup_and_validation_plan.md)), and pinout authority (`docs/reference/`).
- `mechanical/` — Native Autodesk Fusion enclosure export ([`RA8-ENC-V4-TOPLEFT_RevC.step`](mechanical/fusion_exports/RA8-ENC-V4-TOPLEFT_RevC.step) & `mechanical/fusion_exports/release_manifest.json`), Build123d parametric CNC CAD (`build_enclosure.py`), mechanical BOM ([`mechanical_bom.csv`](mechanical/mechanical_bom.csv)), STEP/STL parts (`mechanical/exports/`), and Cycles + OIDN studio scripts (`render_enclosure_studio.py`, `render_rear_variants.py`, `render_pcb_studio.py`).
- `images/fusion_enclosure/` — 7 photoreal Blender Cycles studio renders of `RA8-ENC-V4-TOPLEFT_RevC` with the real signed-off 16L PCBA.
- `exports/` — Schematic PDF (`ereader_rev1.pdf`), BOM CSV, XML netlist, DRC/ERC JSONs, and rendered PNGs (`exports/pages/`, `exports/renders/`).
- `scripts/` — Verification scripts (`check_*.py`, `check_full_board.py`), 3D model generator/attacher (`gen_3d_*.py`, `attach_3d_models.py`), and Typst figure generator (`gen_doc_figures.py`). Legacy routing/placement scripts have been removed; **placement follows `docs/ereader_rev1_pcb_placement_guide.pdf`.**
- `sim/` — Complete **14-bench** `ngspice` analog, PD/wet-port, EPD, DAC LPF, noise/SNR, DC guard, OC latch, and mic bias regression suite (`python sim/run_all.py`, `14/14` PASS).

### Reproducible Verification Suite

**Headless Pure-Python Checks (run automatically in GitHub Actions CI on `ubuntu-latest`, zero CAD desktop dependencies):**
```sh
python3 scripts/check_power_budget.py
python3 scripts/check_pinmux.py
python3 scripts/check_mcu_core.py
python3 scripts/check_memory.py
python3 scripts/check_power.py
python3 scripts/check_peripherals.py
python3 scripts/check_audio.py
```

**Local Workstation / Hardware-Tool Checks (require local KiCad 10 footprints/`pcbnew` or `ngspice` + `numpy`/`matplotlib`):**
```sh
# Final pre-fabrication board sign-off gate (enforces 0 unconnected nets after Stage 6 completion + KiCad 10 libs)
python3 scripts/check_full_board.py

# 14-bench ngspice analog, power, audio & safety simulation suite (pass --no-plots to skip matplotlib)
python3 sim/run_all.py
```

### Related RA8 Ecosystem Repositories
- [`ra8-firmware`](https://github.com/bsikar/ra8-firmware) — Bare-metal Zig firmware, HAL, and drivers for Renesas RA8 targets
- [`ra8-emulator`](https://github.com/bsikar/ra8-emulator) — Cycle/peripheral RA8 emulator, host shell, and PWA workbench
- [`ra8-dap-ereader`](https://github.com/bsikar/ra8-dap-ereader) — Host tools & runtime media/translation asset pipeline for the RA8 e-reader/DAP
- [`ra8-target-model`](https://github.com/bsikar/ra8-target-model) — Shared RA8 silicon/target metadata models
- [`ra8-ci`](https://github.com/bsikar/ra8-ci) — Ephemeral multi-tier CI fleet and HIL lab infrastructure
