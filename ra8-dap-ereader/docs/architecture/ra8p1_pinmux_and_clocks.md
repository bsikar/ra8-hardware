# RA8P1 (R7KA8P1KFLCAC#UC0) Rev 1 Pinmux, Voltage Domains & Clock Tree

**Issue:** `RA8HW-78` (Architecture)  
**Target MCU:** Renesas `R7KA8P1KFLCAC#UC0` (`PLBG0289JA-A` / 289-LFBGA, 12x12 mm, 0.65 mm pitch; 199 I/O port balls + 90 power/PHY/dedicated balls)  
**Pinout Authority:** [`docs/reference/ra8p1_bga289_mipi.txt`](../reference/ra8p1_bga289_mipi.txt) (Renesas RA8P1 Group Datasheet `R01DS0439EJ`, Section 1.7 Table 1.17)  
**Machine-Readable Spec:** [`specs/ra8p1_pinmux.json`](../../specs/ra8p1_pinmux.json)  
**Automated Checker:** [`scripts/check_pinmux.py`](../../scripts/check_pinmux.py)  
**Cross-References:** [`specs/specialty_modules.json`](../../specs/specialty_modules.json), [`specs/power_budget.json`](../../specs/power_budget.json)

---

## 1. Voltage Domains & Power/Dedicated Balls (90 Balls)

All 199 I/O port pins operate in the switched `+3V3_MCU` (3.3 V nominal, 3.20–3.40 V) domain.

| Domain | Nominal | Range | RA8P1 Balls | Notes |
| --- | --- | --- | --- | --- |
| `+3V3_MCU` | 3.30 V | 3.20–3.40 V | `VCC_01..10`, `VCC2_11..15`, `VCC_DCDC` (`A10,A11,B10,B11`), `AVCC0` (`R9`), `VREFH/VREFH0` (`U9,U10`), `VCC_USB` (`U17`), `VCC_USBHS` (`H15`), `AVCC_USBHS` (`K15`), `AVCC_MIPI` (`T4`), `RES` (`D5` PU) | **Mandatory >=3.00 V** on both `VCC` and `VCC2` for 16-bit SDRAM (`IS42S16320F-6BLI`, `DQ0..DQ15`, `DQM0..1`, `64 MiB`; RA8P1 Datasheet Table 2.2/2.4; upstream `U221` `R274=32.4k` -> `3.392 V` nom). |
| `+1V8_MIPI_HOST` | 1.80 V | 1.75–1.85 V | `VCC18_MIPI` (`R2`) | Sourced from `LT3042IMSE#PBF` enabled by `CAM_PWR_EN`. |
| `+3V3_AON` | 3.30 V | 3.20–3.40 V | `VBATT` (`M16`) | Preserves RTC & `SOMCR.SODRV` sub-oscillator drive state across main rail shutdown. |
| `GND` | 0 V | 0 V | `VSS_01..15`, `VSS0..11`, `VSS_DCDC` (`A9,B9`), `AVSS0` (`R10`), `VREFL/VREFL0` (`T9,T10`), `VSS_USB` (`T17`), `VSS1_USBHS` (`J17`), `VSS2_USBHS` (`J16`), `VSS_MIPI` (`R3`) | Unified low-impedance reference plane. |
| `CORE_CAP` | ~1.1 V | — | `VCL0..11` | Core decoupling capacitors to `VSS` per hardware manual. |
| `DCDC_IND` | — | — | `VLO` (`A7,A8,B7,B8`) | Internal buck DCDC inductor output node. |
| `MIPI_PHY` | 1.2 V D-PHY | — | `MIPI_DL0_P/N` (`T1/U1`), `MIPI_DL1_P/N` (`T3/U3`), `MIPI_CL_P/N` (`T2/U2`) | Dedicated 2-lane MIPI CSI-2 `VIN0` to Raspberry Pi Camera Module 3 (`Sony IMX708` 12 MP PDAF on `J304`). |
| `USBHS_PHY` | 3.3 V HS | — | `USBHS_DP` (`H16`), `USBHS_DM` (`H17`), `USBHS_RREF` (`J15`) | Dedicated 480 Mbps USB-HS to `USB2513B-AEZG` 3-port HS hub (Port 3 -> Port-B passthrough via U216 TS3USB221ARSER, `USB_PORTB_HUB_EN` on `P806/T14`) Port 1 (Port 2 -> `XU316`; `USB_HUB_RESET_N` on `PD07/E15`). |

**External 1.8 V Level Translation & Power-Off Isolation:** `TT21100-56LQI44` capacitive touch operates at 1.8 V I/O (`VDD_TOUCH_1V8`) and requires `Ioff`-rated external isolation (`TI PCA9306DCUR` gated by `EN = TP_PWR_EN` on `I2C_SENS`, plus `2x TI SN74AXC1T45DBVR` on `TP_INT_N` and `TP_XRES_N`) so powered-off touch rails (`0 V`) never clamp `I2C_SENS` or suffer ESD backfeed.

---

## 2. Rev 1 Reclaimed Signals (Dead Drops Removed)

All dead Rev 1 reservations from the archived `ereader_rev1` schematic (`RA8HW-A-53` / `RA8HW-A-40`) have been purged and cleanly reassigned:

| Dropped Archive Interface | Archived Balls / Ports | Rev 1 Reassignment |
| --- | --- | --- |
| Front CEU Camera (`CEU_D0..D7`, `HREF`, `PCLK`, `VSYNC`) | `P206/B15`, `P902/E9`, `P909/B14`, `P908/B13`, `P907/A15`, `P906/A13`, `P905/A14`, `P703/G14`, `PB03/D16`, `PB04/D13`, `PB02/E13` | `FLASH_STROBE` (`TPS61052 FLASH_SYNC`), `EPD_D3`, `SPARE_P909` (`FLASH_TORCH_EN` retired), `SPARE_P908` (`FLASH_HWEN` retired), `EPD_VCOM_CTRL`, `EPD_PWRUP`, `EPD_WAKEUP`, `TP_XRES_N`, `BT_UART_TX`, `BT_RESET_N`, `BT_UART_RX` |
| 256 MiB SPI NAND (`W25N02KVZEIR`, `SCI4_C` reservation) | `P515/P15`, `P514/R14`, `P714/N14`, `P715/T15` | `EPD_CKH` (`LCD_CLK_B`), `EPD_OEH`, `EPD_XON`, `EPD_OEV` |
| Relocated singletons for contiguous EPD & `IIC2_A` | `P903/D9` (`POWER_KILL_N`), `P708/N12` (`SD_IO_REQ`), `P709/P16` (`CAM_PWR_REQ`) | `P903/D9` -> `EPD_D2` (`LCD_DATA2_B`), `POWER_KILL_N` -> `P207/A17`; `P709/P708` -> `IIC2_A` (`I2C_PWR`), `SD_IO_REQ` -> `P414/L13`, `CAM_PWR_EN` -> `P415/R15` |

---

## 3. Complete Subsystem Pinmux

### 3.1 Proven External Memory & Storage (65 Balls)
- **16-bit SDRAM (`IS42S16320F-6BLI`, 64 MiB, 39 balls, `+3V3_MCU`):**
  - `SDRAM_A0..A12`: `PA04/D1 (A1)`, `PA03/G2 (A2)`, `PA02/F1 (A3)`, `PA01/H4 (A4)`, `PA00/G1 (A5)`, `P503/H2 (A6)`, `P504/H1 (A7)`, `P505/H3 (A8)`, `P506/J1 (A9)`, `P507/J2 (A10)`, `P508/J3 (A11)`, `P509/J4 (A12)`, `P510/K3 (A13)`
  - `SDRAM_BA0..BA1`: `P608/K2 (A14)`, `PD00/K4 (A15)`
  - `SDRAM_DQ0..DQ7`: `P302/A5`, `P301/C4`, `P300/B5`, `P112/A4`, `P113/A2`, `P114/B3`, `P115/A3`, `P609/A1`
  - `SDRAM_DQ8..DQ15`: `PA11/B4`, `PA12/B2`, `PA13/C3`, `PA14/D4`, `P610/D3`, `P611/D2`, `P612/E4`, `P613/C2`
  - Control: `SDRAM_CKE` `PA06/C1 (CKE)`, `SDRAM_CLK` `PA15/E1 (SDCLK)`, `SDRAM_DQM0..1` `P614/E3`, `PA05/G3`, `SDRAM_WE_N` `PA08/F3`, `SDRAM_CAS_N` `PA09/F4`, `SDRAM_RAS_N` `PA10/F2`, `SDRAM_CS_N` `P813/B1 (SDCS)`
- **64 MiB Octal NOR Flash (`IS25LX512M-JHLE`, `OSPI0`, 12 balls):**
  - `NOR_CS_N` `P104/M6 (OM_0_CS1)`, `NOR_CK_HOST` `P808/U5 (OM_0_SCLK)`, `NOR_DS_HOST` `P801/P6 (OM_0_DQS)`, `NOR_DQ_HOST0..7` `P100/U6`, `P803/P7`, `P103/R4`, `P101/R5`, `P102/P5`, `P800/T6`, `P802/R6`, `P804/R7`, `NOR_INT_N` `P105/N7 (IRQ0)`. (`RESET#` shares `MCU_RESET_N`).
- **Internal 64 Gbit SD NAND (`ZDSD64GLGEAG-R`, `SCI7_C` SPI, 4 balls):**
  - `INT_SD_CS_N` `PC00/M1`, `INT_SD_SCK` `PC02/L2` (`33R` `R164`), `INT_SD_MOSI` `PC03/L1` (`47k` PU `R166`), `INT_SD_MISO` `PC04/L3` (`47k` PU `R169`).
- **4-bit microSD (`DM3AT-SF-PEJM5`, `SDHI1_B`, 10 balls):**
  - `SD_CLK` `P400/P17 (SD1CLK_B)`, `SD_CMD` `P401/N17 (SD1CMD_B)`, `SD_DAT0..3` `P402/L14`, `P403/H13`, `P404/J13`, `P405/G12`, `SD_CD_N` `P406/F14 (SD1CD/IRQ31)`, `SD_PWR_EN` `P106/N6 (GPIO_OUT)`, `SD_IO_REQ` `P414/L13 (GPIO_OUT)`, `SD_READY` `P407/R17 (GPIO_IN)`.

### 3.2 Direct-Drive 8-bit Parallel EPD (`VD1405-FOH / ED060KHE`) & `TPS651851` (22 Balls)
Zero SDRAM conflicts — supports **both** `GLCDC + GPT` hybrid drive (`LCD_DATA0_B..7_B` on Port 9 + `LCD_CLK_B` + `LCD_TCON0/1/3_B` + `GPT13/GPT12/GPT2`) and `epdiy`-style `GPT + DMAC` atomic `PORT9.PCNTR3` DMA-to-port fallback (`P515/GTIOC13A` + `PORT9.PCNTR3` 32-bit writes):

| Signal | Port / Ball | Table 1.17 Function | ED060KHE / TPS651851 Pin | Notes |
| --- | --- | --- | --- | --- |
| `EPD_D0..D7` | `P914/E5`, `P915/A6`, `P903/D9`, `P902/E9`, `P910/E11`, `P911/C12`, `P912/D12`, `P913/E12` | `LCD_DATA0_B..LCD_DATA7_B` | `FH34S` pins 13..20 | All on Port 9 (GLCDC `CLUT8` -> Parallel RGB888 `B[7:0]`, or atomic `PORT9.PCNTR3` LUT DMA) |
| `EPD_CKH` | `P515/P15` | `LCD_CLK_B` | `FH34S` pin 8 | Source driver shift clock (`GTIOC13A` in DMA-to-port fallback) |
| `EPD_SPH` | `P904/A16` | `GPIO_OUT` | `FH34S` pin 12 | Source start pulse (Port 9 bit 4 for atomic `PORT9.PCNTR3` DMAC with `EPD_D0..D7`) |
| `EPD_LEH` | `P110/C8` | `GTIOC9B` | `FH34S` pin 10 | Source latch enable (ECO Rev 1: moved from `P814/U16` to eliminate dual-PMR USBFS hijack) |
| `EPD_CKV` | `P815/T16` | `GTIOC8A` | `FH34S` pin 28 | Gate shift clock (`GPT8` dedicated; `P814` left `NC` with `PMR=0`) |
| `EPD_SPV` | `P513/R13` | `LCD_TCON3_B` | `FH34S` pin 29 | Gate start pulse (`STVA` in GLCDC; `GPIO_OUT` in DMA fallback) |
| `EPD_OEH` | `PA07/G4` | `GTIOC7A` | `FH34S` pin 11 | Source output enable (ECO Rev 1: moved from `P514/R14` so `EPD_CKH` owns `GPT13` exclusively) |
| `EPD_OEV` | `P715/T15` | `GTIOC12A` | `FH34S` pin 27 | Gate output enable (GPT/GPIO) |
| `EPD_XON` | `P714/N14` | `GTIOC12B` | `FH34S` pin 25 | All-gate-on / Eclipse strap |
| `EPD_BORDER` | `P713/N16` | `GTIOC2A` | `FH34S` pin 31 | Border control |
| `EPD_WAKEUP` | `P905/A14` | `GPIO_OUT` | `TPS651851 WAKEUP` | PMIC wake |
| `EPD_PWRUP` | `P906/A13` | `GPIO_OUT` | `TPS651851 PWRUP` | HV rail sequence enable |
| `EPD_VCOM_CTRL` | `P907/A15` | `GPIO_OUT` | `TPS651851 VCOM_CTRL` | VCOM switch enable |
| `EPD_PWRGOOD` | `P500/U7` | `GPIO_IN` | `TPS651851 PWRGOOD` | HV rail power-good |
| `EPD_INT_N` | `P001/T13` | `IRQ7-DS` | `TPS651851 INT#` | Thermal/fault interrupt |

### 3.3 Capacitive Touch (`TT21100`) & Frontlight (`Dual TPS61165`) (5 Balls + `I2C_SENS`)
- `TP_PWR_EN`: `P502/T7` (`GPIO_OUT`) — enables `VDD_TOUCH_1V8` + `VDDA_TP` load switches and `PCA9306DCUR` `EN`.
- `TP_XRES_N`: `P703/G14` (`GPIO_OUT`, via `SN74AXC1T45DBVR` `Ioff`-rated 3.3 V -> 1.8 V) — `TT21100` pin 3 `XRES`.
- `TP_INT_N`: `P000/U13` (`IRQ6-DS`, via `SN74AXC1T45DBVR` `Ioff`-rated 1.8 V -> 3.3 V) — `TT21100` pin 4 `INT#`.
- `I2C_SENS` (`0x24`, `P410/K13` & `P409/R16`): isolated behind `TI PCA9306DCUR` (`EN = TP_PWR_EN`, 4.7k PU to `VDD_TOUCH_1V8`).
- `FL_COOL_PWM`: `P810/M9` (`GTIOC10A`, 100k PD) — Cool 7-LED `TPS61165 CTRL`.
- `FL_WARM_PWM`: `P811/N8` (`GTIOC10B`, 100k PD) — Warm 6-LED `TPS61165 CTRL`.

### 3.4 Rear Camera (`Raspberry Pi Camera Module 3 / Sony IMX708`) & Flash/Torch (`TPS61052DRCT`)
- **MIPI CSI-2 (`VIN0`):** `MIPI_DL0_P/N` (`T1/U1`), `MIPI_DL1_P/N` (`T3/U3`), `MIPI_CL_P/N` (`T2/U2`) -> `J304` (`TE 1-1734248-5`).
- **`IIC1_CAM` (`0x1A` `IMX708` + `0x0C` `DW9807` VCM AF):** `CAM_SCL` `P512/P13` (`SCL1_A*1`), `CAM_SDA` `P511/U15` (`SDA1_A*1`), isolated via `U328` `PCA9306DCUR` (`R390=200k`, `C377=100pF` C0G; Audit C1 fix avoiding `TCA9617B` `V_OLB` hazard into `1.8 V` sensor side).
- **`CAM_PWR_EN`:** `P415/R15` (`GPIO_OUT`) -> enables `CAM_3V3` + `+1V8_MIPI_HOST` LDOs and `SN74LVC1G97DBVR` (`PWUP = CAM_PWR_EN AND MCU_RESET_N` via `R374=220k`/`C367=1uF` RC delay). No host MCLK needed (onboard `24.000 MHz` XVCLK).
- **Rear Flash/Torch (`TPS61052DRCT` 10-VSON 3x3 mm, `I2C_PWR 0x33`):** `FLASH_STROBE` `P206/B15` -> `FLASH_SYNC` (`100k` PD; `LOW`=torch, `HIGH`=flash; `ENVM` `100k` PD; POR shutdown `0.3 uA`). (`P908/B13` & `P909/B14` returned to `SPARE`.)

### 3.5 Radio (`ESP32-C6-WROOM-1-N8`, 15 Balls)
- **4-bit `SDHI0_C` (via 3.3 V bilateral isolation):** `RADIO_SDIO_CLK` `PD05/C16 (SD0CLK_C)`, `RADIO_SDIO_CMD` `PD04/C14 (SD0CMD_C)`, `RADIO_SDIO_D0..D3` `PD03/C15`, `PD02/B17`, `PD01/B16`, `P111/E8`.
- **Service / AT `SCI0_B` UART:** `RADIO_UART_TX` `P603/P1 (TXD0_B)`, `RADIO_UART_RX` `P602/P2 (RXD0_B)`, `RADIO_UART_RTS` `P604/N2 (CTS_RTS0_B)`, `RADIO_UART_CTS` `P605/N1 (CTS0_B)`.
- **Control:** `WIFI_PWR_EN` `P707/F16`, `RADIO_RESET_REQ_N` `P706/E17` (`EN`), `RADIO_BOOT` `P601/P4` (`GPIO9`), `RADIO_DATA_READY` `P704/G13 (IRQ26)`, `RADIO_HANDSHAKE` `P705/F17`.

### 3.6 Audio (`XU316`, `FSC-BT1058`, `ES9039Q2M`, `SSI1_B`, Headphone Amp)
- **XMOS `XU316-1024-QF60B-C24` & `USB2513B-AEZG` Hub:** `USBHS` (`H16/H17/J15`) -> `USB2513B-AEZG` Port 1 (Port 2 -> `XU316`) + `USB_HUB_RESET_N` `PD07/E15` (replaces `USB_MUX_SEL`) + `USBHS_OVRCURA` `PD06/C17`; `I2C_SENS` (`0x42` fw-defined, behind `TCA9617BDCUR`); `XU_CORE_EN` `PB00/E16`, `XU_RESET_N` `P710/M13`, `XU_CLK_SEL` `P711/N15`, `XU_INT_N` `P012/P9 (IRQ15)`.
- **Feasycom `FSC-BT1058` (`QCC5181`, w/ 0-ohm DNP bypass option):** `SCI5_C` UART `BT_UART_TX` `PB03/D16`, `BT_UART_RX` `PB02/E13`, `BT_UART_RTS` `PB06/E14`, `BT_UART_CTS` `PB05/D15`; `BT_PWR_EN` `PB07/D14`, `BT_RESET_N` `PB04/D13`, `BT_SYS_CTRL` `PB01/D17` (100k PD). I2S lines route to digital audio mux.
- **RA8P1 Local `SSI1_B`:** `AUDIO_SSI_DATA` `P700/F12 (SSIDATA1_B)`, `AUDIO_SSI_LRCLK` `P701/F15 (SSILRCK1_B)`, `AUDIO_SSI_BCLK` `P702/F13 (SSIBCK1_B)` (slave mode <=192 kHz).
- **Audio Rails, Mux, Protection & Jacks:** `AUDIO_DIG_EN` `P712/N13` (also enables `U404` `TCA9617BDCUR` I2C isolator), `AUDIO_AUX_EN` `P107/N5`, `AUDIO_AUX_PG` `PC14/F5`, `AUDIO_DESK_EN` `P809/T5` (HW gated by `AUDIO_FAULT_N` & `MAIN_PWR_EN`), `AUDIO_HP_RAIL_SEL` `P812/P8` (Low=±8.5 V, High=±12 V), `AUDIO_GAIN_SEL` `P606/N3`, `AUDIO_MUTE_RELAY_N` `P600/P3`, `AUDIO_OUT_SEL` `PC15/K1`, `AUDIO_SRC_SEL0` `P304/D10`, `AUDIO_SRC_SEL1` `P305/C10`, `HP_JACK_DET_35_N` `P009/P11 (IRQ13-DS)`, `HP_JACK_DET_44_N` `P010/P10 (IRQ14)`, `AUDIO_FAULT_N` `P008/U11 (IRQ12-DS)`, `AUDIO_ADC_INT_N` `PC13/J5 (IRQ1)`, `AUDIO_THERM_ALERT_N` `P805/P12 (IRQ30)`, `JACK35_MOIST_ADC` `P003/R12`, `JACK44_MOIST_ADC` `P007/T12`. `ES9039Q2M` (`0x48`) controlled on `I2C_SENS` behind `U404` (`TCA9617BDCUR`) -> `U424` (`PCA9306DCUR`, Audit C1 fix); `TLV320ADC5120` (`0x4E`) on `I2C_AUDIO_DIG` behind `U404` (`SDOUT` routes to `XU316.9`).

### 3.7 2S Power, USB-PD, Wet-Port & 6 Tactile Buttons + Sensors

| Signal | Port / Ball | Function / IRQ | Deep-Standby Wake | Target / Source |
| --- | --- | --- | --- | --- |
| `POWER_BUTTON_N` | `P303/B6` | `IRQ29-DS` | `DPSIER5.DIRQ29E` | `LTC2954ITS8-1 INT#` (5V-tol) |
| `PAGE_PREV_N` | `P309/A12` | `IRQ25-DS` | `DPSIER5.DIRQ25E` | SW2 Page Prev |
| `PAGE_NEXT_N` | `P310/E10` | `IRQ24-DS` | `DPSIER5.DIRQ24E` | SW3 Page Next |
| `VOL_DOWN_N` | `P311/B12` | `IRQ23-DS` | `DPSIER4.DIRQ23E` | SW4 Volume Down |
| `VOL_UP_N` | `P307/C11` | `IRQ27-DS` | `DPSIER5.DIRQ27E` | SW5 Volume Up |
| `CAM_SHUTTER_N` | `P909/B14` | `IRQ21-DS` | `DPSIER4.DIRQ21E` | SW305 Photo Shutter (Camera Control) |
| `COVER_INT_N` | `P412/M12` | `IRQ20-DS` | `DPSIER4.DIRQ20E` | `DRV5032FADBZR` Hall cover sensor |
| `SENS_INT1` | `P306/D11` | `IRQ28-DS` | `DPSIER5.DIRQ28E` | `LIS2DTW12TR` accel INT1 |
| `ALS_INT_N` | `P011/N10` | `IRQ16` | — | `OPT4001DTSR` ambient light INT# |
| `POWER_KILL_N` | `P207/A17` | `GPIO_OD` | — | `LTC2954ITS8-1 KILL#` |
| `PD_INT_N` | `P002/U14` | `IRQ8-DS` | — | `TPS25751SRSMR I2Ct_IRQ#` |
| `WET_PORT_FAULT_N` | `P006/U12` | `IRQ11-DS` | — | Wet-port latch / `TPS25751` SBU |
| `PD_PWR_GOOD` | `P411/M14` | `GPIO_IN` | — | `TPS25751` >=9 V/15 V PD valid |
| `CHG_INT_N` | `P004/T11` | `IRQ9-DS` | — | `BQ25798RQMR INT#` |
| `CHG_CE_N` | `P308/C9` | `GPIO_OUT` | — | `BQ25798RQMR CE#` (wet-inhibited; relocated from `P408`) |
| `VBUS_DET` | `P408/M15` | `USBHS_VBUS` | — | `U205` clamped `3.3 V` USB attach flag (`R219=33k`/`R220=100k`/`D203=MM3Z5V1`) |
| `USB_PORTB_HUB_EN` | `P806/T14` | `GPIO_OUT` | — | `U216` Port-B hub passthrough select (`USB2513B` Port 3) |
| `USB_PORT_SEL` | `PC10/M5` | `GPIO_OUT` | — | Stage-1 `U208` Port A/B select (`0=Port A`, `1=Port B`) |
| `USB_OTG_A_EN` / `USB_OTG_B_EN` | `PC09/L4`, `PC08/M4` | `GPIO_OUT` | — | Port A / Port B `TPS2553` 5 V OTG source enables |
| `USB_OTG_FAULT_N` | `PC11/H5` | `IRQ3` | — | Wired-OR `TPS2553` OTG fault |
| `PD_B_PWR_GOOD` / `PD_B_INT_N` | `PC05/L5`, `P312/C13` | `GPIO_IN` / `IRQ22-DS` | `DPSIER4` | Port B `U201B` `TPS25751S` PG & interrupt |
| `WET_PORT_B_FAULT_N` | `PC12/G5` | `IRQ2` | — | Port B hardware wet-port inhibit status |
| `CHG_STAT` | `P413/P14` | `GPIO_IN` | — | `BQ25798RQMR STAT` |
| `GAUGE_ALERT_N` | `P005/R11` | `IRQ10-DS` | — | `MAX17261METD+T ALRT#` (alt `BQ28Z610`) |
| `PERIPH_5V_EN` | `P501/R8` | `GPIO_OUT` | — | `TPS629210DRLR +5V0_PERIPH EN` |

*(Clocks/Debug/Boot: `P212/K17` EXTAL, `P213/K16` XTAL, `P215/L17` XCIN, `P214/L16` XCOUT, `P210/C6` SWDIO, `P211/D6` SWCLK, `P208/C7` TDI, `P209/E7` TDO/SWO, `P201/E6` MD, `P200/C5` NMI; 14 unassigned port balls remain explicitly marked `SPARE`.)*

---

## 4. Complete I2C Bus Map (Zero Multi-Master, Zero Collisions, Full Power-Off Isolation)

All 27 active interrupt inputs use strictly unique `IRQn` channels (including `7` `-DS` deep-standby wake channels), and all 5 I2C buses (`I2C_PD_LOCAL` + `I2C_PDB_LOCAL` + 3 single-master MCU `IIC` buses, 17 total devices) have zero 7-bit address collisions and explicit isolation on every power-gated target:

| Bus | Controller / Peripheral | Pins (SCL / SDA) | Speed | Pull-Up Rail / R | Devices (7-bit Address) & Isolation |
| --- | --- | --- | --- | --- | --- |
| `I2C_PD_LOCAL` | `U201` `TPS25751SRSMR` Port A (`I2Cc` private) | Local to PD-A + Chg + EEPROM | 400 kHz | `LDO_3V3` / 2.2k | `0x50` `CAT24C512WI-GT3` (Port A patch EEPROM), `0x6B` `BQ25798RQMR` (RA8P1 uses `I2Cr`/`I2Cw` proxy via `0x20`) |
| `I2C_PDB_LOCAL` | `U201B` `TPS25751SRSMR` Port B (`I2Cc` private) | Local to PD-B + EEPROM | 400 kHz | `LDO_3V3_B` / 2.2k | `0x50` `CAT24C512WI-GT3` (`U202B` Port B patch EEPROM) |
| `I2C_PWR` | `RA8P1 IIC2_A` (single-master) | `P709/P16` (`SCL2_A*1`) / `P708/N12` (`SDA2_A*1`) | 400 kHz | `+3V3_MCU` / 2.2k | `0x20` `TPS25751SRSMR` Port A, `0x21` `TPS25751SRSMR` Port B, `0x33` `TPS61052DRCT`, `0x36` `MAX17261METD+T`, `0x49` `TMP1075DGKR`, `0x68` `TPS651851RSLR` (isolated via `U301` `PCA9306DCUR`, `R378=200k`/`C375=100pF` to `+3V3_EPD_LOGIC`) |
| `I2C_SENS` | `RA8P1 IIC0_A` (single-master) | `P410/K13` (`SCL0_A*1`) / `P409/R16` (`SDA0_A*1`) | 400 kHz | `+3V3_MCU` / 4.7k | `0x18` `LIS2DTW12TR`, `0x44` `OPT4001DTSR` (`+3V3_MCU` trunk); `0x24` `TT21100` (1.8 V behind `U304` `PCA9306DCUR`, `EN=TP_PWR_EN`); `0x42` `XU316` & `0x4E` `TLV320ADC5120` (`+3V3_AUDIO_DIG` behind `U404` `TCA9617BDCUR`); `0x48` `ES9039Q2M` (`+3V3_DAC_AVCC` behind `U404` `TCA9617BDCUR` -> `U424` `PCA9306DCUR`) |
| `IIC1_CAM` | `RA8P1 IIC1_A` (single-master) | `P512/P13` (`SCL1_A*1`) / `P511/U15` (`SDA1_A*1`) | 400 kHz | `+3V3_MCU` / 4.7k | `0x1A` `Sony IMX708` (RPi Camera Module 3) & `0x0C` `DW9807` VCM AF (isolated via `U328` `PCA9306DCUR`, `R390=200k`/`C377=100pF` to `CAM_3V3`) |

---

## 5. Complete Clock Tree

1. **24.000 MHz Main Oscillator (`Y1`, Murata `XRCGB24M000F3M19R0`):**
   - Pins: `P212/K17` (`EXTAL`), `P213/K16` (`XTAL`); `CL = 6 pF`, `C35 = C36 = 8 pF` NP0 (`TDK C1005NP01H080D050BA`), assumed `C_stray = 2 pF`, `ESR <= 100 ohm`, `drive <= 300 uW`.
   - Feeds RA8P1 `PLL1`/`PLL2` -> CPU0/CPU1, MRAM, `SDRAMC` (`PA15`), `OSPI0` (`P808`), `GLCDC` (`P515`), `SDHI0/SDHI1`, `USBHS`, `IIC0/1/2`, `SCI0/SCI5`, `GPT2/10/12/13`.
   - Separate dedicated `24.000 MHz` crystal feeds `USB2513B-AEZG` (`+3V3_USB`).
2. **32.768 kHz Sub-Oscillator (`Y2`, Abracon `ABS07-LR-32.768KHZ-6-1-T`):**
   - Pins: `P215/L17` (`XCIN`), `P214/L16` (`XCOUT`), `VBATT` (`M16`, `+3V3_AON`); `CL = 6 pF`, `C37 = C38 = 4 pF` NP0 (`TDK C1005NP01H040C050BA`), assumed `C_stray = 4 pF`, `SOMCR.SODRV = 10b` (low-power mode 2).
3. **45.1584 MHz / 49.152 MHz Audio Master Clock Bank (`+3V3_AUDIO_DIG`):**
   - Dual ultra-low-phase-noise oscillators selected by `XU_CLK_SEL` (`P711/N15`): `45.1584 MHz` (44.1 kHz family) and `49.152 MHz` (48 kHz family), driving `XU316` and `ES9039Q2M` `XI/MCLK`.
   - `RA8P1 SSI1_B` (`P700/P701/P702`) operates in **I2S slave mode** clocked by `XU316` for <=192 kHz local playback (within the documented 12.5 MHz SSI limit); PCM384/768 & DSD512 stream over `USBHS` -> `XU316`.
4. **Camera Clock (24.000 MHz Onboard `RPi Camera Module 3` `XVCLK`):**
   - Raspberry Pi Camera Module 3 (`Sony IMX708`) includes an onboard `24.000 MHz` oscillator (`host_mclk_required = false`), feeding `IMX708` PLL -> 2-lane MIPI CSI-2 into RA8P1 `VIN0` (`MIPI_CL_P/N`, `MIPI_DL0/1_P/N`).

---

## 6. Automated Verification

Run from the repository root:

```powershell
python3 ra8-dap-ereader/scripts/check_pinmux.py
```

Expected: exit code `0`, confirming 289/289 balls (185 active + 14 spare + 90 dedicated), Table 1.17 exact token compliance, 27 unique IRQs (7 `-DS` deep-standby wake), 8 unique `GTIOC*` channels, 5 I2C buses / 17 devices (0 multi-master collisions, 7 power-gated targets explicitly isolated), 0 dead Rev 1 drops, and 100% bidirectional parity with `specs/specialty_modules.json` and `specs/power_budget.json`.

---

## 7. ECO Rev 1 Pinmux & Hardware Updates (2026-12-26)

- **`EPD_LEH`:** Moved `P814/U16 -> P110/C8` (`GTIOC9B`) to eliminate dual-PMR=1 USBFS hijack with `P815/T16` (`EPD_CKV`, `GTIOC8A`). `P814` is `NC`.
- **`EPD_OEH`:** Moved `P514/R14 -> PA07/G4` (`GTIOC7A`) so `EPD_CKH` (`P515/P15`) owns `GPT13` exclusively.
- **`AUDIO_THERM_ALERT_N`:** Moved `P108/D8` (`IRQ24` collision w/ `PAGE_NEXT_N`) `-> P805/P12` (`IRQ30`).
- **`AUDIO_ADC_INT_N`:** Moved `P908/B13` (`IRQ11` collision w/ `WET_PORT_FAULT_N`) `-> PC13/J5` (`IRQ1`).
- **`USB_PORTB_HUB_EN`:** Added on `P806/T14` (`GPIO_OUT`, `R272=10k` PD) driving `U216` (`TS3USB221ARSER`) for Port-B USB 2.0 hub passthrough (`U203` upgraded `USB2512B-AEZG -> USB2513B-AEZG`).
- **I2C Domain Isolators (Audit C1 Fix):** `U301` (`display_epd`, `TPS651851` `V_IL(max)=0.40 V`), `U328` (`camera`, `1.8 V` `IMX708`), and `U424` (`audio_dac_iv`, `ES9039Q2M`) reverted from `TCA9617BDCUR` (`V_OLB = 0.52 V` static offset hazard) to 0 V-offset `PCA9306DCUR` (`200 kΩ` bias + `100 pF` C0G filter on `R378/C375`, `R390/C377`, `R559/C514`). `U404` (`audio_digital`, `I2C_SENS -> I2C_AUDIO_DIG`) remains `TCA9617BDCUR` (`R556=0R`, `C404=100nF`) and `U304` (`touch`, `3.3V<->1.8V`) remains `PCA9306DCUR` (`R317=200k`, `C328=100pF`).
- **Audio Stage:** `U459` swapped `SN74LVC1G17DBVR -> SN74LVC1G14DBVR` (active-LOW 4.4mm jack detect parity); `R560` changed `100k -> 10k` (TI SCES882E); `BUF634AIDDAR` (`U429..U436`) pin 1 (`BW`) floated for Low-Power mode (`1.5 mA/chip`, `0.29 W` idle); AirPods TX added via `U460` (`TMUX1511RSVR`) + `R421B (33R)` + `C421B (100nF)` -> `U405.5 (PCM_IN_PIO19)`.
