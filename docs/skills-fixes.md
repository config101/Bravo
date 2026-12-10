# Required Fixes for Local KiCad Skills

Captured from Bravo M7 PCB layout, routing, copper pour, and silkscreen fixes (`M7-Rebuild/bravo_m7_pcb.py`). Because `.agents/skills/` is managed via `skills-lock.json` and should not be edited in-place in this repo, apply these changes upstream in the skills repository and re-sync.

---

## 1. `kicad-pcbnew-layout`

Target files:
- `.agents/skills/kicad-pcbnew-layout/SKILL.md`
- `.agents/skills/kicad-pcbnew-layout/scripts/pcbnew_layout_template.py`
- `.agents/skills/kicad-pcbnew-layout/references/routing_and_dfm_patterns.md`

### 1.1 Iterative Connected-Component GND Void Stitching
- **Problem**: Single-pass void stitching that checks `opp_main.Contains(pt)` (only the single largest polygon on the opposite layer) fails on `B.Cu` pockets whenever `F.Cu` is segmented into many polygons by SMD footprints and horizontal buses. Large `B.Cu` ground pockets (`> 130 mm²`) get zero stitching vias and are deleted by `ISLAND_REMOVAL_MODE_ALWAYS`. Conversely, anchoring to *all* `ALWAYS` polygons without verifying connectivity can stitch two dead pockets to each other, creating `[unconnected_items]` DRC errors.
- **Required Fix**:
  1. Add a reusable `stitch_gnd_voids()` helper to `pcbnew_layout_template.py` that computes `live_polys` via **BFS from the main GND plane** across GND vias, PTH GND pads, and same-layer GND tracks.
  2. Run up to 3 stitching passes: switch to `ISLAND_REMOVAL_MODE_NEVER` to discover fillable pockets (`>= 2.0 mm²`), stitch each non-live pocket against **any** polygon in `live_polys[opp_lyr]`, switch back to `ISLAND_REMOVAL_MODE_ALWAYS`, call **`board.BuildConnectivity()` BEFORE `filler.Fill(board.Zones())`**, and refresh `live_polys`.
  3. Rank candidate stitching via coordinates on a `0.50 mm` grid (`0.15 mm` fallback) by 4-neighbor interior margin (`±0.45 mm` inside both polygons) and proximity to the pocket centroid rather than scanning from the top-left bounding-box corner (which hugs boundary traces).
  4. Document verifying a single connected GND polygon component and `0` `[unconnected_items]` in DRC.

### 1.2 Size & Protect Dual-Sided Thermal Heatsink Pours on Both `F.Cu` and `B.Cu`
- **Problem**:
  1. Adding a dual-sided thermal heatsink pour (e.g., SOT-223 LDO tab `/LDO_5V` pour) without registering a `B.Cu` + via keepout in `GridRouter` lets unrelated signal/power taps (`VBUS`) bisect the `B.Cu` heatsink pour in half, starving thermal stitching vias.
  2. Oversizing the heatsink rectangle into adjacent `F.Cu` trunk/bus channels (`/+5V_STACK`, `/VBUS_FUSED`, `/#HI`) leaves the `F.Cu` cutout bisected by traces—while blindly blocking an oversized `F.Cu` rectangle can stall PathFinder in neighboring bus channels.
- **Required Fix**:
  - Size the heatsink rectangle to the actual unobstructed `F.Cu` pocket around the regulator tab (e.g., `(27.20, 20.20, 36.20, 28.20)`), reserve `B.Cu` + vias via `router.mark_static_rect(1, hx0, hy0, hx1, hy1, margin=0.35, block_via=True)` alongside `QR_RECT_MM` before routing, and use a `1.40 mm` thermal via grid inside the overlap.
  - Add a post-pour verification check asserting that **both** `F.Cu` and `B.Cu` thermal pours are single unbroken polygons (`>= 95%` fill ratio of the rect) with zero bisecting non-net traces.

### 1.3 Pre-Place Local GND Vias for Dense-Channel SMD Pads on Primary Side
- **Problem**: `SKILL.md` Step 5 currently specifies pre-placing immediate `GND` vias for `B.Cu` SMD `GND` pads (Eurorack sandwich assumption). On `F.Cu`-populated boards, deferring `F.Cu` SMD `GND` fanout until after PathFinder lets dense signal channels box in crystal load caps (`C4`, `C5`) and decoupling caps (`C35`), producing `unconnected_items` DRC errors.
- **Required Fix**:
  - Generalize Step 5 and `routing_and_dfm_patterns.md` to pre-place local `GND` vias before general signal routing for **any** primary-side SMD `GND` pad sitting inside dense routing channels (especially crystal load caps and IC decoupling caps).

### 1.4 Emit Off-Grid THT Anchor Snap Stubs on Both `F.Cu` and `B.Cu`
- **Problem**: When an off-grid THT pad (e.g., `2.54 mm` pitch header pad off a `0.25 mm` grid by `0.14 mm`) is `pts[0]` of a fixed trunk, seeding both `(0, gx0, gy0)` and `(1, gx0, gy0)` into `tree_cells` while only emitting the grid-to-pad snap stub on `F.Cu` (`sl = 0`) leaves any `B.Cu` branch disconnected from the exact pad coordinate (failing power-trunk graph verification).
- **Required Fix**:
  - In `pcbnew_layout_template.py` / routing patterns, emit the snap stub on **both** `sl in (0, 1)` whenever `l0 is None` (THT) and `hypot(x0 - sx_mm, y0 - sy_mm) > 0.02`.
  - Document that any PTH test point (`TP*`) on a power trunk net must be included in `tht_points` for trunk verification whenever `router.tht_pad_grid` allows free layer transitions through its barrel.

### 1.5 Mixed-Width Trunk Grid Clearance Math & Anchor Halo Sizing
- **Problem**: Two `0.65 mm` trunks on a `0.25 mm` grid with a `0.14 mm` clearance rule require `0.65 + 0.14 = 0.79 mm` center-to-center, which can pinch by `~6 µm` (`0.134 mm`) near shared anchor pads when `wide_passable` relaxes the halo within 5 grid cells (`1.25 mm`).
- **Required Fix**:
  - Document checking `trunk_width + clearance` against the routing grid pitch (e.g., `0.62 mm` trunk + `0.14 mm` clearance = `0.76 mm` leaves `24 µm` margin on a `0.25 mm` grid while meeting `>= 0.60 mm` specs) and keeping wide-trunk anchor exemptions tighter (`anchor_r = 4` for `>= 0.60 mm` trunks vs `5` for `0.35 mm` rails).

### 1.6 Post-Convergence PathFinder Polish & Exact-Geometry 45° Staircase Smoothing
- **Problem**: 4-connected PathFinder routing leaves two classes of artifacts once `total_ov == 0`:
  1. **Hairpin U-turns / unnecessary detours** caused by stale `hist_track` / `hist_via` penalties from earlier congestion iterations on cells that were later vacated.
  2. **0.25 mm Manhattan stair-stepping** along 45° fanout corridors and sharp 90° bends.
- **Required Fix**:
  - Add **Pass A (zero-history strict-clean polish)** to the PathFinder pattern: after convergence, re-route each net with `hist = 0`, higher bend penalty (`1.00`), and hard-blocking `cnt > 0` / `vcnt > 0`, accepting any route with strictly lower `(vias, bends, steps)`.
  - Add **Pass B (cascading exact-geometry maximal-45° staircase collapse & corner diagonalization)** in `pcbnew_layout_template.py` before committing tracks to `pcbnew.BOARD`:
    - Collapse multi-step Manhattan staircases/jogs into single orthogonal or 45° diagonal segments.
    - Replace orthogonal 90° bends with the **largest DRC-clear 45° diagonal** (stepping down from `min(l1, l2, 8.0 mm)` to `0.25 mm` in `0.25 mm` increments) across up to 3 cascading passes so entire parallel buses pull back into matching 45° diagonals.
    - Validate every candidate segment against exact Euclidean segment-to-segment, segment-to-via, segment-to-pad, board-edge, QR, and heatsink clearances (`CLEARANCE + 0.03 mm`) so `0` DRC violations are guaranteed without calling `board.Remove()`.

---

## 2. `kicad-silkscreen-markup`

Target files:
- `.agents/skills/kicad-silkscreen-markup/SKILL.md`
- `.agents/skills/kicad-silkscreen-markup/scripts/silk_annotator.py`

### 2.1 Prevent Double-Labeling on Connectors with Custom Board Header Labels
- **Problem**: Placing a board-level header title via `place_board_label()` (e.g., `"H701 LH"`, `"H702 RH"`) while also running `place_ref_val_pair()` over all footprints produces a duplicate vertical `<REF>` label alongside the connector.
- **Required Fix**:
  - Document adding any connector/header given a custom `place_board_label()` title to `skip_refs` (moving its footprint `Reference()` and `Value()` to hidden `.Fab`).
  - Optionally flag duplicate `<REF>` board-level vs. footprint-level labels in `silk_annotator.py --inspect`.

### 2.2 Add a Reusable `place_header_pin_labels()` Helper & Enforce Minimum Text Height
- **Problem**:
  1. Labeling all pins on 1×N horizontal debug headers (both `F.SilkS` and `B.SilkS`, `90°` vertical text aligned to each pin) and 2×N vertical dual-row connectors (odd pins right-aligned on the left, even pins left-aligned on the right, stripping `/` and mapping `unconnected-*` to `NC`) had to be hand-written per board.
  2. Using `0.70 / 0.14 mm` text height for dense 2.54 mm pin labels triggered 80 `[text_height]` DRC warnings against the board's `0.80 mm` minimum silkscreen text height constraint.
- **Required Fix**:
  - Add `place_header_pin_labels(grid, board, fp, ...)` to `silk_annotator.py` supporting both 1×N dual-sided pin labels and 2×N dual-row left/right pin labels, placed *before* the general footprint label loop so adjacent passive labels naturally avoid pin callouts.
  - Default and clamp pin/board label helpers to `>= 0.80 mm` height and `>= 0.15 mm` stroke thickness (matching KiCad's board setup silkscreen minimum) so `kicad-cli pcb drc --severity-all` stays at `0` `[text_height]` warnings.

---

## Summary Checklist for Upstream Skill PR

| # | Skill | Change | Verification |
|---|-------|--------|--------------|
| 1 | `kicad-pcbnew-layout` | BFS connected-component `stitch_gnd_voids()` + `BuildConnectivity()` before `Fill()` | 1 GND component, `0` `unconnected_items`, full `B.Cu` coverage |
| 2 | `kicad-pcbnew-layout` | Size thermal heatsink rect to unobstructed `F.Cu` pocket + reserve `B.Cu`/via keepout + `1.40 mm` thermal via grid | Single unbroken `F.Cu` & `B.Cu` thermal polygons (`>= 95%` fill), `0` bisecting traces |
| 3 | `kicad-pcbnew-layout` | Pre-place primary-side dense-channel SMD `GND` vias before PathFinder | `0` boxed-in cap `GND` pads |
| 4 | `kicad-pcbnew-layout` | Emit off-grid THT anchor snap stubs on both `F.Cu` & `B.Cu`; include PTH `TP*` in `tht_points` | `power_trunk_check` passes |
| 5 | `kicad-pcbnew-layout` | Document `trunk_width + clearance` vs. grid pitch & `anchor_r` tuning | `0` trunk clearance violations |
| 6 | `kicad-pcbnew-layout` | Post-convergence zero-history polish + 3-pass cascading maximal-45° diagonal smoother | `0` hairpins/staircases, parallel 45° bus diagonals, `0` DRC errors |
| 7 | `kicad-silkscreen-markup` | Skip footprint ref/val when a custom board header label exists | No double-labeled headers |
| 8 | `kicad-silkscreen-markup` | Add `place_header_pin_labels()` helper enforcing `>= 0.80 / 0.15 mm` | `0` `[text_height]`, `0` `silk_overlap` DRC warnings |
