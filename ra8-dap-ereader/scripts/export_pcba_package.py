"""Export clean master BOM and cost-optimized JLCPCB / PCBWay PCBA upload files.

Reads ra8-dap-ereader_rev1.kicad_pcb strictly READ-ONLY (never calls SaveBoard).
Generates:
  - exports/ra8-dap-ereader_rev1_bom.csv          (1,162 populated rows, original MPNs, 0 blanks, 0 '?' refs)
  - exports/ra8-dap-ereader_rev1_cpl.csv          (1,162 populated rows, filtered from kicad-cli pos output)
  - exports/pcba/ra8-dap-ereader_rev1_jlcpcb_bom.csv
  - exports/pcba/ra8-dap-ereader_rev1_jlcpcb_cpl.csv
  - exports/pcba/ra8-dap-ereader_rev1_pcbway_bom.csv
  - exports/pcba/ORDERING_GUIDE.md
"""

from __future__ import annotations

import csv
import hashlib
import re
from collections import defaultdict
from pathlib import Path

import sys

import pcbnew

_WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
if str(_WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(_WORKSPACE_ROOT))

from libs.hwcheck.kicad_parse import parse_bom_csv  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PCB_PATH = PROJECT_ROOT / "ra8-dap-ereader_rev1.kicad_pcb"
MASTER_BOM_PATH = PROJECT_ROOT / "exports" / "ra8-dap-ereader_rev1_bom.csv"
PCBA_DIR = PROJECT_ROOT / "exports" / "pcba"
JLC_BOM_PATH = PCBA_DIR / "ra8-dap-ereader_rev1_jlcpcb_bom.csv"
JLC_CPL_PATH = PCBA_DIR / "ra8-dap-ereader_rev1_jlcpcb_cpl.csv"
PCBWAY_BOM_PATH = PCBA_DIR / "ra8-dap-ereader_rev1_pcbway_bom.csv"
GUIDE_PATH = PCBA_DIR / "ORDERING_GUIDE.md"

NON_BOM_PREFIXES = ("TP", "MH", "H", "FID", "G", "REF")
THT_REFS = {"J201", "J303", "J402"}  # Pure THT connectors; hybrid shields handled by SMD/THT notes

# Verified JLCPCB Basic parts (0 extended feeder fee):
# Maps (pkg_short, original_mpn) -> (consolidated_mpn, consolidated_mfg, comment, lcsc_basic_code, tier)
BASIC_SUBS: dict[tuple[str, str], tuple[str, str, str, str, str]] = {
    # 0603 thick-film resistors -> UNI-ROYAL 0603WAF series (Basic)
    ("R_0603_1608Metric", "RC0603JR-070RL"): ("0603WAF0000T5E", "UNI-ROYAL", "0R 1% 0603", "C21189", "JLCPCB/LCSC Basic"),
    ("R_0603_1608Metric", "RC0603FR-070RL"): ("0603WAF0000T5E", "UNI-ROYAL", "0R 1% 0603", "C21189", "JLCPCB/LCSC Basic"),
    ("R_0603_1608Metric", "RC0603FR-0710RL"): ("0603WAF100JT5E", "UNI-ROYAL", "10R 1% 0603", "C22859", "JLCPCB/LCSC Basic"),
    ("R_0603_1608Metric", "RC0603FR-0733RL"): ("0603WAF330JT5E", "UNI-ROYAL", "33R 1% 0603", "C23140", "JLCPCB/LCSC Basic"),
    ("R_0603_1608Metric", "RT0603BRD0733RL"): ("0603WAF330JT5E", "UNI-ROYAL", "33R 1% 0603", "C23140", "JLCPCB/LCSC Basic"),
    ("R_0603_1608Metric", "RC0603FR-07100RL"): ("0603WAF1000T5E", "UNI-ROYAL", "100R 1% 0603", "C22775", "JLCPCB/LCSC Basic"),
    ("R_0603_1608Metric", "RC0603FR-07330RL"): ("0603WAF3300T5E", "UNI-ROYAL", "330R 1% 0603", "C23138", "JLCPCB/LCSC Basic"),
    ("R_0603_1608Metric", "RC0603FR-07470RL"): ("0603WAF4700T5E", "UNI-ROYAL", "470R 1% 0603", "C23179", "JLCPCB/LCSC Basic"),
    ("R_0603_1608Metric", "RC0603FR-071KL"): ("0603WAF1001T5E", "UNI-ROYAL", "1k 1% 0603", "C21190", "JLCPCB/LCSC Basic"),
    ("R_0603_1608Metric", "RC0603FR-072KL"): ("0603WAF2001T5E", "UNI-ROYAL", "2k 1% 0603", "C22975", "JLCPCB/LCSC Basic"),
    ("R_0603_1608Metric", "RC0603FR-072K2L"): ("0603WAF2201T5E", "UNI-ROYAL", "2.2k 1% 0603", "C4190", "JLCPCB/LCSC Basic"),
    ("R_0603_1608Metric", "RC0603FR-073K3L"): ("0603WAF3301T5E", "UNI-ROYAL", "3.3k 1% 0603", "C22978", "JLCPCB/LCSC Basic"),
    ("R_0603_1608Metric", "RC0603FR-074K7L"): ("0603WAF4701T5E", "UNI-ROYAL", "4.7k 1% 0603", "C23162", "JLCPCB/LCSC Basic"),
    ("R_0603_1608Metric", "RC0603FR-0710KL"): ("0603WAF1002T5E", "UNI-ROYAL", "10k 1% 0603", "C25804", "JLCPCB/LCSC Basic"),
    ("R_0603_1608Metric", "RC0603FR-0720KL"): ("0603WAF2002T5E", "UNI-ROYAL", "20k 1% 0603", "C4184", "JLCPCB/LCSC Basic"),
    ("R_0603_1608Metric", "RC0603FR-0722KL"): ("0603WAF2202T5E", "UNI-ROYAL", "22k 1% 0603", "C31850", "JLCPCB/LCSC Basic"),
    ("R_0603_1608Metric", "RC0603FR-0747KL"): ("0603WAF4702T5E", "UNI-ROYAL", "47k 1% 0603", "C25819", "JLCPCB/LCSC Basic"),
    ("R_0603_1608Metric", "RC0603FR-07100KL"): ("0603WAF1003T5E", "UNI-ROYAL", "100k 1% 0603", "C25803", "JLCPCB/LCSC Basic"),
    # 0402 MLCCs -> Samsung (Basic)
    ("C_0402_1005Metric", "C1005X7R1C104K050BC"): ("CL05B104KO5NNNC", "Samsung Electro-Mechanics", "100nF 16V X7R 0402", "C1525", "JLCPCB/LCSC Basic"),
    ("C_0402_1005Metric", "GRM155R71C104KA88D"): ("CL05B104KO5NNNC", "Samsung Electro-Mechanics", "100nF 16V X7R 0402", "C1525", "JLCPCB/LCSC Basic"),
    ("C_0402_1005Metric", "GRM155R61C105KA12D"): ("CL05A105KA5NQNC", "Samsung Electro-Mechanics", "1uF 25V X5R 0402", "C52923", "JLCPCB/LCSC Basic"),
    # 0603 MLCCs -> Samsung (Basic)
    ("C_0603_1608Metric", "C1608X7R1H104K080AA"): ("CL10B104KB8NNNC", "Samsung Electro-Mechanics", "100nF 50V X7R 0603", "C1591", "JLCPCB/LCSC Basic"),
    ("C_0603_1608Metric", "GRM188R71C104KA01D"): ("CL10B104KB8NNNC", "Samsung Electro-Mechanics", "100nF 50V X7R 0603", "C1591", "JLCPCB/LCSC Basic"),
    ("C_0603_1608Metric", "GRM188R71H104KA93D"): ("CL10B104KB8NNNC", "Samsung Electro-Mechanics", "100nF 50V X7R 0603", "C1591", "JLCPCB/LCSC Basic"),
    ("C_0603_1608Metric", "GRM188R71E104KA01D"): ("CL10B104KB8NNNC", "Samsung Electro-Mechanics", "100nF 50V X7R 0603", "C1591", "JLCPCB/LCSC Basic"),
    ("C_0603_1608Metric", "C0603C104K3RACTU"): ("CL10B104KB8NNNC", "Samsung Electro-Mechanics", "100nF 50V X7R 0603", "C1591", "JLCPCB/LCSC Basic"),
    ("C_0603_1608Metric", "C1608X7R1C104K080AA"): ("CL10B104KB8NNNC", "Samsung Electro-Mechanics", "100nF 50V X7R 0603", "C1591", "JLCPCB/LCSC Basic"),
    ("C_0603_1608Metric", "GRM188R71A474KA61D"): ("CL10B474KA8NNNC", "Samsung Electro-Mechanics", "470nF 25V X7R 0603", "C1623", "JLCPCB/LCSC Basic"),
    ("C_0603_1608Metric", "GRM188R61A105KA61D"): ("CL10A105KB8NNNC", "Samsung Electro-Mechanics", "1uF 50V X5R 0603", "C15849", "JLCPCB/LCSC Basic"),
    ("C_0603_1608Metric", "GRM188R61C475KAAJD"): ("CL10A475KO8NNNC", "Samsung Electro-Mechanics", "4.7uF 16V X5R 0603", "C19666", "JLCPCB/LCSC Basic"),
    ("C_0603_1608Metric", "GRM188R61A106KE69D"): ("CL10A106KP8NNNC", "Samsung Electro-Mechanics", "10uF 10V X5R 0603", "C19702", "JLCPCB/LCSC Basic"),
    ("C_0603_1608Metric", "C1608X5R1A106M080AC"): ("CL10A106KP8NNNC", "Samsung Electro-Mechanics", "10uF 10V X5R 0603", "C19702", "JLCPCB/LCSC Basic"),
    # 0805 MLCCs -> Samsung (Basic)
    ("C_0805_2012Metric", "C2012X7R1E105K125AB"): ("CL21B105KBFNNNE", "Samsung Electro-Mechanics", "1uF 50V X7R 0805", "C28323", "JLCPCB/LCSC Basic"),
    ("C_0805_2012Metric", "GRM21BR61E106KA73L"): ("CL21A106KAYNNNE", "Samsung Electro-Mechanics", "10uF 25V X5R 0805", "C15850", "JLCPCB/LCSC Basic"),
    ("C_0805_2012Metric", "GRM21BR61C106KE15L"): ("CL21A106KAYNNNE", "Samsung Electro-Mechanics", "10uF 25V X5R 0805", "C15850", "JLCPCB/LCSC Basic"),
}

# Exact MPN consolidations where LCSC C-number is intentionally left blank (auto-matched on upload)
EXACT_CONSOLIDATIONS: dict[tuple[str, str], tuple[str, str, str, str]] = {
    ("R_0603_1608Metric", "RC0603FR-0722RL"): ("0603WAF220JT5E", "UNI-ROYAL", "22R 1% 0603", "LCSC / JLCPCB Extended (verify Basic in portal)"),
    ("R_0603_1608Metric", "RC0603FR-071ML"): ("0603WAF1004T5E", "UNI-ROYAL", "1M 1% 0603", "LCSC / JLCPCB Extended (verify Basic in portal)"),
    ("R_0603_1608Metric", "RC0603FR-0733KL"): ("0603WAF3302T5E", "UNI-ROYAL", "33k 1% 0603", "LCSC / JLCPCB Extended (verify Basic in portal)"),
    ("R_0603_1608Metric", "RC0603FR-0712KL"): ("0603WAF1202T5E", "UNI-ROYAL", "12k 1% 0603", "LCSC / JLCPCB Extended (verify Basic in portal)"),
    ("R_0603_1608Metric", "RC0603FR-07200KL"): ("0603WAF2003T5E", "UNI-ROYAL", "200k 1% 0603", "LCSC / JLCPCB Extended (verify Basic in portal)"),
    ("R_0603_1608Metric", "RC0603FR-07220KL"): ("0603WAF2203T5E", "UNI-ROYAL", "220k 1% 0603", "LCSC / JLCPCB Extended (verify Basic in portal)"),
    ("R_0603_1608Metric", "RC0603FR-07470KL"): ("0603WAF4703T5E", "UNI-ROYAL", "470k 1% 0603", "LCSC / JLCPCB Extended (verify Basic in portal)"),
    ("R_0603_1608Metric", "RC0603FR-07270RL"): ("0603WAF2700T5E", "UNI-ROYAL", "270R 1% 0603", "LCSC / JLCPCB Extended (verify Basic in portal)"),
    ("R_0603_1608Metric", "RC0603FR-074R7L"): ("0603WAF470KT5E", "UNI-ROYAL", "4.7R 1% 0603", "LCSC / JLCPCB Extended (verify Basic in portal)"),
    ("R_0603_1608Metric", "RC0603FR-074M7L"): ("0603WAF4704T5E", "UNI-ROYAL", "4.7M 1% 0603", "LCSC / JLCPCB Extended (verify Basic in portal)"),
    ("C_0603_1608Metric", "C1608X7R1H103K080AA"): ("CL10B103KB8NNNC", "Samsung Electro-Mechanics", "10nF 50V X7R 0603", "LCSC / JLCPCB Extended (verify Basic in portal)"),
    ("C_0603_1608Metric", "GRM188R71H103KA01D"): ("CL10B103KB8NNNC", "Samsung Electro-Mechanics", "10nF 50V X7R 0603", "LCSC / JLCPCB Extended (verify Basic in portal)"),
    ("C_0603_1608Metric", "CL10B224KB8NNNC"): ("C1608X7R1H224K080AB", "TDK", "220nF 50V X7R 0603", "LCSC / DigiKey / Mouser"),
    ("C_1210_3225Metric", "CL32B226MOJNNNE"): ("CL32B226KAJNNNE", "Samsung Electro-Mechanics", "22uF 25V X7R 1210", "DigiKey / Mouser / LCSC (16V->25V upgrade)"),
    ("R_0603_1608Metric", "RT0603BRD07200KL"): ("TNPW0603200KBEEA", "Vishay", "200k 0.1% 25ppm 0603", "DigiKey / Mouser (0.1% thin-film kept)"),
}

# Strict guard: these original MPN patterns must NEVER be replaced (except the 2 explicitly noted)
ALLOWED_EXACT_EXCEPTIONS = {"RT0603BRD0733RL", "RT0603BRD07200KL"}
PROTECTED_SUBSTRINGS = (
    "TNPW0603",
    "RG1608",
    "RT0603B",
    "5GACTU",
    "NP0",
    "C0G",
    "5C1H",
    "PMR10",
    "PMR18",
    "WSLP",
    "CRCW080522R0",
    "CSR1206",
    "ERA-6A",
    "NCP18XH",
    "X7R2A103",
    # Never downgrade X7R audio/signal/reference caps to X5R
    "C1608X7R1E105K080AB",
    "C2012X7R1C106K125AC",
)


def natural_ref_key(ref: str) -> tuple[str, int, str]:
    m = re.match(r"^([A-Za-z]+)(\d+)(.*)$", ref)
    if m:
        return (m.group(1), int(m.group(2)), m.group(3))
    return (ref, 0, "")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def classify_channel(ref: str, mpn: str, mfg: str, lcsc: str) -> tuple[str, str]:
    if lcsc:
        return ("JLCPCB/LCSC Basic", "$0 extended feeder fee")
    if mpn == "NBA1-24-001":
        return ("JDM Direct / Pentaconn (J402)", "Not on DigiKey/Mouser; consign or order via Pentaconn shop / Sengoku (~$19)")
    if mpn == "FSC-BT1058":
        return ("Feasycom Direct (U405)", "Order direct from Feasycom / BCD Atlantik (~$14) or consign")
    if mpn == "ZDSD64GLGEAG-R":
        return ("LCSC / Zetta (U108)", "8GB SD NAND LGA-8; confirm live LCSC stock before release")
    if "XGL4020" in mpn or "XGL4030" in mpn:
        return ("Coilcraft Direct (L1/L300/L304/L400/L405/L407-L409)", "Order direct from Coilcraft or verify distributor stock; note L407/L408 XGL4030 height (+1.0 mm)")
    if any(k in mpn for k in ("R7KA8P1KFLCAC", "IS42S16320F", "IS25LX512M", "ES9039Q2M", "XU316-1024", "BUF634AIDDAR", "LT8582", "LT3042", "LT3045", "LT3094", "OPA1612", "OPA1622", "OPA1656", "G6K-2F-Y", "AQY212GSX", "MAX17261", "LTC2954", "BQ25798", "TPS25751")):
        return ("DigiKey / Mouser", "High-value IC/relay; X-ray required for BGA/QFN/DFN")
    if mfg.upper() == "UNI-ROYAL":
        return ("LCSC / JLCPCB Extended (verify Basic in portal)", "Consolidated UNI-ROYAL 0603 value")
    return ("DigiKey / Mouser", "Standard catalog part (or match LCSC equivalent in JLCPCB portal)")


def main() -> None:
    pcb_sha_before = sha256_file(PCB_PATH)

    # Load existing master BOM strictly as fallback for full Lib:Footprint / Manufacturer_Name
    fallback_by_ref: dict[str, dict[str, str]] = {}
    if MASTER_BOM_PATH.is_file():
        for row in parse_bom_csv(MASTER_BOM_PATH):
                clean_ref = row["Reference"].strip().rstrip("?")
                fallback_by_ref[clean_ref] = {
                    "Footprint": row.get("Footprint", "").strip(),
                    "Manufacturer_Name": row.get("Manufacturer_Name", "").strip(),
                    "Manufacturer_Part_Number": row.get("Manufacturer_Part_Number", "").strip(),
                    "Value": row.get("Value", "").strip(),
                }

    # Explicit metadata for the 9 SD NAND parts missing from the legacy BOM CSV
    sd_nand_meta = {
        "U108": ("Zetta", "ZDSD64GLGEAG-R", "Package_LGA:LGA-8_8x6.2mm_P1.27mm"),
        "R164": ("YAGEO", "RT0603BRD0733RL", "Resistor_SMD:R_0603_1608Metric"),
        "R165": ("YAGEO", "RC0603FR-0747KL", "Resistor_SMD:R_0603_1608Metric"),
        "R166": ("YAGEO", "RC0603FR-0747KL", "Resistor_SMD:R_0603_1608Metric"),
        "R167": ("YAGEO", "RC0603FR-0747KL", "Resistor_SMD:R_0603_1608Metric"),
        "R168": ("YAGEO", "RC0603FR-0747KL", "Resistor_SMD:R_0603_1608Metric"),
        "R169": ("YAGEO", "RC0603FR-0747KL", "Resistor_SMD:R_0603_1608Metric"),
        "C146": ("TDK", "C1608X7R1C104K080AA", "Capacitor_SMD:C_0603_1608Metric"),
        "C147": ("TDK", "C1608X5R1A106M080AC", "Capacitor_SMD:C_0603_1608Metric"),
    }

    board = pcbnew.LoadBoard(str(PCB_PATH))
    items: list[dict[str, object]] = []
    excluded_dnp: list[str] = []

    for fp in board.GetFootprints():
        ref = fp.GetReference().strip()
        if ref.startswith(NON_BOM_PREFIXES):
            continue
        val = fp.GetValue().strip()
        if fp.IsDNP() or "DNP" in val.upper():
            excluded_dnp.append(ref)
            continue

        fpid = fp.GetFPID()
        lib_nick = str(fpid.GetLibNickname())
        fp_name = str(fpid.GetLibItemName())
        full_fp = f"{lib_nick}:{fp_name}" if lib_nick else fp_name

        fb = fallback_by_ref.get(ref, {})
        if not lib_nick and fb.get("Footprint"):
            full_fp = fb["Footprint"]

        mfg = fp.GetFieldText("Manufacturer_Name").strip() if fp.HasField("Manufacturer_Name") else ""
        if not mfg:
            mfg = fb.get("Manufacturer_Name", "")
        mpn = fp.GetFieldText("Manufacturer_Part_Number").strip() if fp.HasField("Manufacturer_Part_Number") else ""
        if not mpn and fp.HasField("MPN"):
            mpn = fp.GetFieldText("MPN").strip()
        if not mpn:
            mpn = fb.get("Manufacturer_Part_Number", "")

        if ref in sd_nand_meta:
            smfg, smpn, sfp = sd_nand_meta[ref]
            mfg = mfg or smfg
            mpn = mpn or smpn
            full_fp = sfp if not lib_nick else full_fp

        # If existing fallback has canonical full footprint matching the same item name, prefer it
        if fb.get("Footprint") and fb["Footprint"].split(":")[-1] == fp_name:
            full_fp = fb["Footprint"]

        if not mfg:
            raise RuntimeError(f"Missing Manufacturer_Name for {ref} ({val}, {mpn})")
        if not mpn:
            raise RuntimeError(f"Missing Manufacturer_Part_Number for {ref} ({val})")
        if ":" not in full_fp:
            raise RuntimeError(f"Missing library prefix in Footprint for {ref}: {full_fp!r}")

        pos = fp.GetPosition()
        x_mm = pos.x / 1_000_000.0
        y_mm = pos.y / 1_000_000.0
        rot_deg = fp.GetOrientationDegrees() % 360.0
        side = "Bottom" if fp.GetLayer() == pcbnew.B_Cu else "Top"

        items.append({
            "ref": ref,
            "val": val,
            "pkg_short": fp_name,
            "full_fp": full_fp,
            "mfg": mfg,
            "mpn": mpn,
            "x_mm": x_mm,
            "y_mm": y_mm,
            "rot": rot_deg,
            "side": side,
            "mount_type": "THT" if ref in THT_REFS else "SMD",
        })

    items.sort(key=lambda d: natural_ref_key(str(d["ref"])))
    assert len(items) == 1162, f"Expected 1,162 populated parts, got {len(items)}"
    assert not any("?" in str(d["ref"]) for d in items), "Found '?' in cleaned Reference!"
    assert sorted(excluded_dnp) == sorted(["R235B", "R250", "R258", "R259", "R260", "R262"]), f"Unexpected DNP list: {excluded_dnp}"

    # 1. Write refreshed master BOM (original MPNs preserved for CI parity)
    with MASTER_BOM_PATH.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Reference", "Value", "Footprint", "Manufacturer_Name", "Manufacturer_Part_Number", "QUANTITY"])
        for d in items:
            w.writerow([d["ref"], d["val"], d["full_fp"], d["mfg"], d["mpn"], 1])

    # 2. Apply cost-saving consolidations ONLY to PCBA export files
    PCBA_DIR.mkdir(parents=True, exist_ok=True)
    orig_mpns = {str(d["mpn"]) for d in items}
    orig_rc_mpns = {
        str(d["mpn"]) for d in items
        if re.match(r"^[RC]\d", str(d["ref"]))
    }

    groups: dict[tuple[str, str, str], list[dict[str, object]]] = defaultdict(list)
    group_meta: dict[tuple[str, str, str], tuple[str, str]] = {}
    basic_qty = 0
    sub_count = 0
    exact_consol_count = 0

    for d in items:
        ref = str(d["ref"])
        pkg = str(d["pkg_short"])
        orig_mpn = str(d["mpn"])
        orig_mfg = str(d["mfg"])
        orig_val = str(d["val"])
        key = (pkg, orig_mpn)

        if key in BASIC_SUBS:
            # Verify DO-NOT-TOUCH safety
            if orig_mpn not in ALLOWED_EXACT_EXCEPTIONS:
                for pat in PROTECTED_SUBSTRINGS:
                    assert pat not in orig_mpn, f"Protected MPN touched by BASIC_SUBS: {ref} {orig_mpn} (pat={pat})"
            c_mpn, c_mfg, c_comment, lcsc, _tier = BASIC_SUBS[key]
            basic_qty += 1
            sub_count += 1
            is_canonical = True
        elif key in EXACT_CONSOLIDATIONS:
            if orig_mpn not in ALLOWED_EXACT_EXCEPTIONS:
                for pat in PROTECTED_SUBSTRINGS:
                    assert pat not in orig_mpn, f"Protected MPN touched by EXACT_CONSOLIDATIONS: {ref} {orig_mpn} (pat={pat})"
            c_mpn, c_mfg, c_comment, _tier = EXACT_CONSOLIDATIONS[key]
            lcsc = ""
            exact_consol_count += 1
            is_canonical = True
        else:
            c_mpn = orig_mpn
            c_mfg = orig_mfg
            c_comment = f"{orig_val} ({orig_mpn})" if orig_val != orig_mpn else orig_mpn
            lcsc = ""
            is_canonical = False

        gkey = (c_mpn, pkg, lcsc)
        groups[gkey].append(d)
        if gkey not in group_meta or is_canonical:
            group_meta[gkey] = (c_mfg, c_comment)

    sorted_groups = sorted(
        groups.items(),
        key=lambda kv: (0 if kv[0][2] else 1, -len(kv[1]), kv[0][0]),
    )

    new_mpns = {k[0] for k in groups}
    basic_lines = sum(1 for k in groups if k[2])
    new_rc_mpns = {
        k[0] for k, ds in groups.items()
        if any(re.match(r"^[RC]\d", str(d["ref"])) for d in ds)
    }

    # Check if any protected part was accidentally altered
    for d in items:
        orig_mpn = str(d["mpn"])
        if orig_mpn in ALLOWED_EXACT_EXCEPTIONS:
            continue
        if any(pat in orig_mpn for pat in PROTECTED_SUBSTRINGS):
            assert (str(d["pkg_short"]), orig_mpn) not in BASIC_SUBS
            assert (str(d["pkg_short"]), orig_mpn) not in EXACT_CONSOLIDATIONS

    # 2a. Write JLCPCB BOM
    jlc_refs: list[str] = []
    with JLC_BOM_PATH.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for (c_mpn, pkg, lcsc), ds in sorted_groups:
            c_mfg, c_comment = group_meta[(c_mpn, pkg, lcsc)]
            refs = sorted((str(d["ref"]) for d in ds), key=natural_ref_key)
            jlc_refs.extend(refs)
            w.writerow([c_comment, ",".join(refs), pkg, lcsc])

    # 2b. Filter Master CPL and write JLCPCB CPL using official kicad-cli pos output
    #     (Cartesian -Y & exact bottom rotations). Filters out DNP resistors, TP*, and MH*
    #     so both Master CPL and JLCPCB CPL contain strictly the 1,162 populated parts.
    kcli_cpl_path = PROJECT_ROOT / "exports" / "ra8-dap-ereader_rev1_cpl.csv"
    kcli_cpl: dict[str, dict[str, str]] = {}
    master_cpl_fieldnames = ["Ref", "Val", "Package", "PosX", "PosY", "Rot", "Side"]
    with kcli_cpl_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames:
            master_cpl_fieldnames = list(reader.fieldnames)
        for row in reader:
            kcli_cpl[row["Ref"].strip()] = row
    dropped_cpl_refs = sorted(set(kcli_cpl) - {str(d["ref"]) for d in items})
    filtered_master_rows: list[dict[str, str]] = []
    cpl_refs: list[str] = []
    with JLC_CPL_PATH.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for d in items:
            ref = str(d["ref"])
            assert ref in kcli_cpl, f"Missing {ref} in kicad-cli CPL {kcli_cpl_path}"
            kr = kcli_cpl[ref]
            filtered_master_rows.append(kr)
            cpl_refs.append(ref)
            w.writerow([
                ref,
                f"{float(kr['PosX']):.4f}mm",
                f"{float(kr['PosY']):.4f}mm",
                "Bottom" if kr["Side"].strip().lower() == "bottom" else "Top",
                f"{float(kr['Rot']) % 360.0:.1f}",
            ])
    with kcli_cpl_path.open("w", encoding="utf-8", newline="") as f:
        mw = csv.DictWriter(f, fieldnames=master_cpl_fieldnames)
        mw.writeheader()
        for kr in filtered_master_rows:
            mw.writerow(kr)
    # Guard: zero DNP, TP*, or MH* leakage in either CPL
    dnp_set = set(excluded_dnp)
    for label, refs_chk in (("Master CPL", [r["Ref"].strip() for r in filtered_master_rows]), ("JLCPCB CPL", cpl_refs)):
        bad_dnp = [r for r in refs_chk if r in dnp_set]
        bad_nonbom = [r for r in refs_chk if r.startswith(NON_BOM_PREFIXES)]
        assert not bad_dnp, f"{label} leaked DNP refs: {bad_dnp}"
        assert not bad_nonbom, f"{label} leaked non-BOM refs: {bad_nonbom[:10]}"

    # 2c. Write PCBWay Turnkey BOM
    pcbway_refs: list[str] = []
    with PCBWAY_BOM_PATH.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Item #", "Designator", "Qty", "Manufacturer", "MPN", "Description", "Package", "Type", "Sourcing_Channel", "Notes"])
        for idx, ((c_mpn, pkg, lcsc), ds) in enumerate(sorted_groups, start=1):
            c_mfg, c_comment = group_meta[(c_mpn, pkg, lcsc)]
            refs = sorted((str(d["ref"]) for d in ds), key=natural_ref_key)
            pcbway_refs.extend(refs)
            mtype = "THT" if all(d["mount_type"] == "THT" for d in ds) else "SMD"
            channel, note = classify_channel(refs[0], c_mpn, c_mfg, lcsc)
            w.writerow([idx, ",".join(refs), len(refs), c_mfg, c_mpn, c_comment, pkg, mtype, channel, note])

    # Assert 1-to-1 Designator parity across all three PCBA files and master BOM
    master_refs = sorted(str(d["ref"]) for d in items)
    assert sorted(jlc_refs) == master_refs and len(jlc_refs) == 1162
    assert sorted(cpl_refs) == master_refs and len(cpl_refs) == 1162
    assert sorted(pcbway_refs) == master_refs and len(pcbway_refs) == 1162

    # Compute exact estimated feeder-fee savings
    lines_eliminated = len(orig_mpns) - len(new_mpns)
    zero_fee_lines = basic_lines
    saved_low = (lines_eliminated + zero_fee_lines) * 1.50
    saved_high = (lines_eliminated + zero_fee_lines) * 3.00

    # Check board SHA unchanged
    pcb_sha_after = sha256_file(PCB_PATH)
    assert pcb_sha_before == pcb_sha_after, "PCB file hash changed unexpectedly!"

    # 3. Write ORDERING_GUIDE.md
    top_cnt = sum(1 for d in items if d["side"] == "Top")
    bot_cnt = sum(1 for d in items if d["side"] == "Bottom")
    guide = f"""# ra8-dap-ereader Rev 1.0 — PCBA Ordering & Cost-Optimization Guide

Generated from `ra8-dap-ereader_rev1.kicad_pcb` (read-only; SHA256 `{pcb_sha_after}`) with zero copper or routing changes.

## 1. Cost-Saving Consolidation Summary

| Metric | Before (Original PCB MPNs) | After (Consolidated PCBA BOM) | Delta |
| --- | ---: | ---: | ---: |
| **Populated placements** | {len(items)} ({top_cnt} Top / {bot_cnt} Bottom) | {len(items)} ({top_cnt} Top / {bot_cnt} Bottom) | `0` (exact 1:1 parity) |
| **Unique MPNs (all parts)** | {len(orig_mpns)} | {len(new_mpns)} | **-{lines_eliminated} unique lines** |
| **Unique R/C passive MPNs** | {len(orig_rc_mpns)} | {len(new_rc_mpns)} | **-{len(orig_rc_mpns) - len(new_rc_mpns)} passive lines** |
| **JLCPCB Basic parts (`$0` feeder fee)** | 0 mapped | **{zero_fee_lines} unique lines ({basic_qty} placements)** | **+{zero_fee_lines} `$0`-fee lines** |
| **Additional exact UNI-ROYAL/Samsung consolidations** | — | {exact_consol_count} placements | Deduplicated duplicate SKUs |
| **Estimated JLCPCB feeder-fee savings** | — | **`${saved_low:.0f}–${saved_high:.0f}`** | At `$1.50–$3.00` per extended line |

### Protected Parts (Zero Substitutions Applied)
- All `0.1%` precision thin-film resistors (`TNPW0603*`, `RG1608*`, `RT0603B*` — except `R164` 33R SD clock moved to Basic `0603WAF330JT5E` and `RT0603BRD07200KL` upgraded to `TNPW0603200KBEEA`).
- All `C0G`/`NP0` capacitors (`*5C*`, `*NP0*`, `*C0G*`, `*5GACTU*`).
- All audio signal-path & reference `X7R` capacitors: `18× C1608X7R1E105K080AB` (`1 µF 25V X7R`, including `C491/C492` `MIC_MEMS_P/N`, `C495/C496` `ADC_IN1P/M`, `C439..C442`, `C470..C473`, `C497/C498`) and `6× C2012X7R1C106K125AC` (`10 µF 16V X7R`, `C339/C340/C345/C351/C352/C358`) are kept strictly **`X7R`** (never downgraded to `X5R`).
- All `50V`/`100V` `1206`/`1210` MLCCs, `10nF 100V`, high-power/current-sense resistors (`PMR10*`, `PMR18*`, `WSLP*`, `CRCW080522R0FKEAHP`, `CSR1206*`, `ERA-6A*`), and `NCP18XH103F03RB` NTC.
- All active ICs, diodes, MOSFETs, inductors, relays, crystals, connectors, and wireless modules.
- All `6` DNP parts are excluded (`R235B`, `R250`, `R258`, `R259`, `R260`, `R262`).

## 2. Files to Upload

- **Gerbers & Drills (both fabs):** `exports/ra8-dap-ereader_rev1_gerbers.zip` (29 files incl. `FAB_NOTES.txt`)
- **For JLCPCB:**
  - BOM: `exports/pcba/ra8-dap-ereader_rev1_jlcpcb_bom.csv`
  - CPL: `exports/pcba/ra8-dap-ereader_rev1_jlcpcb_cpl.csv`
- **For PCBWay:**
  - BOM: `exports/pcba/ra8-dap-ereader_rev1_pcbway_bom.csv`
  - CPL: `exports/pcba/ra8-dap-ereader_rev1_jlcpcb_cpl.csv` (standard `Designator, Mid X, Mid Y, Layer, Rotation` format)

## 3. PCB Spec Selections (Must Match `FAB_NOTES.txt`)
- Layers: **16** (`JLC16161H-3313` or equivalent `1.6 mm` stackup, `1 oz` outer / `0.5 oz` inner)
- Dimensions: **`112.0 × 154.0 mm`**
- Surface Finish: **ENIG (`2 µin Au`)**
- Via Process: **IPC-4761 Type VII POFV** (resin-filled & copper-capped via-in-pad; free on 6–20L at JLCPCB)
- Impedance Control: **Yes** (`In2/In3`: `100 Ω` MIPI CSI-2, `90 Ω` USB HS)
- Assembly: **Double-sided Standard PCBA**, **X-ray inspection required** (`U1` BGA-289, `U100` BGA-54, `U101` BGA-24, `U310` DSBGA-6, plus 34 QFN/DFN/LGA packages)

## 4. Specialty Parts to Check Before Ordering
1. **`NBA1-24-001` (`J402`, Pentaconn 4.4 mm jack):** Not on DigiKey/Mouser. Order direct from Pentaconn shop / Sengoku and either consign or hand-solder locally.
2. **`FSC-BT1058` (`U405`, BT 5.3 / LE Audio module):** Order direct from Feasycom / BCD Atlantik and consign (or request PCBWay turnkey sourcing).
3. **`ZDSD64GLGEAG-R` (`U108`, 8 GB SD NAND LGA-8):** Not on DigiKey/Mouser; check live LCSC stock before releasing the build.
4. **Coilcraft Inductors (`XGL4020*` / `XGL4030*` on `L1`, `L300`, `L304`, `L400`, `L405`, `L407–L409`):** Order direct from Coilcraft if DigiKey/LCSC is short. Note `L407`/`L408` (`XGL4030-682MEC`) are `3.0 mm` tall (+1.0 mm Z-clearance vs `XGL4020`).

## 5. Mandatory Pre-Checkout Checks
- **JLCPCB Reel Rotation Offsets (Action Required):** `exports/pcba/ra8-dap-ereader_rev1_jlcpcb_cpl.csv` exports **raw KiCad placement angles (`0°` JLCPCB tape-and-reel offset deltas applied)**. Before checkout, inspect EVERY polarized / asymmetric part in the interactive **JLCPCB 3D placement / rotation viewer** and rotate any part whose LCSC tape-and-reel zero-angle differs from KiCad (typically `90°`, `180°`, or `270°` on `SOT-23`, `SOT-23-5/6`, `SOIC`, `VSSOP`/`MSOP`, `QFN`/`DFN`/`UQFN`/`VQFN`, `BGA`/`LGA`, diodes/LEDs, and `USB-C` receptacles).
  - Double-check pin-1 orientation on `U1` (BGA-289), `U100` (BGA-54), `U101` (BGA-24), `U310` (DSBGA-6), `U400` (XU316), `U415` (ES9039Q2M), `U213` (BQ25798), `U437` (LT8582), `U108` (SD NAND LGA-8), `U429..U436` (BUF634AIDDAR), `U459` (SOT-23-5), all diodes/LEDs, and `J200`/`J200B` USB-C receptacles.
- Confirm both `exports/ra8-dap-ereader_rev1_cpl.csv` and `exports/pcba/ra8-dap-ereader_rev1_jlcpcb_cpl.csv` show exact `1,162` rows (`0` DNP resistors, `0` `TP*` test points, `0` `MH*` mounting holes).
- Verify any blank `LCSC Part #` rows in JLCPCB's parts matcher: switch to **Basic** whenever the exact same value/rating/package is offered in Basic (especially the 10 UNI-ROYAL `0603WAF*` and 2 Samsung `CL10B103*` lines left blank here so no unverified C-number is guessed). Do **not** substitute `X5R` for the protected `X7R` audio/signal capacitors.
- For **1–5 prototype units**, PCBWay Full Turnkey is typically easiest (single invoice, human CAM team orders DigiKey/Mouser parts for you). For **lower cost**, JLCPCB + Parts Manager Global Sourcing works well if you do not mind pre-ordering out-of-library parts and waiting 9–15 business days for them to arrive at JLCPCB's warehouse.
"""
    GUIDE_PATH.write_text(guide, encoding="utf-8")

    # Summary print
    print(f"PCB_SHA256_UNCHANGED={pcb_sha_after}")
    print(f"MASTER_BOM={MASTER_BOM_PATH} rows={len(items)} dnp_excluded={len(excluded_dnp)}")
    print(f"JLC_BOM={JLC_BOM_PATH} lines={len(sorted_groups)} placements={len(jlc_refs)}")
    print(f"JLC_CPL={JLC_CPL_PATH} rows={len(cpl_refs)} (Top={top_cnt}, Bottom={bot_cnt})")
    print(f"MASTER_CPL={kcli_cpl_path} rows={len(filtered_master_rows)} dropped={len(dropped_cpl_refs)}")
    print(f"PCBWAY_BOM={PCBWAY_BOM_PATH} lines={len(sorted_groups)} placements={len(pcbway_refs)}")
    print(f"UNIQUE_MPNS: {len(orig_mpns)} -> {len(new_mpns)} (delta=-{lines_eliminated})")
    print(f"UNIQUE_RC_MPNS: {len(orig_rc_mpns)} -> {len(new_rc_mpns)} (delta=-{len(orig_rc_mpns) - len(new_rc_mpns)})")
    print(f"JLCPCB_BASIC_MAPPED: {zero_fee_lines} unique lines covering {basic_qty} placements ($0 feeder fee)")
    print(f"EXACT_CONSOLIDATIONS: {exact_consol_count} placements")
    print(f"EST_FEEDER_FEE_SAVINGS_USD: ${saved_low:.0f} - ${saved_high:.0f}")


if __name__ == "__main__":
    main()
