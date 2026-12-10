#!/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
"""Generate and verify the Bravo M7 Controller Rebuild 2-layer KiCad 10 PCB.

Must be run with KiCad's bundled Python 3.9 interpreter (`pcbnew`).
Produces `bravo_m7.kicad_pcb` matching the exact 139.70 x 91.44 mm Bravo stack
form factor (M2-M6 compatible), 4x M3 mounting holes, H701/H702 2x20 headers,
single-sided F.Cu SMT assembly, 9 EP thermal vias under U1, verified >= 0.60 mm
power trunks, F.Cu/B.Cu GND pours, and collision-free JLCPCB silkscreen/fab notes.
"""

from __future__ import annotations

import argparse
import heapq
import math
import pathlib
import sys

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

BOARD_X0 = 0.0
BOARD_Y0 = 0.0
BOARD_X1 = 139.70
BOARD_Y1 = 91.44

TRACK_WIDTH = 0.18
CLEARANCE = 0.14
EDGE_CLEARANCE = 0.40
VIA_DIAM = 0.50
VIA_DRILL = 0.30
VIA_OBS_R = VIA_DIAM * 0.5 + CLEARANCE + TRACK_WIDTH * 0.5

TRUNK_NETS = (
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
TRUNK_WIDTH = 0.65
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

# Keepouts for silkscreen / routing: 5x5 mm JLCPCB QR placeholder on F.SilkS
QR_RECT_MM = (118.0, 26.0, 123.0, 31.0)


def _board_placements() -> dict[str, tuple[float, float, float, bool]]:
    """Return {ref: (x_mm, y_mm, rot_deg, is_back)} for all 102 parts.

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
        "J4": (22.00, 13.75, -90.0, False),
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
        # Power Muxes (U7: LDO_5V/VBUS_FUSED -> +5V_LOCAL, U9: +5V_LOCAL/+5V_STACK -> +5V)
        "C22": (39.50, 22.00, 90.0, False),
        "C20": (39.50, 27.00, 90.0, False),
        "U7": (45.00, 24.00, 0.0, False),
        "R21": (51.50, 20.50, 0.0, False),
        "R22": (51.50, 24.00, 0.0, False),
        "R23": (51.50, 27.50, 0.0, False),
        "J3": (57.50, 12.50, 0.0, False),
        "U9": (58.50, 24.00, 0.0, False),
        "C32": (64.00, 21.00, 90.0, False),
        "C33": (64.00, 26.00, 90.0, False),
        "R24": (55.50, 30.00, 0.0, False),
        "R25": (60.00, 30.00, 0.0, False),
        "R26": (64.50, 30.00, 0.0, False),
        # SL2.1A USB Hub + 12 MHz Crystal + Decoupling + 3.3V Clamp
        "U4": (77.00, 14.50, 180.0, False),
        "Y2": (68.00, 16.50, 0.0, False),
        "R29": (70.00, 8.50, 0.0, False),
        "C24": (74.00, 6.00, 90.0, False),
        "C25": (76.50, 6.00, 90.0, False),
        "C26": (80.00, 6.00, 90.0, False),
        "C27": (82.50, 6.00, 90.0, False),
        "C28": (86.00, 6.00, 90.0, False),
        "C29": (88.50, 6.00, 90.0, False),
        "D5": (86.50, 19.50, 0.0, False),
        "R1": (91.00, 19.50, 90.0, False),
        "R17": (83.00, 25.00, 90.0, False),
        "R16": (86.50, 25.00, 90.0, False),
        # CH340N USB-UART Bridge
        "U8": (99.00, 12.50, 0.0, False),
        "C30": (94.00, 17.50, 90.0, False),
        "C31": (98.50, 19.50, 0.0, False),
        "R27": (104.50, 17.00, 0.0, False),
        "R28": (104.50, 19.50, 0.0, False),
        # Top-Right: +3V3 LDO (U2) + CJ431 Shunt Clamp (U6) + Bulk Caps + Power LEDs
        "C9": (111.00, 7.00, 90.0, False),
        "C11": (114.50, 7.00, 90.0, False),
        "U2": (112.50, 13.00, 0.0, False),
        "C12": (117.50, 13.00, 90.0, False),
        "R20": (112.00, 18.50, 0.0, False),
        "U6": (117.00, 19.00, 0.0, False),
        "R18": (112.00, 22.00, 0.0, False),
        "R19": (117.00, 22.50, 0.0, False),
        "R12": (122.00, 15.00, 90.0, False),
        "D3": (122.00, 19.50, 90.0, False),
        "R14": (125.50, 15.00, 90.0, False),
        "D4": (125.50, 19.50, 90.0, False),
        # Center: PY32F071R1BU6TR MCU + 24 MHz Crystal + Decoupling
        "U1": (70.00, 48.00, 0.0, False),
        "Y1": (53.00, 46.50, 0.0, False),
        "C4": (53.00, 41.50, 0.0, False),
        "C5": (53.00, 51.50, 0.0, False),
        "FB1": (53.50, 63.50, 0.0, False),
        "C3": (58.00, 63.50, 90.0, False),
        "C1": (79.00, 63.50, 0.0, False),
        "C2": (66.50, 32.50, 0.0, False),
        "C17": (71.50, 32.50, 0.0, False),
        # Left Flank: U11 MCP23S17 (addr 0b001, ADD0-15) facing H701 (rot=180 aligns ADD0..7 top->down with H701)
        "U11": (29.00, 46.00, 180.0, False),
        "C35": (40.50, 56.50, 90.0, False),
        "R31": (43.00, 63.50, 90.0, False),
        "R32": (46.00, 63.50, 90.0, False),
        # Right Flank: U10 MCP23S17 (addr 0b000, A0-7 / B0-7) facing H702
        "U10": (108.00, 48.00, 0.0, False),
        "R30": (101.00, 61.50, 90.0, False),
        "C34": (104.50, 35.50, 90.0, False),
        # Bottom Row: User Switches, SWD Header, Guards, Status LED, Test Points (vertical 0402s prevent Y-channel pinching)
        "SW3": (24.00, 77.50, 0.0, False),
        "R4": (30.50, 77.50, 90.0, False),
        "R15": (33.50, 77.50, 90.0, False),
        "SW2": (40.00, 77.50, 0.0, False),
        "R13": (46.00, 77.50, 90.0, False),
        "C16": (49.00, 77.50, 90.0, False),
        "J1": (62.50, 81.50, 270.0, False),
        "SW701": (74.00, 77.50, 0.0, False),
        "R701": (80.00, 77.50, 90.0, False),
        "C36": (83.00, 77.50, 90.0, False),
        "SW703": (90.00, 77.50, 0.0, False),
        "R702": (96.00, 77.50, 90.0, False),
        "R34": (99.00, 77.50, 90.0, False),
        "R33": (107.00, 77.50, 90.0, False),
        "D2": (115.50, 76.50, 90.0, False),
        "R9": (115.50, 81.50, 90.0, False),
        "TP1": (24.00, 85.50, 0.0, False),
        "TP2": (33.00, 85.50, 0.0, False),
        "TP3": (42.00, 85.50, 0.0, False),
        "TP4": (82.00, 85.50, 0.0, False),
        "TP5": (91.00, 85.50, 0.0, False),
        "TP6": (100.00, 85.50, 0.0, False),
    }


def _pad_center_mm(pad: pcbnew.PAD) -> tuple[float, float]:
    pos = pad.GetPosition()
    return (pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y))


def _verify_mechanical_geometry(
    board: pcbnew.BOARD, footprints: dict[str, pcbnew.FOOTPRINT]
) -> None:
    """Assert exact Bravo M2-M6 board outline, mounting holes, and H701/H702 pads."""
    edges = [
        item for item in board.GetDrawings() if item.GetLayer() == pcbnew.Edge_Cuts
    ]
    assert len(edges) == 1, f"Expected single Edge.Cuts rect, got {len(edges)}"
    bb = edges[0].GetBoundingBox()
    w = pcbnew.ToMM(bb.GetWidth())
    h = pcbnew.ToMM(bb.GetHeight())
    assert abs(w - 139.70) < 0.25 and abs(h - 91.44) < 0.25, (
        f"Unexpected board dims {w:.2f}x{h:.2f} mm"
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

    Odd pins stay on F.Cu reaching offset 8.00 mm on 1.00 mm pitch.
    Even pins exit radially, splay onto 1.00 mm pitch (offset 0.50 mm from odd traces),
    drop a 0.50/0.30 mm via at offset 6.50 mm to B.Cu, and extend to 8.00 mm on B.Cu.
    GND perimeter pads connect directly inward to U1 pad 65 EP.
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
                # Connect perimeter GND pad orthogonally inward to pad 65 EP.
                if axis == "y":
                    tx_ep = ux - 2.50 if out_dir < 0 else ux + 2.50
                    add_seg(0, px, py, tx_ep, py, 0.20, "GND")
                else:
                    ty_ep = uy + 2.50 if out_dir > 0 else uy - 2.50
                    add_seg(0, px, py, px, ty_ep, 0.20, "GND")
                continue

            # Tangential index within side: k=0..15.
            # Order along increasing tangential coord on each side:
            if side_idx == 0:
                idx = k  # y increases: -3.0 .. +3.0
                lat_origin = uy
            elif side_idx == 1:
                idx = k  # x increases: -3.0 .. +3.0
                lat_origin = ux
            elif side_idx == 2:
                idx = 15 - k  # y increases: -3.0 .. +3.0
                lat_origin = uy
            else:
                idx = 15 - k  # x increases: -3.0 .. +3.0
                lat_origin = ux

            # Echelon / pyramid radial fanout: 2.00 mm per-layer spacing (1.00 mm alternating),
            # outer pins stop at 8.75 mm while inner pins step cleanly past them up to 11.75 mm
            # so horizontal/vertical bus exits never block center neighbors!
            g = idx // 2
            step_rank = min(g, 7 - g)  # 0 at corners -> 3 at middle
            tip_dist = 8.75 + step_rank * 1.00
            if idx % 2 == 0:
                lat_target = lat_origin + (-7.25 + g * 2.00)
                layer_out = 0
                mid_dist = 5.00
                elbow_dist = 8.25
            else:
                lat_target = lat_origin + (-6.25 + g * 2.00)
                layer_out = 1
                via_dist = 7.25
                mid_dist = 5.00

            w = 0.16
            if axis == "y":
                xm = ux + out_dir * mid_dist
                add_seg(0, px, py, xm, py, w, nname)
                if layer_out == 0:
                    xe = ux + out_dir * elbow_dist
                    xt = ux + out_dir * tip_dist
                    add_seg(0, xm, py, xe, lat_target, w, nname)
                    add_seg(0, xe, lat_target, xt, lat_target, w, nname)
                    endpoints[("U1", pnum)] = (0, xt, lat_target)
                else:
                    xv = ux + out_dir * via_dist
                    xt = ux + out_dir * tip_dist
                    add_seg(0, xm, py, xv, lat_target, w, nname)
                    tpl.add_via(
                        board,
                        xv,
                        lat_target,
                        net_items[nname],
                        diam=VIA_DIAM,
                        drill=VIA_DRILL,
                    )
                    pre_vias.append((xv, lat_target, net_items[nname].GetNetCode()))
                    add_seg(1, xv, lat_target, xt, lat_target, 0.20, nname)
                    endpoints[("U1", pnum)] = (1, xt, lat_target)
            else:
                ym = uy + out_dir * mid_dist
                add_seg(0, px, py, px, ym, w, nname)
                if layer_out == 0:
                    ye = uy + out_dir * elbow_dist
                    yt = uy + out_dir * tip_dist
                    add_seg(0, px, ym, lat_target, ye, w, nname)
                    add_seg(0, lat_target, ye, lat_target, yt, w, nname)
                    endpoints[("U1", pnum)] = (0, lat_target, yt)
                else:
                    yv = uy + out_dir * via_dist
                    yt = uy + out_dir * tip_dist
                    add_seg(0, px, ym, lat_target, yv, w, nname)
                    tpl.add_via(
                        board,
                        lat_target,
                        yv,
                        net_items[nname],
                        diam=VIA_DIAM,
                        drill=VIA_DRILL,
                    )
                    pre_vias.append((lat_target, yv, net_items[nname].GetNetCode()))
                    add_seg(1, lat_target, yv, lat_target, yt, 0.20, nname)
                    endpoints[("U1", pnum)] = (1, lat_target, yt)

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
    """Break out 0.65 mm pitch SSOP-28 pads cleanly onto 1.00 mm spacing (2.00 mm per layer).

    Works for both 0/180 (horizontal fanout) and 90/270 (vertical fanout) orientations.
    """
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
        k = (pi - 1) if pi <= 14 else (28 - pi)  # 0..13 from pin-1 end to pin-14 end
        ncode = net_items[nname].GetNetCode()
        if rot in (0, 180):
            # Horizontal pin exit along +-X; splay along Y with pyramid echelon step
            out_dir = 1.0 if px > ix else -1.0
            tan_sign = 1.0 if rot == 0 else -1.0
            xm = _snap_grid(ix + out_dir * 4.75)
            sy = _snap_grid(iy + tan_sign * (-6.50 + k * 1.00))
            echelon = min(k // 2, 6 - (k // 2)) * 0.50
            tpl.add_track(board, pcbnew.F_Cu, px, py, xm, py, 0.18, net_items[nname])
            pre_segs.append((0, px, py, xm, py, 0.18, ncode))
            if k % 2 == 0:
                xe = _snap_grid(ix + out_dir * 7.75)
                tx = _snap_grid(ix + out_dir * (8.00 + echelon))
                tpl.add_track(
                    board, pcbnew.F_Cu, xm, py, xe, sy, 0.18, net_items[nname]
                )
                tpl.add_track(
                    board, pcbnew.F_Cu, xe, sy, tx, sy, 0.18, net_items[nname]
                )
                pre_segs.append((0, xm, py, xe, sy, 0.18, ncode))
                pre_segs.append((0, xe, sy, tx, sy, 0.18, ncode))
                endpoints[(ref, pnum)] = (0, tx, sy)
            else:
                vx = _snap_grid(ix + out_dir * 6.25)
                tx = _snap_grid(ix + out_dir * (8.00 + echelon))
                tpl.add_track(
                    board, pcbnew.F_Cu, xm, py, vx, sy, 0.18, net_items[nname]
                )
                pre_segs.append((0, xm, py, vx, sy, 0.18, ncode))
                tpl.add_via(
                    board, vx, sy, net_items[nname], diam=VIA_DIAM, drill=VIA_DRILL
                )
                pre_vias.append((vx, sy, ncode))
                tpl.add_track(
                    board, pcbnew.B_Cu, vx, sy, tx, sy, 0.20, net_items[nname]
                )
                pre_segs.append((1, vx, sy, tx, sy, 0.20, ncode))
                endpoints[(ref, pnum)] = (1, tx, sy)
        else:
            # Vertical pin exit along +-Y; splay along X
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
        tpl.add_track(board, pcbnew.F_Cu, px, py, tx, ty, 0.16, net_items[nname])
        pre_segs.append((0, px, py, tx, ty, 0.16, net_items[nname].GetNetCode()))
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
        xm = cx + out_dir * 1.40
        tpl.add_track(board, pcbnew.F_Cu, px, py, xm, py, w, net_items[nname])
        tpl.add_track(board, pcbnew.F_Cu, xm, py, tx, ty, w, net_items[nname])
        ncode = net_items[nname].GetNetCode()
        pre_segs.append((0, px, py, xm, py, w, ncode))
        pre_segs.append((0, xm, py, tx, ty, w, ncode))
        endpoints[(ref, pnum)] = (0, tx, ty)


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
    """2-layer A* with F.Cu-horizontal / B.Cu-vertical Manhattan bias and reverse search from singleton target."""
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
            # Manhattan bias: prefer horizontal on F.Cu (cl=0), vertical on B.Cu (cl=1)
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


def _fanout_j2_usbc(
    board: pcbnew.BOARD,
    j2: pcbnew.FOOTPRINT,
    net_items: dict[str, pcbnew.NETINFO_ITEM],
    endpoints: dict[tuple[str, str], tuple[int, float, float]],
    pre_segs: list[tuple[int, float, float, float, float, float, int]],
    pre_vias: list[tuple[float, float, int]],
) -> None:
    """Connect J2 dual-side VBUS/DP/DM/GND/CC pads cleanly without shorting 0.50 mm pins."""
    pads = {}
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

    # A6 (+0.25) & B6 (-0.75) = USB_DP; A7 (-0.25) & B7 (+0.75) = USB_DM (when J2 rot=180)
    a6 = _pad_center_mm(pads["A6"][0])
    b6 = _pad_center_mm(pads["B6"][0])
    a7 = _pad_center_mm(pads["A7"][0])
    b7 = _pad_center_mm(pads["B7"][0])

    # USB_DP on F.Cu: B6 (-0.75 -> -1.00) & A6 (+0.25 -> +0.25) skirt A7 via cleanly and bridge at Y+3.20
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

    # USB_DM on B.Cu: A7 (-0.25) drops via immediately at (44.75, pad_y+1.20); B7 (+0.75) drops via at (45.75, pad_y+2.00)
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

    # A5 (+1.25 -> +1.75) CC1 and B5 (-1.75) CC2 out cleanly
    for pnum, dx, dy_off in (("A5", 1.75, 2.50), ("B5", -1.75, 2.75)):
        px, py = _pad_center_mm(pads[pnum][0])
        ox, oy = _snap_grid(jx + dx), _snap_grid(pad_y + dy_off)
        seg(0, px, py, ox, oy, 0.18, pads[pnum][0].GetNetname())
        endpoints[("J2", pnum)] = (0, ox, oy)

    # VBUS pads (A4/B9 on left/right at +-2.40): tie both to VBUS via B.Cu busbar
    for pn in ("A4", "B4", "A9", "B9"):
        for p in pads.get(pn, []):
            px, py = _pad_center_mm(p)
            vy = pad_y + 1.80
            seg(0, px, py, px, vy, 0.45, "VBUS")
    # Bridge the left/right VBUS (+-2.40) pair through B.Cu vias at (jx +- 2.75, pad_y + 2.75)
    lv = (_snap_grid(jx - 2.75), _snap_grid(pad_y + 2.75))
    rv = (_snap_grid(jx + 2.75), _snap_grid(pad_y + 2.75))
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
    seg(1, lv[0], lv[1], rv[0], rv[1], TRUNK_WIDTH, "VBUS")
    for pn in ("A4", "B4", "A9", "B9"):
        px = _pad_center_mm(pads[pn][0])[0]
        vpt = lv if px < jx else rv
        endpoints[("J2", pn)] = (1, vpt[0], vpt[1])


def _route_all_nets(
    board: pcbnew.BOARD,
    footprints: dict[str, pcbnew.FOOTPRINT],
    net_items: dict[str, pcbnew.NETINFO_ITEM],
) -> tuple[tpl.GridRouter, list[tuple[int, float, float, float, float, float, int]]]:
    """Fan out fine-pitch ICs, route power trunks + signals via GridRouter, stitch & pour GND."""
    gnd_net = net_items["GND"]
    u1 = footprints["U1"]

    def _run_route_pass(
        promoted: list[str],
    ) -> tuple[tpl.GridRouter, list[str], dict[str, list[tuple[int, int, int]]]]:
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
        _fanout_sot23_like(
            board, "U5", footprints["U5"], net_items, endpoints, pre_segs
        )
        _fanout_sot23_like(
            board, "U2", footprints["U2"], net_items, endpoints, pre_segs
        )
        _fanout_j2_usbc(
            board, footprints["J2"], net_items, endpoints, pre_segs, pre_vias
        )

        router = tpl.GridRouter(
            BOARD_X0,
            BOARD_Y0,
            BOARD_X1,
            BOARD_Y1,
            step=0.25,
            edge_clearance=EDGE_CLEARANCE,
            track_width=TRACK_WIDTH,
            clearance=CLEARANCE,
        )

        for layer_id, cx, cy, radius in tpl.extract_keepout_circles(footprints):
            router.mark_static_circle(layer_id, cx, cy, radius + 0.25, block_via=True)

        ux, uy = pcbnew.ToMM(u1.GetPosition().x), pcbnew.ToMM(u1.GetPosition().y)
        router.mark_static_rect(
            0, ux - 5.2, uy - 5.2, ux + 5.2, uy + 5.2, margin=0.0, block_via=True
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
            for pad in fp.Pads():
                ncode = pad.GetNetCode()
                nname = pad.GetNetname()
                cx, cy, px0, py0, px1, py1, layers = tpl.extract_pad_geometry(pad)
                is_tht = (0 in layers) and (1 in layers)
                if is_tht:
                    margin = 0.28
                elif ref in fine_pitch_refs:
                    margin = 0.13
                else:
                    margin = 0.14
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
                    router.mark_smd_via_block(px0, py0, px1, py1, margin=0.20)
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

        def connect_pts(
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
                remaining = list(pts[1:])
            else:
                remaining = list(pts)

            all_anchors = [router.to_grid(px, py) for _, px, py in pts] + [
                router.to_grid(cx, cy) for cx, cy in connected_coords[:1]
            ]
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

                if w > 0.35:
                    orig_passable = router.is_passable
                    anchors = all_anchors
                    halo = 2 if w > 0.45 else 1

                    def wide_passable(
                        layer: int,
                        gx: int,
                        gy: int,
                        nc: int,
                        _orig=orig_passable,
                        _anchors=anchors,
                        _halo=halo,
                    ) -> bool:
                        if not _orig(layer, gx, gy, nc):
                            return False
                        px_m, py_m = router.to_mm(gx, gy)
                        if any(
                            abs(gx - ax) <= 5 and abs(gy - ay) <= 5
                            for ax, ay in _anchors
                        ):
                            return True
                        # Keep wide trunks outside U1 signal breakout ring
                        if (ux - 12.2) <= px_m <= (ux + 12.2) and (
                            uy - 12.2
                        ) <= py_m <= (uy + 12.2):
                            return False
                        # Keep wide trunks off J2-U5 USB differential corridor
                        if 41.0 <= px_m <= 49.0 and 9.5 <= py_m <= 18.0:
                            return False
                        # Keep wide trunks off U10 & U11 SPI2 corridors
                        if 98.0 <= px_m <= 102.0 and 50.0 <= py_m <= 56.0:
                            return False
                        if 35.0 <= px_m <= 38.5 and 38.0 <= py_m <= 42.0:
                            return False
                        for dx in range(-_halo, _halo + 1):
                            for dy in range(-_halo, _halo + 1):
                                if (dx or dy) and not _orig(
                                    layer, gx + dx, gy + dy, nc
                                ):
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
                            max_expansions=60000,
                        )
                    finally:
                        router.is_passable = orig_passable  # type: ignore[method-assign]
                else:
                    path = _manhattan_route(router, open_starts, open_targets, ncode)
                if path is None:
                    return f"{net_name} -> ({tx:.2f},{ty:.2f})"

                merged = tpl._merge_collinear_path(path)
                for p_idx in range(len(merged) - 1):
                    l_a, gxa, gya = merged[p_idx]
                    l_b, gxb, gyb = merged[p_idx + 1]
                    ax_mm, ay_mm = router.to_mm(gxa, gya)
                    bx_mm, by_mm = router.to_mm(gxb, gyb)
                    if l_a != l_b:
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

                el, exg, eyg = merged[-1]
                ex_mm, ey_mm = router.to_mm(exg, eyg)
                if math.hypot(tx - ex_mm, ty - ey_mm) > 0.02:
                    lid = pcbnew.B_Cu if el == 1 else pcbnew.F_Cu
                    tpl.add_track(
                        board, lid, ex_mm, ey_mm, tx, ty, w, net_items[net_name]
                    )
                    router.mark_segment(el, ex_mm, ey_mm, tx, ty, w, ncode)

                tree_cells.extend(path)
                connected_coords.append((tx, ty))
            return None

        trunk_trees: dict[
            str, tuple[list[tuple[int, int, int]], list[tuple[float, float]]]
        ] = {}
        trunk_tap_batches: dict[str, list[tuple[int | None, float, float]]] = {}
        failed_nets: list[str] = []

        # Critical high-speed / clock / SWD pairs FIRST so trunks route cleanly around them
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
            tc, cc = [], []
            err = connect_pts(net_name, pts, TRACK_WIDTH, tc, cc)
            if err:
                failed_nets.append(net_name)
                print(f"  FAIL {err}", flush=True)

        # Tier 0: high-current power trunk backbones (0.65 mm)
        for net_name in TRUNK_NETS:
            all_pts = dedup_pts(net_terminals.get(net_name, []))
            hc = [
                (l, px, py)
                for l, px, py, ref in all_pts
                if ref in HIGH_CURRENT_TRUNK_REFS
            ]
            taps = [
                (l, px, py)
                for l, px, py, ref in all_pts
                if ref not in HIGH_CURRENT_TRUNK_REFS
            ]
            if len(hc) >= 2:
                tc = []
                cc = []
                err = connect_pts(net_name, hc, TRUNK_WIDTH, tc, cc)
                if err:
                    failed_nets.append(net_name)
                    print(f"  FAIL {err}", flush=True)
                trunk_trees[net_name] = (tc, cc)
                if taps:
                    trunk_tap_batches[net_name] = taps
            elif len(all_pts) >= 2:
                tc, cc = [], []
                err = connect_pts(
                    net_name, [(l, x, y) for l, x, y, _ in all_pts], TRUNK_WIDTH, tc, cc
                )
                if err:
                    failed_nets.append(net_name)
                    print(f"  FAIL {err}", flush=True)

        # Tiers 1..3 for all remaining signal nets and rails
        promoted_rank = {name: idx for idx, name in enumerate(promoted)}
        critical_set = set(critical_first)
        sig_names = [
            n for n in net_terminals if n not in TRUNK_NETS and n not in critical_set
        ]

        def sig_sort_key(name: str) -> tuple[int, int, int, float, str]:
            pts = net_terminals[name]
            xs = [p[1] for p in pts]
            ys = [p[2] for p in pts]
            span = (max(xs) - min(xs)) + (max(ys) - min(ys))
            if name in promoted_rank:
                return (1, promoted_rank[name], len(pts), span, name)
            if name in LOW_CURRENT_RAILS:
                tier = 0
            elif name.startswith("BUS"):
                tier = 2
            elif name.startswith("SPI") or name == "MCP_NRST":
                tier = 3
            else:
                tier = 4
            return (tier, 0, len(pts), span, name)

        sig_sorted = sorted(sig_names, key=sig_sort_key)

        # Split around tier 2: run tier 0,1 first, then trunk 0.25 mm taps, then tier 2,3
        early_sigs = [n for n in sig_sorted if sig_sort_key(n)[0] <= 1]
        late_sigs = [n for n in sig_sorted if sig_sort_key(n)[0] >= 2]

        for net_name in early_sigs:
            pts = [(l, x, y) for l, x, y, _ in dedup_pts(net_terminals[net_name])]
            if len(pts) < 2:
                continue
            w = 0.35 if net_name in LOW_CURRENT_RAILS else TRACK_WIDTH
            tc, cc = [], []
            err = connect_pts(net_name, pts, w, tc, cc)
            if err:
                failed_nets.append(net_name)
                print(f"  FAIL {err}", flush=True)

        # Tier 2a: hook low-current branch taps (0.25 mm) into already-routed trunk trees
        for net_name, taps in trunk_tap_batches.items():
            tc, cc = trunk_trees[net_name]
            err = connect_pts(net_name, taps, 0.25, tc, cc)
            if err:
                failed_nets.append(net_name)
                print(f"  FAIL {err}", flush=True)

        for net_name in late_sigs:
            pts = [(l, x, y) for l, x, y, _ in dedup_pts(net_terminals[net_name])]
            if len(pts) < 2:
                continue
            tc, cc = [], []
            err = connect_pts(net_name, pts, TRACK_WIDTH, tc, cc)
            if err:
                failed_nets.append(net_name)
                print(f"  FAIL {err}", flush=True)

        return router, failed_nets, gnd_smd_pads

    import time

    t0 = time.monotonic()
    promoted: list[str] = []
    router: tpl.GridRouter | None = None
    failed_nets: list[str] = []
    gnd_smd_pads: list[tuple[int, int, float, float]] = []
    for attempt in range(6):
        print(
            f"  Route attempt {attempt + 1}/6 (promoted={len(promoted)})...", flush=True
        )
        router, failed_nets, gnd_smd_pads = _run_route_pass(promoted)
        if not failed_nets:
            break
        # Prepend newly failed nets so latest blocked victims get top priority next attempt
        new_list = [fn for fn in failed_nets if fn not in promoted]
        kept = [fn for fn in promoted if fn not in failed_nets]
        promoted = new_list + [fn for fn in failed_nets if fn in promoted] + kept
        if not new_list and attempt >= 2:
            # Shuffle/rotate promoted failed nets onto front cleanly
            promoted = failed_nets + kept

    print(
        f"  Routing complete in {time.monotonic() - t0:.2f}s (failed={len(failed_nets)})",
        flush=True,
    )
    if failed_nets or router is None:
        raise RuntimeError(
            f"GridRouter failed on {len(failed_nets)} net(s): {failed_nets}"
        )

    # Connect SMD GND pads AFTER signal nets using safe clearance halo
    gnd_code = gnd_net.GetNetCode()
    for _, lyr, px, py in gnd_smd_pads:
        pgx, pgy = router.to_grid(px, py)
        best_v: tuple[int, int] | None = None
        best_d2 = 1e9
        for r in range(3, 14):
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
                0.22,
                gnd_net,
            )
            tpl.add_via(board, vx, vy, gnd_net, diam=VIA_DIAM, drill=VIA_DRILL)
            router.mark_segment(lyr, px, py, vx, vy, 0.22, gnd_code)
            router.mark_via_obstacle(vx, vy, VIA_OBS_R, gnd_code)

    # Board-wide GND stitching vias (~9 mm grid)
    gx_step = round(9.0 / router.step)
    for gy in range(8, router.ny - 8, gx_step):
        for gx in range(8, router.nx - 8, gx_step):
            if router.can_place_via(gx, gy, gnd_code):
                vx, vy = router.to_mm(gx, gy)
                tpl.add_via(board, vx, vy, gnd_net, diam=0.60, drill=VIA_DRILL)
                router.mark_via_obstacle(
                    vx, vy, 0.60 * 0.5 + CLEARANCE + TRACK_WIDTH * 0.5, gnd_code
                )

    tpl.pour_gnd_zones(
        board,
        gnd_net,
        BOARD_X0,
        BOARD_Y0,
        BOARD_X1,
        BOARD_Y1,
        edge_clearance=EDGE_CLEARANCE,
        clearance=CLEARANCE,
    )
    return router, []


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
                    diam=pcbnew.ToMM(trk.GetWidth()),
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
            net="VIN",
            required_endpoints=[fp_pad("J4", "1"), fp_pad("D1", "2")],
            min_width=0.60,
            min_via_diam=0.70,
            min_via_drill=0.35,
            tht_points=[fp_pad("J4", "1")[1:]],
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
            required_endpoints=[fp_pad("F1", "2"), fp_pad("U8", "5")],
            min_width=0.60,
            min_via_diam=0.70,
            min_via_drill=0.35,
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
            required_endpoints=[fp_pad("J3", "1"), fp_pad("C20", "1")],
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
            tht_points=[fp_pad("H701", "2")[1:], fp_pad("J3", "2")[1:]],
        ),
        ptc.TrunkSpec(
            net="+5V",
            required_endpoints=[
                fp_pad("C9", "1"),
                fp_pad("U10", "9"),
                fp_pad("U11", "9"),
            ],
            min_width=0.60,
            min_via_diam=0.70,
            min_via_drill=0.35,
        ),
    ]
    low_specs = [ptc.LowCurrentSpec(net=n, min_width=0.25) for n in LOW_CURRENT_RAILS]
    ptc.verify_trunk_specs(tracks_by_net, vias_by_net, trunk_specs, low_specs)


def _annotate_silkscreen(
    board: pcbnew.BOARD,
    footprints: dict[str, pcbnew.FOOTPRINT],
    comps: dict[str, dict],
) -> None:
    """Apply collision-free F.SilkS labels, polarity indicators, QR box, and B.Fab notes."""
    grid = sa.SilkGrid(
        board,
        footprints=footprints,
        board_bounds=(BOARD_X0, BOARD_Y0, BOARD_X1, BOARD_Y1),
    )

    # Place 5x5 mm JLCPCB QR placeholder on F.SilkS + reserve on grid
    qx0, qy0, qx1, qy1 = QR_RECT_MM
    sa.add_silk_rect(board, pcbnew.F_SilkS, qx0, qy0, qx1, qy1, width=0.15)
    grid.reserve(0, qx0 - 0.5, qy0 - 0.5, qx1 + 0.5, qy1 + 0.5)
    sa.place_board_label(
        grid,
        board,
        0,
        "JLC QR",
        target=((qx0 + qx1) * 0.5, qy1 + 1.2),
        height=0.80,
        thickness=0.14,
    )

    # Board title and header helper markings
    sa.place_board_label(
        grid,
        board,
        0,
        "BRAVO M7 REV 1.0",
        target=(70.0, 29.0),
        height=1.20,
        thickness=0.20,
        max_distance=12.0,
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

    # Place Reference / Value labels cleanly for all components
    # Keep passives compact/val-only where crowded, ICs & switches/connectors full REF/VAL or silkscreen note
    skip_refs = {"MH1", "MH2", "MH3", "MH4", "FID1", "FID2", "FID3", "FID4"}
    for ref, fp in sorted(footprints.items()):
        if ref in skip_refs:
            fp.Reference().SetLayer(pcbnew.F_Fab)
            fp.Reference().SetVisible(False)
            continue
        custom_silk = comps[ref]["fields"].get("Silkscreen", "")
        val_txt = custom_silk or fp.GetValue()
        val_only_mode = "auto" if sa.is_passive_ref(ref) else False
        sa.place_ref_val_pair(
            grid,
            fp,
            val_txt,
            val_only=val_only_mode,
            height=0.85,
            thickness=0.15,
            step=0.25,
            max_radius=8.0,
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
                grid, board, 0, target=(px, py), radius=0.25, max_distance=3.0
            )

    # Standard JLCPCB fabrication notes on B.Fab
    sa.add_standard_fab_notes(board, 70.0, 45.0)


def build_board(
    net_path: pathlib.Path,
    sch_path: pathlib.Path,
    out_path: pathlib.Path,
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

    placements = _board_placements()
    missing_refs = sorted(set(comps) - set(placements))
    extra_refs = sorted(set(placements) - set(comps))
    assert not missing_refs, f"Netlist parts missing PCB coordinates: {missing_refs}"
    assert not extra_refs, f"PCB placements missing from netlist: {extra_refs}"

    print("Step 1/5: Populate footprints & verify mechanical geometry...", flush=True)
    footprints = tpl.populate_footprints(board, comps, placements, sch_uuids=sch_uuids)
    net_items, _ = tpl.assign_nets(board, footprints, nets)
    _verify_mechanical_geometry(board, footprints)
    print("Step 2/5: Fanout fine-pitch ICs & route nets...", flush=True)
    _route_all_nets(board, footprints, net_items)
    print("Step 3/5: Verify power trunks...", flush=True)
    _verify_power_trunks(board, footprints)
    print("Step 4/5: Annotate silkscreen & fab notes...", flush=True)
    _annotate_silkscreen(board, footprints, comps)
    print("Step 5/5: Build connectivity & save PCB...", flush=True)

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
    args = parser.parse_args()
    build_board(args.net, args.sch, args.out)


if __name__ == "__main__":
    main()
