#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Shared paths, IEEE matplotlib style, and ngspice wrdata runner for doc figures."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
if str(_WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(_WORKSPACE_ROOT))

from libs.hwcheck.spice_harness import find_ngspice, run_ngspice_wrdata  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
ASSETS_V2 = REPO_ROOT / "docs" / "design_doc" / "assets"
ASSETS_MIRROR = REPO_ROOT / "docs" / "design_doc" / "assets_mirror"
PREVIEW_DIR = REPO_ROOT / "exports" / "renders"
RENDERS_DIR = REPO_ROOT / "exports" / "renders"
PAGES_DIR = REPO_ROOT / "exports" / "pages"
DS_ROOT = REPO_ROOT / "docs" / "chip_verification_manual" / "assets"
PCB_PATH = REPO_ROOT / "ra8-dap-ereader_rev1.kicad_pcb"
MECH_ENV_PATH = REPO_ROOT / "mechanical" / "pcb_mechanical_envelope.json"

BOARD_W_MM = 112.0
BOARD_H_MM = 154.0
PX_X0, PX_X1 = 383.0, 1183.0
PX_Y0, PX_Y1 = 38.0, 1138.0
PX_PER_MM_X = (PX_X1 - PX_X0) / BOARD_W_MM
PX_PER_MM_Y = (PX_Y1 - PX_Y0) / BOARD_H_MM

C_NAVY = "#111827"
C_SLATE = "#1E3A5F"
C_BLUE = "#2563EB"
C_TEAL = "#0D9488"
C_CRIMSON = "#B91C1C"
C_AMBER = "#B45309"
C_PURPLE = "#6D28D9"
C_MUTED = "#4B5563"
C_GRID = "#CBD5E1"
C_BG = "#F8FAFC"


def configure_ieee_style() -> None:
    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["DejaVu Serif", "Times New Roman", "serif"],
        "mathtext.fontset": "stix",
        "font.size": 8.5,
        "axes.titlesize": 9.5,
        "axes.titleweight": "bold",
        "axes.labelsize": 8.5,
        "axes.edgecolor": C_NAVY,
        "axes.linewidth": 0.75,
        "axes.facecolor": "white",
        "axes.grid": True,
        "grid.color": C_GRID,
        "grid.linewidth": 0.5,
        "grid.linestyle": "--",
        "grid.alpha": 0.85,
        "xtick.labelsize": 8.0,
        "ytick.labelsize": 8.0,
        "xtick.direction": "in",
        "ytick.direction": "in",
        "xtick.major.width": 0.7,
        "ytick.major.width": 0.7,
        "legend.fontsize": 7.6,
        "legend.frameon": True,
        "legend.facecolor": "white",
        "legend.edgecolor": C_GRID,
        "legend.framealpha": 0.94,
        "lines.linewidth": 1.35,
        "figure.facecolor": "white",
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.08,
    })


__all__ = [
    "ASSETS_MIRROR",
    "ASSETS_V2",
    "BOARD_H_MM",
    "BOARD_W_MM",
    "C_AMBER",
    "C_BG",
    "C_BLUE",
    "C_CRIMSON",
    "C_GRID",
    "C_MUTED",
    "C_NAVY",
    "C_PURPLE",
    "C_SLATE",
    "C_TEAL",
    "DS_ROOT",
    "MECH_ENV_PATH",
    "PAGES_DIR",
    "PCB_PATH",
    "PREVIEW_DIR",
    "PX_PER_MM_X",
    "PX_PER_MM_Y",
    "PX_X0",
    "PX_X1",
    "PX_Y0",
    "PX_Y1",
    "RENDERS_DIR",
    "REPO_ROOT",
    "configure_ieee_style",
    "find_ngspice",
    "plt",
    "run_ngspice_wrdata",
]
