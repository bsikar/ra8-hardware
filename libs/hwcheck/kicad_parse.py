# SPDX-License-Identifier: MIT
"""Unified KiCad XML/S-exp netlist, BOM CSV, ERC/DRC JSON, and schematic S-exp parsers."""

from __future__ import annotations

import csv
import json
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from collections.abc import Collection
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_SYNTHETIC_NC_UNIT_RE = re.compile(
    r"^Pad net \(unconnected-\(([A-Z]+\d+)[A-Z]+-(.+)\)\) doesn't match net given by schematic "
    r"\(unconnected-\(\1-\2\)\)$"
)


@dataclass(frozen=True)
class NetNode:
    ref: str
    pin: str
    pinfunction: str = ""
    pintype: str = ""


@dataclass(frozen=True)
class NetlistComponent:
    ref: str
    value: str = ""
    footprint: str = ""
    mpn: str = ""
    fields: dict[str, str] = field(default_factory=dict)
    properties: dict[str, str] = field(default_factory=dict)


@dataclass
class Netlist:
    components: dict[str, NetlistComponent]
    pin_to_net: dict[tuple[str, str], str]
    net_to_nodes: dict[str, list[NetNode]]
    root: ET.Element | None = None

    def leaf_name(self, net_name: str) -> str:
        return net_name.rsplit("/", 1)[-1]

    def pin_net(self, ref: str, pin: str, *, leaf: bool = False) -> str | None:
        raw = self.pin_to_net.get((ref, pin))
        if raw is None:
            return None
        return self.leaf_name(raw) if leaf else raw

    def net_to_pins_set(self) -> dict[str, set[tuple[str, str]]]:
        out: dict[str, set[tuple[str, str]]] = defaultdict(set)
        for nname, nodes in self.net_to_nodes.items():
            for nd in nodes:
                out[nname].add((nd.ref, nd.pin))
        return out

    def net_to_refs(self, *, leaf: bool = True) -> dict[str, set[str]]:
        out: dict[str, set[str]] = defaultdict(set)
        for nname, nodes in self.net_to_nodes.items():
            key = self.leaf_name(nname) if leaf else nname
            out[key].update(nd.ref for nd in nodes)
        return out

    def net_to_refpins_colon(self) -> dict[str, set[str]]:
        return {
            nname: {f"{nd.ref}:{nd.pin}" for nd in nodes}
            for nname, nodes in self.net_to_nodes.items()
        }

    def normalized_audio_maps(self) -> tuple[dict[str, set[str]], dict[tuple[str, str], str]]:
        """Return ``(net_to_refdotpin, pin_to_norm_net)`` normalizing ``/Sheet/Sig`` -> ``/Sig``."""
        net_to_pins: dict[str, set[str]] = {}
        pin_to_net: dict[tuple[str, str], str] = {}
        for raw_name, nodes in self.net_to_nodes.items():
            if raw_name.startswith("/") and raw_name.count("/") >= 2:
                nname = "/" + raw_name.rsplit("/", 1)[-1]
            else:
                nname = raw_name
            pins = net_to_pins.setdefault(nname, set())
            for nd in nodes:
                pins.add(f"{nd.ref}.{nd.pin}")
                pin_to_net[(nd.ref, nd.pin)] = nname
        return net_to_pins, pin_to_net


def parse_netlist_xml(path: Path) -> Netlist:
    """Parse a KiCad XML netlist into typed component and connectivity maps."""
    root = ET.parse(path).getroot()
    components: dict[str, NetlistComponent] = {}
    for comp in root.findall("./components/comp"):
        ref = comp.attrib.get("ref", "")
        val = (comp.findtext("value") or "").strip()
        fp = (comp.findtext("footprint") or "").strip()
        fields = {
            f.attrib["name"]: (f.text or "").strip()
            for f in comp.findall("./fields/field")
            if "name" in f.attrib
        }
        props = {
            p.attrib["name"]: p.attrib.get("value", "").strip()
            for p in comp.findall("property")
            if "name" in p.attrib
        }
        mpn = (
            props.get("Manufacturer_Part_Number")
            or props.get("MPN")
            or fields.get("Manufacturer_Part_Number")
            or fields.get("MPN")
            or ""
        )
        components[ref] = NetlistComponent(
            ref=ref,
            value=val,
            footprint=fp,
            mpn=mpn,
            fields=fields,
            properties=props,
        )

    pin_to_net: dict[tuple[str, str], str] = {}
    net_to_nodes: dict[str, list[NetNode]] = {}
    for net in root.findall("./nets/net"):
        nname = net.attrib.get("name", "")
        nodes = net_to_nodes.setdefault(nname, [])
        for nd in net.findall("node"):
            ref = nd.attrib.get("ref", "")
            pin = nd.attrib.get("pin", "")
            node = NetNode(
                ref=ref,
                pin=pin,
                pinfunction=nd.attrib.get("pinfunction", ""),
                pintype=nd.attrib.get("pintype", ""),
            )
            nodes.append(node)
            pin_to_net[(ref, pin)] = nname

    return Netlist(
        components=components,
        pin_to_net=pin_to_net,
        net_to_nodes=net_to_nodes,
        root=root,
    )


def parse_sexpr_netlist(path: Path) -> Netlist:
    """Parse a KiCad legacy/S-expression ``.net`` netlist into the same ``Netlist`` model."""
    txt = path.read_text(encoding="utf-8")
    components: dict[str, NetlistComponent] = {}
    for blk in parse_sexpr_blocks(txt, "comp"):
        m_ref = re.search(r'\(ref\s+"([^"]+)"\)', blk)
        if not m_ref:
            continue
        ref = m_ref.group(1)
        m_val = re.search(r'\(value\s+"([^"]*)"\)', blk)
        m_fp = re.search(r'\(footprint\s+"([^"]*)"\)', blk)
        props = dict(
            re.findall(r'\(property\s+\(name\s+"([^"]+)"\)\s+\(value\s+"([^"]*)"\)\)', blk)
        )
        mpn = props.get("Manufacturer_Part_Number") or props.get("MPN") or ""
        components[ref] = NetlistComponent(
            ref=ref,
            value=m_val.group(1).strip() if m_val else "",
            footprint=m_fp.group(1).strip() if m_fp else "",
            mpn=mpn.strip(),
            properties=props,
        )

    pin_to_net: dict[tuple[str, str], str] = {}
    net_to_nodes: dict[str, list[NetNode]] = {}
    for blk in parse_sexpr_blocks(txt, "net"):
        m_name = re.search(r'\(name\s+"([^"]+)"\)', blk)
        if not m_name:
            continue
        nname = m_name.group(1)
        nodes = net_to_nodes.setdefault(nname, [])
        for nm in re.finditer(r'\(node\s+\(ref\s+"([^"]+)"\)\s+\(pin\s+"([^"]+)"\)', blk):
            ref, pin = nm.group(1), nm.group(2)
            nodes.append(NetNode(ref=ref, pin=pin))
            pin_to_net[(ref, pin)] = nname

    return Netlist(
        components=components,
        pin_to_net=pin_to_net,
        net_to_nodes=net_to_nodes,
        root=None,
    )


def parse_bom_csv(path: Path) -> list[dict[str, str]]:
    """Parse a KiCad BOM CSV file (handling optional UTF-8 BOM)."""
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return [dict(row) for row in csv.DictReader(fh)]


@dataclass(frozen=True)
class ErcSummary:
    errors: list[dict[str, Any]]
    warnings: list[dict[str, Any]]
    forbidden: list[dict[str, Any]]
    isolated_pin_label_count: int
    raw: dict[str, Any]

    @property
    def error_count(self) -> int:
        return len(self.errors)

    @property
    def warning_count(self) -> int:
        return len(self.warnings)


def parse_erc_json(
    path: Path,
    *,
    forbidden_types: Collection[str] = (),
) -> ErcSummary:
    """Parse a KiCad ERC JSON report into structured errors, warnings, and forbidden items."""
    data = json.loads(path.read_text(encoding="utf-8"))
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    forbidden: list[dict[str, Any]] = []
    isolated_count = 0
    forb = set(forbidden_types)

    for sheet in data.get("sheets", []):
        sheet_path = sheet.get("path", "")
        for viol in sheet.get("violations", []):
            item = {
                "sheet": sheet_path,
                "severity": str(viol.get("severity", "")).lower(),
                "type": str(viol.get("type", "")),
                "description": str(viol.get("description", "")),
                "items": viol.get("items", []),
            }
            if item["severity"] == "error":
                errors.append(item)
            elif item["severity"] == "warning":
                warnings.append(item)
                if item["type"] == "isolated_pin_label":
                    isolated_count += 1
            if item["type"] in forb:
                forbidden.append(item)

    return ErcSummary(
        errors=errors,
        warnings=warnings,
        forbidden=forbidden,
        isolated_pin_label_count=isolated_count,
        raw=data,
    )


@dataclass(frozen=True)
class DrcSummary:
    total_violations: int
    errors: list[dict[str, Any]]
    shorting_items: list[dict[str, Any]]
    courtyard_overlaps: list[dict[str, Any]]
    isolated_copper: list[dict[str, Any]]
    real_parity: list[dict[str, Any]]
    synthetic_nc_unit_parity_count: int
    unconnected_items: list[dict[str, Any]]
    by_type: dict[str, int]
    raw: dict[str, Any]


def parse_drc_json(path: Path) -> DrcSummary:
    """Parse a KiCad DRC JSON report including parity filtering for synthetic NC multi-unit nets."""
    data = json.loads(path.read_text(encoding="utf-8"))
    violations = data.get("violations", [])
    unconnected = data.get("unconnected_items", [])
    parity = data.get("schematic_parity", [])

    by_type: dict[str, int] = {}
    errors: list[dict[str, Any]] = []
    shorts: list[dict[str, Any]] = []
    courtyards: list[dict[str, Any]] = []
    isolated: list[dict[str, Any]] = []

    for v in violations:
        vtype = str(v.get("type", "unknown"))
        by_type[vtype] = by_type.get(vtype, 0) + 1
        if str(v.get("severity", "")).lower() == "error":
            errors.append(v)
        if vtype == "shorting_items":
            shorts.append(v)
        elif vtype in ("courtyards_overlap", "courtyard_overlap"):
            courtyards.append(v)
        elif vtype == "isolated_copper":
            isolated.append(v)

    real_parity = [
        p
        for p in parity
        if not _SYNTHETIC_NC_UNIT_RE.fullmatch(str(p.get("description", "")))
    ]
    return DrcSummary(
        total_violations=len(violations),
        errors=errors,
        shorting_items=shorts,
        courtyard_overlaps=courtyards,
        isolated_copper=isolated,
        real_parity=real_parity,
        synthetic_nc_unit_parity_count=len(parity) - len(real_parity),
        unconnected_items=unconnected,
        by_type=by_type,
        raw=data,
    )


def find_matching_paren(text: str, start: int) -> int:
    """Given index of ``(``, return index immediately after its matching ``)``."""
    depth = 0
    in_str = False
    esc = False
    n = len(text)
    i = start
    while i < n:
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    return i + 1
        i += 1
    raise ValueError(f"Unmatched '(' at offset {start}")


def parse_sexpr_blocks(text: str, head: str) -> list[str]:
    """Extract balanced S-expression blocks starting with ``(<head><whitespace>``."""
    blocks: list[str] = []
    token = f"({head}"
    tlen = len(token)
    i = 0
    n = len(text)
    while i < n:
        idx = text.find(token, i)
        if idx < 0:
            break
        nxt = text[idx + tlen : idx + tlen + 1]
        if nxt not in (" ", "\t", "\r", "\n"):
            i = idx + tlen
            continue
        try:
            end = find_matching_paren(text, idx)
        except ValueError:
            break
        blocks.append(text[idx:end])
        i = end
    return blocks


def _strip_lib_symbols(sch_text: str) -> str:
    idx = sch_text.find("(lib_symbols")
    if idx < 0:
        return sch_text
    try:
        end = find_matching_paren(sch_text, idx)
    except ValueError:
        return sch_text
    return sch_text[:idx] + sch_text[end:]


def parse_sch_symbols(sch_text: str) -> list[dict[str, Any]]:
    """Parse placed symbol instances from a KiCad schematic (excluding ``lib_symbols``)."""
    body = _strip_lib_symbols(sch_text)
    out: list[dict[str, Any]] = []
    for blk in parse_sexpr_blocks(body, "symbol"):
        m_lib = re.search(r'\(lib_id\s+"([^"]*)"\)', blk)
        if not m_lib:
            continue
        m_unit = re.search(r"\(unit\s+(\d+)\)", blk)
        m_dnp = re.search(r"\(dnp\s+(yes|no)\)", blk)
        m_bom = re.search(r"\(in_bom\s+(yes|no)\)", blk)
        m_at = re.search(r"\(at\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\)", blk)
        props: dict[str, str] = {}
        for pm in re.finditer(r'\(property\s+"([^"]+)"\s+"((?:\\.|[^"\\])*)"', blk):
            props[pm.group(1)] = pm.group(2)
        out.append(
            {
                "lib_id": m_lib.group(1),
                "unit": int(m_unit.group(1)) if m_unit else 1,
                "unit_str": m_unit.group(1) if m_unit else "1",
                "dnp": m_dnp.group(1) if m_dnp else "no",
                "in_bom": m_bom.group(1) if m_bom else "yes",
                "x": float(m_at.group(1)) if m_at else 0.0,
                "y": float(m_at.group(2)) if m_at else 0.0,
                "angle": float(m_at.group(3)) if m_at else 0.0,
                "ref": props.get("Reference", ""),
                "val": props.get("Value", ""),
                "fp": props.get("Footprint", ""),
                "mfr": props.get("Manufacturer_Name", ""),
                "mpn": props.get("Manufacturer_Part_Number", ""),
                "datasheet": props.get("Datasheet", ""),
                "props": props,
                "raw": blk,
            }
        )
    return out


def parse_sch_global_labels(sch_text: str) -> set[str]:
    """Return all ``global_label`` names in a KiCad schematic."""
    body = _strip_lib_symbols(sch_text)
    return {m.group(1) for m in re.finditer(r'\(global_label\s+"((?:\\.|[^"\\])*)"', body)}


def parse_embedded_lib_symbols(sch_text: str) -> dict[str, str]:
    """Extract ``{lib_id: symbol_sexpr}`` from a schematic's ``(lib_symbols ...)`` block."""
    idx = sch_text.find("(lib_symbols")
    if idx < 0:
        return {}
    try:
        end = find_matching_paren(sch_text, idx)
    except ValueError:
        return {}
    inner = sch_text[idx + len("(lib_symbols") : end - 1]
    out: dict[str, str] = {}
    for sym in parse_sexpr_blocks(inner, "symbol"):
        m = re.match(r'\(symbol\s+"([^"]+)"', sym)
        if m:
            out[m.group(1)] = sym
    return out


def parse_sym_lib_symbols(sym_path: Path) -> dict[str, str]:
    """Extract top-level ``{sym_name: symbol_sexpr}`` from a ``.kicad_sym`` library file."""
    txt = sym_path.read_text(encoding="utf-8")
    out: dict[str, str] = {}
    for sym in parse_sexpr_blocks(txt, "symbol"):
        m = re.match(r'\(symbol\s+"([^"]+)"', sym)
        if m and not re.search(r"_\d+_\d+$", m.group(1)):
            out[m.group(1)] = sym
    return out
