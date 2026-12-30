// Playlist-Display fuer das LILYGO T-Display-S3: QR-Code, Titel und Interpret.
//
//   Der QR-Code verbindet mit dem offenen WLAN des Boards, dort oeffnet sich die Playlist.
//   Die Songs schickt das Programm am PC per USB (laptop/companion.py, feed.h).
//   Gaeste koennen nichts steuern. Speichern koennen sie nur ihre eigenen Favoriten (favorites.h).
//
// BOOT kurz: naechste Ansicht: im Wechsel, QR-Code mit Titel, Cover mit Titel, nur der Titel in gross
// BOOT lang oder doppelt: zurueck zur wechselnden Ansicht
// KEY  kurz: Sprache des Displays, Englisch, Deutsch oder Spanisch
// KEY  lang oder doppelt: Hintergrund schwarz, grau, weiss, grau und wieder schwarz
#include <DNSServer.h>
#include <ESPmDNS.h>
#include <Preferences.h>
#include <WebServer.h>
#include <WiFi.h>
#include <esp_wifi.h>
#include <deque>
#include <memory>
#include "button.h"
#include "config.h"
#include "favorites.h"
#include "feed.h"
#include "lgfx_config.h"
#include "screen.h"
#include "webpage.h"

static LGFX              lcd;
static Button            bootButton(board::BTN_BOOT), keyButton(board::BTN_KEY);
static uint16_t*         picture = nullptr;
static sc::Feed          feed;                   // nur loop()
static SemaphoreHandle_t mutex;
static std::string       page = sc::Playlist().json(false);   // Antwort fuer die Webseite, unter mutex
static uint32_t          placeAt = 0, placeLength = 0;                // Stelle im Song fuer die Webseite, unter mutex
static bool              placeRuns = false;
struct Cover { std::string id; std::shared_ptr<uint8_t> jpeg; size_t size; };
static std::deque<Cover> covers;                 // aeltestes zuerst, unter mutex; die Bilder liegen im PSRAM
static WebServer         server(80);
static DNSServer         dns;

static void sendList() {
  xSemaphoreTake(mutex, portMAX_DELAY);
  const std::string copy = page;
  xSemaphoreGive(mutex);
  server.sendHeader("Cache-Control", "no-store");
  server.send_P(200, "application/json", copy.data(), copy.size());
}

// Nur Handys, die das Display aufgeklappt haben, fragen danach
static void sendPlace() {
  xSemaphoreTake(mutex, portMAX_DELAY);
  const uint32_t at = placeAt, length = placeLength;
  const bool runs = placeRuns;
  xSemaphoreGive(mutex);
  char s[64] = "null";
  if (length) snprintf(s, sizeof(s), "{\"ort\":%lu,\"laenge\":%lu,\"laeuft\":%s}", (unsigned long)at, (unsigned long)length, runs ? "true" : "false");
  server.sendHeader("Cache-Control", "no-store");
  server.send(200, "application/json", s);
}

static void sendPage() {
  server.sendHeader("Content-Encoding", "gzip");
  server.sendHeader("Cache-Control", "no-cache");
  server.send_P(200, "text/html; charset=utf-8", reinterpret_cast<const char*>(PAGE_GZ), PAGE_GZ_LEN);
}

static void sendFont() {
  server.sendHeader("Cache-Control", "max-age=86400");
  server.send_P(200, "font/woff2", reinterpret_cast<const char*>(FONT_WOFF2), FONT_WOFF2_LEN);
}

// Symbol und Name fuer den Startbildschirm am Handy
static void sendIcon() {
  server.sendHeader("Cache-Control", "max-age=86400");
  server.send_P(200, "image/png", reinterpret_cast<const char*>(ICON_PNG), ICON_PNG_LEN);
}

// Bereich "Display" der Seite: Zeichencode als WebAssembly, laeuft im Handy und steuert hier nichts
static void sendPacked(const char* type, const uint8_t* data, size_t size) {
  server.sendHeader("Content-Encoding", "gzip");
  server.sendHeader("Cache-Control", "max-age=3600");
  server.send_P(200, type, reinterpret_cast<const char*>(data), size);
}

static void sendManifest() {
  server.send_P(200, "application/manifest+json", reinterpret_cast<const char*>(MANIFEST), MANIFEST_LEN);
}

static void sendCover(const std::string& id) {
  std::shared_ptr<uint8_t> jpeg;
  size_t size = 0;
  xSemaphoreTake(mutex, portMAX_DELAY);
  for (const Cover& c : covers) if (c.id == id) { jpeg = c.jpeg; size = c.size; }
  xSemaphoreGive(mutex);
  if (!jpeg) {
    File kept = favorites::cover(id.c_str());    // von einem frueheren Abend
    if (!kept) { server.send(404, "text/plain", ""); return; }
    server.sendHeader("Cache-Control", "max-age=86400");
    server.streamFile(kept, "image/jpeg");
    return;
  }
  server.sendHeader("Cache-Control", "max-age=86400");
  server.send_P(200, "image/jpeg", reinterpret_cast<const char*>(jpeg.get()), size);
}

static void keepCover(const std::string& id, const std::string& jpeg) {
  // Nur im PSRAM: Der interne Speicher gehoert WLAN und Bild. Ohne Platz gibt es eben kein Cover.
  std::shared_ptr<uint8_t> data(static_cast<uint8_t*>(ps_malloc(jpeg.size())), free);
  if (!data) return;
  memcpy(data.get(), jpeg.data(), jpeg.size());
  xSemaphoreTake(mutex, portMAX_DELAY);
  covers.push_back({id, data, jpeg.size()});
  size_t used = 0;
  for (const Cover& c : covers) used += c.size;
  while (covers.size() > COVERS || used > COVER_BYTES) { used -= covers.front().size; covers.pop_front(); }
  xSemaphoreGive(mutex);
}

// Cover des laufenden Songs fuer das Display, nullptr ohne Cover
static const uint16_t* currentCover(const std::string& id) {
  static uint16_t* pixels = static_cast<uint16_t*>(ps_malloc(sc::COVER_SIZE * sc::COVER_SIZE * 2));
  static std::string shown;
  if (id.empty() || !pixels) return nullptr;
  if (id == shown) return pixels;
  std::shared_ptr<uint8_t> jpeg;
  size_t size = 0;
  xSemaphoreTake(mutex, portMAX_DELAY);
  for (const Cover& c : covers) if (c.id == id) { jpeg = c.jpeg; size = c.size; }
  xSemaphoreGive(mutex);
  shown.clear();
  if (!jpeg || !sc::decodeCover(jpeg.get(), size, pixels)) return nullptr;
  shown = id;
  return pixels;
}

static void sendFavorites() {
  const String json = favorites::load(server.client().remoteIP());
  server.sendHeader("Cache-Control", "no-store");
  if (json.isEmpty()) server.send(204); else server.send(200, "application/json", json);
}

static void keepFavorites() {
  const String json = server.arg("plain");
  const bool good = favorites::save(server.client().remoteIP(), json);
  server.send(good ? 204 : 400);
  if (!good) return;
  std::deque<Cover> wanted;                      // nur Zeiger kopieren, damit der Flash niemanden aufhaelt
  xSemaphoreTake(mutex, portMAX_DELAY);
  for (const Cover& c : covers) if (json.indexOf(c.id.c_str()) >= 0) wanted.push_back(c);
  xSemaphoreGive(mutex);
  for (const Cover& c : wanted) favorites::keepCover(c.id.c_str(), c.jpeg.get(), c.size);
}

// Handys fragen nach dem Verbinden eine bekannte Adresse ab. Die Umleitung laesst sie die Seite oeffnen.
static void redirect() {
  server.sendHeader("Location", "http://" AP_ADDRESS "/");
  server.sendHeader("Cache-Control", "no-store");
  server.send(302, "text/plain", "");
}

// Eigener Kern: Auch viele Gaeste bremsen Display und USB nicht
static void networkTask(void*) {
  favorites::begin();
  WiFi.mode(WIFI_AP);
  WiFi.softAP(AP_NAME, nullptr, 1, 0, AP_GUESTS);
  esp_wifi_set_inactive_time(WIFI_IF_AP, 60);    // Plaetze von Gaesten, die weg sind, schnell freigeben
  dns.start(53, "*", WiFi.softAPIP());           // beantwortet auch playlist.local fuer Handys, die normal danach fragen
  if (MDNS.begin(AP_HOST)) MDNS.addService("http", "tcp", 80);
  server.on("/", HTTP_GET, [] {
    const String host = server.hostHeader();
    if (host == AP_ADDRESS || host.equalsIgnoreCase(AP_HOST ".local")) sendPage(); else redirect();
  });
  server.on("/api/liste", HTTP_GET, sendList);
  server.on("/api/stelle", HTTP_GET, sendPlace);
  server.on("/api/version", HTTP_GET, [] { server.send(200, "application/json", "{\"art\":\"Firmware\",\"v\":\"" FIRMWARE_VERSION "\"}"); });
  server.on("/api/favoriten", HTTP_GET, sendFavorites);
  server.on("/api/favoriten", HTTP_POST, keepFavorites);
  server.on("/font.woff2", HTTP_GET, sendFont);
  server.on("/icon.png", HTTP_GET, sendIcon);
  server.on("/board.js", HTTP_GET, [] { sendPacked("text/javascript", BOARD_GZ, BOARD_GZ_LEN); });
  server.on("/display.wasm", HTTP_GET, [] { sendPacked("application/wasm", WASM_GZ, WASM_GZ_LEN); });
  server.on("/playlist.webmanifest", HTTP_GET, sendManifest);
  server.onNotFound([] {
    const String path = server.uri();
    if (path.startsWith("/cover/") && path.endsWith(".jpg")) sendCover(path.substring(7, path.length() - 4).c_str());
    else redirect();
  });
  server.begin();
  for (;;) {
    dns.processNextRequest();
    server.handleClient();
    vTaskDelay(1);
  }
}

void setup() {
  Serial.setRxBufferSize(4096);
  Serial.begin(115200);
  Serial.setTxTimeoutMs(50);                     // ohne PC nicht aufs Senden warten
  pinMode(board::LCD_POWER, OUTPUT);
  digitalWrite(board::LCD_POWER, HIGH);
  mutex = xSemaphoreCreateMutex();
  bootButton.begin();
  keyButton.begin();
  lcd.init();
  lcd.setRotation(1);
  lcd.fillScreen(TFT_BLACK);
  picture = static_cast<uint16_t*>(heap_caps_calloc(sc::W * sc::H, 2, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT));
  if (!picture) picture = static_cast<uint16_t*>(ps_calloc(sc::W * sc::H, 2));
  xTaskCreatePinnedToCore(networkTask, "network", 8192, nullptr, 1, nullptr, 0);
}

void loop() {
  static sc::View view;
  static bool first = true, wasLive = false;
  static sc::Motion motion = sc::Motion::None;
  static uint32_t drawn = 0;
  const uint32_t now = millis();
  bool redraw = first;

  if (first) {
    Preferences p;
    p.begin("playlist");
    view.lang = p.getUChar("lang", 0) % 3;
    view.tone = p.getUChar("tone", 0) % 4;
    view.choose(p.getUChar("view", 0), now);
    view.noted = 0;
    view.hello = "Firmware " FIRMWARE_VERSION;
    p.end();
  }
  for (int n = 0; n < 4096 && Serial.available(); n++) {
    const std::string answer = feed.push(uint8_t(Serial.read()), millis());
    std::string id, jpeg;
    if (feed.takeCover(id, jpeg)) keepCover(id, jpeg);
    if (!answer.empty()) Serial.write(reinterpret_cast<const uint8_t*>(answer.data()), answer.size());
  }
  const bool live = feed.live(millis(), PC_LOST_MS);
  if (feed.changed() || live != wasLive) {
    wasLive = live;
    const std::string json = feed.list().json(live);
    xSemaphoreTake(mutex, portMAX_DELAY);
    page = json;
    xSemaphoreGive(mutex);
    view.show(live ? feed.list().title : "", live ? feed.list().artist : "", now);
    view.cover  = currentCover(live ? feed.list().cover() : "");
    redraw = true;
  }
  const ButtonEvent boot = bootButton.poll(now);
  const ButtonEvent key = keyButton.poll(now);
  if (key != ButtonEvent::None || boot != ButtonEvent::None) {
    if (boot == ButtonEvent::Short) view.choose(view.mode + 1, now);
    if (boot == ButtonEvent::Long) view.choose(sc::View::AUTO, now);
    if (key == ButtonEvent::Long) view.tone = (view.tone + 1) % 4;
    if (key == ButtonEvent::Short) view.lang = (view.lang + 1) % 3;
    Preferences p;
    p.begin("playlist");
    p.putUChar("lang", uint8_t(view.lang));
    p.putUChar("tone", uint8_t(view.tone));
    p.putUChar("view", uint8_t(view.mode));
    p.end();
    redraw = true;
  }
  view.strips = &feed.strips();
  uint32_t at = 0, length = 0;
  if (!live || !feed.time(now, at, length)) length = 0;
  xSemaphoreTake(mutex, portMAX_DELAY);
  placeAt = at;
  placeLength = length;
  placeRuns = feed.runs();
  xSemaphoreGive(mutex);
  if (view.mode == sc::View::TEXT && (at / 500 != view.at / 500 || length != view.length)) redraw = true;
  view.at = at;
  view.length = length;
  redraw |= view.turn(now, ADDRESS_MS, ADDRESS_MAX_MS, motion);
  if ((redraw || (motion != sc::Motion::None && now - drawn >= FRAME_MS)) && picture) {
    view.now = drawn = now;
    motion = sc::draw(picture, view);
    lcd.pushImage(0, 0, sc::W, sc::H, reinterpret_cast<const lgfx::rgb565_t*>(picture));
    if (first) lcd.setBrightness(BRIGHTNESS);
  }
  first = false;
  delay(2);
}
