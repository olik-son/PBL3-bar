import os
import struct
from pathlib import Path

from dotenv import load_dotenv
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESCCM

# ================= KONFIGURACJA =================

load_dotenv(Path(__file__).with_name(".env"))

HEADER = struct.Struct("<IHH")
MASS = struct.Struct("<f")
FRAME_SIZE = 16


def wczytaj_szyfr():
    # Ten sam klucz co w podstawce: 32 znaki hex (AES-128).
    key = bytes.fromhex(os.environ.get("BLE_KEY", ""))

    if len(key) != 16:
        raise ValueError("Ustaw BLE_KEY: 32 znaki hex, takie same jak w podstawce")

    return AESCCM(key, tag_length=4)


# ================= ODSZYFROWYWANIE RAMKI =================

def odszyfruj(payload: bytes, cipher):
    if len(payload) != FRAME_SIZE:
        return None

    header = payload[:HEADER.size]
    nonce = b"BLE3" + header

    try:
        # Biblioteka sprawdza tez autentycznosc naglowka i pomiaru.
        mass = cipher.decrypt(nonce, payload[HEADER.size:], header)
    except InvalidTag:
        return None

    return (*HEADER.unpack(header), MASS.unpack(mass)[0])
