#include <Preferences.h>
#include <psa/crypto.h>
#include <ctype.h>
#include "klucze.h"

// ================= KONFIGURACJA =================

Preferences bleMemory;
psa_key_id_t bleKey;
const psa_algorithm_t BLE_ALGORITHM = PSA_ALG_AEAD_WITH_SHORTENED_TAG(PSA_ALG_CCM, 4);

// ================= LICZNIK SESJI =================

// Zapis przed nadawaniem chroni przed powtorzeniem nonce po restarcie.
bool nextBleSession(uint16_t &session) {
    uint16_t previous = bleMemory.isKey("session")
        ? bleMemory.getUShort("session", UINT16_MAX) : 0;

    if (previous == UINT16_MAX)
        return false;

    session = previous + 1;
    return bleMemory.putUShort("session", session) == sizeof(session);
}

// ================= INICJALIZACJA =================

bool szyfrowanieSetup() {
    if (strlen(BLE_KEY_HEX) != 32)
        return false;

    uint8_t key[16];

    for (size_t i = 0; i < sizeof(key); i++) {
        if (!isxdigit(BLE_KEY_HEX[2 * i]) || !isxdigit(BLE_KEY_HEX[2 * i + 1]))
            return false;

        sscanf(&BLE_KEY_HEX[2 * i], "%2hhx", &key[i]);
    }

    if (psa_crypto_init() != PSA_SUCCESS)
        return false;

    psa_key_attributes_t attributes = PSA_KEY_ATTRIBUTES_INIT;
    psa_set_key_type(&attributes, PSA_KEY_TYPE_AES);
    psa_set_key_bits(&attributes, 128);
    psa_set_key_usage_flags(&attributes, PSA_KEY_USAGE_ENCRYPT);
    psa_set_key_algorithm(&attributes, BLE_ALGORITHM);

    psa_status_t result = psa_import_key(&attributes, key, sizeof(key), &bleKey);
    psa_reset_key_attributes(&attributes);

    return result == PSA_SUCCESS && bleMemory.begin("ble-ccm", false);
}

// ================= SZYFROWANIE RAMKI =================

bool szyfruj(float massG, uint8_t *frame) {
    // Naglowek: glass_id (4 B), sesja (2 B), numer ramki (2 B).
    // Nonce: oznaczenie protokolu BLE3 oraz caly naglowek.
    uint8_t nonce[12] = {'B', 'L', 'E', '3'};
    memcpy(&nonce[4], frame, 8);

    size_t written = 0;
    psa_status_t result = psa_aead_encrypt(
        bleKey, BLE_ALGORITHM, nonce, sizeof(nonce), frame, 8,
        reinterpret_cast<const uint8_t *>(&massG), sizeof(massG),
        &frame[8], 8, &written
    );

    // Wynik: zaszyfrowana masa (4 B) i znacznik autentycznosci (4 B).
    return result == PSA_SUCCESS && written == 8;
}
