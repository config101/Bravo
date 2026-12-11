#!/usr/bin/env python3
"""Check MicroPetal R1/R3 and Bravo M7 board tables, variants, examples, vectors, and CAD netlist."""

from __future__ import annotations

import argparse
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

EXPECTED_BRAVO_M7_NATIVE_PINS: list[str] = [
    # 0..10 (GPIOB)
    "PB0",
    "PB1",
    "PB2",
    "PB3",
    "PB4",
    "PB10",
    "PB11",
    "PB12",
    "PB13",
    "PB14",
    "PB15",
    # 11..22 (GPIOA)
    "PA0",
    "PA1",
    "PA2",
    "PA3",
    "PA4",
    "PA5",
    "PA6",
    "PA7",
    "PA8",
    "PA9",
    "PA10",
    "PA15",
    # 23..38 (GPIOC)
    "PC0",
    "PC1",
    "PC2",
    "PC3",
    "PC4",
    "PC5",
    "PC6",
    "PC7",
    "PC8",
    "PC9",
    "PC10",
    "PC11",
    "PC12",
    "PC13",
    "PC14",
    "PC15",
    # 39..44 (GPIOF)
    "PF3",
    "PF4",
    "PF5",
    "PF6",
    "PF7",
    "PF9",
    # 45 (GPIOB)
    "PB8",
]

# Expected U1 pin -> net name (with leading '/' stripped) for all 46 native pins.
EXPECTED_M7_U1_NETS: dict[str, str] = {
    "PB0": "MCU_UART_RX",
    "PB1": "#AO",
    "PB2": "MCU_UART_TX",
    "PB3": "#BI",
    "PB4": "#BO",
    "PB8": "MCU_LED_NOE",
    "PB10": "SPI_CS_ADD",
    "PB11": "MCP_NRST",
    "PB12": "SPI_CS_AB",
    "PB13": "SPI2_SCK",
    "PB14": "SPI2_MISO",
    "PB15": "SPI2_MOSI",
    "PA0": "CO",
    "PA1": "CEME",
    "PA2": "TR",
    "PA3": "#IC",
    "PA4": "#EO",
    "PA5": "HI",
    "PA6": "MI",
    "PA7": "RI",
    "PA8": "BUS3",
    "PA9": "BUS2",
    "PA10": "BUS1",
    "PA15": "CLK",
    "PC0": "FLZ",
    "PC1": "FLN",
    "PC2": "FLC",
    "PC3": "CI",
    "PC4": "#RO",
    "PC5": "#AI",
    "PC6": "BUS7",
    "PC7": "BUS6",
    "PC8": "BUS5",
    "PC9": "BUS4",
    "PC10": "RX",
    "PC11": "TX",
    "PC12": "MCU_SYSRST",
    "PC13": "TO",
    "PC14": "TI",
    "PC15": "#HI",
    "PF3": "EC",
    "PF4": "ES",
    "PF5": "BUS0",
    "PF6": "CLK_OUT",
    "PF7": "MANUAL_CLK",
    "PF9": "LED_STATUS",
}

EXPECTED_BRAVO_CONSTANTS: dict[str, int] = {
    "BRAVO_NAO": 1,
    "BRAVO_NBI": 3,
    "BRAVO_NBO": 4,
    "BRAVO_CO": 11,
    "BRAVO_CEME": 12,
    "BRAVO_TR": 13,
    "BRAVO_NIC": 14,
    "BRAVO_NEO": 15,
    "BRAVO_HI": 16,
    "BRAVO_MI": 17,
    "BRAVO_RI": 18,
    "BRAVO_BUS3": 19,
    "BRAVO_BUS2": 20,
    "BRAVO_BUS1": 21,
    "BRAVO_CLK_IN": 22,
    "BRAVO_FLZ": 23,
    "BRAVO_FLN": 24,
    "BRAVO_FLC": 25,
    "BRAVO_CI": 26,
    "BRAVO_NRO": 27,
    "BRAVO_NAI": 28,
    "BRAVO_BUS7": 29,
    "BRAVO_BUS6": 30,
    "BRAVO_BUS5": 31,
    "BRAVO_BUS4": 32,
    "BRAVO_UART_RX": 33,
    "BRAVO_UART_TX": 34,
    "BRAVO_NRST": 35,
    "BRAVO_TO": 36,
    "BRAVO_TI": 37,
    "BRAVO_NHI": 38,
    "BRAVO_EC": 39,
    "BRAVO_ES": 40,
    "BRAVO_BUS0": 41,
    "BRAVO_CLK_OUT": 42,
    "BRAVO_MANUAL_CLK": 43,
    "BRAVO_LED_NOE": 45,
    **{f"BRAVO_A{i}": 46 + i for i in range(8)},
    **{f"BRAVO_B{i}": 54 + i for i in range(8)},
    **{f"BRAVO_ADD{i}": 62 + i for i in range(16)},
}


def _parse_pins(text: str) -> list[str]:
    return [
        f"P{port}{bit}"
        for port, bit in re.findall(r"\{GPIO([ABCF]),\s*1\s*<<\s*(\d+)\}", text)
    ]


def _check_wiring_tables(core: Path, expected_r1: list[str]) -> None:
    wiring = (core / "wiring.cpp").read_text()

    # 1. boardPins[] validation (Bravo M7 45-pin + R1/R3 #ifdef PA8 addition)
    board_block = wiring.split("static int")[0]
    m7_m = re.search(
        r"#ifdef\s+ARDUINO_BRAVO_M7\b(.*?)#else\b(.*?)#endif\s*$",
        board_block.strip(),
        re.DOTALL,
    )
    assert m7_m, "Missing #ifdef ARDUINO_BRAVO_M7 ... #else ... #endif in boardPins[]"
    actual_m7 = _parse_pins(m7_m.group(1))
    assert actual_m7 == EXPECTED_BRAVO_M7_NATIVE_PINS, (
        actual_m7,
        EXPECTED_BRAVO_M7_NATIVE_PINS,
    )

    uno_block = m7_m.group(2)
    m = re.search(
        r"(.*?)#ifdef\s+ARDUINO_MICROPETAL_UNO_R3\b(.*?)#endif(.*)",
        uno_block,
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

    # Bravo M7 variant checks
    m7_dir = variants / "bravo_m7"
    m7_pins = (m7_dir / "pins_arduino.h").read_text()
    for macro, expected_val in [
        ("NUM_NATIVE_PINS", "46"),
        ("NUM_DIGITAL_PINS", "78"),
        ("NUM_ANALOG_INPUTS", "0"),
        ("LED_BUILTIN", "44"),
        ("LED_ON", "LOW"),
        ("LED_OFF", "HIGH"),
        ("BUTTON_BUILTIN", "43"),
        ("BUTTON_ACTIVE_HIGH", "1"),
        ("PIN_SERIAL_RX", "0"),
        ("PIN_SERIAL_TX", "2"),
        ("BRAVO_PIN_LED_NOE", "45"),
    ]:
        assert re.search(
            rf"^#define\s+{macro}\s+{expected_val}\b", m7_pins, re.MULTILINE
        ), f"bravo_m7: expected #define {macro} {expected_val}"

    m7_pwm = re.search(
        r"^#define\s+digitalPinHasPWM\(p\)\s+(.+)$", m7_pins, re.MULTILINE
    )
    assert m7_pwm and "BRAVO_PIN_LED_NOE" in m7_pwm.group(1), (
        "bravo_m7: digitalPinHasPWM must enable BRAVO_PIN_LED_NOE"
    )

    for forbidden in ("A0", "SDA", "SCL", "MOSI", "MISO", "SCK", "SS"):
        assert not re.search(
            rf"\b(?:const\s+uint8_t|#define)\s+{forbidden}\b", m7_pins
        ), f"bravo_m7 pins_arduino.h must omit bare {forbidden}"

    m7_ld = m7_dir / "linker.ld"
    assert m7_ld.is_file() and not m7_ld.is_symlink(), (
        "bravo_m7: linker.ld must be a regular file"
    )
    assert "128K" in m7_ld.read_text(), "bravo_m7: linker.ld missing 128K"


def _check_bravo_m7_header_and_manifests(root: Path) -> None:
    hdr = (
        root / "hardware/micropetal/py32/libraries/BravoM7/src/BravoM7.h"
    ).read_text()
    observed = {
        name: int(val)
        for name, val in re.findall(
            r"constexpr\s+uint8_t\s+(BRAVO_[A-Z0-9_]+)\s*=\s*(\d+)\s*;", hdr
        )
    }
    for name, want in EXPECTED_BRAVO_CONSTANTS.items():
        assert observed.get(name) == want, (
            f"BravoM7.h mismatch for {name}: got {observed.get(name)}, want {want}"
        )

    boards_txt = (root / "hardware/micropetal/py32/boards.txt").read_text()
    for key, val in [
        ("bravo_m7.build.board", "BRAVO_M7"),
        ("bravo_m7.build.variant", "bravo_m7"),
        ("bravo_m7.build.f_cpu", "72000000L"),
        ("bravo_m7.build.hse_value", "24000000"),
        ("bravo_m7.upload.maximum_size", "131072"),
        ("bravo_m7.upload.maximum_data_size", "16384"),
    ]:
        assert re.search(
            rf"^{re.escape(key)}={re.escape(val)}$", boards_txt, re.MULTILINE
        ), f"boards.txt missing {key}={val}"
    for clk in ("72mhz", "48mhz", "24mhz", "8mhz"):
        assert f"bravo_m7.menu.clock.{clk}.build.f_cpu=" in boards_txt, (
            f"boards.txt missing bravo_m7 clock menu {clk}"
        )

    pio_json = json.loads((root / "platform/boards/bravo_m7.json").read_text())
    assert pio_json["build"]["board"] == "BRAVO_M7"
    assert pio_json["build"]["variant"] == "bravo_m7"
    assert pio_json["build"]["f_cpu"] == "72000000L"
    assert pio_json["build"]["hse_value"] == 24000000
    assert pio_json["upload"]["maximum_size"] == 131072
    assert pio_json["upload"]["maximum_ram_size"] == 16384


def _check_mirrored_examples(root: Path) -> None:
    ex_dir = root / "examples"
    lib_ex_dir = root / "hardware/micropetal/py32/libraries/MicroPetal/examples"
    ex_files = sorted(
        p.relative_to(ex_dir)
        for p in ex_dir.glob("*/*.ino")
        if not p.parent.name.startswith("Bravo_")
    )
    lib_files = sorted(p.relative_to(lib_ex_dir) for p in lib_ex_dir.glob("*/*.ino"))
    assert ex_files, "No generic MicroPetal example .ino files found"
    assert ex_files == lib_files, f"Example set mismatch: {ex_files} != {lib_files}"
    for rel in ex_files:
        assert (ex_dir / rel).read_bytes() == (lib_ex_dir / rel).read_bytes(), (
            f"Mirrored example differs: {rel}"
        )

    # Bravo M7 10-sketch mirror check (regular files, byte-identical)
    bravo_lib_dir = root / "hardware/micropetal/py32/libraries/BravoM7/examples"
    bravo_ex = sorted(p.relative_to(ex_dir) for p in ex_dir.glob("Bravo_*/*.ino"))
    bravo_lib = sorted(
        p.relative_to(bravo_lib_dir) for p in bravo_lib_dir.glob("Bravo_*/*.ino")
    )
    assert len(bravo_ex) == 10, f"Expected 10 Bravo_* examples, found {len(bravo_ex)}"
    assert bravo_ex == bravo_lib, (
        f"BravoM7 example set mismatch: {bravo_ex} != {bravo_lib}"
    )
    for rel in bravo_ex:
        src = ex_dir / rel
        dst = bravo_lib_dir / rel
        assert not src.is_symlink() and not dst.is_symlink(), (
            f"Mirrored Bravo example must be a regular file, not symlink: {rel}"
        )
        assert src.read_bytes() == dst.read_bytes(), (
            f"Mirrored Bravo example differs: {rel}"
        )

    # Bravo_Part13_Control_Logic/ must remain strictly .ino-only (no desktop/binary assets)
    for base in (ex_dir, bravo_lib_dir):
        p13 = base / "Bravo_Part13_Control_Logic"
        entries = sorted(p.name for p in p13.iterdir())
        assert entries == ["Bravo_Part13_Control_Logic.ino"], (
            f"{p13} must be strictly .ino-only, found: {entries}"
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


def _strip_net_slash(name: str) -> str:
    return name.removeprefix("/")


def _check_netlist_bravo_m7(cad: Path) -> None:
    xml_root = ET.parse(cad).getroot()
    nets = xml_root.findall("./nets/net")
    comps = {
        c.get("ref"): (c.findtext("value") or "")
        for c in xml_root.findall("./components/comp")
    }

    # Map ref -> pinfunction_prefix -> net_name (stripped)
    pin_nets: dict[str, dict[str, str]] = {}
    ref_nets: dict[str, set[str]] = {}
    net_refs: dict[str, set[str]] = {}
    for net in nets:
        nname = _strip_net_slash(net.get("name") or "")
        for node in net:
            ref = node.get("ref") or ""
            pf = (node.get("pinfunction") or "").split("_")[0]
            pin_nets.setdefault(ref, {})[pf] = nname
            ref_nets.setdefault(ref, set()).add(nname)
            net_refs.setdefault(nname, set()).add(ref)

    # 1. All 46 native U1 pins
    u1_pins = pin_nets.get("U1", {})
    for mcu_pin, want_net in EXPECTED_M7_U1_NETS.items():
        got = u1_pins.get(mcu_pin)
        assert got == want_net, f"U1.{mcu_pin}: got net {got!r}, want {want_net!r}"

    # Verify series resistors R33 (CLK_OUT -> CLK), R34 (MCU_SYSRST -> #RST), R35 (MCU_LED_NOE -> LED_NOE)
    assert ref_nets.get("R33") == {"CLK_OUT", "CLK"}, ref_nets.get("R33")
    assert ref_nets.get("R34") == {"MCU_SYSRST", "#RST"}, ref_nets.get("R34")
    assert ref_nets.get("R35") == {"MCU_LED_NOE", "LED_NOE"}, ref_nets.get("R35")
    assert "H702" in net_refs.get("LED_NOE", set()), net_refs.get("LED_NOE")

    # 2. U10 (MCP23S17, addr 000, CS=PB12) & U11 (MCP23S17, addr 001, CS=PB10)
    u10_pins = pin_nets.get("U10", {})
    for i in range(8):
        assert u10_pins.get(f"GPA{i}") == f"A{i}", (i, u10_pins.get(f"GPA{i}"))
        assert u10_pins.get(f"GPB{i}") == f"B{i}", (i, u10_pins.get(f"GPB{i}"))
    assert u10_pins.get("A0") == "GND"
    assert u10_pins.get("A1") == "GND"
    assert u10_pins.get("A2") == "GND"
    assert u10_pins.get("~{CS}") == "SPI_CS_AB"
    assert u10_pins.get("~{RESET}") == "MCP_NRST"
    assert u10_pins.get("SCK") == "SPI2_SCK"
    assert u10_pins.get("SI") == "SPI2_MOSI"
    assert u10_pins.get("SO") == "SPI2_MISO"

    u11_pins = pin_nets.get("U11", {})
    for i in range(8):
        assert u11_pins.get(f"GPA{i}") == f"ADD{i}", (i, u11_pins.get(f"GPA{i}"))
        assert u11_pins.get(f"GPB{i}") == f"ADD{i + 8}", (i, u11_pins.get(f"GPB{i}"))
    assert u11_pins.get("A0") == "+5V"
    assert u11_pins.get("A1") == "GND"
    assert u11_pins.get("A2") == "GND"
    assert u11_pins.get("~{CS}") == "SPI_CS_ADD"
    assert u11_pins.get("~{RESET}") == "MCP_NRST"
    assert u11_pins.get("SCK") == "SPI2_SCK"
    assert u11_pins.get("SI") == "SPI2_MOSI"
    assert u11_pins.get("SO") == "SPI2_MISO"

    # 3. Crystals Y1 (24 MHz on U1 PF0/PF1) and Y2 (12 MHz on U4 SL2.1A)
    assert "24MHz" in comps.get("Y1", ""), comps.get("Y1")
    y1_nets = ref_nets.get("Y1", set()) - {"GND"}
    assert {u1_pins.get("PF0"), u1_pins.get("PF1")} == y1_nets, (
        y1_nets,
        u1_pins.get("PF0"),
        u1_pins.get("PF1"),
    )

    assert "12MHz" in comps.get("Y2", ""), comps.get("Y2")
    y2_nets = ref_nets.get("Y2", set()) - {"GND"}
    assert len(y2_nets) == 2 and all("U4" in net_refs.get(n, set()) for n in y2_nets), (
        f"Expected Y2 12 MHz crystal connected to U4 (SL2.1A): {y2_nets}"
    )

    # 4. Switches: SW2 (NRST), SW3 (BOOT0 via R4), SW701 (PF7 MANUAL_CLK), SW703 (#RST)
    assert u1_pins.get("PF2-NRST") in ref_nets.get("SW2", set()), ref_nets.get("SW2")
    assert "SW3" in comps and "R4" in comps
    boot_net = u1_pins.get("PF8-BOOT0")
    assert boot_net and "R4" in net_refs.get(boot_net, set()), (
        f"Expected R4 connected to U1 PF8-BOOT0 ({boot_net})"
    )
    assert (ref_nets.get("SW3", set()) - {"+5V"}) & ref_nets.get("R4", set()), (
        "Expected SW3 connected to R4 -> PF8-BOOT0"
    )
    assert "MANUAL_CLK" in ref_nets.get("SW701", set()), ref_nets.get("SW701")
    assert "#RST" in ref_nets.get("SW703", set()), ref_nets.get("SW703")


def _check_netlist(cad: Path, expected_r1: list[str], rev: str) -> None:
    if rev == "bravo_m7":
        _check_netlist_bravo_m7(cad)
        return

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
        choices=["r3", "r1", "bravo_m7"],
        default="r3",
        help="Hardware revision for netlist checks (default: r3)",
    )
    args = parser.parse_args()

    _check_wiring_tables(core, expected_r1)
    _check_variants(root)
    _check_bravo_m7_header_and_manifests(root)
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
        "PASS: R1 (24-pin), R3 (25-pin + D8 PWM), and Bravo M7 (46 native + 32 MCP23S17 + PB8 TIM16 PWM) "
        f"core/variants, manifests, mirrored examples, 32 F071 IRQ slots ({cad_note})"
    )


if __name__ == "__main__":
    main()
