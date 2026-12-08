"""Lokale Freigabeliste (nur auf 127.0.0.1): ein Klick = Freigeben und Versenden."""
from __future__ import annotations

from flask import Flask, abort, flash, redirect, render_template, request, url_for

from .db import DB
from .kanzleien import lade
from .pipeline import tageslauf
from .versand import VersandFehler, baue_mail, empfaenger_pruefen, versende

STATUS = ["neu", "freigegeben", "versendet", "fehler", "abgelehnt", "aussortiert"]


def erstelle_app(cfg: dict, db: DB) -> Flask:
    app = Flask(__name__, template_folder="web_templates")
    app.secret_key = "nur-lokal"

    @app.get("/")
    def liste():
        status = request.args.get("status", "neu")
        verzeichnis = lade()
        eintraege = [(k, *empfaenger_pruefen(k, cfg, verzeichnis)) for k in db.liste(status)]
        zaehler = {s: len(db.liste(s)) for s in STATUS}
        return render_template("liste.html", eintraege=eintraege, status=status, zaehler=zaehler,
                               modus=cfg["versand"]["modus"], echt=cfg["versand"].get("echt_senden"))

    @app.get("/vorschau/<int:id_>")
    def vorschau(id_: int):
        k = db.hole(id_) or abort(404)
        an, problem = empfaenger_pruefen(k, cfg)
        mail = baue_mail(k, cfg, an or "(keine Adresse)")
        return render_template("vorschau.html", k=k, mail=mail, problem=problem)

    @app.post("/freigeben/<int:id_>")
    def freigeben(id_: int):
        k = db.hole(id_) or abort(404)
        try:
            ergebnis = versende(k, cfg, db)
            db.setze_status(id_, "versendet", ergebnis)
            flash(f"{k.bekanntmachung.schuldner}: {ergebnis}", "ok")
        except VersandFehler as e:
            db.setze_status(id_, "fehler", str(e))
            flash(f"{k.bekanntmachung.schuldner}: {e}", "fehler")
        return redirect(request.referrer or url_for("liste"))

    @app.post("/ablehnen/<int:id_>")
    def ablehnen(id_: int):
        db.setze_status(id_, "abgelehnt")
        return redirect(request.referrer or url_for("liste"))

    @app.post("/zuruecksetzen/<int:id_>")
    def zuruecksetzen(id_: int):
        db.setze_status(id_, "neu", "")
        return redirect(request.referrer or url_for("liste"))

    @app.post("/lauf")
    def lauf():
        flash(f"Tageslauf: {tageslauf(cfg, db)}", "ok")
        return redirect(url_for("liste"))

    return app
