"""Kleiner QR-Erzeuger: Byte-Modus, Fehlerkorrektur M, Version 1 bis 6 (bis 106 Zeichen)."""

# Version: (Korrekturbytes je Block, Bloecke, Datenbytes je Block, Mitte des Ausrichtungsmusters)
_VERSIONEN = {1: (10, 1, 16, 0), 2: (16, 1, 28, 18), 3: (26, 1, 44, 22),
              4: (18, 2, 32, 26), 5: (24, 2, 43, 30), 6: (16, 4, 27, 34)}
_MASKEN = [lambda z, s: (z + s) % 2 == 0, lambda z, s: z % 2 == 0,
           lambda z, s: s % 3 == 0, lambda z, s: (z + s) % 3 == 0,
           lambda z, s: (z // 2 + s // 3) % 2 == 0, lambda z, s: z * s % 2 + z * s % 3 == 0,
           lambda z, s: (z * s % 2 + z * s % 3) % 2 == 0,
           lambda z, s: ((z + s) % 2 + z * s % 3) % 2 == 0]


def _mal(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = a << 1 ^ (0x11D if a & 0x80 else 0)
        b >>= 1
    return r


def korrektur(daten, anzahl):
    """Reed-Solomon-Korrekturbytes."""
    gen, wurzel = [1], 1
    for _ in range(anzahl):
        neu = gen + [0]
        for i, g in enumerate(gen):
            neu[i + 1] ^= _mal(g, wurzel)
        gen, wurzel = neu, _mal(wurzel, 2)
    rest = list(daten) + [0] * anzahl
    for i in range(len(daten)):
        f = rest[i]
        for j, g in enumerate(gen):
            rest[i + j] ^= _mal(g, f)
    return rest[-anzahl:]


def format_bits(maske):
    wert = maske        # Stufe M hat die Kennung 00
    rest = wert << 10
    for i in range(14, 9, -1):
        if rest >> i & 1:
            rest ^= 0x537 << (i - 10)
    return (wert << 10 | rest) ^ 0x5412


def _strafe(m):
    n, summe = len(m), 0
    for reihen in (m, [list(s) for s in zip(*m)]):
        for r in reihen:
            lauf = 1
            for i in range(1, n + 1):
                if i < n and r[i] == r[i - 1]:
                    lauf += 1
                else:
                    summe += lauf - 2 if lauf >= 5 else 0
                    lauf = 1
            text = "".join("1" if x else "0" for x in r)
            for i in range(n - 10):
                summe += 40 * (text[i:i + 11] in ("10111010000", "00001011101"))
    summe += 3 * sum(m[z][s] == m[z][s + 1] == m[z + 1][s] == m[z + 1][s + 1]
                     for z in range(n - 1) for s in range(n - 1))
    dunkel = sum(map(sum, m)) * 100 / (n * n)
    return summe + 10 * int(abs(dunkel - 50) / 5)


def matrix(text):
    roh = text.encode("utf-8")
    for version, (ec, bloecke, je, mitte) in _VERSIONEN.items():
        if len(roh) + 2 <= bloecke * je:
            break
    else:
        raise ValueError("Text zu lang fuer den QR-Code")
    bits = "0100" + f"{len(roh):08b}" + "".join(f"{b:08b}" for b in roh) + "0000"
    daten = [int(bits[i:i + 8].ljust(8, "0"), 2) for i in range(0, len(bits), 8)]
    platz = bloecke * je
    daten = (daten + [0xEC, 0x11] * platz)[:platz]
    teile = [daten[i * je:(i + 1) * je] for i in range(bloecke)]
    ecs = [korrektur(t, ec) for t in teile]
    folge = [t[i] for i in range(je) for t in teile] + [e[i] for i in range(ec) for e in ecs]
    strom = "".join(f"{b:08b}" for b in folge)

    n = 17 + 4 * version
    m = [[False] * n for _ in range(n)]
    fest = [[False] * n for _ in range(n)]

    def setze(z, s, wert):
        if 0 <= z < n and 0 <= s < n:
            m[z][s], fest[z][s] = bool(wert), True

    for i in range(n):
        setze(6, i, i % 2 == 0)
        setze(i, 6, i % 2 == 0)
    for z0, s0 in ((3, 3), (3, n - 4), (n - 4, 3)):
        for dz in range(-4, 5):
            for ds in range(-4, 5):
                setze(z0 + dz, s0 + ds, max(abs(dz), abs(ds)) not in (2, 4))
    if mitte:
        for dz in range(-2, 3):
            for ds in range(-2, 3):
                setze(mitte + dz, mitte + ds, max(abs(dz), abs(ds)) != 1)

    def format_setzen(maske):
        f = format_bits(maske)
        for i in range(15):
            b = f >> i & 1
            setze(i if i < 6 else i + 1 if i < 8 else n - 15 + i, 8, b)
            setze(8, n - 1 - i if i < 8 else 7 if i == 8 else 14 - i, b)
        setze(n - 8, 8, 1)

    format_setzen(0)
    pos, s, hoch = 0, n - 1, True
    while s > 0:
        if s == 6:
            s -= 1
        for z in (range(n - 1, -1, -1) if hoch else range(n)):
            for sp in (s, s - 1):
                if not fest[z][sp]:
                    m[z][sp] = pos < len(strom) and strom[pos] == "1"
                    pos += 1
        s, hoch = s - 2, not hoch

    beste = None
    grund = [r[:] for r in m]
    for k, regel in enumerate(_MASKEN):
        m[:] = [[w != (not fest[z][s] and regel(z, s)) for s, w in enumerate(r)]
                for z, r in enumerate(grund)]
        format_setzen(k)
        strafe = _strafe(m)
        if beste is None or strafe < beste[0]:
            beste = strafe, [r[:] for r in m]
    return beste[1]


def svg(text):
    m = matrix(text)
    n = len(m) + 8      # vier Module Rand ringsum
    weg = "".join(f"M{s + 4} {z + 4}h1v1h-1z" for z, r in enumerate(m) for s, w in enumerate(r) if w)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" shape-rendering="crispEdges">'
            f'<path fill="#fff" d="M0 0h{n}v{n}H0z"/><path d="{weg}"/></svg>')
