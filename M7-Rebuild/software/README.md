# Bravo M7 & MicroPetal Uno — Arduino + PlatformIO

ArduinoCore-API + Puya F07x HAL board support for the **Bravo M7 Controller** (`bravo_m7`, Puya `PY32F071R1BU6TR` QFN-64) alongside **MicroPetal Uno Rev R3** (`micropetal_uno_r3`) and legacy **Rev R1** (`micropetal_uno`, `PY32F071C1BU6` QFN-48). All three share the same `128 KB` Flash / `16 KB` SRAM die family and factory USB-HID ROM-ISP loader (`0x08000000`, no custom bootloader).

- **Bravo M7 Controller (`bravo_m7`):** `PY32F071R1BU6TR` (QFN-64, `+5V` native), `24 MHz` HSE crystal (`Y1`) defaulting to **`72 MHz` (`24 MHz` HSE × `PLL ×3`)** with `72` / `48` / `24` / `8 MHz` clock menu and graceful `8 MHz` HSI fallback, 46 native MCU pins (`0–45`, including `PB8` / `BRAVO_PIN_LED_NOE` = `45` with `1.000 kHz` `TIM16_CH1` hardware PWM to `RH.21` `LED_NOE`) + 32 transparent virtual `MCP23S17` `SPI2` expander pins (`46–77`, `U10` `A0..7`/`B0..7` + `U11` `ADD0..15`), integrated `SL2.1A` USB hub + `CH340N` USB-UART on `USART3`, and bundled **`BravoM7`** library (`#include <BravoM7.h>`). See the [Bravo M7 hardware README](../README.md).
- **MicroPetal Uno Rev R3 (`micropetal_uno_r3`) & Rev R1 (`micropetal_uno`):** Preserved intact for Uno R3 form-factor boards (`48 MHz` default on R3, `8 MHz` HSI on R1).

## `BravoM7` Library & 10 Ported Bravo Sketches

Bundled at `hardware/micropetal/py32/libraries/BravoM7/` (`src/BravoM7.h`), exposing canonical `BRAVO_*` `constexpr uint8_t` constants (`0–77`), open-drain `#RST` helpers (`bravoReleaseReset()`, `bravoAssertReset()`, `bravoPulseReset()`), M6 hardware PWM dimmer helpers (`bravoSetLedBrightness(percent)` / `BravoM7::setLedBrightness(percent)` and `bravoReleaseLedDimmer()` / `BravoM7::releaseLedDimmer()` on `BRAVO_PIN_LED_NOE` / `PB8`, Hi-Z by default so M6 stays 100% ON), `bravoResetPins()`, clock helpers (`bravoPulseClock()`, `bravoPulseClockUs()`), and shadow-coherent fast port helpers (`bravoSet*Input/Output()`, `bravoWrite*()`, `bravoRead*()`, `bravoMcpHealthy()`).

All 10 Bravo test sketches (excluding `Part10_Flash_Programmer`) are ported from `Bravo-V1.0/Arduino Sketches/` and mirrored byte-identically between `examples/Bravo_<Name>/` and `hardware/micropetal/py32/libraries/BravoM7/examples/Bravo_<Name>/`:

| Sketch | Key V1.0 Fixes Applied |
| :--- | :--- |
| `Bravo_Base` | Safe `bravoResetPins()` (eliminates `#define B1 A0`, missing `B0`, active-low glitches, push-pull `#RST`) |
| `Bravo_Part3_LED_Board` | Releases each tested pin group (`A`, `B`, `BUS`, `FL*`, `ADD`) to `INPUT`; edge-detects/debounces `SW701`/`SW703` at `72 MHz` |
| `Bravo_Part5_Program_Counter` | Open-drain `bravoPulseReset()`; `1 µs` `tOE` settle after `HI`/`#HI` toggle; clean unsigned types |
| `Bravo_Part6_Registers` | Fixes 1-byte stack overflow (`output[16]` → `output[24]` + `snprintf`) |
| `Bravo_Part7_ALU` | Releases `BUS` to `INPUT` before `#EO` LOW (no MCU-vs-ALU contention); clocks `#EOFI` before `read_flags()` |
| `Bravo_Part8_Memory_RAM` | Asserts `BRAVO_NHI = LOW` with `BRAVO_HI = HIGH` in `reset_MAR()`; `1 µs` `tOE` settle; `uint32_t` loop counters (no `32768+` wrap) |
| `Bravo_Part9_Memory_Flash` | Fixes 6th sector-erase address from `absolute_sector_id` to `first_memory_address`; `reset_MAR()` `#HI` fix; `1 µs` `tOE` settle |
| `Bravo_Part11_UART_TX` | Uses `bravo_m7`'s `50 kHz` `tone()` cap so `tone(BRAVO_CLK_OUT, 38400)` generates `38.46 kHz` (`+0.16%`) |
| `Bravo_Part12_UART_RX` | Deasserts `TO` before `#BO` LOW (no UART-RX vs. Reg-B contention); re-confirms `CLK_OUT` output after `noTone()`; `bravoPulseClockUs(100, 100)` |
| `Bravo_Part13_Control_Logic` | Keeps all 16 control lines `INPUT` (never contends with Control Logic ROMs), drives only `CLK_OUT` |

> **Part 13 Companion Assets:** `Bravo_Part13_Control_Logic/` is kept strictly `.ino`-only. The desktop helper files (`Control_logic_test.py`, `Microcode.txt`, `Microcode-Example-Sheet.xlsx`, `prom.exe`) remain in `Bravo-V1.0/Arduino Sketches/Part13_Control_Logic/`.

## Verification Commands

```sh
# Export Bravo M7 XML netlist and verify hardware/BSP/manifest/mirror mapping
kicad-cli sch export netlist --format kicadxml -o /tmp/bravo_m7_netlist.xml ../bravo_m7.kicad_sch
python3 tools/check_hardware_mapping.py --rev bravo_m7 --netlist /tmp/bravo_m7_netlist.xml

# Run full Arduino CLI verification matrix across bravo_m7, micropetal_uno_r3, and micropetal_uno
python3 tools/verify.py --skip-pio
```

## Documentation

- [Pinout and implemented API](docs/PINOUT.md)
- [Verification results](docs/VERIFICATION.md)
- [Arduino IDE beginner guide (Uno R1/R3)](docs/ARDUINO-START.md)
- [PlatformIO beginner guide (Uno R1/R3)](docs/PLATFORMIO-START.md)
- [Schematic analysis and power selection (Uno R1/R3)](docs/SCHEMATIC-ANALYSIS.md)
- [Licenses and upstream sources](THIRD-PARTY.md)
