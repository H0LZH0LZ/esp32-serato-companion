// Taste (low-aktiv) mit Entprellung. Lang gedrueckt und Doppelklick bedeuten dasselbe (Wunsch des Nutzers).
// Lang wird schon beim Halten gemeldet, kurz erst, wenn kein zweiter Klick mehr kommt.
#pragma once
#include <stdint.h>
#include "config.h"

enum class ButtonEvent : uint8_t { None, Short, Long };

class Button {
public:
  explicit Button(int pin) : pin_(pin) {}
  void begin();
  ButtonEvent poll(uint32_t now);

  // Ohne Hardware, darum am PC pruefbar: down = Taste ist gerade gedrueckt
  ButtonEvent step(bool down, uint32_t now) {
    if (down != lastRaw_) {
      lastRaw_ = down;
      lastChange_ = now;
    }
    // Zustand erst uebernehmen, wenn er BTN_DEBOUNCE_MS stabil war
    if (down != stable_ && now - lastChange_ >= BTN_DEBOUNCE_MS) {
      stable_ = down;
      if (stable_) {
        pressStart_ = now;
        done_ = waiting_;                        // zweiter Druck kurz nach dem ersten: Doppelklick
        if (waiting_) { waiting_ = false; return ButtonEvent::Long; }
      } else if (!done_) {
        waiting_ = true;
        released_ = now;
      }
    }
    if (stable_ && !done_ && now - pressStart_ >= BTN_LONG_MS) {
      done_ = true;
      return ButtonEvent::Long;
    }
    if (waiting_ && !stable_ && !lastRaw_ && now - released_ >= BTN_DOUBLE_MS) {
      waiting_ = false;
      return ButtonEvent::Short;
    }
    return ButtonEvent::None;
  }

private:
  int      pin_;
  bool     stable_ = false, lastRaw_ = false, done_ = false, waiting_ = false;
  uint32_t lastChange_ = 0, pressStart_ = 0, released_ = 0;
};
