"""Generate exact ISO-10303-21 AP214 B-Rep STEP models for missing DAP ICs.

Pure-Python (zero external dependencies) closed-manifold AP214 generator producing:
  - libs/3dmodels/DAP_Custom.3dshapes/ti_dmq0006a_vqfn_hr6_1p5x1p5.step   (U402: TPS62825DMQR)
  - libs/3dmodels/DAP_Custom.3dshapes/lga_8_8x6p2_p1p27.step             (U108: ZDSD64GLGEAG-R)
  - libs/3dmodels/DAP_Custom.3dshapes/manifest_dap_missing_14.json

Coordinate convention (KiCad 3D standard, offset=(0,0,0), rotate=(0,0,0), scale=(1,1,1)):
  - X_step = +X_fp_local (mm)
  - Y_step = -Y_fp_local (mm)   [KiCad fp +Y down -> 3D +Y up; Pin 1 at (-X, +Y)]
  - Z_step = 0.0 on PCB pad plane, +Z rising away from PCB

Run with Python 3.12:
  C:\\Users\\sikar\\AppData\\Local\\Programs\\Python\\Python312\\python.exe -B scripts/gen_dap_missing_3d.py
"""

from __future__ import annotations

import json
import pathlib
from dataclasses import dataclass

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT_DIR = REPO_ROOT.parent / "libs" / "3dmodels" / "DAP_Custom.3dshapes"


@dataclass(frozen=True)
class ColorBox:
    name: str
    xmin: float
    xmax: float
    ymin: float
    ymax: float
    zmin: float
    zmax: float
    rgb: tuple[float, float, float]


class StepAP214Builder:
    """Emit a valid multi-solid, multi-color ISO-10303-21 AP214 STEP file."""

    def __init__(self, product_name: str) -> None:
        self.product_name = product_name
        self._lines: list[str] = []
        self._next_id = 1

    def _add(self, expr: str) -> int:
        eid = self._next_id
        self._next_id += 1
        self._lines.append(f"#{eid} = {expr};")
        return eid

    @staticmethod
    def _f(v: float) -> str:
        s = f"{v:.6f}".rstrip("0")
        if s == "-0.":
            s = "0."
        return s

    def _point(self, x: float, y: float, z: float) -> int:
        return self._add(f"CARTESIAN_POINT('',({self._f(x)},{self._f(y)},{self._f(z)}))")

    def _direction(self, x: float, y: float, z: float) -> int:
        return self._add(f"DIRECTION('',({self._f(x)},{self._f(y)},{self._f(z)}))")

    def _vector(self, dx: float, dy: float, dz: float, mag: float = 1.0) -> int:
        d = self._direction(dx, dy, dz)
        return self._add(f"VECTOR('',#{d},{self._f(mag)})")

    def _box_solid(self, b: ColorBox) -> tuple[int, int]:
        """Create a closed outward-oriented MANIFOLD_SOLID_BREP box + STYLED_ITEM."""
        xs = (b.xmin, b.xmax)
        ys = (b.ymin, b.ymax)
        zs = (b.zmin, b.zmax)
        # 8 corners indexed by (ix, iy, iz)
        v_ids: dict[tuple[int, int, int], int] = {}
        for ix in (0, 1):
            for iy in (0, 1):
                for iz in (0, 1):
                    pt = self._point(xs[ix], ys[iy], zs[iz])
                    v_ids[(ix, iy, iz)] = self._add(f"VERTEX_POINT('',#{pt})")

        # 12 undirected edges keyed by sorted corner pair (a, b) with canonical direction a -> b
        edge_ids: dict[tuple[tuple[int, int, int], tuple[int, int, int]], int] = {}

        def get_edge(a: tuple[int, int, int], c: tuple[int, int, int]) -> tuple[int, bool]:
            if (a, c) in edge_ids:
                return edge_ids[(a, c)], True
            if (c, a) in edge_ids:
                return edge_ids[(c, a)], False
            dx = xs[c[0]] - xs[a[0]]
            dy = ys[c[1]] - ys[a[1]]
            dz = zs[c[2]] - zs[a[2]]
            length = (dx * dx + dy * dy + dz * dz) ** 0.5
            ux, uy, uz = dx / length, dy / length, dz / length
            pt = self._point(xs[a[0]], ys[a[1]], zs[a[2]])
            vec = self._vector(ux, uy, uz, 1.0)
            line = self._add(f"LINE('',#{pt},#{vec})")
            ec = self._add(f"EDGE_CURVE('',#{v_ids[a]},#{v_ids[c]},#{line},.T.)")
            edge_ids[(a, c)] = ec
            return ec, True

        # 6 faces with strict outward normals (CCW loop when viewed from outside)
        c000, c100, c110, c010 = (0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)
        c001, c101, c111, c011 = (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)
        face_defs = [
            ("Z-", [c000, c010, c110, c100], (0.0, 0.0, -1.0), (1.0, 0.0, 0.0), c000),
            ("Z+", [c001, c101, c111, c011], (0.0, 0.0, 1.0), (1.0, 0.0, 0.0), c001),
            ("Y-", [c000, c100, c101, c001], (0.0, -1.0, 0.0), (1.0, 0.0, 0.0), c000),
            ("Y+", [c010, c011, c111, c110], (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), c010),
            ("X-", [c000, c001, c011, c010], (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), c000),
            ("X+", [c100, c110, c111, c101], (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), c100),
        ]

        # Sanity: each undirected edge used exactly once forward and once reversed
        use_counts: dict[tuple[tuple[int, int, int], tuple[int, int, int]], list[bool]] = {}
        adv_faces: list[int] = []
        for _fname, loop, normal, ref_dir, origin in face_defs:
            oes: list[int] = []
            for k in range(4):
                a = loop[k]
                c = loop[(k + 1) % 4]
                ec, same_dir = get_edge(a, c)
                canon = (a, c) if same_dir else (c, a)
                use_counts.setdefault(canon, []).append(same_dir)
                oes.append(self._add(f"ORIENTED_EDGE('',*,*,#{ec},{'.T.' if same_dir else '.F.'})"))
            eloop = self._add(f"EDGE_LOOP('',({','.join(f'#{o}' for o in oes)}))")
            fob = self._add(f"FACE_OUTER_BOUND('',#{eloop},.T.)")
            opt = self._point(xs[origin[0]], ys[origin[1]], zs[origin[2]])
            nd = self._direction(*normal)
            rd = self._direction(*ref_dir)
            ax2 = self._add(f"AXIS2_PLACEMENT_3D('',#{opt},#{nd},#{rd})")
            plane = self._add(f"PLANE('',#{ax2})")
            adv_faces.append(self._add(f"ADVANCED_FACE('',(#{fob}),#{plane},.T.)"))

        # Assert strict closed manifold: 12 edges, each used exactly once .T. and once .F.
        assert len(use_counts) == 12, f"Expected 12 edges, got {len(use_counts)}"
        for canon, dirs in use_counts.items():
            assert sorted(dirs) == [False, True], f"Non-manifold edge {canon}: {dirs}"

        shell = self._add(f"CLOSED_SHELL('',({','.join(f'#{f}' for f in adv_faces)}))")
        solid = self._add(f"MANIFOLD_SOLID_BREP('{b.name}',#{shell})")

        r, g, bl = b.rgb
        col = self._add(f"COLOUR_RGB('',{self._f(r)},{self._f(g)},{self._f(bl)})")
        fc = self._add(f"FILL_AREA_STYLE_COLOUR('',#{col})")
        fas = self._add(f"FILL_AREA_STYLE('',(#{fc}))")
        sfs = self._add(f"SURFACE_STYLE_FILL_AREA(#{fas})")
        sss = self._add(f"SURFACE_SIDE_STYLE('',(#{sfs}))")
        ssu = self._add(f"SURFACE_STYLE_USAGE(.BOTH.,#{sss})")
        psa = self._add(f"PRESENTATION_STYLE_ASSIGNMENT((#{ssu}))")
        styled = self._add(f"STYLED_ITEM('color',(#{psa}),#{solid})")
        return solid, styled

    def build(self, boxes: list[ColorBox]) -> str:
        app_ctx = self._add("APPLICATION_CONTEXT('core data for automotive mechanical design processes')")
        self._add(f"APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,#{app_ctx})")
        prod_ctx = self._add(f"PRODUCT_CONTEXT('',#{app_ctx},'mechanical')")
        prod = self._add(f"PRODUCT('{self.product_name}','{self.product_name}','',(#{prod_ctx}))")
        pdf = self._add(f"PRODUCT_DEFINITION_FORMATION('','',#{prod})")
        pdc = self._add(f"PRODUCT_DEFINITION_CONTEXT('part definition',#{app_ctx},'design')")
        pd = self._add(f"PRODUCT_DEFINITION('design','',#{pdf},#{pdc})")
        pds = self._add(f"PRODUCT_DEFINITION_SHAPE('','',#{pd})")

        # Geometric context (mm, rad, sterad)
        len_u = self._add("( LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.) )")
        ang_u = self._add("( NAMED_UNIT(*) PLANE_ANGLE_UNIT() SI_UNIT($,.RADIAN.) )")
        sol_u = self._add("( NAMED_UNIT(*) SI_UNIT($,.STERADIAN.) SOLID_ANGLE_UNIT() )")
        unc = self._add(f"UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-07),#{len_u},'distance_accuracy_value','confusion accuracy')")
        gctx = self._add(
            f"( GEOMETRIC_REPRESENTATION_CONTEXT(3) "
            f"GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT((#{unc})) "
            f"GLOBAL_UNIT_ASSIGNED_CONTEXT((#{len_u},#{ang_u},#{sol_u})) "
            f"REPRESENTATION_CONTEXT('Context #1','3D Context with UNIT and UNCERTAINTY') )"
        )

        # World origin
        o_pt = self._point(0.0, 0.0, 0.0)
        z_dir = self._direction(0.0, 0.0, 1.0)
        x_dir = self._direction(1.0, 0.0, 0.0)
        origin = self._add(f"AXIS2_PLACEMENT_3D('',#{o_pt},#{z_dir},#{x_dir})")

        solids: list[int] = []
        styled_items: list[int] = []
        for b in boxes:
            sid, st = self._box_solid(b)
            solids.append(sid)
            styled_items.append(st)

        items_str = ",".join(f"#{s}" for s in solids)
        rep = self._add(f"ADVANCED_BREP_SHAPE_REPRESENTATION('',({items_str},#{origin}),#{gctx})")
        self._add(f"SHAPE_DEFINITION_REPRESENTATION(#{pds},#{rep})")
        self._add(f"MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION('',({','.join(f'#{s}' for s in styled_items)}),#{gctx})")

        header = (
            "ISO-10303-21;\n"
            "HEADER;\n"
            "FILE_DESCRIPTION(('RA8 DAP E-Reader Custom IC Model'),'2;1');\n"
            f"FILE_NAME('{self.product_name}.step','2027-01-02T00:00:00',('Author'),('RA8'),'gen_dap_missing_3d.py','AP214','');\n"
            "FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 1 1 1 1 }'));\n"
            "ENDSEC;\n"
            "DATA;\n"
        )
        return header + "\n".join(self._lines) + "\nENDSEC;\nEND-ISO-10303-21;\n"


EPOXY = (0.14, 0.14, 0.15)
TIN = (0.78, 0.79, 0.81)
GOLD = (0.85, 0.68, 0.25)
MARK = (0.82, 0.82, 0.80)


def make_u402_dmq0006a() -> list[ColorBox]:
    """TI DMQ0006A VQFN-HR-6 (1.5 x 1.5 x 1.0 mm) for U402 TPS62825DMQR.

    Pads in KiCad fp coords (Y_step = -Y_fp):
      1: (-0.65, -0.50) sz (0.70 x 0.35) -> 3D (-0.65, +0.50)
      2: (-0.65,  0.00) sz (0.70 x 0.35) -> 3D (-0.65,  0.00)
      3: (-0.65, +0.50) sz (0.70 x 0.35) -> 3D (-0.65, -0.50)
      4: (+0.45, +0.50) sz (1.10 x 0.30) -> 3D (+0.45, -0.50)
      5: (+0.45,  0.00) sz (1.10 x 0.30) -> 3D (+0.45,  0.00)
      6: (+0.45, -0.50) sz (1.10 x 0.30) -> 3D (+0.45, +0.50)
    Body trimmed inside 1.5x1.5 mm envelope with 0.025 mm seating standoff above exposed pads.
    """
    boxes = [
        ColorBox("body", -0.75, 0.75, -0.75, 0.75, 0.02, 1.00, EPOXY),
        ColorBox("pin1_dot", -0.56, -0.36, 0.36, 0.56, 1.00, 1.02, MARK),
    ]
    # Left pads (1, 2, 3) clipped cleanly to package edge x=-0.75
    for idx, y3d in enumerate((0.50, 0.00, -0.50), start=1):
        boxes.append(ColorBox(f"pad{idx}", -0.75, -0.30, y3d - 0.125, y3d + 0.125, 0.0, 0.05, TIN))
    # Right elongated HR pads (6, 5, 4) clipped cleanly to package edge x=+0.75
    for idx, y3d in ((6, 0.50), (5, 0.00), (4, -0.50)):
        boxes.append(ColorBox(f"pad{idx}", -0.10, 0.75, y3d - 0.125, y3d + 0.125, 0.0, 0.05, TIN))
    return boxes


def make_u108_lga8() -> list[ColorBox]:
    """Zetta ZDSD64GLGEAG-R LGA-8 (8.0 x 6.2 x 0.90 mm) for U108 8GB SD NAND.

    Pads in KiCad unflipped fp coords (Y_step = -Y_fp):
      1..4: x=-3.75, y=-1.905/-0.635/+0.635/+1.905 -> 3D y=+1.905/+0.635/-0.635/-1.905
      5..8: x=+3.75, y=+1.905/+0.635/-0.635/-1.905 -> 3D y=-1.905/-0.635/+0.635/+1.905
    """
    boxes = [
        ColorBox("body", -4.00, 4.00, -3.10, 3.10, 0.02, 0.90, EPOXY),
        ColorBox("pin1_dot", -3.10, -2.50, 1.70, 2.30, 0.90, 0.92, MARK),
    ]
    for idx, y3d in enumerate((1.905, 0.635, -0.635, -1.905), start=1):
        boxes.append(ColorBox(f"pad{idx}", -4.00, -3.15, y3d - 0.30, y3d + 0.30, 0.0, 0.04, GOLD))
    for idx, y3d in ((8, 1.905), (7, 0.635), (6, -0.635), (5, -1.905)):
        boxes.append(ColorBox(f"pad{idx}", 3.15, 4.00, y3d - 0.30, y3d + 0.30, 0.0, 0.04, GOLD))
    return boxes


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    outputs = {
        "ti_dmq0006a_vqfn_hr6_1p5x1p5": make_u402_dmq0006a(),
        "lga_8_8x6p2_p1p27": make_u108_lga8(),
    }
    for stem, boxes in outputs.items():
        content = StepAP214Builder(stem).build(boxes)
        out_path = OUT_DIR / f"{stem}.step"
        out_path.write_text(content, encoding="ascii")
        print(f"WROTE {out_path} ({out_path.stat().st_size} B, {len(boxes)} solids)")

    # Write exact manifest covering all 14 populated ICs flagged by audit #929
    manifest = {
        "Audio:TI_DMQ0006A_VQFN-HR-6_1.5x1.5mm": {
            "refs": ["U402"],
            "model": "${KIPRJMOD}/../libs/3dmodels/DAP_Custom.3dshapes/ti_dmq0006a_vqfn_hr6_1p5x1p5.step",
            "source": "generated (DAP_Custom.3dshapes, AP214 closed-manifold B-Rep)",
        },
        "Package_SO:SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.95x4.9mm_Mask2.71x3.4mm": {
            "refs": ["U429", "U430", "U431", "U432", "U433", "U434", "U435", "U436"],
            "model": "${KICAD10_3DMODEL_DIR}/Package_SO.3dshapes/SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.81mm.step",
            "source": "KiCad 10 stock library (exact 3.9x4.9mm P1.27mm SOIC-8-1EP body, 6.0mm span, 1.55mm H)",
        },
        "Package_DFN_QFN:Texas_RSW0010A_UQFN-10_1.4x1.8mm_P0.4mm": {
            "refs": ["U214", "U215"],
            "model": "${KICAD10_3DMODEL_DIR}/Package_DFN_QFN.3dshapes/UQFN-10_1.4x1.8mm_P0.4mm.step",
            "source": "KiCad 10 stock library (exact 1.4x1.8mm UQFN-10 body, 0.58mm H)",
        },
        "Package_DFN_QFN:UQFN-16_1.8x2.6mm_P0.4mm": {
            "refs": ["U460"],
            "model": "${KIPRJMOD}/../libs/3dmodels/RA8_Custom.3dshapes/qfn_uqfn16_1p8x2p6_p0p4.step",
            "source": "RA8_Custom.3dshapes (existing build123d STEP, 1.84x2.64x0.565mm)",
        },
        "Package_DFN_QFN:Texas_UQFN-10_1.5x2mm_P0.5mm": {
            "refs": ["U216"],
            "model": "${KIPRJMOD}/../libs/3dmodels/RA8_Custom.3dshapes/uqfn_10_1p5x2_p0p5.step",
            "source": "RA8_Custom.3dshapes (existing build123d STEP, 1.54x2.04x0.565mm)",
        },
        "Package_LGA:LGA-8_8x6.2mm_P1.27mm": {
            "refs": ["U108"],
            "model": "${KIPRJMOD}/../libs/3dmodels/DAP_Custom.3dshapes/lga_8_8x6p2_p1p27.step",
            "source": "generated (DAP_Custom.3dshapes, AP214 closed-manifold B-Rep)",
        },
    }
    mpath = OUT_DIR / "manifest_dap_missing_14.json"
    mpath.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"WROTE {mpath} ({sum(len(v['refs']) for v in manifest.values())} refs mapped)")


if __name__ == "__main__":
    main()
