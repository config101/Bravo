#!/usr/bin/env python3
"""Generate a clean, wired single-sheet A3 KiCad 10 schematic for Bravo M7 Rebuild."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

_M7_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _M7_DIR.parent
_SCH_SCRIPTS_DIR = (
    _REPO_ROOT / ".agents" / "skills" / "kicad-schematic-layout" / "scripts"
)
if str(_SCH_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCH_SCRIPTS_DIR))

import sch_builder as sb

_DEFAULT_NET_PATH = _M7_DIR / "bravo_m7.net"
_DEFAULT_SCH_PATH = _M7_DIR / "bravo_m7.kicad_sch"

_PY32_LIB_ID = "MCU_Puya_PY32:PY32F071R1xU6"
_SL21A_LIB_ID = "Interface_USB_Custom:SL2.1A"
_CH340N_LIB_ID = "Interface_USB_Custom:CH340N"
_TPS2116_LIB_ID = "MicroPetal:TPS2116DRL"
_MCP23S17_LIB_ID = "MicroPetal:MCP23S17x-x-SS"


def _build_rect_ic_symbol(
    lib_id: str,
    sub_stem: str,
    ref_prefix: str,
    value: str,
    footprint: str,
    description: str,
    half_w: float,
    half_h: float,
    pin_specs: list[tuple[int, str, str, float, float, int]],
) -> tuple[list[object], dict[int, list[sb.PinDef]]]:
    """Construct an embedded rectangular KiCad 10 symbol from pin specs."""
    pin_nodes: list[object] = []
    pin_defs: list[sb.PinDef] = []
    for num, name, ptype, px, py, pang in pin_specs:
        pin_nodes.append(
            [
                "pin",
                ptype,
                "line",
                ["at", f"{px:g}", f"{py:g}", str(pang)],
                ["length", "2.54"],
                ["name", sb.Quoted(name), sb._make_effects(size=1.27)],
                ["number", sb.Quoted(str(num)), sb._make_effects(size=1.27)],
            ]
        )
        pin_defs.append(
            sb.PinDef(
                number=str(num),
                name=name,
                x=px,
                y=py,
                angle=float(pang),
                unit=1,
                pin_type=ptype,
            )
        )

    sym_sexp: list[object] = [
        "symbol",
        sb.Quoted(lib_id),
        ["exclude_from_sim", "no"],
        ["in_bom", "yes"],
        ["on_board", "yes"],
        ["in_pos_files", "yes"],
        ["duplicate_pin_numbers_are_jumpers", "no"],
        sb._prop_sexp("Reference", ref_prefix, -half_w, half_h + 1.27, justify="left"),
        sb._prop_sexp("Value", value, half_w, half_h + 1.27, justify="right"),
        sb._prop_sexp("Footprint", footprint, 0, 0, hide=True),
        sb._prop_sexp("Datasheet", "", 0, 0, hide=True),
        sb._prop_sexp("Description", description, 0, 0, hide=True),
        [
            "symbol",
            sb.Quoted(f"{sub_stem}_0_1"),
            [
                "rectangle",
                ["start", f"{-half_w:g}", f"{-half_h:g}"],
                ["end", f"{half_w:g}", f"{half_h:g}"],
                ["stroke", ["width", "0.254"], ["type", "default"]],
                ["fill", ["type", "background"]],
            ],
        ],
        [
            "symbol",
            sb.Quoted(f"{sub_stem}_1_1"),
            *pin_nodes,
        ],
        ["embedded_fonts", "no"],
    ]
    return sym_sexp, {1: pin_defs}


def _build_py32f071_r1_symbol() -> tuple[list[object], dict[int, list[sb.PinDef]]]:
    """Construct the 65-pin KiCad 10 embedded symbol for PY32F071R1xU6 (QFN-64+EP)."""
    pin_specs: list[tuple[int, str, str, float, float, int]] = [
        # Top power pins (angle=270)
        (32, "VCC", "power_in", -7.62, 55.88, 270),
        (64, "VCC", "power_in", -2.54, 55.88, 270),
        (13, "VCCA", "power_in", 7.62, 55.88, 270),
        # Bottom ground pins (angle=90)
        (12, "VSSA", "power_in", -7.62, -55.88, 90),
        (31, "VSS", "power_in", -2.54, -55.88, 90),
        (63, "VSS", "power_in", 2.54, -55.88, 90),
        (65, "VSS_EP", "power_in", 7.62, -55.88, 90),
        # Left pins (angle=0)
        (7, "PF2-NRST", "input", -20.32, 48.26, 0),
        (60, "PF8-BOOT0", "input", -20.32, 45.72, 0),
        (5, "PF0", "bidirectional", -20.32, 40.64, 0),
        (6, "PF1", "bidirectional", -20.32, 35.56, 0),
        (44, "PA11", "bidirectional", -20.32, 27.94, 0),
        (45, "PA12", "bidirectional", -20.32, 25.40, 0),
        (46, "PA13", "bidirectional", -20.32, 20.32, 0),
        (49, "PA14", "bidirectional", -20.32, 17.78, 0),
        (1, "PF9", "bidirectional", -20.32, 12.70, 0),
        (2, "PC13", "bidirectional", -20.32, 7.62, 0),
        (3, "PC14", "bidirectional", -20.32, 5.08, 0),
        (4, "PC15", "bidirectional", -20.32, 2.54, 0),
        (8, "PC0", "bidirectional", -20.32, 0.00, 0),
        (9, "PC1", "bidirectional", -20.32, -2.54, 0),
        (10, "PC2", "bidirectional", -20.32, -5.08, 0),
        (11, "PC3", "bidirectional", -20.32, -7.62, 0),
        (14, "PA0", "bidirectional", -20.32, -10.16, 0),
        (15, "PA1", "bidirectional", -20.32, -12.70, 0),
        (16, "PA2", "bidirectional", -20.32, -15.24, 0),
        (17, "PA3", "bidirectional", -20.32, -17.78, 0),
        (18, "PF3", "bidirectional", -20.32, -20.32, 0),
        (19, "PF4", "bidirectional", -20.32, -22.86, 0),
        (20, "PA4", "bidirectional", -20.32, -25.40, 0),
        (21, "PA5", "bidirectional", -20.32, -27.94, 0),
        (22, "PA6", "bidirectional", -20.32, -30.48, 0),
        (23, "PA7", "bidirectional", -20.32, -33.02, 0),
        (24, "PC4", "bidirectional", -20.32, -35.56, 0),
        (25, "PC5", "bidirectional", -20.32, -38.10, 0),
        (27, "PB1", "bidirectional", -20.32, -40.64, 0),
        (55, "PB3", "bidirectional", -20.32, -43.18, 0),
        (56, "PB4", "bidirectional", -20.32, -45.72, 0),
        # Right pins (angle=180)
        (26, "PB0", "bidirectional", 20.32, 48.26, 180),
        (28, "PB2", "bidirectional", 20.32, 45.72, 180),
        (29, "PB10", "bidirectional", 20.32, 40.64, 180),
        (30, "PB11", "bidirectional", 20.32, 38.10, 180),
        (33, "PB12", "bidirectional", 20.32, 35.56, 180),
        (34, "PB13", "bidirectional", 20.32, 33.02, 180),
        (35, "PB14", "bidirectional", 20.32, 30.48, 180),
        (36, "PB15", "bidirectional", 20.32, 27.94, 180),
        (47, "PF5", "bidirectional", 20.32, 20.32, 180),
        (43, "PA10", "bidirectional", 20.32, 17.78, 180),
        (42, "PA9", "bidirectional", 20.32, 15.24, 180),
        (41, "PA8", "bidirectional", 20.32, 12.70, 180),
        (40, "PC9", "bidirectional", 20.32, 10.16, 180),
        (39, "PC8", "bidirectional", 20.32, 7.62, 180),
        (38, "PC7", "bidirectional", 20.32, 5.08, 180),
        (37, "PC6", "bidirectional", 20.32, 2.54, 180),
        (48, "PF6", "bidirectional", 20.32, -2.54, 180),
        (50, "PA15", "bidirectional", 20.32, -5.08, 180),
        (51, "PC10", "bidirectional", 20.32, -7.62, 180),
        (52, "PC11", "bidirectional", 20.32, -10.16, 180),
        (53, "PC12", "bidirectional", 20.32, -12.70, 180),
        (54, "PF7", "bidirectional", 20.32, -15.24, 180),
        (57, "PB5", "bidirectional", 20.32, -35.56, 180),
        (58, "PB6", "bidirectional", 20.32, -38.10, 180),
        (59, "PB7", "bidirectional", 20.32, -40.64, 180),
        (61, "PB8", "bidirectional", 20.32, -43.18, 180),
        (62, "PB9", "bidirectional", 20.32, -45.72, 180),
    ]
    return _build_rect_ic_symbol(
        _PY32_LIB_ID,
        "PY32F071R1xU6",
        "U",
        "PY32F071R1xU6",
        "Package_DFN_QFN:QFN-64-1EP_8x8mm_P0.4mm_EP6.5x6.5mm",
        "Puya PY32F071R1BU6TR ARM Cortex-M0+ 72MHz USB MCU, QFN-64+EP",
        17.78,
        53.34,
        pin_specs,
    )


def _build_sl21a_symbol() -> tuple[list[object], dict[int, list[sb.PinDef]]]:
    """Construct the 16-pin KiCad 10 embedded symbol for CoreChips SL2.1A."""
    pin_specs = [
        (11, "VCC5", "power_in", -2.54, 15.24, 270),
        (13, "VDD33", "power_out", 2.54, 15.24, 270),
        (14, "VDD18", "power_out", 7.62, 15.24, 270),
        (12, "VSS", "power_in", 0.0, -15.24, 90),
        (10, "UDP", "bidirectional", -12.70, 7.62, 0),
        (9, "UDM", "bidirectional", -12.70, 5.08, 0),
        (16, "XIN", "input", -12.70, -2.54, 0),
        (15, "XOUT", "output", -12.70, -5.08, 0),
        (8, "DP1", "bidirectional", 12.70, 7.62, 180),
        (7, "DM1", "bidirectional", 12.70, 5.08, 180),
        (6, "DP2", "bidirectional", 12.70, 0.00, 180),
        (5, "DM2", "bidirectional", 12.70, -2.54, 180),
        (4, "DP3", "bidirectional", 12.70, -5.08, 180),
        (3, "DM3", "bidirectional", 12.70, -7.62, 180),
        (2, "DP4", "bidirectional", 12.70, -10.16, 180),
        (1, "DM4", "bidirectional", 12.70, -12.70, 180),
    ]
    return _build_rect_ic_symbol(
        _SL21A_LIB_ID,
        "SL2.1A",
        "U",
        "SL2.1A",
        "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm",
        "CoreChips SL2.1A USB 2.0 4-port STT Hub Controller, SOP-16",
        10.16,
        12.70,
        pin_specs,
    )


def _build_ch340n_symbol() -> tuple[list[object], dict[int, list[sb.PinDef]]]:
    """Construct the 8-pin KiCad 10 embedded symbol for WCH CH340N."""
    pin_specs = [
        (5, "VCC", "power_in", -2.54, 10.16, 270),
        (8, "V3", "power_out", 2.54, 10.16, 270),
        (3, "GND", "power_in", 0.0, -10.16, 90),
        (1, "UD+", "bidirectional", -10.16, 2.54, 0),
        (2, "UD-", "bidirectional", -10.16, -2.54, 0),
        (6, "TXD", "output", 10.16, 2.54, 180),
        (7, "RXD", "input", 10.16, 0.00, 180),
        (4, "RTS#", "output", 10.16, -5.08, 180),
    ]
    return _build_rect_ic_symbol(
        _CH340N_LIB_ID,
        "CH340N",
        "U",
        "CH340N",
        "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
        "WCH CH340N crystal-less USB to UART bridge, SOP-8",
        7.62,
        7.62,
        pin_specs,
    )


def _build_tps2116_symbol(
    symbol_dir: Path,
) -> tuple[list[object], dict[int, list[sb.PinDef]]]:
    """Customize stock `TPS2116DRL` so stacked VOUT pin 7 is passive for clean ERC."""
    raw_sym, _ = sb.load_kicad10_symbol(
        "Power_Management", "TPS2116DRL", symbol_dir=symbol_dir
    )
    sym = sb._deep_copy_sexp(raw_sym)
    sym[1] = sb.Quoted(_TPS2116_LIB_ID)

    pin_defs: list[sb.PinDef] = []
    for sub in sb._find_children(sym, "symbol"):
        for pin_node in sb._find_children(sub, "pin"):
            num_n = sb._find_child(pin_node, "number")
            name_n = sb._find_child(pin_node, "name")
            at_n = sb._find_child(pin_node, "at")
            if not num_n or not name_n or not at_n:
                continue
            pnum = str(num_n[1])
            if pnum == "7":
                pin_node[1] = "passive"
            pin_defs.append(
                sb.PinDef(
                    number=pnum,
                    name=str(name_n[1]),
                    x=float(at_n[1]),
                    y=float(at_n[2]),
                    angle=float(at_n[3]),
                    unit=1,
                    pin_type=str(pin_node[1]),
                )
            )
    return sym, {1: pin_defs}


def _build_mcp23s17_symbol(
    symbol_dir: Path,
) -> tuple[list[object], dict[int, list[sb.PinDef]]]:
    """Customize stock `MCP23S17x-x-SS` so pin 14 (SO) is tri_state for shared SPI MISO."""
    raw_sym, _ = sb.load_kicad10_symbol(
        "Interface_Expansion", "MCP23S17x-x-SS", symbol_dir=symbol_dir
    )
    sym = sb._deep_copy_sexp(raw_sym)
    sym[1] = sb.Quoted(_MCP23S17_LIB_ID)

    pin_defs: list[sb.PinDef] = []
    for sub in sb._find_children(sym, "symbol"):
        for pin_node in sb._find_children(sub, "pin"):
            num_n = sb._find_child(pin_node, "number")
            name_n = sb._find_child(pin_node, "name")
            at_n = sb._find_child(pin_node, "at")
            if not num_n or not name_n or not at_n:
                continue
            pnum = str(num_n[1])
            if pnum == "14":
                pin_node[1] = "tri_state"
            pin_defs.append(
                sb.PinDef(
                    number=pnum,
                    name=str(name_n[1]),
                    x=float(at_n[1]),
                    y=float(at_n[2]),
                    angle=float(at_n[3]),
                    unit=1,
                    pin_type=str(pin_node[1]),
                )
            )
    return sym, {1: pin_defs}


def _place_usb_hub_zone(b: sb.SchematicBuilder) -> None:
    """Zone 1 (Top-Left): USB-C, ESD, polyfuse, SL2.1A USB hub, 12 MHz xtal, MCU clamp."""
    b.section_box(
        "1. USB-C, ESD, POLY-FUSE & SL2.1A USB 2.0 HUB",
        15.24,
        15.24,
        152.40,
        121.92,
    )

    b.place(
        "J2",
        29.21,
        55.88,
        ref_offset=(-7.62, -20.32),
        val_offset=(0.0, -20.32),
    )
    j2_gnd = b.pin("J2", "A1")
    j2_sh = b.pin("J2", "SH")
    b.wire(j2_sh, (j2_sh[0], 81.28), (j2_gnd[0], 81.28), j2_gnd)
    b.wire((j2_gnd[0], 81.28), (j2_gnd[0], 86.36))
    b.power("GND", j2_gnd[0], 86.36)
    b.no_connect(b.pin("J2", "A8"))
    b.no_connect(b.pin("J2", "B8"))

    # VBUS -> C19 -> F1 -> VBUS_FUSED
    j2_vbus = b.pin("J2", "A4")
    b.place(
        "F1",
        74.93,
        29.21,
        angle=90,
        ref_offset=(0.0, -3.81),
        val_offset=(0.0, 2.54),
        ref_justify="center",
        val_justify="center",
    )
    b.wire(j2_vbus, (j2_vbus[0], 29.21), b.pin("F1", 1))
    b.power("VBUS", 48.26, 26.67, pwr_flag=True, pwr_flag_offset=(7.62, 0.0))
    b.wire((48.26, 26.67), (48.26, 29.21))

    b.place("C19", 60.96, 34.29, ref_offset=(2.54, -1.27), val_offset=(2.54, 1.27))
    b.wire(b.pin("C19", 1), (60.96, 29.21))
    b.wire(b.pin("C19", 2), (60.96, 40.64))
    b.power("GND", 60.96, 40.64)

    b.wire(b.pin("F1", 2), (91.44, 29.21), (91.44, 25.40))
    b.label("VBUS_FUSED", 91.44, 29.21, justify="right bottom")

    # CC pull-downs R2, R3
    b.place(
        "R2",
        49.53,
        92.71,
        ref_offset=(-2.54, -1.27),
        val_offset=(-2.54, 1.27),
        ref_justify="right",
        val_justify="right",
    )
    b.place("R3", 58.42, 92.71, ref_offset=(2.54, -1.27), val_offset=(2.54, 1.27))
    b.wire_hv(b.pin("J2", "A5"), (49.53, 45.72))
    b.wire((49.53, 45.72), b.pin("R2", 1))
    b.wire(b.pin("R2", 2), (49.53, 100.33))
    b.power("GND", 49.53, 100.33)

    b.wire_hv(b.pin("J2", "B5"), (58.42, 48.26))
    b.wire((58.42, 48.26), b.pin("R3", 1))
    b.wire(b.pin("R3", 2), (58.42, 100.33))
    b.power("GND", 58.42, 100.33)

    # J2 D+/D- -> U5 SRV05-4 ESD -> U4 SL2.1A UDP/UDM
    dm_y = 55.88
    dp_y = 60.96
    b.wire(b.pin("J2", "A7"), b.pin("J2", "B7"))
    b.wire(b.pin("J2", "A6"), b.pin("J2", "B6"))

    b.place(
        "U5",
        74.93,
        83.82,
        ref_offset=(2.54, -13.97),
        val_offset=(2.54, -11.43),
        ref_justify="left",
        val_justify="left",
    )
    b.wire(b.pin("U5", 5), (74.93, 68.58))
    b.power("VBUS", 74.93, 68.58)
    b.wire(b.pin("U5", 2), (74.93, 101.60))
    b.power("GND", 74.93, 101.60)
    b.wire_vh((63.50, dp_y), b.pin("U5", 1))
    b.wire_vh((66.04, dm_y), b.pin("U5", 3))
    b.wire(b.pin("U5", 4), (88.90, 81.28), (88.90, dm_y))
    b.wire(b.pin("U5", 6), (86.36, 86.36), (86.36, dp_y))

    # U4 SL2.1A Hub centered at (111.76, 77.47)
    b.place(
        "U4",
        111.76,
        77.47,
        ref_offset=(2.54, 15.24),
        val_offset=(2.54, 17.78),
        ref_justify="left",
        val_justify="left",
    )
    b.wire(b.pin("J2", "B7"), (96.52, dm_y), (96.52, 72.39), b.pin("U4", 9))
    b.wire(b.pin("J2", "B6"), (93.98, dp_y), (93.98, 69.85), b.pin("U4", 10))
    b.wire(b.pin("U4", 12), (111.76, 97.79))
    b.power("GND", 111.76, 97.79)
    for pnum in (1, 2, 3, 4):
        b.no_connect(b.pin("U4", pnum))

    # U4 power pins -> horizontal labels clear of C24..C29 above
    for pnum, lname, tx, ty, just in (
        (11, "HUB_VCC5", 100.33, 55.88, "left bottom"),
        (13, "HUB_3V3", 114.30, 54.61, "left bottom"),
        (14, "HUB_1V8", 132.08, 55.88, "right bottom"),
    ):
        px, py = b.pin("U4", pnum)
        b.wire((px, py), (px, ty), (tx, ty))
        b.label(lname, tx, ty, justify=just)

    # Top-right of Zone 1: R29 + HUB_VCC5 / HUB_3V3 / HUB_1V8 decoupling bank
    b.place(
        "R29",
        97.79,
        25.40,
        angle=90,
        ref_offset=(0.0, -2.54),
        val_offset=(0.0, 2.54),
        ref_justify="center",
        val_justify="center",
    )
    b.wire((91.44, 25.40), b.pin("R29", 1))
    b.wire(b.pin("R29", 2), (102.87, 25.40), (102.87, 33.02))
    b.pwr_flag(106.68, 21.59)
    b.wire((106.68, 21.59), (106.68, 25.40), (102.87, 25.40))

    for lname, (r1_name, x1), (r2_name, x2) in (
        ("HUB_VCC5", ("C24", 92.71), ("C25", 102.87)),
        ("HUB_3V3", ("C26", 113.03), ("C27", 123.19)),
        ("HUB_1V8", ("C28", 133.35), ("C29", 143.51)),
    ):
        top_y = 33.02
        bot_y = 44.45
        b.wire((x1, top_y), (x2, top_y))
        b.label(lname, x1, top_y, justify="left bottom")
        for rname, cx in ((r1_name, x1), (r2_name, x2)):
            b.place(rname, cx, 39.37, ref_offset=(1.27, -1.27), val_offset=(1.27, 1.27))
            b.wire(b.pin(rname, 1), (cx, top_y))
            b.wire(b.pin(rname, 2), (cx, bot_y))
        b.wire((x1, bot_y), (x2, bot_y))
        b.wire((x1, bot_y), (x1, 46.99))
        b.power("GND", x1, 46.99)

    # Y2 12 MHz crystal (no external load caps) on U4.16 (XIN) / U4.15 (XOUT)
    b.place(
        "Y2",
        92.71,
        82.55,
        angle=270,
        ref_offset=(1.27, 7.62),
        val_offset=(1.27, 10.16),
        ref_justify="left",
        val_justify="left",
    )
    b.wire(b.pin("Y2", 1), b.pin("U4", 16))
    b.wire(
        b.pin("Y2", 3), (92.71, 87.63), (95.25, 87.63), (95.25, 82.55), b.pin("U4", 15)
    )
    b.wire(b.pin("Y2", 2), (88.90, 82.55), (88.90, 90.17))
    b.power("GND", 88.90, 90.17)

    # Hub Port 2 -> CH340N labels
    b.wire(b.pin("U4", 6), (137.16, 77.47))
    b.wire(b.pin("U4", 5), (137.16, 80.01))
    b.label("CH_DP", 137.16, 77.47, justify="right bottom")
    b.label("CH_DM", 137.16, 80.01, justify="right bottom")

    # Hub Port 1 -> D5 BAT54C 3.3V clamp + R1 DNP + R16/R17 47R -> PA11/PA12
    b.place(
        "D5",
        133.35,
        106.68,
        mirror="x",
        ref_offset=(0.0, 3.81),
        val_offset=(0.0, 6.35),
        ref_justify="center",
        val_justify="center",
    )
    b.wire(b.pin("D5", 3), (133.35, 99.06))
    b.power("+3V3", 133.35, 99.06)
    # Route clamp taps cleanly down to D5:
    b.wire(b.pin("D5", 1), (125.73, 106.68), (125.73, 99.06))
    b.wire(b.pin("D5", 2), (140.97, 106.68), (140.97, 92.71))
    b.label("MCU_DM_HUB", 125.73, 99.06, justify="right bottom")
    b.label("MCU_DP_HUB", 140.97, 92.71, justify="right bottom")

    b.place(
        "R1",
        147.32,
        111.76,
        angle=180,
        ref_offset=(-2.54, -1.27),
        val_offset=(-2.54, 1.27),
        ref_justify="right",
        val_justify="right",
    )
    b.wire(b.pin("R1", 2), (147.32, 102.87))
    b.power("+3V3", 147.32, 102.87)
    b.wire(b.pin("R1", 1), (147.32, 116.84), (140.97, 116.84), (140.97, 106.68))

    b.place(
        "R17",
        143.51,
        62.23,
        angle=90,
        ref_offset=(0.0, -2.54),
        val_offset=(0.0, 2.54),
        ref_justify="center",
        val_justify="center",
    )
    b.place(
        "R16",
        143.51,
        72.39,
        angle=90,
        ref_offset=(0.0, -2.54),
        val_offset=(0.0, 2.54),
        ref_justify="center",
        val_justify="center",
    )
    b.wire(b.pin("U4", 8), (127.00, 69.85), (127.00, 62.23), b.pin("R17", 1))
    b.label("MCU_DP_HUB", 128.27, 62.23, justify="left bottom")
    b.wire(b.pin("U4", 7), b.pin("R16", 1))
    b.label("MCU_DM_HUB", 125.73, 72.39, justify="left bottom")
    b.wire(b.pin("R17", 2), (151.13, 62.23))
    b.wire(b.pin("R16", 2), (151.13, 72.39))
    b.label("PA12", 151.13, 62.23, justify="right bottom")
    b.label("PA11", 151.13, 72.39, justify="right bottom")


def _place_uart_bridge_zone(b: sb.SchematicBuilder) -> None:
    """Zone 2 (Middle-Left): CH340N crystal-less USB-UART bridge."""
    b.section_box(
        "2. CH340N USB-TO-UART BRIDGE (SERIAL MONITOR)",
        15.24,
        124.46,
        152.40,
        162.56,
    )

    b.place(
        "U8",
        74.93,
        144.78,
        ref_offset=(-8.89, 10.16),
        val_offset=(-8.89, 12.70),
        ref_justify="right",
        val_justify="right",
    )
    b.wire((52.07, 142.24), b.pin("U8", 1))
    b.wire((52.07, 147.32), b.pin("U8", 2))
    b.label("CH_DP", 52.07, 142.24, justify="left bottom")
    b.label("CH_DM", 52.07, 147.32, justify="left bottom")
    b.wire(b.pin("U8", 3), (74.93, 158.75))
    b.power("GND", 74.93, 158.75)
    b.no_connect(b.pin("U8", 4))

    # VCC (pin 5) <- VBUS_FUSED + C30; V3 (pin 8) -> C31
    b.wire(b.pin("U8", 5), (72.39, 133.35), (31.75, 133.35))
    b.label("VBUS_FUSED", 31.75, 133.35, justify="left bottom")
    b.place(
        "C30",
        46.99,
        139.70,
        ref_offset=(-2.54, -1.27),
        val_offset=(-2.54, 1.27),
        ref_justify="right",
        val_justify="right",
    )
    b.wire(b.pin("C30", 1), (46.99, 133.35))
    b.wire(b.pin("C30", 2), (46.99, 146.05))
    b.power("GND", 46.99, 146.05)

    b.wire(b.pin("U8", 8), (77.47, 133.35), (82.55, 133.35))
    b.place(
        "C31",
        86.36,
        133.35,
        angle=90,
        ref_offset=(0.0, -3.81),
        val_offset=(0.0, 2.54),
        ref_justify="center",
        val_justify="center",
    )
    b.wire(b.pin("C31", 1), (82.55, 133.35))
    b.wire(b.pin("C31", 2), (91.44, 133.35), (91.44, 134.62))
    b.power("GND", 91.44, 134.62)

    # TXD (6) -> R27 (1k) -> MCU_UART_RX; RXD (7) <- R28 (1k) <- MCU_UART_TX
    b.place(
        "R27",
        106.68,
        142.24,
        angle=90,
        ref_offset=(0.0, -2.54),
        val_offset=(0.0, 2.54),
        ref_justify="center",
        val_justify="center",
    )
    b.place(
        "R28",
        106.68,
        152.40,
        angle=270,
        ref_offset=(0.0, -2.54),
        val_offset=(0.0, 2.54),
        ref_justify="center",
        val_justify="center",
    )
    b.wire(b.pin("U8", 6), b.pin("R27", 1))
    b.wire(b.pin("U8", 7), (96.52, 144.78), (96.52, 152.40), b.pin("R28", 2))
    b.wire(b.pin("R27", 2), (124.46, 142.24))
    b.wire(b.pin("R28", 1), (124.46, 152.40))
    b.label("MCU_UART_RX", 124.46, 142.24, justify="right bottom")
    b.label("MCU_UART_TX", 124.46, 152.40, justify="right bottom")


def _place_power_zone(b: sb.SchematicBuilder) -> None:
    """Zone 3 (Bottom-Left): Barrel LDO, Dual TPS2116 muxes, STACK PWR, 3.3V clamp, VCCA."""
    b.section_box(
        "3. POWER TREE (7-12V LDO, DUAL TPS2116 MUX, STACK PWR, 3V3 CLAMP & VCCA)",
        15.24,
        165.10,
        152.40,
        281.94,
    )

    # Sub-row 3A (Y~182): Barrel J4 -> D1 -> C13 -> U3 -> C14 -> LDO_5V
    b.place(
        "J4",
        26.67,
        180.34,
        ref_offset=(-5.08, -7.62),
        val_offset=(0.0, 6.35),
        ref_justify="left",
        val_justify="center",
    )
    b.wire(b.pin("J4", 3), (38.10, 180.34), (38.10, 182.88), b.pin("J4", 2))
    b.wire((38.10, 182.88), (38.10, 189.23))
    b.power("GND", 38.10, 189.23)

    b.place(
        "D1",
        46.99,
        177.80,
        angle=180,
        ref_offset=(0.0, -3.81),
        val_offset=(0.0, 2.54),
        ref_justify="center",
        val_justify="center",
    )
    b.wire(b.pin("J4", 1), b.pin("D1", 2))
    b.wire(b.pin("D1", 1), (78.74, 177.80))
    b.pwr_flag(57.15, 172.72)
    b.wire((57.15, 172.72), (57.15, 177.80))

    b.place("C13", 66.04, 184.15, ref_offset=(2.54, -1.27), val_offset=(2.54, 1.27))
    b.wire(b.pin("C13", 1), (66.04, 177.80))
    b.wire(b.pin("C13", 2), (66.04, 190.50))
    b.power("GND", 66.04, 190.50)

    b.place(
        "U3",
        86.36,
        177.80,
        ref_offset=(0.0, -6.35),
        val_offset=(0.0, -3.81),
        ref_justify="center",
        val_justify="center",
    )
    b.wire(b.pin("U3", 1), (86.36, 190.50))
    b.power("GND", 86.36, 190.50)

    b.place("C14", 104.14, 184.15, ref_offset=(2.54, -1.27), val_offset=(2.54, 1.27))
    b.wire(b.pin("C14", 1), (104.14, 177.80))
    b.wire(b.pin("C14", 2), (104.14, 190.50))
    b.power("GND", 104.14, 190.50)

    b.wire(b.pin("U3", 2), (121.92, 177.80))
    b.label("LDO_5V", 121.92, 177.80, justify="right bottom")

    # Sub-row 3A-right: FB1 -> VCCA + C3
    b.power("+5V", 128.27, 172.72)
    b.wire((128.27, 172.72), (128.27, 177.80), (132.08, 177.80))
    b.place(
        "FB1",
        134.62,
        177.80,
        angle=90,
        ref_offset=(0.0, -3.81),
        val_offset=(0.0, 2.54),
        ref_justify="center",
        val_justify="center",
    )
    b.wire(b.pin("FB1", 2), (148.59, 177.80))
    b.label("VCCA", 148.59, 177.80, justify="right bottom")
    b.pwr_flag(140.97, 172.72)
    b.wire((140.97, 172.72), (140.97, 177.80))
    b.place("C3", 143.51, 184.15, ref_offset=(2.54, -1.27), val_offset=(2.54, 1.27))
    b.wire(b.pin("C3", 1), (143.51, 177.80))
    b.wire(b.pin("C3", 2), (143.51, 190.50))
    b.power("GND", 143.51, 190.50)

    # Sub-row 3B (Y~215): U7 (Mux #1) -> +5V_LOCAL -> J3 + U9 (Mux #2) -> +5V
    def _place_mux_block(
        u_ref: str,
        r_top: str,
        r_bot: str,
        r_hys: str,
        c1_ref: str,
        c2_ref: str,
        cx: float,
        cy: float,
        in1_lbl: str,
        in2_lbl: str,
        out_lbl: str,
        *,
        pwr_flag_in2: bool = False,
    ) -> None:
        b.place(
            u_ref,
            cx,
            cy,
            ref_offset=(0.0, -11.43),
            val_offset=(0.0, -8.89),
            ref_justify="center",
            val_justify="center",
        )
        in1_y = cy - 5.08
        in2_y = cy + 5.08
        b.wire((cx - 34.29, in1_y), b.pin(u_ref, 3))
        b.label(in1_lbl, cx - 34.29, in1_y, justify="left bottom")
        b.wire((cx - 19.05, in1_y), (cx - 19.05, cy + 2.54), b.pin(u_ref, 5))

        b.place(
            c1_ref,
            cx - 22.86,
            cy - 11.43,
            angle=180,
            ref_offset=(-2.54, -1.27),
            val_offset=(-2.54, 1.27),
            ref_justify="right",
            val_justify="right",
        )
        b.wire(b.pin(c1_ref, 1), (cx - 22.86, in1_y))
        b.wire(b.pin(c1_ref, 2), (cx - 22.86, cy - 15.24))
        b.power("GND", cx - 22.86, cy - 15.24, angle=180)

        b.place(
            r_top,
            cx - 15.24,
            cy - 11.43,
            angle=90,
            ref_offset=(0.0, -2.54),
            val_offset=(0.0, 2.54),
            ref_justify="center",
            val_justify="center",
        )
        b.wire(b.pin(r_top, 1), (cx - 19.05, cy - 11.43), (cx - 19.05, in1_y))
        b.wire(
            b.pin(r_top, 2),
            (cx - 12.70, cy - 11.43),
            (cx - 12.70, cy - 2.54),
            b.pin(u_ref, 4),
        )

        b.place(
            r_bot,
            cx - 12.70,
            cy + 12.70,
            ref_offset=(2.54, -1.27),
            val_offset=(2.54, 1.27),
        )
        b.wire((cx - 12.70, cy - 2.54), b.pin(r_bot, 1))
        b.wire(b.pin(r_bot, 2), (cx - 12.70, cy + 19.05))
        b.power("GND", cx - 12.70, cy + 19.05)

        b.place(
            r_hys,
            cx + 10.16,
            cy + 13.97,
            angle=270,
            ref_offset=(0.0, -2.54),
            val_offset=(0.0, 2.54),
            ref_justify="center",
            val_justify="center",
        )
        b.wire(
            b.pin(u_ref, 8),
            (cx + 13.97, in2_y),
            (cx + 13.97, cy + 13.97),
            b.pin(r_hys, 1),
        )
        b.wire(
            b.pin(r_hys, 2),
            (cx + 6.35, cy + 13.97),
            (cx + 6.35, cy + 8.89),
            (cx - 12.70, cy + 8.89),
        )

        b.wire((cx - 34.29, in2_y), b.pin(u_ref, 6))
        b.label(in2_lbl, cx - 34.29, in2_y, justify="left bottom")
        if pwr_flag_in2:
            b.pwr_flag(cx - 21.59, in2_y + 3.81)
            b.wire((cx - 21.59, in2_y), (cx - 21.59, in2_y + 3.81))

        b.place(
            c2_ref,
            cx - 19.05,
            cy + 12.70,
            ref_offset=(-2.54, -1.27),
            val_offset=(-2.54, 1.27),
            ref_justify="right",
            val_justify="right",
        )
        b.wire(b.pin(c2_ref, 1), (cx - 19.05, in2_y))
        b.wire(b.pin(c2_ref, 2), (cx - 19.05, cy + 19.05))
        b.power("GND", cx - 19.05, cy + 19.05)

        b.wire(b.pin(u_ref, 1), (cx, cy + 13.97))
        b.power("GND", cx, cy + 13.97)

        if out_lbl == "+5V":
            b.wire(b.pin(u_ref, 2), (cx + 12.70, in1_y), (cx + 12.70, in1_y - 2.54))
            b.power("+5V", cx + 12.70, in1_y - 2.54)
        else:
            b.wire(b.pin(u_ref, 2), (cx + 21.59, in1_y))
            b.label(out_lbl, cx + 21.59, in1_y, justify="right bottom")

    _place_mux_block(
        "U7",
        "R21",
        "R22",
        "R23",
        "C22",
        "C20",
        50.80,
        215.90,
        "LDO_5V",
        "VBUS_FUSED",
        "+5V_LOCAL",
        pwr_flag_in2=True,
    )
    _place_mux_block(
        "U9",
        "R24",
        "R25",
        "R26",
        "C32",
        "C33",
        109.22,
        215.90,
        "+5V_LOCAL",
        "+5V_STACK",
        "+5V",
        pwr_flag_in2=True,
    )

    # J3 STACK PWR jumper (+5V_LOCAL <-> +5V_STACK) at right of Mux #2
    b.place(
        "J3",
        146.05,
        215.90,
        ref_offset=(0.0, -5.08),
        val_offset=(0.0, 5.08),
        ref_justify="center",
        val_justify="center",
    )
    b.wire(b.pin("J3", 1), (128.27, 215.90))
    b.label("+5V_LOCAL", 128.27, 215.90, justify="left bottom")
    b.wire(b.pin("J3", 2), (128.27, 218.44))
    b.label("+5V_STACK", 128.27, 218.44, justify="left bottom")

    # Sub-row 3C (Y~254): +5V bulk caps & LED, U2 3.3V LDO, CJ431 clamp
    b.wire((22.86, 245.11), (45.72, 245.11))
    b.power("+5V", 22.86, 241.30)
    b.wire((22.86, 241.30), (22.86, 245.11))
    b.place(
        "C9",
        27.94,
        251.46,
        ref_offset=(-2.54, -1.27),
        val_offset=(-2.54, 1.27),
        ref_justify="right",
        val_justify="right",
    )
    b.wire(b.pin("C9", 1), (27.94, 245.11))
    b.wire(b.pin("C9", 2), (27.94, 257.81))
    b.place("C11", 34.29, 251.46, ref_offset=(2.54, -1.27), val_offset=(2.54, 1.27))
    b.wire(b.pin("C11", 1), (34.29, 245.11))
    b.wire(b.pin("C11", 2), (34.29, 257.81))
    b.wire((27.94, 257.81), (34.29, 257.81))
    b.wire((30.48, 257.81), (30.48, 261.62))
    b.power("GND", 30.48, 261.62)

    b.place("R12", 45.72, 250.19, ref_offset=(2.54, -1.27), val_offset=(2.54, 1.27))
    b.place(
        "D3", 45.72, 260.35, angle=90, ref_offset=(2.54, -1.27), val_offset=(2.54, 1.27)
    )
    b.wire(b.pin("R12", 1), (45.72, 245.11))
    b.wire(b.pin("R12", 2), b.pin("D3", 2))
    b.wire(b.pin("D3", 1), (45.72, 266.70))
    b.power("GND", 45.72, 266.70)

    # U2 MIC5504-3.3YM5 + C12 + D4/R14 + U6 CJ431 clamp
    b.place(
        "U2",
        72.39,
        251.46,
        ref_offset=(0.0, -10.16),
        val_offset=(0.0, -7.62),
        ref_justify="center",
        val_justify="center",
    )
    b.wire(b.pin("U2", 1), (57.15, 248.92), (57.15, 254.00), b.pin("U2", 3))
    b.wire((57.15, 248.92), (57.15, 243.84))
    b.power("+5V", 57.15, 243.84)
    b.wire(b.pin("U2", 2), (72.39, 264.16))
    b.power("GND", 72.39, 264.16)
    b.no_connect(b.pin("U2", 4))

    b.wire(b.pin("U2", 5), (140.97, 248.92))
    b.power("+3V3", 83.82, 246.38)
    b.wire((83.82, 246.38), (83.82, 248.92))

    b.place("C12", 95.25, 255.27, ref_offset=(1.27, -1.27), val_offset=(1.27, 1.27))
    b.wire(b.pin("C12", 1), (95.25, 248.92))
    b.wire(b.pin("C12", 2), (95.25, 262.89))
    b.power("GND", 95.25, 262.89)

    b.place("R14", 107.95, 254.00, ref_offset=(2.54, -1.27), val_offset=(2.54, 1.27))
    b.place(
        "D4",
        107.95,
        264.16,
        angle=90,
        ref_offset=(2.54, -1.27),
        val_offset=(2.54, 1.27),
    )
    b.wire(b.pin("R14", 1), (107.95, 248.92))
    b.wire(b.pin("R14", 2), b.pin("D4", 2))
    b.wire(b.pin("D4", 1), (107.95, 270.51))
    b.power("GND", 107.95, 270.51)

    b.place(
        "R18",
        125.73,
        259.08,
        ref_offset=(-2.54, -1.27),
        val_offset=(-2.54, 1.27),
        ref_justify="right",
        val_justify="right",
    )
    b.place(
        "R19",
        125.73,
        269.24,
        ref_offset=(-2.54, -1.27),
        val_offset=(-2.54, 1.27),
        ref_justify="right",
        val_justify="right",
    )
    b.place("R20", 140.97, 252.73, ref_offset=(2.54, -1.27), val_offset=(2.54, 1.27))
    b.place(
        "U6",
        140.97,
        262.89,
        angle=90,
        ref_offset=(3.81, -1.27),
        val_offset=(3.81, 1.27),
    )
    b.wire(b.pin("R20", 1), (140.97, 248.92))
    b.wire(b.pin("R20", 2), b.pin("U6", 2))
    b.wire(b.pin("R18", 1), (125.73, 255.27), (140.97, 255.27))
    b.wire(b.pin("R18", 2), b.pin("R19", 1))
    b.wire(b.pin("R19", 2), (125.73, 274.32))
    b.power("GND", 125.73, 274.32)
    b.wire(b.pin("U6", 3), (140.97, 274.32))
    b.power("GND", 140.97, 274.32)
    b.wire(b.pin("U6", 1), (133.35, 262.89), (133.35, 264.16), (125.73, 264.16))


def _place_mcu_zone(b: sb.SchematicBuilder) -> None:
    """Zone 4 (Top-Center): PY32F071R1BU6TR MCU core, decoupling, 24 MHz HSE."""
    b.section_box(
        "4. PY32F071R1BU6TR MCU CORE, 24 MHz HSE & DECOUPLING",
        154.94,
        15.24,
        294.64,
        190.50,
    )

    b.place(
        "U1",
        228.60,
        106.68,
        ref_offset=(-17.78, -55.88),
        val_offset=(-17.78, -58.42),
        ref_justify="right",
        val_justify="right",
    )

    # Top +5V decoupling bank (C1, C2, C17) + U1.32/64 + VCCA (U1.13)
    b.wire((186.69, 31.75), (226.06, 31.75))
    b.power("+5V", 223.52, 26.67)
    b.wire((223.52, 26.67), (223.52, 31.75))
    b.wire(b.pin("U1", 32), (220.98, 31.75))
    b.wire(b.pin("U1", 64), (226.06, 31.75))

    for ref, cx in (("C1", 186.69), ("C2", 198.12), ("C17", 209.55)):
        b.place(ref, cx, 38.10, ref_offset=(2.54, -1.27), val_offset=(2.54, 1.27))
        b.wire(b.pin(ref, 1), (cx, 31.75))
        b.wire(b.pin(ref, 2), (cx, 44.45))
    b.wire((186.69, 44.45), (209.55, 44.45))
    b.wire((186.69, 44.45), (186.69, 48.26))
    b.power("GND", 186.69, 48.26)

    b.wire(b.pin("U1", 13), (236.22, 41.91))
    b.label("VCCA", 236.22, 41.91, justify="left bottom")

    # Bottom GND bus (U1.12, U1.31, U1.63, U1.65) + PWR_FLAG
    for pnum in (12, 31, 63, 65):
        px, py = b.pin("U1", pnum)
        b.wire((px, py), (px, 168.91))
    b.wire((220.98, 168.91), (236.22, 168.91))
    b.wire((228.60, 168.91), (228.60, 173.99))
    b.power("GND", 228.60, 173.99, pwr_flag=True, pwr_flag_offset=(7.62, 0.0))

    # Y1 24 MHz HSE crystal (PF0=5, PF1=6) + C4, C5
    b.place(
        "Y1",
        187.96,
        68.58,
        angle=270,
        ref_offset=(3.81, -3.81),
        val_offset=(3.81, 3.81),
    )
    b.wire(b.pin("Y1", 1), b.pin("U1", 5))
    b.wire(b.pin("Y1", 3), b.pin("U1", 6))

    b.place(
        "C4",
        173.99,
        63.50,
        angle=180,
        ref_offset=(-2.54, -1.27),
        val_offset=(-2.54, 1.27),
        ref_justify="right",
        val_justify="right",
    )
    b.wire(b.pin("C4", 1), (173.99, 66.04), b.pin("Y1", 1))
    b.wire(b.pin("C4", 2), (173.99, 57.15))
    b.power("GND", 173.99, 57.15, angle=180)

    b.place(
        "C5",
        173.99,
        73.66,
        ref_offset=(-2.54, -1.27),
        val_offset=(-2.54, 1.27),
        ref_justify="right",
        val_justify="right",
    )
    b.wire(b.pin("C5", 1), (173.99, 71.12), b.pin("Y1", 3))
    b.wire(b.pin("C5", 2), (173.99, 77.47), (180.34, 77.47))
    b.wire(b.pin("Y1", 2), (180.34, 68.58), (180.34, 80.01))
    b.power("GND", 180.34, 80.01)

    # Left GPIO labels
    left_labels = (
        (7, "MCU_RST"),
        (60, "PF8_BOOT0"),
        (44, "PA11"),
        (45, "PA12"),
        (46, "SWDIO"),
        (49, "SWCLK"),
        (1, "LED_STATUS"),
        (2, "TO"),
        (3, "TI"),
        (4, "#HI"),
        (8, "FLZ"),
        (9, "FLN"),
        (10, "FLC"),
        (11, "CI"),
        (14, "CO"),
        (15, "CEME"),
        (16, "TR"),
        (17, "#IC"),
        (18, "EC"),
        (19, "ES"),
        (20, "#EO"),
        (21, "HI"),
        (22, "MI"),
        (23, "RI"),
        (24, "#RO"),
        (25, "#AI"),
        (27, "#AO"),
        (55, "#BI"),
        (56, "#BO"),
    )
    for pnum, lname in left_labels:
        px, py = b.pin("U1", pnum)
        end_x = 193.04 if pnum in (7, 60, 44, 45, 46, 49, 1) else 187.96
        b.wire((px, py), (end_x, py))
        b.label(lname, end_x, py, justify="left bottom")

    # Unused PB5, PB6, PB7, PB9 -> NC (PB8 drives MCU_LED_NOE)
    for pnum in (57, 58, 59, 62):
        b.no_connect(b.pin("U1", pnum))

    # Right GPIO labels
    right_labels = (
        (26, "MCU_UART_RX"),
        (28, "MCU_UART_TX"),
        (29, "SPI_CS_ADD"),
        (30, "MCP_NRST"),
        (33, "SPI_CS_AB"),
        (34, "SPI2_SCK"),
        (35, "SPI2_MISO"),
        (36, "SPI2_MOSI"),
        (47, "BUS0"),
        (43, "BUS1"),
        (42, "BUS2"),
        (41, "BUS3"),
        (40, "BUS4"),
        (39, "BUS5"),
        (38, "BUS6"),
        (37, "BUS7"),
        (48, "CLK_OUT"),
        (50, "CLK"),
        (51, "RX"),
        (52, "TX"),
        (53, "MCU_SYSRST"),
        (54, "MANUAL_CLK"),
        (61, "MCU_LED_NOE"),
    )
    for pnum, lname in right_labels:
        px, py = b.pin("U1", pnum)
        b.wire((px, py), (269.24, py))
        b.label(lname, 269.24, py, justify="right bottom")


def _place_expanders_zone(b: sb.SchematicBuilder) -> None:
    """Zone 5 (Top-Right): Dual MCP23S17T-E/SS SPI expanders (U10 A/B, U11 ADD0-15)."""
    b.section_box(
        "5. SPI I/O EXPANDERS (U10: A0-7/B0-7, U11: ADD0-15)",
        297.18,
        15.24,
        403.86,
        139.70,
    )

    # Pull-ups on SPI_CS_AB (R30), SPI_CS_ADD (R31), MCP_NRST (R32)
    for r_ref, rx, lname in (
        ("R30", 309.88, "SPI_CS_AB"),
        ("R31", 327.66, "SPI_CS_ADD"),
        ("R32", 345.44, "MCP_NRST"),
    ):
        b.place(r_ref, rx, 33.02, ref_offset=(2.54, -1.27), val_offset=(2.54, 1.27))
        b.wire(b.pin(r_ref, 1), (rx, 26.67))
        b.power("+5V", rx, 26.67)
        b.wire(b.pin(r_ref, 2), (rx, 39.37), (rx + 12.70, 39.37))
        b.label(lname, rx + 12.70, 39.37, justify="right bottom")

    def _place_mcp(
        u_ref: str,
        c_ref: str,
        cx: float,
        cy: float,
        cs_lbl: str,
        addr_a0_5v: bool,
        gpa_prefix: str,
        gpa_start: int,
        gpb_prefix: str,
        gpb_start: int,
    ) -> None:
        b.place(
            u_ref,
            cx,
            cy,
            ref_offset=(2.54, -27.94),
            val_offset=(2.54, -25.40),
            ref_justify="left",
            val_justify="left",
        )
        # Power & decoupling
        b.wire(b.pin(u_ref, 9), (cx, cy - 44.45))
        b.power("+5V", cx, cy - 44.45)
        b.place(
            c_ref,
            cx - 10.16,
            cy - 40.64,
            ref_offset=(-2.54, -1.27),
            val_offset=(-2.54, 1.27),
            ref_justify="right",
            val_justify="right",
        )
        b.wire(
            b.pin(c_ref, 1),
            (cx - 10.16, cy - 44.45),
            (cx, cy - 44.45),
        )
        b.wire(b.pin(c_ref, 2), (cx - 10.16, cy - 34.29))
        b.power("GND", cx - 10.16, cy - 34.29)

        # VSS (10) & address pins A0 (15), A1 (16), A2 (17)
        b.wire(b.pin(u_ref, 10), (cx, cy + 31.75))
        b.power("GND", cx, cy + 31.75)

        b.wire(b.pin(u_ref, 16), (cx - 17.78, cy + 17.78), (cx - 17.78, cy + 20.32))
        b.wire(b.pin(u_ref, 17), (cx - 17.78, cy + 20.32))
        b.wire((cx - 17.78, cy + 20.32), (cx - 17.78, cy + 24.13))
        b.power("GND", cx - 17.78, cy + 24.13)

        if addr_a0_5v:
            b.wire(b.pin(u_ref, 15), (cx - 21.59, cy + 15.24), (cx - 21.59, cy + 10.16))
            b.power("+5V", cx - 21.59, cy + 10.16)
        else:
            b.wire(b.pin(u_ref, 15), (cx - 17.78, cy + 15.24), (cx - 17.78, cy + 17.78))

        # SPI & control pins
        for pnum, lname in (
            (11, cs_lbl),
            (12, "SPI2_SCK"),
            (13, "SPI2_MOSI"),
            (14, "SPI2_MISO"),
            (18, "MCP_NRST"),
        ):
            px, py = b.pin(u_ref, pnum)
            b.wire((px, py), (px - 12.70, py))
            b.label(lname, px - 12.70, py, justify="left bottom")
        b.no_connect(b.pin(u_ref, 19))
        b.no_connect(b.pin(u_ref, 20))

        # Port A (21..28) & Port B (1..8)
        for i in range(8):
            px, py = b.pin(u_ref, 21 + i)
            b.wire((px, py), (px + 7.62, py))
            b.label(
                f"{gpa_prefix}{gpa_start + i}", px + 7.62, py, justify="right bottom"
            )
            px, py = b.pin(u_ref, 1 + i)
            b.wire((px, py), (px + 7.62, py))
            b.label(
                f"{gpb_prefix}{gpb_start + i}", px + 7.62, py, justify="right bottom"
            )

    _place_mcp("U10", "C34", 325.12, 92.71, "SPI_CS_AB", False, "A", 0, "B", 0)
    _place_mcp("U11", "C35", 378.46, 92.71, "SPI_CS_ADD", True, "ADD", 0, "ADD", 8)


def _place_bravo_bus_zone(b: sb.SchematicBuilder) -> None:
    """Zone 6 (Mid-Right, above title block): Bravo 80-pin stacking headers H701/H702."""
    b.section_box(
        "6. BRAVO 80-PIN STACKING HEADERS (H701 LH, H702 RH)",
        297.18,
        142.24,
        403.86,
        243.84,
    )

    b.place(
        "H701",
        321.31,
        193.04,
        ref_offset=(-5.08, -26.67),
        val_offset=(5.08, -26.67),
        ref_justify="left",
        val_justify="right",
    )
    b.place(
        "H702",
        375.92,
        193.04,
        ref_offset=(-5.08, -26.67),
        val_offset=(5.08, -26.67),
        ref_justify="left",
        val_justify="right",
    )

    h701_odd = (
        (1, "GND"),
        (3, "TO"),
        (5, "TI"),
        (7, "#HI"),
        (9, "CI"),
        (11, "CO"),
        (13, "CEME"),
        (15, "TR"),
        (17, "#IC"),
        (19, "EC"),
        (21, "ES"),
        (23, "#EO"),
        (25, "HI"),
        (27, "MI"),
        (29, "RI"),
        (31, "#RO"),
        (33, "#AI"),
        (35, "#AO"),
        (37, "#BI"),
        (39, "#BO"),
    )
    h701_even = (
        (2, "+5V_STACK"),
        (4, "FLZ"),
        (6, "FLN"),
        (8, "FLC"),
        *[(10 + 2 * i, f"ADD{i}") for i in range(16)],
    )
    for pnum, lname in h701_odd:
        px, py = b.pin("H701", pnum)
        if lname == "GND":
            b.wire((px, py), (px - 6.35, py), (px - 6.35, py - 2.54))
            b.power("GND", px - 6.35, py - 2.54, angle=180)
        else:
            b.wire((px, py), (px - 7.62, py))
            b.label(lname, px - 7.62, py, justify="left bottom")
    for pnum, lname in h701_even:
        px, py = b.pin("H701", pnum)
        stub = 13.97 if lname == "+5V_STACK" else 7.62
        b.wire((px, py), (px + stub, py))
        b.label(lname, px + stub, py, justify="right bottom")

    h702_odd = (
        *[(1 + 2 * i, f"BUS{i}") for i in range(8)],
        (21, "LED_NOE"),
        (33, "CLK"),
        (35, "RX"),
        (37, "TX"),
        (39, "#RST"),
    )
    h702_even = (
        *[(2 + 2 * i, f"A{i}") for i in range(8)],
        *[(26 + 2 * i, f"B{i}") for i in range(8)],
    )
    for pnum, lname in h702_odd:
        px, py = b.pin("H702", pnum)
        b.wire((px, py), (px - 7.62, py))
        b.label(lname, px - 7.62, py, justify="left bottom")
    for pnum, lname in h702_even:
        px, py = b.pin("H702", pnum)
        b.wire((px, py), (px + 7.62, py))
        b.label(lname, px + 7.62, py, justify="right bottom")
    for pnum in (17, 18, 19, 20, 22, 23, 24, 25, 27, 29, 31):
        b.no_connect(b.pin("H702", pnum))

    # Mechanical mounting holes & optical fiducials along bottom of Zone 6
    for idx, fx in enumerate((304.80, 317.50, 330.20, 342.90), start=1):
        b.place(
            f"MH{idx}",
            fx,
            234.95,
            ref_offset=(0.0, -3.81),
            val_offset=(0.0, 3.81),
            ref_justify="center",
            val_justify="center",
            val_size=1.016,
        )
    for idx, fx in enumerate((358.14, 370.84, 383.54, 396.24), start=1):
        b.place(
            f"FID{idx}",
            fx,
            234.95,
            ref_offset=(0.0, -3.81),
            val_offset=(0.0, 3.81),
            ref_justify="center",
            val_justify="center",
            val_size=1.016,
        )


def _place_user_io_and_tp_zone(b: sb.SchematicBuilder) -> None:
    """Zone 7 (Bottom-Center): SWD, switches, guard resistors, status LED, test points."""
    b.section_box(
        "7. SWD, USER CONTROLS, GUARD RESISTORS, STATUS LED & TEST POINTS",
        154.94,
        193.04,
        294.64,
        281.94,
    )

    # J1 SWD header
    b.place(
        "J1",
        170.18,
        213.36,
        angle=180,
        ref_offset=(-1.27, -7.62),
        val_offset=(5.08, -7.62),
        ref_justify="right",
        val_justify="left",
    )
    b.wire(b.pin("J1", 4), (182.88, 208.28), (182.88, 203.20))
    b.power("+5V", 182.88, 203.20)
    b.wire(b.pin("J1", 3), (190.50, 210.82))
    b.label("SWDIO", 190.50, 210.82, justify="right bottom")
    b.wire(b.pin("J1", 2), (190.50, 213.36))
    b.label("SWCLK", 190.50, 213.36, justify="right bottom")
    b.wire(b.pin("J1", 1), (182.88, 215.90), (182.88, 220.98))
    b.power("GND", 182.88, 220.98)

    # SW3 BOOT + BOOT0 R4/R15
    b.place(
        "SW3",
        172.72,
        238.76,
        ref_offset=(0.0, -5.08),
        val_offset=(0.0, 2.54),
        ref_justify="center",
        val_justify="center",
    )
    b.wire(b.pin("SW3", 1), (160.02, 238.76), (160.02, 233.68))
    b.power("+5V", 160.02, 233.68)
    b.place(
        "R15",
        160.02,
        255.27,
        ref_offset=(2.54, -1.27),
        val_offset=(2.54, 1.27),
    )
    b.place(
        "R4",
        175.26,
        251.46,
        angle=270,
        ref_offset=(0.0, -2.54),
        val_offset=(0.0, 2.54),
        ref_justify="center",
        val_justify="center",
    )
    b.wire(
        b.pin("SW3", 2),
        (177.80, 245.11),
        (162.56, 245.11),
        (162.56, 251.46),
        b.pin("R4", 2),
    )
    b.wire((162.56, 251.46), (160.02, 251.46), b.pin("R15", 1))
    b.wire(b.pin("R15", 2), (160.02, 261.62))
    b.power("GND", 160.02, 261.62)
    b.wire(b.pin("R4", 1), (190.50, 251.46))
    b.label("PF8_BOOT0", 190.50, 251.46, justify="right bottom")

    # SW2 MCU Reset + R13/C16
    b.place("R13", 214.63, 207.01, ref_offset=(2.54, -1.27), val_offset=(2.54, 1.27))
    b.wire(b.pin("R13", 1), (214.63, 200.66))
    b.power("+5V", 214.63, 200.66)
    b.wire(b.pin("R13", 2), (214.63, 213.36), (231.14, 213.36))
    b.label("MCU_RST", 231.14, 213.36, justify="right bottom")
    b.place(
        "SW2",
        209.55,
        220.98,
        ref_offset=(0.0, -5.08),
        val_offset=(0.0, 2.54),
        ref_justify="center",
        val_justify="center",
    )
    b.wire(b.pin("SW2", 2), (214.63, 213.36))
    b.place("C16", 224.79, 220.98, ref_offset=(2.54, -1.27), val_offset=(2.54, 1.27))
    b.wire(b.pin("C16", 1), (224.79, 213.36))
    b.wire(b.pin("SW2", 1), (204.47, 228.60), (224.79, 228.60), b.pin("C16", 2))
    b.wire((224.79, 228.60), (224.79, 231.14))
    b.power("GND", 224.79, 231.14)

    # SW701 Manual Clock (active-HIGH) + R701 10k PD + C36 100nF
    b.place(
        "SW701",
        212.09,
        243.84,
        ref_offset=(0.0, -5.08),
        val_offset=(0.0, 2.54),
        ref_justify="center",
        val_justify="center",
    )
    b.wire(b.pin("SW701", 1), (203.20, 243.84), (203.20, 238.76))
    b.power("+5V", 203.20, 238.76)
    b.wire(b.pin("SW701", 2), (233.68, 243.84))
    b.label("MANUAL_CLK", 233.68, 243.84, justify="right bottom")
    b.place(
        "R701",
        219.71,
        252.73,
        ref_offset=(-2.54, -1.27),
        val_offset=(-2.54, 1.27),
        ref_justify="right",
        val_justify="right",
    )
    b.place("C36", 229.87, 252.73, ref_offset=(2.54, -1.27), val_offset=(2.54, 1.27))
    b.wire(b.pin("R701", 1), (219.71, 243.84))
    b.wire(b.pin("C36", 1), (229.87, 243.84))
    b.wire(b.pin("R701", 2), (219.71, 260.35), (229.87, 260.35), b.pin("C36", 2))
    b.wire((224.79, 260.35), (224.79, 262.89))
    b.power("GND", 224.79, 262.89)

    # SW703 System Reset (#RST) + R702 (4k7 PU) + R34 (220R guard)
    b.place("R702", 264.16, 205.74, ref_offset=(2.54, -1.27), val_offset=(2.54, 1.27))
    b.wire(b.pin("R702", 1), (264.16, 199.39))
    b.power("+5V", 264.16, 199.39)
    b.wire(b.pin("R702", 2), (264.16, 212.09), (284.48, 212.09))
    b.label("#RST", 284.48, 212.09, justify="right bottom")
    b.place(
        "SW703",
        259.08,
        219.71,
        ref_offset=(0.0, -5.08),
        val_offset=(0.0, 2.54),
        ref_justify="center",
        val_justify="center",
    )
    b.wire(b.pin("SW703", 2), (264.16, 212.09))
    b.wire(b.pin("SW703", 1), (254.00, 224.79))
    b.power("GND", 254.00, 224.79)

    b.place(
        "R34",
        252.73,
        212.09,
        angle=90,
        ref_offset=(0.0, -2.54),
        val_offset=(0.0, 2.54),
        ref_justify="center",
        val_justify="center",
    )
    b.wire(b.pin("R34", 2), (264.16, 212.09))
    b.wire(b.pin("R34", 1), (234.95, 212.09))
    b.label("MCU_SYSRST", 234.95, 212.09, justify="left bottom")

    # R33 (330R CLK_OUT guard)
    b.place(
        "R33",
        257.81,
        236.22,
        angle=90,
        ref_offset=(0.0, -2.54),
        val_offset=(0.0, 2.54),
        ref_justify="center",
        val_justify="center",
    )
    b.wire(b.pin("R33", 1), (242.57, 236.22))
    b.label("CLK_OUT", 242.57, 236.22, justify="left bottom")
    b.wire(b.pin("R33", 2), (273.05, 236.22))
    b.label("CLK", 273.05, 236.22, justify="right bottom")

    # R35 (220R LED_NOE PWM guard: MCU_LED_NOE -> R35 -> LED_NOE on RH.21)
    b.place(
        "R35",
        252.73,
        250.19,
        angle=90,
        ref_offset=(0.0, -2.54),
        val_offset=(0.0, 2.54),
        ref_justify="center",
        val_justify="center",
    )
    b.wire(b.pin("R35", 1), (238.76, 250.19))
    b.label("MCU_LED_NOE", 238.76, 250.19, justify="left bottom")
    b.wire(b.pin("R35", 2), (264.16, 250.19))
    b.label("LED_NOE", 264.16, 250.19, justify="right bottom")

    # Status LED D2 + R9 (LED_STATUS)
    b.place("R9", 273.05, 248.92, ref_offset=(2.54, -1.27), val_offset=(2.54, 1.27))
    b.place(
        "D2",
        273.05,
        259.08,
        angle=90,
        ref_offset=(2.54, -1.27),
        val_offset=(2.54, 1.27),
    )
    b.wire(b.pin("R9", 1), (273.05, 243.84))
    b.power("+5V", 273.05, 243.84)
    b.wire(b.pin("R9", 2), b.pin("D2", 2))
    b.wire(b.pin("D2", 1), (273.05, 267.97), (288.29, 267.97))
    b.label("LED_STATUS", 288.29, 267.97, justify="right bottom")

    # DNP Test Points TP1..TP6 along bottom row
    tp_specs = (
        ("TP1", 165.10, "VBUS", False),
        ("TP2", 182.88, "LDO_5V", False),
        ("TP3", 200.66, "GND", True),
        ("TP4", 218.44, "VCCA", False),
        ("TP5", 236.22, "+5V_STACK", False),
        ("TP6", 254.00, "+5V", False),
    )
    for ref, tx, lname, is_gnd in tp_specs:
        b.place(
            ref,
            tx,
            274.32,
            ref_offset=(0.0, -6.35),
            val_offset=(0.0, -4.32),
            ref_justify="center",
            val_justify="center",
        )
        if is_gnd:
            b.wire(b.pin(ref, 1), (tx, 276.86))
            b.power("GND", tx, 276.86)
        elif lname in ("VBUS", "+5V"):
            b.wire(b.pin(ref, 1), (tx, 276.86), (tx + 7.62, 276.86))
            b.power(lname, tx + 7.62, 276.86)
        else:
            b.wire(b.pin(ref, 1), (tx, 276.86), (tx + 12.70, 276.86))
            b.label(lname, tx + 12.70, 276.86, justify="right bottom")


def export_schematic_pdf(
    sch_path: Path,
    pdf_path: Path | None = None,
    *,
    kicad_cli: str | Path | None = None,
) -> Path:
    """Export a `.kicad_sch` file to PDF using `kicad-cli`."""
    sch = Path(sch_path).resolve()
    out_pdf = Path(pdf_path).resolve() if pdf_path else sch.with_suffix(".pdf")
    cli = Path(kicad_cli) if kicad_cli else sb._default_kicad_cli()
    env = os.environ.copy()
    env.setdefault("XDG_DATA_HOME", "/tmp/xdg_data")

    res = subprocess.run(
        [str(cli), "sch", "export", "pdf", "-o", str(out_pdf), str(sch)],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    if res.returncode != 0:
        raise RuntimeError(
            f"kicad-cli sch export pdf failed (rc={res.returncode}): {res.stderr}"
        )
    return out_pdf


def generate_m7_schematic(
    output_path: Path | None = None,
    parts_meta: dict[str, sb.PartMetadata] | None = None,
    net_path: Path = _DEFAULT_NET_PATH,
    *,
    export_pdf: bool = True,
) -> Path:
    """Build and write `bravo_m7.kicad_sch` (and optionally `.pdf`) on A3 paper."""
    out_sch = Path(output_path) if output_path else _DEFAULT_SCH_PATH
    meta = dict(
        parts_meta
        if parts_meta is not None
        else sb.load_netlist_parts_metadata(net_path)
    )

    for req in ("U1", "U4", "U8", "U7", "U9", "U10", "U11", "H701", "H702"):
        if req not in meta:
            raise KeyError(f"Expected {req} in Bravo M7 parts metadata")

    meta["U1"].lib_id = _PY32_LIB_ID
    meta["U4"].lib_id = _SL21A_LIB_ID
    meta["U8"].lib_id = _CH340N_LIB_ID
    meta["U7"].lib_id = _TPS2116_LIB_ID
    meta["U9"].lib_id = _TPS2116_LIB_ID
    meta["U10"].lib_id = _MCP23S17_LIB_ID
    meta["U11"].lib_id = _MCP23S17_LIB_ID

    b = sb.SchematicBuilder(
        project_name="",
        parts_meta=meta,
        paper="A3",
        title="Bravo M7 Controller Rebuild",
        date="2026-12-10",
        rev="1.0",
        company="Bravo Project",
        comments={
            1: "MCU: PY32F071R1BU6TR (QFN-64+EP) + 2x MCP23S17T-E/SS (5V Native)",
            2: "USB-C -> SL2.1A Hub -> PY32 USB-HID + CH340N UART; Dual TPS2116DRLR Power Mux",
        },
    )
    b._lib_symbols[_PY32_LIB_ID] = _build_py32f071_r1_symbol()
    b._lib_symbols[_SL21A_LIB_ID] = _build_sl21a_symbol()
    b._lib_symbols[_CH340N_LIB_ID] = _build_ch340n_symbol()
    b._lib_symbols[_TPS2116_LIB_ID] = _build_tps2116_symbol(b.symbol_dir)
    b._lib_symbols[_MCP23S17_LIB_ID] = _build_mcp23s17_symbol(b.symbol_dir)

    _place_usb_hub_zone(b)
    _place_uart_bridge_zone(b)
    _place_power_zone(b)
    _place_mcu_zone(b)
    _place_expanders_zone(b)
    _place_bravo_bus_zone(b)
    _place_user_io_and_tp_zone(b)

    written = b.write(out_sch)
    if export_pdf:
        export_schematic_pdf(written)
    return written


def main() -> int:
    """Generate and verify `bravo_m7.kicad_sch` against `bravo_m7.net`."""
    os.environ.setdefault("XDG_DATA_HOME", "/tmp/xdg_data")
    sch_path = generate_m7_schematic()
    sb.verify_schematic(sch_path, _DEFAULT_NET_PATH)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
