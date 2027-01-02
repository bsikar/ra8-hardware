"""Blender 4.5.9 LTS Cycles + OpenImageDenoise studio renderer for the RA8P1 V3.6 Monolithic enclosure."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import mathutils

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import studio_common as sc  # noqa: E402


DEFAULT_EINK_TEX = (
    Path(__file__).resolve().parent / "assets" / "eink_screen_ui.png"
    if (Path(__file__).resolve().parent / "assets" / "eink_screen_ui.png").is_file()
    else Path(__file__).resolve().parents[3] / "mechanical" / "assets" / "eink_screen_ui.png"
)


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--parts-dir", default="", help="Directory containing per-solid enclosure STLs")
    parser.add_argument("--pcb-meshes-dir", default="", help="Optional colored PCB STL directory (manifest.json)")
    parser.add_argument("--pcb-tex-dir", default="", help="Optional directory containing baked KiCad PCB PBR textures")
    parser.add_argument("--armor-tex", default="", help="Optional laser-etched battery armor nameplate PNG")
    parser.add_argument("--eink-texture", default=str(DEFAULT_EINK_TEX), help="Path to eink_screen_ui.png")
    parser.add_argument("--out-dir", required=True, help="Output directory for renders")
    parser.add_argument("--out-blend", default="", help="Optional output .blend file path")
    parser.add_argument("--mode", choices=("all", "exterior", "interior", "rear"), default="all")
    parser.add_argument("--res-x", type=int, default=1600)
    parser.add_argument("--res-y", type=int, default=1200)
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--draft-proxy", action="store_true")
    return parser.parse_args(argv)


def _match_part_role(filename: str) -> tuple[str, str]:
    """Return (role_key, material_preset) for a V3.1 STL filename."""
    fn = filename.lower()
    if "perimeter_oring" in fn:
        return ("perimeter_oring", "oring_fluoroelastomer")
    if "rf_seam_gasket" in fn:
        return ("rf_seam_gasket", "oring_fluoroelastomer")
    if "port_oring" in fn:
        return ("port_orings", "oring_dark_viton")
    if "microsd_oring" in fn:
        return ("microsd_oring", "oring_dark_viton")
    if "eject_rocker" in fn:
        return ("microsd_rocker", "brushed_stainless")
    if "eptfe" in fn:
        return ("mic_eptfe", "eptfe_vent")
    if "status_led" in fn:
        return ("status_leds", "status_led_amber")
    if "helicoil" in fn:
        return ("helicoils", "fastener_ss")
    if "display_fpc" in fn:
        return ("display_fpcs", "fpc_kapton")
    if "camera_ffc" in fn:
        return ("camera_ffc", "ffc_white")
    if "battery_harness" in fn:
        return ("battery_harness", "cream_polymer")
    if "stability_pad" in fn:
        return ("stability_pads", "stability_pad")
    if "rear_upper_frit" in fn:
        return ("rear_upper_frit", "rear_upper_frit")
    if "pmma" in fn:
        return ("rear_pmma", "rf_window_pc")
    if "bezel_cap" in fn:
        return ("rf_bezel_cap", "rf_visor_crown")
    if "visor" in fn or "crown" in fn:
        return ("rf_visor", "rf_visor_crown")
    if "optical_mask" in fn or "front_mask" in fn:
        return ("front_mask", "front_optical_mask")
    if "accent" in fn:
        return ("camera", "camera_accent_gold")
    if "pupil" in fn:
        return ("camera", "camera_inner_pupil")
    if "carrier" in fn:
        return ("camera_carrier", "al6061_anodized")
    if "baffle" in fn:
        return ("camera_baffle", "dark_polymer")
    if "spreader" in fn:
        return ("upper_spreader", "copper")
    if "light_seal" in fn:
        return ("als_seal", "poron_gasket")
    if "peek" in fn:
        return ("fasteners_peek", "fastener_peek")
    if "chassis" in fn or "al6061" in fn or "rear" in fn:
        return ("chassis", "al6061_anodized")
    if "als" in fn:
        return ("als_window", "als_window_ir")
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
    if "btn_power" in fn or "power" in fn:
        return ("buttons", "button_power_ti")
    if "button" in fn or "switch" in fn or "btn" in fn:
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
        return ("camera", "camera_barrel")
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

    mat = sc.make_eink_screen_material("Mat_EInk_Carta1300", eink_tex, emission_strength=0.22)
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
    armor_tex: Path | None = None,
) -> tuple[bpy.types.Object, dict[str, list[bpy.types.Object]], mathutils.Vector]:
    """Load all V3.1 enclosure solids, engraved armor texture, and detailed textured PCBA."""
    root = bpy.data.objects.new("Enclosure_Root", None)
    bpy.context.collection.objects.link(root)

    roles: dict[str, list[bpy.types.Object]] = {
        "chassis": [],
        "rear_pmma": [],
        "rear_upper_frit": [],
        "rf_visor": [],
        "rf_bezel_cap": [],
        "als_window": [],
        "als_seal": [],
        "bezel": [],
        "front_mask": [],
        "display_glass": [],
        "eink_active": [],
        "pcba": [],
        "battery": [],
        "battery_armor": [],
        "battery_pad": [],
        "upper_spreader": [],
        "tim_pad": [],
        "buttons": [],
        "button_preload": [],
        "microsd_door": [],
        "microsd_rocker": [],
        "mic_gasket": [],
        "fasteners": [],
        "fasteners_pcb": [],
        "fasteners_peek": [],
        "fasteners_crown": [],
        "camera": [],
        "camera_carrier": [],
        "camera_baffle": [],
        "perimeter_oring": [],
        "rf_seam_gasket": [],
        "port_orings": [],
        "microsd_oring": [],
        "mic_eptfe": [],
        "status_leds": [],
        "helicoils": [],
        "display_fpcs": [],
        "camera_ffc": [],
        "battery_harness": [],
        "stability_pads": [],
        "other": [],
    }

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
        if role == "battery_armor" and armor_tex is not None and armor_tex.exists():
            sc.apply_battery_armor_nameplate(obj, armor_tex)
        obj.parent = root
        roles[role].append(obj)
        imported.append(obj)

    bmin, bmax = sc.compute_objects_bbox(imported)
    cx = (bmin.x + bmax.x) * 0.5
    cy = (bmin.y + bmax.y) * 0.5
    cz = (bmin.z + bmax.z) * 0.5
    center_offset = mathutils.Vector((cx, cy, cz))
    for o in imported:
        o.location = (-cx, -cy, -cz)
    bpy.context.view_layer.update()

    # Split 32_battery_harness into white JST-XH plug + 4 color-coded 22 AWG silicone wires (Red / Yellow / Black / White)!
    if roles["battery_harness"]:
        mat_plug = sc.make_pbr_material("Mat_jst_xh_plug", "cream_polymer")
        wire_mats = [
            sc.make_pbr_material("Mat_wire_red", "wire_red"),
            sc.make_pbr_material("Mat_wire_yellow", "wire_yellow"),
            sc.make_pbr_material("Mat_wire_black", "wire_black"),
            sc.make_pbr_material("Mat_wire_white", "wire_white"),
        ]
        new_h = []
        for hobj in roles["battery_harness"]:
            bpy.ops.object.select_all(action="DESELECT")
            hobj.select_set(True)
            bpy.context.view_layer.objects.active = hobj
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.mesh.separate(type="LOOSE")
            bpy.ops.object.mode_set(mode="OBJECT")
            pieces = list(bpy.context.selected_objects)
            scored = []
            for p in pieces:
                p.parent = root
                pmin, pmax = sc.compute_objects_bbox([p])
                scored.append((pmax.x - pmin.x, (pmin.x + pmax.x) * 0.5, p))
            scored.sort(key=lambda item: item[0])
            plug = scored[0][2]
            plug.data.materials[0] = mat_plug
            plug.name = "Battery_JST_XH_Plug"
            new_h.append(plug)
            wires = sorted(scored[1:], key=lambda item: item[1])
            for w_idx, (_, _, wp) in enumerate(wires):
                wp.data.materials[0] = wire_mats[w_idx % 4]
                wp.name = f"Battery_22AWG_Wire_{w_idx}"
                new_h.append(wp)
        roles["battery_harness"] = new_h

    # Split 28_audio_status_leds into warm-amber Class-AB LED (left) & ice-white PCM/DSD LED (right)
    if roles["status_leds"]:
        mat_ice = sc.make_pbr_material("Mat_status_led_ice", "status_led_ice")
        new_leds = []
        for lobj in roles["status_leds"]:
            bpy.ops.object.select_all(action="DESELECT")
            lobj.select_set(True)
            bpy.context.view_layer.objects.active = lobj
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.mesh.separate(type="LOOSE")
            bpy.ops.object.mode_set(mode="OBJECT")
            pieces = list(bpy.context.selected_objects)
            for idx_l, p in enumerate(pieces):
                p.parent = root
                pmin, pmax = sc.compute_objects_bbox([p])
                if (pmin.x + pmax.x) * 0.5 > 0.0:
                    p.data.materials[0] = mat_ice
                    p.name = f"Audio_LED_Ice_{idx_l}"
                else:
                    p.name = f"Audio_LED_Amber_{idx_l}"
                new_leds.append(p)
        roles["status_leds"] = new_leds

    # Split 08b_fasteners_peek into MH1/MH2 PCB PEEK screws (Y>68) vs vertical PEEK crown screws (Y~62)!
    if roles["fasteners_peek"]:
        pcb_peek = []
        for pobj in roles["fasteners_peek"]:
            bpy.ops.object.select_all(action="DESELECT")
            pobj.select_set(True)
            bpy.context.view_layer.objects.active = pobj
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.mesh.separate(type="LOOSE")
            bpy.ops.object.mode_set(mode="OBJECT")
            for p in list(bpy.context.selected_objects):
                p.parent = root
                pmin, pmax = sc.compute_objects_bbox([p])
                pcenter = (pmin + pmax) * 0.5
                if (pcenter.y + cy) < 0.068:
                    p.name = f"Fastener_M20_Crown_PEEK_{len(roles['fasteners_crown'])}"
                    roles["fasteners_crown"].append(p)
                else:
                    p.name = f"Fastener_M25_PCB_PEEK_{len(pcb_peek)}"
                    pcb_peek.append(p)
        roles["fasteners_peek"] = pcb_peek

    # Split 08_fasteners into: 6x rear-entry M2.0 dark-Ti Torx screws, 2x internal M2.5 PCB screws, 2x spreader screws
    assy_bot_z = bmin.z - cz
    mat_ti_screw = sc.make_pbr_material("Mat_fastener_ti_rear", "fastener_ti")
    if roles["fasteners"]:
        rear_fasteners = []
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
                pcenter = (pmin + pmax) * 0.5
                if (pmin.z - assy_bot_z) < 0.004:
                    p.name = f"Fastener_M20_Rear_{len(rear_fasteners)}"
                    p.data.materials[0] = mat_ti_screw
                    rear_fasteners.append(p)
                elif (pcenter.y + cy) > 0.055:
                    p.name = f"Fastener_M20_Crown_{len(roles['fasteners_crown'])}"
                    roles["fasteners_crown"].append(p)
                else:
                    p.name = f"Fastener_M25_PCB_{len(roles['fasteners_pcb'])}"
                    roles["fasteners_pcb"].append(p)
        roles["fasteners"] = rear_fasteners

    # Substitute detailed colored KiCad PCBA with baked matte-black + ENIG gold PBR textures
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
            rot_eul = (0.0, math.pi, 0.0)
            loc_m = (0.056 - cx, 0.077 - cy, 0.0176 - cz)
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
            for old_pcba in roles["pcba"]:
                bpy.data.objects.remove(old_pcba, do_unlink=True)
            roles["pcba"] = detailed_pcb

    bpy.context.view_layer.update()

    # Add E-Ink Carta 1300 active display surface flush beneath top cover glass
    if roles["display_glass"]:
        gmin, gmax = sc.compute_objects_bbox(roles["display_glass"])
        gcx = (gmin.x + gmax.x) * 0.5
        gcy = (gmin.y + gmax.y) * 0.5
        gz = gmax.z - 0.00022
        eink_plane = create_eink_display_plane(
            "EInk_Active_Display",
            center_xy=(gcx, gcy),
            z_pos=gz,
            width_m=0.09040,
            height_m=0.12215,
            eink_tex=eink_tex,
            parent=root,
        )
        roles["eink_active"].append(eink_plane)

    return root, roles, center_offset


def _seat_on_floor(root: bpy.types.Object, all_objs: list[bpy.types.Object], clearance: float = 0.0002) -> mathutils.Vector:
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
) -> bpy.types.Object:
    root.rotation_euler = (0.0, 0.0, 0.0)
    root.location = (0.0, 0.0, 0.0)
    root.rotation_euler = (math.radians(-6.5), 0.0, math.radians(11.0))
    target = _seat_on_floor(root, all_objs, clearance=0.0002)

    cam = sc.create_camera_looking_at(
        "Cam_Hero_Front",
        location=(0.172, -0.348, target.z + 0.222),
        target=target,
        lens_mm=58.0,
        dof_fstop=None,
    )
    bpy.context.scene.camera = cam
    bpy.context.scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    return cam


def _add_rear_showcase_lights(
    root: bpy.types.Object,
    target: mathutils.Vector,
    center_offset: mathutils.Vector,
) -> tuple[list[bpy.types.Object], list[tuple[bpy.types.Object, bool]]]:
    """V3.1 PBR-accurate rear showcase rig: glossy ENIG gold gleams + deep smoked-obsidian visor + zero glare."""
    created: list[bpy.types.Object] = []
    modified_lights: list[tuple[bpy.types.Object, bool]] = []

    for lname in ("RimLight",):
        lobj = bpy.data.objects.get(lname)
        if lobj is not None and lobj.type == "LIGHT":
            modified_lights.append((lobj, bool(lobj.visible_glossy)))
            lobj.visible_glossy = False

    # 1. Focused overhead softbox illuminating BOTH the upper RF/MCU zone, battery armor plate & lower audio bay
    ld_top = bpy.data.lights.new("Rear_Showcase_Overhead", type="AREA")
    ld_top.energy = 2.40
    ld_top.shape = "RECTANGLE"
    ld_top.size = 0.16
    ld_top.size_y = 0.20
    if hasattr(ld_top, "spread"):
        ld_top.spread = math.radians(78.0)
    ld_top.color = (1.0, 0.97, 0.93)
    obj_top = bpy.data.objects.new("Rear_Showcase_Overhead", ld_top)
    bpy.context.collection.objects.link(obj_top)
    aim_audio = mathutils.Vector((target.x, target.y, target.z))
    obj_top.location = (aim_audio.x - 0.06, aim_audio.y - 0.08, target.z + 0.30)
    obj_top.rotation_euler = (aim_audio - obj_top.location).to_track_quat("-Z", "Y").to_euler()
    obj_top.visible_camera = False
    obj_top.visible_glossy = False
    created.append(obj_top)

    # 2. Low raking edge strip catching R3.5 palm fillet & diamond-cut rear glass aperture chamfer
    ld_rake = bpy.data.lights.new("Rear_Edge_Raker", type="AREA")
    ld_rake.energy = 4.6
    ld_rake.shape = "RECTANGLE"
    ld_rake.size = 0.06
    ld_rake.size_y = 0.28
    ld_rake.color = (0.95, 0.97, 1.0)
    obj_rake = bpy.data.objects.new("Rear_Edge_Raker", ld_rake)
    bpy.context.collection.objects.link(obj_rake)
    obj_rake.location = (target.x + 0.34, target.y - 0.08, target.z + 0.11)
    obj_rake.rotation_euler = (target - obj_rake.location).to_track_quat("-Z", "Y").to_euler()
    created.append(obj_rake)

    return created, modified_lights


def render_hero_rear(
    root: bpy.types.Object,
    all_objs: list[bpy.types.Object],
    center_offset: mathutils.Vector,
    out_path: Path,
) -> bpy.types.Object:
    root.location = (0.0, 0.0, 0.0)
    root.rotation_euler = (math.radians(-9.5), math.pi, math.radians(-16.0))
    target = _seat_on_floor(root, all_objs, clearance=0.0002)

    bg_node = None
    prev_bg_strength = None
    if bpy.context.scene.world and bpy.context.scene.world.use_nodes:
        bg_node = bpy.context.scene.world.node_tree.nodes.get("Background")
        if bg_node is not None:
            prev_bg_strength = float(bg_node.inputs["Strength"].default_value)
            bg_node.inputs["Strength"].default_value = 0.28

    extra_lights, modified_lights = _add_rear_showcase_lights(root, target, center_offset)

    cam = sc.create_camera_looking_at(
        "Cam_Hero_Rear",
        location=(-0.162, -0.340, target.z + 0.232),
        target=target,
        lens_mm=58.0,
        dof_fstop=None,
    )
    bpy.context.scene.camera = cam
    bpy.context.scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)

    if bg_node is not None and prev_bg_strength is not None:
        bg_node.inputs["Strength"].default_value = prev_bg_strength
    for lobj, prev_glossy in modified_lights:
        lobj.visible_glossy = prev_glossy
    for lobj in extra_lights:
        ldata = lobj.data
        bpy.data.objects.remove(lobj, do_unlink=True)
        if ldata and ldata.users == 0:
            bpy.data.lights.remove(ldata)
    return cam


def render_rear_flat(
    root: bpy.types.Object,
    all_objs: list[bpy.types.Object],
    center_offset: mathutils.Vector,
    out_path: Path,
) -> bpy.types.Object:
    root.location = (0.0, 0.0, 0.0)
    root.rotation_euler = (0.0, math.pi, 0.0)
    target = _seat_on_floor(root, all_objs, clearance=0.0002)

    bg_node = None
    prev_bg_strength = None
    if bpy.context.scene.world and bpy.context.scene.world.use_nodes:
        bg_node = bpy.context.scene.world.node_tree.nodes.get("Background")
        if bg_node is not None:
            prev_bg_strength = float(bg_node.inputs["Strength"].default_value)
            bg_node.inputs["Strength"].default_value = 0.28

    extra_lights, modified_lights = _add_rear_showcase_lights(root, target, center_offset)

    cam = sc.create_camera_looking_at(
        "Cam_Rear_Flat",
        location=(0.0, -0.014, target.z + 0.515),
        target=target,
        lens_mm=65.0,
        dof_fstop=None,
    )
    bpy.context.scene.camera = cam
    bpy.context.scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)

    if bg_node is not None and prev_bg_strength is not None:
        bg_node.inputs["Strength"].default_value = prev_bg_strength
    for lobj, prev_glossy in modified_lights:
        lobj.visible_glossy = prev_glossy
    for lobj in extra_lights:
        ldata = lobj.data
        bpy.data.objects.remove(lobj, do_unlink=True)
        if ldata and ldata.users == 0:
            bpy.data.lights.remove(ldata)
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

    orig_locs = {o: o.location.copy() for o in all_objs}

    # Expanded V3.3 DFA vertical & Y-separated exploded stackup showcasing bottom-up MH1..MH4 screws, all 3 ribbon/harness
    # assemblies (display FPCs, CSI-2 FFC, 3-wire battery harness), IP54/IPX4+ O-rings, Helicoils & SIM microSD tray!
    xyz_offsets = {
        "fasteners": (0.0, 0.0, -0.088),
        "stability_pads": (0.0, 0.0, -0.072),
        "camera": (0.0, 0.008, -0.064),
        "camera_baffle": (0.0, 0.008, -0.056),
        "rf_visor": (0.0, 0.032, -0.038),
        "rf_seam_gasket": (0.0, 0.016, -0.030),
        "rear_upper_frit": (0.0, -0.008, -0.050),
        "rear_pmma": (0.0, -0.008, -0.050),
        "chassis": (0.0, 0.0, -0.024),
        "port_orings": (0.0, -0.026, -0.024),
        "mic_eptfe": (0.0, -0.026, -0.024),
        "fasteners_crown": (0.0, 0.032, -0.024),
        "camera_carrier": (0.0, 0.008, -0.010),
        "battery_armor": (0.0, 0.0, -0.012),
        "button_preload": (0.012, 0.0, -0.008),
        "buttons": (0.026, 0.0, -0.008),
        "microsd_oring": (0.024, 0.0, -0.014),
        "microsd_rocker": (0.030, 0.0, -0.014),
        "microsd_door": (0.038, 0.0, -0.014),
        "battery": (0.0, 0.0, 0.000),
        "camera_ffc": (0.0, 0.004, 0.008),
        "battery_harness": (0.0, -0.004, 0.012),
        "battery_pad": (0.0, 0.0, 0.014),
        "upper_spreader": (0.0, 0.0, 0.020),
        "tim_pad": (0.0, 0.0, 0.025),
        "fasteners_pcb": (0.0, 0.0, 0.027),
        "fasteners_peek": (0.0, 0.0, 0.027),
        "status_leds": (0.0, 0.0, 0.042),
        "pcba": (0.0, 0.0, 0.042),
        "mic_gasket": (0.0, 0.0, 0.050),
        "perimeter_oring": (0.0, 0.0, 0.058),
        "als_seal": (0.0, 0.028, 0.060),
        "display_fpcs": (0.0, 0.008, 0.064),
        "helicoils": (0.0, 0.0, 0.070),
        "bezel": (0.0, 0.0, 0.076),
        "rf_bezel_cap": (0.0, 0.028, 0.076),
        "eink_active": (0.0, 0.0, 0.096),
        "display_glass": (0.0, 0.0, 0.096),
        "front_mask": (0.0, 0.0, 0.114),
        "als_window": (0.0, 0.028, 0.116),
        "other": (0.0, 0.0, 0.010),
    }
    for role, objs in roles.items():
        dx, dy, dz = xyz_offsets.get(role, (0.0, 0.0, 0.0))
        for o in objs:
            o.location.x += dx
            o.location.y += dy
            o.location.z += dz

    target = _seat_on_floor(root, all_objs, clearance=0.004)
    cam = sc.create_camera_looking_at(
        "Cam_Exploded",
        location=(0.335, -0.445, target.z + 0.190),
        target=target,
        lens_mm=54.0,
        dof_fstop=None,
    )
    bpy.context.scene.camera = cam
    bpy.context.scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)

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

    # V3.3 Half-X cutaway (X > +0.004 m) exposing ALL 3 ribbon/harness assemblies (J300/301 FPCs, CSI-2 FFC,
    # 3-wire battery harness), flipped MH1/MH3 front-bezel bosses, perimeter O-ring, and Helicoil inserts!
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.074, 0.0, 0.0))
    cutter = bpy.context.active_object
    cutter.name = "Half_Section_Cutter"
    cutter.scale = (0.14, 0.22, 0.14)
    bpy.ops.object.transform_apply(scale=True)
    cutter.hide_render = True
    cutter.hide_viewport = True

    cut_roles = (
        "chassis",
        "rear_pmma",
        "rear_upper_frit",
        "rf_visor",
        "rf_bezel_cap",
        "bezel",
        "front_mask",
        "display_glass",
        "eink_active",
        "battery",
        "battery_armor",
        "battery_pad",
        "tim_pad",
        "upper_spreader",
        "perimeter_oring",
        "rf_seam_gasket",
        "port_orings",
        "helicoils",
        "stability_pads",
    )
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

    # Hide rear perimeter / crown / side hardware inside the cut +X half so ZERO floating screws/buttons hang in mid-air!
    hidden_fasteners: list[bpy.types.Object] = []
    bpy.context.view_layer.update()
    for role_hide in ("fasteners", "fasteners_crown", "buttons", "button_preload", "microsd_door", "microsd_rocker", "microsd_oring"):
        for fobj in roles[role_hide]:
            fmin, fmax = sc.compute_objects_bbox([fobj])
            fc = (fmin + fmax) * 0.5
            if fc.x > 0.002:
                fobj.hide_render = True
                hidden_fasteners.append(fobj)

    target = _seat_on_floor(root, all_objs, clearance=0.0002)
    cam = sc.create_camera_looking_at(
        "Cam_Cutaway",
        location=(0.245, -0.275, target.z + 0.140),
        target=target,
        lens_mm=58.0,
        dof_fstop=None,
    )
    bpy.context.scene.camera = cam
    bpy.context.scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)

    for fobj in hidden_fasteners:
        fobj.hide_render = False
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
    root.rotation_euler = (0.0, 0.0, math.radians(5.0))
    target = _seat_on_floor(root, all_objs, clearance=0.0002)
    aim = mathutils.Vector((target.x, target.y - 0.070, target.z))

    cam = sc.create_camera_looking_at(
        "Cam_Bottom_IO",
        location=(0.025, -0.325, aim.z + 0.048),
        target=aim,
        lens_mm=58.0,
        dof_fstop=None,
    )
    bpy.context.scene.camera = cam
    bpy.context.scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    return cam


def render_side_controls(
    root: bpy.types.Object,
    all_objs: list[bpy.types.Object],
    out_path: Path,
) -> bpy.types.Object:
    root.location = (0.0, 0.0, 0.0)
    root.rotation_euler = (0.0, 0.0, math.radians(-102.0))
    target = _seat_on_floor(root, all_objs, clearance=0.0002)
    aim = mathutils.Vector((target.x, target.y - 0.040, target.z + 0.001))

    cam = sc.create_camera_looking_at(
        "Cam_Side_Controls",
        location=(0.068, -0.322, aim.z + 0.074),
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
    armor_tex = Path(args.armor_tex) if args.armor_tex else None
    eink_tex = Path(args.eink_texture)

    root, roles, center_offset = load_assembly(
        parts_dir, pcb_dir, eink_tex, args.draft_proxy, pcb_tex_dir=pcb_tex_dir, armor_tex=armor_tex
    )
    all_objs = [o for lst in roles.values() for o in lst]

    sc.build_cyclorama_floor(center_xy=(0.0, 0.0), floor_z=0.0, size=1.15)
    sc.setup_studio_lighting(target=mathutils.Vector((0.0, 0.0, 0.03)), scale=0.48)

    cam_hero_front = None
    if args.mode == "rear":
        render_hero_rear(root, all_objs, center_offset, out_dir / "hero_rear_showcase.png")
        render_rear_flat(root, all_objs, center_offset, out_dir / "rear_flat_showcase.png")

    if args.mode in ("all", "exterior"):
        cam_hero_front = render_hero_front(root, all_objs, out_dir / "hero_front_34.png")
        render_hero_rear(root, all_objs, center_offset, out_dir / "hero_rear_showcase.png")
        render_rear_flat(root, all_objs, center_offset, out_dir / "rear_flat_showcase.png")
        render_bottom_io(root, all_objs, out_dir / "bottom_ports.png")
        render_side_controls(root, all_objs, out_dir / "side_controls.png")

    if args.mode in ("all", "interior"):
        render_exploded(root, roles, all_objs, out_dir / "enclosure_exploded.png")
        render_cutaway(root, roles, all_objs, out_dir / "enclosure_cutaway.png")

    if args.out_blend:
        root.location = (0.0, 0.0, 0.0)
        root.rotation_euler = (math.radians(-6.5), 0.0, math.radians(11.0))
        target = _seat_on_floor(root, all_objs, clearance=0.0002)
        if cam_hero_front is None:
            cam_hero_front = sc.create_camera_looking_at(
                "Cam_Hero_Front",
                location=(0.172, -0.348, target.z + 0.222),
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
