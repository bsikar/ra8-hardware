"""Parametric Build123d mechanical CAD for the RA8D2 Espresso Controller (RA8FW-2091).

Target machine: Gaggia Classic E24 (SIN035R) — zero drilling into stainless steel.

Assemblies generated:
  1. Assembly 1 — ASA/PETG ER-TFT070-6 Display Head & E24 Funnel-Plate Mount
     - display_housing.step/.stl : Tilted 7.0" display enclosure with ER-TFT070-6 pocket,
       parameterized RA8D2/ESP32-C6 carrier PCB M2.5 standoffs, USB-C DFU cutout,
       side EC11 rotary encoder bore, ventilation louvers, and RF antenna aperture.
     - rear_rf_cap.step/.stl     : Mandatory removable RF-transparent ASA/PETG rear cap
       directly behind the ESP32-C6 antenna keepout zone (preserved even with a v2 CNC
       aluminum front bezel).
     - funnel_mount.step/.stl    : Zero-drill drop-in E24 top water-fill funnel-plate
       bracket with preserved water-fill slot, front lip retention hook, integrated
       under-plate shielded harness channel (10-15 cm route), and flush M3 mounting arms.
     - assembly1_display_head.step/.stl : Complete mated multi-part Assembly 1.
  2. Assembly 2 — Internal UL 94 V-0 HV Box Lower-Rear Bracket
     - assembly2_hv_bracket.step/.stl : Zero-drill lower-rear E24 mounting cradle for
       the UL 94 V-0 HV enclosure / 110x80 mm 2-layer mains PCB with M3 standoffs,
       >=2.5 mm isolation-slot relief channel, dual grommet knockouts, and PE ground
       stud access window.
  3. Assembly 3 — SSR 6061-T6 Aluminum Heat Spreader Plate (CNC)
     - assembly3_ssr_spreader.step/.stl : 6.5 mm thick 6061-T6 Al spreader plate for
       genuine Omron G3NA-220B chassis SSR (43x58 mm footprint, 47.5 mm hole pitch)
       with M5 slotted chassis mounting ears.

Run with GemCAD venv Python:
  C:\\Users\\sikar\\.gemini\\antigravity\\plugin_data\\cad\\venv\\Scripts\\python.exe ra8-espresso-controller/mechanical/build_enclosure.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from build123d import (
    Align,
    Axis,
    Box,
    BuildPart,
    BuildSketch,
    Circle,
    Compound,
    Cylinder,
    Locations,
    Mode,
    Plane,
    Pos,
    Rectangle,
    RectangleRounded,
    Rot,
    SlotOverall,
    chamfer,
    export_step,
    export_stl,
    extrude,
    fillet,
)

# =============================================================================
# 1. PARAMETRIC DIMENSIONS (all units in mm, angles in degrees)
# =============================================================================

# --- Gaggia Classic E24 (SIN035R) & Kitchen Cabinet Constraints ---
E24_DECK_HEIGHT_MM = 380.0          # Top cup-warmer stainless deck above countertop
US_CABINET_CLEARANCE_MM = 457.2     # Standard 18.0" US kitchen upper cabinet clearance
E24_FUNNEL_SLOT_W = 176.0           # Top water-fill slot width (nominal E24 opening)
E24_FUNNEL_SLOT_D = 28.0            # Top water-fill slot depth
E24_FUNNEL_SLOT_Y = 48.0            # Distance behind front top stainless lip (+Y = rear)
E24_SS_LIP_THICK = 1.6              # Stainless top deck sheet thickness

# --- ER-TFT070-6 7.0" Display Panel Envelope ---
TFT_PANEL_W = 164.9                 # Outer glass/module width
TFT_PANEL_H = 100.0                 # Outer glass/module height
TFT_PANEL_THICK = 5.5               # Panel body + capacitive touch thickness
TFT_ACTIVE_W = 154.08               # Active display viewing opening width
TFT_ACTIVE_H = 85.92                # Active display viewing opening height
TFT_FIT_CLEARANCE = 0.35            # Per-side FDM print clearance for ASA/PETG

# --- Carrier PCB Envelope (RA8D2 Zero-SDRAM + ESP32-C6) ---
# Named variables so sch-ui PCB updates can plug directly into build_enclosure.py
UI_PCB_W = 105.0
UI_PCB_H = 70.0
UI_PCB_THICK = 1.6
UI_PCB_MOUNT_DX = 97.0              # 4x M2.5 mounting hole X pitch (4 mm inset)
UI_PCB_MOUNT_DY = 62.0              # 4x M2.5 mounting hole Y pitch (4 mm inset)
UI_PCB_OFFSET_X = 0.0               # Centered horizontally inside display housing
UI_PCB_OFFSET_Y = 0.0               # Centered vertically inside display housing
M25_INSERT_BOSS_OD = 7.0            # Boss OD for M2.5x4.0 brass heat-set insert
M25_INSERT_BORE_ID = 3.8            # Pilot bore ID for M2.5 heat-set insert
UI_STANDOFF_H = 6.0                 # Standoff height off inner rear bulkhead

# --- Display Housing Shell & Ergonomic Tilt ---
HOUSING_WALL = 3.0                  # >= 2.5 mm everywhere for ASA/PETG FDM strength
HOUSING_BEZEL_THICK = 2.6           # Front retaining lip thickness
HOUSING_OUTER_W = TFT_PANEL_W + 2 * (TFT_FIT_CLEARANCE + HOUSING_WALL + 2.5)  # 176.6 mm
HOUSING_OUTER_H = TFT_PANEL_H + 2 * (TFT_FIT_CLEARANCE + HOUSING_WALL + 2.5)  # 111.7 mm
HOUSING_DEPTH = 28.0                # Total front-to-back housing depth
HOUSING_CORNER_R = 6.0

# Display placement in E24 machine frame (Z=0 at E24 top deck, -Y = front/barista)
DISPLAY_TILT_DEG = 45.0             # Screen tilted 45 deg from vertical/horizontal (ergonomic)
DISPLAY_ORIGIN_Y = -20.0            # Forward overhang at top lip
DISPLAY_ORIGIN_Z = 25.0             # Keeps total height ~444 mm (< 457.2 mm cabinet!)

# --- Mandatory Removable Rear RF Cap (ESP32-C6 Antenna Keepout) ---
RF_CAP_CENTER_X = 22.0              # Upper-right quadrant behind ESP32-C6 PCB antenna (clear of arms & harness)
RF_CAP_CENTER_Y = 23.0              # High enough to sit well above funnel harness bridge (0.000 mm^3 overlap)
RF_APERTURE_W = 38.0                # Clear RF window width
RF_APERTURE_H = 22.0                # Clear RF window height
RF_RABBET_W = 3.0                   # Stepped lap-joint shelf width
RF_RABBET_DEPTH = 1.5               # Half-wall rabbet depth (flush exterior)
RF_CAP_THICK = 3.0                  # RF-transparent ASA/PETG cap wall thickness
RF_CAP_SCREW_DX = 46.0              # 2x M2.5 retaining screw pitch (clear of arms at +/-62)

# --- Funnel-Plate Mount & Harness Channel ---
FUNNEL_PLATE_W = 196.0
FUNNEL_PLATE_D = 76.0               # Spans Y = -4.0 .. +72.0
FUNNEL_PLATE_THICK = 4.5
HARNESS_CH_W = 16.0                 # 10-15 cm shielded harness channel width
HARNESS_CH_H = 8.0                  # Recessed under-plate channel height
MOUNT_ARM_X = 62.0                  # Twin gusseted arms at X = +/-62 mm (clear of RF cap & harness)
MOUNT_ARM_W = 14.0

# --- Assembly 2: Internal UL 94 V-0 HV Box Lower-Rear Bracket ---
HV_PCB_W = 110.0                    # 2-layer HV mains PCB nominal width
HV_PCB_H = 80.0                     # 2-layer HV mains PCB nominal height
HV_PCB_MOUNT_DX = 100.0             # 4x M3 mounting pitch X
HV_PCB_MOUNT_DY = 70.0              # 4x M3 mounting pitch Y
HV_BRACKET_WALL = 3.5               # Robust ASA/PETG wall (>= 2.5 mm)
HV_STANDOFF_H = 8.0                 # Underside solder / >=6 mm mains clearance
HV_M3_BOSS_OD = 8.4                 # Boss OD for M3x5.7 heat-set insert
HV_M3_BORE_ID = 4.6                 # Pilot bore ID for M3 heat-set insert
HV_ISO_SLOT_W = 3.0                 # >= 2.0 mm HV/SELV isolation slot awareness relief
HV_ISO_SLOT_L = 56.0
HV_GROMMET_DIA = 16.0               # Rubber wire-entry grommet hole dia
HV_PE_ACCESS_DIA = 14.0             # PE M4 ground stud access clearance

# --- Assembly 3: SSR 6061-T6 Aluminum Heat Spreader Plate (CNC) ---
# Genuine DigiKey Omron G3NA-220B chassis SSR nominal datasheet dimensions
SSR_BODY_W = 43.0                   # Omron G3NA-220B width
SSR_BODY_L = 58.0                   # Omron G3NA-220B length
SSR_HOLE_PITCH = 47.5               # Omron G3NA-220B mounting hole pitch (datasheet)
SSR_HOLE_DIA = 4.5                  # M4 clearance / tapped mounting holes
SPREADER_W = 92.0                   # 6061-T6 Al plate overall width
SPREADER_L = 70.0                   # 6061-T6 Al plate overall length
SPREADER_THICK = 6.5                # Strictly >= 6.0 mm 6061-T6 Al (never bare 304 SS)
SPREADER_POCKET_DEPTH = 0.5         # Machined datum step marking SSR footprint
SPREADER_SLOT_PITCH_X = 74.0        # 4x M5 chassis mounting slot X spacing
SPREADER_SLOT_PITCH_Y = 46.0        # 4x M5 chassis mounting slot Y spacing
SPREADER_SLOT_W = 5.5               # M5 clearance slot width
SPREADER_SLOT_L = 12.0              # Elongated M5 slot length


def _display_plane() -> Plane:
    """Return the E24-frame Plane for the tilted display front face (screen normal = +Z_local)."""
    # Rotating +DISPLAY_TILT_DEG about +X tilts +Z toward -Y (facing barista & upward)
    return Plane(
        origin=(0.0, DISPLAY_ORIGIN_Y, DISPLAY_ORIGIN_Z),
        x_dir=(1.0, 0.0, 0.0),
        z_dir=(
            0.0,
            -math.sin(math.radians(DISPLAY_TILT_DEG)),
            math.cos(math.radians(DISPLAY_TILT_DEG)),
        ),
    )


def build_display_housing_and_rf_cap() -> tuple[Compound, Compound]:
    """Build the tilted ER-TFT070-6 display housing and removable ASA/PETG rear RF cap.

    Built in local display coordinates first (front bezel at Z=0, rear bulkhead at Z=-HOUSING_DEPTH)
    then transformed cleanly onto _display_plane() in E24 machine coordinates.
    """
    inner_w = HOUSING_OUTER_W - 2 * HOUSING_WALL
    inner_h = HOUSING_OUTER_H - 2 * HOUSING_WALL
    pocket_w = TFT_PANEL_W + 2 * TFT_FIT_CLEARANCE
    pocket_h = TFT_PANEL_H + 2 * TFT_FIT_CLEARANCE

    # --- Part 1A: Main Display Housing ---
    with BuildPart() as housing_bp:
        # Outer shell block: Z = -HOUSING_DEPTH .. 0.0
        with BuildSketch(Plane.XY.offset(-HOUSING_DEPTH)):
            RectangleRounded(HOUSING_OUTER_W, HOUSING_OUTER_H, HOUSING_CORNER_R)
        extrude(amount=HOUSING_DEPTH)

        # Front active display window cut straight through front bezel
        with BuildSketch(Plane.XY):
            RectangleRounded(TFT_ACTIVE_W, TFT_ACTIVE_H, 2.0)
        extrude(amount=-(HOUSING_BEZEL_THICK + 1.0), mode=Mode.SUBTRACT)

        # ER-TFT070-6 glass/module stepped retention pocket behind front bezel
        with BuildSketch(Plane.XY.offset(-HOUSING_BEZEL_THICK)):
            RectangleRounded(pocket_w, pocket_h, 2.0)
        extrude(amount=-TFT_PANEL_THICK, mode=Mode.SUBTRACT)

        # Main internal electronics cavity (leaves rear bulkhead = HOUSING_WALL thick)
        cavity_depth = HOUSING_DEPTH - HOUSING_BEZEL_THICK - HOUSING_WALL
        with BuildSketch(Plane.XY.offset(-HOUSING_BEZEL_THICK)):
            RectangleRounded(inner_w - 2.0, inner_h - 2.0, 3.0)
        extrude(amount=-cavity_depth, mode=Mode.SUBTRACT)

        # 4x Internal M2.5 heat-set insert bosses for RA8D2/ESP32-C6 carrier PCB
        bulkhead_inner_z = -HOUSING_DEPTH + HOUSING_WALL
        pcb_pts = [
            (UI_PCB_OFFSET_X + sx * UI_PCB_MOUNT_DX / 2.0, UI_PCB_OFFSET_Y + sy * UI_PCB_MOUNT_DY / 2.0)
            for sx in (-1.0, 1.0)
            for sy in (-1.0, 1.0)
        ]
        with BuildSketch(Plane.XY.offset(bulkhead_inner_z)):
            with Locations(pcb_pts):
                Circle(M25_INSERT_BOSS_OD / 2.0)
        extrude(amount=UI_STANDOFF_H)

        with BuildSketch(Plane.XY.offset(bulkhead_inner_z + UI_STANDOFF_H)):
            with Locations(pcb_pts):
                Circle(M25_INSERT_BORE_ID / 2.0)
        extrude(amount=-(UI_STANDOFF_H - 1.2), mode=Mode.SUBTRACT)

        # Rear harness pass-through slot (centered at lower-center bulkhead, feeds funnel channel)
        with BuildSketch(Plane.XY.offset(-HOUSING_DEPTH)):
            with Locations((0.0, -24.0)):
                SlotOverall(20.0, 10.0)
        extrude(amount=HOUSING_WALL + 2.0, mode=Mode.SUBTRACT)

        # Mandatory Rear RF Window aperture + rabbet behind ESP32-C6 antenna keepout
        with BuildSketch(Plane.XY.offset(-HOUSING_DEPTH)):
            with Locations((RF_CAP_CENTER_X, RF_CAP_CENTER_Y)):
                RectangleRounded(RF_APERTURE_W, RF_APERTURE_H, 3.0)
        extrude(amount=HOUSING_WALL + 2.0, mode=Mode.SUBTRACT)

        # Stepped rabbet pocket on exterior rear face for flush RF cap seating
        with BuildSketch(Plane.XY.offset(-HOUSING_DEPTH)):
            with Locations((RF_CAP_CENTER_X, RF_CAP_CENTER_Y)):
                RectangleRounded(
                    RF_APERTURE_W + 2 * RF_RABBET_W,
                    RF_APERTURE_H + 2 * RF_RABBET_W,
                    4.0,
                )
        extrude(amount=RF_RABBET_DEPTH, mode=Mode.SUBTRACT)

        # 2x M2.5 RF cap screw bosses (internal reinforcement + pilot holes from rear)
        rf_screw_pts = [
            (RF_CAP_CENTER_X - RF_CAP_SCREW_DX / 2.0, RF_CAP_CENTER_Y),
            (RF_CAP_CENTER_X + RF_CAP_SCREW_DX / 2.0, RF_CAP_CENTER_Y),
        ]
        with BuildSketch(Plane.XY.offset(bulkhead_inner_z)):
            with Locations(rf_screw_pts):
                Circle(M25_INSERT_BOSS_OD / 2.0)
        extrude(amount=4.5)

        with BuildSketch(Plane.XY.offset(-HOUSING_DEPTH)):
            with Locations(rf_screw_pts):
                Circle(M25_INSERT_BORE_ID / 2.0)
        extrude(amount=6.0, mode=Mode.SUBTRACT)

        # 4x M3 rear mounting bosses (internal) for mating to funnel_mount twin arms
        arm_bolt_pts = [
            (sx * MOUNT_ARM_X, sy * 16.0)
            for sx in (-1.0, 1.0)
            for sy in (-1.0, 1.0)
        ]
        # Shift right-side upper arm bolt down slightly if close to RF cap
        arm_bolt_pts = [
            (-MOUNT_ARM_X, -22.0),
            (-MOUNT_ARM_X, -4.0),
            (MOUNT_ARM_X, -22.0),
            (MOUNT_ARM_X, -4.0),
        ]
        with BuildSketch(Plane.XY.offset(bulkhead_inner_z)):
            with Locations(arm_bolt_pts):
                Circle(HV_M3_BOSS_OD / 2.0)
        extrude(amount=5.5)

        with BuildSketch(Plane.XY.offset(-HOUSING_DEPTH)):
            with Locations(arm_bolt_pts):
                Circle(HV_M3_BORE_ID / 2.0)
        extrude(amount=6.5, mode=Mode.SUBTRACT)

        # USB-C DFU cutout on left side wall (X = -HOUSING_OUTER_W / 2)
        left_plane = Plane.YZ.offset(-HOUSING_OUTER_W / 2.0)
        with BuildSketch(left_plane):
            with Locations((-18.0, -HOUSING_DEPTH + 10.5)):
                SlotOverall(12.0, 5.6)
        extrude(amount=HOUSING_WALL + 4.0, mode=Mode.SUBTRACT)

        # Optional EC11 Rotary Push-Encoder bore on right side wall (X = +HOUSING_OUTER_W / 2)
        right_plane = Plane.YZ.offset(HOUSING_OUTER_W / 2.0)
        with BuildSketch(right_plane):
            with Locations((-14.0, -HOUSING_DEPTH + 14.0)):
                Circle(3.6)  # Ø7.2 mm standard EC11 bushing clearance
        extrude(amount=-(HOUSING_WALL + 4.0), mode=Mode.SUBTRACT)

        # Cool-side ventilation louvers along bottom wall (Y = -HOUSING_OUTER_H / 2)
        bottom_plane = Plane.XZ.offset(-HOUSING_OUTER_H / 2.0)
        with BuildSketch(bottom_plane):
            for vx in (-54.0, -38.0, -22.0, 22.0, 38.0, 54.0):
                with Locations((vx, -HOUSING_DEPTH + 12.0)):
                    SlotOverall(10.0, 3.2)
        extrude(amount=HOUSING_WALL + 4.0, mode=Mode.SUBTRACT)

        # Subtle front bezel chamfer for clean ergonomics
        front_edges = housing_bp.faces().sort_by(Axis.Z)[-1].outer_wire().edges()
        chamfer(front_edges, length=1.2)

    # --- Part 1B: Removable ASA/PETG Rear RF Cap ---
    # Seats flush on the rabbet shoulder at Z_local = -HOUSING_DEPTH + RF_RABBET_DEPTH
    # with exterior face proud by 1.5 mm (total cap thickness = 3.0 mm >= 2.5 mm FDM min).
    rabbet_clear = 0.25
    with BuildPart() as rf_cap_bp:
        # Outer cap flange spanning the rabbet + screw ears
        # Extends from Z = -HOUSING_DEPTH - (RF_CAP_THICK - RF_RABBET_DEPTH) to Z = -HOUSING_DEPTH + RF_RABBET_DEPTH
        cap_outer_z = -HOUSING_DEPTH - (RF_CAP_THICK - RF_RABBET_DEPTH)

        # Main rabbet plug body (seats flush on rabbet floor at -HOUSING_DEPTH + RF_RABBET_DEPTH)
        with BuildSketch(Plane.XY.offset(cap_outer_z)):
            with Locations((RF_CAP_CENTER_X, RF_CAP_CENTER_Y)):
                RectangleRounded(
                    RF_APERTURE_W + 2 * (RF_RABBET_W - rabbet_clear),
                    RF_APERTURE_H + 2 * (RF_RABBET_W - rabbet_clear),
                    3.5,
                )
        extrude(amount=RF_CAP_THICK)

        # Exterior screw ears resting flush against rear bulkhead (-HOUSING_DEPTH)
        with BuildSketch(Plane.XY.offset(cap_outer_z)):
            with Locations((RF_CAP_CENTER_X, RF_CAP_CENTER_Y)):
                SlotOverall(RF_CAP_SCREW_DX + 10.0, 11.0)
        extrude(amount=RF_CAP_THICK - RF_RABBET_DEPTH)

        # 2x M2.5 screw clearance holes
        with BuildSketch(Plane.XY.offset(cap_outer_z)):
            with Locations(rf_screw_pts):
                Circle(1.45)  # Ø2.9 mm M2.5 clearance
        extrude(amount=RF_CAP_THICK + 1.0, mode=Mode.SUBTRACT)

    # Transform both parts cleanly into E24 machine coordinates
    disp_loc = _display_plane().location
    housing_part = housing_bp.part.moved(disp_loc)
    rf_cap_part = rf_cap_bp.part.moved(disp_loc)
    return housing_part, rf_cap_part


def build_funnel_mount() -> Compound:
    """Build the zero-drill Gaggia Classic E24 top funnel-plate mount & harness channel.

    Mates flush against the rear bulkhead of display_housing at Z_local = -HOUSING_DEPTH
    (zero gap, zero overlap) by trimming the angled arms with the exact display rear half-space.
    """
    disp_plane = _display_plane()
    rear_face_plane = disp_plane.offset(-HOUSING_DEPTH)

    with BuildPart() as funnel_bp:
        # 1. Top deck plate resting on E24 stainless deck (Z = 0.0 .. FUNNEL_PLATE_THICK)
        plate_y_center = (72.0 + (-4.0)) / 2.0  # +34.0 mm
        with BuildSketch(Plane.XY):
            with Locations((0.0, plate_y_center)):
                RectangleRounded(FUNNEL_PLATE_W, FUNNEL_PLATE_D, 6.0)
        extrude(amount=FUNNEL_PLATE_THICK)

        # 2. Stepped drop-in water-fill locating collar (Z = -8.0 .. 0.0, zero drilling!)
        with BuildSketch(Plane.XY):
            with Locations((0.0, E24_FUNNEL_SLOT_Y)):
                RectangleRounded(E24_FUNNEL_SLOT_W - 2.0, E24_FUNNEL_SLOT_D - 1.5, 5.0)
        extrude(amount=-8.0)

        # 3. Front stainless top-lip retention hook (clips over E24 front edge at Y=-4..-8)
        with BuildSketch(Plane.XY.offset(-9.0)):
            with Locations((0.0, -6.0)):
                RectangleRounded(124.0, 4.0, 1.5)
        extrude(amount=9.0 + FUNNEL_PLATE_THICK)

        # 4. Preserved water-fill funnel opening cut straight through top plate + collar
        with BuildSketch(Plane.XY.offset(-10.0)):
            with Locations((0.0, E24_FUNNEL_SLOT_Y)):
                SlotOverall(118.0, 18.0)
        extrude(amount=FUNNEL_PLATE_THICK + 12.0, mode=Mode.SUBTRACT)

        # 5. Raised protective bridge over the under-plate shielded harness channel
        # Runs from Y = -4.0 to Y = +32.0 (between display neck and water-fill funnel)
        with BuildSketch(Plane.XY.offset(FUNNEL_PLATE_THICK)):
            with Locations((0.0, 12.0)):
                RectangleRounded(HARNESS_CH_W + 8.0, 32.0, 3.0)
        extrude(amount=6.0)

        # Cut the recessed shielded harness channel cleanly underneath the top plate
        with BuildSketch(Plane.XY.offset(-2.0)):
            with Locations((0.0, 14.0)):
                Rectangle(HARNESS_CH_W, 44.0)
        extrude(amount=HARNESS_CH_H + 2.0, mode=Mode.SUBTRACT)

        # Harness exit cutout into E24 rear upper service cavity (behind funnel slot)
        with BuildSketch(Plane.XY.offset(-2.0)):
            with Locations((0.0, 67.0)):
                SlotOverall(20.0, 9.0)
        extrude(amount=FUNNEL_PLATE_THICK + 4.0, mode=Mode.SUBTRACT)

        # 6. Twin structural gusseted support arms rising from top plate to display rear face
        # Start as solid blocks extending slightly past the rear face plane, then trim flush!
        for sx in (-1.0, 1.0):
            with BuildSketch(Plane.XY.offset(FUNNEL_PLATE_THICK - 0.5)):
                with Locations((sx * MOUNT_ARM_X, 6.0)):
                    RectangleRounded(MOUNT_ARM_W, 28.0, 2.5)
            extrude(amount=38.0)

        # Trim arms cleanly with the exact display rear bulkhead plane (z_local > -HOUSING_DEPTH)
        # so the mating face is mathematically flush (0.000 mm gap, 0.000 mm penetration!)
        with BuildSketch(rear_face_plane):
            Rectangle(HOUSING_OUTER_W + 40.0, HOUSING_OUTER_H + 40.0)
        extrude(amount=80.0, mode=Mode.SUBTRACT)

        # Add 4x M3 clearance holes through the twin arms matching display_housing M3 bosses
        arm_bolt_pts = [
            (-MOUNT_ARM_X, -22.0),
            (-MOUNT_ARM_X, -4.0),
            (MOUNT_ARM_X, -22.0),
            (MOUNT_ARM_X, -4.0),
        ]
        with BuildSketch(rear_face_plane):
            with Locations(arm_bolt_pts):
                Circle(1.7)  # Ø3.4 mm M3 clearance
        extrude(amount=-35.0, mode=Mode.SUBTRACT)

    return funnel_bp.part


def build_hv_lower_rear_bracket() -> Compound:
    """Build Assembly 2: Internal UL 94 V-0 HV Box Lower-Rear Mounting Bracket (ASA/PETG).

    Zero-drill cradle sized for the cool lower-rear zone of the Gaggia Classic E24:
    - Holds 110 x 80 mm UL 94 V-0 HV enclosure / 2-layer mains PCB on 4x M3 heat-set standoffs.
    - Explicit >=3.0 mm wide HV/SELV isolation-slot air-gap relief channel under the board.
    - Dual Ø16 mm rubber grommet cutouts (AC mains + SELV harness).
    - Dedicated Ø14 mm PE M4 ground stud access clearance + slotted zero-drill chassis ears.
    """
    tray_w = HV_PCB_W + 18.0   # 128.0 mm
    tray_d = HV_PCB_H + 16.0   # 96.0 mm
    rail_h = 24.0              # Protective side/rear retention walls

    with BuildPart() as hv_bp:
        # Base plate (Z = 0 .. HV_BRACKET_WALL)
        with BuildSketch(Plane.XY):
            RectangleRounded(tray_w, tray_d, 5.0)
        extrude(amount=HV_BRACKET_WALL)

        # Perimeter low retention walls (back wall + left/right walls; front open for service)
        with BuildSketch(Plane.XY.offset(HV_BRACKET_WALL)):
            # Rear wall
            with Locations((0.0, tray_d / 2.0 - HV_BRACKET_WALL / 2.0)):
                Rectangle(tray_w - 4.0, HV_BRACKET_WALL)
            # Left & right side walls
            for sx in (-1.0, 1.0):
                with Locations((sx * (tray_w / 2.0 - HV_BRACKET_WALL / 2.0), 4.0)):
                    Rectangle(HV_BRACKET_WALL, tray_d - 8.0)
        extrude(amount=rail_h)

        # Zero-drill chassis mounting ears (clamp onto existing E24 rear-bottom chassis seam)
        ear_y = -tray_d / 2.0 + 14.0
        for sx in (-1.0, 1.0):
            with BuildSketch(Plane.XY):
                with Locations((sx * (tray_w / 2.0 + 9.0), ear_y)):
                    RectangleRounded(22.0, 22.0, 4.0)
            extrude(amount=HV_BRACKET_WALL + 1.5)

            # Slotted M4 zero-drill mounting slot on each ear
            with BuildSketch(Plane.XY):
                with Locations((sx * (tray_w / 2.0 + 10.0), ear_y)):
                    SlotOverall(11.0, 4.5)
            extrude(amount=HV_BRACKET_WALL + 3.0, mode=Mode.SUBTRACT)

        # 4x M3 heat-set insert standoffs for 110x80 mm HV PCB / UL 94 V-0 box
        hv_pts = [
            (sx * HV_PCB_MOUNT_DX / 2.0, sy * HV_PCB_MOUNT_DY / 2.0)
            for sx in (-1.0, 1.0)
            for sy in (-1.0, 1.0)
        ]
        with BuildSketch(Plane.XY.offset(HV_BRACKET_WALL)):
            with Locations(hv_pts):
                Circle(HV_M3_BOSS_OD / 2.0)
        extrude(amount=HV_STANDOFF_H)

        with BuildSketch(Plane.XY.offset(HV_BRACKET_WALL + HV_STANDOFF_H)):
            with Locations(hv_pts):
                Circle(HV_M3_BORE_ID / 2.0)
        extrude(amount=-(HV_STANDOFF_H - 1.5), mode=Mode.SUBTRACT)

        # Explicit HV/SELV isolation-slot air-gap relief channel (>=3.0 mm wide, >2.0 mm rule)
        with BuildSketch(Plane.XY):
            with Locations((12.0, 0.0)):
                SlotOverall(HV_ISO_SLOT_L, HV_ISO_SLOT_W, rotation=90.0)
        extrude(amount=HV_BRACKET_WALL + 2.0, mode=Mode.SUBTRACT)

        # PE Ground Stud M4 access window (front-left corner)
        with BuildSketch(Plane.XY):
            with Locations((-36.0, -24.0)):
                Circle(HV_PE_ACCESS_DIA / 2.0)
        extrude(amount=HV_BRACKET_WALL + 2.0, mode=Mode.SUBTRACT)

        # Dual Ø16 mm wire-entry grommet cutouts on rear wall (Y = +tray_d / 2, AC mains left, SELV right)
        # With x_dir=+X and z_dir=-Y, local y_dir = z_dir x x_dir = +Z, so +extrude cuts inward (-Y) through wall!
        rear_wall_plane = Plane(
            origin=(0.0, tray_d / 2.0 + 1.0, 0.0),
            x_dir=(1.0, 0.0, 0.0),
            z_dir=(0.0, -1.0, 0.0),
        )
        with BuildSketch(rear_wall_plane):
            with Locations((-28.0, HV_BRACKET_WALL + 12.0), (28.0, HV_BRACKET_WALL + 12.0)):
                Circle(HV_GROMMET_DIA / 2.0)
        extrude(amount=HV_BRACKET_WALL + 4.0, mode=Mode.SUBTRACT)

    return hv_bp.part


def build_ssr_al_spreader_plate() -> Compound:
    """Build Assembly 3: CNC 6061-T6 Aluminum Heat Spreader Plate for Omron G3NA-220B SSR.

    - Strictly >=6.0 mm thick (6.5 mm) 6061-T6 aluminum (never bare 304 stainless steel).
    - Machined 0.5 mm datum pocket for Omron G3NA-220B (43.0 x 58.0 mm nominal footprint).
    - 2x Ø4.5 mm (M4) mounting holes at exact 47.5 mm pitch per Omron G3NA datasheet.
    - 4x M5 elongated chassis mounting slots for mating to E24 internal chassis w/ thermal pad.
    """
    with BuildPart() as ssr_bp:
        # Solid 6061-T6 aluminum plate (Z = 0 .. SPREADER_THICK)
        with BuildSketch(Plane.XY):
            RectangleRounded(SPREADER_W, SPREADER_L, 4.0)
        extrude(amount=SPREADER_THICK)

        # 0.5 mm machined datum recess marking Omron G3NA-220B thermal compound pad
        with BuildSketch(Plane.XY.offset(SPREADER_THICK)):
            RectangleRounded(SSR_BODY_W + 1.0, SSR_BODY_L + 1.0, 3.0)
        extrude(amount=-SPREADER_POCKET_DEPTH, mode=Mode.SUBTRACT)

        # 2x Omron G3NA-220B M4 mounting holes at exact 47.5 mm pitch along length (Y axis)
        with BuildSketch(Plane.XY.offset(SPREADER_THICK)):
            with Locations((0.0, -SSR_HOLE_PITCH / 2.0), (0.0, SSR_HOLE_PITCH / 2.0)):
                Circle(SSR_HOLE_DIA / 2.0)
        extrude(amount=-(SPREADER_THICK + 1.0), mode=Mode.SUBTRACT)

        # 4x M5 elongated chassis mounting slots on outer flanges
        slot_pts = [
            (sx * SPREADER_SLOT_PITCH_X / 2.0, sy * SPREADER_SLOT_PITCH_Y / 2.0)
            for sx in (-1.0, 1.0)
            for sy in (-1.0, 1.0)
        ]
        with BuildSketch(Plane.XY.offset(SPREADER_THICK)):
            with Locations(slot_pts):
                SlotOverall(SPREADER_SLOT_L, SPREADER_SLOT_W)
        extrude(amount=-(SPREADER_THICK + 1.0), mode=Mode.SUBTRACT)

        # CNC deburr chamfers on top and bottom outer perimeters
        top_outer = ssr_bp.faces().sort_by(Axis.Z)[-1].outer_wire().edges()
        bot_outer = ssr_bp.faces().sort_by(Axis.Z)[0].outer_wire().edges()
        chamfer(top_outer + bot_outer, length=0.6)

    return ssr_bp.part


def main() -> None:
    mech_dir = Path(__file__).resolve().parent
    exports_dir = mech_dir / "exports"
    exports_dir.mkdir(parents=True, exist_ok=True)

    print("Building Assembly 1 (Display Housing + Rear RF Cap + E24 Funnel Mount)...")
    display_housing, rear_rf_cap = build_display_housing_and_rf_cap()
    funnel_mount = build_funnel_mount()

    print("Building Assembly 2 (Internal UL 94 V-0 HV Box Lower-Rear Bracket)...")
    hv_bracket = build_hv_lower_rear_bracket()

    print("Building Assembly 3 (SSR 6061-T6 Aluminum Heat Spreader Plate)...")
    ssr_spreader = build_ssr_al_spreader_plate()

    # Export individual STEP & STL files first (before Compound parent assignment)
    single_outputs = {
        "display_housing": display_housing,
        "rear_rf_cap": rear_rf_cap,
        "funnel_mount": funnel_mount,
        "assembly2_hv_bracket": hv_bracket,
        "assembly3_ssr_spreader": ssr_spreader,
    }
    metrics: dict[str, dict] = {}
    for name, shape in single_outputs.items():
        step_path = exports_dir / f"{name}.step"
        stl_path = exports_dir / f"{name}.stl"
        export_step(shape, str(step_path))
        export_stl(shape, str(stl_path))
        bb = shape.bounding_box()
        vol = shape.volume
        metrics[name] = {
            "volume_mm3": round(vol, 2),
            "bbox_mm": {
                "x": [round(bb.min.X, 2), round(bb.max.X, 2)],
                "y": [round(bb.min.Y, 2), round(bb.max.Y, 2)],
                "z": [round(bb.min.Z, 2), round(bb.max.Z, 2)],
            },
            "size_mm": [
                round(bb.size.X, 2),
                round(bb.size.Y, 2),
                round(bb.size.Z, 2),
            ],
            "step_bytes": step_path.stat().st_size,
            "stl_bytes": stl_path.stat().st_size,
        }
        print(f"  Exported {name}: size={metrics[name]['size_mm']} mm, vol={vol:.1f} mm^3")

    # Assemble Assembly 1 multi-part compound & verify overhead cabinet clearance from B-Rep
    asm1 = Compound(children=[display_housing.solids()[0], rear_rf_cap.solids()[0], funnel_mount.solids()[0]])
    asm1_bb = asm1.bounding_box()
    peak_above_deck_mm = asm1_bb.max.Z
    total_installed_height_mm = E24_DECK_HEIGHT_MM + peak_above_deck_mm
    cabinet_margin_mm = US_CABINET_CLEARANCE_MM - total_installed_height_mm
    print(
        f"Assembly 1 B-Rep bbox: X=[{asm1_bb.min.X:.2f}, {asm1_bb.max.X:.2f}], "
        f"Y=[{asm1_bb.min.Y:.2f}, {asm1_bb.max.Y:.2f}], "
        f"Z=[{asm1_bb.min.Z:.2f}, {asm1_bb.max.Z:.2f}] mm"
    )
    print(
        f"Overhead cabinet clearance: E24 deck ({E24_DECK_HEIGHT_MM:.1f} mm) + "
        f"peak ({peak_above_deck_mm:.2f} mm) = {total_installed_height_mm:.2f} mm "
        f"vs 18\" US cabinet ({US_CABINET_CLEARANCE_MM:.1f} mm) -> "
        f"MARGIN = +{cabinet_margin_mm:.2f} mm"
    )
    assert total_installed_height_mm < 457.0, (
        f"FAIL: Total height {total_installed_height_mm:.2f} mm exceeds 457 mm cabinet limit!"
    )

    asm1_step = exports_dir / "assembly1_display_head.step"
    asm1_stl = exports_dir / "assembly1_display_head.stl"
    export_step(asm1, str(asm1_step))
    export_stl(asm1, str(asm1_stl))
    metrics["assembly1_display_head"] = {
        "volume_mm3": round(asm1.volume, 2),
        "bbox_mm": {
            "x": [round(asm1_bb.min.X, 2), round(asm1_bb.max.X, 2)],
            "y": [round(asm1_bb.min.Y, 2), round(asm1_bb.max.Y, 2)],
            "z": [round(asm1_bb.min.Z, 2), round(asm1_bb.max.Z, 2)],
        },
        "size_mm": [
            round(asm1_bb.size.X, 2),
            round(asm1_bb.size.Y, 2),
            round(asm1_bb.size.Z, 2),
        ],
        "step_bytes": asm1_step.stat().st_size,
        "stl_bytes": asm1_stl.stat().st_size,
    }
    print(f"  Exported assembly1_display_head: size={metrics['assembly1_display_head']['size_mm']} mm")

    # Kit showcase compound (spaced cleanly for hero visual)
    kit = Compound(
        children=[
            display_housing.solids()[0],
            rear_rf_cap.solids()[0],
            funnel_mount.solids()[0],
            hv_bracket.solids()[0].moved(Pos(-90.0, 155.0, 0.0)),
            ssr_spreader.solids()[0].moved(Pos(85.0, 155.0, 0.0)),
        ]
    )
    export_step(kit, str(exports_dir / "espresso_full_mechanical_kit.step"))
    export_stl(kit, str(exports_dir / "espresso_full_mechanical_kit.stl"))

    summary = {
        "e24_deck_height_mm": E24_DECK_HEIGHT_MM,
        "us_cabinet_clearance_mm": US_CABINET_CLEARANCE_MM,
        "display_tilt_deg": DISPLAY_TILT_DEG,
        "peak_above_deck_mm": round(peak_above_deck_mm, 2),
        "total_installed_height_mm": round(total_installed_height_mm, 2),
        "cabinet_margin_mm": round(cabinet_margin_mm, 2),
        "parts": metrics,
    }
    (exports_dir / "build_metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("Build complete! Metrics written to exports/build_metrics.json")


if __name__ == "__main__":
    main()
