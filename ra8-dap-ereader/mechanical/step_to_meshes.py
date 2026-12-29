"""Convert a KiCad XCAF STEP assembly into material-grouped binary STL meshes.

Uses cadquery-ocp (STEPCAFControl_Reader + BRepMesh_IncrementalMesh) to read
exact XCAF face/shape colors and component names, tessellates each unique
reference shape once, applies assembly instance transforms, and writes one
binary STL per material bucket plus a metadata JSON manifest.
"""

from __future__ import annotations

import argparse
import json
import os
import struct
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.Quantity import Quantity_ColorRGBA
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TCollection import TCollection_AsciiString, TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDF import TDF_Label, TDF_LabelSequence, TDF_Tool
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS
from OCP.XCAFDoc import (
    XCAFDoc_ColorCurv,
    XCAFDoc_ColorGen,
    XCAFDoc_ColorSurf,
    XCAFDoc_DocumentTool,
)


def _get_name(lbl: TDF_Label) -> str:
    n = TDataStd_Name()
    if lbl.FindAttribute(TDataStd_Name.GetID_s(), n):
        return n.Get().ToExtString()
    return ""


def _get_color(color_tool, target, is_lbl: bool = False):
    c = Quantity_ColorRGBA()
    fn = color_tool.GetColor_s if is_lbl else color_tool.GetColor
    for ct in (XCAFDoc_ColorSurf, XCAFDoc_ColorGen, XCAFDoc_ColorCurv):
        if fn(target, ct, c):
            rgb = c.GetRGB()
            return (rgb.Red(), rgb.Green(), rgb.Blue())
    return None


def _classify_color(rgb: tuple[float, float, float]) -> str:
    r, g, b = rgb
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    sat = max(r, g, b) - min(r, g, b)

    # Optically clear pale blue-tinted glass (U321 OPT4001 ALS ~0.48, 0.73, 0.91)
    if b > 0.75 and b > r + 0.15 and g > 0.55:
        return "optical_als_glass"
    # High-CRI Cree silicone dome (D306 ~0.89, 0.96, 1.00)
    if lum > 0.88 and b >= g >= r and b > 0.92:
        return "led_silicone_dome"
    # Gold / brass / Pentaconn / ENIG (~0.71, 0.42, 0.04 or ~0.78, 0.60, 0.18)
    if r > 0.55 and g > 0.32 and b < 0.35 and (r - b) > 0.22:
        return "enig_gold"
    # Warm tan / brown ceramic MLCC bodies (R > G > B, mid luminance, non-metallic)
    if 0.25 < r <= 0.72 and g >= 0.14 and (r - g) >= 0.05 and (r - b) >= 0.12 and lum < 0.65:
        return "ceramic_tan"
    # Copper / warm bronze
    if r > 0.45 and g < 0.30 and b < 0.18 and (r - b) > 0.22:
        return "copper"
    # Dark brown ZIF actuators (~0.07, 0.02, 0.01)
    if 0.04 <= r <= 0.22 and g <= 0.08 and b <= 0.05 and (r - b) >= 0.03:
        return "brown_zif"
    # PCB green / emerald soldermask
    if g > r + 0.03 and g > b + 0.02 and lum < 0.45:
        return "pcb_soldermask"
    # Cream / off-white polymer housings (Omron relays, Hirose FPC, TE FFC, JST XH ~0.81..0.89, 0.75..0.83, 0.60..0.77)
    if lum > 0.68 and r >= g >= b and (r - b) <= 0.25:
        return "cream_polymer"
    # Warm tan / ceramic MLCC bodies (distinctly brown/tan: R > G > B, mid luminance)
    if 0.25 < r <= 0.72 and (r - g) >= 0.04 and (r - b) >= 0.10 and lum < 0.65:
        return "ceramic_tan"
    # Very dark / matte black IC epoxy (~0.01..0.03)
    if lum < 0.035 and sat < 0.04:
        return "ic_black"
    # Dark ferrite / charcoal housings (~0.04..0.18)
    if lum < 0.20 and sat < 0.08:
        return "ferrite_dark"
    # Bright tin / silver leads & endcaps (~0.65..0.85 neutral)
    if lum >= 0.63 and sat < 0.12:
        return "metal_silver"
    # Brushed stainless EMI shield cans / USB-C / microSD / XTAL (~0.40..0.63 neutral)
    if lum >= 0.35 and sat < 0.12:
        return "brushed_stainless"
    if lum >= 0.20 and sat < 0.12:
        return "metal_silver"
    return "dark_polymer"


def _classify_by_refdes(comp_name: str, ref_name: str) -> str:
    rn = ref_name.lower()
    cn = comp_name.upper()
    if rn.endswith("_pcb"):
        return "pcb_soldermask"
    if rn.endswith("_copper"):
        return "pcb_copper_mask"
    if rn.endswith("_pad") or rn.endswith("_via"):
        return "enig_gold"
    if cn.startswith(("U", "D", "Q", "SW")):
        return "ic_black"
    if cn.startswith(("C",)):
        return "ceramic_tan"
    if cn.startswith(("R", "TH", "F")):
        return "dark_polymer"
    if cn.startswith(("L", "FB")):
        return "ferrite_dark"
    if cn.startswith(("J",)):
        return "dark_polymer"
    if cn.startswith(("K",)):
        return "cream_polymer"
    if cn.startswith(("Y",)):
        return "metal_silver"
    return "dark_polymer"


def _trsf_to_matrix(trsf) -> np.ndarray:
    m = np.eye(4, dtype=np.float64)
    for row in range(1, 4):
        for col in range(1, 5):
            m[row - 1, col - 1] = trsf.Value(row, col)
    return m


def _write_binary_stl(path: Path, tris: np.ndarray) -> None:
    """Write (N, 3, 3) float32 triangles to a binary STL file."""
    n = len(tris)
    if n == 0:
        return
    v0 = tris[:, 0, :]
    v1 = tris[:, 1, :]
    v2 = tris[:, 2, :]
    normals = np.cross(v1 - v0, v2 - v0)
    norms = np.linalg.norm(normals, axis=1, keepdims=True)
    norms = np.where(norms > 1e-12, norms, 1.0)
    normals = (normals / norms).astype(np.float32)

    dtype = np.dtype(
        [
            ("normal", np.float32, (3,)),
            ("v1", np.float32, (3,)),
            ("v2", np.float32, (3,)),
            ("v3", np.float32, (3,)),
            ("attr", np.uint16),
        ]
    )
    buf = np.empty(n, dtype=dtype)
    buf["normal"] = normals
    buf["v1"] = v0.astype(np.float32)
    buf["v2"] = v1.astype(np.float32)
    buf["v3"] = v2.astype(np.float32)
    buf["attr"] = 0

    header = f"Binary STL generated by step_to_meshes.py ({n} tris)".encode("ascii")[:80]
    header = header.ljust(80, b"\x00")
    with open(path, "wb") as f:
        f.write(header)
        f.write(struct.pack("<I", n))
        buf.tofile(f)


def convert_step(
    step_path: Path,
    out_dir: Path,
    linear_deflection: float = 0.08,
    angular_deflection: float = 0.5,
) -> dict:
    t0 = time.time()
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.stl"):
        old.unlink()

    doc = TDocStd_Document(TCollection_ExtendedString("MDTV-XCAF"))
    reader = STEPCAFControl_Reader()
    reader.SetColorMode(True)
    reader.SetNameMode(True)
    status = reader.ReadFile(str(step_path))
    if str(status) != "IFSelect_ReturnStatus.IFSelect_RetDone":
        raise RuntimeError(f"Failed to read STEP file {step_path}: {status}")
    reader.Transfer(doc)

    shape_tool = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    color_tool = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())

    free_labels = TDF_LabelSequence()
    shape_tool.GetFreeShapes(free_labels)

    # Cache tessellation per unique referred label entry string
    ref_cache: dict[str, list[tuple[str | None, np.ndarray]]] = {}
    buckets: dict[str, list[np.ndarray]] = defaultdict(list)

    def tessellate_shape_by_color(lbl: TDF_Label) -> list[tuple[str | None, np.ndarray]]:
        # Use label entry tag if possible
        shape = shape_tool.GetShape_s(lbl)
        BRepMesh_IncrementalMesh(shape, linear_deflection, False, angular_deflection, True)
        shape_col = _get_color(color_tool, shape, False) or _get_color(color_tool, lbl, True)
        by_mat: dict[str | None, list[np.ndarray]] = defaultdict(list)

        def _extract_faces(sub_shape, parent_col):
            exp = TopExp_Explorer(sub_shape, TopAbs_FACE)
            while exp.More():
                face = TopoDS.Face_s(exp.Current())
                loc = TopLoc_Location()
                tri = BRep_Tool.Triangulation_s(face, loc)
                if tri is not None and tri.NbTriangles() > 0:
                    f_col = _get_color(color_tool, face, False) or parent_col
                    mat = _classify_color(f_col) if f_col is not None else None

                    nb_nodes = tri.NbNodes()
                    nb_tris = tri.NbTriangles()
                    nodes = np.empty((nb_nodes, 3), dtype=np.float64)
                    trsf_loc = loc.Transformation() if not loc.IsIdentity() else None
                    for ni in range(1, nb_nodes + 1):
                        p = tri.Node(ni)
                        if trsf_loc is not None:
                            p = p.Transformed(trsf_loc)
                        nodes[ni - 1] = (p.X(), p.Y(), p.Z())

                    idx = np.empty((nb_tris, 3), dtype=np.int32)
                    rev = face.Orientation() == TopAbs_REVERSED
                    for ti in range(1, nb_tris + 1):
                        t = tri.Triangle(ti)
                        n1, n2, n3 = t.Get()
                        if rev:
                            idx[ti - 1] = (n1 - 1, n3 - 1, n2 - 1)
                        else:
                            idx[ti - 1] = (n1 - 1, n2 - 1, n3 - 1)
                    by_mat[mat].append(nodes[idx])
                exp.Next()

        # Walk per-solid first so multi-solid XCAF STEP colors (e.g. gold barrel + black body) are preserved!
        sol_exp = TopExp_Explorer(shape, TopAbs_SOLID)
        found_solid = False
        while sol_exp.More():
            found_solid = True
            sol = sol_exp.Current()
            s_col = _get_color(color_tool, sol, False) or shape_col
            _extract_faces(sol, s_col)
            sol_exp.Next()
        if not found_solid:
            _extract_faces(shape, shape_col)

        result = []
        for mat, arrs in by_mat.items():
            result.append((mat, np.concatenate(arrs, axis=0)))
        return result

    def walk_label(lbl: TDF_Label, parent_mat4: np.ndarray, parent_name: str = "") -> None:
        comp_name = _get_name(lbl) or parent_name
        loc = shape_tool.GetLocation_s(lbl)
        if not loc.IsIdentity():
            mat4 = parent_mat4 @ _trsf_to_matrix(loc.Transformation())
        else:
            mat4 = parent_mat4

        if shape_tool.IsReference_s(lbl):
            ref_lbl = TDF_Label()
            if shape_tool.GetReferredShape_s(lbl, ref_lbl):
                walk_label(ref_lbl, mat4, comp_name)
            return

        if shape_tool.IsAssembly_s(lbl):
            comps = TDF_LabelSequence()
            shape_tool.GetComponents_s(lbl, comps)
            for i in range(1, comps.Length() + 1):
                walk_label(comps.Value(i), mat4, comp_name)
            return

        ref_name = _get_name(lbl)
        entry_str = TCollection_AsciiString()
        TDF_Tool.Entry_s(lbl, entry_str)
        cache_key = entry_str.ToCString()
        if cache_key not in ref_cache:
            ref_cache[cache_key] = tessellate_shape_by_color(lbl)

        fallback_mat = _classify_by_refdes(comp_name, ref_name)
        is_pcb_layer = ref_name.lower().endswith(("_pcb", "_copper", "_pad", "_via"))
        rot = mat4[:3, :3].T
        trans = mat4[:3, 3]
        for mat, tris in ref_cache[cache_key]:
            # Force PCB substrate/copper/pad/via layers to dedicated PCB materials
            target_mat = fallback_mat if (is_pcb_layer or mat is None) else mat
            pts = tris.reshape(-1, 3) @ rot + trans
            buckets[target_mat].append(pts.reshape(-1, 3, 3))

    for i in range(1, free_labels.Length() + 1):
        walk_label(free_labels.Value(i), np.eye(4, dtype=np.float64))

    manifest = {"step_path": str(step_path), "meshes": {}, "bbox_min": None, "bbox_max": None}
    g_min = np.array([1e9, 1e9, 1e9])
    g_max = np.array([-1e9, -1e9, -1e9])

    for mat, arrs in sorted(buckets.items()):
        all_tris = np.concatenate(arrs, axis=0)
        flat = all_tris.reshape(-1, 3)
        bmin = flat.min(axis=0)
        bmax = flat.max(axis=0)
        g_min = np.minimum(g_min, bmin)
        g_max = np.maximum(g_max, bmax)
        stl_path = out_dir / f"{mat}.stl"
        _write_binary_stl(stl_path, all_tris)
        manifest["meshes"][mat] = {
            "file": str(stl_path),
            "triangles": int(len(all_tris)),
            "bbox_min": [float(x) for x in bmin],
            "bbox_max": [float(x) for x in bmax],
        }

    manifest["bbox_min"] = [float(x) for x in g_min]
    manifest["bbox_max"] = [float(x) for x in g_max]
    manifest["elapsed_sec"] = round(time.time() - t0, 2)

    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--step", required=True, help="Input STEP file")
    parser.add_argument("--out-dir", required=True, help="Output directory for STLs")
    parser.add_argument("--deflection", type=float, default=0.08, help="Linear deflection mm")
    args = parser.parse_args()

    manifest = convert_step(Path(args.step), Path(args.out_dir), linear_deflection=args.deflection)
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
