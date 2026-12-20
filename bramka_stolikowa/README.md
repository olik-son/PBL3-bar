
# Bramka stolikowa

Bramka stolikowa odbiera komunikaty BLE z inteligentnych
podstawek i przekazuje dane do serwera centralnego przez MQTT.

## Struktura katalogów

    bramka_stolikowa/
    ├── main.py
    ├── ble.py
    ├── odszyfrowywanie.py
    ├── mqtt.py
    ├── config.py
    ├── .env
    ├── requirements.txt
    └── README.md

- main.py – główny program i statystyki.
- ble.py – odbieranie i dekodowanie komunikatów BLE.
- odszyfrowywanie.py – odszyfrowanie i sprawdzenie autentyczności AES-CCM.
- mqtt.py – komunikacja z brokerem MQTT.
- config.py – parametry konfiguracyjne.
- .env – klucz BLE i hasło MQTT.
- requirements.txt – wymagane biblioteki.

### .env

```dotenv
# 32 znaki hex (16 bajtów, AES-128-CCM), identyczne jak BLE_KEY_HEX w podstawce.
BLE_KEY=TWOJ_KLUCZ_32_ZNAKI_HEX
MQTT_PASS=HASLO_KONTA_GATEWAY01
MQTT_HOST=IP_RASPBERRY_PI
```

## Odbieranie BLE

- Company ID: 0xFFFF (testowy).
- Wersja BLE: 3; wersja raportu MQTT pozostaje 2.
- Rozmiar danych: 16 B.
- Kolejność bajtów: little-endian.
- Nagłówek: `<IHH`, następnie zaszyfrowany float i tag AES-CCM.

| Pole | Rozmiar | Opis |
|---|---|---|
| glass_id | 4 B | ID szklanki |
| boot_id | 2 B | Trwały licznik sesji BLE |
| seq | 2 B | Numer komunikatu |
| mass_g | 4 B | Zaszyfrowana masa [g] |
| tag | 4 B | Znacznik autentyczności AES-CCM |

Bramka dodatkowo rejestruje RSSI oraz czas odbioru.

## Komunikacja MQTT

- Protokół: MQTT 5.
- QoS: 1.
- Format danych: JSON.
- Port: 8883, wymagany TLS i weryfikacja certyfikatu brokera.
- Ponowne łączenie: co 3 s.
- Maksymalna kolejka: 200 raportów.
- Temat: bar/gateways/{gateway_id}/observations

## Instalacja

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt

## Uruchomienie

Najpierw skonfiguruj broker i skopiuj `certyfikaty/ca.crt` zgodnie
z [instrukcją MQTT](../mqtt/README.md).

    python main.py

Uruchomienie z adresem brokera:

    python main.py --host 192.168.1.50 --gateway 01

## Obsługa błędów

- Usuwanie duplikatów komunikatów BLE.
- Wykrywanie restartów ESP32.
- Odrzucanie niepoprawnych ramek.
- Automatyczne ponowne łączenie MQTT.
- Odrzucanie nieaktualnych raportów.
- Wyświetlanie statystyk co 10 sekund.

## Obsługa błędów

Aby kod zadziałał na urządzeniu należy ustawić hasło do MQTT oraz ustawić automatyczne uruchamianie programu main
