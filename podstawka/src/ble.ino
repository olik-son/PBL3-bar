#include <BLE.h>

// ---- ustawienia ----
const uint32_t GLASS_ID = 1;
const uint16_t INTERVAL_MS = 1000;
const uint16_t COMPANY_ID = 0xFFFF;
const uint8_t VERSION = 1;

BLEAdvertising adv;
uint16_t bootId;
uint16_t seq = 0;
uint32_t lastSend = 0;
bool firstFrame = true;

// Zapis 16 bitow (little-endian)
static void put16(uint8_t *p, uint16_t v) {
    p[0] = v & 0xFF;
    p[1] = v >> 8;
}

// Zapis 32 bitow (little-endian)
static void put32(uint8_t *p, uint32_t v) {
    p[0] = v & 0xFF;
    p[1] = (v >> 8) & 0xFF;
    p[2] = (v >> 16) & 0xFF;
    p[3] = (v >> 24) & 0xFF;
}

void sendFrame(float massG, int fill) {

    if (!firstFrame && millis() - lastSend < INTERVAL_MS)
        return;

    firstFrame = false;
    lastSend = millis();

    seq++;

    uint8_t d[16] = {0};

    put32(&d[0], GLASS_ID);
    put16(&d[4], bootId);
    put16(&d[6], seq);
    put16(&d[8], (uint16_t)roundf(constrain(massG, 0.0f, 65535.0f)));

    d[10] = constrain(fill, 0, 100);
    d[11] = 100;      // bateria - tymczasowo
    d[12] = 0;        // flags
    d[13] = VERSION;
    // d[14..15] = rezerwa (zera)

    const uint8_t flagsAd[3] = {0x02, 0x01, 0x06};

    BLEAdvertisementData data;
    data.addRaw(flagsAd, sizeof(flagsAd));
    data.setManufacturerData(COMPANY_ID, d, sizeof(d));

    adv.stop();
    adv.setAdvertisementData(data);
    adv.start();
}

void bleSetup() {
    bootId = (uint16_t)(esp_random() & 0xFFFF);

    BLE.begin();
    BLE.setPower(0);

    adv = BLE.getAdvertising();
    adv.setType(BLEAdvType::NonConnectable);
    adv.setScanResponse(false);
    adv.setInterval(INTERVAL_MS, INTERVAL_MS);

    Serial.println("Uruchomiono BLE");
}
