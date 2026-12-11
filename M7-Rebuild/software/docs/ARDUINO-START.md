# Start with Arduino IDE

> **Bravo M7 readers:** This guide is a MicroPetal Uno R1/R3 reference. For Bravo M7 (`bravo_m7`, `PY32F071R1BU6TR`, dual `MCP23S17`, integrated `CH340N` UART), see [`M7-Rebuild/README.md`](../../README.md) and [`PINOUT.md`](PINOUT.md).

These instructions target **MicroPetal Uno Rev R3** (`micropetal_uno_r3`, `PY32F071C1BU6`) by default, with callouts where legacy **MicroPetal Uno R1** (`micropetal_uno`) differs. The board does not support `PY32F072` in this release.

You will make MicroPetal's green LED (`D2`) blink. No breadboard or extra LED is needed.

**Status:** All examples compile with `arduino-cli` (`24/24` checks pass in `tools/verify.py`). Physical Rev R3 bench bring-up (including `ClockCheck` for `Y1` `24 MHz` HSE) is pending first-article PCBA. On legacy Rev R1, `Blink` was written and readback-verified through the factory USB-HID loader on macOS (23 November 2026); IDE Upload buttons and Windows/Linux hosts remain to be confirmed on hardware.

If using a repository checkout instead of the ZIP, open a terminal in its `software/` directory. All paths and commands below are relative to that directory.

## 1. Prepare the board (before USB)

Read [the Rev R3 schematic and power reference](SCHEMATIC-ANALYSIS.md).

- **Rev R3:** Zero-jumper board — no jumpers or shunts to check. Use a USB-C **data** cable (not a charge-only cable) and leave Arduino shields disconnected for `Blink` (since `D2` LED is on `D13`). Note that `IOREF`, `SDA`/`SCL`, GPIOs, and the recessed `J1` SWD header operate permanently at **`5 V`**. **Never connect a `3.3 V`-only SWD probe to `J1`.**
- **Legacy Rev R1:** See [Legacy Rev R1 differences](SCHEMATIC-ANALYSIS.md#legacy-rev-r1-differences-micropetal_uno) (`JP3`/`JP7` `1–2`, `JP4`/`JP5`/`JP6` open, USB only with no `VIN`/barrel power).

## 2. Install the software (once)

1. Install [Arduino IDE](https://www.arduino.cc/en/software/) and [Python 3](https://www.python.org/downloads/). On Windows enable the Python launcher when installing.
2. Extract the MicroPetal software ZIP (or use your repository `software/` directory). Keep this folder: it holds the upload tool used by Arduino.
3. Open Arduino IDE → **Preferences** (Settings on some macOS versions) and copy **Sketchbook location**. Close Arduino IDE.
4. Open Terminal / PowerShell in the `software/` folder and run:

macOS/Linux:

```sh
python3 tools/install.py --sketchbook "/your/Arduino/sketchbook"
```

Windows:

```powershell
py -3 tools/install.py --sketchbook "C:\Users\YourName\Documents\Arduino"
```

The script downloads the compiler and installs `puyaisp` into `tools/.venv`, copies the board support to your sketchbook's `hardware/micropetal/py32` folder, and preserves any older install under `micropetal-backups`. Host installation was tested on Apple Silicon only; Windows/Linux need confirmation.

5. Reopen Arduino IDE and choose **Tools → Board → MicroPetal PY32F071 → MicroPetal Uno R3 (PY32F071, experimental)** (or **MicroPetal Uno R1** for legacy R1). Do **not** select Arduino Uno.
6. *(Rev R3 only)* Check **Tools → Clock Source**:
   - **`48 MHz (24 MHz HSE x PLL x2, USB-ready)`** *(default)* — recommended; required for future application-mode USB.
   - `72 MHz (24 MHz HSE x PLL x3, no USB)` — maximum CPU speed without application-mode USB.
   - `24 MHz (24 MHz HSE direct)` — external crystal without PLL.
   - `8 MHz (Internal HSI)` — internal RC oscillator.
   If the `24 MHz` crystal (`Y1`) fails to start, Rev R3 automatically falls back to `8 MHz` HSI rather than hanging.

There is no public Boards Manager URL yet, and no “Burn Bootloader” step is required.

## 3. Open and check Blink

Choose **File → Examples → MicroPetal → Blink**, or open `examples/Blink/Blink.ino`:

```cpp
void setup() { pinMode(LED_BUILTIN, OUTPUT); }
void loop() {
  digitalWrite(LED_BUILTIN, LED_ON);  delay(500);
  digitalWrite(LED_BUILTIN, LED_OFF); delay(500);
}
```

Click **Verify** (the check mark). It should compile. Unlike an Uno, this board's LED is active-low: `LED_ON` means `LOW`. On Rev R3 (`R9 = 2.2 kΩ`) the green `D2` LED is crisp and bright; on legacy Rev R1 (`R9 = 22 kΩ`) it is faint.

## 4. Put the board in upload mode and flash

**Rev R3 (`SW3` `BOOT` + `SW2` `RST`):**

1. Connect the board over USB-C using a data cable.
2. **Hold `SW3` (`BOOT`), tap `SW2` (`RST`), then release `SW3`** (or hold `SW3` while plugging USB-C). The ROM loader enumerates as a USB-HID device (`VID:PID = ffff:0448`), not a serial COM port.
3. Click **Upload** (right arrow). The recipe runs `puyaisp -t hid -f ...bin` without needing a serial port selected.
4. After upload succeeds, tap **`SW2` (`RST`)** to boot `Blink` (`1 Hz` on `D2`).

> **Legacy Rev R1:** Disconnect USB, fit a shunt between **`J3` pins 3 and 4** (`BOOT0 ↔ VCC`; never short `5–6`), reconnect USB, click **Upload**, then disconnect USB and remove `J3 3–4` before reconnecting.

**`SW1` (`BTN`) is a user button (`PA8` on R3, `D12` on R1), not `BOOT`. No serial port selection is needed for HID upload.** The ROM loader remains in silicon, so you can repeat these steps even after a bad sketch.

## 5. Try Button, ClockCheck, and AnalogSerial

- **Button (`examples/Button/Button.ino`):** Uses `pinMode(BUTTON_BUILTIN, INPUT)` so pressing `SW1` (`BTN`) lights `D2` (`LED_BUILTIN`). On Rev R3, `SW1` is on dedicated `PA8` (pin `24`, `10 ms` RC debounce) and is safe to use during `SPI` transfers; on legacy Rev R1, avoid pressing `BTN` during `SPI` because it shares `D12` (`MISO`).
- **ClockCheck (`examples/ClockCheck/ClockCheck.ino`, Rev R3 `Y1` verification):** Open **File → Examples → MicroPetal → ClockCheck** and upload it to test `Y1` (`24 MHz` HSE):
  - **Double-blink heartbeat** on `D2` = `PASS_HSE` (`24 MHz` HSE/PLL locked at target `F_CPU`).
  - **Rapid `10 Hz` flutter** on `D2` = `FALLBACK_HSI` (HSE/PLL failed, running on `8 MHz` HSI fallback).
  - Connect an external USB-UART adapter (`D2` TX, `115200` 8N1) to read the exact `RCC->CFGR` clock source, `PLLSRC`, `PLLMUL`, and `SystemCoreClock`.
- **AnalogSerial (`examples/AnalogSerial/AnalogSerial.ino`):** Connect a `10 kΩ` potentiometer's ends to **`5V` and `GND`** on Rev R3 (`VCCA = +5V`, or `3V3` and `GND` for a `0..3.3 V` subrange), wiper to `A0`. Connect a **`5 V`-tolerant USB-UART adapter** on Rev R3 (`3.3 V` adapter on R1 set to `3.3 V`):

| Adapter | MicroPetal |
|---|---|
| RX | `D2` (TX) |
| TX (optional, for input) | `D0` (RX) |
| GND | `GND` |
| VCC | **Leave disconnected**; power board from USB-C |

Open Serial Monitor on the **adapter's** port at `115200` baud. `Serial` is `USART3` on `D2`/`D0`, **not native USB and not `D1`/`D0`**. Values are `0–1023` by default; `analogReadResolution(12)` selects `0–4095`.

## Troubleshooting

- **Board absent from menu:** Check Sketchbook location, restart IDE, and confirm `hardware/micropetal/py32/boards.txt` exists there.
- **Compiler/uploader missing:** Rerun `tools/install.py` from the final folder; moving the folder afterward breaks absolute tool paths.
- **No HID device (`ffff:0448`):** Check the USB-C data cable and repeat **hold `SW3` (`BOOT`) + tap `SW2` (`RST`)** (or hold `SW3` while plugging USB-C). On legacy R1, check `J3 3–4` and `JP3`. `SW1` (`BTN`) does not enter ISP.
- **Port menu empty:** Normal for factory HID programming; only an optional external UART adapter creates a serial port.
- **Upload denied on Linux/Windows:** On Linux, install a udev rule for USB `ffff:0448` / `hidraw` access and replug. On Windows, keep the HID driver (do not replace it with a serial driver).
- **`ClockCheck` flutters at `10 Hz`:** Board fell back to `8 MHz` HSI; inspect `Y1`/`C4`/`C5` solder joints or read `ClockCheck` output on `D2` TX.
- **LED dim or reversed:** Active-low (`LED_ON` / `LED_OFF`). Crisp `2.2 kΩ` on Rev R3; faint `22 kΩ` on legacy Rev R1.
- **No serial text:** Use `D2` TX (not `D1`), `115200` baud, common `GND`, and `5 V`-tolerant RX on Rev R3.

See [pinout and API limits](PINOUT.md) before reusing an Uno shield or AVR-specific library.
