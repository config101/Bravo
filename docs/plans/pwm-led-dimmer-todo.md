# TODO: PWM LED Dimmer Support (`LED_NOE` on `RH.21`)

**Tracking Issue:** [domesticmouse/Bravo#18](https://github.com/domesticmouse/Bravo/issues/18)  
**Target Stack:** `M7-Rebuild` (PY32F071 supervisor / ROM emulator) + original Bravo V1.0 non-ROM cards + `M6-Rebuild` (SMD LED board).  
**Hard Requirement:** Full drop-in interoperability with the original Bravo V1.0 stack of cards.

---

## Locked Design Decisions

- **Interconnect:** Shared stacking-bus pin **`RH.21`** (`H602.21` on M6, `H702.21` on M7, Row 10 odd column, `(130.81, 46.99)` mm).
  - Verified **100% `NC`** in both EasyEDA schematics and physical Gerber copper (`GTL`/`GBL`) across all 7 original Bravo V1.0 cards (M1–M7).
  - Centered inside the 8-pin `NC` island (`RH.17–RH.24`), separated by ≥ 2 rows (5.08–7.62 mm) from `BUS7`/`A7` above and `B0` below.
- **No `JP1` Jumper on `M6-Rebuild`:** Do **not** re-introduce underside solder jumper `JP1`. `LED_NOE` connects directly to `U1–U8` `/OE1` (pin 1), `R65` (`10 kΩ` pull-down to `GND`), and `H602.21` (`RH.21`).
- **M7 Hardware Timer PWM (0% CPU Overhead):** Drive `LED_NOE` from **`U1.PB8` (pin 61, `TIM16_CH1`, `AF2`)** — dedicated single-channel hardware PWM at `1.000 kHz` (zero CPU/interrupt load while M7 emulates ROMs).
  - Boot default: `PB8` stays **`INPUT` (Hi-Z)** so `M6-Rebuild` defaults to 100% ON via `R65` until firmware explicitly enables dimming.
- **Series Protection Resistor (`220 Ω`, not `1 kΩ`):** Use **`R35` = `220 Ω`** (`0402`, `0402WGF2200TCE`, LCSC `C25091` Basic — already on M7 BOM as `R34`) between `U1.PB8` and `H702.21`.
  - Keeps `SN74AHCT541PWR` `/OE1` transition rate (`Δt/Δv ≈ 12.6 ns/V` at ~75 pF stack load) safely under the `20 ns/V` datasheet limit while limiting fault/contention current to `≤ 11.4 mA`.
- **Zero New BOM Line Items / Extended Fees:** Both `R65` (`10 kΩ` 0603 `C25804` on M6) and `R35` (`220 Ω` 0402 `C25091` on M7) reuse existing JLCPCB Basic parts on their respective BOMs.
- **M1 Hardware Dimmer:** Deferred as optional future work (not needed while `M7-Rebuild` is in the stack).

---

## Phase 1 — `M6-Rebuild` Hardware (`LED_NOE` + `R65` + `RH.21`, No `JP1`)

- [ ] **SKiDL circuit (`M6-Rebuild/bravo_m6.py`):**
  - [ ] Map `RH_PIN_MAP[21] = "LED_NOE"` on `H602` (`RH.21`).
  - [ ] Create net `LED_NOE` (with `POWER` drive or appropriate ERC net drive) and connect `U1–U8` pin 1 (`/OE1`) to `LED_NOE` (keep pin 19 `/OE2` tied to `GND`).
  - [ ] Restore `R65` (`10 kΩ` 0603, `0603WAF1002T5E`, LCSC `C25804` Basic) between `LED_NOE` and `GND`.
  - [ ] Keep `JP1` removed (`0` DNP parts).
  - [ ] Update ERC assertions: `len(smt_parts) == 147`, `len(dnp_parts) == 0`, `len(led_noe) == 10` (`U1–U8` pin 1 + `R65.1` + `H602.21`), and `h602[21].net == led_noe`.
  - [ ] Update module docstring to describe `LED_NOE` on `RH.21` + `R65` (`10 kΩ` PD).
- [ ] **Schematic generator (`M6-Rebuild/bravo_m6_sch.py`):**
  - [ ] Render `R65` (`10 kΩ` pull-down) on `LED_NOE`, wire `U1–U8` pin 1 to `LED_NOE`, and label `H602.21` as `LED_NOE` (without `JP1`).
- [ ] **PCB layout & routing (`M6-Rebuild/bravo_m6_pcb.py`):**
  - [ ] Place `R65` on `F.Cu` adjacent to `U7`/`U8` pin 1 or `H602.21`.
  - [ ] Route `LED_NOE` across `U1–U8` pin 1, `R65.1`, and `H602.21` (`RH.21`).
  - [ ] Update `F.SilkS` / `B.SilkS` pin label for `H602.21` (`LED_NOE`) and remove any stale `JP1` silkscreen references.
- [ ] **Regenerate & verify `M6-Rebuild`:**
  - [ ] Run `make` in `M6-Rebuild/` to regenerate netlist, schematic PDF, KiCad PCB, JLCPCB BOM, and 3D renders.
  - [ ] Confirm 0 KiCad ERC errors, 0 KiCad DRC errors, 147/147 `Top`-only SMT parts, and clean visual inspection of `M6-Rebuild/docs/images/{top-populated,top-unpopulated,bottom}.png`.

---

## Phase 2 — `M7-Rebuild` Hardware (`PB8` → `R35` `220 Ω` → `RH.21`)

- [ ] **SKiDL circuit (`M7-Rebuild/bravo_m7.py`):**
  - [ ] Create `mcu_led_noe_net` (`MCU_LED_NOE`) and `led_noe_net` (`LED_NOE`).
  - [ ] Connect `U1` pin 61 (`PB8`) to `MCU_LED_NOE` (leaving `PB5`, `PB6`, `PB7`, `PB9` as `NC`).
  - [ ] Add `R35` (`220R`, `Resistor_SMD:R_0402_1005Metric`, MPN `0402WGF2200TCE`, LCSC `C25091` Basic) between `MCU_LED_NOE` and `LED_NOE`.
  - [ ] Map `h702_map[21] = led_noe_net` on `H702` (`RH.21`).
  - [ ] Update ERC assertions in `bravo_m7.py` (unused pin check becomes `PB5, PB6, PB7, PB9`; `H702` reserved-NC check excludes pin 21 and asserts `H702.21 == LED_NOE`; update part-count assertions).
- [ ] **Schematic generator (`M7-Rebuild/bravo_m7_sch.py`):**
  - [ ] Wire `U1.61 (PB8)` → `R35 (220R)` → `LED_NOE` and label `H702.21` as `LED_NOE`.
- [ ] **PCB layout & routing (`M7-Rebuild/bravo_m7_pcb.py`):**
  - [ ] Place `R35` (`0402`, `F.Cu`) along the top-right routing corridor between `U1` pin 61 (`PB8`) and `H702.21` (`(130.81, 46.99)` mm, passing above `U10`).
  - [ ] Route `MCU_LED_NOE` and `LED_NOE` without breaking `U1`'s `B.Cu` GND thermal plane continuity.
  - [ ] Update `H702` silkscreen label for pin 21 to `LED_NOE`.
- [ ] **Tooling & tests (`M7-Rebuild/test_m7_tooling.py`):**
  - [ ] Update pin/part/net expectations for `R35`, `U1.PB8`, and `H702.21` (`LED_NOE`).
- [ ] **Regenerate & verify `M7-Rebuild`:**
  - [ ] Run `make` in `M7-Rebuild/` to regenerate netlist, schematic PDF, KiCad PCB, JLCPCB BOM/CPL, production Gerbers, and 3D renders.
  - [ ] Confirm 0 KiCad ERC errors, 0 KiCad DRC errors, passing `power_trunk_check.py`, passing `test_m7_tooling.py`, and clean `U1` `B.Cu` GND plane continuity.

---

## Phase 3 — `M7-Rebuild` Firmware & BSP (`TIM16_CH1` Hardware PWM)

- [ ] **Variant pinout (`M7-Rebuild/software/hardware/micropetal/py32/variants/bravo_m7/pins_arduino.h` & board pin table):**
  - [ ] Add `PB8` to the `bravo_m7` native pin table as `BRAVO_PIN_LED_NOE` (updating `NUM_NATIVE_PINS` / `NUM_DIGITAL_PINS` if needed, or keeping virtual MCP23S17 pin offsets consistent — verify all existing pin indices remain unbroken!).
  - [ ] Enable `digitalPinHasPWM(p)` for `BRAVO_PIN_LED_NOE`.
- [ ] **Core PWM support (`M7-Rebuild/software/hardware/micropetal/py32/cores/micropetal/wiring.cpp`):**
  - [ ] Enable `TIM16_CH1` (`AF2`, `1.000 kHz`) hardware PWM entry for `BRAVO_PIN_LED_NOE` under the `bravo_m7` build flag so `analogWrite(BRAVO_PIN_LED_NOE, value)` drives `TIM16` directly with 0% CPU overhead.
  - [ ] Ensure `detachOutput()` cleanly disables `TIM16_CH1` when switching back to `INPUT` (Hi-Z) or `digitalWrite`.
- [ ] **`BravoM7` library API (`BravoM7.h`):**
  - [ ] Keep `BRAVO_PIN_LED_NOE` in **`INPUT` (Hi-Z)** by default in `BravoM7::begin()`.
  - [ ] Add `BravoM7::setLedBrightness(uint8_t percent)`:
    - `percent >= 100` → drive `LOW` (100% ON, steady DC).
    - `percent == 0` → drive `HIGH` (0% / blanked, steady DC).
    - `1..99` → inverted `TIM16_CH1` PWM (`duty_high = 100 - percent`, since `LED_NOE` is active-LOW).
  - [ ] Add `BravoM7::releaseLedDimmer()` to stop `TIM16_CH1` and return `BRAVO_PIN_LED_NOE` to `INPUT` (Hi-Z).
- [ ] **Software verification (`M7-Rebuild/software/`):**
  - [ ] Update `M7-Rebuild/software/tools/check_hardware_mapping.py` (move `PB8` from unused NC list to `LED_NOE` / `TIM16_CH1`, verify `H702.21` mapping).
  - [ ] Run `check_hardware_mapping.py` and `verify.py` to confirm all 10 ported Bravo sketches + compile smoke tests build cleanly.
  - [ ] Document `BRAVO_PIN_LED_NOE` and `setLedBrightness()` in `M7-Rebuild/software/README.md`.

---

## Phase 4 — Final Repo Checks & Bench Verification

- [ ] Run `ruff check . && ruff format --check .` from repo root.
- [ ] Verify `git diff` across `M6-Rebuild/` and `M7-Rebuild/` (no unintended edits to `Bravo-V1.0/`).
- [ ] **Bench validation (once PCBs are fabricated):**
  - [ ] Test `M6-Rebuild` alone on a stock Bravo V1.0 stack → all 63 signal LEDs 100% ON.
  - [ ] Test `M7-Rebuild` + original V1.0 non-ROM cards + `M6-Rebuild`:
    - [ ] Boot default (`INPUT` Hi-Z) → 100% ON.
    - [ ] Sweep `setLedBrightness(0..100)` → smooth, flicker-free dimming at `1 kHz`, zero effect on bus/ROM-emulation timing.
    - [ ] Scope `LED_NOE` at `M6-Rebuild` `U1.1` → verify crisp edges (`Δt/Δv ≤ 20 ns/V`) and clean `0 V / 5 V` levels.
