"""Shared Blender 4.5.9 LTS Cycles + OpenImageDenoise studio scene & PBR helpers (V3.6 Monolithic Flagship)."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Iterable

import bmesh
import bpy
import mathutils


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def configure_cycles(
    scene: bpy.types.Scene,
    res_x: int = 1600,
    res_y: int = 1200,
    samples: int = 64,
) -> None:
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dev_type in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                gpus = [d for d in prefs.devices if d.type == dev_type]
                if gpus:
                    for d in prefs.devices:
                        d.use = (d.type == dev_type)
                    scene.cycles.device = "GPU"
                    break
            except Exception:
                continue
    except Exception:
        pass

    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.015
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    if hasattr(scene.cycles, "denoising_input_passes"):
        scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"

    scene.cycles.max_bounces = 12
    scene.cycles.diffuse_bounces = 5
    scene.cycles.glossy_bounces = 6
    scene.cycles.transmission_bounces = 10
    scene.cycles.transparent_max_bounces = 10
    scene.cycles.volume_bounces = 2
    scene.cycles.sample_clamp_indirect = 12.0

    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.use_persistent_data = True

    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
        scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = -0.10


def _set_input(node: bpy.types.Node, name: str, value) -> None:
    sock = node.inputs.get(name)
    if sock is not None:
        sock.default_value = value


def _add_noise_roughness_and_bump(
    nt: bpy.types.NodeTree,
    bsdf: bpy.types.Node,
    base_roughness: float,
    rough_amp: float = 0.05,
    noise_scale: float = 180.0,
    bump_strength: float = 0.03,
    bevel_radius: float = 0.0,
) -> None:
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = noise_scale
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.6
    nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])

    map_r = nt.nodes.new("ShaderNodeMapRange")
    map_r.inputs["From Min"].default_value = 0.25
    map_r.inputs["From Max"].default_value = 0.75
    map_r.inputs["To Min"].default_value = max(0.02, base_roughness - rough_amp)
    map_r.inputs["To Max"].default_value = min(0.98, base_roughness + rough_amp)
    nt.links.new(noise.outputs["Fac"], map_r.inputs["Value"])
    nt.links.new(map_r.outputs["Result"], bsdf.inputs["Roughness"])

    bevel_node = None
    if bevel_radius > 0.0:
        bevel_node = nt.nodes.new("ShaderNodeBevel")
        bevel_node.samples = 4
        bevel_node.inputs["Radius"].default_value = bevel_radius

    if bump_strength > 0.0:
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = bump_strength
        bump.inputs["Distance"].default_value = 0.00025
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        if bevel_node is not None:
            nt.links.new(bevel_node.outputs["Normal"], bump.inputs["Normal"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    elif bevel_node is not None:
        nt.links.new(bevel_node.outputs["Normal"], bsdf.inputs["Normal"])


def _add_dual_beadblast_and_bevel(
    nt: bpy.types.NodeTree,
    bsdf: bpy.types.Node,
    base_roughness: float,
    rough_amp: float = 0.030,
    fine_scale: float = 2400.0,
    macro_scale: float = 180.0,
    bump_strength: float = 0.015,
    bevel_radius: float = 0.00018,
) -> None:
    """Dual-scale 180-grit glass-bead blast micro-roughness + ShaderNodeBevel machined chamfer glints."""
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")

    noise_fine = nt.nodes.new("ShaderNodeTexNoise")
    noise_fine.inputs["Scale"].default_value = fine_scale
    noise_fine.inputs["Detail"].default_value = 8.0
    noise_fine.inputs["Roughness"].default_value = 0.65
    nt.links.new(tex_coord.outputs["Object"], noise_fine.inputs["Vector"])

    noise_macro = nt.nodes.new("ShaderNodeTexNoise")
    noise_macro.inputs["Scale"].default_value = macro_scale
    noise_macro.inputs["Detail"].default_value = 4.0
    noise_macro.inputs["Roughness"].default_value = 0.50
    nt.links.new(tex_coord.outputs["Object"], noise_macro.inputs["Vector"])

    mix_r = nt.nodes.new("ShaderNodeMath")
    mix_r.operation = "MULTIPLY_ADD"
    mix_r.inputs[1].default_value = 0.35
    nt.links.new(noise_fine.outputs["Fac"], mix_r.inputs[0])
    nt.links.new(noise_macro.outputs["Fac"], mix_r.inputs[2])

    map_r = nt.nodes.new("ShaderNodeMapRange")
    map_r.inputs["From Min"].default_value = 0.35
    map_r.inputs["From Max"].default_value = 0.95
    map_r.inputs["To Min"].default_value = max(0.04, base_roughness - rough_amp)
    map_r.inputs["To Max"].default_value = min(0.95, base_roughness + rough_amp)
    nt.links.new(mix_r.outputs["Value"], map_r.inputs["Value"])
    nt.links.new(map_r.outputs["Result"], bsdf.inputs["Roughness"])

    bevel = nt.nodes.new("ShaderNodeBevel")
    bevel.samples = 4
    bevel.inputs["Radius"].default_value = bevel_radius

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = 0.00008
    nt.links.new(noise_fine.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bevel.outputs["Normal"], bump.inputs["Normal"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


def make_pbr_material(name: str, preset: str) -> bpy.types.Material:
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if preset == "pcb_soldermask":
        _set_input(bsdf, "Base Color", (0.009, 0.010, 0.013, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Coat Weight", 0.04)
        _set_input(bsdf, "Coat Roughness", 0.44)
        _set_input(bsdf, "Specular IOR Level", 0.34)
        _add_noise_roughness_and_bump(nt, bsdf, 0.62, 0.04, 280.0, 0.022)

    elif preset == "pcb_copper_mask":
        _set_input(bsdf, "Base Color", (0.020, 0.024, 0.030, 1.0))
        _set_input(bsdf, "Metallic", 0.16)
        _set_input(bsdf, "Coat Weight", 0.06)
        _set_input(bsdf, "Coat Roughness", 0.36)
        _add_noise_roughness_and_bump(nt, bsdf, 0.48, 0.03, 300.0, 0.015)

    elif preset == "enig_gold":
        _set_input(bsdf, "Base Color", (0.92, 0.73, 0.34, 1.0))
        _set_input(bsdf, "Metallic", 1.0)
        _add_noise_roughness_and_bump(nt, bsdf, 0.15, 0.03, 420.0, 0.010)

    elif preset == "copper":
        _set_input(bsdf, "Base Color", (0.88, 0.48, 0.26, 1.0))
        _set_input(bsdf, "Metallic", 1.0)
        _add_dual_beadblast_and_bevel(nt, bsdf, 0.20, 0.03, 1800.0, 180.0, 0.010, 0.00012)

    elif preset == "ic_black":
        _set_input(bsdf, "Base Color", (0.015, 0.016, 0.019, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Specular IOR Level", 0.35)
        _add_noise_roughness_and_bump(nt, bsdf, 0.56, 0.05, 550.0, 0.032)

    elif preset == "metal_silver":
        _set_input(bsdf, "Base Color", (0.82, 0.84, 0.87, 1.0))
        _set_input(bsdf, "Metallic", 1.0)
        _add_noise_roughness_and_bump(nt, bsdf, 0.18, 0.035, 340.0, 0.012)

    elif preset == "brushed_stainless":
        _set_input(bsdf, "Base Color", (0.66, 0.69, 0.72, 1.0))
        _set_input(bsdf, "Metallic", 0.98)
        _add_noise_roughness_and_bump(nt, bsdf, 0.25, 0.045, 520.0, 0.022)

    elif preset == "brown_zif":
        _set_input(bsdf, "Base Color", (0.14, 0.055, 0.025, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Coat Weight", 0.15)
        _set_input(bsdf, "Coat Roughness", 0.25)
        _add_noise_roughness_and_bump(nt, bsdf, 0.36, 0.04, 420.0, 0.015)

    elif preset == "optical_als_glass":
        _set_input(bsdf, "Base Color", (0.72, 0.88, 0.98, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.04)
        _set_input(bsdf, "IOR", 1.52)
        _set_input(bsdf, "Transmission Weight", 0.92)

    elif preset == "als_window_ir":
        # V3.1 Dark IR-pass smoked optical glass over U321 ALS (eliminates distracting bright white forehead dot!)
        _set_input(bsdf, "Base Color", (0.010, 0.012, 0.016, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.04)
        _set_input(bsdf, "IOR", 1.52)
        _set_input(bsdf, "Transmission Weight", 0.45)
        _set_input(bsdf, "Coat Weight", 0.35)
        _set_input(bsdf, "Coat Roughness", 0.05)

    elif preset == "led_silicone_dome":
        _set_input(bsdf, "Base Color", (0.98, 0.94, 0.80, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.12)
        _set_input(bsdf, "IOR", 1.43)
        _set_input(bsdf, "Transmission Weight", 0.55)
        _set_input(bsdf, "Subsurface Weight", 0.35)
        _set_input(bsdf, "Coat Weight", 0.55)
        _set_input(bsdf, "Coat Roughness", 0.06)

    elif preset == "ceramic_tan":
        _set_input(bsdf, "Base Color", (0.60, 0.44, 0.27, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Coat Weight", 0.25)
        _set_input(bsdf, "Coat Roughness", 0.18)
        _add_noise_roughness_and_bump(nt, bsdf, 0.34, 0.04, 400.0, 0.01)

    elif preset == "ferrite_dark":
        _set_input(bsdf, "Base Color", (0.085, 0.088, 0.095, 1.0))
        _set_input(bsdf, "Metallic", 0.15)
        _add_noise_roughness_and_bump(nt, bsdf, 0.46, 0.06, 480.0, 0.04)

    elif preset == "dark_polymer":
        _set_input(bsdf, "Base Color", (0.045, 0.048, 0.054, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _add_noise_roughness_and_bump(nt, bsdf, 0.44, 0.05, 360.0, 0.02)

    elif preset == "cream_polymer":
        # V3.1 Balanced off-white Omron G6K relays & JST housings (retains crisp 3D facet shading without clipping!)
        _set_input(bsdf, "Base Color", (0.70, 0.68, 0.63, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _add_noise_roughness_and_bump(nt, bsdf, 0.36, 0.04, 300.0, 0.012)

    elif preset == "al6061_anodized":
        # V3.2 EPZ TP35 Pro x Questyle M15i Bead-Blasted Dark-Graphite / Gunmetal-Titanium Anodized Al-6061
        # Dual-scale 180-grit bead blast + ShaderNodeBevel catching crisp 0.35 mm diamond-cut chamfer highlights!
        _set_input(bsdf, "Base Color", (0.145, 0.155, 0.172, 1.0))
        _set_input(bsdf, "Metallic", 0.96)
        _set_input(bsdf, "Anisotropic", 0.14)
        _set_input(bsdf, "Specular IOR Level", 0.62)
        _set_input(bsdf, "Coat Weight", 0.08)
        _set_input(bsdf, "Coat Roughness", 0.18)
        _add_dual_beadblast_and_bevel(
            nt, bsdf, base_roughness=0.24, rough_amp=0.028,
            fine_scale=2400.0, macro_scale=180.0, bump_strength=0.015, bevel_radius=0.00018,
        )

    elif preset == "rf_window_pc":
        # V3.6 Dual-sided AR-coated optical tempered glass (Gorilla Glass / sapphire-grade AR coating!)
        # Uses architectural thin-sheet Fresnel (Transparent + Glossy via LayerWeight) so the monolithic
        # Z=0.05..0.63 / 1.90 mm stepped glass has ZERO double-surface internal glare washout over the
        # underside obsidian frit or lower gold audio showcase, while retaining crisp crystal-clear glass glints!
        nt.nodes.remove(bsdf)

        lp = nt.nodes.new("ShaderNodeLightPath")
        math_or = nt.nodes.new("ShaderNodeMath")
        math_or.operation = "MAXIMUM"
        nt.links.new(lp.outputs["Is Shadow Ray"], math_or.inputs[0])
        nt.links.new(lp.outputs["Is Diffuse Ray"], math_or.inputs[1])

        transp = nt.nodes.new("ShaderNodeBsdfTransparent")
        transp.inputs["Color"].default_value = (0.985, 0.993, 0.998, 1.0)

        glossy = nt.nodes.new("ShaderNodeBsdfGlossy")
        glossy.inputs["Color"].default_value = (0.96, 0.985, 1.0, 1.0)
        glossy.inputs["Roughness"].default_value = 0.014

        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.055

        # Cap Fresnel reflection cleanly (AR-coated optical glass: ~2.5% normal -> ~14% grazing)
        cap = nt.nodes.new("ShaderNodeMapRange")
        cap.clamp = True
        cap.inputs["From Min"].default_value = 0.0
        cap.inputs["From Max"].default_value = 1.0
        cap.inputs["To Min"].default_value = 0.018
        cap.inputs["To Max"].default_value = 0.16
        nt.links.new(lw.outputs["Facing"], cap.inputs["Value"])

        glass_mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(cap.outputs["Result"], glass_mix.inputs["Fac"])
        nt.links.new(transp.outputs["BSDF"], glass_mix.inputs[1])
        nt.links.new(glossy.outputs["BSDF"], glass_mix.inputs[2])

        final_mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(math_or.outputs["Value"], final_mix.inputs["Fac"])
        nt.links.new(glass_mix.outputs["Shader"], final_mix.inputs[1])
        nt.links.new(transp.outputs["BSDF"], final_mix.inputs[2])
        nt.links.new(final_mix.outputs["Shader"], out.inputs["Surface"])

    elif preset == "rf_visor_crown":
        # V3.6 Exact NCVM / Cerakote RF-transparent dark-graphite coating matching bead-blasted anodized Al-6061!
        # Matches hue, value, and metallic/roughness BRDF under BOTH key light and grazing side light (ZERO two-tone band!)
        _set_input(bsdf, "Base Color", (0.140, 0.150, 0.166, 1.0))
        _set_input(bsdf, "Metallic", 0.92)
        _set_input(bsdf, "Anisotropic", 0.14)
        _set_input(bsdf, "Specular IOR Level", 0.60)
        _set_input(bsdf, "Coat Weight", 0.08)
        _set_input(bsdf, "Coat Roughness", 0.19)
        _add_dual_beadblast_and_bevel(
            nt, bsdf, base_roughness=0.25, rough_amp=0.026,
            fine_scale=2400.0, macro_scale=180.0, bump_strength=0.014, bevel_radius=0.00018,
        )

    elif preset == "rear_upper_frit":
        # V3.6 Deep matte obsidian-graphite underside ceramic frit on upper half of monolithic rear tempered glass
        # Low-specular ceramic ink beneath AR-coated outer glass -> rich deep obsidian-graphite monolith!
        _set_input(bsdf, "Base Color", (0.007, 0.008, 0.011, 1.0))
        _set_input(bsdf, "Metallic", 0.02)
        _set_input(bsdf, "Specular IOR Level", 0.16)
        _set_input(bsdf, "Coat Weight", 0.0)
        _add_noise_roughness_and_bump(nt, bsdf, 0.48, 0.025, 2400.0, 0.005, bevel_radius=0.00008)

    elif preset == "front_optical_mask":
        # V3.1 Matte anti-glare etched obsidian optical perimeter mask (zero harsh glare beside matte E-Ink!)
        _set_input(bsdf, "Base Color", (0.008, 0.009, 0.012, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Specular IOR Level", 0.28)
        _set_input(bsdf, "Coat Weight", 0.14)
        _set_input(bsdf, "Coat Roughness", 0.22)
        _set_input(bsdf, "Coat IOR", 1.48)
        _add_noise_roughness_and_bump(nt, bsdf, 0.28, 0.020, 1800.0, 0.006, bevel_radius=0.00010)

    elif preset == "battery_armor_al":
        # V3.1 Deep obsidian-anodized CNC 6061-T6 LiPo shield plate (paired with engraved nameplate UV map!)
        _set_input(bsdf, "Base Color", (0.018, 0.020, 0.025, 1.0))
        _set_input(bsdf, "Metallic", 0.92)
        _set_input(bsdf, "Anisotropic", 0.15)
        _set_input(bsdf, "Specular IOR Level", 0.56)
        _set_input(bsdf, "Coat Weight", 0.05)
        _set_input(bsdf, "Coat Roughness", 0.22)
        _add_dual_beadblast_and_bevel(
            nt, bsdf, base_roughness=0.26, rough_amp=0.028,
            fine_scale=2200.0, macro_scale=200.0, bump_strength=0.012, bevel_radius=0.00014,
        )

    elif preset == "button_al_silver":
        # Machined bright titanium-gunmetal contrast controls against dark-graphite rail
        _set_input(bsdf, "Base Color", (0.34, 0.36, 0.40, 1.0))
        _set_input(bsdf, "Metallic", 0.97)
        _set_input(bsdf, "Anisotropic", 0.12)
        _set_input(bsdf, "Coat Weight", 0.06)
        _set_input(bsdf, "Coat Roughness", 0.16)
        _add_dual_beadblast_and_bevel(
            nt, bsdf, base_roughness=0.18, rough_amp=0.025,
            fine_scale=2200.0, macro_scale=220.0, bump_strength=0.010, bevel_radius=0.00014,
        )

    elif preset == "oring_fluoroelastomer":
        # IP54/IPX4+ waterproof fluoroelastomer perimeter O-ring (subtle technical slate-teal for cutaway/exploded legibility)
        _set_input(bsdf, "Base Color", (0.03, 0.26, 0.32, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.48)
        _set_input(bsdf, "Specular IOR Level", 0.40)

    elif preset == "oring_dark_viton":
        # Sleek matte-charcoal Viton/FKM port & SIM-tray O-rings (zero distracting cyan peek inside exterior ports!)
        _set_input(bsdf, "Base Color", (0.016, 0.018, 0.022, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.50)
        _set_input(bsdf, "Specular IOR Level", 0.36)

    elif preset == "eptfe_vent":
        # Hydrophobic microporous white ePTFE acoustic vent membrane behind MK400 pinhole
        _set_input(bsdf, "Base Color", (0.90, 0.91, 0.92, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.78)

    elif preset == "status_led_amber":
        # Subtle Questyle M15i / EPZ TP35 Pro warm-amber Class-AB bias micro-LED glow
        _set_input(bsdf, "Base Color", (1.0, 0.52, 0.08, 1.0))
        _set_input(bsdf, "Emission Color", (1.0, 0.48, 0.08, 1.0))
        _set_input(bsdf, "Emission Strength", 12.0)
        _set_input(bsdf, "Roughness", 0.12)

    elif preset == "status_led_ice":
        # Subtle ice-white PCM/DSD lock micro-LED glow
        _set_input(bsdf, "Base Color", (0.72, 0.90, 1.0, 1.0))
        _set_input(bsdf, "Emission Color", (0.70, 0.90, 1.0, 1.0))
        _set_input(bsdf, "Emission Strength", 10.0)
        _set_input(bsdf, "Roughness", 0.12)

    elif preset == "stability_pad":
        # Matte obsidian anti-slip silicone rear corner micro-pads
        _set_input(bsdf, "Base Color", (0.006, 0.007, 0.009, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.72)
        _set_input(bsdf, "Specular IOR Level", 0.16)

    elif preset == "fpc_kapton":
        # Authentic DuPont Kapton polyimide flex PCB (J300 EPD / J301 Touch / J302 Frontlight)
        _set_input(bsdf, "Base Color", (0.62, 0.22, 0.015, 1.0))
        _set_input(bsdf, "Metallic", 0.14)
        _set_input(bsdf, "Roughness", 0.24)
        _set_input(bsdf, "Coat Weight", 0.55)
        _set_input(bsdf, "Coat Roughness", 0.12)

    elif preset == "ffc_white":
        # Satin-white polyester 15-pin 1.0 mm Wurth CSI-2 FFC ribbon (SC1223 -> J304)
        _set_input(bsdf, "Base Color", (0.86, 0.87, 0.89, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.30)
        _set_input(bsdf, "Coat Weight", 0.22)
        _set_input(bsdf, "Coat Roughness", 0.18)

    elif preset == "wire_red":
        _set_input(bsdf, "Base Color", (0.65, 0.035, 0.025, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.44)

    elif preset == "wire_yellow":
        _set_input(bsdf, "Base Color", (0.85, 0.62, 0.04, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.44)

    elif preset == "wire_white":
        _set_input(bsdf, "Base Color", (0.86, 0.86, 0.84, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.44)

    elif preset == "wire_black":
        _set_input(bsdf, "Base Color", (0.018, 0.020, 0.024, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.44)

    elif preset == "button_power_ti":
        _set_input(bsdf, "Base Color", (0.12, 0.13, 0.16, 1.0))
        _set_input(bsdf, "Metallic", 0.94)
        _set_input(bsdf, "Specular IOR Level", 0.58)
        _add_dual_beadblast_and_bevel(
            nt, bsdf, base_roughness=0.24, rough_amp=0.025,
            fine_scale=2000.0, macro_scale=200.0, bump_strength=0.012, bevel_radius=0.00012,
        )

    elif preset == "silicone_preload":
        _set_input(bsdf, "Base Color", (0.12, 0.13, 0.15, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.72)
        _set_input(bsdf, "Subsurface Weight", 0.08)

    elif preset == "button_shutter":
        _set_input(bsdf, "Base Color", (0.012, 0.014, 0.020, 1.0))
        _set_input(bsdf, "Metallic", 0.25)
        _set_input(bsdf, "Coat Weight", 0.85)
        _set_input(bsdf, "Coat Roughness", 0.08)
        _set_input(bsdf, "Coat IOR", 1.77)
        _add_noise_roughness_and_bump(nt, bsdf, 0.14, 0.02, 700.0, 0.008, bevel_radius=0.00012)

    elif preset == "fastener_ss":
        _set_input(bsdf, "Base Color", (0.80, 0.82, 0.85, 1.0))
        _set_input(bsdf, "Metallic", 1.0)
        _add_noise_roughness_and_bump(nt, bsdf, 0.20, 0.04, 480.0, 0.01)

    elif preset == "fastener_ti":
        # V3.1 Subtle dark PVD gunmetal-titanium rear Torx T6 screws (zero stark silver bullseyes!)
        _set_input(bsdf, "Base Color", (0.11, 0.12, 0.14, 1.0))
        _set_input(bsdf, "Metallic", 0.96)
        _add_noise_roughness_and_bump(nt, bsdf, 0.24, 0.03, 520.0, 0.01)

    elif preset == "fastener_peek":
        # V3.1 Non-conductive Victrex PEEK RF-zone M2.5 screws (MH1/MH2 — zero metal near antennas!)
        _set_input(bsdf, "Base Color", (0.56, 0.42, 0.23, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Coat Weight", 0.18)
        _set_input(bsdf, "Coat Roughness", 0.28)
        _add_noise_roughness_and_bump(nt, bsdf, 0.34, 0.04, 420.0, 0.012)

    elif preset == "battery_lipo":
        _set_input(bsdf, "Base Color", (0.045, 0.048, 0.055, 1.0))
        _set_input(bsdf, "Metallic", 0.25)
        _add_noise_roughness_and_bump(nt, bsdf, 0.42, 0.05, 320.0, 0.025)

    elif preset == "tim_pad":
        _set_input(bsdf, "Base Color", (0.20, 0.46, 0.66, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.58)
        _set_input(bsdf, "Subsurface Weight", 0.18)

    elif preset == "poron_gasket":
        _set_input(bsdf, "Base Color", (0.035, 0.038, 0.044, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Specular IOR Level", 0.20)
        _add_noise_roughness_and_bump(nt, bsdf, 0.80, 0.05, 950.0, 0.05)

    elif preset == "kapton_foam_barrier":
        _set_input(bsdf, "Base Color", (0.68, 0.34, 0.03, 1.0))
        _set_input(bsdf, "Metallic", 0.08)
        _set_input(bsdf, "Specular IOR Level", 0.55)
        _set_input(bsdf, "Coat Weight", 0.65)
        _set_input(bsdf, "Coat Roughness", 0.14)
        _add_noise_roughness_and_bump(nt, bsdf, 0.28, 0.05, 520.0, 0.025)

    elif preset == "cover_glass":
        _set_input(bsdf, "Base Color", (0.985, 0.992, 1.0, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.12)
        _set_input(bsdf, "IOR", 1.48)
        _set_input(bsdf, "Specular IOR Level", 0.22)
        _set_input(bsdf, "Transmission Weight", 0.96)

        lp = nt.nodes.new("ShaderNodeLightPath")
        math_or = nt.nodes.new("ShaderNodeMath")
        math_or.operation = "MAXIMUM"
        nt.links.new(lp.outputs["Is Shadow Ray"], math_or.inputs[0])
        nt.links.new(lp.outputs["Is Diffuse Ray"], math_or.inputs[1])

        transp = nt.nodes.new("ShaderNodeBsdfTransparent")
        transp.inputs["Color"].default_value = (0.99, 0.99, 0.99, 1.0)
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(math_or.outputs["Value"], mix.inputs["Fac"])
        nt.links.new(bsdf.outputs["BSDF"], mix.inputs[1])
        nt.links.new(transp.outputs["BSDF"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    elif preset == "camera_barrel":
        # Minimalist iPhone 17e anodized gunmetal circular lens ring w/ crisp diamond-cut bevel highlight
        _set_input(bsdf, "Base Color", (0.17, 0.18, 0.21, 1.0))
        _set_input(bsdf, "Metallic", 0.97)
        _set_input(bsdf, "Anisotropic", 0.16)
        _set_input(bsdf, "Specular IOR Level", 0.65)
        _set_input(bsdf, "Coat Weight", 0.08)
        _set_input(bsdf, "Coat Roughness", 0.14)
        _add_dual_beadblast_and_bevel(
            nt, bsdf, base_roughness=0.17, rough_amp=0.022,
            fine_scale=2400.0, macro_scale=220.0, bump_strength=0.010, bevel_radius=0.00014,
        )

    elif preset == "camera_inner_pupil":
        # Ultra-matte optical baffle black behind sapphire glass for authentic Leica lens depth
        _set_input(bsdf, "Base Color", (0.002, 0.002, 0.003, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.85)
        _set_input(bsdf, "Specular IOR Level", 0.06)

    elif preset == "camera_accent_gold":
        _set_input(bsdf, "Base Color", (0.86, 0.68, 0.34, 1.0))
        _set_input(bsdf, "Metallic", 0.99)
        _set_input(bsdf, "Anisotropic", 0.18)
        _add_dual_beadblast_and_bevel(
            nt, bsdf, base_roughness=0.16, rough_amp=0.022,
            fine_scale=2600.0, macro_scale=240.0, bump_strength=0.008, bevel_radius=0.00010,
        )

    elif preset == "camera_optic":
        # V3.1 True multi-coated Leica sapphire optical glass (Transmission=0.92 + blue AR Coat Tint over dark pupil!)
        _set_input(bsdf, "Base Color", (0.001, 0.002, 0.004, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.012)
        _set_input(bsdf, "IOR", 1.77)
        _set_input(bsdf, "Transmission Weight", 0.92)
        _set_input(bsdf, "Coat Weight", 0.85)
        _set_input(bsdf, "Coat Roughness", 0.015)
        _set_input(bsdf, "Coat IOR", 1.55)
        _set_input(bsdf, "Coat Tint", (0.35, 0.55, 1.0, 1.0))

        lp = nt.nodes.new("ShaderNodeLightPath")
        transp = nt.nodes.new("ShaderNodeBsdfTransparent")
        transp.inputs["Color"].default_value = (0.96, 0.98, 1.0, 1.0)
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(lp.outputs["Is Shadow Ray"], mix.inputs["Fac"])
        nt.links.new(bsdf.outputs["BSDF"], mix.inputs[1])
        nt.links.new(transp.outputs["BSDF"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    elif preset == "flash_diffuser":
        _set_input(bsdf, "Base Color", (0.94, 0.88, 0.74, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.34)
        _set_input(bsdf, "Transmission Weight", 0.65)
        _set_input(bsdf, "Subsurface Weight", 0.25)
        _set_input(bsdf, "Emission Color", (1.0, 0.90, 0.72, 1.0))
        _set_input(bsdf, "Emission Strength", 0.10)

    else:
        _set_input(bsdf, "Base Color", (0.45, 0.45, 0.48, 1.0))
        _set_input(bsdf, "Roughness", 0.4)

    return mat


def apply_battery_armor_nameplate(obj: bpy.types.Object, nameplate_png: Path) -> bool:
    """Project subtle laser-etched audiophile nameplate texture onto rear (-Z) face of 18_battery_armor_plate."""
    if not nameplate_png.exists():
        return False
    mesh = obj.data
    verts = mesh.vertices
    if not verts:
        return False

    # Bound strictly to the central 86 x 52 mm nameplate panel centered at BATT_CX=+2.0 mm, BATT_CY=-4.0 mm!
    zs = [v.co.z for v in verts]
    cx, cy = 0.002, -0.004
    zmin = min(zs)
    hw, hh = 0.043, 0.026  # 86 x 52 mm in meters

    uv_layer = mesh.uv_layers.active or mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        for loop_idx in poly.loop_indices:
            v = verts[mesh.loops[loop_idx].vertex_index].co
            # Rear view has Ry(180): +X on rear view corresponds to -X in CAD -> flip U so text reads left-to-right!
            u = 0.5 - (v.x - cx) / (2.0 * hw)
            vc = 0.5 + (v.y - cy) / (2.0 * hh)
            uv_layer.data[loop_idx].uv = (u, vc)

    mat = bpy.data.materials.new("Mat_Battery_Armor_Engraved")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    uv = nt.nodes.new("ShaderNodeTexCoord")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = _load_packed_image(nameplate_png, nameplate_png.name, "Non-Color")
    tex.extension = "CLIP"
    nt.links.new(uv.outputs["UV"], tex.inputs["Vector"])

    # Mix deep obsidian anodized base (0.014, 0.016, 0.020) with crisp matte laser-ablated satin champagne-silver lettering!
    # Note: In Blender 4.x ShaderNodeMix(data_type='RGBA'), inputs[0]=Factor, inputs[6]=Color A, inputs[7]=Color B, outputs[2]=Result!
    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.inputs[6].default_value = (0.012, 0.014, 0.018, 1.0)
    mix_col.inputs[7].default_value = (0.95, 0.90, 0.78, 1.0)
    nt.links.new(tex.outputs["Color"], mix_col.inputs[0])
    nt.links.new(mix_col.outputs[2], bsdf.inputs["Base Color"])

    map_m = nt.nodes.new("ShaderNodeMapRange")
    map_m.inputs["To Min"].default_value = 0.90
    map_m.inputs["To Max"].default_value = 0.08
    nt.links.new(tex.outputs["Color"], map_m.inputs["Value"])
    nt.links.new(map_m.outputs["Result"], bsdf.inputs["Metallic"])

    map_r = nt.nodes.new("ShaderNodeMapRange")
    map_r.inputs["To Min"].default_value = 0.25
    map_r.inputs["To Max"].default_value = 0.55
    nt.links.new(tex.outputs["Color"], map_r.inputs["Value"])
    nt.links.new(map_r.outputs["Result"], bsdf.inputs["Roughness"])

    # Subtle ambient sheen lift strictly on laser-etched pixels so typography gleams cleanly through clear AR glass!
    _set_input(bsdf, "Emission Color", (0.95, 0.90, 0.78, 1.0))
    map_e = nt.nodes.new("ShaderNodeMapRange")
    map_e.inputs["To Min"].default_value = 0.0
    map_e.inputs["To Max"].default_value = 0.28
    nt.links.new(tex.outputs["Color"], map_e.inputs["Value"])
    nt.links.new(map_e.outputs["Result"], bsdf.inputs["Emission Strength"])

    _set_input(bsdf, "Anisotropic", 0.14)
    _set_input(bsdf, "Coat Weight", 0.05)
    _set_input(bsdf, "Coat Roughness", 0.22)

    bevel = nt.nodes.new("ShaderNodeBevel")
    bevel.samples = 4
    bevel.inputs["Radius"].default_value = 0.00014
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.06
    bump.inputs["Distance"].default_value = 0.00008
    bump.invert = True
    nt.links.new(tex.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bevel.outputs["Normal"], bump.inputs["Normal"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    if not mesh.materials:
        mesh.materials.append(make_pbr_material("Mat_battery_armor_base", "battery_armor_al"))
    slot_eng = len(mesh.materials)
    mesh.materials.append(mat)
    for poly in mesh.polygons:
        if poly.normal.z < -0.8 and poly.center.z < zmin + 0.00015:
            poly.material_index = slot_eng
        else:
            poly.material_index = 0
    mesh.update()
    return True


def make_eink_screen_material(
    name: str,
    image_path: Path,
    emission_strength: float = 0.22,
) -> bpy.types.Material:
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex = nt.nodes.new("ShaderNodeTexImage")
    img = bpy.data.images.load(str(image_path), check_existing=True)
    img.pack()
    img.filepath = "//assets/eink_screen_ui.png"
    tex.image = img
    tex.extension = "CLIP"

    uv = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(uv.outputs["UV"], tex.inputs["Vector"])

    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if bsdf.inputs.get("Emission Color") is not None:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    _set_input(bsdf, "Emission Strength", emission_strength)
    _set_input(bsdf, "Metallic", 0.0)
    _set_input(bsdf, "Roughness", 0.45)
    _set_input(bsdf, "Specular IOR Level", 0.22)
    _set_input(bsdf, "Coat Weight", 0.14)
    _set_input(bsdf, "Coat Roughness", 0.14)
    return mat


def _load_packed_image(image_path: Path, rel_name: str, colorspace: str = "sRGB") -> bpy.types.Image:
    img = bpy.data.images.load(str(image_path), check_existing=True)
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    img.pack()
    img.filepath = f"//assets/pcb_tex/{rel_name}"
    return img


def make_textured_pcb_material(
    name: str,
    tex_dir: Path,
    side: str,
) -> bpy.types.Material:
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    uv = nt.nodes.new("ShaderNodeTexCoord")

    albedo_p = tex_dir / f"pcb_{side}_albedo.png"
    metal_p = tex_dir / f"pcb_{side}_metal.png"
    rough_p = tex_dir / f"pcb_{side}_rough.png"
    bump_p = tex_dir / f"pcb_{side}_bump.png"

    tex_alb = nt.nodes.new("ShaderNodeTexImage")
    tex_alb.image = _load_packed_image(albedo_p, albedo_p.name, "sRGB")
    tex_alb.extension = "EXTEND"
    nt.links.new(uv.outputs["UV"], tex_alb.inputs["Vector"])
    nt.links.new(tex_alb.outputs["Color"], bsdf.inputs["Base Color"])

    if metal_p.exists():
        tex_met = nt.nodes.new("ShaderNodeTexImage")
        tex_met.image = _load_packed_image(metal_p, metal_p.name, "Non-Color")
        tex_met.extension = "EXTEND"
        nt.links.new(uv.outputs["UV"], tex_met.inputs["Vector"])
        nt.links.new(tex_met.outputs["Color"], bsdf.inputs["Metallic"])

    if rough_p.exists():
        tex_rgh = nt.nodes.new("ShaderNodeTexImage")
        tex_rgh.image = _load_packed_image(rough_p, rough_p.name, "Non-Color")
        tex_rgh.extension = "EXTEND"
        nt.links.new(uv.outputs["UV"], tex_rgh.inputs["Vector"])
        nt.links.new(tex_rgh.outputs["Color"], bsdf.inputs["Roughness"])

    if bump_p.exists():
        tex_bmp = nt.nodes.new("ShaderNodeTexImage")
        tex_bmp.image = _load_packed_image(bump_p, bump_p.name, "Non-Color")
        tex_bmp.extension = "EXTEND"
        nt.links.new(uv.outputs["UV"], tex_bmp.inputs["Vector"])
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.24
        bump.inputs["Distance"].default_value = 0.00009
        nt.links.new(tex_bmp.outputs["Color"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    _set_input(bsdf, "Coat Weight", 0.05)
    _set_input(bsdf, "Coat Roughness", 0.40)
    _set_input(bsdf, "Specular IOR Level", 0.36)
    return mat


def apply_pcb_textures_to_substrate(
    obj: bpy.types.Object,
    tex_dir: Path,
) -> bool:
    top_alb = tex_dir / "pcb_top_albedo.png"
    bot_alb = tex_dir / "pcb_bottom_albedo.png"
    if not (top_alb.exists() and bot_alb.exists()):
        return False

    mesh = obj.data
    verts = mesh.vertices
    if not verts:
        return False

    xs = [v.co.x for v in verts]
    ys = [v.co.y for v in verts]
    zs = [v.co.z for v in verts]
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = min(ys), max(ys)
    zmin, zmax = min(zs), max(zs)
    dx = max(xmax - xmin, 1e-6)
    dy = max(ymax - ymin, 1e-6)
    zmid = 0.5 * (zmin + zmax)

    uv_layer = mesh.uv_layers.active or mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        for loop_idx in poly.loop_indices:
            v = verts[mesh.loops[loop_idx].vertex_index].co
            u = (v.x - xmin) / dx
            v_coord = (v.y - ymin) / dy
            uv_layer.data[loop_idx].uv = (u, v_coord)

    mat_top = make_textured_pcb_material("Mat_PCB_Top_Textured", tex_dir, "top")
    mat_bot = make_textured_pcb_material("Mat_PCB_Bottom_Textured", tex_dir, "bottom")
    if not mesh.materials:
        mesh.materials.append(make_pbr_material("Mat_pcb_soldermask", "pcb_soldermask"))
    slot_top = len(mesh.materials)
    mesh.materials.append(mat_top)
    slot_bot = len(mesh.materials)
    mesh.materials.append(mat_bot)

    for poly in mesh.polygons:
        nz = poly.normal.z
        cz = poly.center.z
        if nz > 0.5 and cz > zmid:
            poly.material_index = slot_top
        elif nz < -0.5 and cz < zmid:
            poly.material_index = slot_bot
        else:
            poly.material_index = 0

    mesh.update()
    return True


def build_cyclorama_floor(
    center_xy: tuple[float, float],
    floor_z: float,
    size: float = 1.4,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new("StudioCycloramaMesh")
    obj = bpy.data.objects.new("StudioCyclorama", mesh)
    bpy.context.collection.objects.link(obj)

    cx, cy = center_xy
    half_w = size * 0.85
    y_front = cy - size * 0.55
    y_curve_start = cy + size * 0.25
    radius = size * 0.35
    segs_curve = 20

    profile_yz = [(y_front, floor_z), (y_curve_start, floor_z)]
    for i in range(1, segs_curve + 1):
        ang = (math.pi / 2.0) * (i / segs_curve)
        py = y_curve_start + radius * math.sin(ang)
        pz = floor_z + radius * (1.0 - math.cos(ang))
        profile_yz.append((py, pz))
    profile_yz.append((y_curve_start + radius, floor_z + radius + size * 0.5))

    nx = 2
    verts = []
    faces = []
    xs = [cx - half_w, cx + half_w]
    for py, pz in profile_yz:
        for px in xs:
            verts.append((px, py, pz))
    for j in range(len(profile_yz) - 1):
        i0 = j * nx
        i1 = i0 + 1
        i2 = i0 + nx + 1
        i3 = i0 + nx
        faces.append((i0, i1, i2, i3))

    mesh.from_pydata(verts, [], faces)
    mesh.update()
    for p in mesh.polygons:
        p.use_smooth = True

    mat = bpy.data.materials.new("CycloramaMat")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    _set_input(bsdf, "Base Color", (0.052, 0.056, 0.064, 1.0))
    _set_input(bsdf, "Roughness", 0.36)
    _set_input(bsdf, "Specular IOR Level", 0.38)
    obj.data.materials.append(mat)
    return obj


def setup_studio_lighting(
    target: mathutils.Vector,
    scale: float = 1.0,
) -> None:
    """3-point softbox lighting rig (warm key, cool fill, crisp rim) + procedural studio softbox dome."""
    world = bpy.data.worlds.new("StudioWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    w_out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.60

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "B_SPLINE"
    el0 = ramp.color_ramp.elements[0]
    el0.position = 0.0
    el0.color = (0.022, 0.025, 0.032, 1.0)
    el1 = ramp.color_ramp.elements[1]
    el1.position = 0.42
    el1.color = (0.16, 0.18, 0.22, 1.0)
    el2 = ramp.color_ramp.elements.new(0.56)
    el2.color = (0.26, 0.28, 0.32, 1.0)
    el3 = ramp.color_ramp.elements.new(0.75)
    el3.color = (0.08, 0.09, 0.11, 1.0)
    el4 = ramp.color_ramp.elements.new(1.0)
    el4.color = (0.13, 0.14, 0.17, 1.0)

    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], w_out.inputs["Surface"])

    def add_area_light(
        name: str,
        loc: tuple[float, float, float],
        energy: float,
        size_x: float,
        size_y: float,
        color: tuple[float, float, float],
    ) -> None:
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy * (scale ** 2)
        ldata.shape = "RECTANGLE"
        ldata.size = size_x * scale
        ldata.size_y = size_y * scale
        ldata.color = color
        lobj = bpy.data.objects.new(name, ldata)
        bpy.context.collection.objects.link(lobj)
        lobj.location = (
            target.x + loc[0] * scale,
            target.y + loc[1] * scale,
            target.z + loc[2] * scale,
        )
        direction = target - lobj.location
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    add_area_light(
        "KeySoftbox",
        loc=(-0.46, -0.34, 0.44),
        energy=12.0,
        size_x=0.40,
        size_y=0.30,
        color=(1.0, 0.95, 0.89),
    )
    add_area_light(
        "FillSoftbox",
        loc=(0.50, -0.26, 0.24),
        energy=5.8,
        size_x=0.46,
        size_y=0.36,
        color=(0.86, 0.92, 1.0),
    )
    add_area_light(
        "RimLight",
        loc=(0.24, 0.48, 0.36),
        energy=14.0,
        size_x=0.44,
        size_y=0.15,
        color=(0.98, 0.99, 1.0),
    )


def create_camera_looking_at(
    name: str,
    location: tuple[float, float, float],
    target: mathutils.Vector,
    lens_mm: float = 55.0,
    dof_fstop: float | None = 16.0,
) -> bpy.types.Object:
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens_mm
    cam_data.clip_start = 0.005
    cam_data.clip_end = 50.0
    if dof_fstop is not None and dof_fstop > 0:
        cam_data.dof.use_dof = True
        cam_data.dof.aperture_fstop = dof_fstop
        cam_data.dof.focus_distance = (mathutils.Vector(location) - target).length
    else:
        cam_data.dof.use_dof = False

    cam_obj = bpy.data.objects.new(name, cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = location

    empty = bpy.data.objects.new(f"{name}_Target", None)
    bpy.context.collection.objects.link(empty)
    empty.location = target

    track = cam_obj.constraints.new(type="TRACK_TO")
    track.target = empty
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"
    return cam_obj


def import_stl_object(
    filepath: Path,
    name: str,
    scale_factor: float = 0.001,
    material: bpy.types.Material | None = None,
    smooth_angle_deg: float = 35.0,
) -> bpy.types.Object:
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.wm.stl_import(filepath=str(filepath), global_scale=scale_factor)
    obj = bpy.context.active_object
    obj.name = name

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    if material is not None:
        if obj.data.materials:
            obj.data.materials[0] = material
        else:
            obj.data.materials.append(material)
    try:
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(smooth_angle_deg))
    except Exception:
        for p in obj.data.polygons:
            p.use_smooth = True
    return obj


def compute_objects_bbox(objs: Iterable[bpy.types.Object]) -> tuple[mathutils.Vector, mathutils.Vector]:
    bmin = mathutils.Vector((1e9, 1e9, 1e9))
    bmax = mathutils.Vector((-1e9, -1e9, -1e9))
    for obj in objs:
        for corner in obj.bound_box:
            w = obj.matrix_world @ mathutils.Vector(corner)
            bmin.x = min(bmin.x, w.x)
            bmin.y = min(bmin.y, w.y)
            bmin.z = min(bmin.z, w.z)
            bmax.x = max(bmax.x, w.x)
            bmax.y = max(bmax.y, w.y)
            bmax.z = max(bmax.z, w.z)
    return bmin, bmax
