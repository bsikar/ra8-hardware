# ra8-hardware

[![Hardware Verification CI](https://github.com/bsikar/ra8-hardware/actions/workflows/ci.yml/badge.svg)](https://github.com/bsikar/ra8-hardware/actions/workflows/ci.yml)
[![Espresso Hardware Verification CI](https://github.com/bsikar/ra8-hardware/actions/workflows/espresso-ci.yml/badge.svg)](https://github.com/bsikar/ra8-hardware/actions/workflows/espresso-ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Open-hardware Renesas RA8 boards, schematics, `ngspice` simulations, and enclosures sharing common KiCad 10 component libraries (`libs/`).

## Devices

| Directory | Device | Firmware | Status |
| :--- | :--- | :--- | :--- |
| [`ra8-dap-ereader/`](ra8-dap-ereader/README.md) | **RA8P1 DAP & E-Reader** -- 6" E-Ink Carta 1300, ES9039Q2M + XU316 balanced DAC/amp, 12 MP AF camera, 16-layer PCB, CNC Al-6061 enclosure | [`bsikar/ra8-dap-ereader`](https://github.com/bsikar/ra8-dap-ereader) | Rev 1.1 schematic complete (0 ERC), 16L PCB routing in progress (`0` DRC errors, `purchasing_authorized: false`) |
| [`ra8-espresso-controller/`](ra8-espresso-controller/README.md) | **RA8D2 Espresso Controller** -- Dual-board HV/UI controller for the Gaggia Classic E24 (`120 V~ / 60 Hz`), 5 `ngspice` benches, Build123d enclosure | [`bsikar/ra8-espresso-controller`](https://github.com/bsikar/ra8-espresso-controller) | HV + UI schematics, specs, and enclosure CAD verified (`purchasing_authorized: false`) |

| [`ra8-dap-ereader` Front 3/4](ra8-dap-ereader/images/fusion_enclosure/topleft_revc_front_34.png) | [`ra8-dap-ereader` Rear 3/4](ra8-dap-ereader/images/fusion_enclosure/topleft_revc_rear_34.png) |
| :---: | :---: |
| ![RA8 DAP & E-Reader Front 3/4](ra8-dap-ereader/images/fusion_enclosure/topleft_revc_front_34.png) | ![RA8 DAP & E-Reader Rear 3/4](ra8-dap-ereader/images/fusion_enclosure/topleft_revc_rear_34.png) |

## Structure

- `libs/` -- Shared KiCad 10 symbols, footprints, and 3D STEP models (referenced via `${KIPRJMOD}/../libs/...`)
- `<device>/` -- Per-device KiCad projects, `docs/`, `exports/`, `mechanical/`, `scripts/`, `sim/`, and `specs/`

Part of the [RA8 ecosystem](https://github.com/search?q=user%3Absikar+topic%3Ara8&type=repositories).

## License

MIT. See [`LICENSE`](LICENSE).