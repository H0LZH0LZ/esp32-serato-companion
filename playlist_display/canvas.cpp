#include "canvas.h"

namespace sc {

const Glyph* Font::find(uint32_t code) const {
  int lo = 0, hi = count - 1;
  while (lo <= hi) {
    const int m = (lo + hi) / 2;
    if (glyphs[m].code == code) return &glyphs[m];
    if (glyphs[m].code < code) lo = m + 1; else hi = m - 1;
  }
  return nullptr;
}

uint32_t nextUtf8(const char*& s) {
  const uint8_t c = uint8_t(*s++);
  if (c < 0x80) return c;
  const int more = c >= 0xF0 ? 3 : c >= 0xE0 ? 2 : c >= 0xC0 ? 1 : 0;
  if (!more) return '?';
  uint32_t v = c & (0x3F >> more);
  for (int i = 0; i < more; i++) {
    if ((uint8_t(*s) & 0xC0) != 0x80) return '?';
    v = v << 6 | (uint8_t(*s++) & 0x3F);
  }
  return v;
}

float segmentDistance(float px, float py, float x0, float y0, float x1, float y1) {
  const float dx = x1 - x0, dy = y1 - y0, l = dx * dx + dy * dy;
  const float t = l > 0 ? clampf(((px - x0) * dx + (py - y0) * dy) / l, 0, 1) : 0;
  const float ex = px - x0 - t * dx, ey = py - y0 - t * dy;
  return sqrtf(ex * ex + ey * ey);
}

float roundRectDistance(float px, float py, float x, float y, float w, float h, float radius) {
  const float qx = fabsf(px - x - w / 2) - w / 2 + radius, qy = fabsf(py - y - h / 2) - h / 2 + radius;
  const float ox = qx > 0 ? qx : 0, oy = qy > 0 ? qy : 0, in = qx > qy ? qx : qy;
  return sqrtf(ox * ox + oy * oy) + (in < 0 ? in : 0) - radius;
}

void Canvas::blend(int x, int y, Rgb c, float a) {
  if (x < 0 || y < 0 || x >= W || y >= H || a <= 0) return;
  uint16_t& p = px[y * W + x];
  if (a >= 1) { p = packDither(x, y, c.r, c.g, c.b); return; }
  const Rgb m = mix(unpack(p), c, a);
  p = pack(m.r, m.g, m.b);
}

void Canvas::fill(int x, int y, int w, int h, Rgb c, float a) {
  for (int j = y; j < y + h; j++) for (int i = x; i < x + w; i++) blend(i, j, c, a);
}

void Canvas::roundRect(float x, float y, float w, float h, float radius, Rgb top, Rgb bottom, float a) {
  for (int j = int(floorf(y)); j < y + h; j++) {
    const Rgb c = mix(top, bottom, clampf((j + .5f - y) / h, 0, 1));
    for (int i = int(floorf(x)); i < x + w; i++)
      blend(i, j, c, a * clampf(.5f - roundRectDistance(i + .5f, j + .5f, x, y, w, h, radius), 0, 1));
  }
}

void Canvas::disc(float cx, float cy, float r, Rgb c, float a) {
  for (int j = int(cy - r - 1); j <= cy + r + 1; j++)
    for (int i = int(cx - r - 1); i <= cx + r + 1; i++) {
      const float dx = i + .5f - cx, dy = j + .5f - cy;
      blend(i, j, c, a * clampf(r + .5f - sqrtf(dx * dx + dy * dy), 0, 1));
    }
}

void Canvas::line(float x0, float y0, float x1, float y1, float width, Rgb c, float a) {
  const float r = width / 2;
  const float xa = x0 < x1 ? x0 : x1, xb = x0 < x1 ? x1 : x0, ya = y0 < y1 ? y0 : y1, yb = y0 < y1 ? y1 : y0;
  for (int j = int(ya - r - 1); j <= yb + r + 1; j++)
    for (int i = int(xa - r - 1); i <= xb + r + 1; i++)
      blend(i, j, c, a * clampf(r + .5f - segmentDistance(i + .5f, j + .5f, x0, y0, x1, y1), 0, 1));
}

int Canvas::textWidth(const Font& f, const char* s) const {
  int w = 0;
  while (*s) {
    const Glyph* g = f.find(nextUtf8(s));
    if (!g) g = f.find('?');
    if (g) w += g->advance;
  }
  return w;
}

void Canvas::text(const Font& f, int x, int y, const char* s, Rgb c, float a) {
  while (*s) {
    const Glyph* g = f.find(nextUtf8(s));
    if (!g) g = f.find('?');
    if (!g) continue;
    for (int j = 0; j < g->h; j++)
      for (int i = 0; i < g->w; i++) {
        const int v = f.alpha(*g, i, j);
        const int at = x + g->x + i;
        if (v && at >= clip0 && at < clip1) blend(at, y + g->y + j, c, a * v / 15);
      }
    x += g->advance;
  }
}

void Canvas::strip(const Strip& s, int x, int y, Rgb c) {
  const int from = clip0 > x ? clip0 - x : 0, to = clip1 - x < s.w ? clip1 - x : s.w;
  for (int j = 0; j < s.h; j++)
    for (int i = from; i < to; i++)
      if (const int v = s.alpha(i, j)) blend(x + i, y + j, c, v / 15.f);
}

}  // namespace sc
