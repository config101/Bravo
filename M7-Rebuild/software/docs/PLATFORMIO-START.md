# Start with PlatformIO in VS Code

> **Bravo M7 readers:** This guide is a MicroPetal Uno R1/R3 reference. For Bravo M7 (`bravo_m7`, `PY32F071R1BU6TR`), see [`M7-Rebuild/README.md`](../../README.md) and [`PINOUT.md`](PINOUT.md).

These instructions target **MicroPetal Uno Rev R3** (`micropetal_uno_r3`, `PY32F071C1BU6`) by default, with notes for legacy **MicroPetal Uno R1** (`micropetal_uno`). The board does not support `PY32F072` in this release.

Goal: compile and upload the blinking-LED program as a PlatformIO project.

**Status:** `examples/platformio` and `tests/platformio` compile for both `micropetal_uno_r3` and `micropetal_uno` under `tools/verify.py`. Physical Rev R3 bench upload/bring-up is pending first-article PCBA. On legacy Rev R1, `Blink` from `examples/platformio` was written and readback-verified on hardware with `puyaisp` (macOS, 23 November 2026); `pio run -t upload` executes the same command.

If using a repository checkout instead of the ZIP, open a terminal in its `software/` directory. All paths and commands below are relative to that directory.

## 1. Board preparation

Read [the Rev R3 schematic and power reference](SCHEMATIC-ANALYSIS.md) before power-on.

- **Rev R3:** Zero-jumper board (`+5V` fixed MCU/`IOREF`, automatic `VIN`-priority power mux). Use a USB-C data cable and keep shields disconnected for `Blink`. **Never connect a `3.3 V`-only SWD probe to `J1` (permanently `5 V`).**
- **Legacy Rev R1:** See [Legacy Rev R1 differences](SCHEMATIC-ANALYSIS.md#legacy-rev-r1-differences-micropetal_uno) (`JP3`/`JP7` `1–2`, `JP4`/`JP5`/`JP6` open, USB only).

## 2. Install tools

1. Install [VS Code](https://code.visualstudio.com/) and its **PlatformIO IDE** extension. Wait for initialization to finish.
2. Install [Python 3](https://www.python.org/downloads/), then extract the software ZIP (or use your repository `software/` folder) in a location you intend to keep.
3. Open a terminal in `software/` and run:

```sh
python3 tools/install.py --no-arduino
```

On Windows use `py -3 tools/install.py --no-arduino`. This installs the pinned GCC Arm toolchain and `puyaisp` without installing an Arduino sketchbook package. Skip this step if you already ran `install.py --sketchbook ...`.

4. In VS Code choose **File → Open Folder**, then select **`examples/platformio`** inside `software/`. Trust the local project if prompted.

Do not use the New Project wizard's Arduino Uno board selection; MicroPetal uses the custom local platform included in `platform/`.

## 3. Project files

`examples/platformio/platformio.ini` defaults to **Rev R3** and includes an environment for legacy **Rev R1**:

```ini
[platformio]
default_envs = micropetal_uno_r3

[env:micropetal_uno_r3]
platform = symlink://../../platform
board = micropetal_uno_r3
framework = arduino
monitor_speed = 115200

[env:micropetal_uno]
platform = symlink://../../platform
board = micropetal_uno
framework = arduino
monitor_speed = 115200
```

- **Clock override (`micropetal_uno_r3`):** `micropetal_uno_r3` defaults to `48000000L` (`24 MHz` HSE × `PLL ×2`, USB-ready). To select another clock mode, add `board_build.f_cpu = 72000000L` (`24 MHz` HSE × `PLL ×3`, no USB), `24000000L` (`24 MHz` HSE direct), or `8000000L` (internal HSI) under `[env:micropetal_uno_r3]`.
- **External project path:** For a project outside `software/examples/platformio`, replace `symlink://../../platform` with an absolute path (e.g. `symlink:///absolute/path/software/platform`, or on Windows `symlink://C:/path/software/platform`).

`src/main.cpp`:

```cpp
#include <Arduino.h>
void setup() { pinMode(LED_BUILTIN, OUTPUT); }
void loop() {
  digitalWrite(LED_BUILTIN, LED_ON);  delay(500);
  digitalWrite(LED_BUILTIN, LED_OFF); delay(500);
}
```

## 4. Build, then upload

Click **Build** in VS Code's PlatformIO toolbar (or run `pio run` in the PlatformIO terminal). The default binary is `.pio/build/micropetal_uno_r3/program.bin` (use `pio run -e micropetal_uno` for legacy Rev R1).

For upload on **Rev R3**:

1. Connect USB-C with a data cable.
2. **Hold `SW3` (`BOOT`), tap `SW2` (`RST`), then release `SW3`** (or hold `SW3` while plugging USB-C).
3. Click **Upload**, or run `pio run -t upload` (add `-e micropetal_uno` for R1).
4. After write/verify succeeds, tap **`SW2` (`RST`)** to start the sketch. Expect a crisp green blinking `D2` LED (`1 Hz`).

> **Legacy Rev R1:** Unplug USB, fit **`J3 3–4`** (`BOOT0 ↔ VCC`, never `5–6`), plug USB, run `pio run -e micropetal_uno -t upload`, then unplug USB and remove `J3 3–4` before reconnecting.

USB programming uses the factory **HID** loader (`ffff:0448`), not a serial port; no `upload_port` is required. `SW1` (`BTN`) is a user button (`PA8` on R3, `D12` on R1), not `BOOT`.

If needed, the direct uploader command from `software/` is:

```sh
tools/.venv/bin/puyaisp -t hid -f examples/platformio/.pio/build/micropetal_uno_r3/program.bin
```

Windows: `tools\.venv\Scripts\puyaisp.exe -t hid -f examples\platformio\.pio\build\micropetal_uno_r3\program.bin`.

## 5. More examples and Serial Monitor

Copy any sketch from `examples/` (`Button`, `ClockCheck`, `AnalogSerial`, `Fade`, `I2CScanner`, `SPILoopback`) into `src/main.cpp`, add `#include <Arduino.h>`, and build again. Keep only one `setup()` and `loop()` in the project. `tests/CompileSmoke/CompileSmoke.ino` (`tests/platformio`) is a **compile-only** integration check, not a first-run sketch for a populated board.

For serial messages, connect an external **`5 V`-tolerant USB-UART** adapter on Rev R3 (`3.3 V` adapter on R1 set to `3.3 V`): adapter RX → `D2` TX, adapter TX → `D0` RX, GND → GND; **leave adapter VCC disconnected**. Set `monitor_port` to that adapter's port and keep `monitor_speed = 115200`.

`I2C` uses dedicated `SDA`/`SCL` pins (`5.1 kΩ` pull-ups to `+5V` on R3). `SPI` uses `D10–D13`; on Rev R3 `D12` (`MISO`) is freed from `SW1`, so pressing `BTN` no longer interferes with `SPILoopback`. See [Pinout and limitations](PINOUT.md).

## If something fails

- **Unknown board/platform:** Open `examples/platformio` or verify your absolute `symlink://` path to `software/platform`.
- **Wrong board built:** Default environment is `micropetal_uno_r3`; pass `-e micropetal_uno` for legacy Rev R1.
- **Invalid `board_build.f_cpu`:** `micropetal_uno_r3` supports `48000000L`, `72000000L`, `24000000L`, and `8000000L`.
- **Uploader not found:** Rerun `tools/install.py --no-arduino` from `software/`; it writes `platform/upload-config.json`.
- **No USB-HID device:** Confirm a data cable and `SW3` + `SW2` (`J3 3–4` on R1). Refer to [Arduino troubleshooting](ARDUINO-START.md#troubleshooting) for Linux/Windows permissions.
- **Serial monitor shows no device:** MicroPetal USB is not a CDC serial port; use an external UART adapter on `D2`/`D0`.
- **Downloaded generic Puya platform instead:** Keep the supplied `symlink://` platform setting; generic F030 support is not an F071 port.
