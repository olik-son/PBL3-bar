# Bramka barowa

Centralny serwer systemu PBL3 odbiera obserwacje z bramek stolikowych przez MQTT.

## Struktura katalogu

- main.py – uruchamianie MQTT i API oraz odtwarzanie stanu z bazy.
- config.py – parametry MQTT i konfiguracja programu.
- mqtt.py – odbiór JSON, walidacja v2, deduplikacja QoS 1, statystyki i ponowne łączenie.
- localization.py – lokalizacja RSSI i ręczna korekta stolika.
- szklanki.py – tara, napełnienie i aktualność pomiaru.
- database.py – PostgreSQL: ostatni stan szklanek, menu i zamówienia.
- api.py – API REST we Flasku dla webówek klienta i obsługi.
- requirements.txt – zależności działającego odbiornika.
- README.md – dokumentacja.

## Komunikacja MQTT

- MQTT 5, QoS 1, port 8883, wymagany TLS i weryfikacja certyfikatu brokera.
- Temat: bar/gateways/+/observations.
- Domyślny użytkownik: server.
- Hasło: zmienna środowiskowa MQTT_PASS lub pytanie przy uruchomieniu.
- Protokół danych: v2, masa jest liczbą, również ujemną.

Przykładowy raport:

```json
{"glass_id":1,"boot_id":27220,"seq":3761,"mass_g":-144.67,"flags":0,"version":2,"rssi_dbm":-68,"received_at_ms":1797187012789}
```

Deduplikacja MQTT działa w pamięci na kluczu (gateway_id, glass_id, boot_id, seq).
Raporty z różnych bramek nie są łączone, ponieważ ich RSSI jest potrzebne do lokalizacji.
Deduplikacja BLE, dekodowanie ramek i odrzucanie zaległej kolejki pozostają po stronie bramki stolikowej.
Statystyki odbiornika są wypisywane po nadejściu poprawnego raportu, gdy minęło co najmniej 10 s od poprzedniego podsumowania.
Pomiar opóźnienia wymaga zsynchronizowanych zegarów urządzeń.

## Instalacja i uruchomienie

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

Wymagany jest działający broker Mosquitto oraz konto MQTT z uprawnieniami do subskrypcji obserwacji.
Adres brokera można zmienić przez `MQTT_HOST` w `.env` lub `--host`.
Certyfikat CA znajduje się w `certyfikaty/ca.crt`.
Konfiguracja brokera i certyfikatów: [instrukcja MQTT](../mqtt/README.md).
Hasła nie zapisujemy w repozytorium.

## Baza i logowanie

PostgreSQL musi mieć bazę `bar_server` i użytkownika `pbl3` na `localhost`.
Program tworzy brakujące tabele, ale nie zakłada samej bazy ani użytkownika.
W pliku `bramka_barowa/.env` uzupełnij `MQTT_PASS`, `DATABASE_PASSWORD`,
`STAFF_USER` i `STAFF_PASSWORD`. Plik jest wykluczony z Gita.

## API

API działa lokalnie pod `127.0.0.1:8000`. Caddy udostępnia strony i API
przez `https://10.200.77.6`. Endpointy obsługi wymagają wspólnego loginu i hasła przez HTTP Basic.
Wdrożenie HTTPS: [instrukcja Caddy](../https/README.md).
Flask współpracuje z asynchroniczną bazą i MQTT przez adapter `WsgiToAsgi`
([opis w dokumentacji Flask](https://flask.palletsprojects.com/en/stable/deploying/asgi/)).

- `GET /api/menu` – dostępne napoje; ceny są w groszach.
- `POST /api/orders` – zapis danych zamówienia z webówki; nagłówek `Idempotency-Key` zawiera UUID wygenerowany w webówce.
- `GET /api/orders/{order_id}` – odczyt konkretnego zamówienia; jego UUID jest kluczem dostępu klienta.
- `GET /api/bar/orders` – zamówienia dla obsługi.
- `PATCH /api/order-items/{item_id}/status` – zapis statusu wskazanego przez obsługę.
- `GET`, `POST /api/bar/menu` – pełne menu i dodawanie napoju.
- `PUT /api/bar/menu/{drink_id}` – edycja napoju, ceny i dostępności.
- `GET /api/glasses` – stan wszystkich szklanek.
- `GET /api/tables/{table_id}/glasses` – szklanki danego stolika.
- `POST /api/glasses/{glass_id}/tare` – zapis aktualnej masy jako tary.
- `PATCH /api/glasses/{glass_id}/table` – ręczna korekta stolika; `table_id: null` przywraca automat.

Koszyk i kolejność zmian statusów obsługuje webówka. API zapisuje zamówienia i sprawdza
format danych, dostępność napojów oraz ceny z bazy. Ponowienie tego samego żądania z tym samym
kluczem nie tworzy drugiego zamówienia. Lista endpointów jest opisana powyżej.

## Webówki

- `https://10.200.77.6/klient/` – wybór stolika, menu, koszyk i status ostatniego zamówienia.
- `https://10.200.77.6/bar/` – wspólne logowanie obsługi, szklanki, tarowanie, korekta stolika, zamówienia i edycja menu.

Źródła TypeScript są w `odbiorniki/klient` i `odbiorniki/bar`.
Przed uruchomieniem serwera wykonaj `npm install` i `npm run build` w `odbiorniki/`.
Flask udostępnia wynik z `odbiorniki/dist` razem z API.
Webówki wymagają połączenia z serwerem i nie mają trybu offline.
Statusy odświeżają się co 3 sekundy. Obsługa wybiera kolejne etapy i może anulować
pozycję nową, przygotowywaną lub gotową. Zakończone pozycje nie mają przycisków zmiany statusu.

Przy pustym menu program doda trzy przykładowe napoje: sok pomarańczowy za 12 zł,
sok jabłkowy za 12 zł i sok arbuzowy za 15 zł. Nazwy, ceny i dostępność można zmieniać w panelu obsługi.
Opis frontendu jest w `odbiorniki/README.md`.

## Podgląd samej strony bez serwera

W `odbiorniki/` wykonaj `npm install` i `npm run dev`.
Otwórz `http://localhost:8080/klient/?podglad=1` lub `http://localhost:8080/bar/?podglad=1`.
Ten wariant nie potrzebuje PostgreSQL, MQTT ani uruchamiania Pythona.

## Kolejne etapy

Uruchomienie usług na Raspberry Pi, test z bramką stolikową,
autostart i uprawnienia MQTT (ACL).

Płatności nie należą do zakresu funkcjonalności serwera.
