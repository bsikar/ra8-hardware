"""Shared Blender 4.5.9 LTS Cycles + OpenImageDenoise studio scene & PBR helpers."""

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
    # Try enabling GPU (CUDA / OPTIX / HIP / ONEAPI) if present, else CPU cleanly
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
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    if hasattr(scene.cycles, "denoising_input_passes"):
        scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 6
    scene.cycles.transparent_max_bounces = 6
    scene.cycles.sample_clamp_indirect = 8.0

    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.use_persistent_data = True

    # AgX tone mapping for realistic studio highlights
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
        scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = -0.35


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
) -> None:
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = noise_scale
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.6
    nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])

    # Roughness variation around base_roughness
    map_r = nt.nodes.new("ShaderNodeMapRange")
    map_r.inputs["From Min"].default_value = 0.25
    map_r.inputs["From Max"].default_value = 0.75
    map_r.inputs["To Min"].default_value = max(0.02, base_roughness - rough_amp)
    map_r.inputs["To Max"].default_value = min(0.98, base_roughness + rough_amp)
    nt.links.new(noise.outputs["Fac"], map_r.inputs["Value"])
    nt.links.new(map_r.outputs["Result"], bsdf.inputs["Roughness"])

    if bump_strength > 0.0:
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = bump_strength
        bump.inputs["Distance"].default_value = 0.0004
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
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
        # V2.6 Matte-Black (#141619) soldermask with velvety ~0.65 micro-roughness
        _set_input(bsdf, "Base Color", (0.008, 0.009, 0.011, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Coat Weight", 0.03)
        _set_input(bsdf, "Coat Roughness", 0.48)
        _set_input(bsdf, "Specular IOR Level", 0.30)
        _add_noise_roughness_and_bump(nt, bsdf, 0.65, 0.04, 280.0, 0.025)

    elif preset == "pcb_copper_mask":
        # Copper traces visible beneath matte-black soldermask
        _set_input(bsdf, "Base Color", (0.018, 0.021, 0.026, 1.0))
        _set_input(bsdf, "Metallic", 0.14)
        _set_input(bsdf, "Coat Weight", 0.06)
        _set_input(bsdf, "Coat Roughness", 0.38)
        _add_noise_roughness_and_bump(nt, bsdf, 0.50, 0.03, 300.0, 0.015)

    elif preset == "enig_gold":
        _set_input(bsdf, "Base Color", (0.85, 0.69, 0.33, 1.0))
        _set_input(bsdf, "Metallic", 1.0)
        _add_noise_roughness_and_bump(nt, bsdf, 0.18, 0.035, 420.0, 0.012)

    elif preset == "copper":
        _set_input(bsdf, "Base Color", (0.85, 0.45, 0.25, 1.0))
        _set_input(bsdf, "Metallic", 1.0)
        _add_noise_roughness_and_bump(nt, bsdf, 0.22, 0.04, 380.0, 0.015)

    elif preset == "ic_black":
        # Matte laser-etched IC epoxy package
        _set_input(bsdf, "Base Color", (0.012, 0.013, 0.015, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Specular IOR Level", 0.32)
        _add_noise_roughness_and_bump(nt, bsdf, 0.58, 0.05, 550.0, 0.035)

    elif preset == "metal_silver":
        _set_input(bsdf, "Base Color", (0.80, 0.82, 0.85, 1.0))
        _set_input(bsdf, "Metallic", 1.0)
        _add_noise_roughness_and_bump(nt, bsdf, 0.20, 0.04, 340.0, 0.015)

    elif preset == "brushed_stainless":
        # Brushed stainless EMI shield cans, USB-C shell, microSD cage, XTAL lids
        _set_input(bsdf, "Base Color", (0.62, 0.65, 0.68, 1.0))
        _set_input(bsdf, "Metallic", 0.98)
        _add_noise_roughness_and_bump(nt, bsdf, 0.28, 0.05, 520.0, 0.025)

    elif preset == "brown_zif":
        # Hirose FH34S/FH34SRJ dark chestnut brown ZIF actuator flip-locks
        _set_input(bsdf, "Base Color", (0.14, 0.055, 0.025, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Coat Weight", 0.15)
        _set_input(bsdf, "Coat Roughness", 0.25)
        _add_noise_roughness_and_bump(nt, bsdf, 0.36, 0.04, 420.0, 0.015)

    elif preset == "optical_als_glass":
        # Optically clear pale blue-tinted glass package (U321 OPT4001 ALS)
        _set_input(bsdf, "Base Color", (0.72, 0.88, 0.98, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.04)
        _set_input(bsdf, "IOR", 1.52)
        _set_input(bsdf, "Transmission Weight", 0.92)

    elif preset == "led_silicone_dome":
        # D306 Cree High-CRI warm-white silicone optical LED dome
        _set_input(bsdf, "Base Color", (0.98, 0.94, 0.80, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.12)
        _set_input(bsdf, "IOR", 1.43)
        _set_input(bsdf, "Transmission Weight", 0.55)
        _set_input(bsdf, "Subsurface Weight", 0.35)
        _set_input(bsdf, "Coat Weight", 0.55)
        _set_input(bsdf, "Coat Roughness", 0.06)

    elif preset == "ceramic_tan":
        _set_input(bsdf, "Base Color", (0.58, 0.43, 0.26, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Coat Weight", 0.25)
        _set_input(bsdf, "Coat Roughness", 0.18)
        _add_noise_roughness_and_bump(nt, bsdf, 0.34, 0.04, 400.0, 0.01)

    elif preset == "ferrite_dark":
        _set_input(bsdf, "Base Color", (0.075, 0.078, 0.085, 1.0))
        _set_input(bsdf, "Metallic", 0.15)
        _add_noise_roughness_and_bump(nt, bsdf, 0.48, 0.06, 480.0, 0.04)

    elif preset == "dark_polymer":
        _set_input(bsdf, "Base Color", (0.055, 0.058, 0.064, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _add_noise_roughness_and_bump(nt, bsdf, 0.44, 0.05, 360.0, 0.02)

    elif preset == "cream_polymer":
        _set_input(bsdf, "Base Color", (0.78, 0.76, 0.70, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _add_noise_roughness_and_bump(nt, bsdf, 0.38, 0.04, 300.0, 0.015)

    elif preset == "al6061_anodized":
        # V2.6 Bead-blasted satin silver anodized 6061-T6 aluminum unibody & front bezel
        _set_input(bsdf, "Base Color", (0.64, 0.66, 0.69, 1.0))
        _set_input(bsdf, "Metallic", 0.95)
        _set_input(bsdf, "Specular IOR Level", 0.60)
        _add_noise_roughness_and_bump(nt, bsdf, 0.26, 0.035, 760.0, 0.020)

    elif preset == "rf_window_pc":
        # V2.6 Questyle Sigma vapor-polished crystal-clear CNC PMMA rear window & top RF crown (IOR=1.49, T=0.98)
        # Uses architectural shadow-ray transparency so softboxes illuminate the Matte-Black + ENIG-Gold PCB crisply!
        _set_input(bsdf, "Base Color", (0.985, 0.992, 1.0, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.015)
        _set_input(bsdf, "IOR", 1.49)
        _set_input(bsdf, "Specular IOR Level", 0.55)
        _set_input(bsdf, "Transmission Weight", 0.98)
        _set_input(bsdf, "Coat Weight", 0.25)
        _set_input(bsdf, "Coat Roughness", 0.01)

        lp = nt.nodes.new("ShaderNodeLightPath")
        transp = nt.nodes.new("ShaderNodeBsdfTransparent")
        transp.inputs["Color"].default_value = (0.97, 0.98, 0.99, 1.0)
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(lp.outputs["Is Shadow Ray"], mix.inputs["Fac"])
        nt.links.new(bsdf.outputs["BSDF"], mix.inputs[1])
        nt.links.new(transp.outputs["BSDF"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    elif preset == "battery_armor_al":
        # V2.6 Bead-blasted dark-anodized CNC 6061-T6 aluminum LiPo foil shield plate (18_battery_armor_plate)
        _set_input(bsdf, "Base Color", (0.048, 0.052, 0.058, 1.0))
        _set_input(bsdf, "Metallic", 0.92)
        _set_input(bsdf, "Specular IOR Level", 0.55)
        _add_noise_roughness_and_bump(nt, bsdf, 0.29, 0.04, 720.0, 0.022)

    elif preset == "button_al_silver":
        # Flagship CNC bead-blasted satin silver 6061-T6 aluminum blind-tactile DAP buttons
        _set_input(bsdf, "Base Color", (0.72, 0.74, 0.77, 1.0))
        _set_input(bsdf, "Metallic", 0.97)
        _add_noise_roughness_and_bump(nt, bsdf, 0.20, 0.025, 680.0, 0.012)

    elif preset == "silicone_preload":
        # Shore 40A matte charcoal silicone anti-rattle button preload strip (17_button_preload_gasket)
        _set_input(bsdf, "Base Color", (0.12, 0.13, 0.15, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.72)
        _set_input(bsdf, "Subsurface Weight", 0.08)

    elif preset == "bezel_obsidian":
        # Satin obsidian front bezel
        _set_input(bsdf, "Base Color", (0.016, 0.017, 0.020, 1.0))
        _set_input(bsdf, "Metallic", 0.10)
        _set_input(bsdf, "Coat Weight", 0.16)
        _set_input(bsdf, "Coat Roughness", 0.26)
        _add_noise_roughness_and_bump(nt, bsdf, 0.38, 0.04, 520.0, 0.02)

    elif preset == "button_anodized":
        # Dark titanium-anodized machined tactile buttons
        _set_input(bsdf, "Base Color", (0.16, 0.17, 0.19, 1.0))
        _set_input(bsdf, "Metallic", 0.95)
        _add_noise_roughness_and_bump(nt, bsdf, 0.24, 0.03, 600.0, 0.015)

    elif preset == "button_shutter":
        # Glossy obsidian-sapphire Camera Control / Photo Shutter pill cap (iPhone-style)
        _set_input(bsdf, "Base Color", (0.015, 0.018, 0.025, 1.0))
        _set_input(bsdf, "Metallic", 0.25)
        _set_input(bsdf, "Coat Weight", 0.85)
        _set_input(bsdf, "Coat Roughness", 0.08)
        _set_input(bsdf, "Coat IOR", 1.77)
        _add_noise_roughness_and_bump(nt, bsdf, 0.14, 0.02, 700.0, 0.008)

    elif preset == "fastener_ss":
        # Stainless steel M2.5/M2.0 screws
        _set_input(bsdf, "Base Color", (0.82, 0.84, 0.86, 1.0))
        _set_input(bsdf, "Metallic", 1.0)
        _add_noise_roughness_and_bump(nt, bsdf, 0.20, 0.04, 480.0, 0.01)

    elif preset == "battery_lipo":
        # Matte dark-charcoal LiPo pouch cell wrap
        _set_input(bsdf, "Base Color", (0.045, 0.048, 0.055, 1.0))
        _set_input(bsdf, "Metallic", 0.25)
        _add_noise_roughness_and_bump(nt, bsdf, 0.42, 0.05, 320.0, 0.025)

    elif preset == "tim_pad":
        # Soft slate-blue silicone TIM thermal pad
        _set_input(bsdf, "Base Color", (0.20, 0.44, 0.62, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.62)
        _set_input(bsdf, "Subsurface Weight", 0.15)

    elif preset == "poron_gasket":
        # Closed-cell matte charcoal Poron acoustic seal gasket (MK400 MEMS mic)
        _set_input(bsdf, "Base Color", (0.04, 0.042, 0.048, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Specular IOR Level", 0.22)
        _add_noise_roughness_and_bump(nt, bsdf, 0.78, 0.06, 950.0, 0.05)

    elif preset == "kapton_foam_barrier":
        # Safety #9 0.8 mm Kapton polyimide + Poron XRD battery puncture/swell barrier
        _set_input(bsdf, "Base Color", (0.68, 0.34, 0.03, 1.0))
        _set_input(bsdf, "Metallic", 0.08)
        _set_input(bsdf, "Specular IOR Level", 0.55)
        _set_input(bsdf, "Coat Weight", 0.65)
        _set_input(bsdf, "Coat Roughness", 0.14)
        _add_noise_roughness_and_bump(nt, bsdf, 0.28, 0.05, 520.0, 0.025)

    elif preset == "cover_glass":
        # Anti-glare matte-etched optical cover glass over E-Ink
        _set_input(bsdf, "Base Color", (0.98, 0.99, 1.0, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.14)
        _set_input(bsdf, "IOR", 1.48)
        _set_input(bsdf, "Specular IOR Level", 0.25)
        _set_input(bsdf, "Transmission Weight", 0.95)

    elif preset == "camera_barrel":
        # Sculpted gunmetal-anodized CNC 6061-T6 aluminum 33x18mm camera/flash pill bezel
        _set_input(bsdf, "Base Color", (0.14, 0.15, 0.17, 1.0))
        _set_input(bsdf, "Metallic", 0.94)
        _set_input(bsdf, "Specular IOR Level", 0.58)
        _add_noise_roughness_and_bump(nt, bsdf, 0.24, 0.035, 620.0, 0.018)

    elif preset == "camera_optic":
        # Deep dark multi-coated sapphire-blue optical camera glass
        _set_input(bsdf, "Base Color", (0.010, 0.024, 0.072, 1.0))
        _set_input(bsdf, "Metallic", 0.06)
        _set_input(bsdf, "Roughness", 0.025)
        _set_input(bsdf, "IOR", 1.77)
        _set_input(bsdf, "Coat Weight", 0.95)
        _set_input(bsdf, "Coat Roughness", 0.015)
        _set_input(bsdf, "Coat IOR", 1.55)

    elif preset == "flash_diffuser":
        # Warm-white frosted Fresnel LED flash lens
        _set_input(bsdf, "Base Color", (0.94, 0.88, 0.74, 1.0))
        _set_input(bsdf, "Metallic", 0.0)
        _set_input(bsdf, "Roughness", 0.34)
        _set_input(bsdf, "Transmission Weight", 0.65)
        _set_input(bsdf, "Subsurface Weight", 0.25)
        _set_input(bsdf, "Emission Color", (1.0, 0.90, 0.72, 1.0))
        _set_input(bsdf, "Emission Strength", 0.12)

    elif preset == "camera_lens":
        _set_input(bsdf, "Base Color", (0.010, 0.015, 0.028, 1.0))
        _set_input(bsdf, "Metallic", 0.1)
        _set_input(bsdf, "Roughness", 0.04)
        _set_input(bsdf, "Coat Weight", 0.85)
        _set_input(bsdf, "Coat Roughness", 0.03)

    else:
        _set_input(bsdf, "Base Color", (0.45, 0.45, 0.48, 1.0))
        _set_input(bsdf, "Roughness", 0.4)

    return mat


def make_eink_screen_material(
    name: str,
    image_path: Path,
    emission_strength: float = 0.42,
) -> bpy.types.Material:
    """Create a realistic Carta 1300 warm-frontlit E-Ink shader using eink_screen_ui.png."""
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

    # Paper-like matte diffuse + subtle warm frontlight emission + anti-glare micro-coat
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if bsdf.inputs.get("Emission Color") is not None:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    _set_input(bsdf, "Emission Strength", emission_strength)
    _set_input(bsdf, "Metallic", 0.0)
    _set_input(bsdf, "Roughness", 0.42)
    _set_input(bsdf, "Specular IOR Level", 0.25)
    _set_input(bsdf, "Coat Weight", 0.18)
    _set_input(bsdf, "Coat Roughness", 0.12)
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
    """Create a PBR PCB substrate shader using baked KiCad Cu/Mask/SilkS maps (albedo/metal/rough/bump)."""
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
        bump.inputs["Strength"].default_value = 0.22
        bump.inputs["Distance"].default_value = 0.00009
        nt.links.new(tex_bmp.outputs["Color"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    _set_input(bsdf, "Coat Weight", 0.04)
    _set_input(bsdf, "Coat Roughness", 0.42)
    _set_input(bsdf, "Specular IOR Level", 0.34)
    return mat


def apply_pcb_textures_to_substrate(
    obj: bpy.types.Object,
    tex_dir: Path,
) -> bool:
    """Project exact KiCad board UVs onto top (+Z) and bottom (-Z) substrate faces and assign baked PBR shaders."""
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

    # Slot 0: existing edge/solid soldermask material; Slot 1: Top F.Cu/F.Mask/F.SilkS; Slot 2: Bottom B.Cu/B.Mask/B.SilkS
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
    """Build a smooth curved studio sweep floor in meters (or scaled units)."""
    mesh = bpy.data.meshes.new("StudioCycloramaMesh")
    obj = bpy.data.objects.new("StudioCyclorama", mesh)
    bpy.context.collection.objects.link(obj)

    # Profile along Y: flat front, smooth quarter-circle curve into rear wall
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
    _set_input(bsdf, "Roughness", 0.35)
    _set_input(bsdf, "Specular IOR Level", 0.40)
    obj.data.materials.append(mat)
    return obj


def setup_studio_lighting(
    target: mathutils.Vector,
    scale: float = 1.0,
) -> None:
    """3-point softbox lighting rig (warm key, cool fill, crisp rim) + subtle studio world."""
    # World ambient (very subtle dark neutral studio fill so shadows retain detail)
    world = bpy.data.worlds.new("StudioWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.030, 0.033, 0.040, 1.0)
        bg.inputs["Strength"].default_value = 0.45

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

    # Warm Key softbox (front-left-high, angled to avoid flat specular glare)
    add_area_light(
        "KeySoftbox",
        loc=(-0.44, -0.32, 0.42),
        energy=11.5,
        size_x=0.38,
        size_y=0.28,
        color=(1.0, 0.94, 0.87),
    )
    # Cool Fill softbox (front-right)
    add_area_light(
        "FillSoftbox",
        loc=(0.48, -0.26, 0.22),
        energy=5.0,
        size_x=0.45,
        size_y=0.35,
        color=(0.84, 0.91, 1.0),
    )
    # Crisp Rim / Kicker light (rear-top-right)
    add_area_light(
        "RimLight",
        loc=(0.24, 0.46, 0.34),
        energy=13.5,
        size_x=0.42,
        size_y=0.14,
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
    """Import binary STL (mm -> meters via 0.001) and assign material + auto-smooth."""
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.wm.stl_import(filepath=str(filepath), global_scale=scale_factor)
    obj = bpy.context.active_object
    obj.name = name

    # Weld duplicate STL vertices to reduce .blend size and enable clean smooth shading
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
    # Clean smooth shading with sharp-edge preservation via Shade Smooth by Angle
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
