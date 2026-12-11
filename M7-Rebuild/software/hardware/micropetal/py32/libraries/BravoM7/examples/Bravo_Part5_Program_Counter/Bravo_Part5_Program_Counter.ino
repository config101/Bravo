// Bravo M7 Part 5 — Program Counter Verification Sketch
// Ported from Bravo-V1.0/Arduino Sketches/Part5_Program_Counter/Part5_Program Counter.ino.
// V1.0 fixes:
// - Routes reset_program_counter() through open-drain bravoPulseReset().
// - Adds 1 us tOE settling delay after toggling BRAVO_HI / BRAVO_NHI before bravoReadBus()
//   for clean 74HC bus reads at 72 MHz.
// - Fixes void serial_print_binary() and unsigned loop/format types (-Wall -Wextra clean).

#include <BravoM7.h>
#include <stdio.h>

static constexpr uint32_t dt = 1000;  // delay time in milliseconds
static constexpr uint32_t ct = 10;    // clock pulse time in milliseconds

static void serial_print_binary(uint8_t n) {
  for (int i = 7; i >= 0; i--) {
    Serial.print(((n >> i) & 1U) ? "1" : "0");
  }
}

static void reset_program_counter() {
  digitalWrite(BRAVO_CLK_OUT, LOW);
  digitalWrite(BRAVO_HI, LOW);
  digitalWrite(BRAVO_CEME, LOW);
  digitalWrite(BRAVO_CI, LOW);
  digitalWrite(BRAVO_CO, LOW);
  digitalWrite(BRAVO_NHI, HIGH);
  bravoPulseReset();
}

static void step_program_counter(uint16_t steps) {
  bravoSetBusInput();
  digitalWrite(BRAVO_CO, HIGH);
  digitalWrite(BRAVO_CEME, HIGH);

  char output[64];
  for (uint16_t j = 0; j < steps; j++) {
    // Read low byte
    digitalWrite(BRAVO_NHI, HIGH);
    digitalWrite(BRAVO_HI, LOW);
    delayMicroseconds(1);
    uint8_t low_byte = bravoReadBus();
    delay(dt);

    // Read high byte
    digitalWrite(BRAVO_NHI, LOW);
    digitalWrite(BRAVO_HI, HIGH);
    delayMicroseconds(1);
    uint8_t high_byte = bravoReadBus();
    delay(dt);

    serial_print_binary(high_byte);
    Serial.print(" ");
    serial_print_binary(low_byte);

    unsigned int data_word = ((unsigned int)high_byte << 8) | low_byte;
    snprintf(output, sizeof(output), "     %04x       %3u    ", data_word, data_word);
    Serial.println(output);
    bravoPulseClock(ct);
  }
}

static void set_program_counter(uint16_t value) {
  bravoSetBusOutput();
  uint8_t high_byte = (uint8_t)(value >> 8);
  uint8_t low_byte = (uint8_t)(value & 0xFFU);

  Serial.println("Setting the Low Byte");
  bravoWriteBus(low_byte);
  digitalWrite(BRAVO_NHI, HIGH);
  digitalWrite(BRAVO_HI, LOW);
  digitalWrite(BRAVO_CI, HIGH);
  bravoPulseClock(ct);
  delay(dt);
  digitalWrite(BRAVO_CI, LOW);

  Serial.println("Setting the High Byte");
  bravoWriteBus(high_byte);
  digitalWrite(BRAVO_NHI, LOW);
  digitalWrite(BRAVO_HI, HIGH);
  digitalWrite(BRAVO_CI, HIGH);
  bravoPulseClock(ct);
  delay(dt);
  digitalWrite(BRAVO_CI, LOW);
  digitalWrite(BRAVO_NHI, HIGH);
  digitalWrite(BRAVO_HI, LOW);
  bravoSetBusInput();
}

static void manual_clock_check() {
  if (digitalRead(BRAVO_MANUAL_CLK) == HIGH) {
    step_program_counter(1);
  }
}

void setup() {
  Serial.begin(115200);
  bravoResetPins();
  reset_program_counter();
  set_program_counter(0);
  step_program_counter(128);
}

void loop() {
  manual_clock_check();
}
