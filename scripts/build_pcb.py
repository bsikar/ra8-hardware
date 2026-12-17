#!/usr/bin/env python3
"""Deterministic JLCPCB JLC08161H-3313 8-Layer POFV PCB builder & DFM legalizer.

Builds ereader/ereader_rev1.kicad_pcb, ereader/ereader_rev1.kicad_pro rules,
and ereader/ereader_rev1.kicad_dru directly from exports/ereader_rev1_netlist.xml
with domain-first placement tightening, disjoint In6.Cu power islands, and local
F.Cu/B.Cu high-current/switching copper pours (zero FreeRouting).
Run with KiCad 10 Python:
    ~/AppData/Local/Programs/KiCad/10.0/bin/python.exe scripts/build_pcb.py
"""

from __future__ import annotations

import json
import math
import pathlib
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict

import pcbnew


REPO = pathlib.Path(__file__).resolve().parents[1]
NETLIST_XML = REPO / "exports" / "ereader_rev1_netlist.xml"
P5_REF_PCB = REPO / ".swarm_work" / "p5_pcb" / "ereader" / "ereader_rev1.kicad_pcb"
OUT_PCB = REPO / "ereader" / "ereader_rev1.kicad_pcb"
OUT_PRO = REPO / "ereader" / "ereader_rev1.kicad_pro"
OUT_DRU = REPO / "ereader" / "ereader_rev1.kicad_dru"

LOCAL_FP_DIR = REPO / "libs" / "footprints"
SYS_FP_DIR = pathlib.Path.home() / "AppData/Local/Programs/KiCad/10.0/share/kicad/footprints"

BOARD_W = 112.0
BOARD_H = 154.0
CORNER_R = 2.0

# Exact JLCPCB JLC08161H-3313 8-layer 1.60mm stackup S-expression
JLC08161H_STACKUP = """\t\t(stackup
\t\t\t(layer "F.SilkS" (type "Top Silk Screen"))
\t\t\t(layer "F.Paste" (type "Top Solder Paste"))
\t\t\t(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))
\t\t\t(layer "F.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "dielectric 1" (type "prepreg") (thickness 0.1) (material "FR4") (epsilon_r 4.1) (loss_tangent 0.02))
\t\t\t(layer "In1.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 2" (type "core") (thickness 0.15) (material "FR4") (epsilon_r 4.4) (loss_tangent 0.02))
\t\t\t(layer "In2.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 3" (type "prepreg") (thickness 0.145) (material "FR4") (epsilon_r 4.1) (loss_tangent 0.02))
\t\t\t(layer "In3.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 4" (type "core") (thickness 0.7) (material "FR4") (epsilon_r 4.4) (loss_tangent 0.02))
\t\t\t(layer "In4.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 5" (type "prepreg") (thickness 0.145) (material "FR4") (epsilon_r 4.1) (loss_tangent 0.02))
\t\t\t(layer "In5.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 6" (type "core") (thickness 0.15) (material "FR4") (epsilon_r 4.4) (loss_tangent 0.02))
\t\t\t(layer "In6.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 7" (type "prepreg") (thickness 0.1) (material "FR4") (epsilon_r 4.1) (loss_tangent 0.02))
\t\t\t(layer "B.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))
\t\t\t(layer "B.Paste" (type "Bottom Solder Paste"))
\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen"))
\t\t\t(copper_finish "ENIG")
\t\t\t(dielectric_constraints yes)
\t\t)"""

# Mechanically & electrically locked Floorplan V2 placements: ref -> (x_mm, y_mm, rot_deg, side)
# 6 clean architectural zones on a 0.5 mm grid with dedicated routing highways (zero P5 spiral scatter)
LOCKED_PLACEMENTS: dict[str, tuple[float, float, float, str]] = {
    # 1. External IO, RF Modules & Edge Buttons (V2.7 Mechanical Envelope Locked)
    "J200":  (14.0, 148.0, 0.0, "F"),      # Bottom USB-C Port A
    "J200B": (34.0, 148.0, 0.0, "F"),      # Bottom USB-C Port B (V2.7)
    "J401":  (76.0, 152.0, 90.0, "F"),     # Bottom 3.5mm CTIA TRRS (SJ-43516-SMT-TR, barrel faces +Y)
    "J402":  (96.0, 150.4, 180.0, "F"),    # Bottom 4.4mm Pentaconn
    "J100":  (10.5, 58.0, -90.0, "F"),     # +X_cad flush-bay microSD
    "J201":  (6.0, 113.5, 0.0, "F"),       # 2S LiPo JST-XH
    "J300":  (38.5, 4.8, 0.0, "F"),        # EPD 34-pin FPC
    "J301":  (54.5, 4.8, 0.0, "F"),        # Touch 10-pin FPC
    "J302":  (64.5, 4.8, 0.0, "F"),        # Frontlight 6-pin FPC
    "U309":  (17.5, 14.5, 0.0, "F"),       # ESP32-C6-WROOM-1-N8
    "U405":  (93.0, 20.8, 0.0, "F"),       # FSC-BT1058
    "SW300": (2.25, 79.0, -90.0, "F"),
    "SW301": (2.25, 85.5, -90.0, "F"),
    "SW302": (2.25, 92.0, -90.0, "F"),
    "SW303": (2.25, 98.5, -90.0, "F"),
    "SW304": (2.25, 105.0, -90.0, "F"),
    "SW305": (2.25, 138.5, -90.0, "F"),
    "D307":  (5.8, 79.0, 0.0, "B"),       # ESD441DPYR (0.40mm H on B.Cu behind SW300)
    "D308":  (5.8, 85.5, 0.0, "B"),
    "D309":  (5.8, 92.0, 0.0, "B"),
    "D310":  (5.8, 98.5, 0.0, "B"),
    "D311":  (5.8, 105.0, 0.0, "B"),
    "D312":  (8.5, 71.0, 0.0, "B"),       # Hall/I2C ESD (0.40mm H on B.Cu east of U322)
    "D313":  (5.8, 138.5, 0.0, "B"),      # Shutter ESD441DPYR (0.40mm H on B.Cu)
    "U321":  (75.0, 8.0, 0.0, "B"),        # Front ALS OPT4001
    "U322":  (4.5, 72.0, 0.0, "B"),        # Front Hall DRV5032

    # 2. Top RF Support, EPD/Touch/FL & iPhone 17e Top-Left Rear Camera/Flash (Y=14..45)
    "J303":  (30.5, 12.5, 0.0, "F"),       # ESP32-C6 UART header east of U309
    "U315":  (31.0, 24.2, 90.0, "F"),      # TXU0304 level translator
    "U310":  (7.5, 31.0, 0.0, "F"),
    "U311":  (22.5, 31.0, 0.0, "F"),
    "U312":  (26.5, 31.0, 0.0, "F"),
    "U313":  (7.5, 35.5, 0.0, "F"),
    "U314":  (22.5, 35.5, 0.0, "F"),
    "U316":  (26.5, 35.5, 0.0, "F"),
    "U324":  (7.5, 40.5, 0.0, "F"),
    "D306":  (30.5, 35.0, 0.0, "F"),       # iPhone 17e flash LED (CAD +25.5, +42.0)
    "U319":  (36.5, 35.0, 0.0, "F"),       # Flash driver TPS61052
    "L304":  (42.5, 35.0, 0.0, "F"),       # Flash inductor
    "J304":  (26.0, 44.0, 0.0, "F"),       # Pcam 5C 15-pin ZIF (south of top-left lens CAD +41,+42)
    "U317":  (40.5, 42.5, 0.0, "F"),       # Camera LDO 1
    "U318":  (46.0, 42.5, 0.0, "F"),       # Camera gate logic
    "U300":  (42.5, 16.5, 0.0, "F"),       # EPD PMIC TPS651851
    "L300":  (38.5, 25.5, 0.0, "F"),
    "L301":  (45.5, 25.5, 0.0, "F"),
    "U301":  (50.5, 16.5, 0.0, "F"),       # TCA9517ADGKR EPD I2C_PWR isolator
    "U323":  (50.5, 22.0, 0.0, "F"),
    "U325":  (52.5, 32.5, 90.0, "F"),      # SN74AXC8T245PWR EPD Ioff data transceiver
    "U326":  (62.5, 31.5, 90.0, "F"),      # SN74AXC8T245PWR EPD Ioff ctrl transceiver
    "U327":  (47.5, 48.0, 0.0, "F"),       # SN74AXC1T45DBVR EPD_BORDER isolator
    "Q306":  (52.5, 48.0, 0.0, "F"),       # 2N7002LT1G EPD_INT_N drain isolator
    "U304":  (57.0, 14.5, 0.0, "F"),
    "U302":  (57.0, 19.5, 0.0, "F"),
    "U303":  (57.0, 25.0, 0.0, "F"),
    "U305":  (63.5, 14.5, 0.0, "F"),
    "U306":  (63.5, 20.0, 0.0, "F"),
    "U307":  (63.5, 25.5, 0.0, "F"),
    "U308":  (69.5, 25.5, 0.0, "F"),
    "L302":  (70.0, 15.0, 0.0, "F"),
    "L303":  (76.0, 15.0, 0.0, "F"),
    "U2":    (52.0, 41.0, 0.0, "F"),
    "J1":    (59.0, 41.0, 0.0, "F"),       # SWD 2x5 header north of battery bay

    # 3. Central MCU, Memory, SD Mux & Motion (Y=49..90)
    "U1":    (49.0, 74.0, 0.0, "F"),
    "L1":    (47.5, 62.2, 0.0, "F"),
    "C9":    (41.4, 62.5, 0.0, "F"),
    "FB1":   (44.5, 56.5, 0.0, "F"),
    "U23":   (37.5, 56.5, 0.0, "F"),
    "Y1":    (59.5, 72.5, 0.0, "F"),
    "C35":   (59.5, 69.2, 90.0, "F"),
    "C36":   (59.5, 75.8, 90.0, "F"),
    "Y2":    (59.5, 79.5, 0.0, "F"),
    "C37":   (59.5, 83.0, 90.0, "F"),
    "C38":   (56.0, 83.0, 90.0, "F"),
    "U101":  (33.5, 70.0, 0.0, "F"),       # IS25LX512M-JHLE BGA-24 Octal NOR west of U1
    "U100":  (68.0, 66.5, 0.0, "F"),       # IS42S16320F-6BLI 54-TFBGA 16-bit SDRAM east-north of U1
    "U102":  (23.5, 51.5, 0.0, "F"),
    "U103":  (23.5, 56.5, 0.0, "F"),
    "U104":  (23.5, 61.5, 0.0, "F"),
    "U105":  (23.5, 66.5, 0.0, "F"),
    "U106":  (18.5, 71.5, 0.0, "F"),
    "U107":  (23.5, 71.5, 0.0, "F"),
    "U320":  (14.5, 83.5, 0.0, "F"),       # LIS2DTW12 accel

    # 4. Bottom-West Battery Charger, USB-C PD/Hub/OTG, Main Bucks & Power Supervisors (Y=93..151)
    "U210":  (13.5, 95.5, 0.0, "F"),
    "U211":  (19.0, 95.5, 0.0, "F"),
    "U212":  (25.0, 95.5, 0.0, "F"),
    "C236":  (29.5, 95.5, 90.0, "F"),     # BQ28Z610 REG cap right next to U212
    "Q214":  (11.0, 101.5, 0.0, "F"),
    "Q210":  (16.5, 101.5, 0.0, "F"),
    "Q211":  (22.0, 101.5, 0.0, "F"),
    "Q212":  (27.5, 101.5, 0.0, "F"),
    "Q213":  (33.0, 101.5, 0.0, "F"),
    "C237":  (20.3, 109.0, 0.0, "F"),     # BQ25798 VBUS_PROT input loop <= 5.0mm (0805 on F.Cu)
    "C238":  (24.7, 109.0, 0.0, "F"),     # BQ25798 VBUS_PROT input loop <= 5.0mm (0805 on F.Cu)
    "U213":  (22.5, 113.5, 0.0, "F"),     # BQ25798 2S charger (Thermal bridge locked)
    "L200":  (31.0, 113.5, 0.0, "F"),     # 1.0uH charger inductor
    "U201":  (13.0, 121.0, 0.0, "F"),     # TPS25751 Port A PD
    "Q200":  (19.0, 121.0, 0.0, "F"),     # SiS412DN Port A 1
    "Q201":  (24.0, 121.0, 0.0, "F"),     # SiS412DN Port A 2
    "Q200B": (29.5, 121.0, 0.0, "F"),     # SiS412DN Port B 1
    "Q201B": (34.5, 121.0, 0.0, "F"),     # SiS412DN Port B 2
    "U201B": (40.5, 121.0, 0.0, "F"),     # TPS25751 Port B PD
    "Q208":  (7.0, 130.0, 0.0, "F"),
    "Q209":  (12.5, 127.0, 0.0, "F"),
    "U200":  (14.0, 138.0, 0.0, "B"),     # TPD6S300A Port A ESD/OVP (0.75mm H on B.Cu)
    "U200B": (34.0, 138.0, 0.0, "B"),     # TPD6S300A Port B ESD/OVP (0.75mm H on B.Cu)
    "D200":  (10.0, 138.0, 0.0, "B"),     # TVS2200 Port A (0.80mm H on B.Cu)
    "D200B": (38.5, 138.0, 0.0, "B"),     # TVS2200 Port B (0.80mm H on B.Cu)
    "U208":  (24.5, 144.5, 0.0, "B"),     # TS3USB221ARSER Stage-1 Port A/B crossbar (0.55mm H on B.Cu)
    "U206":  (24.5, 139.0, 0.0, "B"),     # TS3USB221ARSER OTG/Hub upstream mux (0.55mm H on B.Cu)
    "U207":  (24.5, 133.5, 0.0, "B"),     # TS3USB221ARSER RA8P1 USBHS host/dev mux (0.55mm H on B.Cu)
    "C227":  (20.8, 144.5, 90.0, "B"),    # U208 100n decouple (0.85mm H on B.Cu)
    "C225":  (20.8, 139.0, 90.0, "B"),    # U206 100n decouple (0.85mm H on B.Cu)
    "C226":  (20.8, 133.5, 90.0, "B"),    # U207 100n decouple (0.85mm H on B.Cu)
    "Q202":  (17.0, 127.0, 0.0, "F"),
    "Q203":  (21.5, 127.0, 0.0, "F"),
    "Q204":  (26.0, 127.0, 0.0, "F"),
    "Q205":  (30.5, 127.0, 0.0, "F"),
    "U202":  (12.5, 133.0, 90.0, "F"),    # CAT24C512 Port A PD EEPROM
    "U202B": (36.5, 133.5, 90.0, "F"),    # CAT24C512 Port B PD EEPROM
    "U209A": (18.0, 133.0, 0.0, "F"),     # TPS2553DDBVR Port A 5V OTG current limit
    "U209B": (31.0, 133.0, 0.0, "F"),     # TPS2553DDBVR Port B 5V OTG current limit
    "U204":  (18.0, 138.0, 0.0, "F"),
    "U204B": (31.0, 138.0, 0.0, "F"),
    "D216A": (9.5, 139.0, 0.0, "F"),      # PMEG4050EP Port A OTG reverse-block diode
    "D216B": (42.0, 139.0, 90.0, "F"),    # PMEG4050EP Port B OTG reverse-block diode
    "Q206":  (35.0, 127.0, 0.0, "F"),
    "Q207":  (39.5, 127.0, 0.0, "F"),
    "Q215":  (6.5, 134.5, 0.0, "F"),
    "U203":  (24.5, 136.0, 0.0, "F"),     # USB2512B 2-port HS hub
    "Y200":  (24.0, 144.0, 0.0, "F"),     # 24MHz hub XTAL (centered between J200 and J200B)
    "U205":  (24.0, 149.5, 0.0, "F"),
    "U221":  (47.0, 98.0, 0.0, "F"),      # +3V3_SYS buck aligned horizontally with L210 (<= 5.5mm)
    "L210":  (52.5, 98.0, 0.0, "F"),
    "U222":  (47.0, 106.5, 0.0, "F"),     # +1V8_SYS buck aligned horizontally with L211 (4.0mm)
    "L211":  (51.0, 106.5, 0.0, "F"),
    "U223":  (47.0, 113.5, 0.0, "F"),     # +5V0_PERIPH buck aligned horizontally with L212 (4.0mm)
    "L212":  (51.0, 113.5, 0.0, "F"),
    "U220":  (48.0, 120.5, 0.0, "F"),     # TPS7A1633 AON LDO south of buck bank
    "Q221":  (54.0, 120.5, 0.0, "F"),
    "FB200": (48.0, 126.5, 0.0, "F"),
    "FB201": (54.0, 126.5, 0.0, "F"),
    "U230":  (47.5, 133.5, 0.0, "F"),
    "U231":  (53.5, 133.5, 0.0, "F"),
    "U232":  (47.5, 140.5, 0.0, "F"),
    "U233":  (53.5, 140.5, 0.0, "F"),
    "Q225":  (47.5, 147.0, 0.0, "F"),

    # 5. East Audiophile Signal-Flow Super-Highway (Pure North -> South flow, X >= 59)
    # 5A. Audio Digital Front-End (Y=39..61)
    "U407":  (71.5, 41.5, 0.0, "F"),
    "U403":  (77.0, 41.5, 0.0, "F"),
    "U404":  (77.0, 47.5, 0.0, "F"),
    "U406":  (77.0, 53.5, 0.0, "F"),
    "U402":  (83.5, 45.5, 0.0, "F"),       # +0V9_XU316 buck
    "L400":  (83.5, 51.0, 0.0, "F"),
    "FB400": (83.5, 55.5, 0.0, "F"),
    "Y400":  (89.5, 41.5, 0.0, "F"),       # XU316 24MHz XTAL
    "C409":  (89.5, 44.2, 0.0, "F"),
    "C410":  (89.5, 46.2, 0.0, "F"),
    "U400":  (96.0, 47.0, 0.0, "F"),       # XU316
    "U401":  (96.0, 56.5, 0.0, "F"),       # W25Q64 QSPI boot flash
    "U408":  (106.0, 44.5, 90.0, "F"),     # I2S mux 1 (north of Y401/Y402)
    "U409":  (106.0, 54.0, 90.0, "F"),     # I2S mux 2
    "Y401":  (102.0, 65.5, 0.0, "F"),      # 45.1584MHz MCLK beside U415 (<= 9mm)
    "Y402":  (102.0, 70.0, 0.0, "F"),      # 49.152MHz MCLK beside U415 (<= 9mm)

    # 5B. Quiet LDOs, Negative Charge/Inverter, ES9039Q2M DAC & Dual-Mono I/V (Y=64..88)
    "U420":  (82.0, 66.0, 90.0, "F"),      # LT3045
    "U421":  (82.0, 73.5, 90.0, "F"),      # LT3094
    "U422":  (82.0, 81.0, 90.0, "F"),      # LT3042
    "U419":  (82.0, 87.5, 0.0, "F"),       # TPS63700 -5V inverter
    "L406":  (88.0, 87.5, 0.0, "F"),
    "U415":  (93.5, 67.5, 0.0, "F"),       # ES9039Q2M DAC
    "U416":  (90.5, 78.0, 0.0, "F"),       # OPA1612 L-ch I/V
    "U417":  (99.5, 78.0, 0.0, "F"),       # OPA1612 R-ch I/V
    "U423":  (107.0, 78.0, 0.0, "F"),
    "U418":  (95.5, 86.0, 0.0, "F"),       # AVCC switcher
    "L405":  (101.0, 86.0, 0.0, "F"),

    # 5C. Symmetric Dual-Mode Headphone Amps: IEM + 2x OPA1656 + 4x2 BUF634A + U452 Thermal Sensor + LT8582 (Y=92..116)
    "U425":  (61.0, 95.0, 0.0, "F"),       # OPA1622 IEM L
    "U446":  (61.0, 100.5, 0.0, "F"),      # AQY212 IEM gain L
    "U426":  (61.0, 106.0, 0.0, "F"),      # OPA1622 IEM R
    "U449":  (61.0, 111.5, 0.0, "F"),      # AQY212 IEM gain R
    "U427":  (70.0, 97.0, 90.0, "F"),      # OPA1656 Desk L
    "U429":  (76.2, 97.0, 90.0, "F"),      # Symmetric BUF634A top row
    "U430":  (82.4, 97.0, 90.0, "F"),
    "U431":  (88.6, 97.0, 90.0, "F"),
    "U432":  (94.8, 97.0, 90.0, "F"),
    "U452":  (85.5, 103.5, 0.0, "F"),      # TMP1075DGKR hot-zone temp sensor (dead-center BUF634A+LT8582)
    "U428":  (70.0, 110.0, 90.0, "F"),     # OPA1656 Desk R
    "U433":  (76.2, 110.0, 90.0, "F"),     # Symmetric BUF634A bottom row
    "U434":  (82.4, 110.0, 90.0, "F"),
    "U435":  (88.6, 110.0, 90.0, "F"),
    "U436":  (94.8, 110.0, 90.0, "F"),
    "U437":  (102.0, 103.5, 0.0, "F"),     # LT8582EDKD +/-12V (Thermal bridge locked)
    "L407":  (108.0, 96.5, 0.0, "F"),
    "L408":  (108.0, 103.5, 0.0, "F"),
    "L409":  (108.0, 110.5, 0.0, "F"),
    "D400":  (102.0, 97.2, 0.0, "F"),      # +12V0_HP Schottky right north of U437 (<= 6.5mm)
    "C460":  (102.0, 93.4, 0.0, "F"),      # +12V0_HP_RAW output cap at D400 -> R530
    "D401":  (102.0, 109.4, 0.0, "F"),     # -12V0_HP Schottky right south of U437 (<= 6.0mm)
    "C459":  (108.4, 115.7, 90.0, "F"),    # Charge-pump flying cap next to L409/D401 (<= 5.2mm to L409)
    "C461":  (102.0, 113.2, 0.0, "F"),     # -12V0_HP_RAW output cap directly below D401 (3.8mm)

    # 5D. Relays (K400..K404 row + K405 by J402), DC/OC Guard, ESD, Jacks & Mic ADC (Y=115..153)
    "K400":  (62.5, 120.5, 0.0, "F"),
    "K401":  (72.3, 120.5, 0.0, "F"),
    "K402":  (82.1, 120.5, 0.0, "F"),
    "K403":  (91.9, 120.5, 0.0, "F"),
    "K404":  (101.7, 120.5, 0.0, "F"),     # 3.5mm J401 galvanic +/-12V isolation relay (Safety #5)
    "K405":  (106.5, 133.2, 0.0, "F"),     # 4.4mm J402 balanced - channel relay (paired with K404)
    "U440":  (64.5, 128.5, 0.0, "F"),      # HP_RAIL_LOWZ opto-MOS 1
    "U445":  (75.5, 128.5, 0.0, "F"),      # HP_RAIL_LOWZ opto-MOS 2
    "U441":  (64.0, 134.5, 0.0, "F"),      # LM339 DC window detector L
    "U451":  (60.5, 140.5, 0.0, "F"),      # TPS7A2025 +2V5_MIC LDO
    "U438":  (66.5, 140.0, 0.0, "F"),
    "U439":  (66.5, 144.5, 0.0, "F"),
    "U448":  (60.5, 146.0, 0.0, "F"),
    "U447":  (60.5, 151.0, 0.0, "F"),
    "U444":  (86.0, 128.5, 0.0, "F"),      # 3.5mm jack detect buffer
    "Q400":  (86.0, 133.5, 0.0, "F"),
    "Q401":  (86.0, 138.0, 0.0, "F"),
    "Q402":  (86.0, 142.5, 0.0, "F"),      # K404 coil driver (Safety #5)
    "D414":  (86.0, 146.5, 0.0, "F"),      # K404 flyback diode
    "U455":  (94.0, 128.5, 0.0, "F"),      # DESK_GATE_2 FAULT_N gate (Safety #1)
    "U457":  (99.0, 128.5, 0.0, "F"),      # DESK_GATE_3 THERM gate (Safety #4)
    "U442":  (73.5, 85.5, 0.0, "F"),       # LM339 DC window detector R
    "U454":  (106.5, 142.5, 0.0, "F"),     # LM393BIDR OC threshold + latch (Safety #1)
    "U458":  (73.5, 91.0, 0.0, "F"),       # DESK_GATE_4 AUDIO_OUT_SEL gate
    "U456":  (62.0, 89.5, 0.0, "F"),       # J401_ISOLATE gate (Safety #5)
    "Q403":  (86.0, 150.5, 0.0, "F"),      # OC latch PNP (Safety #1)
    "D415":  (67.5, 90.5, 0.0, "F"),       # OC_OUTB -> AUDIO_FAULT_N Schottky
    "D416":  (103.0, 148.5, 90.0, "F"),    # AUDIO_DESK_EN reset Schottky
    "D410":  (83.0, 138.0, 0.0, "B"),      # PESD18VF1BL J402_L_P ESD (0.50mm H on B.Cu between J401/J402)
    "D411":  (83.0, 140.0, 0.0, "B"),      # PESD18VF1BL J402_L_N ESD (0.50mm H on B.Cu between J401/J402)
    "D417":  (83.0, 142.0, 0.0, "B"),      # PESD18VF1BL J401_L_P ESD (0.50mm H on B.Cu between J401/J402)
    "D418":  (83.0, 144.0, 0.0, "B"),      # PESD18VF1BL J401_R_P ESD (0.50mm H on B.Cu between J401/J402)
    "D412":  (89.2, 135.0, 0.0, "B"),      # PESD18VF1BL J402_R_P ESD (0.50mm H on B.Cu beside J402)
    "D413":  (89.2, 137.0, 0.0, "B"),      # PESD18VF1BL J402_R_N ESD (0.50mm H on B.Cu beside J402)
    "R530":  (101.5, 90.0, 0.0, "F"),      # 0.020R 1% 1206 LT8582 OC shunt & bring-up bridge (Safety #1/#10)
    "U453":  (96.0, 90.0, 0.0, "F"),       # INA180A2IDBVR CSA next to R530 (Safety #1)
    "R532":  (74.5, 86.5, 0.0, "B"),       # 0R 0805 +5V0_AUDIO bring-up jumper on B.Cu (Safety #10)
    "R533":  (69.5, 86.5, 0.0, "B"),       # 0R 0805 -5V0_AUDIO bring-up jumper on B.Cu (Safety #10)
    "R534":  (69.5, 90.0, 0.0, "B"),       # 0R 0805 +12V0_HP bring-up jumper on B.Cu (Safety #10)
    "R535":  (74.5, 90.0, 0.0, "B"),       # 0R 0805 -12V0_HP bring-up jumper on B.Cu (Safety #10)
    "MK400": (66.5, 151.8, 90.0, "F"),     # IM73A135V01XTSA1 bottom-port MEMS mic
    "U450":  (63.5, 141.5, 0.0, "B"),      # TLV320ADC5120IRTER (0.80mm H on B.Cu)
    "D409":  (68.5, 147.0, 0.0, "B"),      # ESD441DPYR on B.Cu
    "FB401": (63.5, 136.5, 0.0, "B"),      # AVDD ferrite on B.Cu
    "TP405": (67.5, 141.5, 0.0, "B"),
    "TP406": (67.5, 136.5, 0.0, "B"),

    # 6. Safety #3 (J201 Rev-Pol Crowbar & F200), Safety #8 (CHASSIS_GND Bleed) & Safety #10 Power Bring-Up Jumpers
    "F200":  (6.0, 121.0, 0.0, "F"),       # 5A 32V 0467005.NR battery fuse
    "D215":  (6.5, 125.0, 0.0, "F"),       # PMEG4050EP SOD-128 reverse-polarity crowbar (Safety #3)
    "R298":  (6.5, 142.5, 0.0, "F"),       # 1M CHASSIS_GND star bleed (Safety #8)
    "C298":  (6.5, 145.0, 0.0, "F"),       # 10n 100V CHASSIS_GND star bleed (Safety #8)
    "R299":  (38.0, 110.0, 90.0, "F"),     # 0R 5A 1206 VSYS_RAW->VSYS bring-up jumper (Safety #10)
    "R284":  (53.5, 147.0, 0.0, "F"),      # 0R 3A 0805 +3V3_SYS_RAW->+3V3_SYS bring-up jumper (Safety #10)
}

# Explicit B.Cu low-profile assignments (<= 0.90 mm H, clearing Z_SPLIT = 18.90 mm by >= 0.40 mm)
BCU_REFS = (
    ({f"C{i}" for i in range(1, 20)} - {"C3", "C9"})
    | {"U321", "U322", "C359", "C360", "R360", "R361", "R362", "R363"}
    | {"U200", "U200B", "D200", "D200B", "U206", "U207", "U208", "C225", "C226", "C227", "R249", "R249B", "C235"}
    | {"D307", "D308", "D309", "D310", "D311", "D312", "D313"}
    | {"D410", "D411", "D412", "D413", "D417", "D418", "R532", "R533", "R534", "R535"}
    | {"C487"}
    | {f"C{i}" for i in range(490, 505)}
    | {f"R{i}" for i in range(520, 528)}
)


def mm(val: float) -> int:
    return int(round(val * 1_000_000))


def load_p5_positions() -> dict[str, tuple[float, float, float, str]]:
    if not P5_REF_PCB.is_file():
        return {}
    ref_board = pcbnew.LoadBoard(str(P5_REF_PCB))
    out: dict[str, tuple[float, float, float, str]] = {}
    for fp in ref_board.GetFootprints():
        p = fp.GetPosition()
        out[fp.GetReference()] = (
            p.x / 1e6,
            p.y / 1e6,
            fp.GetOrientationDegrees(),
            "B" if fp.IsFlipped() else "F",
        )
    return out


def load_netlist() -> tuple[list[dict], dict[str, list[tuple[str, str]]]]:
    tree = ET.parse(NETLIST_XML)
    root = tree.getroot()
    comps: list[dict] = []
    for c in root.findall("./components/comp"):
        fields = {f.attrib.get("name", ""): (f.text or "") for f in c.findall("./fields/field")}
        props = {p.attrib.get("name", ""): p.attrib.get("value", "") for p in c.findall("./property")}
        sp = c.find("./sheetpath")
        tstamps = (c.findtext("tstamps", "") or "").strip()
        sp_tstamps = sp.attrib.get("tstamps", "/") if sp is not None else "/"
        path_str = (sp_tstamps.rstrip("/") + "/" + tstamps) if tstamps else sp_tstamps
        comps.append({
            "ref": c.attrib["ref"],
            "value": c.findtext("value", ""),
            "footprint": c.findtext("footprint", ""),
            "datasheet": c.findtext("datasheet", ""),
            "fields": fields,
            "dnp": "dnp" in props,
            "exclude_from_bom": "exclude_from_bom" in props,
            "sheetname": props.get("Sheetname", ""),
            "sheetfile": props.get("Sheetfile", ""),
            "path": path_str,
            "mfr": fields.get("Manufacturer_Name", ""),
            "mpn": fields.get("Manufacturer_Part_Number", ""),
        })
    nets: dict[str, list[tuple[str, str]]] = {}
    for n in root.findall("./nets/net"):
        nname = n.attrib.get("name", "")
        nodes = [(nd.attrib["ref"], nd.attrib["pin"]) for nd in n.findall("node")]
        # Normalize KiCad 10 schematic-parity name for 1-pin unconnected nets:
        # strip multi-unit letter suffix after ref (e.g. U1F -> U1) and escape '/' as '{slash}'
        if nname.startswith("unconnected-(") and len(nodes) == 1:
            ref0 = nodes[0][0]
            body = nname[len("unconnected-("):-1]
            m = re.match(r"^(" + re.escape(ref0) + r")[A-Z]+-(.+)$", body)
            if m:
                body = f"{m.group(1)}-{m.group(2)}"
            body = body.replace("/", "{slash}")
            nname = f"unconnected-({body})"
        elif nname.startswith("Net-("):
            multi_unit_map = {
                "Net-(U427A--)": "Net-(U427--)_1",
                "Net-(U427B--)": "Net-(U427--)",
                "Net-(U428A--)": "Net-(U428--)_1",
                "Net-(U428B--)": "Net-(U428--)",
            }
            if nname in multi_unit_map:
                nname = multi_unit_map[nname]
            else:
                body = nname[len("Net-("):-1].replace("/", "{slash}")
                nname = f"Net-({body})"
        else:
            # Escape literal '/' inside hierarchical sheet names (KiCad 10 schematic parity)
            nname = nname.replace("I/V LPF", "I{slash}V LPF").replace("Wi-Fi 6 / BLE Radio", "Wi-Fi 6 {slash} BLE Radio")
        nets[nname] = nodes
    return comps, nets


def load_fp(fp_str: str) -> pcbnew.FOOTPRINT:
    lib, name = fp_str.split(":", 1)
    p_local = LOCAL_FP_DIR / f"{lib}.pretty"
    p_sys = SYS_FP_DIR / f"{lib}.pretty"
    fp_dir = p_local if (p_local / f"{name}.kicad_mod").is_file() else p_sys
    mod = pcbnew.FootprintLoad(str(fp_dir), name)
    if mod is None:
        raise FileNotFoundError(f"Could not load footprint {fp_str!r} from {fp_dir}")
    mod.SetFPIDAsString(fp_str)
    return mod


def add_rounded_edge_cuts(board: pcbnew.BOARD) -> None:
    def add_line(x0, y0, x1, y1):
        seg = pcbnew.PCB_SHAPE(board)
        seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
        seg.SetLayer(pcbnew.Edge_Cuts)
        seg.SetWidth(mm(0.1))
        seg.SetStart(pcbnew.VECTOR2I(mm(x0), mm(y0)))
        seg.SetEnd(pcbnew.VECTOR2I(mm(x1), mm(y1)))
        board.Add(seg)

    def add_arc(cx, cy, sx, sy, ex, ey, ang_deg=90.0):
        arc = pcbnew.PCB_SHAPE(board)
        arc.SetShape(pcbnew.SHAPE_T_ARC)
        arc.SetLayer(pcbnew.Edge_Cuts)
        arc.SetWidth(mm(0.1))
        arc.SetCenter(pcbnew.VECTOR2I(mm(cx), mm(cy)))
        arc.SetStart(pcbnew.VECTOR2I(mm(sx), mm(sy)))
        # KiCad computes mid from Start/Center/Angle cleanly via SetArcGeometry
        mx = cx + (sx - cx) * math.cos(math.radians(ang_deg / 2)) - (sy - cy) * math.sin(math.radians(ang_deg / 2))
        my = cy + (sx - cx) * math.sin(math.radians(ang_deg / 2)) + (sy - cy) * math.cos(math.radians(ang_deg / 2))
        arc.SetArcGeometry(
            pcbnew.VECTOR2I(mm(sx), mm(sy)),
            pcbnew.VECTOR2I(mm(mx), mm(my)),
            pcbnew.VECTOR2I(mm(ex), mm(ey)),
        )
        board.Add(arc)

    r = CORNER_R
    add_line(r, 0.0, BOARD_W - r, 0.0)
    add_line(BOARD_W, r, BOARD_W, BOARD_H - r)
    add_line(BOARD_W - r, BOARD_H, r, BOARD_H)
    add_line(0.0, BOARD_H - r, 0.0, r)

    # 4 corner arcs (90 deg clockwise in Y-down coordinates)
    add_arc(r, r, 0.0, r, r, 0.0, 90.0)
    add_arc(BOARD_W - r, r, BOARD_W - r, 0.0, BOARD_W, r, 90.0)
    add_arc(BOARD_W - r, BOARD_H - r, BOARD_W, BOARD_H - r, BOARD_W - r, BOARD_H, 90.0)
    add_arc(r, BOARD_H - r, r, BOARD_H, 0.0, BOARD_H - r, 90.0)


def add_keepout_zone(board: pcbnew.BOARD, x0: float, y0: float, x1: float, y1: float) -> None:
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    lset = pcbnew.LSET()
    for lyr in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu, pcbnew.In5_Cu, pcbnew.In6_Cu, pcbnew.B_Cu):
        lset.addLayer(lyr)
    z.SetLayerSet(lset)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(True)
    z.SetDoNotAllowZoneFills(True)
    poly = z.Outline()
    poly.NewOutline()
    for px, py in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        poly.Append(mm(px), mm(py))
    board.Add(z)


def add_copper_zone(board: pcbnew.BOARD, layer_id: int, net: pcbnew.NETINFO_ITEM,
                    x0: float, y0: float, x1: float, y1: float, priority: int = 0,
                    clearance_mm: float = 0.18, solid_pads: bool = False) -> None:
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(False)
    z.SetLayer(layer_id)
    z.SetNet(net)
    z.SetAssignedPriority(priority)
    z.SetLocalClearance(mm(clearance_mm))
    z.SetMinThickness(mm(0.09))
    z.SetThermalReliefGap(mm(0.20))
    z.SetThermalReliefSpokeWidth(mm(0.20))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid_pads else pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    poly = z.Outline()
    poly.NewOutline()
    for px, py in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        poly.Append(mm(px), mm(py))
    board.Add(z)


def add_copper_poly_zone(board: pcbnew.BOARD, layer_id: int, net: pcbnew.NETINFO_ITEM,
                         pts: list[tuple[float, float]], priority: int = 2,
                         clearance_mm: float = 0.14, solid_pads: bool = True) -> None:
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(False)
    z.SetLayer(layer_id)
    z.SetNet(net)
    z.SetAssignedPriority(priority)
    z.SetLocalClearance(mm(clearance_mm))
    z.SetMinThickness(mm(0.09))
    z.SetThermalReliefGap(mm(0.20))
    z.SetThermalReliefSpokeWidth(mm(0.20))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid_pads else pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    poly = z.Outline()
    poly.NewOutline()
    for px, py in pts:
        poly.Append(mm(px), mm(py))
    board.Add(z)


def fp_rect(fp: pcbnew.FOOTPRINT, margin: float = 0.0) -> tuple[float, float, float, float]:
    bb = fp.GetBoundingBox(False, False)
    return (
        bb.GetLeft() / 1e6 - margin,
        bb.GetTop() / 1e6 - margin,
        bb.GetRight() / 1e6 + margin,
        bb.GetBottom() / 1e6 + margin,
    )


def has_tht_or_npth(fp: pcbnew.FOOTPRINT) -> bool:
    for pad in fp.Pads():
        if pad.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
            return True
    return False


def rects_overlap(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    return not (a[2] <= b[0] or a[0] >= b[2] or a[3] <= b[1] or a[1] >= b[3])


def ref_prefix_num(ref: str) -> tuple[str, int]:
    m = re.match(r"^([A-Za-z]+)(\d+)[A-Za-z]*$", ref)
    return (m.group(1), int(m.group(2))) if m else (ref, -1)


def is_audio_ref(ref: str) -> bool:
    _, num = ref_prefix_num(ref)
    return 400 <= num <= 599


def is_anchor_ref(ref: str) -> bool:
    pfx, _ = ref_prefix_num(ref)
    return pfx in ("U", "J", "K", "Y", "L", "SW", "MK", "Q", "FB")


def is_passive_ref(ref: str) -> bool:
    pfx, _ = ref_prefix_num(ref)
    return pfx in ("R", "C", "D", "Q", "L", "FB", "F", "TP")


POWER_RAIL_NETS = {
    "GND", "+3V3_MCU", "+3V3_SYS", "+1V8_SYS", "VSYS", "+5V0_PERIPH",
    "+3V3_RADIO", "+3V3_AUDIO_DIG", "+3V3_AON", "+5V0_AUDIO", "-5V0_AUDIO",
    "+12V0_HP", "-12V0_HP", "/RA8P1 internal core regulator/MCU_VCORE",
    "VBUS_IN", "VBUS_PROT", "+3V3_USB", "+0V9_XU316", "LDO_3V3",
    "VDD_TOUCH_1V8", "+3V3_DAC_AVCC", "+3V3_AON_HOLD", "PACK_PLUS",
    "/2S LiPo Pack, Gauge & Charger/BATT_MINUS", "+1V8_MIPI_HOST",
    "+3V3_USBHS_A", "AVDD_1V8", "DVDD_1V2",
}


def legalize_placements(board: pcbnew.BOARD, comps: list[dict], nets: dict[str, list[tuple[str, str]]],
                        p5_pos: dict[str, tuple[float, float, float, str]],
                        net_by_name: dict[str, pcbnew.NETINFO_ITEM]) -> tuple[int, dict]:
    # Build ref -> non-power nets & all nets maps
    ref_sig_nets: dict[str, set[str]] = defaultdict(set)
    ref_all_nets: dict[str, set[str]] = defaultdict(set)
    net_refs: dict[str, set[str]] = defaultdict(set)
    for nname, nodes in nets.items():
        if not nname or nname.startswith("unconnected-"):
            continue
        is_pwr = nname in POWER_RAIL_NETS or nname.startswith(("+", "-"))
        for r, _ in nodes:
            ref_all_nets[r].add(nname)
            net_refs[nname].add(r)
            if not is_pwr:
                ref_sig_nets[r].add(nname)

    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}

    # Identify RF/BT passives directly connected to U405 (allowed in BT zone near Y=13..35)
    u405_sig_nets = ref_sig_nets.get("U405", set())
    rf_bt_passives: set[str] = set()
    for nname in u405_sig_nets:
        for r in net_refs[nname]:
            if r != "U405" and not is_anchor_ref(r):
                rf_bt_passives.add(r)
    # Also include decoupling caps directly on U405's local nets or C420/C421
    rf_bt_passives |= {"C420", "C421"}

    locked_refs = set(LOCKED_PLACEMENTS.keys()) | {"MH1", "MH2", "MH3", "MH4"}

    # 1. Place locked Floorplan V2 components first & assert zero courtyard overlap among locked anchors
    for ref in sorted(locked_refs):
        if ref not in fps or ref.startswith("MH"):
            continue
        fp = fps[ref]
        x, y, rot, side = LOCKED_PLACEMENTS[ref]
        if side == "B" and not fp.IsFlipped():
            fp.Flip(fp.GetPosition(), False)
        elif side == "F" and fp.IsFlipped():
            fp.Flip(fp.GetPosition(), False)
        fp.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        fp.SetOrientationDegrees(rot)

    # Forbidden keepout zones: RF antennas + J100 card-mouth left clearance + Rear Camera barrel clear
    keepouts = [
        (7.5, 1.0, 27.5, 8.6),    # U309 ESP32-C6 antenna
        (81.4, 1.5, 104.6, 12.2), # U405 FSC-BT1058 antenna
        (0.0, 48.0, 5.0, 68.0),   # J100 card-mouth left-edge clearance
        (10.0, 31.0, 20.0, 39.5), # Rear iPhone 17e camera barrel clear zone
    ]

    placed_f: list[tuple[str, tuple[float, float, float, float]]] = [(f"KO{i}", r) for i, r in enumerate(keepouts)]
    placed_b: list[tuple[str, tuple[float, float, float, float]]] = [(f"KO{i}", r) for i, r in enumerate(keepouts)]
    placed_refs: set[str] = set()

    locked_errs = []
    for ref in sorted(locked_refs):
        if ref not in fps:
            continue
        fp = fps[ref]
        r = fp_rect(fp, margin=0.18)
        if has_tht_or_npth(fp):
            for oname, ob in placed_f:
                if (ref == "J100" and oname == "KO2") or (ref == "U309" and oname in ("KO0", "MH1")) or (ref == "U405" and oname == "KO1"):
                    continue
                if rects_overlap(r, ob):
                    locked_errs.append(f"Locked overlap F: {ref} {r} vs {oname} {ob}")
            for oname, ob in placed_b:
                if (ref == "J100" and oname == "KO2") or (ref == "U309" and oname in ("KO0", "MH1")) or (ref == "U405" and oname == "KO1"):
                    continue
                if rects_overlap(r, ob):
                    locked_errs.append(f"Locked overlap B: {ref} {r} vs {oname} {ob}")
            placed_f.append((ref, r))
            placed_b.append((ref, r))
        elif fp.IsFlipped():
            for oname, ob in placed_b:
                if rects_overlap(r, ob):
                    locked_errs.append(f"Locked overlap B: {ref} {r} vs {oname} {ob}")
            placed_b.append((ref, r))
        else:
            for oname, ob in placed_f:
                if (ref == "J100" and oname == "KO2") or (ref == "U309" and oname in ("KO0", "MH1")) or (ref == "U405" and oname == "KO1"):
                    continue
                if rects_overlap(r, ob):
                    locked_errs.append(f"Locked overlap F: {ref} {r} vs {oname} {ob}")
            placed_f.append((ref, r))
        placed_refs.add(ref)
    assert not locked_errs, "\n".join(locked_errs)

    # Drop POFV, GND fence & locked-IC thermal vias BEFORE placing movables
    placed_b.append(("U1_POFV", (43.0, 68.0, 55.0, 80.0)))
    via_obstacles, n_vias_pre = add_pofv_and_thermal_vias(board, net_by_name, only_refs=locked_refs)
    for vx, vy, vr in via_obstacles:
        obs = ("VIA", (vx - vr, vy - vr, vx + vr, vy + vr))
        placed_f.append(obs)
        placed_b.append(obs)

    def peer_pad_centroid(ref: str, candidate_peers: set[str]) -> tuple[float, float] | None:
        pts: list[tuple[float, float]] = []
        for nname in ref_sig_nets.get(ref, ()):
            for pr, pin in nets[nname]:
                if pr != ref and pr in candidate_peers and pr in fps:
                    fp_p = fps[pr]
                    matched = False
                    for pad in fp_p.Pads():
                        if pad.GetNumber() == pin:
                            pts.append((pad.GetPosition().x / 1e6, pad.GetPosition().y / 1e6))
                            matched = True
                            break
                    if not matched:
                        pos = fp_p.GetPosition()
                        pts.append((pos.x / 1e6, pos.y / 1e6))
        if not pts:
            return None
        return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))

    def subsystem_power_seed(ref: str) -> tuple[float, float]:
        """Fallback seed for pure power-to-GND bypass caps using same-subsystem rail ICs."""
        _, num = ref_prefix_num(ref)
        non_gnd_rails = [n for n in ref_all_nets.get(ref, ()) if n != "GND"]
        pts: list[tuple[float, float]] = []
        for rail in non_gnd_rails:
            for pr in net_refs.get(rail, ()):
                if pr == ref or pr not in placed_refs or not is_anchor_ref(pr):
                    continue
                _, pnum = ref_prefix_num(pr)
                same_group = (
                    (num < 100 and pnum < 100)
                    or (100 <= num < 200 and 100 <= pnum < 200)
                    or (200 <= num < 300 and 200 <= pnum < 300)
                    or (300 <= num < 400 and 300 <= pnum < 400)
                    or (400 <= num <= 599 and 400 <= pnum <= 599)
                )
                if same_group:
                    pos = fps[pr].GetPosition()
                    pts.append((pos.x / 1e6, pos.y / 1e6))
        if pts:
            return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
        # Subsystem default anchor
        if num < 100:
            return (49.0, 65.0)
        if 100 <= num < 200:
            return (36.0, 62.0)
        if 200 <= num < 300:
            return (28.0, 128.0)
        if 300 <= num < 400:
            return (45.0, 26.0)
        if 400 <= num <= 599:
            return (88.0, 95.0)
        return (50.0, 60.0)

    def domain_ok(ref: str, cx: float, cy: float) -> bool:
        aud = is_audio_ref(ref)
        if ref in rf_bt_passives:
            return cx >= 78.0 and 12.5 <= cy <= 36.5
        if aud:
            # All non-RF audio parts stay in Audio Domain (X >= 57, Y >= 35)
            return cx >= 57.2 and cy >= 35.2
        # Non-audio movable parts must NOT enter Quiet Analog Bay (X >= 60, Y >= 70)
        if cx >= 59.8 and cy >= 69.8:
            return False
        return True

    def clamp_to_domain(ref: str, cx: float, cy: float) -> tuple[float, float]:
        cx = max(3.5, min(BOARD_W - 3.5, cx))
        cy = max(3.5, min(BOARD_H - 3.5, cy))
        if ref in rf_bt_passives:
            return (max(79.0, min(109.0, cx)), max(13.0, min(35.0, cy)))
        if is_audio_ref(ref):
            return (max(58.0, min(109.0, cx)), max(36.0, min(151.0, cy)))
        if cx >= 59.5 and cy >= 69.5:
            # Push cleanly out of Quiet Analog Bay toward west or north
            if cy < 85.0 and cx < 78.0:
                cy = 67.5
            else:
                cx = 56.5
        return (cx, cy)

    def place_one(ref: str, seed_x: float, seed_y: float, rot: float, side: str) -> int:
        fp = fps[ref]
        fp_id = fp.GetFPIDAsString()
        pfx = ref_prefix_num(ref)[0]
        is_th = has_tht_or_npth(fp)
        can_rot90 = pfx in ("R", "C", "FB") and any(t in fp_id for t in ("_0402_", "_0603_"))
        can_bcu_fallback = (side == "F") and can_rot90 and (not is_th)

        def set_side_and_rot(target_side: str, target_rot: float) -> tuple[float, float, list]:
            if target_side == "B" and not fp.IsFlipped():
                fp.Flip(fp.GetPosition(), False)
            elif target_side == "F" and fp.IsFlipped():
                fp.Flip(fp.GetPosition(), False)
            fp.SetOrientationDegrees(target_rot)
            s_list = placed_b if fp.IsFlipped() else placed_f
            w_ = (fp.GetBoundingBox(False, False).GetWidth() / 1e6) / 2.0 + 0.25
            h_ = (fp.GetBoundingBox(False, False).GetHeight() / 1e6) / 2.0 + 0.25
            return w_, h_, s_list

        def ok_at(cx: float, cy: float, w_: float, h_: float, s_list: list) -> bool:
            if cx - w_ < 1.2 or cx + w_ > BOARD_W - 1.2 or cy - h_ < 1.2 or cy + h_ > BOARD_H - 1.2:
                return False
            if not domain_ok(ref, cx, cy):
                return False
            fp.SetPosition(pcbnew.VECTOR2I(mm(cx), mm(cy)))
            rb = fp_rect(fp, margin=0.18)
            for _, ob in s_list:
                if rects_overlap(rb, ob):
                    return False
            if is_th:
                other_list = placed_f if fp.IsFlipped() else placed_b
                for _, ob in other_list:
                    if rects_overlap(rb, ob):
                        return False
            return True

        def manhattan_candidates(gx: float, gy: float, ring: int) -> list[tuple[float, float, float]]:
            """Return 0.5 mm Manhattan grid points at Chebyshev distance ring, paired with preferred axis rot."""
            d = ring * 0.5
            pts: list[tuple[float, float, float]] = []
            if ring == 0:
                return [(gx, gy, rot)]
            # Top & bottom horizontal rows (prefer rot = 0.0 / horizontal alignment)
            steps = list(range(-ring, ring + 1))
            for k in steps:
                pts.append((gx + k * 0.5, gy - d, 0.0))
            for k in steps:
                pts.append((gx + k * 0.5, gy + d, 0.0))
            # Left & right vertical columns (prefer rot = 90.0 / vertical alignment)
            for k in range(-ring + 1, ring):
                pts.append((gx - d, gy + k * 0.5, 90.0))
            for k in range(-ring + 1, ring):
                pts.append((gx + d, gy + k * 0.5, 90.0))
            return pts

        def try_side(target_side: str, gx: float, gy: float, max_rings: int) -> tuple[bool, list]:
            for ring in range(0, max_rings):
                for tx, ty, axis_rot in manhattan_candidates(gx, gy, ring):
                    rots = ([axis_rot, (axis_rot + 90.0) % 180.0] if can_rot90 else [rot])
                    for r_try in rots:
                        w_, h_, s_list = set_side_and_rot(target_side, r_try)
                        if ok_at(tx, ty, w_, h_, s_list):
                            return True, s_list
            return False, []

        x0, y0 = clamp_to_domain(ref, seed_x, seed_y)
        gx0 = round(x0 * 2.0) / 2.0
        gy0 = round(y0 * 2.0) / 2.0
        max_r = 24 if can_bcu_fallback else 120
        placed_ok, side_list = try_side(side, gx0, gy0, max_r)
        if not placed_ok and can_bcu_fallback:
            placed_ok, side_list = try_side("B", gx0, gy0, 80)
        if not placed_ok and side == "B":
            placed_ok, side_list = try_side("F", gx0, gy0, 80)
        if not placed_ok:
            raise RuntimeError(f"Could not place {ref} on 0.5mm Manhattan grid (seed=({gx0:.1f},{gy0:.1f}))")

        r_final = fp_rect(fp, margin=0.18)
        if is_th:
            placed_f.append((ref, r_final))
            placed_b.append((ref, r_final))
        else:
            side_list.append((ref, r_final))
        placed_refs.add(ref)

        # Immediately add GND thermal vias for this IC and register on both sides
        v_obs, nv = add_pofv_and_thermal_vias(board, net_by_name, only_refs={ref}, include_pofv_fence=False)
        for vx, vy, vr in v_obs:
            obs = ("VIA", (vx - vr, vy - vr, vx + vr, vy + vr))
            placed_f.append(obs)
            placed_b.append(obs)
        return nv

    # 2. Place any remaining non-locked ANCHORS cleanly on 0.5 mm grid
    movable_anchors = [r for r in fps if r not in locked_refs and is_anchor_ref(r)]
    movable_anchors.sort(key=lambda r: (
        -(fps[r].GetBoundingBox(False, False).GetWidth() * fps[r].GetBoundingBox(False, False).GetHeight()),
        r,
    ))
    n_vias_post = 0
    reseeded_anchors = 0
    for ref in movable_anchors:
        reseeded_anchors += 1
        desired_side = "B" if ref in BCU_REFS else "F"
        non_u1_placed = placed_refs - {"U1"}
        c = peer_pad_centroid(ref, non_u1_placed) or peer_pad_centroid(ref, placed_refs)
        sx, sy = c if c is not None else subsystem_power_seed(ref)
        n_vias_post += place_one(ref, sx, sy, 0.0, desired_side)

    # 3. Place remaining PASSIVES cleanly on 0.5 mm Manhattan grid + B.Cu decoupling arrays
    movable_passives = [r for r in fps if r not in locked_refs and not is_anchor_ref(r)]
    movable_passives.sort(key=lambda r: (
        0 if (r in {f"C{i}" for i in range(1, 16)}) else 1,
        -(fps[r].GetBoundingBox(False, False).GetWidth() * fps[r].GetBoundingBox(False, False).GetHeight()),
        r,
    ))

    placed_anchors = {r for r in placed_refs if is_anchor_ref(r)}
    non_u1_anchors = placed_anchors - {"U1"}
    reseeded_passives = 0

    for ref in movable_passives:
        # Ring U1 VCORE/VDD caps C1..C15 on crisp 2.0 mm grid under U1 perimeter on B.Cu
        if ref in ({f"C{i}" for i in range(1, 16)} - {"C3", "C9"}):
            idx = int(ref[1:]) - 1
            if idx < 6:
                sx, sy = 42.5 + idx * 2.5, 66.5
            elif idx < 12:
                sx, sy = 42.5 + (idx - 6) * 2.5, 81.5
            else:
                sx, sy = 41.0, 70.5 + (idx - 12) * 3.0
            n_vias_post += place_one(ref, sx, sy, 0.0, "B")
            continue

        fp = fps[ref]
        fp_id = fp.GetFPIDAsString()
        pfx = ref_prefix_num(ref)[0]
        is_low_decouple = (
            pfx == "C"
            and any(t in fp_id for t in ("_0402_", "_0603_"))
            and "GND" in ref_all_nets.get(ref, ())
            and len(ref_sig_nets.get(ref, ())) == 0
            and ref not in rf_bt_passives
        )
        desired_side = "B" if (ref in BCU_REFS or is_low_decouple) else "F"
        reseeded_passives += 1
        seed = (
            peer_pad_centroid(ref, non_u1_anchors)
            or peer_pad_centroid(ref, placed_refs - {"U1"})
            or peer_pad_centroid(ref, placed_anchors)
            or peer_pad_centroid(ref, placed_refs)
        )
        if seed is None:
            two_hop_anchors = set()
            for nname in ref_sig_nets.get(ref, ()):
                for pr in net_refs[nname]:
                    if pr == ref:
                        continue
                    for n2 in ref_sig_nets.get(pr, ()):
                        for pr2 in net_refs[n2]:
                            if pr2 in non_u1_anchors:
                                two_hop_anchors.add(pr2)
            if two_hop_anchors:
                pts = [(fps[a].GetPosition().x / 1e6, fps[a].GetPosition().y / 1e6) for a in two_hop_anchors]
                seed = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
        if seed is None:
            seed = subsystem_power_seed(ref)
        sx, sy = seed
        rot = 0.0
        n_vias_post += place_one(ref, sx, sy, rot, desired_side)

    return n_vias_pre + n_vias_post, {
        "reseeded_anchors": reseeded_anchors,
        "reseeded_passives": reseeded_passives,
    }


def add_pofv_and_thermal_vias(
    board: pcbnew.BOARD,
    net_by_name: dict[str, pcbnew.NETINFO_ITEM],
    only_refs: set[str] | None = None,
    skip_refs: set[str] | None = None,
    include_pofv_fence: bool = True,
) -> tuple[list[tuple[float, float, float]], int]:
    count = 0
    existing_xy: list[tuple[float, float]] = [(v.GetPosition().x / 1e6, v.GetPosition().y / 1e6) for v in board.GetTracks() if v.Type() == pcbnew.PCB_VIA_T]
    obstacles: list[tuple[float, float, float]] = []

    def can_place_via(vx: float, vy: float, min_dist: float = 0.50) -> bool:
        for ex, ey in existing_xy:
            if (vx - ex) ** 2 + (vy - ey) ** 2 < min_dist ** 2:
                return False
        return True

    def drop_via(vx: float, vy: float, net_item: pcbnew.NETINFO_ITEM, diam: float, drill: float) -> None:
        nonlocal count
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pcbnew.VECTOR2I(mm(vx), mm(vy)))
        v.SetWidth(mm(diam))
        v.SetDrill(mm(drill))
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(net_item)
        board.Add(v)
        existing_xy.append((vx, vy))
        obstacles.append((vx, vy, max(diam / 2.0 + 0.14, drill / 2.0 + 0.25)))
        count += 1

    # 1. POFV 0.25/0.15 mm Via-in-Pad directly on U1 BGA power/GND/VCORE balls!
    gnd_net = net_by_name.get("GND")
    pofv_nets = {"GND", "/RA8P1 internal core regulator/MCU_VCORE", "+3V3_MCU", "+1V8_SYS"}
    fps = {fp.GetReference(): fp for fp in board.GetFootprints()}
    if include_pofv_fence and "U1" in fps:
        for pad in fps["U1"].Pads():
            n = pad.GetNetname()
            if (n in pofv_nets or n.startswith("+") or n.startswith("-")) and pad.GetNumber() not in ("",):
                px, py = pad.GetPosition().x / 1e6, pad.GetPosition().y / 1e6
                if can_place_via(px, py, min_dist=0.45):
                    drop_via(px, py, pad.GetNet(), 0.25, 0.15)

    # 2. Thermal via arrays inside ground-referenced exposed thermal pads (0.35 / 0.20 mm POFV, 1.0 mm pitch)
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref == "U309":
            continue  # U309 already has 12 embedded PTH thermal vias in footprint
        if only_refs is not None and ref not in only_refs:
            continue
        if skip_refs is not None and ref in skip_refs:
            continue
        for pad in fp.Pads():
            if pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                continue
            sx, sy = pad.GetSize().x / 1e6, pad.GetSize().y / 1e6
            if sx >= 1.4 and sy >= 1.4 and pad.GetNetname() == "GND":
                px, py = pad.GetPosition().x / 1e6, pad.GetPosition().y / 1e6
                nx = max(1, int((sx - 0.56) // 1.0) + 1)
                ny = max(1, int((sy - 0.56) // 1.0) + 1)
                for ix in range(nx):
                    for iy in range(ny):
                        vx = px + (ix - (nx - 1) / 2.0) * min(1.0, (sx - 0.60) / max(1, nx - 1)) if nx > 1 else px
                        vy = py + (iy - (ny - 1) / 2.0) * min(1.0, (sy - 0.60) / max(1, ny - 1)) if ny > 1 else py
                        if can_place_via(vx, vy, min_dist=0.65):
                            drop_via(vx, vy, pad.GetNet(), 0.35, 0.20)

    # 3. GND stitching fence isolating digital XU316 (Y<=61), LDOs/DAC (X>=78.8) & switchers (U419, U437)
    if include_pofv_fence and gnd_net is not None:
        for fx in (78.8,):
            for fy in [64.0 + i * 2.5 for i in range(9)]:
                if can_place_via(fx, fy, min_dist=0.8):
                    drop_via(fx, fy, gnd_net, 0.40, 0.20)
        for fy in (62.0,):
            for fx in [84.5 + i * 2.8 for i in range(8)]:
                if can_place_via(fx, fy, min_dist=0.8):
                    drop_via(fx, fy, gnd_net, 0.40, 0.20)
        for fx in (99.4,):
            for fy in [94.0 + i * 2.8 for i in range(8)]:
                if can_place_via(fx, fy, min_dist=0.8):
                    drop_via(fx, fy, gnd_net, 0.40, 0.20)

    return obstacles, count


def write_pro_and_dru(net_names: list[str], bga_nets: list[str]) -> None:
    if P5_REF_PCB.is_file():
        pro = json.loads((P5_REF_PCB.parent / "ereader_rev1.kicad_pro").read_text(encoding="utf-8"))
    else:
        pro = json.loads(OUT_PRO.read_text(encoding="utf-8"))

    pro["board"]["design_settings"]["rules"] = {
        "max_error": 0.005,
        "min_clearance": 0.1,
        "min_connection": 0.0,
        "min_copper_edge_clearance": 0.25,
        "min_groove_width": 0.0,
        "min_hole_clearance": 0.2,
        "min_hole_to_hole": 0.25,
        "min_microvia_diameter": 0.2,
        "min_microvia_drill": 0.1,
        "min_resolved_spokes": 2,
        "min_silk_clearance": 0.1,
        "min_text_height": 0.5,
        "min_text_thickness": 0.08,
        "min_through_hole_diameter": 0.15,
        "min_track_width": 0.09,
        "min_via_annular_width": 0.05,
        "min_via_diameter": 0.25,
        "solder_mask_to_copper_clearance": 0.0,
        "use_height_for_length_calcs": True,
    }
    pro["net_settings"]["classes"] = [
        {
            "bus_width": 12, "clearance": 0.1, "diff_pair_gap": 0.14, "diff_pair_via_gap": 0.25,
            "diff_pair_width": 0.14, "line_style": 0, "microvia_diameter": 0.25, "microvia_drill": 0.15,
            "name": "Default", "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": 2147483647,
            "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": 0.12, "tuning_profile": "",
            "via_diameter": 0.35, "via_drill": 0.2, "wire_width": 6,
        },
        {
            "bus_width": 12, "clearance": 0.1, "diff_pair_gap": 0.14, "diff_pair_via_gap": 0.25,
            "diff_pair_width": 0.10, "line_style": 0, "microvia_diameter": 0.25, "microvia_drill": 0.15,
            "name": "BGA_ESCAPE", "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": 4,
            "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": 0.10, "tuning_profile": "",
            "via_diameter": 0.25, "via_drill": 0.15, "wire_width": 6,
        },
        {
            "bus_width": 12, "clearance": 0.1, "diff_pair_gap": 0.14, "diff_pair_via_gap": 0.25,
            "diff_pair_width": 0.149, "line_style": 0, "microvia_diameter": 0.25, "microvia_drill": 0.15,
            "name": "DIFF90_USB", "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": 2,
            "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": 0.149, "tuning_profile": "",
            "via_diameter": 0.25, "via_drill": 0.15, "wire_width": 6,
        },
        {
            "bus_width": 12, "clearance": 0.1, "diff_pair_gap": 0.14, "diff_pair_via_gap": 0.25,
            "diff_pair_width": 0.116, "line_style": 0, "microvia_diameter": 0.25, "microvia_drill": 0.15,
            "name": "DIFF100_CSI2", "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": 3,
            "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": 0.116, "tuning_profile": "",
            "via_diameter": 0.25, "via_drill": 0.15, "wire_width": 6,
        },
        {
            "bus_width": 12, "clearance": 0.15, "diff_pair_gap": 0.14, "diff_pair_via_gap": 0.25,
            "diff_pair_width": 0.20, "line_style": 0, "microvia_diameter": 0.25, "microvia_drill": 0.15,
            "name": "AUDIO_SENSITIVE", "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": 5,
            "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": 0.20, "tuning_profile": "",
            "via_diameter": 0.35, "via_drill": 0.2, "wire_width": 6,
        },
        {
            "bus_width": 12, "clearance": 0.12, "diff_pair_gap": 0.16, "diff_pair_via_gap": 0.25,
            "diff_pair_width": 0.25, "line_style": 0, "microvia_diameter": 0.25, "microvia_drill": 0.15,
            "name": "PWR", "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": 1,
            "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": 0.35, "tuning_profile": "",
            "via_diameter": 0.40, "via_drill": 0.20, "wire_width": 6,
        },
        {
            "bus_width": 12, "clearance": 0.16, "diff_pair_gap": 0.16, "diff_pair_via_gap": 0.25,
            "diff_pair_width": 0.20, "line_style": 0, "microvia_diameter": 0.25, "microvia_drill": 0.15,
            "name": "EPD_HV", "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": 0,
            "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": 0.20, "tuning_profile": "",
            "via_diameter": 0.40, "via_drill": 0.20, "wire_width": 6,
        },
    ]
    pro["net_settings"]["netclass_patterns"] = [
        {"netclass": "EPD_HV", "pattern": "*EPD_VGH*"},
        {"netclass": "EPD_HV", "pattern": "*EPD_VGL*"},
        {"netclass": "EPD_HV", "pattern": "*EPD_VSH*"},
        {"netclass": "EPD_HV", "pattern": "*EPD_VSL*"},
        {"netclass": "PWR", "pattern": "GND"},
        {"netclass": "PWR", "pattern": "VSYS*"},
        {"netclass": "PWR", "pattern": "VBUS*"},
        {"netclass": "PWR", "pattern": "+*"},
        {"netclass": "PWR", "pattern": "-*"},
        {"netclass": "PWR", "pattern": "*VCORE*"},
        {"netclass": "DIFF90_USB", "pattern": "*USB*_DP"},
        {"netclass": "DIFF90_USB", "pattern": "*USB*_DM"},
        {"netclass": "DIFF100_CSI2", "pattern": "CAM_CLK_*"},
        {"netclass": "DIFF100_CSI2", "pattern": "CAM_D0_*"},
        {"netclass": "DIFF100_CSI2", "pattern": "CAM_D1_*"},
        {"netclass": "AUDIO_SENSITIVE", "pattern": "*ES_DAC_*"},
        {"netclass": "AUDIO_SENSITIVE", "pattern": "DAC_L_*"},
        {"netclass": "AUDIO_SENSITIVE", "pattern": "DAC_R_*"},
        {"netclass": "AUDIO_SENSITIVE", "pattern": "*IEM_*"},
        {"netclass": "AUDIO_SENSITIVE", "pattern": "*DESK_L_*"},
        {"netclass": "AUDIO_SENSITIVE", "pattern": "*DESK_R_*"},
        {"netclass": "AUDIO_SENSITIVE", "pattern": "*HP_L_*"},
        {"netclass": "AUDIO_SENSITIVE", "pattern": "*HP_R_*"},
        {"netclass": "AUDIO_SENSITIVE", "pattern": "*JACK_*"},
        {"netclass": "AUDIO_SENSITIVE", "pattern": "*J401_*"},
        {"netclass": "AUDIO_SENSITIVE", "pattern": "*J402_*"},
        {"netclass": "AUDIO_SENSITIVE", "pattern": "*SENSE_*"},
    ] + [{"netclass": "BGA_ESCAPE", "pattern": n} for n in sorted(set(bga_nets))]
    OUT_PRO.write_text(json.dumps(pro, indent=2) + "\n", encoding="utf-8")

    OUT_DRU.write_text(
        '(version 1)\n'
        '(rule "JLCPCB 8L POFV Hole-to-Hole"\n'
        '  (severity error)\n'
        '  (constraint hole_to_hole (min 0.25mm))\n'
        ')\n'
        '(rule "JLCPCB 8L POFV Hole-to-Copper"\n'
        '  (severity error)\n'
        '  (constraint hole_clearance (min 0.20mm))\n'
        ')\n'
        '(rule "JLCPCB 8L Min Trace/Space"\n'
        '  (severity error)\n'
        '  (constraint clearance (min 0.10mm))\n'
        '  (constraint track_width (min 0.09mm))\n'
        ')\n'
        '(rule "EPD_HV +22V/-20V 0.40mm Creepage (Safety #8)"\n'
        '  (severity error)\n'
        '  (constraint clearance (min 0.40mm))\n'
        '  (condition "A.NetClass == \'EPD_HV\' || B.NetClass == \'EPD_HV\'")\n'
        ')\n'
        '(rule "EPD_HV Package-Pitch Pad-to-Pad Exemption"\n'
        '  (priority 10)\n'
        '  (severity error)\n'
        '  (constraint clearance (min 0.16mm))\n'
        '  (condition "(A.NetClass == \'EPD_HV\' || B.NetClass == \'EPD_HV\') && A.Type == \'Pad\' && B.Type == \'Pad\' && A.Parent == B.Parent")\n'
        ')\n',
        encoding="utf-8",
    )


def main() -> int:
    comps, nets = load_netlist()
    p5_pos = {}  # Floorplan V2: 100% deterministic zone/grid placement (no legacy P5 scatter)

    # Collect BGA signal nets touching U1, U101, U320 and write .kicad_pro/.kicad_dru BEFORE NewBoard
    # so KiCad's SettingsManager loads the updated netclasses into memory for ExportSpecctraDSN.
    bga_nets: list[str] = []
    for nname, nodes in nets.items():
        if not nname or nname.startswith("unconnected-"):
            continue
        if nname in ("GND", "VBUS_IN", "VBUS_PROT", "VSYS") or nname.startswith(("+", "-", "CAM_CLK_", "CAM_D0_", "CAM_D1_", "DAC_", "ES_DAC_", "IEM_", "DESK_", "JACK_")) or "VCORE" in nname or nname.endswith(("_DP", "_DM")):
            continue
        if any(r in ("U1", "U100", "U101", "U320") for r, _ in nodes):
            bga_nets.append(nname)
    write_pro_and_dru([k for k in sorted(nets.keys()) if k and not k.startswith("unconnected-")], bga_nets)

    board = pcbnew.NewBoard(str(OUT_PCB))
    board.SetCopperLayerCount(8)
    for lid, name, ltype in (
        (pcbnew.F_Cu, "F.Cu", pcbnew.LT_SIGNAL),
        (pcbnew.In1_Cu, "In1.Cu", pcbnew.LT_POWER),
        (pcbnew.In2_Cu, "In2.Cu", pcbnew.LT_SIGNAL),
        (pcbnew.In3_Cu, "In3.Cu", pcbnew.LT_POWER),
        (pcbnew.In4_Cu, "In4.Cu", pcbnew.LT_SIGNAL),
        (pcbnew.In5_Cu, "In5.Cu", pcbnew.LT_POWER),
        (pcbnew.In6_Cu, "In6.Cu", pcbnew.LT_MIXED),
        (pcbnew.B_Cu, "B.Cu", pcbnew.LT_SIGNAL),
    ):
        board.SetLayerName(lid, name)
        board.SetLayerType(lid, ltype)

    ds = board.GetDesignSettings()
    ds.m_TrackMinWidth = mm(0.09)
    ds.m_ViasMinSize = mm(0.25)
    ds.m_ViasMinDrill = mm(0.15)
    ds.m_MinClearance = mm(0.10)
    ds.m_HoleClearance = mm(0.20)
    ds.m_HoleToHoleMin = mm(0.25)
    ds.m_CopperEdgeClearance = mm(0.25)
    ds.m_SilkClearance = mm(0.10)

    add_rounded_edge_cuts(board)

    # RF keepout rule areas matching U309 and U405
    add_keepout_zone(board, 7.5, 1.0, 27.5, 8.6)
    add_keepout_zone(board, 81.4, 1.5, 104.6, 12.2)

    # Create ALL nets (including unconnected-* 1-pin nets for 0 schematic-parity mismatches)
    net_by_name: dict[str, pcbnew.NETINFO_ITEM] = {}
    for nname in sorted(nets.keys()):
        if not nname:
            continue
        ni = pcbnew.NETINFO_ITEM(board, nname)
        board.Add(ni)
        net_by_name[nname] = ni

    # Pin net map: (ref, pin) -> net_name
    pin_net: dict[tuple[str, str], str] = {}
    for nname, nodes in nets.items():
        if not nname:
            continue
        for r, p in nodes:
            pin_net[(r, p)] = nname

    # Load all 895 BOM footprints + 4 mounting holes with full schematic field parity
    for c in comps:
        fp = load_fp(c["footprint"])
        fp.SetReference(c["ref"])
        fp.SetValue(c["value"])
        if c.get("sheetname"):
            fp.SetSheetname(c["sheetname"])
        if c.get("sheetfile"):
            fp.SetSheetfile(c["sheetfile"])
        if c.get("path"):
            fp.SetPath(pcbnew.KIID_PATH(c["path"]))
        fp.SetDNP(bool(c.get("dnp", False)))
        fp.SetExcludedFromBOM(bool(c.get("exclude_from_bom", False)))
        for fname, fval in c.get("fields", {}).items():
            if not fname or fname in ("Reference", "Value", "Footprint"):
                continue
            fp.SetField(fname, fval)
            fld = fp.GetField(fname)
            if fld is None:
                fld = pcbnew.PCB_FIELD(fp, fp.GetNextFieldOrdinal(), fname)
                fld.SetText(fval)
                fp.Add(fld)
            fld.SetVisible(False)
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        for pad in fp.Pads():
            nname = pin_net.get((c["ref"], pad.GetNumber()))
            if nname and nname in net_by_name:
                pad.SetNet(net_by_name[nname])
        board.Add(fp)

    chassis_net = net_by_name.get("CHASSIS_GND")
    for mh_ref, (mx, my) in (("MH1", (4.0, 4.0)), ("MH2", (108.0, 4.0)), ("MH3", (4.0, 150.0)), ("MH4", (108.0, 150.0))):
        mh = load_fp("MountingHole:MountingHole_2.7mm_M2.5_Pad_TopBottom")
        mh.SetReference(mh_ref)
        mh.SetValue("MountingHole_2.7mm_M2.5_Pad_TopBottom")
        mh.SetPosition(pcbnew.VECTOR2I(mm(mx), mm(my)))
        mh.SetBoardOnly(True)
        mh.SetExcludedFromBOM(True)
        mh.SetExcludedFromPosFiles(True)
        mh.Reference().SetVisible(False)
        mh.Value().SetVisible(False)
        if chassis_net is not None:
            for pad in mh.Pads():
                pad.SetNet(chassis_net)
        board.Add(mh)

    # Explicit J201 2S LiPo polarity markers on F.SilkS directly under Pin 1 (+) & Pin 3 (-)
    for sym_txt, sx, sy in (("+", 6.0, 118.0), ("-", 11.0, 117.9)):
        t_silk = pcbnew.PCB_TEXT(board)
        t_silk.SetLayer(pcbnew.F_SilkS)
        t_silk.SetText(sym_txt)
        t_silk.SetPosition(pcbnew.VECTOR2I(mm(sx), mm(sy)))
        t_silk.SetTextSize(pcbnew.VECTOR2I(mm(0.85), mm(0.85)))
        t_silk.SetTextThickness(mm(0.16))
        t_silk.SetBold(True)
        board.Add(t_silk)

    # Legalize placements & drop POFV/thermal/fence vias cleanly without pad/courtyard collisions
    n_vias, place_stats = legalize_placements(board, comps, nets, p5_pos, net_by_name)

    # Add solid GND planes on In1.Cu, In3.Cu, In5.Cu (PCB-DFM-006)
    # 0.12mm clearance & 0.09mm min-thickness allows continuous 0.10mm copper web between 0.65mm U1 POFV vias!
    gnd = net_by_name["GND"]
    for lid in (pcbnew.In1_Cu, pcbnew.In3_Cu, pcbnew.In5_Cu):
        add_copper_zone(board, lid, gnd, 0.4, 0.4, BOARD_W - 0.4, BOARD_H - 0.4, priority=0, clearance_mm=0.12, solid_pads=True)

    # Add clean disjoint power islands on In6.Cu (>= 0.60 mm split gaps, zero RF keepout overlap)
    # Compact around each subsystem cluster so open In6.Cu corridors carry residual stripline over solid In5.Cu GND!
    # RF keepouts: U309 (7.5..27.5, 1.0..8.6), U405 (81.4..104.6, 1.5..12.2)
    in6_islands = [
        ("+3V3_SYS",       28.2,   1.0,  77.0,  38.0),
        ("+3V3_RADIO",      1.0,   9.3,  26.0,  42.0),
        ("+3V3_AUDIO_DIG", 83.0,  12.9, 111.0,  64.0),
        ("+3V3_AON",        1.0,  46.0,  24.0, 102.0),
        ("+3V3_MCU",       41.0,  65.5,  57.5,  82.5),
        ("+5V0_AUDIO",     83.0,  68.1, 111.0,  87.8),
        ("-5V0_AUDIO",     83.0,  88.5, 111.0, 100.3),
        ("VSYS",            1.0, 108.0,  55.0, 153.0),
        ("+12V0_HP",       58.2, 101.0, 111.0, 126.8),
        ("-12V0_HP",       58.2, 127.5, 111.0, 153.0),
    ]
    # Assert strict >= 0.50 mm disjointness between In6.Cu islands and RF keepouts
    rf_kos = [(7.5, 1.0, 27.5, 8.6), (81.4, 1.5, 104.6, 12.2)]
    for i, (n1, ax0, ay0, ax1, ay1) in enumerate(in6_islands):
        for kx0, ky0, kx1, ky1 in rf_kos:
            assert not rects_overlap((ax0 - 0.50, ay0 - 0.50, ax1 + 0.50, ay1 + 0.50), (kx0, ky0, kx1, ky1)), (
                f"In6 island {n1} intrudes within 0.50 mm of RF keepout {(kx0, ky0, kx1, ky1)}"
            )
        for n2, bx0, by0, bx1, by1 in in6_islands[i + 1:]:
            assert not rects_overlap((ax0 - 0.25, ay0 - 0.25, ax1 + 0.25, ay1 + 0.25), (bx0 - 0.25, by0 - 0.25, bx1 + 0.25, by1 + 0.25)), (
                f"In6 islands {n1} and {n2} have < 0.50 mm split gap"
            )
    for nname, x0, y0, x1, y1 in in6_islands:
        if nname in net_by_name:
            add_copper_zone(board, pcbnew.In6_Cu, net_by_name[nname], x0, y0, x1, y1, priority=1, clearance_mm=0.12, solid_pads=True)

    # Local B.Cu high-current fill for MCU_VCORE directly under U1
    if "/RA8P1 internal core regulator/MCU_VCORE" in net_by_name:
        add_copper_zone(
            board, pcbnew.B_Cu, net_by_name["/RA8P1 internal core regulator/MCU_VCORE"],
            42.5, 68.5, 55.5, 79.5, priority=1, clearance_mm=0.14, solid_pads=True,
        )

    # Local F.Cu high-current & switching copper pours matching Floorplan V2 (priority=2)
    fcu_local_pours: list[tuple[str, list[tuple[float, float]]]] = [
        # Tight MCU_SW polygon linking U1 SW balls (A7/A8/B7/B8) to L1 pad 1
        ("/RA8P1 internal core regulator/MCU_SW", [
            (44.2, 60.5), (46.8, 60.5), (49.0, 67.8), (49.0, 69.8), (47.2, 69.8), (47.2, 67.5), (44.2, 64.2),
        ]),
        # Compact VBUS_IN & VBUS_B_IN pours around J200/J200B -> U201/U201B -> Q200/Q200B
        ("VBUS_IN", [
            (11.6, 118.5), (21.5, 118.5), (21.5, 145.6), (11.6, 145.6),
        ]),
        ("VBUS_B_IN", [
            (28.8, 118.5), (39.5, 118.5), (39.5, 145.6), (28.8, 145.6),
        ]),
        # Compact VBUS_PROT pour around Q201/Q201B -> U201/U201B -> U213
        ("VBUS_PROT", [
            (20.5, 111.0), (36.5, 111.0), (36.5, 124.5), (20.5, 124.5),
        ]),
        # Compact VSYS local pour around U213 -> L200
        ("VSYS", [
            (25.0, 110.5), (34.5, 110.5), (34.5, 116.5), (25.0, 116.5),
        ]),
        # Tight L406 switcher pour near U419 (82.0, 87.5) -> L406 (88.0, 87.5)
        ("Net-(D404-K)", [
            (80.5, 85.2), (89.5, 85.2), (89.5, 89.8), (80.5, 89.8),
        ]),
        # Tight L407..409 switcher pours near U437 (102.5, 103.5) -> L407/408/409 (107.8, 96.5/103.5/110.5)
        ("Net-(D400-A)", [
            (100.2, 94.5), (109.8, 94.5), (109.8, 98.5), (100.2, 98.5),
        ]),
        ("Net-(U437-SWA2)", [
            (100.2, 101.5), (109.8, 101.5), (109.8, 105.5), (100.2, 105.5),
        ]),
        ("Net-(D401-K)", [
            (100.2, 108.5), (109.8, 108.5), (109.8, 112.5), (100.2, 112.5),
        ]),
    ]
    n_fcu_pours = 0
    for nname, poly_pts in fcu_local_pours:
        if nname in net_by_name:
            add_copper_poly_zone(
                board, pcbnew.F_Cu, net_by_name[nname], poly_pts,
                priority=2, clearance_mm=0.14, solid_pads=True,
            )
            n_fcu_pours += 1

    pcbnew.SaveBoard(str(OUT_PCB), board)

    # Patch exact JLC08161H-3313 stackup + missing ki_fp_filters properties into saved .kicad_pcb
    pcb_txt = OUT_PCB.read_text(encoding="utf-8")
    pcb_txt, n_sub = re.subn(r'\t\t\(stackup\b.*?\n\t\t\)', JLC08161H_STACKUP, pcb_txt, count=1, flags=re.S)
    if n_sub == 0:
        pcb_txt, _ = re.subn(r'(\t\t\(pcbplotparams\b)', JLC08161H_STACKUP + '\n\\1', pcb_txt, count=1)
    # KiCad pcbnew SaveBoard omits user-level 'ki_fp_filters' field on footprints; restore for 0 schematic-parity warnings
    ki_fp_map = {c["ref"]: c["fields"]["ki_fp_filters"] for c in comps if c["fields"].get("ki_fp_filters")}
    for ref_k, fval in ki_fp_map.items():
        pat = r'(\(property "Reference" "' + re.escape(ref_k) + r'".*?\n\t\t\))'
        if f'(property "Reference" "{ref_k}"' in pcb_txt:
            rep = (
                f'\\1\n\t\t(property "ki_fp_filters" "{fval}"\n'
                f'\t\t\t(at 0 0 0)\n\t\t\t(layer "F.Fab")\n\t\t\t(hide yes)\n'
                f'\t\t\t(effects (font (size 1 1) (thickness 0.15)))\n\t\t)'
            )
            pcb_txt = re.sub(pat, rep, pcb_txt, count=1, flags=re.S)
    OUT_PCB.write_text(pcb_txt, encoding="utf-8")

    # Reload cleanly to verify
    board2 = pcbnew.LoadBoard(str(OUT_PCB))
    print(json.dumps({
        "footprints_total": len(board2.GetFootprints()),
        "pofv_thermal_vias": n_vias,
        "zones": board2.GetAreaCount(),
        "fcu_local_pours": n_fcu_pours,
        "placement": place_stats,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
