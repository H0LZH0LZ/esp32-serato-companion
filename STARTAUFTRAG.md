# Startauftrag: esp32-serato-companion

Ein Begleiter für **Serato DJ Pro**. Ein Programm auf dem Laptop holt Daten aus Serato und zeigt sie im Browser (Handy, Tablet, Fernseher) und auf einem ESP32-Display.

## Ausgangslage
- Controller: Pioneer DDJ-S1. Software: Serato DJ Pro **5.0.2**, das ist gesetzt.
- Betriebssystem vermutlich Windows (Mauszeiger auf einem Foto), **vom Nutzer noch nicht bestätigt**.
- Auslöser: Die Positionsanzeige an der Nadelsuche blinkt am Trackende nicht mehr. Der Nutzer erinnert sich, dass es nach einem Update von Serato DJ Pro verschwand.
- Vom Nutzer geprüft: „Am Ende des Tracks warnen“ ist an, „Needle Search während Wiedergabe sperren“ ist aus, das Jogwheel in der Software blinkt. Die Anzeige am Controller zeigt den Fortschritt, blinkt aber nicht.

## Ziele in dieser Reihenfolge
1. **Gästeliste:** laufender und vergangene Songs als Webseite mit QR-Code, danach auf dem ESP.
   - Gäste sehen nur die Liste, die Steuerung ist davon getrennt.
   - Nur wirklich gespielte Songs zeigen, nicht den nächsten geladenen.
   - Einzelne Titel lassen sich ausblenden.
2. **Anzeige für den DJ:** beide Decks mit Titel, Fortschritt und Restzeit. In den letzten 20 Sekunden blinkt das Deck rot.
3. **Steuern vom Tablet oder Handy:** Cues, Loops, Sampler, Effekte, Laden. Nur mit PIN.
4. **ESP32 (T-Display-S3):** zeigt Liste und Warnung, meldet sich später per USB als MIDI-Gerät für die Steuerung.

Das Laptop-Programm ist in allen Schritten dasselbe und wächst mit.

## Nächster Schritt
Der Nutzer liefert die neueste Datei aus `Musik\_Serato_\History\Sessions`. Damit prüfen, ob sich der Verlauf von 5.0.2 lesen lässt, dann die Gästeliste bauen.
**Diese Dateien nie einchecken**, sie enthalten Titel, Pfade und eventuell den Benutzernamen. Für Tests künstliche Daten erzeugen.

## Was wir wissen

### Verlauf (für Ziel 1)
- Serato schreibt gespielte Songs in Verlaufsdateien unter `_Serato_`. Weder Netzwerkverbindung noch Mapping nötig.
- Das npm-Paket `serato-connect` (MIT, angesehen: 1.4.6) liest sie und hat einen eigenen Leser für Version 4 (`historyParserV4`). Ob er zu 5.0.2 passt, ist offen.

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

### Blinken am DDJ-S1 selbst
- Im Serato-Forum beschreiben zwei Nutzer (2014/2015) genau das: In ITCH blinkte der Streifen bei 20 Sekunden, in Serato DJ nicht.
- Laut Handbuch hat das Gerät eine zehnstufige Positionsanzeige. Der MIDI-Befehl dafür ist unbekannt, Pioneers Liste war nicht mehr abrufbar (`faq.pioneerdj.com` gibt es nicht mehr).
- `tools/ddj-s1-led-test.html` sucht den Befehl durch Eingrenzen (Chrome oder Edge, Serato vorher schließen). Geprüft nur mit simuliertem Controller, **nicht am echten DDJ-S1**.
- Offen: Kann ein zweites Programm an den DDJ-S1 senden, während Serato läuft? Nur dann ließe sich das Blinken am Controller nachrüsten.

## Wie Gäste auf die Liste kommen
| Weg | Vorteil | Nachteil |
|---|---|---|
| ESP öffnet ein WLAN | geht ohne Internet | nur wenige gleichzeitig, Gäste müssen das WLAN wechseln |
| WLAN vor Ort | mehr Gäste | manche Gästenetze sperren Verbindungen untereinander |
| Seite im Internet | am bequemsten | Laptop braucht Internet |

Vorschlag: Internet für Partys, WLAN für zu Hause. Noch nicht entschieden, auch der Anbieter nicht.

## Offene Fragen an den Nutzer
1. Windows bestätigt?
2. Verlaufsdatei aus `_Serato_\History\Sessions`
3. Gibt es beim Auflegen WLAN oder Internet?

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
