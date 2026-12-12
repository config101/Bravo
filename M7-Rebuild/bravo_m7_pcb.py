#!/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
"""Generate and verify the Bravo M7 Controller Rebuild 2-layer KiCad 10 PCB.

Must be run with KiCad's bundled Python 3.9 interpreter (`pcbnew`).
Produces `bravo_m7.kicad_pcb` matching the 139.70 x 91.44 mm Bravo stack
envelope plus the centered 64.00 x 12.70 mm bottom protruding switch tab
(139.70 x 104.14 mm overall), 4x M3 mounting holes, H701/H702 2x20 headers,
single-sided F.Cu SMT assembly, 9 EP thermal vias under U1, PathFinder
negotiated-congestion routing, verified >= 0.60 mm power trunks, F.Cu/B.Cu
GND pours, and collision-free JLCPCB silkscreen/fab notes.
"""

from __future__ import annotations

import argparse
import heapq
import math
import pathlib
import subprocess
import sys
import tempfile
import time

import pcbnew

HERE = pathlib.Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
PCBNEW_SKILL_SCRIPTS = REPO_ROOT / ".agents/skills/kicad-pcbnew-layout/scripts"
SILK_SKILL_SCRIPTS = REPO_ROOT / ".agents/skills/kicad-silkscreen-markup/scripts"
for _p in (HERE, PCBNEW_SKILL_SCRIPTS, SILK_SKILL_SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import pcbnew_layout_template as tpl
import power_trunk_check as ptc
import silk_annotator as sa
import silk_layout as sl

SILK_LAYOUT_PATH = HERE / "silk_layout.json"

BOARD_X0 = 0.0
BOARD_Y0 = 0.0
BOARD_X1 = 139.70
BOARD_MAIN_Y1 = 91.44
BOARD_Y1 = 104.14
TAB_X0 = 37.85
TAB_X1 = 101.85
TAB_Y0 = BOARD_MAIN_Y1
TAB_Y1 = BOARD_Y1
MAIN_CORNER_R = 2.0
TAB_CORNER_R = 2.54

TRACK_WIDTH = 0.18
TAP_WIDTH = 0.20
CLEARANCE = 0.14
EDGE_CLEARANCE = 0.40
VIA_DIAM = 0.50
VIA_DRILL = 0.30
VIA_OBS_R = (
    max(VIA_DIAM * 0.5 + CLEARANCE, VIA_DRILL * 0.5 + 0.25) + TRACK_WIDTH * 0.5 + 0.03
)
VIA_HOLE_BLOCK_R = VIA_DRILL + 0.25 + 0.05

TRUNK_NETS = (
    "VIN_RAW",
    "VIN",
    "LDO_5V",
    "VBUS",
    "VBUS_FUSED",
    "HUB_VCC5",
    "+5V_LOCAL",
    "+5V_STACK",
    "+5V",
)
LOW_CURRENT_RAILS = ("+3V3", "VCCA", "HUB_3V3", "HUB_1V8")
TRUNK_WIDTH = 0.62
TRUNK_VIA_DIAM = 0.70
TRUNK_VIA_DRILL = 0.35
TRUNK_VIA_OBS_R = TRUNK_VIA_DIAM * 0.5 + CLEARANCE + TRACK_WIDTH * 0.5

HIGH_CURRENT_TRUNK_REFS = {
    "J4",
    "D1",
    "C13",
    "U3",
    "C14",
    "J2",
    "C19",
    "F1",
    "R29",
    "U4",
    "C24",
    "C25",
    "U7",
    "U9",
    "C20",
    "C22",
    "C32",
    "C33",
    "J3",
    "H701",
    "U2",
    "C9",
    "C11",
    "FB1",
    "U10",
    "U11",
    "C34",
    "C35",
}

# 5x5 mm JLCPCB QR placeholder on B.SilkS (underside), clear of B.Cu tracks and vias
QR_RECT_MM = (116.0, 76.0, 121.0, 81.0)
REPO_URL = "https://github.com/domesticmouse/Bravo"

# U3 (LDL1117S50R SOT-223) dual-sided LDO_5V thermal heatsink pour bounds (mm)
# Sized clear of +5V_STACK (y<=19.75), VBUS_FUSED (x>=36.75), and #HI (y>=28.75) on F.Cu
U3_HEATSINK_RECT_MM = (27.20, 20.20, 36.20, 28.20)

# Precomputed PathFinder grid-offset neighborhoods (step = 0.25 mm)
PF_TRACK_OFFSETS: tuple[tuple[int, int], ...] = (
    (0, 0),
    (1, 0),
    (-1, 0),
    (0, 1),
    (0, -1),
)
PF_TV_OFFSETS: tuple[tuple[int, int], ...] = tuple(
    (dx, dy) for dy in range(-1, 2) for dx in range(-1, 2)
)
PF_VV_OFFSETS: tuple[tuple[int, int], ...] = tuple(
    (dx, dy) for dy in range(-2, 3) for dx in range(-2, 3) if dx * dx + dy * dy <= 5
)


def _board_placements() -> dict[str, tuple[float, float, float, bool]]:
    """Return {ref: (x_mm, y_mm, rot_deg, is_back)} for all 103 parts.

    All populated SMT parts are on F.Cu (is_back=False) per single-sided PCBA rule.
    """
    return {
        # Mechanical mounting holes (exact Bravo M2-M6 coordinates, Y-down)
        "MH1": (3.81, 3.81, 0.0, False),
        "MH2": (135.89, 3.81, 0.0, False),
        "MH3": (3.81, 87.63, 0.0, False),
        "MH4": (135.89, 87.63, 0.0, False),
        # Optical fiducials (F.Cu, asymmetric, clear of holes and copper)
        "FID1": (12.50, 9.50, 0.0, False),
        "FID2": (126.50, 9.50, 0.0, False),
        "FID3": (13.00, 82.00, 0.0, False),
        "FID4": (126.50, 82.00, 0.0, False),
        # Exact Bravo 80-pin stacking headers (H701 LH, H702 RH)
        "H701": (6.35, 21.59, 0.0, False),
        "H702": (130.81, 21.59, 0.0, False),
        # Top-Left: Barrel Jack (opening flush Y=0) + 5V LDO (U3)
        "J4": (22.00, 14.05, -90.0, False),
        "D1": (18.50, 21.50, 0.0, False),
        "C13": (18.50, 27.00, 0.0, False),
        "U3": (28.50, 22.00, 0.0, False),
        "C14": (35.50, 23.00, 90.0, False),
        # Top-Center-Left: USB-C Receptacle (opening flush Y=0) + ESD + Polyfuse
        "J2": (45.00, 3.80, 180.0, False),
        "C19": (39.00, 9.00, 90.0, False),
        "R2": (38.00, 14.00, 90.0, False),
        "R3": (51.00, 12.00, 90.0, False),
        "U5": (45.00, 15.50, 0.0, False),
        "F1": (33.50, 12.00, 0.0, False),
        # Top-Center: STACK PWR 1x2 Horizontal Jumper flush along Y=0, pins outward (-Y)
        # Orientation A: Pin 1 (+5V_LOCAL) left, Pin 2 (+5V_STACK) right — mirrors U9 pinout
        "J3": (58.50, 10.40, 90.0, False),
        # Top-Right: SWD 1x4 Horizontal Header flush along Y=0, pins outward (-Y)
        "J1": (113.50, 10.40, 90.0, False),
        # Power Muxes (U7: LDO_5V/VBUS_FUSED -> +5V_LOCAL, U9: +5V_LOCAL/+5V_STACK -> +5V)
        "C22": (39.50, 22.00, 90.0, False),
        "C20": (39.50, 27.50, 90.0, False),
        "U7": (45.00, 24.50, 0.0, False),
        "R21": (51.00, 20.50, 0.0, False),
        "R22": (51.00, 24.50, 0.0, False),
        "R23": (51.00, 28.50, 0.0, False),
        "C32": (53.50, 16.00, 90.0, False),
        "C33": (65.00, 14.00, 90.0, False),
        "U9": (58.50, 20.00, 0.0, False),
        "R24": (55.50, 26.50, 0.0, False),
        "R25": (60.50, 26.50, 0.0, False),
        "R26": (65.50, 26.50, 0.0, False),
        # SL2.1A USB Hub + 12 MHz Crystal + Decoupling
        "U4": (77.50, 15.00, 180.0, False),
        "Y2": (68.50, 17.00, 0.0, False),
        "R29": (69.50, 9.50, 0.0, False),
        "C24": (72.00, 5.50, 90.0, False),
        "C25": (76.50, 5.50, 90.0, False),
        "C26": (81.00, 5.50, 90.0, False),
        "C27": (85.50, 5.50, 90.0, False),
        "C28": (90.00, 5.50, 90.0, False),
        "C29": (94.50, 5.50, 90.0, False),
        # MCU USB 3.3V Clamp + 47R Series Resistors near U1 PA11/PA12
        "D5": (86.00, 34.50, 0.0, False),
        "R1": (91.50, 34.50, 90.0, False),
        "R17": (83.00, 39.50, 90.0, False),
        "R16": (87.50, 39.50, 90.0, False),
        # CH340N USB-UART Bridge (below-right of U4, clear of J1)
        "U8": (98.00, 22.50, 0.0, False),
        "C30": (92.50, 22.50, 90.0, False),
        "C31": (98.00, 29.00, 0.0, False),
        "R27": (104.50, 25.50, 0.0, False),
        "R28": (104.50, 29.50, 0.0, False),
        # Mid-Lower-Right: +3V3 LDO (U2) + CJ431 Shunt Clamp (U6) + Bulk Caps
        "C9": (88.00, 62.00, 90.0, False),
        "C11": (92.50, 62.00, 90.0, False),
        "U2": (90.50, 68.00, 0.0, False),
        "C12": (96.50, 68.00, 90.0, False),
        "R20": (101.50, 64.00, 0.0, False),
        "U6": (102.50, 70.00, 0.0, False),
        "R18": (97.50, 73.50, 0.0, False),
        "R19": (103.50, 74.50, 0.0, False),
        # Center: PY32F071R1BU6TR MCU + 24 MHz Crystal tight to pins 5-6 + Decoupling
        "U1": (70.00, 48.00, 0.0, False),
        "Y1": (59.75, 46.75, 180.0, False),
        "C4": (55.25, 45.00, 0.0, False),
        "C5": (55.25, 48.50, 0.0, False),
        "FB1": (53.50, 63.50, 0.0, False),
        "C3": (58.00, 63.50, 90.0, False),
        "C1": (79.50, 63.50, 0.0, False),
        "C2": (66.50, 32.50, 0.0, False),
        "C17": (72.50, 32.50, 0.0, False),
        # Left Flank: U11 MCP23S17 (addr 0b001, ADD0-15) facing H701
        "U11": (29.00, 46.00, 180.0, False),
        "C35": (40.50, 56.50, 270.0, False),
        "R31": (43.50, 63.50, 90.0, False),
        "R32": (47.50, 63.50, 90.0, False),
        # Right Flank: U10 MCP23S17 (addr 0b000, A0-7 / B0-7) facing H702
        "U10": (108.00, 48.00, 0.0, False),
        "R30": (110.00, 60.00, 90.0, False),
        "C34": (104.50, 35.50, 90.0, False),
        # R35: 220R series guard for PB8 (TIM16_CH1) -> H702.21 (RH.21 LED_NOE)
        "R35": (114.50, 35.50, 0.0, False),
        # Bottom Protruding Tab (X=37.85..101.85, Y=91.44..104.14): 4x Tactile Switches
        "SW3": (47.35, 97.50, 0.0, False),
        "SW2": (62.35, 97.50, 0.0, False),
        "SW701": (77.35, 97.50, 0.0, False),
        "SW703": (92.35, 97.50, 0.0, False),
        # Bottom Strip (Y=75..86): Switch Support Passives, Status/Power LEDs, Test Points
        "R4": (43.00, 82.00, 90.0, False),
        "R15": (47.50, 82.00, 90.0, False),
        "R13": (56.50, 82.00, 90.0, False),
        "C16": (61.00, 82.00, 90.0, False),
        "R701": (72.00, 82.00, 90.0, False),
        "C36": (76.50, 82.00, 90.0, False),
        "R702": (86.00, 82.00, 90.0, False),
        "R34": (91.00, 82.00, 90.0, False),
        "R33": (97.50, 82.00, 90.0, False),
        "D2": (103.50, 79.00, 90.0, False),
        "R9": (103.50, 85.00, 90.0, False),
        "D3": (108.50, 79.00, 90.0, False),
        "R12": (108.50, 85.00, 90.0, False),
        "D4": (113.50, 79.00, 90.0, False),
        "R14": (113.50, 85.00, 90.0, False),
        "TP1": (21.00, 84.00, 0.0, False),
        "TP2": (28.00, 84.00, 0.0, False),
        "TP3": (35.00, 84.00, 0.0, False),
        "TP4": (52.00, 74.00, 0.0, False),
        "TP5": (21.00, 76.50, 0.0, False),
        "TP6": (110.00, 72.50, 0.0, False),
    }


def _pad_center_mm(pad: pcbnew.PAD) -> tuple[float, float]:
    pos = pad.GetPosition()
    return (pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y))


def _is_inside_board_margin(x: float, y: float, margin: float) -> bool:
    """Return True if (x, y) is at least `margin` mm inside the T-shaped Edge.Cuts."""
    if y < BOARD_Y0 + margin or y > BOARD_Y1 - margin:
        return False
    if x < BOARD_X0 + margin or x > BOARD_X1 - margin:
        return False
    # Bottom-left and bottom-right cutouts outside the protruding switch tab
    if y > BOARD_MAIN_Y1 - margin and (x < TAB_X0 + margin or x > TAB_X1 - margin):
        return False
    # Check 4 main-board rounded corners (R = 2.0 mm)
    r_main = MAIN_CORNER_R - margin
    if r_main > 0.0:
        for cx, cy, sx, sy in (
            (BOARD_X0 + MAIN_CORNER_R, BOARD_Y0 + MAIN_CORNER_R, -1.0, -1.0),
            (BOARD_X1 - MAIN_CORNER_R, BOARD_Y0 + MAIN_CORNER_R, 1.0, -1.0),
            (BOARD_X0 + MAIN_CORNER_R, BOARD_MAIN_Y1 - MAIN_CORNER_R, -1.0, 1.0),
            (BOARD_X1 - MAIN_CORNER_R, BOARD_MAIN_Y1 - MAIN_CORNER_R, 1.0, 1.0),
        ):
            dx = (x - cx) * sx
            dy = (y - cy) * sy
            if dx > 0.0 and dy > 0.0 and dx * dx + dy * dy > r_main * r_main:
                return False
    # Check 2 bottom-tab rounded corners (R = 2.54 mm)
    r_tab = TAB_CORNER_R - margin
    if r_tab > 0.0:
        for cx, cy, sx in (
            (TAB_X0 + TAB_CORNER_R, TAB_Y1 - TAB_CORNER_R, -1.0),
            (TAB_X1 - TAB_CORNER_R, TAB_Y1 - TAB_CORNER_R, 1.0),
        ):
            dx = (x - cx) * sx
            dy = y - cy
            if dx > 0.0 and dy > 0.0 and dx * dx + dy * dy > r_tab * r_tab:
                return False
    return True


def _add_board_outline(board: pcbnew.BOARD) -> None:
    """Replace rectangular Edge.Cuts with 139.70x91.44 mm stack + 64.00x12.70 mm tab."""
    for item in list(board.GetDrawings()):
        if item.GetLayer() == pcbnew.Edge_Cuts:
            board.Delete(item)

    def add_seg(x0: float, y0: float, x1: float, y1: float) -> None:
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(x0), pcbnew.FromMM(y0)))
        s.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(x1), pcbnew.FromMM(y1)))
        s.SetWidth(pcbnew.FromMM(0.10))
        board.Add(s)

    def add_arc(
        x0: float, y0: float, xm: float, ym: float, x1: float, y1: float
    ) -> None:
        a = pcbnew.PCB_SHAPE(board)
        a.SetShape(pcbnew.SHAPE_T_ARC)
        a.SetLayer(pcbnew.Edge_Cuts)
        a.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(x0), pcbnew.FromMM(y0)))
        a.SetArcGeometry(
            pcbnew.VECTOR2I(pcbnew.FromMM(x0), pcbnew.FromMM(y0)),
            pcbnew.VECTOR2I(pcbnew.FromMM(xm), pcbnew.FromMM(ym)),
            pcbnew.VECTOR2I(pcbnew.FromMM(x1), pcbnew.FromMM(y1)),
        )
        a.SetWidth(pcbnew.FromMM(0.10))
        board.Add(a)

    rm = MAIN_CORNER_R
    rt = TAB_CORNER_R
    s45 = math.sqrt(0.5)

    # Top edge + top-right corner
    add_seg(BOARD_X0 + rm, BOARD_Y0, BOARD_X1 - rm, BOARD_Y0)
    add_arc(
        BOARD_X1 - rm,
        BOARD_Y0,
        BOARD_X1 - rm + rm * s45,
        BOARD_Y0 + rm - rm * s45,
        BOARD_X1,
        BOARD_Y0 + rm,
    )
    # Right edge + bottom-right main corner
    add_seg(BOARD_X1, BOARD_Y0 + rm, BOARD_X1, BOARD_MAIN_Y1 - rm)
    add_arc(
        BOARD_X1,
        BOARD_MAIN_Y1 - rm,
        BOARD_X1 - rm + rm * s45,
        BOARD_MAIN_Y1 - rm + rm * s45,
        BOARD_X1 - rm,
        BOARD_MAIN_Y1,
    )
    # Bottom-right shelf -> tab right edge -> tab bottom-right corner
    add_seg(BOARD_X1 - rm, BOARD_MAIN_Y1, TAB_X1, TAB_Y0)
    add_seg(TAB_X1, TAB_Y0, TAB_X1, TAB_Y1 - rt)
    add_arc(
        TAB_X1,
        TAB_Y1 - rt,
        TAB_X1 - rt + rt * s45,
        TAB_Y1 - rt + rt * s45,
        TAB_X1 - rt,
        TAB_Y1,
    )
    # Tab bottom edge -> tab bottom-left corner -> tab left edge
    add_seg(TAB_X1 - rt, TAB_Y1, TAB_X0 + rt, TAB_Y1)
    add_arc(
        TAB_X0 + rt,
        TAB_Y1,
        TAB_X0 + rt - rt * s45,
        TAB_Y1 - rt + rt * s45,
        TAB_X0,
        TAB_Y1 - rt,
    )
    add_seg(TAB_X0, TAB_Y1 - rt, TAB_X0, TAB_Y0)
    # Bottom-left shelf -> bottom-left main corner -> left edge -> top-left corner
    add_seg(TAB_X0, TAB_Y0, BOARD_X0 + rm, BOARD_MAIN_Y1)
    add_arc(
        BOARD_X0 + rm,
        BOARD_MAIN_Y1,
        BOARD_X0 + rm - rm * s45,
        BOARD_MAIN_Y1 - rm + rm * s45,
        BOARD_X0,
        BOARD_MAIN_Y1 - rm,
    )
    add_seg(BOARD_X0, BOARD_MAIN_Y1 - rm, BOARD_X0, BOARD_Y0 + rm)
    add_arc(
        BOARD_X0,
        BOARD_Y0 + rm,
        BOARD_X0 + rm - rm * s45,
        BOARD_Y0 + rm - rm * s45,
        BOARD_X0 + rm,
        BOARD_Y0,
    )


def _verify_mechanical_geometry(
    board: pcbnew.BOARD, footprints: dict[str, pcbnew.FOOTPRINT]
) -> None:
    """Assert exact Bravo M2-M6 envelope + tab outline, mounting holes, and H701/H702 pads."""
    edges = [
        item for item in board.GetDrawings() if item.GetLayer() == pcbnew.Edge_Cuts
    ]
    assert len(edges) >= 10, f"Expected T-shaped Edge.Cuts outline, got {len(edges)}"
    x0 = min(pcbnew.ToMM(e.GetBoundingBox().GetLeft()) for e in edges)
    y0 = min(pcbnew.ToMM(e.GetBoundingBox().GetTop()) for e in edges)
    x1 = max(pcbnew.ToMM(e.GetBoundingBox().GetRight()) for e in edges)
    y1 = max(pcbnew.ToMM(e.GetBoundingBox().GetBottom()) for e in edges)
    w, h = x1 - x0, y1 - y0
    assert abs(w - 139.70) < 0.25 and abs(h - 104.14) < 0.25, (
        f"Unexpected board dims {w:.2f}x{h:.2f} mm (expected 139.70x104.14 mm)"
    )

    expected_mh = {
        "MH1": (3.81, 3.81),
        "MH2": (135.89, 3.81),
        "MH3": (3.81, 87.63),
        "MH4": (135.89, 87.63),
    }
    for ref, (ex, ey) in expected_mh.items():
        px, py = _pad_center_mm(next(iter(footprints[ref].Pads())))
        assert abs(px - ex) < 0.01 and abs(py - ey) < 0.01, (
            f"{ref} at ({px:.2f},{py:.2f}), expected ({ex},{ey})"
        )

    expected_headers = {
        ("H701", "1"): (6.35, 21.59),
        ("H701", "2"): (8.89, 21.59),
        ("H701", "39"): (6.35, 69.85),
        ("H701", "40"): (8.89, 69.85),
        ("H702", "1"): (130.81, 21.59),
        ("H702", "2"): (133.35, 21.59),
        ("H702", "39"): (130.81, 69.85),
        ("H702", "40"): (133.35, 69.85),
    }
    for (href, pnum), (ex, ey) in expected_headers.items():
        pad = next(p for p in footprints[href].Pads() if p.GetNumber() == pnum)
        px, py = _pad_center_mm(pad)
        assert abs(px - ex) < 0.01 and abs(py - ey) < 0.01, (
            f"{href}.{pnum} at ({px:.2f},{py:.2f}), expected ({ex},{ey})"
        )


def _snap_grid(val: float, step: float = 0.25) -> float:
    return round(val / step) * step


def _add_ep_thermal_vias(
    board: pcbnew.BOARD,
    u1: pcbnew.FOOTPRINT,
    gnd_net: pcbnew.NETINFO_ITEM,
) -> list[tuple[float, float]]:
    """Place 3x3 grid of tented 0.30/0.55 mm thermal/GND vias inside U1 pad 65 EP."""
    ux = pcbnew.ToMM(u1.GetPosition().x)
    uy = pcbnew.ToMM(u1.GetPosition().y)
    placed: list[tuple[float, float]] = []
    for dx in (-1.50, 0.00, 1.50):
        for dy in (-1.50, 0.00, 1.50):
            vx, vy = ux + dx, uy + dy
            tpl.add_via(board, vx, vy, gnd_net, diam=0.55, drill=0.30)
            placed.append((vx, vy))
    return placed


def _fanout_u1(
    board: pcbnew.BOARD,
    u1: pcbnew.FOOTPRINT,
    net_items: dict[str, pcbnew.NETINFO_ITEM],
    ep_vias: list[tuple[float, float]],
) -> tuple[
    dict[tuple[str, str], tuple[int, float, float]],
    list[tuple[int, float, float, float, float, float, int]],
    list[tuple[float, float, int]],
]:
    """Fan out all 64 perimeter pads of QFN-64 U1 onto clean 0.25 mm-grid endpoints.

    Pins 5-6 (HSE_IN / HSE_OUT) exit via short dedicated stubs directly toward Y1
    instead of crossing U1's 11.75 mm fanout ring. Remaining left-edge pins split
    cleanly above (pins 1-4) and below (pins 7-16) the crystal pocket.
    """
    ux = pcbnew.ToMM(u1.GetPosition().x)
    uy = pcbnew.ToMM(u1.GetPosition().y)
    gnd_net = net_items["GND"]

    endpoints: dict[tuple[str, str], tuple[int, float, float]] = {}
    pre_segs: list[tuple[int, float, float, float, float, float, int]] = []
    pre_vias: list[tuple[float, float, int]] = [
        (vx, vy, gnd_net.GetNetCode()) for vx, vy in ep_vias
    ]

    def add_seg(
        layer_idx: int,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        width: float,
        nname: str,
    ) -> None:
        layer_id = pcbnew.B_Cu if layer_idx == 1 else pcbnew.F_Cu
        tpl.add_track(board, layer_id, x0, y0, x1, y1, width, net_items[nname])
        pre_segs.append(
            (layer_idx, x0, y0, x1, y1, width, net_items[nname].GetNetCode())
        )

    pad_map = {p.GetNumber(): p for p in u1.Pads() if p.GetNumber().isdigit()}

    for side_idx, (start_pin, axis, out_dir) in enumerate(
        (
            (1, "y", -1.0),  # Left edge: pins 1..16 top-to-bottom (-X outward)
            (17, "x", 1.0),  # Bottom edge: pins 17..32 left-to-right (+Y outward)
            (33, "y", 1.0),  # Right edge: pins 33..48 bottom-to-top (+X outward)
            (49, "x", -1.0),  # Top edge: pins 49..64 right-to-left (-Y outward)
        )
    ):
        for k in range(16):
            pnum = str(start_pin + k)
            pad = pad_map[pnum]
            nname = pad.GetNetname()
            if not nname:
                continue
            px, py = _pad_center_mm(pad)
            if nname == "GND":
                if axis == "y":
                    tx_ep = ux - 2.50 if out_dir < 0 else ux + 2.50
                    add_seg(0, px, py, tx_ep, py, 0.20, "GND")
                else:
                    ty_ep = uy + 2.50 if out_dir > 0 else uy - 2.50
                    add_seg(0, px, py, px, ty_ep, 0.20, "GND")
                continue

            # Dedicated short F.Cu stubs for Y1 crystal pins (U1.5 HSE_IN, U1.6 HSE_OUT)
            if pnum == "5":
                xm = ux - 5.00
                xt, yt = _snap_grid(ux - 5.75), _snap_grid(uy - 1.75)
                add_seg(0, px, py, xm, py, 0.16, nname)
                add_seg(0, xm, py, xt, yt, 0.16, nname)
                endpoints[("U1", pnum)] = (0, xt, yt)
                continue
            if pnum == "6":
                xm = ux - 5.00
                xt, yt = _snap_grid(ux - 5.75), _snap_grid(uy - 1.00)
                add_seg(0, px, py, xm, py, 0.16, nname)
                add_seg(0, xm, py, xt, yt, 0.16, nname)
                endpoints[("U1", pnum)] = (0, xt, yt)
                continue

            if side_idx == 0:
                idx = k
                lat_origin = uy
            elif side_idx == 1:
                idx = k
                lat_origin = ux
            elif side_idx == 2:
                idx = 15 - k
                lat_origin = uy
            else:
                idx = 15 - k
                lat_origin = ux

            # All splay diagonals end at the exact same radial distance (splay_dist=9.50)
            # from mid_dist=4.75 (dx=4.75 mm) with monotonic 0.75 mm alternating pitch,
            # keeping perpendicular clearance >= 0.154 mm across all 64 QFN-64 pins.
            mid_dist = 4.75
            splay_dist = 9.50
            if side_idx == 0 and idx < 4:
                lat_target = lat_origin + (-5.50 + idx * 0.75)
                layer_out = idx % 2
                tip_dist = 10.50 + (idx // 2) * 0.75
            elif side_idx == 0 and idx >= 6:
                below_rank = idx - 6 if idx < 11 else idx - 7  # 0..8
                lat_target = lat_origin + (0.75 + below_rank * 0.75)
                layer_out = below_rank % 2
                step_rank = min(below_rank // 2, 4 - (below_rank // 2))
                tip_dist = 10.50 + step_rank * 0.75
            else:
                lat_target = lat_origin + (-5.50 + idx * 0.75)
                layer_out = idx % 2
                g = idx // 2
                step_rank = min(g, 7 - g)
                tip_dist = 10.50 + step_rank * 0.75

            w = 0.25 if nname in LOW_CURRENT_RAILS else 0.16
            w_b = 0.25 if nname in LOW_CURRENT_RAILS else 0.20
            if axis == "y":
                xm = ux + out_dir * mid_dist
                xs = ux + out_dir * splay_dist
                xt = ux + out_dir * tip_dist
                add_seg(0, px, py, xm, py, w, nname)
                add_seg(0, xm, py, xs, lat_target, w, nname)
                if layer_out == 0:
                    add_seg(0, xs, lat_target, xt, lat_target, w, nname)
                    endpoints[("U1", pnum)] = (0, xt, lat_target)
                else:
                    tpl.add_via(
                        board,
                        xs,
                        lat_target,
                        net_items[nname],
                        diam=VIA_DIAM,
                        drill=VIA_DRILL,
                    )
                    pre_vias.append((xs, lat_target, net_items[nname].GetNetCode()))
                    add_seg(1, xs, lat_target, xt, lat_target, w_b, nname)
                    endpoints[("U1", pnum)] = (1, xt, lat_target)
            else:
                ym = uy + out_dir * mid_dist
                ys = uy + out_dir * splay_dist
                yt = uy + out_dir * tip_dist
                add_seg(0, px, py, px, ym, w, nname)
                add_seg(0, px, ym, lat_target, ys, w, nname)
                if layer_out == 0:
                    add_seg(0, lat_target, ys, lat_target, yt, w, nname)
                    endpoints[("U1", pnum)] = (0, lat_target, yt)
                else:
                    tpl.add_via(
                        board,
                        lat_target,
                        ys,
                        net_items[nname],
                        diam=VIA_DIAM,
                        drill=VIA_DRILL,
                    )
                    pre_vias.append((lat_target, ys, net_items[nname].GetNetCode()))
                    endpoints[("U1", pnum)] = (1, lat_target, ys)

    return endpoints, pre_segs, pre_vias


def _fanout_ssop28(
    board: pcbnew.BOARD,
    ref: str,
    fp: pcbnew.FOOTPRINT,
    net_items: dict[str, pcbnew.NETINFO_ITEM],
    endpoints: dict[tuple[str, str], tuple[int, float, float]],
    pre_segs: list[tuple[int, float, float, float, float, float, int]],
    pre_vias: list[tuple[float, float, int]],
) -> None:
    """Break out 0.65 mm pitch SSOP-28 pads cleanly onto 1.00 mm spacing."""
    ix = pcbnew.ToMM(fp.GetPosition().x)
    iy = pcbnew.ToMM(fp.GetPosition().y)
    rot = round(fp.GetOrientationDegrees()) % 360
    pad_map = {p.GetNumber(): p for p in fp.Pads() if p.GetNumber().isdigit()}
    for pnum, pad in pad_map.items():
        nname = pad.GetNetname()
        if not nname:
            continue
        pi = int(pnum)
        px, py = _pad_center_mm(pad)
        k = (pi - 1) if pi <= 14 else (28 - pi)
        ncode = net_items[nname].GetNetCode()
        if rot in (0, 180):
            out_dir = 1.0 if px > ix else -1.0
            tan_sign = 1.0 if rot == 0 else -1.0
            xs = _snap_grid(ix + out_dir * 6.25)
            sy = _snap_grid(iy + tan_sign * (-6.50 + k * 1.00))
            # Crisp 0° + 45° fanout: horizontal exit to xm, then 45° diagonal to (xs, sy)
            dy_abs = abs(sy - py)
            min_xm = ix + out_dir * 4.75
            xm_ideal = xs - out_dir * dy_abs
            xm = max(min_xm, xm_ideal) if out_dir > 0 else min(min_xm, xm_ideal)
            xm = round(xm, 3)
            tpl.add_track(board, pcbnew.F_Cu, px, py, xm, py, 0.18, net_items[nname])
            pre_segs.append((0, px, py, xm, py, 0.18, ncode))
            if math.hypot(xs - xm, sy - py) > 1e-4:
                tpl.add_track(
                    board, pcbnew.F_Cu, xm, py, xs, sy, 0.18, net_items[nname]
                )
                pre_segs.append((0, xm, py, xs, sy, 0.18, ncode))
            if k % 2 == 0:
                tx = _snap_grid(ix + out_dir * 7.00)
                tpl.add_track(
                    board, pcbnew.F_Cu, xs, sy, tx, sy, 0.18, net_items[nname]
                )
                pre_segs.append((0, xs, sy, tx, sy, 0.18, ncode))
                endpoints[(ref, pnum)] = (0, tx, sy)
            else:
                tpl.add_via(
                    board, xs, sy, net_items[nname], diam=VIA_DIAM, drill=VIA_DRILL
                )
                pre_vias.append((xs, sy, ncode))
                endpoints[(ref, pnum)] = (1, xs, sy)
        else:
            out_dir = 1.0 if py > iy else -1.0
            tan_sign = 1.0 if rot == 90 else -1.0
            ym = _snap_grid(iy + out_dir * 4.75)
            sx = _snap_grid(ix + tan_sign * (-6.50 + k * 1.00))
            tpl.add_track(board, pcbnew.F_Cu, px, py, px, ym, 0.18, net_items[nname])
            pre_segs.append((0, px, py, px, ym, 0.18, ncode))
            if k % 2 == 0:
                ty = _snap_grid(iy + out_dir * 8.25)
                tpl.add_track(
                    board, pcbnew.F_Cu, px, ym, sx, ty, 0.18, net_items[nname]
                )
                pre_segs.append((0, px, ym, sx, ty, 0.18, ncode))
                endpoints[(ref, pnum)] = (0, sx, ty)
            else:
                vy = _snap_grid(iy + out_dir * 6.25)
                ty = _snap_grid(iy + out_dir * 8.50)
                tpl.add_track(
                    board, pcbnew.F_Cu, px, ym, sx, vy, 0.18, net_items[nname]
                )
                pre_segs.append((0, px, ym, sx, vy, 0.18, ncode))
                tpl.add_via(
                    board, sx, vy, net_items[nname], diam=VIA_DIAM, drill=VIA_DRILL
                )
                pre_vias.append((sx, vy, ncode))
                tpl.add_track(
                    board, pcbnew.B_Cu, sx, vy, sx, ty, 0.20, net_items[nname]
                )
                pre_segs.append((1, sx, vy, sx, ty, 0.20, ncode))
                endpoints[(ref, pnum)] = (1, sx, ty)


def _fanout_sot23_like(
    board: pcbnew.BOARD,
    ref: str,
    fp: pcbnew.FOOTPRINT,
    net_items: dict[str, pcbnew.NETINFO_ITEM],
    endpoints: dict[tuple[str, str], tuple[int, float, float]],
    pre_segs: list[tuple[int, float, float, float, float, float, int]],
) -> None:
    """Spread fine-pitch SOT-23-5/6 (U2/U5) pads outward onto >= 1.50 mm spaced F.Cu tips."""
    cx = pcbnew.ToMM(fp.GetPosition().x)
    cy = pcbnew.ToMM(fp.GetPosition().y)
    for pad in fp.Pads():
        nname = pad.GetNetname()
        if not nname or nname == "GND":
            continue
        px, py = _pad_center_mm(pad)
        dx = -1.0 if px < cx else 1.0
        dy_rel = py - cy
        ty = _snap_grid(
            cy + (-1.50 if dy_rel < -0.3 else (1.50 if dy_rel > 0.3 else 0.0))
        )
        tx = _snap_grid(cx + dx * 2.75)
        w = 0.25 if (nname in LOW_CURRENT_RAILS or nname in TRUNK_NETS) else 0.16
        min_xm = cx + dx * 1.75
        xm_ideal = tx - dx * abs(ty - py)
        xm = round(max(min_xm, xm_ideal) if dx > 0 else min(min_xm, xm_ideal), 3)
        if math.hypot(xm - px, 0.0) > 1e-4:
            tpl.add_track(board, pcbnew.F_Cu, px, py, xm, py, w, net_items[nname])
            pre_segs.append((0, px, py, xm, py, w, net_items[nname].GetNetCode()))
        if math.hypot(tx - xm, ty - py) > 1e-4:
            tpl.add_track(board, pcbnew.F_Cu, xm, py, tx, ty, w, net_items[nname])
            pre_segs.append((0, xm, py, tx, ty, w, net_items[nname].GetNetCode()))
        endpoints[(ref, pad.GetNumber())] = (0, tx, ty)


def _fanout_sot583(
    board: pcbnew.BOARD,
    ref: str,
    fp: pcbnew.FOOTPRINT,
    net_items: dict[str, pcbnew.NETINFO_ITEM],
    endpoints: dict[tuple[str, str], tuple[int, float, float]],
    pre_segs: list[tuple[int, float, float, float, float, float, int]],
) -> None:
    """Break out 0.50 mm pitch SOT-583-8 (U7/U9 TPS2116DRLR) pads outward onto 1.50 mm Y spacing."""
    splay_y = {
        "1": -2.25,
        "2": -0.75,
        "3": 0.75,
        "4": 2.25,
        "8": -2.25,
        "7": -0.75,
        "6": 0.75,
        "5": 2.25,
    }
    cx = pcbnew.ToMM(fp.GetPosition().x)
    cy = pcbnew.ToMM(fp.GetPosition().y)
    for pad in fp.Pads():
        pnum = pad.GetNumber()
        nname = pad.GetNetname()
        if not nname or pnum not in splay_y:
            continue
        px, py = _pad_center_mm(pad)
        out_dir = -1.0 if pnum in ("1", "2", "3", "4") else 1.0
        tx = _snap_grid(cx + out_dir * 2.75)
        ty = _snap_grid(cy + splay_y[pnum])
        w = 0.25 if nname in TRUNK_NETS else 0.16
        min_xm = cx + out_dir * 1.05
        xm_ideal = tx - out_dir * abs(ty - py)
        xm = round(max(min_xm, xm_ideal) if out_dir > 0 else min(min_xm, xm_ideal), 3)
        ncode = net_items[nname].GetNetCode()
        if math.hypot(xm - px, 0.0) > 1e-4:
            tpl.add_track(board, pcbnew.F_Cu, px, py, xm, py, w, net_items[nname])
            pre_segs.append((0, px, py, xm, py, w, ncode))
        if math.hypot(tx - xm, ty - py) > 1e-4:
            tpl.add_track(board, pcbnew.F_Cu, xm, py, tx, ty, w, net_items[nname])
            pre_segs.append((0, xm, py, tx, ty, w, ncode))
        endpoints[(ref, pnum)] = (0, tx, ty)


def _fanout_j2_usbc(
    board: pcbnew.BOARD,
    j2: pcbnew.FOOTPRINT,
    net_items: dict[str, pcbnew.NETINFO_ITEM],
    endpoints: dict[tuple[str, str], tuple[int, float, float]],
    pre_segs: list[tuple[int, float, float, float, float, float, int]],
    pre_vias: list[tuple[float, float, int]],
) -> None:
    """Connect J2 dual-side VBUS/DP/DM/GND/CC pads cleanly without shorting 0.50 mm pins."""
    pads: dict[str, list[pcbnew.PAD]] = {}
    for p in j2.Pads():
        pads.setdefault(p.GetNumber(), []).append(p)
    jx = pcbnew.ToMM(j2.GetPosition().x)
    jy = pcbnew.ToMM(j2.GetPosition().y)
    pad_y = jy + 3.745

    def seg(
        layer_idx: int, x0: float, y0: float, x1: float, y1: float, w: float, nname: str
    ) -> None:
        lid = pcbnew.B_Cu if layer_idx == 1 else pcbnew.F_Cu
        tpl.add_track(board, lid, x0, y0, x1, y1, w, net_items[nname])
        pre_segs.append((layer_idx, x0, y0, x1, y1, w, net_items[nname].GetNetCode()))

    a6 = _pad_center_mm(pads["A6"][0])
    b6 = _pad_center_mm(pads["B6"][0])
    a7 = _pad_center_mm(pads["A7"][0])
    b7 = _pad_center_mm(pads["B7"][0])

    dp_y = pad_y + 3.20
    b6_x = _snap_grid(jx - 1.00)
    a6_x = _snap_grid(jx + 0.25)
    seg(0, b6[0], b6[1], b6_x, pad_y + 1.20, 0.16, "USB_DP")
    seg(0, b6_x, pad_y + 1.20, b6_x, dp_y, 0.16, "USB_DP")
    seg(0, a6[0], a6[1], a6_x, pad_y + 1.20, 0.16, "USB_DP")
    seg(0, a6_x, pad_y + 1.20, a6_x, dp_y, 0.16, "USB_DP")
    seg(0, b6_x, dp_y, a6_x, dp_y, 0.18, "USB_DP")
    dp_out = (_snap_grid(jx - 1.00), _snap_grid(pad_y + 3.75))
    seg(0, b6_x, dp_y, dp_out[0], dp_out[1], 0.18, "USB_DP")
    endpoints[("J2", "A6")] = (0, dp_out[0], dp_out[1])
    endpoints[("J2", "B6")] = (0, dp_out[0], dp_out[1])

    dm_v1 = (_snap_grid(b7[0]), _snap_grid(pad_y + 2.00))
    dm_v2 = (_snap_grid(a7[0]), _snap_grid(pad_y + 1.20))
    seg(0, b7[0], b7[1], dm_v1[0], dm_v1[1], 0.16, "USB_DM")
    tpl.add_via(
        board, dm_v1[0], dm_v1[1], net_items["USB_DM"], diam=VIA_DIAM, drill=VIA_DRILL
    )
    pre_vias.append((dm_v1[0], dm_v1[1], net_items["USB_DM"].GetNetCode()))
    seg(0, a7[0], a7[1], dm_v2[0], dm_v2[1], 0.16, "USB_DM")
    tpl.add_via(
        board, dm_v2[0], dm_v2[1], net_items["USB_DM"], diam=VIA_DIAM, drill=VIA_DRILL
    )
    pre_vias.append((dm_v2[0], dm_v2[1], net_items["USB_DM"].GetNetCode()))
    seg(1, dm_v1[0], dm_v1[1], dm_v2[0], dm_v2[1], 0.18, "USB_DM")
    dm_out = (_snap_grid(jx + 0.75), _snap_grid(pad_y + 3.75))
    seg(1, dm_v1[0], dm_v1[1], dm_out[0], dm_out[1], 0.18, "USB_DM")
    endpoints[("J2", "A7")] = (1, dm_out[0], dm_out[1])
    endpoints[("J2", "B7")] = (1, dm_out[0], dm_out[1])

    # A5 (CC1) exits cleanly north (y=6.50, well clear of J2 pads at y=7.545) toward R2's top route
    a5_x, a5_y = _pad_center_mm(pads["A5"][0])
    a5_out = (_snap_grid(a5_x), _snap_grid(pad_y - 1.00))
    seg(0, a5_x, a5_y, a5_out[0], a5_out[1], 0.18, pads["A5"][0].GetNetname())
    endpoints[("J2", "A5")] = (0, a5_out[0], a5_out[1])

    b5_x, b5_y = _pad_center_mm(pads["B5"][0])
    b5_ox, b5_oy = _snap_grid(jx - 1.75), _snap_grid(pad_y + 2.75)
    b5_mid_y = pad_y + 1.25
    seg(0, b5_x, b5_y, b5_x, b5_mid_y, 0.18, pads["B5"][0].GetNetname())
    seg(0, b5_x, b5_mid_y, b5_ox, b5_oy, 0.18, pads["B5"][0].GetNetname())
    endpoints[("J2", "B5")] = (0, b5_ox, b5_oy)

    for pn in ("A4", "B4", "A9", "B9"):
        for p in pads.get(pn, []):
            px, py = _pad_center_mm(p)
            vy = pad_y + 1.80
            seg(0, px, py, px, vy, 0.45, "VBUS")
    # Drop VBUS vias at y = pad_y + 2.75 (well clear of A1/A12 GND pads at y = 7.545),
    # then bridge across on B.Cu behind USB_DM at y = 7.75 (B.Cu only, clear of F.Cu pads).
    lv = (_snap_grid(jx - 2.75), _snap_grid(pad_y + 2.75))
    rv = (_snap_grid(jx + 2.75), _snap_grid(pad_y + 2.75))
    bus_y = _snap_grid(pad_y + 0.25)
    for vpt, xmatch in ((lv, -2.4), (rv, 2.4)):
        seg(0, jx + xmatch, pad_y + 1.80, vpt[0], vpt[1], 0.60, "VBUS")
        tpl.add_via(
            board,
            vpt[0],
            vpt[1],
            net_items["VBUS"],
            diam=TRUNK_VIA_DIAM,
            drill=TRUNK_VIA_DRILL,
        )
        pre_vias.append((vpt[0], vpt[1], net_items["VBUS"].GetNetCode()))
    # Clean single 45°-mitered B.Cu VBUS bridge between left and right VBUS vias
    ch = 0.50
    seg(1, lv[0], lv[1], lv[0], bus_y + ch, TRUNK_WIDTH, "VBUS")
    seg(1, lv[0], bus_y + ch, lv[0] + ch, bus_y, TRUNK_WIDTH, "VBUS")
    seg(1, lv[0] + ch, bus_y, rv[0] - ch, bus_y, TRUNK_WIDTH, "VBUS")
    seg(1, rv[0] - ch, bus_y, rv[0], bus_y + ch, TRUNK_WIDTH, "VBUS")
    seg(1, rv[0], bus_y + ch, rv[0], rv[1], TRUNK_WIDTH, "VBUS")
    # lv and rv are already bridged on B.Cu with vias to F.Cu; expose lv on F.Cu to the trunk router
    for pn in ("A4", "B4", "A9", "B9"):
        endpoints[("J2", pn)] = (0, lv[0], lv[1])


def _manhattan_route(
    router: tpl.GridRouter,
    starts: list[tuple[int, int, int]],
    targets: set[tuple[int, int, int]],
    net_code: int,
    *,
    via_cost: float = 6.0,
    max_expansions: int = 150000,
    heur_weight: float = 1.25,
) -> list[tuple[int, int, int]] | None:
    """2-layer A* with F.Cu-horizontal / B.Cu-vertical Manhattan bias for hard-fixed nets."""
    reverse = len(targets) < len(starts)
    s_list = list(targets) if reverse else starts
    t_set = set(starts) if reverse else targets
    t_coords = list(t_set)

    def heuristic(gx: int, gy: int) -> float:
        best = 1e9
        for _, tx, ty in t_coords:
            dx, dy = abs(gx - tx), abs(gy - ty)
            d = max(dx, dy) + 0.414 * min(dx, dy)
            best = min(best, d)
        return best

    pq: list[tuple[float, float, int, int, int, int]] = []
    best_g: dict[tuple[int, int, int], float] = {}
    parent: dict[tuple[int, int, int], tuple[int, int, int] | None] = {}
    for s in s_list:
        best_g[s] = 0.0
        parent[s] = None
        heapq.heappush(pq, (heuristic(s[1], s[2]), 0.0, s[0], s[1], s[2], -1))

    dirs = (
        (1, 0, 1.0),
        (-1, 0, 1.0),
        (0, 1, 1.0),
        (0, -1, 1.0),
        (1, 1, 1.414),
        (1, -1, 1.414),
        (-1, 1, 1.414),
        (-1, -1, 1.414),
    )
    expansions = 0
    is_pass = router.is_passable
    can_via = router.can_place_via
    tht_grid = router.tht_pad_grid

    while pq and expansions < max_expansions:
        _, cg, cl, cx, cy, cdir = heapq.heappop(pq)
        state = (cl, cx, cy)
        if cg > best_g.get(state, 1e18):
            continue
        if state in t_set:
            path: list[tuple[int, int, int]] = []
            cur: tuple[int, int, int] | None = state
            while cur is not None:
                path.append(cur)
                cur = parent[cur]
            if not reverse:
                path.reverse()
            return path
        expansions += 1

        for d_i, (dx, dy, step_cost) in enumerate(dirs):
            nx_i, ny_i = cx + dx, cy + dy
            nstate = (cl, nx_i, ny_i)
            if nstate not in t_set and not is_pass(cl, nx_i, ny_i, net_code):
                continue
            if (
                dx != 0
                and dy != 0
                and (
                    (
                        (cl, cx + dx, cy) not in t_set
                        and not is_pass(cl, cx + dx, cy, net_code)
                    )
                    or (
                        (cl, cx, cy + dy) not in t_set
                        and not is_pass(cl, cx, cy + dy, net_code)
                    )
                )
            ):
                continue
            bend = 0.25 if (cdir != -1 and cdir != d_i) else 0.0
            manh = (0.28 if dy != 0 else 0.0) if cl == 0 else (0.28 if dx != 0 else 0.0)
            ng = cg + step_cost + bend + manh
            if ng < best_g.get(nstate, 1e18):
                best_g[nstate] = ng
                parent[nstate] = state
                heapq.heappush(
                    pq,
                    (ng + heur_weight * heuristic(nx_i, ny_i), ng, cl, nx_i, ny_i, d_i),
                )

        nl = 1 - cl
        vstate = (nl, cx, cy)
        is_tht_pad = tht_grid.get((cx, cy)) == net_code
        if is_tht_pad and (vstate in t_set or is_pass(nl, cx, cy, net_code)):
            if cg < best_g.get(vstate, 1e18):
                best_g[vstate] = cg
                parent[vstate] = state
                heapq.heappush(
                    pq, (cg + heur_weight * heuristic(cx, cy), cg, nl, cx, cy, -1)
                )
        elif can_via(cx, cy, net_code) and (
            vstate in t_set or is_pass(nl, cx, cy, net_code)
        ):
            ng = cg + via_cost
            if ng < best_g.get(vstate, 1e18):
                best_g[vstate] = ng
                parent[vstate] = state
                heapq.heappush(
                    pq, (ng + heur_weight * heuristic(cx, cy), ng, nl, cx, cy, -1)
                )

    return None


class _PathFinderRouter:
    """Negotiated-congestion 4-connected 2-layer A* router (PathFinder)."""

    def __init__(self, router: tpl.GridRouter) -> None:
        self.router = router
        self.nx = router.nx
        self.ny = router.ny
        size = self.nx * self.ny
        self.track_blk = [[0] * size, [0] * size]
        self.via_blk = [0] * size
        self.hist_track = [[0.0] * size, [0.0] * size]
        self.hist_via = [0.0] * size
        # Per-net routing state
        self.net_paths: dict[str, list[list[tuple[int, int, int]]]] = {}
        self.net_end_snaps: dict[str, list[tuple[int, float, float, float, float]]] = {}
        self.net_track_cells: dict[str, tuple[set[int], set[int]]] = {}
        self.net_via_cells: dict[str, set[int]] = {}
        self.net_track_cov: dict[str, tuple[set[int], set[int]]] = {}
        self.net_via_cov: dict[str, set[int]] = {}

    def _rip_up(self, net_name: str) -> None:
        cov = self.net_track_cov.pop(net_name, None)
        if cov is not None:
            for lyr in (0, 1):
                arr = self.track_blk[lyr]
                for idx in cov[lyr]:
                    arr[idx] -= 1
        vcov = self.net_via_cov.pop(net_name, None)
        if vcov is not None:
            varr = self.via_blk
            for idx in vcov:
                varr[idx] -= 1
        self.net_paths.pop(net_name, None)
        self.net_end_snaps.pop(net_name, None)
        self.net_track_cells.pop(net_name, None)
        self.net_via_cells.pop(net_name, None)

    def _commit_net(
        self,
        net_name: str,
        paths: list[list[tuple[int, int, int]]],
        end_snaps: list[tuple[int, float, float, float, float]],
        tht_net_code: int,
    ) -> None:
        nx, ny = self.nx, self.ny
        tht_grid = self.router.tht_pad_grid
        t_cells: tuple[set[int], set[int]] = (set(), set())
        v_cells: set[int] = set()
        for path in paths:
            for i, (lyr, gx, gy) in enumerate(path):
                t_cells[lyr].add(gy * nx + gx)
                if (
                    i > 0
                    and path[i - 1][0] != lyr
                    and tht_grid.get((gx, gy)) != tht_net_code
                ):
                    v_cells.add(gy * nx + gx)

        t_cov: tuple[set[int], set[int]] = (set(), set())
        v_cov: set[int] = set()

        for lyr in (0, 1):
            for idx in t_cells[lyr]:
                gx = idx % nx
                gy = idx // nx
                for dx, dy in PF_TRACK_OFFSETS:
                    nx_i, ny_i = gx + dx, gy + dy
                    if 0 <= nx_i < nx and 0 <= ny_i < ny:
                        t_cov[lyr].add(ny_i * nx + nx_i)
                for dx, dy in PF_TV_OFFSETS:
                    nx_i, ny_i = gx + dx, gy + dy
                    if 0 <= nx_i < nx and 0 <= ny_i < ny:
                        v_cov.add(ny_i * nx + nx_i)

        for idx in v_cells:
            gx = idx % nx
            gy = idx // nx
            for dx, dy in PF_TV_OFFSETS:
                nx_i, ny_i = gx + dx, gy + dy
                if 0 <= nx_i < nx and 0 <= ny_i < ny:
                    nidx = ny_i * nx + nx_i
                    t_cov[0].add(nidx)
                    t_cov[1].add(nidx)
            for dx, dy in PF_VV_OFFSETS:
                nx_i, ny_i = gx + dx, gy + dy
                if 0 <= nx_i < nx and 0 <= ny_i < ny:
                    v_cov.add(ny_i * nx + nx_i)

        for lyr in (0, 1):
            arr = self.track_blk[lyr]
            for idx in t_cov[lyr]:
                arr[idx] += 1
        varr = self.via_blk
        for idx in v_cov:
            varr[idx] += 1

        self.net_paths[net_name] = paths
        self.net_end_snaps[net_name] = end_snaps
        self.net_track_cells[net_name] = t_cells
        self.net_via_cells[net_name] = v_cells
        self.net_track_cov[net_name] = t_cov
        self.net_via_cov[net_name] = v_cov

    def _astar_4conn(
        self,
        starts: list[tuple[int, int, int]],
        targets: set[tuple[int, int, int]],
        net_code: int,
        p_fac: float,
        *,
        via_cost: float = 6.0,
        max_expansions: int = 200000,
        heur_weight: float = 1.20,
        strict_clean: bool = False,
    ) -> list[tuple[int, int, int]] | None:
        reverse = len(targets) < len(starts)
        s_list = list(targets) if reverse else starts
        t_set = set(starts) if reverse else targets
        t_coords = list(t_set)

        nx = self.nx
        is_pass = self.router.is_passable
        can_via = self.router.can_place_via
        tht_grid = self.router.tht_pad_grid
        track_blk = self.track_blk
        via_blk = self.via_blk
        hist_track = self.hist_track
        hist_via = self.hist_via

        def heuristic(gx: int, gy: int) -> float:
            best = 1e9
            for _, tx, ty in t_coords:
                d = abs(gx - tx) + abs(gy - ty)
                best = min(best, d)
            return best

        pq: list[tuple[float, float, int, int, int, int]] = []
        best_g: dict[tuple[int, int, int], float] = {}
        parent: dict[tuple[int, int, int], tuple[int, int, int] | None] = {}
        for s in s_list:
            best_g[s] = 0.0
            parent[s] = None
            heapq.heappush(pq, (heuristic(s[1], s[2]), 0.0, s[0], s[1], s[2], -1))

        dirs = ((1, 0), (-1, 0), (0, 1), (0, -1))
        expansions = 0

        while pq and expansions < max_expansions:
            _, cg, cl, cx, cy, cdir = heapq.heappop(pq)
            state = (cl, cx, cy)
            if cg > best_g.get(state, 1e18):
                continue
            if state in t_set:
                path: list[tuple[int, int, int]] = []
                cur: tuple[int, int, int] | None = state
                while cur is not None:
                    path.append(cur)
                    cur = parent[cur]
                if not reverse:
                    path.reverse()
                return path
            expansions += 1

            tb_l = track_blk[cl]
            ht_l = hist_track[cl]
            for d_i, (dx, dy) in enumerate(dirs):
                nx_i, ny_i = cx + dx, cy + dy
                nstate = (cl, nx_i, ny_i)
                if nstate not in t_set and not is_pass(cl, nx_i, ny_i, net_code):
                    continue
                nidx = ny_i * nx + nx_i
                cnt = tb_l[nidx]
                if strict_clean and cnt > 0:
                    continue
                bend_w = 1.00 if strict_clean else 0.20
                bend = bend_w if (cdir != -1 and cdir != d_i) else 0.0
                manh = (
                    (0.25 if dy != 0 else 0.0)
                    if cl == 0
                    else (0.25 if dx != 0 else 0.0)
                )
                h_pen = 0.0 if strict_clean else ht_l[nidx]
                cong = (
                    (1.0 + h_pen) * (1.0 + p_fac * cnt) - 1.0 if (cnt or h_pen) else 0.0
                )
                ng = cg + 1.0 + bend + manh + cong
                if ng < best_g.get(nstate, 1e18):
                    best_g[nstate] = ng
                    parent[nstate] = state
                    heapq.heappush(
                        pq,
                        (
                            ng + heur_weight * heuristic(nx_i, ny_i),
                            ng,
                            cl,
                            nx_i,
                            ny_i,
                            d_i,
                        ),
                    )

            nl = 1 - cl
            vstate = (nl, cx, cy)
            is_tht = tht_grid.get((cx, cy)) == net_code
            if is_tht and (vstate in t_set or is_pass(nl, cx, cy, net_code)):
                if cg < best_g.get(vstate, 1e18):
                    best_g[vstate] = cg
                    parent[vstate] = state
                    heapq.heappush(
                        pq, (cg + heur_weight * heuristic(cx, cy), cg, nl, cx, cy, -1)
                    )
            elif can_via(cx, cy, net_code) and (
                vstate in t_set or is_pass(nl, cx, cy, net_code)
            ):
                vidx = cy * nx + cx
                vcnt = via_blk[vidx]
                if strict_clean and vcnt > 0:
                    continue
                vh = 0.0 if strict_clean else hist_via[vidx]
                vcong = (1.0 + vh) * (1.0 + p_fac * vcnt) - 1.0 if (vcnt or vh) else 0.0
                ng = cg + via_cost + vcong
                if ng < best_g.get(vstate, 1e18):
                    best_g[vstate] = ng
                    parent[vstate] = state
                    heapq.heappush(
                        pq, (ng + heur_weight * heuristic(cx, cy), ng, nl, cx, cy, -1)
                    )

        return None

    def route_single_net(
        self,
        net_name: str,
        net_code: int,
        pts: list[tuple[int | None, float, float]],
        base_tree: list[tuple[int, int, int]],
        base_coords: list[tuple[float, float]],
        p_fac: float,
        *,
        strict_clean: bool = False,
    ) -> str | None:
        self._rip_up(net_name)
        tree_cells = list(base_tree)
        connected_coords = list(base_coords)
        if not connected_coords:
            l0, x0, y0 = pts[0]
            gx0, gy0 = self.router.to_grid(x0, y0)
            for ly in (0, 1) if l0 is None else (l0,):
                tree_cells.append((ly, gx0, gy0))
            connected_coords.append((x0, y0))
            remaining = list(pts[1:])
        else:
            remaining = list(pts)

        paths: list[list[tuple[int, int, int]]] = []
        end_snaps: list[tuple[int, float, float, float, float]] = []
        if not base_coords:
            l0, x0, y0 = pts[0]
            gx0, gy0 = self.router.to_grid(x0, y0)
            sx_mm, sy_mm = self.router.to_mm(gx0, gy0)
            if math.hypot(x0 - sx_mm, y0 - sy_mm) > 0.02:
                end_snaps.append((0 if l0 is None else l0, sx_mm, sy_mm, x0, y0))

        while remaining:
            best_i = 0
            best_d = 1e18
            for idx, (_, rx, ry) in enumerate(remaining):
                d = min(math.hypot(rx - cx, ry - cy) for cx, cy in connected_coords)
                if d < best_d:
                    best_d = d
                    best_i = idx
            tl, tx, ty = remaining.pop(best_i)
            tgx, tgy = self.router.to_grid(tx, ty)
            targets = {(ly, tgx, tgy) for ly in ((0, 1) if tl is None else (tl,))}
            open_starts = [
                s
                for s in tree_cells
                if self.router.is_passable(s[0], s[1], s[2], net_code)
            ]
            open_targets = {
                t
                for t in targets
                if self.router.is_passable(t[0], t[1], t[2], net_code)
            }
            if not open_starts or not open_targets:
                return (
                    f"{net_name} blocked before PathFinder A*: "
                    f"starts={len(open_starts)}/{len(tree_cells)} "
                    f"targets={len(open_targets)}/{len(targets)} at ({tx:.2f},{ty:.2f})"
                )

            path = self._astar_4conn(
                open_starts,
                open_targets,
                net_code,
                p_fac,
                strict_clean=strict_clean,
                max_expansions=60000 if strict_clean else 200000,
            )
            if path is None:
                return f"{net_name} PathFinder A* failed -> ({tx:.2f},{ty:.2f})"
            paths.append(path)
            el, exg, eyg = path[-1]
            ex_mm, ey_mm = self.router.to_mm(exg, eyg)
            if math.hypot(tx - ex_mm, ty - ey_mm) > 0.02:
                end_snaps.append((el, ex_mm, ey_mm, tx, ty))
            tree_cells.extend(path)
            connected_coords.append((tx, ty))

        self._commit_net(net_name, paths, end_snaps, net_code)
        return None

    def find_overloaded_nets(self) -> tuple[list[str], int]:
        overloaded: list[str] = []
        total_ov = 0
        for net_name, (tc0, tc1) in self.net_track_cells.items():
            ov = 0
            tb0, tb1 = self.track_blk[0], self.track_blk[1]
            for idx in tc0:
                if tb0[idx] > 1:
                    ov += 1
            for idx in tc1:
                if tb1[idx] > 1:
                    ov += 1
            vb = self.via_blk
            for idx in self.net_via_cells[net_name]:
                if vb[idx] > 1:
                    ov += 1
            if ov > 0:
                overloaded.append(net_name)
                total_ov += ov
        return overloaded, total_ov

    def update_history(self, h_inc: float = 1.0) -> None:
        tb0, tb1 = self.track_blk[0], self.track_blk[1]
        ht0, ht1 = self.hist_track[0], self.hist_track[1]
        vb = self.via_blk
        hv = self.hist_via
        bumped_t0: set[int] = set()
        bumped_t1: set[int] = set()
        bumped_v: set[int] = set()
        for net_name, (tc0, tc1) in self.net_track_cells.items():
            for idx in tc0:
                if tb0[idx] > 1 and idx not in bumped_t0:
                    ht0[idx] += h_inc
                    bumped_t0.add(idx)
            for idx in tc1:
                if tb1[idx] > 1 and idx not in bumped_t1:
                    ht1[idx] += h_inc
                    bumped_t1.add(idx)
            for idx in self.net_via_cells[net_name]:
                if vb[idx] > 1 and idx not in bumped_v:
                    hv[idx] += h_inc
                    bumped_v.add(idx)


def _prune_dangling_gnd_tracks(board: pcbnew.BOARD, gnd_code: int) -> int:
    """Iteratively remove dead-end GND track tails whose free end has no pad/via/T-junction."""
    anchors: list[tuple[set[int], float, float, float, float]] = []
    gnd_tracks: list[tuple[pcbnew.PCB_TRACK, int, float, float, float, float]] = []
    for trk in list(board.GetTracks()):
        if trk.GetNetCode() != gnd_code:
            continue
        if isinstance(trk, pcbnew.PCB_VIA):
            p = trk.GetPosition()
            vx, vy = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
            r = pcbnew.ToMM(trk.GetWidth(pcbnew.F_Cu)) * 0.5 + 0.05
            anchors.append(({pcbnew.F_Cu, pcbnew.B_Cu}, vx - r, vy - r, vx + r, vy + r))
        else:
            st, en = trk.GetStart(), trk.GetEnd()
            gnd_tracks.append(
                (
                    trk,
                    trk.GetLayer(),
                    round(pcbnew.ToMM(st.x), 3),
                    round(pcbnew.ToMM(st.y), 3),
                    round(pcbnew.ToMM(en.x), 3),
                    round(pcbnew.ToMM(en.y), 3),
                )
            )
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetCode() != gnd_code:
                continue
            bb = pad.GetBoundingBox()
            lyrs = (
                {pcbnew.F_Cu, pcbnew.B_Cu}
                if pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH
                else {pad.GetLayer()}
            )
            anchors.append(
                (
                    lyrs,
                    pcbnew.ToMM(bb.GetLeft()) - 0.05,
                    pcbnew.ToMM(bb.GetTop()) - 0.05,
                    pcbnew.ToMM(bb.GetRight()) + 0.05,
                    pcbnew.ToMM(bb.GetBottom()) + 0.05,
                )
            )

    def _pt_seg_d2(
        px: float, py: float, ax: float, ay: float, bx: float, by: float
    ) -> float:
        vx, vy = bx - ax, by - ay
        l2 = vx * vx + vy * vy
        if l2 < 1e-12:
            return (px - ax) ** 2 + (py - ay) ** 2
        t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / l2))
        dx, dy = px - (ax + t * vx), py - (ay + t * vy)
        return dx * dx + dy * dy

    def _is_anchored(lyr: int, x: float, y: float, skip_idx: int) -> bool:
        for lyrs, x0, y0, x1, y1 in anchors:
            if lyr in lyrs and x0 <= x <= x1 and y0 <= y <= y1:
                return True
        for oi in active:
            if oi == skip_idx:
                continue
            _, olyr, ox0, oy0, ox1, oy1 = gnd_tracks[oi]
            if olyr == lyr and _pt_seg_d2(x, y, ox0, oy0, ox1, oy1) < 0.05 * 0.05:
                return True
        return False

    active = set(range(len(gnd_tracks)))
    pruned = 0
    while True:
        to_drop = [
            si
            for si in list(active)
            if not _is_anchored(
                gnd_tracks[si][1], gnd_tracks[si][2], gnd_tracks[si][3], si
            )
            or not _is_anchored(
                gnd_tracks[si][1], gnd_tracks[si][4], gnd_tracks[si][5], si
            )
        ]
        if not to_drop:
            break
        for si in to_drop:
            active.remove(si)
            board.Remove(gnd_tracks[si][0])
            pruned += 1
    return pruned


def _pour_gnd_zones(
    board: pcbnew.BOARD,
    gnd_net: pcbnew.NETINFO_ITEM,
    ldo_5v_net: pcbnew.NETINFO_ITEM,
    router: tpl.GridRouter,
    edge_clearance: float = EDGE_CLEARANCE,
    clearance: float = CLEARANCE,
) -> None:
    """Add U3 LDO_5V thermal heatsink pour, F.Cu/B.Cu GND pours, and void stitching."""
    ec = edge_clearance
    cm = MAIN_CORNER_R + ec * 0.5
    ct = TAB_CORNER_R + ec * 0.5
    poly = (
        (BOARD_X0 + cm, BOARD_Y0 + ec),
        (BOARD_X1 - cm, BOARD_Y0 + ec),
        (BOARD_X1 - ec, BOARD_Y0 + cm),
        (BOARD_X1 - ec, BOARD_MAIN_Y1 - cm),
        (BOARD_X1 - cm, BOARD_MAIN_Y1 - ec),
        (TAB_X1 - ec, BOARD_MAIN_Y1 - ec),
        (TAB_X1 - ec, TAB_Y1 - ct),
        (TAB_X1 - ct, TAB_Y1 - ec),
        (TAB_X0 + ct, TAB_Y1 - ec),
        (TAB_X0 + ec, TAB_Y1 - ct),
        (TAB_X0 + ec, BOARD_MAIN_Y1 - ec),
        (BOARD_X0 + cm, BOARD_MAIN_Y1 - ec),
        (BOARD_X0 + ec, BOARD_MAIN_Y1 - cm),
        (BOARD_X0 + ec, BOARD_Y0 + cm),
    )

    # 1. Dual-sided LDO_5V thermal heatsink pour around U3 (LDL1117S50R tab Pin 2)
    hx0, hy0, hx1, hy1 = U3_HEATSINK_RECT_MM
    hs_poly = ((hx0, hy0), (hx1, hy0), (hx1, hy1), (hx0, hy1))
    hs_zones: list[pcbnew.ZONE] = []
    for layer_id in (pcbnew.F_Cu, pcbnew.B_Cu):
        hz = pcbnew.ZONE(board)
        hz.SetLayer(layer_id)
        hz.SetNet(ldo_5v_net)
        hz.SetAssignedPriority(1)
        hz.SetLocalClearance(pcbnew.FromMM(0.20))
        hz.SetMinThickness(pcbnew.FromMM(0.25))
        hz.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        if hasattr(pcbnew, "ISLAND_REMOVAL_MODE_ALWAYS"):
            hz.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        outline = hz.Outline()
        outline.NewOutline()
        for px, py in hs_poly:
            outline.Append(pcbnew.VECTOR2I(pcbnew.FromMM(px), pcbnew.FromMM(py)))
        board.Add(hz)
        hs_zones.append(hz)

    # 2. Board-wide F.Cu / B.Cu GND zones (start with NEVER to discover fillable voids)
    gnd_zones: list[pcbnew.ZONE] = []
    for layer_id in (pcbnew.F_Cu, pcbnew.B_Cu):
        zone = pcbnew.ZONE(board)
        zone.SetLayer(layer_id)
        zone.SetNet(gnd_net)
        zone.SetAssignedPriority(0)
        zone.SetLocalClearance(pcbnew.FromMM(clearance))
        zone.SetMinThickness(pcbnew.FromMM(0.25))
        zone.SetThermalReliefGap(pcbnew.FromMM(0.20))
        zone.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.25))
        zone.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)
        if hasattr(pcbnew, "ISLAND_REMOVAL_MODE_NEVER"):
            zone.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER)
        outline = zone.Outline()
        outline.NewOutline()
        for px, py in poly:
            outline.Append(pcbnew.VECTOR2I(pcbnew.FromMM(px), pcbnew.FromMM(py)))
        board.Add(zone)
        gnd_zones.append(zone)

    board.BuildConnectivity()
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())

    gnd_code = gnd_net.GetNetCode()
    ldo_code = ldo_5v_net.GetNetCode()

    def _pt_seg_dist(
        px: float, py: float, ax: float, ay: float, bx: float, by: float
    ) -> float:
        vx, vy = bx - ax, by - ay
        v2 = vx * vx + vy * vy
        if v2 <= 1e-12:
            return math.hypot(px - ax, py - ay)
        t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / v2))
        return math.hypot(px - (ax + t * vx), py - (ay + t * vy))

    # Pre-collect exact geometry for DRC-safe via placement (both LDO_5V thermal & GND voids)
    all_segs: list[tuple[float, float, float, float, float, int]] = []
    all_vias: list[tuple[float, float, float, float, int]] = []
    for trk in board.GetTracks():
        nc = trk.GetNetCode()
        if isinstance(trk, pcbnew.PCB_VIA):
            pos = trk.GetPosition()
            all_vias.append(
                (
                    pcbnew.ToMM(pos.x),
                    pcbnew.ToMM(pos.y),
                    pcbnew.ToMM(trk.GetWidth(pcbnew.F_Cu)) * 0.5,
                    pcbnew.ToMM(trk.GetDrill()) * 0.5,
                    nc,
                )
            )
        else:
            st, en = trk.GetStart(), trk.GetEnd()
            all_segs.append(
                (
                    pcbnew.ToMM(st.x),
                    pcbnew.ToMM(st.y),
                    pcbnew.ToMM(en.x),
                    pcbnew.ToMM(en.y),
                    pcbnew.ToMM(trk.GetWidth()) * 0.5,
                    nc,
                )
            )
    pad_boxes: list[tuple[float, float, float, float, float, int, bool]] = []
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            _, _, px0, py0, px1, py1, layers = tpl.extract_pad_geometry(pad)
            is_npth = pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
            dr = (
                pcbnew.ToMM(max(pad.GetDrillSize().x, pad.GetDrillSize().y)) * 0.5
                if (is_npth or (0 in layers and 1 in layers))
                else 0.0
            )
            pad_boxes.append(
                (px0, py0, px1, py1, dr, pad.GetNetCode(), is_npth or dr > 0.0)
            )

    def _exact_via_clear(vx: float, vy: float, target_ncode: int) -> bool:
        if not _is_inside_board_margin(vx, vy, 0.8):
            return False
        qx0, qy0, qx1, qy1 = QR_RECT_MM
        if (qx0 - 0.5) <= vx <= (qx1 + 0.5) and (qy0 - 0.5) <= vy <= (qy1 + 0.5):
            return False
        if (
            target_ncode != ldo_code
            and (hx0 - 0.45) <= vx <= (hx1 + 0.45)
            and (hy0 - 0.45) <= vy <= (hy1 + 0.45)
        ):
            return False
        vr = VIA_DIAM * 0.5
        vdr = VIA_DRILL * 0.5
        for ax, ay, bx, by, hw, snc in all_segs:
            if (
                snc != target_ncode
                and _pt_seg_dist(vx, vy, ax, ay, bx, by) < vr + hw + CLEARANCE + 0.03
            ):
                return False
        for ox, oy, orad, odr, onc in all_vias:
            d = math.hypot(vx - ox, vy - oy)
            if d < vdr + odr + 0.27:
                return False
            if onc != target_ncode and d < vr + orad + CLEARANCE + 0.03:
                return False
        for px0, py0, px1, py1, dr, pnc, has_hole in pad_boxes:
            dx = max(0.0, px0 - vx, vx - px1)
            dy = max(0.0, py0 - vy, vy - py1)
            d_box = math.hypot(dx, dy)
            if not has_hole and d_box < vr + 0.12:
                return False
            if pnc != target_ncode and d_box < vr + CLEARANCE + 0.03:
                return False
            if has_hole:
                pcx, pcy = (px0 + px1) * 0.5, (py0 + py1) * 0.5
                if math.hypot(vx - pcx, vy - pcy) < vdr + dr + 0.27:
                    return False
        return True

    # 3. Place LDO_5V thermal stitching vias inside U3 heatsink pour (1.40 mm pitch)
    hs_f = hs_zones[0].GetFilledPolysList(pcbnew.F_Cu)
    hs_b = hs_zones[1].GetFilledPolysList(pcbnew.B_Cu)
    hs_vias = 0
    vy = hy0 + 0.8
    while vy <= hy1 - 0.8:
        vx = hx0 + 0.8
        while vx <= hx1 - 0.8:
            pt_vec = pcbnew.VECTOR2I(pcbnew.FromMM(vx), pcbnew.FromMM(vy))
            if (
                hs_f.Contains(pt_vec)
                and hs_b.Contains(pt_vec)
                and _exact_via_clear(vx, vy, ldo_code)
            ):
                tpl.add_via(board, vx, vy, ldo_5v_net, diam=VIA_DIAM, drill=VIA_DRILL)
                all_vias.append((vx, vy, VIA_DIAM * 0.5, VIA_DRILL * 0.5, ldo_code))
                hs_vias += 1
            vx = round(vx + 1.40, 2)
        vy = round(vy + 1.40, 2)

    # 4. Iteratively stitch all fillable GND copper voids (>= 2.0 mm^2) on F.Cu and B.Cu
    # against ANY opposite-layer GND polygon electrically connected to the main GND plane,
    # rebuilding connectivity between passes so newly connected islands can anchor voids
    # on the opposite side without ever creating disconnected island pairs.
    pth_gnd_pts = [
        pad.GetPosition()
        for fp in board.GetFootprints()
        for pad in fp.Pads()
        if pad.GetNetCode() == gnd_code and pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH
    ]

    def _main_connected_polys() -> dict[int, pcbnew.SHAPE_POLY_SET]:
        """Return F.Cu / B.Cu GND polygons reachable from the main GND plane."""
        polys_meta: list[tuple[int, float, pcbnew.SHAPE_POLY_SET]] = []
        for z in gnd_zones:
            lyr = z.GetLayer()
            ps = z.GetFilledPolysList(lyr)
            for idx in range(ps.OutlineCount()):
                ol = ps.Outline(idx)
                sub = pcbnew.SHAPE_POLY_SET()
                sub.AddOutline(ol)
                polys_meta.append((lyr, ol.Area() / 1e12, sub))

        if not polys_meta:
            return {
                pcbnew.F_Cu: pcbnew.SHAPE_POLY_SET(),
                pcbnew.B_Cu: pcbnew.SHAPE_POLY_SET(),
            }

        bridges = [
            pcbnew.VECTOR2I(pcbnew.FromMM(vx), pcbnew.FromMM(vy))
            for vx, vy, _, _, nc in all_vias
            if nc == gnd_code
        ] + pth_gnd_pts

        adj: list[set[int]] = [set() for _ in range(len(polys_meta))]
        for pt in bridges:
            hits = [k for k, (_, _, sub) in enumerate(polys_meta) if sub.Contains(pt)]
            for a in hits:
                for b in hits:
                    if a != b:
                        adj[a].add(b)

        # Also bridge polygons connected by an explicit GND track segment on the same layer
        for trk in board.GetTracks():
            if isinstance(trk, pcbnew.PCB_VIA) or trk.GetNetCode() != gnd_code:
                continue
            lyr = trk.GetLayer()
            st, en = trk.GetStart(), trk.GetEnd()
            hits = [
                k
                for k, (pl, _, sub) in enumerate(polys_meta)
                if pl == lyr and (sub.Contains(st) or sub.Contains(en))
            ]
            for a in hits:
                for b in hits:
                    if a != b:
                        adj[a].add(b)

        root = max(range(len(polys_meta)), key=lambda k: polys_meta[k][1])
        visited = {root}
        queue = [root]
        while queue:
            u = queue.pop()
            for v in adj[u]:
                if v not in visited:
                    visited.add(v)
                    queue.append(v)

        res = {
            pcbnew.F_Cu: pcbnew.SHAPE_POLY_SET(),
            pcbnew.B_Cu: pcbnew.SHAPE_POLY_SET(),
        }
        for k in visited:
            lyr, _, sub = polys_meta[k]
            for j in range(sub.OutlineCount()):
                res[lyr].AddOutline(sub.Outline(j))
        return res

    def _set_gnd_island_mode(mode_attr: str) -> None:
        if hasattr(pcbnew, mode_attr):
            mode_val = getattr(pcbnew, mode_attr)
            for z in gnd_zones:
                z.SetIslandRemovalMode(mode_val)

    _set_gnd_island_mode("ISLAND_REMOVAL_MODE_ALWAYS")
    board.BuildConnectivity()
    filler.Fill(board.Zones())
    live_polys = _main_connected_polys()

    void_vias = 0
    for _pass in range(3):
        _set_gnd_island_mode("ISLAND_REMOVAL_MODE_NEVER")
        filler.Fill(board.Zones())

        pass_vias = 0
        for z, opp_lyr in ((gnd_zones[0], pcbnew.B_Cu), (gnd_zones[1], pcbnew.F_Cu)):
            lyr = z.GetLayer()
            ps = z.GetFilledPolysList(lyr)
            own_live = live_polys[lyr]
            opp_live = live_polys[opp_lyr]
            for i in range(ps.OutlineCount()):
                ol = ps.Outline(i)
                area_mm2 = ol.Area() / 1e12
                if area_mm2 < 2.0 or area_mm2 >= 250.0:
                    continue
                sub = pcbnew.SHAPE_POLY_SET()
                sub.AddOutline(ol)
                bb = ol.BBox()
                x0, y0 = pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop())
                x1, y1 = pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())
                cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5

                # Skip islands that are already live/filled on this layer
                already_live = False
                for iy in range(max(1, int((y1 - y0) / 0.50)) + 1):
                    sy = round(y0 + iy * 0.50, 2)
                    for ix in range(max(1, int((x1 - x0) / 0.50)) + 1):
                        sx = round(x0 + ix * 0.50, 2)
                        pt_v = pcbnew.VECTOR2I(pcbnew.FromMM(sx), pcbnew.FromMM(sy))
                        if sub.Contains(pt_v) and own_live.Contains(pt_v):
                            already_live = True
                            break
                    if already_live:
                        break
                if already_live:
                    continue

                max_vias = max(1, min(6, int(area_mm2 / 12.0) + 1))
                min_sep = 4.5
                placed_pts: list[tuple[float, float]] = []

                # Collect DRC-safe interior candidates on a 0.50 mm grid (0.15 mm fallback),
                # preferring points well inside both polygons and near the pocket centroid.
                for step_mm in (0.50, 0.15):
                    if placed_pts:
                        break
                    gx0 = math.ceil(x0 / step_mm) * step_mm
                    gy0 = math.ceil(y0 / step_mm) * step_mm
                    candidates: list[tuple[int, float, float, float]] = []
                    vy = gy0
                    while vy <= y1 + 1e-6:
                        vx = gx0
                        while vx <= x1 + 1e-6:
                            rvx, rvy = round(vx, 2), round(vy, 2)
                            pt_vec = pcbnew.VECTOR2I(
                                pcbnew.FromMM(rvx), pcbnew.FromMM(rvy)
                            )
                            if (
                                sub.Contains(pt_vec)
                                and opp_live.Contains(pt_vec)
                                and _exact_via_clear(rvx, rvy, gnd_code)
                            ):
                                margin = 0.45
                                interior = 0
                                for dx, dy in (
                                    (margin, 0.0),
                                    (-margin, 0.0),
                                    (0.0, margin),
                                    (0.0, -margin),
                                ):
                                    nb = pcbnew.VECTOR2I(
                                        pcbnew.FromMM(rvx + dx),
                                        pcbnew.FromMM(rvy + dy),
                                    )
                                    if sub.Contains(nb) and opp_live.Contains(nb):
                                        interior += 1
                                dist_c = math.hypot(rvx - cx, rvy - cy)
                                candidates.append((-interior, dist_c, rvx, rvy))
                            vx += step_mm
                        vy += step_mm

                    candidates.sort()
                    for _, _, rvx, rvy in candidates:
                        if len(placed_pts) >= max_vias:
                            break
                        if any(
                            math.hypot(rvx - px, rvy - py) < min_sep
                            for px, py in placed_pts
                        ):
                            continue
                        if not _exact_via_clear(rvx, rvy, gnd_code):
                            continue
                        tpl.add_via(
                            board,
                            rvx,
                            rvy,
                            gnd_net,
                            diam=VIA_DIAM,
                            drill=VIA_DRILL,
                        )
                        all_vias.append(
                            (
                                rvx,
                                rvy,
                                VIA_DIAM * 0.5,
                                VIA_DRILL * 0.5,
                                gnd_code,
                            )
                        )
                        placed_pts.append((rvx, rvy))
                        void_vias += 1
                        pass_vias += 1

        # 5. Switch GND zones back to ISLAND_REMOVAL_MODE_ALWAYS, rebuild connectivity, and refill
        _set_gnd_island_mode("ISLAND_REMOVAL_MODE_ALWAYS")
        board.BuildConnectivity()
        filler.Fill(board.Zones())
        live_polys = _main_connected_polys()
        if pass_vias == 0:
            break

    # Final pass: stitch any remaining small (< 250 mm^2) island that lacks a GND via/PTH bridge
    gnd_bridges = [
        pcbnew.VECTOR2I(pcbnew.FromMM(vx), pcbnew.FromMM(vy))
        for vx, vy, _, _, nc in all_vias
        if nc == gnd_code
    ] + [
        pad.GetPosition()
        for fp in board.GetFootprints()
        for pad in fp.Pads()
        if pad.GetNetCode() == gnd_code and pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH
    ]
    extra_stitch = 0
    for z in gnd_zones:
        ps = z.GetFilledPolysList(z.GetLayer())
        for i in range(ps.OutlineCount()):
            ol = ps.Outline(i)
            if ol.Area() / 1e12 >= 250.0:
                continue
            sub = pcbnew.SHAPE_POLY_SET()
            sub.AddOutline(ol)
            if any(sub.Contains(pt) for pt in gnd_bridges):
                continue
            bb = ol.BBox()
            x0, y0 = pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop())
            x1, y1 = pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())
            placed = False
            ny_f = max(1, int((y1 - y0) / 0.10))
            nx_f = max(1, int((x1 - x0) / 0.10))
            for iy in range(ny_f + 1):
                if placed:
                    break
                vy = round(y0 + iy * 0.10, 2)
                for ix in range(nx_f + 1):
                    vx = round(x0 + ix * 0.10, 2)
                    pt_vec = pcbnew.VECTOR2I(pcbnew.FromMM(vx), pcbnew.FromMM(vy))
                    if sub.Contains(pt_vec) and _exact_via_clear(vx, vy, gnd_code):
                        tpl.add_via(
                            board, vx, vy, gnd_net, diam=VIA_DIAM, drill=VIA_DRILL
                        )
                        all_vias.append(
                            (vx, vy, VIA_DIAM * 0.5, VIA_DRILL * 0.5, gnd_code)
                        )
                        extra_stitch += 1
                        placed = True
                        break
    if extra_stitch:
        board.BuildConnectivity()
        filler.Fill(board.Zones())
    board.BuildConnectivity()
    print(
        f"  Thermal/GND pours: U3 heatsink={hs_vias} vias, "
        f"void-stitched={void_vias + extra_stitch} GND vias",
        flush=True,
    )


def _route_all_nets(
    board: pcbnew.BOARD,
    footprints: dict[str, pcbnew.FOOTPRINT],
    net_items: dict[str, pcbnew.NETINFO_ITEM],
) -> tpl.GridRouter:
    """Fan out fine-pitch ICs, route fixed critical/power nets, then run PathFinder."""
    t0 = time.monotonic()
    gnd_net = net_items["GND"]
    u1 = footprints["U1"]

    for trk in list(board.GetTracks()):
        board.Delete(trk)

    ep_vias = _add_ep_thermal_vias(board, u1, gnd_net)
    endpoints, pre_segs, pre_vias = _fanout_u1(board, u1, net_items, ep_vias)
    _fanout_ssop28(
        board, "U10", footprints["U10"], net_items, endpoints, pre_segs, pre_vias
    )
    _fanout_ssop28(
        board, "U11", footprints["U11"], net_items, endpoints, pre_segs, pre_vias
    )
    _fanout_sot583(board, "U7", footprints["U7"], net_items, endpoints, pre_segs)
    _fanout_sot583(board, "U9", footprints["U9"], net_items, endpoints, pre_segs)
    _fanout_sot23_like(board, "U5", footprints["U5"], net_items, endpoints, pre_segs)
    _fanout_sot23_like(board, "U2", footprints["U2"], net_items, endpoints, pre_segs)
    _fanout_j2_usbc(board, footprints["J2"], net_items, endpoints, pre_segs, pre_vias)

    router = tpl.GridRouter(
        BOARD_X0,
        BOARD_Y0,
        BOARD_X1,
        BOARD_Y1,
        step=0.25,
        edge_clearance=EDGE_CLEARANCE,
        track_width=TRACK_WIDTH,
        clearance=CLEARANCE,
        via_diam=VIA_DIAM,
    )

    # Mask non-rectangular T-shaped cutouts and rounded corners on both layers
    edge_margin = EDGE_CLEARANCE + TRACK_WIDTH * 0.5
    for gy in range(router.ny):
        py = router.y0 + gy * router.step
        row = gy * router.nx
        for gx in range(router.nx):
            px = router.x0 + gx * router.step
            if not _is_inside_board_margin(px, py, edge_margin):
                idx = row + gx
                router.static_block[0][idx] = 1
                router.static_block[1][idx] = 1
                router.via_block[idx] = 1

    # Reserve B.SilkS QR square against B.Cu tracks and all vias
    qx0, qy0, qx1, qy1 = QR_RECT_MM
    router.mark_static_rect(1, qx0, qy0, qx1, qy1, margin=0.60, block_via=True)

    # Reserve U3 LDO_5V thermal heatsink pour on B.Cu against signal/power tracks and vias
    hx0, hy0, hx1, hy1 = U3_HEATSINK_RECT_MM
    router.mark_static_rect(1, hx0, hy0, hx1, hy1, margin=0.35, block_via=True)

    keepout_circles = tpl.extract_keepout_circles(footprints)
    for layer_id, cx, cy, radius in keepout_circles:
        router.mark_static_circle(layer_id, cx, cy, radius + 0.25, block_via=True)
    fid_circles: list[tuple[float, float, float]] = []
    for fref, ffp in footprints.items():
        if fref.startswith("FID"):
            fx = pcbnew.ToMM(ffp.GetPosition().x)
            fy = pcbnew.ToMM(ffp.GetPosition().y)
            fid_circles.append((fx, fy, 1.35))
            router.mark_static_circle(0, fx, fy, 1.45, block_via=True)

    ux, uy = pcbnew.ToMM(u1.GetPosition().x), pcbnew.ToMM(u1.GetPosition().y)
    router.mark_static_rect(
        0, ux - 4.7, uy - 5.2, ux + 5.2, uy + 5.2, margin=0.0, block_via=True
    )
    # Reserve B.Cu GND thermal heatsink pad directly under U1 QFN-64 & its 3x3 thermal via array,
    # plus a vertical B.Cu barrier from U1 south to the board edge (between #RO at x=69.75 and
    # MCU_UART_RX at x=71.25) so no B.Cu ring can seal U1 off from the main B.Cu GND plane.
    u1_bx0, u1_by0, u1_bx1, u1_by1 = ux - 4.2, uy - 4.2, ux + 4.2, uy + 4.2
    u1_bs = (ux + 0.30, u1_by1, ux + 0.70, BOARD_MAIN_Y1 - 1.5)
    router.mark_static_rect(
        1, u1_bx0, u1_by0, u1_bx1, u1_by1, margin=0.25, block_via=False
    )
    router.mark_static_rect(1, *u1_bs, margin=0.0, block_via=False)
    for sref in ("U2", "U5", "U7", "U9"):
        sx = pcbnew.ToMM(footprints[sref].GetPosition().x)
        sy = pcbnew.ToMM(footprints[sref].GetPosition().y)
        router.mark_static_rect(
            0, sx - 1.4, sy - 1.25, sx + 1.4, sy + 1.25, margin=0.0, block_via=True
        )
    for mref in ("U10", "U11"):
        mx, my = (
            pcbnew.ToMM(footprints[mref].GetPosition().x),
            pcbnew.ToMM(footprints[mref].GetPosition().y),
        )
        mrot = round(footprints[mref].GetOrientationDegrees()) % 360
        if mrot in (0, 180):
            router.mark_static_rect(
                0,
                mx - 4.8,
                my - 5.5,
                mx + 4.8,
                my + 5.5,
                margin=0.0,
                block_via=True,
            )
        else:
            router.mark_static_rect(
                0,
                mx - 5.5,
                my - 4.8,
                mx + 5.5,
                my + 4.8,
                margin=0.0,
                block_via=True,
            )

    net_terminals: dict[str, list[tuple[int | None, float, float, str, str]]] = {}
    gnd_smd_pads: list[tuple[int, int, float, float]] = []

    fine_pitch_refs = {"U1", "U10", "U11", "U7", "U9", "J2", "U5", "U2"}
    for ref, fp in footprints.items():
        if ref.startswith("FID"):
            fx = pcbnew.ToMM(fp.GetPosition().x)
            fy = pcbnew.ToMM(fp.GetPosition().y)
            router.mark_static_circle(0, fx, fy, 1.55, block_via=True)
            continue
        for pad in fp.Pads():
            ncode = pad.GetNetCode()
            nname = pad.GetNetname()
            cx, cy, px0, py0, px1, py1, layers = tpl.extract_pad_geometry(pad)
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                drill_r = (
                    pcbnew.ToMM(max(pad.GetDrillSize().x, pad.GetDrillSize().y)) * 0.5
                )
                for ly in (0, 1):
                    router.mark_static_circle(
                        ly, cx, cy, drill_r + 0.45, block_via=True
                    )
                router.mark_via_block_circle(cx, cy, drill_r + 0.65)
                continue
            is_tht = (0 in layers) and (1 in layers)
            if is_tht:
                margin = 0.28
            elif ref in fine_pitch_refs:
                margin = 0.13
            else:
                margin = 0.24
            for layer in layers:
                router.mark_pad_box(layer, px0, py0, px1, py1, margin, ncode)
            if is_tht:
                gx, gy = router.to_grid(cx, cy)
                router.mark_via_block_circle(
                    cx, cy, max(px1 - px0, py1 - py0) * 0.5 + 0.45
                )
                if ncode > 0:
                    router.tht_pad_grid[(gx, gy)] = ncode
                else:
                    for ly in (0, 1):
                        router.mark_static_circle(
                            ly,
                            cx,
                            cy,
                            max(px1 - px0, py1 - py0) * 0.5 + 0.25,
                            block_via=True,
                        )
            else:
                router.mark_smd_via_block(px0, py0, px1, py1, margin=0.32)
                if (
                    nname == "GND"
                    and len(layers) == 1
                    and not (ref == "U1" and pad.GetNumber().isdigit())
                ):
                    gnd_smd_pads.append((ncode, next(iter(layers)), cx, cy))

            if nname and nname != "GND":
                ep = endpoints.get((ref, pad.GetNumber()))
                if ep is not None:
                    elayer, ex, ey = ep
                    net_terminals.setdefault(nname, []).append(
                        (elayer, ex, ey, ref, pad.GetNumber())
                    )
                else:
                    flayer = None if is_tht else next(iter(layers))
                    net_terminals.setdefault(nname, []).append(
                        (flayer, cx, cy, ref, pad.GetNumber())
                    )

    for layer_idx, x0, y0, x1, y1, width, ncode in pre_segs:
        router.mark_segment(layer_idx, x0, y0, x1, y1, width, ncode)
    for vx, vy, ncode in pre_vias:
        router.mark_via_obstacle(vx, vy, VIA_OBS_R, ncode)
        router.mark_via_block_circle(vx, vy, VIA_HOLE_BLOCK_R)

    def dedup_pts(
        raw_pts: list[tuple[int | None, float, float, str, str]],
    ) -> list[tuple[int | None, float, float, str]]:
        seen_xy: set[tuple[int | None, int, int]] = set()
        out: list[tuple[int | None, float, float, str]] = []
        for lyr, px, py, ref, _ in raw_pts:
            key = (lyr, round(px * 100), round(py * 100))
            if key not in seen_xy:
                seen_xy.add(key)
                out.append((lyr, px, py, ref))
        return out

    def connect_fixed_pts(
        net_name: str,
        pts: list[tuple[int | None, float, float]],
        w: float,
        tree_cells: list[tuple[int, int, int]],
        connected_coords: list[tuple[float, float]],
    ) -> str | None:
        ncode = net_items[net_name].GetNetCode()
        is_trunk = w > 0.45
        if not connected_coords:
            l0, x0, y0 = pts[0]
            gx0, gy0 = router.to_grid(x0, y0)
            for ly in (0, 1) if l0 is None else (l0,):
                tree_cells.append((ly, gx0, gy0))
            connected_coords.append((x0, y0))
            sx_mm, sy_mm = router.to_mm(gx0, gy0)
            if math.hypot(x0 - sx_mm, y0 - sy_mm) > 0.02:
                for sl in (0, 1) if l0 is None else (l0,):
                    lid = pcbnew.B_Cu if sl == 1 else pcbnew.F_Cu
                    tpl.add_track(
                        board, lid, sx_mm, sy_mm, x0, y0, w, net_items[net_name]
                    )
                    router.mark_segment(sl, sx_mm, sy_mm, x0, y0, w, ncode)
            remaining = list(pts[1:])
        else:
            remaining = list(pts)

        all_anchors = [router.to_grid(px, py) for _, px, py in pts] + [
            router.to_grid(cx, cy) for cx, cy in connected_coords[:1]
        ]
        branches: list[
            tuple[
                list[tuple[int, int, int]],
                tuple[int, float, float, float, float] | None,
            ]
        ] = []
        while remaining:
            best_i = 0
            best_d = 1e18
            for idx, (_, rx, ry) in enumerate(remaining):
                d = min(math.hypot(rx - cx, ry - cy) for cx, cy in connected_coords)
                if d < best_d:
                    best_d = d
                    best_i = idx
            tl, tx, ty = remaining.pop(best_i)
            tgx, tgy = router.to_grid(tx, ty)
            targets = {(ly, tgx, tgy) for ly in ((0, 1) if tl is None else (tl,))}

            open_starts = [
                s for s in tree_cells if router.is_passable(s[0], s[1], s[2], ncode)
            ]
            open_targets = {
                t for t in targets if router.is_passable(t[0], t[1], t[2], ncode)
            }
            if not open_starts or not open_targets:
                return (
                    f"{net_name} blocked before A*: starts={len(open_starts)}/{len(tree_cells)} "
                    f"targets={len(open_targets)}/{len(targets)} at ({tx:.2f},{ty:.2f})"
                )

            if w > 0.30:
                orig_passable = router.is_passable
                anchors = all_anchors
                halo = 2 if w > 0.45 else 1

                anchor_r = 4 if w > 0.45 else 5

                def wide_passable(
                    layer: int,
                    gx: int,
                    gy: int,
                    nc: int,
                    _orig=orig_passable,
                    _anchors=anchors,
                    _halo=halo,
                    _anchor_r=anchor_r,
                ) -> bool:
                    if not _orig(layer, gx, gy, nc):
                        return False
                    px_m, py_m = router.to_mm(gx, gy)
                    if any(
                        abs(gx - ax) <= _anchor_r and abs(gy - ay) <= _anchor_r
                        for ax, ay in _anchors
                    ):
                        return True
                    if (ux - 13.0) <= px_m <= (ux + 13.0) and (uy - 13.0) <= py_m <= (
                        uy + 13.0
                    ):
                        return False
                    if 41.0 <= px_m <= 49.0 and 9.5 <= py_m <= 18.0:
                        return False
                    if 98.0 <= px_m <= 102.0 and 50.0 <= py_m <= 56.0:
                        return False
                    if 35.0 <= px_m <= 38.5 and 38.0 <= py_m <= 42.0:
                        return False
                    for dx in range(-_halo, _halo + 1):
                        for dy in range(-_halo, _halo + 1):
                            if (dx or dy) and not _orig(layer, gx + dx, gy + dy, nc):
                                return False
                    return True

                router.is_passable = wide_passable  # type: ignore[method-assign]
                try:
                    path = _manhattan_route(
                        router,
                        open_starts,
                        open_targets,
                        ncode,
                        via_cost=8.0,
                        max_expansions=80000,
                    )
                finally:
                    router.is_passable = orig_passable  # type: ignore[method-assign]
            else:
                path = _manhattan_route(router, open_starts, open_targets, ncode)
            if path is None:
                return f"{net_name} -> ({tx:.2f},{ty:.2f})"

            el, exg, eyg = path[-1]
            ex_mm, ey_mm = router.to_mm(exg, eyg)
            snap = (
                (el, ex_mm, ey_mm, tx, ty)
                if math.hypot(tx - ex_mm, ty - ey_mm) > 0.02
                else None
            )
            branches.append((path, snap))
            tree_cells.extend(path)
            connected_coords.append((tx, ty))

        junctions: set[tuple[int, int, int]] = set()
        for path, _ in branches:
            junctions.add(path[0])
            junctions.add(path[-1])
        placed_vias: set[tuple[int, int]] = set()
        for path, snap in branches:
            merged = tpl._merge_collinear_path(path, junctions=junctions)
            for p_idx in range(len(merged) - 1):
                l_a, gxa, gya = merged[p_idx]
                l_b, gxb, gyb = merged[p_idx + 1]
                ax_mm, ay_mm = router.to_mm(gxa, gya)
                bx_mm, by_mm = router.to_mm(gxb, gyb)
                if l_a != l_b:
                    if (
                        router.tht_pad_grid.get((gxa, gya)) != ncode
                        and (gxa, gya) not in placed_vias
                    ):
                        placed_vias.add((gxa, gya))
                        vd = TRUNK_VIA_DIAM if is_trunk else VIA_DIAM
                        vdr = TRUNK_VIA_DRILL if is_trunk else VIA_DRILL
                        vobs = TRUNK_VIA_OBS_R if is_trunk else VIA_OBS_R
                        tpl.add_via(
                            board, ax_mm, ay_mm, net_items[net_name], diam=vd, drill=vdr
                        )
                        router.mark_via_obstacle(ax_mm, ay_mm, vobs, ncode)
                else:
                    lid = pcbnew.B_Cu if l_a == 1 else pcbnew.F_Cu
                    tpl.add_track(
                        board,
                        lid,
                        ax_mm,
                        ay_mm,
                        bx_mm,
                        by_mm,
                        w,
                        net_items[net_name],
                    )
                    router.mark_segment(l_a, ax_mm, ay_mm, bx_mm, by_mm, w, ncode)
            if snap is not None:
                el, ex_mm, ey_mm, tx, ty = snap
                lid = pcbnew.B_Cu if el == 1 else pcbnew.F_Cu
                tpl.add_track(board, lid, ex_mm, ey_mm, tx, ty, w, net_items[net_name])
                router.mark_segment(el, ex_mm, ey_mm, tx, ty, w, ncode)
        return None

    # 1. Hard-fixed critical high-speed / clock / SWD pairs (14 nets at 0.18 mm)
    critical_first = (
        "HSE_IN",
        "HSE_OUT",
        "HUB_XIN",
        "HUB_XOUT",
        "USB_DP",
        "USB_DM",
        "MCU_DP_HUB",
        "MCU_DM_HUB",
        "PA11",
        "PA12",
        "CH_DP",
        "CH_DM",
        "SWDIO",
        "SWCLK",
    )
    for net_name in critical_first:
        if net_name not in net_terminals:
            continue
        pts = [(l, x, y) for l, x, y, _ in dedup_pts(net_terminals[net_name])]
        if len(pts) < 2:
            continue
        err = connect_fixed_pts(net_name, pts, TRACK_WIDTH, [], [])
        if err:
            raise RuntimeError(f"Critical fixed net failed: {err}")

    # 2. Hard-fixed Tier 0 high-current power trunk backbones (0.65 mm)
    trunk_trees: dict[
        str, tuple[list[tuple[int, int, int]], list[tuple[float, float]]]
    ] = {}
    trunk_tap_batches: dict[str, list[tuple[int | None, float, float]]] = {}
    for net_name in TRUNK_NETS:
        all_pts = dedup_pts(net_terminals.get(net_name, []))
        hc = [
            (l, px, py) for l, px, py, ref in all_pts if ref in HIGH_CURRENT_TRUNK_REFS
        ]
        taps = [
            (l, px, py)
            for l, px, py, ref in all_pts
            if ref not in HIGH_CURRENT_TRUNK_REFS
        ]
        if len(hc) >= 2:
            tc: list[tuple[int, int, int]] = []
            cc: list[tuple[float, float]] = []
            err = connect_fixed_pts(net_name, hc, TRUNK_WIDTH, tc, cc)
            if err:
                raise RuntimeError(f"Power trunk failed: {err}")
            if net_name == "VBUS":
                vbus_nc = net_items["VBUS"].GetNetCode()
                for pvx, pvy, pvnc in pre_vias:
                    if pvnc == vbus_nc:
                        pgx, pgy = router.to_grid(pvx, pvy)
                        tc.append((1, pgx, pgy))
                        cc.append((pvx, pvy))
            trunk_trees[net_name] = (tc, cc)
            if taps:
                trunk_tap_batches[net_name] = taps
        elif len(all_pts) >= 2:
            err = connect_fixed_pts(
                net_name,
                [(l, x, y) for l, x, y, _ in all_pts],
                TRUNK_WIDTH,
                [],
                [],
            )
            if err:
                raise RuntimeError(f"Power trunk failed: {err}")

    # 3. Hard-fixed low-current rails (0.35 mm)
    for net_name in LOW_CURRENT_RAILS:
        if net_name not in net_terminals:
            continue
        pts = [(l, x, y) for l, x, y, _ in dedup_pts(net_terminals[net_name])]
        if len(pts) < 2:
            continue
        err = connect_fixed_pts(net_name, pts, 0.35, [], [])
        if err:
            raise RuntimeError(f"Low-current rail failed: {err}")

    # 3b. Pre-place local GND vias for crystal/decoupling caps that sit in dense routing channels
    gnd_code = gnd_net.GetNetCode()
    pre_gnd_refs = {"C4", "C5", "C35"}
    pre_gnd_done: set[tuple[int, int, int]] = set()
    # Dedicated GND via for Y1.4 (crystal GND pad at 60.85, 47.60) before PathFinder runs
    y1_p4 = next(p for p in footprints["Y1"].Pads() if p.GetNumber() == "4")
    y1_px, y1_py = _pad_center_mm(y1_p4)
    y1_vx, y1_vy = 61.90, 47.70
    tpl.add_track(board, pcbnew.F_Cu, y1_px, y1_py, y1_vx, y1_vy, TRACK_WIDTH, gnd_net)
    tpl.add_via(board, y1_vx, y1_vy, gnd_net, diam=VIA_DIAM, drill=VIA_DRILL)
    router.mark_segment(0, y1_px, y1_py, y1_vx, y1_vy, TRACK_WIDTH, gnd_code)
    router.mark_via_obstacle(y1_vx, y1_vy, VIA_OBS_R, gnd_code)
    router.mark_via_block_circle(y1_vx, y1_vy, VIA_HOLE_BLOCK_R)
    pre_gnd_done.add((0, round(y1_px * 100), round(y1_py * 100)))
    for ref in sorted(pre_gnd_refs):
        fp = footprints.get(ref)
        if fp is None:
            continue
        for pad in fp.Pads():
            if pad.GetNetCode() != gnd_code:
                continue
            px, py = _pad_center_mm(pad)
            lyr = 1 if pad.GetLayer() == pcbnew.B_Cu else 0
            pgx, pgy = router.to_grid(px, py)
            best_v: tuple[int, int] | None = None
            best_d2 = 1e9
            for r in range(3, 12):
                for dx in range(-r, r + 1):
                    for dy in (-r, r) if abs(dx) < r else range(-r, r + 1):
                        vgx, vgy = pgx + dx, pgy + dy
                        if (
                            2 <= vgx < router.nx - 2
                            and 2 <= vgy < router.ny - 2
                            and router.can_place_via(vgx, vgy, gnd_code)
                            and router.line_passable(lyr, pgx, pgy, vgx, vgy, gnd_code)
                        ):
                            vx, vy = router.to_mm(vgx, vgy)
                            d2 = (vx - px) ** 2 + (vy - py) ** 2
                            if d2 < best_d2:
                                best_d2 = d2
                                best_v = (vgx, vgy)
                if best_v is not None:
                    break
            if best_v is not None:
                vx, vy = router.to_mm(*best_v)
                tpl.add_track(
                    board,
                    pcbnew.B_Cu if lyr == 1 else pcbnew.F_Cu,
                    px,
                    py,
                    vx,
                    vy,
                    TRACK_WIDTH,
                    gnd_net,
                )
                tpl.add_via(board, vx, vy, gnd_net, diam=VIA_DIAM, drill=VIA_DRILL)
                router.mark_segment(lyr, px, py, vx, vy, TRACK_WIDTH, gnd_code)
                router.mark_via_obstacle(vx, vy, VIA_OBS_R, gnd_code)
                router.mark_via_block_circle(vx, vy, VIA_HOLE_BLOCK_R)
                pre_gnd_done.add((lyr, round(px * 100), round(py * 100)))

    # 4. PathFinder negotiated-congestion 4-connected A* for remaining signal nets + Tier 2a taps
    fixed_set = set(critical_first) | set(TRUNK_NETS) | set(LOW_CURRENT_RAILS)
    pf_specs: dict[
        str,
        tuple[
            str,
            float,
            list[tuple[int | None, float, float]],
            list[tuple[int, int, int]],
            list[tuple[float, float]],
        ],
    ] = {}
    for net_name, taps in trunk_tap_batches.items():
        tc, cc = trunk_trees[net_name]
        pf_specs[f"{net_name}__taps"] = (net_name, TAP_WIDTH, taps, tc, cc)
    for net_name in sorted(net_terminals):
        if net_name in fixed_set:
            continue
        pts = [(l, x, y) for l, x, y, _ in dedup_pts(net_terminals[net_name])]
        if len(pts) < 2:
            continue
        pf_specs[net_name] = (net_name, TRACK_WIDTH, pts, [], [])

    def pf_sort_key(key: str) -> tuple[int, float, str]:
        _, _, pts, _, _ = pf_specs[key]
        xs = [p[1] for p in pts]
        ys = [p[2] for p in pts]
        span = (max(xs) - min(xs)) + (max(ys) - min(ys))
        return (len(pts), span, key)

    pf_order = sorted(pf_specs, key=pf_sort_key)
    pf = _PathFinderRouter(router)
    print(f"  PathFinder routing {len(pf_order)} net batches...", flush=True)

    max_iter = 60
    best_ov = 10**9
    stale_iters = 0
    for it in range(max_iter):
        p_fac = 0.5 * (1.25 ** min(it, 24))
        if it == 0:
            to_route = pf_order
        else:
            ov_nets, _ = pf.find_overloaded_nets()
            to_route = sorted(ov_nets, key=pf_sort_key)

        for key in to_route:
            net_name, _, pts, base_tc, base_cc = pf_specs[key]
            ncode = net_items[net_name].GetNetCode()
            err = pf.route_single_net(key, ncode, pts, base_tc, base_cc, p_fac)
            if err:
                raise RuntimeError(err)

        ov_nets, total_ov = pf.find_overloaded_nets()
        print(
            f"    PF iter {it + 1:2d}/{max_iter}: overloaded_nets={len(ov_nets)} "
            f"overloaded_cells={total_ov} p_fac={p_fac:.2f}",
            flush=True,
        )
        if total_ov == 0:
            break
        if total_ov < best_ov:
            best_ov = total_ov
            stale_iters = 0
        else:
            stale_iters += 1
            if stale_iters >= 15:
                raise RuntimeError(
                    f"PathFinder stalled after {stale_iters} non-improving iterations "
                    f"(remaining={len(ov_nets)} nets, {total_ov} cells: {ov_nets[:10]})"
                )
        pf.update_history(h_inc=1.0)
    else:
        ov_nets, total_ov = pf.find_overloaded_nets()
        if total_ov > 0:
            raise RuntimeError(
                f"PathFinder exceeded {max_iter} iterations with {len(ov_nets)} "
                f"overloaded nets ({total_ov} cells): {ov_nets[:10]}"
            )

    # Pass A: Zero-history strict-clean polish to remove PathFinder history detours & hairpins
    def _path_score(
        paths_list: list[list[tuple[int, int, int]]],
    ) -> tuple[int, int, int]:
        vias_n = 0
        bends_n = 0
        steps_n = 0
        for p in paths_list:
            steps_n += max(0, len(p) - 1)
            prev_d: tuple[int, int] | None = None
            for idx_p in range(len(p) - 1):
                l_a, xa, ya = p[idx_p]
                l_b, xb, yb = p[idx_p + 1]
                if l_a != l_b:
                    vias_n += 1
                    prev_d = None
                else:
                    cur_d = (xb - xa, yb - ya)
                    if prev_d is not None and cur_d != prev_d:
                        bends_n += 1
                    prev_d = cur_d
        return (vias_n, bends_n, steps_n)

    polished = 0
    for key in pf_order:
        net_name, _, pts, base_tc, base_cc = pf_specs[key]
        ncode = net_items[net_name].GetNetCode()
        old_paths = pf.net_paths[key]
        old_snaps = pf.net_end_snaps[key]
        old_score = _path_score(old_paths)
        err = pf.route_single_net(
            key, ncode, pts, base_tc, base_cc, p_fac=1.0, strict_clean=True
        )
        if err is None and _path_score(pf.net_paths[key]) < old_score:
            polished += 1
        else:
            pf._rip_up(key)
            pf._commit_net(key, old_paths, old_snaps, ncode)

    # Pass B: Extract PathFinder same-layer polylines & smooth staircases / corners to 45°
    def _pt_seg_dist2(
        px: float, py: float, ax: float, ay: float, bx: float, by: float
    ) -> float:
        vx, vy = bx - ax, by - ay
        v2 = vx * vx + vy * vy
        if v2 <= 1e-12:
            return (px - ax) ** 2 + (py - ay) ** 2
        t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / v2))
        dx, dy = px - (ax + t * vx), py - (ay + t * vy)
        return dx * dx + dy * dy

    def _segs_intersect(
        ax: float,
        ay: float,
        bx: float,
        by: float,
        cx: float,
        cy: float,
        dx: float,
        dy: float,
    ) -> bool:
        def _ccw(
            px: float, py: float, qx: float, qy: float, rx: float, ry: float
        ) -> float:
            return (qx - px) * (ry - py) - (qy - py) * (rx - px)

        d1 = _ccw(ax, ay, bx, by, cx, cy)
        d2 = _ccw(ax, ay, bx, by, dx, dy)
        d3 = _ccw(cx, cy, dx, dy, ax, ay)
        d4 = _ccw(cx, cy, dx, dy, bx, by)
        return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0))

    def _seg_seg_dist(
        ax: float,
        ay: float,
        bx: float,
        by: float,
        cx: float,
        cy: float,
        dx: float,
        dy: float,
    ) -> float:
        if _segs_intersect(ax, ay, bx, by, cx, cy, dx, dy):
            return 0.0
        return math.sqrt(
            min(
                _pt_seg_dist2(ax, ay, cx, cy, dx, dy),
                _pt_seg_dist2(bx, by, cx, cy, dx, dy),
                _pt_seg_dist2(cx, cy, ax, ay, bx, by),
                _pt_seg_dist2(dx, dy, ax, ay, bx, by),
            )
        )

    def _seg_aabb_dist(
        ax: float,
        ay: float,
        bx: float,
        by: float,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
    ) -> float:
        if (x0 <= ax <= x1 and y0 <= ay <= y1) or (x0 <= bx <= x1 and y0 <= by <= y1):
            return 0.0
        return min(
            _seg_seg_dist(ax, ay, bx, by, x0, y0, x1, y0),
            _seg_seg_dist(ax, ay, bx, by, x1, y0, x1, y1),
            _seg_seg_dist(ax, ay, bx, by, x1, y1, x0, y1),
            _seg_seg_dist(ax, ay, bx, by, x0, y1, x0, y0),
        )

    # Collect existing board geometry (fixed tracks, vias, pads) + planned PF vias/chains
    fixed_segs_by_lyr: list[list[tuple[float, float, float, float, float, int]]] = [
        [],
        [],
    ]
    all_vias_geom: list[tuple[float, float, float, int]] = []
    for trk in board.GetTracks():
        tnc = trk.GetNetCode()
        if isinstance(trk, pcbnew.PCB_VIA):
            pos = trk.GetPosition()
            all_vias_geom.append(
                (
                    pcbnew.ToMM(pos.x),
                    pcbnew.ToMM(pos.y),
                    pcbnew.ToMM(trk.GetWidth(pcbnew.F_Cu)) * 0.5,
                    tnc,
                )
            )
        else:
            lyr_i = 1 if trk.GetLayer() == pcbnew.B_Cu else 0
            st, en = trk.GetStart(), trk.GetEnd()
            fixed_segs_by_lyr[lyr_i].append(
                (
                    pcbnew.ToMM(st.x),
                    pcbnew.ToMM(st.y),
                    pcbnew.ToMM(en.x),
                    pcbnew.ToMM(en.y),
                    pcbnew.ToMM(trk.GetWidth()) * 0.5,
                    tnc,
                )
            )

    pads_by_lyr: list[list[tuple[float, float, float, float, int, bool]]] = [[], []]
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            _, _, px0, py0, px1, py1, layers = tpl.extract_pad_geometry(pad)
            is_npth = pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
            pnc = pad.GetNetCode()
            if is_npth:
                pads_by_lyr[0].append((px0, py0, px1, py1, pnc, True))
                pads_by_lyr[1].append((px0, py0, px1, py1, pnc, True))
            else:
                for ly in layers:
                    if ly in (0, 1):
                        pads_by_lyr[ly].append((px0, py0, px1, py1, pnc, False))

    # Build per-net PF chains (splitting at vias & T-junctions) and planned PF vias
    # Each chain entry: [lyr, ncode, w, [(x, y), ...]]
    pf_chains: list[
        tuple[int, int, float, pcbnew.NETINFO_ITEM, list[tuple[float, float]]]
    ] = []
    pf_vias_to_add: list[tuple[float, float, pcbnew.NETINFO_ITEM, int]] = []
    pf_snaps_to_add: list[
        tuple[int, float, float, float, float, float, pcbnew.NETINFO_ITEM, int]
    ] = []

    for key in pf_order:
        net_name, w, _, _, _ = pf_specs[key]
        net_item = net_items[net_name]
        ncode = net_item.GetNetCode()
        paths = pf.net_paths[key]
        junctions: set[tuple[int, int, int]] = set()
        for path in paths:
            junctions.add(path[0])
            junctions.add(path[-1])
        placed_vias: set[tuple[int, int]] = set()
        for path in paths:
            merged = tpl._merge_collinear_path(path, junctions=junctions)
            run_lyr: int | None = None
            run_pts: list[tuple[float, float]] = []
            for p_idx in range(len(merged) - 1):
                l_a, gxa, gya = merged[p_idx]
                l_b, gxb, gyb = merged[p_idx + 1]
                ax_mm, ay_mm = router.to_mm(gxa, gya)
                bx_mm, by_mm = router.to_mm(gxb, gyb)
                if l_a != l_b:
                    if run_lyr is not None and len(run_pts) >= 2:
                        pf_chains.append((run_lyr, ncode, w, net_item, run_pts))
                    run_lyr = None
                    run_pts = []
                    if (
                        router.tht_pad_grid.get((gxa, gya)) != ncode
                        and (gxa, gya) not in placed_vias
                    ):
                        placed_vias.add((gxa, gya))
                        pf_vias_to_add.append((ax_mm, ay_mm, net_item, ncode))
                        all_vias_geom.append((ax_mm, ay_mm, VIA_DIAM * 0.5, ncode))
                else:
                    if run_lyr != l_a or not run_pts:
                        if run_lyr is not None and len(run_pts) >= 2:
                            pf_chains.append((run_lyr, ncode, w, net_item, run_pts))
                        run_lyr = l_a
                        run_pts = [(ax_mm, ay_mm), (bx_mm, by_mm)]
                    else:
                        run_pts.append((bx_mm, by_mm))
                    if merged[p_idx + 1] in junctions and p_idx + 1 < len(merged) - 1:
                        pf_chains.append((run_lyr, ncode, w, net_item, run_pts))
                        run_lyr = None
                        run_pts = []
            if run_lyr is not None and len(run_pts) >= 2:
                pf_chains.append((run_lyr, ncode, w, net_item, run_pts))
        for el, ax_mm, ay_mm, bx_mm, by_mm in pf.net_end_snaps[key]:
            pf_snaps_to_add.append((el, ax_mm, ay_mm, bx_mm, by_mm, w, net_item, ncode))
            fixed_segs_by_lyr[el].append((ax_mm, ay_mm, bx_mm, by_mm, w * 0.5, ncode))

    # Maintain live segment list per chain for exact DRC-safe 45° smoothing
    chain_segs: list[list[tuple[float, float, float, float, float, int]]] = []
    for _, ncode, w, _, pts_c in pf_chains:
        hw = w * 0.5
        chain_segs.append(
            [
                (pts_c[i][0], pts_c[i][1], pts_c[i + 1][0], pts_c[i + 1][1], hw, ncode)
                for i in range(len(pts_c) - 1)
            ]
        )

    qr_x0, qr_y0, qr_x1, qr_y1 = QR_RECT_MM
    u3_x0, u3_y0, u3_x1, u3_y1 = U3_HEATSINK_RECT_MM

    def _seg_clear(
        lyr: int,
        ncode: int,
        hw: float,
        ax: float,
        ay: float,
        bx: float,
        by: float,
        skip_chain_idx: int,
    ) -> bool:
        if not (
            _is_inside_board_margin(ax, ay, 0.5)
            and _is_inside_board_margin(bx, by, 0.5)
            and _is_inside_board_margin((ax + bx) * 0.5, (ay + by) * 0.5, 0.5)
        ):
            return False
        if lyr == 1:
            if _seg_aabb_dist(ax, ay, bx, by, qr_x0, qr_y0, qr_x1, qr_y1) < hw + 0.55:
                return False
            if _seg_aabb_dist(ax, ay, bx, by, u3_x0, u3_y0, u3_x1, u3_y1) < hw + 0.30:
                return False
            if (
                _seg_aabb_dist(ax, ay, bx, by, u1_bx0, u1_by0, u1_bx1, u1_by1)
                < hw + 0.25
            ):
                return False
            if _seg_aabb_dist(ax, ay, bx, by, *u1_bs) < hw + 0.05:
                return False
        if lyr == 0:
            for fcx, fcy, frad in fid_circles:
                freq = frad + hw
                if _pt_seg_dist2(fcx, fcy, ax, ay, bx, by) < freq * freq:
                    return False
        for k_lyr, kcx, kcy, krad in keepout_circles:
            if (k_lyr == pcbnew.F_Cu and lyr == 0) or (
                k_lyr == pcbnew.B_Cu and lyr == 1
            ):
                kreq = krad + hw + 0.25
                if _pt_seg_dist2(kcx, kcy, ax, ay, bx, by) < kreq * kreq:
                    return False
        min_x, max_x = (ax, bx) if ax <= bx else (bx, ax)
        min_y, max_y = (ay, by) if ay <= by else (by, ay)
        pad_m = hw + CLEARANCE + 0.03
        for px0, py0, px1, py1, pnc, is_npth in pads_by_lyr[lyr]:
            if not is_npth and pnc == ncode:
                continue
            req = (hw + 0.22) if is_npth else pad_m
            if (
                max_x + req < px0
                or min_x - req > px1
                or max_y + req < py0
                or min_y - req > py1
            ):
                continue
            if _seg_aabb_dist(ax, ay, bx, by, px0, py0, px1, py1) < req:
                return False
        for vx, vy, vr, vnc in all_vias_geom:
            if vnc == ncode:
                continue
            req = hw + vr + CLEARANCE + 0.03
            if (
                max_x + req < vx
                or min_x - req > vx
                or max_y + req < vy
                or min_y - req > vy
            ):
                continue
            if _pt_seg_dist2(vx, vy, ax, ay, bx, by) < req * req:
                return False
        for tx0, ty0, tx1, ty1, thw, tnc in fixed_segs_by_lyr[lyr]:
            if tnc == ncode:
                continue
            req = hw + thw + CLEARANCE + 0.03
            if (
                max_x + req < min(tx0, tx1)
                or min_x - req > max(tx0, tx1)
                or max_y + req < min(ty0, ty1)
                or min_y - req > max(ty0, ty1)
            ):
                continue
            if _seg_seg_dist(ax, ay, bx, by, tx0, ty0, tx1, ty1) < req:
                return False
        for c_idx, segs_c in enumerate(chain_segs):
            if (
                c_idx == skip_chain_idx
                or pf_chains[c_idx][0] != lyr
                or pf_chains[c_idx][1] == ncode
            ):
                continue
            for tx0, ty0, tx1, ty1, thw, _ in segs_c:
                req = hw + thw + CLEARANCE + 0.03
                if (
                    max_x + req < min(tx0, tx1)
                    or min_x - req > max(tx0, tx1)
                    or max_y + req < min(ty0, ty1)
                    or min_y - req > max(ty0, ty1)
                ):
                    continue
                if _seg_seg_dist(ax, ay, bx, by, tx0, ty0, tx1, ty1) < req:
                    return False
        return True

    def _collapse_shortcuts(
        pts_in: list[tuple[float, float]],
        s_lyr: int,
        s_ncode: int,
        s_hw: float,
        s_c_idx: int,
    ) -> int:
        hits = 0
        changed = True
        while changed and len(pts_in) >= 3:
            changed = False
            i = 0
            while i < len(pts_in) - 2:
                ax, ay = pts_in[i]
                best_j = -1
                for j in range(min(len(pts_in) - 1, i + 10), i + 1, -1):
                    bx, by = pts_in[j]
                    dx, dy = abs(bx - ax), abs(by - ay)
                    if (dx < 1e-6 or dy < 1e-6 or abs(dx - dy) < 1e-6) and _seg_clear(
                        s_lyr, s_ncode, s_hw, ax, ay, bx, by, s_c_idx
                    ):
                        best_j = j
                        break
                if best_j > 0:
                    pts_in[i + 1 : best_j] = []
                    hits += 1
                    changed = True
                else:
                    i += 1
        return hits

    def _merge_stairsteps(
        pts_in: list[tuple[float, float]],
        s_lyr: int,
        s_ncode: int,
        s_hw: float,
        s_c_idx: int,
    ) -> int:
        """Replace multi-segment ortho/45° stair-steps with a single clean ray intersection."""
        hits = 0

        def _dir8(
            p0: tuple[float, float], p1: tuple[float, float]
        ) -> tuple[float, float] | None:
            dx, dy = p1[0] - p0[0], p1[1] - p0[1]
            if abs(dx) < 1e-6 and abs(dy) < 1e-6:
                return None
            if abs(dx) < 1e-6:
                return (0.0, 1.0 if dy > 0 else -1.0)
            if abs(dy) < 1e-6:
                return (1.0 if dx > 0 else -1.0, 0.0)
            if abs(abs(dx) - abs(dy)) < 1e-4:
                return (1.0 if dx > 0 else -1.0, 1.0 if dy > 0 else -1.0)
            return None

        changed = True
        while changed and len(pts_in) >= 4:
            changed = False
            i = 0
            while i < len(pts_in) - 3:
                ax, ay = pts_in[i]
                d1 = _dir8(pts_in[i], pts_in[i + 1])
                if d1 is None:
                    i += 1
                    continue
                best: tuple[int, tuple[float, float]] | None = None
                for j in range(min(len(pts_in) - 1, i + 6), i + 2, -1):
                    d2 = _dir8(pts_in[j], pts_in[j - 1])
                    if d2 is None:
                        continue
                    det = d1[0] * (-d2[1]) - d1[1] * (-d2[0])
                    if abs(det) < 1e-6:
                        continue
                    dx_ad = pts_in[j][0] - ax
                    dy_ad = pts_in[j][1] - ay
                    t = (dx_ad * (-d2[1]) - dy_ad * (-d2[0])) / det
                    u = (d1[0] * dy_ad - d1[1] * dx_ad) / det
                    if t <= 1e-4 or u <= 1e-4:
                        continue
                    px = round(ax + t * d1[0], 3)
                    py = round(ay + t * d1[1], 3)
                    orig_len = sum(
                        math.hypot(
                            pts_in[k + 1][0] - pts_in[k][0],
                            pts_in[k + 1][1] - pts_in[k][1],
                        )
                        for k in range(i, j)
                    )
                    new_len = math.hypot(px - ax, py - ay) + math.hypot(
                        pts_in[j][0] - px, pts_in[j][1] - py
                    )
                    if new_len > orig_len + 1e-3:
                        continue
                    if _seg_clear(
                        s_lyr, s_ncode, s_hw, ax, ay, px, py, s_c_idx
                    ) and _seg_clear(
                        s_lyr,
                        s_ncode,
                        s_hw,
                        px,
                        py,
                        pts_in[j][0],
                        pts_in[j][1],
                        s_c_idx,
                    ):
                        best = (j, (px, py))
                        break
                if best is not None:
                    j_hit, p_hit = best
                    pts_in[i + 1 : j_hit] = [p_hit]
                    hits += 1
                    changed = True
                else:
                    i += 1
        return hits

    smoothed_shortcuts = 0
    for _smooth_pass in range(3):
        pass_changes = 0
        for c_idx, (lyr, ncode, w, _, pts_c) in enumerate(pf_chains):
            if len(pts_c) < 3:
                continue
            hw = w * 0.5
            cur_pts = list(pts_c)

            # 1. Collapse multi-step staircases / jogs into single orthogonal or 45° segments
            c_hits = _collapse_shortcuts(cur_pts, lyr, ncode, hw, c_idx)
            c_hits += _merge_stairsteps(cur_pts, lyr, ncode, hw, c_idx)

            # 2. Replace orthogonal 90° bends with the largest DRC-clear 45° diagonal (up to 8 mm)
            i = 1
            while i < len(cur_pts) - 1:
                ax, ay = cur_pts[i - 1]
                bx, by = cur_pts[i]
                cx, cy = cur_pts[i + 1]
                dx1, dy1 = bx - ax, by - ay
                dx2, dy2 = cx - bx, cy - by
                l1 = math.hypot(dx1, dy1)
                l2 = math.hypot(dx2, dy2)
                is_ortho = (abs(dx1) < 1e-6 and abs(dy2) < 1e-6) or (
                    abs(dy1) < 1e-6 and abs(dx2) < 1e-6
                )
                if is_ortho and l1 >= 0.24 and l2 >= 0.24:
                    max_k = min(32, int(min(l1, l2) / 0.25 + 1e-6))
                    for k_step in range(max_k, 0, -1):
                        ch = k_step * 0.25
                        p1 = (
                            round(bx - (dx1 / l1) * ch, 3),
                            round(by - (dy1 / l1) * ch, 3),
                        )
                        p2 = (
                            round(bx + (dx2 / l2) * ch, 3),
                            round(by + (dy2 / l2) * ch, 3),
                        )
                        if _seg_clear(
                            lyr, ncode, hw, p1[0], p1[1], p2[0], p2[1], c_idx
                        ):
                            rep: list[tuple[float, float]] = []
                            if math.hypot(p1[0] - ax, p1[1] - ay) > 1e-4:
                                rep.append(p1)
                            if math.hypot(p2[0] - cx, p2[1] - cy) > 1e-4:
                                rep.append(p2)
                            cur_pts = cur_pts[:i] + rep + cur_pts[i + 1 :]
                            i += len(rep)
                            c_hits += 1
                            break
                    else:
                        i += 1
                else:
                    i += 1

            # 3. Re-collapse any newly aligned 45° / collinear segments and stair-steps
            if c_hits:
                c_hits += _collapse_shortcuts(cur_pts, lyr, ncode, hw, c_idx)
                c_hits += _merge_stairsteps(cur_pts, lyr, ncode, hw, c_idx)
                pts_c[:] = cur_pts
                chain_segs[c_idx] = [
                    (
                        pts_c[k][0],
                        pts_c[k][1],
                        pts_c[k + 1][0],
                        pts_c[k + 1][1],
                        hw,
                        ncode,
                    )
                    for k in range(len(pts_c) - 1)
                ]
                smoothed_shortcuts += c_hits
                pass_changes += c_hits
        if pass_changes == 0:
            break

    # Commit all smoothed PathFinder vias, tracks, and endpoint snaps to pcbnew board
    for ax_mm, ay_mm, net_item, ncode in pf_vias_to_add:
        tpl.add_via(board, ax_mm, ay_mm, net_item, diam=VIA_DIAM, drill=VIA_DRILL)
        router.mark_via_obstacle(ax_mm, ay_mm, VIA_OBS_R, ncode)
        router.mark_via_block_circle(ax_mm, ay_mm, VIA_HOLE_BLOCK_R)
    for lyr, ncode, w, net_item, pts_c in pf_chains:
        lid = pcbnew.B_Cu if lyr == 1 else pcbnew.F_Cu
        for k in range(len(pts_c) - 1):
            ax_mm, ay_mm = pts_c[k]
            bx_mm, by_mm = pts_c[k + 1]
            if math.hypot(bx_mm - ax_mm, by_mm - ay_mm) < 1e-4:
                continue
            tpl.add_track(board, lid, ax_mm, ay_mm, bx_mm, by_mm, w, net_item)
            router.mark_segment(lyr, ax_mm, ay_mm, bx_mm, by_mm, w, ncode)
    for el, ax_mm, ay_mm, bx_mm, by_mm, w, net_item, ncode in pf_snaps_to_add:
        lid = pcbnew.B_Cu if el == 1 else pcbnew.F_Cu
        tpl.add_track(board, lid, ax_mm, ay_mm, bx_mm, by_mm, w, net_item)
        router.mark_segment(el, ax_mm, ay_mm, bx_mm, by_mm, w, ncode)

    print(
        f"  Routing complete in {time.monotonic() - t0:.2f}s "
        f"(0 overloads, polished={polished} nets, smoothed={smoothed_shortcuts} bends)",
        flush=True,
    )

    # Connect SMD GND pads AFTER signal nets using safe clearance halo (with A* fallback)
    gnd_vias_grid: list[tuple[int, int]] = []
    seen_gnd_pads: set[tuple[int, int, int]] = set(pre_gnd_done)
    for _, lyr, px, py in gnd_smd_pads:
        gkey = (lyr, round(px * 100), round(py * 100))
        if gkey in seen_gnd_pads:
            continue
        seen_gnd_pads.add(gkey)
        pgx, pgy = router.to_grid(px, py)
        best_v: tuple[int, int] | None = None
        best_d2 = 1e9
        for r in range(3, 18):
            for dx in range(-r, r + 1):
                for dy in (-r, r) if abs(dx) < r else range(-r, r + 1):
                    vgx, vgy = pgx + dx, pgy + dy
                    if (
                        2 <= vgx < router.nx - 2
                        and 2 <= vgy < router.ny - 2
                        and router.can_place_via(vgx, vgy, gnd_code)
                        and router.line_passable(lyr, pgx, pgy, vgx, vgy, gnd_code)
                    ):
                        vx, vy = router.to_mm(vgx, vgy)
                        d2 = (vx - px) ** 2 + (vy - py) ** 2
                        if d2 < best_d2:
                            best_d2 = d2
                            best_v = (vgx, vgy)
            if best_v is not None:
                break
        if best_v is not None:
            vx, vy = router.to_mm(*best_v)
            tpl.add_track(
                board,
                pcbnew.B_Cu if lyr == 1 else pcbnew.F_Cu,
                px,
                py,
                vx,
                vy,
                TRACK_WIDTH,
                gnd_net,
            )
            tpl.add_via(board, vx, vy, gnd_net, diam=VIA_DIAM, drill=VIA_DRILL)
            router.mark_segment(lyr, px, py, vx, vy, TRACK_WIDTH, gnd_code)
            router.mark_via_obstacle(vx, vy, VIA_OBS_R, gnd_code)
            router.mark_via_block_circle(vx, vy, VIA_HOLE_BLOCK_R)
            gnd_vias_grid.append(best_v)
        else:
            # Fallback: route from SMD GND pad to the nearest open via cell via A*
            cand_targets: set[tuple[int, int, int]] = set()
            for r in range(3, 24):
                for dx in range(-r, r + 1):
                    for dy in (-r, r) if abs(dx) < r else range(-r, r + 1):
                        vgx, vgy = pgx + dx, pgy + dy
                        if (
                            2 <= vgx < router.nx - 2
                            and 2 <= vgy < router.ny - 2
                            and router.can_place_via(vgx, vgy, gnd_code)
                        ):
                            cand_targets.add((lyr, vgx, vgy))
                if len(cand_targets) >= 12:
                    break
            if cand_targets:
                path = _manhattan_route(
                    router,
                    [(lyr, pgx, pgy)],
                    cand_targets,
                    gnd_code,
                    via_cost=50.0,
                    max_expansions=30000,
                )
                if path is not None:
                    merged = tpl._merge_collinear_path(path)
                    sx_mm, sy_mm = router.to_mm(pgx, pgy)
                    if math.hypot(px - sx_mm, py - sy_mm) > 0.02:
                        lid = pcbnew.B_Cu if lyr == 1 else pcbnew.F_Cu
                        tpl.add_track(
                            board, lid, px, py, sx_mm, sy_mm, TRACK_WIDTH, gnd_net
                        )
                        router.mark_segment(
                            lyr, px, py, sx_mm, sy_mm, TRACK_WIDTH, gnd_code
                        )
                    for p_idx in range(len(merged) - 1):
                        l_a, gxa, gya = merged[p_idx]
                        l_b, gxb, gyb = merged[p_idx + 1]
                        ax_mm, ay_mm = router.to_mm(gxa, gya)
                        bx_mm, by_mm = router.to_mm(gxb, gyb)
                        if l_a == l_b:
                            lid = pcbnew.B_Cu if l_a == 1 else pcbnew.F_Cu
                            tpl.add_track(
                                board,
                                lid,
                                ax_mm,
                                ay_mm,
                                bx_mm,
                                by_mm,
                                TRACK_WIDTH,
                                gnd_net,
                            )
                            router.mark_segment(
                                l_a, ax_mm, ay_mm, bx_mm, by_mm, TRACK_WIDTH, gnd_code
                            )
                    _, vgx, vgy = merged[-1]
                    vx, vy = router.to_mm(vgx, vgy)
                    tpl.add_via(board, vx, vy, gnd_net, diam=VIA_DIAM, drill=VIA_DRILL)
                    router.mark_via_obstacle(vx, vy, VIA_OBS_R, gnd_code)
                    router.mark_via_block_circle(vx, vy, VIA_HOLE_BLOCK_R)
                    gnd_vias_grid.append((vgx, vgy))

    # Board-wide GND stitching vias (~6.5 mm grid) inside T-shaped board & clear of QR / U3 heatsink
    hx0, hy0, hx1, hy1 = U3_HEATSINK_RECT_MM
    gx_step = round(6.5 / router.step)
    for gy in range(8, router.ny - 8, gx_step):
        for gx in range(8, router.nx - 8, gx_step):
            vx, vy = router.to_mm(gx, gy)
            if not _is_inside_board_margin(vx, vy, 1.5):
                continue
            if (hx0 - 0.6) <= vx <= (hx1 + 0.6) and (hy0 - 0.6) <= vy <= (hy1 + 0.6):
                continue
            if router.can_place_via(gx, gy, gnd_code, via_diam=0.60):
                tpl.add_via(board, vx, vy, gnd_net, diam=0.60, drill=VIA_DRILL)
                router.mark_via_obstacle(
                    vx,
                    vy,
                    max(0.60 * 0.5 + CLEARANCE, VIA_DRILL * 0.5 + 0.25)
                    + TRACK_WIDTH * 0.5
                    + 0.03,
                    gnd_code,
                )
                router.mark_via_block_circle(vx, vy, VIA_HOLE_BLOCK_R)

    pruned_gnd = _prune_dangling_gnd_tracks(board, gnd_code)
    if pruned_gnd:
        print(f"  Pruned {pruned_gnd} dangling GND track tails", flush=True)

    _pour_gnd_zones(
        board,
        gnd_net,
        net_items["LDO_5V"],
        router,
        edge_clearance=EDGE_CLEARANCE,
        clearance=CLEARANCE,
    )
    # Verify U1's B.Cu heatsink/GND pad is directly continuous with the main B.Cu GND plane
    u1_pt = pcbnew.VECTOR2I(pcbnew.FromMM(ux), pcbnew.FromMM(uy))
    u1_b_area = 0.0
    for z in board.Zones():
        if z.GetNetCode() == gnd_code and z.GetLayer() == pcbnew.B_Cu:
            ps = z.GetFilledPolysList(pcbnew.B_Cu)
            for i in range(ps.OutlineCount()):
                ol = ps.Outline(i)
                sub = pcbnew.SHAPE_POLY_SET()
                sub.AddOutline(ol)
                if sub.Contains(u1_pt):
                    u1_b_area = ol.Area() / 1e12
                    break
    assert u1_b_area > 5000.0, (
        f"U1 B.Cu GND pad is isolated (area={u1_b_area:.1f} mm², expected main plane > 5000 mm²)"
    )
    print(
        f"  U1 B.Cu GND continuity verified: main plane area={u1_b_area:.1f} mm²",
        flush=True,
    )
    return router


def _verify_power_trunks(
    board: pcbnew.BOARD, footprints: dict[str, pcbnew.FOOTPRINT]
) -> None:
    """Enforce >= 0.60 mm trunk width and >= 0.70 mm via rules via power_trunk_check."""
    tracks_by_net: dict[str, list[ptc.TrackSeg]] = {}
    vias_by_net: dict[str, list[ptc.ViaInfo]] = {}
    for trk in board.GetTracks():
        nname = trk.GetNetname()
        if isinstance(trk, pcbnew.PCB_VIA):
            pos = trk.GetPosition()
            vias_by_net.setdefault(nname, []).append(
                ptc.ViaInfo(
                    x=pcbnew.ToMM(pos.x),
                    y=pcbnew.ToMM(pos.y),
                    diam=pcbnew.ToMM(trk.GetWidth(pcbnew.F_Cu)),
                    drill=pcbnew.ToMM(trk.GetDrill()),
                )
            )
        else:
            st = trk.GetStart()
            en = trk.GetEnd()
            tracks_by_net.setdefault(nname, []).append(
                ptc.TrackSeg(
                    layer=0 if trk.GetLayer() == pcbnew.F_Cu else 1,
                    x0=pcbnew.ToMM(st.x),
                    y0=pcbnew.ToMM(st.y),
                    x1=pcbnew.ToMM(en.x),
                    y1=pcbnew.ToMM(en.y),
                    width=pcbnew.ToMM(trk.GetWidth()),
                )
            )

    def fp_pad(ref: str, pin: str) -> tuple[str, float, float]:
        pad = next(p for p in footprints[ref].Pads() if p.GetNumber() == pin)
        px, py = _pad_center_mm(pad)
        return (f"{ref}.{pin}", px, py)

    trunk_specs = [
        ptc.TrunkSpec(
            net="VIN_RAW",
            required_endpoints=[fp_pad("J4", "1"), fp_pad("D1", "2")],
            min_width=0.60,
            min_via_diam=0.70,
            min_via_drill=0.35,
            tht_points=[fp_pad("J4", "1")[1:]],
        ),
        ptc.TrunkSpec(
            net="VIN",
            required_endpoints=[
                fp_pad("D1", "1"),
                fp_pad("C13", "1"),
                fp_pad("U3", "3"),
            ],
            min_width=0.60,
            min_via_diam=0.70,
            min_via_drill=0.35,
        ),
        ptc.TrunkSpec(
            net="LDO_5V",
            required_endpoints=[fp_pad("U3", "2"), fp_pad("C14", "1")],
            min_width=0.60,
            min_via_diam=0.70,
            min_via_drill=0.35,
        ),
        ptc.TrunkSpec(
            net="VBUS",
            required_endpoints=[fp_pad("C19", "1"), fp_pad("F1", "1")],
            min_width=0.60,
            min_via_diam=0.70,
            min_via_drill=0.35,
        ),
        ptc.TrunkSpec(
            net="VBUS_FUSED",
            required_endpoints=[
                fp_pad("F1", "2"),
                fp_pad("R29", "1"),
                fp_pad("U7", "6"),
            ],
            min_width=0.60,
            min_via_diam=0.70,
            min_via_drill=0.35,
            stub_endpoints=[fp_pad("U7", "6")[1:]],
            max_stub_len=3.0,
        ),
        ptc.TrunkSpec(
            net="HUB_VCC5",
            required_endpoints=[fp_pad("R29", "2"), fp_pad("U4", "11")],
            min_width=0.60,
            min_via_diam=0.70,
            min_via_drill=0.35,
        ),
        ptc.TrunkSpec(
            net="+5V_LOCAL",
            required_endpoints=[fp_pad("J3", "1"), fp_pad("C32", "1")],
            min_width=0.60,
            min_via_diam=0.70,
            min_via_drill=0.35,
            tht_points=[fp_pad("J3", "1")[1:]],
        ),
        ptc.TrunkSpec(
            net="+5V_STACK",
            required_endpoints=[fp_pad("H701", "2"), fp_pad("J3", "2")],
            min_width=0.60,
            min_via_diam=0.70,
            min_via_drill=0.35,
            tht_points=[
                fp_pad("H701", "2")[1:],
                fp_pad("J3", "2")[1:],
                fp_pad("TP5", "1")[1:],
            ],
        ),
        ptc.TrunkSpec(
            net="+5V",
            required_endpoints=[
                fp_pad("C9", "1"),
                fp_pad("C34", "1"),
                fp_pad("C35", "1"),
                fp_pad("FB1", "1"),
                fp_pad("U9", "2"),
                fp_pad("U9", "7"),
            ],
            min_width=0.60,
            min_via_diam=0.70,
            min_via_drill=0.35,
            stub_endpoints=[fp_pad("U9", "2")[1:], fp_pad("U9", "7")[1:]],
            max_stub_len=3.0,
        ),
    ]
    low_specs = [ptc.LowCurrentSpec(net=n, min_width=0.25) for n in LOW_CURRENT_RAILS]
    errors = ptc.verify_trunk_specs(tracks_by_net, vias_by_net, trunk_specs, low_specs)
    if errors:
        raise RuntimeError(
            "Power trunk verification failed:\n  - " + "\n  - ".join(errors)
        )


def _annotate_silkscreen(
    board: pcbnew.BOARD,
    footprints: dict[str, pcbnew.FOOTPRINT],
    comps: dict[str, dict],
) -> None:
    """Apply collision-free F.SilkS labels, B.SilkS QR/URL, polarity dots, and B.Fab notes."""
    grid = sa.SilkGrid(
        board,
        footprints=footprints,
        board_bounds=(BOARD_X0, BOARD_Y0, BOARD_X1, BOARD_Y1),
    )

    # Reserve non-rectangular bottom cutouts and rounded corners on both silkscreen sides
    ec = grid.edge_clearance
    for side in (0, 1):
        grid.reserve_keepout(side, BOARD_X0, BOARD_MAIN_Y1 - ec, TAB_X0 + ec, BOARD_Y1)
        grid.reserve_keepout(side, TAB_X1 - ec, BOARD_MAIN_Y1 - ec, BOARD_X1, BOARD_Y1)
        # Main corners (R=2.0 mm) + tab bottom corners (R=2.54 mm)
        grid.reserve_keepout(side, BOARD_X0, BOARD_Y0, BOARD_X0 + 2.5, BOARD_Y0 + 2.5)
        grid.reserve_keepout(side, BOARD_X1 - 2.5, BOARD_Y0, BOARD_X1, BOARD_Y0 + 2.5)
        grid.reserve_keepout(
            side, BOARD_X0, BOARD_MAIN_Y1 - 2.5, BOARD_X0 + 2.5, BOARD_MAIN_Y1
        )
        grid.reserve_keepout(
            side, BOARD_X1 - 2.5, BOARD_MAIN_Y1 - 2.5, BOARD_X1, BOARD_MAIN_Y1
        )
        grid.reserve_keepout(side, TAB_X0, TAB_Y1 - 3.0, TAB_X0 + 3.0, TAB_Y1)
        grid.reserve_keepout(side, TAB_X1 - 3.0, TAB_Y1 - 3.0, TAB_X1, TAB_Y1)

    # 5x5 mm JLCPCB QR placeholder + repo URL on B.SilkS (underside)
    qx0, qy0, qx1, qy1 = QR_RECT_MM
    ok_qr = sa.place_silk_rect(
        grid, board, 1, qx0, qy0, qx1, qy1, filled=True, width=0.15, reserve_margin=0.4
    )
    assert ok_qr, f"Failed to place B.SilkS QR box at {QR_RECT_MM}"
    sa.place_board_label(
        grid,
        board,
        1,
        REPO_URL,
        target=(70.0, 86.0),
        height=1.00,
        thickness=0.18,
        max_distance=10.0,
        rotations=(0.0,),
    )
    sa.place_board_label(
        grid,
        board,
        1,
        "BRAVO M7 REV 1.0",
        target=(70.0, 82.5),
        height=1.20,
        thickness=0.20,
        max_distance=10.0,
        rotations=(0.0,),
    )

    # Board title and header helper markings on F.SilkS
    sa.place_board_label(
        grid,
        board,
        0,
        "BRAVO M7 REV 1.0",
        target=(70.0, 71.0),
        height=1.20,
        thickness=0.20,
        max_distance=12.0,
        rotations=(0.0,),
    )
    sa.place_board_label(
        grid,
        board,
        0,
        "H701 LH",
        target=(7.62, 18.0),
        height=1.00,
        thickness=0.18,
        max_distance=6.0,
    )
    sa.place_board_label(
        grid,
        board,
        0,
        "H702 RH",
        target=(132.08, 18.0),
        height=1.00,
        thickness=0.18,
        max_distance=6.0,
    )

    # Label all 40 pins of H701 (LH) and all 40 pins of H702 (RH) on F.SilkS for debugging
    def _hdr_pin_label(net_name: str) -> str:
        if not net_name or net_name.startswith("unconnected-"):
            return "NC"
        clean = net_name.lstrip("/")
        return "5V_S" if clean == "+5V_STACK" else clean

    for hdr_ref in ("H701", "H702"):
        hdr_fp = footprints[hdr_ref]
        hdr_bb = hdr_fp.GetBoundingBox(False, False)
        x_left = pcbnew.ToMM(hdr_bb.GetLeft())
        x_right = pcbnew.ToMM(hdr_bb.GetRight())
        for pad in sorted(hdr_fp.Pads(), key=lambda p: int(p.GetNumber())):
            pnum = int(pad.GetNumber())
            py = pcbnew.ToMM(pad.GetPosition().y)
            lbl = _hdr_pin_label(pad.GetNetname())
            tw, _ = grid.measure_text(lbl, 0.80, 0.15)
            tx = (
                (x_left - 0.25 - tw * 0.5)
                if (pnum % 2 == 1)
                else (x_right + 0.25 + tw * 0.5)
            )
            placed = sa.place_board_label(
                grid,
                board,
                0,
                lbl,
                target=(tx, py),
                height=0.80,
                thickness=0.15,
                max_distance=1.5,
                step=0.20,
                rotations=(0.0,),
            )
            assert placed is not None, (
                f"Failed to place {hdr_ref} pin {pnum} ({lbl}) label on F.SilkS"
            )

    # J1 SWD header pin labels on both F.SilkS (top) and B.SilkS (bottom), aligned below each pin
    j1_fp = footprints["J1"]
    j1_pin_names = {"1": "GND", "2": "SWCLK", "3": "SWDIO", "4": "+5V"}
    for pad in j1_fp.Pads():
        pnum = pad.GetNumber()
        if pnum not in j1_pin_names:
            continue
        px = pcbnew.ToMM(pad.GetPosition().x)
        py = pcbnew.ToMM(pad.GetPosition().y)
        for side in (0, 1):
            placed = sa.place_board_label(
                grid,
                board,
                side,
                j1_pin_names[pnum],
                target=(px, py + 4.4),
                height=0.80,
                thickness=0.15,
                max_distance=1.5,
                step=0.25,
                rotations=(90.0,),
            )
            assert placed is not None, (
                f"Failed to place J1 pin {pnum} ({j1_pin_names[pnum]}) label on side {side}"
            )
    j1_cx = sum(pcbnew.ToMM(p.GetPosition().x) for p in j1_fp.Pads()) / 4.0
    j1_py = pcbnew.ToMM(j1_fp.Pads()[0].GetPosition().y)
    sa.place_board_label(
        grid,
        board,
        1,
        "J1 SWD",
        target=(j1_cx, j1_py + 8.0),
        height=0.85,
        thickness=0.15,
        max_distance=3.0,
        rotations=(0.0,),
    )

    # J3 STACK PWR underside label on B.SilkS so it is readable from the bottom of the stack
    j3_fp = footprints["J3"]
    j3_cx = sum(pcbnew.ToMM(p.GetPosition().x) for p in j3_fp.Pads()) / 2.0
    j3_py = pcbnew.ToMM(j3_fp.Pads()[0].GetPosition().y)
    sa.place_board_label(
        grid,
        board,
        1,
        "J3 STACK PWR",
        target=(j3_cx, j3_py + 3.5),
        height=0.85,
        thickness=0.15,
        max_distance=3.0,
        rotations=(0.0,),
    )

    # Place Reference / Value labels within strict local tether bounds (<=3.5 SMD / <=6.0 THT)
    # H701 and H702 already have horizontal top header labels ("H701 LH", "H702 RH")
    skip_refs = {
        "MH1",
        "MH2",
        "MH3",
        "MH4",
        "FID1",
        "FID2",
        "FID3",
        "FID4",
        "H701",
        "H702",
    }
    failed_labels: list[str] = []
    for ref, fp in sorted(footprints.items()):
        if ref in skip_refs:
            fp.Reference().SetLayer(pcbnew.F_Fab)
            fp.Reference().SetVisible(False)
            fp.Value().SetLayer(pcbnew.F_Fab)
            fp.Value().SetVisible(False)
            continue
        custom_silk = comps[ref]["fields"].get("Silkscreen", "")
        val_txt = custom_silk or fp.GetValue()
        val_only_mode = "auto" if sa.is_passive_ref(ref) else False
        tether_lim = (
            sa.MAX_SMD_TETHER_MM if sa.is_smd_footprint(fp) else sa.MAX_THT_TETHER_MM
        )
        res = sa.place_ref_val_pair(
            grid,
            fp,
            val_txt,
            val_only=val_only_mode,
            height=0.80,
            thickness=0.15,
            step=0.25,
            max_radius=tether_lim,
            max_edge_distance=tether_lim,
        )
        if res is None:
            failed_labels.append(ref)

    if failed_labels:
        print(
            f"  WARNING: {len(failed_labels)} label(s) could not place within tether: {failed_labels}",
            flush=True,
        )

    # Add Pin-1 / cathode polarity dots for QFN, SSOP, SOIC, SOT, LEDs, Diode
    for ref in (
        "U1",
        "U4",
        "U8",
        "U10",
        "U11",
        "U7",
        "U9",
        "U2",
        "U5",
        "D1",
        "D2",
        "D3",
        "D4",
    ):
        fp = footprints.get(ref)
        if fp is None:
            continue
        pin1 = next((p for p in fp.Pads() if p.GetNumber() in ("1", "K")), None)
        if pin1 is not None:
            px, py = _pad_center_mm(pin1)
            sa.place_silk_dot(
                grid, board, 0, targets=(px, py), radius=0.25, max_search=3.0
            )

    # Standard JLCPCB fabrication notes on B.Fab below the bottom tab
    sa.add_standard_fab_notes(board, 70.0, 109.5)


def _sync_schematic_parity(
    board: pcbnew.BOARD,
    footprints: dict[str, pcbnew.FOOTPRINT],
    comps: dict[str, dict],
    nets: list[dict],
    sch_path: pathlib.Path,
) -> None:
    """Align footprint FPIDs, fiducial DNP attrs, and net names to `bravo_m7.kicad_sch`."""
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
                "kicad-cli",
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

    # Assign single-pin unconnected-(...) schematic nets for 100% --schematic-parity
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
    regenerate_silk: bool = False,
) -> pathlib.Path:
    """Create, populate, route, pour, annotate, and save bravo_m7.kicad_pcb."""
    comps, nets = tpl.parse_netlist(net_path)
    sch_uuids = tpl.parse_schematic_unit1_uuids(sch_path)

    board = tpl.create_base_board(
        out_path,
        BOARD_X0,
        BOARD_Y0,
        BOARD_X1,
        BOARD_Y1,
        title="Bravo M7 Controller Rebuild",
        revision="1.0",
        date="2026-12-10",
        company="Bravo Project",
        track_width=TRACK_WIDTH,
        clearance=CLEARANCE,
        via_diam=VIA_DIAM,
        via_drill=VIA_DRILL,
        edge_clearance=EDGE_CLEARANCE,
        set_board_origin=True,
    )
    _add_board_outline(board)
    # Match JLCPCB drill-to-copper capability (0.18 mm) for stock USB-C HC-TYPE-C-16P-01A
    # whose internal A1/B12 pad-to-NPTH distance is 0.1847 mm.
    board.GetDesignSettings().m_HoleClearance = pcbnew.FromMM(0.18)

    placements = _board_placements()
    missing_refs = sorted(set(comps) - set(placements))
    extra_refs = sorted(set(placements) - set(comps))
    assert not missing_refs, f"Netlist parts missing PCB coordinates: {missing_refs}"
    assert not extra_refs, f"PCB placements missing from netlist: {extra_refs}"

    print("Step 1/5: Populate footprints & verify mechanical geometry...", flush=True)
    footprints = tpl.populate_footprints(
        board, comps, placements, sch_uuids=sch_uuids, show_ref=False
    )
    net_items, _ = tpl.assign_nets(board, footprints, nets)
    _verify_mechanical_geometry(board, footprints)
    print("Step 2/5: Fanout fine-pitch ICs & route nets (PathFinder)...", flush=True)
    _route_all_nets(board, footprints, net_items)
    print("Step 3/5: Verify power trunks...", flush=True)
    _verify_power_trunks(board, footprints)
    print("Step 4/5: Annotate silkscreen & fab notes...", flush=True)
    if SILK_LAYOUT_PATH.exists() and not regenerate_silk:
        sl.apply_silk_layout_file(board, SILK_LAYOUT_PATH, add_fab_notes=True)
    else:
        _annotate_silkscreen(board, footprints, comps)
    print(
        "Step 5/5: Sync schematic parity, build connectivity & save PCB...", flush=True
    )
    _sync_schematic_parity(board, footprints, comps, nets, sch_path)

    board.BuildConnectivity()
    board.Save(str(out_path))
    print(
        f"Generated PCB: {out_path} ({len(footprints)} footprints, "
        f"{len(list(board.GetTracks()))} track/via items)"
    )
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--net", type=pathlib.Path, default=HERE / "bravo_m7.net")
    parser.add_argument("--sch", type=pathlib.Path, default=HERE / "bravo_m7.kicad_sch")
    parser.add_argument("--out", type=pathlib.Path, default=HERE / "bravo_m7.kicad_pcb")
    parser.add_argument(
        "--regenerate-silk",
        action="store_true",
        help="Ignore silk_layout.json and regenerate silkscreen procedurally.",
    )
    args = parser.parse_args()
    build_board(
        args.net,
        args.sch,
        args.out,
        regenerate_silk=args.regenerate_silk,
    )


if __name__ == "__main__":
    main()
