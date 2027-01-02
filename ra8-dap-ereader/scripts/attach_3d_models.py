"""Merge custom 3D STEP manifests and attach RA8_Custom.3dshapes models to KiCad PCB.

Merges:
  - libs/3dmodels/RA8_Custom.3dshapes/manifest_ic_passives.json
  - libs/3dmodels/RA8_Custom.3dshapes/manifest_conn_rf_audio.json

Verifies coverage against all physical footprints in exports/ereader_rev1_bom.csv
(excluding flat TestPoint pads and MountingHole footprints) and binds:
  ${KIPRJMOD}/../libs/3dmodels/RA8_Custom.3dshapes/<file>.step
with offset=(0,0,0), rotate=(0,0,0), scale=(1,1,1) onto every mapped footprint
in ra8-dap-ereader/ra8-dap-ereader_rev1.kicad_pcb when run with --apply.

Run with KiCad 10 Python:
  & "$env:USERPROFILE\\AppData\\Local\\Programs\\KiCad\\10.0\\bin\\python.exe" scripts/attach_3d_models.py --dry-run
  & "$env:USERPROFILE\\AppData\\Local\\Programs\\KiCad\\10.0\\bin\\python.exe" scripts/attach_3d_models.py --apply --strict
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import pathlib
import re
from collections import Counter

import pcbnew

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SHAPES_DIR = (REPO_ROOT.parent / "libs" if (REPO_ROOT.parent / "libs").is_dir() else REPO_ROOT / "libs") / "3dmodels" / "RA8_Custom.3dshapes"
DEFAULT_PCB = REPO_ROOT / "ra8-dap-ereader_rev1.kicad_pcb"
DEFAULT_BOM = REPO_ROOT / "exports" / "ra8-dap-ereader_rev1_bom.csv"
MANIFEST_FILES = [
    SHAPES_DIR / "manifest_ic_passives.json",
    SHAPES_DIR / "manifest_conn_rf_audio.json",
]
KICAD_MODEL_PREFIX = "${KIPRJMOD}/../libs/3dmodels/RA8_Custom.3dshapes/"

# Non-3D footprints intentionally left without 3D geometry
SKIP_PREFIXES = (
    "TestPoint:",
    "MountingHole:",
    "Fiducial:",
)


def is_skipped_footprint(fp_id: str) -> bool:
    return any(fp_id.startswith(pfx) for pfx in SKIP_PREFIXES)


def load_manifests() -> tuple[dict[str, str], dict[str, str], list[str], list[str]]:
    """Load and merge all manifest JSON files.

    Entries prefixed with ``MPN:`` are returned separately as value/MPN overrides
    (checked before footprint-level lookup).

    Returns (fp_map, mpn_overrides, loaded_names, warnings).
    """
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
                mpn = key[4:].strip()
                mpn_overrides[mpn] = step_name
                continue
            if key in fp_map and fp_map[key] != step_name:
                warnings.append(
                    f"Duplicate key conflict for {key}: {fp_map[key]} vs {step_name}"
                )
            fp_map[key] = step_name

    return fp_map, mpn_overrides, loaded, warnings


def load_bom_footprints(bom_path: pathlib.Path) -> Counter[str]:
    counts: Counter[str] = Counter()
    with bom_path.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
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
    parser = argparse.ArgumentParser(description="Attach RA8 custom 3D STEP models to KiCad PCB.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Audit coverage without modifying the PCB (default).")
    mode.add_argument("--apply", action="store_true", help="Write 3D model bindings into the KiCad PCB file.")
    parser.add_argument("--pcb", type=pathlib.Path, default=DEFAULT_PCB, help="Path to .kicad_pcb file.")
    parser.add_argument("--bom", type=pathlib.Path, default=DEFAULT_BOM, help="Path to BOM CSV.")
    parser.add_argument("--strict", action="store_true", help="Exit non-zero if any physical footprint is unmapped.")
    args = parser.parse_args()

    do_apply = bool(args.apply)
    manifest, mpn_overrides, loaded, warnings = load_manifests()
    all_entries = {**manifest, **{f"MPN:{k}": v for k, v in mpn_overrides.items()}}

    print("=== RA8 3D Model Attachment Utility ===")
    print(f"Mode      : {'APPLY' if do_apply else 'DRY-RUN'}")
    print(f"Manifests : {', '.join(loaded) if loaded else '(none)'}")
    print(
        f"Total map : {len(manifest)} footprint mappings + {len(mpn_overrides)} MPN overrides "
        f"({len(set(all_entries.values()))} unique STEPs)"
    )
    for w in warnings:
        print(f"  [WARN] {w}")

    # 1. Verify mapped STEP files exist and are sanitized
    missing_files, unsanitized = verify_step_files(all_entries)
    if missing_files:
        print(f"\n[ERROR] Missing STEP files ({len(missing_files)}):")
        for item in missing_files:
            print(f"  - {item}")
    if unsanitized:
        print(f"\n[ERROR] Unsanitized STEP headers ({len(unsanitized)}):")
        for item in unsanitized:
            print(f"  - {item}")

    # 2. Verify BOM coverage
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

    # 3. Inspect / update PCB footprints
    rel_shapes = os.path.relpath(SHAPES_DIR, args.pcb.resolve().parent).replace("\\", "/")
    model_prefix = f"${{KIPRJMOD}}/{rel_shapes}/"
    print(f"Model dir : {model_prefix}")

    board = pcbnew.LoadBoard(str(args.pcb))
    pcb_fps = list(board.GetFootprints())
    attached_count = 0
    mpn_override_count = 0
    skipped_count = 0
    dnp_count = 0
    unmapped_pcb: Counter[str] = Counter()

    for fp in pcb_fps:
        fp_id = fp.GetFPIDAsString()
        if is_skipped_footprint(fp_id):
            skipped_count += 1
            if do_apply:
                fp.Models().clear()
            continue

        if fp.IsDNP():
            dnp_count += 1
            if do_apply:
                fp.Models().clear()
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
        if do_apply:
            fp.Models().clear()
            model = pcbnew.FP_3DMODEL()
            model.m_Filename = f"{model_prefix}{step_name}"
            model.m_Offset = pcbnew.VECTOR3D(0.0, 0.0, 0.0)
            model.m_Rotation = pcbnew.VECTOR3D(0.0, 0.0, 0.0)
            model.m_Scale = pcbnew.VECTOR3D(1.0, 1.0, 1.0)
            model.m_Show = True
            fp.Add3DModel(model)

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

    if do_apply:
        if missing_files or unsanitized:
            print("\n[ABORT] Refusing to save PCB while STEP files are missing or unsanitized.")
            return 1
        if args.strict and (bom_unmapped or unmapped_pcb):
            print("\n[ABORT] --strict requested and unmapped footprints remain.")
            return 1
        pcbnew.SaveBoard(str(args.pcb), board)
        # Preserve schematic parity: KiCad pcbnew SaveBoard strips user-level 'ki_fp_filters'
        net_xml = args.pcb.resolve().parent / "exports" / "ra8-dap-ereader_rev1_netlist.xml"
        if net_xml.is_file():
            import xml.etree.ElementTree as _ET
            _root = _ET.parse(net_xml).getroot()
            _kf_map = {}
            for _c in _root.findall("./components/comp"):
                _f = next((x.text or "" for x in _c.findall("./fields/field") if x.attrib.get("name") == "ki_fp_filters"), "")
                if _f:
                    _kf_map[_c.attrib["ref"]] = _f
            if _kf_map:
                _ptxt = args.pcb.read_text(encoding="utf-8")
                for _rk, _fv in _kf_map.items():
                    _pat = r'(\(property "Reference" "' + re.escape(_rk) + r'".*?\n\t\t\))'
                    if f'(property "Reference" "{_rk}"' in _ptxt and f'(property "ki_fp_filters" "{_fv}"' not in _ptxt:
                        _rep = (
                            f'\\1\n\t\t(property "ki_fp_filters" "{_fv}"\n'
                            f'\t\t\t(at 0 0 0)\n\t\t\t(layer "F.Fab")\n\t\t\t(hide yes)\n'
                            f'\t\t\t(effects (font (size 1 1) (thickness 0.15)))\n\t\t)'
                        )
                        _ptxt = re.sub(_pat, _rep, _ptxt, count=1, flags=re.S)
                args.pcb.write_text(_ptxt, encoding="utf-8")
        print(f"\n[SAVED] Updated {attached_count} footprints in {args.pcb.name}")
    else:
        print("\n[DRY-RUN] No changes written to PCB.")

    has_gaps = bool(missing_files or unsanitized or bom_unmapped or unmapped_pcb)
    if args.strict and has_gaps:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
