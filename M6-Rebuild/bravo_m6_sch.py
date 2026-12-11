#!/usr/bin/env python3
"""Generate a clean, wired single-sheet A3 KiCad 10 schematic for Bravo M6 SMD."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

_M6_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _M6_DIR.parent
_SCH_SCRIPTS_DIR = (
    _REPO_ROOT / ".agents" / "skills" / "kicad-schematic-layout" / "scripts"
)
if str(_SCH_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCH_SCRIPTS_DIR))

import sch_builder as sb
from bravo_m6 import BUFFER_CHANNELS, LED_SPECS, LH_PIN_MAP, RH_PIN_MAP

_DEFAULT_NET_PATH = _M6_DIR / "bravo_m6.net"
_DEFAULT_SCH_PATH = _M6_DIR / "bravo_m6.kicad_sch"

# Map signal name -> (led_ref, res_ref, color, mode)
_SIG_TO_LED: dict[str, tuple[str, str, str, str]] = {
    sig: (led_ref, res_ref, color, mode)
    for led_ref, res_ref, sig, color, mode in LED_SPECS
}


def _snap(val: float, step: float = 1.27) -> float:
    return round(val / step) * step


def _place_headers_zone(b: sb.SchematicBuilder) -> None:
    """Place H601 (LH) and H602 (RH) 2x20 stacking bus headers."""
    b.section_box(
        "1. BRAVO 80-PIN STACKING BUS (H601 LH / H602 RH)",
        15.24,
        17.78,
        88.90,
        165.10,
    )

    for ref, cy, pin_map in (
        ("H601", 55.88, LH_PIN_MAP),
        ("H602", 129.54, RH_PIN_MAP),
    ):
        cx = 50.80
        b.place(
            ref,
            cx,
            cy,
            ref_offset=(0.0, -29.21),
            val_offset=(0.0, 27.94),
            ref_justify="center",
            val_justify="center",
        )
        for pin_num in range(1, 41):
            px, py = b.pin(ref, pin_num)
            net_name = pin_map[pin_num]
            is_odd = pin_num % 2 == 1
            if net_name is None:
                b.no_connect((px, py))
                continue
            if is_odd:
                x_end = _snap(px - 7.62)
                b.wire((px, py), (x_end, py))
                if net_name == "GND":
                    b.power("GND", x_end, py, angle=0)
                else:
                    b.label(net_name, x_end, py, justify="left bottom")
            else:
                x_end = _snap(px + 7.62)
                b.wire((px, py), (x_end, py))
                if net_name == "+5V":
                    b.power("+5V", x_end, py, angle=0)
                else:
                    b.label(net_name, x_end, py, justify="right bottom")


def _place_power_oe_zone(b: sb.SchematicBuilder) -> None:
    """Place +5V/GND PWR_FLAGs, bulk caps C9/C10, direct +5V LED, and /OE blanking."""
    b.section_box(
        "2. POWER RAIL, /OE BLANKING & DIRECT +5V LED",
        15.24,
        170.18,
        88.90,
        236.22,
    )

    # +5V rail bar (Y = 182.88) and GND rail bar (Y = 223.52)
    y_5v = 182.88
    y_gnd = 223.52
    b.wire((22.86, y_5v), (55.88, y_5v))
    b.wire((22.86, y_gnd), (55.88, y_gnd))
    b.power("+5V", 22.86, y_5v, pwr_flag=True, pwr_flag_offset=(-5.08, 0.0))
    b.power("GND", 22.86, y_gnd, pwr_flag=True, pwr_flag_offset=(-5.08, 0.0))

    # Bulk caps C9, C10 across +5V and GND
    for ref, cx in (("C9", 27.94), ("C10", 40.64)):
        b.place(
            ref,
            cx,
            203.20,
            ref_offset=(3.81, -2.54),
            val_offset=(3.81, 2.54),
        )
        p1x, p1y = b.pin(ref, 1)
        p2x, p2y = b.pin(ref, 2)
        b.wire((p1x, p1y), (p1x, y_5v))
        b.wire((p2x, p2y), (p2x, y_gnd))

    # Direct Always-ON +5V White LED: +5V -> R54 (2.2k) -> D64 (LED_White) -> GND
    b.place(
        "R54",
        55.88,
        193.04,
        ref_offset=(3.81, -1.27),
        val_offset=(3.81, 1.27),
    )
    b.place(
        "D64",
        55.88,
        210.82,
        angle=90,
        ref_offset=(3.81, -1.27),
        val_offset=(3.81, 1.27),
    )
    r1x, r1y = b.pin("R54", 1)
    r2x, r2y = b.pin("R54", 2)
    da_x, da_y = b.pin("D64", 2)  # Anode (pin 2) at top when angle=90
    dk_x, dk_y = b.pin("D64", 1)  # Cathode (pin 1) at bottom when angle=90
    b.wire((r1x, r1y), (r1x, y_5v))
    b.wire((r2x, r2y), (da_x, da_y))
    b.wire((dk_x, dk_y), (dk_x, y_gnd))

    # Global /OE blanking: JP1 (DNP, +5V <-> LED_NOE) + R65 (10k, LED_NOE <-> GND)
    b.place(
        "JP1",
        76.20,
        190.50,
        angle=0,
        ref_offset=(0.0, -3.81),
        val_offset=(0.0, 3.81),
        ref_justify="center",
        val_justify="center",
    )
    j1x, j1y = b.pin("JP1", 1)  # Left (LED_NOE)
    j2x, j2y = b.pin("JP1", 2)  # Right (+5V)
    b.wire((j2x, j2y), (j2x, y_5v))
    b.power("+5V", j2x, y_5v)

    b.place(
        "R65",
        71.12,
        210.82,
        ref_offset=(3.81, -1.27),
        val_offset=(3.81, 1.27),
    )
    r65_1x, r65_1y = b.pin("R65", 1)
    r65_2x, r65_2y = b.pin("R65", 2)
    b.wire((j1x, j1y), (r65_1x, r65_1y))
    b.wire((r65_1x, 200.66), (83.82, 200.66))
    b.label("LED_NOE", 83.82, 200.66, justify="right bottom")
    b.wire((r65_2x, r65_2y), (r65_2x, y_gnd))
    b.power("GND", r65_2x, y_gnd)


def _place_mechanical_zone(b: sb.SchematicBuilder) -> None:
    """Place MH1-MH4 mounting holes and FID1-FID4 optical fiducials."""
    b.section_box("3. MECHANICAL & FIDUCIALS", 15.24, 241.30, 88.90, 279.40)
    for idx, cx in enumerate((25.40, 43.18, 60.96, 78.74), start=1):
        b.place(
            f"MH{idx}",
            cx,
            254.00,
            ref_offset=(0.0, -3.81),
            val_offset=(0.0, 3.81),
            ref_justify="center",
            val_justify="center",
            val_size=1.016,
        )
        b.place(
            f"FID{idx}",
            cx,
            269.24,
            ref_offset=(0.0, -3.81),
            val_offset=(0.0, 3.81),
            ref_justify="center",
            val_justify="center",
            val_size=1.016,
        )


def _place_buffer_stage(
    b: sb.SchematicBuilder,
    ic_ref: str,
    cap_ref: str,
    title: str,
    x0: float,
    y0: float,
    box_w: float,
    box_h: float,
) -> None:
    """Place one SN74AHCT541PWR buffer, its 100nF bypass cap, and its 8 LED rows."""
    b.section_box(title, x0, y0, x0 + box_w, y0 + box_h)

    ic_x = _snap(x0 + 33.02)
    ic_y = _snap(y0 + 30.48, 1.27)
    b.place(
        ic_ref,
        ic_x,
        ic_y,
        ref_offset=(-8.89, -16.51),
        val_offset=(0.0, -19.05),
        hide_val=True,
    )

    # Power pins VCC (20) & GND (10)
    vcc_x, vcc_y = b.pin(ic_ref, 20)
    gnd_x, gnd_y = b.pin(ic_ref, 10)
    b.power("+5V", vcc_x, vcc_y)
    b.power("GND", gnd_x, gnd_y)

    # Local 100nF decoupling capacitor in open bottom-left corner
    cap_x = _snap(x0 + 7.62)
    cap_y = _snap(y0 + box_h - 10.16, 1.27)
    b.place(
        cap_ref,
        cap_x,
        cap_y,
        ref_offset=(3.175, -1.27),
        val_offset=(3.175, 1.27),
        ref_justify="left",
        val_justify="left",
    )
    c1x, c1y = b.pin(cap_ref, 1)
    c2x, c2y = b.pin(cap_ref, 2)
    b.power("+5V", c1x, c1y)
    b.power("GND", c2x, c2y)

    # /OE1 (pin 1) -> LED_NOE; /OE2 (pin 19) routed cleanly down to IC GND (pin 10)
    g1x, g1y = b.pin(ic_ref, 1)
    g2x, g2y = b.pin(ic_ref, 19)
    b.wire((g1x, g1y), (_snap(g1x - 7.62), g1y))
    b.label("LED_NOE", _snap(g1x - 7.62), g1y, justify="left bottom")
    x_g2 = _snap(g2x - 2.54)
    b.wire((g2x, g2y), (x_g2, g2y), (x_g2, gnd_y), (gnd_x, gnd_y))

    # 8 channels: A1..A8 (pins 2..9) -> Y1..Y8 (pins 18..11)
    channels = BUFFER_CHANNELS[ic_ref]
    row_pitch = 5.08
    row_y0 = _snap(y0 + 10.16, 1.27)
    x_row_in = _snap(ic_x + 35.56)
    x_first_comp = _snap(x_row_in + 10.16)
    x_second_comp = _snap(x_row_in + 27.94)
    x_gnd_bus = _snap(x0 + box_w - 17.78)
    x_5v_bus = _snap(x0 + box_w - 10.16)

    gnd_taps: list[float] = []
    v5_taps: list[float] = []

    # Separate upper (row_y <= y_pin) and lower (row_y > y_pin) fanout X columns
    y_pins = [b.pin(ic_ref, 18 - i)[1] for i in range(8)]
    row_ys = [row_y0 + i * row_pitch for i in range(8)]
    up_idx = [i for i in range(8) if row_ys[i] <= y_pins[i]]
    dn_idx = [i for i in range(8) if row_ys[i] > y_pins[i]]
    x_jogs: dict[int, float] = {}
    for rank, idx in enumerate(up_idx):
        x_jogs[idx] = _snap(ic_x + 15.24 + rank * 2.54)
    for rank, idx in enumerate(reversed(dn_idx)):
        x_jogs[idx] = _snap(ic_x + 15.24 + rank * 2.54)

    for ch_idx, sig_name in enumerate(channels):
        in_pin = 2 + ch_idx
        out_pin = 18 - ch_idx
        ax, ay = b.pin(ic_ref, in_pin)
        yx, yy = b.pin(ic_ref, out_pin)

        if sig_name is None:
            # Grounded spare channel on U8: A5 -> GND (clear of FLC/FLN), Y5 -> NC
            x_spare = _snap(ax - 12.70)
            b.wire((ax, ay), (x_spare, ay))
            b.power("GND", x_spare, ay)
            b.no_connect((yx, yy))
            continue

        # Input label on left of buffer
        b.wire((ax, ay), (_snap(ax - 10.16), ay))
        b.label(sig_name, _snap(ax - 10.16), ay, justify="left bottom")

        led_ref, res_ref, _color, mode = _SIG_TO_LED[sig_name]
        ry = row_ys[ch_idx]
        x_jog = x_jogs[ch_idx]

        # Fan-out wire from Y output to horizontal LED row
        if abs(ry - yy) > 1e-4:
            b.wire((yx, yy), (x_jog, yy), (x_jog, ry), (x_row_in, ry))
        else:
            b.wire((yx, yy), (x_row_in, ry))

        if mode == "source":
            # Y -> R(p1->p2) -> LED(A=p2 -> K=p1) -> GND
            b.place(
                res_ref,
                x_first_comp,
                ry,
                angle=90,
                ref_offset=(-0.635, -2.54),
                val_offset=(0.635, -2.54),
                ref_justify="right",
                val_justify="left",
                val_size=1.016,
            )
            b.place(
                led_ref,
                x_second_comp,
                ry,
                angle=180,
                ref_offset=(0.0, -2.54),
                val_offset=(0.0, 2.54),
                ref_justify="center",
                hide_val=True,
            )
            r1x, r1y = b.pin(res_ref, 1)
            r2x, r2y = b.pin(res_ref, 2)
            da_x, da_y = b.pin(led_ref, 2)
            dk_x, dk_y = b.pin(led_ref, 1)
            b.wire((x_row_in, ry), (r1x, r1y))
            b.wire((r2x, r2y), (da_x, da_y))
            b.wire((dk_x, dk_y), (x_gnd_bus, ry))
            gnd_taps.append(ry)
        else:
            # Sink: Y <- LED(K=p1 <- A=p2) <- R(p2 <- p1) <- +5V
            # mirror="x" flips LED emission arrows upward to clear the row below.
            b.place(
                led_ref,
                x_first_comp,
                ry,
                angle=0,
                mirror="x",
                ref_offset=(0.0, -2.54),
                val_offset=(0.0, 2.54),
                ref_justify="center",
                hide_val=True,
            )
            b.place(
                res_ref,
                x_second_comp,
                ry,
                angle=270,
                ref_offset=(-0.635, -2.54),
                val_offset=(0.635, -2.54),
                ref_justify="right",
                val_justify="left",
                val_size=1.016,
            )
            dk_x, dk_y = b.pin(led_ref, 1)
            da_x, da_y = b.pin(led_ref, 2)
            r2x, r2y = b.pin(res_ref, 2)
            r1x, r1y = b.pin(res_ref, 1)
            b.wire((x_row_in, ry), (dk_x, dk_y))
            b.wire((da_x, da_y), (r2x, r2y))
            b.wire((r1x, r1y), (x_5v_bus, ry))
            v5_taps.append(ry)

    # Vertical GND bus for source LEDs — always terminate below Row 8 so the
    # GND symbol never straddles lower horizontal +5V sink wires.
    if gnd_taps:
        y_top = min(gnd_taps)
        y_bot = _snap(max(row_ys) + 2.54)
        b.wire((x_gnd_bus, y_top), (x_gnd_bus, y_bot))
        b.power("GND", x_gnd_bus, y_bot)

    # Vertical +5V bus for sink LEDs
    if v5_taps:
        y_top = _snap(min(v5_taps) - 2.54)
        y_bot = max(v5_taps)
        b.wire((x_5v_bus, y_top), (x_5v_bus, y_bot))
        b.power("+5V", x_5v_bus, y_top)


def export_schematic_pdf(
    sch_path: Path,
    pdf_path: Path | None = None,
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


def generate_m6_schematic(
    output_path: Path | None = None,
    parts_meta: dict[str, sb.PartMetadata] | None = None,
    net_path: Path = _DEFAULT_NET_PATH,
    *,
    export_pdf: bool = True,
) -> Path:
    """Build and write `bravo_m6.kicad_sch` (and optionally `.pdf`) on A3 paper."""
    out_sch = Path(output_path) if output_path else _DEFAULT_SCH_PATH
    meta = dict(
        parts_meta
        if parts_meta is not None
        else sb.load_netlist_parts_metadata(net_path)
    )

    b = sb.SchematicBuilder(
        project_name="",
        parts_meta=meta,
        paper="A3",
        title="Bravo M6 SMD LED Board",
        date="2026-12-11",
        rev="1.0",
        company="Bravo Project",
        comments={
            1: "64x 0805 LEDs + 8x SN74AHCT541PWR Octal Buffers (147 F.Cu SMD Placements)",
            2: "Drop-In Bravo V1.0 M6 Replacement; Global /OE Blanking via B.Cu JP1 (DNP)",
        },
    )

    _place_headers_zone(b)
    _place_power_oe_zone(b)
    _place_mechanical_zone(b)

    # Column 1 (LH Buffers): U1, U3, U5, U7
    col1_specs = (
        ("U1", "C1", "4. U1: ADDRESS BUS LO (ADD0-ADD7) [Yellow / 2.2k]", 17.78),
        ("U3", "C3", "5. U3: ADDRESS BUS HI (ADD8-ADD15) [Yellow / 2.2k]", 78.74),
        ("U5", "C5", "6. U5: MICROCODE CONTROL LO (CI-#EO) [Blue / 2.2k]", 139.70),
        ("U7", "C7", "7. U7: MICROCODE CONTROL HI (HI-#BO) [Blue / 2.2k]", 200.66),
    )
    for ic_ref, cap_ref, title, y0 in col1_specs:
        _place_buffer_stage(b, ic_ref, cap_ref, title, 93.98, y0, 152.40, 55.88)

    # Column 2 (RH Buffers): U2, U4, U6, U8 (ends above title block at Y=243.84)
    col2_specs = (
        ("U2", "C2", "8. U2: A REGISTER (A7-A0) [Red / 2.2k]", 17.78),
        ("U4", "C4", "9. U4: 8-BIT DATA BUS (BUS7-BUS0) [Emerald Green / 10k]", 74.93),
        ("U6", "C6", "10. U6: B REGISTER (B7-B0) [Red / 2.2k]", 132.08),
        (
            "U8",
            "C8",
            "11. U8: SYS / UART / CLK / FLAGS [10k Green, 2.2k Other]",
            189.23,
        ),
    )
    for ic_ref, cap_ref, title, y0 in col2_specs:
        _place_buffer_stage(b, ic_ref, cap_ref, title, 251.46, y0, 152.40, 55.88)

    written = b.write(out_sch)
    if export_pdf:
        export_schematic_pdf(written)
    return written


def main() -> int:
    """Generate and verify `bravo_m6.kicad_sch` against `bravo_m6.net`."""
    os.environ.setdefault("XDG_DATA_HOME", "/tmp/xdg_data")
    sch_path = generate_m6_schematic()
    sb.verify_schematic(sch_path, _DEFAULT_NET_PATH)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
