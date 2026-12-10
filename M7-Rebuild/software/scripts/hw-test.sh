#!/bin/bash
# MicroPetal Uno hardware upload test: back up flash, upload Blink via Arduino and
# PlatformIO, exercise SW1 (Button), verify Y1 24 MHz HSE/PLL (ClockCheck on R3),
# then restore the previous (or Firestarter) firmware.
#
# Run from the software/ directory of a checkout or extracted release:
#   scripts/hw-test.sh                 # interactive hardware run (default: micropetal_uno_r3)
#   scripts/hw-test.sh --dry-run       # install + builds + print upload commands; no USB access
# Options:
#   --board BOARD        micropetal_uno_r3 (default) or micropetal_uno (legacy Rev R1)
#   --out DIR            results directory (default: build/hw-test-<timestamp>)
#   --firestarter BIN    Firestarter image to restore (default: newest known bench image, see below)
#   --restore-backup     restore the exact pre-test backup instead of BIN + saved config
#   --serial SERIAL      ROM loader USB serial (default: require exactly one loader)
#   --arduino-cli PATH   default: Arduino IDE 2 bundled CLI, else arduino-cli on PATH
#
# Manual restore if this script is interrupted:
#   Rev R3: hold SW3 (BOOT), tap SW2 (RST), release SW3 so USB-HID (ffff:0448) enumerates;
#   Rev R1: unplug USB, fit J3 3-4 (BOOT0-VCC), replug USB. Then run:
#     tools/.venv/bin/python scripts/hw_isp.py restore <OUT>                     # exact backup
#     tools/.venv/bin/python scripts/hw_isp.py restore <OUT> --image <BIN>       # image + saved config
#   or plain puyaisp (writes full 128 KiB backup incl. config, verifies, leaves option bytes alone):
#     tools/.venv/bin/puyaisp -t hid -f <OUT>/backup-flash.bin
#   Then tap SW2 (RST) on Rev R3 (or unplug USB, remove J3 3-4, reconnect on Rev R1).
set -euo pipefail
cd "$(dirname "$0")/.."
SW=$(pwd)
DRY=0; BOARD="micropetal_uno_r3"; OUT=""; FS=""; RESTORE_BACKUP=0; SERIAL=""; ACLI=""
while [ $# -gt 0 ]; do case "$1" in
  --dry-run) DRY=1;; --board) BOARD=$2; shift;; --out) OUT=$2; shift;; --firestarter) FS=$2; shift;;
  --restore-backup) RESTORE_BACKUP=1;; --serial) SERIAL=$2; shift;; --arduino-cli) ACLI=$2; shift;;
  -h|--help) sed -n 2,24p "$SW/scripts/$(basename "$0")"; exit 0;; *) echo "unknown option $1"; exit 2;; esac; shift; done
case "$BOARD" in
  micropetal_uno_r3|micropetal_uno) ;;
  *) echo "unknown board '$BOARD' (expected micropetal_uno_r3 or micropetal_uno)"; exit 2;;
esac
OUT=${OUT:-$SW/build/hw-test-$(date +%Y%m%d-%H%M%S)}; OUT=$(mkdir -p "$OUT" && cd "$OUT" && pwd)
exec > >(tee -a "$OUT/hw-test.log") 2>&1
BENCH=/Users/abn/.openclaw/workspace/output/bench
if [ -z "$FS" ]; then
  FS=$(ls -t "$BENCH"/micropetal-read-speed-20261124/firestarter*.bin "$BENCH"/micropetal-read-speed-20261124/*/firestarter*.bin 2>/dev/null | head -1 || true)
  FS=${FS:-$BENCH/micropetal-full-20261123/firestarter_micropetal_uno_mp3.bin}
fi
if [ -z "$ACLI" ]; then
  ACLI="/Applications/Arduino IDE.app/Contents/Resources/app/lib/backend/resources/arduino-cli"
  [ -x "$ACLI" ] || ACLI=$(command -v arduino-cli || true)
fi
[ -x "$ACLI" ] || { echo "arduino-cli not found; pass --arduino-cli"; exit 2; }
PY=$SW/tools/.venv/bin/python; PIO=$SW/tools/.venv/bin/pio
ISP=("$PY" "$SW/scripts/hw_isp.py"); [ -n "$SERIAL" ] && ISP+=(--serial "$SERIAL")
trap 'echo; echo "!!! Stopped with an error. If flash was already erased, restore manually (see header): $PY $SW/scripts/hw_isp.py restore $OUT"' ERR
step(){ echo; echo "=== $(date +%H:%M:%S) $*"; }
ask(){ [ $DRY = 1 ] && { echo "[dry-run] would ask: $1"; return 0; }; local r; read -r -p "$1 [y/N] " r </dev/tty; [[ $r =~ ^[Yy] ]]; }
must(){ ask "$1" || { echo "Stopped by operator."; exit 1; }; }
wait_rom(){ [ $DRY = 1 ] && { echo "[dry-run] would wait for ROM HID ffff:0448"; return; }; "${ISP[@]}" wait --timeout 90; }
enter_rom_prompt(){
  local context=$1
  if [ "$BOARD" = "micropetal_uno_r3" ]; then
    must "Hold SW3 (BOOT), tap SW2 (RST), then release SW3 to enter ROM USB-HID bootloader ($context). Done?"
  else
    must "Fit J3 pins 3-4 (BOOT0-VCC, never 5-6) and tap RST to enter ROM USB-HID bootloader ($context). Done?"
  fi
}
echo "MicroPetal hardware upload test  board=$BOARD  out=$OUT  dry-run=$DRY"
echo "Firestarter restore image: $FS"; [ -f "$FS" ] && shasum -a 256 "$FS"

step "1. Install exactly as documented (isolated sketchbook; does not touch your Arduino IDE settings)"
mkdir -p "$OUT/sketchbook"
python3 tools/install.py --sketchbook "$OUT/sketchbook" > "$OUT/install.log" 2>&1 || { tail -20 "$OUT/install.log"; exit 1; }
tail -3 "$OUT/install.log"
printf 'directories:\n  data: %s/arduino15\n  downloads: %s/arduino15/staging\n  user: %s/sketchbook\n' "$OUT" "$OUT" "$OUT" > "$OUT/arduino-cli.yaml"
A=("$ACLI" --config-file "$OUT/arduino-cli.yaml"); FQBN="micropetal:py32:$BOARD"
EX="$OUT/sketchbook/hardware/micropetal/py32/libraries/MicroPetal/examples"

step "2. Build: Arduino Blink (1 Hz), PlatformIO Blink (4 Hz), Button (SW1), and R3 ClockCheck (24 MHz HSE)"
"${A[@]}" compile -b "$FQBN" --output-dir "$OUT/arduino-Blink" "$EX/Blink" > "$OUT/arduino-compile.log" 2>&1 || { cat "$OUT/arduino-compile.log"; exit 1; }
"${A[@]}" compile -b "$FQBN" --output-dir "$OUT/arduino-Button" "$EX/Button" > "$OUT/arduino-button-compile.log" 2>&1 || { cat "$OUT/arduino-button-compile.log"; exit 1; }
BINS=("$OUT/arduino-Blink/Blink.ino.bin" "$OUT/arduino-Button/Button.ino.bin")
if [ "$BOARD" = "micropetal_uno_r3" ]; then
  "${A[@]}" compile -b "$FQBN" --output-dir "$OUT/arduino-ClockCheck" "$EX/ClockCheck" > "$OUT/arduino-clockcheck-compile.log" 2>&1 || { cat "$OUT/arduino-clockcheck-compile.log"; exit 1; }
  BINS+=("$OUT/arduino-ClockCheck/ClockCheck.ino.bin")
fi
P="$OUT/pio-blink4hz"; mkdir -p "$P/src"
printf '[env:%s]\nplatform = symlink://%s/platform\nboard = %s\nframework = arduino\n' "$BOARD" "$SW" "$BOARD" > "$P/platformio.ini"
sed 's/delay(500)/delay(125)/g' examples/platformio/src/main.cpp > "$P/src/main.cpp"
grep -q 'delay(125)' "$P/src/main.cpp" || { echo "could not make 4 Hz variant"; exit 1; }
(cd "$P" && "$PIO" run > "$OUT/pio-build.log" 2>&1) || { tail -30 "$OUT/pio-build.log"; exit 1; }
BINS+=("$P/.pio/build/$BOARD/program.bin")
shasum -a 256 "${BINS[@]}"
echo "Arduino upload recipe:"; "${A[@]}" compile -b "$FQBN" --show-properties "$EX/Blink" 2>/dev/null | grep -E '^tools\.puyaisp\.(cmd|upload\.pattern)='
echo "PlatformIO uploader: $(cat platform/upload-config.json)"

if [ $DRY = 1 ]; then
  step "dry-run: hardware steps that would follow"
  if [ "$BOARD" = "micropetal_uno_r3" ]; then
    cat <<EOF
  [operator] Shield OFF (Blink toggles D13); plug USB-C; hold SW3 (BOOT), tap SW2 (RST), release SW3
  ${ISP[*]} wait --timeout 90
  ${ISP[*]} backup $OUT
  [operator] Hold SW3 (BOOT), tap SW2 (RST), release SW3
  ${ACLI} --config-file $OUT/arduino-cli.yaml upload -v -b $FQBN --input-dir $OUT/arduino-Blink $EX/Blink
  [operator] D2 green LED blinking 1 Hz?  Hold SW3 (BOOT), tap SW2 (RST), release SW3
  (cd $P && $PIO run -t upload -v)
  [operator] D2 green LED blinking 4 Hz?  Hold SW3 (BOOT), tap SW2 (RST), release SW3
  ${ACLI} --config-file $OUT/arduino-cli.yaml upload -v -b $FQBN --input-dir $OUT/arduino-Button $EX/Button
  [operator] Hold SW1 (PA8 BUTTON_BUILTIN) -> D2 turns ON cleanly while pressed?  Hold SW3 (BOOT), tap SW2 (RST), release SW3
  ${ACLI} --config-file $OUT/arduino-cli.yaml upload -v -b $FQBN --input-dir $OUT/arduino-ClockCheck $EX/ClockCheck
  [operator] Bring-up §5 Y1 (24 MHz HSE) check: D2 double-blink heartbeat (PASS_HSE, not 10 Hz flutter FALLBACK_HSI); optional 115200 8N1 UART on D2/PB2 TX shows status=PASS_HSE sysclk=PLL pllsrc=HSE pllmul=2 hse_rdy=1 core_hz=48000000
  [operator] Hold SW3 (BOOT), tap SW2 (RST), release SW3
  ${ISP[*]} restore $OUT --image $FS      (or: ${ISP[*]} restore $OUT)
  [operator] Tap SW2 (RST) or replug USB; refit shield; check Firestarter CDC port + version
EOF
  else
    cat <<EOF
  [operator] Firestarter shield OFF (Blink toggles D13); USB unplugged; fit J3 3-4 (BOOT0-VCC); plug USB
  ${ISP[*]} wait --timeout 90
  ${ISP[*]} backup $OUT
  [operator] Tap RST (J3 3-4 still fitted)
  ${ACLI} --config-file $OUT/arduino-cli.yaml upload -v -b $FQBN --input-dir $OUT/arduino-Blink $EX/Blink
  [operator] LED 1 Hz?  tap RST (shunt still fitted)
  (cd $P && $PIO run -t upload -v)
  [operator] LED 4 Hz?  tap RST (shunt still fitted)
  ${ACLI} --config-file $OUT/arduino-cli.yaml upload -v -b $FQBN --input-dir $OUT/arduino-Button $EX/Button
  [operator] Hold SW1 (D12 BUTTON_BUILTIN) -> D2 turns ON cleanly while pressed?  tap RST (shunt still fitted)
  ${ISP[*]} restore $OUT --image $FS      (or: ${ISP[*]} restore $OUT)
  [operator] unplug USB, remove J3 3-4, refit shield, reconnect; check Firestarter CDC port + version
EOF
  fi
  exit 0
fi

step "3. Prepare board"
echo "This ERASES the MicroPetal flash (Firestarter will be restored at the end)."
must "Firestarter work finished, no other program using the board (Firestarter CLI/serial monitor closed)?"
must "Shield REMOVED (Blink toggles D13; do not run it with a shield fitted)?"
if [ "$BOARD" = "micropetal_uno_r3" ]; then
  must "USB-C plugged in, then hold SW3 (BOOT), tap SW2 (RST), and release SW3?"
else
  must "USB unplugged, then J3 pins 3-4 shunted (BOOT0-VCC, never 5-6), then USB plugged back in?"
fi
wait_rom

step "4. Back up full 128 KiB flash + option bytes"
"${ISP[@]}" backup "$OUT"
if [ -f "$FS" ]; then "${ISP[@]}" check-image "$OUT" "$FS" || echo "NOTE: board was not running $FS exactly; consider --restore-backup at the end."; fi
enter_rom_prompt "clean state before Arduino Blink"
wait_rom

step "5. Arduino path upload (Blink 1 Hz, no port selected)"
"${A[@]}" upload -v -b "$FQBN" --input-dir "$OUT/arduino-Blink" "$EX/Blink" 2>&1 | tee "$OUT/arduino-upload.log" || true
grep -q 'bytes written and verified' "$OUT/arduino-upload.log" || { echo "Arduino upload did not report write+verify"; ARD=FAIL; }
ARD=${ARD:-PASS}
ask "Green LED (D2) blinking ~1 Hz (500 ms on / 500 ms off, active-low)?" && ARD_LED=yes || ARD_LED=no
enter_rom_prompt "before PlatformIO 4 Hz Blink"
wait_rom

step "6. PlatformIO path upload (pio run -t upload, Blink 4 Hz)"
(cd "$P" && "$PIO" run -t upload -v) 2>&1 | tee "$OUT/pio-upload.log" || true
grep -q 'bytes written and verified' "$OUT/pio-upload.log" || { echo "PlatformIO upload did not report write+verify"; PIOR=FAIL; }
PIOR=${PIOR:-PASS}
ask "Green LED (D2) now blinking FASTER, ~4 Hz?" && PIO_LED=yes || PIO_LED=no
enter_rom_prompt "before Button (SW1) check"
wait_rom

step "7. Button (SW1) check"
"${A[@]}" upload -v -b "$FQBN" --input-dir "$OUT/arduino-Button" "$EX/Button" 2>&1 | tee "$OUT/button-upload.log" || true
grep -q 'bytes written and verified' "$OUT/button-upload.log" || { echo "Button upload did not report write+verify"; BTN_UP=FAIL; }
BTN_UP=${BTN_UP:-PASS}
if [ "$BOARD" = "micropetal_uno_r3" ]; then
  ask "Pressing SW1 (PA8 BUTTON_BUILTIN) turns green LED (D2) ON and releasing turns it OFF?" && BTN_OK=yes || BTN_OK=no
else
  ask "Pressing SW1 (D12 BUTTON_BUILTIN) turns green LED (D2) ON and releasing turns it OFF?" && BTN_OK=yes || BTN_OK=no
fi

CLK_UP="skipped"; CLK_HSE="skipped"
if [ "$BOARD" = "micropetal_uno_r3" ]; then
  enter_rom_prompt "before ClockCheck (BRINGUP-TEST-PLAN §5 Y1 24 MHz HSE)"
  wait_rom
  step "8. Rev R3 Y1 (24 MHz HSE / PLL x2 = 48 MHz) clock verification (BRINGUP-TEST-PLAN §5)"
  "${A[@]}" upload -v -b "$FQBN" --input-dir "$OUT/arduino-ClockCheck" "$EX/ClockCheck" 2>&1 | tee "$OUT/clockcheck-upload.log" || true
  grep -q 'bytes written and verified' "$OUT/clockcheck-upload.log" || { echo "ClockCheck upload did not report write+verify"; CLK_UP=FAIL; }
  [ "$CLK_UP" = "FAIL" ] || CLK_UP=PASS
  echo "Expected D2: double-blink heartbeat (PASS_HSE). Rapid 10 Hz flutter = FALLBACK_HSI."
  echo "Optional UART (D2/PB2 TX, 115200 8N1): ClockCheck: status=PASS_HSE sysclk=PLL pllsrc=HSE pllmul=2 hse_rdy=1 core_hz=48000000 ..."
  ask "D2 showing double-blink heartbeat (and optional D2 UART confirms status=PASS_HSE core_hz=48000000)?" && CLK_HSE=yes || CLK_HSE=no
fi

enter_rom_prompt "before restore"
wait_rom

step "9. Restore firmware"
if [ $RESTORE_BACKUP = 1 ] || [ ! -f "$FS" ]; then "${ISP[@]}" restore "$OUT"
elif "${ISP[@]}" check-image "$OUT" "$FS" >/dev/null; then "${ISP[@]}" restore "$OUT" --image "$FS"
elif ask "Backup differs from $FS. Restore the exact pre-test backup instead (recommended)?"; then "${ISP[@]}" restore "$OUT"
else "${ISP[@]}" restore "$OUT" --image "$FS"; fi

step "10. Finish"
if [ "$BOARD" = "micropetal_uno_r3" ]; then
  echo "Now: tap SW2 (RST) or replug USB-C, refit the shield (if used), and check CDC port."
else
  echo "Now: unplug USB, REMOVE the J3 3-4 shunt, refit the Firestarter shield (socket empty), reconnect USB."
fi
must "Done?"
sleep 3; ls /dev/cu.usbmodem* 2>/dev/null && echo "Firestarter CDC port present (not opened by this script)." || echo "No CDC port yet - check reset/replug."
echo "Query the firmware version with the usual Firestarter CLI before continuing bench work."
cat > "$OUT/result.json" <<EOF
{"board":"$BOARD","arduino_upload":"$ARD","arduino_led_1hz":"$ARD_LED","pio_upload":"$PIOR","pio_led_4hz":"$PIO_LED","button_upload":"$BTN_UP","button_sw1":"$BTN_OK","clock_check_upload":"$CLK_UP","clock_check_hse":"$CLK_HSE","restore":$(cat "$OUT/restore.json"),"out":"$OUT"}
EOF
cat "$OUT/result.json"
