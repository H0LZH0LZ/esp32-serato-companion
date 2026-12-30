# CLAUDE.md – esp32-serato-companion

Begleiter für Serato DJ Pro: Playlist, Anzeige für den DJ und Steuerung, mit Laptop-Programm, Webseite und ESP32-Display.

Auftrag, Erkenntnisse und Reihenfolge stehen in [`STARTAUFTRAG.md`](STARTAUFTRAG.md). Vor der Arbeit lesen und den Stand hier nach jedem Schritt aktualisieren.

## Stand (2026-12-27): Playlist-Display gebaut, noch nicht am Board
- **`laptop/`** (Python 3.12, nur Standardbibliothek): `verlauf.py` liest Seratos Datenbank, `liste.py` bildet daraus die Liste (reine Logik), `songinfo.py` gleicht Titel mit Deezer/Apple ab und holt Cover, `anzeige.py` schickt alles per USB ans Board, `companion.py` startet alles. Die Playlist gibt es auch ohne Board: `playlist_lokal.py` liefert dieselbe Seite nur an den eigenen PC (127.0.0.1), geöffnet über „Playlist öffnen“ im Menü. **Dort nur die Ansicht vom Handy, nichts dazu** (Wunsch des Nutzers, 2026-12-28). `tools/simulator.py` ist nur ein Werkzeug zum Entwickeln. `qr.py` wird nur von `tools/make_assets.py` benutzt.
- **`playlist_display/`** (T-Display-S3): `feed.*` nimmt die Liste entgegen, `screen.*` zeichnet QR-Code, Titel und Interpret (beide ohne Arduino), die `.ino` macht WLAN, Umleitung, Webserver und Tasten. Quelle der Seite für Gäste: `web/playlist.html`.
- **Erzeugt, nie von Hand ändern:** `webpage.h`, `qr_codes.h` (`tools/make_assets.py`), `fonts.h` (`tools/make_font.py`).
- **Projektseite und Demo:** `web/project.html`, `web/mock-api.js`, `web/playlist-view.js`, `emu/emu.cpp` (Firmware-Code als WebAssembly), gebaut von `tools/build_web.sh` und `tools/gen_pages.py`, geprüft mit `node tests/test_web.js site`. `.github/workflows/pages.yml` prüft, baut und veröffentlicht https://h0lzh0lz.github.io/esp32-serato-companion/
- **Installer für Windows** (Wunsch des Nutzers, 2026-12-28): `laptop/programm.py` ist der Einstieg der EXE (Wächter). `laptop/taskleiste.py` zeigt das **Symbol neben der Uhr mit Menü** (Wunsch des Nutzers, Aufbau nach seinem Projekt Clippy, reines `ctypes`), `laptop/einstellungen.py` enthält Menü und `optionen.txt` als reine Logik, `laptop/takt.py` überträgt den Takt von C.F. REV, in dem das Symbol pulsiert. Wartet es auf Serato, steht es grau mit Pausezeichen still (`symbole/wartet.ico`). Änderungen starten nur das Programm neu, nicht den Wächter. Reihenfolge im Menü (Wunsch des Nutzers): Punkte mit Auswahl, dann an/aus, dann Aktionen, zuletzt Beenden; was gerade nichts bewirkt, ist grau. **Gemeinsames Zeichen überall ist die Playlist** (Liste mit Abspielpfeil, `installer/icon.py`, Browser-Symbole in `web/`), `installer/bauen.ps1` baut mit PyInstaller und Inno Setup, `installer/pruefen.ps1` installiert, startet mit nachgestelltem Serato, aktualisiert und entfernt in GitHub Actions. Ergebnis: `windows/SeratoCompanion-Setup.exe` auf der Projektseite. Daten liegen dann in `%LOCALAPPDATA%\Serato Companion` (`laptop/orte.py`). Nicht signiert, Windows warnt darum. Auf dem PC des Nutzers noch nicht geprüft. **In allen Anleitungen steht der Installer an erster Stelle** (Wunsch des Nutzers), Python nur im README unter „Selbst bauen“.
- **Kein Cover:** Statt des Platzhalters tanzt auf dem Display ein großer Equalizer (Wunsch des Nutzers), Bewegung wie `.eq` in `web/playlist.html`.
- **Tests:** `python laptop/tests/test_companion.py`, `python tests/test_display.py` (Firmware-Code am PC; `--bilder` erneuert `docs/img/display-*.png`).
- **Noch offen:** Test am Board und mit Handys.
- **Controller:** gemessene Signale in `docs/DDJ-S1-Signale.md`, Mitschnitt mit `tools/midi_mitschnitt.py`, angelernt mit `tools/assistent.py` (Fenster mit Knöpfen, vom Nutzer so gewünscht). Der Streifen der Nadelsuche lässt sich neben laufendem Serato blinken lassen (`B0 0A`/`B1 0A`, Wert 0 bis 10, am Gerät bestätigt); die Warnung am Trackende macht `laptop/trackende.py` (liest Rahmen und Positionsmarke vom Bildschirm; Tests `laptop/tests/test_trackende.py`).
- **Standby-Licht** (`laptop/lauflicht.py`, Klasse `StandbyTastenAn`, vom Nutzer in vielen Runden ausgesucht und am Gerät bestätigt, nicht ohne Wunsch ändern): nach 3 Minuten ohne laufenden Song oder mit `laptop/standby.bat`. Roter Punkt wandert, Hot Cues wandern mit, vier stehende Bögen, PLAY und CUE dauerhaft an (Blinken ausprobiert und verworfen: Serato funkt in den dunklen Momenten dazwischen), die Pfeile am Tempo-Fader zeigen die Laufrichtung, ein Hin und Her dauert 5,6 s, CUE für den Kopfhörer blinkt doppelt so schnell wie Hot Cue 3 (REC MODE, AREA MOVE und FX ON ausprobiert und verworfen). Nie Bilder, die nach laufendem Song aussehen (Ring 1 bis 48, von links gefüllter Streifen).
- **Lichter zurückstellen:** Serato schickt Lichter nur bei Änderungen und sie lassen sich nicht mitlesen. Darum nur Lichter anfassen, die das Programm selbst wiederherstellen kann (Hot Cues aus der Musikdatei, `laptop/hotcues.py`), alle anderen in Ruhe lassen.
- **C.F. REV** blinkt als Lebenszeichen, im Standby genau mit CUE für den Kopfhörer, sonst halb so oft. Der echte Schalter hat Vorrang. Fällt das Programm aus, schaltet `laptop/waechter.py` das Licht aus.
- **Trackende:** Nur die Nadelsuche blinkt. Das Mitblinken der Jogwheels sah für den Nutzer komisch aus und ist standardmäßig aus (`--mit-ring`).
- **VINYL** lässt sich vom PC aus nicht umschalten, nur das Licht. Nicht einbauen, die Anzeige wäre falsch.
- **Neu starten:** `companion.py --ende` beendet geordnet, der Wächter startet es nach etwa 30 Sekunden neu. Nicht hart beenden, sonst bleiben Lichter stehen.

### Offen (2026-12-28)
1. Erledigt am 2026-12-28: Fortschritt und Restzeit in der Textansicht (`SC! <Stelle> <Laenge> <laeuft>` alle zwei Sekunden, dazwischen zählt das Board selbst).
2. Erledigt am 2026-12-28: vier Ansichten auf BOOT, QR-Code und Cover gleich groß (150 Punkte).
3. Erledigt am 2026-12-28: Repository öffentlich, Projektseite, Demo, Schnellstart und GitHub Actions. Geschichte und Bilder geprüft, nichts Persönliches gefunden.
4. **Vorladen der Sammlung** (`--vorladen`, rund 3.500 Songtitel an Deezer und Apple): eingebaut, aus, Entscheidung des Nutzers offen.
5. Am Board noch nie getestet: WLAN, `playlist.local`, Favoriten je Handy, Scannen des schmalen und des weißen QR-Codes.
6. **Cover:** Apple erlaubt Cover aus seiner Suche nur zur Werbung für seinen Store. Hinweis steht in README und Projektseite, Entscheidung des Nutzers offen.
7. Erledigt am 2026-12-28: `test_lauflicht_in_der_pause` scheiterte auf frisch gestarteten Rechnern, weil `_freigeben` im Schritt die Laufzeit des Rechners statt der übergebenen Zeit nahm. Im Betrieb sind beide gleich.
8. **Wiederverbinden** (`Versuche` in `laptop/anzeige.py`, 2026-12-28): Ein belegter Anschluss heißt „wird gerade bespielt“ und zählt nicht als fremdes Board. Fremde Boards: dreimal fragen, dann zehn Minuten lang alle 15 s kurz anklopfen, dann Ruhe. Mit künstlichem Anschluss geprüft, **am Board noch nicht**.
9. **Webtest** (`tests/test_web.js`, 2026-12-30): läuft wieder ohne Fehler, drei Messungen waren älter als die Seite. Läuft seitdem bei jedem Push in GitHub Actions mit (Wunsch des Nutzers); scheitert er, wird nichts veröffentlicht. Ändert sich die Seite, den Test gleich mit anpassen. Er prüft auch, dass die Anzeige im Browser weiterläuft, wenn ihr Speicher wächst (Absturz „detached ArrayBuffer“ mit Zig 0.17.1, behoben 2026-12-30).
10. **Schrift auf dem Display** (geprüft 2026-12-30): eigene Texte des Boards alle in Raleway. Fremde Schriften, auch Kyrillisch und Vietnamesisch, malt weiter der PC (Entscheidung des Nutzers), nicht ins Board einbauen.
11. **Updates des PC-Programms** (Wunsch des Nutzers, 2026-12-30, `laptop/aktualisieren.py`): sucht höchstens einmal am Tag, installiert nur nach Klick im Menü, nie solange Serato läuft. Angeboten wird **jeder Bau**, der alle Prüfungen besteht (Wunsch des Nutzers): GitHub legt dafür selbst ein Release an und behält die letzten zehn. Ein Push erreicht damit auch die installierten Programme. `setup.iss` benennt die alte Fassung um und holt sie bei Fehlern zurück. SHA-256 erkennt nur kaputte Dateien, eine Signatur gibt es noch nicht. Auf dem PC des Nutzers noch nicht geprüft (Virenscanner, Smart App Control).
12. **Mac-Fassung** (Wunsch des Nutzers, 2026-12-30): erste Stufe mit Überwachung, Playlist-Seite und Display. `laptop/menueleiste.py` (Symbol, PyObjC), `laptop/mac.py`, `installer/bauen_mac.sh`, `installer/pruefen_mac.sh`, eigener Ablauf `.github/workflows/mac.yml` mit festem Release `mac`. Controller, Stelle im Song und Restzeit fehlen; schöner wäre alles (Wunsch), braucht aber einen Mac mit Serato und DDJ-S1 zum Testen. **Der Nutzer hat keinen Mac** (2026-12-30): Die Mac-Fassung bleibt ein Versuch, den Controller dort nicht blind einbauen. Ort der Serato-Datenbank nur aus fremden Quellen. Noch nie auf einem echten Mac mit Serato geprüft. Gemeinsame Dateien in `laptop/` ändern heißt auch: Windows-Update für alle.
- Ausprobieren ohne Board: `laptop/simulator.bat`

### Wünsche des Nutzers
- Die Webseite heißt **Playlist** (Titel „Live DJ Set“), nie „Gästeseite“ oder „Gästeliste“.
- Commits immer gleich auf GitHub hochladen, ohne Nachfrage.
- Auf dem Display QR-Code oder Albumcover, Titel und Interpret, Adresse klein. Der Text darf beim Wechsel nicht springen.
- Cover nur vom Album, nie aus den Musikdateien (oft falsch), keine Fotos der Interpreten und keine Sampler („Best of 2017“). **Im Zweifel lieber kein Cover** (`sampler`, `suche` in `songinfo.py`).
- Der QR-Code verbindet mit dem WLAN des Boards, dort öffnet sich die Playlist.
- **Möglichst wenig auf dem PC, möglichst viel auf dem Board:** Der PC soll Musik spielen. Neue Aufgaben gehören aufs Board, wenn es geht. Gemessen am 2026-12-27: 0,04 % eines Kerns, rund 30 ms je neuem Song.
- Kein Ausblenden einzelner Songs. Titel mit dem Original im Internet abgleichen (eigene Kommentare entfernen), bei Unsicherheit den besten Treffer nehmen. Cover im Menü der Seite abschaltbar.
- **Titelerkennung:** Am 2026-12-28 an allen 506 Songs einer großen Bachata-Playlist des Nutzers geprüft (Deezer und Apple zusammen etwa 485 gefunden). Nicht gefundene Songs und DJ-Remixe müssen trotzdem richtig dastehen: `zerlegen` trennt Interpret, Titel und Remixer nach dem, was in Serato steht. Steht der Remixer auch beim Interpreten („Usher, DJ Soltrix“), wird das Original nur mit dem eigentlichen Interpreten gesucht; ein genannter Remixer, den der Treffer nicht kennt, heißt immer: kein Cover. Video-Hinweise („Official Music Video“, „Visualizer“) nimmt `ohne_video` überall heraus, ein fehlender Interpret kommt aus dem Titel, notfalls der Remixer (Wünsche des Nutzers). Vor Änderungen an `songinfo.py` genauso alt gegen neu vergleichen, es darf nichts verloren gehen.
- **Fremde Schriften:** Stehen in der Musikdatei nur noch Fragezeichen (Hebräisch), nimmt `verlauf.namen` den Dateinamen. Im Browser gehen alle Schriften, auch von rechts nach links. Das Display kennt selbst nur lateinische Zeichen. Zeilen in anderen Schriften malt der PC mit Windows-Schriften (`laptop/schrift.py`) und schickt sie als Bild (`TXT`, `strips.h`), im Browser malt sie `web/playlist-view.js`; beide Regeln gleich halten. Fehlt das Bild, steht dort „Unbekannter Titel“.
- **Seite am PC** (Wunsch des Nutzers, 2026-12-28): läuft immer mit, auch mit Board. Der PC hängt nur per USB am Board und bleibt im Heimnetz, sonst findet er keine Titel und Cover. Board und PC liefern dieselbe `playlist.html` aus.
- **Remixe** (Fehler vom 2026-12-28): Nennt Serato einen Remix, den Deezer und Apple nicht haben, bleiben Zusatz und Remixer stehen („Crash (DJ Soltrix Bachata Remix)“, „Usher, DJ Soltrix“), aber ohne Cover: Das vom Original wäre falsch. Nie den Remix von jemand anderem nehmen (`fassung`, `fremder_remix` in `songinfo.py`). SoundCloud, Beatport und Tidal verlangen für die Suche einen Zugangsschlüssel, der nicht in ein öffentliches Repository darf.
- Nur gespielte Songs, keine angespielten und keine vorab ausgewählten (Regel in `liste.py`).
- **Farben von Serato** (abgelesen: `#111111`, `#222222`, `#1D1D1D`, `#444444`), Akzent **Weiß** statt Blau (im hellen Modus Schwarz), Schrift Raleway und Aufbau wie bei den anderen Projekten.

## Regeln nur für dieses Projekt
- Das Repository ist **öffentlich**, jeder Push ist sofort für alle sichtbar. Vor jedem Commit auf persönliche Daten achten. Nur erfundene Songs und selbst gemalte Cover zeigen.
- Kein Produkt von Serato, Pioneer DJ oder AlphaTheta: Der Hinweis bleibt oben in README und Projektseite, keine Logos dieser Firmen.
- **Drei Sprachen, nur in diesem Projekt** (Wunsch des Nutzers, „Easter Egg“, keine Regel für die anderen): Projektseite, Demo, Playlist-Seite, Display, Kurzanleitung (`docs/Guia-rapida.pdf`) und `README.es.md` gibt es auch auf Spanisch. Jede inhaltliche Änderung in allen drei Sprachen. Nur das Fenster der Browser-Installation ist bei Spanisch englisch.
- **Fußzeile der Playlist-Seite:** „© Christian Holz · Software unter MIT-Lizenz“ (Wunsch des Nutzers), Aussehen wie bei den anderen Projekten.
- **E-Mail mit Favoriten:** Die Mail-App des Nutzers verschluckt Umbrüche und entschlüsselt Links doppelt (Bild vom 2026-12-28). Darum Trennlinien ohne Lücke, keine `&` und `%`, Links mit Bindestrichen (`mailtext` in `web/playlist.html`).
- **Startbildschirm** (Wunsch des Nutzers): Menü der Playlist-Seite. Überschrift, Adresse und WLAN-Hinweis stehen immer da, darunter Android, iPhone, Computer in dieser Reihenfolge, jedes einzeln aufklappbar und anfangs zu. Von selbst installieren geht ohne https nicht. Kein Vollbild-Modus, dort scheitert auf dem iPhone das Speichern der Favoriten.
- **Display auf der Playlist-Seite** (Wunsch des Nutzers, 2026-12-28): Überall dieselbe Seite: Board, PC-Programm, Demo, Simulation. Eingeklappter Bereich „Display“ über den Favoriten mit dem gemalten Board und laufendem Display, bedient nur über die gemalten Tasten, keine Extra-Knöpfe. (Vorher als Easter Egg über der Seite zum Hochscrollen, vom Nutzer ersetzt.) Es rechnet im Browser (`web/board.js` erzeugt aus `board.css` und `playlist-view.js`, dazu `web/display.wasm` aus `emu/`) und lädt erst beim Aufklappen. Gäste ändern damit nur ihr eigenes Bild, nie das echte Display. `web/display.wasm` baut GitHub bei jedem Push frisch für alle Pakete (`tools/build_wasm.sh`). Nach Änderungen am Zeichencode die Fassung im Repository nachziehen: `demo/display.wasm` von der Projektseite holen, dann `python tools/make_assets.py`.
- **Nichts springt** (Wunsch des Nutzers): Cover aus- und einblenden und der Sprachwechsel ändern keine Höhe. Texte, die umbrechen können, in `STAPEL` eintragen und in allen Sprachen etwa gleich lang schreiben.
- **Hintergrund im Seitenmenü** heißt Automatisch, Hell, Grau, Dunkel (Light, Gray, Dark; Claro, Gris, Oscuro), nicht Weiß und Schwarz (Wunsch des Nutzers).
- **Bilder der Seite** für README und Projektseite nach sichtbaren Änderungen erneuern: `python tools/make_page_images.py` (braucht nur Chrome).
- **Zeilen** (Wunsch des Nutzers, 2026-12-28): Webseite wie Display: Titel immer in einer Zeile, Interpret in höchstens zwei, was nicht passt, läuft durch (`laufen`). In Verlauf und Favoriten beide in einer Zeile mit „…“, sie laufen erst beim Zeigen mit der Maus oder Antippen durch (`zeigen`). Fett ist nur der laufende Titel (Feld, Vollbild, schmale Leiste), in den Listen nicht.
- **Zwei Spalten im Querformat** (Wunsch des Nutzers, 2026-12-28; ab 1000 Punkten Breite, quer ab 700): links laufender Song, Display und Favoriten (nach jedem Laden eingeklappt, der Verlauf offen, nichts davon wird gemerkt), rechts nur der Verlauf, beide gleich breit. Beide Spalten rollen für sich, der laufende Song bleibt links oben stehen.
- **Gleiche Abstände** (Wunsch des Nutzers, 2026-12-28): Im Feld des laufenden Songs ist der sichtbare Abstand zwischen Equalizer, Titel, Interpret und Logos überall gleich (`--g`), das Cover ist so hoch wie die drei Zeilen. Zwischen Display, Favoriten und Verlauf ebenfalls gleich. Bei Änderungen nachmessen, nicht schätzen.
- **Keine Verbindung** (Wunsch des Nutzers, 2026-12-28): Nach zwei Fehlversuchen steht im Feld des laufenden Songs der Platzhalter „Lorem Ipsum“ mit stehendem Equalizer, der letzte Song rutscht in den Verlauf. Im Vollbild steht dazu eine leere, graue Fortschrittsleiste mit 0:00 auf beiden Seiten. Der Hinweis „Keine Verbindung“ steht links darunter, nicht über dem Verlauf.
- **Seite ohne Serato** (Wunsch des Nutzers, 2026-12-28): `http://127.0.0.1:8322/` ist sein Lesezeichen und muss immer gehen. Solange Serato zu ist, liefert der Wächter sie aus (`playlist_lokal.Ruheseite`, „Wartet auf eine Verbindung zu Serato DJ Pro …“, letzte Playlist aus `letzte.json` im Datenordner). Beim Start gibt er den Anschluss frei, bevor das Programm startet. Anschluss nie ändern.
- **Scrollleisten der Spalten** haben immer ihren Platz (`scrollbar-gutter: stable`), sonst rutscht der laufende Song beim Aufklappen (Wunsch des Nutzers, 2026-12-28).
- **Größe** (Wünsche des Nutzers, 2026-12-28): Im Querformat ist alles kompakter als am Handy. Im Menü ☰ gibt es einen Zoom von 70 bis 150 % je Gerät, nur an PC und Tablet, nicht am Handy (kurze Bildschirmseite unter 600; `--z` am `body`, das Vollbild bleibt gleich).
- **Vollbild ohne Cover** (Wunsch des Nutzers, 2026-12-28): Sind Cover im Menü ausgeblendet, steht links an deren Stelle ein großer Equalizer mit sechs Balken (neun waren ihm zu viel) (`.ohnebild`), keiner über dem Titel. Nur im Querformat, hochkant bleibt der kleine über dem Titel.
- **Symbol im Browser-Tab** (Wunsch des Nutzers, 2026-12-28): wie neben der Uhr grau mit Pausezeichen, solange Serato oder die Verbindung fehlt (`tabbild()`). Am PC fragt die Seite dafür auch im Hintergrund nach.
- **Leiste am Handy** (Wunsch des Nutzers, 2026-12-28): Ist das Feld des laufenden Songs hinausgerollt, bleibt er als schmale Leiste unter der Kopfzeile stehen (`#mini`): tanzender Equalizer, Titel, Interpret, kein Cover, Antippen führt nach oben. Im Querformat gibt es sie nicht.
- **Blinken am Songende** (Wunsch des Nutzers, 2026-12-28): auf allen Seiten, auch bei Gästen, ohne eigenen Schalter (vom Nutzer aus dem Menü entfernt). Sekunden aus der Trackende-Warnung am PC (`laufend.warnung`, 0 = aus, fehlt = 20). Weich im Takt der Nadelsuche, es blinkt nur der Balken; Zeiten, Titel und Cover bleiben ruhig. Dafür fragt die Seite `api/stelle` alle 10 s, kurz vor dem Ende alle 2 s.
- **Vollbild** (Wunsch des Nutzers, 2026-12-28): Symbol unten rechts im Feld des laufenden Songs (dort steht seit 2026-12-28 kein „Läuft gerade“ mehr, nur der Equalizer), auf einer Höhe mit den Anbietern. Für einen zweiten Bildschirm: nur Cover, Titel, Interpret, Fortschritt und Restzeit, ohne Song der stumme Lautsprecher. Alles steht mittig und kommt ohne Worte aus (nur der Equalizer, kein „Läuft gerade“, auch nicht reihum in drei Sprachen), die sichtbaren Abstände zwischen Equalizer, Titel, Interpret und Leiste sind gleich, Hintergrund wie auf der Seite gewählt. Schrift immer gleich groß und einzeilig, zu lange Zeilen laufen durch wie auf dem Display (`laufen`), nie verkleinern. Am PC kommt das Cover scharf mit 1400 Punkten (`Songinfo.grossbild`, `cover/<Kennung>-gross.jpg`, angekündigt mit `gross` in der Liste, nur die letzten zwei im Arbeitsspeicher, nie auf der Festplatte), das Board hat nur die kleinen. Das iPhone kann es nicht, dort fehlt das Symbol. Nicht zu verwechseln mit dem Vollbild des Startbildschirms.
- **Playlist-Seite:** Anbieter in der Reihenfolge Spotify, Deezer, Apple Music, YouTube Music, Amazon Music (mit dem Logo von YouTube, der Link führt zu YouTube Music). Logos grau, beim Überfahren in ihrer Farbe, ohne Kreis dahinter. Favoriten löschen über die Mülltonne neben dem Pfeil, nur bei aufgeklappten Favoriten zu sehen, Rückfrage als rote Tonne mit Fragezeichen ohne Text. Browser-Symbol und Symbol neben der Uhr ohne Hintergrund (Wünsche des Nutzers, 2026-12-28).
- `STARTAUFTRAG.md` gehört nicht auf die Projektseite (Wunsch des Nutzers).
- **`playlist.local` ohne Nummerierung:** Jedes Board öffnet sein eigenes WLAN, darin gibt es nie ein zweites. `names.*` aus dem gemeinsamen Standard ist hier darum nicht nötig.
- Ändern sich Bedienung oder Optionen: `web/project.html`, `docs/schnellstart/` (danach `node tools/make_schnellstart.js`) und alle drei README anpassen. Bilder: `python tests/test_display.py --bilder`, `node tests/test_web.js site --doku`, `python tools/make_board_images.py`.
- Der Schlüssel für die Serato-Remote-Verbindung kommt **nicht** ins Repository.
- Persönliche Serato-Daten (Verlauf, Datenbank) nie einchecken, Tests mit künstlichen Daten.
- `_Serato_` immer nur lesen, nie verändern. Ausnahme sind Mappings, und die nur mit Zustimmung und Sicherung.
- Die Playlist-Seite kann nichts steuern. Steuern geht nur mit PIN.
- Nichts darf Serato beim Auflegen stören: Fällt das Programm aus, muss Serato normal weiterlaufen.

## Gemeinsamer Standard (gilt für alle meine ESP-Projekte)

### Hardware: LILYGO T-Display-S3
- ESP32-S3R8, 16 MB Flash, 8 MB PSRAM, 1,9"-LCD ST7789 mit 320×170 Pixeln am 8-Bit-Parallelbus. **Nicht** die AMOLED-, Pro- oder Long-Version.
- Pins:

| Funktion | GPIO |
|---|---|
| Daten D0 bis D7 | 39, 40, 41, 42, 45, 46, 47, 48 |
| WR / RD / DC / CS / RST | 8 / 9 / 7 / 6 / 5 |
| Hintergrundlicht | 38 |
| Display-Strom | 15, muss vor dem Start des Displays HIGH sein |
| Tasten | BOOT = 0, KEY = 14 |
| Akku-Messung | 4 |
| Touch (nur Touch-Version) | SDA 18, SCL 17, INT 16, RST 21 |

- Panel: Breite 170, Offset 35, Farben invertiert, Bustakt 20 MHz. Touch höchstens als Zugabe, alles muss mit den zwei Tasten gehen.

### Meine vorhandenen Projekte als Vorbild
Alle sind öffentlich. Bitte zuerst ansehen und bewährten Code aus den MIT-Projekten übernehmen, statt ihn neu zu erfinden:

| Repository | Was dort abzuschauen ist |
|---|---|
| `H0LZH0LZ/esp32-DigitalRain-Matrix` (MIT) | Schlankster Aufbau: Zeichencode ohne Hardware-Abhängigkeit, derselbe Code als WebAssembly (`emu/`, `tools/build_web.sh`), WLAN mit bis zu 8 Netzen (`FormulaRain/net.*`), Weboberfläche (`web/`, `FormulaRain/web.*`), Demo mit nachgebildeter Schnittstelle (`web/mock-api.js`), LovyanGFX-Konfiguration (`FormulaRain/board.h`, `lgfx_config.h`). Noch nicht am Board getestet. |
| `H0LZH0LZ/esp32-mini-cpu` (MIT) | GitHub Actions für Bau und Veröffentlichung (`.github/workflows/web-flasher.yml`), ESP Web Tools auf Deutsch (`tools/ewt-de/`, `web/ewt/`), Projektseite, Regeln in `CLAUDE.md` |
| `H0LZH0LZ/esp32-textdisplay` | Uhrzeit, Segmentschrift, Demo |
| `H0LZH0LZ/esp32-air-traffic-monitor` (**CC BY-NC-SA 4.0**) | Läuft auf dem Board. Vorbild für Aussehen, Bedienung, Weboberfläche und Projektseite, Protokoll, HTTPS mit Zertifikatsprüfung. **Nur ansehen, keinen Code kopieren:** Er baut auf FlightScnr auf und steht unter dessen Lizenz, die sich nicht mit MIT verträgt. |

Das neue Projekt bleibt trotzdem **eigenständig**: Übernommener Code wird hineinkopiert, es gibt keine Abhängigkeit von einem anderen Repository.

### Firmware
- PlatformIO mit Arduino, feste Versionen. Bewährt sind `espressif32@6.9.0` mit Board `lilygo-t-display-s3` und LovyanGFX 1.3.1.
- Zeichencode vom Rest trennen: Er schreibt in einen RGB565-Bildspeicher (320×170) und kennt weder WLAN noch Arduino. So laufen Board, PC-Tests und Browser-Demo mit demselben Code.
- Netzwerk und Zeichnen dürfen sich nicht blockieren, die Animation muss auch während einer Abfrage flüssig bleiben.
- Schriften mit Umlauten und geglätteten Kanten, nur mit freier Lizenz (z. B. SIL OFL).
- Einstellungen dauerhaft speichern (NVS). Keine Zugangsdaten im Quelltext.
- HTTPS-Zertifikate prüfen, nicht mit `setInsecure()` umgehen.

### Weboberfläche am Gerät
- Ohne bekanntes WLAN öffnet das Gerät ein Setup-WLAN mit Einrichtungsseite unter `http://192.168.4.1`. Bis zu 8 Netze speichern, das stärkste nehmen, Suche nach Netzen in Reichweite, optionales Passwort fürs Setup-WLAN.
- Im Heimnetz erreichbar unter einem Namen mit `.local`.
- Live-Bild des Displays, Status, Einstellungen (wirken sofort und werden gespeichert), Protokoll, Zurücksetzen.
- Zugangsdaten werden nie wieder angezeigt. Für Handys optimiert, Tippflächen mindestens 44 px.

### Projektseite (GitHub Pages)
- Adresse `https://h0lzh0lz.github.io/<repository>/`, gleicher Aufbau und gleiches Aussehen wie meine anderen Projektseiten (Code aus `esp32-mini-cpu`): Kopfleiste, Seitenmenü mit Sprache und Darstellung, aufklappbare Abschnitte, Kacheln, hell/dunkel/automatisch, Schrift Raleway.
- Abschnitte: Projekt, Links & Dokumente, Überblick, Hardware, Installation, Bedienung, Technik, Fehlersuche, Herkunft und Lizenzen.
- **Links & Dokumente** in fester Reihenfolge: Demo, GitHub, Schnellstart (PDF), „Installieren“ (Im Browser, Arduino IDE, PlatformIO), „Vorbilder und Quellen“. Die Demo steht nur dort als Kachel, kein eigener Knopf.
- **Schnellstart:** zweiseitige PDFs `docs/Schnellstart.pdf` und `docs/Quick-start.pdf`, Quelle `docs/schnellstart/`, Schrift Raleway. Ändern sich Bedienung oder Einstellungen: Texte dort anpassen und `node tools/make_schnellstart.js` laufen lassen.
- **Querformat ist Standard** (Wunsch des Nutzers): Grundeinstellung, Demo, Bilder und Anleitungen zeigen das Display quer, USB-Buchse rechts, KEY oben, BOOT unten.
- **Board in Demo und README:** Die Demo bekommt es über `web/board.css` (nur dort, nicht in der Firmware). README-Bilder liegen mit Board in `docs/readme/`: Bild in `docs/img/` ändern, dann `python3 tools/make_board_images.py`.
- **Menü der Einstellungsseite in allen Projekten gleich** (Wunsch des Nutzers, nur die Oszi-Uhr darf abweichen): Sprache, Darstellung, dann „Abschnitte“ mit dem Eigenen des Projekts, danach WLAN, Status, Protokoll, Zurücksetzen, zuletzt „Hilfe“ mit dem Link zur Projektseite.
- **WLAN in allen Projekten gleich:** bis zu 8 Netze, das stärkste zuerst; ist keins erreichbar, öffnet sich das Setup-WLAN von selbst (Passwort einstellbar, das Display zeigt es). Kein Neustart nach Änderungen.
- **Mehrere Boards im selben Netz nummerieren sich** (Wunsch des Nutzers). `names.h/.cpp` ist in allen Projekten dieselbe Datei: `<Name>-1.local`, `-2.local` …, auf `<Name>.local` hört das erste. Änderungen daran in alle Projekte übernehmen; der Test liegt in `esp32-DigitalRain-Matrix/tests/names/`.
- **Board zeichnen:** T-Display-S3 wie auf den Produktfotos: Platine schwarz, blau ist nur der Streifen am Display. Die Zeichnung steckt als SVG in `docs/schnellstart/*.html` und als CSS-Hintergrund der Anzeige auf der Projektseite, von dort kopieren.
- **Tasten am gezeichneten Board** (Wunsch des Nutzers): Auf Projektseite und Demo bedient man BOOT und KEY direkt am gemalten Board, darunter stehen nur zwei Textzeilen und keine Knöpfe. Das macht `tasten.js`, in allen Projekten dieselbe Datei; Änderungen in alle übernehmen. Auf dem Gerät selbst bleiben die Knöpfe, dort ist kein Board gezeichnet.
- **Schnellstart ohne Installationswege:** Schritt 1 verweist nur auf die Links der Projektseite.
- **Links**, die von der Seite wegführen, öffnen einen neuen Tab, Sprünge innerhalb der Seite nicht.
- **Drei Lademöglichkeiten** immer anbieten, in README und Projektseite: im Browser, Arduino IDE, PlatformIO.
- Das ZIP für die Arduino IDE baut `tools/make_arduino.py`. Der Code muss mit Arduino-Core 3.3.x **und** mit dem Core von PlatformIO laufen; GitHub Actions prüft beides.
- **Installation im Browser** mit ESP Web Tools. Bootloader, Partitionen, boot_app0 und Firmware getrennt schreiben (0x0, 0x8000, 0xE000, 0x10000), damit gespeicherte Einstellungen bei einem Update erhalten bleiben.

### Demo-Seite
- Unter `/demo/`: die echte Einstellungsseite des Geräts mit simuliertem Display und den Tasten BOOT und KEY, ohne Board nutzbar.
- Das Display läuft als WebAssembly aus dem unveränderten Zeichencode der Firmware (Zig: `pip install ziglang`, Ziel `wasm32-wasi`).

### Zwei Sprachen
- Deutsch und Englisch für Projektseite, Demo, Weboberfläche, Display-Texte und README (`README.md` und `README.en.md`, gegenseitig verlinkt).
- Umschaltbar im Menü, `?lang=de` und `?lang=en` in der Adresse erzwingen die Sprache. Jede inhaltliche Änderung in beiden Sprachen.
- Code-Kommentare und Commit-Texte auf Deutsch.

### Automatischer Bau und Tests
- GitHub Actions baut bei jedem Push auf `main` Firmware, Demo und Projektseite und veröffentlicht sie.
- Tests am PC ohne Hardware. Vorschaubilder und ein GIF für die README aus dem echten Zeichencode erzeugen.
- Die Webseiten in Chromium prüfen: Handy und Desktop, hell und dunkel, beide Sprachen, keine JavaScript-Fehler.

### Zusammenarbeit
- **Nach jedem Commit gleich nach GitHub pushen**, ohne nachzufragen (Wunsch des Nutzers vom 2026-12-27). Vorher prüfen, dass keine persönlichen Serato-Daten dabei sind.
- Antworte auf Deutsch und eher knapp.
- Kleine Schritte: nach jedem lauffähigen Stand committen und mir ein Bild oder die Demo zeigen.
- Ich teste selbst am Board. Schreibe **nie** „am Gerät getestet“, bevor ich es bestätigt habe.
- Dieser Standard kommt in die `CLAUDE.md` des Repositorys, damit er auch in späteren Sitzungen gilt.
- Lizenz MIT, sofern übernommener Code nichts anderes verlangt. Abschnitt „Herkunft und Lizenzen“ mit allen Vorbildern, Bibliotheken, Schriften und Datenquellen.
- Kleine Entscheidungen triffst du selbst und nennst sie kurz. Frage nur, wenn es ohne mich nicht weitergeht.


## Version (gilt für alle ESP-Projekte)
- **Vorne:** `0` = noch nie am Board getestet. Nach dem Test `1` = eigenes Projekt oder `2` = baut auf einem fremden Projekt auf. Umstellen nur, wenn der Nutzer den Test bestätigt hat, die beiden anderen Stellen bleiben dabei. Die Zahl fällt nie zurück, auch wenn später Ungetestetes dazukommt. **Dieses Projekt: `0`, nach dem Test `1`** (eigenes Projekt).
- **Mitte:** größere Änderung, also etwas Neues, das man bemerkt (neuer Stil, neue Ansicht, neue Einstellung). Dafür in der Grundversion `FIRMWARE_VERSION` in `playlist_display/config.h` die mittlere Stelle um eins erhöhen und die letzte auf `0` setzen. Mehrere Neuerungen, die zusammen hochgeladen werden, zählen einmal.
- **Hinten:** kleinere Änderung (Fehler, Aussehen, Texte). `tools/version.py` zählt sie mit jedem Commit an Code oder Webseite selbst hoch. **Nicht von Hand erhöhen.**
- Im Zweifel ist es eine kleinere Änderung.
- **Nummer sichtbar** (Wunsch des Nutzers): Jede Firmware zeigt ihre Nummer an, auf der Webseite des Geräts unter „Status“ und auf dem Display in der WLAN-Info oder beim Einschalten. Immer `FIRMWARE_VERSION` benutzen, nie eine Zahl von Hand eintragen.
- Commits des automatischen Baus enthalten „neu gebaut“ und zählen nicht. Diese Worte sonst in keiner Commit-Nachricht verwenden.
