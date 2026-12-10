# Pinout and API status — Rev R3 & Rev R1 (experimental 0.1.0)

## Board variants

| Feature | MicroPetal Uno R3 (`micropetal_uno_r3`, default) | MicroPetal Uno R1 (`micropetal_uno`, legacy) |
|---|---|---|
| Board macro | `ARDUINO_MICROPETAL_UNO_R3` | `ARDUINO_MICROPETAL_UNO_R1` |
| `NUM_DIGITAL_PINS` | `25` (`0–24`) | `24` (`0–23`) |
| `BUTTON_BUILTIN` (`SW1`) | `24` (`PA8`, `U1.29`, dedicated) | `12` (`PB14`, shared with `D12` / `SPI2_MISO`) |
| Default system clock | `48 MHz` (`24 MHz` `Y1` HSE × `PLL ×2`, USB-ready) | `8 MHz` internal HSI (`no clock menu`) |
| Hardware PWM pins (`analogWrite`) | **8** (`D3–D9, D11`) | **7** (`D3–D7, D9, D11`; `D8` disabled and `D9` reserved for `U4`) |
| Logic / `IOREF` voltage | Fixed `+5V` (`VCCA = +5V` via `FB1`) | Jumper-selected (`+5V` default or `+3V3`) |

## Pinout

| Arduino | MCU | Notes |
|---|---|---|
| D0 | PB0 | `USART3` RX, `Serial` |
| D1 | PB1 | GPIO; **not UART TX** |
| D2 | PB2 | `USART3` TX, `Serial` |
| D3 | PB3 | PWM `TIM2 CH2` |
| D4 | PB4 | PWM `TIM3 CH1` |
| D5 | PB5 | PWM `TIM3 CH2` |
| D6 | PB6 | PWM `TIM1 CH3` |
| D7 | PB7 | PWM `TIM1 CH1` |
| D8 | PB8 | **Rev R3:** General GPIO + PWM `TIM16 CH1` (AF2); shares `EXTI8` with `BUTTON_BUILTIN` (`PA8`). **Rev R1:** `U4` CAN RX output connected; PWM disabled, reserve |
| D9 | PB9 | **Rev R3:** General GPIO + PWM `TIM17 CH1` (AF2). **Rev R1:** `U4` CAN TX input connected; reserve with `U4` fitted |
| D10 | PB12 | `SPI2` SS (application controls CS) |
| D11 | PB15 | `SPI2` MOSI, PWM `TIM15 CH2` |
| D12 | PB14 | **Rev R3:** Freed `SPI2` MISO / GPIO (`SW1` moved to `PA8`). **Rev R1:** `SPI2` MISO + active-low `BTN` |
| D13 | PB13 | `SPI2` SCK + active-low `D2` green LED (`R9 = 2.2 kΩ` to `+5V` on R3, crisp; `22 kΩ` on R1, dim) |
| A0–A7 (14–21) | PA0–PA7 | ADC 0–7 (`0..VCCA = 0..5 V` on R3); A4/A5 also `DAC1` channels 1/2 (`JP4`/`JP5` removed on R3) |
| SDA (22) | PB11 | Dedicated `I2C` data; `5.1 kΩ` pull-up (`R5`) to `+5V` on R3 (`VCC` on R1) |
| SCL (23) | PB10 | Dedicated `I2C` clock; `5.1 kΩ` pull-up (`R6`) to `+5V` on R3 (`VCC` on R1) |
| `BUTTON_BUILTIN` (24) | PA8 | **Rev R3 only** (`U1.29`, not routed to `A1` Uno header): `SW1` active-low `BTN` with `100 kΩ` pull-up (`R7`) + `100 nF` debounce (`C21`, `τ = 10 ms`). Shares `EXTI8` with `D8` (`PB8`) |

## Clock configuration

- **Rev R3 (`micropetal_uno_r3`):** Runs from `24 MHz` HSE crystal `Y1` (`HSE_VALUE = 24000000`) with a 4-option `Tools → Clock Source` menu in Arduino IDE (mapped 1-to-1 to `board_build.f_cpu` in PlatformIO):
  - `48 MHz` (`48000000L`, **default**): `24 MHz` HSE × `PLL ×2`, `FLASH_LATENCY_1` — USB 2.0 Full-Speed ready (`USBD` requires `48 MHz` PLL).
  - `72 MHz` (`72000000L`): `24 MHz` HSE × `PLL ×3`, `FLASH_LATENCY_2` — maximum CPU speed; incompatible with application-mode USB (`PY32F071` has a single PLL feeding `USBD` directly).
  - `24 MHz` (`24000000L`): `24 MHz` HSE direct, `FLASH_LATENCY_0`.
  - `8 MHz` (`8000000L`): Internal `8 MHz` HSI, `FLASH_LATENCY_0`.
- **Graceful HSI fallback:** If `Y1` HSE startup or PLL lock fails on Rev R3, `SystemClock_Config()` falls back cleanly to `8 MHz` internal HSI (`FLASH_LATENCY_0`) and updates `SystemCoreClock` / `SysTick` instead of hanging. Use the `ClockCheck` example to verify `Y1` lock vs. HSI fallback.
- **Rev R1 (`micropetal_uno`):** Fixed `8 MHz` internal HSI (`HSE_VALUE = 8000000`, `FLASH_LATENCY_0`), no clock menu.

## Implemented API and limitations

`Serial`/`Serial1` are aliases of the same `USART3`, `D2` TX / `D0` RX. UART is `8N1` only, interrupt-driven 127-byte usable RX buffer, blocking TX. Overrun drops new bytes. `begin(baud, config)` rejects unsupported formats (`bool(Serial)` stays `false`), rather than silently converting them.

Implemented: digital I/O including pull-up/down/open-drain, `millis`/`micros`/`delay`/`delayMicroseconds`, `pulseIn`, shift I/O, GPIO edge interrupts, ADC, PWM, DAC, `tone`/`noTone`, `Print`/`Stream`/`String`, `map`/`random`, controller-mode `Wire` and `SPI`. Software compilation is not proof of electrical or timing accuracy.

- **Fixed `5 V` logic on Rev R3:** `U1` and `IOREF` run at `+5V` (`VIH ≥ 0.7 × VCC = 3.5 V`). Level-shift `3.3 V` logic inputs and `3.3 V`-only `I2C` sensors (`R5`/`R6` pull `SDA`/`SCL` up to `+5V`).
- **`BUTTON_BUILTIN` pull-up mode:** Use `pinMode(BUTTON_BUILTIN, INPUT)` (as in `examples/Button/Button.ino`). Enabling `INPUT_PULLUP` puts the MCU's `~40 kΩ` internal pull-up in parallel with `R7` (`100 kΩ`), shortening Rev R3's hardware debounce time constant from `10 ms` (`100 kΩ × 100 nF`) to `~2.9 ms`; `INPUT` is also safe on Rev R1 (`R7 = 22 kΩ` external pull-up).
- **ADC:** Defaults to 10 bits; `analogReadResolution(12)` uses the full 12-bit range. `analogReference(DEFAULT)` is `VCCA` (`+5V` on Rev R3); no other reference mode is implemented. The core selects `PCLK_DIV6` (`12 MHz` at `72 MHz`) when `SystemCoreClock > 64 MHz` and `PCLK_DIV4` at `≤ 64 MHz` (`12 MHz` at `48 MHz`, `2 MHz` at `8 MHz`), staying within the `PY32F071` `16 MHz` `fADC` limit.
- **PWM & DAC:** `analogWrite` defaults to 8 bits (`0–255`), selectable up to 12; `A4`/`A5` output real DAC voltage. Listed PWM outputs (`D3–D9, D11` on Rev R3; `D3–D7, D9, D11` on Rev R1) run at nominal `1 kHz` across all supported clock rates; other pins fall back to `LOW`/`HIGH` at half-scale. On Rev R1, do not use `D9` with `U4` fitted as a generic PWM output.
- **`tone`:** Toggles any exposed pin with `TIM14` IRQ, `8–20,000 Hz` requested range, one tone at a time (`SystemCoreClock` scaled). Upper frequencies incur substantial CPU load; start at `440 Hz`. No `Servo`/timer-library compatibility claim.
- **EXTI interrupts:** Only one GPIO is permitted per EXTI bit index (for example, `D0`/`PB0` and `A0`/`PA0` share `EXTI0`, and on Rev R3 **`D8` (`PB8`) and `BUTTON_BUILTIN` (`PA8`, pin 24) share `EXTI8`**). A later `attachInterrupt` replaces the earlier line owner. ISR callbacks must be short; avoid `delay`/`Serial` inside them.
- **`Wire`:** **Software open-drain controller**, dedicated pins `22`/`23`; 32-byte buffers, repeated `START`, bounded `25 ms` clock-stretch wait, requested clock capped at `100 kHz` (actual slower due to GPIO overhead). No target/slave callbacks, multi-controller arbitration, or hardware-I2C/DMA claims. `endTransmission`: `0` OK, `1` buffer overflow, `2` address failure, `3` data failure, `4` bus-start failure. Clock-stretch failures during byte transfer share address/data failure codes.
- **`SPI`:** Hardware `SPI2`, modes 0–3, both bit orders, `transfer16` respects byte order. Requested clock is clamped to the `PY32F071` master maximum of **`24 MHz`** (preventing `72 MHz / 2 = 36 MHz`) and rounded down to an available power-of-2 prescaler (up to `24 MHz` at `48 MHz` SYSCLK, `18 MHz` at `72 MHz`, `12 MHz` at `24 MHz`, `4 MHz` at `8 MHz`). Manually drive `SS`/CS around transfers. `usingInterrupt` conservatively masks all IRQs for the transaction; keep transactions short or `SysTick`/`UART` may lose events. On Rev R3, `D12` (`MISO`) is dedicated to `SPI2`/GPIO and no longer shared with `SW1`.
- **Not supported:** USB CDC/Serial, USB application stack, CAN (`PY32F071` has no CAN peripheral), EEPROM emulation, AVR register compatibility, `SoftwareSerial`, bundled `Servo`, or verified low-power support. `printf` standard file I/O is not routed to `Serial`; use `Serial.print`. Targets non-E `PY32F071C1BU6` only (not `PY32F072` or `-E` variants without a separate review).
