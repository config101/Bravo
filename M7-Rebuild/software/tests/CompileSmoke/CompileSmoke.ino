#include <Arduino.h>
#ifndef ARDUINO_BRAVO_M7
#include <Wire.h>
#include <SPI.h>
#else
#include <BravoM7.h>
#endif

#ifdef ARDUINO_MICROPETAL_UNO_R3
static_assert(NUM_DIGITAL_PINS == 25, "Rev R3 expects 25 digital pins");
static_assert(BUTTON_BUILTIN == 24, "Rev R3 expects BUTTON_BUILTIN on pin 24 (PA8)");
static_assert(digitalPinHasPWM(8), "Rev R3 expects PWM on freed D8 (TIM16_CH1)");
#elif defined(ARDUINO_BRAVO_M7)
static_assert(NUM_NATIVE_PINS == 46, "Bravo M7 expects 46 native MCU pins");
static_assert(NUM_DIGITAL_PINS == 78, "Bravo M7 expects 78 total digital pins (46 native + 32 MCP23S17)");
static_assert(LED_BUILTIN == 44, "Bravo M7 expects LED_BUILTIN on pin 44 (PF9)");
static_assert(BUTTON_BUILTIN == 43, "Bravo M7 expects BUTTON_BUILTIN on pin 43 (PF7)");
static_assert(BUTTON_ACTIVE_HIGH == 1, "Bravo M7 expects active-HIGH SW701");
static_assert(BRAVO_PIN_LED_NOE == 45, "Bravo M7 expects BRAVO_PIN_LED_NOE on pin 45 (PB8)");
static_assert(digitalPinHasPWM(BRAVO_PIN_LED_NOE), "Bravo M7 enables TIM16_CH1 hardware PWM on PB8");
static_assert(!digitalPinHasPWM(0), "Bravo M7 enables hardware PWM only on BRAVO_PIN_LED_NOE");
#else
static_assert(NUM_DIGITAL_PINS == 24, "Rev R1 expects 24 digital pins");
static_assert(BUTTON_BUILTIN == 12, "Rev R1 expects BUTTON_BUILTIN on pin 12 (D12/PB14)");
static_assert(!digitalPinHasPWM(8), "Rev R1 keeps D8 PWM disabled to protect U4 CAN");
#endif

void edge() {}

void setup() {
  pinMode(LED_BUILTIN, OUTPUT);
  pinMode(BUTTON_BUILTIN, INPUT);
  Serial.begin(115200);
#ifdef ARDUINO_BRAVO_M7
  Serial.println("Bravo M7 smoke test");
  bravoResetPins();
  Serial.println(bravoMcpHealthy() ? "MCP OK" : "MCP ERR");
  bravoSetRegAInput();
  bravoSetRegBInput();
  bravoSetAddInput();
  (void)bravoReadRegA();
  (void)bravoReadRegB();
  (void)bravoReadAdd();
  bravoMcpSetPortDir(0, 0, 0xFF, 0x00);
  bravoMcpWritePort(0, 0, 0x00);
  (void)bravoMcpReadPort(0, 0);
  bravoMcpSetPortDir16(1, 0xFFFF, 0x0000);
  bravoMcpWritePort16(1, 0x0000);
  (void)bravoMcpReadPort16(1);
  tone(BRAVO_CLK_OUT, 38400, 5);
  noTone(BRAVO_CLK_OUT);
  BravoM7::setLedBrightness(50);
  BravoM7::setLedBrightness(100);
  BravoM7::setLedBrightness(0);
  BravoM7::releaseLedDimmer();
  attachInterrupt(digitalPinToInterrupt(BRAVO_CLK_IN), edge, RISING);
  detachInterrupt(BRAVO_CLK_IN);
#else
  Serial.println("MicroPetal smoke test");
  String s = "Value=";
  s += analogRead(A0);
  Serial.println(s);
  Serial.println(3.14);
  String f = String(1.234, 2);
  Serial.println(f);
  Serial.println(random(10));
  analogReadResolution(12);
  analogWriteResolution(8);
  analogWrite(3, 128);
#ifdef ARDUINO_MICROPETAL_UNO_R3
  analogWrite(8, 128);
#endif
  analogWrite(A4, 128);
  Wire.begin();
  Wire.beginTransmission(0x50);
  Wire.write(0);
  Wire.endTransmission(false);
  Wire.requestFrom((uint8_t)0x50, (size_t)1);
  Wire.end();
  SPI.begin();
  SPI.beginTransaction(SPISettings(1000000, MSBFIRST, SPI_MODE0));
  SPI.transfer((uint8_t)0);
  SPI.endTransaction();
  SPI.end();
  attachInterrupt(digitalPinToInterrupt(4), edge, RISING);
  detachInterrupt(4);
  tone(5, 440, 50);
#endif
}

void loop() {
  digitalWrite(LED_BUILTIN, LED_ON);
  delay(500);
  digitalWrite(LED_BUILTIN, LED_OFF);
  delay(500);
}
