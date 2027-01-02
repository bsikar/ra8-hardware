#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Annotated 3D model showcase plate generators for RA8 Rev 1.0 docs."""

from __future__ import annotations

from pathlib import Path

import matplotlib.gridspec as gridspec
import numpy as np
from PIL import Image

from fig_common import (
    C_AMBER,
    C_BLUE,
    C_CRIMSON,
    C_PURPLE,
    C_TEAL,
    ASSETS_V2,
    C_NAVY,
    C_SLATE,
    PREVIEW_DIR,
    PX_PER_MM_X,
    PX_PER_MM_Y,
    PX_X0,
    PX_X1,
    PX_Y0,
    RENDERS_DIR,
    REPO_ROOT,
    plt,
)


def mm_to_px_top(x_mm: float, y_mm: float) -> tuple[float, float]:
    return PX_X0 + x_mm * PX_PER_MM_X, PX_Y0 + y_mm * PX_PER_MM_Y


def mm_to_px_bot(x_mm: float, y_mm: float) -> tuple[float, float]:
    return PX_X1 - x_mm * PX_PER_MM_X, PX_Y0 + y_mm * PX_PER_MM_Y


def crop_mm(img: np.ndarray, x0: float, y0: float, x1: float, y1: float, bottom: bool = False):
    """Crop preview_top or preview_bottom by board mm coordinates and return (subimg, origin_px)."""
    if not bottom:
        px0, py0 = mm_to_px_top(x0, y0)
        px1, py1 = mm_to_px_top(x1, y1)
    else:
        px1, py0 = mm_to_px_bot(x0, y0)
        px0, py1 = mm_to_px_bot(x1, y1)
    ix0, ix1 = max(0, int(round(min(px0, px1)))), min(img.shape[1], int(round(max(px0, px1))))
    iy0, iy1 = max(0, int(round(min(py0, py1)))), min(img.shape[0], int(round(max(py0, py1))))
    return img[iy0:iy1, ix0:ix1], (ix0, iy0)


def annotate_top_points(ax, origin_px: tuple[int, int], items: list[tuple[str, float, float, float, float, str]], bottom: bool = False) -> None:
    """Draw clean IEEE callouts: (label, x_mm, y_mm, tx_mm, ty_mm, color)."""
    ox, oy = origin_px
    for label, xmm, ymm, txmm, tymm, col in items:
        if bottom:
            px, py = mm_to_px_bot(xmm, ymm)
            tx, ty = mm_to_px_bot(txmm, tymm)
        else:
            px, py = mm_to_px_top(xmm, ymm)
            tx, ty = mm_to_px_top(txmm, tymm)
        ax.plot(px - ox, py - oy, "o", color="white", mec=col, mew=1.4, ms=4.5, zorder=5)
        ax.annotate(
            label,
            xy=(px - ox, py - oy),
            xytext=(tx - ox, ty - oy),
            fontsize=7.1,
            fontweight="bold",
            color=C_NAVY,
            ha="center",
            va="center",
            zorder=6,
            arrowprops=dict(arrowstyle="-|>", color=col, lw=1.1, shrinkA=2, shrinkB=4),
            bbox=dict(boxstyle="round,pad=0.22", fc="white", ec=col, lw=0.85, alpha=0.95),
        )


def load_rgb_white(path: Path) -> np.ndarray:
    """Load PNG compositing any RGBA transparency onto a clean white matte."""
    im = Image.open(path)
    if im.mode == "RGBA":
        bg = Image.new("RGB", im.size, (255, 255, 255))
        bg.paste(im, mask=im.split()[-1])
        return np.array(bg)
    return np.array(im.convert("RGB"))


def gen_3d_plates() -> dict:
    im_top = load_rgb_white(PREVIEW_DIR / "preview_top.png")
    im_bot = load_rgb_white(PREVIEW_DIR / "preview_bottom.png")
    im_iso_s = load_rgb_white(PREVIEW_DIR / "preview_iso_south.png")
    im_hero = load_rgb_white(RENDERS_DIR / "pcb_blender_hero.png")

    plates_meta = {}

    # --- Plate 1: Ch1 MCU Core & Memory Subsystem ---
    fig = plt.figure(figsize=(7.6, 4.4), constrained_layout=True)
    gs = gridspec.GridSpec(2, 2, figure=fig, width_ratios=[1.30, 1.0], wspace=0.08)
    ax_main = fig.add_subplot(gs[:, 0])
    ax_r1 = fig.add_subplot(gs[0, 1])
    ax_r2 = fig.add_subplot(gs[1, 1])

    sub, orig = crop_mm(im_top, -2, 42, 86, 102)
    ax_main.imshow(sub)
    annotate_top_points(ax_main, orig, [
        ("U1: RA8P1\n(BGA-289)", 49.0, 74.0, 48.0, 50.0, C_SLATE),
        ("U100: 512 Mb SDRAM\n(TSOP-86)", 70.5, 74.0, 71.0, 50.5, C_BLUE),
        ("U101: Octal NOR\n(BGA-24)", 34.0, 65.0, 26.0, 48.5, C_TEAL),
        ("J100: microSD\n(DM3AT)", 10.5, 58.0, 15.0, 75.5, C_AMBER),
        ("L1: 2.2 µH\n(SPM5020)", 47.5, 62.2, 57.5, 57.0, C_CRIMSON),
        ("Y1 / Y2\n24M / 32.768k", 58.8, 76.5, 66.5, 94.5, C_PURPLE),
        ("J1: 10-pin SWD\n& U2 TPS3890", 36.5, 89.0, 26.0, 95.5, C_SLATE),
    ])
    ax_main.set_title("(a) Top-Side MCU, SDRAM, Octal Flash & microSD", fontsize=8.2)
    ax_main.axis("off")

    sub_b, orig_b = crop_mm(im_bot, 26, 56, 76, 94, bottom=True)
    ax_r1.imshow(sub_b)
    annotate_top_points(ax_r1, orig_b, [
        ("BGA-289 Underside\nDecoupling Array", 49.0, 74.0, 49.0, 61.5, C_SLATE),
    ], bottom=True)
    ax_r1.set_title("(b) B.Cu Decoupling under U1", fontsize=8.0)
    ax_r1.axis("off")

    ax_r2.imshow(im_iso_s[380:780, 460:1040])
    ax_r2.set_title("(c) Isometric 3D Package Profile", fontsize=8.0)
    ax_r2.axis("off")

    p1 = ASSETS_V2 / "models_3d_ch1.png"
    fig.savefig(p1)
    plt.close(fig)
    plates_meta["ch1"] = {
        "file": str(p1.relative_to(REPO_ROOT)).replace("\\", "/"),
        "caption": "Chapter 1 3D package showcase: RA8P1 BGA-289 (U1), AS4C16M32SC TSOP-86 SDRAM (U100), S28HL01GT BGA-24 Octal NOR (U101), DM3AT microSD (J100), SPM5020 DCDC inductor (L1), clocks (Y1/Y2), SWD header (J1), and B.Cu BGA decoupling array.",
    }

    # --- Plate 2: Ch2 Power & 2S Battery Subsystem ---
    fig = plt.figure(figsize=(7.6, 4.4), constrained_layout=True)
    gs = gridspec.GridSpec(2, 2, figure=fig, width_ratios=[1.30, 1.0], wspace=0.08)
    ax_main = fig.add_subplot(gs[:, 0])
    ax_r1 = fig.add_subplot(gs[0, 1])
    ax_r2 = fig.add_subplot(gs[1, 1])

    sub, orig = crop_mm(im_top, -2, 104, 62, 156)
    ax_main.imshow(sub)
    annotate_top_points(ax_main, orig, [
        ("J201: 2S LiPo\n(JST-XH 4-pin)", 6.0, 113.5, 14.0, 107.0, C_CRIMSON),
        ("U213: BQ25798\n2S Charger", 35.5, 120.5, 34.0, 108.5, C_SLATE),
        ("L200: 1.0 µH 7 A\n(SRP5030T)", 35.5, 128.5, 34.0, 138.0, C_AMBER),
        ("U221: TPS62933\n+ L210–L212", 51.5, 120.5, 51.0, 108.5, C_BLUE),
        ("U201: TPS25751\nUSB-C PD 3.1", 14.0, 129.0, 16.0, 122.0, C_TEAL),
        ("J200: USB-C\n12401610E4", 14.0, 148.0, 16.0, 140.5, C_NAVY),
        ("U232: LTC2954\n& U231 UVLO", 46.5, 145.5, 45.5, 152.5, C_PURPLE),
    ])
    ax_main.set_title("(a) Power Entry, 2S Charger & Main Buck Bay", fontsize=8.2)
    ax_main.axis("off")

    ax_r1.imshow(im_iso_s[680:1176, 440:980])
    ax_r1.set_title("(b) Isometric: USB-C, JST-XH & Inductors", fontsize=8.0)
    ax_r1.axis("off")

    ax_r2.imshow(im_hero[500:1050, 80:660])
    ax_r2.set_title("(c) Cycles Render: Power Entry & SW Edge", fontsize=8.0)
    ax_r2.axis("off")

    p2 = ASSETS_V2 / "models_3d_ch2.png"
    fig.savefig(p2)
    plt.close(fig)
    plates_meta["ch2"] = {
        "file": str(p2.relative_to(REPO_ROOT)).replace("\\", "/"),
        "caption": "Chapter 2 3D package showcase: USB-C PD 3.1 receptacle (J200) and TPS25751 (U201), JST-XH 2S battery connector (J201), BQ25798 buck-boost charger (U213) with 7 A inductor (L200), TPS62933 main buck (U221), and LTC2954/TPS3700 power supervisor bay.",
    }

    # --- Plate 3: Ch3 Display, Peripherals & RF Subsystem ---
    fig = plt.figure(figsize=(7.6, 4.4), constrained_layout=True)
    gs = gridspec.GridSpec(2, 2, figure=fig, width_ratios=[1.30, 1.0], wspace=0.08)
    ax_main = fig.add_subplot(gs[:, 0])
    ax_r1 = fig.add_subplot(gs[0, 1])
    ax_r2 = fig.add_subplot(gs[1, 1])

    sub, orig = crop_mm(im_top, -2, -2, 88, 52)
    ax_main.imshow(sub)
    annotate_top_points(ax_main, orig, [
        ("U309: ESP32-C6\n+ λ/4 Keepout", 17.5, 14.5, 16.0, 32.0, C_CRIMSON),
        ("J300 / J301 / J302\nEPD, Touch, FL FPCs", 49.0, 4.8, 55.0, 12.0, C_SLATE),
        ("U300: TPS651851\nEPD HV PMIC", 40.0, 15.5, 38.0, 26.5, C_BLUE),
        ("J304: MIPI CSI-2\nCamera FPC", 40.0, 38.5, 40.0, 47.0, C_TEAL),
        ("L302 / L303\nTPS61165 FL Boost", 65.5, 27.0, 64.0, 20.0, C_AMBER),
        ("D306: Cree XQ-E\n4000K Flash LED", 81.5, 37.5, 73.0, 45.5, C_PURPLE),
    ])
    ax_main.set_title("(a) Top-Side RF, EPD PMIC, Camera & Frontlight", fontsize=8.2)
    ax_main.axis("off")

    sub_b3, orig_b3 = crop_mm(im_bot, 55, 0, 95, 26, bottom=True)
    ax_r1.imshow(sub_b3)
    annotate_top_points(ax_r1, orig_b3, [
        ("U321: OPT4001 ALS\n(B.Cu Optical Aperture)", 75.0, 8.0, 75.0, 18.5, C_TEAL),
    ], bottom=True)
    ax_r1.set_title("(b) B.Cu Optical ALS (U321)", fontsize=8.0)
    ax_r1.axis("off")

    ax_r2.imshow(im_iso_s[220:600, 260:780])
    ax_r2.set_title("(c) Isometric: ESP32-C6 & FPC Headers", fontsize=8.0)
    ax_r2.axis("off")

    p3 = ASSETS_V2 / "models_3d_ch3.png"
    fig.savefig(p3)
    plt.close(fig)
    plates_meta["ch3"] = {
        "file": str(p3.relative_to(REPO_ROOT)).replace("\\", "/"),
        "caption": "Chapter 3 3D package showcase: ESP32-C6-WROOM-1-N8 with antenna keepout (U309), EPD/Touch/Frontlight FPCs (J300–J302), TPS651851 HV PMIC (U300), MIPI CSI-2 camera header (J304), Cree XQ-E High-CRI flash LED (D306), dual TPS61165 boost inductors (L302/L303), B.Cu OPT4001 ALS (U321), and side EVQP7A tactile switches.",
    }

    # --- Plate 4: Ch4 Audio DAC & Balanced Amplifier Subsystem ---
    fig = plt.figure(figsize=(7.6, 4.6), constrained_layout=True)
    gs = gridspec.GridSpec(2, 2, figure=fig, width_ratios=[1.12, 1.05], wspace=0.10)
    ax_main = fig.add_subplot(gs[:, 0])
    ax_r1 = fig.add_subplot(gs[0, 1])
    ax_r2 = fig.add_subplot(gs[1, 1])

    sub, orig = crop_mm(im_top, 55, 4, 114, 156)
    ax_main.imshow(sub)
    annotate_top_points(ax_main, orig, [
        ("U405: FSC-BT1058\n(QCC5181 BT)", 93.0, 20.8, 74.0, 18.0, C_CRIMSON),
        ("U400: XMOS XU316\n& Y401/Y402 Clocks", 96.0, 46.0, 75.0, 46.0, C_SLATE),
        ("U415: ES9039Q2M\n+ OPA1612 I/V", 95.0, 74.0, 74.0, 68.0, C_BLUE),
        ("U420–U422: LT3045/\nLT3094/LT3042 LDOs", 95.0, 89.0, 74.0, 88.0, C_TEAL),
        ("U429–U436: 8× BUF634A\n+ U437 LT8582", 82.0, 112.0, 74.0, 102.0, C_AMBER),
        ("K400–K403: 4× Omron\nG6K-2F-Y Relays", 80.0, 125.5, 80.0, 137.0, C_PURPLE),
        ("J401 3.5 mm &\nJ402 4.4 mm Gold", 86.0, 151.0, 72.0, 146.0, C_NAVY),
    ])
    ax_main.set_title("(a) Quiet SE Audio Bay & DAC Spine", fontsize=8.2)
    ax_main.axis("off")

    ax_r1.imshow(im_iso_s[520:1030, 850:1470])
    ax_r1.set_title("(b) Isometric: BUF634A, Relays & Jacks", fontsize=8.0)
    ax_r1.axis("off")

    ax_r2.imshow(im_hero[580:1150, 420:1060])
    ax_r2.set_title("(c) Cycles Render: Relays & Gold Jacks", fontsize=8.0)
    ax_r2.axis("off")

    p4 = ASSETS_V2 / "models_3d_ch4.png"
    fig.savefig(p4)
    plt.close(fig)
    plates_meta["ch4"] = {
        "file": str(p4.relative_to(REPO_ROOT)).replace("\\", "/"),
        "caption": "Chapter 4 3D package showcase: FSC-BT1058 BT audio module (U405), XMOS XU316 UAC2 bridge (U400), ES9039Q2M DAC (U415) with OPA1612 I/V stages, LT3045/LT3094/LT3042 ultra-low-noise LDOs, LT8582 ±12 V pre-regulator (U437), 8× BUF634A balanced buffers, 4× Omron G6K-2F-Y relays (K400–K403), and gold-plated 3.5 mm / 4.4 mm headphone jacks (J401/J402).",
    }

    return plates_meta


# ============================================================================
# 7. DIMENSIONED ORTHOGRAPHIC TECHNICAL BLUEPRINTS (PCB & V2.4 ENCLOSURE)
# ============================================================================
