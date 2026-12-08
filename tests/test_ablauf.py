from akquise.db import DB
from akquise.pipeline import tageslauf
from akquise.quellen.portal import PortalGesperrt, PortalQuelle
from akquise.versand import VersandFehler, versende
from akquise.web import erstelle_app

import pytest


def test_tageslauf_und_versand(cfg, tmp_path):
    db = DB(cfg["datenbank"])
    stat = tageslauf(cfg, db)
    assert stat == {"gelesen": 3, "neu_auf_liste": 2, "aussortiert": 1, "doppelt": 0}
    assert (tmp_path / "archiv" / "beispiele.txt").exists()

    neu = {k.bekanntmachung.az: k for k in db.liste("neu")}
    # Kanzlei mit Einwilligung (vorlagen/kanzleien.csv) -> Testmail als .eml
    ergebnis = versende(neu["12 IN 345/26"], cfg, db)
    assert ergebnis.startswith("ok: Testmodus")
    eml = next((tmp_path / "ausgang").glob("*.eml")).read_text()
    assert "Muster Bau GmbH" in eml and "Sehr geehrter Herr Dr. Beispiel" in eml
    # Doppelversand wird verhindert
    with pytest.raises(VersandFehler):
        versende(neu["12 IN 345/26"], cfg, db)
    # Ohne Adresse/Einwilligung kein Versand
    with pytest.raises(VersandFehler):
        versende(neu["7 IN 88/26"], cfg, db)


def test_echter_versand_gesperrt(cfg):
    db = DB(cfg["datenbank"])
    tageslauf(cfg, db)
    cfg["versand"]["modus"] = "outlook_senden"
    k = [k for k in db.liste("neu") if k.bekanntmachung.az == "12 IN 345/26"][0]
    with pytest.raises(VersandFehler, match="gesperrt"):
        versende(k, cfg, db)


def test_portal_bricht_ohne_erlaubnis_ab(cfg, monkeypatch):
    monkeypatch.setattr("akquise.quellen.portal.abruf_erlaubt", lambda *a, **k: False)
    with pytest.raises(PortalGesperrt):
        list(PortalQuelle(cfg).abrufen())


def test_weboberflaeche(cfg):
    db = DB(cfg["datenbank"])
    tageslauf(cfg, db)
    client = erstelle_app(cfg, db).test_client()
    seite = client.get("/").get_data(as_text=True)
    assert "Muster Bau GmbH" in seite and "Freigeben" in seite
    k = [k for k in db.liste("neu") if k.bekanntmachung.az == "12 IN 345/26"][0]
    assert client.get(f"/vorschau/{k.id}").status_code == 200
    client.post(f"/freigeben/{k.id}")
    assert db.hole(k.id).status == "versendet"
