# esp32-serato-companion

Deutsch · [English](README.en.md) · [Español](README.es.md)

**[Projektseite mit Installation im Browser](https://h0lzh0lz.github.io/esp32-serato-companion/?lang=de)** · [Demo](https://h0lzh0lz.github.io/esp32-serato-companion/demo/?lang=de) · [Schnellstart (PDF)](docs/Schnellstart.pdf)

> **Privates Projekt, kein Produkt von Serato, Pioneer DJ oder AlphaTheta** und nicht mit ihnen verbunden. Die Namen gehören ihren Inhabern und beschreiben nur, womit das Programm zusammenarbeitet.

Playlist für Gäste zu Serato DJ Pro: Ein **LILYGO T-Display-S3** zeigt einen QR-Code, den laufenden Titel und den Interpreten. Wer den Code scannt, landet im WLAN des Boards und sieht dort alle gespielten Songs mit Cover.

| Display | Seite für Gäste |
|:---:|:---:|
| <img src="docs/readme/display-song.png" width="420" alt="Display mit QR-Code, Titel und Interpret"> | <img src="docs/img/playlist-handy.jpg" width="220" alt="Playlist am Handy"> |

Alle Bilder zeigen erfundene Songs und Cover.

> **Stand:** Zeichencode, Übertragung und Webseite sind am PC geprüft, die Firmware ist **noch nicht am Board getestet**.

## Funktionen
Zwei Teile: Das **ESP32-Display** (`playlist_display/`) braucht das **Hilfsprogramm** (`laptop/`), das Hilfsprogramm läuft auch ohne Display.

- **Display:** QR-Code, Titel und Interpret, Cover, Fortschritt und Restzeit, eigenes WLAN, Playlist-Seite mit Favoriten, drei Sprachen. Titel auch auf Hebräisch, Arabisch, Chinesisch, Japanisch und in anderen Schriften
- **Hilfsprogramm für Serato und den Pioneer DDJ-S1:** erkennt, was wirklich zu hören ist, räumt Titel auf, holt Cover, lässt am Trackende die Nadelsuche blitzen, Standby-Licht

| Cover | Nur der Titel |
|:---:|:---:|
| <img src="docs/readme/display-cover.png" width="380" alt="Display mit Cover"> | <img src="docs/readme/display-gross.png" width="380" alt="Display mit großem Titel und Restzeit"> |

## So hängt es zusammen
Serato → Programm am PC → USB-Kabel → T-Display-S3 → WLAN „Playlist“ → Handys der Gäste

Ein WLAN vor Ort ist nicht nötig. Internet am PC braucht es nur für neue Cover und den Abgleich der Titel. Gäste können nur lesen.

Die Playlist läuft zusätzlich direkt am PC, auch während das Board angesteckt ist. Der PC bleibt dabei in seinem eigenen Netz, ins WLAN des Boards muss er nie.

Der PC soll vor allem Musik spielen: Webseite, WLAN und Bild macht das Board. Das Programm am PC läuft im Hintergrundmodus und brauchte in der Messung 0,04 % eines Prozessorkerns, dazu etwa 30 ms Rechenzeit je neuem Song.

## Hardware
- **Display:** LILYGO T-Display-S3 mit 1,9"-LCD (nicht AMOLED, Pro oder Long) und ein USB-C-Datenkabel zum PC
- **Hilfsprogramm:** Windows oder Mac (Versuch), Serato DJ Pro ab Version 4. Warnung und Standby-Licht brauchen einen Pioneer DDJ-S1, die Playlist nicht.

## Installation
### Display
Läuft das Hilfsprogramm schon, es zuerst über das Symbol neben der Uhr **beenden**, sonst ist der Anschluss belegt. Danach über das Startmenü wieder starten.
- **Im Browser (am einfachsten):** [Projektseite](https://h0lzh0lz.github.io/esp32-serato-companion/?lang=de#installation) in Chrome oder Edge am Computer öffnen und „Firmware installieren“ anklicken
- **Arduino IDE:** [PlaylistDisplay.zip](https://h0lzh0lz.github.io/esp32-serato-companion/arduino/PlaylistDisplay.zip) entpacken, `PlaylistDisplay.ino` öffnen. Core „esp32 by Espressif“ 3.3.x, Bibliothek LovyanGFX 1.3.1, Board „LilyGo T-Display-S3“, *USB CDC On Boot* an
- **PlatformIO:** `pio run -t upload`

### Hilfsprogramm (Windows)
1. **[SeratoCompanion-Setup.exe](https://h0lzh0lz.github.io/esp32-serato-companion/windows/SeratoCompanion-Setup.exe)** laden und starten. Python und Administratorrechte braucht es nicht.
2. Meldet Windows „Der Computer wurde durch Windows geschützt“: **Weitere Informationen** → **Trotzdem ausführen**. Die Warnung kommt, weil der Installer nicht digital signiert ist. GitHub baut ihn sichtbar aus diesem Quellcode.
3. Board per USB anschließen und Serato starten. Alles Weitere passiert von selbst, auch nach dem Abziehen oder nach neuer Firmware.

- **Symbol neben der Uhr:** alle [Einstellungen](#einstellungen-des-hilfsprogramms), Standby-Licht und Beenden. Wieder starten: über das Startmenü.
- **Update:** den neuen Installer einfach darüber laufen lassen, Titel, Cover und Einstellungen bleiben erhalten.
- **Entfernen:** in den Windows-Einstellungen unter Apps. Eigene Daten und Protokoll liegen in `%LOCALAPPDATA%\Serato Companion`.
- **Vorher mit Python benutzt?** Zuerst dessen automatischen Start abschalten, siehe [Hilfsprogramm aus dem Quellcode starten](#hilfsprogramm-aus-dem-quellcode-starten). Titel und Cover nimmst du mit, indem du den Inhalt von `privat/` nach `%LOCALAPPDATA%\Serato Companion` kopierst.

### Hilfsprogramm (Mac, Versuch)
1. Mac mit M-Chip: [Apple Silicon](https://github.com/H0LZH0LZ/esp32-serato-companion/releases/download/mac/Serato-Companion-Mac-Apple-Silicon.zip), Mac mit Intel: [Intel](https://github.com/H0LZH0LZ/esp32-serato-companion/releases/download/mac/Serato-Companion-Mac-Intel.zip). ZIP öffnen und **Serato Companion** in den Ordner **Programme** ziehen.
2. Die App ist nicht von Apple bestätigt, darum blockiert macOS sie beim ersten Start. Danach unter **Systemeinstellungen → Datenschutz & Sicherheit** ganz unten **Dennoch öffnen** wählen.
3. Das Symbol steht oben rechts in der Menüleiste. Im Menü **Beim Anmelden starten** einschalten, Board per USB anschließen, Serato starten.

**Was geht:** Playlist-Seite, Display, Titel und Cover. **Was fehlt:** alles für den DDJ-S1, Fortschritt und Restzeit und damit das Blinken am Songende. Welcher Song läuft, kommt nur aus Seratos Verlauf, ein neuer Song erscheint darum erst nach etwa einer Minute. **Stand:** auf Macs von GitHub mit nachgestelltem Serato geprüft, noch nie mit echtem Serato oder Board. **Update:** Das Menü zeigt neue Versionen an, geladen werden sie von Hand. **Entfernen:** „Beim Anmelden starten“ ausschalten, beenden, App löschen. Eigene Daten liegen in `~/Library/Application Support/Serato Companion`.

## Bedienung
- **Gäste:** QR-Code scannen und verbinden. Die Playlist öffnet sich von selbst, bei manchen Handys erst nach einem Tipp auf „Im Netzwerk anmelden“.
- **Playlist öffnet sich nicht von selbst?** Im Browser `http://playlist.local/` oder `http://192.168.4.1/` eintippen, beides steht im Wechsel neben dem QR-Code.
- **Favoriten:** Stern antippen. Das Board merkt sich die Favoriten je Handy, auch bis zum nächsten Abend. Dafür speichert es nur einen Fingerabdruck der WLAN-Kennung. Wechselt ein Handy seine private WLAN-Adresse, beginnt es von vorn. Als Datei oder E-Mail lassen sie sich mitnehmen, mit Links zu Spotify, Deezer, Apple Music, YouTube Music und Amazon Music. Die gleichen Links stehen als Logos bei jedem Song, dafür braucht das Handy Internet.
- **Zweiter Bildschirm:** Das Symbol unten rechts beim laufenden Song zeigt Cover, Titel, Fortschritt und Restzeit im Vollbild. Esc beendet es. Das iPhone kann das nicht.
- **Blinken am Songende:** In den letzten 20 Sekunden blendet am laufenden Song der Balken auf und ab, im Vollbild der Fortschrittsbalken. Die Sekunden stellst du mit „Warnung am Trackende“ ein, dort lässt es sich auch ausschalten.
- **Zoom:** Im Menü ☰ lässt sich die Seite an PC und Tablet kleiner oder größer stellen, von 70 bis 150 %.
- **Startbildschirm:** Im Menü ☰ der Seite steht unter „Zum Startbildschirm“, wie das Symbol auf iPhone oder Android kommt. Es funktioniert nur im WLAN des Boards.
- **BOOT kurz:** nächste Ansicht: automatisch im Wechsel, QR-Code mit Titel, Albumcover mit Titel, nur der Titel in groß mit Fortschritt und Restzeit
- **KEY lang oder doppelt:** Hintergrund schwarz, grau, weiß und über Grau zurück. Auf Schwarz und Grau ist der QR-Code weiß. Liest ein älteres Handy ihn nicht, hilft Weiß.
- **BOOT lang oder doppelt:** zurück zum automatischen Wechsel
- **KEY kurz:** Sprache des Displays: Englisch (Standard), Deutsch oder Spanisch
- **Firmware-Nummer:** steht nach dem Einschalten 8 Sekunden unten auf dem Display und im Menü der Playlist-Seite ganz unten
- **Webseite:** Englisch, im Menü auf Deutsch oder Spanisch umschaltbar. Im Querformat stehen links der laufende Song, Display und Favoriten, rechts der Verlauf. Im Hochformat bleibt der laufende Song beim Scrollen als schmale Leiste oben stehen.

### Einstellungen des Hilfsprogramms
Ein Klick auf das **Playlist-Symbol neben der Uhr** öffnet das Menü. Das Symbol pulsiert im selben Moment wie C.F. REV am DDJ-S1, solange das Programm arbeitet, und steht grau mit einem Pausezeichen still, solange es auf Serato wartet. Ist es nicht zu sehen, liegt es hinter dem Pfeil **^** und lässt sich von dort neben die Uhr ziehen.

| Menüpunkt | Auswahl | Standard |
|---|---|---|
| Warnung am Trackende | aus, 10 bis 60 Sekunden vorher | 20 s |
| Standby-Licht | aus, nach 1 bis 30 Minuten | 3 min |
| Display | automatisch oder ein fester Anschluss (grau, solange es nur einen gibt) | automatisch |
| Sprache | wie Windows, Deutsch, Englisch, Spanisch | wie Windows |
| Titel und Cover online | an oder aus | an |
| Jogwheels blitzen mit | an oder aus | aus |
| C.F. REV blinkt | an oder aus | an |
| Nach Updates suchen | an oder aus (grau, wenn „Titel und Cover online“ aus ist) | an |
| Update auf … installieren | erscheint nur, wenn es eine neue Version gibt, und geht nur, solange Serato zu ist | |
| Standby jetzt starten | | |
| Playlist öffnen | im Browser wie am Handy, immer direkt vom PC, mit und ohne Board. Die Adresse `http://127.0.0.1:8322/` bleibt immer gleich und eignet sich als Lesezeichen. Ist Serato zu, steht dort „Wartet auf eine Verbindung zu Serato DJ Pro“ mit der letzten Playlist | |

Änderungen gelten sofort, das Programm startet dafür kurz neu.

**Updates:** Das Programm schaut höchstens einmal am Tag bei GitHub nach einer neuen Version, nie während Serato läuft. Installiert wird erst nach deinem Klick, Titel, Cover und Einstellungen bleiben erhalten. Klappt etwas nicht, läuft die bisherige Version weiter. Übertragen wird nichts über dich, GitHub sieht wie bei jedem Seitenaufruf nur deine IP-Adresse. Geprüft wird, ob die Datei vollständig ist; digital signiert ist sie nicht. Die Firmware auf dem Board ändert sich dadurch nicht.

## Welche Songs erscheinen
- Es zählt, was wirklich zu hören ist: Das Programm erkennt laufende Decks an der Position in Serato und hört PLAY, Kanalfader und Crossfader mit. Ältere Songs kommen aus Seratos Verlauf.
- Läuft nur ein Song, erscheint er nach 5 Sekunden. Läuft noch ein anderer, erst nach einer Minute und wenn der alte verstummt ist (Pause, Ende oder Fader zu). Beim Wechsel bleibt der letzte Song stehen, bis der neue übernimmt, ohne neuen Song 30 Sekunden.
- Nur geladene, kurz angespielte oder bei geschlossenem Fader vorgehörte Songs erscheinen nicht.
- Faderstellungen kennt das Programm erst, wenn der Fader einmal bewegt wurde. Bis dahin gilt er als offen.
- Nach vier Stunden ohne neuen Song beginnt eine neue Playlist.
- **Stand:** mit laufendem Serato geprüft, das Umblenden per Fader nur in Tests.

## Titel und Cover
- Eigene Kommentare wie „- schnell“ und Reste wie „(Official Music Video)“, „Visualizer“, „(Letra)“ oder „- Topic“ verschwinden. Geändert wird nur die Anzeige, nicht deine Musikdateien.
- Fehlt der Interpret oder steht dort nur ein Kanalname, liest ihn das Programm möglichst aus dem Titel.
- **Remixe:** Der DJ steht beim Titel und beim Interpreten. Findet sich nur das Original, bleibt das Cover weg, damit kein falsches erscheint.
- Titel und Interpret werden mit Deezer und Apple Music verglichen und von dort übernommen, zusammen mit dem Cover. Am liebsten ein sicherer Treffer: Titel, Interpret und Länge passen. Sonst gilt der ähnlichste, dessen Titel in deinem steckt. Gibt es auch den nicht, erscheint der Song mit deinem aufgeräumten Titel ohne Cover.
- Der Titel steht immer in einer Zeile, der Interpret in höchstens zwei. Was nicht passt, läuft durch, auf dem Display wie auf der Webseite. In Verlauf und Favoriten steht alles in einer Zeile mit „…“ und läuft erst beim Zeigen mit der Maus oder Antippen durch.
- **Andere Schriften:** Zeichen, die das Display nicht kennt, malt der PC mit den Schriften von Windows und schickt sie als Bild. Am Board noch nicht getestet.
- Hat der laufende Song kein Cover, tanzt auf dem Display an seiner Stelle ein großer Equalizer.
- Gäste schalten die Cover im Menü der Seite an und aus.
- An die Suche gehen nur Titel und Interpret. Ergebnisse bleiben auf dem PC gespeichert, jeder Song wird nur einmal gesucht.
- Ganz ohne Internet: in den [Einstellungen](#einstellungen-des-hilfsprogramms) abschalten

## Warnung am Trackende (Pioneer DDJ-S1)
- Ab 20 Sekunden vor dem Ende blitzt der Streifen der Nadelsuche, im selben Takt wie der Rahmen des Jogwheels in Serato.
- Das Programm liest dafür diesen Rahmen und die Positionsmarke vom Bildschirm ab, mit zwei Decks in der Ansicht „Horizontal“.
- **Serato minimiert oder verdeckt:** Die Warnung kommt trotzdem, der Streifen blinkt dann in eigenem Takt. Ein verdecktes Fenster liest das Programm unsichtbar ab. Bei minimiertem Serato zählt es von der letzten Position weiter und hört den Controller mit.
- **Kurzes Aufblenden:** Ist die Position bei minimiertem Serato unbekannt oder nach Hot Cues und Loops unsicher, erscheint Serato für etwa eine Viertel- bis eine Sekunde. Das passiert nur, wenn drei Sekunden lang niemand Maus, Tastatur oder Touch benutzt hat.
- **Wird der PC gerade benutzt,** bittet der Streifen um einen Blick: drei langsame Blinker alle 20 Sekunden, oder langsames Blinken am geschätzten Ende. Serato einmal kurz öffnen genügt.
- Auf Wunsch blitzen die Jogwheels mit, siehe [Einstellungen](#einstellungen-des-hilfsprogramms).
- Ist der Rahmen nicht lesbar oder die Warnung in Serato ausgeschaltet, blinkt der Streifen in eigenem Takt nach der Positionsmarke.
- Andere Zeit oder ausschalten: in den [Einstellungen](#einstellungen-des-hilfsprogramms)
- **Stand:** mit sichtbarem Serato am DDJ-S1 bestätigt, links und rechts. Minimiert nur in Tests geprüft.

## Standby-Licht (Pioneer DDJ-S1)
- Läuft 3 Minuten lang kein Song und berührt niemand den Controller, startet ein ruhiges Licht: Ein Punkt wandert durch die Nadelsuche hin und her, die Hot Cues wandern mit, die Pfeile am Tempo-Fader zeigen die Laufrichtung, die CUE-Tasten für den Kopfhörer blinken im Takt, die Jogwheels zeigen vier stehende Bögen, PLAY und CUE leuchten.
- Es endet, sobald jemand den Controller berührt oder ein Song läuft.
- **Sofort starten:** Symbol neben der Uhr → **Standby jetzt starten**, auch im Startmenü
- Andere Wartezeit oder ausschalten: in den [Einstellungen](#einstellungen-des-hilfsprogramms)
- **Stand:** am DDJ-S1 bestätigt: Aussehen, automatischer Start und Aufwecken durch kurzes Drehen am Jogwheel.
- **Danach** stimmen die Lichter wieder: Hot Cues, Nadelsuche und Jogwheels stellt das Programm selbst her, alle anderen Tasten (Loops, SYNC, VINYL, Effekte) fasst es nicht an. Welche Hot Cues ein Song hat, liest es aus der Musikdatei. Mit der Maus in Serato gesetzte Hot Cues fehlen eventuell, bis SHIFT gedrückt wird. Am Gerät bestätigt.
- MASTER LEVEL und die beiden Kopfhörerregler wecken nicht, sie senden nichts an den PC.

## Läuft das Programm?
- Das Licht von **C.F. REV** blinkt am DDJ-S1, solange das Programm arbeitet, im Standby zusammen mit den CUE-Tasten für den Kopfhörer, sonst halb so oft. Hängt es oder stürzt es ab, geht das Licht nach wenigen Sekunden aus.
- Ist der Schalter C.F. REV umgelegt, leuchtet es durchgehend. Abschalten: in den [Einstellungen](#einstellungen-des-hilfsprogramms)
- **Stand:** Blinken und Takt am DDJ-S1 bestätigt, der Vorrang des Schalters nur in Tests geprüft.

## Grenzen
- Höchstens zehn Handys gleichzeitig im WLAN des Boards. Wer eine Minute weg ist, macht den Platz frei.
- Das Board behält die Cover der letzten 250 Songs, das sind rund zwölf Stunden. Sechs Stunden brauchen etwa 1 von 8 MB.

## Ohne Board ausprobieren
- **Im Browser:** [Demo](https://h0lzh0lz.github.io/esp32-serato-companion/demo/?lang=de) mit erfundenen Songs, ohne Serato und ohne Installation
- **Mit dem Quellcode und Python:** Doppelklick auf `laptop/simulator.bat` zeigt im Browser die Playlist wie auf dem Handy, unter „Display“ auch das Board mit seinen beiden Tasten, mit den echten Songs aus Serato oder mit `--beispiel` erfundenen.
- Es läuft der echte Zeichen- und USB-Code der Firmware, dafür braucht es `g++` (zum Beispiel aus Dev-Cpp). WLAN und Chip sind nicht dabei.
- Nur auf diesem PC erreichbar.

## Technik
- Serato führt den Verlauf in `%LOCALAPPDATA%\Serato\Library\master.sqlite`. Das Programm liest nur und öffnet stets eine Kopie.

## Fehlersuche
| Problem | Abhilfe |
|---|---|
| Kein Port zur Auswahl | BOOT halten, RST antippen, BOOT loslassen. Sonst ein anderes USB-Kabel nehmen, manche laden nur. |
| Display zeigt keinen Song | Läuft das Hilfsprogramm? Meldungen stehen in `%LOCALAPPDATA%\Serato Companion\protokoll.txt`. |
| Handy liest den QR-Code nicht | KEY lang drücken, bis der Hintergrund weiß ist |
| Playlist öffnet sich nicht | Mobile Daten kurz ausschalten und `http://192.168.4.1/` eintippen |
| Keine Warnung am Trackende | Serato mit zwei Decks in der Ansicht „Horizontal“ zeigen |

## Selbst bauen
- Tests ohne Board und ohne Serato: `bash tests/run.sh`, unter Windows zusätzlich `python laptop/tests/test_trackende.py`
- Projektseite und Demo: `pip install platformio==6.1.18 ziglang==0.15.2`, dann `bash tools/build_web.sh` (`NO_FIRMWARE=1` lässt die Firmware weg) und `node tests/test_web.js site`
- Nach Änderungen an `web/playlist.html` oder am WLAN-Namen: `python tools/make_assets.py`, für neue Bilder der Seite `python tools/make_page_images.py`
- Nach Änderungen am Zeichencode: `bash tools/build_wasm.sh` baut das Display für den Browser. GitHub macht das bei jedem Push selbst.
- Installer für Windows: `pip install pyinstaller==6.22.3`, [Inno Setup 6](https://jrsoftware.org/isinfo.php), dann `installer/bauen.ps1`
- GitHub Actions prüft und baut bei jedem Push auf `main` und veröffentlicht die Projektseite.

### Hilfsprogramm aus dem Quellcode starten
Nur für eigene Änderungen, sonst genügt der Installer. Nötig ist [Python](https://www.python.org/downloads/windows/) 3.12 oder neuer, weitere Pakete nicht. Das installierte Programm vorher über das Symbol neben der Uhr beenden.
- **Starten:** `laptop/start.bat`, Optionen dahinter, zum Beispiel `laptop/start.bat --warnung 30 --pause 5 --mit-ring --ohne-internet --ohne-zeichen`. Alle zeigt `--help`. Standby-Licht: `laptop/standby.bat`
- **Automatischer Start:** Rechtsklick auf `laptop/autostart.ps1`, „Mit PowerShell ausführen“. Abschalten: `powershell -ExecutionPolicy Bypass -File laptop/autostart.ps1 -Aus`
- Titel, Cover und Protokoll liegen dann in `privat/`.

## Herkunft und Lizenzen
- Displaypins, Tasten und Zeichenfläche: eigene Projekte `esp32-claude-usage` und `esp32-mini-cpu` (MIT)
- [LovyanGFX](https://github.com/lovyan03/LovyanGFX) (FreeBSD), JPEG-Leser [TJpgDec](http://elm-chan.org/fsw/tjpgd/00index.html) von ChaN in der Fassung aus LovyanGFX (`playlist_display/tjpgd.c`), Schrift Raleway (SIL OFL 1.1, `tools/fonts/Raleway-OFL.txt`)
- Hinweis auf den Speicherort des Verlaufs: [serato-connect](https://github.com/chrisle/serato-connect) (MIT), kein Code übernommen
- Titel und Cover: Suche von Deezer und Apple (iTunes). Die Cover gehören ihren Rechteinhabern und liegen nicht im Repository.
- **Apple erlaubt Cover aus seiner Suche nur, um Inhalte seines Stores zu bewerben.** Prüfe vor einer öffentlichen Veranstaltung selbst, ob du sie zeigen darfst, oder schalte „Titel und Cover online“ in den Einstellungen aus.
- Projektseite, Browser-Installation und Bauablauf: eigene Projekte `esp32-retro-clock` und `esp32-mini-cpu` (MIT), [ESP Web Tools](https://github.com/esphome/esp-web-tools) (Apache 2.0, `web/ewt/`)
- Installer: [Python](https://www.python.org/) (PSF-Lizenz), [PyInstaller](https://pyinstaller.org/) (GPL mit Ausnahme für gebaute Programme), [Inno Setup](https://jrsoftware.org/isinfo.php)
- Dieses Projekt: [MIT](LICENSE)
- Serato, Pioneer DJ, AlphaTheta, Spotify, Deezer, Apple Music, YouTube Music und Amazon Music sind Marken ihrer Inhaber. Das Projekt ist mit keinem von ihnen verbunden.

Auftrag und Erkenntnisse: [`STARTAUFTRAG.md`](STARTAUFTRAG.md), Signale des Controllers: [`docs/DDJ-S1-Signale.md`](docs/DDJ-S1-Signale.md)
