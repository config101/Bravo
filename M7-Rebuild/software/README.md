# MicroPetal Uno (Rev R3 & Rev R1) — Arduino + PlatformIO

Experimental **0.1.0** board support for the Puya `PY32F071C1BU6` (ARM Cortex-M0+, 128 KB flash / 16 KB SRAM) in the Arduino Uno R3 form factor.

- **MicroPetal Uno Rev R3 (`micropetal_uno_r3`, default):** Zero-jumper fixed `+5V` MCU architecture, `24 MHz` HSE crystal (`Y1`) defaulting to **`48 MHz` (`24 MHz` HSE × `PLL ×2`, USB-ready)** with a 4-option clock selector (`48` / `72` / `24` / `8 MHz`) and graceful `8 MHz` HSI fallback, dedicated `SW1` (`BTN`) on `PA8` (`BUTTON_BUILTIN = 24`), freed `D8` / `D9` / `D12` (including `D8` `TIM16_CH1` PWM), crisp `D2` user LED (`R9 = 2.2 kΩ`), `SW3` (`BOOT`) + `SW2` (`RST`) ROM-HID upload workflow, and recessed `5 V` `J1` SWD. See the [Rev R3 hardware overview](../README.md) and [first-article bench bring-up test plan](../docs/BRINGUP-TEST-PLAN.md).
- **MicroPetal Uno R1 (`micropetal_uno`, legacy):** Preserved unmodified (`8 MHz` internal HSI, `BUTTON_BUILTIN = 12` on `PB14`, `D8` PWM disabled to protect `U4`, `J3 3–4` boot shunt, solder jumpers). [Legacy Rev R1 Founders Edition at iMania](https://www.imania.dk/micropetal-uno-r1-founders-edition.htm).

Uses the official ArduinoCore-API and Puya F07x HAL, rather than pretending this chip is an F030 or STM32. Normal `setup()` / `loop()` sketches; no Arduino Uno/AVR bootloader.

- **F071 vs. F072:** Rev R3 removes the `U4` CAN transceiver entirely (`PY32F071` has no CAN controller). Legacy Rev R1 retains `U4` for an optional F072 assembly, which is not implemented or validated in this release.
- **Hardware test status:**
  - **Rev R3:** `24/24` compile, mapping, and KiCad XML netlist checks pass via `tools/verify.py`; physical Rev R3 bench bring-up (including `ClockCheck` for `Y1` `24 MHz` HSE) is pending first-article PCBA.
  - **Rev R1:** Partly hardware-tested — on 23 November 2026 one F071 board enumerated as the factory USB-HID loader on macOS (Apple Silicon) and `Blink` was written and readback-verified with `puyaisp`; IDE Upload buttons, LED timing, and other peripherals remain unconfirmed. Read [Schematic analysis and power selection](docs/SCHEMATIC-ANALYSIS.md) before connecting a board.

## Documentation

- [Arduino IDE beginner guide](docs/ARDUINO-START.md)
- [PlatformIO beginner guide](docs/PLATFORMIO-START.md)
- [Schematic analysis and power selection](docs/SCHEMATIC-ANALYSIS.md)
- [Pinout and implemented API](docs/PINOUT.md)
- [Verification results](docs/VERIFICATION.md)
- [Licenses and upstream sources](THIRD-PARTY.md)

## What is included

A classic Arduino hardware package (`hardware/micropetal/py32`), a local PlatformIO platform (`platform`), a cross-platform tool installer (`tools/install.py`), USB-HID ROM-ISP upload recipes, examples (including `Blink`, `Button`, `ClockCheck`, `AnalogSerial`, `Fade`, `I2CScanner`, and `SPILoopback`), build/netlist verification (`tools/verify.py` and `tools/check_hardware_mapping.py`), and the bench upload test script (`scripts/hw-test.sh`). The factory loader means **no custom bootloader and no application flash offset**: sketches start at `0x08000000`.

No USB CDC/Serial, CAN, EEPROM emulation, Servo integration, or blanket AVR-library compatibility is claimed. `Serial` is physical `USART3` (`D2` TX / `D0` RX), not native USB.

This package is local; no public Boards Manager URL is available yet.
