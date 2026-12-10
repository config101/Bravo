// Standalone Y1 (24 MHz HSE) and PLL bring-up check (BRINGUP-TEST-PLAN.md §5).
// Prints live RCC clock source/frequency on Serial (D2/PB2 TX, 115200 8N1) and
// signals lock vs. fallback on LED_BUILTIN (D2, active-low):
//   - PASS_HSE (R3 HSE/PLL locked at target F_CPU): double-blink heartbeat
//   - FALLBACK_HSI (R3 HSE/PLL failed, fell back to 8 MHz HSI): 10 Hz rapid flutter
//   - PASS_HSI (8 MHz HSI selected and locked): single slow blink
//   - MISMATCH: 10 Hz rapid flutter

static const char *sysclkName(uint32_t sws) {
  switch (sws) {
    case RCC_CFGR_SWS_HSI: return "HSI";
    case RCC_CFGR_SWS_HSE: return "HSE";
    case RCC_CFGR_SWS_PLL: return "PLL";
    case RCC_CFGR_SWS_LSI: return "LSI";
    case RCC_CFGR_SWS_LSE: return "LSE";
    default: return "UNKNOWN";
  }
}

static const char *pllSrcName(uint32_t pllsrc) {
  if (pllsrc == RCC_PLLCFGR_PLLSRC_HSE) return "HSE";
  if (pllsrc == RCC_PLLCFGR_PLLSRC_HSI) return "HSI";
  return "NONE";
}

static void blinkOnce(unsigned long on_ms, unsigned long off_ms) {
  digitalWrite(LED_BUILTIN, LED_ON);
  delay(on_ms);
  digitalWrite(LED_BUILTIN, LED_OFF);
  delay(off_ms);
}

void setup() {
  pinMode(LED_BUILTIN, OUTPUT);
  digitalWrite(LED_BUILTIN, LED_OFF);
  pinMode(BUTTON_BUILTIN, INPUT);
  Serial.begin(115200);
}

void loop() {
  uint32_t sws = RCC->CFGR & RCC_CFGR_SWS;
  uint32_t pllcfgr = RCC->PLLCFGR;
  uint32_t pllsrc = pllcfgr & RCC_PLLCFGR_PLLSRC;
  static const uint8_t kPllMul[4] = {2, 3, 2, 2};
  uint8_t pllmul = kPllMul[(pllcfgr & RCC_PLLCFGR_PLLMUL) >> RCC_PLLCFGR_PLLMUL_Pos];
  bool hse_rdy = (RCC->CR & RCC_CR_HSERDY) != 0;
  bool hse_active = (sws == RCC_CFGR_SWS_HSE) ||
                    (sws == RCC_CFGR_SWS_PLL && pllsrc == RCC_PLLCFGR_PLLSRC_HSE);
#if (defined(ARDUINO_MICROPETAL_UNO_R3) || defined(ARDUINO_BRAVO_M7)) && (F_CPU != 8000000L)
  bool expect_hse = true;
#else
  bool expect_hse = false;
#endif
  bool freq_match = (SystemCoreClock == (uint32_t)F_CPU);
  const char *status;
  if (expect_hse) {
    status = (hse_active && freq_match) ? "PASS_HSE" : "FALLBACK_HSI";
  } else {
    status = (sws == RCC_CFGR_SWS_HSI && freq_match) ? "PASS_HSI" : "MISMATCH";
  }

  Serial.print("ClockCheck: status=");
  Serial.print(status);
  Serial.print(" sysclk=");
  Serial.print(sysclkName(sws));
  Serial.print(" pllsrc=");
  Serial.print(pllSrcName(pllsrc));
  Serial.print(" pllmul=");
  Serial.print((unsigned int)pllmul);
  Serial.print(" hse_rdy=");
  Serial.print(hse_rdy ? 1 : 0);
  Serial.print(" core_hz=");
  Serial.print((unsigned long)SystemCoreClock);
  Serial.print(" target_hz=");
  Serial.print((unsigned long)F_CPU);
  Serial.print(" hse_hz=");
  Serial.print((unsigned long)HSE_VALUE);
  Serial.print(" btn=");
  Serial.println(digitalRead(BUTTON_BUILTIN) == LOW ? "LOW" : "HIGH");

  if (expect_hse && hse_active && freq_match) {
    blinkOnce(100, 100);
    blinkOnce(100, 700);
  } else if (!expect_hse && sws == RCC_CFGR_SWS_HSI && freq_match) {
    blinkOnce(200, 800);
  } else {
    for (int i = 0; i < 10; i++) {
      blinkOnce(50, 50);
    }
  }
}
