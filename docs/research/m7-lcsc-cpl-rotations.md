# Bravo M7 JLCPCB/EasyEDA Pin-1 Rotations and Centroid Offsets

Verified JLCPCB Pick-and-Place (`CPL`) rotation offsets and local centroid shifts `(rotation_offset_deg, dx_local_mm, dy_local_mm)` for all 39 rows (36 unique LCSC codes, 82 SMT placements) in `M7-Rebuild/jlcpcb_bom.csv`, relative to the stock KiCad 10 `.kicad_mod` footprints instantiated by `M7-Rebuild/bravo_m7.py` and `M7-Rebuild/bravo_m7_pcb.py`.

> [!CAUTION]
> **Critical catch on `C7434411` (`U1`, `PY32F071R1BU6TR`):** `M7-Rebuild/TODO.md` (line 62) assumed `C7434411: (0.0, 0.0, 0.0)` by analogy with the R3 `VQFN-48` MCU (`C7434410`, `-TL`). Primary JLCEDA footprint inspection shows `C7434411` uses `QFN-64_L8.0-W8.0-P0.40-BL-EP6.5` (**`-BL`**, Pin 1 at Bottom-Left `(-3.0, +3.95)` mm Y-down), whereas KiCad `QFN-64-1EP_8x8mm_P0.4mm_EP6.5x6.5mm` places Pin 1 at **Top-Left (`-TL`)** `(-3.95, -3.0)` mm Y-down. `C7434411` requires **`(270.0, 0.0, 0.0)`** (+270° CCW). Leaving it at `0.0°` would rotate `U1` 90°; letting it hit the `("QFN-", 90.0)` fallback would rotate `U1` **180°**.

---

## Coordinate Conventions & Math

- **KiCad `.kicad_mod` & EasyEDA `dataStr` local frames:** Both use screen coordinates with `+X` right and `+Y` down (`1 EasyEDA unit = 10 mil = 0.254 mm`, relative to `head.x, head.y`).
- **KiCad `.pos` & JLCPCB CPL convention:** `kicad-cli pcb export pos` outputs Y-up board coordinates; JLCPCB CPL positive angles rotate **counter-clockwise (CCW)** when viewed from the top (`F.Cu`) side.
- **`M7-Rebuild/export_jlcpcb_cpl.py` transform:**
  - `Rotation = (raw_rot + rot_offset_deg) % 360`
  - `apply_centroid_offset(...)` converts `(dx_local, dy_local)` from KiCad's Y-down local footprint frame into KiCad's Y-up `.pos` frame (`Top`: `dx_pos = dx_local*cos(r) + dy_local*sin(r)`, `dy_pos = dx_local*sin(r) - dy_local*cos(r)`).
- **Primary alignment check:** Rotating EasyEDA 0° pad coordinates CCW in Y-up by `rot_offset_deg` and shifting by `(dx_local, dy_local)` yields exact pin-to-pin alignment against every pad in KiCad 10's `.kicad_mod` files (`max_err <= 0.40 mm` across all 19 non-passive/mechanical parts, where sub-0.4 mm residuals are purely IPC-vs-vendor outer pad length differences).

---

## Summary Table — New M7 Parts Not Yet in `LCSC_CORRECTIONS`

| LCSC # | MPN / Value | Designators | KiCad 10 Footprint (`.kicad_mod` Pin-1) | EasyEDA 0° Package (Pin-1) | Verified `(rot, dx, dy)` | Max Pin Error | Fallback if Omitted | Confidence & Sign-off |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `C7434411` | `PY32F071R1BU6TR` | `U1` | `QFN-64-1EP_8x8mm_P0.4mm_EP6.5x6.5mm` (**TL** `(-3.95, -3.0)`) | `QFN-64_L8.0-W8.0-P0.40-BL-EP6.5` (**BL** `(-3.0, +3.95)`) | **`(270.0, 0.0, 0.0)`** | `0.0001 mm` (65 pads) | `90.0°` (`QFN-` prefix — **180° WRONG**) | High (API + `.kicad_mod` verified); **JLCPCB 3D preview sign-off REQUIRED** |
| `C128577` | `MCP23S17T-E/SS` | `U10, U11` | `SSOP-28_5.3x10.2mm_P0.65mm` (**TL** `(-3.5, -4.225)`) | `SSOP-28_L10.2-W5.3-P0.65-LS7.8-BL` (**BL** `(-4.225, +3.455)`) | **`(270.0, 0.0, 0.0)`** | `0.0448 mm` (28 pads) | `0.0°` (**90° WRONG**) | High (API + `.kicad_mod` verified); **JLCPCB 3D preview sign-off REQUIRED** |
| `C192893` | `SL2.1A` | `U4` | `SOIC-16_3.9x9.9mm_P1.27mm` (**TL** `(-2.475, -4.445)`) | `SOP-16_L10.0-W3.9-P1.27-LS6.0-BL` (**BL** `(-4.445, +2.873)`) | **`(270.0, 0.0, 0.0)`** | `0.3975 mm` (16 pads) | `0.0°` (**90° WRONG**) | High (API + `.kicad_mod` verified); **JLCPCB 3D preview sign-off REQUIRED** |
| `C2977777` | `CH340N` | `U8` | `SOIC-8_3.9x4.9mm_P1.27mm` (**TL** `(-2.475, -1.905)`) | `SOP-8_L4.9-W3.9-P1.27-LS6.0-BL` (**BL** `(-1.905, +2.683)`) | **`(270.0, 0.0, 0.0)`** | `0.2075 mm` (8 pads) | `0.0°` (**90° WRONG**) | High (API + `.kicad_mod` verified); **JLCPCB 3D preview sign-off REQUIRED** |
| `C368730` | `K3A120002010` (12 MHz) | `Y2` | `Crystal_SMD_3225-4Pin_3.2x2.5mm` (**BL** `(-1.1, +0.85)`) | `CRYSTAL-SMD_4P-L3.2-W2.5-BL` (**BL** `(-1.100, +0.85)`) | **`(0.0, 0.0, 0.0)`** | `0.0001 mm` (4 pads) | `0.0°` (matches) | High (API + `.kicad_mod` + pinout verified); **JLCPCB 3D preview sign-off REQUIRED** |

---

## Per-Part Pin-1 & Centroid Verification (5 New M7 Parts)

### 1. `C7434411` — `PY32F071R1BU6TR` (`U1`)
- **KiCad 10 footprint (`Package_DFN_QFN.pretty/QFN-64-1EP_8x8mm_P0.4mm_EP6.5x6.5mm.kicad_mod`):**
  - Origin `(0.0, 0.0)` centered on exposed pad `65` (`6.5 × 6.5 mm`).
  - Pin `1` at `(-3.95, -3.0)` (Left edge, top-most = **TL**); pins run CCW: `1..16` down Left (`x=-3.95, y=-3.0..+3.0`), `17..32` across Bottom (`y=+3.95`), `33..48` up Right (`x=+3.95`), `49..64` right-to-left across Top (`y=-3.95`).
- **EasyEDA / JLCEDA footprint (`QFN-64_L8.0-W8.0-P0.40-BL-EP6.5`):**
  - Origin `head=(4000, 3000)` centered on pad `65` `(0.0, 0.0)` (`6.5 × 6.5 mm`).
  - Pin `1` at `(-3.0, +3.95)` mm Y-down (Bottom edge, left-most = **BL**); pins run CCW: `1..16` left-to-right across Bottom (`y=+3.95`), `17..32` up Right (`x=+3.95`), `33..48` right-to-left across Top (`y=-3.95`), `49..64` down Left (`x=-3.95`).
  - Polarity markers: `CIRCLE` on layer `101` at `(-4.0, +4.0)` mm, layer `12` at `(-3.0, +4.3)` mm, layer `3` (TopSilk) at `(-3.0, +4.54)` mm — all at **Bottom-Left**.
  - Note on `SVGNODE` 3D model: EasyEDA embeds `c_rotation: "0,0,90"` on the 3D STEP node (just as `C7434410` had `c_rotation: "0,0,270"`, `C3021093` had `"0,0,90"`, and `C3113` had `"0,0,90"`). Consistent with all existing verified entries in `export_jlcpcb_cpl.py`, the 2D `PAD~` geometry governs JLCPCB 0° orientation, not `SVGNODE.c_rotation`.
- **Transform:** Rotating EasyEDA `-BL` by **+270.0° CCW** in Y-up maps `(x, y_up) -> (y_up, -x)`, sending Pin `1` `(-3.0, -3.95)` Y-up to `(-3.95, +3.0)` Y-up = `(-3.95, -3.0)` Y-down. All 65 pads align to `max_err = 0.0001 mm`. Centroid offset `(0.0, 0.0)`.
- **JLC status:** Extended part (`stockCount = 260`, `canPresaleNumber = 240` at query time).

### 2. `C128577` — `MCP23S17T-E/SS` (`U10`, `U11`)
- **KiCad 10 footprint (`Package_SO.pretty/SSOP-28_5.3x10.2mm_P0.65mm.kicad_mod`):**
  - Origin `(0.0, 0.0)` (pad-center bbox `(0.0, 0.0)`). Vertical body: Pin `1` at `(-3.5, -4.225)` (**TL**), `1..14` down Left, `15..28` up Right.
- **EasyEDA / JLCEDA footprint (`SSOP-28_L10.2-W5.3-P0.65-LS7.8-BL`):**
  - Origin `(4000, 3000)` = `(0.0, 0.0)` pad center. Horizontal body: Pin `1` at `(-4.225, +3.4552)` (**BL**), `1..14` across Bottom (`y=+3.4552`), `15..28` across Top (`y=-3.4552`). Polarity markers on layers `101`/`12` at Bottom-Left.
- **Transform:** **+270.0° CCW** rotates horizontal `-BL` to vertical `-TL`, aligning all 28 pads (`max_err = 0.0448 mm`, purely `7.8/2` vs `3.5` lead-span diff). `U10` (`raw_rot=0°`) -> CPL `270°`; `U11` (`raw_rot=180°`) -> CPL `90°`.

### 3. `C192893` — `SL2.1A` (`U4`)
- **KiCad 10 footprint (`Package_SO.pretty/SOIC-16_3.9x9.9mm_P1.27mm.kicad_mod`):**
  - Origin `(0.0, 0.0)`. Vertical body: Pin `1` at `(-2.475, -4.445)` (**TL**), `1..8` down Left, `9..16` up Right.
- **EasyEDA / JLCEDA footprint (`SOP-16_L10.0-W3.9-P1.27-LS6.0-BL`):**
  - Origin `(0.0, 0.0)`. Horizontal body: Pin `1` at `(-4.445, +2.8725)` (**BL**), `1..8` across Bottom (`y=+2.8725`), `9..16` across Top (`y=-2.8725`). Polarity markers at Bottom-Left.
- **Transform:** **+270.0° CCW** rotates horizontal `-BL` to vertical `-TL` (`max_err = 0.3975 mm` due to `LS=6.0` vs KiCad `4.95 mm` pad-center span). `U4` (`raw_rot=180°`) -> CPL `90°`.

### 4. `C2977777` — `CH340N` (`U8`)
- **KiCad 10 footprint (`Package_SO.pretty/SOIC-8_3.9x4.9mm_P1.27mm.kicad_mod`):**
  - Origin `(0.0, 0.0)`. Vertical body: Pin `1` at `(-2.475, -1.905)` (**TL**), `1..4` down Left, `5..8` up Right.
- **EasyEDA / JLCEDA footprint (`SOP-8_L4.9-W3.9-P1.27-LS6.0-BL`):**
  - Origin `(0.0, 0.0)`. Horizontal body: Pin `1` at `(-1.905, +2.6825)` (**BL**), `1..4` across Bottom (`y=+2.6825`), `5..8` across Top (`y=-2.6825`). Polarity markers at Bottom-Left.
- **Transform:** **+270.0° CCW** rotates horizontal `-BL` to vertical `-TL` (`max_err = 0.2075 mm` due to `LS` vs KiCad `4.95 mm` span). `U8` (`raw_rot=0°`) -> CPL `270°`.

### 5. `C368730` — `K3A120002010` 12 MHz Crystal (`Y2`)
- **KiCad 10 footprint (`Crystal.pretty/Crystal_SMD_3225-4Pin_3.2x2.5mm.kicad_mod`):**
  - Origin `(0.0, 0.0)`. Pad `1` (**BL** `(-1.1, +0.85)`), `2` (**BR** `(+1.1, +0.85)`), `3` (**TR** `(+1.1, -0.85)`), `4` (**TL** `(-1.1, -0.85)`). In `bravo_m7.py`, `Y2[1,3]` = `HUB_XIN/HUB_XOUT` and `Y2[2,4]` = `GND`.
- **EasyEDA / JLCEDA footprint (`CRYSTAL-SMD_4P-L3.2-W2.5-BL`):**
  - Identical footprint to `C70590` (`Y1`). Pad `1` (**BL** `(-1.1001, +0.85)`), `2` (**BR** `(+1.1001, +0.85)`), `3` (**TR** `(+1.1001, -0.85)`), `4` (**TL** `(-1.1001, -0.85)`). Standard 3225 4-pad crystal pinout places active crystal terminals on diagonal pins `1 & 3` and metal-lid GND on `2 & 4`.
- **Transform:** **`(0.0, 0.0, 0.0)`** (`max_err = 0.0001 mm` across all 4 pads).

---

## Full 39-Row BOM Audit (`M7-Rebuild/jlcpcb_bom.csv`)

`M7-Rebuild/jlcpcb_bom.csv` has **39 rows**, **36 unique LCSC codes**, and **82 populated SMT parts** (`R1`, `TP1..TP6` are DNP; `J1`, `J3`, `J4`, `H701`, `H702` are Manual THT; `MH1..MH4`, `FID1..FID4` are mechanical/fiducials).

### A. Existing `LCSC_CORRECTIONS` Entries Present on M7 (13 codes, 16 rows, 18 parts) — All Re-Verified

| LCSC # | MPN / Part | Designator(s) | KiCad Footprint | EasyEDA Package | Verified `(rot, dx, dy)` | Max Pin Error / Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `C13585` | `CL31A106KBHNNNE` | `C13` | `C_1206_3216Metric` | `C1206` | `(0.0, 0.0, 0.0)` | Symmetric 2-pin MLCC (`center=(0,0)`) |
| `C95872` | `M7` (`1N4007`) | `D1` | `D_SMA` | `SMA_L4.3-W2.6-LS5.2-RD` | `(0.0, 0.0, 0.0)` | `0.1999 mm`; Pin 1=`K` (`-`, left) in both |
| `C2297` | `KT-0805G` (Green) | `D2` | `LED_0805_2012Metric` | `LED0805-R-RD` | `(0.0, 0.0, 0.0)` | `0.1128 mm`; EE numbers `1=A(+)` right, `2=K(-)` left (`SOLIDREGION` `-` left, `+` right), matching KiCad `1=K` left, `2=A` right |
| `C84256` | `NCD0805R1` (Red) | `D3, D4` | `LED_0805_2012Metric` | `LED0805-RD` | `(0.0, 0.0, 0.0)` | `0.1626 mm`; Pin 1=`-`(K) left, Pin 2=`+`(A) right |
| `C22466350` | `BAT54C` | `D5` | `SOT-23` | `SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BL-1` | `(270.0, 0.0, 0.0)` | `0.0625 mm`; `-BL` -> +270° CCW to KiCad `-TL` |
| `C2894897` | `HC-TYPE-C-16P-01A` | `J2` | `USB_C_Receptacle_HCTL_HC-TYPE-C-16P-01A` | `USB-C-SMD_HC-TYPE-C-16P-01A` | `(0.0, 0.0, -1.335)` | `0.0002 mm` across all 16 SMD/shield pads; KiCad `A5` at `y=-3.745` vs EE `y=-2.410` (`dy_local = -1.335 mm`) |
| `C318884` | `TS-1187A-B-A-B` | `SW2, SW3, SW701, SW703` | `SW_SPST_TL3342` | `SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5` | `(0.0, 0.0, 0.0)` | `0.1582 mm`; EE pins 1-2 (top pair) & 3-4 (bottom pair) match KiCad pin 1 (top pair) & pin 2 (bottom pair) |
| `C3021093` | `TPMIC5504-3.3YM5` | `U2` | `SOT-23-5` | `SOT-23-5_L2.9-W1.6-P0.95-LS2.8-BR` | `(180.0, 0.0, 0.0)` | `0.0375 mm`; `-BR` -> +180° to KiCad `-TL` |
| `C970558` | `LDL1117S50R` | `U3` | `SOT-223-3_TabPin2` | `SOT-223-3_L6.5-W3.4-P2.30-LS7.0-BR` | `(180.0, 0.0, 0.0)` | `0.1801 mm`; `-BR` -> +180° to KiCad `-TL` |
| `C20615829` | `SRV05-4A` | `U5` | `SOT-23-6` | `SOT-23-6_L2.9-W1.6-P0.95-LS2.9-BL` | `(270.0, 0.0, 0.0)` | `0.0116 mm`; `-BL` -> +270° CCW to KiCad `-TL` |
| `C3113` | `CJ431` | `U6` | `SOT-23` | `SOT-23-3_L2.9-W1.6-P1.90-LS2.8-BR` | `(180.0, 0.0, 0.0)` | `0.2976 mm`; `-BR` -> +180° to KiCad `-TL` |
| `C3235557` | `TPS2116DRLR` | `U7, U9` | `SOT-583-8` | `SOT-583-8_L2.1-W1.6-P0.50-LS1.6-BL` | `(270.0, 0.0, 0.0)` | `0.0999 mm`; `-BL` -> +270° CCW to KiCad `-TL` |
| `C70590` | `X322524MOB4SI` | `Y1` | `Crystal_SMD_3225-4Pin_3.2x2.5mm` | `CRYSTAL-SMD_4P-L3.2-W2.5-BL` | `(0.0, 0.0, 0.0)` | `0.0001 mm`; `-BL` matches KiCad `-BL` |

### B. Symmetric 2-Pin Passives Not in `LCSC_CORRECTIONS` (18 codes, 18 rows, 58 parts)
All 18 are non-polarized, symmetric 2-pad components with both KiCad and EasyEDA pad centers at `(0.0, 0.0)` and pads along the horizontal `X` axis (`y = 0`), safely resolving to `(0.0, 0.0, 0.0)`:
- **MLCC Capacitors:** `C1549` (`C4, C5`, `0402`), `C307331` (16× `100nF 0402`), `C28323` (5× `1uF 0805`), `C19666` (4× `4.7uF 0603`).
- **PPTC Polyfuse:** `C561575` (`F1`, `JK-NSMD050-6`, `Fuse_1206_3216Metric` / EE `F1206`, pads `±1.445, 0.0`, non-polarized, `max_err = 0.0450 mm`).
- **Ferrite Bead:** `C1002` (`FB1`, `GZ1608D601TF`, `L_0603_1608Metric` / EE `L0603`, pads `±0.6999, 0.0`, non-polarized, `max_err = 0.0876 mm`; EE `SVGNODE` has `0,0,180` on a symmetric 0603 bead).
- **Chip Resistors:** `C25905` (6× `5k1 0402`), `C17520` (`R9 2k2 0805`), `C4109` (2× `2k 0402`), `C25118` (2× `47R 0402`), `C25744` (6× `10k 0402`), `C25890` (2× `3k3 0402`), `C25741` (3× `100k 0402`), `C11702` (2× `1k 0402`), `C23164` (2× `4.7R 0603`, pads `±0.7534, 0.0`; EE `SVGNODE` has `0,0,90` on a symmetric 0603 resistor), `C25104` (`R33 330R 0402`), `C25091` (`R34 220R 0402`), `C25900` (`R702 4k7 0402`).

*(No other polarized/asymmetric SMT parts exist in `M7-Rebuild/jlcpcb_bom.csv`.)*

---

## `ROTATION_OFFSETS` Fallback Audit (`M7-Rebuild/export_jlcpcb_cpl.py`)

`ROTATION_OFFSETS` currently defines:
```python
ROTATION_OFFSETS: tuple[tuple[str, float], ...] = (
    ("QFN-", 90.0),
    ("SOT-23", 180.0),
    ("SOT-223", 180.0),
    ("SOT-583", 270.0),
)
```
If an LCSC entry were omitted from `LCSC_CORRECTIONS`, the fallback would **actively mis-rotate** M7 components:
1. **`("QFN-", 90.0)` -> UNSAFE (180° error on `C7434411`):** `C7434411` (`U1`) is `-BL`, requiring **`270.0°`** CCW (note `C7434410` in R3 was `-TL`, requiring `0.0°`). Prefix `QFN-` cannot safely predict `-TL` vs `-BL` (`90.0°` is wrong for both).
2. **`("SOT-23", 180.0)` -> PARTIALLY UNSAFE (90° error on `-BL` parts):** Matches `-BR` parts (`C3113` `U6`, `C3021093` `U2`), but mis-rotates `-BL` parts (`C22466350` `D5`, `C20615829` `U5`) by 90° (`180°` vs `270°`).
3. **`("SOT-223", 180.0)` & `("SOT-583", 270.0)`:** Match current M7 parts (`C970558`, `C3235557`), though still unsafe to rely on for unverified substitute MPNs.
4. **Unlisted IC/connector prefixes (`SSOP-`, `SOIC-`, `USB_C_`):** Default to `(0.0, 0.0, 0.0)`, mis-rotating `C128577` (`U10, U11`), `C192893` (`U4`), and `C2977777` (`U8`) by **90°** (need `270.0°`) and dropping `J2` (`C2894897`) `dy_local = -1.335 mm`.

**Recommendation:** Add the 5 verified M7 entries (`C7434411: (270.0, 0.0, 0.0)`, `C128577: (270.0, 0.0, 0.0)`, `C192893: (270.0, 0.0, 0.0)`, `C2977777: (270.0, 0.0, 0.0)`, `C368730: (0.0, 0.0, 0.0)`) to `LCSC_CORRECTIONS` (and correct `M7-Rebuild/TODO.md` line 62 from `0.0` to `270.0`), and consider requiring explicit `LCSC_CORRECTIONS` entries (or warning/failing) for any non-`R_`/`C_` part hitting `ROTATION_OFFSETS`.

---

## Pre-Order JLCPCB 3D SMT Assembly Preview Sign-Off

While EasyEDA Official Library footprints share the LCSC/JLCPCB ecosystem, JLCPCB's actual tape-and-reel feeder orientation can occasionally override EasyEDA footprint drawings. **Visual inspection in the JLCPCB 3D SMT assembly preview is REQUIRED before ordering** for:
- **Mandatory (new M7 parts):** `C7434411` (`U1` — especially given EasyEDA `SVGNODE c_rotation=0,0,90`), `C128577` (`U10, U11`), `C192893` (`U4`), `C2977777` (`U8`), `C368730` (`Y2`).
- **Recommended sanity check (existing polarized/asymmetric parts):** `C2894897` (`J2` centroid & pads), `C2297` (`D2` — verify cathode green dot/bar vs `-` silkscreen), `C84256` (`D3, D4`), `C95872` (`D1`), `C22466350` (`D5`), `C3021093` (`U2`), `C970558` (`U3`), `C20615829` (`U5`), `C3113` (`U6`), `C3235557` (`U7, U9`), `C70590` (`Y1`), `C318884` (`SW2, SW3, SW701, SW703`).

---

## Primary Sources Cited

- **KiCad 10 Footprints (`/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/`):** `Package_DFN_QFN.pretty/QFN-64-1EP_8x8mm_P0.4mm_EP6.5x6.5mm.kicad_mod`, `Package_SO.pretty/SSOP-28_5.3x10.2mm_P0.65mm.kicad_mod`, `Package_SO.pretty/SOIC-16_3.9x9.9mm_P1.27mm.kicad_mod`, `Package_SO.pretty/SOIC-8_3.9x4.9mm_P1.27mm.kicad_mod`, `Crystal.pretty/Crystal_SMD_3225-4Pin_3.2x2.5mm.kicad_mod`, `Connector_USB.pretty/USB_C_Receptacle_HCTL_HC-TYPE-C-16P-01A.kicad_mod`, `Package_TO_SOT_SMD.pretty/{SOT-23,SOT-23-5,SOT-23-6,SOT-223-3_TabPin2,SOT-583-8}.kicad_mod`, `Diode_SMD.pretty/D_SMA.kicad_mod`, `LED_SMD.pretty/LED_0805_2012Metric.kicad_mod`, `Button_Switch_SMD.pretty/SW_SPST_TL3342.kicad_mod`, `Fuse.pretty/Fuse_1206_3216Metric.kicad_mod`, `Inductor_SMD.pretty/L_0603_1608Metric.kicad_mod`, and `R_*`/`C_*` passive `.kicad_mod` files.
- **Repository Sources:** `M7-Rebuild/jlcpcb_bom.csv`, `M7-Rebuild/bravo_m7.py`, `M7-Rebuild/bravo_m7_sklib.py`, `M7-Rebuild/bravo_m7_pcb.py`, `M7-Rebuild/export_jlcpcb_cpl.py`, `M7-Rebuild/TODO.md`.
- **JLCEDA / EasyEDA Official Library API:** `https://easyeda.com/api/products/<LCSC>/components?version=6.4.19.5` and `https://lceda.cn/api/products/<LCSC>/components?version=6.4.19.5` (queried for all 36 BOM LCSC codes + `C7434410`).
- **JLCPCB Component Detail API & Rotation Convention:** `https://cart.jlcpcb.com/shoppingCart/smtGood/getComponentDetail?componentCode=<LCSC>` (queried for all 36 BOM LCSC codes + `C7434410`); JLCPCB CPL CCW-positive rotation standard (`jlcpcb.com`).
- **Datasheets (via JLCPCB/LCSC `dataManualUrl` & vendor specs):**
  - `C7434411` (`PY32F071R1BU6TR`): `https://wmsc.lcsc.com/wmsc/upload/file/pdf/v2/lcsc/2307311837_PUYA--PY32F071R1BU6TR_C7434411.pdf` (and Puya `PY32F071-E` QFN-64 pinout)
  - `C128577` (`MCP23S17T-E/SS`): `https://www.lcsc.com/datasheet/lcsc_datasheet_1808292310_Microchip-Tech-MCP23S17T-E-SS_C128577.pdf`
  - `C192893` (`SL2.1A`): `https://www.lcsc.com/datasheet/lcsc_datasheet_1811151645_CoreChips-SL2-1A_C192893.pdf`
  - `C2977777` (`CH340N`): `https://wmsc.lcsc.com/wmsc/upload/file/pdf/v2/lcsc/2403131131_WCH-Jiangsu-Qin-Heng-CH340N_C2977777.pdf`
  - `C368730` (`K3A120002010`): `https://wmsc.lcsc.com/wmsc/upload/file/pdf/v2/lcsc/1912111437_KYX-K3A120002010_C368730.pdf`
