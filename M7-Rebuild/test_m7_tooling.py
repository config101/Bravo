"""Pure-Python unit and pre-fab regression tests for Bravo M7 tooling and outputs.

Requires no pcbnew dependency; inspects bravo_m7.net, jlcpcb_bom.csv,
bravo_m7.kicad_pcb, and production/{bom,cpl}.csv directly.
"""

from __future__ import annotations

import csv
import math
import pathlib
import re
import tempfile
import unittest

import export_jlcpcb_cpl as cpl_mod
import power_trunk_check as ptc

M7_DIR = pathlib.Path(__file__).resolve().parent
NET_PATH = M7_DIR / "bravo_m7.net"
PCB_PATH = M7_DIR / "bravo_m7.kicad_pcb"
BOM_SRC_PATH = M7_DIR / "jlcpcb_bom.csv"
PROD_DIR = M7_DIR / "production"
PROD_BOM_PATH = PROD_DIR / "bom.csv"
PROD_CPL_PATH = PROD_DIR / "cpl.csv"


def _parse_cap_uf(value: str) -> float:
    """Parse a capacitor value string like '100nF', '4.7uF', '18pF' into uF."""
    m = re.match(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*([pnuµm]?)\s*[fF]?\s*$", value)
    if not m:
        raise ValueError(f"Unrecognized capacitor value: {value!r}")
    num = float(m.group(1))
    unit = m.group(2)
    scale = {
        "p": 1e-6,
        "n": 1e-3,
        "u": 1.0,
        "µ": 1.0,
        "m": 1e3,
        "": 1e6,
    }[unit]
    return num * scale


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


def _extract_edge_cuts_points(pcb_text: str) -> list[tuple[float, float]]:
    """Collect all (x, y) coordinates from Edge.Cuts gr_line and gr_arc primitives."""
    pts: list[tuple[float, float]] = []
    for prim in re.finditer(
        r"\(gr_(?:line|arc)\b.*?\(layer \"Edge\.Cuts\"\).*?\)\n",
        pcb_text,
        re.DOTALL,
    ):
        block = prim.group(0)
        for coord in re.finditer(
            r"\((?:start|mid|end)\s+(-?[0-9.]+)\s+(-?[0-9.]+)\)", block
        ):
            pts.append((float(coord.group(1)), float(coord.group(2))))
    return pts


class TestExportJlcpcbCpl(unittest.TestCase):
    """Unit and policy tests for export_jlcpcb_cpl.py."""

    def test_rotation_offsets_fallback_removed(self) -> None:
        self.assertFalse(hasattr(cpl_mod, "ROTATION_OFFSETS"))
        self.assertFalse(hasattr(cpl_mod, "rotation_offset_for_package"))

    def test_verified_m7_lcsc_corrections(self) -> None:
        expected = {
            "C7434411": (270.0, 0.0, 0.0),  # U1 PY32F071R1BU6TR
            "C128577": (270.0, 0.0, 0.0),  # U10/U11 MCP23S17T-E/SS
            "C192893": (270.0, 0.0, 0.0),  # U4 SL2.1A
            "C2977777": (270.0, 0.0, 0.0),  # U8 CH340N
            "C368730": (0.0, 0.0, 0.0),  # Y2 12 MHz crystal
            "C2894897": (0.0, 0.0, -1.335),  # J2 USB-C centroid shift
        }
        for lcsc, want in expected.items():
            self.assertEqual(
                cpl_mod.correction_for_part("QFN-64", lcsc),
                want,
                msg=f"Mismatch for {lcsc}",
            )

    def test_symmetric_passives_allowed_without_lcsc_entry(self) -> None:
        for pkg in (
            "R_0402_1005Metric",
            "C_0402_1005Metric",
            "L_0603_1608Metric",
            "Fuse_1206_3216Metric",
        ):
            self.assertEqual(
                cpl_mod.correction_for_part(pkg, "C9999999"),
                (0.0, 0.0, 0.0),
            )

    def test_unmapped_non_passive_fails_hard(self) -> None:
        for pkg in (
            "QFN-64-1EP_8x8mm_P0.4mm_EP6.5x6.5mm",
            "SSOP-28_5.3x10.2mm_P0.65mm",
            "SOIC-8_3.9x4.9mm_P1.27mm",
            "SOT-23",
            "LED_0805_2012Metric",
            "D_SMA",
        ):
            with self.assertRaises(ValueError, msg=f"Expected failure for {pkg}"):
                cpl_mod.correction_for_part(pkg, "C9999999", designator="U99")

    def test_usb_c_centroid_offset_at_180_deg(self) -> None:
        # J2 at rot=180 deg with dy_local=-1.335 -> dy_pos = -(-1.335)*cos(180) = -1.335
        x, y = cpl_mod.apply_centroid_offset(45.0, -3.8, 180.0, 0.0, -1.335, "Top")
        self.assertAlmostEqual(x, 45.0, places=4)
        self.assertAlmostEqual(y, -5.135, places=4)

    def test_cli_fails_on_bottom_smt_without_allow_back(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = pathlib.Path(tmp)
            front = tdir / "front.csv"
            back = tdir / "back.csv"
            bom = tdir / "bom.csv"
            out = tdir / "cpl.csv"
            front.write_text(
                "Ref,Val,Package,PosX,PosY,Rot,Side\n"
                "R1,10k,R_0402_1005Metric,10.0,-10.0,0,top\n",
                encoding="utf-8",
            )
            back.write_text(
                "Ref,Val,Package,PosX,PosY,Rot,Side\n"
                "R2,10k,R_0402_1005Metric,12.0,-10.0,0,bottom\n",
                encoding="utf-8",
            )
            bom.write_text(
                "Comment,Designator,Footprint,LCSC Part #\n"
                '10k,"R1, R2",R_0402_1005Metric,C25744\n',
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
                "R1,10k,R_0402_1005Metric,10.0,-10.0,0,top\n",
                encoding="utf-8",
            )
            bom.write_text(
                "Comment,Designator,Footprint,LCSC Part #\n"
                '10k,"R1, R2",R_0402_1005Metric,C25744\n',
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


class TestPowerTrunkCheck(unittest.TestCase):
    """Unit tests for power_trunk_check.py."""

    def test_trunk_continuity_pass_and_undersized_track_fail(self) -> None:
        spec = ptc.TrunkSpec(
            net="+5V",
            required_endpoints=[("A", 0.0, 0.0), ("B", 10.0, 0.0)],
            min_width=0.60,
        )
        ok_tracks = {"+5V": [ptc.TrackSeg(0, 0.0, 0.0, 10.0, 0.0, 0.65)]}
        self.assertEqual(ptc.verify_trunk_specs(ok_tracks, {}, [spec], []), [])

        thin_tracks = {"+5V": [ptc.TrackSeg(0, 0.0, 0.0, 10.0, 0.0, 0.30)]}
        errs = ptc.verify_trunk_specs(thin_tracks, {}, [spec], [])
        self.assertEqual(len(errs), 1)
        self.assertIn("+5V", errs[0])

    def test_undersized_via_breaks_layer_bridge(self) -> None:
        spec = ptc.TrunkSpec(
            net="VIN",
            required_endpoints=[("A", 0.0, 0.0), ("B", 10.0, 0.0)],
            min_width=0.60,
            min_via_diam=0.70,
            min_via_drill=0.35,
        )
        tracks = {
            "VIN": [
                ptc.TrackSeg(0, 0.0, 0.0, 5.0, 0.0, 0.65),
                ptc.TrackSeg(1, 5.0, 0.0, 10.0, 0.0, 0.65),
            ]
        }
        small_via = {"VIN": [ptc.ViaInfo(5.0, 0.0, diam=0.50, drill=0.30)]}
        self.assertTrue(ptc.verify_trunk_specs(tracks, small_via, [spec], []))

        big_via = {"VIN": [ptc.ViaInfo(5.0, 0.0, diam=0.75, drill=0.40)]}
        self.assertEqual(ptc.verify_trunk_specs(tracks, big_via, [spec], []), [])

    def test_stub_endpoints_and_tht_points(self) -> None:
        spec = ptc.TrunkSpec(
            net="VIN_RAW",
            required_endpoints=[("J4.1", 0.0, 0.0), ("D1.2", 10.0, 0.0)],
            min_width=0.60,
            tht_points=[(0.0, 0.0)],
            stub_endpoints=[(10.0, 0.0)],
            max_stub_len=1.8,
            min_stub_width=0.25,
        )
        # THT bridges F.Cu/B.Cu at (0,0), trunk runs on B.Cu to (9,0), 1.0mm stub to (10,0)
        tracks = {
            "VIN_RAW": [
                ptc.TrackSeg(0, 0.0, 0.0, 0.0, 0.0, 0.65),
                ptc.TrackSeg(1, 0.0, 0.0, 9.0, 0.0, 0.65),
                ptc.TrackSeg(1, 9.0, 0.0, 10.0, 0.0, 0.30),
            ]
        }
        self.assertEqual(ptc.verify_trunk_specs(tracks, {}, [spec], []), [])

        # Exceeding max_stub_len fails
        long_stub = {
            "VIN_RAW": [
                ptc.TrackSeg(1, 0.0, 0.0, 7.0, 0.0, 0.65),
                ptc.TrackSeg(1, 7.0, 0.0, 10.0, 0.0, 0.30),
            ]
        }
        self.assertTrue(ptc.verify_trunk_specs(long_stub, {}, [spec], []))

    def test_low_current_spec(self) -> None:
        lc = ptc.LowCurrentSpec(net="+3V3", min_width=0.35)
        self.assertEqual(
            ptc.verify_trunk_specs(
                {"+3V3": [ptc.TrackSeg(0, 0.0, 0.0, 5.0, 0.0, 0.35)]}, {}, [], [lc]
            ),
            [],
        )
        errs = ptc.verify_trunk_specs(
            {"+3V3": [ptc.TrackSeg(0, 0.0, 0.0, 5.0, 0.0, 0.20)]}, {}, [], [lc]
        )
        self.assertEqual(len(errs), 1)
        self.assertIn("+3V3", errs[0])


class TestBomNetlistProductionParity(unittest.TestCase):
    """Verify BOM, netlist, and production/{bom,cpl}.csv invariants."""

    def test_netlist_zero_pwr_flag_and_usb_capacitance(self) -> None:
        self.assertTrue(NET_PATH.is_file(), f"Missing netlist: {NET_PATH}")
        net_text = NET_PATH.read_text(encoding="utf-8")

        comp_values: dict[str, str] = {}
        for blk in net_text.split("    (comp\n")[1:]:
            ref_m = re.search(r'\(ref "([^"]+)"\)', blk)
            val_m = re.search(r'\(value "([^"]+)"\)', blk)
            if ref_m and val_m:
                comp_values[ref_m.group(1)] = val_m.group(1)

        pwr_flags = [
            ref
            for ref, val in comp_values.items()
            if "PWR_FLAG" in ref.upper() or "PWR_FLAG" in val.upper()
        ]
        self.assertEqual(pwr_flags, [], f"Unexpected PWR_FLAG parts: {pwr_flags}")

        # Sum populated capacitors connected to USB-side rails
        bom_refs = set(cpl_mod.read_bom_lcsc_map(BOM_SRC_PATH).keys())
        usb_nets = {
            "VBUS",
            "VBUS_FUSED",
            "HUB_VCC5",
            "+5V_LOCAL",
            "+5V",
            "VCCA",
            "+3V3",
        }
        usb_caps: set[str] = set()
        for net_blk in net_text.split("    (net\n")[1:]:
            name_m = re.search(r'\(name "([^"]+)"\)', net_blk)
            if not name_m or name_m.group(1) not in usb_nets:
                continue
            for node_m in re.finditer(r'\(ref "([^"]+)"\)', net_blk):
                ref = node_m.group(1)
                if ref.startswith("C") and ref in bom_refs:
                    usb_caps.add(ref)

        total_uf = sum(_parse_cap_uf(comp_values[ref]) for ref in usb_caps)
        self.assertGreater(total_uf, 0.0)
        self.assertLess(
            total_uf,
            10.0,
            f"USB-side capacitance {total_uf:.2f} uF >= 10.0 uF limit ({sorted(usb_caps)})",
        )

    def test_bom_excludes_dnp_and_manual_tht(self) -> None:
        self.assertTrue(BOM_SRC_PATH.is_file(), f"Missing BOM: {BOM_SRC_PATH}")
        bom_refs = set(cpl_mod.read_bom_lcsc_map(BOM_SRC_PATH).keys())
        excluded = {
            "R1",
            "TP1",
            "TP2",
            "TP3",
            "TP4",
            "TP5",
            "TP6",
            "J1",
            "J3",
            "J4",
            "H701",
            "H702",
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

    def test_production_bom_cpl_strict_82_top_parity(self) -> None:
        self.assertTrue(
            PROD_BOM_PATH.is_file(),
            f"Missing {PROD_BOM_PATH} — run 'make -C M7-Rebuild production' first",
        )
        self.assertTrue(
            PROD_CPL_PATH.is_file(),
            f"Missing {PROD_CPL_PATH} — run 'make -C M7-Rebuild production' first",
        )

        bom_map = cpl_mod.read_bom_lcsc_map(PROD_BOM_PATH)
        with PROD_CPL_PATH.open("r", encoding="utf-8", newline="") as handle:
            cpl_rows = list(csv.DictReader(handle))

        self.assertEqual(len(bom_map), 82)
        self.assertEqual(len(cpl_rows), 82)
        self.assertEqual({r["Designator"] for r in cpl_rows}, set(bom_map.keys()))

        layers = {r["Layer"] for r in cpl_rows}
        self.assertEqual(layers, {"Top"}, f"Non-Top SMT layers found: {layers}")


class TestLivePcbInvariants(unittest.TestCase):
    """Mechanical, placement, and fabrication checks against live bravo_m7.kicad_pcb."""

    @classmethod
    def setUpClass(cls) -> None:
        if not PCB_PATH.is_file():
            raise AssertionError(f"Missing live PCB file: {PCB_PATH}")
        cls.pcb_text = PCB_PATH.read_text(encoding="utf-8")
        cls.fps = _parse_pcb_footprints(cls.pcb_text)

    def test_board_outline_envelope_and_tab(self) -> None:
        pts = _extract_edge_cuts_points(self.pcb_text)
        self.assertGreater(len(pts), 8, "Expected Edge.Cuts outline primitives")
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        self.assertAlmostEqual(min(xs), 0.0, places=2)
        self.assertAlmostEqual(max(xs), 139.70, places=2)
        self.assertAlmostEqual(min(ys), 0.0, places=2)
        self.assertAlmostEqual(max(ys), 104.14, places=2)

        # Verify centered 64.00 x 12.70 mm bottom tab (X in [37.85, 101.85], Y in [91.44, 104.14])
        tab_pts = [(x, y) for x, y in pts if y > 91.50]
        self.assertTrue(tab_pts, "Missing bottom switch tab in Edge.Cuts")
        tab_xs = [p[0] for p in tab_pts]
        self.assertAlmostEqual(min(tab_xs), 37.85, places=2)
        self.assertAlmostEqual(max(tab_xs), 101.85, places=2)
        self.assertAlmostEqual(max(tab_xs) - min(tab_xs), 64.00, places=2)

    def test_mounting_holes_and_stack_headers(self) -> None:
        expected = {
            "MH1": (3.81, 3.81),
            "MH2": (135.89, 3.81),
            "MH3": (3.81, 87.63),
            "MH4": (135.89, 87.63),
            "H701": (6.35, 21.59),
            "H702": (130.81, 21.59),
        }
        for ref, (ex, ey) in expected.items():
            self.assertIn(ref, self.fps, f"Missing footprint {ref}")
            fp = self.fps[ref]
            self.assertAlmostEqual(fp["x"], ex, places=2, msg=f"{ref} X")
            self.assertAlmostEqual(fp["y"], ey, places=2, msg=f"{ref} Y")

    def test_top_edge_connectors_and_bottom_tab_switches(self) -> None:
        for ref in ("J4", "J2", "J1"):
            self.assertIn(ref, self.fps, f"Missing top-edge connector {ref}")
            self.assertLess(
                float(self.fps[ref]["y"]),
                16.0,
                f"{ref} should be positioned along the top edge",
            )

        for ref in ("SW3", "SW2", "SW701", "SW703"):
            self.assertIn(ref, self.fps, f"Missing tab switch {ref}")
            x = float(self.fps[ref]["x"])
            y = float(self.fps[ref]["y"])
            self.assertGreater(x, 37.85, f"{ref} X outside tab")
            self.assertLess(x, 101.85, f"{ref} X outside tab")
            self.assertGreater(y, 91.44, f"{ref} Y outside tab")
            self.assertLess(y, 104.14, f"{ref} Y outside tab")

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


if __name__ == "__main__":
    unittest.main()
