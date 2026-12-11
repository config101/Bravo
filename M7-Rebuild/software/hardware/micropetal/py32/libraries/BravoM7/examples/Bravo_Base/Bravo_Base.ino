// Bravo M7 Base Template
// Ported from Bravo-V1.0/Arduino Sketches/Base/Base.ino to PY32F071R1BU6TR + BravoM7.h.
// V1.0 fixes: eliminates #define B1 A0 typo, missing pinMode(B0, INPUT), active-low
// power-up glitches, and push-pull #RST HIGH hazard via bravoResetPins().

#include <BravoM7.h>

void setup() {
  Serial.begin(115200);
  bravoResetPins();
}

void loop() {}
