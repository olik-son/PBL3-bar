// ================= DIODA RGB =================

void setLED(uint8_t r, uint8_t g, uint8_t b) {
    uint8_t color[3] = {r, g, b};
    writeReg(REG_LED, color, 3);
}

void updateLED(int fill) {
    if (fill > 50)
        setLED(0, 20, 0);
    else if (fill > 20)
        setLED(20, 12, 0);
    else
        setLED(20, 0, 0);
}