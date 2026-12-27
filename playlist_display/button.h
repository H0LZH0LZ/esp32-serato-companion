// Taste (low-aktiv) mit Entprellung. Kurz wird beim Loslassen gemeldet, lang schon beim Halten.
#pragma once
#include <stdint.h>

enum class ButtonEvent : uint8_t { None, Short, Long };

class Button {
public:
  explicit Button(int pin) : pin_(pin) {}
  void begin();
  ButtonEvent poll(uint32_t now);

private:
  int      pin_;
  bool     stable_ = false, lastRaw_ = false, longFired_ = false;
  uint32_t lastChange_ = 0, pressStart_ = 0;
};
