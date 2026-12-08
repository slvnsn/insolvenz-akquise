import pytest

from akquise.db import DB
from akquise.pipeline import tageslauf
from akquise.quellen.insolvenz_radar import ApiFehler, InsolvenzRadarQuelle, LimitErreicht

EINTRAG = {
    "veroeffentlicht": "2026-12-07", "az": "12 IN 345/26", "gericht": "Amtsgericht Köln",
    "name": "Muster Bau GmbH", "sitz": "Köln", "register": "12345", "reg_type": "HRB",
    "type": "sicherungsmassnahme",
    "administrator": {"name": "Dr. Max Beispiel", "street": "Domstraße 1", "zip": "50668", "city": "Köln",
                      "office": "Beispielkanzlei Partnerschaft mbB", "phone": "0221 123456",
                      "email": "info@beispiel-kanzlei.de"},
    "debtor_address_street": "Industriestraße", "debtor_address_housenumber": "5",
    "debtor_address_postcode": "50667", "debtor_address_city": "Köln",
    "message": "Please upgrade to the Business plan to access this field",
    "entry_link": "https://insolvenz-radar.de/x/1",
}
PRIVAT = {"veroeffentlicht": "2026-12-07", "az": "3 IK 1/26", "gericht": "Amtsgericht Bonn",
          "lastname": "Privat", "firstname": "Peter", "birthday": "1980-01-01", "type": "eroeffnung"}


@pytest.fixture
def ir_cfg(cfg):
    cfg["quelle"]["typ"] = "insolvenz_radar"
    cfg["insolvenz_radar"].update(api_key="test", typen=["sicherungsmassnahme", "eroeffnung"], max_abrufe=5)
    return cfg


def test_tageslauf_mit_api(ir_cfg, monkeypatch):
    aufrufe = []

    def fake_get(self, pfad, params=None):
        self.abrufe += 1
        aufrufe.append(params)
        daten = [EINTRAG] if params["type"] == "sicherungsmassnahme" else [PRIVAT]
        return {"data": daten, "meta": {"page": 1, "per_page": 3, "total": 1}}

    monkeypatch.setattr(InsolvenzRadarQuelle, "_get", fake_get)
    db = DB(ir_cfg["datenbank"])
    assert tageslauf(ir_cfg, db) == {"gelesen": 2, "neu_auf_liste": 1, "aussortiert": 1, "doppelt": 0}
    assert len(aufrufe) == 2 and aufrufe[0]["per_page"] == 3 and aufrufe[0]["business_insolvencies"] == 1
    b = db.liste("neu")[0].bekanntmachung
    assert (b.schuldner, b.rechtsform, b.register) == ("Muster Bau GmbH", "GmbH", "HRB 12345")
    assert b.kanzlei_email == "info@beispiel-kanzlei.de" and b.kanzlei == "Beispielkanzlei Partnerschaft mbB"
    assert b.art == "Sicherungsmaßnahmen" and b.datum == "07.12.2026"
    assert "Please upgrade" not in b.text
    # zweiter Lauf: keine Duplikate
    assert tageslauf(ir_cfg, db)["doppelt"] == 2


def test_max_abrufe_und_limit(ir_cfg, monkeypatch):
    ir_cfg["insolvenz_radar"]["max_abrufe"] = 2

    def fake_get(self, pfad, params=None):
        self.abrufe += 1
        if self.abrufe == 2:
            raise LimitErreicht("429")
        e = dict(EINTRAG, entry_link=f"l{params['page']}")
        return {"data": [e], "meta": {"page": params["page"], "per_page": 1, "total": 50}}

    monkeypatch.setattr(InsolvenzRadarQuelle, "_get", fake_get)
    assert len(list(InsolvenzRadarQuelle(ir_cfg).abrufen())) == 1


def test_ohne_key(ir_cfg, monkeypatch):
    monkeypatch.delenv("INSOLVENZ_RADAR_API_KEY", raising=False)
    ir_cfg["insolvenz_radar"]["api_key"] = ""
    with pytest.raises(ApiFehler, match="API-Key"):
        list(InsolvenzRadarQuelle(ir_cfg).abrufen())
