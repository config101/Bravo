// Bravo M7 Part 12 — UART RX Loopback Verification Sketch
// Ported from Bravo-V1.0/Arduino Sketches/Part12_UART_RX/Part12_UART_RX.ino.
// V1.0 fixes:
// - Deasserts BRAVO_TO LOW before asserting BRAVO_NBO LOW in transmit() and restores
//   BRAVO_TO HIGH afterwards, eliminating UART-RX vs. Register-B bus contention.
// - Re-confirms pinMode(BRAVO_CLK_OUT, OUTPUT) after noTone(BRAVO_CLK_OUT) before
//   pulsing CLK, and uses bravoPulseClockUs(100, 100) cleanly without unused parameters.

#include <BravoM7.h>

static constexpr uint32_t dt = 10;  // delay time in milliseconds

static void transmit() {
  digitalWrite(BRAVO_TO, LOW);
  digitalWrite(BRAVO_NBO, LOW);
  digitalWrite(BRAVO_TI, HIGH);
  delay(dt);
  digitalWrite(BRAVO_TI, LOW);
  digitalWrite(BRAVO_NBO, HIGH);
  digitalWrite(BRAVO_TO, HIGH);
}

static void check_receive() {
  uint8_t bus_value = bravoReadBus();
  if (bus_value != 0) {
    noTone(BRAVO_CLK_OUT);
    pinMode(BRAVO_CLK_OUT, OUTPUT);
    digitalWrite(BRAVO_NBI, LOW);
    bravoPulseClockUs(100, 100);
    digitalWrite(BRAVO_NBI, HIGH);
    tone(BRAVO_CLK_OUT, 4800);
    transmit();
  }
}

void setup() {
  bravoResetPins();
  bravoSetBusInput();
  tone(BRAVO_CLK_OUT, 4800);
  digitalWrite(BRAVO_TO, HIGH);
}

void loop() {
  check_receive();
}
