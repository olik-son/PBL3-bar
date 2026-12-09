
#include <Wire.h>
#include <Preferences.h>

const uint8_t ADDR = 0x26;      // adres I2C wagi
const int PIN_SDA = 21;
const int PIN_SCL = 22;

// Rejestry z dokumentacji
const uint8_t REG_RAW    = 0x00;  // surowy odczyt HX711 (int32)
const uint8_t REG_WEIGHT = 0x10;  // masa w gramach (float)
const uint8_t REG_BTN    = 0x20;  // przycisk: 0 = wcisniety, 1 = nie
const uint8_t REG_LED    = 0x30;  // dioda RGB: R, G, B
const uint8_t REG_GAP    = 0x40;  // wspolczynnik kalibracji (float)
const uint8_t REG_OFFSET = 0x50;  // zapis 1 = tarowanie
const uint8_t REG_FW     = 0xFE;  // wersja firmware

Preferences prefs;
float mRef = 185.0;        // masa pelnego napoju [g], pkt 5.2 raportu
bool logDrift = false;     // tryb zapisu dryftu
unsigned long tStartDrift = 0;
unsigned long tLast = 0;
bool lastBtn = false;

// Kalibracja: 0 = nic, 1 = czekamy na wpisanie masy wzorca
int calStep = 0;
float raw0 = 0;

// ---------- niskopoziomowa komunikacja I2C ----------

bool readReg(uint8_t reg, uint8_t *buf, uint8_t len) {
  Wire.beginTransmission(ADDR);
  Wire.write(reg);
  Wire.endTransmission(false);
  if (Wire.requestFrom(ADDR, len) != len) return false;
  for (uint8_t i = 0; i < len; i++) buf[i] = Wire.read();
  return true;
}

bool writeReg(uint8_t reg, const uint8_t *buf, uint8_t len) {
  Wire.beginTransmission(ADDR);
  Wire.write(reg);
  Wire.write(buf, len);
  return Wire.endTransmission() == 0;
}

// ---------- funkcje wagi ----------

float getWeight() {                 // masa [g]
  uint8_t b[4];
  float w = NAN;
  if (readReg(REG_WEIGHT, b, 4)) memcpy(&w, b, 4);
  return w;
}

int32_t getRaw() {                  // surowa wartosc z przetwornika
  uint8_t b[4];
  if (!readReg(REG_RAW, b, 4)) return 0;
  return (int32_t)((uint32_t)b[0] | ((uint32_t)b[1] << 8) |
                   ((uint32_t)b[2] << 16) | ((uint32_t)b[3] << 24));
}

float getGap() {
  uint8_t b[4];
  float g = NAN;
  if (readReg(REG_GAP, b, 4)) memcpy(&g, b, 4);
  return g;
}

void setGap(float g) {
  uint8_t b[4];
  memcpy(b, &g, 4);
  writeReg(REG_GAP, b, 4);
  delay(100);
}

void tare() {
  uint8_t one = 1;
  writeReg(REG_OFFSET, &one, 1);
  delay(500);                       // filtr w wadze potrzebuje chwili na ustalenie
}

void setLED(uint8_t r, uint8_t g, uint8_t b) {
  uint8_t c[3] = {r, g, b};
  writeReg(REG_LED, c, 3);
}

bool buttonPressed() {
  uint8_t v = 1;
  readReg(REG_BTN, &v, 1);
  return v == 0;
}

// Procent napelnienia wedlug pkt 5.2: masa napoju / masa pelnego napoju
int fillPct(float mass) {
  int f = (int)lroundf(100.0f * mass / mRef);
  if (f < 0) f = 0;
  if (f > 100) f = 100;
  return f;
}

// Kolor diody zalezny od napelnienia (jak "lampka" dla barmana)
void ledForFill(int f) {
  if (f > 50)      setLED(0, 20, 0);   // zielony
  else if (f > 20) setLED(20, 12, 0);  // zolty
  else             setLED(20, 0, 0);   // czerwony
}

// Srednia z n odczytow surowych (do kalibracji)
float avgRaw(int n) {
  double s = 0;
  for (int i = 0; i < n; i++) { s += getRaw(); delay(100); }
  return (float)(s / n);
}

// Pomiar do tabel: 20 odczytow masy -> srednia, odchylenie, min, max
void measure(const String &label) {
  const int N = 20;
  float v[N];
  double s = 0;
  float mn = 1e9, mx = -1e9;
  Serial.println("Mierze (ok. 2 s), nie dotykaj wagi...");
  for (int i = 0; i < N; i++) {
    v[i] = getWeight();
    s += v[i];
    if (v[i] < mn) mn = v[i];
    if (v[i] > mx) mx = v[i];
    delay(100);
  }
  float mean = s / N;
  double q = 0;
  for (int i = 0; i < N; i++) q += (v[i] - mean) * (v[i] - mean);
  float sd = sqrt(q / (N - 1));
  Serial.println("POMIAR;opis;srednia_g;odch_std_g;min_g;max_g;napelnienie_%");
  Serial.printf("POMIAR;%s;%.2f;%.2f;%.2f;%.2f;%d\n",
                label.c_str(), mean, sd, mn, mx, fillPct(mean));
}

void help() {
  Serial.println();
  Serial.println("Polecenia:");
  Serial.println("  t        tarowanie (zero)");
  Serial.println("  k        kalibracja wzorcem");
  Serial.println("  p 185    masa pelnego napoju [g] do % napelnienia");
  Serial.println("  r opis   pomiar 20 odczytow, np.: r 100g_srodek");
  Serial.println("  d        start/stop zapisu dryftu (linia co 1 s)");
  Serial.println("  ?        ta pomoc");
  Serial.println();
}

// ---------- obsluga polecen ----------

void handleCommand(String cmd) {
  cmd.trim();
  if (cmd.length() == 0) return;

  // Drugi krok kalibracji: uzytkownik wpisuje mase wzorca
  if (calStep == 1) {
    float m = cmd.toFloat();
    if (m <= 0) {
      Serial.println("To nie jest liczba > 0. Wpisz mase wzorca w gramach, np. 100");
      return;
    }
    Serial.println("Licze...");
    float rawM = avgRaw(20);
    float gap = (rawM - raw0) / m;   // wzor z dokumentacji M5Stack
    setGap(gap);
    prefs.putFloat("gap", gap);
    calStep = 0;
    Serial.printf("Nowy wspolczynnik GAP = %.4f (zapisany w ESP)\n", gap);
    Serial.printf("Kontrola: waga pokazuje teraz %.2f g (powinno byc ok. %.1f g)\n",
                  getWeight(), m);
    return;
  }

  char c = cmd.charAt(0);
  String arg = cmd.substring(1);
  arg.trim();

  if (c == 't') {
    tare();
    Serial.println("Wytarowano (zero).");
  } else if (c == 'k') {
    Serial.println("KALIBRACJA krok 1: zdejmij wszystko z wagi. Za 3 s ustawie zero...");
    delay(3000);
    tare();
    raw0 = avgRaw(20);
    Serial.printf("Zero zapisane (raw0 = %.0f).\n", raw0);
    Serial.println("KALIBRACJA krok 2: poloz wzorzec na srodku, odczekaj 2 s");
    Serial.println("i wpisz jego mase w gramach (np. 100), potem Enter.");
    calStep = 1;
  } else if (c == 'p') {
    float m = arg.toFloat();
    if (m > 0) {
      mRef = m;
      prefs.putFloat("mref", mRef);
      Serial.printf("Masa pelnego napoju = %.1f g\n", mRef);
    } else {
      Serial.println("Podaj mase, np.: p 185");
    }
  } else if (c == 'r') {
    measure(arg.length() ? arg : String("bez_opisu"));
  } else if (c == 'd') {
    logDrift = !logDrift;
    if (logDrift) {
      tStartDrift = millis();
      Serial.println("Zapis dryftu START. Nie dotykaj wagi. Ponownie 'd' = stop.");
      Serial.println("DRYFT;czas_s;masa_g;raw");
    } else {
      Serial.println("Zapis dryftu STOP.");
    }
  } else if (c == '?') {
    help();
  } else {
    Serial.println("Nieznane polecenie. Wpisz ? po pomoc.");
  }
}

// ---------- start ----------

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("\n=== Test wagi M5Stack Unit Mini Scales ===");

  Wire.begin(PIN_SDA, PIN_SCL, 100000);   // 100 kHz - bezpiecznie przy dluzszym kablu

  // Czekamy, az waga odpowie pod adresem 0x26
  while (true) {
    Wire.beginTransmission(ADDR);
    if (Wire.endTransmission() == 0) break;
    Serial.println("Brak wagi pod adresem 0x26. Sprawdz kabel (SDA=21, SCL=22, 5V, GND)...");
    delay(1000);
  }

  uint8_t fw = 0;
  readReg(REG_FW, &fw, 1);
  Serial.printf("Waga znaleziona. Wersja firmware: %u\n", fw);

  prefs.begin("waga", false);
  mRef = prefs.getFloat("mref", 185.0);
  if (prefs.isKey("gap")) {
    float g = prefs.getFloat("gap", 0);
    setGap(g);
    Serial.printf("Wczytano zapisana kalibracje GAP = %.4f\n", g);
  } else {
    Serial.printf("Kalibracja fabryczna, GAP = %.4f\n", getGap());
  }
  Serial.printf("Masa pelnego napoju = %.1f g\n", mRef);

  setLED(0, 0, 20);   // niebieski = start
  help();
}

// ---------- petla ----------

void loop() {
  // Polecenia z Serial Monitora
  if (Serial.available()) {
    handleCommand(Serial.readStringUntil('\n'));
  }

  // Przycisk na wadze = tarowanie
  bool btn = buttonPressed();
  if (btn && !lastBtn) {
    tare();
    Serial.println("Przycisk na wadze: wytarowano.");
  }
  lastBtn = btn;

  if (calStep != 0) return;   // w trakcie kalibracji nic nie wypisujemy

  unsigned long now = millis();
  if (logDrift) {
    if (now - tLast >= 1000) {
      tLast = now;
      Serial.printf("DRYFT;%lu;%.2f;%ld\n", (now - tStartDrift) / 1000,
                    getWeight(), (long)getRaw());
    }
  } else if (now - tLast >= 500) {
    tLast = now;
    float m = getWeight();
    int f = fillPct(m);
    ledForFill(f);
    Serial.printf("Masa: %8.2f g | napelnienie: %3d%% | raw: %ld\n", m, f, (long)getRaw());
  }
}
