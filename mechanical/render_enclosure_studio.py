"""Blender 4.5.9 LTS Cycles + OpenImageDenoise studio renderer for the RA8P1 enclosure assembly."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import mathutils

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import studio_common as sc


DEFAULT_EINK_TEX = (
    Path(__file__).resolve().parent / "assets" / "eink_screen_ui.png"
    if (Path(__file__).resolve().parent / "assets" / "eink_screen_ui.png").is_file()
    else Path(__file__).resolve().parents[3] / "mechanical" / "assets" / "eink_screen_ui.png"
)


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--parts-dir", default="", help="Directory containing @mech-enclosure per-solid STLs")
    parser.add_argument("--pcb-meshes-dir", default="", help="Optional colored PCB STL directory (manifest.json)")
    parser.add_argument("--pcb-tex-dir", default="", help="Optional directory containing baked KiCad PCB PBR textures")
    parser.add_argument("--eink-texture", default=str(DEFAULT_EINK_TEX), help="Path to eink_screen_ui.png")
    parser.add_argument("--out-dir", required=True, help="Output directory for renders")
    parser.add_argument("--out-blend", default="", help="Optional output .blend file path")
    parser.add_argument("--mode", choices=("all", "exterior", "interior"), default="all", help="Which render set to execute")
    parser.add_argument("--res-x", type=int, default=1600)
    parser.add_argument("--res-y", type=int, default=1200)
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--draft-proxy", action="store_true", help="Build proxy enclosure shells around PCB for Phase A calibration")
    return parser.parse_args(argv)


def _match_part_role(filename: str) -> tuple[str, str]:
    """Return (role_key, material_preset) for an STL filename."""
    fn = filename.lower()
    if "chassis" in fn or "al6061" in fn or "rear" in fn:
        return ("chassis", "al6061_anodized")
    if "als" in fn:
        return ("rf_window", "cover_glass")
    if "rf" in fn or "window" in fn or "antenna" in fn:
        return ("rf_window", "rf_window_pc")
    if "bezel" in fn or "front" in fn:
        return ("bezel", "al6061_anodized")
    if "display" in fn or "glass" in fn or "epd" in fn or "screen" in fn:
        return ("display_glass", "cover_glass")
    if "pcba" in fn or "pcb" in fn:
        return ("pcba", "pcb_soldermask")
    if "armor" in fn:
        return ("battery_armor", "battery_armor_al")
    if "preload" in fn:
        return ("button_preload", "silicone_preload")
    if "kapton" in fn or "foam" in fn:
        return ("battery_pad", "kapton_foam_barrier")
    if "battery" in fn or "lipo" in fn:
        return ("battery", "battery_lipo")
    if "tim" in fn or "thermal" in fn or "pad" in fn:
        return ("tim_pad", "tim_pad")
    if "microsd" in fn or "door" in fn:
        return ("microsd_door", "al6061_anodized")
    if "gasket" in fn or "mic" in fn:
        return ("mic_gasket", "poron_gasket")
    if "shutter" in fn:
        return ("buttons", "button_shutter")
    if "button" in fn or "switch" in fn:
        return ("buttons", "button_al_silver")
    if "fastener" in fn or "screw" in fn or "bolt" in fn:
        return ("fasteners", "fastener_ss")
    if "barrel" in fn:
        return ("camera", "camera_barrel")
    if "optic" in fn:
        return ("camera", "camera_optic")
    if "flash" in fn:
        return ("camera", "flash_diffuser")
    if "camera" in fn or "lens" in fn:
        return ("camera", "camera_lens")
    return ("other", "dark_polymer")


def create_eink_display_plane(
    name: str,
    center_xy: tuple[float, float],
    z_pos: float,
    width_m: float,
    height_m: float,
    eink_tex: Path,
    parent: bpy.types.Object | None = None,
) -> bpy.types.Object:
    """Create a finely-UV-mapped planar Carta 1300 E-Ink active area just beneath cover glass."""
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    hw = width_m * 0.5
    hh = height_m * 0.5
    cx, cy = center_xy
    verts = [
        (cx - hw, cy - hh, z_pos),
        (cx + hw, cy - hh, z_pos),
        (cx + hw, cy + hh, z_pos),
        (cx - hw, cy + hh, z_pos),
    ]
    faces = [(0, 1, 2, 3)]
    mesh.from_pydata(verts, [], faces)

    uv_layer = mesh.uv_layers.new(name="UVMap")
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for loop_idx, uv_co in enumerate(uvs):
        uv_layer.data[loop_idx].uv = uv_co
    mesh.update()

    mat = sc.make_eink_screen_material("Mat_EInk_Carta1300", eink_tex, emission_strength=0.16)
    obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
    return obj


def _make_proxy_box(
    name: str,
    size_xyz: tuple[float, float, float],
    center_xyz: tuple[float, float, float],
    mat_preset: str,
    bevel_width: float = 0.0015,
    parent: bpy.types.Object | None = None,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=center_xyz)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size_xyz
    bpy.ops.object.transform_apply(scale=True)
    if bevel_width > 0:
        bev = obj.modifiers.new("Bevel", "BEVEL")
        bev.width = bevel_width
        bev.segments = 3
        bpy.ops.object.modifier_apply(modifier="Bevel")
    mat = sc.make_pbr_material(f"Mat_{mat_preset}_{name}", mat_preset)
    obj.data.materials.append(mat)
    if parent is not None:
        obj.parent = parent
    return obj


def load_assembly(
    parts_dir: Path | None,
    pcb_meshes_dir: Path | None,
    eink_tex: Path,
    draft_proxy: bool,
    pcb_tex_dir: Path | None = None,
) -> tuple[bpy.types.Object, dict[str, list[bpy.types.Object]], bpy.types.Object]:
    """Load all enclosure solids (or Phase A proxy) and group them by role."""
    root = bpy.data.objects.new("Enclosure_Root", None)
    bpy.context.collection.objects.link(root)

    roles: dict[str, list[bpy.types.Object]] = {
        "chassis": [],
        "rf_window": [],
        "bezel": [],
        "display_glass": [],
        "eink_active": [],
        "pcba": [],
        "battery": [],
        "battery_armor": [],
        "battery_pad": [],
        "tim_pad": [],
        "buttons": [],
        "button_preload": [],
        "microsd_door": [],
        "mic_gasket": [],
        "fasteners": [],
        "fasteners_pcb": [],
        "camera": [],
        "other": [],
    }

    if draft_proxy:
        # Build accurate-scale parametric proxy stackup around draft PCB meshes for Phase A calibration
        # Outer body ~ 118 x 160 x 16 mm
        roles["chassis"].append(
            _make_proxy_box("Chassis_Proxy", (0.118, 0.160, 0.011), (0.0, 0.0, -0.0055), "al6061_anodized", 0.003, root)
        )
        roles["rf_window"].append(
            _make_proxy_box("RFWindow_Proxy", (0.114, 0.024, 0.003), (0.0, 0.067, -0.0096), "rf_window_pc", 0.001, root)
        )
        roles["battery"].append(
            _make_proxy_box("Battery_Proxy", (0.062, 0.086, 0.0075), (0.0, -0.005, -0.0045), "battery_lipo", 0.001, root)
        )
        roles["tim_pad"].append(
            _make_proxy_box("TIM_Proxy", (0.042, 0.036, 0.0012), (0.022, -0.048, -0.0015), "tim_pad", 0.0003, root)
        )
        roles["bezel"].append(
            _make_proxy_box("Bezel_Proxy", (0.118, 0.160, 0.0032), (0.0, 0.0, 0.0068), "bezel_obsidian", 0.0015, root)
        )
        roles["display_glass"].append(
            _make_proxy_box("Glass_Proxy", (0.1018, 0.1384, 0.0016), (0.0, 0.003, 0.0080), "cover_glass", 0.0003, root)
        )
        roles["buttons"].append(
            _make_proxy_box("Buttons_Proxy", (0.003, 0.036, 0.0035), (-0.0595, -0.015, 0.0015), "button_anodized", 0.0005, root)
        )
        # Load colored draft PCB if provided
        if pcb_meshes_dir and (pcb_meshes_dir / "manifest.json").exists():
            manifest = json.loads((pcb_meshes_dir / "manifest.json").read_text(encoding="utf-8"))
            pcb_objs = []
            for mat_key, info in manifest["meshes"].items():
                stl_p = Path(info["file"])
                if stl_p.exists():
                    m = sc.make_pbr_material(f"Mat_{mat_key}", mat_key)
                    o = sc.import_stl_object(stl_p, f"PCBA_{mat_key}", 0.001, m, 32.0)
                    o.parent = root
                    pcb_objs.append(o)
                    roles["pcba"].append(o)
            if pcb_objs:
                bmin, bmax = sc.compute_objects_bbox(pcb_objs)
                c = (bmin + bmax) * 0.5
                for o in pcb_objs:
                    o.location = (-c.x, -c.y, -c.z + 0.0022)
        else:
            roles["pcba"].append(
                _make_proxy_box("PCBA_Proxy", (0.112, 0.154, 0.0016), (0.0, 0.0, 0.0018), "pcb_soldermask", 0.0004, root)
            )
    else:
        assert parts_dir is not None and parts_dir.exists(), f"Missing parts-dir: {parts_dir}"
        stls = sorted(parts_dir.glob("*.stl"))
        if not stls:
            raise FileNotFoundError(f"No STL files found in {parts_dir}")

        imported: list[bpy.types.Object] = []
        for idx, stl_path in enumerate(stls):
            role, preset = _match_part_role(stl_path.name)
            mat = sc.make_pbr_material(f"Mat_{preset}_{idx}", preset)
            obj = sc.import_stl_object(
                stl_path,
                name=f"Part_{stl_path.stem}",
                scale_factor=0.001,
                material=mat,
                smooth_angle_deg=30.0,
            )
            obj.parent = root
            roles[role].append(obj)
            imported.append(obj)

        # Center entire assembly in X,Y at origin (preserving relative Z stackup)
        bmin, bmax = sc.compute_objects_bbox(imported)
        cx = (bmin.x + bmax.x) * 0.5
        cy = (bmin.y + bmax.y) * 0.5
        cz = (bmin.z + bmax.z) * 0.5
        for o in imported:
            o.location = (-cx, -cy, -cz)
        bpy.context.view_layer.update()

        # Split 08_fasteners into 4x M2.5 PCB screws (> 2mm below top bezel face) vs 6x M2.0 top bezel screws
        assy_top_z = bmax.z - cz
        if roles["fasteners"]:
            new_bezel_fasteners = []
            for fobj in roles["fasteners"]:
                bpy.ops.object.select_all(action="DESELECT")
                fobj.select_set(True)
                bpy.context.view_layer.objects.active = fobj
                bpy.ops.object.mode_set(mode="EDIT")
                bpy.ops.mesh.select_all(action="SELECT")
                bpy.ops.mesh.separate(type="LOOSE")
                bpy.ops.object.mode_set(mode="OBJECT")
                pieces = list(bpy.context.selected_objects)
                for p in pieces:
                    p.parent = root
                    pmin, pmax = sc.compute_objects_bbox([p])
                    if (assy_top_z - pmax.z) > 0.002:
                        p.name = f"Fastener_M25_{len(roles['fasteners_pcb'])}"
                        roles["fasteners_pcb"].append(p)
                    else:
                        p.name = f"Fastener_M20_{len(new_bezel_fasteners)}"
                        new_bezel_fasteners.append(p)
            roles["fasteners"] = new_bezel_fasteners

        # If colored PCB meshes are available, align using exact V2 Ry(180) pcb_step_to_cad_transform!
        if pcb_meshes_dir and (pcb_meshes_dir / "manifest.json").exists() and roles["pcba"]:
            manifest = json.loads((pcb_meshes_dir / "manifest.json").read_text(encoding="utf-8"))
            detailed_pcb = []
            for mat_key, info in manifest["meshes"].items():
                stl_p = Path(info["file"])
                if stl_p.exists():
                    m = sc.make_pbr_material(f"Mat_PCB_{mat_key}", mat_key)
                    o = sc.import_stl_object(stl_p, f"PCBA_{mat_key}", 0.001, m, 32.0)
                    if mat_key == "pcb_soldermask" and pcb_tex_dir is not None and pcb_tex_dir.exists():
                        sc.apply_pcb_textures_to_substrate(o, pcb_tex_dir)
                    o.parent = root
                    detailed_pcb.append(o)
            if detailed_pcb:
                # Exact V2 transform from pcb_mechanical_envelope.json:
                # Ry(180 deg) + translate (0.056, 0.077, 0.0138) m, minus assembly centering (cx, cy, cz)
                rot_eul = (0.0, math.pi, 0.0)
                loc_m = (0.056 - cx, 0.077 - cy, 0.0138 - cz)
                env_json = parts_dir.parent.parent / "pcb_mechanical_envelope.json"
                if env_json.exists():
                    try:
                        env_data = json.loads(env_json.read_text(encoding="utf-8"))
                        bt = env_data.get("pcb_step_to_cad_transform", {}).get("blender_object_transform_mm_units", {})
                        if "rotation_euler_deg" in bt and "location_m" in bt:
                            rot_eul = tuple(math.radians(a) for a in bt["rotation_euler_deg"])
                            lx, ly, lz = bt["location_m"]
                            loc_m = (lx - cx, ly - cy, lz - cz)
                    except Exception:
                        pass
                for o in detailed_pcb:
                    o.rotation_euler = rot_eul
                    o.location = loc_m
                # Remove generic proxy PCBA STL and substitute colored detailed PCBA
                for old_pcba in roles["pcba"]:
                    bpy.data.objects.remove(old_pcba, do_unlink=True)
                roles["pcba"] = detailed_pcb

    bpy.context.view_layer.update()

    # Add E-Ink Carta 1300 active display surface aligned to display_glass (ED060KHE active area 90.584 x 122.356 mm)
    if roles["display_glass"]:
        gmin, gmax = sc.compute_objects_bbox(roles["display_glass"])
        gcx = (gmin.x + gmax.x) * 0.5
        # Notice ED060KHE bezel aperture may have a slight asymmetric chin (+Y top shifted slightly vs glass);
        # centering on display_glass X,Y at 0.25mm below top face of glass places it cleanly inside the viewing opening!
        gcy = (gmin.y + gmax.y) * 0.5
        gz = gmax.z - 0.00035
        # Use active area dimensions (90.584 x 122.356 mm), slightly inset if bezel aperture is tighter
        eink_plane = create_eink_display_plane(
            "EInk_Active_Display",
            center_xy=(gcx, gcy),
            z_pos=gz,
            width_m=0.090584,
            height_m=0.122356,
            eink_tex=eink_tex,
            parent=root,
        )
        roles["eink_active"].append(eink_plane)

    return root, roles, root


def _seat_on_floor(root: bpy.types.Object, all_objs: list[bpy.types.Object], clearance: float = 0.004) -> mathutils.Vector:
    bpy.context.view_layer.update()
    vis = [o for o in all_objs if not o.hide_render]
    bmin, bmax = sc.compute_objects_bbox(vis)
    dz = -bmin.z + clearance
    root.location.z += dz
    bpy.context.view_layer.update()
    bmin2, bmax2 = sc.compute_objects_bbox(vis)
    return (bmin2 + bmax2) * 0.5


def render_hero_front(
    root: bpy.types.Object,
    all_objs: list[bpy.types.Object],
    out_path: Path,
) -> None:
    root.rotation_euler = (0.0, 0.0, 0.0)
    root.location = (0.0, 0.0, 0.0)
    # V2 front-right-above 3/4 hero: showcases E-Ink screen, flush top M2.0 screws, 360deg RF radome, +X buttons/microSD, and -Y centered 4.4mm/3.5mm/USB-C ports
    root.rotation_euler = (math.radians(-8.0), 0.0, math.radians(10.0))
    target = _seat_on_floor(root, all_objs, clearance=0.004)

    cam = sc.create_camera_looking_at(
        "Cam_Hero_Front",
        location=(0.175, -0.355, target.z + 0.220),
        target=target,
        lens_mm=58.0,
        dof_fstop=None,
    )
    bpy.context.scene.camera = cam
    bpy.context.scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    return cam


def render_hero_rear(
    root: bpy.types.Object,
    all_objs: list[bpy.types.Object],
    out_path: Path,
) -> bpy.types.Object:
    root.location = (0.0, 0.0, 0.0)
    # V2.5 upright rear 3/4 hero: Ry(180 deg) puts rear shell facing +Z, RF radome at +Y top,
    # and iPhone 17e circular camera ring (+41,+42) + flush D306 flash (+25.5,+42) cleanly in top-left!
    root.rotation_euler = (math.radians(-11.0), math.pi, math.radians(-15.0))
    target = _seat_on_floor(root, all_objs, clearance=0.004)

    cam = sc.create_camera_looking_at(
        "Cam_Hero_Rear",
        location=(-0.170, -0.355, target.z + 0.220),
        target=target,
        lens_mm=58.0,
        dof_fstop=None,
    )
    bpy.context.scene.camera = cam
    bpy.context.scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    return cam


def render_exploded(
    root: bpy.types.Object,
    roles: dict[str, list[bpy.types.Object]],
    all_objs: list[bpy.types.Object],
    out_path: Path,
) -> bpy.types.Object:
    root.location = (0.0, 0.0, 0.0)
    root.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()

    # Record original local positions
    orig_locs = {o: o.location.copy() for o in all_objs}

    # Vertical Z-exploded stackup (in meters):
    # Camera/Chassis -> RF Radome(+Y) / Buttons(+X) -> Battery + TIM -> Flipped PCBA -> Aluminum Bezel -> Display -> Fasteners
    xyz_offsets = {
        "camera": (0.0, 0.0, -0.056),
        "rf_window": (0.0, 0.022, -0.040),
        "chassis": (0.0, 0.0, -0.024),
        "battery_armor": (0.0, 0.0, -0.014),
        "button_preload": (0.012, 0.0, -0.010),
        "buttons": (0.024, 0.0, -0.010),
        "microsd_door": (0.026, 0.0, -0.016),
        "tim_pad": (0.0, 0.0, -0.008),
        "battery": (0.0, 0.0, -0.002),
        "battery_pad": (0.0, 0.0, 0.010),
        "pcba": (0.0, 0.0, 0.026),
        "mic_gasket": (0.0, 0.0, 0.032),
        "fasteners_pcb": (0.0, 0.0, 0.036),
        "bezel": (0.0, 0.0, 0.054),
        "eink_active": (0.0, 0.0, 0.078),
        "display_glass": (0.0, 0.0, 0.078),
        "fasteners": (0.0, 0.0, 0.094),
        "other": (0.0, 0.0, 0.010),
    }
    for role, objs in roles.items():
        dx, dy, dz = xyz_offsets.get(role, (0.0, 0.0, 0.0))
        for o in objs:
            o.location.x += dx
            o.location.y += dy
            o.location.z += dz

    target = _seat_on_floor(root, all_objs, clearance=0.005)
    cam = sc.create_camera_looking_at(
        "Cam_Exploded",
        location=(0.305, -0.405, target.z + 0.175),
        target=target,
        lens_mm=55.0,
        dof_fstop=None,
    )
    bpy.context.scene.camera = cam
    bpy.context.scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)

    # Restore original locations
    for o, loc in orig_locs.items():
        o.location = loc
    bpy.context.view_layer.update()
    return cam


def render_cutaway(
    root: bpy.types.Object,
    roles: dict[str, list[bpy.types.Object]],
    all_objs: list[bpy.types.Object],
    out_path: Path,
) -> bpy.types.Object:
    root.location = (0.0, 0.0, 0.0)
    root.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()

    # Create a quarter-section cutter removing (+X, -Y) quadrant of outer shells & battery/glass
    # while keeping PCBA intact to expose internal PCB standoffs, battery bay, TIM thermal pad, and ports!
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.065, -0.065, 0.0))
    cutter = bpy.context.active_object
    cutter.name = "Quarter_Section_Cutter"
    cutter.scale = (0.14, 0.14, 0.14)
    bpy.ops.object.transform_apply(scale=True)
    cutter.hide_render = True
    cutter.hide_viewport = True

    cut_roles = ("chassis", "rf_window", "bezel", "display_glass", "eink_active", "battery", "battery_armor", "battery_pad", "tim_pad")
    applied_mods: list[tuple[bpy.types.Object, bpy.types.Mesh]] = []
    for role in cut_roles:
        for obj in roles[role]:
            if obj.hide_render:
                continue
            orig_mesh = obj.data
            obj.data = orig_mesh.copy()
            applied_mods.append((obj, orig_mesh))
            mod = obj.modifiers.new(name="CutawayBool", type="BOOLEAN")
            mod.operation = "DIFFERENCE"
            mod.object = cutter
            mod.solver = "EXACT"
            bpy.context.view_layer.objects.active = obj
            try:
                bpy.ops.object.modifier_apply(modifier=mod.name)
            except Exception:
                obj.modifiers.remove(mod)

    target = _seat_on_floor(root, all_objs, clearance=0.004)
    cam = sc.create_camera_looking_at(
        "Cam_Cutaway",
        location=(0.245, -0.275, target.z + 0.135),
        target=target,
        lens_mm=58.0,
        dof_fstop=None,
    )
    bpy.context.scene.camera = cam
    bpy.context.scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)

    # Restore original meshes and remove temporary cutter
    for obj, orig_mesh in applied_mods:
        obj.data = orig_mesh
    bpy.data.objects.remove(cutter, do_unlink=True)
    return cam


def render_bottom_io(
    root: bpy.types.Object,
    all_objs: list[bpy.types.Object],
    out_path: Path,
) -> bpy.types.Object:
    root.location = (0.0, 0.0, 0.0)
    # Low-angle macro closeup of full bottom -Y I/O wall: centered 4.4mm Pentaconn, 3.5mm TRS, and recessed USB-C
    root.rotation_euler = (0.0, 0.0, math.radians(5.0))
    target = _seat_on_floor(root, all_objs, clearance=0.003)
    aim = mathutils.Vector((target.x, target.y - 0.072, target.z))

    cam = sc.create_camera_looking_at(
        "Cam_Bottom_IO",
        location=(0.025, -0.335, aim.z + 0.052),
        target=aim,
        lens_mm=56.0,
        dof_fstop=None,
    )
    bpy.context.scene.camera = cam
    bpy.context.scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    return cam


def render_side_buttons_shutter(
    root: bpy.types.Object,
    all_objs: list[bpy.types.Object],
    out_path: Path,
) -> bpy.types.Object:
    root.location = (0.0, 0.0, 0.0)
    # Right +X side profile showcasing microSD slot (J100), 5x EVQP7A01P flush plungers (SW300..304),
    # and lower-right flush-recessed iPhone-style Camera Control shutter pill (SW305)
    root.rotation_euler = (0.0, 0.0, math.radians(-102.0))
    target = _seat_on_floor(root, all_objs, clearance=0.003)
    aim = mathutils.Vector((target.x, target.y - 0.045, target.z + 0.002))

    cam = sc.create_camera_looking_at(
        "Cam_Side_Buttons_Shutter",
        location=(0.065, -0.330, aim.z + 0.078),
        target=aim,
        lens_mm=65.0,
        dof_fstop=None,
    )
    bpy.context.scene.camera = cam
    bpy.context.scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    return cam


def main() -> None:
    args = parse_args()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    sc.clear_scene()
    scene = bpy.context.scene
    sc.configure_cycles(scene, res_x=args.res_x, res_y=args.res_y, samples=args.samples)

    parts_dir = Path(args.parts_dir) if args.parts_dir else None
    pcb_dir = Path(args.pcb_meshes_dir) if args.pcb_meshes_dir else None
    pcb_tex_dir = Path(args.pcb_tex_dir) if args.pcb_tex_dir else None
    eink_tex = Path(args.eink_texture)

    root, roles, _ = load_assembly(parts_dir, pcb_dir, eink_tex, args.draft_proxy, pcb_tex_dir=pcb_tex_dir)
    all_objs = [o for lst in roles.values() for o in lst]

    sc.build_cyclorama_floor(center_xy=(0.0, 0.0), floor_z=0.0, size=1.15)
    sc.setup_studio_lighting(target=mathutils.Vector((0.0, 0.0, 0.03)), scale=0.48)

    cam_hero_front = None
    if args.mode in ("all", "exterior"):
        cam_hero_front = render_hero_front(root, all_objs, out_dir / "hero_front_34.png")
        render_hero_rear(root, all_objs, out_dir / "hero_rear_camera_flash.png")
        render_bottom_io(root, all_objs, out_dir / "bottom_ports_closeup.png")
        render_side_buttons_shutter(root, all_objs, out_dir / "side_buttons_shutter.png")

    if args.mode in ("all", "interior"):
        render_exploded(root, roles, all_objs, out_dir / "enclosure_exploded.png")
        render_cutaway(root, roles, all_objs, out_dir / "enclosure_cutaway.png")

    if args.out_blend:
        # Reset cleanly to assembled Hero Front pose with Cam_Hero_Front active and pack eink_screen_ui.png
        root.location = (0.0, 0.0, 0.0)
        root.rotation_euler = (math.radians(-8.0), 0.0, math.radians(10.0))
        target = _seat_on_floor(root, all_objs, clearance=0.004)
        if cam_hero_front is None:
            cam_hero_front = sc.create_camera_looking_at(
                "Cam_Hero_Front",
                location=(0.175, -0.355, target.z + 0.220),
                target=target,
                lens_mm=58.0,
                dof_fstop=None,
            )
        scene.camera = cam_hero_front
        out_blend = Path(args.out_blend)
        out_blend.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.outliner.orphans_purge(do_recursive=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(out_blend), compress=True)


if __name__ == "__main__":
    main()
