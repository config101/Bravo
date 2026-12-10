#!/usr/bin/env python3
"""Compile both frontends and all examples for Rev R3 and Rev R1. Does not access a board."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
MAC_ARDUINO_CLI = Path(
    "/Applications/Arduino IDE.app/Contents/Resources/app/lib/backend/resources/arduino-cli"
)


def default_arduino_cli() -> str:
    found = shutil.which("arduino-cli")
    if found:
        return found
    if MAC_ARDUINO_CLI.is_file() and os.access(MAC_ARDUINO_CLI, os.X_OK):
        return str(MAC_ARDUINO_CLI)
    return "arduino-cli"


p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--arduino-cli", default=default_arduino_cli())
p.add_argument("--config-file", required=True)
p.add_argument("--pio", default="pio")
p.add_argument(
    "--netlist",
    type=Path,
    help="Optional KiCad XML netlist for check_hardware_mapping.py",
)
args = p.parse_args()


def resolve_tool(spec: str) -> str:
    candidate = Path(spec)
    if candidate.exists():
        return str(candidate.resolve())
    return spec


arduino_cli = resolve_tool(args.arduino_cli)
pio_cli = resolve_tool(args.pio)

logs = root / "build/verification"
logs.mkdir(parents=True, exist_ok=True)
results = []


def run(name: str, cmd: list[str]) -> None:
    log = logs / f"{name}.log"
    with log.open("w") as f:
        status = subprocess.run(
            cmd, check=False, cwd=root, stdout=f, stderr=subprocess.STDOUT
        ).returncode
    results.append(
        {"name": name, "passed": status == 0, "log": str(log.relative_to(root))}
    )
    print(("PASS " if status == 0 else "FAIL ") + name, flush=True)
    if status:
        print(log.read_text()[-5000:])


map_cmd = [sys.executable, str(root / "tools/check_hardware_mapping.py")]
netlist_path = args.netlist
if netlist_path is None:
    top_sch = root.parent / "micropetal_uno_r3.kicad_sch"
    kicad_cli = shutil.which("kicad-cli")
    if top_sch.is_file() and kicad_cli:
        exported_xml = logs / "micropetal_uno_r3.net.xml"
        res = subprocess.run(
            [
                kicad_cli,
                "sch",
                "export",
                "netlist",
                "--format",
                "kicadxml",
                "--output",
                str(exported_xml),
                str(top_sch),
            ],
            cwd=root.parent,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        if res.returncode == 0 and exported_xml.is_file():
            netlist_path = exported_xml
        else:
            print(
                "WARN: kicad-cli netlist export failed; running mapping check without XML",
                flush=True,
            )
            if res.stdout:
                print(res.stdout[-2000:])
if netlist_path is not None:
    map_cmd += ["--netlist", str(netlist_path.resolve())]

run("pin-vector-map", map_cmd)

cfg = str(Path(args.config_file).resolve())
sketches = sorted((root / "examples").glob("*/*.ino")) + [
    root / "tests/CompileSmoke/CompileSmoke.ino"
]

for board_tag, fqbn in [
    ("r3", "micropetal:py32:micropetal_uno_r3"),
    ("r1", "micropetal:py32:micropetal_uno"),
]:
    for sketch in sketches:
        name = f"arduino-{board_tag}-{sketch.stem}"
        run(
            name,
            [
                arduino_cli,
                "compile",
                "--warnings",
                "all",
                "--config-file",
                cfg,
                "--fqbn",
                fqbn,
                "--output-dir",
                str(root / "build" / name),
                str(sketch.parent),
            ],
        )

clock_check_dir = str(root / "examples/ClockCheck")
for clk in ("72mhz", "24mhz", "8mhz"):
    name = f"arduino-r3-ClockCheck-{clk}"
    run(
        name,
        [
            arduino_cli,
            "compile",
            "--warnings",
            "all",
            "--config-file",
            cfg,
            "--fqbn",
            f"micropetal:py32:micropetal_uno_r3:clock={clk}",
            "--output-dir",
            str(root / "build" / name),
            clock_check_dir,
        ],
    )

for pio_name, rel_dir, env_name in [
    ("pio-r3-Blink", "examples/platformio", "micropetal_uno_r3"),
    ("pio-r1-Blink", "examples/platformio", "micropetal_uno"),
    ("pio-r3-CompileSmoke", "tests/platformio", "micropetal_uno_r3"),
    ("pio-r1-CompileSmoke", "tests/platformio", "micropetal_uno"),
]:
    run(pio_name, [pio_cli, "run", "-d", str(root / rel_dir), "-e", env_name])

(logs / "results.json").write_text(json.dumps(results, indent=2) + "\n")
raise SystemExit(not all(x["passed"] for x in results))
