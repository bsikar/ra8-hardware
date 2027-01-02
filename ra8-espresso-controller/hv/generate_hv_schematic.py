#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026-2027 Brighton Sikarskie
"""Headless KiCad 10 schematic generator for the RA8D2 Espresso HV Mains & Sensor Board (Rev 2.0).

Fixes ALL Phase 1 HV mains safety, footprint, and cross-board harness blockers:
  - J200/J211: Phoenix 1711738 (MKDS-3-3-5.08, 24A); J202/J203: Phoenix 1711725 (MKDS-3-2-5.08, 24A)
  - F200: 15A 250VAC 3AB HRC (0326015.MXP) in Littelfuse 122 (01220088Z) 30A BeCu clips + F201 3.15A T (02183.15MXP)
    dedicated PSU fuse in Keystone 3517 clips
  - PS200: RECOM RAC15-05SK on real 52.5x27.4 mm footprint (pins 1=AC_N, 2=AC_L, 4=GND, 5=+5V0_SELV)
  - J210: Keystone 1287 .250" quick-fit PE spade tab on Keystone_1287_Spade_250 footprint
  - U200/U201/U202: Wide-lead 10.16 mm TV-option optocouplers (H11AA1TVM, MOC3052TVM, MOC3063TVM,
    >=10 mm creepage!); R202=33k (5.1x CTR margin @ 20% min CTR); R205/R208=220R; R203=470R 1W,
    R206=390R 1W pulse-proof PR01; Q201=BTA08-600SW (10 mA I_GT); RV200/201/202 load-side D14mm MOVs
  - J211 includes AC_HEATER_SAFE (K200 NO -> SSR Load L1), AC_HEATER_OUT (SSR Load T1), AC_NEUTRAL
  - SSR200 (Omron G3NA-220B-UTU DC5-24) marked on_board=no (off-board chassis mount on 6061-T6 Al plate)
  - Q202..Q205, Q207, Q208 upgraded to true 2.5V logic-level SI2302CDS-T1-GE3; D200 upgraded to SS14
  - U205 SN74LVC1G74DCUR hardware watchdog fault latch stops TPS3823 pulsing fail-ON loop!
  - Full 21-pin U204 MAX31865ATP+ (TQFN-20-1EP) with wired BIAS->REFIN+->R221(4.02k)->REFIN-/ISENSOR/FORCE+
  - Pressure divider 10k/15k 0.1% + BAV99 + 1k post-clamp; VREF divider 10k/10k (2.50V); TH200 NTC;
    3.3V switch ESD PESD3V3S1BA,115
  - Unified 34P Molex Milli-Grid J209 (87832-3420) matching UI J5 pin-for-pin (J212/J208 removed)
"""

from __future__ import annotations

import json
import math
import uuid
from dataclasses import dataclass, field
from pathlib import Path

HV_DIR = Path(__file__).resolve().parent
LOCAL_LIB_DIR = HV_DIR / "local_lib"

NS = uuid.UUID("92d4e8a7-631f-4d22-8f05-2089e597e550")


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
    angle: int
    length: float = 2.54
    etype: str = "passive"


@dataclass
class SymbolDef:
    lib_id: str
    ref_prefix: str
    value: str
    pins: list[PinDef]
    box_w: float
    box_h: float
    is_power: bool = False
    extra_graphics: list[str] = field(default_factory=list)


def make_ic(
    lib_id: str,
    ref_prefix: str,
    value: str,
    left_pins: list[tuple[str, str, str]],
    right_pins: list[tuple[str, str, str]],
    box_w: float = 27.94,
    pitch: float = 2.54,
    barrier: bool = False,
) -> SymbolDef:
    n_rows = max(len(left_pins), len(right_pins), 2)
    hh = math.ceil((n_rows + 2) / 2.0) * 2.54
    box_h = hh * 2.0
    hw = round((box_w / 2.0) / 2.54) * 2.54
    box_w = hw * 2.0
    pins: list[PinDef] = []
    for i, (num, nm, et) in enumerate(left_pins):
        pins.append(PinDef(num=num, name=nm, x=-(hw + 2.54), y=hh - (i + 1) * pitch, angle=0, etype=et))
    for i, (num, nm, et) in enumerate(right_pins):
        pins.append(PinDef(num=num, name=nm, x=(hw + 2.54), y=hh - (i + 1) * pitch, angle=180, etype=et))
    extras = []
    if barrier:
        extras.append(f"(polyline (pts (xy 0 {fmt_mm(hh)}) (xy 0 {fmt_mm(-hh)})) (stroke (width 0.254) (type dash)) (fill (type none)))")
    return SymbolDef(lib_id=lib_id, ref_prefix=ref_prefix, value=value, pins=pins, box_w=box_w, box_h=box_h, extra_graphics=extras)


def make_2pin(lib_id: str, ref_prefix: str, value: str, p1: str = "1", p2: str = "2") -> SymbolDef:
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


def make_power(rail: str) -> SymbolDef:
    is_flag = rail == "PWR_FLAG"
    return SymbolDef(
        lib_id=f"Espresso_HV:{rail}",
        ref_prefix="#FLG" if is_flag else "#PWR",
        value=rail,
        box_w=2.54,
        box_h=2.54,
        is_power=True,
        pins=[PinDef(num="1", name=rail, x=0.0, y=0.0, angle=(270 if rail == "GND" else 90), length=0.0, etype=("power_out" if is_flag else "power_in"))],
    )


def render_symbol(sym: SymbolDef, embed_name: str | None = None) -> str:
    name = embed_name or sym.lib_id
    short = name.split(":", 1)[-1]
    hw, hh = sym.box_w / 2.0, sym.box_h / 2.0
    out = [f'\t\t(symbol "{name}"']
    if sym.is_power:
        out += ["\t\t\t(power)", "\t\t\t(pin_numbers (hide yes))", "\t\t\t(pin_names (offset 0) (hide yes))"]
    else:
        out.append("\t\t\t(pin_names (offset 1.016))")
    out += [
        "\t\t\t(exclude_from_sim no)",
        f'\t\t\t(in_bom {"no" if sym.is_power else "yes"})',
        f'\t\t\t(on_board {"no" if sym.is_power else "yes"})',
        f'\t\t\t(property "Reference" "{sym.ref_prefix}" (at 0 {fmt_mm(hh + 2.54)} 0){" (hide yes)" if sym.is_power else ""} (effects (font (size 1.27 1.27))))',
        f'\t\t\t(property "Value" "{sym.value}" (at 0 {fmt_mm((3.556 if sym.value != "GND" else -3.81) if sym.is_power else -(hh + 2.54))} 0) (effects (font (size 1.016 1.016))))',
        '\t\t\t(property "Footprint" "" (at 0 0 0) (hide yes) (effects (font (size 1.27 1.27))))',
        '\t\t\t(property "Datasheet" "" (at 0 0 0) (hide yes) (effects (font (size 1.27 1.27))))',
        f'\t\t\t(symbol "{short}_0_1"',
    ]
    if sym.is_power:
        if sym.value == "GND":
            out.append("\t\t\t\t(polyline (pts (xy 0 0) (xy 0 -1.27) (xy 1.27 -1.27) (xy 0 -2.54) (xy -1.27 -1.27) (xy 0 -1.27)) (stroke (width 0.254) (type default)) (fill (type none)))")
        elif sym.value == "PWR_FLAG":
            out.append("\t\t\t\t(polyline (pts (xy 0 0) (xy 0 1.27) (xy -1.016 2.286) (xy 0 3.302) (xy 1.016 2.286) (xy 0 1.27)) (stroke (width 0.254) (type default)) (fill (type none)))")
        else:
            out.append("\t\t\t\t(polyline (pts (xy -0.762 1.27) (xy 0 2.54) (xy 0.762 1.27)) (stroke (width 0.254) (type default)) (fill (type none)))")
            out.append("\t\t\t\t(polyline (pts (xy 0 0) (xy 0 2.54)) (stroke (width 0.254) (type default)) (fill (type none)))")
    else:
        out.append(f"\t\t\t\t(rectangle (start {fmt_mm(-hw)} {fmt_mm(hh)}) (end {fmt_mm(hw)} {fmt_mm(-hh)}) (stroke (width 0.254) (type default)) (fill (type background)))")
    for g in sym.extra_graphics:
        out.append(f"\t\t\t\t{g}")
    out.append("\t\t\t)")
    out.append(f'\t\t\t(symbol "{short}_1_1"')
    for p in sym.pins:
        out.append(
            f'\t\t\t\t(pin {p.etype} line (at {fmt_mm(p.x)} {fmt_mm(p.y)} {p.angle}) (length {fmt_mm(p.length)})'
            f' (name "{p.name}" (effects (font (size 1.016 1.016))))'
            f' (number "{p.num}" (effects (font (size 1.016 1.016)))))'
        )
    out += ["\t\t\t)", "\t\t)"]
    return "\n".join(out)


class Sheet:
    def __init__(self, filename: str, title: str, suuid: str, paper: str = "A2", pwr_base: int = 100) -> None:
        self.filename = filename
        self.title = title
        self.suuid = suuid
        self.paper = paper
        self.syms: dict[str, SymbolDef] = {}
        self.els: list[str] = []
        self._seq = 0
        self._pidx = pwr_base
        self._fidx = pwr_base

    def _id(self, tag: str) -> str:
        self._seq += 1
        return uid(f"{self.filename}:{tag}:{self._seq}")

    def text(self, txt: str, x: float, y: float, sz: float = 1.778) -> None:
        esc = txt.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        self.els.append(f'\t(text "{esc}" (at {fmt_mm(x)} {fmt_mm(y)} 0) (effects (font (size {fmt_mm(sz)} {fmt_mm(sz)})) (justify left)) (uuid "{self._id("t")}"))')

    def wire(self, x1: float, y1: float, x2: float, y2: float) -> None:
        if abs(x1 - x2) < 1e-6 and abs(y1 - y2) < 1e-6:
            return
        self.els.append(f'\t(wire (pts (xy {fmt_mm(x1)} {fmt_mm(y1)}) (xy {fmt_mm(x2)} {fmt_mm(y2)})) (stroke (width 0) (type default)) (uuid "{self._id("w")}"))')

    def jnc(self, x: float, y: float) -> None:
        self.els.append(f'\t(junction (at {fmt_mm(x)} {fmt_mm(y)}) (diameter 0) (color 0 0 0 0) (uuid "{self._id("j")}"))')

    def nc(self, x: float, y: float) -> None:
        self.els.append(f'\t(no_connect (at {fmt_mm(x)} {fmt_mm(y)}) (uuid "{self._id("nc")}"))')

    def glbl(self, name: str, x: float, y: float, ang: int = 0) -> None:
        just = "right" if ang == 180 else "left"
        self.els.append(
            f'\t(global_label "{name}" (shape bidirectional) (at {fmt_mm(x)} {fmt_mm(y)} {ang})'
            f' (effects (font (size 1.016 1.016)) (justify {just})) (uuid "{self._id("gl")}")'
            f'\t\t(property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at 0 0 0) (hide yes) (effects (font (size 1.016 1.016))))\t)'
        )

    def add(
        self, sym: SymbolDef, ref: str, val: str, x: float, y: float, fp: str,
        mfr: str = "", mpn: str = "", dist: str = "DigiKey", dpn: str = "",
        on_board: bool = True, dnp: bool = False,
    ) -> dict[str, tuple[float, float]]:
        self.syms[sym.lib_id] = sym
        hh = sym.box_h / 2.0
        lines = [
            f'\t(symbol (lib_id "{sym.lib_id}") (at {fmt_mm(x)} {fmt_mm(y)} 0) (unit 1)',
            "\t\t(exclude_from_sim no)",
            f'\t\t(in_bom {"no" if sym.is_power else "yes"})',
            f'\t\t(on_board {"no" if (sym.is_power or not on_board) else "yes"})',
            f'\t\t(dnp {"yes" if dnp else "no"})',
            f'\t\t(uuid "{self._id(ref)}")',
            f'\t\t(property "Reference" "{ref}" (at {fmt_mm(x)} {fmt_mm(y - hh - 2.54)} 0){" (hide yes)" if sym.is_power else ""} (effects (font (size 1.27 1.27))))',
            f'\t\t(property "Value" "{val}" (at {fmt_mm(x)} {fmt_mm((y - 3.556 if val != "GND" else y + 3.81) if sym.is_power else (y + hh + 2.54))} 0) (effects (font (size 1.016 1.016))))',
            f'\t\t(property "Footprint" "{fp}" (at {fmt_mm(x)} {fmt_mm(y + hh + 5.08)} 0) (hide yes) (effects (font (size 1.27 1.27))))',
            f'\t\t(property "Datasheet" "" (at {fmt_mm(x)} {fmt_mm(y)} 0) (hide yes) (effects (font (size 1.27 1.27))))',
        ]
        if not sym.is_power:
            lines.append(f'\t\t(property "Manufacturer_Name" "{mfr}" (at {fmt_mm(x)} {fmt_mm(y)} 0) (hide yes) (effects (font (size 1.27 1.27))))')
            lines.append(f'\t\t(property "Manufacturer_Part_Number" "{mpn}" (at {fmt_mm(x)} {fmt_mm(y)} 0) (hide yes) (effects (font (size 1.27 1.27))))')
            if dist:
                lines.append(f'\t\t(property "Distributor" "{dist}" (at {fmt_mm(x)} {fmt_mm(y)} 0) (hide yes) (effects (font (size 1.27 1.27))))')
            if dpn:
                lines.append(f'\t\t(property "Distributor_PN" "{dpn}" (at {fmt_mm(x)} {fmt_mm(y)} 0) (hide yes) (effects (font (size 1.27 1.27))))')
        for p in sym.pins:
            lines.append(f'\t\t(pin "{p.num}" (uuid "{self._id(ref + ":" + p.num)}"))')
        lines += [
            "\t\t(instances",
            '\t\t\t(project "espresso_hv"',
            f'\t\t\t\t(path "/{self.suuid}" (reference "{ref}") (unit 1))',
            "\t\t\t)",
            "\t\t)",
            "\t)",
        ]
        self.els.append("\n".join(lines))
        return {p.num: (round(x + p.x, 4), round(y - p.y, 4)) for p in sym.pins}

    def pwr(self, rail: str, x: float, y: float) -> None:
        sym = make_power(rail)
        if rail == "PWR_FLAG":
            self._fidx += 1
            ref = f"#FLG{self._fidx:03d}"
        else:
            self._pidx += 1
            ref = f"#PWR{self._pidx:03d}"
        self.add(sym, ref, rail, x, y, "")

    def lbl(self, px: float, py: float, name: str, side: str, stub: float = 7.62) -> None:
        dx = -stub if side == "left" else stub
        self.wire(px, py, px + dx, py)
        self.glbl(name, px + dx, py, 180 if side == "left" else 0)

    def wpwr(self, px: float, py: float, rail: str, side: str, stub: float = 7.62, flag: bool = False) -> None:
        dx = -stub if side == "left" else stub
        ex = px + dx
        self.wire(px, py, ex, py)
        self.pwr(rail, ex, py)
        if flag:
            self.jnc(ex, py)
            fx = ex + (-7.62 if side == "left" else 7.62)
            self.wire(ex, py, fx, py)
            self.pwr("PWR_FLAG", fx, py)

    def sheet_box(self, name: str, fn: str, cuuid: str, x: float, y: float, w: float, h: float) -> None:
        self.els.append(
            f"\t(sheet (at {fmt_mm(x)} {fmt_mm(y)}) (size {fmt_mm(w)} {fmt_mm(h)})"
            " (stroke (width 0.254) (type solid)) (fill (color 245 248 252 1.0))"
            f' (uuid "{cuuid}")'
            f'\t\t(property "Sheetname" "{name}" (at {fmt_mm(x)} {fmt_mm(y - 1.5)} 0) (effects (font (size 1.3 1.3) (bold yes)) (justify left)))'
            f'\t\t(property "Sheetfile" "{fn}" (at {fmt_mm(x)} {fmt_mm(y + h + 1.5)} 0) (effects (font (size 1.2 1.2)) (justify left)))'
            "\t)"
        )

    def render(self, root_uuid: str) -> str:
        path = f"/{root_uuid}" if self.suuid == root_uuid else f"/{root_uuid}/{self.suuid}"
        body = "\n".join(self.els).replace(f'(path "/{self.suuid}"', f'(path "{path}"')
        libs = "\n".join(render_symbol(s) for s in self.syms.values())
        return (
            "(kicad_sch\n"
            "\t(version 20250114)\n"
            '\t(generator "eeschema")\n'
            '\t(generator_version "10.0")\n'
            f'\t(uuid "{self.suuid}")\n'
            f'\t(paper "{self.paper}")\n'
            "\t(title_block\n"
            f'\t\t(title "{self.title}")\n'
            '\t\t(date "2027-01-01")\n'
            '\t\t(rev "2.0")\n'
            '\t\t(company "ra8-hardware — RA8FW-2089")\n'
            '\t\t(comment 1 "Gaggia Classic E24 120VAC/60Hz/1350W | 130x68 mm 2-layer 2oz Cu in Hammond 1591DBK (UL 94 V-0)")\n'
            '\t\t(comment 2 "IEC 60335-2-15 PD3: >=8.0mm creepage (W10.16mm TV optos), >=2.0mm slot | purchasing_authorized: false")\n'
            "\t)\n"
            "\t(lib_symbols\n"
            f"{libs}\n"
            "\t)\n"
            f"{body}\n"
            "\t(sheet_instances\n"
            f'\t\t(path "{path}" (page "1"))\n'
            "\t)\n"
            ")\n"
        )


def main() -> None:
    LOCAL_LIB_DIR.mkdir(parents=True, exist_ok=True)
    # Remove obsolete wrong/dummy footprints
    for old_fp in ("Mornsun_LD15-23B05R2.kicad_mod", "Omron_G3NA_Chassis_Mount.kicad_mod"):
        p = LOCAL_LIB_DIR / "Espresso_HV.pretty" / old_fp
        if p.exists():
            p.unlink()

    sym_r = make_2pin("Espresso_HV:R", "R", "R")
    sym_c = make_2pin("Espresso_HV:C", "C", "C")
    sym_d = SymbolDef(
        lib_id="Espresso_HV:D",
        ref_prefix="D",
        value="D",
        box_w=5.08,
        box_h=2.54,
        pins=[
            PinDef(num="2", name="A", x=-5.08, y=0.0, angle=0, length=2.54, etype="passive"),
            PinDef(num="1", name="K", x=5.08, y=0.0, angle=180, length=2.54, etype="passive"),
        ],
    )
    sym_fuse = make_2pin("Espresso_HV:Fuse", "F", "Fuse")
    sym_mov = make_2pin("Espresso_HV:Varistor", "RV", "V150LA20AP")
    sym_ntc = make_2pin("Espresso_HV:NTC", "TH", "10k NTC")
    sym_nmos = make_ic("Espresso_HV:Q_NMOS", "Q", "SI2302CDS", [("1", "G", "input")], [("3", "D", "passive"), ("2", "S", "passive")], box_w=12.7)
    sym_pmos = make_ic("Espresso_HV:Q_PMOS", "Q", "SI2305CDS", [("1", "G", "input")], [("2", "S", "passive"), ("3", "D", "passive")], box_w=12.7)
    sym_triac = make_ic("Espresso_HV:TRIAC", "Q", "TRIAC", [("3", "G", "input")], [("2", "MT2", "passive"), ("1", "MT1", "passive")], box_w=15.24)
    sym_bav99 = make_ic("Espresso_HV:BAV99", "D", "BAV99", [("1", "A1", "passive"), ("2", "K2", "passive")], [("3", "COM", "passive")], box_w=15.24)
    sym_term2 = make_ic("Espresso_HV:Term_01x02", "J", "Term2", [("1", "P1", "passive"), ("2", "P2", "passive")], [], box_w=12.7)
    sym_term3 = make_ic("Espresso_HV:Term_01x03", "J", "Term3", [], [("1", "P1", "passive"), ("2", "P2", "passive"), ("3", "P3", "passive")], box_w=15.24)
    sym_term4 = make_ic("Espresso_HV:Term_01x04", "J", "Term4", [], [("1", "P1", "passive"), ("2", "P2", "passive"), ("3", "P3", "passive"), ("4", "P4", "passive")], box_w=15.24)

    root_uuid = "290cc75e-bc3c-5c39-9665-179c7fa5f8b1"
    s1_uuid = "3361833b-6cae-5e57-af7b-f0f6a2f23c10"
    s2_uuid = "7f37cbf2-cd03-5486-9d8a-9928208522b9"
    s3_uuid = "abb6f050-d51a-5ee0-b1ea-6ddc7a966af0"
    s4_uuid = "ba71652e-ae16-5817-80fc-683ce8a0ffe6"
    s5_uuid = "cea3d52b-c166-5105-a8e9-f8a933859039"

    # Root index
    s0 = Sheet("espresso_hv.kicad_sch", "RA8 Espresso HV Mains Board — Index (Rev 2.0)", root_uuid, "A3", pwr_base=100)
    s0.text(
        "RA8 ESPRESSO HV MAINS & SENSOR BOARD — REV 2.0 (RA8FW-2089)\n"
        "Gaggia Classic E24 120VAC / 60Hz / 1350W | 130 x 68 mm 2-layer 2oz Cu in Hammond 1591DBK (UL 94 V-0)\n"
        "IEC 60335-2-15 PD3: W10.16mm TV-option optos (>=10mm creepage), >=2.0mm milled slot, 30A BeCu 3AB fuse clip (01220088Z)\n"
        "Unified 34P Molex Milli-Grid J209 (87832-3420) matches UI J5 pin-for-pin | purchasing_authorized: false",
        25.4, 22.86, 1.9,
    )
    s0.sheet_box("01. Mains Inlet, 15A/3.15A Fuses, MOV & RAC15-05SK PSU", "hv_01_mains_psu.kicad_sch", s1_uuid, 25.4, 53.34, 106.68, 35.56)
    s0.sheet_box("02. H11AA1TVM 120V/60Hz Zero-Cross Detector", "hv_02_zerocross.kicad_sch", s2_uuid, 147.32, 53.34, 106.68, 35.56)
    s0.sheet_box("03. Safety Relay, Omron SSR & Load Triacs", "hv_03_ac_switching.kicad_sch", s3_uuid, 269.24, 53.34, 106.68, 35.56)
    s0.sheet_box("04. TPS3823 Watchdog + SN74LVC1G74 Latch & BLDC", "hv_04_safety_interlock.kicad_sch", s4_uuid, 25.4, 104.14, 106.68, 35.56)
    s0.sheet_box("05. MAX31865 (21P), Pressure, NTC & 34P Harness", "hv_05_selv_sensors_harness.kicad_sch", s5_uuid, 147.32, 104.14, 106.68, 35.56)

    # =========================================================================
    # SHEET 1: Mains Inlet, Dual Fuses (15A 3AB + 3.15A PSU), MOV, RAC15-05SK, PE Tab
    # =========================================================================
    s1 = Sheet("hv_01_mains_psu.kicad_sch", "01. Mains Inlet, 15A/3.15A Fuses, MOV & RAC15-05SK PSU", s1_uuid, "A3", pwr_base=110)
    s1.text("SHEET 1: 120VAC INLET (MKDS-3 24A) | F200 15A 3AB (30A BeCu 01220088Z CLIP) + F201 3.15A T PSU FUSE | RECOM RAC15-05SK (4 kVAC)\nVERIFY RAC15-05SK PINOUT (1=AC_N, 2=AC_L, 4=GND, 5=+5V) ON PHYSICAL SAMPLE BEFORE FAB.", 25.4, 20.32, 1.5)

    j200 = s1.add(sym_term3, "J200", "AC_INLET_120V", 50.8, 86.36, "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-3-3-5.08_1x03_P5.08mm_Horizontal", "Phoenix Contact", "1711738", "DigiKey", "277-1248-ND")
    s1.lbl(*j200["1"], "AC_LINE_RAW", "right")
    s1.lbl(*j200["2"], "AC_NEUTRAL", "right")
    s1.lbl(*j200["3"], "PE_EARTH", "right")

    f200 = s1.add(sym_fuse, "F200", "15A 250VAC 3AB HRC", 121.92, 68.58, "Fuse:Fuseholder_Clip-6.3x32mm_Littelfuse_122_Inline_P34.21x7.62mm_D2.54mm_Horizontal", "Littelfuse", "0326015.MXP", "DigiKey", "F1964-ND")
    s1.lbl(*f200["1"], "AC_LINE_RAW", "left")
    s1.lbl(*f200["2"], "AC_LINE_FUSED", "right")

    f201 = s1.add(sym_fuse, "F201", "3.15A T 250VAC PSU", 121.92, 101.6, "Fuse:Fuseholder_Clip-5x20mm_Keystone_3517_Inline_P23.11x6.76mm_D1.70mm_Horizontal", "Littelfuse", "02183.15MXP", "DigiKey", "F2418-ND")
    s1.lbl(*f201["1"], "AC_LINE_FUSED", "left")
    s1.lbl(*f201["2"], "AC_LINE_PSU", "right")

    rv200 = s1.add(sym_mov, "RV200", "V150LA20AP D14", 182.88, 68.58, "Espresso_HV:RV_Disc_D14mm_W4.5mm_P7.5mm", "Littelfuse", "V150LA20AP", "DigiKey", "F3058-ND")
    s1.lbl(*rv200["1"], "AC_LINE_FUSED", "left")
    s1.lbl(*rv200["2"], "AC_NEUTRAL", "right")

    sym_psu = make_ic("Espresso_HV:RAC15_05SK", "PS", "RAC15-05SK", [("1", "AC_N", "passive"), ("2", "AC_L", "passive")], [("5", "+5V_OUT", "power_out"), ("4", "GND_OUT", "passive")], box_w=30.48, barrier=True)
    ps200 = s1.add(sym_psu, "PS200", "RAC15-05SK 5V 3A", 205.74, 104.14, "Espresso_HV:RECOM_RAC15-05SK", "RECOM Power", "RAC15-05SK", "DigiKey", "945-RAC15-05SK-ND")
    s1.lbl(*ps200["1"], "AC_NEUTRAL", "left")
    s1.lbl(*ps200["2"], "AC_LINE_PSU", "left")
    s1.wpwr(*ps200["5"], "+5V0_SELV", "right", flag=False)
    s1.wpwr(*ps200["4"], "GND", "right", flag=True)

    c200 = s1.add(sym_c, "C200", "100uF 16V", 279.4, 96.52, "Capacitor_SMD:CP_Elec_6.3x5.4", "Nichicon", "UWT1C101MCL1GB", "DigiKey", "493-2169-1-ND")
    s1.wpwr(*c200["1"], "+5V0_SELV", "left")
    s1.wpwr(*c200["2"], "GND", "right")
    c201 = s1.add(sym_c, "C201", "100nF 25V", 279.4, 114.3, "Capacitor_SMD:C_0603_1608Metric", "Murata Electronics", "GCM188R71E104KA57D", "DigiKey", "490-7646-1-ND")
    s1.wpwr(*c201["1"], "+5V0_SELV", "left")
    s1.wpwr(*c201["2"], "GND", "right")

    j210 = s1.add(sym_term2, "J210", "PE_SPADE_250", 60.96, 139.7, "Espresso_HV:Keystone_1287_Spade_250", "Keystone Electronics", "1287", "DigiKey", "36-1287-ND")
    s1.lbl(*j210["1"], "PE_EARTH", "left")
    s1.lbl(*j210["2"], "PE_EARTH", "left")

    # =========================================================================
    # SHEET 2: H11AA1TVM Wide-Lead Zero-Cross Detector (R202 = 33k for 5.1x CTR!)
    # =========================================================================
    s2 = Sheet("hv_02_zerocross.kicad_sch", "02. H11AA1TVM 120V/60Hz Zero-Cross Detector", s2_uuid, "A3", pwr_base=210)
    s2.text("SHEET 2: H11AA1TVM WIDE-LEAD DIP-6 W10.16mm (>=10mm CREEPAGE) + 2x 33k 1W FLAMEPROOF + R202=33k (5.1x CTR MARGIN @ 20% MIN CTR)", 25.4, 20.32, 1.5)

    r200 = s2.add(sym_r, "R200", "33k 1W PR01", 86.36, 93.98, "Resistor_THT:R_Axial_DIN0411_L9.9mm_D3.6mm_P15.24mm_Horizontal", "Vishay Beyschlag", "PR01000103302JR500", "DigiKey", "PPC33KW-1CT-ND")
    s2.lbl(*r200["1"], "AC_LINE_FUSED", "left")
    s2.lbl(*r200["2"], "ZC_LED_A", "right")
    r201 = s2.add(sym_r, "R201", "33k 1W PR01", 86.36, 111.76, "Resistor_THT:R_Axial_DIN0411_L9.9mm_D3.6mm_P15.24mm_Horizontal", "Vishay Beyschlag", "PR01000103302JR500", "DigiKey", "PPC33KW-1CT-ND")
    s2.lbl(*r201["1"], "AC_NEUTRAL", "left")
    s2.lbl(*r201["2"], "ZC_LED_B", "right")

    sym_h11 = make_ic("Espresso_HV:H11AA1TVM", "U", "H11AA1TVM", [("1", "AC_A", "passive"), ("2", "AC_B", "passive")], [("5", "COL", "passive"), ("4", "EMIT", "passive")], box_w=27.94, barrier=True)
    u200 = s2.add(sym_h11, "U200", "H11AA1TVM", 167.64, 101.6, "Package_DIP:DIP-6_W10.16mm", "onsemi", "H11AA1TVM", "DigiKey", "H11AA1TVM-ND")
    s2.lbl(*u200["1"], "ZC_LED_A", "left")
    s2.lbl(*u200["2"], "ZC_LED_B", "left")
    s2.lbl(*u200["5"], "AC_ZEROCROSS_IRQ", "right")
    s2.wpwr(*u200["4"], "GND", "right")

    r202 = s2.add(sym_r, "R202", "33.0k 1%", 243.84, 93.98, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0733KL", "DigiKey", "311-33.0KHRCT-ND")
    s2.wpwr(*r202["1"], "+3V3_MCU", "left")
    s2.lbl(*r202["2"], "AC_ZEROCROSS_IRQ", "right")
    c202 = s2.add(sym_c, "C202", "1nF 50V C0G", 243.84, 111.76, "Capacitor_SMD:C_0603_1608Metric", "Murata Electronics", "GRM1885C1H102JA01D", "DigiKey", "490-1414-1-ND")
    s2.lbl(*c202["1"], "AC_ZEROCROSS_IRQ", "left")
    s2.wpwr(*c202["2"], "GND", "right")

    # =========================================================================
    # SHEET 3: Safety Relay, Off-Board SSR + AC_HEATER_SAFE Terminal, Wide-Lead Triacs
    # =========================================================================
    s3 = Sheet("hv_03_ac_switching.kicad_sch", "03. Safety Relay, Omron SSR & Load Triacs", s3_uuid, "A2", pwr_base=310)
    s3.text("SHEET 3: SI2302CDS DRIVERS | SS14 FLYBACK | J211 3-POS WITH AC_HEATER_SAFE | MOC3052TVM/3063TVM (W10.16mm) | PR01 PULSE-PROOF GATE R | BTA08-600SW (10mA I_GT) | LOAD-SIDE D14mm MOVs", 25.4, 17.78, 1.45)

    # 3A: Safety Relay K200
    s3.text("3A. 16A SERIES HEATER SAFETY RELAY (OPEN IN STANDBY)", 25.4, 30.48, 1.35)
    q202 = s3.add(sym_nmos, "Q202", "SI2302CDS", 76.2, 55.88, "Package_TO_SOT_SMD:SOT-23", "Vishay Siliconix", "SI2302CDS-T1-GE3", "DigiKey", "SI2302CDS-T1-GE3CT-ND")
    s3.lbl(*q202["1"], "SAFETY_RELAY_EN", "left")
    s3.lbl(*q202["3"], "RLY_COIL_LO", "right")
    s3.wpwr(*q202["2"], "GND", "right")
    r212 = s3.add(sym_r, "R212", "10k PD", 76.2, 71.12, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
    s3.lbl(*r212["1"], "SAFETY_RELAY_EN", "left")
    s3.wpwr(*r212["2"], "GND", "right")
    d200 = s3.add(sym_d, "D200", "SS14 40V 1A", 127.0, 55.88, "Diode_SMD:D_SMA", "onsemi", "SS14", "DigiKey", "SS14FSCT-ND")
    s3.lbl(*d200["2"], "RLY_COIL_LO", "left")
    s3.wpwr(*d200["1"], "+5V0_HV_EN", "right")
    sym_rly = make_ic("Espresso_HV:G2RL_1A_E", "K", "G2RL-1A-E DC5", [("A1", "COIL+", "passive"), ("A2", "COIL-", "passive")], [("13", "COM_HV", "passive"), ("14", "NO_HV", "passive")], box_w=27.94, barrier=True)
    k200 = s3.add(sym_rly, "K200", "G2RL-1A-E DC5", 187.96, 55.88, "Relay_THT:Relay_SPST_Omron_G2RL-1A-E", "Omron Electronics", "G2RL-1A-E DC5", "DigiKey", "Z2681-ND")
    s3.wpwr(*k200["A1"], "+5V0_HV_EN", "left")
    s3.lbl(*k200["A2"], "RLY_COIL_LO", "left")
    s3.lbl(*k200["13"], "AC_LINE_FUSED", "right")
    s3.lbl(*k200["14"], "AC_HEATER_SAFE", "right")

    # 3B: Off-board Omron G3NA-220B SSR + J201 ctrl + J211 3-pos (includes AC_HEATER_SAFE!)
    s3.text("3B. BOILER SSR DRIVE (OFF-BOARD OMRON G3NA-220B ON 6061-T6 Al SPREADER)", 269.24, 30.48, 1.35)
    q203 = s3.add(sym_nmos, "Q203", "SI2302CDS", 294.64, 55.88, "Package_TO_SOT_SMD:SOT-23", "Vishay Siliconix", "SI2302CDS-T1-GE3", "DigiKey", "SI2302CDS-T1-GE3CT-ND")
    s3.lbl(*q203["1"], "BOILER_SSR_CTRL", "left")
    s3.lbl(*q203["3"], "SSR_CTRL_LO", "right")
    s3.wpwr(*q203["2"], "GND", "right")
    r213 = s3.add(sym_r, "R213", "10k PD", 294.64, 71.12, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
    s3.lbl(*r213["1"], "BOILER_SSR_CTRL", "left")
    s3.wpwr(*r213["2"], "GND", "right")
    r214 = s3.add(sym_r, "R214", "22R 1%", 345.44, 55.88, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0722RL", "DigiKey", "311-22.0HRCT-ND")
    s3.wpwr(*r214["1"], "+5V0_HV_EN", "left")
    s3.lbl(*r214["2"], "SSR_CTRL_HI", "right")
    j201 = s3.add(sym_term2, "J201", "SSR_CTRL_TERM", 398.78, 55.88, "TerminalBlock_Phoenix:TerminalBlock_Phoenix_PT-1,5-2-5.0-H_1x02_P5.00mm_Horizontal", "Phoenix Contact", "1935161", "DigiKey", "277-1667-ND")
    s3.lbl(*j201["1"], "SSR_CTRL_HI", "left")
    s3.lbl(*j201["2"], "SSR_CTRL_LO", "left")
    sym_ssr = make_ic("Espresso_HV:OMRON_G3NA", "SSR", "G3NA-220B-UTU", [("3", "CTRL+", "passive"), ("4", "CTRL-", "passive")], [("1", "LOAD_L1", "passive"), ("2", "LOAD_T1", "passive")], box_w=27.94, barrier=True)
    ssr = s3.add(sym_ssr, "SSR200", "G3NA-220B-UTU", 462.28, 55.88, "Espresso_HV:Omron_G3NA_OffBoard_Chassis", "Omron Automation and Safety", "G3NA-220B-UTU DC5-24", "DigiKey", "Z964-ND", on_board=False)
    s3.lbl(*ssr["3"], "SSR_CTRL_HI", "left")
    s3.lbl(*ssr["4"], "SSR_CTRL_LO", "left")
    s3.lbl(*ssr["1"], "AC_HEATER_SAFE", "right")
    s3.lbl(*ssr["2"], "AC_HEATER_OUT", "right")
    j211 = s3.add(sym_term3, "J211", "BOILER_SSR_TERM", 452.12, 83.82, "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-3-3-5.08_1x03_P5.08mm_Horizontal", "Phoenix Contact", "1711738", "DigiKey", "277-1248-ND")
    s3.lbl(*j211["1"], "AC_HEATER_SAFE", "right")
    s3.lbl(*j211["2"], "AC_HEATER_OUT", "right")
    s3.lbl(*j211["3"], "AC_NEUTRAL", "right")

    # 3C: ULKA EX5 Pump (MOC3052TVM W10.16mm + 470R 1W PR01 + BTA16-600BW + Load MOV RV201)
    s3.text("3C. ULKA EX5 41W PUMP TRIAC (BTA16-600BW + MOC3052TVM W10.16mm + 470R 1W PR01 + LOAD-SIDE V150LA20AP)", 25.4, 104.14, 1.35)
    q204 = s3.add(sym_nmos, "Q204", "SI2302CDS", 76.2, 129.54, "Package_TO_SOT_SMD:SOT-23", "Vishay Siliconix", "SI2302CDS-T1-GE3", "DigiKey", "SI2302CDS-T1-GE3CT-ND")
    s3.lbl(*q204["1"], "PUMP_TRIAC_CTRL", "left")
    s3.lbl(*q204["3"], "PUMP_LED_K", "right")
    s3.wpwr(*q204["2"], "GND", "right")
    r215 = s3.add(sym_r, "R215", "10k PD", 76.2, 144.78, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
    s3.lbl(*r215["1"], "PUMP_TRIAC_CTRL", "left")
    s3.wpwr(*r215["2"], "GND", "right")
    r205 = s3.add(sym_r, "R205", "220R 1%", 127.0, 121.92, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-07220RL", "DigiKey", "311-220HRCT-ND")
    s3.wpwr(*r205["1"], "+5V0_HV_EN", "left")
    s3.lbl(*r205["2"], "PUMP_LED_A", "right")
    sym_moc52 = make_ic("Espresso_HV:MOC3052TVM", "U", "MOC3052TVM", [("1", "LED_A", "passive"), ("2", "LED_K", "passive")], [("6", "MT2", "passive"), ("4", "MT1", "passive")], box_w=27.94, barrier=True)
    u201 = s3.add(sym_moc52, "U201", "MOC3052TVM 600V", 182.88, 129.54, "Package_DIP:DIP-6_W10.16mm", "onsemi", "MOC3052TVM", "DigiKey", "MOC3052TVM-ND")
    s3.lbl(*u201["1"], "PUMP_LED_A", "left")
    s3.lbl(*u201["2"], "PUMP_LED_K", "left")
    s3.lbl(*u201["6"], "TRIAC_PUMP_OPTO", "right")
    s3.lbl(*u201["4"], "TRIAC_PUMP_G", "right")
    r203 = s3.add(sym_r, "R203", "470R 1W PR01", 243.84, 129.54, "Resistor_THT:R_Axial_DIN0411_L9.9mm_D3.6mm_P15.24mm_Horizontal", "Vishay Beyschlag", "PR01000104700JR500", "DigiKey", "PPC470W-1CT-ND")
    s3.lbl(*r203["1"], "AC_LINE_FUSED", "left")
    s3.lbl(*r203["2"], "TRIAC_PUMP_OPTO", "right")
    q200 = s3.add(sym_triac, "Q200", "BTA16-600BWRG", 304.8, 129.54, "Package_TO_SOT_THT:TO-220-3_Vertical", "STMicroelectronics", "BTA16-600BWRG", "DigiKey", "497-3115-5-ND")
    s3.lbl(*q200["3"], "TRIAC_PUMP_G", "left")
    s3.lbl(*q200["2"], "AC_LINE_FUSED", "right")
    s3.lbl(*q200["1"], "AC_PUMP_OUT", "right")
    r204 = s3.add(sym_r, "R204", "47R 1W PR01", 365.76, 121.92, "Resistor_THT:R_Axial_DIN0411_L9.9mm_D3.6mm_P15.24mm_Horizontal", "Vishay Beyschlag", "PR01000104709JR500", "DigiKey", "PPC47W-1CT-ND")
    s3.lbl(*r204["1"], "AC_LINE_FUSED", "left")
    s3.lbl(*r204["2"], "SNUB_PUMP_MID", "right")
    c203 = s3.add(sym_c, "C203", "100nF 305VAC X2", 365.76, 134.62, "Capacitor_THT:C_Rect_L18.0mm_W5.0mm_P15.00mm_FKS3_FKP3", "TDK Electronics", "B32922C3104M000", "DigiKey", "495-3842-ND")
    s3.lbl(*c203["1"], "SNUB_PUMP_MID", "left")
    s3.lbl(*c203["2"], "AC_PUMP_OUT", "right")
    rv201 = s3.add(sym_mov, "RV201", "V150LA20AP D14", 365.76, 149.86, "Espresso_HV:RV_Disc_D14mm_W4.5mm_P7.5mm", "Littelfuse", "V150LA20AP", "DigiKey", "F3058-ND")
    s3.lbl(*rv201["1"], "AC_PUMP_OUT", "left")
    s3.lbl(*rv201["2"], "AC_NEUTRAL", "right")
    j202 = s3.add(sym_term2, "J202", "ULKA_PUMP_OUT", 436.88, 129.54, "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-3-2-5.08_1x02_P5.08mm_Horizontal", "Phoenix Contact", "1711725", "DigiKey", "277-1247-ND")
    s3.lbl(*j202["1"], "AC_PUMP_OUT", "left")
    s3.lbl(*j202["2"], "AC_NEUTRAL", "left")

    # 3D: 3-Way Solenoid (MOC3063TVM W10.16mm + 390R 1W PR01 + BTA08-600SW 10mA I_GT + Load MOV RV202)
    s3.text("3D. 3-WAY SOLENOID TRIAC (BTA08-600SW 10mA I_GT + MOC3063TVM W10.16mm + 390R 1W PR01 + LOAD-SIDE V150LA20AP)", 25.4, 177.8, 1.35)
    q205 = s3.add(sym_nmos, "Q205", "SI2302CDS", 76.2, 203.2, "Package_TO_SOT_SMD:SOT-23", "Vishay Siliconix", "SI2302CDS-T1-GE3", "DigiKey", "SI2302CDS-T1-GE3CT-ND")
    s3.lbl(*q205["1"], "SOLENOID_TRIAC_CTRL", "left")
    s3.lbl(*q205["3"], "SOL_LED_K", "right")
    s3.wpwr(*q205["2"], "GND", "right")
    r216 = s3.add(sym_r, "R216", "10k PD", 76.2, 218.44, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
    s3.lbl(*r216["1"], "SOLENOID_TRIAC_CTRL", "left")
    s3.wpwr(*r216["2"], "GND", "right")
    r208 = s3.add(sym_r, "R208", "220R 1%", 127.0, 195.58, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-07220RL", "DigiKey", "311-220HRCT-ND")
    s3.wpwr(*r208["1"], "+5V0_HV_EN", "left")
    s3.lbl(*r208["2"], "SOL_LED_A", "right")
    sym_moc63 = make_ic("Espresso_HV:MOC3063TVM", "U", "MOC3063TVM", [("1", "LED_A", "passive"), ("2", "LED_K", "passive")], [("6", "MT2", "passive"), ("4", "MT1", "passive")], box_w=27.94, barrier=True)
    u202 = s3.add(sym_moc63, "U202", "MOC3063TVM 600V", 182.88, 203.2, "Package_DIP:DIP-6_W10.16mm", "onsemi", "MOC3063TVM", "DigiKey", "MOC3063TVM-ND")
    s3.lbl(*u202["1"], "SOL_LED_A", "left")
    s3.lbl(*u202["2"], "SOL_LED_K", "left")
    s3.lbl(*u202["6"], "TRIAC_SOL_OPTO", "right")
    s3.lbl(*u202["4"], "TRIAC_SOL_G", "right")
    r206 = s3.add(sym_r, "R206", "390R 1W PR01", 243.84, 203.2, "Resistor_THT:R_Axial_DIN0411_L9.9mm_D3.6mm_P15.24mm_Horizontal", "Vishay Beyschlag", "PR01000103900JR500", "DigiKey", "PPC390W-1CT-ND")
    s3.lbl(*r206["1"], "AC_LINE_FUSED", "left")
    s3.lbl(*r206["2"], "TRIAC_SOL_OPTO", "right")
    q201 = s3.add(sym_triac, "Q201", "BTA08-600SWRG", 304.8, 203.2, "Package_TO_SOT_THT:TO-220-3_Vertical", "STMicroelectronics", "BTA08-600SWRG", "DigiKey", "497-4234-5-ND")
    s3.lbl(*q201["3"], "TRIAC_SOL_G", "left")
    s3.lbl(*q201["2"], "AC_LINE_FUSED", "right")
    s3.lbl(*q201["1"], "AC_SOL_OUT", "right")
    r207 = s3.add(sym_r, "R207", "47R 1W PR01", 365.76, 195.58, "Resistor_THT:R_Axial_DIN0411_L9.9mm_D3.6mm_P15.24mm_Horizontal", "Vishay Beyschlag", "PR01000104709JR500", "DigiKey", "PPC47W-1CT-ND")
    s3.lbl(*r207["1"], "AC_LINE_FUSED", "left")
    s3.lbl(*r207["2"], "SNUB_SOL_MID", "right")
    c204 = s3.add(sym_c, "C204", "100nF 305VAC X2", 365.76, 208.28, "Capacitor_THT:C_Rect_L18.0mm_W5.0mm_P15.00mm_FKS3_FKP3", "TDK Electronics", "B32922C3104M000", "DigiKey", "495-3842-ND")
    s3.lbl(*c204["1"], "SNUB_SOL_MID", "left")
    s3.lbl(*c204["2"], "AC_SOL_OUT", "right")
    rv202 = s3.add(sym_mov, "RV202", "V150LA20AP D14", 365.76, 223.52, "Espresso_HV:RV_Disc_D14mm_W4.5mm_P7.5mm", "Littelfuse", "V150LA20AP", "DigiKey", "F3058-ND")
    s3.lbl(*rv202["1"], "AC_SOL_OUT", "left")
    s3.lbl(*rv202["2"], "AC_NEUTRAL", "right")
    j203 = s3.add(sym_term2, "J203", "SOLENOID_OUT", 436.88, 203.2, "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-3-2-5.08_1x02_P5.08mm_Horizontal", "Phoenix Contact", "1711725", "DigiKey", "277-1247-ND")
    s3.lbl(*j203["1"], "AC_SOL_OUT", "left")
    s3.lbl(*j203["2"], "AC_NEUTRAL", "left")

    # =========================================================================
    # SHEET 4: TPS3823 Watchdog + SN74LVC1G74 Hardware Fault Latch + BLDC Header
    # =========================================================================
    s4 = Sheet("hv_04_safety_interlock.kicad_sch", "04. TPS3823 Watchdog + SN74LVC1G74 Latch & BLDC", s4_uuid, "A3", pwr_base=410)
    s4.text("SHEET 4: TPS3823-33DBVR + SN74LVC1G74DCUR HARDWARE FAULT LATCH (ELIMINATES 1.6s PULSING FAIL-ON LOOP!)\nLatches POEG_HV_FAULT_N LOW on any WDT hang/brownout until MCU resumes healthy WDT_HEARTBEAT_OUT clock edge.", 25.4, 20.32, 1.45)

    sym_wdt = make_ic("Espresso_HV:TPS3823", "U", "TPS3823-33DBVR", [("5", "VDD", "power_in"), ("4", "WDI", "input"), ("3", "MR_N", "input")], [("1", "RESET_N", "output"), ("2", "GND", "power_in")], box_w=22.86)
    u203 = s4.add(sym_wdt, "U203", "TPS3823-33DBVR", 76.2, 76.2, "Package_TO_SOT_SMD:SOT-23-5", "Texas Instruments", "TPS3823-33DBVR", "DigiKey", "296-11970-1-ND")
    s4.wpwr(*u203["5"], "+3V3_MCU", "left")
    s4.lbl(*u203["4"], "WDT_HEARTBEAT_OUT", "left")
    s4.wpwr(*u203["3"], "+3V3_MCU", "left")
    s4.lbl(*u203["1"], "WDT_RST_N", "right")
    s4.wpwr(*u203["2"], "GND", "right")

    c205 = s4.add(sym_c, "C205", "100nF 25V", 76.2, 55.88, "Capacitor_SMD:C_0603_1608Metric", "Murata Electronics", "GCM188R71E104KA57D", "DigiKey", "490-7646-1-ND")
    s4.wpwr(*c205["1"], "+3V3_MCU", "left")
    s4.wpwr(*c205["2"], "GND", "right")
    r211 = s4.add(sym_r, "R211", "10k WDI PD", 76.2, 99.06, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
    s4.lbl(*r211["1"], "WDT_HEARTBEAT_OUT", "left")
    s4.wpwr(*r211["2"], "GND", "right")

    # Hardware fault latch U205 (SN74LVC1G74DCUR, VSSOP-8)
    sym_dff = make_ic(
        "Espresso_HV:SN74LVC1G74",
        "U",
        "SN74LVC1G74DCUR",
        [("8", "VCC", "power_in"), ("2", "D", "input"), ("1", "CLK", "input"), ("7", "PRE_N", "input"), ("6", "CLR_N", "input")],
        [("5", "Q", "output"), ("3", "Q_N", "output"), ("4", "GND", "power_in")],
        box_w=22.86,
    )
    u205 = s4.add(sym_dff, "U205", "SN74LVC1G74DCUR", 147.32, 76.2, "Package_SO:VSSOP-8_2.3x2mm_P0.5mm", "Texas Instruments", "SN74LVC1G74DCUR", "DigiKey", "296-17357-1-ND")
    s4.wpwr(*u205["8"], "+3V3_MCU", "left")
    s4.wpwr(*u205["2"], "+3V3_MCU", "left")
    s4.lbl(*u205["1"], "WDT_HEARTBEAT_OUT", "left")
    s4.wpwr(*u205["7"], "+3V3_MCU", "left")
    s4.lbl(*u205["6"], "WDT_RST_N", "left")
    s4.lbl(*u205["5"], "POEG_HV_FAULT_N", "right")
    s4.nc(*u205["3"])
    s4.wpwr(*u205["4"], "GND", "right")
    r236 = s4.add(sym_r, "R236", "10k PD", 147.32, 99.06, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
    s4.lbl(*r236["1"], "POEG_HV_FAULT_N", "left")
    s4.wpwr(*r236["2"], "GND", "right")
    c215 = s4.add(sym_c, "C215", "100nF 25V", 147.32, 55.88, "Capacitor_SMD:C_0603_1608Metric", "Murata Electronics", "GCM188R71E104KA57D", "DigiKey", "490-7646-1-ND")
    s4.wpwr(*c215["1"], "+3V3_MCU", "left")
    s4.wpwr(*c215["2"], "GND", "right")

    q207 = s4.add(sym_nmos, "Q207", "SI2302CDS", 213.36, 76.2, "Package_TO_SOT_SMD:SOT-23", "Vishay Siliconix", "SI2302CDS-T1-GE3", "DigiKey", "SI2302CDS-T1-GE3CT-ND")
    s4.lbl(*q207["1"], "POEG_HV_FAULT_N", "left")
    s4.lbl(*q207["3"], "PMOS_GATE_N", "right")
    s4.wpwr(*q207["2"], "GND", "right")
    r209 = s4.add(sym_r, "R209", "10k PU", 213.36, 55.88, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
    s4.wpwr(*r209["1"], "+5V0_SELV", "left")
    s4.lbl(*r209["2"], "PMOS_GATE_N", "right")
    q206 = s4.add(sym_pmos, "Q206", "SI2305CDS", 274.32, 76.2, "Package_TO_SOT_SMD:SOT-23", "Vishay Siliconix", "SI2305CDS-T1-GE3", "DigiKey", "SI2305CDS-T1-GE3CT-ND")
    s4.lbl(*q206["1"], "PMOS_GATE_N", "left")
    s4.wpwr(*q206["2"], "+5V0_SELV", "right")
    s4.wpwr(*q206["3"], "+5V0_HV_EN", "right", flag=True)

    r210 = s4.add(sym_r, "R210", "10k PD", 335.28, 63.5, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
    s4.wpwr(*r210["1"], "+5V0_HV_EN", "left")
    s4.wpwr(*r210["2"], "GND", "right")
    c206 = s4.add(sym_c, "C206", "10uF 16V", 335.28, 76.2, "Capacitor_SMD:C_0805_2012Metric", "Murata Electronics", "GRM21BR61C106KE15L", "DigiKey", "490-3886-1-ND")
    s4.wpwr(*c206["1"], "+5V0_HV_EN", "left")
    s4.wpwr(*c206["2"], "GND", "right")
    r217 = s4.add(sym_r, "R217", "10k 1%", 335.28, 91.44, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
    s4.wpwr(*r217["1"], "+5V0_HV_EN", "left")
    s4.lbl(*r217["2"], "HV_EN_SENSE_IN", "right")
    r218 = s4.add(sym_r, "R218", "10k 1%", 335.28, 104.14, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
    s4.lbl(*r218["1"], "HV_EN_SENSE_IN", "left")
    s4.wpwr(*r218["2"], "GND", "right")

    # BLDC Expansion Header J204 + SI2302CDS Q208 + gate PD R219B
    s4.text("HV_EN-GATED 24V BLDC PUMP PWM/TACH EXPANSION HEADER", 25.4, 139.7, 1.35)
    q208 = s4.add(sym_nmos, "Q208", "SI2302CDS", 91.44, 165.1, "Package_TO_SOT_SMD:SOT-23", "Vishay Siliconix", "SI2302CDS-T1-GE3", "DigiKey", "SI2302CDS-T1-GE3CT-ND")
    s4.lbl(*q208["1"], "BLDC_PWM_OUT", "left")
    s4.lbl(*q208["3"], "BLDC_PWM_GATED", "right")
    s4.wpwr(*q208["2"], "GND", "right")
    r237 = s4.add(sym_r, "R237", "10k PD", 91.44, 180.34, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
    s4.lbl(*r237["1"], "BLDC_PWM_OUT", "left")
    s4.wpwr(*r237["2"], "GND", "right")
    r219 = s4.add(sym_r, "R219", "1k PU", 147.32, 165.1, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-071KL", "DigiKey", "311-1.00KHRCT-ND")
    s4.wpwr(*r219["1"], "+5V0_HV_EN", "left")
    s4.lbl(*r219["2"], "BLDC_PWM_GATED", "right")
    r220 = s4.add(sym_r, "R220", "10k PD", 147.32, 180.34, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
    s4.lbl(*r220["1"], "BLDC_PWM_GATED", "left")
    s4.wpwr(*r220["2"], "GND", "right")
    j204 = s4.add(sym_term4, "J204", "BLDC_24V_HDR", 213.36, 167.64, "Connector_JST:JST_XH_B4B-XH-A_1x04_P2.50mm_Vertical", "JST Sales America", "B4B-XH-A", "DigiKey", "455-2249-ND")
    s4.wpwr(*j204["1"], "+5V0_HV_EN", "right")
    s4.wpwr(*j204["2"], "GND", "right")
    s4.lbl(*j204["3"], "BLDC_PWM_GATED", "right")
    s4.lbl(*j204["4"], "BLDC_TACH_IN", "right")

    # =========================================================================
    # SHEET 5: Full 21-pin MAX31865ATP+, Pressure (10k/15k+BAV99+1k), VREF (10k/10k), NTC, 34P J209
    # =========================================================================
    s5 = Sheet("hv_05_selv_sensors_harness.kicad_sch", "05. MAX31865 (21P), Pressure, NTC & 34P Harness (J209)", s5_uuid, "A2", pwr_base=510)
    s5.text("SHEET 5: FULL 21-PIN MAX31865ATP+ | PRESSURE 10k/15k+BAV99+1k | VREF 10k/10k (2.5V) | TH200 NTC | PESD3V3S1BA | UNIFIED 34P MOLEX MILLI-GRID J209 (87832-3420)", 25.4, 15.24, 1.45)

    # 5A: MAX31865ATP+ (exact 21-pin TQFN-20-1EP pinout!)
    s5.text("5A. MAX31865ATP+ (TQFN-20-1EP, EXACT 21-PIN PINOUT, R_REF=4.02k 0.1%)", 25.4, 27.94, 1.3)
    j205 = s5.add(sym_term2, "J205", "PT1000_M4_RTD", 50.8, 63.5, "TerminalBlock_Phoenix:TerminalBlock_Phoenix_PT-1,5-2-5.0-H_1x02_P5.00mm_Horizontal", "Phoenix Contact", "1935161", "DigiKey", "277-1667-ND")
    s5.lbl(*j205["1"], "RTD_P", "left")
    s5.lbl(*j205["2"], "RTD_N", "left")
    r221 = s5.add(sym_r, "R221", "4.02k 0.1%", 101.6, 50.8, "Resistor_SMD:R_0805_2012Metric", "Susumu", "RG2012P-4021-B-T5", "DigiKey", "408-1840-1-ND")
    s5.lbl(*r221["1"], "RTD_BIAS", "left")
    s5.lbl(*r221["2"], "RTD_P", "right")
    c207 = s5.add(sym_c, "C207", "100nF 25V", 101.6, 63.5, "Capacitor_SMD:C_0603_1608Metric", "Murata Electronics", "GCM188R71E104KA57D", "DigiKey", "490-7646-1-ND")
    s5.wpwr(*c207["1"], "+3V3_MCU", "left")
    s5.wpwr(*c207["2"], "GND", "right")
    c214 = s5.add(sym_c, "C214", "100nF DIFF", 101.6, 76.2, "Capacitor_SMD:C_0603_1608Metric", "Murata Electronics", "GCM188R71E104KA57D", "DigiKey", "490-7646-1-ND")
    s5.lbl(*c214["1"], "RTD_P", "left")
    s5.lbl(*c214["2"], "RTD_N", "right")
    c216 = s5.add(sym_c, "C216", "100nF 25V", 101.6, 86.36, "Capacitor_SMD:C_0603_1608Metric", "Murata Electronics", "GCM188R71E104KA57D", "DigiKey", "490-7646-1-ND")
    s5.wpwr(*c216["1"], "+3V3_MCU", "left")
    s5.wpwr(*c216["2"], "GND", "right")

    sym_max = make_ic(
        "Espresso_HV:MAX31865_21P",
        "U",
        "MAX31865ATP+",
        [
            ("2", "DVDD", "power_in"),
            ("3", "VDD", "power_in"),
            ("4", "BIAS", "output"),
            ("5", "REFIN+", "input"),
            ("6", "REFIN-", "input"),
            ("7", "ISENSOR", "input"),
            ("8", "FORCE+", "output"),
            ("9", "FORCE2", "input"),
            ("10", "RTDIN+", "input"),
            ("11", "RTDIN-", "input"),
            ("12", "FORCE-", "passive"),
        ],
        [
            ("1", "DRDY_N", "output"),
            ("14", "SDI_MOSI", "input"),
            ("15", "SCLK", "input"),
            ("16", "CS_N", "input"),
            ("17", "SDO_MISO", "output"),
            ("20", "NC", "passive"),
            ("13", "GND2", "power_in"),
            ("18", "DGND", "power_in"),
            ("19", "GND1", "power_in"),
            ("21", "EP", "power_in"),
        ],
        box_w=30.48,
    )
    u204 = s5.add(sym_max, "U204", "MAX31865ATP+", 167.64, 63.5, "Package_DFN_QFN:TQFN-20-1EP_5x5mm_P0.65mm_EP3.1x3.1mm", "Analog Devices", "MAX31865ATP+", "DigiKey", "MAX31865ATP+-ND")
    s5.wpwr(*u204["2"], "+3V3_MCU", "left")
    s5.wpwr(*u204["3"], "+3V3_MCU", "left")
    s5.lbl(*u204["4"], "RTD_BIAS", "left")
    s5.lbl(*u204["5"], "RTD_BIAS", "left")
    s5.lbl(*u204["6"], "RTD_P", "left")
    s5.lbl(*u204["7"], "RTD_P", "left")
    s5.lbl(*u204["8"], "RTD_P", "left")
    s5.wpwr(*u204["9"], "GND", "left")
    s5.lbl(*u204["10"], "RTD_P", "left")
    s5.lbl(*u204["11"], "RTD_N", "left")
    s5.lbl(*u204["12"], "RTD_N", "left")
    s5.lbl(*u204["1"], "RTD_DRDY_N", "right")
    s5.lbl(*u204["14"], "RTD_SPI_MOSI", "right")
    s5.lbl(*u204["15"], "RTD_SPI_SCK", "right")
    s5.lbl(*u204["16"], "RTD_SPI_CS_N", "right")
    s5.lbl(*u204["17"], "RTD_SPI_MISO", "right")
    s5.nc(*u204["20"])
    for gp in ("13", "18", "19", "21"):
        s5.wpwr(*u204[gp], "GND", "right")

    # 5B: Pressure Divider (10k/15k 0.1% + BAV99 + 1k post-clamp + 100nF), VREF (10k/10k), NTC (TH200)
    s5.text("5B. PRESSURE (10k/15k + BAV99 + 1k), VREF_5V (10k/10k = 2.5V), & BOARD AMBIENT NTC (TH200)", 25.4, 101.6, 1.3)
    j206 = s5.add(sym_term3, "J206", "PRESSURE_0_16BAR", 45.72, 127.0, "Connector_JST:JST_XH_B3B-XH-A_1x03_P2.50mm_Vertical", "JST Sales America", "B3B-XH-A", "DigiKey", "455-2248-ND")
    s5.wpwr(*j206["1"], "+5V0_SELV", "right")
    s5.lbl(*j206["2"], "PRES_RAW", "right")
    s5.wpwr(*j206["3"], "GND", "right")
    r222 = s5.add(sym_r, "R222", "10.0k 0.1%", 101.6, 121.92, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RT0603BRD0710KL", "DigiKey", "YAG1320CT-ND")
    s5.lbl(*r222["1"], "PRES_RAW", "left")
    s5.lbl(*r222["2"], "PRES_DIV", "right")
    r223 = s5.add(sym_r, "R223", "15.0k 0.1%", 101.6, 134.62, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RT0603BRD0715KL", "DigiKey", "YAG1331CT-ND")
    s5.lbl(*r223["1"], "PRES_DIV", "left")
    s5.wpwr(*r223["2"], "GND", "right")
    d201 = s5.add(sym_bav99, "D201", "BAV99,215", 160.02, 127.0, "Package_TO_SOT_SMD:SOT-23", "Nexperia", "BAV99,215", "DigiKey", "1727-2916-1-ND")
    s5.wpwr(*d201["1"], "GND", "left")
    s5.wpwr(*d201["2"], "+3V3_MCU", "left")
    s5.lbl(*d201["3"], "PRES_DIV", "right")
    r226 = s5.add(sym_r, "R226", "1.0k 1%", 210.82, 127.0, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-071KL", "DigiKey", "311-1.00KHRCT-ND")
    s5.lbl(*r226["1"], "PRES_DIV", "left")
    s5.lbl(*r226["2"], "PRESSURE_ADC_IN", "right")
    c208 = s5.add(sym_c, "C208", "100nF 25V", 210.82, 139.7, "Capacitor_SMD:C_0603_1608Metric", "Murata Electronics", "GCM188R71E104KA57D", "DigiKey", "490-7646-1-ND")
    s5.lbl(*c208["1"], "PRESSURE_ADC_IN", "left")
    s5.wpwr(*c208["2"], "GND", "right")

    # VREF 10k/10k = 2.50V
    r224 = s5.add(sym_r, "R224", "10.0k 0.1%", 66.04, 157.48, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RT0603BRD0710KL", "DigiKey", "YAG1320CT-ND")
    s5.wpwr(*r224["1"], "+5V0_SELV", "left")
    s5.lbl(*r224["2"], "VREF_5V_DIV_ADC", "right")
    r225 = s5.add(sym_r, "R225", "10.0k 0.1%", 66.04, 170.18, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RT0603BRD0710KL", "DigiKey", "YAG1320CT-ND")
    s5.lbl(*r225["1"], "VREF_5V_DIV_ADC", "left")
    s5.wpwr(*r225["2"], "GND", "right")
    c209 = s5.add(sym_c, "C209", "100nF 25V", 121.92, 162.56, "Capacitor_SMD:C_0603_1608Metric", "Murata Electronics", "GCM188R71E104KA57D", "DigiKey", "490-7646-1-ND")
    s5.lbl(*c209["1"], "VREF_5V_DIV_ADC", "left")
    s5.wpwr(*c209["2"], "GND", "right")

    # Ambient HV Enclosure NTC (TH200 + R235 + C210 -> BOARD_NTC_ADC)
    r235 = s5.add(sym_r, "R235", "10.0k 1%", 182.88, 157.48, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
    s5.wpwr(*r235["1"], "+3V3_MCU", "left")
    s5.lbl(*r235["2"], "BOARD_NTC_ADC", "right")
    th200 = s5.add(sym_ntc, "TH200", "10k 1% NTC", 182.88, 170.18, "Resistor_SMD:R_0603_1608Metric", "Murata Electronics", "NCP18XH103F03RB", "DigiKey", "490-2416-1-ND")
    s5.lbl(*th200["1"], "BOARD_NTC_ADC", "left")
    s5.wpwr(*th200["2"], "GND", "right")
    c210 = s5.add(sym_c, "C210", "100nF 25V", 233.68, 162.56, "Capacitor_SMD:C_0603_1608Metric", "Murata Electronics", "GCM188R71E104KA57D", "DigiKey", "490-7646-1-ND")
    s5.lbl(*c210["1"], "BOARD_NTC_ADC", "left")
    s5.wpwr(*c210["2"], "GND", "right")

    # 5C: Dry-Contact Switches + 3.3V ESD (PESD3V3S1BA,115)
    s5.text("5C. DRY-CONTACT SWITCHES (BREW / STEAM / POWER) + PESD3V3S1BA 3.3V ESD + RC DEBOUNCE", 25.4, 193.04, 1.3)
    j207 = s5.add(sym_term4, "J207", "E24_SWITCHES_4P", 45.72, 223.52, "Connector_JST:JST_XH_B4B-XH-A_1x04_P2.50mm_Vertical", "JST Sales America", "B4B-XH-A", "DigiKey", "455-2249-ND")
    s5.lbl(*j207["1"], "SW_BREW_RAW", "right")
    s5.lbl(*j207["2"], "SW_STEAM_RAW", "right")
    s5.lbl(*j207["3"], "SW_POWER_RAW", "right")
    s5.wpwr(*j207["4"], "GND", "right")

    for i, (raw, net, rpu, rser, cdeb, desd) in enumerate([
        ("SW_BREW_RAW", "SW_BREW_N", "R227", "R228", "C211", "D202"),
        ("SW_STEAM_RAW", "SW_STEAM_N", "R229", "R230", "C212", "D203"),
        ("SW_POWER_RAW", "SW_POWER_N", "R231", "R232", "C213", "D204"),
    ]):
        ry = 205.74 + i * 20.32
        rp = s5.add(sym_r, rpu, "10.0k PU", 96.52, ry, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-0710KL", "DigiKey", "311-10.0KHRCT-ND")
        s5.wpwr(*rp["1"], "+3V3_MCU", "left")
        s5.lbl(*rp["2"], raw, "right")
        rs = s5.add(sym_r, rser, "1.0k SER", 142.24, ry, "Resistor_SMD:R_0603_1608Metric", "YAGEO", "RC0603FR-071KL", "DigiKey", "311-1.00KHRCT-ND")
        s5.lbl(*rs["1"], raw, "left")
        s5.lbl(*rs["2"], net, "right")
        cd = s5.add(sym_c, cdeb, "100nF 25V", 187.96, ry, "Capacitor_SMD:C_0603_1608Metric", "Murata Electronics", "GCM188R71E104KA57D", "DigiKey", "490-7646-1-ND")
        s5.lbl(*cd["1"], net, "left")
        s5.wpwr(*cd["2"], "GND", "right")
        de = s5.add(sym_d, desd, "PESD3V3S1BA", 233.68, ry, "Diode_SMD:D_SOD-323", "Nexperia", "PESD3V3S1BA,115", "DigiKey", "1727-3827-1-ND")
        s5.wpwr(*de["2"], "GND", "left")
        s5.lbl(*de["1"], raw, "right")

    # 5D: Unified 34P Molex Milli-Grid J209 (EXACT pin-for-pin match to UI J5!)
    s5.text("5D. UNIFIED 34P MOLEX MILLI-GRID J209 (87832-3420) — MATCHES UI J5 PIN-FOR-PIN (PIN 34 SHIELD TIED TO GND HERE ONLY)", 294.64, 27.94, 1.3)
    j209_odd = [
        ("1", "+5V0_SELV_1", "passive"),
        ("3", "GND_1", "passive"),
        ("5", "+3V3_MCU", "passive"),
        ("7", "POEG_HV_FAULT_N", "passive"),
        ("9", "GND_GUARD", "passive"),
        ("11", "AC_ZEROCROSS_IRQ", "passive"),
        ("13", "BOILER_SSR_CTRL", "passive"),
        ("15", "SOLENOID_TRIAC_CTRL", "passive"),
        ("17", "BLDC_PWM_OUT", "passive"),
        ("19", "GND_AGND", "passive"),
        ("21", "VREF_5V_DIV_ADC", "passive"),
        ("23", "GND_SPI", "passive"),
        ("25", "RTD_SPI_MISO", "passive"),
        ("27", "RTD_SPI_CS_N", "passive"),
        ("29", "SW_BREW_N", "passive"),
        ("31", "SW_POWER_N", "passive"),
        ("33", "SPARE_2", "passive"),
    ]
    j209_even = [
        ("2", "+5V0_SELV_2", "passive"),
        ("4", "GND_2", "passive"),
        ("6", "GND_3V3", "passive"),
        ("8", "WDT_HEARTBEAT_OUT", "passive"),
        ("10", "HV_EN_SENSE_IN", "passive"),
        ("12", "SAFETY_RELAY_EN", "passive"),
        ("14", "PUMP_TRIAC_CTRL", "passive"),
        ("16", "GND_ACT", "passive"),
        ("18", "BLDC_TACH_IN", "passive"),
        ("20", "PRESSURE_ADC_IN", "passive"),
        ("22", "BOARD_NTC_ADC", "passive"),
        ("24", "RTD_SPI_SCK", "passive"),
        ("26", "RTD_SPI_MOSI", "passive"),
        ("28", "RTD_DRDY_N", "passive"),
        ("30", "SW_STEAM_N", "passive"),
        ("32", "SPARE_1", "passive"),
        ("34", "SHIELD_DRAIN", "passive"),
    ]
    sym_j209 = make_ic("Espresso_HV:HV_HARNESS_34P", "J", "MOLEX_MILLIGRID_34P", j209_odd, j209_even, box_w=48.26)
    j209 = s5.add(
        sym_j209,
        "J209",
        "87832-3420",
        381.0,
        106.68,
        "Connector_Molex_Milligrid:Molex_8783234xx_2x17_P2.0mm_Header_Vertical_Polarized",
        "Molex",
        "87832-3420",
        "DigiKey",
        "WM18499-ND",
    )
    for num, sig, _ in j209_odd:
        if num == "1":
            s5.wpwr(*j209[num], "+5V0_SELV", "left")
        elif num == "5":
            s5.wpwr(*j209[num], "+3V3_MCU", "left", flag=True)
        elif num in ("3", "9", "19", "23"):
            s5.wpwr(*j209[num], "GND", "left")
        elif num == "33":
            s5.nc(*j209[num])
        else:
            s5.lbl(*j209[num], sig, "left")
    for num, sig, _ in j209_even:
        if num == "2":
            s5.wpwr(*j209[num], "+5V0_SELV", "right")
        elif num in ("4", "6", "16", "34"):  # Pin 34 SHIELD_DRAIN grounded at HV end only!
            s5.wpwr(*j209[num], "GND", "right")
        elif num == "32":
            s5.nc(*j209[num])
        else:
            s5.lbl(*j209[num], sig, "right")

    # Save local symbol lib + all 6 sheets
    all_syms: dict[str, SymbolDef] = {}
    for sh in (s0, s1, s2, s3, s4, s5):
        all_syms.update(sh.syms)
    entries = "\n".join(render_symbol(sym, embed_name=sym.lib_id.split(":", 1)[-1]) for sym in all_syms.values())
    (LOCAL_LIB_DIR / "Espresso_HV.kicad_sym").write_text(
        '(kicad_symbol_lib (version 20241209) (generator "generate_hv_schematic.py")\n'
        f"{entries}\n)\n",
        encoding="utf-8",
    )
    for sh in (s0, s1, s2, s3, s4, s5):
        (HV_DIR / sh.filename).write_text(sh.render(root_uuid), encoding="utf-8")
        print(f"Wrote {sh.filename} ({len(sh.syms)} unique symbols)")
    print("HV schematic v2.0 complete.")


if __name__ == "__main__":
    main()
