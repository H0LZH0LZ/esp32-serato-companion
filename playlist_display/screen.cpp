#include "screen.h"
#include <vector>
#include "fonts.h"
#include "qr_codes.h"

namespace sc {
namespace {

// Farben von Serato DJ Pro, abgelesen an der Oberflaeche
constexpr Rgb BACK = {0x11, 0x11, 0x11}, WHITE = {255, 255, 255}, SOFT = {0xC4, 0xC4, 0xC4}, BLUE = {0x00, 0x67, 0xA9};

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

}  // namespace

void draw(uint16_t* picture, const View& v) {
  Canvas c(picture);
  c.fill(0, 0, W, H, BACK);

  // QR-Code: weisse Karte mit vier Modulen Rand, so gross wie moeglich
  const uint8_t* bits = v.address ? QR_ADDRESS : QR_WIFI;
  const int n = v.address ? QR_ADDRESS_SIZE : QR_WIFI_SIZE;
  const int m = (H - 4) / (n + 8), card = m * (n + 8), top = (H - card) / 2;
  for (int y = top; y < top + card; y++) for (int x = top; x < top + card; x++) picture[y * W + x] = 0xFFFF;
  for (int y = 0; y < n; y++) for (int x = 0; x < n; x++) {
    const int i = y * n + x;
    if (!(bits[i >> 3] >> (7 - (i & 7)) & 1)) continue;
    for (int b = 0; b < m; b++) for (int a = 0; a < m; a++)
      picture[(top + (y + 4) * m + b) * W + top + (x + 4) * m + a] = 0;
  }

  const int left = top + card + 12, w = W - left - 6;
  std::string title = printable(FONT_L, v.title), artist = printable(FONT_S, v.artist);
  if (v.address) {
    title = AP_ADDRESS_TEXT;
    artist = v.english ? "Page for guests on this Wi-Fi" : "Seite für Gäste in diesem WLAN";
  } else if (title.empty() && artist.empty()) {
    title = "Playlist";
    artist = v.english ? "Scan the code" : "Code scannen";
  }
  std::vector<std::string> big, small;
  const Font* f = &FONT_L;
  if (!wrap(c, *f, title, w, 4, big)) wrap(c, *(f = &FONT_M), title, w, 5, big);
  wrap(c, FONT_S, artist, w, 2, small);
  const int gap = small.empty() || big.empty() ? 0 : 8;
  int y = (H - int(big.size()) * f->height - gap - int(small.size()) * FONT_S.height) / 2;
  c.fill(left - 6, y, 2, H - 2 * y, BLUE);
  for (const auto& s : big)   { c.text(*f, left + 2, y, s.c_str(), WHITE); y += f->height; }
  y += gap;
  for (const auto& s : small) { c.text(FONT_S, left + 2, y, s.c_str(), SOFT); y += FONT_S.height; }
}

}  // namespace sc
