#!/usr/bin/env python3
"""
ble_scan.py - skaner BLE na Raspberry (bramka stolikowa, wersja do pomiarow).

Odbiera ramki z podstawki ESP32 (Manufacturer Specific Data, company ID 0xFFFF),
dekoduje pola, mierzy RSSI i zapisuje wszystko do CSV. Po zakonczeniu pomiaru
wypisuje podsumowanie (mediana / srednia / odchylenie RSSI, PRR) i dopisuje je
do pliku podsumowanie.csv - z tego pliku powstanie tabela do raportu z etapu 2.

Uzycie (na Raspberry, w folderze ~/bar):
    .venv/bin/python ble_scan.py --punkt A_1m
    .venv/bin/python ble_scan.py --punkt B_1sciana --czas 60

Uklad 16 B danych po company ID (little-endian):
    glass_id  u16 | boot_id u16 | seq u16 | mass_g u16 |
    fill_pct  u8  | battery u8  | flags u8 | version u8 | rezerwa 4 B
"""
import argparse
import asyncio
import csv
import os
import statistics
import struct
import time
from datetime import datetime

from bleak import BleakScanner

COMPANY_ID = 0xFFFF
FRAME = struct.Struct("<HHHHBBBB4x")  # 16 bajtow


def decode(payload: bytes):
    """Zamienia 16 bajtow z ramki na slownik. Zwraca None, jesli ramka jest za krotka."""
    if len(payload) < FRAME.size:
        return None
    glass_id, boot_id, seq, mass_g, fill, battery, flags, version = FRAME.unpack(payload[:FRAME.size])
    return {
        "glass_id": glass_id, "boot_id": boot_id, "seq": seq, "mass_g": mass_g,
        "fill_pct": fill, "battery_pct": battery, "flags": flags, "version": version,
    }


def expected_count(seqs):
    """Ile pakietow nadajnik wyslal miedzy pierwszym a ostatnim odebranym seq
    (uwzglednia przeskok licznika z 65535 na 0)."""
    if not seqs:
        return 0
    total, prev = 1, seqs[0]
    for s in seqs[1:]:
        total += (s - prev) & 0xFFFF
        prev = s
    return total


def summarize(rssi_list, segments):
    """segments: lista list seq - osobna lista dla kazdego uruchomienia ESP (boot_id)."""
    n = len(rssi_list)
    exp = sum(expected_count(s) for s in segments)
    return {
        "restarty_esp": max(0, len(segments) - 1),
        "odebrane": n,
        "wyslane": exp,
        "prr_pct": round(100 * n / exp, 1) if exp else 0.0,
        "rssi_mediana": statistics.median(rssi_list) if n else None,
        "rssi_srednia": round(statistics.mean(rssi_list), 1) if n else None,
        "rssi_odch": round(statistics.stdev(rssi_list), 1) if n > 1 else None,
        "rssi_min": min(rssi_list) if n else None,
        "rssi_max": max(rssi_list) if n else None,
    }


def append_csv(path, row: dict):
    new = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(row.keys()))
        if new:
            w.writeheader()
        w.writerow(row)


async def run(a):
    seen = set()          # (boot_id, seq) - kazdy pakiet liczymy raz
    segments = {}         # boot_id -> lista seq (po restarcie ESP liczymy od nowa, ale nic nie kasujemy)
    rssi = []
    t_end = time.monotonic() + a.czas

    raw_f = open(a.plik, "a", newline="")
    raw = csv.writer(raw_f)
    if raw_f.tell() == 0:
        raw.writerow(["czas", "punkt", "adres", "glass_id", "boot_id", "seq",
                      "mass_g", "fill_pct", "battery_pct", "rssi_dbm"])

    def on_adv(device, adv):
        data = adv.manufacturer_data.get(COMPANY_ID)
        if data is None:
            return
        f = decode(data)
        if f is None or (a.szklanka is not None and f["glass_id"] != a.szklanka):
            return
        key = (f["boot_id"], f["seq"])
        if key in seen:
            return
        seen.add(key)
        if f["boot_id"] not in segments:
            if segments:
                print(f"  UWAGA: ESP32 uruchomilo sie od nowa (boot_id {f['boot_id']}) - sprawdz zasilanie")
            segments[f["boot_id"]] = []
        segments[f["boot_id"]].append(f["seq"])
        rssi.append(adv.rssi)
        raw.writerow([datetime.now().isoformat(timespec="milliseconds"), a.punkt,
                      device.address, f["glass_id"], f["boot_id"], f["seq"],
                      f["mass_g"], f["fill_pct"], f["battery_pct"], adv.rssi])

    print(f"Punkt '{a.punkt}': nasluchuje {a.czas} s ... (Ctrl+C konczy wczesniej)")
    async with BleakScanner(detection_callback=on_adv):
        try:
            while time.monotonic() < t_end:
                await asyncio.sleep(1)
                left = int(t_end - time.monotonic())
                last = rssi[-1] if rssi else "-"
                print(f"  odebrane: {len(rssi):4d} | ostatnie RSSI: {last} dBm | zostalo {left:3d} s", flush=True)
        except asyncio.CancelledError:
            pass
    raw_f.close()

    s = summarize(rssi, list(segments.values()))
    print("\n=== PODSUMOWANIE ===")
    print(f"punkt:          {a.punkt}")
    print(f"odebrane/wysl.: {s['odebrane']} / {s['wyslane']}  ->  PRR {s['prr_pct']} %")
    print(f"RSSI mediana:   {s['rssi_mediana']} dBm   srednia: {s['rssi_srednia']} dBm   odch.: {s['rssi_odch']} dB")
    print(f"RSSI min/max:   {s['rssi_min']} / {s['rssi_max']} dBm")
    if s["restarty_esp"]:
        print(f"UWAGA: {s['restarty_esp']} restart(y) ESP w trakcie pomiaru. RSSI i PRR sa policzone poprawnie,")
        print("       ale ESP nie nadawalo przez czesc czasu. Sprawdz zasilanie (powerbank?).")
    if s["odebrane"] == 0:
        print("Nic nie odebrano: sprawdz, czy ESP32 nadaje (Serial Monitor) i czy jest w zasiegu.")
    append_csv(a.podsumowanie, {"czas": datetime.now().isoformat(timespec="seconds"),
                                "punkt": a.punkt, "opis": a.opis, **s})
    print(f"Surowe dane: {a.plik} | podsumowanie dopisane do: {a.podsumowanie}")


def main():
    p = argparse.ArgumentParser(description="Pomiar RSSI i PRR ramek BLE z podstawki ESP32")
    p.add_argument("--punkt", required=True, help="nazwa punktu pomiarowego, np. A_1m, B_1sciana")
    p.add_argument("--opis", default="", help="dowolny opis, np. 'drzwi zamkniete'")
    p.add_argument("--czas", type=int, default=60, help="czas pomiaru w sekundach (domyslnie 60)")
    p.add_argument("--szklanka", type=int, default=None, help="tylko ten glass_id (domyslnie wszystkie)")
    p.add_argument("--plik", default="pomiary_ble.csv", help="plik na surowe dane")
    p.add_argument("--podsumowanie", default="podsumowanie.csv", help="plik na podsumowania punktow")
    a = p.parse_args()
    try:
        asyncio.run(run(a))
    except KeyboardInterrupt:
        print("\nPrzerwano.")


if __name__ == "__main__":
    main()
