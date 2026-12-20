# Webówki PBL3

HTML, CSS i TypeScript. Vite uruchamia sam frontend i kompiluje TS na JavaScript dla przegladarki.

## Start bez backendu

Z glownego katalogu projektu:

```bash
cd odbiorniki
npm install
npm run dev
```

Wymagany jest Node.js 20.19+ albo 22.12+ ([wymagania Vite](https://vite.dev/guide/)).
Jesli port 8080 zajmuje poprzedni serwer, zatrzymaj go przez Ctrl+C.

- Klient: http://localhost:8080/klient/?podglad=1
- Obsluga: http://localhost:8080/bar/?podglad=1

Przegladarka otworzy sie automatycznie na stronie klienta. Parametr `podglad=1` wlacza
przykladowe menu bez laczenia z API. Mozna wybrac stolik i zmieniac koszyk.
Wysylanie zamowien i edycja bazy sa wylaczone. Panel obslugi pokazuje uklad bez logowania,
ale nie wymysla pomiarow szklanek ani prawdziwych zamowien.

Nie otwieraj plikow HTML dwuklikiem ani przez serwer Pythona — zrodla TS obsluguje Vite.

## Wersja z API

```bash
npm run build
```

Gotowe pliki powstaja w `dist/`. Caddy udostepnia strony przez `https://10.200.77.6/klient/`
i `https://10.200.77.6/bar/`, bez parametru podgladu, przekazujac zadania do Flask.
Konfiguracja HTTPS: [instrukcja Caddy](../https/README.md). Uruchomienie serwera jest opisane
w `bramka_barowa/README.md`. API, baza i MQTT sa potrzebne dopiero w tym wariancie.

Sam wynik kompilacji mozna tez obejrzec bez backendu przez `npm run preview`.
Wtedy uzyj powyzszych adresow z portem 8080 i `podglad=1`.

## Pliki

- `klient/app.ts` i `bar/app.ts` — kod aplikacji.
- `common.ts` — wspolne funkcje, odczyt API i formatowanie.
- `types.ts` — typy danych z API.
- `preview.ts` — trzy przykladowe napoje do podgladu.
- `style.css` — wspolny wyglad obu stron.
- `public/` — ikony, dekoracje i manifesty, kopiowane do gotowej strony.
- `vite.config.ts` — adres localhost:8080 i kompilacja obu stron.

## Zachowanie

Strony nie maja trybu offline ani service workerow. Podglad to zwykly frontend z lokalnymi
przykladowymi danymi, bez wysylania ich do baru.
W wersji polaczonej z API statusy sa pobierane co 3 sekundy. Kolejnosc statusow ustala webowka:
nowe → w przygotowaniu → gotowe → dostarczone. Anulowanie jest dostepne w trzech pierwszych etapach.
Tare zapisujemy po potwierdzeniu ustawienia pustej szklanki.

Login i haslo obslugi pozostaja w `bramka_barowa/.env` jako `STAFF_USER` i `STAFF_PASSWORD`.
Panel przechowuje je tylko w pamieci otwartej strony. Przycisk „Dodaj zamowienie” otwiera panel klienta.
Webowka klienta zapamietuje identyfikator ostatniego zamowienia i klucz niepotwierdzonego wyslania,
aby ponowienie nie tworzylo duplikatu. Nie ma wysylania w tle.

## Grafika

Lokalny plik `klient/cocktail.png` powstał w narzędziu imagegen, w trybie wbudowanym.
Jest dekoracją nagłówka, a nie zdjęciem konkretnej pozycji menu. Ikony kieliszka są osobnymi grafikami projektu.

Prompt użyty do zdjęcia:

```text
Use case: product-mockup. Asset type: photograph for a cocktail bar PWA hero. Create one photorealistic editorial product photo, portrait composition, of an elegant tall-stem martini glass containing a deep raspberry-pink cocktail with pale pink foam, tiny berry garnish and one small edible purple flower. Rich black studio background, soft directional light, delicate highlights on the glass, a white marble tabletop across the lower corner. Minimal sophisticated bar-menu aesthetic, matching a monochrome black website with very large thin white typography. The photograph contains ONLY the drink and tabletop, absolutely no text, logo, lettering, website UI or watermark. Keep the whole glass including stem and base visible, with some black breathing room around it. Intended as a local decorative website asset, not a menu item or an actual offer.
```
