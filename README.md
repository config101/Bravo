# Bravo
Bravo is an 8bit computer project derived from Minimal CPU System by Carsten Herting (SLU4) and based on some concepts from Ben Eater's 8bit computer. Bravo has been developed in modules as an educational and fun project for people who are interested in building Homebrew computers. The project is presented in a series of videos which goes through logical design, hardware development, testing and programming.

Links:
Project's YouTube Channel:
https://www.youtube.com/channel/UCHP1mo5YA1Gy9c50hQemrQw

The complete Kit or PCBs for the project are available at:
https://8bitkits.com

Minimal CPU System by Carsten Herting (SLU4)
https://www.youtube.com/channel/UCXYQcMpUBT3aaQKfmAVJNow
https://github.com/slu4coder/Minimal-UART-CPU-System
https://minimal-cpu-system.boards.net/

Ben Eater's 8bit Computer
https://eater.net/
https://www.youtube.com/channel/UCS0N5baNlQWJCUrhCEo8WlA

## Update - April 2026
All PCB Gerber files have been released as part of this repository free of charge. You now have everything needed to build the project on your own. So, if you prefer, you can order PCBs using the provided files and source the parts yourself to complete the build.

A limited number of kits are still available in our store if you want to purchase all PCBs and parts at once and support the project. Thanks to the many fellow builders who have supported this project over the last couple of years.

Happy building!
Kaveh (CONFIG101)

## Hardware Design Review & Build Errata

Before ordering parts or assembling the boards from [Bravo_V1.0_BOM.xlsx](Bravo-V1.0/BOM/Bravo_V1.0_BOM.xlsx), please read the full [Hardware Design Review Report](HARDWARE_DESIGN_REVIEW.md). The Gerber files are ready for fabrication, but several BOM, resistor, and assembly fixes are strongly recommended:

- **Pre-order BOM corrections:**
  - Change `74HC174D` (SOIC-16 SMD) to **`SN74HC174N`** (PDIP-16) for M5 `U502`.
  - Order a **3.6864 MHz 5 V DIP-14 active CMOS oscillator** for M1 `X101` (the BOM labels it `CRYSTAL 3.6864 MHz`, but the PCB has no passive crystal oscillator circuit).
  - Fix `SST39SF040A` to **`SST39SF040-70-4C-PHE`** and `47 mf` to **`47 µF`**.
  - Specify a **600 mil wide** DIP-28 socket for `CY62256`, and source PDIP-14 **`SN74HC02N`** / `CD74HC02E` for `74HC02`.
  - The Excel BOM covers M1–M7 only—it omits the **Arduino Mega 2560** (for M7) and the entire standalone **Bravo-Flash Programmer** board (`Arduino Nano`, `2× SN74HC595N`, sockets, caps, and 32-pin 600 mil ZIF/DIP socket). Adjust M3 standoff length and quantity to match your stackable header height across all 6 inter-board gaps.
- **Recommended resistor substitutions (no PCB respin needed):**
  - **M1 `RA101`:** Use **`4.7 kΩ`–`10 kΩ`** instead of `470 Ω` to prevent overloading `74HC245` (`I_GND` abs max), `CY62256`, and `SST39SF040` on `BUS0–BUS7`.
  - **M6 `RA1–RA8`:** Use **`2.2 kΩ`–`4.7 kΩ`** (paired with high-efficiency 5 mm LEDs) instead of `470 Ω` to prevent `V_OH` droop on `SST39SF010A` microcode outputs and cut total stack current.
  - **M7 `R701`:** Use **`1 kΩ`** instead of `4.7 kΩ` to pull Mega D20 (`SDA`) cleanly below `V_IL(max)` against the Arduino Mega 2560's on-board 10 kΩ I2C pull-up.
- **Assembly & operation notes:**
  - **Header fitment:** M4 `H403`/`H404` FTDI headers have `0.762 mm` drills (use machined round-pin female strips—standard 0.64 mm square pins will not fit); M1–M7 2×20 stacking headers have `0.889 mm` drills (use stamped/flat-pin stackable headers).
  - **Simple board bodges:** Tie floating inputs `D0–D3` (pins 3–6) to GND on M5 `U501` (`74HC161`), and add a `100 nF` bypass capacitor across pins 16–32 on the underside of Flash Programmer `U3`.
  - **Power & clock safety:** Never plug USB into both M4 (FTDI) and M7 (Arduino Mega) simultaneously; remove M1 jumper `J101` whenever an Arduino sketch drives `CLK`; and configure `#RST` (D21) as open-drain in Mega sketches so pressing reset does not short D21 to GND.

## Bravo M7 Rebuild

A clean-sheet, JLCPCB-ready 2-layer rebuild of the **Bravo M7** stack controller powered by a 5 V-native **Puya PY32F071R1BU6TR** (QFN-64) MCU, dual **MCP23S17T-E/SS** `SPI2` I/O expanders, integrated **SL2.1A** USB 2.0 hub + **CH340N** USB-UART bridge, and automatic **TPS2116** power-path multiplexing lives in `M7-Rebuild/` (leaving `Bravo-V1.0/` untouched):

- **Hardware, JLCPCB Standard PCBA package & 3D renders:** [`M7-Rebuild/README.md`](M7-Rebuild/README.md)
- **Firmware BSP (`bravo_m7`), `BravoM7.h` library & 10 ported Bravo sketches:** [`M7-Rebuild/software/README.md`](M7-Rebuild/software/README.md)
- **Underside LiPo battery feasibility & JLCPCB/LCSC cost research:** [`docs/research/m7-underside-lipo-battery.md`](docs/research/m7-underside-lipo-battery.md)
