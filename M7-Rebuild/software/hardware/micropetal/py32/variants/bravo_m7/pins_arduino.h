#pragma once

#define NUM_NATIVE_PINS 46
#define NUM_DIGITAL_PINS 78
#define NUM_ANALOG_INPUTS 0

#define LED_BUILTIN 44
#define LED_ON LOW
#define LED_OFF HIGH

#define BUTTON_BUILTIN 43
#define BUTTON_ACTIVE_HIGH 1

#define PIN_SERIAL_RX 0
#define PIN_SERIAL_TX 2

// Core-internal SPI2 / dual-MCP23S17 control pin indices (not exposed as Arduino SPI/Wire globals).
#define BRAVO_PIN_MCP_CS_ADD 5
#define BRAVO_PIN_MCP_NRST 6
#define BRAVO_PIN_MCP_CS_AB 7
#define BRAVO_PIN_MCP_SCK 8
#define BRAVO_PIN_MCP_MISO 9
#define BRAVO_PIN_MCP_MOSI 10
#define BRAVO_PIN_LED_NOE 45

#define digitalPinToInterrupt(p) (p)
#define digitalPinHasPWM(p) ((p) == BRAVO_PIN_LED_NOE)
