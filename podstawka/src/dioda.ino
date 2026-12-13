const uint8_t REG_LED = 0x30;

// ================= DIODA RGB =================

void setLED(uint8_t r, uint8_t g, uint8_t b) {
    uint8_t color[3] = {r, g, b};
    writeReg(REG_LED, color, 3);
}

void updateLED() {
    setLED(20, 3, 12);
}
