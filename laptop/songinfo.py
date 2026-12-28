"""Gleicht Titel aus Serato mit dem Original im Internet ab und holt das Cover.

In DJ-Bibliotheken stehen im Titel oft eigene Kommentare ("- schnell"), Reste von YouTube
("(Letra)", "- Topic") oder Titel und Interpret durcheinander. Gesucht wird bei Deezer, dann
bei Apple (iTunes). Am liebsten ein sicherer Treffer: Titel UND Interpret kommen im Text aus
Serato vor und die Laenge passt. Gibt es keinen, gilt der aehnlichste (Wunsch des Nutzers).
Nur wenn gar nichts aehnlich ist, bleibt der aufgeraeumte eigene Titel stehen.
Bewusst nicht genutzt: Cover aus den Musikdateien, sie sind oft falsch, und Fotos der Interpreten (Wunsch des Nutzers).

An die Suche gehen nur Titel und Interpret, sonst nichts.
"""
import difflib
import hashlib
import json
import os
import re
import ssl
import threading
import time
import unicodedata
import urllib.parse
import urllib.request

COVER = 160                     # Kantenlaenge in Punkten
MAX_COVER = 30000               # Bytes
GROSS, MAX_GROSS = 1400, 3_000_000      # Fassung fuer das Vollbild am PC, das Board bekommt sie nie
STAND = 9                       # nach Verbesserungen erhoehen: Die Songs des Abends werden dann einmal neu gesucht
VORRAT_PAUSE = 4                # Sekunden zwischen zwei Songs beim Vorladen, damit die Dienste nicht ueberlastet werden
NOCHMAL = 7 * 24 * 3600         # nicht gefunden: nach einer Woche wieder suchen

# Zusaetze, die nicht zum Song gehoeren
_KLAMMER = re.compile(r"[(\[{][^)\]}]*\b(letra|lyrics?|video|clip|oficial|offici?al|audio|hd|hq|4k|vis[ua]+l\w*[sz]\w*r|"
                      r"remasteri[sz]ado|remaster(ed)?|prod|bachata sensual|(?:new |future )?bachata #?20\d\d|salsa 20\d\d)\b[^)\]}]*[)\]}]", re.I)
_KOMMENTAR = re.compile(r"\s+[-–—]\s+(?:(?:ver+y|sehr|super|mega|so|too|zu)\s+)?(top|gut|super|good|great|best|(?:bad|schlechte?)\s+quali(?:ty|t[aä]t)?|nice|slow|fast|langsam|schnell|mittel|start|ende?|intro|outro|"
                        r"topic|maybe|neu|new|alt|old|kiz\w*|salsa|bachata|merengue)\s*$", re.I)
_ANHANG = re.compile(r"\s+[-–—_|]\s+(leise|laut|quiet|loud|boring|langes?\s+intro|kurzes?\s+intro|max\.?\s*\d+\s*%.*)\s*$|\s+#?(bachata|salsa|merengue|kizomba)\s+(?:hit\s+)?#?20\d\d\s*$|"
                     r"\s+\|+\s+[^|]*\b(vol\.?\s*\d+|records?|music|rising)\b.*$|\s+album\s+.{3,}$|"
                     r"\s+(offici?al|oficial)?\s*(lyrics?\s+)?video(clip)?(\s+(lyrics?|oficial|offici?al))?\s*$", re.I)      # eigene Kommentare, Kanalnamen, Videohinweise
# "Official Music Video", "Video Oficial", "Visualizer" (auch verschrieben) irgendwo im Titel; ein einzelnes "Video" kann zum Titel gehoeren
_VIDEO = re.compile(r"\s*(?:[-–—|/·:]\s*)?\b(?:(?:offici?al|oficial)\s+(?:4k\s+|hd\s+|music\s+|lyrics?\s+|dance\s+)*(?:video(?:clip)?|audio|vis[ua]+l\w*[sz]\w*r|clip)|"
                    r"(?:music|musik|lyrics?)[ -]?video(?:clip)?|video\s?clip|video\s+(?:oficial|offici?al|lyrics?|letra|musical)|vis[ua]+l\w*[sz]\w*r)"
                    r"(?:\s+(?:oficial|offici?al|hd|hq|4k|20\d\d))*(?!\w)", re.I)
_JAHR = re.compile(r"\s+[-–—|]\s+(bachata|salsa|merengue|kizomba|reggaeton)\s+20\d\d\s*$", re.I)
_VERSION = {"remix", "version", "edit", "mix", "live", "vivo", "cover", "acoustic", "acustico", "karaoke", "instrumental",
            "mashup", "bootleg", "sped", "slowed"}
_WER = {"dj", "mc", "official", "music", "vevo", "band"}      # sagen bei Interpreten nichts aus
_FUELL = {"x", "y", "and", "und", "feat", "ft", "featuring", "the", "vs", "con", "with", "original", "mix", "extended", "club"}
_STIL = _VERSION | _FUELL | _WER | {"bachata", "salsa", "merengue", "kizomba", "reggaeton", "zouk", "urban", "sensual", "tango", "chacha", "radio", "dance", "tech", "house",
                                    "deep", "afro", "latin", "official", "free", "by", "de", "von", "del", "new", "slow", "fast"}


def einmal(text):
    """'A & B A & B A & B' -> 'A & B' (defekte Tags)."""
    m = re.fullmatch(r"(.{2,}?)(?:[\s,;/]+\1)+", text.strip(), re.S)
    return m[1] if m else text.strip()


def _namen(interpret):
    return [n for n in re.split(r"\s*[,&]\s*", interpret) if n]


def ohne_video(titel):
    """Hinweise auf Videos weg, auch aus Titeln der Suchdienste. Bliebe nichts uebrig, bleibt der Titel."""
    neu = re.sub(r"\(\s*\)|\[\s*\]", "", _VIDEO.sub(" ", _KLAMMER.sub(" ", titel)))
    return re.sub(r"\s+", " ", neu).strip(" -–—|/·:") or titel


def aufraeumen(interpret, titel):
    """Offensichtliche Zusaetze weg, ohne Internet."""
    interpret = einmal(re.sub(r"\s+-\s+Topic\b", "", interpret))
    # "Charlie Puth (DJ Selphi Bachata Remix)" als Interpret: Der Remix gehoert zum Titel
    m = re.search(r"\s*[(\[]([^()\[\]]*)[)\]]\s*$", interpret) or re.search(r",?\s+(?:feat|ft)\.?\s+(\S.*)$", interpret, re.I)
    if m and set(woerter(m[0])) & {"remix", "edit", "mashup", "bootleg"}:
        interpret, titel = interpret[:m.start()].strip(" ,"), re.sub(r"\s*\((bachata|salsa)\)\s*$", "", titel, flags=re.I) + f" ({m[1]})"
    titel = re.sub(r"\s*\\+\s*", ", ", titel)
    kurz = "".join(z for z in titel if unicodedata.category(z) not in ("So", "Cs", "Co", "Cn") and z not in "\ufe0f\u200d")
    kurz = ohne_video(kurz)
    kurz = re.sub(r"(\s*#\w+)+(\s+20\d\d)?\s*$", "", kurz)
    while True:
        neu = _ANHANG.sub("", _JAHR.sub("", _KOMMENTAR.sub("", kurz.rstrip(" .!?~*") if re.search(r"\s[!?*~.]+$", kurz) else kurz)))
        if neu == kurz or not neu.strip():
            break
        kurz = neu
    kurz = re.sub(r"\(\s*\)|\[\s*\]", "", kurz)
    kurz = re.sub(r"\s+", " ", kurz).strip(" -–—|·:#_")
    kurz = re.sub(r"\s+(letra|lyrics?)$", "", kurz, flags=re.I) or kurz
    if interpret:
        kurz = re.sub(r"^" + re.escape(interpret) + r"\s+[-–—]\s+", "", kurz, flags=re.I) or kurz
    kurz = kurz or titel.strip()
    # "maluma sin contrato dj tronky bachata remix" von DJ Tronky: Der Zusatz gehoert in Klammern
    m = interpret and not re.search(r"[(\[]|\s[-–—|·]\s", kurz) and re.fullmatch(
        r"(.+?)\s+(" + "|".join(map(re.escape, _namen(interpret))) + r")?\s*((?:(?:bachata|salsa|kizomba|merengue)\s+)?(?:remix|cover|edit|mashup|bootleg|version))"
        r"(?:\s+by\s+(" + "|".join(map(re.escape, _namen(interpret))) + "))?", kurz, re.I)
    if m and (len(m[1].split()) > 1 or m[2] or m[4]):
        wer = next((n for n in _namen(interpret) if n.casefold() == (m[2] or m[4] or "").casefold()), "")
        kurz = f"{m[1]} ({' '.join(([wer] if wer else []) + [w.capitalize() if w.islower() else w for w in m[3].split()])})"
    # "Crash - DJ Soltrix Bachata Remix" von Usher, DJ Soltrix
    m = interpret and re.fullmatch(r"([^()\[\]]+?)\s+[-–—]\s+([^()\[\]]+)", kurz)
    if m and set(woerter(m[2])) & _VERSION and not set(woerter(m[1])) & _VERSION and set(woerter(m[2])) <= set(woerter(interpret)) | _STIL | set(re.findall(r"20\d\d", m[2])):
        kurz = f"{m[1]} ({m[2]})"
    teile = re.split(r"\s+[-–—]\s+", kurz)
    wer = "".join(w for w in woerter(interpret) if w not in {"official", "oficial", "music", "vevo", "tv"}).removesuffix("vevo")
    if len(teile) == 2 and len(wer) > 2 and not any(set(woerter(t)) & _VERSION for t in teile):
        # einzelne Namen vergleichen: "MONTELIER MAGDA & VALERIA" ist nicht "Montelier"
        nennt = lambda t: any(len(n) > 2 and (n == wer or wer.startswith(n)) for n in ("".join(woerter(x)) for x in re.split(r"\s*(?:,|&|\s(?:x|y|e|und|and|feat\.?|ft\.?|vs\.?)\s)\s*", t, flags=re.I)))
        links, rechts = map(nennt, teile)
        if links:                               # "DJ Tronky | Karen Méndez, DJ Tronky - Noche Sin Ti"
            return teile[0], teile[1]
        if rechts:                              # "Kike Utrera | Ajedrez - Mario Baro feat Kike Utrera"
            return teile[1], teile[0]
    return interpret, kurz


def _remixer(zusatz):
    """'DJ Soltrix Bachata Remix' oder 'Bachata Remix by DJ Soltrix' -> 'DJ Soltrix'"""
    rest = re.sub(r"\b(" + "|".join(_VERSION | {"bachata", "salsa", "merengue", "kizomba", "spanish", "radio", "extended", "club", "original", "by", "de", r"(?:19|20)\d\d"}) + r")\b", " ", zusatz, flags=re.I)
    return re.sub(r"\s+", " ", rest).strip(" -–—,.&")


def _erster(namen):
    return re.split(r"\s*(?:,|&|\s(?:feat|ft|x|y)\.?\s)\s*", namen, flags=re.I)[0]


def _seite(teile, fans, auch_komma):
    """0 oder 1: Wo steht der Interpret? Mehrere Namen verraten ihn, sonst ist er deutlich bekannter, sonst steht er links."""
    mehrere = [bool(re.search(r"\b(feat|ft|dj)\b|\s(x|&)\s" + ("|," if auch_komma else ""), t, re.I)) for t in teile]
    if sum(mehrere) == 1:
        return mehrere.index(True)
    return int(fans(_erster(teile[1])) > 10 * fans(_erster(teile[0])) + 100)


def _ohne_interpret(titel, fans):
    """Kein Interpret in Serato, aber eine Fassung im Titel: 'Usher - Crash - DJ Soltrix Bachata Remix', '360 (Bachata Version) - Vinny Rivera'"""
    fassung_ = lambda t: bool(set(woerter(t)) & _VERSION)
    klammer = re.compile(r"[(\[{]([^)\]}]*)[)\]}]")
    teile = [t.strip() for t in re.split(r"(?:\s+[-–—]\s*|\s*[-–—]\s+)(?![^(\[]*[)\]])", titel) if t.strip()]      # nicht in Klammern trennen
    if not fassung_(titel):
        return "", titel
    zusatz = [t for t in teile[1:] if fassung_(klammer.sub(" ", t))]        # "... - DJ Soltrix Bachata Remix" kommt in Klammern
    if zusatz and (len(teile) - len(zusatz) == 2 or len(teile) == 2 and not klammer.search(teile[1])):
        teile = [t for t in teile if t not in zusatz]
        teile[-1] += "".join(f" ({t})" for t in zusatz)
    if len(teile) == 2:                         # die Fassung steht hinter dem Titel, der andere Teil ist der Interpret
        links = fassung_(teile[0]) and not fassung_(teile[1])
        if links:
            return teile[1], teile[0]
        wer = [klammer.sub(" ", t).strip() for t in teile]
        if fassung_(teile[0]) or fassung_(wer[1]) or _seite(wer, fans, False) == 0:
            return teile[0], teile[1]
        return wer[1], " ".join([teile[0], *(k[0] for k in klammer.finditer(teile[1]))])      # "Stay - Zedd (X Remix)"
    if len(teile) == 1:                         # gar kein Interpret: lieber den Remixer nennen als niemanden
        namen = [n for n in map(_remixer, (k for k in klammer.findall(teile[0]) if fassung_(k))) if n]
        return namen[0] if namen else "", teile[0]
    return "", titel


def zerlegen(interpret, titel, fans=lambda name: 0):
    """Nichts gefunden: Interpret und Titel aus dem lesen, was in Serato steht. fans(name): wie bekannt der Interpret ist, 0 = unbekannt."""
    teile = re.split(r"\s+·\s+", titel)
    if len(teile) == 2 and not interpret:                       # YouTube: "Pobre Corazón · Mario Baro, Kike Utrera"
        return teile[1], teile[0]
    if not interpret:
        wer, was = _ohne_interpret(titel, fans)
        if wer:
            return wer, was
    teile = re.split(r"\s+[-–—]\s+", titel)
    if len(teile) == 2 and not any(set(woerter(t)) & _VERSION for t in teile):
        wo = _seite(teile, fans, not interpret)
        # Steht ein Interpret daneben, ist das oft nur der Kanal. Ersetzen, wenn der im Titel deutlich bekannter ist
        if not interpret or fans(_erster(teile[wo])) > 3 * fans(_erster(interpret)) + 50:
            return teile[wo], teile[1 - wo]
    m = re.search(r"\s*[(\[](?:feat|ft)\.?\s+([^)\]]+)[)\]]", titel, re.I)
    if m and not interpret:                                     # "Desde Mis Ojos (feat. Mario Baro)" ohne Interpret
        return m[1], (titel[:m.start()] + titel[m.end():]).strip()
    return interpret, titel


def woerter(text):
    text = unicodedata.normalize("NFKD", text.casefold().replace("ß", "ss"))
    return re.findall(r"\w+", "".join(z for z in text if not unicodedata.combining(z)).replace("_", " ").replace("'", ""))


def _kern(titel):
    """Titel ohne Klammern und Gastangaben: das muss in Serato wiederzufinden sein."""
    return re.sub(r"\s*[(\[].*?[)\]]|\s+(feat|ft)\.?\s.*$|\s+[-–—]\s+.*$", "", titel, flags=re.I).strip() or titel


_SAMPLER = re.compile(r"\b(best of|greatest|hits?|party|workout|fitness|running|gym|summer|sommer|verano|compilation|collection|playlist|various|charts?|top \d+|"
                      r"now that|mix|dance|club|radio|karaoke|throwback|exitos|éxitos|lo mejor|[1-9]0s|2000s|(bachata|salsa|merengue|kizomba|latin|latino|pop|urbano) 20\d\d)\b", re.I)


def sampler(album, titel, interpret, wer=""):
    """Ist das Album eine Zusammenstellung ("Best of 2017")? Deren Cover hat mit dem Song nichts zu tun."""
    if wer:
        return "various" in wer.casefold() or "verschiedene" in wer.casefold()
    a = set(woerter(album))
    return bool(_SAMPLER.search(album)) and not set(woerter(_kern(titel))) <= a and not set(woerter(interpret)) <= a


def guete(wert, treffer):
    """Bei gleich guten Treffern zaehlt das Cover: Sampler zuletzt, bekannte Veroeffentlichungen zuerst."""
    return wert and max(0.01, wert - 0.5 * bool(treffer.get("sampler")) + 0.1 * treffer.get("beliebt", 0) + 0.1 * bool(treffer.get("single")))


def fremder_remix(treffer, lokal):
    """Ist der Treffer der Remix von jemandem, der in Serato nicht vorkommt? 'Greedy (casso remix)' statt 'Greedy (DJ Soltrix Bachata Remix)'."""
    teile = re.findall(r"[(\[{]([^)\]}]+)[)\]}]", treffer) + re.split(r"\s+[-–—]\s+", treffer)[1:]
    return any(set(woerter(t)) & _VERSION and set(woerter(t)) - _STIL - lokal for t in teile)


def bewerte(interpret, titel, laenge, treffer):
    """0 = passt nicht, sonst je hoeher desto besser. laenge in Sekunden, 0 = unbekannt."""
    lokal = woerter(interpret + " " + titel)
    menge = set(lokal)
    verdichtet = "".join(lokal)
    drin = lambda t: bool(t) and (set(woerter(t)) - _FUELL <= menge or "".join(woerter(t)) in verdichtet) and bool(woerter(t))
    if not drin(_kern(treffer["titel"])) or fremder_remix(treffer["titel"], menge):
        return 0
    namen = [n for n in treffer["namen"] if n]
    if not any(drin(n) for n in namen):
        return 0
    f = fassung(titel, treffer["titel"], treffer["namen"])
    if f and f[1] and set(woerter(f[0])) & {"remix", "edit", "mashup", "bootleg", "cover"} and not (
            "dj" in woerter(interpret) and set(woerter(interpret)) == {w for n in treffer["namen"] for w in woerter(n)}):      # sein eigener Remix, nur anders geschrieben
        return 0        # Serato nennt einen Remixer, den der Treffer nicht kennt: hoechstens das Original, auch bei gleicher Laenge
    fremd = set(woerter(treffer["titel"]))
    abstand = abs(laenge - treffer["laenge"]) if laenge and treffer["laenge"] else 15
    # Remix, Live- oder Bachata-Fassung: nur bei gleicher Angabe oder gleicher Laenge
    andere_fassung = bool((menge ^ fremd) & _VERSION)
    if abstand > (4 if andere_fassung else 25):
        return 0
    eigen = [w for w in woerter(titel) if w not in _FUELL]
    bekannt = fremd | {w for n in namen for w in woerter(n)}
    deckung = sum(w in bekannt for w in eigen) / len(eigen) if eigen else 1
    if deckung < 0.5:
        return 0
    return deckung + 1 / (1 + abstand / 5) + (0.2 if not (fremd - menge) else 0)


def aehnlich(interpret, titel, laenge, treffer):
    """Fuer unsichere Faelle: 0 = nichts gemeinsam, sonst je hoeher desto aehnlicher."""
    eigen = [w for w in woerter(titel) if w not in _FUELL | _VERSION] or woerter(titel)
    wer = [w for w in woerter(interpret) if w not in _FUELL | _WER]
    fremd_titel, fremd_wer = set(woerter(_kern(treffer["titel"]))), {w for n in treffer["namen"] for w in woerter(n)} - _WER
    # Titel und Interpret stehen in Serato oft durcheinander, darum zaehlt der Titel gegen beides
    im_titel = sum(w in fremd_titel for w in eigen)
    if not im_titel or fremder_remix(treffer["titel"], set(woerter(interpret + " " + titel))):
        return 0
    text = set(eigen + wer)
    if not fremd_titel - _FUELL <= set(woerter(titel)):
        return 0        # der gefundene Titel enthaelt Woerter, die in Serato fehlen: anderer Song
    if not fremd_wer & text and im_titel < len(eigen):
        return 0        # fremder Interpret: dann muss wenigstens der ganze Titel stimmen
    wert = (im_titel / len(eigen) + im_titel / len(fremd_titel)
            + sum(w in text for w in fremd_wer) / max(1, len(fremd_wer)))
    if wert < 1:
        return 0
    if set(woerter(titel)) & _VERSION == set(woerter(treffer["titel"])) & _VERSION:
        wert += 0.3
    abstand = abs(laenge - treffer["laenge"]) if laenge and treffer["laenge"] else 30
    return wert + 0.7 / (1 + abstand / 10)


def fassung(titel, treffer, namen=()):
    """(Zusatz, Remixer), wenn Serato einen Remix oder eine Version nennt, die der Treffer nicht hat, sonst None.
    'Usher - Crash - DJ Soltrix Bachata Remix' gegen 'Crash' -> ('DJ Soltrix Bachata Remix', 'DJ Soltrix')"""
    hat = set(woerter(treffer))
    kennt = hat | {w for n in namen for w in woerter(n)}
    ende = re.sub(r"[(\[{][^)\]}]*[)\]}]", " ", titel).split()        # ohne Trennzeichen: alles hinter dem, was der Treffer kennt
    ende = " ".join(ende[max([i + 1 for i, x in enumerate(ende) if set(woerter(x)) & kennt - _STIL], default=len(ende)):])
    teile = re.findall(r"[(\[{]([^)\]}]+)[)\]}]", titel) + re.split(r"\s+[-–—|·/]\s+", re.sub(r"[(\[{][^)\]}]*[)\]}]", " ", titel))[1:]
    ohne_namen = None
    for teil in (re.sub(r"\s+", " ", t).strip(" -–—()[]") for t in (*reversed(teile), ende)):
        teil = " ".join(x for x in teil.split() if not re.fullmatch(r"(19|20)\d\d", x) and not (set(woerter(x)) and set(woerter(x)) <= kennt - hat - _STIL))
        erste = teil.split()                    # "One Dance (Cover) DJ Tronky Bachata Remix": Der Titel vorn gehoert nicht zum Zusatz
        if erste:
            while erste and set(woerter(erste[0])) <= hat - _VERSION - _WER - {"bachata", "salsa", "merengue", "kizomba"}:
                erste.pop(0)
            teil = " ".join(erste)
        w = set(woerter(teil))
        if not w & _VERSION or w <= hat | _FUELL | {"radio", "edit"}:
            continue
        rest = [x for x in re.split(r"\s+", teil) if not set(woerter(x)) <= _STIL - _WER and not re.fullmatch(r"(19|20)\d\d", x)]
        allein = {y for x in rest for y in woerter(x)}
        wer = " ".join(rest).strip(" .,&-") if allein - _WER and not w & {"live", "vivo"} else ""
        if wer:
            return teil, wer
        ohne_namen = ohne_namen or (teil, "")       # "(Cover) DJ Tronky Remix": Ein Zusatz mit Namen sagt mehr
    return ohne_namen


def verschrieben(interpret, titel, laenge, treffer):
    """Gleicher Titel, gleiche Laenge, fast gleicher Interpret ("Kevin Kosmos" statt "Kewin Cosmos")."""
    glatt = lambda t: "".join(woerter(t))
    if not interpret or not laenge or abs(laenge - treffer["laenge"]) > 3 or glatt(titel) != glatt(treffer["titel"]):
        return 0
    eigene = [interpret, *re.split(r"\s*(?:,|&)\s*", interpret)]
    naehe = max(difflib.SequenceMatcher(None, glatt(a), glatt(b)).ratio() for a in eigene for b in treffer["namen"])
    return 1 + naehe if naehe >= 0.75 else 0


def grobe_anfragen(interpret, titel):
    """Zweiter Versuch, vereinfacht: nur der erste Interpret, ohne Klammern und Zusaetze. Hier zaehlen nur sichere Treffer."""
    erster = lambda t: re.split(r"\s*(?:,|&|\s(?:feat|ft)\.?\s)\s*", t, flags=re.I)[0]
    glatt = lambda t: re.sub(r"\s+", " ", re.sub(r"[(\[{][^)\]}]*[)\]}]|\s+[-–—|]?\s*\b(bachata|salsa|merengue|kizomba)\s*$", " ", t, flags=re.I)).strip()
    teile = [glatt(t) for t in re.split(r"\s+[-–—|·/]\s+", titel)]
    teile = [t for t in teile if t]
    if interpret:
        liste = [f"{erster(interpret)} {titel}", titel, f"{glatt(erster(interpret))} {glatt(titel)}"] + [f"{glatt(erster(interpret))} {t}" for t in teile[:2]]
    else:                                   # "Titel · Interpret, Interpret" oder "Interpret - Titel"
        liste = [f"{teile[0]} {erster(teile[1])}", f"{erster(teile[0])} {teile[1]}"] if len(teile) > 1 else teile
    return [t.strip() for t in dict.fromkeys(liste) if t.strip()][:5]


def anfragen(interpret, titel):
    """Suchtexte, vom genauen zum groben."""
    teile = [t for t in re.split(r"\s+[-–—|·]\s+", titel) if t]
    einfach = lambda t: re.sub(r"\s+", " ", re.sub(r"[()\[\]{}\"“”]|\s+x\s+|\s*[,&·/|]\s*|\s+[-–—]\s+", " ", t, flags=re.I)).strip()
    liste = [einfach(f"{interpret} {titel}")]
    if len(_namen(interpret)) > 1:              # mit allen Namen zugleich findet Deezer oft nichts
        liste += [einfach(f"{titel} {interpret}"), einfach(f"{_namen(interpret)[0]} {titel}")]
    if interpret and len(teile) > 1:
        liste += [einfach(titel)] + [einfach(f"{interpret} {t}") for t in teile[:2]]
    if interpret:
        liste.append(einfach(f"{interpret} {_kern(titel)}"))
    elif len(teile) > 2:
        liste.append(einfach(" ".join(teile[:2])))
    liste = list(dict.fromkeys(a for a in liste if a))[:6]
    # Remix, den es dort vielleicht nicht gibt: zuletzt nach dem Original fragen, davon stammt die Schreibweise von Titel und Interpret
    ohne = re.sub(r"\s*[(\[{][^)\]}]*[)\]}]", lambda m: "" if set(woerter(m[0])) & _VERSION else m[0], titel)
    ohne = [t for t in re.split(r"\s+[-–—|·]\s+", ohne) if not set(woerter(t)) & _VERSION]
    if ohne and set(woerter(titel)) & _VERSION:
        original = " ".join(ohne)
        # der Remixer steht oft auch beim Interpreten, das Original kennt ihn nicht: "Usher, DJ Soltrix" -> "Usher"
        zusatz = set(woerter(titel)) - set(woerter(original))
        wer = [n for n in _namen(interpret) if not set(woerter(n)) <= zusatz]
        eigene = [original] if len(ohne) > 1 or not interpret else [f"{wer[0] if len(wer) < len(_namen(interpret)) and wer else interpret} {original}"]
        if original not in eigene and (
                set(woerter(interpret)) <= set(woerter(titel)) or len(original.split()) > 2 and re.fullmatch(r"dj\s[^,&]+", interpret, re.I)):
            eigene.append(original)             # der Remixer steht als Interpret da, das Original stammt von jemand anderem
        liste += [t for t in eigene if t not in liste]
    elif set(woerter(titel)) & _VERSION and interpret and "(" in titel:
        liste.append(f"{interpret} {titel.split('(')[0].strip()}")
    return liste


class Netz:
    """Die beiden Suchdienste. Zertifikate werden geprueft (Voreinstellung von Python)."""

    def __init__(self):
        self.tls = ssl.create_default_context()
        self.zuletzt = {}

    def _hole(self, url, pause, grenze=2_000_000):
        ort = urllib.parse.urlsplit(url).hostname
        time.sleep(max(0, self.zuletzt.get(ort, 0) + pause - time.monotonic()))
        self.zuletzt[ort] = time.monotonic()
        a = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (playlist display)"})
        with urllib.request.urlopen(a, timeout=10, context=self.tls) as r:
            return r.read(grenze + 1)

    def deezer(self, text):
        d = json.loads(self._hole("https://api.deezer.com/search?limit=15&q=" + urllib.parse.quote(text), 0.15))
        if "error" in d:
            raise OSError("Deezer: " + str(d["error"].get("message")))
        for t in d.get("data", []):
            md5 = t["album"].get("md5_image") or t.get("md5_image")
            yield {"titel": t["title"], "namen": [t["artist"]["name"]], "laenge": t["duration"], "id": t["id"],
                   "sampler": sampler(t["album"].get("title", ""), t["title"], t["artist"]["name"]), "beliebt": min(1, t.get("rank", 0) / 1e6),
                   "single": woerter(t["album"].get("title", "")) in (woerter(t["title"]), woerter(_kern(t["title"]))),
                   "cover": f"https://cdn-images.dzcdn.net/images/cover/{md5}/{COVER}x{COVER}-000000-80-0-0.jpg" if md5 else ""}

    def fans(self, name):
        """Wie viele einem Interpreten mit genau diesem Namen folgen, 0 = gibt es nicht."""
        d = json.loads(self._hole("https://api.deezer.com/search/artist?limit=5&q=" + urllib.parse.quote(name), 0.15))
        return max((a.get("nb_fan", 0) for a in d.get("data", []) if "".join(woerter(a["name"])) == "".join(woerter(name))), default=0)

    def mitwirkende(self, treffer):
        """Alle Interpreten eines Deezer-Treffers."""
        d = json.loads(self._hole(f"https://api.deezer.com/track/{int(treffer['id'])}", 0.15))
        return list({c["name"].casefold(): c["name"] for c in d.get("contributors", [])}.values()) or treffer["namen"]

    def apple(self, text):
        d = json.loads(self._hole("https://itunes.apple.com/search?media=music&entity=song&country=DE&limit=15&term="
                                  + urllib.parse.quote(text), 3.1))     # Apple erlaubt etwa 20 Anfragen je Minute
        for t in d.get("results", []):
            if t.get("trackName"):
                yield {"titel": t["trackName"], "namen": [t["artistName"], *re.split(r"\s*(?:,|&)\s*", t["artistName"])],
                       "sampler": sampler(t.get("collectionName", ""), t["trackName"], t["artistName"], t.get("collectionArtistName", "")),
                       "single": t.get("collectionName", "").endswith("- Single"), "anzeige": t["artistName"], "laenge": t.get("trackTimeMillis", 0) / 1000,
                       "cover": t.get("artworkUrl100", "").replace("100x100bb", f"{COVER}x{COVER}bb")}

    def bild(self, url):
        return self._jpeg(url, MAX_COVER)

    def grossbild(self, url):
        """Dasselbe Cover in gross, beide Dienste nennen die Groesse in der Adresse."""
        return self._jpeg(url.replace(f"/{COVER}x{COVER}", f"/{GROSS}x{GROSS}"), MAX_GROSS)

    def _jpeg(self, url, grenze):
        roh = self._hole(url, 0, grenze)
        return roh if roh[:2] == b"\xff\xd8" and len(roh) <= grenze else None


def suche(netz, interpret, titel, laenge):
    """Bester Treffer als {titel, interpret, cover} oder None."""
    ersatz, ersatzwert = None, 0
    for dienst in (netz.deezer, netz.apple):
        beste, wert, auswahl = None, 0, {}
        for nr, text in enumerate(anfragen(interpret, titel)):
            for t in dienst(text):
                w = guete(bewerte(interpret, titel, laenge, t), t)
                if w:
                    auswahl.setdefault(t.get("id"), (w, t))
                if w > wert:
                    beste, wert = t, w
                if not beste:
                    w = guete(aehnlich(interpret, titel, laenge, t), t)
                    if w > ersatzwert:
                        ersatz, ersatzwert = t, w
            if wert > 1.7 and (nr or beste.get("single")):     # sonst noch einmal schauen, ob es die Single selbst gibt
                break
        for text in () if beste else grobe_anfragen(interpret, titel):
            for t in dienst(text):
                w = guete(bewerte(interpret, titel, laenge, t) or verschrieben(interpret, titel, laenge, t), t)
                if w > wert:
                    beste, wert = t, w
            if beste:
                break
        if beste:
            return _ergebnis(netz, _mit_dj(netz, interpret, beste, auswahl))
    if not ersatz:
        return None
    r = _ergebnis(netz, ersatz)
    if not ({w for n in ersatz["namen"] for w in woerter(n)} - _STIL) & set(woerter(f"{interpret} {titel}")):
        r["cover"] = ""                 # nur der Titel ist aehnlich: vielleicht ein ganz anderer Song
        r["interpret"] = interpret      # und dann auch nicht raten, von wem er ist
    f = fassung(titel, ersatz["titel"], ersatz["namen"])
    if f:                               # Remix, den es dort nicht gibt: Titel und Remixer bleiben aus Serato, das Cover vom Original waere falsch
        r["cover"] = ""
        if interpret and set(woerter(interpret)) - _WER == set(woerter(r["interpret"])) - _WER:
            r["interpret"] = interpret      # "Ozuna", nicht "Dj Ozuna"
        r["titel"] = f"{_kern(ersatz['titel'])} ({f[0]})"
        if f[1] and not set(woerter(f[1])) <= set(woerter(r["interpret"])):
            r["interpret"] += ", " + f[1]
        elif not f[1] and set(woerter(interpret)) & _WER and not set(woerter(interpret)) & set(woerter(r["interpret"])) - _WER:
            r["interpret"] += ", " + interpret      # "DJ Tronky | nicky jam el amante cover"
    if interpret and not (set(woerter(r["interpret"])) - _WER - _FUELL) & set(woerter(f"{interpret} {titel}")):
        r["interpret"] = interpret      # Cover und Schreibweise vom Treffer, der eigene Interpret bleibt
    return r


def _mit_dj(netz, interpret, beste, auswahl):
    """Nennt Serato einen DJ, den der beste Treffer nicht hat, gibt es vielleicht seine Fassung: Die Suche nennt nur den Hauptinterpreten."""
    djs = [set(woerter(n)) for n in _namen(interpret) if re.match(r"dj\s", n, re.I)]
    if not djs or "id" not in beste or len(auswahl) < 2:
        return beste
    hat = lambda t: any(d <= {w for n in (*netz.mitwirkende(t), t["titel"]) for w in woerter(n)} for d in djs)
    if hat(beste):
        return beste
    andere = sorted((x for x in auswahl.values() if x[1] is not beste), key=lambda x: -x[0])[:4]
    return next((t for _, t in andere if hat(t)), beste)


def _ergebnis(netz, t):
    return {"titel": t["titel"], "interpret": t.get("anzeige") or ", ".join(netz.mitwirkende(t)), "cover": "" if t.get("sampler") else t["cover"]}       # im Zweifel lieber keines (Wunsch des Nutzers)


class Songinfo:
    """Merkt sich alle Ergebnisse in privat/ und sucht im Hintergrund."""

    def __init__(self, ordner, netz=None, uhr=time.time):
        self.ordner, self.netz, self.uhr = ordner, netz, uhr
        self.datei = os.path.join(ordner, "songs.json")
        self.schloss = threading.Lock()
        self.offen = {}         # Schluessel -> Eintrag, neueste zuletzt
        self.vorrat = []        # Songs der Sammlung zum Vorladen fuer Abende ohne Internet, wichtigste zuletzt
        self.wecker = threading.Event()
        self.ohne_gross = {}    # Kennung -> bis wann nicht noch einmal versuchen
        self.gross_schloss = threading.Lock()
        self.grosse = {}        # Kennung -> JPEG, nur die letzten zwei und nur im Arbeitsspeicher (Wunsch des Nutzers: kein Platz auf der Festplatte)
        try:
            with open(self.datei, encoding="utf-8") as f:
                self.bekannt = json.load(f)
        except (OSError, ValueError):
            self.bekannt = {}

    @staticmethod
    def _schluessel(e):
        return f"{e.interpret}\t{e.titel}\t{e.laenge}"

    def name(self, e):
        """(Interpret, Titel, Cover-Kennung) sofort, notfalls nur aufgeraeumt."""
        d = self.bekannt.get(self._schluessel(e))
        if d and d["titel"]:
            return d["interpret"], ohne_video(d["titel"]), d["cover"]
        return (*zerlegen(*aufraeumen(e.interpret, e.titel)), "")

    def vormerken(self, eintraege):
        with self.schloss:
            for e in eintraege:
                k = self._schluessel(e)
                d = self.bekannt.get(k)
                alt = d and d.get("stand", 1) < STAND
                if d is None or alt or not d["cover"] and self.uhr() - d["zeit"] > NOCHMAL:
                    self.offen[k] = e
        if self.offen:
            self.wecker.set()

    def starten(self):
        if self.netz:
            threading.Thread(target=self._lauf, daemon=True).start()

    def _lauf(self):
        while True:
            self.wecker.wait(VORRAT_PAUSE if self.vorrat else None)
            self.wecker.clear()
            if not self.offen and self.vorrat:
                self._nachschub()
            while self.offen:
                if not self.eins():
                    time.sleep(30)      # kein Internet: spaeter weiter

    def _nachschub(self):
        """Den naechsten noch unbekannten Song der Sammlung vormerken. Songs vom Abend gehen immer vor."""
        while self.vorrat:
            e = self.vorrat.pop()
            if self._schluessel(e) not in self.bekannt:
                self.vormerken([e])
                return

    def eins(self):
        """Den neuesten offenen Song suchen. False: Internet nicht erreichbar."""
        with self.schloss:
            if not self.offen:
                return True
            k, e = list(self.offen.items())[-1]
        try:
            wer, was = aufraeumen(e.interpret, e.titel)
            r = suche(self.netz, wer, was, e.laenge)
            cover = self._cover(r["cover"]) if r and r["cover"] else ""
            if not r and hasattr(self.netz, "fans"):
                r = dict(zip(("interpret", "titel"), zerlegen(wer, was, self.netz.fans)))
            if r and not r["interpret"]:
                r["interpret"] = zerlegen(wer, was)[0]
        except OSError:                 # auch Zeitueberschreitung und HTTP-Fehler
            return False
        except Exception:               # unerwartete Antwort: als nicht gefunden merken
            r, cover = None, ""
        with self.schloss:
            self.offen.pop(k, None)
            self.bekannt[k] = {"titel": r["titel"] if r else "", "interpret": r["interpret"] if r else "",
                               "cover": cover, "zeit": int(self.uhr()), "stand": STAND, **({"url": r["cover"]} if cover else {})}
            self._sichern()
        return True

    def _sichern(self):
        os.makedirs(self.ordner, exist_ok=True)
        with open(self.datei + ".neu", "w", encoding="utf-8") as f:
            json.dump(self.bekannt, f, ensure_ascii=False)
        os.replace(self.datei + ".neu", self.datei)

    def grossbild(self, kennung):
        """Grosse Fassung eines Covers als JPEG oder None, aus dem Internet. Darf dauern. Bleibt nur, bis zwei andere kommen."""
        if not self.bild(kennung):
            return None
        with self.gross_schloss:                # zwei Fenster fragen zugleich: nur einmal holen
            if kennung in self.grosse:
                return self.grosse[kennung]
            if not self.netz or self.uhr() < self.ohne_gross.get(kennung, 0):
                return None
            roh = None
            try:
                k, d = next((k, d) for k, d in list(self.bekannt.items()) if d["cover"] == kennung)
                if "url" not in d:              # vor Version 0.2 gemerkt: noch einmal suchen
                    interpret, titel, laenge = k.split("\t")
                    r = suche(self.netz, *aufraeumen(interpret, titel), float(laenge))
                    if r and r["cover"] and self._kennung(self.netz.bild(r["cover"]) or b"") == kennung:       # wirklich dasselbe Bild
                        with self.schloss:
                            d["url"] = r["cover"]
                            self._sichern()
                if d.get("url"):
                    roh = self.netz.grossbild(d["url"])
            except Exception:                   # kein Internet, unerwartete Antwort: Es bleibt beim kleinen Bild
                pass
            if not roh:
                self.ohne_gross[kennung] = self.uhr() + 600
                return None
            self.grosse[kennung] = roh
            for alt in list(self.grosse)[:-2]:
                del self.grosse[alt]
            return roh

    @staticmethod
    def _kennung(roh):
        return hashlib.sha256(roh).hexdigest()[:8]

    def _cover(self, url):
        roh = self.netz.bild(url)
        return self._cover_ablegen(roh) if roh else ""

    def _cover_ablegen(self, roh):
        kennung = self._kennung(roh)
        os.makedirs(os.path.join(self.ordner, "cover"), exist_ok=True)
        with open(self._pfad(kennung), "wb") as f:
            f.write(roh)
        return kennung

    def _pfad(self, kennung):
        return os.path.join(self.ordner, "cover", kennung + ".jpg")

    def bild(self, kennung):
        """JPEG oder None. Nur echte Kennungen, nie ein Pfad."""
        if not re.fullmatch(r"[0-9a-f]{8}", kennung):
            return None
        try:
            with open(self._pfad(kennung), "rb") as f:
                return f.read()
        except OSError:
            return None
