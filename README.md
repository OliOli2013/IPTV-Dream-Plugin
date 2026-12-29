# IPTV Dream 9.1.0

[Wydanie 9.1.0 · 29.12.2026](https://aio-iptv-projekt.pages.dev/plugin-iptv-dream) · [Archiwum dokumentacji](docs/archive/README.md)

Wtyczka IPTV dla Enigma2 z Pythonem 3. M3U/M3U8, Xtream i MAC/Stalker, eksport bukietów, EPGImport, pikony i WebIF.

## Telewizja światowa

Z menu głównego wybierz **Telewizja światowa**. Wybierz **Kraj**, **Język** albo **Kategoria**, a potem konkretną listę. Polska i język polski są na początku. Dłuższe listy dzielą się na krótkie zakresy alfabetyczne.

| Przycisk | Co robi w telewizji światowej |
|---|---|
| OK | Odtwarza kanał |
| Zielony | Wyszukuje po nazwie lub grupie |
| Niebieski | Dodaje bieżący kanał do ulubionych IPTV Dream |
| Żółty | Zaznacza kanał lub usuwa zaznaczenie. Wybór pozostaje po zmianie strony i wyszukiwaniu |
| MENU | Po potwierdzeniu zapisuje zaznaczone kanały jako oddzielny bukiet |
| Lewo / prawo | Zmienia stronę |
| EXIT | Wraca bez eksportu |

Poprzednia lista dostawcy, jej adres do odświeżania i mapa EPGImport pozostają na miejscu. Ponowny eksport z tej samej kategorii, kraju lub języka zastępuje wcześniejszy wybór po potwierdzeniu. Wtyczka chroni bukiety zmodyfikowane ręcznie. Do nowego bukietu dołącza plik `.aio.json` z przypisaniami stacji i wariantów emisji dla Simple IPTV EPG. Nie zapisuje w tym pliku adresów transmisji ani nagłówków.

Katalog pobiera się w tle. Dostępność kanału zależy od nadawcy, kraju odbioru i obsługi formatu przez odtwarzacz. Wtyczka nie dostarcza dostępu do płatnych pakietów.

## OpenPLi 10.0

- Odtwarzacz korzysta ze skórki systemowego MoviePlayer również wtedy, gdy Enigma2 nadaje ekranowi nazwę klasy wtyczki.
- Instalator sprawdza zależności przed podmianą plików. Rozpakowuje ZIP w Pythonie, bez dodatkowego programu `unzip`.
- Po wczytaniu listy wybierz **Instaluj EPG + przypisz**. Ta opcja zapisuje mapę programów dla kanałów LIVE. Po samej aktualizacji wtyczki stara mapa pozostaje bez zmian.
- W EPGImport otwórz **Źródła**, zaznacz właściwe źródło IPTV Dream, zapisz i uruchom import ręczny. Jeśli wybrano import tylko dla kanałów z bukietów, najpierw wyeksportuj listę do bukietów.
- Wpisy w mapie EPG zawierają techniczne identyfikatory usług i zastępczy adres według formatu OpenPLi. Adres strumienia pozostaje w bukiecie.
- Własne źródło EPG nie jest nadpisywane przez eksport bukietu. Identyfikator `tvg-id` ma pierwszeństwo przed aliasami.

## Obsługa

Po wczytaniu listy wybierz **Odtwarzacz / Szukaj / LIVE / VOD** albo grupę kanałów.

| Klawisz | Działanie w przeglądarce |
|---|---|
| OK | Odtwarzanie wybranej pozycji |
| Zielony | Wyszukiwanie; puste hasło usuwa wyszukiwanie |
| Żółty | Zmiana filtra Wszystko / LIVE / VOD |
| Niebieski | Dodanie pozycji do ulubionych IPTV Dream |
| Lewo / prawo | Poprzednia / następna strona |
| Czerwony / EXIT | Powrót |

**Zarządzanie** zawiera intro, diagnostykę i ostatnio odtwarzane. Historia zapisuje uruchomione pozycje; nie jest potwierdzeniem, że dostawca dostarczył obraz. Kod nie pobiera zewnętrznych katalogów filmów ani płatnych treści.

Dotychczasowe tłumaczenia: PL/EN/DE/ES/AR/RU. Nowe ekrany mają PL i angielski jako język zastępczy.

## Wymagania

Enigma2 z Pythonem 3, requests, twisted-core, XML i obsługą archiwów ZIP. WebIF wymaga twisted-web. Skalowanie piconów może korzystać z Pillow. Do pobierania programu z XMLTV zainstaluj EPGImport z repozytorium swojego obrazu.

Domyślny typ serwisu **4097** korzysta z odtwarzacza image. **5002** wymaga ServiceApp i exteplayer3. Obsługiwane kodeki, przewijanie i działanie źródła zależą również od systemu, tunera i dostawcy. Enigma2/Python 2 nie jest obsługiwany.

## Instalacja

Pobierz [IPK (OPKG)](https://github.com/OliOli2013/IPTV-Dream-Plugin/releases/download/9.1.0/enigma2-plugin-extensions-iptvdream_9.1.0_all.ipk) lub [DEB (DPKG)](https://github.com/OliOli2013/IPTV-Dream-Plugin/releases/download/9.1.0/enigma2-plugin-extensions-iptvdream_9.1.0_all.deb) z oficjalnego wydania i wgraj właściwy plik do `/tmp` tunera.

Na OpenPLi 10.0 użyj IPK.

```sh
opkg update
opkg install /tmp/enigma2-plugin-extensions-iptvdream_9.1.0_all.ipk
```

Dla obrazów z DPKG wybierz DEB.

```sh
dpkg -i /tmp/enigma2-plugin-extensions-iptvdream_9.1.0_all.deb
```

Następnie zrestartuj GUI z menu odbiornika. Jeżeli system zgłosi brak zależności, doinstaluj je z jego własnego feedu. Nie wymuszaj ignorowania zależności.

Instalator z repozytorium uruchomisz również bez automatycznego restartu.

```sh
wget -qO /tmp/iptvdream-installer.sh https://raw.githubusercontent.com/OliOli2013/IPTV-Dream-Plugin/main/installer.sh
sh /tmp/iptvdream-installer.sh --no-restart
```

Konfiguracja i zapisane portale pozostają w `/etc/enigma2`; paczka nie zawiera ani nie nadpisuje danych użytkownika.

## Zgłaszanie błędów

Opisz model tunera, wersję systemu, wersję wtyczki i kroki do odtworzenia. Przed wklejeniem logu lub zrzutu ekranu usuń adresy portali i strumieni, identyfikatory MAC, loginy, hasła i tokeny.

## Budowanie i sprawdzanie

```sh
python3 -m unittest discover -s tests -v
python3 tests/receiver_smoke.py
python3 build_packages.py
```

IPK i DEB zawierają identyczny runtime. Sumy SHA256 znajdują się przy paczkach. Testy komputerowe obejmują eksport i ekrany z atrapami Enigma2. Odtwarzanie, pilot oraz odbiór programu na fizycznym tunerze pozostają do sprawdzenia.

## Autor i licencja

Paweł Pawełek — GPL-3.0.
Repozytorium: https://github.com/OliOli2013/IPTV-Dream-Plugin
