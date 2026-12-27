#include "favorites.h"
#include <LittleFS.h>
#include <Preferences.h>
#include <esp_idf_version.h>
#include <esp_partition.h>
#include <esp_wifi.h>
#if ESP_IDF_VERSION_MAJOR >= 5
#include <esp_wifi_ap_get_sta_list.h>
#else
#include <esp_netif.h>
#endif

namespace favorites {
namespace {

bool     ready = false;
uint64_t salt = 0;

bool macOf(IPAddress ip, uint8_t* mac) {
  wifi_sta_list_t stations;
  if (esp_wifi_ap_get_sta_list(&stations) != ESP_OK) return false;
#if ESP_IDF_VERSION_MAJOR >= 5
  wifi_sta_mac_ip_list_t list;
  if (esp_wifi_ap_get_sta_list_with_ip(&stations, &list) != ESP_OK) return false;
#else
  esp_netif_sta_list_t list;
  if (esp_netif_get_sta_list(&stations, &list) != ESP_OK) return false;
#endif
  for (int i = 0; i < list.num; i++) if (list.sta[i].ip.addr == uint32_t(ip)) {
    memcpy(mac, list.sta[i].mac, 6);
    return true;
  }
  return false;
}

// Dateiname aus der Kennung, vermischt mit einer Zufallszahl dieses Boards. "" = Handy unbekannt
String pathOf(IPAddress ip) {
  uint8_t mac[6];
  if (!ready || !macOf(ip, mac)) return "";
  uint64_t h = 14695981039346656037ull ^ salt;
  for (int round = 0; round < 3; round++) for (uint8_t b : mac) h = (h ^ b ^ uint8_t(salt >> round * 8)) * 1099511628211ull;
  char name[24];
  snprintf(name, sizeof(name), "/f/%08lx%08lx", (unsigned long)(h >> 32), (unsigned long)(h & 0xFFFFFFFFu));
  return name;
}

void makeRoom() {
  File dir = LittleFS.open("/f");
  int count = 0;
  String first;
  for (File f = dir.openNextFile(); f; f = dir.openNextFile()) if (!count++) first = String("/f/") + f.name();
  dir.close();
  if (count >= MAX_GUESTS) LittleFS.remove(first);
}

}  // namespace

void begin() {
  // Die Aufteilungen von Arduino IDE und PlatformIO nennen den freien Speicher verschieden
  const esp_partition_t* p = esp_partition_find_first(ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_DATA_SPIFFS, nullptr);
  if (!p) p = esp_partition_find_first(ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_DATA_FAT, nullptr);
  if (!p || !LittleFS.begin(true, "/littlefs", 4, p->label)) return;
  LittleFS.mkdir("/f");
  Preferences prefs;
  prefs.begin("playlist");
  salt = prefs.getULong64("salt", 0);
  if (!salt) {
    salt = uint64_t(esp_random()) << 32 | esp_random() | 1;
    prefs.putULong64("salt", salt);
  }
  prefs.end();
  ready = true;
}

String load(IPAddress guest) {
  const String path = pathOf(guest);
  if (path.isEmpty() || !LittleFS.exists(path)) return "";
  File f = LittleFS.open(path);
  return f ? f.readString() : "";
}

bool save(IPAddress guest, const String& json) {
  if (json.length() > MAX_SIZE || json[0] != '[') return false;
  const String path = pathOf(guest);
  if (path.isEmpty()) return false;
  if (json == "[]") { LittleFS.remove(path); return true; }        // alle Herzen weg: nichts aufheben
  if (!LittleFS.exists(path)) makeRoom();
  File f = LittleFS.open(path, "w");
  return f && f.print(json) == json.length();
}

}  // namespace favorites
