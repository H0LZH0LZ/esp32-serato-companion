// Browser-Demo: bindet den unveränderten Code der Firmware (USB-Empfang, Cover, Zeichnen) an JavaScript an.
// Gebaut von tools/build_web.sh, benutzt über web/playlist-view.js. Der Ablauf entspricht loop() in playlist_display.ino.
#include <deque>
#include <utility>
#include "../playlist_display/config.h"
#include "../playlist_display/feed.h"
#include "../playlist_display/screen.h"

#define EXPORT(name) extern "C" __attribute__((export_name(#name)))

static sc::Feed    feed;
static sc::View    view;
static sc::Motion  motion = sc::Motion::None;
static uint8_t     input[sc::Feed::MAX];
static uint16_t    picture[sc::W * sc::H], pixels[sc::COVER_SIZE * sc::COVER_SIZE];
static uint32_t    rgba[sc::W * sc::H];
static std::string answer, json;
static std::deque<std::pair<std::string, std::string>> covers;

EXPORT(buffer) uint8_t* buffer_() { return input; }
EXPORT(size) int size_() { return int(sizeof(input)); }

EXPORT(usb) const char* usb_(int n, double now) {      // Bytes vom PC, liefert die Antworten des Boards
  answer.clear();
  for (int i = 0; i < n && i < int(sizeof(input)); i++) {
    answer += feed.push(input[i], uint32_t(now));
    std::string id, jpeg;
    if (feed.takeCover(id, jpeg)) {
      covers.push_back({id, jpeg});
      if (covers.size() > 30) covers.pop_front();
    }
  }
  return answer.c_str();
}

EXPORT(list) const char* list_(double now) {           // das liefert das Board unter /api/liste
  json = feed.list().json(feed.live(uint32_t(now), PC_LOST_MS));
  return json.c_str();
}

EXPORT(press) void press_(int key, int longPress, double now) {
  if (!key) view.choose(longPress ? sc::View::AUTO : view.mode + 1, uint32_t(now));
  else if (longPress) view.tone = (view.tone + 1) % 4;
  else view.lang = (view.lang + 1) % 3;
}

EXPORT(set) void set_(int mode, int tone, int lang) {  // negative Werte bleiben, wie sie sind
  if (mode >= 0) { view.choose(mode, 1); view.noted = 0; }
  if (tone >= 0) view.tone = tone & 3;
  if (lang >= 0) view.lang = lang % 3;
}

EXPORT(frame) const uint32_t* frame_(double at) {
  const uint32_t now = uint32_t(at);
  const bool live = feed.live(now, PC_LOST_MS);
  view.now = now;
  view.show(live ? feed.list().title : "", live ? feed.list().artist : "", now);
  static std::string shown;
  const std::string id = live ? feed.list().cover() : "";
  if (id != shown || id.empty()) {
    shown.clear();
    for (const auto& c : covers)
      if (c.first == id && sc::decodeCover(reinterpret_cast<const uint8_t*>(c.second.data()), c.second.size(), pixels)) shown = id;
  }
  view.cover = shown.empty() ? nullptr : pixels;
  view.covers = feed.list().anyCover();
  if (!live || !feed.time(now, view.at, view.length)) view.length = 0;
  view.turn(now, ADDRESS_MS, ADDRESS_MAX_MS, motion);
  motion = sc::draw(picture, view);
  for (int i = 0; i < sc::W * sc::H; i++) {
    const sc::Rgb c = sc::unpack(picture[i]);
    rgba[i] = 0xFF000000u | uint32_t(c.b) << 16 | uint32_t(c.g) << 8 | c.r;
  }
  return rgba;
}
