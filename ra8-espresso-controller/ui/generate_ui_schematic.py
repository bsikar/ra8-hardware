#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Brighton Sikarskie
"""Headless KiCad 10 schematic generator for the RA8D2 Espresso UI Carrier (RA8FW-2090).

Generates a complete 6-sheet hierarchical KiCad 10 project under ra8-espresso-controller/ui/:
  - espresso_ui_rev1.kicad_pro
  - sym-lib-table & fp-lib-table (reusing ${KIPRJMOD}/../../libs/... + local_lib/)
  - local_lib/espresso_ui_local.kicad_sym (RA8D2 289-BGA, ESP32-C6, TPS563201, TPS65150,
    TPS61169, ER-TFT070-6 50-pin FPC, GT911 CTP, USB-C DFU, ARM SWD, EC11, 26-pin HV harness)
  - 6 clean KiCad 10 S-expression schematics (RefDes 1-199 / 300-399; zero SDRAM):
      1. espresso_ui_rev1.kicad_sch          (Root block diagram + zero-SDRAM & RF callouts)
      2. sheet_02_ra8d2_power_clk_debug.kicad_sch
      3. sheet_03_ra8d2_io_pinmux.kicad_sch  (Ball-for-ball from ra8-espresso-controller/specs/pinmux.json)
      4. sheet_04_esp32c6_radio.kicad_sch
      5. sheet_05_display_tft_bias.kicad_sch
      6. sheet_06_rotary_harness.kicad_sch
"""

from __future__ import annotations

import json
import math
import uuid
from dataclasses import dataclass, field
from pathlib import Path

UI_DIR = Path(__file__).resolve().parent
ESPRESSO_DIR = UI_DIR.parent
SPECS_DIR = ESPRESSO_DIR / "specs"
LOCAL_LIB_DIR = UI_DIR / "local_lib"

NS = uuid.UUID("c7f9b2a1-4e82-4a91-9b34-2090e597e550")


def uid(key: str) -> str:
    return str(uuid.uuid5(NS, key))


def fmt_mm(v: float) -> str:
    return f"{round(v, 4):g}"


@dataclass
class PinDef:
    num: str
    name: str
    x: float
    y: float
    angle: int  # 0=right(pin on left), 180=left(pin on right), 90=up(bottom), 270=down(top)
    length: float = 2.54
    etype: str = "bidirectional"  # passive, bidirectional, power_in, power_out, input, output


@dataclass
class SymbolDef:
    lib_id: str  # e.g. "EspressoUI:RA8D2_PWR"
    ref_prefix: str
    value: str
    pins: list[PinDef]
    box_w: float
    box_h: float
    is_power: bool = False
    extra_graphics: list[str] = field(default_factory=list)


def render_symbol_def(sym: SymbolDef, embed_name: str | None = None) -> str:
    name = embed_name or sym.lib_id
    short_name = name.split(":", 1)[-1]
    hw = sym.box_w / 2.0
    hh = sym.box_h / 2.0
    lines: list[str] = []
    lines.append(f'\t\t(symbol "{name}"')
    if sym.is_power:
        lines.append("\t\t\t(power)")
        lines.append("\t\t\t(pin_numbers (hide yes))")
        lines.append("\t\t\t(pin_names (offset 0) (hide yes))")
    else:
        lines.append("\t\t\t(pin_names (offset 1.016))")
    lines.append("\t\t\t(exclude_from_sim no)")
    lines.append(f'\t\t\t(in_bom {"no" if sym.is_power else "yes"})')
    lines.append(f'\t\t\t(on_board {"no" if sym.is_power else "yes"})')
    ref_hide = " (hide yes)" if sym.is_power else ""
    val_y = (3.556 if sym.value != "GND" else -3.81) if sym.is_power else -(hh + 2.54)
    lines.append(
        f'\t\t\t(property "Reference" "{sym.ref_prefix}" (at 0 {fmt_mm(hh + 2.54)} 0){ref_hide}'
        " (effects (font (size 1.27 1.27))))"
    )
    lines.append(
        f'\t\t\t(property "Value" "{sym.value}" (at 0 {fmt_mm(val_y)} 0)'
        " (effects (font (size 1.016 1.016))))"
    )
    lines.append(
        f'\t\t\t(property "Footprint" "" (at 0 {fmt_mm(-(hh + 5.08))} 0) (hide yes)'
        " (effects (font (size 1.27 1.27))))"
    )
    lines.append(
        '\t\t\t(property "Datasheet" "" (at 0 0 0) (hide yes) (effects (font (size 1.27 1.27))))'
    )

    # Graphics unit 0_1
    lines.append(f'\t\t\t(symbol "{short_name}_0_1"')
    if sym.is_power:
        if sym.value == "GND":
            lines.append(
                "\t\t\t\t(polyline (pts (xy 0 0) (xy 0 -1.27) (xy 1.27 -1.27) (xy 0 -2.54) (xy -1.27 -1.27) (xy 0 -1.27))"
                " (stroke (width 0.254) (type default)) (fill (type none)))"
            )
        elif sym.value == "PWR_FLAG":
            lines.append(
                "\t\t\t\t(polyline (pts (xy 0 0) (xy 0 1.27) (xy -1.016 2.286) (xy 0 3.302) (xy 1.016 2.286) (xy 0 1.27))"
                " (stroke (width 0.254) (type default)) (fill (type none)))"
            )
        else:
            lines.append(
                "\t\t\t\t(polyline (pts (xy -0.762 1.27) (xy 0 2.54) (xy 0.762 1.27))"
                " (stroke (width 0.254) (type default)) (fill (type none)))"
            )
            lines.append(
                "\t\t\t\t(polyline (pts (xy 0 0) (xy 0 2.54))"
                " (stroke (width 0.254) (type default)) (fill (type none)))"
            )
    else:
        lines.append(
            f"\t\t\t\t(rectangle (start {fmt_mm(-hw)} {fmt_mm(hh)}) (end {fmt_mm(hw)} {fmt_mm(-hh)})"
            " (stroke (width 0.254) (type default)) (fill (type background)))"
        )
    for g in sym.extra_graphics:
        lines.append(f"\t\t\t\t{g}")
    lines.append("\t\t\t)")

    # Pins unit 1_1
    lines.append(f'\t\t\t(symbol "{short_name}_1_1"')
    for p in sym.pins:
        lines.append(
            f"\t\t\t\t(pin {p.etype} line (at {fmt_mm(p.x)} {fmt_mm(p.y)} {p.angle})"
            f" (length {fmt_mm(p.length)})"
            f' (name "{p.name}" (effects (font (size 1.016 1.016))))'
            f' (number "{p.num}" (effects (font (size 1.016 1.016)))))'
        )
    lines.append("\t\t\t)")
    lines.append("\t\t)")
    return "\n".join(lines)


def make_ic_symbol(
    lib_id: str,
    ref_prefix: str,
    value: str,
    left_pins: list[tuple[str, str, str]],
    right_pins: list[tuple[str, str, str]],
    box_w: float = 25.4,
    pitch: float = 2.54,
    extra_graphics: list[str] | None = None,
) -> SymbolDef:
    n_rows = max(len(left_pins), len(right_pins), 2)
    # Guarantee >= 2.54 mm padding above top pin AND below bottom pin even for even n_rows
    hh = math.ceil((n_rows + 2) / 2.0) * 2.54
    box_h = hh * 2.0
    hw = round((box_w / 2.0) / 2.54) * 2.54
    box_w = hw * 2.0
    pins: list[PinDef] = []
    for idx, (num, pname, etype) in enumerate(left_pins):
        y = hh - (idx + 1) * pitch
        pins.append(PinDef(num=num, name=pname, x=-(hw + 2.54), y=y, angle=0, etype=etype))
    for idx, (num, pname, etype) in enumerate(right_pins):
        y = hh - (idx + 1) * pitch
        pins.append(PinDef(num=num, name=pname, x=(hw + 2.54), y=y, angle=180, etype=etype))
    return SymbolDef(
        lib_id=lib_id,
        ref_prefix=ref_prefix,
        value=value,
        pins=pins,
        box_w=box_w,
        box_h=box_h,
        extra_graphics=extra_graphics or [],
    )


def make_2pin_symbol(lib_id: str, ref_prefix: str, value: str, p1: str = "1", p2: str = "2") -> SymbolDef:
    return SymbolDef(
        lib_id=lib_id,
        ref_prefix=ref_prefix,
        value=value,
        box_w=5.08,
        box_h=2.54,
        pins=[
            PinDef(num=p1, name=p1, x=-5.08, y=0.0, angle=0, length=2.54, etype="passive"),
            PinDef(num=p2, name=p2, x=5.08, y=0.0, angle=180, length=2.54, etype="passive"),
        ],
    )


def make_power_symbol(rail_name: str) -> SymbolDef:
    is_flag = rail_name == "PWR_FLAG"
    etype = "power_out" if is_flag else "power_in"
    angle = 90 if rail_name != "GND" else 270
    return SymbolDef(
        lib_id=f"EspressoUI:{rail_name}",
        ref_prefix="#FLG" if is_flag else "#PWR",
        value=rail_name,
        box_w=2.54,
        box_h=2.54,
        is_power=True,
        pins=[PinDef(num="1", name=rail_name, x=0.0, y=0.0, angle=angle, length=0.0, etype=etype)],
    )


class SheetBuilder:
    def __init__(self, filename: str, title: str, sheet_uuid: str, paper: str = "A2", pwr_base: int = 100) -> None:
        self.filename = filename
        self.title = title
        self.sheet_uuid = sheet_uuid
        self.paper = paper
        self.used_symbols: dict[str, SymbolDef] = {}
        self.elements: list[str] = []
        self._pwr_idx = pwr_base
        self._flg_idx = pwr_base
        self._seq = 0

    def _next_id(self, tag: str) -> str:
        self._seq += 1
        return uid(f"{self.filename}:{tag}:{self._seq}")

    def add_text(self, text: str, x: float, y: float, size: float = 2.032) -> None:
        esc = text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        self.elements.append(
            f'\t(text "{esc}" (at {fmt_mm(x)} {fmt_mm(y)} 0)'
            f" (effects (font (size {fmt_mm(size)} {fmt_mm(size)})) (justify left))"
            f' (uuid "{self._next_id("txt")}"))'
        )

    def add_wire(self, x1: float, y1: float, x2: float, y2: float) -> None:
        if abs(x1 - x2) < 1e-6 and abs(y1 - y2) < 1e-6:
            return
        self.elements.append(
            f"\t(wire (pts (xy {fmt_mm(x1)} {fmt_mm(y1)}) (xy {fmt_mm(x2)} {fmt_mm(y2)}))"
            f' (stroke (width 0) (type default)) (uuid "{self._next_id("w")}"))'
        )

    def add_global_label(
        self, name: str, x: float, y: float, angle: int = 0, shape: str = "bidirectional"
    ) -> None:
        just = "right" if angle == 180 else "left"
        self.elements.append(
            f'\t(global_label "{name}" (shape {shape}) (at {fmt_mm(x)} {fmt_mm(y)} {angle})'
            f" (effects (font (size 1.016 1.016)) (justify {just}))"
            f' (uuid "{self._next_id("gl")}")'
            f'\t\t(property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))'
            f"\t)"
        )

    def add_no_connect(self, x: float, y: float) -> None:
        self.elements.append(
            f'\t(no_connect (at {fmt_mm(x)} {fmt_mm(y)}) (uuid "{self._next_id("nc")}"))'
        )

    def add_symbol(
        self,
        sym: SymbolDef,
        ref: str,
        value: str,
        x: float,
        y: float,
        footprint: str,
        mfr: str,
        mpn: str,
        dist: str = "DigiKey",
        dist_pn: str = "",
        dnp: bool = False,
        angle: int = 0,
    ) -> dict[str, tuple[float, float]]:
        self.used_symbols[sym.lib_id] = sym
        inst_uuid = self._next_id(f"sym:{ref}")
        hh = sym.box_h / 2.0
        lines = [
            f'\t(symbol (lib_id "{sym.lib_id}") (at {fmt_mm(x)} {fmt_mm(y)} {angle}) (unit 1)',
            "\t\t(exclude_from_sim no)",
            f'\t\t(in_bom {"no" if sym.is_power else "yes"})',
            f'\t\t(on_board {"no" if sym.is_power else "yes"})',
            f'\t\t(dnp {"yes" if dnp else "no"})',
            f'\t\t(uuid "{inst_uuid}")',
            f'\t\t(property "Reference" "{ref}" (at {fmt_mm(x)} {fmt_mm(y - hh - 2.54)} 0){" (hide yes)" if sym.is_power else ""}'
            " (effects (font (size 1.27 1.27))))",
            f'\t\t(property "Value" "{value}" (at {fmt_mm(x)} {fmt_mm((y - 3.556 if value != "GND" else y + 3.81) if sym.is_power else (y + hh + 2.54))} 0)'
            " (effects (font (size 1.016 1.016))))",
            f'\t\t(property "Footprint" "{footprint}" (at {fmt_mm(x)} {fmt_mm(y + hh + 5.08)} 0) (hide yes)'
            " (effects (font (size 1.27 1.27))))",
            f'\t\t(property "Datasheet" "" (at {fmt_mm(x)} {fmt_mm(y)} 0) (hide yes)'
            " (effects (font (size 1.27 1.27))))",
        ]
        if not sym.is_power:
            lines.append(
                f'\t\t(property "Manufacturer_Name" "{mfr}" (at {fmt_mm(x)} {fmt_mm(y)} 0) (hide yes)'
                " (effects (font (size 1.27 1.27))))"
            )
            lines.append(
                f'\t\t(property "Manufacturer_Part_Number" "{mpn}" (at {fmt_mm(x)} {fmt_mm(y)} 0) (hide yes)'
                " (effects (font (size 1.27 1.27))))"
            )
            if dist:
                lines.append(
                    f'\t\t(property "Distributor" "{dist}" (at {fmt_mm(x)} {fmt_mm(y)} 0) (hide yes)'
                    " (effects (font (size 1.27 1.27))))"
                )
            if dist_pn:
                lines.append(
                    f'\t\t(property "Distributor_PN" "{dist_pn}" (at {fmt_mm(x)} {fmt_mm(y)} 0) (hide yes)'
                    " (effects (font (size 1.27 1.27))))"
                )
        for p in sym.pins:
            lines.append(f'\t\t(pin "{p.num}" (uuid "{self._next_id(f"pin:{ref}:{p.num}")}"))')
        lines.append("\t\t(instances")
        lines.append('\t\t\t(project "espresso_ui_rev1"')
        lines.append(f'\t\t\t\t(path "/{self.sheet_uuid}" (reference "{ref}") (unit 1))')
        lines.append("\t\t\t)")
        lines.append("\t\t)")
        lines.append("\t)")
        self.elements.append("\n".join(lines))

        # Return absolute schematic coordinates of each pin (NOTE: KiCad schematic Y increases downward,
        # while symbol-local Y increases upward! So abs_y = y - pin.y for angle=0.)
        coords: dict[str, tuple[float, float]] = {}
        for p in sym.pins:
            if angle == 0:
                coords[p.num] = (round(x + p.x, 4), round(y - p.y, 4))
            elif angle == 90:
                coords[p.num] = (round(x - p.y, 4), round(y - p.x, 4))
            elif angle == 180:
                coords[p.num] = (round(x - p.x, 4), round(y + p.y, 4))
            else:
                coords[p.num] = (round(x + p.y, 4), round(y + p.x, 4))
        return coords

    def add_power(self, rail: str, x: float, y: float) -> None:
        sym = make_power_symbol(rail)
        if rail == "PWR_FLAG":
            self._flg_idx += 1
            ref = f"#FLG{self._flg_idx:03d}"
        else:
            self._pwr_idx += 1
            ref = f"#PWR{self._pwr_idx:03d}"
        self.add_symbol(sym, ref, rail, x, y, "", "", "")

    def wire_pin_to_label(self, px: float, py: float, label: str, side: str) -> None:
        dx = -7.62 if side == "left" else 7.62
        ang = 180 if side == "left" else 0
        self.add_wire(px, py, px + dx, py)
        self.add_global_label(label, px + dx, py, angle=ang)

    def wire_pin_to_power(
        self, px: float, py: float, rail: str, side: str, stub: float = 5.08, vdrop: float = 0.0
    ) -> None:
        dx = -stub if side == "left" else stub
        ex = px + dx
        self.add_wire(px, py, ex, py)
        if abs(vdrop) > 1e-6:
            self.add_wire(ex, py, ex, py + vdrop)
            self.add_power(rail, ex, py + vdrop)
        else:
            self.add_power(rail, ex, py)

    def add_junction(self, x: float, y: float) -> None:
        self.elements.append(
            f'\t(junction (at {fmt_mm(x)} {fmt_mm(y)}) (diameter 0) (color 0 0 0 0) (uuid "{self._next_id("jnc")}"))'
        )

    def wire_pins_to_shared_power(
        self, pins: list[tuple[float, float]], rail: str, side: str, stub: float = 7.62, vext: float = 5.08
    ) -> tuple[float, float]:
        """Tie multiple same-rail pins on one side of an IC to a clean vertical bus + single power symbol."""
        xs = [p[0] for p in pins]
        ys = sorted(p[1] for p in pins)
        bus_x = (min(xs) - stub) if side == "left" else (max(xs) + stub)
        for px, py in pins:
            self.add_wire(px, py, bus_x, py)
        for a, b in zip(ys, ys[1:]):
            self.add_wire(bus_x, a, bus_x, b)
        # Add KiCad junctions at every T-intersection along the vertical bus
        for py in ys[1:-1]:
            self.add_junction(bus_x, py)
        y_top, y_bot = ys[0], ys[-1]
        if rail == "GND":
            end_y = y_bot + vext
            if vext > 0:
                if len(ys) > 1:
                    self.add_junction(bus_x, y_bot)
                self.add_wire(bus_x, y_bot, bus_x, end_y)
        else:
            end_y = y_top - vext
            if vext > 0:
                if len(ys) > 1:
                    self.add_junction(bus_x, y_top)
                self.add_wire(bus_x, y_top, bus_x, end_y)
        self.add_power(rail, bus_x, end_y)
        return bus_x, end_y

    def add_hierarchical_sheet(
        self, name: str, filename: str, child_uuid: str, x: float, y: float, w: float, h: float
    ) -> None:
        self.elements.append(
            f"\t(sheet (at {fmt_mm(x)} {fmt_mm(y)}) (size {fmt_mm(w)} {fmt_mm(h)})"
            " (fields_autoplaced yes)"
            " (stroke (width 0.254) (type solid)) (fill (color 245 248 255 1.0000))"
            f' (uuid "{child_uuid}")'
            f'\t\t(property "Sheetname" "{name}" (at {fmt_mm(x)} {fmt_mm(y - 1.5)} 0)'
            " (effects (font (size 1.778 1.778)) (justify left bottom)))"
            f'\t\t(property "Sheetfile" "{filename}" (at {fmt_mm(x)} {fmt_mm(y + h + 1.5)} 0)'
            " (effects (font (size 1.27 1.27)) (justify left top)))"
            "\t)"
        )

    def render(self, root_uuid: str) -> str:
        # Fix instance paths for child sheets (KiCad 10 hierarchical path = /<root_uuid>/<sheet_uuid>)
        path_str = f"/{root_uuid}" if self.sheet_uuid == root_uuid else f"/{root_uuid}/{self.sheet_uuid}"
        body = "\n".join(self.elements).replace(f'(path "/{self.sheet_uuid}"', f'(path "{path_str}"')
        lib_blocks = "\n".join(render_symbol_def(s) for s in self.used_symbols.values())
        return (
            "(kicad_sch\n"
            "\t(version 20250114)\n"
            '\t(generator "eeschema")\n'
            '\t(generator_version "10.0")\n'
            f'\t(uuid "{self.sheet_uuid}")\n'
            f'\t(paper "{self.paper}")\n'
            "\t(title_block\n"
            f'\t\t(title "{self.title}")\n'
            '\t\t(date "2026-12-29")\n'
            '\t\t(rev "1.0")\n'
            '\t\t(company "ra8-hardware — RA8FW-2090")\n'
            '\t\t(comment 1 "Gaggia Classic E24 (SIN035R) — RA8D2 Zero-SDRAM + ESP32-C6 + ER-TFT070-6")\n'
            '\t\t(comment 2 "RefDes Partition: UI Carrier 1-199 / 300-399 (HV Board 200-299)")\n'
            "\t)\n"
            "\t(lib_symbols\n"
            f"{lib_blocks}\n"
            "\t)\n"
            f"{body}\n"
            "\t(sheet_instances\n"
            f'\t\t(path "{path_str}" (page "1"))\n'
            "\t)\n"
            ")\n"
        )


def write_project_and_tables() -> None:
    pro = {
        "board": {"3dviewports": [], "design_settings": {"defaults": {}}},
        "cvpcb": {"equivalence_files": []},
        "erc": {"erc_exclusions": [], "meta": {"version": 0}, "rule_severities": {}},
        "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
        "meta": {"filename": "espresso_ui_rev1.kicad_pro", "version": 3},
        "net_settings": {"classes": [{"name": "Default"}]},
        "pcbnew": {"last_paths": {}, "page_layout_descr_file": ""},
        "schematic": {
            "legacy_lib_dir": "",
            "legacy_lib_list": [],
            "meta": {"version": 1},
            "ngspice": {},
            "text_var_overrides": {},
        },
        "sheets": [],
        "text_vars": {},
    }
    (UI_DIR / "espresso_ui_rev1.kicad_pro").write_text(json.dumps(pro, indent=2), encoding="utf-8")

    sym_table = """(sym_lib_table
\t(version 7)
\t(lib (name "EspressoUI") (type "KiCad") (uri "${KIPRJMOD}/local_lib/espresso_ui_local.kicad_sym") (options "") (descr "RA8D2 Espresso UI Carrier local symbols"))
\t(lib (name "Processors") (type "KiCad") (uri "${KIPRJMOD}/../../libs/symbols/Processors.kicad_sym") (options "") (descr "Repo-shared Processors symbols"))
\t(lib (name "Power") (type "KiCad") (uri "${KIPRJMOD}/../../libs/symbols/Power.kicad_sym") (options "") (descr "Repo-shared Power symbols"))
\t(lib (name "Connectors") (type "KiCad") (uri "${KIPRJMOD}/../../libs/symbols/Connectors.kicad_sym") (options "") (descr "Repo-shared Connectors symbols"))
\t(lib (name "Timing") (type "KiCad") (uri "${KIPRJMOD}/../../libs/symbols/Timing.kicad_sym") (options "") (descr "Repo-shared Timing symbols"))
\t(lib (name "Peripherals") (type "KiCad") (uri "${KIPRJMOD}/../../libs/symbols/Peripherals.kicad_sym") (options "") (descr "Repo-shared Peripherals symbols"))
\t(lib (name "Device") (type "KiCad") (uri "${KICAD10_SYMBOL_DIR}/Device.kicad_sym") (options "") (descr "Standard KiCad 10 symbols"))
\t(lib (name "power") (type "KiCad") (uri "${KICAD10_SYMBOL_DIR}/power.kicad_sym") (options "") (descr "Standard KiCad 10 power symbols"))
)
"""
    (UI_DIR / "sym-lib-table").write_text(sym_table, encoding="utf-8")

    fp_table = """(fp_lib_table
\t(version 7)
\t(lib (name "Processors") (type "KiCad") (uri "${KIPRJMOD}/../../libs/footprints/Processors.pretty") (options "") (descr "Repo-shared Processors footprints"))
\t(lib (name "Power") (type "KiCad") (uri "${KIPRJMOD}/../../libs/footprints/Power.pretty") (options "") (descr "Repo-shared Power footprints"))
\t(lib (name "Timing") (type "KiCad") (uri "${KIPRJMOD}/../../libs/footprints/Timing.pretty") (options "") (descr "Repo-shared Timing footprints"))
\t(lib (name "Inductors") (type "KiCad") (uri "${KIPRJMOD}/../../libs/footprints/Inductors.pretty") (options "") (descr "Repo-shared Inductors footprints"))
\t(lib (name "Peripherals") (type "KiCad") (uri "${KIPRJMOD}/../../libs/footprints/Peripherals.pretty") (options "") (descr "Repo-shared Peripherals footprints"))
)
"""
    (UI_DIR / "fp-lib-table").write_text(fp_table, encoding="utf-8")


def main() -> None:
    LOCAL_LIB_DIR.mkdir(parents=True, exist_ok=True)
    write_project_and_tables()

    pinmux_data = json.loads((SPECS_DIR / "pinmux.json").read_text(encoding="utf-8"))
    active_pins = [p for p in pinmux_data["pinmux"] if p["subsystem"] != "unassigned"]
    assert len(active_pins) == 73, f"Expected 73 active pinmux signals, got {len(active_pins)}"

    # Shared passive symbols
    sym_r = make_2pin_symbol("EspressoUI:R", "R", "R")
    sym_c = make_2pin_symbol("EspressoUI:C", "C", "C")
    sym_l = make_2pin_symbol("EspressoUI:L", "L", "L")
    sym_d = make_2pin_symbol("EspressoUI:D_Schottky", "D", "D_Schottky", "A", "K")
    sym_xtal = make_2pin_symbol("EspressoUI:Crystal", "Y", "Crystal", "1", "2")
    sym_bat = make_2pin_symbol("EspressoUI:Battery_Cell", "BT", "CR2032", "+", "-")
    sym_sw = make_2pin_symbol("EspressoUI:SW_Push", "SW", "RESET", "1", "2")
    sym_tp = SymbolDef(
        lib_id="EspressoUI:TestPoint",
        ref_prefix="TP",
        value="TP",
        box_w=2.54,
        box_h=2.54,
        pins=[PinDef(num="1", name="1", x=-2.54, y=0.0, angle=0, length=2.54, etype="passive")],
    )

    root_uuid = uid("sheet:root")
    s2_uuid = uid("sheet:02_power_clk")
    s3_uuid = uid("sheet:03_io_pinmux")
    s4_uuid = uid("sheet:04_esp32c6")
    s5_uuid = uid("sheet:05_display_tft")
    s6_uuid = uid("sheet:06_rotary_harness")

    # =========================================================================
    # SHEET 1: Root Block Diagram
    # =========================================================================
    s1 = SheetBuilder("espresso_ui_rev1.kicad_sch", "RA8D2 Espresso UI Carrier — Root Index", root_uuid, "A3", pwr_base=100)
    s1.add_text(
        "RA8D2 ESPRESSO CONTROLLER — UI & DISPLAY CARRIER (REV 1.0, RA8FW-2090)\n"
        "Target Machine: Gaggia Classic E24 (SIN035R) | Envelope: 105 x 70 mm (4-layer SELV)\n"
        "ZERO EXTERNAL SDRAM: Uses RA8D2 2 MB on-chip SRAM + 1 MB MRAM A/B OTA slots\n"
        "RefDes Partition: UI Carrier = 1-199 & 300-399 | HV Mains Board = 200-299\n"
        "RF Keepout Rule: ESP32-C6-WROOM-1-N8 antenna aligns with removable ASA/PETG rear RF cap",
        25.4,
        25.4,
        size=2.032,
    )
    s1.add_hierarchical_sheet("02_RA8D2_Power_Clocks_Debug", "sheet_02_ra8d2_power_clk_debug.kicad_sch", s2_uuid, 35.56, 71.12, 81.28, 38.1)
    s1.add_hierarchical_sheet("03_RA8D2_IO_Pinmux_ZeroSDRAM", "sheet_03_ra8d2_io_pinmux.kicad_sch", s3_uuid, 142.24, 71.12, 81.28, 38.1)
    s1.add_hierarchical_sheet("04_ESP32C6_WiFi6_BLE_Radio", "sheet_04_esp32c6_radio.kicad_sch", s4_uuid, 248.92, 71.12, 81.28, 38.1)
    s1.add_hierarchical_sheet("05_ER_TFT070_6_Display_Bias", "sheet_05_display_tft_bias.kicad_sch", s5_uuid, 88.9, 134.62, 86.36, 38.1)
    s1.add_hierarchical_sheet("06_EC11_Rotary_HV_Harness", "sheet_06_rotary_harness.kicad_sch", s6_uuid, 203.2, 134.62, 86.36, 38.1)

    # =========================================================================
    # SHEET 2: RA8D2 Power, Clocks, Reset, SWD, USB-C DFU
    # =========================================================================
    s2 = SheetBuilder("sheet_02_ra8d2_power_clk_debug.kicad_sch", "RA8D2 Power, Buck, RTC, SWD & USB-C", s2_uuid, "A2", pwr_base=200)
    s2.add_text(
        "SHEET 2: RA8D2 289-BGA POWER, DECOUPLING, CLOCKS (ABS07-32.768KHZ-1-T VBATT RTC), SWD & USB-C DFU\n"
        "Zero external SDRAM — all supply rails powered from isolated +5V0_SELV via TPS563201DDCR 3.3V/3A buck",
        25.4,
        20.32,
        size=1.778,
    )

    sym_ra8_pwr = make_ic_symbol(
        "EspressoUI:RA8D2_PWR_CLK",
        "U",
        "R7KA8D2KFLCAC",
        left_pins=[
            ("E4", "VCC", "power_in"),
            ("K4", "VCC_IO", "power_in"),
            ("R8", "AVCC0", "power_in"),
            ("C10", "VCC_USB", "power_in"),
            ("G3", "VBATT", "power_in"),
            ("F5", "VCL", "passive"),
            ("E3", "VSS", "power_in"),
            ("R9", "AVSS0", "power_in"),
        ],
        right_pins=[
            ("B6", "RES_N", "bidirectional"),
            ("F2", "XCIN", "bidirectional"),
            ("F1", "XCOUT", "bidirectional"),
            ("H1", "XTAL", "bidirectional"),
            ("H2", "EXTAL", "bidirectional"),
            ("A10", "USB_DP", "bidirectional"),
            ("A11", "USB_DM", "bidirectional"),
            ("B11", "USB_VBUS", "bidirectional"),
        ],
        box_w=35.56,
    )
    u1_pwr = s2.add_symbol(
        sym_ra8_pwr,
        "U1",
        "R7KA8D2KFLCAC",
        198.12,
        96.52,
        "Package_BGA:LFBGA-289_14x14mm_Layout17x17_P0.8mm",
        "Renesas Electronics",
        "R7KA8D2KFLCAC",
        "DigiKey",
        "R7KA8D2KFLCAC-ND",
    )
    s2.wire_pins_to_shared_power([u1_pwr["E4"], u1_pwr["K4"], u1_pwr["R8"], u1_pwr["C10"]], "+3V3_MCU", "left", stub=7.62)
    s2.wire_pin_to_power(*u1_pwr["G3"], "VBATT", "left", stub=15.24, vdrop=0.0)
    s2.wire_pins_to_shared_power([u1_pwr["E3"], u1_pwr["R9"]], "GND", "left", stub=7.62)
    s2.wire_pin_to_label(*u1_pwr["F5"], "RA8_VCL", "left")
    for pnum, sig in [
        ("B6", "MCU_RES_N"),
        ("F2", "RTC_XCIN"),
        ("F1", "RTC_XCOUT"),
        ("H1", "MAIN_XTAL"),
        ("H2", "MAIN_EXTAL"),
        ("A10", "USB_DP"),
        ("A11", "USB_DM"),
        ("B11", "USB_VBUS_5V"),
    ]:
        s2.wire_pin_to_label(*u1_pwr[pnum], sig, "right")

    # 3.3V Buck U9: TPS563201DDCR
    sym_u9 = make_ic_symbol(
        "EspressoUI:TPS563201DDCR",
        "U",
        "TPS563201DDCR",
        left_pins=[
            ("3", "VIN", "power_in"),
            ("5", "EN", "input"),
            ("1", "GND", "power_in"),
        ],
        right_pins=[
            ("2", "SW", "passive"),
            ("6", "VBST", "passive"),
            ("4", "VFB", "bidirectional"),
        ],
        box_w=25.4,
    )
    u9_p = s2.add_symbol(
        sym_u9,
        "U9",
        "TPS563201DDCR",
        71.12,
        71.12,
        "Package_TO_SOT_SMD:SOT-23-6",
        "Texas Instruments",
        "TPS563201DDCR",
        "DigiKey",
        "296-43554-1-ND",
    )
    s2.wire_pins_to_shared_power([u9_p["3"], u9_p["5"]], "+5V0_SELV", "left", stub=7.62)
    s2.wire_pin_to_power(*u9_p["1"], "GND", "left", stub=7.62, vdrop=5.08)
    s2.wire_pin_to_label(*u9_p["2"], "BUCK_SW", "right")
    s2.wire_pin_to_label(*u9_p["6"], "BUCK_VBST", "right")
    s2.wire_pin_to_label(*u9_p["4"], "BUCK_VFB", "right")

    # Buck L1, feedback R1/R2, input/output/boot caps C1..C4 + PWR_FLAGs on +3V3_MCU, +5V0_SELV, GND, VBATT
    l1_p = s2.add_symbol(sym_l, "L1", "2.2uH 4A", 111.76, 63.5, "Inductor_SMD:L_6.3x6.3_H3", "Bourns", "SRP6030VA-2R2M", "DigiKey", "SRP6030VA-2R2MCT-ND")
    s2.wire_pin_to_label(*l1_p["1"], "BUCK_SW", "left")
    s2.wire_pin_to_power(*l1_p["2"], "+3V3_MCU", "right", stub=7.62, vdrop=0.0)
    s2.add_junction(l1_p["2"][0] + 7.62, l1_p["2"][1])
    s2.add_wire(l1_p["2"][0] + 7.62, l1_p["2"][1], l1_p["2"][0] + 17.78, l1_p["2"][1])
    s2.add_power("PWR_FLAG", l1_p["2"][0] + 17.78, l1_p["2"][1])

    c1_p = s2.add_symbol(sym_c, "C1", "100nF 16V", 111.76, 73.66, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R71C104KA01D", "DigiKey", "490-1532-1-ND")
    s2.wire_pin_to_label(*c1_p["1"], "BUCK_SW", "left")
    s2.wire_pin_to_label(*c1_p["2"], "BUCK_VBST", "right")

    r1_p = s2.add_symbol(sym_r, "R1", "33.2k 1%", 111.76, 83.82, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0733K2L", "DigiKey", "311-33.2KHRCT-ND")
    s2.wire_pin_to_power(*r1_p["1"], "+3V3_MCU", "left")
    s2.wire_pin_to_label(*r1_p["2"], "BUCK_VFB", "right")

    r2_p = s2.add_symbol(sym_r, "R2", "10.0k 1%", 111.76, 93.98, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
    s2.wire_pin_to_label(*r2_p["1"], "BUCK_VFB", "left")
    s2.wire_pin_to_power(*r2_p["2"], "GND", "right")

    # Decoupling caps (C2..C8) + VCL cap (C9)
    decoup_specs = [
        ("C2", "22uF 16V", "+5V0_SELV", "GND", 55.88, 114.3, "Murata", "GRM21BR61C226ME44L", "490-10474-1-ND"),
        ("C3", "22uF 10V", "+3V3_MCU", "GND", 86.36, 114.3, "Murata", "GRM21BR61A226ME51L", "490-7202-1-ND"),
        ("C4", "22uF 10V", "+3V3_MCU", "GND", 116.84, 114.3, "Murata", "GRM21BR61A226ME51L", "490-7202-1-ND"),
        ("C5", "100nF 16V", "+3V3_MCU", "GND", 55.88, 129.54, "Murata", "GRM188R71C104KA01D", "490-1532-1-ND"),
        ("C6", "100nF 16V", "+3V3_MCU", "GND", 86.36, 129.54, "Murata", "GRM188R71C104KA01D", "490-1532-1-ND"),
        ("C7", "100nF 16V", "+3V3_MCU", "GND", 116.84, 129.54, "Murata", "GRM188R71C104KA01D", "490-1532-1-ND"),
        ("C8", "100nF 16V", "VBATT", "GND", 157.48, 129.54, "Murata", "GRM188R71C104KA01D", "490-1532-1-ND"),
    ]
    for ref, val, net_a, net_b, cx, cy, mfr, mpn, dpn in decoup_specs:
        fp = "Capacitor_SMD:C_0805_2012Metric" if "22uF" in val else "Capacitor_SMD:C_0603_1608Metric"
        cp = s2.add_symbol(sym_c, ref, val, cx, cy, fp, mfr, mpn, "DigiKey", dpn)
        s2.wire_pin_to_power(*cp["1"], net_a, "left")
        s2.wire_pin_to_power(*cp["2"], net_b, "right")

    c9_p = s2.add_symbol(sym_c, "C9", "4.7uF 10V", 157.48, 114.3, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R61A475KE15D", "DigiKey", "490-5523-1-ND")
    s2.wire_pin_to_label(*c9_p["1"], "RA8_VCL", "left")
    s2.wire_pin_to_power(*c9_p["2"], "GND", "right")

    # Clocks: Y1 (ABS07-32.768KHZ-1-T) + BT1 CR2032 VBATT + Y2 (24 MHz)
    y1_p = s2.add_symbol(sym_xtal, "Y1", "32.768kHz 12.5pF", 284.48, 63.5, "Crystal:Crystal_SMD_3215-2Pin_3.2x1.5mm", "Abracon LLC", "ABS07-32.768KHZ-1-T", "DigiKey", "535-9542-1-ND")
    s2.wire_pin_to_label(*y1_p["1"], "RTC_XCIN", "left")
    s2.wire_pin_to_label(*y1_p["2"], "RTC_XCOUT", "right")

    c10_p = s2.add_symbol(sym_c, "C10", "18pF 50V", 284.48, 73.66, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM1885C1H180JA01D", "DigiKey", "490-1409-1-ND")
    s2.wire_pin_to_label(*c10_p["1"], "RTC_XCIN", "left")
    s2.wire_pin_to_power(*c10_p["2"], "GND", "right")

    c11_p = s2.add_symbol(sym_c, "C11", "18pF 50V", 284.48, 83.82, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM1885C1H180JA01D", "DigiKey", "490-1409-1-ND")
    s2.wire_pin_to_label(*c11_p["1"], "RTC_XCOUT", "left")
    s2.wire_pin_to_power(*c11_p["2"], "GND", "right")

    bt1_p = s2.add_symbol(sym_bat, "BT1", "CR2032 3V", 335.28, 63.5, "Battery:BatteryHolder_Keystone_1060_1x2032", "Keystone Electronics", "1060", "DigiKey", "36-1060-1-ND")
    s2.wire_pin_to_power(*bt1_p["+"], "VBATT", "left", stub=5.08, vdrop=0.0)
    s2.add_junction(bt1_p["+"][0] - 5.08, bt1_p["+"][1])
    s2.add_wire(bt1_p["+"][0] - 5.08, bt1_p["+"][1], bt1_p["+"][0] - 15.24, bt1_p["+"][1])
    s2.add_power("PWR_FLAG", bt1_p["+"][0] - 15.24, bt1_p["+"][1])
    s2.wire_pin_to_power(*bt1_p["-"], "GND", "right", stub=5.08, vdrop=0.0)
    s2.add_junction(bt1_p["-"][0] + 5.08, bt1_p["-"][1])
    s2.add_wire(bt1_p["-"][0] + 5.08, bt1_p["-"][1], bt1_p["-"][0] + 15.24, bt1_p["-"][1])
    s2.add_power("PWR_FLAG", bt1_p["-"][0] + 15.24, bt1_p["-"][1])

    y2_p = s2.add_symbol(sym_xtal, "Y2", "24.000MHz 12pF", 284.48, 101.6, "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", "Abracon LLC", "ABM8G-24.000MHZ-4Y-T3", "DigiKey", "535-10665-1-ND")
    s2.wire_pin_to_label(*y2_p["1"], "MAIN_XTAL", "left")
    s2.wire_pin_to_label(*y2_p["2"], "MAIN_EXTAL", "right")

    c12_p = s2.add_symbol(sym_c, "C12", "18pF 50V", 284.48, 111.76, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM1885C1H180JA01D", "DigiKey", "490-1409-1-ND")
    s2.wire_pin_to_label(*c12_p["1"], "MAIN_XTAL", "left")
    s2.wire_pin_to_power(*c12_p["2"], "GND", "right")

    c13_p = s2.add_symbol(sym_c, "C13", "18pF 50V", 284.48, 121.92, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM1885C1H180JA01D", "DigiKey", "490-1409-1-ND")
    s2.wire_pin_to_label(*c13_p["1"], "MAIN_EXTAL", "left")
    s2.wire_pin_to_power(*c13_p["2"], "GND", "right")

    # Reset circuit: R3 + C14 + SW2
    r3_p = s2.add_symbol(sym_r, "R3", "10.0k 1%", 335.28, 83.82, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
    s2.wire_pin_to_power(*r3_p["1"], "+3V3_MCU", "left")
    s2.wire_pin_to_label(*r3_p["2"], "MCU_RES_N", "right")

    sw2_p = s2.add_symbol(sym_sw, "SW2", "RESET_BTN", 335.28, 96.52, "Button_Switch_SMD:SW_SPST_TL3342", "E-Switch", "TL3342F160QG", "DigiKey", "EG2531CT-ND")
    s2.wire_pin_to_label(*sw2_p["1"], "MCU_RES_N", "left")
    s2.wire_pin_to_power(*sw2_p["2"], "GND", "right")

    c14_p = s2.add_symbol(sym_c, "C14", "100nF 16V", 335.28, 109.22, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R71C104KA01D", "DigiKey", "490-1532-1-ND")
    s2.wire_pin_to_label(*c14_p["1"], "MCU_RES_N", "left")
    s2.wire_pin_to_power(*c14_p["2"], "GND", "right")

    # 10-pin ARM SWD Header J4
    sym_swd = make_ic_symbol(
        "EspressoUI:ARM_SWD_10P",
        "J",
        "ARM_SWD_10P",
        left_pins=[
            ("1", "VTREF", "power_in"),
            ("3", "GND1", "power_in"),
            ("5", "GND2", "power_in"),
            ("7", "KEY_NC", "passive"),
            ("9", "GND3", "power_in"),
        ],
        right_pins=[
            ("2", "SWDIO", "bidirectional"),
            ("4", "SWCLK", "bidirectional"),
            ("6", "SWO", "bidirectional"),
            ("8", "NC", "passive"),
            ("10", "nRESET", "bidirectional"),
        ],
        box_w=22.86,
    )
    j4_p = s2.add_symbol(sym_swd, "J4", "ARM_SWD_10P", 81.28, 180.34, "Connector_PinHeader_1.27mm:PinHeader_2x05_P1.27mm_Vertical_SMD", "Samtec", "FTSH-105-01-L-DV-K", "DigiKey", "SAM8796-ND")
    s2.wire_pin_to_power(*j4_p["1"], "+3V3_MCU", "left", stub=7.62, vdrop=-2.54)
    s2.wire_pins_to_shared_power([j4_p["3"], j4_p["5"], j4_p["9"]], "GND", "left", stub=7.62)
    s2.add_no_connect(*j4_p["7"])
    s2.wire_pin_to_label(*j4_p["2"], "SWDIO", "right")
    s2.wire_pin_to_label(*j4_p["4"], "SWCLK", "right")
    s2.wire_pin_to_label(*j4_p["6"], "SWO", "right")
    s2.add_no_connect(*j4_p["8"])
    s2.wire_pin_to_label(*j4_p["10"], "MCU_RES_N", "right")

    # USB-C DFU/Debug Port J3 + 5.1k CC1/CC2 R4/R5 + ESD D1
    sym_usbc = make_ic_symbol(
        "EspressoUI:USB_C_DFU",
        "J",
        "USB4105-GF-A",
        left_pins=[
            ("A4", "VBUS", "passive"),
            ("A5", "CC1", "passive"),
            ("B5", "CC2", "passive"),
            ("A1", "GND", "power_in"),
            ("S1", "SHIELD", "power_in"),
        ],
        right_pins=[
            ("A6", "D+", "bidirectional"),
            ("A7", "D-", "bidirectional"),
        ],
        box_w=22.86,
    )
    j3_p = s2.add_symbol(sym_usbc, "J3", "USB-C DFU", 198.12, 180.34, "Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal", "GCT", "USB4105-GF-A", "DigiKey", "2073-USB4105-GF-ACT-ND")
    s2.wire_pin_to_label(*j3_p["A4"], "USB_VBUS_5V", "left")
    s2.wire_pin_to_label(*j3_p["A5"], "USB_CC1", "left")
    s2.wire_pin_to_label(*j3_p["B5"], "USB_CC2", "left")
    s2.wire_pins_to_shared_power([j3_p["A1"], j3_p["S1"]], "GND", "left", stub=7.62)
    s2.wire_pin_to_label(*j3_p["A6"], "USB_DP", "right")
    s2.wire_pin_to_label(*j3_p["A7"], "USB_DM", "right")

    r4_p = s2.add_symbol(sym_r, "R4", "5.1k 1%", 147.32, 175.26, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-075K1L", "DigiKey", "311-5.10KHRCT-ND")
    s2.wire_pin_to_label(*r4_p["1"], "USB_CC1", "left")
    s2.wire_pin_to_power(*r4_p["2"], "GND", "right")

    r5_p = s2.add_symbol(sym_r, "R5", "5.1k 1%", 147.32, 187.96, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-075K1L", "DigiKey", "311-5.10KHRCT-ND")
    s2.wire_pin_to_label(*r5_p["1"], "USB_CC2", "left")
    s2.wire_pin_to_power(*r5_p["2"], "GND", "right")

    # Test points TP1..TP6
    tp_defs = [
        ("TP1", "+5V0_SELV", True, 294.64, 165.1),
        ("TP2", "+3V3_MCU", True, 294.64, 175.26),
        ("TP3", "VBATT", True, 294.64, 185.42),
        ("TP4", "GND", True, 294.64, 195.58),
        ("TP5", "SWDIO", False, 345.44, 165.1),
        ("TP6", "SWCLK", False, 345.44, 175.26),
    ]
    for tref, net, is_pwr, tx, ty in tp_defs:
        tp_p = s2.add_symbol(sym_tp, tref, f"TP_{net}", tx, ty, "TestPoint:TestPoint_Pad_D1.5mm", "Keystone Electronics", "5015", "DigiKey", "36-5015CT-ND")
        if is_pwr:
            s2.wire_pin_to_power(*tp_p["1"], net, "left")
        else:
            s2.wire_pin_to_label(*tp_p["1"], net, "left")

    # =========================================================================
    # SHEET 3: RA8D2 Complete I/O Pinmux (Zero SDRAM!)
    # =========================================================================
    s3 = SheetBuilder("sheet_03_ra8d2_io_pinmux.kicad_sch", "RA8D2 289-BGA IO Pinmux (Zero SDRAM)", s3_uuid, "A2", pwr_base=300)
    s3.add_text(
        "SHEET 3: RA8D2 289-BGA I/O PINMUX — 100% LOCKED TO ra8-espresso-controller/specs/pinmux.json (ZERO EXTERNAL SDRAM)\n"
        "Left Bank (U301): GLCDC 24-bit Parallel RGB (32 pins) + GT911 Touch (3 pins) + Debug SWD (3 pins)\n"
        "Right Bank (U302): ESP32-C6 (8) + M33 HV Safety (10) + M33 Sensors (8) + Switches (3) + Scale (3) + EC11 Rotary (3)",
        25.4,
        17.78,
        size=1.778,
    )
    bank_a_subs = {"display_glcdc", "display_touch", "debug_swd"}
    bank_a = [p for p in active_pins if p["subsystem"] in bank_a_subs]
    bank_b = [p for p in active_pins if p["subsystem"] not in bank_a_subs]

    sym_ra8_io_a = make_ic_symbol(
        "EspressoUI:RA8D2_IO_DISP",
        "U",
        "R7KA8D2_GLCDC_TOUCH_SWD",
        left_pins=[(p["ball"], f"{p['port']}/{p['function']}", "bidirectional") for p in bank_a[:19]],
        right_pins=[(p["ball"], f"{p['port']}/{p['function']}", "bidirectional") for p in bank_a[19:]],
        box_w=45.72,
    )
    u301_p = s3.add_symbol(
        sym_ra8_io_a,
        "U301",
        "RA8D2_BANK_A_GLCDC",
        132.08,
        139.7,
        "Package_BGA:LFBGA-289_14x14mm_Layout17x17_P0.8mm",
        "Renesas Electronics",
        "R7KA8D2KFLCAC",
        "DigiKey",
        "R7KA8D2KFLCAC-ND",
    )
    for p in bank_a[:19]:
        s3.wire_pin_to_label(*u301_p[p["ball"]], p["signal"], "left")
    for p in bank_a[19:]:
        s3.wire_pin_to_label(*u301_p[p["ball"]], p["signal"], "right")

    sym_ra8_io_b = make_ic_symbol(
        "EspressoUI:RA8D2_IO_CTRL",
        "U",
        "R7KA8D2_C6_HV_SENSORS",
        left_pins=[(p["ball"], f"{p['port']}/{p['function']}", "bidirectional") for p in bank_b[:18]],
        right_pins=[(p["ball"], f"{p['port']}/{p['function']}", "bidirectional") for p in bank_b[18:]],
        box_w=45.72,
    )
    u302_p = s3.add_symbol(
        sym_ra8_io_b,
        "U302",
        "RA8D2_BANK_B_CTRL",
        304.8,
        139.7,
        "Package_BGA:LFBGA-289_14x14mm_Layout17x17_P0.8mm",
        "Renesas Electronics",
        "R7KA8D2KFLCAC",
        "DigiKey",
        "R7KA8D2KFLCAC-ND",
    )
    for p in bank_b[:18]:
        s3.wire_pin_to_label(*u302_p[p["ball"]], p["signal"], "left")
    for p in bank_b[18:]:
        s3.wire_pin_to_label(*u302_p[p["ball"]], p["signal"], "right")

    # =========================================================================
    # SHEET 4: ESP32-C6-WROOM-1-N8 Radio & RF Antenna Keepout
    # =========================================================================
    s4 = SheetBuilder("sheet_04_esp32c6_radio.kicad_sch", "ESP32-C6-WROOM-1-N8 Radio & RF Keepout", s4_uuid, "A3", pwr_base=400)
    s4.add_text(
        "SHEET 4: ESP32-C6-WROOM-1-N8 CO-PROCESSOR — MANDATORY RF ANTENNA KEEPOUT ZONE\n"
        "PCB Layout & Mechanical Rule: Keep copper/ground planes >=15 mm clear of PCB antenna.\n"
        "Align module antenna directly with removable RF-transparent ASA/PETG rear RF cap (RA8FW-2091).",
        25.4,
        20.32,
        size=1.778,
    )
    sym_c6 = make_ic_symbol(
        "EspressoUI:ESP32_C6_WROOM",
        "U",
        "ESP32-C6-WROOM-1-N8",
        left_pins=[
            ("2", "3V3", "power_in"),
            ("3", "EN", "bidirectional"),
            ("12", "IO9_BOOT", "bidirectional"),
            ("1", "GND1", "power_in"),
            ("15", "GND2", "power_in"),
            ("32", "GND_EP", "power_in"),
        ],
        right_pins=[
            ("20", "IO6_SCK", "bidirectional"),
            ("18", "IO2_MISO", "bidirectional"),
            ("21", "IO7_MOSI", "bidirectional"),
            ("24", "IO10_CS", "bidirectional"),
            ("25", "IO11_HSK", "bidirectional"),
            ("19", "IO3_DRDY", "bidirectional"),
            ("30", "TXD0", "bidirectional"),
            ("31", "RXD0", "bidirectional"),
        ],
        box_w=40.64,
    )
    s4.add_text("<<< RF ANTENNA KEEPOUT ZONE (>=15 mm copper-free, aligns w/ rear ASA RF cap) >>>", 142.24, 83.82, size=1.27)
    u2_p = s4.add_symbol(
        sym_c6,
        "U2",
        "ESP32-C6-WROOM-1-N8",
        182.88,
        106.68,
        "RF_Module:ESP32-C6-MINI-1",
        "Espressif Systems",
        "ESP32-C6-WROOM-1-N8",
        "DigiKey",
        "1965-ESP32-C6-WROOM-1-N8CT-ND",
    )
    s4.wire_pin_to_power(*u2_p["2"], "+3V3_MCU", "left", stub=7.62, vdrop=-2.54)
    s4.wire_pins_to_shared_power([u2_p["1"], u2_p["15"], u2_p["32"]], "GND", "left", stub=7.62)
    s4.wire_pin_to_label(*u2_p["3"], "C6_RESET_N", "left")
    s4.wire_pin_to_label(*u2_p["12"], "C6_BOOT_N", "left")
    for pnum, sig in [
        ("20", "C6_SPI_SCK"),
        ("18", "C6_SPI_MISO"),
        ("21", "C6_SPI_MOSI"),
        ("24", "C6_SPI_CS_N"),
        ("25", "C6_HANDSHAKE"),
        ("19", "C6_DATA_READY"),
        ("30", "C6_UART_TX"),
        ("31", "C6_UART_RX"),
    ]:
        s4.wire_pin_to_label(*u2_p[pnum], sig, "right")

    # Recovery pullups R20/R21 + EN RC cap C30 + decoupling C31/C32 + UART debug header J6
    r20_p = s4.add_symbol(sym_r, "R20", "10.0k 1%", 91.44, 86.36, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
    s4.wire_pin_to_power(*r20_p["1"], "+3V3_MCU", "left")
    s4.wire_pin_to_label(*r20_p["2"], "C6_RESET_N", "right")

    c30_p = s4.add_symbol(sym_c, "C30", "1uF 16V", 91.44, 96.52, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R61C105KA93D", "DigiKey", "490-1524-1-ND")
    s4.wire_pin_to_label(*c30_p["1"], "C6_RESET_N", "left")
    s4.wire_pin_to_power(*c30_p["2"], "GND", "right")

    r21_p = s4.add_symbol(sym_r, "R21", "10.0k 1%", 91.44, 111.76, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
    s4.wire_pin_to_power(*r21_p["1"], "+3V3_MCU", "left")
    s4.wire_pin_to_label(*r21_p["2"], "C6_BOOT_N", "right")

    c31_p = s4.add_symbol(sym_c, "C31", "22uF 10V", 91.44, 134.62, "Capacitor_SMD:C_0805_2012Metric", "Murata", "GRM21BR61A226ME51L", "DigiKey", "490-7202-1-ND")
    s4.wire_pin_to_power(*c31_p["1"], "+3V3_MCU", "left")
    s4.wire_pin_to_power(*c31_p["2"], "GND", "right")

    c32_p = s4.add_symbol(sym_c, "C32", "100nF 16V", 91.44, 144.78, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R71C104KA01D", "DigiKey", "490-1532-1-ND")
    s4.wire_pin_to_power(*c32_p["1"], "+3V3_MCU", "left")
    s4.wire_pin_to_power(*c32_p["2"], "GND", "right")

    sym_c6_uart = make_ic_symbol(
        "EspressoUI:C6_UART_HDR",
        "J",
        "C6_RECOVERY_UART",
        left_pins=[
            ("1", "3V3", "power_in"),
            ("2", "TXD0", "bidirectional"),
            ("3", "RXD0", "bidirectional"),
            ("4", "EN", "bidirectional"),
            ("5", "IO9_BOOT", "bidirectional"),
            ("6", "GND", "power_in"),
        ],
        right_pins=[],
        box_w=25.4,
    )
    j6_p = s4.add_symbol(sym_c6_uart, "J6", "C6_UART_6P", 294.64, 111.76, "Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical", "Molex", "0022284060", "DigiKey", "WM6506-ND")
    s4.wire_pin_to_power(*j6_p["1"], "+3V3_MCU", "left")
    s4.wire_pin_to_label(*j6_p["2"], "C6_UART_TX", "left")
    s4.wire_pin_to_label(*j6_p["3"], "C6_UART_RX", "left")
    s4.wire_pin_to_label(*j6_p["4"], "C6_RESET_N", "left")
    s4.wire_pin_to_label(*j6_p["5"], "C6_BOOT_N", "left")
    s4.wire_pin_to_power(*j6_p["6"], "GND", "left")

    # =========================================================================
    # SHEET 5: ER-TFT070-6 50-Pin FPC, CTP I2C, TPS65150 Bias & TPS61169 BL
    # =========================================================================
    s5 = SheetBuilder("sheet_05_display_tft_bias.kicad_sch", "ER-TFT070-6 FPC50, CTP, Bias & BL", s5_uuid, "A2", pwr_base=500)
    s5.add_text(
        "SHEET 5: ER-TFT070-6 7.0\" PARALLEL RGB FPC (50-PIN) + GT911 CTP I2C + EK-RA8D2 BIAS RAILS + CC LED BACKLIGHT\n"
        "Bias Rails: AVDD = +9.6V, VGH = +18.0V, VGL = -6.0V (TPS65150RGER) | Backlight: TPS61169DCKR (180 mA PWM)",
        25.4,
        17.78,
        size=1.778,
    )

    fpc_left = [
        ("1", "LED_K1", "passive"),
        ("2", "LED_A1", "passive"),
        ("3", "GND1", "power_in"),
        ("4", "VDD_3V3", "power_in"),
        ("5", "R0", "bidirectional"),
        ("6", "R1", "bidirectional"),
        ("7", "R2", "bidirectional"),
        ("8", "R3", "bidirectional"),
        ("9", "R4", "bidirectional"),
        ("10", "R5", "bidirectional"),
        ("11", "R6", "bidirectional"),
        ("12", "R7", "bidirectional"),
        ("13", "G0", "bidirectional"),
        ("14", "G1", "bidirectional"),
        ("15", "G2", "bidirectional"),
        ("16", "G3", "bidirectional"),
        ("17", "G4", "bidirectional"),
        ("18", "G5", "bidirectional"),
        ("19", "G6", "bidirectional"),
        ("20", "G7", "bidirectional"),
    ]
    fpc_right = [
        ("21", "B0", "bidirectional"),
        ("22", "B1", "bidirectional"),
        ("23", "B2", "bidirectional"),
        ("24", "B3", "bidirectional"),
        ("25", "B4", "bidirectional"),
        ("26", "B5", "bidirectional"),
        ("27", "B6", "bidirectional"),
        ("28", "B7", "bidirectional"),
        ("29", "GND2", "power_in"),
        ("30", "PCLK", "bidirectional"),
        ("31", "DISP_TCON3", "bidirectional"),
        ("32", "HSYNC", "bidirectional"),
        ("33", "VSYNC", "bidirectional"),
        ("34", "DE", "bidirectional"),
        ("35", "RST_N", "bidirectional"),
        ("36", "EXTCLK", "bidirectional"),
        ("37", "AVDD_9V6", "power_in"),
        ("38", "VGH_18V", "power_in"),
        ("39", "VGL_N6V", "power_in"),
        ("40", "GND3", "power_in"),
    ]
    sym_fpc = make_ic_symbol("EspressoUI:ER_TFT070_6_FPC", "J", "ER-TFT070-6_FPC50", fpc_left, fpc_right, box_w=35.56)
    j1_p = s5.add_symbol(sym_fpc, "J1", "ER-TFT070-6 FPC50", 121.92, 114.3, "Connector_FFC-FPC:Amphenol_F32R-1A7x1-11050_1x50-1MP_P0.5mm_Horizontal", "Molex", "0541325062", "DigiKey", "WM19044CT-ND")
    s5.wire_pin_to_label(*j1_p["1"], "LCD_LED_K", "left")
    s5.wire_pin_to_label(*j1_p["2"], "LCD_LED_A", "left")
    s5.wire_pin_to_power(*j1_p["3"], "GND", "left", stub=25.4, vdrop=0.0)
    s5.wire_pin_to_power(*j1_p["4"], "+3V3_MCU", "left", stub=38.1, vdrop=0.0)
    for idx in range(8):
        s5.wire_pin_to_label(*j1_p[str(5 + idx)], f"LCD_R{idx}", "left")
        s5.wire_pin_to_label(*j1_p[str(13 + idx)], f"LCD_G{idx}", "left")
        s5.wire_pin_to_label(*j1_p[str(21 + idx)], f"LCD_B{idx}", "right")
    s5.wire_pin_to_power(*j1_p["29"], "GND", "right", stub=27.94, vdrop=0.0)
    s5.wire_pin_to_label(*j1_p["30"], "LCD_CLK", "right")
    s5.wire_pin_to_label(*j1_p["31"], "LCD_TCON3", "right")
    s5.wire_pin_to_label(*j1_p["32"], "LCD_HSYNC", "right")
    s5.wire_pin_to_label(*j1_p["33"], "LCD_VSYNC", "right")
    s5.wire_pin_to_label(*j1_p["34"], "LCD_DE", "right")
    s5.wire_pin_to_label(*j1_p["35"], "LCD_RST_N", "right")
    s5.wire_pin_to_label(*j1_p["36"], "LCD_EXTCLK", "right")
    s5.wire_pin_to_power(*j1_p["37"], "AVDD_9V6", "right", stub=27.94, vdrop=0.0)
    s5.wire_pin_to_power(*j1_p["38"], "VGH_18V", "right", stub=40.64, vdrop=0.0)
    s5.wire_pin_to_power(*j1_p["39"], "VGL_N6V", "right", stub=53.34, vdrop=0.0)
    s5.wire_pin_to_power(*j1_p["40"], "GND", "right", stub=7.62, vdrop=5.08)

    # GT911 Capacitive Touch Header J2 + I2C pullups R30/R31
    sym_ctp = make_ic_symbol(
        "EspressoUI:CTP_I2C_6P",
        "J",
        "GT911_CTP_6P",
        left_pins=[
            ("1", "VDD_3V3", "power_in"),
            ("2", "GND", "power_in"),
            ("3", "SDA", "bidirectional"),
            ("4", "SCL", "bidirectional"),
            ("5", "INT_N", "bidirectional"),
            ("6", "RST_N", "bidirectional"),
        ],
        right_pins=[],
        box_w=22.86,
    )
    j2_p = s5.add_symbol(sym_ctp, "J2", "GT911 CTP 6P", 137.16, 213.36, "Connector_FFC-FPC:Hirose_FH12-6S-0.5SH_1x06-1MP_P0.50mm_Horizontal", "Hirose Electric", "FH12-6S-0.5SH(55)", "DigiKey", "HFK106CT-ND")
    s5.wire_pin_to_power(*j2_p["1"], "+3V3_MCU", "left", stub=25.4, vdrop=0.0)
    s5.wire_pin_to_power(*j2_p["2"], "GND", "left", stub=38.1, vdrop=0.0)
    s5.wire_pin_to_label(*j2_p["3"], "TP_I2C_SDA", "left")
    s5.wire_pin_to_label(*j2_p["4"], "TP_I2C_SCL", "left")
    s5.wire_pin_to_label(*j2_p["5"], "TP_INT_N", "left")
    s5.wire_pin_to_label(*j2_p["6"], "LCD_RST_N", "left")

    r30_p = s5.add_symbol(sym_r, "R30", "4.7k 1%", 45.72, 205.74, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-074K7L", "DigiKey", "311-4.70KHRCT-ND")
    s5.wire_pin_to_power(*r30_p["1"], "+3V3_MCU", "left")
    s5.wire_pin_to_label(*r30_p["2"], "TP_I2C_SDA", "right")

    r31_p = s5.add_symbol(sym_r, "R31", "4.7k 1%", 45.72, 223.52, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-074K7L", "DigiKey", "311-4.70KHRCT-ND")
    s5.wire_pin_to_power(*r31_p["1"], "+3V3_MCU", "left")
    s5.wire_pin_to_label(*r31_p["2"], "TP_I2C_SCL", "right")

    # TPS65150RGER Triple LCD Bias PMIC U10
    sym_u10 = make_ic_symbol(
        "EspressoUI:TPS65150RGER",
        "U",
        "TPS65150RGER",
        left_pins=[
            ("1", "VIN", "power_in"),
            ("2", "EN", "input"),
            ("3", "GND", "power_in"),
        ],
        right_pins=[
            ("4", "AVDD_9V6", "power_out"),
            ("5", "VGH_18V", "power_out"),
            ("6", "VGL_N6V", "power_out"),
        ],
        box_w=30.48,
    )
    u10_p = s5.add_symbol(sym_u10, "U10", "TPS65150RGER", 294.64, 86.36, "Package_DFN_QFN:VQFN-24-1EP_4x4mm_P0.5mm_EP2.45x2.45mm", "Texas Instruments", "TPS65150RGER", "DigiKey", "296-24372-1-ND")
    s5.wire_pin_to_power(*u10_p["1"], "+5V0_SELV", "left", stub=7.62, vdrop=0.0)
    s5.wire_pin_to_power(*u10_p["2"], "+3V3_MCU", "left", stub=17.78, vdrop=0.0)
    s5.wire_pin_to_power(*u10_p["3"], "GND", "left", stub=7.62, vdrop=5.08)
    s5.wire_pin_to_power(*u10_p["4"], "AVDD_9V6", "right", stub=7.62, vdrop=0.0)
    s5.wire_pin_to_power(*u10_p["5"], "VGH_18V", "right", stub=17.78, vdrop=0.0)
    s5.wire_pin_to_power(*u10_p["6"], "VGL_N6V", "right", stub=27.94, vdrop=0.0)

    for cref, val, rail, cx, cy in [
        ("C40", "10uF 25V", "AVDD_9V6", 279.4, 114.3),
        ("C41", "4.7uF 25V", "VGH_18V", 314.96, 114.3),
        ("C42", "4.7uF 25V", "VGL_N6V", 350.52, 114.3),
    ]:
        cp = s5.add_symbol(sym_c, cref, val, cx, cy, "Capacitor_SMD:C_0805_2012Metric", "Murata", "GRM21BR61E106KA73L", "DigiKey", "490-10475-1-ND")
        s5.wire_pin_to_power(*cp["1"], rail, "left")
        s5.wire_pin_to_power(*cp["2"], "GND", "right")

    # TPS61169DCKR PWM CC LED Backlight Boost Driver U11
    sym_u11 = make_ic_symbol(
        "EspressoUI:TPS61169DCKR",
        "U",
        "TPS61169DCKR",
        left_pins=[
            ("5", "VIN", "power_in"),
            ("4", "CTRL_PWM", "bidirectional"),
            ("2", "GND", "power_in"),
        ],
        right_pins=[
            ("1", "SW", "passive"),
            ("3", "FB", "bidirectional"),
        ],
        box_w=27.94,
    )
    u11_p = s5.add_symbol(sym_u11, "U11", "TPS61169DCKR", 289.56, 177.8, "Package_TO_SOT_SMD:SOT-353_SC-70-5", "Texas Instruments", "TPS61169DCKR", "DigiKey", "296-37817-1-ND")
    s5.wire_pin_to_power(*u11_p["5"], "+5V0_SELV", "left")
    s5.wire_pin_to_label(*u11_p["4"], "LCD_BLEN", "left")
    s5.wire_pin_to_power(*u11_p["2"], "GND", "left")
    s5.wire_pin_to_label(*u11_p["1"], "BL_SW", "right")
    s5.wire_pin_to_label(*u11_p["3"], "LCD_LED_K", "right")

    l3_p = s5.add_symbol(sym_l, "L3", "10uH 2A", 363.22, 165.1, "Inductor_SMD:L_1812_4532Metric", "Bourns", "SRN4018-100M", "DigiKey", "SRN4018-100MCT-ND")
    s5.wire_pin_to_power(*l3_p["1"], "+5V0_SELV", "left")
    s5.wire_pin_to_label(*l3_p["2"], "BL_SW", "right")

    d5_p = s5.add_symbol(sym_d, "D5", "MBR140SFT1G", 363.22, 177.8, "Diode_SMD:D_SOD-123", "onsemi", "MBR140SFT1G", "DigiKey", "MBR140SFT1GOSCT-ND")
    s5.wire_pin_to_label(*d5_p["A"], "BL_SW", "left")
    s5.wire_pin_to_label(*d5_p["K"], "LCD_LED_A", "right")

    r38_p = s5.add_symbol(sym_r, "R38", "1.13R 1%", 363.22, 190.5, "Resistor_SMD:R_0805_2012Metric", "YAGEO", "RC0805FR-071R13L", "DigiKey", "311-1.13CRCT-ND")
    s5.wire_pin_to_label(*r38_p["1"], "LCD_LED_K", "left")
    s5.wire_pin_to_power(*r38_p["2"], "GND", "right")

    # =========================================================================
    # SHEET 6: Side EC11 Rotary Push-Encoder & 26-Pin Shielded HV Harness
    # =========================================================================
    s6 = SheetBuilder("sheet_06_rotary_harness.kicad_sch", "EC11 Rotary Encoder & 26P HV Harness", s6_uuid, "A2", pwr_base=600)
    s6.add_text(
        "SHEET 6: OPTIONAL SIDE EC11 ROTARY PUSH-ENCODER + 26-PIN KEYED SHIELDED HARNESS TO ra8-espresso-controller/hv/\n"
        "Harness length: 10-15 cm shielded braid routed under Gaggia Classic E24 top funnel plate (RA8FW-2091)",
        25.4,
        17.78,
        size=1.778,
    )

    sym_ec11 = make_ic_symbol(
        "EspressoUI:EC11_ENCODER",
        "SW",
        "EC11E15244G1",
        left_pins=[
            ("C", "COM_GND", "power_in"),
            ("S2", "SW_GND", "power_in"),
            ("M1", "SHIELD", "power_in"),
        ],
        right_pins=[
            ("A", "ENC_A", "bidirectional"),
            ("B", "ENC_B", "bidirectional"),
            ("S1", "ENC_SW_N", "bidirectional"),
        ],
        box_w=25.4,
    )
    sw1_p = s6.add_symbol(sym_ec11, "SW1", "EC11 Rotary Encoder", 81.28, 96.52, "Rotary_Encoder:RotaryEncoder_Alps_EC11E-Switch_Vertical_H20mm", "Alps Alpine", "EC11E15244G1", "DigiKey", "P12336-ND")
    s6.wire_pins_to_shared_power([sw1_p["C"], sw1_p["S2"], sw1_p["M1"]], "GND", "left", stub=7.62)
    s6.wire_pin_to_label(*sw1_p["A"], "ENC_A", "right")
    s6.wire_pin_to_label(*sw1_p["B"], "ENC_B", "right")
    s6.wire_pin_to_label(*sw1_p["S1"], "ENC_SW_N", "right")

    for idx, (sig, rref, cref) in enumerate([("ENC_A", "R50", "C60"), ("ENC_B", "R51", "C61"), ("ENC_SW_N", "R52", "C62")]):
        ry = 142.24 + idx * 15.24
        rp = s6.add_symbol(sym_r, rref, "10.0k 1%", 71.12, ry, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
        s6.wire_pin_to_power(*rp["1"], "+3V3_MCU", "left")
        s6.wire_pin_to_label(*rp["2"], sig, "right")
        cp = s6.add_symbol(sym_c, cref, "100nF 16V", 121.92, ry, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R71C104KA01D", "DigiKey", "490-1532-1-ND")
        s6.wire_pin_to_label(*cp["1"], sig, "left")
        s6.wire_pin_to_power(*cp["2"], "GND", "right")

    # 26-pin Keyed Shielded Inter-Board Harness Connector J5 (mates to ra8-espresso-controller/hv/)
    j5_left = [
        ("1", "+5V0_SELV_1", "power_in"),
        ("2", "+5V0_SELV_2", "power_in"),
        ("3", "GND_1", "power_in"),
        ("4", "GND_2", "power_in"),
        ("5", "POEG_HV_FAULT_N", "bidirectional"),
        ("6", "BOILER_SSR_CTRL", "bidirectional"),
        ("7", "PUMP_TRIAC_CTRL", "bidirectional"),
        ("8", "SOLENOID_TRIAC_CTRL", "bidirectional"),
        ("9", "SAFETY_RELAY_EN", "bidirectional"),
        ("10", "AC_ZEROCROSS_IRQ", "bidirectional"),
        ("11", "WDT_HEARTBEAT_OUT", "bidirectional"),
        ("12", "HV_EN_SENSE_IN", "bidirectional"),
        ("13", "BLDC_PWM_OUT", "bidirectional"),
    ]
    j5_right = [
        ("14", "BLDC_TACH_IN", "bidirectional"),
        ("15", "PRESSURE_ADC_IN", "bidirectional"),
        ("16", "VREF_5V_DIV_ADC", "bidirectional"),
        ("17", "BOARD_NTC_ADC", "bidirectional"),
        ("18", "RTD_SPI_MISO", "bidirectional"),
        ("19", "RTD_SPI_MOSI", "bidirectional"),
        ("20", "RTD_SPI_SCK", "bidirectional"),
        ("21", "RTD_SPI_CS_N", "bidirectional"),
        ("22", "RTD_DRDY_N", "bidirectional"),
        ("23", "SW_BREW_N", "bidirectional"),
        ("24", "SW_STEAM_N", "bidirectional"),
        ("25", "SW_POWER_N", "bidirectional"),
        ("26", "GND_SHIELD", "power_in"),
    ]
    sym_j5 = make_ic_symbol("EspressoUI:HV_HARNESS_26P", "J", "HV_SHIELDED_HARNESS_26P", j5_left, j5_right, box_w=45.72)
    j5_p = s6.add_symbol(sym_j5, "J5", "HV_HARNESS_26P", 279.4, 114.3, "Connector_IDC:IDC-Header_2x13_P2.54mm_Vertical", "Wurth Elektronik", "61202621621", "DigiKey", "732-5396-ND")
    bx, by = s6.wire_pins_to_shared_power([j5_p["1"], j5_p["2"]], "+5V0_SELV", "left", stub=7.62)
    s6.add_junction(bx, by)
    s6.add_wire(bx, by, bx - 10.16, by)
    s6.add_power("PWR_FLAG", bx - 10.16, by)
    s6.wire_pins_to_shared_power([j5_p["3"], j5_p["4"]], "GND", "left", stub=43.18, vext=0.0)
    for num, sig, _ in j5_left[4:]:
        s6.wire_pin_to_label(*j5_p[num], sig, "left")
    for num, sig, _ in j5_right[:-1]:
        s6.wire_pin_to_label(*j5_p[num], sig, "right")
    s6.wire_pin_to_power(*j5_p["26"], "GND", "right")

    # Optional DNP Scale I2C Header J7 (NAU7802 expansion lines from pinmux)
    sym_j7 = make_ic_symbol(
        "EspressoUI:SCALE_I2C_5P",
        "J",
        "SCALE_NAU7802_DNP",
        left_pins=[
            ("1", "3V3", "power_in"),
            ("2", "SCALE_I2C_SDA", "bidirectional"),
            ("3", "SCALE_I2C_SCL", "bidirectional"),
            ("4", "SCALE_DRDY", "bidirectional"),
            ("5", "GND", "power_in"),
        ],
        right_pins=[],
        box_w=27.94,
    )
    j7_p = s6.add_symbol(sym_j7, "J7", "SCALE_I2C_DNP", 279.4, 213.36, "Connector_JST:JST_SH_SM05B-SRSS-TB_1x05-1MP_P1.00mm_Horizontal", "JST Sales America", "SM05B-SRSS-TB", "DigiKey", "455-1805-1-ND", dnp=True)
    s6.wire_pin_to_power(*j7_p["1"], "+3V3_MCU", "left")
    s6.wire_pin_to_label(*j7_p["2"], "SCALE_I2C_SDA", "left")
    s6.wire_pin_to_label(*j7_p["3"], "SCALE_I2C_SCL", "left")
    s6.wire_pin_to_label(*j7_p["4"], "SCALE_DRDY", "left")
    s6.wire_pin_to_power(*j7_p["5"], "GND", "left")

    # Collect all unique symbols and write local_lib/espresso_ui_local.kicad_sym
    all_syms: dict[str, SymbolDef] = {}
    for sh in (s1, s2, s3, s4, s5, s6):
        all_syms.update(sh.used_symbols)

    sym_lib_entries = "\n".join(
        render_symbol_def(sym, embed_name=sym.lib_id.split(":", 1)[-1]) for sym in all_syms.values()
    )
    (LOCAL_LIB_DIR / "espresso_ui_local.kicad_sym").write_text(
        '(kicad_symbol_lib (version 20241209) (generator "generate_ui_schematic.py")\n'
        f"{sym_lib_entries}\n)\n",
        encoding="utf-8",
    )

    # Write all 6 KiCad 10 schematic sheets
    for sh in (s1, s2, s3, s4, s5, s6):
        out_path = UI_DIR / sh.filename
        out_path.write_text(sh.render(root_uuid), encoding="utf-8")
        print(f"Wrote {out_path.name} ({len(sh.used_symbols)} unique symbols)")

    print("KiCad 10 UI schematic generation complete.")


if __name__ == "__main__":
    main()
