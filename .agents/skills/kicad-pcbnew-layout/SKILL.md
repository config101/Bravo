---
name: kicad-pcbnew-layout
description: >-
  Programmatically generate, place, route, and copper-pour a 2-layer KiCad 10
  .kicad_pcb board from a KiCad .net netlist using KiCad's pcbnew Python API.
  Use when generating a complete routed PCB from a SKiDL or Eeschema netlist,
  building Eurorack F.Cu control + B.Cu SMD/power sandwich boards, fixing
  pcbnew Python segfaults or DRC/VP-001/holes_co_located/track_dangling issues,
  or verifying automated PCB layouts against KiCad DRC and analyzers.
---

# KiCad pcbnew Automated 2-Layer Layout

Use this workflow when turning a KiCad `.net` netlist into a fully placed, routed, copper-poured, and DRC-clean `.kicad_pcb` via Python (`pcbnew`).

## Workflow Steps

1. **Self-bootstrap to KiCad's Python runtime**:
   On macOS, `pcbnew` is bundled inside KiCad (`KiCad.app`) rather than system or virtualenv Python. Re-exec the generator script automatically when `import pcbnew` raises `ModuleNotFoundError`. See [kicad10_pcbnew_api.md](./references/kicad10_pcbnew_api.md).

2. **Parse the `.net` netlist dynamically**:
   Extract every component's `ref`, `value`, `footprint` (`lib:fp_name`), `tstamp`, custom fields (`LCSC`, `MPN`, `Manufacturer`, `Silkscreen`, `Notes`, `JLCPCB_Class`), `dnp` status (`Notes` containing `DNP`, `dnp_prefixes`, or `JLCPCB_Class == "DNP"`), manual THT CPL exclusion (`JLCPCB_Class == "Manual THT"` sets `exclude_from_pos_files=True` while keeping BOM inclusion), and all net connections (`(ref, pin)` nodes). Never hardcode net codes or component metadata that already exists in `.net`—consume each footprint's `Silkscreen` field directly (via `get_footprint_field(fp, "Silkscreen")` or `get_fp_silkscreen_field(fp)`) instead of maintaining duplicate label dicts that drift from the netlist.
   - Reusable implementation & `--netlist` summary CLI: [pcbnew_layout_template.py](./scripts/pcbnew_layout_template.py).

3. **Initialize the board safely & assign footprints**:
   - Write a minimal KiCad PCB shell and open it with `pcbnew.LoadBoard()` instead of calling `fp.Flip()` directly on an uninitialized `pcbnew.BOARD()`.
   - `board.Add(fp)` **before** calling `fp.Flip(pos, False)` or setting rotation (`Flip` must precede `SetOrientationDegrees`). Pass `show_ref=False` to `populate_footprints()` when suppressing default `fp.Reference()` silkscreen ahead of a value-only silkscreen pass.
   - Do **not** overwrite loaded footprints with `fp.SetFPID(pcbnew.LIB_ID(lib, fp_name))` when running in headless/sandboxed environments where global `fp-lib-table` cannot be opened, or `kicad-cli pcb drc` will emit `lib_footprint_issues` warnings for every footprint.
   - Mark optional / unpopulated parts (e.g., `TP1`–`TP8`, `dnp=True`, or by passing `dnp_prefixes=("TP",)` to `parse_netlist()`) and optical fiducials (`FID*`, via `populate_footprints()` / `add_fiducials()`, which also sets `fp.SetBoardOnly(True)`) with **all three** flags: `fp.SetDNP(True)`, `fp.SetExcludedFromBOM(True)`, and `fp.SetExcludedFromPosFiles(True)` so neither `TP*` nor `FID*` leak into JLCPCB CPL exports (`--smd-only --exclude-dnp`).

4. **Plan Eurorack / 2-layer sandwich placement**:
   Place panel-mounted controls on `F.Cu` aligned to panel bushing coordinates (applying footprint-origin-to-bushing mechanical offsets), and place headers, test points, and SMDs on `B.Cu`. Leave `>= 1.5–2.0 mm` silkscreen label corridors between SMD passive rows and adjacent IC/THT keepouts so local labels stay within `3.5 mm` tether bounds. See [routing_and_dfm_patterns.md](./references/routing_and_dfm_patterns.md).

5. **Route with DFM-safe rules and pour `GND` zones**:
   - Call `route_and_pour_board()` (or use `GridRouter` + `pour_gnd_zones()` / `stitch_gnd_voids()` directly) to handle IC decoupling/escapes, immediate primary-side SMD `GND` vias, automatic retry promotion of blocked nets, board-wide `GND` stitching vias, and `F.Cu`/`B.Cu` zone fills (`Edge.Cuts` pullback, `QR_BOX` and thermal heatsink keepouts).
   - Pre-place local `GND` stitching vias before general signal routing for **any** primary-side SMD `GND` pad sitting inside dense routing channels (on `F.Cu` or `B.Cu`, especially crystal load caps and IC decoupling caps), verifying straight stubs with `line_passable()`.
   - Reserve outward IC escape stubs `0.05–0.55 mm` beyond actual outer pad edges (`x0 - 0.55` / `x1 + 0.55`, never `cx ± 0.55` inside the pad) and pre-route decoupling cap power connections before general routing.
   - Block via centers inside exact SMD pad extents expanded by via radius (`margin=0.32` -> `0.50 mm` `can_place_via()` check radius), and use exact Euclidean pad-box clearance in `mark_pad_box()` to avoid blocking adjacent `0603` channels (`0` `VP-001` via-in-pad warnings).
   - For mixed trace widths and per-net via sizes (e.g. `0.62 mm` power trunks with `0.70/0.35 mm` power vias alongside `0.55/0.25 mm` signal vias), configure `GridRouter(..., via_diam=...)` and pass optional `track_width` / `via_diam` to `is_passable()`, `line_passable()`, `can_place_via()`, `mark_via_obstacle()`, `mark_via_block_circle()`, and `route()`. Verify `trunk_width + clearance` fits cleanly on the routing grid pitch (e.g., `0.62 + 0.14 = 0.76 mm` on a `0.25 mm` grid) and keep wide-trunk anchor exemptions tight (`anchor_r = 4` for `>= 0.60 mm` trunks vs `5` for `0.35 mm` rails).
   - Allow free `F.Cu <-> B.Cu` layer transitions at current-net THT barrels without emitting a duplicate `PCB_VIA` (`0` `holes_co_located`). Emit off-grid THT anchor snap stubs on **both** `F.Cu` and `B.Cu` when `hypot(x0 - sx, y0 - sy) > 0.01`, and include any PTH test point (`TP*`) on a power trunk net in `tht_points` for trunk graph verification.
   - Preserve multi-branch T-junction vertices when merging collinear path steps (`0` `track_dangling`). After PathFinder convergence (`total_ov == 0`), run **Pass A** (zero-history strict-clean polish minimizing `path_score() = (vias, bends, steps)`) and **Pass B** (`smooth_polylines_45()` cascading 3-pass exact-geometry 45° staircase collapse & corner diagonalization) before committing tracks to `pcbnew.BOARD`.
   - For dual-sided thermal heatsink pours (e.g., SOT-223 LDO tab), size the heatsink rectangle to the unobstructed `F.Cu` pocket around the regulator tab, reserve `B.Cu` + vias via `router.mark_static_rect(1, hx0, hy0, hx1, hy1, margin=0.35, block_via=True)` before routing, place a `1.40 mm` thermal via grid inside the overlap, and verify both layers with `verify_thermal_pour()` (single unbroken polygon, `>= 95%` fill ratio, zero bisecting traces).
   - Call `board.BuildConnectivity()` **both before and after** `pcbnew.ZONE_FILLER(board).Fill(board.Zones())` with `ISLAND_REMOVAL_MODE_ALWAYS`, and use `stitch_gnd_voids()` (BFS connected-component `live_polys`, up to 3 `NEVER -> ALWAYS` passes with `BuildConnectivity()` before each `Fill()`) so `B.Cu` pockets on segmented `F.Cu` boards stitch cleanly into a single connected GND component with `0` `unconnected_items`.

6. **Apply silkscreen & fab notes**:
   Pair layout generation with the [`kicad-silkscreen-markup`](../kicad-silkscreen-markup/SKILL.md) workflow using density-adaptive labeling (concise value-only tokens for `R*`/`C*` passives on dense sides, `<REF> + <VAL>` for active, polarized, and interface parts), polarity markings, QR placeholders, and `B.Fab` notes with strict local tethering (never use board-wide fallback scans). Before re-running a PCB generator on a board with manual KiCad GUI silkscreen edits, sync those edits first via `silk_layout.py --diff-git` / `--extract`, and optionally apply `silk_layout.json` via `silk_layout.apply_silk_layout_file(board, SILK_LAYOUT_PATH)` (see [silk_layout_workflow.md](../kicad-silkscreen-markup/references/silk_layout_workflow.md)) so rebuilds preserve synced silkscreen content and positioning.

## Mandatory Verification Sequence

Run all checks after any final edit to the generator script:

```bash
# 1. Mark executable (EXE001), lint against KiCad's bundled Python 3.9 runtime
#    (pcbnew runs on KiCad Python 3.9, whereas SKiDL scripts run in .venv Python 3.12-3.14),
#    format-check, and regenerate PCB
chmod +x generate_pcb.py
ruff check --target-version py39 generate_pcb.py && ruff format --check generate_pcb.py
python3 generate_pcb.py

# 2. KiCad DRC (with --severity-all and zone refill so silkscreen/copper warnings aren't hidden)
kicad-cli pcb drc --severity-all --refill-zones --format json --output /tmp/drc.json Board.kicad_pcb

# 3. Silkscreen tether-drift, keepout, and collision inspection
python3 .agents/skills/kicad-silkscreen-markup/scripts/silk_annotator.py --inspect Board.kicad_pcb

# 4. Eurorack mechanical check (if applicable)
python3 .agents/skills/eurorack-panel/scripts/generate_eurorack_panel.py --main-pcb Board.kicad_pcb --inspect

# 5. Optional full KiCad PCB static/DFM analysis (external aklofas/kicad-happy skill;
#    use .venv Python >= 3.10 since kicad_core/sexp.py fails under KiCad Python 3.9)
if [ -f .agents/skills/kicad/scripts/analyze_pcb.py ]; then
  .venv/bin/python .agents/skills/kicad/scripts/analyze_pcb.py Board.kicad_pcb --full --output /tmp/pcb_analysis.json
fi

# 6. Verify DNP / fiducial exclusion in exported SMT placement CSV (substitute --side front if top-populated)
kicad-cli pcb export pos --format csv --units mm --side back --smd-only --exclude-dnp --output /tmp/cpl_check.csv Board.kicad_pcb

# 7. Visual inspection of top and bottom 3D renders (render into workspace-local paths, not /tmp/;
#    omit --preset follow_pcb_editor so hidden KiCad GUI layers in *.kicad_prl never blank silk/copper)
mkdir -p analysis
kicad-cli pcb render --side top -o analysis/top.png --width 1200 --height 1600 --background transparent Board.kicad_pcb
kicad-cli pcb render --side bottom -o analysis/bottom.png --width 1200 --height 1600 --background transparent Board.kicad_pcb
```

Confirm:
- DRC (`--severity-all`) reports `0` violations/warnings, `0` unconnected items, and `0` schematic parity issues (if a `.kicad_sch` accompanies `Board.kicad_pcb`, verify it with `baml run --project-dir .agents/skills/skidl/scripts/verify_schematic` for `kicad-cli sch export netlist` parity and post-netlist `PWR_FLAG` ERC checks first).
- `silk_annotator.py --inspect` exits `0` with `RESULT: PASS` (`0` tether drift, `0` split pairs, `0` overlaps, `0` keepout hits, `0` QR via/track hits).
- (When optional `aklofas/kicad-happy` is installed) PCB analyzer reports `routing_complete: true`, `unrouted_net_count: 0`, `0` errors, and `0` `VP-001` via-in-pad warnings.
- Exported CPL CSV contains `0` `DNP` / `TP*` / `FID*` rows.
- Workspace-local `analysis/top.png` and `analysis/bottom.png` renders show legible text, tented vias, clean clearances, and expected side placement.
