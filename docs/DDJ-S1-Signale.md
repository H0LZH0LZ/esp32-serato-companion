# Signale des Pioneer DDJ-S1

Gemessen am 2026-12-27 am Gerät des Nutzers (Windows 11, Serato DJ Pro 5.2.0 lief mit). Werkzeug: `python tools/midi_mitschnitt.py`, sendet nichts. **Noch unvollständig.**

## Zugänge
| Zugang | Ergebnis |
|---|---|
| MIDI-Eingang (vom Controller) | lässt sich neben Serato öffnen und mitlesen |
| MIDI-Ausgang (zum Controller) | lässt sich neben Serato öffnen, und die Lichter folgen gesendeten Befehlen (vom Nutzer gesehen) |
| HID (`VID_08E4&PID_015C&MI_05`, Hersteller-Seite `0xFFA0`) | Berichte mit 33 Byte in beide Richtungen; beim Mitlesen kam bisher nichts. **Nichts hineinschreiben**, die Bedeutung ist unbekannt. |
| Was Serato an den Controller schickt | über MIDI nicht mitlesbar. Der USB-Mitschnitt mit Bordmitteln (`tools/usb_mitschnitt.ps1`, Administratorrechte nötig) zeigt nur Zeit, Ziel und Größe, nicht den Inhalt. In 25 s mit Bewegungen an der Nadelsuche: 371 Übertragungen an den MIDI-Ausgang (Endpunkt `0x04`, meist je 4 Byte = eine Nachricht), **keine einzige** an HID (`0x06`). Serato steuert den Streifen also über MIDI. Für den Inhalt bräuchte es USBPcap. |

## Vom Controller
Linkes Deck Kanal 1 (`9x`/`Bx` mit x = 0), rechtes Deck Kanal 2 (x = 1). Tasten: 127 gedrückt, 0 losgelassen.

| Signal | Bedeutung | Beleg |
|---|---|---|
| `90 0B`, `91 0B` | PLAY | Reihenfolge der Bedienung |
| `90 3F`, `91 3F` | Nadelsuche berührt | kommt immer zusammen mit der Position |
| `B0 03`, `B1 03` | Nadelsuche, Position (gemessen 15 bis 86) | wandert beim Streichen |
| `90 36` | Jogwheel oben berührt | umrahmt die Drehung `B0 02` |
| `B0 02` + `B0 22` | Jogwheel drehen bei Berührung, 14 Bit | siehe unten |
| `B0 01` + `B0 21` | Jogwheel außen drehen, 14 Bit | siehe unten |
| `90 3D`, `91 3D` | LOAD | ein neuer Song auf dem Deck zur selben Sekunde |

Drehung: relativ, erst der hohe, dann der niedrige Teil. Zusammen eine Zahl mit Vorzeichen (Zweierkomplement, 14 Bit): `0, 1` = +1, `127, 127` = −1, `127, 123` = −5.

**Gesehen, aber noch ohne sicheren Namen:** `90 35`, `90 38`, `90 40`, `90 7F` (wird gehalten), `91 47`, `91 6F`, `B0 06`/`B1 06` mit `26` (relativ, 14 Bit).

## Zum Controller: Anzeige der Nadelsuche
| Befehl | Wirkung | Beleg |
|---|---|---|
| `B0 0A <0-10>` | Streifen links, 0 bis 10 beleuchtete Stufen | mit dem Nutzer durch Eingrenzen gefunden (`tools/led_finder.py`), wandert mit dem Wert mit |
| `B1 0A <0-10>` | Streifen rechts | aus dem Aufbau geschlossen, noch nicht bestätigt |

- Werte über 10 (geprüft: 64 und 127) bewirken nichts. Darum blieb der Streifen in den ersten Versuchen still.
- Diese Versuche liefen zum Teil mit leerem Deck. Gefunden wurde der Befehl mit geladenem, pausiertem Song.
- Von selbst blinkt der Streifen am Trackende nicht, er leuchtet durchgehend.
- Die Lichter des Mixers liegen auf den übrigen Kanälen (3 bis 16).
- Werkzeuge: `tools/led_finder.py` (Fenster mit Ja und Nein, für weitere Lichter), `tools/nadel_blinken.py` (Blinktest neben Serato).

## Weitere Schnittstellen von Serato 5.2.0
- **Serato Remote ist noch enthalten:** Im Programm stehen `_SeratoIOSRemote._tcp`, `StreamMgmt` und das Laden von `dnssd.dll`. Über WLAN braucht es Apples Bonjour, das auf dem PC fehlt.
- **iPhone-Weg:** Serato verbindet sich etwa alle paar Sekunden mit `127.0.0.1:27015` (Dienst `usbmuxd`) und fragt mit `ListDevices` nach Geräten am USB-Kabel, danach mit `Listen`. Beantwortet wurde das nicht.
- **Verlauf:** Laden, Abspielen und Auswerfen stehen binnen etwa einer Sekunde in `master.sqlite`, je Deck.
