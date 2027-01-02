#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""300-DPI dimensioned orthographic PCB and enclosure CAD blueprint generators."""

from __future__ import annotations

import json
import re

import matplotlib.gridspec as gridspec
import numpy as np
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

from fig_common import (
    ASSETS_V2,
    C_AMBER,
    C_BLUE,
    C_CRIMSON,
    C_MUTED,
    C_NAVY,
    C_PURPLE,
    C_SLATE,
    C_TEAL,
    MECH_ENV_PATH,
    PCB_PATH,
    REPO_ROOT,
    plt,
)


def _draw_dim_h(ax, x1: float, x2: float, y: float, label: str, y_ext: float | None = None,
                text_offset: float = 2.8, fontsize: float = 7.2, color: str = C_SLATE) -> None:
    if y_ext is not None:
        ax.plot([x1, x1], [y_ext, y], color=C_MUTED, lw=0.55, ls="-")
        ax.plot([x2, x2], [y_ext, y], color=C_MUTED, lw=0.55, ls="-")
    ax.annotate("", xy=(x1, y), xytext=(x2, y),
                arrowprops=dict(arrowstyle="<->", color=color, lw=0.85, shrinkA=0, shrinkB=0))
    ax.text((x1 + x2) / 2.0, y + text_offset, label, ha="center", va="center",
            fontsize=fontsize, fontweight="bold", color=color,
            bbox=dict(boxstyle="square,pad=0.12", fc="white", ec="none", alpha=0.88))


def _draw_dim_v(ax, y1: float, y2: float, x: float, label: str, x_ext: float | None = None,
                text_offset: float = -3.4, fontsize: float = 7.2, color: str = C_SLATE) -> None:
    if x_ext is not None:
        ax.plot([x_ext, x], [y1, y1], color=C_MUTED, lw=0.55, ls="-")
        ax.plot([x_ext, x], [y2, y2], color=C_MUTED, lw=0.55, ls="-")
    ax.annotate("", xy=(x, y1), xytext=(x, y2),
                arrowprops=dict(arrowstyle="<->", color=color, lw=0.85, shrinkA=0, shrinkB=0))
    ax.text(x + text_offset, (y1 + y2) / 2.0, label, ha="center", va="center", rotation=90,
            fontsize=fontsize, fontweight="bold", color=color,
            bbox=dict(boxstyle="square,pad=0.12", fc="white", ec="none", alpha=0.88))


def _parse_pcb_testpoints() -> list[dict]:
    """Parse all TP* coordinates, layer, and net name directly from ereader_rev1.kicad_pcb."""
    txt = PCB_PATH.read_text(encoding="utf-8", errors="replace")
    fps = re.split(r"\n\t\(footprint ", txt)[1:]
    tps = []
    for fp in fps:
        m_ref = re.search(r'\(property "Reference" "([^"]+)"', fp)
        m_at = re.search(r"\(at ([-0-9.]+) ([-0-9.]+)", fp)
        m_lay = re.search(r'\(layer "([^"]+)"', fp)
        m_net = re.search(r'\(net \d+ "([^"]+)"\)', fp)
        if not (m_ref and m_at):
            continue
        ref = m_ref.group(1)
        if not ref.startswith("TP"):
            continue
        num_m = re.search(r"\d+", ref)
        tps.append({
            "ref": ref,
            "num": int(num_m.group()) if num_m else 9999,
            "x_mm": round(float(m_at.group(1)), 2),
            "y_mm": round(float(m_at.group(2)), 2),
            "layer": m_lay.group(1) if m_lay else "B.Cu",
            "net": m_net.group(1) if m_net else "",
        })
    tps.sort(key=lambda d: (d["num"], d["ref"]))
    return tps


def gen_pcb_dimensioned_drawing() -> dict:
    """Generate 300-DPI orthographic PCB blueprint with edge datums, 42 TPs & 8L stackup."""
    tps = _parse_pcb_testpoints()

    fig = plt.figure(figsize=(11.2, 6.6), constrained_layout=True)
    gs = gridspec.GridSpec(1, 3, figure=fig, width_ratios=[1.22, 1.18, 0.85], wspace=0.06)
    ax_geo = fig.add_subplot(gs[0, 0])
    ax_tp = fig.add_subplot(gs[0, 1])
    ax_st = fig.add_subplot(gs[0, 2])

    # ---- Panel (a): Orthographic PCB Edge Datums, Mounting Holes & Keepouts ----
    ax_geo.set_aspect("equal")
    ax_geo.set_xlim(-22, 134)
    ax_geo.set_ylim(176, -20)  # KiCad +Y downward
    ax_geo.grid(True, color="#E2E8F0", lw=0.45, ls=":")
    ax_geo.set_xticks(range(0, 120, 20))
    ax_geo.set_yticks(range(0, 160, 20))
    ax_geo.set_xlabel("KiCad X (mm)", fontsize=7.8)
    ax_geo.set_ylabel("KiCad Y (mm)", fontsize=7.8)

    # Board outline (112 x 154, R2.0)
    ax_geo.add_patch(FancyBboxPatch((0, 0), 112.0, 154.0, boxstyle="round,pad=0,rounding_size=2.0",
                                    fc="#F8FAFC", ec=C_NAVY, lw=1.4, zorder=1))

    # Quiet SE Audio Bay (X>=60, Y>=70)
    ax_geo.add_patch(Rectangle((60.0, 70.0), 52.0, 84.0, fc="#CCFBF1", ec=C_TEAL,
                               lw=0.95, ls="--", alpha=0.45, hatch="///", zorder=2))
    ax_geo.text(86.0, 108.0, "QUIET SE\nANALOG BAY\nX ≥ 60, Y ≥ 70", ha="center", va="center",
                fontsize=7.2, fontweight="bold", color="#0F766E",
                bbox=dict(boxstyle="round,pad=0.2", fc="white", ec=C_TEAL, lw=0.65, alpha=0.92), zorder=6)

    # RF Keepouts: U309 (ESP32-C6) & U405 (FSC-BT1058)
    ax_geo.add_patch(Rectangle((7.3, 1.5), 20.0, 26.0, fc="#FEE2E2", ec=C_CRIMSON,
                               lw=0.9, ls="-.", alpha=0.65, hatch="xxx", zorder=3))
    ax_geo.text(17.3, 15.0, "U309\nESP32-C6\nRF Keepout", ha="center", va="center",
                fontsize=6.4, fontweight="bold", color=C_CRIMSON,
                bbox=dict(boxstyle="square,pad=0.12", fc="white", ec="none", alpha=0.82), zorder=5)

    ax_geo.add_patch(Rectangle((81.4, 2.2), 23.2, 33.1, fc="#FEE2E2", ec=C_CRIMSON,
                               lw=0.9, ls="-.", alpha=0.65, hatch="xxx", zorder=3))
    ax_geo.text(93.0, 18.8, "U405\nFSC-BT1058\nRF Keepout", ha="center", va="center",
                fontsize=6.4, fontweight="bold", color=C_CRIMSON,
                bbox=dict(boxstyle="square,pad=0.12", fc="white", ec="none", alpha=0.82), zorder=5)

    # Mounting holes MH1..MH4 (Ø2.70 mm)
    for _ref, mx, my in [("MH1", 4.0, 4.0), ("MH2", 108.0, 4.0), ("MH3", 4.0, 150.0), ("MH4", 108.0, 150.0)]:
        ax_geo.add_patch(Circle((mx, my), 1.35, fc="white", ec=C_NAVY, lw=1.0, zorder=5))
        ax_geo.add_patch(Circle((mx, my), 2.5, fc="none", ec=C_SLATE, lw=0.55, ls=":", zorder=4))
        ax_geo.plot([mx - 2.6, mx + 2.6], [my, my], color=C_SLATE, lw=0.5, zorder=5)
        ax_geo.plot([mx, mx], [my - 2.6, my + 2.6], color=C_SLATE, lw=0.5, zorder=5)

    # Key edge connectors & FPCs
    connectors = [
        ("J200 USB-C", 8.6, 142.1, 10.8, 11.7, C_NAVY),
        ("J401 3.5mm", 70.5, 139.7, 10.5, 14.5, C_BLUE),
        ("J402 4.4mm", 90.6, 131.4, 10.8, 22.8, C_SLATE),
        ("J100 uSD", 0.8, 49.6, 19.4, 16.8, C_AMBER),
        ("J300 EPD", 27.8, 2.4, 21.4, 4.9, C_SLATE),
        ("J301 TP", 49.8, 2.4, 9.4, 4.9, C_SLATE),
        ("J302 FL", 60.8, 2.4, 7.4, 4.9, C_SLATE),
        ("J304 CAM", 29.0, 35.1, 22.0, 6.4, C_TEAL),
    ]
    for _lbl, x, y, w, h, col in connectors:
        ax_geo.add_patch(Rectangle((x, y), w, h, fc="white", ec=col, lw=1.0, zorder=4))
    ax_geo.text(50.5, 11.0, "J300 / J301 / J302\n(38.5 / 54.5 / 64.5, 4.8)", ha="center", va="top",
                fontsize=5.8, color=C_SLATE, fontweight="bold", zorder=6)
    ax_geo.text(40.0, 44.0, "J304 CSI-2 (40.0, 38.5)", ha="center", va="top", fontsize=6.0, color=C_TEAL, fontweight="bold")
    ax_geo.text(22.5, 58.0, "J100 microSD\n(10.5, 58.0)", ha="left", va="center", fontsize=6.2, color=C_AMBER, fontweight="bold")

    # Side switches SW300..SW305 (X=2.25)
    for sw_y in [79.0, 85.5, 92.0, 98.5, 105.0, 138.5]:
        ax_geo.add_patch(Rectangle((0.2, sw_y - 2.3), 3.8, 4.6, fc="#FEF3C7", ec=C_AMBER, lw=0.8, zorder=5))
    ax_geo.annotate("SW300–SW304 (X=2.25)\nY=79.0–105.0 (6.5 pitch)", xy=(3.8, 92.0), xytext=(11.5, 92.0),
                    fontsize=6.1, color=C_AMBER, fontweight="bold", va="center",
                    arrowprops=dict(arrowstyle="->", color=C_AMBER, lw=0.8),
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec=C_AMBER, lw=0.5), zorder=7)
    ax_geo.annotate("SW305 Shutter\n(2.25, 138.5)", xy=(3.8, 138.5), xytext=(11.5, 133.0),
                    fontsize=6.1, color=C_CRIMSON, fontweight="bold", va="center",
                    arrowprops=dict(arrowstyle="->", color=C_CRIMSON, lw=0.8),
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec=C_CRIMSON, lw=0.5), zorder=7)

    # Bottom-side B.Cu sensors: U321 ALS (75.0, 8.0) & U322 Hall (4.5, 72.0)
    ax_geo.add_patch(Rectangle((73.5, 6.7), 3.0, 2.6, fc="#EDE9FE", ec=C_PURPLE, lw=0.95, ls="--", zorder=6))
    ax_geo.annotate("U321 ALS (B.Cu)\n(75.0, 8.0)", xy=(75.0, 8.0), xytext=(64.0, 28.0),
                    fontsize=6.1, color=C_PURPLE, fontweight="bold", ha="center",
                    arrowprops=dict(arrowstyle="->", color=C_PURPLE, lw=0.8),
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec=C_PURPLE, lw=0.5), zorder=7)
    ax_geo.add_patch(Rectangle((2.6, 70.3), 3.9, 3.4, fc="#EDE9FE", ec=C_PURPLE, lw=0.95, ls="--", zorder=6))
    ax_geo.annotate("U322 Hall (B.Cu)\n(4.5, 72.0)", xy=(4.5, 72.0), xytext=(22.0, 72.0),
                    fontsize=6.1, color=C_PURPLE, fontweight="bold", va="center",
                    arrowprops=dict(arrowstyle="->", color=C_PURPLE, lw=0.8),
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec=C_PURPLE, lw=0.5), zorder=7)

    # Bottom I/O edge datum callouts
    ax_geo.annotate("J200 USB-C\nX=14.0, Y=148.0", xy=(14.0, 153.8), xytext=(22.0, 167.5),
                    fontsize=6.2, color=C_NAVY, fontweight="bold", ha="center",
                    arrowprops=dict(arrowstyle="->", color=C_NAVY, lw=0.8))
    ax_geo.annotate("J401 3.5mm\nX=76.0, Y=152.0", xy=(76.0, 154.0), xytext=(68.0, 167.5),
                    fontsize=6.2, color=C_BLUE, fontweight="bold", ha="center",
                    arrowprops=dict(arrowstyle="->", color=C_BLUE, lw=0.8))
    ax_geo.annotate("J402 4.4mm\nX=96.0, Y=150.4", xy=(96.0, 154.0), xytext=(105.0, 167.5),
                    fontsize=6.2, color=C_SLATE, fontweight="bold", ha="center",
                    arrowprops=dict(arrowstyle="->", color=C_SLATE, lw=0.8))

    # Overall dimension lines
    _draw_dim_h(ax_geo, 0.0, 112.0, -11.5, "112.00 mm (4× R2.00)", y_ext=0.0, text_offset=-3.8)
    _draw_dim_h(ax_geo, 4.0, 108.0, -5.0, "104.00 (MH1–MH2, Ø2.70)", y_ext=4.0, text_offset=-2.6, fontsize=6.4, color=C_MUTED)
    _draw_dim_v(ax_geo, 0.0, 154.0, -13.0, "154.00 mm", x_ext=0.0, text_offset=-4.2)
    _draw_dim_v(ax_geo, 4.0, 150.0, 121.0, "146.00 (MH1–MH3)", x_ext=108.0, text_offset=4.2, fontsize=6.4, color=C_MUTED)

    ax_geo.set_title("(a) PCB Outline, Edge Datums, RF Keepouts & Bay Map", fontsize=8.4)

    # ---- Panel (b): 42-Point Test-Point Probe Map (TP1..TP404) ----
    ax_tp.set_aspect("equal")
    ax_tp.set_xlim(-8, 120)
    ax_tp.set_ylim(162, -8)
    ax_tp.grid(True, color="#E2E8F0", lw=0.45, ls=":")
    ax_tp.set_xticks(range(0, 120, 20))
    ax_tp.set_yticks(range(0, 160, 20))
    ax_tp.set_xlabel("KiCad X (mm)", fontsize=7.8)
    ax_tp.set_ylabel("KiCad Y (mm)", fontsize=7.8)

    ax_tp.add_patch(FancyBboxPatch((0, 0), 112.0, 154.0, boxstyle="round,pad=0,rounding_size=2.0",
                                   fc="#FFFFFF", ec=C_NAVY, lw=1.2, zorder=1))
    ax_tp.add_patch(Rectangle((60.0, 70.0), 52.0, 84.0, fc="#F0FDFA", ec=C_TEAL, lw=0.6, ls=":", zorder=1))

    # Group TPs by domain and plot with crisp uncluttered callouts
    for tp in tps:
        n = tp["num"]
        x, y = tp["x_mm"], tp["y_mm"]
        if n < 100:
            col, mk = C_NAVY, "s"
        elif n < 300:
            col, mk = C_CRIMSON, "o"
        elif n < 400:
            col, mk = C_TEAL, "^"
        else:
            col, mk = C_PURPLE, "D"
        ax_tp.plot(x, y, marker=mk, color=col, ms=4.3, mec="white", mew=0.4, zorder=5)

    # Label sparse TPs individually and tight clusters cleanly
    cluster_refs = {
        "TP200", "TP201", "TP202", "TP205", "TP206", "TP208", "TP209",
        "TP210", "TP211", "TP212", "TP213", "TP214", "TP215", "TP217", "TP218",
        "TP300", "TP301", "TP302", "TP303", "TP304",
        "TP400", "TP401", "TP402", "TP403", "TP404",
    }
    label_offsets = {
        "TP1": (0, 6.0), "TP2": (11, -3.5),
        "TP203": (9, 5.5), "TP204": (-1.0, -7.5), "TP207": (11, -4.5), "TP216": (13, 3.0),
        "TP305": (10, 5.0), "TP306": (-9, 6.5), "TP307": (14, 0.0),
        "TP308": (12, -2.5), "TP309": (-11, 4.5), "TP310": (12, 4.0),
        "TP311": (12, 0.0), "TP312": (12, 0.0), "TP313": (-10, 4.5), "TP314": (13, 0.0),
        "TP315": (14, 0.0),
    }
    for tp in tps:
        r = tp["ref"]
        if r in cluster_refs:
            continue
        dx, dy = label_offsets.get(r, (7, -3))
        col = C_NAVY if tp["num"] < 100 else (C_CRIMSON if tp["num"] < 300 else C_TEAL)
        ax_tp.annotate(r, xy=(tp["x_mm"], tp["y_mm"]), xytext=(tp["x_mm"] + dx, tp["y_mm"] + dy),
                       fontsize=5.8, fontweight="bold", color=col, ha="center", va="center",
                       arrowprops=dict(arrowstyle="-", color=col, lw=0.55), zorder=6)

    # Clean cluster callout boxes for dense regular grids
    ax_tp.add_patch(Rectangle((24.0, 112.0), 22.0, 17.5, fc="none", ec=C_CRIMSON, lw=0.75, ls="--", zorder=4))
    ax_tp.annotate(
        "Power Grid (15× B.Cu)\nRow1 Y=114: TP200–202\nRow2 Y=118.5: TP205,206,208,209\nRow3 Y=123: TP210–214\nRow4 Y=127.5: TP215,217,218",
        xy=(46.0, 120.0), xytext=(83.0, 122.0), fontsize=5.6, color=C_CRIMSON, fontweight="bold",
        ha="center", va="center",
        arrowprops=dict(arrowstyle="->", color=C_CRIMSON, lw=0.8),
        bbox=dict(boxstyle="round,pad=0.22", fc="white", ec=C_CRIMSON, lw=0.65, alpha=0.95), zorder=7,
    )
    ax_tp.add_patch(Rectangle((33.5, 2.0), 14.5, 11.2, fc="none", ec=C_TEAL, lw=0.75, ls="--", zorder=4))
    ax_tp.annotate("EPD HV Cluster (B.Cu)\nTP300–TP304\n(VPOS/VNEG/VDDH/VEE/VCOM)",
                   xy=(43.0, 13.2), xytext=(56.0, 26.0), fontsize=5.5, color=C_TEAL, fontweight="bold",
                   ha="center", va="center",
                   arrowprops=dict(arrowstyle="->", color=C_TEAL, lw=0.8),
                   bbox=dict(boxstyle="round,pad=0.2", fc="white", ec=C_TEAL, lw=0.65, alpha=0.95), zorder=7)
    ax_tp.add_patch(Rectangle((84.5, 42.5), 17.2, 12.0, fc="none", ec=C_PURPLE, lw=0.75, ls="--", zorder=4))
    ax_tp.annotate("Audio Rail Cluster (B.Cu)\nTP400–TP404\n(±5V0, ±12V0, DAC/REF)",
                   xy=(93.0, 54.5), xytext=(86.0, 74.0), fontsize=5.6, color=C_PURPLE, fontweight="bold",
                   ha="center", va="center",
                   arrowprops=dict(arrowstyle="->", color=C_PURPLE, lw=0.8),
                   bbox=dict(boxstyle="round,pad=0.2", fc="white", ec=C_PURPLE, lw=0.65, alpha=0.95), zorder=7)

    # Legend for TP markers
    h_leg = [
        plt.Line2D([0], [0], marker="s", color="w", mfc=C_NAVY, ms=5, label="MCU F.Cu (2)"),
        plt.Line2D([0], [0], marker="o", color="w", mfc=C_CRIMSON, ms=5, label="Power B.Cu (19)"),
        plt.Line2D([0], [0], marker="^", color="w", mfc=C_TEAL, ms=5, label="Periph B.Cu (16)"),
        plt.Line2D([0], [0], marker="D", color="w", mfc=C_PURPLE, ms=5, label="Audio B.Cu (5)"),
    ]
    ax_tp.legend(handles=h_leg, loc="lower right", fontsize=5.8, framealpha=0.95)
    ax_tp.set_title(f"(b) {len(tps)}-Point Probe Map (TP1–TP404)", fontsize=8.4)

    # ---- Panel (c): JLC08161H-3313 8-Layer Micron Dielectric Cross-Section ----
    ax_st.set_xlim(0, 100)
    ax_st.set_ylim(0, 100)
    ax_st.axis("off")

    layers = [
        ("F.Mask",  "10 µm",  "Soldermask",                   "#15803D", 2.2),
        ("F.Cu",    "35 µm",  "1 oz · 50Ω SE / 90Ω USB / 100Ω CSI", "#D97706", 4.4),
        ("PP 3313", "100 µm", "FR4 Prepreg (εr = 4.1)",       "#E2E8F0", 5.6),
        ("In1.Cu",  "15.2 µm","0.5 oz · SOLID GND PLANE",     "#B45309", 3.4),
        ("Core 1",  "150 µm", "FR4 Core (εr = 4.4)",          "#CBD5E1", 6.2),
        ("In2.Cu",  "15.2 µm","0.5 oz · 50Ω Stripline Sig",   "#D97706", 3.4),
        ("PP 3",    "145 µm", "FR4 Prepreg (εr = 4.1)",       "#E2E8F0", 5.8),
        ("In3.Cu",  "15.2 µm","0.5 oz · SOLID GND PLANE",     "#B45309", 3.4),
        ("Core 2",  "700 µm", "Central FR4 Core (εr = 4.4)",  "#94A3B8", 14.2),
        ("In4.Cu",  "15.2 µm","0.5 oz · 50Ω Stripline Sig",   "#D97706", 3.4),
        ("PP 5",    "145 µm", "FR4 Prepreg (εr = 4.1)",       "#E2E8F0", 5.8),
        ("In5.Cu",  "15.2 µm","0.5 oz · SOLID GND PLANE",     "#B45309", 3.4),
        ("Core 3",  "150 µm", "FR4 Core (εr = 4.4)",          "#CBD5E1", 6.2),
        ("In6.Cu",  "15.2 µm","0.5 oz · 10 Power Islands/Mix","#D97706", 3.4),
        ("PP 3313", "100 µm", "FR4 Prepreg (εr = 4.1)",       "#E2E8F0", 5.6),
        ("B.Cu",    "35 µm",  "1 oz · Decoupling, ALS & TPs", "#D97706", 4.4),
        ("B.Mask",  "10 µm",  "Soldermask",                   "#15803D", 2.2),
    ]
    y_cur = 92.0
    for name, thk, desc, col, h in layers:
        y_bot = y_cur - h
        ax_st.add_patch(Rectangle((4, y_bot), 36, h, fc=col, ec=C_NAVY, lw=0.55))
        tc = "white" if col in ("#15803D", "#B45309", "#D97706") else C_NAVY
        if h >= 3.2:
            ax_st.text(22, y_bot + h / 2.0, f"{name} ({thk})", ha="center", va="center",
                       fontsize=5.8, fontweight="bold", color=tc)
        ax_st.text(42.5, y_bot + h / 2.0, desc if h >= 3.2 else f"{name} ({thk}) · {desc}",
                   ha="left", va="center", fontsize=5.8, color=C_NAVY)
        y_cur = y_bot

    ax_st.annotate("", xy=(1.8, 92.0), xytext=(1.8, y_cur),
                   arrowprops=dict(arrowstyle="<->", color=C_SLATE, lw=0.9))
    ax_st.text(-1.2, (92.0 + y_cur) / 2.0, "1.60 mm Nominal (ENIG + VIPPO/POFV)",
               ha="center", va="center", rotation=90, fontsize=6.6, fontweight="bold", color=C_SLATE)
    ax_st.set_title("(c) JLC08161H-3313 8-Layer Stackup", fontsize=8.4)

    out_path = ASSETS_V2 / "pcb_dimensioned_drawing.png"
    fig.savefig(out_path)
    plt.close(fig)
    return {
        "file": str(out_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "board_mm": [112.0, 154.0, 1.6],
        "testpoint_count": len(tps),
        "stackup_code": "JLC08161H-3313",
        "caption": "Dimensioned orthographic PCB blueprint (112.00 x 154.00 mm, R2.00 corners), mounting holes MH1-MH4, edge I/O datums, RF keepouts, Quiet SE Analog Bay, 42-point TP1-TP404 bench probe map, and JLC08161H-3313 8-layer dielectric stackup.",
    }


def gen_enclosure_dimensioned_drawing() -> dict:
    """Generate 300-DPI V2.5 multi-view & cutaway mechanical CAD blueprint."""
    env = json.loads(MECH_ENV_PATH.read_text(encoding="utf-8"))
    disp_w, disp_h, disp_t = env["display_module"]["outline_mm"]
    act_w, act_h = env["display_module"]["active_area_mm"]
    disp_cx, disp_cy = env["display_module"]["cad_center_xy_mm"]
    batt_l, batt_w, batt_t = env["battery_pack"]["dimensions_mm"]
    batt_cx, batt_cy = env["battery_pack"]["cad_center_xy_mm"]
    tim_t = float(env["thermal_spec"]["tim_pad_thickness_mm"])

    mh = {x["ref"]: x["cad_xy_mm"] for x in env["mounting_holes"]}
    ports = {x["ref"]: x["cad_xy_mm"] for x in env["io_ports"]}
    port_objs = {x["ref"]: x for x in env["io_ports"]}
    btns = {x["ref"]: x["cad_xy_mm"] for x in env["buttons"]}
    opt = {x["ref"]: x["cad_xy_mm"] for x in env["optical_and_sensors"]}

    case_w, case_h, _case_cy, case_r = 123.0, 172.0, 4.0, 5.0
    y_bot, y_top, y_rf = -82.0, 90.0, 63.50
    boss_xy = [(-58.3, 42.0), (-58.3, 6.0), (-58.3, -52.0), (58.3, 42.0), (58.3, 6.0), (58.3, -52.0)]
    als_x, als_y = opt["U321"]
    d306_x, d306_y = opt["D306"]  # V2.5: (+25.5, +42.0)
    cam_x, cam_y = env.get("enclosure_v25", {}).get("camera_lens_cad_xy_mm", [41.0, d306_y])
    mic_x, mic_y = port_objs["MK400"]["acoustic_port_cad_xy_mm"]  # (-9.82, -74.80)
    j35_z = float(port_objs["J401"].get("barrel_centerline_z_cad_mm", 13.45))

    fig = plt.figure(figsize=(11.4, 7.0), constrained_layout=True)
    gs = gridspec.GridSpec(2, 3, figure=fig, width_ratios=[1.05, 1.05, 1.18], height_ratios=[1.22, 0.90], wspace=0.08, hspace=0.14)
    ax_fr = fig.add_subplot(gs[:, 0])
    ax_rr = fig.add_subplot(gs[:, 1])
    ax_bt = fig.add_subplot(gs[0, 2])
    ax_z = fig.add_subplot(gs[1, 2])

    # ---- Panel (a): Front Elevation (+Z Bezel, 360° PC Radome & +X MicroSD Door) ----
    ax_fr.set_aspect("equal")
    ax_fr.set_xlim(-82, 90)
    ax_fr.set_ylim(-102, 112)
    ax_fr.grid(True, color="#E2E8F0", lw=0.45, ls=":")
    ax_fr.set_xlabel("CAD X (mm)", fontsize=7.6)
    ax_fr.set_ylabel("CAD Y (mm)", fontsize=7.6)

    ax_fr.add_patch(FancyBboxPatch((-case_w/2, y_bot), case_w, case_h, boxstyle=f"round,pad=0,rounding_size={case_r}",
                                   fc="#F1F5F9", ec=C_NAVY, lw=1.35, zorder=1))
    ax_fr.add_patch(Rectangle((-case_w/2, y_rf), case_w, y_top - y_rf, fc="#DBEAFE", ec=C_BLUE,
                              lw=0.85, ls="--", alpha=0.55, zorder=2))
    ax_fr.axhline(y_rf, xmin=0.11, xmax=0.84, color=C_BLUE, lw=1.1, ls="-.", zorder=3)
    ax_fr.text(14.0, 77.0, "360° PC Radome\nY = +63.5..+90.0", ha="center", va="center",
               fontsize=6.4, fontweight="bold", color=C_SLATE,
               bbox=dict(boxstyle="round,pad=0.16", fc="white", ec=C_BLUE, lw=0.55), zorder=6)

    ax_fr.add_patch(Rectangle((disp_cx - disp_w/2, disp_cy - disp_h/2), disp_w, disp_h,
                              fc="none", ec=C_MUTED, lw=0.8, ls="--", zorder=3))
    ax_fr.add_patch(Rectangle((disp_cx - act_w/2, disp_cy - act_h/2), act_w, act_h,
                              fc="white", ec=C_NAVY, lw=1.1, zorder=4))
    ax_fr.text(0.0, -6.2, f"6.0\" E-Ink Active Area\n{act_w:.2f} × {act_h:.2f} mm\n(Glass {disp_w:.1f} × {disp_h:.1f})",
               ha="center", va="center", fontsize=6.7, color=C_SLATE, fontweight="bold", zorder=5)

    ax_fr.add_patch(Circle((als_x, als_y), 1.25, fc=C_TEAL, ec=C_NAVY, lw=0.9, zorder=6))
    ax_fr.annotate(f"U321 ALS Ø2.50\n({als_x:.1f}, +{als_y:.1f})", xy=(als_x, als_y), xytext=(-40.0, 82.0),
                   fontsize=5.9, fontweight="bold", color=C_TEAL, ha="center",
                   arrowprops=dict(arrowstyle="->", color=C_TEAL, lw=0.8),
                   bbox=dict(boxstyle="round,pad=0.14", fc="white", ec=C_TEAL, lw=0.5), zorder=7)

    for bx, by in boss_xy:
        ax_fr.add_patch(Circle((bx, by), 1.8, fc="#FEF3C7", ec=C_AMBER, lw=0.8, zorder=5))
    for _ref, (mx, my) in mh.items():
        ax_fr.add_patch(Circle((mx, my), 1.5, fc="white", ec=C_CRIMSON, lw=0.85, ls=":", zorder=5))
    ax_fr.annotate("6× M2.0 CSK\nX=±58.3, Y=+42/+6/-52", xy=(-58.3, 42.0), xytext=(-25.0, 44.0),
                   fontsize=5.7, color=C_AMBER, fontweight="bold", ha="center",
                   arrowprops=dict(arrowstyle="->", color=C_AMBER, lw=0.7),
                   bbox=dict(boxstyle="round,pad=0.14", fc="white", ec=C_AMBER, lw=0.5), zorder=7)
    ax_fr.annotate("4× M2.5 Standoffs\n(±52.0, ±73.0)", xy=(-52.0, -73.0), xytext=(-12.0, -72.0),
                   fontsize=5.7, color=C_CRIMSON, fontweight="bold", ha="center",
                   arrowprops=dict(arrowstyle="->", color=C_CRIMSON, lw=0.7),
                   bbox=dict(boxstyle="round,pad=0.14", fc="white", ec=C_CRIMSON, lw=0.5), zorder=7)

    # +X edge features: V2.5 flush microSD door (18.4x4.6), SW300-304, SW305 shutter
    ax_fr.add_patch(Rectangle((59.6, ports["J100"][1] - 9.2), 2.8, 18.4, fc=C_TEAL, ec=C_NAVY, lw=0.8, zorder=5))
    for r in ("SW300", "SW301", "SW302", "SW303", "SW304"):
        ax_fr.add_patch(Rectangle((60.2, btns[r][1] - 2.3), 2.3, 4.6, fc=C_AMBER, ec=C_NAVY, lw=0.6, zorder=5))
    ax_fr.add_patch(Rectangle((60.2, btns["SW305"][1] - 5.0), 2.3, 10.0, fc=C_CRIMSON, ec=C_NAVY, lw=0.7, zorder=5))
    ax_fr.text(65.5, 19.0, "14_microSD\nFlush Door\n(18.4×4.6)", fontsize=5.5, color=C_TEAL, fontweight="bold", va="center")
    ax_fr.text(65.5, -15.0, "SW300–\nSW304", fontsize=5.7, color=C_AMBER, fontweight="bold", va="center")
    ax_fr.text(65.5, -61.5, "SW305\nShutter", fontsize=5.7, color=C_CRIMSON, fontweight="bold", va="center")

    _draw_dim_h(ax_fr, -61.5, 61.5, 100.0, "123.00 mm (R5.00)", y_ext=90.0, text_offset=4.2)
    _draw_dim_v(ax_fr, -82.0, 90.0, -72.0, "172.00 mm", x_ext=-61.5, text_offset=-4.5)
    ax_fr.set_title("(a) Front View (+Z): Bezel, Radome & MicroSD Door", fontsize=8.1)

    # ---- Panel (b): Rear Elevation (-Z Viewing Rear Face -> +X_cad on LEFT, Camera Top-Left!) ----
    ax_rr.set_aspect("equal")
    ax_rr.set_xlim(82, -80)  # Rear-looking view: +X_cad on left -> iPhone 17e camera top-left!
    ax_rr.set_ylim(-102, 112)
    ax_rr.grid(True, color="#E2E8F0", lw=0.45, ls=":")
    ax_rr.set_xlabel("CAD X (mm) — Rear View (+X Left)", fontsize=7.6)
    ax_rr.set_ylabel("CAD Y (mm)", fontsize=7.6)

    ax_rr.add_patch(FancyBboxPatch((-case_w/2, y_bot), case_w, case_h, boxstyle=f"round,pad=0,rounding_size={case_r}",
                                   fc="#E2E8F0", ec=C_NAVY, lw=1.35, zorder=1))
    ax_rr.add_patch(Rectangle((-case_w/2, y_rf), case_w, y_top - y_rf, fc="#DBEAFE", ec=C_BLUE,
                              lw=0.85, ls="--", alpha=0.6, zorder=2))

    # Internal LiPo bay + Safety #9 Kapton/Poron barrier (86 x 62 x 0.80 mm)
    ax_rr.add_patch(Rectangle((batt_cx - batt_l/2, batt_cy - batt_w/2), batt_l, batt_w,
                              fc="#FEF9C3", ec=C_AMBER, lw=0.95, ls="--", alpha=0.80, zorder=3))
    ax_rr.add_patch(Rectangle((9.0 - 3.3, 24.5 - 3.3), 6.6, 6.6, fc="white", ec=C_CRIMSON, lw=0.75, ls=":", zorder=4))
    ax_rr.text(batt_cx, batt_cy - 4.0,
               f"2S1P 3500 mAh LiPo + Safety #9\n16_battery_kapton_foam_pad (0.8 mm)\n{batt_l:.0f} × {batt_w:.0f} mm (Ctr +{batt_cx:.1f}, {batt_cy:+.1f})",
               ha="center", va="center", fontsize=5.8, color=C_AMBER, fontweight="bold", zorder=5)
    ax_rr.annotate("C42 Relief\n(6.6×6.6)", xy=(9.0, 24.5), xytext=(-22.0, 22.0), fontsize=5.3,
                   color=C_CRIMSON, fontweight="bold", ha="center",
                   arrowprops=dict(arrowstyle="->", color=C_CRIMSON, lw=0.7), zorder=6)

    # CNC thermal spreader boss
    ax_rr.add_patch(Rectangle((-45.3, -43.5), 69.0, 16.0, fc="#FCA5A5", ec=C_CRIMSON,
                              lw=0.85, ls="-.", alpha=0.55, hatch="///", zorder=3))
    ax_rr.text(-10.0, -53.5, "CNC Thermal Spreader Boss + 1.0 mm TIM\n(U429–U436 BUF634A, U437 LT8582, U213 BQ25798)",
               ha="center", va="center", fontsize=5.6, color=C_CRIMSON, fontweight="bold",
               bbox=dict(boxstyle="round,pad=0.16", fc="white", ec=C_CRIMSON, lw=0.5), zorder=6)

    # iPhone 17e Top-Left Single Circular Camera Ring (+41.0, +42.0, Ø18.4) + Flush Flash (+25.5, +42.0, Ø5.0)
    ax_rr.add_patch(Circle((cam_x, cam_y), 9.2, fc="#CBD5E1", ec=C_NAVY, lw=1.15, zorder=4))
    ax_rr.add_patch(Circle((cam_x, cam_y), 7.1, fc="#1E293B", ec=C_NAVY, lw=0.95, zorder=5))
    ax_rr.add_patch(Circle((d306_x, d306_y), 3.9, fc="none", ec=C_AMBER, lw=0.85, ls="--", zorder=5))
    ax_rr.add_patch(Circle((d306_x, d306_y), 2.5, fc="#FEF08A", ec=C_NAVY, lw=0.9, zorder=6))
    ax_rr.annotate(f"iPhone 17e Cam Ring\nØ18.4 / Ø14.2 (+{cam_x:.1f}, +{cam_y:.1f})",
                   xy=(cam_x, cam_y + 9.2), xytext=(46.0, 82.0),
                   fontsize=5.4, fontweight="bold", color=C_NAVY, ha="center",
                   arrowprops=dict(arrowstyle="->", color=C_NAVY, lw=0.8),
                   bbox=dict(boxstyle="round,pad=0.14", fc="white", ec=C_NAVY, lw=0.5), zorder=7)
    ax_rr.annotate(f"Flush D306 Flash Ø5.0\n(+{d306_x:.1f}, +{d306_y:.1f}, 15.5 pitch)",
                   xy=(d306_x, d306_y + 3.9), xytext=(-26.0, 82.0),
                   fontsize=5.4, fontweight="bold", color=C_AMBER, ha="center",
                   arrowprops=dict(arrowstyle="->", color=C_AMBER, lw=0.8),
                   bbox=dict(boxstyle="round,pad=0.14", fc="white", ec=C_AMBER, lw=0.5), zorder=7)

    _draw_dim_h(ax_rr, cam_x, d306_x, 57.5, "15.50", y_ext=49.0, text_offset=3.2, fontsize=6.0)
    ax_rr.set_title("(b) Rear View (-Z): Top-Left Cam & Barrier", fontsize=8.0)

    # ---- Panel (c): Bottom Edge Port Elevation (Y = -82.0 mm, incl. MK400 Mic Pinhole!) ----
    ax_bt.set_aspect("equal")
    ax_bt.set_xlim(-70, 70)
    ax_bt.set_ylim(-12.5, 32.5)
    ax_bt.grid(True, color="#E2E8F0", lw=0.45, ls=":")
    ax_bt.set_xlabel("CAD X (mm)", fontsize=7.4)
    ax_bt.set_ylabel("CAD Z (mm)", fontsize=7.4)

    ax_bt.add_patch(FancyBboxPatch((-61.5, 0.0), 123.0, 23.30, boxstyle="round,pad=0,rounding_size=1.2",
                                   fc="#F1F5F9", ec=C_NAVY, lw=1.2, zorder=1))
    ax_bt.axhline(16.00, xmin=0.06, xmax=0.94, color=C_TEAL, lw=0.75, ls="--", zorder=2)
    ax_bt.axhline(18.90, xmin=0.06, xmax=0.94, color=C_MUTED, lw=0.7, ls=":", zorder=2)
    ax_bt.text(20.0, 21.0, "Split Z=18.90 / F.Cu Z=16.00", ha="center", va="center",
               fontsize=5.4, color=C_MUTED, fontweight="bold")

    # J402 4.4mm (-40, 12.52), J401 3.5mm TRRS (-20, 13.45), MK400 Mic (-9.82, 18.25), J200 USB-C (+42, 14.42)
    ax_bt.add_patch(Circle((-40.0, 12.52), 5.2, fc="#CBD5E1", ec=C_SLATE, lw=0.8, zorder=3))
    ax_bt.add_patch(Circle((-40.0, 12.52), 4.1, fc="#1E293B", ec=C_NAVY, lw=0.9, zorder=4))
    ax_bt.add_patch(Circle((-20.0, j35_z), 4.2, fc="#CBD5E1", ec=C_BLUE, lw=0.8, zorder=3))
    ax_bt.add_patch(Circle((-20.0, j35_z), 3.2, fc="#1E293B", ec=C_NAVY, lw=0.9, zorder=4))
    ax_bt.add_patch(Circle((mic_x, 18.25), 0.75, fc=C_CRIMSON, ec=C_NAVY, lw=0.8, zorder=5))
    ax_bt.add_patch(FancyBboxPatch((42.0 - 6.3, 14.42 - 3.3), 12.6, 6.6, boxstyle="round,pad=0,rounding_size=1.8",
                                   fc="#CBD5E1", ec=C_TEAL, lw=0.8, zorder=3))
    ax_bt.add_patch(FancyBboxPatch((42.0 - 4.7, 14.42 - 1.8), 9.4, 3.6, boxstyle="round,pad=0,rounding_size=1.4",
                                   fc="#1E293B", ec=C_NAVY, lw=0.9, zorder=4))

    ax_bt.annotate("J402 4.4mm Ø8.2\nX=-40.0, Z=12.52", xy=(-40.0, 7.3), xytext=(-47.0, -7.8),
                   fontsize=5.3, fontweight="bold", color=C_SLATE, ha="center",
                   arrowprops=dict(arrowstyle="->", color=C_SLATE, lw=0.75))
    ax_bt.annotate(f"J401 TRRS Ø6.4\nX=-20.0, Z={j35_z:.2f}", xy=(-20.0, j35_z - 4.2), xytext=(-5.0, -7.8),
                   fontsize=5.3, fontweight="bold", color=C_BLUE, ha="center",
                   arrowprops=dict(arrowstyle="->", color=C_BLUE, lw=0.75))
    ax_bt.annotate(f"MK400 Mic Ø1.0\nX={mic_x:.2f}, Z=18.25", xy=(mic_x, 19.0), xytext=(-26.0, 26.8),
                   fontsize=5.3, fontweight="bold", color=C_CRIMSON, ha="center",
                   arrowprops=dict(arrowstyle="->", color=C_CRIMSON, lw=0.75))
    ax_bt.annotate("J200 USB-C 9.4×3.6\nX=+42.0, Z=14.42", xy=(42.0, 11.1), xytext=(42.0, -7.8),
                   fontsize=5.3, fontweight="bold", color=C_TEAL, ha="center",
                   arrowprops=dict(arrowstyle="->", color=C_TEAL, lw=0.75))
    ax_bt.set_title("(c) V2.5 Bottom Wall Ports & MEMS Mic Pinhole (Y=-82.0)", fontsize=8.0)

    # ---- Panel (d): Z-Axis Mechanical, Safety #9 Barrier & Thermal Stackup ----
    ax_z.set_xlim(0, 100)
    ax_z.set_ylim(-3.8, 26.5)
    ax_z.grid(True, axis="y", color="#E2E8F0", lw=0.45, ls=":")
    ax_z.set_xticks([])
    ax_z.set_ylabel("CAD Z (mm)", fontsize=7.4)

    ax_z.add_patch(Rectangle((5, 0.0), 90, 1.80, fc="#94A3B8", ec=C_NAVY, lw=0.9))
    ax_z.add_patch(Rectangle((5, -1.8), 20, 1.8, fc="#64748B", ec=C_NAVY, lw=0.85))
    ax_z.text(15, -0.9, "Cam Ring -1.8", ha="center", va="center", fontsize=5.2, color="white", fontweight="bold")
    ax_z.add_patch(Rectangle((10, 1.80), 9, 11.70, fc="#CBD5E1", ec=C_AMBER, lw=0.85, hatch="///"))
    ax_z.text(14.5, 7.6, "D306\nBaffle", ha="center", va="center", fontsize=5.2, fontweight="bold", color=C_NAVY,
              bbox=dict(boxstyle="square,pad=0.08", fc="white", ec="none", alpha=0.85))
    # 2S LiPo (1.80..10.30) + Safety #9 Kapton/Poron barrier (10.30..11.10)
    ax_z.add_patch(Rectangle((23, 1.80), 40, 8.50, fc="#FEF08A", ec=C_AMBER, lw=0.9))
    ax_z.text(43, 6.05, "2S LiPo Pack 8.50 mm\n(Z = 1.80..10.30)", ha="center", va="center", fontsize=5.5, fontweight="bold", color=C_NAVY)
    ax_z.add_patch(Rectangle((23, 10.30), 40, 0.80, fc="#F97316", ec=C_NAVY, lw=0.8))
    ax_z.text(43, 13.5, "Safety #9 Barrier 0.80 mm (Z=10.3..11.1)\n5.70 mm Bay Gap · ≥1.88 mm Swell Clr",
              ha="center", va="center", fontsize=5.1, color=C_CRIMSON, fontweight="bold")
    # CNC Thermal Boss + TIM + Hot ICs
    ax_z.add_patch(Rectangle((67, 1.80), 26, 11.45, fc="#CBD5E1", ec=C_SLATE, lw=0.85))
    ax_z.text(80, 7.5, "CNC Thermal\nBoss\n(Z=1.8..13.25)", ha="center", va="center", fontsize=5.3, fontweight="bold", color=C_SLATE)
    ax_z.add_patch(Rectangle((67, 13.25), 26, tim_t, fc="#FDA4AF", ec=C_CRIMSON, lw=0.8))
    ax_z.text(80, 13.75, "1.0 mm TIM", ha="center", va="center", fontsize=5.0, fontweight="bold", color=C_NAVY)
    ax_z.add_patch(Rectangle((69, 14.25), 22, 1.75, fc="#334155", ec=C_NAVY, lw=0.7))
    ax_z.text(80, 15.12, "Hot ICs (F.Cu)", ha="center", va="center", fontsize=4.9, color="white", fontweight="bold")
    # PCB + Midframe + Display + Bezel
    ax_z.add_patch(Rectangle((5, 16.00), 90, 1.60, fc="#15803D", ec=C_NAVY, lw=0.9))
    ax_z.text(50, 16.80, "8-Layer PCB 1.60 mm (F.Cu=16.00 · B.Cu=17.60)", ha="center", va="center",
              fontsize=5.5, color="white", fontweight="bold")
    ax_z.add_patch(Rectangle((5, 18.90), 90, 1.60, fc="#94A3B8", ec=C_NAVY, lw=0.8))
    ax_z.text(50, 19.70, "Al6061 Midframe 1.60 mm (15_mic_gasket in 1.3 mm Gap)", ha="center", va="center", fontsize=5.2, color=C_NAVY, fontweight="bold")
    ax_z.add_patch(Rectangle((14, 20.50), 72, disp_t, fc="#E0F2FE", ec=C_BLUE, lw=0.85))
    ax_z.text(50, 20.50 + disp_t / 2.0, f"6\" E-Ink Glass {disp_t:.2f} mm (Z=20.50..22.44)", ha="center", va="center",
              fontsize=5.4, color=C_SLATE, fontweight="bold")
    ax_z.add_patch(Rectangle((5, 22.44), 90, 0.86, fc="#64748B", ec=C_NAVY, lw=0.8))
    ax_z.text(50, 24.6, "V2.5 Total Z = 23.30 mm (17 Parts · 0 Collisions)",
              ha="center", va="center", fontsize=6.0, fontweight="bold", color=C_NAVY)

    ax_z.set_title("(d) V2.5 Z-Axis Stackup, Safety #9 Barrier & TIM", fontsize=8.0)

    out_path = ASSETS_V2 / "enclosure_dimensioned_drawing.png"
    fig.savefig(out_path)
    plt.close(fig)
    return {
        "file": str(out_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "envelope_mm": [123.0, 172.0, 23.30],
        "rf_split_y_mm": y_rf,
        "camera_lens_cad_xy_mm": [cam_x, cam_y],
        "flash_cad_xy_mm": [d306_x, d306_y],
        "jack35_z_cad_mm": j35_z,
        "mic_pinhole_cad_xyz_mm": [mic_x, -82.0, 18.25],
        "z_stackup_mm": {
            "rear_floor": [0.0, 1.80],
            "lipo_bay": [1.80, 10.30],
            "kapton_poron_barrier": [10.30, 11.10],
            "pcb_f_cu": 16.00,
            "pcb_b_cu": 17.60,
            "z_split": 18.90,
            "display_glass": [20.50, 22.44],
            "bezel_top": 23.30,
        },
        "caption": "V2.5 CNC 6061-T6 unibody and 360-deg PC radome dimensioned mechanical blueprint: front bezel & flush +X microSD door (123.00 x 172.00 mm), rear iPhone 17e top-left circular camera ring (+41.0, +42.0) & flush D306 flash (+25.5, +42.0), bottom I/O port concentricity with SJ-43516 TRRS (Z=13.45) & MK400 Ø1.0 mm MEMS mic pinhole, and Z-axis 23.30 mm stackup including Safety #9 0.80 mm Kapton/Poron battery barrier.",
    }


def gen_cad_detail_ports_buttons_optics() -> dict:
    """Generate 4-panel magnified V2.5 CAD tolerance section drawing (±0.05/±0.10 mm)."""
    fig = plt.figure(figsize=(10.8, 6.9), constrained_layout=True)
    gs = gridspec.GridSpec(2, 2, figure=fig, wspace=0.10, hspace=0.16)
    ax_a = fig.add_subplot(gs[0, 0])
    ax_b = fig.add_subplot(gs[0, 1])
    ax_c = fig.add_subplot(gs[1, 0])
    ax_d = fig.add_subplot(gs[1, 1])

    # ---- Panel (a): V2.5 Bottom Wall Concentric Port Clearances + MK400 Mic Pinhole ----
    ax_a.set_xlim(-62, 62)
    ax_a.set_ylim(-6.5, 28.0)
    ax_a.set_aspect("equal")
    ax_a.grid(True, color="#E2E8F0", lw=0.45, ls=":")
    ax_a.set_xlabel("CAD X (mm)", fontsize=7.5)
    ax_a.set_ylabel("CAD Z (mm)", fontsize=7.5)

    ax_a.add_patch(Rectangle((-58, 5.0), 116, 17.5, fc="#F1F5F9", ec=C_NAVY, lw=1.1, zorder=1))
    ax_a.axhline(16.00, color=C_TEAL, lw=0.8, ls="--", zorder=2)
    ax_a.text(22.0, 20.4, "PCB F.Cu Z = 16.00 ±0.05", fontsize=5.6, color=C_TEAL, fontweight="bold", ha="center")

    # J402 4.4mm (-40, 12.52)
    ax_a.add_patch(Circle((-40.0, 12.52), 5.6, fc="#E2E8F0", ec=C_SLATE, lw=0.8, ls="--", zorder=2))
    ax_a.add_patch(Circle((-40.0, 12.52), 5.2, fc="#CBD5E1", ec=C_SLATE, lw=0.85, zorder=3))
    ax_a.add_patch(Circle((-40.0, 12.52), 4.1, fc="white", ec=C_NAVY, lw=1.1, zorder=4))
    ax_a.add_patch(Circle((-40.0, 12.52), 3.3, fc="#FDE68A", ec=C_AMBER, lw=0.85, ls=":", zorder=5))
    ax_a.plot([-40, -40], [10.8, 14.2], color=C_CRIMSON, lw=0.6, zorder=6)
    ax_a.plot([-41.7, -38.3], [12.52, 12.52], color=C_CRIMSON, lw=0.6, zorder=6)

    # J401 3.5mm CTIA TRRS SJ-43516 (-20, 13.45)
    ax_a.add_patch(Circle((-20.0, 13.45), 4.6, fc="#E2E8F0", ec=C_BLUE, lw=0.8, ls="--", zorder=2))
    ax_a.add_patch(Circle((-20.0, 13.45), 4.2, fc="#CBD5E1", ec=C_BLUE, lw=0.85, zorder=3))
    ax_a.add_patch(Circle((-20.0, 13.45), 3.2, fc="white", ec=C_NAVY, lw=1.1, zorder=4))
    ax_a.add_patch(Circle((-20.0, 13.45), 2.5, fc="#FDE68A", ec=C_AMBER, lw=0.85, ls=":", zorder=5))
    ax_a.plot([-20, -20], [11.9, 15.0], color=C_CRIMSON, lw=0.6, zorder=6)
    ax_a.plot([-21.5, -18.5], [13.45, 13.45], color=C_CRIMSON, lw=0.6, zorder=6)

    # MK400 MEMS Mic Pinhole (-9.82, 18.25, Ø1.0 mm + 15_mic_gasket)
    ax_a.add_patch(Circle((-9.82, 18.25), 1.4, fc="#FECACA", ec=C_CRIMSON, lw=0.75, ls=":", zorder=4))
    ax_a.add_patch(Circle((-9.82, 18.25), 0.6, fc=C_CRIMSON, ec=C_NAVY, lw=0.8, zorder=5))

    # J200 USB-C (+42, 14.42)
    ax_a.add_patch(FancyBboxPatch((42.0 - 6.3, 14.42 - 3.3), 12.6, 6.6, boxstyle="round,pad=0,rounding_size=1.8",
                                  fc="#CBD5E1", ec=C_TEAL, lw=0.85, zorder=3))
    ax_a.add_patch(FancyBboxPatch((42.0 - 4.7, 14.42 - 1.8), 9.4, 3.6, boxstyle="round,pad=0,rounding_size=1.4",
                                  fc="white", ec=C_NAVY, lw=1.1, zorder=4))
    ax_a.add_patch(FancyBboxPatch((42.0 - 4.17, 14.42 - 1.28), 8.34, 2.56, boxstyle="round,pad=0,rounding_size=1.0",
                                  fc="#E0F2FE", ec=C_BLUE, lw=0.8, ls=":", zorder=5))

    ax_a.annotate("J402 4.4 mm\nØ8.20±0.05 / Z=12.52\n+0.80 rad clr",
                  xy=(-40.0, 8.4), xytext=(-43.0, -2.5), fontsize=5.4, fontweight="bold", color=C_SLATE, ha="center",
                  arrowprops=dict(arrowstyle="->", color=C_SLATE, lw=0.75),
                  bbox=dict(boxstyle="round,pad=0.14", fc="white", ec=C_SLATE, lw=0.5))
    ax_a.annotate("J401 TRRS (SJ-43516)\nØ6.40±0.05 / Z=13.45\n+0.70 rad clr",
                  xy=(-20.0, 10.25), xytext=(-2.0, -2.5), fontsize=5.4, fontweight="bold", color=C_BLUE, ha="center",
                  arrowprops=dict(arrowstyle="->", color=C_BLUE, lw=0.75),
                  bbox=dict(boxstyle="round,pad=0.14", fc="white", ec=C_BLUE, lw=0.5))
    ax_a.annotate("MK400 Mic Ø1.00 + 15_mic_gasket\nX=-9.82, Z=18.25",
                  xy=(-9.82, 19.6), xytext=(-14.0, 23.8), fontsize=5.2, fontweight="bold", color=C_CRIMSON, ha="center",
                  arrowprops=dict(arrowstyle="->", color=C_CRIMSON, lw=0.75))
    ax_a.annotate("J200 USB-C 12.6×6.6\nSlot 9.40×3.60 / Z=14.42\n+0.52 mm/side clr",
                  xy=(42.0, 11.1), xytext=(39.0, -2.5), fontsize=5.4, fontweight="bold", color=C_TEAL, ha="center",
                  arrowprops=dict(arrowstyle="->", color=C_TEAL, lw=0.75),
                  bbox=dict(boxstyle="round,pad=0.14", fc="white", ec=C_TEAL, lw=0.5))
    ax_a.set_title("(a) V2.5 Bottom Wall Port Clearances & MK400 Mic Pinhole", fontsize=8.0)

    # ---- Panel (b): Side EVQP7A01P Plunger & V2.5 Flush MicroSD Door Section ----
    ax_b.set_xlim(-6.0, 16.5)
    ax_b.set_ylim(-5.5, 9.5)
    ax_b.set_aspect("equal")
    ax_b.grid(True, color="#E2E8F0", lw=0.45, ls=":")
    ax_b.set_xlabel("Radial X from +X PCB Edge (mm)", fontsize=7.5)
    ax_b.set_ylabel("Section Z Relative to Plunger/Slot (mm)", fontsize=7.5)

    ax_b.add_patch(Rectangle((-5.5, 0.90), 5.5, 1.60, fc="#15803D", ec=C_NAVY, lw=1.0, zorder=2))
    ax_b.text(-2.75, 1.70, "PCB 1.60", ha="center", va="center", fontsize=5.7, color="white", fontweight="bold")
    ax_b.add_patch(Rectangle((-3.9, -0.90), 3.9, 1.80, fc="#334155", ec=C_NAVY, lw=0.95, zorder=3))
    ax_b.add_patch(Rectangle((0.0, -0.55), 0.70, 1.10, fc="#94A3B8", ec=C_NAVY, lw=0.8, zorder=4))
    ax_b.text(-1.95, 0.0, "EVQP7A / J100", ha="center", va="center", fontsize=4.8, color="white", fontweight="bold")

    ax_b.add_patch(Rectangle((3.50, 1.45), 2.00, 4.0, fc="#CBD5E1", ec=C_NAVY, lw=1.0, hatch="///", zorder=2))
    ax_b.add_patch(Rectangle((3.50, -5.0), 2.00, 3.55, fc="#CBD5E1", ec=C_NAVY, lw=1.0, hatch="///", zorder=2))
    ax_b.add_patch(Rectangle((4.70, -2.20), 0.80, 4.40, fc="#FEF9C3", ec=C_AMBER, lw=0.85, ls="--", alpha=0.65, zorder=1))
    ax_b.add_patch(Rectangle((0.90, -1.10), 2.50, 2.20, fc="#64748B", ec=C_NAVY, lw=0.95, zorder=4))
    ax_b.add_patch(Rectangle((3.40, -1.15), 1.95, 2.30, fc="#475569", ec=C_NAVY, lw=0.95, zorder=5))
    ax_b.text(2.15, 0.0, "Captive\nFlange", ha="center", va="center", fontsize=5.2, color="white", fontweight="bold", zorder=6)

    _draw_dim_h(ax_b, 3.50, 5.50, 6.6, "Wall 2.00", y_ext=5.45, text_offset=0.95, fontsize=5.9)
    _draw_dim_h(ax_b, 0.70, 0.90, -2.6, "0.20 pre-gap", y_ext=-0.55, text_offset=-1.05, fontsize=5.5, color=C_CRIMSON)
    ax_b.annotate("SW300–SW305 Flush Plungers\n0.25±0.05 mm stroke · 0.15 clr\nSW305 Shutter: 12.6×4.4 pill\n14_microsd_door @ Y=+19.0:\n18.4×4.6 flush Al6061 + dust lip",
                  xy=(5.35, 0.0), xytext=(11.2, 2.9), fontsize=5.5, fontweight="bold", color=C_SLATE, ha="center",
                  arrowprops=dict(arrowstyle="->", color=C_SLATE, lw=0.8),
                  bbox=dict(boxstyle="round,pad=0.18", fc="white", ec=C_SLATE, lw=0.55))
    ax_b.annotate("0.80 mm Flush\nRecess (Anti-Bump)", xy=(5.10, -2.20), xytext=(11.2, -3.8),
                  fontsize=5.5, fontweight="bold", color=C_AMBER, ha="center",
                  arrowprops=dict(arrowstyle="->", color=C_AMBER, lw=0.8),
                  bbox=dict(boxstyle="round,pad=0.15", fc="white", ec=C_AMBER, lw=0.5))
    ax_b.set_title("(b) +X Wall: EVQP7A01P Plunger & 14_microsd_door Section", fontsize=8.0)

    # ---- Panel (c): iPhone 17e Top-Left Camera Ring (+41,+42), Flush D306 (+25.5,+42) & U321 ALS ----
    ax_c.set_xlim(14, 56)
    ax_c.set_ylim(-3.8, 25.5)
    ax_c.set_aspect("equal")
    ax_c.grid(True, color="#E2E8F0", lw=0.45, ls=":")
    ax_c.set_xlabel("CAD X (mm) — Rear Optical Section (Y = +42.0 mm)", fontsize=7.4)
    ax_c.set_ylabel("CAD Z (mm)", fontsize=7.4)

    # Rear aluminum floor (0..1.80) + single circular iPhone 17e camera ring (X=41.0, Ø18.4, Z=-1.80..0)
    ax_c.add_patch(Rectangle((16, 0.0), 38, 1.80, fc="#94A3B8", ec=C_NAVY, lw=0.9, zorder=2))
    ax_c.add_patch(Rectangle((41.0 - 9.2, -1.80), 18.4, 1.80, fc="#64748B", ec=C_NAVY, lw=0.95, zorder=2))
    # Pcam 5C M12 lens bore at X = +41.0 (Ø14.2)
    ax_c.add_patch(Rectangle((41.0 - 7.1, -1.80), 14.2, 3.60, fc="#1E293B", ec=C_NAVY, lw=0.9, zorder=3))
    ax_c.add_patch(Rectangle((41.0 - 8.5, 1.80), 17.0, 8.20, fc="#334155", ec=C_NAVY, lw=0.9, zorder=3))
    ax_c.text(41.0, 5.9, "Pcam 5C M12\nØ18.4 Ring\nØ14.2 Bore", ha="center", va="center", fontsize=5.3, color="white", fontweight="bold", zorder=5)

    # Flush D306 optical baffle at X = +25.5 (NO bump! flush at Z=0.05)
    ax_c.add_patch(Rectangle((25.5 - 3.9, 1.80), 1.4, 11.70, fc="#94A3B8", ec=C_NAVY, lw=0.85, hatch="///", zorder=4))
    ax_c.add_patch(Rectangle((25.5 + 2.5, 1.80), 1.4, 11.70, fc="#94A3B8", ec=C_NAVY, lw=0.85, hatch="///", zorder=4))
    ax_c.add_patch(Rectangle((25.5 - 2.5, 0.05), 5.0, 13.45, fc="#FEF9C3", ec=C_AMBER, lw=0.75, ls="--", alpha=0.85, zorder=3))
    ax_c.add_patch(Rectangle((25.5 - 1.1, 14.2), 2.2, 1.8, fc="#F59E0B", ec=C_NAVY, lw=0.85, zorder=5))
    ax_c.text(25.5, 7.6, "Flush\nD306\nØ5.0", ha="center", va="center", fontsize=5.1, fontweight="bold", color=C_NAVY, zorder=5)

    # PCB & Front PC radome showing U321 ALS acceptance cone note
    ax_c.add_patch(Rectangle((16, 16.0), 38, 1.60, fc="#15803D", ec=C_NAVY, lw=0.9, zorder=3))
    ax_c.add_patch(Rectangle((16, 21.5), 38, 1.80, fc="#DBEAFE", ec=C_BLUE, lw=0.85, zorder=3))
    # Projected U321 ALS detail inset on right side of radome
    ax_c.add_patch(Rectangle((24.0, 17.6), 3.0, 0.85, fc=C_PURPLE, ec=C_NAVY, lw=0.85, zorder=5))
    ax_c.add_patch(Rectangle((24.25, 21.5), 2.50, 1.80, fc="white", ec=C_TEAL, lw=0.95, zorder=4))
    ax_c.fill([25.5, 20.3, 30.7], [18.45, 24.2, 24.2], color=C_TEAL, alpha=0.22, zorder=2)
    ax_c.plot([25.5, 20.3], [18.45, 24.2], color=C_TEAL, lw=0.8, ls="--")
    ax_c.plot([25.5, 30.7], [18.45, 24.2], color=C_TEAL, lw=0.8, ls="--")
    ax_c.annotate("U321 OPT4001 (B.Cu, -19,+69)\nØ2.50±0.05 Light-Pipe · ±42° Cone",
                  xy=(26.75, 22.4), xytext=(42.5, 20.0), fontsize=5.4, fontweight="bold", color=C_TEAL, ha="center",
                  arrowprops=dict(arrowstyle="->", color=C_TEAL, lw=0.75),
                  bbox=dict(boxstyle="round,pad=0.14", fc="white", ec=C_TEAL, lw=0.5), zorder=7)
    _draw_dim_h(ax_c, 25.5, 41.0, 12.2, "15.50 ±0.05", y_ext=10.0, text_offset=1.4, fontsize=5.7, color=C_CRIMSON)
    ax_c.set_title("(c) V2.5 Top-Left Cam Ring, Flush D306 Baffle & U321 Cone", fontsize=8.0)

    # ---- Panel (d): Safety #9 Battery Barrier + CNC Thermal Boss & TIM Stackup ----
    ax_d.set_xlim(0, 100)
    ax_d.set_ylim(-1.0, 19.5)
    ax_d.grid(True, axis="y", color="#E2E8F0", lw=0.45, ls=":")
    ax_d.set_xticks([])
    ax_d.set_ylabel("CAD Z (mm)", fontsize=7.5)

    ax_d.add_patch(Rectangle((4, 0.0), 92, 1.80, fc="#94A3B8", ec=C_NAVY, lw=1.0))
    ax_d.text(50, 0.90, "CNC 6061-T6 Rear Unibody Floor (1.80 mm, k = 167 W/m·K)",
              ha="center", va="center", fontsize=5.6, fontweight="bold", color=C_NAVY)

    # Left: Safety #9 Battery Bay + 0.80 mm Kapton/Poron barrier
    ax_d.add_patch(Rectangle((6, 1.80), 34, 8.50, fc="#FEF08A", ec=C_AMBER, lw=0.9))
    ax_d.add_patch(Rectangle((6, 10.30), 34, 0.25, fc="#EA580C", ec=C_NAVY, lw=0.6))
    ax_d.add_patch(Rectangle((6, 10.55), 34, 0.55, fc="#FB923C", ec=C_NAVY, lw=0.6))
    ax_d.text(23, 6.0, "2S LiPo Pack\n86×62×8.5 mm\n(0 THT Pins)", ha="center", va="center", fontsize=5.3, fontweight="bold", color=C_NAVY)
    ax_d.text(23, 13.5, "16_battery_kapton_foam\n0.25 Kapton + 0.55 Poron\n≥1.88 mm Swell Margin",
              ha="center", va="center", fontsize=5.0, fontweight="bold", color=C_CRIMSON,
              bbox=dict(boxstyle="round,pad=0.14", fc="white", ec=C_CRIMSON, lw=0.5))

    # Right: Stepped CNC thermal pedestals (BUF634A bank, LT8582, BQ25798)
    pedestals = [
        (44, 24, 13.25, 1.75, "8× BUF634A\nZ=13.25\nTIM 1.0->0.8\nRθ=0.90 K/W"),
        (71, 23, 14.15, 0.85, "U437 / U213\nZ=14.23/14.1\nTIM 1.0->0.8\n20% Comp."),
    ]
    for x0, w, z_boss, h_ic, lbl in pedestals:
        ax_d.add_patch(Rectangle((x0, 1.80), w, z_boss - 1.80, fc="#CBD5E1", ec=C_SLATE, lw=0.9, hatch="///"))
        ax_d.add_patch(Rectangle((x0, z_boss), w, 1.00, fc="#FDA4AF", ec=C_CRIMSON, lw=0.85))
        ax_d.add_patch(Rectangle((x0 + 1.5, z_boss + 1.00), w - 3.0, h_ic, fc="#1E293B", ec=C_NAVY, lw=0.8))
        ax_d.text(x0 + w / 2.0, 7.6, lbl, ha="center", va="center", fontsize=5.2, fontweight="bold", color=C_NAVY,
                  bbox=dict(boxstyle="round,pad=0.16", fc="white", ec=C_SLATE, lw=0.55, alpha=0.94))

    ax_d.add_patch(Rectangle((4, 16.00), 92, 1.60, fc="#15803D", ec=C_NAVY, lw=1.0))
    ax_d.text(50, 16.80, "8-Layer PCB (F.Cu Z = 16.00 mm · B.Cu Z = 17.60 mm)",
              ha="center", va="center", fontsize=5.6, color="white", fontweight="bold")
    ax_d.text(50, 18.55, "Safety #9 Swell Barrier (5.70 mm Bay Gap) + Silicone TIM (k=6.0 W/m·K, Rθ,CA=4.8 K/W)",
              ha="center", va="center", fontsize=5.3, fontweight="bold", color=C_SLATE)
    ax_d.set_title("(d) Safety #9 Battery Barrier & CNC Thermal Boss Stackup", fontsize=8.0)

    out_path = ASSETS_V2 / "cad_detail_ports_buttons_optics.png"
    fig.savefig(out_path)
    plt.close(fig)
    return {
        "file": str(out_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "caption": "Magnified V2.5 CAD mechanical tolerance details (±0.05/±0.10 mm): (a) bottom wall concentric 4.4 mm / SJ-43516 3.5 mm TRRS (Z=13.45) / USB-C clearances and MK400 Ø1.0 mm MEMS mic pinhole, (b) +X wall EVQP7A01P side plunger and 14_microsd_door flush bay section, (c) iPhone 17e top-left circular camera ring (+41.0, +42.0), flush D306 optical baffle (+25.5, +42.0), and U321 Ø2.50 mm ALS acceptance cone, and (d) Safety #9 0.80 mm Kapton/Poron battery barrier alongside stepped CNC thermal bosses with 1.0 mm TIM pads.",
    }


def gen_pcb_critical_domains_detail() -> dict:
    """Generate 4-panel magnified PCB critical-layout blueprint (mm dims & rules)."""
    fig = plt.figure(figsize=(10.6, 6.8), constrained_layout=True)
    gs = gridspec.GridSpec(2, 2, figure=fig, wspace=0.10, hspace=0.16)
    ax_a = fig.add_subplot(gs[0, 0])
    ax_b = fig.add_subplot(gs[0, 1])
    ax_c = fig.add_subplot(gs[1, 0])
    ax_d = fig.add_subplot(gs[1, 1])

    # ---- Panel (a): U1 289-Ball 0.65 mm BGA POFV + C1..C15 Ring + L1/C9 Core Loop ----
    ax_a.set_xlim(-14.0, 14.0)
    ax_a.set_ylim(-11.5, 11.5)
    ax_a.set_aspect("equal")
    ax_a.grid(True, color="#E2E8F0", lw=0.45, ls=":")
    ax_a.set_xlabel("Relative X from U1 Center (mm)", fontsize=7.4)
    ax_a.set_ylabel("Relative Y from U1 Center (mm)", fontsize=7.4)

    # U1 BGA-289 body (12.0 x 12.0 mm, 17x17 @ 0.65 mm pitch)
    ax_a.add_patch(Rectangle((-6.0, -6.0), 12.0, 12.0, fc="#F8FAFC", ec=C_NAVY, lw=1.2, zorder=1))
    coords = np.linspace(-5.2, 5.2, 17)
    bx, by = np.meshgrid(coords, coords)
    ax_a.scatter(bx.ravel(), by.ravel(), s=4.0, color="#D97706", edgecolors="none", zorder=2, label="0.25 mm Pad / 0.15 mm POFV")
    ax_a.scatter(bx.ravel()[::3], by.ravel()[::3], s=1.2, color="white", zorder=3)

    # B.Cu C1..C15 decoupling ring (0402 dashed outline under BGA perimeter)
    ring_pts = [(-4.2, -4.5), (-1.4, -4.5), (1.4, -4.5), (4.2, -4.5),
                (-4.2, 4.5), (-1.4, 4.5), (1.4, 4.5), (4.2, 4.5),
                (-4.6, -2.0), (-4.6, 0.5), (-4.6, 2.5), (4.6, -2.0), (4.6, 0.5), (4.6, 2.5)]
    for rx, ry in ring_pts:
        ax_a.add_patch(Rectangle((rx - 0.55, ry - 0.30), 1.10, 0.60, fc="#DBEAFE", ec=C_BLUE, lw=0.65, ls="--", zorder=4))

    # L1 (2.2 uH SPM5020) & C9 (47 uF) tight core DCDC loop above U1
    ax_a.add_patch(Rectangle((-4.0, 6.8), 5.2, 5.0 * 0.72, fc="#334155", ec=C_NAVY, lw=1.0, zorder=4))
    ax_a.text(-1.4, 8.6, "L1 2.2 µH\nSPM5020", ha="center", va="center", fontsize=5.4, color="white", fontweight="bold", zorder=5)
    ax_a.add_patch(Rectangle((2.0, 7.2), 2.8, 1.8, fc="#FDE68A", ec=C_AMBER, lw=0.9, zorder=4))
    ax_a.text(3.4, 8.1, "C9 47µF", ha="center", va="center", fontsize=5.2, color=C_NAVY, fontweight="bold", zorder=5)
    # Highlight tight hot loop (< 6 mm)
    ax_a.add_patch(FancyBboxPatch((-4.4, 4.5), 9.6, 6.2, boxstyle="round,pad=0.2,rounding_size=0.8",
                                  fc="none", ec=C_CRIMSON, lw=1.1, ls="-.", zorder=6))
    ax_a.text(5.8, 9.6, "Core DCDC\nHot Loop\n< 6 mm", fontsize=5.6, color=C_CRIMSON, fontweight="bold", ha="left", va="center")

    _draw_dim_h(ax_a, -6.0, 6.0, -7.8, "12.00 mm (17×17 @ 0.65 pitch)", y_ext=-6.0, text_offset=-1.5, fontsize=5.8)
    ax_a.annotate("POFV Via-in-Pad\nØ0.15 drill / Ø0.25 pad\n0.125 mm trace escape",
                  xy=(-5.2, 0.0), xytext=(-10.2, -2.5), fontsize=5.2, fontweight="bold", color=C_SLATE, ha="center",
                  arrowprops=dict(arrowstyle="->", color=C_SLATE, lw=0.75),
                  bbox=dict(boxstyle="round,pad=0.14", fc="white", ec=C_SLATE, lw=0.5), zorder=7)
    ax_a.annotate("C1–C15 B.Cu\nDecoupling Ring", xy=(4.6, -2.0), xytext=(10.2, -4.5), fontsize=5.2,
                  fontweight="bold", color=C_BLUE, ha="center",
                  arrowprops=dict(arrowstyle="->", color=C_BLUE, lw=0.75),
                  bbox=dict(boxstyle="round,pad=0.14", fc="white", ec=C_BLUE, lw=0.5), zorder=7)
    ax_a.set_title("(a) U1 289-BGA 0.65 mm POFV, Decoupling Ring & L1/C9 Loop", fontsize=8.0)

    # ---- Panel (b): U309 ESP32-C6 & U405 FSC-BT1058 2.4 GHz RF Keepouts ----
    ax_b.set_xlim(-2, 114)
    ax_b.set_ylim(44, -6)  # KiCad +Y downward
    ax_b.set_aspect("equal")
    ax_b.grid(True, color="#E2E8F0", lw=0.45, ls=":")
    ax_b.set_xlabel("KiCad X (mm) — Top Board Edge (Y = 0..42 mm)", fontsize=7.4)
    ax_b.set_ylabel("KiCad Y (mm)", fontsize=7.4)

    # Top strip of PCB with GND plane fill outside keepouts
    ax_b.add_patch(Rectangle((0, 0), 112.0, 40.0, fc="#DCFCE7", ec=C_NAVY, lw=1.2, zorder=1))
    # Copper-free RF keepout zones (all 8 layers)
    ax_b.add_patch(Rectangle((5.5, 0.0), 23.5, 9.0, fc="#FEE2E2", ec=C_CRIMSON, lw=1.0, ls="--", hatch="xxx", zorder=2))
    ax_b.add_patch(Rectangle((81.0, 0.0), 24.5, 11.0, fc="#FEE2E2", ec=C_CRIMSON, lw=1.0, ls="--", hatch="xxx", zorder=2))
    # Module shields
    ax_b.add_patch(Rectangle((8.5, 9.0), 18.0, 18.5, fc="#E2E8F0", ec=C_NAVY, lw=1.0, zorder=3))
    ax_b.add_patch(Rectangle((86.5, 11.0), 13.0, 22.0, fc="#E2E8F0", ec=C_NAVY, lw=1.0, zorder=3))
    # Antenna traces
    ax_b.plot([12, 12, 16, 16, 20, 20, 23], [8.5, 2.5, 2.5, 6.5, 6.5, 2.5, 2.5], color=C_AMBER, lw=1.8, zorder=4)
    ax_b.add_patch(Rectangle((89.5, 3.5), 7.0, 3.0, fc="#FDE68A", ec=C_AMBER, lw=1.0, zorder=4))

    ax_b.text(17.5, 18.2, "U309\nESP32-C6\nRF Shield", ha="center", va="center", fontsize=5.8, fontweight="bold", color=C_NAVY, zorder=5)
    ax_b.text(93.0, 22.0, "U405\nBT1058\nShield", ha="center", va="center", fontsize=5.8, fontweight="bold", color=C_NAVY, zorder=5)
    ax_b.text(56.0, 20.0, "Solid GND Planes (In1/In3/In5)\n+ FPC Connectors J300–J302\n(>52 mm Isolation Between Radios)",
              ha="center", va="center", fontsize=5.9, fontweight="bold", color="#166534",
              bbox=dict(boxstyle="round,pad=0.22", fc="white", ec="#166534", lw=0.6), zorder=5)
    _draw_dim_h(ax_b, 5.5, 29.0, -3.2, "23.5×9.0 Keepout", y_ext=0.0, text_offset=-1.6, fontsize=5.6, color=C_CRIMSON)
    _draw_dim_h(ax_b, 81.0, 105.5, -3.2, "24.5×11.0 Keepout", y_ext=0.0, text_offset=-1.6, fontsize=5.6, color=C_CRIMSON)
    ax_b.text(17.5, 33.5, "All 8 Layers Copper-Free\n(360° PC Radome Above)", ha="center", va="center",
              fontsize=5.5, color=C_CRIMSON, fontweight="bold",
              bbox=dict(boxstyle="round,pad=0.14", fc="white", ec=C_CRIMSON, lw=0.5))
    ax_b.text(93.0, 37.5, "All 8 Layers Copper-Free\n(2.4 GHz λ_eff/4 = 18 mm)", ha="center", va="center",
              fontsize=5.5, color=C_CRIMSON, fontweight="bold",
              bbox=dict(boxstyle="round,pad=0.14", fc="white", ec=C_CRIMSON, lw=0.5))
    ax_b.set_title("(b) U309 ESP32-C6 & U405 FSC-BT1058 2.4 GHz Antenna Keepouts", fontsize=8.0)

    # ---- Panel (c): Quiet SE Audio Bay Signal Flow & Switcher GND Fence ----
    ax_c.set_xlim(54, 118)
    ax_c.set_ylim(158, 66)  # KiCad +Y downward
    ax_c.set_aspect("equal")
    ax_c.grid(True, color="#E2E8F0", lw=0.45, ls=":")
    ax_c.set_xlabel("KiCad X (mm) — Quiet SE Bay (X ≥ 60, Y ≥ 70)", fontsize=7.4)
    ax_c.set_ylabel("KiCad Y (mm)", fontsize=7.4)

    ax_c.add_patch(Rectangle((60.0, 70.0), 54.0, 84.0, fc="#F0FDFA", ec=C_TEAL, lw=1.1, ls="--", zorder=1))
    # Switcher sub-zones (U418/U419 & U437) isolated by GND via stitching fences
    ax_c.add_patch(Rectangle((98.8, 96.5), 14.2, 20.0, fc="#FEF2F2", ec=C_CRIMSON, lw=0.9, ls=":", zorder=2))
    ax_c.add_patch(Rectangle((76.0, 70.5), 11.0, 22.0, fc="#FEF2F2", ec=C_CRIMSON, lw=0.9, ls=":", zorder=2))
    # GND stitching via fences cleanly flanking switchers without crossing BUF634A
    fence1_y = np.linspace(71, 93, 12)
    ax_c.scatter(np.full_like(fence1_y, 88.2), fence1_y, s=6.5, color=C_NAVY, marker="o", zorder=4, label="GND Via Fence (1.5 mm)")
    ax_c.scatter(np.full(11, 97.6), np.linspace(96.5, 116.5, 11), s=6.5, color=C_NAVY, marker="o", zorder=4)

    # Signal chain blocks (generous inner padding, zero edge overlap)
    blocks = [
        (90.0, 71.0, 23.0, 10.4, "#DBEAFE", C_BLUE,   "U415 ES9039Q2M\n+ OPA1612 I/V"),
        (90.0, 83.2, 23.0, 11.2, "#DCFCE7", "#15803D","U420–U422 LDOs\nLT3045/3094/3042"),
        (61.5, 97.5, 34.5, 19.5, "#E0E7FF", C_SLATE,  "U425 OPA1622 (IEM)\n8× BUF634A (U429–U436)"),
        (61.5, 121.0, 38.5, 8.0, "#F3E8FF", C_PURPLE, "K400–K403 (4× Omron G6K-2F-Y)"),
        (71.0, 140.5, 10.5, 12.5, "#FEF3C7", C_AMBER, "J401\n3.5mm"),
        (91.0, 134.0, 11.5, 19.0, "#FEF3C7", C_NAVY,  "J402\n4.4mm"),
    ]
    for x, y, w, h, fc, ec, lbl in blocks:
        ax_c.add_patch(Rectangle((x, y), w, h, fc=fc, ec=ec, lw=0.95, zorder=3))
        ax_c.text(x + w/2, y + h/2, lbl, ha="center", va="center", fontsize=4.6, fontweight="bold", color=C_NAVY, zorder=5)

    # Signal flow arrows
    for (x1, y1), (x2, y2) in [((98.0, 94.4), (82.0, 97.5)), ((80.0, 117.0), (80.0, 121.0)),
                               ((76.2, 129.0), (76.2, 140.5)), ((96.8, 129.0), (96.8, 134.0))]:
        ax_c.annotate("", xy=(x2, y2), xytext=(x1, y1),
                      arrowprops=dict(arrowstyle="-|>", color=C_BLUE, lw=1.15), zorder=6)
    ax_c.text(81.5, 81.5, "U418/\nU419\nSw.", ha="center", va="center", fontsize=4.8, color=C_CRIMSON, fontweight="bold", zorder=5)
    ax_c.text(105.9, 106.5, "U437\nLT8582\n±12V", ha="center", va="center", fontsize=4.7, color=C_CRIMSON, fontweight="bold", zorder=5)
    ax_c.legend(loc="lower left", fontsize=5.5, framealpha=0.95)
    ax_c.set_title("(c) Quiet SE Audio Bay Signal Flow & GND Fence", fontsize=8.0)

    # ---- Panel (d): 90 Ω USB & 100 Ω MIPI CSI-2 Coupled Microstrip Cross-Sections ----
    ax_d.set_xlim(0, 100)
    ax_d.set_ylim(0, 56)
    ax_d.axis("off")

    # Solid In1.Cu GND reference plane (bottom bar) + 100 um PP 3313 dielectric (εr = 4.10)
    ax_d.add_patch(Rectangle((4, 6), 92, 5.5, fc="#B45309", ec=C_NAVY, lw=0.95))
    ax_d.text(50, 8.75, "In1.Cu SOLID GND REFERENCE PLANE (15.2 µm / 0.5 oz)", ha="center", va="center",
              fontsize=6.1, color="white", fontweight="bold")
    ax_d.add_patch(Rectangle((4, 11.5), 92, 16.0, fc="#E2E8F0", ec=C_NAVY, lw=0.85))
    ax_d.text(50, 19.5, "PP 3313 FR4 Prepreg: H = 100 µm (0.100 mm), εr = 4.10, tan δ = 0.020",
              ha="center", va="center", fontsize=6.0, color=C_SLATE, fontweight="bold")

    # Left: 90 ohm USB diff pair (w=0.149, s=0.140)
    ax_d.add_patch(Rectangle((12, 27.5), 11, 5.2, fc="#D97706", ec=C_NAVY, lw=0.95))
    ax_d.add_patch(Rectangle((31, 27.5), 11, 5.2, fc="#D97706", ec=C_NAVY, lw=0.95))
    ax_d.text(17.5, 30.1, "D+", ha="center", va="center", fontsize=6.0, color="white", fontweight="bold")
    ax_d.text(36.5, 30.1, "D-", ha="center", va="center", fontsize=6.0, color="white", fontweight="bold")
    _draw_dim_h(ax_d, 12, 23, 35.8, "w=0.149", y_ext=32.7, text_offset=2.6, fontsize=5.8, color=C_BLUE)
    _draw_dim_h(ax_d, 23, 31, 35.8, "s=0.140", y_ext=32.7, text_offset=-2.6, fontsize=5.6, color=C_CRIMSON)
    ax_d.text(27.0, 46.5, "USB 2.0 Differential Pair\nZ_diff = 90.0 Ω ±10%\n(F.Cu 35 µm · 1 oz)",
              ha="center", va="center", fontsize=6.2, fontweight="bold", color=C_BLUE,
              bbox=dict(boxstyle="round,pad=0.22", fc="#EFF6FF", ec=C_BLUE, lw=0.7))

    # Right: 100 ohm MIPI CSI-2 diff pair (w=0.116, s=0.140)
    ax_d.add_patch(Rectangle((58, 27.5), 8.6, 5.2, fc="#D97706", ec=C_NAVY, lw=0.95))
    ax_d.add_patch(Rectangle((74.6, 27.5), 8.6, 5.2, fc="#D97706", ec=C_NAVY, lw=0.95))
    ax_d.text(62.3, 30.1, "P", ha="center", va="center", fontsize=6.0, color="white", fontweight="bold")
    ax_d.text(78.9, 30.1, "N", ha="center", va="center", fontsize=6.0, color="white", fontweight="bold")
    _draw_dim_h(ax_d, 58, 66.6, 35.8, "w=0.116", y_ext=32.7, text_offset=2.6, fontsize=5.8, color=C_TEAL)
    _draw_dim_h(ax_d, 66.6, 74.6, 35.8, "s=0.140", y_ext=32.7, text_offset=-2.6, fontsize=5.6, color=C_CRIMSON)
    ax_d.text(71.0, 46.5, "MIPI CSI-2 D-PHY Pair\nZ_diff = 100.0 Ω ±10%\n(Skew ΔL ≤ 0.5 mm)",
              ha="center", va="center", fontsize=6.2, fontweight="bold", color="#0F766E",
              bbox=dict(boxstyle="round,pad=0.22", fc="#F0FDFA", ec=C_TEAL, lw=0.7))

    ax_d.text(50, 2.2, "Soldermask: 10 µm FR4 Green (εr = 3.5) · SE 50 Ω Microstrip: w = 0.180 mm · Stripline 50 Ω (In2/In4): w = 0.125 mm",
              ha="center", va="center", fontsize=5.6, color=C_MUTED, style="italic")
    ax_d.set_title("(d) Controlled-Impedance Microstrip Pair Cross-Sections (JLC08161H-3313)", fontsize=8.0)

    out_path = ASSETS_V2 / "pcb_critical_domains_detail.png"
    fig.savefig(out_path)
    plt.close(fig)
    return {
        "file": str(out_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "caption": "Magnified PCB critical-domain layout blueprints: (a) U1 289-BGA 0.65 mm POFV via-in-pad with B.Cu C1-C15 decoupling ring and L1/C9 core loop, (b) U309 ESP32-C6 and U405 FSC-BT1058 2.4 GHz all-layer RF keepouts, (c) Quiet SE Audio Bay signal flow and GND via fence isolating switchers, and (d) 90 ohm USB and 100 ohm MIPI CSI-2 coupled microstrip geometries over In1.Cu solid GND.",
    }


# ============================================================================
# 8. COMPLETE ASSET & DATASHEET INDEX (assets_v2/index.json)
# ============================================================================
