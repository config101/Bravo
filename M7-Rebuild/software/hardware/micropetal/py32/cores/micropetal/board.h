#pragma once
#include "Arduino.h"
#ifndef NUM_NATIVE_PINS
#define NUM_NATIVE_PINS NUM_DIGITAL_PINS
#endif
struct BoardPin { GPIO_TypeDef *port; uint16_t mask; };
extern const BoardPin boardPins[NUM_NATIVE_PINS];
void boardAlternate(uint8_t pin,uint8_t af,uint32_t mode=GPIO_MODE_AF_PP,uint32_t pull=GPIO_NOPULL);
#ifdef ARDUINO_BRAVO_M7
void bravoMcpSetPortDir(uint8_t chip, uint8_t port, uint8_t iodirMask, uint8_t gppuMask = 0);
void bravoMcpWritePort(uint8_t chip, uint8_t port, uint8_t value);
uint8_t bravoMcpReadPort(uint8_t chip, uint8_t port);
void bravoMcpSetPortDir16(uint8_t chip, uint16_t iodirMask, uint16_t gppuMask = 0);
void bravoMcpWritePort16(uint8_t chip, uint16_t value);
uint16_t bravoMcpReadPort16(uint8_t chip);
bool bravoMcpHealthy();
#endif
