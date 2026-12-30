# RA8D2 Espresso Controller — UI & Display Carrier Schematic (`RA8FW-2090`)

Headless **KiCad 10** 6-sheet hierarchical schematic for the **Gaggia Classic E24 (`SIN035R`)** display head carrier PCB (`105 x 70 mm` 4-layer SELV envelope matching `ra8-espresso-controller/mechanical/build_enclosure.py`, `RefDes 1-199` / `300-399`, **ZERO external SDRAM**).

## Sheets (`espresso_ui_rev1.kicad_sch`)

| # | Sheet File | Contents |
| --- | --- | --- |
| 1 | `espresso_ui_rev1.kicad_sch` | Root block diagram, zero-SDRAM (`2 MB` on-chip SRAM + `1 MB` MRAM A/B OTA) & RF keepout callouts |
| 2 | `sheet_02_ra8d2_power_clk_debug.kicad_sch` | `RA8D2` (`R7KA8D2KFLCAC` 289-BGA) power/decoupling, `TPS563201DDCR` 5V->3.3V 3A SELV buck, `ABS07-32.768KHZ-1-T` + `CR2032` `VBATT` RTC, 24 MHz crystal, 10-pin ARM SWD (`J4`), USB-C DFU (`J3`), test points (`TP1..TP6`) |
| 3 | `sheet_03_ra8d2_io_pinmux.kicad_sch` | All 73 active `RA8D2` 289-BGA I/O signals locked ball-for-ball to `ra8-espresso-controller/specs/pinmux.json` (zero SDRAM pins) |
| 4 | `sheet_04_esp32c6_radio.kicad_sch` | `ESP32-C6-WROOM-1-N8` with mandatory PCB RF antenna keepout callout (aligns with removable ASA/PETG rear RF cap from `RA8FW-2091`), SPI/SDIO + `HANDSHAKE`/`DATA_READY`, UART recovery header (`J6`), `EN`/`IO9` in-system recovery |
| 5 | `sheet_05_display_tft_bias.kicad_sch` | `ER-TFT070-6` 50-pin Parallel RGB FPC (`J1`), GT911 Capacitive Touch I2C header (`J2`), `TPS65150RGER` triple LCD bias PMIC (`AVDD 9.6V`, `VGH 18V`, `VGL -6V`), `TPS61169DCKR` PWM CC LED backlight driver |
| 6 | `sheet_06_rotary_harness.kicad_sch` | Optional side EC11 rotary push-encoder (`SW1`) with RC debounce, 26-pin keyed shielded `10–15 cm` inter-board harness (`J5`) mating to `ra8-espresso-controller/hv/`, optional DNP `NAU7802` scale I2C header (`J7`) |

## Headless Exports & Verification (`exports/`)

- `exports/espresso_ui_erc.json` — `kicad-cli sch erc --format json --severity-all` (**0 errors, 0 warnings**)
- `exports/espresso_ui_bom.csv` — `kicad-cli sch export bom` (**0 blank fields, 0 forbidden parts**)
- `exports/espresso_ui_netlist.net` — `kicad-cli sch export netlist`
- `exports/sheets/*.png` — High-DPI rendered PNG of every schematic sheet for visual audit
