# PY32F071R1B6 (QFN-64+EP) HAL Pin-Mux & Dual-MCP23S17 SPI2 Boot Contract

**Target MCU:** Puya `PY32F071R1BU6TR` (QFN-64+EP, non-E silicon, 128 KB Flash / 16 KB SRAM, 5 V supply)  
**Expanders:** `U10` (`MCP23S17T-E/SS`, addr `0b000`, `CS=PB12`) & `U11` (`MCP23S17T-E/SS`, addr `0b001`, `CS=PB10`) on `SPI2`  
**Primary Sources Inspected:**
- Circuit definition & netlist: `M7-Rebuild/bravo_m7.py`, `M7-Rebuild/bravo_m7.net`, `M7-Rebuild/bravo_m7.erc`
- Bundled MicroPetal PY32 core/HAL/CMSIS: `M7-Rebuild/software/hardware/micropetal/py32/` (`boards.txt`, `platform.txt`, `cores/micropetal/*`, `libraries/SPI/src/*`, `variants/*`)
- MicroPetal hardware docs: `M7-Rebuild/software/docs/PINOUT.md`, `M7-Rebuild/software/docs/SCHEMATIC-ANALYSIS.md`
- Primary datasheets: Puya `PY32F071` Datasheet (QFN-64 pinout, Port A/B/F AF tables, electrical/SPI specs) and Microchip `MCP23017/MCP23S17` Data Sheet (`DS20001952C`)

---

## 1. `U1` (`PY32F071R1BU6TR`) QFN-64+EP Pin-Mux, RCC Enables, and AF Verification

### 1.1 GPIO Port Instances & RCC Clock Enables

In `M7-Rebuild/software/hardware/micropetal/py32/cores/micropetal/device/py32f071xB.h`:
- **GPIO ports (`IOPORT_BASE = 0x50000000UL`, L571):**
  - `GPIOA` (`0x50000000`, L632/694), `GPIOB` (`0x50000400`, L633/695), `GPIOC` (`0x50000800`, L634/696), `GPIOF` (`0x50001400`, L635/697).
  - `IS_GPIO_ALL_INSTANCE` and `IS_GPIO_AF_INSTANCE` include `GPIOA`, `GPIOB`, `GPIOC`, `GPIOF` (L6434–6440).
  - `GPIO_GET_INDEX(__GPIOx__)` (`hal/py32f07x_hal_gpio_ex.h:199–202`) maps `GPIOA=0`, `GPIOB=1`, `GPIOC=2`, `GPIOF=3`, matching `EXTI_GPIOA=0..EXTI_GPIOF=3` (`hal/py32f07x_hal_exti.h:178–181`).
- **IOPORT clock enables (`RCC->IOPENR`, `py32f071xB.h:4222–4234`, `hal/py32f07x_hal_rcc.h:723–753`):**
  - `__HAL_RCC_GPIOA_CLK_ENABLE()` (`RCC_IOPENR_GPIOAEN`, bit 0)
  - `__HAL_RCC_GPIOB_CLK_ENABLE()` (`RCC_IOPENR_GPIOBEN`, bit 1)
  - `__HAL_RCC_GPIOC_CLK_ENABLE()` (`RCC_IOPENR_GPIOCEN`, bit 2)
  - `__HAL_RCC_GPIOF_CLK_ENABLE()` (`RCC_IOPENR_GPIOFEN`, bit 5)
- **APB1/APB2 peripheral clock enables (`py32f071xB.h:4272–4316`, `hal/py32f07x_hal_rcc.h:804–946`):**
  - `SPI2`: `__HAL_RCC_SPI2_CLK_ENABLE()` (`RCC_APBENR1_SPI2EN`, bit 14, `SPI2_BASE = 0x40003800`, `SPI2_IRQn = 26`). Called in `libraries/SPI/src/SPI.cpp:4`.
  - `USART3`: `__HAL_RCC_USART3_CLK_ENABLE()` (`RCC_APBENR1_USART3EN`, bit 18, `USART3_BASE = 0x40004800`, `USART3_4_IRQn = 29`). Called in `cores/micropetal/HardwareSerial.cpp:5`.
  - `SYSCFG`: `__HAL_RCC_SYSCFG_CLK_ENABLE()` (`RCC_APBENR2_SYSCFGEN`, bit 0). Called in `cores/micropetal/wiring.cpp:132`.

> **CRITICAL CORE REQUIREMENT (`wiring.cpp:132`):**  
> `init()` in `cores/micropetal/wiring.cpp:132` currently enables `GPIOA`, `GPIOB`, `GPIOC`, and `SYSCFG`, **but omits `__HAL_RCC_GPIOF_CLK_ENABLE()`**. Because Bravo M7 uses `PF3` (`EC`), `PF4` (`ES`), `PF5` (`BUS0`), `PF6` (`CLK_OUT`), `PF7` (`MANUAL_CLK`), and `PF9` (`LED_STATUS` / `LED_BUILTIN`), `init()` **must** call `__HAL_RCC_GPIOF_CLK_ENABLE()` before configuring `LED_BUILTIN`.

### 1.2 Alternate-Function (`GPIO_AF*`) & Complete `U1` Pin Verification (`bravo_m7.py`)

Cross-checked against `M7-Rebuild/bravo_m7.py:123–189, 1081–1152, 1768–1824`, `hal/py32f07x_hal_gpio_ex.h`, and the Puya `PY32F071` QFN-64+EP datasheet:

| Pin(s) | QFN-64 Pin # | `bravo_m7.py` Net(s) | HAL / Datasheet Function & AF | Verification & Notes |
|---|---|---|---|---|
| `PA0`–`PA7` | 14–17, 20–23 | `CO`, `CEME`, `TR`, `#IC`, `#EO`, `HI`, `MI`, `RI` | Digital GPIO (no AF) | Exact match. |
| `PA8`–`PA10` | 41–43 | `BUS3`, `BUS2`, `BUS1` | Digital GPIO (no AF) | Exact match. |
| `PA11` / `PA12` | 44 / 45 | `PA11` (`USB_DM`), `PA12` (`USB_DP`) via `47R` `R16`/`R17` + `D5` clamp | USB 2.0 FS PHY (`COM_U`) | Used by ROM USB-HID ISP (`PF8-BOOT0` HIGH). App `USBD` disabled (`py32f07x_hal_conf.h:67`); omit from `boardPins[]`. |
| `PA13` / `PA14` | 46 / 49 | `SWDIO` / `SWCLK` (`J1` 5 V SWD header) | `GPIO_AF0_SWJ` (`0x00`, `hal_gpio_ex.h:55`) | Default out of reset (`PA13` PU, `PA14` PD). Omit from `boardPins[]` to preserve SWD. |
| `PA15` | 50 | `CLK` (Bravo clock bus input) | Digital GPIO (no AF) | Cortex-M0+ SWD-only (no JTAG `JTDI` lock-out); defaults to GPIO input. |
| `PB0` / `PB2` | 26 / 28 | `MCU_UART_RX` / `MCU_UART_TX` (`CH340N` via `1k` `R27`/`R28`) | `GPIO_AF10_USART3` (`0x0A`, `hal_gpio_ex.h:159`) | `PB0` AF10 = `USART3_RX`, `PB2` AF10 = `USART3_TX`; matches `HardwareSerial.cpp:5`. |
| `PB1` | 27 | `#AO` | Digital GPIO (no AF) | Exact match (`PB1` has no `USART3_TX`). |
| `PB3` / `PB4` | 55 / 56 | `#BI` / `#BO` | Digital GPIO (no AF) | No JTAG `JTDO`/`NJTRST` on Cortex-M0+; standard GPIOs at reset. |
| `PB5`–`PB9` | 57–59, 61–62 | `NC` (`bravo_m7.py:1151–1152`) | Unused | Explicitly unconnected. |
| `PB10` | 29 | `SPI_CS_ADD` (`U11.11`, `10k` PU `R31`) | `GPIO_MODE_OUTPUT_PP` | Software CS for `U11` (`MCP23S17`, addr `0b001`). |
| `PB11` | 30 | `MCP_NRST` (`U10.18` & `U11.18`, `10k` PU `R32`) | `GPIO_MODE_OUTPUT_PP` | Active-LOW hardware reset for both MCP23S17 chips. |
| `PB12` | 33 | `SPI_CS_AB` (`U10.11`, `10k` PU `R30`) | `GPIO_MODE_OUTPUT_PP` | Software CS for `U10` (`MCP23S17`, addr `0b000`); `SPI2` must use `SPI_NSS_SOFT`. |
| `PB13`–`PB15` | 34–36 | `SPI2_SCK`, `SPI2_MISO`, `SPI2_MOSI` | `GPIO_AF0_SPI2` (`0x00`, `hal_gpio_ex.h:62`) | Matches `SPI.cpp:4` (`boardAlternate(..., 0)`). Non-E `py32f07x_hal_gpio_ex.h` defines `AF0/1/5/8/9` for `SPI2` (no `AF7`). |
| `PC0`–`PC11` | 8–11, 24–25, 37–40, 51–52 | `FLZ`, `FLN`, `FLC`, `CI`, `#RO`, `#AI`, `BUS7..4`, `RX`, `TX` | Digital GPIO (no AF) | Exact match. |
| `PC12` | 53 | `MCU_SYSRST` (via `220R` `R34` to `#RST`, `4.7k` PU `R702`, `SW703`) | Digital GPIO (open-drain in SW) | Firmware must emulate open-drain (`OUTPUT LOW` / `INPUT`) to avoid contention with `SW703`. |
| `PC13`–`PC15` | 2–4 | `TO`, `TI`, `#HI` | Digital GPIO (backup switch domain) | **Datasheet limit:** max **3 mA** source/sink, max **2 MHz**, max **30 pF** load. Safe for 74HC CMOS control lines at Bravo bus speeds; use `GPIO_SPEED_FREQ_LOW` if configured via HAL. |
| `PF0` / `PF1` | 5 / 6 | `HSE_IN` / `HSE_OUT` (`24 MHz` `Y1`, `18 pF` `C4`/`C5`) | RCC HSE OSC | Exact match. |
| `PF2-NRST` | 7 | `MCU_RST` (`SW2`, `5.1k` PU `R13`, `100 nF` `C16`) | Hardware `NRST` | Exact match. |
| `PF3` / `PF4` | 18 / 19 | `EC` / `ES` | Digital GPIO | Requires `__HAL_RCC_GPIOF_CLK_ENABLE()`. |
| `PF5` | 47 | `BUS0` | Digital GPIO | QFN-64 pin 47 (`PA13=46, PF5=47, PF6=48, PA14=49`). Requires `GPIOF` clock. |
| `PF6` | 48 | `CLK_OUT` (via `330R` `R33` to `CLK`) | Digital GPIO | No timer PWM AF on `PF6`; bit-banged GPIO matches Bravo design. |
| `PF7` | 54 | `MANUAL_CLK` (`SW701`, active-HIGH, `10k` PD `R701`, `100 nF` `C36`) | Digital GPIO | Requires `GPIOF` clock. |
| `PF8-BOOT0` | 60 | `PF8_BOOT0` (`5.1k` `R4` to `SW3`, `100k` PD `R15`) | Hardware `BOOT0` | Exact match. |
| `PF9` | 1 | `LED_STATUS` (`D2`, active-LOW via `2.2k` `R9` to `+5V`) | Digital GPIO | Requires `GPIOF` clock; `init()` drives `LED_OFF` (`HIGH`) before `OUTPUT`. |
| Power / EP | 12–13, 31–32, 63–65 | `VSSA`(12), `VCCA`(13), `VSS`(31,63), `VCC`(32,64), `VSS_EP`(65) | Power / GND | Exact match (`erc_assert` verified in `bravo_m7.py`). |

**Pin-Mux Verdict:** `M7-Rebuild/bravo_m7.py` has **zero pinout or AF/pin-mux mismatches** against `PY32F071R1BU6TR` and the bundled HAL.

---

## 2. `SPI2` Baud-Rate Prescalers Across Supported `F_CPU` Values

### 2.1 Clock Tree & `PCLK1` Derivation (`boards.txt` & `wiring.cpp`)

In `M7-Rebuild/software/hardware/micropetal/py32/boards.txt:26–33` and `cores/micropetal/wiring.cpp:92–131`:
- All four clock options set `AHBCLKDivider = RCC_SYSCLK_DIV1` and `APB1CLKDivider = RCC_HCLK_DIV1` (`wiring.cpp:104–105`; at `8 MHz`, `SystemClock_Config()` returns at reset defaults `HPRE=0, PPRE=0` -> `/1`).
- Therefore **`f_PCLK1 == SystemCoreClock == F_CPU`** across all modes (and `8 MHz` on HSI fallback, `wiring.cpp:123–126`).
- `SPI2` is an APB1 peripheral (`hal/py32f07x_hal_rcc.h:766–812`), so `SPI2` input clock = `f_PCLK1`, and master `f_SCK = f_PCLK1 / BR_div` (`hal/py32f07x_hal_spi.h:265–272`).
- Constraints: `PY32F071` master `f_SCK <= 24 MHz`; `MCP23S17` (`DS20001952C`, `2.7 V <= VDD <= 5.5 V`) `f_SCK <= 10 MHz`.

### 2.2 Prescaler Comparison Across `8 / 24 / 48 / 72 MHz`

| `F_CPU` (`HCLK = PCLK1`) | Flash Wait States (`wiring.cpp:109–121`) | Fixed `SPI_BAUDRATEPRESCALER_8` | Adaptive (`<= 10 MHz`, `SPI.cpp:11–14` logic) | Highest Valid `<= 10 MHz`? |
|---|---|---|---|---|
| `72 MHz` (`24 MHz HSE x 3`) | `FLASH_LATENCY_2` | `72 / 8 = 9.0 MHz` | `SPI_BAUDRATEPRESCALER_8` (`9.0 MHz`) | Yes (`9.0 MHz`; `/4` = 18 MHz invalid) |
| `48 MHz` (`24 MHz HSE x 2`) | `FLASH_LATENCY_1` | `48 / 8 = 6.0 MHz` | `SPI_BAUDRATEPRESCALER_8` (`6.0 MHz`) | Yes (`6.0 MHz`; `/4` = 12 MHz invalid) |
| `24 MHz` (`24 MHz HSE`) | `FLASH_LATENCY_0` | `24 / 8 = 3.0 MHz` | `SPI_BAUDRATEPRESCALER_4` (`6.0 MHz`) | Adaptive **2x faster** (`/2` = 12 MHz invalid) |
| `8 MHz` (`HSI` or fallback) | `FLASH_LATENCY_0` | `8 / 8 = 1.0 MHz` | `SPI_BAUDRATEPRESCALER_2` (`4.0 MHz`) | Adaptive **4x faster** |

**Recommendation:**
- `SPI_BAUDRATEPRESCALER_8` is **valid and safe** across all four `F_CPU` values (`1.0–9.0 MHz <= 10 MHz`).
- **Adaptive prescaler selection** targeting `10000000UL` against `HAL_RCC_GetPCLK1Freq()` (same power-of-2 loop as `SPI.cpp:11–14`, using `HAL_RCC_GetPCLK1Freq()` instead of `SystemCoreClock` so it stays valid even if `PPRE` changes) is strictly better: it keeps `/8` (`9.0 MHz` / `6.0 MHz`) at `72`/`48 MHz` and improves throughput at `24 MHz` (`6.0 MHz`) and `8 MHz`/HSI-fallback (`4.0 MHz`).

---

## 3. Dual-`MCP23S17` `HAEN=1` Power-Up Initialization Contract

### 3.1 Hardware Wiring (`bravo_m7.py:1190–1263`)
- `U10` (`A0–7`/`B0–7`): `/CS = PB12` (`SPI_CS_AB`, `10k` PU `R30`), `A2:A0 = 0b000` (`pins 17:15` tied to `GND`).
- `U11` (`ADD0–15`): `/CS = PB10` (`SPI_CS_ADD`, `10k` PU `R31`), `A2:A0 = 0b001` (`pin 15 = +5V`, `pins 16:17 = GND`).
- Shared lines: `SPI2_SCK` (`PB13`), `SPI2_MISO` (`PB14`), `SPI2_MOSI` (`PB15`), `MCP_NRST` (`PB11`, `10k` PU `R32`).
- Note: All `A2:A0` pins are explicitly biased (satisfying `DS20001952C` requirement even while `HAEN=0`).

### 3.2 Timing, SPI Mode, and Register/Opcode Mechanics (`DS20001952C`)
- **Reset timing (`DS20001952C` Device Reset Specifications):**
  - `T_RSTL` (`/RESET` low pulse width): **>= 1 us** min (drive `PB11` LOW for `10 us`–`1 ms` for clean margin).
  - `T_IOZ` (output high-Z from `/RESET` low): **<= 1 us** max.
  - `T_HLD` (device active after `/RESET` high): **0 ns** typ (allow `>= 10 us`–`100 us` settle after rising `PB11` before first `/CS` low).
- **SPI Mode & CS Timing:**
  - Use **SPI Mode 0 (`CPOL=0, CPHA=0`)**, MSB-first, 8-bit, `SPI_NSS_SOFT` (avoid Mode 1,1 which per `DS20001952C` requires a post-reset `/CS` toggle before first valid transfer).
  - At `VDD = 5 V` (`2.7–5.5 V`): `f_SCK <= 10 MHz`, `t_CSS` (`CS` setup) >= **50 ns**, `t_CSH` (`CS` hold after last SCK edge) >= **50 ns**, `t_CSD` (`CS` high between transfers) >= **50 ns**.
  - **72 MHz Driver Guard:** When using fast register-level `SPI2` transfers, always wait for `!(SPI2->SR & SPI_SR_BSY)` (`py32f071xB.h:4639`) after reading `SPI_SR_RXNE` before raising `/CS`; otherwise a single-cycle `BSRR` write at `72 MHz` can violate `t_CSH >= 50 ns` before the 8th SCK falling edge completes.
- **BANK=0 `IOCON` & `HAEN=0` -> `HAEN=1` Behavior:**
  - Out of hardware reset, `IOCON = 0x00` (`BANK = 0`, `HAEN = 0`, `SEQOP = 0`). In `BANK = 0`, `IOCON` is mirrored at **`0x0A`** and **`0x0B`**.
  - When `HAEN = 0`, the MCP23S17 ignores physical `A2:A0` pins and responds to address `0b000` (write opcode **`0x40`**, read opcode **`0x41`**) whenever its own `/CS` is LOW.
  - Writing `IOCON = 0x08` (`HAEN = 1`, `BANK = 0`, `SEQOP = 0`) preserves sequential byte addressing (allowing 2-byte `GPIOA+GPIOB` / `OLATA+OLATB` bursts).

### 3.3 Mandatory Boot Sequence (`initVariant()`)
1. Pre-condition outputs **HIGH** before reset: `PB12 = HIGH`, `PB10 = HIGH`, `PB11 = HIGH` (`GPIO_MODE_OUTPUT_PP`).
2. Pulse `MCP_NRST` (`PB11`) **LOW for >= 10 us** (`T_RSTL >= 1 us`), then **HIGH** and wait **>= 50 us** (`T_HLD`). (Essential for warm MCU resets where `U11` may still have `HAEN = 1` or `BANK = 1`.)
3. Initialize `SPI2` on `PB13/PB14/PB15` (`GPIO_AF0_SPI2`), Mode 0 (`CPOL=0, CPHA=0`), `SPI_NSS_SOFT`, adaptive prescaler for `<= 10 MHz` (`HAL_RCC_GetPCLK1Freq()`).
4. Configure `U10` (`PB12` LOW -> transfer `[0x40, 0x0A, 0x08]` -> wait `!BSY` -> `PB12` HIGH, wait `>= 1 us` >= `t_CSD`).
5. Configure `U11` (`PB10` LOW -> transfer **`[0x40, 0x0A, 0x08]`** -> wait `!BSY` -> `PB10` HIGH). *Must use `0x40` (not `0x42`) because `U11`'s `HAEN` is still `0` prior to this write.*
6. **Post-init addressing:** `U10` now responds to **`0x40` (W) / `0x41` (R)** on `PB12`; `U11` now responds exclusively to **`0x42` (W) / `0x43` (R)** on `PB10`. (Optional sanity check: reading `0x0A` via `0x41` on `PB12` and `0x43` on `PB10` must both return `0x08`.)

---

## 4. `PY32F071C1BU6` (QFN-48) vs. `PY32F071R1BU6` (QFN-64) Core/HAL Audit

| Component | File(s) Inspected | QFN-48 vs. QFN-64 Verdict |
|---|---|---|
| Silicon Flash & SRAM | Primary Puya `PY32F071` datasheet; `device/py32f071xB.h:561–569` | **Identical die memory:** both `C1BU6` and `R1BU6` have **128 KB Flash** (`0x08000000..0x0801FFFF`) and **16 KB SRAM** (`0x20000000..0x20003FFF`). |
| Linker Script | `variants/micropetal_uno/linker.ld`, `variants/micropetal_uno_r3/linker.ld` | Both are byte-identical: `RAM LENGTH = 16K`, `FLASH LENGTH = 128K` (L64–65). Stale header comment at L9–10 (`PY32F072x8 / 8K RAM`) is harmless; `bravo_m7` can copy `linker.ld` directly. |
| Startup & Vector Table | `cores/micropetal/startup.S:107–157` | **No changes needed:** 48-word vector table (16 core + 32 IRQ) matches `IRQn_Type` in `device/py32f071xB.h:68–108` 1-to-1 (slot 30 reserved `0`, slot 31 `USB_IRQHandler`). |
| CMSIS Device Header | `device/py32f071xB.h`, `device/py32f0xx.h:49, 89–90, 146–147`, `platform.txt:11` | `-DPY32F071xB` already enables `GPIOF`, `SPI2`, `USART3`, `USBD`, `DMA1_Channel1..7`, and `FLASH`/`SRAM` limits. Minor upstream comment typos (`L4244`, `L4291..4306`, `L6776`) do not affect generated bitmasks. |
| HAL Drivers & Config | `hal/*`, `py32f07x_hal_conf.h` | All required HAL modules (`GPIO`, `RCC`, `SPI`, `UART`, `EXTI`, `FLASH`, `PWR`, `CORTEX`, `TIM`, `DMA`) are enabled and `GPIOF`-aware. Only `py32f07x_hal_conf.h:80` should include `defined(ARDUINO_BRAVO_M7)` alongside `ARDUINO_MICROPETAL_UNO_R3` for fallback `HSE_VALUE = 24000000` hygiene. |
| Arduino Core Glue | `cores/micropetal/wiring.cpp` | **Needs `ARDUINO_BRAVO_M7` updates:** (1) add `__HAL_RCC_GPIOF_CLK_ENABLE()` in `init()`, (2) include `ARDUINO_BRAVO_M7` in `SystemClock_Config()`, (3) add 45-pin `boardPins[]` + `initVariant()` SPI2/MCP23S17 boot + virtual pin dispatch while preserving `#ifdef ARDUINO_MICROPETAL_UNO_R3` blocks. |
