# MicroPetal Uno Rev R3 schematic analysis (with Rev R1 differences)

> **Bravo M7 readers:** This document covers MicroPetal Uno R1/R3. For Bravo M7 (`bravo_m7`, `PY32F071R1BU6TR` QFN-64, dual `MCP23S17`, `SL2.1A` USB hub + `CH340N`), see [`M7-Rebuild/README.md`](../../README.md) and [`PINOUT.md`](PINOUT.md).

Primary analysis is grounded in the promoted Rev R3 CAD files at the repository root (`../micropetal_uno_r3.kicad_sch` and `../micropetal_uno_r3.kicad_pcb`), exported with KiCad 10 CLI and checked against the software core via `tools/check_hardware_mapping.py --rev r3`. First-article PCBA bench characterization is tracked separately in [the Rev R3 bring-up test plan](../../docs/BRINGUP-TEST-PLAN.md); confirm arrived assembly markings match these source files before power-on.

## Zero-jumper power architecture (Rev R3)

Rev R3 eliminates all configuration jumpers (`JP1`, `JP3`–`JP6`, `JP8`) and the `2×3` `J3` header:

- **Fixed `+5V` MCU, `IOREF`, and `VCCA`:** `U1` (`PY32F071C1BU6`), `A1.2` (`IOREF`), `I2C1` pull-ups (`R5`/`R6`, `5.1 kΩ`), and `J1` SWD operate permanently at `+5V`. `VCCA` (`U1.9`) is filtered from `+5V` through ferrite bead `FB1` (`GZ1608D601TF`, `600 Ω @ 100 MHz`, `0.45 Ω` max DCR) and `C3` (`100 nF`), keeping `|+5V − VCCA| ≤ 2.25 mV` (`< 1 mV` typ). Because `VIH ≥ 0.7 × VCC = 3.5 V` at `5.0 V`, external `3.3 V` logic inputs require level shifting.
- **Automatic `VIN`-priority USB/barrel power mux (`U7` `TPS2116DRLR` + `U3` `LDL1117S50R`):**
  - **USB-only (`VIN` absent):** `J2` USB-C `VBUS` feeds `C19` (`100 nF`), `U5` (`SRV05-4`), and a permanent `500 mA` polyfuse `F1` (`VBUS_FUSED` with `C20` `1 µF`), then `U7` conducts `VBUS_FUSED` to `+5V` (`9.3 µF < 10.0 µF` total USB-side capacitance).
  - **`VIN` priority (`7–12 V` on `A1.8` or optional DNP barrel jack `J4`):** `U3` (`LDL1117S50R`, stabilized by `C14` `4.7 µF` + `C22` `1 µF` = `5.7 µF`) regulates `VIN` to `LDO_5V`. `U7` senses `LDO_5V` via `R21` (`10 kΩ`), `R22` (`3.3 kΩ`), and `R23` (`100 kΩ` hysteresis) and switches `+5V` to `LDO_5V` at `≥ 4.13 V` rising (`4.03 V` falling) with true reverse-current blocking back into `VBUS` — USB and `VIN` can remain connected simultaneously.
  - **`A1.8` (`VIN`) polarity & thermal limits:** Feeding `A1.8` directly bypasses `D1` (`1N4007` on `J4`) — observe polarity and **never exceed `12.0 V`**. With `U3`'s `137.77 mm²` `F.Cu` thermal pour (`≥ 120 mm²` gate), continuous `25 °C` `VIN` load limits are `~500 mA @ 7 V`, `~250 mA @ 9 V`, and `~145 mA @ 12 V`.
- **Regulated `+3V3` shield rail & active USB clamp:** `U2` (`TPMIC5504-3.3YM5`, `RθJA = 380 °C/W`) powers `A1.4` (`3V3`, keep continuous external shield draw **`≤ 150 mA @ 25 °C` / `≤ 100 mA @ 40 °C`**) and `D5` (`BAT54C`). `U6` (`CJ431`) + `R18` (`2 kΩ`) / `R19` (`5.1 kΩ`) + `R20` (`4.7 Ω` cathode damping) clamps `+3V3` at `~3.48 V` nom so `5 V` USB `D+`/`D-` TX clamp current cannot pump `+3V3` above safe limits.
- **Indicators & operating temperature:** Red power LEDs `D3` (`+5V`) and `D4` (`+3V3`); rated ambient operating range is **`-25 °C to +85 °C`**.

## Programming & debug (Rev R3)

- **Native USB-C ROM bootloader (`SW3` `BOOT` + `SW2` `RST`):** USB-C `D−`/`D+` connect via `R16`/`R17` (`47 Ω`) directly to `PA11`/`PA12` (`R2`/`R3` provide `5.1 kΩ` CC pull-downs; `R1` `1.5 kΩ` is DNP because `PY32F071` integrates an internal `D+` pull-up). There is **no USB-UART bridge**.
- **`SW3` (`BOOT`) + `SW2` (`RST`) workflow:** `SW3` pulls `PF8-BOOT0` high to `+5V` through `R4` (`5.1 kΩ`; `R15` `100 kΩ` pull-down), and `SW2` pulls `NRST` low (`R13` `5.1 kΩ` pull-up + `C16` `100 nF`). To enter Puya's factory USB-HID loader (`VID:PID = ffff:0448`, `puyaisp -t hid -f firmware.bin`), **hold `SW3` (`BOOT`), tap `SW2` (`RST`), and release `SW3`** (or hold `SW3` while plugging USB-C). After upload, tap `SW2` (`RST`) to boot the sketch. **`SW1` (`BTN`) is a user button on `PA8`, not `BOOT`.**

> **WARNING — `J1` SWD IS PERMANENTLY `5 V` LOGIC:** `J1` is a recessed left-edge `1×4` `2.54 mm` horizontal male header (`1: GND`, `2: SWCLK/PA14`, `3: SWDIO/PA13`, `4: +5V`, silkscreened `"SWD 5V!"` / `"J1 SWD 5V!"`). **Never connect a `3.3 V`-only, non-`5 V`-tolerant SWD probe to `J1`.** Leave debugger power output disconnected when USB or `VIN` powers the board.

## Clocks, headers, and peripherals (Rev R3)

- **Clocks:** `Y1` (`X322524MOB4SI`, `24 MHz`, `±10 ppm`, `C4`/`C5` `18 pF` C0G on `PF0`/`PF1`) supports `PLL ×2 = 48 MHz` (USB-ready default) and `PLL ×3 = 72 MHz` (`SYSCLK`). Optional `32.768 kHz` LSE `Y2` (`C7`/`C8` `15 pF` on `PC14`/`PC15`) is DNP.
- **`D2` user LED (`D13` / `PB13`):** Anode goes through **`2.2 kΩ` `R9`** to `+5V`, cathode to `PB13` (**`LOW` = ON**), giving crisp visibility at `5 V`. Shared with `SPI2_SCK`.
- **Dedicated `SW1` (`BTN` on `PA8`, `U1.29`, `BUTTON_BUILTIN = 24`):** Pulls `PA8` to `GND` with `R7 = 100 kΩ` pull-up to `+5V` and `C21 = 100 nF` debounce (`τ = 10 ms`). Use `pinMode(BUTTON_BUILTIN, INPUT)` to preserve the `10 ms` debounce.
- **Freed `D12` (`PB14`):** Dedicated `SPI2_MISO` / GPIO; no longer shared with `SW1`.
- **Freed `D8`/`D9` (`PB8`/`PB9`):** `U4` CAN transceiver is removed (`PY32F071` has no CAN controller). Both pins are general-purpose GPIO/PWM (`D8` `TIM16_CH1`, `D9` `TIM17_CH1`). Note that `D8` (`PB8`) shares `EXTI8` with `BUTTON_BUILTIN` (`PA8`).
- **Dedicated `SDA`/`SCL` (`PB11`/`PB10`, Arduino pins `22`/`23`):** `R5`/`R6` are `5.1 kΩ` pull-ups to `+5V`. Not shared with `A4`/`A5` (`JP4`/`JP5` are removed).
- **`SPI2`:** Maps to `D10` `SS`/`PB12`, `D11` `MOSI`/`PB15`, `D12` `MISO`/`PB14`, `D13` `SCK`/`PB13` (AF0).
- **`USART3` (`Serial`):** `D1` (`PB1`) has **no UART TX function**. `Serial` uses `USART3` RX on `D0`/`PB0` (AF10) and TX on `D2`/`PB2` (AF10). `PA9`/`PA10` are unused on `A1`.
- **`A0–A7` (`PA0–PA7`):** ADC channels 0–7 (`0..VCCA = 0..5 V`); `A4`/`A5` also have `DAC1` channels 1/2. No external `AREF` pin (`analogReference(DEFAULT)` is `VCCA`).
- **Symbol & test-point cleanup:** Rev R3 fixes legacy Rev R1's duplicate `U1` pin-35 `VSS` symbol bug (`U1.35` is `PF5` NC; `U1.49` is `VSS_EP`) and adds DNP bench test points `TP1` (`VBUS`), `TP2` (`LDO_5V`), `TP3` (`GND`), and `TP4` (`VCCA`).

## Legacy Rev R1 differences (`micropetal_uno`)

If working with an earlier **Rev R1 Founders Edition** board (`../MicroPetal_Uno.kicad_sch` in git history prior to `e7ad497`):

- **Jumpers & power isolation:** `JP3` selects `VCC` (`1–2 = +5V` default, `2–3 = +3V3`), `JP7` selects `VCCA` (`1–2 = VCC` default, `2–3 = +3V3`), `JP1` feeds USB `VBUS`, `JP6` feeds AMS1117 output, and `JP4`/`JP5` optionally link `A4`/`D12` and `A5`/`D13`. Disconnect power before changing jumpers and **never mix USB (`JP1`) with `VIN`/`AMS1117` (`JP6`)**.
- **`J3` boot header (replaces `SW3`):** `J3` is a `2×3` header (`1: VCC`, `2: +3V3`, `3: BOOT0`, `4: VCC`, `5: GND`, `6: +5V`). Fit a shunt across **`J3 3–4`** with power off (never short `5–6`) to enter USB-HID ROM ISP, then remove it after flashing.
- **Pin & peripheral differences:** `SW1` (`BTN`) is on `D12`/`PB14` (`R7 = 22 kΩ`, avoid pressing `BTN` during `SPI`); `D2` LED uses `22 kΩ` `R9` (dim); `U4` CAN transceiver remains connected to `D8`/`D9` (do not use `D8` PWM); `J1` SWD pin 4 follows selected `VCC`; clock runs from internal `8 MHz` HSI.

## References

- [Puya PY32F071 datasheet, V1.4](../../datasheets/PY32F071_Datasheet_V1.4.pdf) (archived locally in `datasheets/`, non-E `PY32F071`)
- [Puya ISP uploader (`puyaisp` 1.6.0)](https://github.com/wagiminator/MCU-Flash-Tools)
