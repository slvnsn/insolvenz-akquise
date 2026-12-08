"""Erstellt die Akquise-Mail und übergibt sie an Outlook (oder schreibt .eml im Testmodus).

Sicherheitsstufen (config.yaml -> versand):
  modus: dry_run          -> .eml-Datei in daten/ausgang/, nichts verlässt den Rechner
  modus: outlook_entwurf  -> Entwurf im Outlook-Ordner "Entwürfe", Versand von Hand
  modus: outlook_senden   -> echter Versand, nur zusätzlich mit echt_senden: true
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from .config import BASIS, pfad
from .kanzleien import Kanzlei, finde, lade
from .models import Kandidat


class VersandFehler(RuntimeError):
    pass


@dataclass
class Mail:
    an: str
    betreff: str
    html: str
    anhaenge: list[Path]


def anrede(verwalter: str) -> str:
    if re.search(r"\b(Rechtsanwältin|RAin|Frau)\b", verwalter or ""):
        name = verwalter.split()[-1]
        titel = "Dr. " if "Dr." in verwalter else ""
        return f"Sehr geehrte Frau {titel}{name}"
    if verwalter:
        name = verwalter.split()[-1]
        titel = "Dr. " if "Dr." in verwalter else ""
        return f"Sehr geehrter Herr {titel}{name}"
    return "Sehr geehrte Damen und Herren"


def empfaenger_pruefen(k: Kandidat, cfg: dict, verzeichnis: list[Kanzlei] | None = None) -> tuple[str, str]:
    """Gibt (email, problem) zurück. problem leer = versandbereit."""
    b = k.bekanntmachung
    eintrag = finde(b, verzeichnis if verzeichnis is not None else lade())
    email = b.kanzlei_email or (eintrag.email if eintrag else "")
    if not email:
        return "", "Keine E-Mail-Adresse (in vorlagen/kanzleien.csv ergänzen)"
    if eintrag and eintrag.sperre:
        return email, "Kanzlei ist gesperrt / hat Werbung abgelehnt"
    if cfg["versand"].get("nur_mit_einwilligung", True) and not (eintrag and eintrag.einwilligung):
        return email, "Keine Einwilligung/Bestandskontakt vermerkt (UWG § 7) – Brief statt Mail?"
    return email, ""


def baue_mail(k: Kandidat, cfg: dict, an: str) -> Mail:
    v = cfg["versand"]
    env = Environment(loader=FileSystemLoader(str(BASIS)), undefined=StrictUndefined, autoescape=True)
    b = k.bekanntmachung
    kontext = dict(b.als_dict(), anrede=anrede(b.verwalter), recherche=k.recherche,
                   absender=cfg["absender"], datum=b.datum or datetime.now().strftime("%d.%m.%Y"))
    html = env.get_template(v["vorlage"]).render(**kontext)
    betreff = env.from_string(v["betreff"]).render(**kontext)
    anhaenge = [p for p in [pfad(v["flyer"])] if p.exists()] if v.get("flyer") else []
    return Mail(an=an, betreff=betreff, html=html, anhaenge=anhaenge)


def _als_eml(mail: Mail, absender: str, ziel: Path) -> Path:
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = absender, mail.an, mail.betreff
    msg.set_content("Diese Nachricht ist im HTML-Format.")
    msg.add_alternative(mail.html, subtype="html")
    for a in mail.anhaenge:
        msg.add_attachment(a.read_bytes(), maintype="application", subtype="pdf", filename=a.name)
    ziel.mkdir(parents=True, exist_ok=True)
    datei = ziel / f"{datetime.now():%Y%m%d-%H%M%S}_{re.sub(r'[^\w.-]', '_', mail.an)}.eml"
    datei.write_bytes(bytes(msg))
    return datei


def _outlook(mail: Mail, senden: bool) -> str:
    if sys.platform != "win32":
        raise VersandFehler("Outlook-Versand geht nur unter Windows mit installiertem Outlook (pywin32).")
    import win32com.client  # type: ignore
    outlook = win32com.client.Dispatch("Outlook.Application")
    item = outlook.CreateItem(0)  # olMailItem
    item.To = mail.an
    item.Subject = mail.betreff
    item.HTMLBody = mail.html
    for a in mail.anhaenge:
        item.Attachments.Add(str(a.resolve()))
    if senden:
        item.Send()
        return "ok: gesendet über Outlook"
    item.Save()
    return "ok: Entwurf in Outlook gespeichert"


def versende(k: Kandidat, cfg: dict, db) -> str:
    v = cfg["versand"]
    an, problem = empfaenger_pruefen(k, cfg)
    if problem:
        raise VersandFehler(problem)
    if db.schon_angeschrieben(an, k.bekanntmachung.az):
        raise VersandFehler("Diese Kanzlei wurde zu diesem Verfahren schon angeschrieben")
    mail = baue_mail(k, cfg, an)
    modus = v.get("modus", "dry_run")
    if modus == "dry_run":
        datei = _als_eml(mail, cfg["absender"]["email"], pfad(v.get("ausgang", "daten/ausgang")))
        ergebnis = f"ok: Testmodus, Datei {datei.name}"
    elif modus == "outlook_entwurf":
        ergebnis = _outlook(mail, senden=False)
    elif modus == "outlook_senden":
        if not v.get("echt_senden"):
            raise VersandFehler("Echter Versand ist gesperrt (versand.echt_senden: false)")
        ergebnis = _outlook(mail, senden=True)
    else:
        raise VersandFehler(f"Unbekannter Versandmodus: {modus}")
    db.protokolliere(k.id, an, modus, ergebnis)
    return ergebnis
