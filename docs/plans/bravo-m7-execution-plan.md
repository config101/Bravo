# Bravo M7 Rebuild — Multi-Session Execution Hand-Off Plan (Steps 4–7)

**Status:** Decision-complete hand-off plan (Steps 1–3 complete and verified; work paused at the start of Step 4 in [`M7-Rebuild/bravo_m7_pcb.py`](../../M7-Rebuild/bravo_m7_pcb.py)).

## Authoritative References

- **Wayfinder Map:** [Bravo M7 Rebuild — Wayfinder Map](https://github.com/domesticmouse/Bravo/issues/1)
- **Resolved Decision & Research Tickets:**
  1. [Verify JLCPCB/EasyEDA Pin-1 rotations and centroid offsets for new M7 LCSC parts](https://github.com/domesticmouse/Bravo/issues/2)
  2. [Verify PY32F071R1B6 QFN-64 HAL pin-mux and dual-MCP23S17 SPI2 boot contract](https://github.com/domesticmouse/Bravo/issues/3)
  3. [Decide PathFinder routing policy, DRC clearance rules, and placement-tweak thresholds](https://github.com/domesticmouse/Bravo/issues/4)
  4. [Decide M7 manufacturing package, 3D render pipeline, and git/release boundary](https://github.com/domesticmouse/Bravo/issues/5)
  5. [Design bravo_m7 BSP pin map, virtual MCP23S17 API, and BravoM7.h contract](https://github.com/domesticmouse/Bravo/issues/6)
  6. [Define porting rules for the 10 Bravo sketches, verification matrix, and software docs](https://github.com/domesticmouse/Bravo/issues/7)
  7. [Synthesize multi-session execution hand-off plan for M7 Steps 4–7](https://github.com/domesticmouse/Bravo/issues/8)
- **Research Reports:**
  - [`docs/research/m7-lcsc-cpl-rotations.md`](../research/m7-lcsc-cpl-rotations.md)
  - [`docs/research/py32f071-hal-mcp23s17-boot.md`](../research/py32f071-hal-mcp23s17-boot.md)

---

## Verified Baseline (Steps 1–3)

- **`M7-Rebuild/bravo_m7.py` → `bravo_m7.net`, `bravo_m7_bom.xml`, `jlcpcb_bom.csv`:**
  - `ERC()` passes with **0 errors / 0 warnings**; `ruff check` and `ruff format --check` pass.
  - **102 total parts:** 82 populated SMT, 5 Manual THT (`J1`, `J3`, `J4`, `H701`, `H702`), 8 mechanical/fiducials (`MH1–MH4`, `FID1–FID4`), 7 DNP.
  - **39 JLCPCB BOM rows (36 unique LCSC codes)**; USB-side total capacitance `9.70 µF < 10.0 µF`; **0 `PWR_FLAG`** parts.
- **`M7-Rebuild/bravo_m7_sch.py` → `bravo_m7.kicad_sch`, `bravo_m7.pdf`:**
  - Verified via `inspect_schematic_inputs.py --verify`: **0 ERC errors, 0 warnings, 102 components & 123 nets 100% parity with `bravo_m7.net`**.
- **WIP bug in `M7-Rebuild/bravo_m7_pcb.py`:** `_verify_power_trunks()` currently calls `ptc.verify_trunk_specs(...)` without checking or raising on the returned error list (must be fixed in Session 1).

---

## Global Invariants, Host Toolchain & Session Rules

- **Execution Model:** **5 sequential sessions committed locally on `main`** (Session 1 = Step 4, Session 2 = Step 5, Session 3 = Step 6A, Session 4 = Step 6B, Session 5 = Step 7).
- **No Automatic `git push`:** Every session creates a local milestone commit on `main` only. Remote `git push` is performed manually by the human after review.
- **Mandatory HITL Pause After Session 1 (Step 4):** Session 1 renders 3D previews into `M7-Rebuild/docs/images/`, passes all automated PCB/DRC/trunk/silk/lint gates, commits locally on `main`, and **pauses for human visual inspection** before Session 2 generates `M7-Rebuild/production/`. Sessions 2 → 3 → 4 → 5 proceed sequentially with milestone commits unless an acceptance gate fails.
- **Strict Repo Invariants:**
  - `Bravo-V1.0/` remains **completely untouched** (`git diff -- Bravo-V1.0` and `git status -- Bravo-V1.0` must stay empty).
  - 2-layer PCB + single-sided `F.Cu` JLCPCB **Standard PCBA** (`0.4 mm` pitch `PY32F071R1BU6TR` QFN-64).
  - MicroPetal Uno R1 (`micropetal_uno`) and R3 (`micropetal_uno_r3`) compatibility preserved intact in `M7-Rebuild/software/` (including `#ifdef ARDUINO_MICROPETAL_UNO_R3` blocks parsed by `check_hardware_mapping.py`).
- **Host Toolchain Paths:**
  - `VENV_PYTHON`: `M7-Rebuild/.venv/bin/python` (Python 3.14.10, `skidl 3.0.0`)
  - `KICAD_PYTHON`: `/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3` (`pcbnew 10.0.8`)
  - `kicad-cli`: `/opt/homebrew/bin/kicad-cli` (`10.0.8`)
  - `ruff`: `/opt/homebrew/bin/ruff`
  - `arduino-cli`: `/opt/homebrew/bin/arduino-cli`
  - `arm-none-eabi-gcc`: `/opt/homebrew/bin/arm-none-eabi-gcc`
  - `pio` (PlatformIO CLI): **not installed** on this host — always pass `--skip-pio` to `verify.py` (`bravo_m7.json` and `platformio.ini` parity remain in scope).

| Session | Step | Governing Decisions | Primary Deliverables | Verification Gate | HITL Gate |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1** | **Step 4** | [PathFinder & DRC policy](https://github.com/domesticmouse/Bravo/issues/4) | `bravo_m7_pcb.py`, `bravo_m7.kicad_pcb`, `M7-Rebuild/docs/images/*.png` | 0 DRC/unconnected/parity, 0 trunk errors, `silk_annotator --inspect` PASS, `ruff --target-version py39` | **Mandatory pause** for human 3D render sign-off |
| **2** | **Step 5** | [LCSC CPL rotations](https://github.com/domesticmouse/Bravo/issues/2), [Manufacturing & git boundary](https://github.com/domesticmouse/Bravo/issues/5) | `export_jlcpcb_cpl.py`, `Makefile`, `test_m7_tooling.py`, `M7-Rebuild/README.md`, `production/*`, `.gitignore` | `make -C M7-Rebuild production check test renders lint` | Auto-proceed unless gate fails |
| **3** | **Step 6A** | [HAL & SPI2 boot](https://github.com/domesticmouse/Bravo/issues/3), [BSP & BravoM7.h](https://github.com/domesticmouse/Bravo/issues/6), [Verification rules](https://github.com/domesticmouse/Bravo/issues/7) | `variants/bravo_m7/`, `boards.txt`, `bravo_m7.json`, `cores/micropetal/`, `libraries/BravoM7/src/BravoM7.h`, shared sketches, `check_hardware_mapping.py` | XML netlist + `check_hardware_mapping.py --rev bravo_m7` (+ R1/R3), `arduino-cli compile --warnings all` on core/shared sketches | Auto-proceed unless gate fails |
| **4** | **Step 6B** | [Sketch porting & docs](https://github.com/domesticmouse/Bravo/issues/7) | 10 `Bravo_*` sketches + `BravoM7/examples/` mirrors, `verify.py --skip-pio`, `software/` docs | `verify.py --skip-pio` 100% pass (0 warnings), `check_hardware_mapping.py --rev bravo_m7`, `ruff` | Auto-proceed unless gate fails |
| **5** | **Step 7** | [Manufacturing & git boundary](https://github.com/domesticmouse/Bravo/issues/5), [Verification rules](https://github.com/domesticmouse/Bravo/issues/7) | `git rm M7-Rebuild/TODO.md`, root `README.md` M7 section, `/tmp` cleanup | Repo-wide `ruff`, `make -C M7-Rebuild rebuild check test renders lint`, `verify.py --skip-pio`, `Bravo-V1.0/` clean | Post-Step 7 human push & JLCPCB 3D SMT preview sign-off |

---

## Session 1 — Step 4: PCB Layout, PathFinder Routing, Silkscreen & Initial 3D Renders

- **Governing Decision:** [Decide PathFinder routing policy, DRC clearance rules, and placement-tweak thresholds](https://github.com/domesticmouse/Bravo/issues/4)
- **Skills to Consult:** `kicad-pcbnew-layout`, `kicad-silkscreen-markup`
- **Target & Outputs:** `M7-Rebuild/bravo_m7_pcb.py` → `M7-Rebuild/bravo_m7.kicad_pcb`, `M7-Rebuild/docs/images/{top-populated,top-unpopulated,bottom}.png`

### Required Engineering Changes (`M7-Rebuild/bravo_m7_pcb.py`)

1. **Mechanical Outline & Geometry (`Edge.Cuts`, `139.70 × 104.14 mm` overall):**
   - Preserve the exact `139.70 × 91.44 mm` Bravo stack envelope (`2.0 mm` corner radii, 4× M3 NPTH `MH1–MH4` at `(3.81, 3.81)`, `(135.89, 3.81)`, `(3.81, 87.63)`, `(135.89, 87.63)`, `H701` Pin 1 at `(6.35, 21.59)`, `H702` Pin 1 at `(130.81, 21.59)`).
   - Restore the centered `64.00 × 12.70 mm` bottom protruding switch tab (`X = 37.85..101.85 mm`, `Y = 91.44..104.14 mm`, `2.54 mm` bottom corner chamfers/radii).
   - Update `GridRouter` bounds and `pour_gnd_zones` outline to match the non-rectangular polygon.

2. **Major Component Placement & Silkscreen Corridors:**
   - Place all 4 `SW_SPST_TL3342` switches (`SW701` M-CLK, `SW703` SYS RST, `SW2` MCU RST, `SW3` BOOT) on the bottom protruding tab (`Y ≈ 97.5 mm`, `~15 mm` pitch).
   - Move horizontal `J1` (SWD 1×4 header) to the **top edge (`Y = 0`)**, pins pointing outward (`-Y`). Keep `J4`/`J2`/`J1` flush along the top edge.
   - Pull `Y1` (24 MHz crystal) + `C4`/`C5` close to `U1` pins 5–6 (`PF0`/`PF1`) with short dedicated fanout stubs instead of crossing `U1`'s `11.75 mm` fanout ring.
   - Spread tight passive clusters (`C24–C29`, `R21–R26`, `R18–R20`, `R12/R14/D3/D4`, switch support passives) to leave `>= 2.5 mm` silkscreen label corridors (`val_only="auto"` value-only labels on `R*`/`C*` passives; `<REF> + <VAL>` on active/polarized/UI/connector parts).
   - Move the `5×5 mm` JLCPCB QR placeholder and repo URL (`https://github.com/domesticmouse/Bravo`) to **`B.SilkS`** (underside) and reserve the QR square against vias and `B.Cu` tracks.

3. **Routing Partition, PathFinder Router & DRC-Safe Grid Occupancy:**
   - **Grid & design rules:** `step = 0.25 mm`, `CLEARANCE = 0.14 mm`, `VIA_DIAM = 0.50 mm` / `0.30 mm` drill.
   - **Hard-fixed before PathFinder:**
     - Fine-pitch fanouts (`U1`, `U10`, `U11`, `U7`, `U9`, `U5`, `U2`, `J2`).
     - Critical high-speed/clock/SWD pairs (`critical_first`: 14 nets at `0.18 mm`).
     - Tier 0 `0.65 mm` power trunk backbones (`TRUNK_NETS` with `VIN_RAW` added alongside `VIN`, `LDO_5V`, `VBUS`, `VBUS_FUSED`, `HUB_VCC5`, `+5V_LOCAL`, `+5V_STACK`, `+5V`).
     - 4 `LOW_CURRENT_RAILS` (`+3V3`, `VCCA`, `HUB_3V3`, `HUB_1V8` at `0.35 mm`).
   - **PathFinder 4-connected A\* (`max_iter = 60`, stall after 15 consecutive non-improving iterations or `> 0` overloads at iter 60):**
     - Route the 96 remaining signal nets (`0.18 mm`) + all Tier 2a low-current trunk taps (`0.20 mm`).
     - Use monotonic history penalty + escalating present-sharing cost; rip up only nets touching overloaded resources after the initial pass.
   - **Uniform occupancy & SMD clearance margins:**
     - 4-connected tracks collide on same + 4-adjacent cells (`|dx| + |dy| <= 1`).
     - Track-to-via collides in a `3×3` block (`|dx| <= 1, |dy| <= 1`).
     - Via-to-via collides for `dx² + dy² <= 5`.
     - Raise non-fanned SMD `mark_pad_box` margin from `0.14 mm` to **`0.24 mm`** (`CLEARANCE 0.14 + tap_width/2 0.10`) and raise `mark_smd_via_block` from `0.20 mm` to **`0.32 mm`**.

4. **`_verify_power_trunks()` Fail-the-Build Enforcement & Spec Fixes:**
   - Check the returned error list from `ptc.verify_trunk_specs(...)` and `raise RuntimeError(...)` when non-empty.
   - Fix the 3 mismatched specs:
     - Add **`VIN_RAW`** (`J4.1` → `D1.2`, `tht_points=[J4.1]`) and fix **`VIN`** (`D1.1` → `C13.1` → `U3.3`).
     - Fix **`VBUS_FUSED`** to check `F1.2` → `R29.1` → `U7.6` (remove `U8.5`).
     - Fix **`+5V`** to check `C9.1` → `C34.1` → `C35.1` → `FB1.1` (plus `U9` via `stub_endpoints`).

5. **`_annotate_silkscreen()` Bug Fixes:**
   - Fix `place_silk_dot` kwargs (`targets=` / `max_search=`).
   - Replace `max_radius=8.0` with tether bounds (`<= 3.5 mm` SMD / `<= 6.0 mm` THT).
   - Move `add_standard_fab_notes` below the bottom tab (`y ≈ 109.5 mm`).

### Runtime Fog Autonomy & Escalation Protocol

- **Hard-locked (never move without human approval):** `Edge.Cuts`, `MH1–MH4`, `H701`, `H702`, top-edge `J4`/`J2`/`J1`, bottom-tab `SW701`/`SW703`/`SW2`/`SW3`.
- **Tier 1 autonomous nudge (first response to routing stall or silkscreen crowding):** Local adjustments to `R*`, `C*`, `D1–D5`, `F1`, `FB1`, `TP1–TP6`, `J3`, or `FID1–FID4` preserving `F.Cu`-only SMT, 0 courtyard overlaps, and `>= 2.5 mm` passive label corridors.
- **Tier 2 autonomous nudge (only if Tier 1 still stalls):** Shift non-mechanical ICs (`U1`–`U11`) or `Y1`/`Y2` (keeping tight to oscillator pins) by up to **`<= ±5.0 mm`**, keeping `U10`/`U11` oriented toward `H702`/`H701`.
- **Silkscreen contingency:** Fix `_annotate_silkscreen()` first; introduce `M7-Rebuild/silk_layout.json` only if procedural silkscreen still fails `silk_annotator.py --inspect` (if introduced, note it in hand-off so Session 2 keeps `pcb-regen-silk` in `Makefile`).
- **Hard-stop & escalate mid-session immediately if:** congestion persists after Tier 2, or resolving it would require moving a hard-locked part, relaxing clearances/widths below `0.14 mm` / `0.18 mm` (`0.16 mm` fanouts), or breaking 2-layer / single-sided `F.Cu` SMT.

### Verification Commands & Acceptance Gates

Run from `M7-Rebuild/` (or with `-C M7-Rebuild`):
1. `/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 M7-Rebuild/bravo_m7_pcb.py` → 100% net completion, 0 `_verify_power_trunks()` errors.
2. `kicad-cli pcb drc --severity-all --refill-zones --schematic-parity --format json -o /tmp/m7_drc.json M7-Rebuild/bravo_m7.kicad_pcb` → `violations=0`, `unconnected_items=0`, `schematic_parity=0` (no waivers).
3. `/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 .agents/skills/kicad-silkscreen-markup/scripts/silk_annotator.py --inspect M7-Rebuild/bravo_m7.kicad_pcb` → `RESULT: PASS` (100% coverage, 0 overlaps/keepouts/OOB/QR hits/tether drift/split pairs).
4. `ruff check --target-version py39 M7-Rebuild/bravo_m7_pcb.py && ruff format --check M7-Rebuild/bravo_m7_pcb.py` → clean.
5. Render `M7-Rebuild/docs/images/{top-populated,top-unpopulated,bottom}.png` via `kicad-cli pcb render` (applying **only** the `J2` USB-C STEP substitute `USB_C_Receptacle_HCTL_HC-TYPE-C-16P-01A.step` → `USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal.step` on `top-populated.png`, and `no3d` on `top-unpopulated.png` and `bottom.png`).
6. Optional `analyze_pcb.py` sanity check (`routing_complete: true`, `unrouted_net_count: 0`, `0` errors, `0` `VP-001`).

### Milestone Commit & Mandatory HITL Pause

- Commit locally on `main` (e.g., `feat(m7): implement PathFinder PCB layout, routing, silkscreen, and 3D renders`), reporting any Tier 1/2 placement or `silk_layout.json` deltas.
- **STOP and hand back to the user for visual inspection of `M7-Rebuild/docs/images/{top-populated,top-unpopulated,bottom}.png`** before Session 2 runs.

---

## Session 2 — Step 5: Manufacturing Tooling, `Makefile`, Tests, `production/` & `M7-Rebuild/README.md`

- **Prerequisite:** Human visual sign-off on Session 1's 3D renders.
- **Governing Decisions:** [Verify JLCPCB/EasyEDA Pin-1 rotations and centroid offsets for new M7 LCSC parts](https://github.com/domesticmouse/Bravo/issues/2) & [Decide M7 manufacturing package, 3D render pipeline, and git/release boundary](https://github.com/domesticmouse/Bravo/issues/5)
- **Skills to Consult:** `jlcpcb`, `lcsc`, `bom`

### Required Engineering Changes

1. **`M7-Rebuild/export_jlcpcb_cpl.py`:**
   - Add the 5 verified M7 `LCSC_CORRECTIONS`:
     - `C7434411` (`U1`, `PY32F071R1BU6TR`): **`(270.0, 0.0, 0.0)`** *(fixes `TODO.md`'s `0.0°`)*
     - `C128577` (`U10`, `U11`, `MCP23S17T-E/SS`): **`(270.0, 0.0, 0.0)`**
     - `C192893` (`U4`, `SL2.1A`): **`(270.0, 0.0, 0.0)`**
     - `C2977777` (`U8`, `CH340N`): **`(270.0, 0.0, 0.0)`**
     - `C368730` (`Y2`, `K3A120002010`): **`(0.0, 0.0, 0.0)`**
   - Keep all 13 active M7 entries (including `C2894897` `J2` at `(0.0, 0.0, -1.335)`).
   - Prune the 6 unused R3-only entries (`C7434410`, `C15127`, `C347223`, `C6187`, `C8020`, `C129568`).
   - **Remove `ROTATION_OFFSETS` fallback** and **fail hard** if any footprint outside symmetric 2-pin passives (`R_*`, `C_*`, `L_*`, `Fuse_*`) is missing from `LCSC_CORRECTIONS`.
   - Retain `F.Cu`-only enforcement (fail on `Bottom` rows unless `--allow-back`), 1:1 BOM/CPL parity, and print a pre-order JLCPCB 3D preview reminder naming `C7434411`, `C128577`, `C192893`, `C2977777`, `C368730`.

2. **`M7-Rebuild/Makefile`:**
   - Set `BOARD := bravo_m7`, `ARCHIVE := $(OUT_DIR)/Bravo_M7_gerbers.zip`, `SILK_SCRIPT := ../.agents/skills/kicad-silkscreen-markup/scripts/silk_annotator.py`, `KICAD_PYTHON ?= /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3` (used by `pcb` and `silk`), `XDG_DATA_HOME ?= /tmp/xdg_data`, `test` → `$(PYTHON) -m unittest -v test_m7_tooling.py`.
   - Add `lint` target running `ruff check` + `ruff format --check` (`--target-version py39` on `bravo_m7_pcb.py`).
   - Remove dead targets `sync`, `sync-diff`, `sync-pcb` (and `pcb-regen-silk` unless Session 1 introduced `silk_layout.json`).
   - Canonical single render directory `M7-Rebuild/docs/images/` (`renders: images` also exports `bravo_m7.pdf`; remove `analysis/` copies); drop QFN-48 `sed` substitution from `top-populated.png` (keep only `J2` USB-C STEP substitute) and keep `no3d` on `top-unpopulated.png` and `bottom.png`.

3. **`M7-Rebuild/test_m7_tooling.py`:**
   - Pure-Python `unittest` suite (no `pcbnew` dependency; parses `bravo_m7.kicad_pcb` S-expressions directly) covering:
     1. `export_jlcpcb_cpl.py` unit/policy tests (5 new M7 LCSC codes + `C2894897`, fail on unmapped non-passive, fail on `Bottom` SMT without `--allow-back`, fail on BOM/CPL mismatch).
     2. `power_trunk_check.py` unit tests (continuity pass/fail, undersized track/via, `stub_endpoints`, `tht_points`, `LowCurrentSpec`).
     3. BOM/netlist/`production/` parity (`0 PWR_FLAG`, USB-side C `< 10.0 µF`, `jlcpcb_bom.csv` excludes DNP & Manual THT `J1`/`J3`/`J4`/`H701`/`H702`, `production/bom.csv` vs `production/cpl.csv` strict `82/82` parity, 100% `Top`).
     4. Live `bravo_m7.kicad_pcb` mechanical & fab invariants (`139.70 × 104.14 mm` envelope = `139.70 × 91.44 mm` stack + centered `64.00 × 12.70 mm` tab, `MH1–MH4`, `H701`/`H702`, top-edge `J4`/`J2`/`J1`, 4 switches inside tab, `F.Cu`-only SMT, `B.SilkS` `5×5 mm` QR + repo URL).
   - Fail loudly (do not skip) if `bravo_m7.kicad_pcb` or `production/{bom,cpl}.csv` are missing.

4. **`M7-Rebuild/README.md` & Gitignore Hygiene:**
   - Document JLCPCB 2-layer 1.6 mm FR-4, single-sided Top (`F.Cu`) **Standard PCBA** settings, the 4 `production/` upload files, Manual THT BOM table (`J1`, `J3`, `J4`, `H701`, `H702`), pre-order JLCPCB 3D SMT preview sign-off checklist linking `docs/research/m7-lcsc-cpl-rotations.md`, and `docs/images/` renders.
   - Update `.gitignore` to ignore `M7-Rebuild/production/gerbers/`, `M7-Rebuild/production/*.json`, `*.erc`, `*.log`, `.ruff_cache/`, and run `git rm M7-Rebuild/bravo_m7.erc M7-Rebuild/bravo_m7.log`.

### Verification Gates & Milestone Commit

- Run `make -C M7-Rebuild production check test renders lint` → exit 0, strict `82/82` `Top`-only parity, 4 files in `M7-Rebuild/production/` (`Bravo_M7_gerbers.zip`, `bom.csv`, `cpl.csv`, `netlist.ipc`).
- Commit locally on `main` (e.g., `feat(m7): add manufacturing tooling, tests, production package, and README`).

---

## Session 3 — Step 6A: `bravo_m7` Core BSP, `BravoM7.h`, Shared Sketch Parity & Static/Netlist Tooling

- **Governing Decisions:** [Verify PY32F071R1B6 QFN-64 HAL pin-mux and dual-MCP23S17 SPI2 boot contract](https://github.com/domesticmouse/Bravo/issues/3), [Design bravo_m7 BSP pin map, virtual MCP23S17 API, and BravoM7.h contract](https://github.com/domesticmouse/Bravo/issues/6), and core/shared-sketch rules from [Define porting rules for the 10 Bravo sketches, verification matrix, and software docs](https://github.com/domesticmouse/Bravo/issues/7).

### Required Engineering Changes (`M7-Rebuild/software/`)

1. **Variant & Board Manifests:**
   - `hardware/micropetal/py32/variants/bravo_m7/pins_arduino.h`:
     - `NUM_NATIVE_PINS = 45` (`0..44`: `0..10` `GPIOB`, `11..22` `GPIOA`, `23..38` `GPIOC`, `39..44` `GPIOF` — omitting `PA11/12` USB, `PA13/14` SWD, `PB5..9` NC, `PF0/1` HSE, `PF2` NRST, `PF8` BOOT0).
     - `NUM_DIGITAL_PINS = 77` (`45..52` `U10` `GPA0..7` = `A0..7`, `53..60` `U10` `GPB0..7` = `B0..7`, `61..68` `U11` `GPA0..7` = `ADD0..7`, `69..76` `U11` `GPB0..7` = `ADD8..15`).
     - `NUM_ANALOG_INPUTS = 0`, `digitalPinHasPWM(p)` false, `LED_BUILTIN = 44` (`PF9`, `LED_ON = LOW`, `LED_OFF = HIGH`), `BUTTON_BUILTIN = 43` (`PF7` / `SW701`), `#define BUTTON_ACTIVE_HIGH 1`.
     - Omit bare `A0..A7`, `SDA`/`SCL`, `SS`/`MOSI`/`MISO`/`SCK`; expose core-internal `BRAVO_PIN_MCP_*` indices.
   - `hardware/micropetal/py32/variants/bravo_m7/linker.ld`: copy as regular file (not symlink) from `micropetal_uno_r3/linker.ld` (`128K` Flash / `16K` SRAM, update header comment to `PY32F071R1BU6`).
   - `hardware/micropetal/py32/boards.txt` (`bravo_m7`: `72mhz` default, `48mhz`, `24mhz`, `8mhz` clock menu, `HSE=24000000`, `131072`/`16384`, `puyaisp`/`usb`) & `platform/boards/bravo_m7.json`.

2. **Core Driver & Clock/HAL Updates (`hardware/micropetal/py32/cores/micropetal/`):**
   - `board.h`: `NUM_NATIVE_PINS` default fallback (`NUM_DIGITAL_PINS`), `boardPins[NUM_NATIVE_PINS]`, declare `bravoMcpSetPortDir/WritePort/ReadPort` (8-bit), `bravoMcpSetPortDir16/WritePort16/ReadPort16` (16-bit), and `bravoMcpHealthy()` under `#ifdef ARDUINO_BRAVO_M7`.
   - `py32f07x_hal_conf.h:80`: fallback `HSE_VALUE = 24000000` for `defined(ARDUINO_MICROPETAL_UNO_R3) || defined(ARDUINO_BRAVO_M7)`.
   - `wiring.cpp`:
     - Preserve `#ifdef ARDUINO_MICROPETAL_UNO_R3` blocks for R1/R3 compatibility & `check_hardware_mapping.py`.
     - Add `__HAL_RCC_GPIOF_CLK_ENABLE()` in `init()`; enable `SystemClock_Config()` for R3 `||` M7.
     - Add 45-pin `boardPins[]` and `#ifdef ARDUINO_BRAVO_M7` `initVariant()`: pre-drive `PB12`/`PB10`/`PB11` `HIGH` → pulse `PB11` (`MCP_NRST`) `LOW` `20 µs`, `HIGH` + `100 µs` settle → `SPI2` (`GPIO_AF0_SPI2`) Master Mode 0 (`SPI_NSS_SOFT`) with adaptive prescaler `<= 10 MHz` (`9/6/6/4 MHz` at `72/48/24/8 MHz`) → write `IOCON (0x0A) = 0x08` via `0x40` to both `U10` (`PB12`) and `U11` (`PB10`) waiting for `!(SPI2->SR & SPI_SR_BSY)` + `>= 1 µs` `/CS` high gap → verify readback `0x41`/`0x43` → set `bravoMcpHealthy()` and shadows (`iodir=0xFF`, `gppu=0x00`, `olat=0x00`).
     - Transparent `pinMode`/`digitalWrite`/`digitalRead` (`45..76`, write-on-change shadows, live `GPIOA`/`GPIOB` reads, `INPUT_PULLDOWN`→`INPUT` and `OUTPUT_OPENDRAIN`→`OUTPUT` safe degradation), no-op `boardAlternate`/`attachInterrupt`/`detachInterrupt`/`tone` on `p >= NUM_NATIVE_PINS`, `GPIO_SPEED_FREQ_LOW` for `PC13–PC15` (`TO`, `TI`, `#HI`).
     - Raise `tone()` upper clamp from `20000U` to `50000U` under `#ifdef ARDUINO_BRAVO_M7` (keeping R1/R3 at `20000U`).
     - Guard Uno-only `pwmPins[]`, `detachOutput()`, `analogRead()`, and `analogWrite()` DAC/PWM branches under `#ifndef ARDUINO_BRAVO_M7`.

3. **`BravoM7` Library (`hardware/micropetal/py32/libraries/BravoM7/`):**
   - `library.properties` (`architectures=py32`) + `src/BravoM7.h`: strictly clean `BRAVO_*` `constexpr uint8_t` constants + arrays (`BRAVO_BUS[8]`, `BRAVO_ADD[16]`, `BRAVO_A[8]`, `BRAVO_B[8]`, no bare `A0..A7`/`B0..B7`/`_UPPER` macros), open-drain `#RST` helpers (`bravoReleaseReset()`, `bravoAssertReset()`, `bravoPulseReset()`), `bravoResetPins()`, clock helpers (`bravoPulseClock()`, `bravoPulseClockUs()`), port-backed bus/register helpers (`bravoSet*Input/Output`, `bravoWrite*`, `bravoRead*`), and `bravoMcpHealthy()`.

4. **Shared Sketch Parity & `check_hardware_mapping.py --rev bravo_m7`:**
   - Update `ClockCheck.ino` (`|| defined(ARDUINO_BRAVO_M7)`), `Button.ino` (`#ifdef BUTTON_ACTIVE_HIGH`), keeping byte-identical mirrors in `libraries/MicroPetal/examples/`.
   - Update `tests/CompileSmoke/CompileSmoke.ino`, `tests/platformio/src/main.cpp`, and add `[env:bravo_m7]` to `examples/platformio/platformio.ini` & `tests/platformio/platformio.ini`.
   - Update `software/tools/check_hardware_mapping.py` (`--rev {r3, r1, bravo_m7}`, `_parse_pins()` `GPIO([ABCF])`, all 45 `U1` + 16 `U10` + 16 `U11` + `Y1`/`Y2`/`SW*` XML netlist assertions, `BravoM7.h`, `boards.txt` ↔ `bravo_m7.json`, `MicroPetal` 7-example mirror checks; add the 10-sketch `BravoM7` mirror check in Session 4 so Session 3 passes cleanly).

### Verification Gates & Milestone Commit

- Export XML netlist: `kicad-cli sch export netlist --format kicadxml -o /tmp/bravo_m7_netlist.xml M7-Rebuild/bravo_m7.kicad_sch`.
- Run `python3 M7-Rebuild/software/tools/check_hardware_mapping.py --rev bravo_m7 --netlist /tmp/bravo_m7_netlist.xml` (and verify `--rev r3` / `--rev r1` still pass).
- Compile `Blink`, `Button`, `ClockCheck` (`72`/`48`/`24`/`8 MHz`), and `CompileSmoke` across `bravo_m7`, `micropetal_uno_r3`, and `micropetal_uno` with `arduino-cli compile --warnings all` (0 warnings).
- Commit locally on `main` (e.g., `feat(m7-bsp): add bravo_m7 variant, virtual MCP23S17 driver, BravoM7.h, and hardware mapping checks`).

---

## Session 4 — Step 6B: 10 Ported `Bravo_*` Sketches, Dual Mirrors, `verify.py --skip-pio` & `software/` Docs

- **Governing Decision:** [Define porting rules for the 10 Bravo sketches, verification matrix, and software docs](https://github.com/domesticmouse/Bravo/issues/7)

### Required Engineering Changes

1. **10 Ported Bravo Sketches (`software/examples/Bravo_<Name>/Bravo_<Name>.ino` ↔ `libraries/BravoM7/examples/Bravo_<Name>/Bravo_<Name>.ino`):**
   - Port all 10 normalized sketches from `Bravo-V1.0/Arduino Sketches/` (excluding `Part10_Flash_Programmer`):
     - `Bravo_Base`, `Bravo_Part3_LED_Board`, `Bravo_Part5_Program_Counter`, `Bravo_Part6_Registers`, `Bravo_Part7_ALU`, `Bravo_Part8_Memory_RAM`, `Bravo_Part9_Memory_Flash`, `Bravo_Part11_UART_TX`, `Bravo_Part12_UART_RX`, `Bravo_Part13_Control_Logic`.
   - Maintain byte-identical regular-file mirrors in `libraries/BravoM7/examples/`; keep `Bravo_Part13_Control_Logic/` strictly `.ino`-only (referencing `Bravo-V1.0/Arduino Sketches/Part13_Control_Logic/` for `Control_logic_test.py`, `Microcode.txt`, `Microcode-Example-Sheet.xlsx`, `prom.exe`).
   - Refactor onto `<BravoM7.h>`, apply all common `-Wall -Wextra` fixes (`output[24]` + `snprintf` in `Part6`, `void serial_print_binary`, `uint16_t`/`uint32_t` loop types, 0 warnings under `--warnings all`), and apply all 7 documented V1.0 hardware-hazard/functional/72 MHz timing fixes (per [issue #7 resolution](https://github.com/domesticmouse/Bravo/issues/7#issuecomment-7580079813)).

2. **`check_hardware_mapping.py` & `verify.py` Completion:**
   - Enable the 10-sketch `BravoM7` byte-identical mirror check and `.ino`-only `Bravo_Part13_Control_Logic/` check in `check_hardware_mapping.py`.
   - Update `software/tools/verify.py`:
     - Per-board partition (`bravo_m7`: 10 `Bravo_*` + `Blink`, `Button`, `ClockCheck`, `CompileSmoke` + `ClockCheck` at `48`/`24`/`8 MHz`; `micropetal_uno_r3`/`micropetal_uno`: 7 generic examples + `CompileSmoke` + `r3` clock menu `72`/`24`/`8 MHz`).
     - `--skip-pio` (records `"skipped"` in `results.json`; clean error without `--skip-pio` if `pio` missing), auto-detect `../bravo_m7.kicad_sch` → `--rev bravo_m7`, auto-detect Homebrew `arm-none-eabi-g++` + `--compiler-path`.

3. **Software Documentation (`M7-Rebuild/software/`):**
   - `docs/PINOUT.md`: add `Bravo M7` (`bravo_m7`) column to `## Board variants`, full `## Bravo M7 pinout (0–76)` table + electrical notes, clock menu/adaptive `SPI2`, and virtual `MCP23S17` / `BravoM7.h` / `tone(8–50,000 Hz)` semantics.
   - `README.md`: overview covering Bravo M7 alongside Uno R3/R1, `BravoM7` library, 10 ported `Bravo_*` sketches + V1.0 fixes + `Part13` companion asset pointer, `check_hardware_mapping.py --rev bravo_m7`, and `verify.py --skip-pio`.
   - `docs/VERIFICATION.md`: record full `bravo_m7` + R3/R1 matrix and actual compiled Flash/RAM footprints.
   - `AGENTS.md`: add `PY32F071R1BU6TR`, `../bravo_m7.kicad_sch`, and `--skip-pio`.
   - `docs/{ARDUINO-START,PLATFORMIO-START,SCHEMATIC-ANALYSIS}.md`: brief top callout pointing Bravo M7 readers to `M7-Rebuild/README.md` and `software/docs/PINOUT.md`.

### Verification Gates & Milestone Commit

- `python3 M7-Rebuild/software/tools/verify.py --skip-pio` → 100% pass, 0 compiler warnings.
- `ruff check M7-Rebuild/software/tools/*.py && ruff format --check M7-Rebuild/software/tools/*.py` → clean.
- Commit locally on `main` (e.g., `feat(m7-fw): port 10 Bravo sketches, update verify.py matrix, and document software`).

---

## Session 5 — Step 7: Final Repo-Wide Verification, Cleanup & Release Commit

- **Governing Decisions:** [Manufacturing & git boundary](https://github.com/domesticmouse/Bravo/issues/5), [Sketch porting & verification matrix](https://github.com/domesticmouse/Bravo/issues/7)

### Required Actions & Verification Gates

1. Run repo-wide `ruff check` and `ruff format --check` (`--target-version py39` on `M7-Rebuild/bravo_m7_pcb.py`).
2. Run `make -C M7-Rebuild rebuild check test renders lint` → exit 0.
3. Run `python3 M7-Rebuild/software/tools/verify.py --skip-pio` → exit 0.
4. Retire `M7-Rebuild/TODO.md`: `git rm M7-Rebuild/TODO.md`.
5. Add a concise **`## Bravo M7 Rebuild`** section to root `README.md` linking to [`M7-Rebuild/README.md`](../../M7-Rebuild/README.md) and [`M7-Rebuild/software/README.md`](../../M7-Rebuild/software/README.md).
6. Verify `git diff -- Bravo-V1.0` and `git status -- Bravo-V1.0` are completely empty.
7. Clean temporary files (`/tmp/d*.kicad_pcb`, `/tmp/erc_*.json`, `/tmp/bravo_m7_netlist.xml`, `/tmp/m7_drc.json`).
8. Make final local commit on `main` (e.g., `docs(m7): add Bravo M7 Rebuild overview and retire TODO.md`). **Do NOT run `git push`.**

### Post-Step 7 Human Pre-Order Gates (Outside Agent Sessions)

1. Review local commits on `main` and run `git push` manually when ready.
2. Upload `M7-Rebuild/production/Bravo_M7_gerbers.zip`, `M7-Rebuild/production/bom.csv`, and `M7-Rebuild/production/cpl.csv` to JLCPCB (2-layer 1.6 mm FR-4, single-sided Top (`F.Cu`) **Standard PCBA**).
3. Visually verify Pin-1 orientations in JLCPCB's 3D SMT assembly preview for **`C7434411`** (`U1`), **`C128577`** (`U10`, `U11`), **`C192893`** (`U4`), **`C2977777`** (`U8`), and **`C368730`** (`Y2`) (plus sanity check on `J2` and existing polarized parts) before placing the order.
