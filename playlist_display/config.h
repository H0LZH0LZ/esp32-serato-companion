// Feste Vorgaben
#pragma once
#include <stddef.h>
#include <stdint.h>

#define FIRMWARE_VERSION "0.4.0"
// Grundversion, die letzte Stelle zaehlt der Bau selbst hoch: tools/version.py
#ifdef BUILD_VERSION
#define VERSION_TEXT_(x) #x
#define VERSION_TEXT(x) VERSION_TEXT_(x)
#undef FIRMWARE_VERSION
#define FIRMWARE_VERSION VERSION_TEXT(BUILD_VERSION)
#endif

// Name des WLANs fuer die Gaeste, ohne Passwort. Nach einer Aenderung tools/make_assets.py
// laufen lassen, der Name steckt im QR-Code.
#define AP_NAME "Playlist"
#define AP_ADDRESS "192.168.4.1"
#define AP_HOST "playlist"                       // im WLAN des Boards: http://playlist.local
static constexpr int AP_GUESTS = 10;             // mehr kann der ESP32-S3 nicht gleichzeitig

static constexpr size_t   COVERS = 250;          // Cover im Speicher, wie PLATZ in laptop/anzeige.py
static constexpr size_t   COVER_BYTES = 5000000; // hoechstens so viel vom PSRAM (8 MB); ein Cover hat rund 7 KB
static constexpr uint32_t PC_LOST_MS = 15000;    // so lange kein Lebenszeichen: PC gilt als weg
static constexpr uint32_t ADDRESS_MS = 6000;     // Wechsel: QR-Code mit Name, QR-Code mit IP-Adresse, Cover
static constexpr uint32_t ADDRESS_MAX_MS = 20000; // laeuft ein Text, wartet der Wechsel darauf, hoechstens so lange
static constexpr uint32_t FRAME_MS = 30;         // Lauftext
static constexpr uint8_t  BRIGHTNESS = 200;

// Tasten, Zeiten in ms
static constexpr uint32_t BTN_DEBOUNCE_MS = 30;
static constexpr uint32_t BTN_LONG_MS     = 700;
static constexpr uint32_t BTN_DOUBLE_MS   = 300;   // so lange nach dem Loslassen zaehlt ein zweiter Druck als Doppelklick
