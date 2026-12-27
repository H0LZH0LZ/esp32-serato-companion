// Das Board am PC: unveraenderter Firmware-Code (feed, screen), dazu der Ablauf aus loop() in playlist_display.ino.
// Jede Nachricht auf stdin und stdout: Art (1 Byte), Laenge (4 Byte, klein zuerst), Inhalt. Auf jede folgt genau eine Antwort.
//   U Bytes vom USB -> Antwort des Boards   P Bild als RGB565   J Liste als JSON   B Taste BOOT kurz   L BOOT lang   K Taste KEY kurz   E KEY lang   C Kennung -> Cover
#include <fcntl.h>
#include <stdio.h>
#ifdef _WIN32
#include <io.h>
#endif
#include <chrono>
#include <deque>
#include <utility>
#include "../playlist_display/config.h"
#include "../playlist_display/feed.h"
#include "../playlist_display/screen.h"

static uint32_t millis() {
  static const auto start = std::chrono::steady_clock::now();
  return uint32_t(std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - start).count());
}

int main() {
#ifdef _WIN32
  _setmode(0, _O_BINARY);
  _setmode(1, _O_BINARY);
#endif
  static uint16_t picture[sc::W * sc::H];
  sc::Feed feed;
  sc::View view;
  sc::Motion motion = sc::Motion::None;
  std::deque<std::pair<std::string, std::string>> covers;
  uint8_t head[5];
  while (fread(head, 1, 5, stdin) == 5) {
    std::string in(head[1] | head[2] << 8 | head[3] << 16, '\0'), out;
    if (!in.empty() && fread(&in[0], 1, in.size(), stdin) != in.size()) break;
    const bool live = feed.live(millis(), PC_LOST_MS);
    switch (head[0]) {
      case 'U':
        for (unsigned char c : in) {
          out += feed.push(c, millis());
          std::string id, jpeg;
          if (feed.takeCover(id, jpeg)) {
            covers.push_back({id, jpeg});
            if (covers.size() > COVERS) covers.pop_front();
          }
        }
        break;
      case 'P':
        view.now = millis();
        view.show(live ? feed.list().title : "", live ? feed.list().artist : "", view.now);
        {
          static uint16_t pixels[sc::COVER_SIZE * sc::COVER_SIZE];
          static std::string shown;
          const std::string id = live ? feed.list().cover() : "";
          if (id != shown || id.empty()) {
            shown.clear();
            for (const auto& c : covers)
              if (c.first == id && sc::decodeCover(reinterpret_cast<const uint8_t*>(c.second.data()), c.second.size(), pixels)) shown = id;
          }
          view.cover = shown.empty() ? nullptr : pixels;
        }
        view.covers = feed.list().anyCover();
        if (!live || !feed.time(view.now, view.at, view.length)) view.length = 0;
        view.turn(view.now, ADDRESS_MS, ADDRESS_MAX_MS, motion);
        motion = sc::draw(picture, view);
        out.assign(reinterpret_cast<const char*>(picture), sizeof(picture));
        break;
      case 'J': out = feed.list().json(live); break;
      case 'B': view.choose(view.mode + 1, millis()); break;
      case 'K': view.lang = (view.lang + 1) % 3; break;
      case 'L': view.choose(sc::View::AUTO, millis()); break;
      case 'E': view.tone = (view.tone + 1) % 4; break;
      case 'C': for (const auto& c : covers) if (c.first == in) out = c.second; break;
    }
    const uint32_t n = uint32_t(out.size());
    const uint8_t answer[5] = {head[0], uint8_t(n), uint8_t(n >> 8), uint8_t(n >> 16), uint8_t(n >> 24)};
    fwrite(answer, 1, 5, stdout);
    fwrite(out.data(), 1, n, stdout);
    fflush(stdout);
  }
}
