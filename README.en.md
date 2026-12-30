# esp32-serato-companion

[Deutsch](README.md) · English · [Español](README.es.md)

**[Project page with browser installation](https://h0lzh0lz.github.io/esp32-serato-companion/?lang=en)** · [Demo](https://h0lzh0lz.github.io/esp32-serato-companion/demo/?lang=en) · [Quick start (PDF)](docs/Quick-start.pdf)

> **A private project, not a product of Serato, Pioneer DJ or AlphaTheta** and not affiliated with them. The names belong to their owners and only describe what the program works with.

A playlist for your guests, for Serato DJ Pro: a **LILYGO T-Display-S3** shows a QR code, the current track and the artist. Scanning the code joins the board's own Wi-Fi, where guests see every track that was played, with cover art.

| Display | Page for guests |
|:---:|:---:|
| <img src="docs/readme/display-song.png" width="420" alt="Display with QR code, title and artist"> | <img src="docs/img/playlist-handy.jpg" width="220" alt="Playlist on a phone"> |

All pictures show made-up tracks and covers.

> **Status:** drawing code, transfer and web page are checked on a PC, the firmware is **not yet tested on the board**.

## Features
Two parts: the **ESP32 display** (`playlist_display/`) needs the **helper program** (`laptop/`), the helper program also works without the display.

- **Display:** QR code, title and artist, cover, progress and time left, its own Wi-Fi, playlist page with favorites, three languages. Titles also in Hebrew, Arabic, Chinese, Japanese and other scripts
- **Helper program for Serato and the Pioneer DDJ-S1:** recognises what can really be heard, tidies up titles, gets covers, flashes the needle search strip at the end of a track, standby light

| Cover | Title only |
|:---:|:---:|
| <img src="docs/readme/display-cover.png" width="380" alt="Display with cover"> | <img src="docs/readme/display-gross.png" width="380" alt="Display with large title and time left"> |

## How it fits together
Serato → program on the PC → USB cable → T-Display-S3 → Wi-Fi "Playlist" → guests' phones

No Wi-Fi at the venue needed. The PC needs internet only for new covers and for checking titles. Guests can only read.

The playlist also runs directly on the PC, even while the board is connected. The PC stays on its own network and never has to join the Wi-Fi of the board.

The PC should mainly play music: the board does the web page, the Wi-Fi and the picture. The program on the PC runs in background mode and measured 0.04 % of one processor core, plus about 30 ms of processing per new track.

## Hardware
- **Display:** LILYGO T-Display-S3 with the 1.9" LCD (not AMOLED, Pro or Long) and a USB-C data cable to the PC
- **Helper program:** Windows or Mac (experimental), Serato DJ Pro 4 or later. Warning and standby light need a Pioneer DDJ-S1, the playlist does not.

## Installation
### Display
If the helper program is already running, first **quit** it with the icon next to the clock, otherwise the port is in use. Start it again from the Start menu afterwards.
- **In the browser (easiest):** open the [project page](https://h0lzh0lz.github.io/esp32-serato-companion/?lang=en#installation) in Chrome or Edge on a computer and click "Install firmware"
- **Arduino IDE:** unpack [PlaylistDisplay.zip](https://h0lzh0lz.github.io/esp32-serato-companion/arduino/PlaylistDisplay.zip), open `PlaylistDisplay.ino`. Core "esp32 by Espressif" 3.3.x, library LovyanGFX 1.3.1, board "LilyGo T-Display-S3", *USB CDC On Boot* enabled
- **PlatformIO:** `pio run -t upload`

### Helper program (Windows)
1. Download and run **[SeratoCompanion-Setup.exe](https://h0lzh0lz.github.io/esp32-serato-companion/windows/SeratoCompanion-Setup.exe)**. No Python and no administrator rights needed.
2. If Windows says "Windows protected your PC": **More info** → **Run anyway**. The warning appears because the installer is not digitally signed. GitHub builds it openly from this source code.
3. Connect the board by USB and start Serato. Everything else happens by itself, also after unplugging or after new firmware.

- **Icon next to the clock:** all [settings](#settings-of-the-helper-program), standby light and quit. Start it again from the Start menu.
- **Update:** simply run the new installer on top, titles, covers and settings are kept.
- **Remove:** in the Windows settings under Apps. Your data and the log are in `%LOCALAPPDATA%\Serato Companion`.
- **Used it with Python before?** First turn off its automatic start, see [Run the helper program from source](#run-the-helper-program-from-source). To keep titles and covers, copy the contents of `privat/` to `%LOCALAPPDATA%\Serato Companion`.

### Helper program (Mac, experimental)
1. Mac with an M chip: [Apple Silicon](https://github.com/H0LZH0LZ/esp32-serato-companion/releases/download/mac/Serato-Companion-Mac-Apple-Silicon.zip), Mac with Intel: [Intel](https://github.com/H0LZH0LZ/esp32-serato-companion/releases/download/mac/Serato-Companion-Mac-Intel.zip). Open the ZIP and drag **Serato Companion** to the **Applications** folder.
2. The app is not confirmed by Apple, so macOS blocks it on the first start. Then go to **System Settings → Privacy & Security** and choose **Open Anyway** at the bottom.
3. The icon is at the top right in the menu bar. Turn on **Start at login** in its menu, connect the board by USB, start Serato.

**What works:** playlist page, display, titles and covers. **What is missing:** everything for the DDJ-S1, progress and time left, and so the blinking at the end of a track. Which track is playing only comes from Serato's history, so a new track appears after about a minute. **Status:** tested on GitHub's Macs with a simulated Serato, never yet with a real Serato or board. **Update:** the menu shows new versions, you download them by hand. **Remove:** turn off “Start at login”, quit, delete the app. Your data is in `~/Library/Application Support/Serato Companion`.

## Usage
- **Guests:** scan the QR code and join. The playlist opens by itself, on some phones only after tapping "Sign in to network".
- **Playlist does not open by itself?** Type `http://playlist.local/` or `http://192.168.4.1/` into the browser, both are shown in turn next to the QR code.
- **Favorites:** tap the star. The board remembers the favorites per phone, also until the next evening. It stores only a fingerprint of the Wi-Fi identifier. If a phone changes its private Wi-Fi address, it starts afresh. They can be taken along as a file or e-mail, with links to Spotify, Deezer, Apple Music, YouTube Music and Amazon Music. The same links are shown as logos next to every track and need internet on the phone.
- **Second screen:** The icon at the bottom right of the current song shows cover, title, progress and time left in full screen. Esc ends it. Not available on the iPhone.
- **Flash at end of song:** During the last 20 seconds the bar next to the current song fades in and out, in full screen the progress bar. You set the seconds with “End-of-track warning”, where it can also be switched off.
- **Zoom:** In the menu ☰ you can make the page smaller or larger on a PC or tablet, from 70 to 150 %.
- **Home screen:** the ☰ menu of the page explains under "Add to home screen" how to put the icon on an iPhone or Android phone. It only works on the board's Wi-Fi.
- **BOOT, short press:** next view: changing automatically, QR code with title, album cover with title, only the title in large letters with progress and time left
- **KEY, long press or double click:** black, grey, white and back via grey. On black and grey the QR code is white. If an older phone cannot read it, use white.
- **BOOT, long press or double click:** back to changing automatically
- **KEY, short press:** language of the display: English (default), German or Spanish
- **Firmware number:** shown at the bottom of the display for 8 seconds after power-on and at the very bottom of the menu on the playlist page
- **Web page:** English, can be switched to German or Spanish in the menu. In landscape the current song, the display and the favorites are on the left, the history on the right. In portrait the current song stays at the top as a slim bar while scrolling.

### Settings of the helper program
Click the **playlist icon next to the clock** to open the menu. The icon pulses at the same moment as C.F. REV on the DDJ-S1 as long as the program is working, and stands still in grey with a pause sign while it waits for Serato. If you cannot see it, it is behind the arrow **^** and can be dragged from there next to the clock.

| Menu item | Choice | Default |
|---|---|---|
| End-of-track warning | off, 10 to 60 seconds before | 20 s |
| Standby light | off, after 1 to 30 minutes | 3 min |
| Display | automatic or a fixed port (gray while there is only one) | automatic |
| Language | like Windows, German, English, Spanish | like Windows |
| Titles and covers online | on or off | on |
| Platters flash too | on or off | off |
| C.F. REV blinks | on or off | on |
| Check for updates | on or off (gray while “Titles and covers online” is off) | on |
| Install update … | only appears when there is a new version, and only works while Serato is closed | |
| Start standby now | | |
| Open playlist | in the browser as on a phone, always straight from the PC, with or without the board. The address `http://127.0.0.1:8322/` never changes, so you can bookmark it. While Serato is closed it shows “Waiting for a connection to Serato DJ Pro” and the last playlist | |

Changes apply right away, the program restarts briefly for them.

**Updates:** The program looks for a new version on GitHub at most once a day, never while Serato is running. It only installs after you click; titles, covers and settings are kept. If something goes wrong, the previous version keeps running. Nothing about you is sent; GitHub only sees your IP address, as with any page view. The program checks that the file is complete; it is not digitally signed. The firmware on the board does not change.

## Which tracks appear
- What counts is what can really be heard: the program recognises running decks by the position in Serato and listens to PLAY, the channel faders and the crossfader. Older tracks come from Serato's history.
- If only one track is running, it appears after 5 seconds. If another one is still running, it takes a minute and the old one has to be silent (paused, ended or fader closed). Between two tracks the last one stays until the new one takes over, without a new one for 30 seconds.
- Tracks that are only loaded, played briefly or pre-listened to with the fader closed do not appear.
- The program knows a fader's position only after it has been moved once. Until then it counts as open.
- After four hours without a new track, a new playlist begins.
- **Status:** checked with Serato running, fading between decks in tests only.

## Titles and covers
- Your own comments such as "- schnell" and leftovers such as "(Official Music Video)", "Visualizer", "(Letra)" or "- Topic" are removed. This only changes what is shown, not your music files.
- If the artist is missing or is just a channel name, the program tries to read it from the title.
- **Remixes:** The DJ is named with the title and the artist. If only the original can be found, no cover is shown, so that a wrong one never appears.
- Title and artist are compared with Deezer and Apple Music and taken from there, together with the cover. Preferably a certain match: title, artist and length agree. Otherwise the most similar one whose title is contained in yours. If there is none, the track appears with your own tidied title and no cover.
- The title always takes one line, the artist two at most. Whatever does not fit scrolls, on the display as well as on the page. History and favorites use one line with “…” each, which scrolls when you point at it or tap it.
- **Other scripts:** Characters the display does not know are drawn by the PC with Windows fonts and sent as a picture. Not yet tested on the board.
- If the current track has no cover, a large equalizer dances in its place on the display.
- Guests turn covers on and off in the menu of the page.
- Only title and artist are sent to the search. Results are kept on the PC, each track is looked up once.
- Entirely without internet: turn it off in the [settings](#settings-of-the-helper-program)

## End-of-track warning (Pioneer DDJ-S1)
- From 20 seconds before the end, the needle search strip flashes in step with the rim of the platter in Serato.
- For this, the program reads that rim and the position marker from the screen, with two decks in the "Horizontal" view.
- **Serato minimised or covered:** the warning still comes, the strip then blinks at its own pace. A covered window is read without anything changing on screen. When Serato is minimised, the program keeps counting from the last position and listens to the controller.
- **Brief flash:** if Serato is minimised and the position is unknown, or uncertain after hot cues and loops, Serato appears for about a quarter of a second up to a second. This happens only if nobody has used mouse, keyboard or touch for three seconds.
- **If the PC is in use,** the strip asks for a look: three slow blinks every 20 seconds, or slow blinking at the estimated end. Opening Serato briefly is enough.
- If you like, the platters flash too, see [settings](#settings-of-the-helper-program).
- If the rim cannot be read or the warning is turned off in Serato, the strip blinks at its own pace, based on the position marker.
- Different time or turn it off: in the [settings](#settings-of-the-helper-program)
- **Status:** confirmed on the DDJ-S1 with Serato visible, left and right. Minimised: checked in tests only.

## Standby light (Pioneer DDJ-S1)
- If no track plays for 3 minutes and nobody touches the controller, a calm light starts: a dot moves back and forth in the needle search strip, the hot cues move with it, the arrows at the tempo fader show the direction, the headphone CUE buttons blink in time, the platters show four still arcs, PLAY and CUE are lit.
- It ends as soon as someone touches the controller or a track plays.
- **Start right away:** icon next to the clock → **Start standby now**, also in the Start menu
- Different delay or turn it off: in the [settings](#settings-of-the-helper-program)
- **Status:** confirmed on the DDJ-S1: look, automatic start and waking up by briefly turning a platter.
- **Afterwards** the lights are right again: the program restores hot cues, needle search and platters itself and does not touch any other button (loops, SYNC, VINYL, effects). It reads from the music file which hot cues a track has. Hot cues set with the mouse in Serato may be missing until SHIFT is pressed. Confirmed on the device.
- MASTER LEVEL and the two headphone knobs do not wake it, they send nothing to the PC.

## Is the program running?
- The **C.F. REV** light on the DDJ-S1 blinks as long as the program is working, in standby together with the headphone CUE buttons, otherwise half as often. If it hangs or crashes, the light goes off after a few seconds.
- If the C.F. REV switch is on, the light stays lit. Turn this off: in the [settings](#settings-of-the-helper-program)
- **Status:** blinking and timing confirmed on the DDJ-S1, the priority of the switch is checked in tests only.

## Limits
- At most ten phones at a time on the board's Wi-Fi. A guest who is gone for a minute frees the slot.
- The board keeps the covers of the last 250 tracks, about twelve hours. Six hours need about 1 of 8 MB.

## Try it without a board
- **In the browser:** [demo](https://h0lzh0lz.github.io/esp32-serato-companion/demo/?lang=en) with made-up tracks, no Serato and no installation
- **With the source and Python:** double-click `laptop/simulator.bat`, the browser shows the playlist as on a phone and, under “Display”, the board with its two buttons, with the real tracks from Serato or, with `--beispiel`, invented ones.
- It runs the real drawing and USB code of the firmware, which needs `g++` (for example from Dev-Cpp). Wi-Fi and the chip are not included.
- Only reachable on this PC.

## How it works
- Serato keeps the history in `%LOCALAPPDATA%\Serato\Library\master.sqlite`. The program only reads and always opens a copy.

## Troubleshooting
| Problem | Fix |
|---|---|
| No port to choose | Hold BOOT, tap RST, release BOOT. Otherwise try another USB cable, some only charge. |
| Display shows no track | Is the helper program running? Messages are in `%LOCALAPPDATA%\Serato Companion\protokoll.txt`. |
| Phone does not read the QR code | Hold KEY until the background is white |
| Playlist does not open | Switch mobile data off for a moment and type `http://192.168.4.1/` |
| No end-of-track warning | Show Serato with two decks in the "Horizontal" view |

## Build it yourself
- Tests without a board and without Serato: `bash tests/run.sh`, on Windows also `python laptop/tests/test_trackende.py`
- Project page and demo: `pip install platformio==6.1.18 ziglang==0.15.2`, then `bash tools/build_web.sh` (`NO_FIRMWARE=1` leaves out the firmware) and `node tests/test_web.js site`
- After changes to `web/playlist.html` or the Wi-Fi name: `python tools/make_assets.py`, for new pictures of the page `python tools/make_page_images.py`
- After changes to the drawing code: `bash tools/build_wasm.sh` builds the display for the browser. GitHub does this itself on every push.
- Installer for Windows: `pip install pyinstaller==6.22.3`, [Inno Setup 6](https://jrsoftware.org/isinfo.php), then `installer/bauen.ps1`
- GitHub Actions checks and builds on every push to `main` and publishes the project page.

### Run the helper program from source
Only for your own changes, otherwise the installer is enough. You need [Python](https://www.python.org/downloads/windows/) 3.12 or later, no other packages. First quit the installed program with the icon next to the clock.
- **Start:** `laptop/start.bat`, options after it, for example `laptop/start.bat --warnung 30 --pause 5 --mit-ring --ohne-internet --ohne-zeichen`. `--help` lists them all. Standby light: `laptop/standby.bat`
- **Automatic start:** right-click `laptop/autostart.ps1`, "Run with PowerShell". Turn off: `powershell -ExecutionPolicy Bypass -File laptop/autostart.ps1 -Aus`
- Titles, covers and log are then in `privat/`.

## Origin and licences
- Display pins, buttons and canvas: own projects `esp32-claude-usage` and `esp32-mini-cpu` (MIT)
- [LovyanGFX](https://github.com/lovyan03/LovyanGFX) (FreeBSD), JPEG decoder [TJpgDec](http://elm-chan.org/fsw/tjpgd/00index.html) by ChaN as modified in LovyanGFX (`playlist_display/tjpgd.c`), Raleway font (SIL OFL 1.1, `tools/fonts/Raleway-OFL.txt`)
- Pointer to the history location: [serato-connect](https://github.com/chrisle/serato-connect) (MIT), no code used
- Titles and covers: search by Deezer and Apple (iTunes). Covers belong to their rights holders and are not in the repository.
- **Apple allows covers from its search only to promote content of its store.** Before a public event, check for yourself whether you may show them, or turn off "Titles and covers online" in the settings.
- Project page, browser installation and build: own projects `esp32-retro-clock` and `esp32-mini-cpu` (MIT), [ESP Web Tools](https://github.com/esphome/esp-web-tools) (Apache 2.0, `web/ewt/`)
- Installer: [Python](https://www.python.org/) (PSF licence), [PyInstaller](https://pyinstaller.org/) (GPL with an exception for built programs), [Inno Setup](https://jrsoftware.org/isinfo.php)
- This project: [MIT](LICENSE)
- Serato, Pioneer DJ, AlphaTheta, Spotify, Deezer, Apple Music, YouTube Music and Amazon Music are trademarks of their owners. The project is not affiliated with any of them.

Brief and findings (German): [`STARTAUFTRAG.md`](STARTAUFTRAG.md), controller signals (German): [`docs/DDJ-S1-Signale.md`](docs/DDJ-S1-Signale.md)
