# RA8D2 Espresso Controller — UI & Display Carrier Schematic (`RA8FW-2090`)

Headless **KiCad 10** 6-sheet hierarchical schematic for the **Gaggia Classic E24 (`SIN035R`)** display head carrier PCB (`105 x 70 mm` 4-layer SELV envelope matching `ra8-espresso-controller/mechanical/build_enclosure.py`, `RefDes 1-199` / `300-399`, **ZERO external SDRAM**).

## Sheets (`espresso_ui_rev1.kicad_sch`)

| # | Sheet File | Contents |
| --- | --- | --- |
| 1 | `espresso_ui_rev1.kicad_sch` | Root block diagram, zero-SDRAM (`2 MB` on-chip SRAM + `1 MB` MRAM A/B OTA) & RF keepout callouts |
| 2 | `sheet_02_ra8d2_power_clk_debug.kicad_sch` | Single multi-unit `U1` (`R7KA8D2KFLCAC`, `BGA289C65P17X17_1200X1200X138`, 90 dedicated balls + clocks/boot/USB), `TPS563201DDCR` 5V->3.3V 3A buck, `AP2112K-1.8` MIPI LDO, `ABS07-32.768KHZ-1-T` + `CR2032` `VBATT` RTC (`BAT54C` OR), 24 MHz 4-pin crystal, 10-pin ARM SWD (`J4`), USB-C DFU (`J3` + 10k/15k VBUS divider), test points (`TP1..TP7`) |
| 3 | `sheet_03_ra8d2_io_pinmux.kicad_sch` | `U1` Units 2 & 3 — all active `RA8D2` 289-BGA I/O signals locked ball-for-ball to `ra8-espresso-controller/specs/pinmux.json` (zero SDRAM pins, single package `Qty=1`) |
| 4 | `sheet_04_esp32c6_radio.kicad_sch` | `ESP32-C6-WROOM-1-N8` (exact 29 pins) with mandatory PCB RF antenna keepout callout (aligns with removable ASA/PETG rear RF cap from `RA8FW-2091`), SPI + `HANDSHAKE`/`DATA_READY`, UART recovery header (`J6` w/ 1k isolation), `EN`/`IO9` in-system recovery |
| 5 | `sheet_05_display_tft_bias.kicad_sch` | `CFAF800480E3-050SN` 5.0" 800×480 IPS 40-pin+MP Parallel RGB FPC (`J1`, Hirose `FH12-40S-0.5SH(55)` bottom-contact, integrated `ST7262` bias w/ `C65`/`C66` decoupling & `R49` `DISP` PD; drop-in DigiKey alt `NHD-5.0-800480AF-ASXP`), `TPS61169DCKR` PWM CC LED backlight driver (`R38=1.47Ω` -> `138.8 mA @ 12.0 V`) |
| 6 | `sheet_06_rotary_harness.kicad_sch` | Side `EC11` rotary push-encoder (`SW1` w/ MP shield + 1k debounce), 2 dedicated right-angle tactile buttons (`SW4` `BTN_BACK_N` on `P511/U15`, `SW5` `BTN_ACTION_N` on `P512/P13`, C&K `PTS645VM58-2 LFS` + RC debounce + `PESD3V3S1BA` ESD TVS `D10`/`D11`), unified 34-pin keyed shielded Molex Milli-Grid harness (`J5`, `87832-3420`) mating pin-for-pin to `ra8-espresso-controller/hv/` `J209`, optional DNP `NAU7802` scale I2C header (`J7`) |

## Headless Exports & Verification (`exports/`)

- `exports/espresso_ui_erc.json` — `kicad-cli sch erc --format json --severity-all` (**0 errors, 0 warnings**)
- `exports/espresso_ui_bom.csv` — `kicad-cli sch export bom` (**0 blank fields, 0 forbidden parts**)
- `exports/espresso_ui_netlist.net` — `kicad-cli sch export netlist`
- `exports/sheets/*.png` — High-DPI rendered PNG of every schematic sheet for visual audit
