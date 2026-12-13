
#include <Arduino.h>
#include <Wire.h>

extern const int PIN_SDA;
extern const int PIN_SCL;
extern const unsigned long INTERVAL;

// ================= INICJALIZACJA =================

void setup() {
    Serial.begin(115200);
    Wire.begin(PIN_SDA, PIN_SCL, 100000);

    bleSetup();
    updateLED();

    Serial.println("Uruchomiono podstawke");
}

// ================= GLOWNA PETLA =================

void loop() {
    updateLED();

    float weight = getWeight();

    if (!isfinite(weight)) {
        Serial.println("Blad odczytu wagi");
        delay(INTERVAL);
        return;
    }

    sendFrame(weight);

    Serial.printf("Masa: %.2f g\n", weight);

    delay(INTERVAL);
}
