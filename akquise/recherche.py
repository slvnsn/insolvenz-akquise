"""Firmenrecherche – Platzhalter-Schnittstelle.

Später anschließbar, z. B.: Handelsregister/Unternehmensregister, North Data,
Creditreform, eigene Websuche. Jede Recherche ist eine Funktion
(Bekanntmachung) -> dict und wird in RECHERCHEN eingetragen.
"""
from __future__ import annotations

from typing import Callable
from urllib.parse import quote_plus

from .models import Bekanntmachung


def links(b: Bekanntmachung) -> dict:
    """Erzeugt nur Such-Links für die manuelle Prüfung, ruft nichts ab."""
    q = quote_plus(f"{b.schuldner} {b.sitz}".strip())
    return {
        "links": {
            "Google": f"https://www.google.com/search?q={q}",
            "Unternehmensregister": "https://www.unternehmensregister.de/",
            "Handelsregister": "https://www.handelsregister.de/",
            "North Data": f"https://www.northdata.de/{quote_plus(b.schuldner)}",
        }
    }


RECHERCHEN: list[Callable[[Bekanntmachung], dict]] = [links]


def recherchiere(b: Bekanntmachung) -> dict:
    ergebnis: dict = {}
    for fn in RECHERCHEN:
        try:
            ergebnis.update(fn(b))
        except Exception as e:  # eine fehlerhafte Recherche soll den Lauf nicht stoppen
            ergebnis.setdefault("fehler", []).append(f"{fn.__name__}: {e}")
    return ergebnis
