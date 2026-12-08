"""Kommandozeile:
    python -m akquise lauf          # Eingang einlesen, filtern, Freigabeliste füllen
    python -m akquise web           # Freigabeliste im Browser öffnen
    python -m akquise liste         # Freigabeliste in der Konsole
    python -m akquise api-test      # Insolvenz-Radar: Key und Restkontingent prüfen
    python -m akquise senden        # alle freigegebenen Einträge versenden (gemäß Modus)
"""
from __future__ import annotations

import argparse
import logging

from .config import lade_config, pfad
from .db import DB
from .pipeline import tageslauf
from .versand import VersandFehler, versende


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="akquise")
    ap.add_argument("befehl", choices=["lauf", "web", "liste", "senden", "api-test"])
    ap.add_argument("--config", default=None)
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    cfg = lade_config(args.config)
    db = DB(pfad(cfg["datenbank"]))

    if args.befehl == "lauf":
        print(tageslauf(cfg, db))
    elif args.befehl == "liste":
        for k in db.liste("neu"):
            b = k.bekanntmachung
            print(f"[{k.id}] {k.score:>3}  {b.az:<14} {b.schuldner[:40]:<40} -> {b.verwalter} ({b.kanzlei})")
    elif args.befehl == "senden":
        for k in db.liste("freigegeben"):
            try:
                print(k.id, versende(k, cfg, db))
                db.setze_status(k.id, "versendet")
            except VersandFehler as e:
                print(k.id, "FEHLER:", e)
                db.setze_status(k.id, "fehler", str(e))
    elif args.befehl == "api-test":
        from .quellen.insolvenz_radar import InsolvenzRadarQuelle
        print(InsolvenzRadarQuelle(cfg).status())
    elif args.befehl == "web":
        from .web import erstelle_app
        erstelle_app(cfg, db).run(host=cfg["web"]["host"], port=cfg["web"]["port"], debug=False)


if __name__ == "__main__":
    main()
