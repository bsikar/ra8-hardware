#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Standalone & integrated verification script for Audio schematics (RA8HW-74 / 90 / 91 / 92).

Data-driven validator reading Audio sheets, RefDes ranges, cross-sheet power rails,
mandatory MPN/value/footprint contracts, and pin-net assertions from
``specs/board_verification_spec.json`` and ``specs/power_budget.json``.
"""

from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys
import tempfile

_REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from libs.hwcheck import (  # noqa: E402
    REQUIRED_BOM_FIELDS,
    Netlist,
    check_bom_completeness,
    check_refdes_range,
    find_kicad_cli,
    find_kicad_sys_fp_dir,
    find_repo_libs_dir,
    load_json_spec,
    parse_bom_csv,
    parse_erc_json,
    parse_netlist_xml,
    parse_sch_symbols,
    resolve_footprint,
)

_FORBIDDEN_STANDALONE_ERC_WARNINGS = frozenset(
    {"lib_symbol_mismatch", "endpoint_off_grid", "multiple_net_names", "same_local_global_label", "pin_to_pin"}
)


def export_and_check_erc(
    kcli: pathlib.Path | None,
    sch_path: pathlib.Path,
    tmpdir: pathlib.Path,
    cross_sheet_power_rails: set[str],
) -> Netlist:
    net_xml = tmpdir / f"net_{sch_path.stem}.xml"
    txt = sch_path.read_text(encoding="utf-8")
    pwr_ref_to_val = {
        s["ref"]: s["val"] for s in parse_sch_symbols(txt) if s["ref"].startswith("#PWR")
    }

    root_sch = sch_path.parent / "ra8-dap-ereader_rev1.kicad_sch"
    if root_sch.is_file() and "audio_digital.kicad_sch" in root_sch.read_text(encoding="utf-8"):
        erc_json = sch_path.parent / "exports" / "ra8-dap-ereader_rev1_erc.json"
        assert erc_json.is_file(), f"Missing integrated ERC report: {erc_json}"
        erc = parse_erc_json(erc_json)
        assert erc.error_count == 0, f"Integrated ERC errors: {erc.errors[:5]}"
    else:
        assert kcli is not None, "kicad-cli not found; set KICAD_CLI env var for standalone subsheet ERC"
        erc_json = tmpdir / f"erc_{sch_path.stem}.json"
        subprocess.run(
            [str(kcli), "sch", "erc", "--format", "json", "--severity-all", "-o", str(erc_json), str(sch_path)],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        erc = parse_erc_json(erc_json, forbidden_types=_FORBIDDEN_STANDALONE_ERC_WARNINGS)
        errors = []
        for err in erc.errors:
            if err["type"] == "power_pin_not_driven":
                items = err.get("items", [])
                desc = items[0].get("description", "") if items else ""
                m_pwr = re.search(r"Symbol (#PWR\d+) Pin 1", desc)
                if m_pwr and pwr_ref_to_val.get(m_pwr.group(1)) in cross_sheet_power_rails:
                    continue
            errors.append((err["type"], err["description"]))
        forbidden_warnings = [
            (w["type"], w["description"]) for w in erc.forbidden if w["severity"] != "error"
        ]
        assert not errors, f"ERC errors in {sch_path.name}: {errors}"
        assert not forbidden_warnings, f"ERC structural warnings in {sch_path.name}: {forbidden_warnings}"

    if kcli is None:
        exports_dir = sch_path.parent / "exports"
        integ_net = exports_dir / "ra8-dap-ereader_rev1_netlist.xml"
        integ_bom = exports_dir / "ra8-dap-ereader_rev1_bom.csv"
        assert integ_net.is_file() and integ_bom.is_file(), (
            f"kicad-cli not found and committed integrated exports missing: {integ_net}, {integ_bom}"
        )
        bom_errs = check_bom_completeness(parse_bom_csv(integ_bom), REQUIRED_BOM_FIELDS)
        assert not bom_errs, "; ".join(bom_errs[:5])
        return parse_netlist_xml(integ_net)

    subprocess.run(
        [str(kcli), "sch", "export", "netlist", "--format", "kicadxml", "-o", str(net_xml), str(sch_path)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    bom_csv = tmpdir / f"bom_{sch_path.stem}.csv"
    subprocess.run(
        [
            str(kcli),
            "sch",
            "export",
            "bom",
            "--fields",
            "Reference,Value,Footprint,Manufacturer_Name,Manufacturer_Part_Number,${QUANTITY}",
            "--labels",
            "Reference,Value,Footprint,Manufacturer_Name,Manufacturer_Part_Number,QUANTITY",
            "-o",
            str(bom_csv),
            str(sch_path),
        ],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    bom_errs = check_bom_completeness(parse_bom_csv(bom_csv), (*REQUIRED_BOM_FIELDS, "QUANTITY"))
    assert not bom_errs, "; ".join(bom_errs[:5])
    return parse_netlist_xml(net_xml)


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Audio schematics & BOM/ERC/architecture.")
    parser.add_argument(
        "--root",
        type=pathlib.Path,
        default=pathlib.Path(__file__).resolve().parents[1],
        help="Device root directory containing audio schematics and exports/",
    )
    args = parser.parse_args()
    root = args.root.resolve()

    specs_dir = root / "specs"
    if not specs_dir.is_dir():
        specs_dir = pathlib.Path(__file__).resolve().parents[1] / "specs"
    spec = load_json_spec(specs_dir / "board_verification_spec.json")["audio"]
    power_budget = load_json_spec(specs_dir / "power_budget.json")

    sheets: list[str] = spec["sheets"]
    refdes_ranges = spec["refdes_ranges"]
    cross_sheet_power_rails = set(spec["cross_sheet_power_rails"])
    pb_rails = set(power_budget.get("rails", {}).keys())
    for rail in ("+5V0_AUDIO", "-5V0_AUDIO", "+12V0_HP", "-12V0_HP", "+3V3_AUDIO_DIG", "+0V9_XU316"):
        assert rail in pb_rails, f"power_budget.json missing expected audio rail {rail!r}"

    libs_dir = find_repo_libs_dir(root)
    local_sym = libs_dir / "symbols" / "Audio.kicad_sym"
    local_fp_root = libs_dir / "footprints"
    local_pretty = local_fp_root / "Audio.pretty"
    assert local_sym.exists(), f"Missing custom symbol library: {local_sym}"
    assert local_pretty.exists(), f"Missing custom footprint library: {local_pretty}"

    kcli = find_kicad_cli()
    sys_fp_dir = find_kicad_sys_fp_dir()

    seen_ref_units: set[tuple[str, str]] = set()
    all_parts: dict[str, list[dict[str, str]]] = {}
    netlists: dict[str, Netlist] = {}

    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td)
        for rel in sheets:
            sch_path = root / rel
            assert sch_path.exists(), f"Missing schematic sheet: {sch_path}"
            txt = sch_path.read_text(encoding="utf-8")
            assert '(paper "A3")' in txt or '(paper "A2")' in txt or '(paper "A1")' in txt, (
                f"{rel} is not A3/A2/A1 paper size"
            )

            syms = parse_sch_symbols(txt)
            assert syms, f"No placed symbols in {rel}"
            for sym in syms:
                ref = sym["ref"]
                ok_ref, ref_msg = check_refdes_range(
                    ref,
                    refdes_ranges,
                    pattern=r"^(#PWR|#FLG|MK|FB|TP|[UKQDCRLJVXY])(\d+)[A-Z]?$",
                    subsystem="Audio",
                )
                assert ok_ref, ref_msg
                key = (ref, sym["unit_str"])
                assert key not in seen_ref_units, f"Duplicate RefDes/unit {key} across sheets"
                seen_ref_units.add(key)

                if ref.startswith(("#PWR", "#FLG")):
                    continue

                props = dict(sym["props"])
                props["dnp"] = sym["dnp"]
                props["in_bom"] = sym["in_bom"]
                req_fields = ("Reference", "Value", "Footprint") if sym["in_bom"] == "no" else REQUIRED_BOM_FIELDS
                for req_field in req_fields:
                    assert props.get(req_field, "").strip() != "", f"Blank field {req_field!r} on {ref} in {rel}"

                ok_fp, _, fp_msg = resolve_footprint(props["Footprint"], local_fp_root, sys_fp_dir)
                assert ok_fp, f"Unresolved footprint on {ref}: {fp_msg}"
                all_parts.setdefault(ref, []).append(props)

            netlists[rel] = export_and_check_erc(kcli, sch_path, tmp, cross_sheet_power_rails)

    # Data-driven part metadata checks from board_verification_spec.json
    assert any("XU316-1024-QF60B-C24" in p["Value"] for p in all_parts.get("U400", [])), "Missing XU316 U400"
    for ref, mpn_sub in spec["expected_mpn_substrings"].items():
        got = all_parts[ref][0]["Manufacturer_Part_Number"]
        assert mpn_sub in got, f"{ref} MPN {got!r} missing expected {mpn_sub!r}"
    for ref, fp_sub in spec["expected_footprint_substrings"].items():
        got = all_parts[ref][0]["Footprint"]
        assert fp_sub in got, f"{ref} footprint {got!r} missing expected {fp_sub!r}"
    for ref, val_sub in spec["expected_value_substrings"].items():
        got = all_parts[ref][0]["Value"]
        assert val_sub in got, f"{ref} value {got!r} missing expected {val_sub!r}"
    for ref, exp_val in spec["expected_exact_values"].items():
        got = all_parts[ref][0]["Value"]
        assert got == exp_val, f"{ref} value {got!r} != {exp_val!r}"
    for r0 in spec["bt_populated_0r_refs"]:
        assert all_parts[r0][0]["dnp"] == "no" and all_parts[r0][0]["Value"] == "0R", (
            f"BT series resistor {r0} must be populated 0R"
        )

    # Build normalized net maps per sheet & verify data-driven pin-net assertions
    sheet_maps = {rel: nl.normalized_audio_maps() for rel, nl in netlists.items()}
    for rel, assertions in spec["sheet_pin_nets"].items():
        _, p2n = sheet_maps[rel]
        for ref, pin, exp_net in assertions:
            got = p2n.get((ref, pin))
            assert got == exp_net, f"{rel}: {ref}.{pin} expected {exp_net!r}, got {got!r}"

    dig_nets, dig_p2n = sheet_maps["audio_digital.kicad_sch"]
    dac_nets, dac_p2n = sheet_maps["audio_dac_iv.kicad_sch"]
    hp_nets, hp_p2n = sheet_maps["audio_headphones.kicad_sch"]
    guard_nets, guard_p2n = sheet_maps["audio_hp_guard_jacks_adc.kicad_sch"]

    # Relational / structural invariants not expressible as simple pin==net equality
    for old_pin in ("33", "35", "36"):
        assert dig_p2n.get(("U400", old_pin), "").startswith("unconnected-"), f"XU316 4-bit pin {old_pin} must be NC"
    assert {"+3V3_AUDIO_DIG", "/XU_QSPI_CSN"} == {dig_p2n.get(("R501", "1")), dig_p2n.get(("R501", "2"))}
    pll_net = dig_p2n[("U400", "22")]
    assert dig_p2n[("FB400", "2")] == pll_net and pll_net != "+0V9_XU316"
    assert dig_p2n[("C417", "1")] == pll_net and dig_p2n[("C484", "1")] == pll_net
    assert dig_p2n[("U404", "8")] == dig_p2n[("U404", "5")], "U404 VCCB must tie to EN"
    assert dac_p2n[("U424", "7")] == dac_p2n[("U415", "15")] and dac_p2n[("U424", "6")] == dac_p2n[("U415", "16")]
    assert dac_p2n[("U418", "1")] != "GND", "U418 FB_VSET must not short to GND"
    assert dac_p2n[("D404", "1")] == dac_p2n[("U419", "6")], "D404 catch diode polarity mismatch"
    assert dac_p2n.get(("U421", "6"), "").startswith("unconnected-"), "LT3094 VIOC (pin 6) must float (NC)"

    assert {hp_p2n[("R453", "1")], hp_p2n[("R453", "2")]} == {hp_p2n[("U438", "6")], "+3V3_MCU"}
    assert hp_p2n[("U438", "6")] != "PD_PWR_GOOD"
    assert hp_p2n[("R570", "1")] == hp_p2n[("U439", "4")], "R570 must bridge U439.Y -> AUDIO_IEM_EN"
    for uref in [f"U{n}" for n in range(429, 437)]:
        assert hp_p2n[(uref, "1")] != "-12V0_HP" and hp_p2n[(uref, "4")] == "-12V0_HP" and hp_p2n[(uref, "9")] == "-12V0_HP"
    ballast_022 = [r for r, plist in all_parts.items() if r.startswith("R") and "0.22R" in plist[0]["Value"]]
    assert len(ballast_022) == 8, f"Expected 8x 0.22R BUF634A ballast resistors, found {len(ballast_022)}"
    assert hp_p2n[("U437", "12")] == hp_p2n[("U437", "13")], "LT8582 SWA2(12) and SWB2(13) must tie together"

    for kref in ("K400", "K401"):
        for nc_pin in ("12", "22"):
            assert guard_p2n[(kref, nc_pin)] != "GND", f"{kref}.{nc_pin} must bleed via 100R, not short to GND"
    assert {guard_p2n[("R571", "1")], guard_p2n[("R571", "2")]} == {"/DET44_RAW", "/DET44_FILT"}
    assert "AUDIO_ADC_DATA" in guard_nets
    for d_clamp in ("D405", "D406", "D407", "D408"):
        assert guard_p2n[(d_clamp, "1")] == "GND" and guard_p2n[(d_clamp, "2")] == "+5V0_AUDIO"
    assert len(guard_nets.get("AUDIO_FAULT_N", set())) >= 10

    for sh_a, sh_b, sigs in spec["cross_sheet_signals"]:
        nets_a, nets_b = sheet_maps[sh_a][0], sheet_maps[sh_b][0]
        for sig in sigs:
            assert sig in nets_a and sig in nets_b, f"Cross-sheet signal {sig} missing between {sh_a} & {sh_b}"

    print(
        f"PASS check_audio: {len(all_parts)} unique components verified across 4 A2 sheets, "
        "0 ERC errors, all footprints resolved, TCA9617B/I_off/FSC-BT1058/ES9039Q2M/OPA1612/OPA1622/OPA1656+8xBUF634AIDDAR/G6K-2F-Y OK."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
