# Routing, Mechanical & DFM Patterns for Automated 2-Layer PCBs

Patterns distilled from generating and debugging a dense 62-part, 36-net 6 HP Eurorack mixed-signal PCB (`0` DRC violations, `0` analyzer errors, `0` `VP-001` via-in-pad warnings).

## 1. Eurorack `F.Cu` Controls + `B.Cu` SMD/Power Sandwich

When height/width is tight (e.g., `30.00 x 108.00 mm` rear PCB centered behind a `30.00 x 128.50 mm` 6 HP 3U panel with `10.25 mm` top/bottom rail clearance):

- **Front side (`F.Cu`)**: Panel-interface THT components only (pots, 3.5 mm jacks, front LEDs) kept flush to the rear of the faceplate.
- **Back side (`B.Cu`)**: Shrouded `2x5` IDC power header (`J_PWR`), `DNP` test points (`TP1`–`TP8`), and all SMD ICs/passives/diodes.
- **Exact footprint-origin-to-bushing math** (KiCad 10 standard libraries):
  - `Potentiometer_Alpha_RD901F-40-00D_Single_Vertical` at `rot = 90°`: shaft center is `(+2.50, -7.50) mm` relative to footprint origin (e.g. origin `(5.50, 33.50)` aligns shaft at `(8.00, 26.00)`).
  - `Jack_3.5mm_QingPu_WQP-PJ398SM_Vertical_CircularHoles` at `rot = 0°`: bushing center is `(0.00, +6.48) mm` relative to origin, and includes an internal circular `F.Cu` keepout zone (`fp.Zones()`) around the bushing that the router **must** extract and avoid (`block_via = True` on `F.Cu`).
  - `LED_D3.0mm` at `rot = 0°`: lens center is `(+1.27, 0.00) mm` relative to origin (`Pad 1` = cathode, `Pad 2` = anode at `+2.54 mm`).
- **THT Keepout Discipline**: Avoid placing `B.Cu` SMD parts inside panel-component courtyard/lug footprints or across THT drill clearance zones; cluster SMDs in inter-row corridors (`top zone`, between `RV1/2` and `RV3/4` lug/pin bands, mid jack corridor, and bottom power zone).

## 2. Routing Order & Pre-Routing Traps

On dense mixed-signal boards with SOIC-14 op-amps (`U1`/`U2`) flanked closely by `0603` decoupling caps (`C5`–`C8`):

1. **Immediate Primary-Side SMD `GND` Stitching Vias**:
   Place a nearby `GND` via (`0.60 / 0.30 mm` tented) + short same-layer stub before general signal routing for **any** primary-side SMD `GND` pad sitting inside dense routing channels (on `B.Cu` for Eurorack sandwich boards, and on `F.Cu` for top-populated boards—especially crystal load caps and IC decoupling caps). Otherwise dense signal buses will box in SMD `GND` pads inside isolated copper pockets and trigger `unconnected_items` DRC errors.
2. **Reserve IC Outward Escape Stubs Before General Routing**:
   - Measure escape offsets `0.05–0.55 mm` past the pad's **actual outer copper edge** (`x0 - 0.55` on left side, `x1 + 0.55` on right side in `route_and_pour_board()`), **not** `cx ± 0.55`. SOIC-14 pads are `1.95 mm` wide (`half-width = 0.975 mm`), so `cx ± 0.55` stays inside the pad and invites via-in-pad failures.
3. **Pre-Route Decoupling Caps**:
   Connect `U1.4 <-> C5`, `U1.11 <-> C6`, `U2.4 <-> C7`, and `U2.11 <-> C8` directly on `B.Cu` at power trace width (`0.30 mm`) and merge those pairs into connected clusters before A* runs.
4. **Prioritize Constricted IC Breakout Nets**:
   Horizontally pre-routed `-12V` decoupling traces above narrow IC-to-passive channels can bottleneck adjacent IC pins (`U1.12` / `U1.14` / `U2.13`). Route constrained IC breakout nets (`is_pwr = -1`) first, then power rails (`is_pwr = 0`, `0.30 mm`), then general signal nets (`is_pwr = 1`, `0.25 mm`) sorted by bounding-box span.
5. **Prune Unreferenced Pre-Placed Vias Post-MST**:
   After routing each net, remove any pre-placed decoupling or supply lift `PCB_VIA` (and its dead stub tracks if unused on both layers) that was never tapped by an MST branch on the opposite layer (`0` `via_dangling`).
6. **Emit Pad-to-Grid Stubs Only for Consumed MST Anchors**:
   When adjacent pins are bridged directly (e.g., `U2.13`–`U2.14`) or already merged into a cluster before A*, emit pad-to-grid stubs only if an MST branch actually references that pad anchor (`0` `track_dangling`).
7. **Restrict Priority `-1` Breakout Tier to Local IC Escape Nets**:
   Limit `is_pwr = -1` strictly to short, constricted local IC escape nets; giving board-spanning (`70–90 mm`) nets priority `-1` lets them snake across tight corridors early and box in nearby pads.
8. **Block `5 × 5 mm` QR Placeholder Zone (`±0.5 mm`) & Dual-Sided Thermal Heatsink Pours in Routing & Via Stitching**:
   - Reserve `QR_BOX` (`±0.5 mm` margin) in `via_block` and `static_block[side]` for **each** side carrying a QR placeholder (`layer=0` for `F.SilkS` and `layer=1` for `B.SilkS`, e.g., via `router.mark_static_rect(side, *QR_BOX, margin=0.5, block_via=True)`) before signal routing and board-wide `GND` via-stitching grids so no via or same-side copper track lands under a QR silkscreen square.
   - For dual-sided thermal heatsink pours (e.g., SOT-223 LDO tab pours), size the heatsink rectangle to the actual unobstructed `F.Cu` pocket around the regulator tab (do not oversize into adjacent `F.Cu` bus channels), reserve `B.Cu` + vias via `router.mark_static_rect(1, hx0, hy0, hx1, hy1, margin=0.35, block_via=True)` before routing so unrelated taps cannot bisect the `B.Cu` heatsink, place a `1.40 mm` thermal via grid inside the `F.Cu`/`B.Cu` overlap, and assert with `verify_thermal_pour()` that **both** `F.Cu` and `B.Cu` thermal zones fill as a single unbroken polygon (`>= 95%` fill ratio of the rect) with zero bisecting non-net traces.

## 3. Preventing `VP-001` (Via-in-Pad) & `holes_co_located`

Two grid bugs commonly appear when writing an A* PCB router (both fixed in `GridRouter` and `route_and_pour_board()` in `pcbnew_layout_template.py`):

- **Via-in-Pad (`VP-001`) & Width/Via Sizing**: Allowing `can_place_via()` whenever `pad_net[L][idx] == net_code` causes the router to drop vias inside same-net SMD pads, and coarse rectangular `mark_pad_box()` corners can block adjacent `1.3 mm` SOIC-to-`0603` channels.
  - **Fix**: Populate `smd_via_block` using exact grid-point testing expanded by via radius (`margin = 0.32 mm`, i.e., `x0 - 0.32 <= px <= x1 + 0.32` and `y0 - 0.32 <= py <= y1 + 0.32`), verify a `0.50 mm` circular neighborhood in `can_place_via()`, check pad clearance in `mark_pad_box()` with exact Euclidean distance (`dx^2 + dy^2 <= margin^2`), and validate pre-routed `GND` via stubs with `line_passable()`. Always reject vias when `smd_via_block[idx]` is set, even if `vstate in targets`.
  - **Width & Per-Net Via Scaling**: Pass optional `track_width` and `via_diam` to `is_passable()`, `line_passable()`, `can_place_via()`, `mark_via_obstacle()`, `mark_via_block_circle()`, and `route()` when routing wider power rails (`track_width > router.track_width` inflates neighbor clearance checks by `(track_width - router.track_width) / 2`, and `via_diam` scales via clearance and keepout circles for larger power vias such as `0.70/0.35 mm`).
  - **Mixed-Width Trunk Grid Clearance Math & Anchor Halo Sizing**: Verify `trunk_width + clearance` against the routing grid pitch so adjacent parallel trunks cannot pinch near shared anchor pads. For example, on a `0.25 mm` grid with a `0.14 mm` clearance rule, two `0.65 mm` trunks require `0.65 + 0.14 = 0.79 mm` center-to-center (which pinches by `~6 µm` at `0.75 mm` / 3 grid cells when `wide_passable` relaxes the anchor halo), whereas `0.62 mm + 0.14 mm = 0.76 mm` leaves comfortable margin while meeting `>= 0.60 mm` specs. Keep wide-trunk anchor halo exemptions tighter (`anchor_r = 4` grid cells for `>= 0.60 mm` trunks vs. `5` cells for `0.35 mm` rails).
- **Co-Located Drill Holes (`holes_co_located`) & Off-Grid THT Anchor Snap Stubs**: Letting A* transition `F.Cu <-> B.Cu` at a THT pad anchor and emitting `add_via()` drops a `0.30 mm` via drill directly inside the THT plated hole. Conversely, when an off-grid THT pad (e.g., `2.54 mm` header pad off a `0.25 mm` grid by `0.14 mm`) seeds both layers in `tree_cells` while only emitting the grid-to-pad snap stub on `F.Cu`, any `B.Cu` branch stays disconnected from the exact pad coordinate.
  - **Fix**: Record all THT pad grid anchors in `tht_pad_grid[(gx, gy)] = net_code`. Inside A*, allow `0`-cost layer transitions at `tht_pad_grid` cells matching the current net without checking `can_place_via()`, and skip `add_via()` during track emission when `tht_pad_grid.get((gx, gy)) == net_code`. Also block `via_block` around all THT drills (including unconnected pot mounting lugs). Whenever a THT anchor is off-grid (`hypot(x0 - sx_mm, y0 - sy_mm) > 0.01`), emit the snap stub on **both** `F.Cu` and `B.Cu` (`sl in (0, 1)`), and include any PTH test point (`TP*`) on a power trunk net in `tht_points` for power-trunk graph verification whenever `tht_pad_grid` allows free layer transitions through its barrel.

## 4. Preserving T-Junctions, Post-Convergence Polish & 45° Smoothing

Collapsing collinear steps along each A* path dramatically cuts segment count (~4000 micro-segments -> ~500 clean tracks). However, if branch `B` starts or ends on an intermediate vertex `p` of branch `A` (`main_copper`), and `p` falls onto an off-grid stub or via junction that gets merged across blindly or leaves an endpoint mismatch, KiCad DRC flags `track_dangling`.

- **T-Junction Preservation**:
  1. Immediately mark segments/vias on `router` as each branch is routed, and collect `junctions.add(path[0]); junctions.add(path[-1])`.
  2. Emit merged tracks after all branches of a net complete via `_merge_collinear_path(path, junctions)`, keeping any vertex `p_cur in junctions` intact even when collinear.
  3. Deduplicate emitted vias per net (`emitted_vias.add((gx, gy))`).
- **Pass A — Zero-History Strict-Clean PathFinder Polish**:
  Once 4-connected PathFinder converges (`total_ov == 0`), stale `hist_track` / `hist_via` congestion penalties from earlier iterations can leave hairpin U-turns and unnecessary detours on vacated cells. Re-route each net once with `hist = 0`, higher bend penalty (`1.00`), and hard-blocking `cnt > 0` / `vcnt > 0`, accepting the new route only when `path_score(new_paths) < path_score(old_paths)` (lexicographic `(vias, bends, steps)`).
- **Pass B — Cascading Exact-Geometry 45° Staircase Collapse & Corner Diagonalization (`smooth_polylines_45()`)**:
  Before committing PathFinder tracks to `pcbnew.BOARD`, split each net's paths into same-layer polyline chains at vias and T-junctions and run `smooth_polylines_45()` across up to 3 cascading passes:
  1. Collapse multi-step Manhattan staircases/jogs into single orthogonal or 45° diagonal segments.
  2. Replace orthogonal 90° bends with the largest DRC-clear 45° diagonal (stepping down from `min(l1, l2, 8.0 mm)` to `0.25 mm` in `0.25 mm` increments) so parallel buses pull back into matching 45° diagonals.
  3. Validate every candidate segment against exact Euclidean segment-to-segment, segment-to-via, segment-to-pad, board-edge, QR, and heatsink clearances (`clearance + 0.03 mm`) so `0` DRC violations are guaranteed without calling `board.Remove()`.

## 5. Iterative Connected-Component GND Void Stitching (`stitch_gnd_voids()`)

Single-pass void stitching that only tests `opp_main.Contains(pt)` (the single largest opposite-layer polygon) fails on `B.Cu` pockets whenever `F.Cu` is segmented into many polygons by SMD footprints and horizontal buses—leaving large `B.Cu` pockets (`> 130 mm²`) unstitched and deleted by `ISLAND_REMOVAL_MODE_ALWAYS`. Conversely, stitching against *all* filled polygons without verifying connectivity can stitch two dead islands to each other and cause `[unconnected_items]` DRC errors.

- **Fix (`stitch_gnd_voids()` in `pcbnew_layout_template.py`)**:
  1. Compute `live_polys` via **BFS from the main GND plane** across GND vias, PTH GND pads, and same-layer GND tracks.
  2. Run up to 3 passes: switch GND zones to `ISLAND_REMOVAL_MODE_NEVER` and `filler.Fill()` to discover fillable pockets (`>= 2.0 mm²`), stitch each non-live pocket against **any** polygon in `live_polys[opp_lyr]`, then switch back to `ISLAND_REMOVAL_MODE_ALWAYS`, call **`board.BuildConnectivity()` BEFORE `filler.Fill(board.Zones())`**, and refresh `live_polys`.
  3. Rank candidate via coordinates on a `0.50 mm` grid (`0.15 mm` fallback) by 4-neighbor interior margin (`±0.45 mm` inside both polygons) and proximity to the pocket centroid rather than scanning from the top-left corner.
  4. Verify a single connected GND polygon component and `0` `[unconnected_items]` in KiCad DRC.

## 6. Silkscreen Label Corridors & Density-Adaptive Passive Labeling

On narrow boards (`<= 30 mm` wide) where 45–60 SMD parts share `B.Cu` alongside THT panel pin headers and test points, cramming `0603` passives into `< 2.0 mm` vertical/horizontal pitches leaves zero local solder mask for `<REF> + <VAL>` pairs (`~5–9 mm` wide each at `0.80 mm` text height).

- **Pair `1.5–2.0 mm` row spacing with value-only passive labels (`R*`, `C*`)**:
  - Keep at least `1.5–2.0 mm` of clear solder mask beside dense `0603`/`0805` passive rows and away from THT pad rows and IC `.Fab` bodies.
  - On dense sides (`>= 1.0 footprints/cm²` or `>= 35` parts), label resistors (`R*`) and capacitors (`C*`) with only their concise primary value (`10k`, `100nF`, `15pF`, `22uF`) via `place_ref_val_pair(..., val_only="auto")` / `place_val_only()` so every label fits within `<= 3.5 mm` of its own footprint edge (`<= 6.0 mm` for THT).
  - Reserve `<REF> + <VAL>` pairs for ICs (`U*`), diodes (`D*`), controls (`RV*`), jacks (`J*`), LEDs, and test points (`TP*`), and never add board-wide fallback scans that scatter labels across the board.
