"""Bind custom Blender 3D VRML models (and fix U1/U2 relative paths) in
ra8-espresso-controller HV and UI KiCad PCB files.

Uses a deterministic parenthesis-depth scanner so ONLY `(model ...)` blocks
inside matched footprints change — ZERO edits to tracks, vias, zones, pads,
silkscreen, or placements!

Usage:
  python attach_espresso_3d_models.py --board hv --dry-run
  python attach_espresso_3d_models.py --board hv --apply
  python attach_espresso_3d_models.py --board ui --apply
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
SHAPES_DIR = REPO_ROOT / "libs" / "3dmodels" / "Espresso_Custom.3dshapes"
MANIFEST_PATH = SHAPES_DIR / "manifest_espresso.json"
WRL_PREFIX = "${KIPRJMOD}/../../libs/3dmodels/Espresso_Custom.3dshapes/"

BOARDS = {
    "hv": REPO_ROOT / "ra8-espresso-controller" / "hv" / "espresso_hv.kicad_pcb",
    "ui": REPO_ROOT / "ra8-espresso-controller" / "ui" / "espresso_ui_rev1.kicad_pcb",
}

SKIP_PREFIXES = ("TestPoint:", "MountingHole:", "Fiducial:")


def model_block(model_path: str) -> str:
    return (
        f'\t\t(model "{model_path}"\n'
        f'\t\t\t(offset\n'
        f'\t\t\t\t(xyz 0 0 0)\n'
        f'\t\t\t)\n'
        f'\t\t\t(scale\n'
        f'\t\t\t\t(xyz 1 1 1)\n'
        f'\t\t\t)\n'
        f'\t\t\t(rotate\n'
        f'\t\t\t\t(xyz 0 0 0)\n'
        f'\t\t\t)\n'
        f'\t\t)\n'
    )


def find_matching_paren(text: str, start: int) -> int:
    """Given index of '(', return index right AFTER matching ')' (handles strings)."""
    depth = 0
    in_str = False
    esc = False
    i = start
    n = len(text)
    while i < n:
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    return i + 1
        i += 1
    raise ValueError(f"Unmatched '(' at offset {start}")


def process_footprint(fp_text: str, manifest: dict[str, str], stats: dict) -> str:
    m_hdr = re.match(r'^\(footprint "([^"]+)"', fp_text)
    if not m_hdr:
        return fp_text
    fp_id = m_hdr.group(1)
    if any(fp_id.startswith(pfx) for pfx in SKIP_PREFIXES):
        stats["skipped"] += 1
        return fp_text

    ref_m = re.search(r'\(property "Reference" "([^"]+)"', fp_text)
    ref = ref_m.group(1) if ref_m else "?"

    # 1. Exact custom Blender VRML model mapping
    if fp_id in manifest:
        target = WRL_PREFIX + manifest[fp_id]
        m_mod = re.search(r'\t\t\(model "', fp_text)
        if m_mod:
            mod_start = m_mod.start()
            paren_pos = fp_text.index("(", mod_start)
            mod_end = find_matching_paren(fp_text, paren_pos)
            # Consume trailing newline if present
            if mod_end < len(fp_text) and fp_text[mod_end] == "\n":
                mod_end += 1
            stats["replaced"].append(f"{ref}: {fp_id} -> {manifest[fp_id]}")
            return fp_text[:mod_start] + model_block(target) + fp_text[mod_end:]
        # Insert right before final closing `\t)`
        idx = fp_text.rfind("\n\t)")
        if idx == -1:
            idx = fp_text.rfind(")")
            stats["inserted"].append(f"{ref}: {fp_id} -> {manifest[fp_id]}")
            return fp_text[:idx] + "\n" + model_block(target) + "\t" + fp_text[idx:]
        stats["inserted"].append(f"{ref}: {fp_id} -> {manifest[fp_id]}")
        return fp_text[: idx + 1] + model_block(target) + fp_text[idx + 1 :]

    # 2. Fix existing repo-relative paths (`${KIPRJMOD}/../libs/` -> `${KIPRJMOD}/../../libs/`)
    if "${KIPRJMOD}/../libs/" in fp_text:
        stats["fixed_relpath"].append(f"{ref}: {fp_id}")
        return fp_text.replace("${KIPRJMOD}/../libs/", "${KIPRJMOD}/../../libs/")

    stats["unchanged"] += 1
    return fp_text


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", choices=("hv", "ui"), required=True)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    manifest: dict[str, str] = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    for fp_id, fname in manifest.items():
        if not (SHAPES_DIR / fname).exists():
            print(f"ERROR: Missing WRL file {SHAPES_DIR / fname} for {fp_id}", file=sys.stderr)
            return 1

    pcb_path = BOARDS[args.board]
    text = pcb_path.read_text(encoding="utf-8")

    stats = {"replaced": [], "inserted": [], "fixed_relpath": [], "unchanged": 0, "skipped": 0}
    out_chunks: list[str] = []
    pos = 0
    marker = '\n\t(footprint "'
    while True:
        idx = text.find(marker, pos)
        if idx == -1:
            out_chunks.append(text[pos:])
            break
        fp_start = idx + 2  # points to '('
        fp_end = find_matching_paren(text, fp_start)
        out_chunks.append(text[pos:fp_start])
        out_chunks.append(process_footprint(text[fp_start:fp_end], manifest, stats))
        pos = fp_end

    new_text = "".join(out_chunks)
    total_fps = (
        len(stats["replaced"])
        + len(stats["inserted"])
        + len(stats["fixed_relpath"])
        + stats["unchanged"]
        + stats["skipped"]
    )
    print(f"=== {pcb_path.name} ({'APPLY' if args.apply else 'DRY-RUN'}) total_fps={total_fps} ===")
    print(
        f"  replaced={len(stats['replaced'])} inserted={len(stats['inserted'])} "
        f"fixed_relpath={len(stats['fixed_relpath'])} unchanged={stats['unchanged']} skipped={stats['skipped']}"
    )
    for line in stats["replaced"]:
        print(f"  [REPL] {line}")
    for line in stats["inserted"]:
        print(f"  [INSR] {line}")
    for line in stats["fixed_relpath"]:
        print(f"  [PATH] {line}")

    if args.apply and new_text != text:
        pcb_path.write_text(new_text, encoding="utf-8")
        print(f"Saved: {pcb_path}")
    elif args.apply:
        print("No changes needed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
