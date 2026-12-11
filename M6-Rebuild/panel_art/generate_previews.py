"""Generate three Dark Techno / Brutalist SVG previews for the Bravo M6 LED panel.

Reads exact hardware positions from `m6_board_geometry.json` (zero hardware
movement) and renders 1:1 mm Matte Black + ENIG Gold (F.Mask) + White (F.SilkS)
previews for side-by-side comparison.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
GEOM_PATH = HERE / "m6_board_geometry.json"
OUT_DIR = HERE / "previews"

# Dark Techno / Brutalist palette (from eurorack-brutalist-panel design-system.md)
C_BG = "#141518"
C_RIM = "#2a2d34"
C_GOLD = "#D8B154"
C_WHITE = "#F4F5F7"
C_PAD_GOLD = "#B99642"
C_PAD_DARK = "#26282e"
C_DRILL = "#07080a"
C_IC_BODY = "#1d1f24"
C_IC_PIN = "#9aa0aa"
C_RES_BODY = "#1b1d22"
C_LED_BODY = "#23262c"

# LED color accents for visual preview realism (matches Bravo M6 functional groups)
LED_COLORS: dict[str, str] = {
    # A Register = red, Flags = amber, B Register = red
    **{f"A{i}": "#ff3b30" for i in range(8)},
    "FLZ": "#ff9f0a",
    "FLN": "#ff9f0a",
    "FLC": "#ff9f0a",
    **{f"B{i}": "#ff3b30" for i in range(8)},
    # Data Bus = green
    **{f"BUS{i}": "#30d158" for i in range(8)},
    # Clock/UART/Sys = blue/white/amber/red/green
    "CLK": "#5ac8fa",
    "RX": "#30d158",
    "TX": "#ff9f0a",
    "#RST": "#ff3b30",
    "+5V": "#30d158",
    # Address Bus = amber/yellow
    **{f"ADD{i}": "#ffd60a" for i in range(16)},
    # Microcode Control = cyan/blue
    **{
        s: "#64d2ff"
        for s in (
            "CI",
            "CO",
            "CEME",
            "TR",
            "#IC",
            "EC",
            "ES",
            "#EO",
            "HI",
            "MI",
            "RI",
            "#RO",
            "#AI",
            "#AO",
            "#BI",
            "#BO",
        )
    },
}

# Exact signal -> LED ref mapping (matching bravo_m6_pcb.py)
LED_BY_SIGNAL: dict[str, str] = {
    "A7": "D1",
    "A6": "D2",
    "A5": "D3",
    "A4": "D4",
    "A3": "D5",
    "A2": "D6",
    "A1": "D7",
    "A0": "D8",
    "B7": "D9",
    "B6": "D10",
    "B5": "D11",
    "B4": "D12",
    "B3": "D13",
    "B2": "D14",
    "B1": "D15",
    "B0": "D16",
    "FLN": "D17",
    "#RST": "D18",
    "BUS7": "D19",
    "BUS6": "D20",
    "BUS5": "D21",
    "BUS4": "D22",
    "BUS3": "D23",
    "BUS2": "D24",
    "BUS1": "D25",
    "BUS0": "D26",
    "FLC": "D27",
    "RX": "D28",
    "ADD15": "D29",
    "ADD14": "D30",
    "ADD13": "D31",
    "ADD12": "D32",
    "ADD11": "D33",
    "ADD10": "D34",
    "ADD9": "D35",
    "ADD8": "D36",
    "ADD7": "D37",
    "ADD6": "D38",
    "ADD5": "D39",
    "ADD4": "D40",
    "ADD3": "D41",
    "ADD2": "D42",
    "ADD1": "D43",
    "ADD0": "D44",
    "FLZ": "D45",
    "TX": "D46",
    "CLK": "D47",
    "CI": "D48",
    "CO": "D49",
    "CEME": "D50",
    "TR": "D51",
    "EC": "D52",
    "ES": "D53",
    "HI": "D54",
    "MI": "D55",
    "RI": "D56",
    "#IC": "D57",
    "#EO": "D58",
    "#RO": "D59",
    "#AI": "D60",
    "#AO": "D61",
    "#BI": "D62",
    "#BO": "D63",
    "+5V": "D64",
}
SIGNAL_BY_LED = {v: k for k, v in LED_BY_SIGNAL.items()}


def chamfer_pts(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    tl: float = 0.0,
    tr: float = 0.0,
    br: float = 0.0,
    bl: float = 0.0,
) -> str:
    """Return SVG polygon points string for a chamfered rectangle."""
    pts: list[tuple[float, float]] = []
    pts.extend([(x0, y0 + tl), (x0 + tl, y0)] if tl > 0 else [(x0, y0)])
    pts.extend([(x1 - tr, y0), (x1, y0 + tr)] if tr > 0 else [(x1, y0)])
    pts.extend([(x1, y1 - br), (x1 - br, y1)] if br > 0 else [(x1, y1)])
    pts.extend([(x0 + bl, y1), (x0, y1 - bl)] if bl > 0 else [(x0, y1)])
    return " ".join(f"{x:.3f},{y:.3f}" for x, y in pts)


def poly(
    pts: list[tuple[float, float]] | str,
    fill: str = "none",
    stroke: str = "none",
    sw: float = 0.0,
) -> str:
    pstr = pts if isinstance(pts, str) else " ".join(f"{x:.3f},{y:.3f}" for x, y in pts)
    extra = f' stroke="{stroke}" stroke-width="{sw:.3f}"' if stroke != "none" else ""
    return f'<polygon points="{pstr}" fill="{fill}"{extra}/>'


def line(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    stroke: str,
    sw: float,
    dash: str | None = None,
) -> str:
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (
        f'<line x1="{x0:.3f}" y1="{y0:.3f}" x2="{x1:.3f}" y2="{y1:.3f}" '
        f'stroke="{stroke}" stroke-width="{sw:.3f}"{d}/>'
    )


def rect(
    x: float,
    y: float,
    w: float,
    h: float,
    fill: str = "none",
    stroke: str = "none",
    sw: float = 0.0,
    rx: float = 0.0,
) -> str:
    r = f' rx="{rx:.3f}"' if rx > 0 else ""
    s = f' stroke="{stroke}" stroke-width="{sw:.3f}"' if stroke != "none" else ""
    return (
        f'<rect x="{x:.3f}" y="{y:.3f}" width="{w:.3f}" height="{h:.3f}"'
        f'{r} fill="{fill}"{s}/>'
    )


def text_el(
    x: float,
    y_center: float,
    txt: str,
    size_mm: float,
    fill: str,
    font: str = "DIN Condensed",
    weight: str = "bold",
    anchor: str = "middle",
    tracking: float = 0.0,
    cap_ratio: float = 0.715,
) -> str:
    yb = y_center + 0.5 * cap_ratio * size_mm
    ls = f' letter-spacing="{tracking:.3f}"' if tracking != 0.0 else ""
    return (
        f'<text x="{x:.3f}" y="{yb:.3f}" fill="{fill}" '
        f'font-family="{font}, Helvetica, sans-serif" font-weight="{weight}" '
        f'font-size="{size_mm:.3f}" text-anchor="{anchor}"{ls}>'
        f"{escape(txt)}</text>"
    )


def render_hardware_layer(geom: dict[str, Any]) -> list[str]:
    """Render realistic Matte Black FR4 board + all 156 fixed M6 footprints."""
    w = geom["board"]["w"]
    h = geom["board"]["h"]
    cr = geom["board"]["corner_r"]
    out: list[str] = [
        '<g id="00_Board_Hardware">',
        rect(0, 0, w, h, fill=C_BG, stroke=C_RIM, sw=0.25, rx=cr),
    ]

    for fp in geom["footprints"]:
        ref = fp["ref"]
        fx, fy = fp["x"], fp["y"]
        if ref.startswith("MH"):
            out.append(
                f'<circle cx="{fx:.3f}" cy="{fy:.3f}" r="2.80" fill="{C_PAD_DARK}" '
                f'stroke="#464b57" stroke-width="0.18"/>'
            )
            out.append(
                f'<circle cx="{fx:.3f}" cy="{fy:.3f}" r="1.60" fill="{C_DRILL}" '
                f'stroke="{C_PAD_GOLD}" stroke-width="0.22"/>'
            )
        elif ref.startswith("FID"):
            out.append(
                f'<circle cx="{fx:.3f}" cy="{fy:.3f}" r="1.10" fill="#1c1e24" '
                f'stroke="#2f323b" stroke-width="0.12"/>'
            )
            out.append(
                f'<circle cx="{fx:.3f}" cy="{fy:.3f}" r="0.50" fill="{C_GOLD}"/>'
            )
        elif ref in ("H601", "H602"):
            # 2x20 stacking header body + 40 gold pads
            xs = [p["x"] for p in fp["pads"]]
            ys = [p["y"] for p in fp["pads"]]
            out.append(
                rect(
                    min(xs) - 1.3,
                    min(ys) - 1.3,
                    (max(xs) - min(xs)) + 2.6,
                    (max(ys) - min(ys)) + 2.6,
                    fill="#111216",
                    stroke="#363a44",
                    sw=0.20,
                    rx=0.3,
                )
            )
            for p in fp["pads"]:
                out.append(
                    f'<circle cx="{p["x"]:.3f}" cy="{p["y"]:.3f}" r="0.72" '
                    f'fill="{C_PAD_GOLD}"/>'
                )
                out.append(
                    f'<circle cx="{p["x"]:.3f}" cy="{p["y"]:.3f}" r="0.46" '
                    f'fill="{C_DRILL}"/>'
                )
        elif ref.startswith("U"):
            # TSSOP-20 buffer IC
            out.append(
                rect(
                    fx - 2.35,
                    fy - 3.30,
                    4.70,
                    6.60,
                    fill=C_IC_BODY,
                    stroke="#3c404b",
                    sw=0.16,
                    rx=0.25,
                )
            )
            for p in fp["pads"]:
                out.append(
                    rect(
                        p["x"] - p["w"] / 2,
                        p["y"] - p["h"] / 2,
                        p["w"],
                        p["h"],
                        fill=C_IC_PIN,
                    )
                )
        elif ref.startswith("C"):
            # Decoupling / bulk cap
            w_c = 3.2 if ref in ("C9", "C10") else 1.8
            h_c = 1.6 if ref in ("C9", "C10") else 0.9
            for p in fp["pads"]:
                out.append(
                    rect(
                        p["x"] - p["w"] / 2,
                        p["y"] - p["h"] / 2,
                        p["w"],
                        p["h"],
                        fill="#8d939e",
                    )
                )
            out.append(
                rect(
                    fx - w_c / 2,
                    fy - h_c / 2,
                    w_c,
                    h_c,
                    fill="#6e5638",
                    stroke="#3a3024",
                    sw=0.12,
                )
            )
        elif ref.startswith("R"):
            for p in fp["pads"]:
                out.append(
                    rect(
                        p["x"] - p["w"] / 2,
                        p["y"] - p["h"] / 2,
                        p["w"],
                        p["h"],
                        fill="#8d939e",
                    )
                )
            out.append(
                rect(
                    fx - 0.80,
                    fy - 0.42,
                    1.60,
                    0.84,
                    fill=C_RES_BODY,
                    stroke="#3d414c",
                    sw=0.10,
                )
            )
        elif ref.startswith("D"):
            sig = SIGNAL_BY_LED.get(ref, "")
            lcol = LED_COLORS.get(sig, "#30d158")
            for p in fp["pads"]:
                out.append(
                    rect(
                        p["x"] - p["w"] / 2,
                        p["y"] - p["h"] / 2,
                        p["w"],
                        p["h"],
                        fill="#9aa0aa",
                    )
                )
            out.append(
                rect(
                    fx - 1.05,
                    fy - 0.65,
                    2.10,
                    1.30,
                    fill=C_LED_BODY,
                    stroke="#4a4f5c",
                    sw=0.12,
                    rx=0.12,
                )
            )
            # Subtle die glow preview
            out.append(
                rect(
                    fx - 0.55,
                    fy - 0.36,
                    1.10,
                    0.72,
                    fill=lcol,
                    rx=0.10,
                )
            )

    out.append("</g>")
    return out


def render_shared_zone_silks(
    geom: dict[str, Any],
    *,
    show_bit_rulers: bool = True,
    inverted_tabs: bool = True,
) -> list[str]:
    """Render brutalist F.SilkS zone frames, knocked-out title tabs, and LED labels."""
    out: list[str] = ['<g id="02_F_SilkS_White_Zones">']

    # Zone definitions: (x0, y0, x1, y1, title, tab_w, chamfer_corners)
    zones = [
        (23.4, 5.2, 61.0, 20.8, "A REGISTER", 17.0, (1.4, 0.0, 1.4, 0.0)),
        (62.6, 5.2, 77.1, 20.8, "FLAGS", 10.6, (0.0, 0.0, 0.0, 0.0)),
        (78.7, 5.2, 116.3, 20.8, "B REGISTER", 17.0, (0.0, 1.4, 0.0, 1.4)),
        (23.4, 23.8, 71.0, 39.4, "8-BIT DATA BUS", 22.0, (1.4, 0.0, 1.4, 0.0)),
        (73.0, 23.8, 116.3, 39.4, "CLK // UART // SYS", 24.5, (0.0, 1.4, 0.0, 1.4)),
        (
            23.4,
            42.4,
            116.3,
            58.0,
            "16-BIT ADDRESS BUS  [ HI 15:8 | LO 7:0 ]",
            48.0,
            (1.4, 1.4, 1.4, 1.4),
        ),
        (23.4, 61.2, 79.0, 86.0, "MICROCODE CTRL", 23.0, (1.4, 0.0, 0.0, 1.4)),
    ]

    for x0, y0, x1, y1, title, tab_w, (tl, tr, br, bl) in zones:
        # Chamfered outer frame
        out.append(
            poly(
                chamfer_pts(x0, y0, x1, y1, tl=tl, tr=tr, br=br, bl=bl),
                fill="none",
                stroke=C_WHITE,
                sw=0.28,
            )
        )
        # Heavy top-left / centered brutalist title tab
        cx = (x0 + x1) / 2.0
        tx0 = cx - tab_w / 2.0
        tx1 = cx + tab_w / 2.0
        ty0 = y0
        ty1 = y0 + 2.65
        if inverted_tabs:
            out.append(
                poly(
                    chamfer_pts(tx0, ty0, tx1, ty1, bl=0.95, br=0.95),
                    fill=C_WHITE,
                )
            )
            out.append(
                text_el(
                    cx,
                    (ty0 + ty1) / 2.0,
                    title,
                    2.15,
                    C_BG,
                    font="DIN Condensed",
                    tracking=0.14,
                )
            )
        else:
            out.append(
                text_el(
                    cx,
                    y0 + 1.55,
                    title,
                    2.10,
                    C_WHITE,
                    font="DIN Condensed",
                    tracking=0.16,
                )
            )
            out.append(line(x0 + 1.6, y0 + 2.75, x1 - 1.6, y0 + 2.75, C_WHITE, 0.16))

    # Address bus HI/LO brutalist center divider (X = 69.85)
    out.append(line(69.85, 45.6, 69.85, 57.1, C_WHITE, 0.30, dash="1.1 0.65"))
    # Small diamond marker at midpoint of divider
    out.append(
        poly(
            [(69.85, 50.2), (70.65, 51.0), (69.85, 51.8), (69.05, 51.0)],
            fill=C_WHITE,
        )
    )

    # Nibble divider ticks (between bit 4 and bit 3) on A, B, DATA, ADD HI, ADD LO
    nibble_xs = [
        (42.125, 12.2, 15.4),  # A4 | A3
        (97.425, 12.2, 15.4),  # B4 | B3
        (47.15, 30.8, 34.0),  # BUS4 | BUS3
        (46.225, 49.4, 52.6),  # ADD12 | ADD11
        (93.325, 49.4, 52.6),  # ADD4 | ADD3
    ]
    for nx, ny0, ny1 in nibble_xs:
        out.append(line(nx, ny0, nx, ny1, C_WHITE, 0.20))

    # Microcode control horizontal row divider (between U505 top row and U504 bottom row)
    out.append(line(25.0, 73.6, 77.4, 73.6, C_WHITE, 0.16, dash="1.2 0.8"))
    out.append(
        text_el(
            24.4,
            68.4,
            "5",
            1.45,
            C_WHITE,
            font="Menlo",
            anchor="start",
        )
    )
    out.append(
        text_el(
            24.4,
            79.4,
            "4",
            1.45,
            C_WHITE,
            font="Menlo",
            anchor="start",
        )
    )

    # Signal labels below all 64 LEDs (crisp DIN Condensed / DIN Alternate Bold)
    fps_by_ref = {fp["ref"]: fp for fp in geom["footprints"]}
    for sig, led_ref in LED_BY_SIGNAL.items():
        fp = fps_by_ref[led_ref]
        lx, ly = fp["x"], fp["y"]
        dy_lbl = 3.05 if ly > 60.0 else 3.25
        # Shorten bit labels? No — keep full signal names for 100% hardware clarity!
        sz = 1.65 if len(sig) >= 4 else 1.85
        font = "DIN Condensed" if len(sig) >= 4 else "DIN Alternate"
        out.append(text_el(lx, ly + dy_lbl, sig, sz, C_WHITE, font=font, tracking=0.04))

        # Subtle bit-index tick directly above each resistor in A/B/BUS/ADDR rows
        if show_bit_rulers and sig.startswith(("A", "B", "BUS", "ADD")):
            out.append(line(lx, ly - 5.15, lx, ly - 4.55, C_WHITE, 0.16))

    # Flanking buffer IC labels (minimal, clean)
    for u_ref in ("U1", "U3", "U5", "U7", "U2", "U4", "U6", "U8"):
        fp = fps_by_ref[u_ref]
        ux, uy = fp["x"], fp["y"]
        rx = 21.15 if u_ref == "U5" else ux
        ry = 45.00 if u_ref == "U5" else (uy - 4.45)
        out.append(text_el(rx, ry, u_ref, 1.55, C_WHITE, font="DIN Alternate"))

    # Stacking header brutalist flank tags
    for h_ref, side_tag in (("H601", "LH // BUS"), ("H602", "RH // BUS")):
        fp = fps_by_ref[h_ref]
        xs = [p["x"] for p in fp["pads"]]
        cx = (min(xs) + max(xs)) / 2.0
        out.append(
            poly(
                chamfer_pts(cx - 3.6, 17.6, cx + 3.6, 19.7, tr=0.6, bl=0.6),
                fill=C_WHITE,
            )
        )
        out.append(text_el(cx, 18.65, h_ref, 1.65, C_BG, font="DIN Condensed"))
        out.append(text_el(cx, 73.8, side_tag, 1.45, C_WHITE, font="DIN Condensed"))

    out.append("</g>")
    return out


def render_corner_brackets_gold() -> list[str]:
    """Safe ENIG Gold corner architectural accents (100% clear of F.Cu tracks/vias)."""
    out: list[str] = []
    # Top-right & bottom-left & bottom-right chamfered gold corner accents
    # (Top-left X=8.5..22 has GND vias at X=12,17 Y=3.5, so keep top-left Y=1.4..2.3)
    out.append(poly(chamfer_pts(8.8, 1.5, 21.6, 2.35, tr=0.5, bl=0.5), fill=C_GOLD))
    out.append(poly(chamfer_pts(118.1, 1.5, 130.9, 2.35, tl=0.5, br=0.5), fill=C_GOLD))
    out.append(poly(chamfer_pts(8.8, 89.05, 21.6, 89.9, tl=0.5, br=0.5), fill=C_GOLD))
    out.append(
        poly(chamfer_pts(118.1, 89.05, 130.9, 89.9, tr=0.5, bl=0.5), fill=C_GOLD)
    )
    return out


def render_option_a_gold_and_badge() -> list[str]:
    """Option A: BRAVO // M6 — Chamfered ENIG Gold title slab + 8-lane bus/bit-matrix emblem."""
    g: list[str] = ['<g id="01_F_Mask_Gold_and_Badge_A">']
    g.extend(render_corner_brackets_gold())

    # Top rail: segmented ENIG Gold telemetry rail (X=23.4..116.3, Y=1.6..3.8 — 0 F.Cu hits!)
    g.append(poly(chamfer_pts(23.4, 1.6, 51.0, 3.6, tr=1.0, bl=0.6), fill=C_GOLD))
    g.append(poly(chamfer_pts(88.7, 1.6, 116.3, 3.6, tl=1.0, br=0.6), fill=C_GOLD))
    # Centered white telemetry tag between the gold top rails
    g.append(
        text_el(
            69.85,
            2.65,
            "8-BIT ARCHITECTURE // TELEMETRY",
            1.75,
            C_WHITE,
            font="Menlo",
            tracking=0.10,
        )
    )

    # Bottom rail: matching ENIG Gold structural bar + signature (Y=87.6..89.6 — 0 hits!)
    g.append(poly(chamfer_pts(23.4, 87.8, 79.0, 89.5, tr=0.8, bl=0.6), fill=C_GOLD))
    # Bottom-right chamfered gold registration square + DM // R1.0
    g.append(poly(chamfer_pts(81.2, 87.6, 83.4, 89.8, tr=0.6, bl=0.6), fill=C_GOLD))
    g.append(
        text_el(
            116.1,
            88.75,
            "DM // R1.0",
            1.75,
            C_WHITE,
            font="Menlo",
            anchor="end",
            tracking=0.12,
        )
    )

    # ---- HERO BADGE (X=81.0..116.3, Y=61.2..86.0; Gold strictly Y>=64.6) ----
    # Outer white architectural frame (chamfered tr + bl)
    g.append(
        poly(
            chamfer_pts(81.0, 61.2, 116.3, 86.0, tr=2.4, bl=2.4),
            fill="none",
            stroke=C_WHITE,
            sw=0.35,
        )
    )
    # Top micro-kicker in white above Y=64.6 (safe over upper-right tracks)
    g.append(
        text_el(
            82.8,
            63.0,
            "SYS.PANEL // 64-CH",
            1.65,
            C_WHITE,
            font="Menlo",
            anchor="start",
            tracking=0.10,
        )
    )

    # Chamfered ENIG Gold Title Slab (Y=64.8..72.2, 100% solid GND pour!)
    g.append(
        poly(
            chamfer_pts(82.4, 64.8, 114.9, 72.2, tr=2.0, bl=2.0),
            fill=C_GOLD,
        )
    )
    # Knocked-out (minusFront) bold title
    g.append(
        text_el(
            98.65,
            68.55,
            "BRAVO // M6",
            6.1,
            C_BG,
            font="DIN Condensed",
            tracking=0.25,
        )
    )
    # Crisp white hairline underline below slab
    g.append(line(83.2, 73.1, 114.1, 73.1, C_WHITE, 0.28))

    # Geometric 8-lane ENIG Gold Bus-Matrix Hero Emblem (Y=74.4..84.2)
    # Left half: 8 parallel stepped gold bus bars forming a brutalist signal crest
    for i in range(8):
        bx = 83.2 + i * 1.82
        heights = [3.4, 5.0, 6.8, 8.4, 8.4, 6.8, 5.0, 3.4]
        bh = heights[i]
        by1 = 83.6
        by0 = by1 - bh
        g.append(poly(chamfer_pts(bx, by0, bx + 1.18, by1, tr=0.40), fill=C_GOLD))

    # Right half of emblem: crisp telemetry specs with generous clearance from gold bars
    g.append(
        text_el(
            114.6,
            76.4,
            "64x 0805 LED",
            1.95,
            C_WHITE,
            font="DIN Alternate",
            anchor="end",
        )
    )
    g.append(
        text_el(
            114.6,
            79.6,
            "8x 74AHCT541",
            1.95,
            C_WHITE,
            font="DIN Alternate",
            anchor="end",
        )
    )
    g.append(
        text_el(
            114.6,
            82.9,
            "MATTE // ENIG",
            1.60,
            C_GOLD,
            font="Menlo",
            anchor="end",
            tracking=0.06,
        )
    )

    g.append("</g>")
    return g


def render_option_b_gold_and_badge() -> list[str]:
    """Option B: M6 // DISPLAY — Brutalist mini block-diagram emblem in ENIG gold."""
    g: list[str] = ['<g id="01_F_Mask_Gold_and_Badge_B">']
    g.extend(render_corner_brackets_gold())

    # Top rail: twin flanking gold chevron brackets framing centered title
    g.append(
        poly(
            [(23.4, 1.7), (44.0, 1.7), (45.8, 2.65), (44.0, 3.6), (23.4, 3.6)],
            fill=C_GOLD,
        )
    )
    g.append(
        poly(
            [(116.3, 1.7), (95.7, 1.7), (93.9, 2.65), (95.7, 3.6), (116.3, 3.6)],
            fill=C_GOLD,
        )
    )
    g.append(
        text_el(
            69.85,
            2.65,
            "BRAVO 8-BIT CPU // LED MONITOR",
            1.80,
            C_WHITE,
            font="DIN Alternate",
            tracking=0.16,
        )
    )

    # Bottom rail: precision tick ruler in gold + white spec
    for i in range(17):
        tx = 24.0 + i * 3.4
        th = 1.6 if i % 4 == 0 else 0.9
        g.append(rect(tx, 89.6 - th, 0.55, th, fill=C_GOLD))
    g.append(
        text_el(
            116.1,
            88.7,
            "BRAVO M6 // REV 1.0",
            1.75,
            C_WHITE,
            font="Menlo",
            anchor="end",
            tracking=0.10,
        )
    )

    # ---- HERO BADGE (X=81.0..116.3, Y=61.2..86.0; Gold strictly Y>=64.6) ----
    # Corner-bracketed frame (brutalist open-wall architectural box)
    for x0, y0, dx, dy in (
        (81.0, 61.2, 4.5, 4.5),
        (116.3, 61.2, -4.5, 4.5),
        (81.0, 86.0, 4.5, -4.5),
        (116.3, 86.0, -4.5, -4.5),
    ):
        g.append(line(x0, y0, x0 + dx, y0, C_WHITE, 0.45))
        g.append(line(x0, y0, x0, y0 + dy, C_WHITE, 0.45))

    # Top kicker (white, safe above Y=64.6)
    g.append(
        text_el(
            98.65,
            62.9,
            "BRAVO COMPUTER SYSTEM",
            1.60,
            C_WHITE,
            font="Menlo",
            tracking=0.12,
        )
    )

    # Gold title slab (Y=64.7..70.7)
    g.append(
        poly(
            chamfer_pts(82.2, 64.7, 115.1, 70.7, tl=1.5, br=1.5),
            fill=C_GOLD,
        )
    )
    g.append(
        text_el(
            98.65,
            67.75,
            "M6 // DISPLAY",
            5.1,
            C_BG,
            font="DIN Condensed",
            tracking=0.22,
        )
    )

    # Mini Brutalist CPU Signal-Flow Block Diagram (Y=72.2..84.6, Gold + White)
    # Row 1 of diagram: [ A ]  [ F ]  [ B ]
    blocks_top = [
        (83.2, 72.4, 8.8, 3.6, "A"),
        (94.2, 72.4, 8.8, 3.6, "FLG"),
        (105.2, 72.4, 8.8, 3.6, "B"),
    ]
    for bx, by, bw, bh, lbl in blocks_top:
        g.append(
            poly(
                chamfer_pts(bx, by, bx + bw, by + bh, tr=0.8, bl=0.8),
                fill="none",
                stroke=C_GOLD,
                sw=0.42,
            )
        )
        g.append(
            text_el(bx + bw / 2, by + bh / 2, lbl, 2.0, C_WHITE, font="DIN Condensed")
        )

    # Downward bus arrows into DATA BUS bar
    for ax in (87.6, 98.6, 109.6):
        g.append(line(ax, 76.2, ax, 77.9, C_GOLD, 0.45))

    # Middle solid gold DATA BUS bar
    g.append(poly(chamfer_pts(83.2, 78.0, 114.0, 80.5, tr=0.7, bl=0.7), fill=C_GOLD))
    g.append(
        text_el(
            98.6,
            79.28,
            "8-BIT DATA BUS",
            1.95,
            C_BG,
            font="DIN Condensed",
            tracking=0.18,
        )
    )

    # Bottom split: [ ADDR 16B ]   [ uCODE 16B ]
    for bx, bw, lbl in ((83.2, 14.6, "ADDR 16B"), (99.4, 14.6, "uCODE 16B")):
        g.append(line(bx + bw / 2, 80.6, bx + bw / 2, 81.9, C_GOLD, 0.45))
        g.append(
            poly(
                chamfer_pts(bx, 82.0, bx + bw, 85.0, tl=0.7, br=0.7),
                fill="none",
                stroke=C_WHITE,
                sw=0.32,
            )
        )
        g.append(
            text_el(
                bx + bw / 2,
                83.55,
                lbl,
                1.95,
                C_GOLD,
                font="DIN Condensed",
                tracking=0.10,
            )
        )

    g.append("</g>")
    return g


def render_option_c_gold_and_badge() -> list[str]:
    """Option C: BRAVO M6 — Pure Dark-Techno Monolith with oversized chamfered gold bars."""
    g: list[str] = ['<g id="01_F_Mask_Gold_and_Badge_C">']
    g.extend(render_corner_brackets_gold())

    # Heavy structural ENIG Gold top & bottom girders with center notch
    g.append(poly(chamfer_pts(23.4, 1.5, 67.6, 3.8, tr=1.2), fill=C_GOLD))
    g.append(poly(chamfer_pts(72.1, 1.5, 116.3, 3.8, tl=1.2), fill=C_GOLD))
    # Tiny white diamond keystone in the center gap
    g.append(
        poly([(69.85, 1.7), (70.85, 2.65), (69.85, 3.6), (68.85, 2.65)], fill=C_WHITE)
    )

    g.append(poly(chamfer_pts(23.4, 87.6, 67.6, 89.9, br=1.2), fill=C_GOLD))
    g.append(poly(chamfer_pts(72.1, 87.6, 116.3, 89.9, bl=1.2), fill=C_GOLD))
    g.append(
        poly(
            [(69.85, 87.8), (70.85, 88.75), (69.85, 89.7), (68.85, 88.75)], fill=C_WHITE
        )
    )

    # ---- HERO BADGE (X=81.0..116.3, Y=61.2..86.0; Gold strictly Y>=64.6) ----
    # Solid white thin outer boundary with heavy bottom-right chamfer
    g.append(
        poly(
            chamfer_pts(81.0, 61.2, 116.3, 86.0, br=4.2),
            fill="none",
            stroke=C_WHITE,
            sw=0.30,
        )
    )

    # Top-left stark white micro-index above Y=64.6
    g.append(
        text_el(
            82.6,
            62.9,
            "06 // LED.MATRIX",
            1.65,
            C_WHITE,
            font="Menlo",
            anchor="start",
            tracking=0.12,
        )
    )

    # Left-side oversized brutalist ENIG Gold diagonal slash monolith (//) (Y=65.0..84.4)
    slash1 = [(82.6, 84.4), (86.4, 84.4), (91.4, 65.0), (87.6, 65.0)]
    slash2 = [(88.0, 84.4), (91.8, 84.4), (96.8, 65.0), (93.0, 65.0)]
    g.append(poly(slash1, fill=C_GOLD))
    g.append(poly(slash2, fill=C_GOLD))

    # Right-side stark architectural typography stack
    # Solid gold slab behind BRAVO
    g.append(poly(chamfer_pts(97.6, 65.0, 114.8, 72.0, tr=1.8, bl=1.8), fill=C_GOLD))
    g.append(
        text_el(
            106.2,
            68.6,
            "BRAVO",
            5.6,
            C_BG,
            font="DIN Condensed",
            tracking=0.20,
        )
    )
    # Huge white M6 below
    g.append(
        text_el(
            106.2,
            76.8,
            "M6",
            8.2,
            C_WHITE,
            font="DIN Condensed",
            tracking=0.15,
        )
    )
    # Crisp micro-spec bar at bottom
    g.append(line(96.4, 81.2, 113.8, 81.2, C_GOLD, 0.35))
    g.append(
        text_el(
            105.0,
            83.3,
            "64x LED // 8x 541",
            1.60,
            C_WHITE,
            font="Menlo",
            tracking=0.05,
        )
    )

    g.append("</g>")
    return g


def build_svg(geom: dict[str, Any], variant: str) -> str:
    w = geom["board"]["w"]
    h = geom["board"]["h"]
    parts = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.2f}mm" height="{h:.2f}mm" '
            f'viewBox="0 0 {w:.2f} {h:.2f}">'
        ),
        f"<title>Bravo M6 Brutalist Panel — Option {variant.upper()}</title>",
    ]
    parts.extend(render_hardware_layer(geom))
    if variant == "a":
        parts.extend(
            render_shared_zone_silks(geom, show_bit_rulers=True, inverted_tabs=True)
        )
        parts.extend(render_option_a_gold_and_badge())
    elif variant == "b":
        parts.extend(
            render_shared_zone_silks(geom, show_bit_rulers=True, inverted_tabs=False)
        )
        parts.extend(render_option_b_gold_and_badge())
    elif variant == "c":
        parts.extend(
            render_shared_zone_silks(geom, show_bit_rulers=False, inverted_tabs=True)
        )
        parts.extend(render_option_c_gold_and_badge())
    parts.append("</svg>\n")
    return "\n".join(parts)


def main() -> None:
    geom = json.loads(GEOM_PATH.read_text(encoding="utf-8"))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    variants = [
        ("a", "option_a_bus_matrix.svg"),
        ("b", "option_b_sys_map.svg"),
        ("c", "option_c_monolith.svg"),
    ]
    for code, fname in variants:
        out_svg = OUT_DIR / fname
        out_svg.write_text(build_svg(geom, code), encoding="utf-8")
        print(f"Wrote {out_svg}")


if __name__ == "__main__":
    main()
