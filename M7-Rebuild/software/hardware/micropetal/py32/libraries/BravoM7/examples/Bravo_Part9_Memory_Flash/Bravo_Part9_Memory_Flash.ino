// Bravo M7 Part 9 — Memory (Flash) Verification Sketch
// Ported from Bravo-V1.0/Arduino Sketches/Part9_Memory_Flash/part9_Memory_Flash.ino.
// V1.0 fixes:
// - Fixes populate_FLASH() 6th sector-erase command address from absolute_sector_id
//   (0..127, which always erased sector 0) to first_memory_address (relative_sector_id * 4096).
// - Fixes reset_MAR() to assert BRAVO_NHI LOW alongside BRAVO_HI HIGH when clearing MAR MSB.
// - Adds 1 us tOE settling delay after asserting BRAVO_NRO LOW before bravoReadBus() at 72 MHz.

#include <BravoM7.h>
#include <stdio.h>

static constexpr uint32_t dt = 10;  // delay time in milliseconds
static constexpr uint32_t ct = 10;  // clock pulse time in milliseconds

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

static void set_flash_bank(uint8_t flash_bank_id) {
  bravoSetBusOutput();
  bravoWriteBus(flash_bank_id);
  digitalWrite(BRAVO_EC, HIGH);
  digitalWrite(BRAVO_HI, HIGH);
  delay(dt);
  bravoPulseClock(ct);
  digitalWrite(BRAVO_EC, LOW);
  digitalWrite(BRAVO_HI, LOW);
  bravoSetBusInput();
}

[[maybe_unused]] static void write_to_flash(uint16_t address, uint8_t data) {
  set_MAR(address);
  bravoSetBusOutput();
  bravoWriteBus(data);
  delayMicroseconds(1);
  digitalWrite(BRAVO_RI, HIGH);
  bravoPulseClock(1);
  digitalWrite(BRAVO_RI, LOW);
}

static void step_MAR_read_FLASH(uint8_t flash_bank_id, uint8_t relative_sector_id,
                                uint32_t steps) {
  Serial.println("Stepping MAR and reading address lines and FLASH Data");
  set_flash_bank(flash_bank_id);
  uint16_t first_memory_address = (uint16_t)((uint32_t)relative_sector_id * 4096UL);
  set_MAR(first_memory_address);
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
    Serial.print(" BANK->");
    Serial.print(flash_bank_id);
    Serial.print("  ADDRESS-> ");
    serial_print_binary(address);
    snprintf(output, sizeof(output), " %04x   %5u  DATA->  %02x    %3u",
             (unsigned int)address, (unsigned int)address, (unsigned int)memory_data,
             (unsigned int)memory_data);
    Serial.println(output);
    bravoPulseClock(ct);
    delay(dt);
  }
  digitalWrite(BRAVO_CEME, LOW);
}

[[maybe_unused]] static void populate_FLASH(uint8_t flash_bank_id, uint8_t relative_sector_id,
                                            uint32_t steps, uint8_t value) {
  Serial.println("Writing to FLASH ...");
  set_flash_bank(flash_bank_id);
  uint32_t first_memory_address = (uint32_t)relative_sector_id * 4096UL;
  uint32_t last_memory_address = first_memory_address + steps;

  // Flash Sector Erase (6th cycle targets sector base address within selected bank)
  write_to_flash(0x5555, 0xAA);
  write_to_flash(0x2AAA, 0x55);
  write_to_flash(0x5555, 0x80);
  write_to_flash(0x5555, 0xAA);
  write_to_flash(0x2AAA, 0x55);
  write_to_flash((uint16_t)first_memory_address, 0x30);
  delay(2000);

  for (uint32_t j = first_memory_address; j < last_memory_address; j++) {
    write_to_flash(0x5555, 0xAA);
    write_to_flash(0x2AAA, 0x55);
    write_to_flash(0x5555, 0xA0);
    write_to_flash((uint16_t)j, value);
    delayMicroseconds(100);
  }
  bravoSetBusInput();
  bravoSetAddInput();
  set_MAR((uint16_t)first_memory_address);
  Serial.println("Writing to FLASH Completed!");
  delay(1000);
}

void setup() {
  Serial.begin(115200);
  bravoResetPins();
  reset_MAR();

  // populate_FLASH(0, 0, 8, 100);  // (bank 0..15, sector 0..7, steps, value)
  step_MAR_read_FLASH(0, 0, 16);    // (bank 0..15, sector 0..7, steps)
}

void loop() {}
