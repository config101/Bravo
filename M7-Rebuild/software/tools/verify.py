#!/usr/bin/env python3
"""Verify Bravo M7, MicroPetal Uno R3, and R1 hardware maps and Arduino/PlatformIO builds."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
MAC_ARDUINO_CLI = Path(
    "/Applications/Arduino IDE.app/Contents/Resources/app/lib/backend/resources/arduino-cli"
)
MAC_ARDUINO_DATA = Path.home() / "Library/Arduino15"


def default_arduino_cli() -> str:
    found = shutil.which("arduino-cli")
    if found:
        return found
    if MAC_ARDUINO_CLI.is_file() and os.access(MAC_ARDUINO_CLI, os.X_OK):
        return str(MAC_ARDUINO_CLI)
    return "arduino-cli"


def default_compiler_path() -> str | None:
    gxx = shutil.which("arm-none-eabi-g++")
    if gxx:
        return str(Path(gxx).resolve().parent) + "/"
    for candidate in ("/opt/homebrew/bin", "/usr/local/bin"):
        if (Path(candidate) / "arm-none-eabi-g++").is_file():
            return candidate + "/"
    return None


def resolve_tool(spec: str) -> str:
    candidate = Path(spec)
    if candidate.exists():
        return str(candidate.resolve())
    return spec


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--arduino-cli", default=default_arduino_cli())
    p.add_argument(
        "--config-file",
        help="Optional arduino-cli YAML config; auto-generated if omitted.",
    )
    p.add_argument(
        "--compiler-path",
        default=None,
        help="Optional directory containing arm-none-eabi-g++ (with trailing slash).",
    )
    p.add_argument("--pio", default="pio")
    p.add_argument(
        "--skip-pio",
        action="store_true",
        help="Skip PlatformIO builds and record them as skipped in results.json.",
    )
    p.add_argument(
        "--netlist",
        type=Path,
        help="Optional KiCad XML netlist for check_hardware_mapping.py.",
    )
    p.add_argument(
        "--rev",
        choices=["r3", "r1", "bravo_m7"],
        default=None,
        help="Hardware revision for check_hardware_mapping.py (auto-detected if omitted).",
    )
    return p.parse_args()


def main() -> int:
    args = parse_args()
    arduino_cli = resolve_tool(args.arduino_cli)
    pio_cli = resolve_tool(args.pio)

    logs = root / "build/verification"
    logs.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, object]] = []

    def run(name: str, cmd: list[str], *, check_warnings: bool = False) -> None:
        log = logs / f"{name}.log"
        with log.open("w", encoding="utf-8") as f:
            status = subprocess.run(
                cmd, check=False, cwd=root, stdout=f, stderr=subprocess.STDOUT
            ).returncode
        text = log.read_text(encoding="utf-8", errors="replace")
        warns = (
            [
                line
                for line in text.splitlines()
                if "warning:" in line and "/hal/" not in line
            ]
            if check_warnings
            else []
        )
        passed = status == 0 and not warns
        results.append(
            {
                "name": name,
                "status": "passed" if passed else "failed",
                "passed": passed,
                "warnings": len(warns),
                "log": str(log.relative_to(root)),
            }
        )
        print(("PASS " if passed else "FAIL ") + name, flush=True)
        if not passed:
            print(text[-5000:])

    # 1. Hardware mapping & XML netlist check
    netlist_path = args.netlist
    rev = args.rev
    if netlist_path is None:
        m7_sch = root.parent / "bravo_m7.kicad_sch"
        r3_sch = root.parent / "micropetal_uno_r3.kicad_sch"
        top_sch = m7_sch if m7_sch.is_file() else (r3_sch if r3_sch.is_file() else None)
        if rev is None:
            rev = "bravo_m7" if m7_sch.is_file() else "r3"
        kicad_cli = shutil.which("kicad-cli")
        if top_sch is not None and kicad_cli:
            exported_xml = logs / f"{top_sch.stem}.net.xml"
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
    if rev is None:
        rev = "bravo_m7" if (root.parent / "bravo_m7.kicad_sch").is_file() else "r3"

    map_cmd = [
        sys.executable,
        str(root / "tools/check_hardware_mapping.py"),
        "--rev",
        rev,
    ]
    if netlist_path is not None:
        map_cmd += ["--netlist", str(netlist_path.resolve())]
    run("pin-vector-map", map_cmd)

    # 2. Arduino CLI config & compiler.path auto-detection
    tmp_cfg_dir: tempfile.TemporaryDirectory[str] | None = None
    if args.config_file:
        cfg = str(Path(args.config_file).resolve())
    else:
        tmp_cfg_dir = tempfile.TemporaryDirectory()
        cfg_path = Path(tmp_cfg_dir.name) / "arduino-cli.yaml"
        data_dir = (
            MAC_ARDUINO_DATA
            if MAC_ARDUINO_DATA.is_dir()
            else Path(tmp_cfg_dir.name) / "data"
        )
        cfg_path.write_text(
            f"directories:\n"
            f"  data: {data_dir}\n"
            f"  downloads: {data_dir}/staging\n"
            f"  user: {root}\n",
            encoding="utf-8",
        )
        cfg = str(cfg_path)

    platform_local = root / "hardware/micropetal/py32/platform.local.txt"
    compiler_path = args.compiler_path
    if compiler_path is None and not platform_local.is_file():
        compiler_path = default_compiler_path()
    if compiler_path and not compiler_path.endswith("/"):
        compiler_path += "/"

    def compile_sketch(name: str, fqbn: str, sketch_dir: Path) -> None:
        cmd = [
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
        ]
        if compiler_path:
            cmd += ["--build-property", f"compiler.path={compiler_path}"]
        cmd.append(str(sketch_dir))
        run(name, cmd, check_warnings=True)

    all_examples = sorted((root / "examples").glob("*/*.ino"))
    bravo_sketches = [p for p in all_examples if p.parent.name.startswith("Bravo_")]
    generic_sketches = [
        p for p in all_examples if not p.parent.name.startswith("Bravo_")
    ]
    compile_smoke = root / "tests/CompileSmoke/CompileSmoke.ino"

    # 3. Bravo M7 matrix: 10 Bravo_* + Blink, Button, ClockCheck, CompileSmoke + clock menu
    m7_shared = [
        root / "examples/Blink/Blink.ino",
        root / "examples/Button/Button.ino",
        root / "examples/ClockCheck/ClockCheck.ino",
        compile_smoke,
    ]
    for sketch in bravo_sketches + m7_shared:
        compile_sketch(
            f"arduino-m7-{sketch.stem}",
            "micropetal:py32:bravo_m7",
            sketch.parent,
        )
    for clk in ("48mhz", "24mhz", "8mhz"):
        compile_sketch(
            f"arduino-m7-ClockCheck-{clk}",
            f"micropetal:py32:bravo_m7:clock={clk}",
            root / "examples/ClockCheck",
        )

    # 4. MicroPetal Uno R3 & R1 matrix: 7 generic examples + CompileSmoke + R3 clock menu
    for board_tag, fqbn in [
        ("r3", "micropetal:py32:micropetal_uno_r3"),
        ("r1", "micropetal:py32:micropetal_uno"),
    ]:
        for sketch in generic_sketches + [compile_smoke]:
            compile_sketch(f"arduino-{board_tag}-{sketch.stem}", fqbn, sketch.parent)

    for clk in ("72mhz", "24mhz", "8mhz"):
        compile_sketch(
            f"arduino-r3-ClockCheck-{clk}",
            f"micropetal:py32:micropetal_uno_r3:clock={clk}",
            root / "examples/ClockCheck",
        )

    # 5. PlatformIO builds (or clean --skip-pio / clean error if missing)
    pio_jobs = [
        ("pio-m7-Blink", "examples/platformio", "bravo_m7"),
        ("pio-r3-Blink", "examples/platformio", "micropetal_uno_r3"),
        ("pio-r1-Blink", "examples/platformio", "micropetal_uno"),
        ("pio-m7-CompileSmoke", "tests/platformio", "bravo_m7"),
        ("pio-r3-CompileSmoke", "tests/platformio", "micropetal_uno_r3"),
        ("pio-r1-CompileSmoke", "tests/platformio", "micropetal_uno"),
    ]
    if args.skip_pio:
        for pio_name, _, _ in pio_jobs:
            results.append(
                {
                    "name": pio_name,
                    "status": "skipped",
                    "passed": True,
                    "warnings": 0,
                    "log": None,
                }
            )
            print("SKIP " + pio_name, flush=True)
    else:
        pio_resolved = shutil.which(pio_cli) or (
            pio_cli if Path(pio_cli).is_file() else None
        )
        if pio_resolved is None:
            print(
                f"ERROR: PlatformIO CLI {pio_cli!r} not found. "
                "Install PlatformIO or re-run with --skip-pio.",
                file=sys.stderr,
            )
            if tmp_cfg_dir is not None:
                tmp_cfg_dir.cleanup()
            return 1
        for pio_name, rel_dir, env_name in pio_jobs:
            run(
                pio_name,
                [pio_resolved, "run", "-d", str(root / rel_dir), "-e", env_name],
            )

    if tmp_cfg_dir is not None:
        tmp_cfg_dir.cleanup()

    (logs / "results.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf-8"
    )
    return 0 if all(bool(x["passed"]) for x in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
