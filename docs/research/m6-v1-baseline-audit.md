# Bravo V1.0 — Stock M6 LED Board Baseline Audit

**Ticket:** Wayfinder #10 (for Map #9: Bravo M6 SMD LED Board Replacement)  
**Primary Sources Inspected:**
- `Bravo-V1.0/EasyEDA Files/Bravo-M6-LED Board/Bravo-M6-LED Board.json` (plus M1–M5 & M7 EasyEDA JSONs for bus & driver tracing)
- `Bravo-V1.0/PCB Gerber Files V1.0/Gerber_PCB_Bravo-M6-LED Board.zip` (`GKO`, `NPTH.DRL`, `PTH.DRL`, `GTL`, `GBL`, `GTO`, `GBO`)
- `Bravo-V1.0/Schematic-PDFs/Schematic_Bravo-M6-LED Board_2021-12-20.pdf` (REV 1.1, dated 2021-11-23, 2 sheets)
- `Bravo-V1.0/BOM/Bravo_V1.0_BOM.xlsx`
- `HARDWARE_DESIGN_REVIEW.md`
- `M7-Rebuild/bravo_m7.py` and `M7-Rebuild/bravo_m7_pcb.py`
- Datasheets in `Bravo-V1.0/Data Sheets/`: `Flash-SST39SF0X0A.pdf`, `CY62256LL-70PC.pdf`, `74HC161.pdf`, `74HC173.pdf`, `74HC245.pdf`, `74HC283.pdf`, `74HC00.pdf`, `74HC02.pdf`, `74HC04.pdf`, `74HC08.pdf`

---

## Executive Summary

- **LED Census:** Stock M6 V1.0 (silkscreened `Bravo V1.0 - M6 V1.1`) populates **60 through-hole 5 mm LEDs** (`D601`–`D660`) arranged in 4 horizontal rows at a uniform `6.604 mm` (`0.260 in`) horizontal pitch: **17 RED**, **9 GREEN**, **17 YELLOW**, **17 BLUE**.
- **Buffering Gap:** Only **7 of 60 LEDs** (the 7 active-low control signals `#BO`, `#BI`, `#AO`, `#AI`, `#RO`, `#EO`, `#IC`) are buffered through `U601` (2/6 gates used) and `U602` (5/6 gates used) `74HC04` hex inverters. The remaining **53 LEDs** connect directly to active logic nets through 8× `470 Ω` 9-pin bussed SIP resistor arrays (`RA1`–`RA8`, COM pin 1 = `GND`), including **9 unbuffered `SST39SF010A` microcode ROM outputs** rated for only `-400 µA` `I_OH`.
- **80-Pin Bus Coverage:** Across the 80 stacking-bus pins (`H601` `LH` + `H602` `RH`), **60** are monitored by LEDs, **2** are power (`LH.1` `GND`, `LH.2` `+5V` — with **no `+5V` power LED**), **7 active bus signals are unmonitored** (`TO`, `TI`, `#HI`, `#INH`, `RX`, `TX`, `#RST`), and **11 pins are completely unused (`NC`)** across all M1–M7 (`RH.17–25`, `RH.27`, `RH.29`).
- **Mechanical Parity:** Stock M6's outline (`139.70 × 91.44 mm`), 4× M3 NPTH mounting holes (`3.200 mm` at `(3.81, 3.81)`, `(135.89, 3.81)`, `(3.81, 87.63)`, `(135.89, 87.63)` mm), and `LH`/`RH` 2×20 header Pin 1 coordinates (`(6.35, 21.59)` and `(130.81, 21.59)` mm) match `M7-Rebuild/bravo_m7_pcb.py` to **0.000 mm**. Note: stock M6 uses **2.00 mm × 45° corner chamfers** (not arcs) and tight **`0.889 mm` (35 mil)** header drills (flag W-8 in `HARDWARE_DESIGN_REVIEW.md`).

---

## 1. Complete Inventory of All 60 LEDs on Stock M6 V1.0

### Architecture & Polarity Notes
- **LED Footprint & Orientation:** Every LED (`D601`–`D660`) uses footprint `LED5MM` with two `0.813 mm` PTH drills spaced vertically at `2.54 mm` (`±1.27 mm` in Y around the listed center `(X, Y)`). Copper tracing on `Gerber_TopLayer.GTL` / `Gerber_BottomLayer.GBL` confirms that for all 60 LEDs:
  - **Top pad (`Y_center - 1.27 mm`) = Cathode (`K`)**, routed to `RA1`–`RA8` (`470 Ω` to `GND`).
  - **Bottom pad (`Y_center + 1.27 mm`) = Anode (`A`)**, routed directly to the bus signal net (53 unbuffered active-high LEDs) or to the output of a `74HC04` inverter gate on `U601`/`U602` (7 buffered active-low LEDs).
- **Resistor Networks (`RA1`–`RA8`):** All 8 networks are 9-pin bussed `470 Ω` SIP arrays (`HDR-M-2.54_1X9`, `0.889 mm` drills), Pin 1 (`COM`) = `GND`, Pins 2–9 = `R1`–`R8`. On `RA4`, pins 5–8 (`R4`–`R7`) are unused (`NC`).
- **Inverters (`U601`, `U602`):** Both are `74HC04` in `DIP-14_W7.62MM_SOCKET` (`0.800 mm` drills), pin 14 = `+5V`, pin 7 = `GND`, with local 100 nF ceramic bypass caps `601` and `602` (`CAP-TH_L4.0-W2.5-P5.00-D1.0`, `1.000 mm` drills). All 5 unused inverter inputs (`U601.3` p5, `U601.4` p9, `U601.5` p13, `U601.6` p11, and `U602.6` p11) are properly tied to `GND`.
- **Coordinate System:** All `(X, Y)` coordinates below are **KiCad board-relative Y-down** in mm, with `(0.00, 0.00)` at the top-left corner of the `139.70 × 91.44 mm` board outline (derived directly from `Gerber_BoardOutline.GKO` `X ∈ [0.00, 139.70]`, `Y ∈ [-91.44, 0.00]` via `X_kicad = X_gerber`, `Y_kicad = -Y_gerber`).

### Color & Group Summary
| Group (Silkscreen Box) | Refdes Range | Count | Color (Sch / Silk) | Bit Order (Left → Right) | Row Y (mm) | Resistor Array(s) | Buffered |
|---|---|---:|---|---|---:|---|---|
| **A Register** | `D601`–`D608` | 8 | RED | `A7` → `A0` (`D608` → `D601`) | `13.00` | `RA1` | 0 / 8 |
| **B Register** | `D609`–`D616` | 8 | RED | `B7` → `B0` (`D616` → `D609`) | `13.00` | `RA2` | 0 / 8 |
| **BUS** (Data BUS) | `D617`–`D624` | 8 | Green | `BUS7` → `BUS0` (`D624` → `D617`) | `33.15`–`33.20` | `RA3` | 0 / 8 |
| **Flags** (+ Clock) | `D627`, `D626`, `D625`, `D660` | 4 | Yellow, Red, Green, Blue | `FLZ`, `FLN`, `FLC`, `CLK` | `33.15` | `RA4` | 0 / 4 |
| **Memory Address** | `D628`–`D643` | 16 | YELLOW | `ADD15` → `ADD0` (`D643` → `D628`) | `53.00` | `RA6` (`ADD15–8`), `RA5` (`ADD7–0`) | 0 / 16 |
| **Control Signals** | `D644`–`D659` | 16 | BLUE | `CI` → `#BO` (`D659` → `D644`) | `80.00` | `RA8` (`CI–#EO`), `RA7` (`HI–#BO`) | **7 / 16** |
| **Total** | **`D601`–`D660`** | **60** | **17R / 9G / 17Y / 17B** | *(BOM orders 20R/10G/20Y/20B = 70)* | — | **8× 470 Ω SIP-9** | **7 buf / 53 unbuf** |

### Complete 60-LED Master Table
*(Verified by EasyEDA netlist parsing of `Bravo-M6-LED Board.json` + copper/drill tracing of `Gerber_PCB_Bravo-M6-LED Board.zip` + visual inspection of `Gerber_TopSilkLayer.GTO`.)*

| Refdes | Signal Net | Group | Color | Polarity | Buffered | Buffer Gate (In→Out) | RA / Pin | Center X (mm) | Center Y (mm) |
|---|---|---|---|---|---|---|---|---:|---:|
| `D601` | `A0` | A Register | RED | Active-HIGH | No | — | `RA1` p9 (`R8`) | `65.15` | `13.00` |
| `D602` | `A1` | A Register | RED | Active-HIGH | No | — | `RA1` p8 (`R7`) | `58.55` | `13.00` |
| `D603` | `A2` | A Register | RED | Active-HIGH | No | — | `RA1` p7 (`R6`) | `51.94` | `13.00` |
| `D604` | `A3` | A Register | RED | Active-HIGH | No | — | `RA1` p6 (`R5`) | `45.34` | `13.00` |
| `D605` | `A4` | A Register | RED | Active-HIGH | No | — | `RA1` p5 (`R4`) | `38.73` | `13.00` |
| `D606` | `A5` | A Register | RED | Active-HIGH | No | — | `RA1` p4 (`R3`) | `32.13` | `13.00` |
| `D607` | `A6` | A Register | RED | Active-HIGH | No | — | `RA1` p3 (`R2`) | `25.53` | `13.00` |
| `D608` | `A7` | A Register | RED | Active-HIGH | No | — | `RA1` p2 (`R1`) | `18.92` | `13.00` |
| `D609` | `B0` | B Register | RED | Active-HIGH | No | — | `RA2` p9 (`R8`) | `120.78` | `13.00` |
| `D610` | `B1` | B Register | RED | Active-HIGH | No | — | `RA2` p8 (`R7`) | `114.17` | `13.00` |
| `D611` | `B2` | B Register | RED | Active-HIGH | No | — | `RA2` p7 (`R6`) | `107.57` | `13.00` |
| `D612` | `B3` | B Register | RED | Active-HIGH | No | — | `RA2` p6 (`R5`) | `100.97` | `13.00` |
| `D613` | `B4` | B Register | RED | Active-HIGH | No | — | `RA2` p5 (`R4`) | `94.36` | `13.00` |
| `D614` | `B5` | B Register | RED | Active-HIGH | No | — | `RA2` p4 (`R3`) | `87.76` | `13.00` |
| `D615` | `B6` | B Register | RED | Active-HIGH | No | — | `RA2` p3 (`R2`) | `81.15` | `13.00` |
| `D616` | `B7` | B Register | RED | Active-HIGH | No | — | `RA2` p2 (`R1`) | `74.55` | `13.00` |
| `D617` | `BUS0` | BUS | Green | Active-HIGH | No | — | `RA3` p9 (`R8`) | `65.15` | `33.15` |
| `D618` | `BUS1` | BUS | Green | Active-HIGH | No | — | `RA3` p8 (`R7`) | `58.55` | `33.15` |
| `D619` | `BUS2` | BUS | Green | Active-HIGH | No | — | `RA3` p7 (`R6`) | `51.94` | `33.15` |
| `D620` | `BUS3` | BUS | Green | Active-HIGH | No | — | `RA3` p6 (`R5`) | `45.34` | `33.15` |
| `D621` | `BUS4` | BUS | Green | Active-HIGH | No | — | `RA3` p5 (`R4`) | `38.73` | `33.20` |
| `D622` | `BUS5` | BUS | Green | Active-HIGH | No | — | `RA3` p4 (`R3`) | `32.13` | `33.20` |
| `D623` | `BUS6` | BUS | Green | Active-HIGH | No | — | `RA3` p3 (`R2`) | `25.53` | `33.20` |
| `D624` | `BUS7` | BUS | Green | Active-HIGH | No | — | `RA3` p2 (`R1`) | `18.92` | `33.20` |
| `D625` | `FLC` | Flags | Green | Active-HIGH | No | — | `RA4` p4 (`R3`) | `99.57` | `33.15` |
| `D626` | `FLN` | Flags | Red | Active-HIGH | No | — | `RA4` p3 (`R2`) | `92.96` | `33.15` |
| `D627` | `FLZ` | Flags | Yellow | Active-HIGH | No | — | `RA4` p2 (`R1`) | `86.36` | `33.15` |
| `D628` | `ADD0` | Memory Address | YELLOW | Active-HIGH | No | — | `RA5` p9 (`R8`) | `117.98` | `53.00` |
| `D629` | `ADD1` | Memory Address | YELLOW | Active-HIGH | No | — | `RA5` p8 (`R7`) | `111.38` | `53.00` |
| `D630` | `ADD2` | Memory Address | YELLOW | Active-HIGH | No | — | `RA5` p7 (`R6`) | `104.78` | `53.00` |
| `D631` | `ADD3` | Memory Address | YELLOW | Active-HIGH | No | — | `RA5` p6 (`R5`) | `98.17` | `53.00` |
| `D632` | `ADD4` | Memory Address | YELLOW | Active-HIGH | No | — | `RA5` p5 (`R4`) | `91.57` | `53.00` |
| `D633` | `ADD5` | Memory Address | YELLOW | Active-HIGH | No | — | `RA5` p4 (`R3`) | `84.96` | `53.00` |
| `D634` | `ADD6` | Memory Address | YELLOW | Active-HIGH | No | — | `RA5` p3 (`R2`) | `78.36` | `53.00` |
| `D635` | `ADD7` | Memory Address | YELLOW | Active-HIGH | No | — | `RA5` p2 (`R1`) | `71.75` | `53.00` |
| `D636` | `ADD8` | Memory Address | YELLOW | Active-HIGH | No | — | `RA6` p9 (`R8`) | `65.15` | `53.00` |
| `D637` | `ADD9` | Memory Address | YELLOW | Active-HIGH | No | — | `RA6` p8 (`R7`) | `58.55` | `53.00` |
| `D638` | `ADD10` | Memory Address | YELLOW | Active-HIGH | No | — | `RA6` p7 (`R6`) | `51.94` | `53.00` |
| `D639` | `ADD11` | Memory Address | YELLOW | Active-HIGH | No | — | `RA6` p6 (`R5`) | `45.34` | `53.00` |
| `D640` | `ADD12` | Memory Address | YELLOW | Active-HIGH | No | — | `RA6` p5 (`R4`) | `38.73` | `53.00` |
| `D641` | `ADD13` | Memory Address | YELLOW | Active-HIGH | No | — | `RA6` p4 (`R3`) | `32.13` | `53.00` |
| `D642` | `ADD14` | Memory Address | YELLOW | Active-HIGH | No | — | `RA6` p3 (`R2`) | `25.53` | `53.00` |
| `D643` | `ADD15` | Memory Address | YELLOW | Active-HIGH | No | — | `RA6` p2 (`R1`) | `18.93` | `53.00` |
| `D644` | `#BO` | Control Signals | BLUE | Active-LOW | **Yes** | `U602.5` (p13→p12) | `RA7` p9 (`R8`) | `118.49` | `80.00` |
| `D645` | `#BI` | Control Signals | BLUE | Active-LOW | **Yes** | `U602.4` (p9→p8) | `RA7` p8 (`R7`) | `111.89` | `80.00` |
| `D646` | `#AO` | Control Signals | BLUE | Active-LOW | **Yes** | `U602.3` (p5→p6) | `RA7` p7 (`R6`) | `105.28` | `80.00` |
| `D647` | `#AI` | Control Signals | BLUE | Active-LOW | **Yes** | `U602.2` (p3→p4) | `RA7` p6 (`R5`) | `98.68` | `80.00` |
| `D648` | `#RO` | Control Signals | BLUE | Active-LOW | **Yes** | `U602.1` (p1→p2) | `RA7` p5 (`R4`) | `92.08` | `80.00` |
| `D649` | `RI` | Control Signals | BLUE | Active-HIGH | No | — | `RA7` p4 (`R3`) | `85.47` | `80.00` |
| `D650` | `MI` | Control Signals | BLUE | Active-HIGH | No | — | `RA7` p3 (`R2`) | `78.87` | `80.00` |
| `D651` | `HI` | Control Signals | BLUE | Active-HIGH | No | — | `RA7` p2 (`R1`) | `72.26` | `80.00` |
| `D652` | `#EO` | Control Signals | BLUE | Active-LOW | **Yes** | `U601.2` (p3→p4) | `RA8` p9 (`R8`) | `65.66` | `80.00` |
| `D653` | `ES` | Control Signals | BLUE | Active-HIGH | No | — | `RA8` p8 (`R7`) | `59.05` | `80.00` |
| `D654` | `EC` | Control Signals | BLUE | Active-HIGH | No | — | `RA8` p7 (`R6`) | `52.45` | `80.00` |
| `D655` | `#IC` | Control Signals | BLUE | Active-LOW | **Yes** | `U601.1` (p1→p2) | `RA8` p6 (`R5`) | `45.85` | `80.00` |
| `D656` | `TR` | Control Signals | BLUE | Active-HIGH | No | — | `RA8` p5 (`R4`) | `39.24` | `80.00` |
| `D657` | `CEME` | Control Signals | BLUE | Active-HIGH | No | — | `RA8` p4 (`R3`) | `32.64` | `80.00` |
| `D658` | `CO` | Control Signals | BLUE | Active-HIGH | No | — | `RA8` p3 (`R2`) | `26.04` | `80.00` |
| `D659` | `CI` | Control Signals | BLUE | Active-HIGH | No | — | `RA8` p2 (`R1`) | `19.43` | `80.00` |
| `D660` | `CLK` | Flags (Clock) | Blue | Active-HIGH | No | — | `RA4` p9 (`R8`) | `115.19` | `33.15` |

---

## 2. Complete 80-Pin `LH` + `RH` Bus Pinout (M1–M7 & `M7-Rebuild`)

Verified across all 7 EasyEDA schematic JSONs (`M1`–`M7`) and `M7-Rebuild/bravo_m7.py` (`H701` / `H702`, lines 1311–1390): **0 net mismatches across all 80 pins**.

### Summary of Unmonitored & Unused Signals on Stock M6
- **7 active bus signals unmonitored on M6:**
  1. `TO` (`LH.3`) — UART TX Output strobe (M5 `U506.4` → M4 `U404.1`)
  2. `TI` (`LH.5`) — UART TX Input load strobe (M5 `U506.1` → M4 `U404.3`)
  3. `#HI` (`LH.7`) — Active-low inverted `HI` high-byte select (M5 `U508.1` → M1, M3, M5)
  4. `#INH` (`RH.31`) — Active-low Memory Inhibit (M3 only, pulled up to `+5V` via `R301` 4.7 kΩ; `NC` on M1/M2/M4/M5/M6/M7 and `M7-Rebuild`)
  5. `RX` (`RH.35`) — UART Receive serial line (M4 `H404.9` FTDI → M4 `U407`/`U410`, M7)
  6. `TX` (`RH.37`) — UART Transmit serial line (M4 `U402.Q7` → M4 `H404.5` FTDI, M7)
  7. `#RST` (`RH.39`) — Active-low System Reset (M1 `SW101`/`R101`, M3, M5, M7)
- **1 power rail unmonitored on M6:**
  - `+5V` (`LH.2`) — Connected to `U601`/`U602` VCC and bypass caps `601`/`602`, but stock M6 has **no `+5V` power indicator LED**.
- **11 completely unused / reserved (`NC`) pins across all M1–M7:**
  - `RH.17`, `RH.18`, `RH.19`, `RH.20`, `RH.21`, `RH.22`, `RH.23`, `RH.24`, `RH.25`, `RH.27`, `RH.29` (marked `X` on M6 top silkscreen). *(Note: `M7-Rebuild` also leaves `RH.31` `#INH` as `NC`, for 12 `NC` pins on `H702`.)*

### Left Header (`LH` — `H601` on M6, `H701` on M7-Rebuild)
Pin 1 at `(6.35, 21.59)` mm, Pin 2 at `(8.89, 21.59)` mm, 2.54 mm pitch down to Pin 39/40 at `Y = 69.85` mm.

| Pin | Row | X, Y (mm) | Canonical Net | M1–M5 Connected | M7-Rebuild (`H701`) | Stock M6 (`H601`) | M6 Status |
|---:|---:|---|---|---|---|---|---|
| 1 | 0 | `6.35, 21.59` | `GND` | M1, M2, M3, M4, M5 | `GND` | `GND` | Power (Ground) |
| 2 | 0 | `8.89, 21.59` | `+5V` | M1, M2, M3, M4, M5 | `+5V_STACK` | `+5V` | **UNMONITORED (Power rail, no LED)** |
| 3 | 1 | `6.35, 24.13` | `TO` | M4, M5 | `TO` | `NC` | **UNMONITORED** |
| 4 | 1 | `8.89, 24.13` | `FLZ` | M2, M5 | `FLZ` | `FLZ` | Monitored (`D627`, Yellow, unbuf) |
| 5 | 2 | `6.35, 26.67` | `TI` | M4, M5 | `TI` | `NC` | **UNMONITORED** |
| 6 | 2 | `8.89, 26.67` | `FLN` | M2, M5 | `FLN` | `FLN` | Monitored (`D626`, Red, unbuf) |
| 7 | 3 | `6.35, 29.21` | `#HI` | M1, M3, M5 | `#HI` | `NC` | **UNMONITORED** |
| 8 | 3 | `8.89, 29.21` | `FLC` | M2, M5 | `FLC` | `FLC` | Monitored (`D625`, Green, unbuf) |
| 9 | 4 | `6.35, 31.75` | `CI` | M1, M5 | `CI` | `CI` | Monitored (`D659`, Blue, unbuf) |
| 10 | 4 | `8.89, 31.75` | `ADD0` | M3 | `ADD0` | `ADD0` | Monitored (`D628`, Yellow, unbuf) |
| 11 | 5 | `6.35, 34.29` | `CO` | M1, M5 | `CO` | `CO` | Monitored (`D658`, Blue, unbuf) |
| 12 | 5 | `8.89, 34.29` | `ADD1` | M3 | `ADD1` | `ADD1` | Monitored (`D629`, Yellow, unbuf) |
| 13 | 6 | `6.35, 36.83` | `CEME` | M1, M3, M5 | `CEME` | `CEME` | Monitored (`D657`, Blue, unbuf) |
| 14 | 6 | `8.89, 36.83` | `ADD2` | M3 | `ADD2` | `ADD2` | Monitored (`D630`, Yellow, unbuf) |
| 15 | 7 | `6.35, 39.37` | `TR` | M5 | `TR` | `TR` | Monitored (`D656`, Blue, unbuf) |
| 16 | 7 | `8.89, 39.37` | `ADD3` | M3 | `ADD3` | `ADD3` | Monitored (`D631`, Yellow, unbuf) |
| 17 | 8 | `6.35, 41.91` | `#IC` | M5 | `#IC` | `#IC` | Monitored (`D655`, Blue, buf `U601.1`) |
| 18 | 8 | `8.89, 41.91` | `ADD4` | M3 | `ADD4` | `ADD4` | Monitored (`D632`, Yellow, unbuf) |
| 19 | 9 | `6.35, 44.45` | `EC` | M2, M3, M5 | `EC` | `EC` | Monitored (`D654`, Blue, unbuf) |
| 20 | 9 | `8.89, 44.45` | `ADD5` | M3 | `ADD5` | `ADD5` | Monitored (`D633`, Yellow, unbuf) |
| 21 | 10 | `6.35, 46.99` | `ES` | M2, M5 | `ES` | `ES` | Monitored (`D653`, Blue, unbuf) |
| 22 | 10 | `8.89, 46.99` | `ADD6` | M3 | `ADD6` | `ADD6` | Monitored (`D634`, Yellow, unbuf) |
| 23 | 11 | `6.35, 49.53` | `#EO` | M2, M5 | `#EO` | `#EO` | Monitored (`D652`, Blue, buf `U601.2`) |
| 24 | 11 | `8.89, 49.53` | `ADD7` | M3 | `ADD7` | `ADD7` | Monitored (`D635`, Yellow, unbuf) |
| 25 | 12 | `6.35, 52.07` | `HI` | M1, M3, M5 | `HI` | `HI` | Monitored (`D651`, Blue, unbuf) |
| 26 | 12 | `8.89, 52.07` | `ADD8` | M3 | `ADD8` | `ADD8` | Monitored (`D636`, Yellow, unbuf) |
| 27 | 13 | `6.35, 54.61` | `MI` | M3, M5 | `MI` | `MI` | Monitored (`D650`, Blue, unbuf) |
| 28 | 13 | `8.89, 54.61` | `ADD9` | M3 | `ADD9` | `ADD9` | Monitored (`D637`, Yellow, unbuf) |
| 29 | 14 | `6.35, 57.15` | `RI` | M3, M5 | `RI` | `RI` | Monitored (`D649`, Blue, unbuf) |
| 30 | 14 | `8.89, 57.15` | `ADD10` | M3 | `ADD10` | `ADD10` | Monitored (`D638`, Yellow, unbuf) |
| 31 | 15 | `6.35, 59.69` | `#RO` | M3, M5 | `#RO` | `#RO` | Monitored (`D648`, Blue, buf `U602.1`) |
| 32 | 15 | `8.89, 59.69` | `ADD11` | M3 | `ADD11` | `ADD11` | Monitored (`D639`, Yellow, unbuf) |
| 33 | 16 | `6.35, 62.23` | `#AI` | M2, M5 | `#AI` | `#AI` | Monitored (`D647`, Blue, buf `U602.2`) |
| 34 | 16 | `8.89, 62.23` | `ADD12` | M3 | `ADD12` | `ADD12` | Monitored (`D640`, Yellow, unbuf) |
| 35 | 17 | `6.35, 64.77` | `#AO` | M2, M5 | `#AO` | `#AO` | Monitored (`D646`, Blue, buf `U602.3`) |
| 36 | 17 | `8.89, 64.77` | `ADD13` | M3 | `ADD13` | `ADD13` | Monitored (`D641`, Yellow, unbuf) |
| 37 | 18 | `6.35, 67.31` | `#BI` | M2, M5 | `#BI` | `#BI` | Monitored (`D645`, Blue, buf `U602.4`) |
| 38 | 18 | `8.89, 67.31` | `ADD14` | M3 | `ADD14` | `ADD14` | Monitored (`D642`, Yellow, unbuf) |
| 39 | 19 | `6.35, 69.85` | `#BO` | M2, M5 | `#BO` | `#BO` | Monitored (`D644`, Blue, buf `U602.5`) |
| 40 | 19 | `8.89, 69.85` | `ADD15` | M3 | `ADD15` | `ADD15` | Monitored (`D643`, Yellow, unbuf) |

### Right Header (`RH` — `H602` on M6, `H702` on M7-Rebuild)
Pin 1 at `(130.81, 21.59)` mm, Pin 2 at `(133.35, 21.59)` mm, 2.54 mm pitch down to Pin 39/40 at `Y = 69.85` mm.

| Pin | Row | X, Y (mm) | Canonical Net | M1–M5 Connected | M7-Rebuild (`H702`) | Stock M6 (`H602`) | M6 Status |
|---:|---:|---|---|---|---|---|---|
| 1 | 0 | `130.81, 21.59` | `BUS0` | M1, M2, M3, M4, M5 | `BUS0` | `BUS0` | Monitored (`D617`, Green, unbuf) |
| 2 | 0 | `133.35, 21.59` | `A0` | M2 | `A0` | `A0` | Monitored (`D601`, Red, unbuf) |
| 3 | 1 | `130.81, 24.13` | `BUS1` | M1, M2, M3, M4, M5 | `BUS1` | `BUS1` | Monitored (`D618`, Green, unbuf) |
| 4 | 1 | `133.35, 24.13` | `A1` | M2 | `A1` | `A1` | Monitored (`D602`, Red, unbuf) |
| 5 | 2 | `130.81, 26.67` | `BUS2` | M1, M2, M3, M4, M5 | `BUS2` | `BUS2` | Monitored (`D619`, Green, unbuf) |
| 6 | 2 | `133.35, 26.67` | `A2` | M2 | `A2` | `A2` | Monitored (`D603`, Red, unbuf) |
| 7 | 3 | `130.81, 29.21` | `BUS3` | M1, M2, M3, M4, M5 | `BUS3` | `BUS3` | Monitored (`D620`, Green, unbuf) |
| 8 | 3 | `133.35, 29.21` | `A3` | M2 | `A3` | `A3` | Monitored (`D604`, Red, unbuf) |
| 9 | 4 | `130.81, 31.75` | `BUS4` | M1, M2, M3, M4, M5 | `BUS4` | `BUS4` | Monitored (`D621`, Green, unbuf) |
| 10 | 4 | `133.35, 31.75` | `A4` | M2 | `A4` | `A4` | Monitored (`D605`, Red, unbuf) |
| 11 | 5 | `130.81, 34.29` | `BUS5` | M1, M2, M3, M4, M5 | `BUS5` | `BUS5` | Monitored (`D622`, Green, unbuf) |
| 12 | 5 | `133.35, 34.29` | `A5` | M2 | `A5` | `A5` | Monitored (`D606`, Red, unbuf) |
| 13 | 6 | `130.81, 36.83` | `BUS6` | M1, M2, M3, M4 | `BUS6` | `BUS6` | Monitored (`D623`, Green, unbuf) |
| 14 | 6 | `133.35, 36.83` | `A6` | M2 | `A6` | `A6` | Monitored (`D607`, Red, unbuf) |
| 15 | 7 | `130.81, 39.37` | `BUS7` | M1, M2, M3, M4 | `BUS7` | `BUS7` | Monitored (`D624`, Green, unbuf) |
| 16 | 7 | `133.35, 39.37` | `A7` | M2 | `A7` | `A7` | Monitored (`D608`, Red, unbuf) |
| 17 | 8 | `130.81, 41.91` | `NC` | — | `NC` | `NC` | **UNUSED (`X` on silk)** |
| 18 | 8 | `133.35, 41.91` | `NC` | — | `NC` | `NC` | **UNUSED (`X` on silk)** |
| 19 | 9 | `130.81, 44.45` | `NC` | — | `NC` | `NC` | **UNUSED (`X` on silk)** |
| 20 | 9 | `133.35, 44.45` | `NC` | — | `NC` | `NC` | **UNUSED (`X` on silk)** |
| 21 | 10 | `130.81, 46.99` | `NC` | — | `NC` | `NC` | **UNUSED (`X` on silk)** |
| 22 | 10 | `133.35, 46.99` | `NC` | — | `NC` | `NC` | **UNUSED (`X` on silk)** |
| 23 | 11 | `130.81, 49.53` | `NC` | — | `NC` | `NC` | **UNUSED (`X` on silk)** |
| 24 | 11 | `133.35, 49.53` | `NC` | — | `NC` | `NC` | **UNUSED (`X` on silk)** |
| 25 | 12 | `130.81, 52.07` | `NC` | — | `NC` | `NC` | **UNUSED (`X` on silk)** |
| 26 | 12 | `133.35, 52.07` | `B0` | M2 | `B0` | `B0` | Monitored (`D609`, Red, unbuf) |
| 27 | 13 | `130.81, 54.61` | `NC` | — | `NC` | `NC` | **UNUSED (`X` on silk)** |
| 28 | 13 | `133.35, 54.61` | `B1` | M2 | `B1` | `B1` | Monitored (`D610`, Red, unbuf) |
| 29 | 14 | `130.81, 57.15` | `NC` | — | `NC` | `NC` | **UNUSED (`X` on silk)** |
| 30 | 14 | `133.35, 57.15` | `B2` | M2 | `B2` | `B2` | Monitored (`D611`, Red, unbuf) |
| 31 | 15 | `130.81, 59.69` | `#INH` | M3 (`R301` 4.7k PU) | `NC` | `NC` | **UNMONITORED** |
| 32 | 15 | `133.35, 59.69` | `B3` | M2 | `B3` | `B3` | Monitored (`D612`, Red, unbuf) |
| 33 | 16 | `130.81, 62.23` | `CLK` | M1, M2, M3, M4, M5 | `CLK` | `CLK` | Monitored (`D660`, Blue, unbuf) |
| 34 | 16 | `133.35, 62.23` | `B4` | M2 | `B4` | `B4` | Monitored (`D613`, Red, unbuf) |
| 35 | 17 | `130.81, 64.77` | `RX` | M4 | `RX` | `NC` | **UNMONITORED** |
| 36 | 17 | `133.35, 64.77` | `B5` | M2 | `B5` | `B5` | Monitored (`D614`, Red, unbuf) |
| 37 | 18 | `130.81, 67.31` | `TX` | M4 | `TX` | `NC` | **UNMONITORED** |
| 38 | 18 | `133.35, 67.31` | `B6` | M2 | `B6` | `B6` | Monitored (`D615`, Red, unbuf) |
| 39 | 19 | `130.81, 69.85` | `#RST` | M1, M3, M5 | `SYS_RST` (`#RST`) | `NC` | **UNMONITORED** |
| 40 | 19 | `133.35, 69.85` | `B7` | M2 | `B7` | `B7` | Monitored (`D616`, Red, unbuf) |

---

## 3. Exact Mechanical Geometry & Silkscreen Layout

### Board Outline & Stack-Up Parity (`GKO`, `NPTH.DRL`, `PTH.DRL` vs `M7-Rebuild/bravo_m7_pcb.py`)

| Feature | Stock M6 (`Gerber_PCB_Bravo-M6-LED Board.zip`) | `M7-Rebuild/bravo_m7_pcb.py` | Delta |
|---|---|---|---|
| **Board Width × Height** | **`139.70 × 91.44 mm`** (`5.500 × 3.600 in`) | `139.70 × 91.44 mm` main body (+ 64×12.7 mm bottom switch tab) | `0.000 mm` |
| **Corner Geometry** | **2.00 mm × 2.00 mm 45° chamfers** (8 straight segments in `GKO`) | `R = 2.00 mm` circular arcs (`MAIN_CORNER_R = 2.0`) | Both stay inside `139.70 × 91.44 mm` envelope |
| **MH1 (Top-Left)** | `(3.810, 3.810) mm`, NPTH `Ø 3.200 mm` | `(3.81, 3.81) mm`, NPTH `Ø 3.2 mm` | `0.000 mm` |
| **MH2 (Top-Right)** | `(135.890, 3.810) mm`, NPTH `Ø 3.200 mm` | `(135.89, 3.81) mm`, NPTH `Ø 3.2 mm` | `0.000 mm` |
| **MH3 (Bottom-Left)** | `(3.810, 87.630) mm`, NPTH `Ø 3.200 mm` | `(3.81, 87.63) mm`, NPTH `Ø 3.2 mm` | `0.000 mm` |
| **MH4 (Bottom-Right)** | `(135.890, 87.630) mm`, NPTH `Ø 3.200 mm` | `(135.89, 87.63) mm`, NPTH `Ø 3.2 mm` | `0.000 mm` |
| **`LH` (`H601`/`H701`) Pin 1** | `(6.350, 21.590) mm` | `(6.35, 21.59) mm` | `0.000 mm` |
| **`LH` Pin 2 / Pin 39 / Pin 40** | `(8.890, 21.590)` / `(6.350, 69.850)` / `(8.890, 69.850) mm` | Identical | `0.000 mm` |
| **`RH` (`H602`/`H702`) Pin 1** | `(130.810, 21.590) mm` | `(130.81, 21.59) mm` | `0.000 mm` |
| **`RH` Pin 2 / Pin 39 / Pin 40** | `(133.350, 21.590)` / `(130.810, 69.850)` / `(133.350, 69.850) mm` | Identical | `0.000 mm` |
| **Header Pitch & Orientation** | `2.54 mm` grid, vertical 2×20, odd pins left column / even pins right column | `PinHeader_2x20_P2.54mm_Vertical` (identical) | `0.000 mm` |
| **Header Drill Size** | **`0.889 mm` (35 mil)** *(tight vs 0.905 mm square-pin diagonal — W-8)* | `1.00 mm` (KiCad standard `PinHeader_2x20`) | `+0.111 mm` (fix W-8 in M6 rebuild!) |

### Complete Stock M6 Drill Census (`342` Total Holes)
- **NPTH (`4`):** `3.200 mm` × 4 (M3 corner mounting holes).
- **PTH (`338`):**
  - `0.306 mm` × 34 (signal/power vias)
  - `0.800 mm` × 28 (`U601` + `U602` 2× DIP-14 sockets)
  - `0.813 mm` × 120 (60 LEDs × 2 leads)
  - `0.889 mm` × 152 (`H601` 40 + `H602` 40 + `RA1`–`RA8` 8×9 = 72)
  - `1.000 mm` × 4 (`601` + `602` 2× 100 nF ceramic bypass caps)

### Support Component Placement on Stock M6 (KiCad Y-Down)
- **`U602` (`74HC04`, buffers `#RO/#AI/#AO/#BI/#BO`):** DIP-14 horizontal, pins `X = 50.29..65.53 mm`, `Y = 65.19` (top row, pin 14 `+5V` at `50.29, 65.19`) & `72.81 mm` (bottom row, pin 1 `#RO` at `50.29, 72.81`), center `(57.91, 69.00) mm`.
- **`U601` (`74HC04`, buffers `#IC/#EO`):** DIP-14 horizontal, pins `X = 76.96..92.20 mm`, `Y = 65.19` (pin 14 `+5V` at `76.96, 65.19`) & `72.81 mm` (pin 1 `#IC` at `76.96, 72.81`), center `(84.58, 69.00) mm`.
- **`RA1`–`RA8` (horizontal 1×9 SIP arrays, pin 1 `GND` on left):**
  - `RA1`: `X = 32.51..52.83`, `Y = 5.21 mm` | `RA2`: `X = 87.88..108.20`, `Y = 5.21 mm`
  - `RA3`: `X = 32.51..52.83`, `Y = 26.29 mm` | `RA4`: `X = 87.88..108.20`, `Y = 26.29 mm`
  - `RA6`: `X = 32.51..52.83`, `Y = 46.00 mm` | `RA5`: `X = 87.88..108.20`, `Y = 46.00 mm`
  - `RA8`: `X = 19.43..39.75`, `Y = 69.00 mm` | `RA7`: `X = 100.58..120.90`, `Y = 69.00 mm`

### Top Silkscreen Grouping & Annotations (`Gerber_TopSilkLayer.GTO`)
- **6 Boxed Functional Zones** (enclosed by crisp rectangular silkscreen borders spanning `X ≈ 14.5..124.5 mm`, `Y ≈ 1.5..88.5 mm`):
  1. `A Register` (top-left): `RED`, `RA1 470`, `D608..D601`, bottom bit labels `A7..A0`.
  2. `B Register` (top-right): `RED`, `RA2 470`, `D616..D609`, bottom bit labels `B7..B0`.
  3. `BUS` (mid-left): `Green`, `RA3 470`, `D624..D617`, bottom bit labels `BUS7..BUS0`.
  4. `Flags` (mid-right): `RA4 470`, `D627` (`Yellow`, `FLZ`), `D626` (`Red`, `FLN`), `D625` (`Green`, `FLC`), and `D660` (`Blue`, `CLK`).
  5. `Memory Address` (row 3 full width): `YELLOW`, `RA6 470`, `RA5 470`, `D643..D628`, bottom bit labels `ADD15..ADD0`.
  6. `Control Signals` (row 4 full width): `BLUE`, `RA8 470`, `602 100nf`, `U602 74HC04`, `601 100nf`, `U601 74HC04`, `RA7 470`, `D659..D644`, bottom signal labels `CI, CO, CE/ME, TR, IC, EC, ES, EO, HI, MI, RI, RO, AI, AO, BI, BO` *(note: active-low overbars are omitted on the bottom LED labels, though present on the `LH` header legend)*.
- **Full 80-Pin Header Legends:** Every pin of `H601` (`LH`) and `H602` (`RH`) is labeled on the top silkscreen with overbars on active-low signals (`HĪ`, `IC̄`, `EŌ`, `RŌ`, `AĪ`, `AŌ`, `BĪ`, `BŌ`, `INH̄`, `RST̄`) and `X` on the 11 unused `RH` pins.
- **Board Version Text:** `Bravo V1.0 - M6 V1.1` in bottom-right corner below `RH`. Bottom silkscreen (`GBO`) contains only a small graphic/logo near `(119.9, 86.3) mm`.

---

## 4. Electrical Loading Profile of Every Monitored Net's Driver IC (M1–M5)

All DC specifications below are verified directly from the primary datasheets in `Bravo-V1.0/Data Sheets/` and cross-checked against `HARDWARE_DESIGN_REVIEW.md` (§2.1–2.2, §4).

### Driver IC DC Specifications (`V_CC = 4.5 V` / `5.0 V`)

| Driver IC | Datasheets in Repo | Rated `V_OH(min)` @ `I_OH` | Rated `V_OL(max)` @ `I_OL` | Abs Max `I_O` / `I_CC,GND` | Downstream `74HC` `V_IH(min)` |
|---|---|---|---|---|---|
| **`SST39SF010A` / `040`** | `Flash-SST39SF0X0A.pdf` Table 7, p. 12 | **`2.4 V` @ `-400 µA`** (`V_DD = 4.5 V`) | `0.4 V` @ `2.1 mA` | — *(TTL-grade weak pull-up)* | `3.15 V` @ 4.5 V / `3.5 V` @ 5.0 V |
| **`CY62256LL`** | `CY62256LL-70PC.pdf` p. 4 | **`2.4 V` @ `-1.0 mA`** (`V_CC = 4.5 V`) | `0.4 V` @ `2.1 mA` | `20 mA` (LOW) | `3.15 V` @ 4.5 V / `3.5 V` @ 5.0 V |
| **`74HC161`** | `74HC161.pdf` p. 4 | `3.98 V` (25 °C) / `3.84 V` (-40..85 °C) @ **`-4 mA`** | `0.26 V` / `0.33 V` @ `4 mA` | `±25 mA` / **`±50 mA`** | `3.15 V` @ 4.5 V |
| **`74HC173`** | `74HC173.pdf` p. 4 | `3.98 V` (25 °C) / `3.84 V` (-40..85 °C) @ **`-6 mA`** | `0.26 V` / `0.33 V` @ `6 mA` | `±25 mA` / **`±70 mA`** | `3.15 V` @ 4.5 V |
| **`74HC245`** | `74HC245.pdf` §6.1 p. 4 & §6.5 p. 5 | `3.98 V` (25 °C) / `3.84 V` (-40..85 °C) @ **`-6 mA`** | `0.26 V` / `0.33 V` @ `6 mA` | `±35 mA` / **`±70 mA`** | `3.15 V` @ 4.5 V |
| **`74HC283`** | `74HC283.pdf` pp. 6–8 | `3.98 V` (25 °C) / `3.84 V` (-40..85 °C) @ **`-4 mA`** | `0.26 V` / `0.33 V` @ `4 mA` | `±25 mA` / **`±50 mA`** | `3.15 V` @ 4.5 V |
| **`74HC00`/`02`/`04`/`08`** | `74HC00.pdf` pp. 4–5, `74HC02.pdf` p. 4, `74HC04.pdf` pp. 4–5, `74HC08.pdf` pp. 4–5 | `3.98 V` (25 °C) / `3.84 V` (-40..85 °C) @ **`-4 mA`** | `0.26 V` / `0.33 V` @ `4 mA` | `±25 mA` / **`±50 mA`** | `3.15 V` @ 4.5 V |

### Signal-by-Signal Loading Audit Across M1–M5

| Monitored Signal Group | Count | Primary Driver IC(s) on M1–M5 | Stock M6 Load (`470 Ω` + 5 mm LED) | Loading Risk & Verdict |
|---|---|---|---|---|
| **9 Active-High Control Lines** (`RI, MI, HI, ES, EC, TR, CEME, CO, CI`) | 9 | **M5 `U504` (`SST39SF010A`):** `HI` (p21), `MI` (p20), `RI` (p19)<br>**M5 `U505` (`SST39SF010A`):** `CI` (p21), `CO` (p20), `CEME` (p19), `TR` (p18), `EC` (p15), `ES` (p14) | **Unbuffered** Blue LED (`V_f ≈ 2.8–3.2 V`) + `470 Ω` → attempts **`~3.8–4.7 mA`** (**10× rated `I_OH = -400 µA`**) | **CRITICAL (C-2):** Severe `V_OH` droop below downstream `74HC` `V_IH(min)` (`3.15–3.5 V`); `RI` (`C311`) and `TR` (`C509`) also carry 470 pF direct capacitive glitch caps. **Must buffer.** |
| **7 Active-Low Control Lines** (`#BO, #BI, #AO, #AI, #RO, #EO, #IC`) | 7 | **M5 `U504` (`SST39SF010A`):** `#BO` (p13), `#BI` (p14), `#AO` (p15), `#AI` (p17), `#RO` (p18)<br>**M5 `U505` (`SST39SF010A`):** `#EO` (p13), `#IC` (p17) | **Buffered** via M6 `U601`/`U602` (`74HC04`) → CMOS input load `≤ 1 µA` on `U504`/`U505`; `74HC04` output drives ~4 mA | **Safe on M5** (already buffered on stock M6); keep buffered in SMD replacement. |
| **Address Bus** (`ADD0`–`ADD15`) | 16 | **M3 `U301`–`U304` (`74HC161`, 4 bits/IC):** `Q0–Q3` (pins 14, 13, 12, 11) | **Unbuffered** Yellow LED (`V_f ≈ 2.0 V`) + `470 Ω` → **`~6.4 mA/pin`**, **`~25.5 mA/IC`** (**1.6× rated `I_OH = -4 mA`**) | **HIGH:** Degrades `V_OH` into `CY62256`/`SST39SF040` and `U310`/`U309` (`ADD15`). **Must buffer.** |
| **Registers A & B** (`A0–A7`, `B0–B7`) | 16 | **M2 `U201`–`U202` (`74HC173`)** for `A0–A7`, **`U204`–`U205` (`74HC173`)** for `B0–B7`: `Q0–Q3` (pins 3–6) | **Unbuffered** Red LED (`V_f ≈ 1.8–2.0 V`) + `470 Ω` → **`~6.4–6.8 mA/pin`**, **`~26–27 mA/IC`** (at/above rated `I_OH = -6 mA`) | **MODERATE–HIGH:** Exceeds rated `I_OH` at 4.5 V; degrades `V_OH` into ALU (`U207`/`U208`, `U212`/`U213`). **Must buffer.** |
| **Data Bus** (`BUS0`–`BUS7`) | 8 | Tri-state bus driven by **6× `74HC245`** (`M1: U105/U106`, `M2: U203/U206/U209`, `M4: U409`), **`M3: U305` (`CY62256`)**, and **`M3: U306` (`SST39SF040`)**, pulled up to `+5V` by **`M1: RA101` (470 Ω)** | **Unbuffered** Green LED (`V_f ≈ 2.1–2.2 V`) + `470 Ω` to `GND` (~6 mA when HIGH) fighting `RA101` (470 Ω to `+5V`) | **CRITICAL (C-1 + C-2):** (1) `RA101 = 470 Ω` sinks **~9.9 mA/pin (~79.5 mA total)** at `0x00`, violating `74HC245` abs max `I_GND = ±70 mA` and overloading `CY62256`/`SST39SF040` by **4.7× `I_OL`**. (2) Idle bus forms a `470 Ω / (LED + 470 Ω)` divider (~3.5 V), dimly lighting `BUS0–7` LEDs near `V_IH(min)`. **Must buffer on M6** (and replace `RA101` with `4.7–10 kΩ` on M1). |
| **ALU Flags** (`FLZ`, `FLN`, `FLC`) | 3 | **`FLZ`:** M2 `U211.1` (`74HC08` p8)<br>**`FLN`:** M2 `U208` (`74HC283` p10 `S4`)<br>**`FLC`:** M2 `U208` (`74HC283` p9 `C4`) | **Unbuffered** Yellow/Red/Green LED + `470 Ω` → **`~6.0–6.8 mA/pin`** (**1.5–1.7× rated `I_OH = -4 mA`**) | **MODERATE–HIGH:** Exceeds `4 mA` rated `I_OH` on `74HC08` and `74HC283` feeding `U503` (`74HC173`). **Must buffer.** |
| **Clock** (`CLK`) | 1 | **M1 `X101`** (3.6864 MHz 5 V CMOS osc via `J101` `÷1`) or **M1 `U108`** (`74HC161` `Q0–Q3` via `J101` `÷2..÷16`) — or M7 `CLK_OUT` (330 Ω series on M7-Rebuild) | **Unbuffered** Blue LED + `470 Ω` (~4 mA) + 21 CMOS clock loads across M1–M5 | **MODERATE:** Adds DC load and edge-rate degradation to the global `CLK` tree (especially if driven via M7-Rebuild's 330 Ω series resistor!). **Must buffer.** |

### Unmonitored Bus Signals — Driver Reference (for Optional Expansion in M6 SMD Rebuild)
| Signal | Bus Pin | Polarity | Driver IC(s) on M1–M5 | Notes |
|---|---|---|---|---|
| `TO` | `LH.3` | Active-HIGH | M5 `U506.4` (`74HC08` p3) | UART TX output control |
| `TI` | `LH.5` | Active-HIGH | M5 `U506.1` (`74HC08` p8) | UART TX load control |
| `#HI` | `LH.7` | Active-LOW | M5 `U508.1` (`74HC04` p2) | Inverted `HI` (high-byte select) |
| `#INH` | `RH.31` | Active-LOW | M3 `R301` (`4.7 kΩ` pull-up to `+5V`) | Memory inhibit (external expansion) |
| `RX` | `RH.35` | Idle-HIGH (UART) | M4 `H404.9` (FT232RL Mini TX → Bravo RX) | UART serial receive |
| `TX` | `RH.37` | Idle-HIGH (UART) | M4 `U402` (`74HC165` p9 `Q7`) | UART serial transmit |
| `#RST` | `RH.39` | Active-LOW | M1 `SW101` / `R101` (4.7 kΩ PU) & M7 | Global system reset |
| `+5V` | `LH.2` | Power Rail | Stack `+5V` rail (M7 / M4) | No power indicator LED on stock M6 |

---

## 5. Key Takeaways for the M6 SMD Replacement Design

1. **Buffer 100% of Monitored Signals:** Using high-impedance CMOS inputs (`I_in ≤ 1 µA`) for all 60+ monitored lines completely eliminates `V_OH` droop on `SST39SF010A` (`U504`/`U505`), removes `74HC161`/`74HC173`/`74HC283` over-current, prevents the `BUS0–7` voltage-divider glow, and protects `CLK` edge integrity (especially when driven through M7-Rebuild's 330 Ω `CLK_OUT` series resistor).
2. **Preserve Exact Mechanical Envelope:** Keep `139.70 × 91.44 mm`, M3 NPTH holes at `(3.81, 3.81)`, `(135.89, 3.81)`, `(3.81, 87.63)`, `(135.89, 87.63)` mm, and `LH`/`RH` 2×20 Pin 1 at `(6.35, 21.59)` and `(130.81, 21.59)` mm — and widen the `LH`/`RH` header drills from `0.889 mm` to `1.00 mm` (matching `M7-Rebuild`) to resolve `HARDWARE_DESIGN_REVIEW.md` warning W-8.
3. **Cut Stack Current Budget:** Stock M6 draws up to **~350 mA** peak across a single `LH.1`/`LH.2` power pin pair (`W-4`). Modern high-efficiency SMD LEDs driven at `0.5–1.5 mA` each via buffered drivers will cut total M6 current to **~35–90 mA** peak (all 60+ LEDs on simultaneously) while improving visual uniformity across Red/Green/Yellow/Blue wavelengths.
4. **Candidate Bonus Indicators:** Stock M6 omits `+5V` power, `#RST`, `TX`, `RX`, `TO`, `TI`, `#HI`, and `#INH`. Adding buffered indicators for `+5V` power, `#RST`, `TX`, `RX` (and optionally `TO`/`TI`/`#HI`/`#INH`) is low-cost and fills the remaining observability gaps on the 80-pin bus.
