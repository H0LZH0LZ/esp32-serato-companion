// Bild auf dem Display: links der QR-Code, rechts Titel und Interpret. Kennt kein Arduino.
#pragma once
#include <string>
#include "canvas.h"

namespace sc {

struct View {
  std::string title, artist;
  bool english = false;
  bool address = false;     // QR-Code mit der Adresse statt mit dem WLAN (Taste BOOT)
};

void draw(uint16_t* picture, const View& v);

}  // namespace sc
