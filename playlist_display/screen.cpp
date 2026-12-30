#include "screen.h"
#include <stdio.h>
#include <algorithm>
#include <initializer_list>
#include <utility>
#include <vector>
#include "config.h"
#include "feed.h"
#include "fonts.h"
#include "qr_codes.h"

namespace sc {
namespace {

// Farben von Serato DJ Pro, abgelesen an der Oberflaeche; hell davon abgeleitet, wie auf der Playlist-Seite
struct Theme { Rgb back, fore, soft; };
constexpr Theme DARK = {{0x11, 0x11, 0x11}, {255, 255, 255}, {0xC4, 0xC4, 0xC4}}, LIGHT = {{255, 255, 255}, {0x11, 0x11, 0x11}, {0x44, 0x44, 0x44}},
                GREY = {{0x48, 0x48, 0x48}, {255, 255, 255}, {0xDC, 0xDC, 0xDC}};
Theme look = DARK;                               // beide gelten fuer das Bild, das draw() gerade malt
const Strips* strips = nullptr;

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
  const Strip* strip = nullptr;                  // statt der Zeile: vom PC gemalt
  bool runs = false;
  int height() const { return int(lines.size()) * (font ? font->height : 0); }
};

// Neueste zuerst; height 0: egal wie hoch
const Strip* painted(const std::string& s, int height) {
  if (!strips || strips->empty() || s.empty()) return nullptr;
  const uint32_t text = crc32(s);
  for (auto i = strips->rbegin(); i != strips->rend(); ++i) if (i->text == text && (!height || i->h == height)) return &*i;
  return nullptr;
}

bool visible(const std::string& s) { return painted(s, 0) || !printable(FONT_L, s).empty(); }

// Der Reihe nach versuchen: Schrift und Zeilenzahl. Laufen tut er in der ersten Schrift.
Block fit(const Canvas& c, const std::string& s, int w, std::initializer_list<std::pair<const Font*, int>> tries) {
  Block b;
  if (s.empty()) return b;
  for (const auto& t : tries) {
    const Strip* p = painted(s, t.first->height);
    if (!p || (b.strip && p->w > w)) continue;   // passt keiner, laeuft der erste
    b.strip = p;
    b.font = t.first;
    b.runs = p->w > w;
    b.lines.assign(1, "");
    if (!b.runs) break;
  }
  if (b.strip) return b;
  for (const auto& t : tries) {
    b.font = t.first;
    if (wrap(c, *b.font, printable(*b.font, s), w, size_t(t.second), b.lines)) return b;
  }
  b.font = tries.begin()->first;
  b.lines.assign(1, printable(*b.font, s));
  b.runs = true;
  return b;
}

constexpr uint32_t WAIT = 2500, SPEED = 32;       // ms Pause vor jeder Runde, Punkte je Sekunde
constexpr int GAP = 48;

int roundOf(const Canvas& c, const Block& b) { return b.runs ? (b.strip ? b.strip->w : width(c, *b.font, b.lines[0])) + GAP : 0; }

// longest: Laenge der laengsten Runde. Titel und Interpret starten gemeinsam, der kuerzere wartet am Ende
int put(Canvas& c, const Block& b, int x, int y, int w, Rgb color, uint32_t age, int longest) {
  if (b.runs) {
    const int round = roundOf(c, b);
    const uint32_t t = age % (WAIT + uint32_t(longest) * 1000 / SPEED);
    int shift = t < WAIT ? 0 : int((t - WAIT) * SPEED / 1000);
    if (shift >= round) shift = 0;               // schon wieder am Anfang
    c.clip0 = x;
    c.clip1 = x + w;
    if (b.strip && b.strip->rtl) {               // Anfang rechts, laeuft nach rechts hinaus
      c.strip(*b.strip, x + w - b.strip->w + shift, y, color);
      c.strip(*b.strip, x + w - b.strip->w + shift - round, y, color);
    } else if (b.strip) {
      c.strip(*b.strip, x - shift, y, color);
      c.strip(*b.strip, x - shift + round, y, color);
    } else {
      c.text(*b.font, x - shift, y, b.lines[0].c_str(), color);
      c.text(*b.font, x - shift + round, y, b.lines[0].c_str(), color);
    }
    c.clip0 = 0;
    c.clip1 = W;
    return y + b.font->height;
  }
  if (b.strip) { c.strip(*b.strip, x, y, color); return y + b.font->height; }
  for (const auto& s : b.lines) { c.text(*b.font, x, y, s.c_str(), color); y += b.font->height; }
  return y;
}

// Lautsprecher mit X wie in Windows: Gerade laeuft nichts. Dieselben Punkte wie #still in web/playlist.html
void drawSilence(Canvas& c) {
  static const int8_t box[][2] = {{10, 46}, {30, 46}, {56, 22}, {56, 98}, {30, 74}, {10, 74}, {10, 46}};
  const float k = 1.2f, x0 = W / 2.f - 58 * k, y0 = H / 2.f - 60 * k;
  auto stroke = [&](int x1, int y1, int x2, int y2, Rgb color) {
    c.line(x0 + x1 * k, y0 + y1 * k, x0 + x2 * k, y0 + y2 * k, 9, color);
  };
  for (int i = 0; i < 6; i++) stroke(box[i][0], box[i][1], box[i + 1][0], box[i + 1][1], look.soft);
  stroke(78, 46, 106, 74, look.fore);
  stroke(78, 74, 106, 46, look.fore);
}

// Kein Cover: vier tanzende Balken, gross. Hoehen und Zeiten wie .eq in web/playlist.html
void drawEqualizer(Canvas& c, int x, int y, int size, uint32_t now) {
  static const uint16_t LONG[4] = {1100, 800, 1300, 950}, AHEAD[4] = {0, 500, 900, 300};      // ms: Dauer und Vorsprung
  static const float AT[5] = {0, .30f, .55f, .75f, 1}, HIGH[5] = {.25f, 1, .45f, .8f, .25f};  // Hoehe zu dieser Zeit
  const int unit = size / 25, wide = unit * 18, high = size * 3 / 4;                          // Balken 3 breit, Luecke 2
  const int left = x + (size - wide) / 2, base = y + (size + high) / 2;
  for (int i = 0; i < 4; i++) {
    const float t = float((now % LONG[i] + AHEAD[i]) % LONG[i]) / LONG[i];
    int k = 0;
    while (k < 3 && t >= AT[k + 1]) k++;
    float u = (t - AT[k]) / (AT[k + 1] - AT[k]);
    u = u * u * (3 - 2 * u);                     // sanft anfahren und bremsen
    const float h = high * (HIGH[k] + (HIGH[k + 1] - HIGH[k]) * u);
    c.roundRect(left + i * unit * 5, base - h, unit * 3, h, 4, look.fore, look.fore);
  }
}

// hours gilt fuer beide Zeiten zugleich, damit links und rechts immer gleich aussehen
std::string clockText(uint32_t ms, bool hours) {
  const unsigned s = ms / 1000;
  char t[24];
  if (hours) snprintf(t, sizeof(t), "%u:%02u:%02u", s / 3600, s / 60 % 60, s % 60);
  else snprintf(t, sizeof(t), "%u:%02u", s / 60, s % 60);
  return t;
}

// Unten: wie weit der Song ist, links die gespielte Zeit, rechts der Rest
void drawTime(Canvas& c, const View& v, int x, int w) {
  const uint32_t at = std::min(v.at, v.length);
  const int bar = H - 36, done = int(uint64_t(w) * at / v.length);
  c.fill(x, bar, w, 6, look.soft, 0.3f);
  c.fill(x, bar, done, 6, look.fore);
  const bool hours = v.length >= 3600000;
  const std::string rest = "-" + clockText((v.length - at + 999) / 1000 * 1000, hours);
  c.text(FONT_M, x, bar + 10, clockText(at, hours).c_str(), look.soft);
  c.text(FONT_M, x + w - width(c, FONT_M, rest), bar + 10, rest.c_str(), look.soft);
}

// Titel und Interpret untereinander, mit weissem Balken links, in der Hoehe zwischen 0 und bottom mittig
Motion pair(Canvas& c, const Block& title, const Block& artist, int x, int w, int bottom, int bar, uint32_t age) {
  const int gap = title.lines.empty() || artist.lines.empty() ? 0 : 6, high = title.height() + gap + artist.height();
  // In der Textansicht steht der Titel immer auf derselben Hoehe, egal wie gross der Interpret geschrieben ist
  int y = (bottom - (bar == 4 && gap ? title.height() + gap + FONT_L.height : high)) / 2;
  c.fill(x - bar * 3, y, bar, high, look.fore);
  const int longest = std::max(roundOf(c, title), roundOf(c, artist));
  y = put(c, title, x, y, w, look.fore, age, longest) + gap;
  put(c, artist, x, y, w, look.soft, age, longest);
  if (!longest) return Motion::None;
  return age % (WAIT + uint32_t(longest) * 1000 / SPEED) < WAIT ? Motion::Rest : Motion::Run;
}

}  // namespace

Motion draw(uint16_t* picture, const View& v) {
  strips = v.strips;
  look = v.white() ? LIGHT : v.grey() ? GREY : DARK;
  Canvas c(picture);
  c.fill(0, 0, W, H, look.back);
  const uint32_t age = v.now - v.since;
  // Titel nur aus Zeichen, die hier niemand malen kann: sagen, dass da einer waere
  static const char* const UNKNOWN[3] = {"Unknown title", "Unbekannter Titel", "Título desconocido"};
  const std::string name = v.title.find_first_not_of(" \t") == std::string::npos || visible(v.title) ? v.title : UNKNOWN[v.lang % 3];
  const bool none = !visible(name) && !visible(v.artist);
  if (v.mode == View::TEXT) {                                  // nur der laufende Song, auch von weitem lesbar
    const int x = 18, w = W - x - 12;
    if (v.hello && !v.length) c.text(FONT_S, x, H - FONT_S.height - 4, v.hello, look.soft);
    if (none) { drawSilence(c); return Motion::None; }
    if (v.length) drawTime(c, v, x, w);
    return pair(c, fit(c, name, w, {{&FONT_XL, 1}}), fit(c, v.artist, w, {{&FONT_L, 1}, {&FONT_M, 1}}), x, w, v.length ? H - 42 : H, 4, age);
  }

  // Links QR-Code oder Cover im selben Feld, damit der Text beim Wechsel nicht springt.
  // Um den Code bleibt der Hintergrund frei, das ist der ruhige Rand
  constexpr int M = 6, BOX = QR_WIFI_SIZE * M, X0 = 10, Y0 = (H - BOX) / 2;      // beide genau gleich gross
  const bool art = v.step == 2 && !none, dance = art && !v.cover;
  if (art && v.cover) {
    for (int y = 0; y < BOX; y++) for (int x = 0; x < BOX; x++) {      // verkleinern: zwischen vier Punkten mitteln
      const int fx = x * (COVER_SIZE - 1) * 16 / (BOX - 1), fy = y * (COVER_SIZE - 1) * 16 / (BOX - 1);
      const int a = fx >> 4, b = fy >> 4, u = fx & 15, w = fy & 15, a2 = std::min(a + 1, COVER_SIZE - 1), b2 = std::min(b + 1, COVER_SIZE - 1);
      const Rgb p[4] = {unpack(v.cover[b * COVER_SIZE + a]), unpack(v.cover[b * COVER_SIZE + a2]),
                        unpack(v.cover[b2 * COVER_SIZE + a]), unpack(v.cover[b2 * COVER_SIZE + a2])};
      const int k[4] = {(16 - u) * (16 - w), u * (16 - w), (16 - u) * w, u * w};
      int r = 0, g = 0, l = 0;
      for (int i = 0; i < 4; i++) { r += p[i].r * k[i]; g += p[i].g * k[i]; l += p[i].b * k[i]; }
      picture[(Y0 + y) * W + X0 + x] = packDither(x, y, r >> 8, g >> 8, l >> 8);
    }
  } else if (art) {
    drawEqualizer(c, X0, Y0, BOX, v.now);
  } else {
    // Schwarz und Grau: weisse Punkte. Sehr alte Handys lesen das nicht, dafuer gibt es Weiss
    const uint16_t dot = v.white() ? 0 : 0xFFFF;
    for (int y = 0; y < BOX; y++) for (int x = 0; x < BOX; x++) {
      const int i = y / M * QR_WIFI_SIZE + x / M;
      if (QR_WIFI[i >> 3] >> (7 - (i & 7)) & 1) picture[(Y0 + y) * W + X0 + x] = dot;
    }
  }

  const int x = X0 + BOX + 16, w = W - x - 6, foot = H - FONT_S.height - 4;
  // Unten die Adresse zum Eintippen, falls ein Handy die Playlist nach dem Verbinden nicht von selbst oeffnet
  static const char* const NOTES[3][3] = {{"Automatic", "Automatisch", "Automático"}, {"QR code", "QR-Code", "Código QR"}, {"Album cover", "Albumcover", "Portada"}};
  if (v.hello) c.text(FONT_S, x - 6, foot, v.hello, look.soft);
  else if (v.noted) c.text(FONT_S, x - 6, foot, NOTES[v.mode % 3][v.lang], look.fore);
  else c.text(FONT_S, x - 6, foot, v.step == 1 ? "http://" AP_ADDRESS "/" : "http://" AP_HOST ".local/", look.soft);
  const std::string title = none ? "Playlist" : name;
  const std::string artist = none ? (v.lang == 1 ? "Code scannen" : v.lang == 2 ? "Escanea el código" : "Scan the code") : v.artist;
  const Motion m = pair(c, fit(c, title, w, {{&FONT_XM, 1}}), fit(c, artist, w, {{&FONT_M, 1}, {&FONT_S, 2}}), x, w, foot, 2, age);
  return dance && m == Motion::None ? Motion::Rest : m;       // weiterzeichnen, ohne den Wechsel aufzuhalten
}

}  // namespace sc
