"""Verification (GemCAD step_checker geometry + DFM) and PyVista multi-view/cutaway renderer.

Runs real OpenCASCADE B-Rep geometry, interference, connectivity, and DFM checks via
GemCAD's step_checker.check_step_file (process="fdm" for ASA/PETG parts using each part's
true bed-print orientation `print_up`, process="cnc" for the 6061-T6 Al SSR heat spreader
plate) and generates multi-view + quarter-section cutaway PNG renders inside
ra8-espresso-controller/mechanical/renders/.
"""

from __future__ import annotations

import json
import math
import os
import shutil
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("PYVISTA_OFF_SCREEN", "true")
os.environ.setdefault("GEMCAD_CAD_VENV_PYTHON", sys.executable)
os.environ.setdefault("GEMCAD_DATA_DIR", r"C:\Users\sikar\.gemini\antigravity\plugin_data\cad")

_GEMCAD_RUNTIME = Path(r"C:\Users\sikar\.gemini\config\plugins\cad\runtime")
_GEMCAD_PYLIB = _GEMCAD_RUNTIME / "gemcad_runtime.pylib"
for p in (str(_GEMCAD_RUNTIME), str(_GEMCAD_PYLIB)):
    if p not in sys.path:
        sys.path.insert(0, p)

import pyvista as pv
import step_checker
from build123d import Align, Box, Pos, export_stl, import_step

pv.OFF_SCREEN = True

_S45 = round(math.sin(math.radians(45.0)), 6)
_C45 = round(math.cos(math.radians(45.0)), 6)


def _shape_to_pv_mesh(shape, tmp_dir: Path, name: str) -> pv.PolyData:
    stl_path = tmp_dir / f"{name}.stl"
    export_stl(shape, str(stl_path), tolerance=0.03, angular_tolerance=0.08)
    mesh = pv.read(str(stl_path))
    mesh = mesh.compute_normals(
        cell_normals=False,
        point_normals=True,
        split_vertices=True,
        feature_angle=35.0,
        auto_orient_normals=True,
    )
    return mesh


def _configure_lights(plotter: pv.Plotter) -> None:
    plotter.set_background("#f4f6f9", top="#ffffff")
    plotter.enable_anti_aliasing("ssaa")


def render_multiview(
    meshes_with_colors: list[tuple[pv.PolyData, str, float, float]],
    out_png: Path,
    title: str,
) -> None:
    """Render a 2x2 quad-view PNG (Isometric, Front -Y, Right Side +X, True Rear +Y)."""
    pl = pv.Plotter(shape=(2, 2), off_screen=True, window_size=(1600, 1200))
    _configure_lights(pl)

    views = [
        (0, 0, "Isometric View", "iso"),
        (0, 1, "Front View (-Y)", "front"),
        (1, 0, "Side View (+X)", "side"),
        (1, 1, "True Rear View (+Y -> -Y)", "rear"),
    ]
    for r, c, label, mode in views:
        pl.subplot(r, c)
        pl.set_background("#f4f6f9", top="#ffffff")
        for mesh, color, metallic, roughness in meshes_with_colors:
            pl.add_mesh(
                mesh,
                color=color,
                smooth_shading=True,
                specular=0.35,
                specular_power=25.0,
                show_edges=False,
            )
        pl.add_text(label, position="upper_left", font_size=11, color="#1f2937")
        pl.add_axes(line_width=2)
        if mode == "iso":
            pl.camera_position = "iso"
            pl.camera.azimuth = -35
            pl.camera.elevation = 22
        elif mode == "front":
            pl.view_xz()
            pl.camera.azimuth = 0
            pl.camera.elevation = 5
        elif mode == "side":
            pl.view_yz()
            pl.camera.azimuth = 0
            pl.camera.elevation = 5
        elif mode == "rear":
            pl.view_xz()
            pl.camera.azimuth = 180
            pl.camera.elevation = 16
        pl.reset_camera()
        pl.camera.zoom(1.12)

    pl.screenshot(str(out_png))
    pl.close()
    print(f"  Rendered {out_png.name}")


def render_quarter_section(
    front_shape,
    rear_shape,
    rf_cap_shape,
    funnel_shape,
    collar_shape,
    lid_shape,
    out_png: Path,
    tmp_dir: Path,
) -> None:
    """True B-Rep quarter-section cutaway exposing clamshell pocket, RF rabbet, arms & trough."""
    cutter = Box(260.0, 260.0, 260.0, align=(Align.MIN, Align.MAX, Align.CENTER)).moved(
        Pos(0.0, 22.0, 0.0)
    )
    parts = [
        ("sec_front", front_shape - cutter, "#1e293b"),
        ("sec_rear", rear_shape - cutter, "#475569"),
        ("sec_rf", rf_cap_shape - cutter, "#2563eb"),
        ("sec_funnel", funnel_shape - cutter, "#64748b"),
        ("sec_collar", collar_shape - cutter, "#0f766e"),
        ("sec_lid", lid_shape - cutter, "#d97706"),
    ]
    loaded = []
    for tag, shp, col in parts:
        try:
            if shp.volume > 1e-3:
                loaded.append((_shape_to_pv_mesh(shp, tmp_dir, tag), col))
        except Exception:
            pass

    pl = pv.Plotter(shape=(1, 2), off_screen=True, window_size=(1600, 820))
    _configure_lights(pl)

    for idx, (label, az, el) in enumerate(
        [
            ("Quarter-Section Cutaway — Clamshell Pocket & Funnel Mount", -32, 24),
            ("Quarter-Section Cutaway — LCD Retention & Bulkhead Detail", -10, 12),
        ]
    ):
        pl.subplot(0, idx)
        pl.set_background("#f4f6f9", top="#ffffff")
        for mesh, color in loaded:
            pl.add_mesh(mesh, color=color, smooth_shading=True, specular=0.3)
        pl.add_text(label, position="upper_left", font_size=11, color="#111827")
        pl.add_axes(line_width=2)
        pl.camera_position = "iso"
        pl.camera.azimuth = az
        pl.camera.elevation = el
        pl.reset_camera()
        pl.camera.zoom(1.18)

    pl.screenshot(str(out_png))
    pl.close()
    print(f"  Rendered {out_png.name}")


def render_hero_kit(
    front_mesh: pv.PolyData,
    rear_mesh: pv.PolyData,
    rf_cap_mesh: pv.PolyData,
    funnel_mesh: pv.PolyData,
    collar_mesh: pv.PolyData,
    lid_mesh: pv.PolyData,
    hv_mesh: pv.PolyData,
    ssr_mesh: pv.PolyData,
    out_png: Path,
) -> None:
    """Render studio hero image of the complete 3-assembly E24 mechanical kit."""
    pl = pv.Plotter(off_screen=True, window_size=(1600, 1000))
    _configure_lights(pl)

    hv_disp = hv_mesh.copy().translate((-95.0, 165.0, 0.0))
    ssr_disp = ssr_mesh.copy().translate((90.0, 165.0, 0.0))

    pl.add_mesh(front_mesh, color="#1e293b", smooth_shading=True, specular=0.35)
    pl.add_mesh(rear_mesh, color="#475569", smooth_shading=True, specular=0.35)
    pl.add_mesh(rf_cap_mesh, color="#2563eb", smooth_shading=True, specular=0.4)
    pl.add_mesh(funnel_mesh, color="#64748b", smooth_shading=True, specular=0.3)
    pl.add_mesh(collar_mesh, color="#0f766e", smooth_shading=True, specular=0.3)
    pl.add_mesh(lid_mesh, color="#d97706", smooth_shading=True, specular=0.35)
    pl.add_mesh(hv_disp, color="#334155", smooth_shading=True, specular=0.3)
    pl.add_mesh(ssr_disp, color="#d1d5db", smooth_shading=True, specular=0.75, specular_power=45.0)

    pl.add_text(
        "RA8D2 Espresso Controller (Gaggia Classic E24) — Build123d Mechanical Kit (Rev 3 — 5.0\" IPS)\n"
        "Front: 148x92x34 mm Symmetric Clamshell CFAF800480E3-050SN + PC Lens Rabbet + Right EC11/Action/Back + RF Cap (Blue) + Funnel Mount\n"
        "Rear-Left: Hammond 1591DBK (UL 94 V-0) External Cradle | Rear-Right: 6061-T6 Al Omron G3NA-220B Spreader Plate",
        position="upper_left",
        font_size=10,
        color="#111827",
    )
    pl.add_axes(line_width=2)
    pl.camera_position = "iso"
    pl.camera.azimuth = -38
    pl.camera.elevation = 28
    pl.reset_camera()
    pl.camera.zoom(1.18)

    pl.screenshot(str(out_png))
    pl.close()
    print(f"  Rendered {out_png.name}")


def main() -> None:
    mech_dir = Path(__file__).resolve().parent
    exports_dir = mech_dir / "exports"
    renders_dir = mech_dir / "renders"
    renders_dir.mkdir(parents=True, exist_ok=True)

    # Display local +Z points along (0, -sin45, +cos45), local -Z points along (0, +sin45, -cos45)
    disp_front_down_up = [0.0, _S45, -_C45]   # prints front bezel face flat on bed!
    disp_rear_down_up = [0.0, -_S45, _C45]    # prints rear bulkhead face flat on bed!

    # Each standalone part uses its ACTUAL bed print orientation (`print_up`).
    # Assembly 1 compound is audited for geometry (validity, interference=0, connected=1).
    audit_targets = [
        ("assembly1_display_head.step", "fdm", "ASA", None, ["geometry"]),
        ("display_front_bezel.step", "fdm", "ASA", disp_front_down_up, ["geometry", "dfm"]),
        ("display_rear_cover.step", "fdm", "ASA", disp_rear_down_up, ["geometry", "dfm"]),
        ("rear_rf_cap.step", "fdm", "ASA", disp_rear_down_up, ["geometry", "dfm"]),
        ("funnel_mount.step", "fdm", "ASA", [0.0, 0.0, 1.0], ["geometry", "dfm"]),
        ("funnel_collar.step", "fdm", "ASA", [0.0, 0.0, -1.0], ["geometry", "dfm"]),
        ("trough_lid.step", "fdm", "ASA", [0.0, 0.0, 1.0], ["geometry", "dfm"]),
        ("assembly2_hv_bracket.step", "fdm", "ASA", [0.0, 0.0, 1.0], ["geometry", "dfm"]),
        ("assembly3_ssr_spreader.step", "cnc", "6061-T6 Aluminum", None, ["geometry", "dfm"]),
    ]
    audit_results: dict[str, dict] = {}
    all_passed = True
    print("=== Running GemCAD step_checker (geometry + DFM) ===")
    for fname, proc, mat, p_up, checks in audit_targets:
        fpath = str(exports_dir / fname)
        kwargs = dict(
            checks=checks,
            process=proc,
            material=mat,
            sync_wait_s=60.0,
        )
        if p_up is not None:
            kwargs["print_up"] = p_up
        res = step_checker.check_step_file(fpath, **kwargs)
        audit_results[fname] = res
        passed = bool(res.get("passed"))
        if not passed:
            all_passed = False
        status = res.get("status", "unknown")
        geom = res.get("geometry", {}) or res.get("interference", {})
        dfm = res.get("dfm", {})
        print(
            f"  [{proc.upper()}] {fname}: status={status} passed={passed} "
            f"interference_free={res.get('interference_free', geom.get('interference_free'))} "
            f"connected={res.get('mechanically_connected', geom.get('mechanically_connected'))} "
            f"invalid={res.get('invalid_solid_count')} "
            f"dfm_passed={dfm.get('passed') if isinstance(dfm, dict) else 'n/a'}"
        )
        for f in (res.get("findings") or [])[:5]:
            print(f"      Finding: {f.get('severity')} {f.get('check')}: {f.get('message')}")

    passed_count = sum(1 for r in audit_results.values() if r.get("passed"))
    report_payload = {
        "verified_via": "gemcad_check_step (step_checker.check_step_file OpenCASCADE B-Rep + process DFM)",
        "all_passed": all_passed,
        "passed_count": passed_count,
        "total_count": len(audit_results),
        "results": audit_results,
    }
    (exports_dir / "step_audit_report.json").write_text(
        json.dumps(report_payload, indent=2, default=str), encoding="utf-8"
    )
    print(f"Audit report saved to exports/step_audit_report.json ({passed_count}/{len(audit_results)} passed, all_passed={all_passed})")

    print("=== Generating Multi-View & Quarter-Section Renders ===")
    tmp_dir = Path(tempfile.mkdtemp(prefix="mech_render_"))
    try:
        front = import_step(str(exports_dir / "display_front_bezel.step"))
        rear = import_step(str(exports_dir / "display_rear_cover.step"))
        rf_cap = import_step(str(exports_dir / "rear_rf_cap.step"))
        funnel = import_step(str(exports_dir / "funnel_mount.step"))
        collar = import_step(str(exports_dir / "funnel_collar.step"))
        lid = import_step(str(exports_dir / "trough_lid.step"))
        hv = import_step(str(exports_dir / "assembly2_hv_bracket.step"))
        ssr = import_step(str(exports_dir / "assembly3_ssr_spreader.step"))

        m_front = _shape_to_pv_mesh(front, tmp_dir, "front")
        m_rear = _shape_to_pv_mesh(rear, tmp_dir, "rear")
        m_rf = _shape_to_pv_mesh(rf_cap, tmp_dir, "rf_cap")
        m_funnel = _shape_to_pv_mesh(funnel, tmp_dir, "funnel")
        m_collar = _shape_to_pv_mesh(collar, tmp_dir, "collar")
        m_lid = _shape_to_pv_mesh(lid, tmp_dir, "lid")
        m_hv = _shape_to_pv_mesh(hv, tmp_dir, "hv")
        m_ssr = _shape_to_pv_mesh(ssr, tmp_dir, "ssr")

        render_hero_kit(
            m_front,
            m_rear,
            m_rf,
            m_funnel,
            m_collar,
            m_lid,
            m_hv,
            m_ssr,
            renders_dir / "hero_full_mechanical_kit.png",
        )
        render_multiview(
            [
                (m_front, "#1e293b", 0.1, 0.5),
                (m_rear, "#475569", 0.1, 0.5),
                (m_rf, "#2563eb", 0.1, 0.5),
                (m_funnel, "#64748b", 0.1, 0.5),
                (m_collar, "#0f766e", 0.1, 0.5),
                (m_lid, "#d97706", 0.1, 0.5),
            ],
            renders_dir / "assembly1_multiview.png",
            "Assembly 1: 2-Piece Clamshell Display Head & Flat-Print E24 Funnel Mount",
        )
        render_quarter_section(
            front,
            rear,
            rf_cap,
            funnel,
            collar,
            lid,
            renders_dir / "assembly1_quarter_section.png",
            tmp_dir,
        )
        render_multiview(
            [(m_hv, "#1f2937", 0.1, 0.55)],
            renders_dir / "assembly2_hv_bracket_multiview.png",
            "Assembly 2: Hammond 1591DBK (UL 94 V-0) External Cradle",
        )
        render_multiview(
            [(m_ssr, "#cbd5e1", 0.8, 0.25)],
            renders_dir / "assembly3_ssr_spreader_multiview.png",
            "Assembly 3: 6061-T6 Al Omron G3NA-220B Heat Spreader",
        )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    print("All renders complete!")


if __name__ == "__main__":
    main()
