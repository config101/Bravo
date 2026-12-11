"""Generate fabrication-ready 1:1 mm F.SilkS and F.Mask source SVGs for Option B.

Option B ("M6 // DISPLAY — Brutalist System Map") keeps all 156 footprints of
`M6-Rebuild/bravo_m6.kicad_pcb` untouched and places every F.Mask (ENIG Gold)
opening strictly over verified, unbroken F.Cu GND pour.

Outputs intermediate source SVGs with explicit knockout element IDs that
Inkscape 1.4+ converts to path-only Plain SVGs (`front_silkscreen.svg` and
`front_soldermask.svg`) with `#registration_frame` at (0, 0) -> (139.70, 91.44).
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
GEOM_PATH = HERE / "m6_board_geometry.json"

# Fab SVG hexes (matching eurorack-brutalist-panel design-system.md)
FAB_SILK = "#000000"
FAB_MASK = "#C89B3C"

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


def chamfer_pts(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    tl: float = 0.0,
    tr: float = 0.0,
    br: float = 0.0,
    bl: float = 0.0,
) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    pts.extend([(x0, y0 + tl), (x0 + tl, y0)] if tl > 0 else [(x0, y0)])
    pts.extend([(x1 - tr, y0), (x1, y0 + tr)] if tr > 0 else [(x1, y0)])
    pts.extend([(x1, y1 - br), (x1 - br, y1)] if br > 0 else [(x1, y1)])
    pts.extend([(x0 + bl, y1), (x0, y1 - bl)] if bl > 0 else [(x0, y1)])
    return pts


def poly_el(
    pts: list[tuple[float, float]],
    *,
    fill: str = "none",
    stroke: str = "none",
    sw: float = 0.0,
    el_id: str | None = None,
) -> str:
    pstr = " ".join(f"{x:.3f},{y:.3f}" for x, y in pts)
    id_attr = f' id="{el_id}"' if el_id else ""
    s_attr = (
        f' stroke="{stroke}" stroke-width="{sw:.3f}" stroke-linejoin="miter"'
        if stroke != "none"
        else ""
    )
    return f'<polygon{id_attr} points="{pstr}" fill="{fill}"{s_attr}/>'


def line_el(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    stroke: str,
    sw: float,
) -> str:
    return (
        f'<line x1="{x0:.3f}" y1="{y0:.3f}" x2="{x1:.3f}" y2="{y1:.3f}" '
        f'stroke="{stroke}" stroke-width="{sw:.3f}" stroke-linecap="butt"/>'
    )


def dashed_segments(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    dash: float,
    gap: float,
    stroke: str,
    sw: float,
) -> list[str]:
    """Emit explicit line segments so stroke-to-path never drops dash patterns."""
    dx, dy = x1 - x0, y1 - y0
    length = (dx * dx + dy * dy) ** 0.5
    if length <= 1e-6:
        return []
    ux, uy = dx / length, dy / length
    out: list[str] = []
    pos = 0.0
    while pos < length:
        seg_end = min(length, pos + dash)
        out.append(
            line_el(
                x0 + ux * pos,
                y0 + uy * pos,
                x0 + ux * seg_end,
                y0 + uy * seg_end,
                stroke,
                sw,
            )
        )
        pos += dash + gap
    return out


def rect_el(
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    fill: str = "none",
    stroke: str = "none",
    sw: float = 0.0,
    el_id: str | None = None,
) -> str:
    id_attr = f' id="{el_id}"' if el_id else ""
    s_attr = f' stroke="{stroke}" stroke-width="{sw:.3f}"' if stroke != "none" else ""
    return (
        f'<rect{id_attr} x="{x:.3f}" y="{y:.3f}" width="{w:.3f}" height="{h:.3f}" '
        f'fill="{fill}"{s_attr}/>'
    )


def text_el(
    x: float,
    y_center: float,
    txt: str,
    size_mm: float,
    fill: str,
    *,
    font: str = "DIN Condensed",
    weight: str = "bold",
    anchor: str = "middle",
    tracking: float = 0.0,
    cap_ratio: float = 0.715,
    el_id: str | None = None,
) -> str:
    yb = y_center + 0.5 * cap_ratio * size_mm
    ls = f' letter-spacing="{tracking:.3f}"' if tracking != 0.0 else ""
    id_attr = f' id="{el_id}"' if el_id else ""
    return (
        f'<text{id_attr} x="{x:.3f}" y="{yb:.3f}" fill="{fill}" '
        f'font-family="{font}" font-weight="{weight}" '
        f'font-size="{size_mm:.3f}" text-anchor="{anchor}"{ls}>'
        f"{escape(txt)}</text>"
    )


def reg_frame_svg(w: float, h: float, color: str) -> str:
    """Inside-aligned 0.05 mm registration frame matching Edge.Cuts (0,0)->(W,H)."""
    t = 0.05
    # Four thin border strips so registration frame has exact [0, 0, W, H] bbox
    # as pure filled paths (no stroke expansion needed).
    d = (
        f"M 0 0 H {w:.3f} V {h:.3f} H 0 Z "
        f"M {t:.3f} {t:.3f} V {h - t:.3f} H {w - t:.3f} V {t:.3f} Z"
    )
    return f'<path id="registration_frame" d="{d}" fill="{color}" fill-rule="evenodd"/>'


def build_silks_source(geom: dict[str, Any]) -> str:
    w = geom["board"]["w"]
    h = geom["board"]["h"]
    fps_by_ref = {fp["ref"]: fp for fp in geom["footprints"]}

    parts = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.2f}mm" height="{h:.2f}mm" '
            f'viewBox="0 0 {w:.2f} {h:.2f}">'
        ),
        reg_frame_svg(w, h, FAB_SILK),
    ]

    # Top & bottom rail white typography
    parts.append(
        text_el(
            69.85,
            2.65,
            "BRAVO 8-BIT CPU // LED MONITOR",
            1.80,
            FAB_SILK,
            font="DIN Alternate",
            tracking=0.16,
        )
    )
    parts.append(
        text_el(
            116.1,
            88.70,
            "BRAVO M6 // REV 1.0",
            1.75,
            FAB_SILK,
            font="Menlo",
            anchor="end",
            tracking=0.10,
        )
    )

    # Architectural chamfered zone frames + hairline headers (Option B style)
    zones = [
        (23.4, 5.2, 61.0, 20.8, "A REGISTER", (1.4, 0.0, 1.4, 0.0)),
        (62.6, 5.2, 77.1, 20.8, "FLAGS", (0.0, 0.0, 0.0, 0.0)),
        (78.7, 5.2, 116.3, 20.8, "B REGISTER", (0.0, 1.4, 0.0, 1.4)),
        (23.4, 23.8, 71.0, 39.4, "8-BIT DATA BUS", (1.4, 0.0, 1.4, 0.0)),
        (73.0, 23.8, 116.3, 39.4, "CLK // UART // SYS", (0.0, 1.4, 0.0, 1.4)),
        (
            23.4,
            42.4,
            116.3,
            58.0,
            "16-BIT ADDRESS BUS  [ HI 15:8 | LO 7:0 ]",
            (1.4, 1.4, 1.4, 1.4),
        ),
        (23.4, 61.2, 79.0, 86.0, "MICROCODE CTRL", (1.4, 0.0, 0.0, 1.4)),
    ]
    for x0, y0, x1, y1, title, (tl, tr, br, bl) in zones:
        parts.append(
            poly_el(
                chamfer_pts(x0, y0, x1, y1, tl=tl, tr=tr, br=br, bl=bl),
                stroke=FAB_SILK,
                sw=0.28,
            )
        )
        parts.append(
            text_el(
                (x0 + x1) / 2.0,
                y0 + 1.55,
                title,
                2.10,
                FAB_SILK,
                font="DIN Condensed",
                tracking=0.16,
            )
        )
        parts.append(line_el(x0 + 1.6, y0 + 2.75, x1 - 1.6, y0 + 2.75, FAB_SILK, 0.16))

    # Address bus HI/LO dashed divider + diamond keystone
    parts.extend(dashed_segments(69.85, 45.6, 69.85, 57.1, 1.1, 0.65, FAB_SILK, 0.30))
    parts.append(
        poly_el(
            [(69.85, 50.2), (70.65, 51.0), (69.85, 51.8), (69.05, 51.0)],
            fill=FAB_SILK,
        )
    )

    # Nibble dividers
    for nx, ny0, ny1 in (
        (42.125, 12.2, 15.4),
        (97.425, 12.2, 15.4),
        (47.15, 30.8, 34.0),
        (46.225, 49.4, 52.6),
        (93.325, 49.4, 52.6),
    ):
        parts.append(line_el(nx, ny0, nx, ny1, FAB_SILK, 0.20))

    # Microcode row divider + U505/U504 markers
    parts.extend(dashed_segments(25.0, 73.6, 77.4, 73.6, 1.2, 0.8, FAB_SILK, 0.16))
    parts.append(text_el(24.4, 68.4, "5", 1.45, FAB_SILK, font="Menlo", anchor="start"))
    parts.append(text_el(24.4, 79.4, "4", 1.45, FAB_SILK, font="Menlo", anchor="start"))

    # 64 LED signal labels + bit-index ticks
    for sig, led_ref in LED_BY_SIGNAL.items():
        fp = fps_by_ref[led_ref]
        lx, ly = fp["x"], fp["y"]
        dy_lbl = 3.05 if ly > 60.0 else 3.25
        sz = 1.65 if len(sig) >= 4 else 1.85
        font = "DIN Condensed" if len(sig) >= 4 else "DIN Alternate"
        parts.append(
            text_el(lx, ly + dy_lbl, sig, sz, FAB_SILK, font=font, tracking=0.04)
        )
        if sig.startswith(("A", "B", "BUS", "ADD")):
            parts.append(line_el(lx, ly - 5.15, lx, ly - 4.55, FAB_SILK, 0.16))

    # Flanking buffer IC labels
    for u_ref in ("U1", "U3", "U5", "U7", "U2", "U4", "U6", "U8"):
        fp = fps_by_ref[u_ref]
        ux, uy = fp["x"], fp["y"]
        rx = 21.15 if u_ref == "U5" else ux
        ry = 45.00 if u_ref == "U5" else (uy - 4.45)
        parts.append(text_el(rx, ry, u_ref, 1.55, FAB_SILK, font="DIN Alternate"))

    # Stacking header knockout tabs (H601 / H602) + flank bus tags
    for h_ref, side_tag, sid, tid in (
        ("H601", "LH // BUS", "slab_h601", "txt_h601"),
        ("H602", "RH // BUS", "slab_h602", "txt_h602"),
    ):
        fp = fps_by_ref[h_ref]
        xs = [p["x"] for p in fp["pads"]]
        cx = (min(xs) + max(xs)) / 2.0
        parts.append(
            poly_el(
                chamfer_pts(cx - 3.6, 17.6, cx + 3.6, 19.7, tr=0.6, bl=0.6),
                fill=FAB_SILK,
                el_id=sid,
            )
        )
        parts.append(
            text_el(
                cx,
                18.65,
                h_ref,
                1.65,
                "#ffffff",
                font="DIN Condensed",
                el_id=tid,
            )
        )
        parts.append(text_el(cx, 73.8, side_tag, 1.45, FAB_SILK, font="DIN Condensed"))

    # Badge white elements (corner brackets, kicker, A/FLG/B labels, bottom block frames)
    for x0, y0, dx, dy in (
        (81.0, 61.2, 4.5, 4.5),
        (116.3, 61.2, -4.5, 4.5),
        (81.0, 86.0, 4.5, -4.5),
        (116.3, 86.0, -4.5, -4.5),
    ):
        parts.append(line_el(x0, y0, x0 + dx, y0, FAB_SILK, 0.45))
        parts.append(line_el(x0, y0, x0, y0 + dy, FAB_SILK, 0.45))

    parts.append(
        text_el(
            98.65,
            62.90,
            "BRAVO COMPUTER SYSTEM",
            1.60,
            FAB_SILK,
            font="Menlo",
            tracking=0.12,
        )
    )
    for bx, by, bw, bh, lbl in (
        (83.2, 72.4, 8.8, 3.6, "A"),
        (94.2, 72.4, 8.8, 3.6, "FLG"),
        (105.2, 72.4, 8.8, 3.6, "B"),
    ):
        parts.append(
            text_el(bx + bw / 2, by + bh / 2, lbl, 2.00, FAB_SILK, font="DIN Condensed")
        )
    for bx, bw in ((83.2, 14.6), (99.4, 14.6)):
        parts.append(
            poly_el(
                chamfer_pts(bx, 82.0, bx + bw, 85.0, tl=0.7, br=0.7),
                stroke=FAB_SILK,
                sw=0.32,
            )
        )

    parts.append("</svg>\n")
    return "\n".join(parts)


def build_mask_source(geom: dict[str, Any]) -> str:
    w = geom["board"]["w"]
    h = geom["board"]["h"]

    parts = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.2f}mm" height="{h:.2f}mm" '
            f'viewBox="0 0 {w:.2f} {h:.2f}">'
        ),
        reg_frame_svg(w, h, FAB_MASK),
    ]

    # Corner gold accents (verified 0-hit over solid F.Cu GND pour)
    parts.append(
        poly_el(chamfer_pts(8.8, 1.5, 21.6, 2.35, tr=0.5, bl=0.5), fill=FAB_MASK)
    )
    parts.append(
        poly_el(chamfer_pts(118.1, 1.5, 130.9, 2.35, tl=0.5, br=0.5), fill=FAB_MASK)
    )
    parts.append(
        poly_el(chamfer_pts(8.8, 89.05, 21.6, 89.9, tl=0.5, br=0.5), fill=FAB_MASK)
    )
    parts.append(
        poly_el(chamfer_pts(118.1, 89.05, 130.9, 89.9, tr=0.5, bl=0.5), fill=FAB_MASK)
    )

    # Top chevron rails
    parts.append(
        poly_el(
            [(23.4, 1.7), (44.0, 1.7), (45.8, 2.65), (44.0, 3.6), (23.4, 3.6)],
            fill=FAB_MASK,
        )
    )
    parts.append(
        poly_el(
            [(116.3, 1.7), (95.7, 1.7), (93.9, 2.65), (95.7, 3.6), (116.3, 3.6)],
            fill=FAB_MASK,
        )
    )

    # Bottom precision tick ruler
    for i in range(17):
        tx = 24.0 + i * 3.4
        th = 1.6 if i % 4 == 0 else 0.9
        parts.append(rect_el(tx, 89.6 - th, 0.55, th, fill=FAB_MASK))

    # Hero badge title slab (Y=64.7..70.7) with knockout M6 // DISPLAY
    parts.append(
        poly_el(
            chamfer_pts(82.2, 64.7, 115.1, 70.7, tl=1.5, br=1.5),
            fill=FAB_MASK,
            el_id="slab_m6",
        )
    )
    parts.append(
        text_el(
            98.65,
            67.75,
            "M6 // DISPLAY",
            5.10,
            "#ffffff",
            font="DIN Condensed",
            tracking=0.22,
            el_id="txt_m6",
        )
    )

    # Top 3 block frames [A] [FLG] [B]
    for bx, by, bw, bh in (
        (83.2, 72.4, 8.8, 3.6),
        (94.2, 72.4, 8.8, 3.6),
        (105.2, 72.4, 8.8, 3.6),
    ):
        parts.append(
            poly_el(
                chamfer_pts(bx, by, bx + bw, by + bh, tr=0.8, bl=0.8),
                stroke=FAB_MASK,
                sw=0.42,
            )
        )

    # Vertical bus connectors into DATA BUS bar
    for ax in (87.6, 98.6, 109.6):
        parts.append(line_el(ax, 76.2, ax, 77.9, FAB_MASK, 0.45))

    # DATA BUS solid gold bar with knockout text
    parts.append(
        poly_el(
            chamfer_pts(83.2, 78.0, 114.0, 80.5, tr=0.7, bl=0.7),
            fill=FAB_MASK,
            el_id="slab_bus",
        )
    )
    parts.append(
        text_el(
            98.60,
            79.28,
            "8-BIT DATA BUS",
            1.95,
            "#ffffff",
            font="DIN Condensed",
            tracking=0.18,
            el_id="txt_bus",
        )
    )

    # Bottom connectors + gold text inside white-framed ADDR 16B / uCODE 16B boxes
    for bx, bw, lbl in ((83.2, 14.6, "ADDR 16B"), (99.4, 14.6, "uCODE 16B")):
        parts.append(line_el(bx + bw / 2, 80.5, bx + bw / 2, 81.50, FAB_MASK, 0.45))
        parts.append(
            text_el(
                bx + bw / 2,
                83.55,
                lbl,
                1.95,
                FAB_MASK,
                font="DIN Condensed",
                tracking=0.10,
            )
        )

    parts.append("</svg>\n")
    return "\n".join(parts)


def run_inkscape_outline(
    src_svg: Path,
    out_svg: Path,
    knockout_pairs: list[tuple[str, str]],
) -> None:
    """Convert text & strokes to paths and punch knockout pairs via Inkscape CLI."""
    actions: list[str] = []
    # 1. Convert each knockout text to path, ungroup/union, then subtract from its slab
    for slab_id, txt_id in knockout_pairs:
        actions.extend(
            [
                f"select-by-id:{txt_id}",
                "object-to-path",
                "selection-ungroup",
                "path-union",
                f"select-by-id:{slab_id}",
                "object-to-path",
                "path-difference",
                "select-clear",
            ]
        )
    # 2. Convert all remaining shapes/text/strokes to filled paths
    actions.extend(
        [
            "select-all",
            "object-to-path",
            "select-all",
            "object-stroke-to-path",
            "export-plain-svg",
            f"export-filename:{out_svg}",
            "export-do",
        ]
    )
    cmd = [
        "inkscape",
        str(src_svg),
        f"--actions={';'.join(actions)}",
    ]
    subprocess.run(cmd, check=True)


def main() -> None:
    geom = json.loads(GEOM_PATH.read_text(encoding="utf-8"))
    src_silks = HERE / "_src_option_b_silks.svg"
    src_mask = HERE / "_src_option_b_mask.svg"
    out_silks = HERE / "front_silkscreen.svg"
    out_mask = HERE / "front_soldermask.svg"

    src_silks.write_text(build_silks_source(geom), encoding="utf-8")
    src_mask.write_text(build_mask_source(geom), encoding="utf-8")

    run_inkscape_outline(
        src_silks,
        out_silks,
        [("slab_h601", "txt_h601"), ("slab_h602", "txt_h602")],
    )
    run_inkscape_outline(
        src_mask,
        out_mask,
        [("slab_m6", "txt_m6"), ("slab_bus", "txt_bus")],
    )

    # Clean up intermediate source SVGs
    src_silks.unlink(missing_ok=True)
    src_mask.unlink(missing_ok=True)
    print(f"Wrote {out_silks}")
    print(f"Wrote {out_mask}")


if __name__ == "__main__":
    main()
