#include "screen.h"
#include <initializer_list>
#include <utility>
#include <vector>
#include "config.h"
#include "fonts.h"
#include "qr_codes.h"

namespace sc {
namespace {

// Farben von Serato DJ Pro, abgelesen an der Oberflaeche
constexpr Rgb BACK = {0x11, 0x11, 0x11}, WHITE = {255, 255, 255}, SOFT = {0xC4, 0xC4, 0xC4};

// Zeichen ohne Vorlage (z. B. Emojis) weglassen, Leerraum zusammenfassen
std::string printable(const Font& f, const std::string& s) {
  std::string out;
  for (const char* p = s.c_str(); *p;) {
    const char* start = p;
    const uint32_t code = nextUtf8(p);
    if (code <= ' ' || code == 0xA0) { if (!out.empty() && out.back() != ' ') out += ' '; }
    else if (f.find(code)) out.append(start, p - start);
  }
  while (!out.empty() && out.back() == ' ') out.pop_back();
  return out;
}

int width(const Canvas& c, const Font& f, const std::string& s) { return c.textWidth(f, s.c_str()); }

size_t previous(const std::string& s, size_t end) {   // Anfang des Zeichens vor end
  do end--; while (end && (uint8_t(s[end]) & 0xC0) == 0x80);
  return end;
}

// Umbruch an Leerzeichen, zu lange Woerter mitten im Wort. false: passt nicht in max Zeilen
bool wrap(const Canvas& c, const Font& f, std::string s, int w, size_t max, std::vector<std::string>& out) {
  out.clear();
  while (!s.empty()) {
    size_t end = s.size();
    while (end && width(c, f, s.substr(0, end)) > w) {
      const size_t space = s.rfind(' ', end - 1);
      if (space == std::string::npos || !space) {
        do end = previous(s, end); while (end && width(c, f, s.substr(0, end)) > w);
        break;
      }
      end = space;
    }
    if (!end) return false;
    if (out.size() + 1 == max && end < s.size()) {    // letzte Zeile: kuerzen
      std::string last = s;
      while (!last.empty() && width(c, f, last + "…") > w) last.resize(previous(last, last.size()));
      while (!last.empty() && last.back() == ' ') last.pop_back();
      out.push_back(last + "…");
      return false;
    }
    out.push_back(s.substr(0, end));
    while (end < s.size() && s[end] == ' ') end++;
    s.erase(0, end);
  }
  return true;
}

// Ein Text in hoechstens zwei Zeilen. Passt er nicht, laeuft er in einer Zeile durch.
struct Block {
  std::vector<std::string> lines;
  const Font* font = nullptr;
  bool runs = false;
  int height() const { return int(lines.size()) * (font ? font->height : 0); }
};

// Der Reihe nach versuchen: Schrift und Zeilenzahl. Laufen tut er in der ersten Schrift.
Block fit(const Canvas& c, const std::string& s, int w, std::initializer_list<std::pair<const Font*, int>> tries) {
  Block b;
  if (s.empty()) return b;
  for (const auto& t : tries) {
    b.font = t.first;
    if (wrap(c, *b.font, printable(*b.font, s), w, size_t(t.second), b.lines)) return b;
  }
  b.font = tries.begin()->first;
  b.lines.assign(1, printable(*b.font, s));
  b.runs = true;
  return b;
}

int put(Canvas& c, const Block& b, int x, int y, int w, Rgb color, uint32_t age) {
  constexpr uint32_t WAIT = 2500, SPEED = 32;     // ms Pause vor jeder Runde, Punkte je Sekunde
  constexpr int GAP = 48;
  if (b.runs) {
    const int round = width(c, *b.font, b.lines[0]) + GAP;
    const uint32_t t = age % (WAIT + uint32_t(round) * 1000 / SPEED);
    const int shift = t < WAIT ? 0 : int((t - WAIT) * SPEED / 1000);
    c.clip0 = x;
    c.clip1 = x + w;
    c.text(*b.font, x - shift, y, b.lines[0].c_str(), color);
    c.text(*b.font, x - shift + round, y, b.lines[0].c_str(), color);
    c.clip0 = 0;
    c.clip1 = W;
    return y + b.font->height;
  }
  for (const auto& s : b.lines) { c.text(*b.font, x, y, s.c_str(), color); y += b.font->height; }
  return y;
}

// Durchgestrichener Lautsprecher: Gerade laeuft nichts
void drawSilence(Canvas& c) {
  const float cy = H / 2.f;
  c.roundRect(97, cy - 22, 40, 44, 5, SOFT, SOFT);
  for (int i = 0; i < 44; i++) {                 // Trichter, wird nach rechts breiter
    const float half = 20 + i * 0.86f;
    c.fill(128 + i, int(cy - half), 1, int(half * 2), SOFT);
  }
  for (int ring = 0; ring < 2; ring++) {         // zwei Schallwellen
    const float r = 26 + ring * 24;
    float px = 0, py = 0;
    for (int k = 0; k <= 20; k++) {
      const float a = (k / 10.f - 1) * 0.9f, x = 172 + r * cosf(a), y = cy + r * sinf(a);
      if (k) c.line(px, py, x, y, 8, SOFT);
      px = x;
      py = y;
    }
  }
  c.line(100, cy + 66, 224, cy - 66, 21, BACK);  // Abstand zum Strich
  c.line(100, cy + 66, 224, cy - 66, 9, WHITE);
}

// Titel und Interpret untereinander, mit weissem Balken links, in der Hoehe zwischen 0 und bottom mittig
bool pair(Canvas& c, const Block& title, const Block& artist, int x, int w, int bottom, int bar, uint32_t age) {
  const int gap = title.lines.empty() || artist.lines.empty() ? 0 : 6, high = title.height() + gap + artist.height();
  int y = (bottom - high) / 2;
  c.fill(x - bar * 3, y, bar, high, WHITE);
  y = put(c, title, x, y, w, WHITE, age) + gap;
  put(c, artist, x, y, w, SOFT, age);
  return title.runs || artist.runs;
}

}  // namespace

bool draw(uint16_t* picture, const View& v) {
  Canvas c(picture);
  c.fill(0, 0, W, H, BACK);
  const uint32_t age = v.now - v.since;
  const bool none = printable(FONT_L, v.title).empty() && printable(FONT_L, v.artist).empty();
  if (v.song) {                                  // nur der laufende Song, auch von weitem lesbar
    if (none) { drawSilence(c); return false; }
    const int x = 18, w = W - x - 12;
    return pair(c, fit(c, v.title, w, {{&FONT_XL, 2}, {&FONT_XM, 2}}), fit(c, v.artist, w, {{&FONT_L, 1}, {&FONT_M, 1}}), x, w, H, 4, age);
  }

  // QR-Code so gross wie moeglich. Der weisse Rand ist schmaler als die vier Module der Norm (Wunsch des Nutzers)
  constexpr int EDGE = 7;
  const uint8_t* bits = QR_WIFI;
  const int n = QR_WIFI_SIZE;
  const int m = (H - 4 - 2 * EDGE) / n, card = m * n + 2 * EDGE, top = (H - card) / 2;
  const bool art = v.step == 2 && v.cover;
  if (art) {
    const int edge = (H - COVER_SIZE) / 2;
    for (int y = 0; y < COVER_SIZE; y++) for (int x = 0; x < COVER_SIZE; x++)
      picture[(edge + y) * W + edge + x] = v.cover[y * COVER_SIZE + x];
  } else {
    for (int y = top; y < top + card; y++) for (int x = top; x < top + card; x++) picture[y * W + x] = 0xFFFF;
    for (int y = 0; y < n; y++) for (int x = 0; x < n; x++) {
      const int i = y * n + x;
      if (!(bits[i >> 3] >> (7 - (i & 7)) & 1)) continue;
      for (int b = 0; b < m; b++) for (int a = 0; a < m; a++)
        picture[(top + EDGE + y * m + b) * W + top + EDGE + x * m + a] = 0;
    }
  }

  const int x = top + card + 14, w = W - x - 6, foot = H - FONT_S.height - 4;
  // Unten die Adresse zum Eintippen, falls ein Handy die Playlist nach dem Verbinden nicht von selbst oeffnet
  if (!art) c.text(FONT_S, x, foot, v.step == 1 ? "http://" AP_ADDRESS : "http://" AP_HOST ".local", SOFT);
  const std::string title = none ? "Playlist" : v.title;
  const std::string artist = none ? (v.english ? "Scan the code" : "Code scannen") : v.artist;
  return pair(c, fit(c, title, w, {{&FONT_XM, 1}}), fit(c, artist, w, {{&FONT_M, 1}, {&FONT_S, 2}}), x, w, art ? H : foot, 2, age);
}

}  // namespace sc
