# RA8 Hardware (`ra8-hardware`)

Rev 1 hardware engineering repository for the **RA8P1 E-Reader & Portable/Desktop Audiophile DAP**.

All schematic sheets, math verification scripts, `ngspice` testbenches, and PCB layout files live here under strict Phase-gated review. Project tracking lives in YouTrack project [`RA8HW`](https://youtrack.locked.cv/issues?q=project:%20RA8HW) (Master Epic: [`RA8HW-69`](https://youtrack.locked.cv/issue/RA8HW-69)).

## Repository Layout

- `docs/phase0/` — Locked Phase 0 engineering specifications:
  - [`specialty_modules.md`](docs/phase0/specialty_modules.md) — Qty-1 module sourcing verification, datasheets, pinouts, and incoming-inspection gates ([`RA8HW-76`](https://youtrack.locked.cv/issue/RA8HW-76))
  - [`rev1_requirements_and_power_budget.md`](docs/phase0/rev1_requirements_and_power_budget.md) — Rev 1 electrical contract, 2S LiPo + USB-C PD rail tree, runtime, and thermal budget ([`RA8HW-77`](https://youtrack.locked.cv/issue/RA8HW-77))
  - [`ra8p1_pinmux_and_clocks.md`](docs/phase0/ra8p1_pinmux_and_clocks.md) — Complete 289-BGA `R7KA8P1KFLCAC#UC0` pinmux, 3-bus I2C map, and clock tree ([`RA8HW-78`](https://youtrack.locked.cv/issue/RA8HW-78))
- `docs/reference/` — Verbatim Renesas Table 1.17 BGA289 pinout authority ([`ra8p1_bga289_mipi.txt`](docs/reference/ra8p1_bga289_mipi.txt)).
- `specs/` — Machine-readable design contracts (`specialty_modules.json`, `power_budget.json`, `ra8p1_pinmux.json`) cross-checked automatically.
- `scripts/` — Reproducible verification scripts:
  - `python scripts/check_power_budget.py`
  - `python scripts/check_pinmux.py`
- `sim/` — `ngspice` batch simulation harness (`python sim/run_all.py`).

## Verification

Run all Phase 0 checks from the repository root:

```sh
python scripts/check_power_budget.py
python scripts/check_pinmux.py
python sim/run_all.py
```

## Phase Status

- **Phase 0 (`RA8HW-70`):** `RA8HW-76`, `RA8HW-77`, and `RA8HW-78` complete and staged in `Peer Review`.
- **Phases 1–5 (`RA8HW-79`..`RA8HW-98`):** Not started (`To Do`) pending Phase 0 review sign-off.
