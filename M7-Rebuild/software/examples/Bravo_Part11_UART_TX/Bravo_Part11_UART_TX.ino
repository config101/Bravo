// Bravo M7 Part 11 — UART TX Verification Sketch
// Ported from Bravo-V1.0/Arduino Sketches/Part11_UART_TX/Part11_UART_TX.ino.
// V1.0 / M7 notes:
// - Uses bravo_m7's raised 50 kHz tone() ceiling (wiring.cpp) so tone(BRAVO_CLK_OUT, 38400)
//   generates 38,461.5 Hz (+0.16%, well within UART +/-2%) instead of clamping at 20 kHz.

#include <BravoM7.h>

static constexpr uint32_t dt = 10;  // delay time in milliseconds

static void transmit(uint8_t value) {
  bravoWriteBus(value);
  digitalWrite(BRAVO_TI, HIGH);
  delay(dt);
  digitalWrite(BRAVO_TI, LOW);
}

static void test_transmit() {
  for (uint8_t i = 33; i < 126; i++) {
    transmit(i);
    delay(dt);
  }
}

void setup() {
  bravoResetPins();
  tone(BRAVO_CLK_OUT, 38400);
  bravoSetBusOutput();
  test_transmit();
}

void loop() {}
