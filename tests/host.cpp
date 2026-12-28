// Der unveraenderte Firmware-Code (feed, screen) am PC: spricht auf stdin/stdout das USB-Protokoll.
//   host                    wie das Board; Ende mit EOF
//   host bild <datei> <titel> <interpret> [en] [song]   schreibt das Display-Bild als RGB565
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#include <io.h>
#endif
#include "../playlist_display/button.h"
#include "../playlist_display/config.h"
#include "../playlist_display/feed.h"
#include "../playlist_display/screen.h"

static uint16_t picture[sc::W * sc::H];

static std::string readFile(const char* name) {     // Texte aus Dateien: Windows verdirbt Umlaute in Argumenten
  std::string s;
  if (FILE* f = fopen(name, "rb")) { for (int c; (c = fgetc(f)) != EOF;) s += char(c); fclose(f); }
  return s;
}

// Zufallsdaten, Abbrueche und Ueberlauf der Uhr: Danach muss eine richtige Liste immer noch ankommen
static int stress(const std::string& jpeg) {
  sc::Feed feed;
  uint32_t seed = 12345, now = 0xFFFF0000u;        // millis() laeuft waehrend des Tests ueber
  auto rnd = [&] { seed ^= seed << 13; seed ^= seed >> 17; return seed ^= seed << 5; };
  auto say = [&](const std::string& s) { std::string a; for (unsigned char c : s) a += feed.push(c, now); return a; };
  static const char* PARTS[] = {"SC1 ", "SC!", "SC?", "TXT ", "COV ", "00000001 ", "5 ", "60000 ", "-1 ", "4294967296 ", "\n", " ", "ffffffff"};
  for (int round = 0; round < 3000; round++) {
    std::string junk;
    for (int n = rnd() % 60; n-- > 0;) junk += rnd() % 3 ? std::string(PARTS[rnd() % 13]) : std::string(1, char(rnd()));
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
  // Kaputte Cover: nie ueber den Rand schreiben
  if (!jpeg.empty()) {
    static uint16_t out[sc::COVER_SIZE * sc::COVER_SIZE + 2000];
    for (uint16_t& p : out) p = 0xBEEF;
    for (int round = 0; round < 2000; round++) {
      std::string bad = jpeg;
      for (int n = 1 + rnd() % 12; n-- > 0;) bad[rnd() % (rnd() % 2 ? bad.size() : 700)] = char(rnd());
      if (!(rnd() % 4)) bad.resize(rnd() % bad.size());
      sc::decodeCover(reinterpret_cast<const uint8_t*>(bad.data()), bad.size(), out + 1000);
    }
    for (int i = 0; i < 1000; i++)
      if (out[i] != 0xBEEF || out[sc::COVER_SIZE * sc::COVER_SIZE + 1000 + i] != 0xBEEF) { printf("Cover\n"); return 1; }
  }
  // Zeichnen mit kaputtem UTF-8 und Laengen aller Art, mit Schutzrand um das Bild
  static uint16_t guarded[sc::W * sc::H + 2000];
  for (uint16_t& p : guarded) p = 0xBEEF;
  for (int round = 0; round < 3000; round++) {
    sc::View v;
    for (int n = rnd() % 120; n-- > 0;) v.title += char(rnd());
    for (int n = rnd() % 60; n-- > 0;) v.artist += char(rnd());
    v.mode = rnd() % 4;
    v.noted = rnd() % 2;
    v.lang = rnd() % 3;
    v.now = rnd();
    v.at = rnd() % 400000;
    v.length = rnd() % 2 ? 1 + rnd() % 300000 : 0;
    v.tone = rnd() % 4;
    v.step = rnd() % 3;
    const int h = rnd() % 2 ? 21 + 14 * int(rnd() % 2) : 1 + int(rnd() % 60), w = 1 + int(rnd() % 700);
    std::string body = {char(h), char(rnd()), char(w), char(w >> 8)}, head(60, 0);
    for (int n = (w + 1) / 2 * h; n-- > 0;) body += char(rnd());
    head.resize(size_t(snprintf(&head[0], 60, "TXT %08lx %u %08lx\n", (unsigned long)sc::crc32(rnd() % 2 ? v.title : v.artist), unsigned(body.size()), (unsigned long)sc::crc32(body))));
    if (say(head) != "+\n" || say(body).find("OK") == std::string::npos) { printf("Streifen %d\n", round); return 1; }
    v.strips = &feed.strips();
    sc::draw(guarded + 1000, v);
  }
  for (int i = 0; i < 1000; i++) if (guarded[i] != 0xBEEF || guarded[sc::W * sc::H + 1000 + i] != 0xBEEF) { printf("Rand\n"); return 1; }
  printf("gut\n");
  return 0;
}

// Wie lange steht jedes Bild links? Ausgabe: je Wechsel die Zeit in ms und ob gerade ein Text lief
static int turns(const std::string& title, const std::string& artist) {
  sc::View v;
  v.show(title, artist, 0);
  sc::Motion motion = sc::Motion::None;
  uint32_t last = 0;
  for (v.now = 0; v.now < 120000; v.now += 30) {
    if (v.turn(v.now, ADDRESS_MS, ADDRESS_MAX_MS, motion)) { printf("%u %d\n", unsigned(v.now - last), motion == sc::Motion::Run); last = v.now; }
    motion = sc::draw(picture, v);
  }
  return 0;
}

int main(int argc, char** argv) {
#ifdef _WIN32
  _setmode(0, _O_BINARY);
  _setmode(1, _O_BINARY);
#endif
  if (argc >= 3 && !strcmp(argv[1], "taste")) {        // abwechselnd gedrueckt und losgelassen, in ms; zeigt K und L
    Button b(0);
    uint32_t t = 0xFFFFFF00u;                    // millis() laeuft dabei ueber
    for (int i = 2; i < argc; i++)
      for (int n = atoi(argv[i]); n > 0; n--, t++) {
        const ButtonEvent e = b.step(i % 2 == 0, t);
        if (e != ButtonEvent::None) putchar(e == ButtonEvent::Short ? 'K' : 'L');
      }
    return 0;
  }
  if (argc == 2 && !strcmp(argv[1], "cover")) {        // wird ein Cover in der Liste erkannt?
    sc::Playlist p;
    p.now = "{\"titel\":\"a\\\",\\\"cover\\\":\\\"x\",\"cover\":\"\"}";
    const bool none = p.cover().empty();
    p.now = "{\"titel\":\"c\",\"cover\":\"0123abcd\"}";
    printf(none && p.cover() == "0123abcd" ? "gut\n" : "schlecht\n");
    return 0;
  }
  if (argc == 2 && !strcmp(argv[1], "uhr")) {          // Zeitangabe vom PC, auch ueber den Ueberlauf von millis()
    sc::Feed f;
    uint32_t t = 0xFFFFFA00u, at, length;
    auto say = [&](const char* s) { for (; *s; s++) f.push(uint8_t(*s), t); };
    auto show = [&] { if (f.time(t, at, length)) printf("%u/%u ", unsigned(at), unsigned(length)); else printf("- "); };
    show();
    say("SC! 10000 200000 1\n"); t += 2000; show();     // zaehlt selbst weiter
    say("SC! 12300 200000 1\n"); show();                // kleine Abweichung: kein Ruck
    say("SC! 90000 200000 1\n"); show();                // Sprung
    say("SC! 90100 200000 0\n"); t += 5000; show();     // angehalten
    say("SC! 199000 200000 1\n"); t += 5000; show();    // nie ueber das Ende
    say("SC!\n"); show();
    return 0;
  }
  if (argc == 2 && !strcmp(argv[1], "ansichten")) {    // je Ansicht: welche Bilder links in 60 s vorkommen
    sc::View v;
    v.show("A", "B", 0);
    uint32_t t = 1000;
    for (int m = 0; m < 4; m++) {
      v.choose(m, t);
      bool seen[3] = {}, noted = v.noted;
      for (const uint32_t end = t + 60000; t < end; t += 30) { v.turn(t, ADDRESS_MS, ADDRESS_MAX_MS, sc::Motion::None); seen[v.step] = true; }
      printf("%d%d%d%d%d ", v.mode, seen[0], seen[1], seen[2], noted && !v.noted);
    }
    v.choose(v.mode + 1, t);                     // nach der letzten wieder die erste
    printf("%d\n", v.mode);
    return 0;
  }
  if (argc == 3 && !strcmp(argv[1], "wechsel")) {
    const std::string text = readFile(argv[2]);
    const size_t n = text.find('\n');
    return turns(text.substr(0, n), text.substr(n + 1));
  }
  if (argc >= 4 && !strcmp(argv[1], "bild")) {
    const std::string text = readFile(argv[3]);
    const size_t n = text.find('\n');
    sc::View v;
    static sc::Feed strips;
    v.title  = text.substr(0, n);
    v.artist = n == std::string::npos ? "" : text.substr(n + 1);
    for (int i = 4; i < argc; i++) { if (!strcmp(argv[i], "de")) v.lang = 1; if (!strcmp(argv[i], "es")) v.lang = 2; if (!strcmp(argv[i], "song")) v.mode = sc::View::TEXT;
      if (!strcmp(argv[i], "ansicht") && i + 1 < argc) { v.choose(atoi(argv[++i]), 0); }
     
      if (!strcmp(argv[i], "ip")) v.step = 1;
      if (!strcmp(argv[i], "stelle") && i + 2 < argc) { v.at = uint32_t(atoi(argv[i + 1])); v.length = uint32_t(atoi(argv[i + 2])); i += 2; }
      if (!strcmp(argv[i], "streifen") && i + 1 < argc) { for (unsigned char b : readFile(argv[++i])) strips.push(b, 0); v.strips = &strips.strips(); }
      if (!strcmp(argv[i], "platzhalter")) v.step = 2;
      if (!strcmp(argv[i], "hell")) v.tone = 2; if (!strcmp(argv[i], "grau")) v.tone = 1;
      if (!strcmp(argv[i], "zeit") && i + 1 < argc) v.now = uint32_t(atoi(argv[++i]));
      if (!strcmp(argv[i], "cover") && i + 1 < argc) {
        static uint16_t cover[sc::COVER_SIZE * sc::COVER_SIZE];
        const std::string jpeg = readFile(argv[++i]);
        if (sc::decodeCover(reinterpret_cast<const uint8_t*>(jpeg.data()), jpeg.size(), cover)) { v.cover = cover; v.step = 2; }
      }
    }
    sc::draw(picture, v);
    FILE* f = fopen(argv[2], "wb");
    if (!f) return 1;
    fwrite(picture, 1, sizeof(picture), f);
    fclose(f);
    return 0;
  }
  if (argc >= 2 && !strcmp(argv[1], "stress")) return stress(argc > 2 ? readFile(argv[2]) : "");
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
