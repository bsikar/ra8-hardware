"""Render 4 distinct flagship rear industrial design variants (8 Cycles PNGs: hero + straight-on flat).

Reuses V3.6b STEP/STL meshes without modifying mechanical/build_enclosure.py or mechanical/exports/.
All 4 variants feature:
- 100% neutral R=G=B studio lighting & shaders (zero bluish cast!)
- Zero visible rainbow battery wires, zero white J201 plug, zero peeking white camera FFC!
- Zero visible horizontal top-rail seam!
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import bpy
import mathutils

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import studio_common as sc
import render_enclosure_studio as res


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--parts-dir", required=True)
    p.add_argument("--variant-stl-dir", required=True)
    p.add_argument("--pcb-meshes-dir", required=True)
    p.add_argument("--pcb-tex-dir", required=True)
    p.add_argument("--armor-tex", default="")
    p.add_argument("--out-dir", required=True)
    p.add_argument("--res-x", type=int, default=1400)
    p.add_argument("--res-y", type=int, default=1050)
    p.add_argument("--samples", type=int, default=64)
    return p.parse_args(argv)


def _make_neutral_metal(
    name: str,
    color: tuple[float, float, float],
    metallic: float = 0.95,
    roughness: float = 0.24,
    coat: float = 0.06,
    coat_rough: float = 0.18,
    bump_strength: float = 0.014,
    bevel_radius: float = 0.00018,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    sc._set_input(bsdf, "Base Color", (*color, 1.0))
    sc._set_input(bsdf, "Metallic", metallic)
    sc._set_input(bsdf, "Anisotropic", 0.12)
    sc._set_input(bsdf, "Specular IOR Level", 0.58)
    sc._set_input(bsdf, "Coat Weight", coat)
    sc._set_input(bsdf, "Coat Roughness", coat_rough)
    sc._add_dual_beadblast_and_bevel(
        nt, bsdf, base_roughness=roughness, rough_amp=0.025,
        fine_scale=2400.0, macro_scale=180.0, bump_strength=bump_strength, bevel_radius=bevel_radius,
    )
    return mat


def _make_frosted_satin_glass(
    name: str,
    color: tuple[float, float, float],
    metallic: float = 0.0,
    roughness: float = 0.32,
    coat: float = 0.45,
    coat_rough: float = 0.13,
    specular: float = 0.26,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    sc._set_input(bsdf, "Base Color", (*color, 1.0))
    sc._set_input(bsdf, "Metallic", metallic)
    sc._set_input(bsdf, "Specular IOR Level", specular)
    sc._set_input(bsdf, "Coat Weight", coat)
    sc._set_input(bsdf, "Coat Roughness", coat_rough)
    sc._add_noise_roughness_and_bump(nt, bsdf, roughness, 0.018, 2800.0, 0.004, bevel_radius=0.00014)
    return mat


def _make_ar_glass(name: str, tint: tuple[float, float, float] = (0.985, 0.985, 0.988), blend: float = 0.050) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")

    lp = nt.nodes.new("ShaderNodeLightPath")
    math_or = nt.nodes.new("ShaderNodeMath")
    math_or.operation = "MAXIMUM"
    nt.links.new(lp.outputs["Is Shadow Ray"], math_or.inputs[0])
    nt.links.new(lp.outputs["Is Diffuse Ray"], math_or.inputs[1])

    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    transp.inputs["Color"].default_value = (*tint, 1.0)

    glossy = nt.nodes.new("ShaderNodeBsdfGlossy")
    glossy.inputs["Color"].default_value = (0.98, 0.98, 0.98, 1.0)
    glossy.inputs["Roughness"].default_value = 0.014

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = blend

    cap = nt.nodes.new("ShaderNodeMapRange")
    cap.clamp = True
    cap.inputs["From Min"].default_value = 0.0
    cap.inputs["From Max"].default_value = 1.0
    cap.inputs["To Min"].default_value = 0.015
    cap.inputs["To Max"].default_value = 0.14
    nt.links.new(lw.outputs["Facing"], cap.inputs["Value"])

    gmix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(cap.outputs["Result"], gmix.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], gmix.inputs[1])
    nt.links.new(glossy.outputs["BSDF"], gmix.inputs[2])

    fmix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(math_or.outputs["Value"], fmix.inputs["Fac"])
    nt.links.new(gmix.outputs["Shader"], fmix.inputs[1])
    nt.links.new(transp.outputs["BSDF"], fmix.inputs[2])
    nt.links.new(fmix.outputs["Shader"], out.inputs["Surface"])
    return mat


def _make_textured_rf_shield(name: str, tex_path: Path) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    sc._set_input(bsdf, "Metallic", 0.15)
    sc._set_input(bsdf, "Roughness", 0.36)
    sc._set_input(bsdf, "Specular IOR Level", 0.24)
    sc._set_input(bsdf, "Coat Weight", 0.08)
    sc._set_input(bsdf, "Coat Roughness", 0.22)
    if tex_path.exists():
        tex = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(str(tex_path), check_existing=True)
        img.colorspace_settings.name = "sRGB"
        tex.image = img
        tex.extension = "CLIP"
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        sc._set_input(bsdf, "Base Color", (0.016, 0.016, 0.017, 1.0))
    return mat


def _apply_planar_uv(obj: bpy.types.Object) -> None:
    mesh = obj.data
    verts = mesh.vertices
    if not verts:
        return
    xs = [v.co.x for v in verts]
    ys = [v.co.y for v in verts]
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = min(ys), max(ys)
    dx = max(xmax - xmin, 1e-6)
    dy = max(ymax - ymin, 1e-6)
    uv_layer = mesh.uv_layers.active or mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            v = verts[mesh.loops[li].vertex_index].co
            uv_layer.data[li].uv = ((v.x - xmin) / dx, (v.y - ymin) / dy)
    mesh.update()


def _setup_neutral_studio(floor_tint: tuple[float, float, float] = (0.055, 0.055, 0.056)) -> None:
    """100% neutral R=G=B studio cyclorama & 3-point softbox lighting (ZERO blue tint!)."""
    cyc = sc.build_cyclorama_floor((0.0, 0.0), 0.0, size=1.5)
    cyc_bsdf = cyc.data.materials[0].node_tree.nodes.get("Principled BSDF")
    sc._set_input(cyc_bsdf, "Base Color", (*floor_tint, 1.0))
    sc._set_input(cyc_bsdf, "Roughness", 0.40)

    world = bpy.data.worlds.new("NeutralStudioWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    w_out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.26

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "B_SPLINE"
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.025, 0.025, 0.025, 1.0)
    ramp.color_ramp.elements[1].position = 0.45
    ramp.color_ramp.elements[1].color = (0.16, 0.16, 0.16, 1.0)
    e2 = ramp.color_ramp.elements.new(0.60)
    e2.color = (0.24, 0.24, 0.24, 1.0)
    e3 = ramp.color_ramp.elements.new(0.80)
    e3.color = (0.09, 0.09, 0.09, 1.0)
    e4 = ramp.color_ramp.elements.new(1.0)
    e4.color = (0.14, 0.14, 0.14, 1.0)

    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], w_out.inputs["Surface"])

    target = mathutils.Vector((0.0, 0.0, 0.02))

    def add_light(name: str, loc: tuple[float, float, float], energy: float, sx: float, sy: float, col: tuple[float, float, float], vis_glossy: bool = True):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.shape = "RECTANGLE"
        ld.size = sx
        ld.size_y = sy
        ld.color = col
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = (target.x + loc[0], target.y + loc[1], target.z + loc[2])
        lo.rotation_euler = (target - lo.location).to_track_quat("-Z", "Y").to_euler()
        lo.visible_camera = False
        lo.visible_glossy = vis_glossy
        return lo

    # Pure neutral softboxes — ZERO cool-blue cast!
    add_light("KeySoftbox", (-0.46, -0.34, 0.44), 12.5, 0.42, 0.32, (1.0, 0.985, 0.965), vis_glossy=True)
    add_light("FillSoftbox", (0.50, -0.26, 0.24), 6.2, 0.48, 0.38, (0.98, 0.98, 0.98), vis_glossy=True)
    add_light("RimLight", (0.24, 0.48, 0.36), 13.0, 0.44, 0.16, (1.0, 1.0, 1.0), vis_glossy=False)


def _add_audio_cavity_lights(root: bpy.types.Object, target: mathutils.Vector, center_offset: mathutils.Vector, flat_view: bool = False) -> list[bpy.types.Object]:
    created: list[bpy.types.Object] = []
    # Focused overhead diffuse fill illuminating the lower audio showcase bay & RF shield cleanly
    ld_top = bpy.data.lights.new("Rear_Audio_Overhead", type="AREA")
    ld_top.energy = 2.0
    ld_top.shape = "RECTANGLE"
    ld_top.size = 0.14
    ld_top.size_y = 0.14
    if hasattr(ld_top, "spread"):
        ld_top.spread = math.radians(74.0)
    ld_top.color = (1.0, 0.985, 0.96)
    obj_top = bpy.data.objects.new("Rear_Audio_Overhead", ld_top)
    bpy.context.collection.objects.link(obj_top)
    aim = mathutils.Vector((target.x, target.y - 0.025, target.z))
    obj_top.location = (aim.x - 0.04, aim.y - 0.06, target.z + 0.30)
    obj_top.rotation_euler = (aim - obj_top.location).to_track_quat("-Z", "Y").to_euler()
    obj_top.visible_camera = False
    obj_top.visible_glossy = False
    created.append(obj_top)

    # Interior cavity warm-gold micro-fills aimed directly at the 6x Omron relays + ENIG gold audio bay!
    cx, cy, cz = center_offset.x, center_offset.y, center_offset.z
    for idx, sx in enumerate((-0.047, 0.047)):
        ld = bpy.data.lights.new(f"Rear_Cavity_GoldFill_{idx}", type="AREA")
        ld.energy = 0.105
        ld.shape = "RECTANGLE"
        ld.size = 0.010
        ld.size_y = 0.048
        ld.color = (1.0, 0.92, 0.76)
        lobj = bpy.data.objects.new(f"Rear_Cavity_GoldFill_{idx}", ld)
        bpy.context.collection.objects.link(lobj)
        lobj.parent = root
        lobj.location = (sx - cx, -0.051 - cy, 0.0046 - cz)
        aim_local = mathutils.Vector((0.0 - cx, -0.051 - cy, 0.016 - cz))
        lobj.rotation_euler = (aim_local - lobj.location).to_track_quat("-Z", "Y").to_euler()
        lobj.visible_camera = False
        lobj.visible_glossy = True
        lobj.visible_transmission = False
        created.append(lobj)

    # Low raking edge strip catching R3.5 palm fillet, diamond window chamfer & camera ring
    ld_rake = bpy.data.lights.new("Rear_Edge_Raker", type="AREA")
    ld_rake.energy = 3.8 if flat_view else 4.8
    ld_rake.shape = "RECTANGLE"
    ld_rake.size = 0.06
    ld_rake.size_y = 0.30
    ld_rake.color = (1.0, 0.995, 0.99)
    obj_rake = bpy.data.objects.new("Rear_Edge_Raker", ld_rake)
    bpy.context.collection.objects.link(obj_rake)
    obj_rake.location = (target.x + 0.34, target.y - 0.06, target.z + 0.14)
    obj_rake.rotation_euler = (target - obj_rake.location).to_track_quat("-Z", "Y").to_euler()
    obj_rake.visible_camera = False
    created.append(obj_rake)
    return created


def _assign_mat(objs: list[bpy.types.Object], mat: bpy.types.Material) -> None:
    for o in objs:
        if o.data and hasattr(o.data, "materials"):
            if o.data.materials:
                o.data.materials[0] = mat
            else:
                o.data.materials.append(mat)


def _set_hidden(objs: list[bpy.types.Object], hidden: bool) -> None:
    for o in objs:
        o.hide_render = hidden
        o.hide_viewport = hidden


def _import_variant_stl(stl_path: Path, name: str, mat: bpy.types.Material, root: bpy.types.Object, center_offset: mathutils.Vector) -> bpy.types.Object:
    o = sc.import_stl_object(stl_path, name, 0.001, mat, 30.0)
    o.parent = root
    o.location = (-center_offset.x, -center_offset.y, -center_offset.z)
    return o


def render_variant(
    variant_id: str,
    args: argparse.Namespace,
    out_dir: Path,
) -> None:
    sc.clear_scene()
    sc.configure_cycles(bpy.context.scene, args.res_x, args.res_y, args.samples)

    armor_tex = Path(args.armor_tex) if args.armor_tex and Path(args.armor_tex).exists() else None
    root, roles, center_offset = res.load_assembly(
        parts_dir=Path(args.parts_dir),
        pcb_meshes_dir=Path(args.pcb_meshes_dir),
        eink_tex=res.DEFAULT_EINK_TEX,
        draft_proxy=False,
        pcb_tex_dir=Path(args.pcb_tex_dir),
        armor_tex=armor_tex,
    )

    vdir = Path(args.variant_stl_dir)
    # Mandatory stealth shrouds & matte-obsidian wires/FFC across ALL 4 variants!
    mat_stealth_shroud = _make_neutral_metal("Mat_Stealth_Shroud", (0.015, 0.015, 0.016), metallic=0.88, roughness=0.34, coat=0.02)
    mat_stealth_black = _make_frosted_satin_glass("Mat_Stealth_Black", (0.008, 0.008, 0.008), metallic=0.0, roughness=0.58, coat=0.0, specular=0.14)

    # Convert ALL rainbow battery wires + white J201 plug + white camera FFC to matte obsidian-black & shroud them!
    _assign_mat(roles["battery_harness"], mat_stealth_black)
    _assign_mat(roles["camera_ffc"], mat_stealth_black)
    _set_hidden(roles["battery_harness"], True)
    _set_hidden(roles["camera_ffc"], True)

    extra_objs: list[bpy.types.Object] = []
    extra_objs.append(_import_variant_stl(vdir / "cable_shroud.stl", "Stealth_Cable_Shroud", mat_stealth_shroud, root, center_offset))
    extra_objs.append(_import_variant_stl(vdir / "cam_shroud.stl", "Stealth_Cam_Shroud", mat_stealth_shroud, root, center_offset))

    # Neutral studio cyclorama (slightly deeper neutral floor for Variant D titanium contrast!)
    floor_tint = (0.044, 0.044, 0.046) if variant_id == "var_d_natural_titanium" else (0.056, 0.056, 0.057)
    _setup_neutral_studio(floor_tint=floor_tint)

    # Shared neutral hardware shaders
    mat_ar_clear = _make_ar_glass("Mat_AR_Clear_Neutral", tint=(0.986, 0.986, 0.988), blend=0.048)
    mat_ar_smoke = _make_ar_glass("Mat_AR_Smoke_Neutral", tint=(0.918, 0.918, 0.920), blend=0.052)

    body_roles = roles["chassis"] + roles["rf_visor"] + roles["bezel"] + roles["rf_bezel_cap"] + roles["microsd_door"]

    if variant_id == "var_a_jewelbox_graphite":
        # Variant A: Questyle M15i x EPZ TP35 Pro Jewel-Box Lower Window (Pure Neutral Dark Graphite)
        mat_graphite = _make_neutral_metal("Mat_VarA_Graphite", (0.132, 0.132, 0.134), metallic=0.95, roughness=0.25, coat=0.06)
        mat_back = _make_neutral_metal("Mat_VarA_BackMonolith", (0.116, 0.116, 0.118), metallic=0.90, roughness=0.27, coat=0.05, bump_strength=0.011)
        mat_bezel = _make_neutral_metal("Mat_VarA_DiamondBezel", (0.46, 0.445, 0.42), metallic=0.98, roughness=0.14, coat=0.04, bump_strength=0.004)
        _assign_mat(body_roles, mat_graphite)
        _set_hidden(roles["rear_pmma"], True)
        _set_hidden(roles["rear_upper_frit"], True)
        _set_hidden(roles["fasteners"], True)
        extra_objs.append(_import_variant_stl(vdir / "var_a_backplate.stl", "VarA_Backplate", mat_back, root, center_offset))
        extra_objs.append(_import_variant_stl(vdir / "var_a_window_bezel.stl", "VarA_Window_Bezel", mat_bezel, root, center_offset))
        extra_objs.append(_import_variant_stl(vdir / "var_a_glass.stl", "VarA_Glass", mat_ar_clear, root, center_offset))

    elif variant_id == "var_b_allclear_skeleton":
        # Variant B: All-Clear Skeleton Monolith (Zero Opaque Top Floor, Stealth Etched EMI/RF Shields, Zero Seam!)
        mat_graphite = _make_neutral_metal("Mat_VarB_Graphite", (0.132, 0.132, 0.134), metallic=0.95, roughness=0.24, coat=0.06)
        mat_rf_tex = _make_textured_rf_shield("Mat_VarB_RF_Shield", vdir / "rf_shield_label.png")
        mat_rf_plain = _make_neutral_metal("Mat_VarB_RF_Shield2", (0.018, 0.018, 0.019), metallic=0.82, roughness=0.34, coat=0.04)
        mat_screw_dark = _make_neutral_metal("Mat_VarB_DarkTiScrew", (0.095, 0.095, 0.097), metallic=0.95, roughness=0.24)
        _assign_mat(body_roles, mat_graphite)
        _assign_mat(roles["fasteners"], mat_screw_dark)
        _assign_mat(roles["rf_seam_gasket"], mat_stealth_black)
        _set_hidden(roles["rf_seam_gasket"], True)
        _set_hidden(roles["rear_upper_frit"], True)
        _assign_mat(roles["rear_pmma"], mat_ar_smoke)

        # Open the upper solid floor (Y=[+31.6,+81.4], X=[-52.9,+52.9], Z=[0.60,2.10]) ONLY for Variant B skeleton view!
        bpy.ops.mesh.primitive_cube_add(size=1.0)
        cutter = bpy.context.active_object
        cutter.name = "VarB_UpperFloor_Cutter"
        cutter.parent = root
        cutter.scale = (0.1058, 0.0498, 0.0020)
        cutter.location = (0.0 - center_offset.x, 0.0565 - center_offset.y, 0.0014 - center_offset.z)
        bpy.context.view_layer.update()
        for host in roles["chassis"] + roles["rf_visor"]:
            mod = host.modifiers.new("OpenUpperWindow", "BOOLEAN")
            mod.operation = "DIFFERENCE"
            mod.solver = "EXACT"
            mod.object = cutter
            bpy.context.view_layer.objects.active = host
            bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(cutter, do_unlink=True)

        rf1 = _import_variant_stl(vdir / "var_b_rf_shield.stl", "VarB_RF_Shield_Main", mat_rf_tex, root, center_offset)
        _apply_planar_uv(rf1)
        extra_objs.append(rf1)
        extra_objs.append(_import_variant_stl(vdir / "var_b_rf_shield2.stl", "VarB_RF_Shield_Aux", mat_rf_plain, root, center_offset))
        extra_objs.append(_import_variant_stl(vdir / "var_b_seam_bridge.stl", "VarB_Seam_Bridge", mat_graphite, root, center_offset))

    elif variant_id == "var_c_obsidian_pill":
        # Variant C: iPhone 17e Jet-Obsidian Frosted Satin Glass + Sculpted Pill Window (True Deep Obsidian, Zero Blue!)
        mat_black_ti = _make_neutral_metal("Mat_VarC_BlackTi", (0.044, 0.044, 0.046), metallic=0.96, roughness=0.21, coat=0.06)
        mat_obsidian_glass = _make_frosted_satin_glass(
            "Mat_VarC_ObsidianSatin", (0.007, 0.007, 0.008), metallic=0.0, roughness=0.38, coat=0.14, coat_rough=0.22, specular=0.16
        )
        mat_pill_bezel = _make_neutral_metal("Mat_VarC_ChampagneGunmetal", (0.42, 0.37, 0.29), metallic=0.98, roughness=0.13, coat=0.04, bump_strength=0.004)
        _assign_mat(body_roles, mat_black_ti)
        _set_hidden(roles["rear_pmma"], True)
        _set_hidden(roles["rear_upper_frit"], True)
        _set_hidden(roles["fasteners"], True)
        extra_objs.append(_import_variant_stl(vdir / "var_c_backplate.stl", "VarC_Obsidian_Backplate", mat_obsidian_glass, root, center_offset))
        extra_objs.append(_import_variant_stl(vdir / "var_c_pill_bezel.stl", "VarC_Pill_Bezel", mat_pill_bezel, root, center_offset))
        extra_objs.append(_import_variant_stl(vdir / "var_c_pill_glass.stl", "VarC_Pill_Glass", mat_ar_clear, root, center_offset))

    elif variant_id == "var_d_natural_titanium":
        # Variant D: Natural Bead-Blasted Titanium / Silver-Al Flagship + Jewel-Box Lower Window!
        mat_nat_ti = _make_neutral_metal("Mat_VarD_NaturalTi", (0.58, 0.568, 0.546), metallic=0.96, roughness=0.24, coat=0.05)
        mat_ti_glass = _make_neutral_metal(
            "Mat_VarD_FrostedTiGlass", (0.48, 0.468, 0.448), metallic=0.76, roughness=0.29, coat=0.16, coat_rough=0.20, bump_strength=0.009
        )
        mat_bright_ti = _make_neutral_metal("Mat_VarD_BrightTiBezel", (0.80, 0.788, 0.765), metallic=0.99, roughness=0.11, coat=0.04, bump_strength=0.004)
        mat_dark_cam = _make_neutral_metal("Mat_VarD_DarkSapphireCam", (0.050, 0.050, 0.052), metallic=0.96, roughness=0.16, coat=0.08, bump_strength=0.004)
        _assign_mat(body_roles, mat_nat_ti)
        _assign_mat(roles["buttons"], mat_bright_ti)
        for o in roles["camera"]:
            if "barrel" in o.name.lower():
                _assign_mat([o], mat_dark_cam)
        _set_hidden(roles["rear_pmma"], True)
        _set_hidden(roles["rear_upper_frit"], True)
        _set_hidden(roles["fasteners"], True)
        extra_objs.append(_import_variant_stl(vdir / "var_a_backplate.stl", "VarD_Ti_Backplate", mat_ti_glass, root, center_offset))
        extra_objs.append(_import_variant_stl(vdir / "var_a_window_bezel.stl", "VarD_Window_Bezel", mat_bright_ti, root, center_offset))
        extra_objs.append(_import_variant_stl(vdir / "var_a_glass.stl", "VarD_Glass", mat_ar_clear, root, center_offset))

    else:
        raise ValueError(f"Unknown variant: {variant_id}")

    all_objs = [o for lst in roles.values() for o in lst if not o.hide_render] + extra_objs

    # --- 1. 3/4 Hero Rear Showcase (matching user's exact V3.6b perspective!) ---
    root.location = (0.0, 0.0, 0.0)
    root.rotation_euler = (math.radians(-9.5), math.pi, math.radians(-16.0))
    target_hero = res._seat_on_floor(root, all_objs, clearance=0.0002)
    lights_hero = _add_audio_cavity_lights(root, target_hero, center_offset, flat_view=False)
    cam_hero = sc.create_camera_looking_at(
        f"Cam_{variant_id}_Hero",
        location=(-0.162, -0.340, target_hero.z + 0.232),
        target=target_hero,
        lens_mm=58.0,
        dof_fstop=None,
    )
    bpy.context.scene.camera = cam_hero
    bpy.context.scene.render.filepath = str(out_dir / f"{variant_id}_hero.png")
    bpy.ops.render.render(write_still=True)

    for lobj in lights_hero:
        ld = lobj.data
        bpy.data.objects.remove(lobj, do_unlink=True)
        if ld and ld.users == 0:
            bpy.data.lights.remove(ld)

    # --- 2. Straight-On Rear Flat Elevation (honest proportion & finish comparison!) ---
    root.location = (0.0, 0.0, 0.0)
    root.rotation_euler = (0.0, math.pi, 0.0)
    target_flat = res._seat_on_floor(root, all_objs, clearance=0.0002)
    lights_flat = _add_audio_cavity_lights(root, target_flat, center_offset, flat_view=True)
    # Slight 2 deg Y offset prevents pure dead-normal lens flare while framing FULL 126 x 168.8 mm device cleanly!
    cam_flat = sc.create_camera_looking_at(
        f"Cam_{variant_id}_Flat",
        location=(0.0, -0.014, target_flat.z + 0.515),
        target=target_flat,
        lens_mm=65.0,
        dof_fstop=None,
    )
    bpy.context.scene.camera = cam_flat
    bpy.context.scene.render.filepath = str(out_dir / f"{variant_id}_rear_flat.png")
    bpy.ops.render.render(write_still=True)

    for lobj in lights_flat:
        ld = lobj.data
        bpy.data.objects.remove(lobj, do_unlink=True)
        if ld and ld.users == 0:
            bpy.data.lights.remove(ld)


def main() -> None:
    args = parse_args()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for vid in (
        "var_a_jewelbox_graphite",
        "var_b_allclear_skeleton",
        "var_c_obsidian_pill",
        "var_d_natural_titanium",
    ):
        print(f"\n=== Rendering {vid} (hero + rear_flat) ===")
        render_variant(vid, args, out_dir)
    print(f"\nAll 8 variant renders written to {out_dir}")


if __name__ == "__main__":
    main()
