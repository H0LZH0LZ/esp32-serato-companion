# Signale des Pioneer DDJ-S1

Gemessen am 2026-12-27 am Gerät des Nutzers (Windows 11, Serato DJ Pro 5.2.0 lief mit). Werkzeug: `python tools/midi_mitschnitt.py`, sendet nichts. Mixer und Effekte fehlen noch.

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
| VINYL (JOG MODE) | `90 35` | ja | | LOAD A | `90 3D` | nicht geprüft |

| Regler und Flächen | Signal |
|---|---|
| TEMPO-Fader | `B0 00` + `B0 20`, 14 Bit, Mitte 64 |
| Nadelsuche | `90 3F` berührt, `B0 03` Position 0 bis 127 |
| Jogwheel außen | `B0 01` + `B0 21`, relativ, 14 Bit |
| Jogwheel oben | `90 36` berührt, `B0 02` + `B0 22`, relativ, 14 Bit |
| Jogwheel außen mit SHIFT | `B0 06` + `B0 26` (aus dem Zusammenhang geschlossen) |

- **Mit SHIFT** sendet eine Taste ihre Nummer plus `3C`: PLAY `90 47`, SYNC `90 57`, LOOP IN `90 4C`.
- **Relative 14-Bit-Werte:** erst der hohe, dann der niedrige Teil, zusammen eine Zahl mit Vorzeichen (Zweierkomplement): `0, 1` = +1, `127, 127` = −1, `127, 123` = −5.
- **Rechtes Deck:** Kanal 2 mit denselben Nummern. Gesehen bei PLAY `91 0B`, Nadelsuche `91 3F`/`B1 03`, LOAD B `91 3D`, SHIFT + PLAY `91 47` und Jogwheel; der Rest ist noch nicht einzeln geprüft.
- **Mixer, Effekte und Browser:** noch nicht angelernt (`python tools/assistent.py mitte`).

## Zum Controller: Anzeige der Nadelsuche
| Befehl | Wirkung | Beleg |
|---|---|---|
| `B0 0A <0-10>` | Streifen links, 0 bis 10 beleuchtete Stufen | mit dem Nutzer durch Eingrenzen gefunden (`tools/led_finder.py`), wandert mit dem Wert mit |
| `B1 0A <0-10>` | Streifen rechts | vom Nutzer gesehen |

- Werte über 10 (geprüft: 64 und 127) bewirken nichts. Darum blieb der Streifen in den ersten Versuchen still.
- Diese Versuche liefen zum Teil mit leerem Deck. Gefunden wurde der Befehl mit geladenem, pausiertem Song.
- **Blinken neben laufendem Serato geht:** links und rechts gleichmäßig, während beide Songs spielen. Beim Springen mit der Nadelsuche stockt es kurz, weil Serato die neue Position dazwischen schickt. Nach dem Ende des Blinkens zeigt der Streifen wieder die richtige Position.
- Von selbst blinkt der Streifen am Trackende nicht, er leuchtet durchgehend.
- Die Lichter des Mixers liegen auf den übrigen Kanälen (3 bis 16).
- Werkzeuge: `tools/led_finder.py` (Fenster mit Ja und Nein, für weitere Lichter), `tools/nadel_blinken.py` (Blinktest neben Serato).

## Weitere Schnittstellen von Serato 5.2.0
- **Serato Remote ist noch enthalten:** Im Programm stehen `_SeratoIOSRemote._tcp`, `StreamMgmt` und das Laden von `dnssd.dll`. Über WLAN braucht es Apples Bonjour, das auf dem PC fehlt.
- **iPhone-Weg:** Serato verbindet sich etwa alle paar Sekunden mit `127.0.0.1:27015` (Dienst `usbmuxd`) und fragt mit `ListDevices` nach Geräten am USB-Kabel, danach mit `Listen`. Beantwortet wurde das nicht.
- **Verlauf:** Laden, Abspielen und Auswerfen stehen binnen etwa einer Sekunde in `master.sqlite`, je Deck. `played` stand in einer genauen Messung eine Sekunde nach dem Druck auf PLAY.
