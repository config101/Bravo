// Bravo M7 Part 8 — Memory (RAM) & MAR Verification Sketch
// Ported from Bravo-V1.0/Arduino Sketches/Part8_Memory_RAM/part8_Memory_RAM.ino.
// V1.0 fixes:
// - Fixes reset_MAR() to assert BRAVO_NHI LOW alongside BRAVO_HI HIGH when clearing MAR MSB.
// - Adds 1 us tOE settling delay after asserting BRAVO_NRO LOW before bravoReadBus() at 72 MHz.
// - Uses uint32_t address counters (preventing 16-bit signed int wrap at 32768+), void
//   serial_print_binary(), and fast bravoReadAdd() MCP23S17 burst reads.

#include <BravoM7.h>
#include <stdio.h>

static constexpr uint32_t dt = 1000;  // delay time in milliseconds
static constexpr uint32_t ct = 1000;  // clock pulse time in milliseconds

static void serial_print_binary(uint16_t n) {
  for (int i = 15; i >= 0; i--) {
    Serial.print(((n >> i) & 1U) ? "1" : "0");
  }
}

static void reset_MAR() {
  Serial.println("Reseting MAR");
  bravoSetBusOutput();
  bravoWriteBus(0);

  // Reset LSB of MAR to 0
  digitalWrite(BRAVO_NHI, HIGH);
  digitalWrite(BRAVO_HI, LOW);
  digitalWrite(BRAVO_MI, HIGH);
  bravoPulseClock(ct);
  digitalWrite(BRAVO_MI, LOW);

  // Reset MSB of MAR to 0
  digitalWrite(BRAVO_NHI, LOW);
  digitalWrite(BRAVO_HI, HIGH);
  digitalWrite(BRAVO_MI, HIGH);
  bravoPulseClock(ct);
  digitalWrite(BRAVO_MI, LOW);
  digitalWrite(BRAVO_NHI, HIGH);
  digitalWrite(BRAVO_HI, LOW);
  bravoSetBusInput();
}

static void set_MAR(uint16_t value) {
  bravoSetBusOutput();
  uint8_t high_byte = (uint8_t)(value >> 8);
  uint8_t low_byte = (uint8_t)(value & 0xFFU);

  // Set low_byte
  bravoWriteBus(low_byte);
  digitalWrite(BRAVO_NHI, HIGH);
  digitalWrite(BRAVO_HI, LOW);
  digitalWrite(BRAVO_MI, HIGH);
  bravoPulseClock(ct);
  digitalWrite(BRAVO_MI, LOW);

  // Set high_byte
  bravoWriteBus(high_byte);
  digitalWrite(BRAVO_NHI, LOW);
  digitalWrite(BRAVO_HI, HIGH);
  digitalWrite(BRAVO_MI, HIGH);
  bravoPulseClock(ct);
  digitalWrite(BRAVO_MI, LOW);
  digitalWrite(BRAVO_NHI, HIGH);
  digitalWrite(BRAVO_HI, LOW);
  bravoSetBusInput();
}

[[maybe_unused]] static void step_MAR(uint32_t steps) {
  Serial.println("Stepping MAR and reading address lines");
  digitalWrite(BRAVO_CEME, HIGH);
  for (uint32_t i = 0; i < steps; i++) {
    char output[64];
    uint16_t address = bravoReadAdd();
    serial_print_binary(address);
    snprintf(output, sizeof(output), "    %04x   %5u", (unsigned int)address,
             (unsigned int)address);
    Serial.println(output);
    bravoPulseClock(ct);
    delay(dt);
  }
  digitalWrite(BRAVO_CEME, LOW);
}

[[maybe_unused]] static void step_MAR_read_RAM(uint32_t steps) {
  Serial.println("Stepping MAR and reading address lines and RAM Data");
  bravoSetBusInput();
  digitalWrite(BRAVO_CEME, HIGH);
  for (uint32_t i = 0; i < steps; i++) {
    char output[64];
    digitalWrite(BRAVO_NRO, LOW);
    delayMicroseconds(1);
    uint8_t memory_data = bravoReadBus();
    delay(dt);
    digitalWrite(BRAVO_NRO, HIGH);

    uint16_t address = bravoReadAdd();
    serial_print_binary(address);
    snprintf(output, sizeof(output), "    %04x   %5u  DATA->  %02x    %3u",
             (unsigned int)address, (unsigned int)address, (unsigned int)memory_data,
             (unsigned int)memory_data);
    Serial.println(output);
    bravoPulseClock(ct);
    delay(dt);
  }
  digitalWrite(BRAVO_CEME, LOW);
}

[[maybe_unused]] static void populate_RAM(uint16_t start_address, uint32_t steps, uint8_t value) {
  Serial.println("Writing to RAM ...");
  uint32_t first_memory_address = (uint32_t)start_address + 32768UL;
  uint32_t last_memory_address = first_memory_address + steps;
  for (uint32_t j = first_memory_address; j < last_memory_address; j++) {
    set_MAR((uint16_t)j);
    bravoSetBusOutput();
    bravoWriteBus(value);
    digitalWrite(BRAVO_RI, HIGH);
    bravoPulseClock(ct);
    digitalWrite(BRAVO_RI, LOW);
  }
  bravoSetBusInput();
  set_MAR((uint16_t)first_memory_address);
  Serial.println("Writing to RAM Completed!");
}

void setup() {
  Serial.begin(115200);
  bravoResetPins();
  reset_MAR();
  set_MAR(0);                   // Set Memory Address Register to the x value
  // step_MAR(32);              // Step Memory Address Register, x is number of steps
  // populate_RAM(0, 16, 255);  // (x,y,z) Write z (8-bit value) to RAM from address x, y steps
  // step_MAR_read_RAM(1024);   // Step MAR by x and read RAM content on the BUS for each step
}

void loop() {}
