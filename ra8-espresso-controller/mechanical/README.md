# RA8D2 Espresso Controller — Mechanical Enclosure & Mounts (`RA8FW-2091`)

Parametric **Build123d** mechanical CAD for mounting the **7.0" `ER-TFT070-6` (`164.9 x 100.0 mm`)** display head, **`RA8D2`/`ESP32-C6`** carrier PCB, external cradle for the **`Hammond 1591DBK` (UL 94 V-0)** HV mains box, and **`Omron G3NA-220B`** chassis SSR onto a **Gaggia Classic E24 (`SIN035R`)** with **zero drilling into the stainless steel chassis**.

> [!IMPORTANT]
> **Physical Caliper Check Required Before Ordering/Printing:** Confirm the Gaggia Classic E24 (`SIN035R`) lower-rear cavity fits `150.0 x 80.0 x 50.0 mm` (`Hammond 1591DBK`), deck height (`361–380 mm`), top lip profile, water-fill opening (`176 x 28 mm`), and lower-rear chassis seam screw pitch.

## 1. Overhead Kitchen Cabinet Clearance Math (`< 457.2 mm` US Standard)

| Parameter | Value | Notes |
| --- | --- | --- |
| Gaggia Classic E24 (`SIN035R`) top deck height | `380.0 mm` | Datum `Z = 0.0 mm` in Build123d |
| Display face tilt angle | `45.0°` | Facing barista (`-Y`) and upward (`+Z`) |
| 2-piece clamshell outer dimensions (`ER-TFT070-6`) | `188.0 x 111.7 x 38.0 mm` | Front bezel (`14.0 mm`) + rear cover (`24.0 mm`), `>= 3.0 mm` walls |
| Assembly 1 peak height above E24 deck (`B-Rep max.Z`) | `+63.64 mm` | Verified directly from OpenCASCADE B-Rep bbox |
| **Total installed height above countertop** | **`443.64 mm` (`17.47"`)** | Strictly `< 457.2 mm` (`18.0"`) |
| **Overhead cabinet clearance margin** | **`+13.56 mm` (`+0.53"`)** | Clears standard 18" US upper cabinets cleanly |
| Lower-front bezel drop below deck (`B-Rep min.Z`) | `-40.65 mm` | Rear face clears front stainless face by `+5.26 mm` at `Z = 0` |

## 2. Assemblies & Verified `gemcad_check_step` Results (`9/9` PASS)

All dimensions match [`exports/build_metrics.json`](exports/build_metrics.json) exactly. Every part passed OpenCASCADE B-Rep validity, interference, connectivity, and process-specific DFM checks (`gemcad_check_step`):

| Assembly / Part | File (`exports/`) | Process & Material | Envelope (mm) | Print Up | DFM Overhang | Result |
| --- | --- | --- | --- | --- | :---: | :---: |
| **1. Complete Mated Assembly** | `assembly1_display_head.step` | 6-solid mated assembly | `204.0 x 148.64 x 104.3` | — | `0` overlaps (`0.0 mm³`), `1` component | **PASS** |
| **1A. Front Bezel** | `display_front_bezel.step` | FDM — **ASA/PETG** | `188.0 x 88.03 x 88.03` *(world)* | `[0, +0.707, -0.707]` | `0.00%` (`min_wall 1.21 mm`) | **PASS** |
| **1B. Rear Electronics Cover** | `display_rear_cover.step` | FDM — **ASA/PETG** | `188.0 x 95.49 x 95.49` *(world)* | `[0, -0.707, +0.707]` | `1.24%` (`p01 1.20 mm`) | **PASS** |
| **1C. Rear RF Cap** | `rear_rf_cap.step` | FDM — **ASA/PETG (RF)** | `58.0 x 21.57 x 21.57` *(world)* | `[0, -0.707, +0.707]` | `0.00%` (`min_wall 1.50 mm`) | **PASS** |
| **1D. Funnel Mount Plate** | `funnel_mount.step` | FDM — **ASA/PETG** | `204.0 x 75.5 x 30.76` | `[0, 0, +1]` | `0.00%` (`p01 2.99 mm`) | **PASS** |
| **1E. Bolt-On Funnel Collar** | `funnel_collar.step` | FDM — **ASA/PETG** | `180.0 x 69.8 x 9.0` | `[0, 0, -1]` | `0.06%` (`min_wall 1.63 mm`) | **PASS** |
| **1F. Lateral Trough Lid** | `trough_lid.step` | FDM — **ASA/PETG** | `22.0 x 59.5 x 3.0` | `[0, 0, +1]` | `0.00%` (`min_wall 3.00 mm`) | **PASS** |
| **2. Hammond 1591DBK Cradle** | `assembly2_hv_bracket.step` | FDM — **ASA/PETG** | `204.8 x 87.8 x 25.5` | `[0, 0, +1]` | `0.01%` (`min_wall 3.50 mm`) | **PASS** |
| **3. SSR Heat Spreader Plate** | `assembly3_ssr_spreader.step` | CNC — **6061-T6 Al** | `98.0 x 70.0 x 6.5` | CNC | `min_wall 5.06 mm` | **PASS** |

## 3. Key Rev 2 Fixes Over Rev 1

- **UL 94 V-0 HV Enclosure:** Replaced economy `1591XXCSBK` (`UL 94 HB`, `114.5 x 60.5 mm` max PCB) with **`Hammond 1591DBK`** (`UL 94 V-0`, `150.0 x 80.0 x 50.0 mm` ext / `143.61 x 73.61 x 46.10 mm` int) housing a **`130.0 x 68.0 mm`** HV PCB (`+15.0 mm` overhead wire-bend clearance above `23.5 mm` `RAC15-05SK`). External `Ø14 mm` PE ground stud access ear sits strictly outside box footprint; rear split-grommet U-notches sit above the PCB plane.
- **2-Piece Bolted Clamshell Display Head:** Expanded depth `28 → 38 mm` in `-Z_local` (zero height penalty), preserved true un-erased `165.6 x 100.7 mm` LCD retention pocket, `155.0 x 87.0 mm` active viewing window, stepped moisture-shedding lap-joint (`0.25 mm` radial clearance, `1.4 mm` outer wall), stepped USB-C DFU shroud (left), raised EC11 bore (`Y_local = +22 mm`, `Z_world = +25 mm`, right), downward drip-baffle bottom vents + upper exhaust louvers, and RF cap boss rib margin **`3.1 mm`** (`>= 2.5 mm`).
- **Coaxial M3 Arm Bolts:** Moved all 4 M3 mounting bosses to `Y_local = +14.0 / +32.0 mm` (`X = ±68.0 mm`, strictly outside water-fill slot), verified coaxial inside the twin arms trimmed flush to the rear cover (`0.000 mm` gap/overlap).
- **Flat-Printing Funnel Mount & Lateral Split-Lid Trough:** Eliminated the dead-end under-plate channel, skylight hole, front-hook notch, and `0.50 mm` rear sliver. Added a `-X` lateral split-lid cable trough (`X = -97..-75 mm`, `16 x 12 mm` clear interior) bypassing the `118 x 18 mm` water-fill slot cleanly to pass the **34P Molex Milli-Grid (`51110-3451`)** plug & braided sleeve with `5.5 mm` rear exit wall margin and `19.0 mm` rear water-fill wall margin.
- **SSR 6061-T6 Al Spreader:** Updated hole pitch `47.5 → 47.6 mm`, changed `Ø4.5 mm` through-holes to **`Ø3.3 mm` tapped `M4x0.7` pilot bores** (`M4x10` SHCS, no rear nut under thermal pad), and widened plate `92 → 98 mm` (`6.0 mm` M5 outer edge margin).

## 4. Material & Print Guidelines

- **STRICTLY ASA or PETG — NEVER PLA:** E24 top cup-warmer deck reaches `55–70 °C`. Use **ASA** (preferred, HDT `~95 °C`) or **PETG** (minimum, HDT `~75–80 °C`), `0.4 mm` nozzle, `0.2 mm` layer height, `>= 4` perimeters, `35–40%` gyroid infill.
- **Mandatory Plastic/ASA Rear RF Cap:** Even with a CNC aluminum front bezel, keep `rear_rf_cap.step` in ASA/PETG behind the `ESP32-C6` antenna keepout.

## 5. Regenerating CAD, Audits & Renders

```powershell
$py = "C:\Users\sikar\.gemini\antigravity\plugin_data\cad\venv\Scripts\python.exe"
& $py ra8-espresso-controller/mechanical/build_enclosure.py
& $py ra8-espresso-controller/mechanical/verify_and_render.py
```

Verify geometry + DFM across all 9 `.step` files with the **`gemcad_check_step` MCP tool** using the exact `print_up` vectors listed in Section 2.

- Exported `.STEP` / `.STL` + `build_metrics.json` + `step_audit_report.json`: [`exports/`](exports/)
- Multi-view and quarter-section cutaway renders: [`renders/`](renders/)
