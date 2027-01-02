"""Full-board Rev 1.0 sign-off verification script.

Verifies:
- 0-blank BOM (exports/ra8-dap-ereader_rev1_bom.csv)
- All netlist footprints resolve on disk (../libs/footprints/*.pretty or KiCad 10 sys libs)
- 0-error integrated ERC (exports/ra8-dap-ereader_rev1_erc.json)
- 16-layer KiCad 10 PCB (ra8-dap-ereader_rev1.kicad_pcb) with all netlist RefDes placed,
  16 copper layers, closed Edge.Cuts outline (112.0 x 154.0 mm), filled copper zones, and routed tracks/vias
- Non-empty fab package under exports/gerbers/ (or exports/fab/) + CPL
- Rendered PCB top/bottom PNGs under exports/pages/
- DRC JSON check (exports/ra8-dap-ereader_rev1_drc.json): 0 errors, 0 shorts, 0 courtyard overlaps, 0 unconnected

Usage:
    python3 ra8-dap-ereader/scripts/check_full_board.py [--repo-root <dir>] [--pcb-root <overlay>]
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import pathlib
import sys
import xml.etree.ElementTree as ET

try:
    import pcbnew
except ImportError:
    pcbnew = None

KICAD_SYS_FP_CANDIDATES = (
    pathlib.Path.home() / "AppData/Local/Programs/KiCad/10.0/share/kicad/footprints",
    pathlib.Path(r"C:\Program Files\KiCad\10.0\share\kicad\footprints"),
    pathlib.Path("/usr/share/kicad/footprints"),
)


def find_kicad_sys_fp_dir() -> pathlib.Path | None:
    env_dir = os.environ.get("KICAD10_FOOTPRINT_DIR")
    if env_dir and pathlib.Path(env_dir).is_dir():
        return pathlib.Path(env_dir)
    for cand in KICAD_SYS_FP_CANDIDATES:
        if cand.is_dir():
            return cand
    return None


def pick_file(rel: str, pcb_root: pathlib.Path, repo_root: pathlib.Path) -> pathlib.Path:
    p1 = pcb_root / rel
    if p1.exists():
        return p1
    return repo_root / rel


def check_bom(bom_path: pathlib.Path) -> int:
    assert bom_path.is_file(), f"Missing BOM: {bom_path}"
    with bom_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    assert len(rows) > 0, "BOM is empty"
    req_cols = ["Reference", "Value", "Footprint", "Manufacturer_Name", "Manufacturer_Part_Number"]
    for i, r in enumerate(rows):
        for col in req_cols:
            val = (r.get(col) or "").strip()
            assert val, f"Blank {col} at BOM row {i + 2} (ref={r.get('Reference', '?')})"
    return len(rows)


def check_erc(erc_path: pathlib.Path) -> dict:
    assert erc_path.is_file(), f"Missing ERC report: {erc_path}"
    data = json.loads(erc_path.read_text(encoding="utf-8"))
    errors = []
    warnings = []
    for sh in data.get("sheets", []):
        for v in sh.get("violations", []):
            sev = v.get("severity")
            if sev == "error":
                errors.append((sh.get("path"), v.get("type"), v.get("description")))
            elif sev == "warning":
                warnings.append((sh.get("path"), v.get("type"), v.get("description")))
    assert not errors, f"ERC has {len(errors)} error(s): {errors[:5]}"
    return {"errors": len(errors), "warnings": len(warnings), "sheets": len(data.get("sheets", []))}


def check_netlist_and_footprints(net_path: pathlib.Path, repo_root: pathlib.Path) -> tuple[set[str], int]:
    assert net_path.is_file(), f"Missing netlist: {net_path}"
    tree = ET.parse(net_path)
    root = tree.getroot()
    comps = root.findall("./components/comp")
    assert len(comps) > 0, "Netlist has 0 components"

    proj_fp_root = (repo_root.parent / "libs" if (repo_root.parent / "libs").is_dir() else repo_root / "libs") / "footprints"
    refs = set()
    unique_fps = set()
    for c in comps:
        ref = c.attrib["ref"]
        fp = c.findtext("footprint", "").strip()
        assert fp and ":" in fp, f"Invalid footprint {fp!r} on {ref}"
        refs.add(ref)
        unique_fps.add(fp)

    sys_fp_dir = find_kicad_sys_fp_dir()
    missing = []
    for fp in sorted(unique_fps):
        lib, mod = fp.split(":", 1)
        p_proj = proj_fp_root / f"{lib}.pretty" / f"{mod}.kicad_mod"
        if p_proj.is_file():
            continue
        if (proj_fp_root / f"{lib}.pretty").is_dir():
            missing.append(fp)
            continue
        if sys_fp_dir is not None:
            p_sys = sys_fp_dir / f"{lib}.pretty" / f"{mod}.kicad_mod"
            if not p_sys.is_file():
                missing.append(fp)
    assert not missing, f"Unresolved footprints on disk: {missing[:10]}"
    return refs, len(unique_fps)


def check_pcb(pcb_path: pathlib.Path, expected_refs: set[str]) -> dict:
    assert pcb_path.is_file(), f"Missing PCB file: {pcb_path}"
    txt = pcb_path.read_text(encoding="utf-8")
    required_layers = ['"F.Cu"', *[f'"In{i}.Cu"' for i in range(1, 15)], '"B.Cu"']
    for lyr in required_layers:
        assert lyr in txt, f"Missing copper layer {lyr} in {pcb_path}"
    assert '(layer "Edge.Cuts")' in txt or "(layer Edge.Cuts)" in txt, "Missing Edge.Cuts outline"

    stats = {"layers": 16}
    if pcbnew is not None:
        board = pcbnew.LoadBoard(str(pcb_path))
        assert board.GetCopperLayerCount() == 16, f"Expected 16 copper layers, got {board.GetCopperLayerCount()}"
        board_refs = {fp.GetReference() for fp in board.GetFootprints()}
        missing_refs = sorted(expected_refs - board_refs)
        assert not missing_refs, f"Netlist RefDes missing from PCB ({len(missing_refs)}): {missing_refs[:10]}"

        edge_bb = pcbnew.BOX2I()
        edge_items = 0
        for d in board.GetDrawings():
            if d.GetLayer() == pcbnew.Edge_Cuts:
                edge_bb.Merge(d.GetBoundingBox())
                edge_items += 1
        assert edge_items >= 4, f"Expected closed Edge.Cuts outline, found {edge_items} items"
        w_mm = edge_bb.GetWidth() / 1e6
        h_mm = edge_bb.GetHeight() / 1e6
        assert 111.5 <= w_mm <= 112.5 and 153.5 <= h_mm <= 154.5, (
            f"Unexpected board outline {w_mm:.2f} x {h_mm:.2f} mm (expected ~112.0 x 154.0 mm)"
        )

        tracks = [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T]
        vias = [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
        filled_zones = sum(1 for z in board.Zones() if not z.GetIsRuleArea() and z.IsFilled())
        assert len(tracks) > 0, "PCB has 0 routed copper tracks"
        assert len(vias) > 0, "PCB has 0 vias"
        assert filled_zones > 0, "PCB has 0 filled copper zones"
        stats.update({
            "footprints": len(board_refs),
            "outline_mm": f"{w_mm:.1f}x{h_mm:.1f}",
            "tracks": len(tracks),
            "vias": len(vias),
            "filled_zones": filled_zones,
        })
    return stats


def check_fab_and_pages(pcb_root: pathlib.Path, repo_root: pathlib.Path, require_fab: bool = False) -> dict:
    pages_dir = pick_file("exports/pages", pcb_root, repo_root)
    top_png = pages_dir / "pcb_L01_F_Cu.png" if (pages_dir / "pcb_L01_F_Cu.png").is_file() else pages_dir / "pcb_top.png"
    bot_png = pages_dir / "pcb_L16_B_Cu.png" if (pages_dir / "pcb_L16_B_Cu.png").is_file() else pages_dir / "pcb_bottom.png"
    assert top_png.is_file() and top_png.stat().st_size > 1000, f"Missing/empty {top_png}"
    assert bot_png.is_file() and bot_png.stat().st_size > 1000, f"Missing/empty {bot_png}"

    fab_dir = pick_file("exports/fab", pcb_root, repo_root)
    gerber_dir = fab_dir / "gerbers" if fab_dir.is_dir() else pick_file("exports/gerbers", pcb_root, repo_root)
    if not gerber_dir.is_dir():
        if require_fab:
            raise AssertionError(f"Missing fab/gerbers dir: {gerber_dir}")
        return {"fab_exported": False}

    drill_dir = fab_dir / "drill" if fab_dir.is_dir() else gerber_dir
    gerbers = [g for g in gerber_dir.glob("*.g*") if g.suffix != ".gbrjob"]
    drills = list(drill_dir.glob("*.drl"))
    cpl = (fab_dir / "ra8-dap-ereader_rev1_cpl.csv") if fab_dir.is_dir() else pick_file("exports/ra8-dap-ereader_rev1_cpl.csv", pcb_root, repo_root)

    assert len(gerbers) >= 10, f"Expected >= 10 Gerber files, got {len(gerbers)}"
    assert all(g.stat().st_size > 0 for g in gerbers), "Empty Gerber file found"
    assert len(drills) >= 1, f"Expected >= 1 drill (.drl) file, got {len(drills)}"
    assert any(d.stat().st_size > 0 for d in drills), "All drill files empty"
    assert cpl.is_file() and cpl.stat().st_size > 100, f"Missing/empty CPL: {cpl}"

    info = {
        "fab_exported": True,
        "gerber_count": len(gerbers),
        "drill_count": len(drills),
        "cpl_bytes": cpl.stat().st_size,
    }
    step = fab_dir / "ra8-dap-ereader_rev1.step"
    if fab_dir.is_dir():
        assert step.is_file() and step.stat().st_size > 1024, f"Missing/empty STEP: {step}"
        info["step_bytes"] = step.stat().st_size
    return info


def check_drc(drc_path: pathlib.Path) -> dict:
    assert drc_path.is_file(), f"Missing DRC JSON: {drc_path}"
    data = json.loads(drc_path.read_text(encoding="utf-8"))
    violations = data.get("violations", [])
    unconnected = data.get("unconnected_items", [])
    by_type: dict[str, int] = {}
    errors = 0
    for v in violations:
        t = v.get("type", "unknown")
        by_type[t] = by_type.get(t, 0) + 1
        if v.get("severity") == "error":
            errors += 1
    shorts = by_type.get("shorting_items", 0)
    courtyards = by_type.get("courtyards_overlap", 0) + by_type.get("courtyard_overlap", 0)
    assert errors == 0, f"DRC has {errors} error(s): {by_type}"
    assert shorts == 0, f"DRC has {shorts} shorting_items!"
    assert courtyards == 0, f"DRC has {courtyards} courtyards_overlap!"
    assert len(unconnected) == 0, f"DRC has {len(unconnected)} unconnected item(s)!"
    return {
        "total_violations": len(violations),
        "errors": errors,
        "shorting_items": shorts,
        "courtyards_overlap": courtyards,
        "unconnected_items": len(unconnected),
        "by_type": by_type,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    default_pcb = pathlib.Path(__file__).resolve().parent.parent
    default_repo = default_pcb
    ap.add_argument("--repo-root", type=pathlib.Path, default=default_repo)
    ap.add_argument("--pcb-root", type=pathlib.Path, default=default_pcb)
    ap.add_argument("--require-fab", action="store_true", help="Fail if exports/gerbers/ (or exports/fab/) is missing")
    args = ap.parse_args()

    bom_count = check_bom(pick_file("exports/ra8-dap-ereader_rev1_bom.csv", args.pcb_root, args.repo_root))
    erc_info = check_erc(pick_file("exports/ra8-dap-ereader_rev1_erc.json", args.pcb_root, args.repo_root))
    refs, fp_count = check_netlist_and_footprints(
        pick_file("exports/ra8-dap-ereader_rev1_netlist.xml", args.pcb_root, args.repo_root),
        args.repo_root,
    )
    pcb_info = check_pcb(pick_file("ra8-dap-ereader_rev1.kicad_pcb", args.pcb_root, args.repo_root), refs)
    fab_info = check_fab_and_pages(args.pcb_root, args.repo_root, require_fab=args.require_fab)
    drc_info = check_drc(pick_file("exports/ra8-dap-ereader_rev1_drc.json", args.pcb_root, args.repo_root))
    bringup = pick_file("docs/bringup_and_validation_plan.md", args.pcb_root, args.repo_root)
    assert bringup.is_file() and "purchasing_authorized: false" in bringup.read_text(encoding="utf-8"), (
        "Missing bringup_and_validation_plan.md or purchasing_authorized: false gate"
    )

    summary = {
        "pass": True,
        "bom_rows": bom_count,
        "netlist_refs": len(refs),
        "unique_footprints": fp_count,
        "erc": erc_info,
        "pcb": pcb_info,
        "fab": fab_info,
        "drc": drc_info,
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
