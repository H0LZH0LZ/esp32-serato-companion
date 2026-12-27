// Favoriten der Gaeste, dauerhaft im Flash. Ein Handy wird an seiner WLAN-Kennung wiedererkannt; gespeichert
// wird davon nur ein Fingerabdruck. Der Inhalt geht ausschliesslich an dasselbe Handy zurueck.
#pragma once
#include <Arduino.h>
#include <FS.h>

namespace favorites {

constexpr size_t MAX_SIZE = 24000;               // Bytes je Handy, reicht fuer rund 200 Songs
constexpr int    MAX_GUESTS = 1000;              // danach weichen die ersten

void   begin();                                  // richtet beim ersten Start den Speicher ein
String load(IPAddress guest);                    // "" = noch nichts gespeichert
bool   save(IPAddress guest, const String& json);

// Cover zu Favoriten: Die uebrigen liegen nur im Arbeitsspeicher und sind nach dem Ausschalten weg
constexpr int MAX_COVERS = 400;
void keepCover(const char* id, const uint8_t* jpeg, size_t size);
File cover(const char* id);                       // leer = nicht gespeichert

}  // namespace favorites
