
import asyncio
import json
import ssl

import aiomqtt

from config import RECONNECT_DELAY, MQTT_CA


# ================= KOMUNIKACJA MQTT =================

async def run_mqtt(a, password, queue, st):

    # Sprawdzamy certyfikat i adres brokera; TLS jest obowiazkowy.
    tls = ssl.create_default_context(cafile=str(MQTT_CA))
    tls.minimum_version = ssl.TLSVersion.TLSv1_2
    topic = f"bar/gateways/{a.gateway}/observations"

    while True:

        try:

            async with aiomqtt.Client(
                a.host,
                a.port,
                username=a.user or None,
                password=password if a.user else None,
                identifier=f"gw-{a.gateway}",
                protocol=aiomqtt.ProtocolVersion.V5,
                tls_context=tls,
            ) as client:

                st["connected"] = True

                stale = queue.qsize()

                while not queue.empty():
                    queue.get_nowait()

                st["utracone"] += stale

                print(
                    f"Polaczono z {a.host}:{a.port}, "
                    f"publikuje na {topic}",
                    flush=True
                )

                while True:

                    r = await queue.get()

                    payload = json.dumps(
                        r,
                        separators=(",", ":")
                    )

                    await client.publish(
                        topic,
                        payload,
                        qos=1
                    )

                    st["wyslane"] += 1

                    if not a.quiet:

                        print(
                            f"[{st['wyslane']}] "
                            f"szklanka {r['glass_id']} "
                            f"seq {r['seq']} | "
                            f"Masa: {r['mass_g']:.2f} g | "
                            f"RSSI {r['rssi_dbm']} dBm | "
                            f"{len(payload)} B",
                            flush=True
                        )

        except aiomqtt.MqttError as e:

            st["connected"] = False

            print(
                f"Brak polaczenia z brokerem ({e}), "
                f"ponowna proba za {RECONNECT_DELAY} s...",
                flush=True
            )

            await asyncio.sleep(RECONNECT_DELAY)
