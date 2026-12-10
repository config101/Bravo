# Verification — Rev R3 & Rev R1

**24/24 compile, mapping, and KiCad XML netlist checks pass** (`tools/verify.py`, **0** warnings in core/libraries/sketches). Physical Rev R1 USB-HID upload and readback of `Blink` were verified on 23 November 2026; **physical Rev R3 bench bring-up (including `ClockCheck` on `Y1` `24 MHz` HSE) is pending first-article PCBA** (see [the Rev R3 bring-up test plan](../../docs/BRINGUP-TEST-PLAN.md)).

## Current Rev R3 + Rev R1 compile & netlist checks

Host: macOS / Apple Silicon (`tools/.venv` with PlatformIO 6.1.19, `puyaisp` 1.6.0, GCC Arm 12.3.1, KiCad 10 `kicad-cli`, and Arduino CLI).

| Check | Scope | Result |
|---|---|---|
| `pin-vector-map` | R1 (24-pin) & R3 (25-pin + `D8` PWM) core/variants, mirrored examples, 32 F071 IRQ slots, and `../micropetal_uno_r3.kicad_sch` XML netlist (`--rev r3`) | PASS |
| Arduino Rev R3 (`48 MHz` default) | `AnalogSerial`, `Blink`, `Button`, `ClockCheck`, `Fade`, `I2CScanner`, `SPILoopback`, `CompileSmoke` (`--warnings all`) | 8/8 PASS |
| Arduino Rev R1 (`8 MHz` HSI) | `AnalogSerial`, `Blink`, `Button`, `ClockCheck`, `Fade`, `I2CScanner`, `SPILoopback`, `CompileSmoke` (`--warnings all`) | 8/8 PASS |
| Arduino Rev R3 `ClockCheck` clock menu | `72mhz` (`PLL ×3`), `24mhz` (`HSE` direct), `8mhz` (`HSI`) (`--warnings all`) | 3/3 PASS |
| PlatformIO (`examples/platformio`, `tests/platformio`) | `micropetal_uno_r3` and `micropetal_uno` (`Blink` + `CompileSmoke`) | 4/4 PASS |
| `scripts/hw-test.sh --dry-run` | Default `micropetal_uno_r3` (`SW3`/`SW2`, `Blink`, `Button`, `ClockCheck`) and `--board micropetal_uno` | PASS |

`CompileSmoke` exercises linkage for `UART` `Print`/`Stream`/`String` (including floating-point `String`), `ADC`, `DAC`, `PWM` (including freed `D8` on Rev R3), `Wire` repeated `START` calls, `SPI`, GPIO interrupts, `tone`, `random`, and compile-time `static_assert` checks for `NUM_DIGITAL_PINS`, `BUTTON_BUILTIN`, and `digitalPinHasPWM(8)`. It is **not** a safe first-run sketch for board bring-up.

Binary footprints (limits: `131,072` bytes flash / `16,384` bytes static RAM; dynamic heap and stack are not included in static RAM):

- **Rev R3 (`48 MHz` HSE × `PLL ×2`):** `Blink` **4,908 bytes flash** / **220 bytes RAM**; `ClockCheck` **7,500 bytes flash** / **452 bytes RAM**; `CompileSmoke` **36,876 bytes flash** / **1,460 bytes RAM**.
- **Rev R1 (`8 MHz` HSI):** `Blink` **2,788 bytes flash** / **220 bytes RAM**; `CompileSmoke` **34,724 bytes flash** / **1,460 bytes RAM**.

## Historical Rev R1 fresh-user install & hardware check — 23–24 November 2026

Prior to Rev R3 promotion, the Rev R1 release ZIP (`micropetal_uno`) was extracted to an empty folder and installed per the beginner guides (`tools/install.py --sketchbook <empty sketchbook>`, `--no-arduino`, then rerun `--sketchbook`), with a private PlatformIO core and Arduino CLI 1.1.1 (macOS, Apple Silicon):

- **Installer & upload recipes:** Pinned toolchain, PlatformIO 6.1.19, and `puyaisp` 1.6.0 installed into `tools/.venv`; reruns preserved prior installs under `micropetal-backups`. Both `arduino-cli upload` (no serial port) and `pio run -t upload` invoked `puyaisp -t hid -f <build>.bin`.
- **Rev R1 hardware flash/readback (23 Nov 2026):** `Blink` (`2,788` bytes flash / `220` bytes RAM, SHA-256 `c7fb1461…a29d`) was written and readback-verified via `puyaisp -t hid` on one F071 Rev R1 board.
- **Pending physical coverage:** GUI Upload clicking, Windows/Linux host installs, timing/analog measurements, and all Rev R3 electrical/HSE bring-up gates remain pending on hardware (`scripts/hw-test.sh` automates the Arduino + PlatformIO + `Button` + Rev R3 `ClockCheck` upload sequence and restores the prior flash image afterward).

## Reproduce

1. Install the package into an isolated test sketchbook so your personal Arduino IDE settings stay untouched:

```sh
python3 tools/install.py --sketchbook /path/to/test-sketchbook
```

2. Create a temporary `arduino-cli.yaml` pointing `directories.user` at `/path/to/test-sketchbook`, then run the full suite from `software/` (`verify.py` auto-detects `arduino-cli` and auto-exports `../micropetal_uno_r3.kicad_sch` via `kicad-cli` when `--netlist` is omitted):

```sh
python3 tools/verify.py --config-file /path/to/test-config.yaml --pio tools/.venv/bin/pio
```

Logs and `results.json` are written under `build/verification`.

3. To export the Rev R3 KiCad XML netlist and run the mapping check standalone from `software/`:

```sh
kicad-cli sch export netlist --format kicadxml --output /tmp/micropetal_r3.net.xml ../micropetal_uno_r3.kicad_sch
python3 tools/check_hardware_mapping.py --netlist /tmp/micropetal_r3.net.xml
```

`check_hardware_mapping.py` defaults to `--rev r3` (pass `--rev r1` for legacy Rev R1 XML netlists). Without `--netlist`, it validates both R1/R3 core tables, variants, mirrored examples, and the 32 F071 peripheral IRQ vectors; portable release archives omit CAD files.

Physical acceptance still requires recorded runtime and peripheral measurements on first-article hardware. Do not describe compile or flash-readback checks as complete hardware validation.
