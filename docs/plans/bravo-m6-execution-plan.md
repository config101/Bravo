# Bravo M6 SMD LED Board Replacement — Decision-Complete Hardware Specification & Execution Plan

**Status:** Decision-complete, fabrication-ready hardware specification ready for hand-off to a separate SKiDL/KiCad implementation effort (`M6-Rebuild/`, mirroring [`M7-Rebuild/`](../../M7-Rebuild/)).

## Authoritative References

- **Wayfinder Map:** [Bravo M6 SMD LED Board Replacement](https://github.com/domesticmouse/Bravo/issues/9)
- **Resolved Decision & Research Tickets:**
  1. [Audit stock M6 V1.0 signals, layout, and bus geometry](https://github.com/domesticmouse/Bravo/issues/10)
  2. [Survey JLCPCB Basic/Preferred SMD buffers, LEDs, and resistor arrays](https://github.com/domesticmouse/Bravo/issues/11)
  3. [Decide M6 signal inventory and extra user controls](https://github.com/domesticmouse/Bravo/issues/12)
  4. [Decide buffer topology, logic family, and current budget](https://github.com/domesticmouse/Bravo/issues/13)
  5. [Decide SMD LED aesthetics, board layout, and mechanical details](https://github.com/domesticmouse/Bravo/issues/14)
  6. [Decide PCB layer stackup, power/ground strategy, and routing constraints](https://github.com/domesticmouse/Bravo/issues/16)
  7. [Synthesize decision-complete Bravo M6 SMD hardware specification](https://github.com/domesticmouse/Bravo/issues/17)
- **Research & Visual Artifacts:**
  - [`docs/research/m6-v1-baseline-audit.md`](../research/m6-v1-baseline-audit.md) — Stock M6 V1.0 baseline audit, 80-pin bus verification, and driver IC loading profile.
  - [`docs/research/m6-jlcpcb-smd-parts-survey.md`](../research/m6-jlcpcb-smd-parts-survey.md) — Live JLCPCB Basic/Preferred/Extended parts survey and brightness scaling.
  - [`docs/research/m6-layout-options/layout-d-side-buffers.svg`](../research/m6-layout-options/layout-d-side-buffers.svg) — Approved Option D-Side-Buffers visual layout *(note: exact `U1–U8` channel assignments in §3.2 and underside `B.Cu` `JP1` placement in §3.3 / §5.3 supersede early exploratory buffer labels in the SVG)*.
  - [`HARDWARE_DESIGN_REVIEW.md`](../../HARDWARE_DESIGN_REVIEW.md) — Finding **C-2** (unbuffered M6 LED loading / ~350 mA current draw) and warning **W-8** (`0.889 mm` tight stacking header drills).

---

## 1. Executive Summary & Architectural Invariants

This specification defines a pure hardware-buffered, single-sided SMD drop-in replacement for the stock Bravo V1.0 **M6 LED Board** (`Bravo V1.0 - M6 V1.1`). It completely eliminates finding **C-2** (53 unbuffered LEDs overloading `SST39SF010A` microcode ROMs, `74HC161` address counters, `74HC173` registers, and `BUS0–7`) and warning **W-8** (tight `0.889 mm` header drills), cuts worst-case stack LED current by **~5×** (`~69 mA` vs. `~350 mA`), and adds four missing system indicators (`+5V`, `#RST`, `RX`, `TX`) plus a global `/OE` blanking jumper.

### Non-Negotiable Invariants

- **Pure Hardware Display:** Zero MCU, zero firmware, zero serial-shift LED drivers.
- **100% Drop-In Mechanical & Electrical Compatibility:** Exact `139.70 × 91.44 mm` Bravo stack envelope, exact 80-pin `LH`/`RH` bus pinout, compatible with stock Bravo V1.0 M1–M5 and [`M7-Rebuild/`](../../M7-Rebuild/). Power enters strictly on stock `LH.1` (`GND`) and `LH.2` (`+5V`); all 11 unused `RH` pins (`RH.17–25`, `RH.27`, `RH.29`) remain `NC`.
- **Single-Sided `F.Cu` JLCPCB Economic PCBA:** All **147** populated SMD parts sit on **`F.Cu`** (`Top`) with only **2 Extended feeder fees** (`SN74AHCT541PWR` and `0805` Blue LED). `H601`/`H602` (`2×20` stacking headers) are Manual THT; `JP1` (`/OE` blanking jumper) is an unpopulated (`DNP`) pad on **`B.Cu`**.
- **Reference Baseline Untouched:** `Bravo-V1.0/` must never be modified (`git diff -- Bravo-V1.0` and `git status -- Bravo-V1.0` stay empty).

---

## 2. Complete 64-LED Signal Inventory, Polarity & 80-Pin Bus Pinout

### 2.1 Signal Inventory & Polarity Summary (64 LEDs Total)

| Category | Signals | Count | Color (`0805` LCSC) | Series `R` (`0603` LCSC) | Electrical Polarity & Wiring |
| :--- | :--- | ---: | :--- | :--- | :--- |
| **A Register** | `A7`–`A0` | 8 | Red (`C84256`) | `2.2 kΩ` (`C4190`) | **Active-HIGH (Source):** `Y → R → LED(A→K) → GND` |
| **B Register** | `B7`–`B0` | 8 | Red (`C84256`) | `2.2 kΩ` (`C4190`) | **Active-HIGH (Source):** `Y → R → LED(A→K) → GND` |
| **Data Bus** | `BUS7`–`BUS0` | 8 | Emerald Green (`C2297`) | `10 kΩ` (`C25804`) | **Active-HIGH (Source):** `Y → R → LED(A→K) → GND` |
| **Flags** | `FLZ`, `FLN`, `FLC` | 3 | Yellow (`C2296`), Red (`C84256`), Emerald Green (`C2297`) | `2.2 kΩ`, `2.2 kΩ`, `10 kΩ` | **Active-HIGH (Source):** `Y → R → LED(A→K) → GND` |
| **Clock** | `CLK` | 1 | Blue (`C965817`) | `2.2 kΩ` (`C4190`) | **Active-HIGH (Source):** `Y → R → LED(A→K) → GND` |
| **Address Bus** | `ADD15`–`ADD0` | 16 | Yellow (`C2296`) | `2.2 kΩ` (`C4190`) | **Active-HIGH (Source):** `Y → R → LED(A→K) → GND` |
| **Control (Active-HIGH)** | `CI`, `CO`, `CEME`, `TR`, `EC`, `ES`, `HI`, `MI`, `RI` | 9 | Blue (`C965817`) | `2.2 kΩ` (`C4190`) | **Active-HIGH (Source):** `Y → R → LED(A→K) → GND` |
| **Control (Active-LOW)** | `#IC`, `#EO`, `#RO`, `#AI`, `#AO`, `#BI`, `#BO` | 7 | Blue (`C965817`) | `2.2 kΩ` (`C4190`) | **Active-LOW (Sink):** `+5V → R → LED(A→K) → Y` (ON when LOW) |
| **System Reset (NEW)** | `#RST` | 1 | Red (`C84256`) | `2.2 kΩ` (`C4190`) | **Active-LOW (Sink):** `+5V → R → LED(A→K) → Y` (ON when LOW) |
| **UART RX / TX (NEW)** | `RX`, `TX` | 2 | Emerald Green (`C2297`), Yellow (`C2296`) | `10 kΩ` (`C25804`), `2.2 kΩ` (`C4190`) | **Activity-Blink (Sink):** `+5V → R → LED(A→K) → Y` (OFF when idle-HIGH, flashes ON during serial traffic) |
| **Power Rail (NEW)** | `+5V` | 1 | White (`C34499`) | `2.2 kΩ` (`C4190`) | **Direct Always-ON:** `+5V → R → LED(A→K) → GND` (0 buffer channels; stays ON when `/OE` blanks signal LEDs) |
| **Total** | **63 buffered + 1 direct `+5V`** | **64** | **18R / 10G / 18Y / 17B / 1W** | **54× `2.2 kΩ` + 10× `10 kΩ`** | **53 Source + 10 Sink + 1 Direct** |

**Excluded Bus Signals (Unmonitored, `NC` on M6):**
- `TO` (`LH.3`), `TI` (`LH.5`), `#HI` (`LH.7`, redundant with `HI`), and `#INH` (`RH.31`, M3 external expansion pull-up only).

### 2.2 Complete 80-Pin `LH` / `RH` Stacking Bus Pinout

Pin coordinates are **KiCad board-relative Y-down** in mm from `(0.00, 0.00)` at top-left of the `139.70 × 91.44 mm` board outline. Both headers use `PinHeader_2x20_P2.54mm_Vertical` with **`1.00 mm` drills**.

#### Left Header — `H601` (`LH`, Pin 1 at `(6.35, 21.59)` mm)

| Odd Pin | X, Y (mm) | Net | M6 Connection | Even Pin | X, Y (mm) | Net | M6 Connection |
|---:|---|---|---|---|---:|---|---|
| 1 | `6.35, 21.59` | `GND` | Board `GND` pours (power return) | 2 | `8.89, 21.59` | `+5V` | `+5V` trunk + `C9` + Direct White LED |
| 3 | `6.35, 24.13` | `TO` | `NC` (unmonitored) | 4 | `8.89, 24.13` | `FLZ` | `U8.A8` (p9, crossed via `B.Cu`) |
| 5 | `6.35, 26.67` | `TI` | `NC` (unmonitored) | 6 | `8.89, 26.67` | `FLN` | `U8.A7` (p8, crossed via `B.Cu`) |
| 7 | `6.35, 29.21` | `#HI` | `NC` (unmonitored) | 8 | `8.89, 29.21` | `FLC` | `U8.A6` (p7, crossed via `B.Cu`) |
| 9 | `6.35, 31.75` | `CI` | `U5.A1` (p2) | 10 | `8.89, 31.75` | `ADD0` | `U1.A1` (p2) |
| 11 | `6.35, 34.29` | `CO` | `U5.A2` (p3) | 12 | `8.89, 34.29` | `ADD1` | `U1.A2` (p3) |
| 13 | `6.35, 36.83` | `CEME` | `U5.A3` (p4) | 14 | `8.89, 36.83` | `ADD2` | `U1.A3` (p4) |
| 15 | `6.35, 39.37` | `TR` | `U5.A4` (p5) | 16 | `8.89, 39.37` | `ADD3` | `U1.A4` (p5) |
| 17 | `6.35, 41.91` | `#IC` | `U5.A5` (p6) | 18 | `8.89, 41.91` | `ADD4` | `U1.A5` (p6) |
| 19 | `6.35, 44.45` | `EC` | `U5.A6` (p7) | 20 | `8.89, 44.45` | `ADD5` | `U1.A6` (p7) |
| 21 | `6.35, 46.99` | `ES` | `U5.A7` (p8) | 22 | `8.89, 46.99` | `ADD6` | `U1.A7` (p8) |
| 23 | `6.35, 49.53` | `#EO` | `U5.A8` (p9) | 24 | `8.89, 49.53` | `ADD7` | `U1.A8` (p9) |
| 25 | `6.35, 52.07` | `HI` | `U7.A1` (p2) | 26 | `8.89, 52.07` | `ADD8` | `U3.A1` (p2) |
| 27 | `6.35, 54.61` | `MI` | `U7.A2` (p3) | 28 | `8.89, 54.61` | `ADD9` | `U3.A2` (p3) |
| 29 | `6.35, 57.15` | `RI` | `U7.A3` (p4) | 30 | `8.89, 57.15` | `ADD10` | `U3.A3` (p4) |
| 31 | `6.35, 59.69` | `#RO` | `U7.A4` (p5) | 32 | `8.89, 59.69` | `ADD11` | `U3.A4` (p5) |
| 33 | `6.35, 62.23` | `#AI` | `U7.A5` (p6) | 34 | `8.89, 62.23` | `ADD12` | `U3.A5` (p6) |
| 35 | `6.35, 64.77` | `#AO` | `U7.A6` (p7) | 36 | `8.89, 64.77` | `ADD13` | `U3.A6` (p7) |
| 37 | `6.35, 67.31` | `#BI` | `U7.A7` (p8) | 38 | `8.89, 67.31` | `ADD14` | `U3.A7` (p8) |
| 39 | `6.35, 69.85` | `#BO` | `U7.A8` (p9) | 40 | `8.89, 69.85` | `ADD15` | `U3.A8` (p9) |

#### Right Header — `H602` (`RH`, Pin 1 at `(130.81, 21.59)` mm)

| Odd Pin | X, Y (mm) | Net | M6 Connection | Even Pin | X, Y (mm) | Net | M6 Connection |
|---:|---|---|---|---|---:|---|---|
| 1 | `130.81, 21.59` | `BUS0` | `U4.A8` (p9) | 2 | `133.35, 21.59` | `A0` | `U2.A8` (p9) |
| 3 | `130.81, 24.13` | `BUS1` | `U4.A7` (p8) | 4 | `133.35, 24.13` | `A1` | `U2.A7` (p8) |
| 5 | `130.81, 26.67` | `BUS2` | `U4.A6` (p7) | 6 | `133.35, 26.67` | `A2` | `U2.A6` (p7) |
| 7 | `130.81, 29.21` | `BUS3` | `U4.A5` (p6) | 8 | `133.35, 29.21` | `A3` | `U2.A5` (p6) |
| 9 | `130.81, 31.75` | `BUS4` | `U4.A4` (p5) | 10 | `133.35, 31.75` | `A4` | `U2.A4` (p5) |
| 11 | `130.81, 34.29` | `BUS5` | `U4.A3` (p4) | 12 | `133.35, 34.29` | `A5` | `U2.A3` (p4) |
| 13 | `130.81, 36.83` | `BUS6` | `U4.A2` (p3) | 14 | `133.35, 36.83` | `A6` | `U2.A2` (p3) |
| 15 | `130.81, 39.37` | `BUS7` | `U4.A1` (p2) | 16 | `133.35, 39.37` | `A7` | `U2.A1` (p2) |
| 17 | `130.81, 41.91` | `NC` | `NC` (`X` on silk) | 18 | `133.35, 41.91` | `NC` | `NC` (`X` on silk) |
| 19 | `130.81, 44.45` | `NC` | `NC` (`X` on silk) | 20 | `133.35, 44.45` | `NC` | `NC` (`X` on silk) |
| 21 | `130.81, 46.99` | `NC` | `NC` (`X` on silk) | 22 | `133.35, 46.99` | `NC` | `NC` (`X` on silk) |
| 23 | `130.81, 49.53` | `NC` | `NC` (`X` on silk) | 24 | `133.35, 49.53` | `NC` | `NC` (`X` on silk) |
| 25 | `130.81, 52.07` | `NC` | `NC` (`X` on silk) | 26 | `133.35, 52.07` | `B0` | `U6.A8` (p9) |
| 27 | `130.81, 54.61` | `NC` | `NC` (`X` on silk) | 28 | `133.35, 54.61` | `B1` | `U6.A7` (p8) |
| 29 | `130.81, 57.15` | `NC` | `NC` (`X` on silk) | 30 | `133.35, 57.15` | `B2` | `U6.A6` (p7) |
| 31 | `130.81, 59.69` | `#INH` | `NC` (unmonitored) | 32 | `133.35, 59.69` | `B3` | `U6.A5` (p6) |
| 33 | `130.81, 62.23` | `CLK` | `U8.A4` (p5, `≤ 12 mm` `F.Cu` stub) | 34 | `133.35, 62.23` | `B4` | `U6.A4` (p5) |
| 35 | `130.81, 64.77` | `RX` | `U8.A3` (p4) | 36 | `133.35, 64.77` | `B5` | `U6.A3` (p4) |
| 37 | `130.81, 67.31` | `TX` | `U8.A2` (p3) | 38 | `133.35, 67.31` | `B6` | `U6.A2` (p3) |
| 39 | `130.81, 69.85` | `#RST` | `U8.A1` (p2) | 40 | `133.35, 69.85` | `B7` | `U6.A1` (p2) |

---

## 3. Buffer Architecture (`U1`–`U8`), `/OE` Blanking & Decoupling

### 3.1 Buffer IC & Logic Family (`SN74AHCT541PWR`)

- **Part:** 8× Texas Instruments **`SN74AHCT541PWR`** (`C50989`, `Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm`).
- **Why uniform `74AHCT`:** TTL-compatible `V_IH(min) = 2.0 V` / `V_IL(max) = 0.8 V` across `V_CC = 4.5–5.5 V` provides `≥ 0.4 V` noise margin against worst-case `SST39SF010A` microcode ROM (`V_OH(min) = 2.4 V` @ `-400 µA`) and `CY62256LL` SRAM outputs, while drawing only `±1 µA` max input leakage.
- **Mixed source/sink without inverters:** Active-high channels source (`Y → R → LED → GND`); active-low and UART channels sink (`+5V → R → LED → Y`). Zero separate `74HCT540`/`74HCT04` inverter BOM lines are needed, and mixing sourcing/sinking inside `U5`, `U7`, and `U8` lowers net `I_CC`/`I_GND`.
- **Pinout (`TSSOP-20` flow-through):** Pin 1 = `/OE1`, Pins 2–9 = `A1–A8`, Pin 10 = `GND`, Pins 11–18 = `Y8–Y1` (`A_k` = pin `k+1` → `Y_k` = pin `19-k`), Pin 19 = `/OE2`, Pin 20 = `V_CC`.

### 3.2 Exact `U1`–`U8` Channel Assignment & Orientation

- **`LH` column (`U1`, `U3`, `U5`, `U7`, rotated `0°`):** Pins 1–10 face left toward `H601` (`LH`), running top-to-bottom (`A1` at top → `A8` at bottom). Outputs `Y1–Y8` face right toward the central display.
- **`RH` column (`U2`, `U4`, `U6`, `U8`, rotated `180°`):** Pins 1–10 face right toward `H602` (`RH`), running bottom-to-top (`A8` at top → `A1` at bottom). Assigning lower `RH` pin numbers (top) to `A8..A1` gives zero input crossovers from `H602`.

| IC | Side / Rot | Bypass Cap | `A1` (p2) → `Y1` (p18) | `A2` (p3) → `Y2` (p17) | `A3` (p4) → `Y3` (p16) | `A4` (p5) → `Y4` (p15) | `A5` (p6) → `Y5` (p14) | `A6` (p7) → `Y6` (p13) | `A7` (p8) → `Y7` (p12) | `A8` (p9) → `Y8` (p11) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`U1`** | `LH` / `0°` | `C1` | `ADD0` (src) | `ADD1` (src) | `ADD2` (src) | `ADD3` (src) | `ADD4` (src) | `ADD5` (src) | `ADD6` (src) | `ADD7` (src) |
| **`U3`** | `LH` / `0°` | `C3` | `ADD8` (src) | `ADD9` (src) | `ADD10` (src) | `ADD11` (src) | `ADD12` (src) | `ADD13` (src) | `ADD14` (src) | `ADD15` (src) |
| **`U5`** | `LH` / `0°` | `C5` | `CI` (src) | `CO` (src) | `CEME` (src) | `TR` (src) | `#IC` (sink) | `EC` (src) | `ES` (src) | `#EO` (sink) |
| **`U7`** | `LH` / `0°` | `C7` | `HI` (src) | `MI` (src) | `RI` (src) | `#RO` (sink) | `#AI` (sink) | `#AO` (sink) | `#BI` (sink) | `#BO` (sink) |
| **`U2`** | `RH` / `180°` | `C2` | `A7` (src) | `A6` (src) | `A5` (src) | `A4` (src) | `A3` (src) | `A2` (src) | `A1` (src) | `A0` (src) |
| **`U4`** | `RH` / `180°` | `C4` | `BUS7` (src) | `BUS6` (src) | `BUS5` (src) | `BUS4` (src) | `BUS3` (src) | `BUS2` (src) | `BUS1` (src) | `BUS0` (src) |
| **`U6`** | `RH` / `180°` | `C6` | `B7` (src) | `B6` (src) | `B5` (src) | `B4` (src) | `B3` (src) | `B2` (src) | `B1` (src) | `B0` (src) |
| **`U8`** | `RH` / `180°` | `C8` | `#RST` (sink) | `TX` (sink) | `RX` (sink) | `CLK` (src) | **`GND` (spare → `NC`)** | `FLC` (src) | `FLN` (src) | `FLZ` (src) |

> **EMC Bonus on `U8`:** Placing the 1 spare channel (`A5` tied to `GND`, `Y5` left `NC`) between `FLC` (`A6`) and `CLK` (`A4`) provides a grounded guard pin isolating `3.6864 MHz CLK` from the cross-board flag bundle while aligning `A4`–`A1` directly across from `RH.33`–`RH.39`.

### 3.3 Global `/OE` Blanking (`JP1`) & Decoupling

- **`/OE2` (pin 19 on `U1–U8`):** Tied directly to `GND` on all 8 buffers.
- **`/OE1` (pin 1 on `U1–U8`):** All 8 pins bussed together on net `LED_NOE`:
  - Pulled down to `GND` via **`R65` (`10 kΩ 0603`, `C25804`)** → all 63 signal LEDs **ON by default**.
  - Routed to **`JP1`** on **`B.Cu` (underside)** — a DNP 2-pad normally-open solder jumper / `0805` combo pad connecting `LED_NOE` to `+5V`. Bridging `JP1` (or soldering a `0 Ω` `0805` jumper) drives `LED_NOE = +5V`, tri-stating all 8 buffers and blanking all 63 signal LEDs to `0 mA` (only the direct `+5V` White LED stays lit). An external switch or PWM wire can also be tacked onto the `LED_NOE` pad of `JP1`.
- **Per-IC Decoupling (`C1–C8`):** `8× 100 nF 50 V X7R 0603` (`C14663`), each placed directly beside its IC's `V_CC` (pin 20) / `GND` (pin 10) with a dedicated `GND` stitching via.
- **Local Bulk Capacitance (`C9`, `C10`):** `2× 47 µF 10 V X5R 1206` (`C96123`) — `C9` immediately adjacent to `H601` `LH.1`/`LH.2` (`GND`/`+5V` power entry) and `C10` on the far `RH` side above `U2`.

---

## 4. Finalized JLCPCB BOM & Current Budget

### 4.1 Populated `F.Cu` SMT BOM (JLCPCB Economic PCBA — 147 Placements, 10 Unique Parts, 2 Extended Fees)

| Qty | Refdes | Role / Value | Package | LCSC # | MPN (Manufacturer) | JLCPCB Tier | Extended Fee | Est. Unit (USD) | Est. Line (USD) |
| ---: | :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: |
| 8 | `U1–U8` | Octal Flow-Through Buffer (`74AHCT541`) | `TSSOP-20` | **`C50989`** | `SN74AHCT541PWR` (TI) | **Extended** | **\$3.00** | \$0.3326 | \$2.66 |
| 18 | `D1–D18` | Red LED (`A7–A0`, `B7–B0`, `FLN`, `#RST`) | `0805` | **`C84256`** | `NCD0805R1` (NationStar) | Basic | \$0.00 | \$0.0133 | \$0.24 |
| 10 | `D19–D28` | Emerald Green LED (`BUS7–BUS0`, `FLC`, `RX`) | `0805` | **`C2297`** | `KT-0805G` (KENTO) | Basic | \$0.00 | \$0.0164 | \$0.16 |
| 18 | `D29–D46` | Yellow LED (`ADD15–ADD0`, `FLZ`, `TX`) | `0805` | **`C2296`** | `KT-0805Y` (KENTO) | Basic | \$0.00 | \$0.0149 | \$0.27 |
| 17 | `D47–D63` | Blue LED (`CLK`, `CI`–`#BO`) | `0805` | **`C965817`** | `XL-2012UBC` (XINGLIGHT) | **Extended** | **\$3.00** | \$0.0078 | \$0.13 |
| 1 | `D64` | White LED (`+5V` Power) | `0805` | **`C34499`** | `KT-0805W` (KENTO) | Basic | \$0.00 | \$0.0142 | \$0.01 |
| 54 | `R1–R54` | `2.2 kΩ ±1%` LED Series (R/Y/B/W) | `0603` | **`C4190`** | `0603WAF2201T5E` (UNI-ROYAL) | Basic | \$0.00 | \$0.0015 | \$0.08 |
| 11 | `R55–R65` | `10 kΩ ±1%` (10× Green LED + 1× `/OE1` PD) | `0603` | **`C25804`** | `0603WAF1002T5E` (UNI-ROYAL) | Basic | \$0.00 | \$0.0017 | \$0.02 |
| 8 | `C1–C8` | `100 nF 50 V X7R ±10%` IC Decoupling | `0603` | **`C14663`** | `CC0603KRX7R9BB104` (YAGEO) | Basic | \$0.00 | \$0.0051 | \$0.04 |
| 2 | `C9–C10` | `47 µF 10 V X5R ±20%` Local Rail Bulk | `1206` | **`C96123`** | `CL31A476MPHNNNE` (Samsung) | Basic | \$0.00 | \$0.0946 | \$0.19 |
| **147** | **Total SMT** | **10 unique LCSC parts (`F.Cu` only)** | | | | **8 Basic / 2 Ext** | **\$6.00** | | **~\$3.80 / board** |

> **CPL Rotation Verification Requirement (Implementation Phase):** Before ordering, `export_jlcpcb_cpl.py` must verify exact EasyEDA/JLCPCB Pin-1 / cathode orientations for **`C50989`** (`TSSOP-20`) and all **5 `0805` LEDs** (`C84256`, `C2297`, `C2296`, `C965817`, `C34499`) against JLCPCB's 3D SMT assembly preview (note: `0805` LED cathode orientation can vary by 180° across KiCad vs. JLCPCB tape-and-reel conventions).

### 4.2 Manual THT, DNP & Mechanical Parts (Excluded from JLCPCB SMT BOM/CPL)

| Qty | Refdes | Description | KiCad Footprint | Placement / Notes |
| ---: | :--- | :--- | :--- | :--- |
| 2 | `H601`, `H602` | 2×20 `2.54 mm` Extra-Long Stacking Header (`LH`, `RH`) | `Connector_PinHeader_2.54mm:PinHeader_2x20_P2.54mm_Vertical` (`1.00 mm` drills) | Manual THT, hand-soldered post-PCBA |
| 1 | `JP1` | `/OE` Blanking Solder Jumper (NO, 2-pad / `0805` combo) | `Jumper:SolderJumper-2_P1.3mm_Open_Pad1.0x1.5mm` (or custom `0805`-compatible pad) | **`B.Cu` (underside), DNP** — preserves single-sided `F.Cu` Economic PCBA |
| 4 | `MH1–MH4` | M3 Corner Mounting Holes (`Ø 3.20 mm` NPTH) | `MountingHole:MountingHole_3.2mm_M3` | Mechanical NPTH (`Ø 6.0 mm` copper/component keepout) |
| 4 | `FID1–FID4` | SMT Optical Fiducials (`1.0 mm` pad / `2.0 mm` mask) | `Fiducial:Fiducial_1mm_Mask2mm` | `F.Cu` corners inside board perimeter |

### 4.3 Current Budget & Per-IC Thermal/Electrical Margin

Calculated at `V_CC = 5.00 V` (`V_drive ≈ 4.92 V` through `SN74AHCT541` at ~1 mA; `5.00 V` direct on `+5V` LED):

| Color / Load | Qty | `V_f` (typ @ `I_f`) | `R` | `I_f` / LED | Est. `I_v` | Group Total `I` |
| :--- | ---: | :--- | :--- | ---: | :--- | ---: |
| Red (`C84256`) | 18 | ~1.90 V | `2.2 kΩ` | `1.37 mA` | ~11–14 mcd | `24.7 mA` |
| Yellow (`C2296`) | 18 | ~1.95 V | `2.2 kΩ` | `1.35 mA` | ~12–15 mcd | `24.3 mA` |
| Blue (`C965817`) | 17 | ~2.80 V | `2.2 kΩ` | `0.96 mA` | ~13 mcd | `16.4 mA` |
| Emerald Green (`C2297`) | 10 | ~2.65 V | `10 kΩ` | `0.23 mA` | ~19 mcd | `2.3 mA` |
| White `+5V` (`C34499`, direct) | 1 | ~2.75 V | `2.2 kΩ` | `1.02 mA` | ~14 mcd | `1.0 mA` |
| `8× SN74AHCT541` quiescent `I_CC` | 8 | — | — | `≤ 40 µA` | — | `≤ 0.3 mA` |
| **Worst-Case All 64 LEDs ON** | **64** | | | | **~12–19 mcd** | **`~69.0 mA`** *(~65–72 mA)* |
| **Blanked (`JP1` bridged, `/OE1 = +5V`)** | **1 (`+5V`)** | | `10 kΩ` PD (`0.50 mA`) | | | **`~1.8 mA`** |

- **Per-IC Worst-Case Load:** Highest on `U2` (`A0–7`) and `U6` (`B0–7`) at **`11.0 mA` `I_CC`** (`U1`/`U3` = `10.8 mA`; `U4` = `1.8 mA`; `U5` = `5.8 mA` src / `1.9 mA` sink; `U7` = `2.9 mA` src / `4.8 mA` sink; `U8` = `3.9 mA` src / `3.0 mA` sink). Peak IC current is **14.7%** of `SN74AHCT541PWR`'s `±75 mA` abs max `I_CC`/`I_GND`, and peak pin current (`1.37 mA`) is **17.1%** of its `±8 mA` rated `I_OH`/`I_OL`.

---

## 5. Mechanical, Option D-Side-Buffers Placement & Silkscreen Spec

### 5.1 Mechanical Envelope (`M7-Rebuild` & Stock M6 Parity)

| Feature | Exact Specification (KiCad Y-Down, Origin Top-Left) |
| :--- | :--- |
| **Board Outline (`Edge.Cuts`)** | **`139.70 × 91.44 mm`** (`5.500 × 3.600 in`), **`R = 2.00 mm` rounded corners** (matching `M7-Rebuild`) |
| **M3 Mounting Holes (`MH1–MH4`)** | 4× NPTH **`Ø 3.20 mm`** at `(3.81, 3.81)`, `(135.89, 3.81)`, `(3.81, 87.63)`, `(135.89, 87.63)` mm |
| **`H601` (`LH`, 2×20 Vertical)** | Pin 1 at **`(6.35, 21.59)` mm**, Pin 2 at `(8.89, 21.59)`, Pin 39/40 at `Y = 69.85 mm`, **`1.00 mm` drills** |
| **`H602` (`RH`, 2×20 Vertical)** | Pin 1 at **`(130.81, 21.59)` mm**, Pin 2 at `(133.35, 21.59)`, Pin 39/40 at `Y = 69.85 mm`, **`1.00 mm` drills** |

### 5.2 Option D-Side-Buffers `F.Cu` Component Placement

Reference visual layout: [`docs/research/m6-layout-options/layout-d-side-buffers.svg`](../research/m6-layout-options/layout-d-side-buffers.svg).

- **Flanking Side Buffer Columns (`F.Cu`):**
  - **Left column (`X = 16.50 mm`):** `C9` (`47 µF 1206`) at `(16.50, 16.20)`; `U1`, `U3`, `U5`, `U7` (`0°`) at `Y = 27.50, 39.50, 51.50, 63.50 mm` (`12.0 mm` vertical pitch), each with its local `100 nF 0603` bypass cap (`C1, C3, C5, C7`) directly below/adjacent to `V_CC`/`GND` (`Y ≈ 31.95, 43.95, 55.95, 67.95 mm`).
  - **Right column (`X = 123.20 mm`):** `C10` (`47 µF 1206`) at `(123.20, 16.20)`; `U2`, `U4`, `U6`, `U8` (`180°`) at `Y = 27.50, 39.50, 51.50, 63.50 mm`, each with its local `100 nF 0603` bypass cap (`C2, C4, C6, C8`) directly adjacent (`Y ≈ 31.95, 43.95, 55.95, 67.95 mm`).
  - **`R65` (`10 kΩ` `/OE1` pull-down):** Placed adjacent to `U7` or `U8` pin 1 (`/OE1`) and the via down to underside `JP1`.
- **Central Matte Black Display Window (`X = 21.8..117.9 mm`, `Y = 3.4..88.0 mm`):**
  Each LED (`0805`, horizontal) sits centered inside its boxed architectural zone with its paired `0603` series resistor tucked directly above it (`ΔY ≈ -2.0 to -2.25 mm`) and its crisp `F.SilkS` signal label directly below it (`ΔY ≈ +3.2 mm`):
  1. **Row 1 (`Y_box = 5.2..20.8 mm`, LED `Y = 13.80 mm`):**
     - `A REGISTER` (`X = 23.4..61.0`): `A7` → `A0` at `X = 26.20..58.05 mm` (`4.55 mm` pitch)
     - `FLAGS` (`X = 62.6..77.1`): `FLZ`, `FLN`, `FLC` at `X = 65.25, 69.85, 74.45 mm` (`4.60 mm` pitch)
     - `B REGISTER` (`X = 78.7..116.3`): `B7` → `B0` at `X = 81.50..113.35 mm` (`4.55 mm` pitch)
  2. **Row 2 (`Y_box = 23.8..39.4 mm`, LED `Y = 32.40 mm`):**
     - `8-BIT DATA BUS` (`X = 23.4..71.0`): `BUS7` → `BUS0` at `X = 27.20..67.10 mm` (`5.70 mm` pitch)
     - `CLOCK / UART / SYS` (`X = 73.0..116.3`): `CLK`, `RX`, `TX`, `#RST`, `+5V` at `X = 78.20, 86.40, 94.60, 102.80, 111.00 mm` (`8.20 mm` pitch)
  3. **Row 3 (`Y_box = 42.4..58.0 mm`, LED `Y = 51.00 mm`):**
     - `16-BIT ADDRESS BUS (HI 15..8 | LO 7..0)` (`X = 23.4..116.3`): `ADD15` → `ADD8` at `X = 26.80..65.65 mm` (`5.55 mm` pitch), dashed vertical byte divider at `X = 69.85 mm`, `ADD7` → `ADD0` at `X = 73.90..112.75 mm` (`5.55 mm` pitch)
  4. **Row 4 (`Y_box = 61.2..86.0 mm`):**
     - `MICROCODE CONTROL (U505 / U504)` (`X = 23.4..79.0`, 2×8 matrix at `6.75 mm` X pitch, `X = 27.50..74.75 mm`):
       - Top sub-row (`Y_LED = 68.40 mm`): `CI`, `CO`, `CEME`, `TR`, `#IC`, `EC`, `ES`, `#EO`
       - Bottom sub-row (`Y_LED = 79.40 mm`): `HI`, `MI`, `RI`, `#RO`, `#AI`, `#AO`, `#BI`, `#BO`
     - `BRAVO M6 SMD` Title Badge (`X = 81.0..116.3`): clean front-panel legend (`Bravo M6 SMD v1.0`, `64× 0805 • 8× SN74AHCT541`, `JP1 (/OE) ON BACK`).

### 5.3 Silkscreen, Solder Mask & Underside (`B.SilkS`) Rules

- **Solder Mask:** **Matte Black** (high contrast behind all 64 `0805` LEDs).
- **Front-Panel `F.SilkS`:**
  - Crisp boxed functional zones with headers, full 80-pin `LH`/`RH` header legends (with `X` on the 11 unused `RH` pins), and per-LED signal names using **explicit `#` active-low prefixes** (`#IC`, `#EO`, `#RO`, `#AI`, `#AO`, `#BI`, `#BO`, `#RST`).
  - Keep `U1–U8`, `H601`/`H602`, and Pin-1 / LED cathode polarity markers on `F.SilkS`.
  - **Hide passive and LED refdes (`D1–D64`, `R1–R65`, `C1–C10`) from `F.SilkS`** — place them on **`F.Fab` only** so the front display remains museum-clean while assembly drawings retain full refdes traceability.
- **Underside `B.SilkS` & `B.Cu`:**
  - **`JP1`** (`/OE` blanking DNP solder-jumper / `0805` pad) on `B.Cu` with `B.SilkS` legend: `JP1 /OE: OPEN=ON, BRIDGE=BLANK`.
  - Repo URL (`https://github.com/domesticmouse/Bravo`) + **`5 × 5 mm` JLCPCB QR code placeholder** (`F.SilkS`-free, matching `M7-Rebuild`).

---

## 6. PCB Stackup, Power/Ground Strategy & Routing Constraints

### 6.1 Layer Stackup & JLCPCB Fabrication Spec

- **Layers:** **2-layer (`F.Cu` / `B.Cu`)**
- **Substrate & Copper:** `1.6 mm` FR-4, `1 oz` outer copper (`35 µm`)
- **Solder Mask / Silkscreen:** **Matte Black** mask / **White** silkscreen
- **Surface Finish:** **Lead-Free HASL** (full parity with `M7-Rebuild` and lowest JLCPCB cost)

### 6.2 KiCad DRC & JLCPCB Economic PCBA Design Rules

| Parameter | Locked Value | Notes |
| :--- | :--- | :--- |
| **Signal Track Width** | **`0.20 mm`** | Comfortable above JLCPCB 2-layer `0.127 mm` minimum |
| **Signal / Pad Clearance** | **`0.15 mm`** | Applies to all tracks, pads, and vias |
| **Copper-to-Edge Clearance** | **`0.40 mm`** | Board perimeter and NPTH holes |
| **Signal & `GND` Stitching Vias** | **`0.50 mm` Ø / `0.30 mm` drill** | **Tented** with Matte Black solder mask |
| **`+5V` Power Trunk Width** | **`0.60 mm`** | Perimeter main trunk (`~69 mA` worst-case; `< 2 mV` IR drop) |
| **`+5V` Power Vias** | **`0.70 mm` Ø / `0.35 mm` drill** | Used along `+5V` trunk transitions |
| **`+5V` LED Branch Width** | **`0.30 mm`** | Feeds the 11 `+5V`-anode LED resistors and `JP1` |
| **`GND` Pour Clearance** | **`0.20 mm`** | Dual-sided `F.Cu` + `B.Cu` pours, dead-island removal ON |
| **Thermal Reliefs (`GND` Pours)** | **`0.25 mm` spoke / `0.25 mm` gap** | **Both THT and SMD pads** (prevents `0603`/`0805` tombstoning, eases `LH`/`RH` soldering); vias connect **solid** |

### 6.3 Power (`+5V`), Ground (`GND`), `CLK` Hygiene & Keepouts

- **`+5V` Perimeter Trunk:** Route `0.60 mm` trunk from `H601.2` (`LH.2`) → `C9` (`47 µF`) → vertical spine down `U1/U3/U5/U7` `V_CC` (pin 20) → top/bottom perimeter rail outside the central LED window → `C10` (`47 µF`) → vertical spine down `U2/U4/U6/U8` `V_CC` (pin 20), with `0.30 mm` branches to the 11 `+5V`-anode LED resistors (`#IC`, `#EO`, `#RO`, `#AI`, `#AO`, `#BI`, `#BO`, `#RST`, `RX`, `TX`, `+5V`) and underside `JP1`.
- **`GND` Pours & Void Stitching:** Flood both `F.Cu` and `B.Cu` with `GND` pours; run automated `0.50 / 0.30 mm` `GND` stitching vias across pour voids plus a dedicated `GND` via directly beside each `C1–C8` `100 nF` bypass cap (`U1–U8` pin 10).
- **`3.6864 MHz CLK` Routing Hygiene (`H602.33 → U8.A4`):**
  - Unbuffered input stub **`≤ 12 mm`** directly on **`F.Cu`** (zero vias preferred).
  - **`≥ 0.60 mm` (`3W`) clearance** to neighboring signals.
  - Continuous, unbroken `B.Cu` `GND` reference plane directly underneath the stub.
- **Cross-Board Flag Bundle (`FLZ`, `FLN`, `FLC`: `H601.4/6/8 → U8.A8/A7/A6`):** Route as a parallel 3-trace bundle along a clean `B.Cu` corridor well clear of `CLK`.
- **Mandatory Keepouts:**
  1. **`Ø 6.0 mm`** copper and component keepout centered on each `Ø 3.20 mm` M3 mounting hole (`MH1–MH4`).
  2. **No vias inside `F.SilkS` LED signal label zones** (clean Matte Black front display).
  3. **No `B.Cu` tracks or vias** inside the **`5 × 5 mm` `B.SilkS` JLCPCB QR placeholder**.
  4. **`GND`-pour keepout around underside `JP1` pads** so manual solder-bridging of `JP1` cannot accidentally short `+5V` or `LED_NOE` to the surrounding `B.Cu` `GND` pour.

---

## 7. Implementation Hand-Off Structure & Verification Gates

This specification is ready to hand off to a separate implementation effort in **`M6-Rebuild/`** mirroring [`M7-Rebuild/`](../../M7-Rebuild/).

### 7.1 Target `M6-Rebuild/` Deliverables

- `M6-Rebuild/bravo_m6.py` — SKiDL netlist generator (`bravo_m6.net`, `bravo_m6_bom.xml`, `jlcpcb_bom.csv`) with 0 ERC errors/warnings.
- `M6-Rebuild/bravo_m6_sch.py` — Single-sheet A3 KiCad 10 schematic generator (`bravo_m6.kicad_sch`, `bravo_m6.pdf`).
- `M6-Rebuild/bravo_m6_pcb.py` — Programmatic KiCad 10 `pcbnew` layout, router, copper pour, and silkscreen generator (`bravo_m6.kicad_pcb`).
- `M6-Rebuild/export_jlcpcb_cpl.py` — Strict `F.Cu`-only CPL exporter with verified LCSC Pin-1 / cathode rotations for `C50989` and all 5 `0805` LEDs, enforcing 147/147 BOM↔CPL parity.
- `M6-Rebuild/test_m6_tooling.py` — Pure-Python `unittest` suite checking mechanical parity (`139.70 × 91.44 mm`, `MH1–MH4`, `H601`/`H602` coordinates & `1.00 mm` drills), 80-pin netlist parity, `147/147` `Top`-only BOM/CPL parity, and `B.Cu` `JP1` / QR keepouts.
- `M6-Rebuild/Makefile` & `M6-Rebuild/README.md` — One-command `rebuild`, `production`, `check`, `test`, `renders`, `lint` targets and JLCPCB ordering guide.
- `M6-Rebuild/production/` — `Bravo_M6_gerbers.zip`, `bom.csv`, `cpl.csv`, `netlist.ipc`.
- `M6-Rebuild/docs/images/` — `top-populated.png`, `top-unpopulated.png`, `bottom.png` 3D renders via `kicad-cli pcb render`.

### 7.2 Mandatory Automated Acceptance Gates

1. **SKiDL & Schematic ERC:** `bravo_m6.py` `ERC()` passes with **0 errors / 0 warnings**; `kicad-cli sch erc` passes with **0 errors / 0 warnings** and 100% netlist/component/DNP parity against `bravo_m6.net`.
2. **PCB DRC & Schematic Parity:** `kicad-cli pcb drc --severity-all --refill-zones --schematic-parity` reports **`violations = 0`**, **`unconnected_items = 0`**, **`schematic_parity = 0`** (no waivers).
3. **Silkscreen Audit:** `.agents/skills/kicad-silkscreen-markup/scripts/silk_annotator.py --inspect M6-Rebuild/bravo_m6.kicad_pcb` reports **`RESULT: PASS`** (0 overlaps, 0 keepout/QR hits, 0 OOB).
4. **Power Trunk & `CLK` Checks:** Verify `0.60 mm` `+5V` perimeter trunk continuity (`LH.2 → C9 → U1/U3/U5/U7 → C10 → U2/U4/U6/U8`), `0.30 mm` LED branches, and `CLK` unbuffered stub `≤ 12 mm` with `3W` clearance.
5. **BOM/CPL & Unit Tests:** `make -C M6-Rebuild production check test renders lint` exits `0` with strict `147/147` `F.Cu`-only BOM↔CPL parity and clean `ruff check . && ruff format --check .`.
6. **Baseline Protection:** `git diff -- Bravo-V1.0` and `git status -- Bravo-V1.0` remain empty.

### 7.3 Pre-Order Human Sign-Off Checklist

1. Inspect 3D renders (`M6-Rebuild/docs/images/{top-populated,top-unpopulated,bottom}.png`) for Matte Black display readability, `#` active-low silkscreen clarity, and `B.Cu` `JP1` / QR placement.
2. Upload `M6-Rebuild/production/Bravo_M6_gerbers.zip`, `bom.csv`, and `cpl.csv` to JLCPCB (**2-layer, 1.6 mm FR-4, 1 oz, Matte Black, Lead-Free HASL, Single-Sided Top `F.Cu` Economic PCBA**).
3. Visually verify **Pin-1 orientation of `U1–U8` (`C50989`)** and **cathode polarity of all 5 `0805` LED LCSC codes (`C84256`, `C2297`, `C2296`, `C965817`, `C34499`)** in JLCPCB's 3D SMT assembly preview before placing the order.
