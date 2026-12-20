import asyncio
import json
import math
import ssl
import time
from collections import OrderedDict

import aiomqtt
import database
import szklanki
import localization

from config import TOPIC, VERSION, STATS_EVERY_S, RECONNECT_DELAY, DEDUP_MAX, MQTT_CA

# ================= WALIDACJA JSON =================

FIELDS = ["glass_id", "boot_id", "seq", "mass_g", "flags",
          "version", "rssi_dbm", "received_at_ms"]


def validate(obs) -> str | None:
    """Zwraca opis bledu albo None, gdy raport jest poprawny."""
    if not isinstance(obs, dict):
        return "tresc nie jest obiektem JSON"
    for f in FIELDS:
        if f not in obs:
            return f"brak pola {f}"
        if f == "mass_g":
            if type(obs[f]) not in (int, float):
                return f"pole {f} nie jest liczba"
            try:
                if not math.isfinite(obs[f]):
                    return f"pole {f} nie jest skonczone"
            except OverflowError:
                return f"pole {f} poza zakresem"
        elif not isinstance(obs[f], int) or isinstance(obs[f], bool):
            return f"pole {f} nie jest liczba calkowita"
    if obs["version"] != VERSION:
        return "nieobslugiwana wersja protokolu"
    for f, maximum in (("glass_id", 0xFFFFFFFF), ("boot_id", 0xFFFF),
                       ("seq", 0xFFFF), ("flags", 0xFF)):
        if not 0 <= obs[f] <= maximum:
            return f"pole {f} poza zakresem"
    return None


# ================= DEDUPLIKACJA MQTT =================

class Dedup:
    """Pamieta ostatnie klucze (bramka, szklanka, sesja, seq) i rozpoznaje powtorzenia."""

    def __init__(self, size: int = DEDUP_MAX):
        self.seen: OrderedDict = OrderedDict()
        self.size = size

    def is_dup(self, key) -> bool:
        if key in self.seen:
            return True
        self.seen[key] = None
        if len(self.seen) > self.size:
            self.seen.popitem(last=False)
        return False


# ================= KOMUNIKACJA MQTT =================

async def run(a, password):
    # Sprawdzamy certyfikat i adres brokera; TLS jest obowiazkowy.
    tls = ssl.create_default_context(cafile=str(MQTT_CA))
    tls.minimum_version = ssl.TLSVersion.TLSv1_2
    dedup = Dedup()
    total = {"ok": 0, "dup": 0, "bad": 0}
    win_n = win_bytes = win_lat = 0
    win_start = time.monotonic()
    while True:
        try:
            async with aiomqtt.Client(
                a.host, a.port,
                username=a.user or None,
                password=password if a.user else None,
                identifier="bar-server",
                protocol=aiomqtt.ProtocolVersion.V5,
                tls_context=tls,
            ) as client:
                await client.subscribe(TOPIC, qos=1)
                print(f"Polaczono z {a.host}:{a.port}, nasluchuje {TOPIC}")
                async for msg in client.messages:
                    gateway = str(msg.topic).split("/")[2]
                    try:
                        obs = json.loads(msg.payload)
                    except (ValueError, UnicodeDecodeError):
                        obs = None
                    err = validate(obs) if obs is not None else "niepoprawny JSON"
                    if err:
                        total["bad"] += 1
                        print(f"ODRZUCONO z bramki {gateway}: {err}")
                        continue

                    key = (gateway, obs["glass_id"], obs["boot_id"], obs["seq"])
                    if dedup.is_dup(key):
                        total["dup"] += 1
                        print(f"DUPLIKAT pominiety: bramka {gateway}, szklanka {obs['glass_id']}, seq {obs['seq']}")
                        continue

                    async with szklanki.state_lock:
                        szklanki.update(obs["glass_id"], obs["mass_g"], obs["received_at_ms"])
                        localization.update(obs["glass_id"], gateway, obs["rssi_dbm"], obs["received_at_ms"])
                        glass = szklanki.glasses[obs["glass_id"]]
                        location = localization.locations.get(obs["glass_id"], {})
                        await database.save_glass(
                            obs["glass_id"], glass["mass_g"], glass["tare_g"], glass["received_at_ms"],
                            location.get("table_id"), location.get("manual_table_id"))
                    total["ok"] += 1
                    latency_ms = int(time.time() * 1000) - obs["received_at_ms"]
                    win_n += 1
                    win_bytes += len(msg.payload)
                    win_lat += latency_ms
                    if not a.quiet:
                        print(f"bramka {gateway} | szklanka {obs['glass_id']:>3} | "
                              f"Masa: {obs['mass_g']:.2f} g | "
                              f"RSSI {obs['rssi_dbm']} dBm | seq {obs['seq']} | "
                              f"opoznienie {latency_ms} ms")

                    elapsed = time.monotonic() - win_start
                    if elapsed >= STATS_EVERY_S:
                        print(f"--- {win_n / elapsed:.1f} raportow/s | sredni rozmiar tresci "
                              f"{win_bytes / win_n:.0f} B | srednie opoznienie {win_lat / win_n:.0f} ms | "
                              f"lacznie: ok {total['ok']}, duplikaty {total['dup']}, odrzucone {total['bad']} ---")
                        win_n = win_bytes = win_lat = 0
                        win_start = time.monotonic()
        except aiomqtt.MqttError as e:
            print(f"Brak polaczenia z brokerem ({e}), ponowna proba za {RECONNECT_DELAY} s...")
            await asyncio.sleep(RECONNECT_DELAY)
