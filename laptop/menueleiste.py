"""Symbol in der Menueleiste des Mac, mit demselben Menue wie neben der Uhr von Windows (taskleiste.py). Nur Mac, braucht PyObjC.

AppKit verlangt den Hauptfaden: Der gehoert hier der Menueleiste, der Waechter laeuft daneben, siehe laufen()."""
import os
import threading

import einstellungen
import orte


def laufen(waechter):
    """Menueleiste im Hauptfaden, waechter() daneben. Kommt nicht zurueck: Ist der Waechter fertig, endet das Programm."""
    from AppKit import NSApplication
    from PyObjCTools import AppHelper
    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(1)                 # kein Symbol im Dock

    def lauf():
        try:
            waechter()
        finally:
            AppHelper.callAfter(app.terminate_, None)
    threading.Thread(target=lauf, daemon=True).start()
    app.run()


def _ziel():
    """Die Klasse erst hier anlegen: Ohne PyObjC (Tests unter Windows und Linux) laesst sich das Modul trotzdem laden."""
    from Foundation import NSObject

    class SeratoCompanionMenue(NSObject):
        def gewaehlt_(self, punkt):
            self.leiste._gewaehlt(punkt.tag())

        def menuNeedsUpdate_(self, menue):
            self.leiste._fuellen(menue)

        def puls_(self, uhr):
            self.leiste._stand()
    return SeratoCompanionMenue


class Menueleiste:
    """Dieselben Angaben wie bei taskleiste.Taskleiste. Pulsiert nicht: grau mit Pausezeichen, solange Serato zu ist, sonst kraeftig."""

    def __init__(self, stand, tue, geaendert, ports, sprache, version="", update=lambda: ("", False), anmelden=lambda: None):
        self.stand, self.tue, self.geaendert, self.ports, self.sprache = stand, tue, geaendert, ports, sprache
        self.version, self.update, self.anmelden = version, update, anmelden
        self.symbol, self.gezeigt, self.angebot = None, None, []
        from PyObjCTools import AppHelper
        AppHelper.callAfter(self._sicher, self._anlegen)

    def zu(self):
        from PyObjCTools import AppHelper
        AppHelper.callAfter(self._sicher, self._weg)

    def _sicher(self, was):
        """Ohne Symbol arbeitet der Waechter trotzdem weiter."""
        try:
            was()
        except Exception:
            import traceback
            os.makedirs(orte.privat(), exist_ok=True)
            with open(os.path.join(orte.privat(), "taskleiste.txt"), "w", encoding="utf-8") as f:
                traceback.print_exc(file=f)

    def _anlegen(self):
        from AppKit import NSImage, NSMenu, NSStatusBar
        from Foundation import NSTimer
        self.bilder = {}
        for art, name in (("wartet", "hell-wartet.ico"), ("aktiv", "hell-4.ico")):
            b = NSImage.alloc().initWithContentsOfFile_(os.path.join(orte.beigaben(), "symbole", name))
            b.setSize_((18, 18))
            b.setTemplate_(True)                # macOS faerbt es selbst, je nach heller oder dunkler Leiste
            self.bilder[art] = b
        self.ziel = _ziel().alloc().init()
        self.ziel.leiste = self
        self.symbol = NSStatusBar.systemStatusBar().statusItemWithLength_(-1)
        menue = NSMenu.alloc().init()
        menue.setAutoenablesItems_(False)
        menue.setDelegate_(self.ziel)
        self.symbol.setMenu_(menue)
        self._stand()
        self.uhr = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(1.0, self.ziel, "puls:", None, True)

    def _weg(self):
        if self.symbol:
            from AppKit import NSStatusBar
            self.uhr.invalidate()
            NSStatusBar.systemStatusBar().removeStatusItem_(self.symbol)
            self.symbol = None

    def _stand(self):
        jetzt = self.stand(), self.update()[0], self.sprache(einstellungen.laden())
        if jetzt == self.gezeigt or not self.symbol:
            return
        self.gezeigt, t, knopf = jetzt, einstellungen.TEXTE[jetzt[2]], self.symbol.button()
        knopf.setImage_(self.bilder["wartet" if jetzt[0] == "wartet" else "aktiv"])
        knopf.setAppearsDisabled_(jetzt[0] == "wartet")
        knopf.setToolTip_("Serato Companion\n" + t[jetzt[0]] + ("\n" + t["update_da"].format(jetzt[1]) if jetzt[1] else ""))

    def _fuellen(self, menue):
        e = einstellungen.laden()
        self.angebot = self.ports()
        menue.removeAllItems()
        self._punkte(menue, einstellungen.menue(e, self.stand(), self.angebot, self.sprache(e), self.version, *self.update(), mac=True, anmelden=self.anmelden()))

    def _punkte(self, menue, punkte):
        from AppKit import NSMenu, NSMenuItem
        for p in punkte:
            if not p.text:
                menue.addItem_(NSMenuItem.separatorItem())
                continue
            i = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(p.text, None if p.unter or p.grau else "gewaehlt:", "")
            i.setEnabled_(not p.grau)
            i.setState_(int(p.haken))
            i.setTag_(p.id)
            i.setTarget_(self.ziel)
            if p.unter:
                unten = NSMenu.alloc().init()
                unten.setAutoenablesItems_(False)
                self._punkte(unten, p.unter)
                i.setSubmenu_(unten)
            menue.addItem_(i)

    def _gewaehlt(self, kennung):
        e = einstellungen.laden()
        neu = einstellungen.aendern(e, kennung, self.angebot)
        if neu is None:
            return self.tue(kennung)
        einstellungen.sichern(e)
        self.gezeigt = None
        if neu:
            self.geaendert()
