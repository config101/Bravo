#!/usr/bin/env python3
"""Bravo M7 Rebuild circuit definition in SKiDL.

Replaces the Bravo V1.0 Arduino Mega 2560 shield (M7) with a flush
139.70 x 91.44 mm stack module powered by a 5 V-native Puya PY32F071R1BU6TR
(QFN-64+EP) and two MCP23S17T-E/SS 16-bit SPI I/O expanders:
- Single USB-C port (J2) -> SRV05-4 ESD (U5) + 500 mA polyfuse (F1) ->
  SL2.1A USB 2.0 4-port hub (U4, 12 MHz crystal Y2, no external load caps):
  - Port 1: BAT54C (D5) 3.3 V clamp + 47R series resistors -> PY32F071 USB FS
    (PA11/PA12) for zero-bootloader USB-HID ROM ISP flashing.
  - Port 2: Direct differential pair -> CH340N (U8) USB-UART bridge ->
    1k series resistors -> PY32F071 USART3 (PB0 RX / PB2 TX) for Serial Monitor.
- Dual TPS2116DRLR ideal-diode power muxes (U7 & U9) + J3 STACK PWR jumper:
  - J4 (7-12 V barrel jack, DNP) -> D1 + LDL1117S50R (U3) -> LDO_5V.
  - U7 selects LDO_5V (priority) or VBUS_FUSED -> +5V_LOCAL.
  - J3 bridges +5V_LOCAL <-> +5V_STACK (default ON so M7 powers stack; pull
    jumper OFF for 100% power isolation when M4 FTDI USB is also connected).
  - U9 selects +5V_LOCAL (priority) or +5V_STACK -> +5V (MCU & expanders).
  - U2 (MIC5504-3.3YM5) + U6 (CJ431 active shunt clamp) regulate +3V3 for D5.
  - FB1 feeds U1.13 (VCCA) from +5V.
- Full 80-pin Bravo stacking bus (H701 LH, H702 RH) + 4x M3 mounting holes:
  - Direct U1 GPIOs: BUS0-7, all 19 control lines, FLZ/FLN/FLC, RX/TX,
    CLK_OUT (via 330R series protection), CLK_IN, MCU_SYSRST (via 220R),
    and SW701 (Manual Clock, 10k pull-down + 100nF debounce fixing V1.0 W-2).
  - U10 (MCP23S17, addr 0): A0-A7, B0-B7.
  - U11 (MCP23S17, addr 1): ADD0-ADD15.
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
    LIBRARY,
    POWER,
    SKIDL,
    TEMPLATE,
    Net,
    NetClass,
    Part,
    Pin,
    SchLib,
    SkidlPart,
    erc_assert,
    generate_netlist,
    generate_xml,
    subcircuit,
)
from skidl.pin import pin_types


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


def make_py32f071_u1():
    """Build datasheet-verified 65-pin PY32F071R1xU6 QFN-64+EP MCU part."""
    mcu_lib = SchLib(name="MCU_Puya_PY32", tool=SKIDL)
    mcu_lib.filename = "MCU_Puya_PY32"

    tmpl = SkidlPart(
        name="PY32F071R1xU6",
        ref_prefix="U",
        dest=LIBRARY,
        value="PY32F071R1xU6",
        footprint="Package_DFN_QFN:QFN-64-1EP_8x8mm_P0.4mm_EP6.5x6.5mm",
        description="Puya PY32F071R1BU6TR ARM Cortex-M0+ 72MHz USB MCU, QFN-64+EP",
    )

    # Pinout per PY32F071_Datasheet_V0.4.pdf Fig. 3-3 & Table 3-2 (QFN-64 + EP).
    pin_defs = [
        (1, "PF9", pin_types.BIDIR),
        (2, "PC13", pin_types.BIDIR),
        (3, "PC14", pin_types.BIDIR),
        (4, "PC15", pin_types.BIDIR),
        (5, "PF0", pin_types.BIDIR),
        (6, "PF1", pin_types.BIDIR),
        (7, "PF2-NRST", pin_types.INPUT),
        (8, "PC0", pin_types.BIDIR),
        (9, "PC1", pin_types.BIDIR),
        (10, "PC2", pin_types.BIDIR),
        (11, "PC3", pin_types.BIDIR),
        (12, "VSSA", pin_types.PWRIN),
        (13, "VCCA", pin_types.PWRIN),
        (14, "PA0", pin_types.BIDIR),
        (15, "PA1", pin_types.BIDIR),
        (16, "PA2", pin_types.BIDIR),
        (17, "PA3", pin_types.BIDIR),
        (18, "PF3", pin_types.BIDIR),
        (19, "PF4", pin_types.BIDIR),
        (20, "PA4", pin_types.BIDIR),
        (21, "PA5", pin_types.BIDIR),
        (22, "PA6", pin_types.BIDIR),
        (23, "PA7", pin_types.BIDIR),
        (24, "PC4", pin_types.BIDIR),
        (25, "PC5", pin_types.BIDIR),
        (26, "PB0", pin_types.BIDIR),
        (27, "PB1", pin_types.BIDIR),
        (28, "PB2", pin_types.BIDIR),
        (29, "PB10", pin_types.BIDIR),
        (30, "PB11", pin_types.BIDIR),
        (31, "VSS", pin_types.PWRIN),
        (32, "VCC", pin_types.PWRIN),
        (33, "PB12", pin_types.BIDIR),
        (34, "PB13", pin_types.BIDIR),
        (35, "PB14", pin_types.BIDIR),
        (36, "PB15", pin_types.BIDIR),
        (37, "PC6", pin_types.BIDIR),
        (38, "PC7", pin_types.BIDIR),
        (39, "PC8", pin_types.BIDIR),
        (40, "PC9", pin_types.BIDIR),
        (41, "PA8", pin_types.BIDIR),
        (42, "PA9", pin_types.BIDIR),
        (43, "PA10", pin_types.BIDIR),
        (44, "PA11", pin_types.BIDIR),
        (45, "PA12", pin_types.BIDIR),
        (46, "PA13", pin_types.BIDIR),
        (47, "PF5", pin_types.BIDIR),
        (48, "PF6", pin_types.BIDIR),
        (49, "PA14", pin_types.BIDIR),
        (50, "PA15", pin_types.BIDIR),
        (51, "PC10", pin_types.BIDIR),
        (52, "PC11", pin_types.BIDIR),
        (53, "PC12", pin_types.BIDIR),
        (54, "PF7", pin_types.BIDIR),
        (55, "PB3", pin_types.BIDIR),
        (56, "PB4", pin_types.BIDIR),
        (57, "PB5", pin_types.BIDIR),
        (58, "PB6", pin_types.BIDIR),
        (59, "PB7", pin_types.BIDIR),
        (60, "PF8-BOOT0", pin_types.INPUT),
        (61, "PB8", pin_types.BIDIR),
        (62, "PB9", pin_types.BIDIR),
        (63, "VSS", pin_types.PWRIN),
        (64, "VCC", pin_types.PWRIN),
        (65, "VSS_EP", pin_types.PWRIN),
    ]
    for num, name, func in pin_defs:
        tmpl += Pin(num=num, name=name, func=func)

    mcu_lib += tmpl
    u1 = Part(mcu_lib, "PY32F071R1xU6", ref="U1", tag="u1_mcu")
    set_meta(
        u1,
        mpn="PY32F071R1BU6TR",
        lcsc="C7434411",
        jlc_class="Extended",
        datasheet="https://datasheet.lcsc.com/datasheet/pdf/ed6d07bd8f9148f322d6955735a450a3.pdf?productCode=C7434411",
        notes=(
            "QFN-64+EP; place 9 tented 0.3mm GND thermal vias inside pad 65 "
            "during PCB layout"
        ),
    )
    return u1


def make_sl21a_u4():
    """Build datasheet-verified 16-pin CoreChips SL2.1A USB 2.0 4-port hub part."""
    hub_lib = SchLib(name="Interface_USB_Custom", tool=SKIDL)
    hub_lib.filename = "Interface_USB_Custom"

    tmpl = SkidlPart(
        name="SL2.1A",
        ref_prefix="U",
        dest=LIBRARY,
        value="SL2.1A",
        footprint="Package_SO:SOIC-16_3.9x9.9mm_P1.27mm",
        description="CoreChips SL2.1A USB 2.0 4-port STT Hub Controller, SOP-16",
    )
    # Pinout per SL2.1A datasheet Fig. 4 & p. 8 (SOP-16).
    pin_defs = [
        (1, "DM4", pin_types.BIDIR),
        (2, "DP4", pin_types.BIDIR),
        (3, "DM3", pin_types.BIDIR),
        (4, "DP3", pin_types.BIDIR),
        (5, "DM2", pin_types.BIDIR),
        (6, "DP2", pin_types.BIDIR),
        (7, "DM1", pin_types.BIDIR),
        (8, "DP1", pin_types.BIDIR),
        (9, "UDM", pin_types.BIDIR),
        (10, "UDP", pin_types.BIDIR),
        (11, "VCC5", pin_types.PWRIN),
        (12, "VSS", pin_types.PWRIN),
        (13, "VDD33", pin_types.PWROUT),
        (14, "VDD18", pin_types.PWROUT),
        (15, "XOUT", pin_types.OUTPUT),
        (16, "XIN", pin_types.INPUT),
    ]
    for num, name, func in pin_defs:
        tmpl += Pin(num=num, name=name, func=func)

    hub_lib += tmpl
    u4 = Part(hub_lib, "SL2.1A", ref="U4", tag="u4_usb_hub")
    set_meta(
        u4,
        mpn="SL2.1A",
        lcsc="C192893",
        jlc_class="Extended",
        datasheet="https://datasheet.lcsc.com/datasheet/pdf/df332af74440545569134d5952707942.pdf?productCode=C192893",
        notes=(
            "USB 2.0 hub; 12MHz 20pF crystal requires NO external load caps; "
            "4.7uF+100nF close to VDD33(13) and VDD18(14)"
        ),
    )
    return u4


def make_ch340n_u8():
    """Build datasheet-verified 8-pin WCH CH340N USB-UART bridge part."""
    uart_lib = SchLib(name="Interface_USB_Custom", tool=SKIDL)
    uart_lib.filename = "Interface_USB_Custom"

    tmpl = SkidlPart(
        name="CH340N",
        ref_prefix="U",
        dest=LIBRARY,
        value="CH340N",
        footprint="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
        description="WCH CH340N crystal-less USB to UART bridge, SOP-8",
    )
    # Pinout per CH340DS1 v3D p. 1-2 (SOP-8).
    pin_defs = [
        (1, "UD+", pin_types.BIDIR),
        (2, "UD-", pin_types.BIDIR),
        (3, "GND", pin_types.PWRIN),
        (4, "RTS#", pin_types.OUTPUT),
        (5, "VCC", pin_types.PWRIN),
        (6, "TXD", pin_types.OUTPUT),
        (7, "RXD", pin_types.INPUT),
        (8, "V3", pin_types.PWROUT),
    ]
    for num, name, func in pin_defs:
        tmpl += Pin(num=num, name=name, func=func)

    uart_lib += tmpl
    u8 = Part(uart_lib, "CH340N", ref="U8", tag="u8_ch340n")
    set_meta(
        u8,
        mpn="CH340N",
        lcsc="C2977777",
        jlc_class="Extended",
        datasheet="https://datasheet.lcsc.com/datasheet/pdf/a3b2ca2c7638da2635df3f5b1d90bcc0.pdf?productCode=C2977777",
        notes="5V supply on VCC(5) + 100nF decoupling on V3(8) to GND; direct D+/D- to hub",
    )
    return u8


@subcircuit
def usb_c_and_hub(
    vbus,
    vbus_fused,
    p3v3,
    pa11,
    pa12,
    ch_dp,
    ch_dm,
    gnd,
    usb_diff_cls,
    pwr_cls,
):
    """USB-C 16P receptacle, ESD, polyfuse, SL2.1A USB 2.0 hub, and MCU USB clamp."""
    usb_dp = Net("USB_DP")
    usb_dm = Net("USB_DM")
    mcu_dp_hub = Net("MCU_DP_HUB")
    mcu_dm_hub = Net("MCU_DM_HUB")
    for diff_n in (usb_dp, usb_dm, mcu_dp_hub, mcu_dm_hub, ch_dp, ch_dm):
        diff_n.netclasses = usb_diff_cls

    hub_vcc5 = Net("HUB_VCC5")
    hub_3v3 = Net("HUB_3V3")
    hub_1v8 = Net("HUB_1V8")
    for pn in (hub_vcc5, hub_3v3, hub_1v8):
        pn.netclasses = pwr_cls
        pn.drive = POWER

    cc1 = Net("USB_CC1")
    cc2 = Net("USB_CC2")

    j2 = Part(
        "Connector",
        "USB_C_Receptacle_USB2.0_16P",
        ref="J2",
        value="USB2.0_16P",
        footprint="Connector_USB:USB_C_Receptacle_HCTL_HC-TYPE-C-16P-01A",
        tag="j2_usbc",
    )
    set_meta(
        j2,
        mpn="HC-TYPE-C-16P-01A",
        lcsc="C2894897",
        jlc_class="Extended",
        silkscreen="USB-C",
    )
    for pin_id in ("A4", "A9", "B4", "B9"):
        vbus += j2[pin_id]
    for pin_id in ("A1", "A12", "B1", "B12", "SH"):
        gnd += j2[pin_id]
    usb_dp += j2["A6"], j2["B6"]
    usb_dm += j2["A7"], j2["B7"]
    cc1 += j2["A5"]
    cc2 += j2["B5"]
    j2["A8"] += builtins.NC
    j2["B8"] += builtins.NC

    r_0402_5k1 = Part(
        "Device",
        "R_Small",
        dest=TEMPLATE,
        value="5k1",
        footprint="Resistor_SMD:R_0402_1005Metric",
    )
    set_meta(r_0402_5k1, mpn="0402WGF5101TCE", lcsc="C25905", jlc_class="Basic")
    r2 = r_0402_5k1(ref="R2", tag="r2_cc1")
    r3 = r_0402_5k1(ref="R3", tag="r3_cc2")
    cc1 & r2 & gnd
    cc2 & r3 & gnd

    c_0402_100n = Part(
        "Device",
        "C_Small",
        dest=TEMPLATE,
        value="100nF",
        footprint="Capacitor_SMD:C_0402_1005Metric",
    )
    set_meta(c_0402_100n, mpn="CL05B104KB54PNC", lcsc="C307331", jlc_class="Basic")

    c_0603_4u7 = Part(
        "Device",
        "C_Small",
        dest=TEMPLATE,
        value="4.7uF",
        footprint="Capacitor_SMD:C_0603_1608Metric",
    )
    set_meta(c_0603_4u7, mpn="CL10A475KO8NNNC", lcsc="C19666", jlc_class="Basic")

    # Local VBUS bypass right at J2/U5.5 ahead of F1 polyfuse.
    c19 = c_0402_100n(ref="C19", tag="c19_vbus")
    set_meta(c19, notes="Local VBUS decoupling ahead of F1 and adjacent to U5.5 (VP)")
    vbus & c19 & gnd

    # SRV05-4 Option 1 flow-through: IO1/IO4 (1,6)=D+, VN (2)=GND, IO2/IO3 (3,4)=D-, VP (5)=VBUS.
    u5 = Part(
        "Power_Protection",
        "SRV05-4",
        ref="U5",
        value="SRV05-4",
        footprint="Package_TO_SOT_SMD:SOT-23-6",
        tag="u5_esd",
    )
    set_meta(u5, mpn="SRV05-4A", lcsc="C20615829", jlc_class="Preferred Extended")
    usb_dp += u5[1], u5[6]
    gnd += u5[2]
    usb_dm += u5[3], u5[4]
    vbus += u5[5]

    f1 = Part(
        "Device",
        "Polyfuse",
        ref="F1",
        value="500mA Hold",
        footprint="Fuse:Fuse_1206_3216Metric",
        tag="f1_polyfuse",
    )
    set_meta(f1, mpn="JK-NSMD050", lcsc="C561575", jlc_class="Extended")
    vbus & f1 & vbus_fused

    # SL2.1A USB 2.0 4-port hub (U4).
    u4 = make_sl21a_u4()
    usb_dm += u4[9]
    usb_dp += u4[10]
    mcu_dm_hub += u4[7]
    mcu_dp_hub += u4[8]
    ch_dm += u4[5]
    ch_dp += u4[6]
    for unused_pin in (1, 2, 3, 4):
        u4[unused_pin] += builtins.NC
    gnd += u4[12]

    # RC-filtered 5 V supply to SL2.1A pin 11 + internal 3.3 V / 1.8 V LDO decoupling.
    r29 = Part(
        "Device",
        "R_Small",
        ref="R29",
        value="4.7R",
        footprint="Resistor_SMD:R_0603_1608Metric",
        tag="r29_hub_vcc5",
    )
    set_meta(r29, mpn="0603WAF470KT5E", lcsc="C23164", jlc_class="Basic")
    vbus_fused & r29 & hub_vcc5
    hub_vcc5 += u4[11]
    c24 = c_0603_4u7(ref="C24", tag="c24_hub_vcc5")
    c25 = c_0402_100n(ref="C25", tag="c25_hub_vcc5")
    hub_vcc5 & (c24 | c25) & gnd

    hub_3v3 += u4[13]
    c26 = c_0603_4u7(ref="C26", tag="c26_hub_3v3")
    c27 = c_0402_100n(ref="C27", tag="c27_hub_3v3")
    hub_3v3 & (c26 | c27) & gnd

    hub_1v8 += u4[14]
    c28 = c_0603_4u7(ref="C28", tag="c28_hub_1v8")
    c29 = c_0402_100n(ref="C29", tag="c29_hub_1v8")
    hub_1v8 & (c28 | c29) & gnd

    # 12 MHz 20 pF crystal for SL2.1A (per datasheet: NO external load capacitors).
    hub_xin = Net("HUB_XIN")
    hub_xout = Net("HUB_XOUT")
    hub_xin += u4[16]
    hub_xout += u4[15]

    y2 = Part(
        "Device",
        "Crystal_GND24_Small",
        ref="Y2",
        value="12MHz",
        footprint="Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
        tag="y2_hub_xtal",
    )
    set_meta(
        y2,
        mpn="K3A120002010",
        lcsc="C368730",
        jlc_class="Extended",
        notes="12MHz 20pF +-20ppm for SL2.1A (SL2.1A has internal load caps; do NOT fit C_load)",
    )
    hub_xin += y2[1]
    hub_xout += y2[3]
    gnd += y2[2], y2[4]

    # Port 1 MCU protection: BAT54C 3.3 V clamp + 47R series resistors to PA11/PA12.
    d5 = Part(
        "Diode",
        "BAT54C",
        ref="D5",
        value="BAT54C",
        footprint="Package_TO_SOT_SMD:SOT-23",
        tag="d5_clamp",
    )
    set_meta(d5, mpn="BAT54C", lcsc="C22466350", jlc_class="Preferred Extended")
    mcu_dm_hub += d5[1]
    mcu_dp_hub += d5[2]
    p3v3 += d5[3]

    r_usb = Part(
        "Device",
        "R_Small",
        dest=TEMPLATE,
        value="47R",
        footprint="Resistor_SMD:R_0402_1005Metric",
    )
    set_meta(r_usb, mpn="0402WGF470JTCE", lcsc="C25118", jlc_class="Preferred Extended")
    r16 = r_usb(ref="R16", tag="r16_dm")
    r17 = r_usb(ref="R17", tag="r17_dp")
    mcu_dm_hub & r16 & pa11
    mcu_dp_hub & r17 & pa12

    # Optional external FS D+ pull-up (DNP; PY32F071 integrates internal D+ pull-up).
    r1 = Part(
        "Device",
        "R_Small",
        ref="R1",
        value="1k5",
        footprint="Resistor_SMD:R_0402_1005Metric",
        tag="r1_dp_pu",
    )
    set_meta(
        r1,
        mpn="0402WGF1501TCE",
        lcsc="C25867",
        jlc_class="Basic",
        dnp=True,
        notes="Optional external USB FS D+ pull-up (PY32F071 has internal pull-up)",
    )
    mcu_dp_hub & r1 & p3v3


@subcircuit
def usb_uart_bridge(vbus_fused, ch_dp, ch_dm, mcu_rx, mcu_tx, gnd):
    """CH340N crystal-less USB-to-UART bridge connected to Hub Port 2 & USART3."""
    u8 = make_ch340n_u8()
    ch_dp += u8[1]
    ch_dm += u8[2]
    gnd += u8[3]
    u8[4] += builtins.NC
    vbus_fused += u8[5]

    c_0402_100n = Part(
        "Device",
        "C_Small",
        dest=TEMPLATE,
        value="100nF",
        footprint="Capacitor_SMD:C_0402_1005Metric",
    )
    set_meta(c_0402_100n, mpn="CL05B104KB54PNC", lcsc="C307331", jlc_class="Basic")

    c30 = c_0402_100n(ref="C30", tag="c30_ch340_vcc")
    vbus_fused & c30 & gnd

    ch_v3 = Net("CH340_V3")
    ch_v3.drive = POWER
    ch_v3 += u8[8]
    c31 = c_0402_100n(ref="C31", tag="c31_ch340_v3")
    ch_v3 & c31 & gnd

    ch_txd = Net("CH340_TXD")
    ch_rxd = Net("CH340_RXD")
    ch_txd += u8[6]
    ch_rxd += u8[7]

    r_1k = Part(
        "Device",
        "R_Small",
        dest=TEMPLATE,
        value="1k",
        footprint="Resistor_SMD:R_0402_1005Metric",
    )
    set_meta(r_1k, mpn="0402WGF1001TCE", lcsc="C11702", jlc_class="Basic")
    r27 = r_1k(ref="R27", tag="r27_uart_rx")
    r28 = r_1k(ref="R28", tag="r28_uart_tx")
    set_meta(
        r27, notes="1k current-limiting resistor CH340N TXD -> PY32 PB0 (USART3_RX)"
    )
    set_meta(
        r28, notes="1k current-limiting resistor PY32 PB2 (USART3_TX) -> CH340N RXD"
    )
    ch_txd & r27 & mcu_rx
    mcu_tx & r28 & ch_rxd


@subcircuit
def power_supply(
    vbus_fused,
    vin,
    ldo_5v,
    p5v_local,
    p5v_stack,
    p5v,
    p3v3,
    vcca,
    gnd,
):
    """5 V dual-TPS2116 mux tree, 7-12 V barrel LDO, STACK PWR jumper, 3.3 V clamp, VCCA."""
    c_0402_100n = Part(
        "Device",
        "C_Small",
        dest=TEMPLATE,
        value="100nF",
        footprint="Capacitor_SMD:C_0402_1005Metric",
    )
    set_meta(c_0402_100n, mpn="CL05B104KB54PNC", lcsc="C307331", jlc_class="Basic")

    c_0805_1u = Part(
        "Device",
        "C_Small",
        dest=TEMPLATE,
        value="1uF",
        footprint="Capacitor_SMD:C_0805_2012Metric",
    )
    set_meta(c_0805_1u, mpn="CL21B105KBFNNNE", lcsc="C28323", jlc_class="Basic")

    r_10k_tpl = Part(
        "Device",
        "R_Small",
        dest=TEMPLATE,
        value="10k",
        footprint="Resistor_SMD:R_0402_1005Metric",
    )
    set_meta(r_10k_tpl, mpn="0402WGF1002TCE", lcsc="C25744", jlc_class="Basic")

    r_3k3_tpl = Part(
        "Device",
        "R_Small",
        dest=TEMPLATE,
        value="3k3",
        footprint="Resistor_SMD:R_0402_1005Metric",
    )
    set_meta(r_3k3_tpl, mpn="0402WGF3301TCE", lcsc="C25890", jlc_class="Basic")

    r_100k_tpl = Part(
        "Device",
        "R_Small",
        dest=TEMPLATE,
        value="100k",
        footprint="Resistor_SMD:R_0402_1005Metric",
    )
    set_meta(r_100k_tpl, mpn="0402WGF1003TCE", lcsc="C25741", jlc_class="Basic")

    # Mux #1 (U7): LDO_5V (VIN1 priority) / VBUS_FUSED (VIN2) -> +5V_LOCAL.
    mux1_pr1 = Net("MUX1_PR1")
    mux1_st = Net("MUX1_ST")

    u7 = Part(
        "Power_Management",
        "TPS2116DRL",
        ref="U7",
        value="TPS2116DRLR",
        footprint="Package_TO_SOT_SMD:SOT-583-8",
        tag="u7_pwr_mux1",
    )
    set_meta(
        u7,
        mpn="TPS2116DRLR",
        lcsc="C3235557",
        jlc_class="Extended",
        notes="VIN-priority mux (LDO_5V vs VBUS_FUSED -> +5V_LOCAL); true reverse-current blocking",
    )
    u7[7].func = pin_types.PASSIVE
    gnd += u7[1]
    p5v_local += u7[2], u7[7]
    ldo_5v += u7[3], u7[5]
    mux1_pr1 += u7[4]
    vbus_fused += u7[6]
    mux1_st += u7[8]

    r21 = r_10k_tpl(ref="R21", tag="r21_mux1_top")
    r22 = r_3k3_tpl(ref="R22", tag="r22_mux1_bot")
    r23 = r_100k_tpl(ref="R23", tag="r23_mux1_hyst")
    ldo_5v & r21 & mux1_pr1 & r22 & gnd
    mux1_st & r23 & mux1_pr1

    c20 = c_0805_1u(ref="C20", tag="c20_vbus_fused")
    set_meta(c20, notes="1uF 0805 VBUS_FUSED cap adjacent to U7.6 (VIN2)")
    vbus_fused & c20 & gnd

    c22 = c_0805_1u(ref="C22", tag="c22_ldo_5v")
    set_meta(c22, notes="1uF 0805 LDO_5V cap beside U7.3 (VIN1)")
    ldo_5v & c22 & gnd

    # Mux #2 (U9): +5V_LOCAL (VIN1 priority) / +5V_STACK (VIN2) -> +5V.
    mux2_pr1 = Net("MUX2_PR1")
    mux2_st = Net("MUX2_ST")

    u9 = Part(
        "Power_Management",
        "TPS2116DRL",
        ref="U9",
        value="TPS2116DRLR",
        footprint="Package_TO_SOT_SMD:SOT-583-8",
        tag="u9_pwr_mux2",
    )
    set_meta(
        u9,
        mpn="TPS2116DRLR",
        lcsc="C3235557",
        jlc_class="Extended",
        notes="Local-priority mux (+5V_LOCAL vs +5V_STACK -> +5V); prevents M4/M7 backfeed",
    )
    u9[7].func = pin_types.PASSIVE
    gnd += u9[1]
    p5v += u9[2], u9[7]
    p5v_local += u9[3], u9[5]
    mux2_pr1 += u9[4]
    p5v_stack += u9[6]
    mux2_st += u9[8]

    r24 = r_10k_tpl(ref="R24", tag="r24_mux2_top")
    r25 = r_3k3_tpl(ref="R25", tag="r25_mux2_bot")
    r26 = r_100k_tpl(ref="R26", tag="r26_mux2_hyst")
    p5v_local & r24 & mux2_pr1 & r25 & gnd
    mux2_st & r26 & mux2_pr1

    c32 = c_0805_1u(ref="C32", tag="c32_5v_local")
    p5v_local & c32 & gnd

    c33 = c_0402_100n(ref="C33", tag="c33_5v_stack")
    p5v_stack & c33 & gnd

    # J3 STACK PWR 2-pin right-angle jumper (+5V_LOCAL <-> +5V_STACK), top edge.
    j3 = Part(
        "Connector_Generic",
        "Conn_01x02",
        ref="J3",
        value="STACK PWR",
        footprint="Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Horizontal",
        tag="j3_stack_pwr",
    )
    set_meta(
        j3,
        jlc_class="Manual THT",
        silkscreen="STACK PWR",
        notes=(
            "Top-edge right-angle jumper; fit shunt to power Bravo stack from M7 "
            "USB-C/VIN, remove shunt to isolate M7 when M4 FTDI USB is also plugged in"
        ),
    )
    p5v_local += j3[1]
    p5v_stack += j3[2]

    # VIN barrel jack (J4 Manual THT) + reverse diode D1 + LDL1117S50R (U3) -> LDO_5V.
    vin_raw = Net("VIN_RAW")

    j4 = Part(
        "Connector",
        "Barrel_Jack_Switch",
        ref="J4",
        value="Barrel 7-12V",
        footprint="Connector_BarrelJack:BarrelJack_Horizontal",
        tag="j4_barrel",
    )
    set_meta(
        j4,
        jlc_class="Manual THT",
        silkscreen="7-12V VIN",
        notes="7-12V DC barrel jack (center positive); auto-priority via U7",
    )
    vin_raw += j4[1]
    gnd += j4[2], j4[3]

    d1 = Part(
        "Diode",
        "1N4007",
        ref="D1",
        value="1N4007",
        footprint="Diode_SMD:D_SMA",
        tag="d1_vin_prot",
    )
    set_meta(d1, mpn="M7", lcsc="C95872", jlc_class="Basic")
    vin_raw & d1["A K"] & vin

    c13 = Part(
        "Device",
        "C_Small",
        ref="C13",
        value="10uF",
        footprint="Capacitor_SMD:C_1206_3216Metric",
        tag="c13_vin",
    )
    set_meta(c13, mpn="CL31A106KBHNNNE", lcsc="C13585", jlc_class="Basic")
    vin & c13 & gnd

    u3 = Part(
        "Regulator_Linear",
        "AMS1117-5.0",
        ref="U3",
        value="LDL1117S50R",
        footprint="Package_TO_SOT_SMD:SOT-223-3_TabPin2",
        tag="u3_ldo5v",
    )
    set_meta(
        u3,
        mpn="LDL1117S50R",
        lcsc="C970558",
        jlc_class="Extended",
        datasheet="https://datasheet.lcsc.com/datasheet/pdf/a589b115309d7d996b31faa71e6a252c.pdf?productCode=C970558",
        notes="5V 1.2A ceramic-stable LDO driving LDO_5V; 7-12V max VIN",
    )
    vin += u3["VI"]
    gnd += u3["GND"]
    ldo_5v += u3["VO"]

    c14 = Part(
        "Device",
        "C_Small",
        ref="C14",
        value="4.7uF",
        footprint="Capacitor_SMD:C_0603_1608Metric",
        tag="c14_u3_out",
    )
    set_meta(
        c14,
        mpn="CL10A475KO8NNNC",
        lcsc="C19666",
        jlc_class="Basic",
        notes="4.7uF 0603 ceramic output cap on LDO_5V",
    )
    ldo_5v & c14 & gnd

    # +5V decoupling and indicator LED.
    c9 = c_0402_100n(ref="C9", tag="c9_5v")
    c11 = c_0402_100n(ref="C11", tag="c11_5v")
    p5v & (c9 | c11) & gnd

    r12 = Part(
        "Device",
        "R_Small",
        ref="R12",
        value="5k1",
        footprint="Resistor_SMD:R_0402_1005Metric",
        tag="r12_led5v",
    )
    set_meta(r12, mpn="0402WGF5101TCE", lcsc="C25905", jlc_class="Basic")

    d3 = Part(
        "Device",
        "LED",
        ref="D3",
        value="RED LED",
        footprint="LED_SMD:LED_0805_2012Metric",
        tag="d3_led5v",
    )
    set_meta(d3, mpn="NCD0805R1", lcsc="C84256", jlc_class="Basic", silkscreen="5V")
    p5v & r12 & d3["A K"] & gnd

    # 3.3 V LDO (MIC5504-3.3YM5) and +3V3 decoupling / indicator / active clamp.
    u2 = Part(
        "Regulator_Linear",
        "MIC5504-3.3YM5",
        ref="U2",
        value="MIC5504-3.3YM5",
        footprint="Package_TO_SOT_SMD:SOT-23-5",
        tag="u2_ldo3v3",
    )
    set_meta(
        u2,
        mpn="TPMIC5504-3.3YM5",
        lcsc="C3021093",
        jlc_class="Extended",
        datasheet="https://datasheet.lcsc.com/datasheet/pdf/8107a61d4df8eddded04ee10f90958e9.pdf?productCode=C3021093",
    )
    p5v += u2["VIN"], u2["EN"]
    gnd += u2["GND"]
    u2["NC"] += builtins.NC
    p3v3 += u2["VOUT"]

    c12 = c_0805_1u(ref="C12", tag="c12_3v3")
    p3v3 & c12 & gnd

    r14 = Part(
        "Device",
        "R_Small",
        ref="R14",
        value="2k",
        footprint="Resistor_SMD:R_0402_1005Metric",
        tag="r14_led3v3",
    )
    set_meta(r14, mpn="0402WGF2001TCE", lcsc="C4109", jlc_class="Basic")

    d4 = Part(
        "Device",
        "LED",
        ref="D4",
        value="RED LED",
        footprint="LED_SMD:LED_0805_2012Metric",
        tag="d4_led3v3",
    )
    set_meta(d4, mpn="NCD0805R1", lcsc="C84256", jlc_class="Basic", silkscreen="3V3")
    p3v3 & r14 & d4["A K"] & gnd

    clamp_k = Net("CLAMP_K")
    clamp_ref = Net("CLAMP_REF")

    u6 = Part(
        "Reference_Voltage",
        "TL432DBZ",
        ref="U6",
        value="CJ431",
        footprint="Package_TO_SOT_SMD:SOT-23",
        tag="u6_clamp431",
    )
    set_meta(
        u6,
        mpn="CJ431",
        lcsc="C3113",
        jlc_class="Basic",
        datasheet="https://datasheet.lcsc.com/datasheet/pdf/dca1b312f3e4467c9202db2f691d7926.pdf?productCode=C3113",
        notes="Active +3V3 shunt clamp @ 3.48V nom sinks 5V USB TX clamp current via D5",
    )
    clamp_ref += u6[1]
    clamp_k += u6[2]
    gnd += u6[3]

    r20 = Part(
        "Device",
        "R_Small",
        ref="R20",
        value="4.7R",
        footprint="Resistor_SMD:R_0603_1608Metric",
        tag="r20_clamp_damp",
    )
    set_meta(r20, mpn="0603WAF470KT5E", lcsc="C23164", jlc_class="Basic")
    p3v3 & r20 & clamp_k

    r18 = Part(
        "Device",
        "R_Small",
        ref="R18",
        value="2k",
        footprint="Resistor_SMD:R_0402_1005Metric",
        tag="r18_clamp_top",
    )
    set_meta(r18, mpn="0402WGF2001TCE", lcsc="C4109", jlc_class="Basic")

    r19 = Part(
        "Device",
        "R_Small",
        ref="R19",
        value="5k1",
        footprint="Resistor_SMD:R_0402_1005Metric",
        tag="r19_clamp_bot",
    )
    set_meta(r19, mpn="0402WGF5101TCE", lcsc="C25905", jlc_class="Basic")
    clamp_k & r18 & clamp_ref & r19 & gnd

    # Feed VCCA directly from +5V through a ferrite bead so |VCC - VCCA| << 300 mV.
    fb1 = Part(
        "Device",
        "FerriteBead_Small",
        ref="FB1",
        value="600R@100MHz",
        footprint="Inductor_SMD:L_0603_1608Metric",
        tag="fb1_vcca",
    )
    set_meta(fb1, mpn="GZ1608D601TF", lcsc="C1002", jlc_class="Basic")
    p5v & fb1 & vcca


@subcircuit
def mcu_core(
    p5v,
    vcca,
    gnd,
    mcu_rst,
    boot0,
    pa_nets,
    pb_nets,
    pc_nets,
    pf_nets,
):
    """PY32F071R1BU6TR MCU, decoupling, 24 MHz HSE crystal, reset, and BOOT0."""
    u1 = make_py32f071_u1()

    p5v += u1[32], u1[64]
    vcca += u1[13]
    gnd += u1[12], u1[31], u1[63], u1[65]

    c_0402_100n = Part(
        "Device",
        "C_Small",
        dest=TEMPLATE,
        value="100nF",
        footprint="Capacitor_SMD:C_0402_1005Metric",
    )
    set_meta(c_0402_100n, mpn="CL05B104KB54PNC", lcsc="C307331", jlc_class="Basic")

    c1 = c_0402_100n(ref="C1", tag="c1_vcc")
    c2 = c_0402_100n(ref="C2", tag="c2_vcc")
    c17 = Part(
        "Device",
        "C_Small",
        ref="C17",
        value="1uF",
        footprint="Capacitor_SMD:C_0805_2012Metric",
        tag="c17_vcc_bulk",
    )
    set_meta(c17, mpn="CL21B105KBFNNNE", lcsc="C28323", jlc_class="Basic")
    p5v & (c1 | c2 | c17) & gnd

    c3 = c_0402_100n(ref="C3", tag="c3_vcca")
    vcca & c3 & gnd

    # 24 MHz HSE crystal (<=50R ESR, 12 pF CL) + 18 pF C0G load caps.
    hse_in = Net("HSE_IN")
    hse_out = Net("HSE_OUT")
    hse_in += u1[5]
    hse_out += u1[6]

    y1 = Part(
        "Device",
        "Crystal_GND24_Small",
        ref="Y1",
        value="24MHz",
        footprint="Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",
        tag="y1_hse",
    )
    set_meta(
        y1,
        mpn="X322524MOB4SI",
        lcsc="C70590",
        jlc_class="Extended",
        notes="24MHz 12pF 50R max ESR +-10ppm; PLL x2=48MHz USB, x3=72MHz SYSCLK",
    )
    hse_in += y1[1]
    hse_out += y1[3]
    gnd += y1[2], y1[4]

    c_hse = Part(
        "Device",
        "C_Small",
        dest=TEMPLATE,
        value="18pF",
        footprint="Capacitor_SMD:C_0402_1005Metric",
    )
    set_meta(c_hse, mpn="0402CG180J500NT", lcsc="C1549", jlc_class="Basic")
    c4 = c_hse(ref="C4", tag="c4_hse")
    c5 = c_hse(ref="C5", tag="c5_hse")
    hse_in & c4 & gnd
    hse_out & c5 & gnd

    # NRST pull-up & RC debounce.
    mcu_rst += u1[7]
    r13 = Part(
        "Device",
        "R_Small",
        ref="R13",
        value="5k1",
        footprint="Resistor_SMD:R_0402_1005Metric",
        tag="r13_nrst",
    )
    set_meta(r13, mpn="0402WGF5101TCE", lcsc="C25905", jlc_class="Basic")
    c16 = c_0402_100n(ref="C16", tag="c16_nrst")
    p5v & r13 & mcu_rst & c16 & gnd

    # BOOT0 series resistor & pull-down.
    pf8_boot0 = Net("PF8_BOOT0")
    pf8_boot0.drive = POWER
    pf8_boot0 += u1[60]
    r4 = Part(
        "Device",
        "R_Small",
        ref="R4",
        value="5k1",
        footprint="Resistor_SMD:R_0402_1005Metric",
        tag="r4_boot0",
    )
    set_meta(r4, mpn="0402WGF5101TCE", lcsc="C25905", jlc_class="Basic")

    r15 = Part(
        "Device",
        "R_Small",
        ref="R15",
        value="100k",
        footprint="Resistor_SMD:R_0402_1005Metric",
        tag="r15_boot0_pd",
    )
    set_meta(r15, mpn="0402WGF1003TCE", lcsc="C25741", jlc_class="Basic")
    pf8_boot0 & r4 & boot0 & r15 & gnd

    # Active Port A, B, C, F GPIO pin mappings.
    pa_pin_map = {
        0: 14,
        1: 15,
        2: 16,
        3: 17,
        4: 20,
        5: 21,
        6: 22,
        7: 23,
        8: 41,
        9: 42,
        10: 43,
        11: 44,
        12: 45,
        13: 46,
        14: 49,
        15: 50,
    }
    for idx, pnum in pa_pin_map.items():
        pa_nets[idx] += u1[pnum]

    pb_pin_map = {
        0: 26,
        1: 27,
        2: 28,
        3: 55,
        4: 56,
        8: 61,
        10: 29,
        11: 30,
        12: 33,
        13: 34,
        14: 35,
        15: 36,
    }
    for idx, pnum in pb_pin_map.items():
        pb_nets[idx] += u1[pnum]

    pc_pin_map = {
        0: 8,
        1: 9,
        2: 10,
        3: 11,
        4: 24,
        5: 25,
        6: 37,
        7: 38,
        8: 39,
        9: 40,
        10: 51,
        11: 52,
        12: 53,
        13: 2,
        14: 3,
        15: 4,
    }
    for idx, pnum in pc_pin_map.items():
        pc_nets[idx] += u1[pnum]

    pf_pin_map = {
        3: 18,
        4: 19,
        5: 47,
        6: 48,
        7: 54,
        9: 1,
    }
    for idx, pnum in pf_pin_map.items():
        pf_nets[idx] += u1[pnum]

    # Intentionally unused pins: PB5(57), PB6(58), PB7(59), PB9(62).
    for unused_pin in (57, 58, 59, 62):
        u1[unused_pin] += builtins.NC

    return u1


@subcircuit
def spi_expanders(
    p5v,
    gnd,
    sck,
    miso,
    mosi,
    cs_ab,
    cs_add,
    mcp_nrst,
    a_nets,
    b_nets,
    add_nets,
):
    """Dual MCP23S17T-E/SS 16-bit SPI expanders for A0-7/B0-7 (U10) and ADD0-15 (U11)."""
    c_0402_100n = Part(
        "Device",
        "C_Small",
        dest=TEMPLATE,
        value="100nF",
        footprint="Capacitor_SMD:C_0402_1005Metric",
    )
    set_meta(c_0402_100n, mpn="CL05B104KB54PNC", lcsc="C307331", jlc_class="Basic")

    r_10k = Part(
        "Device",
        "R_Small",
        dest=TEMPLATE,
        value="10k",
        footprint="Resistor_SMD:R_0402_1005Metric",
    )
    set_meta(r_10k, mpn="0402WGF1002TCE", lcsc="C25744", jlc_class="Basic")

    r30 = r_10k(ref="R30", tag="r30_cs_ab_pu")
    r31 = r_10k(ref="R31", tag="r31_cs_add_pu")
    r32 = r_10k(ref="R32", tag="r32_mcp_rst_pu")
    p5v & r30 & cs_ab
    p5v & r31 & cs_add
    p5v & r32 & mcp_nrst

    u10 = Part(
        "Interface_Expansion",
        "MCP23S17x-x-SS",
        ref="U10",
        value="MCP23S17T-E/SS",
        footprint="Package_SO:SSOP-28_5.3x10.2mm_P0.65mm",
        tag="u10_exp_ab",
    )
    set_meta(
        u10,
        mpn="MCP23S17T-E/SS",
        lcsc="C128577",
        jlc_class="Extended",
        datasheet="https://datasheet.lcsc.com/datasheet/pdf/4d3b1e9ec84b4ae2a51dedd9e4a0ee55.pdf?productCode=C128577",
        notes="SPI Expander #1 (addr 0b000): GPA=A0-7, GPB=B0-7",
    )
    # Pin 14 (SO) is tri-state when ~CS is high; KiCad stock symbol marks it OUTPUT.
    u10[14].func = pin_types.TRISTATE
    p5v += u10[9]
    gnd += u10[10], u10[15], u10[16], u10[17]
    cs_ab += u10[11]
    sck += u10[12]
    mosi += u10[13]
    miso += u10[14]
    mcp_nrst += u10[18]
    u10[19] += builtins.NC
    u10[20] += builtins.NC
    for i in range(8):
        a_nets[i] += u10[21 + i]
        b_nets[i] += u10[1 + i]

    c34 = c_0402_100n(ref="C34", tag="c34_u10_vdd")
    p5v & c34 & gnd

    u11 = Part(
        "Interface_Expansion",
        "MCP23S17x-x-SS",
        ref="U11",
        value="MCP23S17T-E/SS",
        footprint="Package_SO:SSOP-28_5.3x10.2mm_P0.65mm",
        tag="u11_exp_add",
    )
    set_meta(
        u11,
        mpn="MCP23S17T-E/SS",
        lcsc="C128577",
        jlc_class="Extended",
        datasheet="https://datasheet.lcsc.com/datasheet/pdf/4d3b1e9ec84b4ae2a51dedd9e4a0ee55.pdf?productCode=C128577",
        notes="SPI Expander #2 (addr 0b001): GPA=ADD0-7, GPB=ADD8-15",
    )
    u11[14].func = pin_types.TRISTATE
    p5v += u11[9], u11[15]
    gnd += u11[10], u11[16], u11[17]
    cs_add += u11[11]
    sck += u11[12]
    mosi += u11[13]
    miso += u11[14]
    mcp_nrst += u11[18]
    u11[19] += builtins.NC
    u11[20] += builtins.NC
    for i in range(8):
        add_nets[i] += u11[21 + i]
        add_nets[8 + i] += u11[1 + i]

    c35 = c_0402_100n(ref="C35", tag="c35_u11_vdd")
    p5v & c35 & gnd


@subcircuit
def bravo_bus_headers(
    p5v_stack,
    gnd,
    bus_nets,
    add_nets,
    a_nets,
    b_nets,
    ctrl_nets,
    clk_net,
    rx_net,
    tx_net,
    sys_rst_net,
    led_noe_net,
):
    """Bravo 80-pin stacking headers (H701 LH, H702 RH), M3 mounting holes, fiducials."""
    h701 = Part(
        "Connector_Generic",
        "Conn_02x20_Odd_Even",
        ref="H701",
        value="LH",
        footprint="Connector_PinHeader_2.54mm:PinHeader_2x20_P2.54mm_Vertical",
        tag="h701_lh",
    )
    set_meta(
        h701,
        jlc_class="Manual THT",
        silkscreen="LH",
        notes="Bravo Left Header 2x20 stackable (Pin 1 at 6.35, 21.59 mm)",
    )

    h702 = Part(
        "Connector_Generic",
        "Conn_02x20_Odd_Even",
        ref="H702",
        value="RH",
        footprint="Connector_PinHeader_2.54mm:PinHeader_2x20_P2.54mm_Vertical",
        tag="h702_rh",
    )
    set_meta(
        h702,
        jlc_class="Manual THT",
        silkscreen="RH",
        notes="Bravo Right Header 2x20 stackable (Pin 1 at 130.81, 21.59 mm)",
    )

    # Exact Bravo V1.0 M7-Common sheet 2 pinout.
    h701_map = {
        1: gnd,
        2: p5v_stack,
        3: ctrl_nets["TO"],
        4: ctrl_nets["FLZ"],
        5: ctrl_nets["TI"],
        6: ctrl_nets["FLN"],
        7: ctrl_nets["#HI"],
        8: ctrl_nets["FLC"],
        9: ctrl_nets["CI"],
        10: add_nets[0],
        11: ctrl_nets["CO"],
        12: add_nets[1],
        13: ctrl_nets["CEME"],
        14: add_nets[2],
        15: ctrl_nets["TR"],
        16: add_nets[3],
        17: ctrl_nets["#IC"],
        18: add_nets[4],
        19: ctrl_nets["EC"],
        20: add_nets[5],
        21: ctrl_nets["ES"],
        22: add_nets[6],
        23: ctrl_nets["#EO"],
        24: add_nets[7],
        25: ctrl_nets["HI"],
        26: add_nets[8],
        27: ctrl_nets["MI"],
        28: add_nets[9],
        29: ctrl_nets["RI"],
        30: add_nets[10],
        31: ctrl_nets["#RO"],
        32: add_nets[11],
        33: ctrl_nets["#AI"],
        34: add_nets[12],
        35: ctrl_nets["#AO"],
        36: add_nets[13],
        37: ctrl_nets["#BI"],
        38: add_nets[14],
        39: ctrl_nets["#BO"],
        40: add_nets[15],
    }
    for pin_num, net in h701_map.items():
        net += h701[pin_num]

    h702_map = {
        1: bus_nets[0],
        2: a_nets[0],
        3: bus_nets[1],
        4: a_nets[1],
        5: bus_nets[2],
        6: a_nets[2],
        7: bus_nets[3],
        8: a_nets[3],
        9: bus_nets[4],
        10: a_nets[4],
        11: bus_nets[5],
        12: a_nets[5],
        13: bus_nets[6],
        14: a_nets[6],
        15: bus_nets[7],
        16: a_nets[7],
        21: led_noe_net,
        26: b_nets[0],
        28: b_nets[1],
        30: b_nets[2],
        32: b_nets[3],
        33: clk_net,
        34: b_nets[4],
        35: rx_net,
        36: b_nets[5],
        37: tx_net,
        38: b_nets[6],
        39: sys_rst_net,
        40: b_nets[7],
    }
    for pin_num in range(1, 41):
        if pin_num in h702_map:
            h702_map[pin_num] += h702[pin_num]
        else:
            h702[pin_num] += builtins.NC

    # 4x M3 NPTH mounting holes (BoardOnly mechanical parts).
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

    # 4x optical PCB fiducials.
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


@subcircuit
def user_io_and_debug(
    p5v,
    gnd,
    mcu_rst,
    sys_rst,
    boot0,
    clk_net,
    clk_out_net,
    mcu_sysrst_net,
    mcu_led_noe_net,
    led_noe_net,
    manual_clk_net,
    led_status_net,
    swdio,
    swclk,
):
    """SWD header, BOOT/MCU-RST/SYS-RST/Manual-CLK switches, protection resistors, LED."""
    j1 = Part(
        "Connector_Generic",
        "Conn_01x04",
        ref="J1",
        value="SWD",
        footprint="Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Horizontal",
        tag="j1_swd",
    )
    set_meta(
        j1,
        jlc_class="Manual THT",
        silkscreen="SWD 5V! 1:GND 2:CLK 3:DIO 4:5V",
        notes="Recessed 5V SWD right-angle header; requires 5V-tolerant SWD probe",
    )
    gnd += j1[1]
    swclk += j1[2]
    swdio += j1[3]
    p5v += j1[4]

    sw_t = Part(
        "Switch",
        "SW_Push",
        dest=TEMPLATE,
        footprint="Button_Switch_SMD:SW_SPST_TL3342",
    )
    set_meta(sw_t, mpn="TS-1187A-B-A-B", lcsc="C318884", jlc_class="Basic")

    # SW701: Manual Clock (active-HIGH to match Bravo sketches, 10k pull-down + 100nF).
    sw701 = sw_t(ref="SW701", value="MANUAL CLK", tag="sw701_mclk")
    set_meta(sw701, silkscreen="M-CLK")
    p5v & sw701 & manual_clk_net

    r701 = Part(
        "Device",
        "R_Small",
        ref="R701",
        value="10k",
        footprint="Resistor_SMD:R_0402_1005Metric",
        tag="r701_mclk_pd",
    )
    set_meta(r701, mpn="0402WGF1002TCE", lcsc="C25744", jlc_class="Basic")
    c36 = Part(
        "Device",
        "C_Small",
        ref="C36",
        value="100nF",
        footprint="Capacitor_SMD:C_0402_1005Metric",
        tag="c36_mclk_deb",
    )
    set_meta(c36, mpn="CL05B104KB54PNC", lcsc="C307331", jlc_class="Basic")
    manual_clk_net & (r701 | c36) & gnd

    # SW703: Bravo System Reset (#RST active-LOW, 4.7k pull-up + 220R MCU guard).
    sw703 = sw_t(ref="SW703", value="SYS RST", tag="sw703_sys_rst")
    set_meta(sw703, silkscreen="SYS RST")
    gnd & sw703 & sys_rst

    r702 = Part(
        "Device",
        "R_Small",
        ref="R702",
        value="4k7",
        footprint="Resistor_SMD:R_0402_1005Metric",
        tag="r702_sys_rst_pu",
    )
    set_meta(r702, mpn="0402WGF4701TCE", lcsc="C25900", jlc_class="Basic")
    p5v & r702 & sys_rst

    r34 = Part(
        "Device",
        "R_Small",
        ref="R34",
        value="220R",
        footprint="Resistor_SMD:R_0402_1005Metric",
        tag="r34_sysrst_guard",
    )
    set_meta(
        r34,
        mpn="0402WGF2200TCE",
        lcsc="C25091",
        jlc_class="Basic",
        notes="220R guard between PY32 PC12 and #RST bus (prevents push-pull short on SW703)",
    )
    mcu_sysrst_net & r34 & sys_rst

    # R33: 330R series guard between PY32 CLK_OUT (PF6) and Bravo CLK bus.
    r33 = Part(
        "Device",
        "R_Small",
        ref="R33",
        value="330R",
        footprint="Resistor_SMD:R_0402_1005Metric",
        tag="r33_clk_guard",
    )
    set_meta(
        r33,
        mpn="0402WGF3300TCE",
        lcsc="C25104",
        jlc_class="Basic",
        notes="330R series guard limits current if M1 J101 clock jumper is left fitted",
    )
    clk_out_net & r33 & clk_net

    # R35: 220R series guard between PY32 PB8 (TIM16_CH1) and Bravo RH.21 (LED_NOE).
    r35 = Part(
        "Device",
        "R_Small",
        ref="R35",
        value="220R",
        footprint="Resistor_SMD:R_0402_1005Metric",
        tag="r35_led_noe_guard",
    )
    set_meta(
        r35,
        mpn="0402WGF2200TCE",
        lcsc="C25091",
        jlc_class="Basic",
        notes="220R series guard between PY32 PB8 (TIM16_CH1) and RH.21 LED_NOE",
    )
    mcu_led_noe_net & r35 & led_noe_net

    # SW2: MCU Reset (PY32 NRST) & SW3: PY32 BOOT0.
    sw2 = sw_t(ref="SW2", value="MCU RST", tag="sw2_rst")
    set_meta(sw2, silkscreen="MCU RST")
    gnd & sw2 & mcu_rst

    sw3 = sw_t(ref="SW3", value="BOOT", tag="sw3_boot")
    set_meta(
        sw3,
        silkscreen="BOOT",
        notes="Hold BOOT + tap MCU RST (or plug USB-C) for Puya ROM USB-HID ISP",
    )
    p5v & sw3 & boot0

    # Status LED D2 on PF9 (active-LOW via 2.2k R9 to +5V).
    r9 = Part(
        "Device",
        "R_Small",
        ref="R9",
        value="2k2",
        footprint="Resistor_SMD:R_0805_2012Metric",
        tag="r9_d2_led",
    )
    set_meta(r9, mpn="0805W8F2201T5E", lcsc="C17520", jlc_class="Basic")
    d2 = Part(
        "Device",
        "LED",
        ref="D2",
        value="GREEN LED",
        footprint="LED_SMD:LED_0805_2012Metric",
        tag="d2_user_led",
    )
    set_meta(d2, mpn="KT-0805G", lcsc="C2297", jlc_class="Basic", silkscreen="STAT")
    p5v & r9 & d2["A K"] & led_status_net


@subcircuit
def test_points(vbus, ldo_5v, gnd, vcca, p5v_stack, p5v):
    """DNP 1.0 mm PTH validation test points."""
    tp_t = Part(
        "Connector",
        "TestPoint",
        dest=TEMPLATE,
        footprint="TestPoint:TestPoint_Loop_D2.50mm_Drill1.0mm",
    )
    set_meta(
        tp_t,
        mpn="RH-5001",
        lcsc="C5199801",
        jlc_class="Manual THT",
        notes="DNP 1.0mm PTH bench validation test point",
        dnp=True,
    )
    for ref, net, label, tag in (
        ("TP1", vbus, "VBUS", "tp1_vbus"),
        ("TP2", ldo_5v, "LDO_5V", "tp2_ldo_5v"),
        ("TP3", gnd, "GND", "tp3_gnd"),
        ("TP4", vcca, "VCCA", "tp4_vcca"),
        ("TP5", p5v_stack, "+5V_STK", "tp5_5v_stack"),
        ("TP6", p5v, "+5V", "tp6_5v"),
    ):
        tp = tp_t(ref=ref, value=label, tag=tag)
        tp.fields["Silkscreen"] = label
        net += tp[1]


def _cap_uf(value_str: str) -> float:
    """Convert capacitor value string like '100nF' or '4.7uF' into uF."""
    val = value_str.strip().lower()
    if val.endswith("uf"):
        return float(val[:-2])
    if val.endswith("nf"):
        return float(val[:-2]) * 1e-3
    if val.endswith("pf"):
        return float(val[:-2]) * 1e-6
    raise ValueError(f"Unsupported capacitor value: {value_str!r}")


def _total_cap_uf(parts, target_nets) -> float:
    """Sum populated capacitor values (in uF) attached to any net in `target_nets`."""
    net_names = {n.name for n in target_nets}
    return sum(
        _cap_uf(p.value)
        for p in parts
        if p.ref.startswith("C")
        and not getattr(p, "dnp", False)
        and any(getattr(pin.net, "name", None) in net_names for pin in p.pins)
    )


def _natural_ref_key(ref: str) -> tuple[tuple[int, int | str], ...]:
    """Sort designators naturally (e.g., R1, R2, R10 instead of R1, R10, R2)."""
    return tuple(
        (0, int(tok)) if tok.isdigit() else (1, tok)
        for tok in re.split(r"(\d+)", ref.strip())
        if tok
    )


def generate_jlcpcb_bom(file_="jlcpcb_bom.csv", include_tht=False):
    """Export grouped JLCPCB PCBA BOM CSV (Comment,Designator,Footprint,LCSC Part #)."""
    groups = {}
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


def build_circuit():
    """Construct, check, and export the Bravo M7 Rebuild circuit."""
    power_cls = NetClass("Power", priority=1, trace_width=0.6, clearance=0.2)
    usb_diff_cls = NetClass("USB_Diff", priority=2, trace_width=0.3, clearance=0.15)

    vbus = Net("VBUS")
    vbus_fused = Net("VBUS_FUSED")
    vin = Net("VIN")
    ldo_5v = Net("LDO_5V")
    p5v_local = Net("+5V_LOCAL")
    p5v_stack = Net("+5V_STACK")
    p5v = Net("+5V")
    p3v3 = Net("+3V3")
    vcca = Net("VCCA")
    gnd = Net("GND")
    mcu_rst = Net("MCU_RST")
    boot0 = Net("BOOT0")

    for pwr_net in (
        vbus,
        vbus_fused,
        vin,
        ldo_5v,
        p5v_local,
        p5v_stack,
        p5v,
        p3v3,
        vcca,
        gnd,
    ):
        pwr_net.netclasses = power_cls

    for drv_net in (
        vbus,
        vbus_fused,
        vin,
        ldo_5v,
        p5v_local,
        p5v_stack,
        p5v,
        vcca,
        gnd,
        mcu_rst,
    ):
        drv_net.drive = POWER

    ch_dp = Net("CH_DP")
    ch_dm = Net("CH_DM")
    mcu_uart_rx = Net("MCU_UART_RX")
    mcu_uart_tx = Net("MCU_UART_TX")
    spi_sck = Net("SPI2_SCK")
    spi_miso = Net("SPI2_MISO")
    spi_mosi = Net("SPI2_MOSI")
    spi_cs_ab = Net("SPI_CS_AB")
    spi_cs_add = Net("SPI_CS_ADD")
    mcp_nrst = Net("MCP_NRST")
    swdio = Net("SWDIO")
    swclk = Net("SWCLK")
    clk_net = Net("CLK")
    clk_out_net = Net("CLK_OUT")
    rx_net = Net("RX")
    tx_net = Net("TX")
    sys_rst_net = Net("#RST")
    sys_rst_net.drive = POWER
    mcu_sysrst_net = Net("MCU_SYSRST")
    mcu_led_noe_net = Net("MCU_LED_NOE")
    led_noe_net = Net("LED_NOE")
    manual_clk_net = Net("MANUAL_CLK")
    led_status_net = Net("LED_STATUS")

    bus_nets = [Net(f"BUS{i}") for i in range(8)]
    add_nets = [Net(f"ADD{i}") for i in range(16)]
    a_nets = [Net(f"A{i}") for i in range(8)]
    b_nets = [Net(f"B{i}") for i in range(8)]
    ctrl_names = (
        "TO",
        "TI",
        "#HI",
        "CI",
        "CO",
        "CEME",
        "TR",
        "#IC",
        "EC",
        "ES",
        "#EO",
        "HI",
        "MI",
        "RI",
        "#RO",
        "#AI",
        "#AO",
        "#BI",
        "#BO",
        "FLZ",
        "FLN",
        "FLC",
    )
    ctrl_nets = {name: Net(name) for name in ctrl_names}

    pa_nets = {
        0: ctrl_nets["CO"],
        1: ctrl_nets["CEME"],
        2: ctrl_nets["TR"],
        3: ctrl_nets["#IC"],
        4: ctrl_nets["#EO"],
        5: ctrl_nets["HI"],
        6: ctrl_nets["MI"],
        7: ctrl_nets["RI"],
        8: bus_nets[3],
        9: bus_nets[2],
        10: bus_nets[1],
        11: Net("PA11"),
        12: Net("PA12"),
        13: swdio,
        14: swclk,
        15: clk_net,
    }
    pb_nets = {
        0: mcu_uart_rx,
        1: ctrl_nets["#AO"],
        2: mcu_uart_tx,
        3: ctrl_nets["#BI"],
        4: ctrl_nets["#BO"],
        8: mcu_led_noe_net,
        10: spi_cs_add,
        11: mcp_nrst,
        12: spi_cs_ab,
        13: spi_sck,
        14: spi_miso,
        15: spi_mosi,
    }
    pc_nets = {
        0: ctrl_nets["FLZ"],
        1: ctrl_nets["FLN"],
        2: ctrl_nets["FLC"],
        3: ctrl_nets["CI"],
        4: ctrl_nets["#RO"],
        5: ctrl_nets["#AI"],
        6: bus_nets[7],
        7: bus_nets[6],
        8: bus_nets[5],
        9: bus_nets[4],
        10: rx_net,
        11: tx_net,
        12: mcu_sysrst_net,
        13: ctrl_nets["TO"],
        14: ctrl_nets["TI"],
        15: ctrl_nets["#HI"],
    }
    pf_nets = {
        3: ctrl_nets["EC"],
        4: ctrl_nets["ES"],
        5: bus_nets[0],
        6: clk_out_net,
        7: manual_clk_net,
        9: led_status_net,
    }

    usb_c_and_hub(
        vbus,
        vbus_fused,
        p3v3,
        pa_nets[11],
        pa_nets[12],
        ch_dp,
        ch_dm,
        gnd,
        usb_diff_cls,
        power_cls,
        tag="usb",
    )
    usb_uart_bridge(vbus_fused, ch_dp, ch_dm, mcu_uart_rx, mcu_uart_tx, gnd, tag="uart")
    power_supply(
        vbus_fused,
        vin,
        ldo_5v,
        p5v_local,
        p5v_stack,
        p5v,
        p3v3,
        vcca,
        gnd,
        tag="pwr",
    )
    u1 = mcu_core(
        p5v,
        vcca,
        gnd,
        mcu_rst,
        boot0,
        pa_nets,
        pb_nets,
        pc_nets,
        pf_nets,
        tag="mcu",
    )
    spi_expanders(
        p5v,
        gnd,
        spi_sck,
        spi_miso,
        spi_mosi,
        spi_cs_ab,
        spi_cs_add,
        mcp_nrst,
        a_nets,
        b_nets,
        add_nets,
        tag="exp",
    )
    bravo_bus_headers(
        p5v_stack,
        gnd,
        bus_nets,
        add_nets,
        a_nets,
        b_nets,
        ctrl_nets,
        clk_net,
        rx_net,
        tx_net,
        sys_rst_net,
        led_noe_net,
        tag="bus",
    )
    user_io_and_debug(
        p5v,
        gnd,
        mcu_rst,
        sys_rst_net,
        boot0,
        clk_net,
        clk_out_net,
        mcu_sysrst_net,
        mcu_led_noe_net,
        led_noe_net,
        manual_clk_net,
        led_status_net,
        swdio,
        swclk,
        tag="io",
    )
    test_points(vbus, ldo_5v, gnd, vcca, p5v_stack, p5v, tag="tp")

    parts = builtins.default_circuit.parts
    u4 = next(p for p in parts if p.ref == "U4")
    u6 = next(p for p in parts if p.ref == "U6")
    u7 = next(p for p in parts if p.ref == "U7")
    u8 = next(p for p in parts if p.ref == "U8")
    u9 = next(p for p in parts if p.ref == "U9")
    u10 = next(p for p in parts if p.ref == "U10")
    u11 = next(p for p in parts if p.ref == "U11")
    h701 = next(p for p in parts if p.ref == "H701")
    h702 = next(p for p in parts if p.ref == "H702")
    j3 = next(p for p in parts if p.ref == "J3")
    r18 = next(p for p in parts if p.ref == "R18")
    r20 = next(p for p in parts if p.ref == "R20")
    r35 = next(p for p in parts if p.ref == "R35")

    # Sanity assertions verified during ERC().
    erc_assert("len(u1.pins) == 65", "U1 must have all 65 datasheet pins!")
    erc_assert("u1[65].net == gnd", "U1 pad 65 (EP) must connect to GND!")
    erc_assert(
        "u1[13].net == vcca and len(vcca) == 4", "VCCA must feed U1.13+FB1+C3+TP4!"
    )
    erc_assert(
        "u1[57].net == builtins.NC and u1[58].net == builtins.NC and u1[59].net == builtins.NC "
        "and u1[62].net == builtins.NC",
        "U1 unused PB5, PB6, PB7, PB9 pins must be NC!",
    )
    erc_assert(
        "u1[61].net == mcu_led_noe_net and r35.value == '220R'",
        "U1.61 (PB8) must drive MCU_LED_NOE through 220R R35!",
    )
    erc_assert(
        "len(h701.pins) == 40 and len(h702.pins) == 40",
        "H701 and H702 must each have 40 pins!",
    )
    erc_assert(
        "h701[1].net == gnd and h701[2].net == p5v_stack",
        "H701 pins 1/2 must be GND and +5V_STACK!",
    )
    erc_assert(
        "h702[1].net == bus_nets[0] and h702[2].net == a_nets[0] "
        "and h702[21].net == led_noe_net and h702[33].net == clk_net "
        "and h702[39].net == sys_rst_net and h702[40].net == b_nets[7]",
        "H702 RH critical bus pins mismatch!",
    )
    erc_assert(
        "h702[17].net == builtins.NC and h702[18].net == builtins.NC "
        "and h702[19].net == builtins.NC and h702[20].net == builtins.NC "
        "and h702[22].net == builtins.NC "
        "and h702[23].net == builtins.NC and h702[24].net == builtins.NC "
        "and h702[25].net == builtins.NC and h702[27].net == builtins.NC "
        "and h702[29].net == builtins.NC and h702[31].net == builtins.NC",
        "H702 reserved pins must be NC!",
    )
    erc_assert(
        "u10[15].net == gnd and u10[16].net == gnd and u10[17].net == gnd",
        "U10 hardware address must be 0b000!",
    )
    erc_assert(
        "u11[15].net == p5v and u11[16].net == gnd and u11[17].net == gnd",
        "U11 hardware address must be 0b001!",
    )
    erc_assert(
        "u4[12].net == gnd and u4[10].net.name == 'USB_DP' and u4[9].net.name == 'USB_DM'",
        "U4 SL2.1A upstream USB mismatch!",
    )
    erc_assert(
        "u8[1].net == ch_dp and u8[2].net == ch_dm and u8[3].net == gnd and u8[5].net == vbus_fused",
        "U8 CH340N wiring mismatch!",
    )
    erc_assert(
        "u7[2].net == p5v_local and u7[7].net == p5v_local and u9[2].net == p5v and u9[7].net == p5v",
        "U7/U9 power mux outputs mismatch!",
    )
    erc_assert(
        "j3[1].net == p5v_local and j3[2].net == p5v_stack",
        "J3 STACK PWR jumper must bridge +5V_LOCAL and +5V_STACK!",
    )
    erc_assert(
        "u6[2].net != p3v3 and u6[3].net == gnd and r18[1].net == u6[2].net and r20.value == '4.7R'",
        "U6 CJ431 clamp topology mismatch!",
    )
    hub_vcc5_net = u4[11].net
    erc_assert(
        "_total_cap_uf(parts, (vbus, vbus_fused, hub_vcc5_net, p5v_local, p5v, vcca, p3v3)) < 10.0",
        "Total populated USB-side capacitance must stay < 10.0 uF USB inrush limit!",
    )
    erc_assert(
        "1.0 <= _total_cap_uf(parts, (ldo_5v,)) <= 22.0",
        "Populated LDO_5V capacitance must stay within [1.0, 22.0] uF!",
    )

    ERC()
    generate_netlist(file_="bravo_m7.net")
    generate_xml(file_="bravo_m7_bom.xml")
    bom_rows = generate_jlcpcb_bom(file_="jlcpcb_bom.csv", include_tht=False)

    from bravo_m7_sch import generate_m7_schematic, sb

    sch_path = generate_m7_schematic(
        parts_meta=sb.load_skidl_parts_metadata(), export_pdf=True
    )
    print(f"Generated schematic: {sch_path} & {sch_path.with_suffix('.pdf')}")

    dnp_parts = [p for p in parts if getattr(p, "dnp", False)]
    tht_parts = [
        p
        for p in parts
        if not getattr(p, "dnp", False) and "THT" in p.fields.get("JLCPCB_Class", "")
    ]
    smt_parts = [
        p
        for p in parts
        if not getattr(p, "dnp", False)
        and not getattr(p, "exclude_from_bom", False)
        and "THT" not in p.fields.get("JLCPCB_Class", "")
    ]
    other_parts = [
        p
        for p in parts
        if not getattr(p, "dnp", False) and getattr(p, "exclude_from_bom", False)
    ]

    usb_cap = _total_cap_uf(
        parts, (vbus, vbus_fused, hub_vcc5_net, p5v_local, p5v, vcca, p3v3)
    )
    print(
        f"Bravo M7 Summary: {len(parts)} total parts "
        f"({len(smt_parts)} populated SMT, {len(tht_parts)} Manual THT, "
        f"{len(other_parts)} mechanical/fiducials, {len(dnp_parts)} DNP), "
        f"{len(builtins.default_circuit.nets)} nets, {bom_rows} JLCPCB BOM rows, "
        f"USB-side C={usb_cap:.2f} uF."
    )
    _ = (u1, u4, u6, u7, u8, u9, u10, u11, h701, h702, j3, r18, r20, r35)


if __name__ == "__main__":
    build_circuit()
