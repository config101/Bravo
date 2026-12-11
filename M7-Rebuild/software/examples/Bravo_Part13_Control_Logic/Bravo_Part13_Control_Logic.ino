// Bravo M7 Part 13 — Control Logic Verification Sketch
// Ported from Bravo-V1.0/Arduino Sketches/Part13_Control_Logic/Control_logic.ino.
// V1.0 fixes:
// - Does NOT call bravoResetPins() (which would drive all 16 control outputs against
//   installed Control Logic ROMs). Instead configures all control, bus, register,
//   address, flag, and UART lines directly as INPUT (including BRAVO_NIC and BRAVO_NHI),
//   releases BRAVO_NRST open-drain, and drives ONLY BRAVO_CLK_OUT as OUTPUT (LOW idle).
//
// Companion desktop assets (Control_logic_test.py, Microcode.txt,
// Microcode-Example-Sheet.xlsx, prom.exe) remain in:
//   Bravo-V1.0/Arduino Sketches/Part13_Control_Logic/

#include <BravoM7.h>

static constexpr uint32_t dt = 1000;  // delay time in milliseconds

static void test_control_logic() {
  for (int i = 0; i < 16; i++) {
    bravoPulseClockUs(500, 500);
    delay(dt);
  }
}

void setup() {
  // Keep every stack signal passive (INPUT) so Control Logic ROMs can drive controls safely.
  bravoSetBusInput();
  bravoSetRegAInput();
  bravoSetRegBInput();
  bravoSetAddInput();

  constexpr uint8_t inputSignals[] = {
      BRAVO_CO,     BRAVO_CEME,   BRAVO_TR,     BRAVO_HI,       BRAVO_MI,
      BRAVO_RI,     BRAVO_CI,     BRAVO_TO,     BRAVO_TI,       BRAVO_EC,
      BRAVO_ES,     BRAVO_NAO,    BRAVO_NBI,    BRAVO_NBO,      BRAVO_NIC,
      BRAVO_NEO,    BRAVO_NRO,    BRAVO_NAI,    BRAVO_NHI,      BRAVO_FLZ,
      BRAVO_FLN,    BRAVO_FLC,    BRAVO_CLK_IN, BRAVO_MANUAL_CLK,
      BRAVO_UART_RX, BRAVO_UART_TX,
  };
  for (uint8_t p : inputSignals) {
    pinMode(p, INPUT);
  }

  bravoReleaseReset();

  // Drive ONLY BRAVO_CLK_OUT (LOW idle).
  digitalWrite(BRAVO_CLK_OUT, LOW);
  pinMode(BRAVO_CLK_OUT, OUTPUT);

  test_control_logic();
}

void loop() {}
