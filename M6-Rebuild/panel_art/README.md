# Bravo M6 — Brutalist Panel Artwork (`M6 // DISPLAY`)

Dark Techno / Brutalist front-panel artwork redesign (**Matte Black + ENIG Gold `F.Mask` + White `F.SilkS`**) for the `139.70 × 91.44 mm` Bravo M6 SMD LED Board (`M6-Rebuild/bravo_m6.kicad_pcb`).

**Status:** Captured to disk and verified at `40 px/mm`. **Not yet integrated** into `bravo_m6.kicad_pcb` (all 156 footprints, routing, and existing silkscreen remain untouched).

## Saved Files

- **Production Fabrication SVGs (Option B — `M6 // DISPLAY`, `1:1 mm` Plain SVG, paths only, `#registration_frame` `(0,0)→(139.70,91.44)`):**
  - `front_silkscreen.svg` — White `F.SilkS` (`#000000` fab fill, `0` live text nodes, `0` stroked nodes)
  - `front_soldermask.svg` — ENIG Gold `F.Mask` (`#C89B3C` fab fill, `0` live text nodes, `0` stroked nodes, `path-difference` knocked-out `M6 // DISPLAY` and `8-BIT DATA BUS` slabs)
- **Generators & Geometry Snapshot:**
  - `generate_option_b.py` — Reproducible generator for `front_silkscreen.svg` and `front_soldermask.svg` (via Inkscape 1.4+ headless path outlining & boolean subtraction)
  - `generate_previews.py` — Generates all three visual design-exploration previews
  - `m6_board_geometry.json` — Exact snapshot of all `156` footprints, `1,009` non-GND `F.Cu` tracks, and `359` vias from `bravo_m6.kicad_pcb`
- **Design Exploration Previews (`previews/`):**
  - `previews/option_a_bus_matrix.svg` / `.png` — Option A (`BRAVO // M6` Bus Matrix)
  - `previews/option_b_sys_map.svg` / `.png` — Option B (`M6 // DISPLAY` Brutalist System Map — selected)
  - `previews/option_c_monolith.svg` / `.png` — Option C (`BRAVO M6` Dark-Techno Monolith)

## Verified `40 px/mm` Clearance Audit (Option B)

| Check | Measured | Status |
| :--- | :---: | :---: |
| `front_silkscreen.svg` / `front_soldermask.svg` live text & stroked nodes | `0` / `0` | Pass |
| `F.SilkS` ↔ `F.Mask` overlap / min gap | `0 px` / `0.350 mm` | Pass (`>= 0.20 mm`) |
| `F.SilkS` ↔ SMD/THT pads (`0.10 mm` margin) | `0 hits` | Pass |
| `F.Mask` ↔ non-GND `F.Cu` traces | `1.385 mm` min | Pass |
| `F.Mask` ↔ signal vias / `GND` vias | `1.700 mm` / `0.900 mm` | Pass |
| `F.Mask` ↔ SMD/THT pads (reflow safety) | `3.500 mm` min | Pass |
| `F.Mask` ↔ `Edge.Cuts` (`0.60 mm` copper pullback) | `1.500 mm` min | Pass |

## Future KiCad Integration (When Ready)

```bash
python3 .agents/skills/eurorack-panel/scripts/import_panel_svgs.py \
  --pcb M6-Rebuild/bravo_m6.kicad_pcb \
  --silks-svg M6-Rebuild/panel_art/front_silkscreen.svg \
  --mask-svg M6-Rebuild/panel_art/front_soldermask.svg
```
