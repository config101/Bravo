#!/usr/bin/env python3
"""Reusable KiCad 10 pcbnew helpers for netlist parsing, board init, routing, and GND zones."""

from __future__ import annotations

import argparse
import heapq
import math
import os
import pathlib
import sys
import tempfile
from collections.abc import Callable, Sequence

KICAD_PYTHON = pathlib.Path(
    "/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3"
)

try:
    import pcbnew
except ModuleNotFoundError:
    if KICAD_PYTHON.exists():
        os.execv(str(KICAD_PYTHON), [str(KICAD_PYTHON), *sys.argv])
    raise

FP_DIR = pathlib.Path("/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints")


def parse_sexpr(text: str) -> list:
    """Parse a KiCad S-expression string into nested Python lists and strings."""
    tokens: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
        elif ch in ("(", ")"):
            tokens.append(ch)
            i += 1
        elif ch == '"':
            i += 1
            buf: list[str] = []
            while i < n:
                c = text[i]
                if c == "\\":
                    i += 1
                    if i < n:
                        esc = text[i]
                        buf.append({"n": "\n", "r": "\r", "t": "\t"}.get(esc, esc))
                        i += 1
                elif c == '"':
                    i += 1
                    break
                else:
                    buf.append(c)
                    i += 1
            tokens.append("".join(buf))
        else:
            j = i
            while j < n and not text[j].isspace() and text[j] not in ("(", ")"):
                j += 1
            tokens.append(text[i:j])
            i = j

    stack: list[list] = [[]]
    for tok in tokens:
        if tok == "(":
            new_list: list = []
            stack[-1].append(new_list)
            stack.append(new_list)
        elif tok == ")":
            stack.pop()
        else:
            stack[-1].append(tok)
    return stack[0][0]


def _find_child(node: list, tag: str) -> list | None:
    for item in node[1:]:
        if isinstance(item, list) and item and item[0] == tag:
            return item
    return None


def _find_children(node: list, tag: str) -> list[list]:
    return [
        item for item in node[1:] if isinstance(item, list) and item and item[0] == tag
    ]


def parse_netlist(
    net_path: pathlib.Path, *, dnp_prefixes: tuple[str, ...] = ()
) -> tuple[dict[str, dict], list[dict]]:
    """Extract components (with fields & DNP flags) and nets from a KiCad .net file."""
    tree = parse_sexpr(net_path.read_text(encoding="utf-8"))
    comps_node = _find_child(tree, "components")
    nets_node = _find_child(tree, "nets")
    if comps_node is None or nets_node is None:
        raise ValueError(f"Missing components or nets section in {net_path}")

    components: dict[str, dict] = {}
    for comp in _find_children(comps_node, "comp"):
        ref_node = _find_child(comp, "ref")
        val_node = _find_child(comp, "value")
        fp_node = _find_child(comp, "footprint")
        ts_node = _find_child(comp, "tstamp") or _find_child(comp, "tstamps")
        if not (ref_node and val_node and fp_node):
            raise ValueError(f"Malformed component entry in {net_path}: {comp}")
        ref = ref_node[1]
        value = val_node[1]
        footprint = fp_node[1]
        tstamp = (
            ts_node[1] if ts_node else f"00000000-0000-0000-0000-{len(components):012d}"
        )

        fields: dict[str, str] = {}
        fields_node = _find_child(comp, "fields")
        if fields_node:
            for fld in _find_children(fields_node, "field"):
                name_n = _find_child(fld, "name")
                if name_n and len(name_n) >= 2:
                    fname = name_n[1]
                    fval = fld[2] if len(fld) >= 3 and isinstance(fld[2], str) else ""
                    fields[fname] = fval

        dnp = False
        exclude_from_bom = False
        exclude_from_pos = False
        for prop in _find_children(comp, "property"):
            pname = _find_child(prop, "name")
            pval = _find_child(prop, "value")
            if pname and len(pname) >= 2:
                key = pname[1]
                key_l = key.lower()
                if pval and len(pval) >= 2:
                    val = pval[1]
                    fields[key] = val
                    val_l = val.strip().lower()
                    if key_l == "dnp" and val_l in ("", "1", "true", "yes", "dnp"):
                        dnp = True
                    elif key_l == "exclude_from_bom" and val_l in (
                        "",
                        "1",
                        "true",
                        "yes",
                    ):
                        exclude_from_bom = True
                    elif key_l == "exclude_from_pos_files" and val_l in (
                        "",
                        "1",
                        "true",
                        "yes",
                    ):
                        exclude_from_pos = True
                else:
                    if key_l == "dnp":
                        dnp = True
                    elif key_l == "exclude_from_bom":
                        exclude_from_bom = True
                    elif key_l == "exclude_from_pos_files":
                        exclude_from_pos = True
        if _find_child(comp, "dnp") is not None:
            dnp = True
        if _find_child(comp, "exclude_from_bom") is not None:
            exclude_from_bom = True
        if _find_child(comp, "exclude_from_pos_files") is not None:
            exclude_from_pos = True
        jlcpcb_cls = fields.get("JLCPCB_Class", "").strip().lower()
        if (
            "DNP" in fields.get("Notes", "")
            or jlcpcb_cls == "dnp"
            or (dnp_prefixes and ref.startswith(dnp_prefixes))
        ):
            dnp = True
        elif jlcpcb_cls == "manual tht":
            exclude_from_pos = True

        components[ref] = {
            "ref": ref,
            "value": value,
            "footprint": footprint,
            "tstamp": tstamp,
            "fields": fields,
            "dnp": dnp,
            "exclude_from_bom": exclude_from_bom or dnp,
            "exclude_from_pos_files": exclude_from_pos or dnp,
        }

    nets: list[dict] = []
    for net_n in _find_children(nets_node, "net"):
        code_n = _find_child(net_n, "code")
        name_n = _find_child(net_n, "name")
        if not (code_n and name_n):
            continue
        nodes: list[tuple[str, str]] = []
        for nd in _find_children(net_n, "node"):
            r_n = _find_child(nd, "ref")
            p_n = _find_child(nd, "pin")
            if r_n and p_n:
                nodes.append((r_n[1], p_n[1]))
        nets.append({"code": int(code_n[1]), "name": name_n[1], "nodes": nodes})

    return components, nets


def parse_schematic_unit1_uuids(sch_path: pathlib.Path) -> dict[str, str]:
    """Extract unit-1 symbol UUIDs from a flat single-sheet schematic.

    Note: Hierarchical multi-sheet schematics store per-instance refs and paths
    under `(instances ...)`, which is outside the scope of this flat helper.
    """
    tree = parse_sexpr(sch_path.read_text(encoding="utf-8"))
    uuids: dict[str, str] = {}
    for sym in _find_children(tree, "symbol"):
        ref = None
        for prop in _find_children(sym, "property"):
            if len(prop) >= 3 and prop[1] == "Reference":
                ref = prop[2]
                break
        unit_n = _find_child(sym, "unit")
        uuid_n = _find_child(sym, "uuid")
        if ref and not ref.startswith("#") and unit_n and uuid_n and unit_n[1] == "1":
            uuids[ref] = uuid_n[1]
    return uuids


def load_footprint(
    lib: str,
    fp_name: str,
    *,
    custom_fp_dirs: Sequence[pathlib.Path | str] = (),
    fp_dir: pathlib.Path = FP_DIR,
) -> pcbnew.FOOTPRINT:
    """Load a footprint from custom project libraries first, falling back to stock libs."""
    for base_dir in (*custom_fp_dirs, fp_dir):
        lib_path = pathlib.Path(base_dir) / f"{lib}.pretty"
        if lib_path.exists():
            fp = pcbnew.FootprintLoad(str(lib_path), fp_name)
            if fp is not None:
                return fp
    raise RuntimeError(f"Failed to load footprint {lib}:{fp_name}")


def create_base_board(
    out_path: pathlib.Path,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    *,
    title: str = "PROJECT PCB",
    revision: str = "Rev 1.0",
    date: str = "2026-11",
    company: str = "",
    track_width: float = 0.25,
    clearance: float = 0.20,
    via_diam: float = 0.60,
    via_drill: float = 0.30,
    edge_clearance: float = 0.40,
    set_board_origin: bool = True,
) -> pcbnew.BOARD:
    """Create a fresh KiCad 10 PCB via LoadBoard() shell with rectangular Edge.Cuts outline."""
    minimal_pcb = """(kicad_pcb
\t(version 20240108)
\t(generator "pcbnew")
\t(generator_version "10.0")
\t(general
\t\t(thickness 1.6)
\t\t(legacy_teardrops no)
\t)
\t(paper "A4")
\t(layers
\t\t(0 "F.Cu" signal)
\t\t(2 "B.Cu" signal)
\t\t(9 "F.Adhes" user "F.Adhesive")
\t\t(11 "B.Adhes" user "B.Adhesive")
\t\t(13 "F.Paste" user)
\t\t(15 "B.Paste" user)
\t\t(5 "F.SilkS" user "F.Silkscreen")
\t\t(7 "B.SilkS" user "B.Silkscreen")
\t\t(1 "F.Mask" user)
\t\t(3 "B.Mask" user)
\t\t(17 "Dwgs.User" user "User.Drawings")
\t\t(19 "Cmts.User" user "User.Comments")
\t\t(21 "Eco1.User" user "User.Eco1")
\t\t(23 "Eco2.User" user "User.Eco2")
\t\t(25 "Edge.Cuts" user)
\t\t(27 "Margin" user)
\t\t(31 "F.CrtYd" user "F.Courtyard")
\t\t(29 "B.CrtYd" user "B.Courtyard")
\t\t(35 "F.Fab" user)
\t\t(33 "B.Fab" user)
\t)
\t(setup
\t\t(pad_to_mask_clearance 0.05)
\t\t(allow_soldermask_bridges_in_footprints no)
\t\t(pcbplotparams
\t\t\t(layerselection 0x00010fc_ffffffff)
\t\t\t(plot_on_all_layers_selection 0x0000000_00000000)
\t\t\t(tent_vias yes)
\t\t)
\t)
\t(net 0 "")
)
"""
    with tempfile.NamedTemporaryFile("w", suffix=".kicad_pcb", delete=False) as tf:
        tf.write(minimal_pcb)
        tmp_path = tf.name
    try:
        board = pcbnew.LoadBoard(tmp_path)
    finally:
        pathlib.Path(tmp_path).unlink(missing_ok=True)

    board.SetFileName(str(out_path))
    tb = board.GetTitleBlock()
    tb.SetTitle(title)
    tb.SetRevision(revision)
    tb.SetDate(date)
    if company:
        tb.SetCompany(company)

    ds = board.GetDesignSettings()
    origin = (
        pcbnew.VECTOR2I(pcbnew.FromMM(x0), pcbnew.FromMM(y0))
        if set_board_origin
        else pcbnew.VECTOR2I(0, 0)
    )
    ds.SetGridOrigin(origin)
    ds.SetAuxOrigin(origin)
    ds.SetTrackWidthIndex(0)
    ds.m_TrackMinWidth = pcbnew.FromMM(0.127)
    ds.m_ViasMinSize = pcbnew.FromMM(0.45)
    ds.m_ViasMinDrill = pcbnew.FromMM(0.20)
    ds.m_CopperEdgeClearance = pcbnew.FromMM(edge_clearance)
    ds.m_SilkClearance = pcbnew.FromMM(0.15)
    ds.m_TentViasFront = True
    ds.m_TentViasBack = True

    netclass = ds.m_NetSettings.GetDefaultNetclass()
    netclass.SetClearance(pcbnew.FromMM(clearance))
    netclass.SetTrackWidth(pcbnew.FromMM(track_width))
    netclass.SetViaDiameter(pcbnew.FromMM(via_diam))
    netclass.SetViaDrill(pcbnew.FromMM(via_drill))

    edge_rect = pcbnew.PCB_SHAPE(board)
    edge_rect.SetShape(pcbnew.SHAPE_T_RECT)
    edge_rect.SetLayer(pcbnew.Edge_Cuts)
    edge_rect.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(x0), pcbnew.FromMM(y0)))
    edge_rect.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(x1), pcbnew.FromMM(y1)))
    edge_rect.SetWidth(pcbnew.FromMM(0.10))
    edge_rect.SetFilled(False)
    board.Add(edge_rect)

    return board


def get_footprint_field(fp: pcbnew.FOOTPRINT, field_name: str) -> str:
    """Return trimmed text of custom footprint field `field_name`, or empty string."""
    for fld in fp.GetFields():
        if fld.GetName() == field_name:
            return fld.GetText().strip()
    return ""


def populate_footprints(
    board: pcbnew.BOARD,
    components: dict[str, dict],
    placements: dict[str, tuple[float, float, float, bool]],
    fp_dir: pathlib.Path = FP_DIR,
    *,
    custom_fp_dirs: Sequence[pathlib.Path] = (),
    sch_uuids: dict[str, str] | None = None,
    show_ref: bool = True,
) -> dict[str, pcbnew.FOOTPRINT]:
    """Load, add, position, flip (for B.Cu), orient, and configure fields on all footprints."""
    if set(placements) != set(components):
        raise ValueError(
            f"Placement mismatch: extra={set(placements) - set(components)}, "
            f"missing={set(components) - set(placements)}"
        )

    footprints: dict[str, pcbnew.FOOTPRINT] = {}
    for ref, (x, y, rot, is_back) in placements.items():
        comp = components[ref]
        lib, fp_name = comp["footprint"].split(":", 1)
        fp = load_footprint(lib, fp_name, custom_fp_dirs=custom_fp_dirs, fp_dir=fp_dir)
        board.Add(fp)

        fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
        if is_back:
            fp.Flip(fp.GetPosition(), False)
        fp.SetOrientationDegrees(rot)
        fp.SetReference(ref)
        fp.SetValue(comp["value"])
        inst_uuid = sch_uuids.get(ref, comp["tstamp"]) if sch_uuids else comp["tstamp"]
        fp.SetPath(pcbnew.KIID_PATH(f"/{inst_uuid}"))

        for k, v in comp["fields"].items():
            if k.lower() not in ("dnp", "exclude_from_bom", "exclude_from_pos_files"):
                fp.SetField(k, v)
        for fld in fp.GetFields():
            fld.SetVisible(False)
        fp.Value().SetVisible(False)
        fab_layer = pcbnew.B_Fab if is_back else pcbnew.F_Fab
        if not show_ref:
            fp.Reference().SetLayer(fab_layer)
        fp.Reference().SetVisible(show_ref)

        is_fid = ref.strip().upper().startswith("FID")
        if comp["dnp"] or is_fid:
            fp.SetDNP(True)
            fp.SetExcludedFromBOM(True)
            fp.SetExcludedFromPosFiles(True)
        else:
            if comp.get("exclude_from_bom"):
                fp.SetExcludedFromBOM(True)
            if comp.get("exclude_from_pos_files"):
                fp.SetExcludedFromPosFiles(True)

        if is_fid:
            fab_layer = pcbnew.B_Fab if is_back else pcbnew.F_Fab
            fp.Reference().SetLayer(fab_layer)
            fp.Reference().SetVisible(False)
            fp.Value().SetLayer(fab_layer)
            fp.Value().SetVisible(False)

        footprints[ref] = fp

    return footprints


def add_fiducials(
    board: pcbnew.BOARD,
    fiducials: dict[str, tuple[float, float]],
    *,
    is_back: bool = True,
    fp_name: str = "Fiducial_1mm_Mask2mm",
    fp_dir: pathlib.Path = FP_DIR,
) -> dict[str, pcbnew.FOOTPRINT]:
    """Load and place optical fiducials (not in netlist) with DNP/BOM/Pos exclusions."""
    fids: dict[str, pcbnew.FOOTPRINT] = {}
    lib_path = str(fp_dir / "Fiducial.pretty")
    fab_layer = pcbnew.B_Fab if is_back else pcbnew.F_Fab
    for ref, (fx, fy) in fiducials.items():
        fp = pcbnew.FootprintLoad(lib_path, fp_name)
        if fp is None:
            raise RuntimeError(f"Failed to load Fiducial:{fp_name} from {lib_path}")
        board.Add(fp)
        fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(fx), pcbnew.FromMM(fy)))
        if is_back:
            fp.Flip(fp.GetPosition(), False)
        fp.SetOrientationDegrees(0.0)
        fp.SetReference(ref)
        fp.SetValue("Fiducial")
        if hasattr(fp, "SetBoardOnly"):
            fp.SetBoardOnly(True)
        fp.SetDNP(True)
        fp.SetExcludedFromBOM(True)
        fp.SetExcludedFromPosFiles(True)
        for fld in fp.GetFields():
            fld.SetVisible(False)
        fp.Reference().SetLayer(fab_layer)
        fp.Reference().SetVisible(False)
        fp.Value().SetLayer(fab_layer)
        fp.Value().SetVisible(False)
        for pad in fp.Pads():
            pad.SetNetCode(0)
        fids[ref] = fp
    return fids


def assign_nets(
    board: pcbnew.BOARD,
    footprints: dict[str, pcbnew.FOOTPRINT],
    nets: list[dict],
) -> tuple[dict[str, pcbnew.NETINFO_ITEM], dict[tuple[str, str], str]]:
    """Register board nets and assign every pad to its matching net."""
    net_items: dict[str, pcbnew.NETINFO_ITEM] = {}
    pad_to_net: dict[tuple[str, str], str] = {}

    for net_def in nets:
        name = net_def["name"]
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        net_items[name] = ni
        for ref, pin in net_def["nodes"]:
            pad_to_net[(ref, pin)] = name

    for ref, fp in footprints.items():
        for pad in fp.Pads():
            net_name = pad_to_net.get((ref, pad.GetNumber()))
            if net_name is not None:
                pad.SetNet(net_items[net_name])
            else:
                pad.SetNetCode(0)

    for ref, pin in pad_to_net:
        fp = footprints[ref]
        if not any(p.GetNumber() == pin for p in fp.Pads()):
            raise RuntimeError(
                f"Pad ({ref}, {pin}) missing from {fp.GetFPIDAsString()}"
            )

    return net_items, pad_to_net


def _rect_bbox(
    cx: float, cy: float, w: float, h: float, deg: float
) -> tuple[float, float, float, float]:
    rad = math.radians(deg)
    c = abs(math.cos(rad))
    s = abs(math.sin(rad))
    bw = w * c + h * s
    bh = w * s + h * c
    return (cx - bw * 0.5, cy - bh * 0.5, cx + bw * 0.5, cy + bh * 0.5)


def extract_pad_geometry(
    pad: pcbnew.PAD,
) -> tuple[float, float, float, float, float, float, set[int]]:
    """Return (cx, cy, x0, y0, x1, y1, copper_layers) in mm for a pad."""
    pos = pad.GetPosition()
    cx = pcbnew.ToMM(pos.x)
    cy = pcbnew.ToMM(pos.y)
    sz = pad.GetSize()
    x0, y0, x1, y1 = _rect_bbox(
        cx, cy, pcbnew.ToMM(sz.x), pcbnew.ToMM(sz.y), pad.GetOrientation().AsDegrees()
    )
    layers: set[int] = set()
    lset = pad.GetLayerSet()
    if lset.Contains(pcbnew.F_Cu):
        layers.add(0)
    if lset.Contains(pcbnew.B_Cu):
        layers.add(1)
    return cx, cy, x0, y0, x1, y1, layers


def extract_keepout_circles(
    footprints: dict[str, pcbnew.FOOTPRINT],
) -> list[tuple[int, float, float, float]]:
    """Extract F.Cu/B.Cu internal footprint keepout circles (e.g. WQP-PJ398SM jack)."""
    keepouts: list[tuple[int, float, float, float]] = []
    for fp in footprints.values():
        for zone in fp.Zones():
            lset = zone.GetLayerSet()
            lids: list[int] = []
            if lset.Contains(pcbnew.F_Cu):
                lids.append(0)
            if lset.Contains(pcbnew.B_Cu):
                lids.append(1)
            if not lids:
                continue
            bbox = zone.GetBoundingBox()
            x0, y0 = pcbnew.ToMM(bbox.GetLeft()), pcbnew.ToMM(bbox.GetTop())
            x1, y1 = pcbnew.ToMM(bbox.GetRight()), pcbnew.ToMM(bbox.GetBottom())
            cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
            r = max(x1 - x0, y1 - y0) * 0.5
            for lid in lids:
                keepouts.append((lid, cx, cy, r))
    return keepouts


class GridRouter:
    """2-layer A* router with exact SMD via keepouts and free THT layer transitions."""

    def __init__(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        step: float = 0.25,
        edge_clearance: float = 0.40,
        track_width: float = 0.25,
        clearance: float = 0.20,
        via_diam: float = 0.60,
    ) -> None:
        self.x0 = x0
        self.y0 = y0
        self.step = step
        self.track_width = track_width
        self.clearance = clearance
        self.via_diam = via_diam
        self.nx = round((x1 - x0) / step) + 1
        self.ny = round((y1 - y0) / step) + 1
        self.static_block = [bytearray(self.nx * self.ny), bytearray(self.nx * self.ny)]
        self.owner = [[-1] * (self.nx * self.ny), [-1] * (self.nx * self.ny)]
        self.pad_net = [[-1] * (self.nx * self.ny), [-1] * (self.nx * self.ny)]
        self.via_block = bytearray(self.nx * self.ny)
        self.smd_via_block = bytearray(self.nx * self.ny)
        self.tht_pad_grid: dict[tuple[int, int], int] = {}
        self._disk_cache: dict[float, tuple[tuple[int, int], ...]] = {}

        edge_cells = math.ceil((edge_clearance + track_width * 0.5) / step)
        for layer in (0, 1):
            for gy in range(self.ny):
                for gx in range(self.nx):
                    if (
                        gx < edge_cells
                        or gx >= self.nx - edge_cells
                        or gy < edge_cells
                        or gy >= self.ny - edge_cells
                    ):
                        self.static_block[layer][gy * self.nx + gx] = 1

    def to_grid(self, x: float, y: float) -> tuple[int, int]:
        return (
            max(0, min(self.nx - 1, round((x - self.x0) / self.step))),
            max(0, min(self.ny - 1, round((y - self.y0) / self.step))),
        )

    def to_mm(self, gx: int, gy: int) -> tuple[float, float]:
        return (self.x0 + gx * self.step, self.y0 + gy * self.step)

    def mark_static_circle(
        self, layer: int, cx: float, cy: float, radius: float, block_via: bool = False
    ) -> None:
        gx0 = max(0, math.floor((cx - radius - self.x0) / self.step))
        gx1 = min(self.nx - 1, math.ceil((cx + radius - self.x0) / self.step))
        gy0 = max(0, math.floor((cy - radius - self.y0) / self.step))
        gy1 = min(self.ny - 1, math.ceil((cy + radius - self.y0) / self.step))
        r2 = radius * radius
        for gy in range(gy0, gy1 + 1):
            dy2 = (self.y0 + gy * self.step - cy) ** 2
            for gx in range(gx0, gx1 + 1):
                if (self.x0 + gx * self.step - cx) ** 2 + dy2 <= r2:
                    idx = gy * self.nx + gx
                    self.static_block[layer][idx] = 1
                    if block_via:
                        self.via_block[idx] = 1

    def mark_static_rect(
        self,
        layer: int,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        margin: float = 0.0,
        block_via: bool = False,
    ) -> None:
        rx0, rx1 = min(x0, x1) - margin, max(x0, x1) + margin
        ry0, ry1 = min(y0, y1) - margin, max(y0, y1) + margin
        gx0 = max(0, math.floor((rx0 - self.x0) / self.step))
        gx1 = min(self.nx - 1, math.ceil((rx1 - self.x0) / self.step))
        gy0 = max(0, math.floor((ry0 - self.y0) / self.step))
        gy1 = min(self.ny - 1, math.ceil((ry1 - self.y0) / self.step))
        for gy in range(gy0, gy1 + 1):
            row = gy * self.nx
            for gx in range(gx0, gx1 + 1):
                idx = row + gx
                self.static_block[layer][idx] = 1
                if block_via:
                    self.via_block[idx] = 1

    def mark_pad_box(
        self,
        layer: int,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        margin: float,
        net_code: int,
    ) -> None:
        gx0 = max(0, math.floor((x0 - margin - self.x0) / self.step))
        gx1 = min(self.nx - 1, math.ceil((x1 + margin - self.x0) / self.step))
        gy0 = max(0, math.floor((y0 - margin - self.y0) / self.step))
        gy1 = min(self.ny - 1, math.ceil((y1 + margin - self.y0) / self.step))
        arr = self.pad_net[layer]
        r2 = margin * margin
        for gy in range(gy0, gy1 + 1):
            py = self.y0 + gy * self.step
            dy = max(0.0, y0 - py, py - y1)
            dy2 = dy * dy
            row = gy * self.nx
            for gx in range(gx0, gx1 + 1):
                px = self.x0 + gx * self.step
                dx = max(0.0, x0 - px, px - x1)
                if dx * dx + dy2 <= r2:
                    cur = arr[row + gx]
                    if cur == -1:
                        arr[row + gx] = net_code
                    elif cur != net_code:
                        arr[row + gx] = -2

    def mark_smd_via_block(
        self, x0: float, y0: float, x1: float, y1: float, margin: float = 0.32
    ) -> None:
        """Block exact grid coordinates inside an SMD pad from receiving vias (prevents VP-001)."""
        gx0 = max(0, math.floor((x0 - margin - self.x0) / self.step))
        gx1 = min(self.nx - 1, math.ceil((x1 + margin - self.x0) / self.step))
        gy0 = max(0, math.floor((y0 - margin - self.y0) / self.step))
        gy1 = min(self.ny - 1, math.ceil((y1 + margin - self.y0) / self.step))
        for gy in range(gy0, gy1 + 1):
            py = self.y0 + gy * self.step
            if py < y0 - margin or py > y1 + margin:
                continue
            row = gy * self.nx
            for gx in range(gx0, gx1 + 1):
                px = self.x0 + gx * self.step
                if x0 - margin <= px <= x1 + margin:
                    self.smd_via_block[row + gx] = 1

    def _resolve_via_radius(
        self,
        radius: float | None,
        via_diam: float | None,
        clearance_ref: float,
    ) -> float:
        """Compute effective via radius from an explicit radius or optional `via_diam`."""
        if radius is None:
            eff_diam = self.via_diam if via_diam is None else via_diam
            return eff_diam * 0.5 + self.clearance + clearance_ref
        if via_diam is not None:
            return radius + max(0.0, (via_diam - self.via_diam) * 0.5)
        return radius

    def _circle_indices(self, cx: float, cy: float, radius: float) -> list[int]:
        """Return flat grid indices whose centers lie within `radius` mm of `(cx, cy)`."""
        gx0 = max(0, math.floor((cx - radius - self.x0) / self.step))
        gx1 = min(self.nx - 1, math.ceil((cx + radius - self.x0) / self.step))
        gy0 = max(0, math.floor((cy - radius - self.y0) / self.step))
        gy1 = min(self.ny - 1, math.ceil((cy + radius - self.y0) / self.step))
        r2 = radius * radius
        indices: list[int] = []
        for gy in range(gy0, gy1 + 1):
            dy2 = (self.y0 + gy * self.step - cy) ** 2
            row = gy * self.nx
            for gx in range(gx0, gx1 + 1):
                if (self.x0 + gx * self.step - cx) ** 2 + dy2 <= r2:
                    indices.append(row + gx)
        return indices

    def mark_via_block_circle(
        self,
        cx: float,
        cy: float,
        radius: float | None = None,
        via_diam: float | None = None,
    ) -> None:
        """Block vias inside a circular region around (cx, cy) without blocking traces."""
        eff_r = self._resolve_via_radius(radius, via_diam, self.via_diam * 0.5)
        for idx in self._circle_indices(cx, cy, eff_r):
            self.via_block[idx] = 1

    def mark_via_obstacle(
        self,
        cx: float,
        cy: float,
        radius: float | None,
        net_code: int,
        via_diam: float | None = None,
    ) -> None:
        """Mark via copper clearance and via-block keepout around `(cx, cy)`."""
        eff_r = self._resolve_via_radius(radius, via_diam, self.track_width * 0.5)
        gx, gy = self.to_grid(cx, cy)
        idx = gy * self.nx + gx
        self.owner[0][idx] = net_code
        self.owner[1][idx] = net_code
        for nidx in self._circle_indices(cx, cy, eff_r):
            for layer in (0, 1):
                if self.owner[layer][nidx] == -1:
                    self.owner[layer][nidx] = net_code
                elif self.owner[layer][nidx] != net_code:
                    self.owner[layer][nidx] = -2
            self.via_block[nidx] = 1

    def mark_segment(
        self,
        layer: int,
        ax: float,
        ay: float,
        bx: float,
        by: float,
        width: float,
        net_code: int,
    ) -> None:
        r = width * 0.5 + self.clearance + self.track_width * 0.5
        gx0 = max(0, math.floor((min(ax, bx) - r - self.x0) / self.step))
        gx1 = min(self.nx - 1, math.ceil((max(ax, bx) + r - self.x0) / self.step))
        gy0 = max(0, math.floor((min(ay, by) - r - self.y0) / self.step))
        gy1 = min(self.ny - 1, math.ceil((max(ay, by) + r - self.y0) / self.step))
        vx, vy = bx - ax, by - ay
        vlen2 = vx * vx + vy * vy
        r2 = r * r
        own = self.owner[layer]
        for gy in range(gy0, gy1 + 1):
            py = self.y0 + gy * self.step
            row = gy * self.nx
            for gx in range(gx0, gx1 + 1):
                px = self.x0 + gx * self.step
                if vlen2 == 0.0:
                    d2 = (px - ax) ** 2 + (py - ay) ** 2
                else:
                    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / vlen2))
                    d2 = (px - (ax + t * vx)) ** 2 + (py - (ay + t * vy)) ** 2
                if d2 <= r2:
                    idx = row + gx
                    if own[idx] == -1:
                        own[idx] = net_code
                    elif own[idx] != net_code:
                        own[idx] = -2

    def _disk_offsets(self, radius: float) -> tuple[tuple[int, int], ...]:
        """Return cached integer grid offsets within `radius` mm."""
        if radius <= 0.0:
            return ((0, 0),)
        key = round(radius, 6)
        cached = self._disk_cache.get(key)
        if cached is not None:
            return cached
        r_cells = max(1, math.ceil(radius / self.step))
        r2 = radius * radius + 1e-9
        offsets: list[tuple[int, int]] = []
        for dy in range(-r_cells, r_cells + 1):
            dy_mm = dy * self.step
            for dx in range(-r_cells, r_cells + 1):
                dx_mm = dx * self.step
                if dx_mm * dx_mm + dy_mm * dy_mm <= r2:
                    offsets.append((dx, dy))
        result = tuple(offsets)
        self._disk_cache[key] = result
        return result

    def _cell_passable(self, layer: int, gx: int, gy: int, net_code: int) -> bool:
        if gx < 0 or gx >= self.nx or gy < 0 or gy >= self.ny:
            return False
        idx = gy * self.nx + gx
        if self.static_block[layer][idx]:
            return False
        own = self.owner[layer][idx]
        if own != -1 and own != net_code:
            return False
        pnet = self.pad_net[layer][idx]
        return not (pnet != -1 and pnet != net_code)

    def is_passable(
        self,
        layer: int,
        gx: int,
        gy: int,
        net_code: int,
        track_width: float | None = None,
    ) -> bool:
        """Check whether `(layer, gx, gy)` is clear for `net_code` at `track_width`."""
        if not self._cell_passable(layer, gx, gy, net_code):
            return False
        if track_width is None or track_width <= self.track_width:
            return True
        extra_r = (track_width - self.track_width) * 0.5
        for dx, dy in self._disk_offsets(max(extra_r + self.step * 0.5, self.step)):
            if not self._cell_passable(layer, gx + dx, gy + dy, net_code):
                return False
        return True

    def can_place_via(
        self,
        gx: int,
        gy: int,
        net_code: int,
        via_diam: float | None = None,
    ) -> bool:
        """Check whether a via of diameter `via_diam` fits cleanly at `(gx, gy)`."""
        if gx < 0 or gx >= self.nx or gy < 0 or gy >= self.ny:
            return False
        idx = gy * self.nx + gx
        if self.via_block[idx] or self.smd_via_block[idx]:
            return False
        extra_r = (
            max(0.0, (via_diam - self.via_diam) * 0.5) if via_diam is not None else 0.0
        )
        if extra_r > 0.0:
            block_r = max(
                extra_r + self.step * 0.5,
                math.ceil(extra_r / self.step) * self.step,
            )
            for dx, dy in self._disk_offsets(block_r):
                nx_i, ny_i = gx + dx, gy + dy
                if nx_i < 0 or nx_i >= self.nx or ny_i < 0 or ny_i >= self.ny:
                    return False
                nidx = ny_i * self.nx + nx_i
                if self.via_block[nidx] or self.smd_via_block[nidx]:
                    return False
        base_via_r = max(0.50, self.via_diam * 0.5 + self.clearance)
        for dx, dy in self._disk_offsets(base_via_r + extra_r):
            nx_i, ny_i = gx + dx, gy + dy
            if not (
                self._cell_passable(0, nx_i, ny_i, net_code)
                and self._cell_passable(1, nx_i, ny_i, net_code)
            ):
                return False
        return True

    def line_passable(
        self,
        layer: int,
        gx0: int,
        gy0: int,
        gx1: int,
        gy1: int,
        net_code: int,
        track_width: float | None = None,
    ) -> bool:
        """Check whether every grid cell along a straight line is passable."""
        steps = max(abs(gx1 - gx0), abs(gy1 - gy0))
        if steps == 0:
            return self.is_passable(layer, gx0, gy0, net_code, track_width=track_width)
        for step_i in range(1, steps + 1):
            t = step_i / steps
            ix = round(gx0 + (gx1 - gx0) * t)
            iy = round(gy0 + (gy1 - gy0) * t)
            if not self.is_passable(layer, ix, iy, net_code, track_width=track_width):
                return False
        return True

    def route(
        self,
        starts: list[tuple[int, int, int]],
        targets: set[tuple[int, int, int]],
        net_code: int,
        preferred_layer: int | None = None,
        track_width: float | None = None,
        via_diam: float | None = None,
    ) -> list[tuple[int, int, int]] | None:
        """Find a 2-layer A* path honoring `track_width` and `via_diam` clearances."""
        target_coords = list(targets)

        def heuristic(gx: int, gy: int) -> float:
            best = 1e9
            for _, tx, ty in target_coords:
                dx, dy = abs(gx - tx), abs(gy - ty)
                d = max(dx, dy) + 0.414 * min(dx, dy)
                best = min(best, d)
            return best

        pq: list[tuple[float, float, int, int, int, int]] = []
        best_g: dict[tuple[int, int, int], float] = {}
        parent: dict[tuple[int, int, int], tuple[int, int, int] | None] = {}
        for s in starts:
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
        while pq:
            _, cg, cl, cx, cy, cdir = heapq.heappop(pq)
            state = (cl, cx, cy)
            if cg > best_g.get(state, 1e18):
                continue
            if state in targets:
                path: list[tuple[int, int, int]] = []
                cur: tuple[int, int, int] | None = state
                while cur is not None:
                    path.append(cur)
                    cur = parent[cur]
                path.reverse()
                return path

            for d_i, (dx, dy, step_cost) in enumerate(dirs):
                nx_i, ny_i = cx + dx, cy + dy
                nstate = (cl, nx_i, ny_i)
                if nstate not in targets and not self.is_passable(
                    cl, nx_i, ny_i, net_code, track_width=track_width
                ):
                    continue
                if (
                    dx != 0
                    and dy != 0
                    and (
                        (
                            (cl, cx + dx, cy) not in targets
                            and not self.is_passable(
                                cl, cx + dx, cy, net_code, track_width=track_width
                            )
                        )
                        or (
                            (cl, cx, cy + dy) not in targets
                            and not self.is_passable(
                                cl, cx, cy + dy, net_code, track_width=track_width
                            )
                        )
                    )
                ):
                    continue
                bend = 0.25 if (cdir != -1 and cdir != d_i) else 0.0
                layer_pen = (
                    0.12
                    if (preferred_layer is not None and cl != preferred_layer)
                    else 0.0
                )
                ng = cg + step_cost + bend + layer_pen
                if ng < best_g.get(nstate, 1e18):
                    best_g[nstate] = ng
                    parent[nstate] = state
                    heapq.heappush(
                        pq, (ng + heuristic(nx_i, ny_i), ng, cl, nx_i, ny_i, d_i)
                    )

            nl = 1 - cl
            vstate = (nl, cx, cy)
            is_tht_pad = self.tht_pad_grid.get((cx, cy)) == net_code
            if is_tht_pad and (
                vstate in targets
                or self.is_passable(nl, cx, cy, net_code, track_width=track_width)
            ):
                if cg < best_g.get(vstate, 1e18):
                    best_g[vstate] = cg
                    parent[vstate] = state
                    heapq.heappush(pq, (cg + heuristic(cx, cy), cg, nl, cx, cy, -1))
            elif self.can_place_via(cx, cy, net_code, via_diam=via_diam) and (
                vstate in targets
                or self.is_passable(nl, cx, cy, net_code, track_width=track_width)
            ):
                ng = cg + 10.0
                if ng < best_g.get(vstate, 1e18):
                    best_g[vstate] = ng
                    parent[vstate] = state
                    heapq.heappush(pq, (ng + heuristic(cx, cy), ng, nl, cx, cy, -1))

        return None


def path_score(
    paths: Sequence[Sequence[tuple[int, int, int]]],
) -> tuple[int, int, int]:
    """Return `(vias, bends, steps)` lexicographic score for PathFinder polish (Pass A)."""
    vias_n = 0
    bends_n = 0
    steps_n = 0
    for path in paths:
        steps_n += max(0, len(path) - 1)
        prev_d: tuple[int, int] | None = None
        for idx_p in range(len(path) - 1):
            l_a, xa, ya = path[idx_p]
            l_b, xb, yb = path[idx_p + 1]
            if l_a != l_b:
                vias_n += 1
                prev_d = None
            else:
                cur_d = (xb - xa, yb - ya)
                if prev_d is not None and cur_d != prev_d:
                    bends_n += 1
                prev_d = cur_d
    return (vias_n, bends_n, steps_n)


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
    def _ccw(px: float, py: float, qx: float, qy: float, rx: float, ry: float) -> float:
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


def smooth_polylines_45(
    chains: list[tuple[int, int, float, list[tuple[float, float]]]],
    *,
    fixed_segs_by_lyr: Sequence[
        Sequence[tuple[float, float, float, float, float, int]]
    ] = ((), ()),
    vias_geom: Sequence[tuple[float, float, float, int]] = (),
    pads_by_lyr: Sequence[Sequence[tuple[float, float, float, float, int, bool]]] = (
        (),
        (),
    ),
    clearance: float = 0.20,
    clearance_margin: float = 0.03,
    keepout_rects_by_lyr: Sequence[
        Sequence[tuple[float, float, float, float, float]]
    ] = ((), ()),
    board_contains: Callable[[float, float, float], bool] | None = None,
    edge_margin: float = 0.50,
    max_chamfer_mm: float = 8.0,
    step_mm: float = 0.25,
    max_passes: int = 3,
) -> int:
    """Cascading exact-geometry 45-degree staircase collapse & corner diagonalizer (Pass B).

    Mutates each chain's `pts` list in `chains` (`(layer, net_code, width_mm, pts)`)
    in place across up to `max_passes` passes while checking exact Euclidean clearances
    against other chains, `fixed_segs_by_lyr`, `vias_geom`, `pads_by_lyr`,
    `keepout_rects_by_lyr` (`(x0, y0, x1, y1, extra_margin_mm)`), and `board_contains`.
    Returns the total number of shortcuts and 90-degree bends smoothed.
    """
    chain_segs: list[list[tuple[float, float, float, float, float, int]]] = []
    for _, ncode, width, pts_c in chains:
        hw = width * 0.5
        chain_segs.append(
            [
                (pts_c[i][0], pts_c[i][1], pts_c[i + 1][0], pts_c[i + 1][1], hw, ncode)
                for i in range(len(pts_c) - 1)
            ]
        )

    eff_clear = clearance + clearance_margin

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
        if board_contains is not None and not (
            board_contains(ax, ay, edge_margin)
            and board_contains(bx, by, edge_margin)
            and board_contains((ax + bx) * 0.5, (ay + by) * 0.5, edge_margin)
        ):
            return False
        if lyr < len(keepout_rects_by_lyr):
            for kx0, ky0, kx1, ky1, km in keepout_rects_by_lyr[lyr]:
                if _seg_aabb_dist(ax, ay, bx, by, kx0, ky0, kx1, ky1) < hw + km:
                    return False
        min_x, max_x = (ax, bx) if ax <= bx else (bx, ax)
        min_y, max_y = (ay, by) if ay <= by else (by, ay)
        pad_m = hw + eff_clear
        if lyr < len(pads_by_lyr):
            for px0, py0, px1, py1, pnc, is_npth in pads_by_lyr[lyr]:
                if not is_npth and pnc == ncode:
                    continue
                req = max(hw + 0.22, pad_m) if is_npth else pad_m
                if (
                    max_x + req < px0
                    or min_x - req > px1
                    or max_y + req < py0
                    or min_y - req > py1
                ):
                    continue
                if _seg_aabb_dist(ax, ay, bx, by, px0, py0, px1, py1) < req:
                    return False
        for vx, vy, vr, vnc in vias_geom:
            if vnc == ncode:
                continue
            req = hw + vr + eff_clear
            if (
                max_x + req < vx
                or min_x - req > vx
                or max_y + req < vy
                or min_y - req > vy
            ):
                continue
            if _pt_seg_dist2(vx, vy, ax, ay, bx, by) < req * req:
                return False
        if lyr < len(fixed_segs_by_lyr):
            for tx0, ty0, tx1, ty1, thw, tnc in fixed_segs_by_lyr[lyr]:
                if tnc == ncode:
                    continue
                req = hw + thw + eff_clear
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
                or chains[c_idx][0] != lyr
                or chains[c_idx][1] == ncode
            ):
                continue
            for tx0, ty0, tx1, ty1, thw, _ in segs_c:
                req = hw + thw + eff_clear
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

    max_k_cap = max(1, round(max_chamfer_mm / step_mm))
    total_smoothed = 0
    for _ in range(max_passes):
        pass_changes = 0
        for c_idx, (lyr, ncode, width, pts_c) in enumerate(chains):
            if len(pts_c) < 3:
                continue
            hw = width * 0.5
            cur_pts = list(pts_c)

            c_hits = _collapse_shortcuts(cur_pts, lyr, ncode, hw, c_idx)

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
                if is_ortho and l1 >= step_mm - 0.01 and l2 >= step_mm - 0.01:
                    max_k = min(max_k_cap, int(min(l1, l2) / step_mm + 1e-6))
                    for k_step in range(max_k, 0, -1):
                        ch = k_step * step_mm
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

            if c_hits:
                c_hits += _collapse_shortcuts(cur_pts, lyr, ncode, hw, c_idx)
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
                total_smoothed += c_hits
                pass_changes += c_hits
        if pass_changes == 0:
            break
    return total_smoothed


def _merge_collinear_path(
    path: list[tuple[int, int, int]],
    junctions: set[tuple[int, int, int]] | None = None,
) -> list[tuple[int, int, int]]:
    """Collapse collinear grid steps on the same layer while preserving T-junction vertices."""
    if len(path) <= 2:
        return path
    out = [path[0]]
    for idx in range(1, len(path) - 1):
        p_prev = out[-1]
        p_cur = path[idx]
        p_next = path[idx + 1]
        if junctions and p_cur in junctions:
            out.append(p_cur)
            continue
        if p_prev[0] == p_cur[0] == p_next[0]:
            dx1, dy1 = p_cur[1] - p_prev[1], p_cur[2] - p_prev[2]
            dx2, dy2 = p_next[1] - p_cur[1], p_next[2] - p_cur[2]
            if dx1 * dy2 == dy1 * dx2 and (dx1 * dx2 + dy1 * dy2) > 0:
                continue
        out.append(p_cur)
    out.append(path[-1])
    return out


def add_track(
    board: pcbnew.BOARD,
    layer_id: int,
    ax: float,
    ay: float,
    bx: float,
    by: float,
    width: float,
    net_item: pcbnew.NETINFO_ITEM,
) -> pcbnew.PCB_TRACK:
    trk = pcbnew.PCB_TRACK(board)
    trk.SetLayer(layer_id)
    trk.SetWidth(pcbnew.FromMM(width))
    trk.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(ax), pcbnew.FromMM(ay)))
    trk.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(bx), pcbnew.FromMM(by)))
    trk.SetNet(net_item)
    board.Add(trk)
    return trk


def add_via(
    board: pcbnew.BOARD,
    cx: float,
    cy: float,
    net_item: pcbnew.NETINFO_ITEM,
    diam: float = 0.60,
    drill: float = 0.30,
) -> pcbnew.PCB_VIA:
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(cx), pcbnew.FromMM(cy)))
    via.SetWidth(pcbnew.FromMM(diam))
    via.SetDrill(pcbnew.FromMM(drill))
    via.SetViaType(pcbnew.VIATYPE_THROUGH)
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNet(net_item)
    board.Add(via)
    return via


def verify_thermal_pour(
    zone: pcbnew.ZONE,
    rect: tuple[float, float, float, float],
    *,
    min_fill_ratio: float = 0.95,
) -> tuple[bool, int, float]:
    """Verify a thermal heatsink zone filled as a single unbroken polygon (>= `min_fill_ratio`)."""
    rx0, ry0, rx1, ry1 = rect
    target_area = abs(rx1 - rx0) * abs(ry1 - ry0)
    if target_area <= 0.0:
        return (False, 0, 0.0)
    ps = zone.GetFilledPolysList(zone.GetLayer())
    poly_count = ps.OutlineCount()
    filled_area = sum(ps.Outline(i).Area() / 1e12 for i in range(poly_count))
    ratio = filled_area / target_area
    return (poly_count == 1 and ratio >= min_fill_ratio, poly_count, ratio)


def stitch_gnd_voids(
    board: pcbnew.BOARD,
    gnd_net: pcbnew.NETINFO_ITEM,
    gnd_zones: Sequence[pcbnew.ZONE] | None = None,
    *,
    via_diam: float = 0.60,
    via_drill: float = 0.30,
    clearance: float = 0.20,
    edge_margin: float = 0.80,
    min_area_mm2: float = 2.0,
    max_area_mm2: float | None = None,
    max_passes: int = 3,
    exclude_rects: Sequence[tuple[float, float, float, float]] = (),
    board_contains: Callable[[float, float, float], bool] | None = None,
) -> int:
    """Iteratively stitch fillable GND voids against BFS-verified live opposite-layer GND polygons.

    Rebuilds connectivity (`board.BuildConnectivity()`) before every `filler.Fill()` pass
    after switching back to `ISLAND_REMOVAL_MODE_ALWAYS` so newly stitched islands can
    anchor opposite-layer voids without creating disconnected island pairs.
    """
    gnd_code = gnd_net.GetNetCode()
    zones = (
        list(gnd_zones)
        if gnd_zones is not None
        else [
            z
            for z in board.Zones()
            if z.GetNetCode() == gnd_code and z.GetLayer() in (pcbnew.F_Cu, pcbnew.B_Cu)
        ]
    )
    if not zones:
        return 0

    if board_contains is None:
        ebb = board.GetBoardEdgesBoundingBox()
        bx0 = pcbnew.ToMM(ebb.GetLeft())
        by0 = pcbnew.ToMM(ebb.GetTop())
        bx1 = pcbnew.ToMM(ebb.GetRight())
        by1 = pcbnew.ToMM(ebb.GetBottom())

        def _rect_contains(px: float, py: float, m: float) -> bool:
            return (bx0 + m) <= px <= (bx1 - m) and (by0 + m) <= py <= (by1 - m)

        board_contains = _rect_contains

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
    pth_gnd_pts: list[pcbnew.VECTOR2I] = []
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            _, _, px0, py0, px1, py1, layers = extract_pad_geometry(pad)
            is_npth = pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
            is_pth = pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH
            pnc = pad.GetNetCode()
            if is_pth and pnc == gnd_code:
                pth_gnd_pts.append(pad.GetPosition())
            dr = (
                pcbnew.ToMM(max(pad.GetDrillSize().x, pad.GetDrillSize().y)) * 0.5
                if (is_npth or (0 in layers and 1 in layers))
                else 0.0
            )
            pad_boxes.append((px0, py0, px1, py1, dr, pnc, is_npth or dr > 0.0))

    vr = via_diam * 0.5
    vdr = via_drill * 0.5

    def _exact_via_clear(vx: float, vy: float) -> bool:
        if not board_contains(vx, vy, edge_margin):
            return False
        for ex0, ey0, ex1, ey1 in exclude_rects:
            if (ex0 - 0.5) <= vx <= (ex1 + 0.5) and (ey0 - 0.5) <= vy <= (ey1 + 0.5):
                return False
        for ax, ay, bx, by, hw, snc in all_segs:
            if (
                snc != gnd_code
                and _pt_seg_dist2(vx, vy, ax, ay, bx, by)
                < (vr + hw + clearance + 0.03) ** 2
            ):
                return False
        for ox, oy, orad, odr, onc in all_vias:
            d = math.hypot(vx - ox, vy - oy)
            if d < vdr + odr + 0.27:
                return False
            if onc != gnd_code and d < vr + orad + clearance + 0.03:
                return False
        for px0, py0, px1, py1, dr, pnc, has_hole in pad_boxes:
            dx = max(0.0, px0 - vx, vx - px1)
            dy = max(0.0, py0 - vy, vy - py1)
            d_box = math.hypot(dx, dy)
            if not has_hole and d_box < vr + 0.16:
                return False
            if pnc != gnd_code and d_box < vr + clearance + 0.03:
                return False
            if has_hole:
                pcx, pcy = (px0 + px1) * 0.5, (py0 + py1) * 0.5
                if math.hypot(vx - pcx, vy - pcy) < vdr + dr + 0.27:
                    return False
        return True

    def _main_connected_polys() -> dict[int, pcbnew.SHAPE_POLY_SET]:
        polys_meta: list[tuple[int, float, pcbnew.SHAPE_POLY_SET]] = []
        for z in zones:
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

    def _set_island_mode(mode_attr: str) -> None:
        if hasattr(pcbnew, mode_attr):
            mode_val = getattr(pcbnew, mode_attr)
            for z in zones:
                z.SetIslandRemovalMode(mode_val)

    filler = pcbnew.ZONE_FILLER(board)
    _set_island_mode("ISLAND_REMOVAL_MODE_ALWAYS")
    board.BuildConnectivity()
    filler.Fill(board.Zones())
    live_polys = _main_connected_polys()

    void_vias = 0
    for _ in range(max_passes):
        _set_island_mode("ISLAND_REMOVAL_MODE_NEVER")
        filler.Fill(board.Zones())

        pass_vias = 0
        for z in zones:
            lyr = z.GetLayer()
            opp_lyr = pcbnew.B_Cu if lyr == pcbnew.F_Cu else pcbnew.F_Cu
            ps = z.GetFilledPolysList(lyr)
            own_live = live_polys[lyr]
            opp_live = live_polys[opp_lyr]
            for i in range(ps.OutlineCount()):
                ol = ps.Outline(i)
                area_mm2 = ol.Area() / 1e12
                if area_mm2 < min_area_mm2 or (
                    max_area_mm2 is not None and area_mm2 >= max_area_mm2
                ):
                    continue
                sub = pcbnew.SHAPE_POLY_SET()
                sub.AddOutline(ol)
                bb = ol.BBox()
                x0, y0 = pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop())
                x1, y1 = pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())
                cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5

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
                                and _exact_via_clear(rvx, rvy)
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
                        if not _exact_via_clear(rvx, rvy):
                            continue
                        add_via(
                            board, rvx, rvy, gnd_net, diam=via_diam, drill=via_drill
                        )
                        all_vias.append((rvx, rvy, vr, vdr, gnd_code))
                        placed_pts.append((rvx, rvy))
                        void_vias += 1
                        pass_vias += 1

        _set_island_mode("ISLAND_REMOVAL_MODE_ALWAYS")
        board.BuildConnectivity()
        filler.Fill(board.Zones())
        live_polys = _main_connected_polys()
        if pass_vias == 0:
            break

    board.BuildConnectivity()
    return void_vias


def pour_gnd_zones(
    board: pcbnew.BOARD,
    gnd_net: pcbnew.NETINFO_ITEM,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    edge_clearance: float = 0.40,
    clearance: float = 0.20,
    *,
    stitch_voids: bool = False,
    via_diam: float = 0.60,
    via_drill: float = 0.30,
    exclude_rects: Sequence[tuple[float, float, float, float]] = (),
) -> None:
    """Add F.Cu and B.Cu GND zones and rebuild connectivity before and after filling."""
    zx0, zy0 = x0 + edge_clearance, y0 + edge_clearance
    zx1, zy1 = x1 - edge_clearance, y1 - edge_clearance
    gnd_zones: list[pcbnew.ZONE] = []
    for layer_id in (pcbnew.F_Cu, pcbnew.B_Cu):
        zone = pcbnew.ZONE(board)
        zone.SetLayer(layer_id)
        zone.SetNet(gnd_net)
        zone.SetLocalClearance(pcbnew.FromMM(clearance))
        zone.SetMinThickness(pcbnew.FromMM(0.20))
        zone.SetThermalReliefGap(pcbnew.FromMM(0.25))
        zone.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.30))
        if hasattr(pcbnew, "ISLAND_REMOVAL_MODE_ALWAYS"):
            zone.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        outline = zone.Outline()
        outline.NewOutline()
        for px, py in ((zx0, zy0), (zx1, zy0), (zx1, zy1), (zx0, zy1)):
            outline.Append(pcbnew.VECTOR2I(pcbnew.FromMM(px), pcbnew.FromMM(py)))
        board.Add(zone)
        gnd_zones.append(zone)

    board.BuildConnectivity()
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.BuildConnectivity()
    if stitch_voids:
        stitch_gnd_voids(
            board,
            gnd_net,
            gnd_zones,
            via_diam=via_diam,
            via_drill=via_drill,
            clearance=clearance,
            exclude_rects=exclude_rects,
        )


def _attempt_route(
    board: pcbnew.BOARD,
    footprints: dict[str, pcbnew.FOOTPRINT],
    net_items: dict[str, pcbnew.NETINFO_ITEM],
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    *,
    qr_rects: Sequence[tuple[int, float, float, float, float]],
    power_nets: tuple[str, ...],
    power_width: float,
    signal_width: float,
    edge_clearance: float,
    clearance: float,
    promoted_nets: list[str],
) -> tuple[GridRouter, str | None, str]:
    """Run one full routing attempt; return (router, failed_net_name, error_msg)."""
    router = GridRouter(
        x0,
        y0,
        x1,
        y1,
        step=0.25,
        edge_clearance=edge_clearance,
        track_width=signal_width,
        clearance=clearance,
    )

    for layer_id, cx, cy, radius in extract_keepout_circles(footprints):
        router.mark_static_circle(layer_id, cx, cy, radius + 0.25, block_via=True)

    for layer_id, qx0, qy0, qx1, qy1 in qr_rects:
        router.mark_static_rect(
            layer_id, qx0, qy0, qx1, qy1, margin=0.50, block_via=True
        )

    net_pads: dict[str, list[tuple[str, str, float, float, set[int]]]] = {}
    gnd_smd_pads: list[tuple[int, int, float, float]] = []

    for ref, fp in footprints.items():
        for pad in fp.Pads():
            ncode = pad.GetNetCode()
            nname = pad.GetNetname()
            cx, cy, px0, py0, px1, py1, layers = extract_pad_geometry(pad)
            is_tht = (0 in layers) and (1 in layers)
            margin = (
                (0.45 if is_tht else 0.325) if nname else (0.45 if is_tht else 0.25)
            )
            for layer in layers:
                router.mark_pad_box(layer, px0, py0, px1, py1, margin, ncode)
            if is_tht:
                gx, gy = router.to_grid(cx, cy)
                router.mark_via_block_circle(
                    cx, cy, max(px1 - px0, py1 - py0) * 0.5 + 0.50
                )
                if ncode > 0:
                    router.tht_pad_grid[(gx, gy)] = ncode
                else:
                    router.mark_static_circle(
                        0, cx, cy, max(px1 - px0, py1 - py0) * 0.5 + 0.3, block_via=True
                    )
                    router.mark_static_circle(
                        1, cx, cy, max(px1 - px0, py1 - py0) * 0.5 + 0.3, block_via=True
                    )
            else:
                router.mark_smd_via_block(px0, py0, px1, py1, margin=0.32)
                if nname == "GND" and len(layers) == 1:
                    gnd_smd_pads.append((ncode, next(iter(layers)), cx, cy))

            if nname and nname != "GND":
                net_pads.setdefault(nname, []).append(
                    (ref, pad.GetNumber(), cx, cy, layers)
                )

    # Reserve outward escape stubs for dense multi-pin SMD ICs (>= 8 pads)
    # and pre-route adjacent SMD decoupling caps to matching IC power pins.
    ic_pads: list[tuple[str, pcbnew.PAD, float, float, float, float, float, float]] = []
    decoupling_caps = [
        (ref, fp)
        for ref, fp in footprints.items()
        if ref.startswith("C")
        and len(list(fp.Pads())) == 2
        and all(len(extract_pad_geometry(p)[6]) == 1 for p in fp.Pads())
    ]

    for ref, fp in footprints.items():
        pads_list = list(fp.Pads())
        if len(pads_list) < 8:
            continue
        if any(
            (0 in extract_pad_geometry(p)[6]) and (1 in extract_pad_geometry(p)[6])
            for p in pads_list
        ):
            continue
        ic_cx = sum(pcbnew.ToMM(p.GetPosition().x) for p in pads_list) / len(pads_list)
        ic_cy = sum(pcbnew.ToMM(p.GetPosition().y) for p in pads_list) / len(pads_list)
        for pad in pads_list:
            nname = pad.GetNetname()
            ncode = pad.GetNetCode()
            if not nname or nname == "GND":
                continue
            cx, cy, px0, py0, px1, py1, layers = extract_pad_geometry(pad)
            if len(layers) != 1:
                continue
            ic_layer = next(iter(layers))
            ic_cu = pcbnew.B_Cu if ic_layer == 1 else pcbnew.F_Cu
            ic_pads.append((ref, pad, cx, cy, px0, py0, px1, py1))
            gx, gy = router.to_grid(cx, cy)
            if nname in power_nets:
                best_cap_pad = None
                best_dist = 4.5
                for _, cap_fp in decoupling_caps:
                    for cpad in cap_fp.Pads():
                        if cpad.GetNetname() == nname:
                            ccx, ccy, _, _, _, _, clayers = extract_pad_geometry(cpad)
                            if ic_layer not in clayers:
                                continue
                            d = math.hypot(ccx - cx, ccy - cy)
                            if d < best_dist:
                                cgx, cgy = router.to_grid(ccx, ccy)
                                if router.line_passable(
                                    ic_layer,
                                    gx,
                                    gy,
                                    cgx,
                                    cgy,
                                    ncode,
                                    track_width=power_width,
                                ):
                                    best_dist = d
                                    best_cap_pad = (ccx, ccy)
                if best_cap_pad is not None:
                    ccx, ccy = best_cap_pad
                    add_track(
                        board,
                        ic_cu,
                        cx,
                        cy,
                        ccx,
                        ccy,
                        power_width,
                        net_items[nname],
                    )
                    router.mark_segment(ic_layer, cx, cy, ccx, ccy, power_width, ncode)
                    if nname in net_pads:
                        net_pads[nname] = [
                            item
                            for item in net_pads[nname]
                            if not (item[0] == ref and item[1] == pad.GetNumber())
                        ]
                    continue

            if len(net_pads.get(nname, [])) < 2:
                continue

            dx_c = cx - ic_cx
            dy_c = cy - ic_cy
            if abs(dy_c) >= abs(dx_c):
                ey = (py0 - 0.55) if dy_c < 0 else (py1 + 0.55)
                ex = cx
            else:
                ex = (px0 - 0.55) if dx_c < 0 else (px1 + 0.55)
                ey = cy
            egx, egy = router.to_grid(ex, ey)
            sx, sy = router.to_mm(egx, egy)
            w_stub = power_width if nname in power_nets else signal_width
            if (gx, gy) != (egx, egy) and router.line_passable(
                ic_layer, gx, gy, egx, egy, ncode, track_width=w_stub
            ):
                add_track(board, ic_cu, cx, cy, sx, sy, w_stub, net_items[nname])
                router.mark_segment(ic_layer, cx, cy, sx, sy, w_stub, ncode)
                net_pads[nname] = [
                    (ref, pad.GetNumber(), sx, sy, {ic_layer})
                    if (item[0] == ref and item[1] == pad.GetNumber())
                    else item
                    for item in net_pads[nname]
                ]

    # Immediate SMD GND stitching vias before signal tracks box them in.
    gnd_net = net_items.get("GND")
    if gnd_net is not None:
        gnd_code = gnd_net.GetNetCode()
        for _, gnd_layer, px, py in gnd_smd_pads:
            gnd_cu = pcbnew.B_Cu if gnd_layer == 1 else pcbnew.F_Cu
            pgx, pgy = router.to_grid(px, py)
            placed = False
            for r in range(3, 12):
                for dx, dy in (
                    (0, r),
                    (0, -r),
                    (r, 0),
                    (-r, 0),
                    (r, r),
                    (-r, r),
                    (r, -r),
                    (-r, -r),
                ):
                    vgx, vgy = pgx + dx, pgy + dy
                    if (
                        2 <= vgx < router.nx - 2
                        and 2 <= vgy < router.ny - 2
                        and router.can_place_via(vgx, vgy, gnd_code)
                        and router.line_passable(
                            gnd_layer, pgx, pgy, vgx, vgy, gnd_code
                        )
                    ):
                        vx, vy = router.to_mm(vgx, vgy)
                        add_via(board, vx, vy, gnd_net)
                        add_track(board, gnd_cu, px, py, vx, vy, signal_width, gnd_net)
                        router.mark_via_obstacle(vx, vy, 0.72, gnd_code)
                        router.mark_segment(
                            gnd_layer, px, py, vx, vy, signal_width, gnd_code
                        )
                        placed = True
                        break
                if placed:
                    break

    ic_nets = {
        pad.GetNetname() for _, pad, *_ in ic_pads if pad.GetNetname() not in power_nets
    }
    ic_cap_dist: dict[str, float] = {}
    for _, pad, cx, cy, *_ in ic_pads:
        nname = pad.GetNetname()
        if nname not in ic_nets:
            continue
        best_d = ic_cap_dist.get(nname, 1e9)
        for _, cap_fp in decoupling_caps:
            for cpad in cap_fp.Pads():
                d = math.hypot(
                    pcbnew.ToMM(cpad.GetPosition().x) - cx,
                    pcbnew.ToMM(cpad.GetPosition().y) - cy,
                )
                best_d = min(best_d, d)
        ic_cap_dist[nname] = best_d

    promoted_rank = {name: idx for idx, name in enumerate(promoted_nets)}

    def _net_sort_key(name: str) -> tuple[int, float, str]:
        pts = net_pads[name]
        xs = [p[2] for p in pts]
        ys = [p[3] for p in pts]
        span = (max(xs) - min(xs)) + (max(ys) - min(ys))
        if name in promoted_rank:
            return (-3, float(promoted_rank[name]), name)
        if name in ic_nets and span <= 65.0:
            cap_d = round(ic_cap_dist.get(name, 99.0), 1)
            return (-1, cap_d * 100.0 + span, name)
        if name in power_nets:
            return (0, span, name)
        return (1, span, name)

    for net_name in sorted(net_pads, key=_net_sort_key):
        pads = net_pads[net_name]
        if len(pads) < 2:
            continue
        net_item = net_items[net_name]
        ncode = net_item.GetNetCode()
        width = power_width if net_name in power_nets else signal_width

        anchors: list[tuple[float, float, set[int], tuple[int, int]]] = []
        for _, _, cx, cy, layers in pads:
            gx, gy = router.to_grid(cx, cy)
            anchors.append((cx, cy, layers, (gx, gy)))

        n_pts = len(anchors)
        parent_uf = list(range(n_pts))

        def _uf_find(idx: int, parent_uf: list[int] = parent_uf) -> int:
            while parent_uf[idx] != idx:
                parent_uf[idx] = parent_uf[parent_uf[idx]]
                idx = parent_uf[idx]
            return idx

        def _uf_union(a: int, b: int, parent_uf: list[int] = parent_uf) -> None:
            ra, rb = _uf_find(a, parent_uf), _uf_find(b, parent_uf)
            if ra != rb:
                parent_uf[rb] = ra

        grid_to_idx: dict[tuple[int, int], list[int]] = {}
        for idx_a, (_, _, _, gp) in enumerate(anchors):
            grid_to_idx.setdefault(gp, []).append(idx_a)
        for idxs in grid_to_idx.values():
            for i_pos, ia in enumerate(idxs):
                for ib in idxs[i_pos + 1 :]:
                    if anchors[ia][2] & anchors[ib][2]:
                        _uf_union(ia, ib)

        edges: list[tuple[int, int]] = []
        while len({_uf_find(i) for i in range(n_pts)}) > 1:
            best_d = 1e18
            best_pair = (0, 1)
            for u in range(n_pts):
                ru = _uf_find(u)
                for v in range(u + 1, n_pts):
                    if _uf_find(v) == ru:
                        continue
                    d = math.hypot(
                        anchors[u][0] - anchors[v][0], anchors[u][1] - anchors[v][1]
                    )
                    if d < best_d:
                        best_d = d
                        best_pair = (u, v)
            _uf_union(best_pair[0], best_pair[1])
            edges.append(best_pair)

        all_paths: list[list[tuple[int, int, int]]] = []
        junctions: set[tuple[int, int, int]] = set()
        anchor_used_layers: dict[int, set[int]] = {}

        for u, v in edges:
            _, _, ulayers, (ugx, ugy) = anchors[u]
            _, _, vlayers, (vgx, vgy) = anchors[v]
            starts = [(ly, ugx, ugy) for ly in sorted(ulayers)]
            targets = {(ly, vgx, vgy) for ly in sorted(vlayers)}
            shared_states = [s for s in starts if s in targets]
            if shared_states:
                shared_layer = shared_states[0][0]
                anchor_used_layers.setdefault(u, set()).add(shared_layer)
                anchor_used_layers.setdefault(v, set()).add(shared_layer)
                continue

            dist_uv = math.hypot(
                anchors[u][0] - anchors[v][0], anchors[u][1] - anchors[v][1]
            )
            if (net_name in power_nets and dist_uv > 10.0) or (
                net_name in ic_nets and dist_uv > 12.0
            ):
                pref = 0
            elif (1 in ulayers and 1 in vlayers) and dist_uv <= 15.0:
                pref = 1
            else:
                pref = None
            path = router.route(
                starts, targets, ncode, preferred_layer=pref, track_width=width
            )
            if path is None:
                path = router.route(
                    starts, targets, ncode, preferred_layer=None, track_width=width
                )
            if path is None:
                return (
                    router,
                    net_name,
                    f"Failed to route net {net_name}: {anchors[u]} -> {anchors[v]}",
                )

            anchor_used_layers.setdefault(u, set()).add(path[0][0])
            anchor_used_layers.setdefault(v, set()).add(path[-1][0])
            junctions.add(path[0])
            junctions.add(path[-1])
            all_paths.append(path)

            for idx_p in range(len(path) - 1):
                l1, gx1, gy1 = path[idx_p]
                l2, gx2, gy2 = path[idx_p + 1]
                ax, ay = router.to_mm(gx1, gy1)
                bx, by = router.to_mm(gx2, gy2)
                if l1 != l2:
                    if router.tht_pad_grid.get((gx1, gy1)) != ncode:
                        router.mark_via_obstacle(ax, ay, 0.72, ncode)
                else:
                    router.mark_segment(l1, ax, ay, bx, by, width, ncode)

        for idx_a, (cx, cy, layers, gp) in enumerate(anchors):
            used_ly = anchor_used_layers.get(idx_a)
            if used_ly is None:
                partner_layers: set[int] = set()
                for co_i in grid_to_idx.get(gp, ()):
                    if co_i != idx_a and co_i in anchor_used_layers:
                        partner_layers |= anchor_used_layers[co_i]
                if not partner_layers:
                    continue
                common = layers & partner_layers
                used_ly = common if common else {min(layers)}
            sx, sy = router.to_mm(gp[0], gp[1])
            if math.hypot(cx - sx, cy - sy) > 0.01:
                for ly in sorted(used_ly & layers):
                    ly_id = pcbnew.B_Cu if ly == 1 else pcbnew.F_Cu
                    add_track(board, ly_id, cx, cy, sx, sy, width, net_item)

        emitted_vias: set[tuple[int, int]] = set()
        for path in all_paths:
            merged = _merge_collinear_path(path, junctions)
            for idx_p in range(len(merged) - 1):
                l1, gx1, gy1 = merged[idx_p]
                l2, gx2, gy2 = merged[idx_p + 1]
                ax, ay = router.to_mm(gx1, gy1)
                bx, by = router.to_mm(gx2, gy2)
                if l1 != l2:
                    if (
                        router.tht_pad_grid.get((gx1, gy1)) != ncode
                        and (gx1, gy1) not in emitted_vias
                    ):
                        add_via(board, ax, ay, net_item)
                        emitted_vias.add((gx1, gy1))
                else:
                    ly_id = pcbnew.F_Cu if l1 == 0 else pcbnew.B_Cu
                    add_track(board, ly_id, ax, ay, bx, by, width, net_item)

    return router, None, ""


def route_and_pour_board(
    board: pcbnew.BOARD,
    footprints: dict[str, pcbnew.FOOTPRINT],
    net_items: dict[str, pcbnew.NETINFO_ITEM],
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    *,
    qr_rects: Sequence[tuple[int, float, float, float, float]] = (),
    power_nets: tuple[str, ...] = (
        "+12V",
        "-12V",
        "PWR_IN_POS",
        "PWR_IN_NEG",
        "PWR_PROT_POS",
        "PWR_PROT_NEG",
    ),
    power_width: float = 0.35,
    signal_width: float = 0.25,
    edge_clearance: float = 0.40,
    clearance: float = 0.20,
) -> None:
    """Route all non-GND nets with DFM rules, stitch GND vias, and pour F.Cu/B.Cu GND zones."""
    promoted_nets: list[str] = []
    router: GridRouter | None = None
    last_err = ""
    failed_net: str | None = None
    for _ in range(6):
        for trk in list(board.GetTracks()):
            board.Delete(trk)
        router, failed_net, last_err = _attempt_route(
            board,
            footprints,
            net_items,
            x0,
            y0,
            x1,
            y1,
            qr_rects=qr_rects,
            power_nets=power_nets,
            power_width=power_width,
            signal_width=signal_width,
            edge_clearance=edge_clearance,
            clearance=clearance,
            promoted_nets=promoted_nets,
        )
        if failed_net is None:
            break
        if failed_net not in promoted_nets:
            promoted_nets.append(failed_net)
        else:
            break

    if failed_net is not None or router is None:
        raise RuntimeError(last_err)

    # Board-wide GND stitching vias on a 9 mm grid (skipping keepouts/pads/tracks).
    gnd_net = net_items.get("GND")
    if gnd_net is not None:
        gnd_code = gnd_net.GetNetCode()
        gx_step = round(9.0 / router.step)
        for gy in range(8, router.ny - 8, gx_step):
            for gx in range(8, router.nx - 8, gx_step):
                if router.can_place_via(gx, gy, gnd_code):
                    vx, vy = router.to_mm(gx, gy)
                    add_via(board, vx, vy, gnd_net)
                    router.mark_via_obstacle(vx, vy, 0.70, gnd_code)

        pour_gnd_zones(
            board,
            gnd_net,
            x0,
            y0,
            x1,
            y1,
            edge_clearance=edge_clearance,
            clearance=clearance,
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Inspect a KiCad .net netlist for pcbnew layout."
    )
    parser.add_argument(
        "--netlist", type=pathlib.Path, required=True, help="Path to KiCad .net file"
    )
    args = parser.parse_args()

    components, nets = parse_netlist(args.netlist)
    dnp_refs = sorted(ref for ref, c in components.items() if c["dnp"])
    node_count = sum(len(n["nodes"]) for n in nets)
    print(f"Netlist: {args.netlist.name}")
    print(
        f"  Components: {len(components)} ({len(dnp_refs)} DNP: {', '.join(dnp_refs) if dnp_refs else 'none'})"
    )
    print(f"  Nets:       {len(nets)} ({node_count} pad connections)")


if __name__ == "__main__":
    main()
