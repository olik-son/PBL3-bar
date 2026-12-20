# MQTT przez TLS

Mosquitto nasłuchuje wyłącznie na 8883, wymaga hasła i certyfikatu serwera.
Bramki sprawdzają certyfikat i adres brokera. Nie mają trybu bez TLS.

Na Raspberry Pi, z głównego katalogu projektu:

```bash
sudo apt install mosquitto mosquitto-clients openssl
hostname -I
python3 mqtt/generuj_certyfikaty.py IP_RASPBERRY_PI
```

Zastąp `IP_RASPBERRY_PI` rzeczywistym adresem. Można podać kilka adresów
lub nazw rozdzielonych spacjami. `localhost`, `127.0.0.1` i `::1` są dodawane
automatycznie. Ustaw stały adres Raspberry Pi w routerze.
Certyfikat brokera jest ważny rok; skrypt nie nadpisuje istniejących certyfikatów.

```bash
sudo install -d -o root -g mosquitto -m 750 /etc/mosquitto/certs
sudo install -o root -g mosquitto -m 644 mqtt/certyfikaty/broker.crt /etc/mosquitto/certs/broker.crt
sudo install -o root -g mosquitto -m 640 mqtt/certyfikaty/broker.key /etc/mosquitto/certs/broker.key
sudo touch /etc/mosquitto/passwd
sudo mosquitto_passwd /etc/mosquitto/passwd gateway01
sudo mosquitto_passwd /etc/mosquitto/passwd server
sudo chown root:mosquitto /etc/mosquitto/passwd
sudo chmod 640 /etc/mosquitto/passwd
sudo cp /etc/mosquitto/mosquitto.conf /etc/mosquitto/mosquitto.conf.bak
sudo install -m 644 mqtt/mosquitto.conf /etc/mosquitto/mosquitto.conf
sudo systemctl restart mosquitto
sudo systemctl --no-pager status mosquitto
sudo ss -ltnp '( sport = :1883 or sport = :8883 )'
```

Hasła wpisane dla `gateway01` i `server` muszą odpowiadać `MQTT_PASS`
w `.env` odpowiednich bramek. Polecenia aktualizują tylko te dwa konta.
Plik `mosquitto.conf` zastępuje całą konfigurację: nie wczytuje poprzednich
plików z `conf.d`, więc nie uruchamia starego listenera 1883.
Sprawdzenie portów powinno pokazać wyłącznie 8883.
Jeśli zapora jest włączona, udostępnij 8883 w sieci lokalnej i usuń regułę dla 1883.

Skrypt kopiuje publiczny `ca.crt` do `certyfikaty/` obu bramek.
Przenieś `bramka_stolikowa/certyfikaty/ca.crt` także na urządzenie bramki stolikowej.
Klucze prywatne pozostają w `mqtt/certyfikaty/` i nie trafiają do bramek.
Katalogi `certyfikaty/` są wykluczone z Gita.

W `bramka_stolikowa/.env` ustaw:

```dotenv
MQTT_HOST=IP_RASPBERRY_PI
```

Bramka barowa działająca na tym samym Raspberry Pi może używać `localhost`.
Jeśli działa osobno, również ustaw jej `MQTT_HOST` i skopiuj jej `certyfikaty/ca.crt`.
Uruchom obie bramki i sprawdź, czy pomiary docierają do bramki barowej.
