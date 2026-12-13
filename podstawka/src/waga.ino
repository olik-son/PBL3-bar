
#include <Arduino.h>
#include <Wire.h>

// ================= KONFIGURACJA =================

const int PIN_SDA = SDA;
const int PIN_SCL = SCL;

const uint8_t ADDR = 0x26;
const uint8_t REG_WEIGHT = 0x10;

const unsigned long INTERVAL = 500;

// ================= KOMUNIKACJA I2C =================

bool readReg(uint8_t reg, uint8_t *buf, uint8_t len) {
    Wire.beginTransmission(ADDR);
    Wire.write(reg);

    if (Wire.endTransmission(false) != 0)
        return false;

    if (Wire.requestFrom(ADDR, len) != len)
        return false;

    for (uint8_t i = 0; i < len; i++) {
        buf[i] = Wire.read();
    }

    return true;
}

bool writeReg(uint8_t reg, const uint8_t *buf, uint8_t len) {
    Wire.beginTransmission(ADDR);
    Wire.write(reg);
    Wire.write(buf, len);

    return Wire.endTransmission() == 0;
}

// ================= OBSLUGA WAGI =================

float getWeight() {
    uint8_t buf[4];
    float weight = NAN;

    if (readReg(REG_WEIGHT, buf, 4)) {
        memcpy(&weight, buf, 4);
    }

    return weight;
}
