# Verification — Bravo M7, MicroPetal Uno R3 & R1

**37/37 active compile, hardware-mapping, and KiCad XML netlist checks pass** (`tools/verify.py --skip-pio`, **0** warnings in core/libraries/sketches; 6 PlatformIO checks cleanly skipped where `pio` is not installed). Physical Bravo M7 bench bring-up is pending first-article PCBA.

## Verification Matrix (`tools/verify.py --skip-pio`)

Host: macOS / Apple Silicon (`arduino-cli`, Homebrew `arm-none-eabi-g++`, KiCad 10 `kicad-cli`, Python 3).

| Check | Scope | Result |
|---|---|---|
| `pin-vector-map` | Bravo M7 (45 native + 32 `MCP23S17`), R3 (25-pin + `D8` PWM), R1 (24-pin), `BravoM7.h`, `boards.txt` ↔ `bravo_m7.json`, dual example mirrors (7 MicroPetal + 10 Bravo), `.ino`-only `Bravo_Part13_Control_Logic`, 32 F071 IRQ slots, and `../bravo_m7.kicad_sch` XML netlist (`--rev bravo_m7`) | PASS |
| Arduino Bravo M7 (`72 MHz` default) | 10 `Bravo_*` sketches + `Blink`, `Button`, `ClockCheck`, `CompileSmoke` (`--warnings all`) | 14/14 PASS |
| Arduino Bravo M7 `ClockCheck` clock menu | `48mhz` (`PLL ×2`), `24mhz` (`HSE` direct), `8mhz` (`HSI`) (`--warnings all`) | 3/3 PASS |
| Arduino MicroPetal Uno R3 (`48 MHz` default) | 7 generic examples + `CompileSmoke` (`--warnings all`) | 8/8 PASS |
| Arduino MicroPetal Uno R1 (`8 MHz` HSI) | 7 generic examples + `CompileSmoke` (`--warnings all`) | 8/8 PASS |
| Arduino MicroPetal Uno R3 `ClockCheck` clock menu | `72mhz`, `24mhz`, `8mhz` (`--warnings all`) | 3/3 PASS |
| PlatformIO (`examples/platformio`, `tests/platformio`) | `bravo_m7`, `micropetal_uno_r3`, `micropetal_uno` (`--skip-pio`) | 6/6 SKIP |

## Compiled Binary Footprints

Limits: `131,072` bytes Flash / `16,384` bytes static RAM (dynamic heap and stack not included in static RAM):

### Bravo M7 (`bravo_m7`, `72 MHz` default)

| Sketch | Flash (bytes) | Static RAM (bytes) |
|---|---:|---:|
| `Bravo_Base` | `7,904` | `556` |
| `Bravo_Part3_LED_Board` | `8,936` | `572` |
| `Bravo_Part5_Program_Counter` | `11,324` | `968` |
| `Bravo_Part6_Registers` | `11,224` | `968` |
| `Bravo_Part7_ALU` | `11,380` | `972` |
| `Bravo_Part8_Memory_RAM` | `8,396` | `556` |
| `Bravo_Part9_Memory_Flash` | `11,580` | `968` |
| `Bravo_Part11_UART_TX` | `7,080` | `324` |
| `Bravo_Part12_UART_RX` | `7,292` | `324` |
| `Bravo_Part13_Control_Logic` | `6,484` | `324` |
| `Blink` | `6,132` | `324` |
| `Button` | `6,216` | `324` |
| `ClockCheck` (`72` / `48` / `24` / `8 MHz`) | `8,656` / `8,652` / `8,644` / `6,544` | `556` |
| `CompileSmoke` | `9,128` | `572` |

### MicroPetal Uno R3 (`48 MHz`) & R1 (`8 MHz`)

- **Rev R3:** `Blink` `4,908` B Flash / `220` B RAM; `ClockCheck` `7,476` B Flash / `452` B RAM; `CompileSmoke` `36,812` B Flash / `1,460` B RAM.
- **Rev R1:** `Blink` `2,804` B Flash / `220` B RAM; `CompileSmoke` `34,696` B Flash / `1,460` B RAM.

## Reproduce

From `M7-Rebuild/software/` (or repo root):

```sh
python3 M7-Rebuild/software/tools/verify.py --skip-pio
```

Logs and `results.json` are written under `M7-Rebuild/software/build/verification/`. Standalone hardware-mapping check:

```sh
kicad-cli sch export netlist --format kicadxml -o /tmp/bravo_m7_netlist.xml M7-Rebuild/bravo_m7.kicad_sch
python3 M7-Rebuild/software/tools/check_hardware_mapping.py --rev bravo_m7 --netlist /tmp/bravo_m7_netlist.xml
```

Physical acceptance still requires recorded runtime and peripheral measurements on first-article hardware. Do not describe compile or flash-readback checks as complete hardware validation.
