
# Inteligentna podstawka pod szklankę

## Struktura katalogów

```
podstawka/
├── src/
│   ├── main.ino
│   ├── waga.ino
│   ├── ble.ino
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
- dioda.ino – sterowanie diodą RGB.
- models/ – modele konstrukcji podstawki do druku 3D.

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
- Wersja protokołu: 2

### Zawartość komunikatu

| Pole | Typ | Rozmiar | Opis |
|---|---|---|---|
| glass_id | uint32_t | 4 B | ID szklanki |
| boot_id | uint16_t | 2 B | ID uruchomienia ESP |
| seq | uint16_t | 2 B | Numer komunikatu |
| mass_g | float | 4 B | Zmierzona masa [g] |
| flags | uint8_t | 1 B | Flagi statusu |
| version | uint8_t | 1 B | Wersja protokołu |
| reserved | — | 2 B | Rezerwa |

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
