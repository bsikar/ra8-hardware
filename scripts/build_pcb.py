#!/usr/bin/env python3
"""Deterministic JLCPCB JLC08161H-3313 8-Layer POFV PCB builder & DFM legalizer.

Builds ereader/ereader_rev1.kicad_pcb, ereader/ereader_rev1.kicad_pro rules,
and ereader/ereader_rev1.kicad_dru directly from exports/ereader_rev1_netlist.xml
with domain-first placement tightening, disjoint In6.Cu power islands, and local
F.Cu/B.Cu high-current/switching copper pours (zero FreeRouting).
Run with KiCad 10 Python:
    ~/AppData/Local/Programs/KiCad/10.0/bin/python.exe scripts/build_pcb.py
"""

from __future__ import annotations

import json
import math
import pathlib
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict

import pcbnew


REPO = pathlib.Path(__file__).resolve().parents[1]
NETLIST_XML = REPO / "exports" / "ereader_rev1_netlist.xml"
P5_REF_PCB = REPO / ".swarm_work" / "p5_pcb" / "ereader" / "ereader_rev1.kicad_pcb"
OUT_PCB = REPO / "ereader" / "ereader_rev1.kicad_pcb"
OUT_PRO = REPO / "ereader" / "ereader_rev1.kicad_pro"
OUT_DRU = REPO / "ereader" / "ereader_rev1.kicad_dru"

LOCAL_FP_DIR = REPO / "libs" / "footprints"
SYS_FP_DIR = pathlib.Path.home() / "AppData/Local/Programs/KiCad/10.0/share/kicad/footprints"

BOARD_W = 112.0
BOARD_H = 154.0
CORNER_R = 2.0

# Exact JLCPCB JLC08161H-3313 8-layer 1.60mm stackup S-expression
JLC08161H_STACKUP = """\t\t(stackup
\t\t\t(layer "F.SilkS" (type "Top Silk Screen"))
\t\t\t(layer "F.Paste" (type "Top Solder Paste"))
\t\t\t(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))
\t\t\t(layer "F.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "dielectric 1" (type "prepreg") (thickness 0.1) (material "FR4") (epsilon_r 4.1) (loss_tangent 0.02))
\t\t\t(layer "In1.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 2" (type "core") (thickness 0.15) (material "FR4") (epsilon_r 4.4) (loss_tangent 0.02))
\t\t\t(layer "In2.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 3" (type "prepreg") (thickness 0.145) (material "FR4") (epsilon_r 4.1) (loss_tangent 0.02))
\t\t\t(layer "In3.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 4" (type "core") (thickness 0.7) (material "FR4") (epsilon_r 4.4) (loss_tangent 0.02))
\t\t\t(layer "In4.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 5" (type "prepreg") (thickness 0.145) (material "FR4") (epsilon_r 4.1) (loss_tangent 0.02))
\t\t\t(layer "In5.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 6" (type "core") (thickness 0.15) (material "FR4") (epsilon_r 4.4) (loss_tangent 0.02))
\t\t\t(layer "In6.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 7" (type "prepreg") (thickness 0.1) (material "FR4") (epsilon_r 4.1) (loss_tangent 0.02))
\t\t\t(layer "B.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))
\t\t\t(layer "B.Paste" (type "Bottom Solder Paste"))
\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen"))
\t\t\t(copper_finish "ENIG")
\t\t\t(dielectric_constraints yes)
\t\t)"""

# Mechanically & electrically locked placements: ref -> (x_mm, y_mm, rot_deg, side)
# Fixed from enclosure V2.3/V2.4 + DFM audit findings (zero collisions with MH1..4 or RF keepouts)
LOCKED_PLACEMENTS: dict[str, tuple[float, float, float, str]] = {
    # External IO & Optical (envelope-locked)
    "J200": (14.0, 148.0, 0.0, "F"),       # Bottom USB-C
    "J401": (76.0, 152.0, 90.0, "F"),      # Bottom 3.5mm CTIA TRRS (SJ-43516-SMT-TR, barrel faces +Y edge)
    "J402": (96.0, 150.4, 180.0, "F"),     # Bottom 4.4mm Pentaconn
    "J100": (10.5, 58.0, -90.0, "F"),      # +X_cad flush-bay microSD
    "J201": (6.0, 113.5, 0.0, "F"),        # 2S LiPo JST-XH
    "D306": (81.5, 37.5, 0.0, "F"),        # Rear High-CRI Camera Flash LED
    "J304": (40.0, 38.5, 0.0, "F"),        # Pcam 5C 15-pin ZIF
    "J300": (38.5, 4.8, 0.0, "F"),         # EPD 34-pin FPC (clears U309)
    "J301": (54.5, 4.8, 0.0, "F"),         # Touch 10-pin FPC
    "J302": (64.5, 4.8, 0.0, "F"),         # Frontlight 6-pin FPC
    "J303": (24.5, 31.0, 0.0, "F"),        # ESP32-C6 UART header

    # RF Modules (clear of MH1 (4,4) and MH2 (108,4))
    "U309": (17.5, 14.5, 0.0, "F"),        # ESP32-C6-WROOM-1-N8
    "U405": (93.0, 20.8, 0.0, "F"),        # FSC-BT1058

    # Side-actuated EVQP7A01P buttons on +X_cad edge (X=0) + SW305 shutter
    "SW300": (2.25, 79.0, -90.0, "F"),
    "SW301": (2.25, 85.5, -90.0, "F"),
    "SW302": (2.25, 92.0, -90.0, "F"),
    "SW303": (2.25, 98.5, -90.0, "F"),
    "SW304": (2.25, 105.0, -90.0, "F"),
    "SW305": (2.25, 138.5, -90.0, "F"),

    # Adjacent ESD441DPYR diodes (<= 2.5 mm from switch pads, PERIPH-MAJ-03 & 06)
    "D307": (5.6, 79.0, 0.0, "F"),
    "D308": (5.6, 85.5, 0.0, "F"),
    "D309": (5.6, 92.0, 0.0, "F"),
    "D310": (5.6, 98.5, 0.0, "F"),
    "D311": (5.6, 105.0, 0.0, "F"),
    "D313": (5.6, 138.5, 0.0, "F"),
    "R375": (8.5, 136.8, 0.0, "F"),
    "R376": (12.2, 136.8, 0.0, "F"),
    "C368": (8.5, 140.0, 90.0, "F"),

    # Front-facing B.Cu sensors (+Z_cad, PERIPH-CRIT-06 & MIN-04)
    "U321": (75.0, 8.0, 0.0, "B"),         # OPT4001 ALS under top poly bezel clear of glass & U405
    "U322": (4.5, 72.0, 0.0, "B"),         # DRV5032 Hall sleep sensor near right bezel edge
    "U320": (10.5, 83.4, 0.0, "F"),        # LIS2DTW12 accel

    # Core MCU, Memory & Critical Proximity (PCB-DFM-007)
    "U1":   (49.0, 74.0, 0.0, "F"),
    "U100": (70.5, 74.0, 0.0, "F"),        # Shifted +3.0 mm east to give XTAL/Y1/Y2 clean 7.8 mm bay
    "U101": (34.0, 65.0, 0.0, "F"),
    "L1":   (47.5, 62.2, 0.0, "F"),        # Directly north of A7/A8 MCU_SW (~3.8 mm)
    "C9":   (41.4, 62.5, 0.0, "F"),
    "Y1":   (58.5, 73.5, 0.0, "F"),        # Directly east of K16/K17 OSC_XTAL (~4.2 mm)
    "C35":  (58.5, 70.5, 90.0, "F"),
    "C36":  (58.5, 76.2, 90.0, "F"),
    "Y2":   (59.0, 80.2, 0.0, "F"),        # Directly east of L16/L17 RTC_XCIN (~4.5 mm)
    "C37":  (59.0, 83.2, 90.0, "F"),
    "C38":  (55.5, 83.2, 90.0, "F"),

    # Display, Camera & Power Major ICs
    "U300": (40.0, 15.5, 0.0, "F"),
    "U301": (49.5, 15.5, 0.0, "F"),        # PCA9306DCUR near U300
    "R378": (49.5, 12.2, 90.0, "F"),
    "U323": (33.5, 15.5, 0.0, "F"),
    "U304": (70.0, 13.5, 0.0, "F"),
    "U319": (69.0, 37.5, 0.0, "F"),
    "U201": (14.0, 129.0, 0.0, "F"),
    "U203": (31.0, 144.0, 0.0, "F"),

    # Audio Section (PCB-DFM-015 & 016)
    "U400": (96.0, 46.0, 0.0, "F"),
    "Y400": (90.0, 40.5, 0.0, "F"),        # <= 3.5 mm to XU316 XIN/XOUT
    "C409": (87.5, 42.2, 0.0, "F"),
    "C410": (89.5, 43.2, 90.0, "F"),
    "FB400": (90.2, 46.5, 0.0, "F"),
    "C417": (90.2, 48.5, 0.0, "F"),
    "C484": (90.2, 50.5, 0.0, "F"),
    "U415": (92.0, 74.0, 0.0, "F"),
    "U419": (83.0, 84.5, 0.0, "F"),
    "L406": (83.0, 89.2, 0.0, "F"),
    "U420": (93.0, 85.0, 0.0, "F"),        # LT3045IMSE#PBF
    "R431": (93.0, 89.0, 0.0, "F"),
    "U421": (93.0, 93.0, 0.0, "F"),        # LT3094EMSE
    "U422": (103.5, 88.5, 0.0, "F"),       # LT3042IMSE
    "U425": (62.5, 102.5, 0.0, "F"),
    "U426": (70.0, 102.5, 0.0, "F"),
    "U437": (101.0, 105.0, 0.0, "F"),
    "L407": (107.0, 101.5, 0.0, "F"),
    "L408": (107.0, 106.5, 0.0, "F"),
    "L409": (107.0, 111.5, 0.0, "F"),
    "C459": (95.5, 106.5, 0.0, "F"),
    "R517": (95.5, 101.5, 0.0, "F"),
    "C457": (95.5, 103.3, 0.0, "F"),
    "C485": (92.5, 103.3, 0.0, "F"),
    "R518": (95.5, 109.5, 0.0, "F"),
    "C458": (95.5, 111.3, 0.0, "F"),
    "C486": (92.5, 111.3, 0.0, "F"),
    "K400": (63.5, 125.5, 0.0, "F"),
    "K401": (74.5, 125.5, 0.0, "F"),
    "K402": (85.5, 125.5, 0.0, "F"),
    "K403": (96.5, 125.5, 0.0, "F"),
    # Bottom-Port Analog MEMS Mic & 120dB Audio ADC Front-End (Option B Hybrid, Audio Domain X >= 57.2)
    "MK400": (66.5, 151.8, 90.0, "F"),     # IM73A135V01XTSA1, port (65.82, 151.80) -> CAD (-9.82, -74.80)
    "U451":  (72.0, 92.0, 0.0, "F"),       # TPS7A2025PDBVR +2V5_MIC LDO in open F.Cu Audio bay
    "U450":  (63.5, 141.5, 0.0, "B"),      # TLV320ADC5120IRTER 3x3 WQFN-20 (0.80mm H on B.Cu)
    "D409":  (68.5, 147.0, 0.0, "B"),      # ESD441DPYR next to J401 Sleeve Mic (0.43mm H on B.Cu)
    "FB401": (63.5, 136.5, 0.0, "B"),      # BLM18PG121SN1D AVDD ferrite bead on B.Cu
    "TP405": (67.5, 141.5, 0.0, "B"),      # ADC_MICBIAS test point on B.Cu
    "TP406": (67.5, 136.5, 0.0, "B"),      # AUDIO_ADC_DATA test point on B.Cu
}

# Pre-assigned B.Cu components under U1 or paired with B.Cu sensors
BCU_REFS = (
    {f"C{i}" for i in range(1, 20)}
    | {"U321", "U322", "C358", "C359", "C360", "R360", "R361", "R362", "R363"}
    | {"C487"}
    | {f"C{i}" for i in range(490, 505)}
    | {f"R{i}" for i in range(520, 528)}
)


def mm(val: float) -> int:
    return int(round(val * 1_000_000))


def load_p5_positions() -> dict[str, tuple[float, float, float, str]]:
    if not P5_REF_PCB.is_file():
        return {}
    ref_board = pcbnew.LoadBoard(str(P5_REF_PCB))
    out: dict[str, tuple[float, float, float, str]] = {}
    for fp in ref_board.GetFootprints():
        p = fp.GetPosition()
        out[fp.GetReference()] = (
            p.x / 1e6,
            p.y / 1e6,
            fp.GetOrientationDegrees(),
            "B" if fp.IsFlipped() else "F",
        )
    return out


def load_netlist() -> tuple[list[dict], dict[str, list[tuple[str, str]]]]:
    tree = ET.parse(NETLIST_XML)
    root = tree.getroot()
    comps: list[dict] = []
    for c in root.findall("./components/comp"):
        fields = {f.attrib.get("name", ""): (f.text or "") for f in c.findall("./fields/field")}
        props = {p.attrib.get("name", ""): p.attrib.get("value", "") for p in c.findall("./property")}
        sp = c.find("./sheetpath")
        tstamps = (c.findtext("tstamps", "") or "").strip()
        sp_tstamps = sp.attrib.get("tstamps", "/") if sp is not None else "/"
        path_str = (sp_tstamps.rstrip("/") + "/" + tstamps) if tstamps else sp_tstamps
        comps.append({
            "ref": c.attrib["ref"],
            "value": c.findtext("value", ""),
            "footprint": c.findtext("footprint", ""),
            "datasheet": c.findtext("datasheet", ""),
            "fields": fields,
            "dnp": "dnp" in props,
            "exclude_from_bom": "exclude_from_bom" in props,
            "sheetname": props.get("Sheetname", ""),
            "sheetfile": props.get("Sheetfile", ""),
            "path": path_str,
            "mfr": fields.get("Manufacturer_Name", ""),
            "mpn": fields.get("Manufacturer_Part_Number", ""),
        })
    nets: dict[str, list[tuple[str, str]]] = {}
    for n in root.findall("./nets/net"):
        nname = n.attrib.get("name", "")
        nodes = [(nd.attrib["ref"], nd.attrib["pin"]) for nd in n.findall("node")]
        # Normalize KiCad 10 schematic-parity name for 1-pin unconnected nets:
        # strip multi-unit letter suffix after ref (e.g. U1F -> U1) and escape '/' as '{slash}'
        if nname.startswith("unconnected-(") and len(nodes) == 1:
            ref0 = nodes[0][0]
            body = nname[len("unconnected-("):-1]
            m = re.match(r"^(" + re.escape(ref0) + r")[A-Z]+-(.+)$", body)
            if m:
                body = f"{m.group(1)}-{m.group(2)}"
            body = body.replace("/", "{slash}")
            nname = f"unconnected-({body})"
        elif nname.startswith("Net-("):
            multi_unit_map = {
                "Net-(U427A--)": "Net-(U427--)_1",
                "Net-(U427B--)": "Net-(U427--)",
                "Net-(U428A--)": "Net-(U428--)_1",
                "Net-(U428B--)": "Net-(U428--)",
            }
            if nname in multi_unit_map:
                nname = multi_unit_map[nname]
            else:
                body = nname[len("Net-("):-1].replace("/", "{slash}")
                nname = f"Net-({body})"
        else:
            # Escape literal '/' inside hierarchical sheet names (KiCad 10 schematic parity)
            nname = nname.replace("I/V LPF", "I{slash}V LPF").replace("Wi-Fi 6 / BLE Radio", "Wi-Fi 6 {slash} BLE Radio")
        nets[nname] = nodes
    return comps, nets


def load_fp(fp_str: str) -> pcbnew.FOOTPRINT:
    lib, name = fp_str.split(":", 1)
    p_local = LOCAL_FP_DIR / f"{lib}.pretty"
    p_sys = SYS_FP_DIR / f"{lib}.pretty"
    fp_dir = p_local if (p_local / f"{name}.kicad_mod").is_file() else p_sys
    mod = pcbnew.FootprintLoad(str(fp_dir), name)
    if mod is None:
        raise FileNotFoundError(f"Could not load footprint {fp_str!r} from {fp_dir}")
    mod.SetFPIDAsString(fp_str)
    return mod


def add_rounded_edge_cuts(board: pcbnew.BOARD) -> None:
    def add_line(x0, y0, x1, y1):
        seg = pcbnew.PCB_SHAPE(board)
        seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
        seg.SetLayer(pcbnew.Edge_Cuts)
        seg.SetWidth(mm(0.1))
        seg.SetStart(pcbnew.VECTOR2I(mm(x0), mm(y0)))
        seg.SetEnd(pcbnew.VECTOR2I(mm(x1), mm(y1)))
        board.Add(seg)

    def add_arc(cx, cy, sx, sy, ex, ey, ang_deg=90.0):
        arc = pcbnew.PCB_SHAPE(board)
        arc.SetShape(pcbnew.SHAPE_T_ARC)
        arc.SetLayer(pcbnew.Edge_Cuts)
        arc.SetWidth(mm(0.1))
        arc.SetCenter(pcbnew.VECTOR2I(mm(cx), mm(cy)))
        arc.SetStart(pcbnew.VECTOR2I(mm(sx), mm(sy)))
        # KiCad computes mid from Start/Center/Angle cleanly via SetArcGeometry
        mx = cx + (sx - cx) * math.cos(math.radians(ang_deg / 2)) - (sy - cy) * math.sin(math.radians(ang_deg / 2))
        my = cy + (sx - cx) * math.sin(math.radians(ang_deg / 2)) + (sy - cy) * math.cos(math.radians(ang_deg / 2))
        arc.SetArcGeometry(
            pcbnew.VECTOR2I(mm(sx), mm(sy)),
            pcbnew.VECTOR2I(mm(mx), mm(my)),
            pcbnew.VECTOR2I(mm(ex), mm(ey)),
        )
        board.Add(arc)

    r = CORNER_R
    add_line(r, 0.0, BOARD_W - r, 0.0)
    add_line(BOARD_W, r, BOARD_W, BOARD_H - r)
    add_line(BOARD_W - r, BOARD_H, r, BOARD_H)
    add_line(0.0, BOARD_H - r, 0.0, r)

    # 4 corner arcs (90 deg clockwise in Y-down coordinates)
    add_arc(r, r, 0.0, r, r, 0.0, 90.0)
    add_arc(BOARD_W - r, r, BOARD_W - r, 0.0, BOARD_W, r, 90.0)
    add_arc(BOARD_W - r, BOARD_H - r, BOARD_W, BOARD_H - r, BOARD_W - r, BOARD_H, 90.0)
    add_arc(r, BOARD_H - r, r, BOARD_H, 0.0, BOARD_H - r, 90.0)


def add_keepout_zone(board: pcbnew.BOARD, x0: float, y0: float, x1: float, y1: float) -> None:
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    lset = pcbnew.LSET()
    for lyr in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu, pcbnew.In5_Cu, pcbnew.In6_Cu, pcbnew.B_Cu):
        lset.addLayer(lyr)
    z.SetLayerSet(lset)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(True)
    z.SetDoNotAllowZoneFills(True)
    poly = z.Outline()
    poly.NewOutline()
    for px, py in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        poly.Append(mm(px), mm(py))
    board.Add(z)


def add_copper_zone(board: pcbnew.BOARD, layer_id: int, net: pcbnew.NETINFO_ITEM,
                    x0: float, y0: float, x1: float, y1: float, priority: int = 0,
                    clearance_mm: float = 0.18, solid_pads: bool = False) -> None:
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(False)
    z.SetLayer(layer_id)
    z.SetNet(net)
    z.SetAssignedPriority(priority)
    z.SetLocalClearance(mm(clearance_mm))
    z.SetMinThickness(mm(0.09))
    z.SetThermalReliefGap(mm(0.20))
    z.SetThermalReliefSpokeWidth(mm(0.20))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid_pads else pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    poly = z.Outline()
    poly.NewOutline()
    for px, py in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        poly.Append(mm(px), mm(py))
    board.Add(z)


def add_copper_poly_zone(board: pcbnew.BOARD, layer_id: int, net: pcbnew.NETINFO_ITEM,
                         pts: list[tuple[float, float]], priority: int = 2,
                         clearance_mm: float = 0.14, solid_pads: bool = True) -> None:
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(False)
    z.SetLayer(layer_id)
    z.SetNet(net)
    z.SetAssignedPriority(priority)
    z.SetLocalClearance(mm(clearance_mm))
    z.SetMinThickness(mm(0.09))
    z.SetThermalReliefGap(mm(0.20))
    z.SetThermalReliefSpokeWidth(mm(0.20))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid_pads else pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    poly = z.Outline()
    poly.NewOutline()
    for px, py in pts:
        poly.Append(mm(px), mm(py))
    board.Add(z)


def fp_rect(fp: pcbnew.FOOTPRINT, margin: float = 0.0) -> tuple[float, float, float, float]:
    bb = fp.GetBoundingBox(False, False)
    return (
        bb.GetLeft() / 1e6 - margin,
        bb.GetTop() / 1e6 - margin,
        bb.GetRight() / 1e6 + margin,
        bb.GetBottom() / 1e6 + margin,
    )


def has_tht_or_npth(fp: pcbnew.FOOTPRINT) -> bool:
    for pad in fp.Pads():
        if pad.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
            return True
    return False


def rects_overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    return not (a[2] <= b[0] or a[0] >= b[2] or a[3] <= b[1] or a[1] >= b[3])


def ref_prefix_num(ref: str) -> tuple[str, int]:
    m = re.match(r"^([A-Za-z]+)(\d+)$", ref)
    return (m.group(1), int(m.group(2))) if m else (ref, -1)


def is_audio_ref(ref: str) -> bool:
    _, num = ref_prefix_num(ref)
    return 400 <= num <= 599


def is_anchor_ref(ref: str) -> bool:
    pfx, _ = ref_prefix_num(ref)
    return pfx in ("U", "J", "K", "Y", "L", "SW", "MK")


def is_passive_ref(ref: str) -> bool:
    pfx, _ = ref_prefix_num(ref)
    return pfx in ("R", "C", "D", "Q", "L", "FB", "F", "TP")


POWER_RAIL_NETS = {
    "GND", "+3V3_MCU", "+3V3_SYS", "+1V8_SYS", "VSYS", "+5V0_PERIPH",
    "+3V3_RADIO", "+3V3_AUDIO_DIG", "+3V3_AON", "+5V0_AUDIO", "-5V0_AUDIO",
    "+12V0_HP", "-12V0_HP", "/RA8P1 internal core regulator/MCU_VCORE",
    "VBUS_IN", "VBUS_PROT", "+3V3_USB", "+0V9_XU316", "LDO_3V3",
    "VDD_TOUCH_1V8", "+3V3_DAC_AVCC", "+3V3_AON_HOLD", "PACK_PLUS",
    "/2S LiPo Pack, Gauge & Charger/BATT_MINUS", "+1V8_MIPI_HOST",
    "+3V3_USBHS_A", "AVDD_1V8", "DVDD_1V2",
}


def legalize_placements(board: pcbnew.BOARD, comps: list[dict], nets: dict[str, list[tuple[str, str]]],
                        p5_pos: dict[str, tuple[float, float, float, str]],
                        net_by_name: dict[str, pcbnew.NETINFO_ITEM]) -> tuple[int, dict]:
    # Build ref -> non-power nets & all nets maps
    ref_sig_nets: dict[str, set[str]] = defaultdict(set)
    ref_all_nets: dict[str, set[str]] = defaultdict(set)
    net_refs: dict[str, set[str]] = defaultdict(set)
    for nname, nodes in nets.items():
        if not nname or nname.startswith("unconnected-"):
            continue
        is_pwr = nname in POWER_RAIL_NETS or nname.startswith(("+", "-"))
        for r, _ in nodes:
            ref_all_nets[r].add(nname)
            net_refs[nname].add(r)
            if not is_pwr:
                ref_sig_nets[r].add(nname)

    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}

    # Identify RF/BT passives directly connected to U405 (allowed in BT zone near Y=13..35)
    u405_sig_nets = ref_sig_nets.get("U405", set())
    rf_bt_passives: set[str] = set()
    for nname in u405_sig_nets:
        for r in net_refs[nname]:
            if r != "U405" and not is_anchor_ref(r):
                rf_bt_passives.add(r)
    # Also include decoupling caps directly on U405's local nets or C420/C421
    rf_bt_passives |= {"C420", "C421"}

    # Move colliding resistors near SW305 eastward (PCB-DFM-008)
    sw305_shifts = {
        "R232": (11.5, 134.0),
        "R251": (14.5, 134.0),
        "R242": (17.5, 134.0),
        "R262": (20.5, 134.0),
        "R228": (23.5, 134.0),
    }

    locked_refs = set(LOCKED_PLACEMENTS.keys()) | {"MH1", "MH2", "MH3", "MH4"}

    # 1. Place locked parts first
    for ref in sorted(locked_refs):
        if ref not in fps or ref.startswith("MH"):
            continue
        fp = fps[ref]
        x, y, rot, side = LOCKED_PLACEMENTS[ref]
        if side == "B" and not fp.IsFlipped():
            fp.Flip(fp.GetPosition(), False)
        elif side == "F" and fp.IsFlipped():
            fp.Flip(fp.GetPosition(), False)
        fp.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        fp.SetOrientationDegrees(rot)

    # Forbidden keepout zones: RF antennas
    keepouts = [
        (7.5, 1.0, 27.5, 8.6),    # U309 ESP32-C6 antenna
        (81.4, 1.5, 104.6, 12.2), # U405 FSC-BT1058 antenna
    ]

    placed_f: list[tuple[float, float, float, float]] = list(keepouts)
    placed_b: list[tuple[float, float, float, float]] = list(keepouts)
    placed_refs: set[str] = set()

    for ref in sorted(locked_refs):
        if ref not in fps:
            continue
        fp = fps[ref]
        r = fp_rect(fp, margin=0.20)
        if has_tht_or_npth(fp):
            placed_f.append(r)
            placed_b.append(r)
        elif fp.IsFlipped():
            placed_b.append(r)
        else:
            placed_f.append(r)
        placed_refs.add(ref)

    # Drop POFV, GND fence & locked-IC thermal vias BEFORE placing movables
    placed_b.append((43.0, 68.0, 55.0, 80.0))  # U1 POFV via shadow on B.Cu
    via_obstacles, n_vias_pre = add_pofv_and_thermal_vias(board, net_by_name, only_refs=locked_refs)
    for vx, vy, vr in via_obstacles:
        obs = (vx - vr, vy - vr, vx + vr, vy + vr)
        placed_f.append(obs)
        placed_b.append(obs)

    def peer_pad_centroid(ref: str, candidate_peers: set[str]) -> tuple[float, float] | None:
        pts: list[tuple[float, float]] = []
        for nname in ref_sig_nets.get(ref, ()):
            for pr, pin in nets[nname]:
                if pr != ref and pr in candidate_peers and pr in fps:
                    fp_p = fps[pr]
                    matched = False
                    for pad in fp_p.Pads():
                        if pad.GetNumber() == pin:
                            pts.append((pad.GetPosition().x / 1e6, pad.GetPosition().y / 1e6))
                            matched = True
                            break
                    if not matched:
                        pos = fp_p.GetPosition()
                        pts.append((pos.x / 1e6, pos.y / 1e6))
        if not pts:
            return None
        return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))

    def subsystem_power_seed(ref: str) -> tuple[float, float]:
        """Fallback seed for pure power-to-GND bypass caps using same-subsystem rail ICs."""
        _, num = ref_prefix_num(ref)
        non_gnd_rails = [n for n in ref_all_nets.get(ref, ()) if n != "GND"]
        pts: list[tuple[float, float]] = []
        for rail in non_gnd_rails:
            for pr in net_refs.get(rail, ()):
                if pr == ref or pr not in placed_refs or not is_anchor_ref(pr):
                    continue
                _, pnum = ref_prefix_num(pr)
                same_group = (
                    (num < 100 and pnum < 100)
                    or (100 <= num < 200 and 100 <= pnum < 200)
                    or (200 <= num < 300 and 200 <= pnum < 300)
                    or (300 <= num < 400 and 300 <= pnum < 400)
                    or (400 <= num <= 599 and 400 <= pnum <= 599)
                )
                if same_group:
                    pos = fps[pr].GetPosition()
                    pts.append((pos.x / 1e6, pos.y / 1e6))
        if pts:
            return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
        # Subsystem default anchor
        if num < 100:
            return (49.0, 65.0)
        if 100 <= num < 200:
            return (36.0, 62.0)
        if 200 <= num < 300:
            return (28.0, 128.0)
        if 300 <= num < 400:
            return (45.0, 26.0)
        if 400 <= num <= 599:
            return (88.0, 95.0)
        return (50.0, 60.0)

    def domain_ok(ref: str, cx: float, cy: float) -> bool:
        aud = is_audio_ref(ref)
        if ref in rf_bt_passives:
            return cx >= 78.0 and 12.5 <= cy <= 36.5
        if aud:
            # All non-RF audio parts stay in Audio Domain (X >= 57, Y >= 35)
            return cx >= 57.2 and cy >= 35.2
        # Non-audio movable parts must NOT enter Quiet Analog Bay (X >= 60, Y >= 70)
        if cx >= 59.8 and cy >= 69.8:
            return False
        return True

    def clamp_to_domain(ref: str, cx: float, cy: float) -> tuple[float, float]:
        cx = max(3.5, min(BOARD_W - 3.5, cx))
        cy = max(3.5, min(BOARD_H - 3.5, cy))
        if ref in rf_bt_passives:
            return (max(79.0, min(109.0, cx)), max(13.0, min(35.0, cy)))
        if is_audio_ref(ref):
            return (max(58.0, min(109.0, cx)), max(36.0, min(151.0, cy)))
        if cx >= 59.5 and cy >= 69.5:
            # Push cleanly out of Quiet Analog Bay toward west or north
            if cy < 85.0 and cx < 78.0:
                cy = 67.5
            else:
                cx = 56.5
        return (cx, cy)

    def place_one(ref: str, seed_x: float, seed_y: float, rot: float, side: str) -> int:
        fp = fps[ref]
        fp_id = fp.GetFPIDAsString()
        pfx = ref_prefix_num(ref)[0]
        is_th = has_tht_or_npth(fp)
        can_rot90 = pfx in ("R", "C", "FB") and any(t in fp_id for t in ("_0402_", "_0603_"))
        can_bcu_fallback = (side == "F") and can_rot90 and (not is_th)

        def set_side_and_rot(target_side: str, target_rot: float) -> tuple[float, float, list]:
            if target_side == "B" and not fp.IsFlipped():
                fp.Flip(fp.GetPosition(), False)
            elif target_side == "F" and fp.IsFlipped():
                fp.Flip(fp.GetPosition(), False)
            fp.SetOrientationDegrees(target_rot)
            s_list = placed_b if fp.IsFlipped() else placed_f
            w_ = (fp.GetBoundingBox(False, False).GetWidth() / 1e6) / 2.0 + 0.25
            h_ = (fp.GetBoundingBox(False, False).GetHeight() / 1e6) / 2.0 + 0.25
            return w_, h_, s_list

        def ok_at(cx: float, cy: float, w_: float, h_: float, s_list: list) -> bool:
            if cx - w_ < 1.2 or cx + w_ > BOARD_W - 1.2 or cy - h_ < 1.2 or cy + h_ > BOARD_H - 1.2:
                return False
            if not domain_ok(ref, cx, cy):
                return False
            fp.SetPosition(pcbnew.VECTOR2I(mm(cx), mm(cy)))
            rb = fp_rect(fp, margin=0.18)
            for ob in s_list:
                if rects_overlap(rb, ob):
                    return False
            if is_th:
                other_list = placed_f if fp.IsFlipped() else placed_b
                for ob in other_list:
                    if rects_overlap(rb, ob):
                        return False
            return True

        def try_side(target_side: str, max_rings: int) -> tuple[bool, list]:
            rots = [rot, (rot + 90.0) % 180.0] if can_rot90 else [rot]
            step = 0.65
            for r_try in rots:
                w_, h_, s_list = set_side_and_rot(target_side, r_try)
                if ok_at(x0, y0, w_, h_, s_list):
                    return True, s_list
            for ring in range(1, max_rings):
                radius = ring * step
                n_pts = max(8, int(2 * math.pi * radius / 1.0))
                for k in range(n_pts):
                    ang = 2.0 * math.pi * k / n_pts
                    tx = x0 + radius * math.cos(ang)
                    ty = y0 + radius * math.sin(ang)
                    for r_try in rots:
                        w_, h_, s_list = set_side_and_rot(target_side, r_try)
                        if ok_at(tx, ty, w_, h_, s_list):
                            return True, s_list
            return False, []

        x0, y0 = clamp_to_domain(ref, seed_x, seed_y)
        max_r = 38 if can_bcu_fallback else 180
        placed_ok, side_list = try_side(side, max_r)
        if not placed_ok and can_bcu_fallback:
            placed_ok, side_list = try_side("B", 80)
        if not placed_ok:
            raise RuntimeError(f"Could not place {ref} without courtyard/domain overlap (seed=({x0:.1f},{y0:.1f}))")

        r_final = fp_rect(fp, margin=0.18)
        if is_th:
            placed_f.append(r_final)
            placed_b.append(r_final)
        else:
            side_list.append(r_final)
        placed_refs.add(ref)

        # Immediately add GND thermal vias for this IC and register on both sides
        v_obs, nv = add_pofv_and_thermal_vias(board, net_by_name, only_refs={ref}, include_pofv_fence=False)
        for vx, vy, vr in v_obs:
            obs = (vx - vr, vy - vr, vx + vr, vy + vr)
            placed_f.append(obs)
            placed_b.append(obs)
        return nv

    # 2. Place non-locked ANCHORS (U/J/K/Y/L/SW) before passives so clusters form cleanly
    movable_anchors = [r for r in fps if r not in locked_refs and is_anchor_ref(r)]
    movable_anchors.sort(key=lambda r: (
        -(fps[r].GetBoundingBox(False, False).GetWidth() * fps[r].GetBoundingBox(False, False).GetHeight()),
        r,
    ))
    n_vias_post = 0
    reseeded_anchors = 0
    for ref in movable_anchors:
        desired_side = "B" if ref in BCU_REFS else (p5_pos[ref][3] if ref in p5_pos else "F")
        rot = p5_pos[ref][2] if ref in p5_pos else 0.0
        use_p5 = ref in p5_pos
        if use_p5:
            px, py = p5_pos[ref][0], p5_pos[ref][1]
            if not domain_ok(ref, px, py):
                use_p5 = False
        if use_p5:
            sx, sy = p5_pos[ref][0], p5_pos[ref][1]
        else:
            reseeded_anchors += 1
            non_u1_placed = placed_refs - {"U1"}
            c = peer_pad_centroid(ref, non_u1_placed) or peer_pad_centroid(ref, placed_refs)
            sx, sy = c if c is not None else subsystem_power_seed(ref)
        n_vias_post += place_one(ref, sx, sy, rot, desired_side)

    # 3. Place non-locked PASSIVES & remaining parts (R/C/D/Q/FB/F/TP)
    #    Detect and re-seed ALL drifted passives (>12 mm from nearest non-power peer),
    #    audio parts outside X>=57, Y>=35 (except RF/BT passives), and non-audio parts
    #    inside Quiet Analog Bay (X>=60, Y>=70).
    movable_passives = [r for r in fps if r not in locked_refs and not is_anchor_ref(r)]
    movable_passives.sort(key=lambda r: (
        0 if (r in {f"C{i}" for i in range(1, 16)}) else 1,
        -(fps[r].GetBoundingBox(False, False).GetWidth() * fps[r].GetBoundingBox(False, False).GetHeight()),
        r,
    ))

    placed_anchors = {r for r in placed_refs if is_anchor_ref(r)}
    non_u1_anchors = placed_anchors - {"U1"}
    reseeded_passives = 0

    for ref in movable_passives:
        # Ring U1 VCORE/VDD caps C1..C15 tightly around U1 perimeter on B.Cu (clear of POFV via shadow)
        if ref in {f"C{i}" for i in range(1, 16)}:
            idx = int(ref[1:]) - 1
            if idx < 6:
                sx, sy = 42.5 + idx * 2.5, 66.8
            elif idx < 12:
                sx, sy = 42.5 + (idx - 6) * 2.5, 81.2
            else:
                sx, sy = 41.2, 70.5 + (idx - 12) * 3.0
            n_vias_post += place_one(ref, sx, sy, 0.0, "B")
            continue

        if ref in sw305_shifts:
            sx, sy = sw305_shifts[ref]
            n_vias_post += place_one(ref, sx, sy, 0.0, "F")
            continue

        desired_side = "B" if ref in BCU_REFS else (p5_pos[ref][3] if ref in p5_pos else "F")
        rot = p5_pos[ref][2] if ref in p5_pos else 0.0

        # Determine whether inherited p5_pos is stale/drifted or violates domain boundaries
        drifted = ref not in p5_pos
        if not drifted:
            px, py = p5_pos[ref][0], p5_pos[ref][1]
            if not domain_ok(ref, px, py):
                drifted = True
            else:
                # Check distance to nearest non-power peer (using placed coords when available)
                sig_peers = set()
                for nname in ref_sig_nets.get(ref, ()):
                    for pr in net_refs[nname]:
                        if pr != ref:
                            sig_peers.add(pr)
                if sig_peers:
                    dists = []
                    for pr in sig_peers:
                        if pr in placed_refs:
                            pos = fps[pr].GetPosition()
                            dists.append(math.hypot(px - pos.x / 1e6, py - pos.y / 1e6))
                        elif pr in p5_pos:
                            dists.append(math.hypot(px - p5_pos[pr][0], py - p5_pos[pr][1]))
                    if dists and min(dists) > 12.0:
                        drifted = True

        # Also force-tighten critical switcher/TVS diodes & bypasses next to their host IC
        if ref in ("D200", "D201", "D400", "D401", "D404"):
            drifted = True

        if not drifted:
            sx, sy = p5_pos[ref][0], p5_pos[ref][1]
        else:
            reseeded_passives += 1
            # Prefer non-U1 anchor/IC/connector peers (e.g., U415, U437, U201, U203, U300, K400..403, J401, J402)
            seed = (
                peer_pad_centroid(ref, non_u1_anchors)
                or peer_pad_centroid(ref, placed_refs - {"U1"})
                or peer_pad_centroid(ref, placed_anchors)
                or peer_pad_centroid(ref, placed_refs)
            )
            if seed is None:
                # 2-hop lookup through signal peers to find a placed anchor
                two_hop_anchors = set()
                for nname in ref_sig_nets.get(ref, ()):
                    for pr in net_refs[nname]:
                        if pr == ref:
                            continue
                        for n2 in ref_sig_nets.get(pr, ()):
                            for pr2 in net_refs[n2]:
                                if pr2 in non_u1_anchors:
                                    two_hop_anchors.add(pr2)
                if two_hop_anchors:
                    pts = [(fps[a].GetPosition().x / 1e6, fps[a].GetPosition().y / 1e6) for a in two_hop_anchors]
                    seed = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
            if seed is None:
                seed = subsystem_power_seed(ref)
            sx, sy = seed
            rot = 0.0

        n_vias_post += place_one(ref, sx, sy, rot, desired_side)

    return n_vias_pre + n_vias_post, {
        "reseeded_anchors": reseeded_anchors,
        "reseeded_passives": reseeded_passives,
    }


def add_pofv_and_thermal_vias(
    board: pcbnew.BOARD,
    net_by_name: dict[str, pcbnew.NETINFO_ITEM],
    only_refs: set[str] | None = None,
    skip_refs: set[str] | None = None,
    include_pofv_fence: bool = True,
) -> tuple[list[tuple[float, float, float]], int]:
    count = 0
    existing_xy: list[tuple[float, float]] = [(v.GetPosition().x / 1e6, v.GetPosition().y / 1e6) for v in board.GetTracks() if v.Type() == pcbnew.PCB_VIA_T]
    obstacles: list[tuple[float, float, float]] = []

    def can_place_via(vx: float, vy: float, min_dist: float = 0.50) -> bool:
        for ex, ey in existing_xy:
            if (vx - ex) ** 2 + (vy - ey) ** 2 < min_dist ** 2:
                return False
        return True

    def drop_via(vx: float, vy: float, net_item: pcbnew.NETINFO_ITEM, diam: float, drill: float) -> None:
        nonlocal count
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pcbnew.VECTOR2I(mm(vx), mm(vy)))
        v.SetWidth(mm(diam))
        v.SetDrill(mm(drill))
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(net_item)
        board.Add(v)
        existing_xy.append((vx, vy))
        obstacles.append((vx, vy, max(diam / 2.0 + 0.14, drill / 2.0 + 0.25)))
        count += 1

    # 1. POFV 0.25/0.15 mm Via-in-Pad directly on U1 BGA power/GND/VCORE balls!
    gnd_net = net_by_name.get("GND")
    pofv_nets = {"GND", "/RA8P1 internal core regulator/MCU_VCORE", "+3V3_MCU", "+1V8_SYS"}
    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
    if include_pofv_fence and "U1" in fps:
        for pad in fps["U1"].Pads():
            n = pad.GetNetname()
            if (n in pofv_nets or n.startswith("+") or n.startswith("-")) and pad.GetNumber() not in ("",):
                px, py = pad.GetPosition().x / 1e6, pad.GetPosition().y / 1e6
                if can_place_via(px, py, min_dist=0.45):
                    drop_via(px, py, pad.GetNet(), 0.25, 0.15)

    # 2. Thermal via arrays inside ground-referenced exposed thermal pads (0.35 / 0.20 mm POFV, 1.0 mm pitch)
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref == "U309":
            continue  # U309 already has 12 embedded PTH thermal vias in footprint
        if only_refs is not None and ref not in only_refs:
            continue
        if skip_refs is not None and ref in skip_refs:
            continue
        for pad in fp.Pads():
            if pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            sx, sy = pad.GetSize().x / 1e6, pad.GetSize().y / 1e6
            if sx >= 1.4 and sy >= 1.4 and pad.GetNetname() == "GND":
                px, py = pad.GetPosition().x / 1e6, pad.GetPosition().y / 1e6
                nx = max(1, int((sx - 0.56) // 1.0) + 1)
                ny = max(1, int((sy - 0.56) // 1.0) + 1)
                for ix in range(nx):
                    for iy in range(ny):
                        vx = px + (ix - (nx - 1) / 2.0) * min(1.0, (sx - 0.60) / max(1, nx - 1)) if nx > 1 else px
                        vy = py + (iy - (ny - 1) / 2.0) * min(1.0, (sy - 0.60) / max(1, ny - 1)) if ny > 1 else py
                        if can_place_via(vx, vy, min_dist=0.65):
                            drop_via(vx, vy, pad.GetNet(), 0.35, 0.20)

    # 3. GND stitching fence isolating switchers (U419, U437) from quiet DAC/LDOs (U415, U420..U422)
    if include_pofv_fence and gnd_net is not None:
        for fx in (87.5,):
            for fy in [81.0 + i * 2.5 for i in range(7)]:
                if can_place_via(fx, fy, min_dist=0.8):
                    drop_via(fx, fy, gnd_net, 0.40, 0.20)
        for fy in (79.5,):
            for fx in [82.0 + i * 2.8 for i in range(9)]:
                if can_place_via(fx, fy, min_dist=0.8):
                    drop_via(fx, fy, gnd_net, 0.40, 0.20)

    return obstacles, count


def write_pro_and_dru(net_names: list[str], bga_nets: list[str]) -> None:
    if P5_REF_PCB.is_file():
        pro = json.loads((P5_REF_PCB.parent / "ereader_rev1.kicad_pro").read_text(encoding="utf-8"))
    else:
        pro = json.loads(OUT_PRO.read_text(encoding="utf-8"))

    pro["board"]["design_settings"]["rules"] = {
        "max_error": 0.005,
        "min_clearance": 0.1,
        "min_connection": 0.0,
        "min_copper_edge_clearance": 0.25,
        "min_groove_width": 0.0,
        "min_hole_clearance": 0.2,
        "min_hole_to_hole": 0.25,
        "min_microvia_diameter": 0.2,
        "min_microvia_drill": 0.1,
        "min_resolved_spokes": 2,
        "min_silk_clearance": 0.1,
        "min_text_height": 0.5,
        "min_text_thickness": 0.08,
        "min_through_hole_diameter": 0.15,
        "min_track_width": 0.09,
        "min_via_annular_width": 0.05,
        "min_via_diameter": 0.25,
        "solder_mask_to_copper_clearance": 0.0,
        "use_height_for_length_calcs": True,
    }
    pro["net_settings"]["classes"] = [
        {
            "bus_width": 12, "clearance": 0.1, "diff_pair_gap": 0.14, "diff_pair_via_gap": 0.25,
            "diff_pair_width": 0.14, "line_style": 0, "microvia_diameter": 0.25, "microvia_drill": 0.15,
            "name": "Default", "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": 2147483647,
            "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": 0.12, "tuning_profile": "",
            "via_diameter": 0.35, "via_drill": 0.2, "wire_width": 6,
        },
        {
            "bus_width": 12, "clearance": 0.1, "diff_pair_gap": 0.14, "diff_pair_via_gap": 0.25,
            "diff_pair_width": 0.10, "line_style": 0, "microvia_diameter": 0.25, "microvia_drill": 0.15,
            "name": "BGA_ESCAPE", "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": 4,
            "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": 0.10, "tuning_profile": "",
            "via_diameter": 0.25, "via_drill": 0.15, "wire_width": 6,
        },
        {
            "bus_width": 12, "clearance": 0.1, "diff_pair_gap": 0.14, "diff_pair_via_gap": 0.25,
            "diff_pair_width": 0.149, "line_style": 0, "microvia_diameter": 0.25, "microvia_drill": 0.15,
            "name": "DIFF90_USB", "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": 2,
            "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": 0.149, "tuning_profile": "",
            "via_diameter": 0.25, "via_drill": 0.15, "wire_width": 6,
        },
        {
            "bus_width": 12, "clearance": 0.1, "diff_pair_gap": 0.14, "diff_pair_via_gap": 0.25,
            "diff_pair_width": 0.116, "line_style": 0, "microvia_diameter": 0.25, "microvia_drill": 0.15,
            "name": "DIFF100_CSI2", "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": 3,
            "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": 0.116, "tuning_profile": "",
            "via_diameter": 0.25, "via_drill": 0.15, "wire_width": 6,
        },
        {
            "bus_width": 12, "clearance": 0.15, "diff_pair_gap": 0.14, "diff_pair_via_gap": 0.25,
            "diff_pair_width": 0.20, "line_style": 0, "microvia_diameter": 0.25, "microvia_drill": 0.15,
            "name": "AUDIO_SENSITIVE", "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": 5,
            "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": 0.20, "tuning_profile": "",
            "via_diameter": 0.35, "via_drill": 0.2, "wire_width": 6,
        },
        {
            "bus_width": 12, "clearance": 0.12, "diff_pair_gap": 0.16, "diff_pair_via_gap": 0.25,
            "diff_pair_width": 0.25, "line_style": 0, "microvia_diameter": 0.25, "microvia_drill": 0.15,
            "name": "PWR", "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": 1,
            "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": 0.35, "tuning_profile": "",
            "via_diameter": 0.40, "via_drill": 0.20, "wire_width": 6,
        },
    ]
    pro["net_settings"]["netclass_patterns"] = [
        {"netclass": "PWR", "pattern": "GND"},
        {"netclass": "PWR", "pattern": "VSYS*"},
        {"netclass": "PWR", "pattern": "VBUS*"},
        {"netclass": "PWR", "pattern": "+*"},
        {"netclass": "PWR", "pattern": "-*"},
        {"netclass": "PWR", "pattern": "*VCORE*"},
        {"netclass": "DIFF90_USB", "pattern": "*USB*_DP"},
        {"netclass": "DIFF90_USB", "pattern": "*USB*_DM"},
        {"netclass": "DIFF100_CSI2", "pattern": "CAM_CLK_*"},
        {"netclass": "DIFF100_CSI2", "pattern": "CAM_D0_*"},
        {"netclass": "DIFF100_CSI2", "pattern": "CAM_D1_*"},
        {"netclass": "AUDIO_SENSITIVE", "pattern": "*ES_DAC_*"},
        {"netclass": "AUDIO_SENSITIVE", "pattern": "DAC_L_*"},
        {"netclass": "AUDIO_SENSITIVE", "pattern": "DAC_R_*"},
        {"netclass": "AUDIO_SENSITIVE", "pattern": "*IEM_*"},
        {"netclass": "AUDIO_SENSITIVE", "pattern": "*DESK_L_*"},
        {"netclass": "AUDIO_SENSITIVE", "pattern": "*DESK_R_*"},
        {"netclass": "AUDIO_SENSITIVE", "pattern": "*HP_L_*"},
        {"netclass": "AUDIO_SENSITIVE", "pattern": "*HP_R_*"},
        {"netclass": "AUDIO_SENSITIVE", "pattern": "*JACK_*"},
        {"netclass": "AUDIO_SENSITIVE", "pattern": "*SENSE_*"},
    ] + [{"netclass": "BGA_ESCAPE", "pattern": n} for n in sorted(set(bga_nets))]
    OUT_PRO.write_text(json.dumps(pro, indent=2) + "\n", encoding="utf-8")

    OUT_DRU.write_text(
        '(version 1)\n'
        '(rule "JLCPCB 8L POFV Hole-to-Hole"\n'
        '  (severity error)\n'
        '  (constraint hole_to_hole (min 0.25mm))\n'
        ')\n'
        '(rule "JLCPCB 8L POFV Hole-to-Copper"\n'
        '  (severity error)\n'
        '  (constraint hole_clearance (min 0.20mm))\n'
        ')\n'
        '(rule "JLCPCB 8L Min Trace/Space"\n'
        '  (severity error)\n'
        '  (constraint clearance (min 0.10mm))\n'
        '  (constraint track_width (min 0.09mm))\n'
        ')\n',
        encoding="utf-8",
    )


def main() -> int:
    comps, nets = load_netlist()
    p5_pos = load_p5_positions()

    # Collect BGA signal nets touching U1, U101, U320 and write .kicad_pro/.kicad_dru BEFORE NewBoard
    # so KiCad's SettingsManager loads the updated netclasses into memory for ExportSpecctraDSN.
    bga_nets: list[str] = []
    for nname, nodes in nets.items():
        if not nname or nname.startswith("unconnected-"):
            continue
        if nname in ("GND", "VBUS_IN", "VBUS_PROT", "VSYS") or nname.startswith(("+", "-", "CAM_CLK_", "CAM_D0_", "CAM_D1_", "DAC_", "ES_DAC_", "IEM_", "DESK_", "JACK_")) or "VCORE" in nname or nname.endswith(("_DP", "_DM")):
            continue
        if any(r in ("U1", "U101", "U320") for r, _ in nodes):
            bga_nets.append(nname)
    write_pro_and_dru([k for k in sorted(nets.keys()) if k and not k.startswith("unconnected-")], bga_nets)

    board = pcbnew.NewBoard(str(OUT_PCB))
    board.SetCopperLayerCount(8)
    for lid, name, ltype in (
        (pcbnew.F_Cu, "F.Cu", pcbnew.LT_SIGNAL),
        (pcbnew.In1_Cu, "In1.Cu", pcbnew.LT_POWER),
        (pcbnew.In2_Cu, "In2.Cu", pcbnew.LT_SIGNAL),
        (pcbnew.In3_Cu, "In3.Cu", pcbnew.LT_POWER),
        (pcbnew.In4_Cu, "In4.Cu", pcbnew.LT_SIGNAL),
        (pcbnew.In5_Cu, "In5.Cu", pcbnew.LT_POWER),
        (pcbnew.In6_Cu, "In6.Cu", pcbnew.LT_MIXED),
        (pcbnew.B_Cu, "B.Cu", pcbnew.LT_SIGNAL),
    ):
        board.SetLayerName(lid, name)
        board.SetLayerType(lid, ltype)

    ds = board.GetDesignSettings()
    ds.m_TrackMinWidth = mm(0.09)
    ds.m_ViasMinSize = mm(0.25)
    ds.m_ViasMinDrill = mm(0.15)
    ds.m_MinClearance = mm(0.10)
    ds.m_HoleClearance = mm(0.20)
    ds.m_HoleToHoleMin = mm(0.25)
    ds.m_CopperEdgeClearance = mm(0.25)
    ds.m_SilkClearance = mm(0.10)

    add_rounded_edge_cuts(board)

    # RF keepout rule areas matching U309 and U405
    add_keepout_zone(board, 7.5, 1.0, 27.5, 8.6)
    add_keepout_zone(board, 81.4, 1.5, 104.6, 12.2)

    # Create ALL nets (including unconnected-* 1-pin nets for 0 schematic-parity mismatches)
    net_by_name: dict[str, pcbnew.NETINFO_ITEM] = {}
    for nname in sorted(nets.keys()):
        if not nname:
            continue
        ni = pcbnew.NETINFO_ITEM(board, nname)
        board.Add(ni)
        net_by_name[nname] = ni

    # Pin net map: (ref, pin) -> net_name
    pin_net: dict[tuple[str, str], str] = {}
    for nname, nodes in nets.items():
        if not nname:
            continue
        for r, p in nodes:
            pin_net[(r, p)] = nname

    # Load all 895 BOM footprints + 4 mounting holes with full schematic field parity
    for c in comps:
        fp = load_fp(c["footprint"])
        fp.SetReference(c["ref"])
        fp.SetValue(c["value"])
        if c.get("sheetname"):
            fp.SetSheetname(c["sheetname"])
        if c.get("sheetfile"):
            fp.SetSheetfile(c["sheetfile"])
        if c.get("path"):
            fp.SetPath(pcbnew.KIID_PATH(c["path"]))
        fp.SetDNP(bool(c.get("dnp", False)))
        fp.SetExcludedFromBOM(bool(c.get("exclude_from_bom", False)))
        for fname, fval in c.get("fields", {}).items():
            if not fname or fname in ("Reference", "Value", "Footprint"):
                continue
            fp.SetField(fname, fval)
            fld = fp.GetField(fname)
            if fld is None:
                fld = pcbnew.PCB_FIELD(fp, fp.GetNextFieldOrdinal(), fname)
                fld.SetText(fval)
                fp.Add(fld)
            fld.SetVisible(False)
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        for pad in fp.Pads():
            nname = pin_net.get((c["ref"], pad.GetNumber()))
            if nname and nname in net_by_name:
                pad.SetNet(net_by_name[nname])
        board.Add(fp)

    for mh_ref, (mx, my) in (("MH1", (4.0, 4.0)), ("MH2", (108.0, 4.0)), ("MH3", (4.0, 150.0)), ("MH4", (108.0, 150.0))):
        mh = load_fp("MountingHole:MountingHole_2.7mm_M2.5")
        mh.SetReference(mh_ref)
        mh.SetValue("MountingHole_2.7mm_M2.5")
        mh.SetPosition(pcbnew.VECTOR2I(mm(mx), mm(my)))
        mh.SetBoardOnly(True)
        mh.SetExcludedFromBOM(True)
        mh.SetExcludedFromPosFiles(True)
        mh.Reference().SetVisible(False)
        mh.Value().SetVisible(False)
        board.Add(mh)

    # Legalize placements & drop POFV/thermal/fence vias cleanly without pad/courtyard collisions
    n_vias, place_stats = legalize_placements(board, comps, nets, p5_pos, net_by_name)

    # Add solid GND planes on In1.Cu, In3.Cu, In5.Cu (PCB-DFM-006)
    # 0.12mm clearance & 0.09mm min-thickness allows continuous 0.10mm copper web between 0.65mm U1 POFV vias!
    gnd = net_by_name["GND"]
    for lid in (pcbnew.In1_Cu, pcbnew.In3_Cu, pcbnew.In5_Cu):
        add_copper_zone(board, lid, gnd, 0.4, 0.4, BOARD_W - 0.4, BOARD_H - 0.4, priority=0, clearance_mm=0.12, solid_pads=True)

    # Add clean disjoint power islands on In6.Cu (>= 0.60 mm split gaps, zero RF keepout overlap)
    # Compact around each subsystem cluster so open In6.Cu corridors carry residual stripline over solid In5.Cu GND!
    # RF keepouts: U309 (7.5..27.5, 1.0..8.6), U405 (81.4..104.6, 1.5..12.2)
    in6_islands = [
        ("+3V3_SYS",       28.2,   1.0,  77.0,  38.0),
        ("+3V3_RADIO",      1.0,   9.3,  26.0,  42.0),
        ("+3V3_AUDIO_DIG", 83.0,  12.9, 111.0,  64.0),
        ("+3V3_AON",        1.0,  46.0,  24.0, 102.0),
        ("+3V3_MCU",       41.0,  65.5,  57.5,  82.5),
        ("+5V0_AUDIO",     83.0,  68.1, 111.0,  87.8),
        ("-5V0_AUDIO",     83.0,  88.5, 111.0, 100.3),
        ("VSYS",            1.0, 108.0,  55.0, 153.0),
        ("+12V0_HP",       58.2, 101.0, 111.0, 126.8),
        ("-12V0_HP",       58.2, 127.5, 111.0, 153.0),
    ]
    # Assert strict >= 0.50 mm disjointness between In6.Cu islands and RF keepouts
    rf_kos = [(7.5, 1.0, 27.5, 8.6), (81.4, 1.5, 104.6, 12.2)]
    for i, (n1, ax0, ay0, ax1, ay1) in enumerate(in6_islands):
        for kx0, ky0, kx1, ky1 in rf_kos:
            assert not rects_overlap((ax0 - 0.50, ay0 - 0.50, ax1 + 0.50, ay1 + 0.50), (kx0, ky0, kx1, ky1)), (
                f"In6 island {n1} intrudes within 0.50 mm of RF keepout {(kx0, ky0, kx1, ky1)}"
            )
        for n2, bx0, by0, bx1, by1 in in6_islands[i + 1:]:
            assert not rects_overlap((ax0 - 0.25, ay0 - 0.25, ax1 + 0.25, ay1 + 0.25), (bx0 - 0.25, by0 - 0.25, bx1 + 0.25, by1 + 0.25)), (
                f"In6 islands {n1} and {n2} have < 0.50 mm split gap"
            )
    for nname, x0, y0, x1, y1 in in6_islands:
        if nname in net_by_name:
            add_copper_zone(board, pcbnew.In6_Cu, net_by_name[nname], x0, y0, x1, y1, priority=1, clearance_mm=0.12, solid_pads=True)

    # Local B.Cu high-current fill for MCU_VCORE directly under U1
    if "/RA8P1 internal core regulator/MCU_VCORE" in net_by_name:
        add_copper_zone(
            board, pcbnew.B_Cu, net_by_name["/RA8P1 internal core regulator/MCU_VCORE"],
            42.5, 68.5, 55.5, 79.5, priority=1, clearance_mm=0.14, solid_pads=True,
        )

    # Local F.Cu high-current & switching copper pours (priority=2)
    fcu_local_pours: list[tuple[str, list[tuple[float, float]]]] = [
        # Tight MCU_SW polygon linking U1 SW balls (A7/A8/B7/B8 @ 47.7..48.35, 68.8..69.45) to L1 pad 1 (45.3, 62.2)
        ("/RA8P1 internal core regulator/MCU_SW", [
            (44.2, 60.5), (46.8, 60.5), (49.0, 67.8), (49.0, 69.8), (47.2, 69.8), (47.2, 67.5), (44.2, 64.2),
        ]),
        # Compact VBUS_IN pour around J200 -> Q200 -> U201
        ("VBUS_IN", [
            (11.6, 126.4), (16.4, 126.4), (16.4, 145.6), (11.6, 145.6),
        ]),
        # Compact VBUS_PROT pour around Q201 -> U201 -> U213
        ("VBUS_PROT", [
            (16.9, 128.6), (23.2, 128.6), (23.2, 138.2), (16.9, 138.2),
        ]),
        # Compact VSYS local pour around U213 (BQ25798) power-path pins & L200
        ("VSYS", [
            (31.8, 115.0), (38.2, 115.0), (38.2, 122.0), (31.8, 122.0),
        ]),
        # Tight L406 switcher pour near U419 (SW pin 6 -> L406 pad 1)
        ("Net-(D404-K)", [
            (80.6, 84.8), (85.2, 84.8), (85.2, 90.6), (80.6, 90.6),
        ]),
        # Tight L407 switcher pour near U437 (SW1 pins 1/24 -> L407 pad 2)
        ("Net-(D400-A)", [
            (98.5, 99.8), (109.2, 99.8), (109.2, 103.4), (98.5, 103.4),
        ]),
        # Tight L408 switcher pour near U437 (SWA2 pin 12 -> L408 pad 2 & C459 pad 1)
        ("Net-(U437-SWA2)", [
            (93.4, 105.1), (109.2, 105.1), (109.2, 108.4), (93.4, 108.4),
        ]),
        # Tight L409 switcher pour near U437 (SWB2 pin 13 -> L409 pad 1)
        ("Net-(D401-K)", [
            (102.2, 108.9), (107.2, 108.9), (107.2, 113.2), (102.2, 113.2),
        ]),
    ]
    n_fcu_pours = 0
    for nname, poly_pts in fcu_local_pours:
        if nname in net_by_name:
            add_copper_poly_zone(
                board, pcbnew.F_Cu, net_by_name[nname], poly_pts,
                priority=2, clearance_mm=0.14, solid_pads=True,
            )
            n_fcu_pours += 1

    pcbnew.SaveBoard(str(OUT_PCB), board)

    # Patch exact JLC08161H-3313 stackup + missing ki_fp_filters properties into saved .kicad_pcb
    pcb_txt = OUT_PCB.read_text(encoding="utf-8")
    pcb_txt, n_sub = re.subn(r'\t\t\(stackup\b.*?\n\t\t\)', JLC08161H_STACKUP, pcb_txt, count=1, flags=re.S)
    if n_sub == 0:
        pcb_txt, _ = re.subn(r'(\t\t\(pcbplotparams\b)', JLC08161H_STACKUP + '\n\\1', pcb_txt, count=1)
    # KiCad pcbnew SaveBoard omits user-level 'ki_fp_filters' field on footprints; restore for 0 schematic-parity warnings
    ki_fp_map = {c["ref"]: c["fields"]["ki_fp_filters"] for c in comps if c["fields"].get("ki_fp_filters")}
    for ref_k, fval in ki_fp_map.items():
        pat = r'(\(property "Reference" "' + re.escape(ref_k) + r'".*?\n\t\t\))'
        if f'(property "Reference" "{ref_k}"' in pcb_txt:
            rep = (
                f'\\1\n\t\t(property "ki_fp_filters" "{fval}"\n'
                f'\t\t\t(at 0 0 0)\n\t\t\t(layer "F.Fab")\n\t\t\t(hide yes)\n'
                f'\t\t\t(effects (font (size 1 1) (thickness 0.15)))\n\t\t)'
            )
            pcb_txt = re.sub(pat, rep, pcb_txt, count=1, flags=re.S)
    OUT_PCB.write_text(pcb_txt, encoding="utf-8")

    # Reload cleanly to verify
    board2 = pcbnew.LoadBoard(str(OUT_PCB))
    print(json.dumps({
        "footprints_total": len(board2.GetFootprints()),
        "pofv_thermal_vias": n_vias,
        "zones": board2.GetAreaCount(),
        "fcu_local_pours": n_fcu_pours,
        "placement": place_stats,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
