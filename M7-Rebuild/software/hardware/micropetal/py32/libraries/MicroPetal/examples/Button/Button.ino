// Use INPUT (no internal pull-up) to preserve Rev R3's 100 kOhm x 100 nF = 10 ms
// hardware RC debounce on SW1 (PA8); Rev R1 has an external 22 kOhm pull-up on D12;
// Bravo M7 has an external 10 kOhm pull-down + 100 nF debounce on SW701 (PF7, active-HIGH).
void setup() { pinMode(LED_BUILTIN, OUTPUT); pinMode(BUTTON_BUILTIN, INPUT); }
void loop() {
#ifdef BUTTON_ACTIVE_HIGH
  bool pressed = digitalRead(BUTTON_BUILTIN) == HIGH;
#else
  bool pressed = digitalRead(BUTTON_BUILTIN) == LOW;
#endif
  digitalWrite(LED_BUILTIN, pressed ? LED_ON : LED_OFF);
}
