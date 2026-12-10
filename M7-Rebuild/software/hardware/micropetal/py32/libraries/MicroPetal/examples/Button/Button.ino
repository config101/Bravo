// Use INPUT (no internal pull-up) to preserve Rev R3's 100 kOhm x 100 nF = 10 ms
// hardware RC debounce on SW1 (PA8); Rev R1 also has an external 22 kOhm pull-up on D12.
void setup() { pinMode(LED_BUILTIN, OUTPUT); pinMode(BUTTON_BUILTIN, INPUT); }
void loop() { digitalWrite(LED_BUILTIN, digitalRead(BUTTON_BUILTIN) == LOW ? LED_ON : LED_OFF); }
