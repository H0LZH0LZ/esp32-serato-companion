// Bild auf dem Display: links der QR-Code, rechts Titel und Interpret, oder nur der laufende Song in gross. Kennt kein Arduino.
#pragma once
#include <string>
#include "canvas.h"
#include "cover.h"

namespace sc {

struct View {
  std::string title, artist;
  uint32_t now = 0, since = 0;                   // Zeit in ms, und seit wann dieser Song dasteht (fuer den Lauftext)
  void show(const std::string& t, const std::string& a, uint32_t ms) {
    if (t != title || a != artist) since = ms;
    title = t;
    artist = a;
  }
  bool english = false;
  const uint16_t* cover = nullptr;     // Cover des laufenden Songs, COVER_SIZE im Quadrat
  int  step = 0;            // 0 QR-Code mit playlist.local, 1 QR-Code mit IP-Adresse, 2 Cover
  bool turn(uint32_t now, uint32_t every) {      // wahr, wenn neu gezeichnet werden muss
    const int next = int(now / every % (cover ? 3 : 2));
    const bool changed = next != step;
    step = next;
    return changed && !song;
  }
  bool song = false;        // nur der laufende Song, gross, ohne QR-Code (Taste BOOT)
};

// wahr, wenn ein Text laeuft: Dann etwa 30 Mal je Sekunde neu zeichnen, mit neuem v.now
bool draw(uint16_t* picture, const View& v);

}  // namespace sc
