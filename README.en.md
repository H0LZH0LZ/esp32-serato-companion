# esp32-serato-companion

[Deutsch](README.md) · English

A companion for Serato DJ Pro. The **guest list** is ready: the current song and those already played appear as a web page on your Wi-Fi, for phones and TVs. A DJ display, remote control and an ESP32 display will follow.

![Guest list on a TV, with made-up songs](docs/img/gaesteliste-tv.jpg)

## Getting started
You need Windows, Serato DJ Pro 4 or later and Python 3.12, nothing else.

1. Double-click `laptop/start.bat`. The page for the PC opens.
2. If Windows asks about the firewall, allow **private networks** only. Without this, phones cannot reach the page.
3. Guests scan the QR code. They must be on the same Wi-Fi.

| Option | Effect |
|---|---|
| `--nur-pc` | do not serve on the Wi-Fi, for trying things out |
| `--adresse 192.168.x.y` | set your own IP address if the wrong one is picked |
| `--port 8090` | port of the guest page, the PC page uses the next one |

## Usage
- **Guest page** (port 8090): shows the list only and cannot control anything. It refreshes every three seconds.
- **PC page** (port 8091): reachable on this PC only. Hide tracks here and show them again.
- Tracks that are only loaded do not appear. What counts is what Serato marks as played.
- The list covers the current night. After four hours without a new track, a new one begins.

## How it works
- Serato keeps the history in `%LOCALAPPDATA%\Serato\Library\master.sqlite`. The program only reads and always opens a copy, so Serato is not affected.
- Time shown: the moment Serato marks the track as played. If the program was not running yet, the load time is used.
- Hidden tracks are stored in `privat/` and never enter the repository.
- Tests with made-up songs: `python laptop/tests/test_companion.py`

## Origin and licences
- Pointer to the history location: [serato-connect](https://github.com/chrisle/serato-connect) (MIT), no code used
- Raleway font: SIL OFL 1.1 (`laptop/web/font-OFL.txt`)
- Not a product of Serato or Pioneer DJ

Brief and findings (German): [`STARTAUFTRAG.md`](STARTAUFTRAG.md)
