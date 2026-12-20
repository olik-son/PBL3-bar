import asyncio
import getpass
import os

import uvicorn
from asgiref.wsgi import WsgiToAsgi

import database
import localization
import szklanki

from api import app
from config import API_HOST, API_PORT, parse_args
from mqtt import run


# ================= ODCZYT DANYCH PRZY STARCIE =================

async def start(a, password):
    try:
        await database.init_database()
        for glass in await database.load_glasses():
            szklanki.glasses[glass.glass_id] = {
                "mass_g": glass.mass_g, "tare_g": glass.tare_g,
                "received_at_ms": glass.received_at_ms}
            if glass.table_id is not None:
                # Odtwarzamy stolik, ale probki RSSI zbieramy od nowa.
                localization.locations[glass.glass_id] = {
                    "table_id": glass.table_id, "manual_table_id": glass.manual_table_id,
                    "gateways": {}, "candidate": None, "since": 0}
        # API i odbior MQTT dzialaja razem w jednym procesie.
        # Adapter pozwala Flaskowi korzystac z tej samej petli co baza i MQTT.
        server = uvicorn.Server(uvicorn.Config(
            WsgiToAsgi(app), host=API_HOST, port=API_PORT, lifespan="off",
            # Naglowkom HTTPS ufamy tylko od lokalnego proxy Caddy.
            proxy_headers=True, forwarded_allow_ips="127.0.0.1"))
        tasks = [asyncio.create_task(run(a, password)), asyncio.create_task(server.serve())]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
    finally:
        await database.close_database()


# ================= URUCHOMIENIE =================

def main():
    a = parse_args()
    password = None
    if a.user:
        password = os.environ.get("MQTT_PASS") or getpass.getpass(f"Haslo MQTT dla {a.user}: ")
    try:
        asyncio.run(start(a, password))
    except KeyboardInterrupt:
        print("\nZatrzymano.")


if __name__ == "__main__":
    main()
