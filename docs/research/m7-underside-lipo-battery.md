# Bravo M7 Underside LiPo Battery Feasibility & Cost Research

Research into what is required—mechanically, electrically, thermally, and in JLCPCB/LCSC BOM cost—to mount a 1S LiPo pouch battery on the underside of **Bravo M7** (`M7-Rebuild`, baseline commit `408019c`), keeping single-sided (`F.Cu`) JLCPCB Standard PCBA.

---

## Executive Summary

- **Mechanical fit:** M7's underside has **0 bottom-side SMD parts** and a clear flat envelope of **`~110 × 55–60 mm`** between the stacking headers (`H701`/`H702`), top-edge THT leads, and corner mounting holes (`MH1–MH4`). It comfortably fits a `3000–5000 mAh` 1S pouch cell (`805080` / `105080` / `106090`) if taller bottom M3 standoffs (`12–15 mm`) and puncture/retention provisions are used.
- **Runtime:** A `3000–5000 mAh` 1S LiPo delivers roughly **6–12 hours** on a Bravo stack with recommended resistor fixes / `M6-Rebuild` (`~220–320 mA @ 5 V`), or **3–5 hours** on an unmodified Bravo V1.0 stack (`~550–650 mA @ 5 V`).
- **Critical existing bottleneck:** `F1` on M7 (`JK-NSMD050`, `500 mA` hold) will trip when running the stack and charging a LiPo over USB-C simultaneously; it must be upgraded to **`1.5 A–2.0 A` hold** alongside an input-current-limited switching charger.
- **Incremental JLCPCB PCBA cost (circuitry only, live LCSC pricing):**
  - **Option A (Recommended standalone `BQ25606` + `TPS61023`):** **`~$6.50 / board`** at Qty 5 (`~$4.25 / board` at Qty 20).
  - **Option B (Single-chip I²C `BQ25895` + `BSS138`):** **`~$6.02 / board`** at Qty 5 (`~$3.77 / board` at Qty 20).
  - **External / user-sourced items (battery cell + taller standoffs + THT JST-PH):** **`~$8–$17 / board`**.

---

## 1. Mechanical & Physical Fit (Underside of M7)

Per `M7-Rebuild/bravo_m7_pcb.py` and `M7-Rebuild/docs/images/bottom.png`:

- **Board envelope:** `139.70 × 91.44 mm` main stack + `64.00 × 12.70 mm` bottom switch tab (`139.70 × 104.14 mm` overall), single-sided `F.Cu` SMT assembly (0 bottom-side SMT parts).
- **Underside keepouts:**
  - `H701` (`LH`, `X = 6.35 mm`) and `H702` (`RH`, `X = 130.81 mm`) 2×20 stacking header tails.
  - Top-edge THT leads: `J4` barrel jack (`Y ≤ 18 mm`), `J2` USB-C shield tabs (`Y ≤ 8 mm`), `J3` `STACK PWR` (`Y ≈ 10.4 mm`), `J1` `SWD` (`Y ≈ 10.4 mm`).
  - Corner M3 mounting holes `MH1–MH4` at `(3.81, 3.81)`, `(135.89, 3.81)`, `(3.81, 87.63)`, `(135.89, 87.63)` mm.
  - `5 × 5 mm` JLCPCB QR placeholder on `B.SilkS` at `(116..121, 76..81)` mm.
- **Usable flat battery footprint:** **`~110 × 55–60 mm`** (`X ≈ 14..125 mm`, `Y ≈ 20..76 mm`), which fits standard 1S LiPo pouches:
  - `605080` / `805080` / `105080` (`50 × 80 mm`, `6–10 mm` thick, `~2500–4500 mAh`)
  - `106090` (`60 × 90 mm`, `10 mm` thick, `~5000–6000 mAh`)
- **Required mechanical precautions:**
  - **Bottom standoff height:** M3 standoffs/feet beneath `MH1–MH4` must clear battery thickness + `2–3 mm` crush/swelling margin (e.g., `12–15 mm` standoffs for an `8–10 mm` cell) so the stack never rests on the pouch.
  - **Header selection & puncture protection:** Use short-tail vertical female `H701`/`H702` headers (Option C in `M7-Rebuild/docs/tht-bom.md`) rather than `11 mm` pass-through stacking pins when M7 is the base board. Flush-trim all THT leads, add a `B.SilkS` battery keepout box, place a thin foam/Kapton pad over underside vias, and secure the pack via milled Velcro strap slots in `Edge.Cuts` or a 3D-printed retention tray.
  - **Battery connector (`JST-PH 2.0 mm`):** Preserve single-sided `F.Cu` JLCPCB assembly by hand-soldering a `B2B-PH-K-S(LF)(SN)` (`C131337`) THT header alongside M7's other 5 Manual THT connectors (either top-side with a smooth milled board-edge lead notch, or right-angle THT on the underside). Always verify polarity (`+`/`−` varies between Adafruit/SparkFun and generic packs).

---

## 2. Power Budget, Runtime & Existing M7 Bottlenecks

From `HARDWARE_DESIGN_REVIEW.md` (§3) plus M7 (`PY32F071` + 2× `MCP23S17` + `SL2.1A` + `CH340N` ≈ `40–80 mA`):

| Bravo Stack Configuration | Est. 5 V Load | Est. 1S LiPo Draw (`3.7 V`, ~90% boost eff.) | Est. Runtime (`3000–5000 mAh`) |
| :--- | :---: | :---: | :---: |
| **Fixed resistors / `M6-Rebuild`** | `~220–320 mA` (`1.1–1.6 W`) | `~330–480 mA` | **~6–12 hours** |
| **Stock Bravo V1.0 (470 Ω arrays)** | `~550–650 mA` (`2.8–3.3 W`) | `~850–1000 mA` | **~3–5 hours** |

**Key interactions with existing M7 circuitry (`M7-Rebuild/bravo_m7.py`):**
- **`F1` polyfuse bottleneck:** `F1` (`JK-NSMD050`, `C561575`) is rated for **`500 mA` hold**. Running the stack *and* charging a LiPo from USB-C simultaneously will trip `F1`. Upgrade `F1` to **`1.5 A–2.0 A` hold** (e.g., `BSMD1206-200-12V`, `C883135`) and use a charger IC with input current limiting so standard USB ports are protected.
- **USB hub/UART idle draw:** `U4` (`SL2.1A`) and `U8` (`CH340N`) are already powered from `VBUS_FUSED` rather than `+5V_LOCAL`, so they automatically stay unpowered and draw zero battery current when USB-C is unplugged.
- **M4 FTDI isolation:** Keeping `J3` (`STACK PWR`) and `U9` (`TPS2116DRLR`) unchanged preserves backfeed protection when M4's FTDI USB is connected.

---

## 3. Electrical Architecture Comparison

Because the Bravo stack requires a regulated **5 V** rail, a 1S LiPo (`3.0–4.2 V`) needs **switching charging + power-path + synchronous 5 V boost** feeding into M7's `TPS2116` (`2.5 A` max) power mux tree (`U7`/`U9`).

| Architecture | Candidate ICs (LCSC) | Pros | Cons / Gotchas |
| :--- | :--- | :--- | :--- |
| **Option A — Standalone power-path switching charger + synchronous 5 V boost** *(Recommended)* | `BQ25606RGER` (`C374063`) + `TPS61023DRLR` (`C919459`) | Zero firmware I²C setup required; true NVDC power-path; clean boost `EN` pin for hard `ON/OFF` switch; no light-load shutdown trap; both ICs share one `1.0 µH` inductor part number | 2 ICs + 2 inductors (plenty of room on `F.Cu`) |
| **Option B — Integrated bidirectional switching PMIC** | `BQ25895RTWR` (`C80200`) + 2× `BSS138` (`C78284`) | Single IC + 1 inductor handles switching charge, power-path, `5 V / 3 A` boost, and built-in ADC voltage/current telemetry over I²C; slightly cheaper per board | Requires `PY32F071` I²C firmware config and watchdog servicing; needs 5 V↔3.3 V I²C level shifting |
| **Option C — Power-bank SoC** *(Not recommended)* | `IP5306` | Lowest BOM count | Auto-shuts off 5 V rail below `~30–50 mA` load (breaks standalone M7 or dimmed `M6-Rebuild` operation) |
| **Option D — Linear `TP4056` + boost** *(Avoid)* | `TP4056` + `MT3608` (`C84817`) | Lowest component cost | No power-path (charger will not terminate cleanly under load) and up to `~2 W` linear heat directly above the LiPo pouch |

**Required supporting circuitry (for Options A & B):**
- **Physical `ON/OFF` slide switch (`MSK12C02`, `C431540`):** Pulls boost `EN` low when stored so quiescent drain drops to `<20 µA`.
- **1S cell protection:** Rely on a protected LiPo pouch with built-in PCM (standard on Adafruit/SparkFun/MakerFocus cells), or add on-board backup protection (`DW01A` `C351410` + dual N-FET `8205A`) for over-charge, over-discharge (`~2.8–3.0 V` UVLO), and short-circuit protection.
- **JEITA thermal protection:** `10 kΩ` `0603` NTC thermistor (`NCP18XH103F03RB`, `C13564`) thermally coupled to the battery (or a 3-wire pack with internal NTC) wired to the charger `TS` pin.
- **Status LEDs:** `CHG` / `DONE` (and optional low-battery indicator) reusing M7's existing `0805` Basic LEDs and `0402` Basic resistors.
- **Power-mux integration:** External power (`J4` barrel / `J2` USB-C) takes priority, powering `+5V_LOCAL` while charging the battery; unplugging external power seamlessly hands off to the boosted `5 V` battery rail (UPS behavior) via `U7` (or a 3rd `TPS2116DRLR` reusing `C3235557`).

---

## 4. MCU Telemetry & Free Pin Constraints (`PY32F071R1BU6TR`)

Only **4 pins** remain unused on `U1` (`M7-Rebuild/bravo_m7.py`, lines 1151–1153): **`PB5 (57)`, `PB6 (58)`, `PB7 (59)`, `PB9 (62)`**.

- **Constraint:** None of these 4 pins are primary direct ADC inputs. However:
  - `PB6` = `I2C1_SCL`, `PB7` / `PB9` = `I2C1_SDA`
  - `PB7` also supports `PVD_IN` (external programmable voltage detector input).
- **Telemetry options:**
  1. **Digital-only (simplest, Option A):** Route charger `STAT`/`PG#` (and optional low-battery comparator) to `PB5`/`PB9`, and optionally `PVD_IN` or boost `EN` to `PB7`.
  2. **I²C fuel gauge / smart PMIC:** Connect `PB6`/`PB7` to `BQ25895` (Option B) or a dedicated `MAX17048G+T10` (`C2682616`) fuel gauge (Option A add-on). Because `U1` runs at **5 V** (`V_IH ≈ 3.5 V`) while LiPo ICs use `1.8–3.3 V` I²C, include a 2-MOSFET (`BSS138`, `C78284`) I²C level shifter to `+3V3`.

---

## 5. PCB Layout, Thermal & Repo Tooling Impact

- **Single-sided `F.Cu` placement:** Open `F.Cu` space in the bottom-left (`X ≈ 15–40, Y ≈ 55–85 mm`) or top-left (around `J4`/`U3`) fits all new SMT circuitry without adding bottom-side PCBA.
- **2-layer switching layout:** Keep high-current switching loops (`CIN`, `1.0 µH` inductor, charger/boost IC, `COUT`) tight with an unbroken `B.Cu` GND plane underneath, and widen battery/boost trunks to **`≥ 1.0–1.5 mm`** (current `bravo_m7_pcb.py` trunks are `0.62 mm`).
- **Thermal separation:** Keep switching charger/boost ICs and `U3` (`LDL1117S50R`) thermal pour offset from the pouch center so cell temperature stays `<45 °C` during charging.
- **Repo files to update if implemented:** `M7-Rebuild/bravo_m7.py`, `bravo_m7_sch.py`, `bravo_m7_pcb.py`, `power_trunk_check.py`, `test_m7_tooling.py`, `docs/tht-bom.md`, plus regenerated `production/` and `docs/images/`.

---

## 6. JLCPCB & LCSC Cost Estimate (Live Pricing, 2026-12-13)

Because `M7-Rebuild` is already on **JLCPCB Standard PCBA (Top side only, Qty 5 min)** and board dimensions do not change, incremental PCBA cost consists of component cost + SMD solder-joint fees (`~$0.0017`/pad) + `$3.00` per *new* unique Extended part.

### Cost Summary (Circuitry Only, Excl. Battery)

| Configuration | Parts + Joints / Board | New Extended Fees (Order) | **Added Cost @ Qty 5** | **Added Cost @ Qty 20** |
| :--- | :---: | :---: | :---: | :---: |
| **Option A (Recommended):** `BQ25606` + `TPS61023` | `~$3.50` | `$15.00` (5 parts) | **`~$6.50 / board`** | **`~$4.25 / board`** |
| **Option B:** `BQ25895` + `BSS138` (I²C) | `~$3.02` | `$15.00` (5 parts) | **`~$6.02 / board`** | **`~$3.77 / board`** |
| *Optional add-on:* On-board `DW01A` + `8205A` backup PCM | `+$0.08` | `+$6.00` (2 parts) | `+$1.28 / board` | `+$0.38 / board` |
| *Optional add-on:* `MAX17048` I²C fuel gauge + `BSS138` | `+$1.97` | `+$6.00` (2 parts) | `+$3.17 / board` | `+$2.27 / board` |

### Option A Line-Item BOM (JLCPCB Top-Side SMT)

| Function | MPN | LCSC # | Qty | Live Stock | Unit Price | JLCPCB Tier | Extra Feeder Fee |
| :--- | :--- | :--- | :-: | --: | --: | :--- | --: |
| 3 A switching power-path charger | `BQ25606RGER` | `C374063` | 1 | 5,070 | `$1.79` | Extended | `$3.00` |
| 3.7 A sync 5 V boost *(note: `TPS61022` `C915088` is currently out of stock)* | `TPS61023DRLR` | `C919459` | 1 | 38,420 | `$0.30` | Extended | `$3.00` |
| `1.0 µH` molded power inductor (shared by charger & boost) | `FXL0630-1R0-M` | `C167216` | 2 | 36,375 | `$0.17` ea | Extended | `$3.00` |
| Power `ON/OFF` SMD slide switch (boost `EN`) | `MSK12C02` | `C431540` | 1 | 236,240 | `$0.05` | Extended | `$3.00` |
| `10 kΩ` `0603` NTC thermistor (JEITA temp sense) | `NCP18XH103F03RB` | `C13564` | 1 | 290,990 | `$0.04` | Extended | `$3.00` |
| `2 A` `1206` polyfuse *(replaces existing `F1` `500 mA` Extended part)* | `BSMD1206-200-12V` | `C883135` | 1 | 67,330 | `$0.06` | Extended | `$0.00` *(net)* |
| Power-path mux *(reused from M7 `U7`/`U9`)* | `TPS2116DRLR` | `C3235557` | 1 | 39,310 | `$0.38` | Extended | `$0.00` *(reused)* |
| `22 µF` `0805` X5R bulk caps | `CL21A226MAQNNNE` | `C45783` | 4 | 371,480 | `$0.07` ea | Basic | `$0.00` |
| Reused M7 Basic `0402`/`0603` R/C + 2× `0805` `CHG`/`DONE` LEDs | *(existing M7 Basic)* | *(Basic)* | ~12 | High | `~$0.15` | Basic | `$0.00` |
| JLCPCB SMD solder-joint fee (~60 pads × `$0.0017`) | — | — | — | — | `~$0.10` | — | — |
| **Option A JLCPCB SMT Subtotal** | | | | | **`$3.50 / bd`** | | **`$15.00` / order** |

### Option B Delta (`BQ25895RTWR` Integrated PMIC)

| Delta vs. Option A | LCSC # | Live Stock | Unit Price | JLCPCB Tier |
| :--- | :--- | --: | --: | :--- |
| `BQ25895RTWR` (replaces `BQ25606` + `TPS61023` + 1 inductor) | `C80200` | 1,135 | `$1.75` | Extended |
| `BSS138` × 2 (5 V ↔ 3.3 V I²C level shifter to `PB6`/`PB7`) | `C78284` | 235,620 | `$0.02` ea | Extended |

### User-Sourced / Manual Parts (Outside JLCPCB SMT Invoice)

| Item | Notes | Est. Cost / Board |
| :--- | :--- | --: |
| `B2B-PH-K-S(LF)(SN)` (`C131337`, 101,680 stock) | Authentic JST-PH 2-pin THT header, hand-soldered with M7's other THT parts (`$0` JLCPCB fee) | `$0.03` |
| 1S Protected LiPo pouch (`3000–5000 mAh`, e.g. `805080`/`106090`) | With JST-PH lead & built-in PCM (sourced externally) | `$7.00–$15.00` |
| Taller M3 standoffs (`12–15 mm` × 4) + foam pad / Velcro strap | Clears underside battery thickness + `2–3 mm` margin | `$1.00–$2.00` |

---

## 7. Decisions to Make Before Designing

1. **Architecture:** Standalone **Option A** (`BQ25606` + `TPS61023`, zero firmware dependency) vs. **Option B** (`BQ25895`, built-in I²C telemetry + slightly lower BOM, requires MCU I²C/watchdog firmware).
2. **Telemetry:** Hardware `CHG`/`DONE` LEDs only, digital `STAT`/`PG#` on `PB5`/`PB9`, or full I²C `%` SoC (`MAX17048` / `BQ25895`).
3. **Protection:** Rely on protected LiPo pouches with internal PCM, or add on-board `DW01A` + `8205A` backup PCM.
4. **Retention & switch placement:** Milled Velcro strap slots vs. 3D-printed tray, and top-edge vs. bottom-tab placement for the `ON/OFF` slide switch.
5. **Barrel jack (`J4`):** Keep `J4` (`7–12 V` DC barrel + `U3` LDO) alongside USB-C + LiPo, or drop `J4`/`U3` to free up top-left board space and simplify the power mux tree.
