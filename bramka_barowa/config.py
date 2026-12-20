import argparse
import os
from pathlib import Path

from dotenv import load_dotenv

# ================= WCZYTYWANIE HASEL =================

load_dotenv(Path(__file__).with_name(".env"))

# ================= KONFIGURACJA MQTT =================

MQTT_HOST = os.environ.get("MQTT_HOST", "localhost")  # adres brokera MQTT
MQTT_PORT = 8883  # MQTT przez TLS
MQTT_CA = Path(__file__).with_name("certyfikaty") / "ca.crt"
MQTT_USER = "server"  # uzytkownik serwera w brokerze MQTT
TOPIC = "bar/gateways/+/observations"  # temat raportow; + oznacza dowolna bramke
VERSION = 2  # obslugiwana wersja formatu raportu

# ================= KONFIGURACJA PROGRAMU =================

STATS_EVERY_S = 10  # minimalny odstep miedzy statystykami [s]
RECONNECT_DELAY = 3  # przerwa przed ponownym laczeniem z brokerem [s]
DEDUP_MAX = 10_000  # liczba zapamietanych kluczy do wykrywania duplikatow

# ================= KONFIGURACJA SZKLANEK =================

FULL_DRINK_MASS_G = 100  # masa samego napoju przy 100% napelnienia [g]
GLASS_REMOVAL_THRESHOLD_G = 200  # spadek masy wzgledem tary oznaczajacy zdjecie szklanki [g]
STALE_AFTER_S = 15  # czas bez obserwacji, po ktorym pomiar jest nieaktualny [s]

# ================= KONFIGURACJA LOKALIZACJI =================

RSSI_SAMPLES = 5  # liczba probek do mediany i minimum z kazdej bramki przy zmianie stolika
RSSI_ALPHA = 0.4  # udzial nowej mediany w filtrze EMA; wiekszy oznacza szybsza reakcje
RSSI_MARGIN_DB = 5  # wymagana przewaga sygnalu nowej bramki nad obecna [dB]
RSSI_HOLD_S = 8  # czas utrzymywania przewagi przed zmiana stolika [s]
RSSI_WINDOW_S = 10  # okres, z ktorego uwzgledniamy probki RSSI [s]

# ================= KONFIGURACJA BAZY DANYCH =================

DATABASE_URL = "postgresql+asyncpg://pbl3@localhost/bar_server"  # lokalna baza bar_server, uzytkownik pbl3
DATABASE_PASSWORD = os.environ.get("DATABASE_PASSWORD")  # haslo uzytkownika bazy z pliku .env

# ================= KONFIGURACJA API =================

API_HOST = "localhost"  # lokalny adres API; udostepnienie webowki przez HTTPS bedzie osobno
API_PORT = 8000  # port API
STAFF_USER = os.environ.get("STAFF_USER", "")  # wspolny login obslugi z pliku .env
STAFF_PASSWORD = os.environ.get("STAFF_PASSWORD", "")  # wspolne haslo obslugi z pliku .env


def parse_args():
    p = argparse.ArgumentParser(description="Odbiornik raportow bramek")
    p.add_argument("--host", default=MQTT_HOST, help="adres brokera MQTT")
    p.add_argument("--port", type=int, default=MQTT_PORT)
    p.add_argument("--user", default=MQTT_USER, help='uzytkownik MQTT ("" = bez logowania)')
    p.add_argument("--quiet", action="store_true", help="tylko statystyki, bez kazdego raportu")
    return p.parse_args()
