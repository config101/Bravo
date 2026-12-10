# Bravo M7 Rebuild — TODO

> **Authoritative Execution Runbook:** See [`docs/plans/bravo-m7-execution-plan.md`](../docs/plans/bravo-m7-execution-plan.md) for the decision-complete 5-session plan covering Steps 4–7 (synthesized from closed Wayfinder tickets [#2](https://github.com/domesticmouse/Bravo/issues/2)–[#8](https://github.com/domesticmouse/Bravo/issues/8)). This file remains only as a brief status pointer until Step 7 retires it via `git rm`.

## Current Status

**Goal:** Adapt `M7-Rebuild/` into a `139.70 × 104.14 mm` (`139.70 × 91.44 mm` Bravo stack envelope + centered `64.00 × 12.70 mm` bottom protruding switch tab) Bravo M7 replacement board powered by a 5 V-native `PY32F071R1BU6TR` (`C7434411`, QFN-64+EP) + `2× MCP23S17T-E/SS` (`C128577`, SSOP-28 on `SPI2`) + `SL2.1A` (`C192893`) USB 2.0 hub + `CH340N` (`C2977777`) USB-UART bridge + dual `TPS2116DRLR` (`C3235557`) ideal-diode power muxes, leaving `Bravo-V1.0/` untouched.

**Stop Point:** Steps 1–3 are complete and verified. Work is paused in Step 4 (`M7-Rebuild/bravo_m7_pcb.py`) right before replacing the sequential promotion router with a PathFinder negotiated-congestion 4-connected A\* router.

---

## Completed & Verified (Steps 1–3)

- [x] **Step 1 — Local Toolchain & Virtualenv**
  - Created `M7-Rebuild/.venv` with `/opt/homebrew/bin/python3.14` (Python 3.14.10) and `skidl 3.0.0`.
  - Verified host tools: `/opt/homebrew/bin/kicad-cli` (`10.0.8`), KiCad bundled Python 3.9 (`pcbnew 10.0.8`), `/opt/homebrew/bin/ruff`, `/opt/homebrew/bin/arduino-cli`, `/opt/homebrew/bin/arm-none-eabi-gcc`.
  - Note: `pio` (PlatformIO CLI) is **not** installed on this host.

- [x] **Step 2 — SKiDL Circuit & JLCPCB BOM (`M7-Rebuild/bravo_m7.py`)**
  - Verified `ERC()` passes with **0 errors / 0 warnings**; `ruff check` and `ruff format --check` pass.
  - Generated `bravo_m7.net`, `bravo_m7_bom.xml`, and `jlcpcb_bom.csv`:
    - 102 total parts (82 populated SMT, 5 Manual THT, 8 mechanical/fiducials, 7 DNP)
    - 136 nets, 39 JLCPCB BOM rows
    - USB-side total capacitance `C = 9.70 µF < 10.0 µF`
    - 0 `PWR_FLAG` parts

- [x] **Step 3 — KiCad 10 Schematic (`M7-Rebuild/bravo_m7_sch.py` → `bravo_m7.kicad_sch`, `bravo_m7.pdf`)**
  - Verified via `inspect_schematic_inputs.py --verify`: **0 ERC errors, 0 warnings, 102 components & 123 nets 100% parity with `bravo_m7.net`**.
  - Visually inspected `bravo_m7.pdf`.
  - Deleted legacy `micropetal_uno_r3.py` and `micropetal_uno_r3_sch.py`; confirmed `Bravo-V1.0/` is completely untouched.

---

## Remaining Work

### Step 4 — Finish PCB Layout & Routing (`M7-Rebuild/bravo_m7_pcb.py` → `bravo_m7.kicad_pcb`)

_Already implemented in `M7-Rebuild/bravo_m7_pcb.py`:_
- Mechanical geometry assertions (`139.70 × 91.44 mm` `Edge.Cuts`, 4× M3 NPTH holes at `(3.81, 3.81)`, `(135.89, 3.81)`, `(3.81, 87.63)`, `(135.89, 87.63)`, `H701` Pin 1 at `(6.35, 21.59)`, `H702` Pin 1 at `(130.81, 21.59)`).
- Single-sided `F.Cu` placement of all 102 parts.
- 9 tented `0.30/0.55 mm` EP thermal vias under `U1` pad 65.
- Pyramid-echelon fine-pitch fanouts for `U1`, `U10`, `U11`, `U7`, `U9`, `U5`, `U2`, and `J2` (`108/108` `U1`/`U10`/`U11` tips verified `bad=0`).
- `power_trunk_check.py` verification hook and `silk_annotator.py` hook (including 5×5 mm JLCPCB QR placeholder and `B.Fab` fab notes).

_Remaining tasks:_
- [ ] Replace the 6-attempt sequential promotion loop (which oscillated at 9–12 unrouted nets) with a **PathFinder negotiated-congestion 4-connected A\*** router on `step = 0.25 mm` (`TRACK_WIDTH = 0.18 mm`, Tier 2a trunk taps `0.20 mm`, `CLEARANCE = 0.14 mm`, `VIA_DIAM = 0.50 mm`):
  - Keep hard pre-routed fanouts, Tier 0 `0.65 mm` power trunks, critical USB/crystal/SWD pairs, and `0.35 mm` low-current rails fixed as hard obstacles.
  - Run PathFinder on all remaining signal nets + Tier 2a `0.20 mm` trunk taps.
  - Enforce DRC-safe grid occupancy rules: 4-connected tracks collide on same + 4-adjacent cells, track-to-via collides in a `3×3` block, and via-to-via collides for `dx² + dy² <= 5`.
  - Raise regular non-fanned SMD `mark_pad_box` margin from `0.14 mm` to `0.21 mm` (`0402` pad gap is `0.48 mm > 2×0.21`) for full `0.14 mm` DRC pad clearance.
- [ ] Run `M7-Rebuild/bravo_m7_pcb.py` via `/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3` to generate `M7-Rebuild/bravo_m7.kicad_pcb` with 100% net completion.
- [ ] Run `kicad-cli pcb drc --severity-all --refill-zones --schematic-parity` and verify **0 violations, 0 unconnected items, 0 schematic parity errors**.
- [ ] Run `silk_annotator.py --inspect` and verify **0 silkscreen issues**.
- [ ] Run `ruff check --target-version py39` and `ruff format --check` on `M7-Rebuild/bravo_m7_pcb.py`.
- [ ] Generate and visually inspect 3D renders (`top-populated.png`, `top-unpopulated.png`, `bottom.png`).

---

### Step 5 — Manufacturing Tooling, Makefile & Tests

- [ ] Update `M7-Rebuild/export_jlcpcb_cpl.py`:
  - Add Bravo M7 `LCSC_CORRECTIONS`:
    - `C7434411`: `(270.0, 0.0, 0.0)` (`PY32F071R1BU6TR`)
    - `C128577`: `(270.0, 0.0, 0.0)` (`MCP23S17T-E/SS`)
    - `C192893`: `(270.0, 0.0, 0.0)` (`SL2.1A`)
    - `C2977777`: `(270.0, 0.0, 0.0)` (`CH340N`)
    - `C368730`: `(0.0, 0.0, 0.0)` (`K3A120002010` 12 MHz crystal)
  - Keep single-sided `F.Cu` enforcement.
  - **Pre-order manual check:** Visually verify `C7434411`, `C128577`, `C192893`, and `C2977777` Pin-1 orientations in the JLCPCB 3D SMT assembly preview before ordering.
- [ ] Update `M7-Rebuild/Makefile`:
  - Set `BOARD := bravo_m7`, `ARCHIVE := $(OUT_DIR)/Bravo_M7_gerbers.zip`, `SILK_SCRIPT := ../.agents/skills/kicad-silkscreen-markup/scripts/silk_annotator.py`, `KICAD_PYTHON`, `XDG_DATA_HOME ?= /tmp/xdg_data`, `test_m7_tooling.py`, and `m7_*.png` renders.
  - Remove `micropetal_uno_r3` and `sync_pcb_positions.py` references.
- [ ] Create `M7-Rebuild/test_m7_tooling.py`:
  - Test CPL rotation overrides, `power_trunk_check.py`, 1:1 BOM-vs-CPL ref parity, zero `PWR_FLAG` parts, and PCB mechanical invariants (`139.70 × 91.44 mm`, 4× M3 mounting holes, `H701`/`H702` pad coordinates).
- [ ] Run `make -C M7-Rebuild production check test renders` and verify all outputs are cleanly generated.

---

### Step 6 — Firmware BSP, `BravoM7` Library, 10 Ported Sketches, Tooling & Docs (`M7-Rebuild/software/`)

#### Hardware Pin Mapping Reference (from `bravo_m7.py`)

- **Direct `U1` (`PY32F071R1BU6TR`) pins:**
  - `PA0..PA7`: `CO`, `CEME`, `TR`, `#IC`, `#EO`, `HI`, `MI`, `RI`
  - `PA8..PA10`: `BUS3`, `BUS2`, `BUS1`; `PA11`/`PA12`: USB `D-`/`D+`; `PA13`/`PA14`: `SWDIO`/`SWCLK`; `PA15`: `CLK` (input)
  - `PB0`/`PB2`: `USART3` `MCU_UART_RX`/`MCU_UART_TX` (`CH340N`); `PB1`: `#AO`; `PB3`/`PB4`: `#BI`/`#BO`; `PB10`: `SPI_CS_ADD` (`U11`); `PB11`: `MCP_NRST`; `PB12`: `SPI_CS_AB` (`U10`); `PB13`/`PB14`/`PB15`: `SPI2` `SCK`/`MISO`/`MOSI` (`PB5..PB9` NC)
  - `PC0..PC5`: `FLZ`, `FLN`, `FLC`, `CI`, `#RO`, `#AI`; `PC6..PC9`: `BUS7`, `BUS6`, `BUS5`, `BUS4`; `PC10`/`PC11`: `RX`/`TX`; `PC12`: `MCU_SYSRST` (via `220R` `R34` to `#RST`); `PC13..PC15`: `TO`, `TI`, `#HI`
  - `PF3`/`PF4`: `EC`/`ES`; `PF5`: `BUS0`; `PF6`: `CLK_OUT` (via `330R` `R33` to `CLK`); `PF7`: `MANUAL_CLK` (`SW701`, active-HIGH, `10k` PD + `100nF`); `PF9`: `LED_STATUS` (`D2`, active-LOW)
- **SPI Expanders on `SPI2`:**
  - `U10` (`MCP23S17`, addr `0b000`, `CS = PB12`): `GPA0..7 = A0..A7`, `GPB0..7 = B0..B7`
  - `U11` (`MCP23S17`, addr `0b001`, `CS = PB10`): `GPA0..7 = ADD0..ADD7`, `GPB0..7 = ADD8..ADD15`

_Remaining tasks:_
- [ ] Add `variants/bravo_m7/pins_arduino.h` and `variants/bravo_m7/linker.ld` (45 native MCU pins `0..44` with `LED_BUILTIN = 44` (`PF9`, active-LOW `LED_ON = LOW`, `LED_OFF = HIGH`), plus 32 virtual MCP23S17 pins `45..76`).
- [ ] Add `bravo_m7` board entry in `software/hardware/micropetal/py32/boards.txt` and `software/platform/boards/bravo_m7.json`.
- [ ] Update `cores/micropetal/wiring.cpp` and `board.h`:
  - Preserve existing R1/R3 `#ifdef ARDUINO_MICROPETAL_UNO_R3` blocks (parsed by `check_hardware_mapping.py`).
  - Add `__HAL_RCC_GPIOF_CLK_ENABLE()` in `init()`, enable `SystemClock_Config()` for `defined(ARDUINO_MICROPETAL_UNO_R3) || defined(ARDUINO_BRAVO_M7)`.
  - Add 45-pin `boardPins[]`, `initVariant()` (pulse `MCP_NRST` `PB11`, init `SPI2` `<= 10 MHz` via `SPI_BAUDRATEPRESCALER_8`, write `IOCON = 0x08` (`HAEN=1`) individually to `U10`/`U11` using opcode `0x40`).
  - Implement transparent `pinMode`/`digitalWrite`/`digitalRead` with shadow registers (`iodir`/`gppu`/`olat`) for virtual pins `45..76`, fast port helpers (`bravoMcpSetPortDir`, `bravoMcpWritePort`, `bravoMcpReadPort`), and `#ifndef ARDUINO_BRAVO_M7` guards for Uno-only ADC/DAC/PWM.
- [ ] Create `libraries/BravoM7/src/BravoM7.h` (named Bravo signal constants, open-drain `bravoPulseReset()` for `#RST`, fast bus/register read/write helpers).
- [ ] Port 10 sketches from `Bravo-V1.0/Arduino Sketches/` (all except `Part10_Flash_Programmer`: `Base`, `Part3_LED_Board`, `Part5_Program_Counter`, `Part6_Registers`, `Part7_ALU`, `Part8_Memory_RAM`, `Part9_Memory_Flash`, `Part11_UART_TX`, `Part12_UART_RX`, `Part13_Control_Logic`) into `software/examples/Bravo_*/` AND byte-identical mirrors in `software/hardware/micropetal/py32/libraries/MicroPetal/examples/Bravo_*/`, fixing known V1.0 sketch bugs:
  - Fix `B1` defined as `A0` typo (`Part9`, `Part11`, `Part12`, `Base`).
  - Add missing `pinMode(B0, INPUT)` in `reset_pins()`.
  - Change push-pull `digitalWrite(_RST, HIGH)` against `SW703` to open-drain (`OUTPUT LOW` then `INPUT`).
  - Fix `-Wall` warnings (`int serial_print_binary` missing return in `Part8_Memory_RAM`, signed/unsigned loop comparisons).
- [ ] Update `software/tools/check_hardware_mapping.py` (`--rev bravo_m7` checking all 45 `U1`, 16 `U10`, 16 `U11` pins + `Y1`/`Y2` + `SW2`/`SW3`/`SW701`/`SW703` against `kicad-cli sch export netlist --format kicadxml`), `software/tools/verify.py`, `software/docs/PINOUT.md`, and `software/README.md`.
- [ ] Verify with `kicad-cli sch export netlist --format kicadxml`, `check_hardware_mapping.py --rev bravo_m7`, and `arduino-cli compile --warnings all` on all 10 `Bravo_*` sketches + `Blink` + `ClockCheck` (note PlatformIO `pio` check requires installing `pio` separately).

---

### Step 7 — Final Repo-Wide Verification & Cleanup

- [ ] Run `ruff check` & `ruff format --check` across all Python files (`--target-version py39` for `bravo_m7_pcb.py`).
- [ ] Run `make -C M7-Rebuild rebuild check test renders`.
- [ ] Verify `git status` confirms `Bravo-V1.0/` is completely untouched.
- [ ] Optionally clean temporary files (`/tmp/d*.kicad_pcb`, `/tmp/erc_*.json`).
