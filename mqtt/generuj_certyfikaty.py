import ipaddress
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# ================= ADRESY BROKERA =================

def adres_san(address):
    try:
        return f"IP:{ipaddress.ip_address(address)}"
    except ValueError:
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.-]*", address):
            raise ValueError(f"Nieprawidlowy adres brokera: {address}")
        return f"DNS:{address}"


# ================= GENEROWANIE CERTYFIKATOW =================

def main():
    if len(sys.argv) < 2:
        raise SystemExit("Uzycie: python3 mqtt/generuj_certyfikaty.py IP_LUB_NAZWA_RASPBERRY [kolejny_adres ...]")

    root = Path(__file__).resolve().parent.parent
    output = root / "mqtt" / "certyfikaty"
    clients = [root / name / "certyfikaty" for name in ("bramka_stolikowa", "bramka_barowa")]
    addresses = dict.fromkeys(["localhost", "127.0.0.1", "::1", *sys.argv[1:]])
    san = ",".join(adres_san(address) for address in addresses)

    if output.exists() or any((client / "ca.crt").exists() for client in clients):
        raise SystemExit("Certyfikaty juz istnieja. Nie nadpisuje dzialajacych kluczy ani CA.")

    # OpenSSL tworzy lokalne CA i certyfikat serwera wazny przez rok.
    with tempfile.TemporaryDirectory(dir=root / "mqtt") as temporary:
        work = Path(temporary)

        def openssl(*arguments):
            subprocess.run(["openssl", *arguments], cwd=work, check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

        openssl("req", "-x509", "-newkey", "rsa:3072", "-nodes", "-sha256",
                "-days", "3650", "-subj", "/CN=PBL3 MQTT CA",
                "-addext", "basicConstraints=critical,CA:TRUE",
                "-addext", "keyUsage=critical,keyCertSign,cRLSign",
                "-keyout", "ca.key", "-out", "ca.crt")
        openssl("req", "-new", "-newkey", "rsa:2048", "-nodes",
                "-subj", "/CN=PBL3 MQTT", "-keyout", "broker.key", "-out", "broker.csr")
        (work / "broker.ext").write_text(
            "basicConstraints=critical,CA:FALSE\n"
            "keyUsage=critical,digitalSignature,keyEncipherment\n"
            "extendedKeyUsage=serverAuth\n"
            f"subjectAltName={san}\n"
        )
        openssl("x509", "-req", "-in", "broker.csr", "-CA", "ca.crt",
                "-CAkey", "ca.key", "-CAcreateserial", "-days", "365", "-sha256",
                "-extfile", "broker.ext", "-out", "broker.crt")

        output.mkdir(mode=0o700)
        for name in ("ca.key", "ca.crt", "broker.key", "broker.crt"):
            shutil.copyfile(work / name, output / name)
            (output / name).chmod(0o600 if name.endswith(".key") else 0o644)
        for client in clients:
            client.mkdir(exist_ok=True)
            shutil.copyfile(output / "ca.crt", client / "ca.crt")

    print("Gotowe: mqtt/certyfikaty oraz ca.crt w obu bramkach. Certyfikat brokera wazny 365 dni.")


if __name__ == "__main__":
    main()
