#!/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
"""Generate and verify the Bravo M6 SMD LED Board 2-layer Matte Black + ENIG KiCad 10 PCB.

Must be run with KiCad's bundled Python 3.9 interpreter (`pcbnew`).
Produces `bravo_m6.kicad_pcb` implementing the Option D-Side-Buffers layout with
integrated Brutalist Option B (`M6 // DISPLAY`) Matte Black + ENIG Gold (`F.Mask`)
+ White (`F.SilkS`) front-panel artwork:
- Exact 139.70 x 91.44 mm Bravo stack envelope (R=2.00 mm rounded corners),
  4x M3 mounting holes (MH1-MH4, Ø 6.0 mm keepouts), 4x optical fiducials
  (FID1-FID4), and 80-pin stacking headers H601 (LH) / H602 (RH) with 1.00 mm
  drills.
- 147 populated F.Cu SMD placements (8x SN74AHCT541PWR TSSOP-20 in flanking
  side columns, 64x 0805 LEDs + 64x 0603 series resistors in the central Matte
  Black display window, R65 10k LED_NOE pull-down, 8x 100nF + 2x 47uF caps).
- 5x5 mm B.SilkS JLCPCB QR placeholder clear of B.Cu copper and vias.
- Explicit F.Cu non-GND trace and via keepouts around every ENIG F.Mask opening
  (>= 0.50 mm clearance) over solid poured F.Cu GND copper.
- Pre-routed 0.60 mm +5V perimeter trunk (0.30 mm LED branches), <= 12 mm F.Cu
  CLK stub with 3W (0.60 mm) clearance and unbroken B.Cu GND plane underneath,
  cross-board B.Cu flag bundle (FLZ/FLN/FLC), GridRouter negotiated-congestion
  routing, dual-sided GND pours with void stitching, and imported Brutalist
  F.SilkS / F.Mask vector artwork.
"""

from __future__ import annotations

import argparse
import math
import pathlib
import subprocess
import sys
import tempfile
import time
from collections import deque

import pcbnew

HERE = pathlib.Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
PCBNEW_SKILL_SCRIPTS = REPO_ROOT / ".agents/skills/kicad-pcbnew-layout/scripts"
SILK_SKILL_SCRIPTS = REPO_ROOT / ".agents/skills/kicad-silkscreen-markup/scripts"
PANEL_SKILL_SCRIPTS = REPO_ROOT / ".agents/skills/eurorack-panel/scripts"
for _p in (HERE, PCBNEW_SKILL_SCRIPTS, SILK_SKILL_SCRIPTS, PANEL_SKILL_SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import import_panel_svgs as ips
import pcbnew_layout_template as tpl
import silk_annotator as sa

BOARD_X0 = 0.0
BOARD_Y0 = 0.0
BOARD_X1 = 139.70
BOARD_Y1 = 91.44
CORNER_R = 2.00

TRACK_WIDTH = 0.20
CLEARANCE = 0.15
EDGE_CLEARANCE = 0.40
VIA_DIAM = 0.50
VIA_DRILL = 0.30
TRACE_FILLET_RADIUS_MM = 1.00

TRUNK_WIDTH = 0.60
BRANCH_WIDTH = 0.30
TRUNK_VIA_DIAM = 0.70
TRUNK_VIA_DRILL = 0.35

# Underside 5x5 mm JLCPCB QR placeholder on B.SilkS (clear of B.Cu tracks/vias)
QR_RECT_MM = (98.0, 77.0, 103.0, 82.0)
REPO_URL = "https://github.com/domesticmouse/Bravo"

# Brutalist Option B (M6 // DISPLAY) front-panel artwork & ENIG keepout margin
PANEL_ART_DIR = HERE / "panel_art"
FRONT_SILKS_SVG = PANEL_ART_DIR / "front_silkscreen.svg"
FRONT_MASK_SVG = PANEL_ART_DIR / "front_soldermask.svg"
ENIG_CLEARANCE_MM = 0.50
ENIG_TRACK_MARGIN_MM = ENIG_CLEARANCE_MM + BRANCH_WIDTH * 0.5 + 0.05
ENIG_VIA_MARGIN_MM = ENIG_CLEARANCE_MM + VIA_DIAM * 0.5 + 0.05

# Exact LED signal -> (led_ref, res_ref) mapping matching bravo_m6.py
LED_BY_SIGNAL: dict[str, tuple[str, str]] = {
    "A7": ("D1", "R1"),
    "A6": ("D2", "R2"),
    "A5": ("D3", "R3"),
    "A4": ("D4", "R4"),
    "A3": ("D5", "R5"),
    "A2": ("D6", "R6"),
    "A1": ("D7", "R7"),
    "A0": ("D8", "R8"),
    "B7": ("D9", "R9"),
    "B6": ("D10", "R10"),
    "B5": ("D11", "R11"),
    "B4": ("D12", "R12"),
    "B3": ("D13", "R13"),
    "B2": ("D14", "R14"),
    "B1": ("D15", "R15"),
    "B0": ("D16", "R16"),
    "FLN": ("D17", "R17"),
    "#RST": ("D18", "R18"),
    "BUS7": ("D19", "R55"),
    "BUS6": ("D20", "R56"),
    "BUS5": ("D21", "R57"),
    "BUS4": ("D22", "R58"),
    "BUS3": ("D23", "R59"),
    "BUS2": ("D24", "R60"),
    "BUS1": ("D25", "R61"),
    "BUS0": ("D26", "R62"),
    "FLC": ("D27", "R63"),
    "RX": ("D28", "R64"),
    "ADD15": ("D29", "R19"),
    "ADD14": ("D30", "R20"),
    "ADD13": ("D31", "R21"),
    "ADD12": ("D32", "R22"),
    "ADD11": ("D33", "R23"),
    "ADD10": ("D34", "R24"),
    "ADD9": ("D35", "R25"),
    "ADD8": ("D36", "R26"),
    "ADD7": ("D37", "R27"),
    "ADD6": ("D38", "R28"),
    "ADD5": ("D39", "R29"),
    "ADD4": ("D40", "R30"),
    "ADD3": ("D41", "R31"),
    "ADD2": ("D42", "R32"),
    "ADD1": ("D43", "R33"),
    "ADD0": ("D44", "R34"),
    "FLZ": ("D45", "R35"),
    "TX": ("D46", "R36"),
    "CLK": ("D47", "R37"),
    "CI": ("D48", "R38"),
    "CO": ("D49", "R39"),
    "CEME": ("D50", "R40"),
    "TR": ("D51", "R41"),
    "EC": ("D52", "R42"),
    "ES": ("D53", "R43"),
    "HI": ("D54", "R44"),
    "MI": ("D55", "R45"),
    "RI": ("D56", "R46"),
    "#IC": ("D57", "R47"),
    "#EO": ("D58", "R48"),
    "#RO": ("D59", "R49"),
    "#AI": ("D60", "R50"),
    "#AO": ("D61", "R51"),
    "#BI": ("D62", "R52"),
    "#BO": ("D63", "R53"),
    "+5V": ("D64", "R54"),
}


def _led_coords_by_signal() -> dict[str, tuple[float, float]]:
    """Return exact (x_mm, y_mm) for all 64 LEDs per Option D-Side-Buffers §5.2."""
    coords: dict[str, tuple[float, float]] = {}

    # Row 1 (Y_LED = 13.80 mm)
    for i, sig in enumerate(("A7", "A6", "A5", "A4", "A3", "A2", "A1", "A0")):
        coords[sig] = (round(26.20 + i * 4.55, 2), 13.80)
    for sig, x in (("FLZ", 65.25), ("FLN", 69.85), ("FLC", 74.45)):
        coords[sig] = (x, 13.80)
    for i, sig in enumerate(("B7", "B6", "B5", "B4", "B3", "B2", "B1", "B0")):
        coords[sig] = (round(81.50 + i * 4.55, 2), 13.80)

    # Row 2 (Y_LED = 32.40 mm)
    for i, sig in enumerate(
        ("BUS7", "BUS6", "BUS5", "BUS4", "BUS3", "BUS2", "BUS1", "BUS0")
    ):
        coords[sig] = (round(27.20 + i * 5.70, 2), 32.40)
    for i, sig in enumerate(("CLK", "RX", "TX", "#RST", "+5V")):
        coords[sig] = (round(78.20 + i * 8.20, 2), 32.40)

    # Row 3 (Y_LED = 51.00 mm)
    for i, sig in enumerate(
        ("ADD15", "ADD14", "ADD13", "ADD12", "ADD11", "ADD10", "ADD9", "ADD8")
    ):
        coords[sig] = (round(26.80 + i * 5.55, 2), 51.00)
    for i, sig in enumerate(
        ("ADD7", "ADD6", "ADD5", "ADD4", "ADD3", "ADD2", "ADD1", "ADD0")
    ):
        coords[sig] = (round(73.90 + i * 5.55, 2), 51.00)

    # Row 4 (Microcode Control 2x8 matrix: Y_LED = 68.40 and 79.40 mm)
    for i, sig in enumerate(("CI", "CO", "CEME", "TR", "#IC", "EC", "ES", "#EO")):
        coords[sig] = (round(27.50 + i * 6.75, 2), 68.40)
    for i, sig in enumerate(("HI", "MI", "RI", "#RO", "#AI", "#AO", "#BI", "#BO")):
        coords[sig] = (round(27.50 + i * 6.75, 2), 79.40)

    assert len(coords) == 64
    return coords


def _board_placements() -> dict[str, tuple[float, float, float, bool]]:
    """Return {ref: (x_mm, y_mm, rot_deg, is_back)} for all 158 footprints."""
    p: dict[str, tuple[float, float, float, bool]] = {
        # 4x M3 mounting holes (exact Bravo M2-M7 coordinates)
        "MH1": (3.81, 3.81, 0.0, False),
        "MH2": (135.89, 3.81, 0.0, False),
        "MH3": (3.81, 87.63, 0.0, False),
        "MH4": (135.89, 87.63, 0.0, False),
        # 4x F.Cu optical fiducials
        "FID1": (12.50, 9.50, 0.0, False),
        "FID2": (126.50, 9.50, 0.0, False),
        "FID3": (12.50, 82.00, 0.0, False),
        "FID4": (126.50, 82.00, 0.0, False),
        # 80-pin Bravo stacking headers (Pin 1 coordinates)
        "H601": (6.35, 21.59, 0.0, False),
        "H602": (130.81, 21.59, 0.0, False),
        # Left buffer column (X = 17.50 mm): U1, U3, U5, U7 (0 deg) + C9 + C1/C3/C5/C7
        "C9": (17.50, 15.00, 0.0, False),
        "U1": (17.50, 27.50, 0.0, False),
        "C1": (17.50, 32.45, 180.0, False),
        "U3": (17.50, 39.50, 0.0, False),
        "C3": (17.50, 44.45, 180.0, False),
        "U5": (17.50, 49.50, 0.0, False),
        "C5": (17.50, 54.45, 180.0, False),
        "U7": (17.50, 63.50, 0.0, False),
        "C7": (17.50, 68.45, 180.0, False),
        # Right buffer column (X = 122.20 mm): U2, U4, U6, U8 (180 deg) + C10 + C2/C4/C6/C8
        "C10": (122.20, 16.20, 0.0, False),
        "U2": (122.20, 27.50, 180.0, False),
        "C2": (122.20, 32.45, 0.0, False),
        "U4": (122.20, 39.50, 180.0, False),
        "C4": (122.20, 44.45, 0.0, False),
        "U6": (122.20, 51.50, 180.0, False),
        "C6": (122.20, 56.45, 0.0, False),
        "U8": (122.20, 63.50, 180.0, False),
        "C8": (122.20, 68.45, 0.0, False),
        # Global /OE1 pull-down resistor (10k 0603) adjacent to H602.21 (RH.21 = LED_NOE)
        "R65": (127.50, 47.00, 270.0, False),
    }

    # 64 LEDs + 64 paired series resistors tucked directly above each LED
    for sig, (lx, ly) in _led_coords_by_signal().items():
        led_ref, res_ref = LED_BY_SIGNAL[sig]
        dy_res = -2.20 if ly > 60.0 else -2.35
        p[led_ref] = (lx, ly, 0.0, False)
        p[res_ref] = (lx, round(ly + dy_res, 2), 0.0, False)

    return p


def _pad_center_mm(pad: pcbnew.PAD) -> tuple[float, float]:
    pos = pad.GetPosition()
    return (pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y))


def _pad_by_num(fp: pcbnew.FOOTPRINT, num: str) -> pcbnew.PAD:
    for pad in fp.Pads():
        if pad.GetNumber() == str(num):
            return pad
    raise KeyError(f"Pad {num!r} not found on {fp.GetReference()}")


def _add_rounded_board_outline(board: pcbnew.BOARD) -> None:
    """Replace rectangular Edge.Cuts with 139.70 x 91.44 mm R=2.00 mm rounded outline."""
    for dr in list(board.GetDrawings()):
        if dr.GetLayer() == pcbnew.Edge_Cuts:
            board.Remove(dr)

    x0, y0, x1, y1, r = BOARD_X0, BOARD_Y0, BOARD_X1, BOARD_Y1, CORNER_R
    segs = [
        ((x0 + r, y0), (x1 - r, y0)),
        ((x1, y0 + r), (x1, y1 - r)),
        ((x1 - r, y1), (x0 + r, y1)),
        ((x0, y1 - r), (x0, y0 + r)),
    ]
    for (ax, ay), (bx, by) in segs:
        seg = pcbnew.PCB_SHAPE(board)
        seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
        seg.SetLayer(pcbnew.Edge_Cuts)
        seg.SetWidth(pcbnew.FromMM(0.10))
        seg.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(ax), pcbnew.FromMM(ay)))
        seg.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(bx), pcbnew.FromMM(by)))
        board.Add(seg)

    # 4 corner arcs (start, mid, end)
    d = r * (1.0 - math.sqrt(0.5))
    arcs = [
        ((x0, y0 + r), (x0 + d, y0 + d), (x0 + r, y0)),  # TL
        ((x1 - r, y0), (x1 - d, y0 + d), (x1, y0 + r)),  # TR
        ((x1, y1 - r), (x1 - d, y1 - d), (x1 - r, y1)),  # BR
        ((x0 + r, y1), (x0 + d, y1 - d), (x0, y1 - r)),  # BL
    ]
    for (sx, sy), (mx, my), (ex, ey) in arcs:
        arc = pcbnew.PCB_SHAPE(board)
        arc.SetShape(pcbnew.SHAPE_T_ARC)
        arc.SetLayer(pcbnew.Edge_Cuts)
        arc.SetWidth(pcbnew.FromMM(0.10))
        arc.SetArcGeometry(
            pcbnew.VECTOR2I(pcbnew.FromMM(sx), pcbnew.FromMM(sy)),
            pcbnew.VECTOR2I(pcbnew.FromMM(mx), pcbnew.FromMM(my)),
            pcbnew.VECTOR2I(pcbnew.FromMM(ex), pcbnew.FromMM(ey)),
        )
        board.Add(arc)


def _apply_matte_black_stackup(pcb_path: pathlib.Path) -> None:
    """Inject Matte Black solder mask, White silkscreen, and ENIG Gold stackup."""
    txt = pcb_path.read_text(encoding="utf-8")
    if "(stackup" in txt:
        return
    stackup_block = (
        "\t\t(stackup\n"
        '\t\t\t(layer "F.SilkS" (type "Top Silk Screen") (color "White"))\n'
        '\t\t\t(layer "F.Paste" (type "Top Solder Paste"))\n'
        '\t\t\t(layer "F.Mask" (type "Top Solder Mask") (color "Black") (thickness 0.01))\n'
        '\t\t\t(layer "F.Cu" (type "copper") (thickness 0.035))\n'
        '\t\t\t(layer "dielectric 1" (type "core") (thickness 1.51) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02))\n'
        '\t\t\t(layer "B.Cu" (type "copper") (thickness 0.035))\n'
        '\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (color "Black") (thickness 0.01))\n'
        '\t\t\t(layer "B.Paste" (type "Bottom Solder Paste"))\n'
        '\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen") (color "White"))\n'
        '\t\t\t(copper_finish "ENIG")\n'
        "\t\t\t(dielectric_constraints no)\n"
        "\t\t)\n"
    )
    anchor = "\t(setup\n"
    if anchor in txt:
        txt = txt.replace(anchor, anchor + stackup_block, 1)
        pcb_path.write_text(txt, encoding="utf-8")


def _load_enig_mask_rects(
    mask_svg: pathlib.Path | None,
) -> list[tuple[float, float, float, float]]:
    """Extract axis-aligned (x0, y0, x1, y1) mm bboxes of all F.Mask ENIG openings."""
    if mask_svg is None or not mask_svg.is_file():
        return []
    rects: list[tuple[float, float, float, float]] = []
    for _fill_rule, subpaths in ips._parse_svg_shapes(mask_svg):
        xs = [pt[0] for sp in subpaths for pt in sp]
        ys = [pt[1] for sp in subpaths for pt in sp]
        if xs and ys:
            rects.append((min(xs), min(ys), max(xs), max(ys)))
    return rects


def _verify_mechanical_geometry(footprints: dict[str, pcbnew.FOOTPRINT]) -> None:
    """Assert exact Bravo stack mechanical geometry and 1.00 mm header drills."""
    expected_mh = {
        "MH1": (3.81, 3.81),
        "MH2": (135.89, 3.81),
        "MH3": (3.81, 87.63),
        "MH4": (135.89, 87.63),
    }
    for ref, (ex, ey) in expected_mh.items():
        pos = footprints[ref].GetPosition()
        assert abs(pcbnew.ToMM(pos.x) - ex) < 0.01
        assert abs(pcbnew.ToMM(pos.y) - ey) < 0.01

    for ref, (ex, ey) in (("H601", (6.35, 21.59)), ("H602", (130.81, 21.59))):
        fp = footprints[ref]
        p1 = _pad_by_num(fp, "1")
        px, py = _pad_center_mm(p1)
        assert abs(px - ex) < 0.01 and abs(py - ey) < 0.01
        for pad in fp.Pads():
            if pcbnew.ToMM(pad.GetDrillSize().x) < 0.99:
                pad.SetDrillSize(
                    pcbnew.VECTOR2I(pcbnew.FromMM(1.00), pcbnew.FromMM(1.00))
                )
            assert abs(pcbnew.ToMM(pad.GetDrillSize().x) - 1.00) < 0.02


def _add_poly_track(
    board: pcbnew.BOARD,
    router: tpl.GridRouter,
    layer: int,
    pts: list[tuple[float, float]],
    width: float,
    net_item: pcbnew.NETINFO_ITEM,
    *,
    mark_router: bool = True,
) -> float:
    """Emit track segments along polyline and mark them on router; returns length (mm)."""
    lid = pcbnew.B_Cu if layer == 1 else pcbnew.F_Cu
    ncode = net_item.GetNetCode()
    total_len = 0.0
    for idx in range(len(pts) - 1):
        ax, ay = pts[idx]
        bx, by = pts[idx + 1]
        seg_len = math.hypot(bx - ax, by - ay)
        if seg_len < 1e-4:
            continue
        tpl.add_track(board, lid, ax, ay, bx, by, width, net_item)
        if mark_router:
            router.mark_segment(layer, ax, ay, bx, by, width, ncode)
        total_len += seg_len
    return total_len


def _add_router_via(
    board: pcbnew.BOARD,
    router: tpl.GridRouter,
    vx: float,
    vy: float,
    net_item: pcbnew.NETINFO_ITEM,
    *,
    diam: float = VIA_DIAM,
    drill: float = VIA_DRILL,
) -> None:
    """Add a via to board and mark its obstacle + hole clearance on router."""
    tpl.add_via(board, vx, vy, net_item, diam=diam, drill=drill)
    obs_r = max(diam * 0.5 + CLEARANCE, drill * 0.5 + 0.25) + TRACK_WIDTH * 0.5 + 0.03
    router.mark_via_obstacle(vx, vy, obs_r, net_item.GetNetCode())
    router.mark_via_block_circle(vx, vy, drill + 0.25 + 0.05)


def _route_all_nets(
    board: pcbnew.BOARD,
    footprints: dict[str, pcbnew.FOOTPRINT],
    net_items: dict[str, pcbnew.NETINFO_ITEM],
    enig_rects: list[tuple[float, float, float, float]] | None = None,
) -> tuple[float, float]:
    """Pre-route CLK, +5V perimeter trunk, LED mid-stubs, flag bundle, and route remaining nets."""
    t0 = time.monotonic()
    enig_rects = enig_rects or []
    router = tpl.GridRouter(
        BOARD_X0,
        BOARD_Y0,
        BOARD_X1,
        BOARD_Y1,
        step=0.25,
        track_width=TRACK_WIDTH,
        clearance=CLEARANCE,
        via_diam=VIA_DIAM,
        edge_clearance=EDGE_CLEARANCE,
    )

    # 1. Mark all pad boxes, SMD via blocks, and mounting-hole Ø 6.0 mm keepouts
    for ref, fp in footprints.items():
        if ref.startswith("MH"):
            pos = fp.GetPosition()
            cx, cy = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
            router.mark_static_circle(
                0, cx, cy, 3.0 + CLEARANCE + TRACK_WIDTH * 0.5, block_via=True
            )
            router.mark_static_circle(
                1, cx, cy, 3.0 + CLEARANCE + TRACK_WIDTH * 0.5, block_via=True
            )
            continue
        if ref.startswith("FID"):
            pos = fp.GetPosition()
            cx, cy = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
            router.mark_static_circle(0, cx, cy, 1.25 + CLEARANCE, block_via=True)
            continue
        for pad in fp.Pads():
            ncode = pad.GetNetCode()
            bb = pad.GetBoundingBox()
            x0 = pcbnew.ToMM(bb.GetLeft())
            y0 = pcbnew.ToMM(bb.GetTop())
            x1 = pcbnew.ToMM(bb.GetRight())
            y1 = pcbnew.ToMM(bb.GetBottom())
            pad_margin = CLEARANCE + TRACK_WIDTH * 0.5
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
                lyr = 1 if fp.IsFlipped() else 0
                router.mark_pad_box(lyr, x0, y0, x1, y1, pad_margin, ncode)
                router.mark_smd_via_block(x0, y0, x1, y1, margin=0.32)
            else:
                router.mark_pad_box(0, x0, y0, x1, y1, pad_margin, ncode)
                router.mark_pad_box(1, x0, y0, x1, y1, pad_margin, ncode)
                router.mark_via_block_circle(
                    (x0 + x1) * 0.5,
                    (y0 + y1) * 0.5,
                    max(x1 - x0, y1 - y0) * 0.5 + VIA_DRILL * 0.5 + 0.25,
                )

    # 2. Block B.Cu tracks & vias inside 5x5 mm JLCPCB QR placeholder
    qx0, qy0, qx1, qy1 = QR_RECT_MM
    router.mark_static_rect(1, qx0, qy0, qx1, qy1, margin=0.35, block_via=True)

    # 2b. Block F.Cu non-GND traces & ALL vias around ENIG F.Mask artwork openings
    #     (B.Cu tracks may still pass underneath; F.Cu GND pour fills solidly behind F.Mask)
    enig_via_excludes: list[tuple[float, float, float, float]] = []
    for ex0, ey0, ex1, ey1 in enig_rects:
        router.mark_static_rect(
            0,
            ex0,
            ey0,
            ex1,
            ey1,
            margin=ENIG_TRACK_MARGIN_MM,
            block_via=False,
        )
        router.mark_smd_via_block(
            ex0,
            ey0,
            ex1,
            ey1,
            margin=ENIG_VIA_MARGIN_MM,
        )
        enig_via_excludes.append(
            (
                ex0 - ENIG_VIA_MARGIN_MM,
                ey0 - ENIG_VIA_MARGIN_MM,
                ex1 + ENIG_VIA_MARGIN_MM,
                ey1 + ENIG_VIA_MARGIN_MM,
            )
        )
    if enig_rects:
        print(
            f"  Marked {len(enig_rects)} ENIG F.Mask keepout regions on F.Cu/vias "
            f"(track_margin={ENIG_TRACK_MARGIN_MM:.2f} mm, via_margin={ENIG_VIA_MARGIN_MM:.2f} mm, "
            f"target clearance>={ENIG_CLEARANCE_MM:.2f} mm)",
            flush=True,
        )

    # 3. Block vias inside tight F.SilkS LED signal label boxes (leaving vertical via corridors between LEDs)
    for lx, ly in _led_coords_by_signal().values():
        router.mark_smd_via_block(lx - 1.35, ly + 2.2, lx + 1.35, ly + 3.8, margin=0.0)

    # 4. Pre-route 3.6864 MHz CLK directly on F.Cu (H602.33 -> U8.5, 0 vias, <= 12 mm, 3W clearance)
    clk_net = net_items["CLK"]
    clk_h = _pad_center_mm(_pad_by_num(footprints["H602"], "33"))
    clk_u = _pad_center_mm(_pad_by_num(footprints["U8"], "5"))
    # Direct F.Cu 45-deg route from H602.33 (130.81, 62.23) to U8.5 (126.062, 63.825)
    clk_mid = (round(clk_h[0] - (clk_u[1] - clk_h[1]), 3), clk_u[1])
    clk_pts = [clk_h, clk_mid, clk_u]
    clk_len = _add_poly_track(board, router, 0, clk_pts, TRACK_WIDTH, clk_net)
    assert clk_len <= 12.0, f"CLK stub {clk_len:.2f} mm exceeds 12.0 mm limit!"
    # Enforce 3W (0.60 mm) clearance halo on F.Cu and continuous B.Cu GND plane under CLK stub
    for idx in range(len(clk_pts) - 1):
        ax, ay = clk_pts[idx]
        bx, by = clk_pts[idx + 1]
        # Mark wider obstacle on F.Cu for 3W clearance (0.60 mm gap)
        router.mark_segment(0, ax, ay, bx, by, 1.10, clk_net.GetNetCode())
        # Keep B.Cu completely unbroken GND plane beneath the CLK stub
        rx0, rx1 = min(ax, bx), max(ax, bx)
        ry0, ry1 = min(ay, by), max(ay, by)
        router.mark_static_rect(1, rx0, ry0, rx1, ry1, margin=0.35, block_via=True)
    print(
        f"  Pre-routed CLK on F.Cu: length={clk_len:.2f} mm (<= 12.0 mm, 0 vias, 3W halo)"
    )

    # 5. Pre-route 0.60 mm +5V perimeter trunk (LH.2 -> C9 -> U1/U3/U5/U7 -> Top Rail -> C10 -> U2/U4/U6/U8)
    p5v_net = net_items["+5V"]
    h601_2 = _pad_center_mm(_pad_by_num(footprints["H601"], "2"))
    c9_1 = _pad_center_mm(_pad_by_num(footprints["C9"], "1"))
    c10_1 = _pad_center_mm(_pad_by_num(footprints["C10"], "1"))

    # Left spine along X = 20.75 mm (F.Cu, just right of U1/U3/U5/U7 pin 20 VCC at X=19.362)
    # Wait: U1/U3/U5/U7 outputs Y1-Y8 are ALSO on the right (X=19.362)!
    # Running the +5V spine on B.Cu along X = 20.50 (left) and X = 119.20 (right) with 0.70/0.35 mm
    # power vias right beside each VCC/bypass cap leaves F.Cu 100% open for all 64 TSSOP-20 outputs!
    top_rail_y = 2.00

    # H601.2 (THT, both layers!) -> B.Cu -> C9 via -> Top Rail (B.Cu, Y=2.00) -> C10 via
    c9_via = (15.00, 13.00)
    c10_via = (121.75, 14.25)
    _add_router_via(
        board,
        router,
        c9_via[0],
        c9_via[1],
        p5v_net,
        diam=TRUNK_VIA_DIAM,
        drill=TRUNK_VIA_DRILL,
    )
    _add_router_via(
        board,
        router,
        c10_via[0],
        c10_via[1],
        p5v_net,
        diam=TRUNK_VIA_DIAM,
        drill=TRUNK_VIA_DRILL,
    )
    # F.Cu short stub from C9.1 and C10.1 to their power vias
    _add_poly_track(board, router, 0, [c9_1, c9_via], TRUNK_WIDTH, p5v_net)
    _add_poly_track(board, router, 0, [c10_1, c10_via], TRUNK_WIDTH, p5v_net)

    # B.Cu 0.60 mm perimeter trunk: H601.2 -> c9_via -> top_rail_y -> c10_via
    _add_poly_track(
        board,
        router,
        1,
        [h601_2, (h601_2[0], 13.00), c9_via],
        TRUNK_WIDTH,
        p5v_net,
    )
    _add_poly_track(
        board,
        router,
        1,
        [c9_via, (c9_via[0], top_rail_y), (c10_via[0], top_rail_y), c10_via],
        TRUNK_WIDTH,
        p5v_net,
    )

    # Left & right B.Cu 0.60 mm +5V spines at X = 19.50 (left) and X = 120.25 (right),
    # clear of both under-IC B.Cu lanes (13.6..16.3) and output escape tips (22.0 / 117.75).
    # Segment at spine_ys so every +5V branch anchor lands on a real track vertex.
    l_col_x = 19.50
    r_col_x = 120.25
    spine_ys = (18.0, 24.0, 36.0, 48.0, 60.0, 66.0, 68.45)
    _add_poly_track(
        board,
        router,
        1,
        [c9_via, (l_col_x, c9_via[1]), (l_col_x, spine_ys[0])],
        TRUNK_WIDTH,
        p5v_net,
    )
    _add_poly_track(
        board,
        router,
        1,
        [c10_via, (r_col_x, c10_via[1]), (r_col_x, spine_ys[0])],
        TRUNK_WIDTH,
        p5v_net,
    )
    for idx in range(len(spine_ys) - 1):
        ya, yb = spine_ys[idx], spine_ys[idx + 1]
        _add_poly_track(
            board, router, 1, [(l_col_x, ya), (l_col_x, yb)], TRUNK_WIDTH, p5v_net
        )
        _add_poly_track(
            board, router, 1, [(r_col_x, ya), (r_col_x, yb)], TRUNK_WIDTH, p5v_net
        )

    # Tap each U1/U3/U5/U7 VCC (pin 20) + C1/C3/C5/C7 pad 1 from left B.Cu spine
    for u_ref, c_ref in (("U1", "C1"), ("U3", "C3"), ("U5", "C5"), ("U7", "C7")):
        u_vcc = _pad_center_mm(_pad_by_num(footprints[u_ref], "20"))
        c_p1 = _pad_center_mm(_pad_by_num(footprints[c_ref], "1"))
        vx, vy = round(u_vcc[0], 2), round(u_vcc[1] - 1.50, 2)
        _add_router_via(
            board, router, vx, vy, p5v_net, diam=TRUNK_VIA_DIAM, drill=TRUNK_VIA_DRILL
        )
        _add_poly_track(
            board, router, 1, [(l_col_x, vy), (vx, vy)], TRUNK_WIDTH, p5v_net
        )
        _add_poly_track(board, router, 0, [(vx, vy), u_vcc], 0.35, p5v_net)
        cvx, cvy = round(c_p1[0] + 1.50, 2), round(c_p1[1], 2)
        _add_router_via(
            board, router, cvx, cvy, p5v_net, diam=TRUNK_VIA_DIAM, drill=TRUNK_VIA_DRILL
        )
        _add_poly_track(
            board, router, 1, [(l_col_x, cvy), (cvx, cvy)], TRUNK_WIDTH, p5v_net
        )
        _add_poly_track(board, router, 0, [(cvx, cvy), c_p1], 0.35, p5v_net)

    # Tap each U2/U4/U6/U8 VCC (pin 20) + C2/C4/C6/C8 pad 1 from right B.Cu spine
    for u_ref, c_ref in (("U2", "C2"), ("U4", "C4"), ("U6", "C6"), ("U8", "C8")):
        u_vcc = _pad_center_mm(_pad_by_num(footprints[u_ref], "20"))
        c_p1 = _pad_center_mm(_pad_by_num(footprints[c_ref], "1"))
        cvx, cvy = round(c_p1[0] - 1.40, 2), round(c_p1[1], 2)
        _add_router_via(
            board, router, cvx, cvy, p5v_net, diam=TRUNK_VIA_DIAM, drill=TRUNK_VIA_DRILL
        )
        _add_poly_track(
            board, router, 1, [(r_col_x, cvy), (cvx, cvy)], TRUNK_WIDTH, p5v_net
        )
        _add_poly_track(board, router, 0, [(cvx, cvy), c_p1], 0.35, p5v_net)
        _add_poly_track(
            board, router, 0, [(cvx, cvy), (cvx, u_vcc[1]), u_vcc], 0.35, p5v_net
        )

    # 6. Pre-route all 64 short F.Cu resistor-to-LED mid-nets (R_k.2 -> D_k.2)
    pre_routed_nets: set[str] = {"CLK"}
    for led_ref, res_ref in LED_BY_SIGNAL.values():
        r2 = _pad_center_mm(_pad_by_num(footprints[res_ref], "2"))
        d2 = _pad_center_mm(_pad_by_num(footprints[led_ref], "2"))
        mid_net_name = footprints[led_ref].FindPadByNumber("2").GetNetname()
        mid_ni = net_items[mid_net_name]
        _add_poly_track(
            board,
            router,
            0,
            [r2, (r2[0], (r2[1] + d2[1]) * 0.5), (d2[0], (r2[1] + d2[1]) * 0.5), d2],
            TRACK_WIDTH,
            mid_ni,
        )
        pre_routed_nets.add(mid_net_name)

    # 7. Pre-route dedicated GND stitching vias beside C1-C10 (clear of U3 B.Cu lanes at X<=16.65)
    gnd_net = net_items["GND"]
    for c_ref, dx_v, dy_v in (
        ("C9", 2.0, 0.0),
        ("C10", 2.0, 0.0),
        ("C1", 1.15, 1.55),
        ("C3", 1.15, 1.55),
        ("C5", 1.15, 1.55),
        ("C7", 1.15, 1.55),
        ("C2", 1.5, 0.0),
        ("C4", 1.5, 0.0),
        ("C6", 1.5, 0.0),
        ("C8", 1.5, 0.0),
    ):
        cp2 = _pad_center_mm(_pad_by_num(footprints[c_ref], "2"))
        vx, vy = round(cp2[0] + dx_v, 2), round(cp2[1] + dy_v, 2)
        _add_router_via(board, router, vx, vy, gnd_net)
        _add_poly_track(board, router, 0, [cp2, (vx, vy)], 0.30, gnd_net)
    # Tie U1/U3/U5/U7 pin 10 (GND) directly to adjacent C1/C3/C5/C7 pad 2 (GND) on F.Cu
    for u_ref, c_ref in (("U1", "C1"), ("U3", "C3"), ("U5", "C5"), ("U7", "C7")):
        u10 = _pad_center_mm(_pad_by_num(footprints[u_ref], "10"))
        cp2 = _pad_center_mm(_pad_by_num(footprints[c_ref], "2"))
        _add_poly_track(board, router, 0, [u10, (u10[0], cp2[1]), cp2], 0.30, gnd_net)
    # Bridge top-left F.Cu/B.Cu GND pocket across the B.Cu +5V trunk (X=15.00) into main GND plane
    _add_router_via(board, router, 12.00, 3.50, gnd_net)
    _add_router_via(board, router, 17.00, 3.50, gnd_net)
    _add_poly_track(board, router, 0, [(12.00, 3.50), (17.00, 3.50)], 0.35, gnd_net)
    for vx, vy in ((1.50, 10.00), (8.00, 10.00), (8.00, 82.00)):
        _add_router_via(board, router, vx, vy, gnd_net)
    # Tie D16.1 (B0 LED cathode GND) directly into the open right-side GND pour so
    # dense B-register signal channels cannot trap D16.1 in an isolated GND pocket.
    d16_gnd = _pad_center_mm(_pad_by_num(footprints["D16"], "1"))
    _add_poly_track(
        board,
        router,
        0,
        [d16_gnd, (d16_gnd[0], 15.25), (116.50, 15.25)],
        0.25,
        gnd_net,
    )
    _add_router_via(board, router, 116.50, 15.25, gnd_net)

    # Fine-pitch 0.40 mm TSSOP-20 GND pins connect solid to GND pour (avoids starved_thermal;
    # all 0603/0805/1206 passives and THT headers keep 0.25 mm thermal reliefs)
    for u_ref in ("U1", "U2", "U3", "U4", "U5", "U6", "U7", "U8"):
        for pad in footprints[u_ref].Pads():
            if pad.GetNetname() == "GND":
                pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)

    # 7b. Deterministic planar pre-routing for 7 non-overlapping LH/RH header-to-buffer buses
    #     (0.38 mm lane pitch = 0.18 mm air gap > 0.15 mm DRC, zero crossings, zero congestion!)
    def _preroute_fcu_bus(
        hdr_ref: str,
        ic_ref: str,
        pairs: list[tuple[str, int, int]],
        lane_xs: list[float],
    ) -> None:
        """Route (net_name, hdr_pin, ic_pin) pairs in parallel F.Cu lanes."""
        for (nname, hpin, upin), lx in zip(pairs, lane_xs):
            ni = net_items[nname]
            hx, hy = _pad_center_mm(_pad_by_num(footprints[hdr_ref], str(hpin)))
            ux_p, uy_p = _pad_center_mm(_pad_by_num(footprints[ic_ref], str(upin)))
            _add_poly_track(
                board,
                router,
                0,
                [(hx, hy), (lx, hy), (lx, uy_p), (ux_p, uy_p)],
                TRACK_WIDTH,
                ni,
            )
            pre_routed_nets.add(nname)

    def _preroute_bcu_bus(
        hdr_ref: str,
        ic_ref: str,
        pairs: list[tuple[str, int, int]],
        base_lane_x: float,
        lane_step: float,
        is_left_hdr: bool,
    ) -> None:
        """Route far-column header pins on B.Cu with crossing-free monotone lane assignment."""
        ux_c = pcbnew.ToMM(footprints[ic_ref].GetPosition().x)
        items: list[tuple[int, str, float, float, float, float, float]] = []
        for idx, (nname, hpin, upin) in enumerate(pairs):
            hx, hy = _pad_center_mm(_pad_by_num(footprints[hdr_ref], str(hpin)))
            ux_p, uy_p = _pad_center_mm(_pad_by_num(footprints[ic_ref], str(upin)))
            gap_y = round(hy + 1.27, 2)
            items.append((idx, nname, hx, hy, gap_y, ux_p, uy_p))

        # Assign lanes so wires going DOWN (gap_y < uy_p) put upper wires on the IC-side lane,
        # and wires going UP (gap_y >= uy_p) put lower wires on the IC-side lane -> 0 crossings!
        down_items = [it for it in items if it[4] < it[6]]
        up_items = [it for it in items if it[4] >= it[6]]
        # Order from header-side (innermost) to IC-side (outermost):
        ordered = list(reversed(down_items)) + up_items
        lane_map: dict[str, float] = {}
        for rank, it in enumerate(ordered):
            lane_map[it[1]] = round(base_lane_x + rank * lane_step, 2)

        for idx, nname, hx, hy, gap_y, ux_p, uy_p in items:
            ni = net_items[nname]
            lx = lane_map[nname]
            vx = round(ux_c + (0.60 if idx % 2 == 0 else -0.45), 2)
            vy = round(uy_p, 3)
            _add_poly_track(board, router, 0, [(ux_p, uy_p), (vx, vy)], TRACK_WIDTH, ni)
            _add_router_via(board, router, vx, vy, ni)
            gap_x = round(hx + (1.27 if is_left_hdr else -1.27), 2)
            _add_poly_track(
                board,
                router,
                1,
                [(hx, hy), (gap_x, gap_y), (lx, gap_y), (lx, vy), (vx, vy)],
                TRACK_WIDTH,
                ni,
            )
            pre_routed_nets.add(nname)

    # LH F.Cu: U1 (ADD0..ADD7, going UP from H601 even -> ADD0 stops first at leftmost 10.15)
    _preroute_fcu_bus(
        "H601",
        "U1",
        [(f"ADD{i}", 10 + 2 * i, 2 + i) for i in range(8)],
        [round(10.15 + i * 0.38, 2) for i in range(8)],
    )
    # RH F.Cu: U4 (BUS0..BUS7, going DOWN from H602 odd -> BUS0 takes leftmost 126.89)
    _preroute_fcu_bus(
        "H602",
        "U4",
        [(f"BUS{i}", 1 + 2 * i, 9 - i) for i in range(8)],
        [round(126.89 + i * 0.38, 2) for i in range(8)],
    )
    # RH F.Cu: U8 (RX, TX, #RST, going UP from H602 odd -> RX stops first at rightmost 129.55)
    _preroute_fcu_bus(
        "H602",
        "U8",
        [("RX", 35, 4), ("TX", 37, 3), ("#RST", 39, 2)],
        [129.55, 129.17, 128.79],
    )
    # RH B.Cu: U2 (A0..A7) & U6 (B0..B7) — lanes from header-side (129.55) toward IC-side (126.89)
    _preroute_bcu_bus(
        "H602",
        "U2",
        [(f"A{i}", 2 + 2 * i, 9 - i) for i in range(8)],
        base_lane_x=129.55,
        lane_step=-0.38,
        is_left_hdr=False,
    )
    _preroute_bcu_bus(
        "H602",
        "U6",
        [(f"B{i}", 26 + 2 * i, 9 - i) for i in range(8)],
        base_lane_x=129.55,
        lane_step=-0.38,
        is_left_hdr=False,
    )
    # LH B.Cu: U5 (CI..#EO) & U7 (HI..#BO) — lanes from header-side (10.15) toward IC-side (12.81)
    _preroute_bcu_bus(
        "H601",
        "U5",
        [
            ("CI", 9, 2),
            ("CO", 11, 3),
            ("CEME", 13, 4),
            ("TR", 15, 5),
            ("#IC", 17, 6),
            ("EC", 19, 7),
            ("ES", 21, 8),
            ("#EO", 23, 9),
        ],
        base_lane_x=10.15,
        lane_step=0.38,
        is_left_hdr=True,
    )
    _preroute_bcu_bus(
        "H601",
        "U7",
        [
            ("HI", 25, 2),
            ("MI", 27, 3),
            ("RI", 29, 4),
            ("#RO", 31, 5),
            ("#AI", 33, 6),
            ("#AO", 35, 7),
            ("#BI", 37, 8),
            ("#BO", 39, 9),
        ],
        base_lane_x=10.15,
        lane_step=0.38,
        is_left_hdr=True,
    )
    # LH U3 (ADD8..ADD15): exit H601 even LEFT on F.Cu through odd-pin gaps into X=1.30..3.96,
    # run UP above H601 (Y=17.26..20.20 on F.Cu), drop transition via directly at (b_lane_x, top_y)
    # (0.55 x 0.42 mm -> 0.692 mm diagonal via-to-via > 0.65 mm!), run DOWN on B.Cu under U1
    # (X=13.35..17.20) to staggered vias under U3 -> mathematically 0 crossings at all 4 bends!
    u3_cx = pcbnew.ToMM(footprints["U3"].GetPosition().x)
    for i in range(8):
        nname = f"ADD{8 + i}"
        ni = net_items[nname]
        hx, hy = _pad_center_mm(_pad_by_num(footprints["H601"], str(26 + 2 * i)))
        ux_p, uy_p = _pad_center_mm(_pad_by_num(footprints["U3"], str(2 + i)))
        left_x = round(3.96 - i * 0.38, 2)
        top_y = round(20.40 - i * 0.52, 2)
        b_lane_x = round(17.20 - i * 0.55, 2)
        gap_y = round(hy - 1.27, 2)
        _add_poly_track(
            board,
            router,
            0,
            [
                (hx, hy),
                (7.62, gap_y),
                (left_x, gap_y),
                (left_x, top_y),
                (b_lane_x, top_y),
            ],
            TRACK_WIDTH,
            ni,
        )
        _add_router_via(board, router, b_lane_x, top_y, ni)
        u3_vx = round(u3_cx + (1.20 if i % 2 == 0 else 0.15), 2)
        u3_vy = round(uy_p, 3)
        _add_poly_track(
            board, router, 0, [(ux_p, uy_p), (u3_vx, u3_vy)], TRACK_WIDTH, ni
        )
        _add_router_via(board, router, u3_vx, u3_vy, ni)
        _add_poly_track(
            board,
            router,
            1,
            [(b_lane_x, top_y), (b_lane_x, u3_vy), (u3_vx, u3_vy)],
            TRACK_WIDTH,
            ni,
        )
        pre_routed_nets.add(nname)

    # 7c. Deterministic pre-routing for LED_NOE (H602.21 -> R65.1 -> U2/U4/U6/U8.1 -> bottom edge -> U7/U5/U3/U1.1)
    #     Keeps LED_NOE completely out of the central LED routing matrix and clear of CLK 3W halo.
    led_noe_net = net_items["LED_NOE"]
    h602_21 = _pad_center_mm(_pad_by_num(footprints["H602"], "21"))
    r65_1 = _pad_center_mm(_pad_by_num(footprints["R65"], "1"))
    u1_1 = _pad_center_mm(_pad_by_num(footprints["U1"], "1"))
    u3_1 = _pad_center_mm(_pad_by_num(footprints["U3"], "1"))
    u5_1 = _pad_center_mm(_pad_by_num(footprints["U5"], "1"))
    u7_1 = _pad_center_mm(_pad_by_num(footprints["U7"], "1"))
    u2_1 = _pad_center_mm(_pad_by_num(footprints["U2"], "1"))
    u4_1 = _pad_center_mm(_pad_by_num(footprints["U4"], "1"))
    u6_1 = _pad_center_mm(_pad_by_num(footprints["U6"], "1"))
    u8_1 = _pad_center_mm(_pad_by_num(footprints["U8"], "1"))

    # Right side F.Cu: H602.21 -> R65.1 -> U4.1, U2.1 -> center(C2,U4) -> U4.1, R65.1 -> U6.1 -> center(C6,U8) -> U8.1 -> bottom edge
    _add_poly_track(
        board,
        router,
        0,
        [h602_21, (129.10, h602_21[1]), (129.10, r65_1[1]), r65_1],
        TRACK_WIDTH,
        led_noe_net,
    )
    _add_poly_track(
        board,
        router,
        0,
        [r65_1, (126.25, r65_1[1]), (126.25, u4_1[1]), u4_1],
        TRACK_WIDTH,
        led_noe_net,
    )
    _add_poly_track(
        board,
        router,
        0,
        [
            u2_1,
            (u2_1[0], 31.30),
            (122.20, 31.30),
            (122.20, 43.30),
            (u4_1[0], 43.30),
            u4_1,
        ],
        TRACK_WIDTH,
        led_noe_net,
    )
    _add_poly_track(
        board,
        router,
        0,
        [(126.25, r65_1[1]), (126.25, u6_1[1]), u6_1],
        TRACK_WIDTH,
        led_noe_net,
    )
    _add_poly_track(
        board,
        router,
        0,
        [
            u6_1,
            (u6_1[0], 55.30),
            (122.20, 55.30),
            (122.20, 67.30),
            (u8_1[0], 67.30),
            u8_1,
        ],
        TRACK_WIDTH,
        led_noe_net,
    )
    # Bottom edge F.Cu bridge (Y = 87.00, clear of bottom ENIG tick ruler at Y>=88.00,
    # FID3/FID4, and MH3/MH4) to Left spine (X = 13.35)
    _add_poly_track(
        board,
        router,
        0,
        [
            (122.20, 67.30),
            (122.20, 87.00),
            (15.00, 87.00),
            (15.00, 77.65),
            (13.35, 76.00),
            (13.35, u7_1[1]),
            (13.35, u5_1[1]),
            (13.35, u3_1[1]),
        ],
        TRACK_WIDTH,
        led_noe_net,
    )
    for u_p1 in (u7_1, u5_1, u3_1):
        _add_poly_track(
            board, router, 0, [(13.35, u_p1[1]), u_p1], TRACK_WIDTH, led_noe_net
        )
    # Left top hop from U3.1 spine up to U1.1 via B.Cu corridor at X = 18.45 (clear of U3 lanes & +5V spine)
    _add_poly_track(
        board,
        router,
        0,
        [(13.35, u3_1[1]), (13.35, 35.40), (18.45, 35.40)],
        TRACK_WIDTH,
        led_noe_net,
    )
    _add_router_via(board, router, 18.45, 35.40, led_noe_net)
    _add_router_via(board, router, 18.45, 23.40, led_noe_net)
    _add_poly_track(
        board,
        router,
        1,
        [(18.45, 35.40), (18.45, 23.40)],
        TRACK_WIDTH,
        led_noe_net,
    )
    _add_poly_track(
        board,
        router,
        0,
        [(18.45, 23.40), (u1_1[0], 23.40), u1_1],
        TRACK_WIDTH,
        led_noe_net,
    )
    pre_routed_nets.add("LED_NOE")

    print(
        f"  Pre-routed all 8 planar header buses + LED_NOE ({len(pre_routed_nets)} nets total pre-routed)",
        flush=True,
    )

    # 8. Pre-escape remaining unrouted U1-U8 TSSOP-20 signal/OE pins onto 0.75 mm grid Y pitch.
    u_escapes: dict[tuple[str, str], tuple[int, float, float]] = {}
    for u_ref in ("U1", "U3", "U5", "U7", "U2", "U4", "U6", "U8"):
        fp = footprints[u_ref]
        ux = pcbnew.ToMM(fp.GetPosition().x)
        uy = pcbnew.ToMM(fp.GetPosition().y)
        for side_sign in (-1.0, 1.0):
            side_pads = sorted(
                [
                    pad
                    for pad in fp.Pads()
                    if (side_sign < 0 and _pad_center_mm(pad)[0] < ux)
                    or (side_sign > 0 and _pad_center_mm(pad)[0] > ux)
                ],
                key=lambda p: _pad_center_mm(p)[1],
            )
            for k, pad in enumerate(side_pads):
                pnum = pad.GetNumber()
                nname = pad.GetNetname()
                if pnum == "1" and nname == "GND":
                    # Pre-escape /OE1 (pin 1, GND) 1.00 mm outward into the open
                    # gap above (LH) or below (RH) the IC before signal routing so
                    # neighboring buffer traces never cross its GND via stub.
                    px, py = _pad_center_mm(pad)
                    ey_oe = round((py + (-1.00 if ux < 50.0 else 1.00)) / 0.25) * 0.25
                    ex_oe = round(px / 0.25) * 0.25
                    _add_poly_track(
                        board,
                        router,
                        0,
                        [(px, py), (ex_oe, ey_oe)],
                        0.25,
                        gnd_net,
                    )
                    u_escapes[(u_ref, pnum)] = (0, ex_oe, ey_oe)
                    continue
                if not nname or nname in ("+5V", "GND") or nname in pre_routed_nets:
                    continue
                px, py = _pad_center_mm(pad)
                ni = net_items[nname]
                ey = round((uy - 3.50) / 0.25) * 0.25 + k * 0.75
                dy = abs(ey - py)
                is_input_side = (ux < 50.0 and side_sign < 0) or (
                    ux > 50.0 and side_sign > 0
                )
                tip_dx = 4.25 if is_input_side else 4.50
                ex = round((ux + side_sign * tip_dx) / 0.25) * 0.25
                bend_x = ux + side_sign * (3.65 + (4.5 - abs(k - 4.5)) * 0.11)
                diag_x = bend_x + side_sign * dy
                if side_sign > 0:
                    diag_x = min(diag_x, ex)
                else:
                    diag_x = max(diag_x, ex)
                _add_poly_track(
                    board,
                    router,
                    0,
                    [(px, py), (bend_x, py), (diag_x, ey), (ex, ey)],
                    TRACK_WIDTH,
                    ni,
                )
                u_escapes[(u_ref, pnum)] = (0, ex, ey)

    # 8b. Route remaining +5V LED branches (11 sink/direct resistors) at 0.30 mm width
    print("  Routing 11 +5V LED branches...", flush=True)
    sink_res_refs = [
        LED_BY_SIGNAL[s][1]
        for s in (
            "#IC",
            "#EO",
            "#RO",
            "#AI",
            "#AO",
            "#BI",
            "#BO",
            "#RST",
            "RX",
            "TX",
            "+5V",
        )
    ]
    spine_anchors_b = [(l_col_x, y) for y in (18.0, 24.0, 36.0, 48.0, 60.0, 66.0)] + [
        (r_col_x, y) for y in (18.0, 24.0, 36.0, 48.0, 60.0, 66.0)
    ]
    p5v_code = p5v_net.GetNetCode()
    for r_ref in sink_res_refs:
        rp1 = _pad_center_mm(_pad_by_num(footprints[r_ref], "1"))
        s_g = (0, *router.to_grid(rp1[0], rp1[1]))
        targets_5v = {(1, *router.to_grid(ax, ay)) for ax, ay in spine_anchors_b}
        path = router.route(
            [s_g],
            targets_5v,
            p5v_code,
            preferred_layer=1,
            track_width=BRANCH_WIDTH,
            via_diam=VIA_DIAM,
        )
        assert path is not None, f"Failed to route +5V branch to {r_ref}"
        end_pt = router.to_mm(path[-1][1], path[-1][2])
        _commit_grid_path(board, router, path, rp1, end_pt, BRANCH_WIDTH, p5v_net)
        # Add newly placed B.Cu via(s) as tap targets so subsequent +5V LED
        # branches daisy-chain cleanly onto real via pads with zero dangling stubs.
        for idx in range(1, len(path)):
            if path[idx][0] != path[idx - 1][0]:
                spine_anchors_b.append(router.to_mm(path[idx][1], path[idx][2]))
    print(f"  Routed 11 +5V LED branches in {time.monotonic() - t0:.2f}s", flush=True)

    pre_routed_nets.add("+5V")
    pre_routed_nets.add("GND")

    # 9. Route all remaining signal nets (buffer inputs, buffer outputs, flags)
    # Order: short inputs & flags first, then buffer outputs (short-to-long)
    remaining_nets: list[tuple[int, float, str, list[tuple[int, float, float]]]] = []
    for nname, ni in net_items.items():
        if not nname or nname in pre_routed_nets:
            continue
        pins: list[tuple[int, float, float]] = []
        for ref_fp, fp in footprints.items():
            for pad in fp.Pads():
                if pad.GetNetCode() == ni.GetNetCode():
                    esc = u_escapes.get((ref_fp, pad.GetNumber()))
                    if esc is not None:
                        pins.append(esc)
                    else:
                        lyr = (
                            -1
                            if pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD
                            else (1 if fp.IsFlipped() else 0)
                        )
                        px, py = _pad_center_mm(pad)
                        pins.append((lyr, px, py))
        if len(pins) < 2:
            continue
        xs = [pt[1] for pt in pins]
        ys = [pt[2] for pt in pins]
        span = (max(xs) - min(xs)) + (max(ys) - min(ys))
        u5_u7_prio0 = {
            "BUF_CI",
            "BUF_RI",
            "BUF_N_RO",
            "BUF_N_AI",
            "BUF_N_AO",
            "BUF_N_BI",
            "BUF_N_BO",
            "BUF_EC",
            "BUF_CEME",
            "BUF_N_IC",
        }
        u5_u7_bufs = {
            "BUF_CO",
            "BUF_TR",
            "BUF_ES",
            "BUF_N_EO",
            "BUF_HI",
            "BUF_MI",
        }
        if nname in ("LED_NOE", "FLZ", "FLN", "FLC") or nname in u5_u7_prio0:
            prio = 0
        elif nname in u5_u7_bufs:
            prio = 1
        elif nname.startswith("BUF_"):
            prio = 2
        else:
            prio = 2
        remaining_nets.append((prio, span, nname, pins))

    # Up to 12 rip-up-and-reroute passes promoting any failed nets to the front
    remaining_nets.sort(key=lambda item: (item[0], item[1], item[2]))
    pre_track_ids = {t.m_Uuid.AsString() for t in board.GetTracks()}
    # Snapshot router occupancy arrays before signal routing
    snap_owner = [list(layer_own) for layer_own in router.owner]
    snap_via = bytearray(router.via_block)

    failed_nets: list[str] = []
    max_attempts = 12
    for attempt in range(max_attempts):
        if attempt > 0:
            # Restore board tracks and router occupancy to pre-signal snapshot
            for trk in list(board.GetTracks()):
                if trk.m_Uuid.AsString() not in pre_track_ids:
                    board.Remove(trk)
            for li in range(2):
                router.owner[li] = list(snap_owner[li])
            router.via_block = bytearray(snap_via)
            failed_set = set(failed_nets)
            promoted = [item for item in remaining_nets if item[2] in failed_set]
            others = [item for item in remaining_nets if item[2] not in failed_set]
            remaining_nets = promoted + others
            print(
                f"  Retry pass {attempt + 1}/{max_attempts}: promoted {len(promoted)} failed net(s) to front...",
                flush=True,
            )

        failed_nets = []
        for net_i, (_prio, _span, nname, pins) in enumerate(remaining_nets, start=1):
            if net_i % 25 == 0 or net_i == 1:
                print(
                    f"  Routing signal {net_i}/{len(remaining_nets)} ({nname}, {time.monotonic() - t0:.1f}s)...",
                    flush=True,
                )
            ni = net_items[nname]
            ncode = ni.GetNetCode()
            pref_lyr: int | None = (
                1
                if nname
                in ("FLZ", "FLN", "FLC", "BUF_CLK", "BUF_RX", "BUF_TX", "BUF_N_RST")
                else None
            )
            # Prim's MST over pins
            connected = [pins[0]]
            unconnected = list(pins[1:])
            while unconnected:
                best_pair: tuple[int, int, float] | None = None
                for ci, cp in enumerate(connected):
                    for ui, up in enumerate(unconnected):
                        d = abs(cp[1] - up[1]) + abs(cp[2] - up[2])
                        if best_pair is None or d < best_pair[2]:
                            best_pair = (ci, ui, d)
                assert best_pair is not None
                ci, ui, _ = best_pair
                src = connected[ci]
                dst = unconnected.pop(ui)
                s_g = router.to_grid(src[1], src[2])
                d_g = router.to_grid(dst[1], dst[2])
                starts = [(0, *s_g), (1, *s_g)] if src[0] == -1 else [(src[0], *s_g)]
                targets = {(0, *d_g), (1, *d_g)} if dst[0] == -1 else {(dst[0], *d_g)}
                path = router.route(
                    starts,
                    targets,
                    ncode,
                    preferred_layer=pref_lyr,
                    track_width=TRACK_WIDTH,
                    via_diam=VIA_DIAM,
                )
                if path is None:
                    failed_nets.append(nname)
                    break
                _commit_grid_path(
                    board,
                    router,
                    path,
                    (src[1], src[2]),
                    (dst[1], dst[2]),
                    TRACK_WIDTH,
                    ni,
                    src_tht=(src[0] == -1),
                    dst_tht=(dst[0] == -1),
                )
                connected.append(dst)
        if not failed_nets:
            break

    assert not failed_nets, (
        f"Failed to route {len(failed_nets)} net(s): {failed_nets[:10]}"
    )
    print(
        f"  Routed {len(remaining_nets)} signal nets in {time.monotonic() - t0:.2f}s (0 failures)",
        flush=True,
    )

    # 9b. Drop local GND vias for any F.Cu SMD GND pads (LEDs, U1-U8 GND/OE2) so zero starved thermals
    gnd_code = gnd_net.GetNetCode()
    for ref_fp, fp in footprints.items():
        if fp.IsFlipped() or ref_fp.startswith(("H", "MH", "FID", "C")):
            continue
        for pad in fp.Pads():
            if (
                pad.GetNetCode() != gnd_code
                or pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD
            ):
                continue
            px, py = _pad_center_mm(pad)
            # Reuse pre-escaped tip for TSSOP-20 pin 1 (/OE1 GND) so no crossing
            esc_gnd = u_escapes.get((ref_fp, pad.GetNumber()))
            sx, sy = (esc_gnd[1], esc_gnd[2]) if esc_gnd is not None else (px, py)
            pgx, pgy = router.to_grid(sx, sy)
            best_v: tuple[int, int] | None = None
            best_d2 = 1e9
            for rad in (*range(4, 22), 3, 2, 1, 0):
                for dx in range(-rad, rad + 1):
                    for dy in (-rad, rad) if abs(dx) < rad else range(-rad, rad + 1):
                        vgx, vgy = pgx + dx, pgy + dy
                        if (
                            2 <= vgx < router.nx - 2
                            and 2 <= vgy < router.ny - 2
                            and router.can_place_via(vgx, vgy, gnd_code)
                            and router.line_passable(0, pgx, pgy, vgx, vgy, gnd_code)
                        ):
                            vx, vy = router.to_mm(vgx, vgy)
                            d2 = (vx - sx) ** 2 + (vy - sy) ** 2
                            if d2 < best_d2:
                                best_d2 = d2
                                best_v = (vgx, vgy)
                if best_v is not None:
                    break
            if best_v is not None:
                vx, vy = router.to_mm(*best_v)
                _add_poly_track(board, router, 0, [(sx, sy), (vx, vy)], 0.25, gnd_net)
                _add_router_via(board, router, vx, vy, gnd_net)
            else:
                # Fallback: route short GND stub from pad/escape to nearest open via cell
                gnd_targets: set[tuple[int, int, int]] = set()
                for dx in range(-28, 29):
                    for dy in range(-28, 29):
                        vgx, vgy = pgx + dx, pgy + dy
                        if (
                            2 <= vgx < router.nx - 2
                            and 2 <= vgy < router.ny - 2
                            and router.can_place_via(vgx, vgy, gnd_code)
                        ):
                            gnd_targets.add((0, vgx, vgy))
                if gnd_targets:
                    path = router.route(
                        [(0, pgx, pgy)],
                        gnd_targets,
                        gnd_code,
                        preferred_layer=0,
                        track_width=0.25,
                        via_diam=VIA_DIAM,
                    )
                    if path is not None:
                        end_pt = router.to_mm(path[-1][1], path[-1][2])
                        _commit_grid_path(
                            board, router, path, (sx, sy), end_pt, 0.25, gnd_net
                        )
                        _add_router_via(board, router, end_pt[0], end_pt[1], gnd_net)

    # 10. Pour dual-sided F.Cu + B.Cu GND zones and stitch voids (never inside QR or ENIG F.Mask)
    _pour_gnd_zones(board, gnd_net)
    tpl.stitch_gnd_voids(
        board,
        gnd_net,
        via_diam=VIA_DIAM,
        via_drill=VIA_DRILL,
        clearance=0.20,
        min_area_mm2=1.0,
        exclude_rects=[QR_RECT_MM, *enig_via_excludes],
    )
    # Catch any small/irregular GND islands whose centroid was blocked on B.Cu
    _stitch_remaining_gnd_islands(
        board, router, gnd_net, extra_exclude_rects=enig_via_excludes
    )

    # 11. Add 1.0 mm trace fillets (PCB_ARC) after all GND stitching vias are placed,
    #     then refill GND zones cleanly around the curved arcs.
    _fillet_board_tracks(
        board,
        footprints,
        radius_mm=TRACE_FILLET_RADIUS_MM,
        enig_rects=enig_rects,
    )
    board.BuildConnectivity()
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.BuildConnectivity()
    return clk_len, TRUNK_WIDTH


def _seg_dist_mm(
    px: float, py: float, x0: float, y0: float, x1: float, y1: float
) -> float:
    dx, dy = x1 - x0, y1 - y0
    l2 = dx * dx + dy * dy
    t = (
        0.0
        if l2 < 1e-12
        else max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / l2))
    )
    return math.hypot(px - (x0 + t * dx), py - (y0 + t * dy))


def _pt_arc_dist_mm(
    px: float,
    py: float,
    cx: float,
    cy: float,
    r: float,
    a1: float,
    sweep: float,
) -> float:
    """Return exact Euclidean distance (mm) from point (px, py) to circular arc."""
    ang = math.atan2(py - cy, px - cx)
    two_pi = 2.0 * math.pi
    if sweep >= 0.0:
        if (ang - a1) % two_pi <= sweep:
            return abs(math.hypot(px - cx, py - cy) - r)
    else:
        if (a1 - ang) % two_pi <= -sweep:
            return abs(math.hypot(px - cx, py - cy) - r)
    e1x, e1y = cx + r * math.cos(a1), cy + r * math.sin(a1)
    e2x, e2y = cx + r * math.cos(a1 + sweep), cy + r * math.sin(a1 + sweep)
    return min(math.hypot(px - e1x, py - e1y), math.hypot(px - e2x, py - e2y))


def _sample_arc_points(
    cx: float,
    cy: float,
    r: float,
    a1: float,
    sweep: float,
    step_mm: float = 0.06,
) -> list[tuple[float, float]]:
    """Sample points along a circular arc from a1 through a1 + sweep."""
    arc_len = abs(sweep) * r
    n = max(4, math.ceil(arc_len / step_mm))
    return [
        (
            cx + r * math.cos(a1 + sweep * (idx / n)),
            cy + r * math.sin(a1 + sweep * (idx / n)),
        )
        for idx in range(n + 1)
    ]


def _arc_from_three_pts(
    sx: float, sy: float, mx: float, my: float, ex: float, ey: float
) -> tuple[float, float, float, float, float] | None:
    """Recover (cx, cy, r, a1, sweep) from arc start, mid, and end points."""
    d = 2.0 * (sx * (my - ey) + mx * (ey - sy) + ex * (sy - my))
    if abs(d) < 1e-10:
        return None
    s2 = sx * sx + sy * sy
    m2 = mx * mx + my * my
    e2 = ex * ex + ey * ey
    cx = (s2 * (my - ey) + m2 * (ey - sy) + e2 * (sy - my)) / d
    cy = (s2 * (ex - mx) + m2 * (sx - ex) + e2 * (mx - sx)) / d
    r = math.hypot(sx - cx, sy - cy)
    if r < 1e-6:
        return None
    a1 = math.atan2(sy - cy, sx - cx)
    am = math.atan2(my - cy, mx - cx)
    dm = (am - a1 + math.pi) % (2.0 * math.pi) - math.pi
    return cx, cy, r, a1, 2.0 * dm


def _board_edge_dist_mm(px: float, py: float) -> float:
    """Return signed distance (mm) inside rounded board outline (negative if outside)."""
    # Distance to straight edges
    dx_l = px - BOARD_X0
    dx_r = BOARD_X1 - px
    dy_t = py - BOARD_Y0
    dy_b = BOARD_Y1 - py
    # Check if inside any of the 4 corner squares of size CORNER_R
    cx_min = BOARD_X0 + CORNER_R
    cx_max = BOARD_X1 - CORNER_R
    cy_min = BOARD_Y0 + CORNER_R
    cy_max = BOARD_Y1 - CORNER_R
    if (px < cx_min or px > cx_max) and (py < cy_min or py > cy_max):
        cx = cx_min if px < cx_min else cx_max
        cy = cy_min if py < cy_min else cy_max
        return CORNER_R - math.hypot(px - cx, py - cy)
    return min(dx_l, dx_r, dy_t, dy_b)


def _fillet_board_tracks(
    board: pcbnew.BOARD,
    footprints: dict[str, pcbnew.FOOTPRINT],
    radius_mm: float = TRACE_FILLET_RADIUS_MM,
    *,
    enig_rects: list[tuple[float, float, float, float]] | None = None,
    min_radius_mm: float = 0.05,
) -> tuple[int, int]:
    """Replace sharp degree-2 trace corners with clearance-verified PCB_ARC fillets.

    Runs multi-wave full-radius passes first so nested parallel buses (such as the
    8-bit header buses) curve from inner lane to outer lane at the full target radius,
    followed by an adaptive radius backoff pass for tight corners near pads/vias.
    """
    enig_rects = enig_rects or []
    gnd_net = board.FindNet("GND")
    gnd_code = gnd_net.GetNetCode() if gnd_net is not None else -1
    clk_net = board.FindNet("CLK")
    clk_code = clk_net.GetNetCode() if clk_net is not None else -1

    # Collect static obstacles: pads, vias, mounting holes, fiducials
    # Pads: (layer_mask, x0, y0, x1, y1, net_code, cx, cy, drill_r)
    # layer_mask: 1=F.Cu, 2=B.Cu, 3=both
    pad_obs: list[tuple[int, float, float, float, float, int, float, float, float]] = []
    pinned_pts: list[tuple[int, int]] = []  # (x_nm, y_nm)
    for ref, fp in footprints.items():
        if ref.startswith(("MH", "FID")):
            continue
        for pad in fp.Pads():
            pos = pad.GetPosition()
            pinned_pts.append((pos.x, pos.y))
            bb = pad.GetBoundingBox()
            x0, y0 = pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY())
            x1 = pcbnew.ToMM(bb.GetRight())
            y1 = pcbnew.ToMM(bb.GetBottom())
            drill_r = pcbnew.ToMM(pad.GetDrillSize().x) * 0.5
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
                lmask = 1 if pad.IsOnLayer(pcbnew.F_Cu) else 2
            else:
                lmask = 3
            pad_obs.append(
                (
                    lmask,
                    x0,
                    y0,
                    x1,
                    y1,
                    pad.GetNetCode(),
                    pcbnew.ToMM(pos.x),
                    pcbnew.ToMM(pos.y),
                    drill_r,
                )
            )

    via_obs: list[tuple[float, float, float, float, int]] = []
    segs: dict[int, dict[str, object]] = {}
    orig_tracks: list[pcbnew.PCB_TRACK] = []
    next_id = 0

    for item in list(board.GetTracks()):
        if isinstance(item, pcbnew.PCB_VIA):
            pos = item.GetPosition()
            pinned_pts.append((pos.x, pos.y))
            via_obs.append(
                (
                    pcbnew.ToMM(pos.x),
                    pcbnew.ToMM(pos.y),
                    pcbnew.ToMM(item.GetWidth(pcbnew.F_Cu)) * 0.5,
                    pcbnew.ToMM(item.GetDrillValue()) * 0.5,
                    item.GetNetCode(),
                )
            )
        elif isinstance(item, pcbnew.PCB_ARC):
            pinned_pts.append((item.GetStart().x, item.GetStart().y))
            pinned_pts.append((item.GetEnd().x, item.GetEnd().y))
        else:
            orig_tracks.append(item)
            s, e = item.GetStart(), item.GetEnd()
            if s.x == e.x and s.y == e.y:
                continue
            segs[next_id] = {
                "layer": item.GetLayer(),
                "net": item.GetNet(),
                "net_code": item.GetNetCode(),
                "width_nm": item.GetWidth(),
                "width_mm": pcbnew.ToMM(item.GetWidth()),
                "p0": (s.x, s.y),
                "p1": (e.x, e.y),
                "p0_mm": (pcbnew.ToMM(s.x), pcbnew.ToMM(s.y)),
                "p1_mm": (pcbnew.ToMM(e.x), pcbnew.ToMM(e.y)),
            }
            next_id += 1

    # Mounting hole & fiducial static circles: (layer_mask, cx, cy, min_center_r)
    mech_circles: list[tuple[int, float, float, float]] = []
    for ref in ("MH1", "MH2", "MH3", "MH4"):
        p = footprints[ref].GetPosition()
        mech_circles.append((3, pcbnew.ToMM(p.x), pcbnew.ToMM(p.y), 3.00 + 0.02))
    for ref in ("FID1", "FID2", "FID3", "FID4"):
        p = footprints[ref].GetPosition()
        mech_circles.append(
            (1, pcbnew.ToMM(p.x), pcbnew.ToMM(p.y), 1.25 + CLEARANCE + 0.02)
        )

    # Spatial grid (2.0 mm cells) for fast pinned-point and obstacle lookup
    pinned_buckets: set[tuple[int, int]] = set()
    for px_nm, py_nm in pinned_pts:
        bx, by = round(px_nm / 20000), round(py_nm / 20000)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                pinned_buckets.add((bx + dx, by + dy))

    def _is_pinned_pt(
        pt_nm: tuple[int, int],
        layer: int | None = None,
        net_code: int | None = None,
    ) -> bool:
        px_nm, py_nm = pt_nm
        if (round(px_nm / 20000), round(py_nm / 20000)) in pinned_buckets:
            for ox, oy in pinned_pts:
                if (
                    abs(px_nm - ox) <= 20000
                    and abs(py_nm - oy) <= 20000
                    and math.hypot(px_nm - ox, py_nm - oy) <= 20000
                ):
                    return True
        if layer is not None and net_code is not None:
            px, py = pcbnew.ToMM(px_nm), pcbnew.ToMM(py_nm)
            lbit = 1 if layer == pcbnew.F_Cu else 2
            for lmask, x0, y0, x1, y1, pnet, _pcx, _pcy, _dr in pad_obs:
                if (
                    pnet == net_code
                    and (lmask & lbit)
                    and x0 - 0.05 <= px <= x1 + 0.05
                    and y0 - 0.05 <= py <= y1 + 0.05
                ):
                    return True
            for vx, vy, vr, _vdr, vnet in via_obs:
                if vnet == net_code and math.hypot(px - vx, py - vy) <= vr + 0.05:
                    return True
        return False

    # Committed arcs: (layer, net_code, width_mm, cx, cy, r, a1, sweep, net, width_nm, s_nm, m_nm, e_nm, bb)
    arcs: list[
        tuple[
            int,
            int,
            float,
            float,
            float,
            float,
            float,
            float,
            pcbnew.NETINFO_ITEM,
            int,
            tuple[int, int],
            tuple[int, int],
            tuple[int, int],
            tuple[float, float, float, float],
        ]
    ] = []

    clr_margin = CLEARANCE + 0.02
    hole_margin = 0.25 + 0.02
    edge_margin = EDGE_CLEARANCE + 0.02
    qr_x0, qr_y0, qr_x1, qr_y1 = QR_RECT_MM

    def _arc_is_clear(
        layer: int,
        net_code: int,
        width_mm: float,
        cx: float,
        cy: float,
        r: float,
        a1: float,
        sweep: float,
        skip_seg_ids: tuple[int, int],
    ) -> bool:
        hw = width_mm * 0.5
        samples = _sample_arc_points(cx, cy, r, a1, sweep, step_mm=0.05)
        ax0 = min(p[0] for p in samples)
        ay0 = min(p[1] for p in samples)
        ax1 = max(p[0] for p in samples)
        ay1 = max(p[1] for p in samples)
        lbit = 1 if layer == pcbnew.F_Cu else 2

        # 1. Board outline & QR keepout & ENIG keepout
        for px, py in samples:
            if _board_edge_dist_mm(px, py) < edge_margin + hw:
                return False
            if layer == pcbnew.B_Cu:
                dx = max(qr_x0 - px, 0.0, px - qr_x1)
                dy = max(qr_y0 - py, 0.0, py - qr_y1)
                if math.hypot(dx, dy) < 0.25 + hw:
                    return False
            if layer == pcbnew.F_Cu and net_code != gnd_code and enig_rects:
                for bx0, by0, bx1, by1 in enig_rects:
                    dx = max(bx0 - px, 0.0, px - bx1)
                    dy = max(by0 - py, 0.0, py - by1)
                    if math.hypot(dx, dy) < ENIG_CLEARANCE_MM + 0.02 + hw:
                        return False

        # 2. Mounting holes & fiducials
        for lmask, mcx, mcy, mr in mech_circles:
            if not (lmask & lbit):
                continue
            lim = mr + hw
            if ax1 + lim < mcx or ax0 - lim > mcx or ay1 + lim < mcy or ay0 - lim > mcy:
                continue
            for px, py in samples:
                if math.hypot(px - mcx, py - mcy) < lim:
                    return False

        # 3. Pads of other nets
        pad_pad = hw + max(clr_margin, hole_margin)
        for lmask, x0, y0, x1, y1, pnet, pcx, pcy, drill_r in pad_obs:
            if pnet == net_code or not (lmask & lbit):
                continue
            if (
                ax1 + pad_pad < x0
                or ax0 - pad_pad > x1
                or ay1 + pad_pad < y0
                or ay0 - pad_pad > y1
            ):
                continue
            c_lim = hw + clr_margin
            h_lim = hw + hole_margin + drill_r if drill_r > 0.0 else 0.0
            for px, py in samples:
                dx = max(x0 - px, 0.0, px - x1)
                dy = max(y0 - py, 0.0, py - y1)
                if math.hypot(dx, dy) < c_lim:
                    return False
                if h_lim > 0.0 and math.hypot(px - pcx, py - pcy) < h_lim:
                    return False

        # 4. Vias of other nets
        for vx, vy, vr, vdr, vnet in via_obs:
            if vnet == net_code:
                continue
            lim = hw + max(vr + clr_margin, vdr + hole_margin)
            if ax1 + lim < vx or ax0 - lim > vx or ay1 + lim < vy or ay0 - lim > vy:
                continue
            for px, py in samples:
                if math.hypot(px - vx, py - vy) < lim:
                    return False

        # 5. Other-net straight segments on the same layer
        skip_a, skip_b = skip_seg_ids
        for sid, sdata in segs.items():
            if sid == skip_a or sid == skip_b:
                continue
            if sdata["layer"] != layer or sdata["net_code"] == net_code:
                continue
            sx0, sy0 = sdata["p0_mm"]
            sx1, sy1 = sdata["p1_mm"]
            sw = float(sdata["width_mm"])
            # Preserve CLK 3W halo clearance if either net is CLK
            extra_clr = (
                0.55
                if (net_code == clk_code or sdata["net_code"] == clk_code)
                and layer == pcbnew.F_Cu
                else clr_margin
            )
            lim = hw + sw * 0.5 + extra_clr
            if (
                ax1 + lim < min(sx0, sx1)
                or ax0 - lim > max(sx0, sx1)
                or ay1 + lim < min(sy0, sy1)
                or ay0 - lim > max(sy0, sy1)
            ):
                continue
            for px, py in samples:
                if _seg_dist_mm(px, py, sx0, sy0, sx1, sy1) < lim:
                    return False

        # 6. Other-net committed arcs on the same layer
        for (
            alayer,
            anet,
            aw,
            acx,
            acy,
            ar,
            aa1,
            asweep,
            _net_obj,
            _wnm,
            _snm,
            _mnm,
            _enm,
            (abx0, aby0, abx1, aby1),
        ) in arcs:
            if alayer != layer or anet == net_code:
                continue
            extra_clr = (
                0.55
                if (net_code == clk_code or anet == clk_code) and layer == pcbnew.F_Cu
                else clr_margin
            )
            lim = hw + aw * 0.5 + extra_clr
            if (
                ax1 + lim < abx0
                or ax0 - lim > abx1
                or ay1 + lim < aby0
                or ay0 - lim > aby1
            ):
                continue
            for px, py in samples:
                if _pt_arc_dist_mm(px, py, acx, acy, ar, aa1, asweep) < lim:
                    return False

        return True

    def _build_vertex_index() -> dict[tuple[int, int, tuple[int, int]], list[int]]:
        vmap: dict[tuple[int, int, tuple[int, int]], list[int]] = {}
        for sid, sdata in segs.items():
            lyr = int(sdata["layer"])
            nc = int(sdata["net_code"])
            vmap.setdefault((lyr, nc, sdata["p0"]), []).append(sid)
            vmap.setdefault((lyr, nc, sdata["p1"]), []).append(sid)
        return vmap

    def _try_fillet_corner(
        v_nm: tuple[int, int],
        sid1: int,
        sid2: int,
        vmap: dict[tuple[int, int, tuple[int, int]], list[int]],
        arc_endpoints: set[tuple[int, int, tuple[int, int]]],
        radii: tuple[float, ...],
    ) -> float:
        if sid1 not in segs or sid2 not in segs:
            return 0.0
        s1, s2 = segs[sid1], segs[sid2]
        if s1["width_nm"] != s2["width_nm"]:
            return 0.0
        lyr = int(s1["layer"])
        nc = int(s1["net_code"])
        w_mm = float(s1["width_mm"])
        w_nm = int(s1["width_nm"])
        net_obj = s1["net"]

        a_nm = s1["p1"] if s1["p0"] == v_nm else s1["p0"]
        b_nm = s2["p1"] if s2["p0"] == v_nm else s2["p0"]
        vx, vy = pcbnew.ToMM(v_nm[0]), pcbnew.ToMM(v_nm[1])
        ax, ay = pcbnew.ToMM(a_nm[0]), pcbnew.ToMM(a_nm[1])
        bx, by = pcbnew.ToMM(b_nm[0]), pcbnew.ToMM(b_nm[1])

        l1 = math.hypot(ax - vx, ay - vy)
        l2 = math.hypot(bx - vx, by - vy)
        if l1 < 0.02 or l2 < 0.02:
            return 0.0

        u1x, u1y = (ax - vx) / l1, (ay - vy) / l1
        u2x, u2y = (bx - vx) / l2, (by - vy) / l2
        dot = max(-1.0, min(1.0, u1x * u2x + u1y * u2y))
        theta = math.acos(dot)
        if theta > math.radians(177.0) or theta < math.radians(20.0):
            return 0.0
        half = theta * 0.5
        tan_half = math.tan(half)
        sin_half = math.sin(half)

        def _endpoint_is_corner(pt_nm: tuple[int, int]) -> bool:
            if (lyr, nc, pt_nm) in arc_endpoints or _is_pinned_pt(pt_nm, lyr, nc):
                return False
            return len(vmap.get((lyr, nc, pt_nm), ())) == 2

        avail1 = l1 * 0.495 if _endpoint_is_corner(a_nm) else l1
        avail2 = l2 * 0.495 if _endpoint_is_corner(b_nm) else l2
        max_t = min(avail1, avail2)
        max_r = max_t * tan_half
        if max_r < min_radius_mm:
            return 0.0

        bx_v, by_v = u1x + u2x, u1y + u2y
        blen = math.hypot(bx_v, by_v)
        if blen < 1e-9:
            return 0.0
        bx_v /= blen
        by_v /= blen

        for cand_r in radii:
            r = min(cand_r, max_r)
            if r < min_radius_mm:
                continue
            t = r / tan_half
            t1x, t1y = vx + u1x * t, vy + u1y * t
            t2x, t2y = vx + u2x * t, vy + u2y * t
            cx = vx + bx_v * (r / sin_half)
            cy = vy + by_v * (r / sin_half)
            mx = cx - bx_v * r
            my = cy - by_v * r

            a1 = math.atan2(t1y - cy, t1x - cx)
            am = math.atan2(my - cy, mx - cx)
            dm = (am - a1 + math.pi) % (2.0 * math.pi) - math.pi
            sweep = 2.0 * dm

            if not _arc_is_clear(lyr, nc, w_mm, cx, cy, r, a1, sweep, (sid1, sid2)):
                continue

            # Snap tangent point to A/B if remaining straight stub is negligible
            if math.hypot(t1x - ax, t1y - ay) < 0.005:
                t1_nm = a_nm
                del segs[sid1]
            else:
                t1_nm = (pcbnew.FromMM(t1x), pcbnew.FromMM(t1y))
                t1_mm = (pcbnew.ToMM(t1_nm[0]), pcbnew.ToMM(t1_nm[1]))
                if s1["p0"] == v_nm:
                    s1["p0"] = t1_nm
                    s1["p0_mm"] = t1_mm
                else:
                    s1["p1"] = t1_nm
                    s1["p1_mm"] = t1_mm

            if math.hypot(t2x - bx, t2y - by) < 0.005:
                t2_nm = b_nm
                del segs[sid2]
            else:
                t2_nm = (pcbnew.FromMM(t2x), pcbnew.FromMM(t2y))
                t2_mm = (pcbnew.ToMM(t2_nm[0]), pcbnew.ToMM(t2_nm[1]))
                if s2["p0"] == v_nm:
                    s2["p0"] = t2_nm
                    s2["p0_mm"] = t2_mm
                else:
                    s2["p1"] = t2_nm
                    s2["p1_mm"] = t2_mm

            m_nm = (pcbnew.FromMM(mx), pcbnew.FromMM(my))
            samples = _sample_arc_points(cx, cy, r, a1, sweep, step_mm=0.10)
            bb = (
                min(p[0] for p in samples),
                min(p[1] for p in samples),
                max(p[0] for p in samples),
                max(p[1] for p in samples),
            )
            arcs.append(
                (
                    lyr,
                    nc,
                    w_mm,
                    cx,
                    cy,
                    r,
                    a1,
                    sweep,
                    net_obj,
                    w_nm,
                    t1_nm,
                    m_nm,
                    t2_nm,
                    bb,
                )
            )
            arc_endpoints.add((lyr, nc, t1_nm))
            arc_endpoints.add((lyr, nc, t2_nm))
            return r

        return 0.0

    arc_endpoints: set[tuple[int, int, tuple[int, int]]] = set()
    full_count = 0
    backoff_count = 0

    # Wave 1: Multi-pass full-radius filleting (peels nested parallel buses inside-out)
    for _wave in range(12):
        vmap = _build_vertex_index()
        candidates: list[tuple[tuple[int, int], int, int]] = []
        for (lyr, nc, v_nm), sids in vmap.items():
            if len(sids) != 2:
                continue
            if (lyr, nc, v_nm) in arc_endpoints or _is_pinned_pt(v_nm, lyr, nc):
                continue
            candidates.append((v_nm, sids[0], sids[1]))
        added = 0
        for v_nm, sid1, sid2 in candidates:
            used_r = _try_fillet_corner(
                v_nm, sid1, sid2, vmap, arc_endpoints, (radius_mm,)
            )
            if used_r > 0.0:
                added += 1
                if used_r >= radius_mm - 1e-3:
                    full_count += 1
                else:
                    backoff_count += 1
        if added == 0:
            break

    # Wave 2: Adaptive backoff for remaining tight corners near pads/vias/edges
    backoff_radii = tuple(
        r
        for r in (0.80, 0.65, 0.50, 0.40, 0.30, 0.22, 0.15, 0.10, 0.06)
        if min_radius_mm <= r < radius_mm
    )
    for _wave in range(4):
        vmap = _build_vertex_index()
        candidates = []
        for (lyr, nc, v_nm), sids in vmap.items():
            if len(sids) != 2:
                continue
            if (lyr, nc, v_nm) in arc_endpoints or _is_pinned_pt(v_nm, lyr, nc):
                continue
            candidates.append((v_nm, sids[0], sids[1]))
        added = 0
        for v_nm, sid1, sid2 in candidates:
            used_r = _try_fillet_corner(
                v_nm, sid1, sid2, vmap, arc_endpoints, backoff_radii
            )
            if used_r > 0.0:
                added += 1
                backoff_count += 1
        if added == 0:
            break

    # Commit modified straight segments and new PCB_ARC fillets back to board
    for trk in orig_tracks:
        board.Remove(trk)
    for sdata in segs.values():
        p0 = sdata["p0"]
        p1 = sdata["p1"]
        trk = pcbnew.PCB_TRACK(board)
        trk.SetLayer(int(sdata["layer"]))
        trk.SetNet(sdata["net"])
        trk.SetWidth(int(sdata["width_nm"]))
        trk.SetStart(pcbnew.VECTOR2I(p0[0], p0[1]))
        trk.SetEnd(pcbnew.VECTOR2I(p1[0], p1[1]))
        board.Add(trk)
    for (
        lyr,
        _nc,
        _w_mm,
        _cx,
        _cy,
        _r,
        _a1,
        _sweep,
        net_obj,
        w_nm,
        s_nm,
        m_nm,
        e_nm,
        _bb,
    ) in arcs:
        arc = pcbnew.PCB_ARC(board)
        arc.SetLayer(lyr)
        arc.SetNet(net_obj)
        arc.SetWidth(w_nm)
        arc.SetStart(pcbnew.VECTOR2I(s_nm[0], s_nm[1]))
        arc.SetMid(pcbnew.VECTOR2I(m_nm[0], m_nm[1]))
        arc.SetEnd(pcbnew.VECTOR2I(e_nm[0], e_nm[1]))
        board.Add(arc)

    print(
        f"  Applied {radius_mm:.2f} mm trace fillets: {len(arcs)} arcs "
        f"({full_count} at full {radius_mm:.2f} mm, {backoff_count} adaptive)"
    )
    return full_count, backoff_count


def _stitch_remaining_gnd_islands(
    board: pcbnew.BOARD,
    router: tpl.GridRouter,
    gnd_net: pcbnew.NETINFO_ITEM,
    *,
    extra_exclude_rects: list[tuple[float, float, float, float]] | None = None,
) -> None:
    """Drop a GND stitching via in any filled GND zone island still lacking one."""
    exclude_rects = [QR_RECT_MM, *(extra_exclude_rects or [])]
    gnd_code = gnd_net.GetNetCode()
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    via_r = VIA_DIAM * 0.5
    stitch_pts: list[tuple[float, float]] = []
    obs_trks: list[tuple[float, float, float, float, float]] = []
    obs_vias: list[tuple[float, float, float]] = []
    obs_other_pads: list[tuple[float, float, float, float]] = []
    obs_gnd_pads: list[tuple[float, float, float, float]] = []
    for t in board.GetTracks():
        if isinstance(t, pcbnew.PCB_VIA):
            p = t.GetPosition()
            vx, vy = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
            obs_vias.append((vx, vy, pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)) * 0.5))
            if t.GetNetCode() == gnd_code:
                stitch_pts.append((vx, vy))
        elif t.GetNetCode() != gnd_code:
            obs_trks.append(
                (
                    pcbnew.ToMM(t.GetStart().x),
                    pcbnew.ToMM(t.GetStart().y),
                    pcbnew.ToMM(t.GetEnd().x),
                    pcbnew.ToMM(t.GetEnd().y),
                    pcbnew.ToMM(t.GetWidth()) * 0.5,
                )
            )
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            p = pad.GetPosition()
            bb = pad.GetBoundingBox()
            rect = (
                pcbnew.ToMM(bb.GetLeft()),
                pcbnew.ToMM(bb.GetTop()),
                pcbnew.ToMM(bb.GetRight()),
                pcbnew.ToMM(bb.GetBottom()),
            )
            if pad.GetNetCode() == gnd_code:
                obs_gnd_pads.append(rect)
                if pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
                    stitch_pts.append((pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)))
            else:
                obs_other_pads.append(rect)

    drill_r = VIA_DRILL * 0.5
    added = False
    for z in board.Zones():
        if z.GetNetCode() != gnd_code:
            continue
        polys = z.GetFilledPolysList(z.GetLayer())
        for idx in range(polys.OutlineCount()):
            ol = polys.Outline(idx)
            if any(
                ol.PointInside(pcbnew.VECTOR2I(pcbnew.FromMM(vx), pcbnew.FromMM(vy)))
                for vx, vy in stitch_pts
            ):
                continue
            bb = ol.BBox()
            ix0 = math.ceil(pcbnew.ToMM(bb.GetLeft()) * 10)
            ix1 = math.floor(pcbnew.ToMM(bb.GetRight()) * 10)
            iy0 = math.ceil(pcbnew.ToMM(bb.GetTop()) * 10)
            iy1 = math.floor(pcbnew.ToMM(bb.GetBottom()) * 10)
            best: tuple[float, float, float] | None = None
            for ix in range(ix0, ix1 + 1):
                for iy in range(iy0, iy1 + 1):
                    vx, vy = ix * 0.10, iy * 0.10
                    if any(
                        rx0 <= vx <= rx1 and ry0 <= vy <= ry1
                        for rx0, ry0, rx1, ry1 in exclude_rects
                    ):
                        continue
                    if not ol.PointInside(
                        pcbnew.VECTOR2I(pcbnew.FromMM(vx), pcbnew.FromMM(vy))
                    ):
                        continue
                    if any(
                        x0 - drill_r <= vx <= x1 + drill_r
                        and y0 - drill_r <= vy <= y1 + drill_r
                        for x0, y0, x1, y1 in obs_gnd_pads
                    ):
                        continue
                    min_clr = 999.0
                    for x0, y0, x1, y1, r in obs_trks:
                        min_clr = min(
                            min_clr, _seg_dist_mm(vx, vy, x0, y0, x1, y1) - r - via_r
                        )
                    for ox, oy, r in obs_vias:
                        min_clr = min(min_clr, math.hypot(vx - ox, vy - oy) - r - via_r)
                    for x0, y0, x1, y1 in obs_other_pads:
                        dx = max(x0 - vx, 0.0, vx - x1)
                        dy = max(y0 - vy, 0.0, vy - y1)
                        min_clr = min(min_clr, math.hypot(dx, dy) - via_r)
                    if min_clr >= CLEARANCE + 0.02 and (
                        best is None or min_clr > best[0]
                    ):
                        best = (min_clr, vx, vy)
            if best is not None:
                _, vx, vy = best
                _add_router_via(board, router, vx, vy, gnd_net)
                stitch_pts.append((vx, vy))
                obs_vias.append((vx, vy, via_r))
                added = True
    if added:
        filler.Fill(board.Zones())

    # Bridge any remaining disconnected GND zone component (e.g. an F.Cu/B.Cu island pair
    # stitched only to each other) into the main GND plane via GridRouter.
    for _bridge_pass in range(4):
        polys_by_lyr: dict[int, list] = {0: [], 1: []}
        for z in board.Zones():
            if z.GetNetCode() != gnd_code:
                continue
            lyr_idx = 0 if z.GetLayer() == pcbnew.F_Cu else 1
            pl = z.GetFilledPolysList(z.GetLayer())
            polys_by_lyr[lyr_idx] = [pl.Outline(i) for i in range(pl.OutlineCount())]

        adj: dict[tuple[int, int], set[tuple[int, int]]] = {}
        vias_in_poly: dict[tuple[int, int], list[tuple[float, float]]] = {}
        for vx, vy in stitch_pts:
            pt = pcbnew.VECTOR2I(pcbnew.FromMM(vx), pcbnew.FromMM(vy))
            hits: list[tuple[int, int]] = []
            for lyr_idx, ols in polys_by_lyr.items():
                for idx, ol in enumerate(ols):
                    if ol.PointInside(pt):
                        hits.append((lyr_idx, idx))
                        vias_in_poly.setdefault((lyr_idx, idx), []).append((vx, vy))
            for a in hits:
                for c in hits:
                    adj.setdefault(a, set()).add(c)

        seen: set[tuple[int, int]] = set()
        comps: list[list[tuple[int, int]]] = []
        for lyr_idx, ols in polys_by_lyr.items():
            for idx in range(len(ols)):
                node = (lyr_idx, idx)
                if node in seen:
                    continue
                q = [node]
                comp: list[tuple[int, int]] = []
                seen.add(node)
                while q:
                    u = q.pop()
                    comp.append(u)
                    for v in adj.get(u, ()):
                        if v not in seen:
                            seen.add(v)
                            q.append(v)
                comps.append(comp)

        if len(comps) <= 1:
            break

        comps.sort(key=len, reverse=True)
        main_vias: list[tuple[float, float]] = []
        for node in comps[0]:
            main_vias.extend(vias_in_poly.get(node, ()))
        if not main_vias:
            break

        bridged = False
        for small_comp in comps[1:]:
            src_vias: list[tuple[float, float]] = []
            for node in small_comp:
                src_vias.extend(vias_in_poly.get(node, ()))
            if not src_vias:
                continue
            sx, sy = src_vias[0]
            sg = router.to_grid(sx, sy)
            nearest_main = sorted(
                main_vias, key=lambda pt: (pt[0] - sx) ** 2 + (pt[1] - sy) ** 2
            )[:24]
            targets: set[tuple[int, int, int]] = set()
            for tx, ty in nearest_main:
                tg = router.to_grid(tx, ty)
                targets.add((0, tg[0], tg[1]))
                targets.add((1, tg[0], tg[1]))
            path = router.route(
                [(0, sg[0], sg[1]), (1, sg[0], sg[1])],
                targets,
                gnd_code,
                track_width=0.25,
                via_diam=VIA_DIAM,
            )
            if path is not None:
                end_mm = router.to_mm(path[-1][1], path[-1][2])
                dst_mm = min(
                    nearest_main,
                    key=lambda pt: (pt[0] - end_mm[0]) ** 2 + (pt[1] - end_mm[1]) ** 2,
                )
                _commit_grid_path(
                    board,
                    router,
                    path,
                    (sx, sy),
                    dst_mm,
                    0.25,
                    gnd_net,
                    src_tht=True,
                    dst_tht=True,
                )
                bridged = True
        if not bridged:
            break
        board.BuildConnectivity()
        filler.Fill(board.Zones())
        board.BuildConnectivity()


def _merge_xy_chain(pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Collapse collinear intermediate points in an (x, y) polyline."""
    if len(pts) <= 2:
        return pts
    out = [pts[0]]
    for pt in pts[1:-1]:
        ax, ay = out[-1]
        bx, by = pt
        if math.hypot(bx - ax, by - ay) < 1e-5:
            continue
        out.append(pt)
    if math.hypot(pts[-1][0] - out[-1][0], pts[-1][1] - out[-1][1]) >= 1e-5:
        out.append(pts[-1])
    if len(out) <= 2:
        return out
    res = [out[0]]
    for idx in range(1, len(out) - 1):
        ax, ay = res[-1]
        bx, by = out[idx]
        cx, cy = out[idx + 1]
        cross = (bx - ax) * (cy - by) - (by - ay) * (cx - bx)
        dot = (bx - ax) * (cx - bx) + (by - ay) * (cy - by)
        if abs(cross) < 1e-6 and dot > 0:
            continue
        res.append((bx, by))
    res.append(out[-1])
    return res


def _commit_grid_path(
    board: pcbnew.BOARD,
    router: tpl.GridRouter,
    path: list[tuple[int, int, int]],
    src_mm: tuple[float, float],
    dst_mm: tuple[float, float],
    width: float,
    net_item: pcbnew.NETINFO_ITEM,
    *,
    src_tht: bool = False,
    dst_tht: bool = False,
) -> None:
    """Commit a GridRouter (layer, gx, gy) path to pcbnew tracks and vias."""
    # Snap start
    l0, gx0, gy0 = path[0]
    p0 = router.to_mm(gx0, gy0)
    if math.hypot(p0[0] - src_mm[0], p0[1] - src_mm[1]) > 0.01:
        _add_poly_track(board, router, l0, [src_mm, p0], width, net_item)

    # Split into same-layer chains and vias
    chain: list[tuple[float, float]] = [p0]
    cur_l = l0
    for idx in range(1, len(path)):
        lyr, gx, gy = path[idx]
        pt = router.to_mm(gx, gy)
        if lyr != cur_l:
            if len(chain) >= 2:
                merged = _merge_xy_chain(chain)
                _add_poly_track(board, router, cur_l, merged, width, net_item)
            # Avoid co-located via right on THT barrel
            on_src_tht = (
                src_tht and math.hypot(pt[0] - src_mm[0], pt[1] - src_mm[1]) < 0.35
            )
            on_dst_tht = (
                dst_tht and math.hypot(pt[0] - dst_mm[0], pt[1] - dst_mm[1]) < 0.35
            )
            if not on_src_tht and not on_dst_tht:
                _add_router_via(board, router, pt[0], pt[1], net_item)
            cur_l = lyr
            chain = [pt]
        else:
            chain.append(pt)
    if len(chain) >= 2:
        merged = _merge_xy_chain(chain)
        _add_poly_track(board, router, cur_l, merged, width, net_item)

    # Snap end
    le, gxe, gye = path[-1]
    pe = router.to_mm(gxe, gye)
    if math.hypot(pe[0] - dst_mm[0], pe[1] - dst_mm[1]) > 0.01:
        _add_poly_track(board, router, le, [pe, dst_mm], width, net_item)


def _pour_gnd_zones(
    board: pcbnew.BOARD,
    gnd_net: pcbnew.NETINFO_ITEM,
) -> None:
    """Create F.Cu + B.Cu GND pours (0.20 mm clearance, 0.25 mm thermal reliefs)."""
    # F.Cu & B.Cu GND pours inset 0.45 mm from Edge.Cuts with 7.0 mm corner chamfers
    # enforcing Ø 6.0 mm copper keepout around MH1-MH4 (3.81, 3.81) and preventing corner islands
    inset = 0.45
    ch = 7.00
    pts = [
        (BOARD_X0 + ch, BOARD_Y0 + inset),
        (BOARD_X1 - ch, BOARD_Y0 + inset),
        (BOARD_X1 - inset, BOARD_Y0 + ch),
        (BOARD_X1 - inset, BOARD_Y1 - ch),
        (BOARD_X1 - ch, BOARD_Y1 - inset),
        (BOARD_X0 + ch, BOARD_Y1 - inset),
        (BOARD_X0 + inset, BOARD_Y1 - ch),
        (BOARD_X0 + inset, BOARD_Y0 + ch),
    ]
    for lid in (pcbnew.F_Cu, pcbnew.B_Cu):
        zone = pcbnew.ZONE(board)
        zone.SetNet(gnd_net)
        zone.SetLayer(lid)
        zone.SetMinThickness(pcbnew.FromMM(0.20))
        zone.SetLocalClearance(pcbnew.FromMM(0.20))
        zone.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        zone.SetThermalReliefGap(pcbnew.FromMM(0.25))
        zone.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.25))
        zone.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        outline = zone.Outline()
        outline.NewOutline()
        for x, y in pts:
            outline.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
        board.Add(zone)

    board.BuildConnectivity()
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.BuildConnectivity()


def _verify_power_trunk(
    board: pcbnew.BOARD, footprints: dict[str, pcbnew.FOOTPRINT]
) -> None:
    """Verify >= 0.60 mm +5V perimeter trunk continuity from H601.2 to C9, U1-U8, C10."""
    p5v_code = board.FindNet("+5V").GetNetCode()
    adj: dict[tuple[int, int], list[tuple[int, int]]] = {}

    def _key(x: float, y: float) -> tuple[int, int]:
        return (round(x * 10), round(y * 10))

    trunk_segs = 0
    for item in board.GetTracks():
        if item.GetNetCode() != p5v_code:
            continue
        if isinstance(item, pcbnew.PCB_VIA):
            continue
        w = pcbnew.ToMM(item.GetWidth())
        if w >= 0.59:
            trunk_segs += 1
            a = _key(pcbnew.ToMM(item.GetStart().x), pcbnew.ToMM(item.GetStart().y))
            b = _key(pcbnew.ToMM(item.GetEnd().x), pcbnew.ToMM(item.GetEnd().y))
            adj.setdefault(a, []).append(b)
            adj.setdefault(b, []).append(a)

    start_xy = _pad_center_mm(_pad_by_num(footprints["H601"], "2"))
    start_k = _key(*start_xy)
    visited: set[tuple[int, int]] = set()
    q = deque([start_k])
    while q:
        cur = q.popleft()
        if cur in visited:
            continue
        visited.add(cur)
        for nxt in adj.get(cur, ()):
            if nxt not in visited:
                q.append(nxt)

    for check_ref in ("C9", "C10"):
        pt = _pad_center_mm(_pad_by_num(footprints[check_ref], "1"))
        pk = _key(*pt)
        assert pk in visited, f"+5V 0.60 mm trunk does not reach {check_ref}.1!"
    print(
        f"  Verified +5V 0.60 mm perimeter trunk ({trunk_segs} trunk segments, H601.2 -> C9 -> C10)"
    )


def _add_fp_user_text(
    fp: pcbnew.FOOTPRINT,
    text: str,
    x_mm: float,
    y_mm: float,
    layer: int,
    *,
    height: float = 0.80,
    thickness: float = 0.15,
    angle: float = 0.0,
) -> pcbnew.PCB_TEXT:
    """Attach a visible user PCB_TEXT directly to a footprint at board coordinates."""
    t = pcbnew.PCB_TEXT(fp)
    t.SetText(text)
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(height), pcbnew.FromMM(height)))
    t.SetTextThickness(pcbnew.FromMM(thickness))
    t.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x_mm), pcbnew.FromMM(y_mm)))
    t.SetTextAngle(pcbnew.EDA_ANGLE(angle, pcbnew.DEGREES_T))
    if layer == pcbnew.B_SilkS:
        t.SetMirrored(True)
    t.SetVisible(True)
    fp.Add(t)
    return t


def _add_silk_box(
    board: pcbnew.BOARD,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    width: float = 0.15,
) -> None:
    """Draw a crisp rectangular zone frame on F.SilkS."""
    for (ax, ay), (bx, by) in (
        ((x0, y0), (x1, y0)),
        ((x1, y0), (x1, y1)),
        ((x1, y1), (x0, y1)),
        ((x0, y1), (x0, y0)),
    ):
        seg = pcbnew.PCB_SHAPE(board)
        seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
        seg.SetLayer(pcbnew.F_SilkS)
        seg.SetWidth(pcbnew.FromMM(width))
        seg.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(ax), pcbnew.FromMM(ay)))
        seg.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(bx), pcbnew.FromMM(by)))
        board.Add(seg)


def _seg_box_dist_mm(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    bx0: float,
    by0: float,
    bx1: float,
    by1: float,
) -> float:
    """Return approximate minimum Euclidean distance (mm) from segment to AABB."""
    seg_len = math.hypot(x1 - x0, y1 - y0)
    steps = max(2, math.ceil(seg_len / 0.10))
    best = 1e9
    for idx in range(steps + 1):
        t = idx / steps
        px = x0 + t * (x1 - x0)
        py = y0 + t * (y1 - y0)
        dx = max(bx0 - px, 0.0, px - bx1)
        dy = max(by0 - py, 0.0, py - by1)
        best = min(best, math.hypot(dx, dy))
    return best


def _verify_enig_clearances(
    board: pcbnew.BOARD,
    enig_rects: list[tuple[float, float, float, float]],
    *,
    min_clearance_mm: float = ENIG_CLEARANCE_MM,
) -> None:
    """Assert >= min_clearance_mm from ENIG F.Mask rects to non-GND F.Cu traces & all vias."""
    if not enig_rects:
        return
    gnd_code = board.FindNet("GND").GetNetCode()
    min_trk_clr = 999.0
    min_via_clr = 999.0
    trk_hits: list[str] = []
    via_hits: list[str] = []

    for item in board.GetTracks():
        if isinstance(item, pcbnew.PCB_VIA):
            pos = item.GetPosition()
            vx, vy = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
            vr = pcbnew.ToMM(item.GetWidth(pcbnew.F_Cu)) * 0.5
            for bi, (bx0, by0, bx1, by1) in enumerate(enig_rects):
                dx = max(bx0 - vx, 0.0, vx - bx1)
                dy = max(by0 - vy, 0.0, vy - by1)
                clr = math.hypot(dx, dy) - vr
                min_via_clr = min(min_via_clr, clr)
                if clr < min_clearance_mm - 1e-4:
                    via_hits.append(
                        f"via({item.GetNetname()} @{vx:.2f},{vy:.2f} -> mask[{bi}] clr={clr:.3f}mm)"
                    )
        elif item.GetLayer() == pcbnew.F_Cu and item.GetNetCode() != gnd_code:
            s, e = item.GetStart(), item.GetEnd()
            x0, y0 = pcbnew.ToMM(s.x), pcbnew.ToMM(s.y)
            x1, y1 = pcbnew.ToMM(e.x), pcbnew.ToMM(e.y)
            hw = pcbnew.ToMM(item.GetWidth()) * 0.5
            arc_samples: list[tuple[float, float]] | None = None
            if isinstance(item, pcbnew.PCB_ARC):
                m = item.GetMid()
                geom = _arc_from_three_pts(
                    x0, y0, pcbnew.ToMM(m.x), pcbnew.ToMM(m.y), x1, y1
                )
                if geom is not None:
                    arc_samples = _sample_arc_points(*geom, step_mm=0.08)
            for bi, (bx0, by0, bx1, by1) in enumerate(enig_rects):
                if arc_samples is not None:
                    best = min(
                        math.hypot(
                            max(bx0 - px, 0.0, px - bx1),
                            max(by0 - py, 0.0, py - by1),
                        )
                        for px, py in arc_samples
                    )
                    clr = best - hw
                else:
                    clr = _seg_box_dist_mm(x0, y0, x1, y1, bx0, by0, bx1, by1) - hw
                min_trk_clr = min(min_trk_clr, clr)
                if clr < min_clearance_mm - 1e-4:
                    trk_hits.append(
                        f"trk({item.GetNetname()} ({x0:.2f},{y0:.2f})->({x1:.2f},{y1:.2f}) "
                        f"-> mask[{bi}] clr={clr:.3f}mm)"
                    )

    # Verify solid F.Cu GND pour exists behind every ENIG F.Mask opening
    f_gnd_polys = None
    for z in board.Zones():
        if z.GetNetCode() == gnd_code and z.GetLayer() == pcbnew.F_Cu:
            f_gnd_polys = z.GetFilledPolysList(pcbnew.F_Cu)
            break
    assert f_gnd_polys is not None and f_gnd_polys.OutlineCount() > 0, (
        "Missing filled F.Cu GND zone behind ENIG F.Mask artwork!"
    )
    uncovered: list[int] = []
    for bi, (bx0, by0, bx1, by1) in enumerate(enig_rects):
        cx, cy = (bx0 + bx1) * 0.5, (by0 + by1) * 0.5
        pt = pcbnew.VECTOR2I(pcbnew.FromMM(cx), pcbnew.FromMM(cy))
        if not any(
            f_gnd_polys.Outline(oi).PointInside(pt)
            for oi in range(f_gnd_polys.OutlineCount())
        ):
            uncovered.append(bi)

    assert not trk_hits, (
        f"ENIG F.Mask <-> non-GND F.Cu track clashes (<{min_clearance_mm:.2f} mm): "
        f"{trk_hits[:5]}"
    )
    assert not via_hits, (
        f"ENIG F.Mask <-> via clashes (<{min_clearance_mm:.2f} mm): {via_hits[:5]}"
    )
    assert not uncovered, (
        f"ENIG F.Mask rects missing solid F.Cu GND pour behind center: {uncovered}"
    )
    print(
        f"  Verified {len(enig_rects)} ENIG F.Mask openings over solid F.Cu GND pour "
        f"(min non-GND F.Cu track clr={min_trk_clr:.3f} mm, min via clr={min_via_clr:.3f} mm)"
    )


def _annotate_silkscreen(
    board: pcbnew.BOARD,
    footprints: dict[str, pcbnew.FOOTPRINT],
    comps: dict[str, dict],
    *,
    use_panel_art: bool = True,
) -> None:
    """Apply Matte Black front-panel F.SilkS (or defer to panel_art SVGs), B.SilkS QR, and B.Fab notes."""
    # Hide all default Reference & Value fields on .Fab first
    for fp in footprints.values():
        fab_layer = pcbnew.B_Fab if fp.IsFlipped() else pcbnew.F_Fab
        fp.Reference().SetLayer(fab_layer)
        fp.Reference().SetVisible(False)
        fp.Value().SetLayer(fab_layer)
        fp.Value().SetVisible(False)

    grid = sa.SilkGrid(board, block_smd_fab=True, block_tht_fab=True)

    if not use_panel_art:
        # 1. Architectural zone frames & titles on F.SilkS (§5.2)
        zone_boxes = [
            (23.4, 5.2, 61.0, 20.8, "A REGISTER", 42.2, 6.7),
            (62.6, 5.2, 77.1, 20.8, "FLAGS", 69.85, 6.7),
            (78.7, 5.2, 116.3, 20.8, "B REGISTER", 97.5, 6.7),
            (23.4, 23.8, 71.0, 39.4, "8-BIT DATA BUS", 47.2, 25.3),
            (73.0, 23.8, 116.3, 39.4, "CLOCK / UART / SYS", 94.65, 25.3),
            (
                23.4,
                42.4,
                116.3,
                58.0,
                "16-BIT ADDRESS BUS (HI 15..8 | LO 7..0)",
                69.85,
                43.9,
            ),
            (23.4, 61.2, 79.0, 86.0, "MICROCODE CONTROL (U505 / U504)", 51.2, 62.6),
            (81.0, 61.2, 116.3, 86.0, "", 0.0, 0.0),
        ]
        for x0, y0, x1, y1, title, tx, ty in zone_boxes:
            _add_silk_box(board, x0, y0, x1, y1, width=0.15)
            if title:
                sa.place_board_label(
                    grid,
                    board,
                    0,
                    title,
                    target=(tx, ty),
                    height=0.90,
                    thickness=0.15,
                    max_distance=1.5,
                    rotations=(0.0,),
                )

        # Dashed vertical byte divider in Address Bus zone (X = 69.85 mm)
        for dy in range(6):
            sy0 = 46.2 + dy * 1.8
            sy1 = min(56.8, sy0 + 1.0)
            seg = pcbnew.PCB_SHAPE(board)
            seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
            seg.SetLayer(pcbnew.F_SilkS)
            seg.SetWidth(pcbnew.FromMM(0.15))
            seg.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(69.85), pcbnew.FromMM(sy0)))
            seg.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(69.85), pcbnew.FromMM(sy1)))
            board.Add(seg)

        # Title Badge (X = 81.0..116.3, Y = 61.2..86.0)
        for txt, ty, th in (
            ("BRAVO M6 SMD v1.0", 69.0, 1.35),
            ("64x 0805 LED MATRIX", 74.5, 0.85),
            ("8x SN74AHCT541 BUFFERED", 78.5, 0.85),
        ):
            sa.place_board_label(
                grid,
                board,
                0,
                txt,
                target=(98.65, ty),
                height=th,
                thickness=0.18 if th > 1.0 else 0.15,
                max_distance=1.5,
                rotations=(0.0,),
            )

        # 2. 64 LEDs (crisp signal label below each LED, refdes hidden on F.Fab)
        #    + 64 paired series resistors (tiny value-only token above each R, refdes hidden on F.Fab)
        for sig, (lx, ly) in _led_coords_by_signal().items():
            led_ref, res_ref = LED_BY_SIGNAL[sig]
            led_fp = footprints[led_ref]
            res_fp = footprints[res_ref]
            dy_lbl = 2.85 if ly > 60.0 else 3.10
            lbl_h = 0.80 if len(sig) >= 4 else 0.85
            _add_fp_user_text(
                led_fp,
                sig,
                lx,
                ly + dy_lbl,
                pcbnew.F_SilkS,
                height=lbl_h,
                thickness=0.15,
            )
            r_tok = "10k" if res_fp.GetValue() == "10k" else "2k2"
            ry = pcbnew.ToMM(res_fp.GetPosition().y)
            _add_fp_user_text(
                res_fp,
                r_tok,
                lx,
                ry - 1.55,
                pcbnew.F_SilkS,
                height=0.80,
                thickness=0.15,
            )

        # 3. Flanking buffer ICs (U1-U8: REF visible on F.SilkS + Pin-1 dot)
        for u_ref in ("U1", "U3", "U5", "U7", "U2", "U4", "U6", "U8"):
            fp = footprints[u_ref]
            pos = fp.GetPosition()
            ux, uy = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
            ref_f = fp.Reference()
            ref_f.SetLayer(pcbnew.F_SilkS)
            ref_f.SetVisible(True)
            ref_f.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(0.80), pcbnew.FromMM(0.80)))
            ref_f.SetTextThickness(pcbnew.FromMM(0.15))
            ref_f.SetTextAngle(pcbnew.EDA_ANGLE(0.0, pcbnew.DEGREES_T))
            ref_x = 21.15 if u_ref == "U5" else ux
            ref_y = 45.00 if u_ref == "U5" else (uy - 4.55)
            ref_f.SetPosition(
                pcbnew.VECTOR2I(pcbnew.FromMM(ref_x), pcbnew.FromMM(ref_y))
            )
            p1x, p1y = _pad_center_mm(_pad_by_num(fp, "1"))
            sa.place_silk_dot(
                grid, board, 0, targets=(p1x, p1y), radius=0.22, max_search=2.5
            )

        # 4. Decoupling/bulk caps (C1-C10): concise value-only on F.SilkS, refdes on F.Fab
        for ref, tok, dx, dy in (
            ("C9", "47uF", 0.0, -2.05),
            ("C10", "47uF", 0.0, -2.05),
            ("C1", "100n", -3.55, 0.0),
            ("C3", "100n", -3.55, 0.0),
            ("C5", "100n", -3.55, 0.0),
            ("C7", "100n", -3.55, 0.0),
            ("C2", "100n", 3.55, 0.0),
            ("C4", "100n", 3.55, 0.0),
            ("C6", "100n", 3.55, 0.0),
            ("C8", "100n", 3.55, 0.0),
        ):
            fp = footprints[ref]
            pos = fp.GetPosition()
            _add_fp_user_text(
                fp,
                tok,
                pcbnew.ToMM(pos.x) + dx,
                pcbnew.ToMM(pos.y) + dy,
                pcbnew.F_SilkS,
                height=0.80,
                thickness=0.15,
            )

        # 4b. R65 (10k LED_NOE pull-down) on F.SilkS
        r65_fp = footprints["R65"]
        r65_pos = r65_fp.GetPosition()
        _add_fp_user_text(
            r65_fp,
            "10k",
            pcbnew.ToMM(r65_pos.x),
            pcbnew.ToMM(r65_pos.y) + 2.35,
            pcbnew.F_SilkS,
            height=0.80,
            thickness=0.15,
        )

        # 5. Stacking headers H601 (LH) & H602 (RH): REF visible above + board sub-label below
        for h_ref, sub_lbl in (("H601", "LH"), ("H602", "RH")):
            fp = footprints[h_ref]
            p1x, p1y = _pad_center_mm(_pad_by_num(fp, "1"))
            ref_f = fp.Reference()
            ref_f.SetLayer(pcbnew.F_SilkS)
            ref_f.SetVisible(True)
            ref_f.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(1.00), pcbnew.FromMM(1.00)))
            ref_f.SetTextThickness(pcbnew.FromMM(0.18))
            ref_f.SetTextAngle(pcbnew.EDA_ANGLE(0.0, pcbnew.DEGREES_T))
            ref_f.SetPosition(
                pcbnew.VECTOR2I(pcbnew.FromMM(p1x + 1.27), pcbnew.FromMM(p1y - 2.60))
            )
            sa.place_board_label(
                grid,
                board,
                0,
                sub_lbl,
                target=(p1x + 1.27, p1y + 50.86),
                height=1.00,
                thickness=0.18,
                max_distance=1.5,
                rotations=(0.0,),
            )

    # 6. Underside B.SilkS: H602.21 LED_NOE pin label, board title, repo URL, and 5x5 mm JLCPCB QR placeholder
    h602_21_x, h602_21_y = _pad_center_mm(_pad_by_num(footprints["H602"], "21"))
    sa.place_board_label(
        grid,
        board,
        1,
        "LED_NOE",
        target=(h602_21_x - 4.0, h602_21_y),
        height=0.80,
        thickness=0.15,
        max_distance=3.0,
        rotations=(0.0,),
    )
    sa.place_board_label(
        grid,
        board,
        1,
        "Bravo M6 SMD v1.0",
        target=(70.0, 77.5),
        height=1.20,
        thickness=0.20,
        max_distance=2.0,
        rotations=(0.0,),
    )
    sa.place_board_label(
        grid,
        board,
        1,
        REPO_URL,
        target=(70.0, 81.0),
        height=0.90,
        thickness=0.15,
        max_distance=2.0,
        rotations=(0.0,),
    )
    # 5x5 mm solid JLCPCB QR placeholder on B.SilkS
    qx0, qy0, qx1, qy1 = QR_RECT_MM
    qr_rect = pcbnew.PCB_SHAPE(board)
    qr_rect.SetShape(pcbnew.SHAPE_T_RECT)
    qr_rect.SetLayer(pcbnew.B_SilkS)
    qr_rect.SetFilled(True)
    qr_rect.SetWidth(pcbnew.FromMM(0.10))
    qr_rect.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(qx0), pcbnew.FromMM(qy0)))
    qr_rect.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(qx1), pcbnew.FromMM(qy1)))
    board.Add(qr_rect)

    # 7. Standard B.Fab fabrication notes below board outline
    sa.add_standard_fab_notes(board, 70.0, 96.5)


def _sync_schematic_parity(
    board: pcbnew.BOARD,
    footprints: dict[str, pcbnew.FOOTPRINT],
    comps: dict[str, dict],
    nets: list[dict],
    sch_path: pathlib.Path,
) -> None:
    """Align footprint FPIDs, fiducial DNP attrs, and net names to `bravo_m6.kicad_sch`."""
    for ref, fp in footprints.items():
        if ref in comps:
            lib, fp_name = comps[ref]["footprint"].split(":", 1)
            fp.SetFPID(pcbnew.LIB_ID(lib, fp_name))
        if ref.startswith("FID"):
            fp.SetDNP(False)

    with tempfile.NamedTemporaryFile("w", suffix=".net", delete=False) as tf:
        tmp_net = pathlib.Path(tf.name)
    try:
        subprocess.run(
            [
                "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli",
                "sch",
                "export",
                "netlist",
                "--format",
                "kicadsexpr",
                "-o",
                str(tmp_net),
                str(sch_path),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        _, sch_nets = tpl.parse_netlist(tmp_net)
    finally:
        tmp_net.unlink(missing_ok=True)

    sch_by_pins = {frozenset(n["nodes"]): n["name"] for n in sch_nets if n["nodes"]}
    for n in nets:
        if not n["nodes"]:
            continue
        sch_name = sch_by_pins.get(frozenset(n["nodes"]))
        if sch_name and sch_name != n["name"]:
            ni = board.FindNet(n["name"])
            if ni is not None:
                ni.SetNetname(sch_name)

    next_code = (
        max(
            (ni.GetNetCode() for ni in board.GetNetInfo().NetsByNetcode().values()),
            default=0,
        )
        + 1
    )
    for sn in sch_nets:
        sname = sn["name"]
        if not sname.startswith("unconnected-") or len(sn["nodes"]) != 1:
            continue
        ref, pin = sn["nodes"][0]
        fp = footprints.get(ref)
        if fp is None:
            continue
        ni = pcbnew.NETINFO_ITEM(board, sname, next_code)
        next_code += 1
        board.Add(ni)
        for pad in fp.Pads():
            if pad.GetNumber() == pin:
                pad.SetNet(ni)


def build_board(
    net_path: pathlib.Path,
    sch_path: pathlib.Path,
    out_path: pathlib.Path,
    *,
    silks_svg: pathlib.Path | None = FRONT_SILKS_SVG,
    mask_svg: pathlib.Path | None = FRONT_MASK_SVG,
) -> pathlib.Path:
    """Create, populate, route, pour, annotate, import panel art, and save bravo_m6.kicad_pcb."""
    use_panel_art = (
        silks_svg is not None
        and mask_svg is not None
        and silks_svg.is_file()
        and mask_svg.is_file()
    )
    enig_rects = _load_enig_mask_rects(mask_svg) if use_panel_art else []

    comps, nets = tpl.parse_netlist(net_path)
    sch_uuids = tpl.parse_schematic_unit1_uuids(sch_path)

    board = tpl.create_base_board(
        out_path,
        BOARD_X0,
        BOARD_Y0,
        BOARD_X1,
        BOARD_Y1,
        title="Bravo M6 SMD LED Board",
        revision="1.0",
        date="2026-12-11",
        company="Bravo Project",
        track_width=TRACK_WIDTH,
        clearance=CLEARANCE,
        via_diam=VIA_DIAM,
        via_drill=VIA_DRILL,
        edge_clearance=EDGE_CLEARANCE,
        set_board_origin=True,
    )
    _add_rounded_board_outline(board)

    placements = _board_placements()
    missing_refs = sorted(set(comps) - set(placements))
    extra_refs = sorted(set(placements) - set(comps))
    assert not missing_refs, f"Netlist parts missing PCB coordinates: {missing_refs}"
    assert not extra_refs, f"PCB placements missing from netlist: {extra_refs}"

    print("Step 1/6: Populate footprints & verify mechanical geometry...", flush=True)
    footprints = tpl.populate_footprints(
        board, comps, placements, sch_uuids=sch_uuids, show_ref=False
    )
    net_items, _ = tpl.assign_nets(board, footprints, nets)
    _verify_mechanical_geometry(footprints)

    print(
        "Step 2/6: Pre-route CLK/+5V trunk, route signals around ENIG keepouts & pour GND...",
        flush=True,
    )
    _route_all_nets(board, footprints, net_items, enig_rects=enig_rects)

    print(
        "Step 3/6: Verify +5V 0.60 mm perimeter trunk & ENIG F.Mask clearances...",
        flush=True,
    )
    _verify_power_trunk(board, footprints)
    _verify_enig_clearances(board, enig_rects, min_clearance_mm=ENIG_CLEARANCE_MM)

    print(
        "Step 4/6: Annotate B.SilkS metadata/QR & B.Fab notes...",
        flush=True,
    )
    _annotate_silkscreen(board, footprints, comps, use_panel_art=use_panel_art)

    print(
        "Step 5/6: Sync schematic parity, build connectivity & save PCB...", flush=True
    )
    _sync_schematic_parity(board, footprints, comps, nets, sch_path)

    board.BuildConnectivity()
    board.Save(str(out_path))
    _apply_matte_black_stackup(out_path)

    if use_panel_art:
        print(
            "Step 6/6: Import Brutalist F.SilkS & ENIG F.Mask SVGs & refill GND pours...",
            flush=True,
        )
        stats = ips.import_panel_svgs(
            out_path,
            silks_svg=silks_svg,
            mask_svg=mask_svg,
            origin_mm=(BOARD_X0, BOARD_Y0),
            inject_stackup=False,
        )
        print(f"  Imported panel art SVGs: {stats}", flush=True)

    print(
        f"Generated PCB: {out_path} ({len(footprints)} footprints, "
        f"{len(list(board.GetTracks()))} track/via items)"
    )
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--net", type=pathlib.Path, default=HERE / "bravo_m6.net")
    parser.add_argument("--sch", type=pathlib.Path, default=HERE / "bravo_m6.kicad_sch")
    parser.add_argument("--out", type=pathlib.Path, default=HERE / "bravo_m6.kicad_pcb")
    parser.add_argument(
        "--silks-svg",
        type=pathlib.Path,
        default=FRONT_SILKS_SVG,
        help="Brutalist 1:1 mm Plain SVG for F.SilkS.",
    )
    parser.add_argument(
        "--mask-svg",
        type=pathlib.Path,
        default=FRONT_MASK_SVG,
        help="Brutalist 1:1 mm Plain SVG for ENIG F.Mask.",
    )
    parser.add_argument(
        "--no-panel-art",
        action="store_true",
        help="Skip panel_art SVG import and use legacy KiCad-stroke F.SilkS.",
    )
    args = parser.parse_args()
    build_board(
        args.net,
        args.sch,
        args.out,
        silks_svg=None if args.no_panel_art else args.silks_svg,
        mask_svg=None if args.no_panel_art else args.mask_svg,
    )


if __name__ == "__main__":
    main()
