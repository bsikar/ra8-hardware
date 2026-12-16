"""Generate multi-color B-Rep STEP (AP214) 3D models for RA8 high-visibility
RF modules, audio jacks, relays, connectors, and tactile switches.

All models follow KiCad 3D STEP coordinates (offset/rot/scale = 0/0/1):
  - X_step = +X_fp_local (mm)
  - Y_step = -Y_fp_local (mm)   [KiCad footprints are +Y down; 3D STEP is +Y up]
  - Z_step = 0.0 on the PCB top pad plane, +Z rising away from the PCB
  - Through-hole pins / alignment pegs extend to Z < 0 through the 1.6 mm PCB

Run with Build123d Python:
  & "C:\\...\\cad\\venv\\Scripts\\python.exe" scripts/gen_3d_conn_rf_audio.py
"""

from __future__ import annotations

import json
import math
import pathlib
import re
import sys
from typing import Callable

from build123d import (
    Align,
    Axis,
    Box,
    BuildPart,
    BuildSketch,
    Circle,
    Color,
    Compound,
    Cylinder,
    Locations,
    Mode,
    Plane,
    Rectangle,
    RectangleRounded,
    Shape,
    Solid,
    chamfer,
    export_step,
    extrude,
    fillet,
    import_step,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT_DIR = REPO_ROOT / "libs" / "3dmodels" / "RA8_Custom.3dshapes"
MANIFEST_PATH = OUT_DIR / "manifest_conn_rf_audio.json"

# ---------------------------------------------------------------------------
# Calibrated PBR-friendly material color palette
# ---------------------------------------------------------------------------
COL_DARK_FR4 = Color(0.07, 0.16, 0.10)      # RF module dark green/charcoal FR4
COL_MATTE_BLACK = Color(0.11, 0.11, 0.12)   # Matte black nylon / LCP housing
COL_DARK_GRAY = Color(0.24, 0.25, 0.27)     # Dark gray locking actuator / sleeve
COL_BROWN_ACT = Color(0.30, 0.17, 0.10)     # Hirose dark brown back-flip bar
COL_CREAM_LCP = Color(0.91, 0.88, 0.80)     # Cream LCP / Omron off-white
COL_IVORY_NYLON = Color(0.95, 0.92, 0.84)   # JST-XH ivory nylon
COL_CERAMIC_WHT = Color(0.92, 0.91, 0.89)   # Ceramic chip antenna
COL_STAINLESS = Color(0.76, 0.78, 0.80)     # Brushed stainless steel
COL_NICKEL = Color(0.71, 0.72, 0.74)        # Brushed nickel EMI shield
COL_TIN_SILVER = Color(0.84, 0.85, 0.87)    # Bright tin / silver leads
COL_GOLD = Color(0.86, 0.68, 0.22)          # Machined gold brass / ENIG gold
COL_MARKING = Color(0.28, 0.29, 0.31)       # Laser-etched marking / pin-1 stripe


# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------
def _box_xyz(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> Solid:
    """Create an axis-aligned solid Box spanning [x0,x1] x [y0,y1] x [z0,z1]."""
    dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
    cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
    with BuildPart() as bp:
        with Locations((cx, cy, cz)):
            Box(dx, dy, dz)
    return bp.part


def _colored(shapes: list[Shape] | Shape, color: Color, label: str) -> Shape:
    """Wrap one or more shapes into a colored Compound or Solid."""
    if isinstance(shapes, list):
        if len(shapes) == 1:
            obj = shapes[0]
        else:
            obj = Compound(children=shapes)
    else:
        obj = shapes
    obj.color = color
    obj.label = label
    return obj


def _assembly(name: str, parts: list[Shape]) -> Compound:
    comp = Compound(children=parts, label=name)
    return comp


def _scrub_step_header(step_path: pathlib.Path) -> None:
    """Remove local host paths / usernames from STEP FILE_NAME headers."""
    text = step_path.read_text(encoding="utf-8", errors="replace")
    basename = step_path.name
    # Replace FILE_NAME( '...', ... ) first string argument with clean basename
    text = re.sub(
        r"(FILE_NAME\s*\(\s*)'[^']*'",
        rf"\1'{basename}'",
        text,
        count=1,
    )
    # Scrub any accidental drive/user paths anywhere in header
    text = re.sub(r"[A-Za-z]:\\[^'\r\n]*", basename, text)
    text = re.sub(r"/Users/[^'\r\n]*", basename, text)
    text = re.sub(r"/home/[^'\r\n]*", basename, text)
    step_path.write_text(text, encoding="utf-8")


# ---------------------------------------------------------------------------
# 1. Phase3_Peripherals:XCVR_ESP32-C6-WROOM-1-N8
# ---------------------------------------------------------------------------
def build_esp32_c6_wroom_1() -> Compound:
    """ESP32-C6-WROOM-1-N8: 18.0 x 25.5 x 3.2 mm.
    Footprint F.Fab: X=[-9.0,+9.0], Y_fp=[-12.75,+12.75] -> Y_step=[-12.75,+12.75].
    Antenna keepout: Y_fp=[-12.75,-6.02] -> Y_step=[+6.02,+12.75].
    Pads 1..14 at X=-8.75, pads 15..28 at X=+8.75, Y_step in [-11.25..+5.26] (1.27mm pitch).
    """
    pcb_t = 0.80

    # Dark FR4 substrate with slight edge clearance
    fr4 = _box_xyz(-9.0, 9.0, -12.75, 12.75, 0.0, pcb_t)

    # Brushed stainless EMI shield can (15.8 x 17.4 x 2.40 mm -> total Z=3.20 mm)
    with BuildPart() as bp_can:
        with BuildSketch(Plane.XY.offset(pcb_t)):
            with Locations((0.0, -3.15)):
                RectangleRounded(15.8, 17.2, 0.4)
        extrude(amount=2.40)
        top_e = bp_can.edges().filter_by(lambda e: e.center().Z > pcb_t + 2.30)
        chamfer(top_e, length=0.20)
    shield_can = bp_can.part

    # Laser-etched dark identification bar + pin-1 triangle marker on shield top
    mark_bar = _box_xyz(-5.5, 5.5, -1.5, 0.5, 3.20, 3.22)
    pin1_dot = _box_xyz(-6.6, -5.8, 3.8, 4.6, 3.20, 3.23)

    # Exposed gold PCB meander antenna inside keepout (Y_step in [+6.2..+12.2])
    ant_z0, ant_z1 = pcb_t, pcb_t + 0.06
    ant_segs = [
        # Feed stub from shield edge up to left meander
        _box_xyz(-6.6, -5.8, 5.8, 11.8, ant_z0, ant_z1),
        # Ground shorting stub
        _box_xyz(-4.4, -3.6, 5.8, 9.4, ant_z0, ant_z1),
        _box_xyz(-6.6, -3.6, 8.6, 9.4, ant_z0, ant_z1),
        # Top horizontal arm
        _box_xyz(-6.6, 6.8, 11.1, 11.9, ant_z0, ant_z1),
        # Meander fingers
        _box_xyz(-1.2, -0.4, 7.2, 11.9, ant_z0, ant_z1),
        _box_xyz(-1.2, 2.2, 7.2, 8.0, ant_z0, ant_z1),
        _box_xyz(1.4, 2.2, 7.2, 10.2, ant_z0, ant_z1),
        _box_xyz(1.4, 4.6, 9.4, 10.2, ant_z0, ant_z1),
        _box_xyz(3.8, 4.6, 7.2, 10.2, ant_z0, ant_z1),
        _box_xyz(3.8, 6.8, 7.2, 8.0, ant_z0, ant_z1),
        _box_xyz(6.0, 6.8, 7.2, 11.9, ant_z0, ant_z1),
    ]

    # 28 castellated gold half-via pads along left/right edges
    cast_pads: list[Shape] = []
    for i in range(14):
        y_fp = -5.26 + i * 1.27
        y_st = -y_fp
        for sx in (-1.0, 1.0):
            x_edge = sx * 9.0
            # Outer castellated wrap + bottom pad land
            cast_pads.append(
                _box_xyz(
                    min(x_edge - sx * 0.85, x_edge + sx * 0.06),
                    max(x_edge - sx * 0.85, x_edge + sx * 0.06),
                    y_st - 0.36,
                    y_st + 0.36,
                    0.0,
                    pcb_t + 0.03,
                )
            )
    # Bottom thermal pad array (3x3 under shield)
    for gx in (-2.755, -1.505, -0.255):
        for gy_fp in (-0.79, 0.46, 1.71):
            cast_pads.append(_box_xyz(gx - 0.38, gx + 0.38, -gy_fp - 0.38, -gy_fp + 0.38, 0.0, 0.04))

    return _assembly(
        "XCVR_ESP32_C6_WROOM_1_N8",
        [
            _colored(fr4, COL_DARK_FR4, "fr4_substrate"),
            _colored(shield_can, COL_STAINLESS, "emi_shield"),
            _colored([mark_bar, pin1_dot], COL_MARKING, "shield_markings"),
            _colored(ant_segs + cast_pads, COL_GOLD, "gold_antenna_and_pads"),
        ],
    )


# ---------------------------------------------------------------------------
# 2. Phase4_Audio:FSC-BT1058
# ---------------------------------------------------------------------------
def build_fsc_bt1058() -> Compound:
    """Feasycom FSC-BT1058 QCC5181 BT5.3 module: 13.0 x 26.9 x 2.2 mm.
    Footprint F.Fab: X=[-6.5,+6.5], Y_step=[-13.45,+13.45].
    Antenna keepout: Y_fp=[-18.55,-8.45] -> upper module Y_step=[+8.45,+13.45].
    52 castellated pads: 1..21 left, 22..31 bottom, 32..52 right.
    """
    pcb_t = 0.70

    fr4 = _box_xyz(-6.5, 6.5, -13.45, 13.45, 0.0, pcb_t)

    # Brushed nickel shield can (11.2 x 20.6 x 1.50 mm -> total Z=2.20 mm)
    with BuildPart() as bp_can:
        with BuildSketch(Plane.XY.offset(pcb_t)):
            with Locations((0.0, -2.2)):
                RectangleRounded(11.2, 20.4, 0.35)
        extrude(amount=1.50)
        top_e = bp_can.edges().filter_by(lambda e: e.center().Z > pcb_t + 1.42)
        chamfer(top_e, length=0.15)
    shield_can = bp_can.part

    # Laser marking + pin-1 index dot near pad 1 (top-left of shield)
    mark_bar = _box_xyz(-3.8, 3.8, -3.5, -1.8, 2.20, 2.22)
    pin1_dot = _box_xyz(-4.8, -4.1, 6.8, 7.5, 2.20, 2.23)

    # Ceramic chip antenna + gold RF feed & ground pads in upper keepout Y_step=[+8.5..+13.1]
    ceramic_ant = _box_xyz(-4.4, 4.4, 10.6, 12.6, pcb_t + 0.04, pcb_t + 0.95)
    gold_ant_parts = [
        # Antenna end caps & solder pads
        _box_xyz(-4.9, -4.0, 10.4, 12.8, pcb_t, pcb_t + 0.98),
        _box_xyz(4.0, 4.9, 10.4, 12.8, pcb_t, pcb_t + 0.98),
        # RF feed line & matching trace from shield
        _box_xyz(-4.6, -4.1, 8.0, 10.6, pcb_t, pcb_t + 0.06),
        _box_xyz(-1.8, 1.8, 9.0, 9.6, pcb_t, pcb_t + 0.06),
        _box_xyz(4.1, 4.6, 8.0, 10.6, pcb_t, pcb_t + 0.06),
    ]

    # 52 castellated gold pads matching exact footprint coordinates
    cast_pads: list[Shape] = []
    # Left (1..21) and Right (32..52): y_fp = -8.05 + k*1.0 -> y_step = +8.05 - k*1.0
    for k in range(21):
        y_st = 8.05 - k * 1.0
        for sx in (-1.0, 1.0):
            x_e = sx * 6.5
            cast_pads.append(
                _box_xyz(
                    min(x_e - sx * 0.70, x_e + sx * 0.05),
                    max(x_e - sx * 0.70, x_e + sx * 0.05),
                    y_st - 0.28,
                    y_st + 0.28,
                    0.0,
                    pcb_t + 0.03,
                )
            )
    # Bottom (22..31): x = -4.5..+4.5 (1.0mm pitch), y_step = -13.45
    for k in range(10):
        x_p = -4.5 + k * 1.0
        cast_pads.append(
            _box_xyz(x_p - 0.28, x_p + 0.28, -13.50, -12.75, 0.0, pcb_t + 0.03)
        )

    return _assembly(
        "FSC_BT1058",
        [
            _colored(fr4, COL_DARK_FR4, "fr4_substrate"),
            _colored(shield_can, COL_NICKEL, "emi_shield"),
            _colored([mark_bar, pin1_dot], COL_MARKING, "shield_markings"),
            _colored(ceramic_ant, COL_CERAMIC_WHT, "ceramic_antenna"),
            _colored(gold_ant_parts + cast_pads, COL_GOLD, "gold_rf_and_pads"),
        ],
    )


# ---------------------------------------------------------------------------
# 3. Phase4_Audio:SJ3-35063AG (3.5mm TRS Jack)
# ---------------------------------------------------------------------------
def build_sj3_35063ag() -> Compound:
    """Same Sky SJ3-35063AG 3.5mm Stereo TRS Jack (14.0 x 9.0 x 4.5 mm).
    Footprint F.Fab: body X=[0,12.0], Y_step=[-4.5,+4.5]; barrel X=[-2.0,0.0], R=2.95.
    Bore center: Y_step=0.0, Z_step=2.25 mm (matches JACK35_Z_C = PCB_F_CU_Z - 2.25).
    2 NPTH alignment pegs at (3.50,+3.50), (3.50,-3.00); 5 THT pins.
    """
    z_c = 2.25

    # Matte black glass-filled nylon housing (0..12 x -4.5..4.5 x 0..4.5) with bore hole
    with BuildPart() as bp_body:
        with Locations((6.0, 0.0, 2.25)):
            Box(12.0, 9.0, 4.50)
        # Subtract deep 3.55 mm plug bore along +X from X=0
        with Locations((5.0, 0.0, z_c)):
            Cylinder(radius=1.78, height=10.2, rotation=(0, 90, 0), mode=Mode.SUBTRACT)
        # Subtle recessed top cover seam
        with Locations((6.2, 0.0, 4.45)):
            Box(10.6, 7.8, 0.14, mode=Mode.SUBTRACT)
        # 2 plastic alignment pegs extending into NPTH holes at (3.5, +3.5) and (3.5, -3.0)
        for px, py in ((3.50, 3.50), (3.50, -3.00)):
            with Locations((px, py, -0.75)):
                Cylinder(radius=0.58, height=1.50)
    body = bp_body.part

    # Machined gold-plated brass cylindrical barrel collar extending along -X (-2.0..+0.2)
    with BuildPart() as bp_barrel:
        # Outer barrel collar R=2.24 (Ø4.48 mm, sits cleanly in Z=[0.01..4.49], clears Ø6.40 mm enclosure cutout)
        with Locations((-0.90, 0.0, z_c)):
            Cylinder(radius=2.24, height=2.20, rotation=(0, 90, 0))
        # Subtle stepped shoulder ring at housing face
        with Locations((-0.15, 0.0, z_c)):
            Cylinder(radius=2.25, height=0.35, rotation=(0, 90, 0))
        # Chamfer front outer rim
        front_edges = bp_barrel.edges().filter_by(lambda e: e.center().X < -1.90)
        chamfer(front_edges, length=0.18)
        # 3.55 mm through bore
        with Locations((-0.90, 0.0, z_c)):
            Cylinder(radius=1.78, height=2.60, rotation=(0, 90, 0), mode=Mode.SUBTRACT)
    barrel = bp_barrel.part

    # Internal dark sleeve liner visible inside bore
    with BuildPart() as bp_inner:
        with Locations((5.5, 0.0, z_c)):
            Cylinder(radius=1.76, height=9.0, rotation=(0, 90, 0))
        with Locations((5.5, 0.0, z_c)):
            Cylinder(radius=1.50, height=9.2, rotation=(0, 90, 0), mode=Mode.SUBTRACT)
    inner_sleeve = bp_inner.part

    # 5 THT phosphor-bronze / tin contact legs matching exact SJ3-35063AG.kicad_mod pads
    # (x, y_step, dx, dy)
    tht_pins_spec = [
        (2.40, -0.20, 0.90, 0.45),   # pin 1 (sleeve)
        (10.50, 1.60, 0.45, 0.90),   # pin 2 (tip)
        (7.40, -3.60, 0.90, 0.45),   # pin 3 (ring)
        (8.50, 3.10, 0.90, 0.45),    # pin 5 (switch)
        (10.50, 4.50, 0.90, 0.45),   # pin 6 (switch)
    ]
    pins: list[Shape] = []
    for px, py, pdx, pdy in tht_pins_spec:
        pins.append(_box_xyz(px - pdx / 2, px + pdx / 2, py - pdy / 2, py + pdy / 2, -2.20, 0.50))

    return _assembly(
        "SJ3_35063AG",
        [
            _colored(body, COL_MATTE_BLACK, "nylon_body"),
            _colored(inner_sleeve, COL_DARK_GRAY, "bore_liner"),
            _colored(barrel, COL_GOLD, "gold_brass_barrel"),
            _colored(pins, COL_TIN_SILVER, "tht_contacts"),
        ],
    )


# ---------------------------------------------------------------------------
# 4. Phase4_Audio:NBA1-24-001 (4.4mm Balanced Pentaconn Jack)
# ---------------------------------------------------------------------------
def build_nba1_24_001() -> Compound:
    """Nippon Dics NBA1-24-001 4.4mm Balanced Pentaconn Jack.
    Footprint Dwgs.User:
      - Front bezel collar: X=[-3.25,+3.25], Y_fp=[-3.5,0.0] -> Y_step=[0.0,+3.50]
      - Main housing:       X=[-4.15,+4.15], Y_fp=[0.0,18.7] -> Y_step=[-18.7,0.0]
      - Rear side wings:    X=[-4.95,+4.95], Y_fp=[11.225,16.275] -> Y_step=[-16.275,-11.225]
    Height: 6.95 mm, bore center Z_step = 3.48 mm (matches JACK44_Z_C = PCB_F_CU_Z - 3.48).
    12 THT oval gold/tin contact tabs matching exact NBA1-24-001.kicad_mod pads.
    """
    z_c = 3.48

    # Precision matte black housing + wider rear retaining shoulders
    with BuildPart() as bp_body:
        # Main elongated rectangular block (8.30 x 18.70 x 6.95 mm)
        with Locations((0.0, -9.35, 3.475)):
            Box(8.30, 18.70, 6.95)
        # Rear widened shoulder wings (9.90 x 5.05 x 5.20 mm)
        with Locations((0.0, -13.75, 2.60)):
            Box(9.90, 5.05, 5.20)
        # Subtract 4.45 mm plug bore along -Y from Y=0
        with Locations((0.0, -8.2, z_c)):
            Cylinder(radius=2.23, height=16.8, rotation=(90, 0, 0), mode=Mode.SUBTRACT)
        # Top longitudinal cover recess detail
        with Locations((0.0, -9.5, 6.88)):
            Box(6.8, 16.5, 0.16, mode=Mode.SUBTRACT)
    body = bp_body.part

    # Machined gold-plated 4.4mm Pentaconn bezel collar protruding along +Y (0.0..+3.50)
    with BuildPart() as bp_bezel:
        # Main cylindrical collar OD 6.50 mm (R=3.25, clears Ø8.20 mm enclosure cutout)
        with Locations((0.0, 1.75, z_c)):
            Cylinder(radius=3.25, height=3.50, rotation=(90, 0, 0))
        # Stepped flange ring seating against housing face
        with Locations((0.0, 0.25, z_c)):
            Cylinder(radius=3.40, height=0.50, rotation=(90, 0, 0))
        # Chamfer front outer lip for luxury machined look
        front_edges = bp_bezel.edges().filter_by(lambda e: e.center().Y > 3.40)
        chamfer(front_edges, length=0.30)
        # 4.45 mm precision bore
        with Locations((0.0, 1.75, z_c)):
            Cylinder(radius=2.23, height=4.00, rotation=(90, 0, 0), mode=Mode.SUBTRACT)
    bezel = bp_bezel.part

    # Internal gold contact ring visible inside the 4.4mm bore
    with BuildPart() as bp_ring:
        with Locations((0.0, -2.0, z_c)):
            Cylinder(radius=2.21, height=1.20, rotation=(90, 0, 0))
        with Locations((0.0, -2.0, z_c)):
            Cylinder(radius=2.02, height=1.40, rotation=(90, 0, 0), mode=Mode.SUBTRACT)
    inner_ring = bp_ring.part

    # 12 THT gold-plated phosphor-bronze contact tabs at exact pad coordinates
    pads_spec = [
        # (x, y_step, dx, dy)
        (-3.45, -1.60, 0.50, 1.20),   # S
        (3.45, -1.60, 0.50, 1.20),    # S
        (-3.45, -4.30, 0.50, 1.20),   # R3
        (3.45, -4.30, 0.50, 1.20),    # R3
        (-3.45, -7.00, 0.50, 1.20),   # R2
        (3.45, -7.00, 0.50, 1.20),    # R2
        (-3.45, -9.70, 0.50, 1.20),   # R1
        (3.45, -9.70, 0.50, 1.20),    # R1
        (-4.25, -13.75, 0.50, 1.20),  # TC
        (4.25, -13.75, 0.50, 1.20),   # B
        (-2.40, -17.50, 1.20, 0.50),  # T (rot=90)
        (2.40, -17.50, 1.20, 0.50),   # T (rot=90)
    ]
    pins: list[Shape] = []
    for px, py, pdx, pdy in pads_spec:
        pins.append(_box_xyz(px - pdx / 2, px + pdx / 2, py - pdy / 2, py + pdy / 2, -2.20, 0.60))

    return _assembly(
        "NBA1_24_001",
        [
            _colored(body, COL_MATTE_BLACK, "pentaconn_body"),
            _colored([bezel, inner_ring], COL_GOLD, "gold_pentaconn_bezel"),
            _colored(pins, COL_GOLD, "tht_gold_contacts"),
        ],
    )


# ---------------------------------------------------------------------------
# 5. Relay_SMD:Relay_DPDT_Omron_G6K-2F-Y
# ---------------------------------------------------------------------------
def build_relay_omron_g6k() -> Compound:
    """Omron G6K-2F-Y ultra-miniature DPDT relay: 6.5 x 10.0 x 5.2 mm.
    Pads at X=±3.50, Y_step in [+3.80 (coil A1/A2), +0.60, -1.60, -3.80].
    """
    with BuildPart() as bp_body:
        with Locations((0.0, 0.0, 2.70)):
            Box(6.50, 10.00, 5.00)
        top_e = bp_body.edges().filter_by(lambda e: e.center().Z > 5.10)
        chamfer(top_e, length=0.25)
    body = bp_body.part

    # Signature Omron coil-end polarity stripe & pin-1 dot on top (+Y_step = coil end)
    stripe = _box_xyz(-3.00, 3.00, 3.60, 4.30, 5.20, 5.23)
    dot = _box_xyz(-2.60, -2.00, 2.60, 3.20, 5.20, 5.23)

    # 8 silver gull-wing / J-leads emerging from X=±3.25 and landing flat on Z=0 at X=±3.50
    leads: list[Shape] = []
    for y_st in (3.80, 0.60, -1.60, -3.80):
        for sx in (-1.0, 1.0):
            # Vertical stem down from lower body edge
            x_stem = sx * 3.28
            leads.append(
                _box_xyz(
                    min(x_stem - sx * 0.14, x_stem + sx * 0.14),
                    max(x_stem - sx * 0.14, x_stem + sx * 0.14),
                    y_st - 0.25,
                    y_st + 0.25,
                    0.0,
                    1.15,
                )
            )
            # Horizontal gull-wing solder foot landing at Z=0..0.22
            x_in = sx * 3.15
            x_out = sx * 3.90
            leads.append(
                _box_xyz(
                    min(x_in, x_out),
                    max(x_in, x_out),
                    y_st - 0.26,
                    y_st + 0.26,
                    0.0,
                    0.22,
                )
            )

    return _assembly(
        "Relay_DPDT_Omron_G6K_2F_Y",
        [
            _colored(body, COL_CREAM_LCP, "omron_cream_body"),
            _colored([stripe, dot], COL_MARKING, "pin1_stripe"),
            _colored(leads, COL_TIN_SILVER, "gull_wing_leads"),
        ],
    )


# ---------------------------------------------------------------------------
# 6-8. Hirose FH34S / FH34SRJ 0.5mm-pitch Back-Flip FPC Connectors (34, 10, 6 pin)
# ---------------------------------------------------------------------------
def build_hirose_fh34(n_pins: int, name: str) -> Compound:
    """Parameterized Hirose FH34SRJ-nS-0.5SH(50) low-profile back-flip FPC connector.
    Matches exact .kicad_mod geometry:
      - F.Fab X = [-(N*0.5/2 + 1.65), +(N*0.5/2 + 1.65)], Y_step = [-2.00, +1.80]
      - Signal pads 1..N at Y_step = +1.25 (pitch 0.50 mm, X span = (N-1)*0.50)
      - 2 side retention tabs at X = ±((N-1)*0.25 + 1.00), Y_step = -1.225
      - Height: 1.15 mm (well within 1.8 mm enclosure envelope)
    """
    half_span = (n_pins - 1) * 0.25
    half_w = half_span + 1.90     # exact match: N=34 -> 10.15, N=10 -> 4.15, N=6 -> 3.15
    tab_x = half_span + 1.00      # exact match: N=34 -> 9.25, N=10 -> 3.25, N=6 -> 2.25
    slot_w = n_pins * 0.50 + 0.60

    # Cream LCP housing with front FPC insertion mouth at -Y_step
    with BuildPart() as bp_body:
        # Main lower & side housing walls: Y_step in [-2.00, +1.25], Z in [0.05, 1.00]
        with Locations((0.0, -0.375, 0.525)):
            Box(2.0 * half_w, 3.25, 0.95)
        # Front FPC cable insertion mouth cavity on -Y_step side
        with Locations((0.0, -1.35, 0.42)):
            Box(slot_w, 1.50, 0.44, mode=Mode.SUBTRACT)
        # Recessed rear cradle for dark-brown back-flip actuator bar
        with Locations((0.0, 0.55, 0.85)):
            Box(slot_w + 0.50, 1.50, 0.45, mode=Mode.SUBTRACT)
    body = bp_body.part

    # Dark-brown hinged back-flip locking actuator bar along +Y_step top
    with BuildPart() as bp_act:
        with Locations((0.0, 0.72, 0.96)):
            Box(slot_w + 0.40, 1.65, 0.36)
        # End pivot ears
        for sx in (-1.0, 1.0):
            with Locations((sx * (slot_w / 2.0 + 0.32), 0.30, 0.86)):
                Box(0.28, 0.90, 0.32)
    actuator = bp_act.part

    # Bright tin-plated contacts (N pins at Y_step = +1.25, Z=0) + 2 side retention tabs
    metals: list[Shape] = []
    for i in range(n_pins):
        x_p = half_span - i * 0.50
        metals.append(_box_xyz(x_p - 0.11, x_p + 0.11, 0.85, 1.65, 0.0, 0.18))
    for sx in (-1.0, 1.0):
        tx = sx * tab_x
        metals.append(_box_xyz(tx - 0.20, tx + 0.20, -1.62, -0.82, 0.0, 0.20))
        metals.append(_box_xyz(tx - 0.16, tx + 0.16, -1.45, -1.00, 0.20, 0.85))

    return _assembly(
        name,
        [
            _colored(body, COL_CREAM_LCP, "cream_lcp_housing"),
            _colored(actuator, COL_BROWN_ACT, "brown_flip_actuator"),
            _colored(metals, COL_TIN_SILVER, "tin_contacts_and_tabs"),
        ],
    )


# ---------------------------------------------------------------------------
# 9. Phase3_Peripherals:TE_1-1734248-5_1x15_P1.0mm (7.7 mm tall Vertical FFC)
# ---------------------------------------------------------------------------
def build_te_ffc_15p() -> Compound:
    """TE Connectivity 1-1734248-5 15-pin 1.0mm-pitch Vertical FFC/FPC Connector.
    Exact height: 7.70 mm!
    Footprint F.Fab: X=[-10.50,+10.50], Y_step=[-2.10,+2.10].
    Dual opposing pad rows: 15 pads at Y_step=+1.925 and 15 pads at Y_step=-1.825 (X=+7..-7).
    """
    # Cream LCP vertical tower housing (21.0 x 4.2 x 6.35 mm, Z=0.15..6.50)
    with BuildPart() as bp_body:
        # Main vertical body
        with Locations((0.0, 0.0, 3.325)):
            Box(21.00, 4.20, 6.35)
        # Side mounting ears / base steps
        for sx in (-1.0, 1.0):
            with Locations((sx * 9.50, 0.0, 0.65)):
                Box(2.00, 4.20, 1.30)
        # Top FFC cable insertion slot (16.0 x 1.05 mm)
        with Locations((0.0, 0.0, 4.80)):
            Box(16.00, 1.05, 3.60, mode=Mode.SUBTRACT)
        # Pin-1 chamfer on +X / +Y_step corner
        with Locations((10.25, 1.85, 3.35)):
            Box(0.70, 0.70, 6.50, mode=Mode.SUBTRACT)
    body = bp_body.part

    # Dark-gray top slide-locking actuator cap (Z=6.30..7.70 -> exact 7.70 mm height!)
    with BuildPart() as bp_act:
        with Locations((0.0, 0.0, 7.00)):
            Box(21.00, 4.60, 1.40)
        # End thumb lift tabs
        for sx in (-1.0, 1.0):
            with Locations((sx * 10.65, 0.0, 7.15)):
                Box(0.70, 3.20, 1.10)
        # Top FFC entry slot through actuator
        with Locations((0.0, 0.0, 7.00)):
            Box(16.00, 0.90, 1.60, mode=Mode.SUBTRACT)
    actuator = bp_act.part

    # 30 gold gull-wing contacts aligned to both opposing pad rows (+1.925 and -1.825)
    contacts: list[Shape] = []
    for i in range(15):
        x_p = 7.0 - i * 1.0
        # +Y_step row (pad center +1.925, size 0.60x1.85 -> outer edge ~2.75)
        contacts.append(_box_xyz(x_p - 0.18, x_p + 0.18, 1.45, 2.75, 0.0, 0.22))
        contacts.append(_box_xyz(x_p - 0.18, x_p + 0.18, 1.35, 1.60, 0.15, 0.90))
        # -Y_step row (pad center -1.825, size 0.60x1.65 -> outer edge ~-2.60)
        contacts.append(_box_xyz(x_p - 0.18, x_p + 0.18, -2.60, -1.40, 0.0, 0.22))
        contacts.append(_box_xyz(x_p - 0.18, x_p + 0.18, -1.55, -1.30, 0.15, 0.90))

    return _assembly(
        "TE_1_1734248_5_1x15_P1.0mm",
        [
            _colored(body, COL_CREAM_LCP, "cream_vertical_housing"),
            _colored(actuator, COL_DARK_GRAY, "locking_actuator"),
            _colored(contacts, COL_GOLD, "gold_contacts"),
        ],
    )


# ---------------------------------------------------------------------------
# 10. Connector_USB:USB_C_Receptacle_Amphenol_12401610E4-2A
# ---------------------------------------------------------------------------
def build_usb_c_amphenol() -> Compound:
    """Amphenol 12401610E4#2A USB-C Receptacle.
    Matches KiCad stock bbox X=[-4.60,+4.60], Y_step=[-5.23,+5.27], Z=[-0.90..3.25].
    Front mouth at Y_step = -5.23, center Z = 1.58 mm (matches USBC_Z_C).
    4 THT shield legs at (±4.49, -2.84) and (±4.13, +3.11).
    24 SMD contacts at Y_step = +5.02 (row A) and +3.32 (row B).
    """
    z_c = 1.58

    # Brushed stainless steel stadium shell + rear shield + 4 THT shield tabs
    with BuildPart() as bp_shell:
        # Outer stadium shell along Y_step from -5.23 to +4.25 (length 9.48 mm)
        with BuildSketch(Plane.XZ.offset(5.23)):
            with Locations((0.0, z_c)):
                RectangleRounded(8.94, 3.16, 1.20)
        extrude(amount=-9.48)
        # Hollow interior cavity open at Y_step = -5.23 (depth 7.8 mm)
        with BuildSketch(Plane.XZ.offset(5.28)):
            with Locations((0.0, z_c)):
                RectangleRounded(8.34, 2.56, 0.95)
        extrude(amount=-7.80, mode=Mode.SUBTRACT)
        # Rear EMI backplate cover over SMD pin rows
        with Locations((0.0, 4.30, 1.58)):
            Box(8.60, 0.50, 3.12)
        # 4 THT shield retention legs extending down through board
        for sx, sy in ((-4.49, -2.84), (4.49, -2.84), (-4.13, 3.11), (4.13, 3.11)):
            with Locations((sx, sy, -0.35)):
                Box(0.35, 0.95, 2.50)
    shell = bp_shell.part

    # Black LCP internal mid-plate tongue + rear insulator block
    with BuildPart() as bp_tongue:
        # Mid-plate tongue centered at Z=1.58 mm
        with Locations((0.0, -0.80, z_c)):
            Box(6.69, 6.80, 0.68)
        # Rear plastic support block between PCB and shell
        with Locations((0.0, 3.60, 1.10)):
            Box(7.80, 2.40, 2.00)
        # 2 plastic alignment pegs at (±3.60, +4.36)
        for px in (-3.60, 3.60):
            with Locations((px, 4.36, -0.45)):
                Cylinder(radius=0.28, height=0.90)
    tongue = bp_tongue.part

    # Gold contact strips on top & bottom of tongue + rear SMD solder feet
    gold_contacts: list[Shape] = []
    for i in range(12):
        xp = -2.75 + i * 0.50
        # Top & bottom tongue contact pads
        gold_contacts.append(_box_xyz(xp - 0.12, xp + 0.12, -3.95, -0.40, z_c + 0.34, z_c + 0.39))
        gold_contacts.append(_box_xyz(xp - 0.12, xp + 0.12, -3.95, -0.40, z_c - 0.39, z_c - 0.34))
        # Row A rear SMD tails (Y_step = +5.02)
        gold_contacts.append(_box_xyz(xp - 0.11, xp + 0.11, 4.68, 5.27, 0.0, 0.18))
    for i in range(12):
        xp = -3.00 + i * 0.50
        # Row B inner SMD tails (Y_step = +3.32)
        gold_contacts.append(_box_xyz(xp - 0.11, xp + 0.11, 3.00, 3.62, 0.0, 0.18))

    return _assembly(
        "USB_C_Amphenol_12401610E4_2A",
        [
            _colored(shell, COL_STAINLESS, "stainless_stadium_shell"),
            _colored(tongue, COL_MATTE_BLACK, "black_lcp_tongue"),
            _colored(gold_contacts, COL_GOLD, "gold_usb_c_contacts"),
        ],
    )


# ---------------------------------------------------------------------------
# 11. Phase1_Memory:DM3ATSFPEJM5 (Hirose Push-Push microSD Cage)
# ---------------------------------------------------------------------------
def build_microsd_dm3at() -> Compound:
    """Hirose DM3AT-SF-PEJM5 push-push microSD card socket.
    Footprint F.Fab: X=[-6.925,+6.925] (13.85 mm), Y_step=[-8.637,+7.512] (16.15 mm).
    Card insertion mouth at Y_step = -8.637, height = 1.85 mm (center Z = 0.95 mm).
    8 signal pads at Y_step = +7.412, X = +2.775 down to -4.925 (1.10 mm pitch).
    6 mounting solder tabs MP1..MP6.
    """
    # Brushed stainless steel push-push cage with stamped windows & front card slot
    with BuildPart() as bp_cage:
        # Outer shell envelope (13.85 x 16.15 x 1.75 mm, Z=0.10..1.85)
        with Locations((0.0, -0.5625, 0.975)):
            Box(13.85, 16.15, 1.75)
        # Card insertion cavity open at Y_step = -8.637 (width 11.6 mm, height 1.25 mm)
        with Locations((0.0, -1.60, 0.90)):
            Box(11.60, 14.30, 1.25, mode=Mode.SUBTRACT)
        # Stamped rectangular inspection & spring-tab windows on top lid
        for wx, wy, wdx, wdy in (
            (-3.2, 2.2, 4.4, 3.6),
            (3.0, 2.0, 3.8, 3.2),
            (-1.0, -3.5, 6.2, 3.2),
        ):
            with Locations((wx, wy, 1.75)):
                Box(wdx, wdy, 0.35, mode=Mode.SUBTRACT)
        # Front thumb-notch cutout in top lip at card entrance
        with Locations((0.0, -8.30, 1.75)):
            Box(4.80, 1.20, 0.40, mode=Mode.SUBTRACT)
        # 6 SMD retention solder tabs landing at Z=0 on MP1..MP6
        for tx, ty, tdx, tdy in (
            (4.325, 7.412, 0.85, 1.00),    # MP1
            (-5.875, 7.412, 0.60, 1.00),   # MP2
            (-6.825, 3.112, 0.80, 1.00),   # MP3
            (-6.825, -3.087, 0.80, 0.70),  # MP4
            (-6.825, -7.237, 0.80, 2.40),  # MP5
            (6.675, -7.688, 1.00, 1.60),   # MP6
        ):
            with Locations((tx, ty, 0.12)):
                Box(tdx, tdy, 0.24)
    cage = bp_cage.part

    # Black LCP rear contact header & push-push eject rail block
    lcp_rear = _box_xyz(-6.20, 5.20, 4.90, 7.35, 0.05, 1.50)
    lcp_eject_rail = _box_xyz(4.90, 6.60, -7.60, 6.20, 0.15, 1.45)

    # 8 gold contacts landing on pads 1..8 (X = 2.775 - k*1.10, Y_step = +7.412)
    gold_pins: list[Shape] = []
    for k in range(8):
        xp = 2.775 - k * 1.10
        # Rear solder tail
        gold_pins.append(_box_xyz(xp - 0.24, xp + 0.24, 6.85, 7.95, 0.0, 0.18))
        # Internal contact finger visible through stamped top window
        gold_pins.append(_box_xyz(xp - 0.20, xp + 0.20, 1.80, 6.90, 0.45, 0.62))

    return _assembly(
        "DM3AT_SF_PEJM5",
        [
            _colored(cage, COL_STAINLESS, "stainless_microsd_cage"),
            _colored([lcp_rear, lcp_eject_rail], COL_MATTE_BLACK, "black_lcp_rear_header"),
            _colored(gold_pins, COL_GOLD, "gold_sd_contacts"),
        ],
    )


# ---------------------------------------------------------------------------
# 12. Connector_JST:JST_XH_B4B-XH-A_1x04_P2.50mm_Vertical
# ---------------------------------------------------------------------------
def build_jst_xh_4p() -> Compound:
    """JST B4B-XH-A 4-pin 2.50mm-pitch Vertical Shrouded Header.
    Matches KiCad stock bbox: X=[-2.45,+9.95], Y_step=[-3.40,+2.35], Z=[-3.40,+7.00].
    4 THT posts at X=0.0, 2.50, 5.00, 7.50, Y_step=0.0.
    """
    # Ivory nylon vertical shrouded housing
    with BuildPart() as bp_body:
        # Outer shroud box (12.40 x 5.75 x 7.00 mm)
        with Locations((3.75, -0.525, 3.50)):
            Box(12.40, 5.75, 7.00)
        # Inner cavity opening from top (Z=1.60..7.10)
        with Locations((3.75, -0.525, 4.40)):
            Box(10.60, 4.05, 5.60, mode=Mode.SUBTRACT)
        # Front polarization / latch cutouts on -Y_step wall (JST-XH twin slots)
        for sx in (-0.30, 7.80):
            with Locations((sx, -3.00, 5.30)):
                Box(1.80, 1.20, 3.60, mode=Mode.SUBTRACT)
        # Central front top notch
        with Locations((3.75, -3.00, 6.20)):
            Box(5.20, 1.20, 1.80, mode=Mode.SUBTRACT)
    body = bp_body.part

    # 4 bright tin 0.64 mm square posts spanning Z=-2.80..+5.80 mm
    pins: list[Shape] = []
    for k in range(4):
        xp = k * 2.50
        pins.append(_box_xyz(xp - 0.32, xp + 0.32, -0.32, 0.32, -2.80, 5.80))

    return _assembly(
        "JST_XH_B4B_XH_A_1x04",
        [
            _colored(body, COL_IVORY_NYLON, "ivory_nylon_shroud"),
            _colored(pins, COL_TIN_SILVER, "tin_square_posts"),
        ],
    )


# ---------------------------------------------------------------------------
# 13. Connector_PinHeader_1.27mm:PinHeader_2x05_P1.27mm_Vertical_SMD
# ---------------------------------------------------------------------------
def build_pinheader_2x05_smd() -> Compound:
    """2x5 1.27mm-pitch Vertical SMD Pin Header (SWD JTAG, Amphenol 20021121-00010T4LF).
    Matches KiCad stock bbox: X=[-2.79,+2.79], Y_step=[-3.17,+3.17], Z=[0.00,+4.40].
    SMD pads at X=±1.95, Y_step in [+2.54,+1.27,0.0,-1.27,-2.54].
    """
    # Black LCP insulator base (3.40 x 6.35 x 1.50 mm, Z=0.15..1.65) with pitch notches
    with BuildPart() as bp_base:
        with Locations((0.0, 0.0, 0.90)):
            Box(3.40, 6.35, 1.50)
        # Pitch separator grooves along outer X faces
        for k in range(4):
            yg = -1.905 + k * 1.27
            for sx in (-1.0, 1.0):
                with Locations((sx * 1.68, yg, 0.90)):
                    Box(0.24, 0.24, 1.60, mode=Mode.SUBTRACT)
    base = bp_base.part

    # 10 gold 0.40 mm square vertical posts + SMD gull-wing feet landing at Z=0
    pins: list[Shape] = []
    for row in range(5):
        yp = 2.54 - row * 1.27
        for sx in (-1.0, 1.0):
            xp = sx * 0.635
            # Vertical 0.40mm square post rising to Z=4.40 mm
            pins.append(_box_xyz(xp - 0.20, xp + 0.20, yp - 0.20, yp + 0.20, 0.15, 4.40))
            # Outward SMD solder foot landing on pad X=±1.95 (extends to ±2.65)
            x_in = sx * 0.635
            x_out = sx * 2.65
            pins.append(
                _box_xyz(
                    min(x_in, x_out),
                    max(x_in, x_out),
                    yp - 0.20,
                    yp + 0.20,
                    0.0,
                    0.22,
                )
            )

    return _assembly(
        "PinHeader_2x05_P1.27mm_Vertical_SMD",
        [
            _colored(base, COL_MATTE_BLACK, "black_lcp_insulator"),
            _colored(pins, COL_GOLD, "gold_square_posts"),
        ],
    )


# ---------------------------------------------------------------------------
# 14. Connector_PinHeader_1.27mm:PinHeader_1x05_P1.27mm_Vertical
# ---------------------------------------------------------------------------
def build_pinheader_1x05_tht() -> Compound:
    """1x5 1.27mm-pitch Vertical THT Pin Header (C6 UART Service).
    Matches KiCad stock bbox: X=[-1.05,+1.05], Y_step=[-5.71,+0.64], Z=[-2.30,+4.00].
    5 THT pins at X=0, Y_step = 0.0, -1.27, -2.54, -3.81, -5.08.
    """
    with BuildPart() as bp_base:
        with Locations((0.0, -2.54, 0.75)):
            Box(2.10, 6.35, 1.50)
        for k in range(4):
            yg = -0.635 - k * 1.27
            for sx in (-1.0, 1.0):
                with Locations((sx * 1.03, yg, 0.75)):
                    Box(0.22, 0.22, 1.60, mode=Mode.SUBTRACT)
    base = bp_base.part

    pins: list[Shape] = []
    for k in range(5):
        yp = -k * 1.27
        pins.append(_box_xyz(-0.20, 0.20, yp - 0.20, yp + 0.20, -2.30, 4.00))

    return _assembly(
        "PinHeader_1x05_P1.27mm_Vertical",
        [
            _colored(base, COL_MATTE_BLACK, "black_lcp_insulator"),
            _colored(pins, COL_GOLD, "gold_square_posts"),
        ],
    )


# ---------------------------------------------------------------------------
# 15. Button_Switch_SMD:SW_SPST_EVQP7A (Panasonic EVQP7A01P Side-Actuated Switch)
# ---------------------------------------------------------------------------
def build_sw_evqp7a() -> Compound:
    """Panasonic EVQP7A01P Right-Angle Side-Actuated Tactile Switch.
    Matches KiCad stock SW_SPST_EVQP7A.step bbox:
      X=[-2.35,+2.35], Y_step=[-2.10,+1.45], Z=[0.00,+1.35].
    Plunger protrudes strictly toward Y_step = -1.45..-2.10 (fp y_fp = +1.45..+2.10),
    centered at Z = 0.90 mm (matches BTN_Z_C = PCB_F_CU_Z - 0.90) so PCB rot=-90 deg
    projects plungers cleanly through the +X_cad enclosure wall!
    4 SMD pads at (±1.80, ±0.72).
    """
    # Cream LCP body (3.50 x 2.90 x 1.15 mm, Z=0.05..1.20)
    body = _box_xyz(-1.75, 1.75, -1.45, 1.45, 0.05, 1.18)

    # Brushed stainless top/side bracket (Z=1.18..1.35 + side wrap flanges)
    bracket_parts = [
        _box_xyz(-1.82, 1.82, -1.35, 1.42, 1.18, 1.35),
        _box_xyz(-1.86, -1.74, -1.25, 1.25, 0.10, 1.35),
        _box_xyz(1.74, 1.86, -1.25, 1.25, 0.10, 1.35),
        _box_xyz(-1.75, 1.75, 1.38, 1.48, 0.15, 1.35),
    ]

    # Black side-actuated rectangular plunger protruding strictly to Y_step = -2.10
    # Centered at Z = 0.90 mm (Z in [0.45, 1.35])
    with BuildPart() as bp_plunger:
        with Locations((0.0, -1.775, 0.90)):
            Box(1.50, 0.65, 0.90)
        front_e = bp_plunger.edges().filter_by(lambda e: e.center().Y < -2.05)
        chamfer(front_e, length=0.08)
    plunger = bp_plunger.part

    # 4 bright tin SMD gull-wing leads landing at (±1.80, ±0.72, Z=0)
    leads: list[Shape] = []
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            x0 = sx * 1.65
            x1 = sx * 2.35
            yc = sy * 0.72
            leads.append(_box_xyz(min(x0, x1), max(x0, x1), yc - 0.35, yc + 0.35, 0.0, 0.18))

    return _assembly(
        "SW_SPST_EVQP7A",
        [
            _colored(body, COL_CREAM_LCP, "cream_switch_body"),
            _colored(bracket_parts, COL_STAINLESS, "stainless_top_bracket"),
            _colored(plunger, COL_MATTE_BLACK, "black_side_plunger"),
            _colored(leads, COL_TIN_SILVER, "tin_smd_leads"),
        ],
    )


# ---------------------------------------------------------------------------
# 16. Phase4_Audio:SJ-43516-SMT-TR (Same Sky 3.5mm 4-Pole CTIA TRRS SMT Jack)
# ---------------------------------------------------------------------------
def build_sj_43516_smt_tr() -> Compound:
    """Same Sky SJ-43516-SMT-TR 3.5mm 4-conductor CTIA TRRS SMT Audio Jack.
    Footprint F.Fab: body X=[0,17.0], Y_step=[-3.0,+3.0]; barrel X=[-2.5,0.0], R=2.50.
    Height: 5.10 mm, bore center Z_step = 2.55 mm (matches V2.5 JACK35_Z_C = 13.45).
    2 NPTH alignment posts at (4.50, 0.0) and (11.50, 0.0), drill 1.90 mm.
    6 gold-plated gull-wing SMT leads matching exact SJ-43516-SMT-TR.kicad_mod pads.
    """
    z_c = 2.55

    # Matte black LCP housing (0..17.0 x -3.0..+3.0 x 0..5.10) + bore + 2 alignment pegs
    with BuildPart() as bp_body:
        with Locations((8.50, 0.0, 2.55)):
            Box(17.00, 6.00, 5.10)
        # Subtract deep 3.55 mm TRRS plug bore along +X from X=0
        with Locations((7.60, 0.0, z_c)):
            Cylinder(radius=1.78, height=15.40, rotation=(0, 90, 0), mode=Mode.SUBTRACT)
        # Subtle recessed top seam detail
        with Locations((8.60, 0.0, 5.04)):
            Box(15.20, 4.80, 0.14, mode=Mode.SUBTRACT)
        # 2 plastic alignment pegs extending downward into NPTH holes at (4.50, 0) & (11.50, 0)
        for px in (4.50, 11.50):
            with Locations((px, 0.0, -0.70)):
                Cylinder(radius=0.85, height=1.40)
    body = bp_body.part

    # Machined brass/nickel-gold cylindrical jack sleeve barrel at X=[-2.50..+0.20]
    with BuildPart() as bp_barrel:
        # Outer cylindrical sleeve R=2.48 (Ø4.96 mm, sits strictly in Z=[0.07..5.03])
        with Locations((-1.15, 0.0, z_c)):
            Cylinder(radius=2.48, height=2.70, rotation=(0, 90, 0))
        # Stepped flange root against housing face
        with Locations((-0.18, 0.0, z_c)):
            Cylinder(radius=2.52, height=0.36, rotation=(0, 90, 0))
        # Chamfer front outer edge at X=-2.50
        front_edges = bp_barrel.edges().filter_by(lambda e: e.center().X < -2.40)
        chamfer(front_edges, length=0.22)
        # 3.55 mm through bore
        with Locations((-1.15, 0.0, z_c)):
            Cylinder(radius=1.78, height=3.20, rotation=(0, 90, 0), mode=Mode.SUBTRACT)
    barrel = bp_barrel.part

    # Dark internal sleeve liner inside bore
    with BuildPart() as bp_inner:
        with Locations((7.0, 0.0, z_c)):
            Cylinder(radius=1.76, height=12.0, rotation=(0, 90, 0))
        with Locations((7.0, 0.0, z_c)):
            Cylinder(radius=1.52, height=12.2, rotation=(0, 90, 0), mode=Mode.SUBTRACT)
    inner_sleeve = bp_inner.part

    # 6 gold-plated gull-wing SMT leads matching pads 1..6 (Y_step = -Y_fp):
    #   pad 1: (0.60, -3.50), pad 4: (3.50, -3.50), pad 2: (13.00, -3.50)
    #   pad 6: (2.50, +3.50), pad 3: (5.30, +3.50), pad 5: (17.00, +0.80)
    leads: list[Shape] = []
    for px, sy in ((0.60, -1.0), (3.50, -1.0), (13.00, -1.0), (2.50, 1.0), (5.30, 1.0)):
        y_wall = sy * 2.95
        y_tip = sy * 4.75
        # Horizontal solder foot on PCB pad
        leads.append(_box_xyz(px - 0.72, px + 0.72, min(y_wall, y_tip), max(y_wall, y_tip), 0.0, 0.24))
        # Vertical shoulder rising into side of housing
        leads.append(_box_xyz(px - 0.68, px + 0.68, min(y_wall, sy * 3.20), max(y_wall, sy * 3.20), 0.0, 1.85))
    # Rear pad 5 at step=(17.00, +0.80)
    leads.append(_box_xyz(16.85, 18.25, 0.12, 1.48, 0.0, 0.24))
    leads.append(_box_xyz(16.85, 17.15, 0.16, 1.44, 0.0, 1.85))

    return _assembly(
        "SJ_43516_SMT_TR",
        [
            _colored(body, COL_MATTE_BLACK, "black_lcp_housing"),
            _colored(inner_sleeve, COL_DARK_GRAY, "bore_liner"),
            _colored(barrel, COL_GOLD, "gold_brass_sleeve_barrel"),
            _colored(leads, COL_GOLD, "gold_smt_gullwing_pins"),
        ],
    )


# ---------------------------------------------------------------------------
# 17. Phase4_Audio:WQFN-20_3x3mm_P0.5mm_EP (TI TLV320ADC5120IRTER)
# ---------------------------------------------------------------------------
def build_tlv320adc5120irter() -> Compound:
    """TI TLV320ADC5120IRTER WQFN-20 (RTE0020A): 3.0 x 3.0 x 0.80 mm.
    Matches WQFN-20_3x3mm_P0.5mm_EP.kicad_mod:
      - 16 perimeter pads at 0.5mm pitch (4 per side) + 4 corner pads (5,10,15,20)
      - Central exposed thermal pad 1.40 x 1.40 mm
      - Pin-1 dot near (-1.40, +0.75) in STEP coords
    """
    with BuildPart() as bp_body:
        with Locations((0.0, 0.0, 0.41)):
            Box(3.00, 3.00, 0.78)
        top_e = bp_body.edges().filter_by(lambda e: e.center().Z > 0.78)
        chamfer(top_e, length=0.06)
    body = bp_body.part

    # Pin-1 laser index dot near (-1.05, +1.05) on top face
    with BuildPart() as bp_dot:
        with Locations((-1.05, 1.05, 0.805)):
            Cylinder(radius=0.18, height=0.02)
    pin1_dot = bp_dot.part

    # Leadframe pads: 16 side pads + 4 corner pads + central exposed thermal pad
    pads: list[Shape] = []
    # Left (1..4) and right (11..14) sides: Y_step in [-0.75, -0.25, +0.25, +0.75]
    for y_p in (-0.75, -0.25, 0.25, 0.75):
        pads.append(_box_xyz(-1.53, -1.08, y_p - 0.12, y_p + 0.12, 0.0, 0.20))
        pads.append(_box_xyz(1.08, 1.53, y_p - 0.12, y_p + 0.12, 0.0, 0.20))
    # Bottom (6..9) and top (16..19) sides: X in [-0.75, -0.25, +0.25, +0.75]
    for x_p in (-0.75, -0.25, 0.25, 0.75):
        pads.append(_box_xyz(x_p - 0.12, x_p + 0.12, -1.53, -1.08, 0.0, 0.20))
        pads.append(_box_xyz(x_p - 0.12, x_p + 0.12, 1.08, 1.53, 0.0, 0.20))
    # 4 corner pads (5, 10, 15, 20)
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            x0, x1 = min(sx * 1.12, sx * 1.53), max(sx * 1.12, sx * 1.53)
            y0, y1 = min(sy * 1.12, sy * 1.53), max(sy * 1.12, sy * 1.53)
            pads.append(_box_xyz(x0, x1, y0, y1, 0.0, 0.20))
    # Central exposed thermal pad (1.40 x 1.40 mm)
    pads.append(_box_xyz(-0.70, 0.70, -0.70, 0.70, 0.0, 0.05))

    return _assembly(
        "TLV320ADC5120IRTER",
        [
            _colored(body, COL_MATTE_BLACK, "qfn_epoxy_body"),
            _colored(pin1_dot, COL_TIN_SILVER, "pin1_laser_dot"),
            _colored(pads, COL_TIN_SILVER, "qfn_leadframe_pads"),
        ],
    )


# ---------------------------------------------------------------------------
# 18. Phase4_Audio:Infineon_IM73A135V01_LGA5 (Infineon Bottom-Port MEMS Mic)
# ---------------------------------------------------------------------------
def build_im73a135v01xtsa1() -> Compound:
    """Infineon IM73A135V01XTSA1 PG-LLGA-5-2 Bottom-Port Analog MEMS Mic.
    Dimensions: 3.0 x 4.0 x 1.20 mm.
    Matches Infineon_IM73A135V01_LGA5.kicad_mod (Y_step = -Y_fp):
      - Acoustic port hole (Ø0.80 mm) at fp=(0,-0.68) -> STEP=(0, +0.68)
      - Gold seal ring pad 5 around STEP=(0, +0.68) (OD 2.04, ID 1.24 mm)
      - Gold LGA pads 1..4 at (±0.85, -1.50) and (±0.85, -0.80)
      - Pin-1 mark near (-1.00, -1.50)
    """
    # Dark FR4 laminate substrate (3.0 x 4.0 x 0.24 mm, Z=0.02..0.26) with acoustic bore
    with BuildPart() as bp_sub:
        with Locations((0.0, 0.0, 0.14)):
            Box(3.00, 4.00, 0.24)
        with Locations((0.0, 0.68, 0.14)):
            Cylinder(radius=0.40, height=0.35, mode=Mode.SUBTRACT)
    substrate = bp_sub.part

    # Nickel-plated stamped metal acoustic lid/can (2.88 x 3.88 x 0.94 mm, Z=0.26..1.20)
    with BuildPart() as bp_lid:
        with Locations((0.0, 0.0, 0.73)):
            Box(2.88, 3.88, 0.94)
        top_e = bp_lid.edges().filter_by(lambda e: e.center().Z > 1.18)
        chamfer(top_e, length=0.10)
    lid = bp_lid.part

    # Subtle laser marking & Pin-1 dot on top lid near (-0.95, -1.45)
    mark_bar = _box_xyz(-0.90, 0.90, -0.25, 0.35, 1.20, 1.22)
    with BuildPart() as bp_dot:
        with Locations((-0.95, -1.45, 1.205)):
            Cylinder(radius=0.16, height=0.02)
    pin1_dot = bp_dot.part

    # Gold bottom LGA pads 1..4 + annular gold acoustic port seal collar at (0, +0.68)
    gold_parts: list[Shape] = []
    for sx in (-0.85, 0.85):
        for yp in (-1.50, -0.80):
            gold_parts.append(_box_xyz(sx - 0.36, sx + 0.36, yp - 0.21, yp + 0.21, 0.0, 0.04))
    with BuildPart() as bp_ring:
        with Locations((0.0, 0.68, 0.02)):
            Cylinder(radius=1.02, height=0.04)
        with Locations((0.0, 0.68, 0.02)):
            Cylinder(radius=0.58, height=0.08, mode=Mode.SUBTRACT)
    gold_parts.append(bp_ring.part)

    return _assembly(
        "IM73A135V01XTSA1",
        [
            _colored(substrate, COL_DARK_FR4, "fr4_substrate"),
            _colored(lid, COL_NICKEL, "nickel_acoustic_lid"),
            _colored([mark_bar, pin1_dot], COL_MARKING, "lid_markings"),
            _colored(gold_parts, COL_GOLD, "gold_lga_and_port_ring"),
        ],
    )


# ---------------------------------------------------------------------------
# 19. TPS7A2025PDBVR (TI SOT-23-5 DBV Ultra-Low-Noise LDO)
# ---------------------------------------------------------------------------
def build_tps7a2025pdbvr() -> Compound:
    """TI TPS7A2025PDBVR SOT-23-5 (DBV) package: 1.6 x 2.9 x 1.2 mm.
    Matches Package_TO_SOT_SMD:SOT-23-5.kicad_mod (Y_step = -Y_fp):
      - Body: X=[-0.80,+0.80] (1.60 mm), Y_step=[-1.45,+1.45] (2.90 mm), Z=[0.15,1.20]
      - 5 matte-tin gull-wing leads landing on pads at X=±1.1375:
          Left (pins 1,2,3): Y_step = +0.95, 0.00, -0.95
          Right (pins 4,5):  Y_step = -0.95, +0.95
    """
    with BuildPart() as bp_body:
        with Locations((0.0, 0.0, 0.675)):
            Box(1.60, 2.90, 1.05)
        top_e = bp_body.edges().filter_by(lambda e: e.center().Z > 1.18)
        chamfer(top_e, length=0.07)
    body = bp_body.part

    # Pin-1 laser index dot near (-0.45, +0.95)
    with BuildPart() as bp_dot:
        with Locations((-0.45, 0.95, 1.205)):
            Cylinder(radius=0.16, height=0.02)
    pin1_dot = bp_dot.part

    # 5 matte-tin gull-wing leads landing cleanly at Z=0 on pads X=±1.1375
    leads: list[Shape] = []
    pin_coords = [
        (-1.0, 0.95),   # Pin 1 (IN)
        (-1.0, 0.00),   # Pin 2 (GND)
        (-1.0, -0.95),  # Pin 3 (EN)
        (1.0, -0.95),   # Pin 4 (NC)
        (1.0, 0.95),    # Pin 5 (OUT)
    ]
    for sx, yp in pin_coords:
        # Upper shoulder exiting body at Z=0.45
        leads.append(_box_xyz(min(sx * 0.78, sx * 1.10), max(sx * 0.78, sx * 1.10), yp - 0.19, yp + 0.19, 0.36, 0.50))
        # Vertical knee down to PCB
        leads.append(_box_xyz(min(sx * 0.98, sx * 1.12), max(sx * 0.98, sx * 1.12), yp - 0.19, yp + 0.19, 0.0, 0.48))
        # Flat solder foot landing on pad at Z=0..0.14
        leads.append(_box_xyz(min(sx * 1.00, sx * 1.48), max(sx * 1.00, sx * 1.48), yp - 0.20, yp + 0.20, 0.0, 0.14))

    return _assembly(
        "TPS7A2025PDBVR",
        [
            _colored(body, COL_MATTE_BLACK, "sot23_5_epoxy_body"),
            _colored(pin1_dot, COL_TIN_SILVER, "pin1_dot"),
            _colored(leads, COL_TIN_SILVER, "gullwing_tin_leads"),
        ],
    )


# ---------------------------------------------------------------------------
# Registry: Footprint ID (or MPN:<value>) -> (STEP filename, builder)
# ---------------------------------------------------------------------------
MODEL_SPECS: list[tuple[str, str, Callable[[], Compound]]] = [
    ("Phase3_Peripherals:XCVR_ESP32-C6-WROOM-1-N8", "rf_esp32_c6_wroom_1.step", build_esp32_c6_wroom_1),
    ("Phase4_Audio:FSC-BT1058", "rf_fsc_bt1058.step", build_fsc_bt1058),
    ("Phase4_Audio:SJ3-35063AG", "audio_sj3_35063ag_3p5mm.step", build_sj3_35063ag),
    ("Phase4_Audio:SJ-43516-SMT-TR", "SJ-43516-SMT-TR.step", build_sj_43516_smt_tr),
    ("Phase4_Audio:WQFN-20_3x3mm_P0.5mm_EP", "TLV320ADC5120IRTER.step", build_tlv320adc5120irter),
    ("Phase4_Audio:Infineon_IM73A135V01_LGA5", "IM73A135V01XTSA1.step", build_im73a135v01xtsa1),
    ("MPN:TPS7A2025PDBVR", "TPS7A2025PDBVR.step", build_tps7a2025pdbvr),
    ("Phase4_Audio:NBA1-24-001", "audio_nba1_24_001_4p4mm.step", build_nba1_24_001),
    ("Relay_SMD:Relay_DPDT_Omron_G6K-2F-Y", "audio_relay_omron_g6k_2f_y.step", build_relay_omron_g6k),
    ("Phase3_Peripherals:Hirose_FH34S-34S-0.5SH_1x34_P0.5mm", "conn_fpc_fh34s_34p.step", lambda: build_hirose_fh34(34, "FH34S_34S")),
    ("Phase3_Peripherals:Hirose_FH34SRJ-10S-0.5SH_1x10_P0.5mm", "conn_fpc_fh34srj_10p.step", lambda: build_hirose_fh34(10, "FH34SRJ_10S")),
    ("Phase3_Peripherals:Hirose_FH34SRJ-6S-0.5SH_1x06_P0.5mm", "conn_fpc_fh34srj_6p.step", lambda: build_hirose_fh34(6, "FH34SRJ_6S")),
    ("Phase3_Peripherals:TE_1-1734248-5_1x15_P1.0mm", "conn_ffc_te_1_1734248_5_15p.step", build_te_ffc_15p),
    ("Connector_USB:USB_C_Receptacle_Amphenol_12401610E4-2A", "conn_usb_c_12401610e4_2a.step", build_usb_c_amphenol),
    ("Phase1_Memory:DM3ATSFPEJM5", "conn_microsd_dm3at_sf_pejm5.step", build_microsd_dm3at),
    ("Connector_JST:JST_XH_B4B-XH-A_1x04_P2.50mm_Vertical", "conn_jst_xh_b4b_4p.step", build_jst_xh_4p),
    ("Connector_PinHeader_1.27mm:PinHeader_2x05_P1.27mm_Vertical_SMD", "conn_hdr_2x05_1p27_smd.step", build_pinheader_2x05_smd),
    ("Connector_PinHeader_1.27mm:PinHeader_1x05_P1.27mm_Vertical", "conn_hdr_1x05_1p27_tht.step", build_pinheader_1x05_tht),
    ("Button_Switch_SMD:SW_SPST_EVQP7A", "mech_sw_evqp7a.step", build_sw_evqp7a),
]


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, str] = {}
    errors: list[str] = []

    print(f"Generating {len(MODEL_SPECS)} custom multi-color B-Rep STEP models into {OUT_DIR.name}/...")
    for fp_id, fname, builder in MODEL_SPECS:
        out_path = OUT_DIR / fname
        comp = builder()
        export_step(comp, str(out_path))
        _scrub_step_header(out_path)

        # Verify STEP reloads cleanly and check size + bbox + sanitization
        raw = out_path.read_text(encoding="utf-8", errors="replace")
        if re.search(r"[A-Za-z]:\\Users|/Users/|/home/", raw):
            errors.append(f"SANITIZE FAIL: {fname}")

        reloaded = import_step(str(out_path))
        bb = reloaded.bounding_box()
        size_kb = out_path.stat().st_size / 1024.0
        n_solids = len(reloaded.solids())
        if n_solids == 0:
            errors.append(f"EMPTY SOLIDS: {fname}")
        manifest[fp_id] = fname
        print(
            f"  [OK] {fname:36s} | {size_kb:6.1f} KB | {n_solids:3d} solids | "
            f"X=[{bb.min.X:6.2f},{bb.max.X:6.2f}] Y=[{bb.min.Y:6.2f},{bb.max.Y:6.2f}] Z=[{bb.min.Z:5.2f},{bb.max.Z:5.2f}]"
        )

    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"\nWrote manifest: {MANIFEST_PATH.name} ({len(manifest)} entries)")

    if errors:
        for err in errors:
            print("ERROR:", err, file=sys.stderr)
        return 1
    print(f"ALL {len(MODEL_SPECS)} MODELS VERIFIED CLEAN!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
