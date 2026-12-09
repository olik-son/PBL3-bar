#!/usr/bin/env python3
"""Odbiornik po stronie serwera barowego (PBL3, system IoT baru).

Subskrybuje bar/gateways/+/observations, sprawdza poprawnosc raportow,
pomija duplikaty (QoS 1 moze dostarczyc wiadomosc ponownie) i co 10 s
wypisuje statystyki: raporty/s, sredni rozmiar tresci, opoznienie.

Przyklad:
    python server_rx.py --host localhost --user server
Haslo: zmienna MQTT_PASS albo pytanie przy starcie.
"""
import argparse
import asyncio
import getpass
import json
import os
import time
from collections import OrderedDict

import aiomqtt

TOPIC = "bar/gateways/+/observations"
FIELDS = ["glass_id", "boot_id", "seq", "mass_g", "fill_pct",
          "battery_pct", "flags", "version", "rssi_dbm", "received_at_ms"]
STATS_EVERY_S = 10


def parse_args():
    p = argparse.ArgumentParser(description="Odbiornik raportow bramek")
    p.add_argument("--host", default="localhost", help="adres brokera MQTT")
    p.add_argument("--port", type=int, default=1883)
    p.add_argument("--user", default="server", help='uzytkownik MQTT ("" = bez logowania)')
    p.add_argument("--quiet", action="store_true", help="tylko statystyki, bez kazdego raportu")
    return p.parse_args()


def validate(obs) -> str | None:
    """Zwraca opis bledu albo None, gdy raport jest poprawny."""
    if not isinstance(obs, dict):
        return "tresc nie jest obiektem JSON"
    for f in FIELDS:
        if f not in obs:
            return f"brak pola {f}"
        if not isinstance(obs[f], int) or isinstance(obs[f], bool):
            return f"pole {f} nie jest liczba calkowita"
    if not 0 <= obs["fill_pct"] <= 100:
        return "fill_pct poza zakresem 0-100"
    return None


class Dedup:
    """Pamieta ostatnie klucze (bramka, szklanka, sesja, seq) i rozpoznaje powtorzenia."""

    def __init__(self, size: int = 10_000):
        self.seen: OrderedDict = OrderedDict()
        self.size = size

    def is_dup(self, key) -> bool:
        if key in self.seen:
            return True
        self.seen[key] = None
        if len(self.seen) > self.size:
            self.seen.popitem(last=False)
        return False


async def run(a, password):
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

                    total["ok"] += 1
                    latency_ms = int(time.time() * 1000) - obs["received_at_ms"]
                    win_n += 1
                    win_bytes += len(msg.payload)
                    win_lat += latency_ms
                    if not a.quiet:
                        print(f"bramka {gateway} | szklanka {obs['glass_id']:>3} | "
                              f"{obs['fill_pct']:>3}% ({obs['mass_g']} g) | "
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
            print(f"Brak polaczenia z brokerem ({e}), ponowna proba za 3 s...")
            await asyncio.sleep(3)


def main():
    a = parse_args()
    password = None
    if a.user:
        password = os.environ.get("MQTT_PASS") or getpass.getpass(f"Haslo MQTT dla {a.user}: ")
    try:
        asyncio.run(run(a, password))
    except KeyboardInterrupt:
        print("\nZatrzymano.")


if __name__ == "__main__":
    main()
