# HTTPS dla stron i API

Caddy odbiera HTTPS na `10.200.77.6:443` i przekazuje żądania do API
na `127.0.0.1:8000`. Port 8000 jest dostępny tylko lokalnie, port 80 jest wyłączony.
Certyfikaty HTTPS tworzy i odnawia Caddy; są niezależne od certyfikatów MQTT.

Na Raspberry Pi, z głównego katalogu projektu:

```bash
sudo apt install caddy
sudo cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.bak
sudo install -m 644 https/Caddyfile /etc/caddy/Caddyfile
sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
sudo systemctl enable caddy
sudo systemctl restart caddy
sudo systemctl --no-pager status caddy
```

Uruchom również bramkę barową i zbuduj frontend zgodnie z jej README.
Jeżeli działa zapora, udostępnij TCP 443 w sieci lokalnej.

Po pierwszym uruchomieniu publiczny certyfikat CA Caddy znajduje się w:

```text
/var/lib/caddy/.local/share/caddy/pki/authorities/local/root.crt
```

Skopiuj ten plik i zainstaluj go jako zaufane CA na telefonach i komputerach
korzystających ze stron. Nie kopiuj plików `.key`.

- Klient: `https://10.200.77.6/klient/`
- Obsługa: `https://10.200.77.6/bar/`
- API: `https://10.200.77.6/api/menu`

Sprawdzenie z komputera z kopią `root.crt`:

```bash
curl --cacert root.crt https://10.200.77.6/api/menu
```

Przy zmianie IP Raspberry Pi zmień adres w `Caddyfile` i przeładuj Caddy.
