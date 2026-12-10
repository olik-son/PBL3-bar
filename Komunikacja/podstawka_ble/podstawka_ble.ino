/*
  podstawka_ble.ino - nadajnik BLE na ESP32-S3 mini (podstawka pod szklanke, wersja testowa)
  WERSJA DLA PAKIETU "esp32 by Espressif" 4.x (nowa biblioteka BLE: #include <BLE.h>)

  Nadaje Legacy Advertising: Flags + Manufacturer Specific Data
  company ID 0xFFFF (testowy) + 16 B danych:
    glass_id u16 | boot_id u16 | seq u16 | mass_g u16 |
    fill_pct u8  | battery u8  | flags u8 | version u8 | rezerwa 4 B
  Wszystkie liczby little-endian. Masa jest na razie sztuczna.

  Arduino IDE: plytka "ESP32S3 Dev Module", Tools -> USB CDC On Boot: "Enabled".
*/
#include <BLE.h>

// ---- ustawienia ----
const uint16_t GLASS_ID    = 1;     // numer szklanki
const uint16_t INTERVAL_MS = 100;   // 100 ms do pomiarow (docelowo 1000 ms)
const uint16_t COMPANY_ID  = 0xFFFF;
const uint8_t  VERSION     = 1;
const float    M_REF       = 185.0; // masa pelnego napoju [g] (pkt 5.2)

BLEAdvertising adv;
uint16_t bootId;
uint16_t seq = 0;
float massG = M_REF;
uint32_t lastSend = 0;

static void put16(uint8_t *p, uint16_t v) { p[0] = v & 0xFF; p[1] = v >> 8; }

void sendFrame() {
  seq++;                                   // po 65535 sam wraca do 0
  massG -= 0.05;                           // udajemy picie
  if (massG < 0) massG = M_REF;
  uint8_t fill = (uint8_t)constrain((int)(100.0 * massG / M_REF + 0.5), 0, 100);

  uint8_t d[16] = {0};
  put16(&d[0], GLASS_ID);
  put16(&d[2], bootId);
  put16(&d[4], seq);
  put16(&d[6], (uint16_t)(massG + 0.5));
  d[8]  = fill;
  d[9]  = 100;                             // bateria % (na razie stala)
  d[10] = 0;                               // flags
  d[11] = VERSION;
  // d[12..15] = rezerwa (zera)

  // Flags: dlugosc 2, typ 0x01, wartosc 0x06 (LE General Discoverable, bez BR/EDR)
  const uint8_t flagsAd[3] = {0x02, 0x01, 0x06};

  BLEAdvertisementData data;
  data.addRaw(flagsAd, sizeof(flagsAd));
  data.setManufacturerData(COMPANY_ID, d, sizeof(d));

  adv.stop();
  adv.setAdvertisementData(data);
  adv.start();

  if (seq % 50 == 0) {                     // co 5 s krotki raport na Serial
    Serial.printf("glass %u boot %u seq %u masa %u g (%u%%)\n",
                  GLASS_ID, bootId, seq, (uint16_t)(massG + 0.5), fill);
  }
}

void setup() {
  Serial.begin(115200);
  delay(1500);
  bootId = (uint16_t)(esp_random() & 0xFFFF);

  BLE.begin();                             // bez nazwy - ramka tylko z danymi z raportu
  BLE.setPower(0);                         // 0 dBm, jak w bilansie lacza

  adv = BLE.getAdvertising();
  adv.setType(BLEAdvType::NonConnectable); // tylko nadawanie, bez polaczen
  adv.setScanResponse(false);
  adv.setInterval(INTERVAL_MS, INTERVAL_MS);

  Serial.printf("Start: glass_id=%u boot_id=%u, interwal %u ms, moc 0 dBm\n",
                GLASS_ID, bootId, INTERVAL_MS);
  sendFrame();
  lastSend = millis();
}

void loop() {
  if (millis() - lastSend >= INTERVAL_MS) {
    lastSend += INTERVAL_MS;
    sendFrame();
  }
  delay(1);
}
