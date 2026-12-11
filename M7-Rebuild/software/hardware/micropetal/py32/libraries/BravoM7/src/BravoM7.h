#pragma once

#include <Arduino.h>
#include <board.h>

#ifndef ARDUINO_BRAVO_M7
#error "BravoM7.h requires the Bravo M7 Controller (bravo_m7) board."
#endif

// =============================================================================
// Canonical Bravo M7 Pin Map (0..45 native PY32F071R1BU6TR, 46..77 MCP23S17)
// =============================================================================

// Active-LOW control signals (N-prefix matching schematic # / MCP_NRST)
constexpr uint8_t BRAVO_NAO = 1;   // PB1  (#AO)
constexpr uint8_t BRAVO_NBI = 3;   // PB3  (#BI)
constexpr uint8_t BRAVO_NBO = 4;   // PB4  (#BO)
constexpr uint8_t BRAVO_NIC = 14;  // PA3  (#IC)
constexpr uint8_t BRAVO_NEO = 15;  // PA4  (#EO)
constexpr uint8_t BRAVO_NRO = 27;  // PC4  (#RO)
constexpr uint8_t BRAVO_NAI = 28;  // PC5  (#AI)
constexpr uint8_t BRAVO_NHI = 38;  // PC15 (#HI, backup domain <= 2 MHz / 3 mA)

// Active-HIGH control signals
constexpr uint8_t BRAVO_CO = 11;    // PA0  (CO)
constexpr uint8_t BRAVO_CEME = 12;  // PA1  (CEME)
constexpr uint8_t BRAVO_TR = 13;    // PA2  (TR)
constexpr uint8_t BRAVO_HI = 16;    // PA5  (HI)
constexpr uint8_t BRAVO_MI = 17;    // PA6  (MI)
constexpr uint8_t BRAVO_RI = 18;    // PA7  (RI)
constexpr uint8_t BRAVO_CI = 26;    // PC3  (CI)
constexpr uint8_t BRAVO_TO = 36;    // PC13 (TO, backup domain <= 2 MHz / 3 mA)
constexpr uint8_t BRAVO_TI = 37;    // PC14 (TI, backup domain <= 2 MHz / 3 mA)
constexpr uint8_t BRAVO_EC = 39;    // PF3  (EC)
constexpr uint8_t BRAVO_ES = 40;    // PF4  (ES)

// Flags & Bravo M4 UART bus
constexpr uint8_t BRAVO_FLZ = 23;      // PC0  (FLZ)
constexpr uint8_t BRAVO_FLN = 24;      // PC1  (FLN)
constexpr uint8_t BRAVO_FLC = 25;      // PC2  (FLC)
constexpr uint8_t BRAVO_UART_RX = 33;  // PC10 (RX)
constexpr uint8_t BRAVO_UART_TX = 34;  // PC11 (TX)

// Clock, manual clock button & open-drain system reset
constexpr uint8_t BRAVO_CLK_IN = 22;      // PA15 (CLK bus input)
constexpr uint8_t BRAVO_NRST = 35;        // PC12 (MCU_SYSRST -> R34 -> #RST)
constexpr uint8_t BRAVO_CLK_OUT = 42;     // PF6  (CLK_OUT -> R33 -> CLK)
constexpr uint8_t BRAVO_MANUAL_CLK = 43;  // PF7  (SW701, active-HIGH)
constexpr uint8_t BRAVO_LED_NOE = 45;     // PB8  (TIM16_CH1 AF2 -> R35 -> RH.21 LED_NOE)

// 8-bit Main Data Bus (BUS0..BUS7, LSB first)
constexpr uint8_t BRAVO_BUS0 = 41;  // PF5
constexpr uint8_t BRAVO_BUS1 = 21;  // PA10
constexpr uint8_t BRAVO_BUS2 = 20;  // PA9
constexpr uint8_t BRAVO_BUS3 = 19;  // PA8
constexpr uint8_t BRAVO_BUS4 = 32;  // PC9
constexpr uint8_t BRAVO_BUS5 = 31;  // PC8
constexpr uint8_t BRAVO_BUS6 = 30;  // PC7
constexpr uint8_t BRAVO_BUS7 = 29;  // PC6
constexpr uint8_t BRAVO_BUS[8] = {
    BRAVO_BUS0, BRAVO_BUS1, BRAVO_BUS2, BRAVO_BUS3,
    BRAVO_BUS4, BRAVO_BUS5, BRAVO_BUS6, BRAVO_BUS7,
};

// Virtual MCP23S17 U10 GPA0..7: Register A (46..53)
constexpr uint8_t BRAVO_A0 = 46;
constexpr uint8_t BRAVO_A1 = 47;
constexpr uint8_t BRAVO_A2 = 48;
constexpr uint8_t BRAVO_A3 = 49;
constexpr uint8_t BRAVO_A4 = 50;
constexpr uint8_t BRAVO_A5 = 51;
constexpr uint8_t BRAVO_A6 = 52;
constexpr uint8_t BRAVO_A7 = 53;
constexpr uint8_t BRAVO_A[8] = {
    BRAVO_A0, BRAVO_A1, BRAVO_A2, BRAVO_A3,
    BRAVO_A4, BRAVO_A5, BRAVO_A6, BRAVO_A7,
};

// Virtual MCP23S17 U10 GPB0..7: Register B (54..61)
constexpr uint8_t BRAVO_B0 = 54;
constexpr uint8_t BRAVO_B1 = 55;
constexpr uint8_t BRAVO_B2 = 56;
constexpr uint8_t BRAVO_B3 = 57;
constexpr uint8_t BRAVO_B4 = 58;
constexpr uint8_t BRAVO_B5 = 59;
constexpr uint8_t BRAVO_B6 = 60;
constexpr uint8_t BRAVO_B7 = 61;
constexpr uint8_t BRAVO_B[8] = {
    BRAVO_B0, BRAVO_B1, BRAVO_B2, BRAVO_B3,
    BRAVO_B4, BRAVO_B5, BRAVO_B6, BRAVO_B7,
};

// Virtual MCP23S17 U11 GPA0..7 / GPB0..7: 16-bit Address Bus (62..77)
constexpr uint8_t BRAVO_ADD0 = 62;
constexpr uint8_t BRAVO_ADD1 = 63;
constexpr uint8_t BRAVO_ADD2 = 64;
constexpr uint8_t BRAVO_ADD3 = 65;
constexpr uint8_t BRAVO_ADD4 = 66;
constexpr uint8_t BRAVO_ADD5 = 67;
constexpr uint8_t BRAVO_ADD6 = 68;
constexpr uint8_t BRAVO_ADD7 = 69;
constexpr uint8_t BRAVO_ADD8 = 70;
constexpr uint8_t BRAVO_ADD9 = 71;
constexpr uint8_t BRAVO_ADD10 = 72;
constexpr uint8_t BRAVO_ADD11 = 73;
constexpr uint8_t BRAVO_ADD12 = 74;
constexpr uint8_t BRAVO_ADD13 = 75;
constexpr uint8_t BRAVO_ADD14 = 76;
constexpr uint8_t BRAVO_ADD15 = 77;
constexpr uint8_t BRAVO_ADD[16] = {
    BRAVO_ADD0,  BRAVO_ADD1,  BRAVO_ADD2,  BRAVO_ADD3,
    BRAVO_ADD4,  BRAVO_ADD5,  BRAVO_ADD6,  BRAVO_ADD7,
    BRAVO_ADD8,  BRAVO_ADD9,  BRAVO_ADD10, BRAVO_ADD11,
    BRAVO_ADD12, BRAVO_ADD13, BRAVO_ADD14, BRAVO_ADD15,
};

// =============================================================================
// Emulated Open-Drain #RST Helpers (PC12 -> R34 -> #RST, pulled up by R702)
// =============================================================================

inline void bravoReleaseReset() { pinMode(BRAVO_NRST, INPUT); }

inline void bravoAssertReset() {
  digitalWrite(BRAVO_NRST, LOW);
  pinMode(BRAVO_NRST, OUTPUT);
}

inline void bravoPulseReset(uint32_t low_ms = 10) {
  bravoAssertReset();
  delay(low_ms);
  bravoReleaseReset();
}

// =============================================================================
// Clock Helpers
// =============================================================================

inline void bravoPulseClock(uint32_t high_ms, uint32_t low_ms = 0) {
  digitalWrite(BRAVO_CLK_OUT, HIGH);
  if (high_ms) delay(high_ms);
  digitalWrite(BRAVO_CLK_OUT, LOW);
  if (low_ms) delay(low_ms);
}

inline void bravoPulseClockUs(uint32_t high_us, uint32_t low_us = 0) {
  digitalWrite(BRAVO_CLK_OUT, HIGH);
  if (high_us) delayMicroseconds(high_us);
  digitalWrite(BRAVO_CLK_OUT, LOW);
  if (low_us) delayMicroseconds(low_us);
}

// =============================================================================
// Fast Port-Backed Bus & Expander Register Helpers
// =============================================================================

inline void bravoSetBusInput() {
  for (uint8_t i = 0; i < 8; i++) pinMode(BRAVO_BUS[i], INPUT);
}

inline void bravoSetBusOutput() {
  for (uint8_t i = 0; i < 8; i++) pinMode(BRAVO_BUS[i], OUTPUT);
}

inline void bravoWriteBus(uint8_t value) {
  for (uint8_t i = 0; i < 8; i++) {
    digitalWrite(BRAVO_BUS[i], ((value >> i) & 1U) ? HIGH : LOW);
  }
}

inline uint8_t bravoReadBus() {
  uint8_t value = 0;
  for (uint8_t i = 0; i < 8; i++) {
    if (digitalRead(BRAVO_BUS[i]) == HIGH) value |= (uint8_t)(1U << i);
  }
  return value;
}

inline void bravoSetRegAInput() { bravoMcpSetPortDir(0, 0, 0xFF, 0x00); }
inline void bravoSetRegAOutput() { bravoMcpSetPortDir(0, 0, 0x00, 0x00); }
inline void bravoWriteRegA(uint8_t value) { bravoMcpWritePort(0, 0, value); }
inline uint8_t bravoReadRegA() { return bravoMcpReadPort(0, 0); }

inline void bravoSetRegBInput() { bravoMcpSetPortDir(0, 1, 0xFF, 0x00); }
inline void bravoSetRegBOutput() { bravoMcpSetPortDir(0, 1, 0x00, 0x00); }
inline void bravoWriteRegB(uint8_t value) { bravoMcpWritePort(0, 1, value); }
inline uint8_t bravoReadRegB() { return bravoMcpReadPort(0, 1); }

inline void bravoSetAddInput() { bravoMcpSetPortDir16(1, 0xFFFF, 0x0000); }
inline void bravoSetAddOutput() { bravoMcpSetPortDir16(1, 0x0000, 0x0000); }
inline void bravoWriteAdd(uint16_t value) { bravoMcpWritePort16(1, value); }
inline uint16_t bravoReadAdd() { return bravoMcpReadPort16(1); }

// =============================================================================
// M6 Hardware PWM LED Dimmer (PB8 TIM16_CH1 AF2 -> R35 220R -> RH.21 LED_NOE)
// =============================================================================

inline void bravoReleaseLedDimmer() { pinMode(BRAVO_LED_NOE, INPUT); }

inline void bravoSetLedBrightness(uint8_t percent) {
  if (percent >= 100U) {
    digitalWrite(BRAVO_LED_NOE, LOW);
    pinMode(BRAVO_LED_NOE, OUTPUT);
    return;
  }
  if (percent == 0U) {
    digitalWrite(BRAVO_LED_NOE, HIGH);
    pinMode(BRAVO_LED_NOE, OUTPUT);
    return;
  }
  // LED_NOE is active-LOW: 1.000 kHz TIM16_CH1 PWM with HIGH duty = (100 - percent)%.
  uint32_t dutyHigh = ((uint32_t)(100U - percent) * 255U + 50U) / 100U;
  analogWrite(BRAVO_LED_NOE, (int)dutyHigh);
}

namespace BravoM7 {
inline void setLedBrightness(uint8_t percent) { bravoSetLedBrightness(percent); }
inline void releaseLedDimmer() { bravoReleaseLedDimmer(); }
}  // namespace BravoM7

// =============================================================================
// Safe Idle Initialization for All Bravo Stack Signals
// =============================================================================

inline void bravoResetPins() {
  // Release buses, registers, flags, clock/button inputs, and Bravo UART lines.
  bravoSetBusInput();
  bravoSetRegAInput();
  bravoSetRegBInput();
  bravoSetAddInput();

  pinMode(BRAVO_FLZ, INPUT);
  pinMode(BRAVO_FLN, INPUT);
  pinMode(BRAVO_FLC, INPUT);
  pinMode(BRAVO_CLK_IN, INPUT);
  pinMode(BRAVO_MANUAL_CLK, INPUT);
  pinMode(BRAVO_UART_RX, INPUT);
  pinMode(BRAVO_UART_TX, INPUT);

  // Release #RST open-drain (external R702 pulls HIGH) and keep LED_NOE Hi-Z (M6 100% ON).
  bravoReleaseReset();
  bravoReleaseLedDimmer();

  // Pre-drive idle levels BEFORE switching to OUTPUT to prevent power-up glitches.
  constexpr uint8_t activeHighControls[] = {
      BRAVO_CO, BRAVO_CEME, BRAVO_TR, BRAVO_HI, BRAVO_MI, BRAVO_RI,
      BRAVO_CI, BRAVO_TO,   BRAVO_TI, BRAVO_EC, BRAVO_ES, BRAVO_CLK_OUT,
  };
  for (uint8_t p : activeHighControls) {
    digitalWrite(p, LOW);
    pinMode(p, OUTPUT);
  }

  constexpr uint8_t activeLowControls[] = {
      BRAVO_NAO, BRAVO_NBI, BRAVO_NBO, BRAVO_NIC,
      BRAVO_NEO, BRAVO_NRO, BRAVO_NAI, BRAVO_NHI,
  };
  for (uint8_t p : activeLowControls) {
    digitalWrite(p, HIGH);
    pinMode(p, OUTPUT);
  }
}
