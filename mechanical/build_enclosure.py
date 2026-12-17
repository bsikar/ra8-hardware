"""Parametric B-Rep mechanical enclosure assembly (V2.7 "Questyle Sigma" Clear-Back) for RA8P1 E-Reader + DAP.

Builds the complete V2.7 19-part multi-body enclosure in Build123d + bd_warehouse, derived
1:1 from KiCad PCB datums in ``pcb_mechanical_envelope.json`` under rigid 3D
transform Ry(180 deg) (F.Cu facing -Z rear at Z=16.00 mm, B.Cu facing +Z front
at Z=17.60 mm):
  00 - chassis_rear_al6061 : CNC bead-blasted satin silver 6061-T6 aluminum perimeter unibody (Y=-82.0..+63.5),
                             wall-anchored thermal bridges, SJ-43516 bore (Z=13.45), flush microSD bay & MK400 pinhole
  01 - rf_window_pc        : Seamless vapor-polished crystal-clear CNC PMMA rear showcase window + 360-deg top RF crown
  02 - bezel_front         : Front CNC bead-blasted satin silver 6061-T6 display bezel & midframe (Y=-82.0..+63.5)
  03 - display_glass       : Laminated 6.0" E Ink ED060KHE + TT21100 display (DISP_CY=-6.2)
  04 - pcba_ref            : 8-layer PCBA reference solid + major component envelopes (incl. J304 7.7mm, SJ-43516, K404)
  05 - battery_lipo        : 2S1P 3500 mAh LiPo battery pack (86 x 62 x 8.5 mm, Z=2.00..10.50, Y=[-32.0, +30.0])
  06 - tim_pad             : 1.0 mm silicone TIM pads bridging wall-anchored thermal bridges to U433..U436, U437, U213
  07 - buttons             : 5x flagship CNC 6061 aluminum blind-tactile caps (0.08mm slip-fit, SW300..SW304)
  08 - fasteners           : 4x M2.5 ISO 1580 PanHead (PCB) + 6x flush M2.0 ISO 14581 CSK (bezel)
  09 - camera_barrel       : Restored sculpted 33x18mm chamfered anodized Al6061 top-left camera/flash pill + optical baffle
  10 - camera_optic        : Recessed multi-coated sapphire-blue camera optic glass (CAM_LENS +41.0,+42.0)
  11 - flash_diffuser      : D306 High-CRI frosted LED flash diffuser lens (+25.5,+42.0)
  12 - shutter_button      : Lower-right flush chamfered Camera Control pill (0.08mm slip-fit, SW305)
  13 - als_window          : Flush optical clear ALS light-pipe window over U321 OPT4001 (-19.0, +69.0)
  14 - microsd_door        : Removable flush anodized 6061-T6 side microSD access door w/ eject pinhole (+X)
  15 - mic_gasket          : Die-cut Poron/silicone acoustic seal duct coupling MK400 B.Cu port to -Y wall pinhole
  16 - battery_kapton_foam_pad : Safety #9 86x62x0.8mm Poron+Kapton puncture/swell barrier (Z=10.50..11.30)
  17 - button_preload_gasket   : 0.50mm Shore 40A silicone anti-rattle preload strip behind SW300..SW305 caps
  18 - battery_armor_plate     : 86x62x0.60mm dark-anodized CNC 6061-T6 LiPo foil shield plate (Z=1.40..2.00)

Exports sanitized fabrication STEPs (zero local host paths), full assembly STEP,
and named watertight per-solid STLs into ``mechanical/exports/parts/``.
"""

from __future__ import annotations

import json
import pathlib
import re
from build123d import *
import bd_warehouse.fastener as bdf

HERE = pathlib.Path(__file__).resolve().parent
ENV_PATH = HERE / "pcb_mechanical_envelope.json"
EXPORTS_DIR = HERE / "exports"
PARTS_DIR = EXPORTS_DIR / "parts"

ENV = json.loads(ENV_PATH.read_text(encoding="utf-8"))

# ---------------------------------------------------------------------------
# Derived V2.4 Datums from PCB & Component Envelope (mm)
# PCB Datum: Ry(180 deg) around PCB center -> F.Cu faces -Z (16.00), B.Cu +Z (17.60)
# ---------------------------------------------------------------------------
PCB_W = float(ENV["board"]["width_mm"])          # 112.0
PCB_H = float(ENV["board"]["height_mm"])         # 154.0
PCB_T = float(ENV["board"]["thickness_mm"])      # 1.6
PCB_R = float(ENV["board"]["corner_radius_mm"])  # 2.0

# Outer chassis envelope (123.0 x 172.0 x 23.30 mm)
WALL_T = 2.0
FLOOR_T = 1.8
CASE_W = 123.0     # X in [-61.5, +61.5]
CASE_H = 172.0     # Y in [-82.0, +90.0] (geometric center Y = +4.0)
CASE_CY = 4.0
CASE_R = 5.0
CAVITY_R = 3.0

# Aluminum-to-Polycarbonate 360-deg RF/ALS Radome split plane
Y_RF_SPLIT = 63.50  # Aluminum ends at +63.50; PC radome spans +63.50..+90.00
RF_LAP_W = 2.0
RF_LAP_Z = 0.90

# Vertical Z-stackup (Z = 0.00 rear outer PMMA face .. 23.30 front bezel face)
BATT_L, BATT_W, BATT_T = [float(v) for v in ENV["battery_pack"]["dimensions_mm"]]  # 86, 62, 8.5
BATT_CX, BATT_CY = [float(v) for v in ENV["battery_pack"]["cad_center_xy_mm"]]     # +2.0, -1.0
BATT_ARMOR_T = 0.60                               # dark-anodized Al6061 LiPo shield plate seated in 0.40mm PMMA pocket
BATT_ARMOR_Z_BOT = FLOOR_T - 0.40                 # 1.40 (1.40 mm PMMA wall beneath armor plate)
BATT_ARMOR_Z_TOP = BATT_ARMOR_Z_BOT + BATT_ARMOR_T  # 2.00
BATT_Z_BOT = BATT_ARMOR_Z_TOP                     # 2.00
BATT_Z_TOP = BATT_Z_BOT + BATT_T                  # 10.50 (clears C42 5.42mm @ Z=10.58; >=1.68mm swell margin above barrier!)

PCB_F_CU_Z = 16.00                                # F.Cu facing -Z (5.70 mm above battery)
PCB_B_CU_Z = PCB_F_CU_Z + PCB_T                   # 17.60 (B.Cu facing +Z)

TIM_T = float(ENV["thermal_spec"]["tim_pad_thickness_mm"])  # 1.00

Z_SPLIT = 18.90                                   # chassis-to-bezel parting plane
MIDFRAME_T = 1.60                                 # 18.90 .. 20.50 (>= 0.90 mm web above PTH/Hall reliefs)
DISP_Z_BOT = Z_SPLIT + MIDFRAME_T                 # 20.50

DISP_W, DISP_H, DISP_T = [float(v) for v in ENV["display_module"]["outline_mm"]]      # 101.8, 138.4, 1.94
DISP_ACT_W, DISP_ACT_H = [float(v) for v in ENV["display_module"]["active_area_mm"]]  # 90.584, 122.356
DISP_CX, DISP_CY = [float(v) for v in ENV["display_module"]["cad_center_xy_mm"]]      # 0.0, -6.2
DISP_Z_TOP = DISP_Z_BOT + DISP_T                  # 22.44
BEZEL_LIP_T = 0.86                                # >= 0.80 CNC min wall
BEZEL_Z_TOP = DISP_Z_TOP + BEZEL_LIP_T            # 23.30 (midline Z = 11.65 mm)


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

# 6x M2.0 perimeter case bosses (safely in aluminum zone Y <= 45.0, clear of +X SW300..305 & J100)
CASE_BOSS_XY = [
    (-58.3, 42.0),
    (-58.3, 6.0),
    (-58.3, -52.0),
    (58.3, 42.0),
    (58.3, 6.0),
    (58.3, -52.0),
]

# Rear camera & flash coordinates (V2.6 sculpted 33x18mm top-left pill bezel inset in clear PMMA backplate)
D306_X, D306_Y = [float(v) for v in OPT["D306"]["cad_xy_mm"]]  # (+25.5, +42.0)
CAM_LENS_X, CAM_LENS_Y = [
    float(v) for v in ENV.get("enclosure_v25", {}).get("camera_lens_cad_xy_mm", [41.0, D306_Y])
]  # (+41.0, +42.0), 15.5 mm pitch from D306 flash
CAM_PILL_CX, CAM_PILL_CY = 35.5, D306_Y           # (+35.5, +42.0), 33 x 18 mm R=7.0 sculpted aluminum pill
CAM_PILL_Z_BOT = -2.00                            # 2.0 mm proud sculpted anodized camera/flash pill bezel

# Clear rear showcase window opening in aluminum rear perimeter frame (5.5 mm satin silver rim)
REAR_WIN_W = 112.0                                # X in [-56.0, +56.0] (full PCB width visible!)
REAR_WIN_Y_MIN = -76.50                           # Y in [-76.50, +63.50] seamlessly merging into top RF crown
REAR_WIN_R = 3.50

# Safety #9 Battery puncture/swell barrier (86 x 62 x 0.80 mm Poron+Kapton at Z = 10.50..11.30 mm)
BATT_PAD_T = 0.80
BATT_KAPTON_T = 0.05                              # 2-mil (50 um) continuous bottom Kapton HN dielectric/puncture film
BTN_PRELOAD_T = 0.50                              # 0.50 mm Shore 40A silicone anti-rattle preload strip behind SW300..305

# Front ALS (U321 OPT4001 on B.Cu at (-19.0, +69.0)) & Hall (U322 on B.Cu at (+51.5, +5.0))
ALS_X, ALS_Y = OPT["U321"]["cad_xy_mm"]           # (-19.0, +69.0)
HALL_X, HALL_Y = OPT["U322"]["cad_xy_mm"]         # (+51.5, +5.0)

# Bottom-edge MEMS Microphone MK400 (IM73A135V01XTSA1) acoustic port venting to B.Cu (Z=17.60)
MIC_X, MIC_Y = PORTS["MK400"]["acoustic_port_cad_xy_mm"]  # (-9.82, -74.80)
MIC_Z_C = 18.25                                           # midpoint of 1.30mm B.Cu..Z_SPLIT gap

# Port Z centerlines relative to PCB_F_CU_Z = 16.00 (F.Cu facing -Z)
USBC_Z_C = PCB_F_CU_Z - 1.58                      # 14.42
JACK35_Z_C = float(PORTS["J401"].get("barrel_centerline_z_cad_mm", PCB_F_CU_Z - 2.55))  # 13.45 (SJ-43516-SMT-TR CTIA TRRS)
JACK44_Z_C = PCB_F_CU_Z - 3.48                    # 12.52
USD_Z_C = PCB_F_CU_Z - 0.95                       # 15.05
BTN_Z_C = PCB_F_CU_Z - 0.90                       # 15.10 (aligned to EVQP7A01P side-actuated plunger)


def _sanitize_step_file(step_path: pathlib.Path) -> None:
    """Scrub local absolute host paths from ISO-10303-21 FILE_NAME header."""
    txt = step_path.read_text(encoding="utf-8", errors="ignore")
    clean_name = step_path.name
    txt = re.sub(
        r"FILE_NAME\s*\(\s*'[^']*'",
        f"FILE_NAME('{clean_name}'",
        txt,
        count=1,
    )
    txt = re.sub(r"[A-Za-z]:\\[^\s'\"]+", clean_name, txt)
    step_path.write_text(txt, encoding="utf-8")


def build_chassis_rear() -> Solid:
    """V2.6 CNC bead-blasted satin silver 6061-T6 aluminum perimeter unibody (Y = -82.0 .. +63.5 mm)."""
    with BuildPart() as bp:
        # 1. Outer solid block trimmed to Y <= Y_RF_SPLIT
        with BuildSketch(Plane.XY):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(CASE_W, CASE_H, CASE_R)
        extrude(amount=Z_SPLIT)

        with BuildSketch(Plane.XY.offset(-1.0)):
            with Locations((0.0, Y_RF_SPLIT + 20.0)):
                Rectangle(CASE_W + 10.0, 40.0)
        extrude(amount=Z_SPLIT + 3.0, mode=Mode.SUBTRACT)

        # Bottom rear ergonomic chamfer (at Z=0, excluding the Y=63.50 seam edge)
        bottom_edges = bp.edges().filter_by(
            lambda e: abs(e.center().Z) < 0.05 and e.center().Y < Y_RF_SPLIT - 0.05
        )
        chamfer(bottom_edges, length=0.8)

        # 2. Inner milled pocket (2.0 mm perimeter wall, 1.8 mm rear rim, open at Y=+63.50)
        with BuildSketch(Plane.XY.offset(FLOOR_T)):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(CASE_W - 2 * WALL_T, CASE_H - 2 * WALL_T, CAVITY_R)
        extrude(amount=Z_SPLIT - FLOOR_T + 0.5, mode=Mode.SUBTRACT)

        with BuildSketch(Plane.XY.offset(FLOOR_T)):
            with Locations((0.0, Y_RF_SPLIT + 5.0)):
                Rectangle(CASE_W - 2 * WALL_T, 12.0)
        extrude(amount=Z_SPLIT - FLOOR_T + 0.5, mode=Mode.SUBTRACT)

        # 2b. V2.6 Questyle Sigma full-width clear-back showcase window opening in rear aluminum floor
        #     Leaves crisp 5.5 mm satin silver aluminum perimeter rim on -X, +X, -Y (open into Y >= +63.50)
        win_len = (Y_RF_SPLIT + 6.0) - REAR_WIN_Y_MIN
        win_cy = REAR_WIN_Y_MIN + win_len / 2.0
        with BuildSketch(Plane.XY.offset(-0.5)):
            with Locations((0.0, win_cy)):
                RectangleRounded(REAR_WIN_W, win_len, REAR_WIN_R)
        extrude(amount=FLOOR_T + 1.0, mode=Mode.SUBTRACT)

        # 3. Stepped 0.9 mm lap-joint rebate at Y = +61.50..+63.50 on outer side walls & rear rim strips
        for sx in (-1.0, 1.0):
            with BuildSketch(Plane.XY.offset(-0.2)):
                with Locations((sx * (CASE_W / 2.0 - 2.75), Y_RF_SPLIT - RF_LAP_W / 2.0 + 0.5)):
                    Rectangle(6.0, RF_LAP_W + 1.0)
            extrude(amount=RF_LAP_Z + 0.2, mode=Mode.SUBTRACT)

            with BuildSketch(Plane.XY.offset(-0.2)):
                with Locations((sx * (CASE_W / 2.0 - RF_LAP_Z / 2.0 + 0.5), Y_RF_SPLIT - RF_LAP_W / 2.0 + 0.5)):
                    Rectangle(RF_LAP_Z + 1.0, RF_LAP_W + 1.0)
            extrude(amount=Z_SPLIT + 1.0, mode=Mode.SUBTRACT)

        # 4. 2x M2.5 PCB mounting bosses in aluminum zone (MH3, MH4 at (±52.0, -73.0), Z=1.85..16.00)
        #    Anchored directly into the ±X CNC aluminum side walls via rigid integral corner ribs!
        for ref in ("MH3", "MH4"):
            bx, by = MH[ref]["cad_xy_mm"]
            sx = 1.0 if bx > 0 else -1.0
            with BuildSketch(Plane.XY.offset(FLOOR_T + 0.05)):
                with Locations((bx, by)):
                    Circle(2.9)
                # Horizontal anchor rib fusing standoff cleanly to inner ±X aluminum wall (X = ±59.5)
                rib_cx = 0.5 * (bx + sx * (CASE_W / 2.0 - WALL_T + 0.5))
                rib_w = abs(sx * (CASE_W / 2.0 - WALL_T + 0.5) - bx)
                with Locations((rib_cx, by)):
                    Rectangle(rib_w, 3.6)
            extrude(amount=PCB_F_CU_Z - (FLOOR_T + 0.05))

        # 5. 6x M2.0 perimeter case bosses (Z = FLOOR_T .. Z_SPLIT)
        for bx, by in CASE_BOSS_XY:
            with BuildSketch(Plane.XY.offset(FLOOR_T)):
                with Locations((bx, by)):
                    Circle(2.15)
            extrude(amount=Z_SPLIT - FLOOR_T)

        # 6. Wall-anchored CNC aluminum thermal bridges (conduct heat directly into ±X aluminum unibody walls
        #    while keeping K400..K404 relays, J401/J402 gold jacks, and J200 USB-C 100% visible through clear back!)
        #    Left audio bridge: -X wall (X=-59.5) -> U437 (-46.0,-26.5) & U433..U436 (-29.5,-34.9)
        with BuildSketch(Plane.XY.offset(FLOOR_T + 0.05)):
            with Locations((-38.5, -35.5)):
                RectangleRounded(42.5, 3.6, 1.0)
            with Locations((-46.0, -31.5)):
                RectangleRounded(4.8, 11.8, 1.0)
        extrude(amount=10.20 - (FLOOR_T + 0.05))

        # U433..U436 BUF634A bank pedestal (Z = 1.85 .. 13.25 -> 1.0mm TIM to 14.25 SOIC-8 bottom)
        with BuildSketch(Plane.XY.offset(FLOOR_T + 0.05)):
            with Locations((-29.5, -34.9)):
                RectangleRounded(24.0, 5.0, 1.2)
        extrude(amount=13.25 - (FLOOR_T + 0.05))

        # U437 LT8582 pedestal (Z = 1.85 .. 14.23 -> 1.0mm TIM to 15.23 DFN-24 bottom)
        u437x, u437y = THERM["U437"]["cad_xy_mm"]
        with BuildSketch(Plane.XY.offset(FLOOR_T + 0.05)):
            with Locations((u437x, u437y)):
                RectangleRounded(4.8, 7.4, 1.0)
        extrude(amount=14.23 - (FLOOR_T + 0.05))

        # Right charger bridge: +X wall (X=+59.5) passing cleanly under J201 (Z_min=9.0) -> U213 (+33.5,-36.5)
        u213x, u213y = THERM["U213"]["cad_xy_mm"]
        with BuildSketch(Plane.XY.offset(FLOOR_T + 0.05)):
            with Locations((45.5, u213y)):
                RectangleRounded(28.5, 3.6, 1.0)
        extrude(amount=6.80 - (FLOOR_T + 0.05))

        with BuildSketch(Plane.XY.offset(FLOOR_T + 0.05)):
            with Locations((u213x, u213y)):
                RectangleRounded(5.6, 4.8, 1.0)
        extrude(amount=14.10 - (FLOOR_T + 0.05))

        # 7. Drill M2.5 and M2.0 boss bores (strictly downward -Z)
        for ref in ("MH3", "MH4"):
            bx, by = MH[ref]["cad_xy_mm"]
            with BuildSketch(Plane.XY.offset(PCB_F_CU_Z - 7.5)):
                with Locations((bx, by)):
                    Circle(1.35)
            extrude(amount=7.5, mode=Mode.SUBTRACT)
        for bx, by in CASE_BOSS_XY:
            with BuildSketch(Plane.XY.offset(Z_SPLIT - 7.5)):
                with Locations((bx, by)):
                    Circle(1.10)
            extrude(amount=7.5, mode=Mode.SUBTRACT)

        # 11. Centered Bottom I/O Cutouts at Y = -82.0 mm (note bot_plane y_dir=(0,0,-1) => negate Z!)
        bot_plane = Plane(origin=(0.0, -82.0 - 1.0, 0.0), x_dir=(1, 0, 0), z_dir=(0, 1, 0))
        bot_face_plane = Plane(origin=(0.0, -82.0 - 0.1, 0.0), x_dir=(1, 0, 0), z_dir=(0, 1, 0))

        # J200 & J200B dual blind-plug USB-C through-slots + chamfered collar recesses
        for usbc_ref in ("J200", "J200B"):
            usbc_x = PORTS[usbc_ref]["cad_xy_mm"][0]  # +42.0 (Port A), +22.0 (Port B)
            with BuildSketch(bot_plane):
                with Locations((usbc_x, -USBC_Z_C)):
                    RectangleRounded(9.4, 3.6, 1.5)
            extrude(amount=WALL_T + 4.0, mode=Mode.SUBTRACT)
            with BuildSketch(bot_face_plane):
                with Locations((usbc_x, -USBC_Z_C)):
                    RectangleRounded(12.6, 6.6, 2.0)
            extrude(amount=0.7, mode=Mode.SUBTRACT)

        # J401 3.5mm TRS bore + recessed chamfered bezel collar
        j35_x = PORTS["J401"]["cad_xy_mm"][0]        # -20.0
        with BuildSketch(bot_plane):
            with Locations((j35_x, -JACK35_Z_C)):
                Circle(3.2)
        extrude(amount=WALL_T + 4.0, mode=Mode.SUBTRACT)
        with BuildSketch(bot_face_plane):
            with Locations((j35_x, -JACK35_Z_C)):
                Circle(4.2)
        extrude(amount=0.6, mode=Mode.SUBTRACT)
        with Locations((j35_x, -82.0 + 0.2, JACK35_Z_C)):
            Cone(bottom_radius=4.6, top_radius=4.2, height=0.45, rotation=(-90, 0, 0), mode=Mode.SUBTRACT)

        # J402 4.4mm Pentaconn bore + recessed chamfered bezel collar
        j44_x = PORTS["J402"]["cad_xy_mm"][0]        # -40.0
        with BuildSketch(bot_plane):
            with Locations((j44_x, -JACK44_Z_C)):
                Circle(4.1)
        extrude(amount=WALL_T + 4.0, mode=Mode.SUBTRACT)
        with BuildSketch(bot_face_plane):
            with Locations((j44_x, -JACK44_Z_C)):
                Circle(5.2)
        extrude(amount=0.6, mode=Mode.SUBTRACT)
        with Locations((j44_x, -82.0 + 0.2, JACK44_Z_C)):
            Cone(bottom_radius=5.6, top_radius=5.2, height=0.45, rotation=(-90, 0, 0), mode=Mode.SUBTRACT)

        # MK400 MEMS Microphone Ø1.0 mm CNC acoustic pinhole on bottom -Y wall at (-9.82, -82.00, 18.25)
        with BuildSketch(bot_plane):
            with Locations((MIC_X, -MIC_Z_C)):
                Circle(0.50)
        extrude(amount=WALL_T + 3.0, mode=Mode.SUBTRACT)
        with Locations((MIC_X, -82.0 + 0.12, MIC_Z_C)):
            Cone(bottom_radius=0.72, top_radius=0.50, height=0.25, rotation=(-90, 0, 0), mode=Mode.SUBTRACT)

        # 12. Right (+X) wall cutouts: V2.5 phone-style flush microSD bay + recessed EVQP7A01P button channel + SW300..SW305 slots
        usd_y = PORTS["J100"]["cad_xy_mm"][1]        # +19.0
        # Outer precision stadium pocket (18.4 x 4.6 mm, 1.10 mm deep) for flush anodized microSD door
        with BuildSketch(Plane.YZ.offset(CASE_W / 2.0 - 1.10)):
            with Locations((usd_y, USD_Z_C)):
                RectangleRounded(18.4, 4.6, 2.0)
        extrude(amount=1.60, mode=Mode.SUBTRACT)
        # Subtle exterior micro-chamfer rim around microSD access bay (0.25 mm deep, 18.9 x 5.1 mm)
        with BuildSketch(Plane.YZ.offset(CASE_W / 2.0 - 0.25)):
            with Locations((usd_y, USD_Z_C)):
                RectangleRounded(18.9, 5.1, 2.2)
        extrude(amount=0.60, mode=Mode.SUBTRACT)
        # Inner push-push microSD card through-slot (14.8 x 2.6 mm through remaining 0.90 mm wall)
        with BuildSketch(Plane.YZ.offset(CASE_W / 2.0 - WALL_T - 2.0)):
            with Locations((usd_y, USD_Z_C)):
                RectangleRounded(14.8, 2.6, 0.9)
        extrude(amount=WALL_T + 4.0, mode=Mode.SUBTRACT)

        btn_y_mid = (BTNS["SW300"]["cad_xy_mm"][1] + BTNS["SW304"]["cad_xy_mm"][1]) / 2.0  # -15.0
        with BuildSketch(Plane.YZ.offset(CASE_W / 2.0 - 0.60)):
            with Locations((btn_y_mid, BTN_Z_C)):
                RectangleRounded(32.5, 4.4, 1.2)
        extrude(amount=1.20, mode=Mode.SUBTRACT)

        # Precision 4.40 x 2.40 mm CNC through-slots (0.08 mm per-side slip-fit for 4.24 x 2.24 mm aluminum caps!)
        for ref in ("SW300", "SW301", "SW302", "SW303", "SW304"):
            by = BTNS[ref]["cad_xy_mm"][1]
            with BuildSketch(Plane.YZ.offset(CASE_W / 2.0 - WALL_T - 2.0)):
                with Locations((by, BTN_Z_C)):
                    RectangleRounded(4.40, 2.40, 0.85)
            extrude(amount=WALL_T + 4.0, mode=Mode.SUBTRACT)

        # Lower-right flush chamfered Camera Control / Photo Shutter pill pocket + 0.08mm slip-fit slot (SW305)
        sh_y = BTNS["SW305"]["cad_xy_mm"][1]         # -61.5
        with BuildSketch(Plane.YZ.offset(CASE_W / 2.0 - 0.60)):
            with Locations((sh_y, BTN_Z_C)):
                RectangleRounded(12.6, 4.4, 1.8)
        extrude(amount=1.20, mode=Mode.SUBTRACT)
        with BuildSketch(Plane.YZ.offset(CASE_W / 2.0 - WALL_T - 2.0)):
            with Locations((sh_y, BTN_Z_C)):
                RectangleRounded(10.00, 2.40, 1.05)
        extrude(amount=WALL_T + 4.0, mode=Mode.SUBTRACT)

    assert len(bp.part.solids()) == 1, f"Expected 1 chassis solid, got {len(bp.part.solids())}"
    return bp.part.solids()[0]


def build_rf_window() -> tuple[Solid, Solid]:
    """V2.6 Seamless vapor-polished crystal-clear CNC PMMA rear showcase window + 360-deg top RF crown + ALS window."""
    with BuildPart() as bp:
        # 1. Full 360-deg top RF crown trimmed to Y >= Y_RF_SPLIT
        with BuildSketch(Plane.XY):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(CASE_W, CASE_H, CASE_R)
        extrude(amount=BEZEL_Z_TOP)

        with BuildSketch(Plane.XY.offset(-1.0)):
            with Locations((0.0, Y_RF_SPLIT - 100.0)):
                Rectangle(CASE_W + 10.0, 200.0)
        extrude(amount=BEZEL_Z_TOP + 2.0, mode=Mode.SUBTRACT)

        # Hollow inner radome cavity (2.0 mm perimeter wall, 1.8 mm rear floor, 1.8 mm front cap)
        with BuildSketch(Plane.XY.offset(FLOOR_T)):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(CASE_W - 2 * WALL_T, CASE_H - 2 * WALL_T, CAVITY_R)
        extrude(amount=(BEZEL_Z_TOP - FLOOR_T) - FLOOR_T, mode=Mode.SUBTRACT)

        with BuildSketch(Plane.XY.offset(FLOOR_T)):
            with Locations((0.0, Y_RF_SPLIT + 2.0)):
                Rectangle(CASE_W - 2 * WALL_T, 8.0)
        extrude(amount=(BEZEL_Z_TOP - FLOOR_T) - FLOOR_T, mode=Mode.SUBTRACT)

        # 2. Match outer top/rear chamfers strictly on Y > Y_RF_SPLIT
        bot_edges = bp.edges().filter_by(
            lambda e: abs(e.center().Z) < 0.05 and e.center().Y > Y_RF_SPLIT + 0.05
        )
        if bot_edges:
            chamfer(bot_edges, length=0.8)
        top_edges = bp.edges().filter_by(
            lambda e: abs(e.center().Z - BEZEL_Z_TOP) < 0.05 and e.center().Y > Y_RF_SPLIT + 0.05
        )
        if top_edges:
            chamfer(top_edges, length=0.7)

        # 2b. V2.6 Questyle Sigma crystal-clear rear showcase backplate seamlessly fused to top RF crown!
        #     Spans X=[-55.95, +55.95] (0.05mm slip clearance to aluminum rim), Y=[-76.45, +64.50], Z=[0.00, 1.80]
        win_w_clr = REAR_WIN_W - 0.10                 # 111.90 mm
        win_y_min_clr = REAR_WIN_Y_MIN + 0.05         # -76.45 mm
        win_y_max_clr = Y_RF_SPLIT + 1.50             # overlaps seamlessly into top crown floor
        win_len_clr = win_y_max_clr - win_y_min_clr
        win_cy_clr = 0.5 * (win_y_min_clr + win_y_max_clr)
        with BuildSketch(Plane.XY):
            with Locations((0.0, win_cy_clr)):
                RectangleRounded(win_w_clr, win_len_clr, REAR_WIN_R - 0.05)
        extrude(amount=FLOOR_T)

        # 3. Stepped 0.9 mm outer lap-joint flange on outer ±X rim & side walls seating flush into aluminum rebate
        for sx in (-1.0, 1.0):
            with BuildSketch(Plane.XY):
                with Locations((sx * (CASE_W / 2.0 - 2.75), Y_RF_SPLIT - (RF_LAP_W - 1.0) / 2.0)):
                    Rectangle(5.4, RF_LAP_W + 1.0)
            extrude(amount=RF_LAP_Z)

            with BuildSketch(Plane.XY):
                with Locations((sx * (CASE_W / 2.0 - RF_LAP_Z / 2.0), Y_RF_SPLIT - (RF_LAP_W - 1.0) / 2.0)):
                    Rectangle(RF_LAP_Z, RF_LAP_W + 1.0)
            extrude(amount=BEZEL_Z_TOP)

            with BuildSketch(Plane.XY.offset(Z_SPLIT)):
                with Locations((sx * 56.9, 62.6)):
                    Rectangle(3.8, 1.8)
            extrude(amount=1.40)
            with BuildSketch(Plane.XY.offset(Z_SPLIT)):
                with Locations((sx * 56.9, 64.5)):
                    Rectangle(3.8, 2.0)
            extrude(amount=(BEZEL_Z_TOP - Z_SPLIT) - 0.80)

        # 3b. Precision through-aperture in clear PMMA rear showcase window for sculpted 33x18mm camera/flash pill
        with BuildSketch(Plane.XY.offset(-0.5)):
            with Locations((CAM_PILL_CX, CAM_PILL_CY)):
                RectangleRounded(33.2, 18.2, 7.1)
        extrude(amount=FLOOR_T + 1.0, mode=Mode.SUBTRACT)

        # 3c. Precision 0.40mm inner locating pocket on clear PMMA inside face seating 18_battery_armor_plate (Z=1.40..2.00)
        with BuildSketch(Plane.XY.offset(BATT_ARMOR_Z_BOT)):
            with Locations((BATT_CX, BATT_CY)):
                RectangleRounded(BATT_L + 0.20, BATT_W + 0.20, 2.6)
        extrude(amount=FLOOR_T - BATT_ARMOR_Z_BOT + 0.2, mode=Mode.SUBTRACT)

        # 4. 2x M2.5 PCB mounting bosses in RF zone (MH1, MH2 at Y=+73.0, Z=1.80..16.00)
        for ref in ("MH1", "MH2"):
            bx, by = MH[ref]["cad_xy_mm"]
            with BuildSketch(Plane.XY.offset(FLOOR_T)):
                with Locations((bx, by)):
                    Circle(2.9)
            extrude(amount=PCB_F_CU_Z - FLOOR_T)
            with BuildSketch(Plane.XY.offset(PCB_F_CU_Z - 7.5)):
                with Locations((bx, by)):
                    Circle(1.35)
            extrude(amount=7.5, mode=Mode.SUBTRACT)

        # 5. V2.4 Front optical aperture for U321 OPT4001 ALS at (-19.0, +69.0) through front radome cap
        with BuildSketch(Plane.XY.offset(BEZEL_Z_TOP - FLOOR_T - 0.5)):
            with Locations((ALS_X, ALS_Y)):
                Circle(1.25)
        extrude(amount=FLOOR_T + 1.0, mode=Mode.SUBTRACT)
        with Locations((ALS_X, ALS_Y, BEZEL_Z_TOP - 0.35)):
            Cone(bottom_radius=1.25, top_radius=1.60, height=0.40, align=(Align.CENTER, Align.CENTER, Align.MIN), mode=Mode.SUBTRACT)

    # Clear optical polycarbonate light-pipe/window insert seated flush in U321 ALS aperture
    with BuildPart() as bp_als:
        with Locations((ALS_X, ALS_Y, BEZEL_Z_TOP - FLOOR_T)):
            Cylinder(radius=1.20, height=FLOOR_T - 0.05, align=(Align.CENTER, Align.CENTER, Align.MIN))
        # Inner retention shoulder seating flush on underside of front radome cap
        with Locations((ALS_X, ALS_Y, BEZEL_Z_TOP - FLOOR_T - 0.55)):
            Cylinder(radius=1.90, height=0.55, align=(Align.CENTER, Align.CENTER, Align.MIN))

    assert len(bp.part.solids()) == 1, f"Expected 1 RF radome solid, got {len(bp.part.solids())}"
    return bp.part.solids()[0], bp_als.part.solids()[0]


def build_bezel_front() -> Solid:
    """Front CNC 6061-T6 aluminum display bezel & midframe (Y = -82.0 .. +63.5 mm) + Hall pocket."""
    with BuildPart() as bp2:
        # 1. Main bezel plate trimmed to Y <= Y_RF_SPLIT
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
        chamfer(top_edges, length=0.7)

        # Side-wall outer lap rebate
        for sx in (-1.0, 1.0):
            with BuildSketch(Plane.XY.offset(Z_SPLIT - 0.2)):
                with Locations((sx * (CASE_W / 2.0 - RF_LAP_Z / 2.0 + 0.5), Y_RF_SPLIT - RF_LAP_W / 2.0 + 0.5)):
                    Rectangle(RF_LAP_Z + 1.0, RF_LAP_W + 1.0)
            extrude(amount=BEZEL_Z_TOP - Z_SPLIT + 0.4, mode=Mode.SUBTRACT)

        # Corner locking pockets for rf_window_pc tabs
        for sx in (-1.0, 1.0):
            with BuildSketch(Plane.XY.offset(Z_SPLIT - 0.1)):
                with Locations((sx * 56.9, 62.5)):
                    Rectangle(4.4, 2.4)
            extrude(amount=1.70, mode=Mode.SUBTRACT)

        # 2. Stepped alignment tongue (Z = Z_SPLIT - 1.0 .. Z_SPLIT)
        with BuildSketch(Plane.XY.offset(Z_SPLIT - 1.0)):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(CASE_W - 2 * WALL_T - 0.5, CASE_H - 2 * WALL_T - 0.5, CAVITY_R - 0.2)
        extrude(amount=1.0)

        with BuildSketch(Plane.XY.offset(Z_SPLIT - 1.2)):
            with Locations((0.0, Y_RF_SPLIT - RF_LAP_W - 0.2 + 20.0)):
                Rectangle(CASE_W, 40.0)
        extrude(amount=1.4, mode=Mode.SUBTRACT)

        with BuildSketch(Plane.XY.offset(Z_SPLIT - 1.2)):
            with Locations((0.0, CASE_CY)):
                RectangleRounded(CASE_W - 2 * WALL_T - 3.3, CASE_H - 2 * WALL_T - 3.3, 2.0)
        extrude(amount=1.4, mode=Mode.SUBTRACT)

        for bx, by in CASE_BOSS_XY:
            with BuildSketch(Plane.XY.offset(Z_SPLIT - 1.5)):
                with Locations((bx, by)):
                    Circle(2.5)
            extrude(amount=1.5, mode=Mode.SUBTRACT)

        # Underside relief pockets for MH3/MH4 M2.5 PanHead screws
        for ref in ("MH3", "MH4"):
            bx, by = MH[ref]["cad_xy_mm"]
            with BuildSketch(Plane.XY.offset(Z_SPLIT - 0.5)):
                with Locations((bx, by)):
                    Circle(2.8)
            extrude(amount=1.00, mode=Mode.SUBTRACT)

        # Underside relief pockets for B.Cu PTH leads (J201, J401, J402) + U322 Hall (+51.5, +5.0)
        j201x, j201y = MAJ["J201"]["cad_xy_mm"]
        for rx, ry, rw, rh in (
            (j201x, j201y, 13.5, 7.2),
            (-20.0, -72.0, 12.0, 12.0),
            (-40.0, -70.0, 12.0, 16.0),
            (HALL_X, HALL_Y, 4.4, 4.4),
        ):
            with BuildSketch(Plane.XY.offset(Z_SPLIT - 0.5)):
                with Locations((rx, ry)):
                    RectangleRounded(rw, rh, 1.0)
            extrude(amount=1.20, mode=Mode.SUBTRACT)

        # V2.5 acoustic pass-through notch in -Y alignment tongue for MK400 Poron mic gasket (X=-9.82, Z=17.6..18.9)
        with BuildSketch(Plane.XY.offset(Z_SPLIT - 1.2)):
            with Locations((MIC_X, -79.0)):
                Rectangle(3.8, 3.6)
        extrude(amount=1.30, mode=Mode.SUBTRACT)

        # 3. Stepped pocket for ED060KHE + TT21100 display (101.8 x 138.4 x 1.94 mm, DISP_CY=-6.2)
        with BuildSketch(Plane.XY.offset(DISP_Z_BOT)):
            with Locations((DISP_CX, DISP_CY)):
                RectangleRounded(DISP_W, DISP_H, 1.0)
            with Locations((DISP_CX, 63.0)):
                Rectangle(DISP_W, 2.0)
        extrude(amount=DISP_T, mode=Mode.SUBTRACT)

        # Internal midframe relief window
        with BuildSketch(Plane.XY.offset(Z_SPLIT - 0.2)):
            with Locations((DISP_CX, DISP_CY)):
                RectangleRounded(DISP_W - 7.0, DISP_H - 7.0, 1.5)
            with Locations((DISP_CX, 61.5)):
                Rectangle(DISP_W - 7.0, 6.0)
        extrude(amount=MIDFRAME_T + 0.4, mode=Mode.SUBTRACT)

        # Viewing aperture through top bezel lip
        with BuildSketch(Plane.XY.offset(DISP_Z_TOP - 0.1)):
            with Locations((DISP_CX, DISP_CY)):
                RectangleRounded(DISP_ACT_W, DISP_ACT_H, 0.8)
        extrude(amount=BEZEL_LIP_T + 0.5, mode=Mode.SUBTRACT)

        ap_edges = bp2.edges().filter_by(
            lambda e: abs(e.center().Z - BEZEL_Z_TOP) < 0.05
            and abs(e.center().X - DISP_CX) <= DISP_ACT_W / 2.0 + 0.5
            and abs(e.center().Y - DISP_CY) <= DISP_ACT_H / 2.0 + 0.5
        )
        if ap_edges:
            chamfer(ap_edges, length=0.18)

        # 4. 6x M2.0 flush countersunk screw holes (ISO 14581 M2-0.4 on top face)
        for bx, by in CASE_BOSS_XY:
            with Locations((bx, by, BEZEL_Z_TOP)):
                CounterSinkHole(
                    radius=1.05,
                    counter_sink_radius=2.20,
                    depth=BEZEL_Z_TOP - Z_SPLIT + 0.5,
                    counter_sink_angle=90.0,
                )

    assert len(bp2.part.solids()) == 1, f"Expected 1 bezel solid, got {len(bp2.part.solids())}"
    return bp2.part.solids()[0]


def build_display_glass() -> Solid:
    """Laminated 6-inch ED060KHE + TT21100 display glass module seated in bezel pocket."""
    with BuildPart() as bp:
        with BuildSketch(Plane.XY.offset(DISP_Z_BOT)):
            with Locations((DISP_CX, DISP_CY)):
                RectangleRounded(DISP_W, DISP_H, 1.0)
        extrude(amount=DISP_T)
    return bp.part.solids()[0]


def build_pcba_ref() -> Solid:
    """8-layer PCBA reference solid (112x154x1.6 mm, F.Cu=-Z at 16.00, B.Cu=+Z at 17.60)."""
    with BuildPart() as bp:
        with BuildSketch(Plane.XY.offset(PCB_F_CU_Z)):
            RectangleRounded(PCB_W, PCB_H, PCB_R)
        extrude(amount=PCB_T)

        for ref in ("MH1", "MH2", "MH3", "MH4"):
            bx, by = MH[ref]["cad_xy_mm"]
            with Locations((bx, by, PCB_B_CU_Z + 0.2)):
                Hole(radius=1.35, depth=PCB_T + 0.5)

        # J200 & J200B dual USB-C receptacles
        for usbc_ref in ("J200", "J200B"):
            ux, uy = PORTS[usbc_ref]["cad_xy_mm"]
            with BuildSketch(Plane.XY.offset(PCB_F_CU_Z)):
                with Locations((ux, uy + 0.6)):
                    RectangleRounded(9.0, 9.8, 0.5)
            extrude(amount=-3.25)

        # J401 3.5mm CTIA TRRS (SJ-43516-SMT-TR, 5.1 mm body + protruding barrel centered at Z=13.45)
        j35x, j35y = PORTS["J401"]["cad_xy_mm"]
        with BuildSketch(Plane.XY.offset(PCB_F_CU_Z)):
            with Locations((j35x, j35y + 5.8)):
                Rectangle(9.0, 12.0)
        extrude(amount=-5.10)
        with Locations((j35x, j35y - 1.0, JACK35_Z_C)):
            Cylinder(radius=2.8, height=2.0, rotation=(90, 0, 0))

        # J402 4.4mm Pentaconn
        j44x, j44y = PORTS["J402"]["cad_xy_mm"]
        with BuildSketch(Plane.XY.offset(PCB_F_CU_Z)):
            with Locations((j44x, j44y + 9.2)):
                Rectangle(8.4, 18.6)
        extrude(amount=-6.95)
        with Locations((j44x, j44y - 1.75, JACK44_Z_C)):
            Cylinder(radius=3.4, height=3.5, rotation=(90, 0, 0))

        # J100 microSD cage
        sdx, sdy = PORTS["J100"]["cad_xy_mm"]
        with BuildSketch(Plane.XY.offset(PCB_F_CU_Z)):
            with Locations((sdx - 0.5, sdy)):
                Rectangle(16.0, 14.0)
        extrude(amount=-1.85)

        # SW300..SW305 Panasonic EVQP7A01P right-angle tactile switches (2.9 x 3.5 x 1.35 mm)
        for ref in ("SW300", "SW301", "SW302", "SW303", "SW304", "SW305"):
            sx, sy = BTNS[ref]["cad_xy_mm"]
            with BuildSketch(Plane.XY.offset(PCB_F_CU_Z)):
                with Locations((sx, sy)):
                    Rectangle(2.9, 3.5)
            extrude(amount=-1.35)

        # J300..J302 FPCs, J304 Pcam 5C (7.7 mm height clearance!), J201 Battery JST
        for ref, w_f, h_f, z_f in [
            ("J300", 20.4, 3.9, 1.8),
            ("J301", 8.4, 3.9, 1.8),
            ("J302", 6.4, 3.9, 1.8),
            ("J304", 21.1, 5.3, 7.7),
            ("J201", 12.5, 5.9, 7.0),
        ]:
            fx, fy = (FPCS[ref] if ref in FPCS else MAJ[ref])["cad_xy_mm"]
            with BuildSketch(Plane.XY.offset(PCB_F_CU_Z)):
                with Locations((fx, fy)):
                    Rectangle(w_f, h_f)
            extrude(amount=-z_f)

        # U309 ESP32-C6 & U405 FSC-BT1058 RF shields
        for ref, w_r, h_r, z_r in [("U309", 18.0, 25.0, 3.2), ("U405", 13.0, 26.9, 2.2)]:
            rx, ry = RF[ref]["cad_xy_mm"]
            with BuildSketch(Plane.XY.offset(PCB_F_CU_Z)):
                with Locations((rx, ry)):
                    Rectangle(w_r, h_r)
            extrude(amount=-z_r)

        # U1, U100, U101, K400..K404, C42, J1
        for ref, w_i, h_i, z_i in [
            ("U1", 12.5, 12.5, 1.4),
            ("U100", 12.0, 22.0, 1.2),
            ("U101", 8.0, 8.0, 1.2),
            ("K400", 6.5, 10.0, 5.2),
            ("K401", 6.5, 10.0, 5.2),
            ("K402", 6.5, 10.0, 5.2),
            ("K403", 6.5, 10.0, 5.2),
            ("K404", 6.5, 10.0, 5.2),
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

        # Thermal zone F.Cu ICs (all 8x BUF634A U429..U436, U437 LT8582, U213 BQ25798)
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
    """2S1P 3500 mAh LiPo pouch pack seated on rear floor inside battery bay."""
    with BuildPart() as bp:
        with BuildSketch(Plane.XY.offset(BATT_Z_BOT)):
            with Locations((BATT_CX, BATT_CY)):
                RectangleRounded(BATT_L, BATT_W, 2.5)
        extrude(amount=BATT_T)
        top_e = bp.edges().filter_by(lambda e: abs(e.center().Z - BATT_Z_TOP) < 0.05)
        fillet(top_e, radius=0.6)
    return bp.part.solids()[0]


def build_tim_pad() -> list[Solid]:
    """1.0 mm silicone TIM pads bridging stepped thermal boss to F.Cu hot ICs."""
    pads: list[Solid] = []
    # Pad 1: U433..U436 BUF634A bank (Z = 13.25 .. 14.25, clears battery bay & K400..K404 relays)
    with BuildPart() as bp1:
        with BuildSketch(Plane.XY.offset(13.25)):
            with Locations((-29.5, -34.9)):
                RectangleRounded(24.0, 5.0, 1.2)
        extrude(amount=TIM_T)
    pads.append(bp1.part.solids()[0])

    # Pad 2: U437 LT8582 (Z = 14.23 .. 15.23)
    u437x, u437y = THERM["U437"]["cad_xy_mm"]
    with BuildPart() as bp2:
        with BuildSketch(Plane.XY.offset(14.23)):
            with Locations((u437x, u437y)):
                RectangleRounded(4.8, 7.4, 1.0)
        extrude(amount=TIM_T)
    pads.append(bp2.part.solids()[0])

    # Pad 3: U213 BQ25798 (Z = 14.10 .. 15.10)
    u213x, u213y = THERM["U213"]["cad_xy_mm"]
    with BuildPart() as bp3:
        with BuildSketch(Plane.XY.offset(14.10)):
            with Locations((u213x, u213y)):
                RectangleRounded(5.6, 4.8, 1.0)
        extrude(amount=TIM_T)
    pads.append(bp3.part.solids()[0])

    return pads


def build_button_caps() -> list[Solid]:
    """5x flagship CNC 6061 aluminum blind-tactile caps (0.08mm slip-fit, SW300..SW304) + SW305 shutter pill."""
    caps: list[Solid] = []
    wall_x_out = CASE_W / 2.0                                # +61.50
    wall_x_in = wall_x_out - WALL_T                          # +59.50
    flange_x_start = wall_x_in - 0.80                        # +58.70
    sw_act_x = BTNS["SW300"]["cad_xy_mm"][0] + 1.55          # +55.30 (EVQP7A01P 2.2N actuator face)
    plunger_x_start = sw_act_x + BTN_PRELOAD_T               # +55.80 (preloaded via 0.50mm Shore 40A silicone strip!)

    # Blind-tactile profiles matching flagship A&K / Sony / Questyle DAP ergonomics:
    # SW300 Power: flush-protected + vertical tactile groove
    # SW301 Vol+: proud chamfered + raised tactile dome pip
    # SW302 Vol-: proud chamfered smooth flat
    # SW303/SW304 Page Prev/Next: proud contoured diamond-chamfered caps
    btn_specs = [
        ("SW300", wall_x_out - 0.05, 0.22, "groove"),
        ("SW301", wall_x_out + 0.55, 0.28, "pip"),
        ("SW302", wall_x_out + 0.55, 0.32, "flat"),
        ("SW303", wall_x_out + 0.60, 0.38, "flat"),
        ("SW304", wall_x_out + 0.60, 0.38, "flat"),
    ]

    for ref, x_tip, ch_len, feature in btn_specs:
        by = BTNS[ref]["cad_xy_mm"][1]
        with BuildPart() as bp:
            # Precision 4.24 x 2.24 mm stem/cap (0.08 mm per-side slip-fit inside 4.40 x 2.40 mm CNC wall slot)
            with BuildSketch(Plane.YZ.offset(flange_x_start)):
                with Locations((by, BTN_Z_C)):
                    RectangleRounded(4.24, 2.24, 0.78)
            extrude(amount=x_tip - flange_x_start)

            # Crisp CNC perimeter chamfer on outer fingertip face
            tip_edges = bp.edges().filter_by(lambda e: abs(e.center().X - x_tip) < 0.05)
            if tip_edges:
                chamfer(tip_edges, length=ch_len)

            if feature == "groove":
                # Recessed tactile vertical groove on Power cap (prevents accidental pocket presses)
                with BuildSketch(Plane.YZ.offset(x_tip - 0.35)):
                    with Locations((by, BTN_Z_C)):
                        Rectangle(0.85, 1.50)
                extrude(amount=0.50, mode=Mode.SUBTRACT)
            elif feature == "pip":
                # Raised CNC-machined blind-tactile locating pip on Vol+ cap (starts 0.15mm inside cap for watertight fuse)
                with BuildSketch(Plane.YZ.offset(x_tip - 0.15)):
                    with Locations((by, BTN_Z_C)):
                        Circle(0.48)
                extrude(amount=0.50)
                pip_edges = bp.edges().filter_by(lambda e: abs(e.center().X - (x_tip + 0.35)) < 0.05)
                if pip_edges:
                    fillet(pip_edges, radius=0.20)

            # Inner captive retention flange resting on inner wall face (X = +58.70 .. +59.50)
            with BuildSketch(Plane.YZ.offset(flange_x_start)):
                with Locations((by, BTN_Z_C)):
                    RectangleRounded(5.20, 3.20, 0.85)
            extrude(amount=0.80)

            # Horizontal plunger boss contacting 0.50 mm silicone anti-rattle preload strip (X = +55.80 .. +58.70)
            with BuildSketch(Plane.YZ.offset(plunger_x_start)):
                with Locations((by, BTN_Z_C)):
                    RectangleRounded(2.60, 1.40, 0.40)
            extrude(amount=flange_x_start - plunger_x_start)

        caps.append(bp.part.solids()[0])

    # SW305 flush chamfered Camera Control / Photo Shutter pill cap (0.08 mm per-side slip-fit)
    sh_y = BTNS["SW305"]["cad_xy_mm"][1]
    sh_tip = wall_x_out - 0.35                               # +61.15 recessed 0.35mm inside outer wall face
    with BuildPart() as bp_sh:
        with BuildSketch(Plane.YZ.offset(flange_x_start)):
            with Locations((sh_y, BTN_Z_C)):
                RectangleRounded(9.84, 2.24, 0.98)
        extrude(amount=sh_tip - flange_x_start)
        sh_edges = bp_sh.edges().filter_by(lambda e: abs(e.center().X - sh_tip) < 0.05)
        if sh_edges:
            chamfer(sh_edges, length=0.25)

        with BuildSketch(Plane.YZ.offset(flange_x_start)):
            with Locations((sh_y, BTN_Z_C)):
                RectangleRounded(10.80, 3.20, 0.90)
        extrude(amount=0.80)

        with BuildSketch(Plane.YZ.offset(plunger_x_start)):
            with Locations((sh_y, BTN_Z_C)):
                RectangleRounded(3.20, 1.40, 0.40)
        extrude(amount=flange_x_start - plunger_x_start)

    caps.append(bp_sh.part.solids()[0])
    return caps


def build_button_preload_gasket() -> list[Solid]:
    """Part 17: 0.50 mm Shore 40A silicone anti-rattle preload strip behind SW300..SW305 caps."""
    sw_act_x = BTNS["SW300"]["cad_xy_mm"][0] + 1.55          # +55.30 (clears EVQP7A01P body X_max=55.20)
    # Height 1.65 mm centered at Z=15.05 -> Z=[14.225, 15.875] clears PCB_F_CU_Z=16.00 cleanly by 0.125 mm!
    strip_z_c = 15.05
    strips: list[Solid] = []
    # Main 5-button preload strip (SW300..SW304: Y = -30.5 .. +0.5)
    btn_y_mid = (BTNS["SW300"]["cad_xy_mm"][1] + BTNS["SW304"]["cad_xy_mm"][1]) / 2.0
    with BuildPart() as bp1:
        with BuildSketch(Plane.YZ.offset(sw_act_x)):
            with Locations((btn_y_mid, strip_z_c)):
                RectangleRounded(31.0, 1.65, 0.45)
        extrude(amount=BTN_PRELOAD_T)
    strips.append(bp1.part.solids()[0])

    # Camera Shutter preload strip (SW305: Y = -66.5 .. -56.5)
    sh_y = BTNS["SW305"]["cad_xy_mm"][1]
    with BuildPart() as bp2:
        with BuildSketch(Plane.YZ.offset(sw_act_x)):
            with Locations((sh_y, strip_z_c)):
                RectangleRounded(10.0, 1.65, 0.45)
        extrude(amount=BTN_PRELOAD_T)
    strips.append(bp2.part.solids()[0])
    return strips


def build_battery_armor_plate() -> Solid:
    """Part 18: 86.0 x 62.0 x 0.60 mm dark-anodized CNC 6061-T6 aluminum LiPo foil shield plate (Z=1.40..2.00)."""
    with BuildPart() as bp:
        with BuildSketch(Plane.XY.offset(BATT_ARMOR_Z_BOT)):
            with Locations((BATT_CX, BATT_CY)):
                RectangleRounded(BATT_L, BATT_W, 2.5)
        extrude(amount=BATT_ARMOR_T)
        rear_edges = bp.edges().filter_by(lambda e: abs(e.center().Z - BATT_ARMOR_Z_BOT) < 0.05)
        if rear_edges:
            chamfer(rear_edges, length=0.22)
    assert len(bp.part.solids()) == 1, f"Expected 1 battery_armor_plate solid, got {len(bp.part.solids())}"
    return bp.part.solids()[0]


def build_fasteners() -> list[Solid]:
    """4x M2.5 ISO 1580 PanHead (PCB) + 6x flush M2.0 ISO 14581 CSK (top bezel face)."""
    screws: list[Solid] = []
    m25 = bdf.PanHeadScrew(size="M2.5-0.45", length=6.0, fastener_type="iso1580", simple=True)
    for ref in ("MH1", "MH2", "MH3", "MH4"):
        bx, by = MH[ref]["cad_xy_mm"]
        screws.append(m25.moved(Pos(bx, by, PCB_B_CU_Z)).solids()[0])

    m20 = bdf.CounterSunkScrew(size="M2-0.4", length=7.0, fastener_type="iso14581", simple=True)
    for bx, by in CASE_BOSS_XY:
        screws.append(m20.moved(Pos(bx, by, BEZEL_Z_TOP)).solids()[0])
    return screws


def build_camera_lens() -> list[Solid]:
    """V2.7 sculpted 33x18mm anodized Al6061 top-left camera/flash pill + RPi Cam 3 (SC1223/IMX708) cradle."""
    with BuildPart() as bp_cam:
        # 1. Sculpted 33 x 18 mm (R=7.0) anodized Al6061 camera/flash pill bezel inset in clear PMMA (Z = -2.00 .. +1.80)
        with BuildSketch(Plane.XY.offset(CAM_PILL_Z_BOT)):
            with Locations((CAM_PILL_CX, CAM_PILL_CY)):
                RectangleRounded(33.0, 18.0, 7.0)
        extrude(amount=FLOOR_T - CAM_PILL_Z_BOT)
        pill_edges = bp_cam.edges().filter_by(lambda e: abs(e.center().Z - CAM_PILL_Z_BOT) < 0.05)
        chamfer(pill_edges, length=0.50)

        # 2. Inner retention flange seating cleanly against inside face of clear PMMA (Z = +1.80 .. +2.80)
        with BuildSketch(Plane.XY.offset(FLOOR_T)):
            with Locations((CAM_PILL_CX, CAM_PILL_CY)):
                RectangleRounded(35.0, 20.0, 8.0)
        extrude(amount=1.00)

        # 3. Internal optical baffle collar isolating D306 High-CRI flash from IMX708 optics (Z = +1.80 .. +13.50)
        with BuildSketch(Plane.XY.offset(FLOOR_T)):
            with Locations((D306_X, D306_Y)):
                Circle(3.3)
        extrude(amount=11.7)

        # 4. RPi Camera Module 3 (SC1223, 25x24x11.5 mm) mounting carrier & 4x M2 standoffs (21.0 x 12.5 mm)
        with BuildSketch(Plane.XY.offset(FLOOR_T + 1.00)):
            with Locations((CAM_LENS_X, CAM_LENS_Y + 3.0)):
                RectangleRounded(24.0, 25.0, 1.5)
        extrude(amount=1.80)
        for sx in (-10.5, 10.5):
            for sy in (-6.25, 6.25):
                with BuildSketch(Plane.XY.offset(FLOOR_T + 2.80)):
                    with Locations((CAM_LENS_X + sx, CAM_LENS_Y + 3.0 + sy)):
                        Circle(1.85)
                extrude(amount=1.60)
                with BuildSketch(Plane.XY.offset(FLOOR_T + 2.80)):
                    with Locations((CAM_LENS_X + sx, CAM_LENS_Y + 3.0 + sy)):
                        Circle(0.80)
                extrude(amount=1.70, mode=Mode.SUBTRACT)

        # 5. Stepped camera optical bore (Ø12.8mm outer bevel step + Ø10.6mm sapphire optic pocket)
        with BuildSketch(Plane.XY.offset(CAM_PILL_Z_BOT - 0.1)):
            with Locations((CAM_LENS_X, CAM_LENS_Y)):
                Circle(6.4)
        extrude(amount=0.65, mode=Mode.SUBTRACT)
        with BuildSketch(Plane.XY.offset(CAM_PILL_Z_BOT - 0.1)):
            with Locations((CAM_LENS_X, CAM_LENS_Y)):
                Circle(5.3)
        extrude(amount=4.90, mode=Mode.SUBTRACT)

        # 6. Continuous Ø5.0 mm D306 flash aperture & internal optical baffle through-bore
        with BuildSketch(Plane.XY.offset(CAM_PILL_Z_BOT - 0.1)):
            with Locations((D306_X, D306_Y)):
                Circle(2.5)
        extrude(amount=16.0, mode=Mode.SUBTRACT)

    with BuildPart() as bp_optic:
        # Recessed multi-coated sapphire-blue optical glass seated cleanly inside Ø10.6mm bore
        with Locations((CAM_LENS_X, CAM_LENS_Y, -1.45)):
            Cylinder(radius=5.20, height=0.85, align=(Align.CENTER, Align.CENTER, Align.MIN))

    with BuildPart() as bp_flash:
        # Frosted High-CRI Fresnel LED flash diffuser seated cleanly inside Ø5.0mm pill aperture
        with Locations((D306_X, D306_Y, -1.50)):
            Cylinder(radius=2.35, height=3.30, align=(Align.CENTER, Align.CENTER, Align.MIN))

    assert len(bp_cam.part.solids()) == 1, f"Expected 1 camera_barrel solid, got {len(bp_cam.part.solids())}"
    return [bp_cam.part.solids()[0], bp_optic.part.solids()[0], bp_flash.part.solids()[0]]


def build_battery_kapton_foam_pad() -> Solid:
    """Part 16 (Safety #9): 86.0 x 62.0 x 0.80 mm Poron + Kapton puncture/swell barrier (Z = 10.30..11.10 mm)."""
    with BuildPart() as bp:
        # Full 86 x 62 x 0.80 mm barrier directly atop LiPo pack (Z = 10.30 .. 11.10 mm)
        with BuildSketch(Plane.XY.offset(BATT_Z_TOP)):
            with Locations((BATT_CX, BATT_CY)):
                RectangleRounded(BATT_L, BATT_W, 2.5)
        extrude(amount=BATT_PAD_T)

        # Stepped Poron cushion relief pocket over C42 (5.42 mm can) while preserving continuous 0.25 mm Kapton PI sheet
        if "C42" in MAJ:
            c42x, c42y = MAJ["C42"]["cad_xy_mm"]
            with BuildSketch(Plane.XY.offset(BATT_Z_TOP + BATT_KAPTON_T)):
                with Locations((c42x, c42y)):
                    RectangleRounded(6.6, 6.6, 1.0)
            extrude(amount=(BATT_PAD_T - BATT_KAPTON_T) + 0.1, mode=Mode.SUBTRACT)

    assert len(bp.part.solids()) == 1, f"Expected 1 battery_kapton_foam_pad solid, got {len(bp.part.solids())}"
    return bp.part.solids()[0]


def build_microsd_door() -> Solid:
    """Part 14: Phone-style removable flush anodized 6061-T6 side microSD access door w/ eject pinhole."""
    usd_y = PORTS["J100"]["cad_xy_mm"][1]          # +19.0
    wall_x_out = CASE_W / 2.0                      # +61.50
    with BuildPart() as bp:
        # Flush anodized outer plate seated in 18.4 x 4.6 x 1.10 mm stadium pocket (0.20 mm radial / 0.05 mm axial clearance)
        with BuildSketch(Plane.YZ.offset(wall_x_out - 1.05)):
            with Locations((usd_y, USD_Z_C)):
                RectangleRounded(18.0, 4.2, 1.8)
        extrude(amount=1.05)

        # Stepped inner dust-seal/retention lip plugging the 14.8 x 2.6 mm card slot (0.15 mm clearance)
        with BuildSketch(Plane.YZ.offset(wall_x_out - WALL_T - 0.10)):
            with Locations((usd_y, USD_Z_C)):
                RectangleRounded(14.5, 2.3, 0.75)
        extrude(amount=1.15)

        # SIM-eject pinhole notch (Ø0.90 mm blind bore on +Y end of door face)
        with BuildSketch(Plane.YZ.offset(wall_x_out - 0.85)):
            with Locations((usd_y + 6.8, USD_Z_C)):
                Circle(0.45)
        extrude(amount=1.20, mode=Mode.SUBTRACT)

    assert len(bp.part.solids()) == 1, f"Expected 1 microsd_door solid, got {len(bp.part.solids())}"
    return bp.part.solids()[0]


def build_mic_gasket() -> Solid:
    """Part 15: Die-cut Poron/silicone acoustic seal duct coupling MK400 B.Cu port to -Y wall Ø1.0mm pinhole."""
    # Sealed duct in 1.30 mm PCB_B_CU_Z (17.60) .. Z_SPLIT (18.90) gap, clear of walls/tongue by >=0.02 mm
    y_front = -79.96                               # seats against -Y inner chassis wall (Y=-80.00)
    y_back = MIC_Y + 1.65                          # -73.15 (surrounds MK400 port at -74.80)
    y_mid = (y_front + y_back) / 2.0
    y_len = y_back - y_front
    with BuildPart() as bp:
        # Outer Poron acoustic seal body (3.30 mm wide, Z = 17.62 .. 18.88)
        with BuildSketch(Plane.XY.offset(PCB_B_CU_Z + 0.02)):
            with Locations((MIC_X, y_mid)):
                RectangleRounded(3.30, y_len, 1.2)
        extrude(amount=(Z_SPLIT - PCB_B_CU_Z) - 0.04)

        # Vertical acoustic port cavity over MK400 Ø0.80 mm PCB NPTH (Z = 17.60 .. 18.60)
        with BuildSketch(Plane.XY.offset(PCB_B_CU_Z - 0.1)):
            with Locations((MIC_X, MIC_Y)):
                Circle(0.65)
        extrude(amount=1.00, mode=Mode.SUBTRACT)

        # Horizontal acoustic tunnel from MK400 port (-74.80) forward to -Y wall pinhole (-80.00) at Z=18.25
        bot_mic_plane = Plane(origin=(0.0, y_front - 0.2, 0.0), x_dir=(1, 0, 0), z_dir=(0, 1, 0))
        with BuildSketch(bot_mic_plane):
            with Locations((MIC_X, -MIC_Z_C)):
                RectangleRounded(1.10, 0.72, 0.25)
        extrude(amount=(MIC_Y - y_front) + 0.4, mode=Mode.SUBTRACT)

    assert len(bp.part.solids()) == 1, f"Expected 1 mic_gasket solid, got {len(bp.part.solids())}"
    return bp.part.solids()[0]


def build_assembly() -> Compound:
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    PARTS_DIR.mkdir(parents=True, exist_ok=True)

    chassis = build_chassis_rear()
    rf_win, als_win = build_rf_window()
    bezel = build_bezel_front()
    display = build_display_glass()
    pcba = build_pcba_ref()
    battery = build_battery_lipo()
    tim_pads = build_tim_pad()
    btn_caps = build_button_caps()
    fasteners = build_fasteners()
    cam_parts = build_camera_lens()
    microsd_door = build_microsd_door()
    mic_gasket = build_mic_gasket()
    batt_kapton_pad = build_battery_kapton_foam_pad()
    btn_preload = build_button_preload_gasket()
    batt_armor = build_battery_armor_plate()

    all_solids = [
        chassis,
        rf_win,
        bezel,
        display,
        pcba,
        battery,
        *tim_pads,
        *btn_caps,
        *fasteners,
        *cam_parts,
        als_win,
        microsd_door,
        mic_gasket,
        batt_kapton_pad,
        *btn_preload,
        batt_armor,
    ]
    assy = Compound(children=all_solids)

    # Export individual fabrication STEPs + full assembly STEP and scrub any local host paths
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
        (EXPORTS_DIR / "rf_antenna_window_pc.step", rf_win),
        (EXPORTS_DIR / "bezel_front.step", bezel),
        (EXPORTS_DIR / "button_caps.step", Compound(children=list(btn_caps))),
        (EXPORTS_DIR / "camera_pill_bezel.step", cam_parts[0]),
        (EXPORTS_DIR / "microsd_door.step", microsd_door),
        (EXPORTS_DIR / "mic_gasket.step", mic_gasket),
        (EXPORTS_DIR / "battery_kapton_foam_pad.step", batt_kapton_pad),
        (EXPORTS_DIR / "button_preload_gasket.step", Compound(children=list(btn_preload))),
        (EXPORTS_DIR / "battery_armor_plate.step", batt_armor),
    ]
    for path, shp in step_outputs:
        _write_step_clean(shp, path)

    # Export named per-solid STLs for Blender Cycles studio rendering (Parts 00..18)
    stl_groups = [
        ("00_chassis_rear_al6061.stl", chassis),
        ("01_rf_window_pc.stl", rf_win),
        ("02_bezel_front.stl", bezel),
        ("03_display_glass.stl", display),
        ("04_pcba_ref.stl", pcba),
        ("05_battery_lipo.stl", battery),
        ("06_tim_pad.stl", Compound(children=tim_pads)),
        ("07_buttons.stl", Compound(children=btn_caps[:5])),
        ("08_fasteners.stl", Compound(children=fasteners)),
        ("09_camera_barrel.stl", cam_parts[0]),
        ("10_camera_optic.stl", cam_parts[1]),
        ("11_flash_diffuser.stl", cam_parts[2]),
        ("12_shutter_button.stl", btn_caps[5]),
        ("13_als_window.stl", als_win),
        ("14_microsd_door.stl", microsd_door),
        ("15_mic_gasket.stl", mic_gasket),
        ("16_battery_kapton_foam_pad.stl", batt_kapton_pad),
        ("17_button_preload_gasket.stl", Compound(children=btn_preload)),
        ("18_battery_armor_plate.stl", batt_armor),
    ]
    for fname, shp in stl_groups:
        export_stl(shp, str(PARTS_DIR / fname), tolerance=0.01, angular_tolerance=0.1)

    return assy


if __name__ == "__main__":
    assy = build_assembly()
    print(f"V2.7 enclosure built: {len(assy.solids())} solids, bbox={assy.bounding_box()}")
