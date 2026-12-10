#!/usr/bin/env python3
"""Check Rev R1/R3 board tables, variants, mirrored examples, vectors, and CAD netlist."""

import argparse
import re
import xml.etree.ElementTree as ET
from pathlib import Path


def _parse_pins(text: str) -> list[str]:
    return [
        f"P{port}{bit}"
        for port, bit in re.findall(r"\{GPIO([AB]),\s*1\s*<<\s*(\d+)\}", text)
    ]


def _check_wiring_tables(core: Path, expected_r1: list[str]) -> None:
    wiring = (core / "wiring.cpp").read_text()

    # 1. boardPins[] validation (R1 base + R3 #ifdef PA8 addition)
    board_block = wiring.split("static int")[0]
    m = re.search(
        r"(.*?)#ifdef\s+ARDUINO_MICROPETAL_UNO_R3\b(.*?)#endif(.*)",
        board_block,
        re.DOTALL,
    )
    assert m, "Missing #ifdef ARDUINO_MICROPETAL_UNO_R3 block in boardPins[]"
    actual_r1 = _parse_pins(m.group(1) + m.group(3))
    actual_r3_add = _parse_pins(m.group(2))
    assert actual_r1 == expected_r1, (actual_r1, expected_r1)
    assert actual_r3_add == ["PA8"], actual_r3_add
    assert actual_r1 + actual_r3_add == expected_r1 + ["PA8"]

    # 2. pwmPins[] validation (R1 base + R3 #ifdef D8/TIM16 addition)
    pwm_block = wiring.split("pwmPins[]={")[1].split("};")[0]
    pm = re.search(
        r"(.*?)#ifdef\s+ARDUINO_MICROPETAL_UNO_R3\b(.*?)#endif(.*)",
        pwm_block,
        re.DOTALL,
    )
    assert pm, "Missing #ifdef ARDUINO_MICROPETAL_UNO_R3 block in pwmPins[]"
    base_pwm = [
        int(x) for x in re.findall(r"\{(\d+)\s*,\s*TIM\d+", pm.group(1) + pm.group(3))
    ]
    assert base_pwm == [3, 4, 5, 6, 7, 9, 11], base_pwm
    assert re.search(r"\{8\s*,\s*TIM16\s*,\s*TIM_CHANNEL_1\s*,\s*2\}", pm.group(2)), (
        f"Expected D8 TIM16_CH1 entry in R3 pwmPins[]: {pm.group(2)!r}"
    )


def _check_variants(root: Path) -> None:
    variants = root / "hardware/micropetal/py32/variants"
    specs = [
        ("micropetal_uno", 24, 12, False),
        ("micropetal_uno_r3", 25, 24, True),
    ]
    for name, num_pins, btn_pin, has_pwm8 in specs:
        vdir = variants / name
        pins_h = (vdir / "pins_arduino.h").read_text()
        assert re.search(
            rf"^#define\s+NUM_DIGITAL_PINS\s+{num_pins}\b", pins_h, re.MULTILINE
        ), f"{name}: expected NUM_DIGITAL_PINS {num_pins}"
        assert re.search(
            rf"^#define\s+BUTTON_BUILTIN\s+{btn_pin}\b", pins_h, re.MULTILINE
        ), f"{name}: expected BUTTON_BUILTIN {btn_pin}"
        pwm_line = re.search(
            r"^#define\s+digitalPinHasPWM\(p\)\s+(.+)$", pins_h, re.MULTILINE
        )
        assert pwm_line, f"{name}: missing digitalPinHasPWM"
        pwm8_present = bool(re.search(r"\(p\)\s*==\s*8\b", pwm_line.group(1)))
        assert pwm8_present == has_pwm8, (name, pwm8_present, has_pwm8)

        ld = vdir / "linker.ld"
        assert ld.is_file(), f"{name}: missing linker.ld"
        assert not ld.is_symlink(), f"{name}: linker.ld must not be a symlink"
        assert "128K" in ld.read_text(), f"{name}: linker.ld missing 128K"


def _check_mirrored_examples(root: Path) -> None:
    ex_dir = root / "examples"
    lib_ex_dir = root / "hardware/micropetal/py32/libraries/MicroPetal/examples"
    ex_files = sorted(p.relative_to(ex_dir) for p in ex_dir.glob("*/*.ino"))
    lib_files = sorted(p.relative_to(lib_ex_dir) for p in lib_ex_dir.glob("*/*.ino"))
    assert ex_files, "No example .ino files found"
    assert ex_files == lib_files, f"Example set mismatch: {ex_files} != {lib_files}"
    for rel in ex_files:
        assert (ex_dir / rel).read_bytes() == (lib_ex_dir / rel).read_bytes(), (
            f"Mirrored example differs: {rel}"
        )


def _check_vectors(core: Path) -> None:
    irq = {
        int(n): name + "_IRQHandler"
        for name, n in re.findall(
            r"(\w+)_IRQn\s*=\s*(\d+)", (core / "device/py32f071xB.h").read_text()
        )
    }
    vector = (core / "startup.S").read_text().split("g_pfnVectors:")[1]
    entries = re.findall(r"\.word\s+(\w+)", vector)
    assert len(entries) == 48, len(entries)
    for i in range(32):
        assert entries[16 + i] == irq.get(i, "0"), (i, entries[16 + i], irq.get(i))
    assert entries[0] == "_estack" and entries[1] == "Reset_Handler"


def _check_netlist(cad: Path, expected_r1: list[str], rev: str) -> None:
    xml_root = ET.parse(cad).getroot()
    nets = xml_root.findall("./nets/net")
    header = {str(i): "D" + str(i - 15) for i in range(15, 29)}
    header.update(
        {
            "9": "A0",
            "10": "A1",
            "11": "A2",
            "12": "A3",
            "13": "A4",
            "14": "A5",
            "30": "A6",
            "1": "A7",
            "31": "SDA",
            "32": "SCL",
        }
    )
    names = (
        ["D" + str(i) for i in range(14)]
        + ["A" + str(i) for i in range(8)]
        + ["SDA", "SCL"]
    )
    observed: dict[str, str] = {}
    d12_refs: set[str] = set()
    for net in nets:
        labels = [
            header[n.get("pin")]
            for n in net
            if n.get("ref") == "A1" and n.get("pin") in header
        ]
        mcus = [n.get("pinfunction").split("_")[0] for n in net if n.get("ref") == "U1"]
        for label in labels:
            assert len(mcus) == 1, (label, mcus)
            observed[label] = mcus[0]
            if label == "D12":
                d12_refs = {n.get("ref") for n in net}
    assert [observed[n] for n in names] == expected_r1, observed

    comps = {
        c.get("ref"): (c.findtext("value") or "")
        for c in xml_root.findall("./components/comp")
    }
    all_node_refs = {n.get("ref") for net in nets for n in net}

    if rev == "r3":
        assert "U4" not in comps and "U4" not in all_node_refs, (
            "Rev R3 netlist must not contain U4 CAN"
        )

        assert "SW1" in comps, "Rev R3 netlist missing SW1"
        sw1_nets = [net for net in nets if any(n.get("ref") == "SW1" for n in net)]
        assert len(sw1_nets) == 2, f"Expected 2 nets on SW1, got {len(sw1_nets)}"
        sw1_gnd = [net for net in sw1_nets if net.get("name") == "GND"]
        sw1_sig = [net for net in sw1_nets if net.get("name") != "GND"]
        assert len(sw1_gnd) == 1 and len(sw1_sig) == 1, [
            net.get("name") for net in sw1_nets
        ]
        sig_mcus = [
            n.get("pinfunction").split("_")[0]
            for n in sw1_sig[0]
            if n.get("ref") == "U1"
        ]
        sig_a1 = [n.get("pin") for n in sw1_sig[0] if n.get("ref") == "A1"]
        assert sig_mcus == ["PA8"], sig_mcus
        assert not sig_a1, f"SW1 signal net must not connect to A1 header: {sig_a1}"
        assert "SW1" not in d12_refs, "Rev R3 SW1 must not share D12 (PB14)"

        assert "Y1" in comps and "24MHz" in comps["Y1"], (
            f"Expected 24MHz Y1, got {comps.get('Y1')!r}"
        )
        y1_non_gnd = [
            net
            for net in nets
            if net.get("name") != "GND" and any(n.get("ref") == "Y1" for n in net)
        ]
        y1_u1_pins = {
            n.get("pinfunction").split("_")[0]
            for net in y1_non_gnd
            for n in net
            if n.get("ref") == "U1"
        }
        assert y1_u1_pins == {"PF0", "PF1"}, y1_u1_pins

        sw2_u1_pins = {
            n.get("pinfunction").split("_")[0]
            for net in nets
            if net.get("name") != "GND" and any(n.get("ref") == "SW2" for n in net)
            for n in net
            if n.get("ref") == "U1"
        }
        assert "NRST" in sw2_u1_pins, sw2_u1_pins
        assert "SW3" in comps, "Rev R3 netlist missing SW3 (BOOT)"
    else:
        assert "SW1" in d12_refs, "Rev R1 SW1 expected on D12 (PB14)"


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    core = root / "hardware/micropetal/py32/cores/micropetal"
    expected_r1 = (
        [
            "PB0",
            "PB1",
            "PB2",
            "PB3",
            "PB4",
            "PB5",
            "PB6",
            "PB7",
            "PB8",
            "PB9",
            "PB12",
            "PB15",
            "PB14",
            "PB13",
        ]
        + ["PA" + str(i) for i in range(8)]
        + ["PB11", "PB10"]
    )

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--netlist", type=Path, help="KiCad XML netlist to check against the core"
    )
    parser.add_argument(
        "--rev",
        choices=["r3", "r1"],
        default="r3",
        help="Hardware revision for netlist checks (default: r3)",
    )
    args = parser.parse_args()

    _check_wiring_tables(core, expected_r1)
    _check_variants(root)
    _check_mirrored_examples(root)
    _check_vectors(core)

    cad = args.netlist if args.netlist else root / "schematic.net.xml"
    if args.netlist and not cad.is_file():
        parser.error("Netlist does not exist: " + str(cad))
    if cad.exists():
        _check_netlist(cad, expected_r1, args.rev)
        cad_note = f"XML netlist ({args.rev.upper()}: {cad.name})"
    else:
        cad_note = "no XML netlist provided"

    print(
        "PASS: R1 (24-pin) & R3 (25-pin + D8 PWM) core/variants, mirrored examples, "
        f"32 F071 peripheral IRQ slots ({cad_note})"
    )


if __name__ == "__main__":
    main()
