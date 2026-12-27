// Cover (JPEG) in Bildpunkte umrechnen. Kennt kein Arduino.
#pragma once
#include <stddef.h>
#include <stdint.h>

namespace sc {

constexpr int COVER_SIZE = 160;                  // wie COVER in laptop/songinfo.py

// out: COVER_SIZE x COVER_SIZE Punkte RGB565. false: kaputt oder zu gross
bool decodeCover(const uint8_t* jpeg, size_t size, uint16_t* out);

}  // namespace sc
