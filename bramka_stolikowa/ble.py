
import time
import math

from collections import OrderedDict
from bleak import BleakScanner

from config import COMPANY_ID, VERSION
from odszyfrowywanie import odszyfruj, wczytaj_szyfr


# ================= DEKODOWANIE =================

def decode(payload: bytes, cipher):

    decoded = odszyfruj(payload, cipher)

    if decoded is None:
        return None

    glass_id, boot_id, seq, mass_g = decoded

    if not math.isfinite(mass_g):
        return None

    return {
        "glass_id": glass_id,
        "boot_id": boot_id,
        "seq": seq,
        "mass_g": mass_g,
        "flags": 0,
        "version": VERSION,
    }


# ================= DEDUPLIKACJA =================

class Seen:

    def __init__(self, size: int = 5000):
        self.keys: OrderedDict = OrderedDict()
        self.size = size

    def check_and_add(self, key) -> bool:

        if key in self.keys:
            return True

        self.keys[key] = None

        if len(self.keys) > self.size:
            self.keys.popitem(last=False)

        return False


# ================= SKANOWANIE BLE =================

def create_scanner(a, queue, st):

    cipher = wczytaj_szyfr()
    seen = Seen()
    last_sent = {}
    boot_of = {}

    def on_adv(device, adv):

        data = adv.manufacturer_data.get(COMPANY_ID)

        if data is None:
            return

        f = decode(data, cipher)

        if f is None:
            return

        if a.szklanka is not None and f["glass_id"] != a.szklanka:
            return

        if seen.check_and_add(
            (f["glass_id"], f["boot_id"], f["seq"])
        ):
            return

        st["ble"] += 1

        gid = f["glass_id"]

        if boot_of.get(gid) not in (None, f["boot_id"]):

            print(
                f"Szklanka {gid}: nowa sesja BLE "
                f"{f['boot_id']}"
            )

            last_sent.pop(gid, None)

        boot_of[gid] = f["boot_id"]

        now = time.monotonic()

        if a.okres > 0 and now - last_sent.get(gid, -1e9) < a.okres:
            st["pominiete"] += 1
            return

        last_sent[gid] = now

        report = {
            **f,
            "rssi_dbm": adv.rssi,
            "received_at_ms": int(time.time() * 1000)
        }
        
        if queue.full():
            queue.get_nowait()
            st["utracone"] += 1

        queue.put_nowait(report)

    return BleakScanner(detection_callback=on_adv)
