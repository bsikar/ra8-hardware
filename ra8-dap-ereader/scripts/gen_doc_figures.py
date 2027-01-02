#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Generate IEEE / MIT-Press publication figures and asset index for the
RA8 Rev 1.0 Hardware Engineering Reference Manual (docs/design_doc/assets/).

Thin CLI dispatcher delegating figure generation to:
  - fig_common.py (IEEE matplotlib style, shared paths, libs/hwcheck spice harness)
  - fig_sim.py (8 real Ngspice 300-DPI IEEE simulation plots)
  - fig_plates.py (4 annotated 3D model showcase plates)
  - fig_cad_drawings.py (300-DPI dimensioned orthographic PCB & enclosure blueprints)
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from fig_cad_drawings import (  # noqa: E402
    gen_cad_detail_ports_buttons_optics,
    gen_enclosure_dimensioned_drawing,
    gen_pcb_critical_domains_detail,
    gen_pcb_dimensioned_drawing,
)
from fig_common import (  # noqa: E402
    ASSETS_MIRROR,
    ASSETS_V2,
    DS_ROOT,
    PAGES_DIR,
    RENDERS_DIR,
    REPO_ROOT,
    configure_ieee_style,
    find_ngspice,
)
from fig_plates import gen_3d_plates  # noqa: E402
from fig_sim import (  # noqa: E402
    gen_sim_p2_power_rails,
    gen_sim_p2_revpol_crowbar,
    gen_sim_p3_epd_fl_i2c,
    gen_sim_p4_audio_noise_snr,
    gen_sim_p4_dac_lpf_bode,
    gen_sim_p4_hp_amp_dc_guard,
    gen_sim_p4_oc_latch_k404,
    gen_sim_p4_trrs_mic,
)


def build_asset_index(sim_metrics: dict, plates_meta: dict, blueprints_meta: dict) -> dict:
    # Schematic pages (exports/pages/page_*.png)
    sch_pages = []
    if PAGES_DIR.is_dir():
        for p in sorted(PAGES_DIR.glob("page_*.png"), key=lambda x: int(x.stem.split("_")[1])):
            num = int(p.stem.split("_")[1])
            ch = 1 if num <= 8 else (2 if num <= 12 else (3 if num <= 18 else 4))
            sch_pages.append({
                "page": num,
                "chapter": ch,
                "typst_path": "/" + str(p.relative_to(REPO_ROOT)).replace("\\", "/"),
                "name": p.stem,
            })

    # Blender renders (exports/renders/*.png)
    renders = []
    if RENDERS_DIR.is_dir():
        for p in sorted(RENDERS_DIR.glob("*.png")):
            renders.append({
                "name": p.stem,
                "typst_path": "/" + str(p.relative_to(REPO_ROOT)).replace("\\", "/"),
            })

    # Clean datasheet crops (excluding any legacy audit overlays)
    ds_groups = {
        "ch1_mcu_mem": DS_ROOT / "ds_mcu_mem",
        "ch2_power": DS_ROOT / "ds_power",
        "ch3_periph": DS_ROOT / "ds_periph",
        "ch4_audio": DS_ROOT / "ds_audio",
    }
    datasheet_crops = {}
    for group_key, folder in ds_groups.items():
        entries = []
        if not folder.is_dir():
            datasheet_crops[group_key] = entries
            continue
        # Load existing caption metadata if present
        cap_map = {}
        for idx_name in ("index.json", "crops_index.json"):
            idx_fp = folder / idx_name
            if idx_fp.is_file():
                try:
                    raw = json.loads(idx_fp.read_text(encoding="utf-8"))
                    if isinstance(raw, list):
                        for item in raw:
                            fn = item.get("file") or item.get("png")
                            if fn:
                                cap_map[fn] = {
                                    "source": item.get("source") or item.get("source_pdf") or item.get("pdf", ""),
                                    "page": item.get("page"),
                                    "caption": item.get("caption", ""),
                                }
                except (OSError, json.JSONDecodeError) as exc:
                    print(f"Warning: skipping invalid datasheet manifest {idx_fp}: {exc}")

        for png in sorted(folder.glob("*.png")):
            low = png.name.lower()
            if "audit" in low or "defect" in low or "finding" in low:
                continue
            meta = cap_map.get(png.name, {})
            entries.append({
                "file": png.name,
                "typst_path": "/" + str(png.relative_to(REPO_ROOT)).replace("\\", "/"),
                "source_pdf": meta.get("source", ""),
                "page": meta.get("page"),
                "caption": meta.get("caption", ""),
            })
        datasheet_crops[group_key] = entries

    # Prefix sim_plots & models_3d_plates with Typst root-relative "/"
    sim_out = {}
    for k, v in sim_metrics.items():
        d = dict(v)
        d["typst_path"] = "/" + d.pop("file")
        sim_out[k] = d

    plates_out = {}
    for k, v in plates_meta.items():
        d = dict(v)
        d["typst_path"] = "/" + d.pop("file")
        plates_out[k] = d

    blueprints_out = {}
    for k, v in blueprints_meta.items():
        d = dict(v)
        d["typst_path"] = "/" + d.pop("file")
        blueprints_out[k] = d

    return {
        "schema_version": "2.0",
        "typst_root_note": "Compile with `typst compile --root . docs/chip_verification_manual/main.typ ...`; all typst_path values are repo-root-relative starting with '/'.",
        "sim_plots": sim_out,
        "models_3d_plates": plates_out,
        "dimensioned_blueprints": blueprints_out,
        "schematic_pages": sch_pages,
        "blender_renders": renders,
        "datasheet_crops": datasheet_crops,
    }


def sync_assets_mirror() -> int:
    """Mirror generated V2 plots/blueprints and all 21 schematic pages into assets/."""
    ASSETS_MIRROR.mkdir(parents=True, exist_ok=True)
    copied = 0
    for png in ASSETS_V2.glob("*.png"):
        shutil.copy2(png, ASSETS_MIRROR / png.name)
        copied += 1
    if PAGES_DIR.is_dir():
        for png in PAGES_DIR.glob("page_*.png"):
            shutil.copy2(png, ASSETS_MIRROR / png.name)
            copied += 1
    return copied


def main() -> int:
    ASSETS_V2.mkdir(parents=True, exist_ok=True)
    configure_ieee_style()
    ngspice_bin = find_ngspice()

    print("Running Ngspice simulations & generating 300-DPI IEEE plots (8 total)...")
    sim_metrics = {
        "sim_p2_power_rails": gen_sim_p2_power_rails(ngspice_bin),
        "fig_spice_revpol_crowbar": gen_sim_p2_revpol_crowbar(ngspice_bin),
        "sim_p3_epd_fl_i2c": gen_sim_p3_epd_fl_i2c(ngspice_bin),
        "sim_p4_dac_lpf_bode": gen_sim_p4_dac_lpf_bode(ngspice_bin),
        "sim_p4_audio_noise_snr": gen_sim_p4_audio_noise_snr(ngspice_bin),
        "sim_p4_hp_amp_dc_guard": gen_sim_p4_hp_amp_dc_guard(ngspice_bin),
        "fig_spice_oc_latch_k404": gen_sim_p4_oc_latch_k404(ngspice_bin),
        "fig_spice_trrs_mic": gen_sim_p4_trrs_mic(ngspice_bin),
    }

    print("Generating annotated 3D model showcase plates (Ch1-Ch4)...")
    plates_meta = gen_3d_plates()

    print("Generating 300-DPI dimensioned orthographic blueprints (V2.5 Enclosure & Detail Sheets)...")
    # Keep pcb_dimensioned_drawing.png from existing run until post-router if flag set;
    # here regenerate V2.5 enclosure + CAD detail + critical domains, preserving existing PCB blueprint metadata.
    pcb_bp_path = ASSETS_V2 / "pcb_dimensioned_drawing.png"
    blueprints_meta = {
        "pcb_dimensioned_drawing": {
            "file": str(pcb_bp_path.relative_to(REPO_ROOT)).replace("\\", "/"),
            "board_mm": [112.0, 154.0, 1.6],
            "stackup_code": "JLC08161H-3313",
            "caption": "Dimensioned orthographic PCB blueprint (112.00 x 154.00 mm, R2.00 corners), mounting holes MH1-MH4, edge I/O datums, RF keepouts, Quiet SE Analog Bay, test-point map, and JLC08161H-3313 8-layer dielectric stackup (8-layer layout blueprint).",
        } if pcb_bp_path.is_file() else gen_pcb_dimensioned_drawing(),
        "enclosure_dimensioned_drawing": gen_enclosure_dimensioned_drawing(),
        "cad_detail_ports_buttons_optics": gen_cad_detail_ports_buttons_optics(),
        "pcb_critical_domains_detail": gen_pcb_critical_domains_detail(),
    }

    print("Writing complete asset & datasheet index and syncing assets/ mirror...")
    index = build_asset_index(sim_metrics, plates_meta, blueprints_meta)
    idx_path = ASSETS_V2 / "index.json"
    idx_path.write_text(json.dumps(index, indent=2), encoding="utf-8")
    n_mir = sync_assets_mirror()
    shutil.copy2(idx_path, ASSETS_MIRROR / "index.json")

    print(json.dumps({"sim_metrics": sim_metrics, "blueprints": blueprints_meta}, indent=2))
    print(f"Wrote {idx_path.relative_to(REPO_ROOT)} & mirrored {n_mir} PNGs to {ASSETS_MIRROR.relative_to(REPO_ROOT)}/ "
          f"({len(index['schematic_pages'])} sch pages, "
          f"{sum(len(v) for v in index['datasheet_crops'].values())} datasheet crops, "
          f"{len(index['sim_plots'])} sim plots, "
          f"{len(index['models_3d_plates'])} 3D plates, "
          f"{len(index['dimensioned_blueprints'])} blueprints)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
