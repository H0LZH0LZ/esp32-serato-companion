#include "feed.h"
#include <stdio.h>
#include <stdlib.h>

namespace sc {

uint32_t crc32(const std::string& s) {
  uint32_t c = 0xFFFFFFFFu;
  for (unsigned char b : s) {
    c ^= b;
    for (int i = 0; i < 8; i++) c = c >> 1 ^ (c & 1 ? 0xEDB88320u : 0);
  }
  return ~c;
}

std::string Playlist::json(bool live) const {
  // Ohne PC weiss niemand, was laeuft: Dann nur die gespielten Songs zeigen
  return "{\"laufend\":" + (live ? now : std::string("null")) + ",\"gespielt\":" + played + "}";
}

static const char KEY[] = ",\"cover\":\"";              // in Titeln waere jedes " maskiert, darum eindeutig

bool Playlist::anyCover() const {
  for (const std::string* s : {&now, &played})
    for (size_t at = s->find(KEY); at != std::string::npos; at = s->find(KEY, at + 1))
      if (at + sizeof(KEY) - 1 < s->size() && (*s)[at + sizeof(KEY) - 1] != '"') return true;
  return false;
}

std::string Playlist::cover() const {
  const size_t at = now.rfind(KEY);
  if (at == std::string::npos) return "";
  const std::string id = now.substr(at + sizeof(KEY) - 1, 8);
  return id.size() == 8 && id.find('"') == std::string::npos ? id : "";
}

std::string Feed::push(uint8_t c, uint32_t now) {
  if ((left_ || !line_.empty()) && now - lastByte_ > 2000) {   // abgebrochen: von vorn
    left_ = 0;
    line_.clear();
  }
  lastByte_ = now;
  if (left_) {
    data_ += char(c);
    if (--left_) return data_.size() % BLOCK ? "" : "+\n";
    const bool ok = accept();
    data_ = std::string();                       // Speicher freigeben
    return ok ? "OK\n" : "ERR\n";
  }
  if (c != '\n') {
    if (c != '\r' && line_.size() < 40) line_ += char(c);
    return "";
  }
  const std::string answer = command(now);
  line_.clear();
  return answer;
}

std::string Feed::command(uint32_t now) {
  if (line_ == "SC?") return "SERATO-COMPANION 1\n";
  if (line_ == "SC!" || line_.compare(0, 4, "SC! ") == 0) {
    unsigned long at = 0, length = 0, runs = 0;
    if (sscanf(line_.c_str() + 3, "%lu %lu %lu", &at, &length, &runs) == 3 && length && length < 86400000ul) {
      uint32_t old, total;
      const bool known = time(now, old, total) && total == length && runs_ == (runs != 0);
      // Kleine Abweichungen uebergehen, sonst ruckelt die Anzeige
      if (!known || (old > at ? old - at : at - old) > 700) { at_ = uint32_t(at); atTime_ = now; }
      length_ = uint32_t(length);
      runs_ = runs != 0;
    } else length_ = 0;
    seen_ = true;
    lastSeen_ = now;
    char s[20];
    snprintf(s, sizeof(s), "HAVE %08lx\n", (unsigned long)crc_);
    return has_ ? s : "HAVE none\n";
  }
  const bool cover = line_.compare(0, 4, "COV ") == 0;
  if (cover || line_.compare(0, 4, "SC1 ") == 0) {
    size_t from = 4;
    coverId_.clear();
    if (cover) {
      coverId_ = line_.substr(4, 8);
      if (coverId_.find_first_not_of("0123456789abcdef") != std::string::npos || line_.size() < 14 || line_[12] != ' ') return "ERR\n";
      from = 13;
    }
    char* end;
    const unsigned long n = strtoul(line_.c_str() + from, &end, 10);
    if (*end != ' ' || !n || n > (cover ? MAX_COVER : MAX)) return "ERR\n";
    wanted_ = strtoul(end + 1, nullptr, 16);
    left_ = n;
    data_.clear();
    data_.reserve(n);
    return "+\n";
  }
  return "";
}

bool Feed::time(uint32_t now, uint32_t& at, uint32_t& length) const {
  if (!length_) return false;
  length = length_;
  const uint32_t moved = runs_ ? now - atTime_ : 0;
  at = at_ >= length || moved >= length - at_ ? length : at_ + moved;
  return true;
}

bool Feed::takeCover(std::string& id, std::string& jpeg) {
  if (coverDone_.empty()) return false;
  id.swap(coverDone_);
  jpeg.swap(cover_);
  coverDone_.clear();
  cover_ = std::string();
  return true;
}

bool Feed::accept() {
  if (crc32(data_) != wanted_) return false;
  if (!coverId_.empty()) {
    coverDone_ = coverId_;
    cover_.swap(data_);
    return true;
  }
  std::string part[4];
  size_t from = 0;
  for (int i = 0; i < 4; i++) {
    const size_t to = i < 3 ? data_.find('\n', from) : data_.size();
    if (to == std::string::npos) return false;
    part[i] = data_.substr(from, to - from);
    from = to + 1;
  }
  list_.title  = part[0];
  list_.artist = part[1];
  list_.now    = part[2];
  list_.played = part[3];
  crc_ = wanted_;
  has_ = changed_ = true;
  return true;
}

}  // namespace sc
