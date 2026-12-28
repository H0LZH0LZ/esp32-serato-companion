// Zeichenfläche: 320x170 Punkte RGB565 im Arbeitsspeicher. Kennt weder Arduino noch Display.
#pragma once
#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include "strips.h"

namespace sc {

constexpr int W = 320, H = 170;

struct Rgb { uint8_t r, g, b; };

inline float clampf(float x, float lo, float hi) { return x < lo ? lo : x > hi ? hi : x; }
inline int   clampi(int x, int lo, int hi) { return x < lo ? lo : x > hi ? hi : x; }

inline uint16_t pack(int r, int g, int b) { return uint16_t((r & 0xF8) << 8 | (g & 0xFC) << 3 | b >> 3); }
inline Rgb unpack(uint16_t p) {
  const int r = p >> 11, g = p >> 5 & 63, b = p & 31;
  return {uint8_t(r << 3 | r >> 2), uint8_t(g << 2 | g >> 4), uint8_t(b << 3 | b >> 2)};
}
// Mit Bayer-Muster gerastert, damit weiche Verläufe in RGB565 keine Stufen zeigen
inline uint16_t packDither(int x, int y, int r, int g, int b) {
  static const uint8_t M[16] = {0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5};
  const int t = M[(y & 3) * 4 + (x & 3)];
  r += t >> 1; g += t >> 2; b += t >> 1;
  return pack(r > 255 ? 255 : r, g > 255 ? 255 : g, b > 255 ? 255 : b);
}
inline Rgb mix(Rgb a, Rgb b, float t) {
  return {uint8_t(a.r + (b.r - a.r) * t), uint8_t(a.g + (b.g - a.g) * t), uint8_t(a.b + (b.b - a.b) * t)};
}

struct Glyph { uint16_t code; uint8_t w, h; int8_t x, y; uint8_t advance; uint32_t offset; };
struct Font {                       // 4 Bit Deckung je Punkt, erzeugt von tools/make_font.py
  const Glyph* glyphs; uint16_t count; uint8_t height, ascent; const uint8_t* bits;
  const Glyph* find(uint32_t code) const;
  int alpha(const Glyph& g, int x, int y) const {   // 0..15
    if (x < 0 || y < 0 || x >= g.w || y >= g.h) return 0;
    const uint8_t b = bits[g.offset + y * ((g.w + 1) >> 1) + (x >> 1)];
    return x & 1 ? b & 15 : b >> 4;
  }
};

uint32_t nextUtf8(const char*& s);

struct Canvas {
  uint16_t* px;
  int clip0 = 0, clip1 = W;           // text() malt nur in diesen Spalten
  explicit Canvas(uint16_t* p) : px(p) {}
  void blend(int x, int y, Rgb c, float a);
  void fill(int x, int y, int w, int h, Rgb c, float a = 1);
  void roundRect(float x, float y, float w, float h, float radius, Rgb top, Rgb bottom, float a = 1);
  void disc(float cx, float cy, float r, Rgb c, float a = 1);
  void line(float x0, float y0, float x1, float y1, float width, Rgb c, float a = 1);
  int  textWidth(const Font& f, const char* s) const;
  void text(const Font& f, int x, int y, const char* s, Rgb c, float a = 1);   // y = Oberkante
  void strip(const Strip& s, int x, int y, Rgb c);
};

// Abstand des Punktes zur Strecke
float segmentDistance(float px, float py, float x0, float y0, float x1, float y1);
// Abstand zum Rand eines Rechtecks mit runden Ecken, innen negativ
float roundRectDistance(float px, float py, float x, float y, float w, float h, float radius);

}  // namespace sc
