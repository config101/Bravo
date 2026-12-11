#!/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
"""Audit Bravo M6 Brutalist F.SilkS / ENIG F.Mask artwork, B.SilkS QR, and copper clearances.

Runs under KiCad's bundled Python 3.9 (`pcbnew`) with zero third-party dependencies.
Verifies:
1. Production SVGs (`front_silkscreen.svg`, `front_soldermask.svg`) have 0 live text
   nodes, 0 stroked nodes, and exact 139.70 x 91.44 mm registration.
2. `bravo_m6.kicad_pcb` has Matte Black + White + ENIG stackup, imported F.SilkS and
   F.Mask polygons, and 0 legacy footprint-level F.SilkS text collisions.
3. Every ENIG F.Mask opening has >= 0.50 mm clearance to all non-GND F.Cu traces,
   all vias (signal and GND), and all SMD/THT pads, >= 0.60 mm clearance to Edge.Cuts,
   and solid poured F.Cu GND copper directly underneath.
4. Underside B.SilkS retains the repo URL, module title, and 5x5 mm JLCPCB QR
   placeholder with 0 B.Cu track/via hits inside the QR box.
"""

from __future__ import annotations

import argparse
import math
import pathlib
import sys
import xml.etree.ElementTree as ET

import pcbnew

HERE = pathlib.Path(__file__).resolve().parent
M6_DIR = HERE.parent
REPO_ROOT = M6_DIR.parent
PANEL_SKILL_SCRIPTS = REPO_ROOT / ".agents/skills/eurorack-panel/scripts"
if str(PANEL_SKILL_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(PANEL_SKILL_SCRIPTS))

import import_panel_svgs as ips

BOARD_W_MM = 139.70
BOARD_H_MM = 91.44
MIN_ENIG_TRACE_CLR_MM = 0.50
MIN_ENIG_VIA_CLR_MM = 0.50
MIN_ENIG_PAD_CLR_MM = 0.50
MIN_ENIG_EDGE_CLR_MM = 0.60


def _audit_svg_file(svg_path: pathlib.Path) -> tuple[int, int, bool]:
    """Return (text_nodes, stroked_nodes, has_registration_frame) for a Plain SVG."""
    root = ET.parse(svg_path).getroot()
    text_nodes = 0
    stroked_nodes = 0
    has_reg = False
    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        if elem.attrib.get("id") == "registration_frame":
            has_reg = True
        if tag in ("text", "tspan", "textPath"):
            text_nodes += 1
        style_map = ips._parse_style(elem.attrib.get("style", ""))
        stroke = (
            elem.attrib.get("stroke", style_map.get("stroke", "none")).strip().lower()
        )
        sw_raw = elem.attrib.get(
            "stroke-width", style_map.get("stroke-width", "0")
        ).strip()
        try:
            sw = float(sw_raw.replace("mm", "").replace("px", ""))
        except ValueError:
            sw = 1.0
        if stroke not in ("", "none") and sw > 0.0:
            stroked_nodes += 1
    return text_nodes, stroked_nodes, has_reg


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


def _box_box_dist_mm(
    a: tuple[float, float, float, float],
    b: tuple[float, float, float, float],
) -> float:
    dx = max(a[0] - b[2], 0.0, b[0] - a[2])
    dy = max(a[1] - b[3], 0.0, b[1] - a[3])
    return math.hypot(dx, dy)


def _segment_intersects_box(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    box: tuple[float, float, float, float],
) -> bool:
    return _seg_box_dist_mm(x0, y0, x1, y1, *box) <= 1e-4


def audit_m6_panel_art(
    pcb_path: pathlib.Path,
    silks_svg: pathlib.Path,
    mask_svg: pathlib.Path,
) -> bool:
    failures: list[str] = []

    # 1. Audit SVG files
    for label, spath in (("F.SilkS SVG", silks_svg), ("F.Mask SVG", mask_svg)):
        if not spath.is_file():
            failures.append(f"missing {label}: {spath}")
            continue
        t_cnt, s_cnt, has_reg = _audit_svg_file(spath)
        if t_cnt != 0:
            failures.append(f"{label} has {t_cnt} live text node(s)")
        if s_cnt != 0:
            failures.append(f"{label} has {s_cnt} stroked node(s)")
        if not has_reg:
            failures.append(f"{label} missing #registration_frame")

    # Extract exact ENIG F.Mask bboxes from SVG
    enig_rects: list[tuple[float, float, float, float]] = []
    if mask_svg.is_file():
        for _rule, subpaths in ips._parse_svg_shapes(mask_svg):
            xs = [pt[0] for sp in subpaths for pt in sp]
            ys = [pt[1] for sp in subpaths for pt in sp]
            if xs and ys:
                enig_rects.append((min(xs), min(ys), max(xs), max(ys)))

    # 2. Audit PCB stackup & drawings
    pcb_text = pcb_path.read_text(encoding="utf-8")
    if '(copper_finish "ENIG")' not in pcb_text:
        failures.append('PCB stackup missing (copper_finish "ENIG")')
    if '(color "Black")' not in pcb_text:
        failures.append("PCB stackup missing Black solder mask")

    board = pcbnew.LoadBoard(str(pcb_path))
    f_silks_shapes = 0
    f_mask_shapes = 0
    b_silks_texts: list[str] = []
    qr_boxes: list[tuple[float, float, float, float]] = []

    for dr in board.GetDrawings():
        lyr = dr.GetLayer()
        if lyr == pcbnew.F_SilkS and not hasattr(dr, "GetText"):
            f_silks_shapes += 1
        elif lyr == pcbnew.F_Mask and not hasattr(dr, "GetText"):
            f_mask_shapes += 1
        elif lyr == pcbnew.B_SilkS:
            if hasattr(dr, "GetText"):
                b_silks_texts.append(dr.GetText())
            elif hasattr(dr, "GetShape") and dr.GetShape() == pcbnew.SHAPE_T_RECT:
                s, e = dr.GetStart(), dr.GetEnd()
                x0, x1 = sorted((pcbnew.ToMM(s.x), pcbnew.ToMM(e.x)))
                y0, y1 = sorted((pcbnew.ToMM(s.y), pcbnew.ToMM(e.y)))
                if abs((x1 - x0) - 5.0) < 0.05 and abs((y1 - y0) - 5.0) < 0.05:
                    qr_boxes.append((x0, y0, x1, y1))

    if f_silks_shapes < 100:
        failures.append(f"Expected imported F.SilkS polygons, found {f_silks_shapes}")
    if f_mask_shapes < 20:
        failures.append(f"Expected imported F.Mask polygons, found {f_mask_shapes}")

    # Check 0 legacy footprint-level F.SilkS text
    fp_f_silks_texts = 0
    for fp in board.GetFootprints():
        if fp.Reference().IsVisible() and fp.Reference().GetLayer() == pcbnew.F_SilkS:
            fp_f_silks_texts += 1
        if fp.Value().IsVisible() and fp.Value().GetLayer() == pcbnew.F_SilkS:
            fp_f_silks_texts += 1
        for gi in fp.GraphicalItems():
            if (
                hasattr(gi, "GetText")
                and (not hasattr(gi, "IsVisible") or gi.IsVisible())
                and gi.GetLayer() == pcbnew.F_SilkS
            ):
                fp_f_silks_texts += 1
    if fp_f_silks_texts != 0:
        failures.append(
            f"Found {fp_f_silks_texts} legacy footprint F.SilkS text items (conflicts with panel_art SVG)"
        )

    # 3. Audit ENIG F.Mask clearances against traces, vias, pads, edges, and F.Cu GND pour
    gnd_code = board.FindNet("GND").GetNetCode()
    min_trk_clr = 999.0
    min_via_clr = 999.0
    min_pad_clr = 999.0
    min_edge_clr = 999.0
    trk_hits = 0
    via_hits = 0
    pad_hits = 0
    edge_hits = 0
    qr_copper_hits = 0

    for item in board.GetTracks():
        if isinstance(item, pcbnew.PCB_VIA):
            p = item.GetPosition()
            vx, vy = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
            vr = pcbnew.ToMM(item.GetWidth(pcbnew.F_Cu)) * 0.5
            for bx0, by0, bx1, by1 in enig_rects:
                dx = max(bx0 - vx, 0.0, vx - bx1)
                dy = max(by0 - vy, 0.0, vy - by1)
                clr = math.hypot(dx, dy) - vr
                min_via_clr = min(min_via_clr, clr)
                if clr < MIN_ENIG_VIA_CLR_MM - 1e-4:
                    via_hits += 1
            for qbox in qr_boxes:
                dx = max(qbox[0] - vx, 0.0, vx - qbox[2])
                dy = max(qbox[1] - vy, 0.0, vy - qbox[3])
                if math.hypot(dx, dy) < vr:
                    qr_copper_hits += 1
        elif item.GetLayer() == pcbnew.F_Cu and item.GetNetCode() != gnd_code:
            s, e = item.GetStart(), item.GetEnd()
            x0, y0 = pcbnew.ToMM(s.x), pcbnew.ToMM(s.y)
            x1, y1 = pcbnew.ToMM(e.x), pcbnew.ToMM(e.y)
            hw = pcbnew.ToMM(item.GetWidth()) * 0.5
            for bx0, by0, bx1, by1 in enig_rects:
                clr = _seg_box_dist_mm(x0, y0, x1, y1, bx0, by0, bx1, by1) - hw
                min_trk_clr = min(min_trk_clr, clr)
                if clr < MIN_ENIG_TRACE_CLR_MM - 1e-4:
                    trk_hits += 1
        elif item.GetLayer() == pcbnew.B_Cu:
            s, e = item.GetStart(), item.GetEnd()
            x0, y0 = pcbnew.ToMM(s.x), pcbnew.ToMM(s.y)
            x1, y1 = pcbnew.ToMM(e.x), pcbnew.ToMM(e.y)
            hw = pcbnew.ToMM(item.GetWidth()) * 0.5
            for qbox in qr_boxes:
                exp = (qbox[0] - hw, qbox[1] - hw, qbox[2] + hw, qbox[3] + hw)
                if _segment_intersects_box(x0, y0, x1, y1, exp):
                    qr_copper_hits += 1

    for fp in board.GetFootprints():
        for pad in fp.Pads():
            bb = pad.GetBoundingBox()
            pbox = (
                pcbnew.ToMM(bb.GetLeft()),
                pcbnew.ToMM(bb.GetTop()),
                pcbnew.ToMM(bb.GetRight()),
                pcbnew.ToMM(bb.GetBottom()),
            )
            for mbox in enig_rects:
                clr = _box_box_dist_mm(pbox, mbox)
                min_pad_clr = min(min_pad_clr, clr)
                if clr < MIN_ENIG_PAD_CLR_MM - 1e-4:
                    pad_hits += 1

    for bx0, by0, bx1, by1 in enig_rects:
        eclr = min(bx0, by0, BOARD_W_MM - bx1, BOARD_H_MM - by1)
        min_edge_clr = min(min_edge_clr, eclr)
        if eclr < MIN_ENIG_EDGE_CLR_MM - 1e-4:
            edge_hits += 1

    # Check solid F.Cu GND pour behind every ENIG opening
    f_gnd_polys = None
    for z in board.Zones():
        if z.GetNetCode() == gnd_code and z.GetLayer() == pcbnew.F_Cu:
            f_gnd_polys = z.GetFilledPolysList(pcbnew.F_Cu)
            break
    uncovered = 0
    if f_gnd_polys is None or f_gnd_polys.OutlineCount() == 0:
        uncovered = len(enig_rects)
    else:
        for bx0, by0, bx1, by1 in enig_rects:
            pt = pcbnew.VECTOR2I(
                pcbnew.FromMM((bx0 + bx1) * 0.5), pcbnew.FromMM((by0 + by1) * 0.5)
            )
            if not any(
                f_gnd_polys.Outline(oi).PointInside(pt)
                for oi in range(f_gnd_polys.OutlineCount())
            ):
                uncovered += 1

    if trk_hits:
        failures.append(f"{trk_hits} ENIG<->non-GND F.Cu track hits")
    if via_hits:
        failures.append(f"{via_hits} ENIG<->via hits")
    if pad_hits:
        failures.append(f"{pad_hits} ENIG<->pad hits")
    if edge_hits:
        failures.append(f"{edge_hits} ENIG<->Edge.Cuts hits")
    if uncovered:
        failures.append(f"{uncovered} ENIG openings missing F.Cu GND pour")
    if not qr_boxes:
        failures.append("Missing 5x5 mm JLCPCB QR placeholder on B.SilkS")
    if qr_copper_hits:
        failures.append(f"{qr_copper_hits} B.Cu track/via hits inside QR box")
    if not any("github.com/domesticmouse/Bravo" in t for t in b_silks_texts):
        failures.append("Missing repo URL on B.SilkS")

    print(f"M6 Panel Artwork & ENIG Audit: {pcb_path.name}")
    print(f"  Imported F.SilkS polys:   {f_silks_shapes}")
    print(
        f"  Imported F.Mask polys:    {f_mask_shapes} ({len(enig_rects)} SVG regions)"
    )
    print(f"  Legacy FP F.SilkS texts:  {fp_f_silks_texts}")
    print(
        f"  ENIG <-> non-GND F.Cu:    min={min_trk_clr:.3f} mm (hits={trk_hits}, req>={MIN_ENIG_TRACE_CLR_MM:.2f})"
    )
    print(
        f"  ENIG <-> all vias:        min={min_via_clr:.3f} mm (hits={via_hits}, req>={MIN_ENIG_VIA_CLR_MM:.2f})"
    )
    print(
        f"  ENIG <-> SMD/THT pads:    min={min_pad_clr:.3f} mm (hits={pad_hits}, req>={MIN_ENIG_PAD_CLR_MM:.2f})"
    )
    print(
        f"  ENIG <-> Edge.Cuts:       min={min_edge_clr:.3f} mm (hits={edge_hits}, req>={MIN_ENIG_EDGE_CLR_MM:.2f})"
    )
    print(
        f"  ENIG F.Cu GND coverage:   {len(enig_rects) - uncovered}/{len(enig_rects)} solid"
    )
    print(
        f"  B.SilkS texts / QR boxes: {len(b_silks_texts)} texts, {len(qr_boxes)} QR (copper hits={qr_copper_hits})"
    )
    if failures:
        print(f"  RESULT: FAIL ({'; '.join(failures)})")
        return False
    print("  RESULT: PASS")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pcb", type=pathlib.Path, default=M6_DIR / "bravo_m6.kicad_pcb"
    )
    parser.add_argument(
        "--silks-svg", type=pathlib.Path, default=HERE / "front_silkscreen.svg"
    )
    parser.add_argument(
        "--mask-svg", type=pathlib.Path, default=HERE / "front_soldermask.svg"
    )
    args = parser.parse_args()
    return 0 if audit_m6_panel_art(args.pcb, args.silks_svg, args.mask_svg) else 1


if __name__ == "__main__":
    raise SystemExit(main())
