#!/usr/bin/env python3
"""Convert KiCad SMD position CSVs to JLCPCB CPL format with rotation offsets and BOM parity checks."""

from __future__ import annotations

import argparse
import csv
import math
import pathlib
import re
import sys

# Per-LCSC verified (rotation_offset_deg, dx_local_mm, dy_local_mm) against
# EasyEDA / JLCPCB 0-degree footprint origins in KiCad's unrotated local frame
# (+X right, +Y down). See docs/research/m6-lcsc-cpl-rotations.md.
LCSC_CORRECTIONS: dict[str, tuple[float, float, float]] = {
    "C50989": (
        270.0,
        0.0,
        0.0,
    ),  # U1-U8 SN74AHCT541PWR: TSSOP-20 -BL -> +270 deg CCW to TL
    "C84256": (0.0, 0.0, 0.0),  # D1-D18 NCD0805R1 (Red): LED0805-RD (K left == KiCad)
    "C2297": (
        0.0,
        0.0,
        0.0,
    ),  # D19-D28 KT-0805G (Green): LED0805-R-RD (K left == KiCad)
    "C2296": (
        0.0,
        0.0,
        0.0,
    ),  # D29-D46 KT-0805Y (Yellow): LED0805-R-RD (K left == KiCad)
    "C965817": (
        0.0,
        0.0,
        0.0,
    ),  # D47-D63 XL-2012UBC (Blue): LED0805-RD (K left == KiCad)
    "C34499": (0.0, 0.0, 0.0),  # D64 KT-0805W (White): LED0805-R-RD (K left == KiCad)
}

# Only non-polarized, symmetric 2-pin passives may default to (0.0, 0.0, 0.0)
# without an explicit LCSC_CORRECTIONS entry.
SYMMETRIC_PASSIVE_PREFIXES: tuple[str, ...] = ("R_", "C_", "L_", "Fuse_")

# New M6 LCSC parts requiring visual Pin-1 / cathode sign-off in JLCPCB's 3D SMT preview.
PREVIEW_SIGNOFF_LCSC: tuple[str, ...] = (
    "C50989",
    "C2296",
    "C965817",
    "C34499",
)

SIDE_MAP: dict[str, str] = {
    "top": "Top",
    "bottom": "Bottom",
}


def is_symmetric_passive_package(package: str) -> bool:
    """Return True if a KiCad footprint name is a symmetric 2-pin passive."""
    return package.strip().startswith(SYMMETRIC_PASSIVE_PREFIXES)


def correction_for_part(
    package: str,
    lcsc: str | None = None,
    designator: str | None = None,
) -> tuple[float, float, float]:
    """Return (rotation_offset_deg, dx_local_mm, dy_local_mm) for a part.

    Raises ValueError if a non-passive footprint is not explicitly mapped in
    LCSC_CORRECTIONS.
    """
    if lcsc:
        norm = lcsc.strip().upper()
        if norm in LCSC_CORRECTIONS:
            return LCSC_CORRECTIONS[norm]
    if is_symmetric_passive_package(package):
        return (0.0, 0.0, 0.0)
    who = f" {designator}" if designator else ""
    raise ValueError(
        f"Unmapped non-passive part{who} (package={package.strip()!r}, "
        f"LCSC={lcsc!r}) is missing from LCSC_CORRECTIONS; add a verified "
        "entry before exporting CPL."
    )


def apply_centroid_offset(
    pos_x: float,
    pos_y: float,
    raw_rot_deg: float,
    dx_local: float,
    dy_local: float,
    layer: str,
) -> tuple[float, float]:
    """Shift a KiCad Y-up pos coordinate by a local Y-down footprint origin offset."""
    if dx_local == 0.0 and dy_local == 0.0:
        return (pos_x, pos_y)
    if layer == "Bottom":
        dx_local = -dx_local
    rad = math.radians(raw_rot_deg)
    dx_pos = dx_local * math.cos(rad) + dy_local * math.sin(rad)
    dy_pos = dx_local * math.sin(rad) - dy_local * math.cos(rad)
    return (pos_x + dx_pos, pos_y + dy_pos)


def format_rotation(raw_rot: str, offset: float) -> str:
    """Normalize rotation to [0, 360) and format cleanly without trailing zeros."""
    normalized = (float(raw_rot) + offset) % 360.0
    if abs(normalized - 360.0) < 1e-6 or abs(normalized) < 1e-6:
        return "0"
    rounded = round(normalized)
    if abs(normalized - rounded) < 1e-6:
        return str(int(rounded) % 360)
    formatted = f"{normalized:.4f}".rstrip("0").rstrip(".")
    return "0" if formatted in ("", "-0") else formatted


def natural_designator_key(designator: str) -> tuple[str, int, str]:
    """Sort key ordering designators by alphabetic prefix then numeric index."""
    match = re.match(r"^([A-Za-z]+)(\d+)(.*)$", designator.strip())
    if match:
        return (match.group(1), int(match.group(2)), match.group(3))
    return (designator.strip(), 0, "")


def read_pos_csv(path: pathlib.Path) -> list[dict[str, str]]:
    """Read a KiCad position CSV file using UTF-8 BOM-safe decoding."""
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"Ref", "Package", "PosX", "PosY", "Rot", "Side"}
        fieldnames = set(reader.fieldnames or [])
        missing_cols = required - fieldnames
        if missing_cols:
            raise ValueError(
                f"{path} is missing expected KiCad pos columns: {sorted(missing_cols)}"
            )
        return [row for row in reader if any((v or "").strip() for v in row.values())]


def read_bom_lcsc_map(bom_path: pathlib.Path) -> dict[str, str]:
    """Extract and validate a designator -> LCSC Part # map from a JLCPCB BOM CSV."""
    with bom_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"Comment", "Designator", "Footprint", "LCSC Part #"}
        fieldnames = set(reader.fieldnames or [])
        missing_cols = required - fieldnames
        if missing_cols:
            raise ValueError(
                f"{bom_path} is missing expected JLCPCB BOM columns: {sorted(missing_cols)}"
            )

        bom_lcsc_map: dict[str, str] = {}
        duplicates: list[str] = []
        missing_lcsc: list[str] = []

        for row_idx, row in enumerate(reader, start=2):
            lcsc = (row.get("LCSC Part #") or "").strip().upper()
            raw_refs = (row.get("Designator") or "").strip()
            if not raw_refs:
                raise ValueError(f"{bom_path}:{row_idx} has an empty Designator cell")
            refs = [ref.strip() for ref in raw_refs.split(",") if ref.strip()]
            if not lcsc.startswith("C") or len(lcsc) < 2:
                missing_lcsc.append(f"row {row_idx} ({', '.join(refs)}): {lcsc!r}")
            for ref in refs:
                if ref in bom_lcsc_map:
                    duplicates.append(ref)
                bom_lcsc_map[ref] = lcsc

    if missing_lcsc:
        raise ValueError(
            f"{bom_path} has invalid/missing LCSC Part # entries: {'; '.join(missing_lcsc)}"
        )
    if duplicates:
        raise ValueError(
            f"{bom_path} contains duplicate BOM designators: {sorted(set(duplicates))}"
        )
    return bom_lcsc_map


def convert_rows(
    rows: list[dict[str, str]],
    bom_lcsc_map: dict[str, str] | None = None,
) -> list[tuple[str, str, str, str, str]]:
    """Transform KiCad pos rows into sorted JLCPCB CPL tuples."""
    placements: list[tuple[str, str, str, str, str]] = []
    seen_refs: set[str] = set()
    duplicates: list[str] = []

    for row in rows:
        designator = row["Ref"].strip()
        if designator in seen_refs:
            duplicates.append(designator)
        seen_refs.add(designator)

        side_key = row["Side"].strip().lower()
        if side_key not in SIDE_MAP:
            raise ValueError(f"Unknown placement side {row['Side']!r} for {designator}")
        layer = SIDE_MAP[side_key]

        lcsc = bom_lcsc_map.get(designator) if bom_lcsc_map else None
        rot_offset, dx_local, dy_local = correction_for_part(
            row["Package"], lcsc, designator=designator
        )
        raw_rot = float(row["Rot"])
        rot_str = format_rotation(row["Rot"], rot_offset)
        adj_x, adj_y = apply_centroid_offset(
            float(row["PosX"]),
            float(row["PosY"]),
            raw_rot,
            dx_local,
            dy_local,
            layer,
        )
        mid_x = f"{adj_x:.4f}"
        mid_y = f"{adj_y:.4f}"
        placements.append((designator, mid_x, mid_y, rot_str, layer))

    if duplicates:
        raise ValueError(f"Duplicate CPL designators found: {sorted(set(duplicates))}")

    placements.sort(key=lambda item: natural_designator_key(item[0]))
    return placements


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Generate a verified JLCPCB CPL CSV from KiCad SMD position CSVs."
    )
    parser.add_argument(
        "--front",
        required=True,
        type=pathlib.Path,
        help="Path to KiCad front-side SMD position CSV.",
    )
    parser.add_argument(
        "--back",
        type=pathlib.Path,
        default=None,
        help="Optional path to KiCad back-side SMD position CSV.",
    )
    parser.add_argument(
        "--bom",
        required=True,
        type=pathlib.Path,
        help="Path to JLCPCB BOM CSV for strict 1-to-1 designator parity.",
    )
    parser.add_argument(
        "--output",
        required=True,
        type=pathlib.Path,
        help="Output JLCPCB CPL CSV path.",
    )
    parser.add_argument(
        "--allow-back",
        action="store_true",
        help="Allow back-side SMT placements instead of failing.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Entrypoint for JLCPCB CPL generation and BOM parity verification."""
    args = parse_args(argv)

    front_rows = read_pos_csv(args.front)
    back_rows = read_pos_csv(args.back) if args.back is not None else []

    if back_rows and not args.allow_back:
        back_refs = [row["Ref"].strip() for row in back_rows]
        print(
            f"ERROR: Found {len(back_rows)} back-side SMT placements ({', '.join(back_refs)}), "
            "which violates the single-sided F.Cu PCBA rule. Pass --allow-back to include them.",
            file=sys.stderr,
        )
        return 1

    all_rows = [*front_rows, *back_rows] if args.allow_back else front_rows
    if not args.allow_back:
        bottom_in_front = [
            row["Ref"].strip()
            for row in front_rows
            if row["Side"].strip().lower() == "bottom"
        ]
        if bottom_in_front:
            print(
                f"ERROR: Found {len(bottom_in_front)} Bottom-layer placements in front CSV "
                f"({', '.join(bottom_in_front)}), which violates the single-sided F.Cu PCBA rule. "
                "Pass --allow-back to include them.",
                file=sys.stderr,
            )
            return 1

    try:
        bom_lcsc_map = read_bom_lcsc_map(args.bom)
        bom_designators = set(bom_lcsc_map.keys())
        placements = convert_rows(all_rows, bom_lcsc_map)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    cpl_designators = {row[0] for row in placements}

    missing_in_cpl = sorted(
        bom_designators - cpl_designators, key=natural_designator_key
    )
    extra_in_cpl = sorted(cpl_designators - bom_designators, key=natural_designator_key)
    if missing_in_cpl or extra_in_cpl:
        print(
            "ERROR: BOM/CPL designator parity mismatch!\n"
            f"  In BOM but missing from CPL ({len(missing_in_cpl)}): {missing_in_cpl}\n"
            f"  In CPL but missing from BOM ({len(extra_in_cpl)}): {extra_in_cpl}",
            file=sys.stderr,
        )
        return 1

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["Designator", "Mid X", "Mid Y", "Rotation", "Layer"])
        writer.writerows(placements)

    count = len(placements)
    print(
        f"Wrote {count} SMT placements to {args.output} "
        f"(BOM parity: {count}/{len(bom_designators)}, back SMT: {len(back_rows)})"
    )
    print(
        "PRE-ORDER REMINDER: Visually verify Pin-1 / cathode orientations in JLCPCB's 3D SMT "
        f"assembly preview for: {', '.join(PREVIEW_SIGNOFF_LCSC)}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
