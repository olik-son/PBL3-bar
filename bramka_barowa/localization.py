import time
from statistics import median

from config import RSSI_SAMPLES, RSSI_ALPHA, RSSI_MARGIN_DB, RSSI_HOLD_S, RSSI_WINDOW_S

# ================= LOKALIZACJA SZKLANEK =================

locations = {}


def update(glass_id, gateway_id, rssi_dbm, received_at_ms):
    now = time.time()
    stamp = received_at_ms / 1000
    if not gateway_id.isdecimal() or int(gateway_id) < 1 or now - stamp > RSSI_WINDOW_S:
        return
    table_id = int(gateway_id)
    if glass_id not in locations:
        # Pierwsza obserwacja przypisuje stolik od razu: bramka 01 to stolik 1.
        locations[glass_id] = {"table_id": table_id, "manual_table_id": None,
                               "gateways": {}, "candidate": None, "since": 0}
    location = locations[glass_id]
    gateways = location["gateways"]
    for reading in gateways.values():
        reading["samples"] = [(t, r) for t, r in reading["samples"] if now - t <= RSSI_WINDOW_S]
        if not reading["samples"]:
            reading["rssi"] = None

    if table_id not in gateways:
        gateways[table_id] = {"samples": [], "rssi": None}
    reading = gateways[table_id]
    if reading["samples"] and stamp <= reading["samples"][-1][0]:
        return
    reading["samples"].append((stamp, rssi_dbm))
    reading["samples"] = reading["samples"][-RSSI_SAMPLES:]
    middle = median([r for _, r in reading["samples"]])
    if reading["rssi"] is None:
        reading["rssi"] = middle
    else:
        reading["rssi"] = RSSI_ALPHA * middle + (1 - RSSI_ALPHA) * reading["rssi"]

    # Do zmiany stolika potrzeba swiezych probek z obu bramek.
    scores = {table: data["rssi"] for table, data in gateways.items()
              if len(data["samples"]) >= RSSI_SAMPLES}
    current = location["table_id"]
    best = max(scores, key=scores.get) if scores else None
    if current not in scores or best == current or scores[best] - scores[current] < RSSI_MARGIN_DB:
        location["candidate"] = None
        return
    if location["candidate"] != best:
        location["candidate"] = best
        location["since"] = time.monotonic()
    elif time.monotonic() - location["since"] >= RSSI_HOLD_S:
        location["table_id"] = best
        location["candidate"] = None


# ================= ODCZYT I RECZNA KOREKTA =================

def get_table(glass_id):
    location = locations.get(glass_id)
    if location is None:
        return None
    if location["manual_table_id"] is not None:
        return location["manual_table_id"]
    return location["table_id"]


def set_manual_table(glass_id, table_id):
    if glass_id not in locations:
        return False
    # None usuwa reczna korekte i przywraca lokalizacje automatyczna.
    locations[glass_id]["manual_table_id"] = table_id
    return True
