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
