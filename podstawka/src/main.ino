
#include <Arduino.h>
#include <Wire.h>

extern const int PIN_SDA;
extern const int PIN_SCL;
extern const unsigned long INTERVAL;
extern const float MIN_WEIGHT;

// ================= INICJALIZACJA =================

void setup() {
    Serial.begin(115200);
    Wire.begin(PIN_SDA, PIN_SCL, 100000);

    bleSetup();

    Serial.println("Uruchomiono podstawke");
}

// ================= GLOWNA PETLA =================

void loop() {
    float weight = getWeight();

    if (!isfinite(weight)) {
        Serial.println("Blad odczytu wagi");
        delay(INTERVAL);
        return;
    }

    int fill = getFillPercent(weight);

    updateLED(fill);

    sendFrame(weight - MIN_WEIGHT, fill);

    Serial.printf("Masa: %.2f g | Napelnienie: %d%%\n",
                  weight, fill);

    delay(INTERVAL);
}
