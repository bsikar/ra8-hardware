# RA8 Hardware — PCB Routing & Orchestration Contract

This document is the binding engineering and orchestration standard for completing `ra8-dap-ereader/ra8-dap-ereader_rev1.kicad_pcb` (companion firmware: `https://github.com/bsikar/ra8-dap-ereader`). All agents and sessions working in this repository MUST obey these rules without exception.

### Multi-Device Repository Convention
- Shared KiCad 10 symbols, footprints, and 3D STEP models live at repo-root `libs/`.
- Each hardware device lives in its own top-level directory (`ra8-dap-ereader/`, and future devices such as an espresso maker controller side-by-side) with its own `docs/`, `exports/`, `images/`, `mechanical/`, `scripts/`, `sim/`, and `specs/`.
- Every device's `fp-lib-table`, `sym-lib-table`, and `.kicad_pcb` 3D model paths reference `${KIPRJMOD}/../libs/...` so devices stay 100% isolated while sharing `libs/`.

---

## 1. Non-Negotiable Constraints

1. **100% Live KiCad 10 GUI for Copper Edits:**
   - **ZERO** Python/`pcbnew` scripts may modify or save `ra8-dap-ereader/ra8-dap-ereader_rev1.kicad_pcb`.
   - Every track, via, copper zone/pour, deletion, teardown, cleanup, length-tune, and zone fill MUST be performed strictly inside the live **KiCad 10 PCB Editor GUI** via `computer-use` (`cu.mjs`).
   - Read-only `pcbnew`/`kicad-cli` inspection and generating pure-GUI `cu.mjs` step plans are permitted.
   - All multi-step GUI runs MUST execute through `scratch/safe_plan.py` (8-step batches with live `image.scale`/`height` guard and clean-boundary saves).
2. **Branch & Export Discipline:**
   - Branch `v1` stays frozen at commit `f6a2906`. Never modify `v1`.
   - Never use `v1`/`v2` suffixes on `main` or inside `exports/`.
3. **Live Window & Session Safety:**
   - Never kill running KiCad or Fusion windows or launch duplicate copies.
   - Never print any `cu.mjs` `task_token` in visible replies.
   - If `cu.mjs` reports `state: stopped` or `control_reason: escape`, halt immediately, call `cu.mjs end`, and report plainly.

---

## 2. 16-Layer Stackup & Strict Layer-Domain Contract (`JLC16161H-3313`)

| Layer | Role | Allowed | Forbidden |
|---|---|---|---|
| `F.Cu` / `B.Cu` | Outer signal, pads, switching & power pours | Component pads, tight `F.Cu` switching-node & heavy power copper pours, short local passive-to-pin routes (`<= 5 mm`), POFV escapes | Long bus runs across the board |
| `In1.Cu`, `In4.Cu`, `In8.Cu`, `In11.Cu`, `In14.Cu` | Solid GND reference planes | Unbroken `GND` copper pour, stitching vias | **ZERO** signal tracks |
| `In2.Cu` (H) / `In3.Cu` (V) | High-Speed Stripline Cavity | `DIFF100_CSI2`, `DIFF90_USB`, `SDRAM`, `OSPI NOR`, `SDIO` | **ZERO** switching nodes (`*_SW`, `LX`), `EPD_HV`, heavy power trunks |
| `In5.Cu` | Split Power Plane | 10 power islands stitched via multi-via clusters (`> 1 A` rails) | Signal routing |
| `In6.Cu` (H) / `In7.Cu` (V) | EPD & Secondary Power / Mid-Speed | `EPD` (`>= 0.40 mm` HV creepage), secondary power trunks, mid-speed digital | **ZERO** intrusion into Audio Quiet Zone or `U405` RF keepout |
| `In9.Cu` (H) / `In10.Cu` (V) | Analog Audio Shielded Stripline Cavity (between `In8`/`In11` GND) | Analog & audio-domain nets ONLY | **ZERO** digital, EPD, switching, or MCU control signals |
| `In12.Cu` (H) / `In13.Cu` (V) | Low-Speed Control, I2C, UART, GPIO | Corridor-routed parallel highways for `RADIO_CAM` / `CTRL_MISC` | **ZERO** intrusion into Audio Quiet Zone or `U405` RF keepout |

- **Analog Audio Quiet Zone:** `X = [55.0..112.0] mm, Y = [88.0..154.0] mm`.
- **`U405` RF Antenna Keepout:** Zero copper/tracks/vias inside the `U405` keepout zone on any layer.

---

## 3. Netclass & Electrical Quality Standards

| Netclass | Track / Diff W/G | Via (Dia / Drill) | Key Nets & Rules |
|---|---|---|---|
| `PWR_HEAVY` | `0.80 mm` (`min 0.50 mm` DRU + `F.Cu`/`B.Cu` pours) | `0.40 / 0.20 mm` (2–4+ vias/A) | `PACK_PLUS`, `*BATT_PLUS*`, `*PACK_MINUS*`, `*BATT_MINUS*`, `VBUS_IN`, `VBUS_B_IN`, `VBUS_PROT`, `VSYS`, `VSYS_RAW`, `VSYS_HP` |
| `PWR_MED` | `0.40 mm` | `0.35 / 0.20 mm` | `+3V3_*`, `+5V0_*`, `-5V0_*`, `+5V5_*`, `-5V5_*`, `+12V0_*`, `-12V0_*`, `+1V8_*`, `LDO_3V3*`, `CAM_3V3`, `VDD_TOUCH_1V8`, `*VCORE*`, `*BATT_MID*` |
| `SWITCH_NODE` | `F.Cu` tight polygon pour (`>= 0.50 mm`) | No inner-layer routing | `*MCU_SW*`, `*VB_SW*`, `*VN_SW*` (keep `EPD_HV` `0.40 mm` creepage on `VB_SW`/`VN_SW`!) |
| `EPD_HV` | `0.20 mm` | `0.40 / 0.20 mm` | `>= 0.40 mm` creepage outside `U300`/`J300` pin-exit exemption |
| `DIFF100_CSI2` | `0.116 / 0.14 mm` | `0.25 / 0.15 mm` + adj. GND via | `CAM_CLK`, `CAM_D0`, `CAM_D1` — `In2`/`In3` ONLY; intra `<= 0.15 mm`, inter `<= 0.50 mm` |
| `DIFF90_USB` | `0.149 / 0.14 mm` | `0.25 / 0.15 mm` + adj. GND via | `USBHS`, `USB_A`, `USB_B`, `USB_SEL`, `USB_OTG_BYPASS`, `USB_HUB_UP`, `USB_HUB_P1`, `USB_HUB_P2` — `In2`/`In3` ONLY; intra `<= 0.15 mm` |
| `AUDIO_SENSITIVE` | `0.20 mm` | `0.35 / 0.20 mm` | L/R symmetric inside Audio Quiet Zone + `In9`/`In10`, GND Faraday via fence |
| `BGA_ESCAPE` | `0.10 mm` | `0.25 / 0.15 mm` | High-speed buses (`SDRAM`, `OSPI NOR`, `SDIO`) & BGA escapes |

- **Whole-Board Zero-Defect Topology Rule (ALL Nets, ALL 16 Cu Layers — NO Stage-1-Only or Via-Corner Exemptions):**
  - Zero unbundled diagonal slashes `> 12 mm`. Route buses as ordered parallel corridor ribbons with strictly 45°-mitered (135°) bends.
  - **`All-Net Right-Angle Elbows (85°–95°, min_leg >= 0.25 mm, incl. same-layer via corners) == 0`**
  - **`All-Net Acute Bends (< 85°, min_leg >= 0.15 mm, incl. same-layer via corners) == 0`**
  - **`Macro-Path Visual 90° L-Elbows == 0` & `Macro-Path Visual Acute Bends == 0`**: NO sub-width micro-bevels (`< max(0.50 mm, 0.85 × trace_width)`), NO `degree >= 3` micro-stubs masking 90° corners, and NO outward dog-ears between macro legs (`L >= 0.80 mm`). Straight T-junctions onto continuing collinear trunks (`175°–185°`) are excluded. Chamfers MUST be exact 45° and clearly visible (`>= max(0.50 mm, 0.85 × trace_width)`), verified via `300 DPI` zoomed-crop PNG inspection on flagged corners before advancing.
  - **`All-Net Overlapping / Foldback Segments (< 10°) == 0`**
  - **`All-Net True Dangling Track Ends == 0`** (degree-1 endpoint not on same-net pad, same-net via, filled same-net copper zone, or T-junction midpoint)
  - **`Unnetted Tracks/Vias == 0`, `Footprints == 1330`, `Copper Zones == 24/24`, `Via H2H >= 0.20 mm == 0 fails`, `DRC Active Errors == 0`, `KiCad DRC Stage-Scope Unconnected == 0`.**
- **Stub Hygiene:** `Unnetted == 0` and `Dangling == 0` at every checkpoint (clean immediately — never defer).

---

## 4. Mandatory Phase-Gate & Adversarial Swarm Protocol

Stages execute strictly in order:
- **Stage 0:** Rules hardening (`.kicad_pro`/`.kicad_dru`), guarded tooling (`safe_plan.py`, `gate_audit.py`), and surgical GUI cleanup.
- **Stage 1:** Power & switching-node copper pours (`F.Cu`/`B.Cu` + `In5` multi-via stitching).
- **Stage 2:** Controlled-impedance diff pairs (`In2`/`In3` ONLY, adjacent GND return vias, native skew/length tuning).
- **Stage 3:** High-speed parallel buses (`SDRAM`, `OSPI NOR`, `SDIO`) corridor-routed & length-matched on `In2`/`In3`.
- **Stage 4:** Analog Audio Quiet Zone (`F.Cu`/`B.Cu` + `In9`/`In10` shielded stripline + GND Faraday via fence).
- **Stage 5:** `EPD` (`In6`/`In7`) and `RADIO_CAM` / `CTRL_MISC` (`In12`/`In13`) corridor highways + `100%` non-zone net completion.
- **Stage 6:** Zone-backed POFV fanout, `Fill All Zones` (`B`), GND stitching, native teardrops, final cleanup, PDF/PNG exports, repo checks, and commit/push on `main`.

**Mandatory Multi-Checkpoint Fail-Closed Gate Rule:** Every routing/cleanup stage MUST split into layer/group sub-checkpoints (e.g. `B/In9/In10`, `In6/In7`, `In2/In3`, `F.Cu`). Do NOT advance to the next checkpoint or stage until:
1. `scratch/gate_audit.py --stage N [--layers ...]` exits `0` (all whole-board safety invariants AND all geometry/electrical/DRC checks PASS with zero defects), AND
2. Properly framed composite + per-layer PNGs (`exports/pages/pcb_*.png`, centered on clean A4 pages with zero clipped borders) are exported and visually inspected via `read_file` for **every modified layer + composite**, AND
3. **3 independent parallel `research` auditor subagents** sign off at each full stage gate (SI / High-Speed, PI / Power & HV, Visual & DFM Craftsmanship).
4. Every blocking finding from any automated check, visual inspection, or auditor is fixed in live KiCad 10 GUI and re-audited to unanimous zero-issue sign-off.
