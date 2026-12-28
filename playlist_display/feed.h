// Nimmt die Playlist per USB vom PC entgegen (Protokoll: laptop/anzeige.py). Kennt kein Arduino.
#pragma once
#include <stdint.h>
#include <string>
#include "strips.h"

namespace sc {

uint32_t crc32(const std::string& s);

struct Playlist {
  std::string title, artist;                     // laufender Song, leer = keiner
  std::string now = "null", played = "[]";       // fertiges JSON fuer die Webseite
  std::string json(bool live) const;
  std::string cover() const;                     // Kennung des Covers zum laufenden Song oder ""
};

class Feed {
public:
  static constexpr size_t MAX = 60000, MAX_COVER = 30000, STRIPS = 8, BLOCK = 1024;
  // Ein Byte vom PC; liefert die Antwort oder "" . changed() ist danach einmal wahr, wenn eine neue Liste da ist.
  std::string push(uint8_t c, uint32_t now);
  bool changed() { const bool c = changed_; changed_ = false; return c; }
  // Wahr, wenn ein neues Cover angekommen ist; jpeg wird uebergeben, nicht kopiert
  bool takeCover(std::string& id, std::string& jpeg);
  bool idle() const { return !left_ && line_.empty(); }      // zwischen zwei Nachrichten
  bool live(uint32_t now, uint32_t timeout) const { return seen_ && now - lastSeen_ < timeout; }
  const Playlist& list() const { return list_; }
  const Strips& strips() const { return strips_; }           // die letzten STRIPS Stueck
  // Stelle und Laenge des laufenden Songs in ms; zaehlt zwischen zwei Meldungen selbst weiter. false = unbekannt
  bool time(uint32_t now, uint32_t& at, uint32_t& length) const;
  bool runs() const { return runs_; }

private:
  std::string command(uint32_t now);
  bool        accept();
  bool        acceptStrip();
  Playlist    list_;
  Strips      strips_;
  bool        strip_ = false;                    // gerade kommt ein Streifen, sonst Cover oder Liste
  std::string line_, data_, coverId_, coverDone_, cover_;
  uint32_t    crc_ = 0, wanted_ = 0, lastByte_ = 0, lastSeen_ = 0;
  size_t      left_ = 0;
  uint32_t    at_ = 0, length_ = 0, atTime_ = 0;
  bool        runs_ = false;
  bool        changed_ = false, seen_ = false, has_ = false;
};

}  // namespace sc
