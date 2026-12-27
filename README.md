# esp32-serato-companion

Deutsch · [English](README.en.md)

Begleiter für Serato DJ Pro. Fertig ist die **Gästeliste**: Der laufende Song und die schon gespielten erscheinen als Webseite im WLAN, für Handy und Fernseher. Anzeige für den DJ, Steuerung und ESP32-Display kommen später.

![Gästeliste am Fernseher, mit erfundenen Songs](docs/img/gaesteliste-tv.jpg)

## Starten
Nötig sind Windows, Serato DJ Pro ab Version 4 und Python 3.12, sonst nichts.

1. Doppelklick auf `laptop/start.bat`. Die Seite für den PC öffnet sich.
2. Fragt Windows nach der Firewall, nur **private Netzwerke** erlauben. Ohne diese Freigabe kommen Handys nicht auf die Seite.
3. Gäste scannen den QR-Code. Sie müssen im selben WLAN sein.

| Option | Wirkung |
|---|---|
| `--nur-pc` | nicht im WLAN bereitstellen, zum Ausprobieren |
| `--adresse 192.168.x.y` | eigene IP-Adresse vorgeben, falls die falsche gewählt wird |
| `--port 8090` | Port der Gästeseite, die PC-Seite nimmt den nächsten |

## Bedienung
- **Gästeseite** (Port 8090): zeigt nur die Liste und kann nichts steuern. Sie aktualisiert sich alle drei Sekunden.
- **PC-Seite** (Port 8091): nur auf diesem PC erreichbar. Hier lassen sich Titel aus- und wieder einblenden.
- Songs, die nur geladen sind, erscheinen nicht. Maßgeblich ist, was Serato als gespielt markiert.
- Die Liste umfasst den aktuellen Abend. Nach vier Stunden ohne neuen Song beginnt ein neuer.

## Technik
- Serato führt den Verlauf in `%LOCALAPPDATA%\Serato\Library\master.sqlite`. Das Programm liest nur und öffnet stets eine Kopie, Serato merkt davon nichts.
- Uhrzeit: der Moment, in dem Serato den Song als gespielt markiert. War das Programm da noch nicht an, gilt die Ladezeit.
- Ausgeblendete Titel stehen in `privat/` und kommen nicht ins Repository.
- Tests mit erfundenen Songs: `python laptop/tests/test_companion.py`

## Herkunft und Lizenzen
- Hinweis auf den Speicherort des Verlaufs: [serato-connect](https://github.com/chrisle/serato-connect) (MIT), kein Code übernommen
- Schrift Raleway: SIL OFL 1.1 (`laptop/web/font-OFL.txt`)
- Kein Produkt von Serato oder Pioneer DJ

Auftrag und Erkenntnisse: [`STARTAUFTRAG.md`](STARTAUFTRAG.md)
