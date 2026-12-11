// Bravo M7 Part 6 — Register A & B Verification Sketch
// Ported from Bravo-V1.0/Arduino Sketches/Part6_Registers/Part6_Registers.ino.
// V1.0 fixes:
// - Fixes 1-byte stack overflow in read_from_bus() (char output[16] -> output[24] + snprintf).
// - Fixes void serial_print_binary() and removes unused local variables (-Wall -Wextra clean).

#include <BravoM7.h>
#include <stdio.h>

static constexpr uint32_t dt = 1000;  // delay time in milliseconds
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

static void clear_bus() {
  bravoSetBusOutput();
  bravoWriteBus(0);
  bravoSetBusInput();
}

static void read_from_bus() {
  bravoSetBusInput();
  delay(dt);
  uint8_t bus_data = bravoReadBus();
  char output[24];
  serial_print_binary(bus_data);
  snprintf(output, sizeof(output), "    %02x       %3u", (unsigned int)bus_data,
           (unsigned int)bus_data);
  Serial.println(output);
}

static void set_register_a() {
  digitalWrite(BRAVO_NAI, LOW);
  delay(dt);
  bravoPulseClock(ct);
  delay(dt);
  digitalWrite(BRAVO_NAI, HIGH);
  delay(dt);
}

static void output_register_a() {
  digitalWrite(BRAVO_NAO, LOW);
  read_from_bus();
  delay(dt);
  digitalWrite(BRAVO_NAO, HIGH);
  delay(dt);
}

static void set_register_b() {
  digitalWrite(BRAVO_NBI, LOW);
  delay(dt);
  bravoPulseClock(ct);
  delay(dt);
  digitalWrite(BRAVO_NBI, HIGH);
  delay(dt);
}

static void output_register_b() {
  digitalWrite(BRAVO_NBO, LOW);
  read_from_bus();
  delay(dt);
  digitalWrite(BRAVO_NBO, HIGH);
  delay(dt);
}

static void test_register_a() {
  Serial.println("Testing A Register");
  for (uint16_t i = 0; i < 256; i++) {
    write_to_bus((uint8_t)i);
    delay(dt);
    set_register_a();
    clear_bus();
    delay(dt);
    output_register_a();
    delay(dt);
  }
}

static void test_register_b() {
  Serial.println("Testing B Register");
  for (uint16_t i = 0; i < 256; i++) {
    write_to_bus((uint8_t)i);
    delay(dt);
    set_register_b();
    clear_bus();
    delay(dt);
    output_register_b();
    delay(dt);
  }
}

void setup() {
  Serial.begin(115200);
  bravoResetPins();
  test_register_a();
  test_register_b();
}

void loop() {}
