// Bild auf dem Display: links der QR-Code, rechts Titel und Interpret, oder nur der laufende Song in gross. Kennt kein Arduino.
#pragma once
#include <string>
#include "canvas.h"
#include "cover.h"

namespace sc {

// Bewegung: keine, Lauftext wartet am Anfang oder nur der Equalizer tanzt, Lauftext laeuft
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
  const Strips* strips = nullptr;      // fertig gemalte Zeilen vom PC, siehe strips.h
  int  step = 0;            // 0 QR-Code mit playlist.local, 1 QR-Code mit IP-Adresse, 2 Cover oder Equalizer
  uint32_t turned = 0;
  uint32_t at = 0, length = 0;                   // Stelle und Laenge in ms fuer die Textansicht, length 0 = unbekannt
  // Ansicht, BOOT kurz schaltet weiter: im Wechsel, QR-Code mit Titel, Cover mit Titel, nur der Titel in gross
  enum { AUTO, CODE, ART, TEXT };
  static constexpr uint32_t HELLO_MS = 8000;
  int  mode = AUTO;
  uint32_t noted = 0;       // seit wann unten kurz der Name der Ansicht steht, 0 = gar nicht
  const char* hello = nullptr;                   // nach dem Einschalten kurz unten: die Nummer der Firmware
  void choose(int m, uint32_t ms) {
    mode = m & 3;
    step = mode == ART ? 2 : 0;
    turned = ms;
    noted = ms ? ms : 1;
  }
  // Weiterschalten nach every ms, aber nicht mitten im Lauftext: dann warten, hoechstens bis most.
  // wahr, wenn neu gezeichnet werden muss
  bool turn(uint32_t ms, uint32_t every, uint32_t most, Motion motion) {
    if (hello && ms > HELLO_MS) { hello = nullptr; return true; }
    if (noted && ms - noted > 2000) { noted = 0; return true; }
    if (mode == ART || mode == TEXT) return false;
    const uint32_t age = ms - turned;
    if (age < every || (motion == Motion::Run && age < most)) return false;
    turned = ms;
    const bool art = mode == AUTO && !(title.empty() && artist.empty());
    step = (step + 1) % (art ? 3 : 2);           // beim QR-Code wechseln nur Name und IP-Adresse
    return true;
  }
  int  tone = 0;            // Hintergrund, KEY lang schaltet weiter: 0 schwarz, 1 grau, 2 weiss, 3 grau und wieder schwarz
  bool white() const { return tone == 2; }       // nur hier ist der QR-Code dunkel
  bool grey() const { return tone & 1; }
};

// Ausser bei Motion::None etwa 30 Mal je Sekunde neu zeichnen, mit neuem v.now
Motion draw(uint16_t* picture, const View& v);

}  // namespace sc
