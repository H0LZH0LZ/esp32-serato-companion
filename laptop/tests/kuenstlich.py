"""Kuenstliche Serato-Datenbank mit erfundenen Songs, fuer Tests und Vorschaubilder."""
import sqlite3

SCHEMA = """CREATE TABLE history_entry(id INTEGER PRIMARY KEY AUTOINCREMENT, file_name TEXT, portable_id TEXT,
 artist TEXT NOT NULL DEFAULT '', name TEXT NOT NULL DEFAULT '', length_ms INTEGER,
 session_id INTEGER, start_time INTEGER, end_time INTEGER DEFAULT -1, played INTEGER NOT NULL DEFAULT 0, deck TEXT)"""
SONGS = [("Die Testpiloten", "Nullpunkt"), ("Lina Beispiel", "Sommer im Konjunktiv"), ("Muster & Söhne", "Größer als Übermut"),
         ("The Placeholders", "Lorem Ipsum (Extended Club Mix)"), ("DJ Dummy", "Null Eins Null"), ("Orquesta Ficticia", "Canción de Prueba"),
         ("Mockingbirds", "Fake It Slow"), ("Lina Beispiel", "Zweite Näherung"), ("The Placeholders", "Your Text Here"), ("Variable X", "Unbekannte Größe")]


def anlegen(pfad):
    c = sqlite3.connect(pfad, isolation_level=None)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA wal_autocheckpoint=0")    # wie bei Serato steht Neues erst nur in der WAL-Datei
    c.execute(SCHEMA)
    return c


def laden(c, start, interpret, titel, gespielt=0, ende=-1, laenge=240, datei=None, deck="1"):
    return c.execute("INSERT INTO history_entry(start_time,artist,name,played,end_time,length_ms,file_name,deck) "
                     "VALUES(?,?,?,?,?,?,?,?)", (int(start), interpret, titel, gespielt, int(ende), laenge * 1000, datei, deck)).lastrowid


def beispielabend(c, jetzt):
    n = len(SONGS)
    for i, (a, t) in enumerate(SONGS):
        start = jetzt - (n - 1 - i) * 230 - 90
        laden(c, start, a, t, 1, -1 if i == n - 1 else start + 235, deck=str(i % 2 + 1))
    laden(c, jetzt - 20, "Geheim", "Nächster Song, nur geladen")
