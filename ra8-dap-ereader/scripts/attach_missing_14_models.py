"""Attach the 14 missing/broken 3D STEP models to ra8-dap-ereader_rev1.kicad_pcb.

DO NOT run with --apply while KiCad GUI holds ra8-dap-ereader_rev1.kicad_pcb open.
Defaults to strictly read-only --dry-run, verifying all 6 footprint entries (14 ICs)
resolve to existing .step files on disk.

Usage (KiCad 10 Python):
  & "$env:LOCALAPPDATA\\Programs\\KiCad\\10.0\\bin\\python.exe" -B scripts/attach_missing_14_models.py --dry-run
  & "$env:LOCALAPPDATA\\Programs\\KiCad\\10.0\\bin\\python.exe" -B scripts/attach_missing_14_models.py --apply
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys

import pcbnew

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_PCB = PROJECT_ROOT / "ra8-dap-ereader_rev1.kicad_pcb"
MANIFEST_PATH = PROJECT_ROOT.parent / "libs" / "3dmodels" / "DAP_Custom.3dshapes" / "manifest_dap_missing_14.json"
KICAD10_3D_DEFAULT = pathlib.Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "KiCad" / "10.0" / "share" / "kicad" / "3dmodels"


def resolve_model_path(model_expr: str, kiprjmod: pathlib.Path, kicad10_3d: pathlib.Path) -> pathlib.Path:
    expanded = model_expr.replace("${KIPRJMOD}", str(kiprjmod)).replace("${KICAD10_3DMODEL_DIR}", str(kicad10_3d))
    return pathlib.Path(expanded).resolve()


def main() -> int:
    ap = argparse.ArgumentParser(description="Attach 14 missing/broken 3D models to DAP PCB.")
    ap.add_argument("--dry-run", action="store_true", help="Verify files and footprint targets without writing PCB (default).")
    ap.add_argument("--apply", action="store_true", help="Write updated 3D model bindings into PCB (close KiCad GUI first!).")
    ap.add_argument("--pcb", type=pathlib.Path, default=DEFAULT_PCB)
    ap.add_argument("--kicad10-3d", type=pathlib.Path, default=KICAD10_3D_DEFAULT)
    args = ap.parse_args()

    do_apply = bool(args.apply)
    if do_apply:
        lock_file = args.pcb.with_name(f"~{args.pcb.name}.lck")
        if lock_file.exists():
            print(f"[ABORT] Lock file exists ({lock_file.name}); close KiCad PCB Editor before --apply.")
            return 2

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    kiprjmod = args.pcb.resolve().parent
    board = pcbnew.LoadBoard(str(args.pcb))

    print(f"=== DAP Missing-14 3D Model Attachment ({'APPLY' if do_apply else 'DRY-RUN'}) ===")
    missing_disk = 0
    matched = 0
    for fp_id, entry in manifest.items():
        model_expr = entry["model"]
        disk_path = resolve_model_path(model_expr, kiprjmod, args.kicad10_3d)
        exists = disk_path.is_file()
        size = disk_path.stat().st_size if exists else 0
        if not exists:
            missing_disk += 1
        status = f"OK ({size} B)" if exists else "MISSING"
        print(f"\n{fp_id} -> {model_expr}\n  disk={disk_path} [{status}]")
        for ref in entry["refs"]:
            fp = board.FindFootprintByReference(ref)
            if fp is None:
                print(f"  [ERROR] ref {ref} not found on PCB!")
                missing_disk += 1
                continue
            actual_fpid = fp.GetFPIDAsString()
            if actual_fpid != fp_id:
                print(f"  [ERROR] ref {ref} has footprint {actual_fpid}, expected {fp_id}")
                missing_disk += 1
                continue
            old_models = [m.m_Filename for m in fp.Models()]
            print(f"  {ref:5s} layer={fp.GetLayerName():4s} old={old_models}")
            matched += 1
            if do_apply and exists:
                fp.Models().clear()
                m = pcbnew.FP_3DMODEL()
                m.m_Filename = model_expr
                m.m_Offset = pcbnew.VECTOR3D(0.0, 0.0, 0.0)
                m.m_Rotation = pcbnew.VECTOR3D(0.0, 0.0, 0.0)
                m.m_Scale = pcbnew.VECTOR3D(1.0, 1.0, 1.0)
                m.m_Show = True
                fp.Add3DModel(m)

    if missing_disk:
        print(f"\n[FAIL] {missing_disk} unresolved model/reference errors.")
        return 1

    print(f"\nVerified {matched}/14 populated IC instances resolve to valid STEP files on disk.")
    if do_apply:
        pcbnew.SaveBoard(str(args.pcb), board)
        # Preserve schematic parity: KiCad pcbnew SaveBoard strips user-level 'ki_fp_filters'
        net_xml = kiprjmod / "exports" / "ra8-dap-ereader_rev1_netlist.xml"
        if net_xml.is_file():
            import xml.etree.ElementTree as ET
            root = ET.parse(net_xml).getroot()
            kf_map = {}
            for comp in root.findall("./components/comp"):
                val = next((x.text or "" for x in comp.findall("./fields/field") if x.attrib.get("name") == "ki_fp_filters"), "")
                if val:
                    kf_map[comp.attrib["ref"]] = val
            if kf_map:
                ptxt = args.pcb.read_text(encoding="utf-8")
                for rk, fv in kf_map.items():
                    pat = r'(\(property "Reference" "' + re.escape(rk) + r'".*?\n\t\t\))'
                    if f'(property "Reference" "{rk}"' in ptxt and f'(property "ki_fp_filters" "{fv}"' not in ptxt:
                        rep = (
                            f'\\1\n\t\t(property "ki_fp_filters" "{fv}"\n'
                            f'\t\t\t(at 0 0 0)\n\t\t\t(layer "F.Fab")\n\t\t\t(hide yes)\n'
                            f'\t\t\t(effects (font (size 1 1) (thickness 0.15)))\n\t\t)'
                        )
                        ptxt = re.sub(pat, rep, ptxt, count=1, flags=re.S)
                args.pcb.write_text(ptxt, encoding="utf-8")
        print(f"[SAVED] Updated 14 footprints in {args.pcb.name}")
    else:
        print("[DRY-RUN] PCB untouched.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
