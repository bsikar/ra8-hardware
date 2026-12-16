# RA8 Hardware (`ra8-hardware`)

Rev 1 hardware engineering repository for the **RA8P1 E-Reader & Portable/Desktop Audiophile DAP**.

All schematic sheets, math verification scripts, `ngspice` testbenches, and PCB layout files live here under strict Phase-gated review. Project tracking lives in YouTrack project `RA8HW` (Master Epic: `RA8HW-69`).

## Repository Layout

- `docs/phase0/` — Locked Phase 0 engineering specifications & trade-study audits:
  - [`specialty_modules.md`](docs/phase0/specialty_modules.md) — Qty-1 module sourcing verification, datasheets, pinouts, and incoming-inspection gates (`RA8HW-76`)
  - [`audit_modules_and_audio.md`](docs/phase0/audit_modules_and_audio.md) — Display, camera ISP/AF, lossless BT, USB 2.0 HS hub vs. mux, and headphone amp alternatives audit (`RA8HW-76`)
  - [`rev1_requirements_and_power_budget.md`](docs/phase0/rev1_requirements_and_power_budget.md) — Rev 1 electrical contract, 2S LiPo + USB-C PD rail tree, runtime, and thermal budget (`RA8HW-77`)
  - [`audit_power_and_thermal.md`](docs/phase0/audit_power_and_thermal.md) — Handheld thermal model (`4.8 K/W`), `TPS3700` UVLO bias fix, `MAX17261` 2S gauge, `TPS25751` + `CAT24C512`, and `TPS61052` QFN flash audit (`RA8HW-77`)
  - [`ra8p1_pinmux_and_clocks.md`](docs/phase0/ra8p1_pinmux_and_clocks.md) — Complete 289-BGA `R7KA8P1KFLCAC#UC0` pinmux, 4-bus I2C map, and clock tree (`RA8HW-78`)
  - [`audit_pinmux_and_interfaces.md`](docs/phase0/audit_pinmux_and_interfaces.md) — GLCDC/DMA EPD drive verification, private `I2C_PD_LOCAL`, and unpowered I2C bus isolation audit (`RA8HW-78`)
- `docs/reference/` — Verbatim Renesas Table 1.17 BGA289 pinout authority ([`ra8p1_bga289_mipi.txt`](docs/reference/ra8p1_bga289_mipi.txt)).
- `docs/phase5/` — Safe bench bring-up, incoming module inspection, and thermal/DC-fault validation plan ([`bringup_and_validation_plan.md`](docs/phase5/bringup_and_validation_plan.md), `RA8HW-98`).
- `ereader/` — Complete KiCad 10 project (`ereader_rev1.kicad_pro`), root index (`ereader_rev1.kicad_sch`), 20 subsystem sheets (21 pages total), and 8-layer controlled-impedance PCB (`ereader_rev1.kicad_pcb`).
- `libs/` — Project-local symbols (`libs/symbols/`), custom footprints (`libs/footprints/`), and STEP 3D models (`libs/3dmodels/`).
- `exports/` — Generated ERC (`0` errors, `0` warnings), DRC (`0` errors), BOM (`802` parts), XML netlist (`289/289` BGA balls), 21-page schematic PDF (`ereader_rev1.pdf`), rendered PNGs (`exports/pages/*.png`), and fab outputs (`exports/fab/`: Gerbers, drill, CPL, 3D STEP).
- `specs/` — Machine-readable design contracts (`specialty_modules.json`, `power_budget.json`, `ra8p1_pinmux.json`) cross-checked automatically.
- `scripts/` — Reproducible verification scripts:
  - `python scripts/check_power_budget.py`
  - `python scripts/check_pinmux.py`
  - `python scripts/check_mcu_core.py`
  - `python scripts/check_phase1_memory.py`
  - `python scripts/check_phase2_power.py`
  - `python scripts/check_phase3_peripherals.py`
  - `python scripts/check_phase4_audio.py`
  - `python scripts/check_full_board.py`
- `sim/` — `ngspice` batch simulation harness (`python sim/run_all.py`, 10 benches).

## Verification

Run the complete hardware verification and `ngspice` regression suite from the repository root:

```sh
python scripts/check_power_budget.py
python scripts/check_pinmux.py
python scripts/check_mcu_core.py
python scripts/check_phase1_memory.py
python scripts/check_phase2_power.py
python scripts/check_phase3_peripherals.py
python scripts/check_phase4_audio.py
python scripts/check_full_board.py
python sim/run_all.py
```

## Phase Status (`purchasing_authorized: false`)

- **Phase 0 (`RA8HW-70`):** `Completed` (`RA8HW-76..78`).
- **Epics 1–5 (`RA8HW-71..75`):** Complete stacked PR chain (`PR #1`..`PR #5`) staged in `Peer Review` (`RA8HW-79..98`). Zero purchasing authorized until final Phase 5 sign-off.
