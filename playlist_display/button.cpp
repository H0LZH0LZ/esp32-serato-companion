#include "button.h"
#include <Arduino.h>

void Button::begin() { pinMode(pin_, INPUT_PULLUP); }

ButtonEvent Button::poll(uint32_t now) { return step(digitalRead(pin_) == LOW, now); }
