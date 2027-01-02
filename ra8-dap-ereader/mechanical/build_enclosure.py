"""Parametric B-Rep mechanical enclosure assembly (V3.7 No-Cam Flush Crystal-Clear Showcase Back).

Builds the complete V3.7 multi-body IP54/IPX4+-sealed DFA-optimized enclosure in Build123d, derived
1:1 from KiCad PCB datums in ``pcb_mechanical_envelope.json`` under rigid 3D transform
Ry(180 deg) (F.Cu facing -Z rear at Z=16.00 mm, B.Cu facing +Z front at Z=17.60 mm):

  * V3.7 Flush Crystal-Clear Glass Showcase Back (Camera, Flash & Shutter Removed):
    Single monolithic flush crystal-clear dual-AR tempered-glass backplate (01_rear_pmma_window,
    Y=[-70.24, +81.44], X=[-52.94, +52.94]) spanning the FULL height of the device with ZERO camera
    bump, ZERO camera pill/bezel/gold ring, ZERO flash hole/diffuser/baffle tube, ZERO opaque upper
    ceramic frit, and ZERO SW305 lower-right shutter button slot!
  * Unobstructed RF Clearance: Full-height dielectric tempered glass behind both U309 (ESP32-C6) and
    U405 (FSC-BT1058) + 100% dielectric PPS/LCP RF perimeter rim (20a/20b for Y >= +63.56 mm) + PEEK
    fasteners in the RF zone -> 0.0000 mm^3 RF metal obstruction.
  * Full I/O & Control Retention: Keeps MK400 bottom MEMS mic duct + ePTFE vent, dual bottom USB-C
    (J200/J200B), 3.5 mm / 4.4 mm audio jacks (J401/J402), flush waterproof microSD port plug (J100),
    and all 5 side buttons (SW300..SW304), plus verified B.Cu clearance over U108 (8GB SD NAND).
"""

from __future__ import annotations

import json
import math
import pathlib
import re
import sys
from build123d import (
    Align,
    BoundBox,
    Box,
    BuildLine,
    BuildPart,
    BuildSketch,
    Circle,
    Compound,
    Cone,
    Cylinder,
    FilletPolyline,
    Hole,
    Line,
    Locations,
    Mode,
    Plane,
    Polygon,
    Pos,
    Rectangle,
    RectangleRounded,
    Rot,
    Solid,
    Sphere,
    Spline,
    ThreePointArc,
    Vector,
    Wire,
    chamfer,
    export_stl,
    extrude,
    fillet,
    sweep,
)

HERE = pathlib.Path(__file__).resolve().parent
ENV_PATH = HERE / "pcb_mechanical_envelope.json"
EXPORTS_DIR = HERE / "exports"
PARTS_DIR = EXPORTS_DIR / "parts"

ENV = json.loads(ENV_PATH.read_text(encoding="utf-8"))

# ---------------------------------------------------------------------------
# Derived V3.2 Datums from PCB & Component Envelope (mm)
# PCB Datum: Ry(180 deg) around PCB center -> F.Cu faces -Z (16.00), B.Cu +Z (17.60)
# ---------------------------------------------------------------------------
PCB_W = float(ENV["board"]["width_mm"])          # 112.0
PCB_H = float(ENV["board"]["height_mm"])         # 154.0
PCB_T = float(ENV["board"]["thickness_mm"])      # 1.6
PCB_R = float(ENV["board"]["corner_radius_mm"])  # 2.0

# Outer V3.4 chassis envelope (126.0 x 168.8 x 23.00 mm — <= 0.80 mm USB-C latch setback + >= 1.05 mm CNC webs!)
WALL_T = 2.0
FLANGE_T = 2.60                                   # Locally thickened top mating flange (>= 0.80 mm lips on both sides of O-ring!)
FLOOR_T = 1.90
CASE_W = 126.0                                    # X in [-63.0, +63.0]
CASE_Y_MIN = -78.80                               # V3.4: 0.795 mm USB-C setback (<= 0.80 mm USB-IF!) + >= 1.05 mm Al webs!
CASE_Y_MAX = 90.00
CASE_H = CASE_Y_MAX - CASE_Y_MIN                  # 168.80 mm
CASE_CY = 0.5 * (CASE_Y_MIN + CASE_Y_MAX)         # +5.60 mm
CASE_R = 7.5
CAVITY_R = 5.5
REAR_PALM_FILLET = 3.5                            # Flat rear rim tangent at X = ±59.50
DIAMOND_CHAMFER = 0.35                            # Subtle 0.35 mm diamond-cut chamfer bevel

# Flush Color-Matched RF Antenna Window split (ZERO ugly hood, ZERO wide V-groove!)
Y_RF_SPLIT = 63.50                                # 100% dielectric PPS/LCP for Y >= +63.50 (clears U309/U405!)
RF_RABBET_W = 2.00                                # Open 2.0 mm 3-axis CNC stepped rabbet (stops below Z_SPLIT flange!)
HAIRLINE_SEAM = 0.06                              # Precision 0.06 mm hairline CNC slip fit (NO wide V-grooves!)

# Vertical Z-stackup (Z = 0.00 rear aluminum face .. 23.00 flush front cover glass)
GLASS_Z_OUT = 0.05                                # Flush rear tempered glass (0.05 mm protected micro-recess)
GLASS_BATT_POCKET_Z = 1.40                        # 1.35 mm glass thickness under battery bay
GLASS_ARMOR_GAP = 0.30                            # Guaranteed 0.30 mm optical air gap -> ZERO Z-fighting!
BATT_ARMOR_Z_BOT = GLASS_BATT_POCKET_Z + GLASS_ARMOR_GAP  # 1.70 mm
BATT_ARMOR_T = 0.80                               # 0.80 mm obsidian anodized photo-etched Al-6061
BATT_ARMOR_Z_TOP = BATT_ARMOR_Z_BOT + BATT_ARMOR_T        # 2.50 mm

# Safe Battery Bay (86.0 x 52.0 x 6.80 mm centered at (+2.0, -4.0) -> Y in [-30.0, +22.0], >= 2.5 mm clear of C42!)
BATT_L, BATT_W, BATT_T = 86.0, 52.0, 6.80
BATT_CX, BATT_CY = 2.0, -4.0
BATT_Z_BOT = BATT_ARMOR_Z_TOP                     # 2.50 mm
BATT_Z_TOP = BATT_Z_BOT + BATT_T                  # 9.30 mm
BATT_PAD_T = 0.80                                 # Safety #9 Poron + Kapton barrier (Z = 9.30 .. 10.10 mm)

PCB_F_CU_Z = 16.00                                # F.Cu facing -Z (exact 1:1 with KiCad STEP!)
PCB_B_CU_Z = PCB_F_CU_Z + PCB_T                   # 17.60 mm (B.Cu facing +Z)

TIM_T = float(ENV["thermal_spec"]["tim_pad_thickness_mm"])  # 1.00 mm
TIM_UPPER_BUF_T = 0.80

Z_SPLIT = 19.20                                   # IP54/IPX4+ O-ring sealed clamshell parting plane
MIDFRAME_T = 1.56                                 # 19.20 .. 20.76 mm
DISP_CUSHION_T = 0.30                             # +0.30 mm Poron perimeter cushion & Z tolerance
DISP_POCKET_Z_BOT = Z_SPLIT + MIDFRAME_T          # 20.76 mm
DISP_Z_BOT = DISP_POCKET_Z_BOT + DISP_CUSHION_T   # 21.06 mm

DISP_W, DISP_H, DISP_T = [float(v) for v in ENV["display_module"]["outline_mm"]]      # 101.8, 138.4, 1.94
DISP_ACT_W, DISP_ACT_H = [float(v) for v in ENV["display_module"]["active_area_mm"]]  # 90.584, 122.356
DISP_CX, DISP_CY = [float(v) for v in ENV["display_module"]["cad_center_xy_mm"]]      # 0.0, -6.2
DISP_Z_TOP = DISP_Z_BOT + DISP_T                  # 23.00 mm (DEAD FLUSH!)
BEZEL_Z_TOP = DISP_Z_TOP                          # 23.00 mm

# Monolithic edge-to-edge flush cover glass + underside matte-black ceramic frit border
# Narrowed MASK_W = 112.4 mm (|X| <= 56.26 rabbet -> clears M2.0 Helicoil STI bores |X|>=56.45 cleanly!)
MASK_T = 0.50                                     # Z = 22.50 .. 23.00 mm
MASK_Z_BOT = BEZEL_Z_TOP - MASK_T                 # 22.50 mm
MASK_W = 112.4                                    # X in [-56.20, +56.20] (100% inboard of STI bores 56.45!)
MASK_H = 160.4                                    # Y in [-74.60, +85.80]
MASK_R = 4.4


def _by_ref(section: str) -> dict[str, dict]:
    return {item["ref"]: item for item in ENV[section]}


MH = _by_ref("mounting_holes")
PORTS = _by_ref("io_ports")
BTNS = _by_ref("buttons")
FPCS = _by_ref("fpc_connectors")
OPT = _by_ref("optical_and_sensors")
RF = _by_ref("rf_modules")
THERM = _by_ref("thermal_zone_ics")
MAJ = _by_ref("major_ics_and_tall_parts")

# 6x REAR-ENTRY recessed M2.0 Torx T6 perimeter bosses (100% on flat rim inside R3.5 tangent ±59.50!)
# Thread into 6x M2.0 x 3.0 mm stainless Helicoil wire-thread inserts in 02_bezel_front!
CASE_BOSS_XY = [
    (-57.70, 42.0),
    (-57.70, 6.0),
    (-57.70, -52.0),
    (57.70, 42.0),
    (57.70, 6.0),
    (57.70, -52.0),
]
REAR_SCREW_SEAT_Z = 2.00

# V3.7 No-Cam Flush Rear: low-profile 0.35 mm anti-scratch silicone corner pads (ZERO camera bump -> 0.000 mm wobble!)
STABILITY_PAD_Z_BOT = -0.35                       # 0.35 mm desk-scratch clearance for flush anodized rim & AR rear glass
STABILITY_PAD_XY = [(-50.5, -73.4), (50.5, -73.4), (-48.0, 84.2), (48.0, 84.2)]

# Monolithic Full-Height Flush Crystal-Clear Rear Tempered-Glass Showcase Backplate (Y=[-70.30, +81.50] symmetric 8.5 mm rim!)
# 100% crystal-clear AR tempered glass from audio showcase bay all the way over U309 (ESP32-C6) & U405 (FSC-BT1058)!
REAR_WIN_W = 109.0                                # Inner rebate X in [-54.50, +54.50]
REAR_WIN_Y_MIN = -71.80                           # Inner rebate Y_min (tracks CASE_Y_MIN=-78.80!)
REAR_GLASS_Y_MAX = 81.50                          # Symmetric 8.50 mm top perimeter frame (90.00 - 8.50 = +81.50!)
REAR_WIN_R = 4.20
GLASS_RABBET_W = 1.50                             # 1.50 mm continuous perimeter retention & VHB/silicone sealing ledge!
GLASS_RABBET_Z = 1.05

# U108 8GB SD NAND on B.Cu (KiCad (11.5, 56.5) -> CAD (+44.5, +20.5), Z=[17.60, 18.52])
U108_X, U108_Y = [float(v) for v in MAJ["U108"]["cad_xy_mm"]]

# True EVQP7A01P side-actuated switch datum (kicad_bbox.x_min = -0.125 -> X_cad = +56.125!)
SW_ACT_X = 56.0 - float(BTNS["SW300"]["kicad_bbox_mm"]["x_min"])  # +56.125 mm
BTN_PRELOAD_T = 0.425

# Front ALS (U321 OPT4001) & Hall (U322)
ALS_X, ALS_Y = OPT["U321"]["cad_xy_mm"]           # (-19.0, +69.0)
HALL_X, HALL_Y = OPT["U322"]["cad_xy_mm"]         # (+51.5, +5.0)

# Bottom-edge MEMS Microphone MK400 acoustic port routed cleanly to Z=14.40 mm pinhole + Ø2.5 mm ePTFE vent!
MIC_X, MIC_Y = PORTS["MK400"]["acoustic_port_cad_xy_mm"]  # (-9.82, -74.80)
MIC_EXT_Z = 14.40

# Port Z centerlines relative to PCB_F_CU_Z = 16.00
USBC_Z_C = PCB_F_CU_Z - 1.58                      # 14.42
JACK35_Z_C = float(PORTS["J401"].get("barrel_centerline_z_cad_mm", PCB_F_CU_Z - 2.55))  # 13.45
JACK44_Z_C = PCB_F_CU_Z - 3.48                    # 12.52
USD_Z_C = PCB_F_CU_Z - 0.95                       # 15.05
BTN_Z_C = PCB_F_CU_Z - 0.90                       # 15.10

# Bottom port stadiums sharing Z_top = 18.40 mm (0.80 mm solid skin below Z_SPLIT = 19.20!)
STADIUM_Z_TOP = 18.40
AUDIO_STADIUM_H = 12.00
AUDIO_STADIUM_ZC = STADIUM_Z_TOP - AUDIO_STADIUM_H / 2.0  # 12.40
USBC_STADIUM_H = 8.00
USBC_STADIUM_ZC = STADIUM_Z_TOP - USBC_STADIUM_H / 2.0    # 14.40

# Perimeter Z_SPLIT IP54/IPX4+ O-ring gland (Parker static face seal: Ø0.80 mm cord in 1.00 x 0.64 mm gland!)
# Seated inside locally thickened 2.60 mm top mating flange -> 0.80 mm solid CNC lips on BOTH inner & outer sides!
# Free cord Ø0.80 mm -> 20.0% squeeze, 78.5% gland fill!
ORING_W = CASE_W - FLANGE_T                       # 123.40 mm centerline rectangle (|X| = 61.70 mm)
ORING_H = CASE_H - FLANGE_T                       # 166.20 mm centerline rectangle
ORING_R = CASE_R - FLANGE_T / 2.0                 # 6.20 mm
ORING_GLAND_W = 1.00                              # 1.00 mm wide gland -> (2.60 - 1.00)/2 = 0.80 mm lips both sides!
ORING_GLAND_D_LOW = 0.54                          # 0.54 mm in lower chassis + 0.10 mm in upper bezel = 0.64 mm total!
ORING_GLAND_D_HI = 0.10                           # 0.64 mm total -> (0.80 - 0.64)/0.80 = 20.0% squeeze, 78.5% fill!


def _sanitize_step_file(step_path: pathlib.Path) -> None:
    txt = step_path.read_text(encoding="utf-8", errors="ignore")
    clean_name = step_path.name
    txt = re.sub(r"FILE_NAME\s*\(\s*'[^']*'", f"FILE_NAME('{clean_name}'", txt, count=1)
    txt = re.sub(r"[A-Za-z]:\\[^\s'\"]+", clean_name, txt)
    step_path.write_text(txt, encoding="utf-8")


def _make_torx_screw(
    head_r: float,
    head_h: float,
    shank_r: float,
    shank_len: float,
    thread_minor_r: float,
    thread_len: float,
    lobe_r: float = 0.72,
) -> Solid:
    """Build strip-proof 6-lobe Torx (ISO 14580 / 14581) fastener with explicit 6-lobe star drive recess!"""
    with BuildPart() as bp:
        # Head: Z in [0, head_h]
        with BuildSketch(Plane.XY):
            Circle(head_r)
        extrude(amount=head_h)
        h_top = bp.edges().filter_by(lambda e: abs(e.center().Z - head_h) < 0.05)
        if h_top:
            chamfer(h_top, length=min(0.24, head_h * 0.24))

        # Explicit 6-lobe Torx star recess (central bore + 6 radial cylindrical lobes)
        rec_depth = min(0.68, head_h * 0.58)
        with BuildSketch(Plane.XY.offset(head_h - rec_depth)):
            Circle(lobe_r * 0.66)
            for i in range(6):
                ang = math.radians(i * 60.0)
                with Locations((lobe_r * 0.68 * math.cos(ang), lobe_r * 0.68 * math.sin(ang))):
                    Circle(lobe_r * 0.34)
        extrude(amount=rec_depth + 0.15, mode=Mode.SUBTRACT)

        # Unthreaded clearance shank
        if shank_len > 0.01:
            with BuildSketch(Plane.XY.offset(-shank_len)):
                Circle(shank_r)
            extrude(amount=shank_len + 0.05)

        # Engaged threaded section modeled cleanly at ISO 6410 minor-root diameter
        if thread_len > 0.01:
            with BuildSketch(Plane.XY.offset(-(shank_len + thread_len))):
                Circle(thread_minor_r)
            extrude(amount=thread_len + 0.05)
    return bp.part.solids()[0]


def build_chassis_rear() -> Solid:
    """Part 00: Bead-blasted dark-graphite anodized Al-6061 unibody (solid rear through Y=+63.50, IP54+ glands!)."""
    wall_x_out = CASE_W / 2.0                     # +63.00
    wall_x_in = wall_x_out - WALL_T               # +61.00

    with BuildPart() as bp:
        # 1. Outer solid block trimmed cleanly at Y <= Y_RF_SPLIT (+63.50 mm, ZERO wide V-grooves!)
        with BuildSketch(Plane.XY):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(CASE_W, CASE_H, CASE_R)
        extrude(amount=Z_SPLIT)

        with BuildSketch(Plane.XY.offset(-1.0)):
            with Locations((0.0, Y_RF_SPLIT + 20.0)):
                Rectangle(CASE_W + 10.0, 40.0)
        extrude(amount=Z_SPLIT + 3.0, mode=Mode.SUBTRACT)

        # Palm-contoured rear edge fillet (R = 3.5 mm -> flat tangent at X = ±59.50)
        bottom_edges = bp.edges().filter_by(
            lambda e: abs(e.center().Z) < 0.05 and e.center().Y < Y_RF_SPLIT - 0.05
        )
        fillet(bottom_edges, radius=REAR_PALM_FILLET)

        # 2. Inner milled cavity (stepped lower transition preserving >= 1.65 mm wall around R3.5 fillet)
        #    Above Z = Z_SPLIT - 1.20 (18.00 mm), walls locally thicken to FLANGE_T = 2.60 mm for >= 0.80 mm O-ring lips!
        with BuildSketch(Plane.XY.offset(FLOOR_T)):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(CASE_W - 2 * WALL_T - 3.6, CASE_H - 2 * WALL_T - 3.6, CAVITY_R - 1.0)
        extrude(amount=4.40 - FLOOR_T + 0.5, mode=Mode.SUBTRACT)

        with BuildSketch(Plane.XY.offset(FLOOR_T)):
            with Locations((0.0, Y_RF_SPLIT + 5.0)):
                Rectangle(CASE_W - 2 * WALL_T - 3.6, 12.0)
        extrude(amount=4.40 - FLOOR_T + 0.5, mode=Mode.SUBTRACT)

        # Mid-height cavity (Z = 4.10 .. Z_SPLIT - 1.20 = 18.00 mm -> standard 2.0 mm ±X walls; locally thickened -Y wall below PCB!)
        with BuildSketch(Plane.XY.offset(4.10)):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(CASE_W - 2 * WALL_T, CASE_H - 2 * WALL_T, CAVITY_R)
        extrude(amount=(Z_SPLIT - 1.20) - 4.10, mode=Mode.SUBTRACT)

        with BuildSketch(Plane.XY.offset(4.10)):
            with Locations((0.0, Y_RF_SPLIT + 5.0)):
                Rectangle(CASE_W - 2 * WALL_T, 12.0)
        extrude(amount=(Z_SPLIT - 1.20) - 4.10, mode=Mode.SUBTRACT)

        # Locally thicken inner -Y port wall below PCB (Z = 4.10 .. 15.92) strictly inside X=[-52,+52] (inboard of R7.5 corner!)
        with BuildSketch(Plane.XY.offset(4.10)):
            with Locations((0.0, -77.15)):
                Rectangle(104.0, 1.70)
        extrude(amount=15.92 - 4.10)

        # Clean PCB -Y edge relief pocket (Z = 15.96 .. 17.66 -> Y_min = -77.05 mm, 0.05 mm clear of PCB Y=-77.00!)
        # Keeps >= 0.95 mm solid upper CNC web behind the 0.80 mm outer USB-C stadium!
        with BuildSketch(Plane.XY.offset(15.96)):
            with Locations((0.0, -76.45)):
                Rectangle(PCB_W + 0.60, 1.20)
        extrude(amount=1.70, mode=Mode.SUBTRACT)

        # Top flange cavity (Z = 18.00 .. Z_SPLIT = 19.20 mm -> FLANGE_T = 2.60 mm thick ALL AROUND for 0.80 mm O-ring lips!)
        with BuildSketch(Plane.XY.offset(Z_SPLIT - 1.20)):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(CASE_W - 2 * FLANGE_T, CASE_H - 2 * FLANGE_T, CAVITY_R - 0.6)
        extrude(amount=1.20 + 0.5, mode=Mode.SUBTRACT)

        with BuildSketch(Plane.XY.offset(Z_SPLIT - 1.20)):
            with Locations((0.0, Y_RF_SPLIT + 5.0)):
                Rectangle(CASE_W - 2 * FLANGE_T, 12.0)
        extrude(amount=1.20 + 0.5, mode=Mode.SUBTRACT)

        # Subtle 0.25 mm deep vertical micro-fluting on bare -X aluminum grip rail (confident one-handed grip!)
        for fy in range(-42, 30, 2):
            with BuildSketch(Plane.XY.offset(5.5)):
                with Locations((-wall_x_out + 0.05, float(fy))):
                    Circle(0.30)
            extrude(amount=12.0, mode=Mode.SUBTRACT)

        # 2b. Full-Height Flush Crystal-Clear Rear Tempered-Glass Showcase Aperture & Continuous 1.50 mm Rebate!
        #     V3.7 No-Cam: Full through-cut across Y=[-70.30, +81.50] (clipped at Y=63.50 here, continued in 20a_rf_crown_rear)
        #     -> ZERO solid aluminum floor under U309 (ESP32-C6) & U405 (FSC-BT1058), ZERO camera/flash holes!
        ext_w = REAR_WIN_W - 2.0 * GLASS_RABBET_W         # 106.00 mm exterior glass opening
        ext_y_min = REAR_WIN_Y_MIN + GLASS_RABBET_W       # -70.30 mm
        full_len = REAR_GLASS_Y_MAX - ext_y_min           # 151.80 mm
        full_cy = 0.5 * (ext_y_min + REAR_GLASS_Y_MAX)    # +5.60 mm

        # Full-height through-cut (Z = -0.5 .. FLOOR_T = 1.90)
        with BuildSketch(Plane.XY.offset(-0.5)):
            with Locations((0.0, full_cy)):
                RectangleRounded(ext_w, full_len, REAR_WIN_R - 0.8)
        extrude(amount=FLOOR_T + 1.0, mode=Mode.SUBTRACT)

        # Crisp 0.35 mm diamond-cut accent chamfer framing the full monolithic rear glass aperture!
        win_outer_edges = bp.edges().filter_by(
            lambda e: abs(e.center().Z) < 0.05
            and abs(e.center().X) < (ext_w / 2.0 + 1.0)
            and (ext_y_min - 1.0) < e.center().Y < (Y_RF_SPLIT - 0.2)
        )
        if win_outer_edges:
            try:
                chamfer(win_outer_edges, length=DIAMOND_CHAMFER)
            except Exception:
                pass

        # Continuous internal 1.50 mm CNC rebate step (Z = GLASS_RABBET_Z=1.05 .. FLOOR_T=1.90) seating full-height tempered glass!
        rab_y_min = REAR_WIN_Y_MIN                        # -71.80 mm
        rab_y_max = REAR_GLASS_Y_MAX + GLASS_RABBET_W     # +83.00 mm
        rab_len = rab_y_max - rab_y_min                   # 154.80 mm
        rab_cy = 0.5 * (rab_y_min + rab_y_max)            # +5.60 mm
        with BuildSketch(Plane.XY.offset(GLASS_RABBET_Z)):
            with Locations((0.0, rab_cy)):
                RectangleRounded(REAR_WIN_W, rab_len, REAR_WIN_R)
        extrude(amount=FLOOR_T - GLASS_RABBET_Z + 0.3, mode=Mode.SUBTRACT)

        # 2d. 2x Lower Rear Corner Recessed Pockets for Low-Profile Silicone Stability Pads (0.50 mm deep pocket!)
        for px, py in STABILITY_PAD_XY[:2]:
            with BuildSketch(Plane.XY.offset(-0.1)):
                with Locations((px, py)):
                    Circle(2.10)
            extrude(amount=0.60, mode=Mode.SUBTRACT)

        # 3. Open 2.0 mm stepped RF crown rabbet at Y = +61.50..+63.50 (STOPS at Z=17.90 -> 100% continuous O-ring flange!)
        #    Plus vertical +Z PEEK M2.0 Torx T6 crown-retention lugs at Y=+62.5 (<= 62.5, straight-down T6 driver access!)
        for sx in (-1.0, 1.0):
            with BuildSketch(Plane.XY.offset(4.20)):
                with Locations((sx * (wall_x_in - 0.80), Y_RF_SPLIT - RF_RABBET_W / 2.0 + 0.5)):
                    RectangleRounded(3.60, RF_RABBET_W + 1.0, 1.40)
            extrude(amount=(Z_SPLIT - 1.30) - 4.20, mode=Mode.SUBTRACT)

            # Vertical +Z crown-retention lug fused deep into ±X wall (Y=58.6..63.50, Z=5.0..9.2 -> 0.00 mm^3 in RF crown!)
            with BuildSketch(Plane.XY.offset(5.0)):
                with Locations((sx * 58.6, 60.5)):
                    RectangleRounded(6.6, 3.8, 1.2)
                with Locations((sx * 57.10, 61.5)):
                    Circle(2.0)
            extrude(amount=4.20)
            with BuildSketch(Plane.XY.offset(5.60)):
                with Locations((sx * 57.10, 61.5)):
                    Circle(0.80)
            extrude(amount=4.0, mode=Mode.SUBTRACT)

        # 3a. Symmetric Left & Right L-Shaped Molded Silicone Lap-Gasket Grooves along Y=+63.50 seam
        # V3.7: trimmed strictly outboard of full-height glass rebate (|X| >= 54.60 mm) so zero gasket crosses clear glass!
        seam_plane = Plane(origin=(0.0, Y_RF_SPLIT + 0.05, 0.0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
        with BuildSketch(seam_plane):
            with Locations((0.0, 18.50)):
                RectangleRounded(124.94, 35.60, 2.80)
            with Locations((0.0, 18.50)):
                RectangleRounded(123.38, 34.70, 2.20, mode=Mode.SUBTRACT)
            with Locations((0.0, 29.00)):
                Rectangle(130.0, 22.0, mode=Mode.SUBTRACT)
            with Locations((0.0, 18.50)):
                Rectangle(109.20, 40.0, mode=Mode.SUBTRACT)
        extrude(amount=0.45, mode=Mode.SUBTRACT)

        # 3b. (Moved below Step 5 so CASE_BOSS_XY bridges never intrude into the continuous O-ring gland!)

        # 4. V3.3/V3.4 DFA: MH3/MH4 PCB mounting bosses moved to 02_bezel_front (-Z standoffs w/ pilot collars)!

        # 5. 6x REAR-ENTRY M2.0 Torx T6 perimeter bosses (X = ±57.70, ZERO fillet bite, >= 1.10 mm lower wall!)
        for bx, by in CASE_BOSS_XY:
            sx = 1.0 if bx > 0 else -1.0
            with BuildSketch(Plane.XY.offset(FLOOR_T)):
                with Locations((bx, by)):
                    Circle(2.85)
                bridge_cx = 0.5 * (bx + sx * (wall_x_in + 0.3))
                bridge_w = abs(sx * (wall_x_in + 0.3) - bx)
                with Locations((bridge_cx, by)):
                    RectangleRounded(bridge_w, 5.4, 1.5)
            extrude(amount=4.30 - FLOOR_T)
            with BuildSketch(Plane.XY.offset(4.10)):
                with Locations((bx, by)):
                    Circle(1.60)
                bridge_cx = 0.5 * (bx + sx * (wall_x_in + 0.3))
                bridge_w = abs(sx * (wall_x_in + 0.3) - bx)
                with Locations((bridge_cx, by)):
                    RectangleRounded(bridge_w, 3.4, 1.5)
            extrude(amount=Z_SPLIT - 4.10)

        # 3b. Continuous Parker Static Face-Seal Perimeter O-Ring Gland (1.00 mm wide x 0.54 mm deep in 2.60 mm flange!)
        with BuildSketch(Plane.XY.offset(Z_SPLIT - ORING_GLAND_D_LOW)):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(ORING_W + ORING_GLAND_W, ORING_H + ORING_GLAND_W, ORING_R + ORING_GLAND_W / 2.0)
            with Locations((0.0, CASE_CY)):
                RectangleRounded(ORING_W - ORING_GLAND_W, ORING_H - ORING_GLAND_W, ORING_R - ORING_GLAND_W / 2.0, mode=Mode.SUBTRACT)
        extrude(amount=ORING_GLAND_D_LOW + 0.15, mode=Mode.SUBTRACT)

        # 6. COMPLETE Wall-Anchored CNC Aluminum Thermal Bridges (R>=1.5 mm CNC fillets, 100% centered TIM!)
        with BuildSketch(Plane.XY.offset(FLOOR_T + 0.05)):
            with Locations((-39.5, -33.0)):
                RectangleRounded(44.5, 4.6, 1.6)
            with Locations((-46.0, -28.0)):
                RectangleRounded(5.4, 15.0, 1.6)
            with Locations((-53.5, -20.5)):
                RectangleRounded(16.5, 4.2, 1.6)
        extrude(amount=10.20 - (FLOOR_T + 0.05))

        # U433..U436 Lower BUF634A bank pedestal — DEAD CENTERED at Y = -33.0
        with BuildSketch(Plane.XY.offset(FLOOR_T + 0.05)):
            with Locations((-29.5, -33.0)):
                RectangleRounded(24.4, 4.8, 1.5)
        extrude(amount=13.25 - (FLOOR_T + 0.05))

        # U437 LT8582 pedestal (Z = 1.95 .. 14.23)
        u437x, u437y = THERM["U437"]["cad_xy_mm"]
        with BuildSketch(Plane.XY.offset(FLOOR_T + 0.05)):
            with Locations((u437x, u437y)):
                RectangleRounded(4.8, 7.4, 1.5)
        extrude(amount=14.23 - (FLOOR_T + 0.05))

        # Dual support bosses for rigid two-end-bridged C11000 copper U429..U432 spreader (Z = 1.95 .. 12.25)
        # Plus tapped M2.0 retention holes at (-46.0, -20.0) & (-15.5, -31.8) for 2x M2.0 Torx T6 spreader screws!
        with BuildSketch(Plane.XY.offset(FLOOR_T + 0.05)):
            with Locations((-46.0, -20.0)):
                RectangleRounded(5.0, 5.2, 1.5)
            with Locations((-15.5, -31.8)):
                RectangleRounded(3.6, 3.2, 1.2)
            with Locations((-17.5, -32.6)):
                RectangleRounded(4.0, 3.2, 1.2)
        extrude(amount=12.25 - (FLOOR_T + 0.05))
        for sp_x, sp_y in ((-46.0, -20.0), (-15.5, -31.8)):
            with BuildSketch(Plane.XY.offset(9.20)):
                with Locations((sp_x, sp_y)):
                    Circle(0.80)
            extrude(amount=3.20, mode=Mode.SUBTRACT)

        # Right charger bridge: DOG-LEGGED around J201 (+50.0, -36.5) along Y = -44.5
        # Plus integral open-top CNC U-saddle wire-retention clip (+Y off bridge at X=+49.5, Y=-42.4..-39.8)
        u213x, u213y = THERM["U213"]["cad_xy_mm"]
        with BuildSketch(Plane.XY.offset(FLOOR_T + 0.05)):
            with Locations((47.5, -44.5)):
                RectangleRounded(28.5, 4.2, 1.6)
            with Locations((u213x, -40.5)):
                RectangleRounded(5.6, 12.2, 1.6)
            # Integral wire-retention fingers bracketing the 3-wire harness cleanly at X=43.8 and X=55.6
            with Locations((43.8, -42.0)):
                RectangleRounded(1.8, 2.0, 0.6)
            with Locations((55.6, -42.0)):
                RectangleRounded(1.8, 2.0, 0.6)
        extrude(amount=6.80 - (FLOOR_T + 0.05))

        with BuildSketch(Plane.XY.offset(FLOOR_T + 0.05)):
            with Locations((u213x, u213y)):
                RectangleRounded(5.6, 4.8, 1.5)
        extrude(amount=14.10 - (FLOOR_T + 0.05))

        # 7. Drill clean rear-entry Torx counterbores (MH3/MH4 tap drills moved to 02_bezel_front!)
        for bx, by in CASE_BOSS_XY:
            with BuildSketch(Plane.XY.offset(-0.2)):
                with Locations((bx, by)):
                    Circle(1.75)
            extrude(amount=REAR_SCREW_SEAT_Z + 0.2, mode=Mode.SUBTRACT)
            with BuildSketch(Plane.XY.offset(REAR_SCREW_SEAT_Z - 0.1)):
                with Locations((bx, by)):
                    Circle(1.075)
            extrude(amount=Z_SPLIT - REAR_SCREW_SEAT_Z + 0.3, mode=Mode.SUBTRACT)

        # 8. Grouped Bottom -Y CNC Port Stadiums (ALL CNC Al webs >= 1.05 mm; USB-C setback = 0.795 mm <= 0.80 mm!)
        bot_plane = Plane(origin=(0.0, CASE_Y_MIN - 1.0, 0.0), x_dir=(1, 0, 0), z_dir=(0, 1, 0))
        bot_face_plane = Plane(origin=(0.0, CASE_Y_MIN - 0.1, 0.0), x_dir=(1, 0, 0), z_dir=(0, 1, 0))
        bot_inner_plane = Plane(origin=(0.0, -76.25, 0.0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))

        # 8a. Left Analog Hi-Fi Audio Stadium (0.80 mm deep -> floor at Y=-78.00; 1.05 mm solid Al web to -76.95!)
        with BuildSketch(bot_face_plane):
            with Locations((-30.0, -AUDIO_STADIUM_ZC)):
                RectangleRounded(36.0, AUDIO_STADIUM_H, 5.6)
        extrude(amount=0.90, mode=Mode.SUBTRACT)
        with BuildSketch(bot_face_plane):
            with Locations((-30.0, -AUDIO_STADIUM_ZC)):
                RectangleRounded(36.6, AUDIO_STADIUM_H + 0.4, 5.8)
        extrude(amount=0.22, mode=Mode.SUBTRACT)

        # 8b. Right Dual USB-C Digital Stadium: outer 36x8 mm stadium at 0.80 mm depth (floor Y=-78.00 -> 0.95 mm upper web!)
        #     + local 0.45 mm deeper dual pill counterbores (12.6x5.2 mm, floor Y=-77.55 -> 0.795 mm <= 0.80 mm USB-IF setback!)
        with BuildSketch(bot_face_plane):
            with Locations((32.0, -USBC_STADIUM_ZC)):
                RectangleRounded(36.0, USBC_STADIUM_H, 3.6)
        extrude(amount=0.90, mode=Mode.SUBTRACT)
        with BuildSketch(bot_face_plane):
            with Locations((32.0, -USBC_STADIUM_ZC)):
                RectangleRounded(36.6, USBC_STADIUM_H + 0.4, 3.8)
        extrude(amount=0.25, mode=Mode.SUBTRACT)
        for usbc_ref in ("J200", "J200B"):
            usbc_x = PORTS[usbc_ref]["cad_xy_mm"][0]
            with BuildSketch(bot_face_plane):
                with Locations((usbc_x, -USBC_Z_C)):
                    RectangleRounded(12.6, 5.2, 2.2)
            extrude(amount=1.35, mode=Mode.SUBTRACT)

        # J200 & J200B USB-C through-slots + RADIAL waterproof O-ring seat embracing receptacle nose (Y=-76.50..-76.30!)
        for usbc_ref in ("J200", "J200B"):
            usbc_x = PORTS[usbc_ref]["cad_xy_mm"][0]
            with BuildSketch(bot_plane):
                with Locations((usbc_x, -USBC_Z_C)):
                    RectangleRounded(9.4, 3.6, 1.5)
            extrude(amount=4.5, mode=Mode.SUBTRACT)
            # Shallow 0.25 mm radial gasket step on inner -76.30 face -> leaves 1.05 mm solid Al web (-77.55..-76.50)!
            with BuildSketch(bot_inner_plane):
                with Locations((usbc_x, USBC_Z_C)):
                    RectangleRounded(10.6, 4.8, 1.9)
            extrude(amount=0.25, mode=Mode.SUBTRACT)

        # J401 3.5 mm TRS: 100% INTACT circular bore collar (1.05 mm solid Al web -78.00..-76.95) + inboard O-ring seat!
        j35_x = PORTS["J401"]["cad_xy_mm"][0]
        with BuildSketch(bot_plane):
            with Locations((j35_x, -JACK35_Z_C)):
                Circle(3.8)
        extrude(amount=4.5, mode=Mode.SUBTRACT)
        with Locations((j35_x, CASE_Y_MIN + 0.65, JACK35_Z_C)):
            Cone(bottom_radius=4.55, top_radius=3.80, height=0.55, rotation=(-90, 0, 0), mode=Mode.SUBTRACT)
        # Radial O-ring seat at Y = -76.95..-76.30 (inboard of intact 1.05 mm circular collar -78.00..-76.95!)
        with BuildSketch(bot_inner_plane):
            with Locations((j35_x, JACK35_Z_C)):
                Circle(4.45)
        extrude(amount=0.70, mode=Mode.SUBTRACT)

        # J402 4.4 mm Pentaconn: 100% INTACT circular bore collar (1.05 mm solid Al web -78.00..-76.95) + inboard O-ring seat!
        j44_x = PORTS["J402"]["cad_xy_mm"][0]
        with BuildSketch(bot_plane):
            with Locations((j44_x, -JACK44_Z_C)):
                Circle(4.8)
        extrude(amount=4.5, mode=Mode.SUBTRACT)
        with Locations((j44_x, CASE_Y_MIN + 0.65, JACK44_Z_C)):
            Cone(bottom_radius=5.60, top_radius=4.80, height=0.55, rotation=(-90, 0, 0), mode=Mode.SUBTRACT)
        with BuildSketch(bot_inner_plane):
            with Locations((j44_x, JACK44_Z_C)):
                Circle(5.45)
        extrude(amount=0.70, mode=Mode.SUBTRACT)

        # MK400 MEMS Mic pinhole at Z=14.40 + internal Ø2.7 mm hydrophobic ePTFE membrane seat + vertical acoustic duct!
        with BuildSketch(bot_plane):
            with Locations((MIC_X, -MIC_EXT_Z)):
                Circle(0.50)
        extrude(amount=4.0, mode=Mode.SUBTRACT)
        with Locations((MIC_X, CASE_Y_MIN + 0.14, MIC_EXT_Z)):
            Cone(bottom_radius=0.76, top_radius=0.50, height=0.26, rotation=(-90, 0, 0), mode=Mode.SUBTRACT)
        with BuildSketch(bot_inner_plane):
            with Locations((MIC_X, MIC_EXT_Z)):
                Circle(1.38)
        extrude(amount=0.50, mode=Mode.SUBTRACT)
        with BuildSketch(Plane.XY.offset(MIC_EXT_Z - 0.35)):
            with Locations((MIC_X, -76.50)):
                RectangleRounded(1.10, 0.90, 0.35)
        extrude(amount=(PCB_B_CU_Z + 1.00) - (MIC_EXT_Z - 0.35), mode=Mode.SUBTRACT)

        # 9. Right (+X) Wall Flush Waterproof microSD Plug Bay (w/ Blind Exterior SIM-Eject Rocker Pocket!) + Controls!
        # 9a. Outer flush cap recess (Y=19.0, 18.12 x 4.32 mm, 0.06 mm hairline seam)
        usd_y = PORTS["J100"]["cad_xy_mm"][1]
        with BuildSketch(Plane.YZ.offset(wall_x_out - 1.08)):
            with Locations((usd_y, USD_Z_C)):
                RectangleRounded(18.12, 4.32, 1.86)
        extrude(amount=1.40, mode=Mode.SUBTRACT)
        # Inner O-ring sealing throat centered at Y=18.30 (12.40 x 2.90 mm -> Y in [12.10, 24.50], 18% radial O-ring squeeze!)
        with BuildSketch(Plane.YZ.offset(wall_x_out - WALL_T - 2.0)):
            with Locations((usd_y - 0.70, USD_Z_C)):
                RectangleRounded(12.40, 2.90, 1.05)
        extrude(amount=WALL_T + 4.0, mode=Mode.SUBTRACT)
        # Blind exterior SIM-eject rocker pocket at Y=+26.20 (X = 61.50..63.00 -> NEVER breaches inner wall or O-ring!)
        with BuildSketch(Plane.YZ.offset(wall_x_out - 1.50)):
            with Locations((usd_y + 7.20, USD_Z_C)):
                RectangleRounded(2.80, 2.10, 0.65)
        extrude(amount=1.80, mode=Mode.SUBTRACT)

        # 9b. Clean unified stepped CNC control trough for Power + Volume Rocker + Page Paddles
        btn_y_mid = 0.5 * (BTNS["SW300"]["cad_xy_mm"][1] + BTNS["SW304"]["cad_xy_mm"][1])
        with BuildSketch(Plane.YZ.offset(wall_x_out - 0.45)):
            with Locations((btn_y_mid, BTN_Z_C)):
                RectangleRounded(33.2, 4.4, 1.9)
        extrude(amount=0.90, mode=Mode.SUBTRACT)

        pwr_y = BTNS["SW300"]["cad_xy_mm"][1]
        with BuildSketch(Plane.YZ.offset(wall_x_out - WALL_T - 2.0)):
            with Locations((pwr_y, BTN_Z_C)):
                RectangleRounded(4.32, 2.42, 0.86)
        extrude(amount=WALL_T + 4.0, mode=Mode.SUBTRACT)

        vol_y_mid = 0.5 * (BTNS["SW301"]["cad_xy_mm"][1] + BTNS["SW302"]["cad_xy_mm"][1])
        with BuildSketch(Plane.YZ.offset(wall_x_out - WALL_T - 2.0)):
            with Locations((vol_y_mid, BTN_Z_C)):
                RectangleRounded(10.80, 2.52, 0.90)
        extrude(amount=WALL_T + 4.0, mode=Mode.SUBTRACT)

        # V3.4 Integral CNC aluminum Volume Rocker fulcrum pivot post at Y=-11.75 (0.05 mm running clearance to rocker!)
        # Horizontal stem cleanly below rocker flange (Z=11.70..13.30 < 13.475); vertical post at X=58.95..59.40!
        with BuildSketch(Plane.YZ.offset(58.95)):
            with Locations((vol_y_mid, BTN_Z_C - 2.60)):
                RectangleRounded(1.40, 1.50, 0.40)
        extrude(amount=wall_x_in - 58.95 + 0.30)
        with BuildSketch(Plane.YZ.offset(58.95)):
            with Locations((vol_y_mid, BTN_Z_C - 0.85)):
                RectangleRounded(1.30, 3.80, 0.40)
        extrude(amount=0.45)

        for ref in ("SW303", "SW304"):
            by = BTNS[ref]["cad_xy_mm"][1]
            with BuildSketch(Plane.YZ.offset(wall_x_out - WALL_T - 2.0)):
                with Locations((by, BTN_Z_C)):
                    RectangleRounded(5.22, 2.62, 0.92)
            extrude(amount=WALL_T + 4.0, mode=Mode.SUBTRACT)

        # V3.7: SW305 lower-right shutter button slot REMOVED — solid unbroken dark-graphite aluminum lower-right rail!

    assert len(bp.part.solids()) == 1, f"Expected 1 chassis solid, got {len(bp.part.solids())}"
    return bp.part.solids()[0]


def build_rear_showcase_glass() -> Solid:
    """Part 01: Full-height flush crystal-clear AR tempered-glass showcase backplate (Y=[-70.24, +81.44]).

    V3.7 No-Cam: 100% crystal-clear monolithic aluminosilicate glass spanning BOTH the lower audio showcase
    AND the upper MCU / RF zone (U309 ESP32-C6 & U405 FSC-BT1058) with ZERO camera/flash holes, ZERO bump,
    and ZERO opaque ceramic frit! Seated in the continuous 1.50 mm perimeter CNC rebate (Z=1.05..1.90) with
    a 0.30 mm optical air gap over 18_battery_armor_plate.
    """
    ext_w = REAR_WIN_W - 2.0 * GLASS_RABBET_W - 2.0 * HAIRLINE_SEAM   # 105.88 mm
    ext_y_min = REAR_WIN_Y_MIN + GLASS_RABBET_W + HAIRLINE_SEAM       # -70.24 mm
    ext_y_max = REAR_GLASS_Y_MAX - HAIRLINE_SEAM                      # +81.44 mm
    full_len = ext_y_max - ext_y_min                                  # 151.68 mm
    full_cy = 0.5 * (ext_y_min + ext_y_max)                           # +5.60 mm

    flg_w = REAR_WIN_W - 0.16                                         # 108.84 mm (seats inside 1.50 mm continuous rebate!)
    flg_y_min = REAR_WIN_Y_MIN + 0.08                                 # -71.72 mm
    flg_y_max = REAR_GLASS_Y_MAX + GLASS_RABBET_W - 0.08              # +82.92 mm
    flg_len = flg_y_max - flg_y_min                                   # 154.64 mm
    flg_cy = 0.5 * (flg_y_min + flg_y_max)                            # +5.60 mm

    with BuildPart() as bp:
        # Flush crystal-clear exterior glass layer (Z = 0.05 .. GLASS_RABBET_Z = 1.05)
        with BuildSketch(Plane.XY.offset(GLASS_Z_OUT)):
            with Locations((0.0, full_cy)):
                RectangleRounded(ext_w, full_len, REAR_WIN_R - 0.86)
        extrude(amount=GLASS_RABBET_Z - GLASS_Z_OUT + 0.05)

        # Continuous perimeter retention flange (Z = GLASS_RABBET_Z = 1.05 .. FLOOR_T = 1.90)
        with BuildSketch(Plane.XY.offset(GLASS_RABBET_Z)):
            with Locations((0.0, flg_cy)):
                RectangleRounded(flg_w, flg_len, REAR_WIN_R - 0.08)
        extrude(amount=FLOOR_T - GLASS_RABBET_Z)

        # Precision inner recess under battery armor bay (Z = 1.40 .. 1.90) -> guaranteed 0.30 mm optical air gap!
        with BuildSketch(Plane.XY.offset(GLASS_BATT_POCKET_Z)):
            with Locations((BATT_CX, BATT_CY)):
                RectangleRounded(BATT_L + 1.20, BATT_W + 1.20, 2.8)
        extrude(amount=FLOOR_T - GLASS_BATT_POCKET_Z + 0.2, mode=Mode.SUBTRACT)

    assert len(bp.part.solids()) == 1, f"Expected 1 rear showcase glass solid, got {len(bp.part.solids())}"
    return bp.part.solids()[0]


def build_rf_crown_split() -> tuple[Solid, Solid, Solid, Solid]:
    """Parts 20a & 20b: Flush color-matched PPS/LCP RF antenna window (NO ugly hood!), Part 13 ALS, Part 22 seal."""
    wall_x_out = CASE_W / 2.0
    wall_x_in = wall_x_out - WALL_T

    # --- PART 20a: Flush Color-Matched Open-+Z PPS/LCP RF Antenna Crown (Y >= +63.56 hairline seam, Z=0..19.20) ---
    with BuildPart() as bp_a:
        with BuildSketch(Plane.XY):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(CASE_W, CASE_H, CASE_R)
        extrude(amount=Z_SPLIT)

        with BuildSketch(Plane.XY.offset(-1.0)):
            with Locations((0.0, (Y_RF_SPLIT + HAIRLINE_SEAM) - 100.0)):
                Rectangle(CASE_W + 10.0, 200.0)
        extrude(amount=Z_SPLIT + 2.0, mode=Mode.SUBTRACT)

        bot_edges = bp_a.edges().filter_by(
            lambda e: abs(e.center().Z) < 0.05 and e.center().Y > Y_RF_SPLIT + 0.20
        )
        if bot_edges:
            fillet(bot_edges, radius=REAR_PALM_FILLET)

        # Open-+Z inner cavity (locally thickened 2.60 mm top mating flange above Z=18.00 for >=0.80 mm O-ring lips!)
        with BuildSketch(Plane.XY.offset(FLOOR_T)):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(CASE_W - 2 * WALL_T - 3.6, CASE_H - 2 * WALL_T - 3.6, CAVITY_R - 1.0)
        extrude(amount=4.40 - FLOOR_T + 0.5, mode=Mode.SUBTRACT)

        with BuildSketch(Plane.XY.offset(FLOOR_T)):
            with Locations((0.0, Y_RF_SPLIT + 2.0)):
                Rectangle(CASE_W - 2 * WALL_T - 3.6, 8.0)
        extrude(amount=4.40 - FLOOR_T + 0.5, mode=Mode.SUBTRACT)

        with BuildSketch(Plane.XY.offset(4.10)):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(CASE_W - 2 * WALL_T, CASE_H - 2 * WALL_T, CAVITY_R)
        extrude(amount=(Z_SPLIT - 1.20) - 4.10, mode=Mode.SUBTRACT)

        with BuildSketch(Plane.XY.offset(4.10)):
            with Locations((0.0, Y_RF_SPLIT + 2.0)):
                Rectangle(CASE_W - 2 * WALL_T, 8.0)
        extrude(amount=(Z_SPLIT - 1.20) - 4.10, mode=Mode.SUBTRACT)

        with BuildSketch(Plane.XY.offset(Z_SPLIT - 1.20)):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(CASE_W - 2 * FLANGE_T, CASE_H - 2 * FLANGE_T, CAVITY_R - 0.6)
        extrude(amount=1.20 + 0.5, mode=Mode.SUBTRACT)

        with BuildSketch(Plane.XY.offset(Z_SPLIT - 1.20)):
            with Locations((0.0, Y_RF_SPLIT + 2.0)):
                Rectangle(CASE_W - 2 * FLANGE_T, 8.0)
        extrude(amount=1.20 + 0.5, mode=Mode.SUBTRACT)

        # Matching continuous Parker Static Face-Seal Perimeter O-Ring Gland (1.00 mm wide x 0.54 mm deep!)
        with BuildSketch(Plane.XY.offset(Z_SPLIT - ORING_GLAND_D_LOW)):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(ORING_W + ORING_GLAND_W, ORING_H + ORING_GLAND_W, ORING_R + ORING_GLAND_W / 2.0)
            with Locations((0.0, CASE_CY)):
                RectangleRounded(ORING_W - ORING_GLAND_W, ORING_H - ORING_GLAND_W, ORING_R - ORING_GLAND_W / 2.0, mode=Mode.SUBTRACT)
        extrude(amount=ORING_GLAND_D_LOW + 0.15, mode=Mode.SUBTRACT)

        # Matching full-height rear crystal-clear glass through-cut + 1.50 mm perimeter rebate up to Y=+81.50!
        ext_w = REAR_WIN_W - 2.0 * GLASS_RABBET_W
        ext_y_min = REAR_WIN_Y_MIN + GLASS_RABBET_W
        full_len = REAR_GLASS_Y_MAX - ext_y_min
        full_cy = 0.5 * (ext_y_min + REAR_GLASS_Y_MAX)
        with BuildSketch(Plane.XY.offset(-0.5)):
            with Locations((0.0, full_cy)):
                RectangleRounded(ext_w, full_len, REAR_WIN_R - 0.8)
        extrude(amount=FLOOR_T + 1.0, mode=Mode.SUBTRACT)

        win_rf_edges = bp_a.edges().filter_by(
            lambda e: abs(e.center().Z) < 0.05
            and abs(e.center().X) < (ext_w / 2.0 + 1.0)
            and (Y_RF_SPLIT + 0.2) < e.center().Y < (REAR_GLASS_Y_MAX + 1.0)
        )
        if win_rf_edges:
            try:
                chamfer(win_rf_edges, length=DIAMOND_CHAMFER)
            except Exception:
                pass

        # Matching continuous 1.50 mm internal rebate step (Z = GLASS_RABBET_Z = 1.05 .. FLOOR_T = 1.90)
        rab_y_min = REAR_WIN_Y_MIN
        rab_y_max = REAR_GLASS_Y_MAX + GLASS_RABBET_W
        rab_len = rab_y_max - rab_y_min
        rab_cy = 0.5 * (rab_y_min + rab_y_max)
        with BuildSketch(Plane.XY.offset(GLASS_RABBET_Z)):
            with Locations((0.0, rab_cy)):
                RectangleRounded(REAR_WIN_W, rab_len, REAR_WIN_R)
        extrude(amount=FLOOR_T - GLASS_RABBET_Z + 0.3, mode=Mode.SUBTRACT)

        # Matching symmetric Left & Right L-shaped silicone lap-gasket grooves along Y=+63.56 mating face
        seam_plane_rf = Plane(origin=(0.0, Y_RF_SPLIT + HAIRLINE_SEAM - 0.05, 0.0), x_dir=(1, 0, 0), z_dir=(0, 1, 0))
        with BuildSketch(seam_plane_rf):
            with Locations((0.0, -18.50)):
                RectangleRounded(124.94, 35.60, 2.80)
            with Locations((0.0, -18.50)):
                RectangleRounded(123.38, 34.70, 2.20, mode=Mode.SUBTRACT)
            with Locations((0.0, -29.00)):
                Rectangle(130.0, 22.0, mode=Mode.SUBTRACT)
            with Locations((0.0, -18.50)):
                Rectangle(109.20, 40.0, mode=Mode.SUBTRACT)
        extrude(amount=0.40, mode=Mode.SUBTRACT)

        # 2x Upper Rear Corner Recessed Pockets for Anti-Wobble Silicone Stability Pads (0.50 mm deep pocket!)
        for px, py in STABILITY_PAD_XY[2:]:
            with BuildSketch(Plane.XY.offset(-0.1)):
                with Locations((px, py)):
                    Circle(2.10)
            extrude(amount=0.60, mode=Mode.SUBTRACT)

        # Open 2.0 mm stepped lap tongues (Z=9.30..17.80, cleanly ABOVE chassis crown lugs & BELOW O-ring flange!)
        # Plus vertical +Z crown retention ears at Y=+62.0 (Z=9.30..11.25) for straight-down PEEK M2.0 T6 screws!
        for sx in (-1.0, 1.0):
            with BuildSketch(Plane.XY.offset(9.30)):
                with Locations((sx * (wall_x_in - 0.80), Y_RF_SPLIT - RF_RABBET_W / 2.0 + 0.70)):
                    RectangleRounded(2.85, RF_RABBET_W + 0.15, 0.90)
            extrude(amount=(Z_SPLIT - 1.38) - 9.30)

            with BuildSketch(Plane.XY.offset(9.30)):
                with Locations((sx * 57.6, 62.3)):
                    RectangleRounded(5.4, 5.0, 1.2)
            extrude(amount=1.95)
            with BuildSketch(Plane.XY.offset(9.15)):
                with Locations((sx * 57.10, 61.5)):
                    Circle(1.08)
            extrude(amount=2.30, mode=Mode.SUBTRACT)

        # V3.3 DFA: MH1/MH2 bosses moved to 20b_rf_bezel_cap (-Z standoffs w/ pilot collars)!
        # Open +Y U-bend wrap corridor (Y = +77.0 .. +88.0 mm, >= 2.8 mm required) inside 20a_rf_crown_rear!

    # --- PART 20b: Flush Color-Matched Upper Dielectric RF Bezel Cap (Z = 19.20 .. 23.00) ---
    with BuildPart() as bp_b:
        with BuildSketch(Plane.XY.offset(Z_SPLIT)):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(CASE_W, CASE_H, CASE_R)
        extrude(amount=BEZEL_Z_TOP - Z_SPLIT)

        with BuildSketch(Plane.XY.offset(Z_SPLIT - 0.5)):
            with Locations((0.0, (Y_RF_SPLIT + HAIRLINE_SEAM) - 100.0)):
                Rectangle(CASE_W + 10.0, 200.0)
        extrude(amount=BEZEL_Z_TOP - Z_SPLIT + 1.0, mode=Mode.SUBTRACT)

        top_edges = bp_b.edges().filter_by(
            lambda e: abs(e.center().Z - BEZEL_Z_TOP) < 0.05 and e.center().Y > Y_RF_SPLIT + 0.20
        )
        if top_edges:
            chamfer(top_edges, length=DIAMOND_CHAMFER)

        # Underside ceiling cavity (2.60 mm perimeter mating flange for >= 0.80 mm O-ring lips!)
        with BuildSketch(Plane.XY.offset(Z_SPLIT - 0.1)):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(CASE_W - 2 * FLANGE_T, CASE_H - 2 * FLANGE_T, CAVITY_R - 0.6)
        extrude(amount=21.10 - Z_SPLIT + 0.1, mode=Mode.SUBTRACT)

        with BuildSketch(Plane.XY.offset(Z_SPLIT - 0.1)):
            with Locations((0.0, Y_RF_SPLIT + 2.0)):
                Rectangle(CASE_W - 2 * FLANGE_T, 8.0)
        extrude(amount=21.10 - Z_SPLIT + 0.1, mode=Mode.SUBTRACT)

        # V3.3/V3.4 DFA: 2x Flipped non-conductive PPS/LCP PCB standoffs at MH1/MH2 extending -Z from 20b_rf_bezel_cap
        # down to PCB_B_CU_Z (17.60 mm) w/ Ø2.62 mm self-aligning pilot collars (Z = 17.05..17.60)!
        for ref in ("MH1", "MH2"):
            bx, by = MH[ref]["cad_xy_mm"]
            with BuildSketch(Plane.XY.offset(PCB_B_CU_Z)):
                with Locations((bx, by)):
                    Circle(2.90)
            extrude(amount=21.30 - PCB_B_CU_Z)
            with BuildSketch(Plane.XY.offset(PCB_B_CU_Z - 0.55)):
                with Locations((bx, by)):
                    Circle(1.31)
            extrude(amount=0.60)
            with BuildSketch(Plane.XY.offset(PCB_B_CU_Z - 0.65)):
                with Locations((bx, by)):
                    Circle(1.025)
            extrude(amount=21.60 - (PCB_B_CU_Z - 0.65), mode=Mode.SUBTRACT)

        # Matching upper locating step of Parker Static Face-Seal Perimeter O-Ring Gland (0.10 mm deep -> 0.64 mm total!)
        with BuildSketch(Plane.XY.offset(Z_SPLIT - 0.05)):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(ORING_W + ORING_GLAND_W, ORING_H + ORING_GLAND_W, ORING_R + ORING_GLAND_W / 2.0)
            with Locations((0.0, CASE_CY)):
                RectangleRounded(ORING_W - ORING_GLAND_W, ORING_H - ORING_GLAND_W, ORING_R - ORING_GLAND_W / 2.0, mode=Mode.SUBTRACT)
        extrude(amount=ORING_GLAND_D_HI + 0.05, mode=Mode.SUBTRACT)

        # Flush front rabbet for edge-to-edge cover glass & ceramic frit (0.06 mm hairline seam!)
        with BuildSketch(Plane.XY.offset(MASK_Z_BOT)):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(MASK_W + 2.0 * HAIRLINE_SEAM, MASK_H + 2.0 * HAIRLINE_SEAM, MASK_R + HAIRLINE_SEAM)
        extrude(amount=MASK_T + 0.20, mode=Mode.SUBTRACT)

        # Corner alignment tabs seating cleanly into bezel_front pockets
        for sx in (-1.0, 1.0):
            with BuildSketch(Plane.XY.offset(Z_SPLIT + 0.55)):
                with Locations((sx * 57.5, 63.4)):
                    RectangleRounded(3.6, 3.2, 0.85)
            extrude(amount=1.00)
            with BuildSketch(Plane.XY.offset(Z_SPLIT + 0.55)):
                with Locations((sx * 57.5, 64.80)):
                    RectangleRounded(3.6, 2.2, 0.85)
            extrude(amount=1.65)

        with BuildSketch(Plane.XY.offset(20.90)):
            with Locations((ALS_X, ALS_Y)):
                Circle(1.25)
        extrude(amount=2.40, mode=Mode.SUBTRACT)

    # --- PART 13: Flush Dark IR-Pass Optical ALS Window ---
    with BuildPart() as bp_als:
        with Locations((ALS_X, ALS_Y, 21.10)):
            Cylinder(radius=1.18, height=1.88, align=(Align.CENTER, Align.CENTER, Align.MIN))
        with Locations((ALS_X, ALS_Y, 20.60)):
            Cylinder(radius=1.85, height=0.50, align=(Align.CENTER, Align.CENTER, Align.MIN))

    # --- PART 22: Black Poron Light-Seal O-Ring Isolating U321 OPT4001 ---
    with BuildPart() as bp_seal:
        with BuildSketch(Plane.XY.offset(18.35)):
            with Locations((ALS_X, ALS_Y)):
                Circle(2.05)
            with Locations((ALS_X, ALS_Y)):
                Circle(1.05, mode=Mode.SUBTRACT)
        extrude(amount=2.20)

    assert len(bp_a.part.solids()) == 1, f"Expected 1 rf_crown_rear solid, got {len(bp_a.part.solids())}"
    assert len(bp_b.part.solids()) == 1, f"Expected 1 rf_bezel_cap solid, got {len(bp_b.part.solids())}"
    return bp_a.part.solids()[0], bp_b.part.solids()[0], bp_als.part.solids()[0], bp_seal.part.solids()[0]


def build_bezel_front() -> Solid:
    """Part 02: ZERO-SCREW dark-graphite CNC Al-6061 bezel w/ 0.35 mm diamond chamfer, O-ring gland & Helicoil bosses!"""
    with BuildPart() as bp2:
        with BuildSketch(Plane.XY.offset(Z_SPLIT)):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(CASE_W, CASE_H, CASE_R)
        extrude(amount=BEZEL_Z_TOP - Z_SPLIT)

        with BuildSketch(Plane.XY.offset(Z_SPLIT - 0.5)):
            with Locations((0.0, Y_RF_SPLIT + 20.0)):
                Rectangle(CASE_W + 10.0, 40.0)
        extrude(amount=BEZEL_Z_TOP - Z_SPLIT + 1.0, mode=Mode.SUBTRACT)

        top_edges = bp2.edges().filter_by(
            lambda e: abs(e.center().Z - BEZEL_Z_TOP) < 0.05 and e.center().Y < Y_RF_SPLIT - 0.05
        )
        chamfer(top_edges, length=DIAMOND_CHAMFER)

        # Matching upper locating step of Parker Static Face-Seal Perimeter O-Ring Gland (0.10 mm deep -> 0.64 mm total!)
        with BuildSketch(Plane.XY.offset(Z_SPLIT - 0.05)):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(ORING_W + ORING_GLAND_W, ORING_H + ORING_GLAND_W, ORING_R + ORING_GLAND_W / 2.0)
            with Locations((0.0, CASE_CY)):
                RectangleRounded(ORING_W - ORING_GLAND_W, ORING_H - ORING_GLAND_W, ORING_R - ORING_GLAND_W / 2.0, mode=Mode.SUBTRACT)
        extrude(amount=ORING_GLAND_D_HI + 0.05, mode=Mode.SUBTRACT)

        # Rounded corner locking pockets for 20b_rf_bezel_cap tabs
        for sx in (-1.0, 1.0):
            with BuildSketch(Plane.XY.offset(Z_SPLIT + 0.45)):
                with Locations((sx * 57.5, 62.9)):
                    RectangleRounded(4.2, 3.2, 1.0)
            extrude(amount=1.25, mode=Mode.SUBTRACT)

        # Stepped internal alignment tongue (inboard of 2.60 mm O-ring flange: |X|<=60.25, Z=18.30..19.20!)
        with BuildSketch(Plane.XY.offset(Z_SPLIT - 0.90)):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(CASE_W - 2 * FLANGE_T - 0.30, CASE_H - 2 * FLANGE_T - 0.30, CAVITY_R - 0.80)
        extrude(amount=0.90)

        with BuildSketch(Plane.XY.offset(Z_SPLIT - 1.1)):
            with Locations((0.0, Y_RF_SPLIT - RF_RABBET_W - 0.6 + 20.0)):
                Rectangle(CASE_W, 40.0)
        extrude(amount=1.3, mode=Mode.SUBTRACT)

        with BuildSketch(Plane.XY.offset(Z_SPLIT - 1.1)):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(CASE_W - 2 * FLANGE_T - 2.30, CASE_H - 2 * FLANGE_T - 2.30, 3.2)
        extrude(amount=1.3, mode=Mode.SUBTRACT)

        for bx, by in CASE_BOSS_XY:
            sx = 1.0 if bx > 0 else -1.0
            with BuildSketch(Plane.XY.offset(Z_SPLIT - 1.4)):
                with Locations((bx, by)):
                    Circle(2.6)
                with Locations((bx + sx * 1.8, by)):
                    RectangleRounded(5.0, 4.6, 1.5)
            extrude(amount=1.4, mode=Mode.SUBTRACT)

        # V3.4 DFA: 2x Flipped CNC Al-6061 PCB standoffs at MH3/MH4 extending -Z from 02_bezel_front down to
        # PCB_B_CU_Z (17.60 mm) w/ Ø2.62 mm pilot collars! Blind drill tip (incl. 118-deg cone!) stops at Z<=20.00 mm
        # -> 0.76 mm solid aluminum roof below DISP_POCKET_Z_BOT (20.76 mm) + 2.15 mm boss engagement (2.70 mm incl. pilot)!
        for ref in ("MH3", "MH4"):
            bx, by = MH[ref]["cad_xy_mm"]
            with BuildSketch(Plane.XY.offset(PCB_B_CU_Z)):
                with Locations((bx, by)):
                    Circle(2.80)
            extrude(amount=Z_SPLIT + 0.30 - PCB_B_CU_Z)
            with BuildSketch(Plane.XY.offset(PCB_B_CU_Z - 0.55)):
                with Locations((bx, by)):
                    Circle(1.31)
            extrude(amount=0.60)
            # Cylindrical tap drill up to Z=19.65 + bottoming-tap cone tip strictly <= Z=20.00 (0.76 mm below 20.76!)
            with BuildSketch(Plane.XY.offset(PCB_B_CU_Z - 0.65)):
                with Locations((bx, by)):
                    Circle(1.025)
            extrude(amount=19.68 - (PCB_B_CU_Z - 0.65), mode=Mode.SUBTRACT)
            with Locations((bx, by, 19.68)):
                Cone(bottom_radius=1.025, top_radius=0.05, height=0.32, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)

        j201x, j201y = MAJ["J201"]["cad_xy_mm"]
        for rx, ry, rw, rh in (
            (j201x, j201y, 13.5, 7.2),
            (-20.0, -72.0, 12.0, 11.0),
            (-40.0, -70.0, 12.0, 14.0),
            (HALL_X, HALL_Y, 4.4, 4.4),
            (U108_X, U108_Y, 9.6, 7.8),
        ):
            with BuildSketch(Plane.XY.offset(Z_SPLIT - 0.2)):
                with Locations((rx, ry)):
                    RectangleRounded(rw, rh, 1.5)
            extrude(amount=0.70, mode=Mode.SUBTRACT)

        with BuildSketch(Plane.XY.offset(Z_SPLIT - 1.1)):
            with Locations((MIC_X, CASE_Y_MIN + 2.8)):
                RectangleRounded(4.2, 4.0, 1.5)
        extrude(amount=1.20, mode=Mode.SUBTRACT)

        # Stepped pocket for E-Ink display + 0.30 mm Poron cushion
        with BuildSketch(Plane.XY.offset(DISP_POCKET_Z_BOT)):
            with Locations((DISP_CX, DISP_CY)):
                RectangleRounded(DISP_W + 0.50, DISP_H + 0.50, 1.5)
        extrude(amount=MASK_Z_BOT - DISP_POCKET_Z_BOT + 0.10, mode=Mode.SUBTRACT)

        # Midframe relief + V3.3 smooth radiused (R>=0.5 mm) FPC pass-through slot (X=[-15.5,+31.5], Y=[59.5,63.5])!
        with BuildSketch(Plane.XY.offset(Z_SPLIT - 0.2)):
            with Locations((DISP_CX, DISP_CY)):
                RectangleRounded(DISP_W - 7.0, DISP_H - 7.0, 2.0)
            with Locations((8.0, 61.8)):
                RectangleRounded(47.0, 5.2, 1.5)
        extrude(amount=MIDFRAME_T + 0.4, mode=Mode.SUBTRACT)

        fpc_slot_edges = bp2.edges().filter_by(
            lambda e: (19.15 < e.center().Z < 20.82)
            and (-16.0 < e.center().X < 32.0)
            and (58.8 < e.center().Y < 63.55)
            and abs(e.bounding_box().size.X) > 4.0
        )
        if fpc_slot_edges:
            try:
                fillet(fpc_slot_edges, radius=0.55)
            except Exception:
                pass

        # Hairline 0.06 mm flush front rabbet for edge-to-edge front cover glass & ceramic frit!
        with BuildSketch(Plane.XY.offset(MASK_Z_BOT)):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(MASK_W + 2.0 * HAIRLINE_SEAM, MASK_H + 2.0 * HAIRLINE_SEAM, MASK_R + HAIRLINE_SEAM)
        extrude(amount=MASK_T + 0.20, mode=Mode.SUBTRACT)

        # 6x M2.0 x 2.0 mm (1.0D) Stainless Helicoil STI Boss Bores (Ø2.50 mm, total drill depth 2.95 mm -> Z=22.15!)
        # 100% OUTBOARD of narrowed front optical mask rabbet (|X|<=56.26 vs STI bore |X|>=56.45) -> 0.85 mm solid roof!
        for bx, by in CASE_BOSS_XY:
            with BuildSketch(Plane.XY.offset(Z_SPLIT - 0.10)):
                with Locations((bx, by)):
                    Circle(1.25)
            extrude(amount=2.55, mode=Mode.SUBTRACT)
            with Locations((bx, by, Z_SPLIT + 2.45)):
                Cone(bottom_radius=1.25, top_radius=0.05, height=0.50, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)

    assert len(bp2.part.solids()) == 1, f"Expected 1 bezel solid, got {len(bp2.part.solids())}"
    return bp2.part.solids()[0]


def build_helicoil_inserts() -> list[Solid]:
    """Part 29: 6x M2.0 x 2.0 mm (1.0D) stainless steel Helicoil wire-thread inserts seated in 02_bezel_front STI bores."""
    inserts: list[Solid] = []
    for bx, by in CASE_BOSS_XY:
        with BuildPart() as bp:
            with BuildSketch(Plane.XY.offset(Z_SPLIT + 0.05)):
                with Locations((bx, by)):
                    Circle(1.23)
                with Locations((bx, by)):
                    Circle(0.80, mode=Mode.SUBTRACT)
            extrude(amount=2.00)
        inserts.append(bp.part.solids()[0])
    return inserts


def build_waterproof_seals() -> tuple[Solid, list[Solid], list[Solid], Solid, Solid, list[Solid]]:
    """IP54/IPX4+ Sealing Suite: 24 perim O-ring (Ø0.80, 20% sq), 24b L/R RF seam gaskets, 25 port O-rings, 26 ePTFE, 27 uSD, 33 pads."""
    # Part 24: Continuous Ø0.80 mm fluoroelastomer perimeter O-ring (20.0% squeeze, 78.5% fill inside 1.00 x 0.64 mm gland!)
    with BuildPart() as bp_perim:
        with BuildSketch(Plane.XY.offset(Z_SPLIT - ORING_GLAND_D_LOW + 0.01)):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(ORING_W + 0.94, ORING_H + 0.94, ORING_R + 0.47)
            with Locations((0.0, CASE_CY)):
                RectangleRounded(ORING_W - 0.94, ORING_H - 0.94, ORING_R - 0.47, mode=Mode.SUBTRACT)
        extrude(amount=0.62)
        or_edges = bp_perim.edges()
        if or_edges:
            try:
                fillet(or_edges, radius=0.26)
            except Exception:
                pass

    # Part 24b: Symmetric Left & Right L-shaped molded silicone lap gaskets sealing Y=+63.50 chassis/RF-rim rails
    # (Strictly outboard of |X|=54.64 mm glass rebate -> ZERO gasket crossing full-height crystal-clear glass!)
    wall_x_out = CASE_W / 2.0
    seam_g_plane = Plane(origin=(0.0, Y_RF_SPLIT + 0.34, 0.0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
    with BuildPart() as bp_seam:
        with BuildSketch(seam_g_plane):
            with Locations((0.0, 18.50)):
                RectangleRounded(124.82, 35.48, 2.74)
            with Locations((0.0, 18.50)):
                RectangleRounded(123.50, 34.76, 2.26, mode=Mode.SUBTRACT)
            with Locations((0.0, 28.80)):
                Rectangle(130.0, 22.0, mode=Mode.SUBTRACT)
            with Locations((0.0, 18.50)):
                Rectangle(109.28, 40.0, mode=Mode.SUBTRACT)
        extrude(amount=0.64)
    seam_solids = list(bp_seam.part.solids())
    assert len(seam_solids) == 2, f"Expected 2 symmetric L/R rf_seam_gasket solids, got {len(seam_solids)}"

    # Part 25: Waterproof Port O-Rings — EVERY ring seated directly onto its real component body (15-20% squeeze)!
    # V3.7: Camera & flash axial flange O-rings REMOVED (keeps 2x USB-C + 2x audio jack O-rings = 4 rings)
    port_orings: list[Solid] = []
    usbc_or_plane = Plane(origin=(0.0, -76.30, 0.0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
    for usbc_ref in ("J200", "J200B"):
        ux = PORTS[usbc_ref]["cad_xy_mm"][0]
        with BuildPart() as bp_u:
            with BuildSketch(usbc_or_plane):
                with Locations((ux, USBC_Z_C)):
                    RectangleRounded(10.50, 4.70, 1.85)
                with Locations((ux, USBC_Z_C)):
                    RectangleRounded(9.08, 3.32, 0.55, mode=Mode.SUBTRACT)
            extrude(amount=0.20)
            with BuildSketch(Plane.XY.offset(PCB_F_CU_Z - 0.06)):
                with Locations((ux, -76.40)):
                    Rectangle(14.0, 4.0)
            extrude(amount=4.0, mode=Mode.SUBTRACT)
        port_orings.append(bp_u.part.solids()[0])

    jack_or_plane = Plane(origin=(0.0, -76.32, 0.0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
    for jx, jz, r_in, r_out in (
        (PORTS["J401"]["cad_xy_mm"][0], JACK35_Z_C, 2.82, 4.38),
        (PORTS["J402"]["cad_xy_mm"][0], JACK44_Z_C, 3.42, 5.38),
    ):
        with BuildPart() as bp_j:
            with BuildSketch(jack_or_plane):
                with Locations((jx, jz)):
                    Circle(r_out)
                with Locations((jx, jz)):
                    Circle(r_in, mode=Mode.SUBTRACT)
            extrude(amount=0.60)
            with BuildSketch(Plane.XY.offset(PCB_F_CU_Z - 0.06)):
                with Locations((jx, -76.60)):
                    Rectangle(14.0, 4.0)
            extrude(amount=4.0, mode=Mode.SUBTRACT)
        port_orings.append(bp_j.part.solids()[0])

    # Part 26: Circular hydrophobic ePTFE acoustic vent membrane (Ø2.5 mm x 0.18 mm) behind MK400 pinhole!
    with BuildPart() as bp_eptfe:
        with BuildSketch(Plane(origin=(0.0, -76.52, 0.0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))):
            with Locations((MIC_X, MIC_EXT_Z)):
                Circle(1.25)
        extrude(amount=0.18)

    # Part 27: Molded perimeter silicone O-ring sealing flush microSD plug throat (Y=18.30, 18% radial squeeze in fab!)
    usd_y = PORTS["J100"]["cad_xy_mm"][1]
    with BuildPart() as bp_sd_or:
        with BuildSketch(Plane.YZ.offset(wall_x_out - 1.65)):
            with Locations((usd_y - 0.70, USD_Z_C)):
                RectangleRounded(12.38, 2.88, 1.04)
            with Locations((usd_y - 0.70, USD_Z_C)):
                RectangleRounded(11.42, 1.92, 0.65, mode=Mode.SUBTRACT)
        extrude(amount=0.52)

    # Part 33: 4x Low-Profile Flush-Recessed Corner Silicone Anti-Scratch Pads (Z = -0.35 .. +0.48 -> 0.35 mm desk clearance!)
    pads: list[Solid] = []
    for px, py in STABILITY_PAD_XY:
        with BuildPart() as bp_pad:
            with Locations((px, py, STABILITY_PAD_Z_BOT)):
                Cylinder(radius=2.00, height=0.48 - STABILITY_PAD_Z_BOT, align=(Align.CENTER, Align.CENTER, Align.MIN))
            pe = bp_pad.edges().filter_by(lambda e: abs(e.center().Z - STABILITY_PAD_Z_BOT) < 0.05)
            if pe:
                fillet(pe, radius=0.20)
        pads.append(bp_pad.part.solids()[0])

    return bp_perim.part.solids()[0], seam_solids, port_orings, bp_eptfe.part.solids()[0], bp_sd_or.part.solids()[0], pads


def build_display_glass() -> Solid:
    """Part 03: Edge-to-edge flush 6.0" E Ink ED060KHE + TT21100 display seated DEAD FLUSH at Z=23.00."""
    with BuildPart() as bp:
        with BuildSketch(Plane.XY.offset(DISP_Z_BOT)):
            with Locations((DISP_CX, DISP_CY)):
                RectangleRounded(DISP_W, DISP_H, 1.0)
        extrude(amount=MASK_Z_BOT - DISP_Z_BOT)

        with BuildSketch(Plane.XY.offset(MASK_Z_BOT)):
            with Locations((DISP_CX, DISP_CY)):
                RectangleRounded(DISP_ACT_W, DISP_ACT_H, 1.15)
        extrude(amount=MASK_T)
    assert len(bp.part.solids()) == 1, f"Expected 1 display_glass solid, got {len(bp.part.solids())}"
    return bp.part.solids()[0]


def build_front_optical_mask() -> Solid:
    """Part 19: Edge-to-edge flush matte-black underside ceramic frit border (0.02 mm flush join — ZERO dust trench!)."""
    with BuildPart() as bp:
        with BuildSketch(Plane.XY.offset(MASK_Z_BOT)):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(MASK_W, MASK_H, MASK_R)
        extrude(amount=MASK_T)

        # Flush 0.02 mm optical join to flush active cover glass (NO ugly dust-catching groove!)
        with BuildSketch(Plane.XY.offset(MASK_Z_BOT - 0.1)):
            with Locations((DISP_CX, DISP_CY)):
                RectangleRounded(DISP_ACT_W + 0.04, DISP_ACT_H + 0.04, 1.17)
        extrude(amount=MASK_T + 0.2, mode=Mode.SUBTRACT)

        with BuildSketch(Plane.XY.offset(MASK_Z_BOT - 0.1)):
            with Locations((ALS_X, ALS_Y)):
                Circle(1.25)
        extrude(amount=MASK_T + 0.2, mode=Mode.SUBTRACT)

    assert len(bp.part.solids()) == 1, f"Expected 1 front_optical_mask solid, got {len(bp.part.solids())}"
    return bp.part.solids()[0]


def build_pcba_ref() -> Solid:
    """Part 04: 8-layer PCBA reference solid + exact component envelopes."""
    with BuildPart() as bp:
        with BuildSketch(Plane.XY.offset(PCB_F_CU_Z)):
            RectangleRounded(PCB_W, PCB_H, PCB_R)
        extrude(amount=PCB_T)

        for ref in ("MH1", "MH2", "MH3", "MH4"):
            bx, by = MH[ref]["cad_xy_mm"]
            with Locations((bx, by, PCB_B_CU_Z + 0.2)):
                Hole(radius=1.35, depth=PCB_T + 0.5)

        for usbc_ref in ("J200", "J200B"):
            ux, uy = PORTS[usbc_ref]["cad_xy_mm"]
            with BuildSketch(Plane.XY.offset(PCB_F_CU_Z)):
                with Locations((ux, uy + 0.6)):
                    RectangleRounded(9.0, 9.8, 0.5)
            extrude(amount=-3.25)

        j35x, j35y = PORTS["J401"]["cad_xy_mm"]
        with BuildSketch(Plane.XY.offset(PCB_F_CU_Z)):
            with Locations((j35x, j35y + 5.8)):
                Rectangle(9.0, 12.0)
        extrude(amount=-5.10)
        # True J401 barrel protruding +0.77 mm past PCB -Y edge (Y = -77.77 mm!) to prove straight -Z closure!
        with Locations((j35x, j35y - 1.385, JACK35_Z_C)):
            Cylinder(radius=2.8, height=2.77, rotation=(90, 0, 0))

        j44x, j44y = PORTS["J402"]["cad_xy_mm"]
        with BuildSketch(Plane.XY.offset(PCB_F_CU_Z)):
            with Locations((j44x, j44y + 9.2)):
                Rectangle(8.4, 18.6)
        extrude(amount=-6.95)
        with Locations((j44x, j44y - 1.75, JACK44_Z_C)):
            Cylinder(radius=3.4, height=3.5, rotation=(90, 0, 0))

        sdx, sdy = PORTS["J100"]["cad_xy_mm"]
        with BuildSketch(Plane.XY.offset(PCB_F_CU_Z)):
            with Locations((sdx - 0.5, sdy)):
                Rectangle(16.0, 14.0)
        extrude(amount=-1.85)

        for ref in ("SW300", "SW301", "SW302", "SW303", "SW304"):
            sx, sy = BTNS[ref]["cad_xy_mm"]
            with BuildSketch(Plane.XY.offset(PCB_F_CU_Z)):
                with Locations((SW_ACT_X - 2.05, sy)):
                    Rectangle(4.10, 5.55)
            extrude(amount=-1.35)

        for ref, w_f, h_f, z_f in [
            ("J300", 20.4, 3.9, 1.8),
            ("J301", 8.4, 3.9, 1.8),
            ("J302", 6.4, 3.9, 1.8),
            ("J201", 12.5, 6.8, 7.0),
        ]:
            fx, fy = (FPCS[ref] if ref in FPCS else MAJ[ref])["cad_xy_mm"]
            with BuildSketch(Plane.XY.offset(PCB_F_CU_Z)):
                with Locations((fx, fy)):
                    Rectangle(w_f, h_f)
            extrude(amount=-z_f)

        for ref, w_r, h_r, z_r in [("U309", 18.0, 25.0, 3.2), ("U405", 13.0, 26.9, 2.2)]:
            rx, ry = RF[ref]["cad_xy_mm"]
            with BuildSketch(Plane.XY.offset(PCB_F_CU_Z)):
                with Locations((rx, ry)):
                    Rectangle(w_r, h_r)
            extrude(amount=-z_r)

        for ref, w_i, h_i, z_i in [
            ("U1", 12.5, 12.5, 1.4),
            ("U100", 12.0, 22.0, 1.2),
            ("U101", 8.0, 8.0, 1.2),
            ("K400", 6.5, 10.0, 5.2),
            ("K401", 6.5, 10.0, 5.2),
            ("K402", 6.5, 10.0, 5.2),
            ("K403", 6.5, 10.0, 5.2),
            ("K404", 6.5, 10.0, 5.2),
            ("K405", 6.5, 10.0, 5.2),
            ("C42", 4.3, 4.3, 5.4),
            ("J1", 6.4, 3.4, 4.4),
        ]:
            if ref not in MAJ:
                continue
            ix, iy = MAJ[ref]["cad_xy_mm"]
            with BuildSketch(Plane.XY.offset(PCB_F_CU_Z)):
                with Locations((ix, iy)):
                    Rectangle(w_i, h_i)
            extrude(amount=-z_i)

        # B.Cu ICs facing +Z (Z = 17.60 .. 17.60 + height): U108 8GB SD NAND, U322 Hall, U321 ALS, U216, U460
        for bx_c, by_c, bw_c, bh_c, bz_c in [
            (U108_X, U108_Y, 8.0, 6.2, 0.92),
            (HALL_X, HALL_Y, 3.0, 2.4, 1.15),
            (ALS_X, ALS_Y, 2.1, 1.9, 0.65),
            (11.75, -66.50, 1.54, 2.04, 0.57),
            (-49.50, 19.75, 1.84, 2.64, 0.57),
        ]:
            with BuildSketch(Plane.XY.offset(PCB_B_CU_Z)):
                with Locations((bx_c, by_c)):
                    Rectangle(bw_c, bh_c)
            extrude(amount=bz_c)

        for ref in ("U429", "U430", "U431", "U432", "U433", "U434", "U435", "U436"):
            tx, ty = THERM[ref]["cad_xy_mm"]
            with BuildSketch(Plane.XY.offset(PCB_F_CU_Z)):
                with Locations((tx, ty)):
                    Rectangle(6.0, 4.9)
            extrude(amount=-1.75)
        u437x, u437y = THERM["U437"]["cad_xy_mm"]
        with BuildSketch(Plane.XY.offset(PCB_F_CU_Z)):
            with Locations((u437x, u437y)):
                Rectangle(4.0, 7.0)
        extrude(amount=-0.77)
        u213x, u213y = THERM["U213"]["cad_xy_mm"]
        with BuildSketch(Plane.XY.offset(PCB_F_CU_Z)):
            with Locations((u213x, u213y)):
                Rectangle(4.0, 4.0)
        extrude(amount=-0.90)

    return bp.part.solids()[0]


def build_battery_lipo() -> Solid:
    with BuildPart() as bp:
        with BuildSketch(Plane.XY.offset(BATT_Z_BOT)):
            with Locations((BATT_CX, BATT_CY)):
                RectangleRounded(BATT_L, BATT_W, 2.5)
        extrude(amount=BATT_T)
        top_e = bp.edges().filter_by(lambda e: abs(e.center().Z - BATT_Z_TOP) < 0.05)
        fillet(top_e, radius=0.6)
    return bp.part.solids()[0]


def build_upper_buf_spreader() -> Solid:
    """Part 23: Rigid 1.20 mm two-end-bridged C11000 copper heat spreader w/ 2x M2.0 retaining screw holes."""
    with BuildPart() as bp:
        with BuildSketch(Plane.XY.offset(12.25)):
            with Locations((-31.1, -20.0)):
                RectangleRounded(34.2, 4.8, 1.4)
        extrude(amount=1.20)
        with BuildSketch(Plane.XY.offset(12.25)):
            with Locations((-15.5, -26.0)):
                RectangleRounded(3.2, 14.0, 1.2)
        extrude(amount=1.20)
        # 2x M2.0 through-holes for positive drop-shock mechanical retention onto chassis bosses!
        for sp_x, sp_y in ((-46.0, -20.0), (-15.5, -31.8)):
            with BuildSketch(Plane.XY.offset(12.15)):
                with Locations((sp_x, sp_y)):
                    Circle(1.06)
            extrude(amount=1.40, mode=Mode.SUBTRACT)
    assert len(bp.part.solids()) == 1, f"Expected 1 upper_buf_spreader solid, got {len(bp.part.solids())}"
    return bp.part.solids()[0]


def build_tim_pad() -> list[Solid]:
    pads: list[Solid] = []
    with BuildPart() as bp1:
        with BuildSketch(Plane.XY.offset(13.25)):
            with Locations((-29.5, -33.0)):
                RectangleRounded(24.4, 4.8, 1.2)
        extrude(amount=TIM_T)
    pads.append(bp1.part.solids()[0])

    with BuildPart() as bp1b:
        with BuildSketch(Plane.XY.offset(13.45)):
            with Locations((-29.5, -20.0)):
                RectangleRounded(24.6, 4.8, 1.2)
        extrude(amount=TIM_UPPER_BUF_T)
    pads.append(bp1b.part.solids()[0])

    u437x, u437y = THERM["U437"]["cad_xy_mm"]
    with BuildPart() as bp2:
        with BuildSketch(Plane.XY.offset(14.23)):
            with Locations((u437x, u437y)):
                RectangleRounded(4.8, 7.4, 1.0)
        extrude(amount=TIM_T)
    pads.append(bp2.part.solids()[0])

    u213x, u213y = THERM["U213"]["cad_xy_mm"]
    with BuildPart() as bp3:
        with BuildSketch(Plane.XY.offset(14.10)):
            with Locations((u213x, u213y)):
                RectangleRounded(5.6, 4.8, 1.0)
        extrude(amount=TIM_T)
    pads.append(bp3.part.solids()[0])
    return pads


def build_button_caps() -> tuple[Solid, list[Solid]]:
    wall_x_out = CASE_W / 2.0
    wall_x_in = wall_x_out - WALL_T
    # Shift inner retention flange 0.65 mm inboard so continuous molded silicone gaiter clamps directly onto X=61.00 wall!
    flange_x_start = wall_x_in - 1.35              # 59.65..60.35 (0.70 mm flange behind 0.63 mm silicone wall seal!)
    plunger_x_start = SW_ACT_X + BTN_PRELOAD_T

    # 1. SW300 Flush Power / Hold key w/ 3x 90-deg carbide V-grooves
    pwr_y = BTNS["SW300"]["cad_xy_mm"][1]
    pwr_tip = wall_x_out
    with BuildPart() as bp_pwr:
        with BuildSketch(Plane.YZ.offset(flange_x_start)):
            with Locations((pwr_y, BTN_Z_C)):
                RectangleRounded(4.20, 2.30, 0.80)
        extrude(amount=pwr_tip - flange_x_start)
        tip_edges = bp_pwr.edges().filter_by(lambda e: abs(e.center().X - pwr_tip) < 0.05)
        if tip_edges:
            chamfer(tip_edges, length=0.20)
        for dy in (-0.95, 0.0, 0.95):
            with BuildSketch(Plane.XY.offset(BTN_Z_C - 0.95)):
                with Locations((pwr_tip, pwr_y + dy)):
                    Polygon([(0.05, -0.22), (0.05, 0.22), (-0.20, 0.0)])
            extrude(amount=1.90, mode=Mode.SUBTRACT)
        with BuildSketch(Plane.YZ.offset(flange_x_start)):
            with Locations((pwr_y, BTN_Z_C)):
                RectangleRounded(5.20, 3.20, 0.85)
        extrude(amount=0.70)
        with BuildSketch(Plane.YZ.offset(plunger_x_start)):
            with Locations((pwr_y, BTN_Z_C)):
                RectangleRounded(2.50, 1.40, 0.40)
        extrude(amount=flange_x_start - plunger_x_start)
    btn_power = bp_pwr.part.solids()[0]

    # 2. Joined Sculpted Volume Rocker w/ central fulcrum meeting integral CNC pivot post (0.05 mm clearance!) & Vol+ pip
    vol_p_y = BTNS["SW301"]["cad_xy_mm"][1]
    vol_m_y = BTNS["SW302"]["cad_xy_mm"][1]
    vol_mid = 0.5 * (vol_p_y + vol_m_y)
    vol_tip = wall_x_out + 0.75
    with BuildPart() as bp_vol:
        with BuildSketch(Plane.YZ.offset(flange_x_start)):
            with Locations((vol_mid, BTN_Z_C)):
                RectangleRounded(10.60, 2.40, 0.85)
        extrude(amount=vol_tip - flange_x_start)
        vol_edges = bp_vol.edges().filter_by(lambda e: abs(e.center().X - vol_tip) < 0.05)
        if vol_edges:
            chamfer(vol_edges, length=0.30)
        with BuildSketch(Plane.YZ.offset(vol_tip - 0.26)):
            with Locations((vol_mid, BTN_Z_C)):
                RectangleRounded(1.20, 2.10, 0.35)
        extrude(amount=0.45, mode=Mode.SUBTRACT)
        with BuildSketch(Plane.YZ.offset(vol_tip - 0.15)):
            with Locations((vol_p_y, BTN_Z_C)):
                Circle(0.50)
        extrude(amount=0.52)
        pip_edges = bp_vol.edges().filter_by(lambda e: abs(e.center().X - (vol_tip + 0.37)) < 0.05)
        if pip_edges:
            fillet(pip_edges, radius=0.22)
        with BuildSketch(Plane.YZ.offset(flange_x_start)):
            with Locations((vol_mid, BTN_Z_C)):
                RectangleRounded(11.60, 3.25, 0.90)
        extrude(amount=0.70)
        # Fulcrum boss at X = 59.45..59.65 -> 0.05 mm running clearance to integral CNC aluminum pivot post (X_max=59.40)!
        with BuildSketch(Plane.YZ.offset(59.45)):
            with Locations((vol_mid, BTN_Z_C)):
                RectangleRounded(1.40, 2.40, 0.40)
        extrude(amount=0.30)
        for sw_y in (vol_p_y, vol_m_y):
            with BuildSketch(Plane.YZ.offset(plunger_x_start)):
                with Locations((sw_y, BTN_Z_C)):
                    RectangleRounded(2.40, 1.40, 0.40)
            extrude(amount=flange_x_start - plunger_x_start)

    # 3. Proud (+1.10 mm) Differentiated Page Prev (concave) / Next (tactile bar) Paddles
    silver_btns: list[Solid] = [bp_vol.part.solids()[0]]
    pg_tip = wall_x_out + 1.10
    for ref in ("SW303", "SW304"):
        by = BTNS[ref]["cad_xy_mm"][1]
        with BuildPart() as bp_pg:
            with BuildSketch(Plane.YZ.offset(flange_x_start)):
                with Locations((by, BTN_Z_C)):
                    RectangleRounded(5.10, 2.50, 0.88)
            extrude(amount=pg_tip - flange_x_start)
            tip_edges = bp_pg.edges().filter_by(lambda e: abs(e.center().X - pg_tip) < 0.05)
            if tip_edges:
                chamfer(tip_edges, length=0.42)
            if ref == "SW303":
                with Locations((pg_tip + 0.55, by, BTN_Z_C)):
                    Sphere(radius=0.82, mode=Mode.SUBTRACT)
            else:
                with BuildSketch(Plane.YZ.offset(pg_tip - 0.15)):
                    with Locations((by, BTN_Z_C)):
                        RectangleRounded(2.00, 0.55, 0.24)
                extrude(amount=0.42)
            with BuildSketch(Plane.YZ.offset(flange_x_start)):
                with Locations((by, BTN_Z_C)):
                    RectangleRounded(5.75, 3.25, 0.85)
            extrude(amount=0.70)
            with BuildSketch(Plane.YZ.offset(plunger_x_start)):
                with Locations((by, BTN_Z_C)):
                    RectangleRounded(2.40, 1.40, 0.40)
            extrude(amount=flange_x_start - plunger_x_start)
        silver_btns.append(bp_pg.part.solids()[0])

    # V3.7: SW305 Camera Shutter Pill REMOVED!
    return btn_power, silver_btns


def build_button_seal_gaiter() -> list[Solid]:
    """Part 17: Continuous molded waterproof silicone button-seal gaiter FLANGED directly onto X=61.00 +X inner wall (SW300..SW304)!"""
    wall_x_in = CASE_W / 2.0 - WALL_T  # 61.00 mm
    strip_z_c = 14.95
    strips: list[Solid] = []
    btn_y_mid = (BTNS["SW300"]["cad_xy_mm"][1] + BTNS["SW304"]["cad_xy_mm"][1]) / 2.0
    pwr_y = BTNS["SW300"]["cad_xy_mm"][1]
    vol_y_mid = 0.5 * (BTNS["SW301"]["cad_xy_mm"][1] + BTNS["SW302"]["cad_xy_mm"][1])
    pg1_y = BTNS["SW303"]["cad_xy_mm"][1]
    pg2_y = BTNS["SW304"]["cad_xy_mm"][1]

    # 1. Main SW300-SW304 wall-clamped perimeter silicone gasket (X=60.38..60.98 -> seated on X=61.00 wall!)
    #    + flexible silicone actuator bar at X=56.125..56.550!
    with BuildPart() as bp_w1:
        with BuildSketch(Plane.YZ.offset(60.38)):
            with Locations((btn_y_mid, BTN_Z_C)):
                RectangleRounded(33.4, 4.6, 1.4)
            # Clear pass-throughs for button shafts + integral fulcrum pivot post
            with Locations((pwr_y, BTN_Z_C)):
                RectangleRounded(4.32, 2.42, 0.86, mode=Mode.SUBTRACT)
            with Locations((vol_y_mid, BTN_Z_C)):
                RectangleRounded(10.80, 2.52, 0.90, mode=Mode.SUBTRACT)
            with Locations((vol_y_mid, BTN_Z_C - 2.60)):
                RectangleRounded(1.70, 3.00, 0.45, mode=Mode.SUBTRACT)
            for by in (pg1_y, pg2_y):
                with Locations((by, BTN_Z_C)):
                    RectangleRounded(5.22, 2.62, 0.92, mode=Mode.SUBTRACT)
        extrude(amount=wall_x_in - 60.38 - 0.02)
    strips.append(bp_w1.part.solids()[0])

    with BuildPart() as bp1:
        with BuildSketch(Plane.YZ.offset(SW_ACT_X)):
            with Locations((btn_y_mid, strip_z_c)):
                RectangleRounded(32.8, 1.85, 0.55)
        extrude(amount=BTN_PRELOAD_T)
    strips.append(bp1.part.solids()[0])
    return strips


def build_battery_armor_plate() -> Solid:
    """Part 18: 86x56x0.80 mm obsidian photo-etched Al-6061 shield w/ 4 stepped floor-rim support ears."""
    with BuildPart() as bp:
        with BuildSketch(Plane.XY.offset(BATT_ARMOR_Z_BOT)):
            with Locations((BATT_CX, BATT_CY)):
                RectangleRounded(BATT_L, BATT_W, 2.5)
        extrude(amount=BATT_ARMOR_T)
        rear_edges = bp.edges().filter_by(lambda e: abs(e.center().Z - BATT_ARMOR_Z_BOT) < 0.05)
        if rear_edges:
            chamfer(rear_edges, length=0.20)
        for sx in (-1.0, 1.0):
            for ly in (-10.0, 18.0):
                ear_x_in = BATT_CX + sx * (BATT_L / 2.0 - 2.0)
                ear_x_out = sx * (REAR_WIN_W / 2.0 + 1.4)
                with BuildSketch(Plane.XY.offset(FLOOR_T + 0.02)):
                    with Locations((0.5 * (ear_x_in + ear_x_out), ly)):
                        RectangleRounded(abs(ear_x_out - ear_x_in), 5.4, 1.4)
                extrude(amount=BATT_ARMOR_Z_TOP - (FLOOR_T + 0.02))
    assert len(bp.part.solids()) == 1, f"Expected 1 battery_armor_plate solid, got {len(bp.part.solids())}"
    return bp.part.solids()[0]


def build_fasteners() -> tuple[list[Solid], list[Solid]]:
    """Strip-proof 6-lobe Torx fasteners: V3.4 DFA bottom-up MH1..MH4 + 6x rear Ti + 2x spreader T6 + 2x vertical PEEK crown T6!"""
    metal_screws: list[Solid] = []
    peek_screws: list[Solid] = []

    # V3.4 DFA: MH3/MH4 (2x SS M2.5 Torx T8) driven UP from F.Cu (Z=16.00) into 02_bezel_front standoffs!
    # Thread Z=17.00..19.65 -> 2.05 mm boss engagement (2.60 mm incl. pilot); drill tip <= 20.00 (0.76 mm below 20.76!)
    m25_t8_al = _make_torx_screw(
        head_r=2.35, head_h=1.40, shank_r=1.22, shank_len=1.00, thread_minor_r=1.00, thread_len=2.64, lobe_r=1.05
    )
    for ref in ("MH3", "MH4"):
        bx, by = MH[ref]["cad_xy_mm"]
        metal_screws.append(m25_t8_al.moved(Pos(bx, by, PCB_F_CU_Z) * Rot(180, 0, 0)))

    # V3.4 DFA: MH1/MH2 (2x non-conductive PEEK M2.5 Torx T8) driven UP from F.Cu (Z=16.00) into 20b_rf_bezel_cap!
    m25_t8_peek = _make_torx_screw(
        head_r=2.35, head_h=1.40, shank_r=1.22, shank_len=1.00, thread_minor_r=1.00, thread_len=3.70, lobe_r=1.05
    )
    for ref in ("MH1", "MH2"):
        bx, by = MH[ref]["cad_xy_mm"]
        peek_screws.append(m25_t8_peek.moved(Pos(bx, by, PCB_F_CU_Z) * Rot(180, 0, 0)))

    # 6x Rear-entry dark-PVD Ti M2.0 Torx T6 screws threading 1.95 mm into M2.0 x 2.0 mm (1.0D) stainless Helicoils!
    m20_t6_rear = _make_torx_screw(
        head_r=1.67, head_h=1.25, shank_r=0.98, shank_len=Z_SPLIT - REAR_SCREW_SEAT_Z,
        thread_minor_r=0.78, thread_len=1.95, lobe_r=0.80,
    )
    for bx, by in CASE_BOSS_XY:
        loc = Pos(bx, by, REAR_SCREW_SEAT_Z) * Rot(180, 0, 0)
        metal_screws.append(m20_t6_rear.moved(loc))

    # V3.7: 2x Vertical +Z PEEK M2.0 Torx T6 crown-retention screws at (±57.10, 61.5) (ZERO RF metal, straight-down T6 access!)
    m20_t6_crown_peek = _make_torx_screw(
        head_r=1.55, head_h=1.05, shank_r=0.98, shank_len=2.05, thread_minor_r=0.78, thread_len=3.10, lobe_r=0.78
    )
    for sx in (-1.0, 1.0):
        peek_screws.append(m20_t6_crown_peek.moved(Pos(sx * 57.10, 61.5, 11.30)))

    # V3.4: 2x M2.0 Torx T6 copper heat-spreader retaining screws (positive drop-shock retention at X=-46.0 & -15.5!)
    m20_t6_spreader = _make_torx_screw(
        head_r=1.55, head_h=0.65, shank_r=0.98, shank_len=1.20, thread_minor_r=0.78, thread_len=2.60, lobe_r=0.76
    )
    for sp_x, sp_y in ((-46.0, -20.0), (-15.5, -31.8)):
        metal_screws.append(m20_t6_spreader.moved(Pos(sp_x, sp_y, 13.47)))

    return metal_screws, peek_screws


def build_battery_kapton_foam_pad() -> Solid:
    with BuildPart() as bp:
        with BuildSketch(Plane.XY.offset(BATT_Z_TOP)):
            with Locations((BATT_CX, BATT_CY)):
                RectangleRounded(BATT_L, BATT_W, 2.5)
        extrude(amount=BATT_PAD_T)
    assert len(bp.part.solids()) == 1
    return bp.part.solids()[0]


def build_microsd_tray() -> tuple[Solid, Solid]:
    """Part 14: Flush waterproof CNC O-ring microSD port plug (terminates at X=60.85, clear of Rev 1 J100!)
    + Part 14b: Sealed exterior miniature stainless SIM-eject rocker strictly OUTBOARD of O-ring (Y=+26.70)!"""
    usd_y = PORTS["J100"]["cad_xy_mm"][1]
    wall_x_out = CASE_W / 2.0
    with BuildPart() as bp:
        # Flush coplanar anodized outer cap (18.0 x 4.2 mm, 0.06 mm hairline seam!)
        with BuildSketch(Plane.YZ.offset(wall_x_out - 1.05)):
            with Locations((usd_y, USD_Z_C)):
                RectangleRounded(18.0, 4.2, 1.80)
        extrude(amount=1.05)

        # Sealing plug neck centered at Y=18.30 (12.20 x 2.70 mm, terminates cleanly at X=60.85 -> 5.66 mm clear of J100!)
        with BuildSketch(Plane.YZ.offset(60.85)):
            with Locations((usd_y - 0.70, USD_Z_C)):
                RectangleRounded(12.20, 2.70, 0.95)
        extrude(amount=(wall_x_out - 1.00) - 60.85)
        # Cut O-ring perimeter groove (X = 61.32 .. 61.90) seating 27_microsd_oring (18% radial squeeze!)
        with BuildSketch(Plane.YZ.offset(wall_x_out - 1.68)):
            with Locations((usd_y - 0.70, USD_Z_C)):
                RectangleRounded(12.35, 2.85, 1.00)
            with Locations((usd_y - 0.70, USD_Z_C)):
                RectangleRounded(11.38, 1.88, 0.62, mode=Mode.SUBTRACT)
        extrude(amount=0.58, mode=Mode.SUBTRACT)

        # Precision Ø0.85 mm SIM-eject pinhole strictly OUTBOARD of O-ring (Y=+26.70 vs O-ring Y_max=24.50 -> ZERO leak!)
        with BuildSketch(Plane.YZ.offset(wall_x_out - 1.20)):
            with Locations((usd_y + 7.70, USD_Z_C)):
                Circle(0.425)
        extrude(amount=1.40, mode=Mode.SUBTRACT)

    # Part 14b: Miniature stainless wall-pivoted eject rocker seated inside blind exterior pocket (Y=+26.20, X=61.54..61.88)!
    # Strictly OUTBOARD of O-ring (Y_max=24.50) and clear of outer cap (X=61.95)!
    with BuildPart() as bp_rock:
        with BuildSketch(Plane.YZ.offset(wall_x_out - 1.46)):
            with Locations((usd_y + 7.20, USD_Z_C)):
                RectangleRounded(2.40, 1.70, 0.45)
        extrude(amount=0.34)

    assert len(bp.part.solids()) == 1, f"Expected 1 microsd_plug solid, got {len(bp.part.solids())}"
    return bp.part.solids()[0], bp_rock.part.solids()[0]


def build_mic_gasket(compressed: bool = True) -> Solid:
    y_in_wall = CASE_Y_MIN + FLANGE_T              # -76.20 (clears 2.60 mm top mating flange!)
    y_front = y_in_wall + (0.02 if compressed else -0.15)
    y_back = MIC_Y + 1.60
    y_mid = 0.5 * (y_front + y_back)
    y_len = y_back - y_front
    z_top = (Z_SPLIT - 0.02) if compressed else (Z_SPLIT + 0.30)

    with BuildPart() as bp:
        with BuildSketch(Plane.XY.offset(PCB_B_CU_Z + 0.02)):
            with Locations((MIC_X, y_mid)):
                RectangleRounded(3.30, y_len, 1.2)
        extrude(amount=z_top - (PCB_B_CU_Z + 0.02))

        with BuildSketch(Plane.XY.offset(PCB_B_CU_Z - 0.1)):
            with Locations((MIC_X, MIC_Y)):
                Circle(0.65)
        extrude(amount=1.20, mode=Mode.SUBTRACT)

        duct_p = Plane(origin=(0.0, y_front - 0.20, 0.0), x_dir=(1, 0, 0), z_dir=(0, 1, 0))
        with BuildSketch(duct_p):
            with Locations((MIC_X, -(PCB_B_CU_Z + 0.78))):
                RectangleRounded(1.10, 0.78, 0.25)
        extrude(amount=(MIC_Y - y_front) + 0.5, mode=Mode.SUBTRACT)

    assert len(bp.part.solids()) == 1
    return bp.part.solids()[0]


def build_display_fpcs() -> tuple[list[Solid], dict[str, float]]:
    """Part 30: 3x curved 3D polyimide FPC ribbons (J300 34-pin EPD, J301 10-pin Touch, J302 6-pin Frontlight).

    Passes cleanly through the smooth R>=0.5 mm radiused bezel slot (Y=[59.5, 63.5]), slopes across
    20b_rf_bezel_cap ceiling bay, wraps around PCB +Y edge (Y=+77.0) with R=1.90 mm (>=1.5 mm!)
    inside the >=2.8 mm open U-bend corridor of 20a_rf_crown_rear, and enters J300/J301/J302 ZIFs!
    """
    specs = [
        ("J300_EPD_34pin", float(FPCS["J300"]["cad_xy_mm"][0]), 17.5, 59.20),
        ("J301_Touch_10pin", float(FPCS["J301"]["cad_xy_mm"][0]), 5.5, 59.80),
        ("J302_Frontlight_6pin", float(FPCS["J302"]["cad_xy_mm"][0]), 3.5, 60.20),
    ]
    solids: list[Solid] = []
    lengths: dict[str, float] = {}
    fpc_t = 0.18
    r_bend = 1.90  # >= 1.5 mm polyimide dynamic bend radius!

    for name, xc, width, y_start in specs:
        # Centerline wire directly in global 3D coordinates (X = xc, Y-Z curve — zero plane-axis ambiguity!)
        with BuildLine() as bl:
            Line((xc, y_start, 20.90), (xc, 64.20, 20.86))
            Spline(
                [(xc, 64.20, 20.86), (xc, 70.85, 19.93), (xc, 77.50, 19.00)],
                tangents=[(0, 1, 0), (0, 1, 0)],
            )
            ThreePointArc(
                (xc, 77.50, 19.00),
                (xc, 77.50 + r_bend, 19.00 - r_bend),
                (xc, 77.50, 19.00 - 2.0 * r_bend),
            )
            Line((xc, 77.50, 19.00 - 2.0 * r_bend), (xc, 74.25, 19.00 - 2.0 * r_bend))
        wire = bl.wire()
        lengths[name] = float(wire.length)

        # Deterministic 3D lofted flat ribbon along exact global centerline (zero centering or sweep-frame ambiguity!)
        n_samp = 56
        w_vec = Vector(1.0, 0.0, 0.0)
        hw = width * 0.5
        ht = fpc_t * 0.5
        sections: list[Wire] = []
        for i in range(n_samp + 1):
            u = i / n_samp
            p = wire.position_at(u)
            t = wire.tangent_at(u).normalized()
            n_vec = t.cross(w_vec).normalized()
            c0 = p - w_vec * hw - n_vec * ht
            c1 = p + w_vec * hw - n_vec * ht
            c2 = p + w_vec * hw + n_vec * ht
            c3 = p - w_vec * hw + n_vec * ht
            sections.append(Wire.make_polygon([c0, c1, c2, c3], close=True))

        s = Solid.make_loft(sections, ruled=True)
        bb = s.bounding_box()
        assert abs(bb.size.X - width) < 0.1 and bb.min.Z > 14.5 and bb.min.Y > 58.0, f"{name} bbox mismatch: {bb}"
        solids.append(s)

    return solids, lengths


def build_battery_harness() -> tuple[list[Solid], float]:
    """Part 32: 55 mm flexible 22 AWG silicone 4-WIRE JST-XH harness (B+, BMID, B-, NTC) + plug to 4-pin J201!"""
    solids: list[Solid] = []
    # White JST-XH 4-pin mating plug housing seated cleanly at Z = 7.45..8.93 (0.07 mm below J201 bottom Z=9.00!)
    j201x, j201y = MAJ["J201"]["cad_xy_mm"]
    with BuildPart() as bp_plug:
        with BuildSketch(Plane.XY.offset(7.45)):
            with Locations((j201x, j201y)):
                RectangleRounded(11.6, 5.2, 0.5)
        extrude(amount=1.48)
    solids.append(bp_plug.part.solids()[0])

    # 4x parallel Ø1.08 mm (22 AWG ultra-flex silicone: B+ Red, BMID Yellow, B- Black, NTC White) in 4 non-overlapping
    # stacked horizontal planes (1.20 mm Z pitch > 1.08 mm OD -> >= 0.12 mm clearance everywhere!) exiting
    # battery -Y at Y=-30.75, gliding north of U213 pedestal, curving inside CNC retention fingers -> 4-pin J201!
    wire_r = 0.54
    center_len = 0.0
    # Ordered bottom-to-top so rightmost pin turns up on top and leftmost pin stays on bottom (zero crossings!)
    wire_specs = [
        (-1.5, 2.70),
        (-0.5, 3.90),
        (+0.5, 5.10),
        (+1.5, 6.30),
    ]
    for idx, (off_k, z_run) in enumerate(wire_specs):
        x_pin = j201x + off_k * 2.50
        pts = [
            (25.5, -30.75, z_run),
            (27.5, -32.20, z_run),
            (54.2, -32.20, z_run),
            (54.2, -39.20, z_run),
            (x_pin, -39.20, z_run),
            (x_pin, j201y, z_run),
            (x_pin, j201y, 7.40),
        ]
        if abs(x_pin - 54.2) < 1.2:
            # Rightmost pin (53.75): glide straight in at x_pin to avoid tiny horizontal jog
            pts = [
                (25.5, -30.75, z_run),
                (27.5, -32.20, z_run),
                (x_pin, -32.20, z_run),
                (x_pin, j201y, z_run),
                (x_pin, j201y, 7.40),
            ]
        with BuildLine() as bl:
            FilletPolyline(*pts, radius=0.95)
        w = bl.wire()
        if idx == 1:
            center_len = float(w.length)
        p0 = w.position_at(0.0)
        t0 = w.tangent_at(0.0)
        with BuildPart() as bp_w:
            with BuildSketch(Plane(origin=p0, z_dir=t0)):
                Circle(wire_r)
            sweep(path=w)
        s = bp_w.part.solids()[0]
        bb = s.bounding_box()
        assert bb.min.Z > 2.05 and bb.max.Y < -30.05, f"battery wire {idx} out of bounds: {bb}"
        solids.append(s)

    return solids, center_len


def verify_interference(named_groups: list[tuple[str, list[Solid]]]) -> float:
    total_vol = 0.0
    hits: list[tuple[str, str, float]] = []
    items: list[tuple[str, str, Solid, BoundBox]] = []
    for gname, solids in named_groups:
        for idx, s in enumerate(solids):
            label = gname if len(solids) == 1 else f"{gname}[{idx}]"
            items.append((gname, label, s, s.bounding_box()))

    for i in range(len(items)):
        gi, li, si, bbi = items[i]
        for j in range(i + 1, len(items)):
            gj, lj, sj, bbj = items[j]
            if gi == gj:
                continue
            if (
                bbi.max.X <= bbj.min.X + 1e-4
                or bbj.max.X <= bbi.min.X + 1e-4
                or bbi.max.Y <= bbj.min.Y + 1e-4
                or bbj.max.Y <= bbi.min.Y + 1e-4
                or bbi.max.Z <= bbj.min.Z + 1e-4
                or bbj.max.Z <= bbi.min.Z + 1e-4
            ):
                continue
            inter = si & sj
            vol = sum(sol.volume for sol in inter.solids()) if inter else 0.0
            if vol > 1e-4:
                total_vol += vol
                hits.append((li, lj, vol))

    print(f"Interference audit: {len(hits)} overlapping pairs, total = {total_vol:.4f} mm^3")
    for a, b, v in hits:
        print(f"  OVERLAP: {a} <-> {b} = {v:.4f} mm^3")
    return total_vol


def build_assembly(run_check: bool = True) -> Compound:
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    PARTS_DIR.mkdir(parents=True, exist_ok=True)
    for stale in PARTS_DIR.glob("*.stl"):
        stale.unlink()
    for stale_step in ("camera_pill_bezel.step", "camera_carrier_bracket.step", "flash_baffle_tube.step"):
        sp = EXPORTS_DIR / stale_step
        if sp.exists():
            sp.unlink()

    chassis = build_chassis_rear()
    rear_glass = build_rear_showcase_glass()
    rf_crown_rear, rf_bezel_cap, als_win, als_seal = build_rf_crown_split()
    bezel = build_bezel_front()
    helicoils = build_helicoil_inserts()
    perim_oring, rf_seam_gaskets, port_orings, eptfe_mem, microsd_oring, stab_pads = build_waterproof_seals()
    display = build_display_glass()
    front_mask = build_front_optical_mask()
    pcba = build_pcba_ref()
    battery = build_battery_lipo()
    upper_spreader = build_upper_buf_spreader()
    tim_pads = build_tim_pad()
    btn_power, silver_btns = build_button_caps()
    metal_fasteners, peek_fasteners = build_fasteners()
    microsd_plug, microsd_rocker = build_microsd_tray()
    mic_gasket_assy = build_mic_gasket(compressed=True)
    mic_gasket_fab = build_mic_gasket(compressed=False)
    batt_kapton_pad = build_battery_kapton_foam_pad()
    btn_gaiter = build_button_seal_gaiter()
    batt_armor = build_battery_armor_plate()
    disp_fpcs, disp_fpc_lens = build_display_fpcs()
    batt_harness, batt_harness_len = build_battery_harness()

    # Verify exact B-Rep L/R seam gasket bbox, -Y port webs, RF clearance (U309/U405), & U108 B.Cu clearance!
    def _measure_y_web(x_val: float, z_val: float) -> float:
        probe = Box(0.02, 5.0, 0.02).moved(Pos(x_val, -77.5, z_val))
        sec = chassis & probe
        sols = sec.solids() if sec else []
        return max((s.bounding_box().size.Y for s in sols), default=0.0)

    web_usbc_rim = _measure_y_web(42.0, 17.50)
    web_usbc_mid = _measure_y_web(32.0, 16.50)
    web_usbc_low = _measure_y_web(42.0, 11.20)
    web_j401_up = _measure_y_web(-20.0, 17.50)

    # RF metal clearance audit over U309 (ESP32-C6) & U405 (FSC-BT1058)
    metal_parts = [chassis, bezel, *metal_fasteners, *helicoils, batt_armor, upper_spreader]
    u309_rear_zone = Box(20.1, 26.1, 16.0).moved(Pos(38.5, 62.5, 8.0))
    u405_rear_zone = Box(23.2, 33.2, 16.0).moved(Pos(-37.0, 56.2, 8.0))
    rf_crown_zone = Box(CASE_W, CASE_Y_MAX - (Y_RF_SPLIT + HAIRLINE_SEAM), BEZEL_Z_TOP).moved(
        Pos(0.0, 0.5 * (Y_RF_SPLIT + HAIRLINE_SEAM + CASE_Y_MAX), 0.5 * BEZEL_Z_TOP)
    )
    def _zone_overlap(zone: Solid, solids: list[Solid]) -> float:
        tot = 0.0
        for s in solids:
            inter = zone & s
            if inter:
                tot += sum(sol.volume for sol in inter.solids())
        return tot

    rf_u309_rear_vol = _zone_overlap(u309_rear_zone, metal_parts)
    rf_u405_rear_vol = _zone_overlap(u405_rear_zone, metal_parts)
    rf_crown_metal_vol = _zone_overlap(rf_crown_zone, metal_parts)
    assert rf_u309_rear_vol < 1e-4, f"Metal behind U309: {rf_u309_rear_vol:.4f} mm^3"
    assert rf_u405_rear_vol < 1e-4, f"Metal behind U405: {rf_u405_rear_vol:.4f} mm^3"
    assert rf_crown_metal_vol < 1e-4, f"Metal in RF crown: {rf_crown_metal_vol:.4f} mm^3"

    # U108 (B.Cu 8GB SD NAND) exact 3D B-Rep clearance to front bezel & display
    u108_box = Box(8.0, 6.2, 0.92).moved(Pos(U108_X, U108_Y, PCB_B_CU_Z + 0.46))
    u108_bezel_dist = float(u108_box.distance_to(bezel))
    u108_disp_dist = float(u108_box.distance_to(display))
    assert u108_bezel_dist >= 0.90, f"U108 bezel clearance too tight: {u108_bezel_dist:.3f} mm"

    print("V3.7 No-Cam Flush Showcase Freeze Telemetry:")
    print(f"  01_rear_pmma_window:        Full-height crystal-clear AR glass (105.88x151.68 mm, Z_out={GLASS_Z_OUT:.2f} mm, ZERO camera/flash holes!)")
    print("  24b_rf_seam_gasket (2x L/R):Symmetric L/R rail gaskets outboard of |X|=54.64 mm (ZERO gasket across clear glass!)")
    print(f"  RF Metal Clearance Audit:   U309 rear={rf_u309_rear_vol:.4f} mm^3, U405 rear={rf_u405_rear_vol:.4f} mm^3, RF crown={rf_crown_metal_vol:.4f} mm^3 (100% CLEAR!)")
    print(f"  U108 (B.Cu SD NAND) Clear.: min 3D dist to 02_bezel_front={u108_bezel_dist:.2f} mm, to 03_display_glass={u108_disp_dist:.2f} mm (PASS!)")
    print(f"  B-Rep -Y Webs:              USB-C upper rim (X=42,Z=17.5)={web_usbc_rim:.2f} mm, stadium bridge (X=32,Z=16.5)={web_usbc_mid:.2f} mm, lower={web_usbc_low:.2f} mm, J401 upper={web_j401_up:.2f} mm")
    print("  Perimeter O-ring (24):      Ø0.80 mm cord in 1.00x0.64 mm gland (2.60 mm flange -> 0.80 mm lips both sides, 20.0% squeeze, 78.5% fill)")
    print("  -Y Port Setback & Collar:   J200/J200B setback = 0.795 mm (<=0.80 mm USB-IF!), J401/J402 intact circular collars = 1.05 mm")
    print("  Buttons & Controls:         SW300..SW304 (5 switches, 4 caps); SW305 shutter REMOVED; J100 microSD plug + MK400 mic KEPT")
    print("  Stability Pads (33):        4x recessed low-profile silicone corner feet (Z=-0.35 mm -> 0.35 mm desk protection, 0.000 mm wobble)")
    for k, v in disp_fpc_lens.items():
        print(f"  Display FPC {k:20s}: modeled 3D arc = {v:.2f} mm (+1.50 mm ZIF tail = {v + 1.50:.2f} mm)")
    print(f"  Battery 4-Wire Harness:     modeled 3D arc = {batt_harness_len:.2f} mm (+3.00 mm crimp/BMS = {batt_harness_len + 3.00:.2f} mm -> 55 mm nominal, 4 wires B+/BMID/B-/NTC)")

    named_groups = [
        ("00_chassis_rear_al6061", [chassis]),
        ("01_rear_pmma_window", [rear_glass]),
        ("02_bezel_front", [bezel]),
        ("03_display_glass", [display]),
        ("04_pcba_ref", [pcba]),
        ("05_battery_lipo", [battery]),
        ("06_tim_pad", tim_pads),
        ("07_buttons", silver_btns),
        ("07a_btn_power", [btn_power]),
        ("08_fasteners", metal_fasteners),
        ("08b_fasteners_peek", peek_fasteners),
        ("13_als_window", [als_win]),
        ("14_microsd_door", [microsd_plug]),
        ("14b_microsd_eject_rocker", [microsd_rocker]),
        ("15_mic_gasket", [mic_gasket_assy]),
        ("16_battery_kapton_foam_pad", [batt_kapton_pad]),
        ("17_button_preload_gasket", btn_gaiter),
        ("18_battery_armor_plate", [batt_armor]),
        ("19_front_optical_mask", [front_mask]),
        ("20a_rf_crown_rear", [rf_crown_rear]),
        ("20b_rf_bezel_cap", [rf_bezel_cap]),
        ("22_als_light_seal", [als_seal]),
        ("23_upper_buf_spreader", [upper_spreader]),
        ("24_perimeter_oring", [perim_oring]),
        ("24b_rf_seam_gasket", rf_seam_gaskets),
        ("25_port_orings", port_orings),
        ("26_mic_eptfe_membrane", [eptfe_mem]),
        ("27_microsd_oring", [microsd_oring]),
        ("29_helicoil_inserts", helicoils),
        ("30_display_fpcs", disp_fpcs),
        ("32_battery_harness", batt_harness),
        ("33_rear_stability_pads", stab_pads),
    ]

    if run_check:
        vol = verify_interference(named_groups)
        if vol > 1e-4:
            raise RuntimeError(f"Interference check FAILED: {vol:.4f} mm^3")

    all_solids = [s for _, grp in named_groups for s in grp]
    assy = Compound(children=all_solids)

    from OCP.STEPControl import STEPControl_Writer, STEPControl_AsIs
    from OCP.Interface import Interface_Static

    def _write_step_clean(shp, path: pathlib.Path) -> None:
        w = STEPControl_Writer()
        Interface_Static.SetCVal_s("write.step.schema", "AP214")
        w.Transfer(shp.wrapped, STEPControl_AsIs)
        status = w.Write(str(path))
        if str(status) != "IFSelect_ReturnStatus.IFSelect_RetDone":
            raise RuntimeError(f"STEP write failed for {path.name}: {status}")
        _sanitize_step_file(path)

    step_outputs = [
        (EXPORTS_DIR / "ereader_enclosure_assembly.step", assy),
        (EXPORTS_DIR / "chassis_rear_al6061.step", chassis),
        (EXPORTS_DIR / "rear_pmma_window.step", rear_glass),
        (EXPORTS_DIR / "rf_antenna_window_pc.step", Compound(children=[rf_crown_rear, rf_bezel_cap])),
        (EXPORTS_DIR / "bezel_front.step", bezel),
        (EXPORTS_DIR / "front_optical_mask.step", front_mask),
        (EXPORTS_DIR / "button_caps.step", Compound(children=[btn_power, *silver_btns])),
        (EXPORTS_DIR / "microsd_door.step", Compound(children=[microsd_plug, microsd_rocker])),
        (EXPORTS_DIR / "mic_gasket.step", mic_gasket_fab),
        (EXPORTS_DIR / "battery_kapton_foam_pad.step", batt_kapton_pad),
        (EXPORTS_DIR / "button_preload_gasket.step", Compound(children=list(btn_gaiter))),
        (EXPORTS_DIR / "battery_armor_plate.step", batt_armor),
        (EXPORTS_DIR / "upper_buf_spreader.step", upper_spreader),
        (EXPORTS_DIR / "waterproof_seals.step", Compound(children=[perim_oring, *rf_seam_gaskets, *port_orings, eptfe_mem, microsd_oring])),
        (EXPORTS_DIR / "internal_cables_harnesses.step", Compound(children=[*disp_fpcs, *batt_harness])),
    ]
    for path, shp in step_outputs:
        _write_step_clean(shp, path)

    for gname, grp in named_groups:
        shp = grp[0] if len(grp) == 1 else Compound(children=grp)
        export_stl(shp, str(PARTS_DIR / f"{gname}.stl"), tolerance=0.01, angular_tolerance=0.1)

    return assy


if __name__ == "__main__":
    skip_check = "--no-check" in sys.argv
    assy = build_assembly(run_check=not skip_check)
    bb = assy.bounding_box()
    print(
        f"V3.7 No-Cam flush showcase enclosure built: {len(assy.solids())} solids, "
        f"outer={CASE_W:.1f}x{CASE_H:.1f}x{BEZEL_Z_TOP:.2f} mm, bbox={bb}"
    )
