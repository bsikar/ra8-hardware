"""Parametric Build123d mechanical CAD for the RA8D2 Espresso Controller (RA8FW-2091).

Target machine: Gaggia Classic E24 (SIN035R) — zero drilling into stainless steel.

Assemblies generated:
  1. Assembly 1 — 2-Piece Bolted Clamshell ER-TFT070-6 Display Head & Flat-Printing E24 Mount
     - display_front_bezel.step/.stl : Front bezel & un-erased ER-TFT070-6 stepped retention pocket
       (155.0 x 87.0 mm viewing window), 6x? 4x corner M2.5 heat-set insert bosses, lip seal groove.
     - display_rear_cover.step/.stl  : Bolted rear electronics shell (total clamshell depth 38.0 mm),
       UI carrier PCB M2.5 standoffs, rear RF window + rabbet (3.1 mm screw rib), 4x M3 arm bosses
       (Y_local = +14 / +32 mm, coaxial with twin arms), stepped USB-C DFU shroud (left), raised
       EC11 rotary encoder bore (right, Y_local = +22 mm / Z_w = +25 mm), downward drip-baffle
       bottom vents + upper exhaust louvers, and left-side harness exit aligned to cable trough.
     - rear_rf_cap.step/.stl         : Mandatory removable RF-transparent ASA/PETG rear cap
       directly behind the ESP32-C6 antenna keepout zone (preserved even with a v2 CNC Al bezel).
     - funnel_mount.step/.stl        : Flat-printing zero-drill E24 top plate (Z=0 flat bottom),
       preserved water-fill slot (118 x 18 mm, 19 mm rear margin), lateral split-lid cable trough
       bypassing water-fill slot (X = -95..-75 mm, fits 34P Molex Milli-Grid plug), twin gusseted
       arms at X = +/-68 mm trimmed mathematically flush to display rear cover.
     - funnel_collar.step/.stl       : Flat-printing bolt-on drop-in water-fill locating collar
       and un-notched front stainless lip hook (mates flush under funnel_mount at Z = 0).
     - trough_lid.step/.stl          : Flat-printing snap/bolted cover for the lateral cable trough.
     - assembly1_display_head.step/.stl : Complete 6-part mated Assembly 1.
  2. Assembly 2 — External Cradle for Hammond 1591DBK (UL 94 V-0 FRABS)
     - assembly2_hv_bracket.step/.stl : Zero-drill lower-rear E24 cradle sized for Hammond 1591DBK
       (150.0 x 80.0 x 50.0 mm ext / 143.61 x 73.61 x 46.10 mm int, UL 94 V-0) housing the
       130.0 x 68.0 mm 2-layer HV mains PCB. Includes external Ø14 mm PE ground stud access ear
       strictly outside box footprint, rear split-grommet notches above PCB plane, retention strap
       slots, and 3.0 x 56.0 mm ventilation/isolation-awareness relief slot.
  3. Assembly 3 — SSR 6061-T6 Aluminum Heat Spreader Plate (CNC)
     - assembly3_ssr_spreader.step/.stl : 6.5 mm thick 6061-T6 Al spreader plate (98.0 x 70.0 mm)
       for genuine Omron G3NA-220B chassis SSR (43 x 58 mm footprint, exact 47.6 mm pitch,
       Ø3.3 mm tapped M4 pilot bores for M4x10 SHCS, >= 6.0 mm M5 outer edge margin).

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
    Locations,
    Mode,
    Plane,
    Pos,
    Rectangle,
    RectangleRounded,
    SlotOverall,
    chamfer,
    export_step,
    export_stl,
    extrude,
)

# =============================================================================
# 1. PARAMETRIC DIMENSIONS (all units in mm, angles in degrees)
# =============================================================================

# --- Gaggia Classic E24 (SIN035R) & Kitchen Cabinet Constraints ---
E24_DECK_HEIGHT_MM = 380.0          # Top cup-warmer stainless deck above countertop (caliper-verify!)
US_CABINET_CLEARANCE_MM = 457.2     # Standard 18.0" US kitchen upper cabinet clearance
E24_FUNNEL_SLOT_W = 176.0           # Top water-fill slot width (nominal E24 opening)
E24_FUNNEL_SLOT_D = 28.0            # Top water-fill slot depth (Y = 34..62 mm)
E24_FUNNEL_SLOT_Y = 48.0            # Center distance behind front top stainless lip (+Y = rear)
E24_WATER_OPEN_W = 118.0            # Preserved water-fill pour opening width (X = -59..+59)
E24_WATER_OPEN_D = 18.0             # Preserved water-fill pour opening depth (Y = 39..57)

# --- ER-TFT070-6 7.0" Display Panel Envelope ---
TFT_PANEL_W = 164.9                 # Outer glass/module width
TFT_PANEL_H = 100.0                 # Outer glass/module height
TFT_PANEL_THICK = 5.5               # Panel body + capacitive touch thickness
TFT_VIEW_W = 155.0                  # Active viewing opening width (+0.46 mm margin over 154.08)
TFT_VIEW_H = 87.0                   # Active viewing opening height (+0.54 mm margin over 85.92)
TFT_FIT_CLEARANCE = 0.35            # Per-side FDM print clearance for ASA/PETG

# --- Carrier PCB Envelope (RA8D2 Zero-SDRAM + ESP32-C6) ---
UI_PCB_W = 105.0
UI_PCB_H = 70.0
UI_PCB_THICK = 1.6
UI_PCB_MOUNT_DX = 97.0              # 4x M2.5 mounting hole X pitch (4 mm inset)
UI_PCB_MOUNT_DY = 62.0              # 4x M2.5 mounting hole Y pitch (4 mm inset)
UI_PCB_OFFSET_X = 0.0
UI_PCB_OFFSET_Y = 0.0
M25_INSERT_BOSS_OD = 7.0            # Boss OD for M2.5x4.0 brass heat-set insert
M25_INSERT_BORE_ID = 3.8            # Pilot bore ID for M2.5 heat-set insert
UI_STANDOFF_H = 6.0                 # Standoff height off inner rear bulkhead

# --- 2-Piece Clamshell Display Housing & Ergonomic Tilt ---
HOUSING_WALL = 3.0                  # >= 2.5 mm everywhere for ASA/PETG FDM strength
HOUSING_BULKHEAD = 3.5              # Rear cover bulkhead thickness
HOUSING_BEZEL_THICK = 2.6           # Front retaining lip thickness
HOUSING_OUTER_W = 188.0             # Extra side flange for corner M2.5 clamshell bosses & clear of LCD pocket
HOUSING_OUTER_H = 111.7             # Preserves exact 443.64 mm total height (< 457.2 mm US cabinet!)
HOUSING_SPLIT_Z = -14.0             # Split plane: front bezel Z=-14..0, rear cover Z=-38..-14
HOUSING_DEPTH = 38.0                # Total front-to-back clamshell depth (expanded from 28 mm)
HOUSING_CORNER_R = 6.0
LAP_LIP_W = 1.2                     # Stepped moisture-shedding lap joint at split plane
LAP_LIP_H = 2.0

# Clamshell corner fastener positions (clear of LCD pocket X=+-82.8, USB-C Y=-14, EC11 Y=+22)
CLAMSHELL_BOLT_PTS = [
    (-88.5, -42.0),
    (-88.5, 42.0),
    (88.5, -42.0),
    (88.5, 42.0),
]

# Display placement in E24 machine frame (Z=0 at E24 top deck, -Y = front/barista)
# DISPLAY_ORIGIN_Y = -34.0 keeps rear face plane at Y_w = Z_w - 5.26 mm so the 38 mm clamshell
# clears E24 stainless front face by +5.26 mm at Z=0 while preserving max.Z = 63.64 mm!
DISPLAY_TILT_DEG = 45.0
DISPLAY_ORIGIN_Y = -34.0
DISPLAY_ORIGIN_Z = 25.0

# --- Mandatory Removable Rear RF Cap (ESP32-C6 Antenna Keepout) ---
RF_CAP_CENTER_X = 26.0              # Upper-right quadrant behind ESP32-C6 antenna
RF_CAP_CENTER_Y = 26.5              # Clears funnel_mount top plate (Z=4.5) by +1.6 mm!
RF_APERTURE_W = 38.0
RF_APERTURE_H = 22.0
RF_RABBET_W = 3.0
RF_RABBET_DEPTH = 1.5
RF_CAP_THICK = 3.0
RF_CAP_SCREW_DX = 48.0              # Screws at X=+2 & +50 -> 3.1 mm solid rib to aperture edge (>=2.5 mm!)

# --- Assembly 1C: Flat-Printing Funnel-Plate Mount & Lateral Split-Lid Trough ---
FUNNEL_PLATE_W = 204.0              # X = -102.0 .. +102.0
FUNNEL_PLATE_Y_MIN = 0.5            # Strictly behind display rear face (Y_w = -0.76 at Z=4.5)
FUNNEL_PLATE_Y_MAX = 76.0           # 19.0 mm solid rear wall behind water-fill slot (Y=57)
FUNNEL_PLATE_THICK = 4.5
MOUNT_ARM_X = 68.0                  # Twin gusseted arms strictly outside water-fill slot (X=+-59)
MOUNT_ARM_W = 14.0                  # Arms occupy X = +-61 .. +-75

# Coaxial M3 arm bolt holes in display local frame (verified inside arm body!)
# Y_local=+14 -> Z_w=8.03, Y_w=+2.77 | Y_local=+32 -> Z_w=20.76, Y_w=+15.50
ARM_BOLT_PTS = [
    (-MOUNT_ARM_X, 14.0),
    (-MOUNT_ARM_X, 32.0),
    (MOUNT_ARM_X, 14.0),
    (MOUNT_ARM_X, 32.0),
]

# Lateral split-lid cable trough on -X side (strictly clear of water-fill slot X=-59 & arm X=-75)
# Houses shielded 34P Molex Milli-Grid harness (51110-3451 plug: ~6.4 x 7.0 mm end-on!)
TROUGH_X_CENTER = -86.0             # Inner channel X = -94.0 .. -78.0 (16.0 mm clear width)
TROUGH_INNER_W = 16.0
TROUGH_WALL_T = 3.0
TROUGH_OUTER_W = TROUGH_INNER_W + 2 * TROUGH_WALL_T  # 22.0 mm (X = -97 .. -75)
TROUGH_INNER_H = 12.0               # Z = 4.5 .. 16.5 (passes 34P plug & braided sleeve cleanly)
TROUGH_Y_MIN = 0.5
TROUGH_Y_MAX = 74.0
TROUGH_LID_THICK = 3.0              # Removable top lid: Z = 16.5 .. 19.5
HARNESS_EXIT_X = -86.0              # Left-rear exit slot aligned dead-center with lateral trough
HARNESS_EXIT_Y_LOCAL = 18.0         # Below M2.5 corner boss (+42) and clear of RF cap (+2..+50)

# --- Assembly 2: External Cradle for Hammond 1591DBK (UL 94 V-0 FRABS) ---
# Hammond 1591DBK: 150.0 x 80.0 x 50.0 mm ext / 143.61 x 73.61 x 46.10 mm int (UL 94 V-0!)
# Internal HV mains PCB: 130.0 x 68.0 mm on 6.0 mm standoffs (+15.0 mm wire clearance above 23.5 mm PSU)
HV_BOX_EXT_W = 150.0
HV_BOX_EXT_D = 80.0
HV_BOX_EXT_H = 50.0
HV_BOX_FIT_CLEAR = 0.4              # Per-side slip fit inside cradle
HV_PCB_W = 130.0                    # 2-layer HV mains PCB inside Hammond 1591DBK
HV_PCB_H = 68.0
HV_STANDOFF_H = 6.0
HV_BRACKET_WALL = 3.5
HV_CRADLE_WALL_H = 22.0             # Protective perimeter wall height above floor
HV_ISO_SLOT_W = 3.0                 # Ventilation / HV-SELV isolation-awareness relief slot
HV_ISO_SLOT_L = 56.0
HV_PE_ACCESS_DIA = 14.0             # External M4 PE ground stud access ear (OUTSIDE box footprint!)
HV_NOTCH_W = 20.0                   # Rear open-top split-grommet notch (passes plugs cleanly!)
HV_M3_BOSS_OD = 8.4
HV_M3_BORE_ID = 4.6

# --- Assembly 3: SSR 6061-T6 Aluminum Heat Spreader Plate (CNC) ---
# Genuine DigiKey Omron G3NA-220B chassis SSR nominal datasheet dimensions
SSR_BODY_W = 43.0
SSR_BODY_L = 58.0
SSR_HOLE_PITCH = 47.6               # Exact Omron G3NA-220B datasheet mounting pitch (47.6 +/- 0.2 mm)
SSR_TAP_PILOT_DIA = 3.3             # M4 x 0.7 tapped pilot bore (for M4x10 SHCS, no rear nut under pad!)
SPREADER_W = 98.0                   # Expanded from 92 mm -> 6.0 mm outer edge margin (>= 5.0 mm!)
SPREADER_L = 70.0
SPREADER_THICK = 6.5                # Strictly >= 6.0 mm 6061-T6 Al (never bare 304 SS)
SPREADER_POCKET_DEPTH = 0.5         # Machined datum recess marking SSR thermal pad footprint
SPREADER_SLOT_PITCH_X = 74.0        # 4x M5 chassis mounting slot X spacing
SPREADER_SLOT_PITCH_Y = 46.0        # 4x M5 chassis mounting slot Y spacing
SPREADER_SLOT_W = 5.5               # M5 clearance slot width
SPREADER_SLOT_L = 12.0              # Slot outer X = 37+6 = 43.0 -> 49.0 - 43.0 = 6.0 mm margin!


def _display_plane() -> Plane:
    """Return the E24-frame Plane for the tilted display front face (screen normal = +Z_local)."""
    return Plane(
        origin=(0.0, DISPLAY_ORIGIN_Y, DISPLAY_ORIGIN_Z),
        x_dir=(1.0, 0.0, 0.0),
        z_dir=(
            0.0,
            -math.sin(math.radians(DISPLAY_TILT_DEG)),
            math.cos(math.radians(DISPLAY_TILT_DEG)),
        ),
    )


def build_display_clamshell_and_rf_cap() -> tuple[Compound, Compound, Compound]:
    """Build the 2-piece bolted clamshell ER-TFT070-6 display head + removable rear RF cap.

    Built in local display coordinates (front bezel at Z=0, split at Z=-14.0, rear bulkhead at Z=-38.0)
    then transformed cleanly onto _display_plane() in E24 machine coordinates.
    """
    pocket_w = TFT_PANEL_W + 2 * TFT_FIT_CLEARANCE   # 165.6 mm
    pocket_h = TFT_PANEL_H + 2 * TFT_FIT_CLEARANCE   # 100.7 mm
    inner_w = HOUSING_OUTER_W - 2 * HOUSING_WALL     # 182.0 mm
    inner_h = HOUSING_OUTER_H - 2 * HOUSING_WALL     # 105.7 mm
    front_h = abs(HOUSING_SPLIT_Z)                   # 14.0 mm
    rear_h = HOUSING_DEPTH - front_h                 # 24.0 mm
    bulkhead_inner_z = -HOUSING_DEPTH + HOUSING_BULKHEAD  # -34.5 mm

    # --- Part 1A: Front Bezel (Z_local = -14.0 .. 0.0) ---
    # Prints front-bezel-down with ~0% overhang and TRUE un-erased LCD retention pocket!
    with BuildPart() as front_bp:
        # Outer shell
        with BuildSketch(Plane.XY.offset(HOUSING_SPLIT_Z)):
            RectangleRounded(HOUSING_OUTER_W, HOUSING_OUTER_H, HOUSING_CORNER_R)
        extrude(amount=front_h)

        # Active viewing window straight through front bezel lip (155.0 x 87.0 mm)
        with BuildSketch(Plane.XY):
            RectangleRounded(TFT_VIEW_W, TFT_VIEW_H, 2.0)
        extrude(amount=-(HOUSING_BEZEL_THICK + 1.0), mode=Mode.SUBTRACT)

        # TRUE un-erased ER-TFT070-6 pocket (165.6 x 100.7 mm, runs from Z=-2.6 to split plane Z=-14.0)
        # Retains 2.5 mm solid perimeter wall around all 4 glass edges (never erased!)
        with BuildSketch(Plane.XY.offset(-HOUSING_BEZEL_THICK)):
            RectangleRounded(pocket_w, pocket_h, 2.0)
        extrude(amount=-(front_h - HOUSING_BEZEL_THICK + 1.0), mode=Mode.SUBTRACT)

        # Corner clearance cutouts around clamshell bosses (left/right cavity stays solid for inserts)
        # Add stepped lap-joint recess groove at split plane Z=-14.0 (1.4 mm outer wall >= 1.2 mm!)
        with BuildSketch(Plane.XY.offset(HOUSING_SPLIT_Z)):
            RectangleRounded(
                HOUSING_OUTER_W - 2.8,
                HOUSING_OUTER_H - 2.8,
                HOUSING_CORNER_R - 1.4,
            )
            RectangleRounded(
                HOUSING_OUTER_W - 2.8 - 2 * (LAP_LIP_W + 0.5),
                HOUSING_OUTER_H - 2.8 - 2 * (LAP_LIP_W + 0.5),
                max(HOUSING_CORNER_R - 3.1, 2.0),
                mode=Mode.SUBTRACT,
            )
        extrude(amount=LAP_LIP_H + 0.25, mode=Mode.SUBTRACT)

        # 4x M2.5 heat-set insert pilot bores in solid corner flanges (from split plane forward)
        with BuildSketch(Plane.XY.offset(HOUSING_SPLIT_Z)):
            with Locations(CLAMSHELL_BOLT_PTS):
                Circle(M25_INSERT_BORE_ID / 2.0)
        extrude(amount=8.5, mode=Mode.SUBTRACT)

        # Subtle front bezel outer chamfer for clean barista ergonomics
        front_edges = front_bp.faces().sort_by(Axis.Z)[-1].outer_wire().edges()
        chamfer(front_edges, length=1.2)

    # --- Part 1B: Rear Electronics Cover (Z_local = -38.0 .. -14.0) ---
    # Prints rear-bulkhead-down with ~0% overhang!
    with BuildPart() as rear_bp:
        # Outer shell block: Z = -38.0 .. -14.0
        with BuildSketch(Plane.XY.offset(-HOUSING_DEPTH)):
            RectangleRounded(HOUSING_OUTER_W, HOUSING_OUTER_H, HOUSING_CORNER_R)
        extrude(amount=rear_h)

        # Main internal electronics cavity (leaves 3.5 mm rear bulkhead)
        with BuildSketch(Plane.XY.offset(HOUSING_SPLIT_Z)):
            RectangleRounded(inner_w, inner_h, 3.5)
        extrude(amount=-(rear_h - HOUSING_BULKHEAD), mode=Mode.SUBTRACT)

        # Stepped moisture-shedding lap-joint lip rising into front bezel groove (Z=-14..-12)
        with BuildSketch(Plane.XY.offset(HOUSING_SPLIT_Z)):
            RectangleRounded(
                HOUSING_OUTER_W - 3.3,
                HOUSING_OUTER_H - 3.3,
                HOUSING_CORNER_R - 1.65,
            )
            RectangleRounded(
                HOUSING_OUTER_W - 3.3 - 2 * LAP_LIP_W,
                HOUSING_OUTER_H - 3.3 - 2 * LAP_LIP_W,
                max(HOUSING_CORNER_R - 2.85, 2.0),
                mode=Mode.SUBTRACT,
            )
        extrude(amount=LAP_LIP_H)

        # 4x Corner clamshell screw columns (solid posts inside corners, flush to Z=-14.0)
        with BuildSketch(Plane.XY.offset(bulkhead_inner_z)):
            with Locations(CLAMSHELL_BOLT_PTS):
                Circle(M25_INSERT_BOSS_OD / 2.0 + 0.5)
        extrude(amount=rear_h - HOUSING_BULKHEAD)

        # M2.5 clearance holes + rear counterbores from exterior rear bulkhead
        with BuildSketch(Plane.XY.offset(-HOUSING_DEPTH)):
            with Locations(CLAMSHELL_BOLT_PTS):
                Circle(1.45)  # Ø2.9 mm M2.5 clearance
        extrude(amount=rear_h + 1.0, mode=Mode.SUBTRACT)
        with BuildSketch(Plane.XY.offset(-HOUSING_DEPTH)):
            with Locations(CLAMSHELL_BOLT_PTS):
                Circle(2.6)  # Ø5.2 mm SHCS head counterbore
        extrude(amount=3.0, mode=Mode.SUBTRACT)

        # 4x Internal M2.5 heat-set standoffs for RA8D2/ESP32-C6 carrier PCB (105 x 70 mm)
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

        # Left-rear harness exit slot aligned dead-straight with -X lateral cable trough (X = -86 mm)
        # Fits 34P Molex Milli-Grid plug end-on (~6.4 x 7.0 mm) & split-grommet sleeve cleanly!
        with BuildSketch(Plane.XY.offset(-HOUSING_DEPTH)):
            with Locations((HARNESS_EXIT_X + 6.0, HARNESS_EXIT_Y_LOCAL)):
                SlotOverall(16.0, 11.0)
        extrude(amount=HOUSING_BULKHEAD + 2.0, mode=Mode.SUBTRACT)

        # Mandatory Rear RF Window aperture + rabbet behind ESP32-C6 antenna keepout
        with BuildSketch(Plane.XY.offset(-HOUSING_DEPTH)):
            with Locations((RF_CAP_CENTER_X, RF_CAP_CENTER_Y)):
                RectangleRounded(RF_APERTURE_W, RF_APERTURE_H, 3.0)
        extrude(amount=HOUSING_BULKHEAD + 2.0, mode=Mode.SUBTRACT)

        with BuildSketch(Plane.XY.offset(-HOUSING_DEPTH)):
            with Locations((RF_CAP_CENTER_X, RF_CAP_CENTER_Y)):
                RectangleRounded(
                    RF_APERTURE_W + 2 * RF_RABBET_W,
                    RF_APERTURE_H + 2 * RF_RABBET_W,
                    4.0,
                )
        extrude(amount=RF_RABBET_DEPTH, mode=Mode.SUBTRACT)

        # 2x M2.5 RF cap screw bosses (3.1 mm solid rib margin to aperture edge >= 2.5 mm!)
        rf_screw_pts = [
            (RF_CAP_CENTER_X - RF_CAP_SCREW_DX / 2.0, RF_CAP_CENTER_Y),
            (RF_CAP_CENTER_X + RF_CAP_SCREW_DX / 2.0, RF_CAP_CENTER_Y),
        ]
        with BuildSketch(Plane.XY.offset(bulkhead_inner_z)):
            with Locations(rf_screw_pts):
                Circle(M25_INSERT_BOSS_OD / 2.0)
        extrude(amount=5.0)
        with BuildSketch(Plane.XY.offset(-HOUSING_DEPTH)):
            with Locations(rf_screw_pts):
                Circle(M25_INSERT_BORE_ID / 2.0)
        extrude(amount=6.5, mode=Mode.SUBTRACT)

        # 4x M3 rear mounting bosses COAXIAL with funnel_mount twin arms (Y_local = +14 / +32 mm!)
        with BuildSketch(Plane.XY.offset(bulkhead_inner_z)):
            with Locations(ARM_BOLT_PTS):
                Circle(HV_M3_BOSS_OD / 2.0)
        extrude(amount=6.0)
        with BuildSketch(Plane.XY.offset(-HOUSING_DEPTH)):
            with Locations(ARM_BOLT_PTS):
                Circle(HV_M3_BORE_ID / 2.0)
        extrude(amount=7.0, mode=Mode.SUBTRACT)

        # USB-C DFU cutout + stepped plug-overmold shroud on left side wall (X = -HOUSING_OUTER_W / 2)
        left_plane = Plane.YZ.offset(-HOUSING_OUTER_W / 2.0)
        with BuildSketch(left_plane):
            with Locations((-14.0, -HOUSING_DEPTH + 12.0)):
                SlotOverall(11.0, 5.2)
        extrude(amount=HOUSING_WALL + 4.0, mode=Mode.SUBTRACT)
        with BuildSketch(left_plane):
            with Locations((-14.0, -HOUSING_DEPTH + 12.0)):
                SlotOverall(16.0, 10.0)
        extrude(amount=1.6, mode=Mode.SUBTRACT)

        # Raised EC11 Rotary Push-Encoder bore on right side wall (Y_local = +22 mm -> Z_w = +25 mm!)
        right_plane = Plane.YZ.offset(HOUSING_OUTER_W / 2.0)
        with BuildSketch(right_plane):
            with Locations((22.0, -HOUSING_DEPTH + 16.0)):
                Circle(3.6)  # Ø7.2 mm standard EC11 bushing clearance
        extrude(amount=-(HOUSING_WALL + 4.0), mode=Mode.SUBTRACT)

        # Downward drip-baffle intake slots along bottom wall (Y = -HOUSING_OUTER_H / 2)
        bottom_plane = Plane.XZ.offset(-HOUSING_OUTER_H / 2.0)
        with BuildSketch(bottom_plane):
            for vx in (-56.0, -38.0, -20.0, 20.0, 38.0, 56.0):
                with Locations((vx, -HOUSING_DEPTH + 12.5)):
                    SlotOverall(11.0, 2.8)
        extrude(amount=HOUSING_WALL + 4.0, mode=Mode.SUBTRACT)

        # Upper exhaust louver slots along top wall (Y = +HOUSING_OUTER_H / 2) for passive convection
        top_plane = Plane.XZ.offset(HOUSING_OUTER_H / 2.0)
        with BuildSketch(top_plane):
            for vx in (-50.0, -25.0, 25.0, 50.0):
                with Locations((vx, -HOUSING_DEPTH + 11.5)):
                    SlotOverall(12.0, 2.8)
        extrude(amount=-(HOUSING_WALL + 4.0), mode=Mode.SUBTRACT)

        # Subtle rear outer edge chamfer
        rear_edges = rear_bp.faces().sort_by(Axis.Z)[0].outer_wire().edges()
        chamfer(rear_edges, length=1.0)

    # --- Part 1C: Removable ASA/PETG Rear RF Cap ---
    rabbet_clear = 0.25
    with BuildPart() as rf_cap_bp:
        cap_outer_z = -HOUSING_DEPTH - (RF_CAP_THICK - RF_RABBET_DEPTH)
        with BuildSketch(Plane.XY.offset(cap_outer_z)):
            with Locations((RF_CAP_CENTER_X, RF_CAP_CENTER_Y)):
                RectangleRounded(
                    RF_APERTURE_W + 2 * (RF_RABBET_W - rabbet_clear),
                    RF_APERTURE_H + 2 * (RF_RABBET_W - rabbet_clear),
                    3.5,
                )
        extrude(amount=RF_CAP_THICK)

        with BuildSketch(Plane.XY.offset(cap_outer_z)):
            with Locations((RF_CAP_CENTER_X, RF_CAP_CENTER_Y)):
                SlotOverall(RF_CAP_SCREW_DX + 10.0, 11.0)
        extrude(amount=RF_CAP_THICK - RF_RABBET_DEPTH)

        with BuildSketch(Plane.XY.offset(cap_outer_z)):
            with Locations(rf_screw_pts):
                Circle(1.45)  # Ø2.9 mm M2.5 clearance
        extrude(amount=RF_CAP_THICK + 1.0, mode=Mode.SUBTRACT)

    disp_loc = _display_plane().location
    return (
        front_bp.part.moved(disp_loc),
        rear_bp.part.moved(disp_loc),
        rf_cap_bp.part.moved(disp_loc),
    )


def build_funnel_mount_assembly() -> tuple[Compound, Compound, Compound]:
    """Build flat-printing zero-drill E24 funnel-plate mount, bolt-on collar, and trough lid.

    All 3 parts print completely flat on Z = 0 with ~0% downward overhang!
    - funnel_mount  : Flat top deck plate + water-fill slot + lateral split-lid cable trough
                      (X = -97..-75 mm, bypassing water-fill slot!) + twin gusseted arms at
                      X = +/-68 mm trimmed mathematically flush to display_rear_cover.
    - funnel_collar : Drop-in locating collar (174 x 26.5 mm) + un-notched front stainless hook.
    - trough_lid    : Removable top cover sealing the lateral cable trough cleanly.
    """
    disp_plane = _display_plane()
    rear_face_plane = disp_plane.offset(-HOUSING_DEPTH)
    plate_d = FUNNEL_PLATE_Y_MAX - FUNNEL_PLATE_Y_MIN
    plate_y_center = (FUNNEL_PLATE_Y_MAX + FUNNEL_PLATE_Y_MIN) / 2.0

    # --- Part 1D: Main Funnel Mount Plate + Lateral Cable Trough + Twin Gusseted Arms ---
    with BuildPart() as funnel_bp:
        # 1. Flat base plate resting on E24 stainless deck (Z = 0.0 .. 4.5 mm)
        with BuildSketch(Plane.XY):
            with Locations((0.0, plate_y_center)):
                RectangleRounded(FUNNEL_PLATE_W, plate_d, 6.0)
        extrude(amount=FUNNEL_PLATE_THICK)

        # 2. Preserved water-fill funnel opening (X = -59..+59, Y = 39..57 -> 19.0 mm rear wall!)
        with BuildSketch(Plane.XY.offset(-1.0)):
            with Locations((0.0, E24_FUNNEL_SLOT_Y)):
                SlotOverall(E24_WATER_OPEN_W, E24_WATER_OPEN_D)
        extrude(amount=FUNNEL_PLATE_THICK + 2.0, mode=Mode.SUBTRACT)

        # 3. Lateral split-lid cable trough side walls (X = -97..-75, Y = 0.5..74.0, Z = 4.5..16.5)
        # Strictly bypasses the water-fill slot (16.0 mm solid gap from X=-59 to X=-75!)
        trough_d = TROUGH_Y_MAX - TROUGH_Y_MIN
        trough_yc = (TROUGH_Y_MAX + TROUGH_Y_MIN) / 2.0
        for sx in (-1.0, 1.0):
            wall_x = TROUGH_X_CENTER + sx * (TROUGH_INNER_W / 2.0 + TROUGH_WALL_T / 2.0)
            with BuildSketch(Plane.XY.offset(FUNNEL_PLATE_THICK)):
                with Locations((wall_x, trough_yc)):
                    Rectangle(TROUGH_WALL_T, trough_d)
            extrude(amount=TROUGH_INNER_H)

        # Rear end wall closing the trough (leaving clean drop-through slot into E24 rear cavity)
        with BuildSketch(Plane.XY.offset(FUNNEL_PLATE_THICK)):
            with Locations((TROUGH_X_CENTER, TROUGH_Y_MAX - TROUGH_WALL_T / 2.0)):
                Rectangle(TROUGH_OUTER_W, TROUGH_WALL_T)
        extrude(amount=TROUGH_INNER_H)

        # Harness drop-through exit slot into E24 rear service cavity (5.5 mm solid rear edge margin!)
        with BuildSketch(Plane.XY.offset(-1.0)):
            with Locations((TROUGH_X_CENTER, 65.5)):
                SlotOverall(14.0, 10.0)
        extrude(amount=FUNNEL_PLATE_THICK + 2.0, mode=Mode.SUBTRACT)

        # 4. Twin structural gusseted support arms at X = +/-68 mm (clear of water-fill slot & trough)
        # Rise UP from plate so tilted mating face faces UP (+45 deg = 0% overhang!)
        for sx in (-1.0, 1.0):
            with BuildSketch(Plane.XY.offset(FUNNEL_PLATE_THICK)):
                with Locations((sx * MOUNT_ARM_X, 13.0)):
                    RectangleRounded(MOUNT_ARM_W, 25.0, 2.5)
            extrude(amount=34.0)

        # Trim arms & lateral cable trough walls strictly flush with display_rear_cover rear bulkhead
        # (0.000 mm gap, 0.000 mm penetration!)
        with BuildSketch(rear_face_plane):
            Rectangle(HOUSING_OUTER_W + 60.0, HOUSING_OUTER_H + 60.0)
        extrude(amount=80.0, mode=Mode.SUBTRACT)

        # 4x Coaxial M3 clearance holes through twin arms matching display_rear_cover M3 bosses
        with BuildSketch(rear_face_plane):
            with Locations(ARM_BOLT_PTS):
                Circle(1.7)  # Ø3.4 mm M3 clearance
        extrude(amount=-35.0, mode=Mode.SUBTRACT)

        # 4x M2.5 bolt-on collar holes joining funnel_mount <-> funnel_collar (flat Z=0 interface)
        collar_bolt_pts = [(-66.0, 48.0), (66.0, 48.0), (-45.0, 31.0), (45.0, 31.0)]
        with BuildSketch(Plane.XY.offset(-1.0)):
            with Locations(collar_bolt_pts):
                Circle(1.45)
        extrude(amount=FUNNEL_PLATE_THICK + 2.0, mode=Mode.SUBTRACT)

    # --- Part 1E: Flat-Printing Drop-In Water-Fill Collar & Un-Notched Front Lip Hook ---
    # Mates flush beneath funnel_mount at Z = 0.0 (zero drilling, prints upside-down w/ 0% overhang!)
    with BuildPart() as collar_bp:
        # Thin upper locator frame inside deck perimeter (Z = -2.5 .. 0.0)
        with BuildSketch(Plane.XY.offset(-2.5)):
            with Locations((0.0, 35.0)):
                RectangleRounded(180.0, 62.0, 4.0)
        extrude(amount=2.5)

        # Stepped drop-in water-fill collar descending into E24 slot (Z = -8.0 .. -2.5)
        with BuildSketch(Plane.XY.offset(-8.0)):
            with Locations((0.0, E24_FUNNEL_SLOT_Y)):
                RectangleRounded(E24_FUNNEL_SLOT_W - 2.0, E24_FUNNEL_SLOT_D - 1.5, 5.0)
        extrude(amount=5.5)

        # Un-notched front stainless top-lip retention hook (Y = -3.8 .. +0.5, Z = -9.0 .. -2.5)
        # Strictly clear of display_rear_cover (rear face at Y_w = -5.26 at Z=0 -> +1.46 mm clean gap!)
        with BuildSketch(Plane.XY.offset(-9.0)):
            with Locations((0.0, -1.6)):
                RectangleRounded(124.0, 4.4, 1.5)
        extrude(amount=6.5)

        # Bridge tab tying front hook smoothly to frame floor (Z = -2.5 .. 0.0)
        with BuildSketch(Plane.XY.offset(-2.5)):
            with Locations((0.0, 1.8)):
                RectangleRounded(124.0, 11.2, 2.0)
        extrude(amount=2.5)

        # Preserved water-fill funnel opening straight through collar
        with BuildSketch(Plane.XY.offset(-10.0)):
            with Locations((0.0, E24_FUNNEL_SLOT_Y)):
                SlotOverall(E24_WATER_OPEN_W, E24_WATER_OPEN_D)
        extrude(amount=12.0, mode=Mode.SUBTRACT)

        # Clear interior cutout saving material (leaves strong frame + front tie ribs)
        with BuildSketch(Plane.XY.offset(-4.0)):
            with Locations((0.0, 18.0)):
                RectangleRounded(112.0, 20.0, 3.0)
        extrude(amount=6.0, mode=Mode.SUBTRACT)

        # 4x M2.5 mounting holes aligned with funnel_mount
        with BuildSketch(Plane.XY.offset(-4.0)):
            with Locations(collar_bolt_pts):
                Circle(1.45)
        extrude(amount=6.0, mode=Mode.SUBTRACT)

    # --- Part 1F: Removable Flat-Printing Lateral Cable Trough Lid ---
    # Square front end at Y=14.5 mm (0.26 mm clear of display rear face at Z=19.5 -> 3.0 mm uniform wall!)
    lid_y_min = 14.5
    lid_d = TROUGH_Y_MAX - lid_y_min
    lid_yc = (TROUGH_Y_MAX + lid_y_min) / 2.0
    with BuildPart() as lid_bp:
        with BuildSketch(Plane.XY.offset(FUNNEL_PLATE_THICK + TROUGH_INNER_H)):
            with Locations((TROUGH_X_CENTER, lid_yc)):
                RectangleRounded(TROUGH_OUTER_W, lid_d, 1.5)
        extrude(amount=TROUGH_LID_THICK)

    return funnel_bp.part, collar_bp.part, lid_bp.part


def build_hv_lower_rear_bracket() -> Compound:
    """Build Assembly 2: External Zero-Drill Cradle for Hammond 1591DBK (UL 94 V-0 FRABS).

    Sized for Hammond 1591DBK (150.0 x 80.0 x 50.0 mm ext / 143.61 x 73.61 x 46.10 mm int),
    which houses the 130.0 x 68.0 mm 2-layer HV mains PCB with +15.0 mm overhead wire clearance.
    - External Ø14 mm M4 PE ground stud access ear strictly OUTSIDE box footprint.
    - Open-top rear split-grommet notches above PCB plane (passes 34P Milli-Grid plug cleanly).
    - Zero-drill M4 slotted chassis mounting ears + retention strap slots (no drilling into V-0 box!).
    - Explicit 3.0 x 56.0 mm ventilation / HV-SELV isolation-awareness relief slot.
    """
    inner_w = HV_BOX_EXT_W + 2 * HV_BOX_FIT_CLEAR   # 150.8 mm
    inner_d = HV_BOX_EXT_D + 2 * HV_BOX_FIT_CLEAR   # 80.8 mm
    tray_w = inner_w + 2 * HV_BRACKET_WALL          # 157.8 mm
    tray_d = inner_d + 2 * HV_BRACKET_WALL          # 87.8 mm

    with BuildPart() as hv_bp:
        # Solid base plate (Z = 0 .. 3.5 mm)
        with BuildSketch(Plane.XY):
            RectangleRounded(tray_w, tray_d, 5.0)
        extrude(amount=HV_BRACKET_WALL)

        # Perimeter retention walls (rear + left + right + low front lip; top open for box drop-in)
        with BuildSketch(Plane.XY.offset(HV_BRACKET_WALL)):
            # Rear wall
            with Locations((0.0, tray_d / 2.0 - HV_BRACKET_WALL / 2.0)):
                Rectangle(tray_w - 4.0, HV_BRACKET_WALL)
            # Left & right walls
            for sx in (-1.0, 1.0):
                with Locations((sx * (tray_w / 2.0 - HV_BRACKET_WALL / 2.0), 0.0)):
                    Rectangle(HV_BRACKET_WALL, tray_d - 4.0)
        extrude(amount=HV_CRADLE_WALL_H)

        # Low front lip (Z = 3.5 .. 11.5 mm) keeping box captive without blocking service access
        with BuildSketch(Plane.XY.offset(HV_BRACKET_WALL)):
            with Locations((0.0, -tray_d / 2.0 + HV_BRACKET_WALL / 2.0)):
                Rectangle(tray_w - 16.0, HV_BRACKET_WALL)
        extrude(amount=8.0)

        # External Ø14 mm M4 PE ground stud access ear strictly OUTSIDE box footprint (-X side)
        pe_ear_x = -tray_w / 2.0 - 11.5
        with BuildSketch(Plane.XY):
            with Locations((pe_ear_x, 12.0)):
                RectangleRounded(27.0, 26.0, 4.0)
        extrude(amount=HV_BRACKET_WALL + 1.5)
        with BuildSketch(Plane.XY):
            with Locations((pe_ear_x - 2.0, 12.0)):
                Circle(HV_PE_ACCESS_DIA / 2.0)
        extrude(amount=HV_BRACKET_WALL + 3.0, mode=Mode.SUBTRACT)

        # Zero-drill M4 slotted chassis mounting ears (clamp onto existing E24 seam screws)
        for sx in (-1.0, 1.0):
            with BuildSketch(Plane.XY):
                with Locations((sx * (tray_w / 2.0 + 10.0), -22.0)):
                    RectangleRounded(24.0, 22.0, 4.0)
            extrude(amount=HV_BRACKET_WALL + 1.5)
            with BuildSketch(Plane.XY):
                with Locations((sx * (tray_w / 2.0 + 11.0), -22.0)):
                    SlotOverall(11.0, 4.5)
            extrude(amount=HV_BRACKET_WALL + 3.0, mode=Mode.SUBTRACT)

        # Rear open-top split-grommet notches (start at Z=11.5 mm, strictly above 6 mm PCB plane!)
        # Prints flat with 0% overhang AND easily passes 34P Milli-Grid plug / AC mains cord!
        rear_notch_plane = Plane.XY.offset(HV_BRACKET_WALL + 8.0)
        with BuildSketch(rear_notch_plane):
            for nx in (-38.0, 38.0):
                with Locations((nx, tray_d / 2.0 - HV_BRACKET_WALL / 2.0)):
                    Rectangle(HV_NOTCH_W, HV_BRACKET_WALL + 4.0)
        extrude(amount=HV_CRADLE_WALL_H, mode=Mode.SUBTRACT)

        # Retention Velcro/zip-tie strap slots near floor (secures 1591DBK without drilling V-0 case!)
        for sx in (-46.0, 46.0):
            with BuildSketch(Plane.XY):
                with Locations((sx, -tray_d / 2.0 + 14.0), (sx, tray_d / 2.0 - 14.0)):
                    SlotOverall(22.0, 4.0)
            extrude(amount=HV_BRACKET_WALL + 2.0, mode=Mode.SUBTRACT)

        # Explicit HV/SELV isolation-awareness & cooling slot (3.0 x 56.0 mm)
        with BuildSketch(Plane.XY):
            with Locations((18.0, 0.0)):
                SlotOverall(HV_ISO_SLOT_L, HV_ISO_SLOT_W, rotation=90.0)
        extrude(amount=HV_BRACKET_WALL + 2.0, mode=Mode.SUBTRACT)

    return hv_bp.part


def build_ssr_al_spreader_plate() -> Compound:
    """Build Assembly 3: CNC 6061-T6 Aluminum Heat Spreader Plate for Omron G3NA-220B SSR.

    - Strictly >=6.0 mm thick (6.5 mm) 6061-T6 aluminum (never bare 304 stainless steel).
    - Machined 0.5 mm datum pocket for Omron G3NA-220B (43.0 x 58.0 mm nominal footprint).
    - 2x Ø3.3 mm tapped M4x0.7 pilot bores at exact 47.6 mm pitch (M4x10 SHCS, no rear nut!).
    - 4x M5 elongated chassis mounting slots with 6.0 mm outer edge margin (>= 5.0 mm!).
    """
    with BuildPart() as ssr_bp:
        # Solid 6061-T6 aluminum plate (Z = 0 .. 6.5 mm)
        with BuildSketch(Plane.XY):
            RectangleRounded(SPREADER_W, SPREADER_L, 4.0)
        extrude(amount=SPREADER_THICK)

        # 0.5 mm machined datum recess marking Omron G3NA-220B thermal interface pad
        with BuildSketch(Plane.XY.offset(SPREADER_THICK)):
            RectangleRounded(SSR_BODY_W + 1.0, SSR_BODY_L + 1.0, 3.0)
        extrude(amount=-SPREADER_POCKET_DEPTH, mode=Mode.SUBTRACT)

        # 2x Ø3.3 mm tapped M4x0.7 pilot bores at exact 47.6 mm datasheet pitch
        with BuildSketch(Plane.XY.offset(SPREADER_THICK)):
            with Locations((0.0, -SSR_HOLE_PITCH / 2.0), (0.0, SSR_HOLE_PITCH / 2.0)):
                Circle(SSR_TAP_PILOT_DIA / 2.0)
        extrude(amount=-(SPREADER_THICK + 1.0), mode=Mode.SUBTRACT)

        # 4x M5 elongated chassis mounting slots on outer flanges (6.0 mm X / 9.25 mm Y edge margin!)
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

    # Clean old single-piece display_housing exports if present (superseded by 2-piece clamshell)
    for stale in ("display_housing.step", "display_housing.stl"):
        p = exports_dir / stale
        if p.exists():
            p.unlink()

    print("Building Assembly 1 (2-Piece Clamshell Display Head + RF Cap + Flat-Printing Funnel Mount)...")
    display_front, display_rear, rear_rf_cap = build_display_clamshell_and_rf_cap()
    funnel_mount, funnel_collar, trough_lid = build_funnel_mount_assembly()

    print("Building Assembly 2 (External Hammond 1591DBK UL 94 V-0 Cradle)...")
    hv_bracket = build_hv_lower_rear_bracket()

    print("Building Assembly 3 (SSR 6061-T6 Aluminum Heat Spreader Plate)...")
    ssr_spreader = build_ssr_al_spreader_plate()

    single_outputs = {
        "display_front_bezel": display_front,
        "display_rear_cover": display_rear,
        "rear_rf_cap": rear_rf_cap,
        "funnel_mount": funnel_mount,
        "funnel_collar": funnel_collar,
        "trough_lid": trough_lid,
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
    asm1 = Compound(
        children=[
            display_front.solids()[0],
            display_rear.solids()[0],
            rear_rf_cap.solids()[0],
            funnel_mount.solids()[0],
            funnel_collar.solids()[0],
            trough_lid.solids()[0],
        ]
    )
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
    assert total_installed_height_mm < US_CABINET_CLEARANCE_MM, (
        f"FAIL: Total height {total_installed_height_mm:.2f} mm exceeds {US_CABINET_CLEARANCE_MM} mm cabinet limit!"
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

    # Kit showcase compound
    kit = Compound(
        children=[
            display_front.solids()[0],
            display_rear.solids()[0],
            rear_rf_cap.solids()[0],
            funnel_mount.solids()[0],
            funnel_collar.solids()[0],
            trough_lid.solids()[0],
            hv_bracket.solids()[0].moved(Pos(-95.0, 165.0, 0.0)),
            ssr_spreader.solids()[0].moved(Pos(90.0, 165.0, 0.0)),
        ]
    )
    export_step(kit, str(exports_dir / "espresso_full_mechanical_kit.step"))
    export_stl(kit, str(exports_dir / "espresso_full_mechanical_kit.stl"))

    summary = {
        "e24_deck_height_mm": E24_DECK_HEIGHT_MM,
        "us_cabinet_clearance_mm": US_CABINET_CLEARANCE_MM,
        "display_tilt_deg": DISPLAY_TILT_DEG,
        "housing_depth_mm": HOUSING_DEPTH,
        "hv_enclosure": "Hammond 1591DBK (UL 94 V-0, 150.0 x 80.0 x 50.0 mm ext)",
        "hv_pcb_mm": [HV_PCB_W, HV_PCB_H],
        "ssr_hole_pitch_mm": SSR_HOLE_PITCH,
        "ssr_pilot_bore_mm": SSR_TAP_PILOT_DIA,
        "peak_above_deck_mm": round(peak_above_deck_mm, 2),
        "total_installed_height_mm": round(total_installed_height_mm, 2),
        "cabinet_margin_mm": round(cabinet_margin_mm, 2),
        "parts": metrics,
    }
    (exports_dir / "build_metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("Build complete! Metrics written to exports/build_metrics.json")


if __name__ == "__main__":
    main()
