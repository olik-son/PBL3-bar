
import struct
import time
import math

from collections import OrderedDict
from bleak import BleakScanner

from config import COMPANY_ID, VERSION

# ================= STRUKTURA RAMKI =================

FRAME = struct.Struct("<IHHfBB2x")


# ================= DEKODOWANIE =================

def decode(payload: bytes):

    if len(payload) != FRAME.size:
        return None

    glass_id, boot_id, seq, mass_g, flags, version = FRAME.unpack(payload)

    if version != VERSION:
        return None

    if not math.isfinite(mass_g):
        return None

    return {
        "glass_id": glass_id,
        "boot_id": boot_id,
        "seq": seq,
        "mass_g": mass_g,
        "flags": flags,
        "version": version,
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

    seen = Seen()
    last_sent = {}
    boot_of = {}

    def on_adv(device, adv):

        data = adv.manufacturer_data.get(COMPANY_ID)

        if data is None:
            return

        f = decode(data)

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
                f"Szklanka {gid}: nowy boot_id "
                f"{f['boot_id']} (ESP sie zrestartowalo)"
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
