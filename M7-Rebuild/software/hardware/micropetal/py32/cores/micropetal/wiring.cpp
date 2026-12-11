#include "board.h"
#include <errno.h>

#ifdef ARDUINO_BRAVO_M7
const BoardPin boardPins[NUM_NATIVE_PINS] = {
    // 0..10 (GPIOB): RX, #AO, TX, #BI, #BO, SPI_CS_ADD, MCP_NRST, SPI_CS_AB, SPI2_SCK/MISO/MOSI
    {GPIOB, 1 << 0},  {GPIOB, 1 << 1},  {GPIOB, 1 << 2},  {GPIOB, 1 << 3},  {GPIOB, 1 << 4},
    {GPIOB, 1 << 10}, {GPIOB, 1 << 11}, {GPIOB, 1 << 12}, {GPIOB, 1 << 13}, {GPIOB, 1 << 14},
    {GPIOB, 1 << 15},
    // 11..22 (GPIOA): CO, CEME, TR, #IC, #EO, HI, MI, RI, BUS3, BUS2, BUS1, CLK
    {GPIOA, 1 << 0},  {GPIOA, 1 << 1},  {GPIOA, 1 << 2},  {GPIOA, 1 << 3},  {GPIOA, 1 << 4},
    {GPIOA, 1 << 5},  {GPIOA, 1 << 6},  {GPIOA, 1 << 7},  {GPIOA, 1 << 8},  {GPIOA, 1 << 9},
    {GPIOA, 1 << 10}, {GPIOA, 1 << 15},
    // 23..38 (GPIOC): FLZ, FLN, FLC, CI, #RO, #AI, BUS7..4, RX, TX, MCU_SYSRST, TO, TI, #HI
    {GPIOC, 1 << 0},  {GPIOC, 1 << 1},  {GPIOC, 1 << 2},  {GPIOC, 1 << 3},  {GPIOC, 1 << 4},
    {GPIOC, 1 << 5},  {GPIOC, 1 << 6},  {GPIOC, 1 << 7},  {GPIOC, 1 << 8},  {GPIOC, 1 << 9},
    {GPIOC, 1 << 10}, {GPIOC, 1 << 11}, {GPIOC, 1 << 12}, {GPIOC, 1 << 13}, {GPIOC, 1 << 14},
    {GPIOC, 1 << 15},
    // 39..44 (GPIOF): EC, ES, BUS0, CLK_OUT, MANUAL_CLK, LED_STATUS
    {GPIOF, 1 << 3},  {GPIOF, 1 << 4},  {GPIOF, 1 << 5},  {GPIOF, 1 << 6},  {GPIOF, 1 << 7},
    {GPIOF, 1 << 9},
    // 45 (GPIOB): LED_NOE (TIM16_CH1 AF2 hardware PWM -> R35 -> RH.21)
    {GPIOB, 1 << 8},
};
#else
const BoardPin boardPins[NUM_NATIVE_PINS] = {
    {GPIOB, 1 << 0},  {GPIOB, 1 << 1},  {GPIOB, 1 << 2},  {GPIOB, 1 << 3},
    {GPIOB, 1 << 4},  {GPIOB, 1 << 5},  {GPIOB, 1 << 6},  {GPIOB, 1 << 7},
    {GPIOB, 1 << 8},  {GPIOB, 1 << 9},  {GPIOB, 1 << 12}, {GPIOB, 1 << 15},
    {GPIOB, 1 << 14}, {GPIOB, 1 << 13}, {GPIOA, 1 << 0},  {GPIOA, 1 << 1},
    {GPIOA, 1 << 2},  {GPIOA, 1 << 3},  {GPIOA, 1 << 4},  {GPIOA, 1 << 5},
    {GPIOA, 1 << 6},  {GPIOA, 1 << 7},  {GPIOB, 1 << 11}, {GPIOB, 1 << 10}
#ifdef ARDUINO_MICROPETAL_UNO_R3
    , {GPIOA, 1 << 8}
#endif
};
#endif

static int readBits = 10, writeBits = 8;
static void detachOutput(uint8_t p);
static voidFuncPtr callbacks[16] = {};
static voidFuncPtrParam paramCallbacks[16] = {};
static void *callbackParams[16] = {};
static uint8_t interruptOwner[16];
static uint8_t lineOf(uint16_t mask) { return __builtin_ctz(mask); }

#ifdef ARDUINO_BRAVO_M7
// Dual-MCP23S17 SPI2 expander driver (U10: chip=0, addr=0b000, CS=PB12; U11: chip=1, addr=0b001, CS=PB10).
static constexpr uint8_t MCP_REG_IODIRA = 0x00;
static constexpr uint8_t MCP_REG_IOCON = 0x0A;
static constexpr uint8_t MCP_REG_GPPUA = 0x0C;
static constexpr uint8_t MCP_REG_GPIOA = 0x12;
static constexpr uint8_t MCP_REG_OLATA = 0x14;
static constexpr uint8_t MCP_IOCON_HAEN = 0x08;

static SPI_HandleTypeDef mcpSpi = {};
static uint8_t mcpIodir[2][2] = {{0xFF, 0xFF}, {0xFF, 0xFF}};
static uint8_t mcpGppu[2][2] = {{0x00, 0x00}, {0x00, 0x00}};
static uint8_t mcpOlat[2][2] = {{0x00, 0x00}, {0x00, 0x00}};
static bool mcpHealthy = false;

static inline uint16_t mcpCsMask(uint8_t chip) {
  return chip == 0 ? GPIO_PIN_12 : GPIO_PIN_10;
}

static inline void mcpCsLow(uint8_t chip) {
  GPIOB->BRR = mcpCsMask(chip);
}

static inline void mcpCsHigh(uint8_t chip) {
  uint32_t guard = 100000;
  while ((SPI2->SR & SPI_SR_BSY) && --guard) {}
  GPIOB->BSRR = mcpCsMask(chip);
  delayMicroseconds(1);
}

static uint8_t mcpSpiXfer(uint8_t b) {
  uint32_t guard = 100000;
  while (!(SPI2->SR & SPI_SR_TXE) && --guard) {}
  if (!guard) return 0;
  *(__IO uint8_t *)&SPI2->DR = b;
  guard = 100000;
  while (!(SPI2->SR & SPI_SR_RXNE) && --guard) {}
  return guard ? *(__IO uint8_t *)&SPI2->DR : 0;
}

static void mcpWriteRegRaw(uint8_t chip, uint8_t opcode, uint8_t reg, uint8_t val) {
  mcpCsLow(chip);
  mcpSpiXfer(opcode);
  mcpSpiXfer(reg);
  mcpSpiXfer(val);
  mcpCsHigh(chip);
}

static void mcpWriteReg(uint8_t chip, uint8_t reg, uint8_t val) {
  mcpWriteRegRaw(chip, (uint8_t)(0x40U | (chip << 1)), reg, val);
}

static void mcpWriteReg16(uint8_t chip, uint8_t reg, uint16_t val) {
  mcpCsLow(chip);
  mcpSpiXfer((uint8_t)(0x40U | (chip << 1)));
  mcpSpiXfer(reg);
  mcpSpiXfer((uint8_t)(val & 0xFFU));
  mcpSpiXfer((uint8_t)(val >> 8));
  mcpCsHigh(chip);
}

static uint8_t mcpReadReg(uint8_t chip, uint8_t reg) {
  mcpCsLow(chip);
  mcpSpiXfer((uint8_t)(0x41U | (chip << 1)));
  mcpSpiXfer(reg);
  uint8_t val = mcpSpiXfer(0x00);
  mcpCsHigh(chip);
  return val;
}

static uint16_t mcpReadReg16(uint8_t chip, uint8_t reg) {
  mcpCsLow(chip);
  mcpSpiXfer((uint8_t)(0x41U | (chip << 1)));
  mcpSpiXfer(reg);
  uint8_t lo = mcpSpiXfer(0x00);
  uint8_t hi = mcpSpiXfer(0x00);
  mcpCsHigh(chip);
  return (uint16_t)lo | ((uint16_t)hi << 8);
}

void bravoMcpSetPortDir(uint8_t chip, uint8_t port, uint8_t iodirMask, uint8_t gppuMask) {
  if (chip > 1 || port > 1) return;
  if (mcpGppu[chip][port] != gppuMask) {
    mcpGppu[chip][port] = gppuMask;
    mcpWriteReg(chip, (uint8_t)(MCP_REG_GPPUA + port), gppuMask);
  }
  if (mcpIodir[chip][port] != iodirMask) {
    mcpIodir[chip][port] = iodirMask;
    mcpWriteReg(chip, (uint8_t)(MCP_REG_IODIRA + port), iodirMask);
  }
}

void bravoMcpWritePort(uint8_t chip, uint8_t port, uint8_t value) {
  if (chip > 1 || port > 1) return;
  if (mcpOlat[chip][port] != value) {
    mcpOlat[chip][port] = value;
    mcpWriteReg(chip, (uint8_t)(MCP_REG_OLATA + port), value);
  }
}

uint8_t bravoMcpReadPort(uint8_t chip, uint8_t port) {
  if (chip > 1 || port > 1) return 0;
  return mcpReadReg(chip, (uint8_t)(MCP_REG_GPIOA + port));
}

void bravoMcpSetPortDir16(uint8_t chip, uint16_t iodirMask, uint16_t gppuMask) {
  if (chip > 1) return;
  uint8_t gLo = (uint8_t)(gppuMask & 0xFFU);
  uint8_t gHi = (uint8_t)(gppuMask >> 8);
  if (mcpGppu[chip][0] != gLo || mcpGppu[chip][1] != gHi) {
    mcpGppu[chip][0] = gLo;
    mcpGppu[chip][1] = gHi;
    mcpWriteReg16(chip, MCP_REG_GPPUA, gppuMask);
  }
  uint8_t dLo = (uint8_t)(iodirMask & 0xFFU);
  uint8_t dHi = (uint8_t)(iodirMask >> 8);
  if (mcpIodir[chip][0] != dLo || mcpIodir[chip][1] != dHi) {
    mcpIodir[chip][0] = dLo;
    mcpIodir[chip][1] = dHi;
    mcpWriteReg16(chip, MCP_REG_IODIRA, iodirMask);
  }
}

void bravoMcpWritePort16(uint8_t chip, uint16_t value) {
  if (chip > 1) return;
  uint8_t lo = (uint8_t)(value & 0xFFU);
  uint8_t hi = (uint8_t)(value >> 8);
  if (mcpOlat[chip][0] != lo || mcpOlat[chip][1] != hi) {
    mcpOlat[chip][0] = lo;
    mcpOlat[chip][1] = hi;
    mcpWriteReg16(chip, MCP_REG_OLATA, value);
  }
}

uint16_t bravoMcpReadPort16(uint8_t chip) {
  if (chip > 1) return 0;
  return mcpReadReg16(chip, MCP_REG_GPIOA);
}

bool bravoMcpHealthy() { return mcpHealthy; }
#endif

void boardAlternate(uint8_t p, uint8_t af, uint32_t mode, uint32_t pull) {
  if (p >= NUM_NATIVE_PINS) return;
  GPIO_InitTypeDef g = {};
  g.Pin = boardPins[p].mask;
  g.Mode = mode;
  g.Pull = pull;
  g.Speed = GPIO_SPEED_FREQ_HIGH;
  g.Alternate = af;
  HAL_GPIO_Init(boardPins[p].port, &g);
}

void pinMode(pin_size_t p, PinMode m) {
  if (p >= NUM_DIGITAL_PINS) return;
#ifdef ARDUINO_BRAVO_M7
  if (p >= NUM_NATIVE_PINS) {
    uint8_t idx = (uint8_t)(p - NUM_NATIVE_PINS);
    uint8_t chip = idx >> 4;
    uint8_t port = (idx >> 3) & 1U;
    uint8_t bit = (uint8_t)(1U << (idx & 7U));
    uint8_t iodir = mcpIodir[chip][port];
    uint8_t gppu = mcpGppu[chip][port];
    if (m == OUTPUT || m == OUTPUT_OPENDRAIN) {
      iodir &= (uint8_t)~bit;
      gppu &= (uint8_t)~bit;
    } else if (m == INPUT_PULLUP) {
      iodir |= bit;
      gppu |= bit;
    } else {
      // INPUT and unsupported INPUT_PULLDOWN degrade safely to INPUT.
      iodir |= bit;
      gppu &= (uint8_t)~bit;
    }
    bravoMcpSetPortDir(chip, port, iodir, gppu);
    return;
  }
#endif
  detachOutput(p);
  GPIO_InitTypeDef g = {};
  g.Pin = boardPins[p].mask;
#ifdef ARDUINO_BRAVO_M7
  // PY32F071 PC13..PC15 backup-domain pins are rated <= 2 MHz / 3 mA.
  g.Speed = (boardPins[p].port == GPIOC &&
             (boardPins[p].mask & (GPIO_PIN_13 | GPIO_PIN_14 | GPIO_PIN_15)))
                ? GPIO_SPEED_FREQ_LOW
                : GPIO_SPEED_FREQ_HIGH;
#else
  g.Speed = GPIO_SPEED_FREQ_HIGH;
#endif
  g.Mode = m == OUTPUT            ? GPIO_MODE_OUTPUT_PP
           : m == OUTPUT_OPENDRAIN ? GPIO_MODE_OUTPUT_OD
                                   : GPIO_MODE_INPUT;
  g.Pull = m == INPUT_PULLUP     ? GPIO_PULLUP
           : m == INPUT_PULLDOWN ? GPIO_PULLDOWN
                                 : GPIO_NOPULL;
  HAL_GPIO_Init(boardPins[p].port, &g);
}

void digitalWrite(pin_size_t p, PinStatus value) {
  if (p >= NUM_DIGITAL_PINS) return;
#ifdef ARDUINO_BRAVO_M7
  if (p >= NUM_NATIVE_PINS) {
    uint8_t idx = (uint8_t)(p - NUM_NATIVE_PINS);
    uint8_t chip = idx >> 4;
    uint8_t port = (idx >> 3) & 1U;
    uint8_t bit = (uint8_t)(1U << (idx & 7U));
    uint8_t olat = mcpOlat[chip][port];
    if (value == LOW)
      olat &= (uint8_t)~bit;
    else
      olat |= bit;
    bravoMcpWritePort(chip, port, olat);
    return;
  }
#endif
  detachOutput(p);
  HAL_GPIO_WritePin(boardPins[p].port, boardPins[p].mask,
                    value == LOW ? GPIO_PIN_RESET : GPIO_PIN_SET);
}

PinStatus digitalRead(pin_size_t p) {
  if (p >= NUM_DIGITAL_PINS) return LOW;
#ifdef ARDUINO_BRAVO_M7
  if (p >= NUM_NATIVE_PINS) {
    uint8_t idx = (uint8_t)(p - NUM_NATIVE_PINS);
    uint8_t chip = idx >> 4;
    uint8_t port = (idx >> 3) & 1U;
    uint8_t bit = (uint8_t)(1U << (idx & 7U));
    return (bravoMcpReadPort(chip, port) & bit) ? HIGH : LOW;
  }
#endif
  return HAL_GPIO_ReadPin(boardPins[p].port, boardPins[p].mask) ? HIGH : LOW;
}

void yield() {}
unsigned long millis() { return HAL_GetTick(); }
unsigned long micros() {
  uint32_t m1, m2, t;
  do {
    m1 = millis();
    t = SysTick->VAL;
    m2 = millis();
  } while (m1 != m2);
  if ((SCB->ICSR & SCB_ICSR_PENDSTSET_Msk) && t > 0) m1++;
  return m1 * 1000 + (SysTick->LOAD + 1 - t) / (SystemCoreClock / 1000000);
}
void delay(unsigned long ms) {
  uint32_t t = millis();
  while ((uint32_t)(millis() - t) < ms) yield();
}
void delayMicroseconds(unsigned int us) {
  uint32_t t = micros();
  while ((uint32_t)(micros() - t) < us) {}
}
unsigned long pulseIn(pin_size_t p, uint8_t state, unsigned long timeout) {
  uint32_t t = micros();
  auto expired = [&]() { return (uint32_t)(micros() - t) >= timeout; };
  while (digitalRead(p) == state)
    if (expired()) return 0;
  while (digitalRead(p) != state)
    if (expired()) return 0;
  uint32_t start = micros();
  while (digitalRead(p) == state)
    if (expired()) return 0;
  return micros() - start;
}
unsigned long pulseInLong(pin_size_t p, uint8_t state, unsigned long timeout) {
  return pulseIn(p, state, timeout);
}
void shiftOut(pin_size_t d, pin_size_t c, BitOrder order, uint8_t v) {
  for (int i = 0; i < 8; i++) {
    digitalWrite(d, (v & (1 << (order == LSBFIRST ? i : 7 - i))) ? HIGH : LOW);
    digitalWrite(c, HIGH);
    digitalWrite(c, LOW);
  }
}
uint8_t shiftIn(pin_size_t d, pin_size_t c, BitOrder order) {
  uint8_t v = 0;
  for (int i = 0; i < 8; i++) {
    digitalWrite(c, HIGH);
    if (digitalRead(d)) v |= 1 << (order == LSBFIRST ? i : 7 - i);
    digitalWrite(c, LOW);
  }
  return v;
}
void analogReadResolution(int b) {
  if (b >= 1 && b <= 16) readBits = b;
}
void analogWriteResolution(int b) {
  if (b >= 1 && b <= 12) writeBits = b;
}
void analogReference(uint8_t mode) { (void)mode; } // DEFAULT: VCCA; no external AREF pin.

#ifndef ARDUINO_BRAVO_M7
int analogRead(pin_size_t p) {
  if (p < 8) p += 14;
  if (p < 14 || p > 21) return 0;
  GPIO_InitTypeDef g = {};
  g.Pin = boardPins[p].mask;
  g.Mode = GPIO_MODE_ANALOG;
  HAL_GPIO_Init(GPIOA, &g);
  __HAL_RCC_ADC_CLK_ENABLE();
  ADC_HandleTypeDef h = {};
  h.Instance = ADC1;
  __HAL_RCC_ADC_CONFIG(SystemCoreClock > 64000000UL ? RCC_ADCCLKSOURCE_PCLK_DIV6
                                                    : RCC_ADCCLKSOURCE_PCLK_DIV4);
  h.Init.Resolution = ADC_RESOLUTION_12B;
  h.Init.DataAlign = ADC_DATAALIGN_RIGHT;
  h.Init.ScanConvMode = ADC_SCAN_DISABLE;
  h.Init.ContinuousConvMode = DISABLE;
  h.Init.NbrOfConversion = 1;
  h.Init.ExternalTrigConv = ADC_SOFTWARE_START;
  if (HAL_ADC_Init(&h) != HAL_OK) return 0;
  HAL_ADCEx_Calibration_Start(&h);
  ADC_ChannelConfTypeDef ch = {};
  ch.Channel = p - 14;
  ch.Rank = 1;
  ch.SamplingTime = ADC_SAMPLETIME_239CYCLES_5;
  HAL_ADC_ConfigChannel(&h, &ch);
  HAL_ADC_Start(&h);
  int value = 0;
  if (HAL_ADC_PollForConversion(&h, 20) == HAL_OK) value = HAL_ADC_GetValue(&h);
  HAL_ADC_Stop(&h);
  return readBits > 12 ? value << (readBits - 12) : value >> (12 - readBits);
}

// Independent timer/channel entries: D3-D7, D9, D11 (plus D8 on R3). DAC is A4/A5.
struct PwmPin { uint8_t pin; TIM_TypeDef *timer; uint32_t channel; uint8_t af; };
static const PwmPin pwmPins[]={{3,TIM2,TIM_CHANNEL_2,2},{4,TIM3,TIM_CHANNEL_1,1},{5,TIM3,TIM_CHANNEL_2,1},{6,TIM1,TIM_CHANNEL_3,11},{7,TIM1,TIM_CHANNEL_1,11},
#ifdef ARDUINO_MICROPETAL_UNO_R3
 {8,TIM16,TIM_CHANNEL_1,2},
#endif
 {9,TIM17,TIM_CHANNEL_1,2},{11,TIM15,TIM_CHANNEL_2,1}};

static void detachOutput(uint8_t p) {
  bool wasActive = false;
  for (auto &entry : pwmPins)
    if (entry.pin == p) {
      uint32_t enable = TIM_CCER_CC1E << entry.channel;
      wasActive = (entry.timer->CCER & enable) != 0;
      entry.timer->CCER &= ~enable;
    }
  if (p == A4) {
    wasActive = (DAC1->CR & DAC_CR_EN1) != 0;
    DAC1->CR &= ~DAC_CR_EN1;
  }
  if (p == A5) {
    wasActive = (DAC1->CR & DAC_CR_EN2) != 0;
    DAC1->CR &= ~DAC_CR_EN2;
  }
  if (wasActive) {
    GPIO_InitTypeDef g = {};
    g.Pin = boardPins[p].mask;
    g.Mode = GPIO_MODE_OUTPUT_PP;
    g.Speed = GPIO_SPEED_FREQ_HIGH;
    HAL_GPIO_Init(boardPins[p].port, &g);
  }
}

void analogWrite(pin_size_t p, int value) {
  uint32_t top = (1UL << writeBits) - 1;
  value = constrain(value, 0, (int)top);
  if (p == A4 || p == A5) {
    __HAL_RCC_DAC1_CLK_ENABLE();
    GPIO_InitTypeDef g = {};
    g.Pin = boardPins[p].mask;
    g.Mode = GPIO_MODE_ANALOG;
    HAL_GPIO_Init(GPIOA, &g);
    DAC_HandleTypeDef h = {};
    h.Instance = DAC1;
    HAL_DAC_Init(&h);
    DAC_ChannelConfTypeDef c = {};
    c.DAC_Trigger = DAC_TRIGGER_NONE;
    c.DAC_OutputBuffer = DAC_OUTPUTBUFFER_ENABLE;
    uint32_t channel = p == A4 ? DAC_CHANNEL_1 : DAC_CHANNEL_2;
    HAL_DAC_ConfigChannel(&h, &c, channel);
    HAL_DAC_SetValue(&h, channel, DAC_ALIGN_12B_R, (uint32_t)value * 4095 / top);
    HAL_DAC_Start(&h, channel);
    return;
  }
  for (auto &entry : pwmPins)
    if (entry.pin == p) {
      __HAL_RCC_TIM1_CLK_ENABLE();
      __HAL_RCC_TIM2_CLK_ENABLE();
      __HAL_RCC_TIM3_CLK_ENABLE();
      __HAL_RCC_TIM15_CLK_ENABLE();
#ifdef ARDUINO_MICROPETAL_UNO_R3
      __HAL_RCC_TIM16_CLK_ENABLE();
#endif
      __HAL_RCC_TIM17_CLK_ENABLE();
      boardAlternate(p, entry.af);
      TIM_HandleTypeDef h = {};
      h.Instance = entry.timer;
      h.Init.Prescaler = SystemCoreClock / 1000000 - 1;
      h.Init.CounterMode = TIM_COUNTERMODE_UP;
      h.Init.Period = 999;
      h.Init.ClockDivision = TIM_CLOCKDIVISION_DIV1;
      // Don't reinitialize a timer already running: preserve its other PWM channel.
      if (!(entry.timer->CR1 & TIM_CR1_CEN))
        HAL_TIM_PWM_Init(&h);
      else
        h.State = HAL_TIM_STATE_READY;
      TIM_OC_InitTypeDef c = {};
      c.OCMode = TIM_OCMODE_PWM1;
      c.Pulse = (uint32_t)value * 1000 / top;
      c.OCPolarity = TIM_OCPOLARITY_HIGH;
      c.OCNPolarity = TIM_OCNPOLARITY_HIGH;
      HAL_TIM_PWM_ConfigChannel(&h, &c, entry.channel);
      HAL_TIM_PWM_Start(&h, entry.channel);
      return;
    }
  pinMode(p, OUTPUT);
  digitalWrite(p, value > (int)(top / 2) ? HIGH : LOW);
}
#else
int analogRead(pin_size_t p) {
  (void)p;
  return 0;
}
static bool tim16Active = false;
static void detachOutput(uint8_t p) {
  if (p == BRAVO_PIN_LED_NOE && tim16Active) {
    TIM16->CCER &= ~(TIM_CCER_CC1E << TIM_CHANNEL_1);
    TIM16->CR1 &= ~TIM_CR1_CEN;
    tim16Active = false;
    GPIO_InitTypeDef g = {};
    g.Pin = boardPins[p].mask;
    g.Mode = GPIO_MODE_OUTPUT_PP;
    g.Speed = GPIO_SPEED_FREQ_HIGH;
    HAL_GPIO_Init(boardPins[p].port, &g);
  }
}
void analogWrite(pin_size_t p, int value) {
  uint32_t top = (1UL << writeBits) - 1;
  value = constrain(value, 0, (int)top);
  if (p == BRAVO_PIN_LED_NOE) {
    __HAL_RCC_TIM16_CLK_ENABLE();
    boardAlternate(p, GPIO_AF2_TIM16);
    TIM_HandleTypeDef h = {};
    h.Instance = TIM16;
    h.Init.Prescaler = SystemCoreClock / 1000000 - 1;
    h.Init.CounterMode = TIM_COUNTERMODE_UP;
    h.Init.Period = 999;
    h.Init.ClockDivision = TIM_CLOCKDIVISION_DIV1;
    if (!(TIM16->CR1 & TIM_CR1_CEN))
      HAL_TIM_PWM_Init(&h);
    else
      h.State = HAL_TIM_STATE_READY;
    TIM_OC_InitTypeDef c = {};
    c.OCMode = TIM_OCMODE_PWM1;
    c.Pulse = (uint32_t)value * 1000 / top;
    c.OCPolarity = TIM_OCPOLARITY_HIGH;
    c.OCNPolarity = TIM_OCNPOLARITY_HIGH;
    HAL_TIM_PWM_ConfigChannel(&h, &c, TIM_CHANNEL_1);
    HAL_TIM_PWM_Start(&h, TIM_CHANNEL_1);
    tim16Active = true;
    return;
  }
  pinMode(p, OUTPUT);
  digitalWrite(p, value > (int)(top / 2) ? HIGH : LOW);
}
#endif

void detachInterrupt(pin_size_t p) {
  if (p >= NUM_NATIVE_PINS) return;
  uint8_t line = lineOf(boardPins[p].mask);
  if (interruptOwner[line] != p) return;
  EXTI->IMR &= ~boardPins[p].mask;
  callbacks[line] = nullptr;
  paramCallbacks[line] = nullptr;
}

void attachInterrupt(pin_size_t p, voidFuncPtr f, PinStatus mode) {
  if (p >= NUM_NATIVE_PINS) return;
  uint8_t line = lineOf(boardPins[p].mask);
  callbacks[line] = f;
  paramCallbacks[line] = nullptr;
  interruptOwner[line] = p;
  GPIO_InitTypeDef g = {};
  g.Pin = boardPins[p].mask;
  g.Mode = mode == RISING    ? GPIO_MODE_IT_RISING
           : mode == FALLING ? GPIO_MODE_IT_FALLING
                             : GPIO_MODE_IT_RISING_FALLING;
  g.Pull = GPIO_NOPULL;
  HAL_GPIO_Init(boardPins[p].port, &g);
  IRQn_Type irq = line < 2 ? EXTI0_1_IRQn : line < 4 ? EXTI2_3_IRQn : EXTI4_15_IRQn;
  HAL_NVIC_SetPriority(irq, 2, 0);
  HAL_NVIC_EnableIRQ(irq);
}

void attachInterruptParam(pin_size_t p, voidFuncPtrParam f, PinStatus m, void *arg) {
  if (p >= NUM_NATIVE_PINS) return;
  attachInterrupt(p, nullptr, m);
  int l = lineOf(boardPins[p].mask);
  callbackParams[l] = arg;
  paramCallbacks[l] = f;
}

extern "C" void HAL_GPIO_EXTI_Callback(uint16_t mask) {
  int line = lineOf(mask);
  if (callbacks[line]) callbacks[line]();
  if (paramCallbacks[line]) paramCallbacks[line](callbackParams[line]);
}
extern "C" void EXTI0_1_IRQHandler() {
  HAL_GPIO_EXTI_IRQHandler(1);
  HAL_GPIO_EXTI_IRQHandler(2);
}
extern "C" void EXTI2_3_IRQHandler() {
  HAL_GPIO_EXTI_IRQHandler(4);
  HAL_GPIO_EXTI_IRQHandler(8);
}
extern "C" void EXTI4_15_IRQHandler() {
  for (int i = 4; i < 16; i++) HAL_GPIO_EXTI_IRQHandler(1 << i);
}
extern "C" void SysTick_Handler() { HAL_IncTick(); }

static void SystemClock_Config() {
#if defined(ARDUINO_MICROPETAL_UNO_R3) || defined(ARDUINO_BRAVO_M7)
#if F_CPU == 8000000L
  return;
#elif F_CPU == 24000000L || F_CPU == 48000000L || F_CPU == 72000000L
  static_assert((uint32_t)HSE_VALUE == 24000000UL,
                "24 MHz HSE boards require HSE_VALUE=24000000");
  RCC_OscInitTypeDef osc = {};
  osc.OscillatorType = RCC_OSCILLATORTYPE_HSE;
  osc.HSEState = RCC_HSE_ON;
  osc.HSEFreq = RCC_HSE_16_32MHz;
  RCC_ClkInitTypeDef clk = {};
  clk.ClockType = RCC_CLOCKTYPE_HCLK | RCC_CLOCKTYPE_SYSCLK | RCC_CLOCKTYPE_PCLK1;
  clk.AHBCLKDivider = RCC_SYSCLK_DIV1;
  clk.APB1CLKDivider = RCC_HCLK_DIV1;
#if F_CPU == 24000000L
  osc.PLL.PLLState = RCC_PLL_OFF;
  clk.SYSCLKSource = RCC_SYSCLKSOURCE_HSE;
  uint32_t latency = FLASH_LATENCY_0;
#elif F_CPU == 48000000L
  osc.PLL.PLLState = RCC_PLL_ON;
  osc.PLL.PLLSource = RCC_PLLSOURCE_HSE;
  osc.PLL.PLLMUL = RCC_PLL_MUL2;
  clk.SYSCLKSource = RCC_SYSCLKSOURCE_PLLCLK;
  uint32_t latency = FLASH_LATENCY_1;
#else
  osc.PLL.PLLState = RCC_PLL_ON;
  osc.PLL.PLLSource = RCC_PLLSOURCE_HSE;
  osc.PLL.PLLMUL = RCC_PLL_MUL3;
  clk.SYSCLKSource = RCC_SYSCLKSOURCE_PLLCLK;
  uint32_t latency = FLASH_LATENCY_2;
#endif
  if (HAL_RCC_OscConfig(&osc) != HAL_OK || HAL_RCC_ClockConfig(&clk, latency) != HAL_OK) {
    HAL_RCC_DeInit();
    __HAL_FLASH_SET_LATENCY(FLASH_LATENCY_0);
  }
#else
#error "Unsupported F_CPU (supported: 8000000L, 24000000L, 48000000L, 72000000L)"
#endif
#endif
}

void init() {
  HAL_Init();
  SystemClock_Config();
  SystemCoreClockUpdate();
  HAL_SYSTICK_Config(SystemCoreClock / 1000);
  __HAL_RCC_GPIOA_CLK_ENABLE();
  __HAL_RCC_GPIOB_CLK_ENABLE();
  __HAL_RCC_GPIOC_CLK_ENABLE();
  __HAL_RCC_GPIOF_CLK_ENABLE();
  __HAL_RCC_SYSCFG_CLK_ENABLE();
  digitalWrite(LED_BUILTIN, LED_OFF);
  pinMode(LED_BUILTIN, OUTPUT);
}

void initVariant() {
#ifdef ARDUINO_BRAVO_M7
  // 1. Pre-drive CS_AB (PB12), CS_ADD (PB10), and MCP_NRST (PB11) HIGH before reset pulse.
  digitalWrite(BRAVO_PIN_MCP_CS_AB, HIGH);
  digitalWrite(BRAVO_PIN_MCP_CS_ADD, HIGH);
  digitalWrite(BRAVO_PIN_MCP_NRST, HIGH);
  pinMode(BRAVO_PIN_MCP_CS_AB, OUTPUT);
  pinMode(BRAVO_PIN_MCP_CS_ADD, OUTPUT);
  pinMode(BRAVO_PIN_MCP_NRST, OUTPUT);

  // 2. Pulse MCP_NRST LOW >= 20 us (T_RSTL >= 1 us), then HIGH + 100 us settle.
  digitalWrite(BRAVO_PIN_MCP_NRST, LOW);
  delayMicroseconds(20);
  digitalWrite(BRAVO_PIN_MCP_NRST, HIGH);
  delayMicroseconds(100);

  // 3. Configure SPI2 (PB13=SCK, PB14=MISO, PB15=MOSI, AF0) Master Mode 0, <= 10 MHz.
  __HAL_RCC_SPI2_CLK_ENABLE();
  boardAlternate(BRAVO_PIN_MCP_SCK, GPIO_AF0_SPI2);
  boardAlternate(BRAVO_PIN_MCP_MISO, GPIO_AF0_SPI2);
  boardAlternate(BRAVO_PIN_MCP_MOSI, GPIO_AF0_SPI2);

  static const uint32_t prescalers[] = {
      SPI_BAUDRATEPRESCALER_2,   SPI_BAUDRATEPRESCALER_4,  SPI_BAUDRATEPRESCALER_8,
      SPI_BAUDRATEPRESCALER_16,  SPI_BAUDRATEPRESCALER_32, SPI_BAUDRATEPRESCALER_64,
      SPI_BAUDRATEPRESCALER_128, SPI_BAUDRATEPRESCALER_256,
  };
  uint32_t pclk1 = HAL_RCC_GetPCLK1Freq();
  int prescIdx = 0;
  while (prescIdx < 7 && (pclk1 / (2UL << prescIdx)) > 10000000UL) prescIdx++;

  mcpSpi.Instance = SPI2;
  mcpSpi.Init.Mode = SPI_MODE_MASTER;
  mcpSpi.Init.Direction = SPI_DIRECTION_2LINES;
  mcpSpi.Init.DataSize = SPI_DATASIZE_8BIT;
  mcpSpi.Init.CLKPolarity = SPI_POLARITY_LOW;
  mcpSpi.Init.CLKPhase = SPI_PHASE_1EDGE;
  mcpSpi.Init.NSS = SPI_NSS_SOFT;
  mcpSpi.Init.BaudRatePrescaler = prescalers[prescIdx];
  mcpSpi.Init.FirstBit = SPI_FIRSTBIT_MSB;
  mcpSpi.Init.CRCCalculation = SPI_CRCCALCULATION_DISABLE;
  mcpSpi.Init.CRCPolynomial = 7;
  HAL_SPI_Init(&mcpSpi);
  __HAL_SPI_ENABLE(&mcpSpi);

  // 4. Enable HAEN=1 (BANK=0, SEQOP=0) on U10 (PB12) and U11 (PB10) using opcode 0x40.
  mcpWriteRegRaw(0, 0x40, MCP_REG_IOCON, MCP_IOCON_HAEN);
  mcpWriteRegRaw(1, 0x40, MCP_REG_IOCON, MCP_IOCON_HAEN);

  // 5. Verify hardware-addressed readback (0x41 on U10, 0x43 on U11) and reset shadows.
  uint8_t r0 = mcpReadReg(0, MCP_REG_IOCON);
  uint8_t r1 = mcpReadReg(1, MCP_REG_IOCON);
  mcpHealthy = (r0 == MCP_IOCON_HAEN && r1 == MCP_IOCON_HAEN);
  for (int c = 0; c < 2; c++) {
    for (int p = 0; p < 2; p++) {
      mcpIodir[c][p] = 0xFF;
      mcpGppu[c][p] = 0x00;
      mcpOlat[c][p] = 0x00;
    }
  }
#endif
}

int main() {
  init();
  initVariant();
  setup();
  for (;;) {
    loop();
    yield();
  }
}

extern "C" void *_sbrk(ptrdiff_t n) {
  extern char end;
  static char *heap = &end;
  char *old = heap;
  if (heap + n > (char *)__get_MSP() - 1024 || heap + n < &end) {
    errno = ENOMEM;
    return (void *)-1;
  }
  heap += n;
  return old;
}

extern "C" void _init() {}
extern "C" void _fini() {}

static volatile int tonePin = -1;
static volatile uint32_t toneEnd = 0;
static volatile bool toneFinite = false, toneLevel = false;

void noTone(uint8_t p) {
  if (tonePin == p) {
    TIM14->CR1 = 0;
    HAL_NVIC_DisableIRQ(TIM14_IRQn);
    tonePin = -1;
    digitalWrite(p, LOW);
  }
}

void tone(uint8_t p, unsigned int frequency, unsigned long duration) {
  if (p >= NUM_NATIVE_PINS || !frequency) return;
  if (tonePin >= 0) noTone(tonePin);
#ifdef ARDUINO_BRAVO_M7
  frequency = constrain(frequency, 8U, 50000U);
#else
  frequency = constrain(frequency, 8U, 20000U);
#endif
  pinMode(p, OUTPUT);
  tonePin = p;
  toneFinite = duration != 0;
  toneEnd = millis() + duration;
  toneLevel = false;
  __HAL_RCC_TIM14_CLK_ENABLE();
  TIM_HandleTypeDef h = {};
  h.Instance = TIM14;
  h.Init.Prescaler = SystemCoreClock / 1000000 - 1;
  h.Init.CounterMode = TIM_COUNTERMODE_UP;
  h.Init.Period = 1000000 / (2 * frequency) - 1;
  HAL_TIM_Base_Init(&h);
  HAL_NVIC_SetPriority(TIM14_IRQn, 2, 0);
  HAL_NVIC_EnableIRQ(TIM14_IRQn);
  HAL_TIM_Base_Start_IT(&h);
}

extern "C" void TIM14_IRQHandler() {
  if (TIM14->SR & TIM_SR_UIF) {
    TIM14->SR = ~TIM_SR_UIF;
    if (tonePin < 0) return;
    if (toneFinite && (int32_t)(millis() - toneEnd) >= 0) {
      noTone(tonePin);
      return;
    }
    toneLevel = !toneLevel;
    digitalWrite(tonePin, toneLevel ? HIGH : LOW);
  }
}

extern "C" {
#include <errno.h>
#include <stdint.h>
#include <sys/stat.h>
int _write(int fd, char *data, int len) { (void)fd; (void)data; (void)len; errno = ENOSYS; return -1; }
int _read(int fd, char *data, int len) { (void)fd; (void)data; (void)len; errno = ENOSYS; return -1; }
int _close(int fd) { (void)fd; errno = EBADF; return -1; }
int _fstat(int fd, struct stat *st) { (void)fd; st->st_mode = S_IFCHR; return 0; }
int _isatty(int fd) { return fd >= 0 && fd <= 2; }
int _lseek(int fd, int offset, int whence) { (void)fd; (void)offset; (void)whence; errno = ESPIPE; return -1; }
int _getpid(void) { return 1; }
int _kill(int pid, int sig) { (void)pid; (void)sig; errno = EINVAL; return -1; }
void _exit(int status) { (void)status; while (1) {} }
}

long random(long max) { return max > 0 ? rand() % max : 0; }
long random(long min, long max) { return min < max ? min + random(max - min) : min; }
void randomSeed(unsigned long seed) {
  if (seed) srand(seed);
}
