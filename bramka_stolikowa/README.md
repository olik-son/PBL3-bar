
# Bramka stolikowa

Bramka stolikowa odbiera komunikaty BLE z inteligentnych
podstawek i przekazuje dane do serwera centralnego przez MQTT.

## Struktura katalogów

    bramka_stolikowa/
    ├── main.py
    ├── ble.py
    ├── mqtt.py
    ├── config.py
    ├── requirements.txt
    └── README.md

- main.py – główny program i statystyki.
- ble.py – odbieranie i dekodowanie komunikatów BLE.
- mqtt.py – komunikacja z brokerem MQTT.
- config.py – parametry konfiguracyjne.
- requirements.txt – wymagane biblioteki.

## Odbieranie BLE

- Company ID: 0xFFFF (testowy).
- Wersja protokołu: 2.
- Rozmiar danych: 16 B.
- Kolejność bajtów: little-endian.
- Format dekodowania: IHHfBB2x.

| Pole | Rozmiar | Opis |
|---|---|---|
| glass_id | 4 B | ID szklanki |
| boot_id | 2 B | ID uruchomienia ESP |
| seq | 2 B | Numer komunikatu |
| mass_g | 4 B | Zmierzona masa [g] |
| flags | 1 B | Flagi statusu |
| version | 1 B | Wersja protokołu |
| reserved | 2 B | Rezerwa |

Bramka dodatkowo rejestruje RSSI oraz czas odbioru.

## Komunikacja MQTT

- Protokół: MQTT 5.
- QoS: 1.
- Format danych: JSON.
- Port: 1883.
- Ponowne łączenie: co 3 s.
- Maksymalna kolejka: 200 raportów.
- Temat: bar/gateways/{gateway_id}/observations

## Instalacja

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt

## Uruchomienie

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