#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Brighton Sikarskie
"""Hard mains-safety, BOM, ERC, DRC, and Phase 0 spec verification gate (RA8FW-2088).

Reads forbidden part patterns and isolation requirements from ``specs/bom_sourcing.json``
(single source of truth) while enforcing IEC 60335-2-15 PD3 floor invariants, zero blank
BOM fields, mandatory safety MPNs, ``purchasing_authorized: false``, and ERC/DRC/BOM exports.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
ESPRESSO_ROOT = SCRIPTS_DIR.parent
REPO_ROOT = ESPRESSO_ROOT.parent
DEFAULT_SPECS = ESPRESSO_ROOT / "specs"
DEFAULT_BRINGUP_DOC = ESPRESSO_ROOT / "docs" / "bringup_and_validation_plan.md"
AUTO_EXPORT_DIRS = (
    ESPRESSO_ROOT / "hv" / "exports",
    ESPRESSO_ROOT / "ui" / "exports",
)
for _p in (REPO_ROOT, SCRIPTS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from check_espresso_pinmux import check_pinmux  # noqa: E402
from check_espresso_power_budget import check_power_budget  # noqa: E402
from libs.hwcheck import (  # noqa: E402
    REQUIRED_BOM_FIELDS,
    check_bom_completeness,
    check_purchasing_hold,
    load_json_spec,
    parse_bom_csv,
    parse_erc_json,
)

MANDATORY_SAFETY_MPNS = (
    "R7KA8D2KFLCAC",
    "ESP32-C6-WROOM-1-N8",
    "ABS07-32.768KHZ-1-T",
    "RAC15-05SK",
    "0326015.MXP",
    "02183.15MXP",
    "V150LA20AP",
    "G2RL-1A-E DC5",
    "G3NA-220B",
    "BTA16-600BW",
    "MOC3052TVM",
    "BTA08-600SW",
    "MOC3063TVM",
    "H11AA1TVM",
    "TPS3823",
    "SN74LVC1G74",
    "MAX31865",
    "NAU7802",
    "87832-3420",
    "NCP18XH103F03RB",
)

# IEC 60335-2-15 PD3 / FR-4 Group IIIa statutory safety floor invariants
_IEC_SAFETY_FLOOR = {
    "min_creepage_mm": 8.0,
    "min_clearance_mm": 6.0,
    "min_milled_slot_mm": 2.0,
    "isolation_test_kvac": 4.0,
}
EXPECTED_ISO_VIOLATIONS = 4
EXPECTED_BLANK_VIOLATIONS = 2


def load_forbidden_patterns(bom_data: dict[str, object] | None = None, specs_dir: Path = DEFAULT_SPECS) -> tuple[str, ...]:
    """Load forbidden part patterns from ``specs/bom_sourcing.json``."""
    data = bom_data if bom_data is not None else load_json_spec(specs_dir / "bom_sourcing.json")
    raw = data.get("forbidden_parts", [])
    patterns: list[str] = []
    if isinstance(raw, list):
        for item in raw:
            pat = item.get("pattern") if isinstance(item, dict) else str(item)
            if pat:
                patterns.append(str(pat).upper())
    return tuple(patterns)


def check_isolation_spec(bom_data: dict[str, object]) -> list[str]:
    """Enforce IEC 60335-2-15 PD3 / FR-4 Group IIIa barrier geometry minimums."""
    iso = bom_data.get("mains_isolation_spec", {})
    if not isinstance(iso, dict):
        return ["Missing mains_isolation_spec object"]
    labels = (
        ("min_creepage_mm", "Creepage", "mm"),
        ("min_clearance_mm", "Clearance", "mm"),
        ("min_milled_slot_mm", "Milled slot", "mm"),
        ("isolation_test_kvac", "Isolation test", "kVAC"),
    )
    errors: list[str] = []
    for key, label, unit in labels:
        floor = _IEC_SAFETY_FLOOR[key]
        val = float(iso.get(key, 0.0))
        if val < floor:
            errors.append(f"{label} {iso.get(key)} {unit} < {floor} {unit}")
    return errors


def check_purchasing_gate(specs_dir: Path, bringup_doc: Path = DEFAULT_BRINGUP_DOC) -> list[str]:
    """Enforce purchasing_authorized: false across all Phase 0 specs and bringup plan."""
    spec_paths = [specs_dir / name for name in ("bom_sourcing.json", "power_budget.json", "pinmux.json")]
    return check_purchasing_hold(bringup_doc, spec_paths)


def check_bom_rows(
    rows: Sequence[dict[str, object]],
    *,
    require_mandatory: bool = True,
    forbidden_patterns: Sequence[str] | None = None,
) -> list[str]:
    """Enforce zero blank BOM fields, zero forbidden parts (from bom_sourcing.json), and mandatory MPNs."""
    if not rows:
        return ["BOM has zero components"]

    banned_list = (
        tuple(p.upper() for p in forbidden_patterns)
        if forbidden_patterns is not None
        else load_forbidden_patterns()
    )
    if not banned_list:
        return ["specs/bom_sourcing.json forbidden_parts list must not be empty"]

    errors = check_bom_completeness(rows, REQUIRED_BOM_FIELDS)
    all_mpns: list[str] = []
    for idx, row in enumerate(rows, start=1):
        ref = str(row.get("Reference", f"row-{idx}")).strip()
        blob = " ".join(str(row.get(f, "")) for f in REQUIRED_BOM_FIELDS).upper()
        errors.extend(
            f"Forbidden part {banned!r} found in component {ref}: {blob}"
            for banned in banned_list
            if banned in blob
        )
        all_mpns.append(str(row.get("Manufacturer_Part_Number", "")).upper())

    if require_mandatory:
        joined = " | ".join(all_mpns)
        errors.extend(
            f"Mandatory safety component {req!r} missing from BOM"
            for req in MANDATORY_SAFETY_MPNS
            if req.upper() not in joined
        )

    return errors


def check_erc_json(erc_path: Path) -> list[str]:
    """Enforce 0 ERC errors AND 0 ERC warnings on a KiCad ERC JSON report."""
    summary = parse_erc_json(erc_path)
    return [
        f"ERC {item['severity']} on {erc_path.name} ({item['sheet'] or '?'}): "
        f"{item['type'] or '?'} - {item['description']}"
        for item in (*summary.errors, *summary.warnings)
    ]


def check_drc_json(drc_path: Path) -> list[str]:
    """Enforce 0 DRC errors (including creepage/clearance/unconnected) on KiCad DRC JSON."""
    data = load_json_spec(drc_path)
    errors: list[str] = []
    for key in ("violations", "unconnected_items", "schematic_parity"):
        for item in data.get(key, []):
            sev = str(item.get("severity", "error")).lower()
            if sev == "error":
                errors.append(
                    f"DRC error on {drc_path.name} ({key}): "
                    f"{item.get('type', '?')} - {item.get('description', '')}"
                )
    return errors


def check_bom_csv(csv_path: Path, forbidden_patterns: Sequence[str] | None = None) -> list[str]:
    """Validate an exported KiCad CSV BOM with zero blank fields, positive Qty, and zero banned parts."""
    rows: list[dict[str, object]] = list(parse_bom_csv(csv_path))
    errors = check_bom_rows(rows, require_mandatory=False, forbidden_patterns=forbidden_patterns)
    for idx, row in enumerate(rows, start=1):
        ref = str(row.get("Reference", f"row-{idx}")).strip()
        qty_raw = str(row.get("Qty", "")).strip()
        if not qty_raw.isdigit() or int(qty_raw) < 1:
            errors.append(f"Invalid/blank Qty {qty_raw!r} on {csv_path.name} component {ref}")
    return errors


def check_kicad_pro_erc_and_netclasses(espresso_root: Path = ESPRESSO_ROOT) -> list[str]:
    """Enforce no disabled ERC rules and hierarchical-safe HV mains netclass patterns."""
    errors: list[str] = []
    for rel in ("ui/espresso_ui_rev1.kicad_pro", "hv/espresso_hv.kicad_pro"):
        pro_path = espresso_root / rel
        if not pro_path.is_file():
            continue
        data = load_json_spec(pro_path)
        sevs = (data.get("erc") or {}).get("rule_severities") or {}
        for rule, sev in sevs.items():
            if str(sev).lower() == "ignore":
                errors.append(f"{rel} disables ERC rule {rule!r}")
        if rel.startswith("hv/"):
            patterns = (data.get("net_settings") or {}).get("netclass_patterns") or []
            hv_pats = [str(p.get("pattern", "")) for p in patterns if p.get("netclass") == "HV_MAINS_AC"]
            if "AC_*" in hv_pats:
                errors.append("hv/espresso_hv.kicad_pro uses unsafe bare 'AC_*' pattern (matches AC_ZEROCROSS_IRQ)")
            for req in ("*AC_LINE*", "*AC_NEUTRAL*", "*AC_HEATER*", "*AC_PUMP*", "*AC_SOL*"):
                if req not in hv_pats:
                    errors.append(f"hv/espresso_hv.kicad_pro missing HV_MAINS_AC pattern {req!r}")
            for selv_net in ("PUMP_TRIAC_CTRL", "SOLENOID_TRIAC_CTRL", "AC_ZEROCROSS_IRQ"):
                bad_matches = [pat for pat in hv_pats if fnmatch.fnmatch(selv_net, pat)]
                if bad_matches:
                    errors.append(
                        f"hv/espresso_hv.kicad_pro HV_MAINS_AC pattern(s) {bad_matches} "
                        f"incorrectly match SELV net {selv_net!r}"
                    )
    return errors


def _check_export_dir(exports_dir: Path, forbidden_patterns: Sequence[str]) -> list[str]:
    errors: list[str] = []
    if not exports_dir.is_dir():
        return errors
    for erc in sorted(exports_dir.glob("*erc*.json")):
        errors.extend(check_erc_json(erc))
    for drc in sorted(exports_dir.glob("*drc*.json")):
        errors.extend(check_drc_json(drc))
    for bom_csv in sorted(exports_dir.glob("*bom*.csv")):
        errors.extend(check_bom_csv(bom_csv, forbidden_patterns=forbidden_patterns))
    return errors


def run_gate(
    specs_dir: Path,
    exports_dir: Path | None = None,
    bringup_doc: Path = DEFAULT_BRINGUP_DOC,
) -> list[str]:
    """Run the complete mains-safety, pinmux, power-budget, BOM, procurement, and ERC/DRC gate."""
    errors: list[str] = []
    bom_data = load_json_spec(specs_dir / "bom_sourcing.json")
    forbidden_patterns = load_forbidden_patterns(bom_data, specs_dir)

    errors.extend(check_isolation_spec(bom_data))
    errors.extend(check_purchasing_gate(specs_dir, bringup_doc))
    errors.extend(
        check_bom_rows(
            bom_data.get("components", []),
            require_mandatory=True,
            forbidden_patterns=forbidden_patterns,
        )
    )
    errors.extend(check_pinmux(specs_dir / "pinmux.json"))
    errors.extend(check_power_budget(specs_dir / "power_budget.json"))
    errors.extend(check_kicad_pro_erc_and_netclasses(ESPRESSO_ROOT))

    checked_dirs = [d for d in AUTO_EXPORT_DIRS if d.is_dir()]
    if exports_dir is not None and exports_dir.is_dir() and exports_dir not in checked_dirs:
        checked_dirs.append(exports_dir)
    for d in checked_dirs:
        errors.extend(_check_export_dir(d, forbidden_patterns))

    return errors


def _selftest_erc_drc_and_procurement(failures: list[str]) -> None:
    with tempfile.TemporaryDirectory(prefix="espresso-safety-selftest-") as raw:
        tmp = Path(raw)
        clean_erc = tmp / "clean_erc.json"
        clean_erc.write_text(json.dumps({"sheets": [{"path": "/", "violations": []}]}), "ascii")
        if check_erc_json(clean_erc):
            failures.append("Clean ERC fixture failed")

        warn_viol = {"severity": "warning", "type": "pin_not_driven", "description": "x"}
        warn_erc = tmp / "warn_erc.json"
        warn_erc.write_text(json.dumps({"sheets": [{"path": "/", "violations": [warn_viol]}]}), "ascii")
        if not check_erc_json(warn_erc):
            failures.append("ERC warning fixture failed to trip gate")

        drc_viol = {"severity": "error", "type": "clearance", "description": "HV < 6.0mm"}
        bad_drc = tmp / "bad_drc.json"
        bad_drc.write_text(json.dumps({"violations": [drc_viol]}), "ascii")
        if not check_drc_json(bad_drc):
            failures.append("DRC error fixture failed to trip gate")

        bad_doc = tmp / "bringup.md"
        bad_doc.write_text("purchasing_authorized: true\n", encoding="utf-8")
        if not check_purchasing_gate(DEFAULT_SPECS, bad_doc):
            failures.append("purchasing_authorized: true fixture failed to trip gate")


def run_selftest() -> int:
    """Prove every safety gate passes on clean fixtures and fails on every violation."""
    failures: list[str] = []

    live_errors = run_gate(DEFAULT_SPECS)
    if live_errors:
        failures.append(f"Live Phase 0 specs failed: {live_errors}")

    _selftest_erc_drc_and_procurement(failures)

    bad_iso = {
        "mains_isolation_spec": {
            "min_creepage_mm": 6.5,
            "min_clearance_mm": 5.0,
            "min_milled_slot_mm": 1.0,
            "isolation_test_kvac": 2.5,
        }
    }
    if len(check_isolation_spec(bad_iso)) != EXPECTED_ISO_VIOLATIONS:
        failures.append("Isolation spec negative fixture did not catch all 4 violations")

    for banned in ("MOC3023", "HX711", "Fotek SSR-25DA"):
        row = {
            "Reference": "U99",
            "Value": banned,
            "Footprint": "DIP-6",
            "Manufacturer_Name": "BadVendor",
            "Manufacturer_Part_Number": banned,
        }
        if not check_bom_rows([row], require_mandatory=False):
            failures.append(f"Forbidden part {banned!r} failed to trip gate")

    blank_row = {
        "Reference": "R99",
        "Value": "10k",
        "Footprint": "",
        "Manufacturer_Name": "YAGEO",
        "Manufacturer_Part_Number": "",
    }
    if len(check_bom_rows([blank_row], require_mandatory=False)) < EXPECTED_BLANK_VIOLATIONS:
        failures.append("Blank BOM fields failed to trip gate")

    if failures:
        for msg in failures:
            print(f"SELFTEST FAIL: {msg}", file=sys.stderr)
        return 1

    print(
        "PASS check_espresso_safety --selftest: all positive and negative safety gates verified "
        "(creepage/clearance/slot, forbidden parts, blank BOM, purchasing_authorized: false, "
        "ERC/DRC)."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for the espresso mains-safety hard verification gate."""
    parser = argparse.ArgumentParser(description="Espresso mains-safety Phase 0 & PCB gate.")
    parser.add_argument("--specs-dir", type=Path, default=DEFAULT_SPECS)
    parser.add_argument("--exports-dir", type=Path, default=None)
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)

    if args.selftest:
        return run_selftest()

    errors = run_gate(args.specs_dir, args.exports_dir)
    if errors:
        for err in errors:
            print(f"FAIL espresso_safety: {err}", file=sys.stderr)
        return 1

    print(
        "PASS check_espresso_safety: 0 errors "
        "(>=8.0mm creepage, >=6.0mm clearance, >=2.0mm slot, 0 blank BOM, 0 banned parts, "
        "purchasing_authorized: false, pinmux & power budget locked)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
