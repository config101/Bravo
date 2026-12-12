# Bravo M7 — Manual THT Parts Ordering List

All 5 through-hole connectors on Bravo M7 (plus the `J3` jumper shunt and M3 mounting hardware) are intentionally excluded from JLCPCB SMT assembly (`production/bom.csv` / `production/cpl.csv`) so they can be sourced once and hand-soldered after PCBA delivery.

> **JLCPCB PCBA note:** Standard PCBA minimum order is 5 boards, so both 1-board and 5-board quantities are listed below. Stock and unit prices were checked against LCSC on 2026-12-11.

## LCSC Orderable THT Parts

| Ref | Function | Qty / Board | Qty (5 Boards) | Primary LCSC # | MPN / Manufacturer | Alternate LCSC # | Footprint & Drills (`bravo_m7.kicad_pcb`) | Notes |
| :--- | :--- | :---: | :---: | :--- | :--- | :--- | :--- | :--- |
| **`J4`** | DC Barrel Jack (`7–12 V` input) | 1 | 5 | [`C720557`](https://www.lcsc.com/product-detail/C720557.html) | `DC-005-A200` (XUNPU) | [`C16214`](https://www.lcsc.com/product-detail/C16214.html) (12 V / 1 A) · [`C381116`](https://www.lcsc.com/product-detail/C381116.html) (24 V / 5 A) | `BarrelJack_Horizontal` (`1×3` / `3×1 mm` oval slots; `6.0 mm` rear, `4.7 mm` side) | 5.5 × 2.0/2.1 mm right-angle THT, 30 V / 3 A, ~\$0.15 ea. |
| **`J3`** | `STACK PWR` 1×2 Right-Angle Jumper Header | 1 | 5 | [`C2685196`](https://www.lcsc.com/product-detail/C2685196.html) | 1×40 2.54 mm right-angle strip (snap 2 pins) | [`C5224021`](https://www.lcsc.com/product-detail/C5224021.html) (1×40 right-angle strip) | `PinHeader_1x02_P2.54mm_Horizontal` (`1.0 mm` drills) | Top-edge right-angle male gold square pin, 3 A (`1: +5V_LOCAL`, `2: +5V_STACK`); shares the same 1×40 right-angle strip backup as `J1`. |
| *(`J3` shunt)* | 2.54 mm Jumper Cap | 1 | 5 | [`C5305`](https://www.lcsc.com/product-detail/C5305.html) | `2.54短路帽开口` (Open-Top) | [`C100114`](https://www.lcsc.com/product-detail/C100114.html) (Closed-Top) | Fits `J3` (`2.54 mm` pitch) | Bridges `+5V_LOCAL` ↔ `+5V_STACK`; remove for full USB/M4 power isolation, ~\$0.01 ea. |
| **`J1`** | `SWD` 1×4 Right-Angle Header | 1 | 5 | [`C5360905`](https://www.lcsc.com/product-detail/C5360905.html) | `PZ2.54-1*4-FWZ` (ZHOURI) | [`C2685196`](https://www.lcsc.com/product-detail/C2685196.html) or [`C5224021`](https://www.lcsc.com/product-detail/C5224021.html) (1×40 right-angle strip — snap 4 pins) | `PinHeader_1x04_P2.54mm_Horizontal` (`1.0 mm` drills) | Top-edge 5 V SWD (`1: GND`, `2: SWCLK`, `3: SWDIO`, `4: +5V`). `C5360905` is low-stock (70); snapping from a 1×40 strip is a reliable backup. |

## Stack Headers (`H701`, `H702`) — Choose Based on Stack Position

Both `H701` (`LH`) and `H702` (`RH`) use `PinHeader_2x20_P2.54mm_Vertical` with **`1.0 mm` drills** (fits standard `0.64 mm` square pins or stamped flat-pin stacking headers).

| Option | Use Case | Qty / Board | Qty (5 Boards) | Part / Source | Notes |
| :--- | :--- | :---: | :---: | :--- | :--- |
| **A. Extra-tall stackable female `2×20` (`~11 mm` tails)** | **Recommended** if M7 passes the 80-pin Bravo bus through to boards above and below | 2 | 10 | Source externally (DigiKey / Mouser / AliExpress: Raspberry Pi `2×20` 2.54 mm stacking female header, `8.5 mm` body, `~10–11 mm` pins) | Not stocked on LCSC. Match pin length to your Bravo M1–M6 inter-board standoff height. |
| **B. Standard vertical male `2×20`** | If M7 sits at the **top** of the stack plugging downward into female headers | 2 | 10 | LCSC [`C725892`](https://www.lcsc.com/product-detail/C725892.html) (`X6521WV-2x20H-C60D30`, XKB, ~\$1.09 ea.) | `6.0 mm` mating pin / `3.0 mm` tail; gold-plated square pins. |
| **C. Standard vertical female `2×20` (short tail)** | If M7 sits at the **bottom** of the stack receiving male pins from above | 2 | 10 | LCSC [`C42431846`](https://www.lcsc.com/product-detail/C42431846.html) (`PM2.54-2X20P-H85`, JXTCONN, ~\$0.55 ea.) | `8.5 mm` body height / `3.2 mm` tail; non-stackable. |

## Mechanical Mounting Hardware

| Ref | Function | Qty / Board | Notes |
| :--- | :--- | :---: | :--- |
| `MH1–MH4` | 4× M3 NPTH corner mounting holes | 4 | Located at `(3.81, 3.81)`, `(135.89, 3.81)`, `(3.81, 87.63)`, `(135.89, 87.63)` mm. Match M3 hex standoff length to your stack header height. |

## Datasheets (LCSC)

- `C720557` (`DC-005-A200`): https://datasheet.lcsc.com/datasheet/pdf/0f7696801952c83720863317845467ef.pdf?productCode=C720557
- `C492401` (`PZ254V-11-02P`): https://datasheet.lcsc.com/datasheet/pdf/3b85a1cdf6ed945f2e278f00c1e42442.pdf?productCode=C492401
- `C5360905` (`PZ2.54-1*4-FWZ`): https://datasheet.lcsc.com/datasheet/pdf/0c587c907d8b433be12aec76389f35ae.pdf?productCode=C5360905
- `C725892` (`X6521WV-2x20H-C60D30`): https://datasheet.lcsc.com/datasheet/pdf/67147eb00db358315b4d5640277a10bf.pdf?productCode=C725892
- `C42431846` (`PM2.54-2X20P-H85`): https://datasheet.lcsc.com/datasheet/pdf/69408028579adab68a99e5ff4478758d.pdf?productCode=C42431846
