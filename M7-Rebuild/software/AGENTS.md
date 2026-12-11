# Bravo M7 & MicroPetal Software

- This is the canonical software directory inside `M7-Rebuild/`. Keep software here alongside the CAD (`../bravo_m7.kicad_sch`); do not create a separate software project.
- **Bravo M7 (`bravo_m7`)** targets non-E **`PY32F071R1BU6TR`** (QFN-64, 128 KB Flash / 16 KB SRAM) with dual `MCP23S17T-E/SS` SPI2 I/O expanders (`U10`/`U11`) and integrated `SL2.1A` USB hub + `CH340N` USB-UART bridge.
- **MicroPetal Uno Rev R3 (`micropetal_uno_r3`)** and **Rev R1 (`micropetal_uno`)** target non-E `PY32F071C1BU6` (QFN-48) and remain preserved intact; do not substitute F030/F072 device headers or imply F072 CAN support.
- After core/variant/library edits, run `python3 tools/check_hardware_mapping.py --rev bravo_m7` (with exported `../bravo_m7.kicad_sch` XML netlist) and `python3 tools/verify.py --skip-pio` (when `pio` is not installed); see `docs/VERIFICATION.md`.
- Keep `examples/Bravo_Part13_Control_Logic/` strictly `.ino`-only (desktop companion assets remain in `Bravo-V1.0/Arduino Sketches/Part13_Control_Logic/`).
- Never upload the compile-only `CompileSmoke` sketch as a first-run example. Physical tests remain pending until recorded in `docs/VERIFICATION.md`.
- Preserve third-party license notices. No secrets, host-specific configs, virtualenvs, or upstream `.git` directories in release archives.
