# `ra8-hardware` — Open-Hardware Multi-Device Monorepo

[![Hardware Verification CI](https://github.com/bsikar/ra8-hardware/actions/workflows/ci.yml/badge.svg)](https://github.com/bsikar/ra8-hardware/actions/workflows/ci.yml)

Home for open-hardware **Renesas RA8** devices sharing common KiCad 10 component libraries (`libs/`). Each device lives in its own top-level directory alongside `libs/` so multiple boards, enclosures, simulations, and exports coexist cleanly with zero conflicts.

## Devices

| Directory | Device | Firmware Repo | Status |
| :--- | :--- | :--- | :--- |
| [`ra8-dap-ereader/`](ra8-dap-ereader/README.md) | **RA8 DAP & E-Reader** — 6" E-Ink Carta 1300, ES9039Q2M + XU316 balanced Hi-Fi DAC/amp, 12 MP AF camera, 16-layer PCB & CNC Al-6061 enclosure | [bsikar/ra8-dap-ereader](https://github.com/bsikar/ra8-dap-ereader) | Rev 1.1 schematic complete (`0` ERC), 16L PCB routing in progress (`Stage 6A-1`: `760/762` non-zone / `763/776` all multi-pad, `0` DRC errors, `0` isolated copper, `purchasing_authorized: false`) |
| *Planned: espresso maker controller* | Future RA8-based espresso maker controller (add as e.g. `ra8-espresso/` beside `ra8-dap-ereader/`) | TBD | Planned |

| [`ra8-dap-ereader` Front 3/4](ra8-dap-ereader/images/fusion_enclosure/topleft_revc_front_34.png) | [`ra8-dap-ereader` Rear 3/4](ra8-dap-ereader/images/fusion_enclosure/topleft_revc_rear_34.png) |
| :---: | :---: |
| ![RA8 DAP & E-Reader Front 3/4](ra8-dap-ereader/images/fusion_enclosure/topleft_revc_front_34.png) | ![RA8 DAP & E-Reader Rear 3/4](ra8-dap-ereader/images/fusion_enclosure/topleft_revc_rear_34.png) |

---

## Repository Layout

```text
ra8-hardware/
├── .github/workflows/ci.yml   # Headless pure-Python verification CI
├── README.md                  # Multi-device index (this file)
├── AGENTS.md                  # Engineering, KiCad 10 & routing governance rules
├── LICENSE
├── .gitignore                 # Device-agnostic KiCad, Python, SPICE & STEP ignores
├── libs/                      # Shared KiCad 10 symbols, footprints & 3D STEP models
│   ├── symbols/
│   ├── footprints/
│   └── 3dmodels/
└── ra8-dap-ereader/           # Matches firmware https://github.com/bsikar/ra8-dap-ereader
    ├── README.md
    ├── ra8-dap-ereader_rev1.kicad_{pro,sch,pcb,dru}
    ├── fp-lib-table           # Points to ${KIPRJMOD}/../libs/footprints/*.pretty
    ├── sym-lib-table          # Points to ${KIPRJMOD}/../libs/symbols/*.kicad_sym
    ├── *.kicad_sch            # 22 hierarchical subsheets
    ├── docs/                  # Chip verification manual, design doc, placement guide
    ├── exports/               # Schematic/PCB PDFs, BOM CSV, netlist, ERC/DRC JSONs, PNGs
    ├── images/                # Enclosure studio renders
    ├── mechanical/            # Fusion exports, Build123d CAD & Blender studio scripts
    ├── scripts/               # Device verification & asset scripts
    ├── sim/                   # Ngspice simulation benches
    └── specs/                 # Pinmux, power budget, BOM cost & module JSON specs
```

### Adding a New Device (e.g. Espresso Maker)

1. Create a new top-level folder beside `ra8-dap-ereader/` (for example, `ra8-espresso/`).
2. Place its KiCad 10 project directly in `<device>/<device>_rev1.kicad_{pro,sch,pcb,dru}` with `fp-lib-table` and `sym-lib-table` referencing **`${KIPRJMOD}/../libs/...`** — every new board automatically reuses shared symbols, footprints, and 3D STEP models with zero path changes.
3. Keep device-specific `docs/`, `exports/`, `images/`, `mechanical/`, `scripts/`, `sim/`, and `specs/` inside `<device>/`.
4. Add a row to the **Devices** table above and link its companion firmware repository.

### Related RA8 Ecosystem Repositories
- [`ra8-firmware`](https://github.com/bsikar/ra8-firmware) — Bare-metal Zig firmware, HAL, and drivers for Renesas RA8 targets
- [`ra8-emulator`](https://github.com/bsikar/ra8-emulator) — Cycle/peripheral RA8 emulator, host shell, and PWA workbench
- [`ra8-dap-ereader`](https://github.com/bsikar/ra8-dap-ereader) — Firmware & runtime media/translation pipeline for the RA8 DAP & E-Reader
- [`ra8-target-model`](https://github.com/bsikar/ra8-target-model) — Shared RA8 silicon/target metadata models
- [`ra8-ci`](https://github.com/bsikar/ra8-ci) — Ephemeral multi-tier CI fleet and HIL lab infrastructure
