"""Extrahiert strukturierte Angaben aus dem Text einer Insolvenzbekanntmachung.

Die Bekanntmachungen sind Freitext der Gerichte. Die Muster unten decken die
häufigsten Formulierungen ab und werden mit echten Beispielen nachgeschärft.
"""
from __future__ import annotations

import re
from pathlib import Path

from .models import Bekanntmachung

RECHTSFORMEN = [
    "GmbH & Co. KG", "UG (haftungsbeschränkt) & Co. KG", "UG (haftungsbeschränkt)", "gGmbH",
    "GmbH", "AG & Co. KG", "AG", "KGaA", "SE", "OHG", "KG", "GbR", "e.K.", "e.V.", "eG",
    "PartG mbB", "Partnerschaftsgesellschaft", "Ltd.", "mbH",
]

RE_AZ = re.compile(r"\b(\d{1,3}\s?IN[a-z]?\s?\d{1,6}/\d{2})\b")
RE_GERICHT = re.compile(r"\b(Amtsgericht\s+[A-ZÄÖÜ][\wäöüß.\-]+(?:\s(?:an der|am|im|in der)\s[\wäöüß.\-]+|\s\([^)]+\))?)")
RE_DATUM = re.compile(r"\b(\d{2}\.\d{2}\.\d{4})\b")
RE_REGISTER = re.compile(r"\b(HR[AB]\s?\d+(?:\s?[A-Z]{1,3})?|GnR\s?\d+|PR\s?\d+|VR\s?\d+)\b")
RE_EMAIL = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")
RE_TEL = re.compile(r"(?:Tel(?:efon)?\.?|Fon)\s*:?\s*([+\d][\d\s/()\-]{5,})")
RE_SCHULDNER = re.compile(
    r"(?:über das Vermögen|Insolvenzverfahren(?:\s+über\s+das\s+Vermögen)?|Insolvenzeröffnungsverfahren"
    r"(?:\s+über\s+das\s+Vermögen)?)\s+(?:der|des|von)\s+(?P<name>.+?)(?:,\s*(?P<rest>.+?))?"
    r"(?=\s*(?:vertreten durch|Registergericht|Geschäftszweig|ist am|wurde am|wird|- Schuldner|\(Schuldner|Schuldnerin\)|$))",
    re.S,
)
RE_VERWALTER = re.compile(
    r"(?P<titel>(?:vorläufige[rn]?\s+)?(?:Insolvenzverwalter(?:in)?|Sachwalter(?:in)?|Treuhänder(?:in)?|"
    r"Sachverständige[rn]?|Gutachter(?:in)?))\b\s*(?:wurde\s+|ist\s+)?(?:bestellt|eingesetzt|ernannt)?\s*:?\s*"
    r"(?P<person>(?:Rechtsanw(?:alt|ältin)|RA|RAin|Dipl\.-\w+\.?|Steuerberater(?:in)?|Wirtschaftsprüfer(?:in)?|Herr|Frau)?"
    r"\s*(?:Dr\.\s*|Prof\.\s*)*[A-ZÄÖÜ][\wäöüß\-]+(?:\s[A-ZÄÖÜ][\wäöüß\-.]+){0,3})"
    r"(?P<adr>,[^\n]{0,250}?\d{5}\s+[A-ZÄÖÜ][\wäöüß\-/ ]+)?",
)
ARTEN = [
    ("vorläufige insolvenzverwaltung", "vorläufige Insolvenzverwaltung"),
    ("vorläufigen insolvenzverwalter", "vorläufige Insolvenzverwaltung"),
    ("vorläufigen sachwalter", "vorläufige Eigenverwaltung"),
    ("eigenverwaltung", "Eigenverwaltung"),
    ("sicherungsmaßnahme", "Sicherungsmaßnahmen"),
    ("sachverständige", "Gutachterbestellung"),
    ("das insolvenzverfahren eröffnet", "Eröffnung"),
    ("verfahren wird eröffnet", "Eröffnung"),
    ("eröffnung", "Eröffnung"),
    ("abweisung mangels masse", "Abweisung mangels Masse"),
    ("aufgehoben", "Aufhebung"),
    ("eingestellt", "Einstellung"),
]
PRIVAT_HINWEISE = ["geboren am", "geb. am", "geb.", "verbraucherinsolvenz", "restschuldbefreiung",
                   "wohnhaft", "nachlass"]


def _sauber(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip(" ,;:.")


def rechtsform_aus(name: str) -> str:
    for rf in RECHTSFORMEN:
        if rf.lower() in name.lower():
            return rf
    return ""


def art_aus(text: str) -> str:
    t = text.lower()
    for stichwort, art in ARTEN:
        if stichwort in t:
            return art
    return ""


def parse_text(text: str, quelle_id: str) -> Bekanntmachung:
    text = text.replace("\xa0", " ")
    flach = _sauber(text)
    b = Bekanntmachung(quelle_id=quelle_id, text=text.strip())

    if m := RE_AZ.search(flach):
        b.az = re.sub(r"\s+", " ", m.group(1))
    gerichte = RE_GERICHT.findall(flach)
    if gerichte:
        # Das Insolvenzgericht steht meist am Ende; das Registergericht nach "Registergericht:"
        nicht_register = [g for g in gerichte if f"Registergericht: {g}" not in flach]
        b.gericht = _sauber((nicht_register or gerichte)[-1])
    if m := RE_DATUM.search(flach):
        b.datum = m.group(1)
    if m := RE_REGISTER.search(flach):
        b.register = m.group(1)
    b.art = art_aus(flach)

    if m := RE_SCHULDNER.search(flach):
        b.schuldner = _sauber(m.group("name"))
        rest = _sauber(m.group("rest") or "")
        b.sitz = rest[:150]
    b.rechtsform = rechtsform_aus(b.schuldner)

    if m := RE_VERWALTER.search(flach):
        b.verwalter_titel = _sauber(m.group("titel"))
        b.verwalter = _sauber(m.group("person"))
        adr = _sauber(m.group("adr") or "")
        teile = [t.strip() for t in adr.split(",") if t.strip()]
        # Erster Teil mit typischen Kanzlei-Wörtern = Kanzleiname
        for t in teile:
            if re.search(r"(Rechtsanw|Kanzlei|Partner|mbB|GmbH|LLP|PartG|& |Insolvenzverwaltung)", t):
                b.kanzlei = t
                break
        b.kanzlei_adresse = ", ".join(t for t in teile if t != b.kanzlei)
        abschnitt = flach[m.start(): m.start() + 600]
        if em := RE_EMAIL.search(abschnitt):
            b.kanzlei_email = em.group(0).rstrip(".")
        if tel := RE_TEL.search(abschnitt):
            b.kanzlei_telefon = _sauber(tel.group(1))

    t = flach.lower()
    b.privatperson = (not b.rechtsform) and any(h in t for h in PRIVAT_HINWEISE)
    return b


def text_aus_datei(pfad: Path) -> str:
    endung = pfad.suffix.lower()
    if endung == ".pdf":
        from pypdf import PdfReader
        return "\n".join((seite.extract_text() or "") for seite in PdfReader(str(pfad)).pages)
    roh = pfad.read_text(encoding="utf-8", errors="replace")
    if endung in (".html", ".htm"):
        from bs4 import BeautifulSoup
        return BeautifulSoup(roh, "html.parser").get_text("\n")
    return roh


def parse_datei(pfad: Path) -> list[Bekanntmachung]:
    """Eine Datei kann mehrere Bekanntmachungen enthalten (getrennt durch eine Zeile '---')."""
    text = text_aus_datei(pfad)
    bloecke = [b for b in re.split(r"\n-{3,}\n", text) if b.strip()]
    return [parse_text(block, f"{pfad.name}#{i}") for i, block in enumerate(bloecke, 1)]
