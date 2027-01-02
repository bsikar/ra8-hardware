# `ra8-dap-ereader` — RA8 Open-Hardware E-Reader, Digital Audio Player & Desktop Amp

Companion hardware repository for **[bsikar/ra8-dap-ereader](https://github.com/bsikar/ra8-dap-ereader)**.

An open-hardware pocket **6" E-Ink E-Reader** and **DAC & balanced headphone amplifier** — housed inside a bead-blasted **dark-graphite anodized 6061-T6 aluminum frame** with a **flush crystal-clear rear glass window** showcasing the gold-plated 16-layer circuit board inside. *(Rev 1.0 scope update: rear camera, flash LED, and shutter button `SW305` removed; `MK400` MEMS mic + `U450` ADC retained.)*

> **Project Status (`purchasing_authorized: false`):** All **23 KiCad 10 schematic sheets (Rev 1.0)** (`0` ERC errors/warnings, `1,330` netlist components / `1,147` canonical BOM rows / `173` test points), **14/14 Ngspice analog/power/safety simulations**, the **260-page Chip-by-Chip Hardware Verification Manual**, the **PCB Placement Guide** ([`ra8-dap-ereader_rev1_pcb_placement_guide.pdf`](docs/ra8-dap-ereader_rev1_pcb_placement_guide.pdf)), and the **native Autodesk Fusion `RA8-ENC-V4-TOPLEFT_RevC` CNC enclosure** (`128/128` watertight solids, `0` overlaps, `0` PCBA collisions, `0.00 mm³` RF metal overlap) live in this directory. The **16-layer JLCPCB `JLC16161H-3313` ENIG POFV PCB** (`1.6028 mm`, `0` DRC errors, `0` isolated copper, `0` real schematic parity issues, `0` blind/buried vias, `24/24` filled zones) is actively undergoing its live KiCad 10 GUI manual routing pass on `main` (**Stage 6A-1 complete**: `760/762` non-zone nets, `99.74%`; `763/776` all multi-pad nets, `98.32%`). The initial `0`-unconnected 16L routing checkpoint is preserved untouched on historical branch [`v1`](https://github.com/bsikar/ra8-hardware/tree/v1) (`f6a2906`). Production orders must specify **JLCPCB Impedance Control (`90 Ω` USB / `100 Ω` CSI `±10%`)**. Do not purchase parts or submit fabrication orders until final routing and 5-auditor sign-off are complete.

| Front 3/4 — CNC Al-6061 & 6" E-Ink | Rear 3/4 — Clear AR Glass, High Top-Left Camera & Real 16L PCBA |
| :---: | :---: |
| ![Front 3/4 — CNC Al-6061 & 6" E-Ink](images/fusion_enclosure/topleft_revc_front_34.png) | ![Rear 3/4 — Clear AR Glass, High Top-Left Camera & Real 16L PCBA](images/fusion_enclosure/topleft_revc_rear_34.png) |
| **Internal Cutaway — 2S LiPo, Copper Spreader, 6 Omron Relays & 16L PCBA** | **Top 16-Layer Circuit Board (`F.Cu`)** |
| ![Internal Cutaway — 2S LiPo, Copper Spreader, 6 Omron Relays & 16L PCBA](images/fusion_enclosure/topleft_revc_internal_xray.png) | ![Top 16-Layer Circuit Board (F.Cu)](exports/pages/pcb_L01_F_Cu.png) |

---

## What's Inside — Explained Simply (No Engineering Degree Needed)

If you don't normally read datasheets or circuit specs, here is what every major part actually does in everyday use:

| Feature | What's Inside | What It Means For You |
| :--- | :--- | :--- |
| **Paper-Like Screen** | **6" E-Ink Carta 1300** display + **warm/cool LED frontlight** + capacitive touch | Reads just like real printed ink in bright sunlight with zero glare, uses almost zero power while holding a page, and smoothly fades from crisp daylight white to warm amber at night. Built with zero-leakage hardware isolation (`I_off`) so a future Rev 2 drop-in OLED upgrade is documented too. |
| **Hi-Fi Music Engine** | **ESS ES9039Q2M** stereo DAC + **XMOS XU316** USB audio processor + dual low-noise **OPA1656** I/V stages + **8× BUF634A** output buffers | **DAC** stands for Digital-to-Analog Converter — it turns digital music files (up to `768 kHz` PCM / `DSD512`) into clean electrical waves your headphones play. Pairing it with a `< 1.0 µVrms` noise-floor, high-current headphone amplifier works cleanly for both sensitive IEMs **and** demanding planar magnetic headphones. |
| **Two Headphone Jacks (Smart Relay Switch)** | **`3.5 mm`** single-ended jack + **`4.4 mm` balanced** jack switched by physical **Omron (`K404`/`K405`) relays** | You can plug into either jack and switch between them in software. Physical miniature mechanical relays isolate the unused jack completely so high voltage can never reach standard earbuds and two headphones never drag down each other's sound quality. Both built-in **MEMS mic** and inline headset mics are supported (`TLV320ADC5120`). |
| **Full Power Anywhere (Battery, Charger, or Laptop)** | **±8.5 V** (low-impedance / IEM) & **±12.0 V** (high-swing planar) bipolar rails + **`2S1P 3500 mAh` battery** | Drives big over-ear planar headphones directly off the internal battery, off a regular `5 V / 2 A` charger, *or* off a `20 V` USB-C fast charger — never locked behind needing a wall brick. |
| **Two "Plug-Anywhere" USB-C Ports** | **Dual symmetric USB-C** (`J200` & `J200B`) with smart power & data muxing (`TPS25751S`, `TS3USB221`, `USB2512B` hub) | Plug a laptop, phone, power bank, or flash drive into **either port** — no memorizing which hole does what. You can even plug a phone into one port for music while plugging a charger into the other port, drag-and-drop books/FLACs over USB without removing the SD card, or charge from two power sources safely. Includes **wet-port sensing** that blocks charging if liquid shorts a connector. |
| **Lossless Wireless** | **ESP32-C6** (Wi-Fi 6 + BLE) + **Qualcomm QCC5181** (`FSC-BT1058`: **LDAC, aptX Lossless, LE Audio**) | Fast Wi-Fi library sync without slow, bloated OS background apps, plus wireless CD/hi-res Bluetooth streaming. |
| **Main Brain** | **Renesas RA8P1** (`1 GHz` Arm Cortex-M85 + M33) + `64 MiB` SDRAM + `64 MiB` Flash | Fast microcontroller instead of a power-hungry phone processor: turns on almost instantly and stretches battery life instead of draining overnight. |
| **Physical Controls & microSD** | **5 side tactile buttons** (`SW300–SW304`: page turn, volume, power) + **side microSD door** | Clean flush clear-glass back (rear camera, flash, and `SW305` shutter removed in Rev 1.0), quick-access side microSD card tray, and tactile page-turn & volume buttons. |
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

Unlike mass-produced consumer hardware, building **one** custom mixed-signal prototype at home carries real prototype tooling costs (all components are **100% off-the-shelf DigiKey / Mouser / standard modules — zero scalped devices**):

- **All On-Board Electronics (`252` unique PCB MPNs / `1,074` populated placements in the cost snapshot; `1,147` canonical BOM rows in `exports/ra8-dap-ereader_rev1_bom.csv`):** **`$593.54`** (`specs/bom_cost_and_sourcing.json`)
- **Off-Board Modules (6" E-Ink assembly `$104.99` + RPi Camera Module 3 `$25.00` + 2S LiPo `$24.00`):** **`$153.99`**
- **16-Layer PCB Fabrication, Double-Sided Assembly Setup & CNC Metal/Glass Case:** **`$264.50`** amortized (`$495.00` first-proto MOQ outlay — *prior 8-layer estimate; 16-layer fab quote refresh pending*)
- **Total:** **`$1,012.03`** amortized unit cost (**`$1,242.53`** first prototype cash outlay)

Every engineering justification, component comparison, SPICE derivation, thermal analysis, 173-pad test-point map (`TP1–TP461`), and staged bring-up guide lives in the Rev 1.0 [`ra8-dap-ereader_rev1_chip_verification_manual.pdf`](docs/ra8-dap-ereader_rev1_chip_verification_manual.pdf), the [`ra8-dap-ereader_rev1_design_doc.pdf`](docs/ra8-dap-ereader_rev1_design_doc.pdf) Engineering Reference Manual, and the [`ra8-dap-ereader_rev1_engineering_primer.pdf`](docs/ra8-dap-ereader_rev1_engineering_primer.pdf) Engineering Primer.

---

## For Engineers: Quick Architecture, Flashing & Directory Guide

### Core Specifications
- **Firmware:** **[bsikar/ra8-dap-ereader](https://github.com/bsikar/ra8-dap-ereader)**
- **Schematic:** `23` pages in KiCad 10 (`ra8-dap-ereader_rev1.kicad_sch`, **Rev 1.0**), `1,330` netlist components (`1,147` canonical BOM rows, `173` test points, `6` documented DNP parts, `0` `?` refs), `0` ERC errors / `0` warnings.
- **PCB:** `112.0 × 154.0 × 1.6028 mm`, **16-layer JLCPCB `JLC16161H-3313` ENIG** with **100% standard through-hole POFV (Via-in-Pad)** — **zero blind or buried vias**, `0` DRC errors, `0` schematic parity issues (`0.15/0.25 mm` & `0.20/0.35 mm` vias; `0.50 mm` edge clearance; `0.40 mm` `EPD_HV` creepage; order with JLCPCB Impedance Control `90 Ω` USB / `100 Ω` CSI `±10%`).
- **Control Buses:** `5` I2C domains (`17` target devices across `I2C_PD_LOCAL`, `I2C_PDB_LOCAL`, `I2C_PWR`, `I2C_SENS`, `IIC1_CAM`); `ESP32-C6` bridges to `RA8P1` via isolated **4-bit SDIO (`ESP-Hosted-MCU`)** + **4-wire flow-controlled UART**.

### Flashing & Fuel Gauge (Bench Bring-Up)
- **Renesas `RA8P1` (`U1`):** Standard 10-pin ARM Cortex SWD header **`J1`** (supported by **`ra8_probe`** from [`bsikar/ra8-probe`](https://github.com/bsikar/ra8-probe) over CMSIS-DAP or J-Link OB, **SEGGER J-Link**, or **Renesas E2 Lite** with a `14→10` SWD adapter — no proprietary 14-pin RX72N header needed), plus **`TP1`** (`RESET`) & **`TP2`** (`BOOT_MD`) for USB-DFU recovery (`ra8_probe` or `rfp-cli`) over either USB-C port.
- **Espressif `ESP32-C6` (`U309`):** **`J303`** `1×5` `1.27 mm` UART/Boot header (`TX/RX/IO9/3V3/GND`) + **`TP310–TP312`** (`+3V3_RADIO`, `RADIO_PG`, `C6_EN`), or in-system recovery directly from `RA8P1`.
- **Fuel Gauge (`U212` `MAX17261METD+T`):** Uses **ModelGauge m5 EZ** (`+3V3_AON`, `I2C_PWR @ 0x36`). **No flashing required** — `RA8P1` initializes 4 volatile I2C configuration registers on cold pack insertion.
- **XMOS `XU316` (`U400`/`U401`):** Initial QSPI flash via `U401` SOIC-8 Pomona clip (`TP400–TP403` `xTAG`), then USB-C `dfu-util`.

### Directory Map
- `.` — KiCad 10 project (`ra8-dap-ereader_rev1.kicad_{pro,sch,pcb,dru}`), `22` subsheets, `fp-lib-table` & `sym-lib-table` pointing to shared `../libs/`.
- `docs/` — Chip-by-Chip Hardware Verification Manual ([`ra8-dap-ereader_rev1_chip_verification_manual.pdf`](docs/ra8-dap-ereader_rev1_chip_verification_manual.pdf), Rev 1.0), Engineering Reference Manual ([`ra8-dap-ereader_rev1_design_doc.pdf`](docs/ra8-dap-ereader_rev1_design_doc.pdf)), First-Principles Engineering Primer ([`ra8-dap-ereader_rev1_engineering_primer.pdf`](docs/ra8-dap-ereader_rev1_engineering_primer.pdf)), PCB Placement Guide ([`ra8-dap-ereader_rev1_pcb_placement_guide.pdf`](docs/ra8-dap-ereader_rev1_pcb_placement_guide.pdf)), architecture & trade studies (`docs/architecture/`), bring-up plan ([`bringup_and_validation_plan.md`](docs/bringup_and_validation_plan.md)), and pinout authority (`docs/reference/`).
- `mechanical/` — Native Autodesk Fusion enclosure export (`RA8-ENC-V4-TOPLEFT_RevC.step`), Build123d parametric CNC CAD (`build_enclosure.py`), mechanical BOM ([`mechanical_bom.csv`](mechanical/mechanical_bom.csv)), STEP/STL parts (`mechanical/exports/`), and Blender Cycles studio scripts.
- `images/fusion_enclosure/` — 7 photoreal Blender Cycles studio renders of `RA8-ENC-V4-TOPLEFT_RevC`.
- `exports/` — Schematic PDF (`ra8-dap-ereader_rev1.pdf`), 19-page routed PCB PDF (`ra8-dap-ereader_rev1_pcb.pdf`), BOM CSV, XML netlist, DRC/ERC JSONs, and rendered PNGs (`exports/pages/`, `exports/renders/`).
- `scripts/` — Verification scripts (`check_*.py`, `check_full_board.py`), 3D model generator/attacher (`gen_3d_*.py`, `attach_3d_models.py`), and Typst figure generator (`gen_doc_figures.py`).
- `sim/` — Complete **14-bench** `ngspice` regression suite (`python sim/run_all.py`, `14/14` PASS).
- `../libs/` — Shared KiCad 10 symbol, footprint, and 3D STEP libraries reused across devices in `bsikar/ra8-hardware`.

### Reproducible Verification Suite

**Headless Pure-Python Checks (run automatically in GitHub Actions CI on `ubuntu-latest`, zero CAD desktop dependencies):**
```sh
python3 ra8-dap-ereader/scripts/check_power_budget.py
python3 ra8-dap-ereader/scripts/check_pinmux.py
python3 ra8-dap-ereader/scripts/check_mcu_core.py
python3 ra8-dap-ereader/scripts/check_memory.py
python3 ra8-dap-ereader/scripts/check_power.py
python3 ra8-dap-ereader/scripts/check_peripherals.py
python3 ra8-dap-ereader/scripts/check_audio.py
```

**Local Workstation / Hardware-Tool Checks (require local KiCad 10 footprints/`pcbnew` or `ngspice` + `numpy`/`matplotlib`):**
```sh
python3 ra8-dap-ereader/scripts/check_full_board.py
python3 ra8-dap-ereader/sim/run_all.py
```
