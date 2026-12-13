import asyncio
import time

from config import FULL_DRINK_MASS_G, GLASS_REMOVAL_THRESHOLD_G, STALE_AFTER_S

# ================= STAN SZKLANEK =================

glasses = {}
state_lock = asyncio.Lock()  # pomiar i operacja z API nie moga jednoczesnie zmieniac zapisu


def update(glass_id, mass_g, received_at_ms):
    if glass_id not in glasses:
        glasses[glass_id] = {"mass_g": mass_g, "tare_g": None, "received_at_ms": received_at_ms}
    elif received_at_ms >= glasses[glass_id]["received_at_ms"]:
        glasses[glass_id]["mass_g"] = mass_g
        glasses[glass_id]["received_at_ms"] = received_at_ms


# ================= AKTUALNOSC POMIARU =================

def is_stale(glass_id):
    glass = glasses.get(glass_id)
    return glass is None or time.time() * 1000 - glass["received_at_ms"] >= STALE_AFTER_S * 1000


# ================= TAROWANIE =================

def tare(glass_id):
    if is_stale(glass_id):
        return False
    # Kelner taruje z pusta szklanka. Zapisujemy ostatni odczyt na serwerze.
    glasses[glass_id]["tare_g"] = glasses[glass_id]["mass_g"]
    return True


# ================= NAPELNIENIE =================

def get_state(glass_id):
    glass = glasses.get(glass_id)
    stale = is_stale(glass_id)
    if glass is None or glass["tare_g"] is None:
        return {"present": None, "fill_percent": None, "stale": stale}

    drink_mass = glass["mass_g"] - glass["tare_g"]
    if drink_mass <= -GLASS_REMOVAL_THRESHOLD_G:
        return {"present": False, "fill_percent": None, "stale": stale}

    percent = 100 * drink_mass / FULL_DRINK_MASS_G
    return {"present": True, "fill_percent": round(max(0, min(100, percent)), 1), "stale": stale}
