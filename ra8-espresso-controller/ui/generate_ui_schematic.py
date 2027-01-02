#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026-2027 Brighton Sikarskie
"""Headless KiCad 10 schematic generator for the RA8D2 Espresso UI Carrier (Rev 2.0 / Phase 2B).

Fixes ALL Phase 1 UI schematic & pinmux audit blockers:
  - Single multi-unit U1 (R7KA8D2KFLCAC, Units 1/2/3 -> Qty=1) on Processors:BGA289C65P17X17_1200X1200X138
  - All 90 dedicated/power balls wired from specs/pinmux.json (VLO->L2->VCL, 12x 220nF, VCC18_MIPI LDO,
    USBHS_RREF 2.2k, AVCC0/VREFH0, BAT54C VBATT OR-ing, MD boot strap P201)
  - Correct clock/USB balls (P213/P212 24 MHz 4-pin ABM8G + 12 pF C0G; P215/P214 32.768 kHz;
    P814/P815 USBFS + P407 USB_VBUS via 10k/15k divider -> 3.0V max; dual-side USB-C + USBLC6-2SC6)
  - Exact 29-pin ESP32-C6-WROOM-1-N8 on Peripherals:XCVR_ESP32-C6-WROOM-1-N8 + 1k UART isolation
  - Full 50-pin+MP ER-TFT070-6 FPC (Molex 54132-5033) matching datasheet pinout
  - Full 25-pin TPS65150RGER triple bias PMIC (AVDD 9.68V, VGH 18.2V, VGL -6.05V, VCOM 3.8V)
  - Complete TPS61169DCKR backlight (VIN/VOUT caps, 100k CTRL PD, 60V B160, R38=1.18R -> 172.9 mA)
  - EC11 with MP shield pin + 1k series debounce; unified 34P Molex Milli-Grid J5 (87832-3420)
  - DNP J7 (NAU7802) with 4.7k DNP pull-ups on relocated P409/P410/P411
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
    etype: str = "bidirectional"


@dataclass
class UnitDef:
    unit: int
    pins: list[PinDef]
    box_w: float
    box_h: float
    extra_graphics: list[str] = field(default_factory=list)


@dataclass
class SymbolDef:
    lib_id: str
    ref_prefix: str
    value: str
    units: list[UnitDef]
    is_power: bool = False
    is_multi_unit: bool = False

    @property
    def pins(self) -> list[PinDef]:
        return self.units[0].pins

    @property
    def box_w(self) -> float:
        return self.units[0].box_w

    @property
    def box_h(self) -> float:
        return self.units[0].box_h


def make_unit_def(
    unit: int,
    left_pins: list[tuple[str, str, str]],
    right_pins: list[tuple[str, str, str]],
    box_w: float = 25.4,
    pitch: float = 2.54,
    extra_graphics: list[str] | None = None,
) -> UnitDef:
    n_rows = max(len(left_pins), len(right_pins), 2)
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
    return UnitDef(unit=unit, pins=pins, box_w=box_w, box_h=box_h, extra_graphics=extra_graphics or [])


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
    u = make_unit_def(1, left_pins, right_pins, box_w=box_w, pitch=pitch, extra_graphics=extra_graphics)
    return SymbolDef(lib_id=lib_id, ref_prefix=ref_prefix, value=value, units=[u])


def make_2pin_symbol(lib_id: str, ref_prefix: str, value: str, p1: str = "1", p2: str = "2") -> SymbolDef:
    u = UnitDef(
        unit=1,
        box_w=5.08,
        box_h=2.54,
        pins=[
            PinDef(num=p1, name=p1, x=-5.08, y=0.0, angle=0, length=2.54, etype="passive"),
            PinDef(num=p2, name=p2, x=5.08, y=0.0, angle=180, length=2.54, etype="passive"),
        ],
    )
    return SymbolDef(lib_id=lib_id, ref_prefix=ref_prefix, value=value, units=[u])


def make_power_symbol(rail_name: str) -> SymbolDef:
    is_flag = rail_name == "PWR_FLAG"
    etype = "power_out" if is_flag else "power_in"
    angle = 90 if rail_name != "GND" else 270
    u = UnitDef(
        unit=1,
        box_w=2.54,
        box_h=2.54,
        pins=[PinDef(num="1", name=rail_name, x=0.0, y=0.0, angle=angle, length=0.0, etype=etype)],
    )
    return SymbolDef(lib_id=f"EspressoUI:{rail_name}", ref_prefix="#FLG" if is_flag else "#PWR", value=rail_name, units=[u], is_power=True)


def render_symbol_def(sym: SymbolDef, embed_name: str | None = None) -> str:
    name = embed_name or sym.lib_id
    short_name = name.split(":", 1)[-1]
    hh = sym.units[0].box_h / 2.0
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

    if sym.is_power:
        lines.append(f'\t\t\t(symbol "{short_name}_0_1"')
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
        lines.append("\t\t\t)")
        lines.append(f'\t\t\t(symbol "{short_name}_1_1"')
        for p in sym.units[0].pins:
            lines.append(
                f"\t\t\t\t(pin {p.etype} line (at {fmt_mm(p.x)} {fmt_mm(p.y)} {p.angle})"
                f" (length {fmt_mm(p.length)})"
                f' (name "{p.name}" (effects (font (size 1.016 1.016))))'
                f' (number "{p.num}" (effects (font (size 1.016 1.016)))))'
            )
        lines.append("\t\t\t)")
    else:
        for u in sym.units:
            hw = u.box_w / 2.0
            uhh = u.box_h / 2.0
            lines.append(f'\t\t\t(symbol "{short_name}_{u.unit}_1"')
            lines.append(
                f"\t\t\t\t(rectangle (start {fmt_mm(-hw)} {fmt_mm(uhh)}) (end {fmt_mm(hw)} {fmt_mm(-uhh)})"
                " (stroke (width 0.254) (type default)) (fill (type background)))"
            )
            for g in u.extra_graphics:
                lines.append(f"\t\t\t\t{g}")
            for p in u.pins:
                lines.append(
                    f"\t\t\t\t(pin {p.etype} line (at {fmt_mm(p.x)} {fmt_mm(p.y)} {p.angle})"
                    f" (length {fmt_mm(p.length)})"
                    f' (name "{p.name}" (effects (font (size 1.016 1.016))))'
                    f' (number "{p.num}" (effects (font (size 1.016 1.016)))))'
                )
            lines.append("\t\t\t)")

    lines.append("\t\t)")
    return "\n".join(lines)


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
        unit: int = 1,
        extra_props: dict[str, str] | None = None,
    ) -> dict[str, tuple[float, float]]:
        self.used_symbols[sym.lib_id] = sym
        udef = next(u for u in sym.units if u.unit == unit)
        inst_uuid = self._next_id(f"sym:{ref}:u{unit}")
        hh = udef.box_h / 2.0
        lines = [
            f'\t(symbol (lib_id "{sym.lib_id}") (at {fmt_mm(x)} {fmt_mm(y)} {angle}) (unit {unit})',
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
            if extra_props:
                for pk, pv in extra_props.items():
                    lines.append(
                        f'\t\t(property "{pk}" "{pv}" (at {fmt_mm(x)} {fmt_mm(y)} 0) (hide yes)'
                        " (effects (font (size 1.27 1.27))))"
                    )
        for p in udef.pins:
            lines.append(f'\t\t(pin "{p.num}" (uuid "{self._next_id(f"pin:{ref}:u{unit}:{p.num}")}"))')
        lines.append("\t\t(instances")
        lines.append('\t\t\t(project "espresso_ui_rev1"')
        lines.append(f'\t\t\t\t(path "/{self.sheet_uuid}" (reference "{ref}") (unit {unit}))')
        lines.append("\t\t\t)")
        lines.append("\t\t)")
        lines.append("\t)")
        self.elements.append("\n".join(lines))

        coords: dict[str, tuple[float, float]] = {}
        for p in udef.pins:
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

    def wire_pin_to_label(self, px: float, py: float, label: str, side: str, stub: float = 7.62) -> None:
        dx = -stub if side == "left" else stub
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
        xs = [p[0] for p in pins]
        ys = sorted(p[1] for p in pins)
        bus_x = (min(xs) - stub) if side == "left" else (max(xs) + stub)
        for px, py in pins:
            self.add_wire(px, py, bus_x, py)
        for a, b in zip(ys, ys[1:]):
            self.add_wire(bus_x, a, bus_x, b)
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

    def wire_pins_to_shared_label(
        self, pins: list[tuple[float, float]], label: str, side: str, stub: float = 7.62
    ) -> None:
        xs = [p[0] for p in pins]
        ys = sorted(p[1] for p in pins)
        bus_x = (min(xs) - stub) if side == "left" else (max(xs) + stub)
        for px, py in pins:
            self.add_wire(px, py, bus_x, py)
        for a, b in zip(ys, ys[1:]):
            self.add_wire(bus_x, a, bus_x, b)
        for py in ys[1:-1]:
            self.add_junction(bus_x, py)
        lbl_x = bus_x + (-5.08 if side == "left" else 5.08)
        self.add_wire(bus_x, ys[0], lbl_x, ys[0])
        if len(ys) > 1:
            self.add_junction(bus_x, ys[0])
        self.add_global_label(label, lbl_x, ys[0], angle=(180 if side == "left" else 0))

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
            '\t\t(date "2027-01-01")\n'
            '\t\t(rev "2.0")\n'
            '\t\t(company "ra8-hardware — RA8FW-2090")\n'
            '\t\t(comment 1 "Gaggia Classic E24 (SIN035R) — RA8D2 12x12mm 0.65mm BGA-289 + ESP32-C6 + ER-TFT070-6")\n'
            '\t\t(comment 2 "Unified 34P Molex Milli-Grid J5 (87832-3420) | purchasing_authorized: false")\n'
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
        "erc": {
            "erc_exclusions": [],
            "meta": {"version": 0},
            "rule_severities": {
                "single_global_label": "error",
                "four_way_junction": "warning",
            },
        },
        "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
        "meta": {"filename": "espresso_ui_rev1.kicad_pro", "version": 3},
        "net_settings": {
            "classes": [
                {"name": "Default", "clearance": 0.15, "track_width": 0.15, "via_diameter": 0.45, "via_drill": 0.2},
                {"name": "SELV_5V", "clearance": 0.2, "track_width": 0.5, "via_diameter": 0.6, "via_drill": 0.3},
                {"name": "LCD_BIAS_HV", "clearance": 0.25, "track_width": 0.3, "via_diameter": 0.5, "via_drill": 0.25},
            ],
            "meta": {"version": 4},
            "netclass_patterns": [
                {"netclass": "SELV_5V", "pattern": "*+5V0_*"},
                {"netclass": "LCD_BIAS_HV", "pattern": "*VGH_*"},
                {"netclass": "LCD_BIAS_HV", "pattern": "*VGL_*"},
                {"netclass": "LCD_BIAS_HV", "pattern": "*AVDD_*"},
                {"netclass": "LCD_BIAS_HV", "pattern": "*LED_A*"},
            ],
        },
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
    (UI_DIR / "espresso_ui_rev1.kicad_pro").write_text(json.dumps(pro, indent=2) + "\n", encoding="utf-8")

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
    dedicated = pinmux_data["power_and_dedicated_balls"]
    port_by_name = {p["port"]: p for p in pinmux_data["pinmux"]}

    # 8 port pins placed on Unit 1 (Sheet 2): clocks, boot, USB
    unit1_ports = ["P201", "P213", "P212", "P214", "P215", "P814", "P815", "P407"]
    unit1_port_set = set(unit1_ports)
    unit1_port_entries = [port_by_name[pn] for pn in unit1_ports]

    active_io = [
        p for p in pinmux_data["pinmux"]
        if p["subsystem"] != "unassigned" and p["port"] not in unit1_port_set
    ]
    bank_a_subs = {"display_glcdc", "display_touch", "debug_swd"}
    bank_a = [p for p in active_io if p["subsystem"] in bank_a_subs]
    bank_b = [p for p in active_io if p["subsystem"] not in bank_a_subs]

    # Sanity check: 90 dedicated + 8 unit1 ports = 98 pins on Unit 1
    assert len(dedicated) == 90, f"Expected 90 dedicated balls, got {len(dedicated)}"

    # Build SINGLE 3-unit R7KA8D2KFLCAC symbol (U1 Qty=1 in BOM!)
    u1_pwr_left: list[tuple[str, str, str]] = []
    u1_pwr_right: list[tuple[str, str, str]] = []
    ded_pwr_3v3 = []
    ded_gnd = []
    ded_vcl = []
    ded_vlo = []
    ded_nc_mipi = []
    ded_nc_usbhs = []
    for d in dedicated:
        ball, fn, dom = d["ball"], d["function"], d["domain"]
        if dom == "+3V3_MCU" and fn != "RES":
            u1_pwr_left.append((ball, fn, "power_in"))
            ded_pwr_3v3.append(ball)
        elif dom == "GND":
            u1_pwr_left.append((ball, fn, "power_in"))
            ded_gnd.append(ball)
        elif dom == "+3V3_AON":  # M16 VBATT
            u1_pwr_right.append((ball, fn, "power_in"))
        elif dom == "+1V8_MIPI_HOST":  # R2 VCC18_MIPI
            u1_pwr_right.append((ball, fn, "power_in"))
        elif dom == "CORE_CAP":  # VCL0..11
            u1_pwr_right.append((ball, fn, "power_in"))
            ded_vcl.append(ball)
        elif dom == "DCDC_IND":  # VLO
            u1_pwr_right.append((ball, fn, "passive"))
            ded_vlo.append(ball)
        elif fn == "RES":  # D5
            u1_pwr_right.append((ball, fn, "input"))
        elif dom == "MIPI_PHY":
            u1_pwr_right.append((ball, fn, "bidirectional"))
            ded_nc_mipi.append(ball)
        elif dom == "USBHS_PHY":
            u1_pwr_right.append((ball, fn, "passive" if fn == "USBHS_RREF" else "bidirectional"))
            if fn != "USBHS_RREF":
                ded_nc_usbhs.append(ball)
    for p in unit1_port_entries:
        u1_pwr_right.append((p["ball"], f"{p['port']}/{p['function']}", "bidirectional"))

    sym_ra8 = SymbolDef(
        lib_id="EspressoUI:R7KA8D2KFLCAC",
        ref_prefix="U",
        value="R7KA8D2KFLCAC",
        is_multi_unit=True,
        units=[
            make_unit_def(1, u1_pwr_left, u1_pwr_right, box_w=40.64),
            make_unit_def(
                2,
                [(p["ball"], f"{p['port']}/{p['function']}", "bidirectional") for p in bank_a[:19]],
                [(p["ball"], f"{p['port']}/{p['function']}", "bidirectional") for p in bank_a[19:]],
                box_w=45.72,
            ),
            make_unit_def(
                3,
                [(p["ball"], f"{p['port']}/{p['function']}", "bidirectional") for p in bank_b[:18]],
                [(p["ball"], f"{p['port']}/{p['function']}", "bidirectional") for p in bank_b[18:]],
                box_w=45.72,
            ),
        ],
    )

    # Shared passive symbols
    sym_r = make_2pin_symbol("EspressoUI:R", "R", "R")
    sym_c = make_2pin_symbol("EspressoUI:C", "C", "C")
    sym_l = make_2pin_symbol("EspressoUI:L", "L", "L")
    sym_d = SymbolDef(
        lib_id="EspressoUI:D_Schottky",
        ref_prefix="D",
        value="D_Schottky",
        units=[
            UnitDef(
                unit=1,
                box_w=5.08,
                box_h=2.54,
                pins=[
                    PinDef(num="2", name="A", x=-5.08, y=0.0, angle=0, length=2.54, etype="passive"),
                    PinDef(num="1", name="K", x=5.08, y=0.0, angle=180, length=2.54, etype="passive"),
                ],
            )
        ],
    )
    sym_xtal2 = make_2pin_symbol("EspressoUI:Crystal_2P", "Y", "Crystal", "1", "2")
    sym_xtal4 = make_ic_symbol(
        "EspressoUI:Crystal_4P",
        "Y",
        "ABM8G-24MHz",
        left_pins=[("1", "XTAL", "passive"), ("2", "GND1", "power_in")],
        right_pins=[("3", "EXTAL", "passive"), ("4", "GND2", "power_in")],
        box_w=17.78,
    )
    sym_bat = SymbolDef(
        lib_id="EspressoUI:Battery_Cell",
        ref_prefix="BT",
        value="CR2032",
        units=[
            UnitDef(
                unit=1,
                box_w=5.08,
                box_h=2.54,
                pins=[
                    PinDef(num="1", name="+", x=-5.08, y=0.0, angle=0, length=2.54, etype="passive"),
                    PinDef(num="2", name="-", x=5.08, y=0.0, angle=180, length=2.54, etype="passive"),
                ],
            )
        ],
    )
    sym_sw = make_2pin_symbol("EspressoUI:SW_Push", "SW", "PUSH", "1", "2")
    sym_bat54c = make_ic_symbol(
        "EspressoUI:BAT54C",
        "D",
        "BAT54C",
        left_pins=[("1", "A1", "passive"), ("2", "A2", "passive")],
        right_pins=[("3", "K_COM", "passive")],
        box_w=17.78,
    )
    sym_bat54s = make_ic_symbol(
        "EspressoUI:BAT54S",
        "D",
        "BAT54S",
        left_pins=[("1", "A1", "passive"), ("2", "K2", "passive")],
        right_pins=[("3", "COM", "passive")],
        box_w=17.78,
    )
    sym_usblc6 = make_ic_symbol(
        "EspressoUI:USBLC6_2SC6",
        "D",
        "USBLC6-2SC6",
        left_pins=[("1", "IO1_A", "passive"), ("3", "IO2_A", "passive"), ("2", "GND", "power_in")],
        right_pins=[("6", "IO1_B", "passive"), ("4", "IO2_B", "passive"), ("5", "VBUS", "power_in")],
        box_w=20.32,
    )
    sym_tp = SymbolDef(
        lib_id="EspressoUI:TestPoint",
        ref_prefix="TP",
        value="TP",
        units=[UnitDef(unit=1, box_w=2.54, box_h=2.54, pins=[PinDef(num="1", name="1", x=-2.54, y=0.0, angle=0, length=2.54, etype="passive")])],
    )

    root_uuid = uid("sheet:root")
    s2_uuid = uid("sheet:02_power_clk")
    s3_uuid = uid("sheet:03_io_pinmux")
    s4_uuid = uid("sheet:04_esp32c6")
    s5_uuid = uid("sheet:05_display_tft")
    s6_uuid = uid("sheet:06_rotary_harness")

    ra8_fp = "Processors:BGA289C65P17X17_1200X1200X138"

    # =========================================================================
    # SHEET 1: Root Block Diagram
    # =========================================================================
    s1 = SheetBuilder("espresso_ui_rev1.kicad_sch", "RA8D2 Espresso UI Carrier — Root Index (Rev 2.0)", root_uuid, "A3", pwr_base=100)
    s1.add_text(
        "RA8D2 ESPRESSO CONTROLLER — UI & DISPLAY CARRIER (REV 2.0, RA8FW-2090)\n"
        "Target Machine: Gaggia Classic E24 (SIN035R) | Envelope: 105 x 70 mm (4-layer SELV)\n"
        "MCU: Single multi-unit R7KA8D2KFLCAC (12x12 mm, 0.65 mm pitch LFBGA-289, ZERO SDRAM)\n"
        "Harness: Unified 34P Molex Milli-Grid J5 (87832-3420) matching HV J209 pin-for-pin\n"
        "RF Rule: ESP32-C6-WROOM-1-N8 antenna aligns with removable ASA/PETG rear RF cap",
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
    # SHEET 2: RA8D2 Power (All 90 Dedicated Balls), Buck, 1.8V MIPI LDO, Clocks, USB-C, SWD
    # =========================================================================
    s2 = SheetBuilder("sheet_02_ra8d2_power_clk_debug.kicad_sch", "RA8D2 Power (90 Dedicated), Buck, Clocks, USB-C & SWD", s2_uuid, "A2", pwr_base=200)
    s2.add_text(
        "SHEET 2: U1 (UNIT 1 OF 3) ALL 90 DEDICATED BALLS + CLOCKS/BOOT/USB | TPS563201 3.3V BUCK | AP2112K-1.8 MIPI LDO | BAT54C VBATT OR\n"
        "Verified against specs/pinmux.json (BGA289C65P17X17_1200X1200X138, 12x12 mm 0.65 mm pitch). USB_VBUS divided 10k/15k -> 3.0V max!",
        25.4,
        15.24,
        size=1.778,
    )

    u1_p = s2.add_symbol(
        sym_ra8,
        "U1",
        "R7KA8D2KFLCAC",
        243.84,
        152.4,
        ra8_fp,
        "Renesas Electronics",
        "R7KA8D2KFLCAC",
        "DigiKey",
        "R7KA8D2KFLCAC-ND",
        unit=1,
    )
    # Wire left side: all +3V3_MCU rails & all GND rails
    s2.wire_pins_to_shared_power([u1_p[b] for b in ded_pwr_3v3], "+3V3_MCU", "left", stub=15.24)
    s2.wire_pins_to_shared_power([u1_p[b] for b in ded_gnd], "GND", "left", stub=27.94)
    # Wire right side: VLO, VCL, VBATT, VCC18_MIPI, RES, USBHS, MIPI NC, clocks/boot/USB
    s2.wire_pins_to_shared_label([u1_p[b] for b in ded_vlo], "MCU_SW", "right", stub=12.7)
    s2.wire_pins_to_shared_power([u1_p[b] for b in ded_vcl], "MCU_VCORE", "right", stub=22.86)
    s2.wire_pin_to_power(*u1_p["M16"], "VBATT", "right", stub=10.16)
    s2.wire_pin_to_power(*u1_p["R2"], "+1V8_MIPI", "right", stub=10.16)
    s2.wire_pin_to_label(*u1_p["D5"], "MCU_RES_N", "right", stub=10.16)
    s2.wire_pin_to_label(*u1_p["J15"], "USBHS_RREF", "right", stub=10.16)
    for b in ded_nc_mipi + ded_nc_usbhs:
        s2.add_no_connect(*u1_p[b])
    for p in unit1_port_entries:
        s2.wire_pin_to_label(*u1_p[p["ball"]], p["signal"], "right", stub=10.16)

    # 3.3V Buck U9: TPS563201DDCR + L1 (SRP6030VA-2R2M -> L_7.3x7.3_H3.5) + VIN 100nF HF bypass
    sym_u9 = make_ic_symbol(
        "EspressoUI:TPS563201DDCR",
        "U",
        "TPS563201DDCR",
        left_pins=[("3", "VIN", "power_in"), ("5", "EN", "input"), ("1", "GND", "power_in")],
        right_pins=[("2", "SW", "passive"), ("6", "VBST", "passive"), ("4", "VFB", "bidirectional")],
        box_w=25.4,
    )
    u9_p = s2.add_symbol(sym_u9, "U9", "TPS563201DDCR", 60.96, 58.42, "Package_TO_SOT_SMD:SOT-23-6", "Texas Instruments", "TPS563201DDCR", "DigiKey", "296-43554-1-ND")
    s2.wire_pins_to_shared_power([u9_p["3"], u9_p["5"]], "+5V0_SELV", "left", stub=7.62)
    s2.wire_pin_to_power(*u9_p["1"], "GND", "left", stub=7.62, vdrop=5.08)
    s2.wire_pin_to_label(*u9_p["2"], "BUCK_SW", "right")
    s2.wire_pin_to_label(*u9_p["6"], "BUCK_VBST", "right")
    s2.wire_pin_to_label(*u9_p["4"], "BUCK_VFB", "right")

    l1_p = s2.add_symbol(sym_l, "L1", "2.2uH 4A", 111.76, 48.26, "Inductor_SMD:L_7.3x7.3_H3.5", "Bourns", "SRP6030VA-2R2M", "DigiKey", "SRP6030VA-2R2MCT-ND")
    s2.wire_pin_to_label(*l1_p["1"], "BUCK_SW", "left")
    s2.wire_pin_to_power(*l1_p["2"], "+3V3_MCU", "right", stub=7.62)
    s2.add_junction(l1_p["2"][0] + 7.62, l1_p["2"][1])
    s2.add_wire(l1_p["2"][0] + 7.62, l1_p["2"][1], l1_p["2"][0] + 17.78, l1_p["2"][1])
    s2.add_power("PWR_FLAG", l1_p["2"][0] + 17.78, l1_p["2"][1])

    c1_p = s2.add_symbol(sym_c, "C1", "100nF 16V", 111.76, 58.42, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R71C104KA01D", "DigiKey", "490-1532-1-ND")
    s2.wire_pin_to_label(*c1_p["1"], "BUCK_SW", "left")
    s2.wire_pin_to_label(*c1_p["2"], "BUCK_VBST", "right")

    r1_p = s2.add_symbol(sym_r, "R1", "33.2k 1%", 111.76, 68.58, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0733K2L", "DigiKey", "311-33.2KHRCT-ND")
    s2.wire_pin_to_power(*r1_p["1"], "+3V3_MCU", "left")
    s2.wire_pin_to_label(*r1_p["2"], "BUCK_VFB", "right")

    r2_p = s2.add_symbol(sym_r, "R2", "10.0k 1%", 111.76, 78.74, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
    s2.wire_pin_to_label(*r2_p["1"], "BUCK_VFB", "left")
    s2.wire_pin_to_power(*r2_p["2"], "GND", "right")

    # RA8D2 internal DCDC inductor L2 (VLO->VCL) + VCL 4.7uF bulk C9 + 12x 220nF VCL bypasses
    l2_p = s2.add_symbol(sym_l, "L2", "2.2uH DCDC", 60.96, 99.06, "Inductor_SMD:L_0805_2012Metric", "TDK", "MLZ2012M2R2WT000", "DigiKey", "445-174880-1-ND")
    s2.wire_pin_to_label(*l2_p["1"], "MCU_SW", "left")
    s2.wire_pin_to_power(*l2_p["2"], "MCU_VCORE", "right", stub=7.62)
    s2.add_junction(l2_p["2"][0] + 7.62, l2_p["2"][1])
    s2.add_wire(l2_p["2"][0] + 7.62, l2_p["2"][1], l2_p["2"][0] + 17.78, l2_p["2"][1])
    s2.add_power("PWR_FLAG", l2_p["2"][0] + 17.78, l2_p["2"][1])

    c9_p = s2.add_symbol(sym_c, "C9", "4.7uF 10V", 60.96, 111.76, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R61A475KE15D", "DigiKey", "490-5523-1-ND")
    s2.wire_pin_to_power(*c9_p["1"], "MCU_VCORE", "left")
    s2.wire_pin_to_power(*c9_p["2"], "GND", "right")

    # 1.8V MIPI LDO U12: AP2112K-1.8TRG1 (powers unused VCC18_MIPI R2 cleanly per Renesas HUM)
    sym_ldo = make_ic_symbol(
        "EspressoUI:AP2112K_1V8",
        "U",
        "AP2112K-1.8TRG1",
        left_pins=[("1", "VIN", "power_in"), ("3", "EN", "input"), ("2", "GND", "power_in")],
        right_pins=[("5", "VOUT", "power_out"), ("4", "NC", "passive")],
        box_w=22.86,
    )
    u12_p = s2.add_symbol(sym_ldo, "U12", "AP2112K-1.8", 60.96, 139.7, "Package_TO_SOT_SMD:SOT-23-5", "Diodes Incorporated", "AP2112K-1.8TRG1", "DigiKey", "AP2112K-1.8TRG1DICT-ND")
    s2.wire_pins_to_shared_power([u12_p["1"], u12_p["3"]], "+3V3_MCU", "left", stub=7.62)
    s2.wire_pin_to_power(*u12_p["2"], "GND", "left", stub=7.62, vdrop=5.08)
    s2.wire_pin_to_power(*u12_p["5"], "+1V8_MIPI", "right", stub=7.62)
    s2.add_no_connect(*u12_p["4"])

    # Power decoupling caps: buck VIN/VOUT + VCC_DCDC + 1.8V MIPI + 12x 220nF VCL + 10x 100nF VCC
    decoups = [
        ("C2", "22uF 16V", "+5V0_SELV", "GND", 55.88, 175.26, "Capacitor_SMD:C_0805_2012Metric", "Murata", "GRM21BR61C226ME44L", "490-10474-1-ND"),
        ("C112", "100nF 25V", "+5V0_SELV", "GND", 86.36, 175.26, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R71E104KA01D", "490-1534-1-ND"),
        ("C3", "22uF 10V", "+3V3_MCU", "GND", 116.84, 175.26, "Capacitor_SMD:C_0805_2012Metric", "Murata", "GRM21BR61A226ME51L", "490-7202-1-ND"),
        ("C4", "22uF 10V", "+3V3_MCU", "GND", 147.32, 175.26, "Capacitor_SMD:C_0805_2012Metric", "Murata", "GRM21BR61A226ME51L", "490-7202-1-ND"),
        ("C26", "10uF 10V", "+3V3_MCU", "GND", 55.88, 187.96, "Capacitor_SMD:C_0805_2012Metric", "Murata", "GRM21BR61A106KE19L", "490-3331-1-ND"),
        ("C27", "1uF 16V", "+1V8_MIPI", "GND", 86.36, 187.96, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R61C105KA93D", "490-1524-1-ND"),
        ("C28", "100nF 16V", "+1V8_MIPI", "GND", 116.84, 187.96, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R71C104KA01D", "490-1532-1-ND"),
        ("C8", "100nF 16V", "VBATT", "GND", 147.32, 187.96, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R71C104KA01D", "490-1532-1-ND"),
    ]
    for i in range(12):  # 12x 220nF VCL/VSS bypasses (C15..C24, C29, C29B -> C15..C24 + C101/C102)
        cref = f"C{15 + i}" if i < 10 else f"C{101 + (i - 10)}"
        col = i % 4
        row = i // 4
        decoups.append((cref, "220nF 50V", "MCU_VCORE", "GND", 55.88 + col * 30.48, 203.2 + row * 12.7, "Capacitor_SMD:C_0603_1608Metric", "TDK", "C1608X7R1H224K080AB", "445-173571-1-ND"))
    for i in range(8):  # 8x 100nF VCC/VCC2/AVCC0/USB bypasses
        cref = f"C{103 + i}" if i < 5 else f"C{5 + (i - 5)}"
        col = i % 4
        row = i // 4
        decoups.append((cref, "100nF 16V", "+3V3_MCU", "GND", 55.88 + col * 30.48, 243.84 + row * 12.7, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R71C104KA01D", "490-1532-1-ND"))
    for ref, val, net_a, net_b, cx, cy, fp, mfr, mpn, dpn in decoups:
        cp = s2.add_symbol(sym_c, ref, val, cx, cy, fp, mfr, mpn, "DigiKey", dpn)
        s2.wire_pin_to_power(*cp["1"], net_a, "left")
        s2.wire_pin_to_power(*cp["2"], net_b, "right")

    # USBHS_RREF 2.2k 1% resistor R8 to GND
    r8_p = s2.add_symbol(sym_r, "R8", "2.2k 1%", 111.76, 139.7, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-072K2L", "DigiKey", "311-2.20KHRCT-ND")
    s2.wire_pin_to_label(*r8_p["1"], "USBHS_RREF", "left")
    s2.wire_pin_to_power(*r8_p["2"], "GND", "right")

    # Right column: Clocks, VBATT OR-ing (D2 BAT54C + BT1), Reset/MD Boot, USB-C + ESD + VBUS Divider, SWD
    y1_p = s2.add_symbol(sym_xtal2, "Y1", "32.768kHz 12.5pF", 347.98, 48.26, "Crystal:Crystal_SMD_3215-2Pin_3.2x1.5mm", "Abracon LLC", "ABS07-32.768KHZ-1-T", "DigiKey", "535-9542-1-ND")
    s2.wire_pin_to_label(*y1_p["1"], "RTC_XCIN", "left")
    s2.wire_pin_to_label(*y1_p["2"], "RTC_XCOUT", "right")
    c10_p = s2.add_symbol(sym_c, "C10", "18pF 50V C0G", 347.98, 58.42, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM1885C1H180JA01D", "DigiKey", "490-1409-1-ND")
    s2.wire_pin_to_label(*c10_p["1"], "RTC_XCIN", "left")
    s2.wire_pin_to_power(*c10_p["2"], "GND", "right")
    c11_p = s2.add_symbol(sym_c, "C11", "18pF 50V C0G", 347.98, 68.58, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM1885C1H180JA01D", "DigiKey", "490-1409-1-ND")
    s2.wire_pin_to_label(*c11_p["1"], "RTC_XCOUT", "left")
    s2.wire_pin_to_power(*c11_p["2"], "GND", "right")

    # 4-pin 24 MHz crystal Y2 (ABM8G-24.000MHZ-4Y-T3, C_L = 10 pF -> 12 pF C0G caps!)
    y2_p = s2.add_symbol(sym_xtal4, "Y2", "24.000MHz 10pF", 347.98, 91.44, "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", "Abracon LLC", "ABM8G-24.000MHZ-4Y-T3", "DigiKey", "535-10665-1-ND")
    s2.wire_pin_to_label(*y2_p["1"], "MAIN_XTAL", "left")
    s2.wire_pin_to_power(*y2_p["2"], "GND", "left")
    s2.wire_pin_to_label(*y2_p["3"], "MAIN_EXTAL", "right")
    s2.wire_pin_to_power(*y2_p["4"], "GND", "right")
    c12_p = s2.add_symbol(sym_c, "C12", "12pF 50V C0G", 347.98, 106.68, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM1885C1H120JA01D", "DigiKey", "490-1404-1-ND")
    s2.wire_pin_to_label(*c12_p["1"], "MAIN_XTAL", "left")
    s2.wire_pin_to_power(*c12_p["2"], "GND", "right")
    c13_p = s2.add_symbol(sym_c, "C13", "12pF 50V C0G", 347.98, 116.84, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM1885C1H120JA01D", "DigiKey", "490-1404-1-ND")
    s2.wire_pin_to_label(*c13_p["1"], "MAIN_EXTAL", "left")
    s2.wire_pin_to_power(*c13_p["2"], "GND", "right")

    # BAT54C OR-ing diode D2 + CR2032 BT1 (prevents coin cell drain when +3V3_MCU is live)
    bt1_p = s2.add_symbol(sym_bat, "BT1", "CR2032 3V", 419.1, 48.26, "Battery:BatteryHolder_Keystone_1060_1x2032", "Keystone Electronics", "1060", "DigiKey", "36-1060-1-ND")
    s2.wire_pin_to_label(*bt1_p["1"], "VBATT_CELL", "left")
    s2.wire_pin_to_power(*bt1_p["2"], "GND", "right", stub=5.08)
    s2.add_junction(bt1_p["2"][0] + 5.08, bt1_p["2"][1])
    s2.add_wire(bt1_p["2"][0] + 5.08, bt1_p["2"][1], bt1_p["2"][0] + 15.24, bt1_p["2"][1])
    s2.add_power("PWR_FLAG", bt1_p["2"][0] + 15.24, bt1_p["2"][1])

    d2_p = s2.add_symbol(sym_bat54c, "D2", "BAT54C", 419.1, 66.04, "Package_TO_SOT_SMD:SOT-23", "Nexperia", "BAT54C,215", "DigiKey", "1727-2913-1-ND")
    s2.wire_pin_to_power(*d2_p["1"], "+3V3_MCU", "left")
    s2.wire_pin_to_label(*d2_p["2"], "VBATT_CELL", "left")
    s2.wire_pin_to_power(*d2_p["3"], "VBATT", "right", stub=7.62)
    s2.add_junction(d2_p["3"][0] + 7.62, d2_p["3"][1])
    s2.add_wire(d2_p["3"][0] + 7.62, d2_p["3"][1], d2_p["3"][0] + 17.78, d2_p["3"][1])
    s2.add_power("PWR_FLAG", d2_p["3"][0] + 17.78, d2_p["3"][1])

    # Reset R3/SW2/C14 + MD Boot strap R9/SW3
    r3_p = s2.add_symbol(sym_r, "R3", "10.0k 1%", 419.1, 88.9, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
    s2.wire_pin_to_power(*r3_p["1"], "+3V3_MCU", "left")
    s2.wire_pin_to_label(*r3_p["2"], "MCU_RES_N", "right")
    sw2_p = s2.add_symbol(sym_sw, "SW2", "RESET_BTN", 419.1, 99.06, "Button_Switch_SMD:SW_SPST_TL3342", "E-Switch", "TL3342F160QG", "DigiKey", "EG2531CT-ND")
    s2.wire_pin_to_label(*sw2_p["1"], "MCU_RES_N", "left")
    s2.wire_pin_to_power(*sw2_p["2"], "GND", "right")
    c14_p = s2.add_symbol(sym_c, "C14", "100nF 16V", 419.1, 109.22, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R71C104KA01D", "DigiKey", "490-1532-1-ND")
    s2.wire_pin_to_label(*c14_p["1"], "MCU_RES_N", "left")
    s2.wire_pin_to_power(*c14_p["2"], "GND", "right")

    r9_p = s2.add_symbol(sym_r, "R9", "10.0k 1%", 419.1, 124.46, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
    s2.wire_pin_to_power(*r9_p["1"], "+3V3_MCU", "left")
    s2.wire_pin_to_label(*r9_p["2"], "MCU_MD_BOOT", "right")
    sw3_p = s2.add_symbol(sym_sw, "SW3", "BOOT_BTN", 419.1, 134.62, "Button_Switch_SMD:SW_SPST_TL3342", "E-Switch", "TL3342F160QG", "DigiKey", "EG2531CT-ND")
    s2.wire_pin_to_label(*sw3_p["1"], "MCU_MD_BOOT", "left")
    s2.wire_pin_to_power(*sw3_p["2"], "GND", "right")

    # USB-C DFU J3 (ALL 17 pads incl. B-side D+/D-) + USBLC6-2SC6 ESD D1 + 10k/15k VBUS divider!
    sym_usbc = make_ic_symbol(
        "EspressoUI:USB_C_DFU_16P",
        "J",
        "USB4105-GF-A",
        left_pins=[
            ("A4", "VBUS_A4", "passive"),
            ("B4", "VBUS_B4", "passive"),
            ("A9", "VBUS_A9", "passive"),
            ("B9", "VBUS_B9", "passive"),
            ("A5", "CC1", "passive"),
            ("B5", "CC2", "passive"),
            ("A1", "GND_A1", "power_in"),
            ("B1", "GND_B1", "power_in"),
            ("A12", "GND_A12", "power_in"),
            ("B12", "GND_B12", "power_in"),
            ("SH", "SHIELD", "power_in"),
        ],
        right_pins=[
            ("A6", "DP_A", "bidirectional"),
            ("B6", "DP_B", "bidirectional"),
            ("A7", "DM_A", "bidirectional"),
            ("B7", "DM_B", "bidirectional"),
            ("A8", "SBU1", "passive"),
            ("B8", "SBU2", "passive"),
        ],
        box_w=25.4,
    )
    j3_p = s2.add_symbol(sym_usbc, "J3", "USB-C DFU", 358.14, 185.42, "Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal", "GCT", "USB4105-GF-A", "DigiKey", "2073-USB4105-GF-ACT-ND")
    s2.wire_pins_to_shared_label([j3_p["A4"], j3_p["B4"], j3_p["A9"], j3_p["B9"]], "USB_VBUS_5V", "left", stub=5.08)
    s2.wire_pin_to_label(*j3_p["A5"], "USB_CC1", "left")
    s2.wire_pin_to_label(*j3_p["B5"], "USB_CC2", "left")
    s2.wire_pins_to_shared_power([j3_p["A1"], j3_p["B1"], j3_p["A12"], j3_p["B12"], j3_p["SH"]], "GND", "left", stub=7.62)
    s2.wire_pins_to_shared_label([j3_p["A6"], j3_p["B6"]], "USB_DP_CON", "right", stub=5.08)
    s2.wire_pins_to_shared_label([j3_p["A7"], j3_p["B7"]], "USB_DM_CON", "right", stub=5.08)
    s2.add_no_connect(*j3_p["A8"])
    s2.add_no_connect(*j3_p["B8"])

    d1_p = s2.add_symbol(sym_usblc6, "D1", "USBLC6-2SC6", 424.18, 175.26, "Package_TO_SOT_SMD:SOT-23-6", "STMicroelectronics", "USBLC6-2SC6", "DigiKey", "497-5235-1-ND")
    s2.wire_pin_to_label(*d1_p["1"], "USB_DP_CON", "left")
    s2.wire_pin_to_label(*d1_p["3"], "USB_DM_CON", "left")
    s2.wire_pin_to_power(*d1_p["2"], "GND", "left")
    s2.wire_pin_to_label(*d1_p["6"], "USB_DP", "right")
    s2.wire_pin_to_label(*d1_p["4"], "USB_DM", "right")
    s2.wire_pin_to_label(*d1_p["5"], "USB_VBUS_5V", "right")
    s2.add_power("PWR_FLAG", d1_p["5"][0] + 7.62, d1_p["5"][1])

    # USB CC pull-downs + VBUS 10k/15k divider -> 3.0V max to U1.R17 (P407)
    for ref, val, mpn, dpn, na, nb, py in [
        ("R4", "5.1k 1%", "RC0603FR-075K1L", "311-5.10KHRCT-ND", "USB_CC1", "GND", 226.06),
        ("R5", "5.1k 1%", "RC0603FR-075K1L", "311-5.10KHRCT-ND", "USB_CC2", "GND", 236.22),
        ("R6", "10.0k 1%", "RC0603FR-0710KL", "311-10.0KHRCT-ND", "USB_VBUS_5V", "USB_VBUS", 246.38),
        ("R7", "15.0k 1%", "RC0603FR-0715KL", "311-15.0KHRCT-ND", "USB_VBUS", "GND", 256.54),
    ]:
        rp = s2.add_symbol(sym_r, ref, val, 368.3, py, "Resistor_SMD:R_0603_1608Metric", "YAGEO", mpn, "DigiKey", dpn)
        s2.wire_pin_to_label(*rp["1"], na, "left")
        if nb == "GND":
            s2.wire_pin_to_power(*rp["2"], "GND", "right")
        else:
            s2.wire_pin_to_label(*rp["2"], nb, "right")
    c25_p = s2.add_symbol(sym_c, "C25", "100nF 16V", 368.3, 266.7, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R71C104KA01D", "DigiKey", "490-1532-1-ND")
    s2.wire_pin_to_label(*c25_p["1"], "USB_VBUS", "left")
    s2.wire_pin_to_power(*c25_p["2"], "GND", "right")

    # 10-pin ARM SWD Header J4
    sym_swd = make_ic_symbol(
        "EspressoUI:ARM_SWD_10P",
        "J",
        "ARM_SWD_10P",
        left_pins=[("1", "VTREF", "power_in"), ("3", "GND1", "power_in"), ("5", "GND2", "power_in"), ("7", "KEY_NC", "passive"), ("9", "GND3", "power_in")],
        right_pins=[("2", "SWDIO", "bidirectional"), ("4", "SWCLK", "bidirectional"), ("6", "SWO", "bidirectional"), ("8", "NC", "passive"), ("10", "nRESET", "bidirectional")],
        box_w=22.86,
    )
    j4_p = s2.add_symbol(sym_swd, "J4", "ARM_SWD_10P", 426.72, 226.06, "Connector_PinHeader_1.27mm:PinHeader_2x05_P1.27mm_Vertical_SMD", "Samtec", "FTSH-105-01-L-DV-K", "DigiKey", "SAM8796-ND")
    s2.wire_pin_to_power(*j4_p["1"], "+3V3_MCU", "left", stub=7.62, vdrop=-2.54)
    s2.wire_pins_to_shared_power([j4_p["3"], j4_p["5"], j4_p["9"]], "GND", "left", stub=7.62)
    s2.add_no_connect(*j4_p["7"])
    s2.wire_pin_to_label(*j4_p["2"], "SWDIO", "right")
    s2.wire_pin_to_label(*j4_p["4"], "SWCLK", "right")
    s2.wire_pin_to_label(*j4_p["6"], "SWO", "right")
    s2.add_no_connect(*j4_p["8"])
    s2.wire_pin_to_label(*j4_p["10"], "MCU_RES_N", "right")

    # Test points TP1..TP6
    for tref, net, is_pwr, tx, ty in [
        ("TP1", "+5V0_SELV", True, 495.3, 198.12),
        ("TP2", "+3V3_MCU", True, 495.3, 208.28),
        ("TP3", "VBATT", True, 495.3, 218.44),
        ("TP4", "GND", True, 495.3, 228.6),
        ("TP5", "SWDIO", False, 495.3, 238.76),
        ("TP6", "SWCLK", False, 495.3, 248.92),
        ("TP7", "LCD_EXTCLK", False, 495.3, 259.08),
    ]:
        tp_p = s2.add_symbol(sym_tp, tref, f"TP_{net}", tx, ty, "TestPoint:TestPoint_Pad_D1.5mm", "Keystone Electronics", "5015", "DigiKey", "36-5015CT-ND")
        if is_pwr:
            s2.wire_pin_to_power(*tp_p["1"], net, "left")
        else:
            s2.wire_pin_to_label(*tp_p["1"], net, "left")

    # =========================================================================
    # SHEET 3: U1 Units 2 & 3 (Remaining Active IO Pinmux — ZERO Duplicates!)
    # =========================================================================
    s3 = SheetBuilder("sheet_03_ra8d2_io_pinmux.kicad_sch", "RA8D2 289-BGA IO Pinmux — U1 Units 2 & 3", s3_uuid, "A2", pwr_base=300)
    s3.add_text(
        "SHEET 3: U1 (UNITS 2 & 3 OF 3) — R7KA8D2KFLCAC ACTIVE I/O PINMUX LOCKED TO specs/pinmux.json (ZERO EXTERNAL SDRAM)\n"
        "Unit 2: GLCDC 24-bit RGB + GT911 Touch + SWD | Unit 3: ESP32-C6 + M33 HV Safety + Sensors + Switches + Scale (P409/410/411) + EC11",
        25.4,
        17.78,
        size=1.778,
    )
    u1_u2 = s3.add_symbol(sym_ra8, "U1", "R7KA8D2KFLCAC", 132.08, 139.7, ra8_fp, "Renesas Electronics", "R7KA8D2KFLCAC", "DigiKey", "R7KA8D2KFLCAC-ND", unit=2)
    for p in bank_a[:19]:
        s3.wire_pin_to_label(*u1_u2[p["ball"]], p["signal"], "left")
    for p in bank_a[19:]:
        s3.wire_pin_to_label(*u1_u2[p["ball"]], p["signal"], "right")

    u1_u3 = s3.add_symbol(sym_ra8, "U1", "R7KA8D2KFLCAC", 304.8, 139.7, ra8_fp, "Renesas Electronics", "R7KA8D2KFLCAC", "DigiKey", "R7KA8D2KFLCAC-ND", unit=3)
    for p in bank_b[:18]:
        s3.wire_pin_to_label(*u1_u3[p["ball"]], p["signal"], "left")
    for p in bank_b[18:]:
        s3.wire_pin_to_label(*u1_u3[p["ball"]], p["signal"], "right")

    # =========================================================================
    # SHEET 4: Exact 29-Pin ESP32-C6-WROOM-1-N8 Radio & RF Keepout
    # =========================================================================
    s4 = SheetBuilder("sheet_04_esp32c6_radio.kicad_sch", "ESP32-C6-WROOM-1-N8 Radio & RF Keepout", s4_uuid, "A3", pwr_base=400)
    s4.add_text(
        "SHEET 4: ESP32-C6-WROOM-1-N8 (EXACT 29-PIN SYMBOL & Peripherals:XCVR_ESP32-C6-WROOM-1-N8 KEEPOUT FOOTPRINT)\n"
        "Pin 15 = IO9_BOOT (pulled UP 10k, NOT GND!) | Pin 10 = IO8 (10k PU strapping) | 1k series isolation on J6 UART header",
        25.4,
        20.32,
        size=1.778,
    )
    sym_c6 = make_ic_symbol(
        "EspressoUI:ESP32_C6_WROOM_29P",
        "U",
        "ESP32-C6-WROOM-1-N8",
        left_pins=[
            ("1", "GND", "power_in"),
            ("2", "3V3", "power_in"),
            ("3", "EN", "input"),
            ("4", "IO4", "bidirectional"),
            ("5", "IO5", "bidirectional"),
            ("6", "IO6_SCK", "bidirectional"),
            ("7", "IO7_MOSI", "bidirectional"),
            ("8", "IO0", "bidirectional"),
            ("9", "IO1", "bidirectional"),
            ("10", "IO8_STRAP", "bidirectional"),
            ("11", "IO10_CS", "bidirectional"),
            ("12", "IO11_HSK", "bidirectional"),
            ("13", "IO12", "bidirectional"),
            ("14", "IO13", "bidirectional"),
            ("15", "IO9_BOOT", "bidirectional"),
        ],
        right_pins=[
            ("16", "IO18", "bidirectional"),
            ("17", "IO19", "bidirectional"),
            ("18", "IO20", "bidirectional"),
            ("19", "IO21", "bidirectional"),
            ("20", "IO22", "bidirectional"),
            ("21", "IO23", "bidirectional"),
            ("22", "NC", "passive"),
            ("23", "IO15_STRAP", "bidirectional"),
            ("24", "RXD0_IO17", "bidirectional"),
            ("25", "TXD0_IO16", "bidirectional"),
            ("26", "IO3_DRDY", "bidirectional"),
            ("27", "IO2_MISO", "bidirectional"),
            ("28", "GND_28", "power_in"),
            ("29", "EPAD", "power_in"),
        ],
        box_w=40.64,
    )
    u2_p = s4.add_symbol(sym_c6, "U2", "ESP32-C6-WROOM-1-N8", 182.88, 114.3, "Peripherals:XCVR_ESP32-C6-WROOM-1-N8", "Espressif Systems", "ESP32-C6-WROOM-1-N8", "DigiKey", "1965-ESP32-C6-WROOM-1-N8CT-ND")
    s4.wire_pin_to_power(*u2_p["1"], "GND", "left", stub=12.7)
    s4.wire_pin_to_power(*u2_p["2"], "+3V3_MCU", "left", stub=20.32)
    s4.wire_pin_to_label(*u2_p["3"], "C6_RESET_N", "left")
    for nc_pin in ("4", "5", "8", "9", "13", "14"):
        s4.add_no_connect(*u2_p[nc_pin])
    s4.wire_pin_to_label(*u2_p["6"], "C6_SPI_SCK", "left")
    s4.wire_pin_to_label(*u2_p["7"], "C6_SPI_MOSI", "left")
    s4.wire_pin_to_label(*u2_p["10"], "C6_IO8_STRAP", "left")
    s4.wire_pin_to_label(*u2_p["11"], "C6_SPI_CS_N", "left")
    s4.wire_pin_to_label(*u2_p["12"], "C6_HANDSHAKE", "left")
    s4.wire_pin_to_label(*u2_p["15"], "C6_BOOT_N", "left")

    for nc_pin in ("16", "17", "18", "19", "20", "21", "22", "23"):
        s4.add_no_connect(*u2_p[nc_pin])
    s4.wire_pin_to_label(*u2_p["24"], "C6_UART_RX", "right")
    s4.wire_pin_to_label(*u2_p["25"], "C6_UART_TX", "right")
    s4.wire_pin_to_label(*u2_p["26"], "C6_DATA_READY", "right")
    s4.wire_pin_to_label(*u2_p["27"], "C6_SPI_MISO", "right")
    s4.wire_pins_to_shared_power([u2_p["28"], u2_p["29"]], "GND", "right", stub=7.62)

    # Strapping pull-ups, EN RC, decoupling
    for ref, val, net_a, net_b, ry in [
        ("R20", "10.0k 1%", "+3V3_MCU", "C6_RESET_N", 76.2),
        ("R21", "10.0k 1%", "+3V3_MCU", "C6_BOOT_N", 101.6),
        ("R24", "10.0k 1%", "+3V3_MCU", "C6_IO8_STRAP", 116.84),
    ]:
        rp = s4.add_symbol(sym_r, ref, val, 81.28, ry, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
        s4.wire_pin_to_power(*rp["1"], net_a, "left")
        s4.wire_pin_to_label(*rp["2"], net_b, "right")
    c30_p = s4.add_symbol(sym_c, "C30", "1uF 16V", 81.28, 86.36, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R61C105KA93D", "DigiKey", "490-1524-1-ND")
    s4.wire_pin_to_label(*c30_p["1"], "C6_RESET_N", "left")
    s4.wire_pin_to_power(*c30_p["2"], "GND", "right")
    c31_p = s4.add_symbol(sym_c, "C31", "22uF 10V", 81.28, 134.62, "Capacitor_SMD:C_0805_2012Metric", "Murata", "GRM21BR61A226ME51L", "DigiKey", "490-7202-1-ND")
    s4.wire_pin_to_power(*c31_p["1"], "+3V3_MCU", "left")
    s4.wire_pin_to_power(*c31_p["2"], "GND", "right")
    c32_p = s4.add_symbol(sym_c, "C32", "100nF 16V", 81.28, 144.78, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R71C104KA01D", "DigiKey", "490-1532-1-ND")
    s4.wire_pin_to_power(*c32_p["1"], "+3V3_MCU", "left")
    s4.wire_pin_to_power(*c32_p["2"], "GND", "right")

    # 1k series isolation resistors R22/R23 between J6 recovery UART header & RA8D2/ESP32-C6 UART
    r22_p = s4.add_symbol(sym_r, "R22", "1.0k 1%", 284.48, 101.6, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-071KL", "DigiKey", "311-1.00KHRCT-ND")
    s4.wire_pin_to_label(*r22_p["1"], "C6_UART_TX", "left")
    s4.wire_pin_to_label(*r22_p["2"], "C6_HDR_TX", "right")
    r23_p = s4.add_symbol(sym_r, "R23", "1.0k 1%", 284.48, 114.3, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-071KL", "DigiKey", "311-1.00KHRCT-ND")
    s4.wire_pin_to_label(*r23_p["1"], "C6_UART_RX", "left")
    s4.wire_pin_to_label(*r23_p["2"], "C6_HDR_RX", "right")

    sym_c6_uart = make_ic_symbol(
        "EspressoUI:C6_UART_HDR",
        "J",
        "C6_RECOVERY_UART",
        left_pins=[("1", "3V3", "power_in"), ("2", "TXD0", "bidirectional"), ("3", "RXD0", "bidirectional"), ("4", "EN", "bidirectional"), ("5", "IO9_BOOT", "bidirectional"), ("6", "GND", "power_in")],
        right_pins=[],
        box_w=25.4,
    )
    j6_p = s4.add_symbol(sym_c6_uart, "J6", "C6_UART_6P", 345.44, 111.76, "Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical", "Molex", "0022284060", "DigiKey", "WM6506-ND")
    s4.wire_pin_to_power(*j6_p["1"], "+3V3_MCU", "left")
    s4.wire_pin_to_label(*j6_p["2"], "C6_HDR_TX", "left")
    s4.wire_pin_to_label(*j6_p["3"], "C6_HDR_RX", "left")
    s4.wire_pin_to_label(*j6_p["4"], "C6_RESET_N", "left")
    s4.wire_pin_to_label(*j6_p["5"], "C6_BOOT_N", "left")
    s4.wire_pin_to_power(*j6_p["6"], "GND", "left")

    # =========================================================================
    # SHEET 5: Exact 51P ER-TFT070-6 FPC, GT911 + ESD, Full 25P TPS65150, Complete TPS61169
    # =========================================================================
    s5 = SheetBuilder("sheet_05_display_tft_bias.kicad_sch", "ER-TFT070-6 FPC50 (Exact), GT911, TPS65150 (25P) & TPS61169", s5_uuid, "A2", pwr_base=500)
    s5.add_text(
        "SHEET 5: EXACT 50-PIN+MP ER-TFT070-6 FPC (Molex 54132-5033) | GT911 CTP w/ ESD | FULL 25-PIN TPS65150RGER (SLVS576B) | TPS61169DCKR (172.9 mA)\n"
        "Bias: AVDD=+9.57V (147k/20k @ Vfb=1.146V + 100pF FF), VGH=+18.21V (280k/20k on CPI, 330nF flying), VGL=-6.05V (249k/49.9k), VCOM=3.83V (150k/100k + 1uF) | FDLY->VIN",
        25.4,
        15.24,
        size=1.778,
    )

    fpc_map_left = [
        ("1", "LED_A1", "LCD_LED_A"), ("2", "LED_A2", "LCD_LED_A"),
        ("3", "LED_K1", "LCD_LED_K"), ("4", "LED_K2", "LCD_LED_K"),
        ("5", "GND5", "PWR:GND"), ("6", "VCOM6", "LCD_VCOM"),
        ("7", "DVDD_3V3", "PWR:+3V3_MCU"), ("8", "MODE_DE", "PWR:+3V3_MCU"),
        ("9", "DE", "LCD_DE"), ("10", "VSYNC", "LCD_VSYNC"), ("11", "HSYNC", "LCD_HSYNC"),
        ("12", "B7", "LCD_B7"), ("13", "B6", "LCD_B6"), ("14", "B5", "LCD_B5"), ("15", "B4", "LCD_B4"),
        ("16", "B3", "LCD_B3"), ("17", "B2", "LCD_B2"), ("18", "B1", "LCD_B1"), ("19", "B0", "LCD_B0"),
        ("20", "G7", "LCD_G7"), ("21", "G6", "LCD_G6"), ("22", "G5", "LCD_G5"), ("23", "G4", "LCD_G4"),
        ("24", "G3", "LCD_G3"), ("25", "G2", "LCD_G2"),
    ]
    fpc_map_right = [
        ("26", "G1", "LCD_G1"), ("27", "G0", "LCD_G0"),
        ("28", "R7", "LCD_R7"), ("29", "R6", "LCD_R6"), ("30", "R5", "LCD_R5"), ("31", "R4", "LCD_R4"),
        ("32", "R3", "LCD_R3"), ("33", "R2", "LCD_R2"), ("34", "R1", "LCD_R1"), ("35", "R0", "LCD_R0"),
        ("36", "GND36", "PWR:GND"), ("37", "DCLK", "LCD_CLK"), ("38", "GND38", "PWR:GND"),
        ("39", "LR_HI", "PWR:+3V3_MCU"), ("40", "UD_LO", "PWR:GND"),
        ("41", "VGH_18V", "PWR:VGH_18V"), ("42", "VGL_N6V", "PWR:VGL_N6V"), ("43", "AVDD_9V6", "PWR:AVDD_9V6"),
        ("44", "RESET", "LCD_RST_N"), ("45", "NC45", "NC"), ("46", "VCOM46", "LCD_VCOM"),
        ("47", "DITHB_HI", "PWR:+3V3_MCU"), ("48", "GND48", "PWR:GND"),
        ("49", "NC49", "NC"), ("50", "NC50", "NC"), ("MP", "SHIELD_MP", "PWR:GND"),
    ]
    sym_fpc = make_ic_symbol(
        "EspressoUI:ER_TFT070_6_FPC50",
        "J",
        "ER-TFT070-6_FPC50",
        [(n, nm, "power_in" if (t.startswith("PWR:") or t == "LCD_VCOM") else "bidirectional") for n, nm, t in fpc_map_left],
        [(n, nm, "power_in" if (t.startswith("PWR:") or t == "LCD_VCOM") else ("passive" if t == "NC" else "bidirectional")) for n, nm, t in fpc_map_right],
        box_w=38.1,
    )
    j1_p = s5.add_symbol(sym_fpc, "J1", "ER-TFT070-6 FPC50", 111.76, 121.92, "Connector_FFC-FPC:Molex_54132-5033_1x50-1MP_P0.5mm_Horizontal", "Molex", "0541325062", "DigiKey", "WM19044CT-ND")
    for n, _, tgt in fpc_map_left:
        if tgt.startswith("PWR:"):
            s5.wire_pin_to_power(*j1_p[n], tgt[4:], "left", stub=12.7)
        elif tgt == "NC":
            s5.add_no_connect(*j1_p[n])
        else:
            s5.wire_pin_to_label(*j1_p[n], tgt, "left")
    for n, _, tgt in fpc_map_right:
        if tgt.startswith("PWR:"):
            s5.wire_pin_to_power(*j1_p[n], tgt[4:], "right", stub=12.7)
        elif tgt == "NC":
            s5.add_no_connect(*j1_p[n])
        else:
            s5.wire_pin_to_label(*j1_p[n], tgt, "right")

    # GT911 Capacitive Touch Header J2 + 100nF C39 + INT 0x5D strap R32 + USBLC6-2SC6 ESD D4
    sym_ctp = make_ic_symbol(
        "EspressoUI:CTP_I2C_6P",
        "J",
        "GT911_CTP_6P",
        left_pins=[("1", "VDD_3V3", "power_in"), ("2", "GND", "power_in"), ("3", "SDA", "bidirectional"), ("4", "SCL", "bidirectional"), ("5", "INT_N", "bidirectional"), ("6", "RST_N", "bidirectional")],
        right_pins=[],
        box_w=22.86,
    )
    j2_p = s5.add_symbol(sym_ctp, "J2", "GT911 CTP 6P", 132.08, 223.52, "Connector_FFC-FPC:Hirose_FH12-6S-0.5SH_1x06-1MP_P0.50mm_Horizontal", "Hirose Electric", "FH12-6S-0.5SH(55)", "DigiKey", "HFK106CT-ND")
    s5.wire_pin_to_power(*j2_p["1"], "+3V3_MCU", "left", stub=15.24)
    s5.wire_pin_to_power(*j2_p["2"], "GND", "left", stub=22.86)
    s5.wire_pin_to_label(*j2_p["3"], "TP_I2C_SDA", "left")
    s5.wire_pin_to_label(*j2_p["4"], "TP_I2C_SCL", "left")
    s5.wire_pin_to_label(*j2_p["5"], "TP_INT_N", "left")
    s5.wire_pin_to_label(*j2_p["6"], "LCD_RST_N", "left")

    r30_p = s5.add_symbol(sym_r, "R30", "4.7k 1%", 55.88, 213.36, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-074K7L", "DigiKey", "311-4.70KHRCT-ND")
    s5.wire_pin_to_power(*r30_p["1"], "+3V3_MCU", "left")
    s5.wire_pin_to_label(*r30_p["2"], "TP_I2C_SDA", "right")
    r31_p = s5.add_symbol(sym_r, "R31", "4.7k 1%", 55.88, 223.52, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-074K7L", "DigiKey", "311-4.70KHRCT-ND")
    s5.wire_pin_to_power(*r31_p["1"], "+3V3_MCU", "left")
    s5.wire_pin_to_label(*r31_p["2"], "TP_I2C_SCL", "right")
    r32_p = s5.add_symbol(sym_r, "R32", "10.0k 0x5D", 55.88, 233.68, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
    s5.wire_pin_to_label(*r32_p["1"], "TP_INT_N", "left")
    s5.wire_pin_to_power(*r32_p["2"], "GND", "right")
    c39_p = s5.add_symbol(sym_c, "C39", "100nF 16V", 55.88, 243.84, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R71C104KA01D", "DigiKey", "490-1532-1-ND")
    s5.wire_pin_to_power(*c39_p["1"], "+3V3_MCU", "left")
    s5.wire_pin_to_power(*c39_p["2"], "GND", "right")
    d4_p = s5.add_symbol(sym_usblc6, "D4", "USBLC6-2SC6", 132.08, 256.54, "Package_TO_SOT_SMD:SOT-23-6", "STMicroelectronics", "USBLC6-2SC6", "DigiKey", "497-5235-1-ND")
    s5.wire_pin_to_label(*d4_p["1"], "TP_I2C_SDA", "left")
    s5.wire_pin_to_label(*d4_p["3"], "TP_I2C_SCL", "left")
    s5.wire_pin_to_power(*d4_p["2"], "GND", "left")
    s5.add_no_connect(*d4_p["6"])
    s5.add_no_connect(*d4_p["4"])
    s5.wire_pin_to_power(*d4_p["5"], "+3V3_MCU", "right")

    # Full 25-pin TPS65150RGER (TI SLVS576 VQFN-24-1EP)
    sym_u10 = make_ic_symbol(
        "EspressoUI:TPS65150RGER_25P",
        "U",
        "TPS65150RGER",
        left_pins=[
            ("7", "VIN", "power_in"),
            ("16", "CTRL", "input"),
            ("1", "COMP", "passive"),
            ("3", "FDLY", "passive"),
            ("5", "DLY1", "passive"),
            ("6", "DLY2", "passive"),
            ("23", "REF", "passive"),
            ("17", "ADJ", "passive"),
            ("14", "IN", "input"),
            ("10", "PGND1", "power_in"),
            ("11", "PGND2", "power_in"),
            ("22", "GND", "power_in"),
            ("25", "EP", "power_in"),
        ],
        right_pins=[
            ("8", "SW1", "passive"),
            ("9", "SW2", "passive"),
            ("4", "FB", "input"),
            ("2", "GD", "output"),
            ("12", "SUP", "power_in"),
            ("13", "VCOM", "power_out"),
            ("15", "FBP", "input"),
            ("18", "VGH", "power_out"),
            ("19", "CPI", "passive"),
            ("20", "DRVP", "passive"),
            ("21", "DRVN", "passive"),
            ("24", "FBN", "input"),
        ],
        box_w=33.02,
    )
    u10_p = s5.add_symbol(sym_u10, "U10", "TPS65150RGER", 294.64, 83.82, "Package_DFN_QFN:VQFN-24-1EP_4x4mm_P0.5mm_EP2.45x2.45mm", "Texas Instruments", "TPS65150RGER", "DigiKey", "296-24372-1-ND")
    s5.wire_pin_to_power(*u10_p["7"], "+5V0_SELV", "left")
    s5.wire_pin_to_label(*u10_p["16"], "LCD_TCON3", "left")
    s5.wire_pin_to_label(*u10_p["1"], "BIAS_COMP", "left")
    s5.wire_pin_to_label(*u10_p["3"], "BIAS_FDLY", "left")
    s5.wire_pin_to_label(*u10_p["5"], "BIAS_DLY1", "left")
    s5.wire_pin_to_label(*u10_p["6"], "BIAS_DLY2", "left")
    s5.wire_pin_to_label(*u10_p["23"], "BIAS_REF", "left")
    s5.wire_pin_to_label(*u10_p["17"], "BIAS_ADJ", "left")
    s5.wire_pin_to_label(*u10_p["14"], "BIAS_VCOM_IN", "left")
    s5.wire_pins_to_shared_power([u10_p["10"], u10_p["11"], u10_p["22"], u10_p["25"]], "GND", "left", stub=7.62)

    s5.wire_pins_to_shared_label([u10_p["8"], u10_p["9"]], "BIAS_SW", "right", stub=7.62)
    s5.wire_pin_to_label(*u10_p["4"], "BIAS_FB", "right")
    s5.add_no_connect(*u10_p["2"])
    s5.wire_pin_to_power(*u10_p["12"], "AVDD_9V6", "right", stub=12.7)
    s5.wire_pin_to_label(*u10_p["13"], "LCD_VCOM", "right")
    s5.wire_pin_to_label(*u10_p["15"], "BIAS_FBP", "right")
    s5.wire_pin_to_power(*u10_p["18"], "VGH_18V", "right", stub=12.7)
    s5.wire_pin_to_label(*u10_p["19"], "BIAS_CPI", "right")
    s5.wire_pin_to_label(*u10_p["20"], "BIAS_DRVP", "right")
    s5.wire_pin_to_label(*u10_p["21"], "BIAS_DRVN", "right")
    s5.wire_pin_to_label(*u10_p["24"], "BIAS_FBN", "right")

    # TPS65150 boost inductor L4 + Schottky D6 -> AVDD_9V6 (+ PWR_FLAGs)
    l4_p = s5.add_symbol(sym_l, "L4", "4.7uH 2.5A", 398.78, 40.64, "Inductor_SMD:L_Vishay_IFSC-1515AH_4x4x1.8mm", "Bourns", "SRN4018-4R7M", "DigiKey", "SRN4018-4R7MCT-ND")
    s5.wire_pin_to_power(*l4_p["1"], "+5V0_SELV", "left")
    s5.wire_pin_to_label(*l4_p["2"], "BIAS_SW", "right")
    d6_p = s5.add_symbol(sym_d, "D6", "SS24 40V 2A", 398.78, 50.8, "Diode_SMD:D_SMA", "onsemi", "SS24", "DigiKey", "SS24FSCT-ND")
    s5.wire_pin_to_label(*d6_p["2"], "BIAS_SW", "left")
    s5.wire_pin_to_power(*d6_p["1"], "AVDD_9V6", "right", stub=7.62)
    s5.add_junction(d6_p["1"][0] + 7.62, d6_p["1"][1])
    s5.add_wire(d6_p["1"][0] + 7.62, d6_p["1"][1], d6_p["1"][0] + 17.78, d6_p["1"][1])
    s5.add_power("PWR_FLAG", d6_p["1"][0] + 17.78, d6_p["1"][1])

    # Charge pumps: VGH tripler -> CPI (330nF flying caps per SLVS576B §8.2.2.8.1!) & VGL inverting
    c44_p = s5.add_symbol(sym_c, "C44", "330nF 50V X7R", 398.78, 63.5, "Capacitor_SMD:C_0805_2012Metric", "Murata", "GRM21BR71H334KA88L", "DigiKey", "490-1678-1-ND")
    s5.wire_pin_to_label(*c44_p["1"], "BIAS_DRVP", "left")
    s5.wire_pin_to_label(*c44_p["2"], "VGH_CP1", "right")
    d7_p = s5.add_symbol(sym_bat54s, "D7", "BAT54S", 464.82, 63.5, "Package_TO_SOT_SMD:SOT-23", "Nexperia", "BAT54S,215", "DigiKey", "1727-1662-1-ND")
    s5.wire_pin_to_power(*d7_p["1"], "AVDD_9V6", "left")
    s5.wire_pin_to_label(*d7_p["2"], "VGH_CP2", "left")
    s5.wire_pin_to_label(*d7_p["3"], "VGH_CP1", "right")
    c56_p = s5.add_symbol(sym_c, "C56", "330nF 50V X7R", 520.7, 63.5, "Capacitor_SMD:C_0805_2012Metric", "Murata", "GRM21BR71H334KA88L", "DigiKey", "490-1678-1-ND")
    s5.wire_pin_to_label(*c56_p["1"], "VGH_CP2", "left")
    s5.wire_pin_to_power(*c56_p["2"], "GND", "right")
    c45_p = s5.add_symbol(sym_c, "C45", "330nF 50V X7R", 398.78, 76.2, "Capacitor_SMD:C_0805_2012Metric", "Murata", "GRM21BR71H334KA88L", "DigiKey", "490-1678-1-ND")
    s5.wire_pin_to_label(*c45_p["1"], "BIAS_DRVP", "left")
    s5.wire_pin_to_label(*c45_p["2"], "VGH_CP3", "right")
    d8_p = s5.add_symbol(sym_bat54s, "D8", "BAT54S", 464.82, 81.28, "Package_TO_SOT_SMD:SOT-23", "Nexperia", "BAT54S,215", "DigiKey", "1727-1662-1-ND")
    s5.wire_pin_to_label(*d8_p["1"], "VGH_CP2", "left")
    s5.wire_pin_to_label(*d8_p["2"], "BIAS_CPI", "left")
    s5.wire_pin_to_label(*d8_p["3"], "VGH_CP3", "right")

    c46_p = s5.add_symbol(sym_c, "C46", "330nF 50V X7R", 398.78, 91.44, "Capacitor_SMD:C_0805_2012Metric", "Murata", "GRM21BR71H334KA88L", "DigiKey", "490-1678-1-ND")
    s5.wire_pin_to_label(*c46_p["1"], "BIAS_DRVN", "left")
    s5.wire_pin_to_label(*c46_p["2"], "VGL_CP", "right")
    d9_p = s5.add_symbol(sym_bat54s, "D9", "BAT54S", 464.82, 99.06, "Package_TO_SOT_SMD:SOT-23", "Nexperia", "BAT54S,215", "DigiKey", "1727-1662-1-ND")
    s5.wire_pin_to_power(*d9_p["1"], "VGL_N6V", "left", stub=10.16)
    s5.add_junction(d9_p["1"][0] - 10.16, d9_p["1"][1])
    s5.add_wire(d9_p["1"][0] - 10.16, d9_p["1"][1], d9_p["1"][0] - 10.16, d9_p["1"][1] - 7.62)
    s5.add_power("PWR_FLAG", d9_p["1"][0] - 10.16, d9_p["1"][1] - 7.62)
    s5.wire_pin_to_power(*d9_p["2"], "GND", "left")
    s5.wire_pin_to_label(*d9_p["3"], "VGL_CP", "right")

    # TPS65150 dividers, compensation, delays, output caps (SLVS576B exact!)
    bias_rs = [
        ("R40", "147k 1%", "RC0603FR-07147KL", "311-147KHRCT-ND", "AVDD_9V6", "BIAS_FB", True, 254.0, 129.54),
        ("R41", "20.0k 1%", "RC0603FR-0720KL", "311-20.0KHRCT-ND", "BIAS_FB", "GND", False, 254.0, 139.7),
        ("R42", "280k 1%", "RC0603FR-07280KL", "311-280KHRCT-ND", "BIAS_CPI", "BIAS_FBP", False, 304.8, 129.54),
        ("R43", "20.0k 1%", "RC0603FR-0720KL", "311-20.0KHRCT-ND", "BIAS_FBP", "GND", False, 304.8, 139.7),
        ("R44", "249k 1%", "RC0603FR-07249KL", "311-249KHRCT-ND", "VGL_N6V", "BIAS_FBN", True, 355.6, 129.54),
        ("R45", "49.9k 1%", "RC0603FR-0749K9L", "311-49.9KHRCT-ND", "BIAS_FBN", "BIAS_REF", False, 355.6, 139.7),
        ("R46", "150k 1%", "RC0603FR-07150KL", "311-150KHRCT-ND", "AVDD_9V6", "BIAS_VCOM_IN", True, 406.4, 129.54),
        ("R47", "100k 1%", "RC0603FR-07100KL", "311-100KHRCT-ND", "BIAS_VCOM_IN", "GND", False, 406.4, 139.7),
        ("R49", "100k PD", "RC0603FR-07100KL", "311-100KHRCT-ND", "LCD_TCON3", "GND", False, 457.2, 139.7),
    ]
    for ref, val, mpn, dpn, na, nb, a_is_pwr, rx, ry in bias_rs:
        rp = s5.add_symbol(sym_r, ref, val, rx, ry, "Resistor_SMD:R_0603_1608Metric", "YAGEO", mpn, "DigiKey", dpn)
        if a_is_pwr:
            s5.wire_pin_to_power(*rp["1"], na, "left")
        else:
            s5.wire_pin_to_label(*rp["1"], na, "left")
        if nb == "GND":
            s5.wire_pin_to_power(*rp["2"], "GND", "right")
        else:
            s5.wire_pin_to_label(*rp["2"], nb, "right")

    bias_cs = [
        ("C40", "10uF 25V X7R", "AVDD_9V6", True, "GND", True, 254.0, 154.94, "Capacitor_SMD:C_0805_2012Metric", "Murata", "GRM21BR71E106KA73L", "490-10475-1-ND"),
        ("C41", "4.7uF 50V X7R", "BIAS_CPI", False, "GND", True, 304.8, 154.94, "Capacitor_SMD:C_0805_2012Metric", "TDK", "C2012X7R1H475K125AB", "445-173573-1-ND"),
        ("C42", "4.7uF 25V X7R", "VGL_N6V", True, "GND", True, 355.6, 154.94, "Capacitor_SMD:C_0805_2012Metric", "Murata", "GRM21BR71E475KA73L", "490-7206-1-ND"),
        ("C47", "2.2nF 50V X7R", "BIAS_COMP", False, "GND", True, 406.4, 154.94, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R71H222KA01D", "490-1504-1-ND"),
        ("C48", "220nF 50V", "BIAS_REF", False, "GND", True, 457.2, 154.94, "Capacitor_SMD:C_0603_1608Metric", "TDK", "C1608X7R1H224K080AB", "445-173571-1-ND"),
        ("C49", "10nF 50V X7R", "BIAS_DLY1", False, "GND", True, 254.0, 167.64, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R71H103KA01D", "490-1512-1-ND"),
        ("C50", "10nF 50V X7R", "BIAS_DLY2", False, "GND", True, 304.8, 167.64, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R71H103KA01D", "490-1512-1-ND"),
        ("C51", "100nF 16V", "BIAS_FDLY", False, "+5V0_SELV", True, 355.6, 167.64, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R71C104KA01D", "490-1532-1-ND"),
        ("C54", "1uF 25V X7R", "AVDD_9V6", True, "GND", True, 406.4, 167.64, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R71E105KA12D", "490-10467-1-ND"),
        ("C55", "100pF 50V C0G", "AVDD_9V6", True, "BIAS_FB", False, 457.2, 167.64, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM1885C1H101JA01D", "490-1427-1-ND"),
        ("C57", "1nF 50V C0G", "BIAS_VCOM_IN", False, "GND", True, 254.0, 180.34, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM1885C1H102JA01D", "490-1414-1-ND"),
        ("C58", "1uF 16V", "LCD_VCOM", False, "GND", True, 304.8, 180.34, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R61C105KA93D", "490-1524-1-ND"),
        ("C59", "22pF 50V C0G", "BIAS_ADJ", False, "GND", True, 355.6, 180.34, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM1885C1H220JA01D", "490-1411-1-ND"),
    ]
    for ref, val, net_a, a_is_pwr, net_b, b_is_pwr, cx, cy, fp, mfr, mpn, dpn in bias_cs:
        cp = s5.add_symbol(sym_c, ref, val, cx, cy, fp, mfr, mpn, "DigiKey", dpn)
        if a_is_pwr:
            s5.wire_pin_to_power(*cp["1"], net_a, "left")
        else:
            s5.wire_pin_to_label(*cp["1"], net_a, "left")
        if b_is_pwr:
            s5.wire_pin_to_power(*cp["2"], net_b, "right")
        else:
            s5.wire_pin_to_label(*cp["2"], net_b, "right")

    # Complete TPS61169DCKR Backlight Driver U11 (VIN/VOUT caps, 100k CTRL PD, 60V B160, R38=1.18R -> 172.9 mA)
    sym_u11 = make_ic_symbol(
        "EspressoUI:TPS61169DCKR",
        "U",
        "TPS61169DCKR",
        left_pins=[("5", "VIN", "power_in"), ("4", "CTRL_PWM", "input"), ("2", "GND", "power_in")],
        right_pins=[("1", "SW", "passive"), ("3", "FB", "input")],
        box_w=27.94,
    )
    u11_p = s5.add_symbol(sym_u11, "U11", "TPS61169DCKR", 289.56, 218.44, "Package_TO_SOT_SMD:SOT-353_SC-70-5", "Texas Instruments", "TPS61169DCKR", "DigiKey", "296-37817-1-ND")
    s5.wire_pin_to_power(*u11_p["5"], "+5V0_SELV", "left")
    s5.wire_pin_to_label(*u11_p["4"], "LCD_BLEN", "left")
    s5.wire_pin_to_power(*u11_p["2"], "GND", "left")
    s5.wire_pin_to_label(*u11_p["1"], "BL_SW", "right")
    s5.wire_pin_to_label(*u11_p["3"], "LCD_LED_K", "right")

    l3_p = s5.add_symbol(sym_l, "L3", "10uH 1.4A", 363.22, 203.2, "Inductor_SMD:L_Vishay_IFSC-1515AH_4x4x1.8mm", "Bourns", "SRN4018-100M", "DigiKey", "SRN4018-100MCT-ND")
    s5.wire_pin_to_power(*l3_p["1"], "+5V0_SELV", "left")
    s5.wire_pin_to_label(*l3_p["2"], "BL_SW", "right")
    d5_p = s5.add_symbol(sym_d, "D5", "B160 60V 1A", 363.22, 213.36, "Diode_SMD:D_SMA", "Diodes Incorporated", "B160-13-F", "DigiKey", "B160-FDICT-ND")
    s5.wire_pin_to_label(*d5_p["2"], "BL_SW", "left")
    s5.wire_pin_to_label(*d5_p["1"], "LCD_LED_A", "right")
    r38_p = s5.add_symbol(sym_r, "R38", "1.18R 1%", 363.22, 223.52, "Resistor_SMD:R_0805_2012Metric", "YAGEO", "RC0805FR-071R18L", "DigiKey", "311-1.18CRCT-ND")
    s5.wire_pin_to_label(*r38_p["1"], "LCD_LED_K", "left")
    s5.wire_pin_to_power(*r38_p["2"], "GND", "right")
    r39_p = s5.add_symbol(sym_r, "R39", "100k PD", 363.22, 233.68, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-07100KL", "DigiKey", "311-100KHRCT-ND")
    s5.wire_pin_to_label(*r39_p["1"], "LCD_BLEN", "left")
    s5.wire_pin_to_power(*r39_p["2"], "GND", "right")
    c52_p = s5.add_symbol(sym_c, "C52", "1uF 16V", 424.18, 213.36, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R61C105KA93D", "DigiKey", "490-1524-1-ND")
    s5.wire_pin_to_power(*c52_p["1"], "+5V0_SELV", "left")
    s5.wire_pin_to_power(*c52_p["2"], "GND", "right")
    c53_p = s5.add_symbol(sym_c, "C53", "2.2uF 50V X7R", 424.18, 226.06, "Capacitor_SMD:C_0805_2012Metric", "TDK", "C2012X7R1H225K125AB", "DigiKey", "445-173574-1-ND")
    s5.wire_pin_to_label(*c53_p["1"], "LCD_LED_A", "left")
    s5.wire_pin_to_power(*c53_p["2"], "GND", "right")

    # =========================================================================
    # SHEET 6: EC11 Rotary Encoder (MP shield + 1k debounce) & Unified 34P Milli-Grid J5
    # =========================================================================
    s6 = SheetBuilder("sheet_06_rotary_harness.kicad_sch", "EC11 Rotary Encoder & Unified 34P Molex Milli-Grid Harness (J5)", s6_uuid, "A2", pwr_base=600)
    s6.add_text(
        "SHEET 6: SIDE EC11 ROTARY ENCODER (MP SHIELD + 1k DEBOUNCE) & UNIFIED 34P MOLEX MILLI-GRID J5 (87832-3420)\n"
        "Pin-for-pin mate to HV board J209 (51110-3451 crimp housing). Pin 34 SHIELD_DRAIN left NC on UI (tied GND at HV end only).",
        25.4,
        17.78,
        size=1.778,
    )

    sym_ec11 = make_ic_symbol(
        "EspressoUI:EC11_ENCODER",
        "SW",
        "EC11E15244G1",
        left_pins=[("C", "COM_GND", "power_in"), ("S2", "SW_GND", "power_in"), ("MP", "SHIELD", "power_in")],
        right_pins=[("A", "ENC_A_RAW", "bidirectional"), ("B", "ENC_B_RAW", "bidirectional"), ("S1", "ENC_SW_RAW", "bidirectional")],
        box_w=25.4,
    )
    sw1_p = s6.add_symbol(sym_ec11, "SW1", "EC11 Rotary Encoder", 81.28, 96.52, "Rotary_Encoder:RotaryEncoder_Alps_EC11E-Switch_Vertical_H20mm", "Alps Alpine", "EC11E15244G1", "DigiKey", "P12336-ND")
    s6.wire_pins_to_shared_power([sw1_p["C"], sw1_p["S2"], sw1_p["MP"]], "GND", "left", stub=7.62)
    s6.wire_pin_to_label(*sw1_p["A"], "ENC_A_RAW", "right")
    s6.wire_pin_to_label(*sw1_p["B"], "ENC_B_RAW", "right")
    s6.wire_pin_to_label(*sw1_p["S1"], "ENC_SW_RAW", "right")

    for idx, (raw_sig, sig, r_pu, r_ser, cref) in enumerate([
        ("ENC_A_RAW", "ENC_A", "R50", "R53", "C60"),
        ("ENC_B_RAW", "ENC_B", "R51", "R54", "C61"),
        ("ENC_SW_RAW", "ENC_SW_N", "R52", "R55", "C62"),
    ]):
        ry = 142.24 + idx * 17.78
        rp = s6.add_symbol(sym_r, r_pu, "10.0k 1%", 55.88, ry, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
        s6.wire_pin_to_power(*rp["1"], "+3V3_MCU", "left")
        s6.wire_pin_to_label(*rp["2"], raw_sig, "right")
        rs = s6.add_symbol(sym_r, r_ser, "1.0k 1%", 101.6, ry, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-071KL", "DigiKey", "311-1.00KHRCT-ND")
        s6.wire_pin_to_label(*rs["1"], raw_sig, "left")
        s6.wire_pin_to_label(*rs["2"], sig, "right")
        cp = s6.add_symbol(sym_c, cref, "100nF 16V", 147.32, ry, "Capacitor_SMD:C_0603_1608Metric", "Murata", "GRM188R71C104KA01D", "DigiKey", "490-1532-1-ND")
        s6.wire_pin_to_label(*cp["1"], sig, "left")
        s6.wire_pin_to_power(*cp["2"], "GND", "right")

    # Unified 34P Molex Milli-Grid J5 (exact parity w/ HV J209!)
    j5_odd = [
        ("1", "+5V0_SELV_1", "power_in"),
        ("3", "GND_1", "power_in"),
        ("5", "+3V3_MCU", "passive"),
        ("7", "POEG_HV_FAULT_N", "bidirectional"),
        ("9", "GND_GUARD", "power_in"),
        ("11", "AC_ZEROCROSS_IRQ", "bidirectional"),
        ("13", "BOILER_SSR_CTRL", "bidirectional"),
        ("15", "SOLENOID_TRIAC_CTRL", "bidirectional"),
        ("17", "BLDC_PWM_OUT", "bidirectional"),
        ("19", "GND_AGND", "power_in"),
        ("21", "VREF_5V_DIV_ADC", "bidirectional"),
        ("23", "GND_SPI", "power_in"),
        ("25", "RTD_SPI_MISO", "bidirectional"),
        ("27", "RTD_SPI_CS_N", "bidirectional"),
        ("29", "SW_BREW_N", "bidirectional"),
        ("31", "SW_POWER_N", "bidirectional"),
        ("33", "SPARE_2", "passive"),
    ]
    j5_even = [
        ("2", "+5V0_SELV_2", "power_in"),
        ("4", "GND_2", "power_in"),
        ("6", "GND_3V3", "power_in"),
        ("8", "WDT_HEARTBEAT_OUT", "bidirectional"),
        ("10", "HV_EN_SENSE_IN", "bidirectional"),
        ("12", "SAFETY_RELAY_EN", "bidirectional"),
        ("14", "PUMP_TRIAC_CTRL", "bidirectional"),
        ("16", "GND_ACT", "power_in"),
        ("18", "BLDC_TACH_IN", "bidirectional"),
        ("20", "PRESSURE_ADC_IN", "bidirectional"),
        ("22", "BOARD_NTC_ADC", "bidirectional"),
        ("24", "RTD_SPI_SCK", "bidirectional"),
        ("26", "RTD_SPI_MOSI", "bidirectional"),
        ("28", "RTD_DRDY_N", "bidirectional"),
        ("30", "SW_STEAM_N", "bidirectional"),
        ("32", "SPARE_1", "passive"),
        ("34", "SHIELD_DRAIN", "passive"),
    ]
    sym_j5 = make_ic_symbol("EspressoUI:HV_HARNESS_34P", "J", "MOLEX_MILLIGRID_34P", j5_odd, j5_even, box_w=48.26)
    j5_p = s6.add_symbol(
        sym_j5,
        "J5",
        "87832-3420",
        294.64,
        119.38,
        "Connector_Molex_Milligrid:Molex_8783234xx_2x17_P2.0mm_Header_Vertical_Polarized",
        "Molex",
        "87832-3420",
        "DigiKey",
        "WM18499-ND",
    )
    # Odd pins (left)
    s6.wire_pin_to_power(*j5_p["1"], "+5V0_SELV", "left", stub=10.16)
    s6.add_junction(j5_p["1"][0] - 10.16, j5_p["1"][1])
    s6.add_wire(j5_p["1"][0] - 10.16, j5_p["1"][1], j5_p["1"][0] - 20.32, j5_p["1"][1])
    s6.add_power("PWR_FLAG", j5_p["1"][0] - 20.32, j5_p["1"][1])
    s6.wire_pin_to_power(*j5_p["5"], "+3V3_MCU", "left", stub=12.7)
    for gn in ("3", "9", "19", "23"):
        s6.wire_pin_to_power(*j5_p[gn], "GND", "left", stub=20.32)
    for num, sig, _ in j5_odd:
        if num in ("1", "3", "5", "9", "19", "23"):
            continue
        if num == "33":
            s6.add_no_connect(*j5_p[num])
        else:
            s6.wire_pin_to_label(*j5_p[num], sig, "left")
    # Even pins (right)
    s6.wire_pin_to_power(*j5_p["2"], "+5V0_SELV", "right", stub=10.16)
    for gn in ("4", "6", "16"):
        s6.wire_pin_to_power(*j5_p[gn], "GND", "right", stub=20.32)
    for num, sig, _ in j5_even:
        if num in ("2", "4", "6", "16"):
            continue
        if num in ("32", "34"):  # Pin 34 SHIELD_DRAIN left open on UI end (grounded at HV end only)
            s6.add_no_connect(*j5_p[num])
        else:
            s6.wire_pin_to_label(*j5_p[num], sig, "right")

    # Optional DNP Scale I2C Header J7 (NAU7802 on relocated P409/P410/P411) + 4.7k DNP pull-ups
    sym_j7 = make_ic_symbol(
        "EspressoUI:SCALE_I2C_5P",
        "J",
        "SCALE_NAU7802_DNP",
        left_pins=[("1", "3V3", "power_in"), ("2", "SCALE_I2C_SDA", "bidirectional"), ("3", "SCALE_I2C_SCL", "bidirectional"), ("4", "SCALE_DRDY", "bidirectional"), ("5", "GND", "power_in")],
        right_pins=[],
        box_w=27.94,
    )
    j7_p = s6.add_symbol(sym_j7, "J7", "SCALE_I2C_DNP", 294.64, 215.9, "Connector_JST:JST_SH_SM05B-SRSS-TB_1x05-1MP_P1.00mm_Horizontal", "JST Sales America", "SM05B-SRSS-TB", "DigiKey", "455-1805-1-ND", dnp=True)
    s6.wire_pin_to_power(*j7_p["1"], "+3V3_MCU", "left")
    s6.wire_pin_to_label(*j7_p["2"], "SCALE_I2C_SDA", "left")
    s6.wire_pin_to_label(*j7_p["3"], "SCALE_I2C_SCL", "left")
    s6.wire_pin_to_label(*j7_p["4"], "SCALE_DRDY", "left")
    s6.wire_pin_to_power(*j7_p["5"], "GND", "left")

    r56_p = s6.add_symbol(sym_r, "R56", "4.7k DNP", 243.84, 210.82, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-074K7L", "DigiKey", "311-4.70KHRCT-ND", dnp=True)
    s6.wire_pin_to_power(*r56_p["1"], "+3V3_MCU", "left")
    s6.wire_pin_to_label(*r56_p["2"], "SCALE_I2C_SDA", "right")
    r57_p = s6.add_symbol(sym_r, "R57", "4.7k DNP", 243.84, 223.52, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-074K7L", "DigiKey", "311-4.70KHRCT-ND", dnp=True)
    s6.wire_pin_to_power(*r57_p["1"], "+3V3_MCU", "left")
    s6.wire_pin_to_label(*r57_p["2"], "SCALE_I2C_SCL", "right")

    # Collect unique symbols and write local library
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

    for sh in (s1, s2, s3, s4, s5, s6):
        out_path = UI_DIR / sh.filename
        out_path.write_text(sh.render(root_uuid), encoding="utf-8")
        print(f"Wrote {out_path.name} ({len(sh.used_symbols)} unique symbols)")

    print(f"UI schematic v2.0 complete (U1: {len(dedicated)+len(unit1_ports)} + {len(bank_a)} + {len(bank_b)} = {len(dedicated)+len(unit1_ports)+len(bank_a)+len(bank_b)} pins across 3 units).")


if __name__ == "__main__":
    main()
