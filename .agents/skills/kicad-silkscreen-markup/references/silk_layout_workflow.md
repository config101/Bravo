# Declarative `silk_layout.json` Workflow & Visual Preview Loop

Use [silk_layout.py](../scripts/silk_layout.py) and [render_silk_preview.py](../scripts/render_silk_preview.py) to adjust individual silkscreen labels without regenerating copper/zones or causing cascading shifts across neighboring parts.

---

## 1. Coordinate System & Schema (`silk_layout.json`)

- **Board-local mm:** All coordinates in `silk_layout.json` are relative to `board_origin_mm` (`AuxOrigin` when set, otherwise `Edge.Cuts` top-left `(x0, y0)`). Editing one footprint entry never shifts any neighbor.
- **Auto-placement opt-in:** Set any footprint entry to `"auto"` (e.g., `"C1": "auto"`) to let `--apply` place it via `place_ref_val_pair(..., val_only="auto")` around all pinned items.
- **Visual movement directions (bottom vs. top view):**
  - `F.SilkS` (`top` view): right = `+x`, left = `-x`, down = `+y`, up = `-y`.
  - `B.SilkS` (`bottom` view): **left = `+x`, right = `-x`**, down = `+y`, up = `-y` (the rear side is viewed horizontally mirrored).

```json
{
  "version": 1,
  "board_origin_mm": [100.0, 40.0],
  "board_size_mm": [30.0, 108.0],
  "qr_rects": [{"layer": "F.SilkS", "x0": 23.8, "y0": 1.0, "x1": 28.8, "y1": 6.0, "filled": true, "width": 0.15}],
  "dots": [],
  "segments": [],
  "board_texts": [],
  "footprints": {
    "U1": {
      "ref": {"layer": "B.SilkS", "x": 15.0, "y": 78.2, "deg": 0.0, "height": 0.8, "thickness": 0.15},
      "texts": [{"layer": "B.SilkS", "text": "TL074H", "x": 15.0, "y": 79.4, "deg": 0.0, "height": 0.8, "thickness": 0.15}]
    },
    "C1": "auto"
  }
}
```

---

## 2. Workflow A — Iterative Edits via `silk_layout.json`

1. **Extract an initial snapshot** (if `silk_layout.json` does not exist yet):
   ```bash
   python3 .agents/skills/kicad-silkscreen-markup/scripts/silk_layout.py \
     --pcb Board.kicad_pcb --extract --layout silk_layout.json
   ```
2. **Inspect the target neighborhood** (positions + `<= 5.0 mm` obstacles):
   ```bash
   python3 .agents/skills/kicad-silkscreen-markup/scripts/silk_layout.py \
     --pcb Board.kicad_pcb --show U1 C1
   ```
3. **Edit only the target entry in `silk_layout.json`**:
   - Keep `deg` at `0.0` or `90.0` (`B.SilkS` mirroring is handled automatically).
   - Keep `fp.Value()` hidden on `.Fab` (edit `texts` items, never unhide `fp.Value()`).
   - Stay within `3.5 mm` SMD / `6.0 mm` THT tether bounds and `<= 1.2 mm` `<REF>`/`<VAL>` pair split, clear of mask-expanded pads, `.Fab` bodies, silk shapes, and QR copper keepouts.
4. **Restamp in place (~1 s)** (preserves copper, tracks, vias, zones, and existing `B.Fab` notes unless `--restamp-fab-notes` is passed; exits non-zero if `inspect_board_silk` fails):
   ```bash
   python3 .agents/skills/kicad-silkscreen-markup/scripts/silk_layout.py \
     --pcb Board.kicad_pcb --apply --layout silk_layout.json
   ```
5. **Render and inspect a zoomed mm-ruler preview** (save into workspace-local `analysis/` or conversation artifacts, never `/tmp/` when viewing images; note that ruler alignment derives from the rendered board alpha bbox, so 3D bodies overhanging `Edge.Cuts` can slightly offset ruler ticks):
   ```bash
   .venv/bin/python .agents/skills/kicad-silkscreen-markup/scripts/render_silk_preview.py \
     --pcb Board.kicad_pcb --silk-layout silk_layout.json --ref U1 \
     --output analysis/silk_preview_U1.png
   ```

---

## 3. Workflow B — Sync Manual KiCad GUI Edits (Content + Positioning)

> **CRITICAL:** If silkscreen text content or positions were edited in KiCad PCB Editor, always run `--diff-git` / `--extract` **before** running `--apply` or your board generator script (`*_pcb.py`), or unsynced GUI edits will be overwritten.

### Step 1: Diff & Extract First

```bash
# Read-only item-level diff of renamed, added, removed, and moved texts vs. git HEAD
python3 .agents/skills/kicad-silkscreen-markup/scripts/silk_layout.py \
  --pcb Board.kicad_pcb --diff-git

# Extract current GUI silkscreen state into silk_layout.json
python3 .agents/skills/kicad-silkscreen-markup/scripts/silk_layout.py \
  --pcb Board.kicad_pcb --extract --layout silk_layout.json
```

### Step 2: Clean Up Hand-Dragged Alignment & Content Edits in `silk_layout.json`

1. **Snap pin-row labels:** Align vertical header pin labels to exact pad `Y` coordinates (or horizontal header labels to exact pad `X` coordinates). Keep crisp visual edge alignment:
   - On `F.SilkS`, visual left-alignment means matching `bbox.left` (`x_center = target_left + width / 2`).
   - On `B.SilkS`, visual left-alignment (looking at the back of the board) means matching `bbox.right` (`x_center = target_right - width / 2`).
2. **Center connector & board callouts:** Snap connector warnings/titles onto the connector centerline or open bay center (`deg: 0.0` or `90.0`).
3. **Resolve hidden carrier/board footprints (`UNLABELED`):** If the user hid a multi-header/carrier footprint's reference and deleted its secondary label (e.g., an Arduino shield carrier `A1`), `silk_annotator.py --inspect` reports `UNLABELED`. Rather than re-adding unwanted `B.SilkS` clutter, move an existing board title (such as `"PY32 Uno R3"` on `F.SilkS`) from top-level `board_texts` into that footprint's `"texts"` list (`"A1": {"ref": null, "texts": [...]}`), keeping identical visual output, `0` tether drift, and `100%` coverage.
4. **Propagate renamed component text upstream:** When a component's label text itself changed (not just coordinates), update `silk_layout.json`, any label override map in `*_pcb.py`, and upstream SKiDL `part.fields["Silkscreen"]` (if applicable) so schematic/netlist/PCB metadata stay aligned.

### Step 3: Keep PCB Generators (`*_pcb.py`) in Sync

- **Declarative hook (recommended):** In `*_pcb.py`, apply `silk_layout.json` automatically when present (with an explicit opt-out such as `--regenerate-silk` when deliberately regenerating from scratch):
  ```python
  import silk_layout as sl

  if SILK_LAYOUT_PATH.exists() and not args.regenerate_silk:
      sl.apply_silk_layout_file(board, SILK_LAYOUT_PATH)
  else:
      apply_procedural_silkscreen(board, footprints, components)
  ```
- **Procedural sync:** If `*_pcb.py` does not load `silk_layout.json`, update the corresponding `place_board_label()`, `add_silk_text()`, or `place_ref_val_pair()` calls in `*_pcb.py` so `make pcb` / `make rebuild` reproduces the synced layout.

### Step 4: Restamp, Verify, Rebuild Gerbers, and Avoid GUI Pitfalls

```bash
# Restamp cleaned layout onto PCB in place and verify RESULT: PASS
python3 .agents/skills/kicad-silkscreen-markup/scripts/silk_layout.py \
  --pcb Board.kicad_pcb --apply --layout silk_layout.json

# Verify zero DRC errors/warnings and rebuild production Gerbers
kicad-cli pcb drc --severity-all --refill-zones --schematic-parity --format json --output /tmp/drc.json Board.kicad_pcb
make production  # or your project's Gerber/production export command
```

- **Pitfall — `*.kicad_prl` + `--preset follow_pcb_editor`:** Turning off top or bottom layer visibility in KiCad PCB Editor persists that layer mask into `*.kicad_prl`, causing `kicad-cli pcb render --preset follow_pcb_editor` to render blank silkscreen/copper on hidden layers. Always verify using KiCad's default render preset (omit `--preset follow_pcb_editor`) or `render_silk_preview.py` (`--side top --full` and `--side bottom --full`).
- **Pitfall — `~Board.kicad_pcb.lck`:** When KiCad PCB Editor still has the board open, `--apply` updates disk only. Instruct the user to run **File → Revert** in KiCad PCB Editor before saving again from the GUI.
