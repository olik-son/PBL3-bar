#!/usr/bin/env python3
"""
ble_gateway.py - prawdziwa bramka stolikowa (PBL3, system IoT baru).

Laczy ble_scan.py i fake_gateway.py w jeden program:
  1. nasluchuje ramek BLE z podstawek ESP32 (company ID 0xFFFF, 16 B danych),
  2. dekoduje je i dokleja RSSI oraz czas odbioru,
  3. wysyla do brokera MQTT na temat bar/gateways/{gateway}/observations
     w tym samym formacie JSON co fake_gateway.py (pkt 4.2 raportu, QoS 1).
server_rx.py nie wymaga zadnych zmian.

ESP do testow nadaje co 100 ms, a docelowo szklanka raportuje co 1 s. Dlatego
bramka domyslnie przekazuje najwyzej jeden raport na szklanke na sekunde
(--okres 1). --okres 0 przekazuje kazda odebrana ramke.

Uzycie (na Raspberry, w folderze ~/bar):
    .venv/bin/python ble_gateway.py
    .venv/bin/python ble_gateway.py --okres 0          # kazda ramka
    .venv/bin/python ble_gateway.py --host 192.168.1.50 --gateway 02
Haslo: zmienna MQTT_PASS albo pytanie przy starcie.

Uklad 16 B danych po company ID (little-endian), tak jak w podstawka_ble.ino:
    glass_id  u16 | boot_id u16 | seq u16 | mass_g u16 |
    fill_pct  u8  | battery u8  | flags u8 | version u8 | rezerwa 4 B
"""
import argparse
import asyncio
import getpass
import json
import os
import struct
import time
from collections import OrderedDict

import aiomqtt
from bleak import BleakScanner

COMPANY_ID = 0xFFFF
FRAME = struct.Struct("<HHHHBBBB4x")  # 16 bajtow
STATS_EVERY_S = 10
QUEUE_MAX = 200


def parse_args():
    p = argparse.ArgumentParser(description="Bramka stolikowa: BLE -> MQTT")
    p.add_argument("--host", default="localhost", help="adres brokera MQTT")
    p.add_argument("--port", type=int, default=1883)
    p.add_argument("--user", default="gateway01", help='uzytkownik MQTT ("" = bez logowania)')
    p.add_argument("--gateway", default="01", help="identyfikator bramki w temacie")
    p.add_argument("--okres", type=float, default=1.0,
                   help="najwyzej 1 raport na szklanke co tyle sekund (0 = kazda ramka)")
    p.add_argument("--szklanka", type=int, default=None, help="tylko ten glass_id (domyslnie wszystkie)")
    p.add_argument("--quiet", action="store_true", help="tylko statystyki, bez kazdego raportu")
    return p.parse_args()


# ---------- czesc z ble_scan.py: dekodowanie ramki ----------

def decode(payload: bytes):
    """Zamienia 16 bajtow z ramki na slownik. Zwraca None, jesli ramka jest za krotka."""
    if len(payload) < FRAME.size:
        return None
    glass_id, boot_id, seq, mass_g, fill, battery, flags, version = FRAME.unpack(payload[:FRAME.size])
    return {
        "glass_id": glass_id, "boot_id": boot_id, "seq": seq, "mass_g": mass_g,
        "fill_pct": fill, "battery_pct": battery, "flags": flags, "version": version,
    }


class Seen:
    """Pamieta ostatnie (glass_id, boot_id, seq), zeby ta sama ramka nie poszla dwa razy."""

    def __init__(self, size: int = 5_000):
        self.keys: OrderedDict = OrderedDict()
        self.size = size

    def check_and_add(self, key) -> bool:
        if key in self.keys:
            return True
        self.keys[key] = None
        if len(self.keys) > self.size:
            self.keys.popitem(last=False)
        return False


# ---------- program glowny ----------

async def run(a, password):
    queue: asyncio.Queue = asyncio.Queue(maxsize=QUEUE_MAX)
    seen = Seen()
    last_sent = {}           # glass_id -> czas (monotonic) ostatniego raportu
    boot_of = {}             # glass_id -> ostatni boot_id (wykrywanie restartu ESP)
    st = {"ble": 0, "pominiete": 0, "wyslane": 0, "utracone": 0}
    connected = False
    topic = f"bar/gateways/{a.gateway}/observations"

    def on_adv(device, adv):
        """Wywolywane przez bleak przy kazdej odebranej reklamie BLE."""
        data = adv.manufacturer_data.get(COMPANY_ID)
        if data is None:
            return                                   # cudze urzadzenie BLE
        f = decode(data)
        if f is None or (a.szklanka is not None and f["glass_id"] != a.szklanka):
            return
        if seen.check_and_add((f["glass_id"], f["boot_id"], f["seq"])):
            return                                   # ta sama ramka odebrana ponownie
        st["ble"] += 1

        gid = f["glass_id"]
        if boot_of.get(gid) not in (None, f["boot_id"]):
            print(f"Szklanka {gid}: nowy boot_id {f['boot_id']} (ESP sie zrestartowalo)")
            last_sent.pop(gid, None)
        boot_of[gid] = f["boot_id"]

        now = time.monotonic()
        if a.okres > 0 and now - last_sent.get(gid, -1e9) < a.okres:
            st["pominiete"] += 1                     # za czesto - czekamy na nastepna
            return
        last_sent[gid] = now

        report = {**f, "rssi_dbm": adv.rssi, "received_at_ms": int(time.time() * 1000)}
        if queue.full():                             # broker dlugo niedostepny:
            queue.get_nowait()                       # wyrzucamy najstarszy raport
            st["utracone"] += 1
        queue.put_nowait(report)

    async def stats():
        t0 = time.monotonic()
        prev = dict(st)
        while True:
            await asyncio.sleep(STATS_EVERY_S)
            dt = time.monotonic() - t0
            t0 = time.monotonic()
            ble = (st["ble"] - prev["ble"]) / dt
            sent = (st["wyslane"] - prev["wyslane"]) / dt
            prev = dict(st)
            stan = "polaczona" if connected else "BRAK POLACZENIA"
            print(f"--- BLE {ble:.1f} ramek/s | MQTT {sent:.1f} raportow/s | broker: {stan} | "
                  f"lacznie: ramki {st['ble']}, wyslane {st['wyslane']}, "
                  f"pominiete (okres) {st['pominiete']}, utracone {st['utracone']} ---", flush=True)

    try:
        scanner = BleakScanner(detection_callback=on_adv)
        await scanner.start()
    except Exception as e:  # np. wylaczony Bluetooth
        print(f"Nie moge uruchomic skanera BLE: {e}")
        print("Sprawdz 'bluetoothctl show' (Powered: yes) albo 'sudo rfkill unblock bluetooth'.")
        return
    print(f"Skaner BLE dziala (company ID 0x{COMPANY_ID:04X}), "
          f"okres raportu: {'kazda ramka' if a.okres <= 0 else f'{a.okres:g} s'}")
    stats_task = asyncio.create_task(stats())

    try:
        while True:  # po zerwaniu polaczenia probujemy ponownie; skaner dziala dalej
            try:
                async with aiomqtt.Client(
                    a.host, a.port,
                    username=a.user or None,
                    password=password if a.user else None,
                    identifier=f"gw-{a.gateway}",
                    protocol=aiomqtt.ProtocolVersion.V5,
                ) as client:
                    connected = True
                    stale = queue.qsize()
                    while not queue.empty():         # stare raporty bez sensu - stan szklanki
                        queue.get_nowait()           # i tak przyjdzie za chwile na nowo
                    st["utracone"] += stale
                    print(f"Polaczono z {a.host}:{a.port}, publikuje na {topic}", flush=True)
                    while True:
                        r = await queue.get()
                        payload = json.dumps(r, separators=(",", ":"))
                        await client.publish(topic, payload, qos=1)
                        st["wyslane"] += 1
                        if not a.quiet:
                            print(f"[{st['wyslane']}] szklanka {r['glass_id']} seq {r['seq']} | "
                                  f"{r['fill_pct']}% ({r['mass_g']} g) | RSSI {r['rssi_dbm']} dBm | "
                                  f"{len(payload)} B", flush=True)
            except aiomqtt.MqttError as e:
                connected = False
                print(f"Brak polaczenia z brokerem ({e}), ponowna proba za 3 s...", flush=True)
                await asyncio.sleep(3)
    finally:
        stats_task.cancel()
        await scanner.stop()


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
