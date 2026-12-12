# Bravo M7 Rebuild — PY32F071R1BU6TR + Dual-MCP23S17 Board

A clean-sheet, JLCPCB-ready 2-layer rebuild of the **Bravo M7** stack module powered by a 5 V-native **Puya PY32F071R1BU6TR** (QFN-64) MCU, dual **MCP23S17T-E/SS** SPI2 I/O expanders, an integrated **SL2.1A** USB 2.0 hub + **CH340N** USB-UART bridge, and automatic **TPS2116** power-path multiplexing.

It preserves the exact `139.70 × 91.44 mm` Bravo stack envelope, M3 mounting holes (`MH1–MH4`), and `2×20` stack headers (`H701`, `H702`), plus a centered `64.00 × 12.70 mm` bottom switch tab (`139.70 × 104.14 mm` overall) housing `SW3` (BOOT), `SW2` (MCU RST), `SW701` (MANUAL CLK), and `SW703` (SYS RST).

---

## Board Renders

| Top (Populated) | Top (Unpopulated) | Bottom |
| :---: | :---: | :---: |
| ![Top Populated](docs/images/top-populated.png) | ![Top Unpopulated](docs/images/top-unpopulated.png) | ![Bottom](docs/images/bottom.png) |

Schematic PDF: [`bravo_m7.pdf`](bravo_m7.pdf)

---

## JLCPCB Fabrication & Assembly Settings

| Parameter | Setting |
| :--- | :--- |
| **Layers** | 2-layer FR-4 (`F.Cu` / `B.Cu`) |
| **Board Thickness** | `1.6 mm` |
| **Board Dimensions** | `139.70 × 104.14 mm` (`139.70 × 91.44 mm` stack + `64.00 × 12.70 mm` bottom tab) |
| **PCBA Type** | **Standard PCBA** (required for `0.4 mm` pitch `PY32F071R1BU6TR` QFN-64) |
| **Assembly Side** | **Top Side Only (`F.Cu`)** — 83 populated SMT parts, 0 bottom-side SMT parts |
| **Soldermask / Silkscreen** | Matte Black or Green / White (5×5 mm JLCPCB QR placeholder reserved on `B.SilkS`) |

### Production Upload Package (`production/`)

| File | Purpose |
| :--- | :--- |
| [`production/Bravo_M7_gerbers.zip`](production/Bravo_M7_gerbers.zip) | 9 Protel Gerbers (`F/B.Cu`, `F/B.Paste`, `F/B.SilkS`, `F/B.Mask`, `Edge.Cuts`) + Excellon PTH/NPTH drills & maps |
| [`production/bom.csv`](production/bom.csv) | JLCPCB SMT BOM — 39 rows, 36 unique LCSC part numbers, 83 SMT placements (DNP & Manual THT excluded) |
| [`production/cpl.csv`](production/cpl.csv) | JLCPCB Pick-and-Place CPL — strict `83/83` 1:1 parity with `bom.csv`, 100% `Top` layer, verified Pin-1 rotations & `J2` centroid shift |
| [`production/netlist.ipc`](production/netlist.ipc) | IPC-D-356 bare-board electrical test netlist |

---

## Manual THT BOM (Hand-Solder After JLCPCB SMT Assembly)

These 5 through-hole connectors are intentionally excluded from `production/bom.csv` and `production/cpl.csv` (see [`docs/tht-bom.md`](docs/tht-bom.md) for LCSC part numbers, alternates, and 5-board ordering quantities):

| Ref | Value / Function | Footprint | Qty | Notes |
| :--- | :--- | :--- | :---: | :--- |
| `J1` | `SWD` (1×4 right-angle) | `PinHeader_1x04_P2.54mm_Horizontal` | 1 | Top edge, pins facing outward (`-Y`) for ST-Link / DAPLink |
| `J3` | `STACK PWR` (1×2 right-angle) | `PinHeader_1x02_P2.54mm_Horizontal` | 1 | Top edge, pins facing outward (`-Y`); bridges `+5V_LOCAL` ↔ `+5V_STACK` without disassembling stack |
| `J4` | `Barrel 7–12V` | `BarrelJack_Horizontal` | 1 | Standard `2.1 × 5.5 mm` center-positive DC barrel jack (top edge) |
| `H701` | `LH` (2×20 stack header) | `PinHeader_2x20_P2.54mm_Vertical` | 1 | Left Bravo stack bus header (Pin 1 at `(6.35, 21.59) mm`) |
| `H702` | `RH` (2×20 stack header) | `PinHeader_2x20_P2.54mm_Vertical` | 1 | Right Bravo stack bus header (Pin 1 at `(130.81, 21.59) mm`) |

*DNP parts (not populated): `R1` (optional USB pull-up), `TP1–TP6` (probe test points).*

---

## Pre-Order JLCPCB 3D SMT Preview Sign-Off Checklist

All Pin-1 rotations and local centroid offsets were verified against EasyEDA/JLCEDA footprints and KiCad 10 `.kicad_mod` geometry (see [`../docs/research/m7-lcsc-cpl-rotations.md`](../docs/research/m7-lcsc-cpl-rotations.md)). Before submitting a JLCPCB order, visually verify Pin-1 orientation in JLCPCB's 3D SMT assembly preview for:

- [ ] **`C7434411`** (`U1` — `PY32F071R1BU6TR` QFN-64, `+270°` offset)
- [ ] **`C128577`** (`U10`, `U11` — `MCP23S17T-E/SS` SSOP-28, `+270°` offset)
- [ ] **`C192893`** (`U4` — `SL2.1A` SOIC-16, `+270°` offset)
- [ ] **`C2977777`** (`U8` — `CH340N` SOIC-8, `+270°` offset)
- [ ] **`C368730`** (`Y2` — `K3A120002010` 12 MHz 3225 crystal, `0°` offset)
- [ ] Sanity-check **`C2894897`** (`J2` USB-C centroid alignment) and polarized parts (`D1–D5`, `U2`, `U3`, `U5`, `U6`, `U7`, `U9`, `Y1`, `SW2/SW3/SW701/SW703`).

---

## Local Build, Verification & Software

Run from the repository root (or inside `M7-Rebuild/`):

```bash
make -C M7-Rebuild production   # Export Gerbers zip, BOM, CPL, and IPC-D-356 netlist
make -C M7-Rebuild check        # Run KiCad ERC, DRC (--schematic-parity), and silkscreen audit
make -C M7-Rebuild test         # Run pure-Python tooling and live PCB invariant tests
make -C M7-Rebuild renders      # Refresh docs/images/*.png and bravo_m7.pdf
make -C M7-Rebuild lint         # Run ruff check & format verification
```

For firmware, BSP (`bravo_m7`), `BravoM7.h`, and the 10 ported Bravo test sketches, see [`software/README.md`](software/README.md).

---

## Design Research

- [`../docs/research/m7-underside-lipo-battery.md`](../docs/research/m7-underside-lipo-battery.md) — Underside 1S LiPo battery feasibility, power/runtime budget, architecture tradeoffs (`BQ25606` + `TPS61023` vs. `BQ25895`), and live JLCPCB/LCSC per-board cost estimate.
- [`../docs/research/m7-lcsc-cpl-rotations.md`](../docs/research/m7-lcsc-cpl-rotations.md) — Verified JLCPCB/EasyEDA Pin-1 rotations and local centroid offsets for M7 SMT parts.
- [`../docs/research/py32f071-hal-mcp23s17-boot.md`](../docs/research/py32f071-hal-mcp23s17-boot.md) — PY32F071 HAL, `MCP23S17` `SPI2` expander, and USB-HID ROM ISP boot reference.
