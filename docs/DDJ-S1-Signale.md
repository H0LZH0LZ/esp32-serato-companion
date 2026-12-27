# Signale des Pioneer DDJ-S1

Gemessen am 2026-12-27 am Gerät des Nutzers (Windows 11, Serato DJ Pro 5.2.0 lief mit). Werkzeug: `python tools/midi_mitschnitt.py`, sendet nichts. **Noch unvollständig.**

## Zugänge
| Zugang | Ergebnis |
|---|---|
| MIDI-Eingang (vom Controller) | lässt sich neben Serato öffnen und mitlesen |
| MIDI-Ausgang (zum Controller) | lässt sich neben Serato öffnen, und die Lichter folgen gesendeten Befehlen (vom Nutzer gesehen) |
| HID (`VID_08E4&PID_015C&MI_05`, Hersteller-Seite `0xFFA0`) | Berichte mit 33 Byte in beide Richtungen; beim Mitlesen kam bisher nichts. **Nichts hineinschreiben**, die Bedeutung ist unbekannt. |
| Was Serato an den Controller schickt | über MIDI nicht mitlesbar. Windows kann aber USB-Verkehr selbst aufzeichnen (`tools/usb_mitschnitt.ps1`, Administratorrechte nötig), noch nicht ausgeführt. |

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

Drehung: relativ, erst der hohe, dann der niedrige Teil. Zusammen eine Zahl mit Vorzeichen (Zweierkomplement, 14 Bit): `0, 1` = +1, `127, 127` = −1, `127, 123` = −5.

**Gesehen, aber noch ohne sicheren Namen:** `90 35`, `90 38`, `90 40`, `90 7F` (wird gehalten), `91 47`, `91 6F`, `91 3D` (fiel mit dem Laden auf Deck 2 zusammen), `B0 06`/`B1 06` mit `26` (relativ, 14 Bit).

## Zum Controller: Anzeige der Nadelsuche
- Am Trackende leuchtet der Streifen durchgehend, er blinkt nicht.
- **Reagiert nicht** auf Noten und Controller 0 bis 119 mit Wert 127 auf Kanal 1 und 2 (alle anderen Lichter blinkten dabei).
- Die Lichter des Mixers liegen auf den übrigen Kanälen (3 bis 16).
- Der Befehl dafür ist noch unbekannt. `tools/ddj-s1-led-test.html` (in Chrome oder Edge öffnen) sucht ihn; der Schnelltest probiert zuerst `B0 03`, `B0 23` und `90 3F`. Die Suche ist nur mit einem nachgebauten Controller geprüft.

## Weitere Schnittstellen von Serato 5.2.0
- **Serato Remote ist noch enthalten:** Im Programm stehen `_SeratoIOSRemote._tcp`, `StreamMgmt` und das Laden von `dnssd.dll`. Über WLAN braucht es Apples Bonjour, das auf dem PC fehlt.
- **iPhone-Weg:** Serato verbindet sich etwa alle paar Sekunden mit `127.0.0.1:27015` (Dienst `usbmuxd`) und fragt mit `ListDevices` nach Geräten am USB-Kabel, danach mit `Listen`. Beantwortet wurde das nicht.
- **Verlauf:** Laden, Abspielen und Auswerfen stehen binnen etwa einer Sekunde in `master.sqlite`, je Deck.
