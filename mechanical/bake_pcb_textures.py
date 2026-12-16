"""Bake high-resolution PBR PCB substrate textures (albedo/metal/rough/bump) from KiCad SVG layers.

Uses ``kicad-cli pcb export svg`` (board-area-only mode 2, exact 1:1 outline) for
``F.Cu``/``F.Mask``/``F.SilkS`` and ``B.Cu``/``B.Mask``/``B.SilkS``, rasterizes each
vector layer via PyMuPDF (``fitz``), and composites physically-based PNG maps ready
for UV projection onto the 3D PCB substrate in Blender Cycles.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import fitz
import numpy as np
from PIL import Image


def find_kicad_cli(explicit: str = "") -> Path:
    if explicit:
        p = Path(explicit)
        if p.is_file():
            return p
    found = shutil.which("kicad-cli")
    if found:
        return Path(found)
    candidates: list[Path] = []
    local_app = os.environ.get("LOCALAPPDATA", "")
    prog_files = os.environ.get("PROGRAMFILES", "")
    for base in (local_app, prog_files):
        if not base:
            continue
        for ver in ("10.0", "9.0", "8.0"):
            candidates.append(Path(base) / "Programs" / "KiCad" / ver / "bin" / "kicad-cli.exe")
            candidates.append(Path(base) / "KiCad" / ver / "bin" / "kicad-cli.exe")
    for cand in candidates:
        if cand.is_file():
            return cand
    raise FileNotFoundError("Could not locate kicad-cli executable; pass --kicad-cli explicitly.")


def export_layer_svg(
    kicad_cli: Path,
    pcb_path: Path,
    out_svg: Path,
    layers: str,
    drill_opt: int = 0,
    subtract_mask: bool = False,
) -> None:
    cmd = [
        str(kicad_cli),
        "pcb",
        "export",
        "svg",
        "--layers",
        layers,
        "--page-size-mode",
        "2",
        "--exclude-drawing-sheet",
        "--black-and-white",
        "--mode-single",
        "--drill-shape-opt",
        str(drill_opt),
        "-o",
        str(out_svg),
    ]
    if subtract_mask:
        cmd.append("--subtract-soldermask")
    cmd.append(str(pcb_path))
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not out_svg.is_file():
        raise RuntimeError(f"kicad-cli export svg failed for {layers}: {res.stderr.strip()}")


def rasterize_svg_mask(svg_path: Path, dpi: int, target_size: tuple[int, int] | None = None) -> np.ndarray:
    """Rasterize monochrome black-on-white KiCad SVG to float32 [0..1] ink coverage array."""
    doc = fitz.open(str(svg_path))
    try:
        page = doc[0]
        pix = page.get_pixmap(dpi=dpi, colorspace=fitz.csGRAY, alpha=False)
        arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    finally:
        doc.close()

    if target_size is not None and (arr.shape[1], arr.shape[0]) != target_size:
        img = Image.fromarray(arr, mode="L").resize(target_size, Image.Resampling.BILINEAR)
        arr = np.asarray(img, dtype=np.uint8)

    # KiCad --black-and-white draws features in black (0) on white (255) background
    return np.clip((255.0 - arr.astype(np.float32)) / 255.0, 0.0, 1.0)


def composite_side_maps(
    cu: np.ndarray,
    mask: np.ndarray,
    silk: np.ndarray,
    out_dir: Path,
    side: str,
) -> dict[str, str]:
    """Composite Albedo (RGB), Metallic (L), Roughness (L), and Bump (L) PNG maps."""
    # Layer weights: mask=1 means solder-mask OPENING (exposed pad/via)
    w_silk = np.clip(silk * (1.0 - mask * 0.85), 0.0, 1.0)
    rem = 1.0 - w_silk
    w_gold = rem * cu * mask
    w_cu_mask = rem * cu * (1.0 - mask)
    w_bare_fr4 = rem * (1.0 - cu) * mask
    w_bare_mask = rem * (1.0 - cu) * (1.0 - mask)

    # V2.6 "Questyle Sigma" Matte-Black (#141619) soldermask + subtle trace relief + gleaming ENIG Gold (#D8B154) + White silkscreen
    c_bare_mask = np.array([20.0, 22.0, 25.0], dtype=np.float32)
    c_cu_mask = np.array([34.0, 38.0, 44.0], dtype=np.float32)
    c_gold = np.array([216.0, 177.0, 84.0], dtype=np.float32)
    c_bare_fr4 = np.array([38.0, 36.0, 32.0], dtype=np.float32)
    c_silk = np.array([245.0, 246.0, 244.0], dtype=np.float32)

    albedo = (
        w_bare_mask[..., None] * c_bare_mask
        + w_cu_mask[..., None] * c_cu_mask
        + w_gold[..., None] * c_gold
        + w_bare_fr4[..., None] * c_bare_fr4
        + w_silk[..., None] * c_silk
    )
    albedo_u8 = np.clip(np.rint(albedo), 0, 255).astype(np.uint8)

    metal = w_gold * 255.0 + w_cu_mask * 40.0
    metal_u8 = np.clip(np.rint(metal), 0, 255).astype(np.uint8)

    # Matte black soldermask (~0.65 rough), satin copper-under-mask (~0.50), gleaming ENIG gold (~0.19)
    rough = w_gold * 48.0 + w_cu_mask * 128.0 + w_bare_mask * 166.0 + w_bare_fr4 * 178.0 + w_silk * 172.0
    rough_u8 = np.clip(np.rint(rough), 0, 255).astype(np.uint8)

    bump = w_bare_fr4 * 48.0 + w_bare_mask * 92.0 + w_cu_mask * 174.0 + w_gold * 188.0 + w_silk * 228.0
    bump_u8 = np.clip(np.rint(bump), 0, 255).astype(np.uint8)

    paths: dict[str, str] = {}
    for suffix, arr, mode in (
        ("albedo", albedo_u8, "RGB"),
        ("metal", metal_u8, "L"),
        ("rough", rough_u8, "L"),
        ("bump", bump_u8, "L"),
    ):
        p = out_dir / f"pcb_{side}_{suffix}.png"
        Image.fromarray(arr, mode=mode).save(p, format="PNG", optimize=True)
        paths[suffix] = str(p)
    return paths


def bake_textures(pcb_path: Path, out_dir: Path, dpi: int = 450, kicad_cli_arg: str = "") -> dict[str, dict[str, str]]:
    kicad_cli = find_kicad_cli(kicad_cli_arg)
    out_dir.mkdir(parents=True, exist_ok=True)
    result: dict[str, dict[str, str]] = {}

    with tempfile.TemporaryDirectory(prefix="pcb_tex_svg_") as tmp_s:
        tmp = Path(tmp_s)
        for side, prefix in (("top", "F"), ("bottom", "B")):
            svg_cu = tmp / f"{side}_cu.svg"
            svg_mask = tmp / f"{side}_mask.svg"
            svg_silk = tmp / f"{side}_silk.svg"

            export_layer_svg(kicad_cli, pcb_path, svg_cu, f"{prefix}.Cu", drill_opt=2, subtract_mask=False)
            export_layer_svg(kicad_cli, pcb_path, svg_mask, f"{prefix}.Mask", drill_opt=0, subtract_mask=False)
            export_layer_svg(kicad_cli, pcb_path, svg_silk, f"{prefix}.SilkS", drill_opt=0, subtract_mask=True)

            cu = rasterize_svg_mask(svg_cu, dpi=dpi)
            size_wh = (cu.shape[1], cu.shape[0])
            mask = rasterize_svg_mask(svg_mask, dpi=dpi, target_size=size_wh)
            silk = rasterize_svg_mask(svg_silk, dpi=dpi, target_size=size_wh)

            result[side] = composite_side_maps(cu, mask, silk, out_dir, side)
            print(
                f"Baked {side} PCB textures ({size_wh[0]}x{size_wh[1]} px @ {dpi} DPI): "
                f"cu={cu.mean()*100:.1f}%, mask={mask.mean()*100:.1f}%, silk={silk.mean()*100:.1f}%"
            )
    return result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Bake KiCad F/B copper, soldermask, and silkscreen PBR PNG maps.")
    parser.add_argument("--pcb", required=True, help="Path to .kicad_pcb file")
    parser.add_argument("--out-dir", required=True, help="Output directory for baked PNG maps")
    parser.add_argument("--dpi", type=int, default=450, help="Rasterization DPI (default 450 -> ~1984x2728 px)")
    parser.add_argument("--kicad-cli", default="", help="Optional explicit path to kicad-cli executable")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    bake_textures(Path(args.pcb), Path(args.out_dir), dpi=args.dpi, kicad_cli_arg=args.kicad_cli)


if __name__ == "__main__":
    main()
