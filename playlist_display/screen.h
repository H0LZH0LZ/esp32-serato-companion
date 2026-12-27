// Bild auf dem Display: links der QR-Code, rechts Titel und Interpret, oder nur der laufende Song in gross. Kennt kein Arduino.
#pragma once
#include <string>
#include "canvas.h"
#include "cover.h"

namespace sc {

// Lauftext: keiner, wartet am Anfang, laeuft
enum class Motion : uint8_t { None, Rest, Run };

struct View {
  std::string title, artist;
  uint32_t now = 0, since = 0;                   // Zeit in ms, und seit wann dieser Song dasteht (fuer den Lauftext)
  void show(const std::string& t, const std::string& a, uint32_t ms) {
    if (t != title || a != artist) since = ms;
    title = t;
    artist = a;
  }
  int  lang = 0;            // 0 Englisch, 1 Deutsch, 2 Spanisch (KEY kurz schaltet weiter)
  const uint16_t* cover = nullptr;     // Cover des laufenden Songs, COVER_SIZE im Quadrat
  bool covers = true;       // ohne ein einziges Cover (kein Internet am PC) entfaellt das Feld mit dem Platzhalter
  int  step = 0;            // 0 QR-Code mit playlist.local, 1 QR-Code mit IP-Adresse, 2 Cover oder Platzhalter
  uint32_t turned = 0;
  bool fixed = false;       // das Bild links bleibt stehen (BOOT lang)
  uint32_t noted = 0;       // seit wann die kurze Rueckmeldung dazu unten steht, 0 = keine
  void fix(uint32_t ms) { fixed = !fixed; noted = ms ? ms : 1; turned = ms; }
  // Weiterschalten nach every ms, aber nicht mitten im Lauftext: dann warten, hoechstens bis most.
  // wahr, wenn neu gezeichnet werden muss
  bool turn(uint32_t ms, uint32_t every, uint32_t most, Motion motion) {
    if (noted && ms - noted > 2000) { noted = 0; return true; }
    if (fixed) return false;
    const uint32_t age = ms - turned;
    if (age < every || (motion == Motion::Run && age < most)) return false;
    turned = ms;
    step = (step + 1) % (!covers || (title.empty() && artist.empty()) ? 2 : 3);
    return !song;
  }
  int  tone = 0;            // Hintergrund, KEY lang schaltet weiter: 0 schwarz, 1 grau, 2 weiss, 3 grau und wieder schwarz
  bool white() const { return tone == 2; }       // nur hier ist der QR-Code dunkel
  bool grey() const { return tone & 1; }
  bool song = false;        // nur der laufende Song, gross, ohne QR-Code (Taste BOOT)
};

// Ausser bei Motion::None etwa 30 Mal je Sekunde neu zeichnen, mit neuem v.now
Motion draw(uint16_t* picture, const View& v);

}  // namespace sc
