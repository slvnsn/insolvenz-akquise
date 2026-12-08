"""Täglicher Lauf: abrufen -> analysieren -> filtern -> recherchieren -> Freigabeliste."""
from __future__ import annotations

import logging

from .config import pfad
from .db import DB
from .filter import bewerte
from .quellen import erstelle_quelle
from .quellen.ordner import OrdnerQuelle
from .recherche import recherchiere

log = logging.getLogger(__name__)


def tageslauf(cfg: dict, db: DB | None = None) -> dict:
    db = db or DB(pfad(cfg["datenbank"]))
    quelle = erstelle_quelle(cfg)
    stat = {"gelesen": 0, "neu_auf_liste": 0, "aussortiert": 0, "doppelt": 0}
    for b in quelle.abrufen():
        stat["gelesen"] += 1
        if db.existiert(b.quelle_id):
            stat["doppelt"] += 1
            continue
        behalten, score, grund = bewerte(b, cfg["filter"])
        if behalten:
            db.speichern(b, score, "neu", grund, recherchiere(b))
            stat["neu_auf_liste"] += 1
        else:
            db.speichern(b, score, "aussortiert", grund)
            stat["aussortiert"] += 1
        log.info("%s | %s | %s | %s", b.az, b.schuldner, "OK" if behalten else "raus", grund)
    if isinstance(quelle, OrdnerQuelle):
        quelle.archivieren()
    return stat
