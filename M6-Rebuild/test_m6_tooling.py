"""Pure-Python unit and pre-fab regression tests for Bravo M6 tooling and outputs.

Requires no pcbnew dependency; inspects bravo_m6.net, jlcpcb_bom.csv,
bravo_m6.kicad_pcb, and production/{bom,cpl}.csv directly.
"""

from __future__ import annotations

import csv
import math
import pathlib
import re
import tempfile
import unittest

import export_jlcpcb_cpl as cpl_mod

M6_DIR = pathlib.Path(__file__).resolve().parent
NET_PATH = M6_DIR / "bravo_m6.net"
PCB_PATH = M6_DIR / "bravo_m6.kicad_pcb"
BOM_SRC_PATH = M6_DIR / "jlcpcb_bom.csv"
PROD_DIR = M6_DIR / "production"
PROD_BOM_PATH = PROD_DIR / "bom.csv"
PROD_CPL_PATH = PROD_DIR / "cpl.csv"


def _parse_pcb_footprints(pcb_text: str) -> dict[str, dict[str, object]]:
    """Extract footprint Reference, layer, position, rotation, and attributes."""
    footprints: dict[str, dict[str, object]] = {}
    for blk in pcb_text.split("\n\t(footprint ")[1:]:
        ref_m = re.search(r'\(property "Reference" "([^"]+)"', blk)
        if not ref_m:
            continue
        ref = ref_m.group(1)
        layer_m = re.search(r'\(layer "([^"]+)"\)', blk)
        at_m = re.search(
            r"\(at\s+(-?[0-9.]+)\s+(-?[0-9.]+)(?:\s+(-?[0-9.]+))?\)",
            blk,
        )
        attr_m = re.search(r"\(attr\s+([^)]+)\)", blk)
        if not layer_m or not at_m:
            continue
        footprints[ref] = {
            "layer": layer_m.group(1),
            "x": float(at_m.group(1)),
            "y": float(at_m.group(2)),
            "rot": float(at_m.group(3)) if at_m.group(3) else 0.0,
            "attr": attr_m.group(1) if attr_m else "",
        }
    return footprints


def _extract_edge_cuts_points(pcb_text: str) -> tuple[list[tuple[float, float]], int]:
    """Collect all (x, y) coordinates and arc count from Edge.Cuts primitives."""
    pts: list[tuple[float, float]] = []
    arc_count = 0
    for prim in re.finditer(
        r"\t\(gr_(line|arc)\b.*?\n\t\)\n",
        pcb_text,
        re.DOTALL,
    ):
        block = prim.group(0)
        if '(layer "Edge.Cuts")' not in block:
            continue
        if prim.group(1) == "arc":
            arc_count += 1
        for coord in re.finditer(
            r"\((?:start|mid|end)\s+(-?[0-9.]+)\s+(-?[0-9.]+)\)", block
        ):
            pts.append((float(coord.group(1)), float(coord.group(2))))
    return pts, arc_count


class TestExportJlcpcbCpl(unittest.TestCase):
    """Unit and policy tests for export_jlcpcb_cpl.py."""

    def test_rotation_offsets_fallback_removed(self) -> None:
        self.assertFalse(hasattr(cpl_mod, "ROTATION_OFFSETS"))
        self.assertFalse(hasattr(cpl_mod, "rotation_offset_for_package"))

    def test_verified_m6_lcsc_corrections(self) -> None:
        expected = {
            "C50989": (270.0, 0.0, 0.0),  # U1-U8 SN74AHCT541PWR (TSSOP-20 -BL)
            "C84256": (0.0, 0.0, 0.0),  # D1-D18 Red 0805 LED
            "C2297": (0.0, 0.0, 0.0),  # D19-D28 Green 0805 LED
            "C2296": (0.0, 0.0, 0.0),  # D29-D46 Yellow 0805 LED
            "C965817": (0.0, 0.0, 0.0),  # D47-D63 Blue 0805 LED
            "C34499": (0.0, 0.0, 0.0),  # D64 White 0805 LED
        }
        for lcsc, want in expected.items():
            self.assertEqual(
                cpl_mod.correction_for_part("TSSOP-20_4.4x6.5mm_P0.65mm", lcsc),
                want,
                msg=f"Mismatch for {lcsc}",
            )

    def test_symmetric_passives_allowed_without_lcsc_entry(self) -> None:
        for pkg in (
            "R_0603_1608Metric",
            "C_0603_1608Metric",
            "C_1206_3216Metric",
            "L_0603_1608Metric",
            "Fuse_1206_3216Metric",
        ):
            self.assertEqual(
                cpl_mod.correction_for_part(pkg, "C9999999"),
                (0.0, 0.0, 0.0),
            )

    def test_unmapped_non_passive_fails_hard(self) -> None:
        for pkg in (
            "TSSOP-20_4.4x6.5mm_P0.65mm",
            "LED_0805_2012Metric",
            "SOIC-8_3.9x4.9mm_P1.27mm",
            "SOT-23",
            "D_SMA",
        ):
            with self.assertRaises(ValueError, msg=f"Expected failure for {pkg}"):
                cpl_mod.correction_for_part(pkg, "C9999999", designator="U99")

    def test_cli_fails_on_bottom_smt_without_allow_back(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = pathlib.Path(tmp)
            front = tdir / "front.csv"
            back = tdir / "back.csv"
            bom = tdir / "bom.csv"
            out = tdir / "cpl.csv"
            front.write_text(
                "Ref,Val,Package,PosX,PosY,Rot,Side\n"
                "R1,2.2k,R_0603_1608Metric,10.0,-10.0,0,top\n",
                encoding="utf-8",
            )
            back.write_text(
                "Ref,Val,Package,PosX,PosY,Rot,Side\n"
                "R2,2.2k,R_0603_1608Metric,12.0,-10.0,0,bottom\n",
                encoding="utf-8",
            )
            bom.write_text(
                "Comment,Designator,Footprint,LCSC Part #\n"
                '2.2k,"R1, R2",R_0603_1608Metric,C4190\n',
                encoding="utf-8",
            )
            rc = cpl_mod.main(
                [
                    "--front",
                    str(front),
                    "--back",
                    str(back),
                    "--bom",
                    str(bom),
                    "--output",
                    str(out),
                ]
            )
            self.assertNotEqual(rc, 0)
            self.assertFalse(out.exists())

            rc_allow = cpl_mod.main(
                [
                    "--front",
                    str(front),
                    "--back",
                    str(back),
                    "--bom",
                    str(bom),
                    "--output",
                    str(out),
                    "--allow-back",
                ]
            )
            self.assertEqual(rc_allow, 0)
            self.assertTrue(out.exists())

    def test_cli_fails_on_bom_cpl_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = pathlib.Path(tmp)
            front = tdir / "front.csv"
            bom = tdir / "bom.csv"
            out = tdir / "cpl.csv"
            front.write_text(
                "Ref,Val,Package,PosX,PosY,Rot,Side\n"
                "R1,2.2k,R_0603_1608Metric,10.0,-10.0,0,top\n",
                encoding="utf-8",
            )
            bom.write_text(
                "Comment,Designator,Footprint,LCSC Part #\n"
                '2.2k,"R1, R2",R_0603_1608Metric,C4190\n',
                encoding="utf-8",
            )
            rc = cpl_mod.main(
                [
                    "--front",
                    str(front),
                    "--bom",
                    str(bom),
                    "--output",
                    str(out),
                ]
            )
            self.assertNotEqual(rc, 0)
            self.assertFalse(out.exists())


class TestBomNetlistProductionParity(unittest.TestCase):
    """Verify BOM, netlist, and production/{bom,cpl}.csv invariants."""

    def test_bom_excludes_manual_tht_and_mechanical_parts(self) -> None:
        self.assertTrue(BOM_SRC_PATH.is_file(), f"Missing BOM: {BOM_SRC_PATH}")
        bom_refs = set(cpl_mod.read_bom_lcsc_map(BOM_SRC_PATH).keys())
        excluded = {
            "H601",
            "H602",
            "MH1",
            "MH2",
            "MH3",
            "MH4",
            "FID1",
            "FID2",
            "FID3",
            "FID4",
        }
        overlap = sorted(bom_refs & excluded)
        self.assertEqual(
            overlap, [], f"BOM unexpectedly contains excluded parts: {overlap}"
        )

    def test_production_bom_cpl_strict_147_top_parity(self) -> None:
        self.assertTrue(
            PROD_BOM_PATH.is_file(),
            f"Missing {PROD_BOM_PATH} — run 'make -C M6-Rebuild production' first",
        )
        self.assertTrue(
            PROD_CPL_PATH.is_file(),
            f"Missing {PROD_CPL_PATH} — run 'make -C M6-Rebuild production' first",
        )

        bom_map = cpl_mod.read_bom_lcsc_map(PROD_BOM_PATH)
        with PROD_CPL_PATH.open("r", encoding="utf-8", newline="") as handle:
            cpl_rows = list(csv.DictReader(handle))

        self.assertEqual(len(bom_map), 147)
        self.assertEqual(len(cpl_rows), 147)
        cpl_refs = {r["Designator"] for r in cpl_rows}
        self.assertEqual(cpl_refs, set(bom_map.keys()))

        excluded = {
            "H601",
            "H602",
            "MH1",
            "MH2",
            "MH3",
            "MH4",
            "FID1",
            "FID2",
            "FID3",
            "FID4",
        }
        self.assertEqual(sorted(cpl_refs & excluded), [])

        layers = {r["Layer"] for r in cpl_rows}
        self.assertEqual(layers, {"Top"}, f"Non-Top SMT layers found: {layers}")


class TestLivePcbInvariants(unittest.TestCase):
    """Mechanical, placement, and fabrication checks against live bravo_m6.kicad_pcb."""

    @classmethod
    def setUpClass(cls) -> None:
        if not PCB_PATH.is_file():
            raise AssertionError(f"Missing live PCB file: {PCB_PATH}")
        cls.pcb_text = PCB_PATH.read_text(encoding="utf-8")
        cls.fps = _parse_pcb_footprints(cls.pcb_text)

    def test_board_outline_rounded_envelope(self) -> None:
        pts, arc_count = _extract_edge_cuts_points(self.pcb_text)
        self.assertGreaterEqual(
            arc_count, 4, "Expected 4 rounded corner arcs in Edge.Cuts"
        )
        self.assertGreater(len(pts), 8, "Expected Edge.Cuts outline primitives")
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        self.assertAlmostEqual(min(xs), 0.0, places=2)
        self.assertAlmostEqual(max(xs), 139.70, places=2)
        self.assertAlmostEqual(min(ys), 0.0, places=2)
        self.assertAlmostEqual(max(ys), 91.44, places=2)

    def test_mounting_holes_and_stack_headers(self) -> None:
        expected = {
            "MH1": (3.81, 3.81),
            "MH2": (135.89, 3.81),
            "MH3": (3.81, 87.63),
            "MH4": (135.89, 87.63),
            "H601": (6.35, 21.59),
            "H602": (130.81, 21.59),
        }
        for ref, (ex, ey) in expected.items():
            self.assertIn(ref, self.fps, f"Missing footprint {ref}")
            fp = self.fps[ref]
            self.assertAlmostEqual(fp["x"], ex, places=2, msg=f"{ref} X")
            self.assertAlmostEqual(fp["y"], ey, places=2, msg=f"{ref} Y")

    def test_f_cu_only_smt(self) -> None:
        bottom_smt = [
            ref
            for ref, fp in self.fps.items()
            if "smd" in str(fp["attr"]) and fp["layer"] != "F.Cu"
        ]
        self.assertEqual(bottom_smt, [], f"Bottom-side SMT parts found: {bottom_smt}")

    def test_bottom_silkscreen_qr_and_repo_url(self) -> None:
        self.assertIn(
            '"https://github.com/domesticmouse/Bravo"',
            self.pcb_text,
            "Missing repo URL on silkscreen",
        )
        url_on_bsilks = re.search(
            r'\(gr_text "https://github\.com/domesticmouse/Bravo".*?\(layer "B\.SilkS"\)',
            self.pcb_text,
            re.DOTALL,
        )
        self.assertIsNotNone(url_on_bsilks, "Repo URL must be placed on B.SilkS")

        qr_rects = re.findall(
            r"\(gr_rect\s+\(start\s+(-?[0-9.]+)\s+(-?[0-9.]+)\)\s+"
            r'\(end\s+(-?[0-9.]+)\s+(-?[0-9.]+)\).*?\(layer "B\.SilkS"\)',
            self.pcb_text,
            re.DOTALL,
        )
        has_5x5_qr = any(
            math.isclose(abs(float(x1) - float(x0)), 5.0, abs_tol=0.05)
            and math.isclose(abs(float(y1) - float(y0)), 5.0, abs_tol=0.05)
            for x0, y0, x1, y1 in qr_rects
        )
        self.assertTrue(
            has_5x5_qr,
            f"Expected 5x5 mm JLCPCB QR placeholder gr_rect on B.SilkS (found: {qr_rects})",
        )

    def test_enig_stackup_and_imported_brutalist_panel_art(self) -> None:
        self.assertIn(
            '(copper_finish "ENIG")',
            self.pcb_text,
            "Expected ENIG copper finish in PCB stackup for F.Mask gold artwork",
        )
        f_silks_polys = len(
            re.findall(
                r'\(gr_poly\b.*?\(layer "F\.SilkS"\)',
                self.pcb_text,
                re.DOTALL,
            )
        )
        f_mask_polys = len(
            re.findall(
                r'\(gr_poly\b.*?\(layer "F\.Mask"\)',
                self.pcb_text,
                re.DOTALL,
            )
        )
        self.assertGreaterEqual(
            f_silks_polys,
            100,
            f"Expected imported brutalist F.SilkS polygons, found {f_silks_polys}",
        )
        self.assertGreaterEqual(
            f_mask_polys,
            20,
            f"Expected imported ENIG F.Mask polygons, found {f_mask_polys}",
        )

    def test_trace_fillet_arcs_present(self) -> None:
        arc_matches = re.findall(
            r"\t\(arc\s+\(start\s+(-?[0-9.]+)\s+(-?[0-9.]+)\)\s+"
            r"\(mid\s+(-?[0-9.]+)\s+(-?[0-9.]+)\)\s+"
            r"\(end\s+(-?[0-9.]+)\s+(-?[0-9.]+)\)",
            self.pcb_text,
        )
        self.assertGreaterEqual(
            len(arc_matches),
            500,
            f"Expected filleted copper trace arcs in PCB, found {len(arc_matches)}",
        )
        full_1mm = 0
        for sx, sy, mx, my, ex, ey in arc_matches:
            x1, y1 = float(sx), float(sy)
            x2, y2 = float(mx), float(my)
            x3, y3 = float(ex), float(ey)
            d = 2.0 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
            if abs(d) < 1e-9:
                continue
            cx = (
                (x1 * x1 + y1 * y1) * (y2 - y3)
                + (x2 * x2 + y2 * y2) * (y3 - y1)
                + (x3 * x3 + y3 * y3) * (y1 - y2)
            ) / d
            cy = (
                (x1 * x1 + y1 * y1) * (x3 - x2)
                + (x2 * x2 + y2 * y2) * (x1 - x3)
                + (x3 * x3 + y3 * y3) * (x2 - x1)
            ) / d
            r = math.hypot(x1 - cx, y1 - cy)
            self.assertLessEqual(r, 1.02, f"Fillet arc radius exceeded 1.0mm: {r:.3f}")
            if math.isclose(r, 1.0, abs_tol=0.02):
                full_1mm += 1
        self.assertGreaterEqual(
            full_1mm,
            250,
            f"Expected >= 250 full 1.0mm fillet arcs, found {full_1mm}",
        )


if __name__ == "__main__":
    unittest.main()
