# Pinout and API status — Bravo M7, MicroPetal Uno R3 & R1

## Board variants

| Feature | Bravo M7 (`bravo_m7`) | MicroPetal Uno R3 (`micropetal_uno_r3`) | MicroPetal Uno R1 (`micropetal_uno`, legacy) |
|---|---|---|---|
| MCU package | `PY32F071R1BU6TR` (QFN-64) | `PY32F071C1BU6` (QFN-48) | `PY32F071C1BU6` (QFN-48) |
| Board macro | `ARDUINO_BRAVO_M7` | `ARDUINO_MICROPETAL_UNO_R3` | `ARDUINO_MICROPETAL_UNO_R1` |
| `NUM_NATIVE_PINS` | `45` (`0–44`) | `25` (`0–24`) | `24` (`0–23`) |
| `NUM_DIGITAL_PINS` | `77` (`0–44` native + `45–76` `MCP23S17`) | `25` (`0–24`) | `24` (`0–23`) |
| `LED_BUILTIN` | `44` (`PF9`, active-LOW) | `13` (`PB13`, active-LOW) | `13` (`PB13`, active-LOW) |
| `BUTTON_BUILTIN` | `43` (`PF7` / `SW701`, **active-HIGH**) | `24` (`PA8` / `SW1`, active-LOW) | `12` (`PB14` / `SW1`, active-LOW) |
| Default system clock | `72 MHz` (`24 MHz` `Y1` HSE × `PLL ×3`) | `48 MHz` (`24 MHz` `Y1` HSE × `PLL ×2`, USB-ready) | `8 MHz` internal HSI (no clock menu) |
| Hardware PWM / ADC / DAC | Disabled (`NUM_ANALOG_INPUTS = 0`) | 8 PWM (`D3–D9, D11`), 8 ADC, 2 DAC | 7 PWM (`D3–D7, D9, D11`), 8 ADC, 2 DAC |
| `tone()` frequency range | `8–50,000 Hz` (native pins `0–44`) | `8–20,000 Hz` | `8–20,000 Hz` |
| Logic voltage | Fixed `+5V` | Fixed `+5V` | Jumper-selected (`+5V` or `+3V3`) |

---

## Bravo M7 pinout (0–76)

### Native `U1` (`PY32F071R1BU6TR`) pins (`0–44`)

| Pin | MCU | `BravoM7.h` Name | Schematic Net | Notes |
|---|---|---|---|---|
| 0 | `PB0` | — (`PIN_SERIAL_RX`) | `MCU_UART_RX` | `USART3` RX via `CH340N` (`R28 = 1 kΩ`) |
| 1 | `PB1` | `BRAVO_NAO` | `#AO` | Active-LOW Register A output enable |
| 2 | `PB2` | — (`PIN_SERIAL_TX`) | `MCU_UART_TX` | `USART3` TX via `CH340N` (`R27 = 1 kΩ`) |
| 3 | `PB3` | `BRAVO_NBI` | `#BI` | Active-LOW Register B input enable |
| 4 | `PB4` | `BRAVO_NBO` | `#BO` | Active-LOW Register B output enable |
| 5 | `PB10` | — (`BRAVO_PIN_MCP_CS_ADD`) | `SPI_CS_ADD` | Core-internal `U11` (`MCP23S17`, `0b001`) `/CS` |
| 6 | `PB11` | — (`BRAVO_PIN_MCP_NRST`) | `MCP_NRST` | Core-internal shared `U10`/`U11` active-LOW reset |
| 7 | `PB12` | — (`BRAVO_PIN_MCP_CS_AB`) | `SPI_CS_AB` | Core-internal `U10` (`MCP23S17`, `0b000`) `/CS` |
| 8 | `PB13` | — (`BRAVO_PIN_MCP_SCK`) | `SPI2_SCK` | Core-internal `SPI2` SCK (`AF0`, `≤ 10 MHz`) |
| 9 | `PB14` | — (`BRAVO_PIN_MCP_MISO`) | `SPI2_MISO` | Core-internal `SPI2` MISO (`AF0`) |
| 10 | `PB15` | — (`BRAVO_PIN_MCP_MOSI`) | `SPI2_MOSI` | Core-internal `SPI2` MOSI (`AF0`) |
| 11 | `PA0` | `BRAVO_CO` | `CO` | Active-HIGH Program Counter out |
| 12 | `PA1` | `BRAVO_CEME` | `CEME` | Active-HIGH Counter/MAR count enable |
| 13 | `PA2` | `BRAVO_TR` | `TR` | Active-HIGH Transfer control |
| 14 | `PA3` | `BRAVO_NIC` | `#IC` | Active-LOW Instruction Counter control |
| 15 | `PA4` | `BRAVO_NEO` | `#EO` | Active-LOW ALU output enable |
| 16 | `PA5` | `BRAVO_HI` | `HI` | Active-HIGH High-byte select |
| 17 | `PA6` | `BRAVO_MI` | `MI` | Active-HIGH MAR input enable |
| 18 | `PA7` | `BRAVO_RI` | `RI` | Active-HIGH RAM/Flash write enable |
| 19 | `PA8` | `BRAVO_BUS3` | `BUS3` | Data bus bit 3 |
| 20 | `PA9` | `BRAVO_BUS2` | `BUS2` | Data bus bit 2 |
| 21 | `PA10` | `BRAVO_BUS1` | `BUS1` | Data bus bit 1 |
| 22 | `PA15` | `BRAVO_CLK_IN` | `CLK` | Bravo stack clock bus input |
| 23 | `PC0` | `BRAVO_FLZ` | `FLZ` | ALU Zero flag input |
| 24 | `PC1` | `BRAVO_FLN` | `FLN` | ALU Negative flag input |
| 25 | `PC2` | `BRAVO_FLC` | `FLC` | ALU Carry flag input |
| 26 | `PC3` | `BRAVO_CI` | `CI` | Active-HIGH Program Counter load |
| 27 | `PC4` | `BRAVO_NRO` | `#RO` | Active-LOW RAM/Flash output enable |
| 28 | `PC5` | `BRAVO_NAI` | `#AI` | Active-LOW Register A input enable |
| 29 | `PC6` | `BRAVO_BUS7` | `BUS7` | Data bus bit 7 (MSB) |
| 30 | `PC7` | `BRAVO_BUS6` | `BUS6` | Data bus bit 6 |
| 31 | `PC8` | `BRAVO_BUS5` | `BUS5` | Data bus bit 5 |
| 32 | `PC9` | `BRAVO_BUS4` | `BUS4` | Data bus bit 4 |
| 33 | `PC10` | `BRAVO_UART_RX` | `RX` | Bravo M4 UART RX bus line |
| 34 | `PC11` | `BRAVO_UART_TX` | `TX` | Bravo M4 UART TX bus line |
| 35 | `PC12` | `BRAVO_NRST` | `MCU_SYSRST` | Emulated open-drain `#RST` via `R34` (`220 Ω`); pulled up by `R702` (`4.7 kΩ`), shared with `SW703` |
| 36 | `PC13` | `BRAVO_TO` | `TO` | Backup domain (`GPIO_SPEED_FREQ_LOW`, `≤ 2 MHz` / `3 mA`) |
| 37 | `PC14` | `BRAVO_TI` | `TI` | Backup domain (`GPIO_SPEED_FREQ_LOW`, `≤ 2 MHz` / `3 mA`) |
| 38 | `PC15` | `BRAVO_NHI` | `#HI` | Backup domain (`GPIO_SPEED_FREQ_LOW`, `≤ 2 MHz` / `3 mA`) |
| 39 | `PF3` | `BRAVO_EC` | `EC` | Active-HIGH ALU carry-in / bank select |
| 40 | `PF4` | `BRAVO_ES` | `ES` | Active-HIGH ALU subtract |
| 41 | `PF5` | `BRAVO_BUS0` | `BUS0` | Data bus bit 0 (LSB) |
| 42 | `PF6` | `BRAVO_CLK_OUT` | `CLK_OUT` | Drives `CLK` bus via `R33` (`330 Ω`) |
| 43 | `PF7` | `BRAVO_MANUAL_CLK` (`BUTTON_BUILTIN`) | `MANUAL_CLK` | `SW701` active-HIGH (`R701 = 10 kΩ` pull-down, `C36 = 100 nF`) |
| 44 | `PF9` | `LED_BUILTIN` | `LED_STATUS` | `D2` green LED, active-LOW (`R9 = 2.2 kΩ` to `+5V`) |

*Omitted native pins:* `PA11`/`PA12` (USB-HID ROM ISP), `PA13`/`PA14` (SWD `J1`), `PB5–PB9` (NC), `PF0`/`PF1` (`24 MHz` HSE `Y1`), `PF2` (`NRST` / `SW2`), `PF8` (`BOOT0` / `SW3`).

### Virtual `MCP23S17` `SPI2` Expander Pins (`45–76`)

| Pin Range | Chip / Port | `BravoM7.h` Names | Schematic Nets |
|---|---|---|---|
| `45–52` | `U10` (`0b000`, `CS=PB12`) `GPA0–7` | `BRAVO_A0..BRAVO_A7` (`BRAVO_A[8]`) | `A0..A7` |
| `53–60` | `U10` (`0b000`, `CS=PB12`) `GPB0–7` | `BRAVO_B0..BRAVO_B7` (`BRAVO_B[8]`) | `B0..B7` |
| `61–68` | `U11` (`0b001`, `CS=PB10`) `GPA0–7` | `BRAVO_ADD0..BRAVO_ADD7` (`BRAVO_ADD[0..7]`) | `ADD0..ADD7` |
| `69–76` | `U11` (`0b001`, `CS=PB10`) `GPB0–7` | `BRAVO_ADD8..BRAVO_ADD15` (`BRAVO_ADD[8..15]`) | `ADD8..ADD15` |

### Bravo M7 Clock, `SPI2` & Virtual Expander Semantics

- **Clock menu (`72` default / `48` / `24` / `8 MHz`):** Identical `24 MHz` HSE PLL tree and `8 MHz` HSI fallback as Uno R3, defaulting to `72 MHz` (`FLASH_LATENCY_2`) since `Serial` uses `CH340N`/`USART3` rather than application `USBD`.
- **Adaptive `SPI2` (`≤ 10 MHz`):** `initVariant()` pulses `MCP_NRST` (`PB11`) LOW `20 µs`, waits `100 µs`, configures `SPI2` Master Mode 0 (`SPI_NSS_SOFT`) using `HAL_RCC_GetPCLK1Freq()` (`9 MHz @ 72`, `6 MHz @ 48`, `6 MHz @ 24`, `4 MHz @ 8 MHz`), writes `IOCON (0x0A) = 0x08` (`HAEN=1, BANK=0, SEQOP=0`) to both `U10` and `U11` via opcode `0x40`, and verifies readback via `0x41`/`0x43` (`bravoMcpHealthy()`).
- **Shadow-coherent `MCP23S17` API:** `pinMode`/`digitalWrite` on `45–76` write through only when shadow registers (`iodir`, `gppu`, `olat`) change; `digitalRead` always performs a live `GPIOA`/`GPIOB` read. Unsupported `INPUT_PULLDOWN` degrades safely to `INPUT` and `OUTPUT_OPENDRAIN` degrades to `OUTPUT`. `boardAlternate`, `attachInterrupt`, `detachInterrupt`, and `tone` return as safe no-ops on `p >= 45`. Fast 8-bit/16-bit port helpers (`bravoMcpSetPortDir*`, `bravoMcpWritePort*`, `bravoMcpReadPort*`, and `BravoM7.h` `bravoSet*/Write*/Read*`) share the same shadow state.
- **Intentional omissions on `bravo_m7`:** Bare `A0..A7`, `SDA`/`SCL`, `SS`/`MOSI`/`MISO`/`SCK`, hardware PWM, ADC, and DAC are omitted so user sketches cannot collide with `BRAVO_A0..A7` or disturb the internal `SPI2` expander bus. `tone()` supports `8–50,000 Hz` on native pins (`0–44`) so `Bravo_Part11_UART_TX` can drive `38,400 Hz` (`38,461.5 Hz` actual, `+0.16%`).

---

## MicroPetal Uno R3 & R1 Pinout (`0–24`)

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

## Clock configuration (Uno R3 / R1)

- **Rev R3 (`micropetal_uno_r3`):** Runs from `24 MHz` HSE crystal `Y1` (`HSE_VALUE = 24000000`) with a 4-option `Tools → Clock Source` menu (`48 MHz` default, `72 MHz`, `24 MHz`, `8 MHz`) and graceful `8 MHz` HSI fallback.
- **Rev R1 (`micropetal_uno`):** Fixed `8 MHz` internal HSI (`HSE_VALUE = 8000000`, `FLASH_LATENCY_0`), no clock menu.

## Implemented API and limitations

`Serial`/`Serial1` are aliases of the same `USART3`, `PB2` TX / `PB0` RX. UART is `8N1` only, interrupt-driven 127-byte usable RX buffer, blocking TX. Overrun drops new bytes. `begin(baud, config)` rejects unsupported formats (`bool(Serial)` stays `false`), rather than silently converting them.

Implemented: digital I/O including pull-up/down/open-drain, `millis`/`micros`/`delay`/`delayMicroseconds`, `pulseIn`, shift I/O, GPIO edge interrupts, `tone`/`noTone`, `Print`/`Stream`/`String`, `map`/`random`, plus (on Uno R3/R1) ADC, PWM, DAC, controller-mode `Wire`, and `SPI`. Software compilation is not proof of electrical or timing accuracy.
