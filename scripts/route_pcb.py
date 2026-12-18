#!/usr/bin/env python3
"""Deterministic Mixed-Signal 8-Layer PCB Router & KiCad 10 DRC Signoff Engine.

Zero-FreeRouting, domain-first 8-layer router for ereader/ereader_rev1.kicad_pcb
(JLCPCB JLC08161H-3313 POFV stackup: F.Cu / In1(GND) / In2(Sig) / In3(GND) /
In4(Sig) / In5(GND) / In6(Pwr Islands) / B.Cu).

Stages:
  1. Plane-Via Drops (all GND pads -> In1/In3/In5, In6.Cu island pads, B.Cu MCU_VCORE)
  2. POFV BGA Escape (U1 0.65mm 17x17, U101 1.0mm BGA-24, U320 LGA-12)
  3. Locked Critical & Mixed-Signal Routes (crystals, clocks, coupled 90-ohm USB,
     coupled 100-ohm MIPI CSI-2, shielded audiophile analog diff pairs + GND guard vias,
     SDRAM / Octal NOR / microSD buses)
  4. Domain-Aware 3D A* + PathFinder Rip-Up/Reroute (0.125 mm grid, digital exclusion
     barrier on Quiet Analog Bay X>=60, Y>=70, exact geometric clearance checks)
  5. Zone Fill, Stackup Restore, KiCad 10 DRC Signoff & Self-Repair Loop until
     0 DRC errors, 0 shorts, 0 courtyards, 0 unconnected items, 0 schematic-parity mismatches.

Run with KiCad 10 Python:
    ~/AppData/Local/Programs/KiCad/10.0/bin/python.exe scripts/route_pcb.py
"""

from __future__ import annotations

import array
import heapq
import json
import math
import pathlib
import re
import subprocess
import sys
import time
from collections import defaultdict, Counter
from dataclasses import dataclass

import numpy as np
import pcbnew

REPO = pathlib.Path(__file__).resolve().parents[1]
PCB_PATH = REPO / "ereader" / "ereader_rev1.kicad_pcb"
DRC_PATH = REPO / "exports" / "ereader_rev1_drc.json"
KICAD_CLI = pathlib.Path.home() / "AppData/Local/Programs/KiCad/10.0/bin/kicad-cli.exe"

sys.path.insert(0, str(REPO / "scripts"))
from build_pcb import JLC08161H_STACKUP, BOARD_W, BOARD_H, CORNER_R  # noqa: E402

# Routing grid & layer definitions
GRID = 0.125  # mm
NX = int(round(BOARD_W / GRID)) + 1  # 897
NY = int(round(BOARD_H / GRID)) + 1  # 1233
NXY = NX * NY

LAYERS = (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.In4_Cu, pcbnew.B_Cu, pcbnew.In6_Cu)
LAYER_NAMES = ("F.Cu", "In2.Cu", "In4.Cu", "B.Cu", "In6.Cu")
LAYER_TO_IDX = {lid: i for i, lid in enumerate(LAYERS)}
NL = 5

# Conservative geometric rules (strictly safer than JLCPCB JLC08161H-3313 POFV: 0.100/0.200/0.250/0.250 mm)
MIN_SPACE = 0.106        # mm (KiCad rule: 0.100 mm)
MIN_H2C = 0.208          # mm (KiCad rule: 0.200 mm)
MIN_H2C_BGA = 0.202      # mm inside U1 0.65mm POFV escape channels (KiCad rule: 0.200 mm)
MIN_H2H = 0.258          # mm (KiCad rule: 0.250 mm)
MIN_EDGE = 0.350         # mm (KiCad rule: 0.250 mm)

# RF antenna keepouts across ALL copper layers
RF_KEEPOUTS = (
    (7.5, 1.0, 27.5, 8.6),     # U309 ESP32-C6 antenna
    (81.4, 1.5, 104.6, 12.2),  # U405 FSC-BT1058 antenna
)

# In6.Cu disjoint power islands (must match scripts/build_pcb.py)
IN6_ISLANDS: dict[str, tuple[float, float, float, float]] = {
    "+3V3_SYS":       (28.2,   1.0,  77.0,  38.0),
    "+3V3_RADIO":     ( 1.0,   9.3,  26.0,  42.0),
    "+3V3_AUDIO_DIG": (83.0,  12.9, 111.0,  64.0),
    "+3V3_AON":       ( 1.0,  46.0,  24.0, 102.0),
    "+3V3_MCU":       (41.0,  65.5,  57.5,  82.5),
    "+5V0_AUDIO":     (83.0,  68.1, 111.0,  87.8),
    "-5V0_AUDIO":     (83.0,  88.5, 111.0, 100.3),
    "VSYS":           ( 1.0, 108.0,  55.0, 153.0),
    "+12V0_HP":       (58.2, 101.0, 111.0, 126.8),
    "-12V0_HP":       (58.2, 127.5, 111.0, 153.0),
}

MCU_VCORE_NET = "/RA8P1 internal core regulator/MCU_VCORE"
MCU_VCORE_RECT = (42.5, 68.5, 55.5, 79.5)

# Coupled differential pairs: (net_p_base, net_n_base, width_mm, gap_mm, kind)
USB_DIFF_PAIRS = [
    ("USB_A_DP", "USB_A_DM", 0.149, 0.140),
    ("USB_B_DP", "USB_B_DM", 0.149, 0.140),
    ("USB_SEL_DP", "USB_SEL_DM", 0.149, 0.140),
    ("/USB-C PD 3.1, Wet-Port & USB Hub/USB_HUB_UP_DP", "/USB-C PD 3.1, Wet-Port & USB Hub/USB_HUB_UP_DM", 0.149, 0.140),
    ("/USB-C PD 3.1, Wet-Port & USB Hub/USB_OTG_BYPASS_DP", "/USB-C PD 3.1, Wet-Port & USB Hub/USB_OTG_BYPASS_DM", 0.149, 0.140),
    ("/USB-C PD 3.1, Wet-Port & USB Hub/USB_HUB_P1_DP", "/USB-C PD 3.1, Wet-Port & USB Hub/USB_HUB_P1_DM", 0.149, 0.140),
    ("USBHS_DP", "USBHS_DM", 0.149, 0.140),
    ("USB_HUB_P2_DP", "USB_HUB_P2_DM", 0.149, 0.140),
]
CSI2_DIFF_PAIRS = [
    ("CAM_CLK_P", "CAM_CLK_N", 0.116, 0.140),
    ("CAM_D0_P", "CAM_D0_N", 0.116, 0.140),
    ("CAM_D1_P", "CAM_D1_N", 0.116, 0.140),
]
AUDIO_DIFF_PAIRS = [
    ("/ES9039Q2M DAC, I{slash}V LPF & Quiet Rails/ES_DAC_LP", "/ES9039Q2M DAC, I{slash}V LPF & Quiet Rails/ES_DAC_LN", 0.20, 0.16),
    ("/ES9039Q2M DAC, I{slash}V LPF & Quiet Rails/ES_DAC_RP", "/ES9039Q2M DAC, I{slash}V LPF & Quiet Rails/ES_DAC_RN", 0.20, 0.16),
    ("DAC_L_P", "DAC_L_N", 0.20, 0.16),
    ("DAC_R_P", "DAC_R_N", 0.20, 0.16),
    ("/Dual-Mode Headphone Amp & DC Guard/IEM_L_P", "/Dual-Mode Headphone Amp & DC Guard/IEM_L_N", 0.20, 0.16),
    ("/Dual-Mode Headphone Amp & DC Guard/IEM_R_P", "/Dual-Mode Headphone Amp & DC Guard/IEM_R_N", 0.20, 0.16),
    ("/Dual-Mode Headphone Amp & DC Guard/IEM_L_M_P", "/Dual-Mode Headphone Amp & DC Guard/IEM_L_M_N", 0.20, 0.16),
    ("/Dual-Mode Headphone Amp & DC Guard/IEM_R_M_P", "/Dual-Mode Headphone Amp & DC Guard/IEM_R_M_N", 0.20, 0.16),
    ("/Dual-Mode Headphone Amp & DC Guard/DESK_L_P", "/Dual-Mode Headphone Amp & DC Guard/DESK_L_N", 0.20, 0.16),
    ("/Dual-Mode Headphone Amp & DC Guard/DESK_R_P", "/Dual-Mode Headphone Amp & DC Guard/DESK_R_N", 0.20, 0.16),
    ("/Dual-Mode Headphone Amp & DC Guard/HP_L_P", "/Dual-Mode Headphone Amp & DC Guard/HP_L_N", 0.20, 0.16),
    ("/Dual-Mode Headphone Amp & DC Guard/HP_R_P", "/Dual-Mode Headphone Amp & DC Guard/HP_R_N", 0.20, 0.16),
    ("/Dual-Mode Headphone Amp & DC Guard/SENSE_LP", "/Dual-Mode Headphone Amp & DC Guard/SENSE_LN", 0.20, 0.16),
    ("/Dual-Mode Headphone Amp & DC Guard/SENSE_RP", "/Dual-Mode Headphone Amp & DC Guard/SENSE_RN", 0.20, 0.16),
    ("/Dual-Mode Headphone Amp & DC Guard/JACK_L_P", "/Dual-Mode Headphone Amp & DC Guard/JACK_L_N", 0.20, 0.16),
    ("/Dual-Mode Headphone Amp & DC Guard/JACK_R_P", "/Dual-Mode Headphone Amp & DC Guard/JACK_R_N", 0.20, 0.16),
    ("/Dual-Mode Headphone Amp & DC Guard/J402_L_P", "/Dual-Mode Headphone Amp & DC Guard/J402_L_N", 0.20, 0.16),
    ("/Dual-Mode Headphone Amp & DC Guard/J402_R_P", "/Dual-Mode Headphone Amp & DC Guard/J402_R_N", 0.20, 0.16),
]


def mm(v: float) -> int:
    return int(round(v * 1_000_000))


def net_base(nname: str) -> str:
    return nname.rsplit("/", 1)[-1]


def is_audio_analog_net(nname: str) -> bool:
    b = net_base(nname)
    return b.startswith((
        "ES_DAC_", "DAC_L_", "DAC_R_", "IEM_", "DESK_L_", "DESK_R_",
        "HP_L_", "HP_R_", "JACK_", "SENSE_", "J401_L_", "J401_R_",
    ))


def is_epd_hv_net(nname: str) -> bool:
    b = net_base(nname)
    return b.startswith(("EPD_VGH", "EPD_VGL", "EPD_VSH", "EPD_VSL"))


def is_power_net(nname: str) -> bool:
    b = net_base(nname)
    if nname in ("GND", "CHASSIS_GND", "VSYS", "VSYS_RAW", "VSYS_HP", "VBUS_IN", "VBUS_B_IN", "VBUS_PROT", "VBUS_B_PROT", "PACK_PLUS", "LDO_3V3", "VDD_TOUCH_1V8"):
        return True
    if nname.startswith(("+", "-")) or b.startswith(("+", "-", "VSYS", "VBUS", "VDD_", "AVDD", "DVDD", "MCU_VCORE", "BATT_")):
        return True
    return False


def is_high_current_net(nname: str) -> bool:
    b = net_base(nname)
    return nname in (
        "VSYS", "VSYS_RAW", "VSYS_HP", "VBUS_IN", "VBUS_B_IN", "VBUS_PROT", "VBUS_B_PROT", "PACK_PLUS",
        "+3V3_SYS_RAW", "+5V0_AUDIO", "-5V0_AUDIO", "+5V0_AUDIO_RAW", "-5V0_AUDIO_RAW",
        "+12V0_HP", "-12V0_HP", "+12V0_HP_RAW", "-12V0_HP_RAW", "+5V0_PERIPH",
        "CHASSIS_GND", MCU_VCORE_NET,
    ) or b in ("MCU_SW", "BATT_PLUS", "BATT_MINUS", "MCU_VCORE")


def is_usb_diff_net(nname: str) -> bool:
    b = net_base(nname)
    return ("USB" in b) and b.endswith(("_DP", "_DM"))


def is_csi2_diff_net(nname: str) -> bool:
    b = net_base(nname)
    return b.startswith(("CAM_CLK_", "CAM_D0_", "CAM_D1_"))


def ref_num(ref: str) -> int:
    m = re.match(r"^[A-Za-z]+(\d+)[A-Za-z]*$", ref)
    return int(m.group(1)) if m else -1


@dataclass(slots=True)
class PadInfo:
    idx: int
    ref: str
    num: str
    net_id: int
    net_name: str
    x: float
    y: float
    hx: float          # half-size X in local pad frame
    hy: float          # half-size Y in local pad frame
    cos_a: float       # cos(-angle) to transform world -> local
    sin_a: float       # sin(-angle)
    is_circle: bool
    drill_r: float     # 0.0 if SMD
    layer_mask: int    # bitmask over LAYERS (bit 0..3)
    is_tht: bool
    is_npth: bool
    fp_x: float
    fp_y: float
    fine_pitch: bool
    bbox: tuple[float, float, float, float]


@dataclass(slots=True)
class ViaObj:
    vid: int
    x: float
    y: float
    diam: float
    drill: float
    net_id: int
    fixed: bool
    route_id: int = -1


@dataclass(slots=True)
class SegObj:
    sid: int
    layer: int
    x0: float
    y0: float
    x1: float
    y1: float
    width: float
    net_id: int
    fixed: bool
    route_id: int = -1


# ---------------------------------------------------------------------------
# Fast exact 2D geometric distance primitives
# ---------------------------------------------------------------------------

def dist_pt_seg(px: float, py: float, x0: float, y0: float, x1: float, y1: float) -> float:
    dx = x1 - x0
    dy = y1 - y0
    l2 = dx * dx + dy * dy
    if l2 <= 1e-12:
        return math.hypot(px - x0, py - y0)
    t = ((px - x0) * dx + (py - y0) * dy) / l2
    if t < 0.0:
        t = 0.0
    elif t > 1.0:
        t = 1.0
    return math.hypot(px - (x0 + t * dx), py - (y0 + t * dy))


def _orient(ax: float, ay: float, bx: float, by: float, cx: float, cy: float) -> float:
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)


def _segs_intersect(ax: float, ay: float, bx: float, by: float, cx: float, cy: float, dx: float, dy: float) -> bool:
    if max(ax, bx) < min(cx, dx) - 1e-9 or max(cx, dx) < min(ax, bx) - 1e-9:
        return False
    if max(ay, by) < min(cy, dy) - 1e-9 or max(cy, dy) < min(ay, by) - 1e-9:
        return False
    o1 = _orient(ax, ay, bx, by, cx, cy)
    o2 = _orient(ax, ay, bx, by, dx, dy)
    o3 = _orient(cx, cy, dx, dy, ax, ay)
    o4 = _orient(cx, cy, dx, dy, bx, by)
    if (o1 * o2 < 0.0) and (o3 * o4 < 0.0):
        return True
    return False


def dist_seg_seg(ax: float, ay: float, bx: float, by: float, cx: float, cy: float, dx: float, dy: float) -> float:
    if _segs_intersect(ax, ay, bx, by, cx, cy, dx, dy):
        return 0.0
    return min(
        dist_pt_seg(ax, ay, cx, cy, dx, dy),
        dist_pt_seg(bx, by, cx, cy, dx, dy),
        dist_pt_seg(cx, cy, ax, ay, bx, by),
        dist_pt_seg(dx, dy, ax, ay, bx, by),
    )


def dist_pt_aabb(px: float, py: float, hx: float, hy: float) -> float:
    dx = abs(px) - hx
    dy = abs(py) - hy
    if dx <= 0.0 and dy <= 0.0:
        return 0.0
    if dx < 0.0:
        dx = 0.0
    if dy < 0.0:
        dy = 0.0
    return math.hypot(dx, dy)


def dist_seg_aabb(x0: float, y0: float, x1: float, y1: float, hx: float, hy: float) -> float:
    """Exact minimum Euclidean distance from segment (x0,y0)-(x1,y1) to axis-aligned box [-hx,hx]x[-hy,hy]."""
    # Quick endpoint inside check
    if (abs(x0) <= hx and abs(y0) <= hy) or (abs(x1) <= hx and abs(y1) <= hy):
        return 0.0
    # Liang-Barsky intersection test
    dx = x1 - x0
    dy = y1 - y0
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x0 + hx), (dx, hx - x0), (-dy, y0 + hy), (dy, hy - y0)):
        if abs(p) < 1e-12:
            if q < 0.0:
                t0 = 2.0
                break
        else:
            r = q / p
            if p < 0.0:
                if r > t1:
                    t0 = 2.0
                    break
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    t0 = 2.0
                    break
                if r < t1:
                    t1 = r
    if t0 <= t1:
        return 0.0
    # Minimum distance between segment and the 4 box edges
    d = min(dist_pt_aabb(x0, y0, hx, hy), dist_pt_aabb(x1, y1, hx, hy))
    for cx, cy in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)):
        dc = dist_pt_seg(cx, cy, x0, y0, x1, y1)
        if dc < d:
            d = dc
    return d


def dist_pt_pad_copper(px: float, py: float, pad: PadInfo) -> float:
    dx = px - pad.x
    dy = py - pad.y
    if pad.is_circle:
        return max(0.0, math.hypot(dx, dy) - pad.hx)
    lx = dx * pad.cos_a - dy * pad.sin_a
    ly = dx * pad.sin_a + dy * pad.cos_a
    return dist_pt_aabb(lx, ly, pad.hx, pad.hy)


def dist_seg_pad_copper(x0: float, y0: float, x1: float, y1: float, pad: PadInfo) -> float:
    if pad.is_circle:
        return max(0.0, dist_pt_seg(pad.x, pad.y, x0, y0, x1, y1) - pad.hx)
    dx0, dy0 = x0 - pad.x, y0 - pad.y
    dx1, dy1 = x1 - pad.x, y1 - pad.y
    lx0 = dx0 * pad.cos_a - dy0 * pad.sin_a
    ly0 = dx0 * pad.sin_a + dy0 * pad.cos_a
    lx1 = dx1 * pad.cos_a - dy1 * pad.sin_a
    ly1 = dx1 * pad.sin_a + dy1 * pad.cos_a
    return dist_seg_aabb(lx0, ly0, lx1, ly1, pad.hx, pad.hy)


def inside_board_edge(x: float, y: float, margin: float) -> bool:
    if x < margin or x > BOARD_W - margin or y < margin or y > BOARD_H - margin:
        return False
    # Check rounded corners of radius CORNER_R
    r = CORNER_R
    eff_r = max(0.0, r - margin)
    if x < r and y < r:
        return (x - r) ** 2 + (y - r) ** 2 <= eff_r * eff_r
    if x > BOARD_W - r and y < r:
        return (x - (BOARD_W - r)) ** 2 + (y - r) ** 2 <= eff_r * eff_r
    if x > BOARD_W - r and y > BOARD_H - r:
        return (x - (BOARD_W - r)) ** 2 + (y - (BOARD_H - r)) ** 2 <= eff_r * eff_r
    if x < r and y > BOARD_H - r:
        return (x - r) ** 2 + (y - (BOARD_H - r)) ** 2 <= eff_r * eff_r
    return True


def seg_in_rf_keepout(x0: float, y0: float, x1: float, y1: float, pad_r: float) -> bool:
    for kx0, ky0, kx1, ky1 in RF_KEEPOUTS:
        cx = 0.5 * (kx0 + kx1)
        cy = 0.5 * (ky0 + ky1)
        hx = 0.5 * (kx1 - kx0) + pad_r
        hy = 0.5 * (ky1 - ky0) + pad_r
        if dist_seg_aabb(x0 - cx, y0 - cy, x1 - cx, y1 - cy, hx, hy) <= 0.0:
            return True
    return False


def pt_in_rf_keepout(x: float, y: float, pad_r: float) -> bool:
    for kx0, ky0, kx1, ky1 in RF_KEEPOUTS:
        if kx0 - pad_r <= x <= kx1 + pad_r and ky0 - pad_r <= y <= ky1 + pad_r:
            return True
    return False


def in_u1_bga_box(x: float, y: float) -> bool:
    return 43.2 <= x <= 54.8 and 68.2 <= y <= 79.8


# ---------------------------------------------------------------------------
# Main Router Engine
# ---------------------------------------------------------------------------

class PCBEngine:
    def __init__(self, board: pcbnew.BOARD, base_pcb_bytes: bytes | None = None):
        self.board = board
        self.base_pcb_bytes = base_pcb_bytes
        self.net_name_to_id: dict[str, int] = {}
        self.net_id_to_name: dict[int, str] = {}
        self.net_id_to_item: dict[int, pcbnew.NETINFO_ITEM] = {}
        self.net_clr: dict[int, float] = {}
        self.net_width: dict[int, float] = {}
        self.net_is_audio: dict[int, bool] = {}
        self.net_is_analog_audio: dict[int, bool] = {}
        self.net_is_epd_hv: dict[int, bool] = {}
        self.chassis_gnd_nid: int = 0
        self.net_touches_u100: dict[int, bool] = {}
        self.net_touches_bga: dict[int, bool] = {}

        self.pads: list[PadInfo] = []
        self.pads_by_net: dict[int, list[PadInfo]] = defaultdict(list)
        self.pads_by_ref: dict[str, list[PadInfo]] = defaultdict(list)
        self.pad_buckets: dict[tuple[int, int], list[PadInfo]] = defaultdict(list)

        self.vias: dict[int, ViaObj] = {}
        self.via_buckets: dict[tuple[int, int], list[int]] = defaultdict(list)
        self.next_vid = 1

        self.segs: dict[int, SegObj] = {}
        self.segs_by_net: dict[int, set[int]] = defaultdict(set)
        self.vias_by_net: dict[int, set[int]] = defaultdict(set)
        self.seg_buckets: list[dict[tuple[int, int], list[int]]] = [defaultdict(list) for _ in range(NL)]
        self.next_sid = 1

        self.routes: dict[int, tuple[int, list[int], list[int], bool]] = {}  # rid -> (net_id, seg_ids, via_ids, locked)
        self.next_rid = 1

        # Per-net forced keepout circles added by DRC self-repair: net_id -> [(x, y, r)]
        self.repair_keepouts: dict[int, list[tuple[float, float, float]]] = defaultdict(list)
        self._pending_reroute_nets: list[int] = []

        # Union-find per net over pad indices + virtual plane node (-1)
        self.uf_parent: dict[int, dict[int, int]] = defaultdict(dict)

        # Fast grid arrays for A* (1D flat arrays: idx = l*NXY + iy*NX + ix)
        # static_pad_net: 0=free, >0=only that net_id allowed, -1=blocked for all
        self.static_pad_net = array.array("i", [0] * (NL * NXY))
        self.static_pad_wide = array.array("i", [0] * (NL * NXY))
        self.static_via_net = array.array("i", [0] * NXY)
        # dyn_net: 0=free, >0=net_id of routed track/via, -2=shared (PathFinder)
        self.dyn_net = array.array("i", [0] * (NL * NXY))
        self.dyn_cnt = array.array("H", [0] * (NL * NXY))
        self.dyn_via_net = array.array("i", [0] * NXY)
        self.dyn_via_cnt = array.array("H", [0] * NXY)
        self.hist_cost = array.array("f", [0.0] * (NL * NXY))

        # A* scratch arrays (generation-stamped, 64-bit float + closed set for zero re-expansion!)
        self.visit_stamp = array.array("I", [0] * (NL * NXY))
        self.closed_stamp = array.array("I", [0] * (NL * NXY))
        self.g_cost = array.array("d", [0.0] * (NL * NXY))
        self.parent_idx = array.array("i", [-1] * (NL * NXY))
        self.cur_stamp = 0

        # Escape points for BGA/fine-pitch pads: pad_idx -> (layer, gx, gy, net_id)
        self.pad_escape: dict[int, tuple[int, int, int]] = {}

        # Metrics
        self.stats = {
            "stage1_gnd_vias": 0,
            "stage1_in6_vias": 0,
            "stage1_vcore_stubs": 0,
            "stage2_bga_escapes": 0,
            "stage2_bga_pofv_vias": 0,
            "stage3_diff_pairs_routed": 0,
            "stage3_audio_guard_vias": 0,
            "stage3_bus_edges": 0,
            "stage4_mst_routed": 0,
            "stage4_ripups": 0,
            "stage5_repair_iters": 0,
        }
        self._native_pf = None
        self.use_native = True
        self.native_threads = 8

        self._static_built = False
        self._load_board()
        self._build_static_grids()
        self._static_built = True

    # ------------------------------------------------------------------
    # Board ingestion & netclass rules
    # ------------------------------------------------------------------

    def _load_board(self) -> None:
        # Collect nets
        nid = 1
        for ni in self.board.GetNetInfo().NetsByName().values():
            nname = ni.GetNetname()
            if not nname:
                continue
            self.net_name_to_id[nname] = nid
            self.net_id_to_name[nid] = nname
            self.net_id_to_item[nid] = ni
            nid += 1

        # Inspect footprints & pads
        fp_fine_pitch: set[str] = set()
        for fp in self.board.GetFootprints():
            ref = fp.GetReference()
            cu_pads = [p for p in fp.Pads() if any(p.IsOnLayer(l) for l in LAYERS) or p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
            if len(cu_pads) >= 8:
                # Estimate min center-to-center distance
                pts = [(p.GetPosition().x / 1e6, p.GetPosition().y / 1e6) for p in cu_pads[:40]]
                md = 99.0
                for i in range(len(pts)):
                    for j in range(i + 1, len(pts)):
                        d = math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1])
                        if 0.05 < d < md:
                            md = d
                if md <= 0.68:
                    fp_fine_pitch.add(ref)

        pidx = 0
        for fp in self.board.GetFootprints():
            ref = fp.GetReference()
            fx, fy = fp.GetPosition().x / 1e6, fp.GetPosition().y / 1e6
            is_fine = ref in fp_fine_pitch
            for pad in fp.Pads():
                lset = pad.GetLayerSet()
                attrib = pad.GetAttribute()
                is_npth = attrib == pcbnew.PAD_ATTRIB_NPTH
                is_tht = attrib == pcbnew.PAD_ATTRIB_PTH
                has_cu = is_tht or any(pad.IsOnLayer(l) for l in LAYERS)
                if not has_cu and not is_npth:
                    continue  # skip paste/mask-only apertures!

                nname = pad.GetNetname()
                net_id = self.net_name_to_id.get(nname, 0) if (nname and not nname.startswith("unconnected-")) else 0
                if nname.startswith("unconnected-"):
                    # Keep unique net_id so foreign traces still clear unconnected pads!
                    net_id = self.net_name_to_id.get(nname, 0)

                px = pad.GetPosition().x / 1e6
                py = pad.GetPosition().y / 1e6
                sx = pad.GetSize().x / 1e6
                sy = pad.GetSize().y / 1e6
                hx = sx * 0.5
                hy = sy * 0.5
                ang_rad = math.radians(-pad.GetOrientationDegrees())
                ca = math.cos(ang_rad)
                sa = math.sin(ang_rad)
                shape = pad.GetShape()
                is_circ = (shape == pcbnew.PAD_SHAPE_CIRCLE) or (shape == pcbnew.PAD_SHAPE_OVAL and abs(sx - sy) < 1e-4)
                ds = pad.GetDrillSize()
                drill_r = max(ds.x, ds.y) / 2e6 if (is_tht or is_npth) else 0.0

                lmask = 0
                if is_tht or is_npth:
                    lmask = (1 << NL) - 1
                else:
                    for li, lid in enumerate(LAYERS):
                        if pad.IsOnLayer(lid):
                            lmask |= (1 << li)

                # World AABB
                ex = abs(hx * ca) + abs(hy * sa)
                ey = abs(hx * sa) + abs(hy * ca)
                r_max = max(ex, ey, drill_r)
                bbox = (px - r_max, py - r_max, px + r_max, py + r_max)

                pi = PadInfo(
                    idx=pidx, ref=ref, num=pad.GetNumber(), net_id=net_id, net_name=nname,
                    x=px, y=py, hx=hx, hy=hy, cos_a=ca, sin_a=sa,
                    is_circle=is_circ, drill_r=drill_r, layer_mask=lmask,
                    is_tht=is_tht, is_npth=is_npth, fp_x=fx, fp_y=fy,
                    fine_pitch=is_fine, bbox=bbox,
                )
                self.pads.append(pi)
                self.pads_by_ref[ref].append(pi)
                if net_id > 0 and has_cu:
                    self.pads_by_net[net_id].append(pi)
                    self.uf_parent[net_id][pidx] = pidx

                bx0 = int(math.floor(bbox[0] - 0.5))
                bx1 = int(math.floor(bbox[2] + 0.5))
                by0 = int(math.floor(bbox[1] - 0.5))
                by1 = int(math.floor(bbox[3] + 0.5))
                for bx in range(bx0, bx1 + 1):
                    for by in range(by0, by1 + 1):
                        self.pad_buckets[(bx, by)].append(pi)
                pidx += 1

        # Union co-located same-net pads on the same footprint (e.g. MH1..MH4 concentric PTH + F.Cu/B.Cu rings)
        for ref, r_pads in self.pads_by_ref.items():
            for i in range(len(r_pads)):
                pa = r_pads[i]
                if pa.net_id <= 0 or pa.net_name.startswith("unconnected-"):
                    continue
                for j in range(i + 1, len(r_pads)):
                    pb = r_pads[j]
                    if pb.net_id == pa.net_id and math.hypot(pa.x - pb.x, pa.y - pb.y) < 0.05:
                        self._uf_union(pa.net_id, pa.idx, pb.idx)

        # Classify every net
        self.chassis_gnd_nid = self.net_name_to_id.get("CHASSIS_GND", 0)
        for nid, nname in self.net_id_to_name.items():
            ps = self.pads_by_net.get(nid, [])
            refs = {p.ref for p in ps}
            touches_bga = bool(refs & {"U1", "U101", "U320"})
            touches_u100 = "U100" in refs
            aud_refs = sum(1 for r in refs if 400 <= ref_num(r) <= 599)
            is_aud_analog = is_audio_analog_net(nname)
            is_epd_hv = is_epd_hv_net(nname)
            has_bay_pad = any(p.x >= 59.0 and p.y >= 69.0 for p in ps)
            is_aud = is_aud_analog or (nname == "CHASSIS_GND") or has_bay_pad or (aud_refs > 0 and (aud_refs >= len(refs) * 0.5 or "DAC" in nname or "AUDIO" in nname or "HP_" in nname or "I2S" in nname or "XU316" in nname))

            self.net_touches_bga[nid] = touches_bga
            self.net_touches_u100[nid] = touches_u100
            self.net_is_audio[nid] = is_aud
            self.net_is_analog_audio[nid] = is_aud_analog
            self.net_is_epd_hv[nid] = is_epd_hv

            is_aud_netclass = is_aud_analog or ("Dual-Mode Headphone Amp" in nname) or ("DAC" in nname) or ("I/V LPF" in nname) or ("I{slash}V LPF" in nname)
            if is_epd_hv:
                self.net_clr[nid] = 0.415  # >= 0.40 mm EPD_HV Safety #8 creepage
                self.net_width[nid] = 0.20
            elif is_aud_netclass:
                self.net_clr[nid] = 0.162  # >= 0.15 mm KiCad AUDIO_SENSITIVE rule
                self.net_width[nid] = 0.20 if is_aud_analog else 0.12
            elif is_power_net(nname):
                self.net_clr[nid] = 0.132  # >= 0.12 KiCad PWR rule
                self.net_width[nid] = 0.30 if is_high_current_net(nname) else 0.25
            elif is_usb_diff_net(nname):
                self.net_clr[nid] = MIN_SPACE
                self.net_width[nid] = 0.149
            elif is_csi2_diff_net(nname):
                self.net_clr[nid] = MIN_SPACE
                self.net_width[nid] = 0.116
            elif touches_bga:
                self.net_clr[nid] = MIN_SPACE
                self.net_width[nid] = 0.10
            else:
                self.net_clr[nid] = MIN_SPACE
                self.net_width[nid] = 0.12

        # Ingest existing fixed vias from build_pcb.py (POFV, thermal, GND fence)
        for trk in self.board.GetTracks():
            if trk.Type() == pcbnew.PCB_VIA_T:
                vx = trk.GetPosition().x / 1e6
                vy = trk.GetPosition().y / 1e6
                diam = trk.GetWidth(pcbnew.F_Cu) / 1e6
                drill = trk.GetDrillValue() / 1e6 if hasattr(trk, "GetDrillValue") else trk.GetDrill() / 1e6
                nname = trk.GetNetname()
                nid = self.net_name_to_id.get(nname, 0)
                bx0, bx1 = int(math.floor(vx - 0.6)), int(math.floor(vx + 0.6))
                by0, by1 = int(math.floor(vy - 0.6)), int(math.floor(vy + 0.6))
                base_pad_hit = False
                for bx in range(bx0, bx1 + 1):
                    for by in range(by0, by1 + 1):
                        for p in self.pad_buckets.get((bx, by), ()):
                            if p.net_id != nid and not p.is_npth:
                                if dist_pt_pad_copper(vx, vy, p) < diam * 0.5 + MIN_SPACE or dist_pt_pad_copper(vx, vy, p) < drill * 0.5 + MIN_H2C_BGA:
                                    base_pad_hit = True
                                    break
                        if base_pad_hit:
                            break
                    if base_pad_hit:
                        break
                if base_pad_hit:
                    continue
                self._register_via(vx, vy, diam, drill, nid, fixed=True, route_id=-1)
                # Connect any same-net pad physically touching this fixed via to virtual plane (-1) if plane net
                if nname == "GND" or nname in IN6_ISLANDS or nname == MCU_VCORE_NET:
                    self._uf_ensure(nid, -1)
                    for pi in self.pads_by_net.get(nid, []):
                        if dist_pt_pad_copper(vx, vy, pi) <= diam * 0.5:
                            self._uf_union(nid, pi.idx, -1)

    def _build_static_grids(self) -> None:
        """Vectorized numpy rasterization of edges, RF keepouts, pads, holes, and fixed vias."""
        xs = np.arange(NX, dtype=np.float32) * GRID
        ys = np.arange(NY, dtype=np.float32) * GRID

        # 1. Board edge & rounded corners mask (True = blocked)
        edge_pad = MIN_EDGE + 0.18
        mx = (xs < edge_pad) | (xs > BOARD_W - edge_pad)
        my = (ys < edge_pad) | (ys > BOARD_H - edge_pad)
        base_blk = np.zeros((NY, NX), dtype=np.bool_)
        base_blk[:, mx] = True
        base_blk[my, :] = True
        # Corner arcs
        r = CORNER_R
        eff_r = max(0.0, r - edge_pad)
        for cx, cy in ((r, r), (BOARD_W - r, r), (BOARD_W - r, BOARD_H - r), (r, BOARD_H - r)):
            ix0 = max(0, int((cx - r) / GRID))
            ix1 = min(NX, int((cx + r) / GRID) + 2)
            iy0 = max(0, int((cy - r) / GRID))
            iy1 = min(NY, int((cy + r) / GRID) + 2)
            gx, gy = np.meshgrid(xs[ix0:ix1], ys[iy0:iy1])
            in_corner = (
                ((gx < r) if cx < BOARD_W / 2 else (gx > BOARD_W - r))
                & ((gy < r) if cy < BOARD_H / 2 else (gy > BOARD_H - r))
            )
            outside_arc = ((gx - cx) ** 2 + (gy - cy) ** 2) > (eff_r ** 2)
            base_blk[iy0:iy1, ix0:ix1] |= (in_corner & outside_arc)

        # 2. Hard RF antenna keepouts across ALL layers
        ko_margin = 0.25
        for kx0, ky0, kx1, ky1 in RF_KEEPOUTS:
            ix0 = max(0, int(math.floor((kx0 - ko_margin) / GRID)))
            ix1 = min(NX, int(math.ceil((kx1 + ko_margin) / GRID)) + 1)
            iy0 = max(0, int(math.floor((ky0 - ko_margin) / GRID)))
            iy1 = min(NY, int(math.ceil((ky1 + ko_margin) / GRID)) + 1)
            base_blk[iy0:iy1, ix0:ix1] = True

        pad_grid = np.zeros((NL, NY, NX), dtype=np.int32)
        pad_grid_w = np.zeros((NL, NY, NX), dtype=np.int32)
        for l in range(NL):
            pad_grid[l][base_blk] = -1
            pad_grid_w[l][base_blk] = -1
        via_grid = np.zeros((NY, NX), dtype=np.int32)
        via_grid[base_blk] = -1

        def mark_disk_or_box(arr2d: np.ndarray, nid_val: int, x0: float, y0: float, x1: float, y1: float) -> None:
            ix0 = max(0, int(math.floor(x0 / GRID)))
            ix1 = min(NX, int(math.ceil(x1 / GRID)) + 1)
            iy0 = max(0, int(math.floor(y0 / GRID)))
            iy1 = min(NY, int(math.ceil(y1 / GRID)) + 1)
            if ix0 >= ix1 or iy0 >= iy1:
                return
            sub = arr2d[iy0:iy1, ix0:ix1]
            if nid_val <= 0:
                sub[:] = -1
            else:
                conflict = (sub != 0) & (sub != nid_val)
                sub[conflict] = -1
                sub[sub == 0] = nid_val

        # 3. Rasterize pads onto standard pad_grid (0.10-0.12mm traces), wide pad_grid_w (0.20-0.30mm traces), and via_grid
        for p in self.pads:
            cu_m = 0.145 if p.fine_pitch else max(0.175, self.net_clr.get(p.net_id, MIN_SPACE) + 0.065)
            cu_mw = 0.165 if p.fine_pitch else max(0.265, self.net_clr.get(p.net_id, MIN_SPACE) + 0.145)
            bx0, by0, bx1, by1 = p.bbox
            nid_mark = p.net_id if (p.net_id > 0 and not p.is_npth) else -1
            for l in range(NL):
                if p.layer_mask & (1 << l):
                    mark_disk_or_box(pad_grid[l], nid_mark, bx0 - cu_m, by0 - cu_m, bx1 + cu_m, by1 + cu_m)
                    mark_disk_or_box(pad_grid_w[l], nid_mark, bx0 - cu_mw, by0 - cu_mw, bx1 + cu_mw, by1 + cu_mw)
            # Drill hole blocks ALL layers for traces (H2C) and vias (H2H)
            if p.drill_r > 0.0:
                hm = p.drill_r + MIN_H2C + 0.065
                hmw = p.drill_r + MIN_H2C + 0.155
                for l in range(NL):
                    mark_disk_or_box(pad_grid[l], nid_mark, p.x - hm, p.y - hm, p.x + hm, p.y + hm)
                    mark_disk_or_box(pad_grid_w[l], nid_mark, p.x - hmw, p.y - hmw, p.x + hmw, p.y + hmw)
                vm = p.drill_r + 0.075 + MIN_H2H  # vs 0.15mm drill POFV via (exact_via_ok checks larger vias!)
                mark_disk_or_box(via_grid, -1 if p.is_npth else nid_mark, p.x - vm, p.y - vm, p.x + vm, p.y + vm)
            else:
                # SMD pad blocks different-net POFV vias (0.25/0.15 mm) on all layers (exact_via_ok checks larger vias!)
                vm = 0.125 + max(MIN_SPACE, self.net_clr.get(p.net_id, MIN_SPACE))
                vm_h = 0.075 + MIN_H2C
                m = max(vm, vm_h)
                mark_disk_or_box(via_grid, nid_mark, bx0 - m, by0 - m, bx1 + m, by1 + m)

        # 4. Rasterize fixed vias for compact 0.25/0.15 mm POFV routing (+0.036 mm inside U1 keeps 0.313 < 0.325 half-pitch!)
        for v in self.vias.values():
            v_h2c = MIN_H2C_BGA if (v.diam <= 0.26 and in_u1_bga_box(v.x, v.y)) else MIN_H2C
            v_pad_m = 0.036 if (v.diam <= 0.26 and in_u1_bga_box(v.x, v.y)) else 0.048
            hm = max(v.diam * 0.5 + MIN_SPACE, v.drill * 0.5 + v_h2c) + v_pad_m
            hmw = max(v.diam * 0.5 + 0.16, v.drill * 0.5 + MIN_H2C) + 0.105
            for l in range(NL):
                mark_disk_or_box(pad_grid[l], v.net_id, v.x - hm, v.y - hm, v.x + hm, v.y + hm)
                mark_disk_or_box(pad_grid_w[l], v.net_id, v.x - hmw, v.y - hmw, v.x + hmw, v.y + hmw)
            vm = max(v.diam * 0.5 + 0.125 + MIN_SPACE, v.drill * 0.5 + 0.075 + MIN_H2H) + 0.01
            mark_disk_or_box(via_grid, v.net_id, v.x - vm, v.y - vm, v.x + vm, v.y + vm)

        self.static_pad_net = array.array("i", pad_grid.ravel().tolist())
        self.static_pad_wide = array.array("i", pad_grid_w.ravel().tolist())
        self.static_via_net = array.array("i", via_grid.ravel().tolist())

        # Precompute In6.Cu power-island hard-exclusion mask (+0.35 mm guard margin)
        # so residual In6.Cu stripline signals NEVER slice any of the 10 compact power islands!
        in6_m = bytearray(NXY)
        in6_margin = 0.35
        for ix0_mm, iy0_mm, ix1_mm, iy1_mm in IN6_ISLANDS.values():
            gx0 = max(0, int(math.floor((ix0_mm - in6_margin) / GRID)))
            gx1 = min(NX - 1, int(math.ceil((ix1_mm + in6_margin) / GRID)))
            gy0 = max(0, int(math.floor((iy0_mm - in6_margin) / GRID)))
            gy1 = min(NY - 1, int(math.ceil((iy1_mm + in6_margin) / GRID)))
            for gy in range(gy0, gy1 + 1):
                row = gy * NX
                for gx in range(gx0, gx1 + 1):
                    in6_m[row + gx] = 1
        self.in6_island_mask = in6_m

    # ------------------------------------------------------------------
    # Union-Find helpers
    # ------------------------------------------------------------------

    def _uf_ensure(self, nid: int, node: int) -> None:
        p = self.uf_parent[nid]
        if node not in p:
            p[node] = node

    def _uf_find(self, nid: int, a: int) -> int:
        p = self.uf_parent[nid]
        if a not in p:
            p[a] = a
            return a
        root = a
        while p[root] != root:
            root = p[root]
        while p[a] != root:
            nxt = p[a]
            p[a] = root
            a = nxt
        return root

    def _uf_union(self, nid: int, a: int, b: int) -> None:
        ra = self._uf_find(nid, a)
        rb = self._uf_find(nid, b)
        if ra != rb:
            self.uf_parent[nid][rb] = ra

    # ------------------------------------------------------------------
    # Spatial hash registration & exact geometric clearance checks
    # ------------------------------------------------------------------

    def _clr_between(self, net_a: int, net_b: int) -> float:
        return max(MIN_SPACE, self.net_clr.get(net_a, MIN_SPACE), self.net_clr.get(net_b, MIN_SPACE))

    def _clr_seg_pad(self, net_id: int, p: PadInfo, x0: float, y0: float, x1: float, y1: float) -> float:
        clr = self._clr_between(net_id, p.net_id)
        if clr > 0.20 and p.fine_pitch and p.ref in ("U300", "J300"):
            # Package-pitch exit exemption (<=0.90 mm from a same-package pad of net_id): matches .kicad_dru
            for sp in self.pads_by_ref.get(p.ref, ()):
                if sp.net_id == net_id:
                    if min(math.hypot(x0 - sp.x, y0 - sp.y), math.hypot(x1 - sp.x, y1 - sp.y)) <= 0.90:
                        return 0.155
        return clr

    def _register_via(self, x: float, y: float, diam: float, drill: float, net_id: int,
                      fixed: bool, route_id: int) -> int:
        vid = self.next_vid
        self.next_vid += 1
        vo = ViaObj(vid=vid, x=x, y=y, diam=diam, drill=drill, net_id=net_id, fixed=fixed, route_id=route_id)
        self.vias[vid] = vo
        self.vias_by_net[net_id].add(vid)
        bx0 = int(math.floor(x - 0.6))
        bx1 = int(math.floor(x + 0.6))
        by0 = int(math.floor(y - 0.6))
        by1 = int(math.floor(y + 0.6))
        for bx in range(bx0, bx1 + 1):
            for by in range(by0, by1 + 1):
                self.via_buckets[(bx, by)].append(vid)
        if self._static_built:
            self._stamp_via_grid(vo, +1)
        return vid

    def _unregister_via(self, vid: int) -> None:
        vo = self.vias.pop(vid, None)
        if vo is None:
            return
        self.vias_by_net[vo.net_id].discard(vid)
        if self._static_built:
            self._stamp_via_grid(vo, -1)
        bx0 = int(math.floor(vo.x - 0.6))
        bx1 = int(math.floor(vo.x + 0.6))
        by0 = int(math.floor(vo.y - 0.6))
        by1 = int(math.floor(vo.y + 0.6))
        for bx in range(bx0, bx1 + 1):
            for by in range(by0, by1 + 1):
                lst = self.via_buckets.get((bx, by))
                if lst and vid in lst:
                    lst.remove(vid)

    def _register_seg(self, layer: int, x0: float, y0: float, x1: float, y1: float,
                      width: float, net_id: int, fixed: bool, route_id: int) -> int:
        sid = self.next_sid
        self.next_sid += 1
        so = SegObj(sid=sid, layer=layer, x0=x0, y0=y0, x1=x1, y1=y1, width=width,
                    net_id=net_id, fixed=fixed, route_id=route_id)
        self.segs[sid] = so
        self.segs_by_net[net_id].add(sid)
        bx0 = int(math.floor(min(x0, x1) - 0.9))
        bx1 = int(math.floor(max(x0, x1) + 0.9))
        by0 = int(math.floor(min(y0, y1) - 0.9))
        by1 = int(math.floor(max(y0, y1) + 0.9))
        bkt = self.seg_buckets[layer]
        for bx in range(bx0, bx1 + 1):
            for by in range(by0, by1 + 1):
                bkt[(bx, by)].append(sid)
        self._stamp_seg_grid(so, +1)
        return sid

    def _unregister_seg(self, sid: int) -> None:
        so = self.segs.pop(sid, None)
        if so is None:
            return
        self.segs_by_net[so.net_id].discard(sid)
        self._stamp_seg_grid(so, -1)
        bx0 = int(math.floor(min(so.x0, so.x1) - 0.9))
        bx1 = int(math.floor(max(so.x0, so.x1) + 0.9))
        by0 = int(math.floor(min(so.y0, so.y1) - 0.9))
        by1 = int(math.floor(max(so.y0, so.y1) + 0.9))
        bkt = self.seg_buckets[so.layer]
        for bx in range(bx0, bx1 + 1):
            for by in range(by0, by1 + 1):
                lst = bkt.get((bx, by))
                if lst and sid in lst:
                    lst.remove(sid)

    def _stamp_seg_grid(self, so: SegObj, delta: int) -> None:
        clr = self.net_clr.get(so.net_id, MIN_SPACE)
        # 0.214mm for 0.10mm trace: strictly > 0.212mm exact spacing AND < 0.250mm (2 cells) for stride-2!
        rad = so.width * 0.5 + clr + 0.052
        ix0 = max(0, int(math.floor((min(so.x0, so.x1) - rad) / GRID)))
        ix1 = min(NX - 1, int(math.ceil((max(so.x0, so.x1) + rad) / GRID)))
        iy0 = max(0, int(math.floor((min(so.y0, so.y1) - rad) / GRID)))
        iy1 = min(NY - 1, int(math.ceil((max(so.y0, so.y1) + rad) / GRID)))
        base = so.layer * NXY
        dn = self.dyn_net
        dc = self.dyn_cnt
        nid = so.net_id
        for iy in range(iy0, iy1 + 1):
            py = iy * GRID
            row = base + iy * NX
            for ix in range(ix0, ix1 + 1):
                if dist_pt_seg(ix * GRID, py, so.x0, so.y0, so.x1, so.y1) <= rad:
                    idx = row + ix
                    if delta > 0:
                        c = dc[idx] + 1
                        dc[idx] = c
                        if c == 1:
                            dn[idx] = nid
                        elif dn[idx] != nid:
                            dn[idx] = -2
                    else:
                        c = max(0, dc[idx] - 1)
                        dc[idx] = c
                        if c == 0:
                            dn[idx] = 0

    def _stamp_via_grid(self, vo: ViaObj, delta: int) -> None:
        # Exact H2C + 0.05mm half-track (tightened inside U1 BGA box so 0.65mm POFV channels stay unsealed!)
        vclr = max(MIN_SPACE, self.net_clr.get(vo.net_id, MIN_SPACE))
        in_bga_pofv = (vo.diam <= 0.26 and vclr <= MIN_SPACE and in_u1_bga_box(vo.x, vo.y))
        v_h2c = MIN_H2C_BGA if in_bga_pofv else MIN_H2C
        rad_t = max(vo.diam * 0.5 + vclr, vo.drill * 0.5 + v_h2c) + (0.036 if in_bga_pofv else 0.050)
        ix0 = max(0, int(math.floor((vo.x - rad_t) / GRID)))
        ix1 = min(NX - 1, int(math.ceil((vo.x + rad_t) / GRID)))
        iy0 = max(0, int(math.floor((vo.y - rad_t) / GRID)))
        iy1 = min(NY - 1, int(math.ceil((vo.y + rad_t) / GRID)))
        r2 = rad_t * rad_t
        dn = self.dyn_net
        dc = self.dyn_cnt
        nid = vo.net_id
        for iy in range(iy0, iy1 + 1):
            dy2 = (iy * GRID - vo.y) ** 2
            for ix in range(ix0, ix1 + 1):
                if (ix * GRID - vo.x) ** 2 + dy2 <= r2:
                    for l in range(NL):
                        idx = l * NXY + iy * NX + ix
                        if delta > 0:
                            c = dc[idx] + 1
                            dc[idx] = c
                            if c == 1:
                                dn[idx] = nid
                            elif dn[idx] != nid:
                                dn[idx] = -2
                        else:
                            c = max(0, dc[idx] - 1)
                            dc[idx] = c
                            if c == 0:
                                dn[idx] = 0
        # Via-to-via grid sized for 0.25/0.15 mm POFV vias (+0.01 mm closes 0.625 mm 5-cell blind spot!)
        rad_v = max(vo.diam * 0.5 + 0.125 + vclr, vo.drill * 0.5 + 0.075 + MIN_H2H) + 0.01
        vx0 = max(0, int(math.floor((vo.x - rad_v) / GRID)))
        vx1 = min(NX - 1, int(math.ceil((vo.x + rad_v) / GRID)))
        vy0 = max(0, int(math.floor((vo.y - rad_v) / GRID)))
        vy1 = min(NY - 1, int(math.ceil((vo.y + rad_v) / GRID)))
        rv2 = rad_v * rad_v
        dvn = self.dyn_via_net
        dvc = self.dyn_via_cnt
        for iy in range(vy0, vy1 + 1):
            dy2 = (iy * GRID - vo.y) ** 2
            row = iy * NX
            for ix in range(vx0, vx1 + 1):
                if (ix * GRID - vo.x) ** 2 + dy2 <= rv2:
                    idx = row + ix
                    if delta > 0:
                        c = dvc[idx] + 1
                        dvc[idx] = c
                        if c == 1:
                            dvn[idx] = nid
                        elif dvn[idx] != nid:
                            dvn[idx] = -2
                    else:
                        c = max(0, dvc[idx] - 1)
                        dvc[idx] = c
                        if c == 0:
                            dvn[idx] = 0

    def exact_via_ok(self, x: float, y: float, diam: float, drill: float, net_id: int,
                     allow_in_pad: bool = False, ignore_route: int = -1,
                     locked_only: bool = False) -> bool:
        r_cu = diam * 0.5
        r_dr = drill * 0.5
        if not inside_board_edge(x, y, MIN_EDGE + r_cu):
            return False
        if pt_in_rf_keepout(x, y, r_cu + 0.20):
            return False
        for kx, ky, kr in self.repair_keepouts.get(net_id, ()):
            if (x - kx) ** 2 + (y - ky) ** 2 < (kr + r_cu) ** 2:
                return False

        bx0 = int(math.floor(x - 0.8))
        bx1 = int(math.floor(x + 0.8))
        by0 = int(math.floor(y - 0.8))
        by1 = int(math.floor(y + 0.8))

        seen_pads: set[int] = set()
        for bx in range(bx0, bx1 + 1):
            for by in range(by0, by1 + 1):
                for p in self.pad_buckets.get((bx, by), ()):
                    if p.idx in seen_pads:
                        continue
                    seen_pads.add(p.idx)
                    if p.net_id == net_id and not p.is_npth:
                        if not allow_in_pad and p.drill_r > 0.0:
                            # Don't drill inside an existing PTH hole
                            if math.hypot(x - p.x, y - p.y) < p.drill_r + r_dr + 0.25:
                                return False
                        continue
                    # Different-net pad or NPTH: check copper clearance AND H2C AND H2H
                    d_cu = dist_pt_pad_copper(x, y, p)
                    clr = self._clr_seg_pad(net_id, p, x, y, x, y)
                    if not p.is_npth:
                        h2c_pad = MIN_H2C_BGA if (p.fine_pitch or p.ref in ("U300", "J300")) else MIN_H2C
                        if d_cu < r_cu + clr:
                            return False
                        if d_cu < r_dr + h2c_pad:
                            return False
                    if p.drill_r > 0.0:
                        dc = math.hypot(x - p.x, y - p.y)
                        if dc < p.drill_r + r_dr + MIN_H2H:
                            return False
                        if dc < p.drill_r + r_cu + MIN_H2C:
                            return False

        seen_vias: set[int] = set()
        for bx in range(bx0, bx1 + 1):
            for by in range(by0, by1 + 1):
                for vid in self.via_buckets.get((bx, by), ()):
                    if vid in seen_vias:
                        continue
                    seen_vias.add(vid)
                    vo = self.vias.get(vid)
                    if vo is None or (ignore_route >= 0 and vo.route_id == ignore_route) or (locked_only and not vo.fixed):
                        continue
                    dc = math.hypot(x - vo.x, y - vo.y)
                    if vo.net_id == net_id:
                        # Avoid overlapping drills even on same net
                        if dc < vo.drill * 0.5 + r_dr + MIN_H2H:
                            return False
                        continue
                    clr = self._clr_between(net_id, vo.net_id)
                    if dc < vo.diam * 0.5 + r_cu + clr:
                        return False
                    if dc < vo.drill * 0.5 + r_dr + MIN_H2H:
                        return False
                    if dc < max(vo.drill * 0.5 + r_cu, vo.diam * 0.5 + r_dr) + MIN_H2C:
                        return False

        # Check segments on ALL 4 routing layers (since through-hole via penetrates all layers!)
        h2c_v = MIN_H2C_BGA if (allow_in_pad and in_u1_bga_box(x, y)) else MIN_H2C
        for l in range(NL):
            bkt = self.seg_buckets[l]
            seen_s: set[int] = set()
            for bx in range(bx0, bx1 + 1):
                for by in range(by0, by1 + 1):
                    for sid in bkt.get((bx, by), ()):
                        if sid in seen_s:
                            continue
                        seen_s.add(sid)
                        so = self.segs.get(sid)
                        if so is None or so.net_id == net_id or (ignore_route >= 0 and so.route_id == ignore_route) or (locked_only and not so.fixed):
                            continue
                        d = dist_pt_seg(x, y, so.x0, so.y0, so.x1, so.y1)
                        clr = self._clr_between(net_id, so.net_id)
                        req = max(r_cu + so.width * 0.5 + clr, r_dr + so.width * 0.5 + h2c_v)
                        if d < req:
                            return False
        return True

    def exact_seg_ok(self, layer: int, x0: float, y0: float, x1: float, y1: float,
                     width: float, net_id: int, bga_mode: bool = False,
                     ignore_route: int = -1, return_blocker: bool = False,
                     locked_only: bool = False):
        hw = width * 0.5
        if not inside_board_edge(x0, y0, MIN_EDGE + hw):
            return (False, -1, x0, y0) if return_blocker else False
        if not inside_board_edge(x1, y1, MIN_EDGE + hw):
            return (False, -1, x1, y1) if return_blocker else False
        if seg_in_rf_keepout(x0, y0, x1, y1, hw + 0.15):
            return (False, -1, 0.5 * (x0 + x1), 0.5 * (y0 + y1)) if return_blocker else False
        for kx, ky, kr in self.repair_keepouts.get(net_id, ()):
            if dist_pt_seg(kx, ky, x0, y0, x1, y1) < kr + hw:
                return (False, -1, kx, ky) if return_blocker else False

        h2c_req = MIN_H2C_BGA if (bga_mode or (in_u1_bga_box(x0, y0) and in_u1_bga_box(x1, y1))) else MIN_H2C
        bx0 = int(math.floor(min(x0, x1) - 0.8))
        bx1 = int(math.floor(max(x0, x1) + 0.8))
        by0 = int(math.floor(min(y0, y1) - 0.8))
        by1 = int(math.floor(max(y0, y1) + 0.8))

        lbit = 1 << layer
        seen_pads: set[int] = set()
        for bx in range(bx0, bx1 + 1):
            for by in range(by0, by1 + 1):
                for p in self.pad_buckets.get((bx, by), ()):
                    if p.idx in seen_pads:
                        continue
                    seen_pads.add(p.idx)
                    if p.net_id == net_id and not p.is_npth:
                        continue
                    if (p.layer_mask & lbit) and not p.is_npth:
                        d_cu = dist_seg_pad_copper(x0, y0, x1, y1, p)
                        clr = self._clr_seg_pad(net_id, p, x0, y0, x1, y1)
                        if d_cu < hw + clr:
                            return (False, -1, p.x, p.y) if return_blocker else False
                    if p.drill_r > 0.0:
                        d_h = dist_pt_seg(p.x, p.y, x0, y0, x1, y1)
                        if d_h < p.drill_r + hw + h2c_req:
                            return (False, -1, p.x, p.y) if return_blocker else False

        seen_vias: set[int] = set()
        for bx in range(bx0, bx1 + 1):
            for by in range(by0, by1 + 1):
                for vid in self.via_buckets.get((bx, by), ()):
                    if vid in seen_vias:
                        continue
                    seen_vias.add(vid)
                    vo = self.vias.get(vid)
                    if vo is None or vo.net_id == net_id or (ignore_route >= 0 and vo.route_id == ignore_route) or (locked_only and not vo.fixed):
                        continue
                    d = dist_pt_seg(vo.x, vo.y, x0, y0, x1, y1)
                    clr = self._clr_between(net_id, vo.net_id)
                    h2c_v = MIN_H2C_BGA if (bga_mode and in_u1_bga_box(vo.x, vo.y)) else MIN_H2C
                    req = max(vo.diam * 0.5 + hw + clr, vo.drill * 0.5 + hw + h2c_v)
                    if d < req:
                        return (False, vo.route_id, vo.x, vo.y) if return_blocker else False

        bkt = self.seg_buckets[layer]
        seen_s: set[int] = set()
        for bx in range(bx0, bx1 + 1):
            for by in range(by0, by1 + 1):
                for sid in bkt.get((bx, by), ()):
                    if sid in seen_s:
                        continue
                    seen_s.add(sid)
                    so = self.segs.get(sid)
                    if so is None or so.net_id == net_id or (ignore_route >= 0 and so.route_id == ignore_route) or (locked_only and not so.fixed):
                        continue
                    d = dist_seg_seg(x0, y0, x1, y1, so.x0, so.y0, so.x1, so.y1)
                    clr = self._clr_between(net_id, so.net_id)
                    if d < hw + so.width * 0.5 + clr:
                        return (False, so.route_id, 0.5 * (so.x0 + so.x1), 0.5 * (so.y0 + so.y1)) if return_blocker else False

        return (True, 0, 0.0, 0.0) if return_blocker else True

    def commit_route(self, net_id: int, segs_spec: list[tuple[int, float, float, float, float, float]],
                     vias_spec: list[tuple[float, float, float, float]], locked: bool = False) -> int:
        rid = self.next_rid
        self.next_rid += 1
        sids: list[int] = []
        vids: list[int] = []
        for l, x0, y0, x1, y1, w in segs_spec:
            if math.hypot(x1 - x0, y1 - y0) < 1e-4:
                continue
            sids.append(self._register_seg(l, x0, y0, x1, y1, w, net_id, fixed=locked, route_id=rid))
        for vx, vy, vd, vdr in vias_spec:
            vids.append(self._register_via(vx, vy, vd, vdr, net_id, fixed=locked, route_id=rid))
        self.routes[rid] = (net_id, sids, vids, locked)
        return rid

    def ripup_route(self, rid: int) -> None:
        info = self.routes.pop(rid, None)
        if info is None:
            return
        _, sids, vids, _ = info
        for sid in sids:
            self._unregister_seg(sid)
        for vid in vids:
            self._unregister_via(vid)

    # ------------------------------------------------------------------
    # Stage 1: Plane-Via Drops (GND, In6.Cu islands, B.Cu MCU_VCORE)
    # ------------------------------------------------------------------

    def stage1_plane_vias(self) -> None:
        t0 = time.time()
        gnd_id = self.net_name_to_id.get("GND", 0)
        if gnd_id > 0:
            self._uf_ensure(gnd_id, -1)
            for p in self.pads_by_net.get(gnd_id, []):
                if p.is_tht:
                    self._uf_union(gnd_id, p.idx, -1)
                    continue
                if self._uf_find(gnd_id, p.idx) == self._uf_find(gnd_id, -1):
                    continue
                # Drop local via into In1/In3/In5 solid GND planes (for U300 QFN GND perimeter pins, tie inward to thermal center pad first!)
                if p.ref == "U300":
                    tied_center = False
                    c_gnds = [cp for cp in self.pads_by_ref.get("U300", []) if cp.net_id == gnd_id and cp.idx != p.idx and cp.hx >= 0.45]
                    c_gnds.sort(key=lambda cp: math.hypot(cp.x - p.x, cp.y - p.y))
                    for cp in c_gnds:
                        if self.exact_seg_ok(0, p.x, p.y, cp.x, cp.y, 0.14, gnd_id):
                            self.commit_route(gnd_id, [(0, p.x, p.y, cp.x, cp.y, 0.14)], [], locked=True)
                            self._uf_union(gnd_id, p.idx, cp.idx)
                            tied_center = True
                            break
                    if tied_center:
                        continue
                pref_d = ((p.fp_x - p.x, p.fp_y - p.y) if p.ref == "U300" else ((0.0, 1.0) if p.ref == "J300" else None))
                if self._drop_local_plane_via(p, gnd_id, inside_rect=None, prefer_dir=pref_d):
                    self._uf_union(gnd_id, p.idx, -1)
                    self.stats["stage1_gnd_vias"] += 1
                else:
                    lyr_g = 0 if (p.layer_mask & 1) else 3
                    g_hit = False
                    for rg in (0.25, 0.50, 0.75, 1.00, 1.25, 1.50, 1.75, 2.00, 2.25):
                        for dx_g, dy_g in ((1, 0), (-1, 0), (0, 1), (0, -1), (0.707, 0.707), (-0.707, 0.707), (0.707, -0.707), (-0.707, -0.707)):
                            vx_g = round((p.x + rg * dx_g) / GRID) * GRID
                            vy_g = round((p.y + rg * dy_g) / GRID) * GRID
                            if self.exact_via_ok(vx_g, vy_g, 0.25, 0.15, gnd_id, allow_in_pad=False) and self.exact_seg_ok(lyr_g, p.x, p.y, vx_g, vy_g, 0.12, gnd_id):
                                self.commit_route(gnd_id, [(lyr_g, p.x, p.y, vx_g, vy_g, 0.12)], [(vx_g, vy_g, 0.25, 0.15)], locked=True)
                                self._uf_union(gnd_id, p.idx, -1)
                                self.stats["stage1_gnd_vias"] += 1
                                g_hit = True
                                break
                        if g_hit:
                            break

        # In6.Cu disjoint power islands
        for nname, rect in IN6_ISLANDS.items():
            nid = self.net_name_to_id.get(nname, 0)
            if nid <= 0:
                continue
            x0, y0, x1, y1 = rect
            # Safe inset so via lands comfortably inside filled In6.Cu copper
            safe_rect = (x0 + 0.55, y0 + 0.55, x1 - 0.55, y1 - 0.55)
            island_pads = [p for p in self.pads_by_net.get(nid, [])
                           if safe_rect[0] <= p.x <= safe_rect[2] and safe_rect[1] <= p.y <= safe_rect[3]]
            if not island_pads:
                continue
            self._uf_ensure(nid, -1)
            for p in island_pads:
                if p.is_tht:
                    self._uf_union(nid, p.idx, -1)
                    continue
                if self._uf_find(nid, p.idx) == self._uf_find(nid, -1):
                    continue
                if self._drop_local_plane_via(p, nid, inside_rect=safe_rect):
                    self._uf_union(nid, p.idx, -1)
                    self.stats["stage1_in6_vias"] += 1

        # B.Cu MCU_VCORE pour stubs from C1..C15 + L1 pad 2 via drop
        vcore_id = self.net_name_to_id.get(MCU_VCORE_NET, 0)
        if vcore_id > 0:
            self._uf_ensure(vcore_id, -1)
            vx0, vy0, vx1, vy1 = MCU_VCORE_RECT
            for p in self.pads_by_net.get(vcore_id, []):
                if self._uf_find(vcore_id, p.idx) == self._uf_find(vcore_id, -1):
                    continue
                if p.layer_mask & (1 << 3):  # B.Cu pad (C1..C15)
                    # Connect straight into MCU_VCORE B.Cu rectangle
                    tx = max(vx0 + 0.4, min(vx1 - 0.4, p.x))
                    ty = max(vy0 + 0.4, min(vy1 - 0.4, p.y))
                    if math.hypot(tx - p.x, ty - p.y) <= 4.0:
                        if self.exact_seg_ok(3, p.x, p.y, tx, ty, 0.25, vcore_id):
                            self.commit_route(vcore_id, [(3, p.x, p.y, tx, ty, 0.25)], [], locked=True)
                            self._uf_union(vcore_id, p.idx, -1)
                            self.stats["stage1_vcore_stubs"] += 1
                            continue
                        if self.exact_seg_ok(3, p.x, p.y, tx, ty, 0.16, vcore_id):
                            self.commit_route(vcore_id, [(3, p.x, p.y, tx, ty, 0.16)], [], locked=True)
                            self._uf_union(vcore_id, p.idx, -1)
                            self.stats["stage1_vcore_stubs"] += 1
                            continue
                elif p.ref == "L1":
                    # Drop twin 0.35/0.20mm vias near L1 pad 2 and connect to MCU_VCORE pour on B.Cu
                    if self._drop_local_plane_via(p, vcore_id, inside_rect=None, prefer_dir=(0.0, 1.0)):
                        self.stats["stage1_vcore_stubs"] += 1

        print(f"[Stage 1] GND vias={self.stats['stage1_gnd_vias']}, In6 vias={self.stats['stage1_in6_vias']}, "
              f"VCORE stubs={self.stats['stage1_vcore_stubs']} ({time.time() - t0:.1f}s)")

    def _drop_local_plane_via(self, pad: PadInfo, net_id: int,
                              inside_rect: tuple[float, float, float, float] | None,
                              prefer_dir: tuple[float, float] | None = None) -> bool:
        layer = 0 if (pad.layer_mask & 1) else (3 if (pad.layer_mask & 8) else 0)
        # First check if an existing same-net plane via is already within 1.25 mm on this side (share via to cut hole congestion!)
        # Skip for U300/J300 GND so Stage 1 never drags a GND trace across EPD_HV pin-exits
        skip_vip_hv = pad.ref in ("U300", "J300") and pad.net_name == "GND"
        bx, by = int(math.floor(pad.x)), int(math.floor(pad.y))
        best_v = None
        best_d = 1.25
        if not skip_vip_hv:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for vid in self.via_buckets.get((bx + dx, by + dy), ()):
                        vo = self.vias.get(vid)
                        if vo is None or vo.net_id != net_id:
                            continue
                        if inside_rect is not None and not (inside_rect[0] <= vo.x <= inside_rect[2] and inside_rect[1] <= vo.y <= inside_rect[3]):
                            continue
                        d = math.hypot(vo.x - pad.x, vo.y - pad.y)
                        if d < best_d:
                            sw = 0.14 if pad.fine_pitch else 0.18
                            if d < 0.05 or self.exact_seg_ok(layer, pad.x, pad.y, vo.x, vo.y, sw, net_id):
                                best_d = d
                                best_v = (vo, sw)
            if best_v is not None:
                vo, sw = best_v
                if best_d >= 0.05:
                    self.commit_route(net_id, [(layer, pad.x, pad.y, vo.x, vo.y, sw)], [], locked=True)
                return True

        use_pofv = pad.fine_pitch or (pad.hx <= 0.25 and pad.hy <= 0.25) or pad.ref.startswith(("U", "J", "K"))
        via_tries = ((0.25, 0.15, 0.14 if pad.fine_pitch else 0.18),) if use_pofv else ((0.35, 0.20, 0.22), (0.25, 0.15, 0.14))

        # Outward bias vector away from footprint center
        if prefer_dir is not None:
            ox, oy = prefer_dir
            ol = math.hypot(ox, oy)
            ox, oy = (ox / ol, oy / ol) if ol > 1e-4 else (1.0, 0.0)
        else:
            rx_fp, ry_fp = pad.x - pad.fp_x, pad.y - pad.fp_y
            if not pad.is_circle and abs(pad.hx - pad.hy) > 0.05:
                if pad.hx > pad.hy:
                    ax, ay = pad.cos_a, -pad.sin_a
                else:
                    ax, ay = pad.sin_a, pad.cos_a
                if ax * rx_fp + ay * ry_fp < 0.0:
                    ax, ay = -ax, -ay
                ox, oy = ax, ay
            else:
                ol = math.hypot(rx_fp, ry_fp)
                ox, oy = (rx_fp / ol, ry_fp / ol) if ol > 1e-4 else (1.0, 0.0)
        base_ang = math.atan2(oy, ox)

        # Try 0.0 mm (via-in-pad for POFV / large pads) then expanding rings up to 2.2 mm
        # Skip via-in-pad on U300/J300 GND so 0.25mm vias don't sit <=0.50mm from neighboring EPD_HV pads
        radii = [0.0] if ((use_pofv or (pad.hx >= 0.45 and pad.hy >= 0.45)) and not skip_vip_hv) else []
        radii += ([0.65, 0.80, 1.00, 1.25, 1.50] if skip_vip_hv else [0.25, 0.38, 0.50, 0.65, 0.80, 1.00, 1.25, 1.50, 1.85, 2.20])

        sx0 = pad.x
        sy0 = (pad.y + 0.35) if (pad.ref == "J300" and pad.net_name == "GND") else pad.y
        for vdiam, vdrill, stub_w in via_tries:
            for r in radii:
                n_ang = 1 if r == 0.0 else max(8, int(2 * math.pi * r / 0.22))
                for k in range(n_ang):
                    # Sweep outward direction first (0, +1, -1, +2, -2, ...)
                    signed_k = (k + 1) // 2 * (1 if k % 2 == 1 else -1) if k > 0 else 0
                    ang = base_ang + (2.0 * math.pi * signed_k / n_ang)
                    vx = pad.x + r * math.cos(ang)
                    vy = pad.y + r * math.sin(ang)
                    if inside_rect is not None:
                        if not (inside_rect[0] <= vx <= inside_rect[2] and inside_rect[1] <= vy <= inside_rect[3]):
                            continue
                    if not self.exact_via_ok(vx, vy, vdiam, vdrill, net_id, allow_in_pad=(r == 0.0)):
                        continue
                    if r > 0.0 and not self.exact_seg_ok(layer, sx0, sy0, vx, vy, stub_w, net_id):
                        # Try thinner stub for fine-pitch
                        if not self.exact_seg_ok(layer, sx0, sy0, vx, vy, 0.095, net_id):
                            continue
                        use_w = 0.095
                    else:
                        use_w = stub_w
                    segs = [(layer, sx0, sy0, vx, vy, use_w)] if r > 1e-4 else []
                    self.commit_route(net_id, segs, [(vx, vy, vdiam, vdrill)], locked=True)
                    return True
        return False

    # ------------------------------------------------------------------
    # Stage 2: POFV BGA Escape (U1, U101, U320)
    # ------------------------------------------------------------------

    def stage2_bga_escape(self) -> None:
        t0 = time.time()
        self._escape_u1()
        self._escape_u100()
        self._escape_u101()
        self._escape_u320()
        self._escape_fine_pitch_qfns()
        self._protect_local_pour_zones()
        print(f"[Stage 2] BGA/TSOP/QFN escapes={self.stats['stage2_bga_escapes']}, "
              f"POFV signal vias={self.stats['stage2_bga_pofv_vias']} ({time.time() - t0:.1f}s)")

    def _protect_local_pour_zones(self) -> None:
        """Reserve empty F.Cu MCU_SW & B.Cu MCU_VCORE pour cores so Stage 4 tracks never slice them."""
        zone_specs = [
            (0, self.net_name_to_id.get("/RA8P1 internal core regulator/MCU_SW", 0), (44.25, 60.55, 48.95, 67.65)),
            (3, self.net_name_to_id.get(MCU_VCORE_NET, 0), (42.60, 68.60, 55.40, 79.40)),
        ]
        for lyr, znid, (zx0, zy0, zx1, zy1) in zone_specs:
            if znid <= 0:
                continue
            lbit = 1 << lyr
            foreign_pads = [
                p for p in self.pads
                if (p.layer_mask & lbit) and p.net_id != znid
                and zx0 - 1.5 <= p.x <= zx1 + 1.5 and zy0 - 1.5 <= p.y <= zy1 + 1.5
            ]
            gx0 = max(2, int(math.ceil(zx0 / GRID)))
            gx1 = min(NX - 3, int(math.floor(zx1 / GRID)))
            gy0 = max(2, int(math.ceil(zy0 / GRID)))
            gy1 = min(NY - 3, int(math.floor(zy1 / GRID)))
            base_l = lyr * NXY
            for gy in range(gy0, gy1 + 1):
                py = gy * GRID
                row = base_l + gy * NX
                for gx in range(gx0, gx1 + 1):
                    idx = row + gx
                    if self.static_pad_net[idx] != 0 or self.dyn_net[idx] != 0:
                        continue
                    px = gx * GRID
                    if any(abs(px - fp.x) < max(fp.hx, fp.hy) + 0.75 and abs(py - fp.y) < max(fp.hx, fp.hy) + 0.75 for fp in foreign_pads):
                        continue
                    self.static_pad_net[idx] = znid
                    self.static_pad_wide[idx] = znid

    def _escape_fine_pitch_qfns(self) -> None:
        """Staggered outward fanout for 0.40/0.50mm fine-pitch QFNs (skips U300/J300 so Stage 3A-HV routes EPD_HV first!)."""
        qfn_refs = ("U400", "U201", "U201B", "U200", "U200B", "U203", "U207", "U213", "U415", "U419", "U429", "U437", "U442", "U450", "U314", "J304", "U325", "U326")
        bay_x0, bay_y0 = int(60.0 / GRID), int(70.0 / GRID)
        for ref in qfn_refs:
            pads = self.pads_by_ref.get(ref, [])
            if not pads:
                continue
            sig_pads = [
                p for p in pads
                if p.idx not in self.pad_escape
                and p.net_id > 0
                and not p.net_name.startswith("unconnected-")
                and p.net_name != "GND"
                and p.net_name not in IN6_ISLANDS
                and not is_epd_hv_net(p.net_name)
                and not p.is_tht
                and len(self.pads_by_net.get(p.net_id, [])) >= 2
            ]
            # Sort around perimeter so adjacent pads stagger cleanly into alternating rings
            sig_pads.sort(key=lambda p: math.atan2(p.y - p.fp_y, p.x - p.fp_x))
            for idx, p in enumerate(sig_pads):
                rx_fp, ry_fp = p.x - p.fp_x, p.y - p.fp_y
                if not p.is_circle and abs(p.hx - p.hy) > 0.04:
                    ax, ay = (p.cos_a, -p.sin_a) if p.hx > p.hy else (p.sin_a, p.cos_a)
                    if ax * rx_fp + ay * ry_fp < 0.0:
                        ax, ay = -ax, -ay
                else:
                    ol = math.hypot(rx_fp, ry_fp)
                    if ol < 1e-4:
                        continue
                    ax, ay = rx_fp / ol, ry_fp / ol
                p_lyr = 0 if (p.layer_mask & 1) else (3 if (p.layer_mask & 8) else 0)
                is_aud = self.net_is_audio.get(p.net_id, False)
                ring_order = ((0.75, 1.45, 2.15), (1.45, 2.15, 0.75), (2.15, 1.10, 1.80))[idx % 3]
                for dist_mm in ring_order:
                    vx = round((p.x + ax * dist_mm) / GRID) * GRID
                    vy = round((p.y + ay * dist_mm) / GRID) * GRID
                    gx, gy = int(round(vx / GRID)), int(round(vy / GRID))
                    if not (3 <= gx < NX - 3 and 3 <= gy < NY - 3):
                        continue
                    if not self.exact_via_ok(vx, vy, 0.25, 0.15, p.net_id):
                        continue
                    if not self.exact_seg_ok(p_lyr, p.x, p.y, vx, vy, 0.10, p.net_id):
                        continue
                    # Pick inner layer (In2 / In4 / open In6 corridor outside islands & outside Quiet Analog Bay)
                    can_in6 = (self.in6_island_mask[gy * NX + gx] == 0) and (is_aud or not (gx >= bay_x0 and gy >= bay_y0))
                    cand_lyrs = (1, 2, 4) if can_in6 else (1, 2)
                    lyr = cand_lyrs[idx % len(cand_lyrs)]
                    self.commit_route(p.net_id, [(p_lyr, p.x, p.y, vx, vy, 0.10)], [(vx, vy, 0.25, 0.15)], locked=True)
                    self.pad_escape[p.idx] = (lyr, gx, gy)
                    self.stats["stage2_bga_escapes"] += 1
                    self.stats["stage2_bga_pofv_vias"] += 1
                    break

    def _escape_u100(self) -> None:
        """0.8mm 54-TFBGA (IS42S16320F-6BLI) outer radial F.Cu + inner POFV In2/In4 escape."""
        pads = self.pads_by_ref.get("U100", [])
        if not pads:
            return
        fx, fy = pads[0].fp_x, pads[0].fp_y
        sig_pads = sorted(
            [p for p in pads if p.net_id > 0 and not p.net_name.startswith("unconnected-") and not is_power_net(p.net_name)],
            key=lambda p: (abs(p.x - fx), p.y),
            reverse=True,
        )
        for idx, p in enumerate(sig_pads):
            rx, ry = p.x - fx, p.y - fy
            is_outer = abs(rx) > 2.6 or abs(ry) > 2.6
            if is_outer:
                dx = (1.0 if rx > 0.4 else (-1.0 if rx < -0.4 else 0.0)) * 0.875
                dy = (1.0 if abs(ry) >= 2.8 and ry > 0 else (-1.0 if abs(ry) >= 2.8 and ry < 0 else 0.0)) * 0.875
                if dx == 0.0 and dy == 0.0:
                    dx = 0.875 if rx >= 0 else -0.875
                gx, gy = int(round((p.x + dx) / GRID)), int(round((p.y + dy) / GRID))
                tx, ty = gx * GRID, gy * GRID
                if self.exact_seg_ok(0, p.x, p.y, tx, ty, 0.10, p.net_id):
                    self.commit_route(p.net_id, [(0, p.x, p.y, tx, ty, 0.10)], [], locked=True)
                    self.pad_escape[p.idx] = (0, gx, gy)
                    self.stats["stage2_bga_escapes"] += 1
                    continue
            # Inner col (cols 2,3,7,8) -> POFV via-in-pad to In2.Cu / In4.Cu and escape horizontally
            if self.exact_via_ok(p.x, p.y, 0.25, 0.15, p.net_id, allow_in_pad=True):
                sx_dir = -1.0 if rx < 0 else 1.0
                for lyr in ((1, 2) if idx % 2 == 0 else (2, 1)):
                    ex = fx + sx_dir * (4.25 if (idx % 2 == 0) else 4.875)
                    ey = p.y + (0.25 if ry >= 0 else -0.25)
                    gx, gy = int(round(ex / GRID)), int(round(ey / GRID))
                    tx, ty = gx * GRID, gy * GRID
                    if self.exact_seg_ok(lyr, p.x, p.y, p.x, ty, 0.10, p.net_id) and \
                       self.exact_seg_ok(lyr, p.x, ty, tx, ty, 0.10, p.net_id):
                        self.commit_route(
                            p.net_id,
                            [(lyr, p.x, p.y, p.x, ty, 0.10), (lyr, p.x, ty, tx, ty, 0.10)],
                            [(p.x, p.y, 0.25, 0.15)],
                            locked=True,
                        )
                        self.pad_escape[p.idx] = (lyr, gx, gy)
                        self.stats["stage2_bga_escapes"] += 1
                        self.stats["stage2_bga_pofv_vias"] += 1
                        break

    def _peer_target_dir(self, pad: PadInfo) -> tuple[float, float]:
        peers = [p for p in self.pads_by_net.get(pad.net_id, []) if p.ref != pad.ref]
        if not peers:
            return (pad.x - pad.fp_x, pad.y - pad.fp_y)
        cx = sum(p.x for p in peers) / len(peers)
        cy = sum(p.y for p in peers) / len(peers)
        return (cx - pad.x, cy - pad.y)

    def _escape_u1(self) -> None:
        u1_pads = self.pads_by_ref.get("U1", [])
        if not u1_pads:
            return
        ux, uy = u1_pads[0].fp_x, u1_pads[0].fp_y  # (49.0, 74.0)
        pitch = 0.65
        # Map (ix, iy) in 0..16 -> pad
        grid_pads: dict[tuple[int, int], PadInfo] = {}
        sig_balls: list[tuple[int, int, int, PadInfo]] = []  # (ring, ix, iy, pad)
        for p in u1_pads:
            ix = int(round((p.x - ux) / pitch)) + 8
            iy = int(round((p.y - uy) / pitch)) + 8
            grid_pads[(ix, iy)] = p
            if p.net_id <= 0 or p.net_name.startswith("unconnected-"):
                continue
            if p.net_name == "GND" or p.net_name in IN6_ISLANDS or p.net_name == MCU_VCORE_NET or p.net_name == "/RA8P1 internal core regulator/MCU_SW":
                continue  # Plane PWR already POFV-via'd; MCU_SW handled by F.Cu local pour
            ring = min(ix, 16 - ix, iy, 16 - iy)
            sig_balls.append((ring, ix, iy, p))

        # Edge coordinates outside U1 BGA shadow
        x_west_out = ux - 8 * pitch - 0.85   # ~42.95
        x_east_out = ux + 8 * pitch + 0.85   # ~55.05
        y_north_out = uy - 8 * pitch - 0.85  # ~67.95
        y_south_out = uy + 8 * pitch + 0.85  # ~80.05

        # Track occupied escape channels: (layer, side, ch_idx) -> used
        # side in ('N','S','E','W'), ch_idx in 0..15 (midpoint between row/col ch_idx and ch_idx+1)
        used_ch: set[tuple[int, str, int]] = set()
        # Pass A: Ring 0 & Ring 1 direct F.Cu escapes first (saves inner-layer channels!)
        inner_queue: list[tuple[int, int, int, PadInfo]] = []
        sig_balls.sort(key=lambda t: (t[0], t[1], t[2]))

        for ring, ix, iy, p in sig_balls:
            d_w, d_e, d_n, d_s = ix, 16 - ix, iy, 16 - iy
            quad_sides = sorted([("W", d_w), ("E", d_e), ("N", d_n), ("S", d_s)], key=lambda s: s[1])

            if ring == 0:
                escaped = False
                for side, _ in quad_sides:
                    for stag in (((ix + iy) % 3) * 0.375, 0.0, 0.5, 1.0):
                        if side == "W" and ix == 0:
                            ex, ey = x_west_out - stag, p.y
                        elif side == "E" and ix == 16:
                            ex, ey = x_east_out + stag, p.y
                        elif side == "N" and iy == 0:
                            ex, ey = p.x, y_north_out - stag
                        elif side == "S" and iy == 16:
                            ex, ey = p.x, y_south_out + stag
                        else:
                            continue
                        gx = int(round(ex / GRID))
                        gy = int(round(ey / GRID))
                        tx, ty = gx * GRID, gy * GRID
                        if self.exact_seg_ok(0, p.x, p.y, tx, ty, 0.095, p.net_id, bga_mode=True):
                            self.commit_route(p.net_id, [(0, p.x, p.y, tx, ty, 0.095)], [], locked=True)
                            self.pad_escape[p.idx] = (0, gx, gy)
                            self.stats["stage2_bga_escapes"] += 1
                            escaped = True
                            break
                    if escaped:
                        break
                if escaped:
                    continue

            if ring == 1:
                escaped_fcu = False
                for side, _ in quad_sides:
                    if side == "W" and ix == 1:
                        cand_chs = [c for c in (iy - 1, iy) if 0 <= c <= 15]
                    elif side == "E" and ix == 15:
                        cand_chs = [c for c in (iy - 1, iy) if 0 <= c <= 15]
                    elif side == "N" and iy == 1:
                        cand_chs = [c for c in (ix - 1, ix) if 0 <= c <= 15]
                    elif side == "S" and iy == 15:
                        cand_chs = [c for c in (ix - 1, ix) if 0 <= c <= 15]
                    else:
                        continue
                    for ch in cand_chs:
                        if (0, side, ch) in used_ch:
                            continue
                        if self._try_bga_channel(p, ux, uy, pitch, 0, side, ch, need_via=False,
                                                 x_west_out=x_west_out, x_east_out=x_east_out,
                                                 y_north_out=y_north_out, y_south_out=y_south_out,
                                                 w=0.092):
                            used_ch.add((0, side, ch))
                            escaped_fcu = True
                            break
                    if escaped_fcu:
                        break
                if escaped_fcu:
                    continue

            inner_queue.append((ring, ix, iy, p))

        # Pass B: All remaining inner balls deepest-first (ring 5->4->3->2->1) via POFV to In2/In4/B.Cu!
        inner_queue.sort(key=lambda t: (-t[0], t[1], t[2]))
        for ring, ix, iy, p in inner_queue:
            d_w, d_e, d_n, d_s = ix, 16 - ix, iy, 16 - iy
            quad_sides = sorted([("W", d_w), ("E", d_e), ("N", d_n), ("S", d_s)], key=lambda s: s[1])

            # Inner rings (or any Ring 0/1 fallback): POFV 0.25/0.15 mm via-in-pad -> In2/In4/B.Cu!
            # NEVER route U1 interior on In6.Cu (4) so the compact +3V3_MCU island under U1 stays 100% solid!
            escaped_inner = False
            for allow_shift in (False, True):
                for side, _ in quad_sides:
                    pref_lyrs = (1, 2, 3) if side in ("E", "W") else (2, 1, 3)
                    for lyr in pref_lyrs:
                        base_ch = iy if side in ("E", "W") else ix
                        if not allow_shift:
                            cand_chs = [c for c in (base_ch - 1, base_ch) if 0 <= c <= 15]
                        else:
                            cand_chs = [c for off in range(0, 6) for c in (base_ch - off, base_ch + off) if 0 <= c <= 15]
                            cand_chs = list(dict.fromkeys(cand_chs))
                        for ch in cand_chs:
                            if (lyr, side, ch) in used_ch:
                                continue
                            if self._try_bga_channel(p, ux, uy, pitch, lyr, side, ch, need_via=True,
                                                     x_west_out=x_west_out, x_east_out=x_east_out,
                                                     y_north_out=y_north_out, y_south_out=y_south_out,
                                                     w=0.092):
                                used_ch.add((lyr, side, ch))
                                escaped_inner = True
                                break
                        if escaped_inner:
                            break
                    if escaped_inner:
                        break
                if escaped_inner:
                    break

            if not escaped_inner:
                # Exact 16x16 BGA midpoint-lattice BFS across In2.Cu, In4.Cu, B.Cu (keeps +3V3_MCU In6.Cu solid!)
                if self._bga_lattice_escape(p, ix, iy, ux, uy, pitch, x_west_out, x_east_out, y_north_out, y_south_out, w=0.090, try_layers=(1, 2, 3)):
                    escaped_inner = True
                elif self._bga_lattice_escape(p, ix, iy, ux, uy, pitch, x_west_out, x_east_out, y_north_out, y_south_out, w=0.090, try_layers=(0, 1, 2, 3)):
                    escaped_inner = True

            if not escaped_inner:
                if self.exact_via_ok(p.x, p.y, 0.25, 0.15, p.net_id, allow_in_pad=True):
                    self.commit_route(p.net_id, [], [(p.x, p.y, 0.25, 0.15)], locked=True)
                    self.stats["stage2_bga_pofv_vias"] += 1

    def _bga_lattice_escape(self, p: PadInfo, ix: int, iy: int, ux: float, uy: float, pitch: float,
                            x_west_out: float, x_east_out: float, y_north_out: float, y_south_out: float,
                            w: float, try_layers: tuple[int, ...] = (1, 2, 3), reuse_existing_via: bool = False) -> bool:
        """256-node BFS on the exact 0.65mm BGA midpoint lattice (cx,cy in 0..15) to escape any ball cleanly."""
        has_existing = reuse_existing_via and any(
            vo.net_id == p.net_id and math.hypot(vo.x - p.x, vo.y - p.y) < 0.08
            for vo in self.vias.values()
        )
        if not has_existing and not self.exact_via_ok(p.x, p.y, 0.25, 0.15, p.net_id, allow_in_pad=True):
            return False
        from collections import deque

        def mxy(cx: int, cy: int) -> tuple[float, float]:
            return (ux + (cx - 7.5) * pitch, uy + (cy - 7.5) * pitch)

        # 4 surrounding midpoints around ball (ix, iy)
        starts = [(cx, cy) for cx in (ix - 1, ix) for cy in (iy - 1, iy) if 0 <= cx <= 15 and 0 <= cy <= 15]

        for layer in try_layers:
            base_l = layer * NXY
            q = deque()
            parent: dict[tuple[int, int], tuple[int, int] | None] = {}
            for s in starts:
                sx, sy = mxy(s[0], s[1])
                if self.exact_seg_ok(layer, p.x, p.y, sx, sy, w, p.net_id, bga_mode=True):
                    q.append(s)
                    parent[s] = None

            found_exit = None
            while q:
                cx, cy = q.popleft()
                # Check if on perimeter -> try exiting straight outside U1!
                exit_opts = []
                if cx == 0:
                    exit_opts.append(("W", x_west_out, mxy(cx, cy)[1]))
                if cx == 15:
                    exit_opts.append(("E", x_east_out, mxy(cx, cy)[1]))
                if cy == 0:
                    exit_opts.append(("N", mxy(cx, cy)[0], y_north_out))
                if cy == 15:
                    exit_opts.append(("S", mxy(cx, cy)[0], y_south_out))
                if exit_opts:
                    mx, my = mxy(cx, cy)
                    for side, ex0, ey0 in exit_opts:
                        stags_l = (3.125, 3.625, 4.25, 4.875, 5.625, 6.50) if layer == 3 else (0.125, 0.375, 0.75, 1.125, 1.625, 2.25, 3.00, 3.875, 4.75, 5.625, 6.50)
                        for stag in stags_l:
                            ex = ex0 + (-stag if side == "W" else (stag if side == "E" else 0.0))
                            ey = ey0 + (-stag if side == "N" else (stag if side == "S" else 0.0))
                            gx, gy = int(round(ex / GRID)), int(round(ey / GRID))
                            if not (2 <= gx < NX - 2 and 2 <= gy < NY - 2):
                                continue
                            tx, ty = gx * GRID, gy * GRID
                            if not self.exact_seg_ok(layer, mx, my, ex, ey, w, p.net_id, bga_mode=True):
                                continue
                            if math.hypot(tx - ex, ty - ey) > 1e-4 and not self.exact_seg_ok(layer, ex, ey, tx, ty, w, p.net_id, bga_mode=True):
                                continue
                            if any(
                                (self.static_pad_net[base_l + (gy + dy) * NX + (gx + dx)] in (0, p.net_id))
                                and (self.dyn_net[base_l + (gy + dy) * NX + (gx + dx)] in (0, p.net_id))
                                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                            ):
                                found_exit = ((cx, cy), ex, ey, gx, gy, tx, ty)
                                break
                        if found_exit is not None:
                            break
                    if found_exit is not None:
                        break

                mx, my = mxy(cx, cy)
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ncx, ncy = cx + dx, cy + dy
                    if 0 <= ncx <= 15 and 0 <= ncy <= 15 and (ncx, ncy) not in parent:
                        nx_m, ny_m = mxy(ncx, ncy)
                        if self.exact_seg_ok(layer, mx, my, nx_m, ny_m, w, p.net_id, bga_mode=True):
                            parent[(ncx, ncy)] = (cx, cy)
                            q.append((ncx, ncy))

            if found_exit is not None:
                end_node, ex, ey, gx, gy, tx, ty = found_exit
                pts = []
                cur = end_node
                while cur is not None:
                    pts.append(mxy(cur[0], cur[1]))
                    cur = parent[cur]
                pts.reverse()
                segs = [(layer, p.x, p.y, pts[0][0], pts[0][1], w)]
                for i in range(len(pts) - 1):
                    segs.append((layer, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], w))
                segs.append((layer, pts[-1][0], pts[-1][1], ex, ey, w))
                if math.hypot(tx - ex, ty - ey) > 1e-4:
                    segs.append((layer, ex, ey, tx, ty, w))
                vias_add = [] if has_existing else [(p.x, p.y, 0.25, 0.15)]
                self.commit_route(p.net_id, segs, vias_add, locked=True)
                self.pad_escape[p.idx] = (layer, gx, gy)
                self.stats["stage2_bga_escapes"] += 1
                if vias_add:
                    self.stats["stage2_bga_pofv_vias"] += 1
                return True
        return False

    def _try_bga_channel(self, p: PadInfo, ux: float, uy: float, pitch: float,
                         layer: int, side: str, ch: int, need_via: bool,
                         x_west_out: float, x_east_out: float,
                         y_north_out: float, y_south_out: float, w: float) -> bool:
        if need_via and not self.exact_via_ok(p.x, p.y, 0.25, 0.15, p.net_id, allow_in_pad=True):
            return False

        ch_coord = (ch - 7.5) * pitch
        base_l = layer * NXY

        # Helper: check terminal reaches >= 25 open cells on its layer (never park in a dead-end pocket!)
        def terminal_not_pocket(lyr: int, gx: int, gy: int, nid: int) -> bool:
            base = lyr * NXY
            q = [(gx, gy)]
            seen = {(gx, gy)}
            while q and len(seen) < 28:
                cx0, cy0 = q.pop()
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx0 + dx, cy0 + dy
                    if 2 <= nx < NX - 2 and 2 <= ny < NY - 2 and (nx, ny) not in seen:
                        ni = base + ny * NX + nx
                        if self.static_pad_net[ni] in (0, nid) and self.dyn_net[ni] in (0, nid):
                            seen.add((nx, ny))
                            q.append((nx, ny))
            return len(seen) >= 25

        # 45-degree Starburst Radial Fanout on inner/bottom layers (In2/In4/B.Cu):
        # Spreads 0.65mm BGA pitch -> 1.20mm pitch at staggered per-layer exit rings
        # (In2: +3.5mm, In4: +5.0mm, B.Cu: +6.5mm) so vias at tips NEVER form a 4-layer curtain!
        if layer == 0:
            stag_opts = ((ch % 4) * 0.50, 0.0, 0.375, 0.875, 1.50)
        elif layer == 1:
            stag_opts = (2.25, 1.50, 0.875, 0.375)
        elif layer == 2:
            stag_opts = (3.00, 2.125, 1.25, 0.50)
        elif layer == 4:
            stag_opts = (2.25, 1.50, 0.75, 0.25)
        else:
            stag_opts = (3.50, 2.50, 1.625, 0.875)

        ch_off = ch - 7.5  # -7.5 .. +7.5
        fan_sgn = 1.0 if ch_off >= 0.0 else -1.0

        for stag in stag_opts:
            # Diagonal radial spread proportional to distance from center channel (0.65mm -> ~1.18mm pitch!)
            fan_diag = min(max(0.0, stag - 0.50), abs(ch_off) * 0.52) if (layer > 0 and stag >= 1.5) else 0.0
            if side in ("W", "E"):
                cy = uy + ch_coord
                sx_dir = -1.0 if side == "W" else 1.0
                sy_step = 1.0 if cy >= p.y else -1.0
                m1x = p.x + sx_dir * (pitch * 0.5)
                m1y = p.y + sy_step * (pitch * 0.5)
                m2x = m1x
                m2y = cy
                base_ex = x_west_out if side == "W" else x_east_out
                if fan_diag > 0.15:
                    f0x, f0y = base_ex + sx_dir * 0.25, cy
                    f1x, f1y = f0x + sx_dir * fan_diag, cy + fan_sgn * fan_diag
                    ex = base_ex + sx_dir * stag
                    ey = f1y
                    # Ensure monotonic outward X
                    if (sx_dir < 0 and ex > f1x) or (sx_dir > 0 and ex < f1x):
                        ex = f1x
                    pts_out = [(m2x, m2y), (f0x, f0y), (f1x, f1y), (ex, ey)]
                else:
                    ex = base_ex + sx_dir * stag
                    ey = cy
                    pts_out = [(m2x, m2y), (ex, ey)]
            else:
                cx = ux + ch_coord
                sy_dir = -1.0 if side == "N" else 1.0
                sx_step = 1.0 if cx >= p.x else -1.0
                m1x = p.x + sx_step * (pitch * 0.5)
                m1y = p.y + sy_dir * (pitch * 0.5)
                m2x = cx
                m2y = m1y
                base_ey = y_north_out if side == "N" else y_south_out
                if fan_diag > 0.15:
                    f0x, f0y = cx, base_ey + sy_dir * 0.25
                    f1x, f1y = cx + fan_sgn * fan_diag, f0y + sy_dir * fan_diag
                    ex = f1x
                    ey = base_ey + sy_dir * stag
                    if (sy_dir < 0 and ey > f1y) or (sy_dir > 0 and ey < f1y):
                        ey = f1y
                    pts_out = [(m2x, m2y), (f0x, f0y), (f1x, f1y), (ex, ey)]
                else:
                    ex = cx
                    ey = base_ey + sy_dir * stag
                    pts_out = [(m2x, m2y), (ex, ey)]

            gx = int(round(ex / GRID))
            gy = int(round(ey / GRID))
            if not (2 <= gx < NX - 2 and 2 <= gy < NY - 2):
                continue
            tx, ty = gx * GRID, gy * GRID

            segs = [
                (layer, p.x, p.y, m1x, m1y, w),
                (layer, m1x, m1y, m2x, m2y, w),
            ]
            for pi_o in range(len(pts_out) - 1):
                segs.append((layer, pts_out[pi_o][0], pts_out[pi_o][1], pts_out[pi_o + 1][0], pts_out[pi_o + 1][1], w))
            segs.append((layer, ex, ey, tx, ty, w))
            ok = True
            for l, a, b, c, d, sw in segs:
                if math.hypot(c - a, d - b) < 1e-4:
                    continue
                if not self.exact_seg_ok(l, a, b, c, d, sw, p.net_id, bga_mode=True):
                    ok = False
                    break
            if not ok:
                continue

            if not terminal_not_pocket(layer, gx, gy, p.net_id):
                continue

            vias = [(p.x, p.y, 0.25, 0.15)] if need_via else []
            self.commit_route(p.net_id, segs, vias, locked=True)
            self.pad_escape[p.idx] = (layer, gx, gy)
            self.stats["stage2_bga_escapes"] += 1
            if need_via:
                self.stats["stage2_bga_pofv_vias"] += 1
            return True
        return False

    def _escape_u101(self) -> None:
        pads = self.pads_by_ref.get("U101", [])
        if not pads:
            return
        fx, fy = pads[0].fp_x, pads[0].fp_y
        for p in pads:
            if p.net_id <= 0 or p.net_name.startswith("unconnected-") or is_power_net(p.net_name):
                continue
            rx, ry = p.x - fx, p.y - fy
            is_outer = abs(rx) > 1.5 or abs(ry) > 1.5
            if is_outer:
                # Radial escape on F.Cu
                dx = (1.0 if rx > 0.5 else (-1.0 if rx < -0.5 else 0.0)) * 1.0
                dy = (1.0 if ry > 0.5 else (-1.0 if ry < -0.5 else 0.0)) * 1.0
                gx, gy = int(round((p.x + dx) / GRID)), int(round((p.y + dy) / GRID))
                tx, ty = gx * GRID, gy * GRID
                if self.exact_seg_ok(0, p.x, p.y, tx, ty, 0.10, p.net_id):
                    self.commit_route(p.net_id, [(0, p.x, p.y, tx, ty, 0.10)], [], locked=True)
                    self.pad_escape[p.idx] = (0, gx, gy)
                    self.stats["stage2_bga_escapes"] += 1
                    continue
            # Inner ball -> POFV via to In2.Cu / In4.Cu
            if self.exact_via_ok(p.x, p.y, 0.25, 0.15, p.net_id, allow_in_pad=True):
                for lyr in (1, 2):
                    ex = fx + (2.75 if rx >= 0 else -2.75)
                    ey = p.y + (0.5 if ry >= 0 else -0.5)
                    gx, gy = int(round(ex / GRID)), int(round(ey / GRID))
                    tx, ty = gx * GRID, gy * GRID
                    if self.exact_seg_ok(lyr, p.x, p.y, p.x, ty, 0.10, p.net_id) and \
                       self.exact_seg_ok(lyr, p.x, ty, tx, ty, 0.10, p.net_id):
                        self.commit_route(
                            p.net_id,
                            [(lyr, p.x, p.y, p.x, ty, 0.10), (lyr, p.x, ty, tx, ty, 0.10)],
                            [(p.x, p.y, 0.25, 0.15)],
                            locked=True,
                        )
                        self.pad_escape[p.idx] = (lyr, gx, gy)
                        self.stats["stage2_bga_escapes"] += 1
                        self.stats["stage2_bga_pofv_vias"] += 1
                        break

    def _escape_u320(self) -> None:
        pads = self.pads_by_ref.get("U320", [])
        if not pads:
            return
        fx, fy = pads[0].fp_x, pads[0].fp_y
        for p in pads:
            if p.net_id <= 0 or p.net_name.startswith("unconnected-") or is_power_net(p.net_name):
                continue
            ox, oy = p.x - fx, p.y - fy
            ol = math.hypot(ox, oy)
            if ol < 1e-4:
                continue
            ex, ey = p.x + (ox / ol) * 0.75, p.y + (oy / ol) * 0.75
            gx, gy = int(round(ex / GRID)), int(round(ey / GRID))
            tx, ty = gx * GRID, gy * GRID
            if self.exact_seg_ok(0, p.x, p.y, tx, ty, 0.10, p.net_id):
                self.commit_route(p.net_id, [(0, p.x, p.y, tx, ty, 0.10)], [], locked=True)
                self.pad_escape[p.idx] = (0, gx, gy)
                self.stats["stage2_bga_escapes"] += 1

    # ------------------------------------------------------------------
    # Domain barrier & pad terminal resolution
    # ------------------------------------------------------------------

    def _domain_blocked_cell(self, net_id: int, ix: int, iy: int) -> bool:
        x = ix * GRID
        y = iy * GRID
        if self.net_is_audio.get(net_id, False):
            return False
        # Digital exclusion barrier on Quiet Analog Bay (X >= 60, Y >= 70)
        if x >= 60.0 and y >= 70.0:
            if self.net_touches_u100.get(net_id, False):
                # Allow U100 SDRAM corridor only (X <= 78.2, Y <= 86.8)
                return x > 78.2 or y > 86.8
            return True
        return False

    def _pad_entry_terminal(self, pad: PadInfo, net_id: int, width: float,
                            allowed_layers: tuple[int, ...] = (0, 1, 2, 3),
                            dyn_arr=None, locked_only_check: bool = False) -> tuple[int, int, int, list[tuple[int, float, float, float, float, float]]] | None:
        """Find a clean 0.125 mm grid point (layer, gx, gy) + verified stub(s) from pad center."""
        if pad.idx in self.pad_escape:
            l, gx, gy = self.pad_escape[pad.idx]
            return (l, gx, gy, [])

        # Reuse any existing same-net POFV / thermal via already centered on this pad (e.g. U1 fallback POFV)
        gx0 = int(round(pad.x / GRID))
        gy0 = int(round(pad.y / GRID))
        is_in6_net = self.net_id_to_name.get(net_id, "") in IN6_ISLANDS
        dn_chk = self.dyn_net if dyn_arr is None else dyn_arr
        for vo in self.vias.values():
            if vo.net_id == net_id and math.hypot(vo.x - pad.x, vo.y - pad.y) <= 0.10:
                vgx, vgy = int(round(vo.x / GRID)), int(round(vo.y / GRID))
                if 2 <= vgx < NX - 2 and 2 <= vgy < NY - 2:
                    vtx, vty = vgx * GRID, vgy * GRID
                    for inner_l in (1, 2, 3):
                        if inner_l not in allowed_layers:
                            continue
                        base = inner_l * NXY
                        # Try center grid cell and 1-2 step offsets on inner layer
                        for ox_i, oy_i in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (2, 0), (-2, 0), (0, 2), (0, -2)):
                            cgx, cgy = vgx + ox_i, vgy + oy_i
                            if not (2 <= cgx < NX - 2 and 2 <= cgy < NY - 2):
                                continue
                            idx_i = base + cgy * NX + cgx
                            if (self.static_pad_net[idx_i] in (0, net_id)) and (dn_chk[idx_i] in (0, net_id)):
                                # Quick 100-cell BFS check so we don't enter a boxed inner layer
                                seen_i = {(cgx, cgy)}
                                q_i = [(cgx, cgy)]
                                while q_i and len(seen_i) < 100:
                                    cx_i, cy_i = q_i.pop()
                                    for dx_i, dy_i in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                                        nx_i, ny_i = cx_i + dx_i, cy_i + dy_i
                                        if 2 <= nx_i < NX - 2 and 2 <= ny_i < NY - 2 and (nx_i, ny_i) not in seen_i:
                                            ii2 = base + ny_i * NX + nx_i
                                            if (self.static_pad_net[ii2] in (0, net_id)) and (dn_chk[ii2] in (0, net_id)):
                                                seen_i.add((nx_i, ny_i))
                                                q_i.append((nx_i, ny_i))
                                if len(seen_i) >= 100:
                                    ctx, cty = cgx * GRID, cgy * GRID
                                    stubs_v = [(inner_l, vo.x, vo.y, ctx, cty, min(width, 0.095))] if math.hypot(ctx - vo.x, cty - vo.y) > 1e-4 else []
                                    if (not stubs_v) or self.exact_seg_ok(inner_l, vo.x, vo.y, ctx, cty, min(width, 0.095), net_id, locked_only=locked_only_check):
                                        return (inner_l, cgx, cgy, stubs_v)

        # Determine pad layers
        cand_layers = [l for l in allowed_layers if (pad.layer_mask & (1 << l))]
        if not cand_layers:
            cand_layers = [l for l in (0, 3, 1, 2) if (pad.layer_mask & (1 << l))]
        if not cand_layers:
            cand_layers = [0]

        # Compute true outward escape direction: along pad's LONG AXIS (ideal for QFN/SOIC/FPC/TSSOP!),
        # oriented away from the footprint center (fp_x, fp_y).
        rx_fp, ry_fp = pad.x - pad.fp_x, pad.y - pad.fp_y
        if not pad.is_circle and abs(pad.hx - pad.hy) > 0.05:
            if pad.hx > pad.hy:
                ax, ay = pad.cos_a, -pad.sin_a
            else:
                ax, ay = pad.sin_a, pad.cos_a
            if ax * rx_fp + ay * ry_fp < 0.0:
                ax, ay = -ax, -ay
            ox, oy = ax, ay
        else:
            ol = math.hypot(rx_fp, ry_fp)
            ox, oy = (rx_fp / ol, ry_fp / ol) if ol > 1e-4 else (1.0, 0.0)

        neck_w = min(width, 0.10 if pad.fine_pitch else min(width, 0.14))
        use_wide = (width >= 0.18) or (self.net_clr.get(net_id, MIN_SPACE) >= 0.145)
        spn_chk = self.static_pad_wide if use_wide else self.static_pad_net

        def has_open_neighbor(l: int, gx: int, gy: int, spn_arr, min_cells: int = 160) -> bool:
            base = l * NXY
            q = [(gx, gy)]
            seen = {(gx, gy)}
            while q and len(seen) < min_cells:
                cx0, cy0 = q.pop()
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx0 + dx, cy0 + dy
                    if 2 <= nx < NX - 2 and 2 <= ny < NY - 2 and (nx, ny) not in seen:
                        idx2 = base + ny * NX + nx
                        st2 = spn_arr[idx2]
                        if (st2 == 0 or st2 == net_id) and (dn_chk[idx2] == 0 or dn_chk[idx2] == net_id):
                            seen.add((nx, ny))
                            q.append((nx, ny))
            return len(seen) >= min_cells

        for spn_try in ((spn_chk, self.static_pad_net) if use_wide else (self.static_pad_net,)):
            for l in cand_layers:
                # Multi-angle outward fanout rays along pad's escape axis (escapes tight 0.40 mm QFN/FPC & center pins!)
                ang_list = (0.0, 22.0, -22.0, 42.0, -42.0, 180.0, 158.0, -158.0) if (not pad.fine_pitch) else (0.0, 22.0, -22.0, 42.0, -42.0)
                for ang_deg in ang_list:
                    rad_a = math.radians(ang_deg)
                    c_a, s_a = math.cos(rad_a), math.sin(rad_a)
                    rx_dir = ox * c_a - oy * s_a
                    ry_dir = ox * s_a + oy * c_a
                    for step_mm in (0.0, 0.25, 0.45, 0.65, 0.90, 1.25, 1.60, 2.00, 2.40, 2.90, 3.50):
                        if ang_deg != 0.0 and step_mm == 0.0:
                            continue
                        gx = int(round((pad.x + rx_dir * step_mm) / GRID))
                        gy = int(round((pad.y + ry_dir * step_mm) / GRID))
                        if not (2 <= gx < NX - 2 and 2 <= gy < NY - 2):
                            continue
                        idx = l * NXY + gy * NX + gx
                        st = spn_try[idx]
                        if st != 0 and st != net_id:
                            continue
                        dn = dn_chk[idx]
                        if dn != 0 and dn != net_id:
                            continue
                        if not has_open_neighbor(l, gx, gy, spn_try):
                            continue
                        tx, ty = gx * GRID, gy * GRID
                        if self.exact_seg_ok(l, pad.x, pad.y, tx, ty, neck_w, net_id, locked_only=locked_only_check):
                            stubs = [(l, pad.x, pad.y, tx, ty, neck_w)] if math.hypot(tx - pad.x, ty - pad.y) > 1e-4 else []
                            return (l, gx, gy, stubs)

                # Expanding rings around pad center
                for dist_cells in (1, 2, 3, 4, 6, 8, 10, 12):
                    cands = []
                    for dx in range(-dist_cells, dist_cells + 1):
                        for dy in (-dist_cells, dist_cells):
                            cands.append((gx0 + dx, gy0 + dy))
                    for dy in range(-dist_cells + 1, dist_cells):
                        for dx in (-dist_cells, dist_cells):
                            cands.append((gx0 + dx, gy0 + dy))
                    cands.sort(key=lambda c: -((c[0] * GRID - pad.x) * ox + (c[1] * GRID - pad.y) * oy))

                    for gx, gy in cands:
                        if not (2 <= gx < NX - 2 and 2 <= gy < NY - 2):
                            continue
                        idx = l * NXY + gy * NX + gx
                        st = spn_try[idx]
                        if st != 0 and st != net_id:
                            continue
                        dn = dn_chk[idx]
                        if dn != 0 and dn != net_id:
                            continue
                        if not has_open_neighbor(l, gx, gy, spn_try):
                            continue
                        tx, ty = gx * GRID, gy * GRID
                        if self.exact_seg_ok(l, pad.x, pad.y, tx, ty, neck_w, net_id, locked_only=locked_only_check):
                            stubs = [(l, pad.x, pad.y, tx, ty, neck_w)] if math.hypot(tx - pad.x, ty - pad.y) > 1e-4 else []
                            return (l, gx, gy, stubs)
        # If F.Cu/B.Cu surface is boxed in around a fine-pitch pad (e.g. U437/J300/U400/U1), drop a POFV via to In2/In4!
        if (not locked_only_check) and any(il in allowed_layers for il in (1, 2, 3)):
            for step_mm in (0.0, 0.35, 0.55, 0.80, 1.10, 1.45):
                vx = pad.x + ox * step_mm
                vy = pad.y + oy * step_mm
                if not self.exact_via_ok(vx, vy, 0.25, 0.15, net_id, allow_in_pad=(step_mm == 0.0)):
                    continue
                base_l = cand_layers[0]
                if step_mm > 0.0 and not self.exact_seg_ok(base_l, pad.x, pad.y, vx, vy, min(neck_w, 0.095), net_id):
                    continue
                gx, gy = int(round(vx / GRID)), int(round(vy / GRID))
                if not (2 <= gx < NX - 2 and 2 <= gy < NY - 2):
                    continue
                for inner_l in (1, 2, 3):
                    if inner_l not in allowed_layers:
                        continue
                    if has_open_neighbor(inner_l, gx, gy, self.static_pad_net, min_cells=120):
                        tx, ty = gx * GRID, gy * GRID
                        segs = []
                        if step_mm > 0.0:
                            segs.append((base_l, pad.x, pad.y, vx, vy, min(neck_w, 0.095)))
                        if math.hypot(tx - vx, ty - vy) > 1e-4:
                            segs.append((inner_l, vx, vy, tx, ty, min(neck_w, 0.095)))
                        self.commit_route(net_id, segs, [(vx, vy, 0.25, 0.15)], locked=True)
                        self.pad_escape[pad.idx] = (inner_l, gx, gy)
                        return (inner_l, gx, gy, [])

        # Fallback: exact snap on pad's first layer
        l = cand_layers[0]
        tx, ty = gx0 * GRID, gy0 * GRID
        stubs = [(l, pad.x, pad.y, tx, ty, min(neck_w, 0.10))] if math.hypot(tx - pad.x, ty - pad.y) > 1e-4 else []
        return (l, gx0, gy0, stubs)

    # ------------------------------------------------------------------
    # Fast 3D Grid A* Router with Exact Geometric Verification
    # ------------------------------------------------------------------

    def _astar_3d(
        self,
        net_id: int,
        src: tuple[int, int, int],
        dst: tuple[int, int, int],
        allowed_layers: tuple[int, ...] = (0, 1, 2, 3),
        allow_sharing: bool = False,
        bbox_margin_mm: float = 12.0,
        extra_blocked: set[int] | None = None,
        corridor_cells: int = 0,
        enforce_domain: bool = True,
        use_wide: bool = False,
        max_exp_override: int = 0,
        stride: int = 1,
        net_id_pair: int = 0,
    ) -> list[tuple[int, int, int]] | None:
        if getattr(self, "_native_pf", None) is not None:
            return self._native_pf.solve_single(
                net_id, src, dst, allowed_layers, pres_fac, allow_sharing,
                stride, enforce_domain, max_exp, vdiam, vdrill, use_wide, extra_blocked,
            )
        sl, sx, sy = src
        tl, tx, ty = dst
        allowed_mask = 0
        for l in allowed_layers:
            allowed_mask |= (1 << l)
        allowed_mask |= (1 << sl) | (1 << tl)

        m_cells = int(bbox_margin_mm / GRID)
        min_x = max(2, min(sx, tx) - m_cells)
        max_x = min(NX - 3, max(sx, tx) + m_cells)
        min_y = max(2, min(sy, ty) - m_cells)
        max_y = min(NY - 3, max(sy, ty) + m_cells)

        self.cur_stamp += 1
        stamp = self.cur_stamp
        vstamp = self.visit_stamp
        cstamp = self.closed_stamp
        gcost = self.g_cost
        pidx = self.parent_idx
        spn = self.static_pad_wide if use_wide else self.static_pad_net
        svn = self.static_via_net
        dn = self.dyn_net
        dc = self.dyn_cnt
        dvn = self.dyn_via_net
        hcost = self.hist_cost

        start_i = sl * NXY + sy * NX + sx
        goal_i = tl * NXY + ty * NX + tx

        # Fast pre-check: if goal has NO traversable neighbor on any allowed layer (unless sharing), abort instantly
        if not allow_sharing and start_i != goal_i:
            goal_open = False
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = tx + dx, ty + dy
                if min_x <= nx <= max_x and min_y <= ny <= max_y:
                    ni = tl * NXY + ny * NX + nx
                    if ni == start_i:
                        goal_open = True
                        break
                    st = spn[ni]
                    if (st == 0 or st == net_id or (net_id_pair and st == net_id_pair)) and (dn[ni] == 0 or dn[ni] == net_id or (net_id_pair and dn[ni] == net_id_pair)):
                        if not (extra_blocked and ni in extra_blocked):
                            goal_open = True
                            break
            if not goal_open:
                sv = svn[ty * NX + tx]
                if sv == 0 or sv == net_id:
                    goal_open = True
            if not goal_open:
                return None

        vstamp[start_i] = stamp
        gcost[start_i] = 0.0
        pidx[start_i] = -1

        is_aud = self.net_is_audio.get(net_id, False)
        touches_u100 = self.net_touches_u100.get(net_id, False)
        check_domain = enforce_domain and (not is_aud)
        bay_x0 = int(60.0 / GRID)
        bay_y0 = int(70.0 / GRID)
        u100_x1 = int(81.5 / GRID)
        u100_y1 = int(87.0 / GRID)

        # Balanced Manhattan HV discipline: In2.Cu (H) & In4.Cu (V) at 0.25mm density without 3.6x detour blowup
        layer_costs = (
            (2.20, 2.20),  # F.Cu (short local stubs)
            (1.00, 1.50),  # In2.Cu (Horizontal preferred)
            (1.50, 1.00),  # In4.Cu (Vertical preferred)
            (1.65, 1.65),  # B.Cu
            (1.55, 1.55),  # In6.Cu (mixed residual stripline over solid In5.Cu GND)
        )
        via_cost = 9.5
        wh = 1.45 if stride >= 2 else 1.35

        use_pofv_v = self.net_touches_bga.get(net_id, False)
        vdiam_v, vdrill_v = (0.25, 0.15) if use_pofv_v else (0.35, 0.20)
        via_ok_cache: dict[int, bool] = {}

        heappop = heapq.heappop
        heappush = heapq.heappush
        heap: list[tuple[float, float, int]] = [(wh * (abs(tx - sx) + abs(ty - sy)), 0.0, start_i)]
        expansions = 0
        if max_exp_override > 0:
            max_expansions = max_exp_override
        else:
            max_expansions = 20_000 if stride >= 4 else (40_000 if stride >= 2 else 30_000)

        nx_lim = NX
        nxy_lim = NXY
        near_r = 12 if stride >= 2 else 4

        while heap:
            _, pop_g, cur = heappop(heap)
            if cstamp[cur] == stamp:
                continue  # closed set: NEVER re-expand a node in weighted A*!
            cstamp[cur] = stamp
            if cur == goal_i:
                path: list[tuple[int, int, int]] = []
                node = cur
                while node != -1:
                    l = node // nxy_lim
                    rem = node - l * nxy_lim
                    y = rem // nx_lim
                    x = rem - y * nx_lim
                    path.append((l, x, y))
                    node = pidx[node]
                path.reverse()
                return path

            expansions += 1
            if expansions > max_expansions:
                return None

            cg = pop_g
            l = cur // nxy_lim
            rem = cur - l * nxy_lim
            y = rem // nx_lim
            x = rem - y * nx_lim
            cx_cost, cy_cost = layer_costs[l]
            base_l = l * nxy_lim

            st_step = 1 if (stride == 1 or abs(x - tx) + abs(y - ty) <= near_r or abs(x - sx) + abs(y - sy) <= near_r) else stride

            for dx0, dy0, step_c in ((1, 0, cx_cost), (-1, 0, cx_cost), (0, 1, cy_cost), (0, -1, cy_cost)):
                nx = x + dx0 * st_step
                ny = y + dy0 * st_step
                if nx < min_x or nx > max_x or ny < min_y or ny > max_y:
                    continue
                if check_domain and nx >= bay_x0 and ny >= bay_y0:
                    if not (touches_u100 and nx <= u100_x1 and ny <= u100_y1):
                        continue

                ni = base_l + ny * nx_lim + nx
                if ni != goal_i:
                    st = spn[ni]
                    if st != 0 and st != net_id and (not net_id_pair or st != net_id_pair):
                        continue
                    if extra_blocked and ni in extra_blocked:
                        continue
                    if st_step > 1:
                        mid_ok = True
                        for k_m in range(1, st_step):
                            mi = base_l + (y + dy0 * k_m) * nx_lim + (x + dx0 * k_m)
                            stm = spn[mi]
                            if stm != 0 and stm != net_id and (not net_id_pair or stm != net_id_pair):
                                mid_ok = False
                                break
                            if extra_blocked and mi in extra_blocked:
                                mid_ok = False
                                break
                            dm = dn[mi]
                            if dm != 0 and dm != net_id and (not net_id_pair or dm != net_id_pair) and not allow_sharing:
                                mid_ok = False
                                break
                        if not mid_ok:
                            continue

                    if corridor_cells > 0:
                        ok_corr = True
                        for off in range(-corridor_cells, corridor_cells + 1):
                            if off == 0:
                                continue
                            cx2 = nx + (0 if dx0 != 0 else off)
                            cy2 = ny + (off if dx0 != 0 else 0)
                            if cx2 < 2 or cx2 >= nx_lim - 2 or cy2 < 2 or cy2 >= NY - 2:
                                ok_corr = False
                                break
                            ci2 = base_l + cy2 * nx_lim + cx2
                            st2 = spn[ci2]
                            if st2 != 0 and st2 != net_id and (not net_id_pair or st2 != net_id_pair):
                                ok_corr = False
                                break
                            dn2 = dn[ci2]
                            if dn2 != 0 and dn2 != net_id and (not net_id_pair or dn2 != net_id_pair):
                                ok_corr = False
                                break
                        if not ok_corr:
                            continue

                    d = dn[ni]
                    pen = hcost[ni]
                    if d != 0 and d != net_id and (not net_id_pair or d != net_id_pair):
                        if not allow_sharing:
                            continue
                        pen += 12.0 + 8.0 * dc[ni]
                else:
                    pen = 0.0

                ng = cg + step_c * st_step + pen
                if vstamp[ni] != stamp or ng + 1e-6 < gcost[ni]:
                    vstamp[ni] = stamp
                    gcost[ni] = ng
                    pidx[ni] = cur
                    h = abs(tx - nx) + abs(ty - ny) + (0.0 if l == tl else via_cost)
                    heappush(heap, (ng + wh * h, ng, ni))

            # Allow via transitions at every cell on stride>=2 (avoids odd/even parity lock!) and checkerboard on stride=1
            if (stride >= 2) or (((x + y) & 1) == 0) or (abs(x - sx) + abs(y - sy) <= 4) or (abs(x - tx) + abs(y - ty) <= 4):
                if (x != sx or y != sy) and (x != tx or y != ty):
                    vi_xy = y * nx_lim + x
                    sv = svn[vi_xy]
                    if sv == 0 or sv == net_id:
                        dv = dvn[vi_xy]
                        if dv == 0 or dv == net_id or allow_sharing:
                            all_lyrs_ok = True
                            if not allow_sharing:
                                cached = via_ok_cache.get(vi_xy)
                                if cached is None:
                                    cached = self.exact_via_ok(x * GRID, y * GRID, vdiam_v, vdrill_v, net_id)
                                    via_ok_cache[vi_xy] = cached
                                all_lyrs_ok = cached
                            if all_lyrs_ok:
                                v_pen = via_cost + (15.0 if (dv != 0 and dv != net_id) else 0.0)
                                for nl in range(NL):
                                    if nl == l or not (allowed_mask & (1 << nl)):
                                        continue
                                    ni = nl * nxy_lim + vi_xy
                                    if ni != goal_i and extra_blocked and ni in extra_blocked:
                                        continue
                                    ng = cg + v_pen + hcost[ni]
                                    if vstamp[ni] != stamp or ng + 1e-6 < gcost[ni]:
                                        vstamp[ni] = stamp
                                        gcost[ni] = ng
                                        pidx[ni] = cur
                                        h = abs(tx - x) + abs(ty - y) + (0.0 if nl == tl else via_cost)
                                        heappush(heap, (ng + wh * h, ng, ni))
        return None

    def _compress_path(self, path: list[tuple[int, int, int]], width: float,
                       vdiam: float, vdrill: float) -> tuple[list[tuple[int, float, float, float, float, float]], list[tuple[float, float, float, float]]]:
        """Compress collinear grid steps into minimal straight segments + vias."""
        segs: list[tuple[int, float, float, float, float, float]] = []
        vias: list[tuple[float, float, float, float]] = []
        if len(path) < 2:
            return segs, vias

        cur_l, x0, y0 = path[0]
        prev_dx, prev_dy = 0, 0
        seg_sx, seg_sy = x0, y0

        for i in range(1, len(path)):
            l, x, y = path[i]
            if l != cur_l:
                # Finish previous planar segment if any
                if x0 != seg_sx or y0 != seg_sy:
                    segs.append((cur_l, seg_sx * GRID, seg_sy * GRID, x0 * GRID, y0 * GRID, width))
                vias.append((x * GRID, y * GRID, vdiam, vdrill))
                cur_l = l
                seg_sx, seg_sy = x, y
                x0, y0 = x, y
                prev_dx, prev_dy = 0, 0
                continue
            dx, dy = x - x0, y - y0
            if (prev_dx != 0 or prev_dy != 0) and (dx != prev_dx or dy != prev_dy):
                segs.append((cur_l, seg_sx * GRID, seg_sy * GRID, x0 * GRID, y0 * GRID, width))
                seg_sx, seg_sy = x0, y0
            prev_dx, prev_dy = dx, dy
            x0, y0 = x, y

        if x0 != seg_sx or y0 != seg_sy:
            segs.append((cur_l, seg_sx * GRID, seg_sy * GRID, x0 * GRID, y0 * GRID, width))
        return segs, vias

    def route_edge_exact(
        self,
        net_id: int,
        p_a: PadInfo | tuple[int, float, float],
        p_b: PadInfo | tuple[int, float, float],
        width: float,
        allowed_layers: tuple[int, ...] = (0, 1, 2, 3),
        locked: bool = False,
        allow_ripup: bool = True,
        enforce_domain: bool = True,
        deep_mode: bool = False,
    ) -> int | None:
        """Route a single edge with exact geometric verification, iterative cell-banning, and optional rip-up."""
        use_pofv = self.net_touches_bga.get(net_id, False) or deep_mode
        vdiam, vdrill = (0.25, 0.15) if use_pofv else (0.35, 0.20)
        if is_power_net(self.net_id_to_name.get(net_id, "")) and not use_pofv:
            vdiam, vdrill = (0.35, 0.20)

        if isinstance(p_a, PadInfo):
            ta = self._pad_entry_terminal(p_a, net_id, width, allowed_layers)
            if ta is None:
                return None
            src = (ta[0], ta[1], ta[2])
            stubs_a = ta[3]
        else:
            src = (p_a[0], int(round(p_a[1] / GRID)), int(round(p_a[2] / GRID)))
            stubs_a = [(p_a[0], p_a[1], p_a[2], src[1] * GRID, src[2] * GRID, width)]

        if isinstance(p_b, PadInfo):
            tb = self._pad_entry_terminal(p_b, net_id, width, allowed_layers)
            if tb is None:
                return None
            dst = (tb[0], tb[1], tb[2])
            stubs_b = tb[3]
        else:
            dst = (p_b[0], int(round(p_b[1] / GRID)), int(round(p_b[2] / GRID)))
            stubs_b = [(p_b[0], p_b[1], p_b[2], dst[1] * GRID, dst[2] * GRID, width)]

        # Fast direct check if same terminal
        if src == dst:
            all_segs = stubs_a + stubs_b
            if all(self.exact_seg_ok(l, x0, y0, x1, y1, w, net_id) for l, x0, y0, x1, y1, w in all_segs):
                return self.commit_route(net_id, all_segs, [], locked=locked)

        use_wide = (not deep_mode) and ((width >= 0.18) or (self.net_clr.get(net_id, MIN_SPACE) >= 0.145))
        extra_blocked: set[int] = set()
        if deep_mode:
            schedules = ((4, 160.0, 2, 32_000), (2, 40.0, 2, 45_000), (2, 160.0, 2, 65_000), (1, 24.0, 2, 30_000))
        else:
            schedules = ((2, 22.0, 2, 16_000), (2, 160.0, 1, 28_000), (1, 14.0, 1, 14_000))
        for stride, margin_mm, max_att, max_exp in schedules:
            for attempt in range(max_att):
                path = self._astar_3d(
                    net_id, src, dst, allowed_layers=allowed_layers,
                    allow_sharing=False, bbox_margin_mm=margin_mm,
                    extra_blocked=extra_blocked, enforce_domain=enforce_domain,
                    use_wide=(use_wide and attempt == 0), stride=stride,
                    max_exp_override=max_exp,
                )
                if path is None:
                    break
                segs, vias = self._compress_path(path, width, vdiam, vdrill)
                all_segs = stubs_a + segs + stubs_b

                # Exact geometric verification with pinpoint collision-cell banning
                bad_cell = False
                for vx, vy, vd, vdr in vias:
                    if not self.exact_via_ok(vx, vy, vd, vdr, net_id):
                        gx, gy = int(round(vx / GRID)), int(round(vy / GRID))
                        for l in range(NL):
                            for ox in (-2, -1, 0, 1, 2):
                                for oy in (-2, -1, 0, 1, 2):
                                    if 0 <= gx + ox < NX and 0 <= gy + oy < NY:
                                        extra_blocked.add(l * NXY + (gy + oy) * NX + (gx + ox))
                        bad_cell = True
                        break
                if bad_cell:
                    continue

                for l, x0, y0, x1, y1, w in all_segs:
                    if math.hypot(x1 - x0, y1 - y0) < 1e-4:
                        continue
                    ok_s, _, col_x, col_y = self.exact_seg_ok(l, x0, y0, x1, y1, w, net_id, return_blocker=True)
                    if not ok_s:
                        # Project collision point onto segment and ban a 5x5 patch right at the exact collision!
                        dx_s, dy_s = x1 - x0, y1 - y0
                        l2 = dx_s * dx_s + dy_s * dy_s
                        t_proj = max(0.0, min(1.0, ((col_x - x0) * dx_s + (col_y - y0) * dy_s) / l2)) if l2 > 1e-12 else 0.5
                        px_c = x0 + t_proj * dx_s
                        py_c = y0 + t_proj * dy_s
                        mx = int(round(px_c / GRID))
                        my = int(round(py_c / GRID))
                        for ox in (-2, -1, 0, 1, 2):
                            for oy in (-2, -1, 0, 1, 2):
                                if 0 <= mx + ox < NX and 0 <= my + oy < NY:
                                    extra_blocked.add(l * NXY + (my + oy) * NX + (mx + ox))
                        bad_cell = True
                        break
                if not bad_cell:
                    return self.commit_route(net_id, all_segs, vias, locked=locked)

        # U1-wrap waypoint detour: if direct A* stalled slamming into U1's 14x14mm BGA wall,
        # route cleanly via a north (Y=60..65) or south (Y=84..89) waypoint on In2.Cu!
        sx_mm, sy_mm = src[1] * GRID, src[2] * GRID
        tx_mm, ty_mm = dst[1] * GRID, dst[2] * GRID
        if dist_seg_aabb(sx_mm - 49.0, sy_mm - 74.0, tx_mm - 49.0, ty_mm - 74.0, 6.5, 6.5) <= 0.0:
            wp_ys = (64.5, 84.0, 60.5, 88.0) if (sy_mm + ty_mm) < 148.0 else (84.0, 64.5, 88.0, 60.5)
            for wy in wp_ys:
                wx_g = int(round(49.0 / GRID))
                wy_g = int(round(wy / GRID))
                wl = 1 if 1 in allowed_layers else allowed_layers[0]
                wi = wl * NXY + wy_g * NX + wx_g
                if self.static_pad_net[wi] not in (0, net_id) or self.dyn_net[wi] not in (0, net_id):
                    continue
                p1 = self._astar_3d(net_id, src, (wl, wx_g, wy_g), allowed_layers=allowed_layers,
                                    allow_sharing=False, bbox_margin_mm=26.0, enforce_domain=enforce_domain,
                                    stride=2, max_exp_override=14_000)
                if p1 is None:
                    continue
                p2 = self._astar_3d(net_id, (wl, wx_g, wy_g), dst, allowed_layers=allowed_layers,
                                    allow_sharing=False, bbox_margin_mm=26.0, enforce_domain=enforce_domain,
                                    stride=2, max_exp_override=14_000)
                if p2 is None:
                    continue
                full_p = p1 + p2[1:]
                segs, vias = self._compress_path(full_p, width, vdiam, vdrill)
                all_segs = stubs_a + segs + stubs_b
                if all(self.exact_via_ok(vx, vy, vd, vdr, net_id) for vx, vy, vd, vdr in vias) and \
                   all(math.hypot(x1 - x0, y1 - y0) < 1e-4 or self.exact_seg_ok(l, x0, y0, x1, y1, w, net_id) for l, x0, y0, x1, y1, w in all_segs):
                    return self.commit_route(net_id, all_segs, vias, locked=locked)

        # If blocked and rip-up allowed, try PathFinder sharing pass to identify blocking non-locked routes
        if allow_ripup:
            path = self._astar_3d(
                net_id, src, dst, allowed_layers=allowed_layers,
                allow_sharing=True, bbox_margin_mm=50.0,
                extra_blocked=extra_blocked, enforce_domain=enforce_domain, stride=2,
                max_exp_override=24_000,
            )
            if path is not None:
                segs, vias = self._compress_path(path, width, vdiam, vdrill)
                blockers: set[int] = set()
                # Collect ALL unlocked blocking routes along the sharing path (not just the first!)
                for l, x0, y0, x1, y1, w in stubs_a + segs + stubs_b:
                    if math.hypot(x1 - x0, y1 - y0) < 1e-4:
                        continue
                    hw = w * 0.5
                    bx0 = int(math.floor(min(x0, x1) - 0.6))
                    bx1 = int(math.floor(max(x0, x1) + 0.6))
                    by0 = int(math.floor(min(y0, y1) - 0.6))
                    by1 = int(math.floor(max(y0, y1) + 0.6))
                    bkt = self.seg_buckets[l]
                    for bx in range(bx0, bx1 + 1):
                        for by in range(by0, by1 + 1):
                            for sid in bkt.get((bx, by), ()):
                                so = self.segs.get(sid)
                                if so is None or so.net_id == net_id or so.fixed or so.route_id <= 0:
                                    continue
                                clr = self._clr_between(net_id, so.net_id)
                                if dist_seg_seg(x0, y0, x1, y1, so.x0, so.y0, so.x1, so.y1) < hw + so.width * 0.5 + clr:
                                    blockers.add(so.route_id)
                            for vid in self.via_buckets.get((bx, by), ()):
                                vo = self.vias.get(vid)
                                if vo is None or vo.net_id == net_id or vo.fixed or vo.route_id <= 0:
                                    continue
                                clr = self._clr_between(net_id, vo.net_id)
                                req = max(vo.diam * 0.5 + hw + clr, vo.drill * 0.5 + hw + MIN_H2C)
                                if dist_pt_seg(vo.x, vo.y, x0, y0, x1, y1) < req:
                                    blockers.add(vo.route_id)
                rippable = [br for br in blockers if br in self.routes and not self.routes[br][3]][:8]
                if rippable:
                    for l, gx, gy in path:
                        self.hist_cost[l * NXY + gy * NX + gx] += 3.0
                    ripped_nets = []
                    for br in rippable:
                        ripped_nets.append(self.routes[br][0])
                        self.ripup_route(br)
                        self.stats["stage4_ripups"] += 1
                    rid = self.route_edge_exact(
                        net_id, p_a, p_b, width, allowed_layers=allowed_layers,
                        locked=locked, allow_ripup=False, enforce_domain=enforce_domain,
                    )
                    if rid is not None:
                        self._pending_reroute_nets.extend(ripped_nets)
                        return rid

        # Last resort: relax track width slightly (still >= 0.095mm) & try full board without domain block if needed
        if width > 0.105:
            rid = self.route_edge_exact(
                net_id, p_a, p_b, max(0.10, width * 0.7), allowed_layers=(0, 1, 2, 3),
                locked=locked, allow_ripup=False, enforce_domain=enforce_domain,
            )
            if rid is not None:
                return rid
        return None

    # ------------------------------------------------------------------
    # Stage 3: Locked Critical & Mixed-Signal Routes
    # ------------------------------------------------------------------

    def _open_pocket_cells(self, lyr: int, gx: int, gy: int, nid: int, limit: int = 28) -> int:
        if not (2 <= gx < NX - 2 and 2 <= gy < NY - 2):
            return 0
        base = lyr * NXY
        ni0 = base + gy * NX + gx
        if self.static_pad_net[ni0] not in (0, nid) or self.dyn_net[ni0] not in (0, nid):
            return 0
        q = [(gx, gy)]
        seen = {(gx, gy)}
        while q and len(seen) < limit:
            cx, cy = q.pop()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = cx + dx, cy + dy
                if 2 <= nx < NX - 2 and 2 <= ny < NY - 2 and (nx, ny) not in seen:
                    ni = base + ny * NX + nx
                    if self.static_pad_net[ni] in (0, nid) and self.dyn_net[ni] in (0, nid):
                        seen.add((nx, ny))
                        q.append((nx, ny))
        return len(seen)

    def _pofv_escape_pad(
        self, p: PadInfo, nid: int, locked: bool,
        try_layers: tuple[int, ...] = (1, 2, 3), min_pocket: int = 25,
        w_stub: float = 0.095, prefer_vec: tuple[float, float] | None = None,
    ) -> bool:
        """Drop a 0.25/0.15 mm POFV via (straight or 2-segment L-dogleg) onto an open inner layer."""
        if p.is_tht or p.idx in self.pad_escape:
            return False
        lyr_pe = 0 if (p.layer_mask & 1) else 3
        cands_1seg: list[tuple[float, float]] = [(p.x, p.y), (round(p.x / GRID) * GRID, round(p.y / GRID) * GRID)]
        if prefer_vec is not None:
            ax, ay = prefer_vec
            ol = math.hypot(ax, ay)
            ax, ay = (ax / ol, ay / ol) if ol > 1e-4 else (1.0, 0.0)
        elif (not p.is_circle) and abs(p.hx - p.hy) > 0.05:
            ax, ay = (p.cos_a, -p.sin_a) if p.hx > p.hy else (p.sin_a, p.cos_a)
            if ax * (p.x - p.fp_x) + ay * (p.y - p.fp_y) < 0.0:
                ax, ay = -ax, -ay
        else:
            rx_fp, ry_fp = p.x - p.fp_x, p.y - p.fp_y
            ol = math.hypot(rx_fp, ry_fp)
            ax, ay = (rx_fp / ol, ry_fp / ol) if ol > 1e-4 else (1.0, 0.0)

        for ds in (0.20, 0.30, 0.45, 0.60, 0.75, 0.90, 1.00, 1.125, 1.25, 1.375, 1.50, 1.625, 1.75, 2.00,
                   -0.20, -0.30, -0.50, -0.75, -1.00, -1.25):
            cx = p.x if abs(ax) < 0.05 else round((p.x + ax * ds) / GRID) * GRID
            cy = p.y if abs(ay) < 0.05 else round((p.y + ay * ds) / GRID) * GRID
            cands_1seg.append((cx, cy))
        for ox, oy in ((0.20, 0.0), (-0.20, 0.0), (0.0, 0.20), (0.0, -0.20),
                       (0.30, 0.0), (-0.30, 0.0), (0.0, 0.30), (0.0, -0.30),
                       (-0.975, 0.0), (0.975, 0.0), (-1.125, 0.0), (1.125, 0.0),
                       (0.0, -0.975), (0.0, 0.975)):
            cands_1seg.append((round((p.x + ox) / GRID) * GRID, round((p.y + oy) / GRID) * GRID))

        def _commit_if_open(segs_top: list[tuple[int, float, float, float, float, float]], vx_p: float, vy_p: float) -> bool:
            gx, gy = int(round(vx_p / GRID)), int(round(vy_p / GRID))
            if not (2 <= gx < NX - 2 and 2 <= gy < NY - 2):
                return False
            tx, ty = gx * GRID, gy * GRID
            need_snap = math.hypot(tx - vx_p, ty - vy_p) > 1e-4
            for esc_l in try_layers:
                if self._open_pocket_cells(esc_l, gx, gy, nid, limit=min_pocket) < min_pocket:
                    continue
                if need_snap and not self.exact_seg_ok(esc_l, vx_p, vy_p, tx, ty, w_stub, nid):
                    continue
                segs_all = list(segs_top)
                if need_snap:
                    segs_all.append((esc_l, vx_p, vy_p, tx, ty, w_stub))
                self.commit_route(nid, segs_all, [(vx_p, vy_p, 0.25, 0.15)], locked=locked)
                self.pad_escape[p.idx] = (esc_l, gx, gy)
                return True
            return False

        for vx_p, vy_p in cands_1seg:
            allow_vip = math.hypot(vx_p - p.x, vy_p - p.y) < 0.35
            if not self.exact_via_ok(vx_p, vy_p, 0.25, 0.15, nid, allow_in_pad=allow_vip):
                continue
            shifted = math.hypot(vx_p - p.x, vy_p - p.y) > 1e-4
            use_w = w_stub
            if shifted and not self.exact_seg_ok(lyr_pe, p.x, p.y, vx_p, vy_p, use_w, nid):
                if use_w > 0.096 and self.exact_seg_ok(lyr_pe, p.x, p.y, vx_p, vy_p, 0.095, nid):
                    use_w = 0.095
                else:
                    continue
            segs_p = [(lyr_pe, p.x, p.y, vx_p, vy_p, use_w)] if shifted else []
            if _commit_if_open(segs_p, vx_p, vy_p):
                return True

        # 2-segment L-dogleg fallback (e.g. U300 Pad 3 around adjacent R311/C309)
        dogleg_offs: list[tuple[float, float]] = []
        for rv in (0.125, 0.25, 0.375, 0.50, 0.625):
            dogleg_offs.extend([
                (0.0, rv), (0.0, -rv), (rv, 0.0), (-rv, 0.0),
                (rv, rv), (rv, -rv), (-rv, rv), (-rv, -rv),
            ])
        for d_mid in (0.375, 0.50, 0.725, 0.875, 0.60, 1.00, -0.725):
            mx = p.x if abs(ax) < 0.05 else round((p.x + ax * d_mid) / GRID) * GRID
            my = p.y if abs(ay) < 0.05 else round((p.y + ay * d_mid) / GRID) * GRID
            if not self.exact_seg_ok(lyr_pe, p.x, p.y, mx, my, 0.095, nid):
                continue
            for ox, oy in dogleg_offs:
                vx_p = round((mx + ox) / GRID) * GRID
                vy_p = round((my + oy) / GRID) * GRID
                if not self.exact_via_ok(vx_p, vy_p, 0.25, 0.15, nid, allow_in_pad=False):
                    continue
                if not self.exact_seg_ok(lyr_pe, mx, my, vx_p, vy_p, 0.095, nid):
                    continue
                if _commit_if_open([(lyr_pe, p.x, p.y, mx, my, 0.095), (lyr_pe, mx, my, vx_p, vy_p, 0.095)], vx_p, vy_p):
                    return True
        return False

    def stage3_critical_and_mixed_signal(self) -> None:
        t0 = time.time()
        self._pending_reroute_nets: list[int] = []

        # 3A. EPD_HV (+22V/-20V Safety #8 >=0.40mm creepage), Crystals (Y1, Y2, Y400) & Audio Clocks
        epd_hv_nids = [nid for nid, is_hv in self.net_is_epd_hv.items() if is_hv and len(self.pads_by_net.get(nid, [])) >= 2]
        for nid in epd_hv_nids:
            for p in self.pads_by_net.get(nid, []):
                if p.ref in ("U300", "J300") and (not p.is_tht) and (p.idx not in self.pad_escape):
                    pref = (0.0, -1.0) if p.ref == "J300" else None
                    self._pofv_escape_pad(p, nid, locked=True, try_layers=(1, 2, 3), min_pocket=25, w_stub=0.12, prefer_vec=pref)
        for nid in epd_hv_nids:
            self._route_net_mst(nid, allowed_layers=(0, 1, 2, 3), locked=True, allow_ripup=False)
        # Fan out remaining non-HV J300 pins cleanly SOUTH (+Y) so Stage 4 never crowds J300 HV north exits
        for p in self.pads_by_ref.get("J300", []):
            if (p.idx not in self.pad_escape and not p.is_tht and p.net_id > 0
                    and p.net_name != "GND" and p.net_name not in IN6_ISLANDS
                    and not is_epd_hv_net(p.net_name) and len(self.pads_by_net.get(p.net_id, [])) >= 2):
                self._pofv_escape_pad(p, p.net_id, locked=True, try_layers=(1, 2, 3), min_pocket=25, w_stub=0.10, prefer_vec=(0.0, 1.0))
        print(f"  [Stage 3A-HV] EPD_HV >=0.40mm creepage nets ({len(epd_hv_nids)}) done ({time.time() - t0:.1f}s)")

        crit_nets: list[int] = []
        for ref in ("Y1", "Y2", "Y400", "Y401", "Y402", "Y200"):
            for p in self.pads_by_ref.get(ref, []):
                if p.net_id > 0 and not is_power_net(p.net_name) and not p.net_name.startswith("unconnected-"):
                    if p.net_id not in crit_nets:
                        crit_nets.append(p.net_id)
        for nname in ("DAC_MCLK", "DAC_I2S_BCK", "DAC_I2S_LRCK", "DAC_I2S_DATA"):
            nid = self.net_name_to_id.get(nname, 0)
            if nid > 0 and nid not in crit_nets:
                crit_nets.append(nid)
        for nid in crit_nets:
            self._route_net_mst(nid, allowed_layers=(0, 1), locked=True, allow_ripup=False)
        print(f"  [Stage 3A] Crystals & clocks done ({time.time() - t0:.1f}s)")

        # 3B. Coupled 90-ohm USB diff pairs (0.149 mm w / 0.140 mm gap)
        for np_name, nn_name, w, gap in USB_DIFF_PAIRS:
            self._route_coupled_diff_pair(np_name, nn_name, w, gap, allowed_layers=(0, 1, 2), guard_vias=False)

        # 3C. Coupled 100-ohm MIPI CSI-2 diff pairs (0.116 mm w / 0.140 mm gap)
        for np_name, nn_name, w, gap in CSI2_DIFF_PAIRS:
            self._route_coupled_diff_pair(np_name, nn_name, w, gap, allowed_layers=(0, 1, 2), guard_vias=False)
        print(f"  [Stage 3B/C] USB + MIPI CSI-2 diff pairs done ({time.time() - t0:.1f}s)")

        # 3D. Audiophile analog diff pairs (0.20 mm w / 0.16 mm space) strictly on F.Cu & shielded In2.Cu + GND guard vias
        for np_name, nn_name, w, gap in AUDIO_DIFF_PAIRS:
            self._route_coupled_diff_pair(np_name, nn_name, w, gap, allowed_layers=(0, 1), guard_vias=True)

        # Remaining non-diff-pair AUDIO_SENSITIVE nets negotiate inside Stage 4 strictly on F.Cu & In2.Cu
        # so they yield to neighboring pins around U442/U437/R493 instead of locking walls early.
        print(f"  [Stage 3D] Audiophile analog pairs done ({time.time() - t0:.1f}s)")

        # 3E. High-speed SDRAM, Octal NOR & microSD buses are routed first inside Stage 4 PathFinder
        #     (global negotiated congestion across all 57 SDRAM + 22 NOR + SD wires prevents pin-row walling!)
        print(f"[Stage 3] Diff pairs={self.stats['stage3_diff_pairs_routed']}, "
              f"Audio GND guard vias={self.stats['stage3_audio_guard_vias']} ({time.time() - t0:.1f}s)")

    def _route_coupled_diff_pair(self, np_name: str, nn_name: str, w: float, gap: float,
                                 allowed_layers: tuple[int, ...], guard_vias: bool) -> None:
        """Route P cleanly at exact target impedance width, then route N attracted parallel to P at exact coupled gap."""
        nid_p = self.net_name_to_id.get(np_name, 0)
        nid_n = self.net_name_to_id.get(nn_name, 0)
        if nid_p <= 0 or nid_n <= 0:
            return
        pads_p = self.pads_by_net.get(nid_p, [])
        pads_n = self.pads_by_net.get(nid_n, [])
        if len(pads_p) < 2 or len(pads_n) < 2:
            return

        # 1. Route P trunk cleanly at exact diff-pair width (0.149 USB / 0.116 CSI-2 / 0.20 Audio)
        segs_before = set(self.segs.keys())
        n_p = self._route_net_mst(nid_p, allowed_layers=allowed_layers, locked=True, allow_ripup=False)
        p_new_segs = [self.segs[sid] for sid in self.segs if sid not in segs_before and self.segs[sid].net_id == nid_p]

        # 2. Apply temporary parallel-coupling attraction bonus along P's track corridor at offset (w + gap)
        #    so N naturally snaps parallel to P at the exact differential spacing!
        bonus_cells: list[tuple[int, float]] = []
        pitch_mm = w + gap
        if p_new_segs:
            for so in p_new_segs:
                sl = math.hypot(so.x1 - so.x0, so.y1 - so.y0)
                if sl < 0.5:
                    continue
                nx_v, ny_v = -(so.y1 - so.y0) / sl, (so.x1 - so.x0) / sl
                steps = max(2, int(sl / GRID))
                base_l = so.layer * NXY
                for k in range(steps + 1):
                    t = k / steps
                    cx = so.x0 + t * (so.x1 - so.x0)
                    cy = so.y0 + t * (so.y1 - so.y0)
                    for sgn in (-1.0, 1.0):
                        gx = int(round((cx + sgn * nx_v * pitch_mm) / GRID))
                        gy = int(round((cy + sgn * ny_v * pitch_mm) / GRID))
                        if 2 <= gx < NX - 2 and 2 <= gy < NY - 2:
                            idx = base_l + gy * NX + gx
                            if self.hist_cost[idx] >= 0.0:
                                bonus_cells.append((idx, self.hist_cost[idx]))
                                self.hist_cost[idx] = -0.35

        # 3. Route N cleanly coupled alongside P
        n_n = self._route_net_mst(nid_n, allowed_layers=allowed_layers, locked=True, allow_ripup=False)

        # Restore hist_cost
        for idx, old_v in bonus_cells:
            self.hist_cost[idx] = old_v

        if n_p > 0 and n_n > 0:
            self.stats["stage3_diff_pairs_routed"] += 1
            if guard_vias and p_new_segs:
                # Defer GND guard vias until after Stage 4 so they never block audio pad fanout!
                c_segs = [(so.layer, so.x0, so.y0, so.x1, so.y1, so.width) for so in p_new_segs]
                if not hasattr(self, "_deferred_guard_vias"):
                    self._deferred_guard_vias = []
                self._deferred_guard_vias.append((c_segs, pitch_mm + w * 0.5 + 0.50))

    def _try_coupled_trunk(
        self,
        nid_p: int, nid_n: int,
        pp0: PadInfo, pn0: PadInfo, pp1: PadInfo, pn1: PadInfo,
        w: float, half_pitch: float,
        allowed_layers: tuple[int, ...],
        corr_cells: int,
        guard_vias: bool,
    ) -> bool:
        """Route a true coupled parallel centerline and emit offset P/N tracks + optional GND guard vias."""
        # Pick clean entry layer
        l0 = 1 if (1 in allowed_layers and (pp0.idx in self.pad_escape or pn0.idx in self.pad_escape)) else allowed_layers[0]
        # Compute start/end midpoints (using escape terminals if BGA)
        if pp0.idx in self.pad_escape and pn0.idx in self.pad_escape:
            sp_l, sp_gx, sp_gy = self.pad_escape[pp0.idx]
            sn_l, sn_gx, sn_gy = self.pad_escape[pn0.idx]
            ax0, ay0 = sp_gx * GRID, sp_gy * GRID
            bx0, by0 = sn_gx * GRID, sn_gy * GRID
            l_start = sp_l if sp_l in allowed_layers else l0
        else:
            ax0, ay0 = pp0.x, pp0.y
            bx0, by0 = pn0.x, pn0.y
            l_start = 0 if (pp0.layer_mask & 1) else allowed_layers[0]

        if pp1.idx in self.pad_escape and pn1.idx in self.pad_escape:
            ep_l, ep_gx, ep_gy = self.pad_escape[pp1.idx]
            en_l, en_gx, en_gy = self.pad_escape[pn1.idx]
            ax1, ay1 = ep_gx * GRID, ep_gy * GRID
            bx1, by1 = en_gx * GRID, en_gy * GRID
            l_end = ep_l if ep_l in allowed_layers else l0
        else:
            ax1, ay1 = pp1.x, pp1.y
            bx1, by1 = pn1.x, pn1.y
            l_end = 0 if (pp1.layer_mask & 1) else allowed_layers[0]

        # Shift trunk start/end slightly outward from pads so fanout stubs have clean geometry
        mx0, my0 = 0.5 * (ax0 + bx0), 0.5 * (ay0 + by0)
        mx1, my1 = 0.5 * (ax1 + bx1), 0.5 * (ay1 + by1)
        dist_m = math.hypot(mx1 - mx0, my1 - my0)
        if dist_m < 2.2:
            return False  # Very short (<2.2 mm): direct MST routes cleanly without trunk overhead

        ux, uy = (mx1 - mx0) / dist_m, (my1 - my0) / dist_m
        stx, sty = mx0 + ux * 1.0, my0 + uy * 1.0
        etx, ety = mx1 - ux * 1.0, my1 - uy * 1.0
        src = (l_start, int(round(stx / GRID)), int(round(sty / GRID)))
        dst = (l_end, int(round(etx / GRID)), int(round(ety / GRID)))

        # Route centerline on a single preferred layer first (zero via discontinuity for highest SI!)
        for try_lyrs in ((1,), (0,), allowed_layers):
            use_src = (try_lyrs[0], src[1], src[2]) if len(try_lyrs) == 1 else src
            use_dst = (try_lyrs[0], dst[1], dst[2]) if len(try_lyrs) == 1 else dst
            path = self._astar_3d(
                nid_p, use_src, use_dst, allowed_layers=try_lyrs,
                allow_sharing=False, bbox_margin_mm=24.0,
                corridor_cells=corr_cells, enforce_domain=True,
                use_wide=(w >= 0.18), max_exp_override=15_000, stride=2,
                net_id_pair=nid_n,
            )
            if path is None:
                continue
            center_segs, center_vias = self._compress_path(path, w, 0.25, 0.15)
            if not center_segs or len(center_vias) > 1:
                continue  # Prefer clean planar coupled trunks (0 or 1 symmetric via pair)

            # Offset centerline into parallel P (+half_pitch) and N (-half_pitch) tracks
            # Align polarity with pad order at start to avoid crossover
            first_l, cx0, cy0, cx1, cy1, _ = center_segs[0]
            fl = math.hypot(cx1 - cx0, cy1 - cy0)
            if fl < 1e-4:
                continue
            nx_v, ny_v = -(cy1 - cy0) / fl, (cx1 - cx0) / fl
            # Check dot product with (P - N) vector at start
            sign = 1.0 if ((ax0 - bx0) * nx_v + (ay0 - by0) * ny_v) >= 0.0 else -1.0

            p_segs: list[tuple[int, float, float, float, float, float]] = []
            n_segs: list[tuple[int, float, float, float, float, float]] = []
            p_vias: list[tuple[float, float, float, float]] = []
            n_vias: list[tuple[float, float, float, float]] = []

            prev_p = None
            prev_n = None
            prev_l = None
            for l, s0x, s0y, s1x, s1y, _ in center_segs:
                sl = math.hypot(s1x - s0x, s1y - s0y)
                if sl < 1e-4:
                    continue
                px_off = sign * (-(s1y - s0y) / sl) * half_pitch
                py_off = sign * ((s1x - s0x) / sl) * half_pitch
                p0 = (s0x + px_off, s0y + py_off)
                p1 = (s1x + px_off, s1y + py_off)
                n0 = (s0x - px_off, s0y - py_off)
                n1 = (s1x - px_off, s1y - py_off)
                if prev_p is not None:
                    if l != prev_l:
                        p_vias.append((prev_p[0], prev_p[1], 0.25, 0.15))
                        n_vias.append((prev_n[0], prev_n[1], 0.25, 0.15))
                        p_segs.append((l, prev_p[0], prev_p[1], p0[0], p0[1], w))
                        n_segs.append((l, prev_n[0], prev_n[1], n0[0], n0[1], w))
                    else:
                        p_segs.append((l, prev_p[0], prev_p[1], p0[0], p0[1], w))
                        n_segs.append((l, prev_n[0], prev_n[1], n0[0], n0[1], w))
                p_segs.append((l, p0[0], p0[1], p1[0], p1[1], w))
                n_segs.append((l, n0[0], n0[1], n1[0], n1[1], w))
                prev_p, prev_n, prev_l = p1, n1, l

            if not p_segs or not n_segs:
                continue

            # Connect pads to trunk start/end using properly spaced (>=0.50 mm) staggered vias when changing layer!
            start_l = p_segs[0][0]
            end_l = p_segs[-1][0]
            p_start, n_start = (p_segs[0][1], p_segs[0][2]), (n_segs[0][1], n_segs[0][2])
            p_end, n_end = (p_segs[-1][3], p_segs[-1][4]), (n_segs[-1][3], n_segs[-1][4])

            neck_w = min(w, 0.14 if (pp0.fine_pitch or pp1.fine_pitch) else w)
            if l_start != start_l:
                # Fan vias out to >=0.52 mm separation so 0.25/0.15 mm POFV vias easily clear H2H >= 0.27 mm
                dvx, dvy = p_start[0] - n_start[0], p_start[1] - n_start[1]
                dvl = math.hypot(dvx, dvy)
                if dvl > 1e-4 and dvl < 0.52:
                    push = 0.5 * (0.52 - dvl)
                    pv_s = (p_start[0] + dvx / dvl * push, p_start[1] + dvy / dvl * push)
                    nv_s = (n_start[0] - dvx / dvl * push, n_start[1] - dvy / dvl * push)
                else:
                    pv_s, nv_s = p_start, n_start
                p_vias.append((pv_s[0], pv_s[1], 0.25, 0.15))
                n_vias.append((nv_s[0], nv_s[1], 0.25, 0.15))
                p_segs.insert(0, (start_l, pv_s[0], pv_s[1], p_start[0], p_start[1], neck_w))
                n_segs.insert(0, (start_l, nv_s[0], nv_s[1], n_start[0], n_start[1], neck_w))
                p_segs.insert(0, (l_start, ax0, ay0, pv_s[0], pv_s[1], neck_w))
                n_segs.insert(0, (l_start, bx0, by0, nv_s[0], nv_s[1], neck_w))
            else:
                p_segs.insert(0, (start_l, ax0, ay0, p_start[0], p_start[1], neck_w))
                n_segs.insert(0, (start_l, bx0, by0, n_start[0], n_start[1], neck_w))

            if l_end != end_l:
                dvx, dvy = p_end[0] - n_end[0], p_end[1] - n_end[1]
                dvl = math.hypot(dvx, dvy)
                if dvl > 1e-4 and dvl < 0.52:
                    push = 0.5 * (0.52 - dvl)
                    pv_e = (p_end[0] + dvx / dvl * push, p_end[1] + dvy / dvl * push)
                    nv_e = (n_end[0] - dvx / dvl * push, n_end[1] - dvy / dvl * push)
                else:
                    pv_e, nv_e = p_end, n_end
                p_vias.append((pv_e[0], pv_e[1], 0.25, 0.15))
                n_vias.append((nv_e[0], nv_e[1], 0.25, 0.15))
                p_segs.append((end_l, p_end[0], p_end[1], pv_e[0], pv_e[1], neck_w))
                n_segs.append((end_l, n_end[0], n_end[1], nv_e[0], nv_e[1], neck_w))
                p_segs.append((l_end, pv_e[0], pv_e[1], ax1, ay1, neck_w))
                n_segs.append((l_end, nv_e[0], nv_e[1], bx1, by1, neck_w))
            else:
                p_segs.append((end_l, p_end[0], p_end[1], ax1, ay1, neck_w))
                n_segs.append((end_l, n_end[0], n_end[1], bx1, by1, neck_w))

            # Exact geometric check for BOTH P and N against board AND against each other!
            ok_all = True
            for vx, vy, vd, vdr in p_vias:
                if not self.exact_via_ok(vx, vy, vd, vdr, nid_p):
                    ok_all = False
                    break
            if ok_all:
                for vx, vy, vd, vdr in n_vias:
                    if not self.exact_via_ok(vx, vy, vd, vdr, nid_n):
                        ok_all = False
                        break
            if ok_all:
                for l, x0, y0, x1, y1, sw in p_segs:
                    if math.hypot(x1 - x0, y1 - y0) > 1e-4 and not self.exact_seg_ok(l, x0, y0, x1, y1, sw, nid_p):
                        ok_all = False
                        break
            if ok_all:
                for l, x0, y0, x1, y1, sw in n_segs:
                    if math.hypot(x1 - x0, y1 - y0) > 1e-4 and not self.exact_seg_ok(l, x0, y0, x1, y1, sw, nid_n):
                        ok_all = False
                        break
            # Pair internal clearance check (P vs N)
            if ok_all:
                pair_clr = max(0.135, self._clr_between(nid_p, nid_n) - 0.01)
                for pl, px0, py0, px1, py1, pw in p_segs:
                    for nl, nx0, ny0, nx1, ny1, nw in n_segs:
                        if pl == nl and dist_seg_seg(px0, py0, px1, py1, nx0, ny0, nx1, ny1) < (pw + nw) * 0.5 + pair_clr:
                            ok_all = False
                            break
                    if not ok_all:
                        break
            if ok_all:
                for pvx, pvy, pvd, pvdr in p_vias:
                    for nvx, nvy, nvd, nvdr in n_vias:
                        if math.hypot(pvx - nvx, pvy - nvy) < max((pvd + nvd) * 0.5 + MIN_SPACE, (pvdr + nvdr) * 0.5 + MIN_H2H):
                            ok_all = False
                            break
                    if not ok_all:
                        break
            if ok_all:
                self.commit_route(nid_p, p_segs, p_vias, locked=True)
                self.commit_route(nid_n, n_segs, n_vias, locked=True)
                if guard_vias:
                    if not hasattr(self, "_deferred_guard_vias"):
                        self._deferred_guard_vias = []
                    self._deferred_guard_vias.append((center_segs, half_pitch + w * 0.5 + 0.55))
                return True
        return False

    def _add_audio_guard_vias(self, center_segs: list[tuple[int, float, float, float, float, float]], offset_mm: float) -> None:
        gnd_id = self.net_name_to_id.get("GND", 0)
        if gnd_id <= 0:
            return
        for _, x0, y0, x1, y1, _ in center_segs:
            sl = math.hypot(x1 - x0, y1 - y0)
            if sl < 3.5:
                continue
            nx_v, ny_v = -(y1 - y0) / sl, (x1 - x0) / sl
            n_steps = max(1, int(sl // 4.5))
            for k in range(1, n_steps + 1):
                t = k / (n_steps + 1)
                cx = x0 + t * (x1 - x0)
                cy = y0 + t * (y1 - y0)
                for sgn in (-1.0, 1.0):
                    vx = cx + sgn * nx_v * offset_mm
                    vy = cy + sgn * ny_v * offset_mm
                    if self.exact_via_ok(vx, vy, 0.35, 0.20, gnd_id):
                        self.commit_route(gnd_id, [], [(vx, vy, 0.35, 0.20)], locked=True)
                        self.stats["stage3_audio_guard_vias"] += 1

    # ------------------------------------------------------------------
    # Stage 4: Domain-Aware 3D A* + PathFinder Rip-Up/Reroute
    # ------------------------------------------------------------------

    def _net_span(self, nid: int) -> float:
        ps = self.pads_by_net.get(nid, [])
        if len(ps) < 2:
            return 0.0
        xs = [p.x for p in ps]
        ys = [p.y for p in ps]
        return (max(xs) - min(xs)) + (max(ys) - min(ys))

    def _route_net_mst(self, nid: int, allowed_layers: tuple[int, ...] = (0, 1, 2, 3),
                       locked: bool = False, allow_ripup: bool = True,
                       enforce_domain: bool = True) -> int:
        pads = self.pads_by_net.get(nid, [])
        if len(pads) < 2:
            return 0
        width = self.net_width.get(nid, 0.12)
        routed_count = 0

        # Build components from union-find; NEVER abort an entire multi-pad net because one pair is blocked!
        failed_pairs: set[tuple[int, int]] = set()
        while True:
            comps: dict[int, list[PadInfo]] = defaultdict(list)
            for p in pads:
                comps[self._uf_find(nid, p.idx)].append(p)
            if len(comps) <= 1:
                break

            comp_keys = list(comps.keys())
            best_d = 1e9
            best_pair = None
            best_ck = None
            for i in range(len(comp_keys)):
                ca = comps[comp_keys[i]]
                for j in range(i + 1, len(comp_keys)):
                    ck_pair = (min(comp_keys[i], comp_keys[j]), max(comp_keys[i], comp_keys[j]))
                    if ck_pair in failed_pairs:
                        continue
                    cb = comps[comp_keys[j]]
                    for pa in ca:
                        for pb in cb:
                            d = math.hypot(pa.x - pb.x, pa.y - pb.y)
                            if d < best_d:
                                best_d = d
                                best_pair = (pa, pb)
                                best_ck = ck_pair
            if best_pair is None:
                break
            pa, pb = best_pair
            rid = self.route_edge_exact(
                nid, pa, pb, width, allowed_layers=allowed_layers,
                locked=locked, allow_ripup=allow_ripup, enforce_domain=enforce_domain,
            )
            if rid is None:
                failed_pairs.add(best_ck)
                continue
            self._uf_union(nid, pa.idx, pb.idx)
            routed_count += 1
        return routed_count

    def stage4_route_remaining(self, seed: int = 0) -> None:
        """Stage 4: True PathFinder Negotiated-Congestion 3D Router (McMurchie-Ebeling).

        Routes ALL remaining MST edges (including SDRAM/NOR/SD buses and all signal/power nets)
        simultaneously with negotiated congestion (`pres_fac * occ + hist_cost`), so easy nets
        globally yield congested corridors around U1/U100/U300/U400/J300 to constrained pins
        with minimal vias and 0 exact geometric conflicts!
        """
        t0 = time.time()
        all_nids = [nid for nid, ps in self.pads_by_net.items() if len(ps) >= 2]
        gnd_id = self.net_name_to_id.get("GND", 0)

        # Build full Prim MST edge list over all remaining disconnected pad components
        mst_edges: list[tuple[int, PadInfo, PadInfo, float, tuple[int, ...], bool]] = []
        short_direct = 0

        # Route EPD_HV nets on layers where they won't slice In6.Cu islands, and preserve >=0.40mm creepage
        for nid in all_nids:
            pads = self.pads_by_net[nid]
            nname = self.net_id_to_name[nid]
            is_bus = net_base(nname).startswith(("SDRAM_", "NOR_", "SD_CLK", "SD_CMD", "SD_DAT"))
            width = self.net_width.get(nid, 0.12)
            if self.net_is_analog_audio.get(nid, False):
                lyrs = (0, 1)
            elif nname in IN6_ISLANDS or self.net_is_epd_hv.get(nid, False):
                lyrs = (0, 1, 2, 3)
            else:
                lyrs = (0, 1, 2, 3, 4)

            # Collect connected components
            comps: dict[int, list[PadInfo]] = defaultdict(list)
            for p in pads:
                comps[self._uf_find(nid, p.idx)].append(p)
            if len(comps) <= 1:
                continue

            # Prim MST over components
            comp_keys = list(comps.keys())
            in_tree = {comp_keys[0]}
            while len(in_tree) < len(comp_keys):
                best_d = 1e9
                best_pair = None
                best_ck = None
                for ca_k in in_tree:
                    for cb_k in comp_keys:
                        if cb_k in in_tree:
                            continue
                        for pa in comps[ca_k]:
                            for pb in comps[cb_k]:
                                d = math.hypot(pa.x - pb.x, pa.y - pb.y)
                                if d < best_d:
                                    best_d = d
                                    best_pair = (pa, pb)
                                    best_ck = cb_k
                if best_pair is None or best_ck is None:
                    break
                in_tree.add(best_ck)
                pa, pb = best_pair
                # Fast direct short hop (<= 2.2 mm same layer, zero vias!)
                done_direct = False
                if best_d <= 2.2:
                    common_l = pa.layer_mask & pb.layer_mask
                    for l in (0, 3):
                        if common_l & (1 << l):
                            sw = min(width, 0.12) if (pa.fine_pitch or pb.fine_pitch) else width
                            if self.exact_seg_ok(l, pa.x, pa.y, pb.x, pb.y, sw, nid):
                                self.commit_route(nid, [(l, pa.x, pa.y, pb.x, pb.y, sw)], [], locked=True)
                                self._uf_union(nid, pa.idx, pb.idx)
                                short_direct += 1
                                done_direct = True
                                break
                if not done_direct:
                    mst_edges.append((nid, pa, pb, width, lyrs, is_bus))

        # Order: NON-SDRAM U1 signals FIRST (short-to-long, exiting straight out of U1 N/S/E/W launchpad!),
        # then SDRAM bus (wraps cleanly outside the 3.5mm U1 halo!), then fine-pitch ICs, then remaining!
        import random as _rand
        _rng = _rand.Random(seed)
        _tier_jit = {id(e): (_rng.random() if seed > 0 else 0.0) for e in mst_edges}
        mst_edges.sort(key=lambda e: (
            0 if ((self.net_touches_bga.get(e[0], False) or e[1].ref == "U1" or e[2].ref == "U1") and not e[5]) else (
                1 if e[5] else (
                    2 if (e[1].fine_pitch or e[2].fine_pitch) else (
                        3 if is_power_net(self.net_id_to_name[e[0]]) else 4
                    )
                )
            ),
            math.hypot(e[1].x - e[2].x, e[1].y - e[2].y) + (0.45 * (_tier_jit[id(e)] - 0.5) if seed > 0 else 0.0),
        ))
        n_edges = len(mst_edges)
        # Stage 3B Pre-Stage-4 Pocket & Fine-Pitch Escape Pass: test EVERY SMD terminal for 25-cell open escape
        pre_escaped = 0
        seen_pre_p: set[int] = set()
        pocket_refs = ("U300", "J300", "J304", "U203", "U207", "U201", "U201B", "U314", "U419", "U425", "U429", "U437", "U442")
        for nid_e, pa_e, pb_e, w_e, ly_e, _ in mst_edges:
            nname_e = self.net_id_to_name.get(nid_e, "")
            if nname_e == "GND":
                continue
            for p_e in (pa_e, pb_e):
                if p_e.idx in seen_pre_p or p_e.idx in self.pad_escape or p_e.is_tht:
                    continue
                seen_pre_p.add(p_e.idx)
                n_esc_before = len(self.pad_escape)
                t_pre = self._pad_entry_terminal(p_e, nid_e, min(w_e, 0.098), ly_e, locked_only_check=False)
                if len(self.pad_escape) > n_esc_before:
                    pre_escaped += 1
                    continue
                is_pocket = (t_pre is None) or (self._open_pocket_cells(t_pre[0], t_pre[1], t_pre[2], nid_e, limit=25) < 25)
                if (is_pocket or p_e.ref in pocket_refs) and (not any(math.hypot(self.vias[v].x - p_e.x, self.vias[v].y - p_e.y) < 0.08 for v in self.vias_by_net.get(nid_e, ()) if v in self.vias)):
                    try_ls = (1,) if self.net_is_analog_audio.get(nid_e, False) else (1, 2, 3)
                    if self._pofv_escape_pad(p_e, nid_e, locked=True, try_layers=try_ls, min_pocket=25, w_stub=0.095):
                        pre_escaped += 1
        print(f"  [Stage 3B Fine-Pitch Escape] pre-escaped {pre_escaped} boxed-in fine-pitch terminals cleanly onto In2/In4")
        print(f"  [Stage 4 PathFinder] {n_edges} MST edges to negotiate ({short_direct} short direct hops already committed)")

        # Snapshot Stage 1-3 + direct-hop LOCKED obstacles so PathFinder NEVER collides with un-rippable routes!
        locked_net = array.array("i", self.dyn_net)
        locked_via_net = array.array("i", self.dyn_via_net)
        base_locked_net = array.array(self.dyn_net.typecode, self.dyn_net)
        base_locked_cnt = array.array(self.dyn_cnt.typecode, self.dyn_cnt)
        base_locked_via_net = array.array(self.dyn_via_net.typecode, self.dyn_via_net)
        base_locked_via_cnt = array.array(self.dyn_via_cnt.typecode, self.dyn_via_cnt)
        locked_via_buckets: dict[tuple[int, int], tuple[int, ...]] = {
            k: tuple(v for v in vs if v in self.vias)
            for k, vs in self.via_buckets.items()
        }
        locked_via_buckets = {k: v for k, v in locked_via_buckets.items() if v}
        locked_seg_buckets: list[dict[tuple[int, int], tuple[int, ...]]] = []
        for l_idx in range(NL):
            lb = {
                k: tuple(s for s in ss if s in self.segs)
                for k, ss in self.seg_buckets[l_idx].items()
            }
            locked_seg_buckets.append({k: v for k, v in lb.items() if v})

        def exact_via_ok_locked_fast(x: float, y: float, diam: float, drill: float, net_id: int) -> bool:
            r_cu = diam * 0.5
            r_dr = drill * 0.5
            if not inside_board_edge(x, y, MIN_EDGE + r_cu):
                return False
            if pt_in_rf_keepout(x, y, r_cu + 0.20):
                return False
            bx0 = int(math.floor(x - 0.8))
            bx1 = int(math.floor(x + 0.8))
            by0 = int(math.floor(y - 0.8))
            by1 = int(math.floor(y + 0.8))
            my_clr = self.net_clr.get(net_id, MIN_SPACE)
            seen_pads: set[int] = set()
            for bx in range(bx0, bx1 + 1):
                for by in range(by0, by1 + 1):
                    ps = self.pad_buckets.get((bx, by))
                    if not ps:
                        continue
                    for p in ps:
                        if p.idx in seen_pads:
                            continue
                        seen_pads.add(p.idx)
                        if p.net_id == net_id and not p.is_npth:
                            if p.drill_r > 0.0 and math.hypot(x - p.x, y - p.y) < p.drill_r + r_dr + 0.25:
                                return False
                            continue
                        d_cu = dist_pt_pad_copper(x, y, p)
                        clr = max(MIN_SPACE, my_clr, self.net_clr.get(p.net_id, MIN_SPACE))
                        if not p.is_npth:
                            if d_cu < r_cu + clr or d_cu < r_dr + MIN_H2C:
                                return False
                        if p.drill_r > 0.0:
                            dc = math.hypot(x - p.x, y - p.y)
                            if dc < p.drill_r + r_dr + MIN_H2H or dc < p.drill_r + r_cu + MIN_H2C:
                                return False
            seen_vias: set[int] = set()
            for bx in range(bx0, bx1 + 1):
                for by in range(by0, by1 + 1):
                    vs = locked_via_buckets.get((bx, by))
                    if not vs:
                        continue
                    for vid in vs:
                        if vid in seen_vias:
                            continue
                        seen_vias.add(vid)
                        vo = self.vias.get(vid)
                        if vo is None:
                            continue
                        dc = math.hypot(x - vo.x, y - vo.y)
                        if vo.net_id == net_id:
                            if dc < vo.drill * 0.5 + r_dr + MIN_H2H:
                                return False
                            continue
                        clr = max(MIN_SPACE, my_clr, self.net_clr.get(vo.net_id, MIN_SPACE))
                        if (dc < vo.diam * 0.5 + r_cu + clr
                                or dc < vo.drill * 0.5 + r_dr + MIN_H2H
                                or dc < max(vo.drill * 0.5 + r_cu, vo.diam * 0.5 + r_dr) + MIN_H2C):
                            return False
            for l_i in range(NL):
                bkt = locked_seg_buckets[l_i]
                seen_s: set[int] = set()
                for bx in range(bx0, bx1 + 1):
                    for by in range(by0, by1 + 1):
                        ss = bkt.get((bx, by))
                        if not ss:
                            continue
                        for sid in ss:
                            if sid in seen_s:
                                continue
                            seen_s.add(sid)
                            so = self.segs.get(sid)
                            if so is None or so.net_id == net_id:
                                continue
                            d = dist_pt_seg(x, y, so.x0, so.y0, so.x1, so.y1)
                            clr = max(MIN_SPACE, my_clr, self.net_clr.get(so.net_id, MIN_SPACE))
                            req = max(r_cu + so.width * 0.5 + clr, r_dr + so.width * 0.5 + MIN_H2C)
                            if d < req:
                                return False
            return True

        pf_global_via_caches: dict[tuple[float, float], bytearray] = {}

        def get_pf_via_cache(vdiam: float, net_id: int) -> tuple[bytearray, float]:
            my_clr = self.net_clr.get(net_id, MIN_SPACE)
            key = (vdiam, my_clr)
            arr = pf_global_via_caches.get(key)
            if arr is None:
                arr = bytearray(NXY)
                pf_global_via_caches[key] = arr
            return arr, my_clr

        self._pf_locked_via_fn = exact_via_ok_locked_fast
        self._pf_get_via_cache = get_pf_via_cache

        # PathFinder history (separate from locked Stage 1-3 obstacles!)
        pf_hist = array.array("f", [0.0] * (NL * NXY))
        pf_via_hist = array.array("f", [0.0] * NXY)
        edge_rids: list[int] = [-1] * n_edges
        rid_to_ei: dict[int, int] = {}

        # Optional Native C11 + Win32 Parallel PathFinder Accelerator
        native_pf = None
        if self.use_native:
            try:
                from astar_pf_native import load_native_lib, NativePFSolver  # noqa: E402
                nlib = load_native_lib()
                if nlib is not None:
                    in6_nids = {nid for nid, nm in self.net_id_to_name.items() if nm in IN6_ISLANDS}
                    native_pf = NativePFSolver(
                        nlib, self, BOARD_W, BOARD_H, CORNER_R,
                        MIN_SPACE, MIN_H2C, MIN_H2H, MIN_EDGE, RF_KEEPOUTS,
                        NX, NY, NL, GRID,
                        locked_net, locked_via_net, pf_hist, pf_via_hist,
                        in6_nids, n_threads=self.native_threads,
                    )
                    native_pf.grids.strict_via_cb = 0
                    self._native_pf = native_pf
                    print(f"  [Native C11+Threads] Loaded astar_pf_native.dll ({native_pf.n_threads} worker threads)")
            except Exception as exc:
                print(f"  [Native C11] Fallback to Python A*: {exc}")
                native_pf = None
                self._native_pf = None

        def check_and_find_victims(nid: int, segs_chk: list, vias_chk: list) -> tuple[bool, set[int], list[tuple[int, float, float]], list[tuple[float, float]]]:
            """Verify 0 static/locked violations; collect ALL unlocked blocking route_ids."""
            victims: set[int] = set()
            seg_hits: list[tuple[int, float, float]] = []
            via_hits: list[tuple[float, float]] = []
            for vx, vy, vd, vdr in vias_chk:
                if not self.exact_via_ok(vx, vy, vd, vdr, nid, locked_only=True):
                    return False, set(), [], []
                r_cu, r_dr = vd * 0.5, vdr * 0.5
                bx0, bx1 = int(math.floor(vx - 0.8)), int(math.floor(vx + 0.8))
                by0, by1 = int(math.floor(vy - 0.8)), int(math.floor(vy + 0.8))
                for bx in range(bx0, bx1 + 1):
                    for by in range(by0, by1 + 1):
                        for vid in self.via_buckets.get((bx, by), ()):
                            vo = self.vias.get(vid)
                            if vo is None or vo.fixed:
                                continue
                            dc = math.hypot(vx - vo.x, vy - vo.y)
                            if vo.net_id == nid:
                                if dc < vo.drill * 0.5 + r_dr + MIN_H2H:
                                    victims.add(vo.route_id)
                                    via_hits.append((vx, vy))
                                continue
                            clr = self._clr_between(nid, vo.net_id)
                            if (dc < vo.diam * 0.5 + r_cu + clr
                                    or dc < vo.drill * 0.5 + r_dr + MIN_H2H
                                    or dc < max(vo.drill * 0.5 + r_cu, vo.diam * 0.5 + r_dr) + MIN_H2C):
                                victims.add(vo.route_id)
                                via_hits.append((vx, vy))
                for l in range(NL):
                    bkt = self.seg_buckets[l]
                    for bx in range(bx0, bx1 + 1):
                        for by in range(by0, by1 + 1):
                            for sid in bkt.get((bx, by), ()):
                                so = self.segs.get(sid)
                                if so is None or so.fixed or so.net_id == nid:
                                    continue
                                d = dist_pt_seg(vx, vy, so.x0, so.y0, so.x1, so.y1)
                                clr = self._clr_between(nid, so.net_id)
                                if d < max(r_cu + so.width * 0.5 + clr, r_dr + so.width * 0.5 + MIN_H2C):
                                    victims.add(so.route_id)
                                    via_hits.append((vx, vy))

            for l, x0, y0, x1, y1, sw in segs_chk:
                if math.hypot(x1 - x0, y1 - y0) <= 1e-4:
                    continue
                hw = sw * 0.5
                if not inside_board_edge(x0, y0, MIN_EDGE + hw) or not inside_board_edge(x1, y1, MIN_EDGE + hw):
                    return False, set(), [], []
                if seg_in_rf_keepout(x0, y0, x1, y1, hw + 0.15):
                    return False, set(), [], []
                bx0, bx1 = int(math.floor(min(x0, x1) - 0.8)), int(math.floor(max(x0, x1) + 0.8))
                by0, by1 = int(math.floor(min(y0, y1) - 0.8)), int(math.floor(max(y0, y1) + 0.8))
                lbit = 1 << l
                h2c_req = MIN_H2C_BGA if (in_u1_bga_box(x0, y0) and in_u1_bga_box(x1, y1)) else MIN_H2C
                for bx in range(bx0, bx1 + 1):
                    for by in range(by0, by1 + 1):
                        for p in self.pad_buckets.get((bx, by), ()):
                            if p.net_id == nid and not p.is_npth:
                                continue
                            if (p.layer_mask & lbit) and not p.is_npth:
                                if dist_seg_pad_copper(x0, y0, x1, y1, p) < hw + self._clr_seg_pad(nid, p, x0, y0, x1, y1):
                                    return False, set(), [], []
                            if p.drill_r > 0.0 and dist_pt_seg(p.x, p.y, x0, y0, x1, y1) < p.drill_r + hw + h2c_req:
                                return False, set(), [], []
                        for vid in self.via_buckets.get((bx, by), ()):
                            vo = self.vias.get(vid)
                            if vo is None or vo.net_id == nid:
                                continue
                            d = dist_pt_seg(vo.x, vo.y, x0, y0, x1, y1)
                            clr = self._clr_between(nid, vo.net_id)
                            req = max(vo.diam * 0.5 + hw + clr, vo.drill * 0.5 + hw + MIN_H2C)
                            if d < req:
                                if vo.fixed:
                                    return False, set(), [], []
                                victims.add(vo.route_id)
                                seg_hits.append((l, vo.x, vo.y))
                        for sid in self.seg_buckets[l].get((bx, by), ()):
                            so = self.segs.get(sid)
                            if so is None or so.net_id == nid:
                                continue
                            clr = self._clr_between(nid, so.net_id)
                            if dist_seg_seg(x0, y0, x1, y1, so.x0, so.y0, so.x1, so.y1) < hw + so.width * 0.5 + clr:
                                if so.fixed:
                                    return False, set(), [], []
                                victims.add(so.route_id)
                                seg_hits.append((l, 0.5 * (so.x0 + so.x1), 0.5 * (so.y0 + so.y1)))
            return True, victims, seg_hits, via_hits

        def commit_pf_edge(ei: int, all_segs: list, vias: list) -> None:
            nid, pa, pb, _, _, is_bus = mst_edges[ei]
            rid = self.commit_route(nid, all_segs, vias, locked=False)
            edge_rids[ei] = rid
            rid_to_ei[rid] = ei
            self._uf_union(nid, pa.idx, pb.idx)
            if is_bus:
                self.stats["stage3_bus_edges"] += 1

        def ripup_pf_edge(ei: int) -> None:
            rid = edge_rids[ei]
            if rid > 0:
                rid_to_ei.pop(rid, None)
                self.ripup_route(rid)
                edge_rids[ei] = -1
                self.stats["stage4_ripups"] += 1

        def try_strict_edge(ei: int, stride: int = 2, enforce_dom: bool = True, width_cap: float = 9.0) -> bool:
            """Fast zero-conflict exact routing attempt with LIVE pad terminals + pinch retry (NEVER commits any conflict!)."""
            nid, pa, pb, orig_w, lyrs, _ = mst_edges[ei]
            w = min(orig_w, width_cap)
            use_lyrs = lyrs if enforce_dom else ((0, 1, 2, 3) if self.net_id_to_name.get(nid, "") in IN6_ISLANDS else (0, 1, 2, 3, 4))
            vdiam = 0.30 if w >= 0.22 else 0.25
            dist_e = math.hypot(pa.x - pb.x, pa.y - pb.y)
            if stride >= 2 and dist_e >= 12.0:
                tries = ((4, enforce_dom, w), (2, enforce_dom, w), (1, False, min(w, 0.10)))
            elif stride >= 2:
                tries = ((2, enforce_dom, w), (1, False, min(w, 0.10)))
            else:
                tries = ((1, enforce_dom, w),)
            for st_try, dom_try, w_try in tries:
                ly_try = use_lyrs if dom_try else ((0, 1, 2, 3) if self.net_id_to_name.get(nid, "") in IN6_ISLANDS else (0, 1, 2, 3, 4))
                ta = self._pad_entry_terminal(pa, nid, w_try, ly_try)
                tb = self._pad_entry_terminal(pb, nid, w_try, ly_try)
                if ta is None or tb is None:
                    continue
                src = (ta[0], ta[1], ta[2])
                dst = (tb[0], tb[1], tb[2])
                stubs_a, stubs_b = ta[3], tb[3]
                vd_try = 0.25 if w_try <= 0.13 else vdiam
                ex_blk: set[int] = set()
                for _att in range(2):
                    path = self._astar_pf(
                        nid, src, dst, ly_try,
                        locked_net, locked_via_net, pf_hist, pf_via_hist,
                        pres_fac=1.0, allow_sharing=False, stride=st_try,
                        enforce_domain=dom_try, max_exp=(120_000 if st_try == 1 else (36_000 if st_try >= 4 else 64_000)),
                        vdiam=vd_try, vdrill=0.15, use_wide=(w_try >= 0.18),
                        extra_blocked=ex_blk if ex_blk else None,
                    )
                    if path is None:
                        break
                    segs, vias = self._compress_path(path, w_try, vd_try, 0.15)
                    all_segs = stubs_a + segs + stubs_b
                    ok_sl, victims, s_hits, v_hits = check_and_find_victims(nid, all_segs, vias)
                    if ok_sl and not victims:
                        commit_pf_edge(ei, all_segs, vias)
                        return True
                    # Block local pinch cells and retry once!
                    if not s_hits and not v_hits:
                        break
                    for l_h, cx, cy in s_hits:
                        gx, gy = int(round(cx / GRID)), int(round(cy / GRID))
                        for ox in (-2, -1, 0, 1, 2):
                            for oy in (-2, -1, 0, 1, 2):
                                if 0 <= gx + ox < NX and 0 <= gy + oy < NY:
                                    ex_blk.add(l_h * NXY + (gy + oy) * NX + (gx + ox))
                    for vx_h, vy_h in v_hits:
                        gx, gy = int(round(vx_h / GRID)), int(round(vy_h / GRID))
                        for l_h in range(NL):
                            for ox in (-2, -1, 0, 1, 2):
                                for oy in (-2, -1, 0, 1, 2):
                                    if 0 <= gx + ox < NX and 0 <= gy + oy < NY:
                                        ex_blk.add(l_h * NXY + (gy + oy) * NX + (gx + ox))
            return False

        # True McMurchie-Ebeling Negotiated-Congestion PathFinder!
        # Pre-resolve static/locked-clean pad terminals once so ALL 1,409 edges route in Iteration 1!
        def check_static_locked_pts(nid: int, segs_chk: list, vias_chk: list) -> tuple[bool, list[tuple[int, float, float]]]:
            """Verify 0 static/locked collisions; return exact collision points for local pinch retry."""
            bad_pts: list[tuple[int, float, float]] = []
            for vx, vy, vd, vdr in vias_chk:
                if not exact_via_ok_locked_fast(vx, vy, vd, vdr, nid):
                    for kl in range(NL):
                        bad_pts.append((kl, vx, vy))
                    return False, bad_pts
            for l, x0, y0, x1, y1, sw in segs_chk:
                if math.hypot(x1 - x0, y1 - y0) <= 1e-4:
                    continue
                hw = sw * 0.5
                if not inside_board_edge(x0, y0, MIN_EDGE + hw) or not inside_board_edge(x1, y1, MIN_EDGE + hw):
                    bad_pts.append((l, 0.5 * (x0 + x1), 0.5 * (y0 + y1)))
                    return False, bad_pts
                if seg_in_rf_keepout(x0, y0, x1, y1, hw + 0.15):
                    bad_pts.append((l, 0.5 * (x0 + x1), 0.5 * (y0 + y1)))
                    return False, bad_pts
                bx0, bx1 = int(math.floor(min(x0, x1) - 0.8)), int(math.floor(max(x0, x1) + 0.8))
                by0, by1 = int(math.floor(min(y0, y1) - 0.8)), int(math.floor(max(y0, y1) + 0.8))
                lbit = 1 << l
                h2c_req = MIN_H2C_BGA if (in_u1_bga_box(x0, y0) and in_u1_bga_box(x1, y1)) else MIN_H2C
                for bx in range(bx0, bx1 + 1):
                    for by in range(by0, by1 + 1):
                        for p in self.pad_buckets.get((bx, by), ()):
                            if p.net_id == nid and not p.is_npth:
                                continue
                            if (p.layer_mask & lbit) and not p.is_npth:
                                if dist_seg_pad_copper(x0, y0, x1, y1, p) < hw + self._clr_seg_pad(nid, p, x0, y0, x1, y1):
                                    bad_pts.append((l, p.x, p.y))
                                    return False, bad_pts
                            if p.drill_r > 0.0 and dist_pt_seg(p.x, p.y, x0, y0, x1, y1) < p.drill_r + hw + h2c_req:
                                bad_pts.append((l, p.x, p.y))
                                return False, bad_pts
                        for vid in locked_via_buckets.get((bx, by), ()):
                            vo = self.vias.get(vid)
                            if vo is None or vo.net_id == nid:
                                continue
                            clr = self._clr_between(nid, vo.net_id)
                            req = max(vo.diam * 0.5 + hw + clr, vo.drill * 0.5 + hw + MIN_H2C)
                            if dist_pt_seg(vo.x, vo.y, x0, y0, x1, y1) < req:
                                bad_pts.append((l, vo.x, vo.y))
                                return False, bad_pts
                        for sid in locked_seg_buckets[l].get((bx, by), ()):
                            so = self.segs.get(sid)
                            if so is None or so.net_id == nid:
                                continue
                            clr = self._clr_between(nid, so.net_id)
                            if dist_seg_seg(x0, y0, x1, y1, so.x0, so.y0, so.x1, so.y1) < hw + so.width * 0.5 + clr:
                                bad_pts.append((l, 0.5 * (so.x0 + so.x1), 0.5 * (so.y0 + so.y1)))
                                return False, bad_pts
            return True, bad_pts

        def scan_all_conflicts() -> tuple[set[int], list[tuple[int, float, float]], list[tuple[float, float]]]:
            """Exact spatial-hash conflict scan across all committed PathFinder edges (~0.5s)."""
            conf_eis: set[int] = set()
            seg_cpts: list[tuple[int, float, float]] = []
            via_cpts: list[tuple[float, float]] = []
            for ei in range(n_edges):
                rid = edge_rids[ei]
                if rid <= 0 or rid not in self.routes:
                    continue
                nid, sids, vids, _ = self.routes[rid]
                for vid in vids:
                    vo = self.vias.get(vid)
                    if vo is None:
                        continue
                    vx, vy, r_cu, r_dr = vo.x, vo.y, vo.diam * 0.5, vo.drill * 0.5
                    bx0, bx1 = int(math.floor(vx - 0.8)), int(math.floor(vx + 0.8))
                    by0, by1 = int(math.floor(vy - 0.8)), int(math.floor(vy + 0.8))
                    for bx in range(bx0, bx1 + 1):
                        for by in range(by0, by1 + 1):
                            for vid2 in self.via_buckets.get((bx, by), ()):
                                if vid2 <= vid:
                                    continue
                                vo2 = self.vias.get(vid2)
                                if vo2 is None or vo2.fixed or vo2.route_id == rid:
                                    continue
                                dc_v = math.hypot(vx - vo2.x, vy - vo2.y)
                                if vo2.net_id == nid:
                                    hit = dc_v < vo2.drill * 0.5 + r_dr + MIN_H2H
                                else:
                                    clr = self._clr_between(nid, vo2.net_id)
                                    hit = (dc_v < vo2.diam * 0.5 + r_cu + clr
                                           or dc_v < vo2.drill * 0.5 + r_dr + MIN_H2H
                                           or dc_v < max(vo2.drill * 0.5 + r_cu, vo2.diam * 0.5 + r_dr) + MIN_H2C)
                                if hit:
                                    conf_eis.add(ei)
                                    ei2 = rid_to_ei.get(vo2.route_id)
                                    if ei2 is not None:
                                        conf_eis.add(ei2)
                                    via_cpts.append((0.5 * (vx + vo2.x), 0.5 * (vy + vo2.y)))
                            for l in range(NL):
                                for sid2 in self.seg_buckets[l].get((bx, by), ()):
                                    so2 = self.segs.get(sid2)
                                    if so2 is None or so2.fixed or so2.net_id == nid or so2.route_id == rid:
                                        continue
                                    clr = self._clr_between(nid, so2.net_id)
                                    if dist_pt_seg(vx, vy, so2.x0, so2.y0, so2.x1, so2.y1) < max(r_cu + so2.width * 0.5 + clr, r_dr + so2.width * 0.5 + MIN_H2C):
                                        conf_eis.add(ei)
                                        ei2 = rid_to_ei.get(so2.route_id)
                                        if ei2 is not None:
                                            conf_eis.add(ei2)
                                        via_cpts.append((vx, vy))
                                        seg_cpts.append((l, vx, vy))
                for sid in sids:
                    so = self.segs.get(sid)
                    if so is None:
                        continue
                    l, x0, y0, x1, y1, hw = so.layer, so.x0, so.y0, so.x1, so.y1, so.width * 0.5
                    bx0, bx1 = int(math.floor(min(x0, x1) - 0.65)), int(math.floor(max(x0, x1) + 0.65))
                    by0, by1 = int(math.floor(min(y0, y1) - 0.65)), int(math.floor(max(y0, y1) + 0.65))
                    bkt = self.seg_buckets[l]
                    for bx in range(bx0, bx1 + 1):
                        for by in range(by0, by1 + 1):
                            for sid2 in bkt.get((bx, by), ()):
                                if sid2 <= sid:
                                    continue
                                so2 = self.segs.get(sid2)
                                if so2 is None or so2.fixed or so2.net_id == nid or so2.route_id == rid:
                                    continue
                                clr = self._clr_between(nid, so2.net_id)
                                if dist_seg_seg(x0, y0, x1, y1, so2.x0, so2.y0, so2.x1, so2.y1) < hw + so2.width * 0.5 + clr:
                                    conf_eis.add(ei)
                                    ei2 = rid_to_ei.get(so2.route_id)
                                    if ei2 is not None:
                                        conf_eis.add(ei2)
                                    seg_cpts.append((l, 0.25 * (x0 + x1 + so2.x0 + so2.x1), 0.25 * (y0 + y1 + so2.y0 + so2.y1)))
            return conf_eis, seg_cpts, via_cpts

        def route_pf_edge_neg(ei: int, pres_fac: float, allow_sharing: bool, stride_base: int,
                              enforce_dom: bool, width_cap: float) -> bool:
            nid, pa, pb, orig_w, lyrs, _ = mst_edges[ei]
            w_try = min(orig_w, width_cap)
            is_in6_p = self.net_id_to_name.get(nid, "") in IN6_ISLANDS
            ly_try = lyrs if enforce_dom else ((0, 1, 2, 3) if is_in6_p else (0, 1, 2, 3, 4))
            dyn_ref = locked_net if allow_sharing else None
            ta = self._pad_entry_terminal(pa, nid, w_try, ly_try, dyn_arr=dyn_ref, locked_only_check=allow_sharing)
            tb = self._pad_entry_terminal(pb, nid, w_try, ly_try, dyn_arr=dyn_ref, locked_only_check=allow_sharing)
            if ta is None or tb is None:
                if w_try > 0.10:
                    w_try = 0.098
                    ta = self._pad_entry_terminal(pa, nid, w_try, ly_try, dyn_arr=dyn_ref, locked_only_check=allow_sharing)
                    tb = self._pad_entry_terminal(pb, nid, w_try, ly_try, dyn_arr=dyn_ref, locked_only_check=allow_sharing)
                if ta is None or tb is None:
                    return False
            src = (ta[0], ta[1], ta[2])
            dst = (tb[0], tb[1], tb[2])
            stubs_a, stubs_b = ta[3], tb[3]
            vd_try = 0.25 if (w_try <= 0.15 or allow_sharing) else 0.30
            dist_e = math.hypot(pa.x - pb.x, pa.y - pb.y)
            st_opts = (stride_base, 2, 1) if (stride_base >= 4 and dist_e >= 10.0) else ((2, 1) if (stride_base >= 2 or dist_e > 18.0) else (1, 2))
            for st_try in st_opts:
                ex_blk: set[int] = set()
                for _att in range(5):
                    path = self._astar_pf(
                        nid, src, dst, ly_try,
                        locked_net, locked_via_net, pf_hist, pf_via_hist,
                        pres_fac=pres_fac, allow_sharing=allow_sharing, stride=st_try,
                        enforce_domain=enforce_dom,
                        max_exp=(220_000 if (dist_e > 45.0 or not allow_sharing) else (120_000 if (st_try == 1 or dist_e > 18.0) else 64_000)),
                        vdiam=vd_try, vdrill=0.15, use_wide=(w_try >= 0.18),
                        extra_blocked=ex_blk if ex_blk else None,
                    )
                    if path is None:
                        break
                    segs, vias = self._compress_path(path, w_try, vd_try, 0.15)
                    all_segs = stubs_a + segs + stubs_b
                    if allow_sharing:
                        ok_sl, bad_pts = check_static_locked_pts(nid, all_segs, vias)
                        if ok_sl:
                            commit_pf_edge(ei, all_segs, vias)
                            return True
                        rad = 4 if self.net_clr.get(nid, 0.0) > 0.25 else 2
                        for l_h, cx, cy in bad_pts:
                            gx, gy = int(round(cx / GRID)), int(round(cy / GRID))
                            for ox in range(-rad, rad + 1):
                                for oy in range(-rad, rad + 1):
                                    if 0 <= gx + ox < NX and 0 <= gy + oy < NY:
                                        ex_blk.add(l_h * NXY + (gy + oy) * NX + (gx + ox))
                    else:
                        ok_sl, victims, s_hits, v_hits = check_and_find_victims(nid, all_segs, vias)
                        if ok_sl and not victims:
                            commit_pf_edge(ei, all_segs, vias)
                            return True
                        if not s_hits and not v_hits:
                            break
                        for l_h, cx, cy in s_hits:
                            gx, gy = int(round(cx / GRID)), int(round(cy / GRID))
                            for ox in (-2, -1, 0, 1, 2):
                                for oy in (-2, -1, 0, 1, 2):
                                    if 0 <= gx + ox < NX and 0 <= gy + oy < NY:
                                        ex_blk.add(l_h * NXY + (gy + oy) * NX + (gx + ox))
                        for vx_h, vy_h in v_hits:
                            gx, gy = int(round(vx_h / GRID)), int(round(vy_h / GRID))
                            for l_h in range(NL):
                                for ox in (-2, -1, 0, 1, 2):
                                    for oy in (-2, -1, 0, 1, 2):
                                        if 0 <= gx + ox < NX and 0 <= gy + oy < NY:
                                            ex_blk.add(l_h * NXY + (gy + oy) * NX + (gx + ox))
            return False

        def rebuild_dyn_from_locked() -> None:
            """Reconstruct exact dyn_net/cnt/via_net/cnt IN-PLACE (keeps native C raw pointers valid!)."""
            self.dyn_net[:] = base_locked_net
            self.dyn_cnt[:] = base_locked_cnt
            self.dyn_via_net[:] = base_locked_via_net
            self.dyn_via_cnt[:] = base_locked_via_cnt
            for rid in edge_rids:
                if rid <= 0:
                    continue
                info = self.routes.get(rid)
                if info is None:
                    continue
                _, sids_r, vids_r, _ = info
                for sid_r in sids_r:
                    so_r = self.segs.get(sid_r)
                    if so_r is not None:
                        self._stamp_seg_grid(so_r, +1)
                for vid_r in vids_r:
                    vo_r = self.vias.get(vid_r)
                    if vo_r is not None:
                        self._stamp_via_grid(vo_r, +1)

        # True PathFinder Iterations 1..94: converge conflicts to 0 before strict handoff!
        try:
            for pf_iter in range(1, 95):
                mult_s = 0.92 if seed == 1 else (1.08 if seed == 2 else 1.00)
                pres_fac = min(140.0, 1.5 * mult_s * (1.075 ** (pf_iter - 1)))
                if pf_iter == 1:
                    to_route = list(range(n_edges))
                    allow_sh = True
                    st_base = 4
                    enf_dom = True
                    w_cap = 9.0
                else:
                    rebuild_dyn_from_locked()
                    to_route = sorted(conf_eis | unrouted_set)
                    if (pf_iter + seed) % 2 == 0:
                        to_route.reverse()
                    allow_sh = (pf_iter <= 86) and (len(to_route) > 4)
                    st_base = 2 if pf_iter <= 26 else 1
                    enf_dom = (pf_iter <= 6)
                    w_cap = 0.095 if pf_iter >= 12 else (0.10 if pf_iter >= 5 else (0.12 if pf_iter >= 3 else 9.0))

                # Parallel Win32 thread wave scheduling for early global iterations (rip ONLY current wave!)
                parallel_done: set[int] = set()
                if allow_sh and native_pf is not None and len(to_route) >= 16 and pf_iter <= 6:
                    idx_cursor = 0
                    while idx_cursor < len(to_route):
                        wave_eis: list[int] = []
                        wave_specs: list[dict] = []
                        wave_meta: list[tuple] = []
                        wave_boxes: list[tuple[float, float, float, float]] = []
                        while idx_cursor < len(to_route) and len(wave_eis) < native_pf.n_threads * 2:
                            ei = to_route[idx_cursor]
                            nid, pa, pb, orig_w, lyrs, _ = mst_edges[ei]
                            w_try = min(orig_w, w_cap)
                            vd_try = 0.25 if (w_try <= 0.15 or allow_sh) else 0.30
                            if vd_try != 0.25 or self.net_clr.get(nid, MIN_SPACE) != MIN_SPACE or (orig_w >= 0.18 and w_cap >= 0.18):
                                break
                            margin_box = 2.5
                            bx0 = min(pa.x, pb.x) - margin_box
                            by0 = min(pa.y, pb.y) - margin_box
                            bx1 = max(pa.x, pb.x) + margin_box
                            by1 = max(pa.y, pb.y) + margin_box
                            if any(not (bx1 < obx0 or bx0 > obx1 or by1 < oby0 or by0 > oby1) for obx0, oby0, obx1, oby1 in wave_boxes):
                                if wave_eis:
                                    break
                            is_in6_p = self.net_id_to_name.get(nid, "") in IN6_ISLANDS
                            ly_try = lyrs if enf_dom else ((0, 1, 2, 3) if is_in6_p else (0, 1, 2, 3, 4))
                            ta = self._pad_entry_terminal(pa, nid, w_try, ly_try, dyn_arr=locked_net, locked_only_check=True)
                            tb = self._pad_entry_terminal(pb, nid, w_try, ly_try, dyn_arr=locked_net, locked_only_check=True)
                            if (ta is None or tb is None) and w_try > 0.10:
                                w_try = 0.098
                                ta = self._pad_entry_terminal(pa, nid, w_try, ly_try, dyn_arr=locked_net, locked_only_check=True)
                                tb = self._pad_entry_terminal(pb, nid, w_try, ly_try, dyn_arr=locked_net, locked_only_check=True)
                            if ta is None or tb is None:
                                idx_cursor += 1
                                parallel_done.add(ei)
                                continue
                            dist_e = math.hypot(pa.x - pb.x, pa.y - pb.y)
                            st_try = st_base if (st_base < 4 or dist_e >= 10.0) else 2
                            max_e = 64_000 if pf_iter >= 14 else (32_000 if st_try >= 2 else 28_000)
                            wave_eis.append(ei)
                            wave_boxes.append((bx0, by0, bx1, by1))
                            wave_meta.append((nid, w_try, ta[3], tb[3]))
                            wave_specs.append({
                                "net_id": nid,
                                "src": (ta[0], ta[1], ta[2]),
                                "dst": (tb[0], tb[1], tb[2]),
                                "allowed_layers": ly_try,
                                "pres_fac": pres_fac,
                                "allow_sharing": True,
                                "stride": st_try,
                                "enforce_domain": enf_dom,
                                "max_exp": max_e,
                                "vdiam": 0.25,
                                "vdrill": 0.15,
                                "use_wide": False,
                                "extra_blocked": None,
                            })
                            idx_cursor += 1
                        if wave_eis:
                            for ei_w in wave_eis:
                                if edge_rids[ei_w] > 0:
                                    ripup_pf_edge(ei_w)
                            if len(wave_eis) >= 2:
                                paths = native_pf.solve_batch(wave_specs, vdiam=0.25, vdrill=0.15, clr=MIN_SPACE)
                            else:
                                paths = [native_pf.solve_single(**wave_specs[0])]
                            for ei, meta, pth in zip(wave_eis, wave_meta, paths):
                                nid_w, w_try, stubs_a, stubs_b = meta
                                if pth is not None:
                                    segs, vias = self._compress_path(pth, w_try, 0.25, 0.15)
                                    all_segs = stubs_a + segs + stubs_b
                                    ok_sl, _ = check_static_locked_pts(nid_w, all_segs, vias)
                                    if ok_sl:
                                        commit_pf_edge(ei, all_segs, vias)
                                        parallel_done.add(ei)
                        if idx_cursor < len(to_route) and not wave_eis:
                            idx_cursor += 1

                for ei in to_route:
                    if ei in parallel_done:
                        continue
                    if edge_rids[ei] > 0:
                        ripup_pf_edge(ei)
                    if not route_pf_edge_neg(ei, pres_fac, allow_sh, st_base, enf_dom, w_cap):
                        if allow_sh:
                            # Retry with low pressure min(pres_fac, 3.0) + relaxed domain so NO edge drops out!
                            st_fb = 2 if math.hypot(mst_edges[ei][1].x - mst_edges[ei][2].x, mst_edges[ei][1].y - mst_edges[ei][2].y) > 18.0 else 1
                            route_pf_edge_neg(ei, min(pres_fac, 3.0), True, st_fb, False, 0.095)

                conf_eis, seg_cpts, via_cpts = scan_all_conflicts()
                unrouted_set = {ei for ei in range(n_edges) if edge_rids[ei] <= 0}
                routed_ok = n_edges - len(unrouted_set)
                print(f"  [TruePF iter={pf_iter:2d}] pf={pres_fac:5.2f} routed={routed_ok}/{n_edges}, "
                      f"conflicts={len(conf_eis)} (seg={len(seg_cpts)}, via={len(via_cpts)}), "
                      f"vias={len(self.vias)}, ripups={self.stats['stage4_ripups']} ({time.time() - t0:.1f}s)")

                if not conf_eis and not unrouted_set:
                    break

                # Smooth deduplicated PathFinder history update
                h_seg = 1.0 + 0.30 * pf_iter
                h_via = 2.5 + 0.55 * pf_iter
                seg_cell_set: set[int] = set()
                for l_h, cx, cy in seg_cpts:
                    gx, gy = int(round(cx / GRID)), int(round(cy / GRID))
                    base = l_h * NXY
                    for ox in (-1, 0, 1):
                        for oy in (-1, 0, 1):
                            if 0 <= gx + ox < NX and 0 <= gy + oy < NY:
                                seg_cell_set.add(base + (gy + oy) * NX + (gx + ox))
                for idx_c in seg_cell_set:
                    nv = pf_hist[idx_c] + h_seg
                    pf_hist[idx_c] = 250.0 if nv > 250.0 else nv
                via_cell_set: set[int] = set()
                for vx_h, vy_h in via_cpts:
                    gx, gy = int(round(vx_h / GRID)), int(round(vy_h / GRID))
                    for ox in (-1, 0, 1):
                        for oy in (-1, 0, 1):
                            if 0 <= gx + ox < NX and 0 <= gy + oy < NY:
                                via_cell_set.add((gy + oy) * NX + (gx + ox))
                for idx_v in via_cell_set:
                    nv = pf_via_hist[idx_v] + h_via
                    pf_via_hist[idx_v] = 400.0 if nv > 400.0 else nv

            # Final clean sanitizer: greedy minimum-vertex-cover rip so non-offending halves stay intact, then 2-pass strict reroute!
            rebuild_dyn_from_locked()
            conf_eis, _, _ = scan_all_conflicts()
            if conf_eis:
                ripped_final: list[int] = []
                while conf_eis:
                    ei_pick = sorted(conf_eis)[-1]
                    ripup_pf_edge(ei_pick)
                    ripped_final.append(ei_pick)
                    conf_eis, _, _ = scan_all_conflicts()
                still_unrouted = [ei for ei in range(n_edges) if edge_rids[ei] <= 0]
                for ei in still_unrouted:
                    try_strict_edge(ei, stride=2, enforce_dom=False, width_cap=0.095)
                for ei in [e for e in still_unrouted if edge_rids[e] <= 0]:
                    try_strict_edge(ei, stride=2, enforce_dom=False, width_cap=0.090)
        finally:
            self._native_pf = None
            if native_pf is not None:
                native_pf.close()

        self.stats["stage4_mst_routed"] = sum(1 for r in edge_rids if r > 0) + short_direct
        print(f"[Stage 4 FINAL] True PathFinder clean edges={sum(1 for r in edge_rids if r > 0)}/{n_edges} + {short_direct} direct, "
              f"total_vias={len(self.vias)}, ripups={self.stats['stage4_ripups']} ({time.time() - t0:.1f}s)")

    def _astar_pf(
        self,
        net_id: int,
        src: tuple[int, int, int],
        dst: tuple[int, int, int],
        allowed_layers: tuple[int, ...],
        locked_net: array.array,
        locked_via_net: array.array,
        pf_hist: array.array,
        pf_via_hist: array.array,
        pres_fac: float = 1.8,
        allow_sharing: bool = True,
        stride: int = 2,
        enforce_domain: bool = True,
        max_exp: int = 24_000,
        vdiam: float = 0.25,
        vdrill: float = 0.15,
        use_wide: bool = False,
        extra_blocked: set[int] | None = None,
    ) -> list[tuple[int, int, int]] | None:
        if getattr(self, "_native_pf", None) is not None:
            return self._native_pf.solve_single(
                net_id, src, dst, allowed_layers, pres_fac, allow_sharing,
                stride, enforce_domain, max_exp, vdiam, vdrill, use_wide, extra_blocked,
            )
        sl, sx, sy = src
        tl, tx, ty = dst
        allowed_mask = (1 << sl) | (1 << tl)
        for l in allowed_layers:
            allowed_mask |= (1 << l)

        self.cur_stamp += 1
        stamp = self.cur_stamp
        vstamp = self.visit_stamp
        cstamp = self.closed_stamp
        gcost = self.g_cost
        pidx = self.parent_idx
        spn = self.static_pad_wide if use_wide else self.static_pad_net
        svn = self.static_via_net
        ln = locked_net
        lvn = locked_via_net
        dn = self.dyn_net
        dc = self.dyn_cnt
        dvn = self.dyn_via_net
        dvc = self.dyn_via_cnt

        start_i = sl * NXY + sy * NX + sx
        goal_i = tl * NXY + ty * NX + tx
        vstamp[start_i] = stamp
        gcost[start_i] = 0.0
        pidx[start_i] = -1

        is_aud = self.net_is_audio.get(net_id, False)
        touches_u100 = self.net_touches_u100.get(net_id, False)
        touches_bga = self.net_touches_bga.get(net_id, False)
        check_domain = enforce_domain and (not is_aud)
        bay_x0, bay_y0 = int(60.0 / GRID), int(70.0 / GRID)
        u100_x1, u100_y1 = int(81.5 / GRID), int(87.0 / GRID)
        # U1 3.5mm radial launchpad halo: penalize NON-BGA transit traffic inside 39.5..58.5, 64.5..83.5
        u1_hx0, u1_hx1 = int(39.5 / GRID), int(58.5 / GRID)
        u1_hy0, u1_hy1 = int(64.5 / GRID), int(83.5 / GRID)

        # 5-LAYER ORTHOGONAL HIGHWAY WITH LEAN VIAS:
        # F.Cu=(1.6,1.6), In2=(1.0,3.2) H, In4=(3.2,1.0) V, B.Cu=(1.15,2.8) H, In6=(2.8,1.15) V!
        # via_cost=17.0 keeps total vias lean (~2,400 instead of 4,900!) while preventing long wrong-way walls!
        layer_costs = ((1.60, 1.60), (1.00, 3.20), (3.20, 1.00), (1.15, 2.80), (2.80, 1.15))
        via_cost = 17.0
        wh = 2.40 if stride >= 4 else (2.25 if allow_sharing else (2.10 if stride >= 2 else 1.75))
        in6_mask = self.in6_island_mask
        is_in6_pwr = self.net_id_to_name.get(net_id, "") in IN6_ISLANDS
        via_ok_cache: dict[int, bool] = {}
        pf_locked_via_fn = getattr(self, "_pf_locked_via_fn", None)
        pf_get_via_cache = getattr(self, "_pf_get_via_cache", None)
        global_vcache = None
        global_vclr = MIN_SPACE
        if allow_sharing and pf_get_via_cache is not None:
            global_vcache, global_vclr = pf_get_via_cache(vdiam, net_id)

        heappop = heapq.heappop
        heappush = heapq.heappush
        heap: list[tuple[float, float, int]] = [(wh * (abs(tx - sx) + abs(ty - sy)), 0.0, start_i)]
        expansions = 0
        nx_lim = NX
        nxy_lim = NXY
        near_r = 12 if stride >= 2 else 4

        while heap:
            _, pop_g, cur = heappop(heap)
            if cstamp[cur] == stamp:
                continue
            cstamp[cur] = stamp
            if cur == goal_i:
                path: list[tuple[int, int, int]] = []
                node = cur
                while node != -1:
                    l = node // nxy_lim
                    rem = node - l * nxy_lim
                    y = rem // nx_lim
                    x = rem - y * nx_lim
                    path.append((l, x, y))
                    node = pidx[node]
                path.reverse()
                return path

            expansions += 1
            if expansions > max_exp:
                return None

            cg = pop_g
            l = cur // nxy_lim
            rem = cur - l * nxy_lim
            y = rem // nx_lim
            x = rem - y * nx_lim
            cx_cost, cy_cost = layer_costs[l]
            base_l = l * nxy_lim

            st_step = 1 if (stride == 1 or abs(x - tx) + abs(y - ty) <= near_r or abs(x - sx) + abs(y - sy) <= near_r) else stride

            for dx0, dy0, step_c in ((1, 0, cx_cost), (-1, 0, cx_cost), (0, 1, cy_cost), (0, -1, cy_cost)):
                nx = x + dx0 * st_step
                ny = y + dy0 * st_step
                if nx < 2 or nx >= nx_lim - 2 or ny < 2 or ny >= NY - 2:
                    continue
                dom_pen = 0.0
                if (l == 4 or check_domain) and (not is_aud) and nx >= bay_x0 and ny >= bay_y0:
                    if not (touches_u100 and nx <= u100_x1 and ny <= u100_y1):
                        if l == 4:
                            continue  # HARD digital barrier on In6.Cu inside Quiet SE Audiophile Bay!
                        dom_pen = 35.0
                if l == 4 and in6_mask[ny * nx_lim + nx]:
                    continue  # HARD-BLOCK In6.Cu signal tracks inside all 10 compact power islands (0 slicing!)
                if (not touches_bga) and u1_hx0 <= nx <= u1_hx1 and u1_hy0 <= ny <= u1_hy1:
                    if (abs(nx - sx) + abs(ny - sy) > 24) and (abs(nx - tx) + abs(ny - ty) > 24):
                        dom_pen += 35.0  # keep non-BGA transit traffic outside U1's 3.5mm launchpad halo!

                ni = base_l + ny * nx_lim + nx
                if ni != goal_i:
                    if extra_blocked and ni in extra_blocked:
                        continue
                    st = spn[ni]
                    if st != 0 and st != net_id:
                        continue
                    lk = ln[ni]
                    if lk != 0 and lk != net_id:
                        continue
                    pen = pf_hist[ni] + dom_pen
                    d = dn[ni]
                    if d != 0 and d != net_id:
                        if not allow_sharing:
                            continue
                        pen += pres_fac * (1.0 + dc[ni])
                    elif d == net_id:
                        pen -= 0.15  # encourage same-net Steiner sharing
                    if st_step > 1:
                        mid_ok = True
                        for k_m in range(1, st_step):
                            mx_k, my_k = x + dx0 * k_m, y + dy0 * k_m
                            if l == 4 and in6_mask[my_k * nx_lim + mx_k]:
                                mid_ok = False
                                break
                            mi = base_l + my_k * nx_lim + mx_k
                            if spn[mi] not in (0, net_id) or ln[mi] not in (0, net_id):
                                mid_ok = False
                                break
                            dm = dn[mi]
                            if dm != 0 and dm != net_id:
                                if not allow_sharing:
                                    mid_ok = False
                                    break
                                pen += pres_fac * (1.0 + dc[mi])
                        if not mid_ok:
                            continue
                else:
                    pen = 0.0

                ng = cg + step_c * st_step + pen
                if ng < cg + 0.1:
                    ng = cg + 0.1
                if vstamp[ni] != stamp or ng + 1e-6 < gcost[ni]:
                    vstamp[ni] = stamp
                    gcost[ni] = ng
                    pidx[ni] = cur
                    h = abs(tx - nx) + abs(ty - ny) + (0.0 if l == tl else via_cost)
                    heappush(heap, (ng + wh * h, ng, ni))

            if (stride >= 2) or (((x + y) & 1) == 0) or (abs(x - sx) + abs(y - sy) <= 4) or (abs(x - tx) + abs(y - ty) <= 4):
                if (x != sx or y != sy) and (x != tx or y != ty):
                    vi_xy = y * nx_lim + x
                    sv = svn[vi_xy]
                    lv = lvn[vi_xy]
                    if (sv == 0 or sv == net_id) and (lv == 0 or lv == net_id):
                        # Fast hard check: through-hole via penetrates ALL routing layers -> check static & locked on all!
                        if any(
                            spn[kl * nxy_lim + vi_xy] not in (0, net_id) or ln[kl * nxy_lim + vi_xy] not in (0, net_id)
                            for kl in range(NL)
                        ):
                            continue
                        dv = dvn[vi_xy]
                        if allow_sharing or dv == 0 or dv == net_id:
                            # Exact check against static + locked ALWAYS (and against all routes when strict!)
                            if global_vcache is not None:
                                gv = global_vcache[vi_xy]
                                if gv == 1:
                                    cached = True
                                else:
                                    cached = via_ok_cache.get(vi_xy)
                                    if cached is None:
                                        if gv == 0:
                                            self.net_clr[-999] = global_vclr
                                            if pf_locked_via_fn(x * GRID, y * GRID, vdiam, vdrill, -999):
                                                global_vcache[vi_xy] = 1
                                                cached = True
                                            else:
                                                global_vcache[vi_xy] = 2
                                                cached = pf_locked_via_fn(x * GRID, y * GRID, vdiam, vdrill, net_id)
                                        else:
                                            cached = pf_locked_via_fn(x * GRID, y * GRID, vdiam, vdrill, net_id)
                                        via_ok_cache[vi_xy] = cached
                            else:
                                cached = via_ok_cache.get(vi_xy)
                                if cached is None:
                                    cached = self.exact_via_ok(x * GRID, y * GRID, vdiam, vdrill, net_id, locked_only=allow_sharing)
                                    via_ok_cache[vi_xy] = cached
                            if not cached:
                                continue
                            v_pen = via_cost + pf_via_hist[vi_xy]
                            if dv != 0 and dv != net_id:
                                v_pen += pres_fac * 3.0 * (1.0 + dvc[vi_xy])
                            # Penalize piercing any unlocked PathFinder track on ANY of the 4 layers
                            for k_l in range(NL):
                                dk = dn[k_l * nxy_lim + vi_xy]
                                if dk != 0 and dk != net_id:
                                    v_pen += pres_fac * 2.5 * (1.0 + dc[k_l * nxy_lim + vi_xy])
                            for nl in range(NL):
                                if nl == l or not (allowed_mask & (1 << nl)):
                                    continue
                                if nl == 4 and (is_in6_pwr or in6_mask[vi_xy] or ((not is_aud) and x >= bay_x0 and y >= bay_y0 and not (touches_u100 and x <= u100_x1 and y <= u100_y1))):
                                    continue
                                ni = nl * nxy_lim + vi_xy
                                d_nl = dn[ni]
                                if not allow_sharing and d_nl != 0 and d_nl != net_id:
                                    continue
                                ng = cg + v_pen + pf_hist[ni]
                                if vstamp[ni] != stamp or ng + 1e-6 < gcost[ni]:
                                    vstamp[ni] = stamp
                                    gcost[ni] = ng
                                    pidx[ni] = cur
                                    h = abs(tx - x) + abs(ty - y) + (0.0 if nl == tl else via_cost)
                                    heappush(heap, (ng + wh * h, ng, ni))
        return None

    def _rebuild_uf_for_net(self, nid: int) -> None:
        """Rebuild exact connectivity graph for a single net from its pads, plane vias, and committed tracks."""
        pads = self.pads_by_net.get(nid, [])
        self.uf_parent[nid] = {p.idx: p.idx for p in pads}
        nname = self.net_id_to_name.get(nid, "")
        has_plane = (nname == "GND") or (nname in IN6_ISLANDS) or (nname == MCU_VCORE_NET)
        in6_rect = IN6_ISLANDS.get(nname)
        if has_plane:
            self.uf_parent[nid][-1] = -1

        # Collect net's segments & vias
        net_segs = [self.segs[s] for s in self.segs_by_net.get(nid, ()) if s in self.segs]
        net_vias = [self.vias[v] for v in self.vias_by_net.get(nid, ()) if v in self.vias]

        # Build connectivity over vertices: pads (0..N-1), vias (100000+vid), seg endpoints
        # Simple geometric adjacency: union pads touching same seg/via, and union segs/vias touching each other
        node_uf: dict[int, int] = {}

        def nf(a: int) -> int:
            node_uf.setdefault(a, a)
            r = a
            while node_uf[r] != r:
                r = node_uf[r]
            while node_uf[a] != r:
                nxt = node_uf[a]
                node_uf[a] = r
                a = nxt
            return r

        def nu(a: int, b: int) -> None:
            ra, rb = nf(a), nf(b)
            if ra != rb:
                node_uf[rb] = ra

        PLANE_NODE = -1
        for p in pads:
            if has_plane and p.is_tht:
                if nname == "GND" or (in6_rect and in6_rect[0] + 0.4 <= p.x <= in6_rect[2] - 0.4 and in6_rect[1] + 0.4 <= p.y <= in6_rect[3] - 0.4):
                    nu(p.idx, PLANE_NODE)

        for vo in net_vias:
            vn = 200000 + vo.vid
            if has_plane:
                if nname == "GND":
                    nu(vn, PLANE_NODE)
                elif in6_rect and in6_rect[0] + 0.4 <= vo.x <= in6_rect[2] - 0.4 and in6_rect[1] + 0.4 <= vo.y <= in6_rect[3] - 0.4:
                    nu(vn, PLANE_NODE)
                elif nname == MCU_VCORE_NET and MCU_VCORE_RECT[0] <= vo.x <= MCU_VCORE_RECT[2] and MCU_VCORE_RECT[1] <= vo.y <= MCU_VCORE_RECT[3]:
                    nu(vn, PLANE_NODE)
            for p in pads:
                if dist_pt_pad_copper(vo.x, vo.y, p) <= vo.diam * 0.5 + 0.02:
                    nu(vn, p.idx)

        for so in net_segs:
            sn = 400000 + so.sid
            lbit = 1 << so.layer
            if nname == MCU_VCORE_NET and so.layer == 3:
                for px, py in ((so.x0, so.y0), (so.x1, so.y1)):
                    if MCU_VCORE_RECT[0] <= px <= MCU_VCORE_RECT[2] and MCU_VCORE_RECT[1] <= py <= MCU_VCORE_RECT[3]:
                        nu(sn, PLANE_NODE)
            for p in pads:
                if (p.layer_mask & lbit) and dist_seg_pad_copper(so.x0, so.y0, so.x1, so.y1, p) <= so.width * 0.5 + 0.02:
                    nu(sn, p.idx)
            for vo in net_vias:
                if dist_pt_seg(vo.x, vo.y, so.x0, so.y0, so.x1, so.y1) <= (vo.diam + so.width) * 0.5 + 0.02:
                    nu(sn, 200000 + vo.vid)

        for i in range(len(net_segs)):
            sa = net_segs[i]
            for j in range(i + 1, len(net_segs)):
                sb = net_segs[j]
                if sa.layer == sb.layer and dist_seg_seg(sa.x0, sa.y0, sa.x1, sa.y1, sb.x0, sb.y0, sb.x1, sb.y1) <= (sa.width + sb.width) * 0.5 + 0.01:
                    nu(400000 + sa.sid, 400000 + sb.sid)

        # Project back to pad + plane UF
        by_root: dict[int, list[int]] = defaultdict(list)
        for p in pads:
            by_root[nf(p.idx)].append(p.idx)
        if has_plane:
            by_root[nf(PLANE_NODE)].append(PLANE_NODE)
        for grp in by_root.values():
            for x in grp[1:]:
                self._uf_union(nid, grp[0], x)

    # ------------------------------------------------------------------
    # Stage 5: Emit to KiCad, Fill Zones, Restore Stackup, DRC & Self-Repair
    # ------------------------------------------------------------------

    def emit_and_fill(self, pcb_path: pathlib.Path) -> None:
        """Write all routed segments & vias onto a fresh board instance (zero SWIG Remove leaks!), fill zones, restore stackup."""
        if self.base_pcb_bytes is not None:
            pcb_path.write_bytes(self.base_pcb_bytes)
        fresh = pcbnew.LoadBoard(str(pcb_path))
        net_map = {ni.GetNetname(): ni for ni in fresh.GetNetInfo().NetsByName().values() if ni.GetNetname()}

        # Only add vias created by router (fixed pre-placed vias from build_pcb.py are already on fresh!)
        # Wait: if Stage 5 pruned a pre-placed fixed via (via_dangling), remove only missing pre-placed vias cleanly by text?
        # Even simpler: keep set of surviving fixed via coords so we only keep surviving vias!
        surviving_fixed = {(round(vo.x, 3), round(vo.y, 3)) for vo in self.vias.values() if vo.fixed and vo.route_id == -1}
        for trk in list(fresh.GetTracks()):
            if trk.Type() == pcbnew.PCB_VIA_T:
                xy = (round(trk.GetPosition().x / 1e6, 3), round(trk.GetPosition().y / 1e6, 3))
                if xy not in surviving_fixed:
                    fresh.Delete(trk)

        for vo in self.vias.values():
            if vo.fixed and vo.route_id == -1:
                continue  # already present on fresh base board
            nname = self.net_id_to_name.get(vo.net_id)
            ni = net_map.get(nname) if nname else None
            if ni is None:
                continue
            v = pcbnew.PCB_VIA(fresh)
            v.SetPosition(pcbnew.VECTOR2I(mm(vo.x), mm(vo.y)))
            v.SetWidth(mm(vo.diam))
            v.SetDrill(mm(vo.drill))
            v.SetViaType(pcbnew.VIATYPE_THROUGH)
            v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            v.SetNet(ni)
            fresh.Add(v)

        for so in self.segs.values():
            nname = self.net_id_to_name.get(so.net_id)
            ni = net_map.get(nname) if nname else None
            if ni is None:
                continue
            t = pcbnew.PCB_TRACK(fresh)
            t.SetLayer(LAYERS[so.layer])
            t.SetStart(pcbnew.VECTOR2I(mm(so.x0), mm(so.y0)))
            t.SetEnd(pcbnew.VECTOR2I(mm(so.x1), mm(so.y1)))
            t.SetWidth(mm(so.width))
            t.SetNet(ni)
            fresh.Add(t)

        for fp in fresh.GetFootprints():
            if fp.GetReference().startswith("MH"):
                fp.SetBoardOnly(True)
                fp.SetExcludedFromBOM(True)
                fp.SetExcludedFromPosFiles(True)

        # Set In6.Cu to LT_MIXED (power islands + approved residual stripline over solid In5.Cu GND)
        fresh.SetLayerType(pcbnew.In6_Cu, pcbnew.LT_MIXED)

        inner_plane_layers = {pcbnew.In1_Cu, pcbnew.In3_Cu, pcbnew.In5_Cu, pcbnew.In6_Cu}
        for z in fresh.Zones():
            if not z.GetIsRuleArea():
                z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
                if z.GetLayer() in inner_plane_layers:
                    z.SetLocalClearance(mm(0.12))
                    z.SetMinThickness(mm(0.09))
                    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
                elif z.GetLayer() == pcbnew.F_Cu:
                    z.SetMinThickness(mm(0.20))

        filler = pcbnew.ZONE_FILLER(fresh)
        filler.Fill(fresh.Zones())
        pcbnew.SaveBoard(str(pcb_path), fresh)
        patch_stackup(pcb_path)

    def _rebuild_locked_masks(self) -> None:
        """Build fast locked-only obstacle grids for Stage 5 rip-up discovery."""
        ln = array.array("i", [0] * (NL * NXY))
        lvn = array.array("i", [0] * NXY)
        for so in self.segs.values():
            if not so.fixed:
                continue
            clr = self.net_clr.get(so.net_id, MIN_SPACE)
            rad = so.width * 0.5 + clr + 0.052
            ix0 = max(0, int(math.floor((min(so.x0, so.x1) - rad) / GRID)))
            ix1 = min(NX - 1, int(math.ceil((max(so.x0, so.x1) + rad) / GRID)))
            iy0 = max(0, int(math.floor((min(so.y0, so.y1) - rad) / GRID)))
            iy1 = min(NY - 1, int(math.ceil((max(so.y0, so.y1) + rad) / GRID)))
            base = so.layer * NXY
            nid = so.net_id
            for iy in range(iy0, iy1 + 1):
                py = iy * GRID
                row = base + iy * NX
                for ix in range(ix0, ix1 + 1):
                    if dist_pt_seg(ix * GRID, py, so.x0, so.y0, so.x1, so.y1) <= rad:
                        idx = row + ix
                        ln[idx] = nid if (ln[idx] == 0 or ln[idx] == nid) else -2
        for vo in self.vias.values():
            if not vo.fixed:
                continue
            vclr = max(MIN_SPACE, self.net_clr.get(vo.net_id, MIN_SPACE))
            in_bga_pofv = (vo.diam <= 0.26 and vclr <= MIN_SPACE and in_u1_bga_box(vo.x, vo.y))
            v_h2c = MIN_H2C_BGA if in_bga_pofv else MIN_H2C
            rad_t = max(vo.diam * 0.5 + vclr, vo.drill * 0.5 + v_h2c) + (0.036 if in_bga_pofv else 0.050)
            ix0 = max(0, int(math.floor((vo.x - rad_t) / GRID)))
            ix1 = min(NX - 1, int(math.ceil((vo.x + rad_t) / GRID)))
            iy0 = max(0, int(math.floor((vo.y - rad_t) / GRID)))
            iy1 = min(NY - 1, int(math.ceil((vo.y + rad_t) / GRID)))
            r2 = rad_t * rad_t
            nid = vo.net_id
            for iy in range(iy0, iy1 + 1):
                dy2 = (iy * GRID - vo.y) ** 2
                for ix in range(ix0, ix1 + 1):
                    if (ix * GRID - vo.x) ** 2 + dy2 <= r2:
                        for l in range(NL):
                            idx = l * NXY + iy * NX + ix
                            ln[idx] = nid if (ln[idx] == 0 or ln[idx] == nid) else -2
            rad_v = max(vo.diam * 0.5 + 0.175 + vclr, vo.drill * 0.5 + 0.10 + MIN_H2H)
            vx0 = max(0, int(math.floor((vo.x - rad_v) / GRID)))
            vx1 = min(NX - 1, int(math.ceil((vo.x + rad_v) / GRID)))
            vy0 = max(0, int(math.floor((vo.y - rad_v) / GRID)))
            vy1 = min(NY - 1, int(math.ceil((vo.y + rad_v) / GRID)))
            rv2 = rad_v * rad_v
            for iy in range(vy0, vy1 + 1):
                dy2 = (iy * GRID - vo.y) ** 2
                row = iy * NX
                for ix in range(vx0, vx1 + 1):
                    if (ix * GRID - vo.x) ** 2 + dy2 <= rv2:
                        idx = row + ix
                        lvn[idx] = nid if (lvn[idx] == 0 or lvn[idx] == nid) else -2
        self._locked_net = ln
        self._locked_via_net = lvn

    def _decompose_unlocked_routes(self, max_chain: int = 5) -> None:
        """Split long unlocked routes into small contiguous branches (<=5 segs) + individual vias
        so atomic local shoves only displace 3-5 mm of a blocking net instead of an entire 50 mm route!"""
        unlocked_rids = [rid for rid, (_, sids, vids, lk) in self.routes.items() if not lk and (len(sids) > max_chain or (sids and vids))]
        if not unlocked_rids:
            return
        for rid in unlocked_rids:
            nid, sids, vids, _ = self.routes.pop(rid)
            # Chunk segments into small groups of <= max_chain
            for i in range(0, len(sids), max_chain):
                chunk = [s for s in sids[i:i + max_chain] if s in self.segs]
                if not chunk:
                    continue
                nrid = self.next_rid
                self.next_rid += 1
                for s in chunk:
                    self.segs[s].route_id = nrid
                self.routes[nrid] = (nid, chunk, [], False)
            # Put each unlocked via in its own tiny route so shoving 1 via doesn't rip 20 segments!
            for v in vids:
                if v not in self.vias:
                    continue
                nrid = self.next_rid
                self.next_rid += 1
                self.vias[v].route_id = nrid
                self.routes[nrid] = (nid, [], [v], False)

    def _snapshot_routing_state(self) -> tuple:
        segs = [(so.layer, so.x0, so.y0, so.x1, so.y1, so.width, so.net_id, so.fixed, so.route_id) for so in self.segs.values()]
        vias = [(vo.x, vo.y, vo.diam, vo.drill, vo.net_id, vo.fixed, vo.route_id) for vo in self.vias.values() if not (vo.fixed and vo.route_id == -1)]
        return (segs, vias, self.next_rid)

    def _restore_routing_state(self, snap: tuple) -> None:
        segs_snap, vias_snap, saved_next_rid = snap
        for sid in list(self.segs.keys()):
            self._unregister_seg(sid)
        for vid in list(self.vias.keys()):
            vo = self.vias[vid]
            if not (vo.fixed and vo.route_id == -1):
                self._unregister_via(vid)
        self.routes.clear()
        r_segs: dict[int, list[int]] = defaultdict(list)
        r_vias: dict[int, list[int]] = defaultdict(list)
        r_meta: dict[int, tuple[int, bool]] = {}
        for s in segs_snap:
            sid = self._register_seg(s[0], s[1], s[2], s[3], s[4], s[5], s[6], fixed=s[7], route_id=s[8])
            if s[8] > 0:
                r_segs[s[8]].append(sid)
                r_meta[s[8]] = (s[6], s[7])
        for v in vias_snap:
            vid = self._register_via(v[0], v[1], v[2], v[3], v[4], fixed=v[5], route_id=v[6])
            if v[6] > 0:
                r_vias[v[6]].append(vid)
                r_meta[v[6]] = (v[4], v[5])
        for rid, (nid, locked) in r_meta.items():
            self.routes[rid] = (nid, r_segs[rid], r_vias[rid], locked)
        self.next_rid = saved_next_rid

    def stage5_truepf_polish(self, pcb_path: pathlib.Path, drc_path: pathlib.Path,
                             initial_drc: dict, pf_polish) -> None:
        """True in-memory McMurchie-Ebeling Negotiated PathFinder over residual unconnected + neighbor nets."""
        import os
        t0 = time.time()
        pf5_hist, pf5_via_hist = self._stage5_pf_hist

        def _parse_lyr(desc: str) -> int:
            for lname, lidx in (("F.Cu", 0), ("In2.Cu", 1), ("In4.Cu", 2), ("B.Cu", 3), ("In6.Cu", 4)):
                if f"on {lname}" in desc:
                    return lidx
            return -1

        def _is_crit_nid(nid: int) -> bool:
            nm = self.net_id_to_name.get(nid, "")
            if is_epd_hv_net(nm):
                return False
            return (
                self.net_is_analog_audio.get(nid, False)
                or is_usb_diff_net(nm)
                or is_csi2_diff_net(nm)
                or ("XTAL" in net_base(nm))
                or (net_base(nm) in ("DAC_MCLK", "DAC_I2S_BCK", "DAC_I2S_LRCK", "DAC_I2S_DATA"))
            )

        # 1. Stage 0 pad rescues & build initial active_edges from KiCad DRC unconnected_items
        active_edges: list[dict] = []
        edge_rids: list[int] = []
        active_disabled: set[int] = set()
        rid_to_ei: dict[int, int] = {}
        absorbed_nids: set[int] = set()

        seen_pk: set[tuple[int, int, int, int, int, int, int]] = set()
        for u in initial_drc.get("unconnected_items", []):
            items = u.get("items", [])
            if len(items) < 2:
                continue
            p0, p1 = items[0].get("pos", {}), items[1].get("pos", {})
            if "x" not in p0 or "x" not in p1:
                continue
            x0, y0 = float(p0["x"]), float(p0["y"])
            x1, y1 = float(p1["x"]), float(p1["y"])
            l0 = _parse_lyr(items[0].get("description", ""))
            l1 = _parse_lyr(items[1].get("description", ""))
            nid = 0
            for item in items:
                m = re.search(r"\[([^\]]+)\]", item.get("description", ""))
                if m:
                    cn = m.group(1)
                    nid = self.net_name_to_id.get(cn, 0) or self.net_name_to_id.get(
                        cn.replace("I{slash}V LPF", "I/V LPF").replace("Wi-Fi 6 {slash} BLE Radio", "Wi-Fi 6 / BLE Radio"), 0
                    )
                    if nid > 0:
                        break
            if nid <= 0:
                pa0 = self._find_nearest_pad(x0, y0)
                if pa0 is not None and pa0.net_id > 0:
                    nid = pa0.net_id
            if nid <= 0:
                continue
            pk = (nid, int(round(x0 * 2)), int(round(y0 * 2)), l0, int(round(x1 * 2)), int(round(y1 * 2)), l1)
            if pk in seen_pk:
                continue
            seen_pk.add(pk)

            nname = self.net_id_to_name.get(nid, "")
            pa = self._find_nearest_pad(x0, y0, net_id=nid)
            pb = self._find_nearest_pad(x1, y1, net_id=nid)

            if nname == "GND":
                rescued = False
                for pp in (pa, pb):
                    if pp is not None and not pp.is_tht:
                        if self._drop_local_plane_via(pp, nid, inside_rect=None):
                            rescued = True
                        else:
                            lyr_g = 0 if (pp.layer_mask & 1) else 3
                            for rg in (0.25, 0.50, 0.75, 1.00, 1.25, 1.50):
                                g_hit = False
                                for dx_g, dy_g in ((1, 0), (-1, 0), (0, 1), (0, -1), (0.707, 0.707), (-0.707, 0.707), (0.707, -0.707), (-0.707, -0.707)):
                                    vx_g = round((pp.x + rg * dx_g) / GRID) * GRID
                                    vy_g = round((pp.y + rg * dy_g) / GRID) * GRID
                                    if self.exact_via_ok(vx_g, vy_g, 0.25, 0.15, nid, allow_in_pad=False) and self.exact_seg_ok(lyr_g, pp.x, pp.y, vx_g, vy_g, 0.12, nid):
                                        self.commit_route(nid, [(lyr_g, pp.x, pp.y, vx_g, vy_g, 0.12)], [(vx_g, vy_g, 0.25, 0.15)], locked=False)
                                        rescued = True
                                        g_hit = True
                                        break
                                if g_hit:
                                    break
                if rescued:
                    continue
            if nname in IN6_ISLANDS:
                ix0, iy0, ix1, iy1 = IN6_ISLANDS[nname]
                srect = (ix0 + 0.50, iy0 + 0.50, ix1 - 0.50, iy1 - 0.50)
                vb = len(self.vias)
                for pp in (pa, pb):
                    if pp is not None and not pp.is_tht and srect[0] <= pp.x <= srect[2] and srect[1] <= pp.y <= srect[3]:
                        self._drop_local_plane_via(pp, nid, inside_rect=srect)
                if len(self.vias) > vb:
                    continue

            # Trapped SMD / U1 POFV rescue
            for pp in (pa, pb):
                if pp is not None and not pp.is_tht and nname not in IN6_ISLANDS and nname != "GND":
                    if pp.ref == "U1":
                        if pp.idx not in self.pad_escape:
                            ux, uy = pp.fp_x, pp.fp_y
                            self._bga_lattice_escape(
                                pp, int(round((pp.x - ux) / 0.65)) + 8, int(round((pp.y - uy) / 0.65)) + 8,
                                ux, uy, 0.65,
                                ux - 8 * 0.65 - 0.85, ux + 8 * 0.65 + 0.85,
                                uy - 8 * 0.65 - 0.85, uy + 8 * 0.65 + 0.85,
                                w=0.090, try_layers=(1, 2, 3), reuse_existing_via=True,
                            )
                    elif not any(math.hypot(vo.x - pp.x, vo.y - pp.y) < 0.08 for vo in self.vias.values() if vo.net_id == nid):
                        force_pofv = pp.ref in ("U300", "J300", "J304", "U203", "U207", "U201", "U314", "U429", "U437")
                        t_chk = self._pad_entry_terminal(pp, nid, 0.095, (0, 1, 2, 3))
                        is_sealed = False
                        if t_chk is not None:
                            tl_c, gx_c, gy_c, _ = t_chk
                            if not any(
                                self.static_pad_net[tl_c * NXY + (gy_c + dy_c) * NX + (gx_c + dx_c)] in (0, nid)
                                for dx_c, dy_c in ((1, 0), (-1, 0), (0, 1), (0, -1))
                                if 0 <= gx_c + dx_c < NX and 0 <= gy_c + dy_c < NY
                            ):
                                is_sealed = True
                        if is_sealed or force_pofv:
                            pofv_cands: list[tuple[float, float]] = [(pp.x, pp.y)]
                            if (not pp.is_circle) and abs(pp.hx - pp.hy) > 0.05:
                                ax, ay = (pp.cos_a, -pp.sin_a) if pp.hx > pp.hy else (pp.sin_a, pp.cos_a)
                                for ds in (0.20, -0.20, 0.30, -0.30):
                                    pofv_cands.append((pp.x + ax * ds, pp.y + ay * ds))
                            for ox, oy in ((0.20, 0.0), (-0.20, 0.0), (0.0, 0.20), (0.0, -0.20), (0.30, 0.0), (-0.30, 0.0), (0.0, 0.30), (0.0, -0.30)):
                                pofv_cands.append((pp.x + ox, pp.y + oy))
                            lyr_pp = 0 if (pp.layer_mask & 1) else 3
                            for vx_p, vy_p in pofv_cands:
                                if not self.exact_via_ok(vx_p, vy_p, 0.25, 0.15, nid, allow_in_pad=True):
                                    continue
                                shifted = math.hypot(vx_p - pp.x, vy_p - pp.y) > 1e-4
                                if shifted and not self.exact_seg_ok(lyr_pp, pp.x, pp.y, vx_p, vy_p, 0.095, nid):
                                    continue
                                segs_p = [(lyr_pp, pp.x, pp.y, vx_p, vy_p, 0.095)] if shifted else []
                                self.commit_route(nid, segs_p, [(vx_p, vy_p, 0.25, 0.15)], locked=False)
                                break

            d_gap = math.hypot(x1 - x0, y1 - y0)
            if l0 == l1 and l0 >= 0 and 0.02 < d_gap < 0.80:
                w_sh = min(self.net_width.get(nid, 0.12), 0.12)
                if self.exact_seg_ok(l0, x0, y0, x1, y1, w_sh, nid):
                    self.commit_route(nid, [(l0, x0, y0, x1, y1, w_sh)], [], locked=False)
                    continue
            if l0 != l1 and l0 >= 0 and l1 >= 0 and d_gap < 0.45:
                w_sh = min(self.net_width.get(nid, 0.12), 0.10)
                mx_h, my_h = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
                healed = False
                for ox_h, oy_h in (
                    (0.0, 0.0), (0.125, 0.0), (-0.125, 0.0), (0.0, 0.125), (0.0, -0.125),
                    (0.25, 0.0), (-0.25, 0.0), (0.0, 0.25), (0.0, -0.25),
                    (0.375, 0.0), (-0.375, 0.0), (0.0, 0.375), (0.0, -0.375),
                    (0.25, 0.25), (-0.25, 0.25), (0.25, -0.25), (-0.25, -0.25),
                ):
                    vx_h, vy_h = mx_h + ox_h, my_h + oy_h
                    if not self.exact_via_ok(vx_h, vy_h, 0.25, 0.15, nid, allow_in_pad=(ox_h == 0.0 and oy_h == 0.0)):
                        continue
                    segs_h = []
                    ok_h = True
                    for ly_h, ax_h, ay_h in ((l0, x0, y0), (l1, x1, y1)):
                        if math.hypot(vx_h - ax_h, vy_h - ay_h) > 1e-4:
                            if not self.exact_seg_ok(ly_h, ax_h, ay_h, vx_h, vy_h, w_sh, nid):
                                ok_h = False
                                break
                            segs_h.append((ly_h, ax_h, ay_h, vx_h, vy_h, w_sh))
                    if ok_h:
                        self.commit_route(nid, segs_h, [(vx_h, vy_h, 0.25, 0.15)], locked=False)
                        healed = True
                        break
                if healed:
                    continue

            if d_gap < 0.05:
                pads_z = self.pads_by_net.get(nid, [])
                if len(pads_z) >= 2 and nname == MCU_VCORE_NET:
                    self._rebuild_uf_for_net(nid)
                    cmps_z: dict[int, list[PadInfo]] = defaultdict(list)
                    for pz in pads_z:
                        cmps_z[self._uf_find(nid, pz.idx)].append(pz)
                    if len(cmps_z) >= 2:
                        cks_z = list(cmps_z.keys())
                        pa_z, pb_z = cmps_z[cks_z[0]][0], cmps_z[cks_z[1]][0]
                        x0, y0, x1, y1 = pa_z.x, pa_z.y, pb_z.x, pb_z.y
                        l0, l1 = -1, -1

            active_edges.append({
                "nid": nid, "x0": x0, "y0": y0, "l0": l0,
                "x1": x1, "y1": y1, "l1": l1,
                "orig_w": self.net_width.get(nid, 0.12),
            })
            edge_rids.append(-1)

        if not active_edges:
            return

        def absorb_net(rnid: int) -> None:
            if rnid in absorbed_nids or len(absorbed_nids) >= 60 or len(active_edges) >= 280:
                return
            nm = self.net_id_to_name.get(rnid, "")
            if nm == "GND" or nm in IN6_ISLANDS or nm == MCU_VCORE_NET or _is_crit_nid(rnid):
                return
            ps = self.pads_by_net.get(rnid, [])
            if not (2 <= len(ps) <= 16):
                return
            absorbed_nids.add(rnid)

            # Disable any seed active_edges for rnid and rip ALL unlocked routes of rnid
            for ei_old, ae in enumerate(active_edges):
                if ae["nid"] == rnid and ei_old not in active_disabled:
                    active_disabled.add(ei_old)
                    if edge_rids[ei_old] > 0:
                        rid_to_ei.pop(edge_rids[ei_old], None)
                        self.ripup_route(edge_rids[ei_old])
                        edge_rids[ei_old] = -1
            for br in [r for r, inf in self.routes.items() if inf[0] == rnid and not inf[3]]:
                rid_to_ei.pop(br, None)
                self.ripup_route(br)

            # Rebuild clean Prim MST over disconnected pad/locked-escape components of rnid
            self._rebuild_uf_for_net(rnid)
            cmps: dict[int, list[PadInfo]] = defaultdict(list)
            for p in ps:
                cmps[self._uf_find(rnid, p.idx)].append(p)
            if len(cmps) < 2:
                return
            reps: list[tuple[float, float]] = []
            for p_grp in cmps.values():
                # Prefer unlocked pad outside U1 if group already has locked U1 escape
                chosen = p_grp[0]
                reps.append((chosen.x, chosen.y))
            in_tree = [0]
            rem = list(range(1, len(reps)))
            orig_w = self.net_width.get(rnid, 0.12)
            while rem:
                best_d, best_u, best_v = 1e9, -1, -1
                for u_i in in_tree:
                    ux, uy = reps[u_i]
                    for v_i in rem:
                        vx, vy = reps[v_i]
                        d = math.hypot(ux - vx, uy - vy)
                        if d < best_d:
                            best_d, best_u, best_v = d, u_i, v_i
                ax, ay = reps[best_u]
                bx, by = reps[best_v]
                active_edges.append({
                    "nid": rnid, "x0": ax, "y0": ay, "l0": -1,
                    "x1": bx, "y1": by, "l1": -1, "orig_w": orig_w,
                })
                edge_rids.append(-1)
                in_tree.append(best_v)
                rem.remove(best_v)

        def check_locked_only_edge(nid: int, segs_chk: list, vias_chk: list) -> tuple[bool, list[tuple[int, float, float]]]:
            bad_pts: list[tuple[int, float, float]] = []
            for vx, vy, vd, vdr in vias_chk:
                if not self.exact_via_ok(vx, vy, vd, vdr, nid, locked_only=True):
                    for kl in range(NL):
                        bad_pts.append((kl, vx, vy))
                    return False, bad_pts
            for l, sx0, sy0, sx1, sy1, sw in segs_chk:
                if math.hypot(sx1 - sx0, sy1 - sy0) <= 1e-4:
                    continue
                ok_s, _, cx, cy = self.exact_seg_ok(l, sx0, sy0, sx1, sy1, sw, nid, return_blocker=True, locked_only=True)
                if not ok_s:
                    bad_pts.append((l, cx, cy))
                    return False, bad_pts
            return True, bad_pts

        def route_truepf_edge(ei: int, pres_fac: float, allow_sh: bool, stride: int, enf_dom: bool, w_cap: float, max_exp: int = 95_000) -> bool:
            ae = active_edges[ei]
            nid = ae["nid"]
            w_try = min(ae["orig_w"], w_cap)
            x0, y0, l0, x1, y1, l1 = ae["x0"], ae["y0"], ae["l0"], ae["x1"], ae["y1"], ae["l1"]

            dyn_use = self._locked_net if allow_sh else None
            raw_a, term_a = self._collect_component_terminals(
                nid, x0, y0, w_try, use_plane=False, seed_layer=l0, dyn_arr=dyn_use, locked_only_check=allow_sh
            )
            raw_b, term_b = self._collect_component_terminals(
                nid, x1, y1, w_try, use_plane=False, seed_layer=l1, dyn_arr=dyn_use, locked_only_check=allow_sh
            )
            if set(term_a.keys()) & set(term_b.keys()):
                term_a, term_b = {}, {}
                l_a_set = (l0,) if l0 >= 0 else range(NL)
                l_b_set = (l1,) if l1 >= 0 else range(NL)
                if l0 >= 0 and l0 == l1:
                    l_b_set = tuple(l for l in range(NL) if l != l0)
                for sx_s, sy_s, l_set, tmap in ((x0, y0, l_a_set, term_a), (x1, y1, l_b_set, term_b)):
                    gx0, gy0 = int(round(sx_s / GRID)), int(round(sy_s / GRID))
                    for l in l_set:
                        for ox in range(-2, 3):
                            for oy in range(-2, 3):
                                gx, gy = gx0 + ox, gy0 + oy
                                if 2 <= gx < NX - 2 and 2 <= gy < NY - 2:
                                    idx = l * NXY + gy * NX + gx
                                    if idx not in term_a and self.static_pad_net[idx] in (0, nid):
                                        tx, ty = gx * GRID, gy * GRID
                                        tmap[idx] = (l, sx_s, sy_s, tx, ty, min(w_try, 0.10)) if math.hypot(tx - sx_s, ty - sy_s) > 1e-4 else None

            hint_x, hint_y = x1, y1
            if len(term_a) > len(term_b):
                term_a, term_b = term_b, term_a
                hint_x, hint_y = x0, y0
            t_hint = (int(round(hint_x / GRID)), int(round(hint_y / GRID)))

            if not allow_sh:
                src_cells = [c for c in term_a if term_a[c] is None or self.exact_seg_ok(*term_a[c], nid)]
                dst_set = {c for c in term_b if term_b[c] is None or self.exact_seg_ok(*term_b[c], nid)}
            else:
                src_cells = list(term_a.keys())
                dst_set = set(term_b.keys())
            if not src_cells or not dst_set:
                return False

            ex_blk: set[int] = set()
            ly_try = (0, 1, 2, 3) if self.net_id_to_name.get(nid, "") in IN6_ISLANDS else (0, 1, 2, 3, 4)
            for _att in range(8):
                path = pf_polish.solve_multi(
                    nid, src_cells, dst_set, ly_try,
                    pres_fac if allow_sh else 0.0, allow_sh, stride, enf_dom, max_exp,
                    0.25, 0.15, False, target_hint=t_hint, extra_blocked=(ex_blk if ex_blk else None),
                )
                if path is None or len(path) < 2:
                    break
                s_idx = path[0][0] * NXY + path[0][2] * NX + path[0][1]
                e_idx = path[-1][0] * NXY + path[-1][2] * NX + path[-1][1]
                st_a = [term_a[s_idx]] if term_a.get(s_idx) is not None else []
                st_b = [term_b[e_idx]] if term_b.get(e_idx) is not None else []
                segs, vias = self._compress_path(path, w_try, 0.25, 0.15)
                all_segs = st_a + segs + st_b
                if not all_segs and not vias:
                    break
                if allow_sh:
                    ok_sl, bad_pts = check_locked_only_edge(nid, all_segs, vias)
                else:
                    ok_sl = (
                        all(self.exact_via_ok(vx, vy, vd, vdr, nid, allow_in_pad=False) for vx, vy, vd, vdr in vias)
                        and all(math.hypot(sx1 - sx0, sy1 - sy0) <= 1e-4 or self.exact_seg_ok(l, sx0, sy0, sx1, sy1, sw, nid)
                                for l, sx0, sy0, sx1, sy1, sw in all_segs)
                    )
                    bad_pts = []
                    if not ok_sl:
                        for vx, vy, vd, vdr in vias:
                            if not self.exact_via_ok(vx, vy, vd, vdr, nid, allow_in_pad=False):
                                for kl in range(NL):
                                    bad_pts.append((kl, vx, vy))
                                break
                        if not bad_pts:
                            for l, sx0, sy0, sx1, sy1, sw in all_segs:
                                if math.hypot(sx1 - sx0, sy1 - sy0) > 1e-4:
                                    o2, _, cx, cy = self.exact_seg_ok(l, sx0, sy0, sx1, sy1, sw, nid, return_blocker=True)
                                    if not o2:
                                        bad_pts.append((l, cx, cy))
                                        break
                if ok_sl:
                    rid = self.commit_route(nid, all_segs, vias, locked=False)
                    edge_rids[ei] = rid
                    rid_to_ei[rid] = ei
                    return True
                rad = 4 if self.net_clr.get(nid, 0.0) > 0.25 else 2
                for l_h, cx, cy in bad_pts:
                    gx, gy = int(round(cx / GRID)), int(round(cy / GRID))
                    for ox in range(-rad, rad + 1):
                        for oy in range(-rad, rad + 1):
                            if 0 <= gx + ox < NX and 0 <= gy + oy < NY:
                                ex_blk.add(l_h * NXY + (gy + oy) * NX + (gx + ox))
            return False

        def scan_active_conflicts(do_absorb: bool = False) -> tuple[set[int], list[tuple[int, float, float]], list[tuple[float, float]]]:
            conf_eis: set[int] = set()
            seg_cpts: list[tuple[int, float, float]] = []
            via_cpts: list[tuple[float, float]] = []
            to_absorb: set[int] = set()
            for ei in range(len(active_edges)):
                if ei in active_disabled:
                    continue
                rid = edge_rids[ei]
                if rid <= 0 or rid not in self.routes:
                    continue
                nid, sids, vids, _ = self.routes[rid]
                for vid in vids:
                    vo = self.vias.get(vid)
                    if vo is None:
                        continue
                    vx, vy, r_cu, r_dr = vo.x, vo.y, vo.diam * 0.5, vo.drill * 0.5
                    bx0, bx1 = int(math.floor(vx - 0.8)), int(math.floor(vx + 0.8))
                    by0, by1 = int(math.floor(vy - 0.8)), int(math.floor(vy + 0.8))
                    for bx in range(bx0, bx1 + 1):
                        for by in range(by0, by1 + 1):
                            for vid2 in self.via_buckets.get((bx, by), ()):
                                vo2 = self.vias.get(vid2)
                                if vo2 is None or vo2.fixed or vo2.route_id == rid:
                                    continue
                                if vo2.route_id in rid_to_ei and vid2 <= vid:
                                    continue
                                dc_v = math.hypot(vx - vo2.x, vy - vo2.y)
                                if vo2.net_id == nid:
                                    hit = dc_v < vo2.drill * 0.5 + r_dr + MIN_H2H
                                else:
                                    clr = self._clr_between(nid, vo2.net_id)
                                    hit = (dc_v < vo2.diam * 0.5 + r_cu + clr
                                           or dc_v < vo2.drill * 0.5 + r_dr + MIN_H2H
                                           or dc_v < max(vo2.drill * 0.5 + r_cu, vo2.diam * 0.5 + r_dr) + MIN_H2C)
                                if hit:
                                    conf_eis.add(ei)
                                    ei2 = rid_to_ei.get(vo2.route_id)
                                    if ei2 is not None:
                                        conf_eis.add(ei2)
                                    elif do_absorb:
                                        to_absorb.add(vo2.net_id)
                                    via_cpts.append((0.5 * (vx + vo2.x), 0.5 * (vy + vo2.y)))
                            for l in range(NL):
                                for sid2 in self.seg_buckets[l].get((bx, by), ()):
                                    so2 = self.segs.get(sid2)
                                    if so2 is None or so2.fixed or so2.net_id == nid or so2.route_id == rid:
                                        continue
                                    clr = self._clr_between(nid, so2.net_id)
                                    if dist_pt_seg(vx, vy, so2.x0, so2.y0, so2.x1, so2.y1) < max(r_cu + so2.width * 0.5 + clr, r_dr + so2.width * 0.5 + MIN_H2C):
                                        conf_eis.add(ei)
                                        ei2 = rid_to_ei.get(so2.route_id)
                                        if ei2 is not None:
                                            conf_eis.add(ei2)
                                        elif do_absorb:
                                            to_absorb.add(so2.net_id)
                                        via_cpts.append((vx, vy))
                                        seg_cpts.append((l, vx, vy))
                for sid in sids:
                    so = self.segs.get(sid)
                    if so is None:
                        continue
                    l, x0, y0, x1, y1, hw = so.layer, so.x0, so.y0, so.x1, so.y1, so.width * 0.5
                    bx0, bx1 = int(math.floor(min(x0, x1) - 0.65)), int(math.floor(max(x0, x1) + 0.65))
                    by0, by1 = int(math.floor(min(y0, y1) - 0.65)), int(math.floor(max(y0, y1) + 0.65))
                    bkt = self.seg_buckets[l]
                    for bx in range(bx0, bx1 + 1):
                        for by in range(by0, by1 + 1):
                            for sid2 in bkt.get((bx, by), ()):
                                so2 = self.segs.get(sid2)
                                if so2 is None or so2.fixed or so2.net_id == nid or so2.route_id == rid:
                                    continue
                                if so2.route_id in rid_to_ei and sid2 <= sid:
                                    continue
                                clr = self._clr_between(nid, so2.net_id)
                                if dist_seg_seg(x0, y0, x1, y1, so2.x0, so2.y0, so2.x1, so2.y1) < hw + so2.width * 0.5 + clr:
                                    conf_eis.add(ei)
                                    ei2 = rid_to_ei.get(so2.route_id)
                                    if ei2 is not None:
                                        conf_eis.add(ei2)
                                    elif do_absorb:
                                        to_absorb.add(so2.net_id)
                                    seg_cpts.append((l, 0.25 * (x0 + x1 + so2.x0 + so2.x1), 0.25 * (y0 + y1 + so2.y0 + so2.y1)))
            for rnid in to_absorb:
                absorb_net(rnid)
            return conf_eis, seg_cpts, via_cpts

        import ctypes

        def _zero_pf_hist() -> None:
            ctypes.memset(pf5_hist.buffer_info()[0], 0, len(pf5_hist) * 4)
            ctypes.memset(pf5_via_hist.buffer_info()[0], 0, len(pf5_via_hist) * 4)

        def _prep_terms(ae: dict, w_try: float, allow_sh: bool):
            nid = ae["nid"]
            x0, y0, l0, x1, y1, l1 = ae["x0"], ae["y0"], ae["l0"], ae["x1"], ae["y1"], ae["l1"]
            dyn_use = self._locked_net if allow_sh else None
            _, term_a = self._collect_component_terminals(
                nid, x0, y0, w_try, use_plane=False, seed_layer=l0, dyn_arr=dyn_use, locked_only_check=allow_sh
            )
            _, term_b = self._collect_component_terminals(
                nid, x1, y1, w_try, use_plane=False, seed_layer=l1, dyn_arr=dyn_use, locked_only_check=allow_sh
            )
            if set(term_a.keys()) & set(term_b.keys()):
                term_a, term_b = {}, {}
                l_a_set = (l0,) if l0 >= 0 else range(NL)
                l_b_set = (l1,) if l1 >= 0 else range(NL)
                if l0 >= 0 and l0 == l1:
                    l_b_set = tuple(l for l in range(NL) if l != l0)
                for sx_s, sy_s, l_set, tmap in ((x0, y0, l_a_set, term_a), (x1, y1, l_b_set, term_b)):
                    gx0, gy0 = int(round(sx_s / GRID)), int(round(sy_s / GRID))
                    for l in l_set:
                        for ox in range(-2, 3):
                            for oy in range(-2, 3):
                                gx, gy = gx0 + ox, gy0 + oy
                                if 2 <= gx < NX - 2 and 2 <= gy < NY - 2:
                                    idx = l * NXY + gy * NX + gx
                                    if idx not in term_a and self.static_pad_net[idx] in (0, nid):
                                        tx, ty = gx * GRID, gy * GRID
                                        tmap[idx] = (l, sx_s, sy_s, tx, ty, min(w_try, 0.10)) if math.hypot(tx - sx_s, ty - sy_s) > 1e-4 else None
            hint_x, hint_y = x1, y1
            if len(term_a) > len(term_b):
                term_a, term_b = term_b, term_a
                hint_x, hint_y = x0, y0
            t_hint = (int(round(hint_x / GRID)), int(round(hint_y / GRID)))
            if not allow_sh:
                src_cells = [c for c in term_a if term_a[c] is None or self.exact_seg_ok(*term_a[c], nid)]
                dst_set = {c for c in term_b if term_b[c] is None or self.exact_seg_ok(*term_b[c], nid)}
            else:
                src_cells = list(term_a.keys())
                dst_set = set(term_b.keys())
            return term_a, term_b, src_cells, dst_set, t_hint

        def _route_edge_obj(ae: dict, pres_fac: float, allow_sh: bool, stride: int, enf_dom: bool, w_cap: float, max_exp: int = 120_000) -> int | None:
            nid = ae["nid"]
            w_try = min(ae["orig_w"], w_cap)
            term_a, term_b, src_cells, dst_set, t_hint = _prep_terms(ae, w_try, allow_sh)
            if not src_cells or not dst_set:
                return None
            ex_blk: set[int] = set()
            ly_try = (0, 1, 2, 3) if self.net_id_to_name.get(nid, "") in IN6_ISLANDS else (0, 1, 2, 3, 4)
            rad = 4 if self.net_clr.get(nid, 0.0) > 0.25 else 2
            for _att in range(6):
                path = pf_polish.solve_multi(
                    nid, src_cells, dst_set, ly_try,
                    pres_fac if allow_sh else 0.0, allow_sh, stride, enf_dom, max_exp,
                    0.25, 0.15, False, target_hint=t_hint, extra_blocked=(ex_blk if ex_blk else None),
                )
                if path is None or len(path) < 2:
                    break
                s_idx = path[0][0] * NXY + path[0][2] * NX + path[0][1]
                e_idx = path[-1][0] * NXY + path[-1][2] * NX + path[-1][1]
                st_a = [term_a[s_idx]] if term_a.get(s_idx) is not None else []
                st_b = [term_b[e_idx]] if term_b.get(e_idx) is not None else []
                segs, vias = self._compress_path(path, w_try, 0.25, 0.15)
                all_segs = st_a + segs + st_b
                if not all_segs and not vias:
                    break
                if allow_sh:
                    ok_sl, bad_pts = check_locked_only_edge(nid, all_segs, vias)
                else:
                    ok_sl = (
                        all(self.exact_via_ok(vx, vy, vd, vdr, nid, allow_in_pad=False) for vx, vy, vd, vdr in vias)
                        and all(math.hypot(sx1 - sx0, sy1 - sy0) <= 1e-4 or self.exact_seg_ok(l, sx0, sy0, sx1, sy1, sw, nid)
                                for l, sx0, sy0, sx1, sy1, sw in all_segs)
                    )
                    bad_pts = []
                    if not ok_sl:
                        for vx, vy, vd, vdr in vias:
                            if not self.exact_via_ok(vx, vy, vd, vdr, nid, allow_in_pad=False):
                                for kl in range(NL):
                                    bad_pts.append((kl, vx, vy))
                                break
                        if not bad_pts:
                            for l, sx0, sy0, sx1, sy1, sw in all_segs:
                                if math.hypot(sx1 - sx0, sy1 - sy0) > 1e-4:
                                    o2, _, cx, cy = self.exact_seg_ok(l, sx0, sy0, sx1, sy1, sw, nid, return_blocker=True)
                                    if not o2:
                                        bad_pts.append((l, cx, cy))
                                        break
                if ok_sl:
                    return self.commit_route(nid, all_segs, vias, locked=False)
                for l_h, cx, cy in bad_pts:
                    gx, gy = int(round(cx / GRID)), int(round(cy / GRID))
                    for ox in range(-rad, rad + 1):
                        for oy in range(-rad, rad + 1):
                            if 0 <= gx + ox < NX and 0 <= gy + oy < NY:
                                ex_blk.add(l_h * NXY + (gy + oy) * NX + (gx + ox))
            return None

        def _strict_route_obj(ae: dict, w_cap: float = 0.095, max_exp: int = 140_000) -> int | None:
            rid = _route_edge_obj(ae, 0.0, False, 2, False, w_cap, max_exp=max_exp)
            if rid is None:
                rid = _route_edge_obj(ae, 0.0, False, 1, False, w_cap, max_exp=max_exp)
            return rid

        def _extract_branch_endpoints(rnid: int, s_snap: list, v_snap: list) -> list[dict]:
            out_e: list[dict] = []
            ow = self.net_width.get(rnid, 0.12)
            if s_snap:
                deg_s: dict[tuple[int, int, int], list[tuple[int, float, float]]] = defaultdict(list)
                for sl_s, sx0, sy0, sx1, sy1, _ in s_snap:
                    deg_s[(sl_s, int(round(sx0 * 50)), int(round(sy0 * 50)))].append((sl_s, sx0, sy0))
                    deg_s[(sl_s, int(round(sx1 * 50)), int(round(sy1 * 50)))].append((sl_s, sx1, sy1))
                eps = [pts[0] for pts in deg_s.values() if len(pts) == 1]
                if len(eps) >= 2:
                    for ep_i in range(1, min(len(eps), 4)):
                        out_e.append({
                            "nid": rnid, "x0": eps[0][1], "y0": eps[0][2], "l0": eps[0][0],
                            "x1": eps[ep_i][1], "y1": eps[ep_i][2], "l1": eps[ep_i][0], "orig_w": ow,
                        })
                else:
                    out_e.append({
                        "nid": rnid, "x0": s_snap[0][1], "y0": s_snap[0][2], "l0": s_snap[0][0],
                        "x1": s_snap[-1][3], "y1": s_snap[-1][4], "l1": s_snap[-1][0], "orig_w": ow,
                    })
            elif v_snap:
                vx0, vy0, vdm, _ = v_snap[0]
                arms: list[tuple[int, float, float]] = []
                for s_id in self.segs_by_net.get(rnid, ()):
                    so = self.segs.get(s_id)
                    if so is not None and dist_pt_seg(vx0, vy0, so.x0, so.y0, so.x1, so.y1) <= (vdm + so.width) * 0.5 + 0.05:
                        fx_a, fy_a = (so.x1, so.y1) if math.hypot(so.x0 - vx0, so.y0 - vy0) < math.hypot(so.x1 - vx0, so.y1 - vy0) else (so.x0, so.y0)
                        arms.append((so.layer, fx_a, fy_a))
                for po in self.pads_by_net.get(rnid, ()):
                    if dist_pt_pad_copper(vx0, vy0, po) <= vdm * 0.5 + 0.05:
                        arms.append((0 if (po.layer_mask & 1) else 3, po.x, po.y))
                if len(arms) >= 2:
                    for ep_i in range(1, min(len(arms), 4)):
                        out_e.append({
                            "nid": rnid, "x0": arms[0][1], "y0": arms[0][2], "l0": arms[0][0],
                            "x1": arms[ep_i][1], "y1": arms[ep_i][2], "l1": arms[ep_i][0], "orig_w": ow,
                        })
                else:
                    out_e.append({"nid": rnid, "x0": vx0, "y0": vy0, "l0": 0, "x1": vx0 + 0.125, "y1": vy0, "l1": 3, "orig_w": ow})
            return out_e

        def _collect_blocking_rids(nid: int, segs_chk: list, vias_chk: list,
                                   protected_rids: set[int] | None = None) -> set[int] | None:
            blk: set[int] = set()
            for l, sx0, sy0, sx1, sy1, sw in segs_chk:
                if math.hypot(sx1 - sx0, sy1 - sy0) < 1e-4:
                    continue
                hw = sw * 0.5
                bx0, bx1 = int(math.floor(min(sx0, sx1) - 0.6)), int(math.floor(max(sx0, sx1) + 0.6))
                by0, by1 = int(math.floor(min(sy0, sy1) - 0.6)), int(math.floor(max(sy0, sy1) + 0.6))
                bkt = self.seg_buckets[l]
                for bx in range(bx0, bx1 + 1):
                    for by in range(by0, by1 + 1):
                        for sid in bkt.get((bx, by), ()):
                            so = self.segs.get(sid)
                            if so is not None and so.net_id != nid:
                                if dist_seg_seg(sx0, sy0, sx1, sy1, so.x0, so.y0, so.x1, so.y1) < hw + so.width * 0.5 + self._clr_between(nid, so.net_id):
                                    if so.fixed or so.route_id <= 0 or (so.route_id in self.routes and self.routes[so.route_id][3]) or (protected_rids and so.route_id in protected_rids):
                                        return None
                                    blk.add(so.route_id)
                        for vid in self.via_buckets.get((bx, by), ()):
                            vo = self.vias.get(vid)
                            if vo is not None and vo.net_id != nid:
                                req = max(vo.diam * 0.5 + hw + self._clr_between(nid, vo.net_id), vo.drill * 0.5 + hw + MIN_H2C)
                                if dist_pt_seg(vo.x, vo.y, sx0, sy0, sx1, sy1) < req:
                                    if vo.fixed or vo.route_id <= 0 or (vo.route_id in self.routes and self.routes[vo.route_id][3]) or (protected_rids and vo.route_id in protected_rids):
                                        return None
                                    blk.add(vo.route_id)
            for vx, vy, vd, vdr in vias_chk:
                bx0, bx1 = int(math.floor(vx - 0.6)), int(math.floor(vx + 0.6))
                by0, by1 = int(math.floor(vy - 0.6)), int(math.floor(vy + 0.6))
                for bx in range(bx0, bx1 + 1):
                    for by in range(by0, by1 + 1):
                        for vid in self.via_buckets.get((bx, by), ()):
                            vo = self.vias.get(vid)
                            if vo is not None and vo.net_id != nid:
                                if math.hypot(vx - vo.x, vy - vo.y) < max((vd + vo.diam) * 0.5 + MIN_SPACE, (vdr + vo.drill) * 0.5 + MIN_H2H):
                                    if vo.fixed or vo.route_id <= 0 or (vo.route_id in self.routes and self.routes[vo.route_id][3]) or (protected_rids and vo.route_id in protected_rids):
                                        return None
                                    blk.add(vo.route_id)
                        for ol in range(NL):
                            for sid in self.seg_buckets[ol].get((bx, by), ()):
                                so = self.segs.get(sid)
                                if so is not None and so.net_id != nid:
                                    req = max(vd * 0.5 + so.width * 0.5 + self._clr_between(nid, so.net_id), vdr * 0.5 + so.width * 0.5 + MIN_H2C)
                                    if dist_pt_seg(vx, vy, so.x0, so.y0, so.x1, so.y1) < req:
                                        if so.fixed or so.route_id <= 0 or (so.route_id in self.routes and self.routes[so.route_id][3]) or (protected_rids and so.route_id in protected_rids):
                                            return None
                                        blk.add(so.route_id)
            return blk

        def _probe_and_compress(ae: dict):
            nid = ae["nid"]
            w_try = min(ae["orig_w"], 0.095)
            term_a, term_b, src_cells, dst_set, t_hint = _prep_terms(ae, w_try, True)
            if not src_cells or not dst_set:
                return None, None, None
            ly_try = (0, 1, 2, 3) if self.net_id_to_name.get(nid, "") in IN6_ISLANDS else (0, 1, 2, 3, 4)
            for pf_p, st_p, m_exp in ((4.0, 2, 140_000), (0.5, 2, 220_000), (0.5, 1, 220_000)):
                path = pf_polish.solve_multi(
                    nid, src_cells, dst_set, ly_try,
                    pf_p, True, st_p, False, m_exp,
                    0.25, 0.15, False, target_hint=t_hint,
                )
                if path is not None and len(path) >= 2:
                    s_idx = path[0][0] * NXY + path[0][2] * NX + path[0][1]
                    e_idx = path[-1][0] * NXY + path[-1][2] * NX + path[-1][1]
                    st_a = [term_a[s_idx]] if term_a.get(s_idx) is not None else []
                    st_b = [term_b[e_idx]] if term_b.get(e_idx) is not None else []
                    segs, vias = self._compress_path(path, w_try, 0.25, 0.15)
                    return st_a + segs + st_b, vias, (len(src_cells), len(dst_set))
            return None, None, (len(src_cells), len(dst_set))

        def _rip_rids_collect_victims(blk_rids: set[int]) -> tuple[list[dict], list[tuple[int, list, list, bool]]]:
            victims: list[dict] = []
            saved_branches: list[tuple[int, list, list, bool]] = []
            seen_v: set[tuple[int, int, int, int, int]] = set()
            for br in sorted(blk_rids):
                info = self.routes.get(br)
                if info is None:
                    continue
                rnid, sids, vids, locked = info
                s_snap = [(self.segs[s].layer, self.segs[s].x0, self.segs[s].y0, self.segs[s].x1, self.segs[s].y1, self.segs[s].width)
                          for s in sids if s in self.segs]
                v_snap = [(self.vias[v].x, self.vias[v].y, self.vias[v].diam, self.vias[v].drill)
                          for v in vids if v in self.vias]
                saved_branches.append((rnid, s_snap, v_snap, locked))
                self.ripup_route(br)
                for ve in _extract_branch_endpoints(rnid, s_snap, v_snap):
                    vk = (rnid, int(round(ve["x0"] * 2)), int(round(ve["y0"] * 2)), int(round(ve["x1"] * 2)), int(round(ve["y1"] * 2)))
                    if vk not in seen_v:
                        seen_v.add(vk)
                        victims.append(ve)
            return victims, saved_branches

        def _rollback_tx(committed_rids: list[int], saved_branches: list[tuple[int, list, list, bool]]) -> None:
            for cr in reversed(committed_rids):
                if cr in self.routes:
                    self.ripup_route(cr)
            for rnid, s_snap, v_snap, locked in saved_branches:
                self.commit_route(rnid, s_snap, v_snap, locked=locked)

        def _solve_mini_closed_world(mini_edges: list[dict], max_iters: int = 8) -> tuple[bool, list[int]]:
            if not mini_edges:
                return True, []
            active_edges[:] = [dict(e) for e in mini_edges]
            edge_rids[:] = [-1] * len(active_edges)
            active_disabled.clear()
            rid_to_ei.clear()

            orig_ln = array.array("i", self._locked_net)
            orig_lvn = array.array("i", self._locked_via_net)
            temp_f_sids = [sid for sid, so in self.segs.items() if not so.fixed]
            temp_f_vids = [vid for vid, vo in self.vias.items() if not vo.fixed]
            solved_all = False
            try:
                for sid in temp_f_sids:
                    self.segs[sid].fixed = True
                for vid in temp_f_vids:
                    self.vias[vid].fixed = True
                self._locked_net[:] = self.dyn_net
                self._locked_via_net[:] = self.dyn_via_net
                _zero_pf_hist()

                conf_eis: set[int] = set()
                unrouted_set: set[int] = set(range(len(active_edges)))
                for it_m in range(1, max_iters + 1):
                    pf_m = min(80.0, 1.5 * (1.35 ** (it_m - 1)))
                    if it_m == 6 and conf_eis:
                        while conf_eis:
                            ei_p = sorted(conf_eis)[-1]
                            if edge_rids[ei_p] > 0:
                                rid_to_ei.pop(edge_rids[ei_p], None)
                                self.ripup_route(edge_rids[ei_p])
                                edge_rids[ei_p] = -1
                            conf_eis, _, _ = scan_active_conflicts(do_absorb=False)
                        unrouted_set = {ei for ei in range(len(active_edges)) if edge_rids[ei] <= 0}

                    allow_sh_m = (it_m <= 5)
                    stride_m = 2 if it_m <= 4 else 1
                    to_rt = list(range(len(active_edges))) if it_m == 1 else sorted(conf_eis | unrouted_set)
                    if it_m % 2 == 0:
                        to_rt.reverse()
                    for ei in to_rt:
                        if edge_rids[ei] > 0:
                            rid_to_ei.pop(edge_rids[ei], None)
                            self.ripup_route(edge_rids[ei])
                            edge_rids[ei] = -1
                        ok_m = route_truepf_edge(ei, pf_m, allow_sh_m, stride_m, False, 0.095, max_exp=100_000)
                        if not ok_m and stride_m == 1:
                            route_truepf_edge(ei, pf_m, allow_sh_m, 2, False, 0.095, max_exp=100_000)

                    conf_eis, seg_cpts, via_cpts = scan_active_conflicts(do_absorb=False)
                    unrouted_set = {ei for ei in range(len(active_edges)) if edge_rids[ei] <= 0}
                    if not conf_eis and not unrouted_set:
                        solved_all = True
                        break
                    h_seg = 2.0 + 0.6 * it_m
                    h_via = 4.0 + 1.0 * it_m
                    for l_h, cx, cy in seg_cpts:
                        gx, gy = int(round(cx / GRID)), int(round(cy / GRID))
                        base = l_h * NXY
                        for ox in (-1, 0, 1):
                            for oy in (-1, 0, 1):
                                if 0 <= gx + ox < NX and 0 <= gy + oy < NY:
                                    ic = base + (gy + oy) * NX + (gx + ox)
                                    pf5_hist[ic] = min(2500.0, pf5_hist[ic] + h_seg)
                    for vx_h, vy_h in via_cpts:
                        gx, gy = int(round(vx_h / GRID)), int(round(vy_h / GRID))
                        for ox in (-1, 0, 1):
                            for oy in (-1, 0, 1):
                                if 0 <= gx + ox < NX and 0 <= gy + oy < NY:
                                    iv = (gy + oy) * NX + (gx + ox)
                                    pf5_via_hist[iv] = min(2500.0, pf5_via_hist[iv] + h_via)
            finally:
                for sid in temp_f_sids:
                    so = self.segs.get(sid)
                    if so is not None:
                        so.fixed = False
                for vid in temp_f_vids:
                    vo = self.vias.get(vid)
                    if vo is not None:
                        vo.fixed = False
                self._locked_net[:] = orig_ln
                self._locked_via_net[:] = orig_lvn
            return solved_all, [r for r in edge_rids if r > 0]

        # MCU & Memory: Strict zero-collision pass over all residual edges (0 disruption)
        n_init = len(active_edges)
        n_strict_ok = 0
        rem_edges: list[dict] = []
        for ae in list(active_edges):
            if _strict_route_obj(ae, w_cap=0.095, max_exp=140_000) is not None:
                n_strict_ok += 1
            else:
                rem_edges.append(ae)
        print(f"[TruePF-Strict STRICT] routed {n_strict_ok}/{n_init}, remaining={len(rem_edges)} ({time.time() - t0:.1f}s)", flush=True)

        # Power & Battery: 3-Sweep Branch-Level Surgical Shove (O(|ripped|) local transactions)
        for sweep in range(1, 4):
            if not rem_edges:
                break
            rem_edges.sort(key=lambda e: math.hypot(e["x1"] - e["x0"], e["y1"] - e["y0"]))
            next_rem: list[dict] = []
            n_solved = 0
            fail_counts: dict[str, int] = defaultdict(int)

            for idx_ae, ae in enumerate(rem_edges, 1):
                if (idx_ae % 15) == 0:
                    print(f"    [Sweep {sweep}] {idx_ae}/{len(rem_edges)} solved={n_solved} fails={dict(fail_counts)} ({time.time() - t0:.1f}s)", flush=True)

                # 1) Re-try strict zero-collision first
                if _strict_route_obj(ae, w_cap=0.095, max_exp=140_000) is not None:
                    n_solved += 1
                    continue

                # 2) Unlocked-only PathFinder probe
                _zero_pf_hist()
                all_direct, vias_d, _ = _probe_and_compress(ae)
                if all_direct is None:
                    fail_counts["probe_none"] += 1
                    next_rem.append(ae)
                    continue

                # 3) Collect exact colliding unlocked branches
                blockers = _collect_blocking_rids(ae["nid"], all_direct, vias_d)
                if blockers is None:
                    fail_counts["hit_fixed"] += 1
                    next_rem.append(ae)
                    continue
                if not blockers:
                    fail_counts["no_blk_verify_fail"] += 1
                    next_rem.append(ae)
                    continue
                if len(blockers) > 16:
                    fail_counts["too_many_blockers"] += 1
                    next_rem.append(ae)
                    continue

                # 4) Rip ONLY blocking route_ids into local saved_branches
                victim_edges, saved_branches = _rip_rids_collect_victims(blockers)
                if len(victim_edges) > 24:
                    _rollback_tx([], saved_branches)
                    fail_counts["too_many_victims"] += 1
                    next_rem.append(ae)
                    continue

                # 5) Fast Path: commit ae strictly + route ALL victims strictly
                direct_ok = (
                    all(self.exact_via_ok(vx, vy, vd, vdr, ae["nid"], allow_in_pad=False) for vx, vy, vd, vdr in vias_d)
                    and all(math.hypot(sx1 - sx0, sy1 - sy0) <= 1e-4 or self.exact_seg_ok(l, sx0, sy0, sx1, sy1, sw, ae["nid"])
                            for l, sx0, sy0, sx1, sy1, sw in all_direct)
                )
                rid_ae = self.commit_route(ae["nid"], all_direct, vias_d, locked=False) if direct_ok else _strict_route_obj(ae, w_cap=0.095, max_exp=140_000)

                accepted = False
                ok_rids: list[int] = [rid_ae] if rid_ae is not None else []
                failed_victims: list[dict] = []
                if rid_ae is not None:
                    for ve in victim_edges:
                        rv = _strict_route_obj(ve, w_cap=0.095, max_exp=80_000)
                        if rv is not None:
                            ok_rids.append(rv)
                        else:
                            failed_victims.append(ve)
                    if not failed_victims:
                        accepted = True

                # 6) Escalation B: Depth-2 Single-Hop Cascade (zero board rebuild!)
                if (not accepted) and (rid_ae is not None) and (1 <= len(failed_victims) <= 2):
                    protected = set(ok_rids)
                    sec_rids: list[int] = []
                    sec_saved_all: list[tuple] = []
                    d2_all_ok = True
                    for fv in failed_victims:
                        fv_dir, fv_vias, _ = _probe_and_compress(fv)
                        if fv_dir is None:
                            d2_all_ok = False
                            break
                        sec_blk = _collect_blocking_rids(fv["nid"], fv_dir, fv_vias, protected_rids=protected)
                        if (not sec_blk) or len(sec_blk) > 4:
                            d2_all_ok = False
                            break
                        sec_victims, sec_saved = _rip_rids_collect_victims(sec_blk)
                        sec_saved_all.extend(sec_saved)
                        if len(sec_victims) > 8:
                            d2_all_ok = False
                            break
                        fv_ok = (
                            all(self.exact_via_ok(vx, vy, vd, vdr, fv["nid"], allow_in_pad=False) for vx, vy, vd, vdr in fv_vias)
                            and all(math.hypot(sx1 - sx0, sy1 - sy0) <= 1e-4 or self.exact_seg_ok(l, sx0, sy0, sx1, sy1, sw, fv["nid"])
                                    for l, sx0, sy0, sx1, sy1, sw in fv_dir)
                        )
                        r_fv = self.commit_route(fv["nid"], fv_dir, fv_vias, locked=False) if fv_ok else _strict_route_obj(fv, w_cap=0.095, max_exp=90_000)
                        if r_fv is None:
                            d2_all_ok = False
                            break
                        sec_rids.append(r_fv)
                        protected.add(r_fv)
                        for sv in sec_victims:
                            r_sv = _strict_route_obj(sv, w_cap=0.095, max_exp=70_000)
                            if r_sv is None:
                                d2_all_ok = False
                                break
                            sec_rids.append(r_sv)
                            protected.add(r_sv)
                        if not d2_all_ok:
                            break
                    if d2_all_ok:
                        accepted = True
                    else:
                        _rollback_tx(sec_rids, sec_saved_all)

                # 7) Escalation A: Mini Closed-World TruePF (small pinches <= 8 victims)
                if (not accepted) and (1 <= len(victim_edges) <= 8):
                    for r_o in reversed(ok_rids):
                        if r_o in self.routes:
                            self.ripup_route(r_o)
                    ok_rids = []
                    solved_m, mini_rids = _solve_mini_closed_world([ae] + victim_edges, max_iters=8)
                    if solved_m:
                        accepted = True
                    else:
                        ok_rids = mini_rids

                if accepted:
                    n_solved += 1
                else:
                    _rollback_tx(ok_rids, saved_branches)
                    fail_counts["victims_failed"] += 1
                    next_rem.append(ae)

            rem_edges = next_rem
            print(
                f"  [TruePF-Sweep {sweep}] solved={n_solved}, remaining={len(rem_edges)}, "
                f"fails={dict(fail_counts)} ({time.time() - t0:.1f}s)",
                flush=True,
            )
            if not rem_edges or n_solved == 0:
                break

        print(f"[TruePF-Polish END] final_remaining={len(rem_edges)} ({time.time() - t0:.1f}s)", flush=True)

    def stage5_drc_and_repair(self, pcb_path: pathlib.Path, drc_path: pathlib.Path) -> dict:
        import os
        t0 = time.time()
        self._rebuild_locked_masks()
        truepf_done = False
        stage5_pf = None
        pf5_hist = array.array("f", [0.0] * (NL * NXY))
        pf5_via_hist = array.array("f", [0.0] * NXY)
        if self.use_native:
            try:
                from astar_pf_native import load_native_lib, NativePFSolver  # noqa: E402
                nlib = load_native_lib()
                if nlib is not None:
                    in6_nids = {nid for nid, nm in self.net_id_to_name.items() if nm in IN6_ISLANDS}
                    stage5_pf = NativePFSolver(
                        nlib, self, BOARD_W, BOARD_H, CORNER_R,
                        MIN_SPACE, MIN_H2C, MIN_H2H, MIN_EDGE, RF_KEEPOUTS,
                        NX, NY, NL, GRID,
                        self._locked_net, self._locked_via_net, pf5_hist, pf5_via_hist,
                        in6_nids, n_threads=self.native_threads,
                    )
                    stage5_pf.grids.strict_via_cb = 0
                    self._stage5_pf = stage5_pf
                    self._stage5_pf_hist = (pf5_hist, pf5_via_hist)
                    print(f"  [Stage 5 Native C11] Initialized fast PathFinder bridge solver ({stage5_pf.n_threads} threads)")
            except Exception as exc:
                print(f"  [Stage 5 Native C11] Fallback to Python A*: {exc}")
                stage5_pf = None
                self._stage5_pf = None
        best_score: tuple[int, int, int] | None = None
        best_snap: tuple | None = None
        zero_bridge_streak = 0
        try:
          for it in range(1, 18):
            self._stage5_pres_fac = min(200.0, 1.5 * (1.25 ** it))
            self.emit_and_fill(pcb_path)
            drc = run_drc(pcb_path, drc_path)
            summary = summarize_drc(drc)
            print(f"[Stage 5 iter {it}] DRC errors={summary['errors']}, warnings={summary['warnings']}, "
                  f"unconnected={summary['unconnected']}, parity={summary['schematic_parity']}, "
                  f"types={summary['by_type']}")

            cur_score = (summary["errors"] * 10 + summary["unconnected"], summary["errors"], summary["unconnected"])
            if best_score is None or cur_score <= best_score:
                best_score = cur_score
                best_snap = self._snapshot_routing_state()
            elif it >= 15 and cur_score[0] > best_score[0] + 40 and best_snap is not None:
                print(f"  [Stage 5 monotonic guard] reverting regression {cur_score} -> {best_score}")
                self._restore_routing_state(best_snap)
                break

            if (summary["errors"] == 0 and summary["unconnected"] == 0
                    and summary["by_type"].get("via_dangling", 0) == 0
                    and summary["by_type"].get("track_dangling", 0) == 0
                    and summary["by_type"].get("hole_to_hole", 0) == 0):
                break

            if (not truepf_done) and stage5_pf is not None and summary["errors"] == 0 and summary["unconnected"] > 0 and os.environ.get("PCB_ROUTER_TRUEPF", "0") == "1":
                truepf_done = True
                self.stage5_truepf_polish(pcb_path, drc_path, drc, stage5_pf)
                self._decompose_unlocked_routes(max_chain=5)
                continue
            elif it == 1:
                self._decompose_unlocked_routes(max_chain=5)

            self.stats["stage5_repair_iters"] = it
            changed = False

            # 1. Repair geometric DRC errors FIRST (clearance, hole_clearance, hole_to_hole, shorting_items, copper_edge_clearance, keepout)
            err_rids_to_rip: dict[int, list[tuple[float, float]]] = defaultdict(list)
            err_unowned_vias: list[int] = []
            err_unowned_segs: list[int] = []
            for v in drc.get("violations", []):
                if v.get("severity") != "error":
                    continue
                vtype = v.get("type", "")
                if vtype in ("clearance", "hole_clearance", "hole_to_hole", "shorting_items",
                             "copper_edge_clearance", "tracks_crossing", "zone_has_empty_net", "keepout"):
                    pts = []
                    for item in v.get("items", []):
                        pos = item.get("pos", {})
                        desc = item.get("description", "")
                        if "x" in pos and "y" in pos:
                            pts.append((float(pos["x"]), float(pos["y"]), desc))
                    for px, py, desc in pts:
                        if desc.startswith("Pad ") or desc.startswith("Footprint "):
                            continue
                        best_rid = None
                        best_vid = None
                        best_sid = None
                        best_d = 0.45
                        for vo in self.vias.values():
                            d = math.hypot(vo.x - px, vo.y - py)
                            if d < best_d:
                                best_d = d
                                best_vid = vo.vid
                                best_rid = vo.route_id if vo.route_id > 0 else None
                                best_sid = None
                        for so in self.segs.values():
                            d = dist_pt_seg(px, py, so.x0, so.y0, so.x1, so.y1)
                            if d < best_d:
                                best_d = d
                                best_sid = so.sid
                                best_rid = so.route_id if so.route_id > 0 else None
                                best_vid = None
                        if best_rid is not None:
                            err_rids_to_rip[best_rid].append((px, py))
                        elif best_vid is not None:
                            err_unowned_vias.append(best_vid)
                        elif best_sid is not None:
                            err_unowned_segs.append(best_sid)

            ripped_err_nids: set[int] = set()
            for vid in set(err_unowned_vias):
                vo = self.vias.get(vid)
                if vo is not None:
                    self.repair_keepouts[vo.net_id].append((vo.x, vo.y, 0.35))
                    ripped_err_nids.add(vo.net_id)
                    self._unregister_via(vid)
                    changed = True
            for sid in set(err_unowned_segs):
                so = self.segs.get(sid)
                if so is not None:
                    self.repair_keepouts[so.net_id].append((0.5 * (so.x0 + so.x1), 0.5 * (so.y0 + so.y1), 0.35))
                    ripped_err_nids.add(so.net_id)
                    self._unregister_seg(sid)
                    changed = True

            for rid, pts in err_rids_to_rip.items():
                info = self.routes.get(rid)
                if info is None:
                    continue
                nid = info[0]
                for px, py in pts:
                    self.repair_keepouts[nid].append((px, py, 0.35))
                self.ripup_route(rid)
                ripped_err_nids.add(nid)
                changed = True

            # 1b. Safely prune ONLY after unconnected == 0 so incomplete bridges are never severed mid-repair!
            pruned_free = 0
            if summary["unconnected"] == 0:
                for v in drc.get("violations", []):
                    vt = v.get("type")
                    if vt not in ("via_dangling", "track_dangling", "hole_to_hole"):
                        continue
                    if vt == "hole_to_hole":
                        for item in v.get("items", []):
                            pos = item.get("pos", {})
                            desc = item.get("description", "")
                            if desc.startswith("Pad ") or desc.startswith("Footprint ") or "x" not in pos or "y" not in pos:
                                continue
                            hx, hy = float(pos["x"]), float(pos["y"])
                            best_vo = None
                            best_hd = 0.45
                            for vo in self.vias.values():
                                if not vo.fixed and vo.route_id > 0:
                                    d = math.hypot(vo.x - hx, vo.y - hy)
                                    if d < best_hd:
                                        best_hd = d
                                        best_vo = vo
                            if best_vo is not None and best_vo.route_id in self.routes:
                                self.repair_keepouts[best_vo.net_id].append((hx, hy, 0.35))
                                self.ripup_route(best_vo.route_id)
                                pruned_free += 1
                                changed = True
                                break
                        continue
                    for item in v.get("items", []):
                        pos = item.get("pos", {})
                        if "x" not in pos or "y" not in pos:
                            continue
                        dx, dy = float(pos["x"]), float(pos["y"])
                        if vt == "via_dangling":
                            for vid, vo in list(self.vias.items()):
                                if not (vo.fixed and vo.route_id == -1):
                                    if (vo.x - dx) ** 2 + (vo.y - dy) ** 2 < 0.05 ** 2:
                                        self._unregister_via(vid)
                                        pruned_free += 1
                                        changed = True
                        else:
                            for sid, so in list(self.segs.items()):
                                if not so.fixed:
                                    if min(math.hypot(so.x0 - dx, so.y0 - dy), math.hypot(so.x1 - dx, so.y1 - dy)) < 0.05:
                                        self._unregister_seg(sid)
                                        pruned_free += 1
                                        changed = True
            if pruned_free:
                print(f"  [Stage 5 iter {it}] pruned {pruned_free} KiCad-verified dangling/H2H items")

            # 2. Bridge ALL residual unconnected_items reported by KiCad DRC!
            unconn = drc.get("unconnected_items", [])
            bridged = 0
            if unconn:
                def _parse_drc_layer(desc: str) -> int:
                    for lname, lidx in (("F.Cu", 0), ("In2.Cu", 1), ("In4.Cu", 2), ("B.Cu", 3), ("In6.Cu", 4)):
                        if f"on {lname}" in desc:
                            return lidx
                    return -1

                # Group unconnected endpoints by net so we don't duplicate work
                unconn_edges: list[tuple[float, int, float, float, int, float, float, int]] = []
                for u in unconn:
                    items = u.get("items", [])
                    if len(items) < 2:
                        continue
                    p0 = items[0].get("pos", {})
                    p1 = items[1].get("pos", {})
                    if "x" not in p0 or "x" not in p1:
                        continue
                    x0, y0 = float(p0["x"]), float(p0["y"])
                    x1, y1 = float(p1["x"]), float(p1["y"])
                    l0 = _parse_drc_layer(items[0].get("description", ""))
                    l1 = _parse_drc_layer(items[1].get("description", ""))
                    # Parse exact net name inside [...] from DRC item description!
                    nid = 0
                    for item in items:
                        m = re.search(r"\[([^\]]+)\]", item.get("description", ""))
                        if m:
                            cand_n = m.group(1)
                            if cand_n in self.net_name_to_id:
                                nid = self.net_name_to_id[cand_n]
                                break
                            cand_alt = cand_n.replace("I{slash}V LPF", "I/V LPF").replace("Wi-Fi 6 {slash} BLE Radio", "Wi-Fi 6 / BLE Radio")
                            if cand_alt in self.net_name_to_id:
                                nid = self.net_name_to_id[cand_alt]
                                break
                    if nid <= 0:
                        pa = self._find_nearest_pad(x0, y0)
                        if pa is not None and pa.net_id > 0:
                            nid = pa.net_id
                    if nid > 0:
                        unconn_edges.append((math.hypot(x1 - x0, y1 - y0), nid, x0, y0, l0, x1, y1, l1))

                unconn_edges.sort(key=lambda e: e[0])
                seen_pair_keys: set[tuple[int, int, int, int, int, int, int]] = set()
                failed_edges: list[tuple[float, int, float, float, int, float, float, int]] = []
                for e_idx_s5, (dist_u, nid, x0, y0, l0, x1, y1, l1) in enumerate(unconn_edges, 1):
                    pk = (nid, int(round(x0 * 2)), int(round(y0 * 2)), l0, int(round(x1 * 2)), int(round(y1 * 2)), l1)
                    if pk in seen_pair_keys:
                        continue
                    seen_pair_keys.add(pk)
                    if (e_idx_s5 % 40) == 0:
                        print(f"    [Stage 5 iter {it}] progress {e_idx_s5}/{len(unconn_edges)}, bridged={bridged}", flush=True)
                    nname = self.net_id_to_name.get(nid, "")

                    # Fast plane-via rescue if GND or In6.Cu island pad simply lacks a plane via!
                    pa = self._find_nearest_pad(x0, y0, net_id=nid)
                    pb = self._find_nearest_pad(x1, y1, net_id=nid)
                    if nname == "GND":
                        rescued = False
                        for pp in (pa, pb):
                            if pp is not None and not pp.is_tht:
                                if self._drop_local_plane_via(pp, nid, inside_rect=None):
                                    rescued = True
                        if rescued:
                            bridged += 1
                            changed = True
                            continue
                    if nname in IN6_ISLANDS:
                        ix0, iy0, ix1, iy1 = IN6_ISLANDS[nname]
                        srect = (ix0 + 0.50, iy0 + 0.50, ix1 - 0.50, iy1 - 0.50)
                        vias_before = len(self.vias)
                        for pp in (pa, pb):
                            if pp is not None and not pp.is_tht and srect[0] <= pp.x <= srect[2] and srect[1] <= pp.y <= srect[3]:
                                self._drop_local_plane_via(pp, nid, inside_rect=srect)
                        if len(self.vias) > vias_before:
                            bridged += 1
                            changed = True
                            continue
                        # Otherwise island is sliced or pad is outside island -> route explicit copper bridge!

                    w = self.net_width.get(nid, 0.12)
                    # Stage 0: U1 Lattice Rescue + Trapped SMD POFV Via-in-Pad Rescue (U300/J300/U203/U207/U429/U437)
                    for pp in (pa, pb):
                        if pp is not None and not pp.is_tht and nname not in IN6_ISLANDS and nname != "GND":
                            if pp.ref == "U1":
                                if pp.idx not in self.pad_escape:
                                    ux, uy = pp.fp_x, pp.fp_y
                                    ix_b = int(round((pp.x - ux) / 0.65)) + 8
                                    iy_b = int(round((pp.y - uy) / 0.65)) + 8
                                    if self._bga_lattice_escape(
                                        pp, ix_b, iy_b, ux, uy, 0.65,
                                        ux - 8 * 0.65 - 0.85, ux + 8 * 0.65 + 0.85,
                                        uy - 8 * 0.65 - 0.85, uy + 8 * 0.65 + 0.85,
                                        w=0.090, try_layers=(1, 2, 3), reuse_existing_via=True,
                                    ):
                                        changed = True
                            elif not any(math.hypot(self.vias[v].x - pp.x, self.vias[v].y - pp.y) < 0.08 for v in self.vias_by_net.get(nid, ()) if v in self.vias):
                                force_pofv = pp.ref in ("U300", "J300", "J304", "U203", "U207", "U201", "U314", "U429", "U437")
                                t_chk = self._pad_entry_terminal(pp, nid, 0.095, (0, 1, 2, 3))
                                is_sealed = False
                                if t_chk is not None:
                                    tl_c, gx_c, gy_c, _ = t_chk
                                    if not any(
                                        self.static_pad_net[tl_c * NXY + (gy_c + dy_c) * NX + (gx_c + dx_c)] in (0, nid)
                                        for dx_c, dy_c in ((1, 0), (-1, 0), (0, 1), (0, -1))
                                        if 0 <= gx_c + dx_c < NX and 0 <= gy_c + dy_c < NY
                                    ):
                                        is_sealed = True
                                if (is_sealed or force_pofv) and self.exact_via_ok(pp.x, pp.y, 0.25, 0.15, nid, allow_in_pad=True):
                                    self.commit_route(nid, [], [(pp.x, pp.y, 0.25, 0.15)], locked=False)
                                    changed = True

                    # Heal same-XY / short cross-layer gaps directly by dropping a local via
                    if 0.001 <= math.hypot(x1 - x0, y1 - y0) < 0.80 or (math.hypot(x1 - x0, y1 - y0) < 0.05 and nname != MCU_VCORE_NET):
                        mx_v, my_v = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
                        vd_v, vdr_v = 0.25, 0.15
                        v_offs = [(0.0, 0.0)]
                        for rv_o in (0.125, 0.25, 0.375, 0.50, 0.625):
                            v_offs.extend([
                                (rv_o, 0.0), (-rv_o, 0.0), (0.0, rv_o), (0.0, -rv_o),
                                (rv_o, rv_o), (-rv_o, rv_o), (rv_o, -rv_o), (-rv_o, -rv_o),
                            ])
                        dropped_local_v = False
                        for vx_off, vy_off in v_offs:
                            vx_c = round((mx_v + vx_off) / GRID) * GRID
                            vy_c = round((my_v + vy_off) / GRID) * GRID
                            if self.exact_via_ok(vx_c, vy_c, vd_v, vdr_v, nid, allow_in_pad=False):
                                segs_j = []
                                ok_j = True
                                for (lx_s, ly_s, ll_hint) in ((x0, y0, l0), (x1, y1, l1)):
                                    if math.hypot(vx_c - lx_s, vy_c - ly_s) > 0.03:
                                        sl_n = ll_hint if ll_hint >= 0 else -1
                                        if sl_n < 0:
                                            s_near = [self.segs[s] for s in self.segs_by_net.get(nid, ()) if s in self.segs and dist_pt_seg(lx_s, ly_s, self.segs[s].x0, self.segs[s].y0, self.segs[s].x1, self.segs[s].y1) < 0.20]
                                            if s_near:
                                                sl_n = s_near[0].layer
                                            else:
                                                pn_s = self._find_nearest_pad(lx_s, ly_s, net_id=nid)
                                                if pn_s is not None and not pn_s.is_tht:
                                                    sl_n = 0 if (pn_s.layer_mask & 1) else 3
                                        if sl_n >= 0:
                                            if self.exact_seg_ok(sl_n, lx_s, ly_s, vx_c, vy_c, min(w, 0.10), nid):
                                                segs_j.append((sl_n, lx_s, ly_s, vx_c, vy_c, min(w, 0.10)))
                                            else:
                                                ok_j = False
                                                break
                                        else:
                                            ok_j = False
                                            break
                                if ok_j:
                                    self.commit_route(nid, segs_j, [(vx_c, vy_c, vd_v, vdr_v)], locked=False)
                                    dropped_local_v = True
                                    break
                        if dropped_local_v:
                            bridged += 1
                            changed = True
                            continue

                    if math.hypot(x1 - x0, y1 - y0) < 0.05:
                        # Sliced zone-to-zone report (e.g. B.Cu MCU_VCORE pour split by traces): bridge disconnected pads directly!
                        pads_z = self.pads_by_net.get(nid, [])
                        if len(pads_z) >= 2:
                            self._rebuild_uf_for_net(nid)
                            cmps_z: dict[int, list[PadInfo]] = defaultdict(list)
                            for pz in pads_z:
                                cmps_z[self._uf_find(nid, pz.idx)].append(pz)
                            if len(cmps_z) >= 2:
                                cks_z = list(cmps_z.keys())
                                pa_z, pb_z = cmps_z[cks_z[0]][0], cmps_z[cks_z[1]][0]
                                x0, y0, x1, y1 = pa_z.x, pa_z.y, pb_z.x, pb_z.y

                    # Phase A: Small-Side-First Multi-Target Component Bridge (ZERO-RIPUP monotonic!)
                    rid = self._bridge_components_multi(nid, x0, y0, x1, y1, w, allow_ripup=False, seed_l0=l0, seed_l1=l1)
                    if rid is None and w > 0.11:
                        rid = self._bridge_components_multi(nid, x0, y0, x1, y1, 0.095, allow_ripup=False, seed_l0=l0, seed_l1=l1)
                    # Phase B: Atomic transactional branch shove (STRICT rollback -> 100% monotonic!)
                    if rid is None:
                        rid = self._bridge_components_multi(nid, x0, y0, x1, y1, min(w, 0.10), allow_ripup=True, batch_shove=False, seed_l0=l0, seed_l1=l1)
                    if rid is not None:
                        bridged += 1
                        changed = True
                    else:
                        failed_edges.append((dist_u, nid, x0, y0, l0, x1, y1, l1))

                # Phase C: Controlled alternating PathFinder nudge wave (monotonic snapshot guard)
                wave_bridged = 0
                if failed_edges and len(failed_edges) <= 160 and (it % 2 == 1):
                    wave_snap = self._snapshot_routing_state()
                    wave_list = list(reversed(failed_edges)) if ((it // 2) % 2 == 1) else failed_edges
                    for dist_u, nid, x0, y0, l0, x1, y1, l1 in wave_list[:12]:
                        w = min(self.net_width.get(nid, 0.12), 0.095)
                        rid = self._bridge_components_multi(nid, x0, y0, x1, y1, w, allow_ripup=True, batch_shove=True, seed_l0=l0, seed_l1=l1)
                        if rid is not None:
                            wave_bridged += 1
                            bridged += 1
                            changed = True

                    # Fast re-route of ONLY the local endpoint pairs ripped by Phase C wave (O(1) per branch, never O(P^2)!)
                    pending_pairs = getattr(self, "_pending_reroute_pairs", [])
                    failed_victims = 0
                    if pending_pairs:
                        to_fix_pairs = list(pending_pairs)
                        pending_pairs.clear()
                        seen_fp: set[tuple[int, int, int, int, int]] = set()
                        for rnid, ax_r, ay_r, bx_r, by_r in to_fix_pairs:
                            fpk = (rnid, int(round(ax_r * 2)), int(round(ay_r * 2)), int(round(bx_r * 2)), int(round(by_r * 2)))
                            if fpk in seen_fp:
                                continue
                            seen_fp.add(fpk)
                            rw = min(self.net_width.get(rnid, 0.12), 0.10)
                            if self._bridge_components_multi(rnid, ax_r, ay_r, bx_r, by_r, rw, allow_ripup=False, victim_mode=True) is None:
                                failed_victims += 1
                    if wave_bridged > 0 and failed_victims >= wave_bridged:
                        self._restore_routing_state(wave_snap)
                        bridged -= wave_bridged
                        print(f"  [Stage 5 iter {it}] Phase C reverted ({failed_victims} unrouted victims >= {wave_bridged} bridged)")
                        wave_bridged = 0

                if ripped_err_nids:
                    for rnid in ripped_err_nids:
                        self._rebuild_uf_for_net(rnid)
                        pads_r = self.pads_by_net.get(rnid, [])
                        if len(pads_r) > 40:
                            continue  # large plane nets re-sync cleanly via next DRC report
                        for _ in range(min(4, len(pads_r))):
                            cmps: dict[int, list[PadInfo]] = defaultdict(list)
                            for pr in pads_r:
                                cmps[self._uf_find(rnid, pr.idx)].append(pr)
                            if len(cmps) <= 1:
                                break
                            cks = list(cmps.keys())
                            pa_r, pb_r = cmps[cks[0]][0], cmps[cks[1]][0]
                            rw = min(self.net_width.get(rnid, 0.12), 0.10)
                            rr = self._bridge_components_multi(rnid, pa_r.x, pa_r.y, pb_r.x, pb_r.y, rw, allow_ripup=False)
                            if rr is None:
                                break
                            self._uf_union(rnid, pa_r.idx, pb_r.idx)
                print(f"  [Stage 5 iter {it}] bridged {bridged}/{len(unconn_edges)} unconnected edges "
                      f"(multi-target + shove + wave={wave_bridged})")
                zero_bridge_streak = (zero_bridge_streak + 1) if bridged == 0 else 0
                if it >= 6 and summary["errors"] == 0 and zero_bridge_streak >= 2:
                    print(f"  [Stage 5 iter {it}] converged cleanly (0 bridged for {zero_bridge_streak} iters)")
                    break

            # 3. Prune dangling vias/tracks ONLY once unconnected == 0 (never prune a BGA escape before its net connects!)
            if summary["unconnected"] == 0:
                dangling_via_pts = []
                dangling_trk_pts = []
                for v in drc.get("violations", []):
                    vt = v.get("type")
                    if vt == "via_dangling":
                        for item in v.get("items", []):
                            pos = item.get("pos", {})
                            if "x" in pos and "y" in pos:
                                dangling_via_pts.append((float(pos["x"]), float(pos["y"])))
                    elif vt == "track_dangling":
                        for item in v.get("items", []):
                            pos = item.get("pos", {})
                            if "x" in pos and "y" in pos:
                                dangling_trk_pts.append((float(pos["x"]), float(pos["y"])))

                if dangling_via_pts:
                    to_rm = [vid for vid, vo in self.vias.items()
                             if any((vo.x - dx) ** 2 + (vo.y - dy) ** 2 < 0.05 ** 2 for dx, dy in dangling_via_pts)]
                    for vid in to_rm:
                        self._unregister_via(vid)
                        changed = True

                if dangling_trk_pts:
                    to_rm_s = [sid for sid, so in self.segs.items()
                               if any(min(math.hypot(so.x0 - dx, so.y0 - dy), math.hypot(so.x1 - dx, so.y1 - dy)) < 0.05
                                      for dx, dy in dangling_trk_pts)]
                    for sid in to_rm_s:
                        self._unregister_seg(sid)
                        changed = True

            if not changed:
                break
        finally:
            self._stage5_pf = None
            self._stage5_pf_hist = None
            if stage5_pf is not None:
                stage5_pf.close()

        # Final clean emit & DRC verification
        self.emit_and_fill(pcb_path)
        drc = run_drc(pcb_path, drc_path)
        summary = summarize_drc(drc)
        print(f"[Stage 5 FINAL] ({time.time() - t0:.1f}s) {json.dumps(summary)}")
        return summary

    def _prune_orphan_dangling(self) -> int:
        """Iteratively remove non-locked degree-1 leaf segments and unconnected floating vias
        that do NOT touch any pad of their net (eliminates severed layer-transition ghosts)."""
        pruned = 0
        # Build quick pad-touch helper per net
        for _pass in range(6):
            removed_this = 0
            # Group active segs & vias by net
            segs_by_n: dict[int, list[SegObj]] = defaultdict(list)
            vias_by_n: dict[int, list[ViaObj]] = defaultdict(list)
            for so in self.segs.values():
                segs_by_n[so.net_id].append(so)
            for vo in self.vias.values():
                vias_by_n[vo.net_id].append(vo)

            rm_sids: list[int] = []
            rm_vids: list[int] = []
            for nid in set(segs_by_n.keys()) | set(vias_by_n.keys()):
                nname = self.net_id_to_name.get(nid, "")
                if nname == "GND" or nname in IN6_ISLANDS or nname == MCU_VCORE_NET:
                    continue  # plane nets have intentional stitching/plane vias
                ns = segs_by_n.get(nid, [])
                nv = vias_by_n.get(nid, [])
                pads = self.pads_by_net.get(nid, [])

                # Count connections at each quantized (layer, x, y) endpoint
                deg: dict[tuple[int, int, int], int] = defaultdict(int)
                for so in ns:
                    k0 = (so.layer, int(round(so.x0 * 50)), int(round(so.y0 * 50)))
                    k1 = (so.layer, int(round(so.x1 * 50)), int(round(so.y1 * 50)))
                    deg[k0] += 1
                    deg[k1] += 1
                via_pts = [(vo.x, vo.y, vo.diam * 0.5 + 0.04) for vo in nv]

                def pt_anchored(l: int, px: float, py: float) -> bool:
                    # Anchored if touching a pad on layer l, or touching a via, or inside U1 BGA box (valid escape tip)
                    if in_u1_bga_box(px, py):
                        return True
                    lbit = 1 << l
                    for p in pads:
                        if (p.layer_mask & lbit) and dist_pt_pad_copper(px, py, p) <= 0.08:
                            return True
                    for vx, vy, vr in via_pts:
                        if (px - vx) ** 2 + (py - vy) ** 2 <= vr * vr:
                            return True
                    return False

                for so in ns:
                    if so.fixed:
                        continue
                    k0 = (so.layer, int(round(so.x0 * 50)), int(round(so.y0 * 50)))
                    k1 = (so.layer, int(round(so.x1 * 50)), int(round(so.y1 * 50)))
                    d0_free = (deg[k0] <= 1) and (not pt_anchored(so.layer, so.x0, so.y0))
                    d1_free = (deg[k1] <= 1) and (not pt_anchored(so.layer, so.x1, so.y1))
                    if d0_free or d1_free:
                        rm_sids.append(so.sid)

                for vo in nv:
                    if vo.fixed:
                        continue
                    if in_u1_bga_box(vo.x, vo.y):
                        continue
                    # Count distinct layers touching this via via pads or segments
                    touch_lyrs: set[int] = set()
                    for p in pads:
                        if dist_pt_pad_copper(vo.x, vo.y, p) <= vo.diam * 0.5 + 0.05:
                            for l in range(NL):
                                if p.layer_mask & (1 << l):
                                    touch_lyrs.add(l)
                    for so in ns:
                        if dist_pt_seg(vo.x, vo.y, so.x0, so.y0, so.x1, so.y1) <= (vo.diam + so.width) * 0.5 + 0.04:
                            touch_lyrs.add(so.layer)
                    if len(touch_lyrs) <= 1:
                        rm_vids.append(vo.vid)

            for sid in rm_sids:
                so = self.segs.get(sid)
                if so is not None:
                    rid = so.route_id
                    self._unregister_seg(sid)
                    if rid in self.routes and sid in self.routes[rid][1]:
                        self.routes[rid][1].remove(sid)
                    removed_this += 1
            for vid in rm_vids:
                vo = self.vias.get(vid)
                if vo is not None:
                    rid = vo.route_id
                    self._unregister_via(vid)
                    if rid in self.routes and vid in self.routes[rid][2]:
                        self.routes[rid][2].remove(vid)
                    removed_this += 1
            pruned += removed_this
            if removed_this == 0:
                break
        return pruned

    def _collect_component_terminals(
        self, nid: int, x_seed: float, y_seed: float, width: float, use_plane: bool = False, seed_layer: int = -1,
        dyn_arr=None, locked_only_check: bool = False
    ) -> tuple[list[tuple[int, float, float]], dict[int, tuple[int, float, float, float, float, float] | None]]:
        """Build exact physical connected component of net nid containing (x_seed, y_seed).
        use_plane=False by default so sliced In6.Cu islands NEVER falsely merge two KiCad-unconnected seeds!"""
        pads = self.pads_by_net.get(nid, [])
        net_segs = [self.segs[s] for s in self.segs_by_net.get(nid, ()) if s in self.segs]
        net_vias = [self.vias[v] for v in self.vias_by_net.get(nid, ()) if v in self.vias]
        nname = self.net_id_to_name.get(nid, "")
        in6_rect = IN6_ISLANDS.get(nname)
        has_plane = use_plane and ((nname == "GND") or (in6_rect is not None) or (nname == MCU_VCORE_NET))

        # Union-find over all objects of nid: pads (0..P-1), vias (100000+i), segs (200000+i), plane (-1)
        uf: dict[int, int] = {}

        def uf_f(a: int) -> int:
            uf.setdefault(a, a)
            r = a
            while uf[r] != r:
                r = uf[r]
            while uf[a] != r:
                nxt = uf[a]
                uf[a] = r
                a = nxt
            return r

        def uf_u(a: int, b: int) -> None:
            ra, rb = uf_f(a), uf_f(b)
            if ra != rb:
                uf[rb] = ra

        for i, p in enumerate(pads):
            uf_f(i)
            if has_plane and p.is_tht:
                if nname == "GND" or (in6_rect and in6_rect[0] + 0.3 <= p.x <= in6_rect[2] - 0.3 and in6_rect[1] + 0.3 <= p.y <= in6_rect[3] - 0.3):
                    uf_u(i, -1)

        for i, vo in enumerate(net_vias):
            vi = 100000 + i
            uf_f(vi)
            if has_plane:
                if nname == "GND":
                    uf_u(vi, -1)
                elif in6_rect and in6_rect[0] + 0.3 <= vo.x <= in6_rect[2] - 0.3 and in6_rect[1] + 0.3 <= vo.y <= in6_rect[3] - 0.3:
                    uf_u(vi, -1)
                elif nname == MCU_VCORE_NET and MCU_VCORE_RECT[0] <= vo.x <= MCU_VCORE_RECT[2] and MCU_VCORE_RECT[1] <= vo.y <= MCU_VCORE_RECT[3]:
                    uf_u(vi, -1)
            for j, p in enumerate(pads):
                if dist_pt_pad_copper(vo.x, vo.y, p) <= vo.diam * 0.5 + 0.005:
                    uf_u(vi, j)

        for i, so in enumerate(net_segs):
            si = 200000 + i
            uf_f(si)
            lbit = 1 << so.layer
            if has_plane and nname == MCU_VCORE_NET and so.layer == 3:
                for px, py in ((so.x0, so.y0), (so.x1, so.y1)):
                    if MCU_VCORE_RECT[0] <= px <= MCU_VCORE_RECT[2] and MCU_VCORE_RECT[1] <= py <= MCU_VCORE_RECT[3]:
                        uf_u(si, -1)
            for j, p in enumerate(pads):
                if (p.layer_mask & lbit) and dist_seg_pad_copper(so.x0, so.y0, so.x1, so.y1, p) <= so.width * 0.5 + 0.005:
                    uf_u(si, j)
            for j, vo in enumerate(net_vias):
                if dist_pt_seg(vo.x, vo.y, so.x0, so.y0, so.x1, so.y1) <= (vo.diam + so.width) * 0.5 + 0.005:
                    uf_u(si, 100000 + j)

        # Seg-to-seg touching
        for i in range(len(net_segs)):
            sa = net_segs[i]
            for j in range(i + 1, len(net_segs)):
                sb = net_segs[j]
                if sa.layer == sb.layer and dist_seg_seg(sa.x0, sa.y0, sa.x1, sa.y1, sb.x0, sb.y0, sb.x1, sb.y1) <= (sa.width + sb.width) * 0.5 + 0.005:
                    uf_u(200000 + i, 200000 + j)

        # Find which component contains (x_seed, y_seed) (layer-aware when seed_layer >= 0!)
        best_obj = None
        best_d = 2.0
        for i, p in enumerate(pads):
            if seed_layer >= 0 and not (p.layer_mask & (1 << seed_layer)):
                continue
            d = math.hypot(p.x - x_seed, p.y - y_seed)
            if d < best_d:
                best_d = d
                best_obj = i
        for i, vo in enumerate(net_vias):
            d = math.hypot(vo.x - x_seed, vo.y - y_seed)
            if d < best_d:
                best_d = d
                best_obj = 100000 + i
        for i, so in enumerate(net_segs):
            if seed_layer >= 0 and so.layer != seed_layer:
                continue
            d = dist_pt_seg(x_seed, y_seed, so.x0, so.y0, so.x1, so.y1)
            if d < best_d:
                best_d = d
                best_obj = 200000 + i

        raw_pts: list[tuple[int, float, float]] = []
        term_map: dict[int, tuple[int, float, float, float, float, float] | None] = {}
        if best_obj is None:
            gx, gy = int(round(x_seed / GRID)), int(round(y_seed / GRID))
            raw_pts.append((0, x_seed, y_seed))
            term_map[gy * NX + gx] = None
            return raw_pts, term_map

        root_seed = uf_f(best_obj)
        spn = self.static_pad_net
        dn = self.dyn_net if dyn_arr is None else dyn_arr

        def add_open_point(l: int, px: float, py: float, stub_w: float) -> None:
            raw_pts.append((l, px, py))
            gx0, gy0 = int(round(px / GRID)), int(round(py / GRID))
            base = l * NXY
            # Check exact snapped cell and +/-1 neighbors
            for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                gx, gy = gx0 + dx, gy0 + dy
                if not (2 <= gx < NX - 2 and 2 <= gy < NY - 2):
                    continue
                idx = base + gy * NX + gx
                if idx in term_map:
                    continue
                if spn[idx] not in (0, nid) or dn[idx] not in (0, nid):
                    continue
                # Must have at least 1 traversable neighbor so it's not boxed in
                if not any(
                    spn[base + (gy + ddy) * NX + (gx + ddx)] in (0, nid)
                    and dn[base + (gy + ddy) * NX + (gx + ddx)] in (0, nid)
                    for ddx, ddy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                ):
                    continue
                tx, ty = gx * GRID, gy * GRID
                if math.hypot(tx - px, ty - py) < 1e-4:
                    term_map[idx] = None
                elif self.exact_seg_ok(l, px, py, tx, ty, stub_w, nid, locked_only=locked_only_check):
                    term_map[idx] = (l, px, py, tx, ty, stub_w)

        for i, p in enumerate(pads):
            if uf_f(i) != root_seed:
                continue
            for l in range(NL):
                if p.layer_mask & (1 << l):
                    raw_pts.append((l, p.x, p.y))
            ta = self._pad_entry_terminal(p, nid, min(width, 0.10), (0, 1, 2, 3, 4), dyn_arr=dyn_arr, locked_only_check=locked_only_check)
            if ta is not None:
                l, gx, gy, stubs = ta
                idx = l * NXY + gy * NX + gx
                if idx not in term_map:
                    term_map[idx] = stubs[0] if stubs else None
            # Also add outward ray terminals ignoring dyn_net if pad is boxed in (enables rip-up discovery!)
            if p.fine_pitch:
                rx_fp, ry_fp = p.x - p.fp_x, p.y - p.fp_y
                if not p.is_circle and abs(p.hx - p.hy) > 0.05:
                    ax, ay = (p.cos_a, -p.sin_a) if p.hx > p.hy else (p.sin_a, p.cos_a)
                    if ax * rx_fp + ay * ry_fp < 0.0:
                        ax, ay = -ax, -ay
                else:
                    ol = math.hypot(rx_fp, ry_fp)
                    ax, ay = (rx_fp / ol, ry_fp / ol) if ol > 1e-4 else (1.0, 0.0)
                l0 = 0 if (p.layer_mask & 1) else 3
                for step_mm in (0.65, 1.00, 1.40):
                    gx = int(round((p.x + ax * step_mm) / GRID))
                    gy = int(round((p.y + ay * step_mm) / GRID))
                    if 2 <= gx < NX - 2 and 2 <= gy < NY - 2:
                        idx = l0 * NXY + gy * NX + gx
                        if spn[idx] in (0, nid) and idx not in term_map:
                            tx, ty = gx * GRID, gy * GRID
                            term_map[idx] = (l0, p.x, p.y, tx, ty, 0.095)
                            break

        for i, vo in enumerate(net_vias):
            if uf_f(100000 + i) != root_seed:
                continue
            for l in range(NL):
                add_open_point(l, vo.x, vo.y, min(width, 0.10))

        for i, so in enumerate(net_segs):
            if uf_f(200000 + i) != root_seed:
                continue
            add_open_point(so.layer, so.x0, so.y0, min(width, 0.10))
            add_open_point(so.layer, so.x1, so.y1, min(width, 0.10))

        # Drop trapped U1-interior F.Cu terminals whenever this component ALREADY has open terminals outside U1!
        outside_u1 = {k: v for k, v in term_map.items()
                      if not ((k // NXY) == 0 and in_u1_bga_box(((k % NXY) % NX) * GRID, ((k % NXY) // NX) * GRID))}
        if outside_u1:
            term_map = outside_u1

        return raw_pts, term_map

    def _astar_multi(
        self,
        net_id: int,
        src_cells: list[int],
        dst_set: set[int],
        allow_sharing: bool = False,
        extra_blocked: set[int] | None = None,
        stride: int = 2,
        max_exp: int = 45_000,
        target_hint: tuple[int, int] | None = None,
    ) -> list[tuple[int, int, int]] | None:
        if not src_cells or not dst_set:
            return None
        # Compute compact heuristic target: if target_hint is given or dst bbox is wide (>15mm),
        # focus heuristic on the nearest dst cell to src centroid so A* NEVER degenerates into undirected Dijkstra!
        s_cx = sum((si % NXY) % NX for si in src_cells) / len(src_cells)
        s_cy = sum((si % NXY) // NX for si in src_cells) / len(src_cells)
        min_tx, max_tx = NX, 0
        min_ty, max_ty = NY, 0
        dst_layers_mask = 0
        best_dx, best_dy, best_dd = 0, 0, 1e9
        for di in dst_set:
            dl = di // NXY
            drem = di - dl * NXY
            dy = drem // NX
            dx = drem - dy * NX
            if dx < min_tx:
                min_tx = dx
            if dx > max_tx:
                max_tx = dx
            if dy < min_ty:
                min_ty = dy
            if dy > max_ty:
                max_ty = dy
            dst_layers_mask |= (1 << dl)
            dd = abs(dx - s_cx) + abs(dy - s_cy)
            if dd < best_dd:
                best_dd = dd
                best_dx, best_dy = dx, dy
        # If dst bbox spans >12mm or contains src centroid, lock heuristic onto nearest dst cell (or target_hint)!
        if (max_tx - min_tx > 96) or (max_ty - min_ty > 96) or (min_tx <= s_cx <= max_tx and min_ty <= s_cy <= max_ty):
            if target_hint is not None:
                min_tx = max_tx = target_hint[0]
                min_ty = max_ty = target_hint[1]
            else:
                min_tx = max_tx = best_dx
                min_ty = max_ty = best_dy

        self.cur_stamp += 1
        stamp = self.cur_stamp
        vstamp = self.visit_stamp
        cstamp = self.closed_stamp
        gcost = self.g_cost
        pidx = self.parent_idx
        spn = self.static_pad_net
        svn = self.static_via_net
        ln = getattr(self, "_locked_net", None)
        lvn = getattr(self, "_locked_via_net", None)
        dn = self.dyn_net
        dc = self.dyn_cnt
        dvn = self.dyn_via_net
        hcost = self.hist_cost

        layer_costs = ((2.20, 2.20), (1.00, 5.20), (5.20, 1.00), (1.30, 3.80), (1.40, 1.40))
        via_cost = 8.0
        wh = 2.50 if allow_sharing else (2.60 if stride >= 4 else (2.20 if stride >= 2 else 1.80))
        vdiam_v, vdrill_v = 0.25, 0.15
        via_ok_cache: dict[int, bool] = {}
        is_aud = self.net_is_audio.get(net_id, False)
        touches_u100 = self.net_touches_u100.get(net_id, False)
        is_in6_pwr = self.net_id_to_name.get(net_id, "") in IN6_ISLANDS
        bay_x0, bay_y0 = int(60.0 / GRID), int(70.0 / GRID)
        u100_x1, u100_y1 = int(81.5 / GRID), int(87.0 / GRID)
        in6_mask = self.in6_island_mask

        heappop = heapq.heappop
        heappush = heapq.heappush
        heap: list[tuple[float, float, int]] = []
        src_set = set(src_cells)
        for si in src_cells:
            if si in dst_set:
                sl = si // NXY
                srem = si - sl * NXY
                return [(sl, srem % NX, srem // NX)]
            vstamp[si] = stamp
            gcost[si] = 0.0
            pidx[si] = -1
            sl = si // NXY
            srem = si - sl * NXY
            sy = srem // NX
            sx = srem - sy * NX
            hx = (min_tx - sx) if sx < min_tx else ((sx - max_tx) if sx > max_tx else 0)
            hy = (min_ty - sy) if sy < min_ty else ((sy - max_ty) if sy > max_ty else 0)
            heappush(heap, (wh * (hx + hy), 0.0, si))

        expansions = 0
        nx_lim = NX
        nxy_lim = NXY
        near_r = 12 if stride >= 2 else 4

        while heap:
            _, pop_g, cur = heappop(heap)
            if cstamp[cur] == stamp:
                continue
            cstamp[cur] = stamp
            if cur in dst_set:
                path: list[tuple[int, int, int]] = []
                node = cur
                while node != -1:
                    l = node // nxy_lim
                    rem = node - l * nxy_lim
                    y = rem // nx_lim
                    x = rem - y * nx_lim
                    path.append((l, x, y))
                    node = pidx[node]
                path.reverse()
                return path

            expansions += 1
            if expansions > max_exp:
                return None

            cg = pop_g
            l = cur // nxy_lim
            rem = cur - l * nxy_lim
            y = rem // nx_lim
            x = rem - y * nx_lim
            cx_cost, cy_cost = layer_costs[l]
            base_l = l * nxy_lim

            hx0 = (min_tx - x) if x < min_tx else ((x - max_tx) if x > max_tx else 0)
            hy0 = (min_ty - y) if y < min_ty else ((y - max_ty) if y > max_ty else 0)
            st_step = 1 if (stride == 1 or (hx0 + hy0) <= near_r or cur in src_set) else stride

            # Octilinear 8-direction moves (45-deg diagonals on st_step == 1 near pads/vias; fast 4-dir on stride >= 2!)
            diag_c = 0.7071 * (cx_cost + cy_cost)
            dirs = (
                ((1, 0, cx_cost), (-1, 0, cx_cost), (0, 1, cy_cost), (0, -1, cy_cost),
                 (1, 1, diag_c), (1, -1, diag_c), (-1, 1, diag_c), (-1, -1, diag_c))
                if st_step == 1 else
                ((1, 0, cx_cost), (-1, 0, cx_cost), (0, 1, cy_cost), (0, -1, cy_cost))
            )
            for dx0, dy0, step_c in dirs:
                nx = x + dx0 * st_step
                ny = y + dy0 * st_step
                if nx < 2 or nx >= nx_lim - 2 or ny < 2 or ny >= NY - 2:
                    continue
                # Hard Quiet SE Audiophile Bay barrier + In6.Cu compact power-island barrier (0 island slicing!)
                if l == 4:
                    if in6_mask[ny * nx_lim + nx]:
                        continue
                    if (not is_aud) and nx >= bay_x0 and ny >= bay_y0:
                        if not (touches_u100 and nx <= u100_x1 and ny <= u100_y1):
                            continue
                ni = base_l + ny * nx_lim + nx
                if ni not in dst_set:
                    st = spn[ni]
                    if st != 0 and st != net_id:
                        continue
                    if allow_sharing and ln is not None and ln[ni] not in (0, net_id):
                        continue
                    if extra_blocked and ni in extra_blocked:
                        continue
                    # For 45-degree diagonal moves, verify both corner cells clear static/dynamic obstacles so we don't clip corners!
                    if dx0 != 0 and dy0 != 0:
                        if l == 4 and (in6_mask[y * nx_lim + (x + dx0)] or in6_mask[(y + dy0) * nx_lim + x]):
                            continue
                        c1 = base_l + y * nx_lim + (x + dx0)
                        c2 = base_l + (y + dy0) * nx_lim + x
                        if spn[c1] not in (0, net_id) or spn[c2] not in (0, net_id):
                            continue
                        if not allow_sharing and (dn[c1] not in (0, net_id) or dn[c2] not in (0, net_id)):
                            continue
                        if allow_sharing and ln is not None and (ln[c1] not in (0, net_id) or ln[c2] not in (0, net_id)):
                            continue
                    if st_step > 1:
                        mid_ok = True
                        for k_m in range(1, st_step):
                            mx_k, my_k = x + dx0 * k_m, y + dy0 * k_m
                            if l == 4 and in6_mask[my_k * nx_lim + mx_k]:
                                mid_ok = False
                                break
                            mi = base_l + my_k * nx_lim + mx_k
                            if spn[mi] not in (0, net_id) or (extra_blocked and mi in extra_blocked):
                                mid_ok = False
                                break
                            if allow_sharing and ln is not None and ln[mi] not in (0, net_id):
                                mid_ok = False
                                break
                            if dn[mi] not in (0, net_id) and not allow_sharing:
                                mid_ok = False
                                break
                        if not mid_ok:
                            continue
                    d = dn[ni]
                    pen = hcost[ni]
                    if d != 0 and d != net_id:
                        if not allow_sharing:
                            continue
                        pen += 4.0 + 3.0 * dc[ni]
                else:
                    pen = 0.0

                ng = cg + step_c * st_step + pen
                if vstamp[ni] != stamp or ng + 1e-6 < gcost[ni]:
                    vstamp[ni] = stamp
                    gcost[ni] = ng
                    pidx[ni] = cur
                    hx = (min_tx - nx) if nx < min_tx else ((nx - max_tx) if nx > max_tx else 0)
                    hy = (min_ty - ny) if ny < min_ty else ((ny - max_ty) if ny > max_ty else 0)
                    heappush(heap, (ng + wh * (hx + hy + (0.0 if (dst_layers_mask & (1 << l)) else via_cost)), ng, ni))

            if (stride >= 2) or (((x + y) & 1) == 0) or ((hx0 + hy0) <= 6) or (cur in src_set):
                vi_xy = y * nx_lim + x
                sv = svn[vi_xy]
                if sv == 0 or sv == net_id:
                    if allow_sharing and lvn is not None and lvn[vi_xy] not in (0, net_id):
                        pass
                    else:
                        dv = dvn[vi_xy]
                        if dv == 0 or dv == net_id or allow_sharing:
                            cached = via_ok_cache.get(vi_xy)
                            if cached is None:
                                cached = self.exact_via_ok(x * GRID, y * GRID, vdiam_v, vdrill_v, net_id, allow_in_pad=(cur in src_set), locked_only=allow_sharing)
                                via_ok_cache[vi_xy] = cached
                            if cached:
                                v_pen = via_cost + (8.0 if (dv != 0 and dv != net_id) else 0.0)
                                for nl in range(NL):
                                    if nl == l:
                                        continue
                                    if nl == 4 and (is_in6_pwr or in6_mask[vi_xy]):
                                        continue
                                    if nl == 4 and (not is_aud) and x >= bay_x0 and y >= bay_y0:
                                        if not (touches_u100 and x <= u100_x1 and y <= u100_y1):
                                            continue
                                    ni = nl * nxy_lim + vi_xy
                                    if ni not in dst_set and extra_blocked and ni in extra_blocked:
                                        continue
                                    if ni not in dst_set and allow_sharing and ln is not None and ln[ni] not in (0, net_id):
                                        continue
                                    ng = cg + v_pen + hcost[ni]
                                    if vstamp[ni] != stamp or ng + 1e-6 < gcost[ni]:
                                        vstamp[ni] = stamp
                                        gcost[ni] = ng
                                        pidx[ni] = cur
                                        heappush(heap, (ng + wh * (hx0 + hy0 + (0.0 if (dst_layers_mask & (1 << nl)) else via_cost)), ng, ni))
        return None

    def _bridge_components_multi(self, nid: int, x0: float, y0: float, x1: float, y1: float,
                                 width: float, allow_ripup: bool = False, batch_shove: bool = False,
                                 victim_mode: bool = False, seed_l0: int = -1, seed_l1: int = -1) -> int | None:
        """Connect the entire connected component at (x0,y0) to the component at (x1,y1) using small-side-first multi-target A*."""
        dyn_u = self._locked_net if allow_ripup else None
        raw_a, term_a = self._collect_component_terminals(nid, x0, y0, width, use_plane=False, seed_layer=seed_l0, dyn_arr=dyn_u, locked_only_check=allow_ripup)
        raw_b, term_b = self._collect_component_terminals(nid, x1, y1, width, use_plane=False, seed_layer=seed_l1, dyn_arr=dyn_u, locked_only_check=allow_ripup)

        # If physical union-find still overlapped due to tolerance, route directly between layer-disjoint seed neighborhoods!
        if set(term_a.keys()) & set(term_b.keys()):
            term_a = {}
            term_b = {}
            l_a_set = (seed_l0,) if seed_l0 >= 0 else range(NL)
            l_b_set = (seed_l1,) if seed_l1 >= 0 else range(NL)
            if seed_l0 >= 0 and seed_l0 == seed_l1:
                l_b_set = tuple(l for l in range(NL) if l != seed_l0)
            for sx_s, sy_s, l_set, tmap in ((x0, y0, l_a_set, term_a), (x1, y1, l_b_set, term_b)):
                gx0, gy0 = int(round(sx_s / GRID)), int(round(sy_s / GRID))
                for l in l_set:
                    for ox in range(-2, 3):
                        for oy in range(-2, 3):
                            gx, gy = gx0 + ox, gy0 + oy
                            if 2 <= gx < NX - 2 and 2 <= gy < NY - 2:
                                idx = l * NXY + gy * NX + gx
                                if idx not in term_a and self.static_pad_net[idx] in (0, nid):
                                    tx, ty = gx * GRID, gy * GRID
                                    tmap[idx] = (l, sx_s, sy_s, tx, ty, min(width, 0.10)) if math.hypot(tx - sx_s, ty - sy_s) > 1e-4 else None
            raw_a = [(seed_l0 if seed_l0 >= 0 else 0, x0, y0)]
            raw_b = [(seed_l1 if seed_l1 >= 0 else 0, x1, y1)]

        # 1. Fast direct short-hop check (<= 2.5 mm on same layer, e.g. adjacent U213 pads 22-23!)
        short_w = min(width, 0.10)
        for la, ax, ay in raw_a:
            for lb, bx, by in raw_b:
                if la == lb and 1e-4 < math.hypot(bx - ax, by - ay) <= 2.5:
                    if self.exact_seg_ok(la, ax, ay, bx, by, short_w, nid):
                        return self.commit_route(nid, [(la, ax, ay, bx, by, short_w)], [], locked=False)
                    for mx, my in ((ax, by), (bx, ay)):
                        if self.exact_seg_ok(la, ax, ay, mx, my, short_w, nid) and self.exact_seg_ok(la, mx, my, bx, by, short_w, nid):
                            return self.commit_route(nid, [(la, ax, ay, mx, my, short_w), (la, mx, my, bx, by, short_w)], [], locked=False)

        # ALWAYS search from SMALLER component -> LARGER component (36,000x faster when small side is boxed in!)
        hint_x, hint_y = x1, y1
        if len(term_a) > len(term_b):
            term_a, term_b = term_b, term_a
            raw_a, raw_b = raw_b, raw_a
            hint_x, hint_y = x0, y0
        t_hint = (int(round(hint_x / GRID)), int(round(hint_y / GRID)))

        src_cells = list(term_a.keys())
        dst_set = set(term_b.keys())
        if not src_cells or not dst_set:
            return None

        stage5_pf = getattr(self, "_stage5_pf", None)

        def _c11_top_pairs(s_list: list[int], d_set: set[int], limit: int = 3):
            if not s_list or not d_set:
                return []
            dec_s = []
            for ci in s_list:
                cl = ci // NXY
                cr = ci - cl * NXY
                dec_s.append((ci, cl, cr % NX, cr // NX))
            dec_d = []
            for di in d_set:
                dl = di // NXY
                dr = di - dl * NXY
                dec_d.append((di, dl, dr % NX, dr // NX))
            s_cx = sum(t[2] for t in dec_s) / len(dec_s)
            s_cy = sum(t[3] for t in dec_s) / len(dec_s)
            tx_h, ty_h = t_hint
            if len(dec_s) > 24:
                dec_s.sort(key=lambda t: abs(t[2] - tx_h) + abs(t[3] - ty_h))
                dec_s = dec_s[:24]
            if len(dec_d) > 24:
                dec_d.sort(key=lambda t: abs(t[2] - s_cx) + abs(t[3] - s_cy))
                dec_d = dec_d[:24]
            pairs = []
            for s_ci, sl, sx, sy in dec_s:
                for d_ci, dl, dx, dy in dec_d:
                    d_m = abs(sx - dx) + abs(sy - dy) + (8 if sl != dl else 0)
                    pairs.append((d_m, (sl, sx, sy), (dl, dx, dy)))
            pairs.sort(key=lambda p: p[0])
            out_p = []
            seen_p = set()
            for _, st_t, dt_t in pairs:
                key_p = (st_t, dt_t)
                if key_p not in seen_p:
                    seen_p.add(key_p)
                    out_p.append(key_p)
                    if len(out_p) >= limit:
                        break
            return out_p

        if not allow_ripup:
            # Filter out src/dst stubs that fail exact_seg_ok right now
            clean_src = [c for c in src_cells if term_a[c] is None or self.exact_seg_ok(*term_a[c], nid)]
            clean_dst = {c for c in dst_set if term_b[c] is None or self.exact_seg_ok(*term_b[c], nid)}
            if not clean_src or not clean_dst:
                return None
            if stage5_pf is not None:
                extra_blocked_c11: set[int] = set()
                c11_strides = (2, 1)
                c11_exp = 65_000 if victim_mode else 120_000
                rev_hint = (int(round((x0 if hint_x == x1 else x1) / GRID)), int(round((y0 if hint_y == y1 else y1) / GRID)))
                for st_c in c11_strides:
                    for _att in range(2):
                        path = stage5_pf.solve_multi(
                            nid, clean_src, clean_dst, (0, 1, 2, 3, 4),
                            0.0, False, st_c, False, c11_exp,
                            0.25, 0.15, False, target_hint=t_hint, extra_blocked=extra_blocked_c11,
                        )
                        if path is None and (not victim_mode) and st_c <= 2:
                            path_rev = stage5_pf.solve_multi(
                                nid, list(clean_dst), set(clean_src), (0, 1, 2, 3, 4),
                                0.0, False, st_c, False, c11_exp,
                                0.25, 0.15, False, target_hint=rev_hint, extra_blocked=extra_blocked_c11,
                            )
                            if path_rev is not None:
                                path_rev.reverse()
                                path = path_rev
                        if path is None:
                            break
                        s_idx = path[0][0] * NXY + path[0][2] * NX + path[0][1]
                        e_idx = path[-1][0] * NXY + path[-1][2] * NX + path[-1][1]
                        st_a = [term_a[s_idx]] if term_a.get(s_idx) is not None else []
                        st_b = [term_b[e_idx]] if term_b.get(e_idx) is not None else []
                        segs, vias = self._compress_path(path, width, 0.25, 0.15)
                        all_segs = st_a + segs + st_b
                        bad = False
                        for vx, vy, vd, vdr in vias:
                            is_src_v = math.hypot(vx - path[0][1] * GRID, vy - path[0][2] * GRID) < 0.05
                            if not self.exact_via_ok(vx, vy, vd, vdr, nid, allow_in_pad=is_src_v):
                                gx, gy = int(round(vx / GRID)), int(round(vy / GRID))
                                for l in range(NL):
                                    for ox in (-2, -1, 0, 1, 2):
                                        for oy in (-2, -1, 0, 1, 2):
                                            if 0 <= gx + ox < NX and 0 <= gy + oy < NY:
                                                extra_blocked_c11.add(l * NXY + (gy + oy) * NX + (gx + ox))
                                bad = True
                                break
                        if bad:
                            continue
                        for l, sx0, sy0, sx1, sy1, sw in all_segs:
                            if math.hypot(sx1 - sx0, sy1 - sy0) < 1e-4:
                                continue
                            ok_s, _, col_x, col_y = self.exact_seg_ok(l, sx0, sy0, sx1, sy1, sw, nid, return_blocker=True)
                            if not ok_s:
                                dx_s, dy_s = sx1 - sx0, sy1 - sy0
                                l2 = dx_s * dx_s + dy_s * dy_s
                                tp = max(0.0, min(1.0, ((col_x - sx0) * dx_s + (col_y - sy0) * dy_s) / l2)) if l2 > 1e-12 else 0.5
                                mx = int(round((sx0 + tp * dx_s) / GRID))
                                my = int(round((sy0 + tp * dy_s) / GRID))
                                for ox in (-2, -1, 0, 1, 2):
                                    for oy in (-2, -1, 0, 1, 2):
                                        if 0 <= mx + ox < NX and 0 <= my + oy < NY:
                                            extra_blocked_c11.add(l * NXY + (my + oy) * NX + (mx + ox))
                                bad = True
                                break
                        if not bad and (all_segs or vias):
                            return self.commit_route(nid, all_segs, vias, locked=False)
                return None
            for stride, max_exp, max_att in ((4, 14_000, 2), (2, 22_000, 2), (1, 14_000, 1)):
                extra_blocked = set()
                for _ in range(max_att):
                    path = self._astar_multi(nid, clean_src, clean_dst, allow_sharing=False,
                                             extra_blocked=extra_blocked, stride=stride, max_exp=max_exp,
                                             target_hint=t_hint)
                    if path is None and stride <= 2:
                        # Try reverse direction (B -> A) in case dst had an escaped outer tip while src aimed at an inner pad!
                        rev_hint = (int(round((x0 if hint_x == x1 else x1) / GRID)), int(round((y0 if hint_y == y1 else y1) / GRID)))
                        path_rev = self._astar_multi(nid, list(clean_dst), set(clean_src), allow_sharing=False,
                                                     extra_blocked=extra_blocked, stride=stride, max_exp=max_exp,
                                                     target_hint=rev_hint)
                        if path_rev is not None:
                            path_rev.reverse()
                            path = path_rev
                    if path is None:
                        break
                    s_idx = path[0][0] * NXY + path[0][2] * NX + path[0][1]
                    e_idx = path[-1][0] * NXY + path[-1][2] * NX + path[-1][1]
                    st_a = [term_a[s_idx]] if term_a.get(s_idx) is not None else []
                    st_b = [term_b[e_idx]] if term_b.get(e_idx) is not None else []
                    segs, vias = self._compress_path(path, width, 0.25, 0.15)
                    all_segs = st_a + segs + st_b

                    bad = False
                    for vx, vy, vd, vdr in vias:
                        is_src_v = math.hypot(vx - path[0][1] * GRID, vy - path[0][2] * GRID) < 0.05
                        if not self.exact_via_ok(vx, vy, vd, vdr, nid, allow_in_pad=is_src_v):
                            gx, gy = int(round(vx / GRID)), int(round(vy / GRID))
                            for l in range(NL):
                                for ox in (-2, -1, 0, 1, 2):
                                    for oy in (-2, -1, 0, 1, 2):
                                        if 0 <= gx + ox < NX and 0 <= gy + oy < NY:
                                            extra_blocked.add(l * NXY + (gy + oy) * NX + (gx + ox))
                            bad = True
                            break
                    if bad:
                        continue
                    for l, sx0, sy0, sx1, sy1, sw in all_segs:
                        if math.hypot(sx1 - sx0, sy1 - sy0) < 1e-4:
                            continue
                        ok_s, _, col_x, col_y = self.exact_seg_ok(l, sx0, sy0, sx1, sy1, sw, nid, return_blocker=True)
                        if not ok_s:
                            dx_s, dy_s = sx1 - sx0, sy1 - sy0
                            l2 = dx_s * dx_s + dy_s * dy_s
                            tp = max(0.0, min(1.0, ((col_x - sx0) * dx_s + (col_y - sy0) * dy_s) / l2)) if l2 > 1e-12 else 0.5
                            mx = int(round((sx0 + tp * dx_s) / GRID))
                            my = int(round((sy0 + tp * dy_s) / GRID))
                            for ox in (-2, -1, 0, 1, 2):
                                for oy in (-2, -1, 0, 1, 2):
                                    if 0 <= mx + ox < NX and 0 <= my + oy < NY:
                                        extra_blocked.add(l * NXY + (my + oy) * NX + (mx + ox))
                            bad = True
                            break
                    if not bad:
                        return self.commit_route(nid, all_segs, vias, locked=False)
            return None

        # PathFinder fine-grained rip-up of BOTH blocking segments AND blocking vias!
        extra_blocked = set()
        path = None
        if stage5_pf is not None:
            for p_try, st_c, enf_d, m_exp in ((4.0, 4, False, 120_000), (4.0, 2, False, 140_000), (0.5, 2, False, 200_000), (0.5, 1, False, 200_000)):
                path = stage5_pf.solve_multi(
                    nid, src_cells, dst_set, (0, 1, 2, 3, 4),
                    p_try, True, st_c, enf_d, m_exp,
                    0.25, 0.15, False, target_hint=t_hint, extra_blocked=extra_blocked,
                )
                if path is not None:
                    break
        else:
            path = self._astar_multi(nid, src_cells, dst_set, allow_sharing=True,
                                     extra_blocked=extra_blocked, stride=4, max_exp=14_000,
                                     target_hint=t_hint)
            if path is None:
                path = self._astar_multi(nid, src_cells, dst_set, allow_sharing=True,
                                         extra_blocked=extra_blocked, stride=2, max_exp=18_000,
                                         target_hint=t_hint)
            if path is None:
                path = self._astar_multi(nid, src_cells, dst_set, allow_sharing=True,
                                         extra_blocked=extra_blocked, stride=1, max_exp=12_000,
                                         target_hint=t_hint)
        if path is None:
            return None
        s_idx = path[0][0] * NXY + path[0][2] * NX + path[0][1]
        e_idx = path[-1][0] * NXY + path[-1][2] * NX + path[-1][1]
        st_a = [term_a[s_idx]] if term_a.get(s_idx) is not None else []
        st_b = [term_b[e_idx]] if term_b.get(e_idx) is not None else []
        segs, vias = self._compress_path(path, width, 0.25, 0.15)
        blockers: set[int] = set()
        # Collect ALL blocking unlocked segments AND vias along stubs + segs + vias!
        for l, sx0, sy0, sx1, sy1, sw in st_a + segs + st_b:
            if math.hypot(sx1 - sx0, sy1 - sy0) < 1e-4:
                continue
            hw = sw * 0.5
            bx0, bx1 = int(math.floor(min(sx0, sx1) - 0.6)), int(math.floor(max(sx0, sx1) + 0.6))
            by0, by1 = int(math.floor(min(sy0, sy1) - 0.6)), int(math.floor(max(sy0, sy1) + 0.6))
            bkt = self.seg_buckets[l]
            for bx in range(bx0, bx1 + 1):
                for by in range(by0, by1 + 1):
                    for sid in bkt.get((bx, by), ()):
                        so = self.segs.get(sid)
                        if so and so.net_id != nid and not so.fixed and so.route_id > 0:
                            if dist_seg_seg(sx0, sy0, sx1, sy1, so.x0, so.y0, so.x1, so.y1) < hw + so.width * 0.5 + self._clr_between(nid, so.net_id):
                                blockers.add(so.route_id)
                    for vid in self.via_buckets.get((bx, by), ()):
                        vo = self.vias.get(vid)
                        if vo and vo.net_id != nid and not vo.fixed and vo.route_id > 0:
                            req = max(vo.diam * 0.5 + hw + self._clr_between(nid, vo.net_id), vo.drill * 0.5 + hw + MIN_H2C)
                            if dist_pt_seg(vo.x, vo.y, sx0, sy0, sx1, sy1) < req:
                                blockers.add(vo.route_id)
        for vx, vy, vd, vdr in vias:
            bx0, bx1 = int(math.floor(vx - 0.6)), int(math.floor(vx + 0.6))
            by0, by1 = int(math.floor(vy - 0.6)), int(math.floor(vy + 0.6))
            for bx in range(bx0, bx1 + 1):
                for by in range(by0, by1 + 1):
                    for vid in self.via_buckets.get((bx, by), ()):
                        vo = self.vias.get(vid)
                        if vo and vo.net_id != nid and not vo.fixed and vo.route_id > 0:
                            if math.hypot(vx - vo.x, vy - vo.y) < max((vd + vo.diam) * 0.5 + MIN_SPACE, (vdr + vo.drill) * 0.5 + MIN_H2H):
                                blockers.add(vo.route_id)
                    for ol in range(NL):
                        for sid in self.seg_buckets[ol].get((bx, by), ()):
                            so = self.segs.get(sid)
                            if so and so.net_id != nid and not so.fixed and so.route_id > 0:
                                req = max(vd * 0.5 + so.width * 0.5 + self._clr_between(nid, so.net_id), vdr * 0.5 + so.width * 0.5 + MIN_H2C)
                                if dist_pt_seg(vx, vy, so.x0, so.y0, so.x1, so.y1) < req:
                                    blockers.add(so.route_id)

        # Prefer shoving segment routes before single-via routes; NEVER leave partial unlocked blockers unripped!
        max_rip = 28 if batch_shove else 20
        rippable = [br for br in blockers if br in self.routes and not self.routes[br][3]]
        if not rippable or (len(blockers) - len(rippable)) > 2 or len(rippable) > max_rip:
            return None
        rippable.sort(key=lambda br: 1 if not self.routes[br][1] else 0)

        # Snapshot ripped branches + their true endpoints (including multi-layer arms of ripped vias!)
        saved = []
        ripped_pairs: list[tuple[int, float, float, float, float]] = []
        for br in rippable:
            rnid, sids, vids, locked = self.routes[br]
            s_snap = [(self.segs[s].layer, self.segs[s].x0, self.segs[s].y0, self.segs[s].x1, self.segs[s].y1, self.segs[s].width) for s in sids if s in self.segs]
            v_snap = [(self.vias[v].x, self.vias[v].y, self.vias[v].diam, self.vias[v].drill) for v in vids if v in self.vias]
            saved.append((rnid, s_snap, v_snap, locked))
            if s_snap:
                deg_s: dict[tuple[int, int, int], list[tuple[float, float]]] = defaultdict(list)
                for sl_s, sx0, sy0, sx1, sy1, _ in s_snap:
                    deg_s[(sl_s, int(round(sx0 * 50)), int(round(sy0 * 50)))].append((sx0, sy0))
                    deg_s[(sl_s, int(round(sx1 * 50)), int(round(sy1 * 50)))].append((sx1, sy1))
                eps = [pts[0] for pts in deg_s.values() if len(pts) == 1]
                if len(eps) >= 2:
                    for ep_i in range(1, min(len(eps), 3)):
                        ripped_pairs.append((rnid, eps[0][0], eps[0][1], eps[ep_i][0], eps[ep_i][1]))
                else:
                    ripped_pairs.append((rnid, s_snap[0][1], s_snap[0][2], s_snap[-1][3], s_snap[-1][4]))
            elif v_snap:
                vx0, vy0, vdm, _ = v_snap[0]
                # Find distinct segments/pads meeting at this via across layers so reconnect uses real endpoints!
                arms: list[tuple[int, float, float]] = []
                for s_id in self.segs_by_net.get(rnid, ()):
                    so = self.segs.get(s_id)
                    if so is not None and dist_pt_seg(vx0, vy0, so.x0, so.y0, so.x1, so.y1) <= (vdm + so.width) * 0.5 + 0.05:
                        fx_a, fy_a = (so.x1, so.y1) if math.hypot(so.x0 - vx0, so.y0 - vy0) < math.hypot(so.x1 - vx0, so.y1 - vy0) else (so.x0, so.y0)
                        arms.append((so.layer, fx_a, fy_a))
                for po in self.pads_by_net.get(rnid, ()):
                    if dist_pt_pad_copper(vx0, vy0, po) <= vdm * 0.5 + 0.05:
                        arms.append((0 if (po.layer_mask & 1) else 3, po.x, po.y))
                if len(arms) >= 2:
                    ripped_pairs.append((rnid, arms[0][1], arms[0][2], arms[1][1], arms[1][2]))
                else:
                    ripped_pairs.append((rnid, vx0, vy0, vx0 + 0.125, vy0))
            self.ripup_route(br)

        # Fast direct commit of the exact path we just found (0.001s!), falling back to fresh strict A* if needed!
        all_direct = st_a + segs + st_b
        direct_ok = True
        for vx, vy, vd, vdr in vias:
            is_src_v = math.hypot(vx - path[0][1] * GRID, vy - path[0][2] * GRID) < 0.05
            if not self.exact_via_ok(vx, vy, vd, vdr, nid, allow_in_pad=is_src_v):
                direct_ok = False
                break
        if direct_ok:
            for l, sx0, sy0, sx1, sy1, sw in all_direct:
                if math.hypot(sx1 - sx0, sy1 - sy0) > 1e-4 and not self.exact_seg_ok(l, sx0, sy0, sx1, sy1, sw, nid):
                    direct_ok = False
                    break
        if direct_ok:
            new_rid = self.commit_route(nid, all_direct, vias, locked=False)
        else:
            new_rid = self._bridge_components_multi(nid, x0, y0, x1, y1, width, allow_ripup=False)

        if new_rid is None:
            for rnid, s_snap, v_snap, locked in saved:
                self.commit_route(rnid, s_snap, v_snap, locked=locked)
            return None

        # Escalate history along contested path so shoved branches detour cleanly!
        pf5_pair = getattr(self, "_stage5_pf_hist", None)
        for l, gx, gy in path:
            self.hist_cost[l * NXY + gy * NX + gx] += 6.0
            if pf5_pair is not None:
                pf5_pair[0][l * NXY + gy * NX + gx] += 6.0
                pf5_pair[1][gy * NX + gx] += 4.0

        if batch_shove:
            # Negotiated PathFinder wave: keep new_rid & queue local victim pairs for fast strict reroute!
            if not hasattr(self, "_pending_reroute_pairs"):
                self._pending_reroute_pairs = []
            self._pending_reroute_pairs.extend(ripped_pairs)
            self.stats["stage4_ripups"] += len(saved)
            return new_rid

        # Atomic Phase B (batch_shove=False): immediately reconnect EVERY ripped branch endpoint pair strictly!
        rerouted_rids: list[int] = []
        all_ok = True
        for rnid, ax_r, ay_r, bx_r, by_r in ripped_pairs:
            rr = self._bridge_components_multi(rnid, ax_r, ay_r, bx_r, by_r, min(self.net_width.get(rnid, 0.12), 0.10), allow_ripup=False, victim_mode=True)
            if rr is None:
                all_ok = False
                break
            rerouted_rids.append(rr)

        if not all_ok:
            self.ripup_route(new_rid)
            for rr in rerouted_rids:
                self.ripup_route(rr)
            for rnid, s_snap, v_snap, locked in saved:
                self.commit_route(rnid, s_snap, v_snap, locked=locked)
            return None

        self.stats["stage4_ripups"] += len(saved)
        return new_rid

    def _transactional_ripup_bridge(self, net_id: int, end_a, end_b, width: float) -> int | None:
        """Rip up 1-3 blocking unlocked routes, route net_id, and re-route EVERY ripped net. Rollback if any fails!"""
        if isinstance(end_a, PadInfo):
            ta = self._pad_entry_terminal(end_a, net_id, width, (0, 1, 2, 3))
            if ta is None:
                return None
            src, stubs_a = (ta[0], ta[1], ta[2]), ta[3]
        else:
            src = (end_a[0], int(round(end_a[1] / GRID)), int(round(end_a[2] / GRID)))
            stubs_a = [(end_a[0], end_a[1], end_a[2], src[1] * GRID, src[2] * GRID, width)]
        if isinstance(end_b, PadInfo):
            tb = self._pad_entry_terminal(end_b, net_id, width, (0, 1, 2, 3))
            if tb is None:
                return None
            dst, stubs_b = (tb[0], tb[1], tb[2]), tb[3]
        else:
            dst = (end_b[0], int(round(end_b[1] / GRID)), int(round(end_b[2] / GRID)))
            stubs_b = [(end_b[0], end_b[1], end_b[2], dst[1] * GRID, dst[2] * GRID, width)]

        path = self._astar_3d(net_id, src, dst, allowed_layers=(0, 1, 2, 3), allow_sharing=True,
                              bbox_margin_mm=60.0, enforce_domain=False, stride=2, max_exp_override=28_000)
        if path is None:
            return None
        segs, _ = self._compress_path(path, width, 0.25, 0.15)
        blockers: set[int] = set()
        for l, x0, y0, x1, y1, w in stubs_a + segs + stubs_b:
            if math.hypot(x1 - x0, y1 - y0) < 1e-4:
                continue
            hw = w * 0.5
            bx0, bx1 = int(math.floor(min(x0, x1) - 0.5)), int(math.floor(max(x0, x1) + 0.5))
            by0, by1 = int(math.floor(min(y0, y1) - 0.5)), int(math.floor(max(y0, y1) + 0.5))
            bkt = self.seg_buckets[l]
            for bx in range(bx0, bx1 + 1):
                for by in range(by0, by1 + 1):
                    for sid in bkt.get((bx, by), ()):
                        so = self.segs.get(sid)
                        if so and so.net_id != net_id and not so.fixed and so.route_id > 0:
                            if dist_seg_seg(x0, y0, x1, y1, so.x0, so.y0, so.x1, so.y1) < hw + so.width * 0.5 + self._clr_between(net_id, so.net_id):
                                blockers.add(so.route_id)
        rippable = [br for br in blockers if br in self.routes and not self.routes[br][3]][:3]
        if not rippable:
            return None

        # Snapshot ripped routes for atomic rollback
        saved = []
        ripped_nids = []
        for br in rippable:
            rnid, sids, vids, locked = self.routes[br]
            s_snap = [(self.segs[s].layer, self.segs[s].x0, self.segs[s].y0, self.segs[s].x1, self.segs[s].y1, self.segs[s].width) for s in sids if s in self.segs]
            v_snap = [(self.vias[v].x, self.vias[v].y, self.vias[v].diam, self.vias[v].drill) for v in vids if v in self.vias]
            saved.append((rnid, s_snap, v_snap, locked))
            ripped_nids.append(rnid)
            self.ripup_route(br)

        new_rid = self.route_edge_exact(net_id, end_a, end_b, width, allowed_layers=(0, 1, 2, 3), locked=False, allow_ripup=False, enforce_domain=False, deep_mode=True)
        if new_rid is None:
            # Rollback!
            for rnid, s_snap, v_snap, locked in saved:
                self.commit_route(rnid, s_snap, v_snap, locked=locked)
            return None

        # Immediately re-route EVERY ripped net without further ripups
        new_rids_rerouted: list[int] = []
        all_ok = True
        for rnid in set(ripped_nids):
            self._rebuild_uf_for_net(rnid)
            before_rids = set(self.routes.keys())
            self._route_net_mst(rnid, allowed_layers=(0, 1, 2, 3), locked=False, allow_ripup=False, enforce_domain=False)
            new_rids_rerouted.extend(r for r in self.routes if r not in before_rids)
            ps = self.pads_by_net.get(rnid, [])
            if len({self._uf_find(rnid, p.idx) for p in ps}) > 1:
                all_ok = False
                break

        if not all_ok:
            # Atomic rollback: undo new_rid and any partial reroutes, restore original routes!
            self.ripup_route(new_rid)
            for rr in new_rids_rerouted:
                self.ripup_route(rr)
            for rnid, s_snap, v_snap, locked in saved:
                self.commit_route(rnid, s_snap, v_snap, locked=locked)
            return None

        self.stats["stage4_ripups"] += len(rippable)
        return new_rid

    def _find_nearest_pad(self, x: float, y: float, net_id: int = 0) -> PadInfo | None:
        bx, by = int(math.floor(x)), int(math.floor(y))
        best = None
        best_d = 2.0
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for p in self.pad_buckets.get((bx + dx, by + dy), ()):
                    if net_id > 0 and p.net_id != net_id:
                        continue
                    d = math.hypot(p.x - x, p.y - y)
                    if d < best_d:
                        best_d = d
                        best = p
        return best


# ---------------------------------------------------------------------------
# Stackup restore, DRC runner & path scrubber
# ---------------------------------------------------------------------------

def patch_stackup(pcb_path: pathlib.Path) -> None:
    txt = pcb_path.read_text(encoding="utf-8")
    new_txt, n = re.subn(r"\t\t\(stackup\b.*?\n\t\t\)", JLC08161H_STACKUP, txt, count=1, flags=re.S)
    if n == 0:
        new_txt, n = re.subn(r"(\t\t\(pcbplotparams\b)", JLC08161H_STACKUP + "\n\\1", txt, count=1)
        if n == 0:
            raise RuntimeError("Could not find (stackup ...) or (pcbplotparams ...) block in .kicad_pcb")
    # Ensure exact KiCad 10 schematic parity on sheet names containing '/' and ki_fp_filters properties
    new_txt = new_txt.replace("I/V LPF", "I{slash}V LPF").replace("Wi-Fi 6 / BLE Radio", "Wi-Fi 6 {slash} BLE Radio")
    ki_fp_refs = {
        "R94": "R_*", "R95": "R_*", "R1": "R_*", "R2": "R_*", "R3": "R_*",
        "R4": "R_*", "R5": "R_*", "R43": "R_*", "J1": "PinHeader?2x05?P1.27mm*",
    }
    for ref_k, fval in ki_fp_refs.items():
        if f'(property "Reference" "{ref_k}"' in new_txt:
            idx = new_txt.find(f'(property "Reference" "{ref_k}"')
            snippet = new_txt[idx:idx + 2500]
            if '"ki_fp_filters"' not in snippet:
                import uuid as _uuid
                u_str = str(_uuid.uuid5(_uuid.NAMESPACE_DNS, f"ra8.ki_fp_filters.{ref_k}"))
                pat = r'(\(property "Reference" "' + re.escape(ref_k) + r'".*?\n\t\t\))'
                rep = (
                    f'\\1\n\t\t(property "ki_fp_filters" "{fval}"\n'
                    f'\t\t\t(at 0 0 0)\n\t\t\t(layer "F.SilkS")\n\t\t\t(hide yes)\n'
                    f'\t\t\t(uuid "{u_str}")\n'
                    f'\t\t\t(effects (font (size 1.27 1.27) (thickness 0.15)))\n\t\t)'
                )
                new_txt = re.sub(pat, rep, new_txt, count=1, flags=re.S)
    pcb_path.write_text(new_txt, encoding="utf-8")


def scrub_paths(json_path: pathlib.Path) -> None:
    txt = json_path.read_text(encoding="utf-8")
    repo_fwd = str(REPO).replace("\\", "/")
    repo_back = str(REPO).replace("\\", "\\\\")
    home_fwd = str(pathlib.Path.home()).replace("\\", "/")
    home_back = str(pathlib.Path.home()).replace("\\", "\\\\")
    for s in (str(REPO), repo_fwd, repo_back):
        txt = txt.replace(s, "REPO_ROOT")
    for s in (str(pathlib.Path.home()), home_fwd, home_back):
        txt = txt.replace(s, "HOME_DIR")
    json_path.write_text(txt, encoding="utf-8")


def run_drc(pcb_path: pathlib.Path, drc_path: pathlib.Path) -> dict:
    cmd = [
        str(KICAD_CLI),
        "pcb", "drc",
        "--format", "json",
        "--severity-all",
    ]
    if pcb_path.with_suffix(".kicad_sch").is_file():
        cmd.append("--schematic-parity")
    cmd.extend(["-o", str(drc_path), str(pcb_path)])
    subprocess.run(cmd, cwd=str(REPO), check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    scrub_paths(drc_path)
    return json.loads(drc_path.read_text(encoding="utf-8"))


def summarize_drc(drc: dict) -> dict:
    by_type: dict[str, int] = {}
    errors = 0
    warnings = 0
    for v in drc.get("violations", []):
        t = v.get("type", "unknown")
        by_type[t] = by_type.get(t, 0) + 1
        if v.get("severity") == "error":
            errors += 1
        elif v.get("severity") == "warning":
            warnings += 1
    return {
        "errors": errors,
        "warnings": warnings,
        "unconnected": len(drc.get("unconnected_items", [])),
        "schematic_parity": len(drc.get("schematic_parity", [])),
        "by_type": by_type,
    }


def main() -> int:
    import argparse
    import os
    t_start = time.time()
    parser = argparse.ArgumentParser(description="8-Layer PCB Router & DRC Self-Repair Engine")
    parser.add_argument("--input", default="", help="Base unrouted .kicad_pcb (defaults to PCB_BASE_UNROUTED / PCB_PATH)")
    parser.add_argument("--output", default="", help="Output routed .kicad_pcb (defaults to PCB_PATH)")
    parser.add_argument("--drc-out", default="", help="Output DRC JSON path (defaults to DRC_PATH)")
    parser.add_argument("--seed", type=int, default=0, help="PathFinder ordering/schedule seed (0=default)")
    parser.add_argument("--threads", type=int, default=8, help="Native Win32 worker threads for parallel PathFinder waves")
    parser.add_argument("--no-native", action="store_true", help="Disable C11 native PathFinder DLL acceleration")
    args, _unknown = parser.parse_known_args()

    out_pcb = pathlib.Path(args.output) if args.output else PCB_PATH
    out_drc = pathlib.Path(args.drc_out) if args.drc_out else DRC_PATH
    base_pcb = pathlib.Path(args.input) if args.input else pathlib.Path(os.environ.get("PCB_BASE_UNROUTED", str(out_pcb)))
    print(f"Loading base {base_pcb} -> out {out_pcb} (seed={args.seed}, threads={args.threads}) ...")
    base_bytes = base_pcb.read_bytes()
    board = pcbnew.LoadBoard(str(base_pcb))
    engine = PCBEngine(board, base_pcb_bytes=base_bytes)
    engine.use_native = (not args.no_native) and (os.environ.get("ROUTE_USE_NATIVE", "1") != "0")
    engine.native_threads = args.threads
    print(f"Loaded {len(engine.pads)} pads, {len(engine.vias)} pre-placed vias, "
          f"{sum(1 for ps in engine.pads_by_net.values() if len(ps) >= 2)} multi-pad nets.")

    ckpt_path = os.environ.get("PCB_ROUTER_CKPT", "")
    resume = os.environ.get("PCB_ROUTER_RESUME", "") == "1"
    polish = os.environ.get("PCB_ROUTER_POLISH", "") == "1"
    if polish:
        # Load existing routed tracks & vias directly from out_pcb and decompose each net into
        # fine-grained branch chains so transactional rip-up only disturbs 1 blocking branch at a time!
        routed_board = pcbnew.LoadBoard(str(out_pcb))
        out_vias_xy = {
            (round(trk.GetPosition().x / 1e6, 2), round(trk.GetPosition().y / 1e6, 2))
            for trk in routed_board.GetTracks()
            if trk.Type() == pcbnew.PCB_VIA_T
        }
        dead_base_vids = [
            vid for vid, vo in list(engine.vias.items())
            if vo.fixed and vo.route_id == -1 and (round(vo.x, 2), round(vo.y, 2)) not in out_vias_xy
        ]
        if dead_base_vids:
            for vid in dead_base_vids:
                engine._unregister_via(vid)
            engine._build_static_grids()
            print(f"  [Polish] Purged {len(dead_base_vids)} deleted base vias from static grids.")
        base_vias_xy = {(round(v.x, 3), round(v.y, 3)) for v in engine.vias.values()}
        segs_by_net_raw: dict[int, list[tuple[int, float, float, float, float, float]]] = defaultdict(list)
        vias_by_net_raw: dict[int, list[tuple[float, float, float, float]]] = defaultdict(list)
        for trk in routed_board.GetTracks():
            raw_n = trk.GetNetname()
            nid = engine.net_name_to_id.get(raw_n, 0)
            if nid <= 0:
                alt_n = raw_n.replace("I{slash}V LPF", "I/V LPF").replace("Wi-Fi 6 {slash} BLE Radio", "Wi-Fi 6 / BLE Radio")
                nid = engine.net_name_to_id.get(alt_n, 0)
            if nid <= 0:
                alt_n2 = raw_n.replace("I/V LPF", "I{slash}V LPF").replace("Wi-Fi 6 / BLE Radio", "Wi-Fi 6 {slash} BLE Radio")
                nid = engine.net_name_to_id.get(alt_n2, 0)
            if nid <= 0:
                continue
            if trk.Type() == pcbnew.PCB_VIA_T:
                vx, vy = trk.GetPosition().x / 1e6, trk.GetPosition().y / 1e6
                if (round(vx, 3), round(vy, 3)) in base_vias_xy:
                    continue
                vd = trk.GetWidth(pcbnew.F_Cu) / 1e6
                vdr = trk.GetDrillValue() / 1e6 if hasattr(trk, "GetDrillValue") else trk.GetDrill() / 1e6
                vias_by_net_raw[nid].append((vx, vy, vd, vdr))
            elif trk.Type() == pcbnew.PCB_TRACE_T:
                lid = LAYER_TO_IDX.get(trk.GetLayer(), -1)
                if lid < 0:
                    continue
                segs_by_net_raw[nid].append((
                    lid,
                    trk.GetStart().x / 1e6, trk.GetStart().y / 1e6,
                    trk.GetEnd().x / 1e6, trk.GetEnd().y / 1e6,
                    trk.GetWidth() / 1e6,
                ))

        # Group each net's segments into small contiguous chains (<= 8 segs per route_id)
        for nid in set(segs_by_net_raw.keys()) | set(vias_by_net_raw.keys()):
            s_list = segs_by_net_raw.get(nid, [])
            v_list = vias_by_net_raw.get(nid, [])
            # Build adjacency by quantized endpoint
            adj: dict[tuple[int, int, int], list[int]] = defaultdict(list)
            for idx_s, (l, x0, y0, x1, y1, w) in enumerate(s_list):
                k0 = (l, int(round(x0 * 100)), int(round(y0 * 100)))
                k1 = (l, int(round(x1 * 100)), int(round(y1 * 100)))
                adj[k0].append(idx_s)
                adj[k1].append(idx_s)
            used_s = [False] * len(s_list)
            for idx_s in range(len(s_list)):
                if used_s[idx_s]:
                    continue
                chain = [idx_s]
                used_s[idx_s] = True
                # Walk up to 5 connected degree-2 segments for surgical branch shoving
                q_c = [idx_s]
                while q_c and len(chain) < 5:
                    cur_s = q_c.pop()
                    l, x0, y0, x1, y1, _ = s_list[cur_s]
                    for kx, ky in ((int(round(x0 * 100)), int(round(y0 * 100))), (int(round(x1 * 100)), int(round(y1 * 100)))):
                        nbrs = adj[(l, kx, ky)]
                        if len(nbrs) == 2:
                            for nb in nbrs:
                                if not used_s[nb]:
                                    used_s[nb] = True
                                    chain.append(nb)
                                    q_c.append(nb)
                # Keep only critical diff pairs/clocks locked on traces; keep strict U1 interior/GND/IN6 vias locked!
                nname_c = engine.net_id_to_name.get(nid, "")
                is_crit_pair = (not is_epd_hv_net(nname_c)) and (
                    engine.net_is_analog_audio.get(nid, False)
                    or is_usb_diff_net(nname_c)
                    or is_csi2_diff_net(nname_c)
                    or ("XTAL" in net_base(nname_c))
                    or (net_base(nname_c) in ("DAC_MCLK", "DAC_I2S_BCK", "DAC_I2S_LRCK", "DAC_I2S_DATA"))
                )
                engine.commit_route(nid, [s_list[i] for i in chain], [], locked=is_crit_pair)
            for vx, vy, vd, vdr in v_list:
                nname_v = engine.net_id_to_name.get(nid, "")
                is_bga_v = (44.2 <= vx <= 53.8 and 69.2 <= vy <= 78.8) or (nname_v == "GND") or (nname_v in IN6_ISLANDS)
                engine.commit_route(nid, [], [(vx, vy, vd, vdr)], locked=is_bga_v)
        print(f"Polish mode loaded (branch-decomposed): {len(engine.segs)} segs, {len(engine.vias)} vias, {len(engine.routes)} branches")
    elif resume and ckpt_path and pathlib.Path(ckpt_path).is_file():
        ck = json.loads(pathlib.Path(ckpt_path).read_text(encoding="utf-8"))
        r_segs: dict[int, list[int]] = defaultdict(list)
        r_vias: dict[int, list[int]] = defaultdict(list)
        r_meta: dict[int, tuple[int, bool]] = {}
        for s in ck["segs"]:
            sid = engine._register_seg(s[0], s[1], s[2], s[3], s[4], s[5], s[6], fixed=s[7], route_id=s[8])
            if s[8] > 0:
                r_segs[s[8]].append(sid)
                r_meta[s[8]] = (s[6], s[7])
        for v in ck["vias"]:
            vid = engine._register_via(v[0], v[1], v[2], v[3], v[4], fixed=v[5], route_id=v[6])
            if v[6] > 0:
                r_vias[v[6]].append(vid)
                r_meta[v[6]] = (v[4], v[5])
        for rid, (nid, locked) in r_meta.items():
            engine.routes[rid] = (nid, r_segs[rid], r_vias[rid], locked)
        engine.stats.update(ck.get("stats", {}))
        engine.next_rid = max(r_meta.keys(), default=1) + 10
        print(f"Resumed checkpoint: {len(engine.segs)} segs, {len(engine.vias)} vias, {len(engine.routes)} routes")
    else:
        engine.stage1_plane_vias()
        engine.stage2_bga_escape()
        engine.stage3_critical_and_mixed_signal()
        engine.stage4_route_remaining(seed=args.seed)
        # Drop deferred Audio GND guard vias along analog diff pairs where copper is free!
        for c_segs, g_off in getattr(engine, "_deferred_guard_vias", ()):
            engine._add_audio_guard_vias(c_segs, g_off)
        if engine.stats.get("stage3_audio_guard_vias", 0):
            print(f"[Post-Stage 4] Dropped {engine.stats['stage3_audio_guard_vias']} Audio GND guard vias cleanly")
        if ckpt_path:
            ck = {
                "segs": [[s.layer, s.x0, s.y0, s.x1, s.y1, s.width, s.net_id, s.fixed, s.route_id] for s in engine.segs.values()],
                "vias": [[v.x, v.y, v.diam, v.drill, v.net_id, v.fixed, v.route_id] for v in engine.vias.values() if not (v.fixed and v.route_id == -1)],
                "stats": engine.stats,
            }
            pathlib.Path(ckpt_path).write_text(json.dumps(ck), encoding="utf-8")
            print(f"Saved Stage-4 checkpoint ({len(ck['segs'])} segs, {len(ck['vias'])} vias)")

    drc_summary = engine.stage5_drc_and_repair(out_pcb, out_drc)

    # Final board stats
    final_board = pcbnew.LoadBoard(str(out_pcb))
    tracks = [t for t in final_board.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T]
    vias = [t for t in final_board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    filled_zones = sum(1 for z in final_board.Zones() if not z.GetIsRuleArea() and z.IsFilled())
    total_len_mm = sum(
        math.hypot((t.GetEnd().x - t.GetStart().x) / 1e6, (t.GetEnd().y - t.GetStart().y) / 1e6)
        for t in tracks
    )

    out = {
        "elapsed_s": round(time.time() - t_start, 1),
        "tracks": len(tracks),
        "vias": len(vias),
        "total_track_length_mm": round(total_len_mm, 1),
        "filled_zones": filled_zones,
        "router_stats": engine.stats,
        "drc": drc_summary,
    }
    print(json.dumps(out, indent=2))
    return 0 if (drc_summary["errors"] == 0 and drc_summary["unconnected"] == 0) else 1


if __name__ == "__main__":
    raise SystemExit(main())
