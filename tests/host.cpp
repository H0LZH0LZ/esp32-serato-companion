// Der unveraenderte Firmware-Code (feed, screen) am PC: spricht auf stdin/stdout das USB-Protokoll.
//   host                    wie das Board; Ende mit EOF
//   host bild <datei> <titel> <interpret> [en] [adresse]   schreibt das Display-Bild als RGB565
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#ifdef _WIN32
#include <io.h>
#endif
#include "../playlist_display/feed.h"
#include "../playlist_display/screen.h"

static uint16_t picture[sc::W * sc::H];

static std::string readFile(const char* name) {     // Texte aus Dateien: Windows verdirbt Umlaute in Argumenten
  std::string s;
  if (FILE* f = fopen(name, "rb")) { for (int c; (c = fgetc(f)) != EOF;) s += char(c); fclose(f); }
  return s;
}

// Zufallsdaten, Abbrueche und Ueberlauf der Uhr: Danach muss eine richtige Liste immer noch ankommen
static int stress() {
  sc::Feed feed;
  uint32_t seed = 12345, now = 0xFFFF0000u;        // millis() laeuft waehrend des Tests ueber
  auto rnd = [&] { seed ^= seed << 13; seed ^= seed >> 17; return seed ^= seed << 5; };
  auto say = [&](const std::string& s) { std::string a; for (unsigned char c : s) a += feed.push(c, now); return a; };
  static const char* PARTS[] = {"SC1 ", "SC!", "SC?", "COV ", "00000001 ", "5 ", "60000 ", "-1 ", "4294967296 ", "\n", " ", "ffffffff"};
  for (int round = 0; round < 3000; round++) {
    std::string junk;
    for (int n = rnd() % 60; n-- > 0;) junk += rnd() % 3 ? std::string(PARTS[rnd() % 12]) : std::string(1, char(rnd()));
    say(junk);
    now += 2001;                                   // Pause: angefangene Uebertragung verfaellt
    const std::string body = "T" + std::to_string(round) + "\nI\nnull\n[]";
    char head[40];
    snprintf(head, sizeof(head), "SC1 %u %08lx\n", unsigned(body.size()), (unsigned long)sc::crc32(body));
    if (say(head) != "+\n" || say(body) != "OK\n" || feed.list().title != "T" + std::to_string(round)) { printf("Runde %d\n", round); return 1; }
    feed.changed();
    say("SC!\n");
    if (!feed.live(now + 14999, 15000) || feed.live(now + 15000, 15000)) { printf("Uhr %d\n", round); return 1; }
  }
  // Zeichnen mit kaputtem UTF-8 und Laengen aller Art, mit Schutzrand um das Bild
  static uint16_t guarded[sc::W * sc::H + 2000];
  for (uint16_t& p : guarded) p = 0xBEEF;
  for (int round = 0; round < 3000; round++) {
    sc::View v;
    for (int n = rnd() % 120; n-- > 0;) v.title += char(rnd());
    for (int n = rnd() % 60; n-- > 0;) v.artist += char(rnd());
    v.address = !(rnd() % 9);
    sc::draw(guarded + 1000, v);
  }
  for (int i = 0; i < 1000; i++) if (guarded[i] != 0xBEEF || guarded[sc::W * sc::H + 1000 + i] != 0xBEEF) { printf("Rand\n"); return 1; }
  printf("gut\n");
  return 0;
}

int main(int argc, char** argv) {
#ifdef _WIN32
  _setmode(0, _O_BINARY);
  _setmode(1, _O_BINARY);
#endif
  if (argc >= 4 && !strcmp(argv[1], "bild")) {
    const std::string text = readFile(argv[3]);
    const size_t n = text.find('\n');
    sc::View v;
    v.title  = text.substr(0, n);
    v.artist = n == std::string::npos ? "" : text.substr(n + 1);
    for (int i = 4; i < argc; i++) { v.english |= !strcmp(argv[i], "en"); v.address |= !strcmp(argv[i], "adresse"); }
    sc::draw(picture, v);
    FILE* f = fopen(argv[2], "wb");
    if (!f) return 1;
    fwrite(picture, 1, sizeof(picture), f);
    fclose(f);
    return 0;
  }
  if (argc == 2 && !strcmp(argv[1], "stress")) return stress();
  sc::Feed feed;
  std::string id, jpeg;
  uint8_t c;
  while (fread(&c, 1, 1, stdin) == 1) {
    if (c == 0x01 && feed.idle()) {                               // nur fuer Tests: zeigen, was die Webseite bekaeme
      const std::string j = feed.list().json(feed.live(0, 1)) + "\n";
      fwrite(j.data(), 1, j.size(), stdout);
    } else if (c == 0x02 && feed.idle()) {                        // Test: letztes Cover
      printf("%s %u %08lx\n", id.c_str(), unsigned(jpeg.size()), (unsigned long)sc::crc32(jpeg));
    } else {
      const std::string a = feed.push(c, 0);
      feed.takeCover(id, jpeg);
      fwrite(a.data(), 1, a.size(), stdout);
    }
    fflush(stdout);
  }
}
