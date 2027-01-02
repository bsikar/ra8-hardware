#!/usr/bin/env python3
"""Generate 12 exact parametric Build123d B-Rep STEP (AP214) counterparts for
all custom VRML models in libs/3dmodels/Espresso_Custom.3dshapes/.

Geometry, coordinates, pin positions, heights, and material colors match
gen_espresso_3d_blender.py 1:1 (KiCad 3D local frame, mm units):
  - X_3d = +X_fp_local (mm)
  - Y_3d = -Y_fp_local (mm)
  - Z_3d = 0.0 at PCB top pad surface, +Z upward, THT pins down to Z < 0
  - Output filename = exact same basename as the .wrl file so KiCad's
    `kicad-cli pcb export step --subst-models` substitutes 100% automatically.
"""

from __future__ import annotations

import json
import math
import pathlib
import re
import sys

from build123d import (
    Align,
    Axis,
    Box,
    Color,
    Compound,
    Cylinder,
    Face,
    Part,
    Plane,
    Polygon,
    Pos,
    Rot,
    Solid,
    Wire,
    chamfer,
    export_step,
    extrude,
    fillet,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
OUT_DIR = REPO_ROOT / "libs" / "3dmodels" / "Espresso_Custom.3dshapes"
MANIFEST_PATH = OUT_DIR / "manifest_espresso.json"

# ---------------------------------------------------------------------------
# Material color palette (matching gen_espresso_3d_blender.py)
# ---------------------------------------------------------------------------
COLORS: dict[str, Color] = {
    "matte_black":   Color(0.08, 0.085, 0.095, 1.0),
    "charcoal_body": Color(0.14, 0.145, 0.16,  1.0),
    "dark_epoxy":    Color(0.10, 0.105, 0.115, 1.0),
    "brown_bail":    Color(0.28, 0.16,  0.10,  1.0),
    "cream_lcp":     Color(0.90, 0.87,  0.78,  1.0),
    "ceramic_white": Color(0.92, 0.90,  0.86,  1.0),
    "label_silver":  Color(0.76, 0.78,  0.80,  1.0),
    "cobalt_blue":   Color(0.09, 0.28,  0.72,  1.0),
    "alps_slate":    Color(0.18, 0.24,  0.34,  1.0),
    "tin_silver":    Color(0.83, 0.84,  0.86,  1.0),
    "stainless":     Color(0.74, 0.76,  0.79,  1.0),
    "nickel":        Color(0.68, 0.70,  0.73,  1.0),
    "gold":          Color(0.88, 0.70,  0.22,  1.0),
    "brass":         Color(0.82, 0.66,  0.28,  1.0),
    "copper_wire":   Color(0.85, 0.48,  0.24,  1.0),
    "glass_fuse":    Color(0.82, 0.91,  0.96,  0.42),
    "pin1_dot":      Color(0.94, 0.94,  0.92,  1.0),
    "ind_body":      Color(0.20, 0.21,  0.23,  1.0),
    "ind_mark":      Color(0.56, 0.58,  0.60,  1.0),
}


def _safe_fillet(solid: Solid, r: float) -> Solid:
    if r <= 0.0:
        return solid
    try:
        return fillet(solid.edges(), r)
    except Exception:
        return solid


class StepBuilder:
    def __init__(self, name: str):
        self.name = name
        self.by_mat: dict[str, list[Solid]] = {}

    def _add(self, mat: str, shape: Solid) -> None:
        self.by_mat.setdefault(mat, []).append(shape)

    def box(
        self,
        x0: float, x1: float,
        y0: float, y1: float,
        z0: float, z1: float,
        mat: str,
        bevel: float = 0.0,
    ) -> None:
        dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
        cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
        s = Pos(cx, cy, cz) * Box(dx, dy, dz)
        if bevel > 0.0:
            r = min(bevel, 0.42 * min(dx, dy, dz))
            s = _safe_fillet(s, r)
        self._add(mat, s)

    def cyl_z(
        self,
        cx: float, cy: float,
        z0: float, z1: float,
        r: float,
        mat: str,
        bevel: float = 0.0,
    ) -> None:
        h = z1 - z0
        cz = 0.5 * (z0 + z1)
        s = Pos(cx, cy, cz) * Cylinder(r, h, align=(Align.CENTER, Align.CENTER, Align.CENTER))
        if bevel > 0.0:
            s = _safe_fillet(s, min(bevel, 0.42 * min(r, h)))
        self._add(mat, s)

    def cyl_x(
        self,
        x0: float, x1: float,
        cy: float, cz: float,
        r: float,
        mat: str,
    ) -> None:
        h = x1 - x0
        cx = 0.5 * (x0 + x1)
        s = Pos(cx, cy, cz) * Rot(0, 90, 0) * Cylinder(r, h, align=(Align.CENTER, Align.CENTER, Align.CENTER))
        self._add(mat, s)

    def cyl_y(
        self,
        cx: float,
        y0: float, y1: float,
        cz: float,
        r: float,
        mat: str,
        bevel: float = 0.0,
    ) -> None:
        h = y1 - y0
        cy = 0.5 * (y0 + y1)
        s = Pos(cx, cy, cz) * Rot(90, 0, 0) * Cylinder(r, h, align=(Align.CENTER, Align.CENTER, Align.CENTER))
        if bevel > 0.0:
            s = _safe_fillet(s, min(bevel, 0.42 * min(r, h)))
        self._add(mat, s)

    def tube_x(
        self,
        x0: float, x1: float,
        cy: float, cz: float,
        r_out: float, r_in: float,
        mat: str,
    ) -> None:
        h = x1 - x0
        cx = 0.5 * (x0 + x1)
        outer = Pos(cx, cy, cz) * Rot(0, 90, 0) * Cylinder(r_out, h, align=(Align.CENTER, Align.CENTER, Align.CENTER))
        inner = Pos(cx, cy, cz) * Rot(0, 90, 0) * Cylinder(r_in, h + 0.2, align=(Align.CENTER, Align.CENTER, Align.CENTER))
        self._add(mat, outer - inner)

    def d_shaft_z(
        self,
        cx: float, cy: float,
        z0: float, z1: float,
        r: float, flat_x: float,
        mat: str,
        bevel: float = 0.22,
    ) -> None:
        h = z1 - z0
        cz = 0.5 * (z0 + z1)
        cyl = Pos(cx, cy, cz) * Cylinder(r, h, align=(Align.CENTER, Align.CENTER, Align.CENTER))
        # Flat cut on +X side at local x = flat_x
        cut_w = r * 2.0
        cut_box = Pos(cx + flat_x + cut_w * 0.5, cy, cz) * Box(cut_w, r * 2.4, h + 0.4)
        s = cyl - cut_box
        if bevel > 0.0:
            try:
                top_edges = s.edges().filter_by(lambda e: abs(e.center().Z - z1) < 1e-3)
                s = chamfer(top_edges, bevel)
            except Exception:
                pass
        self._add(mat, s)

    def prism_xz(
        self,
        pts_xz: list[tuple[float, float]],
        y0: float, y1: float,
        mat: str,
    ) -> None:
        # Extrude polygon in XZ plane from y0 to y1
        pts_2d = [(x, z) for (x, z) in pts_xz]
        wire = Wire.make_polygon([(x, 0.0, z) for (x, z) in pts_2d], close=True)
        face = Face(wire)
        s = extrude(face, amount=(y1 - y0), dir=(0, 1, 0))
        s = Pos(0.0, y0, 0.0) * s
        self._add(mat, s)

    def fuse_clip(
        self,
        r_fuse: float,
        z_axis: float,
        leg_xs: tuple[float, float],
        mat: str,
    ) -> None:
        t = 0.45
        w_y = r_fuse * 2.0 + 1.4
        x_min, x_max = min(leg_xs) - 1.1, max(leg_xs) + 1.1
        self.box(x_min, x_max, -w_y / 2, w_y / 2, 0.0, t, mat, bevel=0.05)
        for lx in leg_xs:
            self.box(lx - 0.65, lx + 0.65, -0.35, 0.35, -3.0, 0.4, mat)
        ear_h = z_axis + r_fuse * 0.72
        for sy in (-1.0, 1.0):
            y_in = sy * (r_fuse - 0.12)
            y_out = sy * (r_fuse + 0.55)
            ya, yb = min(y_in, y_out), max(y_in, y_out)
            self.box(x_min + 0.25, x_max - 0.25, ya, yb, t, ear_h, mat, bevel=0.06)
            ly_in = sy * (r_fuse + 0.12)
            ly_out = sy * (r_fuse + 1.05)
            lya, lyb = min(ly_in, ly_out), max(ly_in, ly_out)
            self.box(x_min + 0.45, x_max - 0.45, lya, lyb, ear_h - 0.5, ear_h + 0.9, mat, bevel=0.05)

    def build_compound(self) -> Compound:
        leaves = []
        for mat, shapes in self.by_mat.items():
            if len(shapes) == 1:
                leaf = shapes[0]
            else:
                leaf = Part(Compound(children=shapes).wrapped)
            leaf.label = f"{self.name}_{mat}"
            leaf.color = COLORS[mat]
            leaves.append(leaf)
        asm = Compound(children=leaves)
        asm.label = self.name
        return asm

    def export_step_file(self, out_path: pathlib.Path) -> tuple[tuple[float, float, float], tuple[float, float, float], int]:
        asm = self.build_compound()
        export_step(asm, str(out_path), write_pcurves=False)
        bb = asm.bounding_box()
        n_solids = len(asm.solids())
        return (bb.min.X, bb.min.Y, bb.min.Z), (bb.max.X, bb.max.Y, bb.max.Z), n_solids


# ---------------------------------------------------------------------------
# 12 Exact Parametric Builders (identical to gen_espresso_3d_blender.py)
# ---------------------------------------------------------------------------
def build_molex_87832_3420() -> StepBuilder:
    pb = StepBuilder("conn_molex_87832_3420_2x17")
    hx, hy, t = 18.8, 3.15, 0.80
    pb.box(-hx, hx, -hy, hy, 0.45, 1.35, "matte_black", bevel=0.08)
    pb.box(-hx, hx, hy - t, hy, 1.35, 6.15, "matte_black", bevel=0.07)
    pb.box(-hx, hx, -hy, -hy + t, 1.35, 6.15, "matte_black", bevel=0.07)
    pb.box(-1.6, 1.6, -hy - 0.15, -hy + t + 0.15, 1.35, 2.35, "matte_black", bevel=0.04)
    pb.box(-hx, -hx + 1.4, -hy, hy, 1.35, 6.15, "matte_black", bevel=0.07)
    pb.box(hx - 1.4, hx, -hy, hy, 1.35, 6.15, "matte_black", bevel=0.07)
    pb.cyl_z(-16.0, -2.85, 6.10, 6.24, 0.45, "pin1_dot")
    for col in range(17):
        x = -16.0 + col * 2.0
        for sy in (-1.0, 1.0):
            pb.box(x - 0.22, x + 0.22, sy * 1.0 - 0.22, sy * 1.0 + 0.22, 0.50, 5.15, "gold")
            ya, yb = sorted((sy * 1.0, sy * 3.1))
            pb.box(x - 0.25, x + 0.25, ya, yb, 0.0, 0.28, "tin_silver")
            ya2, yb2 = sorted((sy * 1.0, sy * 1.5))
            pb.box(x - 0.25, x + 0.25, ya2, yb2, 0.28, 0.72, "tin_silver")
    return pb


def build_keystone_1287_spade250() -> StepBuilder:
    pb = StepBuilder("conn_keystone_1287_spade250")
    pb.box(-4.1, 4.1, -2.2, 2.2, 0.0, 0.82, "brass", bevel=0.08)
    for lx in (-2.54, 2.54):
        pb.box(lx - 0.72, lx + 0.72, -0.42, 0.42, -3.1, 0.2, "tin_silver")
    pts = [
        (-3.175, 0.80), (3.175, 0.80), (3.175, 8.2),
        (2.15, 9.5), (-2.15, 9.5), (-3.175, 8.2),
    ]
    pb.prism_xz(pts, -0.405, 0.405, "brass")
    pb.cyl_y(0.0, -0.44, 0.44, 6.2, 0.90, "charcoal_body")
    pb.box(-3.25, 3.25, -0.52, 0.52, 0.80, 1.45, "tin_silver")
    return pb


def build_recom_rac15_05sk() -> StepBuilder:
    pb = StepBuilder("psu_recom_rac15_05sk")
    pb.box(-26.25, 26.25, -13.7, 13.7, 0.30, 23.3, "matte_black", bevel=0.80)
    for sx in (-20.0, 20.0):
        pb.box(sx - 1.5, sx + 1.5, -12.0, 12.0, 0.0, 0.35, "charcoal_body")
    pb.box(-21.0, 21.0, -9.2, 9.2, 23.28, 23.40, "charcoal_body", bevel=0.05)
    pb.box(-18.5, 18.5, 4.5, 6.6, 23.36, 23.46, "label_silver")
    pb.box(-18.5, 6.5, 0.0, 2.2, 23.36, 23.46, "label_silver")
    pb.box(-18.5, 12.5, -4.5, -2.8, 23.36, 23.46, "ind_mark")
    pb.cyl_z(-22.5, -10.2, 23.28, 23.46, 1.35, "pin1_dot")
    for px, py in ((-22.86, -10.16), (-22.86, 10.16), (22.86, 5.08), (22.86, -5.08)):
        pb.cyl_z(px, py, -3.2, 0.6, 0.52, "tin_silver")
    return pb


def build_mov_disc_d14_p7p5() -> StepBuilder:
    pb = StepBuilder("mov_disc_d14_p7p5")
    pb.cyl_y(3.75, -2.15, 2.15, 10.2, 7.15, "cobalt_blue", bevel=0.45)
    for lx in (0.0, 7.5):
        pb.cyl_z(lx, 0.0, 1.4, 4.6, 0.95, "cobalt_blue")
        pb.cyl_z(lx, 0.0, -3.2, 4.6, 0.44, "tin_silver")
    return pb


def build_fuse_clip_6x32() -> StepBuilder:
    pb = StepBuilder("fuse_clip_6x32_littelfuse_122")
    z_ax, r_f = 5.4, 3.175
    pb.fuse_clip(r_f, z_ax, (0.0, 7.62), "nickel")
    pb.fuse_clip(r_f, z_ax, (26.59, 34.21), "nickel")
    pb.cyl_x(7.6, 26.6, 0.0, z_ax, r_f - 0.08, "ceramic_white")
    pb.cyl_x(1.1, 7.6, 0.0, z_ax, r_f, "nickel")
    pb.cyl_x(26.6, 33.1, 0.0, z_ax, r_f, "nickel")
    return pb


def build_fuse_clip_5x20() -> StepBuilder:
    pb = StepBuilder("fuse_clip_5x20_keystone_3517")
    z_ax, r_f = 4.6, 2.50
    pb.fuse_clip(r_f, z_ax, (0.0, 6.76), "tin_silver")
    pb.fuse_clip(r_f, z_ax, (16.35, 23.11), "tin_silver")
    pb.tube_x(6.25, 16.86, 0.0, z_ax, r_f - 0.05, r_f - 0.50, "glass_fuse")
    pb.cyl_x(6.1, 17.0, 0.0, z_ax, 0.16, "copper_wire")
    pb.cyl_x(1.55, 6.25, 0.0, z_ax, r_f, "nickel")
    pb.cyl_x(16.86, 21.56, 0.0, z_ax, r_f, "nickel")
    return pb


def build_relay_omron_g2rl() -> StepBuilder:
    pb = StepBuilder("relay_omron_g2rl_1a_e")
    pb.box(-2.60, 10.10, -26.55, 2.45, 0.30, 16.00, "matte_black", bevel=0.35)
    for sx in (-1.6, 9.1):
        for sy in (-25.5, 1.5):
            pb.box(sx - 0.6, sx + 0.6, sy - 0.6, sy + 0.6, 0.0, 0.35, "charcoal_body")
    pb.box(-1.5, 9.0, -24.5, -18.5, 15.96, 16.06, "label_silver")
    pb.box(-1.5, 5.2, -13.5, -5.0, 15.96, 16.06, "ind_mark")
    pb.cyl_z(0.0, 0.0, 15.96, 16.08, 0.75, "pin1_dot")
    for px, py in ((0.0, 0.0), (7.5, 0.0), (0.0, -20.0), (7.5, -20.0), (0.0, -25.0), (7.5, -25.0)):
        pb.box(px - 0.45, px + 0.45, py - 0.22, py + 0.22, -3.2, 0.50, "tin_silver")
    return pb


def build_molex_54132_fpc50() -> StepBuilder:
    pb = StepBuilder("conn_molex_54132_5033_fpc50")
    pb.box(-15.4, 15.4, -3.0, 2.2, 0.05, 2.05, "cream_lcp", bevel=0.10)
    pb.box(-12.7, 12.7, -3.05, -2.2, 0.45, 1.30, "charcoal_body")
    pb.box(-13.8, 13.8, -4.55, -2.65, 0.55, 2.15, "brown_bail", bevel=0.12)
    for sx in (-1.0, 1.0):
        xa, xb = sorted((sx * 13.8, sx * 15.65))
        pb.box(xa, xb, -3.6, 0.2, 0.20, 2.10, "cream_lcp", bevel=0.06)
    for i in range(50):
        x = -12.25 + i * 0.5
        pb.box(x - 0.11, x + 0.11, 1.05, 2.30, 0.0, 0.24, "gold")
    for sx in (-1.0, 1.0):
        x = sx * 14.35
        pb.box(x - 0.85, x + 0.85, -2.25, -0.65, 0.0, 0.35, "nickel")
    return pb


def build_ind_7p3x7p3() -> StepBuilder:
    pb = StepBuilder("ind_power_7p3x7p3_h3p5")
    pb.box(-3.65, 3.65, -3.40, 3.40, 0.05, 3.50, "ind_body", bevel=0.25)
    for sx in (-1.0, 1.0):
        xa, xb = sorted((sx * 3.74, sx * 2.50))
        pb.box(xa, xb, -1.25, 1.25, 0.0, 1.85, "tin_silver", bevel=0.06)
    pb.box(-2.2, 2.2, 1.2, 2.0, 3.48, 3.53, "ind_mark")
    return pb


def build_ind_ifsc_1515() -> StepBuilder:
    pb = StepBuilder("ind_vishay_ifsc_1515ah_4x4")
    pb.box(-2.00, 2.00, -2.00, 2.00, 0.04, 1.80, "ind_body", bevel=0.14)
    for sx in (-1.0, 1.0):
        xa, xb = sorted((sx * 2.06, sx * 1.10))
        pb.box(xa, xb, -1.78, 1.78, 0.0, 0.95, "tin_silver", bevel=0.05)
    pb.box(-1.1, 1.1, 0.55, 1.1, 1.79, 1.83, "ind_mark")
    return pb


def build_vqfn24_4x4() -> StepBuilder:
    pb = StepBuilder("qfn_vqfn24_4x4_p0p5")
    pb.box(-2.0, 2.0, -2.0, 2.0, 0.04, 0.90, "dark_epoxy", bevel=0.06)
    pb.cyl_z(-1.35, 1.35, 0.89, 0.93, 0.25, "pin1_dot")
    for k in range(6):
        off = -1.25 + k * 0.5
        pb.box(-2.04, -1.62, off - 0.125, off + 0.125, 0.0, 0.28, "tin_silver")
        pb.box(1.62, 2.04, off - 0.125, off + 0.125, 0.0, 0.28, "tin_silver")
        pb.box(off - 0.125, off + 0.125, 1.62, 2.04, 0.0, 0.28, "tin_silver")
        pb.box(off - 0.125, off + 0.125, -2.04, -1.62, 0.0, 0.28, "tin_silver")
    pb.box(-1.22, 1.22, -1.22, 1.22, 0.0, 0.05, "tin_silver")
    return pb


def build_alps_ec11e_v_h20() -> StepBuilder:
    pb = StepBuilder("sw_alps_ec11e_v_h20")
    cx, cy = 7.5, -2.5
    pb.box(cx - 6.2, cx + 6.2, cy - 5.9, cy + 5.9, 0.20, 4.70, "alps_slate", bevel=0.18)
    pb.box(cx - 6.45, cx + 6.45, cy - 6.15, cy + 6.15, 4.70, 6.75, "stainless", bevel=0.22)
    for sy_pad in (3.1, -8.1):
        y_edge = cy + (6.0 if sy_pad > cy else -6.0)
        ya, yb = sorted((y_edge, sy_pad + (0.28 if sy_pad > cy else -0.28)))
        pb.box(cx - 1.75, cx + 1.75, ya, yb, 0.0, 5.3, "stainless", bevel=0.05)
        pb.box(cx - 1.15, cx + 1.15, sy_pad - 0.30, sy_pad + 0.30, -3.0, 0.2, "tin_silver")
    pb.cyl_z(cx, cy, 6.75, 11.75, 3.45, "nickel")
    for z_ring in (7.4, 8.15, 8.9, 9.65, 10.4, 11.15):
        pb.cyl_z(cx, cy, z_ring, z_ring + 0.36, 3.68, "tin_silver")
    pb.cyl_z(cx, cy, 11.65, 12.15, 3.18, "nickel")
    pb.d_shaft_z(cx, cy, 12.0, 20.0, 3.00, 1.50, "tin_silver", bevel=0.22)
    for px, py in ((0.0, 0.0), (0.0, -2.5), (0.0, -5.0), (14.5, 0.0), (14.5, -5.0)):
        pb.box(px - 0.45, px + 0.45, py - 0.25, py + 0.25, -3.1, 0.65, "tin_silver")
    return pb


MODELS = [
    ("conn_molex_87832_3420_2x17", build_molex_87832_3420),
    ("conn_keystone_1287_spade250", build_keystone_1287_spade250),
    ("psu_recom_rac15_05sk", build_recom_rac15_05sk),
    ("mov_disc_d14_p7p5", build_mov_disc_d14_p7p5),
    ("fuse_clip_6x32_littelfuse_122", build_fuse_clip_6x32),
    ("fuse_clip_5x20_keystone_3517", build_fuse_clip_5x20),
    ("relay_omron_g2rl_1a_e", build_relay_omron_g2rl),
    ("conn_molex_54132_5033_fpc50", build_molex_54132_fpc50),
    ("ind_power_7p3x7p3_h3p5", build_ind_7p3x7p3),
    ("ind_vishay_ifsc_1515ah_4x4", build_ind_ifsc_1515),
    ("qfn_vqfn24_4x4_p0p5", build_vqfn24_4x4),
    ("sw_alps_ec11e_v_h20", build_alps_ec11e_v_h20),
]


def measure_wrl_mm(wrl_path: pathlib.Path) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    txt = wrl_path.read_text(encoding="utf-8")
    xs, ys, zs = [], [], []
    for block in re.findall(r"point \[\s*(.*?)\s*\]", txt, re.S):
        for line in block.split(","):
            toks = line.strip().split()
            if len(toks) == 3:
                xs.append(float(toks[0]) * 2.54)
                ys.append(float(toks[1]) * 2.54)
                zs.append(float(toks[2]) * 2.54)
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Generating {len(MODELS)} Build123d STEP models in {OUT_DIR}")
    max_err_all = 0.0
    for base, builder_fn in MODELS:
        wrl_path = OUT_DIR / f"{base}.wrl"
        step_path = OUT_DIR / f"{base}.step"
        pb = builder_fn()
        smin, smax, n_solids = pb.export_step_file(step_path)
        wmin, wmax = measure_wrl_mm(wrl_path)
        errs = [abs(smin[i] - wmin[i]) for i in range(3)] + [abs(smax[i] - wmax[i]) for i in range(3)]
        max_err = max(errs)
        max_err_all = max(max_err_all, max_err)
        size_kb = step_path.stat().st_size / 1024.0
        status = "OK" if max_err <= 0.10 else "WARN"
        print(
            f"  [{status}] {step_path.name:36s} solids={n_solids:3d} {size_kb:6.1f} KB  "
            f"X=[{smin[0]:7.3f},{smax[0]:7.3f}] Y=[{smin[1]:7.3f},{smax[1]:7.3f}] Z=[{smin[2]:7.3f},{smax[2]:7.3f}]  "
            f"max_wrl_diff={max_err:.3f} mm"
        )
    print(f"Done. Worst WRL-vs-STEP bbox delta = {max_err_all:.3f} mm")
    return 0 if max_err_all <= 0.10 else 1


if __name__ == "__main__":
    raise SystemExit(main())
