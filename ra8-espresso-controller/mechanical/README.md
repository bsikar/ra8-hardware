# RA8D2 Espresso Controller — Mechanical Enclosure & Mounts (`RA8FW-2091`)

Parametric **Build123d** mechanical CAD for mounting the **7.0" `ER-TFT070-6` (`164.9 x 100.0 mm`)** display head, **`RA8D2`/`ESP32-C6`** carrier PCB, internal **UL 94 V-0 HV mains box**, and **`Omron G3NA-220B`** chassis SSR onto a **Gaggia Classic E24 (`SIN035R`)** with **zero drilling into the stainless steel chassis**.

## 1. Overhead Kitchen Cabinet Clearance Math (`< 457 mm` US Standard)

A vertical top-mounted 7.0" display on the Gaggia Classic E24 (`380.0 mm` cup-warmer deck height + `~112 mm` housing = `~492 mm` / `19.4"`) collides with standard **18.0" (`457.2 mm`)** US kitchen upper cabinets.

To preserve generous cabinet clearance while keeping an ergonomic standing viewing angle, Assembly 1 uses a **forward-overhanging `45°` tilted top-lip funnel-plate mount**:

| Parameter | Value | Notes |
| --- | --- | --- |
| Gaggia Classic E24 (`SIN035R`) top deck height | `380.0 mm` | Datum `Z = 0.0 mm` in Build123d |
| Display face tilt angle | `45.0°` | Facing barista (`-Y`) and upward (`+Z`) |
| Housing outer dimensions (`ER-TFT070-6`) | `176.6 x 111.7 x 28.0 mm` | `3.0 mm` nominal walls (`>= 2.5 mm` everywhere) |
| Assembly 1 peak height above E24 deck (`B-Rep max.Z`) | `+63.64 mm` | Verified directly from OpenCASCADE B-Rep bbox |
| **Total installed height above countertop** | **`443.64 mm` (`17.47"`)** | Strictly `< 457.2 mm` (`18.0"`) |
| **Overhead cabinet clearance margin** | **`+13.56 mm` (`+0.53"`)** | Clears standard 18" US upper cabinets cleanly |
| Lower-front bezel drop below deck (`B-Rep min.Z`) | `-34.29 mm` | Hangs `20–58 mm` forward of stainless front panel, clear of rocker switches |

## 2. Assemblies & Key Dimensions

All geometry is generated parametrically by [`build_enclosure.py`](build_enclosure.py) (with named variables such as `UI_PCB_W = 105.0`, `UI_PCB_H = 70.0`, `HV_PCB_W = 110.0`, `HV_PCB_H = 80.0` so `sch-ui` / `sch-hv` updates plug directly in).

| Assembly / Part | File (`exports/`) | Process & Material | Envelope (mm) | Key Mechanical Features |
| --- | --- | --- | --- | --- |
| **1A. Display Housing** | `display_housing.step/.stl` | FDM — **ASA or PETG** | `176.6 x 111.7 x 28.0` (local) | `ER-TFT070-6` (`164.9 x 100.0 x 5.5 mm`) stepped pocket, centered `154.08 x 85.92 mm` active window, 4x M2.5 heat-set standoffs (`97 x 62 mm`), USB-C DFU cutout (left), EC11 rotary encoder bore (`Ø7.2 mm`, right), bottom ventilation louvers |
| **1B. Rear RF Cap** | `rear_rf_cap.step/.stl` | FDM — **ASA or PETG (Mandatory Plastic)** | `56.0 x 40.0 x 3.0` | Stepped rabbet lap-joint directly behind `ESP32-C6-WROOM-1-N8` antenna keepout; secured with 2x M2.5 screws |
| **1C. E24 Funnel Mount** | `funnel_mount.step/.stl` | FDM — **ASA or PETG** | `196.0 x 80.0 x 49.0` | Zero-drill drop-in water-fill collar (`174 x 26.5 mm`), preserved `118 x 18 mm` water-fill opening, front stainless lip clip hook, `16 x 8 mm` under-plate shielded harness channel (`10–15 cm` route), twin gusseted arms trimmed mathematically flush to display rear face |
| **2. HV Lower-Rear Bracket** | `assembly2_hv_bracket.step/.stl` | FDM — **ASA or PETG** | `168.0 x 96.0 x 27.5` | Cool lower-rear E24 zero-drill cradle for UL 94 V-0 HV box / `110 x 80 mm` 2-layer mains PCB, 4x M3 standoffs (`8 mm` tall), `3.0 x 56.0 mm` HV/SELV isolation-slot air-gap relief (`>= 2.0 mm` rule), dual `Ø16 mm` rubber grommet cutouts, `Ø14 mm` PE ground stud access window |
| **3. SSR Heat Spreader** | `assembly3_ssr_spreader.step/.stl` | CNC — **6061-T6 Aluminum** | `92.0 x 70.0 x 6.5` | Strictly `>= 6.0 mm` thick 6061-T6 Al (never bare 304 SS!), `0.5 mm` datum pocket for genuine DigiKey **`Omron G3NA-220B`** (`43 x 58 mm` footprint, `47.5 mm` M4 hole pitch), 4x M5 elongated chassis mounting slots for silicone thermal pad mating |

## 3. Material, Print Orientation & RF Rules

- **STRICTLY ASA or PETG — NEVER PLA:** The Gaggia Classic E24 top cup-warmer deck reaches `55–70 °C` during steady-state operation and steam venting. PLA softens (`Tg ~ 55–60 °C`) and creeps under thermal load. Print all polymer parts in **ASA** (preferred, HDT `~95 °C`) or **PETG** (minimum, HDT `~75–80 °C`), `0.4 mm` nozzle, `0.2 mm` layer height, `>= 4` perimeters, `35–40%` gyroid infill.
- **Mandatory Plastic/ASA Rear RF Cap:** Even if a v2 production revision CNC-mills the front display bezel/housing from aluminum, the rear `50 x 34 mm` aperture behind the `ESP32-C6` PCB antenna **must retain the removable RF-transparent ASA/PETG cap** (`rear_rf_cap.step`) to avoid detuning or shielding 2.4 GHz Wi-Fi / BLE / Thread.
- **Print Orientations:**
  - `display_housing.stl`: Print front-bezel-down on a textured PEI sheet (no supports needed on the front face; tree supports only on the recessed rear rabbet/cutouts if desired).
  - `rear_rf_cap.stl`: Print exterior-face-down (zero supports).
  - `funnel_mount.stl`: Print top-plate-down with drop-in collar facing up or side-oriented along X; add minimal organic supports under the angled arm overhangs.
  - `assembly2_hv_bracket.stl`: Print flat on baseplate (zero supports except slight bridging on `Ø16 mm` rear grommet holes).

## 4. Zero-Drill Installation Notes (Gaggia Classic E24 `SIN035R`)

1. **Display Head (Assembly 1):** Lift off the factory plastic water-fill funnel cover, drop `funnel_mount` straight into the E24 top water-fill slot, and hook the front lip flange over the upper stainless edge. Route the `10–15 cm` braided shielded display harness through the recessed under-plate channel into the rear upper service gap. Bolt `display_housing` onto the twin gusseted arms using 4x M3x10 SHCS into the M3 heat-set inserts.
2. **HV Box Bracket (Assembly 2):** Seat `assembly2_hv_bracket` in the cool lower-rear zone behind the water reservoir using the existing lower-rear chassis seam screws through the slotted mounting ears (zero drilling). Verify `>= 2.0 mm` PCB isolation slot aligns over the `3.0 mm` molded relief channel and confirm unobstructed access to the M4 Protective Earth (PE) chassis stud.
3. **SSR Heat Spreader (Assembly 3):** Apply a thin `1.0 mm` silicone thermal pad (`>= 3.0 W/m·K`) or thermal compound between the genuine **Omron G3NA-220B** baseplate and the `0.5 mm` machined datum pocket on the `6.5 mm` **6061-T6 aluminum** spreader plate (fasten with 2x M4x12 SHCS + lock washers at `47.5 mm` pitch). Mate the opposite face of the aluminum spreader plate to the E24 internal stainless chassis wall via a second silicone thermal pad using the 4x M5 mounting slots.

## 5. Regenerating CAD, DFM Audits & Renders

```powershell
$py = "C:\Users\sikar\.gemini\antigravity\plugin_data\cad\venv\Scripts\python.exe"
& $py ra8-espresso-controller/mechanical/build_enclosure.py
& $py ra8-espresso-controller/mechanical/verify_and_render.py
```

- Exported `.STEP` & `.STL` files + `build_metrics.json` + `step_audit_report.json`: [`exports/`](exports/)
- Multi-view and quarter-section cutaway renders: [`renders/`](renders/)
