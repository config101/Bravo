// Bravo M7 Part 3 — LED Board Verification Sketch
// Ported from Bravo-V1.0/Arduino Sketches/Part3_LED_Board/Part3_LED_Board.ino.
// V1.0 fixes:
// - Releases each tested pin group (A, B, BUS, FL*, ADD) back to INPUT after its
//   sub-test finishes so test_control_signals_LED() cannot contend with stacked boards.
// - Adds edge-detection and 50 ms debounce for SW701 (MANUAL_CLK) and SW703 (#RST)
//   in loop() so holding a button does not flood Serial at 72 MHz.

#include <BravoM7.h>

static constexpr uint32_t dt = 100;
static constexpr uint32_t kDebounceMs = 50;

static void test_register_a_LED() {
  bravoSetRegAOutput();
  for (uint8_t i = 0; i < 8; i++) {
    digitalWrite(BRAVO_A[i], HIGH);
    delay(dt);
  }
  for (uint8_t i = 0; i < 8; i++) {
    digitalWrite(BRAVO_A[i], LOW);
    delay(dt);
  }
  bravoSetRegAInput();
}

static void test_register_b_LED() {
  bravoSetRegBOutput();
  for (uint8_t i = 0; i < 8; i++) {
    digitalWrite(BRAVO_B[i], HIGH);
    delay(dt);
  }
  for (uint8_t i = 0; i < 8; i++) {
    digitalWrite(BRAVO_B[i], LOW);
    delay(dt);
  }
  bravoSetRegBInput();
}

static void test_BUS_LED() {
  bravoSetBusOutput();
  for (uint8_t i = 0; i < 8; i++) {
    digitalWrite(BRAVO_BUS[i], HIGH);
    delay(dt);
  }
  for (uint8_t i = 0; i < 8; i++) {
    digitalWrite(BRAVO_BUS[i], LOW);
    delay(dt);
  }
  bravoSetBusInput();
}

static void test_flags_LED() {
  pinMode(BRAVO_CLK_OUT, OUTPUT);
  pinMode(BRAVO_FLC, OUTPUT);
  pinMode(BRAVO_FLN, OUTPUT);
  pinMode(BRAVO_FLZ, OUTPUT);

  digitalWrite(BRAVO_CLK_OUT, HIGH);
  delay(dt);
  digitalWrite(BRAVO_FLC, HIGH);
  delay(dt);
  digitalWrite(BRAVO_FLN, HIGH);
  delay(dt);
  digitalWrite(BRAVO_FLZ, HIGH);
  delay(dt);

  digitalWrite(BRAVO_CLK_OUT, LOW);
  delay(dt);
  digitalWrite(BRAVO_FLC, LOW);
  delay(dt);
  digitalWrite(BRAVO_FLN, LOW);
  delay(dt);
  digitalWrite(BRAVO_FLZ, LOW);
  delay(dt);

  pinMode(BRAVO_FLC, INPUT);
  pinMode(BRAVO_FLN, INPUT);
  pinMode(BRAVO_FLZ, INPUT);
}

static void test_ADD_LED() {
  bravoSetAddOutput();
  for (uint8_t i = 0; i < 16; i++) {
    digitalWrite(BRAVO_ADD[i], HIGH);
    delay(dt);
  }
  for (uint8_t i = 0; i < 16; i++) {
    digitalWrite(BRAVO_ADD[i], LOW);
    delay(dt);
  }
  bravoSetAddInput();
}

static void test_control_signals_LED() {
  struct CtrlLed {
    uint8_t pin;
    PinStatus active;
    PinStatus idle;
  };
  constexpr CtrlLed controls[] = {
      {BRAVO_NBO, LOW, HIGH},  {BRAVO_NBI, LOW, HIGH},  {BRAVO_NAO, LOW, HIGH},
      {BRAVO_NAI, LOW, HIGH},  {BRAVO_NRO, LOW, HIGH},  {BRAVO_RI, HIGH, LOW},
      {BRAVO_MI, HIGH, LOW},   {BRAVO_HI, HIGH, LOW},   {BRAVO_NEO, LOW, HIGH},
      {BRAVO_ES, HIGH, LOW},   {BRAVO_EC, HIGH, LOW},   {BRAVO_NIC, LOW, HIGH},
      {BRAVO_TR, HIGH, LOW},   {BRAVO_CEME, HIGH, LOW}, {BRAVO_CO, HIGH, LOW},
      {BRAVO_CI, HIGH, LOW},
  };

  for (const auto &c : controls) {
    digitalWrite(c.pin, c.active);
    delay(dt);
  }
  for (const auto &c : controls) {
    digitalWrite(c.pin, c.idle);
    delay(dt);
  }
}

static void manual_clock_check() {
  static bool prev_pressed = false;
  static uint32_t last_change = 0;
  bool pressed = digitalRead(BRAVO_MANUAL_CLK) == HIGH;
  uint32_t now = millis();
  if (pressed != prev_pressed && (now - last_change) >= kDebounceMs) {
    last_change = now;
    prev_pressed = pressed;
    if (pressed) {
      Serial.println("Manual Clock Pressed");
    }
  }
}

static void system_reset_check() {
  static bool prev_pressed = false;
  static uint32_t last_change = 0;
  bool pressed = digitalRead(BRAVO_NRST) == LOW;
  uint32_t now = millis();
  if (pressed != prev_pressed && (now - last_change) >= kDebounceMs) {
    last_change = now;
    prev_pressed = pressed;
    if (pressed) {
      Serial.println("System Reset Pressed");
    }
  }
}

void setup() {
  Serial.begin(115200);
  bravoResetPins();
  test_register_a_LED();
  test_register_b_LED();
  test_BUS_LED();
  test_flags_LED();
  test_ADD_LED();
  test_control_signals_LED();
  bravoReleaseReset();
}

void loop() {
  manual_clock_check();
  system_reset_check();
}
