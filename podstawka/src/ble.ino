
#include <BLE.h>

// ================= KONFIGURACJA =================

const uint32_t GLASS_ID = 1;
const uint16_t INTERVAL_MS = 1000;
const uint16_t COMPANY_ID = 0xFFFF;

BLEAdvertising adv;

uint16_t bootId;
uint16_t seq = 0;
uint32_t lastSend = 0;
bool firstFrame = true;
bool bleReady = false;

// ================= KODOWANIE DANYCH =================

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

// ================= NADAWANIE BLE =================

void sendFrame(float massG) {

    if (!bleReady)
        return;

    if (!firstFrame && millis() - lastSend < INTERVAL_MS)
        return;

    firstFrame = false;
    lastSend = millis();

    // Po wyczerpaniu numerow ramek rezerwujemy nowa sesje.
    if (seq == UINT16_MAX) {
        if (!nextBleSession(bootId)) {
            bleReady = false;
            adv.stop();
            Serial.println("Blad licznika BLE: nadawanie zatrzymane");
            return;
        }
        seq = 0;
    }

    seq++;

    uint8_t d[16] = {0};

    put32(&d[0], GLASS_ID);
    put16(&d[4], bootId);
    put16(&d[6], seq);

    if (!szyfruj(massG, d)) {
        adv.stop();
        Serial.println("Blad szyfrowania BLE");
        return;
    }

    const uint8_t flagsAd[3] = {0x02, 0x01, 0x06};

    BLEAdvertisementData data;

    data.addRaw(flagsAd, sizeof(flagsAd));
    data.setManufacturerData(COMPANY_ID, d, sizeof(d));

    adv.stop();
    adv.setAdvertisementData(data);
    adv.start();
}

// ================= INICJALIZACJA BLE =================

void bleSetup() {
    if (!szyfrowanieSetup() || !nextBleSession(bootId)) {
        Serial.println("Blad inicjalizacji szyfrowania BLE: sprawdz klucz i pamiec sesji");
        return;
    }

    BLE.begin();
    BLE.setPower(0);

    adv = BLE.getAdvertising();

    adv.setType(BLEAdvType::NonConnectable);
    adv.setScanResponse(false);
    adv.setInterval(INTERVAL_MS, INTERVAL_MS);

    bleReady = true;
    Serial.println("Uruchomiono BLE");
}
