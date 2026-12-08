"""SQLite-Speicher für Bekanntmachungen, Freigabestatus und Versandprotokoll."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from .models import Bekanntmachung, Kandidat

SCHEMA = """
CREATE TABLE IF NOT EXISTS bekanntmachungen (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quelle_id TEXT UNIQUE NOT NULL,
    daten TEXT NOT NULL,
    score INTEGER DEFAULT 0,
    status TEXT DEFAULT 'neu',
    recherche TEXT DEFAULT '{}',
    hinweis TEXT DEFAULT '',
    erstellt TEXT NOT NULL,
    geaendert TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS versandlog (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bekanntmachung_id INTEGER REFERENCES bekanntmachungen(id),
    empfaenger TEXT,
    modus TEXT,
    ergebnis TEXT,
    zeitpunkt TEXT NOT NULL
);
"""


def _jetzt() -> str:
    return datetime.now().isoformat(timespec="seconds")


class DB:
    def __init__(self, pfad: str | Path):
        Path(pfad).parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(str(pfad), check_same_thread=False)
        self.con.row_factory = sqlite3.Row
        self.con.executescript(SCHEMA)

    def existiert(self, quelle_id: str) -> bool:
        return self.con.execute(
            "SELECT 1 FROM bekanntmachungen WHERE quelle_id=?", (quelle_id,)
        ).fetchone() is not None

    def speichern(self, b: Bekanntmachung, score: int, status: str = "neu",
                  hinweis: str = "", recherche: dict | None = None) -> int | None:
        if self.existiert(b.quelle_id):
            return None
        cur = self.con.execute(
            "INSERT INTO bekanntmachungen (quelle_id, daten, score, status, recherche, hinweis, erstellt, geaendert)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (b.quelle_id, json.dumps(b.als_dict(), ensure_ascii=False), score, status,
             json.dumps(recherche or {}, ensure_ascii=False), hinweis, _jetzt(), _jetzt()),
        )
        self.con.commit()
        return cur.lastrowid

    def _kandidat(self, row: sqlite3.Row) -> Kandidat:
        return Kandidat(
            id=row["id"],
            bekanntmachung=Bekanntmachung(**json.loads(row["daten"])),
            score=row["score"], status=row["status"],
            recherche=json.loads(row["recherche"] or "{}"), hinweis=row["hinweis"],
        )

    def liste(self, status: str | None = None) -> list[Kandidat]:
        sql = "SELECT * FROM bekanntmachungen"
        args: tuple = ()
        if status:
            sql += " WHERE status=?"
            args = (status,)
        sql += " ORDER BY score DESC, id DESC"
        return [self._kandidat(r) for r in self.con.execute(sql, args)]

    def hole(self, id_: int) -> Kandidat | None:
        row = self.con.execute("SELECT * FROM bekanntmachungen WHERE id=?", (id_,)).fetchone()
        return self._kandidat(row) if row else None

    def setze_status(self, id_: int, status: str, hinweis: str | None = None) -> None:
        if hinweis is None:
            self.con.execute("UPDATE bekanntmachungen SET status=?, geaendert=? WHERE id=?",
                             (status, _jetzt(), id_))
        else:
            self.con.execute("UPDATE bekanntmachungen SET status=?, hinweis=?, geaendert=? WHERE id=?",
                             (status, hinweis, _jetzt(), id_))
        self.con.commit()

    def setze_recherche(self, id_: int, recherche: dict) -> None:
        self.con.execute("UPDATE bekanntmachungen SET recherche=?, geaendert=? WHERE id=?",
                         (json.dumps(recherche, ensure_ascii=False), _jetzt(), id_))
        self.con.commit()

    def protokolliere(self, id_: int, empfaenger: str, modus: str, ergebnis: str) -> None:
        self.con.execute(
            "INSERT INTO versandlog (bekanntmachung_id, empfaenger, modus, ergebnis, zeitpunkt) VALUES (?,?,?,?,?)",
            (id_, empfaenger, modus, ergebnis, _jetzt()))
        self.con.commit()

    def schon_angeschrieben(self, email: str, az: str) -> bool:
        """Verhindert Doppelversand derselben Kanzlei zum selben Verfahren."""
        return self.con.execute(
            "SELECT 1 FROM versandlog v JOIN bekanntmachungen b ON b.id=v.bekanntmachung_id "
            "WHERE lower(v.empfaenger)=lower(?) AND b.daten LIKE ? AND v.ergebnis LIKE 'ok%'",
            (email, f'%"az": "{az}"%')).fetchone() is not None
