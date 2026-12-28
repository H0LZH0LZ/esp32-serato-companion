// Zeilen in Schriften, die das Board nicht hat (Hebraeisch, Arabisch, Chinesisch ...): fertig gemalt vom PC, siehe laptop/schrift.py
#pragma once
#include <stdint.h>
#include <deque>
#include <string>

namespace sc {

struct Strip {
  uint32_t    text = 0;                          // crc32 des ganzen Textes
  uint16_t    w = 0;
  uint8_t     h = 0;                             // so hoch wie die Schrift, die er ersetzt
  bool        rtl = false;                       // von rechts nach links: laeuft andersherum durch
  std::string bits;                              // 4 Bit Deckung je Punkt wie in fonts.h
  int alpha(int x, int y) const {
    const uint8_t b = uint8_t(bits[size_t(y) * ((w + 1) >> 1) + (x >> 1)]);
    return x & 1 ? b & 15 : b >> 4;
  }
};
using Strips = std::deque<Strip>;

}  // namespace sc
