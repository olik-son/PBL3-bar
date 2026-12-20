
import argparse
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"))

# ================= KONFIGURACJA BLE =================

COMPANY_ID = 0xFFFF
VERSION = 2

# ================= KONFIGURACJA MQTT =================

MQTT_HOST = os.environ.get("MQTT_HOST", "localhost")
MQTT_PORT = 8883
MQTT_USER = "gateway01"
MQTT_CA = Path(__file__).with_name("certyfikaty") / "ca.crt"

GATEWAY_ID = "01"

# ================= KONFIGURACJA PROGRAMU =================

STATS_EVERY_S = 10
QUEUE_MAX = 200
RECONNECT_DELAY = 3
REPORT_INTERVAL = 1.0


def parse_args():
    p = argparse.ArgumentParser(
        description="Bramka stolikowa: BLE -> MQTT"
    )

    p.add_argument("--host", default=MQTT_HOST)
    p.add_argument("--port", type=int, default=MQTT_PORT)
    p.add_argument("--user", default=MQTT_USER)
    p.add_argument("--gateway", default=GATEWAY_ID)

    p.add_argument("--okres", type=float, default=REPORT_INTERVAL)
    p.add_argument("--szklanka", type=int, default=None)
    p.add_argument("--quiet", action="store_true")

    return p.parse_args()
