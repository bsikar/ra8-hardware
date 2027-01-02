"""Generate 12 custom multi-material 3D models in headless Blender (bpy/bmesh)
for ra8-espresso-controller HV and UI boards.

Exports KiCad-ready VRML 2.0 (.wrl) files with exact coordinate mapping:
  - X_3d = +X_fp_local (mm)
  - Y_3d = -Y_fp_local (mm)   [KiCad footprints are +Y down; 3D view is +Y up]
  - Z_3d = 0.0 at PCB top pad surface, +Z upward, THT pins down to Z < 0
  - VRML unit = 1/2.54 (KiCad multiplies VRML coordinates by 2.54 mm/unit)

Also stages all 12 models on a studio cyclorama for a Cycles hero showcase PNG.
"""

from __future__ import annotations

import json
import math
import pathlib
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

REPO_ROOT = pathlib.Path(r"C:\Users\sikar\.gemini\antigravity\scratch\ra8-hardware")
OUT_DIR = REPO_ROOT / "libs" / "3dmodels" / "Espresso_Custom.3dshapes"
MANIFEST_PATH = OUT_DIR / "manifest_espresso.json"
OUT_DIR.mkdir(parents=True, exist_ok=True)

MM_TO_WRL = 1.0 / 2.54  # KiCad expects VRML units = 0.1 inch = 2.54 mm

# ---------------------------------------------------------------------------
# Materials dictionary: name -> (diffuse_rgb, metallic, roughness, transparency)
# ---------------------------------------------------------------------------
MAT_SPECS: dict[str, tuple[tuple[float, float, float], float, float, float]] = {
    "matte_black":   ((0.08, 0.085, 0.095), 0.0, 0.55, 0.0),
    "charcoal_body": ((0.14, 0.145, 0.16),  0.0, 0.62, 0.0),
    "dark_epoxy":    ((0.10, 0.105, 0.115), 0.0, 0.42, 0.0),
    "brown_bail":    ((0.28, 0.16, 0.10),   0.0, 0.45, 0.0),
    "cream_lcp":     ((0.90, 0.87, 0.78),   0.0, 0.48, 0.0),
    "ceramic_white": ((0.92, 0.90, 0.86),   0.0, 0.35, 0.0),
    "label_silver":  ((0.76, 0.78, 0.80),   0.2, 0.45, 0.0),
    "cobalt_blue":   ((0.09, 0.28, 0.72),   0.0, 0.30, 0.0),
    "alps_slate":    ((0.18, 0.24, 0.34),   0.0, 0.48, 0.0),
    "tin_silver":    ((0.83, 0.84, 0.86),   0.92, 0.20, 0.0),
    "stainless":     ((0.74, 0.76, 0.79),   0.95, 0.26, 0.0),
    "nickel":        ((0.68, 0.70, 0.73),   0.95, 0.22, 0.0),
    "gold":          ((0.88, 0.70, 0.22),   0.96, 0.18, 0.0),
    "brass":         ((0.82, 0.66, 0.28),   0.94, 0.24, 0.0),
    "copper_wire":   ((0.85, 0.48, 0.24),   0.95, 0.22, 0.0),
    "glass_fuse":    ((0.82, 0.91, 0.96),   0.0, 0.06, 0.58),
    "pin1_dot":      ((0.94, 0.94, 0.92),   0.0, 0.50, 0.0),
    "ind_body":      ((0.20, 0.21, 0.23),   0.0, 0.68, 0.0),
    "ind_mark":      ((0.56, 0.58, 0.60),   0.0, 0.60, 0.0),
}

MAT_CACHE: dict[str, bpy.types.Material] = {}


def get_mat(name: str) -> bpy.types.Material:
    if name in MAT_CACHE:
        return MAT_CACHE[name]
    rgb, metallic, rough, transp = MAT_SPECS[name]
    mat = bpy.data.materials.new(name=f"esp_{name}")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = rough
        if transp > 0.0:
            if "Transmission Weight" in bsdf.inputs:
                bsdf.inputs["Transmission Weight"].default_value = min(0.95, transp + 0.25)
            if "Alpha" in bsdf.inputs:
                bsdf.inputs["Alpha"].default_value = 1.0 - transp * 0.55
            if "IOR" in bsdf.inputs:
                bsdf.inputs["IOR"].default_value = 1.48
    MAT_CACHE[name] = mat
    return mat


# ---------------------------------------------------------------------------
# Geometry builder helper (works in mm in local model frame)
# ---------------------------------------------------------------------------
class PartBuilder:
    def __init__(self, name: str):
        self.name = name
        self.parts: list[tuple[bmesh.types.BMesh, str]] = []

    def _finish(self, bm: bmesh.types.BMesh, mat: str, bevel_mm: float = 0.0, segs: int = 2) -> None:
        if bevel_mm > 0.0 and len(bm.edges) > 0:
            bmesh.ops.bevel(
                bm,
                geom=list(bm.edges),
                offset=bevel_mm,
                segments=segs,
                affect="EDGES",
                clamp_overlap=True,
            )
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        self.parts.append((bm, mat))

    def box(
        self,
        x0: float, x1: float,
        y0: float, y1: float,
        z0: float, z1: float,
        mat: str,
        bevel: float = 0.0,
        segs: int = 2,
    ) -> None:
        dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
        cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
        bm = bmesh.new()
        mat_xform = Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((dx, dy, dz, 1.0))
        bmesh.ops.create_cube(bm, size=1.0, matrix=mat_xform)
        self._finish(bm, mat, bevel_mm=bevel, segs=segs)

    def cyl_z(
        self,
        cx: float, cy: float,
        z0: float, z1: float,
        r: float,
        mat: str,
        segs: int = 24,
        bevel: float = 0.0,
    ) -> None:
        h = z1 - z0
        cz = 0.5 * (z0 + z1)
        bm = bmesh.new()
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=segs,
            radius1=r,
            radius2=r,
            depth=h,
            matrix=Matrix.Translation((cx, cy, cz)),
        )
        self._finish(bm, mat, bevel_mm=bevel, segs=1)

    def cyl_x(
        self,
        x0: float, x1: float,
        cy: float, cz: float,
        r: float,
        mat: str,
        segs: int = 28,
    ) -> None:
        h = x1 - x0
        cx = 0.5 * (x0 + x1)
        bm = bmesh.new()
        rot = Matrix.Rotation(math.pi / 2.0, 4, "Y")
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=segs,
            radius1=r,
            radius2=r,
            depth=h,
            matrix=Matrix.Translation((cx, cy, cz)) @ rot,
        )
        self._finish(bm, mat)

    def cyl_y(
        self,
        cx: float,
        y0: float, y1: float,
        cz: float,
        r: float,
        mat: str,
        segs: int = 32,
        bevel: float = 0.0,
    ) -> None:
        h = y1 - y0
        cy = 0.5 * (y0 + y1)
        bm = bmesh.new()
        rot = Matrix.Rotation(math.pi / 2.0, 4, "X")
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=segs,
            radius1=r,
            radius2=r,
            depth=h,
            matrix=Matrix.Translation((cx, cy, cz)) @ rot,
        )
        self._finish(bm, mat, bevel_mm=bevel, segs=2)

    def tube_x(
        self,
        x0: float, x1: float,
        cy: float, cz: float,
        r_out: float, r_in: float,
        mat: str,
        segs: int = 32,
    ) -> None:
        bm = bmesh.new()
        ring_out0, ring_out1, ring_in0, ring_in1 = [], [], [], []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            ring_out0.append(bm.verts.new((x0, cy + r_out * ca, cz + r_out * sa)))
            ring_out1.append(bm.verts.new((x1, cy + r_out * ca, cz + r_out * sa)))
            ring_in0.append(bm.verts.new((x0, cy + r_in * ca, cz + r_in * sa)))
            ring_in1.append(bm.verts.new((x1, cy + r_in * ca, cz + r_in * sa)))
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((ring_out0[i], ring_out0[j], ring_out1[j], ring_out1[i]))
            bm.faces.new((ring_in1[i], ring_in1[j], ring_in0[j], ring_in0[i]))
            bm.faces.new((ring_out0[j], ring_out0[i], ring_in0[i], ring_in0[j]))
            bm.faces.new((ring_out1[i], ring_out1[j], ring_in1[j], ring_in1[i]))
        self._finish(bm, mat)

    def d_shaft_z(
        self,
        cx: float, cy: float,
        z0: float, z1: float,
        r: float, flat_x: float,
        mat: str,
        segs: int = 32,
    ) -> None:
        bm = bmesh.new()
        bot, top = [], []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            lx = r * math.cos(a)
            ly = r * math.sin(a)
            if lx > flat_x:
                lx = flat_x
            bot.append(bm.verts.new((cx + lx, cy + ly, z0)))
            top.append(bm.verts.new((cx + lx, cy + ly, z1)))
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((bot[i], bot[j], top[j], top[i]))
        bm.faces.new(list(reversed(bot)))
        bm.faces.new(top)
        self._finish(bm, mat, bevel_mm=0.22, segs=1)

    def prism_xz(
        self,
        pts_xz: list[tuple[float, float]],
        y0: float, y1: float,
        mat: str,
    ) -> None:
        bm = bmesh.new()
        v0 = [bm.verts.new((x, y0, z)) for (x, z) in pts_xz]
        v1 = [bm.verts.new((x, y1, z)) for (x, z) in pts_xz]
        n = len(pts_xz)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((v0[i], v0[j], v1[j], v1[i]))
        bm.faces.new(list(reversed(v0)))
        bm.faces.new(v1)
        self._finish(bm, mat)

    def fuse_clip(self, xc: float, r_fuse: float, z_axis: float, leg_xs: tuple[float, float], mat: str) -> None:
        """Spring fuse clip with baseplate, curved side U-ears, and dual THT legs."""
        t = 0.45
        w_y = r_fuse * 2.0 + 1.4
        # Base plate
        x_min, x_max = min(leg_xs) - 1.1, max(leg_xs) + 1.1
        self.box(x_min, x_max, -w_y / 2, w_y / 2, 0.0, t, mat, bevel=0.05, segs=1)
        # Dual THT legs extending to Z = -3.0 mm
        for lx in leg_xs:
            self.box(lx - 0.65, lx + 0.65, -0.35, 0.35, -3.0, 0.4, mat)
        # Side spring ears embracing fuse barrel
        ear_h = z_axis + r_fuse * 0.72
        for sy in (-1.0, 1.0):
            y_in = sy * (r_fuse - 0.12)
            y_out = sy * (r_fuse + 0.55)
            ya, yb = min(y_in, y_out), max(y_in, y_out)
            self.box(x_min + 0.25, x_max - 0.25, ya, yb, t, ear_h, mat, bevel=0.06, segs=1)
            # Flared upper lips
            ly_in = sy * (r_fuse + 0.12)
            ly_out = sy * (r_fuse + 1.05)
            lya, lyb = min(ly_in, ly_out), max(ly_in, ly_out)
            self.box(x_min + 0.45, x_max - 0.45, lya, lyb, ear_h - 0.5, ear_h + 0.9, mat, bevel=0.05, segs=1)

    def export_wrl(self, path: pathlib.Path) -> tuple[int, tuple[float, float, float]]:
        """Write clean VRML 2.0 UTF-8 scaled to KiCad units (mm / 2.54)."""
        lines = [
            "#VRML V2.0 utf8",
            f"# Generated by gen_espresso_3d_blender.py (Blender) — {self.name}",
            "# Units: 1 VRML unit = 2.54 mm (KiCad native)",
            "",
        ]
        # Group by material
        by_mat: dict[str, list[bmesh.types.BMesh]] = {}
        min_v = Vector((1e9, 1e9, 1e9))
        max_v = Vector((-1e9, -1e9, -1e9))
        total_tris = 0

        for bm_orig, mat in self.parts:
            bm = bm_orig.copy()
            bmesh.ops.triangulate(bm, faces=list(bm.faces))
            for v in bm.verts:
                min_v.x, min_v.y, min_v.z = min(min_v.x, v.co.x), min(min_v.y, v.co.y), min(min_v.z, v.co.z)
                max_v.x, max_v.y, max_v.z = max(max_v.x, v.co.x), max(max_v.y, v.co.y), max(max_v.z, v.co.z)
            by_mat.setdefault(mat, []).append(bm)

        for mat, bms in by_mat.items():
            rgb, metallic, rough, transp = MAT_SPECS[mat]
            spec = (0.85, 0.85, 0.88) if metallic > 0.5 else (0.28, 0.28, 0.30)
            shine = max(0.08, min(0.95, 1.0 - rough * 0.85))
            amb = 0.22 if metallic < 0.5 else 0.18
            coords: list[str] = []
            idxs: list[str] = []
            v_off = 0
            for bm in bms:
                bm.verts.index_update()
                for v in bm.verts:
                    coords.append(
                        f"{v.co.x * MM_TO_WRL:.5f} {v.co.y * MM_TO_WRL:.5f} {v.co.z * MM_TO_WRL:.5f}"
                    )
                for f in bm.faces:
                    if len(f.verts) == 3:
                        i0, i1, i2 = f.verts[0].index + v_off, f.verts[1].index + v_off, f.verts[2].index + v_off
                        idxs.append(f"{i0} {i1} {i2} -1")
                        total_tris += 1
                v_off += len(bm.verts)
                bm.free()

            lines.append("Shape {")
            lines.append("  appearance Appearance {")
            lines.append("    material Material {")
            lines.append(f"      diffuseColor {rgb[0]:.3f} {rgb[1]:.3f} {rgb[2]:.3f}")
            lines.append(f"      specularColor {spec[0]:.3f} {spec[1]:.3f} {spec[2]:.3f}")
            lines.append(f"      ambientIntensity {amb:.2f}")
            lines.append(f"      shininess {shine:.3f}")
            if transp > 0.0:
                lines.append(f"      transparency {transp:.2f}")
            lines.append("    }")
            lines.append("  }")
            lines.append("  geometry IndexedFaceSet {")
            lines.append("    solid FALSE")
            lines.append("    creaseAngle 0.55")
            lines.append("    coord Coordinate { point [")
            lines.append("      " + ",\n      ".join(coords))
            lines.append("    ] }")
            lines.append("    coordIndex [")
            lines.append("      " + ",\n      ".join(idxs))
            lines.append("    ]")
            lines.append("  }")
            lines.append("}")
            lines.append("")

        path.write_text("\n".join(lines), encoding="utf-8")
        dims = (max_v.x - min_v.x, max_v.y - min_v.y, max_v.z - min_v.z)
        return total_tris, dims

    def spawn_blender_obj(self, collection: bpy.types.Collection, offset_mm: tuple[float, float, float]) -> bpy.types.Object:
        """Create a single multi-material Blender mesh object (scaled mm -> m) for studio render."""
        root = bpy.data.objects.new(self.name, None)
        root.location = (offset_mm[0] * 0.001, offset_mm[1] * 0.001, offset_mm[2] * 0.001)
        collection.objects.link(root)
        for idx, (bm, mat_name) in enumerate(self.parts):
            me = bpy.data.meshes.new(f"{self.name}_{idx}_{mat_name}")
            bm.to_mesh(me)
            for poly in me.polygons:
                poly.use_smooth = (mat_name in ("cobalt_blue", "glass_fuse", "ceramic_white", "tin_silver", "nickel", "brass", "stainless", "gold"))
            me.materials.append(get_mat(mat_name))
            obj = bpy.data.objects.new(f"{self.name}_{idx}_{mat_name}", me)
            obj.scale = (0.001, 0.001, 0.001)
            obj.parent = root
            collection.objects.link(obj)
        return root

    def free(self) -> None:
        for bm, _ in self.parts:
            bm.free()
        self.parts.clear()


# ---------------------------------------------------------------------------
# 12 Exact Custom Part Builders (KiCad 3D local coords: Y_3d = -Y_fp, Z=0 PCB)
# ---------------------------------------------------------------------------
def build_molex_87832_3420() -> PartBuilder:
    """Molex Milli-Grid 87832-3420 2x17 P2.0mm SMT vertical shrouded header (J209/J5)."""
    pb = PartBuilder("conn_molex_87832_3420_2x17")
    # Shroud housing: 37.6 x 6.3 x 5.7 mm (Z=0.45..6.15), base flange slightly wider
    hx, hy = 18.8, 3.15
    t = 0.80
    pb.box(-hx, hx, -hy, hy, 0.45, 1.35, "matte_black", bevel=0.08, segs=1)
    # 4 shroud walls forming hollow interior cavity
    pb.box(-hx, hx, hy - t, hy, 1.35, 6.15, "matte_black", bevel=0.07, segs=1)       # +Y wall
    pb.box(-hx, hx, -hy, -hy + t, 1.35, 6.15, "matte_black", bevel=0.07, segs=1)     # -Y wall
    # Split -Y wall slightly for center polarization slot! (actually add notch cap)
    pb.box(-1.6, 1.6, -hy - 0.15, -hy + t + 0.15, 1.35, 2.35, "matte_black", bevel=0.04, segs=1)
    pb.box(-hx, -hx + 1.4, -hy, hy, 1.35, 6.15, "matte_black", bevel=0.07, segs=1)   # -X end wall
    pb.box(hx - 1.4, hx, -hy, hy, 1.35, 6.15, "matte_black", bevel=0.07, segs=1)     # +X end wall
    # Polarization key tab on -Y face (center) and pin-1 marker dot near (-16, -2.125)
    pb.cyl_z(-16.0, -2.85, 6.10, 6.24, 0.45, "pin1_dot", segs=12)
    # 34 gold header pins + SMT gull-wing tails (pads at Y_fp=+-2.125 -> Y_3d=-+2.125)
    for col in range(17):
        x = -16.0 + col * 2.0
        for sy in (-1.0, 1.0):
            # Upright gold post inside shroud
            pb.box(x - 0.22, x + 0.22, sy * 1.0 - 0.22, sy * 1.0 + 0.22, 0.50, 5.15, "gold")
            # Horizontal SMT lead foot sitting cleanly on pad (Y=+-1.0..+-3.1)
            ya, yb = sorted((sy * 1.0, sy * 3.1))
            pb.box(x - 0.25, x + 0.25, ya, yb, 0.0, 0.28, "tin_silver")
            # Tiny riser elbow into housing
            ya2, yb2 = sorted((sy * 1.0, sy * 1.5))
            pb.box(x - 0.25, x + 0.25, ya2, yb2, 0.28, 0.72, "tin_silver")
    return pb


def build_keystone_1287_spade250() -> PartBuilder:
    """Keystone 1287 PCB-mount 0.250" (6.35mm) quick-disconnect male spade terminal (J210)."""
    pb = PartBuilder("conn_keystone_1287_spade250")
    # Base flange + dual THT legs at X=+-2.54
    pb.box(-4.1, 4.1, -2.2, 2.2, 0.0, 0.82, "brass", bevel=0.08, segs=1)
    for lx in (-2.54, 2.54):
        pb.box(lx - 0.72, lx + 0.72, -0.42, 0.42, -3.1, 0.2, "tin_silver")
    # Upright 6.35 x 0.81 mm spade blade with tapered tip
    pts = [
        (-3.175, 0.80), (3.175, 0.80), (3.175, 8.2),
        (2.15, 9.5), (-2.15, 9.5), (-3.175, 8.2),
    ]
    pb.prism_xz(pts, -0.405, 0.405, "brass")
    # Subtle tin-plated center crimp band & hole ring accent
    pb.cyl_y(0.0, -0.44, 0.44, 6.2, 0.90, "charcoal_body", segs=16)
    pb.box(-3.25, 3.25, -0.52, 0.52, 0.80, 1.45, "tin_silver")
    return pb


def build_recom_rac15_05sk() -> PartBuilder:
    """RECOM RAC15-05SK 15W AC-DC encapsulated PCB module (PS200)."""
    pb = PartBuilder("psu_recom_rac15_05sk")
    # Potted epoxy module: 52.5 x 27.4 x 23.0 mm (Z=0.3..23.3)
    pb.box(-26.25, 26.25, -13.7, 13.7, 0.30, 23.3, "matte_black", bevel=0.80, segs=3)
    # Recessed lower stand-off ribs
    for sx in (-20.0, 20.0):
        pb.box(sx - 1.5, sx + 1.5, -12.0, 12.0, 0.0, 0.35, "charcoal_body")
    # Crisp laser-etched silver top nameplate + RECOM-style accent stripe
    pb.box(-21.0, 21.0, -9.2, 9.2, 23.28, 23.40, "charcoal_body", bevel=0.05, segs=1)
    pb.box(-18.5, 18.5, 4.5, 6.6, 23.36, 23.46, "label_silver")
    pb.box(-18.5, 6.5, 0.0, 2.2, 23.36, 23.46, "label_silver")
    pb.box(-18.5, 12.5, -4.5, -2.8, 23.36, 23.46, "ind_mark")
    # Pin-1 dot near pad 1 (-22.86, Y_fp=+10.16 -> Y_3d=-10.16)
    pb.cyl_z(-22.5, -10.2, 23.28, 23.46, 1.35, "pin1_dot", segs=16)
    # 4 THT pins (diameter 1.0 mm, Z=-3.2..0.6)
    for px, py in ((-22.86, -10.16), (-22.86, 10.16), (22.86, 5.08), (22.86, -5.08)):
        pb.cyl_z(px, py, -3.2, 0.6, 0.52, "tin_silver", segs=16)
    return pb


def build_mov_disc_d14_p7p5() -> PartBuilder:
    """Littelfuse V150LA20AP D14mm radial disc MOV, P7.5mm (RV200..RV202)."""
    pb = PartBuilder("mov_disc_d14_p7p5")
    # Disc centered at X=3.75, Y=0, Z=10.2 (vertical in X-Z plane)
    pb.cyl_y(3.75, -2.15, 2.15, 10.2, 7.15, "cobalt_blue", segs=48, bevel=0.45)
    # Two radial epoxy lead-shoulders + tinned leads into pads (0,0) and (7.5,0)
    for lx in (0.0, 7.5):
        pb.cyl_z(lx, 0.0, 1.4, 4.6, 0.95, "cobalt_blue", segs=14)
        pb.cyl_z(lx, 0.0, -3.2, 4.6, 0.44, "tin_silver", segs=14)
    return pb


def build_fuse_clip_6x32() -> PartBuilder:
    """Littelfuse 122 6.3x32mm PCB fuse clips + seated ceramic 3AB HRC fuse (F200)."""
    pb = PartBuilder("fuse_clip_6x32_littelfuse_122")
    z_ax = 5.4
    r_f = 3.175
    pb.fuse_clip(3.81, r_f, z_ax, (0.0, 7.62), "nickel")
    pb.fuse_clip(30.40, r_f, z_ax, (26.59, 34.21), "nickel")
    # Ceramic fuse body (white/cream) X=7.6..26.6 + nickel end caps X=1.1..7.6 & 26.6..33.1
    pb.cyl_x(7.6, 26.6, 0.0, z_ax, r_f - 0.08, "ceramic_white", segs=32)
    pb.cyl_x(1.1, 7.6, 0.0, z_ax, r_f, "nickel", segs=32)
    pb.cyl_x(26.6, 33.1, 0.0, z_ax, r_f, "nickel", segs=32)
    return pb


def build_fuse_clip_5x20() -> PartBuilder:
    """Keystone 3517 5x20mm PCB fuse clips + seated glass cartridge fuse (F201)."""
    pb = PartBuilder("fuse_clip_5x20_keystone_3517")
    z_ax = 4.6
    r_f = 2.50
    pb.fuse_clip(3.38, r_f, z_ax, (0.0, 6.76), "tin_silver")
    pb.fuse_clip(19.73, r_f, z_ax, (16.35, 23.11), "tin_silver")
    # Hollow translucent glass tube + inner copper filament + nickel end caps
    pb.tube_x(6.25, 16.86, 0.0, z_ax, r_f - 0.05, r_f - 0.50, "glass_fuse", segs=28)
    pb.cyl_x(6.1, 17.0, 0.0, z_ax, 0.16, "copper_wire", segs=12)
    pb.cyl_x(1.55, 6.25, 0.0, z_ax, r_f, "nickel", segs=28)
    pb.cyl_x(16.86, 21.56, 0.0, z_ax, r_f, "nickel", segs=28)
    return pb


def build_relay_omron_g2rl() -> PartBuilder:
    """Omron G2RL-1A-E DC5 SPST-NO power relay (K200)."""
    pb = PartBuilder("relay_omron_g2rl_1a_e")
    # Pads in 3D (Y_3d = -Y_fp): A1(0,0), A2(7.5,0), 13(0,-20),(7.5,-20), 14(0,-25),(7.5,-25)
    pb.box(-2.60, 10.10, -26.55, 2.45, 0.30, 16.00, "matte_black", bevel=0.35, segs=2)
    # Molded standoffs under corners
    for sx in (-1.6, 9.1):
        for sy in (-25.5, 1.5):
            pb.box(sx - 0.6, sx + 0.6, sy - 0.6, sy + 0.6, 0.0, 0.35, "charcoal_body")
    # Top marking strip + recessed seam bar
    pb.box(-1.5, 9.0, -24.5, -18.5, 15.96, 16.06, "label_silver")
    pb.box(-1.5, 5.2, -13.5, -5.0, 15.96, 16.06, "ind_mark")
    pb.cyl_z(0.0, 0.0, 15.96, 16.08, 0.75, "pin1_dot", segs=12)
    # 6 rectangular THT pins extending to Z = -3.2 mm
    for px, py in ((0.0, 0.0), (7.5, 0.0), (0.0, -20.0), (7.5, -20.0), (0.0, -25.0), (7.5, -25.0)):
        pb.box(px - 0.45, px + 0.45, py - 0.22, py + 0.22, -3.2, 0.50, "tin_silver")
    return pb


def build_molex_54132_fpc50() -> PartBuilder:
    """Molex 54132-5033 50-pin P0.5mm horizontal ZIF FPC connector (J1)."""
    pb = PartBuilder("conn_molex_54132_5033_fpc50")
    # Main cream LCP housing (X=-15.4..15.4, Y_3d=-3.0..2.2, Z=0.05..2.05)
    pb.box(-15.4, 15.4, -3.0, 2.2, 0.05, 2.05, "cream_lcp", bevel=0.10, segs=2)
    # Darker front FPC entry slot recess
    pb.box(-12.7, 12.7, -3.05, -2.2, 0.45, 1.30, "charcoal_body")
    # Flip-lock actuator bar along front (-Y_3d) edge
    pb.box(-13.8, 13.8, -4.55, -2.65, 0.55, 2.15, "brown_bail", bevel=0.12, segs=2)
    # Hinge side ears
    for sx in (-1.0, 1.0):
        xa, xb = sorted((sx * 13.8, sx * 15.65))
        pb.box(xa, xb, -3.6, 0.2, 0.20, 2.10, "cream_lcp", bevel=0.06, segs=1)
    # 50 gold contact leads along rear (+Y_3d = +1.65)
    for i in range(50):
        x = -12.25 + i * 0.5
        pb.box(x - 0.11, x + 0.11, 1.05, 2.30, 0.0, 0.24, "gold")
    # 2 side solder anchor tabs (MP at X=+-14.35, Y_3d=-1.45)
    for sx in (-1.0, 1.0):
        x = sx * 14.35
        pb.box(x - 0.85, x + 0.85, -2.25, -0.65, 0.0, 0.35, "nickel")
    return pb


def build_ind_7p3x7p3() -> PartBuilder:
    """7.3x6.8x3.5 mm shielded molded power inductor (L1)."""
    pb = PartBuilder("ind_power_7p3x7p3_h3p5")
    pb.box(-3.65, 3.65, -3.40, 3.40, 0.05, 3.50, "ind_body", bevel=0.25, segs=2)
    # Wrap-under brushed tin terminals on +-X faces matching pads at +-3.20
    for sx in (-1.0, 1.0):
        xa, xb = sorted((sx * 3.74, sx * 2.50))
        pb.box(xa, xb, -1.25, 1.25, 0.0, 1.85, "tin_silver", bevel=0.06, segs=1)
    # Subtle laser top mark stripe
    pb.box(-2.2, 2.2, 1.2, 2.0, 3.48, 3.53, "ind_mark")
    return pb


def build_ind_ifsc_1515() -> PartBuilder:
    """Vishay IFSC-1515AH 4.0x4.0x1.8 mm shielded inductor (L3, L4)."""
    pb = PartBuilder("ind_vishay_ifsc_1515ah_4x4")
    pb.box(-2.00, 2.00, -2.00, 2.00, 0.04, 1.80, "ind_body", bevel=0.14, segs=2)
    # Full-width side wrap-under pads matching 1.15x3.6 mm land pattern
    for sx in (-1.0, 1.0):
        xa, xb = sorted((sx * 2.06, sx * 1.10))
        pb.box(xa, xb, -1.78, 1.78, 0.0, 0.95, "tin_silver", bevel=0.05, segs=1)
    pb.box(-1.1, 1.1, 0.55, 1.1, 1.79, 1.83, "ind_mark")
    return pb


def build_vqfn24_4x4() -> PartBuilder:
    """TI RGE0024 VQFN-24 4.0x4.0x0.9 mm IC package (U10)."""
    pb = PartBuilder("qfn_vqfn24_4x4_p0p5")
    pb.box(-2.0, 2.0, -2.0, 2.0, 0.04, 0.90, "dark_epoxy", bevel=0.06, segs=2)
    # Pin-1 dot top-left corner (-X, +Y_3d)
    pb.cyl_z(-1.35, 1.35, 0.89, 0.93, 0.25, "pin1_dot", segs=14)
    # 24 perimeter leads (6 per side, P0.5mm)
    for k in range(6):
        off = -1.25 + k * 0.5
        # Left & right edges
        pb.box(-2.04, -1.62, off - 0.125, off + 0.125, 0.0, 0.28, "tin_silver")
        pb.box(1.62, 2.04, off - 0.125, off + 0.125, 0.0, 0.28, "tin_silver")
        # Top & bottom edges
        pb.box(off - 0.125, off + 0.125, 1.62, 2.04, 0.0, 0.28, "tin_silver")
        pb.box(off - 0.125, off + 0.125, -2.04, -1.62, 0.0, 0.28, "tin_silver")
    # Exposed thermal pad underside
    pb.box(-1.22, 1.22, -1.22, 1.22, 0.0, 0.05, "tin_silver")
    return pb


def build_alps_ec11e_v_h20() -> PartBuilder:
    """Alps EC11E vertical rotary encoder with push switch, H=20mm D-shaft (SW1)."""
    pb = PartBuilder("sw_alps_ec11e_v_h20")
    cx, cy = 7.5, -2.5  # Center of body in KiCad 3D (Y_3d = -Y_fp)
    # Lower insulated slate housing (12.4 x 13.8 x 4.5 mm)
    pb.box(cx - 6.2, cx + 6.2, cy - 5.9, cy + 5.9, 0.20, 4.70, "alps_slate", bevel=0.18, segs=2)
    # Upper brushed stainless-steel shell cover
    pb.box(cx - 6.45, cx + 6.45, cy - 6.15, cy + 6.15, 4.70, 6.75, "stainless", bevel=0.22, segs=2)
    # Side mounting bracket ears down to MP pads at (7.5, +3.1) and (7.5, -8.1)
    for sy_pad in (3.1, -8.1):
        y_edge = cy + (6.0 if sy_pad > cy else -6.0)
        ya, yb = sorted((y_edge, sy_pad + (0.28 if sy_pad > cy else -0.28)))
        pb.box(cx - 1.75, cx + 1.75, ya, yb, 0.0, 5.3, "stainless", bevel=0.05, segs=1)
        # Mounting prong extending into PCB
        pb.box(cx - 1.15, cx + 1.15, sy_pad - 0.30, sy_pad + 0.30, -3.0, 0.2, "tin_silver")
    # Threaded M7x0.75 bushing collar (Z=6.75..11.75) with crisp thread rings
    pb.cyl_z(cx, cy, 6.75, 11.75, 3.45, "nickel", segs=32)
    for z_ring in (7.4, 8.15, 8.9, 9.65, 10.4, 11.15):
        pb.cyl_z(cx, cy, z_ring, z_ring + 0.36, 3.68, "tin_silver", segs=32)
    # Top retaining collar bevel
    pb.cyl_z(cx, cy, 11.65, 12.15, 3.18, "nickel", segs=32)
    # Vertical 6.0mm D-cut aluminum shaft (Z=12.0..20.0, flat cut at +X = 1.5 mm)
    pb.d_shaft_z(cx, cy, 12.0, 20.0, 3.00, 1.50, "tin_silver", segs=32)
    # 5 electrical THT pins (A, C, B on X=0; S2, S1 on X=14.5)
    for px, py in ((0.0, 0.0), (0.0, -2.5), (0.0, -5.0), (14.5, 0.0), (14.5, -5.0)):
        pb.box(px - 0.45, px + 0.45, py - 0.25, py + 0.25, -3.1, 0.65, "tin_silver")
    return pb


MODELS = [
    ("conn_molex_87832_3420_2x17.wrl", build_molex_87832_3420, (0, 0, 0)),
    ("conn_keystone_1287_spade250.wrl", build_keystone_1287_spade250, (0, 0, 0)),
    ("psu_recom_rac15_05sk.wrl", build_recom_rac15_05sk, (0, 0, 0)),
    ("mov_disc_d14_p7p5.wrl", build_mov_disc_d14_p7p5, (-3.75, 0, 0)),
    ("fuse_clip_6x32_littelfuse_122.wrl", build_fuse_clip_6x32, (-17.1, 0, 0)),
    ("fuse_clip_5x20_keystone_3517.wrl", build_fuse_clip_5x20, (-11.55, 0, 0)),
    ("relay_omron_g2rl_1a_e.wrl", build_relay_omron_g2rl, (-3.75, 12.05, 0)),
    ("conn_molex_54132_5033_fpc50.wrl", build_molex_54132_fpc50, (0, 0, 0)),
    ("ind_power_7p3x7p3_h3p5.wrl", build_ind_7p3x7p3, (0, 0, 0)),
    ("ind_vishay_ifsc_1515ah_4x4.wrl", build_ind_ifsc_1515, (0, 0, 0)),
    ("qfn_vqfn24_4x4_p0p5.wrl", build_vqfn24_4x4, (0, 0, 0)),
    ("sw_alps_ec11e_v_h20.wrl", build_alps_ec11e_v_h20, (-7.5, 2.5, 0)),
]

MANIFEST = {
    "Connector_Molex_Milligrid:Molex_8783234xx_2x17_P2.0mm_Header_Vertical_Polarized": "conn_molex_87832_3420_2x17.wrl",
    "Espresso_HV:Keystone_1287_Spade_250": "conn_keystone_1287_spade250.wrl",
    "Espresso_HV:RECOM_RAC15-05SK": "psu_recom_rac15_05sk.wrl",
    "Espresso_HV:RV_Disc_D14mm_W4.5mm_P7.5mm": "mov_disc_d14_p7p5.wrl",
    "Fuse:Fuseholder_Clip-6.3x32mm_Littelfuse_122_Inline_P34.21x7.62mm_D2.54mm_Horizontal": "fuse_clip_6x32_littelfuse_122.wrl",
    "Fuse:Fuseholder_Clip-5x20mm_Keystone_3517_Inline_P23.11x6.76mm_D1.70mm_Horizontal": "fuse_clip_5x20_keystone_3517.wrl",
    "Relay_THT:Relay_SPST_Omron_G2RL-1A-E": "relay_omron_g2rl_1a_e.wrl",
    "Connector_FFC-FPC:Molex_54132-5033_1x50-1MP_P0.5mm_Horizontal": "conn_molex_54132_5033_fpc50.wrl",
    "Inductor_SMD:L_7.3x7.3_H3.5": "ind_power_7p3x7p3_h3p5.wrl",
    "Inductor_SMD:L_Vishay_IFSC-1515AH_4x4x1.8mm": "ind_vishay_ifsc_1515ah_4x4.wrl",
    "Package_DFN_QFN:VQFN-24-1EP_4x4mm_P0.5mm_EP2.45x2.45mm": "qfn_vqfn24_4x4_p0p5.wrl",
    "Rotary_Encoder:RotaryEncoder_Alps_EC11E-Switch_Vertical_H20mm": "sw_alps_ec11e_v_h20.wrl",
}

# Showcase grid slots (mm) for studio render (cleanly spaced, raised so THT pins rest above floor)
SLOTS = [
    (-35,  22, 3.2),  # Molex 2x17
    (  5,  22, 3.2),  # Keystone 1287
    ( 35,  24, 3.2),  # RECOM RAC15-05SK
    (-35,  -4, 3.2),  # MOV D14
    (  2,  -4, 3.2),  # 6x32 HRC Fuse
    ( 42,  -4, 3.2),  # 5x20 Glass Fuse
    (-35, -30, 3.2),  # Omron G2RL
    (  4, -30, 3.2),  # Molex FPC50
    ( 34, -26, 3.2),  # L1 7.3x7.3
    ( 48, -26, 3.2),  # L3/L4 4x4
    ( 34, -38, 3.2),  # U10 VQFN24
    ( 52, -38, 3.2),  # SW1 EC11E
]


def main() -> None:
    # Clear default objects
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    col = bpy.data.collections.new("EspressoCustomModels")
    bpy.context.scene.collection.children.link(col)

    print("=== Generating 12 Custom Espresso Blender 3D Models ===")
    for (fname, builder_fn, ctr_off), slot in zip(MODELS, SLOTS):
        pb = builder_fn()
        out_path = OUT_DIR / fname
        tris, dims = pb.export_wrl(out_path)
        size_kb = out_path.stat().st_size / 1024.0
        print(f"  OK {fname:38s} tris={tris:4d}  dims=({dims[0]:5.2f}x{dims[1]:5.2f}x{dims[2]:5.2f} mm)  {size_kb:6.1f} KB")
        # Place centered at showcase slot
        pos = (slot[0] + ctr_off[0], slot[1] + ctr_off[1], slot[2] + ctr_off[2])
        pb.spawn_blender_obj(col, pos)
        pb.free()

    MANIFEST_PATH.write_text(json.dumps(MANIFEST, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote manifest: {MANIFEST_PATH} ({len(MANIFEST)} entries)")

    # Build studio cyclorama & lighting (Blender helper preloads available in blender_studio_render)
    scene = bpy.context.scene
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1000
    scene.cycles.samples = 48
    if hasattr(scene.render, "use_persistent_data"):
        scene.render.use_persistent_data = True

    # Clean matte mid-gray studio floor at z=0.0 so metallic & cream parts pop
    bpy.ops.mesh.primitive_plane_add(size=1.2, location=(0.01, -0.005, 0.0))
    floor = bpy.context.active_object
    floor.name = "StudioFloor"
    fmat = bpy.data.materials.new("StudioFloorMat")
    fmat.use_nodes = True
    fbsdf = fmat.node_tree.nodes.get("Principled BSDF")
    if fbsdf:
        fbsdf.inputs["Base Color"].default_value = (0.36, 0.39, 0.43, 1.0)
        fbsdf.inputs["Roughness"].default_value = 0.78
    floor.data.materials.append(fmat)

    # World subtle neutral gray studio ambient
    world = scene.world or bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.42, 0.45, 0.50, 1.0)
        bg.inputs["Strength"].default_value = 0.35

    # Balanced softbox area lights (proper inverse-square energy for 14-20cm distance)
    def add_area(name: str, loc, rot_target, energy: float, size: float, color=(1, 1, 1)):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = color
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        scene.collection.objects.link(lobj)
        lobj.location = loc
        direction = Vector(rot_target) - Vector(loc)
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    target = (0.008, -0.006, 0.010)
    add_area("KeyLight", (0.14, -0.14, 0.22), target, energy=1.15, size=0.18, color=(1.0, 0.97, 0.93))
    add_area("FillLight", (-0.18, -0.06, 0.16), target, energy=0.55, size=0.22, color=(0.88, 0.93, 1.0))
    add_area("RimLight", (0.02, 0.18, 0.16), target, energy=0.75, size=0.20, color=(1.0, 1.0, 1.0))

    # Hero isometric camera framing all 12 parts cleanly
    cdata = bpy.data.cameras.new("ShowcaseCam")
    cdata.lens = 52.0
    cobj = bpy.data.objects.new("ShowcaseCam", cdata)
    scene.collection.objects.link(cobj)
    cam_loc = Vector((0.010, -0.185, 0.145))
    cobj.location = cam_loc
    cobj.rotation_euler = (Vector(target) - cam_loc).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cobj


main()
