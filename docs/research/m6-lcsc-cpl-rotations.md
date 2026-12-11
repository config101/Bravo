# Bravo M6 JLCPCB/EasyEDA Pin-1 Rotations and Centroid Offsets

Verified JLCPCB Pick-and-Place (`CPL`) rotation offsets and local centroid shifts `(rotation_offset_deg, dx_local_mm, dy_local_mm)` for all 10 rows (10 unique LCSC codes, 147 SMT placements) in `M6-Rebuild/jlcpcb_bom.csv`, relative to the stock KiCad 10 `.kicad_mod` footprints instantiated by `M6-Rebuild/bravo_m6.py` and `M6-Rebuild/bravo_m6_pcb.py`.

---

## Coordinate Conventions & Math

- **KiCad `.kicad_mod` & EasyEDA `dataStr` local frames:** Both use screen coordinates with `+X` right and `+Y` down (`1 EasyEDA unit = 10 mil = 0.254 mm`, relative to `head.x, head.y`).
- **KiCad `.pos` & JLCPCB CPL convention:** `kicad-cli pcb export pos` outputs Y-up board coordinates; JLCPCB CPL positive angles rotate **counter-clockwise (CCW)** when viewed from the top (`F.Cu`) side.
- **`M6-Rebuild/export_jlcpcb_cpl.py` transform:**
  - `Rotation = (raw_rot + rot_offset_deg) % 360`
  - `apply_centroid_offset(...)` converts `(dx_local, dy_local)` from KiCad's Y-down local footprint frame into KiCad's Y-up `.pos` frame.
- **Primary alignment check:** Rotating EasyEDA 0° pad coordinates CCW in Y-up by `rot_offset_deg` aligns every pad (and functional polarity `K`/`A` for LEDs) against KiCad 10's `.kicad_mod` files (`max_err <= 0.17 mm` across all 10 BOM parts, where residuals are purely IPC-vs-vendor pad length differences).

---

## Summary Table — Non-Passive M6 Parts (`LCSC_CORRECTIONS`)

| LCSC # | MPN / Value | Designators | KiCad 10 Footprint (`.kicad_mod` Pin-1 / Polarity) | EasyEDA 0° Package (Pin-1 / Polarity) | Verified `(rot, dx, dy)` | Max Pin Error | Notes & Sign-off |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `C50989` | `SN74AHCT541PWR` | `U1–U8` (8×) | `TSSOP-20_4.4x6.5mm_P0.65mm` (**TL** `(-2.8625, -2.925)`) | `TSSOP-20_L6.5-W4.4-P0.65-LS6.4-BL` (**BL** `(-2.9251, +2.8710)`) | **`(270.0, 0.0, 0.0)`** | `0.0085 mm` (20 pads) | Horizontal `-BL` -> +270° CCW to vertical `-TL`; **JLCPCB 3D preview sign-off REQUIRED** |
| `C84256` | `NCD0805R1` (Red) | `D1–D18` (18×) | `LED_0805_2012Metric` (`1=K` Left `(-0.9375, 0)`, `2=A` Right) | `LED0805-RD` (`1=-` Left `(-1.1001, 0)`, `2=+` Right) | **`(0.0, 0.0, 0.0)`** | `0.1626 mm` (2 pads) | Already verified `0°` on M7 (`D3, D4`) |
| `C2297` | `KT-0805G` (Green) | `D19–D28` (10×) | `LED_0805_2012Metric` (`1=K` Left, `2=A` Right) | `LED0805-R-RD` (`2=K(-)` Left `(-1.0503, 0)`, `1=A(+)` Right) | **`(0.0, 0.0, 0.0)`** | `0.1128 mm` (2 pads) | Already verified `0°` on M7 (`D2`); L12 `-` Left / `+` Right |
| `C2296` | `KT-0805Y` (Yellow) | `D29–D46` (18×) | `LED_0805_2012Metric` (`1=K` Left, `2=A` Right) | `LED0805-R-RD` (`2=-` Left `(-1.0503, 0)`, `1=+` Right) | **`(0.0, 0.0, 0.0)`** | `0.1128 mm` (2 pads) | Identical `LED0805-R-RD` geometry to `C2297`; **JLCPCB 3D preview sign-off REQUIRED** |
| `C965817` | `XL-2012UBC` (Blue) | `D47–D63` (17×) | `LED_0805_2012Metric` (`1=K` Left, `2=A` Right) | `LED0805-RD` (`1=K(-)` Left `(-1.1001, 0)`, `2=A(+)` Right) | **`(0.0, 0.0, 0.0)`** | `0.1626 mm` (2 pads) | Identical `LED0805-RD` geometry to `C84256`; **JLCPCB 3D preview sign-off REQUIRED** |
| `C34499` | `KT-0805W` (White) | `D64` (1×) | `LED_0805_2012Metric` (`1=K` Left, `2=A` Right) | `LED0805-R-RD` (`2=K(-)` Left `(-1.0503, 0)`, `1=A(+)` Right) | **`(0.0, 0.0, 0.0)`** | `0.1128 mm` (2 pads) | Identical `LED0805-R-RD` geometry to `C2297`; **JLCPCB 3D preview sign-off REQUIRED** |

---

## Per-Part Verification Details

### 1. `C50989` — `SN74AHCT541PWR` (`U1–U8`)
- **KiCad 10 (`Package_SO.pretty/TSSOP-20_4.4x6.5mm_P0.65mm.kicad_mod`):**
  - Origin `(0.0, 0.0)` at pad-box center. Vertical body: Pin `1` at `(-2.8625, -2.925)` (**TL**), pins `1..10` down Left (`x=-2.8625`), `11..20` up Right (`x=+2.8625`).
- **EasyEDA / JLCEDA (`TSSOP-20_L6.5-W4.4-P0.65-LS6.4-BL`):**
  - Origin `(0.0, 0.0)` at pad-box center. Horizontal body: Pin `1` (`OE1#`) at `(-2.9251, +2.8710)` (**BL**), pins `1..10` left-to-right across Bottom (`y=+2.8710`), `11..20` right-to-left across Top (`y=-2.8710`).
  - Polarity markers: `CIRCLE` on L3 (`(-3.559, +2.871)`), L12 (`(-2.925, +3.600)`), and L101 (`(-3.250, +3.200)`) — all at **Bottom-Left**.
  - Note on `SVGNODE`: EasyEDA embeds `c_rotation: "0,0,90"` on the 3D STEP node (identical to M7 `-BL` ICs `C7434411`, `C128577`, etc.). The 2D `PAD~` geometry governs JLCPCB 0° orientation.
- **Transform:** **+270.0° CCW** maps horizontal `-BL` to vertical `-TL` (`max_err = 0.0085 mm` across all 20 pads). Centroid offset `(0.0, 0.0)`.

### 2. 0805 LEDs (`C84256`, `C2297`, `C2296`, `C965817`, `C34499`)
- **KiCad 10 (`LED_SMD.pretty/LED_0805_2012Metric.kicad_mod`):**
  - Origin `(0.0, 0.0)`. Pin `1` (`K`, Cathode) at `(-0.9375, 0.0)` (Left), Pin `2` (`A`, Anode) at `(+0.9375, 0.0)` (Right). Silkscreen cathode U-bar wraps around the Left pad.
- **EasyEDA `LED0805-RD` (`C84256` Red, `C965817` Blue):**
  - Origin `(0.0, 0.0)`. Pin `1` (`-` / `K`) at `(-1.1001, 0.0)` (Left), Pin `2` (`+` / `A`) at `(+1.1000, 0.0)` (Right). Layer 12 `SOLIDREGION` draws `-` on Left and `+` on Right.
  - Transform: **`(0.0, 0.0, 0.0)`** (`max_err = 0.1626 mm`).
- **EasyEDA `LED0805-R-RD` (`C2297` Green, `C2296` Yellow, `C34499` White):**
  - Origin `(0.0, 0.0)`. EasyEDA numbers the pins in reverse (`2 = K/-` on Left `(-1.0503, 0.0)`, `1 = A/+` on Right `(+1.0503, 0.0)`), so physical cathode is still on the **Left** and anode is on the **Right**, confirmed by both symbol pin names (`K`/`-` = pin 2, `A`/`+` = pin 1) and Layer 12 `SOLIDREGION` (`-` bar on Left, `+` cross on Right).
  - Transform: **`(0.0, 0.0, 0.0)`** (`max_err = 0.1128 mm` by functional polarity `K->K`, `A->A`).

### 3. Symmetric 2-Pin Passives (4 codes, 75 parts)
All 4 passive BOM entries are non-polarized, symmetric 2-pad components with pad-box center `(0.0, 0.0)` and pads along the horizontal `X` axis (`y = 0`), safely resolving to `(0.0, 0.0, 0.0)`:
- `C14663` (`100nF`, `C1–C8`, `C_0603_1608Metric` / EE `C0603`, `max_err = 0.0750 mm`)
- `C96123` (`47uF`, `C9–C10`, `C_1206_3216Metric` / EE `C1206`, `max_err = 0.1176 mm`)
- `C4190` (`2.2k`, `R1–R54`, `R_0603_1608Metric` / EE `R0603`, `max_err = 0.0716 mm`)
- `C25804` (`10k`, `R55–R65`, `R_0603_1608Metric` / EE `R0603`, `max_err = 0.0716 mm`)

---

## Pre-Order JLCPCB 3D SMT Assembly Preview Sign-Off

Visual inspection in JLCPCB's 3D SMT assembly preview is **REQUIRED** before ordering for:
- **Mandatory (new M6 parts):** `C50989` (`U1–U8` Pin-1 dot orientation), `C2296` (`D29–D46` Yellow LED cathode), `C965817` (`D47–D63` Blue LED cathode), `C34499` (`D64` White LED cathode).
- **Recommended sanity check (previously verified on M7):** `C84256` (`D1–D18` Red LEDs), `C2297` (`D19–D28` Green LEDs).

---

## Primary Sources Cited

- **KiCad 10 Footprints (`/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/`):** `Package_SO.pretty/TSSOP-20_4.4x6.5mm_P0.65mm.kicad_mod`, `LED_SMD.pretty/LED_0805_2012Metric.kicad_mod`, `Capacitor_SMD.pretty/C_0603_1608Metric.kicad_mod`, `Capacitor_SMD.pretty/C_1206_3216Metric.kicad_mod`, `Resistor_SMD.pretty/R_0603_1608Metric.kicad_mod`.
- **Repository Sources:** `M6-Rebuild/jlcpcb_bom.csv`, `M6-Rebuild/bravo_m6.py`, `M6-Rebuild/bravo_m6_pcb.py`, `M6-Rebuild/export_jlcpcb_cpl.py`, `docs/research/m7-lcsc-cpl-rotations.md`.
- **JLCEDA / EasyEDA Official Library API:** `https://lceda.cn/api/products/<LCSC>/components?version=6.4.19.5` (queried for all 10 M6 BOM LCSC codes).
