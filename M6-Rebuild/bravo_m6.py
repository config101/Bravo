#!/usr/bin/env python3
"""Bravo M6 SMD LED Board Replacement circuit definition in SKiDL.

Pure hardware-buffered, single-sided F.Cu SMD drop-in replacement for the
stock Bravo V1.0 M6 LED Board (`Bravo V1.0 - M6 V1.1`):
- 139.70 x 91.44 mm Bravo stack envelope, 4x M3 mounting holes (MH1-MH4),
  4x optical fiducials (FID1-FID4), and full 80-pin stacking bus (H601 LH,
  H602 RH) with 1.00 mm drills.
- 8x TI SN74AHCT541PWR (TSSOP-20) octal flow-through buffers (U1-U8) with
  8x 100 nF 0603 decoupling caps (C1-C8) and 2x 47 uF 1206 bulk caps (C9-C10).
- 64x 0805 LEDs (D1-D64) paired with 64x 0603 series resistors (R1-R64):
  - 53 Active-HIGH (Source): Y -> R -> LED(A->K) -> GND
  - 10 Active-LOW / UART Activity (Sink): +5V -> R -> LED(A->K) -> Y
  - 1 Direct Always-ON (+5V White LED D64): +5V -> R54 -> D64(A->K) -> GND
- Buffer output enables: /OE1 (pin 1) on U1-U8 driven by shared LED_NOE net
  routed to H602.21 (RH.21) with R65 (10 kOhm 0603 pull-down to GND, default
  100% ON); /OE2 (pin 19) tied directly to GND.
- 147 populated F.Cu SMD placements (10 unique LCSC parts, 8 Basic / 2 Extended).
"""

import builtins
import csv
import os
import re
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)
os.environ.setdefault("XDG_DATA_HOME", "/tmp/xdg_data")
os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl_config")
if os.path.isdir("/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols"):
    _sym_dir = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols"
    os.environ.setdefault("KICAD_SYMBOL_DIR", _sym_dir)
    for _ver in (6, 7, 8, 9, 10):
        os.environ.setdefault(f"KICAD{_ver}_SYMBOL_DIR", _sym_dir)
if os.path.isdir("/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"):
    os.environ.setdefault(
        "KICAD10_FOOTPRINT_DIR",
        "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints",
    )

from skidl import (
    ERC,
    POWER,
    TEMPLATE,
    Net,
    NetClass,
    Part,
    erc_assert,
    generate_netlist,
    generate_xml,
)

# 80-pin Bravo stacking bus pinout (LH = H601, RH = H602).
# Values are net names or None for NC.
LH_PIN_MAP: dict[int, str | None] = {
    1: "GND",
    2: "+5V",
    3: None,  # TO (unmonitored)
    4: "FLZ",
    5: None,  # TI (unmonitored)
    6: "FLN",
    7: None,  # #HI (unmonitored, redundant with HI)
    8: "FLC",
    9: "CI",
    10: "ADD0",
    11: "CO",
    12: "ADD1",
    13: "CEME",
    14: "ADD2",
    15: "TR",
    16: "ADD3",
    17: "#IC",
    18: "ADD4",
    19: "EC",
    20: "ADD5",
    21: "ES",
    22: "ADD6",
    23: "#EO",
    24: "ADD7",
    25: "HI",
    26: "ADD8",
    27: "MI",
    28: "ADD9",
    29: "RI",
    30: "ADD10",
    31: "#RO",
    32: "ADD11",
    33: "#AI",
    34: "ADD12",
    35: "#AO",
    36: "ADD13",
    37: "#BI",
    38: "ADD14",
    39: "#BO",
    40: "ADD15",
}

RH_PIN_MAP: dict[int, str | None] = {
    1: "BUS0",
    2: "A0",
    3: "BUS1",
    4: "A1",
    5: "BUS2",
    6: "A2",
    7: "BUS3",
    8: "A3",
    9: "BUS4",
    10: "A4",
    11: "BUS5",
    12: "A5",
    13: "BUS6",
    14: "A6",
    15: "BUS7",
    16: "A7",
    17: None,
    18: None,
    19: None,
    20: None,
    21: "LED_NOE",
    22: None,
    23: None,
    24: None,
    25: None,
    26: "B0",
    27: None,
    28: "B1",
    29: None,
    30: "B2",
    31: None,  # #INH (unmonitored)
    32: "B3",
    33: "CLK",
    34: "B4",
    35: "RX",
    36: "B5",
    37: "TX",
    38: "B6",
    39: "#RST",
    40: "B7",
}

# Exact U1-U8 channel assignments: A1..A8 (pins 2..9) -> Y1..Y8 (pins 18..11).
# None on U8 channel 5 (pin 6 / pin 14) marks the grounded spare channel.
BUFFER_CHANNELS: dict[str, tuple[str | None, ...]] = {
    "U1": ("ADD0", "ADD1", "ADD2", "ADD3", "ADD4", "ADD5", "ADD6", "ADD7"),
    "U3": ("ADD8", "ADD9", "ADD10", "ADD11", "ADD12", "ADD13", "ADD14", "ADD15"),
    "U5": ("CI", "CO", "CEME", "TR", "#IC", "EC", "ES", "#EO"),
    "U7": ("HI", "MI", "RI", "#RO", "#AI", "#AO", "#BI", "#BO"),
    "U2": ("A7", "A6", "A5", "A4", "A3", "A2", "A1", "A0"),
    "U4": ("BUS7", "BUS6", "BUS5", "BUS4", "BUS3", "BUS2", "BUS1", "BUS0"),
    "U6": ("B7", "B6", "B5", "B4", "B3", "B2", "B1", "B0"),
    "U8": ("#RST", "TX", "RX", "CLK", None, "FLC", "FLN", "FLZ"),
}

# 64 LEDs (D1-D64) paired with 64 series resistors (R1-R64).
# Tuple: (led_ref, res_ref, signal, color, mode)
#   color: "Red", "Green", "Yellow", "Blue", "White"
#   mode:  "source" (Y -> R -> LED -> GND),
#          "sink"   (+5V -> R -> LED -> Y),
#          "direct" (+5V -> R -> LED -> GND)
LED_SPECS: tuple[tuple[str, str, str, str, str], ...] = (
    # D1-D18: 18x Red (C84256), paired with R1-R18 (2.2k, C4190)
    ("D1", "R1", "A7", "Red", "source"),
    ("D2", "R2", "A6", "Red", "source"),
    ("D3", "R3", "A5", "Red", "source"),
    ("D4", "R4", "A4", "Red", "source"),
    ("D5", "R5", "A3", "Red", "source"),
    ("D6", "R6", "A2", "Red", "source"),
    ("D7", "R7", "A1", "Red", "source"),
    ("D8", "R8", "A0", "Red", "source"),
    ("D9", "R9", "B7", "Red", "source"),
    ("D10", "R10", "B6", "Red", "source"),
    ("D11", "R11", "B5", "Red", "source"),
    ("D12", "R12", "B4", "Red", "source"),
    ("D13", "R13", "B3", "Red", "source"),
    ("D14", "R14", "B2", "Red", "source"),
    ("D15", "R15", "B1", "Red", "source"),
    ("D16", "R16", "B0", "Red", "source"),
    ("D17", "R17", "FLN", "Red", "source"),
    ("D18", "R18", "#RST", "Red", "sink"),
    # D19-D28: 10x Emerald Green (C2297), paired with R55-R64 (10k, C25804)
    ("D19", "R55", "BUS7", "Green", "source"),
    ("D20", "R56", "BUS6", "Green", "source"),
    ("D21", "R57", "BUS5", "Green", "source"),
    ("D22", "R58", "BUS4", "Green", "source"),
    ("D23", "R59", "BUS3", "Green", "source"),
    ("D24", "R60", "BUS2", "Green", "source"),
    ("D25", "R61", "BUS1", "Green", "source"),
    ("D26", "R62", "BUS0", "Green", "source"),
    ("D27", "R63", "FLC", "Green", "source"),
    ("D28", "R64", "RX", "Green", "sink"),
    # D29-D46: 18x Yellow (C2296), paired with R19-R36 (2.2k, C4190)
    ("D29", "R19", "ADD15", "Yellow", "source"),
    ("D30", "R20", "ADD14", "Yellow", "source"),
    ("D31", "R21", "ADD13", "Yellow", "source"),
    ("D32", "R22", "ADD12", "Yellow", "source"),
    ("D33", "R23", "ADD11", "Yellow", "source"),
    ("D34", "R24", "ADD10", "Yellow", "source"),
    ("D35", "R25", "ADD9", "Yellow", "source"),
    ("D36", "R26", "ADD8", "Yellow", "source"),
    ("D37", "R27", "ADD7", "Yellow", "source"),
    ("D38", "R28", "ADD6", "Yellow", "source"),
    ("D39", "R29", "ADD5", "Yellow", "source"),
    ("D40", "R30", "ADD4", "Yellow", "source"),
    ("D41", "R31", "ADD3", "Yellow", "source"),
    ("D42", "R32", "ADD2", "Yellow", "source"),
    ("D43", "R33", "ADD1", "Yellow", "source"),
    ("D44", "R34", "ADD0", "Yellow", "source"),
    ("D45", "R35", "FLZ", "Yellow", "source"),
    ("D46", "R36", "TX", "Yellow", "sink"),
    # D47-D63: 17x Blue (C965817), paired with R37-R53 (2.2k, C4190)
    ("D47", "R37", "CLK", "Blue", "source"),
    ("D48", "R38", "CI", "Blue", "source"),
    ("D49", "R39", "CO", "Blue", "source"),
    ("D50", "R40", "CEME", "Blue", "source"),
    ("D51", "R41", "TR", "Blue", "source"),
    ("D52", "R42", "EC", "Blue", "source"),
    ("D53", "R43", "ES", "Blue", "source"),
    ("D54", "R44", "HI", "Blue", "source"),
    ("D55", "R45", "MI", "Blue", "source"),
    ("D56", "R46", "RI", "Blue", "source"),
    ("D57", "R47", "#IC", "Blue", "sink"),
    ("D58", "R48", "#EO", "Blue", "sink"),
    ("D59", "R49", "#RO", "Blue", "sink"),
    ("D60", "R50", "#AI", "Blue", "sink"),
    ("D61", "R51", "#AO", "Blue", "sink"),
    ("D62", "R52", "#BI", "Blue", "sink"),
    ("D63", "R53", "#BO", "Blue", "sink"),
    # D64: 1x White (C34499), paired with R54 (2.2k, C4190)
    ("D64", "R54", "+5V", "White", "direct"),
)

LED_CATALOG: dict[str, tuple[str, str, str, str]] = {
    # color -> (value, lcsc, mpn, jlc_class)
    "Red": ("LED_Red", "C84256", "NCD0805R1", "Basic"),
    "Green": ("LED_Green", "C2297", "KT-0805G", "Basic"),
    "Yellow": ("LED_Yellow", "C2296", "KT-0805Y", "Basic"),
    "Blue": ("LED_Blue", "C965817", "XL-2012UBC", "Extended"),
    "White": ("LED_White", "C34499", "KT-0805W", "Basic"),
}


def set_meta(
    part,
    *,
    mpn="",
    lcsc="",
    jlc_class="",
    silkscreen="",
    notes="",
    datasheet="",
    dnp=False,
    exclude_from_bom=False,
    exclude_from_pos=False,
):
    """Assign catalog, silkscreen, and assembly flags onto a SKiDL part."""
    if mpn:
        part.fields["MPN"] = mpn
    if lcsc:
        part.fields["LCSC"] = lcsc
    if jlc_class:
        part.fields["JLCPCB_Class"] = jlc_class
    if silkscreen:
        part.fields["Silkscreen"] = silkscreen
    if notes:
        part.fields["Notes"] = notes
    if datasheet:
        part.datasheet = datasheet

    if dnp:
        part.dnp = True
        part.exclude_from_bom = True
        part.exclude_from_pos_files = True
    else:
        if exclude_from_bom:
            part.exclude_from_bom = True
        if exclude_from_pos:
            part.exclude_from_pos_files = True
    return part


def _natural_ref_key(ref: str) -> tuple[tuple[int, int | str], ...]:
    """Sort designators naturally (e.g., R1, R2, R10 instead of R1, R10, R2)."""
    return tuple(
        (0, int(tok)) if tok.isdigit() else (1, tok)
        for tok in re.split(r"(\d+)", ref.strip())
        if tok
    )


def _sanitized_net(sig: str) -> str:
    """Convert signal name (possibly starting with '#') to a clean suffix."""
    return sig.replace("#", "N_").replace("+", "P_")


def generate_jlcpcb_bom(file_="jlcpcb_bom.csv", include_tht=False):
    """Export grouped JLCPCB PCBA BOM CSV (Comment,Designator,Footprint,LCSC Part #)."""
    groups: dict[tuple[str, str, str], list[str]] = {}
    for part in builtins.default_circuit.parts:
        lcsc = part.fields.get("LCSC", "")
        jlc_class = part.fields.get("JLCPCB_Class", "")
        if (
            not lcsc
            or getattr(part, "dnp", False)
            or getattr(part, "exclude_from_bom", False)
        ):
            continue
        if not include_tht and "THT" in jlc_class:
            continue

        comment = part.value_to_str()
        footprint = getattr(part, "footprint", "").split(":")[-1]
        key = (comment, footprint, lcsc)
        groups.setdefault(key, []).append(part.ref)

    with open(file_, "w", newline="", encoding="utf-8") as csvfile:
        writer = csv.writer(csvfile, lineterminator="\n")
        writer.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for (comment, footprint, lcsc), refs in sorted(
            groups.items(), key=lambda item: _natural_ref_key(item[1][0])
        ):
            sorted_refs = sorted(refs, key=_natural_ref_key)
            writer.writerow([comment, ", ".join(sorted_refs), footprint, lcsc])

    return len(groups)


def build_circuit(*, export_schematic: bool = True):
    """Construct, check, and export the Bravo M6 SMD LED Board circuit."""
    power_cls = NetClass("Power", priority=1, trace_width=0.60, clearance=0.20)
    clk_cls = NetClass("Clock", priority=2, trace_width=0.20, clearance=0.60)

    p5v = Net("+5V")
    gnd = Net("GND")

    p5v.netclasses = power_cls
    gnd.netclasses = power_cls
    p5v.drive = POWER
    gnd.drive = POWER

    # Collect all monitored bus signal nets from LH_PIN_MAP and RH_PIN_MAP.
    bus_nets: dict[str, Net] = {"+5V": p5v, "GND": gnd}
    for pin_map in (LH_PIN_MAP, RH_PIN_MAP):
        for net_name in pin_map.values():
            if net_name and net_name not in bus_nets:
                sig_net = Net(net_name)
                sig_net.drive = POWER
                if net_name == "CLK":
                    sig_net.netclasses = clk_cls
                bus_nets[net_name] = sig_net

    # 80-pin Bravo stacking headers (Manual THT, 1.00 mm drills).
    hdr_t = Part(
        "Connector_Generic",
        "Conn_02x20_Odd_Even",
        dest=TEMPLATE,
        footprint="Connector_PinHeader_2.54mm:PinHeader_2x20_P2.54mm_Vertical",
    )
    h601 = hdr_t(ref="H601", value="Bravo_LH_2x20", tag="h601")
    set_meta(
        h601,
        jlc_class="Manual THT",
        silkscreen="H601 LH",
        notes="2x20 2.54mm extra-long stacking header, 1.00mm drills",
        exclude_from_pos=True,
    )
    for pin_num in range(1, 41):
        net_name = LH_PIN_MAP[pin_num]
        if net_name is None:
            h601[pin_num] += builtins.NC
        else:
            bus_nets[net_name] += h601[pin_num]

    h602 = hdr_t(ref="H602", value="Bravo_RH_2x20", tag="h602")
    set_meta(
        h602,
        jlc_class="Manual THT",
        silkscreen="H602 RH",
        notes="2x20 2.54mm extra-long stacking header, 1.00mm drills",
        exclude_from_pos=True,
    )
    for pin_num in range(1, 41):
        net_name = RH_PIN_MAP[pin_num]
        if net_name is None:
            h602[pin_num] += builtins.NC
        else:
            bus_nets[net_name] += h602[pin_num]

    # 4x M3 corner mounting holes (NPTH, 3.20 mm).
    mh_t = Part(
        "Mechanical",
        "MountingHole",
        dest=TEMPLATE,
        value="M3",
        footprint="MountingHole:MountingHole_3.2mm_M3",
    )
    for idx in range(1, 5):
        mh = mh_t(ref=f"MH{idx}", tag=f"mh{idx}")
        set_meta(
            mh, jlc_class="Mechanical", exclude_from_bom=True, exclude_from_pos=True
        )

    # 4x F.Cu optical fiducials.
    fid_t = Part(
        "Mechanical",
        "Fiducial",
        dest=TEMPLATE,
        value="Fiducial",
        footprint="Fiducial:Fiducial_1mm_Mask2mm",
    )
    for idx in range(1, 5):
        fid = fid_t(ref=f"FID{idx}", tag=f"fid{idx}")
        set_meta(
            fid, jlc_class="Fiducial", exclude_from_bom=True, exclude_from_pos=True
        )

    # 8x SN74AHCT541PWR octal flow-through buffers (U1-U8) + 8x 100nF bypass caps (C1-C8).
    buf_t = Part(
        "74xx",
        "74AHCT541",
        dest=TEMPLATE,
        value="SN74AHCT541PWR",
        footprint="Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm",
    )
    cap_0603_t = Part(
        "Device",
        "C",
        dest=TEMPLATE,
        value="100nF",
        footprint="Capacitor_SMD:C_0603_1608Metric",
    )
    cap_1206_t = Part(
        "Device",
        "C",
        dest=TEMPLATE,
        value="47uF",
        footprint="Capacitor_SMD:C_1206_3216Metric",
    )

    led_noe = bus_nets["LED_NOE"]
    buf_out_nets: dict[str, Net] = {}
    buffers: dict[str, Part] = {}
    for ic_idx in range(1, 9):
        ref = f"U{ic_idx}"
        ic = buf_t(ref=ref, tag=f"u{ic_idx}")
        set_meta(
            ic,
            mpn="SN74AHCT541PWR",
            lcsc="C50989",
            jlc_class="Extended",
            silkscreen=ref,
            notes="TI Octal Buffer/Line Driver, 74AHCT TTL-compatible",
        )
        led_noe += ic[1]  # /OE1 (G1) driven by LED_NOE (RH.21)
        gnd += ic[19]  # /OE2 (G2) tied directly to GND
        gnd += ic[10]  # GND
        p5v += ic[20]  # VCC

        channels = BUFFER_CHANNELS[ref]
        for ch_idx, sig_name in enumerate(channels):
            in_pin = 2 + ch_idx  # A1..A8 = pins 2..9
            out_pin = 18 - ch_idx  # Y1..Y8 = pins 18..11
            if sig_name is None:
                # Spare channel on U8 (A5 -> GND, Y5 -> NC)
                gnd += ic[in_pin]
                ic[out_pin] += builtins.NC
            else:
                bus_nets[sig_name] += ic[in_pin]
                y_net = Net(f"BUF_{_sanitized_net(sig_name)}")
                y_net += ic[out_pin]
                buf_out_nets[sig_name] = y_net

        buffers[ref] = ic

        # Per-IC 100 nF 0603 decoupling capacitor (C1-C8).
        cap = cap_0603_t(ref=f"C{ic_idx}", tag=f"c{ic_idx}")
        set_meta(
            cap,
            mpn="CC0603KRX7R9BB104",
            lcsc="C14663",
            jlc_class="Basic",
            silkscreen="100nF",
            notes=f"50V X7R 10% decoupling for {ref}",
        )
        p5v += cap[1]
        gnd += cap[2]

    # 2x 47 uF 1206 local rail bulk capacitors (C9 near H601 LH.1/2, C10 near RH above U2).
    for cap_idx, loc_note in (
        (9, "Local +5V bulk at H601 LH.1/LH.2 power entry"),
        (10, "Local +5V bulk on RH side above U2"),
    ):
        bulk = cap_1206_t(ref=f"C{cap_idx}", tag=f"c{cap_idx}")
        set_meta(
            bulk,
            mpn="CL31A476MPHNNNE",
            lcsc="C96123",
            jlc_class="Basic",
            silkscreen="47uF",
            notes=loc_note,
        )
        p5v += bulk[1]
        gnd += bulk[2]

    # Resistors and LEDs templates.
    res_t = Part(
        "Device",
        "R",
        dest=TEMPLATE,
        footprint="Resistor_SMD:R_0603_1608Metric",
    )
    led_t = Part(
        "Device",
        "LED",
        dest=TEMPLATE,
        footprint="LED_SMD:LED_0805_2012Metric",
    )

    # 64 LEDs (D1-D64) and 64 series resistors (R1-R64).
    for led_ref, res_ref, sig_name, color, mode in LED_SPECS:
        led_val, led_lcsc, led_mpn, led_cls = LED_CATALOG[color]
        is_green = color == "Green"
        res_val = "10k" if is_green else "2.2k"
        res_lcsc = "C25804" if is_green else "C4190"
        res_mpn = "0603WAF1002T5E" if is_green else "0603WAF2201T5E"

        res = res_t(ref=res_ref, value=res_val, tag=res_ref.lower())
        set_meta(
            res,
            mpn=res_mpn,
            lcsc=res_lcsc,
            jlc_class="Basic",
            silkscreen=res_val,
            notes=f"Series resistor for {led_ref} ({sig_name})",
        )

        led = led_t(ref=led_ref, value=led_val, tag=led_ref.lower())
        set_meta(
            led,
            mpn=led_mpn,
            lcsc=led_lcsc,
            jlc_class=led_cls,
            silkscreen=sig_name,
            notes=f"{color} 0805 LED for {sig_name} ({mode})",
        )

        mid_net = Net(f"LED_{_sanitized_net(sig_name)}_A")
        if mode == "source":
            # Active-HIGH (Source): Y -> R -> LED(A=pin 2 -> K=pin 1) -> GND
            buf_out_nets[sig_name] += res[1]
            mid_net += res[2], led[2]
            gnd += led[1]
        elif mode == "sink":
            # Active-LOW / UART Activity (Sink): +5V -> R -> LED(A=pin 2 -> K=pin 1) -> Y
            p5v += res[1]
            mid_net += res[2], led[2]
            buf_out_nets[sig_name] += led[1]
        elif mode == "direct":
            # Direct Always-ON (+5V): +5V -> R -> LED(A=pin 2 -> K=pin 1) -> GND
            p5v += res[1]
            mid_net += res[2], led[2]
            gnd += led[1]
        else:
            raise ValueError(f"Unknown LED mode {mode!r} for {led_ref}")

    # Global /OE1 pull-down resistor R65 (10k 0603 Basic) -> default 100% ON when RH.21 is Hi-Z.
    r65 = res_t(ref="R65", value="10k", tag="r65")
    set_meta(
        r65,
        mpn="0603WAF1002T5E",
        lcsc="C25804",
        jlc_class="Basic",
        silkscreen="10k",
        notes="Pull-down on LED_NOE (/OE1) to GND for default 100% ON",
    )
    led_noe += r65[1]
    gnd += r65[2]

    parts = builtins.default_circuit.parts
    smt_parts = [
        p
        for p in parts
        if not getattr(p, "dnp", False)
        and not getattr(p, "exclude_from_bom", False)
        and "THT" not in p.fields.get("JLCPCB_Class", "")
    ]
    tht_parts = [
        p
        for p in parts
        if not getattr(p, "dnp", False) and "THT" in p.fields.get("JLCPCB_Class", "")
    ]
    dnp_parts = [p for p in parts if getattr(p, "dnp", False)]
    mech_parts = [
        p
        for p in parts
        if not getattr(p, "dnp", False) and getattr(p, "exclude_from_bom", False)
    ]

    # Hardware-spec invariant assertions checked during ERC().
    erc_assert("len(smt_parts) == 147", "Expected exactly 147 populated SMT parts!")
    erc_assert("len(tht_parts) == 2", "Expected 2 Manual THT stacking headers!")
    erc_assert("len(dnp_parts) == 0", "Expected 0 DNP parts!")
    erc_assert("len(mech_parts) == 8", "Expected 4 MH + 4 FID mechanical parts!")
    erc_assert(
        "len(h601.pins) == 40 and len(h602.pins) == 40",
        "H601 and H602 must each have 40 pins!",
    )
    erc_assert(
        "h601[1].net == gnd and h601[2].net == p5v",
        "H601 pins 1/2 must be GND and +5V!",
    )
    erc_assert(
        "buffers['U8'][6].net == gnd and buffers['U8'][14].net == builtins.NC",
        "U8 spare channel A5 must be GND and Y5 must be NC!",
    )
    erc_assert(
        "buffers['U8'][5].net == bus_nets['CLK']",
        "CLK must enter U8.A4 (pin 5)!",
    )
    erc_assert(
        "len(led_noe) == 10",
        "LED_NOE must connect 8x U1-U8 /OE1 + R65.1 + H602.21 (10 pins)!",
    )
    erc_assert(
        "h602[21].net == led_noe",
        "H602.21 (RH.21) must connect to LED_NOE!",
    )
    oe1_all_led_noe = all(ic[1].net == led_noe for ic in buffers.values())
    oe2_all_gnd = all(ic[19].net == gnd for ic in buffers.values())
    erc_assert(
        "oe1_all_led_noe",
        "All U1-U8 /OE1 (pin 1) pins must connect to LED_NOE!",
    )
    erc_assert(
        "oe2_all_gnd",
        "All U1-U8 /OE2 (pin 19) pins must be tied to GND!",
    )

    ERC()
    generate_netlist(file_="bravo_m6.net")
    generate_xml(file_="bravo_m6_bom.xml")
    bom_rows = generate_jlcpcb_bom(file_="jlcpcb_bom.csv", include_tht=False)

    if (
        export_schematic
        and (Path(__file__).resolve().parent / "bravo_m6_sch.py").exists()
    ):
        from bravo_m6_sch import generate_m6_schematic, sb

        sch_path = generate_m6_schematic(
            parts_meta=sb.load_skidl_parts_metadata(), export_pdf=True
        )
        print(f"Generated schematic: {sch_path} & {sch_path.with_suffix('.pdf')}")

    print(
        f"Bravo M6 Summary: {len(parts)} total parts "
        f"({len(smt_parts)} populated SMT, {len(tht_parts)} Manual THT, "
        f"{len(mech_parts)} mechanical/fiducials, {len(dnp_parts)} DNP), "
        f"{len(builtins.default_circuit.nets)} nets, {bom_rows} JLCPCB BOM rows."
    )
    _ = (
        buffers,
        h601,
        h602,
        led_noe,
        oe1_all_led_noe,
        oe2_all_gnd,
        r65,
        smt_parts,
        tht_parts,
        dnp_parts,
        mech_parts,
    )


if __name__ == "__main__":
    build_circuit()
