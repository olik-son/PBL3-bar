#!/usr/bin/env python3
"""Symulator bramki stolikowej (PBL3, system IoT baru).

Wysyla raporty w formacie z pkt 4.2 raportu na temat
bar/gateways/{gateway_id}/observations (MQTT 5, QoS 1).
Dane szklanek sa sztuczne - pozniej zastapi je prawdziwy skaner BLE.

Przyklad:
    python fake_gateway.py --host localhost --user gateway01 --gateway 01
    python fake_gateway.py --dup-every 10      # co 10. raport wyslany dwa razy
Haslo: zmienna MQTT_PASS albo pytanie przy starcie.
"""
import argparse
import asyncio
import getpass
import json
import os
import random
import time

import aiomqtt


def parse_args():
    p = argparse.ArgumentParser(description="Symulator bramki stolikowej")
    p.add_argument("--host", default="localhost", help="adres brokera MQTT")
    p.add_argument("--port", type=int, default=1883)
    p.add_argument("--user", default="gateway01", help='uzytkownik MQTT ("" = bez logowania)')
    p.add_argument("--gateway", default="01", help="identyfikator bramki w temacie")
    p.add_argument("--glasses", default="17,18", help="identyfikatory szklanek, po przecinku")
    p.add_argument("--interval", type=float, default=1.0, help="okres rozgloszen szklanki [s]")
    p.add_argument("--dup-every", type=int, default=0,
                   help="co N-ty raport wyslij ponownie (test deduplikacji), 0 = wylaczone")
    return p.parse_args()


class FakeGlass:
    """Sztuczna szklanka: napoj powoli ubywa, po oproznieniu czasem nastepuje dolewka."""

    def __init__(self, glass_id: int):
        self.glass_id = glass_id
        self.boot_id = random.randint(0, 0xFFFF)   # identyfikator sesji uruchomienia
        self.seq = 0                               # licznik sekwencyjny (zawija sie po 65 536)
        self.m_ref = 185.0                         # masa pelnego napoju [g]
        self.mass_g = self.m_ref
        self.rssi_base = random.choice([-55, -68])  # "blisko" albo "dalej" od bramki

    def next_report(self) -> dict:
        self.seq = (self.seq + 1) & 0xFFFF
        self.mass_g = max(0.0, self.mass_g - random.uniform(0, 3))
        if self.mass_g == 0 and random.random() < 0.05:
            self.mass_g = self.m_ref
        fill = max(0, min(100, round(100 * self.mass_g / self.m_ref)))  # wzor z pkt 5.2
        return {
            "glass_id": self.glass_id,
            "boot_id": self.boot_id,
            "seq": self.seq,
            "mass_g": round(self.mass_g),
            "fill_pct": fill,
            "battery_pct": 84,
            "flags": 0,
            "version": 1,
            "rssi_dbm": self.rssi_base + random.randint(-4, 4),
            "received_at_ms": int(time.time() * 1000),
        }


async def run(a, password):
    glasses = [FakeGlass(int(g)) for g in a.glasses.split(",")]
    topic = f"bar/gateways/{a.gateway}/observations"
    sent = 0
    while True:  # po zerwaniu polaczenia probujemy ponownie; starych danych nie buforujemy
        try:
            async with aiomqtt.Client(
                a.host, a.port,
                username=a.user or None,
                password=password if a.user else None,
                identifier=f"gw-{a.gateway}",
                protocol=aiomqtt.ProtocolVersion.V5,
            ) as client:
                print(f"Polaczono z {a.host}:{a.port}, publikuje na {topic}")
                while True:
                    for g in glasses:
                        payload = json.dumps(g.next_report(), separators=(",", ":"))
                        await client.publish(topic, payload, qos=1)
                        sent += 1
                        print(f"[{sent}] {len(payload)} B  {payload}")
                        if a.dup_every and sent % a.dup_every == 0:
                            await client.publish(topic, payload, qos=1)
                            print("     ^ wyslany ponownie (test deduplikacji)")
                    await asyncio.sleep(a.interval)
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
