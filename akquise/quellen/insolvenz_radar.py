"""Datenquelle: Insolvenz-Radar API (https://insolvenz-radar.de/api/).

API-Key NICHT in den Code oder config.yaml schreiben, sondern
  - Umgebungsvariable INSOLVENZ_RADAR_API_KEY  oder
  - config.local.yaml -> insolvenz_radar: { api_key: "..." }  (wird nicht eingecheckt)

Ausgelegt auf die kostenlose Testversion (3 Einträge pro Seite, wenige Abrufe):
`max_abrufe` begrenzt die HTTP-Requests pro Lauf, bei 429 (Tageslimit) wird
sauber abgebrochen und das bisher Gelesene verarbeitet.
"""
from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta
from typing import Iterator

from ..models import Bekanntmachung
from ..parser import rechtsform_aus
from .base import Quelle

log = logging.getLogger(__name__)

BASIS_URL = "https://api.insolvenz-radar.de/v1"

TYP_ZU_ART = {
    "sicherungsmassnahme": "Sicherungsmaßnahmen",
    "eroeffnung": "Eröffnung",
    "abweisung_mangels_masse": "Abweisung mangels Masse",
    "entscheidung_im_verfahren": "Entscheidung im Verfahren",
    "entscheidung_nach_aufhebung_des_verfahrens": "Entscheidung nach Aufhebung",
    "verteilungsverzeichnisse": "Verteilungsverzeichnis",
    "entscheidung_im_restschuldbefreiungsverfahren": "Restschuldbefreiung",
    "ueberwachte_insolvenzplaene": "Überwachter Insolvenzplan",
    "sonstiges": "Sonstiges",
}


class ApiFehler(RuntimeError):
    pass


class LimitErreicht(ApiFehler):
    pass


def _nutzbar(wert) -> str:
    """Leere Werte und 'Please upgrade …'-Platzhalter der kleineren Tarife ausblenden."""
    if wert is None or isinstance(wert, (dict, list)):
        return ""
    s = str(wert).strip()
    return "" if s.lower().startswith("please upgrade") else s


def _datum_de(iso: str) -> str:
    try:
        return date.fromisoformat(iso[:10]).strftime("%d.%m.%Y")
    except (ValueError, TypeError):
        return iso or ""


def eintrag_zu_bekanntmachung(e: dict) -> Bekanntmachung:
    adm = e.get("administrator") if isinstance(e.get("administrator"), dict) else {}
    name = _nutzbar(e.get("name")) or " ".join(
        x for x in (_nutzbar(e.get("firstname")), _nutzbar(e.get("lastname"))) if x)
    typ = e.get("type") or ""
    art = TYP_ZU_ART.get(typ, typ)
    register = " ".join(x for x in (_nutzbar(e.get("reg_type")), _nutzbar(e.get("register"))) if x) \
        or _nutzbar(e.get("reg_number"))
    schuldner_adr = ", ".join(x for x in (
        " ".join(x for x in (_nutzbar(e.get("debtor_address_street")), _nutzbar(e.get("debtor_address_housenumber"))) if x),
        " ".join(x for x in (_nutzbar(e.get("debtor_address_postcode")), _nutzbar(e.get("debtor_address_city"))) if x),
    ) if x) or _nutzbar(e.get("sitz"))
    kanzlei_adr = ", ".join(x for x in (
        _nutzbar(adm.get("street")),
        " ".join(x for x in (_nutzbar(adm.get("zip")), _nutzbar(adm.get("city"))) if x),
    ) if x)
    nachricht = _nutzbar(e.get("message"))
    text = nachricht or (
        f"{e.get('az', '')} {e.get('gericht', '')}: {art} – {name}, {schuldner_adr}. "
        f"Verwalter: {_nutzbar(adm.get('name'))}, {_nutzbar(adm.get('office'))}, {kanzlei_adr}. "
        f"Unternehmensgegenstand: {_nutzbar(e.get('company_purpose'))}"
    )
    quelle_id = "ir:" + (_nutzbar(e.get("entry_link")) or
                         "|".join(str(e.get(k, "")) for k in ("veroeffentlicht", "gericht", "az", "type")))
    privat = bool(_nutzbar(e.get("birthday")) or (_nutzbar(e.get("lastname")) and not _nutzbar(e.get("name"))))
    return Bekanntmachung(
        quelle_id=quelle_id, text=text,
        az=_nutzbar(e.get("az")), gericht=_nutzbar(e.get("gericht")),
        datum=_datum_de(e.get("veroeffentlicht") or ""), art=art,
        schuldner=name, rechtsform=rechtsform_aus(name), sitz=schuldner_adr, register=register,
        verwalter=_nutzbar(adm.get("name")),
        verwalter_titel="Insolvenzverwalter" if typ == "eroeffnung" else "vorläufiger Insolvenzverwalter/Gutachter",
        kanzlei=_nutzbar(adm.get("office")), kanzlei_adresse=kanzlei_adr,
        kanzlei_email=_nutzbar(adm.get("email")), kanzlei_telefon=_nutzbar(adm.get("phone")),
        privatperson=privat,
    )


class InsolvenzRadarQuelle(Quelle):
    def __init__(self, cfg: dict):
        super().__init__(cfg)
        ir = cfg.get("insolvenz_radar") or {}
        self.api_key = os.environ.get("INSOLVENZ_RADAR_API_KEY") or ir.get("api_key") or ""
        self.basis_url = ir.get("basis_url", BASIS_URL).rstrip("/")
        self.typen = ir.get("typen") or ["sicherungsmassnahme", "eroeffnung"]
        self.tage_zurueck = int(ir.get("tage_zurueck", 1))
        self.per_page = int(ir.get("per_page", 3))          # Free/Light: max. 3
        self.max_abrufe = int(ir.get("max_abrufe", 5))      # Schutz für das Tageslimit
        self.zusatz = ir.get("filter") or {}                # weitere API-Parameter, z. B. gericht, sitz
        self.abrufe = 0
        self.limit_rest: str | None = None

    def _get(self, pfad: str, params: dict | None = None) -> dict:
        if not self.api_key:
            raise ApiFehler("Kein API-Key: Umgebungsvariable INSOLVENZ_RADAR_API_KEY oder "
                            "config.local.yaml -> insolvenz_radar.api_key setzen.")
        url = f"{self.basis_url}{pfad}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"X-API-Key": self.api_key, "Accept": "application/json"})
        self.abrufe += 1
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                self.limit_rest = r.headers.get("X-RateLimit-Remaining")
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            try:
                meldung = json.loads(e.read().decode("utf-8")).get("error", "")
            except Exception:
                meldung = ""
            if e.code == 429:
                raise LimitErreicht("Tageslimit der API erreicht (429)") from e
            hinweise = {401: "API-Key ungültig", 403: "Testphase abgelaufen oder Endpunkt nicht im Tarif",
                        400: "Parameter/Feld nicht erlaubt (evtl. nicht im Tarif)"}
            raise ApiFehler(f"HTTP {e.code}: {hinweise.get(e.code, '')} {meldung}".strip()) from e

    def status(self) -> dict:
        antwort = self._get("/health")
        return {"antwort": antwort, "abrufe_heute_uebrig": self.limit_rest}

    def abrufen(self) -> Iterator[Bekanntmachung]:
        bis = date.today()
        von = bis - timedelta(days=self.tage_zurueck)
        for typ in self.typen:
            seite = 1
            while self.abrufe < self.max_abrufe:
                params = {"veroeffentlicht_from": von.isoformat(), "veroeffentlicht_to": bis.isoformat(),
                          "type": typ, "business_insolvencies": 1, "page": seite,
                          "per_page": self.per_page, "order": "desc", **self.zusatz}
                try:
                    antwort = self._get("/entries/search", params)
                except LimitErreicht as e:
                    log.warning("%s – Lauf wird mit den bisherigen Treffern beendet.", e)
                    return
                daten = antwort.get("data") or []
                for e in daten:
                    yield eintrag_zu_bekanntmachung(e)
                meta = antwort.get("meta") or {}
                if not daten or seite * int(meta.get("per_page", self.per_page)) >= int(meta.get("total", 0)):
                    break
                seite += 1
            else:
                log.warning("max_abrufe (%s) erreicht – nicht alle Treffer geladen.", self.max_abrufe)
                return
        log.info("Insolvenz-Radar: %s Abrufe, übrig heute: %s", self.abrufe, self.limit_rest)
