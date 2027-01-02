"""Blender 4.5.9 LTS Cycles + OpenImageDenoise studio renderer for the RA8P1 PCB."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import bpy
import mathutils

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import studio_common as sc  # noqa: E402


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--meshes-dir", required=True, help="Directory with colored STL buckets + manifest.json")
    parser.add_argument("--pcb-tex-dir", default="", help="Optional directory containing baked pcb_{top,bottom}_{albedo,metal,rough,bump}.png")
    parser.add_argument("--out-hero", required=True, help="Output PNG for top-3/4 hero render")
    parser.add_argument("--out-bottom", required=True, help="Output PNG for bottom-3/4 render")
    parser.add_argument("--out-macro-audio", default="", help="Optional output PNG for Quiet SE Audio Bay macro")
    parser.add_argument("--out-macro-rf-mcu", default="", help="Optional output PNG for MCU/SDRAM/RF/Camera/microSD macro")
    parser.add_argument("--out-blend", default="", help="Optional output .blend file path")
    parser.add_argument("--res-x", type=int, default=1600)
    parser.add_argument("--res-y", type=int, default=1200)
    parser.add_argument("--samples", type=int, default=64)
    return parser.parse_args(argv)


def main() -> None:
    args = parse_args()
    meshes_dir = Path(args.meshes_dir)
    manifest = json.loads((meshes_dir / "manifest.json").read_text(encoding="utf-8"))

    sc.clear_scene()
    scene = bpy.context.scene
    sc.configure_cycles(scene, res_x=args.res_x, res_y=args.res_y, samples=args.samples)

    # Create a parent Empty for the entire PCB assembly so we can tilt/flip cleanly
    pcb_root = bpy.data.objects.new("PCB_Assembly", None)
    bpy.context.collection.objects.link(pcb_root)

    pcb_tex_dir = Path(args.pcb_tex_dir) if args.pcb_tex_dir else None

    imported_objs: list[bpy.types.Object] = []
    for mat_key, info in manifest["meshes"].items():
        stl_path = Path(info["file"])
        if not stl_path.exists():
            continue
        mat = sc.make_pbr_material(f"Mat_{mat_key}", mat_key)
        obj = sc.import_stl_object(stl_path, name=f"PCB_{mat_key}", scale_factor=0.001, material=mat, smooth_angle_deg=32.0)
        if mat_key == "pcb_soldermask" and pcb_tex_dir is not None and pcb_tex_dir.exists():
            sc.apply_pcb_textures_to_substrate(obj, pcb_tex_dir)
        obj.parent = pcb_root
        imported_objs.append(obj)

    # Center PCB in X,Y at origin and rest bottom Z near 0
    bmin, bmax = sc.compute_objects_bbox(imported_objs)
    center = (bmin + bmax) * 0.5
    for obj in imported_objs:
        obj.location = (-center.x, -center.y, -center.z)
    bpy.context.view_layer.update()

    # Elevate slightly on subtle studio acrylic standoffs / float shadow above cyclorama
    # Board size is ~0.112 x 0.154 m. Put board at comfortable hero angle or flat on studio floor.
    # Let's place it slightly elevated (14 mm above floor) or resting at a sleek 12-deg display tilt,
    # actually flat + subtle 8mm float looks super clean and prevents floor intersection for bottom components!
    bmin_c, bmax_c = sc.compute_objects_bbox(imported_objs)
    half_h = (bmax_c.z - bmin_c.z) * 0.5
    board_elev = half_h + 0.006
    pcb_root.location = (0.0, 0.0, board_elev)
    bpy.context.view_layer.update()

    # Cyclorama studio floor at z = 0
    sc.build_cyclorama_floor(center_xy=(0.0, 0.0), floor_z=0.0, size=0.95)
    target = mathutils.Vector((0.0, 0.0, board_elev))
    sc.setup_studio_lighting(target=target, scale=0.42)

    # Hero Top 3/4 camera: angled view showing portrait PCB clearly with warm key highlights
    # Board is 0.112 (X) x 0.154 (Y). Rotating slightly in Z or placing camera front-left-above:
    cam_hero = sc.create_camera_looking_at(
        "Cam_PCB_Hero",
        location=(0.155, -0.240, board_elev + 0.225),
        target=target,
        lens_mm=58.0,
        dof_fstop=None,
    )
    scene.camera = cam_hero
    out_hero = Path(args.out_hero)
    out_hero.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(out_hero)
    bpy.ops.render.render(write_still=True)

    # Optional Macro 1: Quiet SE Audio Bay (J402 4.4mm, J401 3.5mm, K400..K403, BUF634A, ES9039Q2M, XU316, U405)
    if args.out_macro_audio:
        aim_audio = mathutils.Vector((0.028, -0.036, board_elev + 0.002))
        cam_audio = sc.create_camera_looking_at(
            "Cam_Macro_Audio_Bay",
            location=(0.095, -0.155, board_elev + 0.088),
            target=aim_audio,
            lens_mm=70.0,
            dof_fstop=None,
        )
        scene.camera = cam_audio
        out_ma = Path(args.out_macro_audio)
        out_ma.parent.mkdir(parents=True, exist_ok=True)
        scene.render.filepath = str(out_ma)
        bpy.ops.render.render(write_still=True)

    # Optional Macro 2: MCU/SDRAM/RF/Camera/microSD (U1, U100, J100, U309, J300..J302, J304, D306)
    if args.out_macro_rf_mcu:
        aim_rf = mathutils.Vector((-0.008, 0.038, board_elev + 0.002))
        cam_rf = sc.create_camera_looking_at(
            "Cam_Macro_RF_MCU_Camera",
            location=(-0.092, -0.072, board_elev + 0.098),
            target=aim_rf,
            lens_mm=68.0,
            dof_fstop=None,
        )
        scene.camera = cam_rf
        out_mr = Path(args.out_macro_rf_mcu)
        out_mr.parent.mkdir(parents=True, exist_ok=True)
        scene.render.filepath = str(out_mr)
        bpy.ops.render.render(write_still=True)

    # Bottom 3/4 view: flip PCB 180 deg around Y (so bottom side faces +Z toward studio lights & camera!)
    pcb_root.rotation_euler = (0.0, 3.141592653589793, 0.0)
    bpy.context.view_layer.update()
    bmin_f, bmax_f = sc.compute_objects_bbox(imported_objs)
    # Re-seat cleanly above floor z=0
    shift_z = -bmin_f.z + 0.006
    pcb_root.location.z += shift_z
    bpy.context.view_layer.update()
    bmin_f2, bmax_f2 = sc.compute_objects_bbox(imported_objs)
    target_bot = (bmin_f2 + bmax_f2) * 0.5

    cam_bot = sc.create_camera_looking_at(
        "Cam_PCB_Bottom",
        location=(0.155, -0.240, target_bot.z + 0.225),
        target=target_bot,
        lens_mm=58.0,
        dof_fstop=None,
    )
    scene.camera = cam_bot
    out_bottom = Path(args.out_bottom)
    out_bottom.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(out_bottom)
    bpy.ops.render.render(write_still=True)

    if args.out_blend:
        # Reset cleanly to Hero pose with Cam_PCB_Hero active before saving packed compressed .blend
        pcb_root.rotation_euler = (0.0, 0.0, 0.0)
        pcb_root.location = (0.0, 0.0, board_elev)
        bpy.context.view_layer.update()
        scene.camera = cam_hero
        out_blend = Path(args.out_blend)
        out_blend.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(out_blend), compress=True)


if __name__ == "__main__":
    main()
