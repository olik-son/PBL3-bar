
# Inteligentna podstawka pod szklankę

## Struktura katalogów

```
podstawka/
├── src/
│   ├── main.ino
│   ├── waga.ino
│   ├── ble.ino
│   ├── szyfrowanie.ino
│   ├── klucze.h
│   └── dioda.ino
├── models/
│   ├── body.stl
│   ├── plate.stl
│   ├── ring.stl
│   └── sleeve.stl
└── README.md
```

### Pliki źródłowe

- main.ino – inicjalizacja i główna pętla programu.
- waga.ino – komunikacja I²C i odczyt masy.
- ble.ino – budowanie i rozgłaszanie komunikatów BLE.
- szyfrowanie.ino – AES-CCM i zapis licznika sesji w pamięci ESP.
- klucze.h – klucz BLE.
- dioda.ino – sterowanie diodą RGB.
- models/ – modele konstrukcji podstawki do druku 3D.

### src/klucze.h

```cpp
#pragma once

// 32 znaki hex (16 bajtów, AES-128-CCM), identyczne jak BLE_KEY w bramce.
const char BLE_KEY_HEX[] = "TWOJ_KLUCZ_32_ZNAKI_HEX";
```

## Sygnalizacja LED

Dioda RGB świeci na różowo przez cały czas pracy urządzenia.

Wartości RGB: R = 20, G = 3, B = 12.

## Pomiar masy

- Czujnik: M5Stack Unit Mini Scales U177.
- Interfejs: I²C.
- Adres: 0x26.
- Częstotliwość magistrali: 100 kHz.
- Interwał pomiarowy: 500 ms.
- Jednostka: gram [g].

Podstawka przesyła bezpośrednio zmierzoną masę.
Nie wykonuje tarowania ani obliczania procentowego
napełnienia szklanki.

## Komunikacja BLE

Podstawka rozgłasza dane przez Bluetooth Low Energy
bez nawiązywania połączenia z odbiornikiem.

### Parametry transmisji

- Mikrokontroler: XIAO ESP32-S3
- Tryb: Legacy Advertising
- Częstotliwość: 2,4 GHz
- Moc nadawania: 0 dBm (1 mW)
- Interwał: 1000 ms
- Company ID: 0xFFFF (testowy)
- Kolejność bajtów: little-endian
- Wersja BLE: 3 (oznaczenie `BLE3` w nonce, bez osobnego pola w ramce)

### Zawartość komunikatu

| Pole | Typ | Rozmiar | Opis |
|---|---|---|---|
| glass_id | uint32_t | 4 B | ID szklanki |
| boot_id | uint16_t | 2 B | Trwały licznik sesji BLE |
| seq | uint16_t | 2 B | Numer komunikatu |
| mass_g | float | 4 B | Zaszyfrowana masa [g] |
| tag | — | 4 B | Znacznik autentyczności AES-CCM |

Rozmiar danych: 16 B.
Rozmiar AD payload z nagłówkami: 23 B.

Masa przesyłana jest jako 32-bitowa liczba
zmiennoprzecinkowa (IEEE 754), co pozwala zachować
wartości ułamkowe i ujemne.

Poziom baterii i procent napełnienia nie są przesyłane.

## Wgrywanie programu

Kompilacja:
```
pio run
```

Wgrywanie:
```
pio run -t upload --upload-port /dev/ttyACM0
```

Monitor szeregowy:
```
pio device monitor --port /dev/ttyACM0 --baud 115200
```
