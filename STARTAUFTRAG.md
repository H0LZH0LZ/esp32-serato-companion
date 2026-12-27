# Startauftrag: esp32-serato-companion

Ein Begleiter für **Serato DJ Pro**. Ein Programm auf dem Laptop holt Daten aus Serato und zeigt sie im Browser (Handy, Tablet, Fernseher) und auf einem ESP32-Display.

## Ausgangslage
- Controller: Pioneer DDJ-S1. Software: Serato DJ Pro, laut Programmdatei **5.2.0.646** (der Nutzer nannte 5.0.2).
- Betriebssystem: Windows (vom Nutzer bestätigt). Der DDJ-S1 hängt an diesem PC.
- Auslöser: Die Positionsanzeige an der Nadelsuche blinkt am Trackende nicht mehr. Der Nutzer erinnert sich, dass es nach einem Update von Serato DJ Pro verschwand.
- Vom Nutzer geprüft: „Am Ende des Tracks warnen“ ist an, „Needle Search während Wiedergabe sperren“ ist aus, das Jogwheel in der Software blinkt. Die Anzeige am Controller zeigt den Fortschritt, blinkt aber nicht.

## Ziele in dieser Reihenfolge
1. **Gästeliste:** laufender und vergangene Songs als Webseite mit QR-Code, danach auf dem ESP.
   - Gäste sehen nur die Liste, die Steuerung ist davon getrennt.
   - Nur wirklich gespielte Songs zeigen, nicht den nächsten geladenen.
   - Titel mit dem Original im Internet abgleichen, Cover zeigen. (Ausblenden einzelner Titel ist gestrichen.)
2. **Anzeige für den DJ:** beide Decks mit Titel, Fortschritt und Restzeit. In den letzten 20 Sekunden blinkt das Deck rot.
3. **Steuern vom Tablet oder Handy:** Cues, Loops, Sampler, Effekte, Laden. Nur mit PIN.
4. **ESP32 (T-Display-S3):** zeigt Liste und Warnung, meldet sich später per USB als MIDI-Gerät für die Steuerung.

Das Laptop-Programm ist in allen Schritten dasselbe und wächst mit.

## Nächster Schritt
Firmware aufspielen, dann QR-Code und Playlist mit echten Handys prüfen.
**Seratos Daten nie einchecken**, sie enthalten Titel, Pfade und den Benutzernamen. Für Tests künstliche Daten erzeugen.

## Was wir wissen

### Verlauf (für Ziel 1), am PC des Nutzers geprüft
- `History\Sessions` gibt es nicht mehr. Der Verlauf steht in `%LOCALAPPDATA%\Serato\Library\master.sqlite` (SQLite mit WAL), Tabellen `history_entry` und `history_session`. Der Ordner `_Serato_` liegt im Musikordner des Nutzers (nicht unter `%USERPROFILE%`), ein zweiter auf `D:`.
- Die Abfragen aus `serato-connect` 1.4.6 (`historyParserV4`) passen zu dieser Datenbank. Das Paket selbst lief nicht (kein Node.js auf dem PC).
- Ein Eintrag entsteht **beim Laden**, mit `played = 0` und der Ladezeit als `start_time`. Später wird `played = 1`, `start_time` bleibt die Ladezeit. `end_time` kommt, wenn der Song das Deck verlässt.
- `played` wird etwa eine Sekunde nach dem Druck auf PLAY gesetzt (einmal genau gemessen, MIDI und Verlauf gleichzeitig mitgeschrieben). Ein früherer Fall kam deutlich später, die Ursache ist ungeklärt.
- `played` heißt nicht „lief für die Gäste“: Auch Vorgehörtes wird markiert. Von 421 Songs lagen 86 unter einer Minute auf dem Deck, 317 über drei Minuten, dazwischen fast nichts. Daher die Grenze von 60 Sekunden.
- `length_sec` ist oft leer, `length_ms` war bei allen geprüften Einträgen gefüllt.
- Neues steht zuerst nur in `master.sqlite-wal`, und der Zeitstempel der Dateien hinkt nach. Darum vergleicht `verlauf.py` den Inhalt.

### Serato-Remote-Verbindung (für Ziel 2)
Die iPad-App „Serato Remote“ ist eingestellt, laut Support zuletzt unterstützt mit Serato 3.1.3. Aus dem Code von `serato-connect` gelesen, **selbst noch nicht getestet**:
- Das Gerät meldet per mDNS den Dienst `_SeratoIOSRemote._tcp`. **Serato verbindet sich von selbst**, meist mit zwei TCP-Verbindungen.
- OSC-Nachrichten über TCP, jede endet mit einer festen Folge von 16 Bytes.
- Serato schickt eine Prüfaufgabe (`/StreamMgmt/Authorize/Request`). Die Antwort braucht einen festen Schlüssel, dann folgen `Pair` und die Anmeldung der gewünschten Daten.
- Je Deck: Position in Sekunden, Abspielgeschwindigkeit (0 = steht), BPM, Titel, Interpret, Dateipfad, Loop. Dazu Fader und Crossfader.
- **Die Tracklänge fehlt.** Sie steht in der Serato-Datenbank (`database V2`) auf dem Laptop. Restzeit geht deshalb nicht allein mit dem ESP.
- Der Autor hat mit Serato 3.3.5.29 geprüft. Das Projekt `serato-listener` nennt 5.0.0.1251 (nur aus einem Suchauszug bekannt).
- Unter Windows braucht Serato eventuell Apples Bonjour.
- **Schlüssel:** Er stammt aus dem Serato-Programm und ist nicht offiziell freigegeben. Nicht in dieses Repository schreiben. Vor einer Veröffentlichung die rechtliche Seite klären.
- Die Schnittstelle ist nicht offiziell, ein Update kann sie abschalten.

### MIDI-Mapping (für Ziel 3)
- Serato nimmt zusätzliche MIDI-Geräte über eigene Mappings an. Der DDJ-S1 bleibt angeschlossen, er schaltet Serato frei.
- Mappings liegen als XML unter `_Serato_/MIDI/Xml`. Serato kann darüber auch senden: Block `<userio event="output">`, von Hand eingetragen. Belegt sind Cue-Farben, Aufnahme und Panels.
- Serato veröffentlicht keine Liste der Funktionen. Für Position, Restzeit oder Trackende wurde kein Befehl gefunden. 2019 bekam jemand für ein ähnliches Display keine Daten heraus.
- Grenzen: nur was Serato zuordnen lässt; Scratchen über WLAN ist nicht sinnvoll; die Titelliste der Bibliothek kommt nicht über MIDI.

- Auf dem PC des Nutzers liegt nur eine eigene Belegung, `MIDI\Xml\AUTO_SAVE.xml` von 2020 (Serato 2.4.1): neun Einträge für Loop-Slots, Effekte und „Laden rückgängig“, mit Rückmeldung für LEDs (`event="output"`). Nichts zu Position, Restzeit oder Trackende. Ein Gerätename steht nicht darin.
- Die eingebaute Belegung des DDJ-S1 steckt in Seratos gepackten Programmdateien und wurde nicht geöffnet.

### Blinken am DDJ-S1 selbst
- Video des Nutzers vom 2026-12-27: Am Trackende leuchtet der Streifen voll und durchgehend rot, er blinkt nicht.
- Im Serato-Forum beschreiben zwei Nutzer (2014/2015) genau das: In ITCH blinkte der Streifen bei 20 Sekunden, in Serato DJ nicht.
- Laut Handbuch hat das Gerät eine zehnstufige Positionsanzeige. Pioneers Liste der MIDI-Befehle war nicht mehr abrufbar (`faq.pioneerdj.com` gibt es nicht mehr).
- `tools/ddj-s1-led-test.html` sucht den Befehl durch Eingrenzen (Chrome oder Edge, Serato vorher schließen). Geprüft nur mit simuliertem Controller, **nicht am echten DDJ-S1**.
- **Nachrüsten ist möglich (2026-12-27 am Gerät geprüft):** `B0 0A` (links) und `B1 0A` (rechts) mit Wert 0 bis 10 setzen den Streifen, und er blinkt auch, während Serato spielt. Alle Messungen: `docs/DDJ-S1-Signale.md`.
- **Restzeit gelöst (Idee des Nutzers):** Der Rahmen des Jogwheels blitzt in Serato ab 20 s vor dem Ende weiß auf (je etwa 0,2 s, zum Schluss schneller, gemessen). `laptop/trackende.py` liest ihn vom Bildschirm und lässt den Streifen folgen; die Positionsmarke auf der kleinen Wellenform dient als Gegenprobe (Abweichung unter 0,5 s).

## Wie Gäste auf die Liste kommen
| Weg | Vorteil | Nachteil |
|---|---|---|
| ESP öffnet ein WLAN | geht ohne Internet | nur wenige gleichzeitig, Gäste müssen das WLAN wechseln |
| WLAN vor Ort | mehr Gäste | manche Gästenetze sperren Verbindungen untereinander |
| Seite im Internet | am bequemsten | Laptop braucht Internet |

Vorschlag: Internet für Partys, WLAN für zu Hause. Noch nicht entschieden, auch der Anbieter nicht.

## Offene Fragen an den Nutzer
1. Gibt es beim Auflegen WLAN oder Internet?

## Umgebung
Die Cloud-Umgebung „DDJ-S1“ gibt Serato, Pioneer, das Handbuch und Mixxx frei, aber **nicht** die Adressen für PlatformIO. Für die Firmware kommen `api.registry.platformio.org`, `dl.registry.platformio.org`, `espressif.github.io` und `downloads.arduino.cc` dazu.
`support.serato.com`, `support.alphatheta.com` und das Mixxx-Forum lehnen automatische Abrufe selbst ab.

## Quellen
- Fehlendes Blinken: https://serato.com/forum/discussion/1443853
- Eigene Ausgaben im Mapping: https://serato.com/forum/discussion/1562396 und https://serato.com/forum/discussion/1711007
- Handbuch DDJ-S1: https://www.manualsdir.com/manuals/486663/pioneer-ddj-s1.html
- `serato-connect` (MIT): https://github.com/chrisle/serato-connect
- `serato-listener`: https://github.com/mookiejones/serato-listener (Lizenz nicht geprüft)
- Serato Remote: https://support.serato.com/hc/en-us/articles/203080610-Connecting-Serato-Remote-with-Serato-DJ-Pro
