"""Malt Titel und Interpret in Schriften, die das Display nicht kennt (Hebraeisch, Arabisch, Chinesisch, Japanisch ...).

Windows und Mac bringen die Schriften mit und kennen Schreibrichtung und Verbindungen der Buchstaben. Das Board bekommt die Zeile als
Bild in Graustufen, 4 Bit je Punkt, siehe playlist_display/strips.h. Die Browser-Fassung steckt in web/playlist-view.js."""
import functools
import os
import re
import unicodedata

import orte

# Hoehe und Grundlinie der Schriften in playlist_display/fonts.h, dazu die Groesse aus tools/make_font.py
M, L, XM, XL = (21, 17, 18), (27, 22, 23), (35, 28, 30), (47, 38, 40)
BREIT = 1600                # laengere Zeilen kuerzen
DA = {0x218, 0x219, 0x21A, 0x21B, 0x1E9E}


def fremd(text):
    """Buchstaben, die in fonts.h fehlen? Emojis zaehlen nicht, die laesst das Display weg."""
    return any(ord(z) > 0x17F and ord(z) not in DA and unicodedata.category(z)[0] in "LM" and z != "\ufe0f"
               for z in unicodedata.normalize("NFC", text))


def rechts_nach_links(text):
    return next((unicodedata.bidirectional(z) != "L" for z in text if unicodedata.bidirectional(z) in ("L", "R", "AL")), False)


def welche(text):
    """Ostasiatische Schrift selbst waehlen: Windows mischt sonst mitten im Wort duenne und fette Zeichen"""
    for von, bis, name in ((0x3040, 0x30FF, "Yu Gothic UI"), (0xAC00, 0xD7A3, "Malgun Gothic"), (0x3400, 0x9FFF, "Microsoft YaHei UI")):
        if any(von <= ord(z) <= bis for z in text):
            return name
    return "Segoe UI"


def ohne_emojis(text):
    text = "".join(z for z in unicodedata.normalize("NFC", text) if unicodedata.category(z) not in ("So", "Sk", "Cn", "Co", "Cs", "Cc") and z != "\ufe0f")
    return re.sub(r"\s+", " ", text).strip()


def fuer(titel, interpret):
    """[(Text, Bild)] fuer alles, was das Display nicht selbst schreiben kann"""
    return [(t, b) for t, groessen in ((titel, (XM, XL)), (interpret, (M, L))) if fremd(t) for g in groessen for b in [streifen(t, g)] if b]


@functools.lru_cache(16)
def streifen(text, groesse):
    """Hoehe, Richtung, Breite (2 Byte), Punkte; None, wenn der Rechner das nicht kann"""
    if os.name != "nt" and not orte.MAC:
        return None
    hoch, grund, px = groesse
    rtl, text = rechts_nach_links(text), ohne_emojis(text)
    try:
        for _ in range(6):                      # manche Schriften sind hoeher als Latein: dann etwas kleiner
            breite, zeilen = _malen(text, px, rtl)
            while breite > BREIT and len(text) > 1:
                text = text[:max(1, len(text) * BREIT // breite - 2)].rstrip() + "…"
                breite, zeilen = _malen(text, px, rtl)
            voll = [i for i, z in enumerate(zeilen) if any(b > 15 for b in z)]
            if not voll:
                return None
            oben, unten = voll[0], voll[-1] + 1
            if unten - oben <= hoch:
                break
            px = min(px - 1, px * hoch // (unten - oben))
        # Grundlinie wie beim lateinischen Text, nur wenn etwas ueberstuende verschieben
        ab = min(oben, max(unten - hoch, GRUND - grund))
        zeilen = zeilen[ab:ab + hoch]
    except OSError:
        return None
    halb = lambda z: bytes((z[i] & 0xF0) | (z[i + 1] >> 4) for i in range(0, breite, 2))
    return bytes((hoch, rtl)) + breite.to_bytes(2, "little") + b"".join(halb(z + b"\0") for z in zeilen)


GRUND, FELD = 80, 160       # Grundlinie und Hoehe der Malflaeche

if os.name == "nt":
    import ctypes
    from ctypes import wintypes as w

    _g, _u = ctypes.WinDLL("gdi32"), ctypes.WinDLL("user32")
    for f, ergebnis, werte in ((_g.CreateCompatibleDC, w.HDC, [w.HDC]), (_g.SelectObject, w.HGDIOBJ, [w.HDC, w.HGDIOBJ]),
                               (_g.DeleteObject, w.BOOL, [w.HGDIOBJ]), (_g.DeleteDC, w.BOOL, [w.HDC]), (_g.GdiFlush, w.BOOL, []),
                               (_g.CreateFontW, w.HFONT, [ctypes.c_int] * 5 + [w.DWORD] * 8 + [w.LPCWSTR]),
                               (_g.CreateDIBSection, w.HBITMAP, [w.HDC, w.LPVOID, w.UINT, ctypes.POINTER(ctypes.c_void_p), w.HANDLE, w.DWORD]),
                               (_g.SetTextColor, w.DWORD, [w.HDC, w.DWORD]), (_g.SetBkMode, ctypes.c_int, [w.HDC, ctypes.c_int]),
                               (_g.GetTextMetricsW, w.BOOL, [w.HDC, w.LPVOID]),
                               (_u.DrawTextW, ctypes.c_int, [w.HDC, w.LPCWSTR, ctypes.c_int, ctypes.POINTER(w.RECT), w.UINT])):
        f.restype, f.argtypes = ergebnis, werte

    def _malen(text, px, rtl):
        """(Breite, FELD Zeilen mit je einem Byte Deckung je Punkt), Grundlinie bei GRUND"""
        weg, dc = [], _g.CreateCompatibleDC(None)
        try:
            schrift = _g.CreateFontW(-px, 0, 0, 0, 700, 0, 0, 0, 1, 0, 0, 4, 0, welche(text))    # 4: Graustufen
            weg.append(schrift)
            alt = _g.SelectObject(dc, schrift)
            art = 0x20 | 0x800 | 0x100 | (0x20000 if rtl else 0)        # eine Zeile, & ist ein Zeichen, nichts abschneiden
            r, laenge = w.RECT(0, 0, 0, 0), len(text.encode("utf-16-le")) // 2
            _u.DrawTextW(dc, text, laenge, ctypes.byref(r), art | 0x400)
            breite = min(r.right + 4, 32000)
            info = (w.DWORD * 11)(40, breite, ctypes.c_uint32(-FELD).value, 1 | 32 << 16)
            punkte = ctypes.c_void_p()
            bild = _g.CreateDIBSection(dc, info, 0, ctypes.byref(punkte), None, 0)
            if not bild:
                raise OSError("kein Speicher zum Malen")
            weg.append(bild)
            _g.SelectObject(dc, bild)
            mass = (ctypes.c_int32 * 32)()
            _g.GetTextMetricsW(dc, mass)
            _g.SetTextColor(dc, 0xFFFFFF)
            _g.SetBkMode(dc, 1)
            oben = GRUND - mass[1]
            _u.DrawTextW(dc, text, laenge, ctypes.byref(w.RECT(1, oben, breite, oben + r.bottom)), art)
            _g.GdiFlush()
            roh = ctypes.string_at(punkte, breite * FELD * 4)[1::4]
            _g.SelectObject(dc, alt)
            return breite, [roh[i * breite:(i + 1) * breite] for i in range(FELD)]
        finally:
            _g.DeleteDC(dc)
            for x in weg:
                _g.DeleteObject(x)

elif orte.MAC:
    def _malen(text, px, rtl):
        """Dasselbe mit AppKit. Fehlende Zeichen holt sich macOS selbst aus der passenden Schrift."""
        try:
            import objc
            from AppKit import (NSAttributedString, NSBitmapImageRep, NSColor, NSFont, NSFontAttributeName, NSForegroundColorAttributeName,
                                NSGraphicsContext, NSMutableParagraphStyle, NSParagraphStyleAttributeName, NSRectFill)
        except ImportError:
            raise OSError("ohne PyObjC")
        with objc.autorelease_pool():
            absatz = NSMutableParagraphStyle.alloc().init()
            absatz.setBaseWritingDirection_(1 if rtl else 0)
            zeile = NSAttributedString.alloc().initWithString_attributes_(text, {
                NSFontAttributeName: NSFont.boldSystemFontOfSize_(px), NSForegroundColorAttributeName: NSColor.whiteColor(), NSParagraphStyleAttributeName: absatz})
            breite = min(int(zeile.size().width) + 5, 32000)
            bild = NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(
                None, breite, FELD, 8, 1, False, False, "NSDeviceWhiteColorSpace", breite, 8)
            flaeche = bild and NSGraphicsContext.graphicsContextWithBitmapImageRep_(bild)
            if not flaeche:
                raise OSError("kein Speicher zum Malen")
            NSGraphicsContext.saveGraphicsState()
            try:
                NSGraphicsContext.setCurrentContext_(flaeche)
                NSColor.blackColor().set()
                NSRectFill(((0, 0), (breite, FELD)))
                zeile.drawWithRect_options_(((1, FELD - GRUND), (breite, FELD)), 0)     # ohne Optionen: der Punkt ist die Grundlinie
                flaeche.flushGraphics()
            finally:
                NSGraphicsContext.restoreGraphicsState()
            roh = bytes(bild.bitmapData())[:breite * FELD]
            return breite, [roh[i * breite:(i + 1) * breite] for i in range(FELD)]
