# RA8D2 Espresso Controller — Mechanical Enclosure & Mounts (`RA8FW-2091`, Rev 3 — 5.0" IPS)

Parametric **Build123d** mechanical CAD for mounting the **5.0" Non-Touch `1,000-nit` IPS `Crystalfontz CFAF800480E3-050SN` (`120.7 × 75.8 × 2.95 mm`; drop-in alt `NHD-5.0-800480AF-ASXP`)** display head with a **sealed clear polycarbonate/acrylic protective lens window**, **knurled `EC11` rotary dial + 2 dedicated tactile buttons (`Action` & `Back`)**, **`RA8D2`/`ESP32-C6` (`105 × 70 mm`)** carrier PCB, external cradle for the **`Hammond 1591DBK` (UL 94 V-0)** HV mains box, and **`Omron G3NA-220B`** chassis SSR onto a **Gaggia Classic E24 (`SIN035R`)** with **zero drilling into the stainless steel chassis**.

> [!IMPORTANT]
> **Physical Caliper Check Required Before Ordering/Printing:** Confirm the Gaggia Classic E24 (`SIN035R`) lower-rear cavity fits `150.0 x 80.0 x 50.0 mm` (`Hammond 1591DBK`), deck height (`361–380 mm`), top lip profile, water-fill opening (`176 x 28 mm`), and lower-rear chassis seam screw pitch.

## 1. Overhead Kitchen Cabinet Clearance Math (`< 457.2 mm` US Standard)

| Parameter | Value | Notes |
| --- | --- | --- |
| Gaggia Classic E24 (`SIN035R`) top deck height | `380.0 mm` | Datum `Z = 0.0 mm` in Build123d |
| Display face tilt angle | `45.0°` | Facing barista (`-Y`) and upward (`+Z`) |
| 2-piece clamshell outer dimensions (`CFAF800480E3-050SN`) | `148.0 x 92.0 x 34.0 mm` | Shrunk from `188.0 x 111.7 x 38.0 mm`; front (`12.0 mm`) + rear (`22.0 mm`) |
| Assembly 1 peak height above E24 deck (`B-Rep max.Z`) | `+46.68 mm` | Verified directly from OpenCASCADE B-Rep bbox (`-16.96 mm` lower than Rev 2!) |
| **Total installed height above countertop** | **`426.68 mm` (`16.80"`)** | Strictly `< 457.2 mm` (`18.0"`) |
| **Overhead cabinet clearance margin** | **`+30.52 mm` (`+1.20"`)** | Clears standard 18" US upper cabinets with generous headroom |
| Lower-front bezel drop below deck (`B-Rep min.Z`) | `-40.86 mm` | Rear face clears front stainless face by `+5.42 mm` & collar hook by `+1.62 mm` |

## 2. Assemblies & Verified `gemcad_check_step` Results (`9/9` PASS)

All dimensions match [`exports/build_metrics.json`](exports/build_metrics.json) and [`exports/step_audit_report.json`](exports/step_audit_report.json) exactly. Every part passed OpenCASCADE B-Rep validity, interference, connectivity, and process-specific DFM checks (`step_checker.check_step_file` / `gemcad_check_step`):

| Assembly / Part | File (`exports/`) | Process & Material | Envelope (mm) | Print Up | DFM Overhang | Result |
| --- | --- | --- | --- | :---: | :---: | :---: |
| **1. Complete Mated Assembly** | `assembly1_display_head.step` | 6-solid mated assembly | `204.0 x 146.18 x 87.54` | — | `0` overlaps (`0.0 mm³`), `1` component | **PASS** |
| **1A. Front Bezel (5.0" + PC Lens Rabbet)** | `display_front_bezel.step` | FDM — **ASA/PETG** | `148.0 x 72.69 x 72.69` *(world)* | `[0, +0.707, -0.707]` | `0.00%` (`min_wall 1.40 mm`) | **PASS** |
| **1B. Rear Electronics Cover** | `display_rear_cover.step` | FDM — **ASA/PETG** | `148.0 x 80.15 x 80.15` *(world)* | `[0, -0.707, +0.707]` | `1.54%` (`p01 1.20 mm`) | **PASS** |
| **1C. Rear RF Cap** | `rear_rf_cap.step` | FDM — **ASA/PETG (RF)** | `50.0 x 17.32 x 17.32` *(world)* | `[0, -0.707, +0.707]` | `0.00%` (`min_wall 1.50 mm`) | **PASS** |
| **1D. Funnel Mount Plate** | `funnel_mount.step` | FDM — **ASA/PETG** | `204.0 x 75.5 x 22.5` | `[0, 0, +1]` | `0.00%` (`min_wall 2.00 mm`) | **PASS** |
| **1E. Bolt-On Funnel Collar** | `funnel_collar.step` | FDM — **ASA/PETG** | `180.0 x 69.8 x 9.0` | `[0, 0, -1]` | `0.06%` (`min_wall 1.63 mm`) | **PASS** |
| **1F. Lateral Trough Lid** | `trough_lid.step` | FDM — **ASA/PETG** | `22.0 x 60.0 x 3.0` | `[0, 0, +1]` | `0.00%` (`min_wall 3.00 mm`) | **PASS** |
| **2. Hammond 1591DBK Cradle** | `assembly2_hv_bracket.step` | FDM — **ASA/PETG** | `204.8 x 87.8 x 25.5` | `[0, 0, +1]` | `0.01%` (`min_wall 3.50 mm`) | **PASS** |
| **3. SSR Heat Spreader Plate** | `assembly3_ssr_spreader.step` | CNC — **6061-T6 Al** | `98.0 x 70.0 x 6.5` | CNC | `min_wall 5.06 mm` | **PASS** |

## 3. Key Rev 3 Updates (5.0" `CFAF800480E3-050SN` Pivot)

- **Compact Symmetric 5.0" Clamshell (`148.0 × 92.0 × 34.0 mm`):** Shrunk from `188.0 × 111.7 × 38.0 mm` while retaining full internal clearance for the `105 × 70 mm` UI PCB (`M2.5` standoffs, `J3` USB-C aligned dead-on at `Y_local = -21.5 mm`, `J5` 34P Milli-Grid, `BT1`, and `U2` ESP32-C6 rear RF cap) and increasing overhead US cabinet clearance from `+13.56 mm` to **`+30.52 mm`**.
- **True Active-Area Alignment & COG IC Light Shield:** `CFAF800480E3-050SN` (`120.70 × 75.80 × 2.95 mm`, Rev 1.1 datasheet) has Active Area `108.00 × 64.80 mm` shifted `+2.24 mm` UP from LCM geometric center (`Top 3.26 mm / Bottom 7.74 mm`). The `108.4 × 65.2 mm` opaque front bezel aperture aligns directly to the Active Area while masking the full bottom `7.74 mm` margin so the exposed COG driver IC is shielded from ambient light (§7.6).
- **Sealed Recessed Clear Polycarbonate/Acrylic Lens Rabbet (`0.00%` Overhang):** A dedicated `116.0 × 70.6 × 2.4 mm` stepped rabbet (`Z = -2.0 .. -4.4 mm`) behind the front lip captures a `115.4 × 70.0 × 2.0 mm` optical clear PC/acrylic lens + `0.4 mm` perimeter gasket against coffee spray and steam, while the wider `121.4 × 76.5 mm` LCD pocket behind it (`Z = -4.4 .. -12.0 mm`) provides a built-in `0.4 mm` anti-Newton-ring air-gap standoff ledge and a `51.0 × 3.5 mm` bottom FPC bend-relief slot (`>= 2.0 mm` straight + `R >= 1.5 mm` per §7.6).
- **Right-Side Ergonomic Control Cluster (`EC11` + `Action` & `Back` Tactile Buttons):** Pairs the raised `Ø7.2 mm` `EC11` rotary push-encoder bore (`Y_local = +13.0 mm`) with two `Ø6.2 mm × 5.5 mm` guided tactile plunger bores for **`Action` (`SW5`, `Y_local = -7.0 mm`)** and **`Back` (`SW4`, `Y_local = -21.0 mm`)** on a zero-overhang vertical inner guide rib, aligned coaxially (`Z_local = -20.75 mm`, `+3.15 mm` above the `1.6 mm` UI PCB) with the PCB-mounted right-angle **`C&K PTS645VM58-2 LFS`** tactile switches.
- **Tucked Twin Arms & Unchanged Assemblies 2/3:** Twin gusseted arms moved cleanly inward to `X = ±57.5 mm` (`Y_local = +23.5 / +36.5 mm`, strictly outside the `105 mm` UI PCB and flush below the rear cover top at `Z_max = 22.5 mm`). Lateral cable trough (`X = -98..-76 mm`, `Y = 14..74 mm`) bypasses the preserved `118 × 18 mm` water-fill slot cleanly. **Assembly 2 (`Hammond 1591DBK` UL 94 V-0 cradle)** and **Assembly 3 (`6061-T6 Al` `Omron G3NA-220B` SSR spreader)** remain 100% intact and verified.

## 4. Material & Print Guidelines

- **STRICTLY ASA or PETG — NEVER PLA:** E24 top cup-warmer deck reaches `55–70 °C`. Use **ASA** (preferred, HDT `~95 °C`) or **PETG** (minimum, HDT `~75–80 °C`), `0.4 mm` nozzle, `0.2 mm` layer height, `>= 4` perimeters, `35–40%` gyroid infill.
- **Mandatory Plastic/ASA Rear RF Cap:** Even with a CNC aluminum front bezel, keep `rear_rf_cap.step` in ASA/PETG behind the `ESP32-C6` antenna keepout.

## 5. Regenerating CAD, Audits & Renders

```powershell
$py = "C:\Users\sikar\.gemini\antigravity\plugin_data\cad\venv\Scripts\python.exe"
& $py ra8-espresso-controller/mechanical/build_enclosure.py
& $py ra8-espresso-controller/mechanical/verify_and_render.py
```

- Exported `.STEP` / `.STL` + `build_metrics.json` + `step_audit_report.json`: [`exports/`](exports/)
- Multi-view and quarter-section cutaway renders: [`renders/`](renders/)
