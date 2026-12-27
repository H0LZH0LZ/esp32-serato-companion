"""Serato-Companion: Gaesteliste. Start: python laptop/companion.py  (Hilfe: --help)"""
import argparse
import ipaddress
import json
import os
import socket
import threading
import time
import webbrowser

import liste
import qr
import server
import verlauf

HIER = os.path.dirname(os.path.abspath(__file__))
ZUSTAND = os.path.join(os.path.dirname(HIER), "privat", "gaesteliste.json")     # von Git ausgenommen


class Companion:
    def __init__(self, quelle, zustand=ZUSTAND, adresse="", uhr=time.time):
        self.quelle, self.datei, self.adresse, self.uhr = quelle, zustand, adresse, uhr
        self.qr = qr.svg(adresse) if adresse else ""
        self.eintraege, self.beobachtet, self.versteckt = None, {}, set()
        self.fehler = None
        self.schloss = threading.Lock()
        try:
            with open(zustand, encoding="utf-8") as f:
                d = json.load(f)
            self.versteckt = set(d["versteckt"])
            self.beobachtet = {int(k): v for k, v in d["beobachtet"].items()}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass

    def _sichern(self):
        os.makedirs(os.path.dirname(self.datei), exist_ok=True)
        with open(self.datei + ".neu", "w", encoding="utf-8") as f:
            json.dump({"versteckt": sorted(self.versteckt), "beobachtet": self.beobachtet}, f)
        os.replace(self.datei + ".neu", self.datei)

    def pruefen(self):
        """Einmal nachsehen. Fehler merken statt abstuerzen: Die Gaeste behalten die letzte Liste."""
        try:
            neu = self.quelle.neu()
            if neu is not None:
                self._uebernehmen(neu)
            self.fehler = None
        except Exception as e:      # Datei fehlt, gesperrt, neues Format nach einem Update ...
            self.fehler = f"{type(e).__name__}: {e}"

    def _uebernehmen(self, neu):
        with self.schloss:
            if self.eintraege is not None:
                schon = {e.id for e in self.eintraege if e.gespielt}
                frisch = [e.id for e in neu if e.gespielt and e.id not in schon and e.id not in self.beobachtet]
                if frisch:
                    vorhanden = {e.id for e in neu}
                    self.beobachtet = {i: t for i, t in self.beobachtet.items() if i in vorhanden}
                    self.beobachtet.update((i, self.uhr()) for i in frisch)
                    self._sichern()
            self.eintraege = neu

    def ausblenden(self, song_id, aus):
        with self.schloss:
            (self.versteckt.add if aus else self.versteckt.discard)(song_id)
            self._sichern()

    def _liste(self):
        with self.schloss:
            return liste.bilde(self.eintraege or [], self.beobachtet, self.versteckt, self.uhr())

    @staticmethod
    def _oeffentlich(s):
        return {"zeit": time.strftime("%H:%M", time.localtime(s.zeit)), "interpret": s.interpret, "titel": s.titel}

    def fuer_gaeste(self):
        laufend, gespielt = self._liste()
        return {"laufend": self._oeffentlich(laufend) if laufend and not laufend.versteckt else None,
                "gespielt": [self._oeffentlich(s) for s in gespielt if not s.versteckt]}

    def fuer_pc(self):
        laufend, gespielt = self._liste()
        voll = lambda s: {**self._oeffentlich(s), "id": s.id, "versteckt": s.versteckt}
        return {"laufend": voll(laufend) if laufend else None, "gespielt": [voll(s) for s in gespielt],
                "adresse": self.adresse, "fehler": self.fehler}


def wlan_adresse():
    """Eigene Adresse im Heimnetz. Mobilfunk und andere oeffentliche Netze zaehlen nicht."""
    netze = [ipaddress.ip_network(n) for n in ("192.168.0.0/16", "10.0.0.0/8", "172.16.0.0/12")]
    kandidaten = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.168.255.255", 9))   # sendet nichts, fragt nur nach dem Weg
            kandidaten.append(s.getsockname()[0])
        except OSError:
            pass
    kandidaten += [i[4][0] for i in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)]
    for netz in netze:
        for k in kandidaten:
            if ipaddress.ip_address(k) in netz:
                return k
    return None


def main():
    p = argparse.ArgumentParser(description="Gaesteliste fuer Serato DJ Pro")
    p.add_argument("--nur-pc", action="store_true", help="nicht im WLAN bereitstellen, nur auf diesem PC")
    p.add_argument("--adresse", help="eigene IP-Adresse fuer die Gaeste, falls die falsche gewaehlt wird")
    p.add_argument("--port", type=int, default=8090, help="Port der Gaesteseite, die PC-Seite nimmt den naechsten")
    p.add_argument("--oeffnen", action="store_true", help="PC-Seite gleich im Browser oeffnen")
    p.add_argument("--datenbank", help="Pfad zu master.sqlite")
    a = p.parse_args()
    ip = "127.0.0.1" if a.nur_pc else a.adresse or wlan_adresse()
    if not ip:
        p.error("Kein WLAN gefunden. Mit --adresse angeben oder mit --nur-pc starten.")

    adresse = f"http://{ip}:{a.port}/"
    quelle = verlauf.Verlauf(a.datenbank)
    c = Companion(quelle, adresse=adresse)
    c.pruefen()
    # Nur an die eine Adresse binden, damit die Seite nicht ueber Mobilfunk erreichbar ist.
    gaeste = server.starte(c, ip, a.port, server.GaesteHandler)
    pc = server.starte(c, "127.0.0.1", a.port + 1, server.PcHandler)
    for s in (gaeste, pc):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    print(f"Gaeste:  {adresse}\nPC:      http://127.0.0.1:{a.port + 1}/\nBeenden mit Strg+C", flush=True)
    if a.oeffnen:
        webbrowser.open(f"http://127.0.0.1:{a.port + 1}/")
    if c.fehler:
        print("Verlauf nicht lesbar:", c.fehler, flush=True)
    try:
        while True:
            time.sleep(1)
            c.pruefen()
    except KeyboardInterrupt:
        pass
    finally:
        quelle.schliessen()


if __name__ == "__main__":
    main()
