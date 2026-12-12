# Inteligentna podstawka – dokumentacja połączeń elektrycznych

## 1. Podzespoły

| Element | Parametry |
|---|---|
| Seeed Studio XIAO ESP32 | Mikrokontroler, logika 3,3 V; dokładna wersja płytki nieustalona |
| Akumulator LiPo | 1S, 3,7 V nominalnie, 300 mAh, maks. 4,2 V dla standardowego ogniwa LiPo |
| M5Stack Unit Mini Scales U177 | Waga 5 kg, HX711, STM32, interfejs I²C, domyślny adres `0x26` |

## 2. Zasilanie mikrokontrolera

Akumulator został podłączony bezpośrednio do pól BAT płytki XIAO, z zachowaniem polaryzacji.

| Akumulator | XIAO |
|---|---|
| Plus (+) | BAT+ |
| Minus (−) | BAT− |

Akumulator zasila mikrokontroler za pośrednictwem układu zasilania płytki. Wyjście `3V3` jest wykorzystywane do zasilania modułu wagowego.

## 3. Podłączenie wagi

W aktualnym prototypie waga jest zasilana bezpośrednio z wyjścia 3,3 V XIAO. 

| M5Stack U177 | Seeed XIAO | Funkcja |
|---|---|---|
| VCC (czerwony) | 3V3 | Zasilanie 3,3 V |
| GND (czarny) | GND | Wspólna masa |
| SDA (żółty) | D4 | Dane I²C |
| SCL (biały) | D5 | Zegar I²C |

## 4. Schemat połączeń

```text
Akumulator LiPo 300 mAh       Seeed XIAO ESP32        M5Stack U177

  (+) ----------------------> BAT+
  (-) ----------------------> BAT-

                              3V3 -----------------> VCC
                              GND -----------------> GND
                              D4  <----------------> SDA
                              D5  -----------------> SCL
```

Wszystkie podzespoły mają wspólną masę.

## 5. Komunikacja

- Magistrala: I²C.
- Domyślny adres 7-bitowy U177: `0x26`.


## 6. Dokumentacja producenta

- [M5Stack Unit Mini Scales U177](https://docs.m5stack.com/en/unit/Unit-Mini%20Scales)
- [Indeks adresów I²C M5Stack](https://docs.m5stack.com/en/product_i2c_addr)
- [Seeed Studio XIAO – dokumentacja](https://wiki.seeedstudio.com/xiao_topic_page/)
