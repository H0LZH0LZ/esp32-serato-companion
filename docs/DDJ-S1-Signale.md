# Signale des Pioneer DDJ-S1

Gemessen am 2026-12-27 am Gerät des Nutzers (Windows 11, Serato DJ Pro 5.2.0 lief mit). Werkzeug: `python tools/midi_mitschnitt.py`, sendet nichts. Alle Nummern sind hexadezimal.

## Zugänge
| Zugang | Ergebnis |
|---|---|
| MIDI-Eingang (vom Controller) | lässt sich neben Serato öffnen und mitlesen |
| MIDI-Ausgang (zum Controller) | lässt sich neben Serato öffnen, und die Lichter folgen gesendeten Befehlen (vom Nutzer gesehen) |
| HID (`VID_08E4&PID_015C&MI_05`, Hersteller-Seite `0xFFA0`) | Berichte mit 33 Byte in beide Richtungen; beim Mitlesen kam bisher nichts. **Nichts hineinschreiben**, die Bedeutung ist unbekannt. |
| Was Serato an den Controller schickt | über MIDI nicht mitlesbar. Der USB-Mitschnitt mit Bordmitteln (`tools/usb_mitschnitt.ps1`, Administratorrechte nötig) zeigt nur Zeit, Ziel und Größe, nicht den Inhalt. In 25 s mit Bewegungen an der Nadelsuche: 371 Übertragungen an den MIDI-Ausgang (Endpunkt `0x04`, meist je 4 Byte = eine Nachricht), **keine einzige** an HID (`0x06`). Serato steuert den Streifen also über MIDI. Für den Inhalt bräuchte es USBPcap. |

## Vom Controller: linkes Deck (vollständig)
Kanal 1 (`90`/`B0`). Tasten senden 127 beim Drücken und 0 beim Loslassen. „Licht“: Die Taste leuchtet, wenn man ihr eigenes Signal mit 127 zurückschickt. Alles mit `tools/assistent.py` am Gerät angelernt und bestätigt.

| Element | Signal | Licht | | Element | Signal | Licht |
|---|---|---|---|---|---|---|
| PLAY/PAUSE | `90 0B` | ja | | LOOP IN | `90 10` | ja |
| CUE | `90 0C` | ja | | LOOP OUT | `90 11` | ja |
| SHIFT | `90 7F` | | | RELOOP/EXIT | `90 12` | ja |
| SYNC | `90 1B` | ja | | LOOP SELECT | `90 15` | keins |
| HOT CUE 1 bis 5 | `90 2A` bis `90 2E` | ja | | LOOP AUTO drücken | `90 14` | keins |
| REC MODE | `90 2F` | ja | | LOOP AUTO drehen | `B0 13`, relativ (127 = −1) | |
| REV | `90 38` | ja | | TEMPO RANGE | `90 19` | keins |
| SLIP | `90 40` | ja | | MASTER TEMPO | `90 1A` | ja |
| VINYL (JOG MODE) | `90 35` | ja | | LOAD A | `90 3D` | ja |

| Regler und Flächen | Signal |
|---|---|
| TEMPO-Fader | `B0 00` + `B0 20`, 14 Bit, Mitte 64 |
| Nadelsuche | `90 3F` berührt, `B0 03` Position 0 bis 127 |
| Jogwheel außen | `B0 01` + `B0 21`, relativ, 14 Bit |
| Jogwheel oben | `90 36` berührt, `B0 02` + `B0 22`, relativ, 14 Bit |
| Jogwheel außen mit SHIFT | `B0 06` + `B0 26` (aus dem Zusammenhang geschlossen) |

- **Mit SHIFT** sendet eine Taste ihre Nummer plus `3C`: PLAY `90 47`, SYNC `90 57`, LOOP IN `90 4C`.
- **Relative 14-Bit-Werte:** erst der hohe, dann der niedrige Teil, zusammen eine Zahl mit Vorzeichen (Zweierkomplement): `0, 1` = +1, `127, 127` = −1, `127, 123` = −5.
- **Rechtes Deck:** Kanal 2 (`91`/`B1`) mit denselben Nummern. Bestätigt bei PLAY, HOT CUE 1, SYNC, LOAD B (jeweils mit Licht), TEMPO-Fader, Nadelsuche und SHIFT + PLAY; der Rest ist daraus geschlossen.

## Vom Controller: Mitte
| Browser (Kanal 5) | Signal | Licht | | Mixer (Kanal 5) | Kanal A | Kanal B |
|---|---|---|---|---|---|---|
| CRATES | `94 45` | ja | | TRIM | `B4 00` | `B4 01` * |
| FILES | `94 46` | ja | | HI | `B4 02` | `B4 03` |
| BROWSE | `94 47` | ja | | MID | `B4 04` | `B4 05` * |
| PREPARE | `94 48` | ja | | LOW | `B4 06` | `B4 07` * |
| BACK | `94 42` | keins | | Lautstärke-Fader | `B4 08` | `B4 09` |
| LOAD PREPARE | `94 44` | keins | | CUE (Kopfhörer) | `94 54`, Licht | `94 55`, Licht |
| AREA MOVE | `94 43` | ja | | FADER START | `B4 60`, 0/1 | `B4 61` * |
| Browse-Regler drücken | `94 41` | keins | | Crossfader | `B4 0A` | |
| Browse-Regler drehen | `B4 40`, relativ (1 = +1, 127 = −1) | | | C.F. REV / Kurve | `B4 65`, 0/1 | `B4 64`, 0 bis 2 |

| Effekte | FX1 (Kanal 3) | FX2 (Kanal 4) |
|---|---|---|
| FX CH SELECT | `B2 00`, 0 bis 3 | `B3 00` * |
| LEVEL/DEPTH | `B2 03` | `B3 03` * |
| ON/OFF | `92 40`, Licht | `93 40`, Licht |
| TAP | `92 41`, kein Licht | `93 41` * |
| PARAMETER | `B2 02`, relativ | `B3 02` * |
| EFFECT SELECT | noch offen, vermutlich `B2 01` | noch offen |

- `*` aus der anderen Seite geschlossen, nicht einzeln geprüft.
- Mixerregler, Fader, Crossfader und LEVEL/DEPTH haben 14 Bit: der Feinwert kommt auf der Nummer plus `20`, zum Beispiel `B4 08` + `B4 28`.
- FX CH SELECT, AREA MOVE, LOW, C.F. REV und Kurve wurden im Assistenten einen Schritt zu spät erfasst und anhand von Reihenfolge und Wertebereich zugeordnet.
- MASTER LEVEL, HEADPHONES MIXING und HEADPHONES LEVEL senden nichts, sie wirken nur im Gerät.

## Zum Controller: Anzeige der Nadelsuche
| Befehl | Wirkung | Beleg |
|---|---|---|
| `B0 0A <0-10>` | Streifen links, gefüllt von links (weitere Muster siehe unten) | mit dem Nutzer durch Eingrenzen gefunden (`tools/led_finder.py`), wandert mit dem Wert mit |
| `B1 0A <0-10>` | Streifen rechts | vom Nutzer gesehen |


Weitere Anzeigen, mit dem Nutzer durch Eingrenzen gefunden:

| Anzeige | Befehl | Stand |
|---|---|---|
| Pegel A, Pegel B | `B4 69`, `B4 6B` | 0 bis 127, bei 64 etwa zwei bis drei Segmente |
| Pegel MASTER | nicht ansteuerbar | über alle Kanäle gesucht, auch mit Dauersenden; auf dem Video leuchtet nichts |
| C.F. REV | `94 66` | bestätigt, nur an (127) und aus (0); beim langsamen Durchlaufen von 0 bis 127 war nichts zu sehen |
| Tempo-Pfeile links | `90 1C` oben, `90 1D` unten | bestätigt |
| **Streifen der Nadelsuche** | `B0 0A`, `B1 0A` | **0–10** von links gefüllt, **11–20** von rechts gefüllt, **21–30** ein einzelner Punkt von links nach rechts, 31 bis 127 dunkel (alle durchgesehen) |
| **Ring am Jogwheel** | `B0 39`, `B1 39` | 0 dunkel, **1–48** ganzer Ring mit einer Lücke, die im Uhrzeigersinn wandert, **49–127** vier stehende Bögen |

Streifen, Ring und Pegel sind an einem Video ausgemessen (`tools/filmtest.py` spielt alle Werte ab, 2026-12-27). Tasten kennen nur an und aus: Der gesendete Wert ändert die Helligkeit nicht (geprüft mit 1 bis 127). Dimmen durch schnelles Schalten flackert sichtbar, auch bei 125 Hz und exaktem Takt. Das weiche Ausblenden der Startanimation macht das Gerät intern.

**Startanimation** (Video des Nutzers, 2026-12-27): eine Lichtwelle von links nach rechts in rund 2,2 s, jedes Licht leuchtet etwa 0,25 s. In den Ringen und Streifen wandert dabei nur ein Abschnitt. Am Ende leuchten beide Streifen und beide Ringe gemeinsam auf. `laptop/lauflicht.py` baut sie nach.

Zur Nadelsuche:
- Werte über 30 bewirken nichts. Darum blieb der Streifen in den ersten Versuchen still.
- Diese Versuche liefen zum Teil mit leerem Deck. Gefunden wurde der Befehl mit geladenem, pausiertem Song.
- **Blinken neben laufendem Serato geht:** links und rechts gleichmäßig, während beide Songs spielen. Beim Springen mit der Nadelsuche stockt es kurz, weil Serato die neue Position dazwischen schickt. Nach dem Ende des Blinkens zeigt der Streifen wieder die richtige Position.
- **Serato schickt die Position nur, wenn sich die Anzeige um ein Zehntel ändert.** Wer den Streifen auf 0 setzt, muss ihn selbst wieder richtig stellen, sonst bleibt er je nach Song 20 bis 30 Sekunden dunkel (vom Nutzer bemerkt).
- Von selbst blinkt der Streifen am Trackende nicht, er leuchtet durchgehend.
- Die Lichter der Mitte liegen auf den Kanälen 3 bis 5.
- **Serato schickt Lichter nur bei Änderungen.** Wer eine Taste umschaltet, muss sie selbst zurückstellen. SHIFT einmal drücken brachte im Test alle Lichter zurück.
- **VINYL:** `90 35` schaltet nur das Licht. Den Modus verwaltet Serato, er wechselt nur durch den echten Tastendruck (am Gerät geprüft).
- Tasten ohne LED (laut Bild des Geräts): BACK, LOAD PREPARE, TAP, LOOP SELECT, LOOP AUTO, TEMPO RANGE, SHIFT.
- Werkzeuge: `tools/led_finder.py` (Fenster mit Ja und Nein, für weitere Lichter), `tools/nadel_blinken.py` (Blinktest neben Serato).

## Meldet Serato das Trackende per MIDI?
Am 2026-12-27 mit einem USB-Mitschnitt geprüft (45 s, nur Zeitpunkte und Größen sichtbar), gleichzeitig der blitzende Rahmen in Serato protokolliert (27 Blitze). **Kein Hinweis darauf:**
- Beim ersten Blitz ändert sich nichts: vorher wie nachher rund 65 Übertragungen je Sekunde.
- Beim letzten Blitz ebenso: 30 bis 34 je Sekunde davor und danach. Ein Blinkbefehl hätte vorher mindestens 2 bis 3 zusätzliche je Sekunde gebracht.
- Nicht ausgeschlossen: eine einzelne Nachricht bei 20 s oder Befehle, die in anderen Übertragungen mitfahren. Gezählt wurden Übertragungen, nicht der Inhalt. Sicher zeigt das nur USBPcap.

Ein eigenes MIDI-Gerät (ESP32 oder virtueller Anschluss) bekäme von Serato nur, was in der Belegung zugewiesen ist. Eine Funktion für Trackende oder Restzeit ist dort nicht bekannt. Darum liest `laptop/trackende.py` den Bildschirm.

## Weitere Schnittstellen von Serato 5.2.0
- **Serato Remote ist noch enthalten:** Im Programm stehen `_SeratoIOSRemote._tcp`, `StreamMgmt` und das Laden von `dnssd.dll`. Über WLAN braucht es Apples Bonjour, das auf dem PC fehlt.
- **iPhone-Weg:** Serato verbindet sich etwa alle paar Sekunden mit `127.0.0.1:27015` (Dienst `usbmuxd`) und fragt mit `ListDevices` nach Geräten am USB-Kabel, danach mit `Listen`. Beantwortet wurde das nicht.
- **Verlauf:** Laden, Abspielen und Auswerfen stehen binnen etwa einer Sekunde in `master.sqlite`, je Deck. `played` stand in einer genauen Messung eine Sekunde nach dem Druck auf PLAY.
