
import asyncio
import getpass
import os
import time

from contextlib import suppress

from config import (
    parse_args,
    QUEUE_MAX,
    STATS_EVERY_S,
    COMPANY_ID
)

from ble import create_scanner
from mqtt import run_mqtt


# ================= STATYSTYKI =================

async def stats(st):

    t0 = time.monotonic()
    prev = dict(st)

    while True:

        await asyncio.sleep(STATS_EVERY_S)

        dt = time.monotonic() - t0
        t0 = time.monotonic()

        ble = (st["ble"] - prev["ble"]) / dt
        sent = (st["wyslane"] - prev["wyslane"]) / dt

        prev = dict(st)

        stan = (
            "polaczona"
            if st["connected"]
            else "BRAK POLACZENIA"
        )

        print(
            f"--- BLE {ble:.1f} ramek/s | "
            f"MQTT {sent:.1f} raportow/s | "
            f"broker: {stan} | "
            f"lacznie: ramki {st['ble']}, "
            f"wyslane {st['wyslane']}, "
            f"pominiete {st['pominiete']}, "
            f"utracone {st['utracone']} ---",
            flush=True
        )


# ================= PROGRAM GLOWNY =================

async def run(a, password):

    queue = asyncio.Queue(maxsize=QUEUE_MAX)

    st = {
        "ble": 0,
        "pominiete": 0,
        "wyslane": 0,
        "utracone": 0,
        "connected": False
    }

    try:

        scanner = create_scanner(a, queue, st)
        await scanner.start()

    except Exception as e:

        print(f"Nie moge uruchomic skanera BLE: {e}")

        print(
            "Sprawdz bluetoothctl show "
            "lub sudo rfkill unblock bluetooth"
        )

        return

    print(
        f"Skaner BLE dziala "
        f"(company ID 0x{COMPANY_ID:04X})"
    )

    stats_task = asyncio.create_task(stats(st))

    try:

        await run_mqtt(a, password, queue, st)

    finally:

        stats_task.cancel()

        with suppress(asyncio.CancelledError):
            await stats_task

        await scanner.stop()


# ================= URUCHOMIENIE =================

def main():

    a = parse_args()
    password = None

    if a.user:

        password = (
            os.environ.get("MQTT_PASS")
            or getpass.getpass(f"Haslo MQTT dla {a.user}: ")
        )

    try:

        asyncio.run(run(a, password))

    except KeyboardInterrupt:

        print("\nZatrzymano.")


if __name__ == "__main__":
    main()
