// Bild auf dem Display: links der QR-Code, rechts Titel und Interpret, oder nur der laufende Song in gross. Kennt kein Arduino.
#pragma once
#include <string>
#include "canvas.h"

namespace sc {

struct View {
  std::string title, artist;
  bool english = false;
  bool song = false;        // nur der laufende Song, gross, ohne QR-Code (Taste BOOT)
};

void draw(uint16_t* picture, const View& v);

}  // namespace sc
