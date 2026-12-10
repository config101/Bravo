# Bravo M6 SMD LED Board — JLCPCB Basic/Preferred Parts Survey

Live, primary-source survey of JLCPCB SMT Parts Library (`Basic`, `Preferred`, and high-stock `Extended`) components for a 60–70 LED single-sided `F.Cu` replacement of the Bravo M6 LED display board (Wayfinder Map #9, Ticket #11).

**Data snapshot & primary sources:**
- **JLCPCB SMT Parts Library API** (`POST https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList`) — authoritative live `Basic` (`componentLibraryType == "base"`), `Preferred` (`preferredComponentFlag == true`), `Extended` (`expand`) status, JLCPCB assembly stock, and 1-piece USD pricing.
- **LCSC Product Detail API** (`GET https://wmsc.lcsc.com/ftps/wm/product/detail?productCode=Cxxxxx`) — manufacturer, structured optical/electrical parameters, and direct datasheet PDF links.
- **Manufacturer datasheets** — Texas Instruments (`SN74AHCT541`, `SN74HCT541`, `SN74HC541`, `ULN2003A`), Nexperia (`74AHCT541`, `74HCT244`, `74HC14`), Microchip (`SST39SF010A`).

> [!IMPORTANT]
> **Key findings that shape the M6 BOM:**
> 1. **Zero `74HCT*` or `74AHCT*` ICs are Basic or Preferred on JLCPCB.** Paying **one \$3.00 extended feeder fee** for 8–9× **`SN74AHCT541PWR` (`C50989`)** (or `74AHCT541PW,118` `C84548`) gives flow-through octal routing, TTL-compatible `V_IH(min) = 2.0 V` (safe for `SST39SF010A` ROM outputs), `±1 µA` input leakage, and dual active-low `/OE1`/`/OE2` pins for global LED blanking or PWM dimming.
> 2. **Only 6 SMD LEDs are Basic on JLCPCB (plus 1 Preferred), and `0805` is the only package with 4 Basic colors** (Red `C84256`, Emerald Green `C2297`, Yellow `C2296`, White `C34499`). There are **zero Basic/Preferred `1206` LEDs**, **zero Basic/Preferred Blue LEDs** in any package, and **zero Basic/Preferred `0603` Green LEDs** (legacy `C72043`/`C72041`/`C72038` are no longer in stock).
> 3. **Only 3 resistor arrays (`0603×4`) are Basic (`1 kΩ`, `4.7 kΩ`, `10 kΩ`)** — `2.2 kΩ` and `3.3 kΩ` arrays are Extended. In contrast, discrete `0603` and `0402` resistors are Basic across the full E24 series at \$0.001–\$0.002 each, with the **exact same SMT solder-joint count** (8 joints per 4 LEDs) as a 4-channel array.
> 4. **Zero SMD slide switches or 2.54 mm pin headers are Basic/Preferred.** A single Extended SMD slide switch (`C431540`, `MSK12C02`) costs \$3.00 feeder + \$0.05; alternatively, a **DNP 2-pin 2.54 mm THT header footprint** (hand-soldered or left open with a pull-down resistor on `/OE`) adds **\$0.00** to JLCPCB Economic PCBA.

---

## 1. CMOS/TTL-Compatible SMD Buffers, Inverters & Drivers

### 1.1 Electrical Requirement: `SST39SF010A` Microcode ROM Interface

Per the Microchip `SST39SF010A` datasheet, DC output high voltage is guaranteed at:

- **`V_OH(min) = 2.4 V`** at `I_OH = -400 µA`, `V_DD = V_DD(min) = 4.5 V`.

At `V_CC = 5.0 V`:
- Standard **`74HC`** CMOS inputs require **`V_IH(min) = 3.5 V`** (`0.7 × V_CC`; `3.15 V` at `4.5 V`, `3.85 V` at `5.5 V`). While a lightly loaded CMOS ROM output normally swings near `V_DD`, any bus line simultaneously driving TTL/74LS loads or experiencing switching droop can sit between `2.4 V` and `3.5 V`, violating `74HC` `V_IH(min)` and causing shoot-through current (`ΔI_CC`) or false logic reads.
- **`74HCT` and `74AHCT`** inputs have TTL-compatible thresholds: **`V_IH(min) = 2.0 V`** and **`V_IL(max) = 0.8 V`** across the full `V_CC = 4.5–5.5 V` range, giving ≥ 0.4 V noise margin against worst-case `2.4 V` ROM/TTL outputs while drawing only `±1 µA` input leakage (400× below `SST39SF010A`'s `-400 µA` budget).

### 1.2 JLCPCB Basic & Preferred Inventory Audit (`74HC` / `74HCT` / `74AHCT`)

Exhaustive query of the JLCPCB `Basic` and `Preferred` libraries for `74HC`, `74HCT`, `74AHCT`, and `Buffers`:

| Status | LCSC # | MPN (Brand) | Package | Function | `V_IH(min)` @ 5V | Stock | Unit Price | Fit for M6? |
| :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | :--- |
| **Basic** | `C5605` | `74HC14D,653` (Nexperia) | SO-14 | Hex Schmitt inverter | ~3.5 V (`V_T+` max 3.15–3.85 V) | 272,880 | \$0.0745 | **No** — 6 ch, inverting, no `/OE`, CMOS `V_IH` |
| **Basic** | `C5947` | `74HC595D,118` (Nexperia) | SO-16 | 8-bit serial shift reg | 3.5 V | 237,488 | \$0.0951 | **No** — serial-in, not parallel bus buffer |
| **Preferred** | `C5590` | `74HC04D,653` (Nexperia) | SO-14 | Hex inverter | 3.5 V | 124,702 | \$0.0970 | **No** — 6 ch, inverting, no `/OE`, CMOS `V_IH` |
| **Preferred** | `C5625` | `74HC245D,653` (Nexperia) | SO-20 | Octal bus transceiver | 3.5 V | 38,564 | \$0.1801 | **Marginal** — flow-through + `/OE`, but CMOS `V_IH = 3.5 V` |
| **Basic** | `C7512` | `ULN2003ADR` (TI) | SOIC-16 | 7-ch Darlington array | ~2.4–3.0 V | 371,601 | \$0.1438 | **No** — draws `0.93–1.35 mA` input current (overloads ROM!) |

**Result:** **Zero `74HCT*` or `74AHCT*` parts are Basic or Preferred.**

### 1.3 Live JLCPCB Extended Buffer & Inverter Candidates

Because every `74HCT`/`74AHCT` IC is Extended, using **one uniform octal flow-through buffer** across all 8–9 buffer positions incurs **only one \$3.00 extended fee total** for the entire board.

| Family | LCSC # | MPN (Brand) | Package | Status | Stock | Price (1+) | Flow-Through? | `V_IH(min)` (4.5–5.5V) | `I_I` (max) | Rated `I_OH`/`I_OL` | Abs Max `I_O` | Abs Max `I_CC`/`I_GND` | `/OE` Pins |
| :--- | :--- | :--- | :--- | :--- | ---: | ---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **74AHCT541** | **`C50989`** | **`SN74AHCT541PWR`** (TI) | TSSOP-20 | Ext | **101,216** | \$0.3326 | **Yes** (A1–A8 left, Y1–Y8 right) | **2.0 V** | ±1 µA | **±8 mA** | ±25 mA | **±75 mA** | `/OE1`, `/OE2` (ANDed, both LOW = enabled) |
| **74AHCT541** | **`C84548`** | **`74AHCT541PW,118`** (Nexperia) | TSSOP-20 | Ext | 8,222 | **\$0.2084** | **Yes** | **2.0 V** | ±1 µA | **±8 mA** | ±25 mA | **±75 mA** | `/OE1`, `/OE2` (both LOW = enabled) |
| **74AHCT541** | `C2682058` | `SN74AHCT541DWR` (TI) | SOIC-20-300mil | Ext | 2,808 | \$0.7229 | **Yes** | **2.0 V** | ±1 µA | ±8 mA | ±25 mA | ±75 mA | `/OE1`, `/OE2` |
| **74HCT541** | **`C436096`** | **`SN74HCT541PWR`** (TI) | TSSOP-20 | Ext | **23,291** | \$0.3288 | **Yes** | **2.0 V** | ±1 µA | ±6 mA | ±35 mA | **±70 mA** | `/OE1`, `/OE2` |
| **74HCT541** | `C131314` | `74HCT541PW,118` (Nexperia) | TSSOP-20 | Ext | 1,645 | \$0.4334 | **Yes** | **2.0 V** | ±1 µA | ±6 mA | ±35 mA | ±70 mA | `/OE1`, `/OE2` |
| **74HCT541** | `C352960` | `SN74HCT541DWR` (TI) | SOIC-20 | Ext | 1,428 | \$0.8144 | **Yes** | **2.0 V** | ±1 µA | ±6 mA | ±35 mA | ±70 mA | `/OE1`, `/OE2` |
| **74HC541** | `C6758` | `SN74HC541PWR` (TI) | TSSOP-20 | Ext | 12,420 | \$0.6444 | **Yes** | **3.5 V** (at 5V) | ±1 µA | ±6 mA (7.8 mA @ 6V) | ±35 mA | ±70 mA | `/OE1`, `/OE2` |
| **74HC541** | `C5657` | `74HC541PW,118` (Nexperia) | TSSOP-20 | Ext | 3,369 | \$0.3659 | **Yes** | **3.5 V** (at 5V) | ±1 µA | ±6 mA (7.8 mA @ 6V) | ±35 mA | ±70 mA | `/OE1`, `/OE2` |
| **74HCT540** | `C5212276` | `SN74HCT540DWR` (TI) | SOIC-20 | Ext | 3,855 | \$0.7458 | **Yes** (inverting) | **2.0 V** | ±1 µA | ±6 mA | ±35 mA | ±70 mA | `/OE1`, `/OE2` |
| **74HC540** | `C52145552` | `CJ74HC540BGN` (CJiang) | TSSOP-20 | Ext | 1,841 | \$0.2813 | **Yes** (inverting) | **3.5 V** | ±1 µA | ±6 mA | ±35 mA | ±70 mA | `/OE1`, `/OE2` |
| **74HCT244** | `C131088` | `74HCT244PW,118` (Nexperia) | TSSOP-20 | Ext | 49,914 | \$0.2324 | **No** (interleaved 4+4) | **2.0 V** | ±1 µA | ±6 mA | ±35 mA | ±70 mA | `1/OE`, `2/OE` (split 4+4) |
| **74HCT244** | `C5978` | `74HCT244D,653` (Nexperia) | SO-20 | Ext | 20,344 | \$0.3580 | **No** (interleaved) | **2.0 V** | ±1 µA | ±6 mA | ±35 mA | ±70 mA | `1/OE`, `2/OE` |
| **74HCT244** | `C6778` | `SN74HCT244PWR` (TI) | TSSOP-20 | Ext | 13,512 | \$0.3230 | **No** (interleaved) | **2.0 V** | ±1 µA | ±6 mA | ±35 mA | ±70 mA | `1/OE`, `2/OE` |
| **74HC244** | `C5623` | `74HC244PW,118` (Nexperia) | TSSOP-20 | Ext | 47,909 | \$0.2225 | **No** (interleaved) | **3.5 V** | ±1 µA | ±6 mA | ±35 mA | ±70 mA | `1/OE`, `2/OE` |
| **74HCT04** | `C672096` | `74HCT04D,653` (Nexperia) | SO-14 | Ext | 4,964 | \$0.3413 | No (6 ch inv.) | **2.0 V** | ±1 µA | ±4 mA | ±25 mA | ±50 mA | None |
| **74HCT14** | `C5967` | `74HCT14D,653` (Nexperia) | SO-14 | Ext | 17,986 | \$0.2797 | No (6 ch Schmitt inv.) | **2.0 V** | ±1 µA | ±4 mA | ±25 mA | ±50 mA | None |
| **74LVC541A** | `C113281` | `SN74LVC541APWR` (TI) | TSSOP-20 | Ext | 3,655 | \$0.5544 | **Yes** | **N/A — `V_CC` max 3.6 V!** | ±5 µA | ±24 mA | ±50 mA | ±100 mA | `/OE1`, `/OE2` |

> [!NOTE]
> **`74LVC541A` voltage caveat:** Standard TI/Nexperia `74LVC541A` (`C113281`, `C6093`, `C2652110`) is strictly a **1.65–3.6 V** device (5 V tolerant on inputs, *not* 5 V `V_CC`). Do **not** use `74LVC541A` on a 5 V rail. (One third-party clone, MDD `74LVC541APW` `C53552927`, claims `1.65–5.5 V`, but TI/Nexperia `74AHCT541` is far better documented and stocked.)

#### Why `SN74AHCT541PWR` (`C50989`) / `74AHCT541PW,118` (`C84548`) wins:
1. **Flow-through pinout:** Inputs `A1–A8` on pins 2–9 (left side), outputs `Y1–Y8` on pins 18–11 (right side) — routes straight from backplane/header to resistor+LED columns with **zero signal crossovers** on a 2-layer board. (`74HCT244` interleaves inputs and outputs across both sides, forcing vias on every second bit.)
2. **Active-high non-inverting (or active-low sinking):** For active-high LEDs, source from `Y1–Y8` through `R` to LED anode → `GND`. For active-low control signals (e.g., `/WE`, `/OE`, `/CE`, `/LOAD`), simply connect LED anode to `+5V` through `R` and cathode to `Y` — the push-pull output sinks current when `A` is LOW, **eliminating any need for separate `74HCT540` / `74HCT04` inverter BOM lines!**
3. **Global LED enable / PWM dimming on `/OE1` & `/OE2`:** Both `/OE1` (pin 1) and `/OE2` (pin 19) are active-low (`Y = Z` when either is HIGH). Tie `/OE2` to `GND` and bus all `/OE1` pins together to a `10 kΩ` pull-down to `GND` (default ON) + optional switch/header to `+5V` (global blanking) or MCU PWM pin (stepless brightness control, zero flicker at ≥ 1 kHz).
4. **Massive electrical headroom:** At `1.5 mA/LED` × 8 channels = **`12 mA` per IC** — only **16%** of the `±75 mA` `I_CC`/`I_GND` abs max, and well within the `±8 mA` per-pin recommended rating.

### 1.4 Constant-Current LED Drivers & Transistor Arrays vs. CMOS Buffers

| Option | JLCPCB Status | Verdict | Engineering Pros / Cons |
| :--- | :--- | :--- | :--- |
| **`ULN2003ADR`** (`C7512`, TI, SOIC-16) | **Basic** (371k stock, \$0.1438) | **Do NOT use** | **Fatal flaw:** Internal `2.7 kΩ` base resistor draws **`0.93–1.35 mA` per active input** at `3.85 V` (`~1.3 mA` at `5 V`), exceeding `SST39SF010A`'s `-400 µA` `I_OH` limit by >3× and pulling microcode bus lines down! Also only 7 channels, inverting open-collector only, no `/OE` blanking, and `V_CE(sat) ≈ 0.9 V` wastes voltage headroom. |
| **`ULN2803A`** (`C845537`, UMW, SOP-18) | Extended (259k stock, \$0.1927) | **Do NOT use** | Same `0.93–1.35 mA` input base-current overload + Extended fee + wide 300-mil SOP-18 footprint. |
| **Constant-current LED drivers** (`TLC5916IPWR` `C193571`, `MBI5026`, `STP08`) | **Zero Basic/Preferred** (`C193571` is Ext, 1,540 stock, \$1.24) | **Do NOT use** | Serial-shift SPI input (cannot read 60–70 parallel hardware bus signals directly without an MCU/shift-in stage), 4–6× higher IC cost (\$1.24 vs \$0.21–\$0.33), and constant-current regulation is unnecessary on a regulated 5 V rail at 0.5–1.5 mA. |

---

## 2. High-Efficiency SMD LEDs (`0603`, `0805`, `1206`)

### 2.1 Complete JLCPCB Basic & Preferred SMD LED Catalog

Live query of JLCPCB's entire `LED Indication - Discrete` Basic and Preferred catalog confirms **only 6 Basic and 1 Preferred discrete SMD LEDs exist** (all `1206` LEDs, all Blue LEDs, and all `0603` Green LEDs are Extended):

| Pkg | Color | Status | LCSC # | MPN (Brand) | Stock | Price (1+) | `V_f` (datasheet) | `I_v` @ Test `I_F` | Efficacy (~mcd/mA) | Wavelength / CCT | View Angle |
| :--- | :--- | :--- | :--- | :--- | ---: | ---: | :--- | :--- | ---: | :--- | :--- |
| **0805** | **Red** | **Basic** | **`C84256`** | `NCD0805R1` (NationStar) | 2,456,556 | \$0.0133 | 1.6–2.6 V (~1.9 V @ 1 mA) | 195 mcd @ 25 mA | ~7.8 | 615–630 nm (630 pk) | 130° |
| **0805** | **Emerald Green** | **Basic** | **`C2297`** | `KT-0805G` (KENTO) | 3,603,700 | \$0.0164 | 2.6–3.1 V (~2.65 V @ 0.5 mA) | **430 mcd @ 5 mA** | **~86** | 513–528 nm (525 pk) | 120° |
| **0805** | **Yellow** | **Basic** | **`C2296`** | `KT-0805Y` (KENTO) | 890,480 | \$0.0149 | 1.8–2.4 V (~1.95 V @ 1 mA) | 175 mcd @ 20 mA | ~8.8 | 584–594 nm (596 pk) | 120° |
| **0805** | **White** | **Basic** | **`C34499`** | `KT-0805W` (KENTO) | 168,562 | \$0.0142 | 2.6–3.2 V (~2.8 V @ 1 mA) | 350 mcd @ 25 mA | ~14 | Cool white (13k–100k K) | 120° |
| **0805** | Blue | Ext | `C965817` | `XL-2012UBC` (XINGLIGHT) | 464,312 | \$0.0078 | 3.2 V (~2.8 V @ 1 mA) | 260 mcd @ 20 mA | ~13 | 460–475 nm (470 pk) | 120° |
| **0805** | Blue | Ext | `C2293` | `KT-0805B` (KENTO) | 23,538 | \$0.0126 | 3.1 V (~2.75 V @ 0.7 mA) | 100 mcd @ 5 mA | ~20 | 460–475 nm (469 pk) | 120° |
| **0603** | **Red** | **Basic** | **`C2286`** | `KT-0603R` (KENTO) | 9,821,736 | \$0.0077 | 1.8–2.4 V (~1.9 V @ 1 mA) | 300 mcd @ 20 mA | ~15 | 615–630 nm (645 pk) | 120° |
| **0603** | **White** | **Basic** | **`C2290`** | `KT-0603W` (KENTO) | 3,006,580 | \$0.0123 | 2.6–3.1 V (~2.7 V @ 0.5 mA) | **360 mcd @ 5 mA** | **~72** | Cool white (40k–100k K) | 120° |
| **0603** | **Yellow** | **Preferred** | **`C89811`** | `NCD0603Y2` (NationStar) | 84,326 | \$0.0197 | 1.6–2.6 V (~1.95 V @ 1 mA) | 220 mcd @ 25 mA | ~8.8 | 586–595 nm (595 pk) | 130° |
| **0603** | Emerald Green | Ext | `C965804` | `XL-1608UGC-04` (XINGLIGHT) | 2,659,122 | \$0.0050 | 3.3 V (~2.7 V @ 0.5 mA) | 810 mcd @ 20 mA | ~40.5 | 515–535 nm (525 pk) | 120° |
| **0603** | Emerald Green | Ext | `C12624` | `KT-0603G` (KENTO) | 459,445 | \$0.0119 | 3.1 V (~2.65 V @ 0.5 mA) | **430 mcd @ 5 mA** | **~86** | 513–528 nm (525 pk) | 120° |
| **0603** | Blue | Ext | `C965807` | `XL-1608UBC-04` (XINGLIGHT) | 1,039,463 | \$0.0042 | 3.3 V (~2.8 V @ 1 mA) | 300 mcd @ 20 mA | ~15 | 455–475 nm (470 pk) | 120° |
| **0603** | Amber | Ext | `C165983` | `BL-HJC36G-AV-TRB` (BrtLed) | 26,541 | \$0.0233 | 2.0 V (~1.9 V @ 1 mA) | 100 mcd @ 20 mA | ~5.0 | 605 nm (610 pk) | 120° |
| **1206** | *All colors* | **Ext only** | e.g. `C965822` (R), `C965825` (G), `C965827` (B), `C965828` (W) | `XL-3216*` (XINGLIGHT) | 117k–364k | \$0.010–\$0.012 | 2.4 V (R) / 3.4 V (G/B/W) | 225–1300 mcd @ 20 mA | 11–65 | Standard | 120° |

> [!TIP]
> **Why `0805` is strongly recommended over `0603` and `1206` for Bravo M6:**
> - **Zero extended fees for 4 distinct colors** (Red, Emerald Green, Yellow, White — e.g., Address/PC, Data/Bus, Control/Microcode, Status/Clock), vs. 1–2 extended fees (\$3–\$6) in `0603` if Green/Blue are needed, or 4 extended fees (\$12) in `1206`.
> - **`0805` (2.0 × 1.25 mm)** has 1.95× larger emitting area than `0603` (1.6 × 0.8 mm), making 60–70 panel indicators much easier to read at desk distance without light pipes, while still fitting comfortably on a 2.54 mm (100 mil) or 3.0 mm LED pitch!

### 2.2 Per-Color Current-Limiting Resistors for Balanced Brightness (`0.5–1.5 mA`)

Assuming `V_CC = 5.0 V`, buffer output drop `~0.08 V` at `1 mA` (`V_drive ≈ 4.92 V`), targeting a comfortable, glare-free desk-panel intensity of **~12–20 mcd** across all colors (remembering human eye photopic sensitivity peaks at `555 nm`, making `525 nm` Emerald Green look subjectively brighter per mcd than `630 nm` Red or `470 nm` Blue):

| Color & Recommended `0805` Part | `V_f` @ ~0.5–1.5 mA | Recommended Basic Resistor | Calculated `I_f` | Est. Intensity (`I_v`) | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Red** (`C84256` `NCD0805R1`, Basic) | ~1.90 V | **`2.2 kΩ`** (`C4190` 0603 Basic) | **1.37 mA** | ~11–14 mcd | Crisp red; use `3.3 kΩ` (`0.92 mA`, ~8 mcd) for dimmer night use |
| **Yellow** (`C2296` `KT-0805Y`, Basic) | ~1.95 V | **`2.2 kΩ`** (`C4190` 0603 Basic) | **1.35 mA** | ~12–15 mcd | Matches Red well; shares the same `2.2 kΩ` BOM line! |
| **Emerald Green** (`C2297` `KT-0805G`, Basic) | ~2.65 V | **`10 kΩ`** (`C25804` 0603 or `C29718` `0603×4` Basic) | **0.23 mA** | **~19 mcd** | **Critical:** `KT-0805G` is 86 mcd/mA! At `4.7 kΩ` (`0.48 mA`) it is ~41 mcd (very bright); `10 kΩ` balances it with Red/Yellow |
| **White** (`C34499` `KT-0805W`, Basic) | ~2.75 V | **`2.2 kΩ`** (`C4190` 0603 Basic) or **`3.3 kΩ`** (`C22978`) | **0.99 mA** / **0.66 mA** | ~14 mcd / ~10 mcd | `2.2 kΩ` shares BOM line with Red/Yellow |
| **Blue** (`C965817` `XL-2012UBC`, Ext) | ~2.80 V | **`2.2 kΩ`** (`C4190`) or **`3.3 kΩ`** (`C22978`) | **0.96 mA** / **0.64 mA** | ~13 mcd / ~9 mcd | Optional 5th color (+\$3.00 ext fee) |

*(If using `0603` Basic Red `C2286` `KT-0603R` at 15 mcd/mA, use `3.3 kΩ` → `0.92 mA` / ~14 mcd, or `4.7 kΩ` Basic array `C1980` → `0.64 mA` / ~10 mcd; for `0603` Basic White `C2290` `KT-0603W` at 72 mcd/mA, use `10 kΩ` → `0.22 mA` / ~16 mcd.)*

**Total board LED current budget (70 LEDs, worst-case all ON):**
- ~50 Red/Yellow/White LEDs @ `1.35 mA` + ~20 Emerald Green LEDs @ `0.23–0.48 mA` = **`~72–77 mA` total** (vs. 500–700 mA on an unbuffered/high-current 10 mA THT LED board — a **~9× power reduction**!).

---

## 3. Current-Limiting Resistors: 4-Channel Arrays vs. Discrete `0603` / `0402`

### 3.1 Live JLCPCB Basic & Preferred Resistor Array Availability

Only **3 `0603×4` arrays are Basic** and **2 arrays are Preferred** across the entire JLCPCB catalog (all UNI-ROYAL `4D03WGJ*` / `4D02WGJ*` convex 8-pin, ±5%, 62.5 mW/element):

| Package | Value | Status | LCSC # | MPN (UNI-ROYAL) | Stock | Price (1+) | Price / Channel |
| :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: |
| `0603×4` (3.2 × 1.6 mm, 0.8 mm pitch) | **1 kΩ** | **Basic** | `C20197` | `4D03WGJ0102T5E` | 489,882 | \$0.0090 | \$0.0023 |
| `0603×4` | **4.7 kΩ** | **Basic** | **`C1980`** | `4D03WGJ0472T5E` | 1,497,131 | \$0.0058 | \$0.0015 |
| `0603×4` | **10 kΩ** | **Basic** | **`C29718`** | `4D03WGJ0103T5E` | 1,572,878 | \$0.0066 | \$0.0017 |
| `0603×4` | 470 Ω | **Preferred** | `C25510` | `4D03WGJ0471T5E` | 107,633 | \$0.0091 | \$0.0023 |
| `0402×4` (2.0 × 1.0 mm, 0.5 mm pitch) | 10 kΩ | **Preferred** | `C25725` | `4D02WGJ0103TCE` | 144,197 | \$0.0057 | \$0.0014 |
| `0603×4` | 2.2 kΩ | **Extended** | `C12001` | `4D03WGJ0222T5E` | 32,494 | \$0.0096 | \$0.0024 (+ \$3 fee) |
| `0603×4` | 3.3 kΩ | **Extended** | `C12013` | `4D03WGJ0332T5E` | 10,262 | \$0.0076 | \$0.0019 (+ \$3 fee) |

### 3.2 Live JLCPCB Basic Discrete `0603` & `0402` Resistors (All ±1%, UNI-ROYAL)

| Value | `0603` Basic LCSC # (MPN) | `0603` Stock | `0603` Price | `0402` Basic LCSC # (MPN) | `0402` Stock | `0402` Price |
| :--- | :--- | ---: | ---: | :--- | ---: | ---: |
| **1 kΩ** | `C21190` (`0603WAF1001T5E`) | 36.4M | \$0.0015 | `C11702` (`0402WGF1001TCE`) | 24.4M | \$0.0010 |
| **2.2 kΩ** | **`C4190`** (`0603WAF2201T5E`) | 4.6M | \$0.0015 | `C25879` (`0402WGF2201TCE`) | 3.2M | \$0.0011 |
| **3.3 kΩ** | **`C22978`** (`0603WAF3301T5E`) | 3.1M | \$0.0019 | `C25890` (`0402WGF3301TCE`) | 1.5M | \$0.0012 |
| **4.7 kΩ** | **`C23162`** (`0603WAF4701T5E`) | 19.1M | \$0.0016 | `C25900` (`0402WGF4701TCE`) | 12.5M | \$0.0012 |
| **5.1 kΩ** | `C23186` (`0603WAF5101T5E`) | 14.3M | \$0.0015 | — | — | — |
| **6.8 kΩ** | `C23212` (`0603WAF6801T5E`) | 1.1M | \$0.0018 | — | — | — |
| **10 kΩ** | **`C25804`** (`0603WAF1002T5E`) | 47.4M | \$0.0017 | `C25744` (`0402WGF1002TCE`) | 32.8M | \$0.0010 |

### 3.3 Tradeoff Comparison (68 LEDs, 5-Board Prototype Run)

| Metric | Basic `0603×4` Arrays (`C1980` 4.7k / `C29718` 10k) | Discrete Basic `0603` (`C4190` 2.2k + `C25804` 10k) |
| :--- | :--- | :--- |
| **JLCPCB Extended Fee** | **\$0.00** (if limited to `1k`/`4.7k`/`10k`) — **\$3.00/value** if using `2.2k` or `3.3k` | **\$0.00** across ALL E24 values (`1k`, `2.2k`, `3.3k`, `4.7k`, `6.8k`, `10k`) |
| **Component cost (68 ch)** | 17 arrays × \$0.006 = **\$0.10 / board** | 68 resistors × \$0.0016 = **\$0.11 / board** |
| **SMT solder-joint fee** (\$0.0017/joint) | 17 × 8 = **136 joints** (\$0.23 / board) | 68 × 2 = **136 joints** (\$0.23 / board) — **identical!** |
| **Routing density** | Compact for homogeneous 4/8-bit rows (matches TSSOP-20 `0.65 mm` → `0.8 mm` fanout nicely) | Slightly more board area, but **zero grouping constraints** when mixing LED colors or odd bit widths (e.g., 3-bit, 5-bit status clusters) |
| **Per-LED brightness tuning** | Locked to 4-LED blocks of the same resistance | Any individual LED can be tuned or reworked by hand with 0603 tweezers |

**Recommendation:** Use **discrete Basic `0603` resistors** (`C4190` `2.2 kΩ` for Red/Yellow/White/Blue, `C25804` `10 kΩ` for Emerald Green) — **zero extended fees**, identical SMT joint cost, easy hand-rework if you want to tweak a color's brightness on the first prototype, and zero routing awkwardness around mixed-color status LEDs. Optionally, use **`C29718` (`10 kΩ` `0603×4` Basic)** for any homogeneous 8-bit Emerald Green register bar (e.g., 2 arrays per `74AHCT541`).

---

## 4. Decoupling, Bulk Capacitance & Optional User Controls

### 4.1 Bypass & Bulk Capacitors (All JLCPCB Basic)

| Role | Value / Spec | Package | Status | LCSC # | MPN (Brand) | Stock | Price (1+) | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | ---: | ---: | :--- |
| **IC Decoupling (1 per buffer)** | `100 nF 50 V X7R ±10%` | **0603** | **Basic** | **`C14663`** | `CC0603KRX7R9BB104` (YAGEO) | 36.3M | \$0.0051 | **Recommended** — matches `0603` resistors, negligible DC-bias derating at 5 V |
| IC Decoupling (compact alt.) | `100 nF 16 V X7R ±10%` | 0402 | **Basic** | `C1525` | `CL05B104KO5NNNC` (Samsung) | 38.0M | \$0.0021 | Good alternative if tight around TSSOP-20 `V_CC` pin 20 |
| **Local Bulk Cap (1–2 per board)** | **`47 µF 10 V X5R ±20%`** | **1206** | **Basic** | **`C96123`** | `CL31A476MPHNNNE` (Samsung) | 519,784 | \$0.0946 | **Recommended** — 10 V rating gives ~25–30 µF effective at 5 V DC bias, low ESR, low profile, Basic! |
| Bulk Cap (higher C alt.) | `100 µF 6.3 V X5R ±20%` | 1206 | **Basic** | `C15008` | `CL31A107MQHNNNE` (Samsung) | 1.40M | \$0.0875 | Valid at 5 V, but heavier DC-bias derating on 6.3 V rating |
| Bulk Cap (Tantalum alt.) | `100 µF 6.3 V ±10%` | CASE-B (3528) | **Basic** | `C16133` | `TAJB107K006RNJ` (Kyocera AVX) | 332,017 | \$0.2514 | **Avoid on 5 V rail** — tantalum requires ≥ 50% voltage derating (needs ≥ 10 V rating) |
| Bulk Cap (SMD Electrolytic) | `47 µF / 100 µF 16 V` | D5×5.4 / D6.3×5.4 | **Ext only** | `C2887276` (100 µF) | `RVT100UF16V67RV0016` | 510,884 | \$0.0314 | Zero Basic/Preferred SMD electrolytics on JLCPCB; `C96123` MLCC saves \$3.00 fee and keeps board ultra-flat |

### 4.2 Optional Global LED Enable / PWM Control (`/OE` Bus)

Live JLCPCB audit confirms **zero SMD slide switches and zero 2.54 mm pin headers are Basic or Preferred** (the only 2 Basic switches are momentary SPST tactile buttons `C318884` and `C720477`).

| Option | Status | LCSC # | MPN (Brand) | Package | Stock | Price (1+) | Extra PCBA Fee | Recommendation |
| :--- | :--- | :--- | :--- | :--- | ---: | ---: | ---: | :--- |
| **DNP 2-pin 2.54 mm THT header** (with `10 kΩ` pull-down on `/OE` to `GND`) | N/A (DNP) | — | Standard `PinHeader_1x02_P2.54mm_Vertical` | THT 2.54 mm | — | \$0.00 | **\$0.00** | **Recommended default:** LEDs default ON; drop a jumper cap to `+5V` to blank all LEDs, or wire an external toggle/PWM wire later |
| **SMD Slide Switch (SPDT, right-angle)** | Extended | `C431540` | `MSK12C02` (SHOU HAN) | SMD 8 × 2.8 mm | 246,946 | \$0.0517 | **+\$3.00** | Best if you want an onboard finger-operated "LEDs ON/OFF" edge switch assembled by JLCPCB |
| **SMD 2-pin 2.54 mm Vertical Header** | Extended | `C41417359` | `HX PZ2.54-1x2P TP-YQ` | SMD 2.54 mm | 35,618 | \$0.0282 | **+\$3.00** | Only if Economic (SMD-only) assembly must populate the header |

---

## 5. Recommended Reference BOM (68-LED Bravo M6 Replacement, Single-Sided `F.Cu` Economic PCBA)

| Qty | Role | LCSC # | MPN | Package | JLCPCB Tier | Extended Fee | Est. Parts / Board |
| ---: | :--- | :--- | :--- | :--- | :--- | ---: | ---: |
| 9 | Octal Flow-Through Buffer (`72 ch`, 4 spare) | **`C50989`** *(or `C84548`)* | `SN74AHCT541PWR` *(TI)* | TSSOP-20 | Extended | **\$3.00** | \$2.99 *(or \$1.88)* |
| ~24 | Red Indicator LEDs | **`C84256`** | `NCD0805R1` | 0805 | **Basic** | \$0.00 | \$0.32 |
| ~16 | Emerald Green Indicator LEDs | **`C2297`** | `KT-0805G` | 0805 | **Basic** | \$0.00 | \$0.26 |
| ~16 | Yellow Indicator LEDs | **`C2296`** | `KT-0805Y` | 0805 | **Basic** | \$0.00 | \$0.24 |
| ~12 | White Indicator LEDs | **`C34499`** | `KT-0805W` | 0805 | **Basic** | \$0.00 | \$0.17 |
| 52 | Current-Limit Resistors (Red/Yellow/White, ~1.35 mA) | **`C4190`** | `0603WAF2201T5E` (`2.2 kΩ 1%`) | 0603 | **Basic** | \$0.00 | \$0.08 |
| 17 | Current-Limit Resistors (Green, ~0.23 mA) + 1× `/OE` pull-down | **`C25804`** | `0603WAF1002T5E` (`10 kΩ 1%`) | 0603 | **Basic** | \$0.00 | \$0.03 |
| 9 | Per-IC Decoupling Capacitors | **`C14663`** | `CC0603KRX7R9BB104` (`100 nF 50 V`) | 0603 | **Basic** | \$0.00 | \$0.05 |
| 2 | Local Power-Rail Bulk Capacitors | **`C96123`** | `CL31A476MPHNNNE` (`47 µF 10 V`) | 1206 | **Basic** | \$0.00 | \$0.19 |
| 1 | `/OE` Enable/PWM Header (DNP; THT footprint) | — | `PinHeader_1x02_P2.54mm_Vertical` | THT | DNP | \$0.00 | \$0.00 |
| **Total** | **136 SMD placements (1 unique Extended part!)** | | | | **1 Ext Fee** | **\$3.00** | **~\$4.33 / board** |

*(Adding optional 0805 Blue LEDs `C965817` or an assembled SMD slide switch `C431540` adds \$3.00 extended fee per unique part.)*
