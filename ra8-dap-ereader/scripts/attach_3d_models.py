# SPDX-License-Identifier: MIT
"""Read-only audit of custom 3D STEP manifests against BOM and KiCad PCB footprints.

Merges:
  - libs/3dmodels/RA8_Custom.3dshapes/manifest_ic_passives.json
  - libs/3dmodels/RA8_Custom.3dshapes/manifest_conn_rf_audio.json

Strictly read-only per AGENTS.md Rule #1 (never mutates or saves ``.kicad_pcb``).
Verifies manifest coverage against exports/ra8-dap-ereader_rev1_bom.csv and optionally
inspects ``ra8-dap-ereader_rev1.kicad_pcb`` read-only when ``pcbnew`` is available.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys
from collections import Counter

_REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from libs.hwcheck import find_repo_libs_dir, parse_bom_csv  # noqa: E402

try:
    import pcbnew
except ImportError:
    pcbnew = None

DEVICE_ROOT = pathlib.Path(__file__).resolve().parent.parent
SHAPES_DIR = find_repo_libs_dir(DEVICE_ROOT) / "3dmodels" / "RA8_Custom.3dshapes"
DEFAULT_PCB = DEVICE_ROOT / "ra8-dap-ereader_rev1.kicad_pcb"
DEFAULT_BOM = DEVICE_ROOT / "exports" / "ra8-dap-ereader_rev1_bom.csv"
MANIFEST_FILES = [
    SHAPES_DIR / "manifest_ic_passives.json",
    SHAPES_DIR / "manifest_conn_rf_audio.json",
]

SKIP_PREFIXES = (
    "TestPoint:",
    "MountingHole:",
    "Fiducial:",
)


def is_skipped_footprint(fp_id: str) -> bool:
    return any(fp_id.startswith(pfx) for pfx in SKIP_PREFIXES)


def load_manifests() -> tuple[dict[str, str], dict[str, str], list[str], list[str]]:
    """Load and merge all manifest JSON files."""
    fp_map: dict[str, str] = {}
    mpn_overrides: dict[str, str] = {}
    loaded: list[str] = []
    warnings: list[str] = []

    for mpath in MANIFEST_FILES:
        if not mpath.exists():
            warnings.append(f"Manifest not found yet: {mpath.name}")
            continue
        data = json.loads(mpath.read_text(encoding="utf-8"))
        loaded.append(f"{mpath.name} ({len(data)})")
        for key, step_name in data.items():
            if not step_name:
                continue
            if key.startswith("MPN:"):
                mpn_overrides[key[4:].strip()] = step_name
                continue
            if key in fp_map and fp_map[key] != step_name:
                warnings.append(f"Duplicate key conflict for {key}: {fp_map[key]} vs {step_name}")
            fp_map[key] = step_name

    return fp_map, mpn_overrides, loaded, warnings


def load_bom_footprints(bom_path: pathlib.Path) -> Counter[str]:
    counts: Counter[str] = Counter()
    for row in parse_bom_csv(bom_path):
        fp_id = row.get("Footprint", "").strip()
        if fp_id:
            counts[fp_id] += 1
    return counts


def verify_step_files(manifest: dict[str, str]) -> tuple[list[str], list[str]]:
    """Check every mapped STEP exists and has no leaked host paths."""
    missing: list[str] = []
    unsanitized: list[str] = []
    checked: set[str] = set()
    for fp_id, fname in sorted(manifest.items()):
        fpath = SHAPES_DIR / fname
        if not fpath.exists():
            missing.append(f"{fp_id} -> {fname}")
            continue
        if fname not in checked:
            checked.add(fname)
            head = fpath.read_text(encoding="utf-8", errors="replace")[:4096]
            if re.search(r"[A-Za-z]:\\Users|/Users/|/home/", head):
                unsanitized.append(fname)
    return missing, unsanitized


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only 3D STEP coverage audit for RA8 KiCad PCB.")
    parser.add_argument("--dry-run", action="store_true", help="Read-only audit mode (default and only mode).")
    parser.add_argument("--pcb", type=pathlib.Path, default=DEFAULT_PCB, help="Path to .kicad_pcb file.")
    parser.add_argument("--bom", type=pathlib.Path, default=DEFAULT_BOM, help="Path to BOM CSV.")
    parser.add_argument("--strict", action="store_true", help="Exit non-zero if any physical footprint is unmapped.")
    args = parser.parse_args()

    manifest, mpn_overrides, loaded, warnings = load_manifests()
    all_entries = {**manifest, **{f"MPN:{k}": v for k, v in mpn_overrides.items()}}

    print("=== RA8 3D Model Read-Only Audit ===")
    print(f"Manifests : {', '.join(loaded) if loaded else '(none)'}")
    print(
        f"Total map : {len(manifest)} footprint mappings + {len(mpn_overrides)} MPN overrides "
        f"({len(set(all_entries.values()))} unique STEPs)"
    )
    for w in warnings:
        print(f"  [WARN] {w}")

    missing_files, unsanitized = verify_step_files(all_entries)
    if missing_files:
        print(f"\n[ERROR] Missing STEP files ({len(missing_files)}):")
        for item in missing_files:
            print(f"  - {item}")
    if unsanitized:
        print(f"\n[ERROR] Unsanitized STEP headers ({len(unsanitized)}):")
        for item in unsanitized:
            print(f"  - {item}")

    bom_fps = load_bom_footprints(args.bom)
    bom_physical = {k: v for k, v in bom_fps.items() if not is_skipped_footprint(k)}
    bom_skipped = {k: v for k, v in bom_fps.items() if is_skipped_footprint(k)}
    bom_mapped = [k for k in sorted(bom_physical) if k in manifest and (SHAPES_DIR / manifest[k]).exists()]
    bom_unmapped = [k for k in sorted(bom_physical) if k not in manifest]

    print(
        f"\nBOM audit ({args.bom.name}): "
        f"{len(bom_mapped)}/{len(bom_physical)} physical unique footprints mapped "
        f"(+{len(bom_skipped)} skipped TestPoint/MH)"
    )
    if bom_unmapped:
        print(f"  Unmapped physical BOM footprints ({len(bom_unmapped)}):")
        for fp_id in bom_unmapped:
            print(f"    - {fp_id} (qty={bom_physical[fp_id]})")

    unmapped_pcb: Counter[str] = Counter()
    if pcbnew is not None and args.pcb.is_file():
        rel_shapes = os.path.relpath(SHAPES_DIR, args.pcb.resolve().parent).replace("\\", "/")
        print(f"Model dir : ${{KIPRJMOD}}/{rel_shapes}/")

        board = pcbnew.LoadBoard(str(args.pcb))
        pcb_fps = list(board.GetFootprints())
        attached_count = 0
        mpn_override_count = 0
        skipped_count = 0
        dnp_count = 0

        for fp in pcb_fps:
            fp_id = fp.GetFPIDAsString()
            if is_skipped_footprint(fp_id):
                skipped_count += 1
                continue
            if fp.IsDNP():
                dnp_count += 1
                continue
            fp_val = fp.GetValue().strip()
            if fp_val in mpn_overrides:
                step_name = mpn_overrides[fp_val]
                mpn_override_count += 1
            else:
                step_name = manifest.get(fp_id)
            if not step_name or not (SHAPES_DIR / step_name).exists():
                unmapped_pcb[fp_id] += 1
                continue
            attached_count += 1

        total_phys_pcb = len(pcb_fps) - skipped_count - dnp_count
        print(
            f"\nPCB audit ({args.pcb.name}): "
            f"{attached_count}/{total_phys_pcb} populated physical instances mapped "
            f"({mpn_override_count} via MPN override, +{skipped_count} TestPoint/MH, "
            f"+{dnp_count} DNP, total={len(pcb_fps)})"
        )
        if unmapped_pcb:
            print(f"  Unmapped PCB footprint types ({len(unmapped_pcb)}):")
            for fp_id, cnt in sorted(unmapped_pcb.items()):
                print(f"    - {fp_id} (instances={cnt})")
    else:
        print("\n[INFO] pcbnew unavailable or PCB omitted; completed read-only manifest & BOM audit.")

    has_gaps = bool(missing_files or unsanitized or bom_unmapped or unmapped_pcb)
    if args.strict and has_gaps:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
