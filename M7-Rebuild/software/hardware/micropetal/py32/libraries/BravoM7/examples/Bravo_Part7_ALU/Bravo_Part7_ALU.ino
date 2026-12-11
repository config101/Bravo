// Bravo M7 Part 7 — ALU & Flags Verification Sketch
// Ported from Bravo-V1.0/Arduino Sketches/Part7_ALU/Part7_ALU.ino.
// V1.0 fixes:
// - Releases BUS to INPUT (bravoSetBusInput()) BEFORE asserting BRAVO_NEO LOW in
//   alu_add() and alu_subtract(), eliminating MCU-vs-ALU bus contention.
// - Pulses BRAVO_CLK_OUT while BRAVO_NEO is LOW so #EOFI latches FLZ/FLN/FLC
//   before read_flags().
// - Releases BUS to INPUT at the end of reset_registers().

#include <BravoM7.h>
#include <stdio.h>

static uint32_t dt = 1000;  // delay time in milliseconds
static constexpr uint32_t ct = 1000;  // clock pulse time in milliseconds

static void serial_print_binary(uint8_t n) {
  for (int i = 7; i >= 0; i--) {
    Serial.print(((n >> i) & 1U) ? "1" : "0");
  }
}

static void write_to_bus(uint8_t value) {
  bravoSetBusOutput();
  bravoWriteBus(value);
}

static void set_register_a() {
  digitalWrite(BRAVO_NAI, LOW);
  bravoPulseClock(ct);
  delay(dt);
  digitalWrite(BRAVO_NAI, HIGH);
}

static void set_register_b() {
  digitalWrite(BRAVO_NBI, LOW);
  bravoPulseClock(ct);
  delay(dt);
  digitalWrite(BRAVO_NBI, HIGH);
}

static void reset_registers(uint32_t d_value) {
  dt = 1;
  write_to_bus(0);
  set_register_a();
  set_register_b();
  bravoSetBusInput();
  dt = d_value;
}

static void read_from_bus() {
  bravoSetBusInput();
  delay(dt);
  uint8_t bus_data = bravoReadBus();
  char output[64];
  Serial.print("Result   -> ");
  serial_print_binary(bus_data);
  snprintf(output, sizeof(output), " %02x  %3u   ", (unsigned int)bus_data,
           (unsigned int)bus_data);
  Serial.print(output);
}

static void read_flags() {
  unsigned int z_flag = digitalRead(BRAVO_FLZ) == HIGH ? 1U : 0U;
  unsigned int n_flag = digitalRead(BRAVO_FLN) == HIGH ? 1U : 0U;
  unsigned int c_flag = digitalRead(BRAVO_FLC) == HIGH ? 1U : 0U;
  char flag_output[64];
  snprintf(flag_output, sizeof(flag_output), "ZF=%u  NF=%u  CF=%u", z_flag, n_flag, c_flag);
  Serial.println(flag_output);
}

static void alu_add(uint8_t a, uint8_t b) {
  char output[64];
  snprintf(output, sizeof(output), "Operation->%3u  +%3u   ", (unsigned int)a, (unsigned int)b);
  Serial.println(output);

  write_to_bus(a);
  set_register_a();
  write_to_bus(b);
  set_register_b();
  bravoSetBusInput();
  digitalWrite(BRAVO_NEO, LOW);
  bravoPulseClock(ct);
  read_from_bus();
  read_flags();
  delay(dt);
  digitalWrite(BRAVO_NEO, HIGH);
}

static void alu_subtract(uint8_t a, uint8_t b) {
  char output[64];
  snprintf(output, sizeof(output), "Operation->%3u  -%3u   ", (unsigned int)a, (unsigned int)b);
  Serial.println(output);

  write_to_bus(a);
  set_register_a();
  write_to_bus(b);
  set_register_b();
  bravoSetBusInput();
  digitalWrite(BRAVO_EC, HIGH);
  digitalWrite(BRAVO_ES, HIGH);
  digitalWrite(BRAVO_NEO, LOW);
  bravoPulseClock(ct);
  read_from_bus();
  read_flags();
  delay(dt);
  digitalWrite(BRAVO_EC, LOW);
  digitalWrite(BRAVO_ES, LOW);
  digitalWrite(BRAVO_NEO, HIGH);
}

void setup() {
  Serial.begin(115200);
  bravoResetPins();
  reset_registers(dt);
  alu_add(1, 1);
  alu_subtract(8, 4);
}

void loop() {}
