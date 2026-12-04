# Bravo V1.0 — Hardware Design Review Report

## Verdict & Build Readiness

**Status: Conditionally Ready for Fabrication — Do NOT Order the BOM As-Is**

The **8 Gerber sets** pass standard 2-layer DFM, completeness, and pin-count parity checks and can be fabricated as-is (with specific header-pin fitment caveats noted below). However, **4 critical electrical and procurement defects** will cause wrong parts to arrive, bus/memory driver overloads, or logic-level failures if the current [Bravo_V1.0_BOM.xlsx](Bravo-V1.0/BOM/Bravo_V1.0_BOM.xlsx) is ordered and populated unchanged:

1. **BOM/Part-Number Blockers:** `74HC174D` is an **SOIC-16 (SMD)** part for a DIP-16 socket (`SN74HC174N` required), and `CRYSTAL 3.6864 MHz` is listed as a passive crystal when `X101` requires a **5 V DIP-14 active CMOS oscillator**.
2. **Data Bus Pull-Up Overload:** `RA101` (470 Ω on `BUS0–BUS7`, M1) sinks ~80–85 mA total when driving `0x00`, exceeding `SN74HC245` Absolute Maximum `I_GND` (±70 mA) and overloading `CY62256` / `SST39SF040` by ~4.7× rated `I_OL`.
3. **Unbuffered LED Bus & Control Loading:** M6 loads 53 signals directly through 470 Ω LEDs, including **9 control outputs directly from `SST39SF010A` (`U504`/`U505`)** rated for only `-400 µA` `I_OH`, risking `V_OH` droop below `74HC` `V_IH(min)`.
4. **M4 Drill Clearance & M7 Shield Electrical Conflicts:** M4's FTDI headers (`H403`/`H404`) have `0.762 mm` drills (too small for standard 0.64 mm square pins), M7's `SW701` (4.7 kΩ pull-down on Mega D20 `SDA`) fights the Mega's 10 kΩ I2C pull-up, and `SW703`/`SW101` short `#RST` directly to GND while [Base.ino](Bravo-V1.0/Arduino%20Sketches/Base/Base.ino) drives D21 HIGH.

All critical electrical issues can be resolved **at assembly/procurement time without respinning the PCBs**, except for the `0.762 mm` M4 FTDI drills (workaround: machined round-pin headers) and `U501` floating inputs (workaround: bodge wire `D0–D3` to GND).

---

## Executive Summary of Findings

| ID | Severity | Board / Ref | Issue Summary | Verification Basis |
|---|---|---|---|---|
| **C-1** | **CRITICAL** | M1 `RA101` | 470 Ω pull-ups on `BUS0–BUS7` draw ~10 mA/pin (~80–85 mA total), exceeding `SN74HC245` abs max `I_GND = ±70 mA` and `CY62256`/`SST39SF040` rated `I_OL = 2.1 mA`. Replace with **4.7 kΩ–10 kΩ**. | **Datasheet-verified** (`74HC245.pdf` §6.1 p. 4, `CY62256LL-70PC.pdf` p. 4, `Flash-SST39SF0X0A.pdf` Table 7 p. 12) + **Raw-file verified** |
| **C-2** | **CRITICAL** | M6 `RA1–RA8`, M5 `U504`/`U505` | 53 LEDs load signals directly through 470 Ω, including 9 `SST39SF010A` control outputs (`I_OH = -400 µA` for `V_OH ≥ 2.4 V`) driving `74HC` inputs (`V_IH ≥ 3.15 V` @ 4.5 V). Replace `RA1–RA8` with **2.2 kΩ–4.7 kΩ**. | **Datasheet-verified** (`Flash-SST39SF0X0A.pdf` Table 7 p. 12, `74HC161.pdf` p. 4, `74HC173.pdf`) + **Raw-file verified** |
| **C-3** | **CRITICAL** | BOM Row 10, M5 `U502` | `74HC174D` specifies an **SOIC-16 SMD** package for a `DIP-16_W7.62MM_SOCKET` footprint. Must order **`SN74HC174N`** (or `CD74HC174E`). | **Datasheet-verified** (`74HC174.pdf` p. 1 & Addendum p. 1) + **Raw-file verified** |
| **C-4** | **CRITICAL** | BOM Row 19, M1 `X101` | BOM calls out `CRYSTAL 3.6864 MHz` ("Crystal"), but `X101` is wired as a **4-pin DIP-14 full-can 5 V active CMOS oscillator** (pins 7=GND, 8=OUT, 14=+5V) with no passive oscillator circuit. | **Raw-file verified** ([Bravo-M1-Clock-and-Program Counter.json](Bravo-V1.0/EasyEDA%20Files/Bravo-M1-Clock-and-Program%20Counter/Bravo-M1-Clock-and-Program%20Counter.json), BOM Row 19) |
| **W-1** | **WARNING** | M4 `H403`/`H404` | 18 PTH drills for the FT232RL Mini headers are **`0.762 mm` (30 mil)** — standard 0.64 mm square pins (`0.905 mm` diagonal) will **not fit**. Use machined round-pin female strips (~0.50 mm tails). | **Analyzer-derived** (`analyze_gerbers.py`) + **Raw-file verified** |
| **W-2** | **WARNING** | M7 `SW701`/`R701`, `SW703` | `SW701` uses a 4.7 kΩ pull-down on Mega D20 (`SDA`), which on standard Arduino Mega 2560 R3 boards has an on-board 10 kΩ pull-up → idle voltage **1.60 V > 1.50 V `V_IL(max)`**. Also, [Base.ino](Bravo-V1.0/Arduino%20Sketches/Base/Base.ino) drives D21 (`#RST`) HIGH as `OUTPUT`, so pressing `SW703`/`SW101` shorts D21 directly to GND. | **Raw-file verified** (M7 JSON, `Base.ino` L71/L108) + **Plausibility-assessed** (Arduino Mega R3 10 kΩ I2C pull-up & ATmega2560 `V_IL`) |
| **W-3** | **WARNING** | M5 `U501` | `74HC161` parallel data inputs `D0–D3` (pins 3–6) are left **floating** (`NC`), violating CMOS input termination rules. Tie to GND. | **Datasheet-verified** (`74HC161.pdf`, `74HC00.pdf` §8.4 p. 9) + **Raw-file verified** |
| **W-4** | **WARNING** | M1–M7 `LH`/`RH` Bus | Entire 7-board stack shares **1 pin for `+5V`** and **1 pin for `GND`** (`LH` row 0) despite 13 unused pins on `RH`; `CLK` and `BUS0–7` run on `RH` 125 mm from `LH` GND return. Only **one** bulk cap (`C413 = 47 µF` on M4) exists across the stack; 11 ICs/oscillators lack dedicated 100 nF bypass caps (including Flash Programmer `U3`). | **Raw-file verified** (all 8 JSONs & Gerbers) |
| **W-5** | **WARNING** | M4 `H404`, M7 `U701`, M1 `J101` | **Dual-USB power short risk:** M4 FTDI `+5V` and M7 Mega `5V` tie directly to the global `+5V` bus with no OR-ing diode or power jumper — never connect both USB cables at once. **Clock contention:** remove M1 `J101` whenever M7 drives `CLK`. | **Raw-file verified** (M1, M4, M7 JSONs) |
| **W-6** | **WARNING** | M3 `C311`, M5 `C509`, M4 `C412` | Direct capacitive glitch filters on push-pull outputs without series resistors: 470 pF on `SST39SF010A` (`U504.19` `RI`, `U505.18` `TR`; test `C_L = 30–100 pF`) and 100 pF on `U404.11` (`74HC00`; TI guideline `C_L ≤ 50 pF`). | **Datasheet-verified** (`Flash-SST39SF0X0A.pdf` Table 6 p. 11, `74HC00.pdf` §9.2.1.1 p. 11) + **Raw-file verified** |
| **W-7** | **WARNING** | BOM Completeness & Typos | BOM covers only M1–M7 (`PCB: 7`): **omits `Bravo-Flash Programmer`** (PCB, Nano, 2× `74HC595`, sockets, caps, ZIF) and **Arduino Mega 2560**. Non-existent MPN `SST39SF040A` (correct: `SST39SF040-70-4C-PHE`), `47 mf` typo (`47 µF`), DIP-28 socket width unspecified (needs **600 mil wide**), and standoff count/height (`4× M3×20`) mismatches a 7-board stack. | **Datasheet-verified** (`Flash-SST39SF0X0A.pdf` pp. 23–24, `CY62256LL-70PC.pdf`) + **Raw-file verified** |
| **W-8** | **WARNING** | M1–M7 `LH`/`RH` 2×20 Headers | All 2×20 stacking header drills are **`0.889 mm` (35 mil)** (tight vs `0.905 mm` diagonal of 0.64 mm square pins; requires stamped/flat-pin stackable headers). Flash Programmer `U3` is `0.901 mm` (verify ZIF pin width). | **Analyzer-derived** (`analyze_gerbers.py`) |
| **W-9** | **WARNING** | M1 `SW101`, M7 `SW701`/`SW703` | No power-on reset (POR) circuit and no hardware RC/Schmitt debounce on reset or manual-clock switches (relies on manual reset at power-up and software debounce on `SW701`). | **Raw-file verified** (M1 & M7 JSONs) |
| **I-1** | **INFO** | M5 `501–503`, M6 `601–602`, `Base.ino` | Missing `C` prefix on 5 cap reference designators; `74HC02.pdf` in repo is Nexperia SMD-only (DIP-14 discontinued 2015 — source TI `SN74HC02N`); minor bug in [Base.ino](Bravo-V1.0/Arduino%20Sketches/Base/Base.ino#L41) (`#define B1 A0` instead of `A9`, missing `pinMode(B0, INPUT)`). | **Datasheet-verified** (`74HC02.pdf` Table 11 p. 10) + **Raw-file verified** |

---

## 1. System & Board Inventory

Bravo V1.0 is an 8-bit modular TTL/CMOS homebrew computer (derived from Carsten Herting's Minimal CPU System) designed in **EasyEDA v6.4.25** as 7 vertically stacked 2-layer through-hole PCBs connected via dual 2×20 headers (`LH` + `RH` = 80 pins), plus a standalone Arduino Nano-based Flash Programmer PCB.

| Board | EasyEDA Schematic | Gerber Archive | Dimensions (mm) | Sheets | ICs + Osc | Bypass Caps (100 nF) | Schematic Pins = Gerber PTH |
|---|---|---|---|---:|---:|---:|---|
| **M1 — Clock & PC** | [Bravo-M1-Clock-and-Program Counter.json](Bravo-V1.0/EasyEDA%20Files/Bravo-M1-Clock-and-Program%20Counter/Bravo-M1-Clock-and-Program%20Counter.json) | [Bravo-M1...zip](Bravo-V1.0/PCB%20Gerber%20Files%20V1.0/Gerber_PCB_Bravo-M1-Clock-and-Program%20Counter.zip) | 154.94 × 91.44 | 3 | 8 + `X101` | 6 | 255 = 255 |
| **M2 — ALU & Registers** | [Bravo-M2-ALU-Registers.json](Bravo-V1.0/EasyEDA%20Files/Bravo-M2-ALU-Registers/Bravo-M2-ALU-Registers.json) | [Bravo-M2...zip](Bravo-V1.0/PCB%20Gerber%20Files%20V1.0/Gerber_PCB_Bravo-M2-ALU-Registers.zip) | 139.70 × 91.44 | 4 | 13 | 10 | 312 = 312 |
| **M3 — Memory** | [Bravo-M3-Memory.json](Bravo-V1.0/EasyEDA%20Files/Bravo-M3-Memory/Bravo-M3-Memory.json) | [Bravo-M3...zip](Bravo-V1.0/PCB%20Gerber%20Files%20V1.0/Gerber_PCB_Bravo-M3-Memory.zip) | 139.70 × 91.44 | 2 | 10 | 8 | 282 = 282 |
| **M4 — UART** | [Bravo-M4-UART.json](Bravo-V1.0/EasyEDA%20Files/Bravo-M4-UART/Bravo-M4-UART.json) | [Bravo-M4...zip](Bravo-V1.0/PCB%20Gerber%20Files%20V1.0/Gerber_PCB_Bravo-M4-UART.zip) | 139.70 × 91.44 | 3 | 11 | 10 | 292 = 292 |
| **M5 — Control Logic** | [Bravo-M5-Control Logic.json](Bravo-V1.0/EasyEDA%20Files/Bravo-M5-Control%20Logic/Bravo-M5-Control%20Logic.json) | [Bravo-M5...zip](Bravo-V1.0/PCB%20Gerber%20Files%20V1.0/Gerber_PCB_Bravo-M5-Control%20Logic.zip) | 139.70 × 91.44 | 2 | 8 | 6 | 248 = 248 |
| **M6 — LED Board** | [Bravo-M6-LED Board.json](Bravo-V1.0/EasyEDA%20Files/Bravo-M6-LED%20Board/Bravo-M6-LED%20Board.json) | [Bravo-M6...zip](Bravo-V1.0/PCB%20Gerber%20Files%20V1.0/Gerber_PCB_Bravo-M6-LED%20Board.zip) | 139.70 × 91.44 | 2 | 2 | 2 | 304 = 304 |
| **M7 — Mega Shield** | [Bravo-M7-Arduino Mega Shield.json](Bravo-V1.0/EasyEDA%20Files/Bravo-M7-Arduino%20Mega%20Shield/Bravo-M7-Arduino%20Mega%20Shield.json) | [Bravo-M7...zip](Bravo-V1.0/PCB%20Gerber%20Files%20V1.0/Gerber_PCB_Bravo-M7-Arduino%20Mega%20Shield.zip) | 139.70 × 104.14 | 2 | Mega 2560 | 0 | 182 = 182 |
| **Flash Programmer** | [Bravo-Flash Programmer.json](Bravo-V1.0/EasyEDA%20Files/Bravo-Flash%20Programmer/Bravo-Flash%20Programmer.json) | [Bravo-Flash...zip](Bravo-V1.0/PCB%20Gerber%20Files%20V1.0/Gerber_PCB_Bravo-Flash%20Programmer.zip) | 91.44 × 50.00 | 1 | 3 + Nano | 2 | 98 = 98 |
| **Total** | 8 schematics | 8 Gerber ZIPs | — | 19 | 56 + 2 MCU | 44 | **1,973 = 1,973** |

---

## 2. Detailed Electrical & Circuit Review

### 2.1 Critical: `RA101` 470 Ω Data Bus Pull-Up Array Overload (M1) — *Datasheet-Verified*
- **Circuit:** `RA101` (9-pin bussed 470 Ω network on M1) ties all 8 data bus lines (`BUS0–BUS7`) to `+5V`.
- **Datasheet Violation:** When any bus driver outputs `0x00`, each pin must sink `I_OL ≈ (5.0 V - 0.33 V) / 470 Ω = 9.9 mA` (8 lines = **~79.5 mA** static, plus capacitive switching transients):
  - **`SN74HC245`** (`U105`/`U106`, `U203`/`U206`/`U209`, `U409` — [74HC245.pdf](Bravo-V1.0/Data%20Sheets/74HC245.pdf), §6.1 p. 4 & §6.5 p. 5): rated `V_OL ≤ 0.33 V` at **`I_OL = 6 mA`**, and **Absolute Maximum continuous current through `VCC` or `GND` = ±70 mA**. Driving `0x00` exceeds pin 10 (`GND`) abs max.
  - **`CY62256`** (`U305` — [CY62256LL-70PC.pdf](Bravo-V1.0/Data%20Sheets/CY62256LL-70PC.pdf), DC Electrical Characteristics p. 4): rated `V_OL ≤ 0.4 V` at **`I_OL = 2.1 mA`** (~4.7× over rated sink current; risks elevated `V_OL` eating into `74HC` `V_IL(max) = 1.35 V`).
  - **`SST39SF040`** (`U306` — [Flash-SST39SF0X0A.pdf](Bravo-V1.0/Data%20Sheets/Flash-SST39SF0X0A.pdf), Table 7 p. 12): rated `V_OL ≤ 0.4 V` at **`I_OL = 2.1 mA`**.
- **Fix:** Replace `RA101` with a **`4.7 kΩ` or `10 kΩ`** 9-pin bussed SIP resistor array (`I_OL = 0.47–1.0 mA/pin`, `≤ 8 mA` total).

### 2.2 Critical: M6 Unbuffered 470 Ω LEDs Loading `SST39SF010A` Control Outputs & Registers — *Datasheet-Verified*
- **Circuit:** M6 has 60 LEDs driven through 8× 470 Ω bussed networks (`RA1–RA8`). Only 7 active-low control lines (`#BO, #BI, #AO, #AI, #RO, #EO, #IC`) are buffered via `U601`/`U602` (`74HC04`). The other **53 LEDs** connect directly to active logic nets (`A0–7`, `B0–7`, `ADD0–15`, `BUS0–7`, `FLZ/FLN/FLC`, `CLK`, and **9 active-high microcode outputs directly from `U504`/`U505` `SST39SF010A`: `RI, MI, HI, ES, EC, TR, CEME, CO, CI`**).
- **Datasheet Violations:**
  - **`SST39SF010A`** ([Flash-SST39SF0X0A.pdf](Bravo-V1.0/Data%20Sheets/Flash-SST39SF0X0A.pdf), Table 7 p. 12) specifies **`V_OH ≥ 2.4 V` at `I_OH = -400 µA`** (TTL-grade high-side pull-up). Driving a blue LED (`V_f ≈ 2.8–3.2 V`, *plausibility-assessed*) + 470 Ω attempts ~4 mA (**10× rated `I_OH`**), pulling `V_OH` down toward or below the downstream `74HC` input threshold **`V_IH(min) = 3.15 V` at 4.5 V / `3.5 V` at 5.0 V** ([74HC161.pdf](Bravo-V1.0/Data%20Sheets/74HC161.pdf) p. 4, [74HC08.pdf](Bravo-V1.0/Data%20Sheets/74HC08.pdf) §6.3 p. 4). The CPU may work *without* M6 attached and malfunction *with* M6 attached.
  - **`74HC161`** (`ADD0–15`, 4 outputs per IC — [74HC161.pdf](Bravo-V1.0/Data%20Sheets/74HC161.pdf) p. 4) is rated `I_OH = -4 mA` (`I_CC` abs max ±50 mA); 4 red/yellow LEDs (`V_f ≈ 2.0 V`) through 470 Ω draw ~6.4 mA each (~25.6 mA/IC), degrading `V_OH`.
  - **Tri-state Bus Divider:** With `RA101 = 470 Ω` to `+5V` and M6 LED + `470 Ω` to `GND`, an idle bus forms a voltage divider (~3.5 V), dimly lighting bus LEDs and leaving `BUS0–7` near the CMOS `V_IH` threshold.
- **Fix:** Replace M6's 8× `470 Ω` bussed arrays (`RA1–RA8`) with **`2.2 kΩ`–`4.7 kΩ`** (using modern high-efficiency 5 mm LEDs, which are clearly visible at 0.5–1.0 mA). This reduces per-LED load by 5–10×, preserves `V_OH` margin on `U504`/`U505`, and cuts M6's worst-case power draw from ~350 mA to ~40–70 mA.

### 2.3 Warning: M7 Arduino Mega Shield Electrical Conflicts (`SW701` & `SW703`) — *Raw-File Verified + Plausibility-Assessed*
- **`SW701` (Manual Clock) vs Mega On-Board I2C Pull-Up:** `SW701` connects Arduino Mega **D20 (`SDA`)** to `+5V` when pressed, with `R701 = 4.7 kΩ` pull-down to `GND`. Standard Arduino Mega 2560 R3 boards populate a **10 kΩ hardware pull-up** on D20 (`SDA`) and D21 (`SCL`) (*plausibility-assessed — no Mega schematic in repo*). When `SW701` is unpressed, `V_D20 = 5.0 V × 4.7k / (10k + 4.7k) = 1.60 V`, which **exceeds ATmega2560 `V_IL(max) = 0.3 × V_CC = 1.50 V`**. **Fix:** Substitute **`1 kΩ`** for `R701` (lowers idle voltage to `0.45 V`, well within `V_IL`).
- **`SW703` / `SW101` Direct Short Against Driven D21 (`#RST`):** In [Base.ino](Bravo-V1.0/Arduino%20Sketches/Base/Base.ino#L71) (and derived test sketches), Mega D21 (`_RST`) is configured `pinMode(_RST, OUTPUT); digitalWrite(_RST, HIGH);`. Pressing `SW703` (M7) or `SW101` (M1) shorts `#RST` directly to `GND` with zero series impedance, exceeding the ATmega2560 40 mA pin abs max. **Fix:** Update sketches to drive `#RST` open-drain (`pinMode(_RST, INPUT)` for idle HIGH, relying on `R101`/`R702` 4.7 kΩ pull-ups; `pinMode(_RST, OUTPUT); digitalWrite(_RST, LOW)` only during reset pulses).
- **Clock Contention (`J101` vs Mega D2):** M7 ties Mega D2 (`CLK`, `OUTPUT`) and D3 (`CLK_in`, `INPUT`) to the bus `CLK` net. Always **remove jumper `J101` on M1** before running sketches that drive `CLK` from M7.

### 2.4 Warning: Floating CMOS Inputs on `U501` (M5 Control Logic) — *Datasheet-Verified*
- `U501` (`74HC161`, step counter on M5) leaves parallel load inputs **`D0–D3` (pins 3, 4, 5, 6) unconnected** (marked `NC` in schematic). Even with `/PE` tied HIGH, floating CMOS inputs can float into the linear transition region, causing shoot-through current and oscillation ([74HC00.pdf](Bravo-V1.0/Data%20Sheets/74HC00.pdf) §8.4 p. 9; [74HC164.pdf](Bravo-V1.0/Data%20Sheets/74HC164.pdf) §7.3 note 1).
- **Fix:** Solder a small jumper wire on the bottom of M5 tying `U501` pins 3–6 to pin 8 (`GND`). *(All other unused logic gate and counter inputs across M1–M6 were checked and are properly tied to GND or `+5V`.)*

### 2.5 Warning: Direct Capacitive Glitch Filters on Push-Pull Outputs — *Datasheet-Verified*
- Three capacitors connect directly from active push-pull outputs to `GND` with no series resistor:
  - **`C311` (470 pF, M3)** on `RI` (driven by `U504` `SST39SF010A` pin 19)
  - **`C509` (470 pF, M5)** on `TR` (driven by `U505` `SST39SF010A` pin 18)
  - **`C412` (100 pF, M4)** on `U404` (`74HC00`) pin 11 (`!(TI & CLK)` → `U401./PL`, `U402./PL`, `U403./MR`)
- **Datasheet Context:** `SST39SF010A` AC specs are tested at `C_L = 30–100 pF` ([Flash-SST39SF0X0A.pdf](Bravo-V1.0/Data%20Sheets/Flash-SST39SF0X0A.pdf), Table 6 p. 11), and TI explicitly warns against exceeding `C_L = 50 pF` on `SN74HC00` without a series current-limiting resistor ([74HC00.pdf](Bravo-V1.0/Data%20Sheets/74HC00.pdf), §9.2.1.1 p. 11 & §9.2.2 p. 13). While hobbyist CPU designs sometimes use these empirically to suppress microcode address-transition glitches on `RI`/`TR`, slow edges into non-Schmitt `74HC00`/`74HC08` inputs can induce brief shoot-through or oscillation.
- **Recommendation:** Keep the pads unpopulated initially or test with smaller values (e.g., 47–100 pF) if glitches occur; if 470 pF is needed on `RI`/`TR`, monitor edge quality with a scope (and consider a future rev with a 100 Ω series resistor or synchronous gating).

### 2.6 Warning: No Power-On Reset (POR) or Hardware Switch Debounce — *Raw-File Verified*
- `#RST` has only passive 4.7 kΩ pull-ups (`R101` on M1, `R702` on M7) and direct pushbuttons to GND (`SW101`, `SW703`). On power-up, the PC (`U101–U104`), step counter (`U501`), bank register (`U307`), and UART state start in arbitrary states until the user manually presses Reset.
- `SW101`/`SW703` feed non-Schmitt `74HC161`/`74HC04`/`74HC08` inputs directly (acceptable for manual reset since final state is clean, though bounce triggers multiple resets). `SW701` relies entirely on Arduino software debounce.

---

## 3. Power Distribution, Current Budget & Decoupling Audit

- **Single-Pin Stack Power Bottleneck (*Raw-File Verified*):** Across all 7 stacked boards (M1–M7), **all `+5V` and `GND` current travels through a single pin each** (`LH` row 0: pin 1 = `GND`, pin 2 = `+5V`) — even though `RH` has **13 completely unused pins** (`RH` rows 8–12). Furthermore, `CLK` (up to 3.6864 MHz) and `BUS0–BUS7` live on `RH`, ~125 mm away from `LH`'s sole `GND` pin, creating a wide high-inductance return loop between stacked boards.
- **Dual-USB Back-Powering Hazard (*Raw-File Verified*):** Both M4 (`H404` FTDI pin 6 `+5V`) and M7 (`U701` Mega `5V`) connect straight to the global `+5V` bus with no Schottky OR-ing diode or selection jumper. **Never plug USB into both the FTDI module (M4) and the Arduino Mega (M7) simultaneously**, as this ties two USB 5 V supplies together.
- **M7 Mega Power Pins (*Raw-File Verified*):** M7 connects only 1 of the Mega's 3 `5V` pins (`5V@0`) and 1 of its 5 `GND` pins (`GND@1`), adding avoidable contact resistance when powering the stack from M7.
- **Bulk & Decoupling Capacitance Gaps (*Raw-File Verified*):**
  - Only **one bulk electrolytic capacitor** (`C413 = 47 µF` on M4) serves the entire 7-board computer.
  - Across M1–M7, there are **42× 100 nF** bypass caps for **52 ICs + `X101`** (11 devices share neighbor caps: M1 6/9, M2 10/13, M3 8/10, M4 10/11, M5 6/8, M6 2/2).
  - On **Bravo-Flash Programmer**, only 2× 100 nF (`C1`, `C2`) are placed near `U1`/`U2`, leaving **`U3` (`SST39SF040`) 33–48 mm from the nearest bypass cap** during 30 mA Flash program pulses. *(Easy workaround: solder a 100 nF ceramic cap across `U3` pins 16–32 on the underside of the board.)*
- **Estimated 5 V Current Budget (Worst-Case Peak, *Estimated from Datasheets + Circuit Loads*):**
  - **As-Designed (470 Ω arrays):** M6 60 LEDs (~350 mA peak) + M1 `RA101` (`0x00` bus, ~80 mA) + 52× `74HC` CMOS dynamic + `CY62256` active (~50 mA max) + 3× `SST39SF0x0` active read (~60–90 mA) + `X101` (~15 mA) ≈ **~550–600 mA** (exceeds standard 500 mA USB 2.0 port budget and stresses 6 stacked single-pin header joints!).
  - **With Recommended Resistor Fixes (`RA101 = 4.7 kΩ–10 kΩ`, `RA1–RA8 = 2.2 kΩ–4.7 kΩ`):** M6 LEDs (~40–70 mA) + `RA101` (~4–8 mA) + logic/memory (~120–160 mA) ≈ **~170–240 mA** (safely within a single USB 2.0 port and single-pin header current rating).

---

## 4. Component & Datasheet Verification Matrix

All **16 IC datasheets** in [Bravo-V1.0/Data Sheets/](Bravo-V1.0/Data%20Sheets/) were inspected for pinouts, package codes, and electrical limits:

| IC Family | Qty (M1–M7 / FP) | Datasheet Checked | Pinout Verified | Key Limits / Findings |
|---|---|---|---|---|
| **74HC00** | 6 / 0 | [74HC00.pdf](Bravo-V1.0/Data%20Sheets/74HC00.pdf) | Yes (DIP-14) | `±4 mA` @ 4.5 V, `I_CC/GND` abs max `±50 mA`; `C_L ≤ 50 pF` (§9.2.1.1 p. 11 → flags `C412 = 100 pF`). |
| **74HC02** | 1 / 0 | [74HC02.pdf](Bravo-V1.0/Data%20Sheets/74HC02.pdf) | Yes (NOR `1Y=1, 1A=2, 1B=3`) | **Procurement note:** Repo PDF is Nexperia Rev. 7, which **removed DIP-14 (`74HC02N`)** in 2015 (Table 11 p. 10). Order TI `SN74HC02N` or `CD74HC02E`. |
| **74HC04** | 4 / 0 | [74HC04.pdf](Bravo-V1.0/Data%20Sheets/74HC04.pdf) | Yes (DIP-14) | `±4 mA` @ 4.5 V, `±50 mA` abs max; M6 `U601`/`U602` safely buffer 7 active-low LEDs (even better at 2.2k–4.7k). |
| **74HC08** | 3 / 0 | [74HC08.pdf](Bravo-V1.0/Data%20Sheets/74HC08.pdf) | Yes (DIP-14) | `±4 mA` @ 4.5 V, `±50 mA` abs max; `V_IH(min) = 3.15 V` @ 4.5 V (§6.3 p. 4). |
| **74HC86** | 2 / 0 | [74HC86.pdf](Bravo-V1.0/Data%20Sheets/74HC86.pdf) | Yes (DIP-14) | `±4 mA` @ 4.5 V, `±50 mA` abs max; ALU subtract B-complementer (`U212`/`U213`) verified. |
| **74HC161** | 12 / 0 | [74HC161.pdf](Bravo-V1.0/Data%20Sheets/74HC161.pdf) | Yes (DIP-16) | `±4 mA` @ 4.5 V, `±50 mA` abs max; **`U501` `D0–D3` floating**; M6 470 Ω LEDs overload `ADD0–15` outputs. |
| **74HC164** | 2 / 0 | [74HC164.pdf](Bravo-V1.0/Data%20Sheets/74HC164.pdf) | Yes (DIP-14) | `±4 mA` @ 4.5 V; UART RX shift register (`U407`/`U408`) verified. |
| **74HC165** | 2 / 0 | [74HC165.pdf](Bravo-V1.0/Data%20Sheets/74HC165.pdf) | Yes (DIP-16) | `±4 mA` @ 4.5 V; UART TX shift register (`U401`/`U402`) 8N1 framing verified. |
| **74HC173** | 6 / 0 | [74HC173.pdf](Bravo-V1.0/Data%20Sheets/74HC173.pdf) | Yes (DIP-16) | `±6 mA` @ 4.5 V, `±70 mA` abs max; A/B registers, M3 bank register `U307` (`BUS0–3` → `A15–18`), M5 flags `U503` verified. |
| **74HC174** | 1 / 0 | [74HC174.pdf](Bravo-V1.0/Data%20Sheets/74HC174.pdf) | Yes (DIP-16) | **CRITICAL BOM BUG:** `74HC174D` is **SOIC-16 SMD** (p. 1 & Addendum p. 1). Order **`SN74HC174N`**. |
| **74HC193** | 1 / 0 | [74HC193.pdf](Bravo-V1.0/Data%20Sheets/74HC193.pdf) | Yes (DIP-16) | `±4 mA` @ 4.5 V; UART RX 10-bit countdown (`U406`, preset `1010b`) verified. |
| **74HC245** | 6 / 0 | [74HC245.pdf](Bravo-V1.0/Data%20Sheets/74HC245.pdf) | Yes (DIP-20) | `±6 mA` @ 4.5 V, **`I_CC/GND` abs max `±70 mA`** (§6.1 p. 4) — **violated by `RA101` 470 Ω**. |
| **74HC283** | 2 / 0 | [74HC283.pdf](Bravo-V1.0/Data%20Sheets/74HC283.pdf) | Yes (DIP-16) | `±4 mA` @ 4.5 V; 8-bit ripple-carry ALU adder (`U207`/`U208`) verified. |
| **74HC595** | 0 / 2 | [74HC595.pdf](Bravo-V1.0/Data%20Sheets/74HC595.pdf) | Yes (DIP-16) | `±6 mA` @ 4.5 V; Flash Programmer address shifters (`U1`/`U2`) verified. |
| **CY62256** | 1 / 0 | [CY62256LL-70PC.pdf](Bravo-V1.0/Data%20Sheets/CY62256LL-70PC.pdf) | Yes (PDIP-28, **600 mil**) | **`I_OL = 2.1 mA` @ 0.4 V** (p. 4) — overloaded by `RA101`. Needs **600 mil wide** DIP-28 socket. |
| **SST39SF010A / 040** | 2+1 / 1 | [Flash-SST39SF0X0A.pdf](Bravo-V1.0/Data%20Sheets/Flash-SST39SF0X0A.pdf) | Yes (PDIP-32, **600 mil**) | **`I_OH = -400 µA` (`V_OH ≥ 2.4 V`), `I_OL = 2.1 mA`** (Table 7 p. 12); `C_L = 30–100 pF` (Table 6 p. 11). Correct MPNs: `SST39SF010A-70-4C-PHE` & `SST39SF040-70-4C-PHE` (no trailing `A` on `040`, pp. 23–24). |

**Unverified / Plausibility-Assessed Components (No Datasheet in Repo):**
- `X101` (`3.6864 MHz` DIP-14 active CMOS oscillator): pinout matches standard 5 V full-can 14-pin oscillator (p1=NC/EN, p7=GND, p8=OUT, p14=+5V) — verify ordered oscillator is **5 V CMOS-compatible** and tolerates p1 open (internal pull-up or NC).
- `FT232RL Mini` breakout on M4 `H403`/`H404`: `H404` maps `p3=GND, p5=TX (from Bravo U402.Q7 → FTDI RX), p6=+5V, p9=RX (to Bravo U407.DSA ← FTDI TX)`. **Verify your exact FT232RL Mini module's pinout before inserting**, as breakout clones differ in pin order and `VCCIO` (3.3 V vs 5 V jumper — must be set to **5 V**).
- 5 mm LEDs, tactile switches (`TACTILE-PTH`), resistor networks, Arduino Mega 2560, and Arduino Nano.

---

## 5. Inter-Module Bus, UART & Flash Programmer Verification

- **80-Pin Stacking Bus (`LH` + `RH` 2×20 across M1–M7) — *Raw-File Verified*:** All 80 bus positions (`40 LH` + `40 RH`) were extracted by physical pin coordinates across M1–M7: **0 net mismatches**.
- **Functional Subcircuits Verified — *Raw-File Verified*:**
  - **M1 Clock & PC:** `3.6864 MHz` oscillator `X101` → `U108` (`74HC161`) → jumper `J101` selects `÷1` (3.6864 MHz), `÷2` (1.8432 MHz), `÷4` (921.6 kHz), `÷8` (460.8 kHz), or `÷16` (230.4 kHz).
  - **M2 ALU Flags:** `FLZ` (`U210` `74HC02` + `U211` `74HC08` 8-input NOR), `FLN` (bit 7), `FLC` (carry out) all wired correctly.
  - **M3 Memory:** `ADD15` selects between `U305` (`CY62256` 32 KB RAM) and `U306` (`SST39SF040` 512 KB Flash, banked into 16× 32 KB pages via `U307` `74HC173` mapping `BUS0–3` → `A15–18`).
  - **M4 UART:** `U403` (TX) and `U405` (RX) each divide `CLK` by 16 → exact **230,400 baud** at 3.6864 MHz (`115,200` at `÷2`, `57,600` at `÷4`, `28,800` at `÷8`, `14,400` at `÷16`, 0.00% error). TX (`U401`/`U402`) and RX (`U406`/`U407`/`U408`/`U409`) bit order verified as standard **8N1 LSB-first**.
  - **Flash Programmer:** All 29 signals (`U4` Arduino Nano ↔ `U1`/`U2` `74HC595` ↔ `U3` `SST39SF040`) match [Arduino_SST39SF0x0.ino](Bravo-V1.0/Minimal_flash_programmer/Arduino_SST39SF0x0/Arduino_SST39SF0x0.ino) bit-for-bit.

---

## 6. Gerber, DFM & Mechanical Stack-Up Audit

All 8 Gerber ZIPs in [Bravo-V1.0/PCB Gerber Files V1.0/](Bravo-V1.0/PCB%20Gerber%20Files%20V1.0/) were checked with `analyze_gerbers.py` plus direct coordinate/copper inspection:

| Board | Layers | Gerber / Drill Files | Total Holes (PTH / NPTH) | Via Drill / Pad | Min Signal / Power Trace | Bottom GND Pour | Key Drill / Mechanical Notes |
|---|---:|---|---:|---|---|---|---|
| **M1** | 2 | 7 / 2 | 281 (277 / 4) | 0.306 / 0.61 mm | 0.254 / 0.50 mm | Yes | 2×20 = `0.889 mm`; TR mount hole +0.127 mm X |
| **M2** | 2 | 7 / 2 | 372 (368 / 4) | 0.306 / 0.61 mm | 0.254 / 0.50 mm | Yes | 2×20 = `0.889 mm`; `RH` header +0.13 mm X |
| **M3** | 2 | 7 / 2 | 330 (326 / 4) | 0.306 / 0.61 mm | 0.254 / 0.50 mm | Yes | 2×20 = `0.889 mm`; `U305` = `1.20 mm` |
| **M4** | 2 | 7 / 2 | 309 (305 / 4) | 0.306 / 0.61 mm | 0.254 / 0.50 mm | Yes | **`H403`/`H404` = `0.762 mm` (WARNING)**; BR mount hole ±0.127 mm |
| **M5** | 2 | 7 / 2 | 279 (275 / 4) | 0.306 / 0.61 mm | 0.254 / 0.50 mm | Yes | 2×20 = `0.889 mm` |
| **M6** | 2 | 7 / 2 | 342 (338 / 4) | 0.306 / 0.61 mm | 0.254 / 0.50 mm | Yes | 2×20 & `RA1–RA8` = `0.889 mm`; LEDs = `0.813 mm` |
| **M7** | 2 | 7 / 2 | 230 (226 / 4) | 0.306 / 0.61 mm | 0.254 / 0.50 mm | Yes | 2×20 = `0.889 mm`; Mega pins = `1.016 mm` |
| **Flash Prog** | 2 | 7 / 2 | 119 (115 / 4) | 0.306 / 0.61 mm | 0.254 / 0.50 mm | Yes | `U3` = `0.901 mm` (check ZIF pin width) |

- **DFM Compliance (*Analyzer-Derived + Raw-File Verified*):** All 8 boards are well within standard 2-layer fab rules (0.254 mm / 10 mil trace, 0.306 mm via drill with 0.152 mm annular ring, 100% THT, 3.2 mm M3 mounting holes). All 8 archives include complete GTL, GBL, GTS, GBS, GTO, GBO, GKO, PTH.DRL, and NPTH.DRL files.
- **Header Drill Fitment Warnings (*Analyzer-Derived*):**
  - **M4 `H403`/`H404` (`0.762 mm` / 30 mil):** Too small for standard 0.64 mm square pins (`0.905 mm` diagonal). Use **machined round-pin 1×9 female strips** (~0.50 mm round tails) to socket the FT232RL Mini breakout.
  - **M1–M7 `LH`/`RH` 2×20 (`0.889 mm` / 35 mil):** Tight for thick 0.64 mm square posts; buy **stamped/flat-pin stackable 2×20 headers** (~0.60 × 0.40 mm legs, ~0.72 mm diagonal) and test-fit one before soldering.
- **Minor Coordinate Offsets (*Raw-File Verified*):** M2's `RH` header is shifted `+0.13 mm` in X relative to M1/M3–M7, M1's top-right M3 hole `+0.127 mm` X, and M4's bottom-right M3 hole `+0.127 / -0.127 mm`. All are within 3.2 mm clearance / header play and will mate without rework.
- **Mechanical Standoff Mismatch (*Raw-File Verified*):** BOM Rows 41–42 list only `4× M3×20 mm F-F` and `4× M3 6+6 mm M-F` standoffs. A 7-board stack has **6 inter-board gaps × 4 corners = 24 spacers**, and typical long-pin stackable 2×20 headers have an ~11–12 mm body height (20 mm standoffs will prevent the boards from mating unless used solely as bottom legs under M7/Mega). Measure your actual stackable header body height before ordering M3 standoffs.

---

## 7. BOM Reconciliation & Pre-Order Corrections

Cross-referencing [Bravo_V1.0_BOM.xlsx](Bravo-V1.0/BOM/Bravo_V1.0_BOM.xlsx) against all 8 schematics yields the following **required pre-order corrections**:

| BOM Row | Current Entry | Qty (BOM / Sch) | Required Correction Before Ordering |
|---:|---|---:|---|
| 3 | `74HC02` | 1 / 1 | Order PDIP-14 (`SN74HC02N` / `CD74HC02E`); Nexperia discontinued DIP-14. |
| 10 | **`74HC174D`** | 1 / 1 | **CRITICAL:** Change to **`SN74HC174N`** (PDIP-16) — `D` suffix is SOIC-16 SMD. |
| 18 | `Electrolytic Capacitor 47 mf` | 1 / 1 | Fix unit typo to **`47 µF`** (≥16 V, 5 mm dia, 2.5 mm lead pitch). Consider adding 47–100 µF caps on M1/M6 power pins. |
| 19 | **`CRYSTAL 3.6864 MHz`** | 1 / 1 | **CRITICAL:** Order a **3.6864 MHz 5 V DIP-14 full-can active CMOS oscillator** (NOT a 2-pin quartz crystal). |
| 24 | `DIP 28 IC Socket` | 1 / 1 | Specify **600 mil (15.24 mm) wide** DIP-28 socket for `CY62256` (not 300 mil skinny). |
| 34 | `Resistor 4.7K Ohm` | 4 / 4 | Use **3× 4.7 kΩ** (`R101`, `R301`, `R702`) + **1× 1 kΩ** for M7 `R701` (to overcome Mega D20's 10 kΩ I2C pull-up). |
| 35 | **`Resistor Array 470 Ohm` (9-pin bussed)** | 9 / 9 | **CRITICAL:** Split into **1× `4.7 kΩ`–`10 kΩ`** (`RA101` on M1) + **8× `2.2 kΩ`–`4.7 kΩ`** (`RA1–RA8` on M6, with high-efficiency LEDs). |
| 37 | `SST39SF040A` | 1 / 1 | Fix non-existent MPN to **`SST39SF040-70-4C-PHE`** (PDIP-32, 600 mil). (Microcode ROMs: `2× SST39SF010A-70-4C-PHE`.) |
| 41–42 | M3 Nylon Standoffs | 4 + 4 | Recalculate standoff length (to match ~11–12 mm stackable header height) and quantity (24 inter-board spacers + screws/nuts for 7 boards). |
| *(Missing)* | **Arduino Mega 2560** | 0 / 1 | Add 1× Arduino Mega 2560 (for M7) + verify 1×9 machined round-pin female headers for M4 `H403`/`H404`. |
| *(Missing)* | **Bravo-Flash Programmer BOM** | 0 / 1 board | BOM omits the entire programmer board: **1× PCB**, **1× Arduino Nano**, **2× `SN74HC595N`**, **2× DIP-16 sockets**, **3× 100 nF ceramic caps** (2 on PCB + 1 underside bypass for `U3`), **1× 32-pin 600 mil ZIF or DIP-32 socket** (verify pin fit in `0.901 mm` holes), and **2× 1×15 female headers** for Nano. |

*(Note: All other IC counts, DIP-14/16/20/32 socket counts [19/24/6/3], 100 nF cap count [42 for M1–M7], 2×20 header counts [2 standard + 12 long-pin stackable], 1×40 male header strips [5 = 200 pins vs 114 needed], tactile switches [4], and LED pack counts [70 ordered vs 60 populated] reconcile cleanly with M1–M7 schematics.)*

---

## 8. False Positives & Reviewer Overrides

1. **`GR-001` ("Missing `F.Paste`") on all 8 boards (`analyze_gerbers.py`):** **Confirmed false positive** — all 8 PCBs are 100% through-hole (`smd_ratio = 0.0`), so no solder paste stencil layer is required.
2. **Collinear wire overlap in [Bravo-Flash Programmer.json](Bravo-V1.0/EasyEDA%20Files/Bravo-Flash%20Programmer/Bravo-Flash%20Programmer.json) & [Schematic_Minimal Flash Programmer_2021_12_21.pdf](Bravo-V1.0/Schematic-PDFs/Schematic_Minimal%20Flash%20Programmer_2021_12_21.pdf):** Wire `U1.QE → U3.A11` (`gge167`) overlaps collinearly with `U2.RCLK → U1.RCLK` (`gge208`) at `y = -620` with no junction dot. **Verified NOT shorted in PCB copper** by tracing `GTL`/`GBL`/`PTH.DRL` directly in [Gerber_PCB_Bravo-Flash Programmer.zip](Bravo-V1.0/PCB%20Gerber%20Files%20V1.0/Gerber_PCB_Bravo-Flash%20Programmer.zip) (`RCLK` is an isolated 3-pad net separate from `A11`).
3. **`#INH` bus signal (`RH` row 15) connected only on M3:** **Not an error** — intentionally pulled up to `+5V` via `R301` (4.7 kΩ) so memory stays enabled unless an external expansion board pulls `#INH` low.
4. **Mega D2 and D3 tied together to `CLK` on M7:** **Intentional** — [Base.ino](Bravo-V1.0/Arduino%20Sketches/Base/Base.ino#L4-L5) defines `CLK = 2` (`OUTPUT`) and `CLK_in = 3` (`INPUT`/interrupt); safe as long as M1 `J101` is removed when M7 drives `CLK`.

---

## 9. Not Performed / Review Limits

- **KiCad Schematic/PCB/EMC/Thermal Analyzers:** This repository uses **EasyEDA v6.4.25** schematic JSONs (`pcbs: 0`) and exported Gerber/Excellon archives (no `.kicad_sch`/`.kicad_pcb` or EasyEDA PCB layout source files). Consequently, KiCad-specific analyzers (`analyze_schematic.py`, `analyze_pcb.py`, `cross_analysis.py`, `analyze_emc.py`, `analyze_thermal.py`) were not run; full schematic netlist, pinout, bus, and Gerber copper checks were performed via custom EasyEDA JSON parsing, `analyze_gerbers.py`, and direct Gerber copper tracing.
- **SPICE Simulation:** Not performed (`ngspice`, `ltspice`, and `xyce` are not installed in this environment).
- **Live Lifecycle / Stock Audit:** Not performed (offline review; datasheet status checked against the repo's 2021-era PDFs).
- **Thermal Analysis:** Assessed manually from DIP package dissipation limits (~500 mW max per IC) and power budget — no thermal concerns once `RA101` and `RA1–RA8` are increased to prevent bus/LED over-current.
- **Previous Design Review:** None found in the repository for diff/regression tracking.

---

## 10. Positive Design Highlights

- **Exact 80-pin stacking bus alignment** across all 7 modules (0 signal mismatches across 560 header pins).
- **100% pin-count parity** between EasyEDA schematics and Gerber PTH drills across all 8 boards (1,973 / 1,973 pins).
- **Clean 2-layer THT DFM** with solid bottom-layer ground pours on all 8 boards, generous trace widths (0.254 mm signal / 0.50 mm power), and complete Gerber/drill sets.
- **Bit-exact UART and Flash Programmer logic:** 3.6864 MHz clock gives 0% baud-rate error from 14,400 to 230,400 baud, all 16 `74HC00/02/04/08/86` gate pinouts and unused gate inputs are wired cleanly, and the Flash Programmer matches its Arduino firmware 1:1.
