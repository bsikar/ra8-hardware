# SPDX-License-Identifier: MIT
"""Common hardware verification gates: RefDes bounds, BOM completeness, DRC, and procurement hold."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from .kicad_parse import DrcSummary, parse_drc_json

DEFAULT_FORBIDDEN_ERC_TYPES = frozenset(
    {
        "lib_symbol_mismatch",
        "power_pin_not_driven",
        "pin_not_connected",
        "pin_not_driven",
        "hier_label_mismatch",
        "unconnected_wire_endpoint",
        "missing_unit",
        "missing_power_pin",
        "same_local_global_label",
        "wire_dangling",
        "label_dangling",
        "endpoint_off_grid",
    }
)

REQUIRED_BOM_FIELDS = (
    "Reference",
    "Value",
    "Footprint",
    "Manufacturer_Name",
    "Manufacturer_Part_Number",
)


def load_json_spec(path: Path) -> dict[str, Any]:
    """Load a UTF-8 JSON specification file."""
    return json.loads(path.read_text(encoding="utf-8"))


def check_refdes_range(
    ref: str,
    ranges: Mapping[str, Sequence[int]],
    *,
    pattern: str = r"^(#PWR|#FLG|[A-Z]+)(\d+)[A-Z]?$",
    subsystem: str = "",
) -> tuple[bool, str]:
    """Validate that a KiCad RefDes prefix and number fall within allowed ``ranges``."""
    m = re.fullmatch(pattern, ref)
    label = f"{subsystem} " if subsystem else ""
    if not m:
        return False, f"Invalid {label}RefDes format: {ref!r}"
    prefix, num_s = m.group(1), m.group(2)
    num = int(num_s)
    if prefix not in ranges:
        return False, f"Disallowed {label}RefDes prefix {prefix!r} in {ref!r}"
    lo, hi = int(ranges[prefix][0]), int(ranges[prefix][1])
    if not (lo <= num <= hi):
        return False, f"RefDes {ref!r} outside {label}range [{lo}..{hi}]"
    return True, ""


def check_bom_completeness(
    rows: Sequence[Mapping[str, object]],
    required_fields: Sequence[str] = REQUIRED_BOM_FIELDS,
) -> list[str]:
    """Return error messages for any blank required BOM field across ``rows``."""
    errors: list[str] = []
    for idx, row in enumerate(rows, start=1):
        ref = str(row.get("Reference", f"row-{idx}")).strip()
        for col in required_fields:
            if not str(row.get(col, "")).strip():
                errors.append(f"Blank BOM field {col!r} on component {ref}")
    return errors


def check_purchasing_hold(
    bringup_doc: Path,
    spec_paths: Sequence[Path] = (),
) -> list[str]:
    """Enforce ``purchasing_authorized: false`` across spec JSONs and the bringup plan."""
    errors: list[str] = []
    for spec_path in spec_paths:
        if not spec_path.is_file():
            errors.append(f"Missing spec file: {spec_path}")
            continue
        data = load_json_spec(spec_path)
        if data.get("purchasing_authorized") is not False:
            errors.append(f"{spec_path.name} must have purchasing_authorized: false")

    if not bringup_doc.is_file():
        errors.append(f"Missing bringup plan: {bringup_doc}")
    elif "purchasing_authorized: false" not in bringup_doc.read_text(encoding="utf-8"):
        errors.append(f"{bringup_doc.name} missing mandatory 'purchasing_authorized: false'")
    return errors


def run_drc_gate(drc_path: Path, bringup_path: Path | None = None) -> DrcSummary:
    """Enforce zero DRC errors/shorts/courtyards/isolated copper/real parity/unconnected + hold."""
    if not drc_path.is_file():
        raise AssertionError(f"Missing DRC JSON: {drc_path}")
    summary = parse_drc_json(drc_path)
    assert not summary.errors, f"DRC errors present: {summary.errors[:5]}"
    assert not summary.shorting_items, f"DRC shorting_items present: {summary.shorting_items[:5]}"
    assert not summary.courtyard_overlaps, (
        f"DRC courtyard overlaps present: {summary.courtyard_overlaps[:5]}"
    )
    assert not summary.isolated_copper, (
        f"DRC isolated_copper islands present: {summary.isolated_copper[:5]}"
    )
    assert not summary.real_parity, (
        f"Real DRC schematic_parity issues present: {summary.real_parity[:5]}"
    )
    assert not summary.unconnected_items, (
        f"DRC unconnected_items present: {summary.unconnected_items[:5]}"
    )
    if bringup_path is not None:
        hold_errors = check_purchasing_hold(bringup_path)
        assert not hold_errors, "; ".join(hold_errors)
    return summary
