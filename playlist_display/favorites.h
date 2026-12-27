// Favoriten der Gaeste, dauerhaft im Flash. Ein Handy wird an seiner WLAN-Kennung wiedererkannt; gespeichert
// wird davon nur ein Fingerabdruck. Der Inhalt geht ausschliesslich an dasselbe Handy zurueck.
#pragma once
#include <Arduino.h>

namespace favorites {

constexpr size_t MAX_SIZE = 24000;               // Bytes je Handy, reicht fuer rund 200 Songs
constexpr int    MAX_GUESTS = 1000;              // danach weichen die ersten

void   begin();                                  // richtet beim ersten Start den Speicher ein
String load(IPAddress guest);                    // "" = noch nichts gespeichert
bool   save(IPAddress guest, const String& json);

}  // namespace favorites
