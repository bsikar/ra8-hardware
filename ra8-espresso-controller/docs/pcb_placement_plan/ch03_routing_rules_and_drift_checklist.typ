// ============================================================================
// Chapter 3 — Manual Routing Rules, Silkscreen & Anti-Drift Audit Checklist
// ============================================================================

#import "template.typ": chapter-header, eng_table, callout, verdict_badge

#chapter-header(
  3,
  "Manual Routing Rules, Silkscreen & Anti-Drift Checklist",
  sheets: "KiCad 10 Live GUI Only · Zero Autorouter · Zero Script Saves",
  summary: [
    Routing discipline, manufacturing DFM rules, silkscreen labeling, and checkpoint audit
    criteria governing both PCBs prior to Gerber generation and fabrication release.
  ],
)

== Non-Negotiable Routing & Geometry Standards

- *100% Manual Interactive Routing in Live KiCad 10 GUI:* No autorouter (`Freerouting` or
  built-in) and no Python/script mutations or saves to any `.kicad_pcb` file.
- *Zero 90° bends and zero acid traps:* Every signal corner uses `45°` miters (or curved arcs
  on RF/high-voltage transitions); branch junctions exit perpendicular (`T`) or `≥ 90°` acute-free.
- *Teardrops enabled* on all through-hole pads, vias, and BGA/QFN escapes (except HV barrier
  edges where teardrop extension must never erode `6.0 mm` clearance).
- *Thermal vias & exposed pads:* Solder `U204` (`MAX31865ATP+` EP) and `U10` (`TPS65150RGER` EP)
  to `GND` with `4–5` stitched `0.30 mm` drill vias (tented/plugged on `B.Cu` as appropriate).
- *High-current HV mains (`120 VAC / 15 A`):* Use `≥ 4.5 mm` width or polygon copper pours on
  *both* `F.Cu` and `B.Cu` stitched with multiple `0.6/1.2 mm` vias for `AC_LINE_RAW`,
  `AC_LINE_FUSED`, `AC_HEATER_SAFE`, and `AC_HEATER_OUT`. Keep `AC_LINE*` ↔ `AC_NEUTRAL` separation `≥ 2.5 mm`.
- *High-speed & analog integrity (UI):*
  - `USB_DP`/`USB_DM`: `90 Ω` differential pair over unbroken `In1.Cu` `GND`, skew `< 0.5 mm`.
  - `LCD_R0..7`, `LCD_G0..7`, `LCD_B0..7`, `LCD_CLK`, `HSYNC`, `VSYNC`, `DE`: Length-matched
    within `±2.0 mm` of `LCD_CLK`, continuous `In1.Cu` `GND` reference, zero crossings over `In2.Cu` splits.
  - `RTD_P` / `RTD_N` (HV): Route as a tight symmetric differential pair away from `PS200`, `K200`,
    and `BLDC_PWM`, with `C214` (`100 nF`) straddling the pair right at `U204` pins `10/11`.

== Silkscreen & Safety Markings

#eng_table(
  columns: (22%, 39%, 39%),
  caption: "Required Silkscreen Branding & Regulatory Warnings",
  [Marking], [HV Mains Board (`espresso_hv`)], [UI Display Carrier (`espresso_ui_rev1`)],
  [Repo / Version / Date], [`github.com/bsikar · espresso-hv · Rev 2.0 · 2027-01`], [`github.com/bsikar · espresso-ui · Rev 2.0 · 2027-01`],
  [Safety Warning], [`DANGER: 120VAC LETHAL VOLTAGE — DISCONNECT MAINS` along HV zone border + `HV SIDE` / `SELV SIDE` labels straddling milled slots], [`SELV <= 5V ONLY · RF KEEPOUT — NO COPPER` inside `U2` antenna border],
  [Terminal Labels], [Pin 1 + net function on `J200` (`L/N/PE`), `J211` (`H_SAFE/H_OUT/N`), `J202`, `J203`, `J201`, `J204`, `J205`, `J206`, `J207`, `J209`], [Pin 1 + polarity on `BT1` (`+`/`-`), `J1`, `J2`, `J4` (SWD), `J5`, `J6` (`3V3/TX/RX/EN/IO9/GND`), `J7` (`DNP`)],
  [Fuse Ratings], [`F200: 15A 250VAC 3AB HRC (0326015.MXP)` · `F201: 3.15A T 250VAC`], [Not applicable],
  [Pin-1 / Orientation], [Visible outside courtyard for `U200–U205`, `Q200–Q208`, `D200–D204`], [Visible outside courtyard for `U1`, `U2`, `U9–U12`, `D1–D2`, `D4–D9`, `Y1–Y2`],
)

== Anti-Drift Checkpoint Audit Checklist (Both Boards)

Run these checks at *every gate* — after Placement, at 50% Routing, and at Final Sign-Off:

#eng_table(
  columns: (8%, 40%, 34%, 18%),
  caption: "Mandatory PCB Placement & Routing Gate Checklist",
  [ID], [Check Item], [Pass Criterion], [Gate],
  [G1], [Schematic-to-PCB parity (`F8`)], [`0` missing footprints, `0` unmatched pads, `0` net diffs], [Placement + Final],
  [G2], [Mechanical outline & mounting holes], [HV `130×68` / UI `105×70`; exact M3 / M2.5 pitches & keepouts], [Placement + Final],
  [G3], [HV barrier creepage/clearance/slots], [`≥8.0 mm` creepage, `≥6.0 mm` clearance, `2.4 mm` slots `S1`/`S2`, `0` SELV Cu in HV zone], [Placement + Final],
  [G4], [UI `ESP32-C6` RF keepout], [`0` copper on all 4 layers in `X=72..94, Y=0..8 mm`], [Placement + Final],
  [G5], [KiCad 10 DRC (`kicad-cli pcb drc`)], [`0` errors, `0` unconnected items, `0` schematic parity errors], [Final],
  [G6], [Visual geometry audit (PNG/PDF crops)], [`0` right angles, `0` acid traps, `0` overlapping silkscreen, clean teardrops], [50% + Final],
  [G7], [Repository CI (`8/8` scripts)], [`pinmux`, `power_budget`, `safety`, `full_board` + `--selftest` all EXIT `0`], [Final],
  [G8], [Physical sample checks (pre-fab)], [Verify `RAC15-05SK` pinout, `ER-TFT070-6` FPC plating, E24 caliper deck/slot dims], [Before Ordering],
)
